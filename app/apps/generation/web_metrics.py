"""Prometheus metrics exposed by web (queue length gauge)."""

from __future__ import annotations

import logging

from prometheus_client.core import REGISTRY, GaugeMetricFamily
from prometheus_client.registry import Collector

logger = logging.getLogger(__name__)

_registered = False


class QueueLengthCollector(Collector):
    """Scrape-time gauge: number of generation jobs in status queued."""

    def collect(self):  # noqa: ANN201
        """Yield generation_queue_length from postgres."""
        value = 0.0
        try:
            from apps.generation.models import GenerationJob

            value = float(
                GenerationJob.objects.filter(status=GenerationJob.Status.QUEUED).count()
            )
        except Exception:
            logger.exception("Failed to read generation queue length")
        metric = GaugeMetricFamily(
            "generation_queue_length",
            "Number of generation jobs with status queued.",
        )
        metric.add_metric([], value)
        yield metric


def register_web_metrics() -> None:
    """Register the queue-length collector once (web process only)."""
    global _registered
    if _registered:
        return
    REGISTRY.register(QueueLengthCollector())
    _registered = True
    logger.info("Registered generation_queue_length collector")
