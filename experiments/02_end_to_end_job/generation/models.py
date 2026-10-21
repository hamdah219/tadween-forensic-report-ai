import uuid

from django.db import models


class GenerationJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = models.CharField(max_length=32, default="queued")
    error_code = models.CharField(max_length=64, blank=True, default="")
    idempotency_key = models.CharField(max_length=64, unique=True)
    findings_text = models.TextField()
    draft_text = models.TextField(blank=True, default="")
    model = models.CharField(max_length=128, blank=True, default="")
    seed = models.IntegerField(null=True, blank=True)
    prompt_eval_count = models.IntegerField(null=True, blank=True)
    eval_count = models.IntegerField(null=True, blank=True)
    total_duration_ms = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "generation_job"
