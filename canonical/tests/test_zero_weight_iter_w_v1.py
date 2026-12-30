"""Regression tests for Iter W (`W1 + W2 + W3`):
- W1: `sage-memory` FTS5-OR + chunk RRF, `AdaptiveMind` symbol/operator exact channel + Negative-Memory preflight `predict_pitfall`,
      `anamnesql` bitemporal validity + trust-tier poisoning defense
- W2: High-signal hidden engine bridges (`python_coupled_patch_search_v1`, `software_repair_loop_cegis_hypothesis_v1`,
      `python_swe_transform_and_synthesize_v1`, `arc_zero_learned_solver_v1`, `answer_ledger_v1`, `answer_memory_v1`,
      `causal_candidate_generator`, `compose_measured_effects_v1`, `ast_adapter_derivation_v1`, `research_exact_symbolic_compute_v1`,
      `chart_raster_scene_graph_v1`) + `preflight_and_solve_swe` persistent cross-episode E-Stitch accumulation
- W3: C++17 Family AK (`AK1` wake-sleep `A_tau` depth-3 composition + `AK2` component cardinality recolor with `sdmhans` check)
      and `compress_arc3_turn_state`
"""

from __future__ import annotations

from canonical.runtime._zw_world_kb import StructuredWorldKB, get_default_world_kb
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_iter_w1_hybrid_rrf_symbol_channel_bitemporal_trust_and_preflight() -> None:
    kb = StructuredWorldKB()

    # 1. Trust-tier poisoning defense + bitemporal validity
    up_ok = kb.upsert_triple_with_invalidation(
        "iter_w_policy", "timeout_ms", "5000", source_id="sys_cfg", trust_level=3, valid_from=100.0
    )
    assert up_ok["poisoning_blocked"] is False

    poison = kb.upsert_triple_with_invalidation(
        "iter_w_policy", "timeout_ms", "1", source_id="untrusted_web", trust_level=1, valid_from=200.0
    )
    assert poison["poisoning_blocked"] is True
    assert kb.lookup("iter_w_policy", "timeout_ms") == 5000

    # 2. Symbol/operator exact channel + FTS5-OR RRF retrieval (&&, --all-targets, ->)
    kb.upsert_triple_with_invalidation(
        "cargo_ci_cmd",
        "command_flag",
        "cargo test --all-targets && cargo clippy -- -> strict check",
        source_id="ci_doc",
        trust_level=3,
    )
    rrf_hits = kb.search_hybrid_rrf("which command uses --all-targets && clippy?", limit=5, min_trust=2)
    assert len(rrf_hits) >= 1
    assert any("--all-targets" in h["obj"] and "symbol_exact" in h["channels"] for h in rrf_hits)

    # 3. Negative-Memory preflight pitfall prediction
    kb.record_pitfall(
        "pytest_pythonpath_shadow",
        error_msg="AttributeError: module 'http' has no attribute 'client' with PYTHONPATH=.",
        fix_hint="run env -u PYTHONPATH python3 execution_guard/swe_capability_matrix_v1.py",
    )
    warn = kb.predict_pitfall("PYTHONPATH=. python3 execution_guard/swe_capability_matrix_v1.py")
    assert warn["has_warning"] is True
    assert "env -u PYTHONPATH" in warn["recommended_fix"]


def test_iter_w2_hidden_bridges_and_persistent_preflight_swe() -> None:
    core = UnifiedZeroWeightCoreV1()
    kb = get_default_world_kb()
    kb.record_pitfall(
        "iter_w_guard_check",
        error_msg="OffByOne at /tmp/x.py:10",
        fix_hint="verify strict < upper bound",
    )

    before_a = "def f_a(x, hi):\n    if x is None or x < 0:\n        raise ValueError('bad')\n    return x <= hi\n"
    after_a = "def f_a(x, hi):\n    if x is None or x < 0:\n        raise ValueError('bad')\n    return x < hi\n"
    res1 = core.preflight_and_solve_swe(before_a, after_a, cmd_or_action="iter_w_guard_check", task_id="ep_w_1")
    assert res1["preflight"]["has_warning"] is True
    assert res1["persistent_corpus_size"] >= 1

    before_b = "def f_b(x, hi):\n    if x is None or x < 0:\n        raise ValueError('bad')\n    return x <= hi\n"
    after_b = "def f_b(x, hi):\n    if x is None or x < 0:\n        raise ValueError('bad')\n    return x < hi\n"
    res2 = core.preflight_and_solve_swe(before_b, after_b, cmd_or_action="iter_w_guard_check", task_id="ep_w_2")
    assert res2["episode"]["estitch_collapse"]["collapse_ratio"] > 1.3
    assert res2["persistent_corpus_size"] >= 2

    # Exercise newly wired zero-weight engines
    arc_zl = core.solve_arc_zero_learned(
        [([[1, 2], [3, 4]], [[3, 1], [4, 2]]), ([[5, 6], [7, 8]], [[7, 5], [8, 6]])],
        [[9, 1], [2, 3]],
    )
    assert arc_zl["solved"] is True and arc_zl["prediction"] == [[2, 9], [3, 1]]

    eff = core.compose_measured_operator_effects(
        [{"atom": "touch", "state_class": "file", "effect": "PERSIST", "addressable": True}],
        [("file", "a.py")],
    )
    assert eff["operators"] == 1 and eff["weights"] == 0

    ans = core.record_answer_and_causal_tools(
        "What is 2+2?",
        4,
        events=[{"id": "e1", "kind": "decision", "parents": []}, {"id": "e2", "kind": "effect", "parents": ["e1"]}],
        target_id="e2",
    )
    assert ans["record"]["verified"] is True and ans["weights"] == 0

    sym = core.run_exact_symbolic_and_chart_tools({"cases": [{"op": "rat", "p": [6, 8]}]})
    assert sym["symbolic"]["results"] == ["3/4"] and sym["weights"] == 0

    for fn_name in (
        "run_coupled_patch_search",
        "run_swe_supercomposer",
        "run_cegis_hypothesis_repair",
        "run_trace_abduction_measure",
        "derive_ast_adapter",
    ):
        assert hasattr(core, fn_name)


def test_iter_w3_cpp_family_ak_and_arc3_turn_compression() -> None:
    # AK2: Component cardinality recolor (size -> color) + color-equivariant on train
    def make_card_task(c1: int, c2: int):
        g = [[0] * 7 for _ in range(7)]
        g[1][1] = c1; g[1][2] = c1; g[2][1] = c1          # area 3 -> 3
        g[4][4] = c2; g[4][5] = c2; g[5][4] = c2; g[5][5] = c2  # area 4 -> 4
        out = [[0] * 7 for _ in range(7)]
        out[1][1] = 3; out[1][2] = 3; out[2][1] = 3
        out[4][4] = 4; out[4][5] = 4; out[5][4] = 4; out[5][5] = 4
        return g, out

    t1_in, t1_out = make_card_task(1, 2)
    t2_in, t2_out = make_card_task(6, 8)
    te_in, te_out = make_card_task(7, 9)
    res = solve_arc_task_cpp(
        [{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}],
        [te_in],
        budget_ms=120,
    )
    assert res["solved_train"] is True
    assert res["predictions"][0] == te_out

    # ARC-3 cross-turn state compression
    core = UnifiedZeroWeightCoreV1()
    comp = core.compress_arc3_turn_state([
        {"action": "init", "grid": [[0, 0], [0, 1]]},
        {"action": "wall_bump", "grid": [[0, 0], [0, 1]]},
        {"action": "move_up", "grid": [[0, 1], [0, 0]]},
    ])
    assert comp["raw_turns"] == 3
    assert comp["noop_actions"] == ["wall_bump"]
    assert comp["compressed_turns"][2]["delta_cells"] == 2
    assert comp["weights"] == 0
