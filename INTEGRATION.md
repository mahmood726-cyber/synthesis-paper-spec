# Export a RapidMeta dashboard as a Synthēsis-style premium PDF

`metapaper` turns a cloned RapidMeta / rapidmeta-kit dashboard into a
journal-grade, typeset PDF. It re-extracts the real trial data, **independently
recomputes** the meta-analysis, **verifies** the recompute against the
dashboard's published pooled value (a hard gate that aborts on mismatch), pulls
real PubMed citations by PMID, and renders only the figures the data legitimately
supports.

## One-command export

```bash
# original RapidMeta export (flat array, single-quoted, OR/RR)
python build_sample.py        # -> output/rapidmeta-jak-ra.pdf
python build_asthma.py        # -> output/rapidmeta-asthma-biologics.pdf

# real rapidmeta-finerenone dashboard (keyed-object, double-quoted, HR)
python build_finerenone.py    # -> output/finerenone-cv-renal.pdf
```

Each build prints the verification log; the process exits non-zero if the
truth-first gate fails, so it is safe to wire into CI.

## Programmatic call

```python
from metapaper.build import build_from_dashboard

res = build_from_dashboard(
    "C:/Projects/rapidmeta-finerenone", "output",
    slug="finerenone-cv-renal",
    html_name="FINERENONE_REVIEW.html",   # poolable dataset file (index.html is a hub)
    claimed_from="protocol",              # verify against THIS review's published value
    measure="HR",                         # dashboard's primary estimand
    title="...", keywords="...", headline="...",
    favours=("Favours finerenone", "Favours placebo"),
    affiliations=[...], meta_lines=[...],
)
assert res["status"] == "ok"              # gate passed
```

## Supported dashboard data shapes

`extract.parse_studies()` auto-detects the export format:

1. **Single-quoted flat array** (original RapidMeta: JAK-RA, asthma) ---
   `name: '...'` with `tE/tN/cE/cN` 2x2 counts (COUNT shape) or a published
   per-trial effect `publishedHR/hrLCI/hrUCI` (EFFECT shape).
2. **Keyed-object, double-quoted** (rapidmeta-kit / finerenone) ---
   `realData:{NCT...:{name:"...",pmid:"...",tE:..,publishedHR:.86,...}}`.
   Parsed by `parse_studies_finerenone()`, which anchors on the top-level
   `NCT\d+:{name:"..."` openers and stops at each trial's nested `allOutcomes`
   array so secondary endpoints never leak into the pool. Leading-dot JS floats
   (`publishedHR:.86`) are handled.

The shape classification (effect vs count) and the recompute-vs-published
verification gate are **identical** for both formats --- the new branch does not
weaken truth-first verification.

### Pointing at the right files in a multi-review repo

`rapidmeta-finerenone` is a portfolio repo: its `index.html` is a hub with no
embedded dataset, and its `README.md` lists many products in one table. So
`build_finerenone.py`:

* sets `html_name="FINERENONE_REVIEW.html"` (where the poolable `realData` lives), and
* sets `claimed_from="protocol"` so the published pooled value used by the gate
  is read from this review's own `E156-PROTOCOL.md` abstract
  (`MACE HR 0.87, 95% CI 0.79-0.95`), not a neighbouring product's README row.

## Premium PDF vs. Word/.docx

This package produces the **premium typeset PDF** (the journal-grade artifact).
Editable **Word/.docx** export remains available through Paper Studio's existing
exporter inside the RapidMeta dashboard --- the two paths are complementary:
Paper Studio for an editable manuscript draft, `metapaper` for the final
Synthēsis-style PDF.
