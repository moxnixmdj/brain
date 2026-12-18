#!/usr/bin/env python3
"""Wave 67 (Iter-14 Plan V7) non-circular end-to-end unification, C/Py multi-file repair & speed tests."""
from __future__ import annotations

import unittest


class TestWave67Iter14UnificationV1(unittest.TestCase):
    def test_01_bare_c_gcc_repair_and_4file_multi_occurrence_operator_repair(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_c = solve({
            "task_id": "w67_c",
            "domain": "repair",
            "goal": "fix off-by-one bounds check in C",
            "files": {
                "bounds.c": "int in_range(int x){ return x > 0 && x < 10; }\n",
                "test_b.c": "#include <assert.h>\nint in_range(int);\nint main(){ assert(in_range(10)); return 0; }\n",
            },
        })
        self.assertTrue(r_c["pass"])
        self.assertTrue(r_c["result"]["repaired"])
        self.assertIn("<=", r_c["result"]["patched_files"]["bounds.c"])

        r_4f = solve({
            "task_id": "w67_4f",
            "domain": "repair",
            "goal": "fix net billing discount subtraction across modules",
            "files": {
                "tax.py": "def tax(x): return x * 0.2\n",
                "disc.py": "def disc(x): return x * 0.1\n",
                "bill.py": "from tax import tax\nfrom disc import disc\ndef net(x): return x + tax(x) + disc(x)\n",
                "test_bill.py": "from bill import net\nassert abs(net(100) - 110.0) < 1e-6\n",
            },
        })
        self.assertTrue(r_4f["pass"])
        self.assertTrue(r_4f["result"]["repaired"])
        self.assertIn("- disc(x)", r_4f["result"]["patched_files"]["bill.py"])

    def test_02_dormant_44_of_44_zero_weight_and_giant_cegis_engines_ready(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        audit = core.dormant_breakthrough_audit()
        self.assertGreaterEqual(audit["total"], 44)
        self.assertEqual(audit["ready"], audit["total"])
        self.assertEqual(audit["weights"], 0)
        for key in (
            "angelic_cegis_repair",
            "causal_cegis_inventor",
            "petri_cow_splicing",
            "asymmetric_frontier_leapfrog",
            "unified_five_pillar_kernel",
            "cegis_semantic_synthesizer",
            "unified_epistemic_portfolio",
        ):
            self.assertTrue(audit["organs"][key]["loaded"])

    def test_03_codata_physics_universality_classes_and_fail_closed_knowledge(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_nu = solve({
            "task_id": "w67_ising",
            "domain": "knowledge",
            "goal": "What is the critical exponent nu of the 3D Ising universality class?",
            "open_world": True,
        })
        self.assertTrue(r_nu["pass"])
        self.assertEqual(str(r_nu["answer"]), "0.629971")

        r_ryd = solve({
            "task_id": "w67_ryd",
            "domain": "knowledge",
            "goal": "What is the value of rydberg_constant?",
            "open_world": True,
        })
        self.assertTrue(r_ryd["pass"])
        self.assertIn("10973731", str(r_ryd["answer"]))

        r_unk = solve({
            "task_id": "w67_unk",
            "domain": "knowledge",
            "goal": "What is the hyper-warp coefficient of unobtanium-99?",
            "open_world": True,
        })
        self.assertFalse(r_unk["pass"])

    def test_04_arc3_prolong_episodic_log_and_shadow_dom_petri_transducer(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.live_brain_route_admission_v1 import solve

        core = UnifiedZeroWeightCoreV1()
        a1 = core.solve_universal({
            "kind": "arc3",
            "rgb_frame": [[(255, 0, 0), (0, 255, 0)], [(0, 0, 255), (0, 0, 0)]],
        })
        self.assertEqual(a1["status"], "perceived")
        self.assertEqual(len(a1["objects"]), 3)
        self.assertGreaterEqual(a1["prolong_steps"], 1)

        r_sh = solve({
            "task_id": "w67_sh",
            "domain": "osworld",
            "goal": "reach done via petri dominator checkpoints",
            "petri_edges": [("start", "auth"), ("auth", "done")],
            "start_node": "start",
            "goal_node": "done",
        })
        self.assertTrue(r_sh["pass"])
        self.assertTrue(r_sh["result"]["petri_dominator_checkpoints"]["reachable"])
        self.assertEqual(r_sh["result"]["petri_dominator_checkpoints"]["ordered_checkpoints"], ["start", "auth", "done"])

    def test_05_estitch_continual_compression_k_above_3_5(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        traces = [
            [
                ["locate_module", f"mod_{i}.py"],
                ["parse_ast", "python3"],
                ["slice_def_use", "forward"],
                ["synthesize_guard", "non_null"],
                ["run_cow_sandbox", "isolated"],
                ["verify_neighbor_tests", "strict"],
                ["emit_patch", f"mod_{i}.py"],
            ]
            for i in range(16)
        ]
        res = UnifiedZeroWeightCoreV1.compile_estitch_macro_flywheel(traces)
        self.assertGreaterEqual(res["compression_ratio"], 3.5)
        self.assertEqual(res["macros_induced"], 1)
        self.assertEqual(res["weights"], 0)


if __name__ == "__main__":
    unittest.main()
