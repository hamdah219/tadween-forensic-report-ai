"""Admin registration for findings models."""

from django.contrib import admin

from apps.findings.models import InputRevision

admin.site.register(InputRevision)
