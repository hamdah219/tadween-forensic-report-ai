from django.contrib.auth import authenticate, login
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from generation.models import GenerationJob
from generation.tasks import run_job


def _job_body(job):
    body = {
        "job_id": str(job.id),
        "status": job.status,
    }
    if job.draft_text:
        body["draft"] = job.draft_text
    if job.error_code:
        body["error_code"] = job.error_code
    return body


@ensure_csrf_cookie
def health(request):
    return HttpResponse("ok")


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    user = authenticate(
        request,
        username=request.data.get("username"),
        password=request.data.get("password"),
    )
    if user is None:
        return Response(status=401)
    login(request, user)
    return Response(status=204)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_job(request):
    key = request.headers.get("Idempotency-Key")
    if not key:
        return Response(status=400)
    existing = GenerationJob.objects.filter(idempotency_key=key).first()
    if existing is not None:
        return Response(_job_body(existing), status=200)
    findings = request.data.get("findings_text")
    if not findings:
        return Response(status=400)
    try:
        with transaction.atomic():
            job = GenerationJob.objects.create(
                idempotency_key=key,
                findings_text=findings,
                status="queued",
            )
            job_id = str(job.id)
            transaction.on_commit(lambda: run_job.delay(job_id))
    except IntegrityError:
        existing = GenerationJob.objects.get(idempotency_key=key)
        return Response(_job_body(existing), status=200)
    return Response(_job_body(job), status=202)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def job_detail(request, job_id):
    job = get_object_or_404(GenerationJob, pk=job_id)
    return Response(_job_body(job))
