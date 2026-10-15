# SpatialOS cloud application — predeployment candidate

Premium property capture UI with Supabase Auth, private Storage, Postgres job leases, and a separate authenticated CPU panorama worker. The original local SQLite application is preserved separately in `spatialos-app`.

## Verified on 2026-10-15

- Optimized Next.js build and TypeScript passed; production dependency audit reported zero vulnerabilities.
- 24 live HTTP integration checks passed against the real Supabase project with disposable users: authentication, HTTP-only cookies, ownership isolation, private validated frame uploads, durable enqueue, real worker download/stitch/upload/callback, sanitized media metadata, private signed-media redirects, share creation/revocation, cross-origin rejection, and revocation of signed-out sessions.
- 10 worker tests passed, including real stitching, HMAC verification, replay/busy handling, URL restrictions and lease loss.
- Disposable test users and their media were removed after the successful test.
- The three-frame synthetic stitching fixture used approximately 111 MiB peak RSS on the development Mac. This is not a Linux/container or maximum-capture memory benchmark.

## Deployment

Install with `npm ci --legacy-peer-deps`, then `npm run build`. Node 24 is required. `netlify.toml` declares the Next.js frontend build. Set variables from `.env.example` in the server environment; never use NEXT_PUBLIC for secret keys. The Supabase migrations are included in `supabase/migrations`; the current project already has these migrations applied.

Deploy the worker from the separate `spatialos-cloud-worker` folder with Docker. Set its APP_ORIGIN to the exact Netlify origin, SUPABASE_ORIGIN to the project origin, and the same WORKER_SHARED_SECRET on both hosts. The worker never receives the Supabase secret key. Set frontend WORKER_ORIGIN to the worker HTTPS origin. HTTPS test origins and credentials from local `.env.local` must not be published or archived.

The currently signed-in Hugging Face account blocks Docker Spaces behind PRO. No paid plan has been selected. `render.yaml` is provided as a free-host candidate; no Render service has been created. Render free services sleep and have 512 MB RAM. Test representative phone captures and memory on that host before release.

## Remaining release gates and limits

This candidate is not publicly deployed or ready to claim production availability. Owner account onboarding, target-host secrets/configuration, phone camera testing and deployment smoke tests remain. Public signup is closed; there are no bundled login credentials. Provision the intended owner through an authorized account setup flow before launch.

The worker makes partial cylindrical panoramas connected by room hotspots. It does not generate geometric 3D, a dollhouse, measurements or free-position walking. Failed overlap produces an actionable retake error.

Jobs are durable and fenced, but dispatch/recovery currently happens when the authenticated dashboard polls. Cold starts can require a retry. There is no scheduled unattended dispatcher yet. Uploads are normalized to at most 2 MiB each. Storage reservations enforce 500 MiB project / 200 MiB owner budgets; failed or superseded reservations are conservatively retained. Safe garbage collection and an operator cleanup flow remain before sustained use. Shares are rate limited, but an active-link cap and history cleanup remain. Anonymous login rate records also need bounded cleanup before public exposure.

Media is private. A validated request receives a signed URL valid for 10 seconds; revoking a share prevents new URLs immediately, while an already-issued URL can remain usable for that interval. Free-tier capacity and uptime are not guaranteed, and no billing upgrade is authorized.

## Repository release packaging

This initial browser-uploaded release keeps src/, public/ and supabase/ in the versioned web-source.tar.gz snapshot. npm prebuild verifies its SHA-256 digest and restores the source tree before Next.js builds. Full editable source is available in the original spatialos-cloud-app source package. Worker source lives at repository root alongside this web release.
