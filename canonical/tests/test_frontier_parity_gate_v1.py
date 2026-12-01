"""The gate must be able to fail, or it is decoration.

Five properties, each one the negation of a mistake already made in this tree:

1. the factorization reproduces a number somebody else measured end to end;
2. a missing receipt fails closed instead of defaulting;
3. the current wiring is not flattered into parity;
4. a plan resting on a projection is not reported as parity;
5. no subset of factors is claimed to reach a target that the ceilings forbid.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # pragma: no cover - import path setup
    sys.path.insert(0, str(ROOT))

from canonical.tools import frontier_parity_gate_v1 as gate  # noqa: E402


def test_factorisation_reproduces_the_measured_end_to_end_rate():
    payload = gate.run(ROOT)
    check = payload["reproduction_check"]
    assert check["status"] == "REPRODUCED", check
    assert 0.5 <= check["ratio_product_over_measured"] <= 2.0


def test_missing_receipt_fails_closed():
    with tempfile.TemporaryDirectory() as empty:
        payload = gate.run(Path(empty))
    assert payload["status"] == "FAIL_CLOSED__FACTOR_UNMEASURED"
    assert payload["unmeasured"], "a fail-closed gate must name the factor it could not read"
    for row in payload["unmeasured"].values():
        assert row["value"] is None


def test_current_wiring_is_not_parity():
    payload = gate.run(ROOT)
    cur = payload["current"]
    product = cur["C"] * cur["R"] * cur["S"]
    for domain, block in payload["frontier_targets"].items():
        assert product < block["target"], domain


def test_a_projection_is_not_a_measurement():
    payload = gate.run(ROOT)
    plans = payload["frontier_targets"]["swe_bench_pro_public"]["plans"]
    on_credit = [p for p in plans if p["verdict"] == "ON_CREDIT_ABOVE_FRONTIER"]
    assert on_credit, "at least one iterated plan must clear the bar on credit"
    for plan in on_credit:
        assert plan["on_credit"], "an on-credit verdict must list the experiments it rests on"
        assert plan["verdict"] != "PASS_MEASURED_ABOVE_FRONTIER"


def test_no_plan_is_priced_on_an_unmeasured_factor():
    payload = gate.run(ROOT)
    for block in payload["frontier_targets"].values():
        for plan in block["plans"]:
            if plan["verdict"] == "REJECTED_UNMEASURED":
                assert plan["unresolved"]


def test_minimal_plan_refuses_an_impossible_target():
    current = {"C": 0.558, "R": 0.1938, "S": 0.28}
    ceilings = {"C": 0.95, "R": 0.85, "S": 0.98}
    out = gate.minimal_plan(0.999, current, ceilings)
    assert out["status"] == "UNREACHABLE_EVEN_WITH_EVERY_FACTOR_AT_CEILING"
    reachable = gate.minimal_plan(0.615, current, ceilings)
    assert reachable["status"] == "REACHABLE"
    assert reachable["parts"] >= 1
    for name, value in reachable["required"].items():
        assert value <= ceilings[name] + 1e-9
        assert value >= current[name] - 1e-9


def test_binding_constraint_is_the_factor_with_least_headroom():
    payload = gate.run(ROOT)
    bound = payload["binding_constraint"]
    assert bound["status"] == "OK"
    headrooms = [row["headroom_multiplier"] for row in bound["rows"]]
    assert headrooms == sorted(headrooms)
    assert bound["binding"] == bound["rows"][0]["factor"]
