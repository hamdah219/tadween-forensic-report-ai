from django.apps import AppConfig


class ReviewConfig(AppConfig):
    """Show findings beside the draft. Edit, reject, or regenerate."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.review"
