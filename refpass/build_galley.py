"""
Every-paper-standard galley builder (truth-first).

For one OJS published-article record it regenerates the Synthesis-family galley
in the EXISTING template (metapaper.ojs.record_to_spec -> metapaper.pdf), and
adds the three required standard elements when -- and only when -- the article's
own content genuinely supports them:

  * >= 1 table        (Summary-of-findings for syntheses; Reported-quantities
                       table otherwise) -- every cell a literal abstract value
  * >= 1 infographic   (effect panel / bar chart / stat panel of those numbers)
  * >= 2 references     (verified data-source + registry citations the abstract
                       explicitly names, plus trial/article citations supplied
                       by the caller from a verified source). Never invented.

Returns a manifest entry recording exactly what was added and an honest status.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from metapaper import ojs, pdf, style  # noqa: E402
from refpass import extract_claims as ec  # noqa: E402
from refpass import figure_infographic as fig  # noqa: E402


def classify(rec: dict, q: dict) -> str:
    types = " ".join(rec.get("types", []))
    title = rec.get("title", "")
    if q.get("effect") or re.search(r"meta-?analysis|living meta", types + " " + title, re.I):
        return "meta-analysis"
    return "report"


# --------------------------------------------------------------------------
# references (truth-first)
# --------------------------------------------------------------------------

def assemble_refs(rec: dict, q: dict, trial_refs: list[str] | None = None):
    """Return (refs, kinds, status). trial_refs are verified article/trial
    citations from the caller (dashboard PMIDs or PubMed-verified). Generic
    data-source and registry citations are added from what the abstract names."""
    ab = rec.get("description", "")
    refs, kinds = [], []

    def add(text, kind):
        key = re.sub(r"\s+", " ", text).strip().lower()[:80]
        if key not in {re.sub(r'\s+', ' ', r).strip().lower()[:80] for r in refs}:
            refs.append(text)
            kinds.append(kind)

    for t in (trial_refs or []):
        add(t, "trial/article")
    for r in ec.extract_registrations(ab):
        add(r, "registration")
    for s in ec.extract_named_sources(ab):
        add(s, "data-source")

    status = "met" if len(refs) >= 2 else ("partial" if len(refs) == 1 else "none")
    return refs, kinds, status


# --------------------------------------------------------------------------
# table (truth-first)
# --------------------------------------------------------------------------

def build_table(q: dict):
    """Return (header, rows, caption, colw_fracs) or None."""
    if q.get("effect"):
        e = q["effect"]
        het = f"I² = {q['I2']}%" if q.get("I2") else "—"
        if q.get("tau2"):
            het += f"; τ² = {q['tau2']}"
        row = ["Primary pooled outcome",
               f"{e['measure']} {e['est']} (95% CI {e['lci']}–{e['uci']})",
               het,
               str(q.get("k_trials") or "—"),
               (f"{q['n_max']:,}" if q.get("n_max") else "—")]
        header = ["Outcome", "Pooled effect (95% CI)", "Heterogeneity",
                  "Trials (k)", "Participants"]
        cap = ("<b>Table 1.</b> Summary of the pooled estimate exactly as reported in "
               "the article abstract; no values were recomputed or added.")
        return header, [row], cap, [0.27, 0.30, 0.20, 0.10, 0.13]

    if q.get("labelled_counts"):
        header = ["Category", "Count (as reported)"]
        rows = [[lab, f"{n:,}"] for lab, n in q["labelled_counts"]]
        cap = ("<b>Table 1.</b> Counts reported in the article abstract, reproduced "
               "verbatim; no figures were added or inferred.")
        return header, rows, cap, [0.7, 0.3]

    misc = []
    if q.get("k_trials"):
        misc.append(["Trials / studies", str(q["k_trials"])])
    if q.get("n_max"):
        misc.append(["Largest reported N", f"{q['n_max']:,}"])
    if q.get("percentages"):
        uniq = list(dict.fromkeys(q["percentages"]))[:6]
        misc.append(["Reported percentages", ", ".join(f"{p:g}%" for p in uniq)])
    if misc:
        cap = ("<b>Table 1.</b> Quantities stated in the article abstract, reproduced "
               "verbatim.")
        return ["Reported quantity", "Value"], misc, cap, [0.55, 0.45]
    return None


# --------------------------------------------------------------------------
# infographic (truth-first)
# --------------------------------------------------------------------------

def build_infographic(q: dict, path: str):
    """Return (path, caption_title, caption_body) or None."""
    if q.get("effect"):
        fig.effect_infographic(q["effect"], q.get("I2"), q.get("k_trials"),
                               q.get("n_max"), path)
        return (path, "Pooled effect estimate.",
                "Point estimate and 95% confidence interval as reported in the abstract; "
                "dashed line marks no effect. Drawn directly from the reported values.")
    if q.get("labelled_counts"):
        fig.bars_infographic([(l, n) for l, n in q["labelled_counts"]],
                             "Count (as reported)", path)
        return (path, "Reported counts by category.",
                "Counts reproduced from the article abstract; no categories or values "
                "were added.")
    if q.get("percentages") and len(set(q["percentages"])) >= 2:
        ps = list(dict.fromkeys(q["percentages"]))[:8]
        fig.bars_infographic([(f"Value {i+1}", p) for i, p in enumerate(ps)],
                             "Percent (as reported)", path)
        return (path, "Reported percentages.",
                "Percentages reproduced from the article abstract.")
    stats = []
    if q.get("k_trials"):
        stats.append((str(q["k_trials"]), "trials / studies"))
    if q.get("n_max"):
        stats.append((f"{q['n_max']:,}", "largest reported N"))
    if q.get("percentages"):
        stats.append((f"{q['percentages'][0]:g}%", "reported value"))
    if stats:
        fig.stat_panel(stats, path)
        return (path, "Key reported figures.",
                "Headline quantities stated in the article abstract.")
    return None


# --------------------------------------------------------------------------
# build one galley
# --------------------------------------------------------------------------

def build_one(rec: dict, jkey: str, galley_dir: Path, fig_dir: Path,
              trial_refs: list[str] | None = None) -> dict:
    art_id = ""
    for u in rec.get("identifiers", []):
        m = re.search(r"/article/view/(\d+)", u)
        if m:
            art_id = m.group(1)
            break
    ab = rec.get("description", "")
    q = ec.extract_quantities(ab)
    kind = classify(rec, q)

    spec = ojs.record_to_spec(rec, jkey)
    style.set_brand(*spec["_colour"])

    refs, ref_kinds, ref_status = assemble_refs(rec, q, trial_refs)
    spec["references"] = refs

    # table
    table_info = build_table(q)
    has_table = bool(table_info)
    if has_table:
        header, rows, cap, colw = table_info
        from reportlab.lib.units import cm
        cw = pdf.CW
        spec["sof_table"] = (header, rows)
        spec["table_captions"] = {"sof": cap}
        spec["sof_colw"] = [f * cw for f in colw]

    # infographic
    slug = ojs.slugify(re.split(r"[:—]", rec.get("title", "article"))[0])
    fname = (f"{art_id}-" if art_id else "") + slug
    figs = {}
    info = build_infographic(q, str(fig_dir / f"{fname}__infographic.png"))
    has_fig = bool(info)
    if has_fig:
        path, ftitle, fbody = info
        figs["infographic"] = path
        spec["figure_captions"] = {"infographic": ("Figure 1", ftitle, fbody)}
        spec["figure_scale"] = {"infographic": 0.92}

    # place table + figure under the first body section (figure first, then table)
    if spec["sections"]:
        h0 = spec["sections"][0][0]
        order = []
        if has_fig:
            order.append(("fig", "infographic"))
        if has_table:
            order.append(("table", "sof"))
        spec["float_order"] = {h0: order}

    out_pdf = galley_dir / f"{fname}.pdf"
    pdf.build_pdf(spec, figs, str(out_pdf))

    return {
        "journal_key": jkey, "journal": spec["journal"], "article_id": art_id,
        "title": ojs._dedupe_title(rec.get("title", "")), "type": kind,
        "pdf": str(out_pdf), "has_table": has_table, "has_infographic": has_fig,
        "n_references": len(refs), "reference_status": ref_status,
        "reference_kinds": ref_kinds, "references": refs,
        "trial_refs_added": len(trial_refs or []),
        "standard_met": bool(has_table and has_fig and len(refs) >= 2),
    }
