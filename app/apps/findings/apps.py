from django.apps import AppConfig


class FindingsConfig(AppConfig):
    """Structured findings, evidence IDs, conclusions, and limitations."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.findings"
