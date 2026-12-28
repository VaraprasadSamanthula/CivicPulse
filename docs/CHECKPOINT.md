# CivicPulse — Development Checkpoint

**Last Updated:** 2026-12-28
**Last Completed Task:** Phase 7 Feature Completion, Cross-Portal Route/UX Fixes, Full `52`-Test Backend & `25`-Test Frontend Regression, and Production-Like `SERVE_SPA=true` Chrome CDP Readiness Audit (Pushed to `main`, Render Redeploy Held)

## 1. Current Implementation State
- **Database Schema & Migrations:** Live Supabase PostgreSQL `17.12` + PostGIS `3.3.7` in `extensions`, private schema `civicpulse`, Alembic head **`20261227_0003`** (`14` application tables + `alembic_version`; `6` departments, `7` bilingual categories). No new migration required.
- **Git Baseline & Least-Privilege Runtime Role (`VERIFIED LIVE`):**
  - Baseline commit `397c2b6337f8a4743ee668ebe0e2c3d340086fdc` (`feat: complete CivicPulse MVP phases 1-6`) pushed cleanly to `origin/main` (`backend/.env` excluded).
  - Security checkpoint `1b336e90a3b903b4083f1d35f3349bf5f9a354b3` (`fix(security): verify least-privilege database runtime role`) pushed cleanly to `origin/main` ahead of Render deployment.
- **Live Render Deployed State Probe (`https://civicpulse-pilot.onrender.com`):**
  - Confirmed live `GET /api/auth/registration-config` returns `{"registration_available":true,"invite_code_required":false,"password_min_length":8,"require_password_complexity":true}` while live `Content-Security-Policy` still omits `https://tile.openstreetmap.org` (`38aae4e` deployed; `12e3906`, `df09854`, and final blocker resolution await owner-triggered manual Render deploy).
  - Previous live check on `15d7e7e` also confirmed `GET /api/health` (`200`), `GET /api/ready` (`200`, PostgreSQL + PostGIS available), `/docs` + `/openapi.json` (`404`), CORS, CSRF (`403`), role-escalation rejection (`422`), and generic login `401`.
- **Phase 7 Cross-Portal Fixes & Readiness (`2026-12-28`):**
  - Fixed React route keying across shared views in `AppRoutes.tsx` (`AdminComplaintsPage` for `/admin/complaints`, `/admin/assignments`, `/admin/verification`, and `WorkerTasksPage` for `/worker/tasks`, `/worker/history`) so tab/navigation switches reset filters cleanly.
  - Added `department_name` to `WorkerDashboardResponse` (`backend/app/schemas/phase5.py`, `backend/app/services/worker.py`) and rendered the assigned department chip + email chip on `WorkerDashboardPage.tsx`.
  - Extracted shared `ChangePasswordForm.tsx` and added voluntary `AccountPasswordDialogButton.tsx` across `CitizenDashboardPage`, `AdminDashboardPage`, and `WorkerDashboardPage`, reusing `POST /api/auth/change-password` and adapting cleanly to `/api/auth/registration-config` policy length.
  - Updated `nav.phaseBadge` and `portals.phaseNotice` in English/Telugu (`598` symmetric keys) and added unit + Vitest regressions.
  - **OpenStreetMap Production Tile Fix Verified Locally (`SERVE_SPA=true` + Live `tile.openstreetmap.org`):** Live Chrome CDP probe against `https://civicpulse-pilot.onrender.com` proved `APP_CSP_POLICY` (`https://*.tile.openstreetmap.org`) blocked `https://tile.openstreetmap.org/{z}/{x}/{y}.png`, fixed in `12e3906` (`https://tile.openstreetmap.org` permitted alongside wildcard subdomains + `tileload` banner recovery in all 4 Leaflet components).

## 2. Verified Checks & Audits (2026-12-28)
- **Backend Unit (`pytest -m "not integration" -v`):** **`31 passed, 22 deselected`** (`10.55s`; added `test_change_password_policy_matrix_across_roles_and_modes` with exact `7`/`8`/`14`/`15`-char boundaries across all 4 modes); `pip check`: `No broken requirements found`.
- **Backend Live Integration (`pytest tests/test_auth_integration.py -v` + full suite):** **`9 passed`** (`60.76s`) post-`auth.py` fix, alongside **`22 passed, 30 deselected`** across the full integration suite under `civicpulse_app` (leaving `users: 10`, `complaints: 4` untouched).
- **Frontend Pipeline (`npm run typecheck; lint; vitest run; build`):** `tsc -b` `0` errors, `eslint` `0` errors, `vitest run` **`5` files / `26` tests passed** (`30.52s`), `vite build` `PWA v2.0.0` (`61` precache entries, `1661.81 KiB`), `en.json`/`te.json` parity (`598` keys, `0` diffs), `npm audit --omit=dev` (`0` runtime vulnerabilities).
- **Final Release Blocker Resolution:** Aligned `/api/auth/change-password` (`auth.py`) with `settings.citizen_pilot_password_policy_required` across `REGISTRATION_MODE=disabled`, confirmed `2/2` evidence images (`180×140` `image/png`, `200`, `Cache-Control: no-store`, `0` console errors) render in Chrome CDP across Citizen, Admin, and Field Worker (`verify_evidence_images_cdp.py`), verified `civicpulse_app` DDL restriction preserved at `20261227_0003`, and confirmed local Docker build remains **BLOCKED** (`DOCKER_NOT_INSTALLED`).

## 3. Approval Gates & Pending Owner Operations
1. **Render Manual Redeploy (`civicpulse-pilot` — HELD BY RULE):** Trigger **Manual Deploy -> Deploy latest commit** on Render Dashboard ONLY when ready to promote both the OpenStreetMap CSP fix (`12e3906`) and Phase 7 portal improvements (`render.yaml` keeps `autoDeploy: false`, and restore `REGISTRATION_MODE=invite` before open pilot sharing).
2. **Physical Mobile HTTPS PWA & Native Telugu Review:** Pending owner verification on real Android/iOS hardware after deploy.
3. **Supabase Temporary Verification Data Owner Purge:** Optional UUID-scoped owner SQL cleanup remains at the owner's discretion.

## 4. Exact Next Action
When ready to release the combined local changes, manually trigger **Deploy latest commit** on Render `civicpulse-pilot` (`autoDeploy: false` preserved) and verify live production maps, Android/iOS PWA install, and Telugu localization.
