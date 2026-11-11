"""Accounts models: section and user roles."""

from django.conf import settings
from django.db import models


class Section(models.Model):
    """A forensic section that owns cases and roles."""

    name = models.TextField(unique=True)

    class Meta:
        db_table = "section"

    def __str__(self) -> str:
        """Return the section name."""
        return self.name


class UserRole(models.Model):
    """One role for one user in one section."""

    class Role(models.TextChoices):
        EXPERT = "expert", "expert"
        SUPERVISOR = "supervisor", "supervisor"
        ADMIN = "admin", "admin"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="user_roles",
    )
    section = models.ForeignKey(
        Section,
        on_delete=models.PROTECT,
        related_name="user_roles",
    )
    role = models.TextField(choices=Role.choices)

    class Meta:
        db_table = "user_role"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "section"],
                name="user_role_user_section_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=["expert", "supervisor", "admin"]),
                name="user_role_role_check",
            ),
        ]

    def __str__(self) -> str:
        """Return a short role label."""
        return f"{self.user_id}:{self.section_id}:{self.role}"
