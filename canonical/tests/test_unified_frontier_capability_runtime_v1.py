from __future__ import annotations

import json
import pathlib

from canonical.tools import unified_frontier_capability_runtime_v1 as ufr

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
RECEIPT_PATH = REPO_ROOT / "canonical/verification/UNIFIED_FRONTIER_CAPABILITY_RUNTIME_20261130_V1.json"


def test_committed_unified_14_tier_receipt_integrity_and_honesty() -> None:
    assert RECEIPT_PATH.is_file(), f"Missing unified receipt: {RECEIPT_PATH}"
    doc = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))

    assert doc["schema"] == "BRAIN_UNIFIED_FRONTIER_CAPABILITY_RUNTIME_20261130_V1"
    assert doc["authority"] == "NONE__PRODUCER_RUN_SANDBOX_MEASUREMENT"
    assert doc["independent_verified"] is False

    recorded_sha = doc["payload_sha256"]
    check_copy = dict(doc)
    check_copy.pop("payload_sha256")
    assert ufr._sha256_obj(check_copy) == recorded_sha

    totals = doc["totals"]
    assert totals["tiers_executed"] == 14
    assert totals["model_calls"] == 0
    assert totals["inference_spend_usd"] == 0.0
    assert totals["memorized_world_weights"] == 0

    tiers = doc["tiers"]
    expected_tiers = {
        "tier1_inventory_and_bus",
        "tier2_true_capabilities",
        "tier3_arc_agi_1_eval",
        "tier4_arc_agi_2_eval",
        "tier5_arcengine_interactive",
        "tier6_quixbugs_40",
        "tier7_upstream_polyglot_swe",
        "tier8_swebench_pro_v2",
        "tier9_humaneval_164",
        "tier10_terminal_petri_tb4",
        "tier11_epistemic_memory",
        "tier12_frontier_bench",
        "tier13_swe_matrix_and_falsifiers",
        "tier14_exact_cas_webmcp_isolation",
    }
    assert set(tiers.keys()) == expected_tiers

    # Verify concrete live measurements and honest post-template-deletion Wave-6 floors
    assert tiers["tier1_inventory_and_bus"]["five_organ_kernel_live"] >= 68
    assert tiers["tier1_inventory_and_bus"]["wave6_model_replacement_organs_live"] == 14
    assert tiers["tier2_true_capabilities"]["specs_all_passing"] == 11
    assert tiers["tier2_true_capabilities"]["overall_pass_rate"] == 1.0
    assert tiers["tier3_arc_agi_1_eval"]["tasks_evaluated"] == 400
    assert tiers["tier3_arc_agi_1_eval"]["exact_eval_tasks_solved"] >= 43
    assert tiers["tier3_arc_agi_1_eval"]["timed_out_tasks"] == 0
    assert tiers["tier4_arc_agi_2_eval"]["tasks_evaluated"] == 120
    assert tiers["tier4_arc_agi_2_eval"]["timed_out_tasks"] == 0
    assert tiers["tier5_arcengine_interactive"]["levels_completed"] == 13
    assert tiers["tier5_arcengine_interactive"]["full_games_won"] == 4
    assert tiers["tier5_arcengine_interactive"]["total_levels"] == 13
    assert tiers["tier6_quixbugs_40"]["programs_evaluated"] == 40
    assert tiers["tier6_quixbugs_40"]["zero_shot_solved_count"] == 40
    assert tiers["tier6_quixbugs_40"]["combined_unique_solved_count"] == 40
    assert tiers["tier7_upstream_polyglot_swe"]["tasks_solved"] == 10
    assert tiers["tier7_upstream_polyglot_swe"]["tasks_evaluated"] == 10
    assert tiers["tier9_humaneval_164"]["tasks_evaluated"] == 164
    assert tiers["tier9_humaneval_164"]["hidden_test_solved"] >= 108
    assert tiers["tier9_humaneval_164"]["admission_precision"] >= 0.89
    assert tiers["tier9_humaneval_164"]["continual_estitch_macros_crystallized"] >= 350
    assert tiers["tier9_humaneval_164"]["higher_order_concepts_crystallized"] >= 40
    assert tiers["tier9_humaneval_164"]["empirical_kappa"] >= 3.5
    assert tiers["tier12_frontier_bench"]["passed"] == 70
    assert tiers["tier12_frontier_bench"]["false_success_claims"] == 0

    # Verify both previously surfaced main regressions are eliminated
    swe_mat = tiers["tier13_swe_matrix_and_falsifiers"]["swe_capability_matrix_54"]
    assert swe_mat["total_cases"] == 54
    assert swe_mat["false_positive_cases"] == []
    doc_loop = tiers["tier13_swe_matrix_and_falsifiers"]["single_experience_doc_loop_audit"]
    assert doc_loop["all_claims_hold"] is True

    matrix = doc["frontier_comparison_matrix"]
    assert len(matrix) == 12


def test_live_fast_epistemic_memory_and_cas_isolation_tiers() -> None:
    t11 = ufr.run_tier11_epistemic_memory(per_op=5, seed=20261130)
    assert t11["model_calls"] == 0
    assert t11["wave54_2026_memory_gauntlet"]["pass"] is True
    assert t11["surgical_o1_unlearning"]["revoked_rule_blocked"] is True
    assert t11["surgical_o1_unlearning"]["orthogonal_rule_preserved"] is True

    t14 = ufr.run_tier14_exact_cas_webmcp_and_os_isolation()
    assert t14["model_calls"] == 0
    assert t14["hle_exact_cas_self_check"]["pass"] is True
    assert t14["hle_exact_cas_self_check"]["fresh_probe_hits"] == "3/3"
    assert t14["webmcp_deterministic_grounding"]["grounded"] is True
    assert t14["linux_kernel_os_isolation_probe"]["verdict"] == "ISOLATED"

    comp = ufr.build_frontier_comparison_matrix(
        {"tier11_epistemic_memory": t11, "tier14_exact_cas_webmcp_isolation": t14}
    )
    axes = [row["capability_axis"] for row in comp]
    assert len(axes) == 12
    assert len(set(axes)) == 12


def test_wave6_unified_front_door_operators_live() -> None:
    from canonical.runtime.brain_unified_model_v1 import open_model

    m = open_model()
    inv = m.frontier_organs()
    move_ids = {row["organ_id"] for row in inv["leapfrog_moves"]}
    for oid in (
        "w6_a1_jit_contract_experiment",
        "w6_a2_dac_witness_synthesizer",
        "w6_a3_arise_angelic_swe",
        "w6_a4_gestalt_arc_estitch",
        "w6_a5_hybrid_cu_hle_meme_futamura",
    ):
        assert oid in move_ids, f"Missing {oid} in frontier_organs()"
        res = m.invoke_frontier_organ(oid, {})
        assert res.get("model_calls", 0) == 0

    r_a1 = m.invoke_frontier_organ("w6_a1_jit_contract_experiment", {})
    assert r_a1["examples_count"] >= 4
    r_a2 = m.invoke_frontier_organ("w6_a2_dac_witness_synthesizer", {})
    assert r_a2["pass"] is True
    r_a3 = m.invoke_frontier_organ("w6_a3_arise_angelic_swe", {})
    assert 2 in r_a3["sliced_lines"] and 3 in r_a3["sliced_lines"]
    r_a5 = m.invoke_frontier_organ("w6_a5_hybrid_cu_hle_meme_futamura", {})
    assert r_a5["all_organs_live"] >= 68
    assert r_a5["wave6_organs_live"] == 14


def test_wave7_unified_instant_jit_operators_live() -> None:
    from canonical.runtime.brain_unified_model_v1 import open_model

    m = open_model()
    inv = m.frontier_organs()
    move_ids = {row["organ_id"] for row in inv["leapfrog_moves"]}
    for oid in (
        "w7_m1_semantic_ir_egraph_estitch",
        "w7_m2_jit_stdlib_stun_synthesizer",
        "w7_m3_galois_object_delta_arc",
        "w7_m4_repo_plastic_surgery_and_wall_closers",
        "w7_m5_refusal_curriculum_affordance_cu",
    ):
        assert oid in move_ids, f"Missing {oid} in frontier_organs()"
        res = m.invoke_frontier_organ(oid, {})
        assert res.get("model_calls", 0) == 0

    r_m1 = m.invoke_frontier_organ("w7_m1_semantic_ir_egraph_estitch", {})
    assert r_m1["shared_concrete_nodes"] >= 5
    assert r_m1["empirical_kappa"] >= 2.0
    r_m2 = m.invoke_frontier_organ("w7_m2_jit_stdlib_stun_synthesizer", {})
    assert r_m2["pass"] is True
    assert r_m2["jit_stdlib_probed_counts"]["int"] >= 10
    r_m3 = m.invoke_frontier_organ("w7_m3_galois_object_delta_arc", {})
    assert r_m3["induced"] is True
    assert r_m3["prediction"] == [[7, 9, 9, 7], [6, 0, 0, 6], [6, 0, 0, 6], [7, 9, 9, 7]]
    r_m4 = m.invoke_frontier_organ("w7_m4_repo_plastic_surgery_and_wall_closers", {})
    assert r_m4["candidates_mined"] >= 1
    assert "NONE_GUARD_TO_TRUTHINESS" in r_m4["mechanisms"]
    r_m5 = m.invoke_frontier_organ("w7_m5_refusal_curriculum_affordance_cu", {})
    assert r_m5["all_organs_live"] >= 75
    assert r_m5["wave7_organs_live"] == 6
    assert r_m5["parsed_affordance_rows"] >= 2


def test_wave8_singular_five_primitive_instant_jit_architecture_live() -> None:
    from canonical.runtime.brain_unified_model_v1 import open_model

    m = open_model()
    inv = m.frontier_organs()
    move_ids = {row["organ_id"] for row in inv["leapfrog_moves"]}
    for oid in (
        "w8_p1_slotted_estitch_and_edit_morphism",
        "w8_p2_live_bidirectional_angelic_sep",
        "w8_p3_pep669_warm_cow_angelic_swe",
        "w8_p4_relational_scene_apartness_transducer",
        "w8_p5_declarative_mealy_hcu_and_jit_stem",
    ):
        assert oid in move_ids, f"Missing {oid} in frontier_organs()"
        res = m.invoke_frontier_organ(oid, {})
        assert res.get("model_calls", 0) == 0

    r_p1 = m.invoke_frontier_organ("w8_p1_slotted_estitch_and_edit_morphism", {})
    assert r_p1["empirical_kappa"] >= 1.5
    assert r_p1["morphisms_extracted"] >= 1
    assert "a < b" in r_p1["transferred_preview"]

    r_p2 = m.invoke_frontier_organ("w8_p2_live_bidirectional_angelic_sep", {})
    assert r_p2["pass"] is True
    assert r_p2["minimax_survivors"] == 1

    r_p3 = m.invoke_frontier_organ("w8_p3_pep669_warm_cow_angelic_swe", {})
    assert r_p3["angelic_demand_patches"] >= 1
    assert isinstance(r_p3["line_monitor_backend"], str)

    r_p4 = m.invoke_frontier_organ("w8_p4_relational_scene_apartness_transducer", {})
    assert r_p4["induced"] is True
    assert r_p4["prediction"] == [[7, 8], [0, 9]]

    r_p5 = m.invoke_frontier_organ("w8_p5_declarative_mealy_hcu_and_jit_stem", {})
    assert r_p5["all_organs_live"] == 75
    assert r_p5["wave8_organs_live"] == 7
    assert r_p5["cas_solved"] is True
    assert str(r_p5["cas_answer"]) == "23"



