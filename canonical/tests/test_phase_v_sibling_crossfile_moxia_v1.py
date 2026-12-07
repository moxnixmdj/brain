#!/usr/bin/env python3
"""Phase V deterministic verification suite:
  V1: Zero-LLM SiblingRepair (arXiv:2605.06209) single-file & cross-file coupled sibling broadcast
      (solves simultaneous k-sibling defects with 0 intermediate test signal in O(N))
  V2: Cross-file & intra-file disjoint bitmask set-cover patch composer in
      `closed_loop_multifile_swe_repair` (EvolRepair + AgenticRepair, neighbor_tests guarded)
  V3: Universal Moxia trust-first gate on `core.solve_math` (fixes multivariate
      `antiderivative of 3*x^2 with respect to t` -> `3*t*x^2`, blocks silent-wrong `'0'`,
      routes natural-prose nonlinear polynomial systems to certified Q Gröbner elimination)
  V4: `scope_source` forwarding in >120-LOC function slicer + `max_candidates` honored in
      `solve_swe_compile_away` + 0 new AST `re.*` calls
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import generate_structural_ast_candidates
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseVSiblingCrossfileMoxia(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_v1_single_file_coupled_three_sibling_zero_intermediate_signal(self) -> None:
        src = (
            "def check_alpha(x):\n"
            "    return x > 10\n\n"
            "def check_beta(y):\n"
            "    return y > 10\n\n"
            "def check_gamma(z):\n"
            "    return z > 10\n"
        )
        tests = [
            "assert check_alpha(10) and check_beta(10) and check_gamma(10) and not check_alpha(9)"
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertIn("sibling_broadcast[3]", str(res.get("repair_mode", "")))
        self.assertEqual(res.get("sibling_sites"), 3)
        ns: dict = {}
        exec(compile(res["patched_source"], "<v1a>", "exec"), ns, ns)
        exec(compile(tests[0], "<v1a_t>", "exec"), ns, ns)

    def test_v1_cross_file_coupled_three_sibling_zero_intermediate_signal(self) -> None:
        files = {
            "spkg/__init__.py": "",
            "spkg/a.py": "def ok_a(x):\n    return x > 0\n",
            "spkg/b.py": "def ok_b(y):\n    return y > 0\n",
            "spkg/c.py": "def ok_c(z):\n    return z > 0\n",
        }
        tests = [
            "from spkg.a import ok_a; from spkg.b import ok_b; from spkg.c import ok_c; "
            "assert ok_a(0) and ok_b(0) and ok_c(0) and not ok_a(-1)"
        ]
        res = self.core.futamura.closed_loop_multifile_swe_repair(files, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertIn("mf_sibling_broadcast[3s/3f]", str(res.get("repair_mode", "")))
        self.assertEqual(set(res["patched_files"].keys()), {"spkg/a.py", "spkg/b.py", "spkg/c.py"})

    def test_v1_coupled_method_sibling_broadcast_split_to_rsplit(self) -> None:
        src = (
            "def host_a(s):\n    return s.split('@', 1)\n\n"
            "def host_b(t):\n    return t.split('@', 1)\n"
        )
        tests = [
            "assert host_a('a@b@c') == ['a@b', 'c'] and host_b('u@v@w') == ['u@v', 'w']"
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertIn("sibling_broadcast[2]", str(res.get("repair_mode", "")))

    def test_v2_three_file_independent_set_cover_and_neighbor_guard(self) -> None:
        files = {
            "pkg/__init__.py": "",
            "pkg/a.py": "def fa(x):\n    return x > 10\n",
            "pkg/b.py": "def fb(y):\n    return y < 5\n",
            "pkg/c.py": "def fc(z):\n    return z * 2\n",
        }
        tests = [
            "from pkg.a import fa; assert fa(10) is True and fa(9) is False",
            "from pkg.b import fb; assert fb(5) is True and fb(6) is False",
            "from pkg.c import fc; assert fc(4) == 9",
        ]
        res = self.core.futamura.closed_loop_multifile_swe_repair(
            files,
            tests,
            neighbor_tests=["from pkg.a import fa; assert fa(11) is True"],
        )
        self.assertEqual(res["status"], "repaired", res)
        self.assertIn("mf_setcover[3h/3f]", str(res.get("repair_mode", "")))
        self.assertEqual(set(res["patched_files"].keys()), {"pkg/a.py", "pkg/b.py", "pkg/c.py"})

        # Contradictory neighbor test MUST reject the merged multi-file patch (soundness)
        rej = self.core.futamura.closed_loop_multifile_swe_repair(
            files,
            tests,
            neighbor_tests=["from pkg.a import fa; assert fa(10) is False"],
        )
        self.assertEqual(rej["status"], "no_patch_found")
        self.assertGreaterEqual(rej.get("neighbor_rejected", 0), 1)

    def test_v3_multivariate_antiderivative_fixed_not_zero(self) -> None:
        raw = self.core.solve_math("antiderivative of 3*x^2 with respect to t")
        self.assertIsNotNone(raw)
        clean = str(raw).replace(" ", "")
        self.assertNotEqual(clean, "0")
        self.assertIn("3", clean)
        self.assertIn("t", clean)
        self.assertIn("x^2", clean)

        gated = self.core.solve_math_verified_or_abstain("antiderivative of 3*x^2 with respect to t")
        self.assertEqual(gated["status"], "verified", gated)
        self.assertTrue(gated["verified"])

    def test_v3_prose_nonlinear_polynomial_systems_routed_to_certified_groebner(self) -> None:
        for q in (
            "solve system: x^2 + y^2 = 25, x + y = 7",
            "solve x^2 + y^2 = 25 and x + y = 7",
        ):
            ans = self.core.solve_math(q)
            self.assertIsInstance(ans, list, f"query={q!r} got={ans!r}")
            pairs = {(s["x"], s["y"]) for s in ans}
            self.assertEqual(pairs, {(3, 4), (4, 3)})

            v = self.core.solve_math_verified_or_abstain(q)
            self.assertEqual(v["status"], "verified")
            self.assertEqual(v["check"], "groebner_buchberger_and_substitution")

    def test_v4_large_file_slicer_forwards_scope_source_and_compile_away_caps_candidates(self) -> None:
        # Build >130-line module so the >120-line function/class slicer activates
        padding = "\n".join(f"CONST_{i} = {i}" for i in range(125))
        src = (
            padding
            + "\n\nclass Pricer:\n"
            + "    def __init__(self, unit_price):\n"
            + "        self.unit_price = unit_price\n"
            + "    def compute_total(self, unit_count):\n"
            + "        total_price = self.unit_price * unit_count\n"
            + "        return self.unit_price\n"
        )
        fl = len(src.splitlines())
        cands_with_scope = generate_structural_ast_candidates(src, [fl], max_candidates=120, scope_source=src)
        self.assertTrue(
            any(op == "ast_scope_var_subst" and "return total_price" in cs for op, _, _, cs in cands_with_scope),
            "Expected scope_source ast_scope_var_subst inside >120-line sliced class",
        )
        cands_no_scope = generate_structural_ast_candidates(src, [fl], max_candidates=120, scope_source=None)
        self.assertFalse(
            any(op == "ast_scope_var_subst" for op, _, _, _ in cands_no_scope),
        )

        # Verify solve_swe_compile_away honors max_candidates cap on Layer 4 proposer output
        novel_src = "def tag_v5(s):\n    return s\n"
        novel_tests = ["assert tag_v5('  Hi ') == 'v5|hi|22'"]
        seen_cands = ["def tag_v5(s):\n    return 'wrong'\n", "def tag_v5(s):\n    t = s.strip().lower()\n    return f'v5|{t}|{len(t)*11}'\n"]
        capped = self.core.solve_swe_compile_away(
            novel_src,
            novel_tests,
            cold_miss_proposer=lambda _pkt: seen_cands,
            max_candidates=1,
        )
        self.assertNotEqual(capped["status"], "repaired")

    def test_v4_zero_new_regex_calls_in_active_kernel(self) -> None:
        for rel, allowed in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_symbolic_math.py", 0),
            ("canonical/runtime/_zw_accel.py", 0),
            ("canonical/runtime/_zw_swe_terminal_ui.py", 1),
        ]:
            tree = ast.parse(Path(rel).read_text(encoding="utf-8"))
            re_hits = sum(
                1
                for nd in ast.walk(tree)
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
            self.assertLessEqual(re_hits, allowed, f"{rel} has {re_hits} re.* calls")


if __name__ == "__main__":
    unittest.main()
