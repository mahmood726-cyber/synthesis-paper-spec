"""
Reference enrichment: rebuild specific galleys with VERIFIED trial/article
references, then update the manifest. Two truthful sources of trial refs:

  * a dashboard dir   -> real per-study PMIDs -> PubMed esummary -> Vancouver
  * an explicit list  -> verified citation strings supplied by the caller
                         (each already checked against PubMed/CrossRef/registry)

Usage (programmatic): see enrich_one / run_overrides.
The overrides file refpass/overrides.json maps "jkey:art" to either
  {"dashboard": "<dir>"} or {"refs": ["<verified citation>", ...], "note": "..."}.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from metapaper import extract, ojs  # noqa: E402
from refpass import build_galley as bg  # noqa: E402
from refpass.run_refpass import (FIGS, GALLEYS, OAI, JOURNALS,  # noqa: E402
                                 load_manifest, save_manifest)

OVERRIDES = HERE / "overrides.json"


def dashboard_refs(dashboard_dir: str) -> list[str]:
    b = extract.load_dashboard(dashboard_dir)
    pmids = [s["pmid"] for s in sorted(b["studies"], key=lambda x: x.get("year") or 0)
             if s.get("pmid")]
    cache = str(Path(dashboard_dir) / ".citations.json")
    cits = extract.fetch_citations(pmids, cache_path=cache)
    return [extract.format_citation(cits[p], p) for p in pmids if p in cits]


def _find_record(jkey: str, art: str) -> dict | None:
    recs = json.loads((OAI / f"{jkey}.records.json").read_text(encoding="utf-8"))
    for r in recs:
        if re.search(rf"/article/view/{art}\b", " ".join(r.get("identifiers", []))):
            return r
    return None


def enrich_one(mkey: str, spec_over: dict, man: dict) -> dict:
    jkey, art = mkey.split(":")
    rec = _find_record(jkey, art)
    if rec is None:
        raise ValueError(f"record not found for {mkey}")
    if "dashboard" in spec_over:
        trial_refs = dashboard_refs(spec_over["dashboard"])
    else:
        trial_refs = list(spec_over.get("refs", []))
    ident = ojs.IDENTITY[jkey]
    jdir = GALLEYS / ident["name"].replace("ē", "e")
    jdir.mkdir(parents=True, exist_ok=True)
    entry = bg.build_one(rec, jkey, jdir, FIGS, trial_refs=trial_refs)
    entry["status"] = "ok"
    entry["enrichment"] = {k: v for k, v in spec_over.items() if k != "refs"}
    if spec_over.get("note"):
        entry["enrichment_note"] = spec_over["note"]
    man["entries"][mkey] = entry
    save_manifest(man)
    return entry


def run_overrides(only: list[str] | None = None):
    if not OVERRIDES.exists():
        print("no overrides.json")
        return
    over = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    man = load_manifest()
    for mkey, spec_over in over.items():
        if only and mkey not in only:
            continue
        try:
            e = enrich_one(mkey, spec_over, man)
            print(f"[OK ] {mkey:14} trial_refs={e['trial_refs_added']} "
                  f"total_refs={e['n_references']} met={e['standard_met']}")
        except Exception as ex:  # noqa: BLE001
            print(f"[ERR] {mkey}: {type(ex).__name__}: {ex}")
    s = man["summary"]
    print(f"\n=== met {s['standard_met']}/88 | >=2 refs {s['with_2plus_refs']} | "
          f"trial-refs total {s['trial_refs_added_total']} ===")


if __name__ == "__main__":
    only = sys.argv[1:] or None
    run_overrides(only)
