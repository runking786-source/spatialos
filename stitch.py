"""Local overlapping-photo panorama stitcher. Not a 3D or full-sphere generator."""
import os
os.environ.setdefault('OPENCV_IO_MAX_IMAGE_PIXELS', '40000000')
import sys
from pathlib import Path
import cv2
import numpy as np
cv2.setNumThreads(2)


def reconstruct(files, output):
    """Conservative two-view-at-a-time sparse monocular SfM point cloud."""
    images, features, descriptors = [], [], []
    detector = cv2.ORB_create(nfeatures=1800, scaleFactor=1.2, nlevels=6,
                               edgeThreshold=21, fastThreshold=12)
    for file in files:
        image = cv2.imread(str(file), cv2.IMREAD_COLOR)
        if image is None:
            continue
        h, w = image.shape[:2]
        scale = min(1., 960 / max(h, w))
        if scale < 1:
            image = cv2.resize(image, (round(w*scale), round(h*scale)), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        keypoints, desc = detector.detectAndCompute(gray, None)
        if desc is not None and len(keypoints) >= 100:
            images.append(image); features.append(keypoints); descriptors.append(desc)
    if len(images) < 3:
        return 0
    height, width = images[0].shape[:2]
    focal = width * 0.92
    K = np.array([[focal, 0, width/2], [0, focal, height/2], [0,0,1]], dtype=np.float64)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
    points_all, colors_all = [], []
    R_world = np.eye(3, dtype=np.float64)
    t_world = np.zeros((3,1), dtype=np.float64)
    accepted = 0
    for i in range(len(images)-1):
        pairs = matcher.knnMatch(descriptors[i], descriptors[i+1], k=2)
        good = [a for a,b in pairs if a.distance < .72*b.distance]
        if len(good) < 80:
            continue
        p1 = np.float32([features[i][m.queryIdx].pt for m in good])
        p2 = np.float32([features[i+1][m.trainIdx].pt for m in good])
        # A dominant homography means the pair is explainable by pure rotation or
        # a planar wall; do not invent depth from such a weak baseline.
        H, hmask = cv2.findHomography(p1, p2, cv2.RANSAC, 2.0)
        if H is not None and hmask is not None and int(hmask.sum()) / max(1, len(good)) > .82:
            continue
        E, mask = cv2.findEssentialMat(p1, p2, K, method=cv2.RANSAC, prob=.999, threshold=1.2)
        if E is None:
            continue
        inliers = mask.ravel().astype(bool)
        if int(inliers.sum()) < 60:
            continue
        _, R, t, pose_mask = cv2.recoverPose(E, p1, p2, K, mask=mask)
        inliers &= pose_mask.ravel() > 0
        if int(inliers.sum()) < 50:
            continue
        # Reject rotation-only and near-zero-baseline pairs: their depth is unobservable.
        angle = np.degrees(np.arccos(np.clip((np.trace(R)-1)/2, -1, 1)))
        if angle > 35 or np.linalg.norm(t) < .99:
            continue
        P1 = K @ np.hstack((R_world, t_world))
        R_next = R @ R_world
        t_next = t_world + R_world.T @ t
        P2 = K @ np.hstack((R_next, t_next))
        q1, q2 = p1[inliers].T, p2[inliers].T
        homog = cv2.triangulatePoints(P1, P2, q1, q2)
        xyz = (homog[:3] / np.maximum(np.abs(homog[3:]), 1e-9) * np.sign(homog[3:])).T
        camera1 = (R_world @ xyz.T + t_world).T
        camera2 = (R_next @ xyz.T + t_next).T
        good_depth = (camera1[:,2] > .05) & (camera2[:,2] > .05) & np.isfinite(xyz).all(axis=1)
        xyz = xyz[good_depth]
        pixel = np.clip(q1[:, good_depth].T.round().astype(int), [0,0], [width-1,height-1])
        rgb = images[i][pixel[:,1], pixel[:,0]][:, ::-1]
        # discard far outliers and cap heap use on free worker instances
        if len(xyz):
            d = np.linalg.norm(xyz, axis=1)
            keep = d < np.percentile(d, 92)
            points_all.extend(xyz[keep].tolist()); colors_all.extend(rgb[keep].tolist())
            accepted += int(keep.sum())
        R_world, t_world = R_next, t_next
    if accepted < 120:
        return 0
    pts = np.asarray(points_all, dtype=np.float32)
    cols = np.asarray(colors_all, dtype=np.uint8)
    # Normalize units and center the reconstructed path for a stable viewer camera.
    center = np.median(pts, axis=0); pts -= center
    scale = np.percentile(np.linalg.norm(pts, axis=1), 90)
    if scale > 1e-6: pts /= scale
    stride = max(1, len(pts)//12000)
    pts, cols = pts[::stride][:12000], cols[::stride][:12000]
    header = f"ply\nformat ascii 1.0\nelement vertex {len(pts)}\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n"
    with output.open('w', encoding='ascii') as f:
        f.write(header)
        for p,c in zip(pts,cols): f.write(f"{p[0]:.5f} {p[1]:.5f} {p[2]:.5f} {int(c[0])} {int(c[1])} {int(c[2])}\n")
    return len(pts)


def main():
    folder, output = Path(sys.argv[1]), Path(sys.argv[2])
    model_path = Path(sys.argv[3]) if len(sys.argv) > 3 else output.with_name('room.ply')
    files = sorted([p for p in folder.iterdir() if p.name.startswith('frame-') and p.suffix.lower() in ('.jpg', '.png')], key=lambda p: int(p.stem.split('-')[1]))
    if not 2 <= len(files) <= 40:
        raise ValueError('Use 2–40 overlapping JPEG/PNG photos.')
    images = []
    for file in files:
        image = cv2.imread(str(file))
        if image is None:
            raise ValueError('A photo could not be decoded. Re-export as JPEG or PNG.')
        height, width = image.shape[:2]
        if height * width > 40_000_000:
            raise ValueError('A photo exceeds 40 megapixels. Resize before upload.')
        scale = min(1., 1800 / max(height, width))
        if scale < 1:
            image = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
        # Approximate focal length: a visual panorama, never calibrated metrology.
        height, width = image.shape[:2]
        focal = width * 0.9
        yy, xx = np.indices((height, width), dtype=np.float32)
        theta = (xx - width / 2) / focal
        source_x = focal * np.tan(theta) + width / 2
        source_y = (yy - height / 2) / np.cos(theta) + height / 2
        image = cv2.remap(image, source_x, source_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        images.append(image)
    stitcher = cv2.Stitcher_create(cv2.Stitcher_SCANS)
    # Cylindrical projection describes a partial sweep; it is not equirectangular.
    status, panorama = stitcher.stitch(images)
    if status != cv2.Stitcher_OK:
        messages = {1: 'Not enough matching overlap. Retake photos with 40–60% overlap.', 2: 'Could not align photos. Keep the camera position fixed and avoid close objects.', 3: 'Camera alignment failed. Try a smaller, sharper sequence.'}
        raise ValueError(messages.get(status, f'OpenCV stitching failed ({status}).'))
    if panorama is None or panorama.size == 0:
        raise ValueError('No panorama produced.')
    # Affine registration blends the cylindrical input strips into a partial sweep.
    temporary = output.with_name('panorama.pending.jpg')
    if not cv2.imwrite(str(temporary), panorama, [cv2.IMWRITE_JPEG_QUALITY, 90]):
        raise ValueError('Could not write panorama.')
    temporary.replace(output)
    count = reconstruct(files, model_path)
    if not count:
        model_path.unlink(missing_ok=True)
        print('Panorama saved; insufficient translational parallax for a 3D point cloud', flush=True)
    else:
        print(f'Panorama and {count} sparse 3D points saved', flush=True)

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
