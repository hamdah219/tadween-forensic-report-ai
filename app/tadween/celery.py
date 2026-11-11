"""Celery application for the worker."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tadween.settings.dev")

app = Celery("tadween")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
