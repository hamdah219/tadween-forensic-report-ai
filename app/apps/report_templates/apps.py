from django.apps import AppConfig


class ReportTemplatesConfig(AppConfig):
    """Versioned forms and templates for each report type."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.report_templates"
