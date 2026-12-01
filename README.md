# SpatialOS

**Phone-first property capture, connected panorama tours, and experimental 3D reconstruction.**

SpatialOS is a web app for capturing property spaces with a phone and exploring them as connected panoramic scenes. It combines private image storage and authenticated processing with a simple, sign-in-free sample tour. For walk scans with enough camera movement and visual detail, it can also produce an orbitable sparse point cloud.

[**Open the live demo**](https://spatialos-runking786.netlify.app)

## What SpatialOS does

- **Capture and connect rooms:** create panoramic scenes and navigate between rooms in a property.
- **Share a sample tour:** explore a public example without creating an account.
- **Keep media access-controlled:** store captures privately and issue short-lived media links only after checking ownership or a valid share link.
- **Explore experimental 3D:** turn suitable moving-camera image sequences into a colored, orbitable point cloud with relative scale.

## How it works

The web app uses Next.js 16 with Supabase Auth, HTTP-only secure cookies, private Supabase Storage, and owner-scoped Postgres records. A separate Python worker validates signed, short-lived jobs, stitches a partial cylindrical panorama, and attempts conservative monocular sparse reconstruction from adjacent images.

A point cloud is included only when geometric checks find sufficient translational parallax. The worker does not receive the Supabase secret key, and the app protects private media with ownership checks or a live share link.

## Try it

Visit the [SpatialOS live demo](https://spatialos-runking786.netlify.app) and open the sample walkthrough. The demo is hosted on free tiers, so the first request may take a little longer while services wake up.

## Develop locally

### Requirements

- Node.js 24
- Python 3.12 for local worker development

### Build the web app

The web source is stored in `web-source.tar.gz`. The build script verifies its digest and restores the `src/`, `public/`, and `supabase/` directories before compiling.

```sh
npm ci --legacy-peer-deps
npm run build
```

Set server-side values using `.env.example`. Do not put Supabase secret keys in variables prefixed with `NEXT_PUBLIC_`. No production credentials are included in this repository.

### Configure Google sign-in (optional)

1. In Google Cloud Console, create a Web application OAuth client. Add `https://spatialos-runking786.netlify.app` as an authorized JavaScript origin and `https://iltrwkodimrfomvxhkeg.supabase.co/auth/v1/callback` as an authorized redirect URI.
2. In Supabase, allow `https://spatialos-runking786.netlify.app/auth/callback` in **Authentication → URL Configuration**.
3. Enable Google in **Authentication → Sign In / Providers** and enter the OAuth client ID and secret in Supabase’s protected provider settings. Never commit the client secret or put it in browser code.
4. Allow new users to sign up if new Google accounts should be able to register.

## Current scope and limitations

The walk-scan reconstruction is experimental. It produces a sparse, relative-scale point cloud when the phone moves through a room and the images contain enough texture and parallax. Rotation-only captures remain panoramas. SpatialOS does not currently create dense textured meshes, measured floor plans, dollhouse models, automatic door segmentation, or free-position photorealistic walkthroughs.

The viewer connects captured rooms; it does not infer navigation arrows from reconstructed geometry. Capture still needs physical validation across devices and room types. Free-tier worker sleep and memory limits also need testing with larger captures, and the hosted services do not promise production uptime.

## Project status

SpatialOS is under active development. Job recovery currently relies on the authenticated dashboard polling the worker; unattended scheduling and bounded storage/rate-record cleanup remain future work.

## License

No license file has been added yet. The repository is public, but its reuse terms have not been specified.
