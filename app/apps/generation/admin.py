"""Admin registration for generation models."""

from django.contrib import admin

from apps.generation.models import GenerationJob

admin.site.register(GenerationJob)
