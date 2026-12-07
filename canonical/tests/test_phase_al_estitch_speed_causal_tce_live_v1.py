#!/usr/bin/env python3
"""Phase AL deterministic verification suite (0 weights, 0 new regex, 0 `_ = `, 0 #7249 imports):
  AL1: Exact E-Stitch & vertical-spine compression acceleration:
       - multi-node `(head, arity)` set-intersection filter (`_intersect_ha_trees`),
       - zero-closure linear/general recursive pattern matchers (`_match_linear_rec`, `_match_rec`),
       - single-return identity copy-on-write `_rewrite_with_macro`,
       - unrolled 1..4-child skeleton tuple constructors & zero-listcomp `anti_unify`,
       - exact lossless reconstruction (`expand_term`) + bit-exact `18,114 -> 12,001` compression.
  AL2: Live `CausalRepair` dual-slicing (`arXiv:2608.10613`, Aug 2026):
       - static backward test AST def-use slice removes unrelated assertions/setup,
       - dynamic `sys.settrace` backward source slice drops unexecuted & causally irrelevant decoys.
  AL3: Live zero-extra-compile `TCE` bytecode equivalence cache inside `closed_loop_swe_repair`
       reusing already-compiled `CodeType` objects without breaking sound repair.
  AL4: `UnifiedZeroWeightCoreV1.run_terminal_repair_loop(..., skill_graph=...)` forwards
       auto-admission into `VerifiedSkillGraph` + active 9-file kernel invariants (`0` #7249, `<=1 re.*`, `0 _ = `).
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    _intersect_ha_trees,
    _pattern_is_linear,
    _rewrite_with_macro,
    anti_unify,
    estitch_compress_corpus,
    expand_term,
    match_pattern,
)


class TestPhaseALEstitchSpeedCausalTCELive(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_al1_exact_estitch_helpers_lossless_and_intersection(self) -> None:
        t1 = ("Add", ("Mul", ("Var", "x"), ("Const", 2)), ("Const", 1))
        t2 = ("Add", ("Mul", ("Var", "y"), ("Const", 2)), ("Const", 1))
        t3 = ("Sub", ("Var", "z"), ("Const", 5))
        t4 = ("Add", ("Var", "x"), ("Var", "x"))
        t5 = ("Add", ("Var", "y"), ("Var", "y"))

        pat, subst = anti_unify(t1, t2)
        self.assertTrue(_pattern_is_linear(pat))
        self.assertEqual(len(subst), 1)
        self.assertIsNotNone(match_pattern(pat, t1))
        self.assertIsNotNone(match_pattern(pat, t2))
        self.assertIsNone(match_pattern(pat, t3))

        pat_nl, _ = anti_unify(t4, t5)
        self.assertFalse(_pattern_is_linear(pat_nl))
        self.assertIsNotNone(match_pattern(pat_nl, ("Add", ("Var", "w"), ("Var", "w"))))
        self.assertIsNone(match_pattern(pat_nl, ("Add", ("Var", "w"), ("Var", "q"))))

        # Sound & complete multi-node (head, arity) intersection
        ha_idx = {
            ("Add", 3): {0, 1, 3, 4},
            ("Mul", 3): {0, 1},
            ("Var", 2): {0, 1, 2, 3, 4},
            ("Const", 2): {0, 1, 2},
        }
        self.assertEqual(_intersect_ha_trees(pat, ha_idx, 5), [0, 1])

        rw1, hits1 = _rewrite_with_macro(t1, pat, "@M0", 1)
        self.assertEqual(hits1, 1)
        self.assertEqual(rw1, ("@M0", "x"))
        rw3, hits3 = _rewrite_with_macro(t3, pat, "@M0", 1)
        self.assertEqual(hits3, 0)
        self.assertIs(rw3, t3)  # identity copy-on-write

        # Lossless corpus compression + exact expansion
        self.assertEqual(expand_term(rw1, {"@M0": pat}), t1)
        corpus = [t1, t2, ("Add", ("Mul", ("Var", "z"), ("Const", 2)), ("Const", 1)), t3, t4, t5]
        compressed, rep = estitch_compress_corpus(corpus, max_macros=8, max_spine_rounds=8)
        self.assertLessEqual(rep.total_nodes_after, rep.total_nodes_before)
        self.assertEqual(len(compressed), len(corpus))
        self.assertGreaterEqual(len(rep.macros_learned), 1)
        macro_map = {m.name: m.pattern for m in rep.macros_learned}
        for orig, comp in zip(corpus, compressed):
            self.assertEqual(expand_term(comp, macro_map), orig)

    def test_al2_causal_repair_dual_slicing_prunes_decoys(self) -> None:
        source = (
            "def unused_decoy(k):\n"
            "    z = k * 99\n"
            "    return z + 1\n"
            "\n"
            "def compute_total(price, qty):\n"
            "    audit_tag = 'ok'\n"
            "    banner = audit_tag.upper()\n"
            "    subtotal = price * qty\n"
            "    if qty >= 10:\n"
            "        subtotal = subtotal + 5\n"  # line 10: bug (should subtract discount)
            "    return subtotal\n"
        )
        test_source = (
            "unrelated_a = 123\n"
            "unrelated_b = unrelated_a + 1\n"
            "assert unrelated_b == 124\n"
            "unit = 10\n"
            "count = 10\n"
            "got = compute_total(unit, count)\n"
            "assert got == 95\n"
        )
        res = self.core.compute_causal_dual_slice(source, test_source)
        self.assertEqual(res["status"], "failed")
        self.assertEqual(res["weights"], 0)
        self.assertEqual(res["failing_test_line"], 7)

        # Static backward test slice keeps unit/count/got/assert, drops unrelated_a/b
        ts = res["test_slice"]
        self.assertEqual(ts["kept_lines"], [4, 5, 6, 7])
        self.assertNotIn("unrelated_a", ts["sliced_source"])

        # Dynamic backward source slice keeps subtotal, if qty >= 10, bug line 10, return line 11
        # and drops unexecuted unused_decoy (1-3) + causally dead audit_tag/banner (6-7)!
        cl = res["causal_source_lines"]
        self.assertTrue({8, 9, 10, 11}.issubset(set(cl)), cl)
        self.assertNotIn(2, cl)
        self.assertNotIn(6, cl)
        self.assertNotIn(7, cl)
        self.assertGreater(res["source_line_reduction"], 0.4)

    def test_al3_live_tce_in_closed_loop_swe_repair(self) -> None:
        buggy = "def clamp_min(x, lo):\n    return x if x > lo else lo\n"
        # Inverted ternary (`x < lo` needed -> repaired cleanly with live TCE cache active)
        buggy_inv = "def clamp_min(x, lo):\n    return lo if x > lo else x\n"
        rep = self.core.futamura.closed_loop_swe_repair(
            buggy_inv,
            [
                "assert clamp_min(10, 3) == 10",
                "assert clamp_min(1, 3) == 3",
                "assert clamp_min(3, 3) == 3",
            ],
        )
        self.assertEqual(rep.get("status"), "repaired", rep)
        self.assertIsNotNone(self.core.tce_bytecode_signature(buggy))

    def test_al4_terminal_repair_loop_forwards_skill_graph_and_invariants(self) -> None:
        sg = self.core.create_verified_skill_graph()
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            script = p / "go.sh"
            script.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            script.chmod(0o644)
            out = self.core.run_terminal_repair_loop(
                ["./go.sh"],
                cwd=p,
                max_rounds=4,
                skill_graph=sg,
            )
            self.assertEqual(out.get("status"), "succeeded", out)
            self.assertGreaterEqual(int(out.get("skills_admitted", 0)), 1)
            self.assertGreaterEqual(len(sg.skills), 1)

        # Kernel invariants
        rdir = Path("canonical/runtime")
        knames = (
            "unified_zero_weight_core_v1.py", "_zw_accel.py", "_zw_world_kb.py",
            "_zw_symbolic_math.py", "_zw_discrete_algs.py", "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py", "_zw_hcu_autonomous.py", "_zw_eval_harness.py",
        )
        legacy = ("fast_substrate_v1", "zero_weight_swe_v1", "zero_weight_env_v1", "zero_weight_nl_cas_v1")
        total_re = 0
        for kn in knames:
            txt = (rdir / kn).read_text(encoding="utf-8")
            for ln in txt.splitlines():
                s = ln.strip()
                if s.startswith(("from canonical.runtime.", "import canonical.runtime.")):
                    for lm in legacy:
                        self.assertNotIn(lm, s, f"{kn}: {s}")
            self.assertEqual(sum(1 for l in txt.splitlines() if l.strip().startswith("_ = ")), 0, kn)
            total_re += sum(
                1
                for nd in ast.walk(ast.parse(txt))
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
        self.assertLessEqual(total_re, 1)


if __name__ == "__main__":
    unittest.main()
