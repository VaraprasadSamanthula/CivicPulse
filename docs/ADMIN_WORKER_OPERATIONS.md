# CivicPulse — Phase 5 Operations: Lifecycle, Smart Priority, Dispatch, Verification & Accountability

## 1. Centralized Complaint Lifecycle State Machine

Permitted state transitions and authorized actors are enforced centrally in `backend/app/services/lifecycle.py` (`ALLOWED_TRANSITIONS`):

| From Status | To Status | Authorized Roles | Trigger / Governance Rule |
|---|---|---|---|
| `REPORTED` | `UNDER_REVIEW` | `admin` | Admin moves incoming report to active triage |
| `REPORTED` | `ASSIGNED` | `admin` | Direct admin dispatch with active worker assignment |
| `REPORTED` / `UNDER_REVIEW` / `ASSIGNED` / `REOPENED` | `REJECTED` | `admin` | Requires mandatory rejection reason (`>= 5` chars); deactivates active assignment |
| `REPORTED` / `UNDER_REVIEW` / `ASSIGNED` / `REOPENED` | `DUPLICATE` | `admin` | Links to canonical complaint (`duplicate_of_id`), prevents cycles, closes duplicate assignments |
| `UNDER_REVIEW` / `REOPENED` | `ASSIGNED` | `admin` | Atomic assignment using `uq_assignments_one_active_per_complaint` |
| `ASSIGNED` | `IN_PROGRESS` | `field_worker`, `admin` | Field worker begins on-site inspection/repair |
| `ASSIGNED` / `IN_PROGRESS` | `ASSIGNED` | `admin` | Reassignment requires mandatory `reassignment_reason`; historical row preserved |
| `IN_PROGRESS` | `PENDING_VERIFICATION` | `field_worker` | Worker submits notes + required resolution photos (or documented exception) |
| `PENDING_VERIFICATION` | `RESOLVED` | `admin` | Independent admin approval reveals resolution photos (`is_citizen_visible=True`) & notifies citizen |
| `PENDING_VERIFICATION` | `IN_PROGRESS` / `ASSIGNED` | `admin` | Admin returns incomplete work with mandatory reason; rejected attempt photos stay hidden |
| `RESOLVED` | `CLOSED` | `admin` | Administrative closure after confirmation |
| `RESOLVED` | `REOPENED` | `admin` | Admin approves citizen's reopening request within `REOPEN_WINDOW_DAYS` (`30` days) |
| `DUPLICATE` | `UNDER_REVIEW` | `admin` | Audited reversal of duplicate link (`duplicate-unlink`) |

---

## 2. Deterministic Smart Priority Engine (`v1.0`, 0–100 Scale)

Implemented without external AI APIs in `backend/app/services/priority.py`:

| Factor | Max Points | Rule Summary |
|---|---|---|
| **Category Base Severity** | `30` | Configurable `categories.default_severity_weight` (`0–30`) |
| **Admin-Confirmed Severity** | `30` | Provisional `5` until confirmed; `LOW=5`, `MEDIUM=15`, `HIGH=24`, `CRITICAL=30` |
| **Resolution Target & SLA Pressure** | `15` | Base urgency by `target_resolution_hours` (`<=48h: 6`, `<=72h: 4`, else `2`) + overdue (`+9`) or `>=75%` elapsed (`+5`) |
| **Complaint Age** | `12` | `+3` points per full day open, capped at `12` |
| **Community Support (Bounded)** | `8` | `min(8, support_count * 2)` — popularity can never override safety/severity |
| **Reopened Accountability** | `5` | `+5` when complaint is `REOPENED` or `reopened_count > 0` |

Score bands map to `suggested_priority`: `>= 75 -> CRITICAL`, `>= 52 -> HIGH`, `>= 28 -> MEDIUM`, `< 28 -> LOW`. Administrators retain final authority via audited priority overrides (`priority_override_reason` + `AuditLog`).

---

## 3. Evidence-Based Resolution, Feedback, Reopening & Notifications

- **Before-and-After Storage (`complaint-images` private bucket):** Worker resolution images upload to `/api/worker/tasks/{id}/images` with `purpose=RESOLUTION_EVIDENCE` and `is_citizen_visible=False` until admin approval. Categories with `requires_resolution_photo=True` reject submissions lacking uploaded photos; exception categories (`Others`) require a documented `photo_exception_reason`.
- **Feedback & Reopening:** Owners (and linked duplicate owners referencing canonical resolution) may submit one 1–5 rating + optional comment per resolution cycle (`uq_complaint_feedback_cycle`), or request reopening within `REOPEN_WINDOW_DAYS` (`uq_reopen_requests_one_pending`).
- **Notifications & Overdue Checks:** `civicpulse.notifications` uses partial unique `dedupe_key` (`uq_notifications_recipient_dedupe_key`) to prevent duplicate alerts on retried transactions. `NotificationBell` polls `/api/notifications` every `30s` strictly while the browser tab is visible. Overdue detection evaluates persisted `due_at` timestamps on admin/dashboard activity (`evaluate_overdue_escalations`) — free-tier note: while a zero-cost Render instance sleeps, overdue notifications fire on the next active request rather than via a paid 24/7 background scheduler.
