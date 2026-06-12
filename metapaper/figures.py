"""
Editorial / data-journalism figures (NYT sensibility, journal rigour).

House rules applied to every chart:
  * minimal frame -- usually only a single baseline spine; no box, no heavy grid
  * thin, sparse, outward ticks; subtle dotted reference lines
  * DIRECT LABELLING in place of legends
  * ONE structural accent (navy) for data, ONE emphasis colour (red) reserved
    for the single most important mark (the pooled estimate / headline)
  * an ANNOTATION LAYER on key figures that states the REAL finding only

Each figure is saved as a 600-dpi PNG (for embedding) AND a vector PDF master.
Annotations are passed in pre-computed from the verified data, so a chart can
never state something the numbers don't support.
"""
from __future__ import annotations

import math
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator

from . import style

style.register_matplotlib()
S, _ = style.fig_fonts()  # sans name

INK, GREY, GREY_LT, RULE = style.INK, style.GREY, style.GREY_LT, style.RULE
NAVY, NAVY_LT, RED, RED_WASH = style.NAVY, style.NAVY_LT, style.RED, style.RED_WASH
WASH = style.WASH


def _save(fig, out_path):
    """Save PNG (600 dpi) + a vector PDF master alongside."""
    fig.savefig(out_path, dpi=600, bbox_inches="tight", facecolor="white",
                pad_inches=0.06)
    pdf_path = out_path.rsplit(".", 1)[0] + ".pdf"
    try:
        fig.savefig(pdf_path, bbox_inches="tight", facecolor="white", pad_inches=0.06)
    except Exception:
        pass
    plt.close(fig)
    return out_path


def _clean(ax, keep=("bottom",)):
    for sp in ("top", "right", "left", "bottom"):
        ax.spines[sp].set_visible(sp in keep)
    for sp in keep:
        ax.spines[sp].set_color(INK)
        ax.spines[sp].set_linewidth(0.6)
    ax.tick_params(length=3, width=0.6, color=INK, labelcolor=INK)


def _fmt(v):
    return f"{v:.2f}"


def _logticks(xmin, xmax):
    cand = (0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 4, 5, 6, 8, 10)
    return [t for t in cand if xmin <= t <= xmax]


def _tnum(t):
    return str(int(t)) if float(t).is_integer() else (f"{t:g}")


def _annotate_callout(ax, text, xy, xytext, *, color=RED, width=34, align="left"):
    """NYT-style takeaway annotation: small sans text with a thin leader line."""
    wrapped = "\n".join(textwrap.wrap(text, width))
    ax.annotate(
        wrapped, xy=xy, xytext=xytext, textcoords="axes fraction",
        fontsize=8.0, color=INK, ha=align, va="center", fontfamily=S,
        linespacing=1.35, zorder=10,
        arrowprops=dict(arrowstyle="-", color=color, lw=0.9,
                        connectionstyle="arc3,rad=0.18", shrinkA=2, shrinkB=4),
    )


# ===========================================================================
# 1. FOREST PLOT
# ===========================================================================

def forest_plot(per_study, pooled, measure, out_path, *, studies_meta=None,
                favours=None, annotation=None):
    mname = {"OR": "odds ratio", "RR": "risk ratio"}.get(measure, measure)
    k = len(per_study)
    fig_h = 2.0 + 0.52 * (k + 2)
    fig, ax = plt.subplots(figsize=(7.6, fig_h))

    y_study = list(range(k, 0, -1))
    y_diamond = -0.7
    y_pi = y_diamond - 0.62

    all_lo = min([s.lci for s in per_study] + [pooled.pi_lci, pooled.lci])
    all_hi = max([s.uci for s in per_study] + [pooled.pi_uci, pooled.uci])
    xmin = min(0.85, all_lo * 0.82)
    xmax = all_hi * 1.18
    ax.set_xscale("log")
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(y_pi - 0.8, k + 1.7)

    # subtle null reference line
    ax.axvline(1.0, color=GREY_LT, lw=0.8, ls=(0, (1, 2)), zorder=1)

    max_w = max(s.weight_pct for s in per_study)
    for i, s in enumerate(per_study):
        y = y_study[i]
        ax.plot([s.lci, s.uci], [y, y], color=GREY, lw=1.0, zorder=2,
                solid_capstyle="round")
        size = 28 + 240 * (s.weight_pct / max_w)
        ax.scatter([s.est], [y], s=size, marker="s", color=NAVY,
                   edgecolor="white", linewidth=0.7, zorder=3)

    # thin rule separating studies from pooled summary
    ax.plot([xmin, xmax], [0.0, 0.0], color=RULE, lw=0.6, zorder=1)

    # pooled diamond (the one red mark)
    dcx, dl, dr = pooled.est, pooled.lci, pooled.uci
    dh = 0.34
    ax.add_patch(Polygon([(dl, y_diamond), (dcx, y_diamond + dh),
                          (dr, y_diamond), (dcx, y_diamond - dh)],
                         closed=True, facecolor=RED, edgecolor="white",
                         linewidth=0.8, zorder=4))
    # prediction interval bracket
    if not math.isnan(pooled.pi_lci):
        ax.plot([pooled.pi_lci, pooled.pi_uci], [y_pi, y_pi], color=RED, lw=1.4,
                solid_capstyle="butt", zorder=3)
        for xv in (pooled.pi_lci, pooled.pi_uci):
            ax.plot([xv, xv], [y_pi - 0.12, y_pi + 0.12], color=RED, lw=1.2)

    ax.set_yticks([])

    # left: study labels + raw data;  right: effect (95% CI) + weight columns
    for i, s in enumerate(per_study):
        y = y_study[i]
        meta = f"   {studies_meta[i]}" if (studies_meta and studies_meta[i]) else ""
        ax.annotate(s.name, xy=(0, y), xycoords=("axes fraction", "data"),
                    xytext=(-12, 0), textcoords="offset points", ha="right",
                    va="center", fontsize=9, color=INK, fontfamily=S,
                    fontweight="bold", annotation_clip=False)
        if meta:
            ax.annotate(meta.strip(), xy=(0, y - 0.34),
                        xycoords=("axes fraction", "data"),
                        xytext=(-12, 0), textcoords="offset points", ha="right",
                        va="center", fontsize=7.4, color=GREY, fontfamily=S,
                        annotation_clip=False)
        ax.annotate(f"{_fmt(s.est)}  ({_fmt(s.lci)}–{_fmt(s.uci)})",
                    xy=(1, y), xycoords=("axes fraction", "data"),
                    xytext=(86, 0), textcoords="offset points", ha="right",
                    va="center", fontsize=8.6, color=INK, fontfamily=S,
                    annotation_clip=False)
        ax.annotate(f"{s.weight_pct:.0f}%", xy=(1, y),
                    xycoords=("axes fraction", "data"),
                    xytext=(120, 0), textcoords="offset points", ha="right",
                    va="center", fontsize=8.0, color=GREY, fontfamily=S,
                    annotation_clip=False)

    # pooled row labels
    ax.annotate("Pooled estimate", xy=(0, y_diamond),
                xycoords=("axes fraction", "data"), xytext=(-12, 0),
                textcoords="offset points", ha="right", va="center", fontsize=9,
                color=RED, fontfamily=S, fontweight="bold", annotation_clip=False)
    ax.annotate(f"random effects · {k} trials", xy=(0, y_diamond - 0.34),
                xycoords=("axes fraction", "data"), xytext=(-12, 0),
                textcoords="offset points", ha="right", va="center",
                fontsize=7.2, color=GREY, fontfamily=S, annotation_clip=False)
    ax.annotate(f"{_fmt(pooled.est)}  ({_fmt(pooled.lci)}–{_fmt(pooled.uci)})",
                xy=(1, y_diamond), xycoords=("axes fraction", "data"),
                xytext=(86, 0), textcoords="offset points", ha="right",
                va="center", fontsize=9, color=RED, fontfamily=S,
                fontweight="bold", annotation_clip=False)
    if not math.isnan(pooled.pi_lci):
        ax.annotate(f"95% prediction interval  {_fmt(pooled.pi_lci)}–{_fmt(pooled.pi_uci)}",
                    xy=(pooled.pi_uci, y_pi), xycoords=("data", "data"),
                    xytext=(8, 0), textcoords="offset points", ha="left",
                    va="center", fontsize=7.4, color=RED, fontfamily=S,
                    fontstyle="italic", annotation_clip=False)

    # column headers (sans, letterspaced feel)
    hdr_y = k + 1.25
    ax.annotate("STUDY", xy=(0, hdr_y), xycoords=("axes fraction", "data"),
                xytext=(-12, 0), textcoords="offset points", ha="right",
                va="center", fontsize=7.6, color=GREY, fontfamily=S,
                annotation_clip=False)
    ax.annotate(f"{measure} (95% CI)", xy=(1, hdr_y),
                xycoords=("axes fraction", "data"), xytext=(86, 0),
                textcoords="offset points", ha="right", va="center",
                fontsize=7.6, color=GREY, fontfamily=S, annotation_clip=False)
    ax.annotate("WEIGHT", xy=(1, hdr_y), xycoords=("axes fraction", "data"),
                xytext=(120, 0), textcoords="offset points", ha="right",
                va="center", fontsize=7.6, color=GREY, fontfamily=S,
                annotation_clip=False)

    ax.set_xlabel(f"{mname.capitalize()} (log scale)", fontsize=8.4,
                  color=INK, fontfamily=S, labelpad=9)
    ticks = _logticks(xmin, xmax)
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FixedFormatter([_tnum(t) for t in ticks]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.tick_params(axis="x", labelsize=8)
    _clean(ax, keep=("bottom",))

    if favours:
        lo, hi = favours
        ax.annotate("← " + lo, xy=(0.5, 0), xycoords="axes fraction",
                    xytext=(-14, -42), textcoords="offset points", ha="right",
                    fontsize=7.4, color=GREY, fontfamily=S)
        ax.annotate(hi + " →", xy=(0.5, 0), xycoords="axes fraction",
                    xytext=(14, -42), textcoords="offset points", ha="left",
                    fontsize=7.4, color=GREY, fontfamily=S)

    # annotation layer -- takeaway in the empty zone below the rule, level with
    # the diamond, with a clean leader to it (clear of the study rows)
    if annotation:
        _annotate_callout(ax, annotation, xy=(dl, y_diamond),
                          xytext=(0.005, 0.155), width=27, align="left")

    fig.subplots_adjust(left=0.30, right=0.78, top=0.95, bottom=0.13)
    return _save(fig, out_path)


# ===========================================================================
# 2. FUNNEL PLOT (contour-enhanced)
# ===========================================================================

def funnel_plot(per_study, pooled, measure, out_path, *, annotation=None,
                contour=None):
    mname = {"OR": "Odds ratio", "RR": "Risk ratio"}.get(measure, measure)
    fig, ax = plt.subplots(figsize=(6.0, 5.0))

    xs = [s.log_est for s in per_study]
    ys = [s.se for s in per_study]
    se_max = max(ys) * 1.20
    mu = pooled.log_est
    z95 = 1.959963985

    # 95% funnel bounds at the widest SE define the natural x-range
    fb_lo, fb_hi = mu - z95 * se_max, mu + z95 * se_max
    data_lo = min(xs + [fb_lo])
    data_hi = max(xs + [fb_hi])
    # show contour-enhanced significance bands ONLY when the null (effect=1)
    # actually falls within the visible region -- otherwise they mislead.
    show_contour = contour if contour is not None else (data_lo <= 0.0 <= data_hi)

    se_line = [1e-6, se_max]
    if show_contour:
        for p, col in [(0.10, "#efece6"), (0.05, "#e7e3db"), (0.01, "#dcd7cd")]:
            zp = abs(_z_two(p))
            ax.fill_betweenx(se_line, [math.exp(-zp * se) for se in se_line],
                             [math.exp(zp * se) for se in se_line], color=col,
                             lw=0, zorder=0)
        ax.annotate("shading: a study here would reach p < 0.10 / 0.05 / 0.01",
                    xy=(0.02, 0.03), xycoords="axes fraction", fontsize=6.6,
                    color=GREY, fontfamily=S, va="bottom")
        ax.axvline(1.0, color=GREY_LT, lw=0.8, ls=(0, (1, 2)), zorder=1)

    # pseudo 95% CI funnel around the pooled estimate
    ax.plot([math.exp(mu - z95 * se) for se in [0, se_max]], [0, se_max],
            color=GREY, lw=0.8, ls=(0, (4, 3)), zorder=1)
    ax.plot([math.exp(mu + z95 * se) for se in [0, se_max]], [0, se_max],
            color=GREY, lw=0.8, ls=(0, (4, 3)), zorder=1)
    ax.axvline(math.exp(mu), color=RED, lw=1.0, zorder=2)

    ax.scatter([math.exp(x) for x in xs], ys, s=54, marker="o", color=NAVY,
               edgecolor="white", linewidth=0.7, zorder=4)
    # direct point labels, alternating above/below to avoid collisions
    order = sorted(range(len(per_study)), key=lambda i: (ys[i], xs[i]))
    for rank, i in enumerate(order):
        s = per_study[i]
        above = rank % 2 == 0
        ax.annotate(s.name, xy=(s.est, s.se),
                    xytext=(8, 9 if above else -9), textcoords="offset points",
                    fontsize=7.0, color=style.INK_SOFT, fontfamily=S,
                    va="bottom" if above else "top", ha="left", zorder=5)
    ax.annotate(f"pooled {measure} {pooled.est:.2f}", xy=(math.exp(mu), se_max),
                xytext=(4, -2), textcoords="offset points", fontsize=7.4,
                color=RED, fontfamily=S, va="top")

    ax.set_xscale("log")
    ax.set_ylim(se_max, -se_max * 0.04)
    pad = 1.12
    ax.set_xlim(math.exp(data_lo) / pad, math.exp(data_hi) * pad)
    ticks = _logticks(math.exp(data_lo) / pad, math.exp(data_hi) * pad)
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FixedFormatter([_tnum(t) for t in ticks]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel(f"{mname} (log scale)", fontsize=8.4, fontfamily=S, labelpad=7)
    ax.set_ylabel("Standard error  (more precise ↑)", fontsize=8.4, fontfamily=S)
    _clean(ax, keep=("bottom", "left"))

    if annotation:
        _annotate_callout(ax, annotation, xy=(math.exp(mu), se_max * 0.5),
                          xytext=(0.05, 0.30), width=32, align="left")

    fig.subplots_adjust(left=0.14, right=0.96, top=0.96, bottom=0.13)
    return _save(fig, out_path)


def _z_two(p):
    from .stats import _norm_ppf
    return _norm_ppf(1 - p / 2)


def INK_soft():
    return style.INK_SOFT


# ===========================================================================
# 3. L'ABBE PLOT (count-shape only)
# ===========================================================================

def labbe_plot(points, pooled, measure, out_path, *, annotation=None):
    fig, ax = plt.subplots(figsize=(5.6, 5.4))
    # line of no effect
    ax.plot([0, 1], [0, 1], color=GREY_LT, lw=0.9, ls=(0, (1, 2)), zorder=1)
    ax.annotate("line of no effect (y = x)", xy=(0.83, 0.83), xytext=(0, 0),
                textcoords="offset points", fontsize=6.8, color=GREY,
                fontfamily=S, rotation=45, ha="center", va="center")

    # pooled-effect line (OR or RR): treatment risk implied by pooled effect
    pc = [i / 100 for i in range(1, 100)]
    if measure == "OR":
        oddsc = [p / (1 - p) for p in pc]
        pt = [(o * pooled.est) / (1 + o * pooled.est) for o in oddsc]
    else:
        pt = [min(0.999, p * pooled.est) for p in pc]
    ax.plot(pc, pt, color=RED, lw=1.2, zorder=2)
    ax.annotate(f"implied by pooled {measure} {pooled.est:.2f}",
                xy=(pc[24], pt[24]), xytext=(8, -10), textcoords="offset points",
                fontsize=7.2, color=RED, fontfamily=S, rotation=0)

    nmax = max(p["n"] for p in points)
    # offset label directions chosen to avoid the cluster (down-right)
    for p in points:
        size = 60 + 520 * (p["n"] / nmax)
        ax.scatter([p["p_control"]], [p["p_treat"]], s=size, color=NAVY,
                   edgecolor="white", linewidth=0.8, alpha=0.92, zorder=3)
        ax.annotate(p["name"], xy=(p["p_control"], p["p_treat"]),
                    xytext=(9, -11), textcoords="offset points", fontsize=7.2,
                    color=INK, fontfamily=S, zorder=4)

    lo = min([p["p_control"] for p in points] + [p["p_treat"] for p in points])
    hi = max([p["p_control"] for p in points] + [p["p_treat"] for p in points])
    pad = 0.08
    ax.set_xlim(max(0, lo - pad), min(1, hi + pad))
    ax.set_ylim(max(0, lo - pad), min(1, hi + pad))
    ax.set_xlabel("Event proportion — comparator arm", fontsize=8.4, fontfamily=S)
    ax.set_ylabel("Event proportion — treatment arm", fontsize=8.4, fontfamily=S)
    ax.set_aspect("equal", adjustable="box")
    _clean(ax, keep=("bottom", "left"))
    ax.tick_params(labelsize=8)

    if annotation:
        big = max(points, key=lambda q: q["n"])
        _annotate_callout(ax, annotation, xy=(big["p_control"], big["p_treat"]),
                          xytext=(0.50, 0.20), width=32, align="left")
    fig.subplots_adjust(left=0.15, right=0.96, top=0.95, bottom=0.12)
    return _save(fig, out_path)


# ===========================================================================
# 4 & 5. LEAVE-ONE-OUT and CUMULATIVE (shared mini-forest renderer)
# ===========================================================================

def _mini_forest(rows, ref, measure, out_path, *, xlabel, title_left,
                 annotation=None, ref_label="overall"):
    """rows: list of (label, est, lci, uci, sublabel). ref: (est,lci,uci) band."""
    k = len(rows)
    fig, ax = plt.subplots(figsize=(7.2, 1.6 + 0.5 * k))
    ys = list(range(k, 0, -1))

    all_lo = min([r[2] for r in rows] + [ref[1]])
    all_hi = max([r[3] for r in rows] + [ref[2]])
    xmin, xmax = min(0.85, all_lo * 0.85), all_hi * 1.15
    ax.set_xscale("log")
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(0.2, k + 1.2)

    # reference band = overall pooled estimate
    ax.axvspan(ref[1], ref[2], color=RED_WASH, zorder=0)
    ax.axvline(ref[0], color=RED, lw=0.9, ls=(0, (4, 3)), zorder=1)
    ax.axvline(1.0, color=GREY_LT, lw=0.8, ls=(0, (1, 2)), zorder=1)

    for i, (lab, est, lci, uci, sub) in enumerate(rows):
        y = ys[i]
        ax.plot([lci, uci], [y, y], color=GREY, lw=1.0, solid_capstyle="round",
                zorder=2)
        ax.scatter([est], [y], s=46, marker="o", color=NAVY, edgecolor="white",
                   linewidth=0.7, zorder=3)
        ax.annotate(lab, xy=(0, y), xycoords=("axes fraction", "data"),
                    xytext=(-10, 0), textcoords="offset points", ha="right",
                    va="center", fontsize=8.2, color=INK, fontfamily=S,
                    annotation_clip=False)
        ax.annotate(f"{est:.2f} ({lci:.2f}–{uci:.2f})", xy=(1, y),
                    xycoords=("axes fraction", "data"), xytext=(74, 0),
                    textcoords="offset points", ha="right", va="center",
                    fontsize=8.0, color=INK, fontfamily=S, annotation_clip=False)

    ax.annotate(title_left, xy=(0, k + 0.9), xycoords=("axes fraction", "data"),
                xytext=(-10, 0), textcoords="offset points", ha="right",
                va="center", fontsize=7.6, color=GREY, fontfamily=S,
                annotation_clip=False)
    ax.annotate(f"{measure} (95% CI)", xy=(1, k + 0.9),
                xycoords=("axes fraction", "data"), xytext=(74, 0),
                textcoords="offset points", ha="right", va="center",
                fontsize=7.6, color=GREY, fontfamily=S, annotation_clip=False)
    # direct label on the reference band
    ax.annotate(f"{ref_label} {ref[0]:.2f}", xy=(ref[0], 0.45),
                xycoords=("data", "data"), xytext=(3, 0),
                textcoords="offset points", fontsize=7.0, color=RED,
                fontfamily=S, va="center")

    ax.set_yticks([])
    ax.set_xlabel(xlabel, fontsize=8.4, fontfamily=S, labelpad=8)
    ticks = _logticks(xmin, xmax)
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FixedFormatter([_tnum(t) for t in ticks]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.tick_params(axis="x", labelsize=8)
    _clean(ax, keep=("bottom",))

    if annotation:
        _annotate_callout(ax, annotation, xy=(ref[0], k * 0.5),
                          xytext=(0.60, 0.86), width=40)
    fig.subplots_adjust(left=0.27, right=0.80, top=0.92, bottom=0.16 if k > 3 else 0.22)
    return _save(fig, out_path)


def leave_one_out_plot(loo, pooled, measure, out_path, *, annotation=None):
    rows = [(f"Omitting {name}", p.est, p.lci, p.uci, "") for name, p in loo]
    ref = (pooled.est, pooled.lci, pooled.uci)
    return _mini_forest(rows, ref, measure, out_path,
                        xlabel=f"Re-pooled {measure} with one trial removed (log scale)",
                        title_left="ANALYSIS", annotation=annotation,
                        ref_label="all trials")


def cumulative_plot(cumul, measure, out_path, *, annotation=None):
    rows = []
    for name, year, p in cumul:
        yr = f" ({year})" if year else ""
        rows.append((f"+ {name}{yr}", p.est, p.lci, p.uci, ""))
    final = cumul[-1][2]
    ref = (final.est, final.lci, final.uci)
    return _mini_forest(rows, ref, measure, out_path,
                        xlabel=f"Cumulative {measure} as trials accrue (log scale)",
                        title_left="ADDED", annotation=annotation,
                        ref_label="current")


# ===========================================================================
# 6. RISK-OF-BIAS traffic light (RoB 2.0)
# ===========================================================================

def _overall_rob(vals):
    if "high" in vals:
        return "high"
    if "some-concerns" in vals:
        return "some-concerns"
    if all(v == "low" for v in vals):
        return "low"
    return "no-information"


def rob_traffic_light(names, rob_rows, domains, out_path, *, annotation=None):
    """names: list of study names; rob_rows: list of per-domain judgement lists;
    domains: domain labels. Adds an Overall column (RoB 2.0 worst-case)."""
    k = len(names)
    cols = list(domains) + ["Overall"]
    ncol = len(cols)
    fig, ax = plt.subplots(figsize=(0.9 + 0.85 * ncol, 1.7 + 0.46 * k))
    ax.set_xlim(-0.5, ncol - 0.5)
    ax.set_ylim(-1.0, k + 0.5)
    ax.invert_yaxis()

    for r, (nm, vals) in enumerate(zip(names, rob_rows)):
        full = list(vals) + [_overall_rob(vals)]
        for c, v in enumerate(full):
            col = style.ROB.get(v, style.ROB["no-information"])
            ax.scatter([c], [r], s=230, color=col, edgecolor="white",
                       linewidth=1.0, zorder=2)
            ax.annotate(style.ROB_GLYPH.get(v, "?"), xy=(c, r), ha="center",
                        va="center", fontsize=7.2, color="white", fontfamily=S,
                        fontweight="bold", zorder=3)
        ax.annotate(nm, xy=(-0.62, r), ha="right", va="center", fontsize=8.4,
                    color=INK, fontfamily=S, annotation_clip=False)

    # column headers (wrapped, sans)
    for c, lab in enumerate(cols):
        wl = "\n".join(textwrap.wrap(lab, 11))
        ax.annotate(wl, xy=(c, -0.72), ha="center", va="bottom", fontsize=7.0,
                    color=GREY, fontfamily=S)

    # direct colour key (no separate legend box), below the grid
    keys = [("low", "Low"), ("some-concerns", "Some concerns"), ("high", "High")]
    yk = k + 0.15
    for i, (kk, lab) in enumerate(keys):
        xx = 0.1 + i * (ncol / 3.2)
        ax.scatter([xx], [yk], s=110, color=style.ROB[kk], edgecolor="white",
                   linewidth=0.8, clip_on=False, zorder=4)
        ax.annotate(lab, xy=(xx + 0.18, yk), ha="left", va="center",
                    fontsize=7.2, color=INK, fontfamily=S, clip_on=False)

    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    fig.subplots_adjust(left=0.24, right=0.98, top=0.84, bottom=0.08)
    return _save(fig, out_path)
