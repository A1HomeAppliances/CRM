-- =====================================================
-- A1 CRM  |  Tables (fixed)
-- =====================================================

CREATE TABLE IF NOT EXISTS customers (
    customer_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    first_name       VARCHAR(100) NOT NULL,
    last_name        VARCHAR(100) NOT NULL,
    phone            VARCHAR(20)  NOT NULL,
    customer_address TEXT,
    birth_date       DATE
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_number  BIGINT NOT NULL,
    customer_id     BIGINT NOT NULL,
    invoice_date    DATE NOT NULL,
    invoice_amount  NUMERIC(15, 2) NOT NULL,
    total_amount    NUMERIC(15, 2) NOT NULL,
    invoice_status  TEXT,

    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE IF NOT EXISTS payments (
    payments_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id      BIGINT NOT NULL,
    mount_payment   BIGINT NOT NULL,
    payment_date    DATE,
    payment_method  TEXT NOT NULL,

    FOREIGN KEY (invoice_id) REFERENCES invoices(invoice_id)
);

CREATE TABLE IF NOT EXISTS checks (
    check_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id    BIGINT NOT NULL,
    check_number  BIGINT NOT NULL,
    check_amount  BIGINT NOT NULL,
    check_status  TEXT NOT NULL,

    FOREIGN KEY (invoice_id) REFERENCES invoices(invoice_id)
);

CREATE TABLE IF NOT EXISTS users (
    user_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username        VARCHAR(100) NOT NULL UNIQUE,
    user_password   TEXT NOT NULL,          -- bcrypt hash, never plain text
    user_permision  INT NOT NULL DEFAULT 0
);

-- =====================================================
-- A1 CRM  |  Audit log (PostgreSQL)
-- Run once on database a1crm
-- =====================================================

-- 1) Audit table -------------------------------------
CREATE TABLE IF NOT EXISTS audit_log (
    audit_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_id       BIGINT,                  -- app user (from set_config)
    actor_name     TEXT,
    action         TEXT NOT NULL,           -- INSERT / UPDATE / DELETE / LOGIN / ...
    table_name     TEXT NOT NULL,
    record_id      TEXT,
    changed_fields TEXT[],                  -- only for UPDATE
    old_values     JSONB,
    new_values     JSONB,
    db_user        TEXT DEFAULT current_user,
    client_ip      INET DEFAULT inet_client_addr(),
    note           TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_record ON audit_log (table_name, record_id);
CREATE INDEX IF NOT EXISTS idx_audit_actor  ON audit_log (actor_id, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_time   ON audit_log (created_at);

-- 2) Generic row trigger -----------------------------
-- Usage: EXECUTE FUNCTION audit_trigger('<primary key column>')
-- user_password is NEVER stored; we only record that it changed.
CREATE OR REPLACE FUNCTION audit_trigger() RETURNS trigger AS $$
DECLARE
    pk       TEXT := TG_ARGV[0];
    old_j    JSONB;
    new_j    JSONB;
    changed  TEXT[];
    actor_id BIGINT := NULLIF(current_setting('app.user_id', true), '')::BIGINT;
    actor_nm TEXT   := NULLIF(current_setting('app.user_name', true), '');
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        old_j := to_jsonb(OLD) - 'user_password';
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        new_j := to_jsonb(NEW) - 'user_password';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        SELECT array_agg(n.key) INTO changed
        FROM jsonb_each(new_j) AS n(key, value)
        WHERE (old_j -> n.key) IS DISTINCT FROM n.value;

        IF (to_jsonb(OLD) -> 'user_password') IS DISTINCT FROM (to_jsonb(NEW) -> 'user_password') THEN
            changed := array_append(changed, 'user_password');
        END IF;

        IF changed IS NULL THEN        -- nothing really changed
            RETURN NEW;
        END IF;
    END IF;

    INSERT INTO audit_log (actor_id, actor_name, action, table_name, record_id,
                           changed_fields, old_values, new_values)
    VALUES (actor_id, actor_nm, TG_OP, TG_TABLE_NAME,
            COALESCE(new_j, old_j) ->> pk,
            changed, old_j, new_j);

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 3) Attach to the tables ----------------------------
DROP TRIGGER IF EXISTS trg_audit_customers ON customers;
CREATE TRIGGER trg_audit_customers
    AFTER INSERT OR UPDATE OR DELETE ON customers
    FOR EACH ROW EXECUTE FUNCTION audit_trigger('customer_id');

DROP TRIGGER IF EXISTS trg_audit_invoices ON invoices;
CREATE TRIGGER trg_audit_invoices
    AFTER INSERT OR UPDATE OR DELETE ON invoices
    FOR EACH ROW EXECUTE FUNCTION audit_trigger('invoice_id');

DROP TRIGGER IF EXISTS trg_audit_payments ON payments;
CREATE TRIGGER trg_audit_payments
    AFTER INSERT OR UPDATE OR DELETE ON payments
    FOR EACH ROW EXECUTE FUNCTION audit_trigger('payments_id');

DROP TRIGGER IF EXISTS trg_audit_checks ON checks;
CREATE TRIGGER trg_audit_checks
    AFTER INSERT OR UPDATE OR DELETE ON checks
    FOR EACH ROW EXECUTE FUNCTION audit_trigger('check_id');

DROP TRIGGER IF EXISTS trg_audit_users ON users;
CREATE TRIGGER trg_audit_users
    AFTER INSERT OR UPDATE OR DELETE ON users
    FOR EACH ROW EXECUTE FUNCTION audit_trigger('user_id');

-- 4) Make the audit log append-only ------------------
CREATE OR REPLACE FUNCTION audit_block_changes() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_immutable ON audit_log;
CREATE TRIGGER trg_audit_immutable
    BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_block_changes();

DROP TRIGGER IF EXISTS trg_audit_no_truncate ON audit_log;
CREATE TRIGGER trg_audit_no_truncate
    BEFORE TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit_block_changes();

-- 5) Handy query: history of one record --------------
-- SELECT created_at, actor_name, action, changed_fields, old_values, new_values
-- FROM audit_log
-- WHERE table_name = 'customers' AND record_id = '1'
-- ORDER BY audit_id;
