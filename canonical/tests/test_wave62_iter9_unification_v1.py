"""Wave 62 (Iter 9) Verification Tests — Plan Iteration C (Phases 9A–9D).

Verifies:
  1. Front-door delegation (`live_brain_route_admission_v1.solve` -> `UnifiedZeroWeightCoreV1`)
     while preserving fail-closed refusals on ungrounded/invalid requests.
  2. 9/9 dormant breakthrough modules wired in core (`dormant_breakthrough_audit`) +
     ReaComp/PRO-LONG parameterized macro compilation & cross-level instantiation.
  3. ARC-2 Lifted MIL + Dual Adjudication (`ArcGestaltEStitchSolver`) +
     ARC-3 temporal key-door latch inference & mismatch revision (`TransitionDiffWorldEmulator`).
  4. HLE/FrontierMath CAS (`differentiate`, `integrate`, `limit`, `CRT`) +
     Tactile `AX+OCR+Visual` spatial grounding compiler.
"""

from __future__ import annotations

import unittest
from fractions import Fraction


class TestWave62Iter9Unification(unittest.TestCase):
    def test_01_front_door_delegation_and_fail_closed_preservations(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve as front_door_solve

        # Positive controls: structured math, arc3, repair
        r_math = front_door_solve({"task_id": "w62_m", "kind": "math", "goal": "solve 2x + 3y = 12 and x - y = 1"})
        self.assertTrue(r_math.get("pass"), r_math)
        self.assertEqual(r_math.get("answer"), {"x": 3, "y": 2})

        r_arc = front_door_solve({
            "task_id": "w62_a",
            "kind": "arc3",
            "goal": "perceive rgb_frame",
            "rgb_frame": [[[255, 0, 0], [0, 255, 0]], [[0, 0, 255], [0, 0, 0]]],
        })
        self.assertTrue(r_arc.get("pass"), r_arc)
        self.assertGreaterEqual(len((r_arc.get("result") or {}).get("objects") or []), 3)

        r_rep = front_door_solve({
            "task_id": "w62_r",
            "kind": "repair",
            "goal": "guard division by zero",
            "source": "def f(x):\n    return 10 / x\n",
        })
        self.assertTrue(r_rep.get("pass"), r_rep)

        # Negative controls: missing task_id or ungrounded raw prose still fail closed
        r_bad = front_door_solve({"goal": "hello world"})
        self.assertFalse(r_bad.get("pass"))
        r_ungrounded = front_door_solve({"task_id": "w62_neg", "goal": "do something magic"})
        self.assertFalse(r_ungrounded.get("pass"))

    def test_02_dormant_breakthroughs_and_parameterized_macros(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        audit = core.dormant_breakthrough_audit()
        self.assertEqual(audit["weights"], 0)
        self.assertGreaterEqual(audit["total"], 9)
        self.assertEqual(audit["ready"], audit["total"], audit)

        # ReaComp / PRO-LONG constant parameterization across differing traces
        traces = [
            [("open", "/tmp/a.py"), ("edit", "/tmp/a.py", "x"), ("test", "tests/test_a.py")],
            [("open", "/tmp/b.py"), ("edit", "/tmp/b.py", "y"), ("test", "tests/test_b.py")],
        ]
        macro = core.compile_parameterized_macro(traces, name="patch_cycle")
        self.assertTrue(macro["compiled"])
        self.assertEqual(macro["arity"], 3)
        inst = core.execute_parameterized_macro(
            macro,
            {"$p0": "/repo/mod.py", "$p1": "z", "$p2": "tests/test_mod.py"},
        )
        self.assertEqual(
            inst,
            [("open", "/repo/mod.py"), ("edit", "/repo/mod.py", "z"), ("test", "tests/test_mod.py")],
        )

    def test_03_arc2_lifted_mil_and_arc3_temporal_key_door(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver, adjudicate_hypotheses
        from canonical.swe_kernel.minimal_arc3_agent_v1 import TransitionDiffWorldEmulator

        # ARC-2: Lifted relational predicate invention (`largest` -> recolor 7) across differing grid sizes
        g1_in = [[1, 1, 0, 0], [1, 1, 0, 2], [0, 0, 0, 0]]
        g1_out = [[7, 7, 0, 0], [7, 7, 0, 2], [0, 0, 0, 0]]
        g2_in = [[0, 3, 0, 4, 4], [0, 0, 0, 4, 4], [0, 0, 0, 4, 4]]
        g2_out = [[0, 3, 0, 7, 7], [0, 0, 0, 7, 7], [0, 0, 0, 7, 7]]
        test_in = [[5, 0, 0, 0, 0], [0, 0, 6, 6, 0], [0, 0, 6, 6, 0], [0, 0, 6, 6, 0]]
        test_want = [[5, 0, 0, 0, 0], [0, 0, 7, 7, 0], [0, 0, 7, 7, 0], [0, 0, 7, 7, 0]]

        solver = ArcGestaltEStitchSolver()
        res = solver.solve_task(
            [{"input": g1_in, "output": g1_out}, {"input": g2_in, "output": g2_out}],
            [{"input": test_in}],
        )
        self.assertTrue(res["solved_train"], res)
        self.assertEqual(res["predictions"][0], test_want)

        # Dual adjudication prefers lower MDL over literal-heavy candidate
        pick = adjudicate_hypotheses(
            [("literal_99", 10, lambda g: g), ("lifted_id", 1, lambda g: g)],
            [(tuple(tuple(r) for r in g1_in), tuple(tuple(r) for r in g1_in))],
        )
        self.assertIsNotNone(pick)
        self.assertEqual(pick[0], "lifted_id")

        # ARC-3: Temporal key (3) -> door (4) unlock & multi-step planning
        emu = TransitionDiffWorldEmulator()
        # Avatar=1, Key=3, Door=4, Goal=5
        s0 = [[1, 3, 4, 5]]
        s_blocked = [[1, 3, 4, 5]]
        # Learn R moves +1 right, and door=4 initially blocks when avatar bumps into it
        emu.observe([[0, 1, 4, 5]], "R", [[0, 1, 4, 5]])  # first learn R via a clean move
        emu.observe([[1, 0, 4, 5]], "R", [[0, 1, 4, 5]])
        emu.observe([[0, 1, 4, 5]], "R", [[0, 1, 4, 5]])
        self.assertIn(4, emu.blocked_colors)
        # Step onto key (3) -> consumed
        emu.observe([[1, 3, 4, 5]], "R", [[0, 1, 4, 5]])
        self.assertIn(3, emu.collected_items)
        # Step onto door (4) after key pickup -> door unlocks via mismatch revision!
        emu.observe([[0, 1, 4, 5]], "R", [[0, 0, 1, 5]])
        self.assertIn(4, emu.key_unlock_rules)
        self.assertNotIn(4, emu.blocked_colors)
        # Fresh emulator instance with learned rules plans key -> door -> goal in 3 steps
        plan = emu.plan_to_goal(s0, lambda g: g[0][3] == 1, ["R"])
        self.assertEqual(plan, ["R", "R", "R"])

    def test_04_hle_cas_and_tactile_ui_grounding(self) -> None:
        from canonical.runtime._zw_discrete_algs import solve_discrete_math_algorithms
        from canonical.runtime._zw_swe_terminal_ui import compile_tactile_ui_state, resolve_tactile_target

        self.assertEqual(solve_discrete_math_algorithms("differentiate 3x^4 - 5x^2 + 2x - 7"), "12x^3-10x+2")
        self.assertEqual(solve_discrete_math_algorithms("d/dx (3x^4 - 5x^2 + 2x - 7) at x=2"), 78)
        self.assertEqual(solve_discrete_math_algorithms("integrate 3x^2 + 2x from 0 to 2"), 12)
        self.assertEqual(solve_discrete_math_algorithms("limit of (x^2 - 1) / (x - 1) as x -> 1"), 2)
        self.assertEqual(solve_discrete_math_algorithms("x ≡ 2 (mod 3), x ≡ 3 (mod 5), x ≡ 2 (mod 7)"), 23)
        self.assertEqual(solve_discrete_math_algorithms("integrate 2x^2 from 0 to 1"), Fraction(2, 3))

        app_state = compile_tactile_ui_state(
            ax_nodes=[
                {"id": "btn_top", "role": "button", "name": "Submit", "bbox": [10, 10, 90, 40]},
                {"id": "lbl_pw", "role": "label", "name": "Password", "bbox": [10, 100, 120, 130]},
                {"id": "btn_low", "role": "button", "name": "Submit", "bbox": [10, 150, 90, 180]},
            ],
            ocr_tokens=[{"id": "ocr_save", "text": "Save Draft", "bbox": [200, 10, 280, 40]}],
            visual_regions=[{"id": "vis_icon", "label": "Gear Settings", "bbox": [300, 10, 340, 50]}],
        )
        t_below = resolve_tactile_target(app_state, "click Submit below Password")
        self.assertIsNotNone(t_below)
        self.assertEqual(t_below["uid"], "btn_low")
        t_ocr = resolve_tactile_target(app_state, "click Save Draft")
        self.assertIsNotNone(t_ocr)
        self.assertEqual(t_ocr["channel"], "ocr")
        t_vis = resolve_tactile_target(app_state, "click Gear Settings")
        self.assertIsNotNone(t_vis)
        self.assertEqual(t_vis["channel"], "visual")


if __name__ == "__main__":
    unittest.main()
