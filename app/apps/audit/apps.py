from django.apps import AppConfig


class AuditConfig(AppConfig):
    """Append-only history of inputs, edits, and approvals."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.audit"
