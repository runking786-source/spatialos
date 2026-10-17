# SpatialOS

Phone-first property capture with private image storage, connected panoramic tours, optional sparse 3D reconstruction from moving-camera image sequences, and a separately authenticated worker.

## Live services

- App: https://spatialos-runking786.netlify.app
- Health: https://spatialos-runking786.netlify.app/api/health
- Worker: https://spatialos-panorama-worker.onrender.com
- Supabase project: SpatialOS (`iltrwkodimrfomvxhkeg`)
- Hosting is currently on free plans. The source repository is private.

The login page supports email sign-in and email/password account creation with Supabase Auth PKCE. Personal Gmail addresses are accepted; a company domain is not required. Supabase's built-in mail sender only delivers to project team addresses and is rate-limited, so configure custom SMTP before inviting general users.

## Google Auth setup

1. In Google Cloud Console, create an OAuth client of type **Web application**. Add `https://spatialos-runking786.netlify.app` as an authorized JavaScript origin and `https://iltrwkodimrfomvxhkeg.supabase.co/auth/v1/callback` as the authorized redirect URI.
2. In Supabase Authentication → URL Configuration, allow `https://spatialos-runking786.netlify.app/auth/callback`.
3. In Supabase Authentication → Sign In / Providers, enable Google and enter the Google client ID and client secret. Keep the client secret only in Supabase’s protected provider settings. Never put it in GitHub, Netlify, or browser code.
4. New Google accounts require Supabase’s “Allow new users to sign up” setting.

## Architecture

- Next.js 16 app with Supabase Auth, HTTP-only secure cookies, private Supabase Storage, and owner-scoped Postgres records.
- The Render worker validates signed, short-lived jobs, stitches a partial cylindrical panorama, and attempts conservative monocular sparse SfM from adjacent images. A colored PLY point cloud is embedded in JPEG APP15 metadata only when translational parallax passes geometric checks. It never receives the Supabase secret key.
- The app issues short-lived private-media URLs only after checking ownership or a live share link.
- `web-source.tar.gz` contains the full `src/`, `public/`, and `supabase/` web source. `npm run build` verifies the archive digest and restores it before compiling. Worker source and container files are at repository root.

## Local web build

Requires Node 24 and Python 3.12 for local worker development.

```sh
npm ci --legacy-peer-deps
npm run build
```

Set server values from `.env.example`; do not place Supabase secret keys in `NEXT_PUBLIC_*` variables. The repository does not contain production credentials.

## Current limits

Walk scan can produce an orbitable, relative-scale sparse point cloud when the phone moves through the room and views have sufficient texture and parallax. Rotation-only captures remain panoramas and are deliberately rejected as 3D. This is not a dense textured mesh, dollhouse view, metric survey, automatic door segmentation, or free-position photorealistic walkthrough. The viewer remains scene-to-scene between captured rooms; arrows are not inferred from reconstructed geometry. Capture needs physical phone validation across devices and room types. Free worker sleep and memory limits need testing with larger real captures. Job dispatch currently recovers while the authenticated dashboard polls; an unattended scheduler and bounded storage/rate-record cleanup are still needed before broad production use. The free services do not guarantee capacity or uptime.
