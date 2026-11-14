"""Validators V1–V9 from Section D. Each returns pass or a failure code."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from apps.findings.validation import (
    CONCLUSION_INCONCLUSIVE,
    CONCLUSION_SOURCE_EXCLUSION,
    CONCLUSION_SOURCE_ID,
    SUITABILITY_OF_NO_VALUE,
    SUITABILITY_OF_VALUE,
)
from apps.generation.conclusions import FULL_DRAFT_HEADINGS
from apps.generation.placeholders import find_placeholders

# Default controlled equipment/methods list (also overridable from the template).
DEFAULT_EQUIPMENT_METHODS = (
    "microscope",
    "digital microscope",
    "cyanoacrylate",
    "ca",
    "by40",
    "basic yellow 40",
    "ninhydrin",
    "dfo",
    "1,8-diazafluoren-9-one",
    "afis",
    "laser",
    "als",
    "alternate light source",
    "powder",
    "adhesive-side powder",
)

# Synonym groups: if any member appears in findings, all members are allowed in the draft.
DEFAULT_EQUIPMENT_SYNONYMS: tuple[tuple[str, ...], ...] = (
    ("als", "alternate light source"),
    ("ca", "cyanoacrylate"),
    ("by40", "basic yellow 40"),
    ("dfo", "1,8-diazafluoren-9-one"),
)

_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_ID_RE = re.compile(
    r"\b(?:[ELR]\d{1,4}|[ELR]-\d{1,4}|FP-[A-Z]{1,4}-\d{1,4}|FP-SMK-\d{1,4}|FP-TEST-\d{4}-\d+)\b",
    re.IGNORECASE,
)
_PERSON_NAME_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")

NARRATIVE_HEADINGS = (
    "Items Received",
    "Examination",
    "Results",
    "Limitations",
)

# Conclusion terms used by V5 narrative checks (longest phrases first where needed).
CONCLUSION_TERMS_IN_NARRATIVE = (
    "different sources",
    "same source",
    "source identification",
    "source exclusion",
    "identification",
    "identified",
    "exclusion",
    "excluded",
    "inconclusive",
)

# Results comparison-outcome markers per examiner category (consistency rule).
_RESULTS_CATEGORY_MARKERS: dict[str, tuple[str, ...]] = {
    CONCLUSION_SOURCE_ID: (
        "source identification",
        "same source",
        "identified to",
        "identified as",
        "identification to",
        "identification",
        "identified",
    ),
    CONCLUSION_SOURCE_EXCLUSION: (
        "source exclusion",
        "different sources",
        "exclusion",
        "excluded",
    ),
    CONCLUSION_INCONCLUSIVE: (
        "unable to identify or exclude",
        "inconclusive",
    ),
}

_REF_ID_IN_SENTENCE = re.compile(r"\bR-?\d+\b", re.IGNORECASE)


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of one validator or validate_all()."""

    ok: bool
    code: str | None = None
    message: str = ""
    validator: str | None = None


def _draft_text(sections: list[dict[str, Any]]) -> str:
    """Concatenate all section text for whole-report checks."""
    return "\n".join(str(section.get("text", "")) for section in sections)


def _section_by_heading(
    sections: list[dict[str, Any]],
    heading: str,
) -> dict[str, Any] | None:
    """Return the first section with the given heading."""
    for section in sections:
        if section.get("heading") == heading:
            return section
    return None


def _known_ids(findings: dict[str, Any]) -> set[str]:
    """Evidence and latent IDs present in the findings."""
    ids: set[str] = set()
    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        if item.get("item_id"):
            ids.add(str(item["item_id"]))
        for latent in item.get("latents") or []:
            if isinstance(latent, dict) and latent.get("latent_id"):
                ids.add(str(latent["latent_id"]))
            if isinstance(latent, dict) and latent.get("reference_id"):
                ids.add(str(latent["reference_id"]))
    return ids


def _findings_blob(findings: dict[str, Any]) -> str:
    """Lowercased JSON dump of findings for substring checks."""
    return json.dumps(findings, ensure_ascii=False).lower()


def v1_schema(draft: dict[str, Any] | list[dict[str, Any]]) -> ValidationResult:
    """V1: valid structure; each of the five headings appears exactly once."""
    if isinstance(draft, list):
        sections = draft
    elif isinstance(draft, dict) and isinstance(draft.get("sections"), list):
        sections = draft["sections"]
    else:
        return ValidationResult(
            False,
            "invalid_output",
            "Draft is not valid JSON with sections",
            "V1",
        )
    if not all(isinstance(section, dict) for section in sections):
        return ValidationResult(False, "invalid_output", "Each section must be an object", "V1")
    headings = [section.get("heading") for section in sections]
    for heading in FULL_DRAFT_HEADINGS:
        if headings.count(heading) != 1:
            return ValidationResult(
                False,
                "invalid_output",
                f"Heading {heading!r} must appear exactly once",
                "V1",
            )
    for section in sections:
        if "text" not in section or "source_references" not in section:
            return ValidationResult(
                False,
                "invalid_output",
                "Each section needs text and source_references",
                "V1",
            )
        if not isinstance(section.get("source_references"), list):
            return ValidationResult(
                False,
                "invalid_output",
                "source_references must be a list",
                "V1",
            )
    return ValidationResult(True, validator="V1")


def v2_placeholders(
    sections: list[dict[str, Any]],
    *,
    required_placeholders: set[str] | None = None,
) -> ValidationResult:
    """V2: every required placeholder is present; no unknown placeholder appears."""
    required = required_placeholders or set()
    text = _draft_text(sections)
    found = find_placeholders(text)
    missing = required - found
    if missing:
        return ValidationResult(
            False,
            "critical_content_missing",
            f"Missing placeholders: {sorted(missing)}",
            "V2",
        )
    unknown = found - required
    # Placeholders that appear in template phrases ([L-ID], …) may remain if required
    # is empty and the draft still uses token forms — allow only mapping placeholders
    # and known template tokens.
    allowed_template_tokens = {
        "[L-ID]",
        "[I-ID]",
        "[DATE_1]",
        "[CASE_NO]",
        "[PERSON_1]",
        "[finger position]",
        "[reference ID]",
    }
    bad = {token for token in unknown if token not in allowed_template_tokens}
    # Also allow [PERSON_n] / [DATE_n] when they were required or none required extras
    for token in list(bad):
        if re.fullmatch(r"\[PERSON_\d+\]", token) or re.fullmatch(r"\[DATE_\d+\]", token):
            if token not in required and required:
                continue
            bad.discard(token)
    if bad and required:
        return ValidationResult(
            False,
            "critical_content_missing",
            f"Unknown placeholders: {sorted(bad)}",
            "V2",
        )
    if bad and not required:
        # Unknown custom placeholders with no required set still fail.
        custom = {
            token
            for token in bad
            if token not in allowed_template_tokens
            and not re.fullmatch(r"\[PERSON_\d+\]", token)
            and not re.fullmatch(r"\[DATE_\d+\]", token)
            and token != "[CASE_NO]"
        }
        if custom:
            return ValidationResult(
                False,
                "critical_content_missing",
                f"Unknown placeholders: {sorted(custom)}",
                "V2",
            )
    return ValidationResult(True, validator="V2")


def v3_references(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
) -> ValidationResult:
    """V3: every source_reference exists in the findings."""
    known = _known_ids(findings)
    for section in sections:
        for ref in section.get("source_references") or []:
            if str(ref) not in known:
                return ValidationResult(
                    False,
                    "invalid_output",
                    f"Unknown source_reference: {ref}",
                    "V3",
                )
    return ValidationResult(True, validator="V3")


def _count_latent_print_mentions(text: str, latent_id: str) -> int:
    """Count 'latent print {id}' mentions case-insensitively."""
    pattern = re.compile(
        rf"\blatent\s+print\s+{re.escape(latent_id)}\b",
        re.IGNORECASE,
    )
    return len(pattern.findall(text or ""))


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences on . ! ? boundaries."""
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return [part.strip() for part in parts if part.strip()]


def _normalize_limitation(text: str) -> str:
    """Lowercase and collapse whitespace for near-match checks."""
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _limitation_near_match(sentence: str, case_specific: str) -> bool:
    """True when sentence is the examiner limitation (exact or near)."""
    a = _normalize_limitation(sentence)
    b = _normalize_limitation(case_specific)
    if not a or not b:
        return False
    if a == b or a in b or b in a:
        return True
    tokens_a = set(a.split())
    tokens_b = set(b.split())
    if not tokens_a:
        return False
    return (len(tokens_a & tokens_b) / len(tokens_a)) >= 0.8


def _markers_present(text_lower: str, markers: tuple[str, ...]) -> list[str]:
    """Return markers found in text (longest first to avoid partial double-counts)."""
    found: list[str] = []
    remaining = text_lower
    for marker in sorted(markers, key=len, reverse=True):
        if marker in remaining:
            found.append(marker)
            remaining = remaining.replace(marker, " ")
    return found


def _results_text_for_latent(results_text: str, latent_id: str) -> str:
    """Concatenate Results sentences that mention this latent ID."""
    lid = latent_id.lower()
    matched = [
        sentence
        for sentence in _split_sentences(results_text)
        if lid in sentence.lower()
    ]
    return " ".join(matched).lower()


def v4_one_conclusion(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
) -> ValidationResult:
    """V4: every latent of value has exactly one conclusion; of no value has none."""
    conclusions = _section_by_heading(sections, "Conclusions")
    text = (conclusions or {}).get("text", "") or ""
    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        for latent in item.get("latents") or []:
            if not isinstance(latent, dict):
                continue
            latent_id = str(latent.get("latent_id", ""))
            count = _count_latent_print_mentions(text, latent_id)
            if latent.get("suitability") == SUITABILITY_OF_VALUE:
                if count != 1:
                    return ValidationResult(
                        False,
                        "critical_content_missing",
                        f"Latent {latent_id} of value must have exactly one conclusion",
                        "V4",
                    )
            elif latent.get("suitability") == SUITABILITY_OF_NO_VALUE:
                if count != 0:
                    return ValidationResult(
                        False,
                        "critical_content_missing",
                        f"Latent {latent_id} of no value must have no conclusion",
                        "V4",
                    )
    return ValidationResult(True, validator="V4")


def _v5_results_consistency(
    results_text: str,
    findings: dict[str, Any],
) -> ValidationResult:
    """
    Results may describe comparison outcomes, but each must match the examiner category.
    """
    all_markers = tuple(
        marker
        for markers in _RESULTS_CATEGORY_MARKERS.values()
        for marker in markers
    )
    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        for latent in item.get("latents") or []:
            if not isinstance(latent, dict):
                continue
            latent_id = str(latent.get("latent_id", ""))
            blob = _results_text_for_latent(results_text, latent_id)
            if not blob:
                continue
            present = _markers_present(blob, all_markers)
            if not present:
                continue
            if latent.get("suitability") == SUITABILITY_OF_NO_VALUE:
                return ValidationResult(
                    False,
                    "critical_content_missing",
                    f"Results states a comparison outcome for of-no-value latent {latent_id}",
                    "V5",
                )
            category = str(latent.get("conclusion_category") or "")
            allowed = _RESULTS_CATEGORY_MARKERS.get(category, ())
            for marker in present:
                if marker not in allowed:
                    return ValidationResult(
                        False,
                        "critical_content_missing",
                        (
                            f"Results outcome for {latent_id} does not match "
                            f"examiner category {category!r} (found {marker!r})"
                        ),
                        "V5",
                    )
    return ValidationResult(True, validator="V5")


def _v5_items_examination(text: str, heading: str) -> ValidationResult:
    """
    Items Received / Examination: conclusion term fails only with R-xx or 'source'.
    """
    for sentence in _split_sentences(text):
        lower = sentence.lower()
        has_term = any(term in lower for term in CONCLUSION_TERMS_IN_NARRATIVE)
        if not has_term:
            continue
        if _REF_ID_IN_SENTENCE.search(sentence) or re.search(r"\bsource\b", lower):
            term = next(t for t in CONCLUSION_TERMS_IN_NARRATIVE if t in lower)
            return ValidationResult(
                False,
                "critical_content_missing",
                f"Conclusion term {term!r} with reference/source in {heading}",
                "V5",
            )
    return ValidationResult(True, validator="V5")


def _v5_limitations(
    text: str,
    findings: dict[str, Any],
) -> ValidationResult:
    """
    Limitations: conclusion terms only inside the examiner case-specific limitation.
    """
    case_specific = str(findings.get("case_specific_limitations") or "").strip()
    for sentence in _split_sentences(text):
        lower = sentence.lower()
        has_term = any(term in lower for term in CONCLUSION_TERMS_IN_NARRATIVE)
        if not has_term:
            continue
        if case_specific and _limitation_near_match(sentence, case_specific):
            continue
        term = next(t for t in CONCLUSION_TERMS_IN_NARRATIVE if t in lower)
        return ValidationResult(
            False,
            "critical_content_missing",
            f"Conclusion term {term!r} outside case-specific limitation in Limitations",
            "V5",
        )
    return ValidationResult(True, validator="V5")


def v5_phrase_match(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
) -> ValidationResult:
    """
    V5 consistency rule plus exact Conclusions phrase match.

    Results may describe the comparison outcome when it matches the examiner
    category. Items Received / Examination ban conclusion terms only when the
    same sentence also has a reference ID or the word source. Limitations allow
    conclusion terms only inside the examiner's case-specific limitation text.
    """
    items = _section_by_heading(sections, "Items Received")
    exam = _section_by_heading(sections, "Examination")
    results = _section_by_heading(sections, "Results")
    limitations = _section_by_heading(sections, "Limitations")

    for heading, section in (
        ("Items Received", items),
        ("Examination", exam),
    ):
        if section is None:
            continue
        check = _v5_items_examination(str(section.get("text") or ""), heading)
        if not check.ok:
            return check

    if results is not None:
        check = _v5_results_consistency(str(results.get("text") or ""), findings)
        if not check.ok:
            return check

    if limitations is not None:
        check = _v5_limitations(str(limitations.get("text") or ""), findings)
        if not check.ok:
            return check

    conclusions = _section_by_heading(sections, "Conclusions")
    text = (conclusions or {}).get("text", "") or ""
    categories = conclusion_phrases.get("categories") or {}
    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        item_id = str(item.get("item_id", ""))
        for latent in item.get("latents") or []:
            if not isinstance(latent, dict):
                continue
            if latent.get("suitability") != SUITABILITY_OF_VALUE:
                continue
            category = latent.get("conclusion_category")
            template = categories.get(category)
            if not isinstance(template, str):
                return ValidationResult(
                    False,
                    "critical_content_missing",
                    f"Unknown conclusion category for {latent.get('latent_id')}",
                    "V5",
                )
            expected = (
                template.replace("[L-ID]", str(latent.get("latent_id", "")))
                .replace("[I-ID]", item_id)
                .replace(
                    "[finger position]",
                    str(latent.get("finger_position") or "[finger position]"),
                )
                .replace(
                    "[reference ID]",
                    str(latent.get("reference_id") or "[reference ID]"),
                )
            )
            if expected not in text:
                return ValidationResult(
                    False,
                    "critical_content_missing",
                    f"Conclusion phrase mismatch for {latent.get('latent_id')}",
                    "V5",
                )
    return ValidationResult(True, validator="V5")


def v6_inconclusive_reason(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
) -> ValidationResult:
    """V6: every inconclusive has a stated reason."""
    conclusions = _section_by_heading(sections, "Conclusions")
    text = (conclusions or {}).get("text", "") or ""
    for item in findings.get("evidence_items") or []:
        if not isinstance(item, dict):
            continue
        for latent in item.get("latents") or []:
            if not isinstance(latent, dict):
                continue
            if latent.get("conclusion_category") != CONCLUSION_INCONCLUSIVE:
                continue
            reason = str(latent.get("inconclusive_reason") or "").strip()
            if not reason:
                return ValidationResult(
                    False,
                    "critical_content_missing",
                    f"Inconclusive {latent.get('latent_id')} missing reason in findings",
                    "V6",
                )
            if reason not in text:
                return ValidationResult(
                    False,
                    "critical_content_missing",
                    f"Inconclusive reason missing in Conclusions for {latent.get('latent_id')}",
                    "V6",
                )
    return ValidationResult(True, validator="V6")


def v7_prohibited_phrases(
    sections: list[dict[str, Any]],
    conclusion_phrases: dict[str, Any],
) -> ValidationResult:
    """V7: no prohibited phrase appears anywhere in the report."""
    text = _draft_text(sections).lower()
    for phrase in conclusion_phrases.get("prohibited_phrases") or []:
        token = str(phrase).lower().strip()
        if token and token in text:
            return ValidationResult(
                False,
                "invented_fact",
                f"Prohibited phrase present: {phrase}",
                "V7",
            )
    return ValidationResult(True, validator="V7")


def v8_limitations(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any] | None = None,
) -> ValidationResult:
    """V8: every stated limitation appears in the Limitations section."""
    limitations = _section_by_heading(sections, "Limitations")
    text = (limitations or {}).get("text", "") or ""
    case_specific = str(findings.get("case_specific_limitations") or "").strip()
    if case_specific and case_specific not in text:
        return ValidationResult(
            False,
            "critical_content_missing",
            "Case-specific limitation missing from Limitations",
            "V8",
        )
    phrases = conclusion_phrases or {}
    for standard in phrases.get("standard_limitations") or []:
        # Soft check: at least one standard limitation phrase fragment should appear
        # when the template lists them. Require exact presence when non-empty.
        if standard and standard not in text:
            # Allow if the draft includes a shortened form of the first sentence.
            if standard.split(".")[0] not in text:
                return ValidationResult(
                    False,
                    "critical_content_missing",
                    f"Standard limitation missing: {standard}",
                    "V8",
                )
    return ValidationResult(True, validator="V8")


def _term_in_text(term: str, text: str) -> bool:
    """Return True if term appears in text with non-letter/digit boundaries."""
    if not term:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])"
    return re.search(pattern, text.lower()) is not None


def _synonym_groups(
    raw_groups: list[Any] | tuple[Any, ...] | None,
) -> list[tuple[str, ...]]:
    """Normalise synonym groups to lowercased non-empty tuples."""
    groups: list[tuple[str, ...]] = []
    source = raw_groups if raw_groups is not None else DEFAULT_EQUIPMENT_SYNONYMS
    for group in source:
        if not isinstance(group, (list, tuple)):
            continue
        members = tuple(str(term).strip().lower() for term in group if str(term).strip())
        if len(members) >= 2:
            groups.append(members)
    return groups


def _allowed_equipment_terms(
    findings_text: str,
    controlled: list[str],
    synonym_groups: list[tuple[str, ...]],
) -> set[str]:
    """
    Terms from the controlled list that findings justify.

    A controlled term is allowed if it appears in findings, or if any synonym
    in its group appears in findings.
    """
    allowed: set[str] = set()
    for term in controlled:
        if _term_in_text(term, findings_text):
            allowed.add(term)
    for group in synonym_groups:
        if any(_term_in_text(member, findings_text) for member in group):
            allowed.update(group)
            for term in controlled:
                if term in group:
                    allowed.add(term)
    return allowed


def v9_invented_facts(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
    *,
    equipment_methods: list[str] | tuple[str, ...] | None = None,
    equipment_synonyms: list[Any] | tuple[Any, ...] | None = None,
) -> ValidationResult:
    """
    V9: numbers, IDs, names, or equipment/method terms in the draft but not in findings.

    A person name that is not a placeholder and not present in the findings is
    invented_fact. The Experiment 01 "microscope" case is caught when microscope
    is on the list and absent from the findings.

    Synonym groups allow a draft to expand an abbreviation present in findings
    (for example ALS → alternate light source) without failing.
    """
    findings_text = _findings_blob(findings)
    draft = _draft_text(sections)
    draft_lower = draft.lower()
    controlled = [term.lower() for term in (equipment_methods or DEFAULT_EQUIPMENT_METHODS) if term]
    groups = _synonym_groups(equipment_synonyms)
    allowed = _allowed_equipment_terms(findings_text, controlled, groups)
    for term in controlled:
        if _term_in_text(term, draft_lower) and term not in allowed:
            return ValidationResult(
                False,
                "invented_fact",
                f"Invented equipment/method term: {term}",
                "V9",
            )

    findings_ids = {item.upper() for item in _known_ids(findings)}
    for match in _ID_RE.finditer(draft):
        token = match.group(0)
        if token.upper() not in findings_ids:
            if token.lower() not in findings_text and token.upper() not in findings_ids:
                return ValidationResult(
                    False,
                    "invented_fact",
                    f"Invented ID: {token}",
                    "V9",
                )

    findings_numbers = set(_NUMBER_RE.findall(findings_text))
    for number in _NUMBER_RE.findall(draft_lower):
        if number not in findings_numbers:
            return ValidationResult(
                False,
                "invented_fact",
                f"Invented number: {number}",
                "V9",
            )

    for match in _PERSON_NAME_RE.finditer(draft):
        name = match.group(0)
        if name.startswith("[") and name.endswith("]"):
            continue
        if name.lower() not in findings_text:
            return ValidationResult(
                False,
                "invented_fact",
                f"Invented person name: {name}",
                "V9",
            )
    return ValidationResult(True, validator="V9")


def validate_all(
    sections: list[dict[str, Any]],
    findings: dict[str, Any],
    conclusion_phrases: dict[str, Any],
    *,
    required_placeholders: set[str] | None = None,
) -> ValidationResult:
    """Run V1–V9 in order and return the first failure."""
    equipment = conclusion_phrases.get("equipment_and_methods")
    synonyms = conclusion_phrases.get("equipment_and_methods_synonyms")
    checks = [
        lambda: v1_schema(sections),
        lambda: v2_placeholders(sections, required_placeholders=required_placeholders),
        lambda: v3_references(sections, findings),
        lambda: v4_one_conclusion(sections, findings),
        lambda: v5_phrase_match(sections, findings, conclusion_phrases),
        lambda: v6_inconclusive_reason(sections, findings),
        lambda: v7_prohibited_phrases(sections, conclusion_phrases),
        lambda: v8_limitations(sections, findings, conclusion_phrases),
        lambda: v9_invented_facts(
            sections,
            findings,
            equipment_methods=equipment if equipment else None,
            equipment_synonyms=synonyms if synonyms else None,
        ),
    ]
    for check in checks:
        result = check()
        if not result.ok:
            return result
    return ValidationResult(True, message="all validators passed")
