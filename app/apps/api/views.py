"""DRF views for /api/v1 (Section C)."""

from __future__ import annotations

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import can_view_case
from apps.api.errors import api_error
from apps.generation.models import GenerationJob
from apps.generation.services import create_generation_job, serialize_job


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_generation_job_view(request: Request) -> Response:
    """I1 — Create a generation job."""
    body = request.data if isinstance(request.data, dict) else {}
    result = create_generation_job(
        user=request.user,
        idempotency_key_raw=request.headers.get("Idempotency-Key"),
        body=body,
    )
    response = Response(result.body, status=result.status_code)
    if result.headers:
        for key, value in result.headers.items():
            response[key] = value
    return response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_generation_job_view(request: Request, job_id: str) -> Response:
    """I2 — Poll a generation job."""
    job = (
        GenerationJob.objects.select_related(
            "case",
            "template_version",
            "report_version",
        )
        .filter(pk=job_id)
        .first()
    )
    if job is None or not can_view_case(request.user, job.case):
        return api_error("not_found", "Generation job not found", status=404)
    return Response(serialize_job(job))
