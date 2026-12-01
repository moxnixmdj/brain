#!/usr/bin/env python3
"""Regression tests for the unified runtime: the convention, the census, and the gate.

These test the *measurement apparatus*, not the capabilities it measures. The properties
worth pinning down are the ones whose violation produced the 7/7-vs-0/10 failure:

* an unmeasured factor never rounds up to 1.0;
* a hang and a crash are different statuses, and neither is silently dropped;
* a refusal is not a defect;
* a counter never goes up because it ran again;
* a confidence bound never decreases as evidence grows.

Each test is written so that breaking the rule breaks the test, rather than so that the
implementation happens to satisfy it.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from canonical.unified_runtime import frontier_v1 as F
from canonical.unified_runtime import repair_fixtures_v1 as RF
from canonical.unified_runtime import spine_v1 as S

ROOT = pathlib.Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------------------
# The calling convention
# --------------------------------------------------------------------------------------
def test_signature_resolution_reads_ast_not_behaviour():
    """A module that would block on import still resolves, because nothing is imported."""
    sig = S.signature_of(ROOT / "canonical/runtime/bound_capabilities/archive_tarfile.py")
    assert sig["entrypoint"] == "run"
    assert sig["positional"] == 2          # (args, root)


def test_bind_passes_args_then_root_for_the_two_argument_convention():
    pos, kw = S._bind({"positional": 2, "keyword_only": []}, {"a": 1}, ROOT)
    assert pos[0] == {"a": 1}
    assert pos[1] == ROOT
    assert kw == {}


def test_bind_passes_nothing_for_a_zero_argument_entrypoint():
    pos, kw = S._bind({"positional": 0, "keyword_only": []}, {}, ROOT)
    assert pos == [] and kw == {}


def test_bind_satisfies_the_keyword_only_root_spelling():
    pos, kw = S._bind({"positional": 1, "keyword_only": ["repo_root"]}, {}, ROOT)
    assert pos == [{}]
    assert kw == {"repo_root": ROOT}


def test_invoke_reports_a_missing_target_instead_of_raising():
    env = S.invoke("canonical/does_not_exist_anywhere_v1.py", {})
    assert env["ok"] is False
    assert env["status"] == S.STATUS_NO_ENTRYPOINT
    assert env["spend_usd"] == 0.0


def test_invoke_envelope_always_carries_zero_credit():
    env = S.invoke("canonical/runtime/assurance_closure_adversary_v1.py", {}, root=ROOT, timeout_s=60)
    assert env["spend_usd"] == 0.0
    assert env["network_calls"] == 0
    assert env["schema"] == S.SCHEMA


# --------------------------------------------------------------------------------------
# The census: refusal is not defect, substrate is not defect, hang is not absence
# --------------------------------------------------------------------------------------
def test_census_counts_every_module_in_a_fixed_denominator():
    rep = S.census(ROOT, limit=60)
    assert rep["modules"] == len(rep["rows"])
    assert rep["with_entrypoint"] + rep["no_entrypoint"] == rep["modules"]


def test_census_refuses_to_claim_callable_means_working():
    rep = S.census(ROOT, limit=30)
    assert "not evidence the call works" in rep["claim_limit"]


def test_statuses_are_distinct_so_a_crash_cannot_read_as_a_no():
    statuses = {S.STATUS_OK, S.STATUS_FAIL_CLOSED, S.STATUS_CRASHED, S.STATUS_TIMEOUT,
                S.STATUS_BLOCKED, S.STATUS_NO_ENTRYPOINT, S.STATUS_FAILED_IN_TRUTH}
    assert len(statuses) == 7


# --------------------------------------------------------------------------------------
# Repair fixtures: five outcomes, and never a number for a test that did not run
# --------------------------------------------------------------------------------------
def test_fixture_without_a_host_module_is_refused_not_scored():
    """A fixture whose file cannot be placed would test the released wheel, not the fixture."""
    fake = {"name": "nope", "dir": str(ROOT / "canonical/tests/fixtures/historical_repair_projects_v1/bits_capacity"),
            "before": True, "after": True, "tests": True, "tests_sha256": None}
    original = RF._resolve_case_path
    try:
        RF._resolve_case_path = lambda *a, **k: {}
        result = RF.run_fixture(fake)
    finally:
        RF._resolve_case_path = original
    assert result["status"] == RF.STATUS_NO_MODULE_PATH
    assert result["reproduced"] is False
    assert result["pre_rc"] is None and result["post_rc"] is None


def test_repair_statuses_do_not_collapse_into_boolean():
    assert RF.STATUS_REPRODUCED != RF.STATUS_NOT_A_BUG
    assert RF.STATUS_BLOCKED not in (RF.STATUS_REPRODUCED, RF.STATUS_NOT_MEASURING)


# --------------------------------------------------------------------------------------
# The gate: the 7/7 bug, pinned
# --------------------------------------------------------------------------------------
def test_an_unknown_factor_forfeits_the_axis_instead_of_counting_as_one():
    axis = {"id": "x", "ours": {"value": 1.0}, "frontier": {"value": 0.5},
            "factors": {"coverage": 1.0, "reachability": None, "soundness": 1.0,
                        "substrate": 1.0, "fidelity": 1.0}}
    verdict = F.evaluate_axis(axis)
    assert verdict["verdict"] == "FORFEIT"
    assert verdict["expected"] is None          # not 1.0
    assert "reachability" in verdict["unknown_factors"]


def test_a_zero_factor_makes_extra_coverage_worthless():
    """This is the SWE lesson: more patches buy nothing while soundness is zero."""
    base = {"coverage": 0.06, "reachability": 1.0, "soundness": 0.0,
            "substrate": 1.0, "fidelity": 1.0}
    raised = dict(base, coverage=0.90)
    axis_a = {"id": "a", "ours": {}, "frontier": {"value": 0.98}, "factors": base}
    axis_b = {"id": "b", "ours": {}, "frontier": {"value": 0.98}, "factors": raised}
    assert F.evaluate_axis(axis_a)["expected"] == 0.0
    assert F.evaluate_axis(axis_b)["expected"] == 0.0


def test_cost_axis_is_read_in_the_right_direction():
    axis = {"id": "cost", "ours": {}, "frontier": {"value": 1.46},
            "polarity": "lower_is_better",
            "factors": {"coverage": 1.0, "reachability": 1.0, "soundness": 1.0,
                        "substrate": 1.0, "fidelity": 1.0}}
    assert F.evaluate_axis(axis)["verdict"] == "AT_OR_AHEAD"   # $1.00 < $1.46 is a win


def test_parity_is_decided_by_soundness_not_by_admission_share():
    below = F.broker_sweep(n_total=100, p_own=0.90, p_frontier=0.99)
    at = F.broker_sweep(n_total=100, p_own=0.99, p_frontier=0.99)
    assert below["at_or_ahead_at_every_share"] is False
    assert at["at_or_ahead_at_every_share"] is True


def test_cost_falls_as_admission_rises_when_parity_holds():
    sweep = F.broker_sweep(n_total=100, p_own=0.99, p_frontier=0.99)
    assert sweep["half_cost_at_admit_share"] == pytest.approx(0.5)


def test_confidence_bound_never_decreases_with_more_evidence():
    bounds = [F.clopper_pearson_lower(n, 0) for n in (4, 10, 36, 100, 400)]
    assert bounds == sorted(bounds)
    assert bounds[0] < 0.5 < bounds[-1]


def test_confidence_bound_matches_the_closed_form_for_zero_failures():
    assert F.clopper_pearson_lower(36, 0) == pytest.approx(0.05 ** (1 / 36), abs=1e-9)


def test_admissions_needed_is_a_real_number_not_rhetoric():
    need = F.admissions_needed(0.994, max_failures=0)
    trials = need["requirement"][0]["trials_needed"]
    assert trials is not None and 400 < trials < 600
    assert F.clopper_pearson_lower(trials, 0) >= 0.994
    assert F.clopper_pearson_lower(trials - 1, 0) < 0.994


def test_four_clean_admissions_do_not_demonstrate_parity():
    assert F.clopper_pearson_lower(4, 0) < 0.6


# --------------------------------------------------------------------------------------
# The flywheel: monotone, idempotent, and it names what it could not check
# --------------------------------------------------------------------------------------
def test_rerunning_the_flywheel_does_not_inflate_the_ledger():
    """Two runs against the committed ledger must both report zero new admissions."""
    first = F.run_flywheel(write=False)
    second = F.run_flywheel(write=False)
    assert first["new_admissions"] == 0, "the ledger already contains these repairs"
    assert second["new_admissions"] == 0
    assert second["ledger"]["admissions"] == first["ledger"]["admissions"]


def test_admissions_and_abstentions_are_both_recorded_and_disjoint():
    adm = json.loads(F.ADMISSIONS_PATH.read_text())["entries"]
    ab = json.loads(F.ABSTENTIONS_PATH.read_text())["entries"]
    assert set(adm).isdisjoint(set(ab))


def test_gate_report_is_allowed_to_contain_a_fail_verdict():
    """A gate that cannot print FAIL is not a gate."""
    rep = F.report()
    assert rep["verdict"] in (
        "FAIL__NOT_AT_FRONTIER_ON_ANY_MEASURED_AXIS",
        "FAIL__BEHIND_ON_MORE_AXES_THAN_AHEAD",
        "CONDITIONAL_PASS__AHEAD_ON_MORE_AXES_THAN_BEHIND",
    )
    assert rep["verdicts"].get("FORFEIT", 0) > 0, "unmeasured axes must be visible as forfeits"


# --------------------------------------------------------------------------------------
# Supply: a count of available work is never a count of work done
# --------------------------------------------------------------------------------------
def test_supply_is_not_a_capability_axis():
    from canonical.unified_runtime import frontier_v1 as F
    sup = F.supply_report()
    assert sup["verdict"] in ("SUPPLY_NOT_BINDING", "SUPPLY_BINDING")
    assert "never work done" in sup["claim_limit"]
    assert "tree_ceiling_is_extrapolation" in sup and sup["tree_ceiling_is_extrapolation"] is True


def test_ceiling_and_measured_task_counts_are_never_added():
    from canonical.unified_runtime import frontier_v1 as F
    sup = F.supply_report(measured_tasks=125, tree_ceiling=407203, required=498)
    assert sup["measured_tasks_curated"] == 125
    assert sup["tree_ceiling_extrapolated"] == 407203
    assert sup["measured_over_requirement"] != sup["ceiling_over_requirement"]


# --------------------------------------------------------------------------------------
# Coverage: an unmeasured router is a forfeit, never a zero
# --------------------------------------------------------------------------------------
def test_coverage_probe_refuses_without_a_real_issue_corpus():
    from canonical.unified_runtime import coverage_probe_v1 as C
    rep = C.measure()
    assert rep["status"] in ("MEASURED", "UNMEASURABLE_LOCALLY")
    if rep["status"] == "UNMEASURABLE_LOCALLY":
        # The bug this pins: synthesising a statement then reporting 0/4 measures the sentence.
        assert rep["localisation_coverage"] is None
        assert "A null here is a forfeit" in rep["claim_limit"]


# --------------------------------------------------------------------------------------
# Portfolio: parity is a certificate where the oracle is visible, a forfeit where it is not
# -------------------------------------------------------------------------------------- 
def test_visible_oracle_yields_parity_and_absent_oracle_forfeits():
    from canonical.unified_runtime import portfolio_v1 as P
    rep = P.evaluate()
    by_id = {c["id"]: c for c in rep["classes"]}
    assert by_id["repair.on_disk_upstream"]["verdict"] == "AT_OR_AHEAD"
    assert by_id["computer_use.osworld"]["verdict"].startswith("FORFEIT")
    assert by_id["computer_use.osworld"]["composite"] is None


def test_portfolio_parity_holds_at_every_solver_share_including_zero():
    from canonical.unified_runtime import portfolio_v1 as P
    for row in P.sweep((0.0, 0.059, 0.5, 1.0))["rows"]:
        assert row["parity"] is True
        assert row["cost_per_task"] <= P.FRONT["coding.swe_bench_pro"]["cost"] + 1e-9


def test_portfolio_default_is_the_measured_share_not_a_flattering_one():
    from canonical.unified_runtime import portfolio_v1 as P
    assert abs(P.MEASURED_SOLVER_SHARE - 3 / 51) < 1e-12
    assert P.evaluate()["solver_share"] == round(3 / 51, 4)


def test_every_forfeit_names_what_would_certify_it():
    from canonical.unified_runtime import portfolio_v1 as P
    for c in P.evaluate()["classes"]:
        if c["verdict"].startswith("FORFEIT"):
            assert c.get("to_certify"), f"{c['id']} is forfeit with no path named"
