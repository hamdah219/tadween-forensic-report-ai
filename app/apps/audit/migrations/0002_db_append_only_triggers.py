"""Reject UPDATE/DELETE on audit_event and UPDATE on input_revision."""

from django.db import migrations

FORWARD_SQL = """
CREATE OR REPLACE FUNCTION reject_audit_event_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'audit_event_append_only'
        USING ERRCODE = 'check_violation';
END;
$$;

DROP TRIGGER IF EXISTS audit_event_reject_update ON audit_event;
CREATE TRIGGER audit_event_reject_update
BEFORE UPDATE ON audit_event
FOR EACH ROW
EXECUTE FUNCTION reject_audit_event_mutation();

DROP TRIGGER IF EXISTS audit_event_reject_delete ON audit_event;
CREATE TRIGGER audit_event_reject_delete
BEFORE DELETE ON audit_event
FOR EACH ROW
EXECUTE FUNCTION reject_audit_event_mutation();

CREATE OR REPLACE FUNCTION reject_input_revision_update()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'input_revision_immutable'
        USING ERRCODE = 'check_violation';
END;
$$;

DROP TRIGGER IF EXISTS input_revision_reject_update ON input_revision;
CREATE TRIGGER input_revision_reject_update
BEFORE UPDATE ON input_revision
FOR EACH ROW
EXECUTE FUNCTION reject_input_revision_update();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS input_revision_reject_update ON input_revision;
DROP FUNCTION IF EXISTS reject_input_revision_update();
DROP TRIGGER IF EXISTS audit_event_reject_delete ON audit_event;
DROP TRIGGER IF EXISTS audit_event_reject_update ON audit_event;
DROP FUNCTION IF EXISTS reject_audit_event_mutation();
"""


class Migration(migrations.Migration):
    """Install database triggers for append-only and immutable rows."""

    dependencies = [
        ("audit", "0001_initial"),
        ("findings", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD_SQL, reverse_sql=REVERSE_SQL),
    ]
