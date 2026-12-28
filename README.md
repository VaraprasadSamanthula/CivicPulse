# CivicPulse — Smart Civic Issue Management Platform

## 1. Project Overview

**CivicPulse** is a location-aware civic issue reporting and municipal coordination platform connecting **citizens**, **government authorities**, and **field workers**. It is being built as a modular monolithic full-stack web application on a zero-cost (`₹0`) infrastructure budget.

> **Current Status:** **Phases 1–7** (MVP completion, cross-portal refinements, and local release-readiness verification) are complete locally and against live Supabase (`PostgreSQL 17.12` / `PostGIS 3.3.7` at `20261227_0003` + private `complaint-images` Storage bucket). Includes PWA Foundation, Argon2id Auth/RBAC/i18n, Citizen Portal, Admin & Field Worker Operations, PostGIS Spatial Intelligence, Administrative Analytics, Security Hardening, and Zero-Cost Render Blueprint (`render.yaml` with `autoDeploy: false`). See [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md), [docs/CHECKPOINT.md](docs/CHECKPOINT.md), and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## 2. Problem Statement

Municipal and civic issue reporting is often fragmented across disconnected phone lines, email threads, and manual spreadsheets. Citizens lack visibility into whether reported issues (such as potholes, broken streetlights, or water leaks) are acknowledged or resolved, while municipal departments struggle with duplicate reports, manual triage, and limited field-level coordination.

---

## 3. Project Objectives

- Provide a unified, accessible web platform for reporting and tracking civic infrastructure issues.
- Capture accurate geographic coordinates and photographic evidence at the time of reporting.
- Detect nearby or duplicate complaints geospatially before dispatching field teams.
- Enable structured assignment across municipal departments and field workers.
- Offer transparent status tracking, notifications, and administrative analytics.

> **Controlled Demonstration Notice:** CivicPulse is currently a student-developed demonstration and testing prototype, not an officially authorized municipal service.

---

## 4. User Roles

| Role | Implemented Responsibilities |
|------|------------------------------|
| **Citizens** | Register (using a pilot invite code when enabled) / sign in, submit location-pinned civic complaints with photos, discover nearby issues, endorse community reports, submit feedback, and track status updates. |
| **Government Authorities** | Review incoming reports, consolidate duplicates, score priority, assign departments and field workers, verify resolutions, and monitor spatial & SLA analytics. |
| **Field Workers** | View assigned tasks, inspect site locations, upload resolution evidence photos, and update on-ground resolution progress. |

---

## 5. Implemented vs. Planned Features

### Implemented in Phase 1
- React + TypeScript + Vite frontend with a centralized Material UI (`@mui/material`) design system.
- Responsive CivicPulse landing page (`/`), navigation header, footer, and 404 fallback route (`*`) with extensible route constants for future portals.
- Centralized Axios API client (`/api` prefix) with Vite development proxy to FastAPI and normalized error handling.
- Modular FastAPI backend with Pydantic Settings environment configuration and restricted CORS defaults.
- Live backend health endpoint (`GET /api/health`) and automatic Swagger/OpenAPI documentation (`/docs`).
- Live frontend-to-backend connectivity indicator (`Checking connection`, `Backend connected`, `Backend unavailable`) with manual retry support.
- Automated backend tests (`pytest`) and frontend tests (`vitest` + React Testing Library), TypeScript checks, ESLint, and production build.

### Implemented in Phase 2
- Dedicated private PostgreSQL schema (`civicpulse`) and PostGIS extension configuration (`extensions` schema) with SQLAlchemy 2.x, Psycopg 3, GeoAlchemy2, and Alembic.
- Normalized relational + geospatial ORM models in `backend/app/models/`: `departments`, `categories`, `users`, `sessions`, `complaints` (`GEOGRAPHY(Point, 4326)` + GiST index), `complaint_images`, `assignments` (with single-active-assignment partial unique index), `status_history`, and `notifications`.
- Initial Alembic migration (`20261225_0001`) and idempotent reference data seed (`python -m app.db.seed`) for default municipal departments and the 7 core complaint categories.
- Database and PostGIS readiness endpoint (`GET /api/ready`) returning HTTP `200` when initialized or HTTP `503` when unconfigured/unavailable.
- Database architecture documentation and Mermaid ER diagram in [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md).
- Offline database unit tests (`backend/tests/test_database_unit.py`) and live PostgreSQL/PostGIS integration tests (`backend/tests/test_database_integration.py`).

### Implemented in PWA & Responsive UI/UX Foundation
- Installable Progressive Web App configured with `vite-plugin-pwa`, Web App Manifest (`standalone`, `#1D4ED8` theme, `#F8FAFC` background), and custom CivicPulse PNG icons (`192×192`, `512×512`, maskable `512×512`, Apple Touch `180×180`).
- Conservative Workbox service worker precaching static public shell/assets and `public/offline.html`, while enforcing `NetworkOnly` for all `/api/*` routes so live/private data is never cached.
- Non-intrusive prompt-based SW update notification (`Update Now` / `Later`), browser install prompt + Android/iOS/Desktop install guide (`PwaInstallControl`, `PwaInstallCard`), and live `OfflineBanner`.
- Mobile-first responsive navigation (`AppBar` + mobile `Drawer`), `44px` touch targets, and mobile safe-area inset support (`env(safe-area-inset-*)`). See [docs/PWA_GUIDE.md](docs/PWA_GUIDE.md).

### Implemented in Phase 3 (Authentication, RBAC & Multilingual UI)
- Argon2id password hashing (`argon2-cffi`, min 15 chars, max 128 chars), email normalization, and timing-equalized credential checks.
- Database-backed opaque sessions (`civicpulse.sessions` storing SHA-256 `token_hash`) delivered in `HttpOnly`, `SameSite=Lax` cookies (`POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/auth/csrf`, plus `app.db.session_cleanup`).
- Layered CSRF protection (Origin/Referer/`Sec-Fetch-Site`, `application/json`, pre-auth double-submit cookie, session-bound HMAC `X-CSRF-Token`), bounded in-memory rate limiting (`429`), and role-protected backend portal endpoints (`/api/portals/citizen`, `/api/portals/admin`, `/api/portals/worker`).
- Interactive privileged account bootstrap CLI (`python -m app.scripts.create_user`) for `admin` and `field_worker` provisioning without CLI passwords or hardcoded defaults.
- Frontend `AuthContext`, credentialed Axios client, protected & role-specific routes (`/login`, `/register`, `/citizen`, `/admin`, `/worker`, `/unauthorized`), and English/Telugu (`i18next` / `react-i18next`) UI translation with language switcher. See [docs/AUTHENTICATION.md](docs/AUTHENTICATION.md) and [docs/SECURITY.md](docs/SECURITY.md).

### Implemented in Phase 4 (Citizen Portal, Geolocation, Photos & Community Intelligence)
- Forward Alembic migration `20261227_0002`: `civicpulse.complaint_supports` (`uq_complaint_supports_complaint_user`), `civicpulse.complaint_ref_seq`, `complaints.department_id`, `complaints.is_community_visible`, `complaints.client_submission_key`, and `complaint_images` file metadata columns.
- Functional **Citizen Portal** (`/citizen`, `/citizen/report`, `/citizen/complaints`, `/citizen/complaints/:id`, `/citizen/nearby`, `/citizen/supported`) with route-level code splitting (`React.lazy`) and mobile bottom navigation.
- Idempotent complaint submission (`POST /api/complaints`) generating server-side `CP-YYYY-NNNNNN` references, auto-routing default departments, and recording initial `StatusHistory` atomically.
- Interactive **Leaflet + OpenStreetMap** pin selector (`LocationPickerMap`) with explicit **Use My Location**, manual coordinate fallback, configurable tiles (`VITE_MAP_TILE_URL`), and **Geospatial Duplicate Suggestions** (`POST /api/complaints/duplicate-suggestions` via PostGIS `ST_DWithin`).
- Privacy-safe **Nearby Community Issues** (`/api/community/nearby`) and **Community Support / Withdrawal** (`POST/DELETE /api/complaints/{id}/support`).
- Client-side photo compression (~500 KB) + server-side **Pillow** EXIF/GPS stripping and private **Supabase Storage** client (`complaint-images` bucket, owner-only streaming retrieval). See [docs/CITIZEN_PORTAL.md](docs/CITIZEN_PORTAL.md).

### Implemented in Phase 5 (Admin & Worker Portals, Smart Priority, Resolution & Feedback)
- Forward Alembic migration `20261227_0003`: `civicpulse.resolution_submissions`, `civicpulse.complaint_feedback`, `civicpulse.reopen_requests`, `civicpulse.complaint_audit_logs`, 10-state complaint lifecycle constraints, `dedupe_key` on `notifications`, bilingual category names (`name_te`) + SLA/photo rules, and `users.must_change_password`.
- **Administrator Portal** (`/admin`, `/admin/complaints`, `/admin/complaints/:id`, `/admin/departments`, `/admin/categories`, `/admin/workers`): Real dashboard metrics, search/filter/sort complaint triage, explainable `0–100` priority scoring & audited overrides, canonical duplicate linking (`duplicate_of_id`) & audited unlink, department/category CRUD/soft-disable, field worker provisioning/deactivation (revoking sessions & returning stranded tasks to `UNDER_REVIEW`), resolution verification (`approve` / `return_for_correction`), and reopen approvals.
- **Field Worker Portal** (`/worker`, `/worker/tasks`, `/worker/tasks/:id`): Live task summary, first-login temporary-password rotation (`POST /api/auth/change-password`), task start, and EXIF-stripped `RESOLUTION_EVIDENCE` uploads hidden from citizens until approved.
- **Citizen Post-Resolution Governance & Notifications:** Approved before/after resolution evidence display, overdue SLA indicators, 1–5 rating per resolution cycle, reopening requests within `REOPEN_WINDOW_DAYS`, and visibility-aware polled inbox (`/notifications` + header `NotificationBell`). See [docs/ADMIN_WORKER_OPERATIONS.md](docs/ADMIN_WORKER_OPERATIONS.md).

### Implemented in Phase 6 (Spatial Intelligence, Analytics, Hardening & Deployment Readiness)
- **PostGIS Spatial Hotspot Intelligence (`GET /api/admin/analytics/hotspots`):** Fixed-origin `ST_SnapToGrid` spatial clustering reusing `ix_complaints_location_gist`, `k >= 5` small-group privacy suppression, coarsened centroids, micro-bbox blocking (`>= 0.005°`), and interactive Leaflet `HotspotMap` (`/admin/analytics/hotspots`).
- **Administrative Operations & SLA Analytics (`/admin/analytics`):** 8 admin-only `Cache-Control: no-store` endpoints (`overview`, `trends`, `departments`, `categories`, `sla`, `feedback`, `workers`, `hotspots`) featuring Recharts trend/distribution charts, historical `StatusHistory` backlog reconstruction, explicit rejection/duplicate exclusion, missing `due_at` exclusion from SLA compliance, and low-sample-size disclosures. See [docs/ANALYTICS.md](docs/ANALYTICS.md).
- **Security Hardening & Zero-Cost Pilot Deployment (`https://civicpulse-pilot.onrender.com`):** Trusted-proxy IP extraction (`resolve_client_ip`, `TRUSTED_PROXY_COUNT`), security headers middleware (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, HSTS, scoped CSP), password/upload/analytics rate limiting, least-privilege `civicpulse_app` DB runtime role (`backend/app/scripts/provision_runtime_role.sql`), fail-closed `REGISTRATION_MODE` (`disabled` | `invite` | `testing` | `open`) with constant-time `PILOT_INVITE_CODE` validation, and same-origin `render.yaml` (`SERVE_SPA=true`) deployment. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/SECURITY.md](docs/SECURITY.md).

### Planned for Future Phases *(Not Yet Implemented)*
- Optional lightweight ML-assisted category triage after sufficient real historical pilot volume (Phase 7).

---

## 6. Finalized Technology Stack

### Active in Phases 1–6
- **Frontend:** React 19, TypeScript, Vite, Material UI (MUI), Emotion, React Router, Axios, `i18next`, `react-i18next`, Leaflet, React Leaflet (`5.0.0`), Recharts (`3.11.3`), `vite-plugin-pwa`, Workbox Window
- **Backend:** Python, FastAPI, Uvicorn, Pydantic, Pydantic Settings, `email-validator`, `argon2-cffi`, `pillow`, `python-multipart`
- **Database & Storage:** PostgreSQL (Supabase Free Plan), PostGIS, SQLAlchemy 2.x, Psycopg 3, GeoAlchemy2, Alembic, Supabase Storage REST Client (`httpx`)
- **Testing & Quality & Hosting:** Pytest, HTTPX, Vitest, React Testing Library, ESLint, TypeScript, Render Free Web Service (`runtime: docker`)

---

## 7. Current Project Architecture

CivicPulse follows a **Modular Monolithic Architecture** with strict frontend/backend separation:

- **Frontend (`frontend/`)**: Single-page React application served by Vite during development. All API calls go through a single Axios instance (`src/api/client.ts`) targeting `/api`, which Vite proxies to the FastAPI server (`http://localhost:8000`) to eliminate hardcoded production URLs.
- **Backend (`backend/`)**: FastAPI application created via `create_application()` in `app/main.py`, loading typed settings from `app/core/config.py` and mounting modular domain routers via `app/api/router.py`.

---

## 8. Project Folder Structure

```text
CivicPulse/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── health.py
│   │   │   │   └── readiness.py
│   │   │   ├── __init__.py
│   │   │   └── router.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   └── config.py
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── seed.py
│   │   │   └── session.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── assignment.py
│   │   │   ├── category.py
│   │   │   ├── complaint.py
│   │   │   ├── complaint_image.py
│   │   │   ├── department.py
│   │   │   ├── enums.py
│   │   │   ├── notification.py
│   │   │   ├── session.py
│   │   │   ├── status_history.py
│   │   │   └── user.py
│   │   ├── __init__.py
│   │   └── main.py
│   ├── migrations/
│   │   ├── versions/
│   │   │   └── 20261225_0001_initial_civicpulse_schema.py
│   │   ├── README
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_database_integration.py
│   │   ├── test_database_unit.py
│   │   └── test_health.py
│   ├── .env.example
│   ├── alembic.ini
│   ├── pytest.ini
│   └── requirements.txt
├── docs/
│   ├── AUTHENTICATION.md
│   ├── DATABASE_DESIGN.md
│   ├── PRODUCT_ROADMAP.md
│   ├── PROJECT_CONTEXT.md
│   ├── PROJECT_STATUS.md
│   ├── PWA_GUIDE.md
│   └── SECURITY.md
├── frontend/
│   ├── public/
│   │   ├── icons/
│   │   │   ├── apple-touch-icon-180x180.png
│   │   │   ├── icon-192x192.png
│   │   │   ├── icon-512x512.png
│   │   │   └── icon-maskable-512x512.png
│   │   ├── favicon.svg
│   │   └── offline.html
│   ├── src/
│   │   ├── api/
│   │   │   ├── client.ts
│   │   │   └── health.ts
│   │   ├── components/
│   │   │   ├── BackendStatusCard.tsx
│   │   │   ├── CivicPulseLogo.tsx
│   │   │   ├── OfflineBanner.tsx
│   │   │   ├── PwaInstallCard.tsx
│   │   │   ├── PwaInstallControl.tsx
│   │   │   └── PwaUpdateNotification.tsx
│   │   ├── hooks/
│   │   │   ├── useOnlineStatus.ts
│   │   │   └── usePwaInstall.ts
│   │   ├── layouts/
│   │   │   └── MainLayout.tsx
│   │   ├── pages/
│   │   │   ├── HomePage.tsx
│   │   │   └── NotFoundPage.tsx
│   │   ├── routes/
│   │   │   ├── AppRoutes.tsx
│   │   │   └── routePaths.ts
│   │   ├── test/
│   │   │   ├── mocks/
│   │   │   │   └── pwaRegisterReact.ts
│   │   │   ├── App.test.tsx
│   │   │   └── setup.ts
│   │   ├── theme/
│   │   │   └── theme.ts
│   │   ├── types/
│   │   │   └── health.ts
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── vite-env.d.ts
│   ├── .env.example
│   ├── eslint.config.js
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.app.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   ├── vite.config.ts
│   └── vitest.config.ts
├── .gitignore
└── README.md
```

---

## 9. Software Prerequisites

- **Node.js:** v20+ recommended (verified with `v24.16.0`)
- **npm:** v10+ recommended (verified with `11.13.0`)
- **Python:** 3.11+ (verified with `3.11.7`)
- **Git:** 2.40+ (verified with `2.50.1`)
- **Database (for live migrations/tests):** Free Supabase project with PostgreSQL and PostGIS enabled in `extensions` schema

---

## 10. Installation Instructions

Clone the repository and enter the project directory:

```bash
git clone https://github.com/VaraprasadSamanthula/CivicPulse.git
cd CivicPulse
```

---

## 11. Backend Setup Instructions

### Windows (PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Linux / macOS (bash/zsh)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## 12. Frontend Setup Instructions

From the repository root (works on Windows, Linux, and macOS):

```bash
cd frontend
npm install
```

---

## 13. Environment Configuration

Both services use `.env.example` templates and run cleanly with safe local defaults without creating `.env` files. Never commit real `.env` files.

### Backend (`backend/.env.example`)
Copy `backend/.env.example` to `backend/.env` and configure your Supabase Session Pooler (port `5432`) connection string for database migrations and readiness checks:

```env
APP_NAME=CivicPulse
APP_VERSION=0.1.0
ENVIRONMENT=development
DEBUG=false
API_PREFIX=/api
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

DATABASE_URL=postgresql+psycopg://<db_user>:<db_password>@<pooler_host>:5432/postgres
DATABASE_MIGRATION_URL=
DATABASE_SCHEMA=civicpulse
POSTGIS_SCHEMA=extensions
DATABASE_SSL_MODE=require
DATABASE_SSL_ROOT_CERT=
DATABASE_CONNECT_TIMEOUT=10
DATABASE_POOL_SIZE=5
DATABASE_MAX_OVERFLOW=5
DATABASE_POOL_TIMEOUT=30
DATABASE_POOL_RECYCLE=1800
DATABASE_POOL_PRE_PING=true
```

### Frontend (`frontend/.env.example`)
Copy `frontend/.env.example` to `frontend/.env.local` if local overrides are needed:

```env
VITE_API_BASE_URL=/api
VITE_API_PROXY_TARGET=http://localhost:8000
```

---

## 14. Local Startup Commands

Run the backend and frontend in two separate terminals.

### Terminal 1 — Start Backend (Port 8000)

**Windows (PowerShell):**
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Linux / macOS:**
```bash
cd backend
./.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Terminal 2 — Start Frontend (Port 5173) or Production Preview (Port 4173)

**Development server (Windows / Linux / macOS):**
```bash
cd frontend
npm run dev
```

**Production PWA preview (after `npm run build`):**
```bash
cd frontend
npm run build
npm run preview
```

### Local Development URLs
- **Frontend (Dev):** http://localhost:5173
- **Frontend (PWA Production Preview):** http://localhost:4173
- **Backend Base:** http://localhost:8000
- **Health Endpoint (Liveness):** http://localhost:8000/api/health
- **Readiness Endpoint (PostgreSQL + PostGIS):** http://localhost:8000/api/ready
- **Swagger UI:** http://localhost:8000/docs

### Database Migrations & Seeding (Phase 2)
See [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) for Supabase Free Plan provisioning instructions. Once `DATABASE_URL` is configured in `backend/.env`:

**Windows (PowerShell):**
```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
```

**Linux / macOS:**
```bash
cd backend
./.venv/bin/alembic upgrade head
./.venv/bin/python -m app.db.seed
```

---

## 15. API Documentation URL

FastAPI's interactive OpenAPI documentation is available while the backend is running:

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **OpenAPI Schema:** http://localhost:8000/openapi.json

---

## 16. Testing Instructions

### Backend Tests (Pytest)
Offline unit tests (`test_health.py` and `test_database_unit.py`) run without a database. Live PostgreSQL/PostGIS integration tests (`test_database_integration.py`) automatically run when `DATABASE_URL` is configured and skip cleanly otherwise.

**Windows (PowerShell):**
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

**Linux / macOS:**
```bash
cd backend
./.venv/bin/python -m pytest -v
```

### Frontend Checks, Tests, and Production Build

**Windows / Linux / macOS:**
```bash
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

---

## 17. Current Development Status

- **Phase 1 (Foundation):** Completed.
- **Phase 2 (Database Architecture & Cloud Supabase + PWA Foundation):** Completed (`PostgreSQL 17.12`, `PostGIS 3.3.7`, Alembic `20261225_0001`, idempotent seed, `GET /api/ready` `200`, installable PWA).
- **Phase 3 (Authentication, RBAC & Multilingual Foundation):** Completed (Argon2id, database sessions, CSRF, rate limiting, RBAC portals, CLI bootstrap, English/Telugu UI). See [docs/AUTHENTICATION.md](docs/AUTHENTICATION.md), [docs/SECURITY.md](docs/SECURITY.md), and [docs/PRODUCT_ROADMAP.md](docs/PRODUCT_ROADMAP.md).
- **Phase 4 (Citizen Portal, Geolocation, Photo Evidence & Community Intelligence):** Completed and verified against live Supabase PostgreSQL/PostGIS (`20261227_0002`) and private Supabase Storage (`complaint-images`, `public=False`, `SUPABASE_SECRET_KEY` `apikey` header). See [docs/CITIZEN_PORTAL.md](docs/CITIZEN_PORTAL.md).
- **Phase 5 (Administrator Portal, Field Worker Portal, Smart Priority, Resolution & Feedback):** Completed and verified against live Supabase (`20261227_0003`, `37` passing backend tests across unit + live integration runs, `18` passing frontend tests, clean `typecheck`/`lint`/`build`, and verified live E2E resolution storage cleanup). See [docs/ADMIN_WORKER_OPERATIONS.md](docs/ADMIN_WORKER_OPERATIONS.md).
- **Phase 6 (Spatial Intelligence, Analytics, Security Hardening & Pilot Deployment):** Implemented and verified (`27` backend offline unit tests + `20` live PostgreSQL/PostGIS/Storage integration tests = `47` passing backend tests; `22` passing frontend tests across `5` files; clean `typecheck`/`lint`/`vite build` with `PWA v2.0.0` & `578` bilingual keys; isolated Chrome CDP walkthrough + `SERVE_SPA=true` Workbox cache-privacy check passed). Multi-stage `Dockerfile` + `render.yaml`, `ENABLE_API_DOCS=false` production default, fail-closed `REGISTRATION_MODE` / `PILOT_INVITE_CODE` invite gate, least-privilege `civicpulse_app` DB runtime role, and live Render baseline HTTPS deployment at `https://civicpulse-pilot.onrender.com` verified. See [docs/ANALYTICS.md](docs/ANALYTICS.md), [docs/SECURITY.md](docs/SECURITY.md), and [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## 18. Future Development Phases

- **Remaining Pilot Pre-Release Checks:** Set `PILOT_INVITE_CODE` in Render and redeploy `civicpulse-pilot`, optionally execute temporary test record cleanup SQL, complete physical mobile HTTPS PWA verification, and perform native-speaker Telugu review.
- **Phase 7+ (Optional):** Lightweight ML-assisted category suggestions once real pilot history justifies it.
