"""Minimal Django settings for the host evaluator CLI (no Compose required)."""

from __future__ import annotations

import os
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]

os.environ.setdefault("DJANGO_SECRET_KEY", "evaluator-cli-only")
os.environ.setdefault("DATABASE_URL", "postgres://unused:unused@127.0.0.1:5432/unused")
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6379/0")
os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
os.environ.setdefault("OLLAMA_MODEL", "mistral:7b-instruct-v0.3-q4_K_M")
os.environ.setdefault("OLLAMA_TIMEOUT_S", "180")
os.environ.setdefault("OLLAMA_KEEP_ALIVE", "30m")
os.environ.setdefault("QUEUE_LIMIT", "10")
os.environ.setdefault("INPUT_CHAR_LIMIT", "14413")
os.environ.setdefault("AI_DRAFTING_ENABLED", "true")
os.environ.setdefault("ALLOWED_HOSTS", "localhost,127.0.0.1")
os.environ.setdefault("PDF_EXPORTS_DIR", str(_REPO / "evaluator" / "out" / "pdf_tmp"))
os.environ.setdefault("PROMPTS_DIR", str(_REPO / "prompts"))
os.environ.setdefault("REPORT_TEMPLATES_DIR", str(_REPO / "templates"))

from .base import *  # noqa: E402,F403

# Evaluator never opens the database; use sqlite so setup does not need postgres.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(_REPO / "evaluator" / "out" / "eval_cli.sqlite3"),
    }
}
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
CELERY_TASK_ALWAYS_EAGER = True
PROMPTS_DIR = _REPO / "prompts"
REPORT_TEMPLATES_DIR = _REPO / "templates"
