CREATE TABLE IF NOT EXISTS access_audit_events (
    id BIGSERIAL PRIMARY KEY,
    issuer TEXT NOT NULL,
    subject TEXT NOT NULL,
    email TEXT NOT NULL,
    action TEXT NOT NULL,
    request_method TEXT NOT NULL,
    request_path TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_access_audit_events_created_at
    ON access_audit_events (created_at DESC);

CREATE OR REPLACE FUNCTION prevent_access_audit_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'access audit events are append-only';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_access_audit_events_append_only ON access_audit_events;
CREATE TRIGGER trg_access_audit_events_append_only
    BEFORE UPDATE OR DELETE ON access_audit_events
    FOR EACH ROW EXECUTE FUNCTION prevent_access_audit_mutation();
