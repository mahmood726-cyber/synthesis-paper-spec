# The Synthēsis Paper Standard — design specification

> A reusable specification for turning a thin, data-backed evidence-synthesis
> dashboard into a **premium, figure-rich, journal-grade PDF** that never states
> anything its underlying data does not support.
>
> This document describes *the standard*. The reference implementation that
> realises it is the `metapaper/` package in this repository; every rule below is
> traceable to a specific module, and the module is cited inline so the spec and
> the code cannot silently drift apart.

This is a **truth-first** standard. The governing principle, stated once:

> **A figure or a number appears in the article only when the paper's real data
> legitimately backs it. Everything else is skipped — and the omission is listed,
> with its reason, in the article's own figure inventory.** Nothing is invented:
> not a study, not a data point, not a DOI, not an ISSN, not a citation.

---

## 0. Pipeline at a glance

```
dashboard repo ──extract──▶ raw bundle ──stats──▶ recomputed effects
   (index.html,             (studies,             (REML τ², Q, I², PI,
    *.md)                    claimed numbers,       leave-one-out, cumulative)
                             E156 narrative)              │
                                                          ▼
                                              verify_against_dashboard  ── FAIL ──▶ ABORT
                                                  (hard gate)                    (no PDF)
                                                          │ OK
                                                          ▼
                                  narrative.compose ── decides supported figures,
                                                       truthful annotations, captions,
                                                       figure inventory
                                                          │
                                          ┌───────────────┴───────────────┐
                                          ▼                               ▼
                                 figures.* (only supported)        pdf.build_pdf
                                 600-dpi PNG + vector PDF           premium typeset PDF
```

Entry point: `metapaper.build.build_from_dashboard(repo_dir, out_dir, ...)`.

---

## 1. Journal identity & branding

The article is branded as an issue of a real journal in the Synthēsis family
(`synthesis-medicine.org`). All identity values below are **real**; the two that
are genuinely unassigned (DOI, ISSN) are shown as pending, never fabricated.

### 1.1 Colour identity (`metapaper/style.py`)

| Token | Hex | Role |
|---|---|---|
| `NAVY` / `BRAND` | `#054f16` | **Synthēsis brand green** — wordmark, rules, section heads, table rules, running heads |
| `NAVY_LT` / `BRAND_LT` | `#0a972a` | brighter green accent — figure numbers, links |
| `RED` / `EMPH` | `#9c2b27` | the **single** emphasis colour — reserved for the one most important mark on each figure (the pooled estimate / headline) and nothing else |
| `INK` | `#1d1d1b` | warm near-black body ink |
| `INK_SOFT` | `#39413a` | greenish soft ink (deck, captions) |
| `GREY` / `GREY_LT` | `#6f6f6a` / `#a7a7a2` | secondary text, whiskers, hairlines |
| `RULE` | `#d6d8d1` | hairline rules |
| `WASH` | `#f1f5ee` | faint green paper wash (abstract box, table zebra) |

The variable names `NAVY`/`RED` are kept stable even though `NAVY` now carries
the green brand value, so figures and the PDF pick up the journal colour without
renaming. **Restraint is the rule:** one structural accent (the brand colour),
one emphasis colour (red). A chart may use grey for data and exactly one red mark.

**Per-journal identity** — `metapaper/ojs.py::IDENTITY` defines five sibling
journals, each with its own wordmark, tagline and colour:

| Key | Name | Colour |
|---|---|---|
| `journal` | **Synthēsis** | green `#054f16` / `#0a972a` |
| `insight` | **Insight** | teal `#0a818a` / `#10beca` |
| `gnosis` | **Gnosis** | teal |
| `sapience` | **Sapience** | teal |
| `Hikmah` | **Hikmah** | teal |

`style.set_brand(primary, accent)` switches the brand colour at runtime; the
emphasis red is never changed. This is how one renderer produces correctly
branded PDFs for every journal in the family.

### 1.2 Letterhead (`metapaper/pdf.py::build_pdf`)

A two-column masthead: **left** = wordmark (Palatino-Bold 22 pt, brand colour) +
tagline (Segoe UI 7.6 pt grey); **right** = issue lines, right-aligned. Closed by
a **double rule** (2.0 pt brand + 0.5 pt brand).

### 1.3 Issue line, status, article ID

For a living meta-analysis (`narrative.py`), the right-hand issue block reads:

```
Vol. 9  ·  No. 1  ·  2026
Diamond Open Access  ·  CC BY 4.0
ISSN: in application
```

and the article-ID line (Segoe UI Bold, brand colour) reads:

```
Living Meta-Analysis No. <n>  ·  Advance online publication  ·  DOI: to be assigned on acceptance
```

- **"Advance online publication"** is the honest status for an unpublished living
  analysis; an OJS-sourced article (`ojs.py`) instead carries its real
  `Vol./No./(year): Section`, `Published <date>`, and status `Peer-reviewed · Published`.
- **ISSN** is shown as *"in application"* and **DOI** as *"to be assigned on
  acceptance"* / *"not assigned"* — both are genuinely unassigned and are never
  faked.

### 1.4 Running heads (`pdf.py::_Doc._decorate`)

- **Suppressed on page 1** for a clean opener.
- **Alternating recto/verso:** even pages → journal name (brand, left) + running
  head (grey, right); odd pages → running head (left) + journal name (right).
- Hairline rule beneath. Running head = the paper's short title (≤58 chars).

### 1.5 Footer "Page X of Y" (`pdf.py::NumberedCanvas`)

A **two-pass canvas**: pages are buffered on the first pass so the total count is
known, then the footer prints a centred `Page X of Y` on the second pass.
A hairline rule sits above `footer_left` (`© <year> <first author> · CC BY 4.0`)
and `footer_right` (`Synthēsis · synthesis-medicine.org`).

### 1.6 Open access / copyright / "how to cite"

- A **CC BY 4.0 diamond-OA** block closes the article: copyright line + a
  right-aligned "Published in Synthēsis · synthesis-medicine.org".
- A boxed **"HOW TO CITE"** block gives a complete, copy-pasteable citation
  including the living-dashboard URL and the explicit `DOI: not yet assigned`.

---

## 2. Typography

(`metapaper/style.py`, `metapaper/pdf.py::_styles`)

### 2.1 Type pairing

- **Serif — Palatino Linotype** (`pala/palab/palai/palabi.ttf`): body, display,
  abstract, captions, references, tables. The editorial "voice".
- **Sans — Segoe UI** (`segoeui/segoeuib/segoeuisl.ttf`): kickers, article-type,
  section headings, figure/table labels, captions' figure numbers, running heads,
  footer, "key words". The structural "frame".

The contrast between a warm serif body and a humanist sans label layer is the
core of the data-journalism-meets-journal look.

### 2.2 Body setting

| Element | Font | Size / leading | Notes |
|---|---|---|---|
| Body | Palatino | **10.2 / 14.9 pt**, justified | hyphenation `en_US`, min word length 6 — rivers controlled by hyphenation rather than loose tracking |
| Title | Palatino-Bold | 20.5 / 24 pt | left-aligned |
| Deck / standfirst | Palatino-Italic | 12.5 / 17 pt | soft ink |
| Section heading | Segoe UI Bold | 10.5 / 13 pt, brand colour | followed by a hairline rule |
| Abstract | Palatino | 9.4 / 13.4 pt, justified | inside a washed box with a brand left-border |
| Caption | Palatino | 8.3 / 11.2 pt, justified | figure number in Segoe UI Bold |
| Reference | Palatino | 8.5 / 11.8 pt | hanging indent (12 pt) |
| Table cell | Palatino 7.9 pt; header Segoe UI Bold 7.7 pt brand | | |

### 2.3 Layout discipline

- **Keep-with-next:** a section heading + its rule + the **first** paragraph are
  bound in a `KeepTogether` block so a heading never strands at a column foot
  (`pdf.py`). Each figure (image + caption) is likewise kept together.
- **Float order = citation order.** Floats are not dumped at section end; they are
  interleaved in the exact order the prose first refers to them. For Results the
  canonical order is **Table 1 → Figure 1 (forest) → Table 2 → remaining figures**
  (`narrative.py::float_order`, honoured by `pdf.py`).
- **Booktabs tables** (`pdf.py::_booktabs`): a heavy rule above the header, a
  medium rule below it, a heavy rule at the foot — no vertical rules. A faint
  `WASH` zebra improves legibility on wide tables; header row repeats across page
  breaks.
- **Per-figure scale** (`narrative.py::figure_scale`): the forest plot spans the
  full text column; others sit at a deliberate fraction (L'Abbé 0.62, RoB 0.74,
  funnel 0.66, leave-one-out / cumulative 0.92) so each figure reads at its
  natural density.
- A **pull-quote "key finding"** (`pdf.py::PullQuote`): a red accent bar beside a
  large-serif statement of the pooled estimate with a sans sub-line — the single
  NYT-style display moment, used once.

---

## 3. The figure system

(`metapaper/figures.py`; decisions in `metapaper/narrative.py::compose`)

### 3.1 House rules for every chart

- minimal frame — usually a single baseline spine; no box, no heavy grid;
- thin, sparse, outward ticks; subtle dotted reference lines;
- **direct labelling instead of legends** (study names beside their rows/points,
  an inline colour key for risk-of-bias);
- one structural accent (brand/navy) for data, **one** red mark for the single
  most important quantity;
- an **annotation layer** on key figures that states the *real* finding only —
  the annotation text is computed from the verified numbers and passed in, so a
  chart can never assert something the data doesn't support;
- every figure is saved as a **600-dpi PNG** (for embedding) **and** a **vector
  PDF master** (`figures.py::_save`, `pdf.fonttype=42` embeds TrueType so the PDF
  text is true vector).

### 3.2 The catalogue & the hard "only-if-supported" rule

The fixed numbering order is `forest, labbe, rob, loo, cumul, funnel`
(`narrative.FIG_ORDER`); only the **supported** ones are rendered and numbered.

| Figure | Generated **only when** | Skipped reason surfaced when absent |
|---|---|---|
| **Forest** (primary outcome) | always (k ≥ 1) | — |
| **L'Abbé** (per-arm event proportions) | data are **count shape** (real 2×2 per-arm counts exist) | *"no per-arm event counts in the dashboard (effect estimates were entered directly)"* |
| **Risk-of-bias traffic light** (RoB 2) | **every** study carries per-domain judgements **and** domain labels exist | *"no per-study risk-of-bias judgements in the dashboard"* |
| **Leave-one-out** sensitivity | **k ≥ 3** | *"too few trials (k=…)"* |
| **Cumulative** meta-analysis | **k ≥ 3** | *"too few trials (k=…)"* |
| **Funnel** (contour-enhanced) | always rendered; **interpretation gated** — with k<10 the caption/annotation state that small-study tests are underpowered and not used for inference | — |

Figures the standard **deliberately never fabricates**, each listed with its
reason in the article's figure inventory (`narrative.py`):

- **PRISMA flow diagram** — *"no screening / identification counts recorded in the dashboard"*;
- **Meta-regression bubble plot** — *"k=… is far too few trials to fit a covariate model without overfitting"*;
- **Subgroup forest** — *"each clinical subgroup contains a single trial"*;
- **Baujat / influence-on-heterogeneity plot** — added to the skip list **only when** I² < 25 %, i.e. *"there is no heterogeneity to attribute"*.

Two tables accompany the figures (`narrative.py::_studies_table`, `_sof_table`):
**Table 1** — characteristics of included trials and trial-specific effects (with
real n/N per arm in count mode); **Table 2** — summary-of-findings of the pooled
result. The GRADE certainty rating is *not* adjudicated in the PDF; it is
explicitly deferred to the interactive dashboard.

### 3.3 Per-figure construction notes (the details the design review fixed)

- **Forest** (`forest_plot`): grey CI whiskers; navy squares with area ∝
  random-effects weight; the pooled estimate is the **one red diamond**; a
  separate **red prediction-interval bracket** sits beneath it with an italic
  inline label; left columns = study + raw data, right columns = effect (95% CI)
  + weight %; optional `favours=(left,right)` direction labels under the axis; the
  takeaway annotation is placed in the empty zone below the study/summary rule,
  level with the diamond, with a clean leader line that stays clear of the rows.
- **Funnel** (`funnel_plot`): pseudo-95 % CI funnel around the pooled estimate
  (red centre line); **contour significance shading is drawn only when the null
  value `effect = 1` actually falls within the visible x-range** — otherwise it
  would mislead, so it is suppressed; point labels alternate above/below by
  precision rank to avoid collisions.
- **L'Abbé** (`labbe_plot`, count shape only): bubble area ∝ total sample size;
  the red curve is the **treatment risk implied by the pooled effect**, using the
  correct OR-vs-RR transform (odds-based for OR, proportional for RR); dotted
  y = x line of no effect.
- **Leave-one-out / cumulative** (`_mini_forest`): a shared mini-forest with the
  all-trials (or current) estimate drawn as a red reference band; each row directly
  labelled with its re-pooled estimate and CI.
- **Risk-of-bias** (`rob_traffic_light`): per-domain RoB 2 dots in muted
  Cochrane-convention colours with `+ / − / ×` glyphs, plus an **Overall** column
  by the worst-domain rule (`_overall_rob`), and a direct inline colour key (no
  separate legend box).

---

## 4. Truth-first constraints (non-negotiable)

These are the rules that make the output trustworthy. They are enforced in code,
not merely documented.

### 4.1 Independent recomputation + hard verification gate

(`metapaper/stats.py`, `metapaper/build.py`)

1. Every per-study and pooled effect is **recomputed independently** from the raw
   data — 2×2 counts (count shape) or a published effect+CI (effect shape) — using
   inverse-variance random-effects pooling: **REML τ² as primary, DerSimonian–Laird
   as a cross-check**, on the log scale, back-transformed. Q, I², and a **t-based
   95 % prediction interval (t<sub>k−1</sub>, Cochrane Handbook v6.5)** are computed
   from the same fit. No scipy/numpy — the engine is self-contained
   (Acklam normal-quantile, Cornish–Fisher t-quantile, regularised incomplete
   gamma for the Q p-value).
2. `verify_against_dashboard` compares the recompute to the dashboard's
   **published** numbers with explicit tolerances: pooled estimate ≤ 0.05,
   95 % CI bounds ≤ 0.06, I² ≤ 3 %, Q ≤ 0.5, prediction-interval bounds ≤ 0.20.
3. **Any `FAIL` aborts the build** in strict mode (the default) — *no PDF is
   produced* if the recompute disagrees with the dashboard. The verification log
   is returned and printed.
4. The two τ² estimators (REML, DL) are both reported in the log as a dual-estimator
   cross-check.

### 4.2 No invented data — anywhere

- A study record is **kept only if it is real**: it must carry a PMID **and**
  either valid 2×2 counts **or** a valid effect+CI. A record with neither is
  **dropped, never reconstructed** (`extract.parse_studies`; test:
  `test_study_without_data_is_dropped`). UI/control entries without a PMID are
  ignored (`test_ui_entries_without_pmid_are_ignored`).
- **Effect preferred over a fabricated 2×2:** when a trial reports a rate/hazard
  ratio with arm sizes but null event cells, the published effect is pooled
  directly; a 2×2 of patients is **not** reverse-engineered to fake the ratio
  (the NAVIGATOR case; `test_navigator_prefers_published_effect_not_counts`).
- **Continuity correction** of 0.5 is applied **only when at least one cell is
  zero** (unconditional correction biases the OR toward 1;
  `test_continuity_correction_only_on_zero_cell`).
- **Citations are fetched live from PubMed by PMID** (NCBI eutils esummary) and
  cached to JSON — never recalled from memory (`extract.fetch_citations`). The
  reference list contains only PMIDs that resolved.
- **No fabricated identifiers.** DOI and ISSN are genuinely unassigned and are
  printed as pending; per-article OJS metadata (`ojs.py`) reproduces title,
  authors, abstract, issue and licence **verbatim** from the record and adds no
  figures, references, affiliations or identifiers beyond it.

### 4.3 Text and figures cannot drift

All prose numbers come from the **same** verified `PooledEffect` / `StudyEffect`
objects that drive the figures (`narrative.compose`). Every figure annotation is
**derived from those numbers** (truthful by construction). The figure inventory
honestly lists what was generated *and* what was skipped and why.

### 4.4 Data-integrity warnings are surfaced, not hidden

- **Participant N cross-check:** if the narrative's stated participant total does
  not equal the sum of the analysed arms, the build emits a visible `[WARN]`,
  records the discrepancy in the result, and **uses the verifiable arm-sum** in
  the PDF — not the narrative figure. (The JAK-RA sample narrative originally said
  "2,228 analysed participants" while the four arms sum to **2,728**; that typo has
  since been corrected to 2,728 at source, the value the PDF already used.)
- The OJS batch (`batch/build_all.py`) flags records with no abstract, no authors,
  or an external resource link that is *not* a parseable per-study dataset — and
  refuses to fabricate figures for them.

---

## 5. Two data shapes, handled automatically

(`metapaper/extract.py`, `metapaper/stats.py`)

| Shape | Source | Effect computed as | L'Abbé |
|---|---|---|---|
| **Count** (e.g. JAK-RA) | per-trial 2×2 counts `tE/tN/cE/cN` | OR or RR from the counts | **available** |
| **Effect** (e.g. asthma) | published per-trial effect + 95 % CI (`publishedHR/hrLCI/hrUCI`, a generic effect container) | generic inverse-variance; SE recovered from the CI width on the log scale | **auto-skipped** (no per-arm counts) |

When a published effect is present it is **preferred** (it is the value the
dashboard pools and is correct for rate/hazard-ratio outcomes a patient-level 2×2
cannot reproduce); counts are the fallback.

**Text-only papers.** A paper with no structured dataset still gets the full
sectioned premium layout — masthead, structured abstract, sections, cite block —
but **no figures and no data tables**, because there is nothing real to plot
(`build.py::_text_only_spec`).

---

## 6. The multipersona design-review process

The figure and typography rules in §2–§3 were not arrived at in one pass. They are
the product of a **multipersona design review**: the draft output was critiqued in
turn from several distinct viewpoints, and each persona's objection was resolved by
a concrete change to the renderer. The personas:

- **The journal production editor** — "Does this read like a top-tier journal page?"
- **The data-journalist / information designer** — "Is every mark earning its ink?
  Where is the one thing I should take away?"
- **The statistical reviewer** — "Is every number defensible, and does the chart
  ever over-claim?"
- **The accessibility / legibility reader** — "Can I parse this without a legend,
  at print size, in greyscale-ish muted colour?"

> **Provenance note (truth-first):** the bullet list below is reconstructed from
> the decisions **as they are preserved in the code and its comments**, not from a
> saved review transcript. Each item cites where it lives so a future run keeps it.
> Treat it as the rationale layer for the implementation, not as a verbatim log.

Concrete fixes the review produced — **keep these**:

1. **One emphasis colour, used once per figure.** Red is reserved for the single
   most important mark (pooled diamond / pooled line / headline); everything else
   is brand-green or grey. (`style.py`, `figures.py` house rules)
2. **Direct labelling instead of legends** throughout — forest columns, funnel
   point labels, L'Abbé bubble labels, an inline RoB colour key. (`figures.py`)
3. **Funnel contour shading only when the null is in range.** Significance contours
   are suppressed unless `effect = 1` falls inside the visible x-range, because
   otherwise they imply a comparison that isn't on the page. (`funnel_plot`)
4. **Collision-free funnel labels** — point labels alternate above/below by
   precision rank. (`funnel_plot`)
5. **Forest takeaway placed in dead space.** The annotation sits below the
   study/summary rule, level with the diamond, with a short leader that never
   crosses the study rows. (`forest_plot`)
6. **Prediction interval is visually distinct** — a red bracket beneath the
   diamond plus an italic inline label, never conflated with the CI. (`forest_plot`)
7. **Per-figure column widths** so each figure reads at its natural density rather
   than all being stretched to full width. (`narrative.figure_scale`, `pdf._figure_block`)
8. **No orphaned headings or split figures** — keep-with-next binds a heading + rule
   + first paragraph, and each figure+caption, into one block. (`pdf.py` KeepTogether)
9. **Accurate "Page X of Y"** via a two-pass numbered canvas. (`pdf.NumberedCanvas`)
10. **Floats in citation order**, interleaved in text, not dumped at section end.
    (`narrative.float_order`)
11. **Alternating recto/verso running heads**, suppressed on the opener. (`pdf._Doc`)
12. **Risk-of-bias overall by worst-domain rule**, muted Cochrane colours + glyphs,
    inline key. (`figures.rob_traffic_light`, `_overall_rob`)
13. **N-discrepancy shown, not silently reconciled** — the verifiable arm-sum is
    used and the mismatch is logged. (`build.py`)
14. **Correct OR-vs-RR transform** for the L'Abbé implied-risk curve. (`labbe_plot`)
15. **Dual τ² estimators reported** (REML primary, DL cross-check) in the
    verification log. (`stats.verify_against_dashboard`)

---

## 7. Per-paper inputs (what varies when batching)

(`build.build_from_dashboard` keyword arguments)

Only metadata varies between papers; everything quantitative is derived from the
dashboard:

- `title`, `authors_line`, `affiliations`, `meta_lines`, `keywords`;
- `favours=(left_label, right_label)` — the forest direction labels;
- `headline` — an **optional truthful** one-line takeaway for the forest
  annotation (if omitted, a factual one is generated from the pooled estimate);
- `journal`, `year`; `strict` (default `True` — the verification gate).

---

## 8. Known limitations (truth-first)

- **Fonts are Windows paths.** `style.py` registers Palatino and Segoe UI from
  `C:\Windows\Fonts`. On a machine without those fonts, matplotlib falls back to
  DejaVu and reportlab silently skips the missing faces, so the *typography* will
  not match the standard even though the build still completes. Porting the
  standard off Windows means supplying equivalent serif/sans faces and updating
  `WINFONTS` / `_RL_FONTS`.
- **Approximate quantiles.** The t-quantile is a Cornish–Fisher expansion and the
  normal quantile is Acklam's rational approximation; both are well within the
  verification tolerances for typical k but are not exact special-function values.
- **REML τ²** is a fixed-point iteration (floored at 0), cross-checked against DL.
- The **GRADE certainty** rating is intentionally **not** produced here; it lives
  in the interactive dashboard.

---

## 9. File-by-file map

| Module | Role |
|---|---|
| `metapaper/style.py` | design system: palette, type pairing, font registration (matplotlib + reportlab), `set_brand` |
| `metapaper/extract.py` | parse a dashboard repo → studies, published numbers, RoB, E156 narrative, metadata; fetch PubMed citations |
| `metapaper/stats.py` | independent meta-analysis recompute (REML + DL, Q/I²/PI, leave-one-out, cumulative, L'Abbé points) **and the verification gate** |
| `metapaper/figures.py` | the figure catalogue (forest, funnel, L'Abbé, leave-one-out, cumulative, RoB) — 600-dpi PNG + vector PDF |
| `metapaper/narrative.py` | `compose()` — decides supported figures, truthful annotations, captions, sections, tables, the figure inventory, journal identity |
| `metapaper/pdf.py` | reportlab Platypus → the premium document (letterhead, deck, pull-quote, booktabs tables, running heads, Page X of Y, cite block, OA marker) |
| `metapaper/ojs.py` | turn a real OJS / OAI-PMH record into a branded spec (per-journal identity, verbatim metadata) |
| `metapaper/build.py` | `build_from_dashboard(...)` — the one reusable entry point |
| `batch.py` | batch dashboard-backed papers (clone + verified build + MANIFEST) |
| `batch/build_all.py`, `batch/fetch_ojs.py` | fetch real OAI metadata for all five journals and typeset every published article |
| `tests/test_metapaper.py` | 15 tests: recompute-matches-dashboard (both shapes), estimator agreement, **no-fabrication guarantees**, figure-support decisions |
