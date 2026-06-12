"""
Second proof-of-batch build: asthma-biologics (EFFECT data shape, rate ratio,
heterogeneous I2=69%). Same generator, different data shape -> the figure set
auto-adapts (no L'Abbe, since there are no per-arm counts).
"""
import json
import sys

from metapaper.build import build_from_dashboard

res = build_from_dashboard(
    "dashboards/rapidmeta-asthma-biologics", "output",
    affiliations=["<super>1</super> Department of Cardiology, Royal Free London "
                  "NHS Foundation Trust, London, United Kingdom"],
    meta_lines=[
        "Correspondence&nbsp;&nbsp;Dr Mahmood Ahmad &lt;mahmood726@gmail.com&gt; · GMC 6071047",
        "Competing interests&nbsp;&nbsp;The author serves on the editorial board of "
        "Synthēsis; this manuscript was handled independently.",
    ],
    title="Add-on biologics for severe-asthma exacerbations",
    keywords="severe asthma; biologics; exacerbations; rate ratio; meta-analysis; "
             "living evidence synthesis",
    # Fewer exacerbations is the benefit: rate ratio < 1 favours the biologic (LEFT).
    favours=("Favours biologic", "Favours placebo"),
    headline=("Pooled rate ratio 0.52 (95% CI 0.44 to 0.62): add-on biologics roughly "
              "halved severe exacerbations versus placebo, though trials varied "
              "(I² = 69%)."),
)
print("=== VERIFICATION ===")
print("\n".join(res["verification"]))
print("\n=== RESULT ===")
print(json.dumps({k: v for k, v in res.items() if k != "verification"}, indent=2))
sys.exit(0 if res["status"] == "ok" else 1)
