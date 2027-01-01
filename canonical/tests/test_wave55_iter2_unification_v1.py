"""Non-circular verification tests for Iter-2 zero-weight unification & soundness fixes."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
from canonical.runtime import unified_hidden_capability_federation_v1 as fed


class TestIter2ZeroWeightUnificationV1(unittest.TestCase):
    def setUp(self) -> None:
        self.core = UnifiedZeroWeightCoreV1()

    def test_01_cas_soundness_and_calculus_odes(self) -> None:
        # Must NOT emit false-positive '3x^2 + 1' on product/chain rules
        d1 = self.core.solve_math_prose("derivative of x^3 * sin(x)")
        self.assertTrue(d1["solved"])
        self.assertIn("sin(x)", str(d1["answer"]))
        self.assertIn("cos(x)", str(d1["answer"]))

        d2 = self.core.solve_math("If f(x) = sin(x^2), what is f'(x)?")
        self.assertEqual(str(d2).replace(" ", ""), "2*x*cos(x^2)")

        ode1 = self.core.solve_math_prose("dy/dx + 2y = 0, y(0) = 3")
        self.assertTrue(ode1["solved"])
        self.assertEqual(str(ode1["answer"]).replace(" ", ""), "3*exp(-2*x)")

        integ = self.core.solve_math_prose("integrate x * e^x dx")
        self.assertTrue(integ["solved"])
        self.assertIn("exp(x)", str(integ["answer"]))

    def test_02_solve_universal_knowledge_and_arc3_small_rgb(self) -> None:
        k_ok = self.core.solve_universal({"kind": "knowledge", "query": "What is the pKa of acetic acid in water?"})
        self.assertEqual(k_ok["status"], "answered")
        self.assertEqual(k_ok["answer"], "4.76")

        # Fail-closed on unknown facts (never return unrelated peroxisome/water matches!)
        k_unk = self.core.solve_universal({"kind": "knowledge", "query": "What is the melting point of unobtainium?"})
        self.assertEqual(k_unk["status"], "abstained")
        self.assertIsNone(k_unk["answer"])

        # 2x2 RGB frame via rgb_frame key
        arc_res = self.core.solve_universal({
            "kind": "arc3",
            "rgb_frame": [[(0, 0, 0), (255, 0, 0)], [(0, 255, 0), (0, 0, 255)]],
        })
        self.assertEqual(arc_res["status"], "perceived")
        self.assertGreaterEqual(len(arc_res["objects"]), 3)

    def test_03_solve_repo_unified_python_and_raw_c(self) -> None:
        py_res = self.core.solve_repo_unified({
            "mod.py": "def clamp(x, hi):\n    return x if x > hi else hi\n",
            "test_mod.py": "from mod import clamp\nassert clamp(3, 5) == 3\nassert clamp(6, 5) == 5\n",
        })
        self.assertTrue(py_res["repaired"])
        self.assertIn("x < hi", py_res["patched_files"]["mod.py"])

        c_res = self.core.solve_repo_unified({
            "bounds.c": "int clamp(int x, int hi) {\n    return x > hi ? x : hi;\n}\n",
            "test_bounds.c": "#include <assert.h>\nint clamp(int,int);\nint main(void){ assert(clamp(3,5)==3); assert(clamp(6,5)==5); return 0; }\n",
        })
        self.assertTrue(c_res["repaired"])
        self.assertIn("x < hi", c_res["patched_files"]["bounds.c"])

    def test_04_dark_matter_organs_wired_and_exercised(self) -> None:
        # 1. zero_weight_primitives_v1 symbolic mexpr diff
        self.assertEqual(self.core.symbolic_mexpr_diff("x^3 * sin(x)"), "3x^2*sin(x)+x^3*cos(x)")
        # 2. hdc_semantic_engine_v1 similarity & tokenization
        sim_same = self.core.hdc_semantic_similarity("alpha beta gamma", "alpha beta gamma")
        self.assertGreater(sim_same, 0.99)
        self.assertTrue(self.core.hdc_tokenize_semantic("Parse AST diff cleanly"))
        # 3. unified_fast_spine_v1 + inverted_flywheel_core_v1
        spine = self.core.unified_fast_spine()
        self.assertIsNotNone(spine)
        self.assertIsNotNone(self.core.new_instant_continual_memory())
        self.assertIsNotNone(self.core.new_routed_continual_memory())
        self.assertIsNotNone(self.core.new_cdcl_nogood_memory())
        self.assertIsNotNone(self.core.new_verify_core())
        # 4. epistemic_doc_compiler_agent_v1 + zero_weight_engines_v2 DevOps diag
        cli_c = self.core.compile_cli_help_to_contracts("tool", "Usage: tool [--verbose] [--out FILE]\n")
        self.assertIsNotNone(cli_c)
        diag = self.core.diagnose_devops_output("OSError: [Errno 98] Address already in use", exit_code=1)
        self.assertIsNotNone(diag)
        # 5. multilang_causal_swe_engine_v1 + epistemic_issue_reproducer_v1 + phase_be_flywheel
        with tempfile.TemporaryDirectory() as td:
            js = self.core.solve_js_ts_repo(td)
            self.assertFalse(js["is_js_ts"])
            syms = self.core.scan_repo_symbols(Path(td))
            self.assertIsNotNone(syms)
        mealy = self.core.be_ttt_learn_mealy(lambda w: len(w) % 2, ["a", "b"])
        self.assertIsInstance(mealy, dict)
        # 6. unified_computer_use_agent_v1 environment sense
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "hello.txt").write_text("hi", encoding="utf-8")
            env = self.core.cu_sense_environment(td)
            self.assertIsInstance(env, dict)

    def test_05_arc_stage2_d4_post_composition(self) -> None:
        # 1. Gravity + D4 equivalence
        g1_in = [[1, 0, 0], [0, 0, 0], [0, 2, 0]]
        g1_rot = [[0, 0, 0], [0, 0, 2], [0, 0, 1]]
        g2_in = [[0, 3, 0], [0, 0, 0], [4, 0, 0]]
        g2_rot = [[0, 0, 0], [0, 0, 3], [0, 0, 4]]
        res = self.core.solve_arc_gestalt(
            [{"input": g1_in, "output": g1_rot}, {"input": g2_in, "output": g2_rot}],
            [{"input": [[0, 0, 5], [0, 0, 0], [0, 6, 0]]}],
        )
        self.assertTrue(res["solved_train"])
        self.assertEqual(res["predictions"][0], [[0, 0, 5], [0, 0, 6], [0, 0, 0]])

        # 2. Genuine Stage 2 >> D4_post (OBJECT_PROPERTY_RECOLOR -> rot90)
        # Same color `1` used for BOTH a 3-cell object (area=3 -> 7) and a 1-cell object (area=1 -> 1),
        # so NO global color bijection can solve it in Stage 1; MUST use Stage 2 recolor >> rot90 CCW!
        t1_in = [[1, 1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 0], [0, 0, 1, 0]]
        # Recolored: [[7,7,0,0],[7,0,0,0],[0,0,0,0],[0,0,1,0]] -> rot90 CCW -> [[0,0,0,0],[0,0,0,1],[7,0,0,0],[7,7,0,0]]
        t1_out = [[0, 0, 0, 0], [0, 0, 0, 1], [7, 0, 0, 0], [7, 7, 0, 0]]
        t2_in = [[0, 1, 1, 0], [0, 1, 0, 0], [0, 0, 0, 0], [1, 0, 0, 0]]
        # Recolored: [[0,7,7,0],[0,7,0,0],[0,0,0,0],[1,0,0,0]] -> rot90 CCW -> [[0,0,0,0],[7,0,0,0],[7,7,0,0],[0,0,0,1]]
        t2_out = [[0, 0, 0, 0], [7, 0, 0, 0], [7, 7, 0, 0], [0, 0, 0, 1]]
        res2 = self.core.solve_arc_gestalt(
            [{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}],
            [{"input": [[1, 0, 0, 0], [0, 1, 1, 0], [0, 1, 0, 0], [0, 0, 0, 0]]}],
        )
        self.assertTrue(res2["solved_train"])
        self.assertTrue(
            (">>" in str(res2["program"])) or ("+" in str(res2["program"])),
            msg=str(res2["program"]),
        )
        # Test recolored: [[1,0,0,0],[0,7,7,0],[0,7,0,0],[0,0,0,0]] -> rot90 CCW -> [[0,0,0,0],[0,7,0,0],[0,7,7,0],[1,0,0,0]]
        self.assertEqual(res2["predictions"][0], [[0, 0, 0, 0], [0, 7, 0, 0], [0, 7, 7, 0], [1, 0, 0, 0]])

    def test_06_federation_crypto_stays_fail_closed(self) -> None:
        auth = fed.run_federated_engine("AUTHENTICATED_PARETO_SCHEDULE", {})
        self.assertFalse(auth["pass"])
        docx = fed.run_federated_engine("DOCX_EXACT_TEXT_EDIT", {})
        self.assertFalse(docx["pass"])


if __name__ == "__main__":
    unittest.main()
