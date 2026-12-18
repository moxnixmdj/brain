"""Iteration-7 (Plan B) UCB-OSV Unified Closed-Loop Verification Tests (`0` neural weights)."""

from __future__ import annotations

import unittest

from canonical.runtime.osworld_v21_zero_model_policy_v1 import encode_rgb_to_png
from canonical.runtime.ucb_osv_unified_loop_v1 import OnlineWorldEmulator, get_ucb_osv_loop


class TestUCBOSVIteration7(unittest.TestCase):
    def test_organ_inventory_60_of_60(self) -> None:
        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 60)
        self.assertEqual(inv["weights"], 0)

    def test_multifile_repo_operand_mining_swe_repair(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": 'def compute_total(items):\n    return sum(x["price"] for x in items)\n',
                "repo_files": {
                    "pricing.py": 'def compute_total(items):\n    return sum(x["price"] for x in items)\n',
                    "discount.py": "def apply_discount(total, pct):\n    return total * (1 - pct)\n",
                },
                "tests": (
                    "from pricing import compute_total\n"
                    "from discount import apply_discount\n"
                    'assert apply_discount(compute_total([{"price": 100, "tax": 0.1}]), 0.2) == 88.0\n'
                ),
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertIn("repo_operand_mine", str(res.get("repair_mode")))
        self.assertEqual(res["weights"], 0)

    def test_bare_c_conditional_clamp_synthesis(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "int clamp_pos(int x) { return x; }",
                "tests": "assert(clamp_pos(-5) == 0); assert(clamp_pos(4) == 4);",
                "language": "c",
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertEqual(res.get("language"), "c")
        self.assertEqual(res["weights"], 0)

    def test_prose_to_kb_formula_cas_and_open_science_hle(self) -> None:
        loop = get_ucb_osv_loop()
        m_res = loop.run_unified_task(
            "math",
            {"prompt": "If a heat engine operates between 600 K and 300 K, what is its Carnot efficiency?"},
        )
        self.assertTrue(m_res["solved"])
        self.assertEqual(m_res["value"], 0.5)
        self.assertEqual(m_res["weights"], 0)

        h_res = loop.run_unified_task(
            "hle",
            {"query": "What is the pKa of acetic acid at 25 degrees Celsius?"},
        )
        self.assertIsNotNone(h_res.get("math_solution"))
        self.assertEqual(h_res["math_solution"]["value"], 4.76)

    def test_composable_multistage_posix_pipeline_cli(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "cli",
            {
                "intent_text": "find all .py files in canonical/tests/fixtures/retained_repair_projects_v1 and count them",
                "argv": [],
            },
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["returncode"], 0)
        self.assertEqual(res["argv"][0], "sh")
        self.assertEqual(res["stdout"].strip(), "4")

    def test_pil_free_raw_png_visual_region_grounding(self) -> None:
        img = [[(240, 240, 240) for _ in range(120)] for _ in range(80)]
        for y in range(25, 45):
            for x in range(30, 90):
                img[y][x] = (30, 100, 220)
        png_bytes = encode_rgb_to_png(img)
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "gui",
            {"goal": "Click the blue button", "a11y_tree": None, "screenshot_png": png_bytes},
        )
        self.assertEqual(res["channel"], "VISUAL_REGION_GROUNDING")
        self.assertEqual(res["actions"][0]["type"], "CLICK")
        self.assertEqual(res["actions"][0]["x"], 60)
        self.assertEqual(res["actions"][0]["y"], 34)
        self.assertEqual(res["weights"], 0)

    def test_arc3_key_door_state_gated_emulator(self) -> None:
        emu = OnlineWorldEmulator()
        emu.observe([[0, 2, 5]], "right", [[0, 2, 5]])
        emu.observe([[0, 2, 4, 5]], "right", [[0, 0, 2, 5]])
        emu.observe([[0, 0, 2, 5]], "right", [[0, 0, 0, 2]])
        self.assertEqual(emu.gated_unlocks, {5: {4}})
        self.assertEqual(emu.collectible_colors, {4})

        fresh = OnlineWorldEmulator()
        fresh.avatar_color = emu.avatar_color
        fresh.action_deltas = dict(emu.action_deltas)
        fresh.solid_colors = set(emu.solid_colors)
        fresh.collectible_colors = set(emu.collectible_colors)
        fresh.gated_unlocks = {k: set(v) for k, v in emu.gated_unlocks.items()}
        self.assertFalse(fresh.plan_rollout([[0, 2, 5]], target_color=5)["planned"])
        plan = fresh.plan_rollout([[0, 2, 4, 5]], target_color=5)
        self.assertTrue(plan["planned"])
        self.assertEqual(plan["actions"], ["right", "right"])


if __name__ == "__main__":
    unittest.main()
