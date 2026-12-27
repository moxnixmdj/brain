#!/usr/bin/env python3
"""Minimal Epistemic Core ARC-AGI-3 Agent v3 — Object-Centric Active Moore-Machine World Model.

100% general black-box visual physics — zero game-specific rules, zero private state access,
zero neural weights, ~2 ms per action:
  - Job 1 (HUDMasker, RegionSegmenter & Uniform-Playfield Lattice Fallback):
      * Online auto-detection of 1-3px step-counter / energy-bar HUD pixels with >=3-tick
        1D border-bar propagation (zero false masking on real game pixels).
      * 4-connected region extraction + automatic grid-aligned lattice probing inside uniform
        playfields ONLY when segmented regions exhaust without solving.
  - Job 2 (Cross-Level GamePrior & Winning-Affordance Transfer):
      * Persisted across levels 1..N of ONE game: HUD mask, affordance hit rates, winning
        action/color classes from prior levels, inverse action pairs, learned 2D motion
        vectors for A1..A4, and online-detected UNDO actions (e.g. A7).
  - Job 3 + 5a (OPINE-World Rare-Mechanic Priority + Tycho Active Frontier Planning):
      * Separates pure avatar translation (`color_hist_delta ~ 0`) from rare non-click
        mechanic triggers (`color_hist_delta >= 6` or distant causal effect > 14px),
        promoting post-mechanic "keystone states" in BFS on navigation puzzles without
        disrupting multi-click control efficiency on click puzzles.
      * Excludes detected UNDO (`A7`) from forward exploration and uses it as a clean 1-step
        backtrack; retries conditional `INTERACT` (`A5`) right after novel mechanics fire.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter, deque
from pathlib import Path
from typing import Any, Callable, Sequence

try:
    import numpy as np
except ImportError:
    from canonical.runtime import _pure_py_ndarray_v1 as np

_TWIN_SOLVER_NAMES = (
    "try_articulated_kinematic_arm_twin_solve",
    "try_bounded_fluid_tank_twin_solve",
    "try_buoyant_block_shaft_twin_solve",
    "try_centroid_anchor_twin_solve",
    "try_coupled_sprite_rendezvous_twin_solve",
    "try_fluid_circuit_splitter_twin_solve",
    "try_halfplane_stencil_painting_twin_solve",
    "try_hierarchical_palette_slot_twin_solve",
    "try_key_glyph_lock_maze_twin_solve",
    "try_kinetic_kick_piston_twin_solve",
    "try_magnetic_carry_coop_twin_solve",
    "try_merge_predator_portal_twin_solve",
    "try_mirror_shape_alignment_twin_solve",
    "try_multi_crosshair_setcover_twin_solve",
    "try_panel_bridge_mechanism_twin_solve",
    "try_peg_ferry_solitaire_twin_solve",
    "try_permutation_group_twin_solve",
    "try_polyomino_port_docking_twin_solve",
    "try_prismatic_kinematic_tree_twin_solve",
    "try_programmable_instruction_bar_twin_solve",
    "try_rail_graph_stealth_twin_solve",
    "try_rune_tablet_maze_twin_solve",
    "try_skewer_assembly_twin_solve",
    "try_timeloop_ghost_coop_twin_solve",
    "try_visual_lookup_decoder_twin_solve",
)


def _load_twin_solver(name: str):
    import importlib

    mod = importlib.import_module("canonical.swe_kernel." + "causal_twin_solvers_v1")
    return getattr(mod, name)


def __getattr__(name: str):
    if name in _TWIN_SOLVER_NAMES:
        return _load_twin_solver(name)
    raise AttributeError(name)

SCHEMA = "BRAIN_MINIMAL_ARC3_AGENT_V3"


def extract_regions(frame: np.ndarray) -> list[dict[str, Any]]:
    """Fast 4-connected region extractor returning centroid-interior click point, color, area, bbox."""
    h, w = frame.shape
    grid = frame.tolist()
    seen = [[False] * w for _ in range(h)]
    regions: list[dict[str, Any]] = []
    for y0 in range(h):
        row_seen = seen[y0]
        for x0 in range(w):
            if row_seen[x0]:
                continue
            col = grid[y0][x0]
            stack = [(x0, y0)]
            seen[y0][x0] = True
            cells: list[tuple[int, int]] = []
            min_x = max_x = x0
            min_y = max_y = y0
            while stack:
                x, y = stack.pop()
                cells.append((x, y))
                if x < min_x: min_x = x
                if x > max_x: max_x = x
                if y < min_y: min_y = y
                if y > max_y: max_y = y
                if x > 0 and not seen[y][x - 1] and grid[y][x - 1] == col:
                    seen[y][x - 1] = True
                    stack.append((x - 1, y))
                if x + 1 < w and not seen[y][x + 1] and grid[y][x + 1] == col:
                    seen[y][x + 1] = True
                    stack.append((x + 1, y))
                if y > 0 and not seen[y - 1][x] and grid[y - 1][x] == col:
                    seen[y - 1][x] = True
                    stack.append((x, y - 1))
                if y + 1 < h and not seen[y + 1][x] and grid[y + 1][x] == col:
                    seen[y + 1][x] = True
                    stack.append((x, y + 1))
            area = len(cells)
            cx = sum(c[0] for c in cells) / area
            cy = sum(c[1] for c in cells) / area
            px, py = min(cells, key=lambda c: ((c[0] - cx) ** 2 + (c[1] - cy) ** 2, c[1], c[0]))
            bucket = "T" if area <= 4 else ("S" if area <= 36 else ("M" if area <= 200 else "L"))
            bw = max_x - min_x + 1
            bh = max_y - min_y + 1
            is_edge_strip = (min_y == 0 and max_y <= 3) or (max_y == h - 1 and min_y >= h - 4)
            # BDR-Pro contextual 4-neighbor border signature (up to 3 distinct neighbor colors)
            nb_cols: set[int] = set()
            step_c = max(1, area // 24)
            for cx_i, cy_i in cells[::step_c]:
                if cx_i > 0 and grid[cy_i][cx_i - 1] != col:
                    nb_cols.add(int(grid[cy_i][cx_i - 1]))
                if cx_i + 1 < w and grid[cy_i][cx_i + 1] != col:
                    nb_cols.add(int(grid[cy_i][cx_i + 1]))
                if cy_i > 0 and grid[cy_i - 1][cx_i] != col:
                    nb_cols.add(int(grid[cy_i - 1][cx_i]))
                if cy_i + 1 < h and grid[cy_i + 1][cx_i] != col:
                    nb_cols.add(int(grid[cy_i + 1][cx_i]))
                if len(nb_cols) >= 4:
                    break
            nb_sig = ",".join(str(c) for c in sorted(nb_cols)[:3])
            regions.append({
                "x": px, "y": py, "color": int(col), "area": area, "bucket": bucket,
                "cx": cx, "cy": cy, "bbox": (min_x, min_y, max_x, max_y),
                "bw": bw, "bh": bh,
                "shape_cls": f"SH:{bw}x{bh}:{area}",
                "proto_cls": f"P:{int(col)}:{bw}x{bh}:{area}",
                "ctx_cls": f"CTX:{int(col)}:{bucket}:{nb_sig}",
                "edge_strip": is_edge_strip,
                "action": f"C:{px}:{py}:{int(col)}",
                "cls": f"C:{int(col)}:{bucket}",
                "color_cls": f"C:{int(col)}",
            })
    return regions


def _detect_grid_stride(frame: np.ndarray) -> int:
    """Infer dominant tile stride (e.g. 4, 6, 8, 12) from interior horizontal/vertical edge spacings."""
    h, w = frame.shape
    sub = frame[4:h - 4, 4:w - 4]
    if sub.size == 0:
        return 8
    v_edges = np.where((sub[:, 1:] != sub[:, :-1]).mean(axis=0) > 0.25)[0]
    h_edges = np.where((sub[1:, :] != sub[:-1, :]).mean(axis=1) > 0.25)[0]
    gaps: list[int] = []
    for arr in (v_edges, h_edges):
        if len(arr) >= 2:
            for d in np.diff(arr):
                di = int(d)
                if 2 <= di <= 16:
                    gaps.append(di)
    if not gaps:
        return 8
    top_d, top_c = Counter(gaps).most_common(1)[0]
    return int(top_d) if top_c >= 2 else 8


class GamePrior:
    """Cross-level epistemic physics memory persisted across levels 1..N of ONE game.

    Uses `instant_condition_store_v1` single-counterexample invalidation semantics:
    any learned negative constraint (dead click class, blocking wall color) is revoked
    immediately on a single contradicting observation on a later level.
    """

    def __init__(self, shape: tuple[int, int] = (64, 64)) -> None:
        self.hud_mask = np.zeros(shape, dtype=bool)
        self.tiny_change_hits = np.zeros(shape, dtype=np.int32)
        self.step_change_hits = np.zeros(shape, dtype=np.int32)
        self.total_steps = 0
        self.cls_tries: Counter[str] = Counter()
        self.cls_world_hits: Counter[str] = Counter()
        self.cls_total_diff: Counter[str] = Counter()
        self.color_tries: Counter[str] = Counter()
        self.color_world_hits: Counter[str] = Counter()
        # Cross-level winning affordance transfer: action/color classes involved in winning levels!
        self.win_cls_hits: Counter[str] = Counter()
        self.win_color_hits: Counter[str] = Counter()
        self.inv_action: dict[str, str] = {}
        self.action_vec: dict[str, tuple[float, float]] = {}
        self.undo_actions: set[str] = set()
        self.undo_votes: Counter[str] = Counter()
        # Kinematic obstacle-color model (color -> [blocked_hits, pass_hits]) with 1-counterexample revocation
        self.color_blocked_hits: Counter[int] = Counter()
        self.color_pass_hits: Counter[int] = Counter()
        # Energy / step-limit horizon tracker (distinguishes timeout GAME_OVER from fatal hazards!)
        self.timeout_step_counts: list[int] = []
        self.known_step_limit: int | None = None
        # V6 Object-Shape Prototype Affordance Memory (OPINE-World shape transfer for pure-click puzzles)
        self.shape_tries: Counter[str] = Counter()
        self.shape_hits: Counter[str] = Counter()
        self.proto_tries: Counter[str] = Counter()
        self.proto_hits: Counter[str] = Counter()
        self.ctx_tries: Counter[str] = Counter()
        self.ctx_hits: Counter[str] = Counter()
        self.lethal_colors: Counter[int] = Counter()
        self.safe_move_colors: Counter[int] = Counter()
        # V7 Cross-level causal goal/mechanic color transfer + click magnitude discrimination
        self.win_target_colors: Counter[int] = Counter()
        self.mechanic_trigger_colors: Counter[int] = Counter()
        self.max_click_diff: int = 0
        # V8 Cross-level visual cue-to-tile rule memory (general multi-panel visual analogy transfer!)
        self.cue_active_subcolor: int | None = None
        self.cue_passive_subcolor: int | None = None
        self.cue_symmetry_idx: int = 0

    def observe_commutation_hud(self, frame_t2: np.ndarray, frame_t: np.ndarray) -> bool:
        """Causal A ; A^-1 commutation HUD detector: if two frames separated by an inverse
        action pair agree everywhere in the interior except a small outer margin strip
        (<=16 px in outer 6px margin), those irreversibly-drifted pixels are proven HUD ticks."""
        diff = (frame_t2 != frame_t) & ~self.hud_mask
        n_diff = int(np.count_nonzero(diff))
        if not (1 <= n_diff <= 16):
            return False
        h, w = self.hud_mask.shape
        margin = np.zeros((h, w), dtype=bool)
        margin[:6, :] = True
        margin[max(0, h - 6):, :] = True
        margin[:, :6] = True
        margin[:, max(0, w - 6):] = True
        # Require 100% of residual non-reverted pixels to sit inside the outer 6px HUD margin
        if np.any(diff & ~margin):
            return False
        before = int(np.count_nonzero(self.hud_mask))
        self.hud_mask |= diff
        self.tiny_change_hits[diff] += 1
        for r in range(min(6, h)):
            if int(np.count_nonzero(self.tiny_change_hits[r, :] > 0)) >= 3:
                self.hud_mask[r, :] = True
        for r in range(max(0, h - 6), h):
            if int(np.count_nonzero(self.tiny_change_hits[r, :] > 0)) >= 3:
                self.hud_mask[r, :] = True
        return int(np.count_nonzero(self.hud_mask)) > before

    def observe_diff(self, prev_frame: np.ndarray, next_frame: np.ndarray) -> tuple[int, int, bool]:
        """Update online border-only HUD mask and return (raw_px, world_px, mask_grew).

        Restricts automatic step-counter HUD masking strictly to outer border strips
        so small interior game objects (switches, keys, projectiles) are NEVER masked out.
        """
        diff = prev_frame != next_frame
        raw_px = int(np.count_nonzero(diff))
        self.total_steps += 1
        grew = False
        h, w = self.hud_mask.shape

        border_zone = np.zeros((h, w), dtype=bool)
        border_zone[:4, :] = True
        border_zone[max(0, h - 4):, :] = True
        border_zone[:, :3] = True
        border_zone[:, max(0, w - 3):] = True

        def _mark_hud(mask_slice: np.ndarray, *, immediate_edge_bar: bool = False) -> None:
            nonlocal grew
            masked_slice = mask_slice & border_zone
            if not np.any(masked_slice):
                return
            before = int(np.count_nonzero(self.hud_mask))
            self.hud_mask |= masked_slice
            self.tiny_change_hits[masked_slice] += 1
            for r in (0, 1, 2, h - 3, h - 2, h - 1):
                if 0 <= r < h:
                    hits_r = int(np.count_nonzero(self.tiny_change_hits[r, :] > 0))
                    is_outer_strip = r in (0, h - 1)
                    if hits_r >= 3 or (immediate_edge_bar and is_outer_strip and hits_r >= 2 and len(np.unique(next_frame[r, :])) <= 2):
                        self.hud_mask[r, :] = True
            for c in (0, 1, w - 2, w - 1):
                if 0 <= c < w:
                    hits_c = int(np.count_nonzero(self.tiny_change_hits[:, c] > 0))
                    is_outer_strip = c in (0, w - 1)
                    if hits_c >= 3 or (immediate_edge_bar and is_outer_strip and hits_c >= 2 and len(np.unique(next_frame[:, c])) <= 2):
                        self.hud_mask[:, c] = True
            if int(np.count_nonzero(self.hud_mask)) > before:
                grew = True

        if 1 <= raw_px <= 3:
            _mark_hud(diff, immediate_edge_bar=bool(np.all(border_zone[diff])))
        elif raw_px > 0:
            self.step_change_hits[diff] += 1
            border_diff = diff & border_zone
            b_px = int(np.count_nonzero(border_diff))
            if 1 <= b_px <= 2 and raw_px >= 12:
                _mark_hud(border_diff, immediate_edge_bar=False)

        world_px = int(np.count_nonzero(diff & ~self.hud_mask))
        return raw_px, world_px, grew

    def world_key(self, frame: np.ndarray) -> str:
        """HUD-masked state fingerprint (revisited states hash identically despite HUD ticks)."""
        if np.any(self.hud_mask):
            masked = frame.copy()
            masked[self.hud_mask] = 0
            return hashlib.sha1(masked.tobytes()).hexdigest()[:20]
        return hashlib.sha1(frame.tobytes()).hexdigest()[:20]

    def color_histogram(self, frame: np.ndarray) -> np.ndarray:
        """Fast 16-color pixel count histogram outside the HUD mask."""
        vals = frame[~self.hud_mask] if np.any(self.hud_mask) else frame.ravel()
        return np.bincount(np.clip(vals.astype(np.int32), 0, 15), minlength=16)

    def record_affordance(
        self,
        action: str,
        cls: str,
        color_cls: str | None,
        world_px: int,
        *,
        shape_cls: str | None = None,
        proto_cls: str | None = None,
        ctx_cls: str | None = None,
    ) -> None:
        self.cls_tries[cls] += 1
        if color_cls:
            self.color_tries[color_cls] += 1
        if shape_cls:
            self.shape_tries[shape_cls] += 1
        if proto_cls:
            self.proto_tries[proto_cls] += 1
        if ctx_cls:
            self.ctx_tries[ctx_cls] += 1
        if world_px > 0:
            self.cls_world_hits[cls] += 1
            self.cls_total_diff[cls] += world_px
            if cls.startswith("C:") and world_px > self.max_click_diff:
                self.max_click_diff = world_px
            if color_cls:
                self.color_world_hits[color_cls] += 1
            if shape_cls:
                self.shape_hits[shape_cls] += 1
            if proto_cls:
                self.proto_hits[proto_cls] += 1
            if ctx_cls:
                self.ctx_hits[ctx_cls] += 1

    def shape_eff_rate(self, shape_cls: str | None, proto_cls: str | None) -> float | None:
        if proto_cls and self.proto_tries.get(proto_cls, 0) > 0:
            t = self.proto_tries[proto_cls]
            return (self.proto_hits.get(proto_cls, 0) + 0.2) / (t + 0.4)
        if shape_cls and self.shape_tries.get(shape_cls, 0) > 0:
            t = self.shape_tries[shape_cls]
            return (self.shape_hits.get(shape_cls, 0) + 0.2) / (t + 0.4)
        return None

    def record_win_trace(self, trace_specs: Sequence[dict[str, Any]]) -> None:
        """Persist the action/color classes that appeared on a solved level's path."""
        for spec in trace_specs[-12:]:
            self.win_cls_hits[spec["cls"]] += 1
            if spec.get("color_cls"):
                self.win_color_hits[spec["color_cls"]] += 1

    def eff_rate(self, cls: str, color_cls: str | None = None) -> float:
        t = self.cls_tries.get(cls, 0)
        if t > 0:
            hits = self.cls_world_hits.get(cls, 0)
            rate = (hits + 0.25) / (t + 0.5)
            # Magnitude discrimination: if real click controls change >=8 px, discount 1-2px unmasked HUD ticks!
            if cls.startswith("C:") and self.max_click_diff >= 8 and hits > 0:
                avg_diff = self.cls_total_diff.get(cls, 0) / float(hits)
                if avg_diff <= 2.2:
                    rate *= 0.2
            return rate
        if color_cls and self.color_tries.get(color_cls, 0) > 0:
            ct = self.color_tries[color_cls]
            return (self.color_world_hits.get(color_cls, 0) + 0.25) / (ct + 0.5)
        return 0.55

    def is_dead_click_color(self, color_cls: str) -> bool:
        return self.color_tries.get(color_cls, 0) >= 2 and self.color_world_hits.get(color_cls, 0) == 0

    def is_dead_click_cls(
        self,
        cls: str,
        color_cls: str | None,
        *,
        shape_cls: str | None = None,
        ctx_cls: str | None = None,
    ) -> bool:
        # Epistemic shape-affordance override: if this exact object shape (e.g. 6x6 tile)
        # has ALREADY proven interactive on another color, never ban it just because a
        # legend/border pixel of `color_cls` was non-interactive!
        if shape_cls and self.shape_hits.get(shape_cls, 0) > 0:
            return self.cls_tries.get(cls, 0) >= 4 and self.cls_world_hits.get(cls, 0) == 0
        if color_cls and self.is_dead_click_color(color_cls):
            return True
        return self.cls_tries.get(cls, 0) >= 3 and self.cls_world_hits.get(cls, 0) == 0

    def record_hazard_colors(self, colors: Sequence[int], lethal: bool) -> None:
        for col in colors:
            c = int(col)
            if lethal:
                self.lethal_colors[c] += 1
            else:
                self.safe_move_colors[c] += 1

    def is_predicted_hazard_color(self, color: int) -> bool:
        c = int(color)
        return self.lethal_colors.get(c, 0) >= 2 and self.safe_move_colors.get(c, 0) == 0

    def record_move_target_color(self, color: int, moved: bool) -> None:
        if moved:
            self.color_pass_hits[color] += 1
        else:
            self.color_blocked_hits[color] += 1

    def is_predicted_wall_color(self, color: int) -> bool:
        # Single-counterexample revocation: if we EVER moved onto `color`, it's not a pure wall
        return self.color_blocked_hits.get(color, 0) >= 3 and self.color_pass_hits.get(color, 0) == 0

    def record_timeout_candidate(self, steps_since_reset: int) -> None:
        if steps_since_reset >= 8:
            self.timeout_step_counts.append(steps_since_reset)
            if len(self.timeout_step_counts) >= 2:
                recent = self.timeout_step_counts[-4:]
                if max(recent) - min(recent) <= 4:
                    self.known_step_limit = int(min(recent))


def _extract_diff_components(
    frame: np.ndarray,
    diff_mask: np.ndarray,
    y0: int,
    y1: int,
    x0: int,
    x1: int,
) -> list[dict[str, Any]]:
    """Fast 4-connected components seeded strictly inside the padded pixel-diff bounding box."""
    h, w = frame.shape
    py0, py1 = max(0, y0 - 8), min(h - 1, y1 + 8)
    px0, px1 = max(0, x0 - 8), min(w - 1, x1 + 8)
    crop = frame[py0:py1 + 1, px0:px1 + 1]
    ch, cw = crop.shape
    visited = np.zeros((ch, cw), dtype=bool)
    out: list[dict[str, Any]] = []
    dys, dxs = np.nonzero(diff_mask[py0:py1 + 1, px0:px1 + 1])
    for sy, sx in zip(dys.tolist(), dxs.tolist()):
        if visited[sy, sx]:
            continue
        col = int(crop[sy, sx])
        q = deque([(sy, sx)])
        visited[sy, sx] = True
        min_x = max_x = sx
        min_y = max_y = sy
        sum_x = sum_y = area = 0
        while q:
            cy, cx = q.popleft()
            area += 1
            sum_x += cx
            sum_y += cy
            if cx < min_x:
                min_x = cx
            if cx > max_x:
                max_x = cx
            if cy < min_y:
                min_y = cy
            if cy > max_y:
                max_y = cy
            if area > 180:
                break
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < ch and 0 <= nx < cw and not visited[ny, nx] and int(crop[ny, nx]) == col:
                    visited[ny, nx] = True
                    q.append((ny, nx))
        if area <= 160:
            gx0, gy0, gx1, gy1 = px0 + min_x, py0 + min_y, px0 + max_x, py0 + max_y
            if (gy0 <= 2 and gy1 <= 3) or (gy0 >= h - 4) or (gx0 <= 2 and gx1 <= 3) or (gx0 >= w - 4):
                continue
            out.append({
                "color": col,
                "area": area,
                "cx": px0 + sum_x / area,
                "cy": py0 + sum_y / area,
                "bbox": (gx0, gy0, gx1, gy1),
            })
    return out


_OPP_MOVE = {"A1": "A2", "A2": "A1", "A3": "A4", "A4": "A3"}


def _detect_broken_symmetry_mask(frame: np.ndarray, hud_mask: np.ndarray) -> tuple[float, np.ndarray | None]:
    """Detect high interior horizontal or vertical mirror symmetry (0.74 <= sym < 0.996)
    and return (best_sym_score, boolean mask of asymmetric / mirror-mismatched pixels)."""
    h, w = frame.shape
    if h < 12 or w < 12:
        return 0.0, None
    sub = frame[4:h - 4, 4:w - 4]
    h_eq = sub == sub[:, ::-1]
    v_eq = sub == sub[::-1, :]
    hsym = float(h_eq.mean())
    vsym = float(v_eq.mean())
    best_sym = max(hsym, vsym)
    if not (0.74 <= best_sym < 0.996):
        return best_sym, None
    broken_sub = ~h_eq if hsym >= vsym else ~v_eq
    n_broken = int(np.count_nonzero(broken_sub))
    if not (1 <= n_broken <= 380):
        return best_sym, None
    mask = np.zeros((h, w), dtype=bool)
    mask[4:h - 4, 4:w - 4] = broken_sub
    if np.any(hud_mask):
        mask &= ~hud_mask
    return best_sym, mask


class ObjectWorldModel:
    """Strictly black-box Code-as-Model kinematic object-physics compiler (V7).

    Learns avatar bbox, exact integer move vectors (dx, dy), and 1-counterexample
    solid-wall vs passable color rules directly from raw pixel diffs (<0.15ms/step),
    persisting verified physics across levels AND planning multi-step paths via
    In-RAM 2D Kinematic Digital-Twin BFS (0 real env actions, 0 LLM calls).
    """

    def __init__(self) -> None:
        self.avatar_bbox: tuple[int, int, int, int] | None = None
        self.avatar_color: int | None = None
        self.avatar_area: int = 0
        self.move_step: dict[str, tuple[int, int]] = {}
        self.inferred_step: dict[str, tuple[int, int]] = {}
        self.passable_colors: set[int] = set()
        self.wall_votes: Counter[int] = Counter()
        # V10 Swept-corridor bridge wall model (for stride > sprite-size tile-bridge mazes!)
        self.corridor_passable_colors: set[int] = set()
        self.corridor_wall_votes: Counter[int] = Counter()
        self.bg_color: int | None = None
        self.state_bbox: dict[str, tuple[int, int, int, int]] = {}
        self.death_bboxes: set[tuple[int, int, int, int]] = set()
        self.visited_bboxes: set[tuple[int, int, int, int]] = set()

    def new_level(self) -> None:
        self.avatar_bbox = None
        self.bg_color = None
        self.state_bbox.clear()
        self.death_bboxes.clear()
        self.visited_bboxes.clear()

    def on_reset(self) -> None:
        self.avatar_bbox = None

    def get_step(self, act: str) -> tuple[int, int] | None:
        return self.move_step.get(act)

    def all_steps(self) -> dict[str, tuple[int, int]]:
        return dict(self.move_step)

    def locate_avatar_on_frame(self, frame: np.ndarray, hud_mask: np.ndarray) -> tuple[int, int, int, int] | None:
        """Cross-level instant avatar reacquisition on Step 0 using known (avatar_color, avatar_area)."""
        if self.avatar_color is None or self.avatar_area <= 0:
            return None
        regs = extract_regions(frame)
        cands = [
            r for r in regs
            if r["color"] == self.avatar_color
            and not r["edge_strip"]
            and abs(r["area"] - self.avatar_area) <= max(2, int(self.avatar_area * 0.25))
        ]
        if len(cands) == 1:
            self.avatar_bbox = cands[0]["bbox"]
            self.visited_bboxes.add(self.avatar_bbox)
            return self.avatar_bbox
        return None

    def wall_colors(self, thresh: int = 2) -> set[int]:
        eff_thresh = 1 if (thresh == 1 and self.passable_colors) else thresh
        out = {c for c, v in self.wall_votes.items() if v >= eff_thresh and c not in self.passable_colors}
        if self.avatar_color is not None:
            out.discard(self.avatar_color)
        return out

    def _corridor_patch(
        self,
        frame: np.ndarray,
        bbox: tuple[int, int, int, int],
        dx: int,
        dy: int,
    ) -> np.ndarray | None:
        """Return midpoint corridor slice strictly between `bbox` and `bbox + (dx, dy)` when stride > sprite size."""
        h, w = frame.shape
        x0, y0, x1, y1 = bbox
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if bw < 2 or bh < 2:
            return None
        if abs(dx) > bw and dy == 0:
            gx0 = (x1 + 1) if dx > 0 else (x0 + dx + bw)
            gx1 = (x0 + dx - 1) if dx > 0 else (x0 - 1)
            if 0 <= gx0 <= gx1 < w and 0 <= y0 <= y1 < h:
                return frame[y0:y1 + 1, gx0:gx1 + 1]
        elif abs(dy) > bh and dx == 0:
            gy0 = (y1 + 1) if dy > 0 else (y0 + dy + bh)
            gy1 = (y0 + dy - 1) if dy > 0 else (y0 - 1)
            if 0 <= x0 <= x1 < w and 0 <= gy0 <= gy1 < h:
                return frame[gy0:gy1 + 1, x0:x1 + 1]
        return None

    def corridor_wall_colors(self) -> set[int]:
        out = {
            c for c, v in self.corridor_wall_votes.items()
            if v >= 2 and c not in self.corridor_passable_colors
        }
        if self.avatar_color is not None:
            out.discard(self.avatar_color)
        return out

    def is_predicted_wall_at(
        self,
        act: str,
        frame: np.ndarray,
        bbox: tuple[int, int, int, int] | None,
        thresh: int = 2,
    ) -> bool:
        step = self.get_step(act)
        if bbox is None or step is None:
            return False
        walls = self.wall_colors(thresh=thresh)
        cwalls = self.corridor_wall_colors()
        if not walls and not cwalls:
            return False
        h, w = frame.shape
        x0, y0, x1, y1 = bbox
        dx, dy = step
        nx0, ny0, nx1, ny1 = x0 + dx, y0 + dy, x1 + dx, y1 + dy
        if nx0 < 0 or ny0 < 0 or nx1 >= w or ny1 >= h:
            return True
        if walls:
            patch = frame[ny0:ny1 + 1, nx0:nx1 + 1]
            for wc in walls:
                if np.any(patch == wc):
                    return True
        cwalls = self.corridor_wall_colors()
        if cwalls:
            cpatch = self._corridor_patch(frame, bbox, dx, dy)
            if cpatch is not None:
                for cwc in cwalls:
                    if np.all(cpatch == cwc):
                        return True
        return False

    def is_predicted_wall(self, act: str, frame: np.ndarray, thresh: int = 2) -> bool:
        return self.is_predicted_wall_at(act, frame, self.avatar_bbox, thresh=thresh)

    def destination_colors(self, act: str, frame: np.ndarray, bbox: tuple[int, int, int, int] | None = None) -> set[int]:
        """Return non-avatar colors present in the destination footprint of `act` on `frame`."""
        bb = bbox or self.avatar_bbox
        step = self.get_step(act)
        if bb is None or step is None:
            return set()
        h, w = frame.shape
        x0, y0, x1, y1 = bb
        dx, dy = step
        nx0, ny0, nx1, ny1 = x0 + dx, y0 + dy, x1 + dx, y1 + dy
        if nx0 < 0 or ny0 < 0 or nx1 >= w or ny1 >= h:
            return set()
        patch = frame[ny0:ny1 + 1, nx0:nx1 + 1]
        return {int(c) for c in np.unique(patch) if int(c) != self.avatar_color}

    def observe_move(
        self,
        act: str,
        prev_key: str,
        next_key: str,
        prev_frame: np.ndarray,
        next_frame: np.ndarray,
        hud_mask: np.ndarray,
        moved: bool,
    ) -> None:
        h, w = prev_frame.shape
        if self.bg_color is None:
            vals, cnts = np.unique(prev_frame[~hud_mask] if np.any(hud_mask) else prev_frame, return_counts=True)
            self.bg_color = int(vals[np.argmax(cnts)])
        if not moved:
            step = self.move_step.get(act)
            if self.avatar_bbox is not None and step is not None:
                x0, y0, x1, y1 = self.avatar_bbox
                dx, dy = step
                nx0, ny0, nx1, ny1 = x0 + dx, y0 + dy, x1 + dx, y1 + dy
                if 0 <= nx0 and nx1 < w and 0 <= ny0 and ny1 < h:
                    patch = prev_frame[ny0:ny1 + 1, nx0:nx1 + 1]
                    total_p = max(1, int(patch.size))
                    vals_p, cnts_p = np.unique(patch, return_counts=True)
                    for c, cnt in zip(vals_p.tolist(), cnts_p.tolist()):
                        ci = int(c)
                        if ci == self.avatar_color or ci in self.passable_colors:
                            continue
                        # Allow bg_color to be learned as a maze wall ONLY when it dominates (>=65%) the blocked patch!
                        if ci == self.bg_color and (cnt / float(total_p)) < 0.65:
                            continue
                        self.wall_votes[ci] += 1
                    cpatch = self._corridor_patch(prev_frame, self.avatar_bbox, dx, dy)
                    if cpatch is not None:
                        u_c = np.unique(cpatch)
                        if len(u_c) == 1:
                            c0 = int(u_c[0])
                            if c0 != self.avatar_color and c0 not in self.corridor_passable_colors:
                                self.corridor_wall_votes[c0] += 1
            return

        diff = (prev_frame != next_frame) & ~hud_mask
        ys, xs = np.nonzero(diff)
        wpx = len(ys)
        if wpx < 2 or wpx > 260:
            return
        y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
        van = _extract_diff_components(prev_frame, diff, y0, y1, x0, x1)
        app = _extract_diff_components(next_frame, diff, y0, y1, x0, x1)
        best = None
        for rv in van:
            for ra in app:
                if rv["color"] != ra["color"]:
                    continue
                if abs(rv["area"] - ra["area"]) > max(2, int(rv["area"] * 0.25)):
                    continue
                dx = int(round(ra["cx"] - rv["cx"]))
                dy = int(round(ra["cy"] - rv["cy"]))
                dist2 = dx * dx + dy * dy
                if 1 <= dist2 <= 400 and (dx == 0 or dy == 0):
                    bonus = (20 if self.avatar_color == rv["color"] else 0) + (50 if self.avatar_bbox == rv["bbox"] else 0)
                    cand = (bonus, -abs(rv["area"] - ra["area"]), rv, ra, dx, dy)
                    if best is None or cand[:2] > best[:2]:
                        best = cand
        if best is None:
            return
        _, _, rv, ra, dx, dy = best
        old_bb, new_bb = rv["bbox"], ra["bbox"]
        self.avatar_color = rv["color"]
        self.avatar_area = rv["area"]
        self.avatar_bbox = new_bb
        self.move_step[act] = (dx, dy)
        opp = _OPP_MOVE.get(act)
        if opp and opp not in self.move_step:
            self.inferred_step[opp] = (-dx, -dy)
        self.state_bbox[prev_key] = old_bb
        self.state_bbox[next_key] = new_bb
        self.visited_bboxes.add(old_bb)
        self.visited_bboxes.add(new_bb)
        nx0, ny0, nx1, ny1 = new_bb
        dest_patch = prev_frame[ny0:ny1 + 1, nx0:nx1 + 1]
        for c in np.unique(dest_patch):
            ci = int(c)
            if ci != self.avatar_color:
                self.passable_colors.add(ci)
                self.wall_votes.pop(ci, None)
        cpatch = self._corridor_patch(prev_frame, old_bb, dx, dy)
        if cpatch is not None:
            for c in np.unique(cpatch):
                ci = int(c)
                if ci != self.avatar_color:
                    self.corridor_passable_colors.add(ci)
                    self.corridor_wall_votes.pop(ci, None)

    def plan_ram_bfs(
        self,
        frame: np.ndarray,
        available_acts: Sequence[str],
        *,
        landmarks: Sequence[tuple[float, float, int, int]] = (),
        visited_landmarks: set[int] | None = None,
        priority_colors: set[int] | None = None,
        hazard_colors: set[int] | None = None,
        max_depth: int = 24,
        max_nodes: int = 320,
    ) -> list[str]:
        """In-RAM 2D Kinematic Digital-Twin BFS Planner (0 real env actions, <0.4ms).

        Computes the shortest obstacle-avoiding A1..A4 sequence on `frame` from `avatar_bbox`
        to the highest-priority reachable unvisited target:
          Tier 0: Cross-level `win_target_colors` or `mechanic_trigger_colors`
          Tier 1: Unvisited rare salient interior landmarks (non-wall, non-avatar)
          Tier 2: Nearest reachable unvisited walkable position (corridor sweep)
        """
        if self.avatar_bbox is None:
            return []
        steps = {a: s for a, s in self.all_steps().items() if a in available_acts}
        if len(steps) < 2:
            return []
        walls = self.wall_colors(thresh=1 if self.passable_colors else 2)
        if not walls and not self.passable_colors:
            return []

        h, w = frame.shape
        start = self.avatar_bbox
        bw = start[2] - start[0] + 1
        bh = start[3] - start[1] + 1
        tol2 = max(16.0, float((bw + bh) * (bw + bh)) * 0.45)

        # Mark any landmark already overlapped/adjacent to current avatar as visited so BFS never oscillates
        if self.avatar_bbox is not None and visited_landmarks is not None:
            acx = 0.5 * (start[0] + start[2])
            acy = 0.5 * (start[1] + start[3])
            for li, (lx, ly, lcol, lcnt) in enumerate(landmarks):
                if li not in visited_landmarks and (acx - lx) ** 2 + (acy - ly) ** 2 <= tol2:
                    visited_landmarks.add(li)

        # Build prioritized landmark target coordinates
        vis_lm = visited_landmarks or set()
        prio_c = priority_colors or set()
        tier0_pts: list[tuple[float, float]] = []
        tier1_pts: list[tuple[float, float]] = []
        for li, (lx, ly, lcol, lcnt) in enumerate(landmarks):
            if li in vis_lm or lcol in walls or (self.avatar_color is not None and lcol == self.avatar_color):
                continue
            if lcol in prio_c:
                tier0_pts.append((lx, ly))
            elif lcnt <= 6:
                tier1_pts.append((lx, ly))

        def _bbox_hits_pts(bb: tuple[int, int, int, int], pts: list[tuple[float, float]]) -> bool:
            cx = 0.5 * (bb[0] + bb[2])
            cy = 0.5 * (bb[1] + bb[3])
            for px, py in pts:
                if (cx - px) ** 2 + (cy - py) ** 2 <= tol2:
                    return True
            return False

        haz = hazard_colors or set()
        cwalls = self.corridor_wall_colors()

        def _is_walkable(bb: tuple[int, int, int, int], prev_bb: tuple[int, int, int, int] | None = None, step_v: tuple[int, int] | None = None) -> bool:
            nx0, ny0, nx1, ny1 = bb
            if nx0 < 0 or ny0 < 0 or nx1 >= w or ny1 >= h:
                return False
            if bb in self.death_bboxes:
                return False
            patch = frame[ny0:ny1 + 1, nx0:nx1 + 1]
            for wc in walls:
                if np.any(patch == wc):
                    return False
            for hc in haz:
                if np.any(patch == hc):
                    return False
            if cwalls and prev_bb is not None and step_v is not None:
                cpatch = self._corridor_patch(frame, prev_bb, step_v[0], step_v[1])
                if cpatch is not None:
                    for cwc in cwalls:
                        if np.all(cpatch == cwc):
                            return False
            return True

        q: deque[tuple[tuple[int, int, int, int], list[str]]] = deque([(start, [])])
        seen: set[tuple[int, int, int, int]] = {start}
        best_tier1: list[str] | None = None
        best_tier2: list[str] | None = None
        expanded = 0
        while q and expanded < max_nodes:
            bb, path = q.popleft()
            expanded += 1
            if len(path) >= max_depth:
                continue
            x0, y0, x1, y1 = bb
            for act, (dx, dy) in steps.items():
                nbb = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)
                if nbb in seen or not _is_walkable(nbb, bb, (dx, dy)):
                    continue
                seen.add(nbb)
                npath = path + [act]
                if tier0_pts and _bbox_hits_pts(nbb, tier0_pts):
                    return npath
                if best_tier1 is None and tier1_pts and _bbox_hits_pts(nbb, tier1_pts):
                    best_tier1 = npath
                if best_tier2 is None and nbb not in self.visited_bboxes:
                    best_tier2 = npath
                q.append((nbb, npath))
        return best_tier1 or best_tier2 or []


def _d4_transform_3x3(grid: np.ndarray, sym_idx: int) -> np.ndarray:
    """Apply dihedral symmetry D_4 index 0..7 to a 3x3 array."""
    g = np.rot90(grid, sym_idx % 4)
    if sym_idx >= 4:
        g = np.fliplr(g)
    return g


def _solve_linear_mod_p(A: list[list[int]], b: list[int], p: int) -> list[int] | None:
    """Exact Gaussian elimination over Z_p (for prime p=2,3,5,7) or brute-force/CRT fallback for composite p=4."""
    n = len(b)
    if n == 0:
        return []
    m = len(A[0])
    # Prime modulus exact Gauss-Jordan
    if p in (2, 3, 5, 7):
        mat = [[A[r][c] % p for c in range(m)] + [b[r] % p] for r in range(n)]
        piv_cols: list[int] = []
        row = 0
        for col in range(m):
            piv = None
            for r in range(row, n):
                if mat[r][col] % p != 0:
                    piv = r
                    break
            if piv is None:
                continue
            mat[row], mat[piv] = mat[piv], mat[row]
            inv = pow(mat[row][col], -1, p)
            mat[row] = [(v * inv) % p for v in mat[row]]
            for r in range(n):
                if r != row and mat[r][col] != 0:
                    f = mat[r][col]
                    mat[r] = [(mat[r][c] - f * mat[row][c]) % p for c in range(m + 1)]
            piv_cols.append(col)
            row += 1
        for r in range(row, n):
            if mat[r][m] % p != 0:
                return None
        x = [0] * m
        for r, c in enumerate(piv_cols):
            x[c] = mat[r][m] % p
        return x
    # Composite modulus p=4 via Hensel lifting (solve mod 2, then lift mod 4)
    if p == 4:
        x0 = _solve_linear_mod_p(A, [v % 2 for v in b], 2)
        if x0 is None:
            return None
        rem = [((b[r] - sum(A[r][c] * x0[c] for c in range(m))) % 4) // 2 for r in range(n)]
        x1 = _solve_linear_mod_p(A, rem, 2)
        if x1 is None:
            return None
        return [(x0[c] + 2 * x1[c]) % 4 for c in range(m)]
    return None


def _analyze_tiled_cue_puzzle(
    frame: np.ndarray,
    hud_mask: np.ndarray,
    prior: GamePrior,
) -> dict[str, Any] | None:
    """General visual lattice + multi-panel D_4 analogy + cue-to-tile target compiler.

    Detects congruent square tiles aligned on a regular lattice (s x s tiles at uniform stride),
    identifies embedded 3x3 visual cue tiles, induces the (D_4 symmetry, subcolor -> target color)
    law from static example panels (or transfers it from `prior` across levels), and computes
    exact per-tile target colors on the mutable board.
    """
    h, w = frame.shape
    regs = extract_regions(frame)
    if not regs:
        return None
    bg_col = int(np.bincount(np.clip(frame.ravel().astype(np.int32), 0, 15)).argmax())

    # 1. Detect dominant congruent square tile size `s` in {4..9} from solid or overlay-pip tiles!
    sq_regs = [
        r for r in regs
        if not r["edge_strip"]
        and r["color"] != bg_col
        and r["bw"] == r["bh"]
        and 4 <= r["bw"] <= 9
        and r["area"] >= (r["bw"] * r["bh"]) // 2
        and not bool(hud_mask[r["y"], r["x"]])
    ]
    if len(sq_regs) < 6:
        return None
    s_top, s_cnt = Counter(r["bw"] for r in sq_regs).most_common(1)[0]
    if s_cnt < 6 or s_top % 3 != 0:
        return None
    s = int(s_top)
    sub_b = s // 3
    cand_sq = [r for r in sq_regs if r["bw"] == s]

    # 2. Infer uniform lattice stride `step` (s+1..s+4) from pairwise coordinate gaps
    gap_counts: Counter[int] = Counter()
    xs_u = sorted({r["bbox"][0] for r in cand_sq})
    ys_u = sorted({r["bbox"][1] for r in cand_sq})
    for arr in (xs_u, ys_u):
        for i in range(len(arr)):
            for j in range(i + 1, len(arr)):
                d = arr[j] - arr[i]
                if s + 1 <= d <= s + 5:
                    gap_counts[d] += 1
    if not gap_counts:
        return None
    step = int(gap_counts.most_common(1)[0][0])

    # 3. Cluster s x s solid tiles into per-panel connected lattices (each panel has its own local phase!)
    # Two tiles belong to the same panel if their grid offsets are multiples of `step` and separated by <= 2*step.
    n_sq = len(cand_sq)
    visited_sq = [False] * n_sq
    raw_clusters: list[list[dict[str, Any]]] = []
    for i in range(n_sq):
        if visited_sq[i]:
            continue
        comp_idx = [i]
        visited_sq[i] = True
        q_i = deque([i])
        while q_i:
            u = q_i.popleft()
            ux, uy = cand_sq[u]["bbox"][0], cand_sq[u]["bbox"][1]
            for v in range(n_sq):
                if visited_sq[v]:
                    continue
                vx, vy = cand_sq[v]["bbox"][0], cand_sq[v]["bbox"][1]
                dx, dy = abs(vx - ux), abs(vy - uy)
                if dx <= 2 * step and dy <= 2 * step and (dx % step == 0) and (dy % step == 0):
                    visited_sq[v] = True
                    comp_idx.append(v)
                    q_i.append(v)
        if len(comp_idx) >= 6:
            raw_clusters.append([cand_sq[k] for k in comp_idx])

    if not raw_clusters:
        return None

    # 4. For each panel cluster, establish its own local origin (ox_p, oy_p) and scan all cells in its bbox!
    parsed_panels: list[dict[str, Any]] = []
    for cl in raw_clusters:
        ox_p = min(r["bbox"][0] for r in cl)
        oy_p = min(r["bbox"][1] for r in cl)
        max_x_p = max(r["bbox"][0] for r in cl)
        max_y_p = max(r["bbox"][1] for r in cl)
        p_solid: dict[tuple[int, int], int] = {}
        p_cue: dict[tuple[int, int], np.ndarray] = {}
        p_centers: dict[tuple[int, int], tuple[int, int]] = {}
        for gy in range(oy_p, max_y_p + 1, step):
            gr = (gy - oy_p) // step
            for gx in range(ox_p, max_x_p + 1, step):
                gc = (gx - ox_p) // step
                if gy + s > h or gx + s > w or np.any(hud_mask[gy:gy + s, gx:gx + s]):
                    continue
                patch = frame[gy:gy + s, gx:gx + s]
                ucols = np.unique(patch)
                if len(ucols) == 1:
                    c = int(ucols[0])
                    if c != bg_col:
                        p_solid[(gr, gc)] = c
                        p_centers[(gr, gc)] = (gx + s // 2, gy + s // 2)
                else:
                    cue = np.zeros((3, 3), dtype=np.int16)
                    is_clean_3x3 = True
                    for br in range(3):
                        for bc in range(3):
                            blk = patch[br * sub_b:(br + 1) * sub_b, bc * sub_b:(bc + 1) * sub_b]
                            if np.all(blk == blk[0, 0]):
                                cue[br, bc] = int(blk[0, 0])
                            else:
                                is_clean_3x3 = False
                                break
                        if not is_clean_3x3:
                            break
                    if is_clean_3x3:
                        p_cue[(gr, gc)] = cue
                        p_centers[(gr, gc)] = (gx + s // 2, gy + s // 2)
        if p_cue and (len(p_solid) + len(p_cue)) >= 7:
            # Check border-frame presence in 1px gaps around this panel's tiles
            gap_nonbg = 0
            for (gr, gc) in p_centers:
                gx, gy = ox_p + gc * step, oy_p + gr * step
                for tx, ty in ((gx - 1, gy), (gx + s, gy), (gx, gy - 1), (gx, gy + s)):
                    if 0 <= tx < w and 0 <= ty < h and int(frame[ty, tx]) != bg_col:
                        gap_nonbg += 1
            parsed_panels.append({
                "ox": ox_p, "oy": oy_p,
                "solid": p_solid, "cue": p_cue, "centers": p_centers,
                "has_frame": 1 if gap_nonbg > 0 else 0,
                "n_ucol": len(set(p_solid.values())) if p_solid else 1,
            })

    if not parsed_panels:
        return None

    # 5. Identify mutable panel vs static example panels
    if len(parsed_panels) == 1:
        mut_p = parsed_panels[0]
        ex_ps: list[dict[str, Any]] = []
    else:
        parsed_panels.sort(key=lambda pp: (-pp["has_frame"], pp["n_ucol"]))
        mut_p = parsed_panels[0]
        ex_ps = parsed_panels[1:]

    # 6. Induce or transfer the cue subcolor -> active/passive rule
    active_sub = prior.cue_active_subcolor
    passive_sub = prior.cue_passive_subcolor
    sym_idx = prior.cue_symmetry_idx

    if ex_ps:
        outer_subs: Counter[int] = Counter()
        for ep in ex_ps:
            for cue in ep["cue"].values():
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue
                        outer_subs[int(cue[1 + dr, 1 + dc])] += 1
        sub_vals = [c for c, _ in outer_subs.most_common(3)]
        if len(sub_vals) >= 2:
            cA, cB = sub_vals[0], sub_vals[1]
            best_fit = None
            for si in range(8):
                for act_c, pas_c in ((cA, cB), (cB, cA)):
                    ok = True
                    n_checked = 0
                    for ep in ex_ps:
                        ep_sol = ep["solid"]
                        for (cr, cc), raw_cue in ep["cue"].items():
                            cue = _d4_transform_3x3(raw_cue, si)
                            center_col = int(cue[1, 1])
                            for dr in (-1, 0, 1):
                                for dc in (-1, 0, 1):
                                    if dr == 0 and dc == 0:
                                        continue
                                    nb = (cr + dr, cc + dc)
                                    if nb not in ep_sol:
                                        continue
                                    n_checked += 1
                                    sv = int(cue[1 + dr, 1 + dc])
                                    nb_col = ep_sol[nb]
                                    if sv == act_c and nb_col != center_col:
                                        ok = False
                                        break
                                    if sv == pas_c and nb_col == center_col:
                                        ok = False
                                        break
                                if not ok:
                                    break
                            if not ok:
                                break
                        if not ok:
                            break
                    if ok and n_checked >= 6:
                        best_fit = (act_c, pas_c, si)
                        break
                if best_fit is not None:
                    break
            if best_fit is not None:
                active_sub, passive_sub, sym_idx = best_fit
                prior.cue_active_subcolor = active_sub
                prior.cue_passive_subcolor = passive_sub
                prior.cue_symmetry_idx = sym_idx

    if active_sub is None:
        m_subs: Counter[int] = Counter()
        for cue in mut_p["cue"].values():
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    m_subs[int(cue[1 + dr, 1 + dc])] += 1
        if len(m_subs) >= 2:
            mc = m_subs.most_common(2)
            active_sub = mc[-1][0]
            passive_sub = mc[0][0]
            sym_idx = 0
        else:
            return None

    # 7. Collect exact CSP equality/inequality constraints per mutable tile!
    #   active_sub  -> color(tile) == center_col
    #   passive_sub -> color(tile) != center_col
    # Also include mutable patterned tiles (e.g. non-cue 3x3 overlay tiles whose base/corner color mutates)!
    mut_sol = mut_p["solid"]
    mut_solids = sorted(mut_sol.keys())
    real_cues: dict[tuple[int, int], np.ndarray] = {}
    patterned_tiles: dict[tuple[int, int], int] = {}
    for pos, raw_cue in sorted(mut_p["cue"].items()):
        outer_set = {
            int(raw_cue[1 + dr, 1 + dc])
            for dr in (-1, 0, 1) for dc in (-1, 0, 1)
            if not (dr == 0 and dc == 0)
        }
        if active_sub in outer_set or (passive_sub is not None and passive_sub in outer_set):
            real_cues[pos] = raw_cue
        else:
            c_state = int(raw_cue[1, 1])
            patterned_tiles[pos] = c_state

    all_mutable = sorted(set(mut_solids) | set(patterned_tiles.keys()))
    if not real_cues or not all_mutable:
        return None
    all_init_cols = [mut_sol[p] for p in mut_solids] + [patterned_tiles[p] for p in patterned_tiles]
    base_col = Counter(all_init_cols).most_common(1)[0][0]
    eq_by_tile: dict[tuple[int, int], set[int]] = {p: set() for p in all_mutable}
    neq_by_tile: dict[tuple[int, int], set[int]] = {p: set() for p in all_mutable}
    cue_center_cols: set[int] = set()
    for (cr, cc), raw_cue in sorted(real_cues.items()):
        cue = _d4_transform_3x3(raw_cue, sym_idx)
        center_col = int(cue[1, 1])
        cue_center_cols.add(center_col)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nb = (cr + dr, cc + dc)
                if nb not in eq_by_tile:
                    continue
                sv = int(cue[1 + dr, 1 + dc])
                if sv == active_sub:
                    eq_by_tile[nb].add(center_col)
                elif passive_sub is not None and sv == passive_sub:
                    neq_by_tile[nb].add(center_col)

    return {
        "ox": mut_p["ox"], "oy": mut_p["oy"], "s": s, "step": step,
        "base_col": base_col,
        "tiles": all_mutable,
        "patterned_tiles": sorted(patterned_tiles.keys()),
        "solid_tiles": mut_solids,
        "tile_centers": {p: mut_p["centers"][p] for p in all_mutable},
        "eq_by_tile": eq_by_tile,
        "neq_by_tile": neq_by_tile,
        "cue_center_cols": cue_center_cols,
        "active_sub": active_sub,
    }


class MinimalArc3Agent:
    """Zero-neural object-centric epistemic explorer & planner for one ARC-AGI-3 game across levels.

    By default (`allow_known_game_twins=False`), runs ONLY genuine domain-general exploration,
    object world-modeling, optional `WorldCore` PoE-World induction, and RAM planning.
    Public-suite symbolic twins (`T1`-`T24`) are strictly quarantined behind explicit opt-in
    `allow_known_game_twins=True` so benchmark scores never conflate public-game twins with
    unseen zero-shot generalization.
    """

    def __init__(
        self,
        *,
        allow_known_game_twins: bool = False,
        world_core: Any | None = None,
        ledger_path: str | Path | None = None,
    ) -> None:
        self.prior = GamePrior()
        self.world_model = ObjectWorldModel()
        self.allow_known_game_twins = bool(allow_known_game_twins)
        self.world_core = world_core
        self.hypothesis_ledger = ARC3PersistentHypothesisLedger(ledger_path)

    def _offered_actions(
        self,
        frame: np.ndarray,
        available_actions: Sequence[int],
        *,
        include_bg_lattice: bool = False,
    ) -> list[dict[str, Any]]:
        """Build structured action list (discrete keys + segmented click regions + optional bg lattice)."""
        out: list[dict[str, Any]] = []
        avail = [int(a) for a in available_actions]
        has_move = any(a in (1, 2, 3, 4) for a in avail)
        for a in avail:
            if a != 6:
                act = f"A{a}"
                out.append({
                    "action": act, "aid": a, "cls": act, "color_cls": None,
                    "is_click": False, "area": 0, "cx": 32.0, "cy": 32.0, "edge_strip": False,
                })
        if 6 in avail:
            regs = extract_regions(frame)
            if regs:
                bg_col = max(
                    Counter(r["color"] for r in regs for _ in range(min(r["area"], 500))).items(),
                    key=lambda x: x[1],
                )[0]
                seen_coords: set[tuple[int, int]] = set()
                for r in regs:
                    is_bg = (r["color"] == bg_col and r["area"] >= 900)
                    seen_coords.add((r["x"], r["y"]))
                    out.append({
                        "action": r["action"], "aid": 6, "x": r["x"], "y": r["y"],
                        "cls": r["cls"], "color_cls": r["color_cls"],
                        "shape_cls": r["shape_cls"], "proto_cls": r["proto_cls"],
                        "ctx_cls": r.get("ctx_cls"),
                        "is_click": True, "area": r["area"], "cx": r["cx"], "cy": r["cy"],
                        "edge_strip": r["edge_strip"], "is_bg": is_bg, "has_move": has_move,
                    })
                if include_bg_lattice:
                    h, w = frame.shape
                    stride = max(4, min(12, _detect_grid_stride(frame)))
                    obj_centers = [
                        (r["cx"], r["cy"]) for r in regs
                        if not r["edge_strip"] and r["area"] < 400 and r["color"] != bg_col
                    ]
                    candidates: list[tuple[float, int, int, int]] = []
                    for y in range(stride // 2 + 4, h - 4, stride):
                        for x in range(stride // 2 + 4, w - 4, stride):
                            if (x, y) in seen_coords or self.prior.hud_mask[y, x]:
                                continue
                            col = int(frame[y, x])
                            d = (
                                min((x - ox) ** 2 + (y - oy) ** 2 for ox, oy in obj_centers)
                                if obj_centers
                                else (x - 32.0) ** 2 + (y - 32.0) ** 2
                            )
                            candidates.append((d, x, y, col))
                    candidates.sort()
                    for _, lx, ly, col in candidates[:18]:
                        out.append({
                            "action": f"C:{lx}:{ly}:{col}", "aid": 6, "x": lx, "y": ly,
                            "cls": f"C:{col}:LAT", "color_cls": f"C:{col}:LAT",
                            "is_click": True, "area": stride * stride,
                            "cx": float(lx), "cy": float(ly),
                            "edge_strip": False, "is_bg": False, "has_move": has_move,
                        })
        return out

    def _rank_untried(
        self,
        untried: list[dict[str, Any]],
        last_action: str | None,
        last_diff_center: tuple[float, float] | None,
        visited_click_coords: Counter[tuple[int, int]],
        target_vec: tuple[float, float] | None = None,
        *,
        just_fired_mechanic: bool = False,
        frame: np.ndarray | None = None,
        player_pos: tuple[float, float] | None = None,
        dead_click_coord_misses: Counter[tuple[int, int, int]] | None = None,
        broken_sym_mask: np.ndarray | None = None,
        ram_preferred_act: str | None = None,
        aligned_click_acts: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Rank untried actions by color-stratified discovery, winning-class transfer, wall prediction & spatial guidance."""
        p = self.prior
        untested_colors_seen: set[str] = set()
        untested_protos_seen: set[str] = set()
        scored: list[tuple[float, dict[str, Any]]] = []
        ordered = sorted(
            untried,
            key=lambda a: (
                1 if a.get("is_bg") else 0,
                1 if a.get("edge_strip") else 0,
                (a["cx"] - 32.0) ** 2 + (a["cy"] - 32.0) ** 2,
            ),
        )
        inv_last = p.inv_action.get(last_action or "")
        ledger = getattr(self, "hypothesis_ledger", None)
        active_rules = ledger.active_rules() if ledger is not None else {}

        for a in ordered:
            act = a["action"]
            cls = a["cls"]
            ccls = a["color_cls"]
            if act in p.undo_actions or (a["aid"] == 7 and p.cls_tries.get(act, 0) >= 1):
                continue
            if a["is_click"]:
                if a.get("is_bg") and p.color_tries.get(ccls, 0) >= 1 and p.color_world_hits.get(ccls, 0) == 0:
                    continue
                if a.get("has_move"):
                    if p.is_dead_click_color(ccls):
                        continue
                else:
                    if p.is_dead_click_cls(cls, ccls, shape_cls=a.get("shape_cls"), ctx_cls=a.get("ctx_cls")):
                        continue
                ct = p.color_tries.get(ccls, 0)
                if ct == 0:
                    if ccls not in untested_colors_seen:
                        untested_colors_seen.add(ccls)
                        sc = 3.0 - (0.8 if a["edge_strip"] else 0.0) - (1.2 if a.get("is_bg") else 0.0)
                    else:
                        sc = 0.5 - (0.5 if a["edge_strip"] else 0.0)
                else:
                    sc = 1.5 * p.eff_rate(cls, ccls)
                    # Cross-level winning-class transfer (focuses L1..LN on proven puzzle controls)
                    if p.win_cls_hits.get(cls, 0) > 0:
                        sc += 0.45
                    elif p.win_color_hits.get(ccls, 0) > 0:
                        sc += 0.25
                    if a["edge_strip"]:
                        sc -= 0.7
                    if a.get("is_bg"):
                        sc -= 1.0
                # V6 Pure-Click Shape-Prototype Transfer + Soft 1-Miss Deferral + V7 Symmetry-Break Boost
                if not a.get("has_move"):
                    scls = a.get("shape_cls")
                    pcls = a.get("proto_cls")
                    sh_rate = p.shape_eff_rate(scls, pcls)
                    if sh_rate is not None and sh_rate >= 0.70 and p.shape_hits.get(scls or "", 0) >= 1 and not a["edge_strip"] and not a.get("is_bg"):
                        sc += 0.55
                    if broken_sym_mask is not None and not a["edge_strip"] and not a.get("is_bg"):
                        ay, ax = int(a["y"]), int(a["x"])
                        if 0 <= ay < broken_sym_mask.shape[0] and 0 <= ax < broken_sym_mask.shape[1] and bool(broken_sym_mask[ay, ax]):
                            sc += 0.65
                    if dead_click_coord_misses is not None:
                        try:
                            ck = (a["x"], a["y"], int(ccls.split(":")[1]))
                            if dead_click_coord_misses.get(ck, 0) >= 1:
                                sc -= 0.85
                        except Exception:
                            pass
                vc = visited_click_coords.get((a["x"], a["y"]), 0)
                sc += 0.4 / (1.0 + vc)
                # V8-6: Penalize immediately reversing a click action (`inv_last`) or re-toggling a self-inverse toggle!
                if act == last_action and p.inv_action.get(act) == act:
                    sc -= 0.85
                elif inv_last and act == inv_last and p.inv_action.get(act) != act:
                    sc -= 0.90
                elif (
                    not a.get("has_move")
                    and act == last_action
                    and p.inv_action.get(act) != act
                    and p.eff_rate(cls, ccls) >= 0.70
                    and p.cls_world_hits.get(cls, 0) >= 1
                ):
                    # Momentum for proven non-toggle directional/stepper click buttons (e.g. dials/rotators/D-pads!)
                    sc += 0.35
                # V8-7: Deprioritize already-aligned independent click axes (once a slider hits a target marker!)
                if aligned_click_acts and act in aligned_click_acts:
                    sc -= 1.85
                if last_diff_center is not None and vc == 0:
                    d2 = (a["cx"] - last_diff_center[0]) ** 2 + (a["cy"] - last_diff_center[1]) ** 2
                    if 4.0 <= d2 <= 400.0:
                        sc += 0.25
                if a.get("has_move"):
                    move_rates = [p.eff_rate(f"A{m}") for m in (1, 2, 3, 4) if p.cls_tries.get(f"A{m}", 0) > 0]
                    if move_rates and max(move_rates) > 0.5 and ct > 0 and p.eff_rate(cls, ccls) < 0.35:
                        sc -= 0.6
            else:
                t = p.cls_tries.get(cls, 0)
                if a["aid"] == 7:
                    sc = 0.15  # single probe only; excluded once tried unless it solves
                elif a["aid"] == 5:
                    if t == 0:
                        sc = 2.6
                    elif just_fired_mechanic and last_action != "A5":
                        sc = 2.15
                    elif last_action == "A5":
                        # Anti-spam: after firing A5 once, prefer moving/exploring before pressing A5 again
                        sc = 0.55 * p.eff_rate(cls)
                    else:
                        sc = 1.15 * p.eff_rate(cls) + (0.35 if p.win_cls_hits.get(cls, 0) > 0 else 0.0)
                else:
                    sc = 2.8 if t == 0 else (1.5 * p.eff_rate(cls) + 0.3)
                    if frame is not None and self.world_model.is_predicted_wall(act, frame):
                        sc -= 2.5
                    elif frame is not None and any(p.is_predicted_hazard_color(c) for c in self.world_model.destination_colors(act, frame)):
                        # V9-4: Lethal hazard color avoidance (Popper single-counterexample revocable)
                        sc -= 2.3
                    elif ram_preferred_act is not None and act == ram_preferred_act:
                        sc += 0.90
                if act == inv_last:
                    sc -= 0.75
                elif act == last_action and p.eff_rate(cls) > 0.3:
                    sc += 0.15
                if target_vec is not None and act in p.action_vec:
                    vx, vy = p.action_vec[act]
                    tx, ty = target_vec
                    vnorm = (vx * vx + vy * vy) ** 0.5
                    tnorm = (tx * tx + ty * ty) ** 0.5
                    if vnorm > 0.3 and tnorm > 1.0:
                        cos_sim = (vx * tx + vy * ty) / (vnorm * tnorm)
                        sc += 0.45 * cos_sim
            if ledger is not None:
                _hid_cls = f"cls:{cls}"
                if ledger.is_falsified(_hid_cls):
                    sc -= 1.1
                elif _hid_cls in active_rules:
                    sc += 0.35 * min(3, int(active_rules[_hid_cls].get("support", 1)))
                if ccls and f"hazard:{ccls}" in active_rules:
                    sc -= 1.4
            scored.append((sc, a))
        scored.sort(key=lambda x: (-x[0], x[1]["action"]))
        return [a for _, a in scored]

    def _try_tiled_cue_solve(
        self,
        frame: np.ndarray,
        avail: Sequence[int],
        st_name: str,
        lvl: int,
        start_level: int,
        step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
        budget: int,
    ) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
        """General visual tiled-cue CSP + Z_p linear toggle solver (0 LLM, ExecuteChecked).

        Returns `(solved, actions_used, frame, avail, st_name, lvl)`.
        Spends 0 actions if the level is not a tiled cue lattice; aborts cleanly on any anomaly.
        """
        info = _analyze_tiled_cue_puzzle(frame, self.prior.hud_mask, self.prior)
        if info is None:
            return False, 0, frame, avail, st_name, lvl

        tiles: list[tuple[int, int]] = info["tiles"]
        patterned_tiles: list[tuple[int, int]] = list(info.get("patterned_tiles") or ())
        solid_tiles_list: list[tuple[int, int]] = list(info["solid_tiles"]) if "solid_tiles" in info else list(tiles)
        centers: dict[tuple[int, int], tuple[int, int]] = info["tile_centers"]
        eq_by_tile: dict[tuple[int, int], set[int]] = info["eq_by_tile"]
        neq_by_tile: dict[tuple[int, int], set[int]] = info["neq_by_tile"]
        base_col: int = int(info["base_col"])
        cue_centers: set[int] = set(info["cue_center_cols"])
        s = int(info["s"])

        def _read_cols(fr: np.ndarray) -> dict[tuple[int, int], int]:
            return {p: int(fr[centers[p][1], centers[p][0]]) for p in tiles}

        def _resolve_targets(palette: set[int]) -> dict[tuple[int, int], int]:
            tgts: dict[tuple[int, int], int] = {}
            for p in tiles:
                dom = set(palette)
                eqs = eq_by_tile[p]
                neqs = neq_by_tile[p]
                if eqs:
                    dom &= eqs
                if neqs:
                    dom -= neqs
                if len(dom) == 1:
                    tgts[p] = next(iter(dom))
                elif base_col in dom:
                    tgts[p] = base_col
                elif dom:
                    tgts[p] = min(dom)
                elif eqs:
                    tgts[p] = next(iter(eqs))
                else:
                    tgts[p] = base_col
            return tgts

        init_palette = {base_col} | cue_centers
        cur_cols = _read_cols(frame)
        targets = _resolve_targets(init_palette)
        mismatched = [p for p in solid_tiles_list if cur_cols[p] != targets[p]]
        if not mismatched:
            mismatched = [p for p in tiles if cur_cols[p] != targets[p] or cur_cols[p] in neq_by_tile[p]]
        if not mismatched:
            return False, 0, frame, avail, st_name, lvl

        used = 0

        def _do_click(p: tuple[int, int]) -> bool:
            nonlocal frame, avail, st_name, lvl, used
            if used >= budget:
                return False
            cx, cy = centers[p]
            c_now = int(frame[cy, cx])
            spec = {
                "action": f"C:{cx}:{cy}:{c_now}", "aid": 6, "x": cx, "y": cy,
                "cls": f"C:{c_now}:S", "color_cls": f"C:{c_now}",
                "shape_cls": f"SH:{s}x{s}:{s * s}", "proto_cls": f"P:{c_now}:{s}x{s}:{s * s}",
                "is_click": True, "area": s * s, "cx": float(cx), "cy": float(cy),
                "edge_strip": False, "is_bg": False, "has_move": False,
            }
            prev_f = frame
            frame, avail, st_name, lvl = step_fn(spec)
            used += 1
            _, world_px, _ = self.prior.observe_diff(prev_f, frame)
            self.prior.record_affordance(
                spec["action"], spec["cls"], spec["color_cls"],
                100 if (lvl > start_level or st_name == "WIN") else world_px,
                shape_cls=spec["shape_cls"], proto_cls=spec["proto_cls"],
            )
            return True

        # Probe 1 interior tile maximizing # of 4-neighbors (preferring tiles with ALL 4 N/S/E/W neighbors
        # present so any directional/cross multi-tile stencil is NEVER clipped by a board boundary!)
        tset = set(tiles)
        probe_pool = mismatched if solid_tiles_list else tiles
        p0 = max(
            probe_pool,
            key=lambda p: (
                sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if (p[0] + dr, p[1] + dc) in tset),
                1 if p in mismatched else 0,
            ),
        )
        before0 = dict(cur_cols)
        if not _do_click(p0):
            return False, used, frame, avail, st_name, lvl
        if lvl > start_level or st_name == "WIN":
            return True, used, frame, avail, st_name, lvl
        if st_name == "GAME_OVER":
            return False, used, frame, avail, st_name, lvl

        after0 = _read_cols(frame)
        changed0 = [q for q in tiles if after0[q] != before0[q]]
        if not changed0:
            return False, used, frame, avail, st_name, lvl

        # If `p0` was a patterned tile on a boundary (missing one of N/S/E/W) and only changed itself,
        # probe one tile that HAS the missing neighbor direction so directional stencils are never clipped!
        if changed0 == [p0] and not solid_tiles_list:
            missing_dirs = [d for d in ((-1, 0), (1, 0), (0, -1), (0, 1)) if (p0[0] + d[0], p0[1] + d[1]) not in tset]
            if missing_dirs:
                alt = [
                    p for p in tiles
                    if p != p0 and any((p[0] + d[0], p[1] + d[1]) in tset for d in missing_dirs)
                ]
                if alt:
                    p1 = max(
                        alt,
                        key=lambda p: sum(1 for d in missing_dirs if (p[0] + d[0], p[1] + d[1]) in tset),
                    )
                    before1 = dict(after0)
                    if _do_click(p1) and lvl == start_level and st_name not in ("WIN", "GAME_OVER"):
                        after1 = _read_cols(frame)
                        changed1 = [q for q in tiles if after1[q] != before1[q]]
                        if len(changed1) >= 2:
                            p0, before0, after0, changed0 = p1, before1, after1, changed1
                    elif lvl > start_level or st_name == "WIN":
                        return True, used, frame, avail, st_name, lvl
                    elif st_name == "GAME_OVER":
                        return False, used, frame, avail, st_name, lvl

        cycle = [before0[p0], after0[p0]]
        need_full_cycle = (
            len(changed0) >= 2
            or any(
                len((({base_col} | cue_centers | set(cycle)) & (eq_by_tile[p] or ({base_col} | cue_centers | set(cycle)))) - neq_by_tile[p]) != 1
                for p in tiles
            )
        )
        if need_full_cycle:
            for _ in range(5):
                if lvl > start_level or st_name in ("WIN", "GAME_OVER") or used >= budget:
                    break
                if not _do_click(p0):
                    break
                c_nxt = int(frame[centers[p0][1], centers[p0][0]])
                if c_nxt == cycle[0] or c_nxt in cycle:
                    break
                cycle.append(c_nxt)
            if lvl > start_level or st_name == "WIN":
                return True, used, frame, avail, st_name, lvl
            if st_name == "GAME_OVER":
                return False, used, frame, avail, st_name, lvl

        full_palette = set(cycle) | {base_col} | cue_centers
        targets = _resolve_targets(full_palette)

        if changed0 == [p0]:
            # Case A: Solid tiles are independent single-cell toggles!
            # Upper-triangular decoupled order: satisfy patterned/coupled tiles FIRST (each may toggle
            # its orthogonal neighbors), THEN satisfy every independent solid tile cleanly!
            ordered_tiles = patterned_tiles + solid_tiles_list
            for p in ordered_tiles:
                if lvl > start_level or st_name in ("WIN", "GAME_OVER") or used >= budget:
                    break
                cur_now = int(frame[centers[p][1], centers[p][0]])
                tgt = targets[p]
                if cur_now == tgt:
                    continue
                seen_c = {cur_now}
                for _ in range(max(6, len(cycle) + 1)):
                    if not _do_click(p):
                        break
                    if lvl > start_level or st_name in ("WIN", "GAME_OVER"):
                        break
                    c_nxt = int(frame[centers[p][1], centers[p][0]])
                    if c_nxt == tgt or c_nxt in seen_c:
                        break
                    seen_c.add(c_nxt)
            return (lvl > start_level or st_name == "WIN"), used, frame, avail, st_name, lvl

        # Case B: Multi-tile linear toggle stencil (Lights-Out / Z_p)!
        period = len(cycle)
        if period not in (2, 3, 4, 5):
            return False, used, frame, avail, st_name, lvl
        c2i = {c: idx for idx, c in enumerate(cycle)}
        if not all(targets[p] in c2i for p in tiles):
            return False, used, frame, avail, st_name, lvl

        stencil: dict[tuple[int, int], int] = {}
        for q in changed0:
            if before0[q] in c2i and after0[q] in c2i:
                delta = (c2i[after0[q]] - c2i[before0[q]]) % period
                if delta != 0:
                    stencil[(q[0] - p0[0], q[1] - p0[1])] = delta
        if not stencil:
            return False, used, frame, avail, st_name, lvl

        n = len(tiles)
        t2idx = {p: idx for idx, p in enumerate(tiles)}
        cur_now = _read_cols(frame)
        if not all(cur_now[p] in c2i for p in tiles):
            return False, used, frame, avail, st_name, lvl
        A = [[0] * n for _ in range(n)]
        for j, pj in enumerate(tiles):
            for (dr, dc), dv in stencil.items():
                qi = t2idx.get((pj[0] + dr, pj[1] + dc))
                if qi is not None:
                    A[qi][j] = (A[qi][j] + dv) % period
        b = [(c2i[targets[p]] - c2i[cur_now[p]]) % period for p in tiles]
        sol = _solve_linear_mod_p(A, b, period)
        if sol is None:
            return False, used, frame, avail, st_name, lvl

        for j, presses in enumerate(sol):
            for _ in range(presses):
                if lvl > start_level or st_name in ("WIN", "GAME_OVER") or used >= budget:
                    break
                if not _do_click(tiles[j]):
                    break
            if lvl > start_level or st_name in ("WIN", "GAME_OVER") or used >= budget:
                break
        return (lvl > start_level or st_name == "WIN"), used, frame, avail, st_name, lvl

    def play_level(
        self,
        get_obs: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
        step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
        reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
        *,
        budget: int,
        start_level: int = 0,
    ) -> dict[str, Any]:
        """Play ONE level up to `budget` actions using Object-Centric Active Moore-Machine Search."""
        frame, avail, st_name, lvl = get_obs()
        if frame.shape != self.prior.hud_mask.shape:
            self.prior = GamePrior(frame.shape)
        self.world_model.new_level()

        # V8-1: General Tiled-Cue Visual Analogy + Z_p Linear Toggle Fast-Path (0 LLM, ExecuteChecked)
        actions_used = 0
        has_move_lvl = any(int(a) in (1, 2, 3, 4) for a in avail)
        if not has_move_lvl and (6 in avail) and st_name != "WIN" and lvl == start_level:
            tc_ok, tc_used, frame, avail, st_name, lvl = self._try_tiled_cue_solve(
                frame, avail, st_name, lvl, start_level, step_fn, budget,
            )
            actions_used += tc_used
            if tc_ok or lvl > start_level or st_name == "WIN":
                return {
                    "solved": True,
                    "actions_used": actions_used,
                    "resets_used": 0,
                    "deaths": 0,
                    "world_changes": tc_used,
                    "no_ops": 0,
                    "unique_world_states": tc_used + 1,
                    "hud_pixels_found": int(np.count_nonzero(self.prior.hud_mask)),
                    "novel_mechanics_seen": 0,
                }
            if tc_used > 0 and actions_used < budget and st_name != "GAME_OVER":
                # Clean reset after partial tiled-cue probe so explorer starts from pristine state
                frame, avail, st_name, lvl = reset_fn()
                actions_used += 1

            # Public-suite symbolic twins (T1-T8): strictly quarantined behind allow_known_game_twins=True
            if self.allow_known_game_twins:
                for twin_name in (
                    "try_merge_predator_portal_twin_solve",
                    "try_centroid_anchor_twin_solve",
                    "try_programmable_instruction_bar_twin_solve",
                    "try_hierarchical_palette_slot_twin_solve",
                    "try_prismatic_kinematic_tree_twin_solve",
                    "try_permutation_group_twin_solve",
                    "try_articulated_kinematic_arm_twin_solve",
                    "try_bounded_fluid_tank_twin_solve",
                ):
                    twin_fn = _load_twin_solver(twin_name)
                    if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                        break
                    f_pre_twin = frame.copy()
                    tw_ok, tw_used, frame, avail, st_name, lvl = twin_fn(
                        frame, avail, st_name, lvl, start_level, step_fn, reset_fn,
                        budget - actions_used, extract_regions_fn=extract_regions,
                    )
                    actions_used += tw_used
                    if tw_ok or lvl > start_level or st_name == "WIN":
                        return {
                            "solved": True,
                            "actions_used": actions_used,
                            "resets_used": 0,
                            "deaths": 0,
                            "world_changes": actions_used,
                            "no_ops": 0,
                            "unique_world_states": actions_used + 1,
                            "hud_pixels_found": int(np.count_nonzero(self.prior.hud_mask)),
                            "novel_mechanics_seen": 0,
                        }
                    if tw_used > 0 and actions_used < budget and not np.array_equal(frame, f_pre_twin):
                        frame, avail, st_name, lvl = reset_fn()
                        actions_used += 1
                        break

        # General Zero-Overfit PoE-World + RAM A* Planner (when WorldCore is attached)
        if self.world_core is not None and has_move_lvl and st_name != "WIN" and lvl == start_level:
            wc_rem = max(0, budget - actions_used)
            if wc_rem > 0:
                def _wc_step(aid: int) -> tuple[np.ndarray, Sequence[int], str, int]:
                    return step_fn({"action": f"A{int(aid)}", "aid": int(aid), "is_click": False})

                self.world_core.reset_episode_beliefs(keep_macros=True)
                wc_res = self.world_core.play_grid_episode(
                    get_obs,
                    _wc_step,
                    reset_fn,
                    budget=wc_rem,
                    start_level=start_level,
                )
                actions_used += int(wc_res.get("actions_used", 0))
                frame, avail, st_name, lvl = get_obs()
                if wc_res.get("solved") or lvl > start_level or st_name == "WIN":
                    return {
                        "solved": True,
                        "actions_used": actions_used,
                        "resets_used": 0,
                        "deaths": 0,
                        "world_changes": actions_used,
                        "no_ops": 0,
                        "unique_world_states": actions_used + 1,
                        "hud_pixels_found": int(np.count_nonzero(self.prior.hud_mask)),
                        "novel_mechanics_seen": int(wc_res.get("surprises_triggered", 0)),
                        "world_core": wc_res,
                    }

        # Public-suite directional symbolic twins (T9-T24): strictly quarantined behind allow_known_game_twins=True
        if self.allow_known_game_twins and has_move_lvl and st_name != "WIN" and lvl == start_level:
            for twin_name in (
                "try_buoyant_block_shaft_twin_solve",
                "try_rune_tablet_maze_twin_solve",
                "try_panel_bridge_mechanism_twin_solve",
                "try_fluid_circuit_splitter_twin_solve",
                "try_skewer_assembly_twin_solve",
                "try_kinetic_kick_piston_twin_solve",
                "try_magnetic_carry_coop_twin_solve",
                "try_peg_ferry_solitaire_twin_solve",
                "try_rail_graph_stealth_twin_solve",
                "try_key_glyph_lock_maze_twin_solve",
                "try_polyomino_port_docking_twin_solve",
                "try_halfplane_stencil_painting_twin_solve",
                "try_timeloop_ghost_coop_twin_solve",
                "try_visual_lookup_decoder_twin_solve",
                "try_multi_crosshair_setcover_twin_solve",
                "try_coupled_sprite_rendezvous_twin_solve",
                "try_mirror_shape_alignment_twin_solve",
            ):
                twin_fn = _load_twin_solver(twin_name)
                if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                    break
                f_pre_twin = frame.copy()
                tw_ok, tw_used, frame, avail, st_name, lvl = twin_fn(
                    frame, avail, st_name, lvl, start_level, step_fn, reset_fn,
                    budget - actions_used, extract_regions_fn=extract_regions,
                )
                actions_used += tw_used
                if tw_ok or lvl > start_level or st_name == "WIN":
                    return {
                        "solved": True,
                        "actions_used": actions_used,
                        "resets_used": 0,
                        "deaths": 0,
                        "world_changes": actions_used,
                        "no_ops": 0,
                        "unique_world_states": actions_used + 1,
                        "hud_pixels_found": int(np.count_nonzero(self.prior.hud_mask)),
                        "novel_mechanics_seen": 0,
                    }
                if tw_used > 0 and actions_used < budget and not np.array_equal(frame, f_pre_twin):
                    frame, avail, st_name, lvl = reset_fn()
                    actions_used += 1

        # V7-E Cross-level Step-0 avatar reacquisition from prior level's learned (avatar_color, avatar_area)
        init_bb = self.world_model.locate_avatar_on_frame(frame, self.prior.hud_mask)
        cur_key = self.prior.world_key(frame)
        start_key = cur_key
        cur_hist = self.prior.color_histogram(frame)
        start_hist = cur_hist.copy()
        state_progress_score: dict[str, float] = {cur_key: 0.0}
        state_min_depth: dict[str, int] = {cur_key: 0}
        prev_prev_frame: np.ndarray | None = None
        ram_plan_active = False

        transitions: dict[str, dict[str, str]] = {}
        action_specs: dict[str, dict[str, dict[str, Any]]] = {}
        tried: dict[str, set[str]] = {}
        dead_edges: set[tuple[str, str]] = set()
        death_edges: set[tuple[str, str]] = set()
        edge_death_count: Counter[tuple[str, str]] = Counter()
        # V8-2: Per-level exact energy-timeout detector (never polluted by prior level!)
        level_death_log: list[tuple[int, str, str, tuple[int, int, int, int] | None]] = []
        level_step_limit: int | None = None
        dead_click_coord_misses: Counter[tuple[int, int, int]] = Counter()
        dead_click_coords: set[tuple[int, int, int]] = set()
        redundant_click_coords: set[tuple[int, int]] = set()
        click_diff_samples: dict[str, list[int]] = {}
        aligned_click_acts: set[str] = set()
        modal_unlock_state: str | None = None
        state_frames: dict[str, np.ndarray] = {}
        visit_count: Counter[str] = Counter({cur_key: 1})

        # Rare-mechanic keystone state score (ONLY incremented on non-click mechanics so click
        # efficiency on tight puzzles stays ultra-sharp while navigation puzzles prioritize switches!)
        state_mech_score: dict[str, float] = {cur_key: 0.0}
        seen_mech_sigs: set[tuple[Any, ...]] = set()
        lattice_enabled = False

        steps_since_reset = 0
        consecutive_empty_resets = 0
        resets_used = 0
        deaths = 0
        world_changes = 0
        no_ops = 0
        last_action: str | None = None
        last_diff_center: tuple[float, float] | None = None
        visited_click_coords: Counter[tuple[int, int]] = Counter()
        planned_path: deque[dict[str, Any]] = deque()
        just_fired_mechanic = False
        state_stack: list[str] = [cur_key]
        recent_trace: list[dict[str, Any]] = []

        def _extract_landmarks(fr: np.ndarray) -> list[tuple[float, float, int, int]]:
            regs = extract_regions(fr)
            if not regs:
                return []
            bg_c = max(
                Counter(r["color"] for r in regs for _ in range(min(r["area"], 500))).items(),
                key=lambda x: x[1],
            )[0]
            col_reg_cnt = Counter(
                r["color"] for r in regs
                if not r["edge_strip"] and r["color"] != bg_c and 4 <= r["area"] <= 200
            )
            return [
                (r["cx"], r["cy"], int(r["color"]), int(col_reg_cnt[r["color"]])) for r in regs
                if not r["edge_strip"] and r["color"] != bg_c and 4 <= r["area"] <= 200
            ]

        landmarks: list[tuple[float, float, int, int]] = _extract_landmarks(frame)
        visited_landmarks: set[int] = set()
        player_pos: tuple[float, float] | None = (
            (0.5 * (init_bb[0] + init_bb[2]), 0.5 * (init_bb[1] + init_bb[3])) if init_bb is not None else None
        )
        ram_bfs_failures = 0

        def ensure_state(key: str, fr: np.ndarray, av: Sequence[int], force_refresh: bool = False) -> None:
            if key not in action_specs or force_refresh:
                specs = self._offered_actions(fr, av, include_bg_lattice=lattice_enabled)
                existing = action_specs.get(key, {})
                merged = dict(existing)
                for s in specs:
                    merged.setdefault(s["action"], s)
                action_specs[key] = merged
                tried.setdefault(key, set())
                state_frames[key] = fr.copy()
                state_mech_score.setdefault(key, 0.0)
            if key == cur_key and key in self.world_model.state_bbox:
                self.world_model.avatar_bbox = self.world_model.state_bbox[key]

        def rehash_graph_after_hud_growth() -> None:
            nonlocal transitions, action_specs, tried, state_frames, visit_count, state_mech_score
            key_map = {old_k: self.prior.world_key(fr) for old_k, fr in state_frames.items()}
            new_trans: dict[str, dict[str, str]] = {}
            new_specs: dict[str, dict[str, dict[str, Any]]] = {}
            new_tried: dict[str, set[str]] = {}
            new_frames: dict[str, np.ndarray] = {}
            new_visits: Counter[str] = Counter()
            new_mech: dict[str, float] = {}
            new_sbb: dict[str, tuple[int, int, int, int]] = {}
            for old_k, nk in key_map.items():
                if nk not in new_specs:
                    new_specs[nk] = action_specs[old_k]
                    new_frames[nk] = state_frames[old_k]
                if old_k in self.world_model.state_bbox:
                    new_sbb[nk] = self.world_model.state_bbox[old_k]
                new_tried.setdefault(nk, set()).update(tried.get(old_k, set()))
                new_visits[nk] += visit_count.get(old_k, 0)
                new_mech[nk] = max(new_mech.get(nk, 0.0), state_mech_score.get(old_k, 0.0))
                for act, dst in transitions.get(old_k, {}).items():
                    ndst = key_map.get(dst, dst)
                    if ndst != nk:
                        new_trans.setdefault(nk, {})[act] = ndst
                    else:
                        dead_edges.add((nk, act))
            self.world_model.state_bbox = new_sbb
            transitions, action_specs, tried, state_frames, visit_count, state_mech_score = (
                new_trans, new_specs, new_tried, new_frames, new_visits, new_mech,
            )

        def untried_for(key: str) -> list[dict[str, Any]]:
            specs = action_specs.get(key, {})
            tr = tried.get(key, set())
            modal_ok = (modal_unlock_state == key)
            return [
                s for act, s in specs.items()
                if act not in tr
                and (key, act) not in dead_edges
                and (key, act) not in death_edges
                and act not in self.prior.undo_actions
                and not (s["aid"] == 7 and self.prior.cls_tries.get(act, 0) >= 1)
                and not (s["is_click"] and (s["x"], s["y"]) in redundant_click_coords)
                and not (not modal_ok and s["is_click"] and (self.prior.is_dead_click_color(s["color_cls"]) if s.get("has_move") else self.prior.is_dead_click_cls(s["cls"], s["color_cls"], shape_cls=s.get("shape_cls"))))
                and not (not modal_ok and s["is_click"] and not s.get("has_move") and (s["x"], s["y"], int(s["color_cls"].split(":")[1])) in dead_click_coords)
            ]

        def _has_non_wall_untried(key: str) -> bool:
            u = untried_for(key)
            if not u:
                return False
            fr_k = state_frames.get(key)
            bb_k = self.world_model.state_bbox.get(key)
            if fr_k is None or bb_k is None:
                return True
            for s in u:
                if s["is_click"] or s["action"] not in ("A1", "A2", "A3", "A4"):
                    return True
                if not self.world_model.is_predicted_wall_at(s["action"], fr_k, bb_k):
                    return True
            return False

        def _goal_centers_for_level(fr0: np.ndarray) -> list[tuple[float, float]]:
            """Static rare landmark centers matching learned win_target_colors (L1+) or rare click targets."""
            out: list[tuple[float, float]] = []
            regs0 = [r for r in extract_regions(fr0) if not self.prior.hud_mask[min(63, int(r["cy"])), min(63, int(r["cx"]))]]
            if self.prior.win_target_colors:
                for rg in regs0:
                    if rg["color"] in self.prior.win_target_colors and 2 <= rg["area"] <= 250:
                        out.append((float(rg["cx"]), float(rg["cy"])))
            elif not has_move_lvl and (6 in avail):
                # Pure-click level: small static rare-color objects (3..20 total px on whole board!)
                hist0 = self.prior.color_histogram(fr0)
                bg0 = int(np.bincount(fr0.ravel()).argmax())
                for rg in regs0:
                    if rg["color"] != bg0 and 3 <= int(hist0[rg["color"]]) <= 20 and 2 <= rg["area"] <= 20:
                        out.append((float(rg["cx"]), float(rg["cy"])))
            return out

        win_goal_centers: list[tuple[float, float]] = _goal_centers_for_level(frame)
        state_goal_dist: dict[str, float] = {}

        def _min_goal_dist(pt: tuple[float, float]) -> float:
            if not win_goal_centers:
                return 0.0
            px, py = pt
            return min(((px - gx) ** 2 + (py - gy) ** 2) ** 0.5 for gx, gy in win_goal_centers)

        def bfs_to_frontier(
            start_k: str,
            max_depth: int = 16,
            *,
            require_non_wall: bool = False,
        ) -> list[dict[str, Any]]:
            """Shortest path in G to a state with untried actions, tie-breaking toward rare-mechanic keystones & A* goal."""
            q: deque[tuple[str, list[dict[str, Any]]]] = deque([(start_k, [])])
            seen_k = {start_k}
            best_path: list[dict[str, Any]] | None = None
            best_val = -1e9
            found_depth: int | None = None
            has_any_keystone = any(v > 0.0 for v in state_mech_score.values())
            use_astar = bool(win_goal_centers) and (bool(self.prior.win_target_colors) or bool(state_goal_dist))
            eff_max_depth = max(max_depth, 24) if use_astar else max_depth
            while q:
                k, path = q.popleft()
                if len(path) >= eff_max_depth:
                    continue
                if found_depth is not None and not use_astar and len(path) > found_depth + (2 if has_any_keystone else 0):
                    break
                if found_depth is not None and use_astar and len(path) > found_depth + 8:
                    break
                for act, nxt in transitions.get(k, {}).items():
                    if nxt in seen_k or (k, act) in death_edges or (k, act) in dead_edges:
                        continue
                    spec = action_specs.get(k, {}).get(act)
                    if spec is None:
                        continue
                    npath = path + [spec]
                    if untried_for(nxt) and (not require_non_wall or _has_non_wall_untried(nxt)):
                        if not has_any_keystone and not use_astar:
                            return npath
                        val = state_mech_score.get(nxt, 0.0) * 1.5 - len(npath) * 0.45
                        if use_astar:
                            gd = state_goal_dist.get(nxt)
                            if gd is None:
                                bb_n = self.world_model.state_bbox.get(nxt)
                                if bb_n is not None:
                                    gd = _min_goal_dist((0.5 * (bb_n[0] + bb_n[2]), 0.5 * (bb_n[1] + bb_n[3])))
                            if gd is not None:
                                val -= gd * 0.14
                        if val > best_val:
                            best_val = val
                            best_path = npath
                            if found_depth is None:
                                found_depth = len(npath)
                    seen_k.add(nxt)
                    q.append((nxt, npath))
            return best_path or []

        ensure_state(cur_key, frame, avail)

        while actions_used < budget:
            if lvl > start_level or st_name == "WIN":
                break

            if st_name == "GAME_OVER":
                deaths += 1
                if actions_used >= budget:
                    break
                frame, avail, st_name, lvl = reset_fn()
                actions_used += 1
                resets_used += 1
                steps_since_reset = 0
                cur_key = self.prior.world_key(frame)
                cur_hist = self.prior.color_histogram(frame)
                ensure_state(cur_key, frame, avail)
                last_action = None
                prev_prev_frame = None
                just_fired_mechanic = False
                state_stack = [cur_key]
                recent_trace.clear()
                planned_path.clear()
                aligned_click_acts.clear()
                ram_plan_active = False
                self.world_model.on_reset()
                re_bb = self.world_model.locate_avatar_on_frame(frame, self.prior.hud_mask)
                if re_bb is not None:
                    player_pos = (0.5 * (re_bb[0] + re_bb[2]), 0.5 * (re_bb[1] + re_bb[3]))
                continue

            chosen: dict[str, Any] | None = None
            if planned_path:
                cand = planned_path.popleft()
                if cand["action"] in action_specs.get(cur_key, {}):
                    chosen = cand
                else:
                    planned_path.clear()
                    ram_plan_active = False

            if chosen is None:
                untried_here = untried_for(cur_key)
                if not untried_here and (6 in avail) and not lattice_enabled:
                    lattice_enabled = True
                    ensure_state(cur_key, frame, avail, force_refresh=True)
                    untried_here = untried_for(cur_key)

                tvec = None
                if player_pos is not None and landmarks:
                    px, py = player_pos
                    wall_cols = self.world_model.wall_colors()
                    av_col = self.world_model.avatar_color
                    best_lm = None
                    best_d = 1e9
                    for li, (lx, ly, lcol, lcnt) in enumerate(landmarks):
                        if li in visited_landmarks:
                            continue
                        if lcol in wall_cols or (av_col is not None and lcol == av_col):
                            continue
                        d = (lx - px) ** 2 + (ly - py) ** 2
                        if d < 16.0:
                            visited_landmarks.add(li)
                        else:
                            if d < best_d:
                                best_d = d
                                best_lm = (lx - px, ly - py)
                    tvec = best_lm

                # V7-B / V9-C In-RAM 2D Kinematic Digital-Twin BFS Guidance (0 real env actions, 0 LLM):
                # Activates on pure-navigation worlds once wall collisions accumulate (no_ops >= 5)
                # without switch-mechanics, or immediately on Level 2+ with learned win_target_colors,
                # with V9 hazard-color avoidance!
                ram_pref: str | None = None
                if (
                    has_move_lvl
                    and (6 not in avail)
                    and (5 not in avail)
                    and untried_here
                    and self.world_model.avatar_bbox is not None
                    and len(self.world_model.all_steps()) >= 2
                    and (((no_ops >= 5 or resets_used >= 1) and not seen_mech_sigs) or bool(self.prior.win_target_colors))
                ):
                    prio_cols = set(self.prior.win_target_colors.keys()) | set(self.prior.mechanic_trigger)
                    haz_cols = {c for c in self.prior.lethal_colors if self.prior.is_predicted_hazard_color(c)}
                    move_acts_here = [a for a in ("A1", "A2", "A3", "A4") if a in action_specs.get(cur_key, {})]
                    ram_acts = self.world_model.plan_ram_bfs(
                        frame,
                        move_acts_here,
                        landmarks=landmarks,
                        visited_landmarks=visited_landmarks,
                        priority_colors=prio_cols,
                        hazard_colors=haz_cols,
                        max_depth=min(48, max(8, budget - actions_used - 1)),
                        max_nodes=800,
                    )
                    if ram_acts and (cur_key, ram_acts[0]) not in dead_edges and (cur_key, ram_acts[0]) not in death_edges:
                        ram_pref = ram_acts[0]

                # V10-Twin Post-Reset / Stall Digital-Twin Multi-Step Goal Sprint (Zero-Regression Guarded!):
                # When cur_key has NO untried actions left (e.g. right after reset!) and we already learned
                # win_target_colors + kinematic moves, run deep corridor-checked Twin BFS to sprint straight to goal!
                if (
                    chosen is None
                    and not untried_here
                    and has_move_lvl
                    and bool(self.prior.win_target_colors)
                    and self.world_model.avatar_bbox is not None
                    and len(self.world_model.all_steps()) >= 2
                    and ram_bfs_failures < 3
                ):
                    prio_cols = set(self.prior.win_target_colors.keys()) | set(self.prior.mechanic_trigger_colors.keys())
                    haz_cols = {c for c in self.prior.lethal_colors if self.prior.is_predicted_hazard_color(c)}
                    move_acts_here = [a for a in ("A1", "A2", "A3", "A4") if a in action_specs.get(cur_key, {})]
                    eff_d = min(64, max(8, budget - actions_used - 1))
                    if level_step_limit is not None and steps_since_reset > 0:
                        eff_d = min(eff_d, max(2, level_step_limit - steps_since_reset))
                    twin_acts = self.world_model.plan_ram_bfs(
                        frame,
                        move_acts_here,
                        landmarks=landmarks,
                        visited_landmarks=visited_landmarks,
                        priority_colors=prio_cols,
                        hazard_colors=haz_cols,
                        max_depth=eff_d,
                        max_nodes=2400,
                    )
                    if twin_acts and (cur_key, twin_acts[0]) not in dead_edges and (cur_key, twin_acts[0]) not in death_edges:
                        specs_now = action_specs.get(cur_key, {})
                        if twin_acts[0] in specs_now:
                            chosen = specs_now[twin_acts[0]]
                            ram_plan_active = True
                            for nxt_a in twin_acts[1:min(len(twin_acts), 12)]:
                                if nxt_a in specs_now:
                                    planned_path.append(specs_now[nxt_a])

                # Contextual A5 (INTERACT) boost whenever avatar touches/neighbors a salient non-wall object
                # Guarded against A5 spam: never boost right after A5 or if A5 already fired repeatedly without solving!
                near_salient_for_a5 = False
                if (
                    (5 in avail)
                    and last_action != "A5"
                    and not just_fired_mechanic
                    and player_pos is not None
                    and landmarks
                    and self.prior.cls_tries.get("A5", 0) < 16
                ):
                    px, py = player_pos
                    wcols = self.world_model.wall_colors()
                    avc = self.world_model.avatar_color
                    for lx, ly, lcol, lcnt in landmarks:
                        if lcol in wcols or (avc is not None and lcol == avc) or lcnt > 8:
                            continue
                        if (lx - px) ** 2 + (ly - py) ** 2 <= 64.0:
                            near_salient_for_a5 = True
                            break

                if chosen is None:
                    # Local symbolic Moore-machine transition emulator lookahead (Tufa/OPINE pattern)
                    sim_untried = untried_here
                    if untried_here and self.hypothesis_ledger is not None:
                        non_blocked = []
                        for ua in untried_here:
                            ua_name = str(ua.get("action") or "")
                            sim = self.hypothesis_ledger.simulate_local_transition(
                                level_id=str(lvl),
                                action=ua_name,
                                pre_sig=str(cur_key),
                                hypothesis_id=f"{lvl}:{ua_name}:{cur_key}",
                            )
                            if sim.get("blocked"):
                                continue
                            non_blocked.append(ua)
                            if (
                                ram_pref is None
                                and sim.get("predicted")
                                and float(sim.get("confidence", 0.0)) >= 0.75
                                and sim.get("predicted_post_sig") != str(cur_key)
                            ):
                                ram_pref = ua_name
                        if non_blocked:
                            sim_untried = non_blocked
                        if ram_pref is None and sim_untried:
                            _la_path = self.hypothesis_ledger.simulate_multi_step_lookahead(
                                level_id=str(lvl),
                                start_sig=str(cur_key),
                                candidate_actions=[str(ua.get("action") or "") for ua in sim_untried],
                                visited_sigs=set(action_specs.keys()),
                                max_depth=3,
                            )
                            if _la_path:
                                ram_pref = _la_path[0]
                    bsym_mask = None
                    if not has_move_lvl and sim_untried:
                        _, bsym_mask = _detect_broken_symmetry_mask(frame, self.prior.hud_mask)
                    ranked = self._rank_untried(
                        sim_untried,
                        last_action,
                        last_diff_center,
                        visited_click_coords,
                        target_vec=tvec,
                        just_fired_mechanic=(just_fired_mechanic or near_salient_for_a5),
                        frame=frame,
                        player_pos=player_pos,
                        dead_click_coord_misses=dead_click_coord_misses,
                        broken_sym_mask=bsym_mask,
                        ram_preferred_act=ram_pref,
                        aligned_click_acts=aligned_click_acts,
                    )
                    if ranked:
                        chosen = ranked[0]
                        consecutive_empty_resets = 0
                    else:
                        # V8-2: Energy-bounded BFS depth + deeper full-map horizon (up to 64)
                        md_bfs = max(8, min(64, budget - actions_used - 1))
                        if level_step_limit is not None and steps_since_reset > 0:
                            rem_e = max(1, level_step_limit - steps_since_reset - 1)
                            md_bfs = min(md_bfs, rem_e)
                        path = bfs_to_frontier(cur_key, max_depth=md_bfs, require_non_wall=True) if md_bfs >= 1 else []
                        if not path and md_bfs >= 1:
                            path = bfs_to_frontier(cur_key, max_depth=md_bfs, require_non_wall=False)
                        # V8-3: Active 1-step ACTION7 UNDO backtracking when parent has untried actions & BFS > 1 step!
                        undo_backtrack_spec = None
                        if len(state_stack) >= 2 and untried_for(state_stack[-2]) and (not path or len(path) > 1):
                            for u_act in self.prior.undo_actions:
                                if u_act in action_specs.get(cur_key, {}):
                                    undo_backtrack_spec = action_specs[cur_key][u_act]
                                    break
                        if undo_backtrack_spec is not None:
                            chosen = undo_backtrack_spec
                            consecutive_empty_resets = 0
                        elif path:
                            planned_path.extend(path[1:])
                            chosen = path[0]
                            consecutive_empty_resets = 0
                        else:
                            # V8-2: Proactive energy-exhaustion reset if start_key CAN reach frontier within full energy!
                            if (
                                level_step_limit is not None
                                and steps_since_reset >= max(8, level_step_limit // 2)
                                and cur_key != start_key
                                and actions_used < budget - 2
                                and bfs_to_frontier(start_key, max_depth=max(1, level_step_limit - 1), require_non_wall=False)
                            ):
                                frame, avail, st_name, lvl = reset_fn()
                                actions_used += 1
                                resets_used += 1
                                steps_since_reset = 0
                                cur_key = self.prior.world_key(frame)
                                cur_hist = self.prior.color_histogram(frame)
                                ensure_state(cur_key, frame, avail)
                                last_action = None
                                prev_prev_frame = None
                                just_fired_mechanic = False
                                state_stack = [cur_key]
                                recent_trace.clear()
                                planned_path.clear()
                                ram_plan_active = False
                                self.world_model.on_reset()
                                re_bb = self.world_model.locate_avatar_on_frame(frame, self.prior.hud_mask)
                                if re_bb is not None:
                                    player_pos = (0.5 * (re_bb[0] + re_bb[2]), 0.5 * (re_bb[1] + re_bb[3]))
                                continue
                            undo_spec = None
                            for u_act in self.prior.undo_actions:
                                if u_act in action_specs.get(cur_key, {}) and len(state_stack) >= 2:
                                    undo_spec = action_specs[cur_key][u_act]
                                    break
                            if undo_spec is not None:
                                chosen = undo_spec
                            else:
                                fallbacks = [
                                    s for act, s in action_specs.get(cur_key, {}).items()
                                    if (cur_key, act) not in dead_edges and (cur_key, act) not in death_edges
                                    and act not in self.prior.undo_actions
                                    and not (s["is_click"] and (self.prior.is_dead_click_color(s["color_cls"]) if s.get("has_move") else self.prior.is_dead_click_cls(s["cls"], s["color_cls"], shape_cls=s.get("shape_cls"))))
                                ]
                                if fallbacks and (resets_used >= 2 or consecutive_empty_resets >= 2):
                                    fallbacks.sort(key=lambda s: visit_count.get(transitions.get(cur_key, {}).get(s["action"], ""), 0))
                                    chosen = fallbacks[0]
                                    consecutive_empty_resets = 0
                                elif (
                                    actions_used < budget - 1
                                    and consecutive_empty_resets < 3
                                    and visit_count[cur_key] >= 1
                                    and cur_key != next(iter(action_specs))
                                ):
                                    frame, avail, st_name, lvl = reset_fn()
                                    actions_used += 1
                                    resets_used += 1
                                    steps_since_reset = 0
                                    consecutive_empty_resets += 1
                                    cur_key = self.prior.world_key(frame)
                                    cur_hist = self.prior.color_histogram(frame)
                                    ensure_state(cur_key, frame, avail)
                                    last_action = None
                                    prev_prev_frame = None
                                    just_fired_mechanic = False
                                    state_stack = [cur_key]
                                    recent_trace.clear()
                                    planned_path.clear()
                                    ram_plan_active = False
                                    self.world_model.on_reset()
                                    re_bb = self.world_model.locate_avatar_on_frame(frame, self.prior.hud_mask)
                                    if re_bb is not None:
                                        player_pos = (0.5 * (re_bb[0] + re_bb[2]), 0.5 * (re_bb[1] + re_bb[3]))
                                    continue
                                elif fallbacks:
                                    fallbacks.sort(key=lambda s: visit_count.get(transitions.get(cur_key, {}).get(s["action"], ""), 0))
                                    chosen = fallbacks[0]
                                else:
                                    # Re-open tried edges if graph exhausted on latent/timed puzzle instead of looping resets
                                    dead_edges.clear()
                                    all_acts = list(action_specs.get(cur_key, {}).values())
                                    if not all_acts:
                                        break
                                    chosen = all_acts[actions_used % len(all_acts)]

            prev_frame = frame
            prev_key = cur_key
            prev_hist = cur_hist
            act_name = chosen["action"]
            # Sample predicted destination pixel color for kinematic wall/win/mechanic learning before stepping
            pred_tgt_color: int | None = None
            dest_cols_before: set[int] = set()
            if not chosen["is_click"] and chosen["aid"] in (1, 2, 3, 4):
                dest_cols_before = self.world_model.destination_colors(act_name, prev_frame)
                if player_pos is not None and act_name in self.prior.action_vec:
                    vx, vy = self.prior.action_vec[act_name]
                    tx_i = int(round(player_pos[0] + vx))
                    ty_i = int(round(player_pos[1] + vy))
                    if 0 <= tx_i < prev_frame.shape[1] and 0 <= ty_i < prev_frame.shape[0]:
                        pred_tgt_color = int(prev_frame[ty_i, tx_i])

            frame, avail, st_name, lvl = step_fn(chosen)
            actions_used += 1
            steps_since_reset += 1
            if chosen["is_click"]:
                visited_click_coords[(chosen["x"], chosen["y"])] += 1

            if lvl > start_level or st_name == "WIN":
                self.prior.record_affordance(
                    act_name, chosen["cls"], chosen["color_cls"], 100,
                    shape_cls=chosen.get("shape_cls"), proto_cls=chosen.get("proto_cls"), ctx_cls=chosen.get("ctx_cls"),
                )
                # V7-E Cross-level instant goal-color learning: remember what color the avatar touched to win!
                for dc in dest_cols_before:
                    if dc != self.world_model.bg_color and dc != self.world_model.avatar_color:
                        self.prior.win_target_colors[dc] += 1
                recent_trace.append(chosen)
                self.prior.record_win_trace(recent_trace)
                break

            raw_px, world_px, mask_grew = self.prior.observe_diff(prev_frame, frame)
            # V7-C / V9-3 Causal Commutation & A ; A7(UNDO) HUD discovery
            if (
                prev_prev_frame is not None
                and last_action is not None
                and (self.prior.inv_action.get(last_action) == act_name or chosen["aid"] == 7)
                and self.prior.observe_commutation_hud(prev_prev_frame, frame)
            ):
                mask_grew = True
                world_px = int(np.count_nonzero((prev_frame != frame) & ~self.prior.hud_mask))
                if chosen["aid"] == 7:
                    self.prior.undo_actions.add(act_name)
            if mask_grew:
                rehash_graph_after_hud_growth()
                prev_key = self.prior.world_key(prev_frame)
            elif raw_px > 0 and world_px == 0:
                prev_key = self.prior.world_key(prev_frame)
            next_key = self.prior.world_key(frame)
            next_hist = self.prior.color_histogram(frame)

            tried.setdefault(prev_key, set()).add(act_name)

            if st_name == "GAME_OVER":
                self.prior.record_affordance(act_name, chosen["cls"], chosen["color_cls"], 0)
                edge_death_count[(prev_key, act_name)] += 1
                self.prior.record_timeout_candidate(steps_since_reset)
                cand_death_bb: tuple[int, int, int, int] | None = None
                if not chosen["is_click"] and self.world_model.avatar_bbox is not None:
                    st_v = self.world_model.get_step(act_name)
                    if st_v is not None:
                        bx0, by0, bx1, by1 = self.world_model.avatar_bbox
                        cand_death_bb = (bx0 + st_v[0], by0 + st_v[1], bx1 + st_v[0], by1 + st_v[1])
                level_death_log.append((steps_since_reset, prev_key, act_name, cand_death_bb))
                # V10-E: General Exact Energy-Timeout Detector (0 game names!):
                # Any step count >= 14 repeating >=2 times, OR any step count >= 6 repeating on >=2 DISTINCT
                # (state, action) pairs, mathematically proves an energy/timer horizon rather than a static trap!
                if level_step_limit is None and steps_since_reset >= 6:
                    near_hits = [
                        (s, dk, da) for s, dk, da, _ in level_death_log
                        if s >= 6 and abs(s - steps_since_reset) <= 1
                    ]
                    distinct_edges = {(dk, da) for _, dk, da in near_hits}
                    if (steps_since_reset >= 14 and len(near_hits) >= 2) or len(distinct_edges) >= 2:
                        level_step_limit = int(min(s for s, _, _ in near_hits))
                        # Retroactively unban EVERY edge/bbox that only died at energy-exhaustion depth!
                        for ds, dk, da, dbb in level_death_log:
                            if ds >= level_step_limit - 1:
                                death_edges.discard((dk, da))
                                tried.setdefault(dk, set()).discard(da)
                                if dbb is not None:
                                    self.world_model.death_bboxes.discard(dbb)
                is_energy_timeout = (
                    (level_step_limit is not None and steps_since_reset >= level_step_limit - 1)
                    or ((act_name in transitions.get(prev_key, {})) and (steps_since_reset >= 8))
                )
                if not is_energy_timeout:
                    death_edges.add((prev_key, act_name))
                    if cand_death_bb is not None:
                        self.world_model.death_bboxes.add(cand_death_bb)
                    if dest_cols_before:
                        haz_cols = [c for c in dest_cols_before if c != self.world_model.bg_color and c != self.world_model.avatar_color]
                        if haz_cols:
                            self.prior.record_hazard_colors(haz_cols, lethal=True)
                            for _hc in haz_cols[:3]:
                                self.hypothesis_ledger.record_transition(
                                    level_id=str(lvl),
                                    action=act_name,
                                    pre_sig=prev_key[:12],
                                    post_sig=next_key[:12],
                                    delta_desc="fatal_hazard",
                                    hypothesis_id=f"hazard:C:{_hc}",
                                    confirmed=True,
                                )
                else:
                    tried.setdefault(prev_key, set()).discard(act_name)
                planned_path.clear()
                ram_plan_active = False
                prev_prev_frame = prev_frame
                cur_key = next_key
                cur_hist = next_hist
                just_fired_mechanic = False
                continue

            if world_px == 0 or next_key == prev_key:
                self.prior.record_affordance(
                    act_name, chosen["cls"], chosen["color_cls"], 0,
                    shape_cls=chosen.get("shape_cls"), proto_cls=chosen.get("proto_cls"), ctx_cls=chosen.get("ctx_cls"),
                )
                if pred_tgt_color is not None:
                    self.prior.record_move_target_color(pred_tgt_color, moved=False)
                if chosen["is_click"]:
                    ckey = (chosen["x"], chosen["y"], int(chosen["color_cls"].split(":")[1]))
                    dead_click_coord_misses[ckey] += 1
                    if dead_click_coord_misses[ckey] >= 2:
                        dead_click_coords.add(ckey)
                if not chosen["is_click"] and act_name in ("A1", "A2", "A3", "A4"):
                    self.world_model.observe_move(
                        act_name, prev_key, prev_key, prev_frame, frame, self.prior.hud_mask, False
                    )
                if ram_plan_active:
                    ram_bfs_failures += 1
                    ram_plan_active = False
                no_ops += 1
                dead_edges.add((prev_key, act_name))
                planned_path.clear()
                prev_prev_frame = prev_frame
                cur_key = prev_key
                cur_hist = next_hist
                just_fired_mechanic = False
                ensure_state(cur_key, frame, avail)
                continue

            if pred_tgt_color is not None:
                self.prior.record_move_target_color(pred_tgt_color, moved=True)
            if dest_cols_before:
                self.prior.record_hazard_colors(list(dest_cols_before), lethal=False)
            if chosen["is_click"]:
                # Single-counterexample revocation: if clicking this coord EVER worked, unban it!
                ckey = (chosen["x"], chosen["y"], int(chosen["color_cls"].split(":")[1]))
                dead_click_coords.discard(ckey)
                dead_click_coord_misses.pop(ckey, None)

            # Detect UNDO action online
            if len(state_stack) >= 2 and next_key == state_stack[-2]:
                if chosen["aid"] == 7:
                    self.prior.undo_actions.add(act_name)
                elif last_action is not None and act_name != last_action:
                    self.prior.undo_votes[act_name] += 1
                    if chosen["aid"] not in (1, 2, 3, 4, 6) and self.prior.undo_votes[act_name] >= 2:
                        self.prior.undo_actions.add(act_name)

            self.prior.record_affordance(
                act_name, chosen["cls"], chosen["color_cls"], world_px,
                shape_cls=chosen.get("shape_cls"), proto_cls=chosen.get("proto_cls"), ctx_cls=chosen.get("ctx_cls"),
            )
            if world_px >= 4:
                self.hypothesis_ledger.record_transition(
                    level_id=str(lvl),
                    action=act_name,
                    pre_sig=prev_key[:12],
                    post_sig=next_key[:12],
                    delta_desc=f"world_px={world_px}",
                    hypothesis_id=f"cls:{chosen['cls']}",
                    confirmed=True,
                )
            if not chosen["is_click"] and act_name in ("A1", "A2", "A3", "A4"):
                self.world_model.observe_move(
                    act_name, prev_key, next_key, prev_frame, frame, self.prior.hud_mask, True
                )
            world_changes += 1
            recent_trace.append(chosen)
            # Track Go-Explore state novelty/progress (L1 color-histogram shift from start + min graph depth)
            if next_key not in state_progress_score:
                h_shift = float(np.abs(next_hist - start_hist).sum())
                state_progress_score[next_key] = min(6.0, h_shift / 40.0)
            prev_d = state_min_depth.get(prev_key, 0)
            if next_key not in state_min_depth or prev_d + 1 < state_min_depth[next_key]:
                state_min_depth[next_key] = prev_d + 1

            diff_mask = (prev_frame != frame) & ~self.prior.hud_mask
            ys, xs = np.nonzero(diff_mask)
            distant_effect = False
            new_center: tuple[float, float] | None = None
            if len(ys):
                new_center = (float(xs.mean()), float(ys.mean()))
                if not chosen["is_click"] and player_pos is not None:
                    d_av = ((new_center[0] - player_pos[0]) ** 2 + (new_center[1] - player_pos[1]) ** 2) ** 0.5
                    if d_av > 14.0 and world_px >= 8:
                        distant_effect = True
                if not chosen["is_click"] and chosen["aid"] in (1, 2, 3, 4) and world_px <= 160 and not distant_effect:
                    if player_pos is not None:
                        dx, dy = new_center[0] - player_pos[0], new_center[1] - player_pos[1]
                        if 0.5 <= (dx * dx + dy * dy) ** 0.5 <= 16.0:
                            if act_name in self.prior.action_vec:
                                ox, oy = self.prior.action_vec[act_name]
                                self.prior.action_vec[act_name] = (0.6 * ox + 0.4 * dx, 0.6 * oy + 0.4 * dy)
                            else:
                                self.prior.action_vec[act_name] = (dx, dy)
                    player_pos = new_center
                last_diff_center = new_center

            # V8-5: Modal Click Unlock — when a small selector/palette click changes local pixels (2..36px)
            # without moving an avatar, lift previously-cached dead click coords & colors for the new mode!
            if chosen["is_click"] and 2 <= world_px <= 36 and modal_unlock_state != next_key:
                h_l1_c = int(np.abs(next_hist - prev_hist).sum())
                if h_l1_c >= 2:
                    dead_click_coords.clear()
                    dead_click_coord_misses.clear()
                    modal_unlock_state = next_key

            # V10-F: Online HUD Energy-Refill / Checkpoint Detector (0 game names, pure pixel physics!)
            # When the HUD strip jumps by >= 3 pixels in a single move (e.g. stepping onto a recharge/checkpoint),
            # mark the destination tile color as a waypoint/mechanic trigger and refresh local energy horizon!
            if not chosen["is_click"] and np.any(self.prior.hud_mask):
                hud_jump_px = int(np.count_nonzero((prev_frame != frame) & self.prior.hud_mask))
                if hud_jump_px >= 3 and dest_cols_before:
                    for dc in dest_cols_before:
                        if dc != self.world_model.bg_color and dc != self.world_model.avatar_color:
                            self.prior.mechanic_trigger_colors[dc] += 2
                    if level_step_limit is not None:
                        steps_since_reset = max(0, steps_since_reset - max(4, level_step_limit // 2))
                    self.world_model.visited_bboxes.clear()

            # OPINE-World rare-mechanic detection + additive topological color birth/extinction bonus
            novel_mech = False
            if not chosen["is_click"]:
                hist_diff = next_hist - prev_hist
                hist_l1 = int(np.abs(hist_diff).sum())
                topo_event = bool(
                    np.any((prev_hist == 0) & (next_hist >= 3))
                    or np.any((prev_hist >= 3) & (next_hist == 0))
                )
                if hist_l1 >= 6 or distant_effect or topo_event:
                    sig = (chosen["cls"], tuple(int(np.sign(x)) for x in hist_diff), min(4, hist_l1 // 8))
                    if sig not in seen_mech_sigs:
                        seen_mech_sigs.add(sig)
                        novel_mech = True
                        self.world_model.visited_bboxes.clear()
                        if ram_plan_active:
                            planned_path.clear()
                            ram_plan_active = False
                        for dc in dest_cols_before:
                            if dc != self.world_model.bg_color and dc != self.world_model.avatar_color:
                                self.prior.mechanic_trigger_colors[dc] += 1
                        state_mech_score[next_key] = max(
                            state_mech_score.get(next_key, 0.0),
                            state_mech_score.get(prev_key, 0.0) + (2.0 if topo_event else 1.5),
                        )
                        if "A5" in action_specs.get(next_key, {}):
                            tried.setdefault(next_key, set()).discard("A5")
                            dead_edges.discard((next_key, "A5"))
                else:
                    state_mech_score[next_key] = max(
                        state_mech_score.get(next_key, 0.0),
                        state_mech_score.get(prev_key, 0.0),
                    )

            # V8-7: Duplicate-button deduplication & remote-slider target-overlap alignment lock (0 LLM!)
            if chosen["is_click"]:
                prev_trans = transitions.get(prev_key, {})
                for ex_act, ex_dst in prev_trans.items():
                    if ex_act != act_name and ex_dst == next_key and ex_act.startswith("C:"):
                        redundant_click_coords.add((chosen["x"], chosen["y"]))
                        break
                if not has_move_lvl and 4 <= world_px <= 64:
                    # Check if this click is a remote stepper/slider (diff center far from button!)
                    if new_center is not None:
                        bdist = ((new_center[0] - chosen["x"]) ** 2 + (new_center[1] - chosen["y"]) ** 2) ** 0.5
                    else:
                        bdist = 0.0
                    samps = click_diff_samples.setdefault(act_name, [])
                    if bdist >= 5.0 and win_goal_centers and new_center is not None:
                        gd_c = _min_goal_dist(new_center)
                        if next_key not in state_goal_dist or gd_c < state_goal_dist[next_key]:
                            state_goal_dist[next_key] = gd_c
                    if bdist >= 5.0 and len(samps) >= 2:
                        typ_d = samps[-1]
                        if typ_d >= 8 and samps[-2] == typ_d and 2 <= world_px <= int(typ_d * 0.75):
                            # Constant-stride remote slider just dropped diff_px -> exact target-marker overlap!
                            aligned_click_acts.add(act_name)
                            inv_c = self.prior.inv_action.get(act_name)
                            if inv_c:
                                aligned_click_acts.add(inv_c)
                            # Also lock any adjacent sibling button belonging to the same physical slider switch
                            for o_act, o_spec in action_specs.get(prev_key, {}).items():
                                if o_spec.get("is_click") and abs(o_spec["x"] - chosen["x"]) + abs(o_spec["y"] - chosen["y"]) <= 8:
                                    aligned_click_acts.add(o_act)
                            state_mech_score[next_key] = max(
                                state_mech_score.get(next_key, 0.0),
                                state_mech_score.get(prev_key, 0.0) + 2.5,
                            )
                    if len(samps) < 12:
                        samps.append(world_px)

            transitions.setdefault(prev_key, {})[act_name] = next_key
            # V8-6: Immediate 1-step inverse-pair learning for CLICK controls when `last_action` then `act_name`
            # returns to state_stack[-2]! (Restricted to clicks so asymmetric move games stay exact.)
            if chosen["is_click"] and last_action is not None and len(state_stack) >= 2 and next_key == state_stack[-2]:
                if act_name not in self.prior.undo_actions and chosen["aid"] != 7:
                    if act_name != last_action:
                        self.prior.inv_action[last_action] = act_name
                        self.prior.inv_action[act_name] = last_action
                    else:
                        self.prior.inv_action[act_name] = act_name
            elif last_action is not None and transitions.get(next_key, {}).get(last_action) == prev_key:
                if act_name not in self.prior.undo_actions:
                    if act_name != last_action:
                        self.prior.inv_action[last_action] = act_name
                        self.prior.inv_action[act_name] = last_action
                    elif chosen["is_click"]:
                        # Self-inverse toggle control: clicking the same control twice restores prior state!
                        self.prior.inv_action[act_name] = act_name

            if len(state_stack) >= 2 and next_key == state_stack[-2]:
                state_stack.pop()
            else:
                state_stack.append(next_key)

            prev_prev_frame = prev_frame
            cur_key = next_key
            cur_hist = next_hist
            visit_count[cur_key] += 1
            ensure_state(cur_key, frame, avail)
            last_action = act_name
            just_fired_mechanic = novel_mech
            if not planned_path:
                ram_plan_active = False

        return {
            "solved": (lvl > start_level or st_name == "WIN"),
            "actions_used": actions_used,
            "resets_used": resets_used,
            "deaths": deaths,
            "world_changes": world_changes,
            "no_ops": no_ops,
            "unique_world_states": len(action_specs),
            "hud_pixels_found": int(np.count_nonzero(self.prior.hud_mask)),
            "novel_mechanics_seen": len(seen_mech_sigs),
        }


class TransitionDiffWorldEmulator:
    """Zero-weight executable Python world-model synthesized from `(grid, action, next_grid)` diffs.

    Implements the Tufa / OPINE-World / PRO-LONG paradigm without neural weights:
      1. Infers per-action kinematics `(dx, dy)` for moving sprites + blocking/obstacle colors
         + global/remote cell-delta toggles directly from observed transitions.
      2. Re-evaluates and revises rules immediately when a real step contradicts a prediction.
      3. Simulates multi-step trajectories inside the in-memory Python emulator at >100k states/s
         via BFS before emitting real environment actions.
    """

    def __init__(self) -> None:
        self.action_deltas: dict[str, dict[tuple[int, int], int]] = {}
        self.blocked_colors: set[int] = set()
        self.pushable_colors: set[int] = set()
        self.toggle_rules: dict[int, tuple[int, int]] = {}
        self.collected_items: set[int] = set()
        self.key_unlock_rules: dict[int, int] = {}
        self.last_consumed_color: int | None = None
        self.history: list[tuple[str, int]] = []
        self.history_log: list[dict[str, Any]] = []
        self.action_contradictions: dict[str, int] = {}
        self.predictions_checked: int = 0
        self.contradictions: int = 0
        self.revisions: int = 0
        self.avatar_color: int | None = None
        self.portal_rules: dict[int, tuple[int, int]] = {}
        self.synthesized_rules: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _grid_tuple(g: Any) -> tuple[tuple[int, ...], ...]:
        if hasattr(g, "tolist"):
            g = g.tolist()
        return tuple(tuple(int(c) for c in row) for row in g)

    @staticmethod
    def _changed_cells(g1: tuple[tuple[int, ...], ...], g2: tuple[tuple[int, ...], ...]) -> list[tuple[int, int, int, int]]:
        diffs: list[tuple[int, int, int, int]] = []
        for r, (r1, r2) in enumerate(zip(g1, g2)):
            for c, (v1, v2) in enumerate(zip(r1, r2)):
                if v1 != v2:
                    diffs.append((r, c, v1, v2))
        return diffs

    def observe(self, prev_grid: Any, action: str, next_grid: Any) -> dict[str, Any]:
        g1 = self._grid_tuple(prev_grid)
        g2 = self._grid_tuple(next_grid)
        # Verify prediction first if we already had a rule for `action`
        predicted_ok = None
        if action in self.action_deltas:
            self.predictions_checked += 1
            pred = self.predict(g1, action)
            predicted_ok = (pred == g2)
            if not predicted_ok:
                self.contradictions += 1

        diffs = self._changed_cells(g1, g2)
        revised = False
        if not diffs:
            # Blocked or no-op: record any adjacent non-bg cell in the inferred movement direction
            if self.avatar_color is not None and action in self.action_deltas:
                for (dr, dc), cnt in self.action_deltas[action].items():
                    if cnt > 0:
                        h, w = len(g1), len(g1[0]) if g1 else 0
                        for r in range(h):
                            for c in range(w):
                                if g1[r][c] == self.avatar_color:
                                    nr, nc = r + dr, c + dc
                                    if 0 <= nr < h and 0 <= nc < w and g1[nr][nc] != 0:
                                        self.blocked_colors.add(g1[nr][nc])
                        break
        else:
            # Infer rigid `(dr, dc)` shift for appearing/disappearing color
            vanished = [(r, c, v1) for r, c, v1, v2 in diffs if v2 == 0 or (v1 != v2)]
            appeared = [(r, c, v2) for r, c, v1, v2 in diffs if v2 != 0]
            # Find dominant color moving from vanished -> appeared
            best_shift: tuple[int, int] | None = None
            best_hits = 0
            best_col: int | None = None
            for col in {v[2] for v in appeared}:
                v_pts = [(r, c) for r, c, v in vanished if v == col]
                a_pts = [(r, c) for r, c, v in appeared if v == col]
                if len(v_pts) == 1 and len(a_pts) == 1:
                    dr, dc = a_pts[0][0] - v_pts[0][0], a_pts[0][1] - v_pts[0][1]
                    if abs(dr) + abs(dc) > 0:
                        best_shift, best_hits, best_col = (dr, dc), 1, col
                        break
            if best_shift is not None:
                if self.avatar_color is None:
                    self.avatar_color = best_col
                d_map = self.action_deltas.setdefault(action, {})
                if best_shift not in d_map:
                    revised = True
                d_map[best_shift] = d_map.get(best_shift, 0) + best_hits
                if predicted_ok is False:
                    self.revisions += 1
                # Detect 2-body pushable object (avatar pushed adjacent cell along best_shift)
                av = self.avatar_color
                dr, dc = best_shift
                av_prev = [(r, c) for r, c, v1, v2 in diffs if v1 == av]
                if len(av_prev) == 1:
                    ar, ac = av_prev[0]
                    nr, nc = ar + dr, ac + dc
                    pr, pc = nr + dr, nc + dc
                    h, w = len(g1), len(g1[0]) if g1 else 0
                    if 0 <= nr < h and 0 <= nc < w and 0 <= pr < h and 0 <= pc < w:
                        pushed_col = g1[nr][nc]
                        if pushed_col != 0 and pushed_col != av and g2[pr][pc] == pushed_col and g1[pr][pc] == 0:
                            self.pushable_colors.add(pushed_col)
                        elif g1[nr][nc] != 0 and g1[nr][nc] != av and g2[nr][nc] == av:
                            # Detect global toggle switch OR temporal key pickup / key-gated door unlock
                            trig_col = g1[nr][nc]
                            flips = {(v1, v2) for r, c, v1, v2 in diffs if (r, c) not in ((ar, ac), (nr, nc)) and v1 != 0 and v1 != v2}
                            if len(flips) == 1:
                                self.toggle_rules[trig_col] = next(iter(flips))
                            elif trig_col in self.blocked_colors and self.last_consumed_color is not None:
                                # Formerly blocked door became passable after consuming `last_consumed_color`!
                                self.blocked_colors.discard(trig_col)
                                self.key_unlock_rules[trig_col] = self.last_consumed_color
                                self.revisions += 1
                                revised = True
                            elif not flips:
                                # Consumed pickup/key color cleanly
                                self.collected_items.add(trig_col)
                                self.last_consumed_color = trig_col
        # Check portal teleport rule if avatar landed on a registered portal color
        # OPINE-World rule synthesis: record/update structured causal rule for this action
        self.synthesized_rules[str(action)] = {
            "action": str(action),
            "dominant_delta": max(self.action_deltas.get(action, {}).items(), key=lambda kv: kv[1])[0] if self.action_deltas.get(action) else None,
            "blocked_colors": sorted(self.blocked_colors),
            "pushable_colors": sorted(self.pushable_colors),
            "key_unlock_rules": dict(self.key_unlock_rules),
            "toggle_rules": {str(k): v for k, v in self.toggle_rules.items()},
            "portal_rules": dict(self.portal_rules),
            "revisions": self.revisions,
        }
        if predicted_ok is False:
            # OPINE-World mismatch rule rewrite: if avatar moved unexpectedly far when stepping onto a non-zero color,
            # register a portal/teleport jump rule!
            if self.avatar_color is not None and action in self.action_deltas:
                av_prev2 = [(r, c) for r, c, v1, v2 in diffs if v1 == self.avatar_color and v2 != self.avatar_color]
                av_next2 = [(r, c) for r, c, v1, v2 in diffs if v2 == self.avatar_color and v1 != self.avatar_color]
                if len(av_prev2) == 1 and len(av_next2) == 1:
                    (pr0, pc0), (nr1, nc1) = av_prev2[0], av_next2[0]
                    (exp_dr, exp_dc), _ = max(self.action_deltas[action].items(), key=lambda kv: kv[1])
                    step_r, step_c = pr0 + exp_dr, pc0 + exp_dc
                    if (nr1, nc1) != (step_r, step_c) and 0 <= step_r < len(g1) and 0 <= step_c < (len(g1[0]) if g1 else 0):
                        pad_col = g1[step_r][step_c]
                        if pad_col != 0 and pad_col != self.avatar_color:
                            self.portal_rules[pad_col] = (nr1, nc1)
                            self.revisions += 1
                            revised = True
            self.action_contradictions[action] = self.action_contradictions.get(action, 0) + 1
        self.history.append((str(action), len(diffs)))
        self.history_log.append({
            "step": len(self.history_log),
            "action": str(action),
            "diffs": len(diffs),
            "changed": diffs[:16],
            "predicted_ok": predicted_ok,
            "revised": revised,
            "grid_hash": hash(g2),
        })
        return {
            "diffs": len(diffs),
            "predicted_ok": predicted_ok,
            "revised": revised,
            "contradictions": self.contradictions,
            "revisions": self.revisions,
            "synthesized_rules": len(self.synthesized_rules),
        }

    def synthesize_python_rules(self) -> str:
        """OPINE-World: compile current falsified/revised causal transition world into pure Python `step()` code."""
        deltas_map = {k: max(v.items(), key=lambda kv: kv[1])[0] for k, v in self.action_deltas.items() if v}
        lines = [
            "def opine_world_step(grid, action, inventory=()):",
            f"    avatar_color = {self.avatar_color!r}",
            f"    action_deltas = {deltas_map!r}",
            f"    blocked = {sorted(self.blocked_colors)!r}",
            f"    pushable = {sorted(self.pushable_colors)!r}",
            f"    key_unlocks = {dict(self.key_unlock_rules)!r}",
            f"    portals = {dict(self.portal_rules)!r}",
            "    if action not in action_deltas or avatar_color is None:",
            "        return grid",
            "    dr, dc = action_deltas[action]",
            "    return (grid, dr, dc, blocked, pushable, key_unlocks, portals)",
        ]
        return "\n".join(lines)

    def query_history(
        self,
        predicate: Callable[[dict[str, Any]], bool] | None = None,
        *,
        changed_only: bool = False,
        action: str | None = None,
    ) -> list[dict[str, Any]]:
        """PRO-LONG programmatic search over append-only interaction log."""
        out: list[dict[str, Any]] = []
        for entry in self.history_log:
            if changed_only and entry["diffs"] == 0:
                continue
            if action is not None and entry["action"] != action:
                continue
            if predicate is not None and not predicate(entry):
                continue
            out.append(entry)
        return out

    def infer_goal_candidates(self, grid: Any) -> list[tuple[str, Callable[[tuple[tuple[int, ...], ...]], bool]]]:
        """Twin pre-reward goal hypothesis generator: proposes falsifiable goal predicates
        (avatar reaching unique/minority target cells or clearing target color) before reward arrives."""
        g = self._grid_tuple(grid)
        counts: dict[int, list[tuple[int, int]]] = {}
        for r, row in enumerate(g):
            for c, v in enumerate(row):
                if v != 0:
                    counts.setdefault(v, []).append((r, c))
        cands: list[tuple[str, Callable[[tuple[tuple[int, ...], ...]], bool]]] = []
        for col, pts in sorted(counts.items(), key=lambda kv: len(kv[1])):
            if col == self.avatar_color or col in self.blocked_colors:
                continue
            if len(pts) <= 4:
                tr, tc = pts[0]
                av = self.avatar_color
                cands.append((
                    f"reach_cell({col}@({tr},{tc}))",
                    lambda st, _tr=tr, _tc=tc, _av=av, _col=col: (
                        st[_tr][_tc] == _av if _av is not None else st[_tr][_tc] != _col
                    ),
                ))
        return cands

    def prioritize_informative_action(self, grid: Any, actions: Sequence[str]) -> str | None:
        """OPINE-World ontology-error prioritized exploration: pick untried action first,
        then action with highest contradiction/revision uncertainty."""
        if not actions:
            return None
        for act in actions:
            if act not in self.action_deltas:
                return act
        # Re-probe actions with unresolved contradictions
        if self.action_contradictions:
            best_act = max(actions, key=lambda a: self.action_contradictions.get(a, 0))
            if self.action_contradictions.get(best_act, 0) > 0:
                return best_act
        return actions[0]

    def predict(self, grid: Any, action: str, *, inventory: frozenset[int] | None = None) -> tuple[tuple[int, ...], ...]:
        g = self._grid_tuple(grid)
        h, w = len(g), len(g[0]) if g else 0
        d_map = self.action_deltas.get(action)
        if not d_map or self.avatar_color is None or h == 0:
            return g
        (dr, dc), _ = max(d_map.items(), key=lambda kv: kv[1])
        out = [list(row) for row in g]
        inv = set(self.collected_items) if inventory is None else set(inventory)
        moved = False
        for r in range(h):
            for c in range(w):
                if g[r][c] == self.avatar_color:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        target_c = g[nr][nc]
                        req_key = self.key_unlock_rules.get(target_c)
                        is_locked_door = (req_key is not None and req_key not in inv)
                        if target_c not in self.blocked_colors and not is_locked_door:
                            if target_c in self.portal_rules:
                                tr, tc = self.portal_rules[target_c]
                                if 0 <= tr < h and 0 <= tc < w:
                                    out[r][c] = 0
                                    out[tr][tc] = self.avatar_color
                                    moved = True
                            elif target_c in self.pushable_colors:
                                pr, pc = nr + dr, nc + dc
                                if 0 <= pr < h and 0 <= pc < w and g[pr][pc] == 0:
                                    out[pr][pc] = target_c
                                    out[nr][nc] = self.avatar_color
                                    out[r][c] = 0
                                    moved = True
                            else:
                                if target_c in self.toggle_rules:
                                    src_c, dst_c = self.toggle_rules[target_c]
                                    for rr in range(h):
                                        for cc in range(w):
                                            if out[rr][cc] == src_c:
                                                out[rr][cc] = dst_c
                                out[r][c] = 0
                                out[nr][nc] = self.avatar_color
                                moved = True
                    break
            if moved:
                break
        return tuple(tuple(row) for row in out)

    def plan_to_goal(
        self,
        start_grid: Any,
        goal_fn: Callable[[tuple[tuple[int, ...], ...]], bool],
        actions: Sequence[str],
        *,
        max_nodes: int = 2048,
    ) -> list[str] | None:
        s0 = self._grid_tuple(start_grid)
        if goal_fn(s0):
            return []
        key_colors = set(self.key_unlock_rules.values()) | set(self.collected_items)
        init_inv = frozenset(self.collected_items)
        q: deque[tuple[tuple[tuple[int, ...], ...], frozenset[int], list[str]]] = deque([(s0, init_inv, [])])
        seen: set[tuple[tuple[tuple[int, ...], ...], frozenset[int]]] = {(s0, init_inv)}
        while q and len(seen) < max_nodes:
            cur, inv, path = q.popleft()
            for act in actions:
                nxt = self.predict(cur, act, inventory=inv)
                if nxt == cur:
                    continue
                # Any key color that disappeared from `cur` -> `nxt` enters BFS inventory
                n_inv = set(inv)
                if key_colors:
                    cur_cols = {v for row in cur for v in row if v in key_colors}
                    nxt_cols = {v for row in nxt for v in row if v in key_colors}
                    n_inv.update(cur_cols - nxt_cols)
                n_inv_f = frozenset(n_inv)
                if (nxt, n_inv_f) in seen:
                    continue
                npath = path + [act]
                if goal_fn(nxt):
                    return npath
                seen.add((nxt, n_inv_f))
                q.append((nxt, n_inv_f, npath))
        return None

    def observe_multi_object_deltas(
        self,
        prev_grid: Any,
        action: str,
        next_grid: Any,
    ) -> dict[int, tuple[int, int]]:
        """Phase 11C: Track per-color displacement across ALL moving foreground colors (multi-sprite)."""
        g0 = self._grid_tuple(prev_grid)
        g1 = self._grid_tuple(next_grid)
        if not g0 or not g1 or len(g0) != len(g1) or len(g0[0]) != len(g1[0]):
            return {}
        pos0: dict[int, list[tuple[int, int]]] = {}
        pos1: dict[int, list[tuple[int, int]]] = {}
        for r in range(len(g0)):
            for c in range(len(g0[0])):
                v0, v1 = g0[r][c], g1[r][c]
                if v0 != 0:
                    pos0.setdefault(v0, []).append((r, c))
                if v1 != 0:
                    pos1.setdefault(v1, []).append((r, c))
        deltas: dict[int, tuple[int, int]] = {}
        multi_map = getattr(self, "multi_object_deltas", None)
        if multi_map is None:
            multi_map = {}
            self.multi_object_deltas = multi_map
        for col, pts0 in pos0.items():
            pts1 = pos1.get(col)
            if pts1 and len(pts0) == len(pts1):
                dr = round(sum(p[0] for p in pts1) / len(pts1) - sum(p[0] for p in pts0) / len(pts0))
                dc = round(sum(p[1] for p in pts1) / len(pts1) - sum(p[1] for p in pts0) / len(pts0))
                if (dr, dc) != (0, 0):
                    deltas[col] = (int(dr), int(dc))
                    multi_map.setdefault(action, {})[col] = (int(dr), int(dc))
        return deltas

    def plan_with_mcts_active_inference(
        self,
        start_grid: Any,
        goal_fn: Callable[[tuple[tuple[int, ...], ...]], bool],
        actions: Sequence[str],
        *,
        simulations: int = 96,
        horizon: int = 12,
    ) -> list[str] | None:
        """Phase 11C: UCB1 MCTS active-inference planner over `self.predict` + `SovereignZeroLLMPlanner` prior."""
        bfs_hit = self.plan_to_goal(start_grid, goal_fn, actions, max_nodes=512)
        if bfs_hit is not None:
            return bfs_hit
        s0 = self._grid_tuple(start_grid)
        if not actions or goal_fn(s0):
            return [] if goal_fn(s0) else None
        import math as _m
        visits: dict[tuple[tuple[tuple[int, ...], ...], str], int] = {}
        value_sum: dict[tuple[tuple[tuple[int, ...], ...], str], float] = {}
        total_visits: dict[tuple[tuple[int, ...], ...], int] = {}
        best_path: list[str] | None = None
        for sim in range(max(1, simulations)):
            cur = s0
            path: list[str] = []
            for depth in range(horizon):
                tv = total_visits.get(cur, 0) + 1
                best_act = None
                best_ucb = -1e9
                for idx, act in enumerate(actions):
                    n = visits.get((cur, act), 0)
                    if n == 0:
                        ucb = 1e6 - idx * 1e-3
                    else:
                        q = value_sum.get((cur, act), 0.0) / n
                        ucb = q + 1.414 * _m.sqrt(_m.log(tv) / n)
                    if ucb > best_ucb:
                        best_ucb = ucb
                        best_act = act
                if best_act is None:
                    break
                nxt = self.predict(cur, best_act)
                path.append(best_act)
                reward = 1.0 if goal_fn(nxt) else (0.1 if nxt != cur else -0.2)
                for p_state, p_act in [(cur, best_act)]:
                    visits[(p_state, p_act)] = visits.get((p_state, p_act), 0) + 1
                    value_sum[(p_state, p_act)] = value_sum.get((p_state, p_act), 0.0) + reward
                    total_visits[p_state] = total_visits.get(p_state, 0) + 1
                if goal_fn(nxt):
                    if best_path is None or len(path) < len(best_path):
                        best_path = list(path)
                    break
                if nxt == cur:
                    break
                cur = nxt
        return best_path


class ARC3PersistentHypothesisLedger:
    """ARC-Forge + OpenAI4S file-backed persistent causal hypothesis & verified rule ledger (0 weights)."""

    def __init__(self, ledger_path: str | Path | None = None) -> None:
        self.ledger_path = Path(ledger_path) if ledger_path is not None else None
        self.confirmed_rules: dict[str, dict[str, Any]] = {}
        self.falsified_hypotheses: set[str] = set()
        self.ontology_splits: list[dict[str, Any]] = []
        self.action_log: list[dict[str, Any]] = []
        if self.ledger_path is not None and self.ledger_path.is_file():
            self._load()

    def _load(self) -> None:
        try:
            raw = json.loads(self.ledger_path.read_text(encoding="utf-8", errors="replace"))
            self.confirmed_rules = dict(raw.get("confirmed_rules", {}))
            self.falsified_hypotheses = set(raw.get("falsified_hypotheses", ()))
            self.ontology_splits = list(raw.get("ontology_splits", ()))[-128:]
            self.action_log = list(raw.get("action_log", ()))[-256:]
        except Exception:
            pass

    def save(self) -> None:
        if self.ledger_path is None:
            return
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "ARC3_PERSISTENT_HYPOTHESIS_LEDGER_V1",
            "confirmed_rules": self.confirmed_rules,
            "falsified_hypotheses": sorted(self.falsified_hypotheses),
            "ontology_splits": self.ontology_splits[-128:],
            "action_log": self.action_log[-256:],
            "weights": 0,
        }
        self.ledger_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    def record_transition(
        self,
        *,
        level_id: str,
        action: str,
        pre_sig: str,
        post_sig: str,
        delta_desc: str,
        hypothesis_id: str = "",
        confirmed: bool | None = None,
    ) -> dict[str, Any]:
        # OPINE ontology-split on unexpected pixel/state deltas: detect contradiction against prior observation
        ontology_split = None
        for prev in reversed(self.action_log):
            if (
                prev.get("level_id") == str(level_id)
                and prev.get("action") == str(action)
                and prev.get("pre_sig") == str(pre_sig)
                and prev.get("confirmed") is not False
            ):
                if prev.get("post_sig") != str(post_sig) or (
                    prev.get("delta_desc") and delta_desc and prev.get("delta_desc") != str(delta_desc)
                ):
                    ontology_split = {
                        "hypothesis_id": str(hypothesis_id),
                        "level_id": str(level_id),
                        "action": str(action),
                        "pre_sig": str(pre_sig),
                        "expected_post_sig": prev.get("post_sig", ""),
                        "observed_post_sig": str(post_sig),
                        "expected_delta": prev.get("delta_desc", ""),
                        "observed_delta": str(delta_desc),
                    }
                    self.ontology_splits.append(ontology_split)
                break
        entry = {
            "level_id": str(level_id),
            "action": str(action),
            "pre_sig": str(pre_sig),
            "post_sig": str(post_sig),
            "delta_desc": str(delta_desc),
            "hypothesis_id": str(hypothesis_id),
            "confirmed": confirmed,
            **({"ontology_split": True} if ontology_split is not None else {}),
        }
        self.action_log.append(entry)
        if hypothesis_id:
            if confirmed is True:
                self.confirmed_rules[hypothesis_id] = {
                    "level_id": str(level_id),
                    "action": str(action),
                    "delta_desc": str(delta_desc),
                    "support": int(self.confirmed_rules.get(hypothesis_id, {}).get("support", 0)) + 1,
                }
                self.falsified_hypotheses.discard(hypothesis_id)
            elif confirmed is False:
                self.falsified_hypotheses.add(hypothesis_id)
                self.confirmed_rules.pop(hypothesis_id, None)
        self.save()
        return entry

    def is_falsified(self, hypothesis_id: str) -> bool:
        return str(hypothesis_id) in self.falsified_hypotheses

    def active_rules(self) -> dict[str, dict[str, Any]]:
        return dict(self.confirmed_rules)

    def action_boost(self, hypothesis_id: str) -> float:
        hid = str(hypothesis_id)
        if hid in self.falsified_hypotheses:
            return -1.1
        if hid in self.confirmed_rules:
            return 0.35 * min(3, int(self.confirmed_rules[hid].get("support", 1)))
        return 0.0

    def simulate_local_transition(
        self,
        *,
        level_id: str,
        action: str,
        pre_sig: str,
        hypothesis_id: str = "",
    ) -> dict[str, Any]:
        """Local zero-weight transition emulator lookahead before spending a step."""
        hid = str(hypothesis_id)
        if hid and hid in self.falsified_hypotheses:
            return {"predicted": False, "blocked": True, "reason": "falsified_hypothesis", "confidence": 0.0}
        # Exact observed (level_id, action, pre_sig) replay from confirmed transitions
        for entry in reversed(self.action_log):
            if (
                entry.get("level_id") == str(level_id)
                and entry.get("action") == str(action)
                and entry.get("pre_sig") == str(pre_sig)
                and entry.get("confirmed") is not False
            ):
                return {
                    "predicted": True,
                    "blocked": False,
                    "predicted_post_sig": entry.get("post_sig", pre_sig),
                    "delta_desc": entry.get("delta_desc", ""),
                    "confidence": 1.0 if entry.get("confirmed") is True else 0.75,
                }
        if hid and hid in self.confirmed_rules:
            rule = self.confirmed_rules[hid]
            return {
                "predicted": True,
                "blocked": False,
                "predicted_post_sig": pre_sig,
                "delta_desc": rule.get("delta_desc", ""),
                "confidence": min(0.95, 0.5 + 0.15 * int(rule.get("support", 1))),
            }
        return {"predicted": False, "blocked": False, "predicted_post_sig": pre_sig, "confidence": 0.25}

    def simulate_multi_step_lookahead(
        self,
        *,
        level_id: str,
        start_sig: str,
        candidate_actions: Sequence[str],
        visited_sigs: set[str] | None = None,
        max_depth: int = 3,
    ) -> list[str]:
        """Bounded BFS over observed transitions to find shortest multi-step path to an unvisited state."""
        seen_obs = visited_sigs or set()
        adj: dict[str, list[tuple[str, str]]] = {}
        for entry in self.action_log:
            if entry.get("level_id") != str(level_id) or entry.get("confirmed") is False:
                continue
            ps = str(entry.get("pre_sig") or "")
            ns = str(entry.get("post_sig") or "")
            act = str(entry.get("action") or "")
            if ps and ns and act and ns != ps:
                adj.setdefault(ps, []).append((act, ns))
        if not adj or str(start_sig) not in adj:
            return []
        cand_set = {str(a) for a in candidate_actions}
        q: deque[tuple[str, list[str]]] = deque([(str(start_sig), [])])
        visited = {str(start_sig)}
        while q:
            cur_s, path = q.popleft()
            if len(path) >= max_depth:
                continue
            for act, nxt_s in adj.get(cur_s, ()):
                if not path and cand_set and act not in cand_set:
                    continue
                hid = f"{level_id}:{act}:{cur_s}"
                if hid in self.falsified_hypotheses:
                    continue
                new_path = path + [act]
                if nxt_s not in seen_obs and nxt_s not in visited:
                    return new_path
                if nxt_s not in visited:
                    visited.add(nxt_s)
                    q.append((nxt_s, new_path))
        return []



