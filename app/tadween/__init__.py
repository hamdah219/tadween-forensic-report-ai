"""Tadween web application."""

from tadween.celery import app as celery_app

__all__ = ("celery_app",)
