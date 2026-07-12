"""
Resumable, checkpointing driver for the every-paper-standard galley pass.

Iterates every OJS published-article record, (re)builds its galley with the
standard elements, stages the PDF under outputs/synthesis-refpass/galleys/, and
rewrites manifest.json AFTER EACH PAPER so an interruption never loses progress.

Usage:
  python refpass/run_refpass.py                # process all not-yet-done papers
  python refpass/run_refpass.py --limit 10     # next 10 undone (one batch)
  python refpass/run_refpass.py --journal journal
  python refpass/run_refpass.py --arts 3,39,105 --force
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from metapaper import ojs  # noqa: E402
from refpass import build_galley as bg  # noqa: E402

OAI = ROOT / "batch" / "oai"
STAGE = Path("C:/Users/mahmo/outputs/synthesis-refpass")
GALLEYS = STAGE / "galleys"
FIGS = STAGE / "figures"
MANIFEST = STAGE / "manifest.json"
JOURNALS = ["journal", "insight", "gnosis", "sapience", "Hikmah"]


def load_records():
    out = []
    for jkey in JOURNALS:
        p = OAI / f"{jkey}.records.json"
        if not p.exists():
            continue
        for rec in json.loads(p.read_text(encoding="utf-8")):
            art = ""
            for u in rec.get("identifiers", []):
                m = re.search(r"/article/view/(\d+)", u)
                if m:
                    art = m.group(1)
                    break
            out.append((jkey, art, rec))
    return out


def load_manifest():
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"entries": {}}


def save_manifest(man):
    entries = list(man["entries"].values())
    met = sum(1 for e in entries if e.get("standard_met"))
    flagged = [f"{e['journal_key']}#{e['article_id']}" for e in entries
               if not e.get("standard_met")]
    man["summary"] = {
        "total_built": len(entries),
        "standard_met": met,
        "below_standard": len(entries) - met,
        "with_table": sum(1 for e in entries if e.get("has_table")),
        "with_infographic": sum(1 for e in entries if e.get("has_infographic")),
        "with_2plus_refs": sum(1 for e in entries if e.get("n_references", 0) >= 2),
        "trial_refs_added_total": sum(e.get("trial_refs_added", 0) for e in entries),
        "below_standard_ids": flagged,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="max papers to process this run")
    ap.add_argument("--journal", default="", help="restrict to one journal key")
    ap.add_argument("--arts", default="", help="comma list of article ids to (re)build")
    ap.add_argument("--force", action="store_true", help="rebuild even if already done")
    args = ap.parse_args()

    GALLEYS.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)
    man = load_manifest()
    arts_filter = {a.strip() for a in args.arts.split(",") if a.strip()}

    records = load_records()
    done = 0
    for jkey, art, rec in records:
        if args.journal and jkey != args.journal:
            continue
        if arts_filter and art not in arts_filter:
            continue
        mkey = f"{jkey}:{art}"
        if not args.force and mkey in man["entries"] and Path(
                man["entries"][mkey].get("pdf", "x")).exists():
            continue
        ident = ojs.IDENTITY[jkey]
        jdir = GALLEYS / ident["name"].replace("ē", "e")
        jdir.mkdir(parents=True, exist_ok=True)
        try:
            entry = bg.build_one(rec, jkey, jdir, FIGS)
            entry["status"] = "ok"
        except Exception as e:  # noqa: BLE001
            entry = {"journal_key": jkey, "article_id": art,
                     "title": ojs._dedupe_title(rec.get("title", "")),
                     "status": "error", "error": f"{type(e).__name__}: {e}",
                     "trace": traceback.format_exc()[-800:], "standard_met": False}
        man["entries"][mkey] = entry
        save_manifest(man)  # checkpoint after EVERY paper
        flag = "OK " if entry.get("standard_met") else "FLAG"
        print(f"[{flag}] {jkey:8} #{art:5} t={entry.get('has_table')} "
              f"i={entry.get('has_infographic')} refs={entry.get('n_references')}"
              f"({entry.get('reference_status')}) {entry.get('type','')}")
        done += 1
        if args.limit and done >= args.limit:
            break

    s = man["summary"]
    print(f"\n=== checkpoint: built {s['total_built']}/88 | met {s['standard_met']} | "
          f"below {s['below_standard']} | tables {s['with_table']} | "
          f"infographics {s['with_infographic']} | >=2 refs {s['with_2plus_refs']} ===")
    print(f"Manifest: {MANIFEST}")


if __name__ == "__main__":
    main()
