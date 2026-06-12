"""
Batch builder for dashboard-backed papers.

Usage:
  python batch.py --clone rapidmeta-jak-ra rapidmeta-asthma-biologics ...
  python batch.py dashboards/rapidmeta-jak-ra dashboards/rapidmeta-asthma-biologics

For each dashboard it runs the verified build and writes output/MANIFEST.json
with the per-paper verification status. Papers whose recompute does NOT match
the dashboard are reported as FAILED and produce no PDF (truth-first gate).

This is the entry point for "batch the rest" once the sample look is approved.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from metapaper.build import build_from_dashboard

GH = r"C:\Program Files\GitHub CLI\gh.exe"
GH_USER = "mahmood726-cyber"
DASH_DIR = Path("dashboards")


def clone(slug: str) -> str:
    dest = DASH_DIR / slug
    if not dest.exists():
        DASH_DIR.mkdir(exist_ok=True)
        subprocess.run([GH, "repo", "clone", f"{GH_USER}/{slug}", str(dest)],
                       check=True)
    return str(dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repos", nargs="*", help="dashboard repo directories")
    ap.add_argument("--clone", nargs="*", default=[],
                    help="GitHub slugs to clone under dashboards/ then build")
    ap.add_argument("--out", default="output")
    ap.add_argument("--no-strict", action="store_true",
                    help="render even if verification fails (NOT recommended)")
    args = ap.parse_args()

    repos = list(args.repos) + [clone(s) for s in args.clone]
    if not repos:
        ap.error("give at least one repo dir or --clone <slug>")

    manifest = []
    for repo in repos:
        slug = Path(repo).name
        print(f"\n=== {slug} ===")
        try:
            res = build_from_dashboard(repo, args.out, strict=not args.no_strict)
            ok = res["status"] == "ok"
            fails = [l for l in res.get("verification", []) if "FAIL" in l]
            warns = [l for l in res.get("verification", []) if "WARN" in l]
            print(f"  status={res['status']}  pdf={res.get('pdf')}  "
                  f"citations={res.get('citations_found')}")
            for w in warns:
                print(" ", w.strip())
            manifest.append({"slug": slug, "status": res["status"],
                             "pdf": res.get("pdf"), "pooled": res.get("pooled"),
                             "text_only": res.get("text_only"),
                             "fails": fails, "warns": warns,
                             "n_discrepancy": res.get("n_discrepancy")})
        except Exception as e:  # noqa: BLE001
            print(f"  ERROR: {e}")
            manifest.append({"slug": slug, "status": "error", "error": str(e)})

    Path(args.out).mkdir(parents=True, exist_ok=True)
    mpath = Path(args.out) / "MANIFEST.json"
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    ok = sum(1 for m in manifest if m["status"] == "ok")
    print(f"\nBuilt {ok}/{len(manifest)} OK. Manifest: {mpath}")
    sys.exit(0 if ok == len(manifest) else 1)


if __name__ == "__main__":
    main()
