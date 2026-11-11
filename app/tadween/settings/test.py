"""Pytest settings.

The database is SQLite in memory so the suite can run before Docker starts.
The running application still uses PostgreSQL.
"""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-only")
os.environ.setdefault("DATABASE_URL", "postgres://test:test@localhost:5432/app")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
os.environ.setdefault("OLLAMA_MODEL", "mistral:7b-instruct-v0.3-q4_K_M")
os.environ.setdefault("OLLAMA_TIMEOUT_S", "180")
os.environ.setdefault("OLLAMA_KEEP_ALIVE", "30m")
os.environ.setdefault("QUEUE_LIMIT", "10")
os.environ.setdefault("INPUT_CHAR_LIMIT", "14413")
os.environ.setdefault("AI_DRAFTING_ENABLED", "false")
os.environ.setdefault("ALLOWED_HOSTS", "testserver,localhost,127.0.0.1")

from .base import *  # noqa: E402,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
