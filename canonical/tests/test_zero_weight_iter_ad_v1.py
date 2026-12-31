#!/usr/bin/env python3
"""Iter AD verification suite (`Zero-Weight Futamura Flywheel` Slices 1-3, `0` weights)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_iter_ad_spec_compositional_and_donor_anti_unification() -> None:
    core = UnifiedZeroWeightCoreV1()
    with tempfile.TemporaryDirectory() as td:
        ws = Path(td)
        # 1. Exact OE spec previously returning NOT_APPLICABLE on open-ended spec
        spec_oe = (
            "Implement `def clamp_total(x, lo, hi)` in `clamp.py`. "
            "Examples: clamp_total(5, 0, 10) == 5; clamp_total(-3, 0, 10) == 0; clamp_total(15, 0, 10) == 10"
        )
        r1 = core.synthesize_from_spec_unified(ws, spec_oe)
        assert r1["status"] == "VERIFIED", r1
        assert r1["weights"] == 0
        assert (ws / "clamp.py").is_file()

        # 2. AST donor anti-unification + parameter/constant rebinding
        (ws / "donors.py").write_text(
            "def apply_weighted_bonus(score, cap):\n"
            "    if score > cap:\n"
            "        return cap * 2\n"
            "    return score + 10\n",
            encoding="utf-8",
        )
        core.world_kb.index_ast_donor_corpus([ws])
        spec_donor = (
            "Implement `def scale_penalty(val, limit)` using apply_weighted_bonus donor logic in `penalty.py`. "
            "Examples: scale_penalty(12, 10) == 20; scale_penalty(4, 10) == 14; scale_penalty(11, 5) == 10"
        )
        r2 = core.synthesize_from_spec_compositional(ws, spec_donor)
        assert r2["status"] == "VERIFIED", r2
        assert r2["weights"] == 0


def test_iter_ad_swe_flywheel_and_repo_acceptance() -> None:
    core = UnifiedZeroWeightCoreV1()
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "math_bug.py").write_text("def mul_plus_one(a, b):\n    return a + b + 1\n", encoding="utf-8")
        (p / "test_math_bug.py").write_text(
            "from math_bug import mul_plus_one\n\ndef test_m():\n    assert mul_plus_one(3, 4) == 13\n",
            encoding="utf-8",
        )
        meas = core.measure_repo_acceptance({}, p)
        assert meas["status"] == "PASS__CONTENT_ADDRESSED_REPOSITORY_MEASUREMENT"
        assert meas["weights"] == 0

        swe = core.solve_swe_with_flywheel(
            p,
            "mul_plus_one returns wrong sum instead of product plus one",
            ["test_math_bug.py"],
            episode_id="ep_ad_swe",
            apply=False,
        )
        assert swe["status"] == "repaired", swe
        assert swe["flywheel"]["repograph_nodes"] > 0
        assert len(swe["flywheel"]["harvested_laws"]) >= 1
        assert swe.get("steplearn_hypothesis") is not None


def test_iter_ad_steplearn_three_tier_and_zero_mem_ppr() -> None:
    core = UnifiedZeroWeightCoreV1()
    kb = core.world_kb
    kb.steplearn_clear_episode("ep_sl_test")
    h1 = kb.steplearn_record_runtime("ep_sl_test", "click save", "non_ax_widget", "grounded")
    assert h1["tier"] == "runtime+candidate"
    # Prequential prospective validation on DISTINCT future episodes (same episode skipped!)
    v_same = kb.steplearn_validate_prospective("ep_sl_test", h1["hypothesis_id"], "grounded")
    assert v_same.get("skipped") == "same_or_duplicate_episode", v_same
    v_ok1 = kb.steplearn_validate_prospective("ep_sl_future_1", h1["hypothesis_id"], "grounded", min_support=2)
    assert v_ok1["support"] == 1
    v_ok2 = kb.steplearn_validate_prospective("ep_sl_future_2", h1["hypothesis_id"], "grounded", min_support=2)
    assert v_ok2["tier"] == "verified", v_ok2
    h2 = kb.steplearn_record_runtime("ep_sl_test2", "click cancel", "non_ax_widget", "grounded")
    v_bad = kb.steplearn_validate_prospective("ep_sl_future_3", h2["hypothesis_id"], "ungrounded_timeout")
    assert v_bad["contradictions"] == 1 and v_bad["tier"] == "demoted", v_bad

    # Multi-hop Zero-Mem PPR + external JIT knowledge pack
    with tempfile.TemporaryDirectory() as td:
        pack_p = Path(td) / "hle_physics.jsonl"
        pack_p.write_text(
            json.dumps({
                "domain": "physics",
                "title": "Rest Mass Energy",
                "body": "The unified atomic mass unit equals 931.494 MeV per c squared.",
                "tags": ["nuclear", "physics"],
            }) + "\n",
            encoding="utf-8",
        )
        qa = core.solve_knowledge_query_ppr_jit(
            "What is the atomic mass unit in MeV?",
            extra_packs=[pack_p],
            extra_docs=[
                {"id": "bridge", "title": "Isotope Binding", "text": "Nuclear binding energy uses MeV units derived from atomic mass defects."}
            ],
            limit=3,
        )
        assert qa["mounted_external_records"] >= 1
        assert qa.get("ppr_backend") == "cpp17_ppr", qa
        assert len(qa["ppr_hits"]) >= 1
        assert "931.494" in qa["ppr_hits"][0]["text"] or "931.494" in str(qa["fts_hits"])


def test_iter_ad_non_ax_cua_and_coact1() -> None:
    core = UnifiedZeroWeightCoreV1()
    canvas = [
        [".", ".", ".", ".", ".", ".", ".", "."],
        [".", "B", "B", ".", ".", "R", "R", "."],
        [".", "B", "B", ".", ".", "R", "R", "."],
        [".", ".", ".", ".", ".", ".", ".", "."],
    ]
    atlas = {"save_btn": [["B", "B"], ["B", "B"]], "close_btn": [["R", "R"], ["R", "R"]]}
    g = core.ground_ui_hybrid("click close_btn", a11y_nodes=(), canvas_2d=canvas, icon_atlas=atlas)
    assert g["grounded"] and g["target"]["icon"] == "close_btn", g
    assert g["target"]["x"] > 4.0

    c1 = core.execute_cua_coact_steplearn("mkdir -p out && python3 -m pytest", [])
    assert c1["ok"] and c1["mode"] == "coact_code_first" and c1["executed"] >= 2, c1

    c2 = core.execute_cua_coact_steplearn(
        "click save_btn",
        [{"instruction": "click save_btn"}],
        a11y_nodes_seq=[[]],
        canvas_seq=[canvas],
        atlas=atlas,
        episode_id="ep_cua_gui",
    )
    assert c2["ok"] and c2["steps"][0]["grounded"] and c2["steps"][0]["target"]["icon"] == "save_btn"


def test_iter_ad_cpp_arc_family_ar_and_harbor_reconciled() -> None:
    core = UnifiedZeroWeightCoreV1()
    hs = core.run_harbor_science_agent()
    assert hs["status"] == "READY" and hs["weights"] == 0

    # Family AR1 synthetic compositional relational task (erase unique-shape component)
    tr = [
        {
            "input": [
                [1, 1, 0, 2, 2, 0],
                [1, 1, 0, 2, 0, 0],
                [0, 0, 0, 0, 0, 0],
                [3, 3, 0, 0, 0, 0],
                [3, 3, 0, 0, 0, 0],
            ],
            "output": [
                [1, 1, 0, 0, 0, 0],
                [1, 1, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0],
                [3, 3, 0, 0, 0, 0],
                [3, 3, 0, 0, 0, 0],
            ],
        },
        {
            "input": [
                [0, 4, 4, 0, 0, 0],
                [0, 4, 4, 0, 5, 5],
                [0, 0, 0, 0, 5, 0],
                [0, 6, 6, 0, 5, 5],
                [0, 6, 6, 0, 0, 0],
            ],
            "output": [
                [0, 4, 4, 0, 0, 0],
                [0, 4, 4, 0, 0, 0],
                [0, 0, 0, 0, 0, 0],
                [0, 6, 6, 0, 0, 0],
                [0, 6, 6, 0, 0, 0],
            ],
        },
        {
            "input": [
                [7, 7, 0, 8, 8, 0],
                [7, 7, 0, 8, 8, 0],
                [0, 0, 0, 0, 0, 0],
                [0, 9, 9, 9, 0, 0],
                [0, 0, 0, 0, 0, 0],
            ],
            "output": [
                [7, 7, 0, 8, 8, 0],
                [7, 7, 0, 8, 8, 0],
                [0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0, 0],
            ],
        },
    ]
    te_in = [
        [
            [2, 2, 0, 0, 0, 0],
            [2, 2, 0, 4, 0, 0],
            [0, 0, 0, 4, 4, 4],
            [0, 5, 5, 0, 0, 0],
            [0, 5, 5, 0, 0, 0],
        ]
    ]
    te_expected = [
        [2, 2, 0, 0, 0, 0],
        [2, 2, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 5, 5, 0, 0, 0],
        [0, 5, 5, 0, 0, 0],
    ]
    res = solve_arc_task_cpp(tr, te_in, budget_ms=40)
    assert res["solved_train"] and res["predictions"][0] == te_expected, res

    # Plan C additions: C++17 Zero-Mem PPR backend, C++17 Plotkin anti-unification, C stack audit, O(1) ARC-3 probing, E-Stitch rule learning
    lgg = core.plotkin_anti_unify_ir(
        "If(Gt(score,cap),Return(Mult(cap,Const:2)),Return(Add(score,Const:10)))",
        "If(Gt(val,limit),Return(Mult(limit,Const:2)),Return(Add(val,Const:10)))",
    )
    assert lgg["backend"] == "cpp17_egraph" and lgg["nodes_saved"] >= 10, lgg

    c_safe = core.audit_c_stack_bounds("int f(int n){ char buf[256]; return buf[0]; }")
    assert c_safe.get("ok") is True and c_safe["max_frame_bytes"] <= 4096 and c_safe["weights"] == 0, c_safe

    # O(1) active dynamics probing on a 2-entity interactive grid (no oracle used)
    state = {"r": 1, "c": 1}
    def _step(act: str):
        if act == "right": state["c"] += 1
        elif act == "down": state["r"] += 1
        elif act == "left": state["c"] -= 1
        elif act == "up": state["r"] -= 1
        g = [[0]*5 for _ in range(5)]
        g[4][4] = 3  # goal entity
        g[state["r"]][state["c"]] = 2  # agent entity
        return g
    g0 = [[0]*5 for _ in range(5)]
    g0[4][4] = 3
    g0[1][1] = 2
    pr = core.probe_arc3_dynamics_o1(_step, g0, actions=("right", "down", "left", "up"))
    assert pr["probes"] == 4 and pr["noop_pairs_skipped"] == 0
    assert pr["action_effects"]["right"]["entity_deltas"][2] == (0.0, 1.0)
    assert pr["action_effects"]["down"]["entity_deltas"][2] == (1.0, 0.0)

    # arcpilot strict (grid_sig, action) loop-avoidance skips repeated no-op pairs on stationary grids
    pr_noop = core.probe_arc3_dynamics_o1(lambda _a: g0, g0, actions=("up", "up", "down", "up"))
    assert pr_noop["probes"] == 2 and pr_noop["noop_pairs_skipped"] == 2, pr_noop

    # C++17 E-Stitch batch AST collapse inside compress_and_collapse_ast_library
    col = core.compress_and_collapse_ast_library([
        "def f1(a, b):\n    if a > 0:\n        return (a * 2) + b\n    return 0\n",
        "def f2(x, y):\n    if x > 0:\n        return (x * 2) + y\n    return 0\n",
    ])
    assert col["collapse_ratio"] > 1.0 and col.get("cpp_estitch") is not None, col

    # Rattle-inspired requires/ensures skill contract admission + ArcPilotController loop-free probing
    adm = core.admit_verified_skill_contract(
        "double_plus",
        "Add(Mult(?h0,Const:2),?h1)",
        [((3, 1), 7), ((5, 2), 12)],
        lambda xy: xy[0] * 2 + xy[1],
        requires_desc="2-int tuple",
    )
    assert adm["admitted"] is True and adm["weights"] == 0, adm
    rej = core.admit_verified_skill_contract("bad", "Add(?h0,?h1)", [((3, 1), 7)], lambda xy: xy[0] + xy[1])
    assert rej["admitted"] is False and rej["reason"] == "WITNESS_MISMATCH", rej

    ctrl = core.create_arcpilot_controller(("right", "down", "left", "up"), total_budget=20, tail_reserve=4)
    p_sel = ctrl.select_action(g0, goal_pos=(4.0, 4.0), agent_color=2)
    assert p_sel["phase"] == "probe", p_sel
    g1 = _step(p_sel["action"])
    obs = ctrl.observe(g0, p_sel["action"], g1, agent_color=2)
    assert obs["changed"] is True and obs["hypothesis"]["consistent_hits"] == 1, obs

    # Plan Iter 2: ArcPilotController full live episode execution (probe -> confirm -> exploit)
    ep_state = {"r": 0, "c": 0}
    def _ep_step(act: str):
        if act == "right" and ep_state["c"] < 3: ep_state["c"] += 1
        elif act == "down" and ep_state["r"] < 3: ep_state["r"] += 1
        elif act == "left" and ep_state["c"] > 0: ep_state["c"] -= 1
        elif act == "up" and ep_state["r"] > 0: ep_state["r"] -= 1
        g = [[0]*4 for _ in range(4)]
        g[3][3] = 3
        g[ep_state["r"]][ep_state["c"]] = 2
        return g, (ep_state["r"] == 3 and ep_state["c"] == 3)
    ep_g0 = [[0]*4 for _ in range(4)]
    ep_g0[0][0] = 2
    ep_g0[3][3] = 3
    ctrl2 = core.create_arcpilot_controller(("right", "down", "left", "up"), total_budget=24, tail_reserve=4)
    ep_res = ctrl2.run_episode(_ep_step, ep_g0, goal_pos=(3.0, 3.0), agent_color=2, success_fn=lambda g: g[3][3] == 2)
    assert ep_res["solved"] is True and ep_res["weights"] == 0, ep_res

    # Plan Iter 2: Auto-contract verification & consolidation (never spoofs OIDC)
    cv = core.consolidate_verified_contracts(max_probe=12)
    assert cv["total_adapters_indexed"] >= 1000 and cv["oidc_admitted"] == 0 and cv["weights"] == 0, cv
    assert cv["contract_verified"] >= 1, cv

    # Plan Iter 2: Streaming JIT knowledge compiler -> SQLite FTS5 + C++17 PPR
    jit_k = core.compile_jit_knowledge_stream([
        {"kind": "stdlib_modules", "modules": ["heapq", "bisect"]},
        {"kind": "cli_help", "commands": [[sys.executable, "--help"]]},
    ], max_docs_per_source=16)
    assert jit_k["compiled_docs"] >= 2 and jit_k["weights"] == 0, jit_k
    ppr_q = core.solve_knowledge_query_ppr_jit("Which module implements priority queue heap algorithm heapq?", limit=3)
    assert ppr_q.get("ppr_backend") == "cpp17_ppr" and len(ppr_q.get("ppr_hits", [])) >= 1, ppr_q

    # Plan Iter 2: Runtime-witness frame CEGIS SWE repair
    with tempfile.TemporaryDirectory() as td_cegis:
        ws_c = Path(td_cegis)
        (ws_c / "calc_cegis.py").write_text(
            "def weighted_span(x, y):\n"
            "    return x + y\n",
            encoding="utf-8",
        )
        (ws_c / "test_calc_cegis.py").write_text(
            "from calc_cegis import weighted_span\n\n"
            "def test_span():\n"
            "    assert weighted_span(2, 5) == 11\n"
            "    assert weighted_span(3, 4) == 13\n"
            "    assert weighted_span(1, 7) == 10\n",
            encoding="utf-8",
        )
        rep_c = core.repair_repository(ws_c, ["test_calc_cegis.py"], engine="zero_weight", apply=False)
        assert rep_c["status"] == "repaired", rep_c

    # Iter 3: Streaming workspace AST + stdlib API + CLI JIT compilation (idempotent)
    ws_jit = core.ingest_workspace_and_stdlib_jit(workspace_root=Path(__file__).resolve().parents[2], max_repo_files=40)
    assert ws_jit["compiled_docs"] >= 20 and ws_jit["weights"] == 0, ws_jit
    ws_jit2 = core.ingest_workspace_and_stdlib_jit(workspace_root=Path(__file__).resolve().parents[2], max_repo_files=40)
    assert ws_jit2["cached"] is True, ws_jit2
    ppr_ast = core.solve_knowledge_query_ppr_jit("Which Python stdlib module provides topological sorting graphlib?", limit=3)
    assert ppr_ast.get("ppr_backend") == "cpp17_ppr" and len(ppr_ast.get("ppr_hits", [])) >= 1, ppr_ast

    # Iter 3: Compositional ARC-1/2 multi-stage object-algebra & dynamic separator wall verification
    import json as _json_iter3
    for arc_path in (
        "/tmp/arc-agi/data/evaluation/00576224.json",
        "/tmp/arc-agi/data/evaluation/009d5c81.json",
        "/tmp/arc-agi/data/evaluation/09c534e7.json",
        "/tmp/arc-agi-2/data/evaluation/13e47133.json",
    ):
        ap = Path(arc_path)
        if ap.is_file():
            td = _json_iter3.loads(ap.read_text(encoding="utf-8"))
            ar = solve_arc_task_cpp(td["train"], [q["input"] for q in td["test"]], budget_ms=40)
            assert ar.get("solved_train") is True, (arc_path, ar)
            assert all(pred == q["output"] for pred, q in zip(ar["predictions"], td["test"])), arc_path


def test_iter4_demand_jit_sufficiency_and_oe_beam3() -> None:
    core = UnifiedZeroWeightCoreV1()
    # 1. Cold-miss demand-driven stdlib JIT compilation + EverMemOS sufficiency check
    q_imap = core.solve_knowledge_query_ppr_jit("How does imaplib IMAP4_SSL work in Python?", limit=4)
    suf = q_imap.get("sufficiency") or {}
    assert suf.get("sufficient") is True and suf.get("demand_jit_triggered") is True, q_imap
    assert any("imaplib" in f"{h.get('title','')} {h.get('text','')}".lower() for h in q_imap.get("ppr_hits", [])), q_imap

    # 2. Unified cold-miss demand dispatcher + contract-verified invocation (`0` OIDC spoof)
    dem = core.solve_with_demand_jit("prune dead surface audit execution traced callable compiler", max_candidates=4)
    assert dem.get("oidc_admitted") == 0 and dem.get("weights") == 0, dem
    assert len(dem.get("matched_adapters", [])) >= 1, dem
    assert (dem.get("knowledge") or {}).get("ppr_backend") == "cpp17_ppr", dem

    # 3. Synthetic 0a1d4ef5-class Solid-Object Spatial Lattice Reduce (with background noise)
    def _make_rect_grid(blocks, noise=()):
        g = [[0] * 16 for _ in range(16)]
        for r, c in noise:
            g[r][c] = 9
        for col, r0, r1, c0, c1 in blocks:
            for r in range(r0, r1 + 1):
                for c in range(c0, c1 + 1):
                    g[r][c] = col
        return g

    tr_lattice = [
        {
            "input": _make_rect_grid([(2, 1, 3, 1, 3), (4, 1, 3, 9, 12), (6, 9, 12, 1, 4), (7, 9, 12, 9, 12)], noise=[(0, 7), (6, 6)]),
            "output": [[2, 4], [6, 7]],
        },
        {
            "input": _make_rect_grid([(3, 2, 4, 2, 5), (5, 2, 4, 10, 13), (8, 8, 11, 2, 5), (1, 8, 11, 10, 13)], noise=[(15, 0), (5, 8)]),
            "output": [[3, 5], [8, 1]],
        },
    ]
    te_lattice = _make_rect_grid([(7, 1, 3, 2, 4), (2, 1, 3, 10, 12), (4, 9, 12, 2, 4), (3, 9, 12, 10, 12)], noise=[(0, 0), (7, 7)])
    res_lat = solve_arc_task_cpp(tr_lattice, [te_lattice], budget_ms=40)
    assert res_lat.get("solved_train") is True and res_lat["predictions"] == [[[7, 2], [4, 3]]], res_lat

    # 4. Synthetic Depth-3 Compositional OE Beam (`crop_nonbg` -> `fliph` -> `mirror_v_concat`)
    def _d3_ref(g):
        # crop_nonbg -> fliph -> [g ; flipV(g)]
        coords = [(r, c) for r in range(len(g)) for c in range(len(g[0])) if g[r][c] != 0]
        r0, r1 = min(r for r, _ in coords), max(r for r, _ in coords)
        c0, c1 = min(c for _, c in coords), max(c for _, c in coords)
        sub = [row[c0 : c1 + 1][::-1] for row in g[r0 : r1 + 1]]
        return sub + sub[::-1]

    g_a = [[0]*6 for _ in range(6)]
    g_a[1][2], g_a[1][3], g_a[2][2] = 3, 4, 5
    g_b = [[0]*6 for _ in range(6)]
    g_b[2][1], g_b[2][2], g_b[3][1], g_b[3][3] = 7, 8, 1, 2
    g_t = [[0]*6 for _ in range(6)]
    g_t[0][4], g_t[1][3], g_t[1][4] = 6, 9, 2
    res_d3 = solve_arc_task_cpp(
        [{"input": g_a, "output": _d3_ref(g_a)}, {"input": g_b, "output": _d3_ref(g_b)}],
        [g_t],
        budget_ms=40,
    )
    assert res_d3.get("solved_train") is True and res_d3["predictions"] == [_d3_ref(g_t)], res_d3


def test_ultimate_unified_witness_cegis_and_l0_l1_l2_jit() -> None:
    core = UnifiedZeroWeightCoreV1()

    # 1. Deep Class.Method Demand-JIT (`TarFile.extractall` + L0/L1/L2 + EverOS pruning)
    dem_tar = core.solve_with_demand_jit("How does tarfile TarFile extractall work in Python?", max_candidates=4)
    kb_tar = dem_tar.get("knowledge") or {}
    assert (kb_tar.get("sufficiency") or {}).get("sufficient") is True, dem_tar
    assert (kb_tar.get("ppr_hits") or [{}])[0].get("l0_abstract"), dem_tar
    assert (kb_tar.get("ppr_hits") or [{}])[0].get("l1_overview"), dem_tar
    assert any("extractall" in str(h.get("text", "")).lower() for h in kb_tar.get("ppr_hits", [])), dem_tar
    prn = core.world_kb.zero_mem_prune_redundant(max_docs=2500)
    assert prn["weights"] == 0 and prn["remaining"] >= 1, prn

    # 2. Formal Prose-to-IR deterministic evaluator (`0` weights, exact)
    assert core.solve_knowledge_query_ppr_jit("What is 2^100 mod 97?")["science_solved"]["exact_int"] == 16
    assert core.solve_knowledge_query_ppr_jit("Compute 10 choose 4")["science_solved"]["exact_int"] == 210
    assert abs(core.solve_knowledge_query_ppr_jit("Solve 3*x - 7 = 14")["science_solved"]["value"] - 7.0) < 1e-9
    sys2 = core.solve_knowledge_query_ppr_jit("2*x + 3*y = 12, x - y = 1")
    assert (sys2.get("science_solved") or {}).get("value") == {"x": 3, "y": 2} and (sys2.get("sufficiency") or {}).get("sufficient") is True, sys2
    from fractions import Fraction as _Frac_ad
    assert core.solve_math(r"Evaluate \frac{2}{3} + \frac{5}{6}") == _Frac_ad(3, 2)

    # 3. Multi-hunk unittest.TestCase + setup-variable concolic witness CEGIS (`<2s`) + bare C gcc bounds repair
    with tempfile.TemporaryDirectory() as td_mh:
        rmh = Path(td_mh)
        (rmh / "pricing.py").write_text("def line_total(price, qty):\n    return price + qty\n", encoding="utf-8")
        (rmh / "discount.py").write_text("def clamp_pct(x, hi):\n    return x\n", encoding="utf-8")
        (rmh / "test_order.py").write_text(
            "import unittest\nfrom pricing import line_total\nfrom discount import clamp_pct\n\n"
            "class TestOrder(unittest.TestCase):\n    def test_order(self):\n"
            "        p, q = 12, 5\n        self.assertEqual(line_total(p, q), 60)\n"
            "        self.assertEqual(line_total(3, 4), 12)\n"
            "        self.assertEqual(clamp_pct(150, 100), 100)\n"
            "        self.assertEqual(clamp_pct(-5, 100), 0)\n"
            "        self.assertEqual(clamp_pct(40, 100), 40)\n",
            encoding="utf-8",
        )
        rep = core.repair_repository(rmh, ["test_order.py"], engine="zero_weight", apply=False)
        assert rep.get("status") == "repaired", rep
        assert set((rep.get("patched_files") or {}).keys()) == {"pricing.py", "discount.py"}, rep
        rep_u = core.solve_repo_unified(rmh, "fix line_total and clamp_pct", apply_patch=False)
        assert rep_u.get("repaired") is True and float(rep_u.get("elapsed_ms", 99999)) < 3000.0, rep_u

    import shutil as _sh_ad
    if _sh_ad.which("gcc"):
        c_rep = core.solve_repo_unified(
            {
                "bounds.c": "int get_elem(const int *a, int n, int i) {\n    return a[i];\n}\n",
                "test_bounds.c": "#include <assert.h>\nint get_elem(const int *a, int n, int i);\nint main(void){ int a[3]={7,8,9}; assert(get_elem(a,3,1)==8); assert(get_elem(a,3,5)==-1); assert(get_elem(a,3,-1)==-1); return 0; }\n",
            },
            "fix out of bounds array read",
            apply_patch=False,
        )
        assert c_rep.get("repaired") is True and c_rep.get("engine") == "bare_c_gcc", c_rep

    # 4. C++17 Family 54 Cardinal 3x3 Diff LUT + Family 56 Waterfall (`0` FP)
    def _ca_ref(g):
        H, W = len(g), len(g[0])
        out = [row[:] for row in g]
        for r in range(H):
            for c in range(W):
                if g[r][c] == 0:
                    up = g[r - 1][c] if r > 0 else 0
                    dn = g[r + 1][c] if r + 1 < H else 0
                    if up == 2 and dn == 2:
                        out[r][c] = 5
        return out

    c1 = [[0,2,0,0,0],[0,0,0,2,0],[0,2,0,0,0],[0,0,0,2,0],[0,0,0,0,0]]
    c2 = [[0,0,2,0,0],[2,0,0,0,0],[0,0,2,0,0],[2,0,0,0,0],[0,0,0,0,0]]
    ct = [[0,0,0,2,0],[0,2,0,0,0],[0,0,0,2,0],[0,2,0,0,0],[0,0,0,0,0]]
    res_ca = solve_arc_task_cpp([{"input": c1, "output": _ca_ref(c1)}, {"input": c2, "output": _ca_ref(c2)}], [ct], budget_ms=40)
    assert res_ca.get("solved_train") is True and res_ca["predictions"] == [_ca_ref(ct)], res_ca

    wf1_i = [[0,2,0,0],[0,0,0,0],[0,0,3,0],[0,0,0,0]]
    wf1_o = [[0,2,0,0],[0,2,0,0],[0,2,3,0],[0,2,3,0]]
    wf2_i = [[4,0,0,0],[0,0,5,0],[0,0,0,0],[0,0,0,0]]
    wf2_o = [[4,0,0,0],[4,0,5,0],[4,0,5,0],[4,0,5,0]]
    wft_i = [[0,0,6,0],[0,0,0,0],[7,0,0,0],[0,0,0,0]]
    wft_o = [[0,0,6,0],[0,0,6,0],[7,0,6,0],[7,0,6,0]]
    res_wf = solve_arc_task_cpp([{"input": wf1_i, "output": wf1_o}, {"input": wf2_i, "output": wf2_o}], [wft_i], budget_ms=40)
    assert res_wf.get("solved_train") is True and res_wf["predictions"] == [wft_o], res_wf

    # 5. Live C++17 (`g++`) repair via both solve_repo_unified & solve_universal + exact formal IR STEM queries
    if _sh_ad.which("g++"):
        cpp_repo = {
            "clamp.cpp": "int clamp(int x, int lo, int hi) {\n    return x < lo ? lo : x;\n}\n",
            "test_clamp.cpp": "#include <cassert>\nint clamp(int x, int lo, int hi);\nint main() {\n    assert(clamp(-5, 0, 10) == 0);\n    assert(clamp(5, 0, 10) == 5);\n    assert(clamp(20, 0, 10) == 10);\n    return 0;\n}\n",
        }
        cpp_rep = core.solve_repo_unified(cpp_repo, "fix clamp", apply_patch=False)
        assert cpp_rep.get("repaired") is True and cpp_rep.get("engine") == "bare_cpp_gxx", cpp_rep
        cpp_u = core.solve_universal({"kind": "swe", "files": cpp_repo, "goal": "fix clamp"})
        assert cpp_u.get("repaired") is True and cpp_u.get("status") == "solved" and cpp_u.get("weights") == 0, cpp_u

    assert str(core.solve_universal({"kind": "math", "math_prose": r"Evaluate \sum_{k=1}^{10} k^2"}).get("answer")) == "385"
    _ph_r = core.solve_universal({"kind": "knowledge", "query": "What is the pH of a buffer with pKa = 4.76 and [A-]/[HA] = 10?"})
    assert _ph_r.get("status") == "answered" and abs(float(_ph_r["answer"]) - 5.76) < 1e-6, _ph_r
    _car_r = core.solve_universal({"kind": "knowledge", "query": "What is the Carnot efficiency when T_h = 600 K and T_c = 300 K?"})
    assert _car_r.get("status") == "answered" and abs(float(_car_r["answer"]) - 0.5) < 1e-6, _car_r
    _ent_r = core.solve_universal({"kind": "knowledge", "query": "What is the Shannon entropy of a fair 4-sided die in bits?"})
    assert _ent_r.get("status") == "answered" and int(_ent_r["answer"]) == 2, _ent_r

    # 6. C++17 Family 58 Non-BG Band Block Summary (`0` FP)
    bs1_i = [[0,0,0,0,0],[0,2,2,0,3],[0,2,2,0,3],[0,0,0,0,0],[0,4,0,0,5]]
    bs1_o = [[2,3],[4,5]]
    bs2_i = [[0,6,0,7,7],[0,0,0,0,0],[0,8,0,9,0]]
    bs2_o = [[6,7],[8,9]]
    bst_i = [[0,0,0,0,0,0],[0,1,0,0,2,2],[0,0,0,0,0,0],[0,3,3,0,4,0]]
    bst_o = [[1,2],[3,4]]
    res_bs = solve_arc_task_cpp([{"input": bs1_i, "output": bs1_o}, {"input": bs2_i, "output": bs2_o}], [bst_i], budget_ms=40)
    assert res_bs.get("solved_train") is True and res_bs["predictions"] == [bst_o], res_bs


if __name__ == "__main__":
    test_iter_ad_spec_compositional_and_donor_anti_unification()
    test_iter_ad_swe_flywheel_and_repo_acceptance()
    test_iter_ad_steplearn_three_tier_and_zero_mem_ppr()
    test_iter_ad_non_ax_cua_and_coact1()
    test_iter_ad_cpp_arc_family_ar_and_harbor_reconciled()
    test_iter4_demand_jit_sufficiency_and_oe_beam3()
    test_ultimate_unified_witness_cegis_and_l0_l1_l2_jit()
    print("ITER_AD_ALL_PASS")
