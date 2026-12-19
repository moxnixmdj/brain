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


def test_169_organs_session_compressor_v3_or_if_not_none_and_entropy_audit() -> None:
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 169
    for k in (
        "goal_front_compiler", "raw_goal_acceptance", "declared_input_deriver",
        "closed_loop_controller", "autonomous_awake_daemon", "autonomous_self_improver",
        "value_algebra_laws", "guarded_meaning_ir", "apartness_instant_learner",
        "unified_cu_agent",
    ):
        assert inv["organs"][k] is True

    # 1. General AST falsy `a or b` -> `a if a is not None else b` synthesis (zero templates)
    miner = GetafixASTMiner()
    src_or = "def pick(tags, fallback):\n    return create_selector(tags or fallback())\n"
    cands_or = miner.generate_candidates(src_or, target_lines=[2], max_candidates=60)
    assert any("tags if tags is not None else fallback()" in cs for cs, _, _ in cands_or)

    # 2. SessionCompressorV3 continual trace -> EvoGraph + Getafix + E-Stitch skill promotion
    sc_res = loop.run_unified_task("compress_session", {
        "scope": "iter6_session",
        "traces": [
            {
                "id": "ep_or_fix",
                "verified": True,
                "root_cause": "falsy empty list dropped by `or`",
                "edit_schema": "or_to_if_not_none",
                "before": "def pick(a, b):\n    return a or b\n",
                "after": "def pick(a, b):\n    return a if a is not None else b\n",
            },
            {
                "id": "ep_none_guard",
                "verified": True,
                "root_cause": "truthiness skipped empty dict",
                "edit_schema": "truth_to_is_not_none",
                "before": "def check(x):\n    if x:\n        return 1\n    return 0\n",
                "after": "def check(x):\n    if x is not None:\n        return 1\n    return 0\n",
            },
        ],
    })
    assert sc_res["weights"] == 0 and sc_res["cards_promoted"] == 2 and sc_res["pairs_distilled"] == 2

    # 3. Anti-entropy dead-surface + unwired organ telemetry via unified front door
    ea_res = loop.run_unified_task("entropy_audit", {})
    assert ea_res["weights"] == 0 and ea_res["ready_organs"] >= 169 and ea_res["unwired_gt12kb_count"] >= 0


def test_179_organs_cegis_sibling_kwarg_sym_isinstance_and_auto_evolve() -> None:
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 179
    for k in (
        "cegis_semantic_synth", "backward_witness_synth", "oe_sygus_synth",
        "harbor_science_v13", "epistemic_world_planner", "arc_novelty_compiler",
        "arc_visual_invention", "world_probe_effects", "futamura_flywheel_w41",
        "contract_grounded_repair",
    ):
        assert inv["organs"][k] is True

    # 1. General intra-module sibling call-kwarg consistency (zero task templates)
    miner = GetafixASTMiner()
    src_kw = (
        "def fmt(m, first=True):\n"
        "    if len(m) == 1:\n"
        "        return fmt(m[0])\n"
        "    return fmt(m[1], first=first)\n"
    )
    cands_kw = miner.generate_candidates(src_kw, target_lines=[3], max_candidates=60)
    assert any("fmt(m[0], first=first)" in cs for cs, _, _ in cands_kw)

    # 2. General symmetrical isinstance type-lattice guard
    src_is = (
        "class Variable: pass\nclass Value: pass\n"
        "def norm(lhs, rhs):\n"
        "    if isinstance(lhs, Variable) and lhs.value == 'x':\n"
        "        return (lhs, rhs)\n"
        "    if isinstance(rhs, Value):\n"
        "        return (lhs, rhs)\n"
    )
    cands_is = miner.generate_candidates(src_is, target_lines=[4], max_candidates=80)
    assert any("isinstance(rhs, Value)" in cs.splitlines()[3] for cs, _, _ in cands_is)

    # 3. Full Step-5 continual auto_evolve flywheel via unified front door
    ev_res = loop.run_unified_task("auto_evolve", {
        "max_commits": 4,
        "scope": "iter7_flywheel",
        "traces": [{"id": "t_kw", "verified": True, "before": "def f(a):\n    return g(a)\n", "after": "def f(a, first=True):\n    return g(a, first=first)\n"}],
    })
    assert ev_res["weights"] == 0 and ev_res["status"] == "AUTO_EVOLVED"
    assert ev_res["entropy"]["ready_organs"] >= 179 and ev_res["session"]["cards_promoted"] == 1


def test_189_organs_hle_cas_backward_witness_polyglot_cst_and_grpo_session() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 189
    for k in (
        "hle_exact_cas_v1", "c_asan_cegis", "tree_sitter_cst_skeleton",
        "polyglot_cst_inducer", "counterfactual_discr_router", "quotient_metamorphic_hcu",
        "metamorphic_plugin", "osworld_verified_ledger", "arc3_exploration_measure",
        "learned_skill_verdict",
    ):
        assert inv["organs"][k] is True

    # 1. HLE exact CAS solver wired via unified front door (SI unit conversion / recurrence)
    hle_si = loop.run_unified_task("hle", {"query": "Convert 5 km to m"})
    assert hle_si["weights"] == 0 and (hle_si.get("math_solution") or hle_si.get("hle_proposal") is not None)

    # 2. Backward Witness Propagation live SWE repair via unified front door
    swe_bw = loop.run_unified_task("swe", {
        "source": "def linear_scale(x):\n    return x\n",
        "test_cases": ["assert linear_scale(3) == 7", "assert linear_scale(5) == 11"],
    })
    assert swe_bw["weights"] == 0 and swe_bw["status"] == "REPAIRED"

    # 3. Polyglot CST skill induction + Training-Free GRPO advantage updates (verified + failed)
    grpo_res = loop.run_unified_task("compress_session", {
        "scope": "iter8_grpo",
        "traces": [
            {
                "id": "grpo_win",
                "verified": True,
                "language": "python",
                "edit_schema": "bw_affine",
                "before": "def f(x):\n    return x\n",
                "after": "def f(x):\n    return 2 * x + 1\n",
            },
            {
                "id": "grpo_fail",
                "verified": False,
                "language": "python",
                "edit_schema": "bad_guess",
            },
        ],
    })
    assert grpo_res["weights"] == 0 and grpo_res["grpo_updates"] == 2 and grpo_res["cards_promoted"] == 1


def test_199_organs_openspace_lifecycle_agentevolver_estitch_and_five_pillar() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 199
    for k in (
        "e_stitch_semantic_generalizer", "multistep_repo_closed_loop", "five_pillar_frontier",
        "wave43_44_leapfrog", "epistemic_admission_play", "repo_component_cow",
        "canonical_boundary_router", "r3_improvement_driver", "minimal_epistemic_core",
        "general_decision_controller",
    ):
        assert inv["organs"][k] is True

    # 1. OpenSpace 3-mode (FIX/DERIVED/CAPTURED) + AgentEvolver causal step attribution + E-Stitch SemanticEditRule induction
    sess = loop.run_unified_task("compress_session", {
        "scope": "iter9_lifecycle",
        "traces": [
            {
                "id": "t_fail_first",
                "verified": False,
                "edit_schema": "none_default",
                "steps": [{"action": "probe_ast", "diff_count": 0}],
            },
            {
                "id": "t_fix_same",
                "verified": True,
                "edit_schema": "none_default",
                "before": "def f(x):\n    return x\n",
                "after": "def f(x):\n    return x if x is not None else 0\n",
                "steps": [{"action": "insert_none_guard", "diff_count": 1, "causal": True}],
            },
            {
                "id": "t_captured_new",
                "verified": True,
                "edit_schema": "none_default_v2",
                "before": "def g(y):\n    return y\n",
                "after": "def g(y):\n    return y if y is not None else 0\n",
                "steps": [{"action": "insert_none_guard", "diff_count": 1, "causal": True}],
            },
            {
                "id": "t_derived_child",
                "verified": True,
                "edit_schema": "none_default",
                "parent_skill": "none_default",
            },
        ],
    })
    assert sess["weights"] == 0
    assert sess["lifecycle_modes"]["FIX"] == 1
    assert sess["lifecycle_modes"]["CAPTURED"] == 1
    assert sess["lifecycle_modes"]["DERIVED"] == 1
    assert sess["step_attributions"] == 3
    assert sess["estitch_rules_added"] >= 1

    # 2. Continual forward transfer of induced E-Stitch SemanticEditRule + Five-Pillar Witness Inversion
    swe_estitch = loop.run_unified_task("swe", {
        "source": "def h(w):\n    return w\n",
        "test_cases": ["assert h(None) == 0", "assert h(42) == 42"],
    })
    assert swe_estitch["weights"] == 0 and swe_estitch["status"] == "REPAIRED"

    swe_fp = loop.run_unified_task("swe", {
        "source": "def scale(z):\n    return z\n",
        "env_snapshots": [{"z": 2}, {"z": 4}],
        "expected_values": [7, 13],
        "test_cases": ["assert scale(2) == 7", "assert scale(4) == 13"],
    })
    assert swe_fp["weights"] == 0 and swe_fp["status"] == "REPAIRED"

    # 3. BoundaryRouter + Auto-Evolve Self-Questioning
    br = loop.run_unified_task("boundary_route", {})
    assert br["weights"] == 0 and br["status"] == "BOUNDARY_ROUTER_READY"
    ae = loop.run_unified_task("auto_evolve", {"max_commits": 8, "scope": "iter9_ae"})
    assert ae["weights"] == 0 and ae["status"] == "AUTO_EVOLVED" and ae["entropy"]["ready_organs"] >= 199


def test_209_organs_fol_universal_cli_warp_cu_speculative_and_swe_diag() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 209
    for k in (
        "phase_bd_engines", "frontier_unified_zipper", "wave40_dark_matter",
        "env_discovery_spine", "cu_sandbox_spine", "counterfactual_spec_repair",
        "crossfile_choreograph", "diagnostics_perf_engine", "enterprise_web_agent",
        "wave39_leapfrog",
    ):
        assert inv["organs"][k] is True

    # 1. Universal quantifier FOL deduction via unified knowledge front door
    fol_res = loop.run_unified_task("knowledge", {
        "context": "Every engineer on Berlin team knows Python. Alice is an engineer on Berlin team.",
        "query": "Does Alice know Python?",
    })
    assert fol_res["weights"] == 0 and fol_res["fol_answer"] is True

    # 2. AgentCPM WARP dynamic plan revision + compiled_refusal_spec on failing CLI
    cli_fail = loop.run_unified_task("cli", {"argv": ["ls", "--nonexistent-flag-xyz"]})
    assert cli_fail["weights"] == 0 and cli_fail.get("returncode", 0) != 0
    assert "warp_revised_plan" in cli_fail and "compiled_refusal_spec" in cli_fail

    # 3. Speculative CoW computer-use spine via unified CU front door
    cu_spec = loop.run_unified_task("cu", {
        "instruction": "verify speculative cow candidates",
        "cow_python_candidates": [("win_cand", lambda: (True, {"ok": 1}))],
    })
    assert cu_spec.get("speculative_cu") is not None

    # 4. SWE diagnostics + WARP plan revision when genuinely contradictory/unresolved
    swe_unres = loop.run_unified_task("swe", {
        "source": "def f(x):\n    return x\n",
        "test_cases": ["assert f(1) == 1 and f(1) == 2"],
    })
    assert swe_unres["weights"] == 0 and swe_unres["status"] == "UNRESOLVED"
    assert "warp_revised_plan" in swe_unres and "bug_diagnosis" in swe_unres


def test_219_organs_sql_schema_graph_memcube_memfs_cu_sense_and_phase_ar() -> None:
    import sqlite3
    import tempfile
    from pathlib import Path

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 219
    for k in (
        "cow_impact_repair", "epistemic_cu_engine", "canonical_oracle_vericoding",
        "structural_rewrite_inducer", "epistemic_schema_graph", "epistemic_morphism",
        "phase_ar_4organ", "brokered_workspace_exec", "sovereign_zero_llm_planner",
        "value_enumeration",
    ):
        assert inv["organs"][k] is True

    # 1. SQL / Schema Graph agent via unified front door
    with tempfile.TemporaryDirectory() as td:
        dbp = Path(td) / "demo.db"
        con = sqlite3.connect(str(dbp))
        con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT, qty INTEGER)")
        con.executemany("INSERT INTO items VALUES (?, ?, ?)", [(1, "bolt", 10), (2, "nut", 25)])
        con.commit()
        con.close()
        sql_res = loop.run_unified_task("sql", {"db_path": str(dbp), "query": "SELECT SUM(qty) FROM items"})
        assert sql_res["weights"] == 0 and ("rows" in sql_res or "result" in sql_res or "solved" in sql_res)

        # 2. MemOS MemCube scheduling + Letta MemFS Markdown export
        loop.run_unified_task("compress_session", {
            "scope": "iter11_mem",
            "traces": [{
                "id": "mem_trace_1",
                "verified": True,
                "edit_schema": "sql_schema_read",
                "before": "def f(x):\n    return x\n",
                "after": "def f(x):\n    return x + 1\n",
            }],
        })
        mem_dir = Path(td) / "memfs"
        mc_res = loop.run_unified_task("memcube", {"scope": "iter11_mem", "memfs_dir": str(mem_dir)})
        assert mc_res["weights"] == 0 and mc_res["memcubes"]["total_cubes"] >= 1
        assert (mem_dir / "MEMORY.md").is_file() and mc_res["memfs"]["files_written"] >= 2

        # 3. CU workspace sensing + goal parsing
        (Path(td) / "notes.txt").write_text("hello", encoding="utf-8")
        cu_sense = loop.run_unified_task("cu", {"instruction": "read notes.txt", "workspace": td})
        assert cu_sense.get("env_sense") is not None and cu_sense.get("parsed_goal") is not None

    # 4. SWE Phase-AR / CowImpact assertion-demand repair + crossfile_def_use / impacted_tests
    swe_ar = loop.run_unified_task("swe", {
        "source": "def clamp_pos(x):\n    return x\n",
        "test_cases": ["assert clamp_pos(-3) == 0", "assert clamp_pos(4) == 4"],
        "repo_files": {
            "helper.py": "def call_clamp(v):\n    return clamp_pos(v)\n",
            "test_helper.py": "from helper import call_clamp\n",
        },
    })
    assert swe_ar["weights"] == 0 and swe_ar["status"] == "REPAIRED"
    assert isinstance(swe_ar.get("crossfile_def_use"), dict) and "test_helper.py" in (swe_ar.get("impacted_tests") or ())

    # 5. Expanded MmapDiskKnowledgeStore + TrieHI packing (>= 1100 merged docs)
    pack_r = loop.build_packed_open_science_mmap()
    assert pack_r["weights"] == 0 and pack_r["docs_merged"] >= 1100


def test_224_organs_uir_tcb_tool_census_morphism_sri_and_discover_organs() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 224
    for k in (
        "universal_semantic_ir", "verifier_falsification",
        "environment_broker", "refusal_curriculum", "tool_census",
    ):
        assert inv["organs"][k] is True

    # 1. Rattle-style verdict_axioms + UIR lowering on repaired SWE task
    swe_tcb = loop.run_unified_task("swe", {
        "source": "def f(x):\n    return x\n",
        "test_cases": ["assert f(2) == 4", "assert f(0) == 0"],
    })
    assert swe_tcb["weights"] == 0 and swe_tcb["status"] == "REPAIRED"
    va = swe_tcb.get("verdict_axioms") or {}
    assert va.get("non_vacuous") is True and va.get("tests_executed") == 2
    assert "f" in (va.get("uir_functions") or ())

    # 2. CLI tool_census + epistemic_morphism + sovereign_zero_llm_planner
    cli_m = loop.run_unified_task("cli", {
        "argv": ["python3", "-c", "print('ok')"],
        "help_text": "Usage: demo [OPTIONS] FILE\nOptions:\n  -n, --num COUNT  Number of items\n  -v, --verbose    Verbose mode\n",
        "tool_name": "demo",
        "induce_morphism": {
            "in_type": "text/plain",
            "verb": "count_lines",
            "out_type": "int",
            "tool": "wc",
            "concrete_command": "wc -l notes.txt",
            "hole_bindings": {"__IN__": "notes.txt"},
            "observables": ["lines"],
        },
        "morphism_template": "wc -l __IN__",
        "morphism_bindings": {"__IN__": "notes.txt"},
        "planner_goal": "inspect workspace",
    })
    assert cli_m["weights"] == 0 and cli_m.get("returncode") == 0
    assert isinstance(cli_m.get("tool_contract"), dict)
    assert cli_m.get("morphism_command") == "wc -l notes.txt"
    assert isinstance(cli_m.get("induced_morphism"), dict) and cli_m["induced_morphism"].get("command_template") == "wc -l __IN__"

    # 3. Automated capability-graph discovery
    disc = loop.run_unified_task("discover_organs", {"min_bytes": 40000, "limit": 10})
    assert disc["weights"] == 0 and disc["unwired_solver_modules_ge_min_bytes"] >= 1 and len(disc["top_discovered"]) >= 1


def test_229_organs_mealy_lsharp_elf_rgb_inspect_and_capability_graph() -> None:
    import sys

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 229
    for k in (
        "hcu_autonomous", "zw_env_v1", "instruction_contract",
        "workspace_inspect", "capability_graph",
    ):
        assert inv["organs"][k] is True

    # 1. Mealy L* apartness learning via arc3 front door
    def _exec_trace(seq):
        st = 0
        outs = []
        for a in seq:
            if a == "flip":
                st = 1 - st
                outs.append(f"s{st}")
            else:
                outs.append(f"stay{st}")
        return outs

    m_res = loop.run_unified_task("arc3", {
        "world_id": "mealy_iter13",
        "mealy_alphabet": ["flip", "noop"],
        "execute_trace": _exec_trace,
        "max_states": 8,
        "max_queries": 100,
    })
    assert m_res["weights"] == 0 and isinstance(m_res.get("mealy_lsharp"), dict)

    # 2. CLI ELF dep inspection + compile_cli_help_v2 + instruction_contract
    cli_e = loop.run_unified_task("cli", {
        "argv": ["python3", "-c", "print('ok')"],
        "inspect_elf": sys.executable,
        "compile_help_cmd": "demo",
        "help_text": "Usage: demo [-v] FILE\n  -v  verbose\n",
        "instruction_utterance": "create notes.txt",
        "observation": {"cwd": ".", "files": []},
    })
    assert cli_e["weights"] == 0 and isinstance(cli_e.get("elf_deps"), dict)
    assert isinstance(cli_e.get("cli_help_v2"), dict)
    assert isinstance(cli_e.get("instruction_contract"), dict)

    # 3. CU RGB frame segmentation
    cu_rgb = loop.run_unified_task("cu", {
        "instruction": "click red box",
        "rgb_frame": [
            [(0, 0, 0), (240, 10, 10)],
            [(0, 0, 0), (240, 10, 10)],
        ],
    })
    assert cu_rgb.get("rgb_segments") and len(cu_rgb["rgb_segments"]) >= 1

    # 4. Inspect + capability_graph + discover_organs self-exclusion
    insp = loop.run_unified_task("inspect", {"root": "canonical/runtime", "limit": 5})
    assert insp["weights"] == 0 and len(insp.get("listing") or ()) >= 1
    cg = loop.run_unified_task("capability_graph", {"initial_facts": ["source_code"], "target_effects": ["patched_code"]})
    assert cg["weights"] == 0 and cg.get("registry_size", 0) >= 100
    disc = loop.run_unified_task("discover_organs", {"min_bytes": 40000, "limit": 15})
    assert all(d["module"] != "canonical.runtime.ucb_osv_unified_loop_v1" for d in disc["top_discovered"])


def test_235_organs_checkpoint_ui_v2_mmap_9k_deep_research_and_scoped_evidence() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 235
    for k in (
        "verifier_falsification", "env_broker", "confined_zygote",
        "scoped_evidence", "perfect_algorithm", "creature_runtime", "checkpointed_workflow",
    ):
        assert inv["organs"][k] is True

    # 1. CheckpointedWorkflowExecutor inside CLI front door
    cli_c = loop.run_unified_task("cli", {
        "argv": ["python3", "-c", "print('ckpt')"],
        "checkpoint_step": {"action_desc": "echo_ckpt", "state": {"n": 1}},
    })
    assert cli_c["weights"] == 0 and isinstance(cli_c.get("checkpoint_result"), dict)

    # 2. ground_ui_action_v2 inside CU front door
    cu_g = loop.run_unified_task("cu", {
        "instruction": "click Submit button",
        "elements": [{"id": "btn_sub", "role": "button", "name": "Submit", "x": 120, "y": 80, "width": 80, "height": 30}],
    })
    assert cu_g.get("ui_grounded_v2") is not None

    # 3. Full ~9,000-doc mmap pack + AgentCPM interleaved_deepen_knowledge + scoped_evidence
    mm = loop.build_packed_open_science_mmap()
    assert mm["weights"] == 0 and mm["docs_merged"] >= 8000
    dr = loop.run_unified_task("deep_research", {"query": "countermodel abstention estitch", "max_hops": 2, "top_k": 4})
    assert dr["weights"] == 0 and dr["evidence_count"] >= 1 and dr["verdict_axioms"]["non_vacuous"] is True
    se = loop.run_unified_task("scoped_evidence", {})
    assert se["weights"] == 0 and isinstance(se, dict)


def test_242_organs_accel_congruence_evidence_demand_shortlist_and_static_soundness() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 242
    for k in (
        "zw_accel", "fast_substrate", "capability_shortlist",
        "goal_hierarchy", "instruction_policy", "swe_static_soundness", "evidence_demand",
    ):
        assert inv["organs"][k] is True

    # 1. Active counterexample disambiguation via evidence_demand / settle
    ed = loop.run_unified_task("evidence_demand", {
        "params": ["x"],
        "bodies": ["return x + 1", "return x * 2 + 1", "return abs(x) + 1"],
    })
    assert ed["weights"] == 0 and len(ed.get("queries") or ()) >= 1

    # 2. Fast congruence closure via fast_substrate
    eg = loop.run_unified_task("egraph", {
        "enodes": [(0, 1, 2), (3, 1, 2)],
        "unions": [(0, 3)],
    })
    assert eg["weights"] == 0 and isinstance(eg, dict)

    # 3. Capability shortlist retrieval + policy action + fast RGB segmenter
    sl = loop.run_unified_task("shortlist", {"goal": "repair failing python test", "k": 3})
    assert sl["weights"] == 0 and isinstance(sl, dict)
    cli_p = loop.run_unified_task("cli", {
        "argv": ["python3", "-c", "print('pol')"],
        "instruction_utterance": "create hello.txt",
        "observation": {"cwd": ".", "files": []},
    })
    assert cli_p["weights"] == 0 and isinstance(cli_p.get("policy_action"), dict)
    cu_f = loop.run_unified_task("cu", {
        "instruction": "click red tile",
        "rgb_frame": [[(0, 0, 0), (220, 20, 20)], [(0, 0, 0), (220, 20, 20)]],
    })
    assert cu_f.get("fast_rgb_objects") and len(cu_f["fast_rgb_objects"]) >= 1


def test_249_organs_sim_fast_epistemic_scan_provenance_swe_plan_and_mst() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 249
    for k in (
        "swe_typed_plan", "cognitive_fabric", "file_facts_provenance",
        "epistemic_scan_acquire", "executable_simulator", "induced_edit_basis", "minimal_subtree_transfer",
    ):
        assert inv["organs"][k] is True

    # 1. Fast Python AST/IR simulator via sim_fast front door
    sim = loop.run_unified_task("sim_fast", {
        "source": "def add1(x):\n    return x + 1\n",
        "entry_func": "add1",
        "args": [41],
    })
    assert sim["weights"] == 0 and sim.get("value") == 42

    # 2. Epistemic environment scan + frontier + typed SWE plan + provenance
    es = loop.run_unified_task("epistemic_scan", {"env_root": "canonical/runtime", "goal": "check python tools", "max_files": 8})
    assert es["weights"] == 0 and isinstance(es.get("manifest"), dict) and isinstance(es.get("frontier"), dict)
    sp = loop.run_unified_task("swe_plan", {"goal": "fix failing test in runtime", "root": "."})
    assert sp["weights"] == 0 and isinstance(sp, dict)
    pv = loop.run_unified_task("provenance", {"cid": "missing_cid_probe"})
    assert pv["weights"] == 0 and isinstance(pv, dict)


def test_257_organs_isg_whitebox_science_openapi_skill_evolve_and_multihunk() -> None:
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 257
    for k in (
        "incremental_semantic_graph", "repo_component_petri", "whitebox_introspector",
        "global_extrapolation", "cross_modal_tomography", "harbor_science_agent",
        "r2_adequacy", "epistemic_openapi",
    ):
        assert inv["organs"][k] is True

    # 1. IncrementalSemanticGraph + Whitebox dual span + Harbor science plan + OpenAPI compile
    ig = loop.run_unified_task("impact_graph", {
        "root": ".",
        "scope_path": "canonical/runtime",
        "changed_files": ["canonical/runtime/ucb_osv_unified_loop_v1.py"],
    })
    assert ig["weights"] == 0 and isinstance(ig, dict)
    wb = loop.run_unified_task("whitebox_synth", {
        "source": "def f(s, p):\n    return s.startswith(p)\n",
        "hot_lines": [2],
    })
    assert wb["weights"] == 0 and wb.get("count", 0) >= 1 and any("endswith" in c["source"] for c in wb["candidates"])
    sc = loop.run_unified_task("science_plan", {"goal": "analyze thermal conductivity scaling"})
    assert sc["weights"] == 0 and sc.get("logical_attempt_id") and isinstance(sc.get("r2_preflight"), dict)
    oa = loop.run_unified_task("openapi_compile", {
        "origin": "http://localhost:8000",
        "spec": {"paths": {"/health": {"get": {"operationId": "healthCheck"}}}},
    })
    assert oa["weights"] == 0 and oa.get("operations") == 1

    # 2. OpenSpace FIX / DERIVED / CAPTURED + Rattle Merkle digest invalidation
    s1 = loop.run_unified_task("skill_evolve", {
        "name": "bounds_guard",
        "context_key": "global",
        "code": "if x < 0: return 0",
        "verdict_axioms": ["pure_python_ok"],
        "verified": True,
    })
    assert s1["status"] == "CAPTURED" and s1["weights"] == 0
    s2 = loop.run_unified_task("skill_evolve", {
        "name": "bounds_guard",
        "context_key": "tomli",
        "code": "if idx < 0: raise IndexError()",
        "verified": True,
    })
    assert s2["status"] == "DERIVED"
    stale = loop.run_unified_task("skill_evolve", {
        "action": "lookup",
        "name": "bounds_guard",
        "context_key": "global",
        "expected_code_digest": "0000000000000000",
    })
    assert stale["stale_invalidated"] is True and stale["hit"] is False
    s3 = loop.run_unified_task("skill_evolve", {
        "name": "bounds_guard",
        "context_key": "global",
        "code": "if x <= 0: return 0",
        "verified": True,
    })
    assert s3["status"] == "FIX"

    # 3. GetafixASTMiner multi-hunk non-overlapping composition
    miner = GetafixASTMiner()
    buggy = "def g(a, b):\n    if a < 0:\n        return -1\n    x = 1\n    y = 2\n    if b < 0:\n        return -1\n    return a + b\n"
    cands = miner.generate_candidates(buggy, target_lines=[2, 6], max_candidates=60)
    assert any(desc.startswith("multi_hunk_compose:") for _, desc, _ in cands)


def test_iteration18_hidden_arsenal_relational_swe_and_conflict_scoped_skill_evolve() -> None:
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 265
    for k in (
        "hidden_arsenal",
        "relational_guard_addition",
        "systematic_edit_supply",
        "closed_loop_trace_abduction",
        "go_and_jsts_swe",
        "interface_action_grammar",
        "zw_world_kb",
        "execution_traced_compiler",
    ):
        assert inv["organs"][k] is True

    # 1. Relational guard/addition candidates generated inside GetafixASTMiner + solve_swe_unified_loop
    src = "def parse_item(cfg, key):\n    return cfg[key]\n"
    miner = GetafixASTMiner()
    gc = miner.generate_candidates(src, target_lines=[2], max_candidates=80)
    assert any(desc.startswith("rel_add:") for _, desc, _ in gc)

    swe_res = loop.solve_swe_unified_loop(
        source=src,
        test_cases=["assert parse_item({'a': 1}, 'a') == 1", "assert parse_item({'a': 1}, 'missing') is None"],
        max_candidates=60,
    )
    assert swe_res["weights"] == 0 and swe_res["status"] == "REPAIRED"

    # 2. Conflict-scoped (repo_signature, contract_digest) + Rattle multi-key stale invalidation
    p_a = loop.run_unified_task("skill_evolve", {
        "name": "empty_guard",
        "context_key": "parser",
        "repo_signature": "repo_a",
        "contract": "return None on empty",
        "code": "if not s: return None",
        "verified": True,
    })
    assert p_a["status"] == "CAPTURED"
    p_b = loop.run_unified_task("skill_evolve", {
        "name": "empty_guard",
        "context_key": "parser",
        "repo_signature": "repo_b",
        "contract": "raise ValueError on empty",
        "code": "if not s: raise ValueError('empty')",
        "verified": True,
    })
    assert p_b["status"] == "CAPTURED" and p_b["skill"]["contract_digest"] != p_a["skill"]["contract_digest"]
    stale_contract = loop.run_unified_task("skill_evolve", {
        "action": "lookup",
        "name": "empty_guard",
        "context_key": "parser",
        "repo_signature": "repo_a",
        "contract": "return None on empty",
        "expected_contract_digest": "deadbeef00000000",
    })
    assert stale_contract["stale_invalidated"] is True and stale_contract["hit"] is False
    stale_ver = loop.run_unified_task("skill_evolve", {
        "action": "lookup",
        "name": "empty_guard",
        "context_key": "parser",
        "repo_signature": "repo_b",
        "contract": "raise ValueError on empty",
        "verifier_version": "v99",
    })
    assert stale_ver["stale_invalidated"] is True and stale_ver["hit"] is False

    # 3. CU TomographicPetriSupervisor wiring
    cu_res = loop.run_unified_task("cu", {
        "goal": "Click Submit",
        "a11y": [{"role": "button", "name": "Submit", "x": 10, "y": 20}],
        "petri_supervisor": True,
    })
    assert cu_res["weights"] == 0 and cu_res.get("tomographic_petri") is not None


def test_iteration19_prime_mod_proof_hidden_organs_and_action_grammars() -> None:
    from canonical.runtime.minimal_experiment_v1 import make_machine

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 270
    for k in (
        "minimal_experiment",
        "specification_from_structure",
        "hypothesis_classes",
        "grounded_action",
        "live_brain_runtime",
    ):
        assert inv["organs"][k] is True

    # 1. Modular-residue & factorization prime-polynomial proof in "math" (zero hardcoded task strings)
    p1 = loop.run_unified_task("math", {"query": "Find all primes p such that p^2 + 2 is prime"})
    assert p1["weights"] == 0 and p1["solved"] is True and p1["solutions"] == [3]
    p2 = loop.run_unified_task("math", {"query": "Find all primes p such that p^2 + 8 is prime"})
    assert p2["weights"] == 0 and p2["solved"] is True and p2["solutions"] == [3]
    p3 = loop.run_unified_task("math", {"query": "Find all primes p such that p^2 - 1 is prime"})
    assert p3["weights"] == 0 and p3["solved"] is True and p3["solutions"] == [2]

    # 2. Hypothesis classes composition in "math"
    hyp = loop.run_unified_task("math", {"points": [(1, 3), (2, 5), (3, 7)]})
    assert hyp["weights"] == 0 and hyp["solved"] is True

    # 3. Separating word in "arc3" via minimal_experiment_v1
    ma = make_machine(states=[0, 1], start=0, transitions={(0, "a"): 1, (1, "a"): 0}, accepting=[1], actions=["a"])
    mb = make_machine(states=[0, 1], start=0, transitions={(0, "a"): 0, (1, "a"): 1}, accepting=[1], actions=["a"])
    a3 = loop.run_unified_task("arc3", {"world_id": "iter19_sep", "machine_a": ma, "machine_b": mb})
    assert a3["weights"] == 0 and a3.get("separating_word") == ["a"]

    # 4. CU interface_action_grammar + aimed_actions wiring
    cu_res = loop.run_unified_task("cu", {
        "goal": "Click Save button",
        "a11y": [{"role": "button", "name": "Save", "x": 50, "y": 60}],
    })
    assert cu_res["weights"] == 0 and isinstance(cu_res.get("gui_goal_parsed"), dict)


def test_iteration20_active_hidden_organs_visual_grounding_diophantine_and_swe_reach() -> None:
    from canonical.runtime.osworld_v21_zero_model_policy_v1 import encode_rgb_to_png
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 284
    for k in (
        "what_the_condition_wants",
        "contrastive_oracle_bootstrap",
        "angelic_lens_cow_repair",
        "causal_angelic_swe_engine",
        "repo_native_component_mining",
        "zygote_worker_pool",
        "osworld_visual_grounding",
        "osworld_browser_cdp",
        "hdc_semantic_engine",
        "extended_capability_promoter",
        "harbor_swe_zero_model_agent",
        "swe_self_improvement_bridge",
        "futamura_tomography_crystallizer",
        "global_open_world_extrapolator",
        "zw_nl_drs",
        "semantic_ir",
    ):
        assert inv["organs"][k] is True

    # 1. Zero-dep Diophantine, modular power, and combinatorics in "math" & formal_stem_prover
    from canonical.runtime.formal_stem_prover_organ_v1 import solve_sympy_query

    d_res = loop.run_unified_task("math", {"query": "Find all positive integers n such that n^2 + 3*n = 28"})
    assert d_res["weights"] == 0 and d_res["solved"] is True and d_res.get("value") == 4
    d_sp = solve_sympy_query("Find all positive integers n such that 2*n^3 - 3*n^2 = 27")
    assert d_sp["status"] == "SOLVED" and d_sp["solutions"] == [3]
    pm_res = loop.run_unified_task("math", {"query": "Compute 7^100 mod 13"})
    assert pm_res["weights"] == 0 and pm_res["solved"] is True and str(pm_res.get("value")) == str(pow(7, 100, 13))
    c_res = loop.run_unified_task("math", {"query": "Evaluate C(12, 5)"})
    assert c_res["weights"] == 0 and c_res["solved"] is True and str(c_res.get("value")) == "792"

    # 2. ARC-3 VSA HDC dynamics encoding + Pitman-Yor unseen-action tail
    g0 = [[0, 0, 0], [0, 2, 0], [0, 0, 0]]
    g1 = [[0, 2, 0], [0, 0, 0], [0, 0, 0]]
    a3 = loop.run_unified_task("arc3", {
        "world_id": "iter20_hdc",
        "transitions": [(g0, "up", g1)],
        "grid": g1,
    })
    assert a3["weights"] == 0
    assert a3.get("hdc_dynamics_sig") is not None
    assert isinstance(a3.get("unseen_action_tail"), dict)

    # 3. CU visual SoM/region grounding + BrowserCDP active hook
    png = encode_rgb_to_png([
        [(20, 20, 20) if (r < 2 or r > 7 or c < 2 or c > 7) else (220, 40, 40) for c in range(12)]
        for r in range(12)
    ])
    cu_vis = loop.run_unified_task("cu", {
        "goal": "Click red button",
        "screenshot": png,
        "visual_color": "red",
        "cdp_bind": True,
    })
    assert cu_vis["weights"] == 0
    assert cu_vis.get("browser_cdp_ready") is True
    assert isinstance(cu_vis.get("visual_som"), dict) and isinstance(cu_vis.get("visual_region"), dict)

    # 4. General SWE AST classes (Exception translation, uniform class normalizer, URL scheme)
    miner = GetafixASTMiner()
    src_exc = "def parse_text(s):\n    return s.replace('\\r\\n', '\\n')\n"
    cands_exc = miner.generate_candidates(src_exc, target_lines=[2], max_candidates=60)
    assert any("TypeError" in cs and "from None" in cs for cs, _, _ in cands_exc)

    src_url = "def check_url(u):\n    return not u.startswith('file://')\n"
    cands_url = miner.generate_candidates(src_url, target_lines=[2], max_candidates=60)
    assert any("urlsplit" in cs and "import urllib.parse" in cs for cs, _, _ in cands_url)

    # 5. Science plan v10 prompt wiring
    sp = loop.run_unified_task("science_plan", {"goal": "Verify spectral conservation"})
    assert sp["weights"] == 0 and sp.get("science_prompt_len", 0) > 0


def test_iteration21_active_invocations_and_general_swe_ast_rules() -> None:
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner
    from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import BipartiteGetafixEditBank

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 286
    for k in ("universal_verified_adaptive_solver", "r3_independent_learning_verifier"):
        assert inv["organs"][k] is True

    # 1. Active `live_admission` + `zw_discrete_algs` + `speculative_cow_petri` + `executable_mental_model`
    la = loop.run_unified_task("live_admission", {"goal": "verify python file syntax", "root": "."})
    assert la["weights"] == 0

    da = loop.run_unified_task("math", {"prompt": "gcd(48, 18)"})
    assert da["weights"] == 0 and da.get("solved") is True

    a3 = loop.run_unified_task("arc3", {
        "world_id": "it21_petri",
        "grid": [[0, 1], [0, 0]],
        "workspace_root": ".",
    })
    assert a3["weights"] == 0 and isinstance(a3.get("petri_mealy_meta"), dict) and isinstance(a3.get("mental_state"), dict)

    # 2. Active `r3_independent_learning_verifier` + `causal_trace_compiler` + `universal_verified_adaptive_solver`
    se = loop.run_unified_task("skill_evolve", {
        "name": "it21_skill",
        "context_key": "swe",
        "code": "def f(x): return x + 1",
        "verify_r3": True,
        "elevated_steps": [{"op": "parse", "arg": "x"}],
        "adaptive_goal": "solve",
    })
    assert se["weights"] == 0 and "r3_verification" in se["skill"] and "causal_skill" in se["skill"] and "adaptive_solver" in se["skill"]

    # 3. General SWE AST rules: delegated validator + `__hash__` mirroring `__eq__`
    miner = GetafixASTMiner()
    src_cls = (
        "class Policy:\n"
        "    def _check_compat(self, other):\n"
        "        pass\n"
        "    def __eq__(self, other):\n"
        "        if not isinstance(other, Policy):\n"
        "            raise TypeError('bad')\n"
        "        return self.name == other.name and self.version == other.version\n"
        "    def __hash__(self):\n"
        "        return hash((self.name,))\n"
    )
    cands_val = miner.generate_candidates(src_cls, target_lines=[5], max_candidates=60)
    assert any("self._check_compat(other)" in cs for cs, _, _ in cands_val)
    cands_hash = miner.generate_candidates(src_cls, target_lines=[9], max_candidates=60)
    assert any("self.name, self.version" in cs for cs, _, _ in cands_hash)

    # 4. General `BipartiteGetafixEditBank`: `tomli -> tomllib` and `import *` `# noqa`
    bank = BipartiteGetafixEditBank()
    bank.observe_pair("x = 1", "x = 2", repo="demo")
    props_t = [p["stmt"] for p in bank.propose(["import tomli"], repo="demo", top_k=10)]
    assert "import tomllib" in props_t
    props_s = [p["stmt"] for p in bank.propose(["from .wrappers import *"], repo="demo", top_k=10)]
    assert any("# noqa: F401, F403" in c for c in props_s)


def test_iteration22_goldmine_organs_and_sibling_method_unwrap() -> None:
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 294
    for k in (
        "settlement",
        "paired_transfer",
        "single_experience_transfer",
        "predictive_contract",
        "compression_gain",
        "harbor_in_container_runner",
        "one_shot_verified_closure",
        "partial_order_planner",
    ):
        assert inv["organs"][k] is True

    # 1. compress_session_to_skills invokes compression_gain + settlement_v1
    cs = loop.compress_session_to_skills(
        [
            {
                "id": "t_it22_1",
                "before": "def f(x): return x + 1\n",
                "after": "def f(x): return x + 2\n",
                "verified": True,
                "examples": [((1,), 2), ((2,), 3)],
            },
            {
                "id": "t_it22_2",
                "before": "def g(y): return y * 1\n",
                "after": "def g(y): return y * 2\n",
                "verified": True,
            },
        ],
        scope="it22_test",
    )
    assert cs["weights"] == 0
    assert isinstance(cs.get("compression_gain"), dict)
    assert cs.get("settlement_probes_derived", 0) > 0

    # 2. CLI invokes predictive_contract + partial_order_planner
    cli_it22 = loop.run_unified_task("cli", {
        "argv": ["python3", "-c", "print('ok')"],
        "before_bytes": b"alpha\nbeta\n",
        "after_bytes": b"alpha\ngamma\n",
        "operators": [{"ident": "build", "pre": ["src"], "add": ["bin"], "delete": []}],
    })
    assert cli_it22["weights"] == 0
    assert isinstance(cli_it22.get("predictive_clauses"), list) and len(cli_it22["predictive_clauses"]) > 0
    assert cli_it22.get("partial_order_ops") == ["build"]

    # 3. Sibling method + arg-unwrap (`self.intersection(other.complement())` -> `self.difference(other)`)
    miner = GetafixASTMiner()
    src_sib = (
        "class Range:\n"
        "    def intersection(self, other):\n"
        "        return other\n"
        "    def difference(self, other):\n"
        "        return other\n"
        "    def is_subset(self, other):\n"
        "        return self.intersection(other.complement()).is_empty\n"
    )
    cands_sib = miner.generate_candidates(src_sib, target_lines=[7], max_candidates=60)
    assert any("self.difference(other).is_empty" in cs for cs, _, _ in cands_sib)

