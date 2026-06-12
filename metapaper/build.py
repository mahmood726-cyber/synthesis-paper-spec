"""
End-to-end builder: dashboard repo -> verified, figure-rich journal PDF.

For each dashboard it:
  1. extracts the real study data,
  2. recomputes the meta-analysis and VERIFIES it against the dashboard
     (hard gate -- aborts on mismatch),
  3. computes the supporting analyses (leave-one-out, cumulative, L'Abbe),
  4. renders EVERY figure the real data legitimately supports (and no others),
  5. assembles the premium PDF.

A text-only paper (no study array) still gets the full sectioned layout, no
figures or data tables.
"""
from __future__ import annotations

from pathlib import Path

from . import extract, figures, narrative, pdf, stats

DEFAULT_AFFIL = ["<super>1</super> Royal Free London NHS Foundation Trust, London, UK"]
DEFAULT_META = ["Correspondence: Dr Mahmood Ahmad &lt;mahmood726@gmail.com&gt; · GMC 6071047"]
DEFAULT_JOURNAL = "Synthēsis"
YEAR = "2026"


def build_from_dashboard(repo_dir, out_dir, *, authors_line="Mahmood Ahmad<super>1</super>",
                         affiliations=None, meta_lines=None, journal=DEFAULT_JOURNAL,
                         year=YEAR, title=None, keywords=None, headline=None,
                         favours=None, strict=True, html_name="index.html",
                         claimed_from=None, measure=None, slug=None):
    repo_dir = str(repo_dir)
    slug = slug or Path(repo_dir).name
    out_dir = Path(out_dir)
    fig_dir = out_dir / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    bundle = extract.load_dashboard(repo_dir, html_name=html_name,
                                    claimed_from=claimed_from)
    studies = bundle["studies"]
    claimed = bundle["claimed"]
    # Effect measure: explicit caller value wins (the finerenone review pools by
    # HR, which the portfolio README does not unambiguously state); otherwise
    # fall back to what the docs declared, then OR.
    measure = measure or claimed.get("measure", "OR")

    result = {"slug": slug, "out_dir": str(out_dir), "figures": {},
              "verification": [], "status": "ok", "text_only": False}

    if not studies:
        result["text_only"] = True
        spec = _text_only_spec(bundle, authors_line, affiliations or DEFAULT_AFFIL,
                               meta_lines or DEFAULT_META, journal, year, title, keywords)
        pdf_path = out_dir / f"{slug}.pdf"
        pdf.build_pdf(spec, {}, str(pdf_path))
        result["pdf"] = str(pdf_path)
        return result

    # ---- recompute + verify (hard gate) ---------------------------------
    per_study, pooled = stats.meta_analyze(studies, measure)
    vlog = stats.verify_against_dashboard(pooled, claimed)
    n_sum = sum((s.get("tN") or 0) + (s.get("cN") or 0) for s in studies)
    if claimed.get("n_stated") is not None and claimed["n_stated"] != n_sum:
        vlog.append(f"  [WARN] participants: arm-sum={n_sum} != narrative-stated="
                    f"{claimed['n_stated']} (PDF uses the verifiable arm-sum {n_sum})")
        result["n_discrepancy"] = {"arm_sum": n_sum, "stated": claimed["n_stated"]}
    result["verification"] = vlog
    if any("FAIL" in line for line in vlog):
        result["status"] = "verification_failed"
        if strict:
            raise RuntimeError(f"Verification FAILED for {slug}; refusing to render "
                               "figures that do not match the dashboard.\n" + "\n".join(vlog))

    # ---- analyses + citations -------------------------------------------
    cache = out_dir / f"{slug}.citations.json"
    pmids = [s["pmid"] for s in studies if s.get("pmid")]
    citations = extract.fetch_citations(pmids, cache_path=str(cache))
    analyses = {
        "loo": stats.leave_one_out(studies, measure),
        "cumul": stats.cumulative(studies, measure),
        "labbe": stats.labbe_points(studies),
        "citations": citations,
    }
    result["citations_found"] = f"{len(citations)}/{len(pmids)}"

    # ---- compose spec (decides supported figures + truthful annotations)
    spec = narrative.compose(
        bundle, per_study, pooled, measure, analyses,
        authors_line=authors_line, affiliations=affiliations or DEFAULT_AFFIL,
        meta_lines=meta_lines or DEFAULT_META, journal=journal, year=year,
        title=title, keywords=keywords, headline=headline, favours=favours)

    # ---- render every supported figure ----------------------------------
    ann = spec["_annotations"]
    figs = {}
    for key in spec["_supported"]:
        path = str(fig_dir / f"{slug}__{key}.png")
        figs[key] = _render(key, path, studies, per_study, pooled, measure,
                            analyses, bundle, ann.get(key), favours)
    result["figures"] = figs
    result["figures_generated"] = spec["_supported"]

    pdf_path = out_dir / f"{slug}.pdf"
    pdf.build_pdf(spec, figs, str(pdf_path))
    result["pdf"] = str(pdf_path)
    result["pooled"] = {"measure": measure, "est": round(pooled.est, 3),
                        "ci": [round(pooled.lci, 3), round(pooled.uci, 3)],
                        "I2": round(pooled.I2, 1), "k": pooled.k}
    return result


def _render(key, path, studies, per_study, pooled, measure, analyses, bundle,
            annotation, favours):
    if key == "forest":
        sm = [(f"{s['tE']}/{s['tN']} vs {s['cE']}/{s['cN']}"
               if s.get("shape") == "count" else "") for s in studies]
        return figures.forest_plot(per_study, pooled, measure, path,
                                   studies_meta=sm, favours=favours,
                                   annotation=annotation)
    if key == "funnel":
        return figures.funnel_plot(per_study, pooled, measure, path,
                                   annotation=annotation)
    if key == "labbe":
        return figures.labbe_plot(analyses["labbe"], pooled, measure, path,
                                  annotation=annotation)
    if key == "loo":
        return figures.leave_one_out_plot(analyses["loo"], pooled, measure, path,
                                          annotation=annotation)
    if key == "cumul":
        return figures.cumulative_plot(analyses["cumul"], measure, path,
                                       annotation=annotation)
    if key == "rob":
        names = [s["name"] for s in studies]
        robrows = [s["rob"] for s in studies]
        return figures.rob_traffic_light(names, robrows, bundle["rob_domains"], path)
    raise ValueError(f"unknown figure key {key!r}")


def _text_only_spec(bundle, authors_line, affiliations, meta_lines, journal, year,
                    title, keywords):
    e156 = bundle["e156"]
    meta = bundle["meta"]
    title = title or meta.get("readme_title", "Article")
    abstract = {kk: v for kk, v in (
        ("Background", e156.get("S1", "")), ("Methods", e156.get("S3", "")),
        ("Results", e156.get("S4", "")), ("Conclusions", e156.get("S6", "")),
    ) if v}
    sections = [("Background", [e156.get("S1", ""), e156.get("S2", "")]),
                ("Methods", [e156.get("S3", "")]),
                ("Results", [e156.get("S4", ""), e156.get("S5", "")]),
                ("Discussion", [e156.get("S6", ""), e156.get("S7", "")])]
    sections = [(h, [p for p in ps if p]) for h, ps in sections]
    return {
        "journal": journal, "year": year, "article_type": "Research note",
        "title": title, "deck": e156.get("S1", ""), "authors_line": authors_line,
        "affiliations": affiliations, "meta_lines": meta_lines,
        "running_head": title[:58], "keywords": keywords or "",
        "abstract": abstract, "sections": sections, "references": [],
        "provenance": (f"Dashboard: {meta.get('dashboard_url','')}. No structured trial "
                       "dataset was available for figure generation; this article presents "
                       "the narrative synthesis only."),
        "figure_captions": {}, "figure_placement": {}, "table_placement": {},
    }
