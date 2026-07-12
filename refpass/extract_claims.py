"""
Truth-first extraction of quantities, named entities and verifiable data-source
citations from a single OJS published-article record (OAI-PMH Dublin Core).

NOTHING here is invented. Every number returned is a literal substring of the
article's own abstract; every "data-source" reference is emitted only when the
abstract explicitly names that source. Trial/article references that require a
PubMed/registry round-trip are resolved+verified in resolve_refs.py, not here.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# 1. numeric quantities actually stated in the abstract
# ---------------------------------------------------------------------------

# pooled effect estimate + 95% CI  (OR/RR/HR/SMD/MD/rate ratio ...)
_EFFECT = re.compile(
    r"\b(OR|RR|HR|SMD|WMD|MD|odds ratio|risk ratio|rate ratio|hazard ratio|"
    r"mean difference|pooled (?:OR|RR|HR))\b[^0-9]{0,18}?"
    r"([0-9]+(?:\.[0-9]+)?)\s*[,(]?\s*95%\s*(?:CI|confidence interval)\s*"
    r"([0-9]+(?:\.[0-9]+)?)\s*(?:[-–to,]+\s*)([0-9]+(?:\.[0-9]+)?)", re.I)

_I2 = re.compile(r"\bI[²²\^2 ]{0,2}=?\s*([0-9]+(?:\.[0-9]+)?)\s*%", re.I)
_TAU = re.compile(r"\b(?:tau|τ)[²\^2]?\s*=\s*([0-9]+(?:\.[0-9]+)?)", re.I)
_PROSPERO = re.compile(r"\b(CRD\d{6,})\b")
_NCT = re.compile(r"\b(NCT\d{8})\b")
_DOI = re.compile(r"\b(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)\b")
_GBD = re.compile(r"\bGBD\s*(\d{4})\b")
# "label (1,234 trials)" or "1,234 trials" / "N = 15,964 patients"
_LABELLED_COUNT = re.compile(
    r"([A-Za-z][A-Za-z /\-]{2,40}?)\s*\(([0-9][0-9,]{1,9})\s*(?:trials?|studies|registrations?)\)")
_N_PARTICIPANTS = re.compile(r"([0-9][0-9,]{2,})\s*(?:patients?|participants?|patient-implants?|registrations?|trials?)")
_KTRIALS = re.compile(r"\b([0-9]+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+"
                      r"(?:recent\s+)?(?:randomi[sz]ed\s+)?(?:controlled\s+)?(?:RCTs?|trials?|studies)\b", re.I)
_PCT = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*%")

_NUMWORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}


def _clean(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "")).strip()


def _clean_label(t: str) -> str:
    """Reduce a captured count label to its trailing noun phrase, e.g.
    'designated priorities such as mental health' -> 'mental health';
    'and tuberculosis' -> 'tuberculosis'."""
    t = _clean(t)
    t = re.split(r"\bsuch as\b", t, flags=re.I)[-1]
    t = re.split(r"[,;:]", t)[-1]
    t = re.sub(r"^(?:and|or|the|of|in|such|as|with|by)\s+", "", t.strip(), flags=re.I)
    return t.strip(" ,.-") or t.strip()


def extract_quantities(abstract: str) -> dict:
    """Return a dict of literally-stated quantities. Missing keys are simply absent."""
    a = _clean(abstract)
    q: dict = {}

    m = _EFFECT.search(a)
    if m:
        q["effect"] = {"measure": m.group(1).upper().replace("ODDS RATIO", "OR")
                       .replace("RISK RATIO", "RR").replace("RATE RATIO", "RR")
                       .replace("HAZARD RATIO", "HR").replace("MEAN DIFFERENCE", "MD"),
                       "est": m.group(2), "lci": m.group(3), "uci": m.group(4),
                       "raw": _clean(m.group(0))}
    m = _I2.search(a)
    if m:
        q["I2"] = m.group(1)
    m = _TAU.search(a)
    if m:
        q["tau2"] = m.group(1)

    # k = number of pooled trials -- only trust it for genuine syntheses, i.e. when
    # the match is NOT the tail of a comma-grouped thousands figure ("1,793 trials").
    for km in _KTRIALS.finditer(a):
        if km.start() > 0 and a[km.start() - 1] == ",":
            continue  # "1,793 trials" -> the 793 is a fragment, skip
        k = km.group(1).lower()
        q["k_trials"] = _NUMWORDS.get(k, int(k) if k.isdigit() else None)
        break

    # labelled counts: "HIV (1,793 trials)" -> [("HIV", 1793), ...]
    lc = []
    for m in _LABELLED_COUNT.finditer(a):
        lc.append((_clean_label(m.group(1)), int(m.group(2).replace(",", ""))))
    if lc:
        q["labelled_counts"] = lc

    # the single largest stated N (participants/registrations) as a headline figure
    ns = [int(x.replace(",", "")) for x in _N_PARTICIPANTS.findall(a)]
    if ns:
        q["n_max"] = max(ns)

    pcts = [float(x) for x in _PCT.findall(a)]
    if pcts:
        q["percentages"] = pcts

    return q


# ---------------------------------------------------------------------------
# 2. named entities that anchor verifiable references
# ---------------------------------------------------------------------------

# canonical, truthful data/registry/framework citations (Vancouver-ish, no invented authors)
DATA_SOURCE_CITATIONS = {
    "clinicaltrials.gov": ("ClinicalTrials.gov. Bethesda (MD): U.S. National Library of "
                           "Medicine. Available from: https://clinicaltrials.gov"),
    "pubmed": ("PubMed. Bethesda (MD): U.S. National Library of Medicine, National Center "
               "for Biotechnology Information. Available from: https://pubmed.ncbi.nlm.nih.gov"),
    "embase": ("Embase. Amsterdam: Elsevier. Available from: https://www.embase.com"),
    "cochrane": ("Cochrane Database of Systematic Reviews. Cochrane Library. Chichester (UK): "
                 "John Wiley & Sons. Available from: https://www.cochranelibrary.com"),
    "who priority": ("World Health Organization. WHO Model List of Essential Medicines and "
                     "priority disease frameworks. Geneva: WHO. Available from: https://www.who.int"),
    "who": ("World Health Organization. Geneva: WHO. Available from: https://www.who.int"),
    "ictrp": ("World Health Organization International Clinical Trials Registry Platform "
              "(ICTRP). Geneva: WHO. Available from: https://www.who.int/clinical-trials-registry-platform"),
    "sdg": ("United Nations. Transforming our world: the 2030 Agenda for Sustainable "
            "Development (Sustainable Development Goals). New York: United Nations; 2015."),
    "pepfar": ("U.S. President's Emergency Plan for AIDS Relief (PEPFAR). Washington (DC): "
               "U.S. Department of State. Available from: https://www.state.gov/pepfar"),
    "scopus": ("Scopus. Amsterdam: Elsevier. Available from: https://www.scopus.com"),
    "web of science": ("Web of Science. Clarivate. Available from: https://www.webofscience.com"),
}

# the surface forms we scan for (longest/most-specific first so "who priority" wins over "who")
_DS_PATTERNS = [
    ("clinicaltrials.gov", r"clinicaltrials\.gov|clinical\s*trials\.gov"),
    ("ictrp", r"\bICTRP\b|international clinical trials registry platform"),
    ("cochrane", r"\bcochrane\b"),
    ("embase", r"\bembase\b"),
    ("pubmed", r"\bpub\s?med\b|\bMEDLINE\b"),
    ("who priority", r"WHO[- ](?:priority|designated|model list|essential)"),
    ("pepfar", r"\bPEPFAR\b"),
    ("sdg", r"sustainable development goal|\bSDG\s?3?\b"),
    ("scopus", r"\bscopus\b"),
    ("web of science", r"web of science"),
    ("who", r"world health organization|\bWHO\b"),
]


def extract_named_sources(abstract: str) -> list[str]:
    """Return canonical data-source citation strings for every source the
    abstract explicitly names (deduped, in first-appearance order)."""
    a = abstract or ""
    found, seen = [], set()
    for key, pat in _DS_PATTERNS:
        if key in seen:
            continue
        if re.search(pat, a, re.I):
            # don't add bare WHO if we already added the more specific who-priority
            if key == "who" and "who priority" in seen:
                continue
            found.append(DATA_SOURCE_CITATIONS[key])
            seen.add(key)
    return found


def extract_registrations(abstract: str) -> list[str]:
    """PROSPERO CRD + NCT registrations as verifiable registry citations."""
    a = abstract or ""
    out = []
    for crd in dict.fromkeys(_PROSPERO.findall(a)):
        out.append(f"International Prospective Register of Systematic Reviews (PROSPERO); "
                   f"registration {crd}. York (UK): Centre for Reviews and Dissemination. "
                   f"Available from: https://www.crd.york.ac.uk/prospero/display_record.php?ID={crd}")
    for nct in dict.fromkeys(_NCT.findall(a)):
        out.append(f"ClinicalTrials.gov identifier {nct}. Bethesda (MD): U.S. National "
                   f"Library of Medicine. Available from: https://clinicaltrials.gov/study/{nct}")
    return out


def extract_dois(abstract: str) -> list[str]:
    return list(dict.fromkeys(_DOI.findall(abstract or "")))


def extract_named_trials(abstract: str) -> list[str]:
    """Candidate named trials/works for PubMed verification (UPPERCASE acronyms and
    'Author et al.' anchors). These are CANDIDATES ONLY -- verified downstream."""
    a = abstract or ""
    cands = set()
    # trial acronyms: 3-12 uppercase letters/digits, not common words
    for m in re.finditer(r"\b([A-Z][A-Z0-9\-]{2,11})\b", a):
        tok = m.group(1)
        if tok in {"RCT", "RCTS", "NMA", "OMT", "WHO", "HIV", "TB", "PCI", "DES",
                   "OR", "RR", "HR", "SMD", "MD", "CI", "SDG", "NTD", "DOAC", "DOACS",
                   "ART", "PREP", "STEMI", "JACC", "LDL", "EF", "GBD", "USA", "UK",
                   "AU", "AI", "ML", "GUI", "PCA", "HFREF", "POC"}:
            continue
        cands.add(tok)
    # 'Author et al.'
    for m in re.finditer(r"\b([A-Z][a-z]+)\s+et al\b", a):
        cands.add(m.group(1) + " et al")
    return sorted(cands)


if __name__ == "__main__":  # quick self-test on the OAI records
    import json
    import sys
    from pathlib import Path
    base = Path(__file__).resolve().parent.parent / "batch" / "oai"
    targets = [("journal", "29"), ("journal", "39"), ("journal", "3"),
               ("insight", "24"), ("journal", "9")]
    for j, art in targets:
        recs = json.loads((base / f"{j}.records.json").read_text(encoding="utf-8"))
        rec = next((r for r in recs if re.search(rf"/article/view/{art}\b",
                   " ".join(r.get("identifiers", [])))), None)
        if not rec:
            continue
        ab = rec.get("description", "")
        out = {
            "quantities": extract_quantities(ab),
            "named_sources": [s[:40] for s in extract_named_sources(ab)],
            "registrations": [s[:40] for s in extract_registrations(ab)],
            "named_trials": extract_named_trials(ab),
        }
        sys.stdout.buffer.write((f"\n=== {j} #{art} ===\n").encode("utf-8"))
        sys.stdout.buffer.write(json.dumps(out, indent=2, ensure_ascii=False).encode("utf-8"))
        sys.stdout.buffer.write(b"\n")
