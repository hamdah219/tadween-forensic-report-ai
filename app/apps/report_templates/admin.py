"""Admin registration for template models."""

from django.contrib import admin

from apps.report_templates.models import TemplateVersion

admin.site.register(TemplateVersion)
