"""
Truth-first infographics for the every-paper standard. Each renderer draws ONLY
numbers passed in from extract_claims (which are literal abstract substrings);
nothing is interpolated or invented. Brand palette comes from metapaper.style.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from metapaper import style  # noqa: E402

DPI = 300


def _brand():
    return {"navy": style.NAVY, "ink": style.INK, "green": style.NAVY,
            "grey": style.GREY, "rule": style.RULE, "red": style.RED,
            "wash": style.WASH}


def effect_infographic(eff: dict, i2: str | None, k, n, out_path: str) -> str:
    """A single-estimate effect panel: point estimate + 95% CI on a log axis,
    with a no-effect reference line. All values are the abstract's own."""
    c = _brand()
    est, lci, uci = float(eff["est"]), float(eff["lci"]), float(eff["uci"])
    measure = eff["measure"]
    ratio = measure in ("OR", "RR", "HR")
    fig, ax = plt.subplots(figsize=(6.6, 1.9))
    ax.set_facecolor("white")
    y = 0
    ax.plot([lci, uci], [y, y], color=c["navy"], lw=2.4, solid_capstyle="round", zorder=3)
    ax.plot([est], [y], "o", ms=11, color=c["red"], zorder=4)
    null = 1.0 if ratio else 0.0
    ax.axvline(null, color=c["grey"], lw=1.0, ls="--", zorder=1)
    if ratio:
        ax.set_xscale("log")
        lo = min(lci, null) * 0.8
        hi = max(uci, null) * 1.15
        ax.set_xlim(lo, hi)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    else:
        pad = (uci - lci) * 0.4 + 1e-9
        ax.set_xlim(min(lci, null) - pad, max(uci, null) + pad)
    lbl = f"{measure} {est:g}  (95% CI {lci:g}–{uci:g})"
    ax.annotate(lbl, (est, y), xytext=(0, 16), textcoords="offset points",
                ha="center", fontsize=12, fontweight="bold", color=c["ink"])
    sub = []
    if i2 is not None:
        sub.append(f"I² = {i2}%")
    if k:
        sub.append(f"{k} trials")
    if n:
        sub.append(f"{int(n):,} participants")
    if sub:
        ax.annotate("   ·   ".join(sub), (est, y), xytext=(0, -26),
                    textcoords="offset points", ha="center", fontsize=9.5, color=c["grey"])
    ax.set_yticks([])
    for sp in ("left", "right", "top"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(c["rule"])
    ax.tick_params(axis="x", colors=c["grey"], labelsize=8)
    ax.set_ylim(-0.8, 0.8)
    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def bars_infographic(pairs: list[tuple[str, float]], title_unit: str, out_path: str) -> str:
    """Horizontal bar chart of labelled counts/percentages, largest at top."""
    c = _brand()
    pairs = sorted(pairs, key=lambda x: x[1], reverse=True)[:12]
    labels = [p[0] for p in pairs]
    vals = [p[1] for p in pairs]
    h = max(1.6, 0.42 * len(pairs) + 0.7)
    fig, ax = plt.subplots(figsize=(6.6, h))
    ypos = range(len(pairs))
    ax.barh(list(ypos), vals, color=c["navy"], height=0.62, zorder=3)
    for yi, v in zip(ypos, vals):
        txt = f"{v:,.0f}" if float(v).is_integer() else f"{v:g}"
        ax.annotate(txt, (v, yi), xytext=(4, 0), textcoords="offset points",
                    va="center", ha="left", fontsize=8.6, color=c["ink"], fontweight="bold")
    ax.set_yticks(list(ypos))
    ax.set_yticklabels(labels, fontsize=9, color=c["ink"])
    ax.invert_yaxis()
    ax.set_xlabel(title_unit, fontsize=8.5, color=c["grey"])
    ax.set_xlim(0, max(vals) * 1.16)
    for sp in ("right", "top", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(c["rule"])
    ax.tick_params(axis="x", colors=c["grey"], labelsize=8)
    ax.tick_params(axis="y", length=0)
    fig.tight_layout(pad=0.6)
    fig.savefig(out_path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def stat_panel(items: list[tuple[str, str]], out_path: str) -> str:
    """Big-number 'key figures' panel (up to 4 stats) when there's no series to plot."""
    c = _brand()
    items = items[:4]
    n = len(items)
    fig, axes = plt.subplots(1, n, figsize=(1.7 * n + 0.6, 1.7))
    if n == 1:
        axes = [axes]
    for ax, (val, lab) in zip(axes, items):
        ax.axis("off")
        ax.text(0.5, 0.62, val, ha="center", va="center", fontsize=22,
                fontweight="bold", color=c["navy"])
        ax.text(0.5, 0.22, lab, ha="center", va="center", fontsize=8.5,
                color=c["grey"], wrap=True)
    fig.tight_layout(pad=0.8)
    fig.savefig(out_path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path
