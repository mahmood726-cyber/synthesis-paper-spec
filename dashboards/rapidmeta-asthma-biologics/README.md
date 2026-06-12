# RapidMeta — Biologics for Severe Asthma (Exacerbation Reduction)

**Living meta-analysis (RapidMeta dashboard).** A self-contained, offline-capable
interactive meta-analysis workbench: protocol, screening, editable extraction,
risk-of-bias, live re-pooling, a multi-panel statistics suite, GRADE, and PRISMA —
all client-side.

▶ **Live dashboard:** https://mahmood726-cyber.github.io/rapidmeta-asthma-biologics/

## Question
In adults/adolescents with severe, uncontrolled asthma on inhaled corticosteroids
plus a long-acting β₂-agonist, how much do add-on **biologics** reduce the
**annualized rate of asthma exacerbations** versus **placebo**, pooled across
pivotal phase-3 RCTs?

## Pooled result (random-effects, rate ratio)
| Metric | Value |
|---|---|
| **Pooled rate ratio (biologic vs placebo)** | **0.52 (95% CI 0.44 – 0.62)** |
| Relative exacerbation reduction | ≈ 48% |
| Heterogeneity I² | 69% (Q(5) = 16.2, p = 0.007) |
| τ² | 0.028 |
| 95% prediction interval | 0.32 – 0.85 |
| HKSJ-adjusted 95% CI | 0.42 – 0.65 |
| Trials (k) | 6 |

Interpretation: add-on biologics reduce annualized exacerbations by roughly **half**
(pooled rate ratio 0.52). Moderate-to-substantial heterogeneity (I² = 69%) reflects
real differences in mechanism, target population, and eosinophil thresholds; even
so, the entire 95% **prediction interval** (0.32–0.85) lies below 1, i.e. benefit is
expected for a new trial in this class.

## Trials included (real, published rate ratios)
Each row is one pivotal phase-3 trial per biologic; the effect is the
**annualized exacerbation rate ratio vs placebo** as published (negative-binomial
model). See [`DATA_SOURCES.md`](DATA_SOURCES.md) for the audit trail.

| Trial | NCT | Biologic (target) | Year | Rate ratio (95% CI) | n vs placebo |
|---|---|---|---|---|---|
| EXTRA | NCT00314574 | Omalizumab (anti-IgE) | 2011 | 0.75 (0.61–0.92) | 427 / 423 |
| MENSA | NCT01691521 | Mepolizumab 100 mg SC (anti-IL5) | 2014 | 0.47 (0.35–0.63) | 194 / 191 |
| SIROCCO | NCT01928771 | Benralizumab 30 mg Q8W (anti-IL5R, eos ≥300) | 2016 | 0.49 (0.37–0.64) | 267 / 267 |
| Reslizumab 3082 | NCT01287039 | Reslizumab 3 mg/kg (anti-IL5, eos ≥400) | 2015 | 0.50 (0.37–0.67) | 245 / 244 |
| QUEST | NCT02414854 | Dupilumab 200 mg (anti-IL4R) | 2018 | 0.52 (0.41–0.66) | 631 / 317 |
| NAVIGATOR | NCT03347279 | Tezepelumab 210 mg (anti-TSLP) | 2021 | 0.44 (0.37–0.53) | 529 / 532 |

## Methods note
- Effect measure: **annualized exacerbation rate ratio** (incidence-rate ratio),
  pooled by generic **inverse-variance random-effects (REML)** on the log scale
  (the dashboard's published-ratio pooling path).
- Reported: I², Cochran's Q, τ², Hartung–Knapp–Sidik–Jonkman adjusted CI, and a
  *t*-based 95% prediction interval (Cochrane Handbook v6.5).
- Each trial is pooled at its **published primary endpoint and licensed dose**;
  populations differ (allergic vs eosinophilic vs broad), which the dashboard
  surfaces via subgroup/meta-regression and is the main source of the I² = 69%.
- External benchmark shown for context: benralizumab SIROCCO+CALIMA pooled
  rate ratio 0.64 (0.55–0.75) (Bleecker 2018, *Lancet Respir Med*; PMID 28919200).

## Reproducibility
Built with the open [rapidmeta-kit](https://github.com/mahmood726-cyber/rapidmeta-kit)
generator from a ~40-line JSON config. The pooled estimate was reproduced
independently by hand (log-rate-ratio inverse-variance; Q = 16.2, I² = 69%) and
matches the in-browser engine.

*Author: Dr Mahmood Ahmad. Not medical advice; for research/educational use.*
