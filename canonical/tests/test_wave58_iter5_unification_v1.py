"""Wave 58 — Iteration 5 Unification: Instant Learning, JIT Knowledge, MADIL Filters, Cached GUI, & Bare-C GCC."""
from __future__ import annotations

import pathlib
import sys
import unittest

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner


class TestIter5ZeroWeightUnificationV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_bare_c_gcc_direct_repair_and_swe_ast_truthiness(self) -> None:
        files = {
            "bounds.c": "int in_range(int x, int lo, int hi) {\n    return x > lo && x < hi;\n}\n",
            "test_bounds.c": (
                "#include <assert.h>\n"
                "int in_range(int x, int lo, int hi);\n"
                "int main(void) {\n"
                "    assert(in_range(0, 0, 5) == 1);\n"
                "    assert(in_range(3, 0, 5) == 1);\n"
                "    assert(in_range(5, 0, 5) == 0);\n"
                "    return 0;\n"
                "}\n"
            ),
        }
        res = self.core.solve_repo_unified(files, instruction="make lo inclusive in in_range")
        self.assertTrue(res.get("repaired"))
        self.assertIn(res.get("engine"), ("polyglot_repair", "bare_c_gcc"))
        # Verify bare_c_gcc standalone path with `- 1` off-by-one bug
        files2 = {
            "cap.c": "int cap(int n) {\n    return n - 1;\n}\n",
            "test_cap.c": "#include <assert.h>\nint cap(int n);\nint main(void) { assert(cap(4) == 4); return 0; }\n",
        }
        res2 = self.core.solve_repo_unified(files2, instruction="return exact capacity n")
        self.assertTrue(res2.get("repaired"))

        miner = GetafixASTMiner()
        miner.mine_pair("if self.env:\n    x = 1\n", "if self.env is not None:\n    x = 1\n")
        self.assertTrue(miner.explain_edit_class("if cfg:\n    y = 2\n", "if cfg is not None:\n    y = 2\n")["covered"])
        cands = miner.generate_candidates("def f(x):\n    if x:\n        return 1\n    return 0\n", target_lines=[2], max_candidates=40)
        self.assertTrue(any("if x is not None:" in cs for cs, _, _ in cands))

    def test_02_madil_object_predicate_filters_and_sequential_composition(self) -> None:
        # Task A: keep only the object that has an interior cavity, then crop it
        train_a = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 0],
                    [0, 2, 2, 0, 3, 3, 3],
                    [0, 2, 2, 0, 3, 0, 3],
                    [0, 0, 0, 0, 3, 3, 3],
                ],
                "output": [
                    [3, 3, 3],
                    [3, 0, 3],
                    [3, 3, 3],
                ],
            }
        ]
        test_a = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 5, 5, 5, 0, 4, 4, 0],
                    [0, 5, 0, 5, 0, 4, 4, 0],
                    [0, 5, 5, 5, 0, 0, 0, 0],
                ]
            }
        ]
        res_a = self.core.solve_arc_madil(train_a, test_a)
        self.assertTrue(res_a["solved_train"])
        self.assertEqual(res_a["predictions"][0], [[5, 5, 5], [5, 0, 5], [5, 5, 5]])

        # Task B: delete smallest object, preserve larger objects (2 colors across train pairs -> rules out color_map!)
        train_b = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 1, 1, 0, 9, 0],
                    [0, 1, 1, 0, 0, 0],
                    [0, 0, 0, 0, 0, 0],
                ],
                "output": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 1, 1, 0, 0, 0],
                    [0, 1, 1, 0, 0, 0],
                    [0, 0, 0, 0, 0, 0],
                ],
            },
            {
                "input": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 1, 0, 3, 3, 0],
                    [0, 0, 0, 3, 3, 0],
                    [0, 0, 0, 0, 0, 0],
                ],
                "output": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 0, 0, 3, 3, 0],
                    [0, 0, 0, 3, 3, 0],
                    [0, 0, 0, 0, 0, 0],
                ],
            },
        ]
        test_b = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 7, 0, 4, 4, 0],
                    [0, 0, 0, 4, 4, 0],
                    [0, 0, 0, 0, 0, 0],
                ]
            }
        ]
        res_b = self.core.solve_arc_madil(train_b, test_b)
        self.assertTrue(res_b["solved_train"])
        self.assertEqual(res_b["predictions"][0][1][1], 0)
        self.assertEqual(res_b["predictions"][0][1][3], 4)

    def test_03_gui_layout_cache_quadrant_som_ancestor_and_action_verify(self) -> None:
        # Ancestor row disambiguation + layout-hash cache hit on 2nd call
        nodes = [
            {"id": "b1", "role": "button", "name": "Edit", "row_label": "Alice", "bbox": [10, 10, 50, 30], "is_leaf": True, "enabled": True},
            {"id": "b2", "role": "button", "name": "Edit", "row_label": "Bob", "bbox": [10, 50, 50, 70], "is_leaf": True, "enabled": True},
        ]
        r1 = self.core.ground_ui_dual("click Edit Bob", a11y_nodes=nodes)
        r2 = self.core.ground_ui_dual("click Edit Bob", a11y_nodes=nodes)
        self.assertIsNotNone(r1)
        self.assertEqual(r1["node_id"], "b2")
        self.assertFalse(r1.get("layout_cache_hit"))
        self.assertTrue(r2.get("layout_cache_hit"))

        # Dense pixel grid (> 6 widgets) with quadrant SoM filtering
        grid = [[0] * 12 for _ in range(12)]
        for r, c, v in ((1, 1, 2), (1, 5, 3), (1, 9, 4), (5, 1, 5), (5, 9, 6), (9, 1, 7), (9, 9, 8)):
            grid[r][c] = v
            grid[r][c + 1] = v
        pr = self.core.ground_ui_dual("click bottom right widget", a11y_nodes=[], pixel_grid=grid)
        self.assertIsNotNone(pr)
        self.assertGreater(pr["x"], 6.0)
        self.assertGreater(pr["y"], 6.0)

        eff = self.core.verify_ui_action_effect(before_grid=[[0, 1]], after_grid=[[0, 2]])
        self.assertTrue(eff["changed"])
        self.assertEqual(eff["pixel_delta"], 1)

    def test_04_jit_knowledge_compile_and_query_fol_and_cas(self) -> None:
        res_fol = self.core.jit_knowledge_compile_and_query(
            "Every reviewer on security has audit_access. Maya is a reviewer. Maya is on security.",
            "Does Maya have audit_access?",
        )
        self.assertEqual(res_fol["weights"], 0)
        self.assertIs(res_fol["answer"], True)
        self.assertGreater(res_fol["pathhd_edges"], 0)

        res_math = self.core.jit_knowledge_compile_and_query(
            "Linear system verification",
            "solve 2*x + 3*y = 12 and x - y = 1",
        )
        self.assertEqual(res_math["route"], "symbolic_math_cas")
        self.assertEqual(res_math["answer"], {"x": 3.0, "y": 2.0})

    def test_05_instant_learn_flywheel_and_iter5_mega_organs_quarantine_clean(self) -> None:
        traces = [
            {
                "skill": "ast_guard",
                "passed": True,
                "error": "AttributeError: NoneType",
                "fix": "if x is None: return None",
                "code": "def f1(x):\n    return clean(norm(x))\n",
            },
            {
                "skill": "ast_guard",
                "passed": True,
                "error": "AttributeError: NoneType",
                "fix": "if y is None: return None",
                "code": "def f2(y):\n    return clean(norm(y))\n",
            },
        ]
        cyc = self.core.instant_learn_cycle("w58_cycle", traces, query="AttributeError NoneType guard")
        self.assertEqual(cyc["weights"], 0)
        self.assertGreaterEqual(cyc["uek_laws_recorded"], 2)
        self.assertGreater(cyc["evolib"]["bank_size"], 0)

        for attr in (
            "uek_new_memory",
            "gc_compile_goal",
            "gfc_normalize_goal",
            "csr_admit",
            "swe_build_typed_plan",
            "clac_solve_or_learn",
            "ZeroModelOSWorldPolicy",
            "ocr_parse_tsv_positioned",
            "hle_native_research_propose",
            "wordnet_classify_lemma_role",
            "DBSPBeliefRevisionBus",
        ):
            self.assertTrue(hasattr(self.core, attr), f"Missing Iter-5 organ attr: {attr}")

        bum_lines = len((pathlib.Path("/home/user/brain/canonical/runtime/brain_unified_model_v1.py")).read_text().splitlines())
        self.assertLess(bum_lines, 7534)
        self.assertFalse(any("causal_twin_solvers_v1" in k for k in sys.modules))


if __name__ == "__main__":
    unittest.main()
