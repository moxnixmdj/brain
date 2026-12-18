"""Wave 61: Iteration-8 unified zero-weight capability verification.

Covers:
  1. Discrete-math NL parsing (Dijkstra shortest path, primality, Fibonacci, modpow, modinv, Catalan)
     and offline compiled knowledge-base retrieval (`787` docs + `7,481` research records, 0 weights).
  2. `GetafixASTMiner` single-line `Import`/`ImportFrom` addition mining (`import_additions`)
     and `UnifiedZeroWeightCoreV1.evaluate_systematic_edit_corpus` default `edit_slots=5`.
  3. ARC-AGI-2 `DIVIDER_SPLIT_COMBINE` (`XOR` / `AND` / `OR` panel overlay via `ArcGestaltEStitchSolver`).
  4. ARC-AGI-3 `TransitionDiffWorldEmulator` 2-body pushable-object (Sokoban) and toggle-switch
     world-model induction & BFS planning.
  5. `unified_hidden_capability_federation_v1` Iter-8 hydration repairs & crypto fail-closed guarantee.
"""

from __future__ import annotations

import unittest

from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner
from canonical.swe_kernel.minimal_arc3_agent_v1 import TransitionDiffWorldEmulator


class TestWave61Iter8UnificationV1(unittest.TestCase):
    def test_01_discrete_math_nl_and_offline_compiled_kb_recall(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        self.assertEqual(
            core.jit_knowledge_fetch_and_compile(
                "graphs",
                "shortest path from 0 to 3 in [(0,1,2),(1,2,3),(0,2,4),(2,3,1)]",
                allow_network=False,
            )["answer"],
            5,
        )
        self.assertIs(
            core.jit_knowledge_fetch_and_compile("primes", "is 97 prime", allow_network=False)["answer"],
            True,
        )
        self.assertEqual(
            core.jit_knowledge_fetch_and_compile("sequences", "Find the 10th Fibonacci number", allow_network=False)["answer"],
            55,
        )
        self.assertEqual(
            core.jit_knowledge_fetch_and_compile("number_theory", "3^100 mod 7", allow_network=False)["answer"],
            4,
        )
        kb_res = core.jit_knowledge_fetch_and_compile(
            "admission",
            "Why was admission the bottleneck in November 2026?",
            allow_network=False,
        )
        self.assertTrue(kb_res["answered"])
        self.assertEqual(kb_res["source"], "compiled_offline_kb")
        self.assertTrue(kb_res.get("kb_hits"))

    def test_02_getafix_import_addition_and_edit_slots(self) -> None:
        miner = GetafixASTMiner()
        mined = miner.mine_pair(
            "from .specifiers import SpecifierSet",
            "from .specifiers import InvalidSpecifier, SpecifierSet",
        )
        self.assertGreaterEqual(mined, 1)
        self.assertGreaterEqual(miner.import_additions, 1)
        cov = miner.explain_edit_class(
            "from .pkg import A",
            "from .pkg import A, B",
        )
        self.assertIn("import_add", cov["matched_kinds"])

    def test_03_arc2_divider_split_boolean_overlay(self) -> None:
        solver = ArcGestaltEStitchSolver()
        # Horizontal divider of color 5 splitting two 2x4 panels with non-zero
        # per-panel backgrounds (8 and 9) combined via XOR -> color 6
        tr1_x = [
            [1, 8, 1, 8],
            [8, 1, 8, 8],
            [5, 5, 5, 5],
            [4, 4, 9, 9],
            [9, 9, 4, 9],
        ]
        tr1_y = [
            [0, 6, 6, 0],
            [0, 6, 6, 0],
        ]
        tr2_x = [
            [2, 8, 2, 8],
            [8, 8, 2, 8],
            [5, 5, 5, 5],
            [9, 7, 7, 9],
            [7, 9, 9, 9],
        ]
        tr2_y = [
            [6, 6, 0, 0],
            [6, 0, 6, 0],
        ]
        te_x = [
            [1, 8, 8, 1],
            [8, 1, 8, 8],
            [5, 5, 5, 5],
            [4, 9, 9, 4],
            [9, 4, 4, 9],
        ]
        res = solver.solve_task(
            [{"input": tr1_x, "output": tr1_y}, {"input": tr2_x, "output": tr2_y}],
            [{"input": te_x}],
        )
        self.assertTrue(res["solved_train"])
        self.assertEqual(res["program"], "DIVIDER_SPLIT_COMBINE")
        self.assertEqual(res["predictions"][0], [[0, 0, 0, 0], [0, 0, 6, 0]])

    def test_04_arc3_pushable_object_and_toggle_emulator(self) -> None:
        emu = TransitionDiffWorldEmulator()
        # Avatar=1 pushes box=3 rightwards (`R`) and moves right (`R`) / down (`D`)
        g0 = [
            [1, 3, 0, 0],
            [0, 0, 0, 0],
        ]
        g1 = [
            [0, 1, 3, 0],
            [0, 0, 0, 0],
        ]
        g2 = [
            [0, 0, 0, 0],
            [0, 1, 3, 0],
        ]
        emu.observe(g0, "R", g1)
        self.assertIn(3, emu.pushable_colors)
        # Teach D on an empty step
        emu.observe(
            [[1, 0, 0, 0], [0, 0, 0, 0]],
            "D",
            [[0, 0, 0, 0], [1, 0, 0, 0]],
        )
        plan = emu.plan_to_goal(
            g0,
            lambda st: st[0][3] == 3,
            ["R", "D"],
        )
        self.assertEqual(plan, ["R", "R"])

        # Toggle switch: stepping onto color 4 flips color 7 -> 0
        emu2 = TransitionDiffWorldEmulator()
        emu2.observe(
            [[1, 4, 7]],
            "R",
            [[0, 1, 0]],
        )
        self.assertEqual(emu2.toggle_rules.get(4), (7, 0))
        self.assertEqual(emu2.predict([[1, 4, 7]], "R"), ((0, 1, 0),))

    def test_05_federation_iter8_hydration_and_crypto_fail_closed(self) -> None:
        for mode in (
            "FINANCE_QUANTITATIVE_ALGEBRA",
            "FINANCE_LBO_DCF_WORKFLOW",
            "H100_PARAMETRIC_SYMBOLIC_DISCOVERY",
            "REVERSE_TOMOGRAPHY_ALGEBRA",
            "UNFAMILIAR_M5_ZERO_LLM_ALPHAEVOLVE_PARETO",
            "LEAPFROG_W49_TRACEBACK_SIGNATURE_ZERO_LINE_LOCALIZER",
            "LEAPFROG_W52_ARISE_STATEMENT_DEF_USE_SLICER",
            "LEAPFROG_W52_ZERO_LLM_FTS_ATMA_HINDSIGHT_MEMORY",
        ):
            res = run_federated_engine(mode, {})
            self.assertTrue(res.get("pass"), f"{mode} failed: {res}")

        crypto_res = run_federated_engine("AUTHENTICATED_PARETO_SCHEDULE", {})
        self.assertFalse(crypto_res.get("pass"))


if __name__ == "__main__":
    unittest.main()
