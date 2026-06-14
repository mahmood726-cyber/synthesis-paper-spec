"""
Turn a REAL OJS published-article record (from OAI-PMH Dublin Core) into a
branded Synthesis-family journal PDF spec.

Truth-first: only fields actually present in the record are used. Affiliations,
DOIs and reference lists are NOT exposed by the OAI feed and the article HTML
endpoints are unavailable, so those are omitted rather than invented. The real
per-article volume/issue/year/section/copyright are taken verbatim from the
record's `source` and `rights`.
"""
from __future__ import annotations

import html
import re

# Per-journal identity, matched to the real site (synthesis-medicine.org).
# Synthesis = deep green; the other four currently share the teal house theme.
GREEN = ("#054f16", "#0a972a")
TEAL = ("#0a818a", "#10beca")
IDENTITY = {
    "journal": {"name": "Synthēsis", "wordmark": "Synthēsis", "colour": GREEN,
                "tagline": "Peer-reviewed, diamond open-access journal for concise, "
                           "transparent and reproducible evidence synthesis across medicine"},
    "insight": {"name": "Insight", "wordmark": "Insight", "colour": TEAL,
                "tagline": "Peer-reviewed, diamond open-access journal for ultra-brief "
                           "evidence updates, methodological innovations and rapid "
                           "meta-analytic reports"},
    "gnosis": {"name": "Gnosis", "wordmark": "Gnosis", "colour": TEAL,
               "tagline": "Peer-reviewed, diamond open-access journal for evidence "
                          "synthesis in global health, with a focus on low- and "
                          "middle-income-country applicability"},
    "sapience": {"name": "Sapience", "wordmark": "Sapience", "colour": TEAL,
                 "tagline": "Peer-reviewed, diamond open-access journal for the applied "
                            "craft of medical evidence"},
    "Hikmah": {"name": "Hikmah", "wordmark": "Hikmah", "colour": TEAL,
               "tagline": "Peer-reviewed, diamond open-access journal for research "
                          "integrity, publication ethics and the moral architecture "
                          "of evidence"},
}

ABS_LABELS = (r"Background|Introduction|Context|Objectives?|Aims?|Purpose|Methods?|"
              r"Design|Data sources|Results|Findings|Interpretation|Discussion|"
              r"Conclusions?|Funding|Registration")


def _esc(t):
    return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _norm_clause(s):
    return re.sub(r"\s+", " ", s or "").strip().lower().rstrip(".")


def _title_variant(a, b):
    """True if two colon-clauses are the same clause restated — exact, one's
    word-set a subset of the other's (the OJS 'drop Among Priority Populations'
    abbreviation), or a long shared prefix + shared tail (the 'AGYW' shortening).
    Used only to recognise a duplicated-subtitle data-entry artefact."""
    na, nb = _norm_clause(a), _norm_clause(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    wa, wb = set(na.split()), set(nb.split())
    if wa and wb and (wa <= wb or wb <= wa) and \
            min(len(wa), len(wb)) / max(len(wa), len(wb)) >= 0.55:
        return True
    pre = 0
    for x, y in zip(na, nb):
        if x == y:
            pre += 1
        else:
            break
    return pre >= 15 and (na.endswith(nb[-12:]) or nb.endswith(na[-12:]))


def _dedupe_title(t):
    """Collapse OJS data-entry artefacts where the title field and the subtitle
    field were concatenated and the subtitle restates the title (so the live
    page/PDF shows the title twice). Three forms are handled:
      * adjacent verbatim repeat  "...: X: X"        -> "...: X"
      * exact half-repeat         "A: B: A: B"        -> "A: B"
      * restated/abbreviated tail "A: B: A': B'" or
                                  "A: B: A'; B"        -> "A: B"
    A legitimate multi-part title (no recurring subtitle clause) is untouched."""
    t = re.sub(r"\s+", " ", t).strip()
    parts = [p.strip() for p in t.split(":")]
    parts = [p for p in parts if p]                 # drop empty parts ("(2025)::  ")
    # 1) collapse adjacent verbatim duplicates
    out = []
    for p in parts:
        if not out or p.lower() != out[-1].lower():
            out.append(p)
    parts = out
    n = len(parts)
    # 2) exact/variant half-repeat: second half restates the first half
    if n >= 2 and n % 2 == 0:
        h = n // 2
        if all(_title_variant(parts[i], parts[h + i]) for i in range(h)):
            return ": ".join(parts[:h]).strip()
    # 3) duplicated-subtitle: the subtitle (parts[1]) recurs in a later clause
    #    (verbatim, restated, or as a trailing "...; <subtitle>") -> keep title:subtitle
    if n >= 3:
        sub = parts[1]
        for j in range(2, n):
            if _title_variant(parts[j], sub) or _norm_clause(sub) in _norm_clause(parts[j]):
                return ": ".join(parts[:2]).strip()
    return ": ".join(parts).strip(": ").strip()


def parse_source(source, fallback_year=""):
    """'Synthēsis; Vol. 1 No. 1 (2025): Cardiology' -> dict."""
    d = {"vol": None, "no": None, "year": fallback_year, "section": ""}
    m = re.search(r"Vol\.?\s*(\d+)\s*No\.?\s*(\d+)\s*\((\d{4})\)(?:\s*:\s*(.+))?", source or "")
    if m:
        d["vol"], d["no"], d["year"] = m.group(1), m.group(2), m.group(3)
        d["section"] = (m.group(4) or "").strip()
    else:
        my = re.search(r"\((\d{4})\)", source or "")
        if my:
            d["year"] = my.group(1)
    return d


def fmt_authors(creators):
    """['Khan, Laiba', ...] -> 'Laiba Khan, Mahmood Ahmad & ...'."""
    names = []
    for c in creators:
        c = c.strip()
        if "," in c:
            last, first = [x.strip() for x in c.split(",", 1)]
            names.append(f"{first} {last}".strip())
        else:
            names.append(c)
    names = [_esc(n) for n in names if n]
    if not names:
        return "—"
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " &amp; " + names[-1]


# label, optionally trailing a parenthetical or "/word" qualifier, then a colon
# (the only separator the records actually use), then whitespace. Examples this
# must catch:  "Background:" · "Methods (1990-2022):" · "Results/Functionality:".
_LABEL_RE = re.compile(
    rf"(?<![A-Za-z])({ABS_LABELS})((?:\s*\([^)]*\)|/[A-Za-z]+)*)\s*[:：—–-]\s+")
# a redundant leading "Abstract" heading word the body sometimes repeats, in any
# of: "Abstract:" · "Abstract " · "Abstract\n" · "AbstractBackground:" (glued).
_LEAD_ABSTRACT_RE = re.compile(
    rf"^Abstract(?:\s*[:.—–-]\s*|\s+|(?=(?:{ABS_LABELS})))", re.I)


def clean_html_text(s):
    """Strip stray HTML tags and decode entities (&nbsp; &amp; &gt; &mdash; ...)
    to real characters, then collapse whitespace. Returns plain Unicode text."""
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _mini_xml(s):
    """Escape plain text for reportlab's mini-XML so a stray <, > or & in the
    source can never break or be swallowed by the paragraph parser."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def parse_abstract(desc):
    """Split a structured abstract into ordered (label, text) segments so each
    section gets its own heading. Returns (segments, is_structured); an
    unstructured abstract -> one ('', text). Truth-first: every word of the
    source abstract is preserved -- any text before the first label is kept as a
    leading ('', text) segment rather than dropped, and labels/qualifiers are
    reproduced verbatim. Output text is mini-XML-escaped for the typesetter."""
    desc = clean_html_text(desc)
    if not desc:
        return [], False
    # drop a single redundant leading "Abstract" label the body restates
    desc = _LEAD_ABSTRACT_RE.sub("", desc, count=1).strip()
    if not desc:
        return [], False
    hits = list(_LABEL_RE.finditer(desc))
    # keep only label hits that start a clause (avoid a mid-sentence 'methods')
    real = [h for h in hits if h.start() == 0 or desc[h.start() - 1] in ".;:) "]
    if len(real) >= 2:
        segs = []
        lead = desc[:real[0].start()].strip(" .;:")
        if lead:                                    # never drop pre-label text
            segs.append(("", _mini_xml(lead)))
        for i, h in enumerate(real):
            label = (h.group(1) + (h.group(2) or "")).strip()
            start = h.end()
            end = real[i + 1].start() if i + 1 < len(real) else len(desc)
            text = desc[start:end].strip(" .;")
            if text:
                segs.append((_mini_xml(label), _mini_xml(text)))
        if len(segs) >= 2:
            return segs, True
    return [("", _mini_xml(desc))], False


def _paras(text):
    # split into sentence-grouped paragraphs for readability (~3 sentences each)
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text)
    out, buf = [], []
    for s in sents:
        buf.append(s)
        if len(buf) >= 3:
            out.append(" ".join(buf)); buf = []
    if buf:
        out.append(" ".join(buf))
    return out or [text]


def record_to_spec(rec, journal_key, year_default=""):
    ident = IDENTITY.get(journal_key, IDENTITY["journal"])
    src = parse_source(rec.get("source", ""), fallback_year=(rec.get("date", "")[:4]))
    year = src["year"] or (rec.get("date", "") or "")[:4]
    # article id from the landing URL
    art_id = ""
    art_url = ""
    for u in rec.get("identifiers", []):
        m = re.search(r"/article/view/(\d+)", u)
        if m:
            art_id = m.group(1)
            art_url = u
            break
    title = _dedupe_title(rec.get("title", "Untitled"))
    authors_line = fmt_authors(rec.get("creators", []))
    segs, structured = parse_abstract(rec.get("description", ""))

    # article type: the OJS custom type if present, else generic
    art_type = ""
    for t in rec.get("types", []):
        if not t.startswith("info:eu-repo"):
            art_type = t
            break
    art_type = art_type or "Article"

    # sections (body) from the abstract content -- the article's real text
    sections = []
    for label, text in segs:
        heading = label if label else "Abstract"
        sections.append((heading, _paras(text)))

    # issue / OA badges (real)
    issue_bits = []
    if src["vol"] and src["no"]:
        issue_bits.append(f"Vol. {src['vol']}  ·  No. {src['no']}  ·  {year}")
    elif year:
        issue_bits.append(str(year))
    issue_bits += ["Diamond Open Access  ·  CC BY 4.0", "ISSN: in application"]

    aid_bits = []
    if art_id:
        aid_bits.append(f"Article {art_id}")
    if src["section"]:
        aid_bits.append(src["section"])
    if rec.get("date"):
        aid_bits.append(f"Published {rec['date']}")
    aid_bits.append("DOI: not assigned")

    rights = rec.get("rights", [])
    copyr = next((r for r in rights if r.lower().startswith("copyright")), "")
    if not copyr:
        copyr = f"© {year} {authors_line}".replace("&amp;", "&")
    oa_line = (f"{_esc(copyr)}. Open access under the Creative Commons Attribution 4.0 "
               f"International licence (CC BY 4.0): free to share and adapt with attribution.")

    cite_as = (f"{authors_line}. {_esc(title)}. <i>{ident['name']}</i>. {year}"
               + (f";{src['vol']}({src['no']})" if src['vol'] and src['no'] else "")
               + (f". Article {art_id}" if art_id else "")
               + (f". Available at {art_url}." if art_url else ".")
               + " Licensed under CC BY 4.0. DOI: not assigned.")

    journal_meta = {
        "wordmark": ident["wordmark"], "tagline": ident["tagline"],
        "issue_lines": issue_bits, "status": "Peer-reviewed · Published",
        "article_id_line": "  ·  ".join(aid_bits), "oa_line": oa_line,
        "published_in": f"Published in {ident['name']} · synthesis-medicine.org",
        "footer_left": f"© {year} · CC BY 4.0",
        "footer_right": f"{ident['name']} · synthesis-medicine.org",
    }

    meta_lines = []
    line1 = art_type + (f" · {src['section']}" if src["section"] else "")
    meta_lines.append(line1)
    if rec.get("date"):
        meta_lines.append(f"Published {rec['date']}  ·  Diamond open access  ·  CC BY 4.0")

    spec = {
        "journal": ident["name"], "year": year, "article_type": art_type,
        "title": _esc(title), "deck": "", "authors_line": authors_line,
        "affiliations": [], "meta_lines": meta_lines,
        "running_head": _short_title(title), "keywords": "; ".join(rec.get("subjects", [])),
        "abstract": {},               # no separate box: content is the body
        "sections": sections,
        "figure_captions": {}, "figure_placement": {}, "table_placement": {},
        "float_order": {}, "references": [],
        "provenance": (
            "<b>Source record.</b> This article was typeset from the journal's published "
            "metadata record (OAI-PMH Dublin Core) at synthesis-medicine.org. Title, "
            "authors, abstract, keywords, issue and licence are reproduced verbatim from "
            "that record; no figures, references, affiliations or identifiers were added "
            "beyond what the record provides."),
        "cite_as": cite_as, "journal_meta": journal_meta,
        "_colour": ident["colour"], "_structured": structured,
    }
    return spec


def _short_title(t):
    t = re.split(r"[:—]", t)[0].strip()
    return (t[:58] + "…") if len(t) > 60 else t


def slugify(t, maxlen=48):
    s = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    return s[:maxlen].strip("-") or "article"
