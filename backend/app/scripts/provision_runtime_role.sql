-- CivicPulse Least-Privilege PostgreSQL Runtime Role Provisioning Script
-- Run manually as the database owner in Supabase SQL Editor BEFORE production deployment.
-- Replace <CHANGE_WITH_STRONG_PASSWORD> locally; NEVER commit real passwords.
--
-- Security design:
-- * Separates migration/owner privileges (DATABASE_MIGRATION_URL) from runtime DML (DATABASE_URL).
-- * Grants NO SUPERUSER, NO CREATEDB, NO CREATEROLE, NO BYPASSRLS, NO schema ownership, and NO DDL privileges.
-- * Keeps Supabase system schemas (auth, storage, realtime) and anon/authenticated Data API roles isolated.
-- * Enforces append-only privileges (SELECT, INSERT only) on immutable audit tables:
--   civicpulse.status_history and civicpulse.complaint_audit_logs.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'civicpulse_app') THEN
        CREATE ROLE civicpulse_app
            LOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT
            NOBYPASSRLS
            NOREPLICATION
            PASSWORD '<CHANGE_WITH_STRONG_PASSWORD>';
    END IF;
END
$$;

-- Explicit database connection right without administrative privileges
DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO civicpulse_app', current_database());
END
$$;

-- Restrictive schema usage: civicpulse application schema + PostGIS extensions schema only
REVOKE ALL ON SCHEMA civicpulse FROM PUBLIC;
GRANT USAGE ON SCHEMA civicpulse TO civicpulse_app;
GRANT USAGE ON SCHEMA extensions TO civicpulse_app;

-- Least-privilege table DML on existing CivicPulse operational tables (no TRUNCATE, TRIGGER, REFERENCES, or DDL)
GRANT SELECT, INSERT, UPDATE, DELETE
    ON ALL TABLES IN SCHEMA civicpulse
    TO civicpulse_app;

-- Append-only enforcement on immutable history and audit logs (no UPDATE or DELETE at runtime)
REVOKE UPDATE, DELETE ON TABLE civicpulse.status_history FROM civicpulse_app;
REVOKE UPDATE, DELETE ON TABLE civicpulse.complaint_audit_logs FROM civicpulse_app;

-- Exclude alembic_version mutations from runtime role (migrations run strictly under DATABASE_MIGRATION_URL)
REVOKE INSERT, UPDATE, DELETE ON TABLE civicpulse.alembic_version FROM civicpulse_app;
GRANT SELECT ON TABLE civicpulse.alembic_version TO civicpulse_app;

-- Sequence usage for complaint reference code generation (civicpulse.complaint_ref_seq)
GRANT USAGE, SELECT
    ON ALL SEQUENCES IN SCHEMA civicpulse
    TO civicpulse_app;

-- Default privileges for future migrations owned by postgres (future audit tables should explicitly REVOKE UPDATE, DELETE)
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA civicpulse
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO civicpulse_app;

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA civicpulse
    GRANT USAGE, SELECT ON SEQUENCES TO civicpulse_app;

-- Verification query (expected: app_schema_usage = true, superuser = false, anon_schema_usage = false,
-- and status_history_update = false / audit_log_delete = false):
-- SELECT
--     rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls,
--     has_schema_privilege('civicpulse_app', 'civicpulse', 'USAGE') AS app_schema_usage,
--     has_schema_privilege('anon', 'civicpulse', 'USAGE') AS anon_schema_usage,
--     has_table_privilege('civicpulse_app', 'civicpulse.status_history', 'UPDATE') AS status_history_update,
--     has_table_privilege('civicpulse_app', 'civicpulse.complaint_audit_logs', 'DELETE') AS audit_log_delete
-- FROM pg_roles WHERE rolname = 'civicpulse_app';
