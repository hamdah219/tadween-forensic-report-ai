"""Standard API error bodies from Section C."""

from typing import Any

from django.http import JsonResponse


def error_response(
    code: str,
    message: str,
    *,
    status: int,
    fields: dict[str, Any] | None = None,
) -> JsonResponse:
    """Return {"error": {"code", "message", "fields"}} with an HTTP status."""
    return JsonResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "fields": fields or {},
            }
        },
        status=status,
    )


def forbidden(message: str = "Forbidden") -> JsonResponse:
    """Return HTTP 403 with code forbidden."""
    return error_response("forbidden", message, status=403)


def not_found(message: str = "Not found") -> JsonResponse:
    """Return HTTP 404 with code not_found."""
    return error_response("not_found", message, status=404)
