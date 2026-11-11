"""Admin registration for export models."""

from django.contrib import admin

from apps.export.models import PdfExport

admin.site.register(PdfExport)
