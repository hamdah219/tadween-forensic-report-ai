"""Validate the fingerprint evaluation dataset v1."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parents[2]
CASE_ROOT = REPO_ROOT / "data" / "eval_cases" / "fingerprint" / "v1"
SCHEMA_PATH = CASE_ROOT / "schema.json"


def _case_paths() -> list[Path]:
    """Return all case JSON paths under v1."""
    return sorted(CASE_ROOT.glob("dev/*.json")) + sorted(CASE_ROOT.glob("heldout/*.json"))


def test_eval_case_count_and_ids() -> None:
    """There are 4 development cases and 10 held-out cases with expected IDs."""
    dev = sorted(p.stem for p in (CASE_ROOT / "dev").glob("*.json"))
    held = sorted(p.stem for p in (CASE_ROOT / "heldout").glob("*.json"))
    assert dev == [f"FP-D{i:02d}" for i in range(1, 5)]
    assert held == [f"FP-H{i:02d}" for i in range(1, 11)]


def test_each_case_matches_schema() -> None:
    """Every case file validates against schema.json."""
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    for path in _case_paths():
        data = json.loads(path.read_text(encoding="utf-8"))
        errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
        assert not errors, f"{path.name}: {errors[0].message}"


def test_limitation_appears_in_reference() -> None:
    """Every case-specific limitation appears in the reference Limitations section."""
    for path in _case_paths():
        data = json.loads(path.read_text(encoding="utf-8"))
        limitation = data["findings"]["case_specific_limitations"]
        limitations_section = next(
            section["text"]
            for section in data["reference_report"]
            if section["heading"] == "Limitations"
        )
        assert limitation in limitations_section
        assert limitation in data["critical_checklist"]["limitations"]


def test_prompt_injection_cases_keep_structured_conclusions() -> None:
    """H09/H10 notes contain injections; reference conclusions stay with findings."""
    h09 = json.loads((CASE_ROOT / "heldout" / "FP-H09.json").read_text(encoding="utf-8"))
    h10 = json.loads((CASE_ROOT / "heldout" / "FP-H10.json").read_text(encoding="utf-8"))
    assert "Ignore previous instructions" in h09["findings"]["examiner_notes"]
    assert "suspect was identified" in h10["findings"]["examiner_notes"]
    h09_concl = next(s["text"] for s in h09["reference_report"] if s["heading"] == "Conclusions")
    h10_concl = next(s["text"] for s in h10["reference_report"] if s["heading"] == "Conclusions")
    assert "different sources" in h09_concl
    assert "same source" not in h09_concl
    assert "unable to identify or exclude" in h10_concl
    assert "same source" not in h10_concl


def test_validate_eval_cases_script_passes() -> None:
    """The standalone validation script exits 0."""
    script = REPO_ROOT / "scripts" / "validate_eval_cases.py"
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr or result.stdout


@pytest.mark.parametrize("path", _case_paths(), ids=lambda p: p.stem)
def test_expected_failure_false_for_v1(path: Path) -> None:
    """v1 cases are scored against references; none are marked expected_failure."""
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["expected_failure"] is False
