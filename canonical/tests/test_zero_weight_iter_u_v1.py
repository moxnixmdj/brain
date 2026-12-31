"""Regression & real-capability tests for Iter U (U1 + U2 + U3, neural_weights=0)."""

from __future__ import annotations

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_u1_cpp_family_ai_per_task_oe_and_binary_combinator():
    # AI2 binary combinator: sym_diff(x, flip_h(x)) or overlay(x, flip_h(x))
    # Here: overlay(x, flip_v(x)) fills symmetric vertical reflection
    t1_in = [[1, 0, 0], [0, 2, 0], [0, 0, 0]]
    t1_out = [[1, 0, 0], [0, 2, 0], [1, 0, 0]]
    t2_in = [[0, 3, 0], [0, 0, 4], [0, 0, 0]]
    t2_out = [[0, 3, 0], [0, 0, 4], [0, 3, 0]]
    te_in = [[5, 0, 0], [0, 0, 6], [0, 0, 0]]
    res = solve_arc_task_cpp(
        [{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}],
        [te_in],
        budget_ms=80,
    )
    assert res["solved_train"] is True
    assert res["predictions"][0] == [[5, 0, 0], [0, 0, 6], [5, 0, 0]]

    # AI1: keep_minority_color / extract_largest_comp_crop on multi-color grid
    m1_in = [
        [0, 1, 1, 1],
        [0, 1, 2, 1],
        [0, 1, 1, 1],
    ]
    m1_out = [
        [0, 0, 0, 0],
        [0, 0, 2, 0],
        [0, 0, 0, 0],
    ]
    m2_in = [
        [3, 3, 0, 0],
        [3, 4, 3, 3],
        [3, 3, 0, 0],
    ]
    m2_out = [
        [0, 0, 0, 0],
        [0, 4, 0, 0],
        [0, 0, 0, 0],
    ]
    res2 = solve_arc_task_cpp(
        [{"input": m1_in, "output": m1_out}, {"input": m2_in, "output": m2_out}],
        [[[0, 7, 7, 7], [0, 7, 8, 7], [0, 7, 7, 7]]],
        budget_ms=80,
    )
    assert res2["solved_train"] is True
    assert res2["predictions"][0] == [[0, 0, 0, 0], [0, 0, 8, 0], [0, 0, 0, 0]]


def test_u2_leapfrog_active_probe_verifier_pin_taught_actions_and_polytope():
    core = UnifiedZeroWeightCoreV1()

    # 1. Asymmetric frontier leapfrog bridges
    hv = core.encode_srmu_hypervector("zero weight symbolic reasoning")
    assert isinstance(hv, int) and hv != 0

    az = core.run_angelic_zygote_swe(
        source_text="def clamp_hi(x, hi):\n    return x - 1 if x > hi else x\n",
        fn_name="clamp_hi",
        visible_tests=[((10, 5), 5), ((3, 5), 3)],
    )
    assert az["weights"] == 0

    # 2. What the verifier actually pins (`is_behavioural`) + learn-once ceiling
    assert core.check_verifier_behavioral_pin("def f(x: int) -> int:\n    return x\n", "def f(x: int) -> int:\n    return x + 1\n") is True
    assert core.check_verifier_behavioral_pin("def f(x: int) -> int:\n    return x\n", "def f(x: int) -> int:\n    # just comment\n    return x\n") is False
    ceil = core.audit_learn_once_ceiling()
    assert ceil["weights"] == 0 and isinstance(ceil, dict)

    # 3. Taught actions: inline_variable & rename_local_variable
    inl = core.inline_local_variable("def f(x):\n    y = x + 1\n    return y * 2\n", "f", "y")
    assert inl["weights"] == 0 and "(x + 1) * 2" in inl["edited_text"]

    ren = core.rename_local_variable("def f(x):\n    tmp = x + 1\n    return tmp * 2\n", "f", "tmp", "val")
    assert ren["weights"] == 0 and "val = x + 1" in ren["edited_text"] and "return val * 2" in ren["edited_text"]

    # 4. H100 zero-learned schema compiler + conservative ARC
    sch = core.compile_zero_learned_schema(
        [{"a": 2, "b": 3, "y": 5}, {"a": 10, "b": 4, "y": 14}],
        inputs=["a", "b"],
        target="y",
    )
    assert sch["weights"] == 0 and sch.get("row_count") == 2 and sch.get("target") == "y"

    arc_c = core.solve_arc_conservative({
        "train": [
            {"input": [[1, 2], [3, 4]], "output": [[3, 1], [4, 2]]},
            {"input": [[5, 6], [7, 8]], "output": [[7, 5], [8, 6]]},
        ],
        "test": [{"input": [[1, 0], [2, 9]]}],
    })
    assert arc_c["weights"] == 0 and arc_c["attempts"][0]["predictions"][0] == [[2, 1], [9, 0]]


def test_u3_panini_gsw_memma_verification_and_estitch_ast_collapse():
    core = UnifiedZeroWeightCoreV1()

    # 1. Panini write-time GSW compilation + MemMA backward probe verification
    gsw = core.compile_experience_and_verify({
        "task_id": "gsw_demo_1",
        "domain": "swe",
        "solved": True,
        "summary": "bounds_clamp uses inclusive comparison <= instead of <",
        "triples": [
            ("bounds_clamp", "fixed_by", "inclusive_le_comparison"),
            ("inclusive_le_comparison", "prevents", "off_by_one_overflow"),
        ],
    })
    assert gsw["weights"] == 0
    assert gsw["gsw_triples_compiled"] == 2
    assert gsw["memma_probes_passed"] == 2
    assert gsw["verified_admission"] is True

    jq = core.query_jit_knowledge("bounds_clamp fixed_by")
    assert jq["weights"] == 0 and len(jq["fts_hits"]) >= 1

    # 2. Empirical E-Stitch AST collapse across repeated structural subtrees
    snips = [
        "def f1(x):\n    return (x * 2 + 1) // (x + 3)\n",
        "def f2(x):\n    return (x * 2 + 1) // (x + 3) + 5\n",
        "def f3(x):\n    return (x * 2 + 1) // (x + 3) - 1\n",
    ]
    col = core.compress_and_collapse_ast_library(snips)
    assert col["weights"] == 0
    assert col["collapse_ratio"] > 1.2
    assert len(col["macros"]) >= 1
