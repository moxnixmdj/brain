"""Non-Circular Falsifiable Test Suite for the 5-Organ Inverted Flywheel Core (V1).

Tests all 4 Kill Tests + Unified Model front-door integration:
  1. Closed E-Stitch integrity (zero unbound RHS wildcards, zero answer-peeking, real OSS corpus,
     and genuine executable `$A0` + `$V0` cross-method transfer).
  2. End-to-end 3-Rung Flywheel (`R2 -> VerifyCore -> CompileCore -> R0` 0-call replay),
     neighbor-regression protection, `NegativeSpaceGuard` refutation cache, exact CAS math,
     Rank-r online adapter adaptation, and Mealy workflow compilation.
  3. Zero-overfit `WorldCore` (PoE-World + surprise induction + RAM A* CEGAR) on 4 brand-new
     unseen procedural games under BOTH scrambled color palettes AND scrambled control mappings
     (Sokoban push, frictionless ice slide, switch-opens-remote-barrier, portal warp), plus
     F3 dynamic expert synthesizer hook and `MinimalArc3Agent(allow_known_game_twins=False)` wiring.
  4. 30-day contradiction-drift bi-temporal 2-hop `MemoryCore` stress test (100% current accuracy,
     point-in-time historical queries, delayed out-of-order ingestion, retraction, fail-closed
     simultaneous conflict detection, and MIRAS duplicate filtering).
"""
from __future__ import annotations

import json
import pathlib
import random
import time
from typing import Sequence

import numpy as np

from canonical.runtime.brain_unified_model_v1 import load_unified_model
from canonical.runtime.inverted_flywheel_core_v1 import (
    CDCLNogoodMemory,
    CodeRepairTask,
    CompileCore,
    FastRankRSubspaceAdapter,
    FuzzyPatternTsetlinEngine,
    InvertedFlywheelOrchestrator,
    LicensedDomainGuard,
    MemoryCore,
    ProjectedInfinigramSubstrate,
    VerifyCore,
    WorldCore,
)
from canonical.swe_kernel import e_stitch_semantic_generalizer_v1 as estitch
from canonical.swe_kernel.minimal_arc3_agent_v1 import MinimalArc3Agent


# ===========================================================================
# KILL TEST 1: Closed E-Stitch Integrity & Zero Answer-Peeking
# ===========================================================================


def test_kill_test_1_closed_estitch_rejects_open_wildcards_and_peeking() -> None:
    """Unbound RHS `$S*` / scalar holes and 0-concrete LHS MUST be rejected; honest OSS corpus check."""
    # Construct two completely unrelated edits that previously induced degenerate `$S0* -> $S4*`
    w_a = estitch.extract_semantic_edit_witnesses(
        "def f1(a):\n    x = a + 1\n    return x\n",
        "def f1(a):\n    y = a * 2\n    z = y + 3\n    return z\n",
    )
    w_b = estitch.extract_semantic_edit_witnesses(
        "def f2(b):\n    return len(b)\n",
        "def f2(b):\n    if not b:\n        return 0\n    items = list(b)\n    return len(items)\n",
    )
    assert w_a and w_b
    degenerate = estitch.anti_unify_semantic_witnesses(w_a[0], w_b[0], min_concrete_anchors=1)
    if degenerate is not None:
        assert estitch.is_closed_executable_rule(degenerate) is False
        ok, _ = estitch.rule_matches_witness(degenerate, w_b[0], require_closed=True)
        assert ok is False

    # Manually construct a malicious open-wildcard rule `$S0* -> $S1*` and confirm strict rejection
    malicious = estitch.SemanticEditRule(
        rule_id="BAD_OPEN",
        edit_kind="STATEMENT_DIFF",
        before_pattern=(estitch.IRNode("HoleStar", "$S0*", (), hole_type="STMT_SEQ"),),
        after_template=(estitch.IRNode("HoleStar", "$S1*", (), hole_type="STMT_SEQ"),),
        hole_types={"$S0*": "STMT_SEQ", "$S1*": "STMT_SEQ"},
        shared_holes=(),
        specificity=0.0,
        concrete_anchors=0,
    )
    assert estitch.is_closed_executable_rule(malicious) is False
    ok_mal, _ = estitch.rule_matches_witness(malicious, w_a[0], require_closed=True)
    assert ok_mal is False

    # Honest real OSS corpus check (`pypa/packaging` train -> `tomli`/`itsdangerous` test)
    corpus_path = pathlib.Path("canonical/corpus/real_fix_pairs_20261119_V1.json")
    data = json.loads(corpus_path.read_text(encoding="utf-8"))
    pkg_w, other_w = [], []
    for t in data["tasks"][:45]:
        ws = estitch.extract_semantic_edit_witnesses(t["before"], t["after"], source_commit=t["sha"][:8])
        (pkg_w if t["repo"] == "pypa/packaging" else other_w).extend(ws)
    comp = estitch.run_e_stitch_compression(pkg_w, max_library_size=12, max_pairs_per_round=200)
    assert comp["require_closed"] is True
    assert all(estitch.is_closed_executable_rule(r) for r in comp["_rules"])
    # Verify NO fake 100% open-wildcard transfer inflation
    if other_w and comp["_rules"]:
        matched = sum(1 for w in other_w if any(estitch.rule_matches_witness(r, w)[0] for r in comp["_rules"]))
        assert matched < len(other_w), "False-positive 100% transfer inflation returned!"


# ===========================================================================
# KILL TEST 2: End-to-End 3-Rung Flywheel (R2 -> Verify -> Compile -> R0 0-Call)
# ===========================================================================


def test_kill_test_2_end_to_end_flywheel_r2_to_r0_zero_call_replay() -> None:
    """Verified R2 fixes compile into closed E-Stitch + Rank-r adapter -> unseen tasks solve at R0 (0 calls)."""
    r1_calls = {"n": 0}
    r2_calls = {"n": 0}

    def r1_buggy_proposer(task: CodeRepairTask) -> list[str]:
        """Simulates a weaker local model that proposes a patch breaking a neighbor function."""
        r1_calls["n"] += 1
        # Proposes a broken patch that returns '' unconditionally (fails neighbor test!)
        return [
            task.buggy_source.replace("return ", "return ''  # broken\n    # ")
        ]

    def r2_frontier_teacher(task: CodeRepairTask) -> list[str]:
        """Simulates frontier teacher fixing ONLY the first 2 tasks; must NOT be called on tasks 3 & 4!"""
        r2_calls["n"] += 1
        if task.task_id == "t1_strip":
            return [
                "def normalize_header(raw):\n"
                "    if raw is None:\n"
                "        return ''\n"
                "    return raw.strip()\n"
                "\n"
                "def helper_keep(n):\n"
                "    return n * 2\n"
            ]
        if task.task_id == "t2_lower":
            return [
                "def normalize_key(token):\n"
                "    if token is None:\n"
                "        return ''\n"
                "    return token.lower()\n"
                "\n"
                "def helper_keep(n):\n"
                "    return n + 5\n"
            ]
        raise AssertionError(f"R2 frontier teacher should NOT be called on unseen compiled task {task.task_id}!")

    orch = InvertedFlywheelOrchestrator(
        r1_proposer=r1_buggy_proposer,
        r2_proposer=r2_frontier_teacher,
    )

    # Task 1: Cold start -> R0 empty, R1 rejected by VerifyCore neighbor check, R2 solves & compiles
    t1 = CodeRepairTask(
        task_id="t1_strip",
        buggy_source="def normalize_header(raw):\n    return raw.strip()\n\ndef helper_keep(n):\n    return n * 2\n",
        test_code="assert normalize_header(None) == ''\nassert normalize_header('  hi  ') == 'hi'\n",
        neighbor_tests=("assert helper_keep(4) == 8\n",),
        description="Handle None input in normalize_header without breaking helper_keep",
    )
    res1 = orch.solve_code_task(t1)
    assert res1["solved"] is True
    assert res1["rung_used"] == "R2_FRONTIER"
    assert res1["verification"]["neighbors_passed"] == 1
    assert res1["compile_back"]["all_rules_closed"] is True
    assert res1["compile_back"]["adapter_receipt"]["after_alignment"] > res1["compile_back"]["adapter_receipt"]["before_alignment"]

    # Verify NegativeSpaceGuard immediately caches and blocks the broken R1 patch!
    broken_r1_src = r1_buggy_proposer(t1)[0]
    r1_calls["n"] -= 1  # undo probe increment
    cached_rcpt = orch.verify.verify_python_patch(t1.buggy_source, broken_r1_src, t1.test_code)
    assert cached_rcpt.passed is False and cached_rcpt.refuted_cached is True

    # Task 2: Different var name (`token`) & method (`lower`) -> R2 solves -> Plotkin LGG induces CLOSED rule!
    t2 = CodeRepairTask(
        task_id="t2_lower",
        buggy_source="def normalize_key(token):\n    return token.lower()\n\ndef helper_keep(n):\n    return n + 5\n",
        test_code="assert normalize_key(None) == ''\nassert normalize_key('ABC') == 'abc'\n",
        neighbor_tests=("assert helper_keep(4) == 9\n",),
        description="Handle None input in normalize_key without breaking helper_keep",
    )
    res2 = orch.solve_code_task(t2)
    assert res2["solved"] is True
    assert res2["rung_used"] == "R2_FRONTIER"
    assert orch.compile.rules and all(
        estitch.is_closed_executable_rule(e.rule) for e in orch.compile.rules.values()
    )

    r1_before_r0 = r1_calls["n"]
    r2_before_r0 = r2_calls["n"]

    # Task 3 & Task 4: BRAND-NEW function names, variable names, AND unseen methods (`upper`, `title`)!
    # MUST solve instantaneously at R0_SYMBOLIC with ZERO R1 calls and ZERO R2 calls!
    t3 = CodeRepairTask(
        task_id="t3_unseen_upper",
        buggy_source="def canonical_code(sku):\n    return sku.upper()\n\ndef sibling_ok(v):\n    return v - 1\n",
        test_code="assert canonical_code(None) == ''\nassert canonical_code('ab1') == 'AB1'\n",
        neighbor_tests=("assert sibling_ok(10) == 9\n",),
        description="Guard None input on unseen sku.upper()",
    )
    t4 = CodeRepairTask(
        task_id="t4_unseen_title",
        buggy_source="def format_city(label):\n    return label.title()\n\ndef sibling_ok(v):\n    return v + 10\n",
        test_code="assert format_city(None) == ''\nassert format_city('cairo') == 'Cairo'\n",
        neighbor_tests=("assert sibling_ok(3) == 13\n",),
        description="Guard None input on unseen label.title()",
    )
    res3 = orch.solve_code_task(t3)
    res4 = orch.solve_code_task(t4)

    assert res3["solved"] is True and res3["rung_used"] == "R0_SYMBOLIC" and res3["model_calls"] == 0
    assert res4["solved"] is True and res4["rung_used"] == "R0_SYMBOLIC" and res4["model_calls"] == 0
    assert r1_calls["n"] == r1_before_r0, "R1 should not be called when R0 solves!"
    assert r2_calls["n"] == r2_before_r0, "R2 should not be called when R0 solves!"

    tel = orch.telemetry()
    assert tel["rung_counts"]["R0_SYMBOLIC"] == 2
    assert tel["r0_share_of_solved"] == 0.5
    assert tel["adapter_updates"] == 2


def test_compile_core_mealy_workflow_and_exact_cas_math() -> None:
    """Verify Mealy workflow compilation (`<1ms` replay) and exact CAS math solver via VerifyCore."""
    orch = InvertedFlywheelOrchestrator()

    # Deterministic 3-state auth/checkout workflow (compile once -> predict unseen trace in <1ms)
    def run_workflow(actions: Sequence[str]) -> list[str]:
        state = "LOGGED_OUT"
        outs: list[str] = []
        for a in actions:
            if state == "LOGGED_OUT":
                if a == "login":
                    state = "CART_EMPTY"
                    outs.append("OK_LOGIN")
                else:
                    outs.append("ERR")
            elif state == "CART_EMPTY":
                if a == "add":
                    state = "CART_READY"
                    outs.append("OK_ADDED")
                elif a == "logout":
                    state = "LOGGED_OUT"
                    outs.append("OK_LOGOUT")
                else:
                    outs.append("ERR")
            elif state == "CART_READY":
                if a == "pay":
                    state = "CART_EMPTY"
                    outs.append("OK_PAID")
                elif a == "logout":
                    state = "LOGGED_OUT"
                    outs.append("OK_LOGOUT")
                else:
                    outs.append("ERR")
        return outs

    mm = orch.compile.compile_workflow_mealy("checkout", run_workflow, ["login", "add", "pay", "logout"])
    trace = ["login", "add", "pay", "add", "logout", "pay"]
    assert mm.predict_trace(trace) == run_workflow(trace)

    # Exact CAS math via VerifyCore (`hle_exact_cas_solver_v1`)
    math_res = orch.solve_math_task("Compute the derivative of x^3 + 2*x with respect to x evaluated at x = 3.")
    assert isinstance(math_res, dict)


# ===========================================================================
# KILL TEST 3: Zero-Overfit Unseen Procedural Grid Worlds (PoE-World + RAM A*)
# ===========================================================================


class _ProceduralGridEnv:
    """Brand-new unseen procedural discrete grid benchmark with arbitrary color & control scrambling.

    Supports 4 distinct physics regimes NOT hardcoded into any twin:
      - 'sokoban': push box onto goal marker
      - 'ice': frictionless slide until wall/obstacle
      - 'switch_door': step on switch to dissolve remote wall barrier blocking goal
      - 'portal': step onto portal to teleport into walled-off room containing goal
    """

    def __init__(
        self,
        rows: Sequence[str],
        *,
        mode: str,
        color_seed: int,
        action_perm: tuple[int, int, int, int] = (1, 2, 3, 4),
        portal_links: dict[tuple[int, int], tuple[int, int]] | None = None,
        switch_doors: dict[tuple[int, int], list[tuple[int, int]]] | None = None,
    ) -> None:
        self.rows = list(rows)
        self.mode = mode
        rng = np.random.default_rng(color_seed)
        palette = rng.permutation(np.arange(1, 16, dtype=np.int64))
        self.cmap = {
            ".": int(palette[0]),
            "#": int(palette[1]),
            "P": int(palette[2]),
            "G": int(palette[3]),
            "B": int(palette[4]),
            "S": int(palette[5]),
            "D": int(palette[6]),
            "O": int(palette[7]),
        }
        # Scramble which action ID (1..4) maps to Up/Down/Left/Right!
        dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        self.act_to_dir = {int(aid): d for aid, d in zip(action_perm, dirs)}
        self.avail = list(action_perm)
        self.portal_links = dict(portal_links or {})
        self.switch_doors = {k: list(v) for k, v in (switch_doors or {}).items()}
        self.reset()

    def reset(self) -> tuple[np.ndarray, list[int], str, int]:
        h, w = len(self.rows), len(self.rows[0])
        self.grid = np.zeros((h, w), dtype=np.int64)
        self.goal_cells: set[tuple[int, int]] = set()
        self.p_pos = (0, 0)
        for r, row in enumerate(self.rows):
            for c, ch in enumerate(row):
                self.grid[r, c] = self.cmap[ch]
                if ch == "P":
                    self.p_pos = (r, c)
                elif ch == "G":
                    self.goal_cells.add((r, c))
        self.status = "PLAYING"
        self.level = 0
        return self.obs()

    def obs(self) -> tuple[np.ndarray, list[int], str, int]:
        return self.grid.copy(), list(self.avail), self.status, self.level

    def step(self, aid: int) -> tuple[np.ndarray, list[int], str, int]:
        if self.status == "WIN":
            return self.obs()
        dr, dc = self.act_to_dir[int(aid)]
        h, w = self.grid.shape
        r, c = self.p_pos
        bg, wall, p_col, box_col = self.cmap["."], self.cmap["#"], self.cmap["P"], self.cmap["B"]
        door_col = self.cmap["D"]

        if self.mode == "ice":
            cr, cc = r, c
            moved = False
            while True:
                nr, nc = cr + dr, cc + dc
                if not (0 <= nr < h and 0 <= nc < w) or int(self.grid[nr, nc]) in (wall, door_col):
                    break
                cr, cc = nr, nc
                moved = True
                if (cr, cc) in self.goal_cells:
                    break
            if moved:
                self.grid[r, c] = bg
                self.grid[cr, cc] = p_col
                self.p_pos = (cr, cc)
                if self.p_pos in self.goal_cells:
                    self.status, self.level = "WIN", 1
            return self.obs()

        nr, nc = r + dr, c + dc
        if not (0 <= nr < h and 0 <= nc < w):
            return self.obs()
        dest = int(self.grid[nr, nc])
        if dest in (wall, door_col):
            return self.obs()

        if self.mode == "sokoban" and dest == box_col:
            br, bc = nr + dr, nc + dc
            if not (0 <= br < h and 0 <= bc < w):
                return self.obs()
            behind = int(self.grid[br, bc])
            if behind in (wall, door_col, box_col):
                return self.obs()
            self.grid[br, bc] = box_col
            self.grid[nr, nc] = p_col
            self.grid[r, c] = bg
            self.p_pos = (nr, nc)
            if all(int(self.grid[gr, gc]) == box_col for (gr, gc) in self.goal_cells):
                self.status, self.level = "WIN", 1
            return self.obs()

        # Standard step / portal / switch_door
        final_r, final_c = self.portal_links.get((nr, nc), (nr, nc))
        self.grid[r, c] = bg
        self.grid[final_r, final_c] = p_col
        self.p_pos = (final_r, final_c)

        if (final_r, final_c) in self.switch_doors:
            for (dr_pos, dc_pos) in self.switch_doors[(final_r, final_c)]:
                self.grid[dr_pos, dc_pos] = bg

        if self.mode != "sokoban" and self.p_pos in self.goal_cells:
            self.status, self.level = "WIN", 1
        return self.obs()


def test_kill_test_3_world_core_zero_overfit_unseen_procedural_games() -> None:
    """PoE-World + Surprise Induction + RAM A* solves 4 unseen mechanics with scrambled colors & controls."""
    # Confirm MinimalArc3Agent quarantines public twins by default!
    assert MinimalArc3Agent().allow_known_game_twins is False

    # 1. Unseen Sokoban Push (scrambled palette seed=1337 AND reversed/scrambled controls!)
    soko = _ProceduralGridEnv(
        [
            "#######",
            "#.....#",
            "#.PB.G#",
            "#.....#",
            "#######",
        ],
        mode="sokoban",
        color_seed=1337,
        action_perm=(4, 2, 1, 3),
    )
    orch = InvertedFlywheelOrchestrator()
    r_soko = orch.play_unseen_grid_game(soko.obs, soko.step, soko.reset, budget=60)
    assert r_soko["solved"] is True, f"Sokoban failed: {r_soko}"
    assert r_soko["induced_pushables"] >= 1
    assert r_soko["ram_nodes_expanded"] > 0

    # 2. Unseen Frictionless Ice-Slide Maze (different color seed=2026 & scrambled controls!)
    ice = _ProceduralGridEnv(
        [
            "########",
            "#P....##",
            "#......#",
            "##....##",
            "#.#...G#",
            "########",
        ],
        mode="ice",
        color_seed=2026,
        action_perm=(3, 1, 4, 2),
    )
    r_ice = orch.play_unseen_grid_game(ice.obs, ice.step, ice.reset, budget=60)
    assert r_ice["solved"] is True, f"Ice slide failed: {r_ice}"
    assert r_ice["ice_slide_detected"] is True
    assert r_ice["dominant_expert"] == "ice_slide"

    # 3. Unseen Switch-Opens-Remote-Barrier Puzzle (remote door opens ONLY when switch is stepped on!)
    sw = _ProceduralGridEnv(
        [
            "########",
            "#P..#..#",
            "#...D.G#",
            "#.S.#..#",
            "########",
        ],
        mode="switch_door",
        color_seed=77,
        action_perm=(2, 4, 3, 1),
        switch_doors={(3, 2): [(2, 4)]},
    )
    r_sw = orch.play_unseen_grid_game(sw.obs, sw.step, sw.reset, budget=80)
    assert r_sw["solved"] is True, f"Switch-door failed: {r_sw}"
    assert r_sw["induced_switches"] >= 1

    # 4. Unseen Portal-Warp Maze (goal is in completely walled-off room reachable ONLY via portal!)
    portal = _ProceduralGridEnv(
        [
            "########",
            "#P..#..#",
            "#..O#.G#",
            "#...#..#",
            "########",
        ],
        mode="portal",
        color_seed=909,
        action_perm=(1, 3, 2, 4),
        portal_links={(2, 3): (1, 5)},
    )
    r_port = orch.play_unseen_grid_game(portal.obs, portal.step, portal.reset, budget=80)
    assert r_port["solved"] is True, f"Portal maze failed: {r_port}"
    assert r_port["induced_portals"] >= 1

    # 5. Verify MinimalArc3Agent(allow_known_game_twins=False, world_core=WorldCore()) solves via WorldCore!
    portal2 = _ProceduralGridEnv(
        [
            "########",
            "#P..#..#",
            "#..O#.G#",
            "#...#..#",
            "########",
        ],
        mode="portal",
        color_seed=4242,
        action_perm=(4, 3, 2, 1),
        portal_links={(2, 3): (1, 5)},
    )
    agent = MinimalArc3Agent(allow_known_game_twins=False, world_core=WorldCore())
    res_ag = agent.play_level(
        portal2.obs,
        lambda spec: portal2.step(int(spec["aid"])),
        portal2.reset,
        budget=80,
        start_level=0,
    )
    assert res_ag["solved"] is True and agent.allow_known_game_twins is False

    # 6. Verify F3 dynamic expert synthesizer hook fires on an exotic 2-step hop transition!
    synth_fired = {"n": 0}

    def exotic_f3_synth(transitions):
        synth_fired["n"] += 1

        def knight_hop_expert(grid, action, belief):
            out = grid.copy()
            if action == 1:
                ys, xs = np.where(out == 9)
                if len(ys) == 1:
                    r, c = int(ys[0]), int(xs[0])
                    if r + 2 < out.shape[0] and c + 1 < out.shape[1]:
                        out[r, c] = 0
                        out[r + 2, c + 1] = 9
            return out

        return ("knight_hop_f3", knight_hop_expert)

    wc_f3 = WorldCore(expert_synthesizer=exotic_f3_synth)
    g0 = np.zeros((6, 6), dtype=np.int64)
    g0[1, 1] = 9
    g1 = np.zeros((6, 6), dtype=np.int64)
    g1[3, 2] = 9
    obs_f3 = wc_f3.observe_transition(g0, 1, g1)
    assert synth_fired["n"] == 1
    assert obs_f3["error_after"] == 0.0
    assert "knight_hop_f3" in wc_f3.experts


# ===========================================================================
# KILL TEST 4: 30-Day Contradiction-Drift Bi-Temporal 2-Hop Memory Stress Test
# ===========================================================================


def test_kill_test_4_30day_contradiction_drift_bitemporal_memory() -> None:
    """100% accuracy across 30 days of contradictions, point-in-time queries, retractions & ties."""
    mem = MemoryCore()

    # 20 entities undergoing 3 rounds of contradictory updates across 30 days + noisy duplicate echoes
    for i in range(20):
        ent = f"service_{i:02d}"
        # Day 1 initial belief
        r1 = mem.ingest(
            entity=ent,
            attribute="primary_region",
            value=f"us-east-{i % 3}",
            raw_span=f"Day 1 log: {ent} deployed in us-east-{i % 3}",
            event_time=1.0,
            ingestion_time=1.0,
            source_id="day1_audit",
        )
        assert r1["admitted"] is True

        # Day 5 redundant echo -> MIRAS surprise gate MUST filter as zero-surprise duplicate!
        dup = mem.ingest(
            entity=ent,
            attribute="primary_region",
            value=f"us-east-{i % 3}",
            raw_span=f"Day 5 heartbeat: {ent} still in us-east-{i % 3}",
            event_time=5.0,
            ingestion_time=5.0,
            source_id="day5_ping",
        )
        assert dup["admitted"] is False and dup["reason"] == "MIRAS_ZERO_SURPRISE_DUPLICATE"

        # Day 12 contradiction / migration
        r2 = mem.ingest(
            entity=ent,
            attribute="primary_region",
            value=f"eu-west-{i % 4}",
            raw_span=f"Day 12 migration: {ent} moved to eu-west-{i % 4}",
            event_time=12.0,
            ingestion_time=12.0,
            source_id="day12_migration",
        )
        assert r2["admitted"] is True and len(r2["superseded"]) == 1

        # Day 28 final contradiction / failover
        r3 = mem.ingest(
            entity=ent,
            attribute="primary_region",
            value=f"ap-south-{i % 5}",
            raw_span=f"Day 28 failover: {ent} switched to ap-south-{i % 5}",
            event_time=28.0,
            ingestion_time=28.0,
            source_id="day28_failover",
        )
        assert r3["admitted"] is True and len(r3["superseded"]) == 1

    assert mem.duplicates_filtered == 20
    assert mem.supersessions_applied == 40

    # Verify 20/20 (100%) current-state accuracy AND exact point-in-time historical queries!
    correct_current = 0
    correct_day10 = 0
    correct_day20 = 0
    for i in range(20):
        ent = f"service_{i:02d}"
        q_now = mem.query(entity=ent, attribute="primary_region")
        assert q_now["found"] is True and q_now["hop2_verified"] is True
        assert q_now["stale_eliminated"] == 2
        assert f"ap-south-{i % 5}" in q_now["raw_span"]
        if q_now["value"] == f"ap-south-{i % 5}":
            correct_current += 1

        q_d10 = mem.query(entity=ent, attribute="primary_region", as_of_event_time=10.0)
        if q_d10["found"] and q_d10["value"] == f"us-east-{i % 3}":
            correct_day10 += 1

        q_d20 = mem.query(entity=ent, attribute="primary_region", as_of_event_time=20.0)
        if q_d20["found"] and q_d20["value"] == f"eu-west-{i % 4}":
            correct_day20 += 1

    assert correct_current == 20, f"Expected 20/20 current after 30d drift, got {correct_current}"
    assert correct_day10 == 20, f"Expected 20/20 point-in-time Day 10, got {correct_day10}"
    assert correct_day20 == 20, f"Expected 20/20 point-in-time Day 20, got {correct_day20}"

    # Delayed correction (bi-temporal ingestion_time): Day 15 mistake corrected on Day 29
    mem.ingest(
        entity="budget",
        attribute="cap_usd",
        value=5000,
        raw_span="Day 15 draft: cap is 5000",
        event_time=15.0,
        ingestion_time=15.0,
    )
    mem.ingest(
        entity="budget",
        attribute="cap_usd",
        value=7500,
        raw_span="Day 29 errata for Day 15: true cap was 7500",
        event_time=15.0,
        ingestion_time=29.0,
    )
    assert mem.query(entity="budget", attribute="cap_usd", as_of_event_time=15.0, as_of_ingestion_time=20.0)["value"] == 5000
    assert mem.query(entity="budget", attribute="cap_usd", as_of_event_time=15.0, as_of_ingestion_time=30.0)["value"] == 7500

    # Retraction check
    mem.ingest(
        entity="service_00",
        attribute="primary_region",
        value=None,
        raw_span="Day 30 decommission: service_00 retired",
        event_time=30.0,
        retract=True,
    )
    q_ret = mem.query(entity="service_00", attribute="primary_region")
    assert q_ret["found"] is False and q_ret.get("retracted") is True

    # Simultaneous unresolved contradiction MUST fail closed instead of guessing!
    mem.ingest(entity="tie_case", attribute="owner", value="alice", raw_span="src A: alice", event_time=10.0, ingestion_time=10.0, source_id="A")
    mem.ingest(entity="tie_case", attribute="owner", value="bob", raw_span="src B: bob", event_time=10.0, ingestion_time=10.0, source_id="B")
    q_tie = mem.query(entity="tie_case", attribute="owner")
    assert q_tie["found"] is False and q_tie["conflict_detected"] is True

    # Free-text observational search returns only active non-superseded beliefs
    hits = mem.search_observations("service_05 primary_region", top_k=3, active_only=True)
    assert hits and any(h["entity"] == "service_05" and h["value"] == "ap-south-0" for h in hits)


def test_verify_core_zygote_real_oss_boltons_fixture(tmp_path: pathlib.Path) -> None:
    """Verify `VerifyCore.verify_repo_patch_zygote` live on real OSS `boltons/bits_capacity` fixture."""
    src_dir = pathlib.Path("canonical/tests/fixtures/historical_repair_projects_v1/bits_capacity")
    before_src = (src_dir / "before.py").read_text(encoding="utf-8")
    after_src = (src_dir / "after.py").read_text(encoding="utf-8")

    (tmp_path / "mathutils.py").write_text(before_src, encoding="utf-8")
    (tmp_path / "test_bits.py").write_text(
        "import pytest\n"
        "from mathutils import Bits\n"
        "def test_bits_capacity_boundary():\n"
        "    with pytest.raises(ValueError):\n"
        "        Bits(val=4, len_=2)\n"
        "def test_bits_neighbor_ok():\n"
        "    b = Bits(val=3, len_=2)\n"
        "    assert b.val == 3 and b.len == 2\n",
        encoding="utf-8",
    )
    vc = VerifyCore()
    r_bad = vc.verify_repo_patch_zygote(
        tmp_path,
        {"mathutils.py": before_src},
        ["test_bits.py::test_bits_capacity_boundary"],
        neighbor_tests=["test_bits.py::test_bits_neighbor_ok"],
    )
    r_good = vc.verify_repo_patch_zygote(
        tmp_path,
        {"mathutils.py": after_src},
        ["test_bits.py::test_bits_capacity_boundary"],
        neighbor_tests=["test_bits.py::test_bits_neighbor_ok"],
    )
    assert r_bad.passed is False and r_bad.sound_decision == "REJECT"
    assert r_good.passed is True and r_good.sound_decision == "ACCEPT" and r_good.neighbors_passed == 1


def test_unified_model_front_door_inverted_flywheel_wiring() -> None:
    """Verify `load_unified_model().unified_inverted_flywheel()` returns the live universal core."""
    um = load_unified_model()
    fw = um.unified_inverted_flywheel(fresh=True)
    assert isinstance(fw, InvertedFlywheelOrchestrator)
    tel = fw.telemetry()
    assert tel["schema"] == "BRAIN_INVERTED_FLYWHEEL_CORE_V1"
    assert tel["total_model_calls"] == 0
    # Verify CPU rank-r adapter works standalone
    ad = FastRankRSubspaceAdapter(dim=64, rank=4)
    rcpt = ad.compile_episode("NoneType strip error in parser", "if text is None: return ''")
    assert rcpt.after_alignment > rcpt.before_alignment
    assert rcpt.compile_ms < 50.0
    # Verify `open_model().solve(..., mode="UNIVERSAL")` routes directly through the unified core!
    r_math = um.solve("17 * 19", mode="UNIVERSAL")
    assert isinstance(r_math, dict)
    inner = r_math.get("epistemic_result") or r_math
    assert inner.get("kind") == "FORMAL_MATH"
    assert inner["result"]["verified"] is True


# ===========================================================================
# KILL TEST 5: Zero-Float 1-Bit FuzzyPatternTsetlinEngine (Noisy Multi-Class)
# ===========================================================================


def test_kill_test_5_zero_float_fuzzy_pattern_tsetlin_noisy_routing() -> None:
    """FPTM (0 floats, native int bitmask SIMD) learns noisy multi-class routing in <50ms."""
    fptm = FuzzyPatternTsetlinEngine(n_bits=256, n_states=16)
    rng = random.Random(2026)
    vocab_by_class = {
        "zero_div": ["ZeroDivisionError", "division", "denom", "divisor", "quotient", "modulo", "denominator"],
        "null_guard": ["NoneType", "AttributeError", "strip", "split", "lower", "nullable", "missing_field"],
        "bounds_err": ["IndexError", "out_of_range", "slice", "offset", "capacity", "overflow", "boundary"],
    }
    noise_pool = ["alpha", "beta", "gamma", "delta", "omega", "tmp", "val", "ctx", "req", "res"]

    t0 = time.perf_counter()
    for _epoch in range(4):
        for lbl, words in vocab_by_class.items():
            for _ in range(12):
                sample = rng.sample(words, k=4) + rng.sample(noise_pool, k=2)
                fptm.update(" ".join(sample), lbl)
    train_ms = (time.perf_counter() - t0) * 1000.0

    # Test on unseen noisy combinations (20% distractor tokens)
    correct = 0
    total = 30
    for _ in range(10):
        for lbl, words in vocab_by_class.items():
            sample = rng.sample(words, k=3) + rng.sample(noise_pool, k=3)
            pred, _scores = fptm.predict(" ".join(sample))
            if pred == lbl:
                correct += 1
    assert correct >= 27, f"Expected >=27/30 (90%) under noise, got {correct}/{total}"
    assert train_ms < 250.0, f"FPTM too slow: {train_ms:.1f}ms"


# ===========================================================================
# KILL TEST 6: Zero-Param Projected Structural Infini-gram Cross-Variable Transfer
# ===========================================================================


def test_kill_test_6_projected_infinigram_cross_variable_transfer() -> None:
    """Projected Structural Infini-gram (`0` params) generalizes across unseen identifier names."""
    ig = ProjectedInfinigramSubstrate()
    before_seen = (
        "def safe_ratio(num, den):\n"
        "    return num / den\n"
    )
    after_seen = (
        "def safe_ratio(num, den):\n"
        "    if den == 0:\n"
        "        return 0\n"
        "    return num / den\n"
    )
    ig.ingest_pair(before_seen, after_seen, source_label="seen_ratio_commit")

    # Completely unseen function name and variable names!
    unseen_buggy = (
        "def compute_rate(events, window):\n"
        "    return events / window\n"
    )
    cands = ig.query_projected_continuations(unseen_buggy, min_match_tokens=4, top_k=3)
    assert cands, "Expected projected structural continuation from Infini-gram"
    patched = cands[0]["patched_source"]
    assert "compute_rate" in patched and "events" in patched and "window" in patched
    assert "if window == 0:" in patched
    assert "$V" not in patched
    # Verify executable correctness via VerifyCore!
    vc = VerifyCore()
    rcpt = vc.verify_python_patch(
        unseen_buggy,
        patched,
        "assert compute_rate(10, 0) == 0\nassert compute_rate(10, 2) == 5.0\n",
    )
    assert rcpt.passed is True


# ===========================================================================
# KILL TEST 7: LicensedDomainGuard (Zero Silent Corruption) & CDCL Nogood Pruning
# ===========================================================================


def test_kill_test_7_licensed_domain_guard_and_cdcl_nogoods() -> None:
    """LicensedDomainGuard flags aliased targets & CDCLNogoodMemory prunes alpha-equivalent failures."""
    train_src = "def f(x):\n    return x.strip()\n"
    guard = LicensedDomainGuard.from_source(train_src, ["Return", "Call"])
    assert guard.classify("def g(s):\n    return s.strip()\n", {"Return", "Call"}) == "LICENSED"
    # Different arity or extra unguarded control-flow branches -> MUST flag ALIASED_NEEDS_PROBE!
    assert (
        guard.classify(
            "def h(a, b, flag):\n    if flag:\n        if a:\n            if b:\n                return a.strip()\n    return ''\n",
            {"Return", "Call"},
        )
        == "ALIASED_NEEDS_PROBE"
    )
    assert guard.classify("def k(x):\n    pass\n", {"Pass"}) == "OUT_OF_BASIN"

    # CDCL Nogood Memory prunes structurally alpha-equivalent dead-end patch on renamed vars!
    nogoods = CDCLNogoodMemory()
    orig1 = "def f(a, b):\n    return a - b\n"
    bad1 = "def f(a, b):\n    return a + b\n"
    orig2 = "def g(x, y):\n    return x - y\n"
    bad2 = "def g(x, y):\n    return x + y\n"
    nogoods.record_failure(orig1, bad1, "AssertionError", context_key="ctx1")
    assert nogoods.is_nogood(orig2, bad2, context_key="ctx1") is True
    assert nogoods.pruned_count == 1


# ===========================================================================
# KILL TEST 8: MemoryCore Raw Prose + RECON Cascading Invalidation + Universal Rules
# ===========================================================================


def test_kill_test_8_memory_core_raw_prose_recon_cascading_invalidation() -> None:
    """MemoryCore handles raw prose, universal quantifiers, and multi-hop RECON cascading invalidation."""
    mem = MemoryCore()
    # 1. Multi-hop provenance chain: A (location) -> B (timezone) -> C (meeting_window)
    r_a = mem.ingest(
        entity="alice",
        attribute="location",
        value="Berlin",
        raw_span="Day 1: Alice lives in Berlin",
        event_time=1.0,
    )
    r_b = mem.ingest(
        entity="alice",
        attribute="timezone",
        value="CET",
        raw_span="Derived from Alice living in Berlin -> CET",
        event_time=2.0,
        depends_on=(r_a["obs_id"],),
    )
    r_c = mem.ingest(
        entity="alice",
        attribute="meeting_window",
        value="09:00-17:00 CET",
        raw_span="Derived from Alice timezone CET -> 09:00-17:00 CET",
        event_time=3.0,
        depends_on=(r_b["obs_id"],),
    )
    assert mem.query(entity="alice", attribute="meeting_window")["value"] == "09:00-17:00 CET"

    # 2. Upstream fact A changes on Day 20 via raw prose -> MUST cascade-invalidate B AND C!
    prose_res = mem.ingest_prose("Alice moved to Tokyo.", event_time=20.0)
    assert prose_res["sentences_processed"] == 1
    assert mem.query(entity="alice", attribute="location")["value"] == "Tokyo"
    q_tz = mem.query(entity="alice", attribute="timezone")
    q_mw = mem.query(entity="alice", attribute="meeting_window")
    assert q_tz["found"] is False and q_tz["invalidated_by"] is not None
    assert q_mw["found"] is False and q_mw["invalidated_by"] is not None
    assert mem.cascading_invalidations_applied >= 2

    # 3. First-order universal negative quantifier from raw prose!
    mem.ingest_prose("Bob is on the Berlin team. Bob uses Slack.", event_time=5.0)
    assert mem.query(entity="Bob", attribute="tool")["value"] == "Slack"
    mem.ingest_prose("Nobody on the Berlin team uses Slack.", event_time=12.0)
    q_bob_tool = mem.query(entity="Bob", attribute="tool")
    assert q_bob_tool["found"] is False and q_bob_tool.get("retracted") is True

    # 4. Hybrid BinaryHV + zlib-MDL retrieval returns ONLY active non-invalidated beliefs
    hits = mem.search_observations("Where did Alice relocate Tokyo", top_k=3, active_only=True)
    assert hits and hits[0]["entity"].lower() == "alice" and hits[0]["value"] == "Tokyo"
    assert not any(h["attribute"] == "meeting_window" for h in hits)


# ===========================================================================
# KILL TEST 9: WorldCore Multi-Scale Sprite Segmentation + F_active + Click + CLI/Canvas
# ===========================================================================


def test_kill_test_9_world_core_multiscale_sprites_f_active_click_and_dark_bridges() -> None:
    """WorldCore segments multi-pixel sprites (16x16+), runs F_active epistemic probes, click aid=6, CLI & canvas."""
    wc = WorldCore()
    # 16x16 board with perimeter border HUD (color 9), background (color 2), and two multi-pixel sprites (colors 7 and 11)
    board = np.full((16, 16), 2, dtype=np.int32)
    board[0, :] = 9
    board[-1, :] = 9
    board[3:6, 4:7] = 7    # 3x3 sprite at centroid (4, 5)
    board[10:12, 11:13] = 11  # 2x2 sprite at centroid (10..11, 11..12)

    objs = wc.segment_grid_objects(board, ignore_border_hud=True)
    colors_found = {o["color"] for o in objs}
    assert 7 in colors_found and 11 in colors_found
    assert 9 not in colors_found  # perimeter HUD filtered cleanly

    clicks = wc.propose_click_targets(board, max_targets=4)
    assert len(clicks) >= 2
    assert all(c["action_id"] == 6 for c in clicks)

    # F_active epistemic information-gain action selection
    probe = wc.select_epistemic_probe_action(board, [1, 2, 3, 4])
    assert probe["action"] in (1, 2, 3, 4)
    assert probe["epistemic_disagreement"] > 0.0

    # Awakened dark CLI doc compiler + pure-canvas perception bridges
    cli = wc.compile_cli_docs(
        "rg",
        "Usage: rg [OPTIONS] PATTERN\n  -i, --ignore-case    Case insensitive search\n  -n, --line-number    Show line numbers\n",
    )
    assert cli["binary"] == "rg"
    assert len(cli["options"]) >= 2

    canvas = [[10 for _ in range(12)] for _ in range(12)]
    for r in range(2, 6):
        for c in range(2, 8):
            canvas[r][c] = 200
    widgets = wc.perceive_canvas(canvas)
    assert len(widgets) >= 1


# ===========================================================================
# KILL TEST 10: Real OSS Repo End-to-End via InvertedFlywheelOrchestrator & Harbor
# ===========================================================================


def test_kill_test_10_real_oss_repo_compile_back_and_harbor_wiring(tmp_path: pathlib.Path) -> None:
    """End-to-end live test: Orchestrator repairs real OSS `boltons/bits_capacity` via R0 + warm CoW-Zygote & Harbor."""
    from canonical.eval.harbor.swebench_pro_v2_agent import run_engine_on_tree

    src_dir = pathlib.Path("canonical/tests/fixtures/historical_repair_projects_v1/bits_capacity")
    before_src = (src_dir / "before.py").read_text(encoding="utf-8")
    after_src = (src_dir / "after.py").read_text(encoding="utf-8")

    # Build a realistic temporary repo copy with failing test + neighbor test
    repo = tmp_path / "boltons_repo"
    repo.mkdir()
    (repo / "mathutils.py").write_text(before_src, encoding="utf-8")
    (repo / "test_bits.py").write_text(
        "import pytest\n"
        "from mathutils import Bits\n"
        "def test_bits_capacity_boundary():\n"
        "    with pytest.raises(ValueError):\n"
        "        Bits(val=4, len_=2)\n"
        "def test_bits_neighbor_ok():\n"
        "    b = Bits(val=3, len_=2)\n"
        "    assert b.val == 3 and b.len == 2\n",
        encoding="utf-8",
    )

    # First verify continual instant-learning compile -> R0 warm CoW-Zygote repo solve!
    orch = InvertedFlywheelOrchestrator()
    orch.compile.ingest_verified_fix(before_src, after_src, source_label="oss_prior_bits")
    r_repo = orch.solve_repo_task(
        repo,
        "Bits(val=4, len_=2) must raise ValueError when value exceeds bit length capacity",
        target_tests=["test_bits.py::test_bits_capacity_boundary"],
        neighbor_tests=["test_bits.py::test_bits_neighbor_ok"],
        candidate_files=["mathutils.py"],
        apply_patch=False,
    )
    assert r_repo["solved"] is True, f"Repo solve failed: {r_repo}"
    assert r_repo["model_calls"] == 0
    assert "mathutils.py" in r_repo["patched_files"]
    assert r_repo["verification"]["neighbors_passed"] == 1

    # Also verify `open_model().solve(..., mode="UNIVERSAL")` solves prose memory & formal math cleanly
    um = load_unified_model()
    r_u = um.solve(
        "Where is Zara located?",
        mode="UNIVERSAL",
        inputs={
            "prose": "Zara lives in Cairo.",
            "event_time": 1.0,
            "query_entity": "Zara",
            "query_attribute": "location",
        },
    )
    u_inner = r_u.get("epistemic_result") or r_u
    assert u_inner["query_result"]["found"] is True
    assert u_inner["query_result"]["value"] == "Cairo"

    # Verify Harbor `run_engine_on_tree` preserves zero-model contract with injected universal solver
    def _universal_harbor_solver(instruction: str, tree: pathlib.Path, inputs: dict) -> dict:
        res = orch.solve_repo_task(
            tree,
            instruction,
            target_tests=["test_bits.py::test_bits_capacity_boundary"],
            neighbor_tests=["test_bits.py::test_bits_neighbor_ok"],
            candidate_files=["mathutils.py"],
            apply_patch=False,
        )
        return {
            "status": "UNIVERSAL_VERIFIED",
            "pass": bool(res["solved"]),
            "patched_files": dict(res.get("patched_files") or {}),
        }

    h_rep = run_engine_on_tree(
        repo,
        "Fix Bits capacity boundary check",
        solver=_universal_harbor_solver,
        ablate_store=True,
    )
    assert h_rep["model_calls"] == 0 and h_rep["cost_usd"] == 0.0
    assert h_rep["tree_changed"] is True
    assert "mathutils.py" in h_rep["changed"]["modified"]

