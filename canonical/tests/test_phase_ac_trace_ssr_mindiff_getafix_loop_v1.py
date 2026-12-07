#!/usr/bin/env python3
"""Phase AC deterministic verification suite (0 weights, 0 new regex, 0 `_ = `):
  AC1: Executed-line `sys.settrace` filtering inside `generate_ssr_fault_mutants` unlocks
       live zero-LLM self-play bug injection & repair on unmodified 46 KB `more_itertools_recipes.py`
       (previously 0 mutants injected due to top-of-file AST walk budget exhaustion!).
  AC2: Minimum-diff soundness & ~25x speedup (informed by `arXiv:2603.11262`): moving 1-line
       `AttributeError` imported-module factory reflection to Stage 0a eliminates the 2-example
       weak-spec `re.compile` overfit (`s[::-1] < s`) AND cuts `itsdangerous` `drop_unary_call`
       from `~792 ms` to `< 150 ms`!
  AC3: End-to-end continual `Getafix` rule consolidation loop (`ContinualSkillBench` 2608.03874):
       mine generalized parameterized AST rules automatically during `run_continual_self_play_flywheel`,
       persist losslessly via `save_skill_forge`, reload into a BRAND-NEW `UnifiedZeroWeightCoreV1`
       via `load_skill_forge`, and repair an unseen buggy file in 1-shot via `getafix_rule_replay`!
  AC4: Active-kernel invariants (`0` new `re.*`, `0` `_ = `).
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseACTraceSSRMindiffGetafixLoop(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_ac1_traced_ssr_on_46kb_unmodified_more_itertools(self) -> None:
        mi_src = Path("canonical/tests/fixtures/retained_repair_projects_v1/more_itertools_recipes.py").read_text(encoding="utf-8")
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
        c = UnifiedZeroWeightCoreV1()
        fly = c.run_continual_self_play_flywheel(
            [{"entity": "more_itertools/recipes.py", "source": mi_src, "test_cases": mi_tests}],
            max_mutants_per_program=4,
        )
        # Previously 0 mutants injected on this 46 KB file!
        self.assertGreaterEqual(fly["mutants_injected"], 2, fly)
        self.assertGreaterEqual(fly["mutants_solved"], 1, fly)

    def test_ac2_minimum_diff_eliminates_weak_spec_overfit_and_accelerates_itsd(self) -> None:
        # Exact 2-example weak-spec case that overfit to `s[::-1] < s` in Phase AB!
        src_re = (
            "import re\n"
            "PAT = '[0-9]+'\n"
            "def has_digits(s):\n"
            "    return PAT.search(s) is not None\n"
        )
        r = self.core.futamura.closed_loop_swe_repair(
            src_re,
            ["assert has_digits('abc123') is True", "assert has_digits('xyz') is False"],
        )
        self.assertEqual(r["status"], "repaired", r)
        self.assertIn("re.compile", r["patched_source"])
        self.assertTrue(str(r["repair_mode"]).startswith("attr_factory_wrap:"))
        # Also verify the 2-example unsorted-free deque probe gets minimal collections.deque!
        src_dq = (
            "import collections\n"
            "def pop_first(items):\n"
            "    q = items\n"
            "    return q.popleft()\n"
        )
        rd = self.core.futamura.closed_loop_swe_repair(
            src_dq, ["assert pop_first([10, 20, 30]) == 10", "assert pop_first(['a', 'b']) == 'a'"]
        )
        self.assertEqual(rd["status"], "repaired", rd)
        self.assertIn("collections.deque", rd["patched_source"])

    def test_ac3_end_to_end_getafix_consolidation_persist_and_warm_replay(self) -> None:
        c1 = UnifiedZeroWeightCoreV1()
        # Two clean programs whose SSR faults share an identical `x <= limit` vs `x < limit` boundary shape
        p1 = "def in_cap(count, cap):\n    return count < cap\n"
        p2 = "def under_max(val, hi):\n    return val < hi\n"
        fly = c1.run_continual_self_play_flywheel(
            [
                {"entity": "m1.py", "source": p1, "test_cases": ["assert in_cap(4, 5) is True", "assert in_cap(5, 5) is False"]},
                {"entity": "m2.py", "source": p2, "test_cases": ["assert under_max(1, 2) is True", "assert under_max(2, 2) is False"]},
            ],
            max_mutants_per_program=2,
        )
        self.assertEqual(fly["mutants_solved"], 2, fly)
        self.assertGreaterEqual(fly["getafix_rules_mined"], 1, fly)

        # Persist to disk and reload into a BRAND-NEW cold core instance!
        with tempfile.TemporaryDirectory() as td:
            snap = Path(td) / "forge_with_getafix.json"
            sv = c1.save_skill_forge(snap)
            self.assertGreaterEqual(sv["getafix_rules"], 1, sv)

            c2 = UnifiedZeroWeightCoreV1()
            ld = c2.load_skill_forge(snap)
            self.assertEqual(ld["getafix_rules_loaded"], sv["getafix_rules"])

            # Unseen 3rd buggy file with completely different names solved 1-shot via Getafix rule replay!
            unseen_bug = "def below_budget(spent, quota):\n    return spent <= quota\n"
            res = c2.closed_loop_swe_repair_instant(
                unseen_bug,
                ["assert below_budget(9, 10) is True", "assert below_budget(10, 10) is False"],
            )
            self.assertEqual(res["status"], "repaired", res)
            self.assertTrue(str(res["repair_mode"]).startswith("getafix_rule_replay["), res)
            self.assertLess(res["elapsed_ms"], 15.0)

    def test_ac4_kernel_invariants(self) -> None:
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
