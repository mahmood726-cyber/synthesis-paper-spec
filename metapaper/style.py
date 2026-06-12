"""
Shared editorial design system (NYT data-journalism x top-tier-journal print).

One place defines the palette, the type pairing, and font registration for BOTH
matplotlib (figures) and reportlab (the article). Restraint is the rule: a
near-black ink, a range of neutral greys, ONE structural accent (navy) and ONE
emphasis colour (a muted editorial red) reserved for the single most important
mark on each figure (the pooled estimate / headline).
"""
from __future__ import annotations

import os

WINFONTS = r"C:\Windows\Fonts"

# ---- palette --------------------------------------------------------------
# Matched to the real Synthesis journal identity at synthesis-medicine.org:
# deep forest green (#054f16) primary with a brighter green (#0a972a) accent.
# (Variable names NAVY/RED are kept stable so figures/pdf pick up the values;
#  NAVY now = the journal brand green, RED = the single emphasis colour.)
INK = "#1d1d1b"          # near-black, warm
INK_SOFT = "#39413a"     # greenish soft ink
GREY = "#6f6f6a"         # mid grey for secondary text / whiskers
GREY_LT = "#a7a7a2"
RULE = "#d6d8d1"         # hairline rules
PAPER = "#ffffff"
WASH = "#f1f5ee"         # faint green paper wash for abstract / callouts
NAVY = "#054f16"         # JOURNAL BRAND GREEN -- wordmark, rules, section heads
NAVY_LT = "#0a972a"      # brighter green accent (figure numbers, links)
BRAND = NAVY
BRAND_LT = NAVY_LT
RED = "#9c2b27"          # single emphasis colour -- pooled estimate / headline
RED_WASH = "#efe4e2"
EMPH = RED
GOLD = "#b8893b"

# RoB 2.0 traffic-light colours (Cochrane-conventional, muted for print)
ROB = {
    "low": "#4e8d6e", "some-concerns": "#d9a534", "high": "#b0483f",
    "no-information": "#9a9a9a", "na": "#cfcfcf",
}
ROB_GLYPH = {"low": "+", "some-concerns": "−", "high": "×", "no-information": "?"}

# ---- type pairing ---------------------------------------------------------
# Serif (Palatino Linotype) for body & display; humanist sans (Segoe UI) for
# kickers, figure labels, and annotation -- the editorial contrast.
SERIF = "Palatino"
SERIF_B = "Palatino-Bold"
SERIF_I = "Palatino-Italic"
SERIF_BI = "Palatino-BoldItalic"
SANS = "SegoeUI"
SANS_B = "SegoeUI-Bold"
SANS_L = "SegoeUI-SemiLight"

_RL_FONTS = {
    SERIF: "pala.ttf", SERIF_B: "palab.ttf", SERIF_I: "palai.ttf",
    SERIF_BI: "palabi.ttf", SANS: "segoeui.ttf", SANS_B: "segoeuib.ttf",
    SANS_L: "segoeuisl.ttf",
}

_FIG_SANS = None
_FIG_SERIF = None
_registered = False


def set_brand(primary, accent=None):
    """Switch the brand colour at runtime (per-journal identity).

    Updates NAVY/NAVY_LT (and the BRAND aliases) so figures and the PDF pick up
    the right journal colour. The emphasis colour (RED) is left unchanged.
    """
    global NAVY, NAVY_LT, BRAND, BRAND_LT
    NAVY = BRAND = primary
    if accent:
        NAVY_LT = BRAND_LT = accent


def register_reportlab():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    for name, fn in _RL_FONTS.items():
        try:
            pdfmetrics.registerFont(TTFont(name, os.path.join(WINFONTS, fn)))
        except Exception:
            pass
    registerFontFamily(SERIF, normal=SERIF, bold=SERIF_B, italic=SERIF_I,
                       boldItalic=SERIF_BI)
    registerFontFamily(SANS, normal=SANS, bold=SANS_B, italic=SANS)


def register_matplotlib():
    """Register the figure fonts and return (sans_name, serif_name)."""
    global _FIG_SANS, _FIG_SERIF, _registered
    if _registered:
        return _FIG_SANS, _FIG_SERIF
    import matplotlib
    import matplotlib.font_manager as fm
    for fn in ("segoeui.ttf", "segoeuib.ttf", "segoeuisl.ttf",
               "pala.ttf", "palab.ttf", "palai.ttf"):
        p = os.path.join(WINFONTS, fn)
        if os.path.exists(p):
            fm.fontManager.addfont(p)
    try:
        _FIG_SANS = fm.FontProperties(fname=os.path.join(WINFONTS, "segoeui.ttf")).get_name()
    except Exception:
        _FIG_SANS = "DejaVu Sans"
    try:
        _FIG_SERIF = fm.FontProperties(fname=os.path.join(WINFONTS, "pala.ttf")).get_name()
    except Exception:
        _FIG_SERIF = "DejaVu Serif"
    matplotlib.rcParams.update({
        "font.family": _FIG_SANS,
        "font.size": 9,
        "axes.edgecolor": INK,
        "axes.linewidth": 0.6,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
        "axes.labelcolor": INK,
        "figure.dpi": 200,
        "savefig.dpi": 600,
        "pdf.fonttype": 42,   # embed TrueType (true vector text in PDF master)
        "svg.fonttype": "none",
    })
    _registered = True
    return _FIG_SANS, _FIG_SERIF


def fig_fonts():
    return register_matplotlib()
