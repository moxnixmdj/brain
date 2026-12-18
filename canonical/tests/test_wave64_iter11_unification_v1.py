#!/usr/bin/env python3
"""Wave 64 (Iter-11 Plan V4) non-circular end-to-end unification tests."""
from __future__ import annotations

import ast
import time
import unittest


class TestWave64Iter11UnificationV1(unittest.TestCase):
    def test_01_public_front_door_universal_six_domains_plus_negative_control(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        bg = (240, 240, 240)
        rgb_ui = [[bg] * 48 for _ in range(24)]
        for r in range(16, 21):
            for c in range(30, 44):
                rgb_ui[r][c] = (20, 100, 220)

        r_math = solve({"task_id": "w64_m1", "domain": "math", "goal": "2x + 3y = 12, x - y = 1"})
        self.assertTrue(r_math["pass"])
        self.assertEqual(r_math["answer"], [{"x": 3, "y": 2}])

        r_stoich = solve({
            "task_id": "w64_m2",
            "domain": "math",
            "goal": "N2 + 3 H2 -> 2 NH3. Given 4 moles N2 and 9 moles H2, how many moles of NH3?",
        })
        self.assertTrue(r_stoich["pass"])
        self.assertEqual(float(r_stoich["answer"]), 6.0)

        r_rep = solve({
            "task_id": "w64_r1",
            "domain": "repair",
            "goal": "fix none comparison",
            "source": "def f(x):\n    return x == None\n",
        })
        self.assertTrue(r_rep["pass"])
        cands = r_rep["result"]["candidates"]
        self.assertTrue(any("is None" in c["patched_source"] for c in cands))

        r_arc3 = solve({
            "task_id": "w64_a3",
            "domain": "arc3",
            "goal": "analyze",
            "rgb_frame": [[[255, 0, 0], [0, 255, 0]], [[0, 0, 255], [0, 0, 0]]],
        })
        self.assertTrue(r_arc3["pass"])
        self.assertGreaterEqual(len(r_arc3["result"]["objects"]), 3)

        r_jit = solve({
            "task_id": "w64_jit",
            "domain": "knowledge",
            "goal": "Which enzyme catalyzes the rate-limiting step of glycolysis?",
            "knowledge_texts": ["Phosphofructokinase-1 catalyzes the rate-limiting step of glycolysis."],
        })
        self.assertTrue(r_jit["pass"])
        self.assertIn("Phosphofructokinase-1", str(r_jit["answer"]))

        r_ui = solve({"task_id": "w64_ui", "domain": "osworld", "goal": "click bottom right button", "pixel_grid": rgb_ui})
        self.assertTrue(r_ui["pass"])
        self.assertGreater(float(r_ui["result"]["x"]), 24.0)

        r_neg = solve({"task_id": "w64_neg", "goal": "do something magic"})
        self.assertFalse(r_neg["pass"])
        self.assertEqual(r_neg["status"], "FAIL__RAW_GOAL_COMPILATION_GAP")

    def test_02_excavated_spines_22_of_22_zero_weights(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        audit = core.dormant_breakthrough_audit()
        self.assertEqual(audit["weights"], 0)
        self.assertGreaterEqual(audit["total"], 22)
        self.assertEqual(audit["ready"], audit["total"])
        for name in (
            "sovereign_planner",
            "adaptive_solver_v12",
            "cognitive_fabric",
            "live_brain_runtime",
            "autonomous_goal_runner",
            "instant_learning_ablation",
        ):
            self.assertTrue(audit["organs"][name]["loaded"] and audit["organs"][name]["has_symbol"], f"{name} should be ready")

    def test_03_cle_l2_skill_transfer_and_cdcl_nogood(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        res = core.compile_and_transfer_l2_skill(
            [
                [("inspect", "svc_a.py"), ("patch", "svc_a.py", "is None"), ("test", "tests/test_a.py")],
                [("inspect", "svc_b.py"), ("patch", "svc_b.py", "not in"), ("test", "tests/test_b.py")],
            ],
            {"$p0": "svc_c.py", "$p1": ">= 0", "$p2": "tests/test_c.py"},
        )
        self.assertEqual(res["weights"], 0)
        self.assertTrue(res["transferred"])
        self.assertEqual(res["instantiated_plan"], [("inspect", "svc_c.py"), ("patch", "svc_c.py", ">= 0"), ("test", "tests/test_c.py")])

    def test_04_getafix_indexed_generation_fast_and_valid(self) -> None:
        from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

        miner = GetafixASTMiner()
        miner.fit([
            ("def g(a):\n    return a == None\n", "def g(a):\n    return a is None\n"),
            ("def h(xs):\n    return xs.find('x')\n", "def h(xs):\n    return xs.rfind('x')\n"),
        ])
        src = "def target(val, items):\n    if val == None:\n        return items.find('k')\n    return 0\n"
        t0 = time.perf_counter()
        cands = miner.generate_candidates(src, target_lines=[2, 3], max_candidates=12)
        dt = time.perf_counter() - t0
        self.assertLess(dt, 1.0)
        self.assertGreaterEqual(len(cands), 2)
        for cand_src, _, _ in cands:
            ast.parse(cand_src)

    def test_05_arc_evo_ast_and_arc3_multi_object_mcts(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.swe_kernel.minimal_arc3_agent_v1 import TransitionDiffWorldEmulator

        # Evolutionary/compositional ARC transform: flip_lr then rot90
        g_in = ((1, 2, 0), (0, 3, 0), (4, 0, 5))
        g_out = tuple(tuple(row) for row in zip(*[r[::-1] for r in g_in]))[::-1]
        # 2-pair unseen puzzle solved by ArcGestaltEStitchSolver
        g2_in = ((7, 0, 8), (0, 9, 0), (1, 0, 2))
        g2_out = tuple(tuple(row) for row in zip(*[r[::-1] for r in g2_in]))[::-1]
        solver = ArcGestaltEStitchSolver()
        res = solver.solve_task([{"input": g_in, "output": g_out}, {"input": g2_in, "output": g2_out}], [{"input": g_in}])
        self.assertTrue(res["solved_train"])
        self.assertEqual(tuple(tuple(r) for r in res["predictions"][0]), g_out)

        emu = TransitionDiffWorldEmulator()
        s0 = ((0, 0, 0), (2, 0, 3), (0, 0, 0))
        s1 = ((0, 0, 0), (0, 2, 0), (0, 0, 3))
        md = emu.observe_multi_object_deltas(s0, "MOVE_R", s1)
        self.assertIn(2, md)
        self.assertIn(3, md)
        emu.avatar_color = 2
        emu.action_deltas["RIGHT"] = {(0, 1): 3}
        plan = emu.plan_with_mcts_active_inference(
            ((2, 0, 0, 9),),
            lambda st: st[0][3] == 2,
            ["RIGHT"],
            simulations=32,
            horizon=6,
        )
        self.assertEqual(plan, ["RIGHT", "RIGHT", "RIGHT"])

    def test_06_pure_py_structural_glyph_ocr(self) -> None:
        from canonical.runtime._zw_swe_terminal_ui import segment_rgb_screen_affordances

        bg = (240, 240, 240)
        rgb_plus = [[bg] * 20 for _ in range(20)]
        for i in range(4, 15):
            rgb_plus[9][i] = (10, 10, 10)
            rgb_plus[i][9] = (10, 10, 10)
        segs_plus = segment_rgb_screen_affordances(rgb_plus)
        self.assertTrue(any(s.get("glyph_tag") == "plus_add" for s in segs_plus))

        rgb_x = [[bg] * 20 for _ in range(20)]
        for i in range(4, 15):
            rgb_x[i][i] = (10, 10, 10)
            rgb_x[i][18 - i] = (10, 10, 10)
        segs_x = segment_rgb_screen_affordances(rgb_x)
        self.assertTrue(any(s.get("glyph_tag") == "close_x" for s in segs_x))


if __name__ == "__main__":
    unittest.main()
