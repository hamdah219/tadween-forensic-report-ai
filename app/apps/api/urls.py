"""URL routes for /api/v1."""

from django.urls import path

from apps.api.views import (
    approve_report_version_view,
    create_generation_job_view,
    get_generation_job_view,
    report_version_pdf_view,
)

urlpatterns = [
    path("generation-jobs", create_generation_job_view, name="api_create_generation_job"),
    path(
        "generation-jobs/<uuid:job_id>",
        get_generation_job_view,
        name="api_get_generation_job",
    ),
    path(
        "report-versions/<int:version_id>/approve",
        approve_report_version_view,
        name="api_approve_report_version",
    ),
    path(
        "report-versions/<int:version_id>/pdf",
        report_version_pdf_view,
        name="api_report_version_pdf",
    ),
]
