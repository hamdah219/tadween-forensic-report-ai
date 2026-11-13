"""Pytest settings.

Uses PostgreSQL in the Docker Compose `postgres` service.
Run tests with: docker compose run --rm test
"""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only")
os.environ.setdefault(
    "DATABASE_URL",
    "postgres://app:change-me@postgres:5432/app",
)
os.environ.setdefault("REDIS_URL", "redis://redis:6379/0")
os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
os.environ.setdefault("OLLAMA_MODEL", "mistral:7b-instruct-v0.3-q4_K_M")
os.environ.setdefault("OLLAMA_TIMEOUT_S", "180")
os.environ.setdefault("OLLAMA_KEEP_ALIVE", "30m")
os.environ.setdefault("QUEUE_LIMIT", "10")
os.environ.setdefault("INPUT_CHAR_LIMIT", "14413")
os.environ.setdefault("AI_DRAFTING_ENABLED", "false")
os.environ.setdefault("ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")
os.environ.setdefault("PDF_EXPORTS_DIR", "/tmp/tadween_pdf_exports_test")
os.environ.setdefault("CSRF_TRUSTED_ORIGINS", "http://testserver")

from .base import *  # noqa: E402,F403

ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
# Cookies stay Secure in production settings. Pytest uses HTTP.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
PDF_EXPORTS_DIR = "/tmp/tadween_pdf_exports_test"
CSRF_TRUSTED_ORIGINS = ["http://testserver"]
