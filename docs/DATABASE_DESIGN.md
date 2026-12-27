# CivicPulse — Database Architecture & PostgreSQL/PostGIS Design

## 1. Overview

CivicPulse uses **PostgreSQL** with **PostGIS** (hosted on Supabase Free Plan) accessed exclusively through the FastAPI backend via synchronous **SQLAlchemy 2.x**, **Psycopg 3**, **GeoAlchemy2**, and **Alembic** migrations.

All application tables and Alembic version metadata live inside a dedicated private schema named `civicpulse` rather than `public`, keeping CivicPulse isolated from Supabase's system schemas (`auth`, `storage`, `realtime`) and preventing exposure via the Supabase Data API.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    departments ||--o{ users : "employs / scopes"
    departments ||--o{ categories : "default handler for"
    departments ||--o{ assignments : "assigned to"

    users ||--o{ sessions : "authenticates via"
    users ||--o{ complaints : "reports"
    users ||--o{ complaint_images : "uploads"
    users ||--o{ assignments : "assigned as field worker"
    users ||--o{ assignments : "dispatches as admin"
    users ||--o{ status_history : "records status change"
    users ||--o{ notifications : "receives"

    categories ||--o{ complaints : "classifies"

    complaints ||--o{ complaint_images : "has evidence"
    complaints ||--o{ complaint_supports : "endorsed by"
    complaints ||--o{ assignments : "tracked through"
    complaints ||--o{ status_history : "audited by"
    complaints ||--o{ notifications : "triggers"
    complaints ||--o{ resolution_submissions : "resolved via"
    complaints ||--o{ complaint_feedback : "rated by"
    complaints ||--o{ reopen_requests : "reopened via"
    complaints ||--o{ complaint_audit_logs : "governance trail"
    complaints ||--o| complaints : "duplicate_of"

    departments {
        uuid id PK
        varchar name UK
        text description
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    categories {
        uuid id PK
        varchar name UK
        varchar name_te
        text description
        uuid default_department_id FK
        integer base_severity_weight
        integer default_target_hours
        boolean requires_resolution_photo
        boolean is_active
        timestamptz created_at
    }

    users {
        uuid id PK
        varchar full_name
        varchar email UK
        varchar password_hash
        varchar role
        uuid department_id FK
        boolean must_change_password
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    sessions {
        uuid id PK
        uuid user_id FK
        varchar token_hash UK
        timestamptz created_at
        timestamptz expires_at
        timestamptz revoked_at
    }

    complaints {
        uuid id PK
        varchar reference_code UK
        uuid citizen_id FK
        uuid category_id FK
        uuid department_id FK
        varchar title
        text description
        varchar status
        varchar priority
        varchar suggested_priority
        integer priority_score
        jsonb priority_breakdown
        varchar confirmed_severity
        text priority_override_reason
        varchar address_text
        boolean is_community_visible
        varchar client_submission_key
        geography location
        uuid duplicate_of_id FK
        text duplicate_reason
        text internal_notes
        text resolution_summary
        text rejection_reason
        timestamptz due_at
        integer reopened_count
        integer cycle_number
        boolean is_escalated
        timestamptz last_overdue_notified_at
        timestamptz created_at
        timestamptz updated_at
        timestamptz resolved_at
        timestamptz closed_at
    }

    complaint_images {
        uuid id PK
        uuid complaint_id FK
        uuid uploaded_by_id FK
        varchar storage_path UK
        varchar content_type
        integer file_size_bytes
        integer width
        integer height
        varchar purpose
        timestamptz created_at
    }

    complaint_supports {
        uuid id PK
        uuid complaint_id FK
        uuid user_id FK
        timestamptz created_at
    }

    assignments {
        uuid id PK
        uuid complaint_id FK
        uuid department_id FK
        uuid field_worker_id FK
        uuid assigned_by_id FK
        timestamptz assigned_at
        timestamptz completed_at
        boolean is_active
        text notes
    }

    status_history {
        uuid id PK
        uuid complaint_id FK
        varchar previous_status
        varchar new_status
        uuid changed_by_id FK
        text remarks
        timestamptz created_at
    }

    notifications {
        uuid id PK
        uuid recipient_id FK
        uuid complaint_id FK
        varchar notification_type
        varchar dedupe_key UK
        varchar title
        text message
        boolean is_read
        timestamptz created_at
        timestamptz read_at
    }

    resolution_submissions {
        uuid id PK
        uuid complaint_id FK
        uuid worker_id FK
        integer attempt_number
        text resolution_notes
        jsonb evidence_image_ids
        varchar verification_status
        uuid reviewed_by_id FK
        text review_reason
        timestamptz submitted_at
        timestamptz reviewed_at
    }

    complaint_feedback {
        uuid id PK
        uuid complaint_id FK
        uuid citizen_id FK
        integer resolution_cycle
        integer rating
        text comment
        timestamptz created_at
    }

    reopen_requests {
        uuid id PK
        uuid complaint_id FK
        uuid requested_by_id FK
        integer cycle_number
        text reason
        varchar evidence_storage_path
        varchar status
        uuid reviewed_by_id FK
        text review_notes
        timestamptz created_at
        timestamptz reviewed_at
    }

    complaint_audit_logs {
        uuid id PK
        uuid complaint_id FK
        varchar entity_type
        uuid entity_id
        uuid actor_id FK
        varchar action_type
        text reason
        jsonb details
        timestamptz created_at
    }
```

---

## 3. Core Entities & Relationships

| Table (`civicpulse.*`) | Purpose | Key Relationships |
|------------------------|---------|-------------------|
| `departments` | Municipal departments responsible for issue resolution | Referenced by `users`, `categories`, and `assignments` |
| `categories` | Standardized civic complaint classifications | Optional `default_department_id -> departments.id` (`ON DELETE SET NULL`) |
| `users` | Citizens, administrators, and field workers | Optional `department_id -> departments.id` (`ON DELETE SET NULL`) |
| `sessions` | Hashed opaque session tokens for future auth | `user_id -> users.id` (`ON DELETE CASCADE`) |
| `complaints` | Core civic issue records with `GEOGRAPHY(Point, 4326)` location, community visibility consent, and idempotency key | `citizen_id -> users.id` (`RESTRICT`), `category_id -> categories.id` (`RESTRICT`), `department_id -> departments.id` (`SET NULL`), self-FK `duplicate_of_id` (`SET NULL`) |
| `complaint_images` | Supabase Storage path and sanitized dimensions/size metadata (no binary blobs) | `complaint_id -> complaints.id` (`RESTRICT`), `uploaded_by_id -> users.id` (`RESTRICT`) |
| `complaint_supports` | Phase 4 citizen endorsements on consented community-visible complaints (`uq_complaint_supports_complaint_user`) | `complaint_id -> complaints.id` (`RESTRICT`), `user_id -> users.id` (`RESTRICT`) |
| `assignments` | Historical log of department/worker dispatches | `complaint_id`, `department_id`, `field_worker_id`, `assigned_by_id` (`RESTRICT`) |
| `status_history` | Immutable chronological audit trail of status transitions | `complaint_id -> complaints.id` (`RESTRICT`), `changed_by_id -> users.id` (`RESTRICT`) |
| `notifications` | In-app notification records for workflow events with idempotent `dedupe_key` | `recipient_id -> users.id` (`CASCADE`), optional `complaint_id -> complaints.id` (`SET NULL`) |
| `resolution_submissions` | Historical worker resolution attempts, uploaded evidence references, and admin review decisions | `complaint_id -> complaints.id` (`RESTRICT`), `worker_id`, `reviewed_by_id` (`RESTRICT`) |
| `complaint_feedback` | Citizen post-resolution rating (`1–5`) scoped per `(complaint_id, citizen_id, resolution_cycle)` (`uq_complaint_feedback_cycle`) | `complaint_id -> complaints.id` (`RESTRICT`), `citizen_id -> users.id` (`RESTRICT`) |
| `reopen_requests` | Citizen reopening requests with optional evidence path and admin review audit fields | `complaint_id -> complaints.id` (`RESTRICT`), `requested_by_id`, `reviewed_by_id` (`RESTRICT`) |
| `complaint_audit_logs` | Immutable governance audit trail for priority overrides, duplicate linking/unlinking, worker provisioning/deactivation, and verification decisions | Optional `complaint_id -> complaints.id` (`RESTRICT`), `actor_id -> users.id` (`RESTRICT`) |

### Foreign-Key Deletion Policy
CivicPulse avoids indiscriminate cascading deletes to preserve public accountability and audit history:
- Core operational and audit tables (`complaints`, `complaint_images`, `assignments`, `status_history`) use `ON DELETE RESTRICT` for user, category, department, and complaint references. Accounts should be deactivated (`is_active = false`) rather than hard-deleted.
- Ephemeral/user-inbox records (`sessions`, `notifications`) cascade only when the owning user is removed.
- Optional links (`categories.default_department_id`, `users.department_id`, `complaints.duplicate_of_id`, `notifications.complaint_id`) use `ON DELETE SET NULL`.

---

## 4. Constraints & Indexing Strategy

- **Domain Validation (`CHECK` constraints):**
  - `users.role`: `'citizen'`, `'admin'`, `'field_worker'`
  - `users.email`: `email = lower(email)` (normalized lowercase enforced in both ORM `@validates` and DB constraint)
  - `complaints.status` & `status_history.new_status` / `previous_status`: `'REPORTED'`, `'UNDER_REVIEW'`, `'ASSIGNED'`, `'IN_PROGRESS'`, `'PENDING_VERIFICATION'`, `'RESOLVED'`, `'CLOSED'`, `'REOPENED'`, `'REJECTED'`, `'DUPLICATE'`
  - `complaints.priority` & `complaints.suggested_priority`: `'LOW'`, `'MEDIUM'`, `'HIGH'`, `'CRITICAL'`
  - `resolution_submissions.verification_status`: `'PENDING_VERIFICATION'`, `'APPROVED'`, `'RETURNED'`
  - `reopen_requests.status`: `'PENDING'`, `'APPROVED'`, `'REJECTED'`
  - `complaint_feedback.rating`: `1 <= rating <= 5` with unique constraint `uq_complaint_feedback_cycle` per `(complaint_id, citizen_id, resolution_cycle)`
  - `complaints.duplicate_of_id`: `duplicate_of_id IS NULL OR duplicate_of_id <> id` (prevents self-referencing duplicates)
  - `complaint_images.purpose`: `'REPORTED_EVIDENCE'`, `'RESOLUTION_EVIDENCE'`
- **Single Active Assignment Constraint:**
  - Partial unique index `uq_assignments_one_active_per_complaint` on `civicpulse.assignments (complaint_id) WHERE is_active IS TRUE` guarantees at most one active assignment per complaint while preserving complete historical assignment records.
- **Performance Indexes:**
  - Foreign-key indexes on all FK columns across all tables.
  - Query indexes on `complaints(status)`, `complaints(priority)`, `complaints(status, category_id)`, `complaints(created_at)`.
  - Session cleanup/lookup indexes on `sessions(expires_at)` and `sessions(user_id, expires_at)`.
  - Chronological audit index `status_history(complaint_id, created_at)` and unread inbox index `notifications(recipient_id, is_read, created_at)`.
  - Spatial GiST index `ix_complaints_location_gist` on `complaints(location)`.
- **Timestamps:** All timestamps use PostgreSQL `TIMESTAMP WITH TIME ZONE` (`DateTime(timezone=True)`) defaulting to UTC `now()`.

### Intentional Architectural Decisions
- **String + `CHECK` constraints instead of PostgreSQL `ENUM` types:** Avoids brittle `ALTER TYPE ... ADD VALUE` migration locks during future phases while enforcing exact allowed values at the database level.
- **Application-managed `alembic_version` inside `civicpulse`:** Keeps migration metadata isolated from `public`.

---

## 5. Complaint Lifecycle

```text
REPORTED ──▶ UNDER_REVIEW ──▶ ASSIGNED ──▶ IN_PROGRESS ──▶ PENDING_VERIFICATION ──▶ RESOLVED ──▶ CLOSED
   │              │                                                  │                  │
   ├──▶ DUPLICATE ◀┤                                                 ▼ (returned)       ▼ (admin-approved reopen)
   └──▶ REJECTED  ◀┘                                            IN_PROGRESS          REOPENED ──▶ ASSIGNED
```

See [docs/ADMIN_WORKER_OPERATIONS.md](ADMIN_WORKER_OPERATIONS.md) for the complete transition guard matrix, explainable priority scoring formula (`0–100`), duplicate linking rules, and governance audit flow.

---

## 6. Geographic Point Storage & Future Duplicate Detection

- **Column Type:** `GEOGRAPHY(Point, 4326)` in `civicpulse.complaints.location`.
- **Coordinate Order:** PostGIS WKT and constructors (`ST_MakePoint(longitude, latitude)`, `POINT(longitude latitude)`) **always use `(longitude, latitude)` order**.
- **Why `GEOGRAPHY` instead of `GEOMETRY`:** `GEOGRAPHY(Point, 4326)` computes spheroidal distances directly in **meters** without requiring local UTM projection conversions.
- **PostGIS Schema Qualification:** PostGIS is installed in the `extensions` schema (Supabase standard). The SQLAlchemy engine sets `search_path` (`civicpulse, extensions, public`) upon connection so `geography` and spatial functions (`ST_DWithin`, `ST_Distance`) resolve cleanly.
- **Future Geospatial Duplicate Detection (Phase 4+):**
  When a citizen prepares to submit a complaint at `(lon, lat)` in category `C`, the backend will query nearby non-closed complaints using the GiST index:
  ```sql
  SELECT id, reference_code, title, status,
         ST_Distance(location, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography) AS distance_meters
  FROM civicpulse.complaints
  WHERE category_id = :category_id
    AND status NOT IN ('CLOSED')
    AND duplicate_of_id IS NULL
    AND ST_DWithin(
        location,
        ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
        :radius_meters
    )
  ORDER BY distance_meters ASC;
  ```

---

## 7. Database Security Design

1. **Private Schema Isolation:** All CivicPulse objects live in `civicpulse`. In Supabase **Settings -> API -> Exposed schemas**, keep only `public` (or exclude `civicpulse` explicitly) so PostgREST/Data API never exposes CivicPulse tables.
2. **No Anonymous/Authenticated Data API Grants:** Do not grant `USAGE` on `civicpulse` or table privileges to Supabase's `anon` or `authenticated` roles.
3. **Parameterized Queries:** All queries use SQLAlchemy ORM or bound `:param` SQL statements.
4. **TLS & Credential Hygiene:** `DATABASE_SSL_MODE=require` is enabled by default; credentials live strictly in local `.env` (excluded via `.gitignore`).
5. **Least-Privilege Application Role (Pre-Production Hardening):**
   - Run Alembic migrations with the schema-owning migration role via `DATABASE_MIGRATION_URL`.
   - Create a separate application runtime role (`civicpulse_app`) with `USAGE` on `civicpulse` and `extensions`, and `SELECT, INSERT, UPDATE, DELETE` on tables in `civicpulse` (no `CREATE`, `ALTER`, or `DROP` privileges), and configure `DATABASE_URL` to use `civicpulse_app`.

---

## 8. Supabase Free Plan Setup Instructions

1. Sign in to [Supabase](https://supabase.com/) and create a new **Free Plan** project (select a region close to your users).
2. Wait for provisioning, then open **Database -> Extensions**, search for `postgis`, and verify/enable **PostGIS** in the `extensions` schema.
3. Open **Settings -> API -> Data API Settings** and verify `civicpulse` is **not** listed under **Exposed schemas**.
4. Open **Connect** (or **Settings -> Database -> Connection string**), select **Session pooler** (port `5432`) for IPv4 compatibility on Windows/local networks, and copy the PostgreSQL URI.
5. Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL` using the `postgresql+psycopg://` driver prefix:
   ```env
   DATABASE_URL=postgresql+psycopg://postgres.<project-ref>:<your-db-password>@aws-0-<region>.pooler.supabase.com:5432/postgres
   DATABASE_SSL_MODE=require
   ```

---

## 9. Migration & Seeding Commands

From `backend/` using the virtual environment:

### Apply Initial Migration
```powershell
# Windows (PowerShell)
.\.venv\Scripts\alembic.exe upgrade head
```
```bash
# Linux / macOS
./.venv/bin/alembic upgrade head
```

### Run Idempotent Reference Data Seed
```powershell
# Windows (PowerShell)
.\.venv\Scripts\python.exe -m app.db.seed
```
```bash
# Linux / macOS
./.venv/bin/python -m app.db.seed
```

### Verify Readiness Endpoint
Start FastAPI (`uvicorn app.main:app --reload --port 8000`) and check:
- `GET http://localhost:8000/api/ready` -> returns HTTP `200` when PostgreSQL, `civicpulse` schema, `civicpulse.alembic_version`, and PostGIS are verified; returns HTTP `503` otherwise.
