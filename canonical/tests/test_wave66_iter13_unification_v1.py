#!/usr/bin/env python3
"""Wave 66 (Iter-13 Plan V6) non-circular end-to-end unification & verification tests."""
from __future__ import annotations

import unittest


class TestWave66Iter13UnificationV1(unittest.TestCase):
    def test_01_symbolic_trig_and_transcendental_definite_integrals(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_sin = solve({
            "task_id": "w66_sin",
            "domain": "math",
            "goal": "Compute the definite integral of sin(x) from x = 0 to x = pi",
        })
        self.assertTrue(r_sin["pass"])
        self.assertEqual(int(r_sin["answer"]), 2)

        r_cos = solve({
            "task_id": "w66_cos",
            "domain": "math",
            "goal": "Compute the definite integral of cos(x) from x = 0 to x = pi / 2",
        })
        self.assertTrue(r_cos["pass"])
        self.assertEqual(int(r_cos["answer"]), 1)

        r_tup = solve({
            "task_id": "w66_tup_pi",
            "domain": "math",
            "goal": "integrate(sin(x), (x, 0, pi))",
        })
        self.assertTrue(r_tup["pass"])
        self.assertEqual(int(r_tup["answer"]), 2)

    def test_02_test_filtered_multifile_repair_rejects_wrong_operators(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r = solve({
            "task_id": "w66_rep",
            "domain": "repair",
            "goal": "fix wrong operator in discount calculation",
            "files": {
                "price.py": "def apply_discount(p, pct):\n    return p + p * pct\n",
                "test_p.py": "from price import apply_discount\nassert apply_discount(100, 0.2) == 80\n",
            },
        })
        self.assertTrue(r["pass"])
        res = r["result"]
        self.assertTrue(res["repaired"])
        self.assertTrue(res["verified"])
        ns: dict = {}
        exec(res["patched_files"]["price.py"], ns)
        self.assertAlmostEqual(ns["apply_discount"](100, 0.2), 80.0, places=6)
        self.assertAlmostEqual(ns["apply_discount"](50, 0.1), 45.0, places=6)

    def test_03_frontdoor_dp2d_recursive_and_stateful_class_synthesis(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_lcs = solve({
            "task_id": "w66_lcs",
            "domain": "synthesize",
            "goal": "Synthesize lcs_len(a, b) where lcs_len('abcde', 'ace') == 3 and lcs_len('abc', 'def') == 0",
        })
        self.assertTrue(r_lcs["pass"])
        ns1: dict = {}
        exec(r_lcs["result"]["code"], ns1)
        self.assertEqual(ns1["lcs_len"]("aggtab", "gxtxayb"), 4)

        r_cls = solve({
            "task_id": "w66_cls",
            "domain": "synthesize",
            "goal": "Synthesize MinStack class",
            "method_specs": {"push": ["v"], "pop": [], "top": [], "getMin": []},
            "trace": [
                ("push", [3], None),
                ("push", [1], None),
                ("getMin", [], 1),
                ("push", [5], None),
                ("getMin", [], 1),
                ("top", [], 5),
                ("pop", [], None),
                ("pop", [], None),
                ("getMin", [], 3),
            ],
        })
        self.assertTrue(r_cls["pass"])
        ns2: dict = {}
        exec(r_cls["result"]["code"], ns2)
        st = ns2["MinStack"]()
        st.push(10)
        st.push(2)
        st.push(8)
        self.assertEqual(st.getMin(), 2)
        st.pop()
        self.assertEqual(st.top(), 2)

        r_rec = solve({
            "task_id": "w66_rec",
            "domain": "synthesize",
            "goal": "Synthesize tree_sum(obj)",
            "examples": [(({"a": 1, "b": {"c": 4}},), 5), (({"x": [2, 3]},), 5)],
        })
        self.assertTrue(r_rec["pass"])
        ns3: dict = {}
        exec(r_rec["result"]["code"], ns3)
        self.assertEqual(ns3["tree_sum"]({"k": [10, {"m": 5}]}), 15)

    def test_04_arc2_visual_symbolic_rule_inducer_and_hybrid_osworld_gate(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_arc = solve({
            "task_id": "w66_arc",
            "domain": "arc",
            "goal": "transform",
            "train": [
                {"input": [[1, 0, 0], [0, 2, 0], [0, 0, 0]], "output": [[0, 0, 1], [0, 2, 0], [0, 0, 0]]},
                {"input": [[0, 1, 0], [0, 0, 2], [0, 0, 0]], "output": [[0, 0, 0], [0, 0, 2], [0, 1, 0]]},
            ],
            "test": [{"input": [[2, 0, 0], [0, 1, 0], [0, 0, 0]]}],
        })
        self.assertTrue(r_arc["pass"])
        self.assertEqual(r_arc["result"]["predictions"][0], [[0, 0, 2], [0, 1, 0], [0, 0, 0]])

        r_ok = solve({
            "task_id": "w66_ow_ok",
            "domain": "osworld",
            "goal": "click Submit only if total < 500",
            "document_text": "Invoice Total: $420.00",
            "a11y_nodes": [{"id": "b1", "role": "button", "name": "Submit", "bbox": [10, 10, 80, 30]}],
        })
        self.assertTrue(r_ok["pass"])
        self.assertTrue(r_ok["result"]["constraint_satisfied"])
        self.assertEqual(r_ok["result"]["action"], "click")

        r_blk = solve({
            "task_id": "w66_ow_blk",
            "domain": "osworld",
            "goal": "click Submit only if total < 500",
            "document_text": "Invoice Total: $620.00",
            "a11y_nodes": [{"id": "b1", "role": "button", "name": "Submit", "bbox": [10, 10, 80, 30]}],
        })
        self.assertTrue(r_blk["pass"])
        self.assertFalse(r_blk["result"]["constraint_satisfied"])
        self.assertEqual(r_blk["result"]["action"], "abstain_constraint_failed")

    def test_05_dormant_34_of_34_and_wiki_set_risk_bounded_retrieval(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.live_brain_route_admission_v1 import solve

        core = UnifiedZeroWeightCoreV1()
        audit = core.dormant_breakthrough_audit()
        self.assertGreaterEqual(audit["total"], 34)
        self.assertEqual(audit["ready"], audit["total"])
        self.assertEqual(audit["weights"], 0)

        w_ok = core.wiki_set_risk_retrieve("What is the chemical_symbol of the element with atomic_number 8?", max_hops=2, max_reads=16)
        self.assertTrue(w_ok["answered"])
        self.assertEqual(w_ok["answer"], "O")
        self.assertLessEqual(w_ok["reads"], 16)

        w_el = core.wiki_set_risk_retrieve("What element has atomic_number 8?", max_hops=2, max_reads=16)
        self.assertTrue(w_el["answered"])
        self.assertEqual(w_el["answer"], "oxygen")

        w_neg = core.wiki_set_risk_retrieve("What is the atomic weight of vibranium_999?", max_hops=2, max_reads=12)
        self.assertFalse(w_neg["answered"])
        self.assertIsNone(w_neg["answer"])

        r_kb = solve({"task_id": "w66_kb", "domain": "knowledge", "goal": "What is the value of avogadro_constant?", "open_world": True})
        self.assertTrue(r_kb["pass"])
        self.assertIn("6.02214076e23", str(r_kb["answer"]))


if __name__ == "__main__":
    unittest.main()
