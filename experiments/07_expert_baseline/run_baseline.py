#!/usr/bin/env python3
"""
Experiment 07 technical dry-run: AI vs template-only through DraftingSession.

SIMULATED expert correction: submit/approve are driven by this script, not a
human examiner sitting at the review page. Measured timestamps are real wall
clock from the running stack. Quality notes are NOT filled.

Business gate stays pending until a human examiner runs the same cases.
"""

from __future__ import annotations

import json
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "03_load_test"))
from run_load_test import ProxyClient, poll_until_done  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
BASELINE_CASES = [
    ("FP-BASE2-AI-01", "ai"),
    ("FP-BASE2-AI-02", "ai"),
    ("FP-BASE2-TO-01", "template_only"),
    ("FP-BASE2-TO-02", "template_only"),
]


def load_seed_password() -> str:
    """Read SEED_PASSWORD from .env without printing it."""
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("SEED_PASSWORD="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("SEED_PASSWORD missing from .env")


def compose_shell(code: str) -> str:
    """Run a manage.py shell snippet in web; return stdout."""
    return subprocess.check_output(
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
            code,
        ],
        cwd=ROOT,
        text=True,
    )


def setup_cases() -> dict[str, dict[str, str]]:
    """Create four baseline cases with findings from eval FP-D01..D04 on the host."""
    host_pairs = [
        ("FP-BASE2-AI-01", ROOT / "data/eval_cases/fingerprint/v1/dev/FP-D01.json"),
        ("FP-BASE2-AI-02", ROOT / "data/eval_cases/fingerprint/v1/dev/FP-D02.json"),
        ("FP-BASE2-TO-01", ROOT / "data/eval_cases/fingerprint/v1/dev/FP-D03.json"),
        ("FP-BASE2-TO-02", ROOT / "data/eval_cases/fingerprint/v1/dev/FP-D04.json"),
    ]
    payload = {
        number: json.loads(path.read_text(encoding="utf-8"))["findings"]
        for number, path in host_pairs
    }
    # Embed findings JSON so the web container does not need /data mounted.
    code = f"""
import json
from django.contrib.auth import get_user_model
from django.utils import timezone
from apps.accounts.models import Section
from apps.cases.models import Case
from apps.findings.models import InputRevision
from apps.report_templates.models import TemplateVersion
payload = json.loads({json.dumps(json.dumps(payload))})
User = get_user_model()
expert = User.objects.get(username='expert1')
section, _ = Section.objects.get_or_create(name='Fingerprints')
t = TemplateVersion.objects.filter(report_type='fingerprint', status='active').order_by('-version_no').first()
for case_number, findings in payload.items():
    case, created = Case.objects.get_or_create(
        case_number=case_number,
        defaults={{
            'section': section,
            'report_type': 'fingerprint',
            'assigned_expert': expert,
            'status': Case.Status.OPEN,
            'created_at': timezone.now(),
        }},
    )
    case.assigned_expert = expert
    case.section = section
    case.save(update_fields=['assigned_expert', 'section'])
    rev = InputRevision.objects.filter(case=case).order_by('-revision_no').first()
    if rev is None:
        rev = InputRevision.objects.create(
            case=case, revision_no=1, findings=findings,
            created_by=expert, created_at=timezone.now(),
        )
    print(f'CASE {{case_number}} {{case.id}} {{rev.id}} {{t.id}}')
"""
    text = compose_shell(code)
    mapping: dict[str, dict[str, str]] = {}
    for line in text.splitlines():
        if line.startswith("CASE "):
            _, number, case_id, rev_id, tmpl_id = line.split()
            mapping[number] = {
                "case_id": case_id,
                "input_revision_id": rev_id,
                "template_version_id": tmpl_id,
            }
    if len(mapping) != 4:
        raise SystemExit(f"setup failed, got {mapping!r}\n{text}")
    return mapping


class FormClient(ProxyClient):
    """Proxy client with HTML form POST helpers for findings/review."""

    def post_form(self, path: str, fields: dict[str, str]) -> int:
        """POST application/x-www-form-urlencoded with CSRF."""
        # Refresh CSRF from a GET of the same path when possible.
        url = f"{self.base}{path}"
        html = self.opener.open(url).read().decode()
        match = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html)
        if not match:
            raise RuntimeError(f"CSRF missing on GET {path}")
        body = dict(fields)
        body["csrfmiddlewaretoken"] = match.group(1)
        data = urllib.parse.urlencode(body).encode()
        req = urllib.request.Request(url, data=data, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        req.add_header("Referer", url)
        try:
            resp = self.opener.open(req, timeout=120)
            return resp.status
        except urllib.error.HTTPError as exc:
            # Django redirects are followed; treat 3xx as handled by opener.
            return exc.code

    def get_path(self, path: str) -> int:
        """GET a page (opens DraftingSession on review)."""
        resp = self.opener.open(f"{self.base}{path}", timeout=60)
        return resp.status

    def api_json(
        self, method: str, path: str, payload: dict[str, Any] | None = None
    ) -> tuple[int, dict[str, Any]]:
        """JSON API call with CSRF."""
        data = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(
            f"{self.base}{path}", data=data, method=method
        )
        if payload is not None:
            req.add_header("Content-Type", "application/json")
        req.add_header("X-CSRFToken", self._csrf())
        req.add_header("Referer", f"{self.base}/")
        if method == "POST" and path.endswith("generation-jobs"):
            req.add_header("Idempotency-Key", str(uuid.uuid4()))
        try:
            resp = self.opener.open(req, timeout=120)
            raw = resp.read().decode()
            return resp.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode()
            try:
                body = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                body = {"raw": raw}
            return exc.code, body


def latest_version_id(case_id: str) -> tuple[int, int, str, str]:
    """Return (version_id, version_no, state, source) for latest report on a case."""
    text = compose_shell(
        "from apps.review.models import ReportVersion;"
        f"r=ReportVersion.objects.filter(case_id='{case_id}').order_by('-version_no').first();"
        "print('VER', r.id if r else None, r.version_no if r else None, "
        "r.state if r else None, r.source if r else None)"
    )
    for line in text.splitlines():
        if line.startswith("VER "):
            parts = line.split()
            if parts[1] == "None":
                raise RuntimeError(f"no report version for {case_id}")
            return int(parts[1]), int(parts[2]), parts[3], parts[4]
    raise RuntimeError(f"no report version for {case_id}: {text}")


def run_one(
    case_number: str,
    method: str,
    ids: dict[str, str],
    password: str,
) -> dict[str, Any]:
    """Generate/draft → SIMULATED review open/submit → supervisor approve."""
    case_id = ids["case_id"]
    row: dict[str, Any] = {
        "case_number": case_number,
        "method": method,
        "label": "SIMULATED_agent_dry_run",
    }
    expert = FormClient()
    expert.login("expert1", password)

    t_gen0 = time.perf_counter()
    if method == "ai":
        code, body, post_s, _ = expert.post_job(
            {
                "case_id": case_id,
                "report_type": "fingerprint",
                "input_revision_id": ids["input_revision_id"],
                "template_version_id": int(ids["template_version_id"]),
            }
        )
        row["generate_http"] = code
        row["generate_post_s"] = round(post_s, 4)
        if code not in {200, 202} or not body.get("job_id"):
            row["error"] = body
            return row
        final, queue_wait = poll_until_done(expert, body["job_id"])
        row["job_id"] = body["job_id"]
        row["job_status"] = final.get("status")
        row["job_error_code"] = final.get("error_code")
        row["queue_wait_s"] = round(queue_wait, 4)
        row["generate_total_s"] = round(time.perf_counter() - t_gen0, 4)
        if final.get("status") != "completed":
            # Examiner fallback when AI draft fails validation (real product path).
            row["ai_failed_used_template_fallback"] = True
            status = expert.post_form(
                f"/cases/{case_id}/findings/",
                {"action": "template_only_draft"},
            )
            row["fallback_http"] = status
            row["method_effective"] = "template_only"
        else:
            row["method_effective"] = "ai"
    else:
        status = expert.post_form(
            f"/cases/{case_id}/findings/",
            {"action": "template_only_draft"},
        )
        row["generate_http"] = status
        row["generate_total_s"] = round(time.perf_counter() - t_gen0, 4)
        row["method_effective"] = "template_only"

    # SIMULATED expert review: open page (starts/continues DraftingSession), submit.
    t_rev0 = time.perf_counter()
    row["review_get_http"] = expert.get_path(f"/cases/{case_id}/review/")
    time.sleep(1.0)  # minimal pause only; not a human correction estimate
    row["submit_http"] = expert.post_form(
        f"/cases/{case_id}/review/",
        {"action": "submit"},
    )
    row["review_submit_wall_s"] = round(time.perf_counter() - t_rev0, 4)

    version_id, version_no, state, source = latest_version_id(case_id)
    row["version_id"] = version_id
    row["version_no"] = version_no
    row["version_state_before_approve"] = state
    row["version_source"] = source

    supervisor = FormClient()
    supervisor.login("supervisor1", password)
    t_ap0 = time.perf_counter()
    ap_code, ap_body = supervisor.api_json(
        "POST",
        f"/api/v1/report-versions/{version_id}/approve",
        {"version_number": version_no, "decision": "approved"},
    )
    row["approve_http"] = ap_code
    row["approve_body"] = ap_body
    row["approve_wall_s"] = round(time.perf_counter() - t_ap0, 4)
    return row


def main() -> int:
    """Set up cases, run four baseline paths, write run log JSON."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    password = load_seed_password()
    print("setup cases")
    mapping = setup_cases()
    runs: list[dict[str, Any]] = []
    for case_number, method in BASELINE_CASES:
        print(f"run {case_number} method={method}")
        # Space logins to avoid nginx 429.
        time.sleep(15)
        row = run_one(case_number, method, mapping[case_number], password)
        runs.append(row)
        print(json.dumps({k: v for k, v in row.items() if k != "approve_body"}))
        time.sleep(5)
    out = RESULTS / "run_log.json"
    out.write_text(json.dumps(runs, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 0 if all(r.get("approve_http") == 200 for r in runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
