-- CivicPulse Least-Privilege PostgreSQL Runtime Role Provisioning Script
-- Run manually as the database owner in Supabase SQL Editor BEFORE production deployment.
-- Replace <CHANGE_WITH_STRONG_PASSWORD> locally; NEVER commit real passwords.
--
-- Security design:
-- * Separates migration/owner privileges (DATABASE_MIGRATION_URL) from runtime DML (DATABASE_URL).
-- * Grants NO SUPERUSER, NO CREATEDB, NO CREATEROLE, NO BYPASSRLS, NO schema ownership, and NO DDL privileges.
-- * Keeps Supabase system schemas (auth, storage, realtime) and anon/authenticated Data API roles isolated.
-- * Restricts DELETE strictly to civicpulse.sessions and civicpulse.complaint_supports.
-- * Enforces append-only privileges (SELECT, INSERT only) on immutable tables:
--   civicpulse.status_history, civicpulse.complaint_audit_logs, and civicpulse.complaint_feedback.
-- * Restricts civicpulse.alembic_version to read-only (SELECT only).

DO $$
DECLARE
    runtime_password CONSTANT text := '<CHANGE_WITH_STRONG_PASSWORD>';
BEGIN
    IF runtime_password LIKE '<%>' OR length(runtime_password) < 20 THEN
        RAISE EXCEPTION 'Replace <CHANGE_WITH_STRONG_PASSWORD> with a strong 20+ char random password before running.';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'civicpulse_app') THEN
        EXECUTE format(
            'CREATE ROLE civicpulse_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS NOREPLICATION PASSWORD %L',
            runtime_password
        );
    END IF;
END
$$;

-- Explicit database connection right without administrative privileges
DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO civicpulse_app', current_database());
END
$$;

-- Lock down PUBLIC and grant restrictive schema usage strictly on civicpulse and PostGIS extensions
REVOKE ALL ON SCHEMA civicpulse FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA civicpulse FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA civicpulse FROM PUBLIC;

GRANT USAGE ON SCHEMA civicpulse TO civicpulse_app;
GRANT USAGE ON SCHEMA extensions TO civicpulse_app;

-- First clear any broader prior table grants on civicpulse_app (safe & idempotent reruns)
REVOKE ALL ON ALL TABLES IN SCHEMA civicpulse FROM civicpulse_app;

-- Operational tables (SELECT, INSERT, UPDATE only — hard DELETE disallowed)
GRANT SELECT, INSERT, UPDATE ON TABLE
    civicpulse.departments,
    civicpulse.categories,
    civicpulse.users,
    civicpulse.complaints,
    civicpulse.complaint_images,
    civicpulse.assignments,
    civicpulse.notifications,
    civicpulse.resolution_submissions,
    civicpulse.reopen_requests
    TO civicpulse_app;

-- Ephemeral / revocable tables requiring DELETE in application workflows
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    civicpulse.sessions,
    civicpulse.complaint_supports
    TO civicpulse_app;

-- Immutable append-only audit, history, and cycle-scoped feedback tables (SELECT, INSERT only)
GRANT SELECT, INSERT ON TABLE
    civicpulse.status_history,
    civicpulse.complaint_audit_logs,
    civicpulse.complaint_feedback
    TO civicpulse_app;

-- Migration metadata table: strictly read-only at runtime (migrations run via DATABASE_MIGRATION_URL)
GRANT SELECT ON TABLE civicpulse.alembic_version TO civicpulse_app;

-- Sequence usage for complaint reference code generation (civicpulse.complaint_ref_seq)
GRANT USAGE, SELECT
    ON ALL SEQUENCES IN SCHEMA civicpulse
    TO civicpulse_app;

-- Conservative default privileges for future migrations owned by postgres (no DELETE granted by default)
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA civicpulse
    GRANT SELECT, INSERT, UPDATE ON TABLES TO civicpulse_app;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA civicpulse
    GRANT USAGE, SELECT ON SEQUENCES TO civicpulse_app;

-- Verification query (expected: app_schema_usage = true, superuser = false, anon_schema_usage = false,
-- status_history_update = false, audit_log_delete = false, complaints_delete = false):
-- SELECT
--     rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls,
--     has_schema_privilege('civicpulse_app', 'civicpulse', 'USAGE') AS app_schema_usage,
--     has_schema_privilege('anon', 'civicpulse', 'USAGE') AS anon_schema_usage,
--     has_table_privilege('civicpulse_app', 'civicpulse.status_history', 'UPDATE') AS status_history_update,
--     has_table_privilege('civicpulse_app', 'civicpulse.complaint_audit_logs', 'DELETE') AS audit_log_delete,
--     has_table_privilege('civicpulse_app', 'civicpulse.complaints', 'DELETE') AS complaints_delete,
--     has_table_privilege('civicpulse_app', 'civicpulse.sessions', 'DELETE') AS sessions_delete
-- FROM pg_roles WHERE rolname = 'civicpulse_app';
