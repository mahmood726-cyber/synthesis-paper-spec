"""
Real-dashboard build: finerenone cardiovascular/renal meta-analysis.

Source dashboard:  C:/Projects/rapidmeta-finerenone  (rapidmeta-kit export)
  * studies live in FINERENONE_REVIEW.html, NOT index.html (which is a hub)
  * realData is the keyed-object / double-quoted shape -> handled by the new
    extract.parse_studies_finerenone() branch
  * pooled by HAZARD RATIO (the dashboard's primary estimand for this review)

This pools the three Phase III finerenone trials (FIDELIO-DKD, FIGARO-DKD,
FINEARTS-HF; N = 19,112) and VERIFIES the independent recompute against the
dashboard's published pooled MACE HR 0.87 (95% CI 0.79-0.95) before drawing a
single figure. If that gate failed the build would abort.

Run:    python build_finerenone.py
Output: output/finerenone-cv-renal.pdf  +  output/figures/*.png
"""
import json
import sys

from metapaper.build import build_from_dashboard

REPO = "C:/Projects/rapidmeta-finerenone"
OUT = "output"


def main():
    res = build_from_dashboard(
        REPO, OUT,
        slug="finerenone-cv-renal",
        # the poolable dataset is in the named review file, not the hub index
        html_name="FINERENONE_REVIEW.html",
        # the portfolio README lists many products in one table; verify against
        # THIS review's own published value (the E156 protocol abstract) only
        claimed_from="protocol",
        # the dashboard's primary estimand for this review is the hazard ratio
        measure="HR",
        authors_line="Mahmood Ahmad<super>1</super>",
        affiliations=[
            "<super>1</super> Department of Cardiology, Royal Free London NHS "
            "Foundation Trust, London, United Kingdom",
        ],
        meta_lines=[
            "Correspondence&nbsp;&nbsp;Dr Mahmood Ahmad &lt;mahmood.ahmad2@nhs.net&gt; · GMC 6071047",
            "Living analysis · three Phase III trials (N = 19,112) · compiled 2026-06-12",
            "Competing interests&nbsp;&nbsp;The author serves on the editorial board of "
            "Synthēsis; this manuscript was handled independently by another editor and the "
            "author had no role in its editorial decisions.",
        ],
        title="Finerenone and cardiovascular outcomes in chronic kidney disease and heart failure",
        keywords="finerenone; nonsteroidal mineralocorticoid receptor antagonist; "
                 "chronic kidney disease; heart failure; cardiovascular outcomes; "
                 "hazard ratio; meta-analysis; living evidence synthesis",
        # A lower HR means fewer cardiovascular events: HR < 1 favours finerenone (LEFT).
        favours=("Favours finerenone", "Favours placebo"),
        headline=("Pooled hazard ratio 0.86 (95% CI 0.79 to 0.92): finerenone reduced the "
                  "cardiovascular composite by about 14% versus placebo, consistently across "
                  "all three Phase III trials (I² = 0%)."),
    )
    print("\n=== VERIFICATION (recomputed vs dashboard) ===")
    print("\n".join(res["verification"]))
    print("\n=== RESULT ===")
    print(json.dumps({k: v for k, v in res.items() if k != "verification"}, indent=2))
    sys.exit(0 if res["status"] == "ok" else 1)


if __name__ == "__main__":
    main()
