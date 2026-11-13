"""DRF views for /api/v1 (Section C)."""

from __future__ import annotations

from django.http import HttpResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import can_view_case
from apps.api.errors import api_error
from apps.approval.services import approve_report_version
from apps.export.services import export_report_pdf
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


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def approve_report_version_view(request: Request, version_id: int) -> Response:
    """I3 — Approve a report version or request changes."""
    body = request.data if isinstance(request.data, dict) else {}
    raw_number = body.get("version_number")
    try:
        version_number = int(raw_number) if raw_number is not None else None
    except (TypeError, ValueError):
        version_number = None
    result = approve_report_version(
        user=request.user,
        version_id=version_id,
        version_number=version_number,
        decision=str(body.get("decision") or "approved"),
        comment=body.get("comment"),
    )
    return Response(result.body, status=result.status_code)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def report_version_pdf_view(request: Request, version_id: int):
    """I4 — Download the approved PDF."""
    result = export_report_pdf(user=request.user, version_id=version_id)
    if result.status_code != 200 or result.pdf_bytes is None:
        body = result.body or {
            "error": {
                "code": "not_found",
                "message": "PDF not available",
                "fields": {},
            }
        }
        error = body.get("error", {})
        return api_error(
            str(error.get("code", "not_found")),
            str(error.get("message", "PDF not available")),
            status=result.status_code,
            fields=error.get("fields") or {},
        )
    response = HttpResponse(result.pdf_bytes, content_type="application/pdf")
    file_name = result.file_name or "report.pdf"
    response["Content-Disposition"] = f'attachment; filename="{file_name}"'
    return response
