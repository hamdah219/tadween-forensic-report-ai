"""Validate report template JSON files against templates/schema.json."""

from __future__ import annotations

from typing import Any


class TemplateValidationError(ValueError):
    """Raised when a template file fails schema checks."""


def _require_type(value: Any, expected: type | tuple[type, ...], path: str) -> None:
    """Raise when value is not the expected type."""
    if not isinstance(value, expected):
        raise TemplateValidationError(f"{path} must be {expected}")


def validate_template(data: Any, schema: dict[str, Any]) -> None:
    """Validate template data using the project JSON Schema (required fields)."""
    if not isinstance(data, dict):
        raise TemplateValidationError("template root must be an object")
    if not isinstance(schema, dict):
        raise TemplateValidationError("schema root must be an object")

    required = schema.get("required", [])
    for key in required:
        if key not in data:
            raise TemplateValidationError(f"missing required field: {key}")

    _require_type(data["report_type"], str, "report_type")
    if not data["report_type"].strip():
        raise TemplateValidationError("report_type must not be empty")

    _require_type(data["version_no"], int, "version_no")
    if data["version_no"] < 1:
        raise TemplateValidationError("version_no must be >= 1")

    _require_type(data["prompt_version"], str, "prompt_version")
    _require_type(data["section_list"], list, "section_list")
    if not data["section_list"]:
        raise TemplateValidationError("section_list must not be empty")
    for index, item in enumerate(data["section_list"]):
        _require_type(item, str, f"section_list[{index}]")

    form_schema = data["form_schema"]
    _require_type(form_schema, dict, "form_schema")
    if "fields" not in form_schema:
        raise TemplateValidationError("form_schema.fields is required")
    _require_type(form_schema["fields"], list, "form_schema.fields")
    field_required = ["section", "field", "type", "required", "filled_by", "ai_may_draft"]
    for index, field in enumerate(form_schema["fields"]):
        _require_type(field, dict, f"form_schema.fields[{index}]")
        for key in field_required:
            if key not in field:
                raise TemplateValidationError(f"form_schema.fields[{index}] missing {key}")

    phrases = data["conclusion_phrases"]
    _require_type(phrases, dict, "conclusion_phrases")
    for key in (
        "suitability",
        "categories",
        "inconclusive_reasons",
        "standard_limitations",
        "prohibited_phrases",
    ):
        if key not in phrases:
            raise TemplateValidationError(f"conclusion_phrases.{key} is required")
    if "equipment_and_methods" in phrases:
        _require_type(
            phrases["equipment_and_methods"],
            list,
            "conclusion_phrases.equipment_and_methods",
        )
    if "equipment_and_methods_synonyms" in phrases:
        _require_type(
            phrases["equipment_and_methods_synonyms"],
            list,
            "conclusion_phrases.equipment_and_methods_synonyms",
        )
    if "examination_sentence" in phrases:
        _require_type(
            phrases["examination_sentence"],
            str,
            "conclusion_phrases.examination_sentence",
        )

    _require_type(phrases["suitability"], list, "conclusion_phrases.suitability")
    _require_type(phrases["inconclusive_reasons"], list, "conclusion_phrases.inconclusive_reasons")
    _require_type(phrases["standard_limitations"], list, "conclusion_phrases.standard_limitations")
    _require_type(phrases["prohibited_phrases"], list, "conclusion_phrases.prohibited_phrases")
    categories = phrases["categories"]
    _require_type(categories, dict, "conclusion_phrases.categories")
    for key in ("source_identification", "source_exclusion", "inconclusive"):
        if key not in categories:
            raise TemplateValidationError(f"conclusion_phrases.categories.{key} is required")
        _require_type(categories[key], str, f"conclusion_phrases.categories.{key}")
