"""Load report template JSON files from Git into TemplateVersion rows."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.report_templates.models import TemplateVersion
from apps.report_templates.validation import TemplateValidationError, validate_template

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """Validate template files and upsert TemplateVersion copies."""

    help = "Load templates/<report_type>/vN.json into TemplateVersion."

    def handle(self, *args: object, **options: object) -> None:
        """Load every vN.json under REPORT_TEMPLATES_DIR."""
        root = Path(settings.REPORT_TEMPLATES_DIR)
        schema_path = root / "schema.json"
        if not schema_path.is_file():
            raise CommandError(f"Missing schema file: {schema_path}")
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CommandError(f"Invalid schema JSON: {exc}") from exc

        files = sorted(path for path in root.glob("*/v*.json") if path.is_file())
        if not files:
            raise CommandError(f"No template files found under {root}")

        loaded = 0
        for path in files:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise CommandError(f"Invalid JSON in {path}: {exc}") from exc
            try:
                validate_template(payload, schema)
            except TemplateValidationError as exc:
                raise CommandError(f"Invalid template {path}: {exc}") from exc

            report_type = payload["report_type"]
            version_no = payload["version_no"]
            _, created = TemplateVersion.objects.update_or_create(
                report_type=report_type,
                version_no=version_no,
                defaults={
                    "form_schema": payload["form_schema"],
                    "section_list": payload["section_list"],
                    "conclusion_phrases": payload["conclusion_phrases"],
                    "prompt_version": payload["prompt_version"],
                    "status": TemplateVersion.Status.ACTIVE,
                },
            )
            action = "created" if created else "updated"
            logger.info(
                "Template %s v%s %s from %s",
                report_type,
                version_no,
                action,
                path,
            )
            self.stdout.write(f"{action}: {report_type} v{version_no} ({path})")
            loaded += 1

        self.stdout.write(self.style.SUCCESS(f"Loaded {loaded} template(s)"))
