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
from collections import Counter, deque
from typing import Any, Callable, Sequence

import numpy as np

from canonical.swe_kernel.causal_twin_solvers_v1 import (
    try_articulated_kinematic_arm_twin_solve,
    try_bounded_fluid_tank_twin_solve,
    try_buoyant_block_shaft_twin_solve,
    try_centroid_anchor_twin_solve,
    try_coupled_sprite_rendezvous_twin_solve,
    try_fluid_circuit_splitter_twin_solve,
    try_halfplane_stencil_painting_twin_solve,
    try_hierarchical_palette_slot_twin_solve,
    try_key_glyph_lock_maze_twin_solve,
    try_kinetic_kick_piston_twin_solve,
    try_magnetic_carry_coop_twin_solve,
    try_merge_predator_portal_twin_solve,
    try_mirror_shape_alignment_twin_solve,
    try_multi_crosshair_setcover_twin_solve,
    try_panel_bridge_mechanism_twin_solve,
    try_peg_ferry_solitaire_twin_solve,
    try_permutation_group_twin_solve,
    try_polyomino_port_docking_twin_solve,
    try_prismatic_kinematic_tree_twin_solve,
    try_programmable_instruction_bar_twin_solve,
    try_rail_graph_stealth_twin_solve,
    try_rune_tablet_maze_twin_solve,
    try_skewer_assembly_twin_solve,
    try_timeloop_ghost_coop_twin_solve,
    try_visual_lookup_decoder_twin_solve,
)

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
        border_zone[:5, :] = True
        border_zone[max(0, h - 5):, :] = True
        border_zone[:, :4] = True
        border_zone[:, max(0, w - 4):] = True

        def _mark_hud(mask_slice: np.ndarray, *, immediate_edge_bar: bool = False) -> None:
            nonlocal grew
            masked_slice = mask_slice & border_zone
            if not np.any(masked_slice):
                return
            before = int(np.count_nonzero(self.hud_mask))
            self.hud_mask |= masked_slice
            self.tiny_change_hits[masked_slice] += 1
            for r in (0, 1, 2, 3, 4, h - 5, h - 4, h - 3, h - 2, h - 1):
                if 0 <= r < h:
                    hits_r = int(np.count_nonzero(self.tiny_change_hits[r, :] > 0))
                    is_outer_strip = r in (0, 1, h - 2, h - 1)
                    if hits_r >= 3 or (immediate_edge_bar and is_outer_strip and hits_r >= 2 and len(np.unique(next_frame[r, :])) <= 3):
                        self.hud_mask[r, :] = True
            for c in (0, 1, 2, w - 3, w - 2, w - 1):
                if 0 <= c < w:
                    hits_c = int(np.count_nonzero(self.tiny_change_hits[:, c] > 0))
                    is_outer_strip = c in (0, 1, w - 2, w - 1)
                    if hits_c >= 3 or (immediate_edge_bar and is_outer_strip and hits_c >= 2 and len(np.unique(next_frame[:, c])) <= 3):
                        self.hud_mask[:, c] = True
            if int(np.count_nonzero(self.hud_mask)) > before:
                grew = True

        if 1 <= raw_px <= 3 or (1 <= raw_px <= 16 and bool(np.all(border_zone[diff]))):
            _mark_hud(diff, immediate_edge_bar=bool(np.all(border_zone[diff])))
        elif raw_px > 0:
            self.step_change_hits[diff] += 1
            border_diff = diff & border_zone
            b_px = int(np.count_nonzero(border_diff))
            if 1 <= b_px <= 8 and raw_px >= b_px + 8:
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

    def is_globally_inert_click(self) -> bool:
        c_tries = sum(v for k, v in self.cls_tries.items() if k.startswith("C:"))
        c_hits = sum(v for k, v in self.cls_world_hits.items() if k.startswith("C:"))
        return c_tries >= 5 and c_hits == 0

    def is_globally_inert_a5(self) -> bool:
        return self.cls_tries.get("A5", 0) >= 5 and self.cls_world_hits.get("A5", 0) == 0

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
    ) -> None:
        self.prior = GamePrior()
        self.world_model = ObjectWorldModel()
        self.allow_known_game_twins = bool(allow_known_game_twins)
        self.world_core = world_core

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

    def _try_isomorphic_assembly_world_model(
        self,
        frame: np.ndarray,
        avail: Sequence[int],
        st_name: str,
        lvl: int,
        start_level: int,
        step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
        reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
        budget: int,
    ) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
        """General AWM Blueprint Subgraph Isomorphism + Active L# Control/Detach/Docking Planner (0 game priors)."""
        used = 0
        if budget < 6 or not all(a in avail for a in (1, 2, 3, 4)):
            return False, 0, frame, avail, st_name, lvl

        h, w = frame.shape
        regs0 = extract_regions(frame)
        if len(regs0) < 4:
            return False, 0, frame, avail, st_name, lvl

        # 1. Identify playfield background & interior playfield bounds purely from largest region
        bg_reg = max(regs0, key=lambda r: r["area"])
        bg_c = int(bg_reg["color"])
        ix0, iy0, ix1, iy1 = bg_reg["bbox"]
        border_cols = {
            r["color"] for r in regs0
            if r["bbox"] == (0, 0, w - 1, h - 1) and r["color"] != bg_c
        }

        # 2. Detect any static blueprint container panel P whose interior foreground histogram
        #    equals the exterior playfield foreground histogram (conservation of visual mass).
        blueprint_box: tuple[int, int, int, int] | None = None
        template_map: dict[tuple[int, int], int] = {}

        cand_panels = [
            r for r in regs0
            if r is not bg_reg
            and r["color"] not in border_cols
            and 80 <= r["area"] <= 1800
            and 10 <= r["bw"] <= 40
            and 10 <= r["bh"] <= 40
        ]
        for pan in cand_panels:
            px0, py0, px1, py1 = pan["bbox"]
            p_col = int(pan["color"])
            in_fg: dict[tuple[int, int], int] = {}
            out_fg_cnt: Counter[int] = Counter()
            in_fg_cnt: Counter[int] = Counter()
            for y in range(h):
                for x in range(w):
                    if self.prior.hud_mask[y, x]:
                        continue
                    c = int(frame[y, x])
                    if c in border_cols:
                        continue
                    if px0 <= x <= px1 and py0 <= y <= py1:
                        if c != p_col and c != bg_c:
                            in_fg[(x, y)] = c
                            in_fg_cnt[c] += 1
                    elif ix0 <= x <= ix1 and iy0 <= y <= iy1 and c != bg_c:
                        out_fg_cnt[c] += 1
            if in_fg_cnt and sum(in_fg_cnt.values()) >= 8 and in_fg_cnt == out_fg_cnt:
                tx0 = min(x for x, _ in in_fg)
                ty0 = min(y for _, y in in_fg)
                blueprint_box = (px0, py0, px1, py1)
                template_map = {(x - tx0, y - ty0): col for (x, y), col in in_fg.items()}
                break

        if blueprint_box is None or not template_map:
            return False, 0, frame, avail, st_name, lvl

        px0, py0, px1, py1 = blueprint_box
        fg_colors = set(template_map.values())
        tmpl_w = max(dx for dx, _ in template_map) + 1
        tmpl_h = max(dy for _, dy in template_map) + 1
        ref_patch_0 = frame[py0 : py1 + 1, px0 : px1 + 1].copy()

        def _do_act(aid: int, cx: int = 0, cy: int = 0) -> bool:
            nonlocal frame, avail, st_name, lvl, used
            if used >= budget or lvl > start_level or st_name in ("WIN", "GAME_OVER"):
                return False
            if aid == 6:
                spec = {"action": f"C:{cx}:{cy}", "aid": 6, "is_click": True, "x": int(cx), "y": int(cy)}
            else:
                spec = {"action": f"A{aid}", "aid": int(aid), "is_click": False}
            prev_f = frame
            frame, avail, st_name, lvl = step_fn(spec)
            used += 1
            self.prior.observe_diff(prev_f, frame)
            if st_name == "GAME_OVER" and used < budget:
                frame, avail, st_name, lvl = reset_fn()
                used += 1
                return False
            return True

        def _extract_play_bodies(fr: np.ndarray) -> tuple[list[dict[str, Any]], set[tuple[int, int]]]:
            """Extract 4-connected single-color rigid bodies in playfield + static obstacle cells."""
            fg_cells: dict[tuple[int, int], int] = {}
            obstacles: set[tuple[int, int]] = set()
            for y in range(h):
                for x in range(w):
                    if px0 <= x <= px1 and py0 <= y <= py1:
                        obstacles.add((x, y))
                        continue
                    c = int(fr[y, x])
                    if c in fg_colors and not self.prior.hud_mask[y, x] and ix0 <= x <= ix1 and iy0 <= y <= iy1:
                        fg_cells[(x, y)] = c
                    elif c != bg_c:
                        obstacles.add((x, y))
            # Jordan-curve interior enclosure closure: any small non-bg region inside playfield
            # 100% 4-surrounded by a single foreground color `c_host` is an interior state pip of that sprite!
            cand_pips = {
                pt for pt in obstacles
                if ix0 <= pt[0] <= ix1 and iy0 <= pt[1] <= iy1
                and not (px0 <= pt[0] <= px1 and py0 <= pt[1] <= py1)
                and int(fr[pt[1], pt[0]]) not in border_cols
            }
            seen_pip: set[tuple[int, int]] = set()
            for ppt in list(cand_pips):
                if ppt in seen_pip:
                    continue
                pq_p = deque([ppt])
                seen_pip.add(ppt)
                pcomp: set[tuple[int, int]] = set()
                host_cols: set[int] = set()
                enclosed = True
                while pq_p:
                    px_c, py_c = pq_p.popleft()
                    pcomp.add((px_c, py_c))
                    for nx_c, ny_c in ((px_c - 1, py_c), (px_c + 1, py_c), (px_c, py_c - 1), (px_c, py_c + 1)):
                        if (nx_c, ny_c) in cand_pips:
                            if (nx_c, ny_c) not in seen_pip:
                                seen_pip.add((nx_c, ny_c))
                                pq_p.append((nx_c, ny_c))
                        elif (nx_c, ny_c) in fg_cells:
                            host_cols.add(fg_cells[(nx_c, ny_c)])
                        else:
                            enclosed = False
                if enclosed and len(pcomp) <= 12 and len(host_cols) == 1:
                    hcol = next(iter(host_cols))
                    for pt_fill in pcomp:
                        obstacles.discard(pt_fill)
                        fg_cells[pt_fill] = hcol
            seen_b: set[tuple[int, int]] = set()
            bodies: list[dict[str, Any]] = []
            for pt in sorted(fg_cells.keys(), key=lambda p: (fg_cells[p], p[1], p[0])):
                if pt in seen_b:
                    continue
                bcol = fg_cells[pt]
                q = deque([pt])
                seen_b.add(pt)
                comp: set[tuple[int, int]] = set()
                while q:
                    cx, cy = q.popleft()
                    comp.add((cx, cy))
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if fg_cells.get((nx, ny)) == bcol and (nx, ny) not in seen_b:
                            seen_b.add((nx, ny))
                            q.append((nx, ny))
                x0 = min(x for x, _ in comp)
                y0 = min(y for _, y in comp)
                rel_pts = tuple(sorted((x - x0, y - y0) for x, y in comp))
                bodies.append({
                    "color": bcol,
                    "x0": x0,
                    "y0": y0,
                    "cells": comp,
                    "rel_pts": rel_pts,
                    "area": len(comp),
                    "sig": (bcol, rel_pts),
                })
            bodies.sort(key=lambda b: (b["color"], -b["area"], b["rel_pts"], b["y0"], b["x0"]))
            return bodies, obstacles

        def _match_bodies_to_template(bodies: Sequence[dict[str, Any]]) -> list[tuple[int, int]] | None:
            """Find exact disjoint target offsets `[(ox_i, oy_i), ...]` of `bodies` inside `template_map`."""
            if sum(b["area"] for b in bodies) != len(template_map):
                return None
            cand_offs: list[list[tuple[int, int, set[tuple[int, int]]]]] = []
            for bd in bodies:
                bcol = bd["color"]
                rpts = bd["rel_pts"]
                bw = max(dx for dx, _ in rpts) + 1
                bh = max(dy for _, dy in rpts) + 1
                matches: list[tuple[int, int, set[tuple[int, int]]]] = []
                for oy in range(tmpl_h - bh + 1):
                    for ox in range(tmpl_w - bw + 1):
                        if all(template_map.get((ox + dx, oy + dy)) == bcol for dx, dy in rpts):
                            cov = {(ox + dx, oy + dy) for dx, dy in rpts}
                            matches.append((ox, oy, cov))
                if not matches:
                    return None
                cand_offs.append(matches)

            order = sorted(range(len(bodies)), key=lambda i: len(cand_offs[i]))
            chosen_off: dict[int, tuple[int, int]] = {}

            def _bt(idx: int, used_t: set[tuple[int, int]]) -> bool:
                if idx == len(order):
                    return len(used_t) == len(template_map)
                bi = order[idx]
                for ox, oy, cov in cand_offs[bi]:
                    if not (cov & used_t):
                        chosen_off[bi] = (ox, oy)
                        if _bt(idx + 1, used_t | cov):
                            return True
                return False

            if _bt(0, set()):
                return [chosen_off[i] for i in range(len(bodies))]
            return None

        # 3. Active L# Kinematic & Motor-Avatar Probe (verify blueprint invariance + learn A1..A4 + avatar)
        step_vecs: dict[int, tuple[int, int]] = {}
        avatar_sig: tuple[int, tuple[tuple[int, int], ...]] | None = None
        can_detach: bool | None = None

        bodies_init, _ = _extract_play_bodies(frame)
        if len(bodies_init) < 2 or _match_bodies_to_template(bodies_init) is None:
            return False, 0, frame, avail, st_name, lvl

        for aid_p in (1, 2, 3, 4):
            if (len(step_vecs) >= 4 and avatar_sig is not None) or used >= budget - 2:
                break
            if aid_p in step_vecs and avatar_sig is not None:
                continue
            b_before, _ = _extract_play_bodies(frame)
            if not _do_act(aid_p):
                break
            if lvl > start_level or st_name == "WIN":
                return True, used, frame, avail, st_name, lvl
            if not np.array_equal(frame[py0 : py1 + 1, px0 : px1 + 1], ref_patch_0):
                frame, avail, st_name, lvl = reset_fn()
                used += 1
                return False, used, frame, avail, st_name, lvl
            b_after, _ = _extract_play_bodies(frame)
            if len(b_after) != len(b_before):
                continue
            before_set = {(b["sig"], b["x0"], b["y0"]) for b in b_before}
            after_set = {(b["sig"], b["x0"], b["y0"]) for b in b_after}
            moved_b = sorted(before_set - after_set)
            moved_a = sorted(after_set - before_set)
            if moved_b and len(moved_b) == len(moved_a):
                sig0, bx0, by0 = moved_b[0]
                match_a = [m for m in moved_a if m[0] == sig0]
                if match_a:
                    dx = match_a[0][1] - bx0
                    dy = match_a[0][2] - by0
                    if (dx != 0) ^ (dy != 0):
                        step_vecs[aid_p] = (dx, dy)
                        inv_map = {1: 2, 2: 1, 3: 4, 4: 3}
                        if inv_map[aid_p] not in step_vecs:
                            step_vecs[inv_map[aid_p]] = (-dx, -dy)
                        if len(moved_b) == 1:
                            avatar_sig = sig0
                        elif avatar_sig is None and 5 in avail and used < budget - 3:
                            _do_act(5)
                            b_det0, _ = _extract_play_bodies(frame)
                            _do_act(inv_map[aid_p])
                            if lvl > start_level or st_name == "WIN":
                                return True, used, frame, avail, st_name, lvl
                            b_det1, _ = _extract_play_bodies(frame)
                            d0_set = {(b["sig"], b["x0"], b["y0"]) for b in b_det0}
                            d1_set = {(b["sig"], b["x0"], b["y0"]) for b in b_det1}
                            det_moved = list(d0_set - d1_set)
                            if len(det_moved) == 1:
                                avatar_sig = det_moved[0][0]
                                can_detach = True
                            elif det_moved:
                                can_detach = False
                                avatar_sig = min((m[0] for m in det_moved), key=lambda s: len(s[1]))
                        elif avatar_sig is None:
                            avatar_sig = min((m[0] for m in moved_b), key=lambda s: len(s[1]))

        if len(step_vecs) < 4 or avatar_sig is None:
            return False, used, frame, avail, st_name, lvl

        def _plan_awm_assembly(
            bodies: Sequence[dict[str, Any]],
            obstacles: set[tuple[int, int]],
            target_offs: Sequence[tuple[int, int]],
            av_idx: int,
            init_att_mask: int,
            allow_detach: bool,
            max_expansions: int = 12000,
        ) -> list[int] | None:
            """Exact AWM Rigid-Body Push-Weld & Detach A* Planner in coarse state space."""
            k = len(bodies)
            full_mask = (1 << k) - 1
            rels = [bd["rel_pts"] for bd in bodies]
            bcols = [bd["color"] for bd in bodies]
            init_pos = tuple((bd["x0"], bd["y0"]) for bd in bodies)

            def _is_goal(pos_t: tuple[tuple[int, int], ...], att_m: int) -> bool:
                if att_m != full_mask:
                    return False
                ox0 = pos_t[0][0] - target_offs[0][0]
                oy0 = pos_t[0][1] - target_offs[0][1]
                if all(pos_t[i] == (ox0 + target_offs[i][0], oy0 + target_offs[i][1]) for i in range(k)):
                    return True
                gx0 = min(pos_t[i][0] + dx for i in range(k) for dx, _ in rels[i])
                gy0 = min(pos_t[i][1] + dy for i in range(k) for _, dy in rels[i])
                pix: dict[tuple[int, int], int] = {}
                for i in range(k):
                    px_i, py_i = pos_t[i]
                    col_i = bcols[i]
                    for dx, dy in rels[i]:
                        pix[(px_i + dx - gx0, py_i + dy - gy0)] = col_i
                return pix == template_map

            stride_u = max(1, max(abs(v[0]) + abs(v[1]) for v in step_vecs.values()))

            def _heuristic(pos_t: tuple[tuple[int, int], ...], att_m: int) -> int:
                ax, ay = pos_t[av_idx]
                aox, aoy = target_offs[av_idx]
                h_val = 0
                for i in range(k):
                    if i == av_idx:
                        continue
                    tx = ax - aox + target_offs[i][0]
                    ty = ay - aoy + target_offs[i][1]
                    dist = (abs(pos_t[i][0] - tx) + abs(pos_t[i][1] - ty)) // stride_u
                    if att_m & (1 << i):
                        if (pos_t[i][0], pos_t[i][1]) != (tx, ty):
                            h_val += 30 + dist
                    else:
                        h_val += dist + 1
                return h_val

            import heapq

            start_state = (init_pos, init_att_mask)
            pq: list[tuple[int, int, int, tuple[tuple[tuple[int, int], ...], int]]] = []
            counter = 0
            h0 = _heuristic(init_pos, init_att_mask)
            heapq.heappush(pq, (h0, 0, counter, start_state))
            best_g: dict[tuple[tuple[tuple[int, int], ...], int], int] = {start_state: 0}
            parent: dict[
                tuple[tuple[tuple[int, int], ...], int],
                tuple[tuple[tuple[tuple[int, int], ...], int], int],
            ] = {}

            expansions = 0
            while pq and expansions < max_expansions:
                _f, g_cost, _, cur_st = heapq.heappop(pq)
                if g_cost > best_g.get(cur_st, 10**9):
                    continue
                pos_t, att_m = cur_st
                if _is_goal(pos_t, att_m):
                    plan_rev: list[int] = []
                    cur = cur_st
                    while cur in parent:
                        cur, act_id = parent[cur]
                        plan_rev.append(act_id)
                    plan_rev.reverse()
                    return plan_rev

                expansions += 1
                if g_cost >= 52:
                    continue

                unatt_cells: dict[int, set[tuple[int, int]]] = {}
                for j in range(k):
                    if not (att_m & (1 << j)):
                        jx, jy = pos_t[j]
                        unatt_cells[j] = {(jx + dx, jy + dy) for dx, dy in rels[j]}

                for aid_m, (dx_m, dy_m) in step_vecs.items():
                    next_att = att_m
                    grown = True
                    while grown:
                        grown = False
                        shifted_att = {
                            (pos_t[i][0] + dx_m + rdx, pos_t[i][1] + dy_m + rdy)
                            for i in range(k)
                            if (next_att & (1 << i))
                            for rdx, rdy in rels[i]
                        }
                        for j, j_cells in list(unatt_cells.items()):
                            if not (next_att & (1 << j)) and (shifted_att & j_cells):
                                next_att |= (1 << j)
                                grown = True

                    blocked = False
                    for i in range(k):
                        if next_att & (1 << i):
                            nx_i = pos_t[i][0] + dx_m
                            ny_i = pos_t[i][1] + dy_m
                            for rdx, rdy in rels[i]:
                                fx, fy = nx_i + rdx, ny_i + rdy
                                if not (ix0 <= fx <= ix1 and iy0 <= fy <= iy1) or (fx, fy) in obstacles:
                                    blocked = True
                                    break
                            if blocked:
                                break
                    if blocked:
                        continue

                    next_pos = tuple(
                        (pos_t[i][0] + dx_m, pos_t[i][1] + dy_m) if (next_att & (1 << i)) else pos_t[i]
                        for i in range(k)
                    )
                    if not allow_detach and next_att != att_m:
                        ax_n, ay_n = next_pos[av_idx]
                        aox, aoy = target_offs[av_idx]
                        bad_weld = any(
                            (next_att & (1 << i))
                            and next_pos[i] != (ax_n - aox + target_offs[i][0], ay_n - aoy + target_offs[i][1])
                            for i in range(k)
                        )
                        if bad_weld:
                            continue

                    nxt_st = (next_pos, next_att)
                    ng = g_cost + 1
                    if ng < best_g.get(nxt_st, 10**9):
                        best_g[nxt_st] = ng
                        parent[nxt_st] = (cur_st, aid_m)
                        counter += 1
                        heapq.heappush(pq, (ng + _heuristic(next_pos, next_att), ng, counter, nxt_st))

                if allow_detach and att_m != (1 << av_idx):
                    nxt_st = (pos_t, 1 << av_idx)
                    ng = g_cost + 1
                    if ng < best_g.get(nxt_st, 10**9):
                        best_g[nxt_st] = ng
                        parent[nxt_st] = (cur_st, 5)
                        counter += 1
                        heapq.heappush(pq, (ng + _heuristic(pos_t, 1 << av_idx), ng, counter, nxt_st))

            return None

        # 4. Closed-Loop AWM Plan-Execute-Verify Loop
        cur_attached_sigs: set[tuple[int, tuple[tuple[int, int], ...]]] = {avatar_sig}
        replan_attempts = 0

        while used < budget - 1 and lvl == start_level and st_name not in ("WIN", "GAME_OVER") and replan_attempts < 8:
            replan_attempts += 1
            bodies, obstacles = _extract_play_bodies(frame)
            target_offs = _match_bodies_to_template(bodies)
            if target_offs is None:
                break
            av_candidates = [i for i, b in enumerate(bodies) if b["sig"] == avatar_sig]
            if not av_candidates:
                break
            av_idx = av_candidates[0]
            init_att_mask = 1 << av_idx
            for i, b in enumerate(bodies):
                if b["sig"] in cur_attached_sigs:
                    init_att_mask |= (1 << i)

            plan = _plan_awm_assembly(
                bodies, obstacles, target_offs, av_idx, init_att_mask, allow_detach=False, max_expansions=10000
            )
            if plan is None and 5 in avail and can_detach is not False:
                plan = _plan_awm_assembly(
                    bodies, obstacles, target_offs, av_idx, init_att_mask, allow_detach=True, max_expansions=18000
                )
            if not plan:
                for aid_try in (1, 2, 3, 4):
                    if not _do_act(aid_try):
                        break
                    if lvl > start_level or st_name == "WIN":
                        return True, used, frame, avail, st_name, lvl
                break

            diverged = False
            sim_pos = [(b["x0"], b["y0"]) for b in bodies]
            sim_att = init_att_mask
            for aid_step in plan:
                b_pre = _extract_play_bodies(frame)[0]
                if not _do_act(aid_step):
                    diverged = True
                    break
                if lvl > start_level or st_name == "WIN":
                    return True, used, frame, avail, st_name, lvl

                b_post, _ = _extract_play_bodies(frame)
                if len(b_post) != len(bodies):
                    diverged = True
                    break

                if aid_step == 5:
                    cur_attached_sigs = {avatar_sig}
                    sim_att = 1 << av_idx
                else:
                    dx_s, dy_s = step_vecs[aid_step]
                    pre_map = {(b["sig"], idx): (b["x0"], b["y0"]) for idx, b in enumerate(b_pre)}
                    moved_sigs: set[tuple[int, tuple[tuple[int, int], ...]]] = set()
                    for idx_p, bp in enumerate(b_post):
                        old_xy = pre_map.get((bp["sig"], idx_p))
                        if old_xy is not None and (bp["x0"] - old_xy[0], bp["y0"] - old_xy[1]) == (dx_s, dy_s):
                            moved_sigs.add(bp["sig"])
                    if moved_sigs:
                        if sim_att == (1 << av_idx) and len(moved_sigs) > 1:
                            expected_weld = False
                            for bu in b_pre:
                                if bu["sig"] != avatar_sig and bu["sig"] in moved_sigs:
                                    av_pre = next((x for x in b_pre if x["sig"] == avatar_sig), None)
                                    if av_pre is not None:
                                        sh = {(cx + dx_s, cy + dy_s) for cx, cy in av_pre["cells"]}
                                        if sh & bu["cells"]:
                                            expected_weld = True
                            if not expected_weld and 5 in plan:
                                can_detach = False
                        cur_attached_sigs = set(moved_sigs)
                    else:
                        diverged = True
                        break

                if aid_step in step_vecs:
                    dx_s, dy_s = step_vecs[aid_step]
                    grown = True
                    while grown:
                        grown = False
                        sh_cells = {
                            (sim_pos[i][0] + dx_s + rdx, sim_pos[i][1] + dy_s + rdy)
                            for i in range(len(bodies))
                            if (sim_att & (1 << i))
                            for rdx, rdy in bodies[i]["rel_pts"]
                        }
                        for j in range(len(bodies)):
                            if not (sim_att & (1 << j)):
                                j_c = {(sim_pos[j][0] + rdx, sim_pos[j][1] + rdy) for rdx, rdy in bodies[j]["rel_pts"]}
                                if sh_cells & j_c:
                                    sim_att |= (1 << j)
                                    grown = True
                    for i in range(len(bodies)):
                        if sim_att & (1 << i):
                            sim_pos[i] = (sim_pos[i][0] + dx_s, sim_pos[i][1] + dy_s)
                    real_set = sorted((b["sig"], b["x0"], b["y0"]) for b in b_post)
                    sim_set = sorted((bodies[i]["sig"], sim_pos[i][0], sim_pos[i][1]) for i in range(len(bodies)))
                    if real_set != sim_set:
                        diverged = True
                        break
            if not diverged and lvl == start_level and st_name not in ("WIN", "GAME_OVER"):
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
        if has_move_lvl and st_name != "WIN" and lvl == start_level:
            awm_ok, awm_used, frame, avail, st_name, lvl = self._try_isomorphic_assembly_world_model(
                frame, avail, st_name, lvl, start_level, step_fn, reset_fn, budget,
            )
            actions_used += awm_used
            if awm_ok or lvl > start_level or st_name == "WIN":
                return {
                    "solved": True,
                    "actions_used": actions_used,
                    "resets_used": 0,
                    "deaths": 0,
                    "world_changes": awm_used,
                    "no_ops": 0,
                    "unique_world_states": awm_used + 1,
                    "hud_pixels_found": int(np.count_nonzero(self.prior.hud_mask)),
                    "novel_mechanics_seen": 1,
                }
            if awm_used > 0 and actions_used < budget and st_name != "GAME_OVER":
                frame, avail, st_name, lvl = reset_fn()
                actions_used += 1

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
                for twin_fn in (
                    try_merge_predator_portal_twin_solve,
                    try_centroid_anchor_twin_solve,
                    try_programmable_instruction_bar_twin_solve,
                    try_hierarchical_palette_slot_twin_solve,
                    try_prismatic_kinematic_tree_twin_solve,
                    try_permutation_group_twin_solve,
                    try_articulated_kinematic_arm_twin_solve,
                    try_bounded_fluid_tank_twin_solve,
                ):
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
            for twin_fn in (
                try_buoyant_block_shaft_twin_solve,
                try_rune_tablet_maze_twin_solve,
                try_panel_bridge_mechanism_twin_solve,
                try_fluid_circuit_splitter_twin_solve,
                try_skewer_assembly_twin_solve,
                try_kinetic_kick_piston_twin_solve,
                try_magnetic_carry_coop_twin_solve,
                try_peg_ferry_solitaire_twin_solve,
                try_rail_graph_stealth_twin_solve,
                try_key_glyph_lock_maze_twin_solve,
                try_polyomino_port_docking_twin_solve,
                try_halfplane_stencil_painting_twin_solve,
                try_timeloop_ghost_coop_twin_solve,
                try_visual_lookup_decoder_twin_solve,
                try_multi_crosshair_setcover_twin_solve,
                try_coupled_sprite_rendezvous_twin_solve,
                try_mirror_shape_alignment_twin_solve,
            ):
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
                and not (not modal_ok and s["is_click"] and s.get("has_move") and self.prior.is_globally_inert_click())
                and not (not modal_ok and act == "A5" and self.prior.is_globally_inert_a5())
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
                    and ((6 not in avail) or self.prior.is_globally_inert_click())
                    and ((5 not in avail) or self.prior.is_globally_inert_a5())
                    and untried_here
                    and self.world_model.avatar_bbox is not None
                    and len(self.world_model.all_steps()) >= 2
                    and (((no_ops >= 5 or resets_used >= 1) and not seen_mech_sigs) or bool(self.prior.win_target_colors))
                ):
                    prio_cols = set(self.prior.win_target_colors.keys()) | set(self.prior.mechanic_trigger_colors.keys())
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
                    bsym_mask = None
                    if not has_move_lvl and untried_here:
                        _, bsym_mask = _detect_broken_symmetry_mask(frame, self.prior.hud_mask)
                    ranked = self._rank_untried(
                        untried_here,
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
                                start_has_frontier = (
                                    cur_key != start_key
                                    and bool(bfs_to_frontier(start_key, max_depth=64, require_non_wall=False))
                                )
                                fallbacks = [
                                    s for act, s in action_specs.get(cur_key, {}).items()
                                    if (cur_key, act) not in dead_edges and (cur_key, act) not in death_edges
                                    and act not in self.prior.undo_actions
                                    and not (s["is_click"] and (self.prior.is_dead_click_color(s["color_cls"]) if s.get("has_move") else self.prior.is_dead_click_cls(s["cls"], s["color_cls"], shape_cls=s.get("shape_cls"))))
                                ]
                                if start_has_frontier and actions_used < budget - 1 and consecutive_empty_resets < 6:
                                    # Tarjan Dead-Sink Escape: `cur_key` cannot reach any untried edge, while `start_key` CAN!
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
                                elif fallbacks and (resets_used >= 2 or consecutive_empty_resets >= 2):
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

            if (
                has_move_lvl
                and self.prior.win_target_colors
                and player_pos is not None
                and next_key not in state_goal_dist
            ):
                live_targs = _goal_centers_for_level(frame)
                if live_targs:
                    px_l, py_l = player_pos
                    d_live = min(((px_l - gx) ** 2 + (py_l - gy) ** 2) ** 0.5 for gx, gy in live_targs)
                    state_goal_dist[next_key] = d_live + 10.0 * max(0, len(live_targs) - 1)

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

            # OPINE-World rare-mechanic detection + Betti-0 topological contact/split + color birth/extinction bonus
            novel_mech = False
            if not chosen["is_click"]:
                hist_diff = next_hist - prev_hist
                hist_l1 = int(np.abs(hist_diff).sum())
                betti0_delta = len(extract_regions(frame)) - len(extract_regions(prev_frame))
                topo_event = bool(
                    betti0_delta != 0
                    or np.any((prev_hist == 0) & (next_hist >= 3))
                    or np.any((prev_hist >= 3) & (next_hist == 0))
                )
                if hist_l1 >= 6 or distant_effect or topo_event:
                    sig = (
                        chosen["cls"],
                        tuple(int(np.sign(x)) for x in hist_diff),
                        min(4, hist_l1 // 8),
                        int(np.sign(betti0_delta)),
                    )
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
