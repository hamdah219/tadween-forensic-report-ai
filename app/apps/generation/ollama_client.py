"""HTTP client for Ollama /api/generate (Section C I6)."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Any

import requests
from django.conf import settings
from prometheus_client import Counter

logger = logging.getLogger(__name__)

ollama_retry_total = Counter(
    "ollama_retry_total",
    "Number of Ollama connection retries (one retry after 5 s).",
)


class OllamaClientError(Exception):
    """Mapped Ollama failure with a Section C job error code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class OllamaResult:
    """Parsed fields kept from one Ollama response."""

    response_text: str
    prompt_eval_count: int | None
    eval_count: int | None
    total_duration_ns: int | None
    load_duration_ns: int | None
    eval_duration_ns: int | None
    raw: dict[str, Any]


def _build_payload(
    *,
    model: str,
    system: str,
    user: str,
    schema: dict[str, Any],
    seed: int,
    keep_alive: str,
) -> dict[str, Any]:
    """Build the I6 request body."""
    options: dict[str, Any] = {
        "num_ctx": 8192,
        "num_predict": 1024,
        "temperature": 0.2,
        "seed": seed,
    }
    payload: dict[str, Any] = {
        "model": model,
        "system": system,
        "prompt": user,
        "stream": False,
        "keep_alive": keep_alive,
        "format": schema,
        "options": options,
    }
    if model.startswith("qwen3"):
        payload["think"] = False
    return payload


def generate(
    *,
    system: str,
    user: str,
    schema: dict[str, Any],
    seed: int = 1,
    model: str | None = None,
    base_url: str | None = None,
    timeout_s: int | None = None,
    keep_alive: str | None = None,
    session: requests.Session | None = None,
) -> OllamaResult:
    """
    POST /api/generate.

    Retries once after 5 s only on connection errors.
    Maps failures to ollama_timeout, ollama_unavailable, or invalid_output.
    """
    model_name = model or settings.OLLAMA_MODEL
    url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/") + "/api/generate"
    timeout = timeout_s if timeout_s is not None else settings.OLLAMA_TIMEOUT_S
    alive = keep_alive or settings.OLLAMA_KEEP_ALIVE
    payload = _build_payload(
        model=model_name,
        system=system,
        user=user,
        schema=schema,
        seed=seed,
        keep_alive=alive,
    )
    http = session or requests

    attempts = 0
    while True:
        attempts += 1
        try:
            response = http.post(url, json=payload, timeout=timeout)
        except requests.Timeout as exc:
            raise OllamaClientError(
                "ollama_timeout",
                "Ollama request timed out",
            ) from exc
        except requests.ConnectionError as exc:
            if attempts == 1:
                logger.warning("Ollama connection error; retrying once in 5 s")
                ollama_retry_total.inc()
                time.sleep(5)
                continue
            raise OllamaClientError(
                "ollama_unavailable",
                "Ollama is unavailable after retry",
            ) from exc

        if response.status_code == 404:
            raise OllamaClientError(
                "ollama_unavailable",
                "Ollama model not found",
            )
        if response.status_code >= 400:
            raise OllamaClientError(
                "ollama_unavailable",
                f"Ollama HTTP {response.status_code}",
            )

        try:
            body = response.json()
        except json.JSONDecodeError as exc:
            raise OllamaClientError(
                "invalid_output",
                "Ollama response was not valid JSON",
            ) from exc

        if not isinstance(body, dict):
            raise OllamaClientError("invalid_output", "Ollama response root was not an object")

        text = body.get("response", "")
        if not isinstance(text, str):
            raise OllamaClientError("invalid_output", "Ollama response field was not a string")

        return OllamaResult(
            response_text=text,
            prompt_eval_count=body.get("prompt_eval_count"),
            eval_count=body.get("eval_count"),
            total_duration_ns=body.get("total_duration"),
            load_duration_ns=body.get("load_duration"),
            eval_duration_ns=body.get("eval_duration"),
            raw=body,
        )
