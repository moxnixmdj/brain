#!/usr/bin/env python3
"""Phase Y deterministic verification suite (0 weights, 0 new regex, 0 `_ = `, 0 task templates):
  Y1: C99 COGSObsEGraph interior non-polynomial synthesis (`max(a, b) + c` inside dict return)
  Y2a: Live 1-arg custom object method discovery on `ast.Return` (`book.quote_with_tax(tax_pct)`)
  Y2b: Live 1-arg custom object method discovery on interior `ast.Assign` (`router.lookup_handler(path)`)
  Y2c: Live 0-arg custom object method discovery on `ast.Return` (`tok.fingerprint()`)
  Y2d: Live in-scope sibling helper function wrapping (`clamp_unit(raw)`, SyPet component synthesis)
  Y3: Zero-LLM SSR continual self-play flywheel (inject -> solve -> AstDiscrTree + SkillForge + Re-Pair SLP)
  Y4: `ALBI` (arXiv:2611.05039) metamorphic semantic anonymization gate — solver MUST still pass when
      every user class/function/method/param/local identifier is renamed to opaque `_s0, _s1, _m0, ...`!
  Y5: Active-kernel invariants (`0` new `re.*`, `0` `_ = ` lines)
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseYCogsSypetSsrAnonymize(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_y1_cogs_obsegraph_interior_non_polynomial(self) -> None:
        src = (
            "def blend(a, b, c):\n"
            "    out = a + b + c\n"
            "    return {'v': out}\n"
        )
        tests = [
            "assert blend(3, 8, 2) == {'v': 10}",
            "assert blend(9, 4, 1) == {'v': 10}",
            "assert blend(5, 5, 3) == {'v': 8}",
            "assert blend(1, 7, 4) == {'v': 11}",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_value_cogs_egraph")
        ns: dict = {}
        exec(compile(res["patched_source"], "<y1>", "exec"), ns, ns)
        self.assertEqual(ns["blend"](12, 6, 5), {"v": 17})
        self.assertEqual(ns["blend"](2, 19, 3), {"v": 22})

    def test_y2a_live_1arg_method_on_return(self) -> None:
        src = (
            "class PriceBook:\n"
            "    def __init__(self, base):\n"
            "        self.base = base\n"
            "    def quote_with_tax(self, rate):\n"
            "        return self.base + (self.base * rate) // 100\n"
            "def compute_due(book, tax_pct):\n"
            "    return book.base\n"
        )
        tests = [
            "assert compute_due(PriceBook(200), 15) == 230",
            "assert compute_due(PriceBook(500), 10) == 550",
            "assert compute_due(PriceBook(100), 0) == 100",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_live_obj_reflection")
        self.assertEqual(res["synthesized_expr"], "book.quote_with_tax(tax_pct)")
        ns: dict = {}
        exec(compile(res["patched_source"], "<y2a>", "exec"), ns, ns)
        self.assertEqual(ns["compute_due"](ns["PriceBook"](400), 25), 500)

    def test_y2b_live_1arg_method_on_interior_assign(self) -> None:
        src = (
            "class Router:\n"
            "    def __init__(self, table):\n"
            "        self.table = table\n"
            "        self.default = '404'\n"
            "    def lookup_handler(self, path):\n"
            "        return self.table.get(path, self.default)\n"
            "def dispatch(router, path):\n"
            "    handler = router.default\n"
            "    return f'CALL:{handler}'\n"
        )
        tests = [
            "rt = Router({'/a': 'alpha', '/b': 'beta'})\nassert dispatch(rt, '/a') == 'CALL:alpha'",
            "rt = Router({'/a': 'alpha', '/b': 'beta'})\nassert dispatch(rt, '/b') == 'CALL:beta'",
            "rt = Router({'/a': 'alpha'})\nassert dispatch(rt, '/missing') == 'CALL:404'",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_live_obj_reflection")
        self.assertEqual(res["synthesized_expr"], "router.lookup_handler(path)")

    def test_y2c_live_0arg_method_on_return(self) -> None:
        src = (
            "class Token:\n"
            "    def __init__(self, raw):\n"
            "        self.raw = raw\n"
            "    def fingerprint(self):\n"
            "        return self.raw.strip().upper()\n"
            "def get_fp(tok):\n"
            "    return tok.raw\n"
        )
        tests = [
            "assert get_fp(Token(' ab1 ')) == 'AB1'",
            "assert get_fp(Token('xy9')) == 'XY9'",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["synthesized_expr"], "tok.fingerprint()")

    def test_y2d_live_sibling_helper_function_wrap(self) -> None:
        src = (
            "def clamp_unit(v):\n"
            "    return 0 if v < 0 else (100 if v > 100 else v)\n"
            "def normalize_score(raw):\n"
            "    val = raw\n"
            "    return {'score': val}\n"
        )
        tests = [
            "assert normalize_score(-15) == {'score': 0}",
            "assert normalize_score(42) == {'score': 42}",
            "assert normalize_score(180) == {'score': 100}",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["synthesized_expr"], "clamp_unit(raw)")
        ns: dict = {}
        exec(compile(res["patched_source"], "<y2d>", "exec"), ns, ns)
        self.assertEqual(ns["normalize_score"](999), {"score": 100})
        self.assertEqual(ns["normalize_score"](-1), {"score": 0})

    def test_y3_zero_llm_ssr_continual_self_play_flywheel(self) -> None:
        fresh = UnifiedZeroWeightCoreV1()
        programs = [
            {
                "entity": "pkg/billing.py",
                "source": (
                    "def cap_val(x):\n"
                    "    return 0 if x < 0 else x\n"
                    "def invoice_line(qty, unit_price):\n"
                    "    clean_q = cap_val(qty)\n"
                    "    total = clean_q * unit_price\n"
                    "    msg = f'DUE:{total}'\n"
                    "    return msg\n"
                ),
                "test_cases": [
                    "assert invoice_line(3, 20) == 'DUE:60'",
                    "assert invoice_line(-4, 20) == 'DUE:0'",
                    "assert invoice_line(0, 99) == 'DUE:0'",
                ],
            },
            {
                "entity": "pkg/parse.py",
                "source": (
                    "class ParseLimit(Exception):\n"
                    "    pass\n"
                    "def safe_exec(fn):\n"
                    "    try:\n"
                    "        return fn()\n"
                    "    except (ValueError, ParseLimit):\n"
                    "        return None\n"
                ),
                "test_cases": [
                    "assert safe_exec(lambda: 5) == 5",
                    "assert safe_exec(lambda: int('z')) is None",
                    "def _p(): raise ParseLimit('x')\nassert safe_exec(_p) is None",
                ],
            },
        ]
        out = fresh.run_continual_self_play_flywheel(programs, max_mutants_per_program=6)
        self.assertEqual(out["weights"], 0)
        self.assertEqual(out["spend_usd"], 0.0)
        self.assertGreaterEqual(out["mutants_injected"], 4)
        self.assertGreaterEqual(out["mutants_solved"], 4)
        self.assertGreaterEqual(out["discrtree_size"], 2)
        # Verify alpha-renamed unseen query hits the compiled skill in AstDiscrTree!
        hits = fresh.query_skill_discrtree("other_var = some_input")
        self.assertTrue(any(h.get("fault_kind") == "drop_unary_call" for h in hits), hits)

    def test_y4_albi_metamorphic_semantic_anonymization_invariance(self) -> None:
        # Must solve 100% identically after EVERY user identifier is wiped to opaque _s0, _m0, ...
        src = (
            "class PriceBook:\n"
            "    def __init__(self, base):\n"
            "        self.base = base\n"
            "    def quote_with_tax(self, rate):\n"
            "        return self.base + (self.base * rate) // 100\n"
            "def compute_due(book, tax_pct):\n"
            "    return book.base\n"
        )
        tests = [
            "assert compute_due(PriceBook(200), 15) == 230",
            "assert compute_due(PriceBook(500), 10) == 550",
            "assert compute_due(PriceBook(100), 0) == 100",
        ]
        anon = self.core.semantic_anonymize_python(src, tests)
        self.assertGreaterEqual(anon["renamed_count"], 7)
        self.assertNotIn("PriceBook", anon["source"])
        self.assertNotIn("quote_with_tax", anon["source"])
        self.assertNotIn("compute_due", anon["source"])
        res_anon = self.core.closed_loop_swe_repair_instant(anon["source"], anon["test_cases"])
        self.assertEqual(res_anon["status"], "repaired", res_anon)
        self.assertEqual(res_anon["repair_mode"], "angelic_live_obj_reflection")

    def test_y5_kernel_invariants_zero_regex_zero_noop(self) -> None:
        for rel, allowed_re in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_swe_terminal_ui.py", 1),
        ]:
            txt = Path(rel).read_text(encoding="utf-8")
            self.assertEqual(
                sum(1 for l in txt.splitlines() if l.strip().startswith("_ = ")),
                0,
                f"Found `_ = ` line in {rel}",
            )
            re_hits = sum(
                1
                for nd in ast.walk(ast.parse(txt))
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
            self.assertLessEqual(re_hits, allowed_re, f"{rel} has {re_hits} re.* calls")


if __name__ == "__main__":
    unittest.main()
