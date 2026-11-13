"""Celery application for the worker."""

import os

from celery import Celery
from celery.signals import worker_ready

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tadween.settings.dev")

app = Celery("tadween")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@worker_ready.connect
def _start_worker_metrics(**kwargs: object) -> None:
    """Expose /metrics on 9808 and start the Ollama status checker."""
    # Import after Django settings are ready.
    from apps.generation.metrics import start_worker_metrics

    start_worker_metrics()
