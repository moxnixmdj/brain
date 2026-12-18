"""Tests for Iteration-3 UCB-OSV unified zero-weight closed loop, OE ARC, and Syren/AST SWE."""

from __future__ import annotations

import unittest

from canonical.runtime._zw_obs_swe_synthesizer_v1 import (
    synthesize_trace_oe_expressions,
    thread_missing_imports,
)
from canonical.runtime.arc_oe_compositional_synthesizer_v1 import (
    _to_grid,
    _to_list,
    synthesize_arc_oe_program,
)
from canonical.runtime.ucb_osv_unified_loop_v1 import (
    expand_observation_basis,
    get_ucb_osv_loop,
)
from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner


class TestUCBOSVIteration3V1(unittest.TestCase):
    def test_arc_oe_tiling_and_predicate_object_synthesis(self) -> None:
        # 1. Alternating-row-flip tiling (2x2 -> 4x4)
        g1 = [[1, 2], [3, 4]]
        y1 = [[1, 2, 1, 2], [3, 4, 3, 4], [2, 1, 2, 1], [4, 3, 4, 3]]
        g2 = [[5, 6], [7, 8]]
        y2 = [[5, 6, 5, 6], [7, 8, 7, 8], [6, 5, 6, 5], [8, 7, 8, 7]]
        res = synthesize_arc_oe_program([(g1, y1)], budget_ms=150.0)
        self.assertIsNotNone(res)
        _, fn, _ = res
        self.assertEqual(_to_list(fn(_to_grid(g2))), y2)

        # 2. Predicate-gated object algebra: recolor objects with area > 1 to 8
        in_p = [
            [0, 1, 0, 0, 0],
            [0, 0, 0, 2, 2],
            [0, 0, 0, 2, 0],
            [0, 3, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        out_p = [
            [0, 1, 0, 0, 0],
            [0, 0, 0, 8, 8],
            [0, 0, 0, 8, 0],
            [0, 3, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        res_obj = synthesize_arc_oe_program([(in_p, out_p)], budget_ms=150.0)
        self.assertIsNotNone(res_obj)
        nm_obj, fn_obj, _ = res_obj
        self.assertIn("PRED_OBJ", nm_obj)
        self.assertEqual(_to_list(fn_obj(_to_grid(in_p))), out_p)

    def test_syren_trace_oe_and_import_threading(self) -> None:
        snaps = [{"x": 3, "y": 4}, {"x": 5, "y": 2}, {"x": 0, "y": 7}]
        expected = [10, 12, 14]  # (x + y) * 2 or 2*(x+y)
        exprs = synthesize_trace_oe_expressions(snaps, expected)
        self.assertTrue(any(eval(ex, {}, s) == ev for ex in exprs for s, ev in zip(snaps, expected)))

        src_missing = "def make_p(s: str):\n    return Path(s).name\n"
        threaded = thread_missing_imports(src_missing)
        self.assertIn("from pathlib import Path", threaded)

    def test_getafix_boolop_extend_mining_and_egraph_rewrite(self) -> None:
        b = "def ok(p):\n    if (\n        p.is_absolute()\n    ):\n        return True\n    return False\n"
        a = "def ok(p):\n    if (\n        p.is_absolute()\n        or p.drive\n    ):\n        return True\n    return False\n"
        miner = GetafixASTMiner()
        miner.fit([(b, a)])
        cov = miner.explain_edit_class(b, a)
        self.assertTrue(cov["covered"])
        self.assertIn("boolop_extend", cov["matched_kinds"])

    def test_expand_observation_basis_resolves_unexpressible_precondition(self) -> None:
        transitions = [
            {"obs": {"has_doc": True}, "has_sidecar": True, "outcome": "OK"},
            {"obs": {"has_doc": True}, "has_sidecar": False, "outcome": "SIDECAR_MISSING"},
        ]
        res = expand_observation_basis(
            transitions,
            [
                ("irrelevant", lambda tr: 1),
                ("has_sidecar", lambda tr: bool(tr.get("has_sidecar"))),
            ],
        )
        self.assertEqual(res["status"], "BASIS_EXPANDED")
        self.assertEqual(res["collisions_before"], 1)
        self.assertEqual(res["collisions_after"], 0)
        self.assertEqual(res["discovered_features"], ["has_sidecar"])

    def test_unified_organ_inventory_core_and_federation(self) -> None:
        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["weights"], 0)
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 17)

        core = UnifiedZeroWeightCoreV1()
        swe_res = core.run_ucb_osv_loop(
            "swe",
            {
                "source": "def dbl_sum(x, y):\n    return x + y\n",
                "test_cases": ["assert dbl_sum(3, 4) == 14", "assert dbl_sum(1, 2) == 6"],
                "env_snapshots": [{"x": 3, "y": 4}, {"x": 1, "y": 2}],
                "expected_values": [14, 6],
                "target_lines": [2],
            },
        )
        self.assertEqual(swe_res["status"], "REPAIRED")
        self.assertEqual(swe_res["weights"], 0)

        fed = run_federated_engine("UCB_OSV_UNIFIED_LOOP_V1", {}, strict_contract=True)
        self.assertTrue(fed["pass"])
        self.assertEqual(fed["weights"], 0)


if __name__ == "__main__":
    unittest.main()
