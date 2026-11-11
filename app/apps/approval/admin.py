"""Admin registration for approval models."""

from django.contrib import admin

from apps.approval.models import Approval

admin.site.register(Approval)
