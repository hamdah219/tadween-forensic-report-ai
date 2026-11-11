"""Tests for apps.generation.ollama_client (mocked HTTP)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
import requests

from apps.generation.ollama_client import OllamaClientError, generate

pytestmark = pytest.mark.django_db

SCHEMA = {
    "type": "object",
    "properties": {"sections": {"type": "array"}},
}


def test_generate_success() -> None:
    """A valid Ollama JSON body returns OllamaResult fields."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "response": '{"sections":[]}',
        "prompt_eval_count": 10,
        "eval_count": 5,
        "total_duration": 1_000_000,
        "load_duration": 2,
        "eval_duration": 3,
    }
    session = MagicMock()
    session.post.return_value = mock_response
    result = generate(
        system="sys",
        user="user",
        schema=SCHEMA,
        seed=1,
        session=session,
    )
    assert result.response_text == '{"sections":[]}'
    assert result.prompt_eval_count == 10
    session.post.assert_called_once()
    payload = session.post.call_args.kwargs["json"]
    assert payload["stream"] is False
    assert payload["options"]["num_ctx"] == 8192
    assert payload["options"]["num_predict"] == 1024
    assert payload["options"]["temperature"] == 0.2
    assert payload["format"] == SCHEMA


def test_generate_timeout() -> None:
    """Timeout maps to ollama_timeout."""
    session = MagicMock()
    session.post.side_effect = requests.Timeout()
    with pytest.raises(OllamaClientError) as exc:
        generate(system="s", user="u", schema=SCHEMA, session=session)
    assert exc.value.code == "ollama_timeout"


def test_generate_connection_error_retries_once() -> None:
    """Connection error retries once after 5 s, then ollama_unavailable."""
    session = MagicMock()
    session.post.side_effect = [
        requests.ConnectionError("down"),
        requests.ConnectionError("still down"),
    ]
    with patch("apps.generation.ollama_client.time.sleep") as sleep:
        with patch("apps.generation.ollama_client.ollama_retry_total") as counter:
            with pytest.raises(OllamaClientError) as exc:
                generate(system="s", user="u", schema=SCHEMA, session=session)
    assert exc.value.code == "ollama_unavailable"
    assert session.post.call_count == 2
    sleep.assert_called_once_with(5)
    counter.inc.assert_called_once()


def test_generate_model_404() -> None:
    """HTTP 404 maps to ollama_unavailable."""
    mock_response = MagicMock()
    mock_response.status_code = 404
    session = MagicMock()
    session.post.return_value = mock_response
    with pytest.raises(OllamaClientError) as exc:
        generate(system="s", user="u", schema=SCHEMA, session=session)
    assert exc.value.code == "ollama_unavailable"


def test_generate_invalid_json_body() -> None:
    """Non-JSON response body maps to invalid_output."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.side_effect = requests.exceptions.JSONDecodeError("x", "doc", 0)
    session = MagicMock()
    session.post.return_value = mock_response
    with pytest.raises(OllamaClientError) as exc:
        generate(system="s", user="u", schema=SCHEMA, session=session)
    assert exc.value.code == "invalid_output"


def test_qwen_sets_think_false(settings) -> None:
    """qwen3 models send think false."""
    settings.OLLAMA_MODEL = "qwen3:8b"
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"response": "{}"}
    session = MagicMock()
    session.post.return_value = mock_response
    generate(system="s", user="u", schema=SCHEMA, session=session, model="qwen3:8b")
    assert session.post.call_args.kwargs["json"]["think"] is False
