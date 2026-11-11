from django.apps import AppConfig


class ApprovalConfig(AppConfig):
    """A different supervisor approves one exact version."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.approval"
