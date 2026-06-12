"""
Batch-generate a world-class branded PDF for every published article across all
five journals, from the real OAI metadata fetched by fetch_ojs.py.

Output:  batch/output/<Journal>/<artid>-<slug>.pdf
Manifest: batch/output/MANIFEST.json
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from metapaper import ojs, pdf, style  # noqa: E402

HERE = Path(__file__).resolve().parent
OAI = HERE / "oai"
OUT = HERE / "output"
JOURNALS = ["journal", "insight", "gnosis", "sapience", "Hikmah"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []
    per_journal = {}
    fig_count = text_count = fail_count = 0

    for jkey in JOURNALS:
        recs_path = OAI / f"{jkey}.records.json"
        if not recs_path.exists():
            continue
        recs = json.loads(recs_path.read_text(encoding="utf-8"))
        ident = ojs.IDENTITY[jkey]
        jdir = OUT / ident["name"].replace("ē", "e")
        jdir.mkdir(parents=True, exist_ok=True)
        per_journal[ident["name"]] = {"count": 0, "with_figures": 0,
                                      "text_only": 0, "failed": 0}

        for rec in recs:
            art_no = ""
            mm = re.search(r"/article/view/(\d+)", " ".join(rec.get("identifiers", [])))
            if mm:
                art_no = mm.group(1)
            entry = {"journal": ident["name"], "journal_key": jkey,
                     "submission_id": art_no, "oai_id": rec.get("oai_id", ""),
                     "title": ojs._dedupe_title(rec.get("title", "")),
                     "dashboard": None, "figures_generated": [], "figures_skipped": [],
                     "warnings": [], "status": "ok"}
            # record any external dashboard/data link the paper itself references
            blob = " ".join(rec.get("identifiers", []) + rec.get("relations", [])
                            + rec.get("subjects", []) + [rec.get("description", "")])
            ext = [u for u in re.findall(r"https?://[^\s\"<>\)]+", blob)
                   if "synthesis-medicine.org" not in u]
            if ext:
                entry["dashboard"] = ext[:3]
                entry["warnings"].append(
                    "references an external resource (" + ext[0] + ") but it is not a "
                    "parseable per-study meta-analytic dataset; no figures fabricated")
            try:
                spec = ojs.record_to_spec(rec, jkey)
                # per-journal brand colour
                style.set_brand(*spec["_colour"])

                art_id = ""
                m = re.search(r"/article/view/(\d+)", " ".join(rec.get("identifiers", [])))
                if m:
                    art_id = m.group(1)
                slug = ojs.slugify(re.split(r"[:—]", rec.get("title", "article"))[0])
                fname = (f"{art_id}-" if art_id else "") + slug + ".pdf"
                out_pdf = jdir / fname

                # data-integrity checks (truthful flags)
                if not rec.get("description", "").strip():
                    entry["warnings"].append("no abstract text in record")
                if not rec.get("creators"):
                    entry["warnings"].append("no authors listed in record")
                if not spec["_structured"]:
                    entry["figures_skipped"].append(
                        "all meta-analytic figures — no per-study dataset accessible "
                        "(article is text/abstract-only; no figures fabricated)")
                else:
                    entry["figures_skipped"].append(
                        "forest/funnel/etc. — structured abstract only; underlying "
                        "per-study 2×2 data not accessible to render figures truthfully")

                pdf.build_pdf(spec, {}, str(out_pdf))
                entry["status"] = "ok"
                entry["output_pdf"] = str(out_pdf.relative_to(HERE))
                entry["text_only"] = True
                text_count += 1
                per_journal[ident["name"]]["text_only"] += 1
            except Exception as e:  # noqa: BLE001
                entry["status"] = "failed"
                entry["error"] = f"{type(e).__name__}: {e}"
                fail_count += 1
                per_journal[ident["name"]]["failed"] += 1
            per_journal[ident["name"]]["count"] += 1
            manifest.append(entry)

    (OUT / "MANIFEST.json").write_text(
        json.dumps({"per_journal": per_journal,
                    "totals": {"papers": len(manifest), "with_figures": fig_count,
                               "text_only": text_count, "failed": fail_count},
                    "articles": manifest}, indent=2, ensure_ascii=False),
        encoding="utf-8")

    print("=== per journal ===")
    for j, v in per_journal.items():
        print(f"  {j:12s} total={v['count']:3d}  text_only={v['text_only']:3d}  "
              f"with_figures={v['with_figures']:3d}  failed={v['failed']}")
    print(f"\nTOTAL papers={len(manifest)}  text_only={text_count}  "
          f"with_figures={fig_count}  failed={fail_count}")
    print(f"Output: {OUT}")
    print(f"Manifest: {OUT / 'MANIFEST.json'}")


if __name__ == "__main__":
    main()
