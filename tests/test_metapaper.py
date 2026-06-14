"""
Tests for the metapaper generator.

Core guarantees under test:
  * the independent recompute matches the dashboard's published numbers
    (count shape AND effect shape),
  * REML and DL agree when tau^2 = 0; REML reproduces the heterogeneous case,
  * NO figure/number is fabricated -- a study with neither counts nor an
    effect+CI is dropped, and a paper with no data produces no figures.
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from metapaper import extract, stats, narrative

JAK = "dashboards/rapidmeta-jak-ra"
ASTHMA = "dashboards/rapidmeta-asthma-biologics"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _abs(p):
    return os.path.join(HERE, p)


# --- count-shape (JAK-RA): recompute must match dashboard --------------------

def test_jak_ra_pooled_matches_dashboard():
    b = extract.load_dashboard(_abs(JAK))
    assert len(b["studies"]) == 4
    assert all(s["shape"] == "count" for s in b["studies"])
    per, p = stats.meta_analyze(b["studies"], "OR")
    assert p.est == pytest.approx(3.40, abs=0.02)
    assert p.lci == pytest.approx(2.89, abs=0.03)
    assert p.uci == pytest.approx(3.99, abs=0.03)
    assert p.I2 == pytest.approx(0.0, abs=1.0)
    assert p.pi_lci == pytest.approx(2.61, abs=0.05)
    assert p.pi_uci == pytest.approx(4.42, abs=0.05)
    # verification gate passes (no FAIL lines)
    vlog = stats.verify_against_dashboard(p, b["claimed"])
    assert not any("FAIL" in line for line in vlog)


def test_jak_ra_per_study_or_matches_data_sources():
    # DATA_SOURCES.md per-trial ORs: ORAL 4.08, BEAM 3.41, NEXT 3.17, FINCH 3.29
    b = extract.load_dashboard(_abs(JAK))
    per, _ = stats.meta_analyze(b["studies"], "OR")
    by = {s.name: s.est for s in per}
    assert by["ORAL Solo"] == pytest.approx(4.08, abs=0.02)
    assert by["RA-BEAM"] == pytest.approx(3.41, abs=0.02)
    assert by["SELECT-NEXT"] == pytest.approx(3.17, abs=0.02)
    assert by["FINCH 1"] == pytest.approx(3.29, abs=0.02)


# --- effect-shape (asthma): recompute must match dashboard -------------------

def test_asthma_pooled_matches_dashboard():
    b = extract.load_dashboard(_abs(ASTHMA))
    assert len(b["studies"]) == 6
    assert all(s["shape"] == "effect" for s in b["studies"])  # incl. NAVIGATOR
    per, p = stats.meta_analyze(b["studies"], "RR")
    assert p.est == pytest.approx(0.52, abs=0.02)
    assert p.lci == pytest.approx(0.44, abs=0.02)
    assert p.uci == pytest.approx(0.62, abs=0.02)
    assert p.I2 == pytest.approx(69.0, abs=2.0)
    assert p.Q == pytest.approx(16.2, abs=0.5)


def test_navigator_prefers_published_effect_not_counts():
    # NAVIGATOR has arm sizes but null event cells and a published RR 0.44 --
    # it must be pooled from the published effect, never a fabricated 2x2.
    b = extract.load_dashboard(_abs(ASTHMA))
    nav = [s for s in b["studies"] if s["name"] == "NAVIGATOR"][0]
    assert nav["shape"] == "effect"
    assert nav["effect"] == 0.44


# --- finerenone / rapidmeta-kit keyed-object, double-quoted shape ------------

# Minimal fixture in the EXACT finerenone realData shape: keyed object,
# double-quoted strings, leading-dot floats, with a nested allOutcomes that
# reuses tE/cE for a secondary endpoint (must NOT leak into the top-level pool).
FINERENONE_FIXTURE = (
    'realData:{'
    'NCT02540993:{name:"FIDELIO-DKD",pmid:"33264825",year:2020,'
    'tE:367,tN:2833,cE:420,cN:2841,group:"CKD",publishedHR:.86,hrLCI:.75,hrUCI:.99,'
    'rob:["low","low","some-concerns","low","low"],'
    'allOutcomes:[{shortLabel:"EGFR",tE:504,cE:600,type:"PRIMARY",pubHR:.82}]},'
    'NCT02545049:{name:"FIGARO-DKD",pmid:"34775784",year:2021,'
    'tE:458,tN:3686,cE:519,cN:3666,group:"CKD",publishedHR:.87,hrLCI:.76,hrUCI:.98},'
    'NCT04435626:{name:"FINEARTS-HF",pmid:"39225278",year:2024,'
    'tE:624,tN:3003,cE:719,cN:2998,group:"Heart Failure",publishedHR:.84,hrLCI:.74,hrUCI:.95}'
    '}'
)


def test_finerenone_shape_extracts_three_trials():
    studies = extract.parse_studies(FINERENONE_FIXTURE)
    assert len(studies) == 3                                   # exactly the 3 top-level trials
    names = [s["name"] for s in studies]
    assert names == ["FIDELIO-DKD", "FIGARO-DKD", "FINEARTS-HF"]
    # leading-dot floats parsed; effect shape preferred (dashboard pools HR)
    assert all(s["shape"] == "effect" for s in studies)
    fidelio = studies[0]
    assert fidelio["effect"] == 0.86 and fidelio["elci"] == 0.75 and fidelio["euci"] == 0.99
    # nested allOutcomes (EGFR tE:504) must NOT have leaked into the top-level record
    assert fidelio.get("tN") == 2833
    assert "504" not in str(fidelio.values())
    # double-quoted rob array parsed
    assert fidelio["rob"] == ["low", "low", "some-concerns", "low", "low"]


def test_finerenone_pooled_hr_passes_verification_gate():
    studies = extract.parse_studies(FINERENONE_FIXTURE)
    per, p = stats.meta_analyze(studies, "HR")
    # dashboard-published pooled MACE HR 0.87 (95% CI 0.79-0.95); recompute ~0.856
    assert p.est == pytest.approx(0.856, abs=0.02)
    assert p.I2 == pytest.approx(0.0, abs=1.0)
    claimed = {"est": 0.87, "lci": 0.79, "uci": 0.95}
    vlog = stats.verify_against_dashboard(p, claimed)
    assert not any("FAIL" in line for line in vlog)           # gate green


@pytest.mark.skipif(
    not os.path.exists("C:/Projects/rapidmeta-finerenone/FINERENONE_REVIEW.html"),
    reason="real finerenone dashboard not present on this machine",
)
def test_real_finerenone_dashboard_extracts_three_trials():
    b = extract.load_dashboard("C:/Projects/rapidmeta-finerenone",
                               html_name="FINERENONE_REVIEW.html",
                               claimed_from="protocol")
    assert len(b["studies"]) == 3
    assert {s["name"] for s in b["studies"]} == {"FIDELIO-DKD", "FIGARO-DKD", "FINEARTS-HF"}
    _, p = stats.meta_analyze(b["studies"], "HR")
    assert not any("FAIL" in line for line in stats.verify_against_dashboard(p, b["claimed"]))


# --- estimator agreement -----------------------------------------------------

def test_reml_equals_dl_when_homogeneous():
    b = extract.load_dashboard(_abs(JAK))
    _, p = stats.meta_analyze(b["studies"], "OR")
    assert p.tau2 == pytest.approx(0.0, abs=1e-9)
    assert p.tau2_dl == pytest.approx(0.0, abs=1e-9)


def test_reml_positive_when_heterogeneous():
    b = extract.load_dashboard(_abs(ASTHMA))
    _, p = stats.meta_analyze(b["studies"], "RR")
    assert p.tau2 > 0
    assert p.estimator == "REML"


# --- no-fabrication guarantees ----------------------------------------------

def test_study_without_data_is_dropped():
    # a record with a pmid but neither counts nor an effect is not invented
    html = "name: 'Ghost', pmid: '999', year: 2020, tE: null, cE: null, cN: null"
    assert extract.parse_studies(html) == []


def test_ui_entries_without_pmid_are_ignored():
    html = "name: 'Download PNG @ 300 DPI', label: 'x'"
    assert extract.parse_studies(html) == []


def test_effect_se_recovered_from_ci():
    # generic inverse-variance: SE = (ln uci - ln lci) / (2 * 1.96)
    s = {"shape": "effect", "name": "X", "effect": 0.50, "elci": 0.37, "euci": 0.67}
    log_eff, var, est, lci, uci = stats._study_log_effect(s, "RR")
    z = stats._norm_ppf(0.975)
    expected_se = (math.log(0.67) - math.log(0.37)) / (2 * z)
    assert math.sqrt(var) == pytest.approx(expected_se, rel=1e-9)
    assert est == 0.50


def test_continuity_correction_only_on_zero_cell():
    # no zero cell -> counts used as-is
    s = {"shape": "count", "name": "X", "tE": 10, "tN": 100, "cE": 5, "cN": 100}
    log_eff, var, est, lci, uci = stats._study_log_effect(s, "OR")
    or_manual = (10 / 90) / (5 / 95)
    assert est == pytest.approx(or_manual, rel=1e-9)


# --- figure-supporting analyses ---------------------------------------------

def test_leave_one_out_count_and_shape():
    b = extract.load_dashboard(_abs(JAK))
    loo = stats.leave_one_out(b["studies"], "OR")
    assert len(loo) == 4                      # one re-pool per omitted trial
    names = [n for n, _ in loo]
    assert names == [s["name"] for s in b["studies"]]
    for _, p in loo:
        assert p.k == 3 and p.est > 1         # each re-pool drops exactly one


def test_cumulative_is_ordered_by_year_and_ends_at_full_pool():
    b = extract.load_dashboard(_abs(JAK))
    _, full = stats.meta_analyze(b["studies"], "OR")
    cum = stats.cumulative(b["studies"], "OR")
    years = [yr for _, yr, _ in cum]
    assert years == sorted(years)             # chronological
    assert cum[-1][2].est == pytest.approx(full.est, abs=1e-9)   # last = all trials


def test_labbe_points_only_for_count_data():
    jak = extract.load_dashboard(_abs(JAK))
    asthma = extract.load_dashboard(_abs(ASTHMA))
    assert len(stats.labbe_points(jak["studies"])) == 4
    assert stats.labbe_points(asthma["studies"]) == []   # effect-shape -> no L'Abbe


def test_rob_extracted_and_overall_is_worst_case():
    b = extract.load_dashboard(_abs(JAK))
    assert b["rob_domains"] and len(b["rob_domains"]) == 5
    assert all(len(s["rob"]) == 5 for s in b["studies"])
    from metapaper.figures import _overall_rob
    assert _overall_rob(["low", "low", "some-concerns", "low", "low"]) == "some-concerns"
    assert _overall_rob(["low", "high", "some-concerns"]) == "high"
    assert _overall_rob(["low", "low", "low"]) == "low"


def test_compose_only_lists_supported_figures():
    # JAK (count, k=4, has RoB, no heterogeneity) -> 6 figs, no meta-reg/PRISMA
    b = extract.load_dashboard(_abs(JAK))
    per, p = stats.meta_analyze(b["studies"], "OR")
    analyses = {"loo": stats.leave_one_out(b["studies"], "OR"),
                "cumul": stats.cumulative(b["studies"], "OR"),
                "labbe": stats.labbe_points(b["studies"]), "citations": {}}
    spec = narrative.compose(b, per, p, "OR", analyses, authors_line="X",
                             affiliations=[], meta_lines=[], journal="J", year="2026")
    assert spec["_supported"] == ["forest", "labbe", "rob", "loo", "cumul", "funnel"]
    # every supported figure has a caption and (forest) a truthful annotation
    for key in spec["_supported"]:
        assert key in spec["figure_captions"]
    assert "3.40" in spec["_annotations"]["forest"]


# --- title de-stutter (OJS duplicated-subtitle data-entry artefact) -----------

def test_dedupe_title_collapses_duplicated_subtitle():
    from metapaper import ojs
    cases = {
        # exact half-repeat
        "A: B: A: B": "A: B",
        # adjacent verbatim repeat (already handled historically)
        "T: Sub:  Sub": "T: Sub",
        # restated/abbreviated tail (drop "Among Priority Populations")
        ("Effectiveness of HIV Self-Testing Among Priority Populations in Sub-Saharan "
         "Africa: Evidence from a Systematic Review and Meta-analysis: Effectiveness of "
         "HIV Self-Testing in Sub-Saharan Africa: Evidence from a Systematic Review and "
         "Meta-analysis"):
            ("Effectiveness of HIV Self-Testing Among Priority Populations in Sub-Saharan "
             "Africa: Evidence from a Systematic Review and Meta-analysis"),
        # "...; <subtitle>" trailing-clause variant (AGYW abbreviation)
        ("HIV Testing Services Uptake Among Adolescent Girls and Young Women in "
         "Sub-Saharan Africa: A Systematic Review and Meta-Analysis: HIV Testing Services "
         "Uptake Among AGYW; A Systematic Review and Meta-Analysis"):
            ("HIV Testing Services Uptake Among Adolescent Girls and Young Women in "
             "Sub-Saharan Africa: A Systematic Review and Meta-Analysis"),
        # empty-part artefact "(2025)::  Sub"
        ("Transcatheter Treatment for Severe Symptomatic Tricuspid Regurgitation: A Rapid "
         "Meta-Analysis of Randomised Evidence (2025):  A Rapid Meta-Analysis of "
         "Randomised Evidence (2025)"):
            ("Transcatheter Treatment for Severe Symptomatic Tricuspid Regurgitation: A "
             "Rapid Meta-Analysis of Randomised Evidence (2025)"),
    }
    for raw, want in cases.items():
        assert ojs._dedupe_title(raw) == want


def test_dedupe_title_preserves_legitimate_titles():
    from metapaper import ojs
    # a genuine multi-part title whose clauses do NOT recur must be untouched
    keep = [
        "Sotagliflozin SGLT1/2i: A Transparent Living Meta-Analysis v13",
        "Rigorous Bivariate Synthesis of Benefit-Risk Profiles for Direct Oral "
        "Anticoagulants in Atrial Fibrillation",
        "JAK Inhibitors in Rheumatoid Arthritis: Living Meta-Analysis",
        "Diabetes Care: Evidence and Practice: Future Directions",
    ]
    for t in keep:
        assert ojs._dedupe_title(t) == t

# --- structured-abstract sectioning: clean section separation, no text loss --
def _seg_words(segs):
    import re
    import html
    out = []
    for lbl, tx in segs:
        for s in (lbl, tx):
            s = html.unescape(s)
            out += re.findall(r"[A-Za-z0-9]+", s.lower())
    return out


def test_parse_abstract_keeps_pre_label_text():
    """A clause before the first label must NOT be dropped (regression: SID 5's
    whole Background paragraph and SID 86's intro were being silently lost)."""
    from metapaper import ojs
    desc = ("Abstract:Background: First paragraph of real content here that must "
            "survive. Methods: We did the thing carefully and in detail. "
            "Conclusions: It worked as expected overall.")
    segs, structured = ojs.parse_abstract(desc)
    assert structured
    labels = [l for l, _ in segs]
    assert labels == ["Background", "Methods", "Conclusions"]
    joined = " ".join(t for _, t in segs)
    assert "First paragraph of real content" in joined        # nothing dropped
    # every source word (minus the redundant leading 'Abstract' label) is present
    src = _seg_words([("", desc.split(":", 1)[1])])
    got = _seg_words(segs)
    for w in set(src):
        assert got.count(w) >= src.count(w), w


def test_parse_abstract_strips_redundant_leading_abstract():
    """The body must not open with a duplicated 'Abstract' word, including the
    glued 'AbstractBackground:' form (regression: SID 6)."""
    from metapaper import ojs
    for desc in ("AbstractBackground: A glued opener. Methods: m. Results: r.",
                 "Abstract\nC-STREAM is a method. It does things. And more things."):
        segs, _ = ojs.parse_abstract(desc)
        first = segs[0][1] if segs[0][0] == "" else segs[0][1]
        assert not first.lower().startswith("abstract")
    # but a genuine word that merely begins with 'Abstract...' is untouched
    segs, _ = ojs.parse_abstract("Abstraction of the model is the key idea here.")
    assert segs[0][1].startswith("Abstraction of the model")


def test_parse_abstract_decodes_and_escapes_entities():
    """HTML entities are decoded to real characters and re-escaped for the
    typesetter so a stray < > & can never break or be swallowed."""
    from metapaper import ojs
    segs, _ = ojs.parse_abstract("Risk was &gt;70% and the ratio was &lt;1 &amp; stable.")
    text = segs[0][1]
    assert "&gt;" in text and "&lt;" in text and "&amp;" in text  # escaped for reportlab
    # &nbsp; collapses to a normal space (no literal entity leaks into the body)
    nbsp_text = ojs.parse_abstract("a&nbsp;b c.")[0][0][1]
    assert "nbsp" not in nbsp_text and nbsp_text.startswith("a b")


def test_parse_abstract_unstructured_unchanged():
    """A plain abstract with no labels stays a single ('', text) segment."""
    from metapaper import ojs
    segs, structured = ojs.parse_abstract("A plain single-paragraph abstract with no "
                                          "structural labels at all in the body text.")
    assert not structured and len(segs) == 1 and segs[0][0] == ""
