"""Wave 59 — Iteration 6 Zero-Weight Unification & Non-Circular Verification Suite (`0` neural weights)."""
from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class TestIter6ZeroWeightUnificationV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_multi_hunk_graph_broadcast_repo_repair_and_getafix_reach(self) -> None:
        # Multi-hunk Python repo failing when `None` is compared with ==/!= on a custom object whose __eq__ raises,
        # OR dict subscript KeyError across multiple sites!
        repo = {
            "cfg.py": (
                "class Sentinel:\n"
                "    def __eq__(self, other):\n"
                "        raise RuntimeError('eq_forbidden')\n\n"
                "def classify(x, y):\n"
                "    if x == None:\n"
                "        return 'none'\n"
                "    if y != None:\n"
                "        return 'both'\n"
                "    return 'only_x'\n"
            ),
            "test_cfg.py": (
                "import unittest\n"
                "from cfg import Sentinel, classify\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_sentinel(self):\n"
                "        s = Sentinel()\n"
                "        self.assertEqual(classify(None, s), 'none')\n"
                "        self.assertEqual(classify(s, None), 'only_x')\n"
                "        self.assertEqual(classify(s, s), 'both')\n"
            ),
        }
        res = self.core.solve_repo_unified(repo, instruction="fix multi-hunk Sentinel equality crash")
        self.assertTrue(res.get("repaired"), msg=str(res))
        self.assertIn(res.get("engine"), ("graph_broadcast_invariant_repair", "getafix_ast_miner_8c"))
        _patched_cfg = str(res.get("patched_source") or (res.get("patched_files") or {}).get("cfg.py") or "")
        self.assertTrue(
            (_patched_cfg.count("is None") + _patched_cfg.count("is not None")) >= 2
            or "if other is None:" in _patched_cfg,
            msg=_patched_cfg,
        )

    def test_02_arc_relational_object_interaction_and_depth3_estitch(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver

        solver = ArcGestaltEStitchSolver()
        # Part A: Relational `inside_largest_keep` (deletes distractor outside largest hollow box, keeps inner dot)
        train_rel = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 0],
                    [0, 2, 2, 2, 2, 0, 0],
                    [0, 2, 0, 3, 2, 0, 0],
                    [0, 2, 0, 0, 2, 0, 5],
                    [0, 2, 2, 2, 2, 0, 0],
                ],
                "output": [
                    [0, 0, 0, 0, 0, 0, 0],
                    [0, 2, 2, 2, 2, 0, 0],
                    [0, 2, 0, 3, 2, 0, 0],
                    [0, 2, 0, 0, 2, 0, 0],
                    [0, 2, 2, 2, 2, 0, 0],
                ],
            },
            {
                "input": [
                    [0, 3, 0, 0, 0, 0, 0],
                    [0, 0, 6, 6, 6, 6, 0],
                    [0, 0, 6, 7, 0, 6, 0],
                    [0, 0, 6, 6, 6, 6, 0],
                ],
                "output": [
                    [0, 0, 0, 0, 0, 0, 0],
                    [0, 0, 6, 6, 6, 6, 0],
                    [0, 0, 6, 7, 0, 6, 0],
                    [0, 0, 6, 6, 6, 6, 0],
                ],
            },
        ]
        test_rel = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 9],
                    [0, 1, 1, 1, 1, 0, 0],
                    [0, 1, 0, 8, 1, 0, 0],
                    [0, 1, 1, 1, 1, 0, 0],
                ]
            }
        ]
        r_rel = solver.solve_task(train_rel, test_rel)
        self.assertTrue(r_rel["solved_train"], msg=str(r_rel))
        self.assertEqual(r_rel["predictions"][0][0][6], 0)
        self.assertEqual(r_rel["predictions"][0][2][3], 8)

        # Part B: Continual E-Stitch Depth-3 macro expansion:
        # Task 1 has disconnected objects so Stage-2D single-obj MADIL cannot solve it;
        # Stage 3 learns `("crop_nonbg", "flip_h")` into `learned_macros`, then Task 2 solves
        # depth-3 `crop_nonbg >> flip_h >> rot90` via Stage 3B!
        t1_in = [[0, 0, 0, 0, 0], [0, 1, 0, 2, 0], [0, 0, 0, 3, 0], [0, 0, 0, 0, 0]]
        t1_out = [[2, 0, 1], [3, 0, 0]]
        r1 = solver.solve_task([{"input": t1_in, "output": t1_out}], [{"input": t1_in}])
        self.assertTrue(r1["solved_train"], msg=str(r1))
        self.assertTrue(
            any(set(k) == {"crop_nonbg", "flip_h"} for k in solver.learned_macros),
            msg=str(solver.learned_macros),
        )

        t2_in = [[0, 0, 0, 0, 0], [0, 4, 0, 5, 0], [0, 0, 0, 6, 0], [0, 0, 0, 0, 0]]
        # crop_nonbg -> [[4,0,5],[0,0,6]] -> flip_h -> [[5,0,4],[6,0,0]] -> rot90 (CCW) -> [[4,0],[0,0],[5,6]]
        t2_out = [[4, 0], [0, 0], [5, 6]]
        t2_in_b = [[0, 0, 0, 0, 0], [0, 7, 0, 8, 9], [0, 0, 0, 1, 0], [0, 0, 0, 0, 0]]
        # flip_h >> crop -> [[9,8,0,7],[0,1,0,0]] -> rot270 -> [[7,0],[0,0],[8,1],[9,0]]
        t2_out_b = [[7, 0], [0, 0], [8, 1], [9, 0]]
        r2 = solver.solve_task(
            [{"input": t2_in, "output": t2_out}, {"input": t2_in_b, "output": t2_out_b}],
            [{"input": t2_in}],
        )
        self.assertTrue(r2["solved_train"], msg=str(r2))
        self.assertEqual(r2["predictions"][0], t2_out)

    def test_03_arc3_transition_diff_emulator_and_contradiction_revision(self) -> None:
        # 5x5 grid: avatar (color 2) starts at (1,1), obstacle (color 5) at (1,2), goal at (3,3)
        g0 = [
            [0, 0, 0, 0, 0],
            [0, 2, 5, 0, 0],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        g_down = [
            [0, 0, 0, 0, 0],
            [0, 0, 5, 0, 0],
            [0, 2, 0, 0, 0],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        g_right = [
            [0, 0, 0, 0, 0],
            [0, 0, 5, 0, 0],
            [0, 0, 2, 0, 0],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        g_left = g_down
        g_up = g0
        obs = [
            (g0, "DOWN", g_down),
            (g_down, "RIGHT", g_right),
            (g_right, "LEFT", g_left),
            (g_left, "UP", g_up),
            (g0, "RIGHT", g0),  # Blocked by obstacle color 5 at (1,2)!
        ]
        res = self.core.solve_arc3_with_emulator(
            obs,
            g0,
            lambda grid: grid[3][3] == 2,
            ["UP", "DOWN", "LEFT", "RIGHT"],
        )
        self.assertTrue(res["solved"], msg=str(res))
        self.assertEqual(res["plan_steps"], 4)  # DOWN, DOWN, RIGHT, RIGHT avoiding (1,2) wall!
        self.assertIn(5, res["blocked_colors"])

    def test_04_admit_and_route_plus_jit_knowledge_fetch_and_compile(self) -> None:
        adm_swe = self.core.admit_and_route("repair failing python test in app.py")
        self.assertTrue(adm_swe["admitted"], msg=str(adm_swe))
        adm_math = self.core.admit_and_route("solve 2*x + 3*y = 12 and x - y = 1")
        self.assertTrue(adm_math["admitted"], msg=str(adm_math))

        jit_fol = self.core.jit_knowledge_fetch_and_compile(
            "Every reviewer on security has audit_access. Maya is a reviewer. Maya is on security.",
            "Does Maya have audit_access?",
            allow_network=False,
        )
        self.assertIs(jit_fol["answer"], True, msg=str(jit_fol))
        jit_cas = self.core.jit_knowledge_fetch_and_compile([], "solve 2*x + 3*y = 12 and x - y = 1")
        self.assertEqual(jit_cas["answer"], {"x": 3, "y": 2}, msg=str(jit_cas))

    def test_05_iter6_dark_organs_wired_pil_lazy_and_quarantine_clean(self) -> None:
        for attr in (
            "crossfile_choreograph_run",
            "test_guided_patch_search_run",
            "HarborSweZeroModelAgent",
            "HarborScienceAgent",
            "decision_controller_run",
            "abductive_residual_v2_evaluate",
            "equivalence_compress_v8",
            "chart_axis_bind_ocr",
            "jit_knowledge_resolve",
            "ZeroOverheadCoWZygoteRepairEngine",
            "ErrorAwareSymbolicMealyLearner",
            "FutamuraSelfCompilingCascade",
            "Wave47To48UnifiedModelMixin",
            "ReverseTomographyAngelicLensSWEKernel",
            "FiveTimescaleSleepCrystallizerCSRMemoryEngine",
            "TransitionDiffWorldEmulator",
            "admit_and_route",
            "jit_knowledge_fetch_and_compile",
            "solve_arc3_with_emulator",
            "graph_broadcast_invariant_repair",
        ):
            self.assertTrue(hasattr(self.core, attr), msg=f"Missing Iter-6 organ {attr}")

        # Verify PIL-less chart axis binding + brain_unified_model_v1 line cap + zero quarantine leakage
        from canonical.runtime.bound_capabilities import chart_positioned_ocr_axis_binding_v1

        self.assertEqual(chart_positioned_ocr_axis_binding_v1.CAPABILITY_ID, "chart.raster.positioned_ocr_axis_binding.v1")
        bm_lines = len((ROOT / "canonical/runtime/brain_unified_model_v1.py").read_text().splitlines())
        self.assertLess(bm_lines, 7534)
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)


if __name__ == "__main__":
    unittest.main()
