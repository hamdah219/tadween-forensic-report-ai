"""Admin registration for review models."""

from django.contrib import admin

from apps.review.models import DraftingSession, ReportVersion

admin.site.register(ReportVersion)
admin.site.register(DraftingSession)
