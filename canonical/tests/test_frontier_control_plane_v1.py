"""Load-bearing tests for the current-head frontier control plane.

These tests protect refusal and measurement boundaries.  They intentionally do
not assert that Brain solves a broad task distribution.
"""

from __future__ import annotations

import json
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canonical.runtime.frontier_gap_inventory_v1 import build_inventory  # noqa: E402
from canonical.runtime.pre_action_math_gate_v1 import (  # noqa: E402
    PreActionGateError,
    evaluate_pre_action,
)
from canonical.runtime.unified_frontier_runtime_v1 import UnifiedFrontierRuntimeV1  # noqa: E402

MODEL_PATH = ROOT / "canonical" / "unified_model" / "BRAIN_UNIFIED_MODEL_V1.json"


class PreActionMathGateTests(unittest.TestCase):
    def _plan(self, **updates):
        plan = {
            "plan_id": "test-plan",
            "scope": "narrow control-plane contract",
            "scope_lower_bound": "1",
            "found_lower_bound": "1",
            "sound_lower_bound": "1",
            "target_lower_bound": "1",
            "cost_usd": "0",
            "model_calls": 0,
            "latency_ms": 1,
            "evidence": ["independent exact arithmetic test"],
        }
        plan.update(updates)
        return plan

    def test_product_is_exact_and_below_target_refuses(self):
        decision = evaluate_pre_action(self._plan(
            scope_lower_bound=Fraction(1, 2),
            found_lower_bound=Fraction(2, 3),
            sound_lower_bound=Fraction(3, 4),
            target_lower_bound=Fraction(1, 3),
        ))
        self.assertFalse(decision.admitted)
        self.assertEqual(decision.predicted_pass_lower_bound, "1/4")
        self.assertIn("PREDICTED_PASS_LOWER_BOUND_BELOW_TARGET", decision.reasons)

    def test_boundary_admits_only_with_evidence(self):
        admitted = evaluate_pre_action(self._plan(
            scope_lower_bound=Fraction(1, 2),
            found_lower_bound=Fraction(2, 3),
            sound_lower_bound=Fraction(3, 4),
            target_lower_bound=Fraction(1, 4),
        ))
        self.assertTrue(admitted.admitted)
        self.assertEqual(admitted.decision, "ADMITTED")

        no_evidence = evaluate_pre_action(self._plan(evidence=[]))
        self.assertFalse(no_evidence.admitted)
        self.assertIn("INDEPENDENT_EVIDENCE_REQUIRED", no_evidence.reasons)

    def test_frontier_claim_is_not_admitted_by_control_plane(self):
        decision = evaluate_pre_action(self._plan(claims=["frontier parity"]))
        self.assertFalse(decision.admitted)
        self.assertIn(
            "FRONTIER_OR_PARITY_CLAIM_REQUIRES_SEPARATE_CURRENT_HEAD_PROTOCOL",
            decision.reasons,
        )

    def test_malformed_probability_and_budget_fail_closed(self):
        with self.assertRaises(PreActionGateError):
            evaluate_pre_action(self._plan(scope_lower_bound="not-a-probability"))
        decision = evaluate_pre_action(self._plan(cost_usd="0.01", max_cost_usd="0"))
        self.assertFalse(decision.admitted)
        self.assertIn("COST_BUDGET_EXCEEDED", decision.reasons)


class FrontierGapInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inventory = build_inventory(MODEL_PATH)

    def test_inventory_is_current_head_and_separates_classes(self):
        counts = self.inventory["counts"]
        self.assertEqual(self.inventory["schema"], "BRAIN_FRONTIER_GAP_INVENTORY_V1")
        self.assertEqual(self.inventory["model_sha256"], __import__("hashlib").sha256(MODEL_PATH.read_bytes()).hexdigest())
        self.assertGreater(counts["capabilities_declared"], 0)
        self.assertGreater(counts["harvested_surfaces_blocked"], 0)
        self.assertGreater(counts["source_modules_orphaned"], 0)
        self.assertLess(self.inventory["ratios"]["source_routed_ratio"], 1.0)
        self.assertIn("STATIC_CENSUS_IS_NOT_TASK_SUCCESS", self.inventory["non_claims"])

    def test_inventory_is_read_only_json_serializable(self):
        encoded = json.dumps(self.inventory, sort_keys=True)
        self.assertIn("NO_REAL_DISTRIBUTION_DENOMINATOR_IS_INFERRED", encoded)


class GenericFrontDoorTests(unittest.TestCase):
    class FakeModel:
        def __init__(self):
            self.calls = 0

        def solve(self, goal, **kwargs):
            self.calls += 1
            return {"status": "FAIL_CLOSED", "pass": False, "goal": goal, "kwargs": kwargs}

    def _gate(self):
        return {
            "plan_id": "generic-front-door",
            "scope": "descriptor dispatch control-plane contract",
            "scope_lower_bound": "1",
            "found_lower_bound": "1",
            "sound_lower_bound": "1",
            "target_lower_bound": "1",
            "evidence": ["test:independent-exact-gate"],
            "model_calls": 0,
            "cost_usd": "0",
        }

    def test_gate_is_required_before_model(self):
        fake = self.FakeModel()
        runtime = UnifiedFrontierRuntimeV1(fake)
        out = runtime.dispatch_descriptor(
            {"mode": "AUTO"}, goal="do something", inputs={}
        )
        self.assertFalse(out["pass"])
        self.assertEqual(out["reason"], "PRE_ACTION_GATE_REQUIRED")
        self.assertEqual(fake.calls, 0)

    def test_rejected_gate_does_not_dispatch(self):
        fake = self.FakeModel()
        runtime = UnifiedFrontierRuntimeV1(fake)
        bad_gate = dict(self._gate(), sound_lower_bound="0", target_lower_bound="1")
        out = runtime.dispatch_descriptor(
            {"mode": "AUTO"}, goal="do something", gate=bad_gate
        )
        self.assertFalse(out["pass"])
        self.assertEqual(out["reason"], "PRE_ACTION_GATE_REJECTED")
        self.assertEqual(fake.calls, 0)

    def test_malformed_gate_is_a_refusal_not_an_exception(self):
        fake = self.FakeModel()
        runtime = UnifiedFrontierRuntimeV1(fake)
        out = runtime.dispatch_descriptor(
            {"mode": "AUTO"},
            goal="do something",
            gate=dict(self._gate(), scope_lower_bound="unknown"),
        )
        self.assertFalse(out["pass"])
        self.assertEqual(out["reason"], "PRE_ACTION_GATE_INVALID__PreActionGateError")
        self.assertEqual(fake.calls, 0)

    def test_admitted_generic_descriptor_dispatches_without_named_task_branch(self):
        fake = self.FakeModel()
        runtime = UnifiedFrontierRuntimeV1(fake)
        out = runtime.dispatch_descriptor(
            {"capability_id": "example.capability.v1"},
            goal="an arbitrary user goal",
            inputs={"value": 3},
            gate=self._gate(),
        )
        self.assertEqual(fake.calls, 1)
        self.assertFalse(out["pass"])
        self.assertEqual(out["control_plane"]["pre_action_gate"]["decision"], "ADMITTED")
        self.assertEqual(out["control_plane"]["descriptor"]["capability_id"], "example.capability.v1")


class CurrentHeadIntegrationTests(unittest.TestCase):
    def test_unified_model_exposes_control_plane_without_claiming_success(self):
        from canonical.runtime.brain_unified_model_v1 import open_model

        model = open_model(MODEL_PATH)
        gate = model.pre_action_gate({
            "plan_id": "integration",
            "scope": "static control-plane receipt",
            "scope_lower_bound": "1",
            "found_lower_bound": "1",
            "sound_lower_bound": "1",
            "target_lower_bound": "1",
            "evidence": ["canonical/tests/test_frontier_control_plane_v1.py"],
        })
        self.assertTrue(gate["admitted"])
        census = model.frontier_gap_inventory(MODEL_PATH)
        self.assertEqual(census["schema"], "BRAIN_FRONTIER_GAP_INVENTORY_V1")


if __name__ == "__main__":
    unittest.main()
