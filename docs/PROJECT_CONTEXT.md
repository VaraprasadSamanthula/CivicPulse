# CivicPulse — Technical Project Context (Continuity Reference)

This document captures stable architectural decisions, conventions, and runtime details so future Antigravity and ChatGPT sessions can continue seamlessly.

## 1. Architecture & Core Decisions
- **Architecture Style:** Modular Monolithic Architecture (`frontend/` + `backend/`) for a single participating organization pilot at ₹0 target cost (future Render + Supabase Free Plan).
- **Frontend Stack:** React `19.3.1`, TypeScript `5.9.3`, Vite `8.4.5`, Material UI (`@mui/material` `9.6.0`), `@mui/icons-material` `9.6.0`, Emotion `11.x`, React Router `7.18.8`, Axios `1.23.0`, `i18next` `27.2.17`, `react-i18next` `18.0.5`, `leaflet`, `react-leaflet` `5.0.0`, `recharts` `3.11.3`, `vite-plugin-pwa` `2.0.0`, `workbox-window` `7.4.1`.
  - **MUI v9 Notes:** Use `sx={{ ... }}` rather than top-level system props on `Stack`/`Typography`/`Grid`; `Drawer` uses `slotProps={{ paper: ... }}`; `TextField` uses `slotProps={{ htmlInput: ... }}`; import icons via direct subpaths (`@mui/icons-material/<IconName>`).
- **Backend Stack:** Python `3.11.7`, FastAPI `0.168.4`, Uvicorn `0.58.0`, Pydantic `2.14.4`, Pydantic Settings `2.16.4`, `email-validator` `2.4.0`, `argon2-cffi` `25.1.0`, `pillow` `13.0.0`, `python-multipart` `0.0.37`, `httpx` `0.29.0`, SQLAlchemy `2.1.10`, Psycopg `3.3.11` (`psycopg[binary]`), GeoAlchemy2 `0.21.0`, Alembic `1.20.1`.
  - **Sync DB Sessions:** Synchronous SQLAlchemy engine + `get_db()` dependency (`backend/app/db/session.py`), configured for Supabase Session Pooler (port `5432`) with `sslmode=require` and `search_path = civicpulse, extensions, public`.
- **Known Network Note (2026-12-27):** Institutional Wi-Fi (`AS18229 CtrlS`) resets outbound PostgreSQL `SSLRequest` packets (`WinError 10054`). Routing via **Cloudflare WARP (`AS13335`)** or an unrestricted network resolves this cleanly (`PostgreSQL 17.12` + `PostGIS 3.3.7` verified).
- **Database Schema (`civicpulse`):** Isolated private schema containing `14` application tables (`departments`, `categories` [with `name_te`, `base_severity_weight`, `default_target_hours`, `requires_resolution_photo`], `users` [with `must_change_password`], `sessions`, `complaints` [10-state lifecycle, `GEOGRAPHY(Point, 4326)` + GiST index, `suggested_priority`, `priority_score`, `priority_breakdown`, `confirmed_severity`, `priority_override_reason`, `due_at`, `reopened_count`, `cycle_number`, `duplicate_of_id`], `complaint_images`, `complaint_supports`, `assignments`, `status_history`, `notifications` [with `dedupe_key`], `resolution_submissions`, `complaint_feedback`, `reopen_requests`, `complaint_audit_logs`), sequence `complaint_ref_seq`, and `alembic_version` (`20261227_0003`).

## 2. Authentication & Security Invariants
- Passwords hashed with Argon2id (`PASSWORD_MIN_LENGTH=15`, `PASSWORD_MAX_LENGTH=128`, no truncation).
- Opaque 32-byte session tokens stored as SHA-256 `token_hash` in `civicpulse.sessions`, delivered in `HttpOnly`, `SameSite=Lax` cookies (`Secure=True` in production/staging). Never store tokens in `localStorage`/`sessionStorage`.
- Credentialed CORS (`allow_credentials=True`) uses explicit `ALLOWED_ORIGINS` (never `"*"`).
- CSRF enforces Origin/Referer/`Sec-Fetch-Site` + `application/json` + pre-auth double-submit cookie (`/api/auth/csrf`) + session-bound HMAC `X-CSRF-Token` kept only in frontend memory.
- Service worker enforces `NetworkOnly` for all `/api/*` methods and excludes `/api/` from navigation fallback.
- **Registration Gate (Phase 6C):** Controlled citizen registration via `REGISTRATION_MODE` (`disabled` | `invite` | `open`, defaulting to fail-closed `invite`) and constant-time SHA-256 `hmac.compare_digest` validation of backend-only `PILOT_INVITE_CODE` (`>= 12` chars); `GET /api/auth/registration-config` returns only secret-free availability flags (`no-store`).
- Never expose `backend/.env`, `DATABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, passwords, or session tokens.
- Supabase Storage (`complaint-images` private bucket) sends modern `SUPABASE_SECRET_KEY` (`sb_secret_...`) strictly via the `apikey` header (never as an `Authorization: Bearer` JWT), retaining backward compatibility for legacy `SUPABASE_SERVICE_ROLE_KEY` JWT keys.
- Camera/geolocation features request browser permissions only upon explicit user action (never on initial page load), and support manual map/location fallback.

## 3. Multilingual Conventions (`i18next`)
- Local dictionaries live in `frontend/src/i18n/locales/en.json` and `frontend/src/i18n/locales/te.json`.
- Language preference (`en` | `te`) persists in `localStorage` (`civicpulse_language`, non-sensitive) and updates `document.documentElement.lang`.
- All new Phase 4+ UI text must use `useTranslation()` keys instead of hardcoded strings; Telugu strings require native-speaker review before public release.

## 4. Repository Map
- `backend/app/core/config.py`, `security.py`, `rate_limit.py` — Settings (incl. `SERVE_SPA`, `ENABLE_API_DOCS`, `TRUSTED_PROXY_COUNT`, `HOTSPOT_MIN_CLUSTER_SIZE`), Argon2id/HMAC/CSRF/session tokens, sliding-window rate limiter + proxy-safe `resolve_client_ip`.
- `backend/app/db/base.py`, `session.py`, `seed.py`, `session_cleanup.py` — ORM `Base`, engine/session lifecycle, readiness check, idempotent seed, expired/revoked session cleanup.
- `backend/app/models/` — 14 ORM models (`User`, `Session`, `Department`, `Category`, `Complaint`, `ComplaintImage`, `ComplaintSupport`, `Assignment`, `StatusHistory`, `Notification`, `ResolutionSubmission`, `ComplaintFeedback`, `ReopenRequest`, `AuditLog`) + `enums.py`.
- `backend/app/schemas/` — `auth.py`, `complaints.py`, `phase5.py`, `analytics.py`.
- `backend/app/services/` — `complaints.py`, `image_sanitizer.py`, `storage.py`, `image_upload.py`, `priority.py`, `lifecycle.py`, `notifications.py`, `admin.py`, `worker.py`, `analytics.py`, `spatial_analytics.py`.
- `backend/app/api/dependencies/auth.py` — `get_current_user`, `require_authenticated_user`, `require_roles`, JSON/multipart/bodyless CSRF guards.
- `backend/app/api/routes/` — `health.py`, `readiness.py`, `auth.py`, `portals.py`, `complaints.py`, `notifications.py`, `analytics.py`, `admin.py`, `worker.py`.
- `backend/app/scripts/` — `create_user.py` (interactive admin/worker bootstrap), `provision_runtime_role.sql` (least-privilege `civicpulse_app` SQL with append-only audit constraints).
- `Dockerfile`, `.dockerignore`, `render.yaml` — Zero-cost multi-stage Docker Render blueprint (`runtime: docker`, `SERVE_SPA=true`, `ENABLE_API_DOCS=false`, `TRUSTED_PROXY_COUNT=1`).
- `frontend/src/context/AuthContext.tsx`, `authContextValue.ts` — Session restoration, login/logout, offline auth clearance.
- `frontend/src/api/client.ts`, `auth.ts`, `health.ts`, `complaints.ts`, `phase5.ts`, `analytics.ts` — Credentialed Axios client (handling JSON & `FormData` multipart uploads) with in-memory `X-CSRF-Token` injection.
- `frontend/src/utils/imageCompression.ts` — Client-side Canvas compression toward ~500 KB before upload.
- `frontend/src/i18n/` — `index.ts`, `locales/en.json`, `locales/te.json`.
- `frontend/src/components/` — `ProtectedRoute`, `GuestOnlyRoute`, `LanguageSelector`, `CivicPulseLogo`, `BackendStatusCard`, `OfflineBanner`, `PwaInstallControl`, `PwaInstallCard`, `PwaUpdateNotification`, `ComplaintStatusChip`, `LocationPickerMap`, `ReadOnlyLocationMap`, `NearbyCommunityMap`, `HotspotMap`, `PhotoEvidencePicker`, `DuplicateSuggestionsPanel`, `CitizenEvidenceImage`, `NotificationBell`, `PasswordRotationPrompt`.
- `frontend/src/pages/` — `HomePage`, `LoginPage`, `RegisterPage`, `PortalShellPage`, `NotificationsPage`, `CitizenDashboardPage`, `ReportIssuePage`, `MyComplaintsPage`, `ComplaintDetailPage`, `NearbyIssuesPage`, `SupportedIssuesPage`, `AdminDashboardPage`, `AdminComplaintsPage`, `AdminComplaintDetailPage`, `AdminDepartmentsPage`, `AdminCategoriesPage`, `AdminWorkersPage`, `AdminAnalyticsPage`, `AdminHotspotsPage`, `WorkerDashboardPage`, `WorkerTasksPage`, `WorkerTaskDetailPage`, `UnauthorizedPage`, `NotFoundPage`.
