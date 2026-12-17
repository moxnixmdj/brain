from __future__ import annotations

import unittest

from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
from canonical.runtime.live_brain_route_admission_v1 import solve
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import BipartiteGetafixEditBank


class Wave69Iter16UnificationTests(unittest.TestCase):
    def test_01_sequential_nl_math_and_pixel_only_osworld(self) -> None:
        r1 = solve({
            "task_id": "w69_math1",
            "domain": "math",
            "goal": "A jacket costs $120, goes on sale for 25% off, and then 10% sales tax is added. What is the final price?",
        })
        self.assertTrue(r1.get("pass"))
        self.assertEqual(r1.get("answer"), 99)
        self.assertEqual(r1.get("weights"), 0)

        r2 = solve({
            "task_id": "w69_math2",
            "domain": "math",
            "goal": "An item priced at $200 is increased by 20%, then discounted by 25%, plus $5 fee. What is the final total?",
        })
        self.assertTrue(r2.get("pass"))
        self.assertEqual(r2.get("answer"), 185)

        grid = [
            [(0, 0, 0)] * 8,
            [(0, 0, 0), (255, 0, 0), (255, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (255, 0, 0), (255, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 0)],
            [(0, 0, 0)] * 8,
        ]
        u1 = solve({"task_id": "w69_ui1", "domain": "osworld", "goal": "click the red square", "pixel_grid": grid})
        self.assertTrue(u1.get("pass"))
        self.assertEqual((u1.get("result") or {}).get("action"), "click")

        u2 = solve({"task_id": "w69_ui2", "domain": "osworld", "goal": "click the blue rectangle", "pixel_grid": grid})
        self.assertTrue(u2.get("pass"))
        self.assertEqual((u2.get("result") or {}).get("action"), "click")

    def test_02_dormant_58_and_federated_composer(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        audit = core.dormant_breakthrough_audit()
        self.assertEqual(audit["weights"], 0)
        self.assertGreaterEqual(audit["total"], 58)
        self.assertEqual(audit["ready"], audit["total"])

        comp = core.compose_federated_engines([
            ("TB_SCIENCE_PERIODIC_KERNEL", {"series": [1, 2, 1, 2, 1, 2]}),
        ], goal="fit periodic signal")
        self.assertTrue(comp["pass"])
        self.assertEqual(comp["stages_completed"], 1)
        self.assertEqual(comp["weights"], 0)

    def test_03_bipartite_ast_motifs_workspace_loop_and_arc_mono(self) -> None:
        bank = BipartiteGetafixEditBank()
        bank.observe_pair("return simplejson.loads(payload)", "return self.serializer.loads(payload)", repo="r1")
        bank.observe_pair("return simplejson.loads(data)", "return self.serializer.loads(data)", repo="r2")
        props = bank.propose(["return simplejson.loads(raw)"], repo="r3", top_k=3)
        self.assertTrue(any(p["stmt"] == "return self.serializer.loads(raw)" for p in props))

        core = UnifiedZeroWeightCoreV1()
        loop_res = core.solve_workspace_iterative_loop({
            "calc.py": "def clamp(x, hi):\n    if x < hi:\n        return hi\n    return x\n",
            "test_calc.py": "from calc import clamp\nassert clamp(15, 10) == 10\nassert clamp(4, 10) == 4\n",
        }, "fix clamp upper bound", max_rounds=3)
        self.assertTrue(loop_res["repaired"])
        self.assertEqual(loop_res["weights"], 0)

        arc = ArcGestaltEStitchSolver().solve_task(
            [
                {"input": [[2, 0, 0], [0, 0, 0], [0, 0, 0]], "output": [[0, 0, 0], [0, 0, 0], [5, 0, 0]]},
                {"input": [[0, 0, 4], [0, 0, 0], [0, 0, 0]], "output": [[0, 0, 0], [0, 0, 0], [0, 0, 5]]},
            ],
            [{"input": [[0, 3, 0], [0, 0, 0], [0, 0, 0]]}],
        )
        self.assertTrue(arc.get("solved_train"))
        self.assertEqual(arc["predictions"][0], [[0, 0, 0], [0, 0, 0], [0, 3, 0]])

        # Verify full product-rule calculus derivative (not polynomial-truncated!) and 2-bug JS greedy repair
        dres = solve({"task_id": "w69_deriv", "domain": "math", "goal": "differentiate x^3 * sin(x) with respect to x"})
        self.assertTrue(dres.get("pass"))
        self.assertIn("sin(x)", str(dres.get("answer")))
        self.assertIn("cos(x)", str(dres.get("answer")))

        jsres = solve({
            "task_id": "w69_js2",
            "domain": "repair",
            "goal": "fix js filter and scale",
            "files": {
                "app.js": "function ok(n) { return n === 0; }\nfunction mul(a, b) { return a + b; }\nmodule.exports = { ok, mul };\n",
                "test.js": "const assert = require('assert');\nconst { ok, mul } = require('./app.js');\nassert.strictEqual(ok(0), false);\nassert.strictEqual(ok(5), true);\nassert.strictEqual(mul(3, 4), 12);\n",
            },
        })
        self.assertTrue(jsres.get("pass"))


if __name__ == "__main__":
    unittest.main()
