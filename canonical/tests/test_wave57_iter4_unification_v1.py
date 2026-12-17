"""Wave 57 — Iteration 4 Unification & Non-Circular Capability Gates (0 neural weights)."""
from __future__ import annotations

import math
import sys
import unittest

from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
from canonical.runtime.unified_zero_weight_core_v1 import (
    FirstOrderAGMMemory,
    UnifiedZeroWeightCoreV1,
)
from canonical.runtime.zero_weight_nl_cas_v1 import BroadEnglishDRSParser
from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner


class TestIter4ZeroWeightUnificationV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_pure_python_arc3_zero_numpy_zero_quarantine(self) -> None:
        frame = [
            [0, 0, 0, 0, 0, 0],
            [0, 2, 2, 0, 0, 0],
            [0, 2, 2, 0, 5, 0],
            [0, 0, 0, 0, 5, 0],
            [0, 0, 3, 3, 3, 0],
            [0, 0, 0, 0, 0, 0],
        ]
        res = self.core.solve_arc3_pure_py(frame)
        self.assertEqual(res["weights"], 0)
        self.assertTrue(res["agent_ready"])
        self.assertEqual(res["regions_count"], 4)  # bg + 3 foreground objects
        self.assertFalse(any("causal_twin_solvers_v1" in k for k in sys.modules))

    def test_02_madil_invertible_object_decomposition(self) -> None:
        # Task A: extract unique-color/largest object and rotate 90 deg
        train_a = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 1, 1, 0, 0, 0],
                    [0, 1, 0, 0, 0, 0],
                    [0, 0, 0, 0, 3, 0],
                    [0, 0, 0, 0, 0, 0],
                ],
                "output": [
                    [1, 1],
                    [0, 1],
                ],
            },
            {
                "input": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 0, 4, 0, 0, 0],
                    [0, 0, 0, 2, 2, 0],
                    [0, 0, 0, 2, 2, 0],
                    [0, 0, 0, 2, 0, 0],
                ],
                "output": [
                    [2, 2, 2],
                    [0, 2, 2],
                ],
            },
        ]
        test_a = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 7, 0, 0, 0, 0],
                    [0, 0, 0, 5, 5, 0],
                    [0, 0, 0, 0, 5, 0],
                    [0, 0, 0, 0, 0, 0],
                ]
            }
        ]
        res_a = self.core.solve_arc_madil(train_a, test_a)
        self.assertTrue(res_a["solved_train"])
        self.assertEqual(res_a["weights"], 0)
        self.assertEqual(res_a["predictions"][0], [[0, 5], [5, 5]])

        # Task B: MADIL local per-object interior cavity fill across multi-object grid
        train_b = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 2, 2, 2, 0, 3, 3, 3],
                    [0, 2, 0, 2, 0, 3, 0, 3],
                    [0, 2, 2, 2, 0, 3, 3, 3],
                    [0, 0, 0, 0, 0, 0, 0, 0],
                ],
                "output": [
                    [0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 2, 2, 2, 0, 3, 3, 3],
                    [0, 2, 2, 2, 0, 3, 3, 3],
                    [0, 2, 2, 2, 0, 3, 3, 3],
                    [0, 0, 0, 0, 0, 0, 0, 0],
                ],
            }
        ]
        test_b = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 4, 4, 4, 0, 0, 0, 0],
                    [0, 4, 0, 4, 0, 6, 6, 6],
                    [0, 4, 4, 4, 0, 6, 0, 6],
                    [0, 0, 0, 0, 0, 6, 6, 6],
                ]
            }
        ]
        res_b = self.core.solve_arc_madil(train_b, test_b)
        self.assertTrue(res_b["solved_train"])
        self.assertEqual(res_b["predictions"][0][2][2], 4)
        self.assertEqual(res_b["predictions"][0][3][6], 6)

    def test_03_nl_drs_passive_boundary_pronouns_commit_vp_and_meme(self) -> None:
        self.assertEqual(
            self.core.reason_english_3val(
                "The server was restarted by the engineer after it crashed.",
                "Who restarted the server?",
            ),
            ["engineer"],
        )
        self.assertIs(
            self.core.reason_english_3val(
                "Carol sent Dave the report and he saved it.",
                "Did Dave save the report?",
            ),
            True,
        )
        parsed = self.core.parse_ccg("This makes `_create_unique_sql` behave like `_create_index_sql`.")
        self.assertTrue(bool(parsed))
        mem = FirstOrderAGMMemory()
        self.core.ccg.ingest_paragraph("Every intern on alpha has prod_key. Alice is an intern. Alice is on alpha.", mem)
        BroadEnglishDRSParser.deduce_memory(mem)
        self.assertIs(self.core.ccg.answer_question("Does Alice have prod_key?", mem, three_valued=True), True)
        self.core.ccg.ingest_paragraph("No intern on alpha has prod_key.", mem)
        self.assertIsNot(self.core.ccg.answer_question("Does Alice have prod_key?", mem, three_valued=True), True)

    def test_04_dual_stream_pixel_glyph_ocr_and_layout(self) -> None:
        # Empty A11y tree; two foreground bitmap widgets matching "+" vs "X" glyph templates
        tpls = {
            "save": [
                [0, 1, 0],
                [1, 1, 1],
                [0, 1, 0],
            ],
            "close": [
                [1, 0, 1],
                [0, 1, 0],
                [1, 0, 1],
            ],
        }
        grid = [
            [0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 5, 0, 5, 0, 0, 5, 0, 0],
            [0, 0, 5, 0, 0, 5, 5, 5, 0],
            [0, 5, 0, 5, 0, 0, 5, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0],
        ]
        # Note "+" is one 4-connected component (5..7, 1..3), while "X" diagonal pixels are separate unless 4-connected;
        # use contiguous "+" vs solid box template for 4-connected component OCR!
        tpls2 = {
            "add": [
                [0, 1, 0],
                [1, 1, 1],
                [0, 1, 0],
            ],
            "confirm": [
                [1, 1, 1],
                [1, 1, 1],
                [1, 1, 1],
            ],
        }
        grid2 = [
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 5, 5, 5, 0, 0, 0, 5, 0, 0],
            [0, 5, 5, 5, 0, 0, 5, 5, 5, 0],
            [0, 5, 5, 5, 0, 0, 0, 5, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        ]
        res = self.core.ground_ui_dual("click add", a11y_nodes=[], pixel_grid=grid2, glyph_templates=tpls2)
        self.assertIsNotNone(res)
        self.assertEqual(res["name"], "add")
        self.assertGreater(res["x"], 5.0)

    def test_05_swe_try_except_fence_multihunk_and_recursive_estitch(self) -> None:
        miner = GetafixASTMiner()
        src = "def parse(b):\n    s = b.decode()\n    return s\n"
        cands = miner.generate_candidates(src, target_lines=[2], max_candidates=60)
        self.assertTrue(any("try_except" in rdesc and "try:" in cs for cs, rdesc, _ in cands))

        src_sib = (
            "def _fast_parse(x):\n    return x\n"
            "def slow_parse(x):\n    return x\n"
            "def a():\n    return slow_parse(1)\n"
            "def b():\n    return slow_parse(2)\n"
        )
        cands_sib = miner.generate_candidates(src_sib, target_lines=[6, 8], max_candidates=80)
        self.assertTrue(any("_fast_parse(1)" in cs and "_fast_parse(2)" in cs for cs, _, _ in cands_sib))

        pairs = [
            ("", "def f1(a):\n    return normalize(strip_ws(a)) + 1\n"),
            ("", "def f2(b):\n    return normalize(strip_ws(b)) + 2\n"),
            ("", "def f3(c):\n    return normalize(strip_ws(c)) + 3\n"),
        ]
        comp = miner.mine_nary_estitch_macros(pairs, max_macros=6, rounds=2)
        self.assertTrue(comp["lossless_verified"])
        self.assertGreater(comp["depth_collapse_k"], 1.0)

    def test_06_evolib_ig_consolidation_and_federation_boundaries(self) -> None:
        traces = [
            {"skill": "slice_ast", "passed": True, "code": "def a(x):\n    return strip_ws(x.lower())\n"},
            {"skill": "slice_ast", "passed": True, "code": "def b(y):\n    return strip_ws(y.lower())\n"},
            {"skill": "guess_only", "passed": False, "code": "def c(z):\n    return z\n"},
        ]
        ev = self.core.evo_lib_consolidate("t_iter4", traces)
        self.assertEqual(ev["weights"], 0)
        self.assertGreaterEqual(ev["bank_size"], 2)
        self.assertTrue(all(hasattr(self.core, attr) for attr in (
            "MinimalArc3Agent",
            "solve_by_observable_precondition",
            "vocab_diagnose",
            "caplaw_compose",
            "demo_sufficiency",
            "edit_kind_operators_of",
            "world_probe_effect",
            "closure_classify_residual",
            "swe_analyze_module_ast",
            "solve_python_with_container_bridge",
            "harbor_compile_witness",
            "swebench_engine_diagnosis",
        )))
        # Plain numeric list auto-lifted for TB_SCIENCE_PERIODIC_KERNEL
        tb = run_federated_engine(
            "TB_SCIENCE_PERIODIC_KERNEL",
            {"series": [math.sin(0.5 * i) for i in range(12)]},
            goal="fit period",
        )
        self.assertTrue(tb["pass"])
        # Cryptographic boundary stays strictly fail-closed
        crypto = run_federated_engine("AUTHENTICATED_PARETO_SCHEDULE", {"goal": "verify"}, goal="verify")
        self.assertFalse(crypto["pass"])


if __name__ == "__main__":
    unittest.main()
