# CivicPulse — Spatial Intelligence & Administrative Analytics Architecture

## 1. Overview

Phase 6 introduces real, database-driven administrative operations analytics (`backend/app/services/analytics.py`) and privacy-preserving PostGIS spatial hotspot intelligence (`backend/app/services/spatial_analytics.py`) without external AI, paid map APIs, Redis, or separate analytics stores.

All `/api/admin/analytics/*` endpoints enforce `require_roles(UserRole.ADMIN)`, `Cache-Control: no-store`, bounded date spans (`ANALYTICS_MAX_DAYS_SPAN = 365`), and sliding-window rate limiting (`60 req / 60s`).

---

## 2. PostGIS Spatial Hotspot Clustering & Privacy Suppression

- **Spatial Column & Index Reused:** `civicpulse.complaints.location` (`GEOGRAPHY(Point, 4326)`) indexed via `ix_complaints_location_gist`.
- **Clustering Algorithm:** Fixed-origin `ST_SnapToGrid(cast(location, Geometry), 0.0, 0.0, grid_deg, grid_deg)` with configurable cell sizes (`250 m`–`5000 m`, default `500 m`).
- **Why Fixed Origin Snapping:** Snapping cells to a deterministic origin prevents filter/bbox differencing attacks from shifting grid boundaries to isolate sparse points.
- **Privacy Suppression Rules (`HOTSPOT_MIN_CLUSTER_SIZE = 5`):**
  1. Grid cells containing `< 5` matching complaints are omitted from cluster lists (`suppressed_cluster_count` reports only the count of suppressed cells).
  2. Centroids of visible clusters are coarsened to 3 decimal places (~110 m).
  3. If an area/filter query matches `< 5` total complaints (including `0`), `privacy_suppressed = True` returns an identical response (`clusters = []`, `summary = null`, `suppressed_cluster_count = 0`) so differencing narrow date/bbox/category slices cannot distinguish `0` from `1..4` complaints.
  4. Optional bounding boxes require all 4 coordinates, minimum span `>= 0.005°` (~550 m, blocking single-house micro-bboxes), and maximum span `<= 10.0°` (preventing unbounded full-globe scans).
  5. Citizen identities, emails, individual complaint IDs, descriptions, internal notes, and raw coordinates are **never** returned.
  6. **Honest Remaining Limitation:** Admin analytics are restricted strictly to authenticated `admin` roles who already have legitimate operational access to complaints. When `total_area_count >= 5`, area `summary` totals (`active`, `resolved`, `overdue`) remain unrounded operational figures.

---

## 3. Canonical Metric Definitions

| Metric / Domain | Definition & Safeguards |
|---|---|
| **Active Workload** | `status IN ('REPORTED', 'UNDER_REVIEW', 'ASSIGNED', 'IN_PROGRESS', 'PENDING_VERIFICATION', 'REOPENED')` |
| **Excluded Statuses** | `REJECTED` and `DUPLICATE` are always excluded from resolution and SLA compliance denominators so invalid/duplicate complaints never inflate success metrics. |
| **Historical Backlog (`trends`)** | Reconstructed per bucket boundary using each complaint's chronologically latest `civicpulse.status_history` state at or before `bucket_end` — never copying current status backward. |
| **SLA Compliance (`sla`)** | Percentage of `RESOLVED`/`CLOSED` complaints with `resolved_at <= due_at` computed strictly over complaints that actually have both `due_at` and `resolved_at` (`sla_evaluable_resolved_count`). Missing `due_at` records are reported separately and **never** treated as compliant. Returns `null` when evaluable count is `0`. |
| **Department Comparison** | Reports `assigned_complaints`, `active_workload`, `completed_complaints`, `pending_verification`, `overdue_complaints`, `avg_resolution_hours`, `sla_compliance_percent`, and `avg_feedback_rating` alongside `low_sample_warning` when volume `< 3` so small departments are not unfairly ranked. |
| **Citizen Feedback (`feedback`)** | Cycle-scoped `1–5` ratings from `civicpulse.complaint_feedback` (one rating per citizen per resolution cycle). |
| **Worker Workload (`workers`)** | Admin-only active counts + verified/returned `resolution_submissions` counts (no employee GPS tracking and no public ranking). |

---

## 4. API Endpoints (`GET /api/admin/analytics/*`)

| Endpoint | Purpose | Key Query Parameters |
|---|---|---|
| `/api/admin/analytics/overview` | Period & all-time complaint counts + eligible resolution rate | `date_from`, `date_to`, `category_id`, `department_id` |
| `/api/admin/analytics/trends` | Reported, resolved, reopened, and historical `StatusHistory` backlog series | `+ granularity (day \| week \| month)` |
| `/api/admin/analytics/departments` | Department workload, SLA compliance, avg resolution hours, feedback rating | `date_from`, `date_to`, `category_id`, `department_id` |
| `/api/admin/analytics/categories` | Category distribution, active/resolved/overdue counts, target SLA hours | `date_from`, `date_to`, `category_id`, `department_id` |
| `/api/admin/analytics/sla` | Explicit on-time/late/missing-due breakdown + reopen & reassignment counts | `date_from`, `date_to`, `category_id`, `department_id` |
| `/api/admin/analytics/feedback` | Average rating, `1–5` star histogram, monthly feedback trend | `date_from`, `date_to`, `category_id`, `department_id` |
| `/api/admin/analytics/workers` | Admin-only worker task counts and verification/return totals | `date_from`, `date_to`, `category_id`, `department_id` |
| `/api/admin/analytics/hotspots` | PostGIS spatial grid clusters + privacy-suppressed area summary | `+ status_scope, grid_size_meters, min_lat, max_lat, min_lon, max_lon` |
