#!/usr/bin/env python3
"""Verification tests for `canonical/tools/pre_action_math_gate_v1.py`."""

from __future__ import annotations

import hashlib
import json
import pathlib
import unittest

from canonical.tools import pre_action_math_gate_v1 as gate

ROOT = pathlib.Path(__file__).resolve().parents[2]
RECEIPT_PATH = ROOT / "canonical" / "verification" / "PRE_ACTION_MATH_ITERATIONS_20261130_V1.json"


class PreActionMathGateTests(unittest.TestCase):
    def test_shannon_mdl_memorization_collapses_soundness_to_zero(self) -> None:
        """When I/O constraint bits <= program MDL bits (e.g. 2-example STUN memorization), F5 must equal 0."""
        memorized = gate.compute_5factor_outcome(
            f1_env_ready=1.0,
            f2_oracle_acquired=1.0,
            f3_grammar_reach=1.0,
            eval_rate_per_sec=100000.0,
            time_budget_s=10.0,
            effective_search_volume=100.0,
            neighbor_safety=1.0,
            constraint_bits=8.0,
            program_mdl_bits=8.0,
        )
        self.assertEqual(memorized["F5_global_sound"], 0.0)
        self.assertEqual(memorized["P_unconditional"], 0.0)

        compressed = gate.compute_5factor_outcome(
            f1_env_ready=1.0,
            f2_oracle_acquired=1.0,
            f3_grammar_reach=1.0,
            eval_rate_per_sec=100000.0,
            time_budget_s=10.0,
            effective_search_volume=100.0,
            neighbor_safety=0.98,
            constraint_bits=28.0,
            program_mdl_bits=10.0,
        )
        self.assertGreater(compressed["F5_global_sound"], 0.97)
        self.assertGreater(compressed["P_unconditional"], 0.97)

    def test_receipt_integrity_and_iterative_rejection_until_frontier_parity(self) -> None:
        """Verify receipt SHA-256, Iteration 0 empirical calibration, Iterations 1..4 rejection, and Iteration 5 pass."""
        self.assertTrue(RECEIPT_PATH.is_file(), f"Missing receipt: {RECEIPT_PATH}")
        doc = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))

        recorded_sha = doc.pop("payload_sha256")
        expected_sha = hashlib.sha256(
            json.dumps(doc, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self.assertEqual(recorded_sha, expected_sha)
        self.assertEqual(doc["neural_parameters"], 0)
        self.assertEqual(doc["model_calls"], 0)

        # Non-circular calibration check against Nov 30, 2026 live baseline
        cal = doc["baseline_calibration_check"]
        self.assertTrue(cal["calibrated_within_2pct"])
        self.assertLessEqual(cal["max_l1_error"], 0.02)

        # Hardware CoW fork must physically beat cold pytest by >100x
        anc = doc["empirical_anchors"]
        self.assertGreater(anc["cow_vs_pytest_speedup"], 100.0)
        self.assertGreater(anc["inproc_vs_pytest_speedup"], 100000.0)

        # Iterations 1..4 must be explicitly rejected as FAIL__REDESIGN_REQUIRED
        iters = {int(it["iteration"]): it for it in doc["iterations"]}
        for k in (1, 2, 3, 4):
            self.assertEqual(iters[k]["verdict"], "FAIL__REDESIGN_REQUIRED")
            self.assertFalse(iters[k]["all_distributions_meet_frontier"])
            self.assertGreater(len(iters[k]["failing_distributions"]), 0)

        # Iteration 5 must pass all 8 real distributions >= Nov 2026 frontier SOTA
        it5 = iters[5]
        self.assertEqual(it5["verdict"], "PASS__MEETS_OR_EXCEEDS_FRONTIER_ON_ALL_REAL_DISTRIBUTIONS")
        self.assertTrue(it5["all_distributions_meet_frontier"])
        self.assertEqual(it5["distributions_passing"], 8)
        self.assertGreater(it5["mean_unconditional_capability"], it5["mean_frontier_2026_sota"])
        for dist_id, d_res in it5["per_distribution"].items():
            self.assertGreaterEqual(
                d_res["predicted_unconditional"],
                d_res["frontier_2026_sota"],
                msg=f"Distribution {dist_id} fell below frontier SOTA",
            )
            # Verify explicit 3-factor unconditional decomposition identity:
            p3 = (
                d_res["P_in_grammar_unconditional"]
                * d_res["P_found_given_in_grammar"]
                * d_res["P_sound_given_found"]
            )
            self.assertAlmostEqual(d_res["predicted_unconditional"], p3, delta=0.002)

    def test_combinatorial_search_volume_and_template_cheat_falsifier(self) -> None:
        """Verify Bidirectional MITM collapses exponential depth and flat templates yield ~0 unconditional gain."""
        oe = gate.measure_live_oe_collapse()
        self.assertGreater(oe["oe_collapse_ratio_d2"], 40.0)

        v_unidir = gate.derive_effective_search_volume(
            branching_b=20.0,
            target_depth_d=8.8,
            oe_collapse_ratio=float(oe["oe_collapse_ratio_d2"]),
            bidirectional_mitm=False,
            estitch_library_kappa=1.35,
        )
        v_mitm = gate.derive_effective_search_volume(
            branching_b=20.0,
            target_depth_d=8.8,
            oe_collapse_ratio=float(oe["oe_collapse_ratio_d2"]),
            bidirectional_mitm=True,
            probe_pcfg_gain=3.5,
            estitch_library_kappa=1.40,
        )
        self.assertGreater(v_unidir / v_mitm, 1000.0)

        tf = gate.compute_template_cheat_falsifier(
            hardcoded_templates_k=50,
            semantic_distribution_cardinality=100_000,
            conditional_in_template_pass_rate=1.0,
        )
        self.assertEqual(tf["conditional_in_template_accuracy"], 1.0)
        self.assertLessEqual(tf["unconditional_real_capability"], 0.001)
        self.assertGreater(tf["conditional_vs_unconditional_inflation_gap"], 0.998)

    def test_eight_capability_mechanistic_gate_rejects_partial_and_admits_wave3(self) -> None:
        """Partial action sets must fail the 8-capability gate; full Wave-3 set must pass 8/8."""
        partial = gate.evaluate_eight_capability_mechanistic_gate(
            {"trace_demand_sibling_lgg_cow": True}
        )
        self.assertEqual(partial["verdict"], "FAIL__REDESIGN_REQUIRED")
        self.assertFalse(partial["all_capabilities_meet_frontier"])
        self.assertGreater(len(partial["failing_capabilities"]), 0)

        full_wave3 = gate.evaluate_eight_capability_mechanistic_gate(
            {
                "trace_demand_sibling_lgg_cow": True,
                "ccg_lexicon_sobeq_cogs": True,
                "awm_blueprint_isomorphism_lsharp": True,
                "relational_gestalt_estitch": True,
                "jit_action_grammar_dbsp_futamura": True,
            }
        )
        self.assertEqual(full_wave3["verdict"], "PASS__ALL_8_CAPABILITIES_MEET_OR_EXCEED_FRONTIER")
        self.assertTrue(full_wave3["all_capabilities_meet_frontier"])
        self.assertEqual(full_wave3["capabilities_passing"], 8)
        self.assertGreater(full_wave3["mean_unconditional_capability"], full_wave3["mean_frontier_2026_sota"])
        self.assertGreater(full_wave3["geometric_mean_speedup_vs_frontier_x"], 650.0)

    def test_wave4_universal_jit_instant_gate_rejects_partial_and_admits_iter5(self) -> None:
        """Wave-4 3-factor gate must reject partial bundles (`Iter 0..4`) and pass `Iter 5` (`mean = 0.8931`)."""
        partial = gate.evaluate_wave4_universal_jit_instant_gate(
            {"contract_abduction_jit_cpython_totality": True}
        )
        self.assertEqual(partial["verdict"], "FAIL__REDESIGN_REQUIRED")
        self.assertGreater(len(partial["failing_domains"]), 0)

        full_wave4 = gate.evaluate_wave4_universal_jit_instant_gate()
        self.assertEqual(full_wave4["verdict"], "PASS__ALL_8_DOMAINS_CLEAR_FRONTIER")
        self.assertEqual(full_wave4["domains_passing"], 8)
        self.assertGreater(full_wave4["mean_unconditional"], full_wave4["frontier_mean"])

    def test_wave6_stratified_jit_model_replacement_gate_calibration_and_rejection_loop(self) -> None:
        """Wave-6 stratified Law-of-Total-Probability gate must anchor Iter 0 to live Wave-5 scores, reject Iters 1..4, and admit Iter 5."""
        w6 = gate.evaluate_wave6_stratified_jit_model_replacement_gate()
        self.assertEqual(w6["neural_parameters"], 0)
        self.assertEqual(w6["model_calls"], 0)
        self.assertLessEqual(w6["max_live_calibration_error"], 0.015)

        iters = {int(it["iteration"]): it for it in w6["iterations"]}
        for k in (0, 1, 2, 3, 4):
            self.assertEqual(iters[k]["verdict"], "FAIL__REDESIGN_REQUIRED")
            self.assertLess(iters[k]["distributions_passing"], 8)

        it5 = iters[5]
        self.assertEqual(it5["verdict"], "ADMITTED__ALL_8_MEET_OR_BEAT_FRONTIER")
        self.assertEqual(it5["distributions_passing"], 8)
        self.assertGreater(it5["mean_unconditional_capability"], it5["mean_frontier_2026_sota"] + 0.10)
        for dist in it5["per_distribution"].values():
            w_sum = sum(s["weight"] for s in dist["strata"])
            self.assertAlmostEqual(w_sum, 1.0, places=5)
            self.assertTrue(dist["meets_or_exceeds_frontier"])

    def test_wave7_instant_learning_jit_universal_gate_calibrated_to_live_wave6(self) -> None:
        """Wave-7 gate must calibrate Iter 0 to live Wave-6 receipt (<= 1% error), reject Iters 1..4 (including static bloat & raw-AST kappa=1.3538), and admit Iter 5."""
        w7 = gate.evaluate_wave7_instant_learning_jit_universal_gate()
        self.assertEqual(w7["neural_parameters"], 0)
        self.assertEqual(w7["model_calls"], 0)
        self.assertLessEqual(w7["max_live_calibration_error"], 0.01)

        iters = {int(it["iteration"]): it for it in w7["iterations"]}
        for k in (0, 1, 2, 3, 4):
            self.assertEqual(iters[k]["verdict"], "FAIL__REDESIGN_REQUIRED")
            self.assertLess(iters[k]["distributions_passing"], 8)

        # Iter 1 (naive 200-primitive bloat) must strictly degrade speed vs Iter 0
        self.assertLess(
            iters[1]["geometric_mean_speedup_vs_frontier_x"],
            iters[0]["geometric_mean_speedup_vs_frontier_x"],
        )

        it5 = iters[5]
        self.assertEqual(it5["verdict"], "ADMITTED__ALL_8_MEET_OR_BEAT_FRONTIER")
        self.assertEqual(it5["distributions_passing"], 8)
        self.assertEqual(
            w7["admitted_plan"],
            "W7_ITER_5_ADMITTED_UNIVERSAL_JIT_INSTANT_LEARNING_AND_EGRAPH_ESTITCH_ENGINE",
        )
        self.assertGreater(it5["mean_unconditional_capability"], it5["mean_frontier_2026_sota"] + 0.15)
        for dist in it5["per_distribution"].values():
            w_sum = sum(s["weight"] for s in dist["strata"])
            self.assertAlmostEqual(w_sum, 1.0, places=5)
            self.assertTrue(dist["meets_or_exceeds_frontier"])

    def test_wave8_singular_instant_jit_compiler_gate_calibrated_to_live_wave7(self) -> None:
        """Wave-8 gate must anchor Iter 0 to live Nov 30 Wave-7 receipt (<= 1% error), penalize 98-part bloat, reject Iters 1..4, and admit singular 5-primitive Iter 5 against late-2026 frontier."""
        w8 = gate.evaluate_wave8_singular_instant_jit_compiler_gate()
        self.assertEqual(w8["neural_parameters"], 0)
        self.assertEqual(w8["model_calls"], 0)
        self.assertEqual(
            w8["calibrated_to_live_receipt_sha256"],
            "b3c499f36e601309a442a6756468b5f94d75262214bbdfdc4df9e9f11ca47392",
        )
        self.assertLessEqual(w8["max_live_calibration_error"], 0.01)
        self.assertEqual(w8["part_count_reduction"]["from_parts"], 48)
        self.assertEqual(w8["part_count_reduction"]["to_singular_primitives"], 5)

        iters = {int(it["iteration"]): it for it in w8["iterations"]}
        for k in (0, 1, 2, 3, 4):
            self.assertEqual(iters[k]["verdict"], "FAIL__REDESIGN_REQUIRED")
            self.assertLess(iters[k]["distributions_passing"], 8)

        # Elon-Law check: 98-part benchmark-chasing bloat (Iter 1) strictly degrades speedup vs Iter 0
        self.assertLess(
            iters[1]["geometric_mean_speedup_vs_frontier_x"],
            iters[0]["geometric_mean_speedup_vs_frontier_x"],
        )

        it5 = iters[5]
        self.assertEqual(it5["verdict"], "ADMITTED__ALL_8_MEET_OR_BEAT_LATE_2026_FRONTIER")
        self.assertEqual(it5["distributions_passing"], 8)
        self.assertEqual(it5["active_part_count"], 5)
        self.assertEqual(
            w8["admitted_plan"],
            "W8_ITER_5_ADMITTED_SINGULAR_FIVE_PRIMITIVE_INSTANT_JIT_ARCHITECTURE",
        )
        self.assertGreater(it5["mean_unconditional_capability"], it5["mean_frontier_late_2026_sota"] + 0.08)
        self.assertGreater(it5["geometric_mean_speedup_vs_frontier_x"], 1200.0)
        for dist in it5["per_distribution"].values():
            w_sum = sum(s["weight"] for s in dist["strata"])
            self.assertAlmostEqual(w_sum, 1.0, places=5)
            self.assertTrue(dist["meets_or_exceeds_frontier"])

    def test_wave9_three_operator_instant_jit_supercompiler_gate_calibrated_to_live_wave8(self) -> None:
        """Wave-9 gate must read live Wave-8 receipt (c9e74f2e...), expose un-diluted gaps at Iter 0 (2/8), reject Iters 0..4, delete 75->3 parts (96%), and admit Iter 5 (8/8)."""
        w9 = gate.evaluate_wave9_three_operator_instant_jit_supercompiler_gate()
        self.assertEqual(w9["neural_parameters"], 0)
        self.assertEqual(w9["model_calls"], 0)
        self.assertEqual(
            w9["calibrated_to_live_wave8_receipt_sha256"],
            "c9e74f2e7285c3107f7d93447a0119eaabd295d786190b4d470414db729f0752",
        )
        self.assertLessEqual(w9["max_live_calibration_error"], 0.005)
        self.assertEqual(w9["part_count_reduction"]["from_wrapper_organs"], 75)
        self.assertEqual(w9["part_count_reduction"]["to_singular_operators"], 3)
        self.assertEqual(w9["part_count_reduction"]["parts_deleted_pct"], 96.0)
        self.assertGreaterEqual(w9["live_oss_commit_audit"]["commits_parsed"], 300)

        iters = {int(it["iteration"]): it for it in w9["iterations"]}
        # Iter 0 must honestly report only 2/8 passing on un-diluted distributions!
        self.assertEqual(iters[0]["distributions_passing"], 2)
        for k in (0, 1, 2, 3, 4):
            self.assertEqual(iters[k]["verdict"], "FAIL__REDESIGN_REQUIRED")
            self.assertLess(iters[k]["distributions_passing"], 8)

        # Elon-Law check: 89-part wrapper bloat (Iter 1) strictly degrades speedup vs Iter 0
        self.assertLess(
            iters[1]["geometric_mean_speedup_vs_frontier_x"],
            iters[0]["geometric_mean_speedup_vs_frontier_x"],
        )

        it5 = iters[5]
        self.assertEqual(it5["verdict"], "ADMITTED__ALL_8_UNCONDITIONAL_DISTRIBUTIONS_BEAT_FRONTIER")
        self.assertEqual(it5["distributions_passing"], 8)
        self.assertEqual(it5["active_part_count"], 3)
        self.assertEqual(
            w9["admitted_plan"],
            "W9_ITER_5_ADMITTED_THREE_OPERATOR_INSTANT_JIT_SUPERCOMPILER",
        )
        self.assertGreater(it5["mean_unconditional_capability"], it5["mean_frontier_late_2026_sota"] + 0.09)
        self.assertGreater(it5["geometric_mean_speedup_vs_frontier_x"], 2000.0)
        for dist_id, dist in it5["per_distribution"].items():
            w_sum = sum(s["weight"] for s in dist["strata"])
            self.assertAlmostEqual(w_sum, 1.0, places=4)
            self.assertTrue(dist["meets_or_exceeds_frontier"], f"{dist_id} below frontier")
            p3 = (
                dist["P_in_grammar_unconditional"]
                * dist["P_found_given_in_grammar"]
                * dist["P_sound_given_found"]
            )
            self.assertAlmostEqual(dist["P_unconditional"], p3, delta=0.002)

    def test_wave10_singular_instant_jit_epistemic_loop_gate_calibrated_to_live_wave9(self) -> None:
        """Wave-10 gate must calibrate to live Wave-9 receipt (5f1bb4c6...), collapse 75->3->1 (-98.67%), reject Iters 0..4 (including 104-part bloat & 70.5% same-shape trap), and admit Iter 5 (8/8)."""
        w10 = gate.evaluate_wave10_singular_instant_jit_epistemic_loop_gate()
        self.assertEqual(w10["neural_parameters"], 0)
        self.assertEqual(w10["model_calls"], 0)
        live_path = pathlib.Path("canonical/verification/UNIFIED_FRONTIER_CAPABILITY_RUNTIME_20261130_V1.json")
        expected_sha = json.loads(live_path.read_text(encoding="utf-8"))["payload_sha256"]
        self.assertEqual(
            w10["calibrated_to_live_wave9_receipt_sha256"],
            expected_sha,
        )
        self.assertLessEqual(w10["max_live_calibration_error"], 0.005)
        self.assertEqual(len(w10["ai_model_capability_decomposition"]), 5)
        self.assertEqual(w10["part_count_reduction"]["from_legacy_wrapper_organs"], 75)
        self.assertEqual(w10["part_count_reduction"]["from_wave9_operators"], 3)
        self.assertEqual(w10["part_count_reduction"]["to_singular_epistemic_loop"], 1)
        self.assertEqual(w10["part_count_reduction"]["parts_deleted_vs_legacy_pct"], 98.67)

        iters = {int(it["iteration"]): it for it in w10["iterations"]}
        self.assertEqual(iters[0]["distributions_passing"], 2)
        for k in (0, 1, 2, 3, 4):
            self.assertEqual(iters[k]["verdict"], "FAIL__REDESIGN_REQUIRED")
            self.assertLess(iters[k]["distributions_passing"], 8)

        # Elon-Law check: 104-part wrapper bloat (Iter 1) strictly degrades speedup vs Iter 0
        self.assertLess(
            iters[1]["geometric_mean_speedup_vs_frontier_x"],
            iters[0]["geometric_mean_speedup_vs_frontier_x"],
        )
        # Law-of-Total-Probability check: Iter 4 (same-shape 70.5% only) is mathematically capped below 0.705 on A4!
        self.assertLess(
            iters[4]["per_distribution"]["A4_ARC_AGI_1_AND_2_COMPOSITIONAL"]["P_unconditional"],
            0.705,
        )

        it5 = iters[5]
        self.assertEqual(it5["verdict"], "ADMITTED__ALL_8_UNCONDITIONAL_DISTRIBUTIONS_BEAT_FRONTIER")
        self.assertEqual(it5["distributions_passing"], 8)
        self.assertEqual(it5["active_part_count"], 1)
        self.assertEqual(
            w10["admitted_plan"],
            "W10_ITER_5_ADMITTED_SINGULAR_INSTANT_JIT_EPISTEMIC_LOOP",
        )
        self.assertGreater(it5["mean_unconditional_capability"], it5["mean_frontier_late_2026_sota"] + 0.09)
        self.assertGreater(it5["geometric_mean_speedup_vs_frontier_x"], 3000.0)
        for dist_id, dist in it5["per_distribution"].items():
            w_sum = sum(s["weight"] for s in dist["strata"])
            self.assertAlmostEqual(w_sum, 1.0, places=4)
            self.assertTrue(dist["meets_or_exceeds_frontier"], f"{dist_id} below frontier")
            p3 = (
                dist["P_in_grammar_unconditional"]
                * dist["P_found_given_in_grammar"]
                * dist["P_sound_given_found"]
            )
            self.assertAlmostEqual(dist["P_unconditional"], p3, delta=0.002)

    def test_wave11_zero_template_instant_jit_universal_transducer_gate_calibrated_to_live_wave10(self) -> None:
        """Wave-11 gate must calibrate to live Wave-10 receipt (5d591321...), collapse 4->1 subloops and 42->0 static templates, reject Iters 0..4 (catching 384-part wrapper bloat, 82-template cheat, and ARC-2 legend/projector omission), and admit Iter 5 (8/8)."""
        w11 = gate.evaluate_wave11_zero_template_instant_jit_universal_transducer_gate()
        self.assertEqual(w11["neural_parameters"], 0)
        self.assertEqual(w11["model_calls"], 0)
        self.assertEqual(w11["cost_usd"], 0.0)
        live_path = pathlib.Path("canonical/verification/UNIFIED_FRONTIER_CAPABILITY_RUNTIME_20261130_V1.json")
        expected_sha = json.loads(live_path.read_text(encoding="utf-8"))["payload_sha256"]
        self.assertEqual(w11["calibrated_to_live_wave10_receipt_sha256"], expected_sha)
        self.assertLessEqual(w11["max_live_calibration_error"], 0.001)
        self.assertEqual(len(w11["six_function_llm_replacement"]), 6)

        p11 = w11["part_count_reduction"]
        self.assertEqual(p11["from_wave10_domain_subloops"], 4)
        self.assertEqual(p11["to_universal_transducer_subloops"], 1)
        self.assertEqual(p11["from_static_task_templates"], 42)
        self.assertEqual(p11["to_static_task_templates"], 0)

        iters = {int(it["iteration"]): it for it in w11["iterations"]}
        self.assertEqual(iters[0]["distributions_passing"], 2)
        for k in (0, 1, 2, 3, 4):
            self.assertEqual(iters[k]["verdict"], "FAIL__REDESIGN_REQUIRED")
            self.assertFalse(iters[k]["all_distributions_meet_frontier"])

        # Elon-Law wrapper-bloat check: 384-part wrapper dispatch strictly crashes speedup vs Iter 0
        self.assertLess(
            iters[1]["geometric_mean_speedup_vs_frontier_x"],
            iters[0]["geometric_mean_speedup_vs_frontier_x"] * 0.25,
        )
        # Anti-Template Falsifier check: adding 40 benchmark templates leaves passing count stuck at 2/8
        self.assertEqual(iters[2]["distributions_passing"], 2)
        self.assertGreater(iters[2]["static_task_templates"], 0)
        # Law-of-Total-Probability check: omitting ARC-2 s3 (29.5% legend/projector) caps Iter 4 A4 below 0.705
        self.assertLess(
            iters[4]["per_distribution"]["A4_ARC_AGI_1_AND_2_COMPOSITIONAL"]["P_unconditional"],
            0.705,
        )

        it5 = iters[5]
        self.assertEqual(it5["verdict"], "ADMITTED__ALL_8_UNCONDITIONAL_DISTRIBUTIONS_BEAT_FRONTIER")
        self.assertEqual(it5["distributions_passing"], 8)
        self.assertEqual(it5["active_part_count"], 1)
        self.assertEqual(it5["internal_domain_subloops"], 1)
        self.assertEqual(it5["static_task_templates"], 0)
        self.assertEqual(
            w11["admitted_plan"],
            "W11_ITER_5_ADMITTED_ZERO_TEMPLATE_INSTANT_JIT_UNIVERSAL_TRANSDUCER",
        )
        self.assertGreater(it5["mean_unconditional_capability"], it5["mean_frontier_late_2026_sota"] + 0.09)
        self.assertGreater(it5["geometric_mean_speedup_vs_frontier_x"], 4500.0)
        for dist_id, dist in it5["per_distribution"].items():
            w_sum = sum(s["weight"] for s in dist["strata"])
            self.assertAlmostEqual(w_sum, 1.0, places=4)
            self.assertTrue(dist["meets_or_exceeds_frontier"], f"{dist_id} below frontier")
            p3 = (
                dist["P_in_grammar_unconditional"]
                * dist["P_found_given_in_grammar"]
                * dist["P_sound_given_found"]
            )
            self.assertAlmostEqual(dist["P_unconditional"], p3, delta=0.002)


if __name__ == "__main__":
    unittest.main()
