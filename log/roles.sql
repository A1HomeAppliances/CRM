-- =====================================================
-- A1 CRM  |  App role with minimum permissions
--
-- Run ONCE, as the PostgreSQL admin (postgres), connected to
-- database a1crm, AFTER setup_all.sql.
--
-- STEP 1: change the password on the line marked  <<< CHANGE
-- STEP 2: run the whole file
-- STEP 3: in the app set  CRM_DB_USER=crm_app  and  CRM_DB_PASSWORD=<that password>
--
-- Result: the app can read/insert/update, but it can NOT delete data,
-- can NOT change or erase audit_log, and can NOT turn the audit triggers off.
-- (Never connect the app as the user that owns the tables.)
-- =====================================================

DO $$
DECLARE
    app_pw TEXT := 'CHANGE_ME_STRONG_PASSWORD';      -- <<< CHANGE
BEGIN
    IF app_pw LIKE 'CHANGE_ME%' THEN
        RAISE EXCEPTION 'Edit the password at the top of roles.sql first';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crm_app') THEN
        EXECUTE format(
            'CREATE ROLE crm_app LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE',
            app_pw);
    ELSE
        EXECUTE format('ALTER ROLE crm_app PASSWORD %L', app_pw);
    END IF;
END $$;

-- Nobody else may connect or create objects by default
REVOKE ALL ON DATABASE a1crm FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT CONNECT ON DATABASE a1crm TO crm_app;
GRANT USAGE ON SCHEMA public TO crm_app;

-- Business tables: read, insert, update (no DELETE, no TRUNCATE)
GRANT SELECT, INSERT, UPDATE ON customers, invoices, payments, checks, users TO crm_app;

-- Audit log: read + add only
GRANT SELECT, INSERT ON audit_log TO crm_app;

-- If you later add a delete feature, enable only what you need, e.g.:
-- GRANT DELETE ON customers, invoices, payments, checks TO crm_app;

-- -----------------------------------------------------
-- Optional check (should FAIL with "permission denied"):
--   BEGIN;
--   SET LOCAL ROLE crm_app;
--   DELETE FROM audit_log;
--   ROLLBACK;
-- -----------------------------------------------------
