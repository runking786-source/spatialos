"""Local overlapping-photo panorama stitcher. Not a 3D or full-sphere generator."""
import os
os.environ.setdefault('OPENCV_IO_MAX_IMAGE_PIXELS', '40000000')
import sys
from pathlib import Path
import cv2
import numpy as np
cv2.setNumThreads(2)


def main():
    folder, output = Path(sys.argv[1]), Path(sys.argv[2])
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
    print('Panorama saved', flush=True)

if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
