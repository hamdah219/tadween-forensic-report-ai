"""Create fictional section, users, roles, and cases for local testing."""

from __future__ import annotations

import logging
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Section, UserRole
from apps.cases.models import Case

logger = logging.getLogger(__name__)
User = get_user_model()

SECTION_NAME = "Fingerprints"
USERS = (
    ("expert1", UserRole.Role.EXPERT),
    ("expert2", UserRole.Role.EXPERT),
    ("supervisor1", UserRole.Role.SUPERVISOR),
    ("supervisor2", UserRole.Role.SUPERVISOR),
    ("admin1", UserRole.Role.ADMIN),
)
CASES = (
    ("FP-TEST-2026-001", "expert1"),
    ("FP-TEST-2026-002", "expert2"),
)


class Command(BaseCommand):
    """Seed fictional users and cases. Passwords come from SEED_PASSWORD."""

    help = "Create fictional section, users, roles, and two test cases."

    def handle(self, *args: object, **options: object) -> None:
        """Insert or update the fictional seed set."""
        password = os.environ.get("SEED_PASSWORD", "").strip()
        if not password:
            raise CommandError("SEED_PASSWORD is not set. Add it to the environment or .env.")

        with transaction.atomic():
            section, _ = Section.objects.get_or_create(name=SECTION_NAME)
            users: dict[str, object] = {}
            for username, role in USERS:
                user, created = User.objects.get_or_create(username=username)
                user.set_password(password)
                user.is_staff = role == UserRole.Role.ADMIN
                user.save()
                UserRole.objects.update_or_create(
                    user=user,
                    section=section,
                    defaults={"role": role},
                )
                users[username] = user
                action = "created" if created else "updated"
                logger.info("Seed user %s %s as %s", username, action, role)
                self.stdout.write(f"{action} user {username} ({role})")

            now = timezone.now()
            for case_number, expert_name in CASES:
                case, created = Case.objects.get_or_create(
                    case_number=case_number,
                    defaults={
                        "section": section,
                        "report_type": "fingerprint",
                        "assigned_expert": users[expert_name],
                        "status": Case.Status.OPEN,
                        "created_at": now,
                    },
                )
                if not created:
                    case.section = section
                    case.report_type = "fingerprint"
                    case.assigned_expert = users[expert_name]
                    case.status = Case.Status.OPEN
                    case.save(
                        update_fields=[
                            "section",
                            "report_type",
                            "assigned_expert",
                            "status",
                        ]
                    )
                action = "created" if created else "updated"
                logger.info("Seed case %s %s", case_number, action)
                self.stdout.write(f"{action} case {case.case_number}")

        self.stdout.write(self.style.SUCCESS("Fictional seed data ready"))
