"""
Extract REAL data from a cloned RapidMeta dashboard repository.

Sources, in order of authority:
  * index.html embedded study array  -> the raw 2x2 counts (tE,tN,cE,cN), PMIDs
  * DATA_SOURCES.md / README.md       -> the dashboard's PUBLISHED pooled numbers
                                         (used only to CROSS-CHECK our recompute)
  * E156-PROTOCOL.md                  -> the author's 7-sentence narrative (S1-S7)

Nothing here invents data. If a field is absent we leave it absent.
"""
from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path


# --------------------------------------------------------------------------
# study array in index.html
# --------------------------------------------------------------------------

def _field_int(block: str, key: str):
    m = re.search(rf"\b{key}:\s*(-?\d+)\b", block)
    return int(m.group(1)) if m else None


def _field_float(block: str, key: str):
    # Accept leading-dot JS floats (e.g. publishedHR:.86) as well as 0.86 / 86.
    m = re.search(rf"\b{key}:\s*(-?(?:\d+\.?\d*|\.\d+))", block)
    return float(m.group(1)) if m else None


def _field_str(block: str, key: str):
    m = re.search(rf"\b{key}:\s*'([^']*)'", block)
    return m.group(1).strip() if m else ""


def parse_studies(html: str) -> list[dict]:
    """Pull per-study records from the embedded JS study array.

    Two real data shapes are supported (a dashboard uses one or the other):
      * COUNT shape (e.g. JAK-RA): tE/tN/cE/cN integer 2x2 counts.
      * EFFECT shape (e.g. asthma): tE/cE null, but a pre-computed per-trial
        effect with CI in publishedHR/hrLCI/hrUCI (a generic effect container,
        not necessarily a hazard ratio -- see the dashboard's effect measure).

    A record is kept only if it is a real study (has a PMID *and* either valid
    counts or a valid effect+CI). UI/control entries are skipped.

    The original RapidMeta export (JAK-RA, asthma) uses a flat JS array with
    single-quoted string fields ("name: '...'"). The newer rapidmeta-kit /
    finerenone export uses a *keyed object* ("realData:{NCT...:{name:\"...\"}}")
    with DOUBLE-quoted string fields. When the single-quote scan finds nothing,
    we fall through to the finerenone-shaped parser below. Both paths keep a
    record only if it carries a real PMID + usable data -- the truth-first
    verification gate downstream is identical for both.
    """
    studies = parse_studies_single_quoted(html)
    if studies:
        return studies
    return parse_studies_finerenone(html)


def parse_studies_single_quoted(html: str) -> list[dict]:
    """Original parser: flat array, single-quoted string fields (JAK-RA/asthma)."""
    studies = []
    # study objects begin "name: '...'" and carry a pmid -- scan each window
    starts = [m for m in re.finditer(r"name:\s*'([^']+)'", html)]
    seen = set()
    for i, m in enumerate(starts):
        name = m.group(1)
        end = starts[i + 1].start() if i + 1 < len(starts) else min(len(html), m.end() + 2000)
        block = html[m.start():end]
        pmid = _field_str(block, "pmid")
        if not pmid:
            continue  # not a real trial record

        tE, tN = _field_int(block, "tE"), _field_int(block, "tN")
        cE, cN = _field_int(block, "cE"), _field_int(block, "cN")
        eff = _field_float(block, "publishedHR")
        elci = _field_float(block, "hrLCI")
        euci = _field_float(block, "hrUCI")

        rec = {
            "name": name, "pmid": pmid,
            "year": _field_int(block, "year"),
            "group": _field_str(block, "group"),
        }
        has_counts = None not in (tE, tN, cE, cN) and tN and cN
        has_effect = None not in (eff, elci, euci) and eff and eff > 0 and elci > 0 and euci > eff

        # Prefer the published per-trial effect when present: that is the value
        # the dashboard pools, and it is correct for rate/hazard-ratio outcomes
        # where a 2x2 of patients cannot reproduce the reported ratio. Fall back
        # to the 2x2 counts only when no published effect is available.
        if has_effect:
            rec.update({"shape": "effect", "effect": eff, "elci": elci,
                        "euci": euci, "tN": tN, "cN": cN})
        elif has_counts:
            rec.update({"shape": "count", "tE": tE, "tN": tN, "cE": cE, "cN": cN})
        else:
            continue  # no usable real data -> skip, never invent

        rob = re.search(r"rob:\s*\[([^\]]*)\]", block)
        if rob:
            vals = re.findall(r"'([^']+)'", rob.group(1))
            if vals:
                rec["rob"] = vals

        key = (name, pmid)
        if key in seen:
            continue
        seen.add(key)
        studies.append(rec)
    return studies


# Double-quoted helpers for the rapidmeta-kit / finerenone export. The original
# helpers only match single-quoted string fields; ints/floats are quote-agnostic
# but a real trial name like "FIDELIO-DKD" is double-quoted there.
def _field_str_dq(block: str, key: str):
    m = re.search(rf'\b{key}:\s*"([^"]*)"', block)
    return m.group(1).strip() if m else ""


def parse_studies_finerenone(html: str) -> list[dict]:
    """Parser for the rapidmeta-kit / finerenone ``realData`` shape.

    Shape: ``realData:{NCT02540993:{name:"FIDELIO-DKD",pmid:"33264825",year:2020,
    tE:367,tN:2833,cE:420,cN:2841,publishedHR:.86,hrLCI:.75,hrUCI:.99,...}, ...}``

    Differences from the single-quoted array:
      * studies are a *keyed object* (``NCT...:{...}``), not a flat array;
      * string fields are DOUBLE-quoted (``name:"...","pmid:"..."``);
      * each top-level study carries BOTH a 2x2 (tE/tN/cE/cN) *and* the
        published per-trial effect (publishedHR/hrLCI/hrUCI).

    We anchor on the ``NCT\\d+:{name:"..."`` openers so we only ever read the
    top-level trial objects -- never the nested ``allOutcomes`` entries (which
    reuse tE/cE for secondary endpoints and would corrupt the pool). A record is
    kept only with a real PMID + usable data; nothing is invented. The shape
    classification (effect vs count) is identical to the single-quoted path, so
    the downstream recompute-vs-published verification gate is unchanged.
    """
    studies = []
    seen = set()
    starts = list(re.finditer(r'(NCT\d+):\{name:"([^"]+)"', html))
    for i, m in enumerate(starts):
        nct, name = m.group(1), m.group(2)
        # window ends at the next top-level NCT opener (keeps us out of nested
        # allOutcomes / sibling objects)
        end = starts[i + 1].start() if i + 1 < len(starts) else min(len(html), m.end() + 4000)
        block = html[m.start():end]
        # cut the window at the first nested allOutcomes array so secondary
        # endpoints in this same trial can never leak into the top-level counts
        ao = block.find("allOutcomes")
        head = block if ao < 0 else block[:ao]

        pmid = _field_str_dq(head, "pmid")
        if not pmid:
            continue  # not a real trial record

        tE, tN = _field_int(head, "tE"), _field_int(head, "tN")
        cE, cN = _field_int(head, "cE"), _field_int(head, "cN")
        eff = _field_float(head, "publishedHR")
        elci = _field_float(head, "hrLCI")
        euci = _field_float(head, "hrUCI")

        rec = {
            "name": name, "pmid": pmid, "nct": nct,
            "year": _field_int(head, "year"),
            "group": _field_str_dq(head, "group"),
        }
        has_counts = None not in (tE, tN, cE, cN) and tN and cN
        has_effect = None not in (eff, elci, euci) and eff and eff > 0 and elci > 0 and euci > eff

        # Same precedence rule as the single-quoted path: prefer the published
        # per-trial effect (what the dashboard actually pools for HR outcomes),
        # fall back to the 2x2 counts only when no published effect is present.
        if has_effect:
            rec.update({"shape": "effect", "effect": eff, "elci": elci,
                        "euci": euci, "tN": tN, "cN": cN})
        elif has_counts:
            rec.update({"shape": "count", "tE": tE, "tN": tN, "cE": cE, "cN": cN})
        else:
            continue  # no usable real data -> skip, never invent

        rob = re.search(r'rob:\s*\[([^\]]*)\]', head)
        if rob:
            vals = re.findall(r'"([^"]+)"', rob.group(1))
            if vals:
                rec["rob"] = vals

        key = (name, pmid)
        if key in seen:
            continue
        seen.add(key)
        studies.append(rec)
    return studies


def parse_rob_domains(html: str) -> list[str]:
    """RoB domain labels, e.g. ['D1 Randomization', ...] if the dashboard has them."""
    m = re.search(r"domainLabels?\s*[:=]\s*\[([^\]]*)\]", html)
    if m:
        return re.findall(r"'([^']+)'", m.group(1))
    return []


def parse_nct_map(html: str) -> dict:
    """Extract the nctAcronyms map { 'NCT...': 'Acronym', ... } if present."""
    m = re.search(r"nctAcronyms:\s*\{([^}]*)\}", html)
    out = {}
    if m:
        for nm in re.finditer(r"'(NCT\d+)'\s*:\s*'([^']+)'", m.group(1)):
            out[nm.group(2)] = nm.group(1)  # acronym -> NCT
    return out


# --------------------------------------------------------------------------
# published pooled numbers (for verification only)
# --------------------------------------------------------------------------

def parse_claimed(*texts: str) -> dict:
    """Scrape the dashboard's published pooled estimate + heterogeneity from the
    README / DATA_SOURCES markdown. Returns whatever it can find; missing keys
    are simply absent."""
    blob = "\n".join(texts)
    claimed = {}

    m = re.search(r"(?:OR|RR|HR|SMD|MD|(?:odds|risk|rate|hazard)\s+ratio)"
                  r"\s*=?\s*\**\s*([0-9.]+)\**\s*[,(]?\s*95%\s*CI\s*"
                  r"([0-9.]+)\s*[-–to ]+\s*([0-9.]+)", blob, re.I)
    if m:
        claimed["est"] = float(m.group(1))
        claimed["lci"] = float(m.group(2))
        claimed["uci"] = float(m.group(3))

    m = re.search(r"I[²2]\s*=?\s*\**?\s*([0-9.]+)\s*%", blob)
    if m:
        claimed["I2"] = float(m.group(1))

    m = re.search(r"Q\(?\d*\)?\s*=\s*([0-9.]+)", blob)
    if m:
        claimed["Q"] = float(m.group(1))

    m = re.search(r"prediction interval[^0-9]*([0-9.]+)\s*[-–to ]+\s*([0-9.]+)",
                  blob, re.I)
    if m:
        claimed["pi_lci"] = float(m.group(1))
        claimed["pi_uci"] = float(m.group(2))

    # stated participant total (for an N-consistency cross-check)
    m = re.search(r"([0-9][0-9,]{2,})\s*(?:analysed participants|participants)", blob)
    if m:
        claimed["n_stated"] = int(m.group(1).replace(",", ""))

    # effect measure
    if re.search(r"\bodds ratio\b|\bOR\b", blob):
        claimed["measure"] = "OR"
    elif re.search(r"\brisk ratio\b|\brate ratio\b|\bRR\b", blob):
        claimed["measure"] = "RR"

    return claimed


# --------------------------------------------------------------------------
# E156 7-sentence narrative
# --------------------------------------------------------------------------

def parse_e156(protocol_md: str) -> dict:
    """Parse the S1..S7 sentences out of the E156-PROTOCOL.md body."""
    out = {}
    for m in re.finditer(r"S([1-7])\s*[—\-:]+\s*(.*?)(?=\s*S[1-7]\s*[—\-:]|\Z)",
                         protocol_md, re.S):
        raw = m.group(2)
        # cut at the next markdown header BEFORE collapsing whitespace
        raw = re.split(r"\n\s*#{1,6}\s", raw)[0]
        txt = re.sub(r"\s+", " ", raw).strip()
        out[f"S{m.group(1)}"] = txt
    return out


def parse_meta(readme: str, protocol: str) -> dict:
    """Title, dashboard URL, primary estimand text."""
    meta = {}
    m = re.search(r"^#\s+(.*)$", readme, re.M)
    if m:
        meta["readme_title"] = m.group(1).strip().replace("RapidMeta — ", "").replace("RapidMeta — ", "")
    m = re.search(r"Dashboard:\**\s*(https?://\S+)", readme + "\n" + protocol)
    if m:
        meta["dashboard_url"] = m.group(1).strip()
    m = re.search(r"Primary estimand:\**\s*(.+)", protocol)
    if m:
        meta["estimand"] = m.group(1).strip()
    m = re.search(r"Living Meta-Analysis #(\d+)", protocol)
    if m:
        meta["lma_number"] = m.group(1)
    m = re.search(r"\*\*Built:\*\*\s*([0-9-]+)", protocol)
    if m:
        meta["built"] = m.group(1)
    return meta


# --------------------------------------------------------------------------
# real citations from PubMed (never from memory)
# --------------------------------------------------------------------------

def fetch_citations(pmids: list[str], cache_path: str | None = None,
                    email: str = "mahmood726@gmail.com") -> dict:
    """Fetch citation metadata for each PMID from NCBI eutils esummary.

    Returns {pmid: {authors, source, volume, issue, pages, year, title, doi}}.
    Caches to JSON so re-runs are offline and reproducible.
    """
    pmids = [p for p in pmids if p]
    cache = {}
    if cache_path and Path(cache_path).exists():
        cache = json.loads(Path(cache_path).read_text(encoding="utf-8"))

    need = [p for p in pmids if p not in cache]
    if need:
        url = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
               "?db=pubmed&retmode=json&id=" + ",".join(need))
        req = urllib.request.Request(url, headers={
            "User-Agent": f"metapaper/1.0 ({email})"})
        data = json.load(urllib.request.urlopen(req, timeout=40))
        res = data["result"]
        for pid in res.get("uids", []):
            a = res[pid]
            doi = ""
            for aid in a.get("articleids", []):
                if aid.get("idtype") == "doi":
                    doi = aid.get("value", "")
            cache[pid] = {
                "authors": [au["name"] for au in a.get("authors", [])],
                "source": a.get("source", ""),
                "volume": a.get("volume", ""),
                "issue": a.get("issue", ""),
                "pages": a.get("pages", ""),
                "year": (a.get("pubdate", "") or "").split(" ")[0],
                "title": a.get("title", "").rstrip("."),
                "doi": doi,
            }
        if cache_path:
            Path(cache_path).write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return {p: cache[p] for p in pmids if p in cache}


def format_citation(c: dict, pmid: str) -> str:
    """Vancouver-style reference string from esummary metadata."""
    auth = c["authors"]
    if len(auth) > 6:
        names = ", ".join(auth[:6]) + ", et al"
    else:
        names = ", ".join(auth)
    vol = c["volume"]
    if c["issue"]:
        vol += f"({c['issue']})"
    loc = f"{c['source']}. {c['year']};{vol}:{c['pages']}." if vol else f"{c['source']}. {c['year']}."
    s = f"{names}. {c['title']}. {loc}"
    if c["doi"]:
        s += f" doi:{c['doi']}."
    s += f" PMID: {pmid}."
    return s


def load_dashboard(repo_dir: str, html_name: str = "index.html",
                   claimed_from: str | None = None) -> dict:
    """One-call extraction of a dashboard repo into a raw bundle.

    ``html_name`` selects which HTML file in the repo holds the embedded study
    array. It defaults to ``index.html`` (the original RapidMeta export), but a
    multi-review repo such as rapidmeta-finerenone keeps its poolable dataset in
    a named review file (e.g. ``FINERENONE_REVIEW.html``) while ``index.html`` is
    only a hub -- pass ``html_name="FINERENONE_REVIEW.html"`` there.

    ``claimed_from`` chooses the source for the dashboard's PUBLISHED pooled
    numbers used by the truth-first verification gate. By default we scrape the
    README + DATA_SOURCES + protocol. For a portfolio README that lists MANY
    products in one table (finerenone's README is one such), scraping it would
    grab a neighbouring product's row; pass ``claimed_from="protocol"`` to read
    the published value from this review's own E156 abstract only. This does NOT
    relax the gate -- it just points it at the correct published number to check
    against; the recompute is still fully independent of it.
    """
    d = Path(repo_dir)
    html = (d / html_name).read_text(encoding="utf-8", errors="replace")
    readme = (d / "README.md").read_text(encoding="utf-8", errors="replace") if (d / "README.md").exists() else ""
    data_src = (d / "DATA_SOURCES.md").read_text(encoding="utf-8", errors="replace") if (d / "DATA_SOURCES.md").exists() else ""
    protocol = (d / "E156-PROTOCOL.md").read_text(encoding="utf-8", errors="replace") if (d / "E156-PROTOCOL.md").exists() else ""

    if claimed_from == "protocol":
        claimed = parse_claimed(protocol)
    elif claimed_from == "data_sources":
        claimed = parse_claimed(data_src)
    else:
        claimed = parse_claimed(readme, data_src, protocol)

    return {
        "studies": parse_studies(html),
        "nct_map": parse_nct_map(html),
        "rob_domains": parse_rob_domains(html),
        "claimed": claimed,
        "e156": parse_e156(protocol),
        "meta": parse_meta(readme, protocol),
        "readme": readme,
        "data_sources_md": data_src,
    }
