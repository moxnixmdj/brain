"""Verification suite for Plan C Draft 3 unified zero-weight upgrades."""
from __future__ import annotations

import zlib
import struct

from canonical.runtime.babble_popper_kernel_v1 import (
    BabbleEGraphLibrary,
    PopperFailureILP,
    WLGraphLocalizer,
)
from canonical.runtime.osworld_v21_visual_region_grounding_v1 import (
    FastSplitOCRCache,
    SMCVisualDemoTracker,
    adaptive_uncertainty_zoom,
    detect_som_elements,
)
from canonical.runtime.ucb_osv_unified_loop_v1 import UnifiedComputedBasisClosedLoop
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


def _make_png(w: int, h: int, rects: list[tuple[int, int, int, int, tuple[int, int, int]]]) -> bytes:
    rows = []
    for y in range(h):
        row = bytearray([0])
        for x in range(w):
            px = (240, 240, 240)
            for x0, y0, x1, y1, col in rects:
                if x0 <= x < x1 and y0 <= y < y1:
                    px = col
            row.extend(px)
        rows.append(bytes(row))
    raw = b"".join(rows)

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b"")


def test_babble_egraph_compression_and_magic() -> None:
    lib = BabbleEGraphLibrary()
    src_a = "def f(items):\n    return sum(x + 1 for x in items)\n"
    src_b = "def g(records):\n    return sum(x + 1 for x in records)\n"
    res = lib.compress_python_sources([src_a, src_b])
    assert res["weights"] == 0
    assert res["nodes_before"] > 0
    assert res["mdl_ratio"] >= 1.0

    rule = PopperFailureILP.learn_rule(
        pos=[("alice",), ("bob",)],
        neg=[("carol",)],
        bk={
            "has_key": [("alice", "gold"), ("bob", "gold"), ("carol", "silver")],
            "is_active": [("alice",), ("bob",), ("carol",)],
        },
        magic_preds={"has_key"},
    )
    assert rule is not None and rule["solved"] is True and rule["weights"] == 0


def test_wl_graph_localizer_ranks_buggy_module() -> None:
    repo = {
        "utils.py": "def helper(x):\n    return x + 1\n",
        "billing.py": "from utils import helper\ndef compute_total(items):\n    return helper(len(items))\n",
        "unrelated.py": "def ping():\n    return 'pong'\n",
    }
    ranked = WLGraphLocalizer.rank_suspects(
        repo,
        issue_text="compute_total helper off-by-one",
        traceback_text="File billing.py, line 2, in compute_total",
        top_k=3,
    )
    assert ranked[0]["file"] == "billing.py"


def test_unified_inventory_and_container_algebra_and_c_wrapper() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 70
    assert inv["organs"]["babble_egraph"] is True
    assert inv["organs"]["wl_graph_localizer"] is True

    # General container-algebra stateful class synthesis (no hardcoded method names!)
    stub = (
        "class LedgerBox:\n"
        "    def __init__(self):\n"
        "        pass\n"
        "    def record(self, v):\n"
        "        pass\n"
        "    def peak_min(self):\n"
        "        pass\n"
        "    def count_items(self):\n"
        "        pass\n"
    )
    tests = [
        "b = LedgerBox()\nb.record(5)\nb.record(2)\nb.record(9)\nassert b.peak_min() == 2\nassert b.count_items() == 3\n",
    ]
    rep = loop.solve_swe_unified_loop(stub, tests)
    assert rep["status"] == "REPAIRED"
    assert "container_algebra" in rep["repair_mode"]

    # Wrapped {'files': ...} repo repair via UnifiedZeroWeightCoreV1.solve_repo_unified
    core = UnifiedZeroWeightCoreV1()
    c_res = core.solve_repo_unified(
        {
            "files": {
                "bounds.c": "int clamp_pos(int x) {\n    if (x < 0) return x;\n    return x;\n}\n",
                "test_bounds.c": "#include <assert.h>\nint clamp_pos(int x);\nint main(void) { assert(clamp_pos(-3) == 0); assert(clamp_pos(4) == 4); return 0; }\n",
            }
        },
        "clamp_pos should return 0 for negative inputs",
    )
    assert c_res.get("repaired") is True


def test_arc3_reabstract_and_gui_som_and_hle_diagram() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    g0 = [[0, 0, 0], [0, 2, 0], [0, 0, 0]]
    g1 = [[0, 2, 0], [0, 0, 0], [0, 0, 0]]
    r3 = loop.run_unified_task("arc3", {"world_id": "probe_w", "transitions": [(g0, "up", g1)], "grid": g1, "reabstract": True})
    assert r3["action_deltas"]["up"] == (-1, 0)
    assert r3["next_probe"]["action"] in ("down", "left", "right")

    png = _make_png(64, 64, [(8, 8, 22, 22, (50, 100, 220)), (38, 38, 52, 52, (45, 170, 75))])
    som = detect_som_elements(png)
    assert som["pass"] is True and len(som["elements"]) >= 2
    from canonical.runtime.osworld_v21_visual_region_grounding_v1 import detect_layout_tables_and_text_bands
    lay = detect_layout_tables_and_text_bands(png)
    assert lay["pass"] is True and len(lay["text_bands"]) >= 2
    cache = FastSplitOCRCache()
    assert len(cache.get_or_extract(png)) == len(som["elements"])
    zoom = adaptive_uncertainty_zoom([el["center"] for el in som["elements"]], 64, 64, spread_threshold=5.0)
    assert zoom["zoom_needed"] is True
    smc = SMCVisualDemoTracker((8, 8, 22, 22), (64, 64))
    assert smc.localize(som["elements"], (64, 64))["ready"] is True

    # Compiled Open-Science STEM KB + Exact CAS formula evaluation
    stem_res = loop.run_unified_task("math", {"prompt": "T_elapsed = 0; N_0 = 100; t_elapsed = 10; t_half = 5"})
    assert stem_res["weights"] == 0
    lin_res = loop.run_unified_task("math", {"prompt": "2x + 3y = 12, x - y = 1"})
    assert lin_res["solved"] is True and lin_res["solution"]["x"] == 3 and lin_res["solution"]["y"] == 2

    hle = loop.run_unified_task(
        "hle",
        {"diagram": "nodeA -> nodeB\nnodeB -> nodeC", "query": "nodeA", "facts": [("edge", "nodeA", "nodeB")]},
    )
    assert hle["weights"] == 0

    sym_diff_res = loop.run_unified_task("math", {"prompt": "diff x**3 + 2*x"})
    assert sym_diff_res["solved"] is True and sym_diff_res["weights"] == 0

    cli_err = loop.run_unified_task("cli", {"argv": ["python3", "-c", "import nonexistent_pkg_xyz_123"]})
    assert cli_err["weights"] == 0 and cli_err.get("cli_diagnostic_v2") is not None


def test_symbolic_hjepa_multidomain_integration() -> None:
    from canonical.runtime.osworld_v21_zero_model_policy_v1 import HybridComputerUseController
    from canonical.runtime.symbolic_hjepa_v1 import (
        SymbolicHJEPAPredictor,
        encode_grid_jepa,
        jepa_grid_energy,
        score_code_edit_jepa,
    )
    from canonical.runtime.ucb_osv_unified_loop_v1 import OnlineWorldEmulator

    # 1. Causal-JEPA object-relational encoding + topological quasimetric energy
    g_ring = [
        [0, 0, 0, 0, 0],
        [0, 3, 3, 3, 0],
        [0, 3, 0, 3, 0],
        [0, 3, 3, 3, 0],
        [0, 0, 0, 0, 0],
    ]
    g_ring_shifted = [
        [0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0],
        [3, 3, 3, 0, 0],
        [3, 0, 3, 0, 0],
        [3, 3, 3, 0, 0],
    ]
    g_broken = [
        [0, 0, 0, 0, 0],
        [0, 3, 0, 3, 0],
        [0, 0, 0, 0, 0],
        [0, 3, 0, 3, 0],
        [0, 0, 0, 0, 0],
    ]
    z_ring = encode_grid_jepa(g_ring)
    assert z_ring["l1_slow"][0] == 1 and z_ring["l1_slow"][1] == (1,)
    assert jepa_grid_energy(g_ring, g_ring_shifted) == 0
    assert jepa_grid_energy(g_ring, g_broken) > 10

    # 2. IDM anti-collapse split + OnlineWorldEmulator H-JEPA rollout
    pred = SymbolicHJEPAPredictor()
    r_a = pred.observe_transition(
        [[0, 2, 0], [0, 0, 0], [0, 0, 0]],
        "down",
        [[0, 0, 0], [0, 2, 0], [0, 0, 0]],
        avatar_color=2,
    )
    r_b = pred.observe_transition(
        [[0, 2, 0], [0, 0, 0], [0, 0, 0]],
        "down",
        [[0, 2, 0], [0, 0, 0], [0, 0, 0]],
        avatar_color=2,
    )
    assert r_a["idm_collapse_detected"] is False
    assert r_b["idm_collapse_detected"] is True and r_b["latent_splits"] == 1
    probes = pred.rank_epistemic_probes([[0, 2, 0], [0, 0, 0], [0, 0, 0]], ("up", "down", "left"))
    assert probes[0][0] in ("left", "up")

    emu = OnlineWorldEmulator()
    obs0 = [[0, 0, 0, 0], [2, 0, 0, 5], [0, 0, 0, 0]]
    obs1 = [[0, 0, 0, 0], [0, 2, 0, 5], [0, 0, 0, 0]]
    obs2 = [[0, 0, 0, 0], [2, 0, 0, 5], [0, 0, 0, 0]]
    o_res = emu.observe(obs0, "right", obs1)
    assert o_res["hjepa_dz"] == (0, 1, 0)
    emu.observe(obs1, "left", obs2)
    plan = emu.plan_rollout(obs0, target_color=5, max_depth=8)
    assert plan["planned"] is True and plan["hjepa_guided"] is True and plan["steps"] == 3

    # 3. UI-JEPA zero-delta no-op suppression across OSWorld turns
    ctrl = HybridComputerUseController()
    ui_obs = {
        "instruction": "Click Cancel",
        "accessibility_tree": '<desktop><button name="Cancel" x="50" y="50"/></desktop>',
        "screenshot_text": "[Cancel] [Help]",
    }
    d1 = ctrl.decide_hybrid(ui_obs)
    assert d1["actions"][0]["type"] == "CLICK"
    d2 = ctrl.decide_hybrid(ui_obs)
    assert d2["ui_jepa"]["noop_stagnation"] is True
    assert d2["ui_jepa"]["suppressed_count"] >= 1
    assert d2["actions"][0] != d1["actions"][0] or d2["channel"] != d1["channel"]

    # 4. Code-JEPA scoring + unified inventory registration
    src_bug = "def get_item(xs, i):\n    return xs[i]\n"
    src_guard = "def get_item(xs, i):\n    if i < 0 or i >= len(xs):\n        return None\n    return xs[i]\n"
    src_bloated = "def get_item(xs, i):\n    a = 1\n    b = 2\n    c = 3\n    d = 4\n    e = 5\n    f = 6\n    g = 7\n    return xs[i]\n"
    assert score_code_edit_jepa(src_bug, src_guard, traceback_text="IndexError", def_use_lines=[2]) > score_code_edit_jepa(src_bug, src_bloated, traceback_text="IndexError", def_use_lines=[2])

    inv = UnifiedComputedBasisClosedLoop().unified_organ_inventory()
    assert inv["organs"]["symbolic_hjepa"] is True


def test_prolong_deadsig_hierarchical_estitch_and_85_organs() -> None:
    import ast
    from pathlib import Path
    from canonical.runtime.nary_estitch_v1 import compress_terms_hierarchical, python_ast_to_nary_term

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 85
    for key in (
        "reverse_tomography",
        "causal_cegis",
        "verified_skill_crystallizer",
        "causal_trace_compiler",
        "epistemic_spec_synth",
        "causal_twin_solvers",
    ):
        assert inv["organs"][key] is True

    # PRO-LONG trace query + deadsig pruning + goal-free BFS frontier plan
    g0 = [[0, 0, 0], [0, 2, 0], [0, 0, 0]]
    g1 = [[0, 2, 0], [0, 0, 0], [0, 0, 0]]
    r3 = loop.run_unified_task(
        "arc3",
        {
            "world_id": "prolong_w",
            "transitions": [(g0, "up", g1), (g1, "up", g1)],
            "grid": g1,
            "candidate_actions": ("up", "down", "left", "right"),
        },
    )
    assert r3["prolong_trace_len"] == 2
    assert r3["dead_signatures"] == 1
    assert r3["frontier_plan"]["planned"] is True
    assert r3["frontier_plan"]["actions"][0] != "up"
    emu = loop._emulators["prolong_w"]
    assert len(emu.query_trace_history(min_diff=1)) == 1

    # Hierarchical multi-round NaryEStitch compression + lossless verification
    terms = []
    for fp in ("canonical/runtime/symbolic_hjepa_v1.py", "canonical/runtime/babble_popper_kernel_v1.py"):
        for nd in ast.parse(Path(fp).read_text()).body:
            if isinstance(nd, ast.FunctionDef):
                terms.append(python_ast_to_nary_term(nd, cons_seq=True))
    hres = compress_terms_hierarchical(terms, rounds=4, max_macros=32)
    assert hres.lossless_verified is True
    assert hres.node_compression_ratio > 1.75
    assert hres.depth_collapse_k >= 1.75


def test_97_organs_front_doors_bisimulation_and_d4_color_mitm() -> None:
    import os
    import tempfile
    from pathlib import Path
    from canonical.runtime.arc_oe_compositional_synthesizer_v1 import synthesize_arc_oe_program

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 97
    for key in (
        "universal_epistemic_kernel",
        "epistemic_doc_compiler",
        "canonical_memory_crystallizer",
        "semantic_generalization",
        "instant_one_shot",
        "transfer_learning",
        "environment_learning",
        "jit_boundary_falsifier",
        "active_world_model",
        "active_mealy_learner",
        "swe_observational_synth",
        "differential_witness",
    ):
        assert inv["organs"][key] is True

    # 1. Unified front-door schemas across ARC tuples, SWE files+test_cmd, OSWorld a11y+goal, and NL
    arc_r = loop.run_unified_task(
        "arc",
        {
            "train": [([[1, 0], [0, 0]], [[0, 1], [0, 0]]), ([[0, 2], [0, 0]], [[2, 0], [0, 0]])],
            "test": [[[3, 0], [0, 0]]],
        },
    )
    assert arc_r["solved_train"] is True and arc_r["predictions"] == [[[0, 3], [0, 0]]]

    swe_r = loop.run_unified_task(
        "swe",
        {
            "files": {"a.py": "def add(x, y): return x - y\n"},
            "test_cmd": "python3 -c 'from a import add; assert add(2, 3) == 5'",
        },
    )
    assert swe_r["status"] == "REPAIRED" and "x + y" in swe_r["patched_repo_files"]["a.py"]

    osw_r = loop.run_unified_task(
        "osworld",
        {
            "goal": "Click the Submit button",
            "a11y": [{"role": "button", "name": "Submit", "x": 100, "y": 200}],
        },
    )
    assert osw_r["actions"][0]["type"] == "CLICK" and osw_r["actions"][0]["x"] == 100 and osw_r["actions"][0]["y"] == 200

    nl_r = loop.run_unified_task("nl", {"prompt": "If A implies B and A holds, does B hold?"})
    assert nl_r["weights"] == 0 and nl_r.get("fol_deduction") is True

    # 2. Equivariant D4 + Color-Permuted MITM in ARC OE
    pairs_d4c = [
        (((1, 0, 0), (1, 1, 0), (0, 0, 0)), ((0, 2, 2), (0, 0, 2), (0, 0, 0))),
        (((3, 0, 0), (3, 3, 0), (0, 0, 0)), ((0, 4, 4), (0, 0, 4), (0, 0, 0))),
    ]
    oe_res = synthesize_arc_oe_program(pairs_d4c, budget_ms=150.0)
    assert oe_res is not None
    _, oe_fn, _ = oe_res
    assert oe_fn(((1, 0, 0), (1, 1, 0), (0, 0, 0))) == ((0, 2, 2), (0, 0, 2), (0, 0, 0))

    # 3. Alpha-invariant graph bisimulation transfer across renamed states
    from canonical.runtime import transfer_learning_v1 as tl
    from transfer_learning_new_environment_probe_20261101 import Toggles

    class _TagEnv:
        def __init__(self, inner, tag):
            self._inner, self._tag = inner, tag
        def reset(self):
            self._inner.reset()
        def act(self, a):
            return self._inner.act(a)
        def state(self):
            return f"{self._tag}:{self._inner.state()!r}"

    with tempfile.TemporaryDirectory() as td:
        old_ep = os.environ.get("BRAIN_TRANSFER_LEARNING_STATE")
        os.environ["BRAIN_TRANSFER_LEARNING_STATE"] = str(Path(td) / "ep.json")
        try:
            tl.drive(_TagEnv(Toggles(3, [False, False, False]), "S"), ["sw_0", "sw_1", "sw_2"],
                     is_goal=lambda s: s == "S:(True, True, True)", goal_key="alpha:tog3",
                     budget=100, max_depth=8, use_transfer=False)
            warm = tl.drive(_TagEnv(Toggles(3, [True, False, False]), "T"), ["sw_0", "sw_1", "sw_2"],
                            is_goal=lambda s: s == "T:(True, True, True)", goal_key="alpha:tog3",
                            budget=100, max_depth=8, use_transfer=True)
            assert warm["pass"] is True and warm["trials_spent"] == 1
        finally:
            if old_ep is None:
                os.environ.pop("BRAIN_TRANSFER_LEARNING_STATE", None)
            else:
                os.environ["BRAIN_TRANSFER_LEARNING_STATE"] = old_ep


def test_ac_egraph_bdr_pro_page_agent_graphify_and_hidden_gems() -> None:
    import ast
    from canonical.runtime.babble_popper_kernel_v1 import BabbleEGraphLibrary, canonicalize_ac_term
    from canonical.runtime.nary_estitch_v1 import compress_terms_hierarchical, python_ast_to_nary_term
    from canonical.runtime.osworld_v21_zero_model_policy_v1 import HybridComputerUseController
    from canonical.runtime.ucb_osv_unified_loop_v1 import OnlineWorldEmulator

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 105
    for k in (
        "formal_stem_prover",
        "instruction_contract_code",
        "tb_science_kernel",
        "procedure_memory",
        "instant_cu_store",
        "hle_total_solver",
        "software_patch_cegis",
        "composition_capsule",
    ):
        assert inv["organs"][k] is True

    # 1. Semi-persistent AC/ACI E-graph canonization + A-Evolve holdout rollback
    t_a = ast.parse("(a + b) + 0 + c").body[0].value
    t_b = ast.parse("c + (b + a)").body[0].value
    from canonical.runtime.babble_popper_kernel_v1 import ast_to_term
    assert canonicalize_ac_term(ast_to_term(t_a)) == canonicalize_ac_term(ast_to_term(t_b))

    lib = BabbleEGraphLibrary()
    rej = lib.compress_python_sources(
        ["def f(a, b, c): return (a + b) + c", "def g(a, b, c): return (c + b) + a"],
        holdout_fn=lambda _res, _entries: False,
    )
    assert rej["holdout_admitted"] is False and len(lib.entries) == 0 and len(lib.rejected_skills) >= 1
    cmp_res = loop.run_unified_task(
        "compress",
        {
            "sources": [
                "def f(a, b, c):\n    return (a + b) + c\n",
                "def g(a, b, c):\n    return c + (b + a)\n",
            ],
            "ac_canon": True,
        },
    )
    assert cmp_res["lossless_verified"] is True and cmp_res["babble_mdl_ratio"] >= 1.0

    # 2. BDR-Pro volatility masking + contextual (r, c, color) dead-click bans + Tycho animation bursts
    emu = OnlineWorldEmulator()
    for step in range(9):
        g0 = [[step % 4, 0, 0], [0, 2, 0], [0, 0, 5]]
        g1 = [[(step + 1) % 4, 0, 0], [0, 2, 0], [0, 0, 5]]
        emu.observe(g0, "click_2_2", g1)
    assert (0, 0) in emu.volatile_cells
    assert (2, 2, 5) in emu.dead_click_banned
    assert emu.is_contextual_dead_click([[9, 0, 0], [0, 2, 0], [0, 0, 5]], "click_2_2") is True

    # 3. CLI-Anything bypass + page-agent DOM/JS grounding
    ctrl = HybridComputerUseController()
    cli_res = ctrl.decide_hybrid({"instruction": "Convert report.docx to pdf"})
    assert cli_res["channel"] == "CLI_ANYTHING_BYPASS" and "libreoffice --headless --convert-to pdf" in cli_res["actions"][0]["command"]
    dom_res = ctrl.decide_hybrid({
        "instruction": "Type 'hello' and click Submit",
        "page_html": '<input id="msg" placeholder="message"/><button id="go">Submit</button>',
    })
    assert dom_res["channel"] == "PAGE_AGENT_DOM_JS"
    assert [a["type"] for a in dom_res["actions"]] == ["TYPE_DOM", "CLICK_DOM"]

    # 4. Graphify EXTRACTED/INFERRED edges + neighbor-test slicing + ZCode CLI manual KB
    loop._ensure_memory()
    kg = loop._kb.index_ast_graph({
        "mod_a.py": "def helper(x):\n    return x + 1\ndef run(x):\n    return helper(x)\n",
        "test_mod_a.py": "from mod_a import run\ndef test_ok():\n    assert run(1) == 2\n",
    })
    assert kg["extracted_edges"] >= 2
    assert "test_mod_a.py" in loop._kb.slice_neighbor_tests(["mod_a.py"], {
        "mod_a.py": "def run(x): return x",
        "test_mod_a.py": "from mod_a import run\nassert run(1) == 1",
    })
    zcode_res = loop.run_unified_task("cli", {
        "argv": ["python3", "-c", "print('ok')"],
        "command": "mytool",
        "help_text": "  -f, --force       Force delete target\n  -n, --dry-run     Show actions without modifying\n",
    })
    assert zcode_res["cli_manual_kb"]["flags_compiled"] >= 2

    # 5. Formal STEM prover + instruction_contract_for_code + SWE neighbor-test surfacing
    stem_z3 = loop.run_unified_task("math", {"z3_constraints": ["x + y == 10", "x - y == 4"]})
    assert stem_z3["solved"] is True and stem_z3["solution"]["x"] == 7 and stem_z3["solution"]["y"] == 3
    stem_seq = loop.run_unified_task("math", {"sequence": [1, 4, 9, 16, 25]})
    assert stem_seq["solved"] is True and stem_seq["next_term"] == "36" and stem_seq["holdout_verified"] is True
    swe_c = loop.solve_swe_unified_loop(
        "SUPPORTED = ('x86_64',)\ndef add(x, y):\n    return x - y\n",
        ["assert add(2, 3) == 5"],
        issue_text="Add riscv64 as a supported architecture and fix add",
        repo_files={"mod.py": "def add(x, y): return x - y\n", "test_mod.py": "from mod import add\nassert add(2, 3) == 5"},
    )
    assert swe_c["status"] == "REPAIRED" and "test_mod.py" in swe_c["neighbor_test_files"]


def test_triehi_vikingrag_arcgraph_celltree_cosmolang_and_108_organs() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 108
    for k in ("requirement_graph", "obs_state_reducer", "tool_discovery_gate"):
        assert inv["organs"][k] is True

    # 1. OpenViking TrieHI directory scoping + VikingRAG retrieval-trace reuse
    k1 = loop.run_unified_task("knowledge", {
        "documents": {
            "quantum_notes": "# Wave Mechanics\nQuantum tunneling through a rectangular potential barrier.",
            "bio_notes": "# Enzymes\nTunneling proton transfer in enzymes.",
        },
        "document_uris": {
            "quantum_notes": "viking://physics/quantum_notes",
            "bio_notes": "viking://biology/bio_notes",
        },
        "scope_prefix": "viking://physics/",
        "query": "tunneling barrier",
    })
    assert len(k1["sections"]) == 1 and k1["sections"][0]["doc_id"] == "quantum_notes"
    k2 = loop.run_unified_task("knowledge", {
        "scope_prefix": "viking://physics/",
        "query": "tunneling barrier",
    })
    assert k2["sections"] and k2["sections"][0].get("trace_reused") is True

    # 2. ARCGraph area-rank object-relational induction (unseen object sizes & locations!)
    arc_obj = loop.run_unified_task("arc", {
        "train": [
            (
                [[1, 1, 0, 0], [1, 1, 0, 0], [0, 0, 3, 0], [0, 0, 0, 0]],
                [[7, 7, 0, 0], [7, 7, 0, 0], [0, 0, 9, 0], [0, 0, 0, 0]],
            ),
            (
                [[0, 0, 0, 2], [4, 4, 0, 0], [4, 4, 0, 0], [0, 0, 0, 0]],
                [[0, 0, 0, 9], [7, 7, 0, 0], [7, 7, 0, 0], [0, 0, 0, 0]],
            ),
        ],
        "test": [
            [[0, 5, 5, 5], [0, 5, 5, 5], [0, 0, 0, 0], [6, 0, 0, 0]],
        ],
    })
    assert arc_obj["solved_train"] is True
    assert arc_obj["predictions"][0] == [[0, 7, 7, 7], [0, 7, 7, 7], [0, 0, 0, 0], [9, 0, 0, 0]]

    # 3. Rule-structure cell-tree induction (fill surrounded empty center cell in 3x3 cross)
    arc_ct = loop.run_unified_task("arc", {
        "train": [
            (
                [[0, 1, 0], [1, 0, 1], [0, 1, 0]],
                [[0, 1, 0], [1, 5, 1], [0, 1, 0]],
            ),
            (
                [[0, 0, 2, 0], [0, 2, 0, 2], [0, 0, 2, 0], [0, 0, 0, 0]],
                [[0, 0, 2, 0], [0, 2, 5, 2], [0, 0, 2, 0], [0, 0, 0, 0]],
            ),
        ],
        "test": [
            [[0, 0, 3, 0], [0, 3, 0, 3], [0, 0, 3, 0], [0, 0, 0, 0]],
        ],
    })
    assert arc_ct["solved_train"] is True
    assert arc_ct["predictions"][0][1][2] == 5

    # 4. CosmoLang dynamics_discovered_ratio + CodeFuse R4 multi-file repair
    g0 = [[0, 0, 0], [0, 2, 0], [0, 0, 0]]
    g1 = [[0, 2, 0], [0, 0, 0], [0, 0, 0]]
    r3 = loop.run_unified_task("arc3", {"world_id": "cosmo_w", "transitions": [(g0, "up", g1)], "grid": g1})
    assert r3["dynamics_discovered_ratio"] > 0.0
    swe_r4 = loop.run_unified_task("swe", {
        "files": {
            "calc.py": "def mul(a, b):\n    return a + b\n",
            "entry.py": "from calc import mul\ndef run_calc(x, y):\n    return mul(x, y)\n",
        },
        "issue": "run_calc delegates to mul which computes wrong product",
        "test_cmd": "python3 -c 'from calc import mul; from entry import run_calc; assert mul(2, 5) == 10; assert run_calc(3, 4) == 12'",
    })
    assert swe_r4["status"] == "REPAIRED" and "a * b" in swe_r4["patched_repo_files"]["calc.py"]


def test_evograph_scoping_syscity_ladder_arcgraph_move_and_115_organs() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 115
    for k in (
        "semantic_egraph_uir",
        "angelic_cegis",
        "dimensional_world_be",
        "causal_localizer_uep",
        "mealy_compiler_pcs",
        "trigram_impact_fsm",
        "unified_fast_spine",
    ):
        assert inv["organs"][k] is True

    # 1. EvoGraph scope isolation & S-Code fail->pass quarantine
    loop._ensure_memory()
    q_res = loop._evolib.register_skill_version(
        domain="swe",
        skill_id="unverified_tmp",
        template_code="def f(x): return x",
        scope="repo:alpha",
        verified_fail_to_pass=False,
    )
    assert q_res["action"] == "quarantined" and q_res["verified"] is False
    v1 = loop._evolib.register_skill_version(
        domain="swe",
        skill_id="alpha_guard",
        template_code="def g(x): return max(0, x)",
        scope="repo:alpha",
        verified_fail_to_pass=True,
    )
    v2 = loop._evolib.register_skill_version(
        domain="swe",
        skill_id="alpha_guard",
        template_code="def g(x): return 0 if x < 0 else x",
        scope="repo:alpha",
        verified_fail_to_pass=True,
    )
    assert v1["version"] == 1 and v2["version"] == 2 and len(loop._evolib.ehg_edges) >= 2
    alpha_hits = [r["skill_id"] for r in loop._evolib.retrieve_scoped_skills(domain="swe", scope="repo:alpha")]
    beta_hits = [r["skill_id"] for r in loop._evolib.retrieve_scoped_skills(domain="swe", scope="repo:beta")]
    assert "alpha_guard" in alpha_hits and "alpha_guard" not in beta_hits and "unverified_tmp" not in alpha_hits

    # 2. syscity 4-rung GUI ladder + snapshot_id staleness guard + Unverifiable stop
    from canonical.runtime.osworld_v21_zero_model_policy_v1 import HybridComputerUseController

    ctrl = HybridComputerUseController()
    g_ok = ctrl.decide_hybrid({
        "instruction": "Click the Submit button",
        "accessibility_tree": '<button name="Submit" x="120" y="240" width="80" height="30"/>',
    })
    assert g_ok.get("snapshot_id", "").startswith("s") and len(g_ok.get("action_ladder", [])) == 4
    g_stale = ctrl.decide_hybrid({
        "instruction": "Click the Submit button",
        "accessibility_tree": '<button name="Submit" x="120" y="240" width="80" height="30"/>',
        "expected_snapshot_id": "s00000000:bad",
    })
    assert g_stale["channel"] == "STALENESS_GUARD_REOBSERVE" and g_stale["stale"] is True
    g_unv = ctrl.decide_hybrid({
        "instruction": "Click the Submit button",
        "last_action_effect": "UNVERIFIABLE",
    })
    assert g_unv["channel"] == "STOP_UNVERIFIABLE" and g_unv["actions"][0]["type"] == "WAIT"

    # 3. ARCGraph relational anchor move (unseen positions/sizes -> adjacent_anchor_top)
    arc_move = loop.run_unified_task("arc", {
        "train": [
            (
                [[0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 2, 2, 2, 0], [0, 2, 2, 2, 0], [0, 0, 0, 0, 3]],
                [[0, 0, 0, 0, 0], [0, 0, 3, 0, 0], [0, 2, 2, 2, 0], [0, 2, 2, 2, 0], [0, 0, 0, 0, 0]],
            ),
            (
                [[4, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 1, 1, 1, 0], [0, 1, 1, 1, 0], [0, 0, 0, 0, 0]],
                [[0, 0, 0, 0, 0], [0, 0, 4, 0, 0], [0, 1, 1, 1, 0], [0, 1, 1, 1, 0], [0, 0, 0, 0, 0]],
            ),
        ],
        "test": [
            [[0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0], [0, 5, 5, 5, 0, 0], [0, 5, 5, 5, 0, 0], [0, 0, 0, 0, 0, 7]],
        ],
    })
    assert arc_move["solved_train"] is True
    assert arc_move["predictions"][0][1][2] == 7 and arc_move["predictions"][0][4][5] == 0

    # 4. SWE with scoped docs JIT compilation
    swe_scoped = loop.run_unified_task("swe", {
        "source": "def clamp_pos(x):\n    return x if x < 0 else x\n",
        "test_cases": ["assert clamp_pos(-3) == 0 and clamp_pos(5) == 5"],
        "repo": "demo_pkg",
        "docs": {"spec": "# Spec\nclamp_pos returns 0 for negative x."},
    })
    assert swe_scoped["status"] == "REPAIRED" and swe_scoped["evolib"]["scope"] == "demo_pkg"


def test_swelsp_memgovern_rsi_raycast_and_119_organs() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 119
    for k in ("residual_nsam_pipeline", "ochiai_sbfl_c99", "ppr_graph_rank_c99", "nsam_world_learner"):
        assert inv["organs"][k] is True

    # 1. SWELSP multi-alias PEP 484 + safe dict.get AST repair
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    miner = GetafixASTMiner()
    src_pep = "from pkg._impl import Alpha, Beta\n"
    cands_pep = miner.generate_candidates(src_pep, target_lines=[1], max_candidates=40)
    assert any("Alpha as Alpha, Beta as Beta" in cs for cs, _, _ in cands_pep)

    src_dict = "def read_cfg(cfg):\n    return cfg['timeout']\n"
    cands_dict = miner.generate_candidates(src_dict, target_lines=[2], max_candidates=40)
    assert any("cfg.get('timeout')" in cs for cs, _, _ in cands_dict)

    # 2. MemGovern governed experience card + scope isolation
    loop._ensure_memory()
    loop._evolib.govern_experience_card(
        "card_pkg_a",
        scope="repo:pkg_a",
        root_cause="keyerror_missing_default",
        edit_schema="dict_get",
        validation_cue="assert read_cfg({}) is None",
        symbols=["read_cfg", "timeout"],
        verified_fail_to_pass=True,
    )
    hits_a = loop._evolib.retrieve_experience_cards("read_cfg timeout", scope="repo:pkg_a")
    hits_b = loop._evolib.retrieve_experience_cards("read_cfg timeout", scope="repo:pkg_b")
    assert len(hits_a) == 1 and hits_a[0]["card_id"] == "card_pkg_a" and not hits_b

    # 3. ARC-AGI-2 topology-changing raycast + ortho halo generalization
    arc_ray = loop.run_unified_task("arc", {
        "train": [
            (
                [[0, 0, 0, 0], [0, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]],
                [[0, 2, 0, 0], [2, 2, 2, 2], [0, 2, 0, 0], [0, 2, 0, 0]],
            ),
            (
                [[0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 3, 0, 5], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
                [[0, 0, 3, 0, 5], [0, 0, 3, 0, 5], [3, 3, 3, 3, 5], [0, 0, 3, 0, 5], [0, 0, 3, 0, 5]],
            ),
        ],
        "test": [
            [[0, 0, 0, 0], [0, 0, 0, 0], [0, 4, 0, 0], [0, 0, 0, 0]],
        ],
    })
    assert arc_ray["solved_train"] is True
    assert arc_ray["predictions"][0] == [[0, 4, 0, 0], [0, 4, 0, 0], [4, 4, 4, 4], [0, 4, 0, 0]]

    # 4. RSIAgent broad-then-deep warmup_world_curriculum
    g0 = [[0, 0, 0], [0, 2, 0], [0, 0, 0]]
    g1 = [[0, 2, 0], [0, 0, 0], [0, 0, 0]]
    w_res = loop.warmup_world_curriculum("rsi_w", [(g0, "up", g1)])
    assert w_res["card_admitted"] is True and "up" in w_res["verified_actions"]


def test_129_organs_inverse_diff_vsa_coact_calculus_and_multihunk() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 129
    for k in (
        "minimal_arc3_agent", "transition_diff_emulator", "vsa_multiway_join",
        "bidirectional_holes_synth", "assertion_demand_organ", "failing_run_relation",
        "guide_action_grammar", "polyglot_build_ci", "exact_calculus_primitives", "mmap_disk_kb",
    ):
        assert inv["organs"][k] is True

    # 1. ARC-AGI-2 Inverse-Diff VSA: enclosed hole fill + Kronecker self-fractal
    hole_res = loop.run_unified_task("arc", {
        "train": [
            (
                [[0, 0, 0, 0, 0], [0, 3, 3, 3, 0], [0, 3, 0, 3, 0], [0, 3, 3, 3, 0], [0, 0, 0, 0, 0]],
                [[0, 0, 0, 0, 0], [0, 3, 3, 3, 0], [0, 3, 3, 3, 0], [0, 3, 3, 3, 0], [0, 0, 0, 0, 0]],
            ),
            (
                [[0, 0, 0, 0, 0], [0, 5, 5, 5, 0], [0, 5, 0, 5, 0], [0, 5, 5, 5, 0], [0, 0, 0, 0, 0]],
                [[0, 0, 0, 0, 0], [0, 5, 5, 5, 0], [0, 5, 5, 5, 0], [0, 5, 5, 5, 0], [0, 0, 0, 0, 0]],
            ),
        ],
        "test": [
            [[0, 0, 0, 0, 0], [0, 7, 7, 7, 0], [0, 7, 0, 7, 0], [0, 7, 7, 7, 0], [0, 0, 0, 0, 0]],
        ],
    })
    assert hole_res["solved_train"] is True
    assert hole_res["predictions"][0][2][2] == 7

    kron_res = loop.run_unified_task("arc", {
        "train": [
            (
                [[1, 0], [1, 1]],
                [[1, 0, 0, 0], [1, 1, 0, 0], [1, 0, 1, 0], [1, 1, 1, 1]],
            ),
        ],
        "test": [
            [[0, 2], [2, 2]],
        ],
    })
    assert kron_res["solved_train"] is True
    assert kron_res["predictions"][0] == [[0, 0, 0, 2], [0, 0, 2, 2], [0, 2, 0, 2], [2, 2, 2, 2]]

    # 2. Multi-hunk simultaneous assert-to-raise AST repair
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    miner = GetafixASTMiner()
    src_mh = "def f(a, b):\n    assert isinstance(a, str)\n    assert isinstance(b, bytes)\n    return a, b\n"
    cands_mh = miner.generate_candidates(src_mh, target_lines=[2, 3], max_candidates=60)
    assert any(cs.count("raise ValueError") == 2 and "assert " not in cs for cs, _, _ in cands_mh)

    # 3. Exact calculus + CoACT NAP observation compression
    d_res = loop.run_unified_task("math", {"prompt": "differentiate 3*x**4 - 5*x**2 + 2*x"})
    assert d_res["solved"] is True and "12" in str(d_res["value"])
    cli_res = loop.run_unified_task("cli", {
        "argv": ["python3", "-c", "print('line1\\nerror: missing config\\nline3')"],
    })
    assert "error: missing config" in cli_res.get("coact_compressed_obs", "")


def test_139_organs_cdcl_dream_object_rank_and_local_stratum() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 139
    for k in (
        "cdcl_nogood_memory", "projected_infinigram", "tsetlin_pattern_engine",
        "meta_circular_organ_ast", "periodic_operator_inducer", "wake_sleep_consolidator",
        "epistemic_self_belief", "self_patch_firewall", "js_causal_cegis", "dbsp_discourse_memory",
    ):
        assert inv["organs"][k] is True

    # 1. Object-rank ARC-AGI-2 op: keep largest object only (independent of color)
    rank_res = loop.run_unified_task("arc", {
        "train": [
            (
                [[0, 1, 0, 0], [0, 0, 2, 2], [0, 0, 2, 2], [0, 0, 0, 0]],
                [[0, 0, 0, 0], [0, 0, 2, 2], [0, 0, 2, 2], [0, 0, 0, 0]],
            ),
            (
                [[4, 4, 0, 0], [4, 4, 0, 0], [0, 0, 0, 5], [0, 0, 0, 0]],
                [[4, 4, 0, 0], [4, 4, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]],
            ),
        ],
        "test": [
            [[0, 0, 6, 0], [8, 8, 0, 0], [8, 8, 0, 0], [0, 0, 0, 0]],
        ],
    })
    assert rank_res["solved_train"] is True
    assert rank_res["predictions"][0] == [[0, 0, 0, 0], [8, 8, 0, 0], [8, 8, 0, 0], [0, 0, 0, 0]]

    # 2. Local-stratum UnifiedAddSynthesizer: subexpr_hoist & import_augment appear in top_k=20
    from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedAddSynthesizer

    synth = UnifiedAddSynthesizer()
    src_h = 'from pkg.errs import SpecifierSet\n\ndef parse_abi(soabi):\n    abi = "cp" + soabi.split("-")[1]\n    return abi\n'
    prop_h = synth.propose_add_statements(src_h, [4], top_k=20)
    assert any("soabi.split" in c["stmt"] and "=" in c["stmt"] for c in prop_h["candidates"])

    # 3. PilotDeck Dream-Mode + WakeSleep + CDCLNogood + AgentCPM-GUI coord_scale=1000
    dream = loop.dream_consolidate([("def f(x): return x - 1", "def f(x): return x + 1")], scope="demo")
    assert dream["pairs_distilled"] == 1 and dream["weights"] == 0
    g_res = loop.run_unified_task("gui", {
        "goal": "Click Submit",
        "a11y": [{"role": "button", "name": "Submit", "x": 960, "y": 540}],
        "coord_scale": 1000,
    })
    assert g_res["actions"][0]["x_norm_1000"] == 500 and g_res["actions"][0]["y_norm_1000"] == 500


def test_149_organs_polyglot_r2e_rerank_vsa_recolor_and_mmap_pack() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 149
    for k in (
        "composer_router", "federated_engine_runner", "cross_disciplinary_resolver",
        "goal_decomposer", "causal_swe_worktree", "polyglot_cpp_ci", "polyglot_go_ci",
        "polyglot_ts_ci", "canonical_swe_spine", "computer_env_grounder",
    ):
        assert inv["organs"][k] is True

    # 1. Two-stage ARC-VSA border vs interior conditional object recolor
    vsa_res = loop.run_unified_task("arc", {
        "train": [
            (
                [[2, 2, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 2, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
                [[8, 8, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 4, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
            ),
            (
                [[0, 0, 0, 0, 0], [0, 5, 5, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 5], [0, 0, 0, 0, 0]],
                [[0, 0, 0, 0, 0], [0, 4, 4, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 8], [0, 0, 0, 0, 0]],
            ),
        ],
        "test": [
            [[0, 3, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 3, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
        ],
    })
    assert vsa_res["solved_train"] is True
    assert vsa_res["predictions"][0][0][1] == 8 and vsa_res["predictions"][0][2][2] == 4

    # 2. Multi-hunk `if x:` -> `if x is not None:`
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    miner = GetafixASTMiner()
    src_nn = "def f(a, b):\n    if a:\n        pass\n    if b:\n        pass\n    return a, b\n"
    cands_nn = miner.generate_candidates(src_nn, target_lines=[2, 4], max_candidates=60)
    assert any("if a is not None:" in cs and "if b is not None:" in cs for cs, _, _ in cands_nn)

    # 3. Packed MmapDiskKnowledgeStore + BinaryHDCIndex open-science pack + HLE lookup
    pack_meta = loop.build_packed_open_science_mmap(docs={"custom_rattle": "Rattle uses AnTT cubical dependent types for MIR verification."})
    assert pack_meta["docs_merged"] >= 1 and pack_meta["mmap_docs_indexed"] >= 1
    hle_m = loop.run_unified_task("hle", {"query": "AnTT cubical dependent types MIR verification", "mmap_packed": True})
    assert hle_m["weights"] == 0 and hle_m["sections"]


def test_159_organs_triehi_l0_l1_l2_residual_walls_git_miner_and_cu_transducer() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 159
    for k in (
        "angelic_version_space_swe", "abductive_refusal_autobinder", "zero_pixel_shadow_cu",
        "sheaf_srmu_memory", "cow_angelic_differential", "epistemic_issue_repro",
        "residual_wall_closers", "arise_def_use_slicer", "safe_transfer_estitch_bus",
        "edit_by_example_inducer",
    ):
        assert inv["organs"][k] is True

    # 1. TrieHI L0/L1/L2 progressive directory-scoped retrieval
    pack = loop.build_packed_open_science_mmap(docs={
        "physics/quantum_hall": "Fractional quantum Hall topological invariant Chern number",
        "systems/openviking_triehi": "OpenViking TrieHI hierarchical L0 L1 L2 directory memory pruning",
    })
    assert pack["triehi_dirs"] >= 2
    th_res = loop.run_unified_task("hle", {"query": "TrieHI hierarchical directory memory", "triehi": True, "dir_scope": "systems"})
    assert th_res["weights"] == 0 and any("openviking_triehi" in str(s.get("doc_id")) for s in th_res["sections"])

    # 2. ResidualWallClosers live SWE repair (`assert x > 0` -> ValueError / `if x is None:` -> truthiness)
    src_wall = "def check_pos(x):\n    assert x > 0, 'must be positive'\n    return x\n"
    swe_wall = loop.run_unified_task("swe", {
        "source": src_wall,
        "test_cases": [
            "assert check_pos(3) == 3\ntry:\n    check_pos(0)\n    assert False\nexcept ValueError:\n    pass\n",
        ],
    })
    assert swe_wall["status"] == "REPAIRED" and "ValueError" in swe_wall["patched_source"]

    # 3. Zero-pixel CU shadow transducer via unified front door
    cu_zpt = loop.run_unified_task("cu", {
        "goal": "complete workflow",
        "trace_1": [{"op": "open_menu", "target": "file"}, {"op": "click", "target": "save"}],
        "trace_2": [{"op": "open_menu", "target": "edit"}, {"op": "click", "target": "save"}],
    })
    assert cu_zpt["weights"] == 0 and "zero_pixel_transducer" in cu_zpt

    # 4. Automated local git-diff Getafix + E-Stitch miner
    mine_res = loop.run_unified_task("auto_mine", {"max_commits": 4, "scope": "iter5_auto"})
    assert mine_res["weights"] == 0 and mine_res["commits_scanned"] >= 1










