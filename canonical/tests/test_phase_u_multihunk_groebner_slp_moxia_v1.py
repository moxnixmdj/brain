#!/usr/bin/env python3
"""Phase U deterministic verification suite:
  U1: Zero-LLM EvolRepair (arXiv:2604.02134) bitmask set-cover multi-hunk SWE patch composer
  U2: Exact Q Gröbner basis + Buchberger cofactor certificate (arXiv:2604.13514 / 2607.06372)
      & Moxia-style (arXiv:2606.00671v4) trust-first verified-or-abstain CAS gate
      (including exact fix of `integrate 3*x^2 + 2*x with respect to x` English-var corruption)
  U3: Exact lossless Re-Pair SLP grammar compressor + Assembly Index bound (arXiv:2608.19228)
  U4: 0-regex `#7249` compat import removal (`lemmatize_*`, `ground_ui_action_v2`, `diagnose_cli_error_v2`)
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseUMultihunkGroebnerSlpMoxia(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_u1_three_hunk_disjoint_swe_repair_end_to_end(self) -> None:
        src = (
            "def score_a(x):\n"
            "    return x > 10\n\n"
            "def score_b(y):\n"
            "    return y < 5\n\n"
            "def score_c(z):\n"
            "    return z * 2\n"
        )
        tests = [
            "assert score_a(10) is True and score_a(9) is False",
            "assert score_b(5) is True and score_b(6) is False",
            "assert score_c(4) == 9",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertIn("setcover_multihunk[3]", str(res.get("repair_mode", "")))
        ns: dict = {}
        exec(compile(res["patched_source"], "<u1>", "exec"), ns, ns)
        for tc in tests:
            exec(compile(tc, "<u1_t>", "exec"), ns, ns)

    def test_u1_four_hunk_greedy_set_cover_composer(self) -> None:
        src = "\n".join(f"def f{i}(x):\n    return x + 0\n" for i in range(4))
        cands = []
        for i in range(4):
            p = src.replace(f"def f{i}(x):\n    return x + 0", f"def f{i}(x):\n    return x + {i + 1}")
            cands.append((1 << i, f"op{i}", 2 + 3 * i, p))
        merged = self.core.compose_disjoint_multihunk_patches(src, cands, 0b1111, baseline_mask=0, max_k=4)
        self.assertGreaterEqual(len(merged), 1)
        lbl, lns, msrc = merged[0]
        self.assertIn("setcover_multihunk[4]", lbl)
        self.assertEqual(len(lns), 4)
        ns: dict = {}
        exec(compile(msrc, "<u1_4>", "exec"), ns, ns)
        for i in range(4):
            self.assertEqual(ns[f"f{i}"](10), 10 + i + 1)

    def test_u1_overlapping_hunks_rejected_cleanly(self) -> None:
        src = "def f(x):\n    return x + 0\n"
        c1 = "def f(x):\n    return x + 1\n"
        c2 = "def f(x):\n    return x + 2\n"
        merged = self.core.compose_disjoint_multihunk_patches(
            src, [(0b01, "a", 2, c1), (0b10, "b", 2, c2)], 0b11, baseline_mask=0
        )
        self.assertEqual(merged, [])

    def test_u2_integrate_with_respect_to_no_english_var_corruption(self) -> None:
        out = self.core.solve_math_verified_or_abstain("integrate 3*x^2 + 2*x with respect to x")
        self.assertEqual(out["status"], "verified", out)
        self.assertTrue(out["verified"])
        ans = str(out["answer"]).replace(" ", "")
        self.assertNotIn("w", ans)
        self.assertNotIn("r", ans)
        self.assertIn("x^3", ans)
        self.assertIn("x^2", ans)
        # Also verify core.solve_math itself no longer returns corrupted English monomials
        raw = str(self.core.solve_math("integrate 3*x^2 + 2*x with respect to x"))
        self.assertNotIn("w", raw)
        self.assertIn("x^3", raw)

    def test_u2_moxia_abstains_on_unsolved_prose_zero_confident_wrong(self) -> None:
        ab = self.core.solve_math_verified_or_abstain(
            "prove the Riemann hypothesis for all nontrivial zeta zeros"
        )
        self.assertEqual(ab["status"], "abstained")
        self.assertFalse(ab["verified"])
        self.assertIsNone(ab["answer"])

    def test_u2_exact_groebner_basis_ideal_membership_and_nonlinear_system(self) -> None:
        # Circle-line intersection: x^2 + y^2 = 25, x + y = 7 -> (3, 4) and (4, 3)
        sol = self.core.solve_poly_system_q(["x^2 + y^2 = 25", "x + y = 7"], ["x", "y"])
        self.assertEqual(sol["status"], "verified", sol)
        self.assertTrue(sol["certified"])
        pairs = {(s["x"], s["y"]) for s in sol["solutions"]}
        self.assertEqual(pairs, {(3, 4), (4, 3)})

        # Certified ideal membership: x^3 - y^3 in <x - y> AND x^2 + y^2 not in <x - y>
        im_yes = self.core.ideal_member_cert_q("x^3 - y^3", ["x - y"], ["x", "y"])
        self.assertTrue(im_yes["certified"])
        self.assertTrue(im_yes["identity_verified"])
        self.assertTrue(im_yes["member"])

        im_no = self.core.ideal_member_cert_q("x^2 + y^2", ["x - y"], ["x", "y"])
        self.assertTrue(im_no["certified"])
        self.assertTrue(im_no["identity_verified"])
        self.assertFalse(im_no["member"])

        # Inconsistent polynomial system: x^2 + y = 1, x^2 + y = 2 -> <1>
        inc = self.core.solve_poly_system_q(["x^2 + y = 1", "x^2 + y = 2"], ["x", "y"])
        self.assertEqual(inc["status"], "inconsistent")
        self.assertTrue(inc["certified"])

    def test_u3_repair_slp_lossless_compression_and_assembly_bound(self) -> None:
        # Highly structured source + bytes test
        sample = ("def step(x, y):\n    return (x + y) * 2\n" * 16).encode("utf-8")
        slp = self.core.repair_slp_compress(sample, max_rules=128)
        self.assertTrue(slp["lossless_verified"])
        self.assertEqual(self.core.repair_slp_expand(slp), sample)
        self.assertGreater(slp["compression_ratio"], 5.0)
        self.assertGreater(slp["num_rules"], 5)
        self.assertLessEqual(slp["bnb_lower_bound"], slp["grammar_size"])

        # String round-trip with power-of-2 unary string ("a"*64 -> 5 freq>=2 rules + axiom len 2 => assembly_index=6 == log2(64))
        u = "a" * 64
        slp_u = self.core.repair_slp_compress(u)
        self.assertTrue(slp_u["lossless_verified"])
        self.assertEqual(self.core.repair_slp_expand(slp_u), u)
        self.assertEqual(slp_u["num_rules"], 5)
        self.assertEqual(slp_u["axiom_len"], 2)
        self.assertEqual(slp_u["assembly_index_ub"], 6)

    def test_u4_zero_regex_kernel_and_removed_7249_duplicate_imports(self) -> None:
        core_text = Path("canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
        self.assertNotIn("from canonical.runtime.zero_weight_nl_cas_v1 import lemmatize_noun", core_text)
        self.assertNotIn("from canonical.runtime.zero_weight_env_v1 import ground_ui_action_v2", core_text)
        self.assertNotIn("from canonical.runtime.zero_weight_env_v1 import diagnose_cli_error_v2", core_text)
        # Ensure active kernel added 0 AST re.* calls across all 4 edited runtime files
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
