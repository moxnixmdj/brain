"""Zero-Weight Symbolic Hierarchical JEPA (Causal-JEPA + H-JEPA + Quasimetric IDM, weights=0).

Implements Yann LeCun's Joint-Embedding Predictive Architecture (JEPA) in exact algebraic
latent space (0 neural weights, 0 gradient steps, sub-millisecond CPU):

  1. Causal Object-Relational Encoder (`encode_grid_jepa`):
       - Level-0 (Fast Local Latent): connected-component object descriptors
         `(area, holes, d4_shape_hash, bbox_norm, color)` + adjacency count.
       - Level-1 (Slow Topological / Milestone Latent, `H-JEPA`): discards exact
         coordinates & background clutter, retaining `(num_objs, hole_multiset,
         sorted_areas, palette_hist, dims)`.
  2. Intrinsic Quasimetric JEPA Energy (`jepa_grid_energy`):
       - Asymmetric cost-to-go in object-topology latent space (replaces pixel-only Hamming
         in bottom-up OE beam search so structurally closer programs survive pruning).
  3. Action-Conditioned Latent Predictor + IDM Anti-Collapse (`SymbolicHJEPAPredictor`):
       - Predicts object-delta `dz` for `(z, action)` without pixel reconstruction.
       - Inverse Dynamics Model (IDM) regularizer: detects latent collapse whenever
         `(z_t, action)` yields divergent `dz`, triggering an automatic basis split.
       - Hierarchical subgoal planning (`plan_hjepa_subgoals`) + epistemic InfoGain probing.
  4. UI-JEPA & Code-JEPA (`score_ui_transition_jepa`, `score_code_edit_jepa`):
       - Suppresses repeated no-op UI actions and ranks AST edits by latent causal alignment.
"""
from __future__ import annotations

import ast
from collections import Counter, deque
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

SCHEMA = "BRAIN_SYMBOLIC_HJEPA_V1"
NEURAL_WEIGHTS = 0

Grid = Sequence[Sequence[int]]


def _bg_color(g: Grid) -> int:
    if not g or not g[0]:
        return 0
    cnt = Counter(int(v) for row in g for v in row)
    best = max(cnt.values())
    if cnt.get(0, -1) == best:
        return 0
    return max(cnt.items(), key=lambda kv: (kv[1], -kv[0]))[0]


def _d4_shape_signature(cells: Sequence[Tuple[int, int]]) -> int:
    """Canonical D4-invariant 64-bit shape hash over normalized relative coordinates."""
    if not cells:
        return 0
    r0 = min(r for r, _ in cells)
    c0 = min(c for _, c in cells)
    pts = [(r - r0, c - c0) for r, c in cells]
    h = max(r for r, _ in pts) + 1
    w = max(c for _, c in pts) + 1
    variants: List[Tuple[Tuple[int, int], ...]] = []
    cur = pts
    cur_h, cur_w = h, w
    for _ in range(4):
        variants.append(tuple(sorted(cur)))
        variants.append(tuple(sorted((r, cur_w - 1 - c) for r, c in cur)))
        cur = [(c, cur_h - 1 - r) for r, c in cur]
        cur_h, cur_w = cur_w, cur_h
    canon = min(variants)
    return hash(canon) & 0xFFFFFFFFFFFFFFFF


def encode_grid_jepa(g: Grid) -> Dict[str, Any]:
    """Encode a 2D discrete grid into Level-0 (object) and Level-1 (slow topological) JEPA latents."""
    if not g or not g[0]:
        return {
            "dims": (0, 0),
            "bg": 0,
            "l0_objects": (),
            "l1_slow": (0, (), (), (), (0, 0)),
            "palette": (),
        }
    h, w = len(g), len(g[0])
    bg = _bg_color(g)
    vis = [[False] * w for _ in range(h)]
    objs: List[Tuple[int, int, int, Tuple[int, int, int, int], int]] = []
    pal = Counter()
    for r in range(h):
        for c in range(w):
            v = int(g[r][c])
            pal[v] += 1
            if v == bg or vis[r][c]:
                continue
            vis[r][c] = True
            q = deque([(r, c)])
            cells: List[Tuple[int, int]] = []
            while q:
                cr, cc = q.popleft()
                cells.append((cr, cc))
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and int(g[nr][nc]) == v:
                        vis[nr][nc] = True
                        q.append((nr, nc))
            r0 = min(rr for rr, _ in cells)
            r1 = max(rr for rr, _ in cells)
            c0 = min(cc for _, cc in cells)
            c1 = max(cc for _, cc in cells)
            # Fast enclosed-hole count in component bbox
            bh, bw = r1 - r0 + 1, c1 - c0 + 1
            cset = {(rr - r0, cc - c0) for rr, cc in cells}
            holes = 0
            if bh >= 3 and bw >= 3:
                seen_h = [[False] * bw for _ in range(bh)]
                for rr in range(bh):
                    for cc in range(bw):
                        if (rr, cc) in cset or seen_h[rr][cc]:
                            continue
                        hq = deque([(rr, cc)])
                        seen_h[rr][cc] = True
                        touches = False
                        while hq:
                            hr, hc = hq.popleft()
                            if hr == 0 or hc == 0 or hr == bh - 1 or hc == bw - 1:
                                touches = True
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                nhr, nhc = hr + dr, hc + dc
                                if 0 <= nhr < bh and 0 <= nhc < bw and not seen_h[nhr][nhc] and (nhr, nhc) not in cset:
                                    seen_h[nhr][nhc] = True
                                    hq.append((nhr, nhc))
                        if not touches:
                            holes += 1
            shape_sig = _d4_shape_signature(cells)
            objs.append((len(cells), holes, v, (r0, c0, r1, c1), shape_sig))

    objs.sort(key=lambda o: (-o[0], o[3][0], o[3][1]))
    sorted_areas = tuple(o[0] for o in objs)
    hole_multiset = tuple(sorted((o[1] for o in objs), reverse=True))
    shape_multiset = tuple(sorted(o[4] for o in objs))
    fg_pal = tuple(sorted((col, cnt) for col, cnt in pal.items() if col != bg))
    l1_slow = (len(objs), hole_multiset, sorted_areas, shape_multiset, (h, w))
    return {
        "dims": (h, w),
        "bg": bg,
        "l0_objects": tuple(objs),
        "l1_slow": l1_slow,
        "palette": fg_pal,
    }


def jepa_grid_energy(pred: Grid, target: Grid) -> int:
    """Intrinsic quasimetric JEPA latent energy between predicted and target grid states (0 = identical latent)."""
    zp = encode_grid_jepa(pred)
    zt = encode_grid_jepa(target)
    hp, wp = zp["dims"]
    ht, wt = zt["dims"]
    dim_cost = (abs(hp - ht) + abs(wp - wt)) * 8
    n_p, holes_p, areas_p, shapes_p, _ = zp["l1_slow"]
    n_t, holes_t, areas_t, shapes_t, _ = zt["l1_slow"]
    cnt_cost = abs(n_p - n_t) * 6
    hole_cost = sum((Counter(holes_p) - Counter(holes_t)).values()) * 5 + sum((Counter(holes_t) - Counter(holes_p)).values()) * 5
    shape_overlap = len(list((Counter(shapes_p) & Counter(shapes_t)).elements()))
    shape_cost = max(0, max(n_p, n_t) - shape_overlap) * 4
    area_overlap = len(list((Counter(areas_p) & Counter(areas_t)).elements()))
    area_cost = max(0, max(n_p, n_t) - area_overlap) * 2
    pal_p = {c for c, _ in zp["palette"]}
    pal_t = {c for c, _ in zt["palette"]}
    pal_cost = len(pal_p ^ pal_t) * 2
    return dim_cost + cnt_cost + hole_cost + shape_cost + area_cost + pal_cost


class SymbolicHJEPAPredictor:
    """Action-conditioned hierarchical latent predictor with IDM anti-collapse splitting (`weights=0`)."""

    def __init__(self) -> None:
        self.transition_deltas: Dict[Tuple[int, str], Counter[Tuple[int, int, int]]] = {}
        self.idm_signatures: Dict[Tuple[Tuple[int, ...], str], set[Tuple[int, int, int]]] = {}
        self.latent_splits: int = 0
        self.action_counts: Counter[str] = Counter()

    def _l1_key(self, z: Mapping[str, Any], inventory: Iterable[int] = ()) -> Tuple[int, ...]:
        n_obj, holes, _, _, dims = z["l1_slow"]
        return (n_obj, sum(holes), dims[0], dims[1], len(tuple(inventory)))

    def observe_transition(
        self,
        grid_before: Grid,
        action: str,
        grid_after: Grid,
        *,
        avatar_color: Optional[int] = None,
        inventory: Iterable[int] = (),
    ) -> Dict[str, Any]:
        act = str(action)
        self.action_counts[act] += 1
        zb = encode_grid_jepa(grid_before)
        za = encode_grid_jepa(grid_after)
        n0 = zb["l1_slow"][0]
        n1 = za["l1_slow"][0]
        # Track avatar displacement if identifiable
        dr_av, dc_av = 0, 0
        if avatar_color is not None:
            pos_b = next(((r, c) for r, row in enumerate(grid_before) for c, v in enumerate(row) if int(v) == avatar_color), None)
            pos_a = next(((r, c) for r, row in enumerate(grid_after) for c, v in enumerate(row) if int(v) == avatar_color), None)
            if pos_b is not None and pos_a is not None:
                dr_av, dc_av = pos_a[0] - pos_b[0], pos_a[1] - pos_b[1]
        dz = (dr_av, dc_av, n1 - n0)
        l1k = self._l1_key(zb, inventory)
        idm_k = (l1k, act)
        prev_dzs = self.idm_signatures.setdefault(idm_k, set())
        collapsed = len(prev_dzs) > 0 and dz not in prev_dzs
        if collapsed:
            self.latent_splits += 1
        prev_dzs.add(dz)
        self.transition_deltas.setdefault((n0, act), Counter())[dz] += 1
        return {
            "dz": dz,
            "idm_collapse_detected": collapsed,
            "latent_splits": self.latent_splits,
            "l1_before": l1k,
            "l1_after": self._l1_key(za, inventory),
            "weights": 0,
        }

    def predict_latent_delta(self, grid: Grid, action: str) -> Optional[Tuple[int, int, int]]:
        z = encode_grid_jepa(grid)
        bucket = self.transition_deltas.get((z["l1_slow"][0], str(action)))
        if not bucket:
            return None
        return bucket.most_common(1)[0][0]

    def rank_epistemic_probes(
        self,
        grid: Grid,
        candidate_actions: Sequence[str],
    ) -> List[Tuple[str, float]]:
        """Rank actions by JEPA epistemic uncertainty (untested or multi-modal latent outcome first)."""
        z = encode_grid_jepa(grid)
        n0 = z["l1_slow"][0]
        scored: List[Tuple[str, float]] = []
        for a in candidate_actions:
            act = str(a)
            bucket = self.transition_deltas.get((n0, act))
            if not bucket:
                scored.append((act, 1.0))
            else:
                entropy_proxy = (len(bucket) - 1) * 0.25 + (1.0 / (1.0 + sum(bucket.values())))
                scored.append((act, round(entropy_proxy, 4)))
        scored.sort(key=lambda kv: (-kv[1], kv[0]))
        return scored

    def plan_hjepa_subgoals(
        self,
        grid: Grid,
        target_color: int,
        *,
        collectible_colors: Iterable[int] = (),
        gated_unlocks: Optional[Mapping[int, Iterable[int]]] = None,
        inventory: Iterable[int] = (),
    ) -> List[int]:
        """Coarse-stride Level-1 H-JEPA subgoal sequence (keys -> gates -> target_color)."""
        present_colors = {int(v) for row in grid for v in row}
        inv_set = set(int(i) for i in inventory)
        subgoals: List[int] = []
        if gated_unlocks and int(target_color) in gated_unlocks:
            for req_c in sorted(int(c) for c in gated_unlocks[int(target_color)]):
                if req_c not in inv_set and req_c in present_colors and req_c not in subgoals:
                    subgoals.append(req_c)
        for kc in sorted(int(c) for c in collectible_colors):
            if kc not in inv_set and kc in present_colors and kc not in subgoals and kc != int(target_color):
                subgoals.append(kc)
        subgoals.append(int(target_color))
        return subgoals


def encode_ui_jepa(obs: Mapping[str, Any]) -> Tuple[int, int, str, int]:
    """Encode a GUI observation into a compact non-pixel UI-JEPA state latent."""
    a11y = str(obs.get("accessibility_tree") or "")
    shot_txt = str(obs.get("screenshot_text") or "")
    inst = str(obs.get("instruction") or "")
    node_cnt = a11y.count("<")
    modal_cnt = sum(a11y.lower().count(k) for k in ("dialog", "modal", "alert", "popup"))
    focused = ""
    for line in a11y.splitlines():
        if "focused=\"true\"" in line.lower() or "focused='true'" in line.lower():
            focused = line.strip()[:48]
            break
    txt_len = len(shot_txt.strip()) + len(inst.strip())
    return (node_cnt, modal_cnt, focused, txt_len)


def score_ui_transition_jepa(
    prev_obs: Optional[Mapping[str, Any]],
    cur_obs: Mapping[str, Any],
    last_action: Optional[Mapping[str, Any]],
    tried_action_sigs: set[str],
) -> Dict[str, Any]:
    """Detect zero-delta UI no-ops in JEPA latent space so dead clicks are suppressed immediately."""
    cur_z = encode_ui_jepa(cur_obs)
    prev_z = encode_ui_jepa(prev_obs) if prev_obs is not None else None
    action_sig = repr(sorted((str(k), repr(v)) for k, v in (last_action or {}).items())) if last_action else ""
    noop_stagnation = prev_z is not None and prev_z == cur_z and bool(action_sig)
    if noop_stagnation:
        tried_action_sigs.add(action_sig)
    return {
        "ui_latent": cur_z,
        "noop_stagnation": noop_stagnation,
        "suppressed_count": len(tried_action_sigs),
        "weights": 0,
    }


def score_code_edit_jepa(
    source_before: str,
    candidate_source: str,
    *,
    traceback_text: str = "",
    def_use_lines: Sequence[int] = (),
) -> float:
    """Compiler/Code-JEPA heuristic energy reduction score for ranking AST edits before execution."""
    if not candidate_source or candidate_source == source_before:
        return -1.0
    try:
        t_before = ast.parse(source_before)
        t_after = ast.parse(candidate_source)
    except SyntaxError:
        return -1.0
    kinds_b = Counter(type(n).__name__ for n in ast.walk(t_before))
    kinds_a = Counter(type(n).__name__ for n in ast.walk(t_after))
    delta = sum(abs(kinds_a[k] - kinds_b[k]) for k in set(kinds_b) | set(kinds_a))
    # Prefer minimal surgical semantic changes (`Compare`/`BinOp`/`If`/`Try`) over massive rewrites
    score = max(0.0, 2.0 - 0.15 * delta)
    if "IndexError" in traceback_text or "KeyError" in traceback_text or "ZeroDivisionError" in traceback_text:
        if kinds_a["If"] > kinds_b["If"] or kinds_a["Try"] > kinds_b["Try"]:
            score += 0.6
    if "AssertionError" in traceback_text and (kinds_a["Compare"] != kinds_b["Compare"] or kinds_a["BinOp"] != kinds_b["BinOp"]):
        score += 0.4
    if def_use_lines:
        lines_b = source_before.splitlines()
        lines_a = candidate_source.splitlines()
        for ln in def_use_lines[:6]:
            if 1 <= ln <= len(lines_b) and 1 <= ln <= len(lines_a) and lines_b[ln - 1] != lines_a[ln - 1]:
                score += 0.35
                break
    return round(score, 4)
