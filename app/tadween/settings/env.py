"""Read required settings from environment variables."""

import os
from typing import Any
from urllib.parse import unquote, urlparse


def require_env(name: str) -> str:
    """Return a non-empty environment variable."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing environment variable: {name}")
    return value


def require_int(name: str) -> int:
    """Return an environment variable as an integer."""
    raw = require_env(name)
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"Environment variable {name} must be an integer") from exc


def require_bool(name: str) -> bool:
    """Return an environment variable as a boolean."""
    raw = require_env(name).lower()
    if raw in {"1", "true", "yes"}:
        return True
    if raw in {"0", "false", "no"}:
        return False
    raise RuntimeError(f"Environment variable {name} must be true or false")


def require_hosts(name: str) -> list[str]:
    """Return a comma-separated list of host names."""
    hosts = [host.strip() for host in require_env(name).split(",") if host.strip()]
    if not hosts:
        raise RuntimeError(f"Environment variable {name} is empty")
    return hosts


def postgres_from_url(url: str) -> dict[str, Any]:
    """Build a Django PostgreSQL setting from a DATABASE_URL."""
    parsed = urlparse(url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise RuntimeError("DATABASE_URL must start with postgres:// or postgresql://")
    database_name = parsed.path.lstrip("/")
    if not parsed.hostname or not parsed.username or not database_name or parsed.password is None:
        raise RuntimeError("DATABASE_URL must include a user, password, host, and database name")
    # statement_timeout is 10 s (Section H).
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": database_name,
        "USER": unquote(parsed.username),
        "PASSWORD": unquote(parsed.password),
        "HOST": parsed.hostname,
        "PORT": parsed.port or 5432,
        "OPTIONS": {"options": "-c statement_timeout=10000"},
    }
