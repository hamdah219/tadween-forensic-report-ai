from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Login, roles, section, and case permissions."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
