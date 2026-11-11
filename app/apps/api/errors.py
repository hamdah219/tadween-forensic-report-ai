"""Standard API error bodies from Section C."""

from typing import Any

from django.http import JsonResponse
from rest_framework.response import Response


def error_body(
    code: str,
    message: str,
    *,
    fields: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return {"error": {"code", "message", "fields"}}."""
    return {
        "error": {
            "code": code,
            "message": message,
            "fields": fields or {},
        }
    }


def error_response(
    code: str,
    message: str,
    *,
    status: int,
    fields: dict[str, Any] | None = None,
) -> JsonResponse:
    """Return a Django JSON error response with an HTTP status."""
    return JsonResponse(error_body(code, message, fields=fields), status=status)


def api_error(
    code: str,
    message: str,
    *,
    status: int,
    fields: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Response:
    """Return a DRF Response with the Section C error body."""
    response = Response(error_body(code, message, fields=fields), status=status)
    if headers:
        for key, value in headers.items():
            response[key] = value
    return response


def forbidden(message: str = "Forbidden") -> JsonResponse:
    """Return HTTP 403 with code forbidden."""
    return error_response("forbidden", message, status=403)


def not_found(message: str = "Not found") -> JsonResponse:
    """Return HTTP 404 with code not_found."""
    return error_response("not_found", message, status=404)
