"""Convert the report to PDF, find heading pages, and count main-body pages.

Usage: measure_pdf.py REPORT_DOCX OUT_DIR PAGES_JSON
"""

import json
import logging
import subprocess
import sys
from pathlib import Path

import docx
from pypdf import PdfReader

logger = logging.getLogger(__name__)

ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"]
BODY_START = "1. Project Proposal"
BODY_END = "References"


def convert(report: Path, out_dir: Path) -> Path:
    """Convert a .docx to PDF with headless LibreOffice and return the PDF path."""
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), str(report)],
        check=True,
        capture_output=True,
    )
    return out_dir / (report.stem + ".pdf")


def headings(report: Path) -> list[str]:
    """Return Heading 1 and Heading 2 texts in document order."""
    doc = docx.Document(str(report))
    return [
        p.text.strip()
        for p in doc.paragraphs
        if p.style.name in ("Heading 1", "Heading 2") and p.text.strip()
    ]


def page_lines(pdf: Path) -> list[list[str]]:
    """Return the stripped text lines of every PDF page."""
    return [
        [ln.strip() for ln in (pg.extract_text() or "").splitlines()]
        for pg in PdfReader(str(pdf)).pages
    ]


def locate(titles: list[str], pages: list[list[str]]) -> dict[str, int]:
    """Map each heading to the first page index after the TOC where it is a whole line."""
    toc_page = next(i for i, lines in enumerate(pages) if "Table of Contents" in lines)
    found: dict[str, int] = {}
    start = toc_page
    for title in titles:
        for i in range(start, len(pages)):
            if title in pages[i] and not (title == "Table of Contents" and i != toc_page):
                if title != "Table of Contents" and i == toc_page:
                    continue
                found[title] = i
                start = i
                break
    return found


def labels(found: dict[str, int]) -> dict[str, str]:
    """Convert physical page indexes to the printed page labels."""
    body = found[BODY_START]
    return {t: (ROMAN[i] if i < body else str(i - body + 1)) for t, i in found.items()}


def main() -> None:
    """Measure the report and write the TOC page map."""
    logging.basicConfig(level=logging.INFO)
    report, out_dir, pages_json = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    pdf = convert(report, out_dir)
    pages = page_lines(pdf)
    titles = headings(report)
    found = locate(titles, pages)
    missing = [t for t in titles if t not in found]
    page_map = labels(found)
    page_map["Abstract"] = ROMAN[found.get("Abstract", 1)]
    page_map["Table of Contents"] = ROMAN[found.get("Table of Contents", 2)]
    pages_json.write_text(json.dumps(page_map, indent=1, ensure_ascii=False))
    body_pages = found[BODY_END] - found[BODY_START]
    logger.info("pdf=%s total_pages=%d", pdf, len(pages))
    logger.info("main body pages (1. Project Proposal to page before References) = %d", body_pages)
    logger.info("missing headings: %s", missing)
    for t in titles:
        logger.info("  %-55s %s", t, page_map.get(t))


if __name__ == "__main__":
    main()
