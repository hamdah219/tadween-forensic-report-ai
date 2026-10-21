import os

import requests
from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.utils import timezone

from generation.models import GenerationJob


def _fail(job_id, code):
    GenerationJob.objects.filter(pk=job_id).update(
        status="failed",
        error_code=code,
        finished_at=timezone.now(),
    )


def _generate(url, payload, timeout):
    return requests.post(url, json=payload, timeout=timeout)


@shared_task(
    bind=True,
    name="generation.run_job.v1",
    acks_late=True,
    soft_time_limit=180,
    time_limit=200,
    max_retries=1,
)
def run_job(self, job_id):
    job = GenerationJob.objects.get(pk=job_id)
    job.status = "processing"
    job.save(update_fields=["status"])

    model_name = os.environ["OLLAMA_MODEL"]
    payload = {
        "model": model_name,
        "system": "Phrase this fictional finding. Do not add facts. Do not add a conclusion.",
        "prompt": job.findings_text,
        "stream": False,
        "keep_alive": "30m",
        "options": {
            "num_ctx": 8192,
            "num_predict": 1024,
            "temperature": 0.2,
            "seed": 1,
        },
    }
    url = os.environ["OLLAMA_BASE_URL"].rstrip("/") + "/api/generate"
    timeout = int(os.environ["OLLAMA_TIMEOUT_S"])

    try:
        response = _generate(url, payload, timeout)
    except requests.Timeout:
        _fail(job_id, "ollama_timeout")
        return
    except requests.ConnectionError as exc:
        if self.request.retries < 1:
            raise self.retry(exc=exc, countdown=5)
        _fail(job_id, "ollama_unavailable")
        return
    except SoftTimeLimitExceeded:
        _fail(job_id, "ollama_timeout")
        return

    body = response.json()
    duration_ns = body.get("total_duration")
    job.status = "completed"
    job.draft_text = body.get("response", "")
    job.model = model_name
    job.seed = 1
    job.prompt_eval_count = body.get("prompt_eval_count")
    job.eval_count = body.get("eval_count")
    job.total_duration_ms = None if duration_ns is None else round(duration_ns / 1_000_000)
    job.finished_at = timezone.now()
    job.save()
