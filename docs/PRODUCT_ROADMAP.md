# CivicPulse — Product Roadmap & Planned Capabilities

**Tagline:** *Report Together. Resolve Smarter.*

CivicPulse is designed as a community-driven civic intelligence and issue resolution platform for a single participating organization pilot (with no official government affiliation or authorized municipal integration claimed unless formally established).

---

## Implemented Foundation (Phases 1–5)

- **Phase 1 — Foundation:** React 19 + TypeScript + Vite + Material UI frontend, modular FastAPI backend, `/api/health`, `/docs`, Axios `/api` proxy.
- **Phase 2 — Database & Cross-Platform PWA:** Supabase PostgreSQL 17.12 + PostGIS 3.3.7 (`civicpulse` private schema, `GEOGRAPHY(Point, 4326)`, GiST spatial index, core models, Alembic `20261225_0001`, idempotent reference seed, `/api/ready`), installable PWA manifest/icons, `NetworkOnly` `/api/*` service worker, and mobile-first responsive UI.
- **Phase 3 — Authentication, RBAC & Multilingual UI:** Argon2id password hashing, opaque SHA-256 database-backed sessions via HTTP-only cookies, CSRF + rate-limit controls, `citizen`/`admin`/`field_worker` backend authorization, interactive admin/worker bootstrap CLI, protected React routes, and English + Telugu (`i18next`/`react-i18next`) support.
- **Phase 4 — Citizen Portal, Geolocation, Photo Evidence & Community Intelligence:** Alembic `20261227_0002`, Citizen Dashboard (`/citizen`), Smart Complaint Reporting (`/citizen/report`) with idempotent submission & auto-routed department, Leaflet + OpenStreetMap picker, PostGIS `ST_DWithin` 50m duplicate suggestions, privacy-safe Nearby Issues (`/citizen/nearby`), community support & withdrawal (`/citizen/supported`), complaint history/tracking (`/citizen/complaints`, `/citizen/complaints/:id`), and Pillow EXIF-stripped private photo uploads verified against live Supabase Storage (`complaint-images`, `public=False`, `SUPABASE_SECRET_KEY`).
- **Phase 5 — Admin & Field Worker Portals, Intelligent Priority, Resolution Verification & Feedback:** Alembic `20261227_0003` (`resolution_submissions`, `complaint_feedback`, `reopen_requests`, `complaint_audit_logs`), formal 10-state lifecycle machine, explainable `0–100` priority scoring & audited overrides, duplicate linking (`duplicate_of_id` + cycle prevention + audited unlink), department/category/worker governance with first-login password rotation, field worker task & EXIF-stripped `RESOLUTION_EVIDENCE` submission, admin resolution approval/return, citizen 1–5 feedback & controlled reopening, overdue escalation evaluation, and visibility-aware in-app notification polling. See [docs/ADMIN_WORKER_OPERATIONS.md](docs/ADMIN_WORKER_OPERATIONS.md).

---

## Planned Product Differentiators & Phase Status

| # | Capability | Phase / Status | Notes |
|---|---|---|---|
| 1 | **Geospatial duplicate complaint suggestions** | Phase 4 (Implemented) + Phase 5 (Admin Linking) | PostGIS `ST_DWithin` radius + category + lookback + keyword similarity during citizen submission; admin canonical duplicate linking & unlink in Phase 5. |
| 2 | **Community support for existing complaints** | Phase 4 (Implemented) | Authenticated citizens can endorse/withdraw community-visible unresolved issues (1 per user, no self-support). |
| 3 | **Low-bandwidth mobile-first design** | Ongoing (Phases 4–5 Active) | Client-side Canvas photo compression (~500 KB), lazy route bundles, mobile bottom nav, and offline guidance. |
| 4 | **Secure and privacy-aware public complaint info** | Phase 4 (Implemented) | Consented summaries expose category, status, coarse ~110 m zone, and support count without reporter PII. |
| 5 | **English and Telugu accessibility** | Phases 3–5 (Implemented) | `i18next` foundation + Phase 4/5 localized dictionaries & bilingual category names (`name_te`, with native-speaker review pending). |
| 6 | **Explainable severity and priority scoring** | Phase 5 (Implemented) | Deterministic `0–100` scoring engine combining category weight, admin severity, community support (capped), age/SLA pressure, and reopen history, plus audited overrides. |
| 7 | **Configurable local departments and civic categories** | Phase 5 (Implemented) | Admin management UI (`/admin/departments`, `/admin/categories`, `/admin/workers`) with severity weights, SLA target hours, and worker provisioning. |
| 8 | **Evidence-based complaint resolution** | Phase 5 (Implemented) | Field workers submit `RESOLUTION_EVIDENCE` photos & notes verified by administrators before approval (`ComplaintDetailPage` displays approved before/after evidence). |
| 9 | **Citizen feedback and complaint reopening** | Phase 5 (Implemented) | 1–5 citizen rating per resolution cycle and admin-reviewed reopening requests within configurable `REOPEN_WINDOW_DAYS`. |
| 10 | **Geographic hotspots and department analytics** | Phase 6 (Implemented) | PostGIS `ST_SnapToGrid` spatial clustering (`k >= 5` suppression), historical `StatusHistory` backlog trends, SLA/feedback/worker dashboards via Recharts & Leaflet. |
| 11 | **Free and customizable small-organization pilot deployment** | Phase 6 (Configured) | ₹0 same-origin Render blueprint (`render.yaml`, `SERVE_SPA=true`) + Supabase Free Plan + `provision_runtime_role.sql` (deployment pending user approval). |
| 12 | **Lightweight multilingual category suggestions, voice dictation & TF-IDF duplicates** | Phase 8A (Implemented) | Zero-cost English/Telugu cue classifier (`category_classifier.py`) with `CategoryClassifierProtocol` ML upgrade hook, browser Web Speech API voice input (`VoiceDescriptionControls`), and PostGIS + pure-Python TF-IDF duplicate ranking (`docs/INTELLIGENT_REPORTING.md`). |
