from django.apps import AppConfig


class ApiConfig(AppConfig):
    """Django REST Framework routes under /api/v1."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.api"
