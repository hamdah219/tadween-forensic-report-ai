"""Worker Prometheus metrics on port 9808 and ollama status checks."""

from __future__ import annotations

import logging
import threading
import time

import redis
import requests
from django.conf import settings
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, start_http_server

logger = logging.getLogger(__name__)

WORKER_METRICS_PORT = 9808
OLLAMA_CHECK_INTERVAL_S = 30
OLLAMA_STATUS_KEY = "ollama_status"
OLLAMA_STATUS_TTL_S = 60

# Dedicated registry so worker gauges do not appear on web /metrics.
WORKER_REGISTRY = CollectorRegistry()

generation_duration_seconds = Histogram(
    "generation_duration_seconds",
    "Wall time for one generation.run_job.v1 run.",
    buckets=(1, 2, 5, 10, 30, 60, 120, 180, 200),
    registry=WORKER_REGISTRY,
)

generation_job_results_total = Counter(
    "generation_job_results_total",
    "Generation job terminal results by status and error code.",
    ["status", "error_code"],
    registry=WORKER_REGISTRY,
)

ollama_retry_total = Counter(
    "ollama_retry_total",
    "Number of Ollama connection retries (one retry after 5 s).",
    registry=WORKER_REGISTRY,
)

ollama_up = Gauge(
    "ollama_up",
    "1 when the last Ollama /api/version check succeeded, else 0.",
    registry=WORKER_REGISTRY,
)

prompt_eval_count = Histogram(
    "prompt_eval_count",
    "prompt_eval_count reported by Ollama for each successful call.",
    buckets=(100, 500, 1000, 2000, 3000, 4000, 6000, 8192),
    registry=WORKER_REGISTRY,
)

_metrics_started = False
_checker_started = False


def record_job_result(status: str, error_code: str | None = None) -> None:
    """Increment the job results counter."""
    generation_job_results_total.labels(
        status=status,
        error_code=error_code or "none",
    ).inc()


def write_ollama_status(value: str) -> None:
    """Write ollama_status to redis with a 60 s expiry."""
    client = None
    try:
        client = redis.Redis.from_url(settings.REDIS_URL)
        client.setex(OLLAMA_STATUS_KEY, OLLAMA_STATUS_TTL_S, value)
    except Exception:
        logger.exception("Failed to write redis key %s", OLLAMA_STATUS_KEY)
    finally:
        if client is not None:
            client.close()


def read_ollama_status() -> str:
    """
    Return up or down from redis.

    A missing key counts as down (Section H).
    """
    client = None
    try:
        client = redis.Redis.from_url(settings.REDIS_URL)
        raw = client.get(OLLAMA_STATUS_KEY)
        if raw is None:
            return "down"
        text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        return "up" if text == "up" else "down"
    except Exception:
        logger.exception("Failed to read redis key %s", OLLAMA_STATUS_KEY)
        return "down"
    finally:
        if client is not None:
            client.close()


def check_ollama_once() -> bool:
    """Call Ollama /api/version once. Update gauge and redis key."""
    url = settings.OLLAMA_BASE_URL.rstrip("/") + "/api/version"
    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        ollama_up.set(1)
        write_ollama_status("up")
        return True
    except Exception:
        logger.warning("Ollama /api/version check failed")
        ollama_up.set(0)
        write_ollama_status("down")
        return False


def _ollama_checker_loop() -> None:
    """Background loop: check Ollama every 30 s."""
    while True:
        check_ollama_once()
        time.sleep(OLLAMA_CHECK_INTERVAL_S)


def start_worker_metrics() -> None:
    """Start the /metrics HTTP server and the Ollama checker thread."""
    global _metrics_started, _checker_started
    if not _metrics_started:
        start_http_server(WORKER_METRICS_PORT, registry=WORKER_REGISTRY)
        _metrics_started = True
        logger.info("Worker metrics listening on %s", WORKER_METRICS_PORT)
    if not _checker_started:
        check_ollama_once()
        thread = threading.Thread(
            target=_ollama_checker_loop,
            name="ollama-status-checker",
            daemon=True,
        )
        thread.start()
        _checker_started = True
        logger.info("Ollama status checker started (every %ss)", OLLAMA_CHECK_INTERVAL_S)
