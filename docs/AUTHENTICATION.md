# CivicPulse — Authentication & Role-Based Access Control

## 1. Overview

CivicPulse uses **database-backed opaque session tokens** stored in PostgreSQL (`civicpulse.sessions`), delivered via **HTTP-only cookies**, and paired with **Argon2id** password hashing (`argon2-cffi`) and **role-based access control** (`citizen`, `admin`, `field_worker`).

JWT tokens and browser storage (`localStorage` / `sessionStorage`) are intentionally not used for authentication credentials.

---

## 2. Password Policy & Hashing

- **Algorithm:** Argon2id (`time_cost=3`, `memory_cost=65536` [64 MiB], `parallelism=2`, `hash_len=32`, `salt_len=16`).
- **Policy:**
  - **Invite-Only & Temporary Testing Citizens (`REGISTRATION_MODE=invite` or `testing`):** Minimum **8 characters**, maximum **128 characters**, requiring at least one uppercase letter, lowercase letter, number, and special character, while rejecting common/easily guessed passwords.
  - **Administrators, Field Workers & Unrestricted Public Registration (`REGISTRATION_MODE=open`):** Minimum **15 characters**, maximum **128 characters** (no silent truncation; passphrases and password managers are encouraged).
  - **Login Compatibility:** Existing accounts authenticate cleanly without retroactive composition rejection (`rehash_verified_password` refreshes outdated Argon2id parameters without re-running registration composition checks).
- **Email Normalization:** All emails are validated via `EmailStr` (`email-validator`), trimmed, and lowercased (`email = lower(email)` enforced in ORM and PostgreSQL `CHECK` constraint).
- **Timing Equalization & Automatic Rehashing:** Unknown login emails execute comparable Argon2id work against a dummy hash, and logins with outdated Argon2 parameters automatically rehash on success.

---

## 3. Session Lifecycle

1. **Token Generation:** `secrets.token_urlsafe(32)` (256 bits of cryptographic entropy).
2. **Database Storage:** Only `SHA-256(raw_token)` is stored in `civicpulse.sessions.token_hash`. Raw tokens are never returned in JSON or logged.
3. **Cookie Delivery:** Set via `civicpulse_session` (`HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age=SESSION_TTL_HOURS * 3600`, `Secure=True` in `production`/`staging`, `Secure=False` in local `development`/`test` for localhost).
4. **Fixation Mitigation:** Every login generates a new token and revokes any prior active session on the incoming cookie.
5. **Logout & Cleanup:** `POST /api/auth/logout` sets `revoked_at` in PostgreSQL and deletes cookies. Stale rows can be purged via:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m app.db.session_cleanup
   ```

---

## 4. API Endpoints

| Method | Path | Access | Description |
|---|---|---|---|
| `GET` | `/api/auth/csrf` | Public | Issues signed pre-auth double-submit CSRF cookie and JSON token (`Cache-Control: no-store`). |
| `GET` | `/api/auth/registration-config` | Public | Returns non-sensitive registration availability and password policy metadata (`registration_available`, `invite_code_required`, `password_min_length`, `require_password_complexity`) without exposing secrets (`Cache-Control: no-store`). |
| `POST` | `/api/auth/register` | Public + Pre-Auth CSRF + Rate Limit | Registers a `citizen` account (`201`) when enabled (`invite`, `testing`, or `open`); validates `PILOT_INVITE_CODE` only in `invite` mode (`403` fail-closed), enforces `8`-char complexity (`invite`/`testing`) or `15`-char min (`open`), rejects role escalation (`422`) and duplicates (`409`). |
| `POST` | `/api/auth/login` | Public + Pre-Auth CSRF + Rate Limit | Authenticates credentials, enforces active account status, creates DB session, sets HTTP-only cookie, returns safe user + session CSRF token (`200`). |
| `POST` | `/api/auth/logout` | Origin/JSON + Session CSRF (when active) | Revokes active DB session and clears cookies (`200`). |
| `GET` | `/api/auth/me` | Authenticated | Validates cookie session & active user; returns safe user + session CSRF token (`200` or `401`). |
| `POST` | `/api/auth/change-password` | Authenticated + Session CSRF | Validates current password, checks Argon2id strength policy, rotates password hash, clears `must_change_password`, and records audit metadata (`200`). |
| `GET` | `/api/portals/citizen` | `citizen` role | Backend RBAC check (`401` unauthenticated, `403` wrong role). |
| `GET` | `/api/portals/admin` | `admin` role | Backend RBAC check (`401` unauthenticated, `403` wrong role). |
| `GET` | `/api/portals/worker` | `field_worker` role | Backend RBAC check (`401` unauthenticated, `403` wrong role). |

---

## 5. Privileged Account Bootstrap & Provisioning (Admin & Field Workers)

Administrators and field workers cannot self-register. Bootstrap initial accounts interactively via `backend/app/scripts/create_user.py` (passwords are prompted via `getpass`, never passed as CLI flags, and require typing `CREATE` to confirm), or provision additional `field_worker` accounts from an authenticated `admin` session via `POST /api/admin/workers` (which sets `must_change_password = True` and prompts mandatory password rotation on first sign-in):

### Create an Administrator
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.scripts.create_user --role admin --email "admin@example.org" --full-name "Civic Administrator"
```

### Create a Field Worker (Department Required)
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.scripts.create_user --role field_worker --email "worker@example.org" --full-name "Field Officer" --department "Roads & Public Works"
```

---

## 6. Frontend Auth & Multilingual Architecture

- **`AuthContext` (`frontend/src/context/AuthContext.tsx`):** Restores state via `GET /api/auth/me` on load, clears state on logout or `401` expiration, and never falsely reports an offline user as authenticated.
- **CSRF Handling (`frontend/src/api/client.ts`):** Axios sends `withCredentials: true` and attaches `X-CSRF-Token` from memory (never `localStorage`/`sessionStorage`).
- **Routes (`frontend/src/routes/AppRoutes.tsx`):** `/login`, `/register`, `/citizen`, `/admin`, `/worker`, `/unauthorized`.
- **Languages (`frontend/src/i18n/`):** `i18next` + `react-i18next` supporting English (`en`, default) and Telugu (`te`). Non-sensitive UI preference persists in `localStorage` (`civicpulse_language`). *Note: Telugu strings should undergo native-speaker review prior to public launch.*
