"""Admin registration for audit models. AuditEvent is read-only."""

from django.contrib import admin

from apps.audit.models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    """Read-only admin for append-only audit rows."""

    def has_add_permission(self, request) -> bool:
        """Disallow creates in admin."""
        return False

    def has_change_permission(self, request, obj=None) -> bool:
        """Disallow edits in admin."""
        return False

    def has_delete_permission(self, request, obj=None) -> bool:
        """Disallow deletes in admin."""
        return False
