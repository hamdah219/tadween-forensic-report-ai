"""Map DRF auth failures to Section C error bodies."""

from rest_framework import status
from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import exception_handler

from apps.api.errors import error_body


def tadween_exception_handler(exc: Exception, context: dict) -> Response | None:
    """Return Section C bodies for 401 and 403 from DRF."""
    if isinstance(exc, NotAuthenticated):
        return Response(
            error_body("not_authenticated", "Authentication required"),
            status=status.HTTP_401_UNAUTHORIZED,
        )
    if isinstance(exc, PermissionDenied):
        return Response(
            error_body("forbidden", "Forbidden"),
            status=status.HTTP_403_FORBIDDEN,
        )
    return exception_handler(exc, context)
