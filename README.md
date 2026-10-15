---
title: SpatialOS Panorama Worker
sdk: docker
app_port: 7860
---

# SpatialOS private processing worker

A standalone CPU worker for a free-tier pilot. It is integrated with the separate `spatialos-cloud-app` and passed a real Supabase download, stitch, upload and authenticated callback test on 2026-10-15. It is **not publicly deployed yet**. The existing SQLite/Docker app remains intact. Workers can sleep, restart, or lose local disk; authoritative job state and private media live in Supabase.

Requires WORKER_SHARED_SECRET (32+ random characters), SUPABASE_ORIGIN (HTTPS project origin), APP_ORIGIN (HTTPS frontend origin). Never commit actual values. Paid hardware is not authorized. The signed-in Hugging Face account currently requires PRO to create Docker Spaces, so that deployment path is blocked. A Render free web service is a candidate, subject to its 512 MB memory and cold-start limits. No provider uptime or maximum-capture memory guarantee has been validated.

POST /jobs accepts a maximum 64 KiB JSON body: id (UUID), lease (UUID), frames (2–40 unique signed JPEG download URLs), uploadUrl (scoped signed panorama upload URL). HMAC-SHA256 signature input is the Unix timestamp in seconds, a literal period, then the exact request bytes. Headers: X-Spatial-Timestamp, X-Spatial-Signature. Five-minute timestamp skew is allowed. Id/lease pairs deduplicate retries for one hour while the process lives. The authoritative backend must enforce durable lease fencing across worker restarts.

Only the configured Supabase origin and spatial-private bucket are accepted. Redirects are rejected. Per-photo, total capture, output size, subprocess duration, and single-job concurrency are bounded. A second job receives 429; the dispatcher must retry using the durable queue. Input media and tokens are absent from access logs. Local scratch files are removed on completion; process termination discards them with ephemeral storage.

The callback contract is POST APP_ORIGIN/api/internal/worker with signed JSON containing id, lease and state (heartbeat, done, failed). The backend must authenticate the HMAC before parsing/acting, verify timestamp, fence by the current live lease, extend heartbeats, verify the uploaded object on done, and publish transactionally. Return 200 only when accepted, 409 for a lost lease. The worker heartbeat is every 15 seconds; failed heartbeat stops processing. Done callbacks are retried; a missing final callback must recover through lease expiry and durable job retry.

The worker has no database or Supabase service-role key. Scoped download/upload URLs are supplied by the authenticated dispatcher. Free-pilot storage quotas, user ownership, daily upload limits, job attempt limits and callback validation must be enforced by that backend before exposing this service.

It stitches partial cylindrical panoramas; it does not reconstruct geometric 3D or guarantee seamless 360° capture.
