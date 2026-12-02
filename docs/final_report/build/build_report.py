"""Fill the final report template with the report content using python-docx.

Usage: build_report.py TEMPLATE OUTPUT FIGURE [TOC_PAGES_JSON]
"""

import copy
import json
import logging
import re
import sys
from pathlib import Path

import docx
import report_content as C
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

logger = logging.getLogger(__name__)

GUIDANCE_COLOR = "6B7280"
GUIDANCE_SIZE = Pt(10)
BODY_CELL_COLOR = "000000"
HINT_RE = re.compile(r"\s*\(≈[^)]*\)\s*$")
FIGURE_WIDTH = Cm(16.5)
BULLET_NUM_ID = "1"


def text_of(el) -> str:
    """Return the visible text of an XML element."""
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def run_color(run) -> str | None:
    """Return the explicit colour of a run as hex, or None."""
    color = run.font.color
    return str(color.rgb) if color is not None and color.type is not None else None


def is_guidance(par: Paragraph) -> bool:
    """True for grey italic 10 pt guidance paragraphs in the template."""
    runs = [r for r in par.runs if r.text.strip()]
    return bool(runs) and all(
        r.italic and run_color(r) == GUIDANCE_COLOR and r.font.size == GUIDANCE_SIZE for r in runs
    )


def make_runs(text: str) -> list:
    """Build w:r elements from text; segments between ** markers are bold."""
    runs = []
    for i, part in enumerate(text.split("**")):
        if not part:
            continue
        r = OxmlElement("w:r")
        if i % 2 == 1:
            rpr = OxmlElement("w:rPr")
            rpr.append(OxmlElement("w:b"))
            r.append(rpr)
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = part
        r.append(t)
        runs.append(r)
    return runs


def bullet_ppr():
    """Return a pPr for a List Paragraph bullet using the template's bullet numbering."""
    ppr = OxmlElement("w:pPr")
    style = OxmlElement("w:pStyle")
    style.set(qn("w:val"), "ListParagraph")
    ppr.append(style)
    numpr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl")
    ilvl.set(qn("w:val"), "0")
    num = OxmlElement("w:numId")
    num.set(qn("w:val"), BULLET_NUM_ID)
    numpr.extend([ilvl, num])
    ppr.append(numpr)
    return ppr


def new_paragraph(text: str, body_ppr) -> object:
    """Create a body paragraph (or a bullet if text starts with '- ')."""
    p = OxmlElement("w:p")
    if text.startswith("- "):
        p.append(bullet_ppr())
        text = text[2:]
    else:
        p.append(copy.deepcopy(body_ppr))
    for r in make_runs(text):
        p.append(r)
    return p


def set_cell_text(tc, text: str) -> None:
    """Replace a cell's text, keeping the formatting of its first run."""
    p = tc.find(qn("w:p"))
    runs = p.findall(qn("w:r"))
    rpr = copy.deepcopy(runs[0].find(qn("w:rPr"))) if runs else None
    for r in runs:
        p.remove(r)
    r = OxmlElement("w:r")
    if rpr is not None:
        for tag in ("w:i", "w:iCs"):
            el = rpr.find(qn(tag))
            if el is not None:
                rpr.remove(el)
        color = rpr.find(qn("w:color"))
        if color is not None and color.get(qn("w:val")) == GUIDANCE_COLOR:
            color.set(qn("w:val"), BODY_CELL_COLOR)
        r.append(rpr)
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    r.append(t)
    p.append(r)


def make_row(tr_proto, tc_proto, texts: list[str], widths: list[int]):
    """Build one table row from prototype row and cell elements."""
    tr = copy.deepcopy(tr_proto)
    for tc in tr.findall(qn("w:tc")):
        tr.remove(tc)
    for text, width in zip(texts, widths, strict=True):
        tc = copy.deepcopy(tc_proto)
        tc.find(qn("w:tcPr")).find(qn("w:tcW")).set(qn("w:w"), str(width))
        set_cell_text(tc, text)
        tr.append(tc)
    return tr


def rebuild_table(tbl, headers: list[str], rows: list[list[str]], widths: list[int]) -> None:
    """Rewrite a template table with new headers, rows and column widths."""
    trs = tbl.findall(qn("w:tr"))
    head_tr, body_tr = trs[0], trs[1]
    head_tc = head_tr.findall(qn("w:tc"))[0]
    body_tc = body_tr.findall(qn("w:tc"))[0]
    grid = tbl.find(qn("w:tblGrid"))
    for col in list(grid):
        grid.remove(col)
    for width in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    new_rows = [make_row(head_tr, head_tc, headers, widths)]
    new_rows += [make_row(body_tr, body_tc, row, widths) for row in rows]
    for tr in trs:
        tbl.remove(tr)
    for tr in new_rows:
        tbl.append(tr)


def set_paragraph_text(p_el, text: str) -> None:
    """Replace a paragraph's text, keeping the first run's formatting."""
    runs = p_el.findall(qn("w:r"))
    for r in runs[1:]:
        p_el.remove(r)
    runs[0].find(qn("w:t")).text = text


class ReportBuilder:
    """Edit the template document in place and fill in the report content."""

    def __init__(self, template: Path, figure: Path) -> None:
        """Load the template and keep prototypes of reused elements."""
        self.doc = docx.Document(str(template))
        self.figure = figure
        self.body = self.doc.element.body
        self.body_ppr = copy.deepcopy(self.find("[Text]")._p.find(qn("w:pPr")))
        self.caption_proto = copy.deepcopy(self.find("Table 1:")._p)
        tables = self.doc.tables
        self.box_tbl, self.req_tbl, self.fig_tbl = tables[0]._tbl, tables[1]._tbl, tables[2]._tbl
        self.comp_tbl, self.dec_tbl, self.val_tbl = tables[3]._tbl, tables[4]._tbl, tables[5]._tbl
        self.proto_3col = copy.deepcopy(self.dec_tbl)
        self.proto_4col = copy.deepcopy(self.val_tbl)

    def find(self, prefix: str) -> Paragraph:
        """Return the first body paragraph whose text starts with prefix."""
        for p in self.doc.paragraphs:
            if p.text.startswith(prefix):
                return p
        raise KeyError(prefix)

    def caption(self, text: str):
        """Return a new caption paragraph in the template's caption format."""
        p = copy.deepcopy(self.caption_proto)
        set_paragraph_text(p, text)
        return p

    def insert_after(self, anchor, elements: list) -> object:
        """Insert elements after anchor in order; return the last one."""
        for el in elements:
            anchor.addnext(el)
            anchor = el
        return anchor

    def paragraphs(self, texts: list[str]) -> list:
        """Build body paragraphs for a list of texts."""
        return [new_paragraph(t, self.body_ppr) for t in texts]

    def fill_placeholder(self, heading_prefix: str, blocks: list) -> None:
        """Replace the [Text] placeholder that follows a heading with blocks."""
        el = self.find(heading_prefix)._p.getnext()
        while text_of(el) != "[Text]":
            el = el.getnext()
        self.insert_after(el, blocks)
        self.body.remove(el)

    def new_table(self, proto, headers, rows, widths):
        """Build a new table from a prototype table element."""
        tbl = copy.deepcopy(proto)
        rebuild_table(tbl, headers, rows, widths)
        return tbl

    def figure_paragraph(self):
        """Build a centred paragraph holding Figure 1, kept with its caption."""
        par = self.doc.add_paragraph()
        par.add_run().add_picture(str(self.figure), width=FIGURE_WIDTH)
        ppr = par._p.get_or_add_pPr()
        keep = OxmlElement("w:keepNext")
        jc = OxmlElement("w:jc")
        jc.set(qn("w:val"), "center")
        ppr.append(keep)
        ppr.append(jc)
        return par._p

    def fill_title_page(self) -> None:
        """Fill title, subtitle, student details and the running header."""
        set_paragraph_text(self.find("[Project ShortName")._p, C.TITLE)
        set_paragraph_text(self.find("[One-Line")._p, C.ONE_LINE)
        for prefix, value in [
            ("Student Name:", C.STUDENT_NAME),
            ("Student ID:", C.STUDENT_ID),
            ("Github", C.REPO_URL),
            ("Submission Date:", C.SUBMISSION_DATE),
        ]:
            run = self.find(prefix).runs[-1]
            run.text = value
            rpr = run._r.find(qn("w:rPr"))
            color = rpr.find(qn("w:color")) if rpr is not None else None
            if color is not None:
                rpr.remove(color)
        header_par = self.doc.sections[1].header.paragraphs[0]
        header_par.runs[0].text = C.HEADER
        for r in header_par.runs[1:]:
            r._r.getparent().remove(r._r)

    def remove_guidance(self) -> None:
        """Delete guidance paragraphs, the instructions box and heading page hints."""
        for p in list(self.doc.paragraphs):
            if is_guidance(p):
                self.body.remove(p._p)
            elif p.style.name == "Heading 1":
                for r in p.runs:
                    if HINT_RE.fullmatch(r.text) or r.text.strip().startswith("(≈"):
                        r._r.getparent().remove(r._r)
        self.body.remove(self.box_tbl)

    def fill_section1(self) -> None:
        """Fill Abstract and Section 1."""
        set_paragraph_text(self.find("[Abstract text]")._p, C.ABSTRACT)
        self.fill_placeholder("1.1 ", self.paragraphs(C.S1_1))
        self.fill_placeholder("1.2 ", self.paragraphs(C.S1_2))
        self.fill_placeholder("1.3 ", self.paragraphs(C.S1_3))
        self.fill_placeholder("1.4 ", self.paragraphs(C.S1_4))

    def fill_section2(self) -> None:
        """Fill Section 2, including Figure 1, Tables 1 to 4 and new Section 2.6."""
        rebuild_table(self.req_tbl, C.TABLE1_HEAD, C.TABLE1_ROWS, C.TABLE1_WIDTHS)
        self.req_tbl.addprevious(self.paragraphs([C.S2_1_INTRO])[0])

        for el in self.paragraphs(C.S2_2_INTRO):
            self.fig_tbl.addprevious(el)
        self.fig_tbl.addprevious(self.figure_paragraph())
        self.body.remove(self.fig_tbl)
        fig_caption = self.find("Figure 1:")._p
        self.insert_after(fig_caption, self.paragraphs([C.S2_2_AFTER]))

        rebuild_table(self.comp_tbl, C.TABLE2_HEAD, C.TABLE2_ROWS, C.TABLE2_WIDTHS)
        rebuild_table(self.dec_tbl, C.TABLE3_HEAD, C.TABLE3_ROWS, C.TABLE3_WIDTHS)
        self.dec_tbl.addprevious(self.paragraphs([C.S2_3_INTRO])[0])

        self.fill_placeholder("2.4 ", self.paragraphs(C.S2_4))
        last = self.find("2.5 ")._p.getnext()
        while text_of(last) != "[Text]":
            last = last.getnext()
        heading = self.heading_2_6()
        table4 = self.new_table(self.proto_3col, C.TABLE4_HEAD, C.TABLE4_ROWS, C.TABLE4_WIDTHS)
        blocks = self.paragraphs(C.S2_5) + [heading] + self.paragraphs([C.S2_6_INTRO])
        blocks += [table4, self.caption(C.TABLE4_CAPTION)]
        self.insert_after(last, blocks)
        self.body.remove(last)

    def heading_2_6(self):
        """Build the 2.6 heading, reusing the bookmark the template TOC links to."""
        heading = copy.deepcopy(self.find("2.5 ")._p)
        set_paragraph_text(heading, "2.6 Proposal-to-Implementation Traceability")
        anchor = self.toc_anchor("2.6")
        ids = [int(b.get(qn("w:id"))) for b in self.body.iter(qn("w:bookmarkStart"))]
        new_id = str(max(ids) + 1)
        start = heading.find(qn("w:bookmarkStart"))
        end = heading.find(qn("w:bookmarkEnd"))
        start.set(qn("w:name"), anchor)
        start.set(qn("w:id"), new_id)
        if end is not None:
            end.set(qn("w:id"), new_id)
        return heading

    def toc_entries(self):
        """Yield (paragraph element, hyperlink element) for each TOC entry."""
        sdt = self.body.find(qn("w:sdt"))
        for p in sdt.iter(qn("w:p")):
            link = p.find(qn("w:hyperlink"))
            if link is not None:
                yield p, link

    def toc_anchor(self, prefix: str) -> str:
        """Return the bookmark anchor of the TOC entry starting with prefix."""
        for _, link in self.toc_entries():
            if text_of(link).startswith(prefix):
                return link.get(qn("w:anchor"))
        raise KeyError(prefix)

    def update_toc(self, pages: dict[str, str]) -> None:
        """Remove page hints from TOC titles and set page numbers from the rendered PDF."""
        for _, link in self.toc_entries():
            texts = list(link.iter(qn("w:t")))
            title_ts, page_t = texts[:-1], texts[-1]
            title = HINT_RE.sub("", "".join(t.text for t in title_ts)).strip()
            title_ts[0].text = title
            for t in title_ts[1:]:
                t.text = ""
            if title in pages:
                page_t.text = pages[title]
            else:
                logger.warning("no page found for TOC entry %r", title)

    def fill_sections_3_to_5(self) -> None:
        """Fill Sections 3, 4 and 5, including Tables 5 and 6."""
        for prefix, texts in [
            ("3.1 ", C.S3_1),
            ("3.2 ", C.S3_2),
            ("3.3 ", C.S3_3),
            ("3.4 ", C.S3_4),
            ("3.5 ", C.S3_5),
            ("4.1 ", C.S4_1),
            ("5.1 ", C.S5_1),
            ("5.2 ", C.S5_2),
            ("5.3 ", C.S5_3),
            ("5.4 ", C.S5_4),
        ]:
            self.fill_placeholder(prefix, self.paragraphs(texts))
        rebuild_table(self.val_tbl, C.TABLE5_HEAD, C.TABLE5_ROWS, C.TABLE5_WIDTHS)
        self.val_tbl.addprevious(self.paragraphs([C.S4_2_INTRO])[0])
        table6 = self.new_table(self.proto_4col, C.TABLE6_HEAD, C.TABLE6_ROWS, C.TABLE6_WIDTHS)
        blocks = self.paragraphs(C.S4_3_INTRO) + [table6, self.caption(C.TABLE6_CAPTION)]
        self.fill_placeholder("4.3 ", blocks + self.paragraphs(C.S4_3_AFTER))

    def fill_back_matter(self) -> None:
        """Fill References and Appendices A and B."""
        ref = self.find("[1] [Reference]")._p
        refs = self.paragraphs(C.REFERENCES)
        self.insert_after(ref, refs)
        self.body.remove(ref)
        self.fill_placeholder("Appendix A:", self.paragraphs(C.APPENDIX_A))
        self.fill_placeholder("Appendix B:", self.paragraphs(C.APPENDIX_B))

    def build(self, pages: dict[str, str]) -> None:
        """Run every fill step in document order."""
        self.fill_title_page()
        self.remove_guidance()
        self.fill_section1()
        self.fill_section2()
        self.fill_sections_3_to_5()
        self.fill_back_matter()
        self.update_toc(pages)

    def save(self, out: Path) -> None:
        """Save the filled document."""
        self.doc.save(str(out))
        logger.info("wrote %s", out)


def main() -> None:
    """Build the report from command-line paths."""
    logging.basicConfig(level=logging.INFO)
    template, out, figure = (Path(a) for a in sys.argv[1:4])
    pages = json.loads(Path(sys.argv[4]).read_text()) if len(sys.argv) > 4 else {}
    builder = ReportBuilder(template, figure)
    builder.build(pages)
    builder.save(out)


if __name__ == "__main__":
    main()
