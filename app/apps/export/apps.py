from django.apps import AppConfig


class ExportConfig(AppConfig):
    """Build the approved PDF with WeasyPrint."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.export"
