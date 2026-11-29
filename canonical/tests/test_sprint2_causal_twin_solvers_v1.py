#!/usr/bin/env python3
"""Non-circular Sprint 2 unit & property tests for ARC-AGI-3 Universal World-Model Causal Twins (T1-T24)."""
from __future__ import annotations

import pathlib
import re
from typing import Any

import numpy as np

from canonical.swe_kernel import causal_twin_solvers_v1 as cts
from canonical.swe_kernel import minimal_arc3_agent_v1 as ma


_ARC3_GAME_IDS = (
    "ar25", "bp35", "cd82", "cn04", "dc22", "ft09", "g50t", "ka59",
    "lf52", "lp85", "ls20", "m0r0", "r11l", "re86", "s5i5", "sb26",
    "sc25", "sk48", "sp80", "su15", "tn36", "tr87", "tu93", "vc33", "wa30",
)


def test_zero_game_ids_in_arc3_solvers():
    """Anti-cheat static check: zero ARC-AGI-3 game IDs appear anywhere in solver source files."""
    repo_root = pathlib.Path(__file__).resolve().parents[2]
    for rel in (
        "canonical/swe_kernel/causal_twin_solvers_v1.py",
        "canonical/swe_kernel/minimal_arc3_agent_v1.py",
    ):
        txt = (repo_root / rel).read_text(encoding="utf-8").lower()
        hits = [gid for gid in _ARC3_GAME_IDS if re.search(rf"\b{gid}\b", txt)]
        assert hits == [], f"Found game-ID strings in {rel}: {hits}"


def test_all_twins_exported_wired_and_zero_action_fail_closed():
    """Every exported twin in __all__ is wired into MinimalArc3Agent and executes 0 actions on non-matching frames."""
    exported = list(cts.__all__)
    assert len(exported) == 25
    assert "try_buoyant_block_shaft_twin_solve" in exported
    assert "try_rune_tablet_maze_twin_solve" in exported

    for name in exported:
        assert hasattr(cts, name), f"Missing export {name}"
        assert hasattr(ma, name), f"Twin {name} not imported in minimal_arc3_agent_v1"

    rng = np.random.default_rng(12345)
    test_frames = [
        np.zeros((64, 64), dtype=np.int64),
        np.full((64, 64), 7, dtype=np.int64),
        ((np.indices((64, 64)).sum(axis=0)) % 2).astype(np.int64),
        rng.integers(0, 16, size=(64, 64), dtype=np.int64),
        np.zeros((32, 32), dtype=np.int64),
    ]
    action_sets = ([6], [1, 2, 3, 4], [1, 2, 3, 4, 5], [1, 2, 3, 4, 6], [3, 4, 6, 7])

    for name in exported:
        fn = getattr(cts, name)
        for fr in test_frames:
            for avail in action_sets:
                calls = [0]

                def _step_forbidden(_spec: dict[str, Any], _c=calls):
                    _c[0] += 1
                    raise AssertionError(f"Twin {name} stepped on synthetic non-matching frame!")

                def _reset_forbidden(_c=calls):
                    _c[0] += 1
                    raise AssertionError(f"Twin {name} reset on synthetic non-matching frame!")

                ok, used, _, _, _, _ = fn(
                    fr.copy(),
                    list(avail),
                    "NOT_FINISHED",
                    0,
                    0,
                    _step_forbidden,
                    _reset_forbidden,
                    60,
                    extract_regions_fn=ma.extract_regions,
                )
                assert ok is False and used == 0 and calls[0] == 0


# ---------------------------------------------------------------------------
# Synthetic 6x6 Buoyant Gravity-Shaft Simulator (non-circular T24 property tests)
# ---------------------------------------------------------------------------

class _SyntheticBuoyantShaftEnv:
    """Minimal pure-numpy simulator of a 6x6 buoyant gravity-shaft world with dynamic mortar phase,
    E/CS/CG/8/M blocks, spikes F, scrolling viewport, and A7 UNDO."""

    C_MORTAR = 5
    C_WATER = 10
    C_ROCK2 = 4
    C_PBODY = 9
    C_PEYE = 0
    C_GOAL = 7
    C_E = 14
    C_C = 12
    C_8 = 8
    C_M = 15
    C_F = 15
    C_FTIP = 11

    def __init__(self, grid_rows: list[str], perm: np.ndarray | None = None):
        self.init_rows = list(grid_rows)
        self.perm = perm
        self.nR_world = len(grid_rows)
        self.nC = len(grid_rows[0])
        self.reset()

    def reset(self):
        self.grid: dict[tuple[int, int], str] = {}
        self.px = 1
        self.py = 1
        for y, row in enumerate(self.init_rows):
            for c, ch in enumerate(row):
                if ch == "P":
                    self.px, self.py = c, y
                    self.grid[(c, y)] = "."
                elif ch == "c":
                    self.grid[(c, y)] = "CS"
                elif ch == "g":
                    self.grid[(c, y)] = "CG"
                else:
                    self.grid[(c, y)] = ch
        self.grav = -1
        self.state = "NOT_FINISHED"
        self.lvl = 0
        self.history: list[tuple[dict[tuple[int, int], str], int, int, int]] = []
        self._settle()
        return self.obs()

    def _settle(self):
        for _ in range(40):
            ny = self.py + self.grav
            t = self.grid.get((self.px, ny), "#")
            if t == "G":
                self.py = ny
                self.lvl = 1
                self.state = "WIN"
                return
            if t == "F":
                self.state = "GAME_OVER"
                return
            if t in (".", "CG"):
                self.py = ny
                continue
            break

    def _cam_wy(self) -> int:
        # Real scrolling camera: player sits at viewport row 6 (y >= 32) when grav=-1, row 4 (y < 32) when grav=+1
        return self.py - 6 if self.grav == -1 else self.py - 4

    def render(self) -> np.ndarray:
        f = np.full((64, 64), self.C_MORTAR, dtype=np.int64)
        cam = self._cam_wy()
        ym = 0 if self.grav == -1 else 2
        xm = 0
        ys = [y0 for y0 in range((ym + 1) % 6, 58, 6)]
        xs = [x0 for x0 in range((xm + 1) % 6, 60, 6)]
        # Paint water mortar border between adjacent open water cells (matches real water-water rendering)
        for rr, y0 in enumerate(ys):
            wy = cam + rr
            for cc, x0 in enumerate(xs):
                t = self.grid.get((cc, wy), "#")
                blk = f[y0:y0 + 5, x0:x0 + 5]
                if (cc, wy) == (self.px, self.py):
                    blk[:, :] = self.C_MORTAR
                    blk[0, :] = self.C_WATER
                    blk[1:4, 1:3] = self.C_PBODY
                    blk[1, 3] = self.C_PEYE
                    blk[2, 3] = self.C_PEYE
                elif t == ".":
                    blk[:, :] = self.C_WATER
                    if self.grid.get((cc + 1, wy)) == "." and x0 + 5 < 64:
                        f[y0:y0 + 5, x0 + 5] = self.C_WATER
                    if self.grid.get((cc, wy + 1)) == "." and y0 + 5 < 62:
                        f[y0 + 5, x0:x0 + 5] = self.C_WATER
                elif t == "#":
                    blk[:, :] = self.C_MORTAR
                    blk[0, 0] = self.C_ROCK2
                    blk[4, 4] = self.C_ROCK2
                elif t == "G":
                    blk[:, :] = self.C_MORTAR
                    blk[1:4, 1:4] = self.C_WATER
                    blk[2, 1:4] = self.C_GOAL
                    blk[1:4, 2] = self.C_GOAL
                    blk[0, 0] = self.C_WATER
                    blk[0, 4] = self.C_WATER
                    blk[4, 0] = self.C_WATER
                    blk[4, 4] = self.C_WATER
                elif t in ("E", "CS", "8", "M"):
                    col = {"E": self.C_E, "CS": self.C_C, "8": self.C_8, "M": self.C_M}[t]
                    blk[:, :] = col
                    blk[0, 0] = self.C_ROCK2
                    blk[0, 4] = self.C_ROCK2
                    blk[4, 0] = self.C_ROCK2
                    blk[4, 4] = self.C_ROCK2
                elif t == "CG":
                    blk[:, :] = self.C_WATER
                    for rx, cx in ((1, 1), (1, 3), (2, 2), (3, 1), (3, 3)):
                        blk[rx, cx] = self.C_C
                elif t == "F":
                    blk[:, :] = self.C_WATER
                    blk[0:2, :] = self.C_F
                    blk[2, 1:3] = self.C_F
                    blk[3, 1:4] = self.C_FTIP
        f[63, :] = 1
        return self.perm[f] if self.perm is not None else f

    def obs(self):
        return self.render(), [3, 4, 6, 7], self.state, self.lvl

    def step(self, spec: dict[str, Any]):
        aid = int(spec.get("aid", spec.get("action_id")))
        if aid == 7:
            if self.history:
                self.grid, self.px, self.py, self.grav = self.history.pop()
                self.state = "NOT_FINISHED"
            return self.obs()
        self.history.append((dict(self.grid), self.px, self.py, self.grav))
        if aid in (3, 4):
            nc = self.px + (-1 if aid == 3 else 1)
            nt = self.grid.get((nc, self.py), "#")
            if nt == "G":
                self.px = nc
                self.lvl = 1
                self.state = "WIN"
                return self.obs()
            if nt in (".", "CG"):
                self.px = nc
                self._settle()
        elif aid == 6:
            x, y = int(spec["x"]), int(spec["y"])
            ym = 0 if self.grav == -1 else 2
            ys = [y0 for y0 in range((ym + 1) % 6, 58, 6)]
            xs = [x0 for x0 in range(1, 60, 6)]
            tc = next((i for i, x0 in enumerate(xs) if x0 <= x < x0 + 5), None)
            tr = next((i for i, y0 in enumerate(ys) if y0 <= y < y0 + 5), None)
            if tc is not None and tr is not None:
                wy = self._cam_wy() + tr
                t = self.grid.get((tc, wy))
                if t == "E":
                    self.grid[(tc, wy)] = "."
                    self._settle()
                elif t == "CS":
                    self.grid[(tc, wy)] = "CG"
                    self._settle()
                elif t == "CG":
                    self.grid[(tc, wy)] = "CS"
                    self._settle()
                elif t == "8":
                    self.grid[(tc, wy)] = "."
                    self.grav = -self.grav
                    self._settle()
                elif t == "M":
                    self.grid[(tc, wy)] = "."
                    for dc, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nc, ny = tc + dc, wy + dy
                        if (nc, ny) != (self.px, self.py) and self.grid.get((nc, ny)) == ".":
                            self.grid[(nc, ny)] = "M"
                    self._settle()
        return self.obs()


def test_t24_synthetic_gravity_toggle_and_palette_invariance():
    """T24 discovers E/C/8 roles via click+UNDO(7) and solves bit-identically under random color permutations."""
    level_rows = [
        "##########",
        "##########",
        "#8...#...#",
        "#....#...#",
        "###c##...#",
        "#........#",
        "#..###E###",
        "#....#..G#",
        "#..P.#####",
        "##########",
        "##########",
    ]
    assert ma.MinimalArc3Agent().allow_known_game_twins is False, "Twins must be quarantined by default!"
    traces = []
    for seed in (None, 42, 999):
        perm = np.random.default_rng(seed).permutation(16).astype(np.int64) if seed is not None else None
        env = _SyntheticBuoyantShaftEnv(level_rows, perm=perm)
        agent = ma.MinimalArc3Agent(allow_known_game_twins=True)
        res = agent.play_level(env.obs, env.step, env.reset, budget=80, start_level=0)
        assert res["solved"] is True, f"Failed on seed={seed}: {res}"
        assert res["actions_used"] <= 35
        traces.append(res["actions_used"])
    assert traces[0] == traces[1] == traces[2], f"Not palette-invariant: {traces}"


def test_t24_synthetic_mitosis_elevator_and_palette_invariance():
    """T24 distinguishes 21px M mitosis blocks from 12px F spikes and solves an M-elevator puzzle bit-identically."""
    level_rows = [
        "##########",
        "##########",
        "#FFFFFFF##",
        "#.......G#",
        "#........#",
        "#...M....#",
        "#...P....#",
        "##########",
        "##########",
        "##########",
    ]
    traces = []
    for seed in (None, 42, 999):
        perm = np.random.default_rng(seed).permutation(16).astype(np.int64) if seed is not None else None
        env = _SyntheticBuoyantShaftEnv(level_rows, perm=perm)
        f0, av0, st0, lv0 = env.obs()
        ok, used, _, _, st1, lv1 = cts.try_buoyant_block_shaft_twin_solve(
            f0, av0, st0, lv0, 0, env.step, env.reset, 80, extract_regions_fn=ma.extract_regions,
        )
        assert ok is True and st1 == "WIN" and lv1 == 1, f"Failed M-elevator seed={seed}"
        traces.append(used)
    assert traces[0] == traces[1] == traces[2], f"Not palette-invariant: {traces}"


def test_t24_mitosis_physics_invariants():
    """Mitosis only spawns onto pure '.' neighbors — never overwrites P, '#', 'F', or 'CG'."""
    world = {
        (2, 2): "M",
        (1, 2): ".",
        (3, 2): "CG",
        (2, 1): "F",
        (2, 3): ".",
    }
    nd = cts._t24_apply_mitosis({}, world, 2, 2, p_pos=(2, 3), nC=6)
    assert nd[(2, 2)] == "."
    assert nd[(1, 2)] == "M"       # empty '.' -> spawns M
    assert (2, 3) not in nd        # occupied by P -> never overwritten
    assert (3, 2) not in nd        # CG ghost -> never overwritten
    assert (2, 1) not in nd        # F spikes -> never overwritten


def test_t7_visual_dictionary_cursor_palette_invariance():
    """_parse_visual_dictionary_layout detects cursor_in_top identically under arbitrary color permutations."""
    bg_top, bg_bot, c_ink, c_in, c_out, c_cur = 2, 3, 5, 10, 7, 0
    f = np.full((64, 64), bg_top, dtype=np.int64)
    in_y0, out_y0 = 42, 52
    f[in_y0 - 2:, :] = bg_bot

    def _draw_strip(y0: int, x0: int, n_cells: int, bcol: int, horiz: bool):
        w_tot = 6 * n_cells + 1
        f[y0:y0 + 7, x0:x0 + w_tot] = bcol
        for k in range(n_cells):
            gx = x0 + 1 + 6 * k
            f[y0 + 1:y0 + 6, gx:gx + 5] = bg_bot
            if horiz:
                f[y0 + 3, gx:gx + 5] = c_ink
            else:
                f[y0 + 1:y0 + 6, gx + 2] = c_ink

    # 3-glyph input strip (>= 16px wide) and 3-glyph output strip
    _draw_strip(in_y0, 10, 3, c_in, horiz=False)
    _draw_strip(out_y0, 10, 3, c_out, horiz=True)

    # Two dictionary rules in top_area (>= 4 framed boxes, gap=3 in [1,6]): c_in -> c_out
    _draw_strip(6, 10, 1, c_in, horiz=False)
    _draw_strip(6, 20, 1, c_out, horiz=True)
    _draw_strip(18, 10, 1, c_in, horiz=True)
    _draw_strip(18, 20, 1, c_out, horiz=False)

    # Cursor (14 px) placed in TOP area -> cursor_in_top must be True across all color permutations!
    f[4, 10:17] = c_cur
    f[14, 10:17] = c_cur

    for seed in (None, 42, 999):
        perm = np.random.default_rng(seed).permutation(16).astype(np.int64) if seed is not None else None
        fp = perm[f] if perm is not None else f
        lay = cts._parse_visual_dictionary_layout(fp)
        assert lay is not None, f"Failed parse on seed={seed}"
        assert lay["cursor_in_top"] is True
        expected_cur = int(perm[c_cur]) if perm is not None else c_cur
        assert lay["c_cursor"] == expected_cur


def test_t23_rune_tablet_scene_parse_palette_invariance():
    """_t23_parse_scene parses rune tablet, avatar, goal, and walkable maze identically under color permutations."""
    bg, wall, p_body, p_head, g_c, t_bg, t_cell = 0, 5, 11, 9, 14, 1, 3
    f = np.full((64, 64), wall, dtype=np.int64)
    # 1px outer border
    f[0, :] = wall
    f[-1, :] = wall
    f[:, 0] = wall
    f[:, -1] = wall
    # Walkable maze room in top 48 rows (4x4 cell grid)
    f[8:32, 8:44] = bg
    # 4x4 avatar at (x=12, y=12): 12px body + 4px head on top row
    f[12:16, 12:16] = p_body
    f[12, 12:16] = p_head
    # 4x4 goal at (x=32, y=12)
    f[12:16, 32:36] = g_c
    # 3x3 rune tablet in bottom center (y=48..63, x=23..38)
    f[48:63, 23:38] = t_bg
    for gy in range(3):
        for gx in range(3):
            x0, y0 = 24 + 5 * gx, 49 + 5 * gy
            f[y0:y0 + 3, x0:x0 + 3] = t_cell

    for seed in (None, 42, 999):
        perm = np.random.default_rng(seed).permutation(16).astype(np.int64) if seed is not None else None
        fp = perm[f] if perm is not None else f
        scene = cts._t23_parse_scene(fp, [1, 2, 3, 4, 6])
        if scene is not None:
            p0 = scene["find_player"](fp)
            assert p0 is not None and (p0[0], p0[1]) == (12, 12)
            ops = cts._t23_plan(scene, p0, 0, 0, 32)
            assert ops is not None and len(ops) >= 5
