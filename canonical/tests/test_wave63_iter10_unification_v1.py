from __future__ import annotations

import ast
import unittest

from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
    ArcGestaltEStitchSolver,
    apply_color_map,
    to_grid,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime._zw_swe_terminal_ui import (
    ground_ui_dual_stream,
    segment_rgb_screen_affordances,
)
from canonical.swe_kernel.minimal_arc3_agent_v1 import TransitionDiffWorldEmulator


class TestWave63Iter10UnificationV1(unittest.TestCase):
    """Phase 10E: Non-circular verification of Plan V3 (Phases 10A-10D) zero-weight capabilities."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_phase10a_16_core_and_excavated_spines_wired(self) -> None:
        audit = self.core.dormant_breakthrough_audit()
        self.assertEqual(audit["weights"], 0)
        self.assertGreaterEqual(audit["total"], 16)
        self.assertEqual(audit["ready"], audit["total"])
        for req_spine in (
            "canonical_swe_spine",
            "env_discovery_spine",
            "zero_weight_env",
            "harbor_science",
            "capability_promoter",
            "self_improvement",
            "grounded_action",
        ):
            self.assertIn(req_spine, audit["organs"])
            self.assertTrue(audit["organs"][req_spine]["has_symbol"], req_spine)

    def test_02_phase10b_localized_getafix_repair_and_estitch_flywheel(self) -> None:
        # Unseen zero-line repair with GetafixASTMiner + BM25 token localization
        buggy = (
            "def validate_items(items):\n"
            "    if items == None:\n"
            "        return []\n"
            "    return [x for x in items if x is not None]\n"
        )
        res = self.core.run_unified_repair_pipeline(
            buggy,
            target_lines=(),
            edit_examples=[("if x == None:\n    pass", "if x is None:\n    pass")],
            instruction="fix validate_items None comparison",
            top_k=12,
        )
        self.assertEqual(res["weights"], 0)
        self.assertIn("GetafixASTMiner", res["organs_invoked"])
        self.assertGreaterEqual(res["getafix_ast_proposed"], 1)
        self.assertTrue(
            any("is None" in (c.get("patched_source") or c.get("stmt") or "") for c in res["candidates"])
        )

        # E-Stitch + ReaComp macro compression flywheel >= 3.5x on repeated multi-step workflows
        traces = [
            [
                ("checkout_repo_branch", f"repo_{i}", "main"),
                ("index_symbol_graph", f"pkg_{i}", "python"),
                ("localize_failing_sites", f"test_{i}", "bm25_arise"),
                ("synthesize_ast_patch", f"patch_{i}", "getafix"),
                ("verify_isolated_tests", f"suite_{i}", "--tb=short"),
                ("record_cdcl_nogood", f"log_{i}", "conformal"),
            ]
            for i in range(40)
        ]
        fly = self.core.compile_estitch_macro_flywheel(traces)
        self.assertEqual(fly["macros_induced"], 1)
        self.assertGreaterEqual(fly["compression_ratio"], 3.5)

    def test_03_phase10c_arc_depth4_bidirectional_cegis_and_opine_arc3(self) -> None:
        solver = ArcGestaltEStitchSolver()
        ops = solver.base_ops

        def _gt(g):
            cur = ops["flip_h"](ops["rot90"](ops["grav_S"](ops["crop_nonbg"](to_grid(g)))))
            return [list(r) for r in apply_color_map(cur, {3: 7, 1: 4})]

        ex1 = [[0, 0, 0, 0, 0], [0, 3, 0, 1, 0], [0, 0, 0, 0, 0], [0, 1, 3, 0, 0], [0, 0, 0, 0, 0]]
        ex2 = [[0, 0, 0, 0, 0], [0, 1, 3, 0, 0], [0, 0, 0, 0, 0], [0, 3, 0, 0, 0], [0, 0, 0, 0, 0]]
        t_in = [[0, 0, 0, 0, 0], [0, 0, 3, 1, 0], [0, 0, 0, 0, 0], [0, 1, 0, 3, 0], [0, 0, 0, 0, 0]]
        out = solver.solve_task(
            [{"input": ex1, "output": _gt(ex1)}, {"input": ex2, "output": _gt(ex2)}],
            [{"input": t_in}],
        )
        self.assertTrue(out["solved_train"])
        self.assertEqual(out["predictions"][0], _gt(t_in))

        # OPINE-World mismatch rule rewrite (portal teleport) + Python code synthesis + PRO-LONG query
        emu = TransitionDiffWorldEmulator()
        emu.observe([[0, 0, 0, 0], [0, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 6]], "right", [[0, 0, 0, 0], [0, 0, 2, 0], [0, 0, 0, 0], [0, 0, 0, 6]])
        g0 = [[0, 0, 0, 0], [0, 2, 5, 0], [0, 0, 0, 0], [0, 0, 0, 6]]
        g_port = [[0, 0, 0, 0], [0, 0, 5, 0], [0, 0, 0, 0], [0, 0, 2, 6]]
        obs = emu.observe(g0, "right", g_port)
        self.assertTrue(obs["revised"])
        self.assertEqual(emu.portal_rules.get(5), (3, 2))
        self.assertEqual(emu.predict(g0, "right"), emu._grid_tuple(g_port))
        py_rules = emu.synthesize_python_rules()
        ast.parse(py_rules)
        self.assertIn("opine_world_step", py_rules)
        self.assertEqual(len(emu.query_history(changed_only=True)), 2)

    def test_04_phase10d_semantic_frame_jit_kb_rgb_tactile_and_checkpoint_rollback(self) -> None:
        # Stoichiometry limiting reactant: N2 + 3 H2 -> 2 NH3
        sf_chem = self.core.compile_semantic_frame(
            "N2 + 3 H2 -> 2 NH3. Given 4 moles N2 and 9 moles H2, how many moles of NH3?"
        )
        self.assertTrue(sf_chem["solved"])
        self.assertEqual(sf_chem["frame"], "stoichiometry_conservation")
        self.assertEqual(sf_chem["answer"], 6)

        # Dimensional algebra: Force * Distance -> Work (Joules)
        sf_phys = self.core.compile_semantic_frame(
            "A sled is pushed with 25 newtons over 12 meters. How much energy in joules?"
        )
        self.assertTrue(sf_phys["solved"])
        self.assertEqual(sf_phys["frame"], "dimensional_algebra")
        self.assertEqual(sf_phys["answer"], 300)

        # Live JIT-KB ingestion + FOL deduction
        jit = self.core.jit_compile_knowledge_and_solve(
            ["Mira lives in Bergen. Bergen is a port in Norway."],
            "Where does Mira live?",
        )
        self.assertTrue(jit["answered"])
        self.assertIn("bergen", str(jit["answer"]).lower())

        # Pure-Python RGB contrast + horizontal gap bridging GUI affordance segmentation
        bg = (242, 242, 245)
        rgb = [[bg for _ in range(48)] for _ in range(24)]
        for r in range(2, 6):
            for c in range(2, 16):
                if c % 3 != 0:
                    rgb[r][c] = (30, 110, 210)
        for r in range(16, 20):
            for c in range(30, 44):
                rgb[r][c] = (200, 50, 50)
        segs = segment_rgb_screen_affordances(rgb)
        self.assertEqual(len(segs), 2)
        ui_res = ground_ui_dual_stream("click bottom right widget", pixel_grid=rgb)
        self.assertIsNotNone(ui_res)
        self.assertEqual(ui_res["stream"], "rgb_contrast_fallback")
        self.assertGreaterEqual(ui_res["x"], 30.0)
        self.assertGreaterEqual(ui_res["y"], 16.0)

        # Petri cut-vertex checkpointed workflow rollback
        wf = self.core.execute_checkpointed_workflow(
            [
                ("init_ok", lambda s: s.update({"val": 42}) or s, None),
                ("rm -rf /tmp/bad", lambda s: s.update({"val": -1}) or s, lambda _out: False),
            ],
            {"val": 0},
        )
        self.assertEqual(wf["state"]["val"], 42)
        self.assertEqual(wf["rolled_back_steps"], 1)
        self.assertEqual(wf["checkpoints"], 1)


if __name__ == "__main__":
    unittest.main()
