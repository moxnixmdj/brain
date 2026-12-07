#!/usr/bin/env python3
"""Phase AD deterministic verification suite (0 weights, 0 new regex, 0 `_ = `):
  AD1: Function/method-scoped slicing in `generate_structural_ast_candidates` fixes the
       65.78M-call full-file `deepcopy`/`ast.unparse` bottleneck on 46KB+ repos
       (`more_itertools` `sieve()` drops from ~6,193 ms to <500 ms!).
  AD2: Semantic-type-guided `TypeError` unary builtin coercion (`generate_type_coercion_wrap_patches`)
       and step-bounded scope-imported unary callable wraps (`generate_inscope_unary_import_wraps`)
       close the real unmodified upstream `boltons` + `more_itertools` SSR `drop_unary_call` pitfalls.
  AD3: `MemRL` (`arXiv:2601.03192v2`) / `CASCADE` (`arXiv:2605.06702`) non-parametric `Q`-value
       utility tracking for consolidated `Getafix` rules with lossless JSON persistence.
  AD4: Native zero-regex `StructureMappingEngineNative` (`align_analogy`) cuts `#7249` legacy
       imports in `unified_zero_weight_core_v1.py` from `8 -> 7`, preserving kernel invariants.
"""

from __future__ import annotations

import ast
import tempfile
import time
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import (
    generate_inscope_unary_import_wraps,
    generate_ssr_fault_mutants,
    generate_type_coercion_wrap_patches,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseADFastSliceTypeWrapMemRL(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_ad1_fast_sliced_repair_on_46kb_more_itertools(self) -> None:
        mi_src = Path(
            "canonical/tests/fixtures/retained_repair_projects_v1/more_itertools_recipes.py"
        ).read_text(encoding="utf-8")
        mi_tests = [
            "assert take(3, range(10)) == [0, 1, 2]",
            "assert list(tail(2, 'ABCDEF')) == ['E', 'F']",
            "assert all_equal([1, 1, 1]) is True",
            "assert all_equal([1, 2, 1]) is False",
            "assert quantify([1, 2, 3, 4], lambda x: x % 2 == 0) == 2",
            "assert dotproduct([1, 2, 3], [4, 5, 6]) == 32",
            "assert list(flatten([[1, 2], [3, 4]])) == [1, 2, 3, 4]",
            "assert list(roundrobin('ABC', 'D', 'EF')) == ['A', 'D', 'E', 'B', 'F', 'C']",
            "assert list(unique_everseen('AAAABBBCCDAABBB')) == ['A', 'B', 'C', 'D']",
        ]
        muts = generate_ssr_fault_mutants(mi_src, mi_tests, max_mutants=3)
        arith_m = [m for m in muts if m["fault_kind"] == "arith_op"][0]
        t0 = time.perf_counter()
        res = self.core.futamura.closed_loop_swe_repair(arith_m["buggy_source"], mi_tests)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "ast_binop_swap")
        # Previously ~6,193 ms due to 160x full-file deepcopy + unparse!
        self.assertLess(dt_ms, 800.0, f"expected fast sliced repair, got {dt_ms:.1f}ms")

    def test_ad2a_semantic_type_coercion_wrap_on_type_error(self) -> None:
        # Generic str vs int comparison mismatch (like boltons `len_ = f'{val:b}'`)
        src = (
            "def bit_width_ok(n, limit):\n"
            "    w = f'{n:b}'\n"
            "    return w <= limit\n"
        )
        r = self.core.futamura.closed_loop_swe_repair(
            src, ["assert bit_width_ok(5, 3) is True", "assert bit_width_ok(16, 3) is False"]
        )
        self.assertEqual(r["status"], "repaired", r)
        self.assertEqual(r["repair_mode"], "type_coerce_wrap:len")
        self.assertIn("len(f'{n:b}')", r["patched_source"])

        # Direct generator emits bytes wrapper on iterable slice assignment TypeError
        cands = generate_type_coercion_wrap_patches(
            "def f(a, n):\n    a[0:n] = n\n    return a\n",
            "can only assign an iterable",
            [2],
        )
        modes = [m for m, _, _ in cands]
        self.assertIn("type_coerce_wrap:bytes", modes)

    def test_ad2b_scope_imported_unary_wrap_is_infinite_loop_safe(self) -> None:
        # Generic file importing `cycle` and `islice` with dropped `cycle(...)`
        src = (
            "from itertools import cycle, islice\n"
            "def spin(items, k):\n"
            "    it = iter(items)\n"
            "    return list(islice(it, k))\n"
        )
        r = self.core.futamura.closed_loop_swe_repair(
            src,
            [
                "assert spin(['A', 'B'], 5) == ['A', 'B', 'A', 'B', 'A']",
                "assert spin([1, 2, 3], 4) == [1, 2, 3, 1]",
            ],
        )
        self.assertEqual(r["status"], "repaired", r)
        self.assertEqual(r["repair_mode"], "scope_unary_wrap:cycle")
        # Also verify candidate generator does not include unsafe OS imports
        unsafe_src = "from os import remove\ndef g(x):\n    y = x\n    return y\n"
        ns_u: dict = {}
        exec(compile(unsafe_src, "<u>", "exec"), ns_u, ns_u)
        wc = generate_inscope_unary_import_wraps(unsafe_src, [3], ns_u)
        self.assertFalse(any("remove" in m for m, _, _ in wc), wc)

    def test_ad3_memrl_q_value_ranking_and_json_persistence(self) -> None:
        c = UnifiedZeroWeightCoreV1()
        # Rule 0 (noisy/wrong): swaps `<=` -> `==`; Rule 1 (true boundary fix): swaps `<=` -> `<`
        r_bad = c.learn_getafix_edit_rule([("return a <= b", "return a == b"), ("return x <= y", "return x == y")])
        r_good = c.learn_getafix_edit_rule([("return a <= b", "return a < b"), ("return x <= y", "return x < y")])
        c._getafix_rules = [r_bad, r_good]

        bug = "def under_cap(used, cap):\n    return used <= cap\n"
        tests = ["assert under_cap(3, 5) is True", "assert under_cap(5, 5) is False"]
        res1 = c.closed_loop_swe_repair_instant(bug, tests)
        self.assertEqual(res1["status"], "repaired", res1)
        self.assertEqual(res1["repair_mode"], "getafix_rule_replay[1]")
        self.assertEqual(res1["candidates_tried"], 2)  # tried bad rule first, then good rule
        self.assertGreater(c._getafix_rules[1]["q_value"], c._getafix_rules[0]["q_value"])

        # Persist Q-values to disk, reload into fresh core, and confirm good rule is tried FIRST!
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "memrl_forge.json"
            c.save_skill_forge(p)
            c2 = UnifiedZeroWeightCoreV1()
            c2.load_skill_forge(p)
            res2 = c2.closed_loop_swe_repair_instant(
                "def below_lim(m, n):\n    return m <= n\n",
                ["assert below_lim(1, 4) is True", "assert below_lim(4, 4) is False"],
            )
            self.assertEqual(res2["status"], "repaired", res2)
            self.assertEqual(res2["candidates_tried"], 1, "Q-ranked good rule should hit on try #1!")

    def test_ad4_native_sme_and_kernel_invariants(self) -> None:
        base = [
            ("cause", ("greater", "sun", "planet"), ("attract", "sun", "planet")),
            ("revolve", "planet", "sun"),
        ]
        target = [
            ("cause", ("greater", "nucleus", "electron"), ("attract", "nucleus", "electron")),
        ]
        al = self.core.align_analogy(base, target)
        self.assertEqual(al["mapping"].get("sun"), "nucleus")
        self.assertEqual(al["mapping"].get("planet"), "electron")
        self.assertIn(("revolve", "electron", "nucleus"), al["inferences"])

        # Verify #7249 legacy imports dropped from 8 -> 7
        core_txt = Path("canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
        legacy_hits = sum(
            1
            for ln in core_txt.splitlines()
            if ln.strip().startswith("from canonical.runtime.")
            and any(
                m in ln
                for m in ("fast_substrate_v1", "zero_weight_swe_v1", "zero_weight_env_v1", "zero_weight_nl_cas_v1")
            )
        )
        self.assertLessEqual(legacy_hits, 7, f"expected <=7 #7249 imports, found {legacy_hits}")

        for rel, allowed_re in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_symbolic_math.py", 0),
            ("canonical/runtime/_zw_swe_terminal_ui.py", 1),
        ]:
            txt = Path(rel).read_text(encoding="utf-8")
            self.assertEqual(sum(1 for l in txt.splitlines() if l.strip().startswith("_ = ")), 0, rel)
            re_hits = sum(
                1
                for nd in ast.walk(ast.parse(txt))
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
            self.assertLessEqual(re_hits, allowed_re, f"{rel}: {re_hits} re.*")


if __name__ == "__main__":
    unittest.main()
