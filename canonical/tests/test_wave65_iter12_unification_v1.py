#!/usr/bin/env python3
"""Wave 65 (Iter-12 Plan V5) non-circular end-to-end unification & anti-hallucination tests."""
from __future__ import annotations

import unittest


class TestWave65Iter12UnificationV1(unittest.TestCase):
    def test_01_definite_integral_and_multi_segment_dimensional_math(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_int = solve({
            "task_id": "w65_int1",
            "domain": "math",
            "goal": "Compute the definite integral of 3*x^2 + 2*x from x = 0 to x = 4.",
        })
        self.assertTrue(r_int["pass"])
        self.assertEqual(float(r_int["answer"]), 80.0)

        r_tup = solve({
            "task_id": "w65_int2",
            "domain": "math",
            "goal": "integrate(2*x + 5, (x, 1, 3))",
        })
        self.assertTrue(r_tup["pass"])
        self.assertEqual(float(r_tup["answer"]), 18.0)

        r_spd = solve({
            "task_id": "w65_spd",
            "domain": "math",
            "goal": "If a train travels at 60 km/h for 2.5 hours and then 80 km/h for 1.5 hours, what is its average speed?",
        })
        self.assertTrue(r_spd["pass"])
        self.assertAlmostEqual(float(r_spd["answer"]), 67.5, places=6)

        # Anti-hallucination negative control: unparseable math query must NOT leak repo docs
        r_unk = solve({
            "task_id": "w65_unk",
            "domain": "math",
            "goal": "Calculate the blargen flux of quantum zorp.",
        })
        self.assertFalse(r_unk["pass"])

    def test_02_multifile_repair_only_patches_broken_caller(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r = solve({
            "task_id": "w65_mf",
            "domain": "repair",
            "goal": "fix signature mismatch between caller and callee",
            "files": {
                "a.py": "def calc(x, scale=1):\n    return x * scale\n",
                "b.py": "from a import calc\ndef run():\n    return calc(5, 2, 3)\n",
            },
        })
        self.assertTrue(r["pass"])
        res = r["result"]
        self.assertTrue(res["repaired"])
        self.assertEqual(len(res["repairs"]), 1)
        self.assertEqual(res["repairs"][0]["file"], "b.py")
        self.assertIn("calc(5, 2)", res["patched_files"]["b.py"])
        self.assertEqual(res["patched_files"]["a.py"], "def calc(x, scale=1):\n    return x * scale\n")

    def test_03_compositional_spec_synthesis_examples_and_property(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_ex = solve({
            "task_id": "w65_syn1",
            "domain": "repair",
            "goal": "Synthesize double_sum(a, b) such that double_sum(2, 3) == 10 and double_sum(5, 1) == 12",
        })
        self.assertTrue(r_ex["pass"])
        ns1: dict = {}
        exec(r_ex["result"]["code"], ns1)
        self.assertEqual(ns1["double_sum"](7, 4), 22)

        r_prop = solve({
            "task_id": "w65_syn2",
            "domain": "synthesize",
            "goal": "Write function is_mult5(x) that checks if x is divisible by 5",
        })
        self.assertTrue(r_prop["pass"])
        ns2: dict = {}
        exec(r_prop["result"]["code"], ns2)
        self.assertTrue(ns2["is_mult5"](25))
        self.assertFalse(ns2["is_mult5"](26))

    def test_04_dormant_28_of_28_and_evolib_applicability_l2_skill(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        audit = core.dormant_breakthrough_audit()
        self.assertEqual(audit["weights"], 0)
        self.assertGreaterEqual(audit["total"], 28)
        self.assertEqual(audit["ready"], audit["total"])
        for name in (
            "applicability_boundary",
            "systematic_exploration",
            "interface_discovery",
            "python_symbol_index",
            "fast_substrate",
            "r2_direct_adequacy",
        ):
            self.assertTrue(audit["organs"][name]["loaded"] and audit["organs"][name]["has_symbol"], name)

        cle = core.compile_and_transfer_l2_skill(
            [
                [("chmod", "a.sh"), ("export", "K"), ("run", "a.sh")],
                [("chmod", "b.sh"), ("export", "K"), ("run", "b.sh")],
            ],
            {"$p0": "deploy.sh"},
            state_observations=[
                {"sandbox": True, "has_sh": True, "net": False},
                {"sandbox": True, "has_sh": True, "retry": True},
            ],
        )
        self.assertTrue(cle["transferred"])
        self.assertEqual(cle["instantiated_plan"], [("chmod", "deploy.sh"), ("export", "K"), ("run", "deploy.sh")])
        self.assertGreater(cle["evolib_ig_score"], 0.0)
        self.assertEqual(cle["preconditions"], ("has_sh", "sandbox"))

    def test_05_cli_confined_gear_vs_unconfined_boundary(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_conf = solve({
            "task_id": "w65_cli_ok",
            "domain": "cli",
            "confinement": "sandbox",
            "goal": "Run ./deploy.sh after fixing permission denied and missing API_KEY",
        })
        self.assertTrue(r_conf["pass"])
        self.assertEqual(r_conf["status"], "PASS__UNIFIED_ZERO_WEIGHT_CORE_CLI_GEAR")
        self.assertIn("chmod +x ./deploy.sh", r_conf["result"]["repairs"])
        self.assertIn("export API_KEY=<provided>", r_conf["result"]["repairs"])

        r_unconf = solve({
            "task_id": "w65_cli_blk",
            "domain": "cli",
            "goal": "Run ./deploy.sh after fixing permission denied and missing API_KEY",
        })
        self.assertFalse(r_unconf["pass"])
        self.assertEqual(r_unconf["status"], "FAIL_CLOSED__COMPUTER_EXECUTION_REQUIRES_ADMITTED_CONFINEMENT")


if __name__ == "__main__":
    unittest.main()
