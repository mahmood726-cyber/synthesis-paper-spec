"""
Build the SAMPLE journal-article PDF from the JAK-RA RapidMeta dashboard.

Run:  python build_sample.py
Output: output/rapidmeta-jak-ra.pdf  +  output/figures/*.png (+ .pdf vector masters)
"""
import json
import sys

from metapaper.build import build_from_dashboard

REPO = "dashboards/rapidmeta-jak-ra"
OUT = "output"


def main():
    res = build_from_dashboard(
        REPO, OUT,
        authors_line="Mahmood Ahmad<super>1</super>",
        affiliations=[
            "<super>1</super> Department of Cardiology, Royal Free London NHS "
            "Foundation Trust, London, United Kingdom",
        ],
        meta_lines=[
            "Correspondence&nbsp;&nbsp;Dr Mahmood Ahmad &lt;mahmood726@gmail.com&gt; · GMC 6071047",
            "Living analysis · dashboard built 2026-06-08 · compiled 2026-06-12",
            "Competing interests&nbsp;&nbsp;The author serves on the editorial board of "
            "Synthēsis; this manuscript was handled independently and the author had no role "
            "in its editorial decisions.",
        ],
        title="JAK inhibitors for ACR20 response in rheumatoid arthritis",
        keywords="rheumatoid arthritis; Janus kinase inhibitors; ACR20; "
                 "meta-analysis; living evidence synthesis; odds ratio",
        # ACR20 is a benefit outcome (higher OR = more response): OR>1 favours treatment.
        favours=("Favours placebo", "Favours treatment"),
        headline=("Pooled odds ratio 3.40 (95% CI 2.89 to 3.99): an ACR20 response was "
                  "about 3.4 times more likely with an oral JAK inhibitor than with "
                  "placebo, consistently across all four trials."),
    )
    print("\n=== VERIFICATION (recomputed vs dashboard) ===")
    print("\n".join(res["verification"]))
    print("\n=== RESULT ===")
    print(json.dumps({k: v for k, v in res.items() if k != "verification"}, indent=2))
    sys.exit(0 if res["status"] == "ok" else 1)


if __name__ == "__main__":
    main()
