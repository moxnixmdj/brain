from __future__ import annotations

import unittest

from canonical.runtime.live_brain_route_admission_v1 import solve
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class Wave72Iter19UnificationTests(unittest.TestCase):
    def test_01_behavioral_unused_param_ttl_and_auto_task_id(self) -> None:
        r_auto = solve({"domain": "math", "goal": "2 + 2"})
        self.assertTrue(r_auto.get("pass"))
        self.assertEqual(r_auto.get("answer"), 4)
        self.assertTrue(str(r_auto.get("task_id", "")).startswith("auto_"))

        r_ttl = solve({
            "domain": "repair",
            "goal": "Support timeout expiration in Store",
            "files": {
                "store.py": (
                    "class Store:\n"
                    "    def __init__(self):\n"
                    "        self._items = {}\n"
                    "    def put(self, key, val, timeout=None):\n"
                    "        self._items[key] = val\n"
                    "    def get(self, key):\n"
                    "        return self._items.get(key)\n"
                ),
                "test_store.py": (
                    "import time\nfrom store import Store\n"
                    "s = Store()\ns.put('k1', 42, timeout=0.01)\n"
                    "time.sleep(0.03)\nassert s.get('k1') is None\n"
                    "s.put('k2', 99, timeout=5.0)\nassert s.get('k2') == 99\n"
                ),
            },
        })
        self.assertTrue(r_ttl.get("pass"))
        self.assertEqual(r_ttl.get("weights"), 0)

    def test_02_groupby_and_recursive_2dict_merge_and_bayes_and_aufbau(self) -> None:
        r_rle = solve({
            "domain": "synthesize",
            "goal": "Synthesize rle_encode(s)",
            "examples": [(("aaabbc",), "a3b2c1"), (("x",), "x1")],
        })
        self.assertTrue(r_rle.get("pass"))
        self.assertIn("groupby", str((r_rle.get("result") or {}).get("code", "")))

        r_merge = solve({
            "domain": "synthesize",
            "goal": "Synthesize deep_merge(d1, d2)",
            "examples": [(({"a": {"x": 1, "y": 2}}, {"a": {"y": 9, "z": 3}}), {"a": {"x": 1, "y": 9, "z": 3}})],
        })
        self.assertTrue(r_merge.get("pass"))

        r_bayes = solve({
            "domain": "math",
            "goal": "A sensor has 90% sensitivity and 80% specificity with 10% prevalence. What is the posterior probability?",
        })
        self.assertTrue(r_bayes.get("pass"))
        self.assertAlmostEqual(float(r_bayes.get("answer")), 1.0 / 3.0, places=5)

        r_cu = solve({
            "domain": "knowledge",
            "goal": "What is the exact ground-state electron configuration of copper?",
            "open_world": True,
        })
        self.assertTrue(r_cu.get("pass"))
        self.assertEqual(r_cu.get("answer"), "[Ar] 3d10 4s1")

    def test_03_cli_pipeline_and_hidden_breakthroughs_wired(self) -> None:
        r_cli = solve({
            "domain": "cli",
            "confinement": "sandbox",
            "goal": "Count unique lines from events.csv sorted descending by frequency",
        })
        self.assertTrue(r_cli.get("pass"))
        cmds = (r_cli.get("result") or {}).get("commands") or []
        self.assertEqual(cmds, ["sort events.csv | uniq -c | sort -rn"])

        core = UnifiedZeroWeightCoreV1()
        rec = core.record_verified_skill("cli", "freq count", {"commands": cmds})
        self.assertTrue(rec.get("recorded"))
        au = core.anti_unify_commands("sort events.csv | uniq -c", "sort access.log | uniq -c")
        self.assertIsInstance(au, dict)
        lgg = core.higher_order_ast_lgg(
            "def f(xs):\n    acc = 0\n    for x in xs:\n        acc = acc + x * x\n    return acc\n",
            "def g(ys):\n    acc = 1\n    for y in ys:\n        acc = acc * (y + 1)\n    return acc\n",
        )
        self.assertIsInstance(lgg, dict)


if __name__ == "__main__":
    unittest.main()
