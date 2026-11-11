"""Tests for GET /health."""

from unittest.mock import patch

from django.test import Client, TestCase


class HealthTests(TestCase):
    """Health check responses."""

    def test_health_returns_200_when_database_is_available(self) -> None:
        """GET /health returns 200 when the database answers."""
        # SIMULATED: redis does not run during pytest. The ping stands in for a live redis.
        with patch("tadween.health.redis.Redis.from_url") as from_url:
            from_url.return_value.ping.return_value = True
            response = Client().get("/health")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["database"], "ok")
        self.assertEqual(body["redis"], "ok")
