# synthesis-paper-spec — the Synthēsis premium journal-PDF generator + its standard

Turn a thin, data-backed evidence-synthesis dashboard into a **premium,
figure-rich, journal-grade PDF** — top-tier-journal typesetting (Palatino body,
running heads, structured abstract, numbered figures/tables, references, a
"how-to-cite" block) combined with **NYT-style data-journalism figures** (forest,
funnel, RoB traffic-light, L'Abbé, leave-one-out, cumulative) — where **every
number and figure is traced to the dashboard's real underlying data**.

This repository is the **packaged reference copy** of the working generator
(Python package `metapaper/`) together with **[`SPEC.md`](SPEC.md)**, a
comprehensive write-up of *the standard* it implements so it can be reused and
kept consistent across future papers and journals.

> **Truth-first (non-negotiable).** Every figure and number is recomputed
> independently from the dashboard's raw data and **verified against the
> dashboard's published values before anything is drawn**; on mismatch the build
> aborts and produces no PDF. Citations are fetched live from PubMed by PMID.
> A figure is generated **only when the real data legitimately backs it** —
> otherwise it is skipped and the omission is listed, with its reason, in the
> article's figure inventory. No fabricated studies, points, charts, DOIs, or
> ISSNs. See [`SPEC.md` §4](SPEC.md) for how this is enforced in code.

---

## What's in here

```
metapaper/            the generator package (8 modules) — see SPEC.md §9
  style.py            design system: palette, Palatino/Segoe UI registration
  extract.py          parse a dashboard repo → real studies, numbers, narrative
  stats.py            independent REML+DL recompute AND the verification gate
  figures.py          the figure catalogue (600-dpi PNG + vector PDF masters)
  narrative.py        decides supported figures, truthful annotations, captions
  pdf.py              reportlab Platypus → the premium document
  ojs.py              real OJS/OAI-PMH record → branded spec (5 journals)
  build.py            build_from_dashboard(...) — the one entry point
build_sample.py       build the JAK-RA sample (count shape, 6 figs + 2 tables)
build_asthma.py       build the asthma sample (effect shape, L'Abbé auto-skipped)
batch.py              batch dashboard-backed papers (clone + verified build)
batch/                OJS multi-journal batch (fetch_ojs.py, build_all.py, oai/)
dashboards/           2 dashboard fixtures (the generator's real inputs)
tests/                15 tests (recompute-matches-dashboard; no-fabrication)
examples/             2 sample PDFs + the JAK-RA figure PNGs (reference output)
SPEC.md               THE STANDARD — branding, typography, figure system, truth rules
```

The `dashboards/` fixtures are trimmed to exactly the files the generator reads
(`index.html` + `README.md` / `DATA_SOURCES.md` / `E156-PROTOCOL.md`); their
dashboard runtime assets are not needed here and were removed to keep the repo
lean.

---

## Quickstart

```bash
# 1. install the two runtime dependencies (stats engine is pure stdlib)
pip install -r requirements.txt

# 2. run the test suite (15 tests — verifies recompute matches the dashboards)
python -m pytest tests/ -q

# 3. build the sample PDFs
python build_sample.py      # → output/rapidmeta-jak-ra.pdf  (+ output/figures/*.png + *.pdf)
python build_asthma.py      # → output/rapidmeta-asthma-biologics.pdf
```

`build_sample.py` prints the **verification log** (recomputed vs dashboard) and a
JSON result. A successful run reports `status: ok`, the pooled estimate, and the
list of figures actually generated. (Citation lookup hits PubMed; a
`*.citations.json` cache makes re-runs offline — one is provided under
`examples/` and is reused if copied next to the output.)

> **Fonts:** the typography matches the standard only on a machine that has
> Palatino Linotype and Segoe UI (Windows). Elsewhere the build still completes
> but falls back to default fonts — see [`SPEC.md` §8](SPEC.md).

---

## Generate a PDF for your own paper

The one entry point is `metapaper.build.build_from_dashboard`. Everything
quantitative is derived from the dashboard; you supply only metadata:

```python
from metapaper.build import build_from_dashboard

res = build_from_dashboard(
    "dashboards/rapidmeta-jak-ra", "output",
    title="JAK inhibitors for ACR20 response in rheumatoid arthritis",
    authors_line="Mahmood Ahmad<super>1</super>",
    affiliations=["<super>1</super> Royal Free London NHS Foundation Trust, London, UK"],
    keywords="rheumatoid arthritis; JAK inhibitors; ACR20; meta-analysis",
    favours=("Favours placebo", "Favours treatment"),   # forest direction labels
    headline=("Pooled odds ratio 3.40 (95% CI 2.89 to 3.99): an ACR20 response "
              "was about 3.4 times more likely with an oral JAK inhibitor than "
              "with placebo, consistently across all four trials."),  # optional, truthful
    strict=True,   # default — abort if the recompute disagrees with the dashboard
)
print(res["status"], res["figures_generated"], res["pooled"])
```

If the dashboard has no structured dataset, the same call returns the full
sectioned layout with no figures or data tables (nothing real to plot).

---

## Sample output (reference examples)

| File | Paper | Result | Figures |
|---|---|---|---|
| `examples/rapidmeta-jak-ra.pdf` | JAK inhibitors → ACR20 in RA | OR **3.40** (95% CI 2.89–3.99), I²=0% | 6 figures + 2 tables (forest, L'Abbé, RoB, leave-one-out, cumulative, funnel) |
| `examples/rapidmeta-asthma-biologics.pdf` | Biologics → asthma exacerbations | RR **0.52** (95% CI 0.44–0.62), I²=69% | 5 figures (L'Abbé auto-skipped — no per-arm counts) |

For JAK-RA the standard deliberately **skips** PRISMA flow (no screening counts),
meta-regression (k=4 — overfit), subgroup forest (one trial per subgroup) and
Baujat/influence (I²=0 — no heterogeneity to attribute) — and says so in the PDF.
The figure PNGs for the JAK-RA sample are in `examples/figures/`.

**Known data note (JAK-RA) — resolved:** the dashboard narrative originally said
"2,228 analysed participants", a typo; the four trials' analysed arms
(241+120, 487+488, 221+221, 475+475) sum to **2,728**. The narrative has now been
corrected to 2,728 (the value the PDF already used from the per-arm data). The
participant-N cross-check that surfaced this is described in [`SPEC.md` §4.4](SPEC.md).

---

## The standard

The full specification — journal identity & branding, typography, the figure
system and its only-if-supported rule, the truth-first constraints, and the
multipersona design-review decisions to preserve — is in **[`SPEC.md`](SPEC.md)**.

## License

Generator source code: **MIT** (see [`LICENSE`](LICENSE)). The example fixtures
and sample articles reproduce real trial data and journal metadata
(synthesis-medicine.org) under CC BY 4.0 and remain their rights-holders'
property; they are included only so the generator is runnable and inspectable.
