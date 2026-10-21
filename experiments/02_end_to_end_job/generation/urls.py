from django.urls import path

from generation.views import create_job, job_detail, login_view

urlpatterns = [
    path("login", login_view),
    path("generation-jobs", create_job),
    path("generation-jobs/<uuid:job_id>", job_detail),
]
