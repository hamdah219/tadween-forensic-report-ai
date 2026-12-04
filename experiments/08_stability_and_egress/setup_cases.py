#!/usr/bin/env python3
"""
Experiment 08 setup: four fictional cases with development findings FP-D01..FP-D04.

Runs on the host and creates the cases inside the web container through
manage.py shell. Findings go through save_findings_revision with the active
fingerprint v2 template, so the normal findings validation applies.
Writes results/cases.json. Does not change application code.
"""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = Path(__file__).resolve().parent / "results"
DEV_DIR = ROOT / "data/eval_cases/fingerprint/v1/dev"
EXPERT = "expert1"
TEMPLATE_VERSION_NO = 2
CASES = {f"FP-STAB-D0{i}": DEV_DIR / f"FP-D0{i}.json" for i in range(1, 5)}

LOG = logging.getLogger("exp08_setup")


def build_shell_code(payload: dict[str, dict]) -> str:
    """Return the manage.py shell snippet that creates cases and revisions."""
    return f"""
import json
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.accounts.models import Section
from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.findings.services import save_findings_revision
from apps.report_templates.models import TemplateVersion
payload = json.loads({json.dumps(json.dumps(payload))})
expert = get_user_model().objects.get(username={EXPERT!r})
section, _ = Section.objects.get_or_create(name='Fingerprints')
t = TemplateVersion.objects.get(report_type='fingerprint', version_no={TEMPLATE_VERSION_NO})
for number, findings in payload.items():
    case, _ = Case.objects.get_or_create(
        case_number=number,
        defaults={{'section': section, 'report_type': 'fingerprint',
                   'assigned_expert': expert, 'status': Case.Status.OPEN,
                   'created_at': timezone.now()}},
    )
    case.assigned_expert = expert
    case.section = section
    case.status = Case.Status.OPEN
    case.save()
    rev = InputRevision.objects.filter(case=case).order_by('-revision_no').first()
    if rev is None:
        rev, errors = save_findings_revision(
            case=case, user=expert, raw_findings=findings, template=t
        )
        if rev is None:
            print('ERROR', number, json.dumps(errors))
            continue
    print('CASE', number, case.id, rev.id, t.id, t.prompt_version)
"""


def main() -> int:
    """Create the four cases and write results/cases.json."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    payload = {
        number: json.loads(path.read_text(encoding="utf-8"))["findings"]
        for number, path in CASES.items()
    }
    text = subprocess.check_output(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "web",
            "python",
            "manage.py",
            "shell",
            "-c",
            build_shell_code(payload),
        ],
        cwd=ROOT,
        text=True,
    )
    cases = []
    for line in text.splitlines():
        if line.startswith("ERROR"):
            raise SystemExit(f"findings rejected: {line}")
        if line.startswith("CASE "):
            _, number, case_id, rev_id, tmpl_id, prompt = line.split()
            cases.append(
                {
                    "case_number": number,
                    "source": f"{CASES[number].stem} (dataset dev)",
                    "case_id": case_id,
                    "input_revision_id": rev_id,
                    "template_version_id": int(tmpl_id),
                    "prompt_version": prompt,
                }
            )
    if len(cases) != len(CASES):
        raise SystemExit(f"expected {len(CASES)} cases, got {len(cases)}:\n{text}")
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / "cases.json"
    out.write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
    LOG.info("wrote %s (%d cases)", out, len(cases))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
