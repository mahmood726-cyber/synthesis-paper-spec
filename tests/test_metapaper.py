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
