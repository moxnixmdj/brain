#!/usr/bin/env python3
"""Phase AG deterministic verification suite (0 weights, 0 new regex, 0 `_ = `):
  AG1: 100% retirement of ALL 14 `#7249` legacy compat imports from `unified_zero_weight_core_v1.py`
       (`fast_substrate_v1`, `zero_weight_swe_v1`, `zero_weight_env_v1`, `zero_weight_nl_cas_v1` = 0!).
  AG2: `OpineActiveWorldModelNative` + `Kepler` (`arXiv:2610.00834`, Sep 2026) retrospective
       transition audit & pre-observation conditional prediction check + Angluin L* key-door split.
  AG3: Exact zero-regex symbolic math soundness fixes & compositional solvers:
       - Taylor / Maclaurin series with `around x0` / `at x = x0` (fixes bogus `'0'` on `sin(x)`/`exp(x)`).
       - Cyclic group `Z_n` exact generators (`phi(n)`), subgroups (`tau(n)`), & elements of order `d`
         (fixes bogus `12` -> `2` on `Z_12` elements of order `4`!).
       - Exact symbolic limits via repeated L'Hopital (`0/0`) & rational `x -> oo`.
       - Exact Q piecewise linear `|...|` equations, inclusion-exclusion divisibility, modular remainder,
         multinomial word anagrams, binomial coin & fair dice probability, `det`/`inv`/`trace` shorthands.
  AG4: Native `_zw_nl_drs` 3-valued reasoning + lossless `X-Tree` tokenization wired into
       `run_continual_self_play_flywheel`.
"""

from __future__ import annotations

import ast
import unittest
from fractions import Fraction
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseAGZeroLegacyKeplerLimitsXTree(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_ag1_zero_legacy_7249_imports_and_kernel_invariants(self) -> None:
        core_txt = Path("canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
        legacy_mods = (
            "fast_substrate_v1",
            "zero_weight_swe_v1",
            "zero_weight_env_v1",
            "zero_weight_nl_cas_v1",
        )
        found = [
            (idx + 1, ln.strip())
            for idx, ln in enumerate(core_txt.splitlines())
            if ln.strip().startswith(("from canonical.runtime.", "import canonical.runtime."))
            and any(m in ln for m in legacy_mods)
        ]
        self.assertEqual(found, [], f"Expected ZERO #7249 imports, found: {found}")

        for rel, allowed_re in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_symbolic_math.py", 0),
            ("canonical/runtime/_zw_nl_drs.py", 0),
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

    def test_ag2_opine_native_lstar_split_and_kepler_audits(self) -> None:
        # 1D corridor in a 3x5 grid: BG=(0,0,0), AGENT=(0,255,0), KEY=(255,255,0), DOOR=(255,0,0), GOAL=(0,0,255)
        BG, AG, KEY, DOOR, GOAL = (0, 0, 0), (0, 255, 0), (255, 255, 0), (255, 0, 0), (0, 0, 255)

        def _render(ac: int, has_key: bool) -> list[list[tuple[int, int, int]]]:
            g = [[BG for _ in range(5)] for _ in range(3)]
            if not has_key:
                g[1][0] = KEY
            g[1][3] = DOOR
            g[1][4] = GOAL
            g[1][ac] = AG
            return g

        wm = self.core.create_opine_world_model(["left", "right", "up", "down"])
        # 1. Move right from col 1 -> col 2 (discovers agent & right vector)
        wm.verify_conditional_prediction(_render(1, False), "right", _render(2, False))
        # 2. Bump locked door from col 2 -> col 2 (blocked without key)
        wm.verify_conditional_prediction(_render(2, False), "right", _render(2, False))
        # 3. Repeat bump: conditional prediction MUST accurately predict blocked!
        chk_blk = wm.verify_conditional_prediction(_render(2, False), "right", _render(2, False))
        self.assertTrue(chk_blk["known_before"], chk_blk)
        self.assertTrue(chk_blk["matched"], chk_blk)
        # 4. Walk left to pick up KEY at col 0
        wm.verify_conditional_prediction(_render(2, False), "left", _render(1, False))
        wm.verify_conditional_prediction(_render(1, False), "left", _render(0, True))
        # 5. Walk back right and pass unlocked DOOR (triggers Angluin L* latent split!)
        wm.verify_conditional_prediction(_render(0, True), "right", _render(1, True))
        wm.verify_conditional_prediction(_render(1, True), "right", _render(2, True))
        chk_open = wm.verify_conditional_prediction(_render(2, True), "right", _render(3, True))
        self.assertTrue(chk_open["observed"]["split"], chk_open)
        self.assertGreaterEqual(wm.latent_splits, 1)
        # 6. Reach GOAL with reward=1.0
        wm.verify_conditional_prediction(_render(3, True), "right", _render(4, True), reward=1.0, done=True)

        # Kepler retrospective audit: AFTER L* split, ALL 9 historical transitions must match with 0 contradictions!
        audit = wm.audit_retrospective_transitions()
        self.assertEqual(audit["total"], 9, audit)
        self.assertEqual(audit["exact_matches"], 9, audit)
        self.assertEqual(audit["contradictions"], 0, audit)
        self.assertTrue(audit["auditable_clean"], audit)
        # Planner proposes a valid action
        self.assertIn(wm.choose_action(_render(1, False)), ("left", "right", "up", "down"))

    def test_ag3_symbolic_math_soundness_fixes_and_compositional_limits(self) -> None:
        # 1. Fixed Taylor & Maclaurin series (previously returned bogus '0'!)
        ts_sin = self.core.solve_math("Taylor series of sin(x) around 0 order 5")
        self.assertNotEqual(ts_sin, "0")
        self.assertIn("x^5/120", str(ts_sin))
        self.assertIn("x^3/6", str(ts_sin))
        ts_exp = self.core.solve_math("Taylor series of exp(x) around 0 order 4")
        self.assertIn("x^4/24", str(ts_exp))
        ts_cos = self.core.solve_math("Maclaurin series of cos(x) order 4")
        self.assertIn("x^4/24", str(ts_cos))
        self.assertIn("x^2/2", str(ts_cos))
        # Non-zero rational expansion center
        ts_shift = self.core.solve_math("Taylor series of x^2 around 1 order 2")
        self.assertIsNotNone(ts_shift)
        self.assertNotEqual(ts_shift, "0")

        # 2. Fixed cyclic group Z_12 elements of order 4 (previously returned bogus 12!)
        self.assertEqual(self.core.solve_math("cyclic group of order 12 elements of order 4"), 2)
        self.assertEqual(self.core.solve_math("cyclic group of order 12 elements of order 5"), 0)
        self.assertEqual(self.core.solve_math("cyclic group of order 12 generators"), 4)
        self.assertEqual(self.core.solve_math("cyclic group of order 12 subgroups"), 6)

        # 3. Exact symbolic limits (L'Hopital 0/0 + rational oo)
        self.assertEqual(self.core.solve_math("limit of (x^2 - 1)/(x - 1) as x -> 1"), 2)
        self.assertEqual(self.core.solve_math("limit of sin(x)/x as x -> 0"), 1)
        self.assertEqual(self.core.solve_math("limit of (1 - cos(x))/x^2 as x -> 0"), Fraction(1, 2))
        self.assertEqual(self.core.solve_math("limit of (3*x^2 + 2*x)/(6*x^2 - 1) as x -> oo"), Fraction(1, 2))
        self.assertEqual(self.core.solve_math("limit of (x + 1)/(x^2 + 1) as x -> infinity"), 0)

        # 4. Retired zero_weight_nl_cas_v1 exact algebraic primitives (all native, 0 regex!)
        self.assertEqual(self.core.solve_math("remainder when 2^100 is divided by 13"), 3)
        self.assertEqual(self.core.solve_math("sum of all integers from 1 to 100 divisible by 3 or 5"), 2418)
        self.assertEqual(self.core.solve_math("count of integers from 1 to 100 divisible by 3 or 5"), 47)
        self.assertEqual(self.core.solve_math("distinct permutations of the word MISSISSIPPI"), 34650)
        self.assertEqual(
            self.core.solve_math("probability of getting exactly 2 heads when flipping 4 fair coins"),
            Fraction(3, 8),
        )
        self.assertEqual(
            self.core.solve_math("probability that two fair dice sum to 7"),
            Fraction(1, 6),
        )
        self.assertEqual(self.core.solve_math("Solve |2x - 5| = x + 1"), [Fraction(4, 3), 6])
        self.assertEqual(self.core.solve_math("det([[1, 2], [3, 4]])"), -2)
        self.assertEqual(self.core.solve_math("inv([[1, 2], [3, 5]])"), [[-5, 2], [3, -1]])
        self.assertEqual(self.core.solve_math("trace([[1, 2, 3], [4, 5, 6], [7, 8, 9]])"), 15)

    def test_ag4_native_3val_drs_and_flywheel_xtree_integration(self) -> None:
        self.assertIs(
            self.core.reason_english_3val("All dogs are mammals. Rex is a dog.", "Is Rex a mammal?"),
            True,
        )
        self.assertIsNone(
            self.core.reason_english_3val("All dogs are mammals. Rex is a dog.", "Is Rex a cat?"),
        )
        src = (
            "def f(a, b):\n"
            "    x = a + b\n"
            "    y = a * b\n"
            "    return x + y\n"
        )
        tests = ["assert f(2, 3) == 11", "assert f(4, 5) == 29", "assert f(0, 7) == 7"]
        fly = self.core.run_continual_self_play_flywheel(
            [{"entity": "ag4_demo.py", "source": src, "test_cases": tests}],
            max_mutants_per_program=6,
        )
        self.assertTrue(fly["xtree_lossless"], fly)
        self.assertGreaterEqual(fly["xtree_compression_ratio"], 1.0, fly)
        self.assertEqual(fly["mutants_solved"], fly["mutants_injected"], fly)


if __name__ == "__main__":
    unittest.main()
