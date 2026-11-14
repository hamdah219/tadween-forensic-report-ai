import sys

from django.apps import AppConfig


class GenerationConfig(AppConfig):
    """Create and poll generation jobs."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.generation"

    def ready(self) -> None:
        """Register web queue-length metrics outside Celery and migrate."""
        argv = " ".join(sys.argv)
        settings_module = __import__("os").environ.get("DJANGO_SETTINGS_MODULE", "")
        if (
            "celery" in argv
            or "migrate" in argv
            or "pytest" in argv
            or "run_eval" in argv
            or settings_module.endswith("eval_cli")
        ):
            return
        from apps.generation.web_metrics import register_web_metrics

        register_web_metrics()
