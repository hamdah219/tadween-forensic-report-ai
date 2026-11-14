#!/usr/bin/env python3
"""
Create fictional load-test experts and cases (experiment setup only).

Run inside the web container. Uses SEED_PASSWORD. Does not change application code.
"""

from __future__ import annotations

import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tadween.settings.dev")
django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.utils import timezone  # noqa: E402

from apps.accounts.models import Section, UserRole  # noqa: E402
from apps.cases.models import Case  # noqa: E402
from apps.findings.services import save_findings_revision  # noqa: E402
from apps.report_templates.models import TemplateVersion  # noqa: E402

User = get_user_model()

FINDINGS = {
    "evidence_items": [
        {
            "item_id": "E01",
            "description": "Glass tumbler from kitchen Loc A (load test)",
            "condition": "Sealed bag, intact",
            "latents": [
                {
                    "latent_id": "L1",
                    "location": "outer rim",
                    "suitability": "of_no_value",
                    "conclusion_category": None,
                    "inconclusive_reason": None,
                }
            ],
        }
    ],
    "case_specific_limitations": "Load-test fictional case only.",
    "examiner_notes": "Load test. E01 glass. powder. L1 rim NV. Blind verify agreed.",
    "examiner_name": "Ali Hassan",
    "verifier_name": "Sara Ahmed",
    "examination_date": "2026-11-14",
}


def main() -> int:
    """Create n load-test users and cases."""
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    password = os.environ.get("SEED_PASSWORD", "").strip()
    if not password:
        raise SystemExit("SEED_PASSWORD is not set")

    section, _ = Section.objects.get_or_create(name="Fingerprints")
    template = (
        TemplateVersion.objects.filter(report_type="fingerprint", status="active")
        .order_by("-version_no")
        .first()
    )
    if template is None:
        raise SystemExit("No active fingerprint template")

    rows = []
    for i in range(1, n + 1):
        username = f"expert_lt_{i:02d}"
        user, _ = User.objects.get_or_create(username=username)
        user.set_password(password)
        user.save()
        UserRole.objects.update_or_create(
            user=user,
            section=section,
            defaults={"role": UserRole.Role.EXPERT},
        )
        case_number = f"FP-LOAD-2026-{i:03d}"
        case, _ = Case.objects.get_or_create(
            case_number=case_number,
            defaults={
                "section": section,
                "report_type": "fingerprint",
                "assigned_expert": user,
                "status": Case.Status.OPEN,
                "created_at": timezone.now(),
            },
        )
        case.assigned_expert = user
        case.status = Case.Status.OPEN
        case.save()
        findings = dict(FINDINGS)
        findings["examiner_notes"] = (
            f"Load test user {username}. E01 glass. powder. L1 rim NV. Blind verify agreed."
        )
        revision, errors = save_findings_revision(
            case=case,
            user=user,
            raw_findings=findings,
            template=template,
        )
        if errors or revision is None:
            raise SystemExit(f"findings failed for {username}: {errors}")
        rows.append(
            {
                "username": username,
                "case_id": str(case.id),
                "case_number": case_number,
                "input_revision_id": str(revision.id),
                "template_version_id": template.id,
            }
        )
        print(
            f"{username} {case_number} case={case.id} rev={revision.id} tmpl={template.id}"
        )

    out = "/tmp/load_test_users.json"
    import json

    with open(out, "w", encoding="utf-8") as handle:
        json.dump(rows, handle, indent=2)
    print(f"Wrote {out} ({len(rows)} users)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
