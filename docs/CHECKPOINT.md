# CivicPulse — Development Checkpoint

**Last Updated:** 2026-12-28
**Last Completed Task:** Phase 6C Temporary `REGISTRATION_MODE=testing` Implemented & Verified Locally (`29` Unit + `9` Auth Integration + `24` Frontend Tests Passed; `autoDeploy: false` Preserved)

## 1. Current Implementation State
- **Database Schema & Migrations:** Live Supabase PostgreSQL `17.12` + PostGIS `3.3.7` in `extensions`, private schema `civicpulse`, Alembic head **`20261227_0003`** (`14` application tables + `alembic_version`; `6` departments, `7` bilingual categories). No new migration required.
- **Git Baseline & Least-Privilege Runtime Role (`VERIFIED LIVE`):**
  - Baseline commit `397c2b6337f8a4743ee668ebe0e2c3d340086fdc` (`feat: complete CivicPulse MVP phases 1-6`) pushed cleanly to `origin/main` (`backend/.env` excluded).
  - Security checkpoint `1b336e90a3b903b4083f1d35f3349bf5f9a354b3` (`fix(security): verify least-privilege database runtime role`) pushed cleanly to `origin/main` ahead of Render deployment.
- **Live Render Production Verification (`https://civicpulse-pilot.onrender.com` @ `15d7e7e`):**
  - Confirmed deployed commit matches `15d7e7e39f0447f53263b2dc11b166c41911348c` via live `/api/auth/registration-config` schema (`{"registration_available":true,"invite_code_required":true,"password_min_length":8,"require_password_complexity":true}`), updated homepage/demo copy, and updated `54`-entry SW precache.
  - Verified live `GET /api/health` (`200`), `GET /api/ready` (`200`, PostgreSQL + PostGIS available), `/docs` + `/openapi.json` (`404`), CORS (`https://civicpulse-pilot.onrender.com` allowed; `https://evil.example` omitted), CSRF enforcement (`403`), role-escalation rejection (`422`), missing/invalid invite rejections (`403`), and generic login `401`.
  - Verified live headless Chrome CDP (`1280x800` & `390x844`): updated homepage copy + demo notice, outdated Phase 4/5 copy absent, live 5-item password checklist green checkmarks (`MyTown#26`), weak-password warning (`Password@123`), show/hide password toggle, client-side prevention (`0` invalid POSTs), Telugu switch (`lang="te"`, `hasRawKeyLeak: false`), `0` overflow, `0` console/JS/network errors, Workbox `cachedApiUrls=[]`, and `0` backend secrets in fetched live JS bundle.
  - **Temporary Testing Registration Mode Added Locally:** Added `REGISTRATION_MODE=testing` (`config.py`, `auth.py`, `RegisterPage.tsx`, `en.json`/`te.json` `595` keys) permitting temporary citizen signups without `PILOT_INVITE_CODE` while preserving `8`-char complexity + weak-password denial, CSRF, rate limits, role-escalation checks, `15`-char admin/worker/`open` rules, and `invite` mode fail-closed default. Switching Render to `testing` allows anyone reaching the public URL to attempt citizen registration — keep strictly temporary and restore `invite` before pilot launch.
- **Security & SQL Hardening Completed:**
  - `ENABLE_API_DOCS` defaults to `False` in `production`/`staging` (`404` on `/docs`, `/redoc`, `/openapi.json`).
  - `backend/app/scripts/provision_runtime_role.sql` grants `CONNECT`, schema `USAGE` (`civicpulse`, `extensions`), operational DML, and **append-only `SELECT, INSERT`** on `status_history` & `complaint_audit_logs` (`SELECT`-only on `alembic_version`).
  - `spatial_analytics.py` returns indistinguishable `privacy_suppressed = True` output for `0..4` matches (`suppressed_cluster_count = 0`).
  - Multi-stage `Dockerfile` + `.dockerignore` + `render.yaml` (`runtime: docker`, `plan: free`) build Node 22 Vite PWA + Python 3.11 FastAPI (`--workers 1`, non-root `civicpulse` user).

## 2. Verified Checks & Audits (2026-12-28)
- **Backend Unit (`pytest -m "not integration" -v`):** **`29 passed, 22 deselected`** (`9.59s`; includes `test_testing_registration_mode_settings_and_endpoint_contract`).
- **Backend Live Auth Integration (`pytest tests/test_auth_integration.py -v`):** **`9 passed`** (`68.71s`; includes `test_testing_registration_mode_live_lifecycle` verifying 8-char `"Town#26a"`, 7-char/weak rejections, duplicate `409`, role escalation `422`, password change, and `invite`/`open`/`disabled` preservation). *(Prior unmodified Phase 2/4/5/6 live suites: `database: 5`, `complaints: 4`, `phase5: 2`, `phase6: 2` = `13` tests.)*
- **Frontend Pipeline (`npm run typecheck; lint; test; build`):** `tsc -b` `0` errors, `eslint` `0` errors, `vitest run` **`5` files / `24` tests passed** (`40.95s`), `vite build` `PWA v2.0.0` (`60` precache entries, `1658.40 KiB`), `en.json`/`te.json` parity (`595` keys, `0` missing/mismatched).
- **Live Render Browser CDP (`verify_prod_6c_browser.py` @ `15d7e7e`):** Verified homepage copy, demo notice, live 5-item checklist, weak-password warning, toggle, Telugu switch, mobile `390x844` `0` overflow, Workbox `cachedApiUrls=[]`, `0` console/JS/network errors.

## 3. Approval Gates & Pending Owner Operations
1. **Git Phase 6C Testing-Mode Commit & Push (`main`):** Authorized to push to `origin/main` (`render.yaml` has `autoDeploy: false`, so pushing does not auto-redeploy Render).
2. **Render Temporary `REGISTRATION_MODE=testing` Switch & Redeploy:** Owner updates `REGISTRATION_MODE=testing` in `civicpulse-pilot` Environment and manually triggers **Deploy latest commit** when ready to open temporary citizen self-registration (switch back to `REGISTRATION_MODE=invite` afterward).
3. **User-Assisted Live Signup, Physical Mobile PWA & Native Telugu Review:** Pending owner verification.
4. **Supabase Temporary Verification Data Owner Purge:** Temp images & sessions already deleted and 4 temp users deactivated; optional UUID-scoped owner SQL cleanup (`87eccfb2-2562-4a80-8d94-9f6b2e30cd3f`) awaits explicit owner execution.

## 4. Exact Next Action
Push the verified `REGISTRATION_MODE=testing` changes to `origin/main`, let owner set `REGISTRATION_MODE=testing` on Render & manually redeploy `civicpulse-pilot` for temporary citizen testing, then restore `REGISTRATION_MODE=invite` before final pilot launch. Do **not** begin Phase 7.
