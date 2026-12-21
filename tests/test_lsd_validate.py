"""Tests for ailsa.lsd.validate (mechanical devil's-advocate checks)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from ailsa.cli.lsd import lsd
from ailsa.lsd.validate import (
    NotAnLSDFile,
    parse_lsd,
    run_checks,
    validate_file,
)
from ailsa.record.fsutil import sha256_bytes
from ailsa.record.log import read_events
from ailsa.record.workspace import create_run_dir

from .record.test_gates import DA_ID, LSD_ID, created, team

# Synthetic file: formula C4H6O2 (6 H), 2 sp2 atoms.
BASE = """\
FORM "C4H6O2"
MULT 1 C 2 0 ; 170.0
MULT 2 C 2 1 ; 130.0
MULT 3 C 3 2 ; 40.0
MULT 4 C 3 3 ; 20.0
HSQC 2 2
HSQC 3 3
HSQC 4 4
HMBC 1 4
HMBC (1 2) 3
DUPL 1
MAXS 20000
DEFF F1 "ring3"
DEFF F2 "ring4"
FEXP "NOT F1 AND NOT F2"
"""


def run(text: str, **kw):  # type: ignore[no-untyped-def]
    return run_checks(text, **kw)


def by_id(report, cid: str):  # type: ignore[no-untyped-def]
    return next(c for c in report.checks if c.id == cid)


def test_base_file_passes_all_critical() -> None:
    r = run(BASE)
    assert r.exit_code() == 0, [c for c in r.checks if c.status == "fail"]


def test_md5_matches_file_bytes(tmp_path: Path) -> None:
    p = tmp_path / "c.lsd"
    p.write_bytes(BASE.encode())
    r = validate_file(p)
    assert r.md5 == hashlib.md5(BASE.encode()).hexdigest()
    assert r.to_dict()["md5"] == r.md5


def test_not_an_lsd_file() -> None:
    with pytest.raises(NotAnLSDFile):
        parse_lsd("hello\nworld\n")


def test_ring_exclusion_missing_f2_is_a_warning() -> None:
    r = run(BASE.replace('DEFF F2 "ring4"\n', ""))
    c = by_id(r, "ring-exclusion")
    assert c.status == "fail" and c.severity == "WARNING"
    assert "ring exclusion not active" in c.message


def test_file_without_any_filter_passes_critical_checks() -> None:
    bare = BASE.replace('DEFF F1 "ring3"\nDEFF F2 "ring4"\nFEXP "NOT F1 AND NOT F2"\n', "")
    r = run(bare)
    assert by_id(r, "ring-exclusion").severity == "WARNING"
    assert by_id(r, "filter-expression").status == "pass"
    assert r.exit_code() == 0


def test_deff_without_fexp_is_critical() -> None:
    r = run(BASE.replace('FEXP "NOT F1 AND NOT F2"\n', ""))
    c = by_id(r, "filter-expression")
    assert c.status == "fail" and c.severity == "CRITICAL" and "F1, F2" in c.message


def test_ring_exclusion_deff_not() -> None:
    r = run(BASE + "DEFF NOT C1CC1\n")
    c = by_id(r, "ring-exclusion")
    assert c.status == "fail" and "DEFF NOT" in c.message
    assert c.lines == [16]


def test_filter_expression_two_fexp() -> None:
    r = run(BASE + 'FEXP "F3"\n')
    c = by_id(r, "filter-expression")
    assert c.status == "fail" and "402" in c.message


def test_filter_expression_missing_not() -> None:
    r = run(BASE.replace("NOT F1 AND NOT F2", "NOT F1"))
    assert by_id(r, "filter-expression").status == "fail"


def test_filter_expression_matches_whole_filter_names() -> None:
    wrong = BASE.replace("NOT F1 AND NOT F2", "NOT F10 AND NOT F2")
    assert by_id(run(wrong), "filter-expression").status == "fail"
    de_morgan = BASE.replace("NOT F1 AND NOT F2", "NOT (F1 OR F2)")
    assert by_id(run(de_morgan), "filter-expression").status == "pass"
    not_equivalent = BASE.replace("NOT F1 AND NOT F2", "NOT (F1 AND F2)")
    assert by_id(run(not_equivalent), "filter-expression").status == "fail"


def test_previous_ring_block_compares_whole_names() -> None:
    lost = PREV.replace("NOT F1 AND NOT F2", "NOT F10 AND NOT F2")
    c = by_id(run(lost, previous_text=PREV), "previous-constraints-kept")
    assert c.status == "fail" and "FEXP lost" in c.message
    kept = PREV.replace("NOT F1 AND NOT F2", "NOT (F1 OR F2)")
    assert by_id(run(kept, previous_text=PREV), "previous-constraints-kept").status == "pass"


def test_filter_expression_fragment_not_named() -> None:
    r = run(BASE + 'DEFF F3 "frag.sst"\n')
    c = by_id(r, "filter-expression")
    assert c.status == "fail" and "F3" in c.message


def test_fragment_files(tmp_path: Path) -> None:
    text = BASE.replace("NOT F1 AND NOT F2", "F3 AND NOT F1 AND NOT F2") + 'DEFF F3 "frag.sst"\n'
    p = tmp_path / "c.lsd"
    p.write_text(text)
    r = validate_file(p)
    assert by_id(r, "fragment-files").status == "fail"  # file absent
    (tmp_path / "frag.sst").write_text("; no commands\n")
    assert by_id(validate_file(p), "fragment-files").status == "fail"  # no SSTR
    (tmp_path / "frag.sst").write_text("SSTR S1 C 2 (0 1)\n")
    assert by_id(validate_file(p), "fragment-files").status == "pass"


def test_fragment_files_inventory_applied_without_deff() -> None:
    inv = {"deff_fexp": {"status": "applied"}}
    assert by_id(run(BASE, inventory=inv), "fragment-files").status == "fail"
    assert by_id(run(BASE, inventory={"deff_fexp": None}), "fragment-files").status == "pass"


def test_sp2_parity() -> None:
    assert by_id(run(BASE), "sp2-parity").status == "pass"
    odd = BASE.replace("MULT 3 C 3 2", "MULT 3 C 2 2")
    c = by_id(run(odd), "sp2-parity")
    assert c.status == "fail" and "1, 2, 3" in c.message


def test_h_budget_from_form_and_argument() -> None:
    assert by_id(run(BASE), "h-budget").status == "pass"
    c = by_id(run(BASE, formula="C4H8O2"), "h-budget")
    assert c.status == "fail" and "6" in c.message and "8" in c.message


def test_h_budget_without_formula_fails() -> None:
    c = by_id(run(BASE.replace('FORM "C4H6O2"\n', "")), "h-budget")
    assert c.status == "fail" and c.severity == "CRITICAL"
    assert "no molecular formula" in c.message


def test_h_budget_junk_formula() -> None:
    assert by_id(run(BASE, formula="xx!"), "h-budget").status == "fail"


def test_hsqc_unique() -> None:
    c = by_id(run(BASE + "HSQC 2 2\n"), "hsqc-unique")
    assert c.status == "fail" and len(c.lines) == 2


def test_hmbc_h_declared_plain_ranged_grouped() -> None:
    ok = BASE + "HMBC 1 4 2 4\n"  # H side 4 (declared), not the range end
    assert by_id(run(ok), "hmbc-h-declared").status == "pass"
    bad = BASE + "HMBC 1 9 2 4\n"  # H side 9 undeclared
    assert by_id(run(bad), "hmbc-h-declared").status == "fail"
    grouped_bad = BASE + "HMBC (3 4) 9 ; comment 2\n"
    assert by_id(run(grouped_bad), "hmbc-h-declared").status == "fail"
    comment = BASE + "HMBC 1 3 ; trailing 77\n"
    assert by_id(run(comment), "hmbc-h-declared").status == "pass"


def test_hmbc_atoms_defined() -> None:
    assert by_id(run(BASE), "hmbc-atoms-defined").status == "pass"
    c = by_id(run(BASE + "HMBC (3 9) 2\n"), "hmbc-atoms-defined")
    assert c.status == "fail" and "9" in c.message


def test_correlation_order() -> None:
    assert by_id(run(BASE), "correlation-order").status == "pass"
    swapped = BASE.replace("HMBC 1 4\n", "").replace("HSQC 2 2\n", "HMBC 1 4\nHSQC 2 2\n")
    c = by_id(run(swapped), "correlation-order")
    assert c.status == "fail" and c.severity == "WARNING"


def test_ranking_prerequisites() -> None:
    assert by_id(run(BASE), "ranking-prerequisites").status == "pass"
    assert by_id(run(BASE.replace("DUPL 1\n", "")), "ranking-prerequisites").status == "fail"
    assert by_id(run(BASE.replace("MAXS 20000\n", "")), "ranking-prerequisites").status == "fail"
    assert by_id(run(BASE.replace("; 40.0", "; CH2")), "ranking-prerequisites").status == "fail"


def test_elim_usage() -> None:
    assert by_id(run(BASE), "elim-usage").status == "pass"
    c = by_id(run(BASE + "ELIM 1 2\n", iteration=1), "elim-usage")
    assert c.status == "fail" and "iteration 1" in c.message
    assert by_id(run(BASE + "ELIM 1 2\n", iteration=2), "elim-usage").status == "pass"
    assert by_id(run(BASE + "ELIM 4 2\n", iteration=2), "elim-usage").status == "fail"
    ranged = BASE + "HMBC 1 4 2 4\nELIM 1 2\n"
    assert by_id(run(ranged, iteration=2), "elim-usage").status == "fail"
    # LSD never drops a COSY line (a fixed bond), so a plain equivalence COSY is no ELIM risk
    plain = BASE + "COSY 3 4 ; equiv-pair\nELIM 1 2\n"
    assert by_id(run(plain, iteration=2), "elim-usage").status == "pass"
    protected = BASE + "COSY 3 4 3 3 ; equiv-pair\nELIM 1 2\n"
    assert by_id(run(protected, iteration=2), "elim-usage").status == "pass"
    unknown = by_id(run(BASE + "ELIM 1 2\n"), "elim-usage")
    assert "not evaluated" in unknown.message



# Path lengths as LSD 3.5.3 reads them (measured 2026-12-21 on a fixed butane chain where
# C1 and H4 are always four bonds apart; found by the weblucy lane):
# - a range above 3 bonds (or open, upper bound 0) counts only up to 3 bonds unless an ELIM
#   with at least one exception is present; ELIM 0 x counts as no ELIM;
# - an exact path length of 4 or more without such an ELIM stops LSD (error 293);
# - an upper bound or exact length above the ELIM bond limit stops LSD (error 257);
# - an HMBC range met beyond 3 bonds uses up one ELIM exception per atom pair, and so does a
#   COSY met beyond 4 bonds (neither in the manual; two ranged lines on one pair, C1-H4 and
#   C4-H1, use one exception, on two pairs two).


def test_path_lengths_hmbc_range_without_elim() -> None:
    assert by_id(run(BASE), "path-lengths").status == "pass"
    assert by_id(run(BASE + "HMBC 1 4 2 3\n"), "path-lengths").status == "pass"
    for extra in ("HMBC 1 4 2 4\n", "HMBC 1 4 2 0\n", "HMBC (1 2) 4 2 4\n"):
        c = by_id(run(BASE + extra), "path-lengths")
        assert c.status == "fail" and c.severity == "CRITICAL", extra
        assert "3 bonds" in c.message and c.lines, extra
    zero = by_id(run(BASE + "HMBC 1 4 2 4\nELIM 0 4\n"), "path-lengths")
    assert zero.status == "fail" and "0 exceptions" in zero.message
    for ok in ("HMBC 1 4 2 4\nELIM 1 4\n", "HMBC 1 4 2 4\nELIM 1 0\n",
               "HMBC 1 4 2 0\nELIM 1 4\n", "HMBC 1 4 4\nELIM 1 0\n"):
        assert by_id(run(BASE + ok), "path-lengths").status == "pass", ok


def test_path_lengths_cases_that_stop_lsd() -> None:
    exact = by_id(run(BASE + "HMBC 1 4 4\n"), "path-lengths")
    assert exact.status == "fail" and "293" in exact.message
    for extra in ("HMBC 1 4 5\nELIM 1 4\n", "HMBC 1 4 2 5\nELIM 1 4\n"):
        c = by_id(run(BASE + extra), "path-lengths")
        assert c.status == "fail" and "257" in c.message, extra


def test_elim_budget_counts_long_range_pairs() -> None:
    """Ranged HMBC beyond 3 bonds and COSY beyond 4 bonds draw on one ELIM budget, per atom pair."""
    assert by_id(run(BASE + "COSY 3 4 3 4\n"), "elim-budget").status == "pass"
    one = by_id(run(BASE + "COSY 3 4 3 5\n"), "elim-budget")
    assert one.status == "fail" and one.severity == "WARNING"
    cosy2 = BASE + "COSY 3 4 3 5\nCOSY 2 3 3 5\n"
    c = by_id(run(cosy2 + "ELIM 1 5\n", iteration=2), "elim-budget")
    assert c.status == "fail" and "2" in c.message and len(c.lines) == 2
    assert by_id(run(cosy2 + "ELIM 2 5\n", iteration=2), "elim-budget").status == "pass"
    # two ranged HMBC on two pairs need two exceptions; the same pair both ways needs one
    two = BASE + "HMBC 1 4 2 4\nHMBC 2 3 2 4\n"
    assert by_id(run(two + "ELIM 1 4\n", iteration=2), "elim-budget").status == "fail"
    assert by_id(run(two + "ELIM 2 4\n", iteration=2), "elim-budget").status == "pass"
    same = BASE + "HMBC 1 4 2 4\nHMBC 4 1 2 4\nELIM 1 4\n"
    assert by_id(run(same, iteration=2), "elim-budget").status == "pass"
    mixed = BASE + "HMBC 1 4 2 4\nCOSY 3 4 3 5\nELIM 1 5\n"
    assert by_id(run(mixed, iteration=2), "elim-budget").status == "fail"
    # an HMBC and a COSY on the same two atoms are one pair for LSD (one exception)
    merged = BASE + "HMBC 1 4 2 4\nCOSY 1 4 3 5\nELIM 1 5\n"
    assert by_id(run(merged, iteration=2), "elim-budget").status == "pass"



def test_inventory_present() -> None:
    assert by_id(run(BASE), "inventory-present").status == "fail"
    assert by_id(run(BASE), "inventory-present").severity == "WARNING"
    c = by_id(run(BASE, inventory_error="bad json"), "inventory-present")
    assert c.status == "fail" and c.severity == "CRITICAL"
    assert by_id(run(BASE, inventory={"iteration": 1}), "inventory-present").status == "pass"


def test_exit_code_only_critical() -> None:
    r = run(BASE.replace("DUPL 1\n", ""))  # WARNING only
    assert r.exit_code() == 0
    assert r.summary()["warning"] >= 1


# --- diff and inventory checks (iteration > 1) ----------------------------

PREV = BASE + "BOND 1 2\nCOSY 3 4 3 3 ; equiv-pair\nPROP 3 C\n"


def test_previous_file_required_after_iteration_one() -> None:
    assert by_id(run(BASE, iteration=2), "previous-file").status == "fail"
    assert by_id(run(BASE, iteration=1), "previous-file").status == "pass"
    ok = run(BASE, iteration=2, previous_text=BASE)
    assert by_id(ok, "previous-file").status == "pass"


def test_previous_constraints_kept() -> None:
    assert by_id(run(BASE), "previous-constraints-kept").status == "skip"
    assert by_id(run(PREV, previous_text=PREV), "previous-constraints-kept").status == "pass"
    lost_bond = by_id(run(BASE, previous_text=PREV), "previous-constraints-kept")
    assert lost_bond.status == "fail" and "BOND" in lost_bond.message
    changed = by_id(run(PREV.replace("HSQC 4 4\n", ""), previous_text=PREV),
                    "previous-constraints-kept")
    assert changed.status == "fail" and "HSQC" in changed.message
    lost_ring = by_id(run(PREV.replace('DEFF F2 "ring4"\n', ""), previous_text=PREV),
                      "previous-constraints-kept")
    assert lost_ring.status == "fail"
    lost_fexp = by_id(run(PREV.replace("NOT F1 AND NOT F2", "NOT F1"), previous_text=PREV),
                      "previous-constraints-kept")
    assert lost_fexp.status == "fail"
    lost_group = by_id(run(PREV.replace("HMBC (1 2) 3", "HMBC 1 3"), previous_text=PREV),
                       "previous-constraints-kept")
    assert lost_group.status == "fail"


def test_previous_soft_counts() -> None:
    assert by_id(run(BASE), "previous-soft-counts").status == "skip"
    c = by_id(run(BASE, previous_text=PREV), "previous-soft-counts")
    assert c.status == "fail" and c.severity == "WARNING"
    fewer_hmbc = by_id(run(BASE.replace("HMBC 1 4\n", ""), previous_text=BASE),
                       "previous-soft-counts")
    assert fewer_hmbc.status == "fail"


def _inv(**kw):  # type: ignore[no-untyped-def]
    inv = {"iteration": 2, "mult_count": 4, "hsqc_count": 3, "hmbc_total": 2,
           "ring_exclusion_enabled": True, "bond_constraints": [],
           "grouped_hmbc": ["HMBC (1 2) 3"], "cosy_equiv_pairs": []}
    inv.update(kw)
    return inv


def test_inventory_accuracy() -> None:
    assert by_id(run(BASE), "inventory-accuracy").status == "skip"
    assert by_id(run(BASE, inventory=_inv()), "inventory-accuracy").status == "pass"
    for bad in ({"mult_count": 5}, {"hsqc_count": 2}, {"hmbc_total": 9},
                {"bond_constraints": ["1 2"]}, {"grouped_hmbc": []},
                {"cosy_equiv_pairs": ["3 4"]}, {"ring_exclusion_enabled": False},
                {"deff_fexp": {"status": "applied"}},
                {"deff_fexp": {"status": "none"}}):
        text = BASE + 'DEFF F3 "x.sst"\n' if bad == {"deff_fexp": {"status": "none"}} else BASE
        c = by_id(run(text, inventory=_inv(**bad)), "inventory-accuracy")
        assert c.status == "fail", bad
        assert c.severity == "CRITICAL"


def test_inventory_regression() -> None:
    assert by_id(run(BASE, inventory=_inv()), "inventory-regression").status == "skip"
    prev = _inv(bond_constraints=["1 2"], cosy_equiv_pairs=["3 4"])
    ok = run(BASE, inventory=_inv(bond_constraints=["1 2"], cosy_equiv_pairs=["3 4"]),
             previous_inventory=prev)
    assert by_id(ok, "inventory-regression").status == "pass"
    for cur in (_inv(mult_count=3), _inv(hmbc_total=1),
                _inv(ring_exclusion_enabled=False), _inv()):
        c = by_id(run(BASE, inventory=cur, previous_inventory=prev), "inventory-regression")
        assert c.status == "fail", cur
    applied = _inv(deff_fexp={"status": "applied"})
    disc = _inv(deff_fexp={"status": "discarded"})
    c = by_id(run(BASE, inventory=disc, previous_inventory=applied), "inventory-regression")
    assert c.status == "pass" and "INFO" in c.message
    gone = by_id(run(BASE, inventory=_inv(), previous_inventory=applied), "inventory-regression")
    assert gone.status == "fail"


PROP_FILE = BASE.replace("MULT 4 C 3 3", "MULT 4 O 3 3").replace(
    'FORM "C4H6O2"', 'FORM "C3H6O1"'
) + "BOND 3 4\n"


def test_prop_evidence() -> None:
    assert by_id(run(BASE), "prop-evidence").status == "pass"
    c = by_id(run(PROP_FILE), "prop-evidence")
    assert c.status == "skip" and "BOND 3 4" in c.message
    typical = _inv(applied_from_detection=["BOND 3 4: O neighbour, constraint_type typical"])
    assert by_id(run(PROP_FILE, inventory=typical), "prop-evidence").status == "fail"
    renorm = _inv(applied_from_detection=[
        {"constraint": "BOND 3 4", "cited_frequency": 0.9, "raw_frequency": 0.4}])
    assert by_id(run(PROP_FILE, inventory=renorm), "prop-evidence").status == "fail"
    fine = _inv(applied_from_detection=["BOND 3 4: HMBC evidence"])
    assert by_id(run(PROP_FILE, inventory=fine), "prop-evidence").status == "pass"


def test_prop_evidence_lists_carbonyl_bonds_with_facts() -> None:
    # No carbonyl exemption in the tool: the BOND is listed with the raw facts and the
    # devil's advocate applies the exception.
    text = BASE.replace("MULT 4 C 3 3", "MULT 4 O 2 0") + "BOND 1 4\n"
    c = by_id(run(text), "prop-evidence")
    assert c.status == "skip" and "BOND 1 4" in c.message
    fact = next(d for d in c.details if d["kind"] == "BOND")
    carbon = next(a for a in fact["atoms"] if a["element"] == "C")
    assert carbon == {"atom": 1, "element": "C", "h": 0, "hybridisation": 2, "shift": 170.0}
    oxygen = next(a for a in fact["atoms"] if a["element"] == "O")
    assert (oxygen["atom"], oxygen["h"], oxygen["hybridisation"]) == (4, 0, 2)


def test_prop_evidence_bond_from_aromatic_c_o_is_listed() -> None:
    text = BASE.replace("170.0", "158.4").replace("MULT 4 C 3 3", "MULT 4 O 3 1") + "BOND 1 4\n"
    c = by_id(run(text), "prop-evidence")
    assert c.status == "skip" and "158.4 ppm" in c.message


# BASE plus an oxygen (atom 5) for the list forms LSD uses in PROP.
OXY = BASE + "MULT 5 O 3 0 ; ether O\n"


@pytest.mark.parametrize(
    "lists",
    [
        "ELEM L2 O\n",
        "LIST L2 5\n",
        "HETE L2\n",
        "ELEM L1 O\nLIST L3 2\nUNIO L1 L3 L2\n",
        "GREQ L2 5\n",
    ],
    ids=["elem", "list", "hete", "unio", "greq"],
)
def test_prop_with_heteroatom_neighbour_list_is_listed(lists: str) -> None:
    c = by_id(run(OXY + lists + "PROP 4 1 L2\n"), "prop-evidence")
    assert c.status == "skip", c.message  # listed; no inventory, the devil's advocate decides
    assert "PROP 4 1 L2" in c.message
    fact = next(d for d in c.details if d["text"] == "PROP 4 1 L2")
    assert "O" in fact["neighbour_elements"]
    assert 5 in fact["neighbour_atoms"]
    assert fact["atoms"] == [4] and fact["count"] == 1 and fact["sign"] == ""


def test_prop_with_carbon_neighbour_list_is_not_listed() -> None:
    c = by_id(run(OXY + "CARB L1\nPROP 4 0 L1\n"), "prop-evidence")
    assert c.status == "pass", c.message


def test_prop_lists_are_resolved_in_file_order() -> None:
    hetero_then_carbon = OXY + "ELEM L1 O\nPROP 4 1 L1 +\nCARB L1\n"
    carbon_then_hetero = OXY + "CARB L1\nPROP 4 1 L1\nELEM L1 O\n"
    assert by_id(run(hetero_then_carbon), "prop-evidence").status == "skip"
    assert by_id(run(carbon_then_hetero), "prop-evidence").status == "pass"


@pytest.mark.parametrize(
    "tail",
    [
        "PROP 4 1 L7\n",  # list never defined
        "PROP 4 1 L1\nELEM L1 O\n",  # defined only after the PROP
        "PROP 4 1 O\n",  # a literal element symbol is not LSD syntax
        "PROP 4 C\n",  # too few fields
        "ELEM L1 O\nPROP 9 1 L1\n",  # atom 9 is not a MULT atom
        "LIST L1 5 99\nPROP 4 1 L1\n",  # a list that names an undefined atom
    ],
)
def test_unresolvable_prop_fails(tail: str) -> None:
    c = by_id(run(OXY + tail), "prop-evidence")
    assert c.status == "fail" and c.severity == "CRITICAL", c.message
    assert any("unresolved" in d for d in c.details)


def test_prop_inventory_subchecks_use_the_resolved_line() -> None:
    text = OXY + "ELEM L2 O\nPROP 4 1 L2\n"
    typical = _inv(applied_from_detection=["PROP 4 1 L2: O neighbour, constraint_type typical"])
    assert by_id(run(text, inventory=typical), "prop-evidence").status == "fail"
    fine = _inv(applied_from_detection=["PROP 4 1 L2: HMBC evidence"])
    c = by_id(run(text, inventory=fine), "prop-evidence")
    assert c.status == "pass" and "PROP 4 1 L2" in c.message


def test_prop_details_reach_the_json() -> None:
    d = run(OXY + "ELEM L2 O\nPROP 4 1 L2\n").to_dict()
    check = next(c for c in d["checks"] if c["id"] == "prop-evidence")
    assert check["details"][0]["neighbour_list"] == "L2"
    assert "details" not in next(c for c in d["checks"] if c["id"] == "sp2-parity")


# --- the devil's advocate approval (gate 1 input) -------------------------------------------


@pytest.fixture
def new_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[str, Path]:
    ws = tmp_path / "ws"
    monkeypatch.setenv("AILSA_WORKSPACE", str(ws))
    monkeypatch.setenv("AILSA_CONFIG", str(tmp_path / "config.json"))
    for name in ("AILSA_RUN_DIR", "AILSA_REQUIRE_RUN", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    return create_run_dir(ws, "fixture")


CRITICAL_TEXT = BASE.replace("HSQC 2 2\n", "HSQC 2 2\nHSQC 2 9\n")


def _setup(
    new_run: tuple[str, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    text: str,
    skill: str | None = "ailsa",
    agent: str | None = DA_ID,
) -> tuple[Path, Path]:
    _, run_dir = new_run
    created(run_dir, skill)
    team(run_dir)
    f = tmp_path / "c.lsd"
    f.write_text(text)
    monkeypatch.setenv("AILSA_RUN_DIR", str(run_dir))
    if agent is None:
        monkeypatch.delenv("AILSA_AGENT_ID", raising=False)
    else:
        monkeypatch.setenv("AILSA_AGENT_ID", agent)
    return run_dir, f


def _of(run_dir: Path, type_: str) -> list[dict]:  # type: ignore[type-arg]
    return [e["payload"] for e in read_events(run_dir)["events"] if e["type"] == type_]


def test_da_approves_clean_file(new_run, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir, f = _setup(new_run, tmp_path, monkeypatch, BASE)
    res = CliRunner().invoke(lsd, ["validate", str(f), "--approve"])
    assert res.exit_code == 0, res.output
    (v,) = _of(run_dir, "validation.result")
    assert v["validator"] == "ailsa lsd validate" and v["verdict"] == "clean"
    assert v["check_ids"] == "" and v["lsd_sha256"] == sha256_bytes(BASE.encode())
    (g,) = _of(run_dir, "gate.result")
    assert g["gate"] == "solver-input" and g["verdict"] == "approved"
    assert g["lsd_sha256"] == v["lsd_sha256"] and g["overridden"] == [] and g["reason"] is None


@pytest.mark.parametrize("agent", [LSD_ID, "main"])
def test_other_roles_refused(new_run, tmp_path, monkeypatch, agent) -> None:  # type: ignore[no-untyped-def]
    run_dir, f = _setup(new_run, tmp_path, monkeypatch, BASE, agent=agent)
    res = CliRunner().invoke(lsd, ["validate", str(f), "--approve"])
    assert res.exit_code == 3
    assert "only the devil's advocate approves a solver input" in res.output
    verdicts = [g["verdict"] for g in _of(run_dir, "gate.result")]
    assert verdicts == ["refused"]


def test_unattributed_warns(new_run, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir, f = _setup(new_run, tmp_path, monkeypatch, BASE, agent=None)
    res = CliRunner().invoke(lsd, ["validate", str(f), "--approve"])
    assert res.exit_code == 0, res.output
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["approved"]
    assert "gate_unattributed" in [w["code"] for w in _of(run_dir, "warning.raised")]


def test_critical_needs_reason(new_run, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir, f = _setup(new_run, tmp_path, monkeypatch, CRITICAL_TEXT)
    res = CliRunner().invoke(lsd, ["validate", str(f), "--approve"])
    assert res.exit_code == 3
    assert "hsqc-unique" in res.output and "--override-reason" in res.output
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["refused"]
    assert _of(run_dir, "validation.result")[0]["verdict"] == "critical"


def test_critical_with_reason_approved(new_run, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir, f = _setup(new_run, tmp_path, monkeypatch, CRITICAL_TEXT)
    res = CliRunner().invoke(
        lsd, ["validate", str(f), "--approve", "--override-reason", "duplicate is intended"]
    )
    assert res.exit_code == 1  # the report stays honest
    (g,) = _of(run_dir, "gate.result")
    assert g["verdict"] == "approved" and g["overridden"] == ["hsqc-unique"]
    assert g["reason"] == "duplicate is intended"


def test_without_approve_only_validation_result(new_run, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir, f = _setup(new_run, tmp_path, monkeypatch, CRITICAL_TEXT)
    res = CliRunner().invoke(lsd, ["validate", str(f)])
    assert res.exit_code == 1
    assert len(_of(run_dir, "validation.result")) == 1
    assert _of(run_dir, "gate.result") == []


def test_non_frontier_run_records_without_role_rule(new_run, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir, f = _setup(new_run, tmp_path, monkeypatch, BASE, skill="ailsa-lite", agent=LSD_ID)
    res = CliRunner().invoke(lsd, ["validate", str(f), "--approve"])
    assert res.exit_code == 0, res.output
    assert [g["verdict"] for g in _of(run_dir, "gate.result")] == ["approved"]


def test_outside_a_run(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    for name in ("AILSA_RUN_DIR", "AILSA_REQUIRE_RUN", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AILSA_WORKSPACE", str(tmp_path / "ws"))
    monkeypatch.chdir(tmp_path)
    f = tmp_path / "c.lsd"
    f.write_text(BASE)
    res = CliRunner().invoke(lsd, ["validate", str(f), "--approve", "--format", "json"])
    assert res.exit_code == 0
    assert "no active run: approval not recorded" in res.output
    assert json.loads(res.stdout.split("\nailsa:")[0])["md5"]


# --- every review is recorded, with the reviewer's role (D-14) ------------------------------


@pytest.mark.parametrize(
    ("agent", "role"), [(DA_ID, "devils-advocate"), (LSD_ID, "lsd-engineer"), (None, None)]
)
def test_validation_result_carries_the_role(new_run, tmp_path, monkeypatch, agent, role) -> None:  # type: ignore[no-untyped-def]
    run_dir, f = _setup(new_run, tmp_path, monkeypatch, BASE, agent=agent)
    res = CliRunner().invoke(lsd, ["validate", str(f)])
    assert res.exit_code == 0, res.output
    (v,) = _of(run_dir, "validation.result")
    if role is None:
        assert "role" not in v
    else:
        assert v["role"] == role


def test_unreadable_path_is_recorded(new_run, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir, _ = _setup(new_run, tmp_path, monkeypatch, BASE)
    res = CliRunner().invoke(lsd, ["validate", str(tmp_path / "missing.lsd"), "--approve"])
    assert res.exit_code == 2
    (v,) = _of(run_dir, "validation.result")
    assert v["verdict"] == "unreadable" and v["checks"] == [] and v["check_ids"] == ""
    assert v["error"] and v["role"] == "devils-advocate" and "lsd_sha256" not in v
    assert _of(run_dir, "gate.result") == []


def test_non_lsd_file_is_recorded_as_unreadable(new_run, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run_dir, _ = _setup(new_run, tmp_path, monkeypatch, BASE)
    junk = tmp_path / "junk.txt"
    junk.write_text("hello, this is not an LSD file\n")
    res = CliRunner().invoke(lsd, ["validate", str(junk)])
    assert res.exit_code == 2
    (v,) = _of(run_dir, "validation.result")
    assert v["verdict"] == "unreadable"
    assert v["lsd_sha256"] == sha256_bytes(junk.read_bytes())
    assert _of(run_dir, "gate.result") == []


def test_unreadable_outside_a_run_records_nothing(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    for name in ("AILSA_RUN_DIR", "AILSA_REQUIRE_RUN", "CLAUDE_CODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AILSA_WORKSPACE", str(tmp_path / "ws"))
    monkeypatch.chdir(tmp_path)
    res = CliRunner().invoke(lsd, ["validate", str(tmp_path / "missing.lsd")])
    assert res.exit_code == 2
    assert not (tmp_path / "ws").exists()
