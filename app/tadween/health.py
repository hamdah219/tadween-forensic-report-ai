"""Health check for web. It tests the database and redis."""

import logging

import redis
from django.conf import settings
from django.db import connection
from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


def database_is_up() -> bool:
    """Return True when the database answers a query."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Database health check failed")
        return False
    return True


def redis_is_up() -> bool:
    """Return True when redis answers PING."""
    client = None
    try:
        client = redis.Redis.from_url(settings.REDIS_URL)
        return bool(client.ping())
    except Exception:
        logger.exception("Redis health check failed")
        return False
    finally:
        if client is not None:
            client.close()


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    """Return 200 when the database and redis are up."""
    database_ok = database_is_up()
    redis_ok = redis_is_up()
    ready = database_ok and redis_ok
    body = {
        "status": "ok" if ready else "unavailable",
        "database": "ok" if database_ok else "down",
        "redis": "ok" if redis_ok else "down",
    }
    return JsonResponse(body, status=200 if ready else 503)
