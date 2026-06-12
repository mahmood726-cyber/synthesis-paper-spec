"""
Premium journal typesetting with reportlab Platypus.

Aim: top-tier-journal production quality (Nature/Lancet/NEJM-grade) with a
data-journalism masthead. Palatino serif body, Segoe UI sans for kickers /
labels / captions; a structured abstract; a standfirst deck; a pull-quote
"key finding"; booktabs-style tables; numbered figures & references; running
heads; and a "how to cite" block. No fabricated DOI -- preprints are marked.
"""
from __future__ import annotations

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as _canvas
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image, PageTemplate, Paragraph, Spacer, Table,
    TableStyle, KeepTogether, Flowable,
)

from . import style

style.register_reportlab()

INK = colors.HexColor(style.INK)
INK_SOFT = colors.HexColor(style.INK_SOFT)
GREY = colors.HexColor(style.GREY)
GREY_LT = colors.HexColor(style.GREY_LT)
RULE = colors.HexColor(style.RULE)
WASH = colors.HexColor(style.WASH)
NAVY = colors.HexColor(style.NAVY)
RED = colors.HexColor(style.RED)
RED_WASH = colors.HexColor(style.RED_WASH)

SERIF, SERIF_B = style.SERIF, style.SERIF_B
SERIF_I, SERIF_BI = style.SERIF_I, style.SERIF_BI
SANS, SANS_B, SANS_L = style.SANS, style.SANS_B, style.SANS_L

PAGE_W, PAGE_H = A4
LM = RM = 2.15 * cm
TM = 2.0 * cm
BM = 1.9 * cm
CW = PAGE_W - LM - RM


def _tracked(s, spaces=1):
    """Crude letter-tracking for kickers (editorial small-caps feel)."""
    gap = " " * spaces
    return gap.join(list(s))


def _styles():
    s = {}
    s["kicker"] = ParagraphStyle("kicker", fontName=SANS_B, fontSize=9,
                                 textColor=NAVY, alignment=TA_LEFT, leading=11)
    s["arttype"] = ParagraphStyle("arttype", fontName=SANS, fontSize=8,
                                  textColor=GREY, alignment=TA_LEFT, leading=11,
                                  spaceBefore=2)
    s["title"] = ParagraphStyle("title", fontName=SERIF_B, fontSize=20.5,
                                leading=24, textColor=INK, spaceBefore=6,
                                spaceAfter=4, alignment=TA_LEFT)
    s["deck"] = ParagraphStyle("deck", fontName=SERIF_I, fontSize=12.5,
                               leading=17, textColor=INK_SOFT, alignment=TA_LEFT,
                               spaceAfter=8)
    s["byline"] = ParagraphStyle("byline", fontName=SERIF, fontSize=11,
                                 leading=14, textColor=INK, alignment=TA_LEFT,
                                 spaceBefore=2)
    s["affil"] = ParagraphStyle("affil", fontName=SERIF_I, fontSize=8.6,
                                leading=11.5, textColor=GREY, alignment=TA_LEFT)
    s["meta"] = ParagraphStyle("meta", fontName=SANS, fontSize=7.8, leading=10.5,
                               textColor=GREY, alignment=TA_LEFT)
    s["abs_label"] = ParagraphStyle("abs_label", fontName=SANS_B, fontSize=8,
                                    textColor=NAVY, leading=11, spaceAfter=3)
    s["abs"] = ParagraphStyle("abs", fontName=SERIF, fontSize=9.4, leading=13.4,
                              alignment=TA_JUSTIFY, textColor=INK, spaceAfter=3,
                              hyphenationLang="en_US", hyphenationMinWordLength=6)
    s["h"] = ParagraphStyle("h", fontName=SANS_B, fontSize=10.5, leading=13,
                            textColor=NAVY, spaceBefore=14, spaceAfter=4)
    s["body"] = ParagraphStyle("body", fontName=SERIF, fontSize=10.2,
                               leading=14.9, alignment=TA_JUSTIFY, textColor=INK,
                               spaceAfter=6.5, hyphenationLang="en_US",
                               hyphenationMinWordLength=6)
    s["cap"] = ParagraphStyle("cap", fontName=SERIF, fontSize=8.3, leading=11.2,
                              alignment=TA_JUSTIFY, textColor=INK_SOFT,
                              spaceBefore=4, spaceAfter=12, hyphenationLang="en_US",
                              hyphenationMinWordLength=7)
    s["fignum"] = ParagraphStyle("fignum", fontName=SANS_B, fontSize=8.2,
                                 textColor=NAVY, leading=11)
    s["ref"] = ParagraphStyle("ref", fontName=SERIF, fontSize=8.5, leading=11.8,
                              alignment=TA_LEFT, leftIndent=12,
                              firstLineIndent=-12, spaceAfter=3.5, textColor=INK)
    s["tbl"] = ParagraphStyle("tbl", fontName=SERIF, fontSize=7.9, leading=10.2,
                              textColor=INK)
    s["tbl_b"] = ParagraphStyle("tbl_b", fontName=SERIF_B, fontSize=7.9,
                                leading=10.2, textColor=INK)
    s["tbl_h"] = ParagraphStyle("tbl_h", fontName=SANS_B, fontSize=7.7,
                                leading=10, textColor=NAVY)
    s["tbl_cap"] = ParagraphStyle("tbl_cap", fontName=SERIF, fontSize=8.2,
                                  leading=11, alignment=TA_JUSTIFY,
                                  textColor=INK_SOFT, spaceBefore=2, spaceAfter=5)
    s["pull"] = ParagraphStyle("pull", fontName=SERIF, fontSize=13.5,
                               leading=18, textColor=INK, alignment=TA_LEFT)
    s["pull_sub"] = ParagraphStyle("pull_sub", fontName=SANS, fontSize=8,
                                   leading=11, textColor=GREY, spaceBefore=4)
    s["cite"] = ParagraphStyle("cite", fontName=SANS, fontSize=7.8, leading=11,
                               textColor=INK_SOFT, alignment=TA_LEFT)
    s["prov"] = ParagraphStyle("prov", fontName=SANS, fontSize=7.4, leading=10,
                               textColor=GREY, alignment=TA_JUSTIFY)
    return s


class HRule(Flowable):
    def __init__(self, width, thickness=0.6, color=RULE, space_before=0, space_after=0):
        super().__init__()
        self.width = width
        self.thickness = thickness
        self.color = color
        self.space_before = space_before
        self.space_after = space_after

    def wrap(self, *a):
        return self.width, self.thickness + self.space_before + self.space_after

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        y = self.space_after
        self.canv.line(0, y, self.width, y)


class PullQuote(Flowable):
    """A NYT-style key-finding pull quote: accent bar + large serif statement."""
    def __init__(self, text, sub, width, styles):
        super().__init__()
        self.width = width
        self.s = styles
        self.p = Paragraph(text, styles["pull"])
        self.sub = Paragraph(sub, styles["pull_sub"]) if sub else None
        self._h = 0

    def wrap(self, availWidth, availHeight):
        inner = self.width - 16
        pw, ph = self.p.wrap(inner, availHeight)
        sh = 0
        if self.sub:
            _, sh = self.sub.wrap(inner, availHeight)
            sh += 4
        self._h = ph + sh + 18
        return self.width, self._h

    def draw(self):
        c = self.canv
        c.setFillColor(RED)
        c.rect(0, 0, 3, self._h, fill=1, stroke=0)
        x = 14
        yp = self._h - 9
        ph = self.p.height
        self.p.drawOn(c, x, yp - ph)
        if self.sub:
            self.sub.drawOn(c, x, yp - ph - self.sub.height - 4)


class NumberedCanvas(_canvas.Canvas):
    """Two-pass canvas so the footer can print 'Page X of Y'."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._saved = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for st in self._saved:
            self.__dict__.update(st)
            self.setFont(SANS, 7.2)
            self.setFillColor(GREY)
            self.drawCentredString(PAGE_W / 2, 1.06 * cm,
                                   f"Page {self._pageNumber} of {total}")
            _canvas.Canvas.showPage(self)
        _canvas.Canvas.save(self)


class _Doc(BaseDocTemplate):
    def __init__(self, path, journal, running_head, year, footer_left, footer_right):
        super().__init__(path, pagesize=A4, leftMargin=LM, rightMargin=RM,
                         topMargin=TM, bottomMargin=BM)
        self.journal = journal
        self.running_head = running_head
        self.year = year
        self.footer_left = footer_left
        self.footer_right = footer_right
        frame = Frame(LM, BM, CW, PAGE_H - TM - BM, id="main",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate(id="all", frames=[frame],
                                            onPage=self._decorate)])

    def _decorate(self, canvas, doc):
        canvas.saveState()
        # running head (skip on first page for a clean opener)
        if doc.page > 1:
            ytop = PAGE_H - 1.25 * cm
            canvas.setFont(SANS_B, 7.4)
            canvas.setFillColor(NAVY)
            canvas.setFont(SANS, 7.4)
            canvas.setFillColor(GREY)
            if doc.page % 2 == 0:   # even: journal left, title right
                canvas.setFillColor(NAVY)
                canvas.setFont(SANS_B, 7.6)
                canvas.drawString(LM, ytop, self.journal)
                canvas.setFont(SANS, 7.4)
                canvas.setFillColor(GREY)
                canvas.drawRightString(PAGE_W - RM, ytop, self.running_head)
            else:                   # odd: title left, journal right
                canvas.setFont(SANS, 7.4)
                canvas.setFillColor(GREY)
                canvas.drawString(LM, ytop, self.running_head)
                canvas.setFont(SANS_B, 7.6)
                canvas.setFillColor(NAVY)
                canvas.drawRightString(PAGE_W - RM, ytop, self.journal)
            canvas.setStrokeColor(RULE)
            canvas.setLineWidth(0.4)
            canvas.line(LM, ytop - 3.5, PAGE_W - RM, ytop - 3.5)
        # footer (page X of Y is drawn by NumberedCanvas)
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.4)
        canvas.line(LM, 1.32 * cm, PAGE_W - RM, 1.32 * cm)
        canvas.setFont(SANS, 7.0)
        canvas.setFillColor(GREY)
        canvas.drawString(LM, 1.06 * cm, self.footer_left)
        canvas.drawRightString(PAGE_W - RM, 1.06 * cm, self.footer_right)
        canvas.restoreState()


def _scaled(path, max_w):
    ir = ImageReader(path)
    iw, ih = ir.getSize()
    return Image(path, width=max_w, height=ih * (max_w / iw))


def _apply_brand():
    """Refresh module colour globals from style (supports per-journal branding)."""
    global INK, INK_SOFT, GREY, GREY_LT, RULE, WASH, NAVY, RED, RED_WASH
    INK = colors.HexColor(style.INK)
    INK_SOFT = colors.HexColor(style.INK_SOFT)
    GREY = colors.HexColor(style.GREY)
    GREY_LT = colors.HexColor(style.GREY_LT)
    RULE = colors.HexColor(style.RULE)
    WASH = colors.HexColor(style.WASH)
    NAVY = colors.HexColor(style.NAVY)
    RED = colors.HexColor(style.RED)
    RED_WASH = colors.HexColor(style.RED_WASH)


def build_pdf(spec, figures: dict, out_path: str):
    _apply_brand()
    s = _styles()
    st = []
    jm = spec.get("journal_meta", {})

    # ---- LETTERHEAD: wordmark + tagline (left) | issue + OA badges (right)
    wordmark = Paragraph(
        f'<font name="{SERIF_B}" size="22" color="{style.NAVY}">{jm.get("wordmark","Synthēsis")}</font>',
        ParagraphStyle("wm", leading=24))
    tagline = Paragraph(
        f'<font name="{SANS}" size="7.6" color="{style.GREY}">{jm.get("tagline","")}</font>',
        ParagraphStyle("tg", leading=10, spaceBefore=2))
    right_bits = []
    for line in jm.get("issue_lines", []):
        right_bits.append(Paragraph(line, ParagraphStyle(
            "rb", fontName=SANS, fontSize=7.6, leading=10.5, alignment=2,
            textColor=INK_SOFT)))
    head = Table([[[wordmark, tagline], right_bits]], colWidths=[CW * 0.62, CW * 0.38])
    head.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (1, 0), (1, 0), "MIDDLE"),
    ]))
    st.append(head)
    st.append(HRule(CW, 2.0, NAVY, space_before=6, space_after=2))
    st.append(HRule(CW, 0.5, NAVY, space_after=2))   # double-rule letterhead

    # ---- article type / status ------------------------------------------
    at = spec.get("article_type", "").upper()
    if jm.get("status"):
        at = f'{at}<font color="{style.GREY}">&nbsp;&nbsp;·&nbsp;&nbsp;{jm["status"]}</font>'
    if at:
        st.append(Spacer(1, 5))
        st.append(Paragraph(at, s["arttype"]))
    st.append(Paragraph(spec["title"], s["title"]))
    if spec.get("deck"):
        st.append(Paragraph(spec["deck"], s["deck"]))
    st.append(Paragraph(spec["authors_line"], s["byline"]))
    for a in spec.get("affiliations", []):
        st.append(Paragraph(a, s["affil"]))
    st.append(Spacer(1, 3))
    for line in spec.get("meta_lines", []):
        st.append(Paragraph(line, s["meta"]))
    if jm.get("article_id_line"):
        st.append(Spacer(1, 2))
        st.append(Paragraph(jm["article_id_line"], ParagraphStyle(
            "aid", fontName=SANS_B, fontSize=7.6, leading=10.5, textColor=NAVY)))
    st.append(Spacer(1, 8))
    st.append(HRule(CW, 0.5, RULE, space_after=2))
    st.append(Spacer(1, 8))

    # ---- structured abstract (skipped when empty) -----------------------
    if spec.get("abstract"):
        brand_hex = style.NAVY
        abs_flow = [Paragraph("ABSTRACT", s["abs_label"])]
        for head, text in spec["abstract"].items():
            abs_flow.append(Paragraph(f'<b>{head}.</b>&nbsp; {text}', s["abs"]))
        if spec.get("keywords"):
            abs_flow.append(Spacer(1, 2))
            abs_flow.append(Paragraph(
                f'<font name="{SANS_B}" color="{brand_hex}">KEY WORDS&nbsp;&nbsp;</font>'
                f'{spec["keywords"]}', s["abs"]))
        box = Table([[abs_flow]], colWidths=[CW])
        box.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), WASH),
            ("LEFTPADDING", (0, 0), (-1, -1), 14),
            ("RIGHTPADDING", (0, 0), (-1, -1), 14),
            ("TOPPADDING", (0, 0), (-1, -1), 11),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ("LINEBEFORE", (0, 0), (0, 0), 2.2, NAVY),
        ]))
        st.append(box)
        st.append(Spacer(1, 10))
    elif spec.get("keywords"):
        st.append(Paragraph(
            f'<font name="{SANS_B}" color="{style.NAVY}">KEY WORDS&nbsp;&nbsp;</font>'
            f'{spec["keywords"]}', s["abs"]))
        st.append(Spacer(1, 8))

    # ---- key finding pull quote -----------------------------------------
    if spec.get("key_finding"):
        st.append(PullQuote(spec["key_finding"][0], spec["key_finding"][1], CW, s))
        st.append(Spacer(1, 12))

    # ---- body sections with figures/tables ------------------------------
    fig_place = spec.get("figure_placement", {})
    tbl_place = spec.get("table_placement", {})
    float_order = spec.get("float_order", {})
    for heading, paras in spec["sections"]:
        head_block = [Paragraph(heading, s["h"]), HRule(CW, 0.4, RULE, space_after=4)]
        if paras:   # keep heading + rule attached to the first paragraph
            head_block.append(Paragraph(paras[0], s["body"]))
        st.append(KeepTogether(head_block))
        for p in paras[1:]:
            st.append(Paragraph(p, s["body"]))
        # interleave tables/figures in explicit citation order when given
        order = float_order.get(heading)
        if order is None:
            order = ([("table", t) for t in tbl_place.get(heading, [])]
                     + [("fig", f) for f in fig_place.get(heading, [])])
        for kind, key in order:
            if kind == "table":
                st.extend(_make_table(spec, key, s))
            elif kind == "fig" and key in figures:
                st.append(_figure_block(spec, key, figures[key], s))

    # ---- references ------------------------------------------------------
    if spec.get("references"):
        st.append(Paragraph("References", s["h"]))
        st.append(HRule(CW, 0.4, RULE, space_after=4))
        for i, r in enumerate(spec["references"], 1):
            st.append(Paragraph(f'<font name="{SANS_B}">{i}.</font>&nbsp; {r}', s["ref"]))

    # ---- how to cite -----------------------------------------------------
    if spec.get("cite_as"):
        st.append(Spacer(1, 8))
        cbox = Table([[[Paragraph("HOW TO CITE", s["abs_label"]),
                        Paragraph(spec["cite_as"], s["cite"])]]], colWidths=[CW])
        cbox.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fbfaf6")),
            ("BOX", (0, 0), (-1, -1), 0.4, RULE),
            ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        st.append(cbox)

    # ---- provenance / data availability ---------------------------------
    if spec.get("provenance"):
        st.append(Spacer(1, 8))
        st.append(HRule(CW, 0.4, RULE, space_after=4))
        st.append(Paragraph(spec["provenance"], s["prov"]))
    if spec.get("figure_inventory"):
        st.append(Spacer(1, 5))
        st.append(Paragraph(spec["figure_inventory"], s["prov"]))

    # ---- open-access / copyright / published-in marker -------------------
    if jm.get("oa_line"):
        st.append(Spacer(1, 9))
        st.append(HRule(CW, 1.1, NAVY, space_after=3))
        oa = Table([[
            Paragraph(jm["oa_line"], ParagraphStyle(
                "oal", fontName=SANS, fontSize=7.4, leading=10, textColor=INK_SOFT)),
            Paragraph(jm.get("published_in", ""), ParagraphStyle(
                "pil", fontName=SANS_B, fontSize=7.4, leading=10, textColor=NAVY,
                alignment=2)),
        ]], colWidths=[CW * 0.6, CW * 0.4])
        oa.setStyle(TableStyle([
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        st.append(oa)

    doc = _Doc(out_path, spec.get("journal", ""), spec.get("running_head", ""),
               spec.get("year", ""), jm.get("footer_left", ""),
               jm.get("footer_right", "synthesis-medicine.org"))
    doc.build(st, canvasmaker=NumberedCanvas)
    return out_path


def _figure_block(spec, fkey, path, s):
    num, title, body = spec["figure_captions"][fkey]
    width = CW if fkey == "forest" else CW * spec.get("figure_scale", {}).get(fkey, 0.78)
    img = _scaled(path, width)
    cap = Paragraph(f'<font name="{SANS_B}" color="#1f4e6b">{num}.</font> '
                    f'<b>{title}</b> {body}', s["cap"])
    return KeepTogether([Spacer(1, 6), img, Spacer(1, 1), cap])


def _booktabs(n_head_rows=1, tint_first_col=False):
    cmds = [
        ("LINEABOVE", (0, 0), (-1, 0), 1.0, NAVY),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, NAVY),
        ("LINEBELOW", (0, -1), (-1, -1), 1.0, NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]
    return TableStyle(cmds)


def _make_table(spec, tkey, s):
    key_map = {"studies": ("studies_table", "studies", "studies_colw"),
               "sof": ("sof_table", "sof", "sof_colw")}
    if tkey not in key_map:
        return []
    data_key, cap_key, colw_key = key_map[tkey]
    if not spec.get(data_key):
        return []
    header, rows = spec[data_key]
    data = [[Paragraph(h, s["tbl_h"]) for h in header]]
    for row in rows:
        cells = []
        for j, c in enumerate(row):
            stl = s["tbl_b"] if j == 0 else s["tbl"]
            cells.append(Paragraph(str(c), stl))
        data.append(cells)
    widths = spec.get(colw_key) or [CW / len(header)] * len(header)
    t = Table(data, colWidths=widths, repeatRows=1)
    st_cmds = _booktabs()
    # faint zebra for legibility on wide tables
    st_cmds.add("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, WASH])
    t.setStyle(st_cmds)
    cap = Paragraph(spec["table_captions"][cap_key], s["tbl_cap"])
    return [Spacer(1, 4), cap, t, Spacer(1, 10)]
