from django.apps import AppConfig


class GenerationConfig(AppConfig):
    """Create and poll generation jobs."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.generation"
