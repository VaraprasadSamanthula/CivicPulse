# CivicPulse — Zero-Cost Pilot Deployment Guide

## 1. Architecture Decision (Same-Origin Single Web Service via Docker)

CivicPulse is configured for **Option 2 — Same-Origin Single Web Service** via `render.yaml` (`runtime: docker`, `dockerfilePath: ./Dockerfile`, `SERVE_SPA=true`):

- **Why Multi-Stage Docker on Render Free Tier:** Official Render documentation confirms Render's native Python environment does not bundle Node.js/npm. Using `runtime: docker` (supported on Render's Free Tier at `$0/month`, `512 MB RAM`, `750 hours/month`) builds `frontend/dist` inside `node:22-alpine` and copies it into a non-root `python:3.11-slim` runtime running `uvicorn` (`--workers 1`).
- **Why Single Origin:**
  1. Preserves `HttpOnly`, `SameSite=Lax`, `Secure` session cookies and strict `Origin` CSRF validation seamlessly without cross-site cookie issues.
  2. Consumes only one Render Web Service (`750` free workspace hours/month).
  3. Retains full Vite dev proxy separation during local development (`SERVE_SPA=false`, `ENABLE_API_DOCS=true` locally).

*(Option 1 — decoupled static site + API web service — remains supported via `ALLOWED_ORIGINS` and `VITE_API_BASE_URL` if split hosting is ever desired.)*

---

## 2. Verified Free-Tier Provider Limits (`₹0` Pilot Constraints)

| Provider | Verified Free Limits | Operational Impact on CivicPulse |
|---|---|---|
| **Render Free Web Service** | `512 MB` RAM, `0.1` CPU, `750` free instance hours/month per workspace; **spins down after 15 minutes of inactivity** (~1 minute cold start); no persistent disk. | Conservative `DATABASE_POOL_SIZE=5`; no background cron daemons (overdue escalations run on active requests); temporary files never persist on disk (all uploads stream to Supabase Storage). |
| **Supabase Free Plan** | `500 MB` PostgreSQL DB (read-only if exceeded); `1 GB` bucket storage; `5 GB` standard + `5 GB` cached egress/month; **auto-pauses after 1 week of inactivity**; no automated backups. | Client-side ~500 KB compression + server-side Pillow EXIF stripping conserve `1 GB` storage; private bucket `complaint-images` stays `public=False`; export manual SQL backups before major pilot milestones. |
| **OpenStreetMap Tiles** | Standard public OSM tile policy for low-volume pilot usage. | Always show attribution; respect HTTP caching; never bulk-prefetch or offline-cache third-party map tiles. |

> **Do not** use artificial keep-alive pings to circumvent free-tier spin-down rules.

---

## 3. Required Environment Variables (Production)

Verify exact variable names in `backend/app/core/config.py`:

| Variable | Value / Source | Notes |
|---|---|---|
| `ENVIRONMENT` | `production` | Enforces `Secure` cookies and `AUTH_CSRF_SECRET >= 32` chars at startup. |
| `ALLOWED_ORIGINS` | `["https://<your-service>.onrender.com"]` | Exact HTTPS origin; never `"*"`. |
| `AUTH_CSRF_SECRET` | Random `>= 32` char string | Generate locally (e.g. `python -c "import secrets; print(secrets.token_urlsafe(32))"`). |
| `DATABASE_URL` | `postgresql+psycopg://civicpulse_app:<pw>@<pooler>:5432/postgres` | Session pooler port `5432`, `DATABASE_SSL_MODE=require`, least-privilege `civicpulse_app` role. |
| `DATABASE_MIGRATION_URL` | Owner pooler URI (local/CI migrations only) | Used only when manually running `alembic upgrade head`. |
| `SUPABASE_URL` | `https://<project-ref>.supabase.co` | Backend-only; never placed in `VITE_*`. |
| `SUPABASE_SECRET_KEY` | `sb_secret_...` | Sent strictly via `apikey` header for private `complaint-images` bucket. |
| `SERVE_SPA` | `true` | Serves `frontend/dist` and sets `no-cache` on `index.html`/`sw.js`. |
| `ENABLE_API_DOCS` | `false` | Disables `/docs`, `/redoc`, and `/openapi.json` in production/staging while keeping them enabled locally. |
| `TRUSTED_PROXY_COUNT` | `1` | Strips Render's single trusted edge proxy hop from `X-Forwarded-For`. |
| `TRUSTED_PROXY_CIDRS` | `[]` | Optional CIDR allowlist of trusted edge proxies when known. |
| `REGISTRATION_MODE` | `invite` | `disabled` \| `invite` \| `testing` \| `open`. Production defaults to `invite` and fails closed if `PILOT_INVITE_CODE` is missing/short. `testing` allows temporary citizen signups without an invite code (`8`-char complexity still enforced) — never leave `testing` active after functional testing on a public URL. |
| `PILOT_INVITE_CODE` | Private `>= 12`-char secret | Configured via `sync: false` in Render Dashboard. Never commit to Git or place in `VITE_*` variables. |

---

## 4. Pre-Deployment Manual Steps (User Action Required)

1. **Apply Least-Privilege Runtime Role (`civicpulse_app`):**
   - Review `backend/app/scripts/provision_runtime_role.sql`.
   - Replace `<CHANGE_WITH_STRONG_PASSWORD>` with a unique generated password and execute it once in the **Supabase SQL Editor**.
   - Keep `DATABASE_MIGRATION_URL` (owner) separate from `DATABASE_URL` (`civicpulse_app`).
2. **Create Render Web Service from `render.yaml`:**
   - Connect your GitHub repository in Render, choose **Free** plan, and supply the `sync: false` secrets above (`ALLOWED_ORIGINS`, `AUTH_CSRF_SECRET`, `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`).
3. **Post-Deploy Verification Checklist:**
   - Confirm `GET https://<domain>/api/health` (`200`) and `GET https://<domain>/api/ready` (`200`).
   - Bootstrap initial admin via interactive CLI or verified DB script, rotate worker temporary password, and verify physical mobile Chrome HTTPS PWA install, camera capture, and GPS geolocation.

---

## 5. Controlled-Pilot Safeguards & Free-Tier Recovery Plan

- **Non-Official Pilot Disclaimer:** CivicPulse is an academic/community pilot platform; it does **not** claim official municipal government integration or guaranteed service-level response times until formally authorized.
- **Privacy & Minimal PII:** Collects only name, normalized email, password hash, complaint details, coordinates, and optional photos; community endpoints expose coarse ~110 m projections without reporter PII, and spatial analytics require `k >= 5` aggregation.
- **Location & Camera Permissions:** Requested strictly upon explicit user interaction (`Use My Location` / file capture) with manual map and file-picker fallbacks.
- **Evidence Visibility & Retention:** Citizen uploads are EXIF-stripped and private (`complaint-images`); worker resolution photos remain hidden until admin approval (`404` prior). Operational records avoid hard-delete cascades (`is_active=false` for account deactivation; manual SQL export recommended before major releases since Supabase Free Plan includes no automated backups).
- **Temporary Testing Enrollment (`REGISTRATION_MODE=testing`):**
  - When temporarily verifying citizen flows without distributing `PILOT_INVITE_CODE`, set `REGISTRATION_MODE=testing` in Render `Environment` (keeping `DATABASE_URL` as `civicpulse_app`, CSRF, rate limits, Argon2id, and `8`-char complexity intact).
  - **Important Public-URL Warning:** Enabling `REGISTRATION_MODE=testing` on a publicly accessible URL allows **anyone** who visits the site to register a `citizen` account (rate-limited by IP). Switch `REGISTRATION_MODE` back to `invite` (with `PILOT_INVITE_CODE` set) or `disabled` before launching the controlled pilot.
- **Restricted Enrollment & Invite-Code Rotation (`REGISTRATION_MODE=invite`):**
  - Generate a strong secret locally: `python -c "import secrets; print(secrets.token_urlsafe(18))"`.
  - Set `REGISTRATION_MODE=invite` and `PILOT_INVITE_CODE` privately in Render (`Environment` settings -> `Save, rebuild, and deploy`).
  - **Safe Rotation:** Updating `PILOT_INVITE_CODE` in Render only updates future citizen signups; it does **not** delete existing accounts, revoke existing citizen sessions, alter `civicpulse_app` DB passwords, or alter admin/worker credentials.
  - Note that a single shared code is suited for a small controlled portfolio demonstration rather than enterprise invitation management. Set `REGISTRATION_MODE=disabled` when pausing new signups.
- **Incident Response:** Revoke compromised sessions (`civicpulse.sessions.revoked_at`), rotate `AUTH_CSRF_SECRET` / `DATABASE_URL` / `SUPABASE_SECRET_KEY`, and check `civicpulse.complaint_audit_logs` for unauthorized privilege changes.
