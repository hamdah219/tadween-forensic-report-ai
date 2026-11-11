"""Reject self-approval at the database with a trigger."""

from django.db import migrations

FORWARD_SQL = """
CREATE OR REPLACE FUNCTION reject_self_approval()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.approver_id = (
        SELECT created_by_id
        FROM report_version
        WHERE id = NEW.report_version_id
    ) THEN
        RAISE EXCEPTION 'self_approval_forbidden'
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS approval_reject_self_approval ON approval;
CREATE TRIGGER approval_reject_self_approval
BEFORE INSERT OR UPDATE ON approval
FOR EACH ROW
EXECUTE FUNCTION reject_self_approval();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS approval_reject_self_approval ON approval;
DROP FUNCTION IF EXISTS reject_self_approval();
"""


class Migration(migrations.Migration):
    """Install the self-approval trigger on approval."""

    dependencies = [
        ("approval", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=FORWARD_SQL, reverse_sql=REVERSE_SQL),
    ]
