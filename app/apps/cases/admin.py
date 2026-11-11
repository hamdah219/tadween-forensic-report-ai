"""Admin registration for case models."""

from django.contrib import admin

from apps.cases.models import Case

admin.site.register(Case)
