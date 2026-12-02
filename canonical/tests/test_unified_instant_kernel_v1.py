from __future__ import annotations

import unittest

from canonical.runtime import brain_unified_model_v1 as unified_model
from canonical.runtime.unified_instant_kernel_v1 import (
    BidirectionalObsEGraphSynthesizer,
    CoWZygoteDifferentialVerifier,
    PetriCutSupervisor,
    TomographyAndJITCompiler,
)


class UnifiedInstantKernelTests(unittest.TestCase):
    def test_first_order_relation_compiler_joins_two_independent_bindings(self) -> None:
        compiler = TomographyAndJITCompiler()
        simulator = compiler.compile_relations(
            [
                ("mira", "parent", "noa"),
                ("noa", "parent", "ori"),
                ("ren", "parent", "sam"),
                ("sam", "parent", "tai"),
            ],
            [{
                "id": "grandparent",
                "head": ("?person", "grandparent", "?child"),
                "body": [("?person", "parent", "?middle"), ("?middle", "parent", "?child")],
            }],
        )
        self.assertEqual(simulator.ask("mira", "grandparent")["values"], ["ori"])
        self.assertEqual(simulator.ask("ren", "grandparent")["values"], ["tai"])
        simulator.remove("noa", "parent", "ori")
        self.assertNotIn("ori", simulator.ask("mira", "grandparent")["values"])

    def test_tomography_reports_cross_file_def_use_not_filename_heuristics(self) -> None:
        observed = TomographyAndJITCompiler().workspace_tomography({
            "alpha.py": "def encode(value):\n    return value * 3\n",
            "beta.py": "from alpha import encode\ndef transport(value):\n    return encode(value)\n",
            "gamma.py": "def pack(value):\n    return value\n",
        })
        self.assertIn(["beta.py", "alpha.py", "encode"], observed["dependency_edges"])
        self.assertNotIn(["beta.py", "gamma.py", "encode"], observed["dependency_edges"])

    def test_observational_classes_and_bijection_refuse_ambiguous_witnesses(self) -> None:
        synthesizer = BidirectionalObsEGraphSynthesizer()
        classes = synthesizer.observational_eclasses(
            ["x * 2", "x + x", "x + 2"], [{"x": -3}, {"x": 0}, {"x": 5}]
        )
        self.assertIn(sorted(["x * 2", "x + x"]), classes["classes"])
        refused = synthesizer.invert_witnesses([("open", "O"), ("other", "O")])
        self.assertFalse(refused["verified"])
        self.assertEqual(refused["status"], "REFUSED_NON_BIJECTIVE_WITNESSES")

    def test_raw_frame_mealy_learning_uses_frame_tokens_and_reports_rhae(self) -> None:
        from canonical.runtime.unified_instant_kernel_v1 import ActiveMealyWorldLearner

        transitions = {
            0: {"open": (1, [[1, 0]]), "close": (0, [[0, 9]])},
            1: {"open": (1, [[1, 1]]), "close": (0, [[0, 2]])},
        }

        def frames(actions):
            state = 0
            out = []
            for action in actions:
                state, frame = transitions[state][action]
                out.append(frame)
            return out

        learner = ActiveMealyWorldLearner()
        result = learner.learn_raw_frames(
            ["open", "close"], frames,
            held_out_traces=[["open", "close"], ["open", "open", "close"]],
            target_frame=[[0, 2]],
        )["result"]
        self.assertTrue(result["pass"], result)
        self.assertEqual(result["shortest_plan_to_target"], ["open", "close"])
        self.assertEqual(learner.rhae(2, len(result["shortest_plan_to_target"])), 1.0)

    def test_cow_verifier_and_long_petri_rollback_execute(self) -> None:
        verifier = CoWZygoteDifferentialVerifier()
        report = verifier.verify(
            "def identity(value):\n    return value\n",
            "def identity(value):\n    return value\n",
            "identity",
            max_cases=16,
        )["boundary_report"]
        self.assertTrue(report["passed"], report)
        self.assertGreater(report["fn_cases_executed"], 0)
        self.assertTrue(report["isolated_cow"])

        transitions = [
            {"id": f"step_{index}", "pre": [f"token_{index}"], "add": [f"token_{index + 1}"]}
            for index in range(303)
        ]
        horizon = PetriCutSupervisor().run(
            ["token_0"], ["token_303"], transitions, max_episode_len=30, fault_once_at=151
        )
        self.assertTrue(horizon["completed"], horizon)
        self.assertEqual(horizon["total_steps"], 303)
        self.assertEqual(horizon["rollbacks_performed"], 1)
        self.assertGreaterEqual(horizon["episode_count"], 6)

    def test_unified_model_invokes_the_kernel_through_its_frontier_bridge(self) -> None:
        model = unified_model.open_model()
        organs = model.frontier_organs()
        ids = {row["organ_id"] for row in organs["swe_kernel_organs"]}
        self.assertIn("unified_instant_kernel", ids)
        result = model.invoke_frontier_organ(
            "unified_instant_kernel",
            {"action": "witness_inversion", "pairs": [["left", "L"], ["right", "R"]]},
        )
        self.assertEqual(result["status"], "OK")
        self.assertTrue(result["result"]["verified"])


if __name__ == "__main__":
    unittest.main()
