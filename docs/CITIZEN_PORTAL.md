# CivicPulse — Phase 4 Citizen Portal, Maps, Photo Evidence & Community Intelligence

## 1. Citizen Portal Routes & Mobile-First Navigation

All citizen routes live under `ProtectedRoute` (`allowedRoles={['citizen']}`) with route-level code splitting (`React.lazy` + `Suspense`) in `frontend/src/routes/AppRoutes.tsx`:

| Route | Component | Purpose |
|---|---|---|
| `/citizen` | `CitizenDashboardPage` | Live database metrics (Total, Pending, In Progress, Resolved, Supported), recent complaints, and recent status updates |
| `/citizen/report` | `ReportIssuePage` | Dynamic category selector, auto-routed department preview, Leaflet map picker, photo compression/upload, duplicate check, and review confirmation |
| `/citizen/complaints` | `MyComplaintsPage` | Search by reference code (`CP-YYYY-NNNNNN`) or title, category/status filters, sorting, and pagination |
| `/citizen/complaints/:id` | `ComplaintDetailPage` | Full owned complaint record, pinned coordinates, authorized before/after evidence photos (resolution photos appear only after admin approval), overdue SLA badge, chronological `StatusHistory` timeline, 1–5 post-resolution feedback form, and controlled reopen request submission |
| `/citizen/nearby` | `NearbyIssuesPage` | Consented nearby community issues in toggleable List and Map views with radius/category/status filters and support actions |
| `/citizen/supported` | `SupportedIssuesPage` | Community issues endorsed by the citizen with working support withdrawal |
| `/notifications` | `NotificationsPage` | Visibility-aware polled inbox for assignment, resolution approval/return, reopen decisions, and SLA alerts |

Mobile screens (`< md`) render a fixed `BottomNavigation` bar prioritizing **Home**, **Report**, **My Issues**, **Nearby**, and **More** (opening the safe-area-aware navigation Drawer with Supported Issues, Language Selector, PWA Install, and Sign Out).

---

## 2. Complaint Submission & Idempotency

- **Endpoint:** `POST /api/complaints` (requires `citizen` role + session CSRF + bounded rate limiting).
- **Server-Assigned Fields:** Clients cannot submit `citizen_id`, `status`, `priority`, `department_id`, `reference_code`, or `assigned_worker_id` (`ConfigDict(extra="forbid")`).
- **Auto-Routing & Atomicity:** The server looks up the active category in `civicpulse.categories`, attaches `category.default_department_id`, generates a collision-free reference code (`CP-YYYY-NNNNNN`) via `civicpulse.complaint_ref_seq`, sets initial status `REPORTED`, and records the initial `StatusHistory` row in the same database transaction.
- **Double-Click / Retry Protection:** Each reporting flow generates a `client_submission_key` backed by a partial unique index `uq_complaints_citizen_submission_key` (`(citizen_id, client_submission_key)`). Retries return the already-persisted complaint cleanly instead of creating duplicate rows.

---

## 3. Geolocation, Leaflet & OpenStreetMap

- Integrated `leaflet` + `react-leaflet` (`v5.0.0`) with bundled default marker PNG assets (never fetching external CDN marker URLs).
- Tile provider URL and attribution are configurable via `VITE_MAP_TILE_URL` and `VITE_MAP_ATTRIBUTION` (defaulting to OpenStreetMap standard tiles for low-volume pilot usage, respecting HTTP caching, and never bulk-prefetching or offline-caching map tiles).
- GPS coordinates are stored in PostGIS `GEOGRAPHY(Point, 4326)` in strict **longitude-latitude** order (`POINT(longitude latitude)`).
- **Permission & HTTPS Policy:** Browser geolocation is requested **only** when the user clicks **Use My Location**. Production mobile browser geolocation requires a secure **HTTPS** context; if permission is denied or tiles fail to load, citizens can always tap the map or enter latitude/longitude manually.

---

## 4. Geospatial Duplicate Suggestions & Privacy-Safe Community Support

- **Duplicate Discovery (`POST /api/complaints/duplicate-suggestions`):** Uses PostGIS `ST_DWithin` + GiST spatial index (`50 m` default threshold, `90`-day lookback, same category, unresolved statuses, plus lightweight normalized keyword Jaccard similarity).
- **Never Auto-Rejected:** Citizens can either click **Support Existing Issue** or **Continue Submitting Separate Complaint**.
- **Privacy-Safe Projections (`duplicate-suggestions` & `GET /api/community/nearby`):**
  - Only complaints with explicit opt-in consent (`is_community_visible = True`) appear.
  - Responses expose only category, status, coarse distance band / 3-decimal coarsened coordinates (~110 m grid), approximate zone label, and supporter count — **never** reporter name/email, exact private coordinates, unreviewed free-text descriptions, or private images.
- **Community Support (`POST/DELETE /api/complaints/{id}/support`):**
  - Enforces maximum 1 endorsement per citizen per complaint via `uq_complaint_supports_complaint_user`.
  - Blocks self-support on a citizen's own complaint, blocks private or resolved complaints, supports clean withdrawal, and **never** alters official `priority`.

---

## 5. Private Photographic Evidence & Manual Supabase Storage Setup

- Client-side `compressComplaintImage()` targets `<= 500 KB` (up to `3` JPEG/PNG/WEBP files per complaint).
- Server-side `POST /api/complaints/{id}/images` verifies complaint ownership, enforces CSRF (`require_session_csrf_multipart` for multipart upload without weakening JSON routes), validates file size (`MAX_IMAGE_UPLOAD_BYTES = 2 MB`) and dimensions (`MAX_IMAGE_DIMENSION = 4096`), decodes with **Pillow**, strips **all EXIF/GPS metadata**, and uploads only to a **private** Supabase Storage bucket (`complaint-images`).
- `GET /api/complaints/{id}/images/{image_id}` streams private image bytes strictly after verifying complaint ownership (`Cache-Control: no-store`). If DB metadata insertion fails after upload, `storage.delete_object()` deletes the orphaned object automatically.

### Private Supabase Storage Configuration (`sb_secret_...` & Legacy Support)

1. In the **Supabase Dashboard -> Storage**, create a **Private** bucket (`Public bucket = OFF`) named **`complaint-images`**.
2. In **Project Settings -> API Keys**, copy:
   - **Project URL** (`https://<project-ref>.supabase.co`)
   - Modern **Secret Key** (`sb_secret_...`)
3. Add both to your gitignored **`backend/.env`** file only (never in `frontend/.env` or any `VITE_*` variable):
   ```dotenv
   SUPABASE_URL=https://<your-project-ref>.supabase.co
   SUPABASE_SECRET_KEY=sb_secret_...
   # Optional legacy fallback (JWT service_role key):
   # SUPABASE_SERVICE_ROLE_KEY=
   SUPABASE_STORAGE_BUCKET=complaint-images
   ```
4. **Header Handling:** `SupabaseStorageClient` sends modern `sb_secret_...` keys strictly via the `apikey` header (without treating them as JWT `Authorization: Bearer` tokens), while retaining backward compatibility (`Authorization: Bearer` + `apikey`) for legacy JWT `service_role` keys. When neither secret key is set, `POST /api/complaints/{id}/images` returns HTTP `503` cleanly without blocking text/geolocation complaint submission.
