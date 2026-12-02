from __future__ import annotations

from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
    ArcGestaltEStitchSolver,
    induce_contextual_object_decision_tree,
    induce_d4_c4_orbit_consensus,
    induce_in_grid_legend_scene_projector,
    induce_relational_object_kinematics,
    induce_shape_homomorphism_witness,
    to_grid,
)
from canonical.runtime.brain_unified_model_v1 import open_model
from canonical.runtime.five_organ_kernel_v1 import get_five_organ_kernel
from canonical.runtime.singular_instant_jit_loop_v1 import (
    GovernedProvenanceStore,
    compile_babble_applicator,
    compile_executable_guide_test_suite,
    extract_babble_equational_morphisms,
    generate_boundary_distinguishing_probes,
    get_singular_instant_jit_loop,
    scan_cli_help_operators,
    scan_jit_python_operators,
    score_candidate_by_distinguishing_witness,
    synthesize_smyth_bidirectional_stateful_loops,
    synthesize_typed_jit_compositions,
    verify_two_decoy_boundary_soundness,
)


def test_jit_operator_scan_and_typed_oe_synthesis() -> None:
    ops = scan_jit_python_operators()
    assert len(ops) >= 25
    op_names = {o.name for o in ops}
    assert {"math.gcd", "math.hypot", "sorted", "set", "len"} <= op_names

    hits_hypot = synthesize_typed_jit_compositions(["a", "b"], [((3, 4), 5.0), ((5, 12), 13.0)])
    assert any("math.hypot" in code for _tag, code in hits_hypot)

    hits_uniq_cnt = synthesize_typed_jit_compositions(
        ["xs"],
        [(([1, 2, 2, 3],), 3), (([5, 5, 5],), 1), (([],), 0)],
    )
    assert hits_uniq_cnt


def test_ogis_distinguishing_witness_disambiguates_single_example() -> None:
    probes = generate_boundary_distinguishing_probes([([3, 1, 2],)])
    assert ([],) in probes

    def general_sorted_fn(xs: list[int]) -> list[int]:
        return sorted(xs)

    def fragile_overfit_fn(xs: list[int]) -> list[int]:
        # Matches [3, 1, 2] -> [1, 2, 3] by slicing/indexing, crashes on [] and fails sortedness on [0, 0, 0] / [-2, -1, 0, 2]
        return [xs[1], xs[2], xs[0]]

    s_gen = score_candidate_by_distinguishing_witness(
        general_sorted_fn, "Return elements in sorted ascending order.", "sort_items", probes, [[1, 2, 3]]
    )
    s_frag = score_candidate_by_distinguishing_witness(
        fragile_overfit_fn, "Return elements in sorted ascending order.", "sort_items", probes, [[1, 2, 3]]
    )
    assert s_gen > s_frag


def test_babble_equational_subtree_morphisms_and_applicator() -> None:
    # 1. Method morphism (`pop() -> pop(0)` LIFO-to-FIFO queue fix) learned with zero hardcoded method names
    donor_bug = "def bfs(q):\n    cur = q.pop()\n    return cur\n"
    donor_fix = "def bfs(q):\n    cur = q.pop(0)\n    return cur\n"
    morphs = extract_babble_equational_morphisms(donor_bug, donor_fix, donor_id="donor_bfs")
    assert any(m.family == "EQUATIONAL_METHOD_MORPHISM" for m in morphs)

    target_bug = "def walk(worklist):\n    item = worklist.pop()\n    return item\n"
    app = compile_babble_applicator(next(m for m in morphs if m.family == "EQUATIONAL_METHOD_MORPHISM"))
    cands = app(target_bug, 4)
    assert any("worklist.pop(0)" in c for c in cands)

    # 2. Builtin head swap (`min -> max`)
    m_head = extract_babble_equational_morphisms(
        "def f(a, b):\n    return min(a, b)\n",
        "def f(a, b):\n    return max(a, b)\n",
    )
    assert any(m.family == "EQUATIONAL_BUILTIN_HEAD_SWAP" for m in m_head)


def test_governed_provenance_store_asr_zero_and_bitemporal_revocation() -> None:
    store = GovernedProvenanceStore(max_bytes=4096)
    ok_t1 = store.admit("atlas.city", "Berlin", source_id="alice", provenance_verified=True, utility=2.0)
    blocked_poison = store.admit("atlas.city", "POISON", source_id="mallory", provenance_verified=False, utility=99.0)
    assert ok_t1["admitted"] is True
    assert blocked_poison["admitted"] is False
    assert store.poison_attempts_blocked == 1
    assert store.query("atlas.city") == "Berlin"

    store.admit("atlas.city", "Tokyo", source_id="bob", provenance_verified=True, utility=2.5)
    assert store.query("atlas.city") == "Tokyo"
    assert store.query("atlas.city", at_epoch=1) == "Berlin"
    assert store.revoke_source("bob") == 1
    assert store.query("atlas.city") == "Berlin"


def test_arc_shape_homomorphism_and_relational_kinematics() -> None:
    # 1. Separator-delimited cell summary homomorphism (`5x5 -> 2x2`)
    x1 = to_grid([
        [2, 0, 5, 0, 0],
        [0, 0, 5, 0, 0],
        [5, 5, 5, 5, 5],
        [0, 0, 5, 3, 3],
        [0, 0, 5, 0, 3],
    ])
    y1 = to_grid([[2, 0], [0, 3]])
    x2 = to_grid([
        [0, 0, 5, 4, 0],
        [0, 0, 5, 4, 4],
        [5, 5, 5, 5, 5],
        [1, 0, 5, 0, 0],
        [0, 0, 5, 0, 0],
    ])
    y2 = to_grid([[0, 4], [1, 0]])
    fn_sep = induce_shape_homomorphism_witness([(x1, y1), (x2, y2)])
    assert fn_sep is not None
    assert fn_sep(x1) == y1 and fn_sep(x2) == y2

    # 2. Multi-color keypoint template-to-marker stamp with `keep_template=False`
    kx1 = to_grid([
        [8, 2, 0, 0, 0, 0],
        [0, 0, 0, 0, 2, 0],
        [0, 0, 2, 0, 0, 0],
    ])
    ky1 = to_grid([
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 8, 2, 0],
        [0, 8, 2, 0, 0, 0],
    ])
    kx2 = to_grid([
        [0, 0, 0, 0, 8, 2],
        [0, 2, 0, 0, 0, 0],
        [0, 0, 0, 2, 0, 0],
    ])
    ky2 = to_grid([
        [0, 0, 0, 0, 0, 0],
        [8, 2, 0, 0, 0, 0],
        [0, 0, 8, 2, 0, 0],
    ])
    fn_kin = induce_relational_object_kinematics([(kx1, ky1), (kx2, ky2)])
    assert fn_kin is not None
    assert fn_kin(kx1) == ky1 and fn_kin(kx2) == ky2

    # Verify full ArcGestaltEStitchSolver solves it end-to-end
    solver = ArcGestaltEStitchSolver()
    res = solver.solve_task(
        [{"input": [list(r) for r in kx1], "output": [list(r) for r in ky1]},
         {"input": [list(r) for r in kx2], "output": [list(r) for r in ky2]}],
        [{"input": [list(r) for r in kx1]}],
    )
    assert res["solved_train"] is True
    assert res["predictions"][0] == [list(r) for r in ky1]


def test_kernel_and_unified_model_wave10_singular_loop() -> None:
    kern = get_five_organ_kernel()
    inv = kern.organ_inventory()
    assert inv["all_organs_live"] == 75
    assert inv["wave10_singular_loop_parts"] == 1
    assert inv["wave10_excavated_submodules_live"] == 13
    assert inv["wave10_operator_collapse"] == "75 -> 3 -> 1 (-98.67%)"

    cli_ops = scan_cli_help_operators("git")
    assert isinstance(cli_ops, list)

    sloop = get_singular_instant_jit_loop()
    assert sloop.jit_operators()

    model = open_model()
    org_res = model.invoke_frontier_organ("w10_singular_instant_jit_epistemic_loop", {})
    assert org_res["status"] == "OK"
    assert org_res["active_parts"] == 1
    assert org_res["solved"] is True
    assert org_res["babble_transferred"] >= 1
    assert org_res["model_calls"] == 0


def test_wave11_zero_static_templates_two_decoy_soundness_and_smyth_loops() -> None:
    sloop = get_singular_instant_jit_loop()
    linv = sloop.loop_inventory()
    assert linv["active_parts"] == 1
    assert linv["internal_domain_subloops"] == 1
    assert linv["static_task_templates"] == 0
    for op in scan_jit_python_operators():
        assert op.provenance != "composite_template"

    # 2-Decoy boundary soundness admits total functions and rejects index-fragile overfits
    assert verify_two_decoy_boundary_soundness(lambda xs: sorted(xs), ["xs"], [(([3, 1, 2],), [1, 2, 3])]) is True
    assert verify_two_decoy_boundary_soundness(lambda xs: [xs[1], xs[2], xs[0]], ["xs"], [(([3, 1, 2],), [1, 2, 3])]) is False

    # Smyth bidirectional stateful loops: prime factorization, binary string filter, product tuple
    pf_hits = synthesize_smyth_bidirectional_stateful_loops(["n"], [((12,), [2, 2, 3]), ((15,), [3, 5])])
    assert any("trial_division_factors" in tag for tag, _ in pf_hits)

    sf_hits = synthesize_smyth_bidirectional_stateful_loops(["s", "c"], [(("hello", "lo"), "he"), (("abcde", "bd"), "ace")])
    assert any("str_filter_exclude_p1" in tag for tag, _ in sf_hits)

    tup_hits = synthesize_smyth_bidirectional_stateful_loops(["xs"], [(([1, 2, 3],), (6, 3)), (([4, 5],), (9, 2))])
    assert any("product_tuple_intro" in tag for tag, _ in tup_hits)

    # Guide-is-a-test-suite extractor (live-verified doctests)
    guide = compile_executable_guide_test_suite('"""Doc.\n>>> math.gcd(12, 18)\n6\n>>> sorted([3, 1, 2])\n[1, 2, 3]\n"""')
    assert len(guide) == 2 and all(g["verified_live"] for g in guide)


def test_wave11_slotted_uir_morphisms_arc_consensus_and_universal_transducer() -> None:
    # 1. Stone-duality bitwise AugAssign flip (`^=` -> `&=`)
    m_lat = extract_babble_equational_morphisms(
        "def f(n):\n    n ^= n - 1\n    return n\n",
        "def f(n):\n    n &= n - 1\n    return n\n",
    )
    assert any(m.family == "UIR_LATTICE_DUAL_FLIP" for m in m_lat)

    # 2. Target-vocab slice lift (`arr` -> `arr[:k]`)
    m_slc = extract_babble_equational_morphisms(
        "def top(arr, k):\n    for x in arr:\n        pass\n",
        "def top(arr, k):\n    for x in arr[:k]:\n        pass\n",
    )
    assert any(m.family == "UIR_TARGET_VOCAB_SLICE_LIFT" for m in m_slc)

    # 3. Scope-slot local tuple swap (`return [b, a]` -> `return [a, b]`)
    m_swp = extract_babble_equational_morphisms(
        "def step(x):\n    a, b = x\n    return [b, a]\n",
        "def step(x):\n    a, b = x\n    return [a, b]\n",
    )
    assert any(m.family == "UIR_SCOPE_SLOT_SUBST" for m in m_swp)
    swp_app = compile_babble_applicator(next(m for m in m_swp if m.family == "UIR_SCOPE_SLOT_SUBST"))
    swp_cands = swp_app("def rpn(stk):\n    u = stk.pop()\n    v = stk.pop()\n    return u - v\n", 6)
    assert any("v - u" in c for c in swp_cands)

    # 4. ARC D4/C4 rotational consensus + contextual object decision tree + legend projector
    cx1 = to_grid([[1, 0, 1], [0, 3, 0], [1, 0, 0]])
    cy1 = to_grid([[1, 0, 1], [0, 3, 0], [1, 0, 1]])
    cx2 = to_grid([[0, 4, 0], [4, 5, 4], [0, 0, 0]])
    cy2 = to_grid([[0, 4, 0], [4, 5, 4], [0, 4, 0]])
    fn_c4 = induce_d4_c4_orbit_consensus([(cx1, cy1), (cx2, cy2)])
    assert fn_c4 is not None and fn_c4(cx1) == cy1 and fn_c4(cx2) == cy2

    tx1 = to_grid([[1, 1, 0, 1], [1, 1, 0, 0]])
    ty1 = to_grid([[8, 8, 0, 2], [8, 8, 0, 0]])
    tx2 = to_grid([[1, 0, 1, 1], [0, 0, 1, 1]])
    ty2 = to_grid([[2, 0, 8, 8], [0, 0, 8, 8]])
    fn_tree = induce_contextual_object_decision_tree([(tx1, ty1), (tx2, ty2)])
    assert fn_tree is not None and fn_tree(tx1) == ty1 and fn_tree(tx2) == ty2

    lx1 = to_grid([[1, 7, 0, 1, 0], [2, 9, 0, 0, 2]])
    ly1 = to_grid([[7, 0], [0, 9]])
    lx2 = to_grid([[3, 4, 0, 0, 3], [5, 6, 0, 5, 0]])
    ly2 = to_grid([[0, 4], [6, 0]])
    fn_leg = induce_in_grid_legend_scene_projector([(lx1, ly1), (lx2, ly2)])
    assert fn_leg is not None and fn_leg(lx1) == ly1 and fn_leg(lx2) == ly2

    # 5. Unified model organ w11_zero_template_instant_jit_universal_transducer
    model = open_model()
    w11_res = model.invoke_frontier_organ("w11_zero_template_instant_jit_universal_transducer", {})
    assert w11_res["status"] == "OK"
    assert w11_res["active_parts"] == 1
    assert w11_res["internal_domain_subloops"] == 1
    assert w11_res["static_task_templates"] == 0
    assert w11_res["wave11_excavated_submodules_live"] == 11
    assert w11_res["all_organs_live"] == 75
    assert w11_res["solved"] is True
    assert w11_res["babble_transferred"] >= 1
    assert w11_res["model_calls"] == 0

