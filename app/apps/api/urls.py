"""URL routes for /api/v1."""

from django.urls import path

from apps.api.views import create_generation_job_view, get_generation_job_view

urlpatterns = [
    path("generation-jobs", create_generation_job_view, name="api_create_generation_job"),
    path(
        "generation-jobs/<uuid:job_id>",
        get_generation_job_view,
        name="api_get_generation_job",
    ),
]
