# CivicPulse — Security Architecture & Controls

## 1. CSRF Defense-in-Depth

CivicPulse enforces layered CSRF protection on state-changing `/api/*` requests (`POST`, `PUT`, `PATCH`, `DELETE`):

1. **SameSite Cookie Policy:** `civicpulse_session` and `civicpulse_csrf` use `SameSite=Lax` (configurable to `Strict`), `HttpOnly`, and host-only scope (no wildcard domain).
2. **Origin / Referer / `Sec-Fetch-Site` Validation:** Rejects `Sec-Fetch-Site: cross-site` and rejects mismatched `Origin` or `Referer` headers against the request origin and explicit `ALLOWED_ORIGINS` (`HTTP 403`).
3. **Content-Type & Method Enforcement:** JSON endpoints enforce `Content-Type: application/json` (`HTTP 415` otherwise); multipart photo uploads (`/api/complaints/{id}/images`, `/api/worker/tasks/{id}/images`, `/api/complaints/{id}/reopen-request`) narrowly enforce `Content-Type: multipart/form-data` via `require_session_csrf_multipart` while still verifying Origin/Referer/`Sec-Fetch-Site` and session-bound `X-CSRF-Token`; bodyless `DELETE /api/complaints/{id}/support` enforces Origin/Referer/`Sec-Fetch-Site` and session `X-CSRF-Token` via `require_session_csrf_bodyless`.
4. **Pre-Auth Double-Submit CSRF Token (`/api/auth/csrf`):** `POST /api/auth/login` and `POST /api/auth/register` require matching `civicpulse_csrf` HTTP-only cookie and `X-CSRF-Token` header signed with `AUTH_CSRF_SECRET` HMAC-SHA256 and bounded by `CSRF_PRE_AUTH_TTL_SECONDS`.
5. **Session-Bound CSRF Token:** Authenticated mutations require `X-CSRF-Token = HMAC-SHA256(AUTH_CSRF_SECRET, "session:<session_id>")`, kept strictly in frontend memory and never exposing raw session tokens or DB token hashes.
6. **Privilege & Accountability Hardening (Phase 5):** Provisioned field workers receive `must_change_password = True` prompting first-login password rotation via `/api/auth/change-password`; deactivating an account immediately revokes active `civicpulse.sessions` rows and returns active assigned tasks to `UNDER_REVIEW`; worker `RESOLUTION_EVIDENCE` uploads remain strictly hidden from citizens (`HTTP 404`) until an administrator approves the resolution submission (`civicpulse.complaint_audit_logs` captures every administrative decision).

> **Production Secret Requirement:** `Settings` refuses startup in `production` or `staging` unless `AUTH_CSRF_SECRET` is configured to at least 32 characters.

---

## 2. Rate Limiting & Trusted Proxy IP Resolution

- Implemented in `backend/app/core/rate_limit.py` (`InMemoryRateLimiter` + `resolve_client_ip`) using a thread-safe sliding window bounded to `10,000` LRU buckets.
- Applied to `POST /api/auth/login`, `POST /api/auth/register`, `POST /api/auth/change-password`, `POST /api/complaints`, `POST /api/complaints/duplicate-suggestions`, `POST /api/complaints/{id}/images`, `POST /api/worker/tasks/{id}/images`, `GET /api/community/nearby`, and `GET /api/admin/analytics/*`, returning `HTTP 429` with `Retry-After`.
- **Proxy-Aware Client IP (`TRUSTED_PROXY_COUNT`, `TRUSTED_PROXY_CIDRS`):** When `TRUSTED_PROXY_COUNT = 0` (local default), `X-Forwarded-For` is ignored and only the direct peer IP is used. Behind a verified single reverse proxy (`TRUSTED_PROXY_COUNT = 1` on Render), `resolve_client_ip()` parses `X-Forwarded-For` from right to left, stripping known proxy hops rather than trusting client-prepended headers.
- **Known Limitation:** In-memory state applies per worker process and resets on server restart/spin-down. Multi-worker deployments should upgrade to a shared store or reverse-proxy edge throttling.

---

## 3. CORS, Security Headers & Response Caching

- **Security Headers Middleware (`backend/app/main.py`):** Sets `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `Permissions-Policy: camera=(self), geolocation=(self), microphone=()`, `Strict-Transport-Security` under HTTPS, disables `/docs`, `/redoc`, and `/openapi.json` by default in `production`/`staging` (`ENABLE_API_DOCS`), and sets a scoped `Content-Security-Policy` allowing `'self'`, OpenStreetMap tiles (`https://*.tile.openstreetmap.org`), `blob:`/`data:` previews, and Emotion runtime styles without `'unsafe-eval'`.
- **CORS (`backend/app/main.py`):** Uses explicit `ALLOWED_ORIGINS` (never `"*"`) with `allow_credentials=True` and restricted headers (`Content-Type`, `Accept`, `X-CSRF-Token`).
- **HTTP Cache Control:** Authentication and role-portal endpoints return `Cache-Control: no-store` and `Pragma: no-cache`.
- **Private Photo Evidence & Storage (`backend/app/services/image_sanitizer.py`, `backend/app/services/storage.py`):** Uploaded photos are decoded server-side with Pillow (`JPEG`/`PNG`/`WEBP` only), dimension/size-checked, stripped of EXIF/GPS metadata, and uploaded exclusively with backend-only credentials (`SUPABASE_SECRET_KEY` sent strictly via `apikey` header, or legacy `SUPABASE_SERVICE_ROLE_KEY` fallback) to a private bucket (`complaint-images`). All downloads stream through FastAPI after verifying complaint ownership (`Cache-Control: no-store`).
- **Privacy-Safe Community Projections:** Duplicate suggestions and nearby community lists expose only consented (`is_community_visible=True`) issues using category, status, coarse ~110 m zone/distance, and support counts — never reporter PII or private descriptions/photos.

---

## 4. Database Security & Least-Privilege Runtime Role

- **Verified Isolation (2026-12-27):** Live Supabase check confirmed `has_schema_privilege('anon', 'civicpulse', 'USAGE') = False` and `has_schema_privilege('authenticated', 'civicpulse', 'USAGE') = False`.
- **Production Runtime Role Separation:** A reviewed, idempotent provisioning script is ready at `backend/app/scripts/provision_runtime_role.sql` (requires manual Supabase SQL Editor execution with a unique generated password before public go-live):
  - Grants `CONNECT`, `USAGE` only on `civicpulse` and `extensions`, DML (`SELECT, INSERT, UPDATE, DELETE`) on operational `civicpulse` tables, **append-only `SELECT, INSERT`** on immutable audit tables (`status_history`, `complaint_audit_logs`), `SELECT`-only on `alembic_version`, and `USAGE, SELECT` on `complaint_ref_seq` (plus `ALTER DEFAULT PRIVILEGES`), with **no** `SUPERUSER`, `CREATEDB`, `CREATEROLE`, `BYPASSRLS`, `TRUNCATE`, or DDL rights.
  - Keep `DATABASE_MIGRATION_URL` (owner) separate from `DATABASE_URL` (`civicpulse_app`).

---

## 5. Pilot Registration Controls (`REGISTRATION_MODE`, `PILOT_INVITE_CODE`)

- **Supported Modes:** `disabled` | `invite` (default) | `testing` | `open`.
- **Fail-Closed Default:** Production never defaults to `open` or `testing`. If `REGISTRATION_MODE=invite` lacks a configured `PILOT_INVITE_CODE` (minimum `12` characters), `effective_registration_mode` resolves to `disabled` so `/api/auth/registration-config` returns `{"registration_available": false, "invite_code_required": false, "password_min_length": 15, "require_password_complexity": false}` and `POST /api/auth/register` rejects new signups with `HTTP 403` while keeping `/api/auth/login` operational for existing accounts.
- **Temporary Testing Mode Safeguard:** Explicitly setting `REGISTRATION_MODE=testing` permits `citizen` registration without `PILOT_INVITE_CODE` while preserving `8`-char complexity, weak-password denial, CSRF, rate limits, and role-escalation checks. Because anyone on a public URL can attempt citizen signup in `testing` mode, keep it strictly temporary and restore `invite` before controlled pilot launch.
- **Constant-Time Verification & Rate Limits:** Provided codes are compared against SHA-256 digests using `hmac.compare_digest` **after** IP throttling (`AUTH_REGISTER_RATE_LIMIT_MAX_ATTEMPTS`) and **before** email existence queries, returning a generic `403` error without echoing secrets or leaking email state.
- **Scope:** Public registration creates `citizen`-role accounts only (`extra="forbid"` rejects `role` fields). Admin/worker provisioning remains isolated behind interactive CLI bootstrap (`create_user.py`) and admin-only endpoints.
- **Dual Password Policy:** Invite-only and temporary testing citizens (`invite` | `testing`) use an 8-character complexity policy (uppercase, lowercase, digit, special char, common-weak deny checks) enforced identically client-side and server-side, while administrator, field-worker, and open-mode public accounts retain the 15-character minimum policy. Existing logins are never rejected retroactively.
- **Limitation:** A single shared reusable `PILOT_INVITE_CODE` is intentionally lightweight for a small controlled friend/portfolio demo, not a per-user one-time invitation system.

## 6. Pre-Production Security Checklist

- [ ] Set `ENVIRONMENT=production` and a 32+ char random `AUTH_CSRF_SECRET` in deployment environment variables.
- [ ] Verify HTTPS is active so `COOKIE_SECURE` automatically enforces `Secure` cookies.
- [ ] Configure `DATABASE_URL` with least-privilege `civicpulse_app` role and `DATABASE_MIGRATION_URL` with migration owner only when running Alembic.
- [ ] Configure reverse-proxy / edge rate limiting ahead of multi-worker deployments.
- [ ] Verify `ALLOWED_ORIGINS` contains only the exact deployed HTTPS origin.
