"""Admin registration for accounts models."""

from django.contrib import admin

from apps.accounts.models import Section, UserRole

admin.site.register(Section)
admin.site.register(UserRole)
