# Data sources & provenance — Biologics / exacerbation rate / severe asthma

All effect estimates are the published **annualized exacerbation rate ratios vs
placebo** from each trial's primary report (Europe PMC) and/or its
ClinicalTrials.gov results record. **No values are fabricated.**

| Trial | NCT | PMID | Rate ratio (95% CI) | Source of the ratio |
|---|---|---|---|---|
| EXTRA (omalizumab) | NCT00314574 | 21536936 | 0.75 (0.61–0.92) | Reported incidence rate ratio (25% reduction), Ann Intern Med 2011 |
| MENSA (mepolizumab 100 mg SC) | NCT01691521 | 25199059 | 0.47 (0.35–0.63) | From reported 53% reduction (95% CI 37–65%), NEJM 2014 |
| SIROCCO (benralizumab Q8W, eos ≥300) | NCT01928771 | 27609408 | 0.49 (0.37–0.64) | Reported annual exacerbation rate ratio, Lancet 2016 |
| Reslizumab Study 3082 (3 mg/kg, eos ≥400) | NCT01287039 | 25736990 | 0.50 (0.37–0.67) | Reported rate ratio, Study 1, Lancet Respir Med 2015 |
| QUEST (dupilumab 200 mg) | NCT02414854 | 29782217 | 0.523 (0.413–0.662) | Reported relative risk (neg-binomial), ITT, CT.gov results / NEJM 2018 |
| NAVIGATOR (tezepelumab 210 mg) | NCT03347279 | 33979488 | 0.44 (0.37–0.53) | Reported annualized rate ratio, NEJM 2021 |

Retrieved 2026-06-08 from the Europe PMC REST API (abstracts) and the
ClinicalTrials.gov v2 API (QUEST relative-risk record, arm sizes). Where a trial
reported a percentage reduction with a confidence interval (MENSA), the rate ratio
and CI were back-transformed as RR = 1 − reduction.

## Pooled estimate (independent hand-check)
Generic inverse-variance, log-rate-ratio, random-effects:
- Pooled rate ratio = **0.52 (95% CI 0.44 – 0.62)** (≈48% reduction)
- Q(5) = 16.2 (p = 0.007) → I² ≈ 69%; τ² ≈ 0.03 (REML)
- 95% prediction interval = 0.32 – 0.85

External benchmark (real published pooled analysis, shown for context only):
benralizumab SIROCCO + CALIMA pooled rate ratio 0.64 (0.55–0.75), Bleecker 2018,
*Lancet Respir Med* 6:51–64, PMID 28919200.
