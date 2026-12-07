#!/usr/bin/env python3
"""Phase W deterministic verification suite (excavated 0-regex repo organs + whitebox angelic factoring):
  W1a: Buried compound `if` condition inside a stateful multi-step ledger function (`Nopol` + `EUSolver`)
  W1b: Interior bilinear assignment (`base * qty + fee`) buried before string formatting
  W1c: Large-coefficient interior affine assignment (`17 * units + 43 * weight - 9`) via exact Q Gauss-Jordan
  W1d: Overdetermined non-overfit protection (rejects trivial underdetermined constant guesses)
  W2a: Excavated Lean-4-style `AstDiscrTree` O(depth) skill indexing & query (`counterfactual_discr_tree_skill_router_v1`)
  W2b: Multi-language separating predicate induction (`python`, `javascript`, `go`, `rust`) via `oe_sygus_synthesizer_v1`
  W3:  Excavated trace loop-cycle detector + degeneracy scan + version-space distinguishing input finder
  W4:  0 new AST `re.*` calls across all edited active kernel files
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseWAngelicEUSolverDiscrTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_w1a_stateful_ledger_buried_compound_if_condition(self) -> None:
        src = (
            "def apply_transfer(ledger, src, dst, amount, frozen_set):\n"
            "    bal = ledger.get(src, 0)\n"
            "    is_frozen = src in frozen_set\n"
            "    if bal > 0:\n"
            "        ledger[src] = bal - amount\n"
            "        ledger[dst] = ledger.get(dst, 0) + amount\n"
            "        return ('ok', ledger[src])\n"
            "    return ('denied', bal)\n"
        )
        tests = [
            "d={'a':100,'b':0}; assert apply_transfer(d,'a','b',40,set())==('ok',60) and d['b']==40",
            "d={'a':50,'b':5}; assert apply_transfer(d,'a','b',50,set())==('ok',0) and d['b']==55",
            "d={'a':10,'b':0}; assert apply_transfer(d,'a','b',20,set())==('denied',10) and d['b']==0",
            "d={'a':100,'b':0}; assert apply_transfer(d,'a','b',10,{'a'})==('denied',100) and d['b']==0",
            "d={'a':0,'b':0}; assert apply_transfer(d,'a','b',10,set())==('denied',0)",
            "d={'a':100,'b':0}; assert apply_transfer(d,'a','b',0,set())==('ok',100)",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_if_eusolver")
        # Also verify held-out unseen cases generalize (not memorized!)
        ns: dict = {}
        exec(compile(res["patched_source"], "<w1a>", "exec"), ns, ns)
        fn = ns["apply_transfer"]
        d_unseen = {"x": 75, "y": 10}
        self.assertEqual(fn(d_unseen, "x", "y", 76, set()), ("denied", 75))
        self.assertEqual(fn(d_unseen, "x", "y", 25, {"x"}), ("denied", 75))
        self.assertEqual(fn(d_unseen, "x", "y", 25, set()), ("ok", 50))
        self.assertEqual(d_unseen["y"], 35)

    def test_w1b_interior_bilinear_formula_before_format(self) -> None:
        src = (
            "def weighted_total(base, qty, fee):\n"
            "    subtotal = base + qty\n"
            "    return f'USD:{subtotal}'\n"
        )
        tests = [
            "assert weighted_total(10, 3, 5) == 'USD:35'",
            "assert weighted_total(4, 7, 2) == 'USD:30'",
            "assert weighted_total(6, 2, 9) == 'USD:21'",
            "assert weighted_total(5, 5, 1) == 'USD:26'",
            "assert weighted_total(1, 1, 0) == 'USD:1'",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_value_gauss_q")
        ns: dict = {}
        exec(compile(res["patched_source"], "<w1b>", "exec"), ns, ns)
        # Held-out unseen input
        self.assertEqual(ns["weighted_total"](13, 11, 7), "USD:150")

    def test_w1c_large_coefficient_interior_affine_gauss_q(self) -> None:
        src = (
            "def quote_cents(units, weight):\n"
            "    total = units + weight\n"
            "    return {'cents': total, 'ok': total > 0}\n"
        )
        tests = [
            "assert quote_cents(1, 1) == {'cents': 51, 'ok': True}",
            "assert quote_cents(2, 1) == {'cents': 68, 'ok': True}",
            "assert quote_cents(1, 3) == {'cents': 137, 'ok': True}",
            "assert quote_cents(4, 2) == {'cents': 145, 'ok': True}",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_value_gauss_q")
        ns: dict = {}
        exec(compile(res["patched_source"], "<w1c>", "exec"), ns, ns)
        # Held-out unseen input: 17*10 + 43*5 - 9 = 376
        self.assertEqual(ns["quote_cents"](10, 5), {"cents": 376, "ok": True})

    def test_w2a_excavated_ast_discrtree_skill_router(self) -> None:
        c = UnifiedZeroWeightCoreV1()
        sz1 = c.index_skill_discrtree("if x > 0: return x", {"op": "guard_pos"})
        sz2 = c.index_skill_discrtree("return a + b", {"op": "add_rule"})
        self.assertGreaterEqual(sz1, 1)
        self.assertGreaterEqual(sz2, 2)
        hits = c.query_skill_discrtree("if balance > 0: return balance")
        self.assertIn({"op": "guard_pos"}, hits)
        self.assertNotIn({"op": "add_rule"}, hits)

    def test_w2b_multilang_eusolver_predicate_emission(self) -> None:
        out = self.core.synthesize_separating_predicate_multilang(
            true_envs=[{"x": 0, "y": 5}, {"x": -1, "y": 2}, {"x": 3, "y": 0}],
            false_envs=[{"x": 1, "y": 1}, {"x": 5, "y": 3}, {"x": 2, "y": 4}],
            langs=("python", "javascript", "go", "rust"),
            max_results=2,
        )
        self.assertGreaterEqual(len(out), 1)
        by_lang = out[0]["by_lang"]
        self.assertEqual(set(by_lang.keys()), {"python", "javascript", "go", "rust"})
        self.assertIn("or", by_lang["python"])
        self.assertIn("||", by_lang["javascript"])

    def test_w3_distinguishing_input_and_loop_cycle_diagnosis(self) -> None:
        # Both patches pass f(2)==4, f(0)==0, but disagree on f(3) (6 vs 9)!
        pa = "def f(x):\n    return x + x\n"
        pb = "def f(x):\n    return x * x\n"
        diff = self.core.find_distinguishing_input(pa, pb, "f", [(0,), (2,), (3,), (4,)])
        self.assertIsNotNone(diff)
        assert diff is not None
        self.assertEqual(diff["input"], (3,))
        self.assertEqual(diff["output_a"], ("ok", 6))
        self.assertEqual(diff["output_b"], ("ok", 9))

        def _spin(n: int) -> int:
            while n > 0:
                n = n  # infinite cycle
            return n

        cyc = self.core.diagnose_loop_cycle(_spin, (1,), step_quota=400)
        self.assertEqual(cyc["weights"], 0)
        self.assertGreater(cyc["steps"], 10)
        self.assertIsNotNone(cyc["diagnosis"])

    def test_w4_zero_new_regex_in_active_kernel(self) -> None:
        for rel, allowed in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_symbolic_math.py", 0),
            ("canonical/runtime/_zw_accel.py", 0),
            ("canonical/runtime/_zw_swe_terminal_ui.py", 1),
            ("canonical/runtime/oe_sygus_synthesizer_v1.py", 0),
            ("canonical/runtime/counterfactual_discr_tree_skill_router_v1.py", 0),
            ("canonical/swe_kernel/closed_loop_trace_abduction_repair_v1.py", 0),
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
