"""Check the filled report for leftover template text and caption references.

Usage: verify_report.py REPORT_DOCX
"""

import logging
import re
import sys

import docx
from docx.oxml.ns import qn
from docx.shared import Pt

logger = logging.getLogger(__name__)

LEFTOVER_PATTERNS = [
    r"\[Text\]",
    r"\[Project",
    r"\[One-Line",
    r"\[Full Name\]",
    r"\[ID\]",
    r"\[URL\]",
    r"\[DD Month",
    r"\[Abstract",
    r"\[Reference\]",
    r"\[Insert",
    r"≈",
    r"\be\.g\.",
    r"Maximum 200 words",
    r"Right-click",
    r"Template Instructions",
    r"Delete Before",
    r"Project Title",
    r"…",
]
CAPTION_RE = re.compile(r"^(Table|Figure) (\d+): ")


def all_text(doc) -> list[str]:
    """Return every paragraph text in body, tables, TOC, headers and footers."""
    texts = [
        "".join(t.text or "" for t in p.iter(qn("w:t"))) for p in doc.element.body.iter(qn("w:p"))
    ]
    for sec in doc.sections:
        for part in (sec.header, sec.footer, sec.first_page_header, sec.first_page_footer):
            texts += [p.text for p in part.paragraphs]
    return texts


def grey_italic_guidance(doc) -> list[str]:
    """Return any remaining grey italic 10 pt runs."""
    found = []
    for p in doc.element.body.iter(qn("w:p")):
        par = docx.text.paragraph.Paragraph(p, doc)
        for r in par.runs:
            color = r.font.color
            hexcol = str(color.rgb) if color is not None and color.type is not None else None
            if r.italic and hexcol == "6B7280" and r.font.size == Pt(10) and r.text.strip():
                found.append(r.text)
    return found


def main() -> None:
    """Run all checks and log the results."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    doc = docx.Document(sys.argv[1])
    texts = all_text(doc)
    leftovers = [(pat, t[:80]) for t in texts for pat in LEFTOVER_PATTERNS if re.search(pat, t)]
    logger.info("leftover template text: %s", leftovers or "none")
    logger.info("grey italic guidance runs: %s", grey_italic_guidance(doc) or "none")
    grey_cells = [
        c.text[:40]
        for t in doc.tables
        for row in t.rows
        for c in row.cells
        for p in c.paragraphs
        for r in p.runs
        if r.font.color is not None
        and r.font.color.type is not None
        and str(r.font.color.rgb) == "6B7280"
    ]
    logger.info("grey table cells: %s", grey_cells or "none")

    body_pars = [p.text for p in doc.paragraphs]
    table_texts = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    captions = [p for p in body_pars if CAPTION_RE.match(p)]
    logger.info("captions in document order:")
    for cap in captions:
        kind, num = CAPTION_RE.match(cap).groups()
        label = f"{kind} {num}"
        refs = [
            p
            for p in body_pars + table_texts
            if re.search(rf"\b{label}\b", p) and not CAPTION_RE.match(p)
        ]
        logger.info("  %-62s referenced in text: %s", cap, "yes" if refs else "NO")

    abstract = next(body_pars[i + 1] for i, p in enumerate(body_pars) if p == "Abstract")
    logger.info("abstract words: %d", len(abstract.split()))
    logger.info("header: %r", doc.sections[1].header.paragraphs[0].text)
    logger.info("title page: %s", body_pars[:8])


if __name__ == "__main__":
    main()
