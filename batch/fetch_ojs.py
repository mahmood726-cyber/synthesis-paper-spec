"""
Acquire REAL published-article metadata from the synthesis-medicine.org OJS
instance via OAI-PMH (public Dublin Core), for all five journals, plus each
journal's real theme colour. No data is invented.
"""
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

BASE = "https://synthesis-medicine.org/index.php"
JOURNALS = ["journal", "insight", "gnosis", "sapience", "Hikmah"]
OUT = Path("batch")
NS = {"oai": "http://www.openarchives.org/OAI/2.0/",
      "dc": "http://purl.org/dc/elements/1.1/",
      "oai_dc": "http://www.openarchives.org/OAI/2.0/oai_dc/"}


def _get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "metapaper-batch/1.0 (mahmood726@gmail.com)"})
            return urllib.request.urlopen(req, timeout=45).read()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


def fetch_records(journal):
    records = []
    token = None
    while True:
        if token:
            url = f"{BASE}/{journal}/oai?verb=ListRecords&resumptionToken={urllib.request.quote(token)}"
        else:
            url = f"{BASE}/{journal}/oai?verb=ListRecords&metadataPrefix=oai_dc"
        raw = _get(url)
        root = ET.fromstring(raw)
        # error?
        err = root.find("oai:error", NS)
        if err is not None and err.get("code") == "noRecordsMatch":
            break
        for rec in root.findall(".//oai:record", NS):
            header = rec.find("oai:header", NS)
            ident = header.findtext("oai:identifier", default="", namespaces=NS)
            status = header.get("status", "")
            if status == "deleted":
                continue
            md = rec.find(".//oai_dc:dc", NS)
            if md is None:
                continue
            def all_(tag):
                return [e.text.strip() for e in md.findall(f"dc:{tag}", NS)
                        if e.text and e.text.strip()]
            records.append({
                "oai_id": ident,
                "setSpec": [e.text for e in header.findall("oai:setSpec", NS)],
                "title": (all_("title") or [""])[0],
                "creators": all_("creator"),
                "subjects": all_("subject"),
                "description": (all_("description") or [""])[0],
                "publisher": (all_("publisher") or [""])[0],
                "date": (all_("date") or [""])[0],
                "types": all_("type"),
                "identifiers": all_("identifier"),
                "source": (all_("source") or [""])[0],
                "language": (all_("language") or [""])[0],
                "relations": all_("relation"),
                "rights": all_("rights"),
            })
        rt = root.find(".//oai:resumptionToken", NS)
        token = rt.text.strip() if (rt is not None and rt.text and rt.text.strip()) else None
        if not token:
            break
        time.sleep(0.4)
    return records


def theme_colour(journal):
    """Dominant non-neutral hex in the journal's OJS stylesheet."""
    try:
        css = _get(f"{BASE}/{journal}/$$$call$$$/page/page/css?name=stylesheet").decode(
            "utf-8", "replace")
    except Exception:
        return None
    hexes = re.findall(r"#([0-9a-fA-F]{6})", css)
    neutral = {"ffffff", "000000", "757575", "f7f7f7", "f5f5f5", "eeeeee",
               "cccccc", "dddddd", "333333", "222222", "fafafa", "e5e5e5"}
    c = Counter(h.lower() for h in hexes if h.lower() not in neutral)
    return ["#" + h for h, _ in c.most_common(6)]


def main():
    (OUT / "oai").mkdir(parents=True, exist_ok=True)
    summary = {}
    for j in JOURNALS:
        recs = fetch_records(j)
        (OUT / "oai" / f"{j}.records.json").write_text(
            json.dumps(recs, indent=2, ensure_ascii=False), encoding="utf-8")
        cols = theme_colour(j)
        summary[j] = {"count": len(recs), "theme_colours": cols}
        print(f"{j:10s}  records={len(recs):3d}  colours={cols}")
    (OUT / "ojs_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print("total", sum(v["count"] for v in summary.values()))


if __name__ == "__main__":
    main()
