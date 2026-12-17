from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from canonical.runtime.live_brain_route_admission_v1 import solve
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime._zw_world_kb import get_default_world_kb


class Wave73Iter20PlanV13Tests(unittest.TestCase):
    def test_01_swe_stateful_eviction_and_multifile_rename_param_propagation(self) -> None:
        r_lru = solve({
            "kind": "repair",
            "goal": "Fix LRUCache recency and capacity eviction",
            "files": {
                "lru.py": (
                    "class LRUCache:\n"
                    "    def __init__(self, cap):\n"
                    "        self.cap = cap\n"
                    "        self.data = {}\n"
                    "    def get(self, k):\n"
                    "        return self.data.get(k, -1)\n"
                    "    def put(self, k, v):\n"
                    "        self.data[k] = v\n"
                ),
                "test_lru.py": (
                    "from lru import LRUCache\n"
                    "def test_lru():\n"
                    "    c = LRUCache(2)\n"
                    "    c.put(1, 10)\n"
                    "    c.put(2, 20)\n"
                    "    assert c.get(1) == 10\n"
                    "    c.put(3, 30)\n"
                    "    assert c.get(2) == -1\n"
                    "    assert c.get(1) == 10\n"
                    "    assert c.get(3) == 30\n"
                ),
            },
        })
        self.assertTrue(r_lru.get("pass"))
        self.assertEqual(r_lru.get("weights"), 0)

        r_ref = solve({
            "kind": "repair",
            "goal": "Rename compute_tax to calc_tax(amount, rate) across all files and update callers.",
            "files": {
                "tax.py": "def compute_tax(amount):\n    return amount * 0.1\n",
                "cart.py": "from tax import compute_tax\ndef cart_total(items):\n    sub = sum(items)\n    return sub + compute_tax(sub)\n",
                "invoice.py": "from cart import cart_total\ndef format_total(items):\n    return round(cart_total(items), 2)\n",
                "test_inv.py": (
                    "from tax import compute_tax\nfrom invoice import format_total\n"
                    "def test_all():\n"
                    "    assert abs(calc_tax(100, 0.2) - 20.0) < 1e-6\n"
                    "    assert abs(format_total([50, 50], 0.2) - 120.0) < 1e-6\n"
                ),
            },
        })
        self.assertTrue(r_ref.get("pass"))
        self.assertEqual(r_ref.get("weights"), 0)

    def test_02_synth_groupby_dict_combinatorics_fol_and_hdt_science(self) -> None:
        r_grp = solve({
            "kind": "synthesize",
            "goal": "Synthesize group_len(words) returning dict mapping length to list of words",
            "examples": [
                ({"words": ["hi", "cat", "to", "dog"]}, {2: ["hi", "to"], 3: ["cat", "dog"]}),
                ({"words": ["a", "bb"]}, {1: ["a"], 2: ["bb"]}),
            ],
        })
        self.assertTrue(r_grp.get("pass"))
        self.assertIn("setdefault", str((r_grp.get("result") or {}).get("code", "")))

        r_comb = solve({
            "kind": "math",
            "goal": "From 4 engineers and 5 designers, how many 3-person committees contain at least 2 engineers?",
        })
        self.assertTrue(r_comb.get("pass"))
        self.assertEqual(r_comb.get("answer"), 34)

        r_bio = solve({
            "kind": "knowledge",
            "goal": "What enzyme catalyzes the rate-limiting step of cholesterol biosynthesis?",
        })
        self.assertTrue(r_bio.get("pass"))
        self.assertEqual(r_bio.get("answer"), "HMG-CoA reductase")

        r_fol = solve({
            "kind": "knowledge",
            "goal": "Every Rust developer in Zurich builds fast systems. Maya is an engineer in Zurich who writes Rust. Does Maya use Rust?",
        })
        self.assertTrue(r_fol.get("pass"))
        self.assertIs(r_fol.get("answer"), True)

        # Verify HDTTripleShard directly
        hdt = get_default_world_kb().get_hdt_shard()
        self.assertGreater(hdt.num_triples, 100)
        self.assertIsNotNone(get_default_world_kb().query_hdt("rate-limiting enzyme of glycolysis"))

    def test_03_arc3_sokoban_pixel_ui_cli_dedup_and_closed_continual_loop(self) -> None:
        r_a3 = solve({
            "kind": "arc3",
            "goal": "Move agent (2) to push box (3) onto target (4) without hitting walls (1).",
            "grid": [
                [1, 1, 1, 1, 1, 1],
                [1, 2, 0, 0, 0, 1],
                [1, 0, 3, 0, 0, 1],
                [1, 0, 4, 0, 0, 1],
                [1, 1, 1, 1, 1, 1],
            ],
        })
        self.assertTrue(r_a3.get("pass"))
        self.assertEqual((r_a3.get("result") or {}).get("actions"), ["RIGHT", "DOWN"])

        pg = [[(235, 235, 235)] * 60 for _ in range(40)]
        for r in range(8, 16):
            for c in range(42, 54):
                pg[r][c] = (200, 205, 210)
        r_ui = solve({"kind": "osworld", "goal": "Click the Save icon on the toolbar.", "pixel_grid": pg})
        self.assertTrue(r_ui.get("pass"))
        self.assertEqual((r_ui.get("result") or {}).get("action"), "click")

        r_cli = solve({
            "kind": "cli",
            "goal": "Fix all command failures.",
            "stderr": (
                "bash: ./deploy.sh: Permission denied\n"
                "ModuleNotFoundError: No module named 'requests'\n"
                "Error: missing API_KEY environment variable\n"
            ),
            "confinement": "sandbox",
        })
        self.assertTrue(r_cli.get("pass"))
        self.assertEqual(
            (r_cli.get("result") or {}).get("repairs"),
            ["chmod +x ./deploy.sh", "python3 -m pip install requests", "export API_KEY=<value>"],
        )

        # Closed-loop Read-Write-Sleep memory + instant environment adaptation + disk refactor wiring
        core = UnifiedZeroWeightCoreV1()
        rec = core.record_verified_skill(
            "synthesize",
            "Synthesize double_val(x)",
            {"code": "def double_val(x):\n    return x * 2\n"},
        )
        self.assertTrue(rec.get("recorded"))
        self.assertIn("novelty", rec)
        tier0_hit = core.synthesize_general_spec(
            "Synthesize double_val(x)",
            examples=[((3,), 6), ((5,), 10)],
        )
        self.assertIsNotNone(tier0_hit)
        self.assertTrue(tier0_hit.get("from_memory"))
        slp = core.sleep_cycle()
        self.assertTrue(slp.get("pass"))
        self.assertGreater(slp.get("slotted_egraph_nodes", 0), 0)

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            (td_p / "mod.py").write_text("def old_fn(x):\n    return x + 1\n", encoding="utf-8")
            ref_d = core.refactor_python_disk(td_p, "replace old_fn with new_fn")
            self.assertTrue(ref_d.get("verified"))
            adap = core.adapt_environment("filesystem", td_p)
            self.assertTrue(adap.get("adapted"))


if __name__ == "__main__":
    unittest.main()
