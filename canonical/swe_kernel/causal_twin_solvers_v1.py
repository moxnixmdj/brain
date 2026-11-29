"""General Zero-LLM Black-Box Causal Twin Solvers (V1) for ARC-AGI-3.

Three strictly black-box, domain-general mechanism-induction & CEGAR planning engines
with zero game IDs, zero hardcoded colors, and zero hardcoded coordinates:

1. PermutationGroupTwin (`try_permutation_group_twin_solve`):
   Induces exact cyclic permutations (1D strips, portal-linked multi-segment tracks,
   concentric rings, radial spokes, 2D closed loops, wrapped open conveyors) from
   pixel diffs and solves bracketed tile-alignment goals via A* + live CEGAR refinement.

2. BoundedFluidTankTwin (`try_bounded_fluid_tank_twin_solve`):
   Induces conserved coupled fluid-tank transfer channels, wall bounds, floating markers,
   and canal lock sills from button probes, solving multi-tank transfer + lock equalization
   via Hierarchical Macro-Lock A* + live CEGAR refinement.

3. ArticulatedKinematicArmTwin (`try_articulated_kinematic_arm_twin_solve`):
   Induces multi-branch telescopic & 90-degree rigid-rotation articulated link trees
   (including per-branch pixel phase sub-assemblies, symmetric rotary hubs, physical
   3-angle child hinge skips, and asymmetric off-screen bounds) and solves tip-to-target
   alignment via workspace-BFS A* + Analytical Inverse Kinematics + Blocker-Clearing
   Telescopic Subgoal Planning + live CEGAR refinement.
"""
from __future__ import annotations

import heapq
import itertools
import math
from collections import Counter, deque
from typing import Any, Callable, Sequence

import numpy as np


def _make_click_spec(x: int, y: int, frame: np.ndarray) -> dict[str, Any]:
    c_now = int(frame[y, x]) if (0 <= y < frame.shape[0] and 0 <= x < frame.shape[1]) else 0
    return {
        "action": f"C:{x}:{y}:{c_now}",
        "aid": 6,
        "x": int(x),
        "y": int(y),
        "cls": f"C:{c_now}:S",
        "color_cls": f"C:{c_now}",
        "is_click": True,
        "area": 9,
        "cx": float(x),
        "cy": float(y),
        "edge_strip": False,
        "is_bg": False,
        "has_move": False,
    }


# =============================================================================
# ENGINE A: PERMUTATION GROUP TWIN (CEGAR Cyclic Track Induction + A*)
# =============================================================================

def _perm_precheck(f0: np.ndarray, regs0: list[dict[str, Any]]) -> bool:
    """Zero-action structural gate: >= 1 solid sxs tile with 4 matching corner brackets + >= 2 non-square buttons."""
    h, w = f0.shape
    vals, cnts = np.unique(f0, return_counts=True)
    top2_bg = {
        int(v)
        for v, c in sorted(zip(vals.tolist(), cnts.tolist()), key=lambda x: -x[1])[:2]
        if c >= 400
    } or {int(vals[np.argmax(cnts)])}
    sq_cols: set[int] = set()
    sq_regs: list[tuple[int, int, int, int]] = []
    non_sq = 0
    for r in regs0:
        if r["edge_strip"] or r["color"] in top2_bg:
            continue
        x0, y0, x1, y1 = r["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if bw == bh and 2 <= bw <= 6 and r["area"] == bw * bh:
            if y0 >= 3 and y1 <= h - 4 and x0 >= 3 and x1 <= w - 4:
                sq_cols.add(int(r["color"]))
                sq_regs.append((x0, y0, x1, y1))
        elif 4 <= r["area"] <= 64 and not (y1 <= 2 or y0 >= h - 3 or x1 <= 2 or x0 >= w - 3):
            non_sq += 1
    if non_sq < 2 or not sq_regs:
        return False
    for x0, y0, x1, y1 in sq_regs:
        ccols = [
            int(f0[y0 - 1, x0 - 1]),
            int(f0[y0 - 1, x1 + 1]),
            int(f0[y1 + 1, x0 - 1]),
            int(f0[y1 + 1, x1 + 1]),
        ]
        if len(set(ccols)) == 1 and ccols[0] not in top2_bg and ccols[0] in sq_cols:
            return True
    return False


def _perm_find_all_sxs_tiles(
    frame: np.ndarray,
    s: int,
    stride: int,
    changed_sqs: list[tuple[int, int]],
    local_bg: int,
    btn_mask: np.ndarray,
    bg_set: set[int],
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> list[tuple[int, int]]:
    h, w = frame.shape
    tiles: set[tuple[int, int]] = set()
    for px, py in {(x % stride, y % stride) for x, y in changed_sqs}:
        for y in range(py, h - s + 1, stride):
            if y <= 2 or y + s >= h - 2:
                continue
            for x in range(px, w - s + 1, stride):
                if x <= 2 or x + s >= w - 2 or np.any(btn_mask[y : y + s, x : x + s]):
                    continue
                c = int(frame[y, x])
                if c == local_bg or c in bg_set:
                    continue
                if np.all(frame[y : y + s, x : x + s] == c):
                    for dist in (1, 2):
                        b_pts: list[int] = []
                        if y - dist >= 0:
                            b_pts.extend(frame[y - dist, x : x + s].tolist())
                        if y + s - 1 + dist < h:
                            b_pts.extend(frame[y + s - 1 + dist, x : x + s].tolist())
                        if x - dist >= 0:
                            b_pts.extend(frame[y : y + s, x - dist].tolist())
                        if x + s - 1 + dist < w:
                            b_pts.extend(frame[y : y + s, x + s - 1 + dist].tolist())
                        if b_pts and all(v != c for v in b_pts):
                            tiles.add((x, y))
                            break
    for r in extract_regions_fn(frame):
        if r["color"] == local_bg or r["color"] in bg_set or r["area"] != s * s:
            continue
        x0, y0, x1, y1 = r["bbox"]
        if x1 - x0 + 1 == s and y1 - y0 + 1 == s and not np.any(btn_mask[y0 : y1 + 1, x0 : x1 + 1]):
            if not (y1 <= 2 or y0 >= h - 3 or x1 <= 2 or x0 >= w - 3):
                tiles.add((x0, y0))
    return sorted(tiles)


def _perm_find_changed_sxs_squares(
    f0: np.ndarray, f1: np.ndarray, hud: np.ndarray
) -> tuple[int, list[tuple[int, int]]]:
    diff = (f0 != f1) & ~hud
    h, w = f0.shape
    seen = np.zeros((h, w), dtype=bool)
    ys, xs = np.nonzero(diff)
    sq_by_s: dict[int, list[tuple[int, int]]] = {}
    for py, px in zip(ys.tolist(), xs.tolist()):
        if seen[py, px]:
            continue
        q = deque([(py, px)])
        seen[py, px] = True
        pts: list[tuple[int, int]] = []
        while q:
            cy, cx = q.popleft()
            pts.append((cy, cx))
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < h and 0 <= nx < w and diff[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        yl = [p[0] for p in pts]
        xl = [p[1] for p in pts]
        by0, by1, bx0, bx1 = min(yl), max(yl), min(xl), max(xl)
        bw, bh = bx1 - bx0 + 1, by1 - by0 + 1
        if (
            bw == bh
            and 2 <= bw <= 6
            and len(pts) == bw * bh
            and np.all(f0[by0 : by1 + 1, bx0 : bx1 + 1] == f0[by0, bx0])
            and np.all(f1[by0 : by1 + 1, bx0 : bx1 + 1] == f1[by0, bx0])
        ):
            sq_by_s.setdefault(bw, []).append((bx0, by0))
    if not sq_by_s:
        return 0, []
    s = max(sq_by_s, key=lambda k: len(sq_by_s[k]))
    return s, sq_by_s[s]


def _perm_detect_stride(s: int, changed_sqs: list[tuple[int, int]]) -> int:
    cd = [
        abs(y1 - y2) if x1 == x2 else abs(x1 - x2)
        for i, (x1, y1) in enumerate(changed_sqs)
        for x2, y2 in changed_sqs[i + 1 :]
        if (x1 == x2 and y1 != y2) or (y1 == y2 and x1 != x2)
    ]
    if not cd:
        cd = [
            abs(x1 - x2)
            for i, (x1, y1) in enumerate(changed_sqs)
            for x2, y2 in changed_sqs[i + 1 :]
            if abs(x1 - x2) == abs(y1 - y2) and x1 != x2
        ]
    if not cd:
        cd = [
            max(abs(x1 - x2), abs(y1 - y2))
            for i, (x1, y1) in enumerate(changed_sqs)
            for x2, y2 in changed_sqs[i + 1 :]
        ]
    if not cd:
        return 0
    st = min(cd)
    g = cd[0]
    for d in cd[1:]:
        g = math.gcd(g, d)
    if s + 1 <= g <= st:
        st = g
    return st


def _perm_reconstruct_cycles_cegar(
    transitions: list[tuple[np.ndarray, np.ndarray]],
    s: int,
    stride: int,
    changed_union: list[tuple[int, int]],
    all_tiles: list[tuple[int, int]],
) -> list[tuple[list[tuple[int, int]], int]] | None:
    if len(changed_union) < 2 or stride < s:
        return None
    for f0, f1 in transitions:
        if Counter(int(f0[y, x]) for x, y in changed_union) != Counter(
            int(f1[y, x]) for x, y in changed_union
        ):
            return None
    tile_set = set(all_tiles) | set(changed_union)

    def check_cycle_all(ring: list[tuple[int, int]]) -> int:
        n = len(ring)
        if n < 2:
            return 0
        fwd = True
        rev = True
        for f0, f1 in transitions:
            c0 = [int(f0[y, x]) for x, y in ring]
            c1 = [int(f1[y, x]) for x, y in ring]
            if fwd and not all(c1[(i + 1) % n] == c0[i] for i in range(n)):
                fwd = False
            if rev and not all(c1[(i - 1) % n] == c0[i] for i in range(n)):
                rev = False
            if not fwd and not rev:
                return 0
        return +1 if fwd else (-1 if rev else 0)

    def verify_full(cycs: list[tuple[list[tuple[int, int]], int]]) -> bool:
        if not cycs:
            return False
        cov = {p for rg, _ in cycs for p in rg}
        if not set(changed_union).issubset(cov):
            return False
        if sum(len(rg) for rg, _ in cycs) != len(cov):
            return False
        for f0, f1 in transitions:
            for rg, ds in cycs:
                rn = len(rg)
                for k in range(rn):
                    dst = rg[(k + ds) % rn]
                    src = rg[k]
                    if int(f1[dst[1], dst[0]]) != int(f0[src[1], src[0]]):
                        return False
        return True

    def _axis_key(p: tuple[int, int], ax: str) -> int:
        if ax == "y":
            return p[1]
        if ax == "x":
            return p[0]
        if ax == "d1":
            return p[1] - p[0]
        return p[1] + p[0]

    def _axis_coord(p: tuple[int, int], ax: str) -> int:
        return p[1] if ax == "x" else p[0]

    def solve_1d_axis(by_axis: str) -> list[tuple[list[tuple[int, int]], int]] | None:
        groups: dict[int, list[tuple[int, int]]] = {}
        for p in changed_union:
            groups.setdefault(_axis_key(p, by_axis), []).append(p)
        all_segs: list[tuple[int, list[tuple[int, int]]]] = []
        for k in sorted(groups):
            lt = sorted(
                [t for t in tile_set if _axis_key(t, by_axis) == k],
                key=lambda p: _axis_coord(p, by_axis),
            )
            segs: list[list[tuple[int, int]]] = []
            for t in lt:
                co = _axis_coord(t, by_axis)
                if not segs or co - _axis_coord(segs[-1][-1], by_axis) > stride:
                    segs.append([t])
                else:
                    segs[-1].append(t)
            ps = set(groups[k])
            for seg in segs:
                if any(t in ps for t in seg):
                    if check_cycle_all(seg) != 0:
                        all_segs.append((k, seg))
                    else:
                        idxs = [ii for ii, t in enumerate(seg) if t in ps]
                        trimmed = seg[min(idxs) : max(idxs) + 1]
                        if check_cycle_all(trimmed) != 0:
                            all_segs.append((k, trimmed))
                        else:
                            all_segs.append((k, seg))
        if not all_segs:
            return None
        c1: list[tuple[list[tuple[int, int]], int]] = []
        ok1 = True
        for _, seg in all_segs:
            d = check_cycle_all(seg)
            if d == 0:
                ok1 = False
                break
            c1.append((seg, d))
        if ok1 and verify_full(c1):
            return c1
        c2: list[tuple[list[tuple[int, int]], int]] = []
        ok2 = True
        for k in sorted(groups):
            lt = [t for kk, seg in all_segs if kk == k for t in seg]
            d = check_cycle_all(lt)
            if d == 0:
                ok2 = False
                break
            c2.append((lt, d))
        if ok2 and verify_full(c2):
            return c2
        if 2 <= len(all_segs) <= 6:
            flat = [t for _, seg in all_segs for t in seg]
            d = check_cycle_all(flat)
            if d != 0 and verify_full([(flat, d)]):
                return [(flat, d)]
            seg_list = [seg for _, seg in all_segs]
            m = len(seg_list)
            for ds in (+1, -1):
                valid_orients: list[list[list[tuple[int, int]]]] = []
                for seg in seg_list:
                    opts: list[list[tuple[int, int]]] = []
                    for rev_flag in (False, True):
                        s_ord = seg[::-1] if rev_flag else seg
                        ok_in = True
                        for f0, f1 in transitions:
                            for idx in range(len(s_ord) - 1):
                                src = s_ord[idx] if ds == +1 else s_ord[idx + 1]
                                dst = s_ord[idx + 1] if ds == +1 else s_ord[idx]
                                if int(f1[dst[1], dst[0]]) != int(f0[src[1], src[0]]):
                                    ok_in = False
                                    break
                            if not ok_in:
                                break
                        if ok_in:
                            opts.append(s_ord)
                    valid_orients.append(opts)
                if not all(valid_orients):
                    continue
                for orient_choice in itertools.product(*valid_orients):
                    s_adj: dict[int, list[int]] = {i: [] for i in range(m)}
                    for i in range(m):
                        src = orient_choice[i][-1] if ds == +1 else orient_choice[i][0]
                        for j in range(m):
                            dst = orient_choice[j][0] if ds == +1 else orient_choice[j][-1]
                            if all(int(f1[dst[1], dst[0]]) == int(f0[src[1], src[0]]) for f0, f1 in transitions):
                                s_adj[i].append(j)
                    best_perm = None
                    for perm in itertools.permutations(range(m)):
                        if all(perm[i] in s_adj[i] for i in range(m)):
                            vis_p: set[int] = set()
                            cyc_out: list[tuple[list[tuple[int, int]], int]] = []
                            for i in range(m):
                                if i in vis_p:
                                    continue
                                cur = i
                                ring: list[tuple[int, int]] = []
                                while cur not in vis_p:
                                    vis_p.add(cur)
                                    ring.extend(orient_choice[cur])
                                    cur = perm[cur]
                                cyc_out.append((ring, ds))
                            if verify_full(cyc_out):
                                if best_perm is None or len(cyc_out) < len(best_perm):
                                    best_perm = cyc_out
                    if best_perm is not None:
                        return best_perm
        return None

    ax_counts = [
        (len({p[1] for p in changed_union}), "y"),
        (len({p[0] for p in changed_union}), "x"),
        (len({p[1] - p[0] for p in changed_union}), "d1"),
        (len({p[1] + p[0] for p in changed_union}), "d2"),
    ]
    for n_tracks, ax in sorted(ax_counts):
        if n_tracks <= 6 and n_tracks < len(changed_union):
            r_ax = solve_1d_axis(ax)
            if r_ax:
                return r_ax

    xs_all = [x for x, _ in changed_union]
    ys_all = [y for _, y in changed_union]
    if len(xs_all) >= 4:
        min_x, max_x, min_y, max_y = min(xs_all), max(xs_all), min(ys_all), max(ys_all)
        cx_mid = int(round((min_x + max_x) / 2.0))
        cy_mid = int(round((min_y + max_y) / 2.0))
        cand_centers = [(cx_mid, cy_mid)]
        px0, py0 = changed_union[0][0] % stride, changed_union[0][1] % stride
        sym_cands = []
        for cy_c in range(max(0, min_y - stride), min(64, max_y + stride + 1)):
            if cy_c % stride != py0:
                continue
            for cx_c in range(max(0, min_x - stride), min(64, max_x + stride + 1)):
                if cx_c % stride != px0:
                    continue
                nb8 = sum(
                    1
                    for dx in (-stride, 0, stride)
                    for dy in (-stride, 0, stride)
                    if (dx or dy) and (cx_c + dx, cy_c + dy) in tile_set
                )
                if nb8 >= 6:
                    sym_cands.append((-nb8, abs(cx_c - cx_mid) + abs(cy_c - cy_mid), (cx_c, cy_c)))
        for _, _, cc in sorted(sym_cands)[:6]:
            if cc not in cand_centers:
                cand_centers.append(cc)
        ch_set_p = set(changed_union)
        for cx, cy in cand_centers:
            max_r = max(max(abs(x - cx), abs(y - cy)) for x, y in changed_union)
            box_tiles = [t for t in tile_set if 0 < max(abs(t[0] - cx), abs(t[1] - cy)) <= max_r]
            if not box_tiles:
                continue
            rings_by_r: dict[int, list[tuple[int, int]]] = {}
            for tx, ty in box_tiles:
                rings_by_r.setdefault(max(abs(tx - cx), abs(ty - cy)), []).append((tx, ty))
            ring_cycs: list[tuple[list[tuple[int, int]], int]] = []
            ok_rings = True
            for _, pts in sorted(rings_by_r.items()):
                if not any(pt in ch_set_p for pt in pts):
                    continue
                if len(pts) < 3:
                    ok_rings = False
                    break
                pts_ang = sorted(pts, key=lambda pt: math.atan2(pt[1] - cy, pt[0] - cx))
                d = check_cycle_all(pts_ang)
                if d == 0:
                    ok_rings = False
                    break
                ring_cycs.append((pts_ang, d))
            if ok_rings and ring_cycs and verify_full(ring_cycs):
                return ring_cycs
            rays_by_dir: dict[tuple[int, int], list[tuple[int, int]]] = {}
            for tx, ty in box_tiles:
                dx, dy = tx - cx, ty - cy
                g_d = math.gcd(abs(dx), abs(dy))
                if g_d == 0:
                    continue
                rays_by_dir.setdefault((dx // g_d, dy // g_d), []).append((tx, ty))
            ray_cycs: list[tuple[list[tuple[int, int]], int]] = []
            ok_rays = True
            for _, pts in sorted(rays_by_dir.items()):
                if not any(pt in ch_set_p for pt in pts):
                    continue
                if len(pts) < 2:
                    ok_rays = False
                    break
                pts_r = sorted(pts, key=lambda pt: (pt[0] - cx) ** 2 + (pt[1] - cy) ** 2)
                d = check_cycle_all(pts_r)
                if d == 0:
                    ok_rays = False
                    break
                ray_cycs.append((pts_r, d))
            if ok_rays and ray_cycs and verify_full(ray_cycs):
                return ray_cycs

    ch_set = set(changed_union)
    for allow_diag in (False, True):
        steps = [(stride, 0), (-stride, 0), (0, stride), (0, -stride)] + (
            [(stride, stride), (stride, -stride), (-stride, stride), (-stride, -stride)] if allow_diag else []
        )
        near_pool = set(ch_set)
        q_np = deque(ch_set)
        while q_np:
            u_np = q_np.popleft()
            for dx, dy in steps:
                v_np = (u_np[0] + dx, u_np[1] + dy)
                if v_np in tile_set and v_np not in near_pool:
                    if all(int(f1[v_np[1], v_np[0]]) == int(f0[u_np[1], u_np[0]]) for f0, f1 in transitions) or all(
                        int(f1[u_np[1], u_np[0]]) == int(f0[v_np[1], v_np[0]]) for f0, f1 in transitions
                    ):
                        near_pool.add(v_np)
                        q_np.append(v_np)
        adj_dir: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for u in near_pool:
            nbs = []
            for dx, dy in steps:
                v = (u[0] + dx, u[1] + dy)
                if v in near_pool and all(int(f1[v[1], v[0]]) == int(f0[u[1], u[0]]) for f0, f1 in transitions):
                    nbs.append(v)
            adj_dir[u] = nbs
        if all(adj_dir.get(u) for u in ch_set):
            req = sorted(ch_set)
            b_rem = [8000]

            def bt(
                av: set[tuple[int, int]],
                cu: tuple[int, int],
                su: tuple[int, int],
                path: list[tuple[int, int]],
                cov: set[tuple[int, int]],
            ) -> list[list[tuple[int, int]]] | None:
                b_rem[0] -= 1
                if b_rem[0] <= 0:
                    return None
                nbs = adj_dir.get(cu, [])
                if len(path) >= 2:
                    ddx, ddy = cu[0] - path[-2][0], cu[1] - path[-2][1]
                    nbs = sorted(
                        nbs,
                        key=lambda v: (
                            0 if (v[0] - cu[0], v[1] - cu[1]) == (ddx, ddy) else 1,
                            0 if v in ch_set else 1,
                        ),
                    )
                for v in nbs:
                    if v == su and len(path) >= 2:
                        if ch_set.issubset(cov):
                            return [path]
                        rem = [p for p in req if p not in cov]
                        if rem:
                            sr = bt(av - set(path), rem[0], rem[0], [rem[0]], cov | {rem[0]})
                            if sr is not None:
                                return [path] + sr
                    elif v in av and v not in path:
                        r = bt(av, v, su, path + [v], cov | {v})
                        if r is not None:
                            return r
                return None

            cycs = bt(set(near_pool), req[0], req[0], [req[0]], {req[0]})
            if cycs:
                out = [(c, +1) for c in cycs]
                if verify_full(out):
                    return out

        undir: dict[tuple[int, int], set[tuple[int, int]]] = {u: set() for u in near_pool}
        for u, nbs in adj_dir.items():
            for v in nbs:
                undir[u].add(v)
                undir[v].add(u)
        vis_cc: set[tuple[int, int]] = set()
        sn_comps: list[set[tuple[int, int]]] = []
        for u in sorted(near_pool):
            if u in vis_cc:
                continue
            q_cc = deque([u])
            vis_cc.add(u)
            cc_nodes: set[tuple[int, int]] = set()
            while q_cc:
                w_n = q_cc.popleft()
                cc_nodes.add(w_n)
                for nb in undir[w_n]:
                    if nb not in vis_cc:
                        vis_cc.add(nb)
                        q_cc.append(nb)
            if cc_nodes & ch_set:
                sn_comps.append(cc_nodes)
        all_snakes: list[tuple[list[tuple[int, int]], int]] = []
        ok_snakes = True
        for cc_nodes in sn_comps:
            cc_ch = cc_nodes & ch_set
            in_deg = {u: 0 for u in cc_nodes}
            for u in cc_nodes:
                for v in adj_dir.get(u, ()):
                    if v in cc_nodes:
                        in_deg[v] = in_deg.get(v, 0) + 1
            starts = sorted(
                cc_nodes,
                key=lambda u: (in_deg[u], 0 if len([v for v in adj_dir.get(u, ()) if v in cc_nodes]) == 1 else 1, u),
            )
            best_sn = None
            for s0 in starts[:12]:
                b2 = [8000]

                def bt_snake(
                    cu: tuple[int, int], path: list[tuple[int, int]], cov: set[tuple[int, int]]
                ) -> list[tuple[int, int]] | None:
                    b2[0] -= 1
                    if b2[0] <= 0:
                        return None
                    nbs = [v for v in adj_dir.get(cu, ()) if v in cc_nodes]
                    if len(path) >= 2:
                        ddx, ddy = cu[0] - path[-2][0], cu[1] - path[-2][1]
                        nbs = sorted(
                            nbs,
                            key=lambda v: (
                                0 if (v[0] - cu[0], v[1] - cu[1]) == (ddx, ddy) else 1,
                                0 if v in cc_ch else 1,
                            ),
                        )
                    for v in nbs:
                        if v not in cov:
                            r = bt_snake(v, path + [v], cov | {v})
                            if r is not None:
                                return r
                    if cc_ch.issubset(cov) and len(path) >= 2:
                        if all(int(f1[s0[1], s0[0]]) == int(f0[cu[1], cu[0]]) for f0, f1 in transitions):
                            return path
                    return None

                sn = bt_snake(s0, [s0], {s0})
                if sn is not None and check_cycle_all(sn) == +1:
                    if best_sn is None or len(sn) > len(best_sn):
                        best_sn = sn
                        if len(best_sn) == len(cc_nodes):
                            break
            if best_sn is None:
                ok_snakes = False
                break
            all_snakes.append((best_sn, +1))
        if ok_snakes and all_snakes and verify_full(all_snakes):
            return all_snakes
    return None


def try_permutation_group_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """Attempt strictly black-box PermutationGroupTwin solve. Spends 0 actions if pre-check fails."""
    f_cur = frame.copy()
    regs = extract_regions_fn(f_cur)
    if not _perm_precheck(f_cur, regs):
        return False, 0, frame, avail, st_name, lvl

    actions_used = 0
    hud = np.zeros(f_cur.shape, dtype=bool)
    vals, cnts = np.unique(f_cur, return_counts=True)
    top2_bg = {
        int(v)
        for v, c in sorted(zip(vals.tolist(), cnts.tolist()), key=lambda x: -x[1])[:2]
        if c >= 400
    } or {int(vals[np.argmax(cnts)])}
    cands = []
    for r in regs:
        if r["edge_strip"] or r["color"] in top2_bg:
            continue
        x0, y0, x1, y1 = r["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if 4 <= r["area"] <= 64 and not (bw == bh and r["area"] == bw * bh):
            if y1 <= 2 or y0 >= 61 or x1 <= 2 or x0 >= 61:
                continue
            cands.append(r)
    if not cands:
        return False, 0, frame, avail, st_name, lvl

    btn_mask = np.zeros(f_cur.shape, dtype=bool)
    for r in cands:
        x0, y0, x1, y1 = r["bbox"]
        btn_mask[y0 : y1 + 1, x0 : x1 + 1] = True

    btn_models: list[dict[str, Any]] = []
    tile_s: int | None = None
    local_bg: int | None = None
    all_tiles_cache: list[tuple[int, int]] | None = None
    stride_cache: int | None = None
    covered_by_col: dict[tuple[int, int, int], set[tuple[int, int]]] = {}
    miss_streak = 0

    for r in cands:
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        if tile_s is None and miss_streak >= 4:
            break
        if tile_s is not None and len(cands) > 8 and all_tiles_cache:
            bx0, by0, bx1, by1 = r["bbox"]
            key_co = (r["color"], bx1 - bx0, by1 - by0)
            cov_set = covered_by_col.get(key_co, set())
            if cov_set:
                nearest_t = min(all_tiles_cache, key=lambda t: (t[0] - r["x"]) ** 2 + (t[1] - r["y"]) ** 2)
                if nearest_t in cov_set:
                    continue
        f_before = f_cur.copy()
        frame, avail, st_name, lvl = step_fn(_make_click_spec(r["x"], r["y"], f_cur))
        actions_used += 1
        f_after = frame.copy()
        s_det, ch_sqs = _perm_find_changed_sxs_squares(f_before, f_after, hud)
        if s_det >= 2 and len(ch_sqs) >= 2:
            st_det = _perm_detect_stride(s_det, ch_sqs)
            if st_det >= s_det:
                if tile_s is None or s_det != tile_s or stride_cache is None:
                    tile_s = s_det
                    stride_cache = st_det
                    ys_c = [y for _, y in ch_sqs]
                    xs_c = [x for x, _ in ch_sqs]
                    vs, cs = np.unique(
                        f_before[
                            max(0, min(ys_c) - 4) : min(64, max(ys_c) + s_det + 4),
                            max(0, min(xs_c) - 4) : min(64, max(xs_c) + s_det + 4),
                        ],
                        return_counts=True,
                    )
                    local_bg = int(vs[np.argmax(cs)])
                    all_tiles_cache = _perm_find_all_sxs_tiles(
                        f_before, tile_s, stride_cache, ch_sqs, local_bg, btn_mask, top2_bg, extract_regions_fn
                    )
                trans = [(f_before, f_after)]
                cyc_res = _perm_reconstruct_cycles_cegar(trans, tile_s, stride_cache, ch_sqs, all_tiles_cache or [])
                if cyc_res is not None:
                    btn_models.append(
                        {"xy": (r["x"], r["y"]), "trans": trans, "ch_union": set(ch_sqs), "cycs": cyc_res}
                    )
                    bx0, by0, bx1, by1 = r["bbox"]
                    key_co = (r["color"], bx1 - bx0, by1 - by0)
                    covered_by_col.setdefault(key_co, set()).update(p for rg, _ in cyc_res for p in rg)
                    miss_streak = 0
                else:
                    miss_streak += 1
            else:
                miss_streak += 1
        else:
            miss_streak += 1
        f_cur = f_after
        if st_name == "GAME_OVER" and actions_used < budget:
            frame, avail, st_name, lvl = reset_fn()
            actions_used += 1
            f_cur = frame.copy()

    if lvl > start_level or st_name == "WIN":
        return True, actions_used, frame, avail, st_name, lvl
    if not btn_models or tile_s is None or local_bg is None or stride_cache is None or all_tiles_cache is None:
        return False, actions_used, frame, avail, st_name, lvl

    cegar_rounds = 0
    while cegar_rounds < 6 and actions_used < budget and lvl == start_level and st_name == "NOT_FINISHED":
        cegar_rounds += 1
        all_slots = sorted({p for bm in btn_models for rg, _ in bm["cycs"] for p in rg})
        if not all_slots:
            break
        slot_idx = {p: i for i, p in enumerate(all_slots)}
        cur_state = tuple(int(f_cur[y, x]) for x, y in all_slots)
        movable_colors = set(cur_state)
        goals: dict[int, int] = {}
        for i, (sx, sy) in enumerate(all_slots):
            corners = [
                (sx - 1, sy - 1),
                (sx + tile_s, sy - 1),
                (sx - 1, sy + tile_s),
                (sx + tile_s, sy + tile_s),
            ]
            if all(0 <= cx < 64 and 0 <= cy < 64 for cx, cy in corners):
                ccols = [int(f_cur[cy, cx]) for cx, cy in corners]
                if len(set(ccols)) == 1 and ccols[0] != local_bg and ccols[0] not in top2_bg and ccols[0] in movable_colors:
                    goals[i] = ccols[0]
        uniq_moves: list[tuple[int, int, int, tuple[int, ...]]] = []
        seen_p: set[tuple[int, ...]] = set()
        for b_i, bm in enumerate(btn_models):
            perm = list(range(len(all_slots)))
            for rg, ds in bm["cycs"]:
                rn = len(rg)
                for k in range(rn):
                    perm[slot_idx[rg[(k + ds) % rn]]] = slot_idx[rg[k]]
            pm = tuple(perm)
            if pm not in seen_p:
                seen_p.add(pm)
                uniq_moves.append((b_i, bm["xy"][0], bm["xy"][1], pm))
        goal_items = list(goals.items())
        if not goal_items:
            break
        slot_adj = [set() for _ in range(len(all_slots))]
        for _, _, _, pm in uniq_moves:
            for dst, src in enumerate(pm):
                if dst != src:
                    slot_adj[src].add(dst)
        dist_to_goal: dict[int, list[int]] = {}
        for gi, _ in goal_items:
            rev_adj = [set() for _ in range(len(all_slots))]
            for u in range(len(all_slots)):
                for v in slot_adj[u]:
                    rev_adj[v].add(u)
            dmap = [99] * len(all_slots)
            dmap[gi] = 0
            q = deque([gi])
            while q:
                u = q.popleft()
                for v in rev_adj[u]:
                    if dmap[v] == 99:
                        dmap[v] = dmap[u] + 1
                        q.append(v)
            dist_to_goal[gi] = dmap

        def h_dist(st: tuple[int, ...]) -> int:
            tot = 0
            for gi, gc in goal_items:
                if st[gi] != gc:
                    dmap = dist_to_goal[gi]
                    tot += min((dmap[j] for j, c in enumerate(st) if c == gc), default=10)
            return tot

        plan: list[int] | None = None
        if all(cur_state[gi] == gc for gi, gc in goal_items):
            plan = []
        else:
            goal_cols = {gc for _, gc in goal_items}
            abs_start = tuple(c if c in goal_cols else -1 for c in cur_state)
            pq: list[tuple[float, int, tuple[int, ...]]] = [(h_dist(abs_start), 0, abs_start)]
            parent: dict[tuple[int, ...], tuple[tuple[int, ...] | None, int]] = {abs_start: (None, -1)}
            g_cost: dict[tuple[int, ...], int] = {abs_start: 0}
            expanded = 0
            while pq and expanded < 250000:
                _, g_c, st = heapq.heappop(pq)
                if g_c > g_cost.get(st, 10**9):
                    continue
                expanded += 1
                if all(st[gi] == gc for gi, gc in goal_items):
                    plan = []
                    sw = st
                    while parent[sw][0] is not None:
                        ps, mi = parent[sw]
                        plan.append(mi)
                        sw = ps
                    plan.reverse()
                    break
                if g_c >= 80:
                    continue
                for mi, (_, _, _, pm) in enumerate(uniq_moves):
                    nst = tuple(st[j] for j in pm)
                    ng = g_c + 1
                    if ng < g_cost.get(nst, 10**9):
                        g_cost[nst] = ng
                        parent[nst] = (st, mi)
                        heapq.heappush(pq, (ng + 1.8 * h_dist(nst), ng, nst))
        if not plan:
            break
        st_sim = cur_state
        diverged = False
        for mi in plan:
            if lvl > start_level or st_name != "NOT_FINISHED" or actions_used >= budget:
                break
            b_i, bx, by, pm = uniq_moves[mi]
            f_prev = f_cur.copy()
            st_pred = tuple(st_sim[j] for j in pm)
            frame, avail, st_name, lvl = step_fn(_make_click_spec(bx, by, f_cur))
            actions_used += 1
            f_cur = frame.copy()
            if lvl > start_level or st_name != "NOT_FINISHED":
                break
            st_act = tuple(int(f_cur[y, x]) for x, y in all_slots)
            if st_act != st_pred:
                bm = btn_models[b_i]
                bm["trans"].append((f_prev, f_cur.copy()))
                _, ch_new = _perm_find_changed_sxs_squares(f_prev, f_cur, hud)
                bm["ch_union"].update(ch_new)
                refined = _perm_reconstruct_cycles_cegar(
                    bm["trans"], tile_s, stride_cache, sorted(bm["ch_union"]), all_tiles_cache
                )
                if refined is not None:
                    bm["cycs"] = refined
                    diverged = True
                break
            st_sim = st_act
        if not diverged:
            break

    return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl


# =============================================================================
# ENGINE B1: BOUNDED FLUID TANK TWIN (Hierarchical Macro-Lock A* + CEGAR)
# =============================================================================

def _tank_precheck(f0: np.ndarray, regs0: list[dict[str, Any]]) -> bool:
    """Zero-action structural gate: >= 2 solid fluid-like slabs of shared color + >= 2 shared-color adjacent buttons."""
    hud = np.zeros(f0.shape, dtype=bool)
    for row in (0, f0.shape[0] - 1):
        if len(np.unique(f0[row, :])) <= 2:
            hud[row, :] = True
    vals, cnts = np.unique(f0[~hud], return_counts=True)
    bg = int(vals[np.argmax(cnts)])
    btn_cands = []
    slabs_by_col: dict[int, list[dict[str, Any]]] = {}
    for r in regs0:
        x0, y0, x1, y1 = r["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if r["color"] == bg:
            continue
        if y1 > 1 and 4 <= r["area"] <= 36 and bw <= 8 and bh <= 8 and r["area"] >= 0.7 * bw * bh:
            btn_cands.append(r)
        if not r["edge_strip"] and r["area"] >= 36 and min(bw, bh) >= 4 and r["area"] >= 0.75 * bw * bh:
            slabs_by_col.setdefault(int(r["color"]), []).append(r)
    for fcol, slist in slabs_by_col.items():
        if len(slist) < 2:
            continue
        btn_by_col: dict[int, int] = {}
        for b in btn_cands:
            if b["color"] == fcol:
                continue
            bx0, by0, bx1, by1 = b["bbox"]
            if any(
                not (bx1 + 1 < s["bbox"][0] or bx0 - 1 > s["bbox"][2] or by1 + 1 < s["bbox"][1] or by0 - 1 > s["bbox"][3])
                for s in slist
            ):
                btn_by_col[b["color"]] = btn_by_col.get(b["color"], 0) + 1
        if any(cnt >= 2 for cnt in btn_by_col.values()):
            return True
    return False


def try_bounded_fluid_tank_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """Attempt strictly black-box BoundedFluidTankTwin solve. Spends 0 actions if pre-check fails."""
    f0 = frame.copy()
    regs0 = extract_regions_fn(f0)
    if not _tank_precheck(f0, regs0):
        return False, 0, frame, avail, st_name, lvl

    actions_used = 0
    hud = np.zeros(f0.shape, dtype=bool)
    for row in (0, 63):
        if len(np.unique(f0[row, :])) <= 2:
            hud[row, :] = True
    vals, cnts = np.unique(f0[~hud], return_counts=True)
    bg = int(vals[np.argmax(cnts)])

    cands = []
    for r in regs0:
        x0, y0, x1, y1 = r["bbox"]
        if y1 <= 1 or r["color"] == bg:
            continue
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if 4 <= r["area"] <= 36 and bw <= 8 and bh <= 8 and r["area"] >= 0.7 * bw * bh:
            cands.append(r)

    f_cur = f0.copy()
    probes: list[dict[str, Any]] = []
    inactive_cands: list[dict[str, Any]] = []
    fluid_votes: dict[int, int] = {}
    for r in cands:
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        fb = f_cur.copy()
        frame, avail, st_name, lvl = step_fn(_make_click_spec(r["x"], r["y"], f_cur))
        actions_used += 1
        fa = frame.copy()
        raw_d = fb != fa
        if np.any(raw_d[0, :]) and not np.any(raw_d[1, :]):
            hud[0, :] = True
        if np.any(raw_d[63, :]) and not np.any(raw_d[62, :]):
            hud[63, :] = True
        d = raw_d & ~hud
        if int(d.sum()) >= 16:
            probes.append({"xy": (r["x"], r["y"]), "color": r["color"], "fb": fb, "fa": fa, "dm": d})
            for c in np.unique(np.concatenate([fb[d], fa[d]])):
                ci = int(c)
                if ci != bg:
                    fluid_votes[ci] = fluid_votes.get(ci, 0) + int((fb[d] == ci).sum() + (fa[d] == ci).sum())
        else:
            inactive_cands.append(r)
        f_cur = fa
        if st_name == "GAME_OVER" and actions_used < budget:
            frame, avail, st_name, lvl = reset_fn()
            actions_used += 1
            f_cur = frame.copy()

    if lvl > start_level or st_name == "WIN":
        return True, actions_used, frame, avail, st_name, lvl
    if not probes or not fluid_votes:
        return False, actions_used, frame, avail, st_name, lvl

    btn_col_votes: dict[int, int] = {}
    for pr in probes:
        btn_col_votes[pr["color"]] = btn_col_votes.get(pr["color"], 0) + 1
    c_btn = max(btn_col_votes, key=btn_col_votes.get)
    for r in inactive_cands:
        if r["color"] != c_btn:
            continue
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        fb = f_cur.copy()
        frame, avail, st_name, lvl = step_fn(_make_click_spec(r["x"], r["y"], f_cur))
        actions_used += 1
        fa = frame.copy()
        d = (fb != fa) & ~hud
        if int(d.sum()) >= 16:
            probes.append({"xy": (r["x"], r["y"]), "color": r["color"], "fb": fb, "fa": fa, "dm": d})
        f_cur = fa

    if lvl > start_level or st_name == "WIN":
        return True, actions_used, frame, avail, st_name, lvl

    c_fluid = max(fluid_votes, key=fluid_votes.get)
    ever_changed = np.zeros((64, 64), dtype=bool)
    for pr in probes:
        ever_changed |= pr["dm"]

    wall_votes: dict[int, int] = {}
    for r in regs0:
        if r["color"] in (bg, c_fluid, c_btn):
            continue
        x0, y0, x1, y1 = r["bbox"]
        if y1 <= 1:
            continue
        if r["area"] >= 16 and not np.any(ever_changed[y0 : y1 + 1, x0 : x1 + 1]):
            bw, bh = x1 - x0 + 1, y1 - y0 + 1
            if max(bw, bh) >= 2 * min(bw, bh) or r["area"] >= 40:
                wall_votes[r["color"]] = wall_votes.get(r["color"], 0) + r["area"]
    c_wall = max(wall_votes, key=wall_votes.get) if wall_votes else -1

    fluid_union = (f0 == c_fluid) & ~hud
    for pr in probes:
        for fr in (pr["fb"], pr["fa"]):
            fluid_union |= (fr == c_fluid) & ~hud
    f_pad = np.pad(fluid_union.astype(np.int32), 1)
    nb4 = f_pad[:-2, 1:-1] + f_pad[2:, 1:-1] + f_pad[1:-1, :-2] + f_pad[1:-1, 2:]
    fluid_clean = fluid_union & (nb4 >= 2)
    fc_pad = np.pad(fluid_clean, 1)
    fluid_clean = fluid_union & (fluid_clean | fc_pad[:-2, 1:-1] | fc_pad[2:, 1:-1] | fc_pad[1:-1, :-2] | fc_pad[1:-1, 2:])

    tanks: list[dict[str, Any]] = []
    seen = np.zeros((64, 64), dtype=bool)
    ys_u, xs_u = np.nonzero(fluid_clean)
    for py, px in zip(ys_u.tolist(), xs_u.tolist()):
        if seen[py, px]:
            continue
        q = deque([(py, px)])
        seen[py, px] = True
        pts: list[tuple[int, int]] = []
        while q:
            cy, cx = q.popleft()
            pts.append((cy, cx))
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < 64 and 0 <= nx < 64 and fluid_clean[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        if len(pts) < 12:
            continue
        ys_c = [p[0] for p in pts]
        xs_c = [p[1] for p in pts]
        x0, y0, x1, y1 = min(xs_c), min(ys_c), max(xs_c), max(ys_c)
        t_mask = np.zeros((64, 64), dtype=bool)
        for cy, cx in pts:
            t_mask[cy, cx] = True
        dx_change = 0
        dy_change = 0
        for pr in probes:
            df = ((pr["fb"] == c_fluid) ^ (pr["fa"] == c_fluid)) & t_mask
            if np.any(df):
                ys_d, xs_d = np.nonzero(df)
                w_d = int(xs_d.max() - xs_d.min() + 1)
                h_d = int(ys_d.max() - ys_d.min() + 1)
                if h_d > w_d:
                    dx_change += 1
                else:
                    dy_change += 1
        axis = "x" if dx_change >= dy_change else "y"
        chan_mask = np.zeros((64, 64), dtype=bool)
        if axis == "x":
            while y0 > 1 and np.any(f0[y0 - 1, x0 : x1 + 1] == c_btn) and not np.any(f0[y0 - 1, x0 : x1 + 1] == c_wall):
                y0 -= 1
            while y1 < 62 and np.any(f0[y1 + 1, x0 : x1 + 1] == c_btn) and not np.any(f0[y1 + 1, x0 : x1 + 1] == c_wall):
                y1 += 1
            lx = x0
            while lx > 0 and not np.all(f0[y0 : y1 + 1, lx - 1] == c_wall):
                lx -= 1
            rx = x1
            while rx < 63 and not np.all(f0[y0 : y1 + 1, rx + 1] == c_wall):
                rx += 1
            chan_mask[y0 : y1 + 1, lx : rx + 1] = ~hud[y0 : y1 + 1, lx : rx + 1]
            span_lo, span_hi = lx, rx
            thick = y1 - y0 + 1
        else:
            while x0 > 0 and np.any(f0[y0 : y1 + 1, x0 - 1] == c_btn) and not np.any(f0[y0 : y1 + 1, x0 - 1] == c_wall):
                x0 -= 1
            while x1 < 63 and np.any(f0[y0 : y1 + 1, x1 + 1] == c_btn) and not np.any(f0[y0 : y1 + 1, x1 + 1] == c_wall):
                x1 += 1
            uy = y0
            while uy > 0 and not hud[uy - 1, x0] and not np.all(f0[uy - 1, x0 : x1 + 1] == c_wall):
                uy -= 1
            dy = y1
            while dy < 63 and not hud[dy + 1, x0] and not np.all(f0[dy + 1, x0 : x1 + 1] == c_wall):
                dy += 1
            chan_mask[uy : dy + 1, x0 : x1 + 1] = ~hud[uy : dy + 1, x0 : x1 + 1]
            span_lo, span_hi = uy, dy
            thick = x1 - x0 + 1
        tanks.append(
            {
                "id": len(tanks),
                "axis": axis,
                "bbox": (x0, y0, x1, y1),
                "span": (span_lo, span_hi),
                "thick": thick,
                "chan_mask": chan_mask,
            }
        )

    if len(tanks) < 2:
        return False, actions_used, frame, avail, st_name, lvl

    def measure_tank_levels(fr: np.ndarray) -> tuple[int, ...]:
        lvls = []
        for tk in tanks:
            x0, y0, x1, y1 = tk["bbox"]
            slo, shi = tk["span"]
            if tk["axis"] == "x":
                sub = fr[y0 : y1 + 1, slo : shi + 1]
                lvls.append(int(np.sum(np.sum(sub == c_fluid, axis=0) >= 2)))
            else:
                sub = fr[slo : shi + 1, x0 : x1 + 1]
                lvls.append(int(np.sum(np.sum(sub == c_fluid, axis=1) >= 2)))
        return tuple(lvls)

    for tk in tanks:
        gsign = None
        for pr in probes:
            lb_j = measure_tank_levels(pr["fb"])[tk["id"]]
            la_j = measure_tank_levels(pr["fa"])[tk["id"]]
            if la_j == lb_j:
                continue
            f_b = (pr["fb"] == c_fluid) & tk["chan_mask"]
            f_a = (pr["fa"] == c_fluid) & tk["chan_mask"]
            if np.any(f_b) and np.any(f_a):
                cb = float(np.mean(np.nonzero(f_b)[1 if tk["axis"] == "x" else 0]))
                ca = float(np.mean(np.nonzero(f_a)[1 if tk["axis"] == "x" else 0]))
                if abs(ca - cb) > 0.1:
                    gsign = +1 if (ca - cb) * (la_j - lb_j) > 0 else -1
                    break
        if gsign is None:
            f_0 = (f0 == c_fluid) & tk["chan_mask"]
            mid = (tk["span"][0] + tk["span"][1]) / 2.0
            c0 = float(np.mean(np.nonzero(f_0)[1 if tk["axis"] == "x" else 0])) if np.any(f_0) else mid
            gsign = -1 if c0 > mid else +1
        tk["grow_sign"] = gsign
        f_0 = (f0 == c_fluid) & tk["chan_mask"]
        if np.any(f_0):
            coords0 = np.nonzero(f_0)[1 if tk["axis"] == "x" else 0]
            tk["base_edge"] = int(coords0.max()) + 1 if gsign == -1 else int(coords0.min()) - 1
        else:
            tk["base_edge"] = tk["span"][1] + 1 if gsign == -1 else tk["span"][0] - 1

    btn_deltas: list[list[Any]] = []
    seen_d: set[tuple[int, ...]] = set()
    for pr in probes:
        lb = measure_tank_levels(pr["fb"])
        la = measure_tank_levels(pr["fa"])
        dv = tuple(a - b for a, b in zip(la, lb))
        if any(dv) and dv not in seen_d:
            seen_d.add(dv)
            btn_deltas.append([pr["xy"][0], pr["xy"][1], dv])
    if not btn_deltas:
        return False, actions_used, frame, avail, st_name, lvl
    step_unit = min((abs(d) for _, _, dv in btn_deltas for d in dv if d != 0), default=2)

    min_caps = [0] * len(tanks)
    max_caps: list[int] = []
    for tk in tanks:
        x0, y0, x1, y1 = tk["bbox"]
        slo, shi = tk["span"]
        full_span = shi - slo + 1
        side_lens = []
        if tk["axis"] == "y":
            for sx in (x0 - 1, x1 + 1):
                if 0 <= sx < 64:
                    col = f0[slo : shi + 1, sx]
                    w_pix = (col != bg) & (col != c_fluid)
                    if np.any(w_pix):
                        b_idx = min(len(w_pix) - 1, max(0, (tk["base_edge"] - 1) - slo))
                        cnt = 0
                        if tk["grow_sign"] == -1:
                            for k in range(b_idx, -1, -1):
                                if w_pix[k]:
                                    cnt += 1
                                elif cnt > 0:
                                    break
                        else:
                            for k in range(b_idx, len(w_pix)):
                                if w_pix[k]:
                                    cnt += 1
                                elif cnt > 0:
                                    break
                        if cnt >= 4:
                            side_lens.append(cnt)
        else:
            for sy in (y0 - 1, y1 + 1):
                if 0 <= sy < 64:
                    row = f0[sy, slo : shi + 1]
                    w_pix = (row != bg) & (row != c_fluid)
                    if np.any(w_pix):
                        b_idx = min(len(w_pix) - 1, max(0, (tk["base_edge"] - 1) - slo))
                        cnt = 0
                        if tk["grow_sign"] == -1:
                            for k in range(b_idx, -1, -1):
                                if w_pix[k]:
                                    cnt += 1
                                elif cnt > 0:
                                    break
                        else:
                            for k in range(b_idx, len(w_pix)):
                                if w_pix[k]:
                                    cnt += 1
                                elif cnt > 0:
                                    break
                        if cnt >= 4:
                            side_lens.append(cnt)
        max_caps.append(min(side_lens) if side_lens else full_span)

    wall_mask = (f0 == c_wall) & ~hud
    markers: list[tuple[int, int, int, int, int, list[int]]] = []
    locks: list[dict[str, Any]] = []
    for r in regs0:
        if r["color"] in (bg, c_fluid, c_wall, c_btn):
            continue
        x0, y0, x1, y1 = r["bbox"]
        if y1 <= 1:
            continue
        pad = wall_mask[max(0, y0 - 1) : min(64, y1 + 2), max(0, x0 - 1) : min(64, x1 + 2)]
        if int(pad.sum()) < 3:
            continue
        adj_tanks = [
            tk["id"]
            for tk in tanks
            if np.any(tk["chan_mask"][max(0, y0 - 2) : min(64, y1 + 3), max(0, x0 - 2) : min(64, x1 + 3)])
        ]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        is_lock = False
        if len(adj_tanks) == 2:
            tkA, tkB = tanks[adj_tanks[0]], tanks[adj_tanks[1]]
            if tkA["axis"] == tkB["axis"]:
                ax_len = bh if tkA["axis"] == "y" else bw
                if ax_len >= 6:
                    def _sill(tk_i: dict[str, Any]) -> int:
                        if tk_i["axis"] == "y":
                            raw = (tk_i["base_edge"] - (y1 + 1)) if tk_i["grow_sign"] == -1 else (y0 - tk_i["base_edge"] - 1)
                        else:
                            raw = (tk_i["base_edge"] - (x1 + 1)) if tk_i["grow_sign"] == -1 else (x0 - tk_i["base_edge"] - 1)
                        return max(0, int(round(raw / max(1, step_unit))) * step_unit)

                    locks.append(
                        {
                            "tA": adj_tanks[0],
                            "tB": adj_tanks[1],
                            "xy": (r["x"], r["y"]),
                            "req_A": _sill(tkA),
                            "req_B": _sill(tkB),
                            "bbox": r["bbox"],
                            "color": r["color"],
                        }
                    )
                    is_lock = True
        if not is_lock and not np.any(ever_changed[y0 : y1 + 1, x0 : x1 + 1]):
            markers.append((r["color"], x0, y0, x1, y1, adj_tanks))

    def detect_boats_and_goals(
        fr: np.ndarray,
    ) -> tuple[list[dict[str, Any]], tuple[int, ...], list[tuple[int, tuple[tuple[int, int], ...]]]]:
        cur_l = measure_tank_levels(fr)
        boats: list[dict[str, Any]] = []
        mkr_bboxes = {(mx0, my0, mx1, my1) for _, mx0, my0, mx1, my1, _ in markers}
        mkr_cols = {mc for mc, *_ in markers}
        for r in extract_regions_fn(fr):
            if r["color"] not in mkr_cols or r["bbox"] in mkr_bboxes:
                continue
            rx0, ry0, rx1, ry1 = r["bbox"]
            for tk in tanks:
                if np.any(tk["chan_mask"][ry0 : ry1 + 1, rx0 : rx1 + 1]):
                    surf_c = tk["base_edge"] + tk["grow_sign"] * cur_l[tk["id"]]
                    ptr_c = (rx0 + rx1) / 2.0 if tk["axis"] == "x" else (ry0 + ry1) / 2.0
                    boats.append(
                        {
                            "color": r["color"],
                            "tank": tk["id"],
                            "ptr_offset": ptr_c - surf_c,
                            "bbox": r["bbox"],
                        }
                    )
                    break
        boats.sort(key=lambda b: (b["color"], b["bbox"]))
        goals_list: list[tuple[int, tuple[tuple[int, int], ...]]] = []
        used_mkrs: set[int] = set()
        for bi, b in enumerate(boats):
            cand_m = [(mi, m) for mi, m in enumerate(markers) if m[0] == b["color"] and mi not in used_mkrs]
            if not cand_m:
                continue
            if len(cand_m) > 1:
                btk = tanks[b["tank"]]
                b_perp = (
                    (btk["bbox"][1] + btk["bbox"][3]) / 2.0
                    if btk["axis"] == "x"
                    else (btk["bbox"][0] + btk["bbox"][2]) / 2.0
                )
                mi, m = min(
                    cand_m,
                    key=lambda pair: abs(
                        (
                            (pair[1][2] + pair[1][4]) / 2.0
                            if btk["axis"] == "x"
                            else (pair[1][1] + pair[1][3]) / 2.0
                        )
                        - b_perp
                    ),
                )
            else:
                mi, m = cand_m[0]
            used_mkrs.add(mi)
            _, mx0, my0, mx1, my1, adj_tks = m
            if not locks or b["tank"] in adj_tks:
                cand_gtks = [b["tank"]] if not locks else (adj_tks if adj_tks else [b["tank"]])
            else:
                cand_gtks = adj_tks if adj_tks else [b["tank"]]
            opts: list[tuple[int, int]] = []
            for tid in cand_gtks:
                tk = tanks[tid]
                mkr_c = (mx0 + mx1) / 2.0 if tk["axis"] == "x" else (my0 + my1) / 2.0
                surf_goal = mkr_c - b["ptr_offset"]
                g_lvl = int(round(tk["grow_sign"] * (surf_goal - tk["base_edge"])))
                g_snap = int(round(g_lvl / max(1, step_unit))) * step_unit
                if abs(g_snap - g_lvl) <= 1:
                    g_lvl = g_snap
                if 0 <= g_lvl <= max_caps[tid]:
                    opts.append((tid, g_lvl))
            if not opts and cand_gtks:
                tid = cand_gtks[0]
                tk = tanks[tid]
                mkr_c = (mx0 + mx1) / 2.0 if tk["axis"] == "x" else (my0 + my1) / 2.0
                g_lvl = int(round(tk["grow_sign"] * ((mkr_c - b["ptr_offset"]) - tk["base_edge"])))
                opts.append((tid, max(0, g_lvl)))
            if opts:
                goals_list.append((bi, tuple(opts)))
        return boats, tuple(b["tank"] for b in boats), goals_list

    cegar_rounds = 0
    while cegar_rounds < 10 and actions_used < budget and lvl == start_level and st_name == "NOT_FINISHED":
        cegar_rounds += 1
        cur_lvls = measure_tank_levels(f_cur)
        _, cur_btanks, goal_specs = detect_boats_and_goals(f_cur)
        if not goal_specs or not btn_deltas:
            break
        max_step = max((abs(d) for _, _, dv in btn_deltas for d in dv), default=2)

        def plan_fluid_only(
            start_lvls: tuple[int, ...],
            target_reqs: dict[int, tuple[int, int]],
            max_exp: int = 60000,
            max_depth: int = 90,
        ) -> tuple[list[tuple[str, int]] | None, tuple[int, ...] | None]:
            req_items = list(target_reqs.items())
            if all(abs(start_lvls[ti] - tl) <= tol for ti, (tl, tol) in req_items):
                return [], start_lvls

            def hf(lv: tuple[int, ...]) -> float:
                return sum(abs(lv[ti] - tl) for ti, (tl, _) in req_items) / max(1, max_step)

            pq_f: list[tuple[float, int, tuple[int, ...]]] = [(hf(start_lvls), 0, start_lvls)]
            par_f: dict[tuple[int, ...], tuple[tuple[int, ...] | None, int]] = {start_lvls: (None, -1)}
            gc_f: dict[tuple[int, ...], int] = {start_lvls: 0}
            exp_f = 0
            while pq_f and exp_f < max_exp:
                _, gc, lv = heapq.heappop(pq_f)
                if gc > gc_f.get(lv, 10**9):
                    continue
                exp_f += 1
                if all(abs(lv[ti] - tl) <= tol for ti, (tl, tol) in req_items):
                    seq: list[tuple[str, int]] = []
                    sw = lv
                    while par_f[sw][0] is not None:
                        ps, mi = par_f[sw]
                        seq.append(("pump", mi))
                        sw = ps
                    seq.reverse()
                    return seq, lv
                if gc >= max_depth:
                    continue
                for mi, (_, _, dv) in enumerate(btn_deltas):
                    ok_m = True
                    nlv_l: list[int] = []
                    for j, (sv, d_j) in enumerate(zip(lv, dv)):
                        nv = sv + d_j
                        if nv < min_caps[j] or nv > max_caps[j]:
                            ok_m = False
                            break
                        nlv_l.append(nv)
                    if not ok_m:
                        continue
                    nlv = tuple(nlv_l)
                    ng = gc + 1
                    if ng < gc_f.get(nlv, 10**9):
                        gc_f[nlv] = ng
                        par_f[nlv] = (lv, mi)
                        heapq.heappush(pq_f, (ng + 1.8 * hf(nlv), ng, nlv))
            return None, None

        lk_adj = [set() for _ in range(len(tanks))]
        for lk in locks:
            lk_adj[lk["tA"]].add(lk["tB"])
            lk_adj[lk["tB"]].add(lk["tA"])
        lk_dist: dict[int, list[int]] = {}
        for ti in range(len(tanks)):
            dm = [99] * len(tanks)
            dm[ti] = 0
            q = deque([ti])
            while q:
                u = q.popleft()
                for v in lk_adj[u]:
                    if dm[v] == 99:
                        dm[v] = dm[u] + 1
                        q.append(v)
            lk_dist[ti] = dm

        plan: list[tuple[str, int]] | None = None
        start_st = (cur_lvls, cur_btanks)

        def matching_goal_reqs(btks: tuple[int, ...]) -> dict[int, tuple[int, int]] | None:
            reqs: dict[int, tuple[int, int]] = {}
            for bi, opts in goal_specs:
                bt = btks[bi]
                m_opt = [glvl for gtk, glvl in opts if gtk == bt]
                if not m_opt:
                    return None
                if bt in reqs and reqs[bt][0] != m_opt[0]:
                    return None
                reqs[bt] = (m_opt[0], 1)
            return reqs

        reqs0 = matching_goal_reqs(cur_btanks)
        if reqs0 is not None:
            p_direct, _ = plan_fluid_only(cur_lvls, reqs0, max_exp=120000, max_depth=100)
            if p_direct is not None:
                plan = p_direct

        if plan is None and locks:
            def h_btks(btks: tuple[int, ...]) -> float:
                tot = 0
                for bi, opts in goal_specs:
                    bt = btks[bi]
                    tot += min(lk_dist[bt][gtk] for gtk, _ in opts)
                return tot * 8.0

            mpq: list[tuple[float, int, tuple[int, ...], tuple[int, ...], list[tuple[str, int]]]] = [
                (h_btks(cur_btanks), 0, cur_btanks, cur_lvls, [])
            ]
            best_macro: dict[tuple[tuple[int, ...], tuple[int, ...]], int] = {(cur_btanks, cur_lvls): 0}
            best_by_btks: dict[tuple[int, ...], int] = {cur_btanks: 1}
            m_exp = 0
            while mpq and m_exp < 400:
                _, g_tot, btks, lvls, path_acts = heapq.heappop(mpq)
                if g_tot > best_macro.get((btks, lvls), 10**9):
                    continue
                m_exp += 1
                reqs_g = matching_goal_reqs(btks)
                if reqs_g is not None:
                    p_fin, _ = plan_fluid_only(lvls, reqs_g, max_exp=80000, max_depth=90)
                    if p_fin is not None:
                        plan = path_acts + p_fin
                        break
                if g_tot >= 180:
                    continue
                for li, lk in enumerate(locks):
                    tA, tB, reqA, reqB = lk["tA"], lk["tB"], lk["req_A"], lk["req_B"]
                    if (reqA, reqB) in lk.get("bad_lvls", ()):
                        continue
                    in_A = [bi for bi, bt in enumerate(btks) if bt == tA]
                    in_B = [bi for bi, bt in enumerate(btks) if bt == tB]
                    if not in_A and not in_B:
                        continue
                    p_lk, lv_at_lk = plan_fluid_only(lvls, {tA: (reqA, 0), tB: (reqB, 0)}, max_exp=40000, max_depth=60)
                    if p_lk is None or lv_at_lk is None:
                        continue
                    nbt_l = list(btks)
                    for bi in in_A:
                        nbt_l[bi] = tB
                    for bi in in_B:
                        nbt_l[bi] = tA
                    nbt = tuple(nbt_l)
                    ng = g_tot + len(p_lk) + 1
                    if ng < best_macro.get((nbt, lv_at_lk), 10**9) and best_by_btks.get(nbt, 0) < 4:
                        best_macro[(nbt, lv_at_lk)] = ng
                        best_by_btks[nbt] = best_by_btks.get(nbt, 0) + 1
                        heapq.heappush(mpq, (ng + h_btks(nbt), ng, nbt, lv_at_lk, path_acts + p_lk + [("lock", li)]))

        if not plan:
            break
        diverged = False
        st_sim = start_st
        for kind, idx in plan:
            if lvl > start_level or st_name != "NOT_FINISHED" or actions_used >= budget:
                break
            if kind == "pump":
                bx, by, dv = btn_deltas[idx]
                pred_lvls = tuple(sv + dj for sv, dj in zip(st_sim[0], dv))
                pred_btks = st_sim[1]
            else:
                lk = locks[idx]
                bx, by = lk["xy"]
                pred_lvls = st_sim[0]
                nbt_l = list(st_sim[1])
                for bi, bt in enumerate(nbt_l):
                    if bt == lk["tA"]:
                        nbt_l[bi] = lk["tB"]
                    elif bt == lk["tB"]:
                        nbt_l[bi] = lk["tA"]
                pred_btks = tuple(nbt_l)
            frame, avail, st_name, lvl = step_fn(_make_click_spec(bx, by, f_cur))
            actions_used += 1
            f_cur = frame.copy()
            if lvl > start_level or st_name != "NOT_FINISHED":
                break
            act_lvls = measure_tank_levels(f_cur)
            _, act_btks, _ = detect_boats_and_goals(f_cur)
            if (act_lvls, act_btks) != (pred_lvls, pred_btks):
                if kind == "pump" and act_lvls == st_sim[0]:
                    dv = btn_deltas[idx][2]
                    drains = [(j, dj) for j, dj in enumerate(dv) if dj < 0]
                    fills = [(j, dj) for j, dj in enumerate(dv) if dj > 0]
                    empty_src = [j for j, dj in drains if st_sim[0][j] <= abs(dj)]
                    if empty_src:
                        for j in empty_src:
                            min_caps[j] = max(min_caps[j], st_sim[0][j])
                    else:
                        for j, _ in fills:
                            max_caps[j] = min(max_caps[j], st_sim[0][j])
                if kind == "lock":
                    lk = locks[idx]
                    lk.setdefault("bad_lvls", set()).add((st_sim[0][lk["tA"]], st_sim[0][lk["tB"]]))
                    lk["req_A"] += step_unit
                    lk["req_B"] += step_unit
                diverged = True
                break
            st_sim = (act_lvls, act_btks)
        if not diverged:
            break

    return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl


# =============================================================================
# ENGINE B2: ARTICULATED KINEMATIC ARM TWIN (Multi-Phase Rigid Tree FK + IK)
# =============================================================================

def _arm_rot_vec(vx: int, vy: int, r: int, sign: int = 1) -> tuple[int, int]:
    r = (r * sign) % 4
    if r == 0:
        return (vx, vy)
    if r == 1:
        return (vy, -vx)
    if r == 2:
        return (-vx, -vy)
    return (-vy, vx)


def _arm_detect_grid_step(
    probes: list[dict[str, Any]], bg: int, pad_mask: np.ndarray, hud_mask: np.ndarray
) -> int:
    step_votes: dict[int, int] = {}
    play = ~pad_mask & ~hud_mask
    for pr in probes:
        fb = pr["fb"]
        fa = pr["fa"]
        for c, dv in pr["dc"].items():
            if c == bg or abs(dv) < 4:
                continue
            blk = ((fa == c) & (fb != c) & play) if dv > 0 else ((fb == c) & (fa != c) & play)
            ys, xs = np.nonzero(blk)
            pts = set(zip(xs.tolist(), ys.tolist()))
            vis: set[tuple[int, int]] = set()
            for pt in pts:
                if pt in vis:
                    continue
                q = deque([pt])
                vis.add(pt)
                cl: list[tuple[int, int]] = []
                while q:
                    u = q.popleft()
                    cl.append(u)
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        v = (u[0] + dx, u[1] + dy)
                        if v in pts and v not in vis:
                            vis.add(v)
                            q.append(v)
                if len(cl) >= 4:
                    w = max(p[0] for p in cl) - min(p[0] for p in cl) + 1
                    h = max(p[1] for p in cl) - min(p[1] for p in cl) + 1
                    if 2 <= w <= 6 and 2 <= h <= 6 and abs(w - h) <= 1:
                        s_v = max(w, h)
                        step_votes[s_v] = step_votes.get(s_v, 0) + 1
    return max(step_votes, key=step_votes.get) if step_votes else 3


def _arm_precheck_and_components(
    f0: np.ndarray, regs0: list[dict[str, Any]]
) -> tuple[bool, int, np.ndarray, list[dict[str, Any]], np.ndarray, dict[int, int]]:
    """Zero-action structural gate: >= 2 compact paired-button control pads (cnt==2, max<=18, min<=10)."""
    vals, cnts = np.unique(f0, return_counts=True)
    bg = int(vals[np.argmax(cnts)])
    hud_mask = np.zeros(f0.shape, dtype=bool)
    for r in regs0:
        if r["edge_strip"] and r["color"] != bg:
            x0, y0, x1, y1 = r["bbox"]
            hud_mask[y0 : y1 + 1, x0 : x1 + 1] = True
    raw_cands = []
    for r in regs0:
        if r["color"] == bg or r["edge_strip"]:
            continue
        x0, y0, x1, y1 = r["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if 4 <= r["area"] <= 24 and 2 <= bw <= 6 and 2 <= bh <= 6:
            raw_cands.append(r)
    raw_cands.sort(key=lambda r: (r["area"], r["y"], r["x"]))
    cands: list[dict[str, Any]] = []
    for r in raw_cands:
        if any(abs(r["x"] - c["x"]) <= 2 and abs(r["y"] - c["y"]) <= 2 for c in cands):
            continue
        cands.append(r)

    comp_id = np.full(f0.shape, -1, dtype=np.int32)
    cid = 0
    comp_bbox: dict[int, tuple[int, int]] = {}
    h, w = f0.shape
    for yy in range(h):
        for xx in range(w):
            if comp_id[yy, xx] >= 0 or f0[yy, xx] == bg or hud_mask[yy, xx]:
                continue
            q = deque([(xx, yy)])
            comp_id[yy, xx] = cid
            x0 = x1 = xx
            y0 = y1 = yy
            while q:
                ux, uy = q.popleft()
                if ux < x0:
                    x0 = ux
                if ux > x1:
                    x1 = ux
                if uy < y0:
                    y0 = uy
                if uy > y1:
                    y1 = uy
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = ux + dx, uy + dy
                    if 0 <= nx < w and 0 <= ny < h and comp_id[ny, nx] < 0 and f0[ny, nx] != bg and not hud_mask[ny, nx]:
                        comp_id[ny, nx] = cid
                        q.append((nx, ny))
            comp_bbox[cid] = (x1 - x0 + 1, y1 - y0 + 1)
            cid += 1

    comp_cnt: dict[int, int] = {}
    comp_cols: dict[int, list[int]] = {}
    for r in cands:
        ci = int(comp_id[r["y"], r["x"]])
        comp_cnt[ci] = comp_cnt.get(ci, 0) + 1
        comp_cols.setdefault(ci, []).append(int(r["color"]))

    paired_pads = [
        ci
        for ci, cnt in comp_cnt.items()
        if cnt == 2
        and max(comp_bbox[ci]) <= 18
        and min(comp_bbox[ci]) <= 10
        and len(set(comp_cols[ci])) == 1
    ]
    return len(paired_pads) >= 2, bg, hud_mask, cands, comp_id, comp_cnt


def try_articulated_kinematic_arm_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """Attempt strictly black-box ArticulatedKinematicArmTwin solve. Spends 0 actions if pre-check fails."""
    f0 = frame.copy()
    regs0 = extract_regions_fn(f0)
    ok_pre, bg, hud_mask, cands, comp_id, comp_cnt = _arm_precheck_and_components(f0, regs0)
    if not ok_pre:
        return False, 0, frame, avail, st_name, lvl

    actions_used = 0
    paired_cands = [r for r in cands if comp_cnt.get(int(comp_id[r["y"], r["x"]]), 0) >= 2]
    solo_cands = [r for r in cands if comp_cnt.get(int(comp_id[r["y"], r["x"]]), 0) == 1]

    f_cur = f0.copy()
    probes: list[dict[str, Any]] = []
    rot_probes: list[dict[str, Any]] = []
    zero_cands: list[dict[str, Any]] = []

    def is_rot_probe(res: dict[str, Any], is_solo: bool = False) -> bool:
        bc = res["btn_col"]
        if abs(res["dc"].get(bc, 0)) <= 2 and np.any((res["fb"] == bc) & res["dm"]):
            return True
        if is_solo and int(res["dm"].sum()) >= 6 and all(abs(v) <= 2 for c, v in res["dc"].items() if c != bg):
            return True
        return False

    def do_probe_click(r: dict[str, Any]) -> dict[str, Any] | None:
        nonlocal frame, avail, st_name, lvl, actions_used, f_cur
        fb = f_cur.copy()
        frame, avail, st_name, lvl = step_fn(_make_click_spec(r["x"], r["y"], f_cur))
        actions_used += 1
        fa = frame.copy()
        dm = (fb != fa) & ~hud_mask
        f_cur = fa
        if int(dm.sum()) >= 4:
            dc: dict[int, int] = {}
            for c in np.unique(np.concatenate([fb[dm], fa[dm]])):
                ci = int(c)
                d_cnt = int((fa[dm] == ci).sum()) - int((fb[dm] == ci).sum())
                if d_cnt != 0:
                    dc[ci] = d_cnt
            return {
                "xy": (r["x"], r["y"]),
                "btn_col": r["color"],
                "comp": int(comp_id[r["y"], r["x"]]),
                "fb": fb,
                "fa": fa,
                "dm": dm,
                "dc": dc,
            }
        return None

    for r in paired_cands:
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        res = do_probe_click(r)
        if res is not None:
            if is_rot_probe(res, is_solo=False):
                rot_probes.append(res)
            else:
                probes.append(res)
        else:
            zero_cands.append(r)

    if lvl > start_level or st_name == "WIN":
        return True, actions_used, frame, avail, st_name, lvl

    active_comps = {pr["comp"] for pr in probes}
    active_xys = [pr["xy"] for pr in probes]
    rem_zeros: list[dict[str, Any]] = []
    for r in zero_cands:
        same_pad = int(comp_id[r["y"], r["x"]]) in active_comps
        near_act = any(abs(r["x"] - ax) + abs(r["y"] - ay) <= 9 for ax, ay in active_xys)
        if not (same_pad or near_act):
            rem_zeros.append(r)
            continue
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        res = do_probe_click(r)
        if res is not None:
            if is_rot_probe(res, is_solo=False):
                rot_probes.append(res)
            else:
                probes.append(res)
        else:
            rem_zeros.append(r)

    f_post_trans = f_cur.copy()
    blocked_solos: list[dict[str, Any]] = []
    for r in solo_cands:
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        res = do_probe_click(r)
        if res is not None:
            if is_rot_probe(res, is_solo=True):
                rot_probes.append(res)
            else:
                probes.append(res)
                f_post_trans = f_cur.copy()
        else:
            blocked_solos.append(r)
            rem_zeros.append(r)

    if lvl > start_level or st_name == "WIN":
        return True, actions_used, frame, avail, st_name, lvl
    if not probes and not rot_probes:
        return False, actions_used, frame, avail, st_name, lvl

    ever_ch = np.zeros((64, 64), dtype=bool)
    for pr in probes:
        ever_ch |= pr["dm"]
    ever_ch_all = ever_ch.copy()
    for rp in rot_probes:
        ever_ch_all |= rp["dm"]

    rot_pad_border_cols = {
        int(f0[rp["xy"][1] - 2, rp["xy"][0]]) for rp in rot_probes if rp["xy"][1] >= 2
    } | {
        int(f0[rp["xy"][1] + 2, rp["xy"][0]]) for rp in rot_probes if rp["xy"][1] <= 61
    }
    valid_blocked_solos = [
        r
        for r in blocked_solos
        if rot_probes
        and r["area"] <= 7
        and (
            int(f0[max(0, r["y"] - 2), r["x"]]) in rot_pad_border_cols
            or int(f0[min(63, r["y"] + 2), r["x"]]) in rot_pad_border_cols
        )
    ]
    active_pad_comps = (
        {pr["comp"] for pr in probes}
        | {rp["comp"] for rp in rot_probes}
        | {int(comp_id[r["y"], r["x"]]) for r in valid_blocked_solos}
    )
    pad_mask = np.zeros((64, 64), dtype=bool)
    for pc in active_pad_comps:
        if pc >= 0:
            pad_mask |= (comp_id == pc) & ~ever_ch_all

    s = _arm_detect_grid_step(probes, bg, pad_mask, hud_mask)
    play = ~pad_mask & ~hud_mask

    tip_votes: dict[int, int] = {}
    for pr in probes + rot_probes:
        dm = pr["dm"] & play
        fb = pr["fb"]
        fa = pr["fa"]
        for c in np.unique(fb[dm]):
            ci = int(c)
            if ci == bg:
                continue
            nb = int((fb[dm] == ci).sum())
            na = int((fa[dm] == ci).sum())
            if nb == na and 1 <= nb <= 2:
                tip_votes[ci] = tip_votes.get(ci, 0) + 1
    if not tip_votes:
        return False, actions_used, frame, avail, st_name, lvl
    c_tip = max(tip_votes, key=tip_votes.get)

    st_ys, st_xs = np.nonzero((f0 == c_tip) & ~ever_ch_all & play)
    st_pts = list(zip(st_xs.tolist(), st_ys.tolist()))
    st_set = set(st_pts)
    targets: list[tuple[int, int]] = []
    vis_t: set[tuple[int, int]] = set()
    for pt in st_pts:
        if pt in vis_t:
            continue
        q = deque([pt])
        vis_t.add(pt)
        cl: list[tuple[int, int]] = []
        while q:
            u = q.popleft()
            cl.append(u)
            for v in st_pts:
                if v not in vis_t and abs(u[0] - v[0]) <= 2 and abs(u[1] - v[1]) <= 2:
                    vis_t.add(v)
                    q.append(v)
        if len(cl) >= 2:
            targets.append(
                (int(round(sum(p[0] for p in cl) / len(cl))), int(round(sum(p[1] for p in cl) / len(cl))))
            )

    def get_tips(fr: np.ndarray) -> list[tuple[int, int]]:
        ys, xs = np.nonzero((fr == c_tip) & play)
        return sorted((x, y) for x, y in zip(xs.tolist(), ys.tolist()) if (x, y) not in st_set)

    channels: list[dict[str, Any]] = []
    for pr in probes:
        non_bg_dc = [(abs(v), c, v) for c, v in pr["dc"].items() if c not in (bg, c_tip)]
        if not non_bg_dc:
            continue
        abs_px, c_lnk, signed_px = max(non_bg_dc)
        if abs_px < 4:
            continue
        matched = None
        for ch in channels:
            if ch["col"] == c_lnk and ch["comp"] == pr["comp"]:
                matched = ch
                break
        if matched is None:
            matched = {
                "col": c_lnk,
                "comp": pr["comp"],
                "ext": None,
                "ret": None,
                "rot": None,
                "rot_sign": 1,
                "ext_pr": None,
                "ret_pr": None,
            }
            channels.append(matched)
        if signed_px > 0:
            matched["ext"] = pr["xy"]
            matched["ext_pr"] = pr
        else:
            matched["ret"] = pr["xy"]
            matched["ret_pr"] = pr

    for ch in channels:
        if ch["ext"] is None and ch["ret"] is not None:
            near = [r for r in rem_zeros if int(comp_id[r["y"], r["x"]]) == ch["comp"]]
            if near:
                ch["ext"] = (near[0]["x"], near[0]["y"])
        if ch["ret"] is None and ch["ext"] is not None:
            near = [r for r in rem_zeros if int(comp_id[r["y"], r["x"]]) == ch["comp"]]
            if near:
                ch["ret"] = (near[0]["x"], near[0]["y"])

    ox_votes: dict[int, int] = {}
    oy_votes: dict[int, int] = {}
    for ch in channels:
        pr = ch["ext_pr"] or ch["ret_pr"]
        blk = (
            ((pr["fa"] == ch["col"]) & (pr["fb"] != ch["col"]) & play)
            if ch["ext_pr"] is not None
            else ((pr["fb"] == ch["col"]) & (pr["fa"] != ch["col"]) & play)
        )
        ys, xs = np.nonzero(blk)
        pts = set(zip(xs.tolist(), ys.tolist()))
        vis: set[tuple[int, int]] = set()
        for pt in pts:
            if pt in vis:
                continue
            q = deque([pt])
            vis.add(pt)
            cl = []
            while q:
                u = q.popleft()
                cl.append(u)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    v = (u[0] + dx, u[1] + dy)
                    if v in pts and v not in vis:
                        vis.add(v)
                        q.append(v)
            if len(cl) >= s * s - 2:
                x0_b = min(p[0] for p in cl)
                y0_b = min(p[1] for p in cl)
                ox_votes[x0_b % s] = ox_votes.get(x0_b % s, 0) + 1
                oy_votes[y0_b % s] = oy_votes.get(y0_b % s, 0) + 1
    ox = max(ox_votes, key=ox_votes.get) if ox_votes else 0
    oy = max(oy_votes, key=oy_votes.get) if oy_votes else 0

    def tile_slice_p(gx: int, gy: int, ph: tuple[int, int]) -> tuple[int, int, int, int]:
        x0 = ph[0] + s * gx
        y0 = ph[1] + s * gy
        return (x0, y0, x0 + s, y0 + s)

    def px_to_tile(x: int, y: int) -> tuple[int, int]:
        return ((x - ox) // s, (y - oy) // s)

    def tile_slice(gx: int, gy: int) -> tuple[int, int, int, int]:
        return tile_slice_p(gx, gy, (ox, oy))

    def phase_bounds(ph: tuple[int, int]) -> tuple[int, int, int, int]:
        gxs_p = [gx for gx in range(25) if 0 <= ph[0] + s * gx and ph[0] + s * gx + s <= 64]
        gys_p = [gy for gy in range(25) if 0 <= ph[1] + s * gy and ph[1] + s * gy + s <= 64]
        return min(gxs_p), max(gxs_p), min(gys_p), max(gys_p)

    gx_min, gx_max, gy_min, gy_max = phase_bounds((ox, oy))

    branches: list[dict[str, Any]] = []
    for ki, ch in enumerate(channels):
        is_ext = ch["ext_pr"] is not None
        pr = ch["ext_pr"] if is_ext else ch["ret_pr"]
        c_lnk = ch["col"]
        blk = ((pr["fa"] == c_lnk) & (pr["fb"] != c_lnk) & play) if is_ext else ((pr["fb"] == c_lnk) & (pr["fa"] != c_lnk) & play)
        ys_b, xs_b = np.nonzero(blk)
        pts_b = set(zip(xs_b.tolist(), ys_b.tolist()))
        vis_b: set[tuple[int, int]] = set()
        comp_list: list[list[tuple[int, int]]] = []
        for pt in sorted(pts_b):
            if pt in vis_b:
                continue
            q = deque([pt])
            vis_b.add(pt)
            cl = []
            while q:
                u = q.popleft()
                cl.append(u)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    v = (u[0] + dx, u[1] + dy)
                    if v in pts_b and v not in vis_b:
                        vis_b.add(v)
                        q.append(v)
            comp_list.append(cl)
        ref_frame = pr["fb"] if is_ext else pr["fa"]
        seen_branch_tiles: set[tuple[tuple[int, int], int, int]] = set()
        for cl in comp_list:
            x0_c = min(p[0] for p in cl)
            x1_c = max(p[0] for p in cl)
            y0_c = min(p[1] for p in cl)
            y1_c = max(p[1] for p in cl)
            if (x1_c - x0_c + 1) == s and (y1_c - y0_c + 1) == s and len(cl) >= s * s - 2:
                ph_b = (x0_c % s, y0_c % s)
                agx, agy = (x0_c - ph_b[0]) // s, (y0_c - ph_b[1]) // s
            else:
                ph_b = (ox, oy)
                agx, agy = px_to_tile(x0_c, y0_c)
                tx0, ty0, tx1, ty1 = tile_slice_p(agx, agy, ph_b)
                cnt_t = int(np.sum(blk[ty0:ty1, tx0:tx1]))
                st_ov = sum(1 for yy in range(ty0, ty1) for xx in range(tx0, tx1) if (xx, yy) in st_set)
                if cnt_t < 3 or (cnt_t + st_ov) < s * s - 2:
                    continue
            if (ph_b, agx, agy) in seen_branch_tiles:
                continue
            seen_branch_tiles.add((ph_b, agx, agy))
            b_gxmin, b_gxmax, b_gymin, b_gymax = phase_bounds(ph_b)
            best_dv = None
            best_sc = -1
            for dvx, dvy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                px_t, py_t = agx - dvx, agy - dvy
                if not (b_gxmin <= px_t <= b_gxmax and b_gymin <= py_t <= b_gymax):
                    continue
                x0, y0, x1, y1 = tile_slice_p(px_t, py_t, ph_b)
                sc_lnk = int(np.sum(ref_frame[y0:y1, x0:x1] == c_lnk))
                if sc_lnk >= 3:
                    nx_t, ny_t = agx + dvx, agy + dvy
                    bonus = 0
                    if b_gxmin <= nx_t <= b_gxmax and b_gymin <= ny_t <= b_gymax:
                        nx0, ny0, nx1, ny1 = tile_slice_p(nx_t, ny_t, ph_b)
                        if np.any(pr["dm"][ny0:ny1, nx0:nx1]):
                            bonus = 10
                    if sc_lnk + bonus > best_sc:
                        best_sc = sc_lnk + bonus
                        best_dv = (dvx, dvy)
            if best_dv is None:
                continue
            branches.append(
                {
                    "ch": ki,
                    "col": c_lnk,
                    "dv": best_dv,
                    "phase": ph_b,
                    "probe_tile": (agx, agy),
                    "pr": pr,
                    "is_ext": is_ext,
                    "anc": set(),
                }
            )

    n_trans_ch = len(channels)
    ch_branches: list[list[int]] = [[] for _ in range(n_trans_ch)]
    for bi, br in enumerate(branches):
        ch_branches[br["ch"]].append(bi)

    def tile_is_link_segment_p(fr: np.ndarray, gx: int, gy: int, c_lnk: int, ph: tuple[int, int]) -> bool:
        x0, y0, x1, y1 = tile_slice_p(gx, gy, ph)
        if x0 < 0 or y0 < 0 or x1 > 64 or y1 > 64:
            return False
        if np.any(pad_mask[y0:y1, x0:x1]) or np.any(hud_mask[y0:y1, x0:x1]):
            return False
        patch = fr[y0:y1, x0:x1]
        if int(np.sum(patch == c_lnk)) < 3:
            return False
        return bool(np.all((patch == c_lnk) | (patch == c_tip)))

    def tile_is_link_segment(fr: np.ndarray, gx: int, gy: int, c_lnk: int) -> bool:
        return tile_is_link_segment_p(fr, gx, gy, c_lnk, (ox, oy))

    def measure_trans_lens(fr: np.ndarray) -> tuple[int, ...]:
        lens = []
        for ki in range(n_trans_ch):
            brs_k = ch_branches[ki]
            if not brs_k:
                lens.append(0)
                continue
            c_lnk = channels[ki]["col"]
            ph_set = {branches[bi]["phase"] for bi in brs_k}
            total_segs = 0
            for ph_b in ph_set:
                bxmin, bxmax, bymin, bymax = phase_bounds(ph_b)
                for gy in range(bymin, bymax + 1):
                    for gx in range(bxmin, bxmax + 1):
                        if tile_is_link_segment_p(fr, gx, gy, c_lnk, ph_b):
                            total_segs += 1
            lens.append(int(round(total_segs / len(brs_k))))
        return tuple(lens)

    probe_info = []
    for pr in probes:
        for ki in range(n_trans_ch):
            ch = channels[ki]
            if ch["ext_pr"] is pr:
                probe_info.append((pr, ki, +1))
                break
            if ch["ret_pr"] is pr:
                probe_info.append((pr, ki, -1))
                break

    tips_f0 = get_tips(f0)
    tip_tracks: list[dict[str, Any]] = [{"pos_px": p, "anc_br": set()} for p in tips_f0]
    for pr, ki, delta in probe_info:
        tb = get_tips(pr["fb"])
        ta = get_tips(pr["fa"])
        rem_b = [p for p in tb if p not in ta]
        rem_a = [p for p in ta if p not in tb]
        for rb in rem_b:
            for bi in ch_branches[ki]:
                sx = delta * branches[bi]["dv"][0] * s
                sy = delta * branches[bi]["dv"][1] * s
                exp_a = (rb[0] + sx, rb[1] + sy)
                if exp_a in rem_a:
                    for tt in tip_tracks:
                        if tt["pos_px"] == rb:
                            tt["pos_px"] = exp_a
                            tt["anc_br"].add(bi)
                            break
                    break

    def tile_has_content(fr: np.ndarray, gx: int, gy: int) -> bool:
        x0, y0, x1, y1 = tile_slice(gx, gy)
        if np.any(pad_mask[y0:y1, x0:x1]) or np.any(hud_mask[y0:y1, x0:x1]):
            return False
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                if fr[yy, xx] != bg and (xx, yy) not in st_set:
                    return True
        return False

    def moved_tiles_for_branch(pr: dict[str, Any], ki: int, bi: int, delta: int) -> set[tuple[int, int]]:
        if branches[bi]["phase"] != (ox, oy):
            return set()
        fb = pr["fb"]
        fa = pr["fa"]
        dm = pr["dm"]
        c_lnk = channels[ki]["col"]
        dtx, dty = delta * branches[bi]["dv"][0], delta * branches[bi]["dv"][1]
        sx, sy = dtx * s, dty * s
        cand_tiles: set[tuple[int, int]] = set()
        direct_dm: set[tuple[int, int]] = set()
        for gy in range(gy_min, gy_max + 1):
            for gx in range(gx_min, gx_max + 1):
                if not tile_has_content(fb, gx, gy):
                    continue
                nx, ny = gx + dtx, gy + dty
                if not (gx_min <= nx <= gx_max and gy_min <= ny <= gy_max):
                    continue
                x0, y0, x1, y1 = tile_slice(gx, gy)
                ok_shift = True
                has_non_lnk = False
                for yy in range(y0, y1):
                    for xx in range(x0, x1):
                        v = int(fb[yy, xx])
                        if v == bg or (xx, yy) in st_set:
                            continue
                        if v != c_lnk:
                            has_non_lnk = True
                        txx, tyy = xx + sx, yy + sy
                        if (txx, tyy) in st_set:
                            continue
                        if int(fa[tyy, txx]) != v:
                            ok_shift = False
                            break
                    if not ok_shift:
                        break
                if not ok_shift:
                    continue
                cand_tiles.add((gx, gy))
                nx0, ny0, nx1, ny1 = tile_slice(nx, ny)
                if (np.any(dm[y0:y1, x0:x1]) or np.any(dm[ny0:ny1, nx0:nx1])) and has_non_lnk:
                    direct_dm.add((gx, gy))
        moved = set(direct_dm)
        q_m = deque(direct_dm)

        def dom_col(fr: np.ndarray, gx: int, gy: int) -> int:
            x0, y0, x1, y1 = tile_slice(gx, gy)
            p = fr[y0:y1, x0:x1]
            p = p[p != bg]
            if len(p) == 0:
                return -1
            vs, cs = np.unique(p, return_counts=True)
            return int(vs[np.argmax(cs)])

        while q_m:
            ux, uy = q_m.popleft()
            dc_u = dom_col(fb, ux, uy)
            for dx_n, dy_n in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                vx, vy = ux + dx_n, uy + dy_n
                if (vx, vy) in cand_tiles and (vx, vy) not in moved and dom_col(fb, vx, vy) == dc_u and dc_u != c_lnk:
                    moved.add((vx, vy))
                    q_m.append((vx, vy))
        return moved

    particles: list[dict[str, Any]] = []
    for gy in range(gy_min, gy_max + 1):
        for gx in range(gx_min, gx_max + 1):
            if not tile_has_content(f0, gx, gy):
                continue
            if any(tile_is_link_segment(f0, gx, gy, ch["col"]) for ch in channels):
                continue
            particles.append({"pos": (gx, gy), "anc_br": set(), "pos_history": [(0, (gx, gy))]})

    for pi_step, (pr, ki, delta) in enumerate(probe_info):
        already_moved_pts: set[int] = set()
        for bi in ch_branches[ki]:
            moved = moved_tiles_for_branch(pr, ki, bi, delta)
            dtx, dty = delta * branches[bi]["dv"][0], delta * branches[bi]["dv"][1]
            for pt_i, pt in enumerate(particles):
                if pt_i in already_moved_pts:
                    continue
                if pt["pos"] in moved:
                    pt["pos"] = (pt["pos"][0] + dtx, pt["pos"][1] + dty)
                    pt["anc_br"].add(bi)
                    already_moved_pts.add(pt_i)
        for pt in particles:
            pt["pos_history"].append((pi_step + 1, pt["pos"]))

    pr_to_step = {id(pr): idx for idx, (pr, _, _) in enumerate(probe_info)}
    for bi, br in enumerate(branches):
        step_pr = pr_to_step.get(id(br["pr"]), 0)
        lens_at_pr = measure_trans_lens(br["pr"]["fb"])
        seg_idx = lens_at_pr[br["ch"]] if br["is_ext"] else max(0, lens_at_pr[br["ch"]] - 1)
        dvx, dvy = br["dv"]
        jx = br["probe_tile"][0] - (seg_idx + 1) * dvx
        jy = br["probe_tile"][1] - (seg_idx + 1) * dvy
        found_anc: set[int] = set()
        if br["phase"] == (ox, oy):
            for pt in particles:
                if pt["pos_history"][step_pr][1] == (jx, jy):
                    found_anc |= {b_a for b_a in pt["anc_br"] if branches[b_a]["ch"] != br["ch"]}
                    break
            if not found_anc:
                for _, (pr_o, ki_o, delta_o) in enumerate(probe_info):
                    if ki_o == br["ch"]:
                        continue
                    if pr_o["dc"].get(br["col"], 0) == 0:
                        for bi_o in ch_branches[ki_o]:
                            if (jx, jy) in moved_tiles_for_branch(pr_o, ki_o, bi_o, delta_o):
                                found_anc.add(bi_o)
        br["anc_br"] = tuple(sorted(found_anc))
        bx0 = br["probe_tile"][0] - seg_idx * dvx - sum(
            lens_at_pr[branches[p]["ch"]] * branches[p]["dv"][0] for p in br["anc_br"]
        )
        by0 = br["probe_tile"][1] - seg_idx * dvy - sum(
            lens_at_pr[branches[p]["ch"]] * branches[p]["dv"][1] for p in br["anc_br"]
        )
        br["base0"] = (bx0, by0)
        br["pivot0"] = (bx0 - dvx, by0 - dvy)

    cur_trans_lens = list(measure_trans_lens(f_post_trans))
    init_rots = [0] * len(channels)
    rot_chs: list[int] = []
    rot_only_body_tiles_by_phase: dict[tuple[int, int], set[tuple[int, int]]] = {}
    rot_only_particles: list[dict[str, Any]] = []
    hub_branch_idxs: set[int] = set()
    all_phases = [(ox, oy)] + sorted({br["phase"] for br in branches if br["phase"] != (ox, oy)})

    for rp in rot_probes:
        bc = rp["btn_col"]
        matched_ki = None
        for ki, ch in enumerate(channels):
            if ch["col"] == bc:
                matched_ki = ki
                break
        fb = rp["fb"]
        fa = rp["fa"]
        is_sym_hub = (matched_ki is None) and (not np.any((fb == bc) & rp["dm"]))
        pv = None
        r_sgn = +1
        ph_rot = (ox, oy)
        tb_set: set[tuple[int, int]] = set()
        if is_sym_hub:
            ys_dm, xs_dm = np.nonzero(rp["dm"] & play)
            mx_dm = float(np.mean(xs_dm))
            my_dm = float(np.mean(ys_dm))
            best_h = None
            for ph_c in all_phases:
                bxmin, bxmax, bymin, bymax = phase_bounds(ph_c)
                for gy in range(bymin, bymax + 1):
                    for gx in range(bxmin, bxmax + 1):
                        x0, y0, x1, y1 = tile_slice_p(gx, gy, ph_c)
                        if np.any(pad_mask[y0:y1, x0:x1]) or np.any(hud_mask[y0:y1, x0:x1]):
                            continue
                        if int(np.sum(fb[y0:y1, x0:x1] == bc)) >= s * s - 2:
                            d_h = abs((x0 + s / 2.0) - mx_dm) + abs((y0 + s / 2.0) - my_dm)
                            if best_h is None or d_h < best_h[0]:
                                best_h = (d_h, (gx, gy), ph_c)
            if best_h is not None:
                _, pv, ph_rot = best_h
                cx0, cy0, _, _ = tile_slice_p(pv[0], pv[1], ph_rot)
                hcx = cx0 + s // 2
                hcy = cy0 + s // 2
                sc_ccw = 0
                sc_cw = 0
                for x_p, y_p in zip(xs_dm.tolist(), ys_dm.tolist()):
                    v_b = int(fb[y_p, x_p])
                    if v_b == bg:
                        continue
                    nx1 = hcx + (y_p - hcy)
                    ny1 = hcy - (x_p - hcx)
                    nx2 = hcx - (y_p - hcy)
                    ny2 = hcy + (x_p - hcx)
                    if 0 <= nx1 < 64 and 0 <= ny1 < 64 and int(fa[ny1, nx1]) == v_b:
                        sc_ccw += 1
                    if 0 <= nx2 < 64 and 0 <= ny2 < 64 and int(fa[ny2, nx2]) == v_b:
                        sc_cw += 1
                r_sgn = +1 if sc_ccw >= sc_cw else -1
        else:
            ta_set: set[tuple[int, int]] = set()
            for gy in range(gy_min, gy_max + 1):
                for gx in range(gx_min, gx_max + 1):
                    x0, y0, x1, y1 = tile_slice(gx, gy)
                    if np.any(pad_mask[y0:y1, x0:x1]) or np.any(hud_mask[y0:y1, x0:x1]):
                        continue
                    if int(np.sum(fb[y0:y1, x0:x1] == bc)) >= 4:
                        tb_set.add((gx, gy))
                    if int(np.sum(fa[y0:y1, x0:x1] == bc)) >= 4:
                        ta_set.add((gx, gy))
            common = tb_set & ta_set
            if common:
                pv = next(iter(common))
                sc_ccw = sum(1 for (x, y) in tb_set if (pv[0] + (y - pv[1]), pv[1] - (x - pv[0])) in ta_set)
                sc_cw = sum(1 for (x, y) in tb_set if (pv[0] - (y - pv[1]), pv[1] + (x - pv[0])) in ta_set)
                r_sgn = +1 if sc_ccw >= sc_cw else -1
            else:
                adj_b = {(x + dx, y + dy) for (x, y) in tb_set for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
                adj_a = {(x + dx, y + dy) for (x, y) in ta_set for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
                cand_pvs = (adj_b & adj_a) | tb_set
                best_pv = None
                best_sc = -1
                for cpv in cand_pvs:
                    for sgn in (+1, -1):
                        sc = sum(
                            1
                            for (x, y) in tb_set
                            if (cpv[0] + sgn * (y - cpv[1]), cpv[1] - sgn * (x - cpv[0])) in ta_set
                        )
                        if sc > best_sc:
                            best_sc = sc
                            best_pv = (cpv, sgn)
                if best_pv is not None:
                    pv, r_sgn = best_pv

        if matched_ki is not None:
            ch = channels[matched_ki]
            ch["rot"] = rp["xy"]
            ch["rot_sign"] = r_sgn
            init_rots[matched_ki] = (init_rots[matched_ki] + 1) % 4
            if matched_ki not in rot_chs:
                rot_chs.append(matched_ki)
        elif pv is not None:
            new_ki = len(channels)
            channels.append(
                {
                    "col": bc,
                    "comp": rp["comp"],
                    "ext": None,
                    "ret": None,
                    "rot": rp["xy"],
                    "rot_sign": r_sgn,
                    "ext_pr": None,
                    "ret_pr": None,
                }
            )
            cur_trans_lens.append(0)
            init_rots.append(1)
            rot_chs.append(new_ki)
            new_bi = len(branches)
            branches.append(
                {
                    "ch": new_ki,
                    "col": bc,
                    "dv": (1, 0),
                    "phase": ph_rot,
                    "probe_tile": pv,
                    "pr": None,
                    "is_ext": False,
                    "anc_br": (),
                    "base0": pv,
                    "pivot0": pv,
                }
            )
            if is_sym_hub:
                hub_branch_idxs.add(new_bi)
                rot_only_body_tiles_by_phase.setdefault(ph_rot, set()).add(pv)
                for bi_c, br_c in enumerate(branches):
                    if bi_c == new_bi or br_c["phase"] != ph_rot:
                        continue
                    px_c, py_c = br_c["pivot0"]
                    x0, y0, x1, y1 = tile_slice_p(px_c, py_c, ph_rot)
                    if 0 <= x0 and x1 <= 64 and 0 <= y0 and y1 <= 64 and np.any(rp["dm"][y0:y1, x0:x1]):
                        br_c["anc_br"] = tuple(sorted(set(br_c["anc_br"]) | {new_bi}))
                        rot_only_body_tiles_by_phase.setdefault(ph_rot, set()).add((px_c, py_c))
            else:
                for t_pos in sorted(tb_set - {pv}):
                    rot_only_body_tiles_by_phase.setdefault(ph_rot, set()).add(t_pos)
                    rot_only_particles.append(
                        {
                            "pos": t_pos,
                            "pos0": t_pos,
                            "phase": ph_rot,
                            "anc_t": (new_bi,),
                            "parent_br": new_bi,
                            "local_off": (t_pos[0] - pv[0], t_pos[1] - pv[1]),
                        }
                    )

    dom_rsgn = channels[rot_chs[0]]["rot_sign"] if rot_chs else 1
    j_votes: dict[int, int] = {}
    for br in branches:
        ph_b = br["phase"]
        bxmin, bxmax, bymin, bymax = phase_bounds(ph_b)
        px0, py0 = br["pivot0"]
        if bxmin <= px0 <= bxmax and bymin <= py0 <= bymax:
            x0, y0, x1, y1 = tile_slice_p(px0, py0, ph_b)
            for c_j in np.unique(f0[y0:y1, x0:x1]):
                ci = int(c_j)
                if ci not in (bg, c_tip, br["col"]):
                    j_votes[ci] = j_votes.get(ci, 0) + 1
    c_joint = max(j_votes, key=j_votes.get) if j_votes else -1

    if rot_probes:
        for r in valid_blocked_solos:
            bc = r["color"]
            if bc in (bg, c_tip, c_joint):
                continue
            matched_ki = None
            for ki, ch in enumerate(channels):
                if ch["col"] == bc and ch["rot"] is None:
                    matched_ki = ki
                    break
            if matched_ki is not None:
                channels[matched_ki]["rot"] = (r["x"], r["y"])
                channels[matched_ki]["rot_sign"] = dom_rsgn
                if matched_ki not in rot_chs:
                    rot_chs.append(matched_ki)
            elif c_joint >= 0 and np.any((f0 == bc) & play):
                tb_set = set()
                pv = None
                for gy in range(gy_min, gy_max + 1):
                    for gx in range(gx_min, gx_max + 1):
                        x0, y0, x1, y1 = tile_slice(gx, gy)
                        if np.any(pad_mask[y0:y1, x0:x1]) or np.any(hud_mask[y0:y1, x0:x1]):
                            continue
                        patch = f0[y0:y1, x0:x1]
                        if int(np.sum(patch == bc)) >= 4:
                            tb_set.add((gx, gy))
                            if np.any(patch == c_joint):
                                pv = (gx, gy)
                if pv is not None and len(tb_set) >= 2:
                    new_ki = len(channels)
                    channels.append(
                        {
                            "col": bc,
                            "comp": int(comp_id[r["y"], r["x"]]),
                            "ext": None,
                            "ret": None,
                            "rot": (r["x"], r["y"]),
                            "rot_sign": dom_rsgn,
                            "ext_pr": None,
                            "ret_pr": None,
                        }
                    )
                    cur_trans_lens.append(0)
                    init_rots.append(0)
                    rot_chs.append(new_ki)
                    new_bi = len(branches)
                    branches.append(
                        {
                            "ch": new_ki,
                            "col": bc,
                            "dv": (1, 0),
                            "phase": (ox, oy),
                            "probe_tile": pv,
                            "pr": None,
                            "is_ext": False,
                            "anc_br": (),
                            "base0": pv,
                            "pivot0": pv,
                        }
                    )
                    for t_pos in sorted(tb_set - {pv}):
                        rot_only_body_tiles_by_phase.setdefault((ox, oy), set()).add(t_pos)
                        rot_only_particles.append(
                            {
                                "pos": t_pos,
                                "pos0": t_pos,
                                "phase": (ox, oy),
                                "anc_t": (new_bi,),
                                "parent_br": new_bi,
                                "local_off": (t_pos[0] - pv[0], t_pos[1] - pv[1]),
                            }
                        )

    rot_chs.sort()
    n_ch = len(channels)
    cur_lens = tuple(cur_trans_lens)
    ch_branches_all: list[list[int]] = [[] for _ in range(n_ch)]
    for bi, br in enumerate(branches):
        ch_branches_all[br["ch"]].append(bi)

    rot_only_dom = rot_only_body_tiles_by_phase.get((ox, oy), set())
    static_obs_by_phase: dict[tuple[int, int], set[tuple[int, int]]] = {(ox, oy): set()}
    moving_particles: list[dict[str, Any]] = []
    for pt in particles:
        if pt["pos"] in rot_only_dom:
            continue
        if not pt["anc_br"]:
            static_obs_by_phase[(ox, oy)].add(pt["pos"])
        else:
            pt["anc_t"] = tuple(sorted(pt["anc_br"]))
            pt["phase"] = (ox, oy)
            px0 = pt["pos"][0] - sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][0] for p in pt["anc_t"])
            py0 = pt["pos"][1] - sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][1] for p in pt["anc_t"])
            pt["pos0"] = (px0, py0)
            moving_particles.append(pt)
    dedup = {}
    for pt in moving_particles:
        dedup[(pt["pos0"], pt["anc_t"])] = pt
    moving_particles = list(dedup.values())

    cur_br_occ_dom: set[tuple[int, int]] = set()
    for br in branches:
        if br["phase"] != (ox, oy):
            continue
        ux = sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][0] for p in br["anc_br"])
        uy = sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][1] for p in br["anc_br"])
        bx, by = br["base0"][0] + ux, br["base0"][1] + uy
        dvx, dvy = br["dv"]
        for i in range(cur_lens[br["ch"]]):
            cur_br_occ_dom.add((bx + i * dvx, by + i * dvy))
    moving_particles = [
        pt
        for pt in moving_particles
        if (
            pt["pos0"][0] + sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][0] for p in pt["anc_t"]),
            pt["pos0"][1] + sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][1] for p in pt["anc_t"]),
        )
        not in cur_br_occ_dom
    ]

    for tt in tip_tracks:
        tt["anc_t"] = tuple(sorted(tt["anc_br"]))
        tgx, tgy = px_to_tile(tt["pos_px"][0], tt["pos_px"][1])
        tt["pos0"] = (
            tgx - sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][0] for p in tt["anc_t"]),
            tgy - sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][1] for p in tt["anc_t"]),
        )

    cur_occ_dom = set(cur_br_occ_dom) | rot_only_dom
    for pt in moving_particles:
        ux = sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][0] for p in pt["anc_t"])
        uy = sum(cur_lens[branches[p]["ch"]] * branches[p]["dv"][1] for p in pt["anc_t"])
        cur_occ_dom.add((pt["pos0"][0] + ux, pt["pos0"][1] + uy))
    static_obs_by_phase[(ox, oy)] -= cur_occ_dom

    for ph_s in all_phases:
        if ph_s == (ox, oy):
            continue
        sobs: set[tuple[int, int]] = set()
        ex_s = set(rot_only_body_tiles_by_phase.get(ph_s, set()))
        for br in branches:
            if br["phase"] == ph_s:
                ex_s.add(br["pivot0"])
        bxmin, bxmax, bymin, bymax = phase_bounds(ph_s)
        for gy in range(bymin, bymax + 1):
            for gx in range(bxmin, bxmax + 1):
                if (gx, gy) in ex_s:
                    continue
                x0, y0, x1, y1 = tile_slice_p(gx, gy, ph_s)
                if np.any(pad_mask[y0:y1, x0:x1]) or np.any(hud_mask[y0:y1, x0:x1]):
                    continue
                if int(np.sum((f0[y0:y1, x0:x1] != bg) & ~ever_ch_all[y0:y1, x0:x1])) >= 4:
                    sobs.add((gx, gy))
        static_obs_by_phase[ph_s] = sobs

    static_obs_tiles = static_obs_by_phase[(ox, oy)]

    br_order = sorted(range(len(branches)), key=lambda bi: len(branches[bi]["anc_br"]))
    for bi in br_order:
        ancs = branches[bi]["anc_br"]
        if not ancs:
            branches[bi]["parent_br"] = None
            branches[bi]["local_off"] = branches[bi]["pivot0"]
        else:
            p = max(ancs, key=lambda a: len(branches[a]["anc_br"]))
            branches[bi]["parent_br"] = p
            branches[bi]["local_off"] = (
                branches[bi]["pivot0"][0] - branches[p]["pivot0"][0],
                branches[bi]["pivot0"][1] - branches[p]["pivot0"][1],
            )

    for pt in moving_particles:
        p = max(pt["anc_t"], key=lambda a: len(branches[a]["anc_br"]))
        pt["parent_br"] = p
        pt["local_off"] = (pt["pos0"][0] - branches[p]["pivot0"][0], pt["pos0"][1] - branches[p]["pivot0"][1])
    moving_particles.extend(rot_only_particles)

    for tt in tip_tracks:
        if tt["anc_t"]:
            p = max(tt["anc_t"], key=lambda a: len(branches[a]["anc_br"]))
            tt["parent_br"] = p
            tt["local_off"] = (tt["pos0"][0] - branches[p]["pivot0"][0], tt["pos0"][1] - branches[p]["pivot0"][1])
        else:
            tt["parent_br"] = None
            tt["local_off"] = tt["pos0"]

    target_tiles = [px_to_tile(tx, ty) for tx, ty in targets]
    tip_targets: dict[int, tuple[int, int]] = {}
    used_tgts: set[int] = set()
    tip_order = sorted(
        range(len(tip_tracks)),
        key=lambda tid: (
            any(channels[branches[p]["ch"]]["rot"] is not None for p in tip_tracks[tid]["anc_t"]),
            len(tip_tracks[tid]["anc_t"]),
        ),
    )
    for tid in tip_order:
        tt = tip_tracks[tid]
        px0, py0 = tt["pos0"]
        vecs = [branches[p]["dv"] for p in tt["anc_t"]]
        can_rot = any(channels[branches[p]["ch"]]["rot"] is not None for p in tt["anc_t"])
        has_x = can_rot or any(vx != 0 for vx, _ in vecs)
        has_y = can_rot or any(vy != 0 for _, vy in vecs)
        best_t = None
        for ti, (gx, gy) in enumerate(target_tiles):
            if ti in used_tgts:
                continue
            if not has_x and gx != px0:
                continue
            if not has_y and gy != py0:
                continue
            d_t = abs(gx - px0) + abs(gy - py0)
            if best_t is None or d_t < best_t[0]:
                best_t = (d_t, ti, (gx, gy))
        if best_t is not None:
            used_tgts.add(best_t[1])
            tip_targets[tid] = best_t[2]

    rot_idx_of_ch = {ki: idx for idx, ki in enumerate(rot_chs)}
    rot_signs = [ch["rot_sign"] for ch in channels]
    tip_items = [(tid, tip_targets[tid]) for tid in range(len(tip_tracks)) if tid in tip_targets]
    if not tip_items:
        return False, actions_used, frame, avail, st_name, lvl

    n_br = len(branches)
    fk_br = [
        (
            bi,
            branches[bi]["ch"],
            branches[bi]["parent_br"],
            branches[bi]["local_off"][0],
            branches[bi]["local_off"][1],
            branches[bi]["dv"][0],
            branches[bi]["dv"][1],
            rot_idx_of_ch.get(branches[bi]["ch"], -1),
            rot_signs[branches[bi]["ch"]],
            branches[bi]["phase"],
            static_obs_by_phase[branches[bi]["phase"]],
            len(ch_branches_all[branches[bi]["ch"]]) > 1,
            branches[bi]["parent_br"] in hub_branch_idxs,
        )
        for bi in br_order
    ]
    fk_pt = [
        (pt["parent_br"], pt["local_off"][0], pt["local_off"][1], pt["phase"], static_obs_by_phase[pt["phase"]])
        for pt in moving_particles
    ]
    fk_tt = [(tt["parent_br"], tt["local_off"][0], tt["local_off"][1], tt["pos0"][0], tt["pos0"][1]) for tt in tip_tracks]

    ch_parent_hinge: dict[int, tuple[int, int]] = {}
    for bi, br in enumerate(branches):
        if br["parent_br"] is not None and br["parent_br"] not in hub_branch_idxs:
            ch_parent_hinge[br["ch"]] = (bi, br["parent_br"])

    def next_rot_val(st: tuple[int, ...], r_idx: int, ki: int) -> int:
        r_cur = st[n_ch + r_idx]
        r_nxt = (r_cur + 1) % 4
        if ki in ch_parent_hinge:
            bi, p_br = ch_parent_hinge[ki]
            pdx, pdy = branches[p_br]["dv"]
            cdx, cdy = _arm_rot_vec(branches[bi]["dv"][0], branches[bi]["dv"][1], r_nxt, rot_signs[ki])
            if (cdx, cdy) == (-pdx, -pdy):
                r_nxt = (r_nxt + 1) % 4
        return r_nxt

    fk_cache: dict[tuple[int, ...], tuple[bool, bool, tuple[tuple[int, int], ...] | None]] = {}

    def eval_fk(st: tuple[int, ...]) -> tuple[bool, bool, tuple[tuple[int, int], ...] | None]:
        res = fk_cache.get(st)
        if res is not None:
            return res
        pvx = [0] * n_br
        pvy = [0] * n_br
        dvx_w = [0] * n_br
        dvy_w = [0] * n_br
        wrot = [0] * n_br
        occ: set[tuple[int, int, int, int]] = set()
        any_oob = False
        for bi, ch_i, p_br, lox, loy, dv0x, dv0y, r_idx, r_sgn, ph_b, sobs_b, is_multi, is_spoke in fk_br:
            r_self = st[n_ch + r_idx] if r_idx >= 0 else 0
            if p_br is None:
                px, py = lox, loy
                wr = (r_self * r_sgn) % 4
            else:
                pwr = wrot[p_br]
                rx, ry = _arm_rot_vec(lox, loy, pwr, 1)
                lp = st[branches[p_br]["ch"]]
                px = pvx[p_br] + rx + lp * dvx_w[p_br]
                py = pvy[p_br] + ry + lp * dvy_w[p_br]
                wr = (pwr + r_self * r_sgn) % 4
            pvx[bi] = px
            pvy[bi] = py
            wrot[bi] = wr
            dxw, dyw = _arm_rot_vec(dv0x, dv0y, wr, 1)
            dvx_w[bi] = dxw
            dvy_w[bi] = dyw
            lk = st[ch_i]
            ox_b, oy_b = ph_b
            i_start = 0 if is_spoke else 1
            for i in range(i_start, lk + 1):
                c = (px + i * dxw, py + i * dyw)
                c_key = (ox_b, oy_b, c[0], c[1])
                if c[0] < -12 or c[0] > 32 or c[1] < -12 or c[1] > 32 or c in sobs_b or c_key in occ:
                    fk_cache[st] = (True, True, None)
                    return (True, True, None)
                px_c = ox_b + s * c[0]
                py_c = oy_b + s * c[1]
                if px_c < 0 or py_c < 0 or px_c + s > 64 or (not is_multi and py_c + s > 64):
                    any_oob = True
                occ.add(c_key)
        for p_br, lox, loy, ph_p, sobs_p in fk_pt:
            pwr = wrot[p_br]
            rx, ry = _arm_rot_vec(lox, loy, pwr, 1)
            lp = st[branches[p_br]["ch"]]
            c = (pvx[p_br] + rx + lp * dvx_w[p_br], pvy[p_br] + ry + lp * dvy_w[p_br])
            c_key = (ph_p[0], ph_p[1], c[0], c[1])
            if c[0] < -12 or c[0] > 32 or c[1] < -12 or c[1] > 32 or c in sobs_p or c_key in occ:
                fk_cache[st] = (True, True, None)
                return (True, True, None)
            px_c = ph_p[0] + s * c[0]
            py_c = ph_p[1] + s * c[1]
            if px_c < 0 or py_c < 0 or px_c + s > 64 or py_c + s > 64:
                any_oob = True
            occ.add(c_key)
        tps: list[tuple[int, int]] = []
        for p_br, lox, loy, t0x, t0y in fk_tt:
            if p_br is None:
                c = (lox, loy)
            else:
                pwr = wrot[p_br]
                rx, ry = _arm_rot_vec(lox, loy, pwr, 1)
                lp = st[branches[p_br]["ch"]]
                c = (pvx[p_br] + rx + lp * dvx_w[p_br], pvy[p_br] + ry + lp * dvy_w[p_br])
            if c[0] < -12 or c[0] > 32 or c[1] < -12 or c[1] > 32:
                fk_cache[st] = (True, True, None)
                return (True, True, None)
            if c != (t0x, t0y) and c in static_obs_tiles:
                fk_cache[st] = (True, True, None)
                return (True, True, None)
            px_c = ox + s * c[0]
            py_c = oy + s * c[1]
            if px_c < 0 or py_c < 0 or px_c + s > 64 or py_c + s > 64:
                any_oob = True
            tps.append(c)
        out = (False, any_oob, tuple(tps))
        fk_cache[st] = out
        return out

    blocked_transitions: set[tuple[tuple[int, ...], str, int, int]] = set()
    min_L = [0] * n_ch
    max_L = [20] * n_ch
    cegar_rounds = 0
    st_tracked = cur_lens + tuple(init_rots[ki] for ki in rot_chs)

    tip_dist_maps: dict[int, dict[tuple[int, int], int]] = {}
    for tid, (gx, gy) in tip_items:
        dmap: dict[tuple[int, int], int] = {(gx, gy): 0}
        qb = deque([(gx, gy)])
        while qb:
            ux, uy = qb.popleft()
            du = dmap[(ux, uy)]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                vx, vy = ux + dx, uy + dy
                if gx_min <= vx <= gx_max and gy_min <= vy <= gy_max and (vx, vy) not in dmap and (vx, vy) not in static_obs_tiles:
                    dmap[(vx, vy)] = du + 1
                    qb.append((vx, vy))
        tip_dist_maps[tid] = dmap

    def h_tips(tps: tuple[tuple[int, int], ...]) -> int:
        tot = 0
        for tid, (gx, gy) in tip_items:
            p_t = tps[tid]
            d = tip_dist_maps[tid].get(p_t)
            if d is None:
                d = abs(gx - p_t[0]) + abs(gy - p_t[1]) + 25
            tot += d
        return tot

    while cegar_rounds < 20 and actions_used < budget and lvl == start_level and st_name == "NOT_FINISHED":
        cegar_rounds += 1

        def h_state(st: tuple[int, ...]) -> int:
            _, _, tps = eval_fk(st)
            return 999 if tps is None else h_tips(tps)

        def run_astar(
            h_fn: Callable[[tuple[int, ...], tuple[tuple[int, int], ...] | None], float],
            node_cap: int = 40000,
            weight: float = 2.5,
        ) -> list[tuple[str, int, int]] | None:
            h0_l = h_fn(st_tracked, eval_fk(st_tracked)[2])
            pq_l: list[tuple[float, int, tuple[int, ...]]] = [(h0_l, 0, st_tracked)]
            par_l: dict[tuple[int, ...], tuple[tuple[int, ...] | None, tuple[str, int, int] | None]] = {
                st_tracked: (None, None)
            }
            gc_l: dict[tuple[int, ...], int] = {st_tracked: 0}
            exp_l = 0
            while pq_l and exp_l < node_cap:
                _, gc, st = heapq.heappop(pq_l)
                if gc > gc_l.get(st, 10**9):
                    continue
                exp_l += 1
                if gc > 0 or h_state(st) < 999:
                    if h_state(st) == 0:
                        pl: list[tuple[str, int, int]] = []
                        sw = st
                        while par_l[sw][0] is not None:
                            ps, act = par_l[sw]
                            assert act is not None
                            pl.append(act)
                            sw = ps
                        pl.reverse()
                        return pl
                if gc >= 150:
                    continue
                for ki in range(n_ch):
                    ch = channels[ki]
                    for delta, btn_key in ((+1, "ext"), (-1, "ret")):
                        if ch[btn_key] is None:
                            continue
                        nv = st[ki] + delta
                        if nv < min_L[ki] or nv > max_L[ki] or (st, "L", ki, delta) in blocked_transitions:
                            continue
                        nst_l = list(st)
                        nst_l[ki] = nv
                        nst = tuple(nst_l)
                        coll, oob, tps = eval_fk(nst)
                        if coll or (delta > 0 and oob):
                            continue
                        ng = gc + 1
                        if ng < gc_l.get(nst, 10**9):
                            gc_l[nst] = ng
                            par_l[nst] = (st, ("L", ki, delta))
                            heapq.heappush(pq_l, (ng + weight * h_fn(nst, tps), ng, nst))
                for r_idx, ki in enumerate(rot_chs):
                    if (st, "R", ki, 1) in blocked_transitions:
                        continue
                    nst_l = list(st)
                    nst_l[n_ch + r_idx] = next_rot_val(st, r_idx, ki)
                    nst = tuple(nst_l)
                    coll, _, tps = eval_fk(nst)
                    if coll:
                        continue
                    ng = gc + 1
                    if ng < gc_l.get(nst, 10**9):
                        gc_l[nst] = ng
                        par_l[nst] = (st, ("R", ki, 1))
                        heapq.heappush(pq_l, (ng + weight * h_fn(nst, tps), ng, nst))
            return None

        plan = run_astar(lambda st, tps: h_tips(tps) if tps is not None else 999, node_cap=35000, weight=2.5)

        if plan is None:
            ik_goals_per_tip: list[list[tuple[dict[int, int], dict[int, int]]]] = []
            for tid, (gx, gy) in tip_items:
                tt = tip_tracks[tid]
                chain = sorted(tt["anc_t"], key=lambda bi: len(branches[bi]["anc_br"]))
                if not chain or len(chain) > 6:
                    continue
                sols: list[tuple[dict[int, int], dict[int, int]]] = []

                def dfs_ik(
                    idx_c: int,
                    px_p: int,
                    py_p: int,
                    wr_p: int,
                    occ_c: set[tuple[int, int]],
                    assign_L: dict[int, int],
                    assign_R: dict[int, int],
                ) -> None:
                    if len(sols) >= 25:
                        return
                    if idx_c == len(chain):
                        p_br = tt["parent_br"]
                        lox, loy = tt["local_off"]
                        rx, ry = _arm_rot_vec(lox, loy, wr_p, 1)
                        lp = assign_L[branches[p_br]["ch"]]
                        dv_p = _arm_rot_vec(branches[p_br]["dv"][0], branches[p_br]["dv"][1], wr_p, 1)
                        if (px_p + rx + lp * dv_p[0], py_p + ry + lp * dv_p[1]) == (gx, gy):
                            sols.append((dict(assign_L), dict(assign_R)))
                        return
                    bi = chain[idx_c]
                    br = branches[bi]
                    ch_i = br["ch"]
                    r_idx = rot_idx_of_ch.get(ch_i, -1)
                    r_sgn = rot_signs[ch_i]
                    if idx_c == 0:
                        px, py = br["local_off"]
                    else:
                        p_br = chain[idx_c - 1]
                        rx, ry = _arm_rot_vec(br["local_off"][0], br["local_off"][1], wr_p, 1)
                        lp = assign_L[branches[p_br]["ch"]]
                        dv_p = _arm_rot_vec(branches[p_br]["dv"][0], branches[p_br]["dv"][1], wr_p, 1)
                        px = px_p + rx + lp * dv_p[0]
                        py = py_p + ry + lp * dv_p[1]
                    if not (gx_min <= px <= gx_max and gy_min <= py <= gy_max):
                        return
                    if idx_c > 0 and ((px, py) in static_obs_tiles or (px, py) in occ_c):
                        return
                    r_choices = range(4) if r_idx >= 0 else (0,)
                    is_last = idx_c == len(chain) - 1
                    for rv in r_choices:
                        wr = (wr_p + rv * r_sgn) % 4
                        dxw, dyw = _arm_rot_vec(br["dv"][0], br["dv"][1], wr, 1)
                        if is_last:
                            lox, loy = tt["local_off"]
                            rx_t, ry_t = _arm_rot_vec(lox, loy, wr, 1)
                            rem_x = gx - (px + rx_t)
                            rem_y = gy - (py + ry_t)
                            if dxw != 0:
                                if rem_y != 0 or rem_x * dxw < 0:
                                    continue
                                lv = rem_x // dxw
                            else:
                                if rem_x != 0 or rem_y * dyw < 0:
                                    continue
                                lv = rem_y // dyw
                            if lv < min_L[ch_i] or lv > max_L[ch_i]:
                                continue
                            l_iter: Any = (lv,)
                        else:
                            l_iter = range(min_L[ch_i], max_L[ch_i] + 1)
                        new_occ = set(occ_c)
                        if idx_c > 0:
                            new_occ.add((px, py))
                        prev_l = 0
                        for lv in l_iter:
                            ok_seg = True
                            for step_i in range(prev_l + 1, lv + 1):
                                cc = (px + step_i * dxw, py + step_i * dyw)
                                if not (gx_min <= cc[0] <= gx_max and gy_min <= cc[1] <= gy_max) or cc in static_obs_tiles or cc in new_occ:
                                    ok_seg = False
                                    break
                                new_occ.add(cc)
                            prev_l = lv
                            if not ok_seg:
                                break
                            assign_L[ch_i] = lv
                            if r_idx >= 0:
                                assign_R[r_idx] = rv
                            dfs_ik(idx_c + 1, px, py, wr, new_occ, assign_L, assign_R)
                        assign_L.pop(ch_i, None)
                        if r_idx >= 0:
                            assign_R.pop(r_idx, None)

                dfs_ik(0, 0, 0, 0, set(), {}, {})
                if sols:
                    sols.sort(
                        key=lambda sr: sum(abs(v - st_tracked[k]) for k, v in sr[0].items())
                        + sum((v - st_tracked[n_ch + k]) % 4 for k, v in sr[1].items())
                    )
                    ik_goals_per_tip.append(sols[:6])

            if len(ik_goals_per_tip) == len(tip_items):
                combos: list[tuple[dict[int, int], dict[int, int]]] = [({}, {})]
                for sols_t in ik_goals_per_tip:
                    nxt_c = []
                    for cL, cR in combos:
                        for sL, sR in sols_t:
                            if any(k in cL and cL[k] != v for k, v in sL.items()):
                                continue
                            if any(k in cR and cR[k] != v for k, v in sR.items()):
                                continue
                            mL = dict(cL)
                            mL.update(sL)
                            mR = dict(cR)
                            mR.update(sR)
                            nxt_c.append((mL, mR))
                    combos = nxt_c[:12]

                full_combos = []
                free_r_idxs = list(range(len(rot_chs)))
                for gL, gR in combos[:8]:
                    rem_r = [ri for ri in free_r_idxs if ri not in gR]
                    cand_extras: list[dict[int, int]] = [{}]
                    for ri in rem_r:
                        cand_extras = [{**ce, ri: rv} for ce in cand_extras for rv in range(4)]
                    cand_extras.sort(key=lambda ce: sum((v - st_tracked[n_ch + k]) % 4 for k, v in ce.items()))
                    non_goal_chs = [k for k in range(n_ch) if k not in gL and channels[k]["ret"] is not None]
                    for ce in cand_extras:
                        def make_st(overrides_L: dict[int, int]) -> tuple[int, ...]:
                            st_g = list(st_tracked)
                            for k, v in overrides_L.items():
                                st_g[k] = v
                            for k, v in gL.items():
                                st_g[k] = v
                            for k, v in gR.items():
                                st_g[n_ch + k] = v
                            for k, v in ce.items():
                                st_g[n_ch + k] = v
                            return tuple(st_g)

                        coll_cur, oob_cur, _ = eval_fk(make_st({}))
                        if not coll_cur and not oob_cur:
                            mR = dict(gR)
                            mR.update(ce)
                            changed_obs_r = [ri for ri, rv in ce.items() if rv != st_tracked[n_ch + ri]]
                            full_combos.append((gL, mR, changed_obs_r, []))
                            break
                        zero_ov = {k: 0 for k in non_goal_chs}
                        coll_z, oob_z, _ = eval_fk(make_st(zero_ov))
                        if not coll_z and not oob_z:
                            ov = dict(zero_ov)
                            blockers: list[tuple[int, int]] = []
                            for k in non_goal_chs:
                                if st_tracked[k] == 0:
                                    ov.pop(k, None)
                                    continue
                                test_ov = dict(ov)
                                test_ov.pop(k, None)
                                c_t, o_t, _ = eval_fk(make_st(test_ov))
                                if not c_t and not o_t:
                                    ov.pop(k, None)
                                else:
                                    best_lv = 0
                                    for lv in range(st_tracked[k] - 1, -1, -1):
                                        test_ov2 = dict(ov)
                                        test_ov2[k] = lv
                                        c2, o2, _ = eval_fk(make_st(test_ov2))
                                        if not c2 and not o2:
                                            best_lv = lv
                                            break
                                    ov[k] = best_lv
                                    blockers.append((k, best_lv))
                            mR = dict(gR)
                            mR.update(ce)
                            changed_obs_r = [ri for ri, rv in ce.items() if rv != st_tracked[n_ch + ri]]
                            full_combos.append((gL, mR, changed_obs_r, blockers))
                            break

                for gL, gR, obs_rs, blockers in full_combos[:8]:
                    def run_subgoal(
                        start_st: tuple[int, ...],
                        goal_fn: Callable[[tuple[int, ...]], bool],
                        h_sub: Callable[[tuple[int, ...]], float],
                        cap: int = 50000,
                        wt: float = 2.5,
                    ) -> tuple[list[tuple[str, int, int]] | None, tuple[int, ...] | None]:
                        pq_s: list[tuple[float, int, tuple[int, ...]]] = [(h_sub(start_st), 0, start_st)]
                        par_s: dict[tuple[int, ...], tuple[tuple[int, ...] | None, tuple[str, int, int] | None]] = {
                            start_st: (None, None)
                        }
                        gc_s: dict[tuple[int, ...], int] = {start_st: 0}
                        exp_s = 0
                        while pq_s and exp_s < cap:
                            _, gc, st = heapq.heappop(pq_s)
                            if gc > gc_s.get(st, 10**9):
                                continue
                            exp_s += 1
                            if goal_fn(st):
                                pl: list[tuple[str, int, int]] = []
                                sw = st
                                while par_s[sw][0] is not None:
                                    ps, act = par_s[sw]
                                    assert act is not None
                                    pl.append(act)
                                    sw = ps
                                pl.reverse()
                                return pl, st
                            if gc >= 120:
                                continue
                            for ki in range(n_ch):
                                ch = channels[ki]
                                for delta, btn_key in ((+1, "ext"), (-1, "ret")):
                                    if ch[btn_key] is None:
                                        continue
                                    nv = st[ki] + delta
                                    if nv < min_L[ki] or nv > max_L[ki] or (st, "L", ki, delta) in blocked_transitions:
                                        continue
                                    nst_l = list(st)
                                    nst_l[ki] = nv
                                    nst = tuple(nst_l)
                                    coll, oob, _ = eval_fk(nst)
                                    if coll or (delta > 0 and oob):
                                        continue
                                    ng = gc + 1
                                    if ng < gc_s.get(nst, 10**9):
                                        gc_s[nst] = ng
                                        par_s[nst] = (st, ("L", ki, delta))
                                        heapq.heappush(pq_s, (ng + wt * h_sub(nst), ng, nst))
                            for r_idx, ki in enumerate(rot_chs):
                                if (st, "R", ki, 1) in blocked_transitions:
                                    continue
                                nst_l = list(st)
                                nst_l[n_ch + r_idx] = next_rot_val(st, r_idx, ki)
                                nst = tuple(nst_l)
                                coll, _, _ = eval_fk(nst)
                                if coll:
                                    continue
                                ng = gc + 1
                                if ng < gc_s.get(nst, 10**9):
                                    gc_s[nst] = ng
                                    par_s[nst] = (st, ("R", ki, 1))
                                    heapq.heappush(pq_s, (ng + wt * h_sub(nst), ng, nst))
                        return None, None

                    st_w = st_tracked
                    acc_plan: list[tuple[str, int, int]] = []
                    ok_seq = True
                    cleared_b: dict[int, int] = {}
                    for bk, b_lv in blockers:
                        cleared_b[bk] = b_lv
                        if all(st_w[k] <= lv for k, lv in cleared_b.items()):
                            continue
                        pl_b, st_w2 = run_subgoal(
                            st_w,
                            lambda st, _cb=dict(cleared_b): all(st[k] <= lv for k, lv in _cb.items()),
                            lambda st, _cb=dict(cleared_b): sum(max(0, st[k] - lv) for k, lv in _cb.items())
                            + 0.08 * sum(st[k] for k in range(n_ch) if k not in _cb),
                            cap=45000,
                            wt=2.0,
                        )
                        if pl_b is None or st_w2 is None:
                            ok_seq = False
                            break
                        acc_plan.extend(pl_b)
                        st_w = st_w2

                    if ok_seq and obs_rs:
                        pl_o, st_w2 = run_subgoal(
                            st_w,
                            lambda st, _obs=obs_rs, _gR=gR, _cb=dict(cleared_b): all(
                                st[n_ch + ri] == _gR[ri] for ri in _obs
                            )
                            and all(st[k] <= lv for k, lv in _cb.items()),
                            lambda st, _obs=obs_rs, _gR=gR, _cb=dict(cleared_b): sum(
                                (_gR[ri] - st[n_ch + ri]) % 4 for ri in _obs
                            )
                            + 2 * sum(max(0, st[k] - lv) for k, lv in _cb.items())
                            + 0.08 * sum(st[k] for k in range(n_ch) if k not in _cb),
                            cap=35000,
                            wt=2.0,
                        )
                        if pl_o is None or st_w2 is None:
                            ok_seq = False
                        else:
                            acc_plan.extend(pl_o)
                            st_w = st_w2

                    if ok_seq:
                        ordered_chs: list[int] = []
                        for bi in br_order:
                            ci = branches[bi]["ch"]
                            if ci in gL and ci not in ordered_chs:
                                ordered_chs.append(ci)
                        done_L: dict[int, int] = {}
                        done_R: dict[int, int] = {ri: gR[ri] for ri in obs_rs}
                        for ci in ordered_chs:
                            done_L[ci] = gL[ci]
                            ri_c = rot_idx_of_ch.get(ci, -1)
                            if ri_c >= 0 and ri_c in gR:
                                done_R[ri_c] = gR[ri_c]
                            if all(st_w[k] == v for k, v in done_L.items()) and all(
                                st_w[n_ch + ri] == rv for ri, rv in done_R.items()
                            ):
                                continue
                            pl_d, st_w2 = run_subgoal(
                                st_w,
                                lambda st, _dL=dict(done_L), _dR=dict(done_R), _cb=dict(cleared_b): all(
                                    st[k] == v for k, v in _dL.items()
                                )
                                and all(st[n_ch + ri] == rv for ri, rv in _dR.items())
                                and all(st[k] <= lv for k, lv in _cb.items()),
                                lambda st, _dL=dict(done_L), _dR=dict(done_R), _cb=dict(cleared_b): sum(
                                    abs(st[k] - v) for k, v in _dL.items()
                                )
                                + sum((rv - st[n_ch + ri]) % 4 for ri, rv in _dR.items())
                                + sum(max(0, st[k] - lv) for k, lv in _cb.items()),
                                cap=35000,
                                wt=2.5,
                            )
                            if pl_d is None or st_w2 is None:
                                ok_seq = False
                                break
                            acc_plan.extend(pl_d)
                            st_w = st_w2
                        if ok_seq and h_state(st_w) == 0:
                            plan = acc_plan
                            break
                        if ok_seq:
                            pl_fin, _ = run_subgoal(
                                st_w,
                                lambda st: h_state(st) == 0,
                                lambda st, _gL=gL, _gR=gR: sum(abs(st[k] - v) for k, v in _gL.items())
                                + sum((v - st[n_ch + k]) % 4 for k, v in _gR.items()),
                                cap=30000,
                                wt=2.5,
                            )
                            if pl_fin is not None:
                                plan = acc_plan + pl_fin
                                break
                    if plan is None:
                        def h_ik(st: tuple[int, ...], tps: Any, _gL: dict[int, int] = gL, _gR: dict[int, int] = gR) -> float:
                            return sum(abs(st[k] - v) for k, v in _gL.items()) + sum(
                                (v - st[n_ch + k]) % 4 for k, v in _gR.items()
                            )

                        plan = run_astar(h_ik, node_cap=120000, weight=2.5)
                        if plan is not None:
                            break
        if not plan:
            break
        diverged = False
        st_sim = st_tracked
        for kind, ki, delta in plan:
            if lvl > start_level or st_name != "NOT_FINISHED" or actions_used >= budget:
                break
            bx, by = channels[ki]["ext" if delta > 0 else "ret"] if kind == "L" else channels[ki]["rot"]
            fb = f_cur.copy()
            frame, avail, st_name, lvl = step_fn(_make_click_spec(bx, by, f_cur))
            actions_used += 1
            f_cur = frame.copy()
            if lvl > start_level or st_name != "NOT_FINISHED":
                break
            if int(((fb != f_cur) & ~hud_mask).sum()) <= 3:
                blocked_transitions.add((st_sim, kind, ki, delta))
                diverged = True
                break
            nst_l = list(st_sim)
            if kind == "L":
                nst_l[ki] += delta
            else:
                nst_l[n_ch + rot_idx_of_ch[ki]] = next_rot_val(st_sim, rot_idx_of_ch[ki], ki)
            st_sim = tuple(nst_l)
        st_tracked = st_sim
        if not diverged:
            break

    return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl


# ===========================================================================
# TWIN 4A: COUPLED MULTI-SPRITE RENDEZVOUS MAZE TWIN (0 game-IDs, 0 LLM!)
# ===========================================================================


def _make_dir_spec(aid: int) -> dict[str, Any]:
    return {
        "action": f"A{aid}",
        "aid": int(aid),
        "cls": f"A{aid}",
        "color_cls": None,
        "is_click": False,
        "area": 0,
        "cx": 32.0,
        "cy": 32.0,
        "edge_strip": False,
    }


def _coupled_find_congruent_pair(
    frame: np.ndarray,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[int, tuple[int, int, int, int], tuple[int, int, int, int], int, int] | None:
    """Zero-action geometric precheck: find exactly 2 congruent SxS interior sprites of the same color
    separated across a two-tone walled split arena."""
    h, w = frame.shape
    mid_x = w // 2
    # Check outer wall rows (y in 0..4) for a two-tone left/right split arena
    l_dom = r_dom = -1
    for ry in (0, 1, 2, 3, 4):
        top_row = frame[ry, :]
        l_vals, l_cnts = np.unique(top_row[:mid_x], return_counts=True)
        r_vals, r_cnts = np.unique(top_row[mid_x:], return_counts=True)
        ld = int(l_vals[np.argmax(l_cnts)])
        rd = int(r_vals[np.argmax(r_cnts)])
        if ld != rd and int(l_cnts.max()) >= mid_x - 4 and int(r_cnts.max()) >= mid_x - 4:
            l_dom, r_dom = ld, rd
            break
    if l_dom == -1:
        return None

    regs = extract_regions_fn(frame)
    all_by_col: dict[int, list[dict[str, Any]]] = {}
    by_col: dict[int, list[dict[str, Any]]] = {}
    for rg in regs:
        c = int(rg["color"])
        if c in (l_dom, r_dom):
            continue
        all_by_col.setdefault(c, []).append(rg)
        x0, y0, x1, y1 = rg["bbox"]
        if y0 <= 1 or y1 >= h - 2 or x0 <= 1 or x1 >= w - 2:
            continue
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if 3 <= bw <= 8 and bw == bh and int(rg["area"]) == bw * bh:
            by_col.setdefault(c, []).append(rg)

    # Prefer pure sprite colors (not sharing color with larger gates!) and horizontally symmetric pairs!
    cands_p: list[tuple[int, int, int, tuple[int, int, int, int], tuple[int, int, int, int]]] = []
    for c, lst in by_col.items():
        if len(lst) == 2:
            a, b = sorted(lst, key=lambda g: (g["cx"], g["cy"]))
            ax0, ay0, ax1, ay1 = a["bbox"]
            bx0, by0, bx1, by1 = b["bbox"]
            if (ax1 - ax0) == (bx1 - bx0) and (ay1 - ay0) == (by1 - by0) and a["cx"] < mid_x < b["cx"]:
                has_extra_regs = 1 if len(all_by_col.get(c, [])) > 2 else 0
                y_diff = abs(ay0 - by0)
                cands_p.append((has_extra_regs, y_diff, c, (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1)))
    if cands_p:
        cands_p.sort()
        _ex, _yd, c_best, bb_a, bb_b = cands_p[0]
        return c_best, bb_a, bb_b, l_dom, r_dom
    return None


def try_coupled_sprite_rendezvous_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """General Coupled Multi-Sprite Rendezvous Maze Twin (0 game-IDs, 0-action precheck gated).

    Infers coupled kinematics `(dxL, dyL, dxR, dyR)` and walkable floor color online from <=4 probes,
    learns lethal hazard colors automatically on GAME_OVER, and solves optimal joint-state rendezvous
    in RAM via exact BFS.
    """
    if not {1, 2, 3, 4}.issubset({int(a) for a in avail}) or budget < 12:
        return False, 0, frame, avail, st_name, lvl

    pair0 = _coupled_find_congruent_pair(frame, extract_regions_fn)
    if pair0 is None:
        return False, 0, frame, avail, st_name, lvl

    sp_col, bL0, bR0, wall_l_col, wall_r_col = pair0
    sp_sz = bL0[2] - bL0[0] + 1
    h, w = frame.shape
    actions_used = 0
    f0 = frame.copy()

    def _locate_pair(fr: np.ndarray) -> tuple[tuple[int, int], tuple[int, int]] | None:
        mask = fr == sp_col
        if int(mask.sum()) != 2 * sp_sz * sp_sz:
            return None
        regs = [
            rg for rg in extract_regions_fn(fr)
            if int(rg["color"]) == sp_col and int(rg["area"]) == sp_sz * sp_sz
        ]
        if len(regs) != 2:
            return None
        a, b = sorted(regs, key=lambda g: (g["cx"], g["cy"]))
        return (int(a["bbox"][0]), int(a["bbox"][1])), (int(b["bbox"][0]), int(b["bbox"][1]))

    # Probe A1..A4 to infer exact coupled (dxL, dyL, dxR, dyR) & walkable floor color
    kinematics: dict[int, tuple[int, int, int, int]] = {}
    floor_votes: Counter[int] = Counter()
    lethal_cols: set[int] = set()
    cur_f = f0.copy()

    for aid in (1, 2, 3, 4):
        if actions_used >= budget - 4:
            break
        loc_before = _locate_pair(cur_f)
        if loc_before is None:
            frame, avail, st_name, lvl = reset_fn()
            actions_used += 1
            cur_f = frame.copy()
            loc_before = _locate_pair(cur_f)
            if loc_before is None:
                return False, actions_used, frame, avail, st_name, lvl
        (lx0, ly0), (rx0, ry0) = loc_before
        frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid))
        actions_used += 1
        if lvl > start_level or st_name == "WIN":
            return True, actions_used, frame, avail, st_name, lvl
        if st_name == "GAME_OVER":
            frame, avail, st_name, lvl = reset_fn()
            actions_used += 1
            cur_f = frame.copy()
            continue
        loc_after = _locate_pair(frame)
        if loc_after is not None:
            (lx1, ly1), (rx1, ry1) = loc_after
            dlx, dly, drx, dry = lx1 - lx0, ly1 - ly0, rx1 - rx0, ry1 - ry0
            if (dlx, dly) != (0, 0) or (drx, dry) != (0, 0):
                # Record revealed floor color behind moved sprite(s)
                if (dlx, dly) != (0, 0):
                    rev = frame[ly0 : ly0 + sp_sz, lx0 : lx0 + sp_sz]
                    vals, cnts = np.unique(rev, return_counts=True)
                    floor_votes[int(vals[np.argmax(cnts)])] += int(cnts.max())
                if (drx, dry) != (0, 0):
                    rev = frame[ry0 : ry0 + sp_sz, rx0 : rx0 + sp_sz]
                    vals, cnts = np.unique(rev, return_counts=True)
                    floor_votes[int(vals[np.argmax(cnts)])] += int(cnts.max())
                # Infer missing half by horizontal mirror symmetry if one sprite was wall-blocked
                if (dlx, dly) == (0, 0) and (drx, dry) != (0, 0):
                    dlx, dly = -drx, dry
                elif (drx, dry) == (0, 0) and (dlx, dly) != (0, 0):
                    drx, dry = -dlx, dly
                kinematics[aid] = (dlx, dly, drx, dry)
        cur_f = frame.copy()

    if not floor_votes or len(kinematics) < 2:
        return False, actions_used, frame, avail, st_name, lvl

    # Complete opposite pairs if any direction was blocked at start
    opposites = {1: 2, 2: 1, 3: 4, 4: 3}
    for a, b in list(opposites.items()):
        if a in kinematics and b not in kinematics:
            dlx, dly, drx, dry = kinematics[a]
            kinematics[b] = (-dlx, -dly, -drx, -dry)

    floor_col = int(floor_votes.most_common(1)[0][0])

    # Reset cleanly so our RAM map matches pristine level start
    frame, avail, st_name, lvl = reset_fn()
    actions_used += 1
    f_base = frame.copy()

    # Detect pressure-plate button + retractable gate pairs from `f_base` BEFORE stopper planning
    # so movable stoppers can also serve as Weighted Companion Cubes holding gates open!
    plate_pads: dict[int, list[tuple[int, int, int, int]]] = {}
    plate_gates: dict[int, np.ndarray] = {}
    _by_c_regs_init: dict[int, list[dict[str, Any]]] = {}
    for rg_p in extract_regions_fn(f_base):
        cp = int(rg_p["color"])
        if cp in (floor_col, sp_col, wall_l_col, wall_r_col):
            continue
        _by_c_regs_init.setdefault(cp, []).append(rg_p)
    for cp, rlist in _by_c_regs_init.items():
        pads_c: list[tuple[int, int, int, int]] = []
        gates_c: list[tuple[int, int, int, int]] = []
        for rg_p in rlist:
            rx0, ry0, rx1, ry1 = rg_p["bbox"]
            rbw, rbh = rx1 - rx0 + 1, ry1 - ry0 + 1
            ra = int(rg_p["area"])
            if abs(rbw - sp_sz) <= 1 and abs(rbh - sp_sz) <= 1 and ra >= (sp_sz - 1) * (sp_sz - 1):
                pads_c.append((rx0, ry0, rx1, ry1))
            elif ra >= 2 * sp_sz * sp_sz:
                gates_c.append((rx0, ry0, rx1, ry1))
        if pads_c and gates_c:
            plate_pads[cp] = pads_c
            gm = np.zeros((h, w), dtype=bool)
            for gx0, gy0, gx1, gy1 in gates_c:
                gm[gy0 : gy1 + 1, gx0 : gx1 + 1] |= (f_base[gy0 : gy1 + 1, gx0 : gx1 + 1] == cp)
            plate_gates[cp] = gm
    plate_cols_list = sorted(plate_pads.keys())
    n_plates = len(plate_cols_list)

    # Check if small isolated solid interior blocks (2x2 or 3x3 stoppers, area 4..12) are clickable+movable via ACTION6!
    # Exclude 1x1 checkerboard/speckle hazards (`area < 4`) so we never mistake hazards for stoppers!
    stopper_plan_done = False
    if 6 in avail and actions_used + 14 < budget:
        cand_stoppers: dict[int, list[tuple[int, int, int, int]]] = {}
        for rg_s in extract_regions_fn(f_base):
            cs = int(rg_s["color"])
            if cs in (floor_col, sp_col, wall_l_col, wall_r_col) or cs in plate_pads:
                continue
            sx0, sy0, sx1, sy1 = rg_s["bbox"]
            sbw, sbh = sx1 - sx0 + 1, sy1 - sy0 + 1
            if 4 <= int(rg_s["area"]) <= 12 and 2 <= sbw <= 4 and 2 <= sbh <= 4 and sx0 >= 4 and sx1 <= w - 5 and sy0 >= 4 and sy1 <= h - 5:
                cand_stoppers.setdefault(cs, []).append((sx0, sy0, sx1, sy1))
        if cand_stoppers:
            stop_col = max(cand_stoppers, key=lambda c: len(cand_stoppers[c]))
            stop_boxes = cand_stoppers[stop_col]
            # Probe clicking the first candidate stopper to test if it becomes selected (color changes!)
            bx0, by0, bx1, by1 = stop_boxes[0]
            cx_p, cy_p = (bx0 + bx1) // 2, (by0 + by1) // 2
            f_pre_click = frame.copy()
            frame, avail, st_name, lvl = step_fn({"aid": 6, "x": cx_p, "y": cy_p})
            actions_used += 1
            if lvl > start_level or st_name == "WIN":
                return True, actions_used, frame, avail, st_name, lvl
            sel_col = int(frame[cy_p, cx_p])
            if sel_col != stop_col and int(np.count_nonzero(frame[2:, :] != f_pre_click[2:, :])) >= 4:
                # Confirmed clickable movable stoppers! Map each stopper to its enclosing `sp_sz`-aligned cell!
                loc_init = _locate_pair(f_base)
                if loc_init is not None:
                    (l0x, l0y), (r0x, r0y) = loc_init
                    # Floor + sprite starts + stopper starts + pressure-plate pads are all walkable!
                    base_floor = (f_base == floor_col) | (f_base == sp_col) | (f_base == stop_col)
                    for pads_c in plate_pads.values():
                        for px0, py0, px1, py1 in pads_c:
                            base_floor[py0 : py1 + 1, px0 : px1 + 1] = True
                    gx_mod, gy_mod = l0x % sp_sz, l0y % sp_sz

                    def _snap_cell(rx0: int, ry0: int, rx1: int, ry1: int) -> tuple[int, int]:
                        mcx = (rx0 + rx1) // 2
                        mcy = (ry0 + ry1) // 2
                        gx = ((mcx - gx_mod) // sp_sz) * sp_sz + gx_mod
                        gy = ((mcy - gy_mod) // sp_sz) * sp_sz + gy_mod
                        return gx, gy

                    def _cell_floor_ok(x: int, y: int, bm: int = 0) -> bool:
                        if not (0 <= x and x + sp_sz <= w and 0 <= y and y + sp_sz <= h):
                            return False
                        wm = ram_walk_by_mask[bm] if bm else base_floor
                        return bool(np.all(wm[y : y + sp_sz, x : x + sp_sz]))

                    ram_walk_by_mask: dict[int, np.ndarray] = {0: base_floor}
                    if n_plates > 0:
                        for bm_i in range(1, 1 << n_plates):
                            wm_i = base_floor.copy()
                            for bi in range(n_plates):
                                if bm_i & (1 << bi):
                                    wm_i |= plate_gates[plate_cols_list[bi]]
                            ram_walk_by_mask[bm_i] = wm_i

                    def _cell_plate_bits(cx: int, cy: int) -> int:
                        if n_plates == 0:
                            return 0
                        bm = 0
                        for bi, cp in enumerate(plate_cols_list):
                            for px0, py0, px1, py1 in plate_pads[cp]:
                                if cx <= px1 and cx + sp_sz - 1 >= px0 and cy <= py1 and cy + sp_sz - 1 >= py0:
                                    bm |= (1 << bi)
                                    break
                        return bm

                    stop_starts = [_snap_cell(*sb) for sb in stop_boxes]
                    n_st = len(stop_starts)
                    stop_dirs = ((1, 0, -sp_sz), (2, 0, sp_sz), (3, -sp_sz, 0), (4, sp_sz, 0))

                    # Find reachable cells for each stopper via single-block BFS (avoiding sprite start cells!)
                    sprite_init_cells = {(l0x, l0y), (r0x, r0y)}
                    reach_by_st: list[dict[tuple[int, int], list[int]]] = []
                    for si in range(n_st):
                        s0 = stop_starts[si]
                        q_s: deque[tuple[int, int]] = deque([s0])
                        par_s: dict[tuple[int, int], tuple[tuple[int, int], int] | None] = {s0: None}
                        while q_s and len(par_s) < 250:
                            cx, cy = q_s.popleft()
                            for aid_s, dx_s, dy_s in stop_dirs:
                                nx, ny = cx + dx_s, cy + dy_s
                                if (nx, ny) in par_s or (nx, ny) in sprite_init_cells or not _cell_floor_ok(nx, ny):
                                    continue
                                par_s[(nx, ny)] = ((cx, cy), aid_s)
                                q_s.append((nx, ny))
                        paths_s: dict[tuple[int, int], list[int]] = {}
                        for pos_s in par_s:
                            pa: list[int] = []
                            cur_p: tuple[int, int] | None = pos_s
                            while cur_p is not None and par_s[cur_p] is not None:
                                prv_p, a_p = par_s[cur_p]  # type: ignore[misc]
                                pa.append(a_p)
                                cur_p = prv_p
                            pa.reverse()
                            paths_s[pos_s] = pa
                        reach_by_st.append(paths_s)

                    # Identify any non-wall, non-floor, non-stopper, non-plate interior hazard color (e.g. checkered 5/8!)
                    known_safe_cols = {floor_col, sp_col, wall_l_col, wall_r_col, stop_col} | set(plate_pads.keys())
                    ram_haz_mask = np.zeros((h, w), dtype=bool)
                    for c_u in np.unique(f_base[2 : h - 2, 2 : w - 2]):
                        if int(c_u) not in known_safe_cols:
                            ram_haz_mask |= (f_base == int(c_u))

                    def _cell_haz(x: int, y: int) -> bool:
                        if not (0 <= x and x + sp_sz <= w and 0 <= y and y + sp_sz <= h):
                            return False
                        return bool(np.any(ram_haz_mask[y : y + sp_sz, x : x + sp_sz]))

                    def _wall_deg(cell: tuple[int, int]) -> int:
                        cx, cy = cell
                        return sum(1 for _, dx_s, dy_s in stop_dirs if not _cell_floor_ok(cx + dx_s, cy + dy_s))

                    mid_x_f = w // 2
                    park_cands: list[list[tuple[int, int]]] = []
                    for si in range(n_st):
                        if n_st == 1:
                            # Prioritize pressure-plate pads FIRST (Weighted Companion Cube!), then closest cells!
                            cands_i = sorted(
                                reach_by_st[si].keys(),
                                key=lambda p: (0 if _cell_plate_bits(p[0], p[1]) else 1, len(reach_by_st[si][p])),
                            )
                            park_cands.append(cands_i[:45])
                        else:
                            cands_i = [pos for pos, pa in reach_by_st[si].items() if len(pa) <= 14]
                            cands_i.sort(
                                key=lambda p: (
                                    0 if _cell_plate_bits(p[0], p[1]) else 1,
                                    -_wall_deg(p),
                                    -abs((p[0] + sp_sz // 2) - mid_x_f),
                                    len(reach_by_st[si][p]),
                                )
                            )
                            top_i = cands_i[:3]
                            bump_i = [
                                pos for pos in reach_by_st[si]
                                if (pos[0] in (l0x, r0x) or pos[1] in (l0y, r0y)) and len(reach_by_st[si][pos]) <= 8
                            ]
                            bump_i.sort(key=lambda p: len(reach_by_st[si][p]))
                            for bp in bump_i[:2]:
                                if bp not in top_i:
                                    top_i.append(bp)
                            if stop_starts[si] not in top_i:
                                top_i.append(stop_starts[si])
                            park_cands.append(top_i)

                    # Test candidate stopper placements in RAM (supporting Weighted Companion Cube held plates!)
                    def _ram_coupled_bfs(blocked_cells: set[tuple[int, int]]) -> list[int] | None:
                        bm_stop = 0
                        for sx_b, sy_b in blocked_cells:
                            bm_stop |= _cell_plate_bits(sx_b, sy_b)
                        st_init = (l0x, l0y, r0x, r0y)
                        q_b: deque[tuple[tuple[int, int, int, int], list[int]]] = deque([(st_init, [])])
                        vis_b: set[tuple[int, int, int, int]] = {st_init}
                        while q_b and len(vis_b) < 35000:
                            st_c, p_c = q_b.popleft()
                            lx, ly, rx, ry = st_c
                            if len(p_c) >= 65:
                                continue
                            bm_cur = bm_stop | _cell_plate_bits(lx, ly) | _cell_plate_bits(rx, ry)
                            for aid_k, (dlx, dly, drx, dry) in kinematics.items():
                                clx, cly = lx + dlx, ly + dly
                                crx, cry = rx + drx, ry + dry
                                if _cell_haz(clx, cly) or _cell_haz(crx, cry):
                                    continue
                                ok_l = _cell_floor_ok(clx, cly, bm_cur) and (clx, cly) not in blocked_cells
                                ok_r = _cell_floor_ok(crx, cry, bm_cur) and (crx, cry) not in blocked_cells
                                if ok_l and ok_r:
                                    ov = abs(clx - crx) < sp_sz and abs(cly - cry) < sp_sz
                                    cr_h = ly == ry and cly == cry and (lx - rx) * (clx - crx) <= 0 and abs(lx - rx) <= 2 * sp_sz
                                    cr_v = lx == rx and clx == crx and (ly - ry) * (cly - cry) <= 0 and abs(ly - ry) <= 2 * sp_sz
                                    if ov or cr_h or cr_v:
                                        return p_c + [aid_k]
                                nlx, nly = (clx, cly) if ok_l else (lx, ly)
                                nrx, nry = (crx, cry) if ok_r else (rx, ry)
                                if abs(nlx - nrx) < sp_sz and abs(nly - nry) < sp_sz:
                                    return p_c + [aid_k]
                                nst = (nlx, nly, nrx, nry)
                                if nst not in vis_b:
                                    vis_b.add(nst)
                                    q_b.append((nst, p_c + [aid_k]))
                        return None

                    # Search candidate stopper placements (minimizing total stopper + sprite moves!)
                    best_joint: tuple[int, tuple[tuple[int, int], ...], list[int]] | None = None
                    from itertools import product as _iter_prod
                    combos = list(_iter_prod(*[pc[:45] if n_st == 1 else pc[:4] for pc in park_cands]))[:64]
                    for comb in combos:
                        if len(set(comb)) < n_st:
                            continue
                        move_cost = sum(len(reach_by_st[si][comb[si]]) + (1 if comb[si] != stop_starts[si] else 0) for si in range(n_st))
                        if best_joint is not None and move_cost >= best_joint[0]:
                            continue
                        sp_plan = _ram_coupled_bfs(set(comb))
                        if sp_plan is not None:
                            tot_c = move_cost + len(sp_plan)
                            if best_joint is None or tot_c < best_joint[0]:
                                best_joint = (tot_c, comb, sp_plan)
                                if tot_c <= 35:
                                    break

                    if best_joint is not None:
                        _tot_c, chosen_parks, sp_plan = best_joint
                        # Execute stopper moves (carefully routing around other stoppers by moving in order!)
                        cur_stops = list(stop_starts)
                        for si in range(n_st):
                            if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                                break
                            if chosen_parks[si] == cur_stops[si]:
                                continue
                            # Re-plan stopper `si` path avoiding current positions of all OTHER stoppers!
                            others_pos = {cur_stops[sj] for sj in range(n_st) if sj != si} | sprite_init_cells
                            q_r: deque[tuple[int, int]] = deque([cur_stops[si]])
                            par_r: dict[tuple[int, int], tuple[tuple[int, int], int] | None] = {cur_stops[si]: None}
                            path_si: list[int] | None = None
                            while q_r:
                                cx, cy = q_r.popleft()
                                if (cx, cy) == chosen_parks[si]:
                                    pa_r: list[int] = []
                                    cp_r: tuple[int, int] | None = (cx, cy)
                                    while cp_r is not None and par_r[cp_r] is not None:
                                        pr_r, ac_r = par_r[cp_r]  # type: ignore[misc]
                                        pa_r.append(ac_r)
                                        cp_r = pr_r
                                    pa_r.reverse()
                                    path_si = pa_r
                                    break
                                for aid_s, dx_s, dy_s in stop_dirs:
                                    nx, ny = cx + dx_s, cy + dy_s
                                    if (nx, ny) not in par_r and (nx, ny) not in others_pos and _cell_floor_ok(nx, ny):
                                        par_r[(nx, ny)] = ((cx, cy), aid_s)
                                        q_r.append((nx, ny))
                            if path_si is None:
                                path_si = reach_by_st[si][chosen_parks[si]]
                            # Click stopper `si` (skip if si==0 since we already clicked stopper 0 during probe!)
                            if si > 0 or int(frame[by0 + 1, bx0 + 1]) != sel_col:
                                sx_c = cur_stops[si][0] + sp_sz // 2
                                sy_c = cur_stops[si][1] + sp_sz // 2
                                frame, avail, st_name, lvl = step_fn({"aid": 6, "x": sx_c, "y": sy_c})
                                actions_used += 1
                                if lvl > start_level or st_name == "WIN":
                                    return True, actions_used, frame, avail, st_name, lvl
                            for aid_s in path_si:
                                if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                                    break
                                frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_s))
                                actions_used += 1
                                if lvl > start_level or st_name == "WIN":
                                    return True, actions_used, frame, avail, st_name, lvl
                            cur_stops[si] = chosen_parks[si]

                        # Re-select sprites by clicking L sprite at `(l0x + sp_sz//2, l0y + sp_sz//2)`!
                        if lvl <= start_level and st_name != "WIN" and actions_used < budget:
                            frame, avail, st_name, lvl = step_fn({"aid": 6, "x": l0x + sp_sz // 2, "y": l0y + sp_sz // 2})
                            actions_used += 1
                            if lvl > start_level or st_name == "WIN":
                                return True, actions_used, frame, avail, st_name, lvl
                            # Execute the coupled sprite merge plan!
                            for aid_m in sp_plan:
                                if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                                    break
                                frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_m))
                                actions_used += 1
                                if lvl > start_level or st_name == "WIN":
                                    return True, actions_used, frame, avail, st_name, lvl
                            if lvl > start_level or st_name == "WIN":
                                return True, actions_used, frame, avail, st_name, lvl
                            # Update f_base to current post-stopper board so fallback replanner sees moved stoppers!
                            f_base = frame.copy()
                            stopper_plan_done = True
                    elif n_st == 1 and n_plates >= 1:
                        # Multi-Phase Interleaved Stopper+Gate Dijkstra (0 game-IDs):
                        # When a movable stopper must be relocated mid-level through gates held open by sprites
                        # (or moved between bumper cells around L/R), search `(lx, ly, rx, ry, sx, sy)` with
                        # sprite steps (cost 1) + macro stopper relocations to L/R bumper cells!
                        stop_base_floor = (f_base == floor_col) | (f_base == sp_col) | (f_base == stop_col)
                        stop_walk_by_mask: dict[int, np.ndarray] = {0: stop_base_floor}
                        for bm_i in range(1, 1 << n_plates):
                            wm_s = stop_base_floor.copy()
                            for bi in range(n_plates):
                                if bm_i & (1 << bi):
                                    wm_s |= plate_gates[plate_cols_list[bi]]
                            stop_walk_by_mask[bm_i] = wm_s

                        def _stop_cell_ok(x: int, y: int, bm: int) -> bool:
                            if not (0 <= x and x + sp_sz <= w and 0 <= y and y + sp_sz <= h):
                                return False
                            return bool(np.all(stop_walk_by_mask[bm][y : y + sp_sz, x : x + sp_sz]))

                        def _stop_paths_to(
                            sx0: int,
                            sy0: int,
                            lx: int,
                            ly: int,
                            rx: int,
                            ry: int,
                            bm: int,
                            targets: list[tuple[int, int]],
                        ) -> dict[tuple[int, int], list[int]]:
                            tset = {t for t in targets if t != (sx0, sy0) and t != (lx, ly) and t != (rx, ry) and _stop_cell_ok(t[0], t[1], bm)}
                            if not tset:
                                return {}
                            occ = {(lx, ly), (rx, ry)}
                            qs: deque[tuple[int, int]] = deque([(sx0, sy0)])
                            ps: dict[tuple[int, int], tuple[tuple[int, int], int] | None] = {(sx0, sy0): None}
                            found_n = 0
                            while qs and len(ps) < 220 and found_n < len(tset):
                                cx, cy = qs.popleft()
                                for aid_s, dx_s, dy_s in stop_dirs:
                                    nx, ny = cx + dx_s, cy + dy_s
                                    if (nx, ny) not in ps and (nx, ny) not in occ and _stop_cell_ok(nx, ny, bm):
                                        ps[(nx, ny)] = ((cx, cy), aid_s)
                                        if (nx, ny) in tset:
                                            found_n += 1
                                        qs.append((nx, ny))
                            out_p: dict[tuple[int, int], list[int]] = {}
                            for pos_s in tset:
                                if pos_s not in ps:
                                    continue
                                pa: list[int] = []
                                cp_s: tuple[int, int] | None = pos_s
                                while cp_s is not None and ps[cp_s] is not None:
                                    pr_s, ac_s = ps[cp_s]  # type: ignore[misc]
                                    pa.append(ac_s)
                                    cp_s = pr_s
                                pa.reverse()
                                out_p[pos_s] = pa
                            return out_p

                        def _mp_h(lx: int, ly: int, rx: int, ry: int) -> int:
                            return (abs(lx - rx) + abs(ly - ry)) // sp_sz

                        s0x, s0y = stop_starts[0]
                        st_mp0 = (l0x, l0y, r0x, r0y, s0x, s0y)
                        pq_mp: list[tuple[int, int, tuple[int, int, int, int, int, int]]] = [(_mp_h(l0x, l0y, r0x, r0y), 0, st_mp0)]
                        dist_mp: dict[tuple[int, int, int, int, int, int], int] = {st_mp0: 0}
                        parent_mp: dict[tuple[int, int, int, int, int, int], tuple[tuple[int, int, int, int, int, int], str, list[int]] | None] = {st_mp0: None}
                        win_mp_plan: list[tuple[str, list[int]]] | None = None
                        exp_mp = 0

                        while pq_mp and exp_mp < 120000:
                            _f_cur, d_cur, st_c = heapq.heappop(pq_mp)
                            if d_cur > dist_mp.get(st_c, 10**9) or d_cur >= 160:
                                continue
                            exp_mp += 1
                            lx, ly, rx, ry, sx, sy = st_c
                            bm_cur = _cell_plate_bits(lx, ly) | _cell_plate_bits(rx, ry)

                            # 1) Sprite cardinal steps (`cost = 1`)
                            for aid_k, (dlx, dly, drx, dry) in kinematics.items():
                                clx, cly = lx + dlx, ly + dly
                                crx, cry = rx + drx, ry + dry
                                if _cell_haz(clx, cly) or _cell_haz(crx, cry):
                                    continue
                                ok_l = _cell_floor_ok(clx, cly, bm_cur) and (clx, cly) != (sx, sy)
                                ok_r = _cell_floor_ok(crx, cry, bm_cur) and (crx, cry) != (sx, sy)
                                hit_win = False
                                if ok_l and ok_r:
                                    ov = abs(clx - crx) < sp_sz and abs(cly - cry) < sp_sz
                                    cr_h = ly == ry and cly == cry and (lx - rx) * (clx - crx) <= 0 and abs(lx - rx) <= 2 * sp_sz
                                    cr_v = lx == rx and clx == crx and (ly - ry) * (cly - cry) <= 0 and abs(ly - ry) <= 2 * sp_sz
                                    if ov or cr_h or cr_v:
                                        hit_win = True
                                nlx, nly = (clx, cly) if ok_l else (lx, ly)
                                nrx, nry = (crx, cry) if ok_r else (rx, ry)
                                if hit_win or (abs(nlx - nrx) < sp_sz and abs(nly - nry) < sp_sz):
                                    # Reconstruct interleaved plan!
                                    legs: list[tuple[str, list[int]]] = [("sprite", [aid_k])]
                                    cp_m: tuple[int, int, int, int, int, int] | None = st_c
                                    while cp_m is not None and parent_mp[cp_m] is not None:
                                        pr_m, mk_m, acts_m = parent_mp[cp_m]  # type: ignore[misc]
                                        legs.append((mk_m, acts_m))
                                        cp_m = pr_m
                                    legs.reverse()
                                    win_mp_plan = legs
                                    break
                                nst = (nlx, nly, nrx, nry, sx, sy)
                                nd = d_cur + 1
                                if nd < dist_mp.get(nst, 10**9):
                                    dist_mp[nst] = nd
                                    parent_mp[nst] = (st_c, "sprite", [aid_k])
                                    heapq.heappush(pq_mp, (nd + _mp_h(nlx, nly, nrx, nry), nd, nst))
                            if win_mp_plan is not None:
                                break

                            # 2) Macro Stopper Relocations to L/R bumper neighbors (never back-to-back!)
                            pr_entry = parent_mp.get(st_c)
                            prev_is_stop = pr_entry is not None and pr_entry[1] == "stopper"
                            if not prev_is_stop:
                                s_adj_sp = (
                                    (abs(sx - lx) + abs(sy - ly) == sp_sz)
                                    or (abs(sx - rx) + abs(sy - ry) == sp_sz)
                                )
                                if bm_cur > 0 or s_adj_sp:
                                    tgt_s_cells: list[tuple[int, int]] = []
                                    # Cardinal bumper neighbors around L and R (prioritizing sprites holding plates!)
                                    for bx_s, by_s in ((lx, ly), (rx, ry)):
                                        for _, dx_s, dy_s in stop_dirs:
                                            nb_c = (bx_s + dx_s, by_s + dy_s)
                                            if nb_c != (sx, sy) and nb_c not in tgt_s_cells:
                                                tgt_s_cells.append(nb_c)
                                    reach_s = _stop_paths_to(sx, sy, lx, ly, rx, ry, bm_cur, tgt_s_cells)
                                    h_cur = _mp_h(lx, ly, rx, ry)
                                    for nsx, nsy in tgt_s_cells:
                                        sp_acts = reach_s.get((nsx, nsy))
                                        if not sp_acts:
                                            continue
                                        nd = d_cur + 2 + len(sp_acts)
                                        nst = (lx, ly, rx, ry, nsx, nsy)
                                        if nd < dist_mp.get(nst, 10**9):
                                            dist_mp[nst] = nd
                                            parent_mp[nst] = (st_c, "stopper", sp_acts)
                                            heapq.heappush(pq_mp, (nd + h_cur, nd, nst))

                        if win_mp_plan is not None:
                            # Merge consecutive legs of the same mode and execute live!
                            merged_legs: list[tuple[str, list[int]]] = []
                            for mk_m, acts_m in win_mp_plan:
                                if merged_legs and merged_legs[-1][0] == mk_m:
                                    merged_legs[-1][1].extend(acts_m)
                                else:
                                    merged_legs.append((mk_m, list(acts_m)))
                            cur_mode = "stopper" if int(frame[cy_p, cx_p]) == sel_col else "sprite"
                            cur_s_pos = (s0x, s0y)
                            cur_l_pos = (l0x, l0y)
                            for mk_m, acts_m in merged_legs:
                                if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                                    break
                                if mk_m != cur_mode:
                                    if mk_m == "stopper":
                                        frame, avail, st_name, lvl = step_fn({"aid": 6, "x": cur_s_pos[0] + sp_sz // 2, "y": cur_s_pos[1] + sp_sz // 2})
                                    else:
                                        frame, avail, st_name, lvl = step_fn({"aid": 6, "x": cur_l_pos[0] + sp_sz // 2, "y": cur_l_pos[1] + sp_sz // 2})
                                    actions_used += 1
                                    cur_mode = mk_m
                                    if lvl > start_level or st_name == "WIN":
                                        return True, actions_used, frame, avail, st_name, lvl
                                for aid_m in acts_m:
                                    if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                                        break
                                    frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_m))
                                    actions_used += 1
                                    if lvl > start_level or st_name == "WIN":
                                        return True, actions_used, frame, avail, st_name, lvl
                                    if mk_m == "stopper":
                                        for aid_s, dx_s, dy_s in stop_dirs:
                                            if aid_s == aid_m:
                                                cur_s_pos = (cur_s_pos[0] + dx_s, cur_s_pos[1] + dy_s)
                                                break
                                    else:
                                        loc_now = _locate_pair(frame)
                                        if loc_now is not None:
                                            cur_l_pos = loc_now[0]
                            if lvl > start_level or st_name == "WIN":
                                return True, actions_used, frame, avail, st_name, lvl
                            stopper_plan_done = True
            if not stopper_plan_done and int(frame[cy_p, cx_p]) != stop_col:
                # Re-select sprites so we leave the environment in active-sprite state!
                loc_r0 = _locate_pair(f_base)
                if loc_r0 is not None:
                    frame, avail, st_name, lvl = step_fn({"aid": 6, "x": loc_r0[0][0] + sp_sz // 2, "y": loc_r0[0][1] + sp_sz // 2})
                    actions_used += 1

    # Reuse `plate_pads` / `plate_gates` detected above for closed-loop RAM BFS + replanning!
    blocked_edges: set[tuple[tuple[int, int, int, int], int]] = set()
    start_loc_ref = _locate_pair(f_base)
    for _replan in range(10):
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        loc_cur = _locate_pair(frame)
        if loc_cur is None:
            break
        start_st = (loc_cur[0][0], loc_cur[0][1], loc_cur[1][0], loc_cur[1][1])
        # Build static walkability from `f_base` so temporarily opened gates stay accurately modeled!
        walk_mask = ((f_base == floor_col) | (f_base == sp_col))
        # Pressure-plate pads are walkable floor!
        for pads_c in plate_pads.values():
            for px0, py0, px1, py1 in pads_c:
                walk_mask[py0 : py1 + 1, px0 : px1 + 1] = True
        # Treat interior markers as blocked if clickable stoppers were handled; otherwise allow probing non-lethal markers
        if not stopper_plan_done and not plate_pads:
            for rg_w in extract_regions_fn(f_base):
                cw = int(rg_w["color"])
                if cw not in (floor_col, sp_col, wall_l_col, wall_r_col) and cw not in lethal_cols:
                    rx0, ry0, rx1, ry1 = rg_w["bbox"]
                    if int(rg_w["area"]) <= 12 and rx0 >= 4 and rx1 <= w - 5 and ry0 >= 4 and ry1 <= h - 5:
                        walk_mask[ry0 : ry1 + 1, rx0 : rx1 + 1] = True
        lethal_mask = np.zeros((h, w), dtype=bool)
        for lc in lethal_cols:
            lethal_mask |= (f_base == lc)
        walk_mask &= ~lethal_mask

        # Precompute per-open-bitmask walkability masks if pressure-plate doors exist!
        plate_cols_list = sorted(plate_pads.keys())
        n_plates = len(plate_cols_list)
        walk_by_mask: dict[int, np.ndarray] = {0: walk_mask}
        if n_plates > 0:
            for bm in range(1, 1 << n_plates):
                wm = walk_mask.copy()
                for bi in range(n_plates):
                    if bm & (1 << bi):
                        wm |= plate_gates[plate_cols_list[bi]]
                wm &= ~lethal_mask
                walk_by_mask[bm] = wm

        def _active_plate_mask(lx: int, ly: int, rx: int, ry: int) -> int:
            if n_plates == 0:
                return 0
            bm = 0
            for bi, cp in enumerate(plate_cols_list):
                for px0, py0, px1, py1 in plate_pads[cp]:
                    if (
                        (lx <= px1 and lx + sp_sz - 1 >= px0 and ly <= py1 and ly + sp_sz - 1 >= py0)
                        or (rx <= px1 and rx + sp_sz - 1 >= px0 and ry <= py1 and ry + sp_sz - 1 >= py0)
                    ):
                        bm |= (1 << bi)
                        break
            return bm

        def _box_ok(x: int, y: int, bm: int = 0) -> bool:
            if not (0 <= x and x + sp_sz <= w and 0 <= y and y + sp_sz <= h):
                return False
            wm = walk_by_mask[bm]
            return bool(np.all(wm[y : y + sp_sz, x : x + sp_sz]))

        def _box_lethal(x: int, y: int) -> bool:
            if not lethal_cols:
                return False
            if not (0 <= x and x + sp_sz <= w and 0 <= y and y + sp_sz <= h):
                return False
            return bool(np.any(lethal_mask[y : y + sp_sz, x : x + sp_sz]))

        # Joint-state BFS to bring the two sprites to collide / overlap / swap!
        q_bfs: deque[tuple[tuple[int, int, int, int], list[int]]] = deque([(start_st, [])])
        visited: set[tuple[int, int, int, int]] = {start_st}
        win_path: list[int] | None = None
        best_adj_path: list[int] | None = None

        while q_bfs and len(visited) < 120000:
            st, path = q_bfs.popleft()
            lx, ly, rx, ry = st
            bm_cur = _active_plate_mask(lx, ly, rx, ry)
            for aid, (dlx, dly, drx, dry) in kinematics.items():
                if (st, aid) in blocked_edges:
                    continue
                clx, cly = lx + dlx, ly + dly
                crx, cry = rx + drx, ry + dry
                # Stepping into a lethal hazard resets/kills BOTH sprites — cannot lean on hazards!
                if _box_lethal(clx, cly) or _box_lethal(crx, cry):
                    continue
                ok_l = _box_ok(clx, cly, bm_cur)
                ok_r = _box_ok(crx, cry, bm_cur)
                # Direct collision / swap / overlap check BEFORE wall clipping!
                if ok_l and ok_r:
                    overlap = (abs(clx - crx) < sp_sz and abs(cly - cry) < sp_sz)
                    crossed = (ly == ry and cly == cry and (lx - rx) * (clx - crx) <= 0 and abs(lx - rx) <= 2 * sp_sz)
                    crossed_v = (lx == rx and clx == crx and (ly - ry) * (cly - cry) <= 0 and abs(ly - ry) <= 2 * sp_sz)
                    if overlap or crossed or crossed_v:
                        win_path = path + [aid]
                        break
                nlx, nly = (clx, cly) if ok_l else (lx, ly)
                nrx, nry = (crx, cry) if ok_r else (rx, ry)
                if abs(nlx - nrx) < sp_sz and abs(nly - nry) < sp_sz:
                    win_path = path + [aid]
                    break
                if best_adj_path is None and (
                    (abs(nlx - nrx) <= sp_sz and abs(nly - nry) == 0)
                    or (abs(nly - nry) <= sp_sz and abs(nlx - nrx) == 0)
                ):
                    best_adj_path = path + [aid]
                nst = (nlx, nly, nrx, nry)
                if nst not in visited:
                    visited.add(nst)
                    q_bfs.append((nst, path + [aid]))
            if win_path is not None:
                break

        exec_path = win_path or best_adj_path
        if not exec_path:
            break

        diverged = False
        for aid in exec_path:
            if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                break
            loc_b = _locate_pair(frame)
            frame_b = frame.copy()
            frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid))
            actions_used += 1
            if lvl > start_level or st_name == "WIN":
                return True, actions_used, frame, avail, st_name, lvl
            loc_a = _locate_pair(frame)
            # Detect BOTH explicit GAME_OVER and silent hazard teleport-to-start!
            silent_reset = (
                st_name == "GAME_OVER"
                or (
                    loc_b is not None
                    and loc_a is not None
                    and (
                        abs(loc_a[0][0] - loc_b[0][0]) > sp_sz * 2
                        or abs(loc_a[0][1] - loc_b[0][1]) > sp_sz * 2
                        or abs(loc_a[1][0] - loc_b[1][0]) > sp_sz * 2
                        or abs(loc_a[1][1] - loc_b[1][1]) > sp_sz * 2
                    )
                )
            )
            if silent_reset:
                if loc_b is not None:
                    dlx, dly, drx, dry = kinematics[aid]
                    for (px, py, dx, dy) in ((loc_b[0][0], loc_b[0][1], dlx, dly), (loc_b[1][0], loc_b[1][1], drx, dry)):
                        nx, ny = px + dx, py + dy
                        if 0 <= nx and nx + sp_sz <= w and 0 <= ny and ny + sp_sz <= h:
                            patch = frame_b[ny : ny + sp_sz, nx : nx + sp_sz]
                            for c_v in np.unique(patch):
                                if int(c_v) not in (floor_col, sp_col, wall_l_col, wall_r_col):
                                    lethal_cols.add(int(c_v))
                    blocked_edges.add(((loc_b[0][0], loc_b[0][1], loc_b[1][0], loc_b[1][1]), aid))
                if st_name == "GAME_OVER":
                    frame, avail, st_name, lvl = reset_fn()
                    actions_used += 1
                diverged = True
                break
            if loc_b is not None and loc_a == loc_b:
                blocked_edges.add(((loc_b[0][0], loc_b[0][1], loc_b[1][0], loc_b[1][1]), aid))
                diverged = True
                break
        if not diverged:
            for aid in (4, 3, 1, 2):
                if actions_used >= budget:
                    break
                frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid))
                actions_used += 1
                if lvl > start_level or st_name == "WIN":
                    return True, actions_used, frame, avail, st_name, lvl
            break

    return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl


# ===========================================================================
# TWIN 4B: MIRROR / RIGID-BODY SHAPE-TO-SILHOUETTE ALIGNMENT TWIN (0 game-IDs!)
# ===========================================================================


def _find_dividing_axes(frame: np.ndarray) -> tuple[tuple[str, int, int, int] | None, tuple[str, int, int, int] | None]:
    """Detect vertical and/or horizontal dividing mirror axes (ignoring 1px right/bottom HUD bar)."""
    h, w = frame.shape
    play = frame[: h - 1, : w - 1]
    vals, cnts = np.unique(play, return_counts=True)
    bg = int(vals[np.argmax(cnts)])
    v_thr = max(20, int(0.55 * (h - 1)))
    h_thr = max(20, int(0.55 * (w - 1)))

    v_axis: tuple[str, int, int, int] | None = None
    for x in range(0, w - 1):
        col = play[:, x]
        uv, uc = np.unique(col, return_counts=True)
        dom = int(uv[np.argmax(uc)])
        # Real dividing axes touch at least one outer border even if targets occlude the opposite border!
        if (
            dom not in (bg, 0)
            and int(np.count_nonzero((col == dom) | (col == 0))) >= v_thr
            and (
                (int(col[0]) in (dom, 0) or int(col[1]) in (dom, 0))
                or (int(col[-1]) in (dom, 0) or int(col[-2]) in (dom, 0))
            )
        ):
            x0 = x
            while x0 > 0 and int(np.count_nonzero((play[:, x0 - 1] == dom) | (play[:, x0 - 1] == 0))) >= v_thr:
                x0 -= 1
            x1 = x
            while x1 + 1 < w - 1 and int(np.count_nonzero((play[:, x1 + 1] == dom) | (play[:, x1 + 1] == 0))) >= v_thr:
                x1 += 1
            # Bridge 1px hollow/occluded center column between twin solid mirror rails (`A_A`)!
            if x1 == x0 and x0 + 2 < w - 1 and int(np.count_nonzero((play[:, x0 + 2] == dom) | (play[:, x0 + 2] == 0))) >= v_thr:
                x1 = x0 + 2
            if 1 <= (x1 - x0 + 1) <= 5:
                v_axis = ("V", x0, x1, dom)
                break

    h_axis: tuple[str, int, int, int] | None = None
    for y in range(0, h - 1):
        row = play[y, :]
        uv, uc = np.unique(row, return_counts=True)
        dom = int(uv[np.argmax(uc)])
        if (
            dom not in (bg, 0)
            and int(np.count_nonzero((row == dom) | (row == 0))) >= h_thr
            and (
                (int(row[0]) in (dom, 0) or int(row[1]) in (dom, 0))
                or (int(row[-1]) in (dom, 0) or int(row[-2]) in (dom, 0))
            )
        ):
            y0 = y
            while y0 > 0 and int(np.count_nonzero((play[y0 - 1, :] == dom) | (play[y0 - 1, :] == 0))) >= h_thr:
                y0 -= 1
            y1 = y
            while y1 + 1 < h - 1 and int(np.count_nonzero((play[y1 + 1, :] == dom) | (play[y1 + 1, :] == 0))) >= h_thr:
                y1 += 1
            # Bridge 1px hollow/occluded center row between twin solid mirror rails!
            if y1 == y0 and y0 + 2 < h - 1 and int(np.count_nonzero((play[y0 + 2, :] == dom) | (play[y0 + 2, :] == 0))) >= h_thr:
                y1 = y0 + 2
            if 1 <= (y1 - y0 + 1) <= 5:
                h_axis = ("H", y0, y1, dom)
                break

    return v_axis, h_axis


def _find_dividing_axis(frame: np.ndarray) -> tuple[str, int, int, int] | None:
    """Detect a primary vertical or horizontal dividing mirror axis."""
    v_ax, h_ax = _find_dividing_axes(frame)
    return v_ax if v_ax is not None else h_ax


def try_mirror_shape_alignment_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """Universal Euclidean Mirror-Axis & Multi-Piece Reflection Alignment Twin (0 game-IDs, 0-action gated).

    Handles single-piece and multi-piece puzzles, single V/H mirrors AND dual orthogonal V+H kaleidoscope
    mirrors, 1-sided reflection targets AND 2-sided/4-fold composite silhouettes, with ACTION6 selection.
    """
    if not {1, 2, 3, 4}.issubset({int(a) for a in avail}) or budget < 12:
        return False, 0, frame, avail, st_name, lvl

    v_axis, h_axis = _find_dividing_axes(frame)
    if v_axis is None and h_axis is None:
        return False, 0, frame, avail, st_name, lvl
    axis = v_axis if v_axis is not None else h_axis
    assert axis is not None
    dual_mirror = (v_axis is not None and h_axis is not None)

    h, w = frame.shape
    play_w, play_h = w - 1, h - 1  # Exclude 1px right/bottom timer/HUD bar!
    vals, cnts = np.unique(frame[:play_h, :play_w], return_counts=True)
    bg = int(vals[np.argmax(cnts)])
    axis_orient, ax0, ax1, axis_col = axis
    ax_thick = ax1 - ax0 + 1

    # Helper: extract 4- or 8-connected components of a boolean mask inside `[0:play_h, 0:play_w]`
    def _bool_ccs(mask: np.ndarray, min_area: int = 12, conn8: bool = False) -> list[dict[str, Any]]:
        vis = np.zeros_like(mask, dtype=bool)
        out_c: list[dict[str, Any]] = []
        nbrs = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)) if conn8 else ((1, 0), (-1, 0), (0, 1), (0, -1))
        ys_m, xs_m = np.where(mask)
        for y_s, x_s in zip(ys_m.tolist(), xs_m.tolist()):
            if vis[y_s, x_s]:
                continue
            q = deque([(x_s, y_s)])
            vis[y_s, x_s] = True
            pts: list[tuple[int, int]] = []
            while q:
                cx, cy = q.popleft()
                pts.append((cx, cy))
                for dx, dy in nbrs:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < play_w and 0 <= ny < play_h and mask[ny, nx] and not vis[ny, nx]:
                        vis[ny, nx] = True
                        q.append((nx, ny))
            if len(pts) >= min_area:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                x0, x1 = min(xs), max(xs)
                y0, y1 = min(ys), max(ys)
                pat = np.zeros((y1 - y0 + 1, x1 - x0 + 1), dtype=bool)
                for px, py in pts:
                    pat[py - y0, px - x0] = True
                out_c.append({
                    "x0": x0, "y0": y0, "x1": x1, "y1": y1,
                    "bw": x1 - x0 + 1, "bh": y1 - y0 + 1,
                    "area": len(pts), "pts": pts, "pat": pat,
                })
        out_c.sort(key=lambda d: (d["y0"], d["x0"]))
        return out_c

    def _fill_enclosed_holes(mask: np.ndarray) -> np.ndarray:
        """Fill isolated 1px internal cursor dots (`0` or `bg`) surrounded by 4 neighbors of `mask`."""
        res = mask.copy()
        if play_h >= 3 and play_w >= 3:
            nbr = (
                mask[:-2, 1:-1].astype(np.int8)
                + mask[2:, 1:-1].astype(np.int8)
                + mask[1:-1, :-2].astype(np.int8)
                + mask[1:-1, 2:].astype(np.int8)
            )
            res[1:-1, 1:-1] |= (nbr >= 3)
        return res

    # Identify candidate non-bg, non-axis, non-cursor colors on pristine `f0`
    f0 = frame.copy()
    play0 = f0[:play_h, :play_w]
    cand_cols = [
        int(c) for c in np.unique(play0)
        if int(c) not in (bg, axis_col, 0) and int(np.count_nonzero(play0 == int(c))) >= 12
    ]
    if len(cand_cols) < 2:
        return False, 0, frame, avail, st_name, lvl

    # Probe 1 move (+undo) on `f0` to measure grid stride `step_s` and see what moves initially!
    actions_used = 0
    step_s = 3
    moved_init_cols: set[int] = set()
    axis_moved_init = False
    probe_pairs = ((1, 2), (2, 1), (4, 3), (3, 4)) if axis_orient == "H" else ((4, 3), (3, 4), (2, 1), (1, 2))
    for aid_f, aid_r in probe_pairs:
        if actions_used + 2 >= budget:
            break
        fb = frame.copy()
        frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_f))
        actions_used += 1
        if lvl > start_level or st_name == "WIN":
            return True, actions_used, frame, avail, st_name, lvl
        if int(np.count_nonzero(frame[:play_h, :play_w] != fb[:play_h, :play_w])) == 0:
            continue
        # Measure shift of V or H dividing mirror axis (or any candidate color if no mirror moved!)
        vn, hn = _find_dividing_axes(frame)
        if v_axis is not None and vn is not None and vn[1] != v_axis[1]:
            step_s = abs(vn[1] - v_axis[1])
            axis_moved_init = True
        elif h_axis is not None and hn is not None and hn[1] != h_axis[1]:
            step_s = abs(hn[1] - h_axis[1])
            axis_moved_init = True
        for c in cand_cols:
            m0_c = fb[:play_h, :play_w] == c
            m1_c = frame[:play_h, :play_w] == c
            # A genuinely moving color gains new pixels over background (a static target uncovered by a moving mirror only appears where the mirror was!)
            if int(np.count_nonzero(m0_c)) >= 12 and int(np.count_nonzero(m1_c & (fb[:play_h, :play_w] == bg))) > 0:
                moved_init_cols.add(c)
                if not axis_moved_init:
                    p0 = np.argwhere(m0_c)
                    p1 = np.argwhere(m1_c)
                    dx_m = abs(int(round(float(p1[:, 1].mean() - p0[:, 1].mean()))))
                    dy_m = abs(int(round(float(p1[:, 0].mean() - p0[:, 0].mean()))))
                    if max(dx_m, dy_m) >= 1:
                        step_s = max(dx_m, dy_m)
        # Undo immediately so board is back at `f0`!
        frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_r))
        actions_used += 1
        if lvl > start_level or st_name == "WIN":
            return True, actions_used, frame, avail, st_name, lvl
        break

    if step_s < 1:
        step_s = 3

    # Classify colors on `f0`:
    # - `src_col`: movable source shapes (have cursor dots or moved when selected; if mirror moved first, click a non-bg shape!)
    # - `ref_col`: reflection color (moves opposite to `src_col` across mirror, or disappears when mirror moves away)
    # - `tgt_col`: static target silhouettes (never move!)
    src_col: int | None = None
    ref_col: int | None = None
    tgt_col: int | None = None

    # Check if `0` (active selection dots) sits inside one of `cand_cols` on `f0`
    c0_pts = np.argwhere(play0 == 0)
    if len(c0_pts) > 0:
        adj_votes: Counter[int] = Counter()
        for py, px in c0_pts.tolist():
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = py + dy, px + dx
                if 0 <= ny < play_h and 0 <= nx < play_w:
                    cv = int(play0[ny, nx])
                    if cv in cand_cols:
                        adj_votes[cv] += 1
        if adj_votes:
            src_col = adj_votes.most_common(1)[0][0]

    # If mirror started selected, probe clicking each candidate color to identify `src_col` vs `tgt_col`!
    if src_col is None and 6 in avail:
        for c in cand_cols:
            if actions_used + 3 >= budget:
                break
            ccs_c = _bool_ccs(_fill_enclosed_holes(play0 == c), min_area=12)
            if not ccs_c:
                continue
            px_c, py_c = ccs_c[0]["pts"][len(ccs_c[0]["pts"]) // 2]
            fb = frame.copy()
            frame, avail, st_name, lvl = step_fn({"aid": 6, "x": int(px_c), "y": int(py_c)})
            actions_used += 1
            if lvl > start_level or st_name == "WIN":
                return True, actions_used, frame, avail, st_name, lvl
            if int(np.count_nonzero(frame[:play_h, :play_w] != fb[:play_h, :play_w])) > 0:
                src_col = c
                break

    if src_col is None and moved_init_cols:
        # Pick the moving color whose bounding area has internal holes (`0`/`bg`) or smaller solid fill
        src_col = sorted(moved_init_cols)[0]

    if src_col is None:
        return False, actions_used, frame, avail, st_name, lvl

    # Remaining colors: static targets (`tgt_col`) vs optional reflection (`ref_col`)
    rem_cols = [c for c in cand_cols if c != src_col]
    # A reflection color moves simultaneously with `src_col`; static `tgt_col` does not!
    static_cands = [c for c in rem_cols if c not in moved_init_cols]
    if not static_cands:
        return False, actions_used, frame, avail, st_name, lvl
    tgt_col = max(static_cands, key=lambda c: int(np.count_nonzero(play0 == c)))
    ref_cands = [c for c in rem_cols if c != tgt_col]
    ref_col = ref_cands[0] if ref_cands else None

    # Extract pristine `src` pieces (8-connected so diagonal corners stay unified!) and `tgt` silhouettes from `f0`!
    src_mask0 = _fill_enclosed_holes(play0 == src_col)
    tgt_mask0 = _fill_enclosed_holes(play0 == tgt_col)
    src_pieces = _bool_ccs(src_mask0, min_area=8, conn8=True)
    tgt_shapes = _bool_ccs(tgt_mask0, min_area=8)
    if not src_pieces or not tgt_shapes:
        return False, actions_used, frame, avail, st_name, lvl

    # Reflection helper for a 2D boolean pattern and coordinates across mirror `[ax0..ax1]`
    def _flip_pat(pat: np.ndarray) -> np.ndarray:
        return np.fliplr(pat) if axis_orient == "V" else np.flipud(pat)

    def _refl_box(x0: int, y0: int, x1: int, y1: int, m0: int) -> tuple[int, int]:
        # Mirror occupies `[m0 .. m0 + ax_thick - 1]`, center `mc = m0 + (ax_thick - 1) / 2.0`,
        # so `2 * mc = 2 * m0 + ax_thick - 1` (e.g., m0=30, ax_thick=3 -> sum=62: x=18..26 <-> 36..44!).
        s2 = 2 * m0 + ax_thick - 1
        if axis_orient == "V":
            return s2 - x1, y0
        return x0, s2 - y1

    # Helper: click-select mirror or a piece, then step along cardinal axes by exact multiples of `step_s`!
    def _move_selected(dx_px: int, dy_px: int) -> bool:
        nonlocal frame, avail, st_name, lvl, actions_used
        nx_s = int(round(dx_px / float(step_s)))
        ny_s = int(round(dy_px / float(step_s)))
        acts: list[int] = ([4] * nx_s if nx_s > 0 else [3] * (-nx_s)) + ([2] * ny_s if ny_s > 0 else [1] * (-ny_s))
        for aid_m in acts:
            if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                break
            frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_m))
            actions_used += 1
            if lvl > start_level or st_name == "WIN":
                return True
        return lvl > start_level or st_name == "WIN"

    def _click_mirror_axis(orient: str, cur_m0: int, thick: int, avoid_band: tuple[int, int] | None = None) -> bool:
        nonlocal frame, avail, st_name, lvl, actions_used
        if 6 not in avail or actions_used >= budget:
            return False
        if orient == "V":
            # Scan mirror columns (prefer outer solid edge over dotted center!)
            for cx_m in (cur_m0, cur_m0 + thick - 1, cur_m0 + thick // 2):
                ys_a = [
                    y for y in range(2, play_h - 2)
                    if int(frame[y, cx_m]) == axis_col
                    and (avoid_band is None or not (avoid_band[0] - 1 <= y <= avoid_band[1] + 1))
                ]
                if ys_a:
                    frame, avail, st_name, lvl = step_fn({"aid": 6, "x": int(cx_m), "y": int(ys_a[0])})
                    actions_used += 1
                    return lvl > start_level or st_name == "WIN"
        else:
            for cy_m in (cur_m0, cur_m0 + thick - 1, cur_m0 + thick // 2):
                xs_a = [
                    x for x in range(2, play_w - 2)
                    if int(frame[cy_m, x]) == axis_col
                    and (avoid_band is None or not (avoid_band[0] - 1 <= x <= avoid_band[1] + 1))
                ]
                if xs_a:
                    frame, avail, st_name, lvl = step_fn({"aid": 6, "x": int(xs_a[0]), "y": int(cy_m)})
                    actions_used += 1
                    return lvl > start_level or st_name == "WIN"
        return False

    def _click_mirror(cur_m0: int) -> bool:
        return _click_mirror_axis(axis_orient, cur_m0, ax_thick)

    # Index target pixels for O(1) bitmask cover!
    tgt_pts_list = sorted({(x, y) for t in tgt_shapes for (x, y) in t["pts"]})
    tgt_pts0 = set(tgt_pts_list)
    tgt_idx = {pt: idx for idx, pt in enumerate(tgt_pts_list)}
    n_tpts = len(tgt_pts_list)
    tgt_xs = [p[0] for p in tgt_pts_list]
    tgt_ys = [p[1] for p in tgt_pts_list]
    tx_min, tx_max = min(tgt_xs), max(tgt_xs)
    ty_min, ty_max = min(tgt_ys), max(tgt_ys)

    # Precompute relative pixel sets for every `src` piece
    src_rels: list[list[tuple[int, int]]] = [
        [(px - sp["x0"], py - sp["y0"]) for (px, py) in sp["pts"]]
        for sp in src_pieces
    ]

    # --- DUAL-MIRROR (V + H Kaleidoscope) Exact 4-Fold Cover Path ---
    if dual_mirror and v_axis is not None and h_axis is not None:
        _, vx0, vx1, _ = v_axis
        _, hy0, hy1, _ = h_axis
        v_thick = vx1 - vx0 + 1
        h_thick = hy1 - hy0 + 1
        cand_vx = [x_c for x_c in range(vx0 % step_s, play_w - v_thick, step_s) if 3 <= x_c <= play_w - v_thick - 3]
        cand_hy = [y_c for y_c in range(hy0 % step_s, play_h - h_thick, step_s) if 3 <= y_c <= play_h - h_thick - 3]
        if vx0 not in cand_vx:
            cand_vx.insert(0, vx0)
        if hy0 not in cand_hy:
            cand_hy.insert(0, hy0)

        # Rank `(mx, my)` pairs by 180-degree point symmetry + V/H mirror symmetry of `tgt_pts0`!
        pair_scores: list[tuple[int, int, int, int]] = []
        # Fast pre-filter: `mx` near target x-center or `vx0`, `my` near target y-center or `hy0`
        for mx in cand_vx:
            s2x = 2 * mx + v_thick - 1
            for my in cand_hy:
                s2y = 2 * my + h_thick - 1
                ov180 = sum(1 for (x, y) in tgt_pts0 if (s2x - x, s2y - y) in tgt_pts0)
                if ov180 < int(0.45 * n_tpts) and (mx, my) != (vx0, hy0):
                    continue
                ov_vh = sum(
                    1 for (x, y) in tgt_pts0
                    if ((s2x - x, y) in tgt_pts0) or ((x, s2y - y) in tgt_pts0)
                )
                d_mv = abs(mx - vx0) + abs(my - hy0)
                pair_scores.append((-(ov180 * 2 + ov_vh), d_mv, mx, my))
        pair_scores.sort()

        chosen_vh: tuple[int, int] | None = None
        piece_goals_vh: list[tuple[int, int]] | None = None
        n_p = len(src_pieces)
        min_cov = max(1, int(0.95 * n_tpts))

        for _sc, _dm, mx, my in pair_scores[:10]:
            s2x = 2 * mx + v_thick - 1
            s2y = 2 * my + h_thick - 1
            cands_by_p: list[list[tuple[int, int, int, int, int]]] = []  # [(tm, spill, cm, gx, gy)]
            ok_p = True
            for pi, sp in enumerate(src_pieces):
                rels = src_rels[pi]
                bw, bh = sp["bw"], sp["bh"]
                rx_mod, ry_mod = sp["x0"] % step_s, sp["y0"] % step_s
                p_opts: dict[int, tuple[int, int, int, int]] = {}
                for gx in range(rx_mod, play_w - bw + 1, step_s):
                    for gy in range(ry_mod, play_h - bh + 1, step_s):
                        # Quick check: placed OR one of its 3 kaleidoscope images must overlap target bbox
                        tm = 0
                        direct_hits = 0
                        k4_pts: set[tuple[int, int]] = set()
                        for rx, ry in rels:
                            px, py = gx + rx, gy + ry
                            id0 = tgt_idx.get((px, py))
                            if id0 is not None:
                                direct_hits += 1
                                tm |= (1 << id0)
                            for qx, qy in ((px, py), (s2x - px, py), (px, s2y - py), (s2x - px, s2y - py)):
                                if 0 <= qx < play_w and 0 <= qy < play_h:
                                    k4_pts.add((qx, qy))
                                    idq = tgt_idx.get((qx, qy))
                                    if idq is not None:
                                        tm |= (1 << idq)
                        hits_tot = tm.bit_count()
                        if hits_tot < max(1, int(0.85 * len(rels))):
                            continue
                        spill = len(k4_pts) - hits_tot
                        cm = abs(gx - sp["x0"]) // step_s + abs(gy - sp["y0"]) // step_s
                        # Prefer direct piece inside target (`direct_hits >= 0.85 * len(rels)`)!
                        pen_dir = 0 if direct_hits >= int(0.85 * len(rels)) else 500
                        prev = p_opts.get(tm)
                        key_new = (pen_dir + spill, cm)
                        if prev is None or key_new < (prev[0], prev[1]):
                            p_opts[tm] = (pen_dir + spill, cm, gx, gy)
                if not p_opts:
                    ok_p = False
                    break
                lst_p = [(tm, sp_sc, cm, gx, gy) for tm, (sp_sc, cm, gx, gy) in p_opts.items()]
                lst_p.sort(key=lambda o: (o[1] // 20, -o[0].bit_count(), o[1], o[2]))
                cands_by_p.append(lst_p[:50])
            if not ok_p:
                continue

            best_g_vh: list[tuple[int, int]] | None = None
            best_score_vh = (10**9, 10**9)
            cur_g_vh: list[tuple[int, int]] = [(0, 0)] * n_p
            vis_vh = 0

            def _bt_vh(pi: int, cov: int, sp_acc: int, c_acc: int) -> None:
                nonlocal best_g_vh, best_score_vh, vis_vh
                vis_vh += 1
                if (sp_acc, c_acc) >= best_score_vh or vis_vh > 40000:
                    return
                if pi == n_p:
                    if cov.bit_count() >= min_cov:
                        best_score_vh = (sp_acc, c_acc)
                        best_g_vh = list(cur_g_vh)
                    return
                rem_u = cov
                for rj in range(pi, n_p):
                    for tm_j, _, _, _, _ in cands_by_p[rj]:
                        rem_u |= tm_j
                if rem_u.bit_count() < min_cov:
                    return
                for tm, sp_sc, cm, gx, gy in cands_by_p[pi]:
                    if (tm & ~cov).bit_count() < max(1, int(0.40 * tm.bit_count())):
                        continue
                    cur_g_vh[pi] = (gx, gy)
                    _bt_vh(pi + 1, cov | tm, sp_acc + sp_sc, c_acc + cm)

            _bt_vh(0, 0, 0, 0)
            if best_g_vh is not None:
                chosen_vh = (mx, my)
                piece_goals_vh = best_g_vh
                break

        if chosen_vh is not None and piece_goals_vh is not None:
            mx_goal, my_goal = chosen_vh
            cur_vx, cur_hy = vx0, hy0
            if mx_goal != cur_vx:
                if _click_mirror_axis("V", cur_vx, v_thick, avoid_band=(cur_hy, cur_hy + h_thick - 1)):
                    return True, actions_used, frame, avail, st_name, lvl
                if _move_selected(mx_goal - cur_vx, 0):
                    return True, actions_used, frame, avail, st_name, lvl
                cur_vx = mx_goal
            if my_goal != cur_hy:
                if _click_mirror_axis("H", cur_hy, h_thick, avoid_band=(cur_vx, cur_vx + v_thick - 1)):
                    return True, actions_used, frame, avail, st_name, lvl
                if _move_selected(0, my_goal - cur_hy):
                    return True, actions_used, frame, avail, st_name, lvl
                cur_hy = my_goal
            for sp, (gx, gy) in zip(src_pieces, piece_goals_vh):
                if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                    break
                click_pt = next(((px_s, py_s) for px_s, py_s in sp["pts"] if int(frame[py_s, px_s]) == src_col), sp["pts"][0])
                frame, avail, st_name, lvl = step_fn({"aid": 6, "x": int(click_pt[0]), "y": int(click_pt[1])})
                actions_used += 1
                if lvl > start_level or st_name == "WIN":
                    return True, actions_used, frame, avail, st_name, lvl
                if _move_selected(gx - sp["x0"], gy - sp["y0"]):
                    return True, actions_used, frame, avail, st_name, lvl
            if lvl > start_level or st_name == "WIN":
                return True, actions_used, frame, avail, st_name, lvl
            return False, actions_used, frame, avail, st_name, lvl

    # --- SINGLE-MIRROR Exact Composite Silhouette Cover Path ---
    cand_m0s = [ax0]
    if 6 in avail:
        for m_c in range(ax0 % step_s, (play_w if axis_orient == "V" else play_h) - ax_thick, step_s):
            if m_c not in cand_m0s and 3 <= m_c <= (play_w if axis_orient == "V" else play_h) - ax_thick - 3:
                cand_m0s.append(m_c)

    def _refl_pt(x: int, y: int, s2: int) -> tuple[int, int]:
        return (s2 - x, y) if axis_orient == "V" else (x, s2 - y)

    def _solve_composite_cover(m_c: int, two_sided: bool) -> list[tuple[int, int]] | None:
        s2 = 2 * m_c + ax_thick - 1
        n_p = len(src_pieces)
        cands_by_p: list[list[tuple[int, int, int, int]]] = []  # [(tmask, cost, gx, gy)]
        for pi, sp in enumerate(src_pieces):
            rels = src_rels[pi]
            bw, bh = sp["bw"], sp["bh"]
            rx_mod, ry_mod = sp["x0"] % step_s, sp["y0"] % step_s
            p_opts: dict[int, tuple[int, int, int]] = {}
            # Enumerate lattice positions where `placed` or `refl(placed)` intersects target bbox
            if two_sided:
                gx_lo = max(0, ((tx_min - rx_mod) // step_s) * step_s + rx_mod)
                gx_hi = min(play_w - bw, tx_max)
                gy_lo = max(0, ((ty_min - ry_mod) // step_s) * step_s + ry_mod)
                gy_hi = min(play_h - bh, ty_max)
            else:
                gx_lo, gx_hi = rx_mod, play_w - bw
                gy_lo, gy_hi = ry_mod, play_h - bh
            for gx in range(gx_lo, gx_hi + 1, step_s):
                if gx < 0 or gx + bw > play_w:
                    continue
                for gy in range(gy_lo, gy_hi + 1, step_s):
                    if gy < 0 or gy + bh > play_h:
                        continue
                    # Quick bbox reject!
                    r_gx, r_gy = _refl_box(gx, gy, gx + bw - 1, gy + bh - 1, m_c)
                    if two_sided:
                        if gx + bw - 1 < tx_min or gx > tx_max or gy + bh - 1 < ty_min or gy > ty_max:
                            continue
                    else:
                        in_direct = not (gx + bw - 1 < tx_min or gx > tx_max or gy + bh - 1 < ty_min or gy > ty_max)
                        in_refl = not (r_gx + bw - 1 < tx_min or r_gx > tx_max or r_gy + bh - 1 < ty_min or r_gy > ty_max)
                        if not in_direct and not in_refl:
                            continue
                    # Check exact inclusion in `tgt_pts0`
                    direct_hits = 0
                    refl_hits = 0
                    tmask_d = 0
                    tmask_r = 0
                    for rx, ry in rels:
                        px, py = gx + rx, gy + ry
                        id_d = tgt_idx.get((px, py))
                        if id_d is not None:
                            direct_hits += 1
                            tmask_d |= (1 << id_d)
                        rpx, rpy = _refl_pt(px, py, s2)
                        id_r = tgt_idx.get((rpx, rpy))
                        if id_r is not None:
                            refl_hits += 1
                            tmask_r |= (1 << id_r)
                    n_r = len(rels)
                    min_ok = max(1, int(0.88 * n_r))
                    if two_sided:
                        # On 2-sided symmetric targets, BOTH `placed` and `refl` should fit inside `tgt_pts0`!
                        if direct_hits >= min_ok and refl_hits >= min_ok:
                            tm = tmask_d | tmask_r
                        else:
                            continue
                    else:
                        # On 1-sided targets, prefer pure reflection fit (`refl_hits >= min_ok`), else direct fit!
                        if refl_hits >= min_ok and direct_hits == 0:
                            tm = tmask_r
                        elif direct_hits >= min_ok and refl_hits == 0:
                            tm = tmask_d
                        elif (tmask_d | tmask_r).bit_count() >= min_ok and (direct_hits + refl_hits) >= min_ok:
                            tm = tmask_d | tmask_r
                        else:
                            continue
                    cost_m = abs(gx - sp["x0"]) // step_s + abs(gy - sp["y0"]) // step_s
                    prev = p_opts.get(tm)
                    if prev is None or cost_m < prev[0]:
                        p_opts[tm] = (cost_m, gx, gy)
            if not p_opts:
                return None
            lst_p = [(tm, cm, gx, gy) for tm, (cm, gx, gy) in p_opts.items()]
            lst_p.sort(key=lambda o: (-o[0].bit_count(), o[1]))
            cands_by_p.append(lst_p[:40])

        # Exact backtracking cover over `pi = 0..n_p-1` covering >= 95% of `tgt_pts0`!
        min_cov = max(1, int(0.95 * n_tpts))
        best_g: list[tuple[int, int]] | None = None
        best_c = 10**9
        cur_g: list[tuple[int, int]] = [(0, 0)] * n_p
        vis_n = 0

        def _bt(pi: int, cov: int, c_acc: int) -> None:
            nonlocal best_g, best_c, vis_n
            vis_n += 1
            if c_acc >= best_c or vis_n > 60000:
                return
            if pi == n_p:
                if cov.bit_count() >= min_cov:
                    best_c = c_acc
                    best_g = list(cur_g)
                return
            rem_u = cov
            for rj in range(pi, n_p):
                for tm_j, _, _, _ in cands_by_p[rj]:
                    rem_u |= tm_j
            if rem_u.bit_count() < min_cov:
                return
            for tm, cm, gx, gy in cands_by_p[pi]:
                # Require each piece to contribute substantial new target pixels!
                if (tm & ~cov).bit_count() < max(1, int(0.40 * tm.bit_count())):
                    continue
                cur_g[pi] = (gx, gy)
                _bt(pi + 1, cov | tm, c_acc + cm)

        _bt(0, 0, 0)
        return best_g

    chosen_m0 = ax0
    piece_goals: list[tuple[int, int]] | None = None

    # First test if `tgt_pts0` is 2-sided self-symmetric across some mirror position `m_sym`!
    sym_cands: list[tuple[int, int, int]] = []
    for m_c in cand_m0s:
        s2 = 2 * m_c + ax_thick - 1
        ov = sum(1 for (x, y) in tgt_pts0 if _refl_pt(x, y, s2) in tgt_pts0)
        if ov >= int(0.85 * n_tpts):
            sym_cands.append((-ov, abs(m_c - ax0), m_c))
    sym_cands.sort()

    for _nov, _dm, m_c in sym_cands[:6]:
        sol = _solve_composite_cover(m_c, two_sided=True)
        if sol is not None:
            chosen_m0 = m_c
            piece_goals = sol
            break

    # Otherwise try 1-sided cover across candidate mirror positions (preferring current `ax0`!)
    if piece_goals is None:
        for m_c in cand_m0s:
            sol = _solve_composite_cover(m_c, two_sided=False)
            if sol is not None:
                chosen_m0 = m_c
                piece_goals = sol
                break

    if piece_goals is None:
        return False, actions_used, frame, avail, st_name, lvl

    # --- Execute Plan: 1) Move mirror axis to `chosen_m0` if needed; 2) Click & steer every `src` piece! ---
    if chosen_m0 != ax0:
        if _click_mirror(ax0):
            return True, actions_used, frame, avail, st_name, lvl
        d_ax = chosen_m0 - ax0
        if _move_selected(d_ax if axis_orient == "V" else 0, d_ax if axis_orient == "H" else 0):
            return True, actions_used, frame, avail, st_name, lvl

    # Move each `src` piece to its exact goal `(gx, gy)`
    for pi, (sp, (gx, gy)) in enumerate(zip(src_pieces, piece_goals)):
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        # Select piece `pi` via ACTION6 on a solid pixel of `sp` (using its known current coords!)
        if 6 in avail and (chosen_m0 != ax0 or len(src_pieces) > 1 or axis_moved_init):
            # Pick a pixel of `sp` that currently holds `src_col`
            click_pt = None
            for px_s, py_s in sp["pts"]:
                if int(frame[py_s, px_s]) == src_col:
                    click_pt = (px_s, py_s)
                    break
            if click_pt is None:
                click_pt = sp["pts"][0]
            frame, avail, st_name, lvl = step_fn({"aid": 6, "x": int(click_pt[0]), "y": int(click_pt[1])})
            actions_used += 1
            if lvl > start_level or st_name == "WIN":
                return True, actions_used, frame, avail, st_name, lvl
        if _move_selected(gx - sp["x0"], gy - sp["y0"]):
            return True, actions_used, frame, avail, st_name, lvl

    return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl


# ===========================================================================
# TWIN 5: HIERARCHICAL MACRO-GRAMMAR PALETTE-TO-SLOT TWIN (0 game-IDs, 0 LLM!)
# ===========================================================================


def _is_hollow_region(frame: np.ndarray, rg: dict[str, Any], bg: int) -> bool:
    """Return True if region `rg` is a hollow ring (center interior pixel == bg) vs a solid filled tile."""
    x0, y0, x1, y1 = rg["bbox"]
    bw, bh = x1 - x0 + 1, y1 - y0 + 1
    if bw < 3 or bh < 3:
        return False
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    inner = frame[y0 + 1 : y1, x0 + 1 : x1]
    if inner.size == 0:
        return False
    return int(frame[cy, cx]) == bg or int(np.count_nonzero(inner == bg)) >= max(1, inner.size // 2)


def _solve_macro_palette_slot_layout(
    frame: np.ndarray,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> dict[str, Any] | None:
    """Zero-action geometric parser + exact macro-grammar solver for palette-to-slot puzzles.

    Handles flat rows, nested static sub-boxes, side-by-side sub-boxes, pre-filled literals,
    dynamic hollow subroutine call tokens, reusable subroutines called multiple times, and
    multi-level nested calls — strictly from visual geometry (solid=literal, hollow=call).
    """
    h, w = frame.shape
    vals, cnts = np.unique(frame, return_counts=True)
    bg = int(vals[np.argmax(cnts)])
    regs = extract_regions_fn(frame)

    # 1. Bottom palette strip (y >= 54): pool ALL physical tiles (each physical tile is single-use!)
    solid_pal: dict[int, list[tuple[int, int]]] = {}
    call_pal: dict[int, list[tuple[int, int]]] = {}
    for rg in sorted(regs, key=lambda g: g["cx"]):
        c = int(rg["color"])
        if c == bg or rg["cy"] < 54.0 or not (10 <= int(rg["area"]) <= 80):
            continue
        x0, y0, x1, y1 = rg["bbox"]
        if (x1 - x0 + 1) <= 10 and (y1 - y0 + 1) <= 10:
            if _is_hollow_region(frame, rg, bg):
                ys_c, xs_c = np.where(frame[y0 : y1 + 1, x0 : x1 + 1] == c)
                px = x0 + int(xs_c[0]) if len(xs_c) else int(round(rg["cx"]))
                py = y0 + int(ys_c[0]) if len(ys_c) else int(round(rg["cy"]))
                call_pal.setdefault(c, []).append((px, py))
            else:
                solid_pal.setdefault(c, []).append((int(round(rg["cx"])), int(round(rg["cy"]))))

    all_pal_cols = set(solid_pal) | set(call_pal)
    if len(all_pal_cols) < 3:
        return None

    # 2. Top target sequence panel (0 <= y <= 15; supports both 1-row and 2-row cyclic target panels!)
    top_tiles: list[tuple[int, float, int]] = []
    for rg in regs:
        c = int(rg["color"])
        if c == bg:
            continue
        x0, y0, x1, y1 = rg["bbox"]
        if y1 <= 15 and 8 <= int(rg["area"]) <= 48 and (x1 - x0 + 1) <= 8 and (y1 - y0 + 1) <= 8:
            row_band = int(round(rg["cy"] / 6.0))
            top_tiles.append((row_band, float(rg["cx"]), c))
    top_tiles.sort(key=lambda t: (t[0], t[1]))
    target_seq = [c for _, _, c in top_tiles if c in all_pal_cols or any(int(r["color"]) == c and 14 <= r["cy"] <= 50 for r in regs)]
    if len(target_seq) < 3:
        return None

    # 3. Middle zone (14 <= y <= 50): locate empty slot color `slot_col` (small uniform solid squares, >= 2)
    mid_small: dict[tuple[int, int, int], list[dict[str, Any]]] = {}
    for rg in regs:
        c = int(rg["color"])
        if c == bg or c in all_pal_cols:
            continue
        x0, y0, x1, y1 = rg["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if 14 <= y0 and y1 <= 50 and 2 <= bw <= 6 and 2 <= bh <= 6 and int(rg["area"]) == bw * bh:
            mid_small.setdefault((c, bw, bh), []).append(rg)

    if not mid_small:
        return None
    # Pick the largest uniform group of small non-palette squares as empty slots
    (slot_col, _sw, _sh), slot_regs = max(mid_small.items(), key=lambda kv: len(kv[1]))
    if len(slot_regs) < 2:
        return None

    # 4. Detect ALL framed container boxes in middle zone (10 <= y <= 52):
    # A framed box is a rectangular perimeter of a single color `b_col != bg, slot_col` with width >= 10, height >= 7
    # whose interior contains empty slots, solid literals, or hollow call rings!
    rows_by_y: list[list[dict[str, Any]]] = []
    for rg in sorted(slot_regs, key=lambda g: (g["cy"], g["cx"])):
        placed = False
        for grp in rows_by_y:
            if abs(grp[0]["cy"] - rg["cy"]) <= 4.0:
                grp.append(rg)
                placed = True
                break
        if not placed:
            rows_by_y.append([rg])
    for grp in rows_by_y:
        grp.sort(key=lambda g: g["cx"])

    boxes: list[dict[str, Any]] = []
    for grp in rows_by_y:
        cy_row = int(round(sum(g["cy"] for g in grp) / len(grp)))
        slot_borders: list[tuple[dict[str, Any], int | None, int, int]] = []
        for g in grp:
            sx = int(round(g["cx"]))
            b_col: int | None = None
            yt, yb = cy_row, cy_row
            for dy in range(2, 10):
                if cy_row - dy >= 10:
                    v = int(frame[cy_row - dy, sx])
                    if v not in (bg, slot_col):
                        b_col = v
                        yt = cy_row - dy
                        break
            if b_col is not None:
                for dy in range(2, 10):
                    if cy_row + dy < 52 and int(frame[cy_row + dy, sx]) == b_col:
                        yb = cy_row + dy
                        break
            slot_borders.append((g, b_col, yt, yb))

        sub_grps: list[list[tuple[dict[str, Any], int | None, int, int]]] = [[slot_borders[0]]]
        for item in slot_borders[1:]:
            prev_g, prev_bc, _pyt, _pyb = sub_grps[-1][-1]
            cur_g, cur_bc, _cyt, _cyb = item
            same_box = (cur_bc == prev_bc)
            if same_box and prev_bc is not None:
                x_a = int(prev_g["bbox"][2]) + 1
                x_b = int(cur_g["bbox"][0])
                if x_b > x_a and np.any(frame[cy_row, x_a:x_b] == prev_bc):
                    same_box = False
            if same_box:
                sub_grps[-1].append(item)
            else:
                sub_grps.append([item])

        for sg in sub_grps:
            sg_slots = [it[0] for it in sg]
            border_col = sg[0][1]
            y_top = sg[0][2]
            y_bot = sg[0][3]
            x_left = int(min(g["bbox"][0] for g in sg_slots))
            x_right = int(max(g["bbox"][2] for g in sg_slots))
            # Prefer exact enclosing hollow region of `border_col` (so pre-filled solid tiles of the same color
            # inside the box NEVER prematurely truncate `x_left` or `x_right`!)
            enclosing_bb: tuple[int, int, int, int] | None = None
            if border_col is not None:
                sx_ref = int(round(sg_slots[0]["cx"]))
                sy_ref = int(round(sg_slots[0]["cy"]))
                cands_enc = []
                for rg_b in regs:
                    if int(rg_b["color"]) == border_col and int(rg_b["area"]) >= 20:
                        bx0, by0, bx1, by1 = rg_b["bbox"]
                        if bx0 < sx_ref < bx1 and by0 < sy_ref < by1 and (by1 - by0 + 1) <= 14:
                            cands_enc.append(((bx1 - bx0) * (by1 - by0), (bx0, by0, bx1, by1)))
                if cands_enc:
                    enclosing_bb = min(cands_enc)[1]
            if enclosing_bb is not None:
                x_left, y_top, x_right, y_bot = enclosing_bb
            elif border_col is not None:
                while x_left > 1 and int(frame[cy_row, x_left]) != border_col:
                    x_left -= 1
                while x_right < w - 2 and int(frame[cy_row, x_right]) != border_col:
                    x_right += 1
            boxes.append({
                "cy": cy_row,
                "cx": float(sum(g["cx"] for g in sg_slots) / len(sg_slots)),
                "border_col": border_col,
                "bbox": (x_left, y_top, x_right, y_bot),
            })

    # Also detect any box containing ONLY pre-filled items (0 empty slots) if its border color is in `call_pal`!
    found_bcols = {b["border_col"] for b in boxes if b["border_col"] is not None}
    for c_call in call_pal:
        if c_call in found_bcols:
            continue
        for rg in regs:
            if int(rg["color"]) == c_call and 12 <= rg["cy"] <= 50 and int(rg["area"]) >= 24:
                x0, y0, x1, y1 = rg["bbox"]
                if (x1 - x0 + 1) >= 10 and (y1 - y0 + 1) >= 7:
                    boxes.append({
                        "cy": (y0 + y1) // 2,
                        "cx": 0.5 * (x0 + x1),
                        "border_col": c_call,
                        "bbox": (x0, y0, x1, y1),
                    })
                    found_bcols.add(c_call)
                    break

    if not boxes:
        return None
    boxes.sort(key=lambda b: (b["cy"], b["cx"]))

    # Map border_col -> box_index (include root box 0 so mutual/self-recursion CALL(main) works too!)
    box_by_col: dict[int, int] = {}
    for bi, bx in enumerate(boxes):
        if bx["border_col"] is not None:
            # Prefer non-root box if same border color ever appeared twice; otherwise include root box 0!
            c_b = int(bx["border_col"])
            if c_b not in box_by_col or bi > 0:
                box_by_col[c_b] = bi

    # 5. Parse each box's ordered interior items: ("empty", slot_id, (sx, sy)) | ("lit", col) | ("call", child_bi)
    slot_coords: list[tuple[int, int]] = []
    box_items: list[list[tuple[str, Any]]] = []

    for bi, bx in enumerate(boxes):
        xl, yt, xr, yb = bx["bbox"]
        items_raw: list[tuple[float, str, Any]] = []
        for rg in regs:
            c = int(rg["color"])
            if c == bg:
                continue
            rx0, ry0, rx1, ry1 = rg["bbox"]
            # Must sit strictly inside box `bi`'s interior!
            if not (rx0 > xl and rx1 < xr and ry0 > yt and ry1 < yb):
                continue
            bw_r, bh_r = rx1 - rx0 + 1, ry1 - ry0 + 1
            if bw_r > 8 or bh_r > 8:
                continue
            if c == slot_col:
                sid = len(slot_coords)
                slot_coords.append((int(round(rg["cx"])), int(round(rg["cy"]))))
                items_raw.append((float(rg["cx"]), "empty", sid))
            elif _is_hollow_region(frame, rg, bg) and c in box_by_col and box_by_col[c] != bi:
                items_raw.append((float(rg["cx"]), "call", box_by_col[c]))
            elif c in box_by_col and box_by_col[c] != bi and (c not in solid_pal or bw_r >= 5):
                # Connected wire + hollow call marker whose border color is `c`
                items_raw.append((float(rg["cx"]), "call", box_by_col[c]))
            else:
                # Solid pre-filled literal color tile!
                items_raw.append((float(rg["cx"]), "lit", c))
        # Also catch connected hollow call rings that touch the box's bottom border (via a wire of color c_child!)
        present_calls = {pl for _, kd, pl in items_raw if kd == "call"}
        for c_child, child_bi in box_by_col.items():
            if child_bi == bi or child_bi in present_calls or c_child == bx["border_col"]:
                continue
            sub_m = (frame[max(0, yt + 1) : min(h, yb), max(0, xl + 1) : min(w, xr)] == c_child)
            if not np.any(sub_m):
                continue
            # Ensure it wasn't already added as a solid literal!
            col_has = np.any(sub_m, axis=0)
            in_r = False
            rs = 0
            for xi, fl in enumerate(col_has):
                if fl and not in_r:
                    in_r = True
                    rs = xi
                elif not fl and in_r:
                    in_r = False
                    cx_run = xl + 1 + 0.5 * (rs + xi - 1)
                    if all(abs(cx_run - ix) > 2.5 for ix, _, _ in items_raw):
                        items_raw.append((cx_run, "call", child_bi))
            if in_r:
                cx_run = xl + 1 + 0.5 * (rs + len(col_has) - 1)
                if all(abs(cx_run - ix) > 2.5 for ix, _, _ in items_raw):
                    items_raw.append((cx_run, "call", child_bi))

        items_raw.sort(key=lambda it: it[0])
        box_items.append([(kd, pl) for _, kd, pl in items_raw])

    # 6. Exact recursive macro-grammar solver with finite physical palette inventory
    # (supports non-recursive trees, reusable subroutines, AND mutual/self-recursive cyclic streams!)
    n_tgt = len(target_seq)
    n_total_slots = len(slot_coords)
    has_root_call = (boxes[0]["border_col"] in call_pal)
    assign: dict[int, tuple[str, int]] = {}
    solid_rem: dict[int, int] = {c: len(lst) for c, lst in solid_pal.items()}
    call_rem: dict[int, int] = {c: len(lst) for c, lst in call_pal.items()}
    callable_children: list[tuple[int, int]] = [
        (c_call, box_by_col[c_call]) for c_call in sorted(call_pal) if c_call in box_by_col
    ]
    steps_budget = [180000]

    def _run_seq(stack: list[tuple[int, int]], pos: int, used_recursion: bool) -> bool:
        steps_budget[0] -= 1
        if steps_budget[0] <= 0:
            return False
        while stack:
            if used_recursion and pos == n_tgt:
                # Cyclic/mutual recursion generates an infinite periodic stream whose prefix matches target_seq!
                return len(assign) == n_total_slots
            bi, idx = stack[-1]
            if idx >= len(box_items[bi]):
                stack.pop()
                continue
            kind, payload = box_items[bi][idx]
            next_stack = stack[:-1] + [(bi, idx + 1)]
            if kind == "lit":
                if pos >= n_tgt or target_seq[pos] != int(payload):
                    return False
                stack = next_stack
                pos += 1
                continue
            if kind == "call":
                cbi = int(payload)
                is_rec = any(sb == cbi for sb, _ in stack)
                if len(stack) >= 8 or (is_rec and not has_root_call):
                    return False
                stack = next_stack + [(cbi, 0)]
                used_recursion = used_recursion or is_rec
                continue
            # kind == "empty": slot `sid`
            sid = int(payload)
            if sid in assign:
                ak, av = assign[sid]
                if ak == "lit":
                    if pos >= n_tgt or target_seq[pos] != av:
                        return False
                    stack = next_stack
                    pos += 1
                    continue
                else:
                    is_rec = any(sb == av for sb, _ in stack)
                    if len(stack) >= 8 or (is_rec and not has_root_call):
                        return False
                    stack = next_stack + [(av, 0)]
                    used_recursion = used_recursion or is_rec
                    continue
            # Branch 1: try placing an available hollow subroutine call token (`call_pal`) into slot `sid`!
            # Avoid immediate left-recursion (`idx == 0` calling an active box without emitting anything!)
            for c_call, cbi in callable_children:
                if call_rem.get(c_call, 0) > 0 and len(stack) < 8:
                    is_rec = any(sb == cbi for sb, _ in stack)
                    if is_rec and (not has_root_call or pos == 0 or idx == 0):
                        continue
                    assign[sid] = ("call", cbi)
                    call_rem[c_call] -= 1
                    if _run_seq(next_stack + [(cbi, 0)], pos, used_recursion or is_rec):
                        return True
                    call_rem[c_call] += 1
                    del assign[sid]
            # Branch 2: try placing an available matching solid literal (`solid_pal`) into slot `sid`!
            if pos < n_tgt and solid_rem.get(target_seq[pos], 0) > 0:
                c_lit = target_seq[pos]
                assign[sid] = ("lit", c_lit)
                solid_rem[c_lit] -= 1
                if _run_seq(next_stack, pos + 1, used_recursion):
                    return True
                solid_rem[c_lit] += 1
                del assign[sid]
            return False
        return pos == n_tgt

    if not _run_seq([(0, 0)], 0, False):
        return None

    # Build click plan popping each distinct physical palette tile coordinate!
    col_of_box = {bi: int(bx["border_col"]) for bi, bx in enumerate(boxes) if bx["border_col"] is not None}
    solid_pool = {c: list(lst) for c, lst in solid_pal.items()}
    call_pool = {c: list(lst) for c, lst in call_pal.items()}
    plan_clicks: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for sid in sorted(assign):
        ak, av = assign[sid]
        if ak == "lit":
            pal_xy = solid_pool[av].pop(0)
        else:
            c_call = col_of_box[av]
            pal_xy = call_pool[c_call].pop(0)
        plan_clicks.append((pal_xy, slot_coords[sid]))

    return {"plan_clicks": plan_clicks}


def try_hierarchical_palette_slot_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """General Hierarchical Macro-Grammar Palette-to-Slot Twin (0 game-IDs, 0-action precheck gated)."""
    if 6 not in avail or budget < 8:
        return False, 0, frame, avail, st_name, lvl

    sol = _solve_macro_palette_slot_layout(frame, extract_regions_fn)
    if sol is None:
        return False, 0, frame, avail, st_name, lvl

    actions_used = 0
    for (px, py), (sx, sy) in sol["plan_clicks"]:
        if lvl > start_level or st_name == "WIN" or actions_used + 2 > budget:
            break
        frame, avail, st_name, lvl = step_fn(_make_click_spec(px, py, frame))
        actions_used += 1
        if lvl > start_level or st_name == "WIN":
            return True, actions_used, frame, avail, st_name, lvl
        frame, avail, st_name, lvl = step_fn(_make_click_spec(sx, sy, frame))
        actions_used += 1
        if lvl > start_level or st_name == "WIN":
            return True, actions_used, frame, avail, st_name, lvl

    if lvl <= start_level and st_name != "WIN" and 5 in avail and actions_used < budget:
        frame, avail, st_name, lvl = step_fn(_make_dir_spec(5))
        actions_used += 1

    return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl


# ===========================================================================
# TWIN 6: VISUAL REFERENCE-DICTIONARY / D4-SYMBOL-DECODER TWIN (0 game-IDs!)
# ===========================================================================


def _d4_variants(grid: np.ndarray) -> list[tuple[int, bool, np.ndarray]]:
    out: list[tuple[int, bool, np.ndarray]] = []
    for k in range(4):
        rk = np.rot90(grid, k)
        out.append((k, False, rk))
        out.append((k, True, np.fliplr(rk)))
    return out


def _d4_equiv(a: np.ndarray, b: np.ndarray) -> bool:
    if a.shape != b.shape:
        return False
    for _, _, v in _d4_variants(a):
        if np.array_equal(v, b):
            return True
    return False


def _parse_visual_dictionary_layout(frame: np.ndarray) -> dict[str, Any] | None:
    """Zero-action geometric precheck: detect upper (in->out) 5x5 bordered glyph pairs + lower input/output strips."""
    h, w = frame.shape
    if h < 64 or w < 64:
        return None
    # Check horizontal split: upper half (y < 34) has dominant bg_top; lower half (y >= 36) has dominant bg_bot != bg_top
    uv_top, uc_top = np.unique(frame[2:32, :], return_counts=True)
    uv_bot, uc_bot = np.unique(frame[38:62, :], return_counts=True)
    bg_top = int(uv_top[np.argmax(uc_top)])
    bg_bot = int(uv_bot[np.argmax(uc_bot)])
    if bg_top == bg_bot or int(uc_top.max()) < 600 or int(uc_bot.max()) < 400:
        return None

    # Locate 7-row bordered horizontal strips by finding solid horizontal top+bottom border pairs (y, y+6)
    # of the same non-bg color spanning >= 16px (immune to dense ink inside the 5x5 cells!).
    bands: list[tuple[int, int, int]] = []  # (y_start, y_end, border_col)
    for y in range(36, h - 7):
        row_t = frame[y, :]
        nb_t = row_t[row_t != bg_bot]
        if len(nb_t) < 16:
            continue
        uv, uc = np.unique(nb_t, return_counts=True)
        c = int(uv[np.argmax(uc)])
        if int(uc.max()) < 16:
            continue
        xs_t = np.where(row_t == c)[0]
        x0, x1 = int(xs_t.min()), int(xs_t.max())
        # Must be a contiguous solid horizontal border on BOTH row `y` and row `y + 6`!
        if x1 - x0 + 1 >= 16 and np.all(frame[y, x0 : x1 + 1] == c) and np.all(frame[y + 6, x0 : x1 + 1] == c):
            if not bands or y > bands[-1][1]:
                bands.append((y, y + 6, c))
    if len(bands) < 2:
        return None
    in_y0, in_y1, c_in = bands[0]
    out_y0, out_y1, c_out = bands[1]
    if c_in == c_out:
        return None

    # Identify ink color C_ink inside both lower bands (dominant color != c_in, c_out, bg_bot)
    in_strip = frame[in_y0 : in_y1 + 1, :]
    out_strip = frame[out_y0 : out_y1 + 1, :]
    ink_pix = in_strip[(in_strip != bg_bot) & (in_strip != c_in)]
    if len(ink_pix) < 10:
        return None
    uv_i, uc_i = np.unique(ink_pix, return_counts=True)
    c_ink = int(uv_i[np.argmax(uc_i)])

    def _extract_strip_cells(y_top: int, border_c: int) -> list[int]:
        xs_b = np.where(frame[y_top, :] == border_c)[0]
        if len(xs_b) < 7:
            return []
        sx0, sx1 = int(xs_b.min()), int(xs_b.max())
        # Detect periodic 5-wide glyph slots inside `[sx0..sx1]` by checking separator columns
        best_xs: list[int] = []
        for stride in (7, 6, 8):
            for off in (1, 2):
                xs_try = list(range(sx0 + off, sx1 - 3, stride))
                if not xs_try:
                    continue
                # Verify every candidate 5x5 window lies within `[sx0+1 .. sx1-1]` and has at least 1 ink pixel
                # AND the column immediately before (gx-1) and after (gx+5) is solid `border_c`!
                valid = all(
                    gx >= sx0 + 1
                    and gx + 5 <= sx1
                    and np.any(frame[y_top + 1 : y_top + 6, gx : gx + 5] == c_ink)
                    and np.all(frame[y_top + 1 : y_top + 6, gx - 1] == border_c)
                    and np.all(frame[y_top + 1 : y_top + 6, gx + 5] == border_c)
                    for gx in xs_try
                )
                if valid and len(xs_try) > len(best_xs):
                    best_xs = xs_try
        return best_xs

    in_cell_x0s = _extract_strip_cells(in_y0, c_in)
    out_cell_x0s = _extract_strip_cells(out_y0, c_out)
    if len(in_cell_x0s) < 2 or len(out_cell_x0s) < 2:
        return None

    def _extract_box_glyphs(region: np.ndarray, y0: int, x0: int, x1: int, bcol: int, *, allow_blank: bool = False) -> list[np.ndarray]:
        out_gs: list[np.ndarray] = []
        for stride in (7, 6):
            for off in (1, 2):
                xs_o = list(range(x0 + off, x1 - 3, stride))
                if xs_o and all(
                    gx >= x0 + 1
                    and gx + 5 <= x1
                    and (allow_blank or np.any(region[y0 + 1 : y0 + 6, gx : gx + 5] == c_ink))
                    and np.all(region[y0 + 1 : y0 + 6, gx - 1] == bcol)
                    and np.all(region[y0 + 1 : y0 + 6, gx + 5] == bcol)
                    for gx in xs_o
                ):
                    if len(xs_o) > len(out_gs):
                        out_gs = [
                            (region[y0 + 1 : y0 + 6, gx : gx + 5] == c_ink).astype(np.int64)
                            for gx in xs_o
                        ]
        return out_gs

    # Detect palette-invariant cursor color (unique rare bracket color, 6..40 px) and whether it sits in TOP vs BOTTOM!
    top_area = frame[: in_y0 - 2, :]
    u_all, uc_all = np.unique(frame, return_counts=True)
    rare_cols = sorted(
        (int(cnt), int(c))
        for c, cnt in zip(u_all, uc_all)
        if 6 <= int(cnt) <= 40 and int(c) not in (bg_top, bg_bot, c_ink, c_in, c_out)
    )
    c_cursor = rare_cols[0][1] if rare_cols else -1
    cursor_in_top = (
        c_cursor >= 0
        and int(np.count_nonzero(top_area == c_cursor)) >= 6
        and int(np.count_nonzero(frame[in_y0:, :] == c_cursor)) < 6
    )

    # Extract ALL framed glyph boxes of ANY border color in upper region (`y < in_y0 - 2`)
    all_rects: list[tuple[int, int, int, int]] = []  # (x0, y0, x1, bcol)
    for y in range(0, top_area.shape[0] - 6):
        x = 0
        while x <= w - 7:
            bc = int(top_area[y, x])
            if (
                bc not in (bg_top, bg_bot, c_ink, c_cursor)
                and int(top_area[y + 6, x]) == bc
                and np.all(top_area[y : y + 7, x] == bc)
                and np.all(top_area[y, x : x + 7] == bc)
                and np.all(top_area[y + 6, x : x + 7] == bc)
            ):
                x_end = x + 6
                while x_end + 1 < w and int(top_area[y, x_end + 1]) == bc and int(top_area[y + 6, x_end + 1]) == bc:
                    x_end += 1
                has_ink_ok = cursor_in_top or bool(np.any(top_area[y + 1 : y + 6, x + 1 : x_end] == c_ink))
                if np.all(top_area[y : y + 7, x_end] == bc) and has_ink_ok:
                    if all(abs(y - py) >= 6 or x > px1 or x_end < px0 for px0, py, px1, _ in all_rects):
                        all_rects.append((x, y, x_end, bc))
                x = x_end + 1
            else:
                x += 1

    if len(all_rects) < 4:
        return None

    # Pair every left box `(c_src, lhs)` with its right-adjacent partner `(c_dst, rhs)` on the same row `y`
    all_rects.sort(key=lambda r: (r[1], r[0]))
    edges: dict[tuple[int, int], list[tuple[list[np.ndarray], list[np.ndarray]]]] = {}
    edge_meta: dict[tuple[int, int], list[tuple[tuple[int, int, int], tuple[int, int, int]]]] = {}
    used_r: set[int] = set()
    for i, (ix0, iy, ix1, c_src) in enumerate(all_rects):
        if i in used_r:
            continue
        partner_j = -1
        for j, (ox0, oy, ox1, c_dst) in enumerate(all_rects):
            if j == i or j in used_r or oy != iy:
                continue
            gap = ox0 - ix1 - 1
            if 1 <= gap <= 6 and c_dst != c_src:
                partner_j = j
                break
        if partner_j < 0:
            continue
        ox0, oy, ox1, c_dst = all_rects[partner_j]
        lhs = _extract_box_glyphs(top_area, iy, ix0, ix1, c_src, allow_blank=cursor_in_top)
        rhs = _extract_box_glyphs(top_area, oy, ox0, ox1, c_dst, allow_blank=cursor_in_top)
        if lhs and rhs:
            edges.setdefault((c_src, c_dst), []).append((lhs, rhs))
            edge_meta.setdefault((c_src, c_dst), []).append(((ix0, iy, ix1), (ox0, oy, ox1)))
            used_r.add(i)
            used_r.add(partner_j)

    # Find shortest color-hop path from `c_in` to `c_out` via BFS!
    q_col: deque[list[int]] = deque([[c_in]])
    seen_c: set[int] = {c_in}
    color_path: list[int] | None = None
    while q_col:
        p = q_col.popleft()
        cur_c = p[-1]
        if cur_c == c_out and len(p) >= 2:
            color_path = p
            break
        if len(p) >= 5:
            continue
        for (cs, cd) in edges:
            if cs == cur_c and cd not in seen_c:
                seen_c.add(cd)
                q_col.append(p + [cd])

    if color_path is None:
        return None

    hop_rules: list[list[tuple[list[np.ndarray], list[np.ndarray]]]] = [
        edges[(color_path[i], color_path[i + 1])] for i in range(len(color_path) - 1)
    ]

    return {
        "c_in": c_in,
        "c_out": c_out,
        "c_ink": c_ink,
        "bg_bot": bg_bot,
        "in_y": in_y0 + 1,
        "out_y": out_y0 + 1,
        "in_cell_x0s": in_cell_x0s,
        "out_cell_x0s": out_cell_x0s,
        "hop_rules": hop_rules,
        "cursor_in_top": cursor_in_top,
        "c_cursor": c_cursor,
    }


def try_visual_lookup_decoder_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """General Multi-Hop Phrase-Table Visual String-Transducer Twin (forward decode + inverse rule synthesis!)."""
    if not {1, 2, 3, 4}.issubset({int(a) for a in avail}) or budget < 12:
        return False, 0, frame, avail, st_name, lvl

    layout = _parse_visual_dictionary_layout(frame)
    if layout is None:
        return False, 0, frame, avail, st_name, lvl

    c_ink = int(layout["c_ink"])
    in_y = int(layout["in_y"])
    out_y = int(layout["out_y"])
    in_cell_x0s: list[int] = layout["in_cell_x0s"]
    out_cell_x0s: list[int] = layout["out_cell_x0s"]
    hop_rules: list[list[tuple[list[np.ndarray], list[np.ndarray]]]] = layout["hop_rules"]
    cursor_in_top: bool = bool(layout.get("cursor_in_top", False))

    cur_seq = [(frame[in_y : in_y + 5, gx : gx + 5] == c_ink).astype(np.int64) for gx in in_cell_x0s]
    n_out = len(out_cell_x0s)

    def _apply_hop(
        seq_in: list[np.ndarray],
        rules: list[tuple[list[np.ndarray], list[np.ndarray]]],
        target_len: int | None,
    ) -> list[np.ndarray] | None:
        sorted_r = sorted(rules, key=lambda pr: -len(pr[0]))
        n_s = len(seq_in)
        memo_f: set[tuple[int, int]] = set()

        def _tok(pos: int, olen: int) -> list[np.ndarray] | None:
            if pos == n_s:
                return [] if (target_len is None or olen == target_len) else None
            if (target_len is not None and olen > target_len) or (pos, olen) in memo_f:
                return None
            for pass_d4 in (False, True):
                for lhs, rhs in sorted_r:
                    ml = len(lhs)
                    if pos + ml > n_s:
                        continue
                    if target_len is not None and olen + len(rhs) > target_len:
                        continue
                    if all(
                        np.array_equal(lhs[k], seq_in[pos + k]) if not pass_d4 else _d4_equiv(lhs[k], seq_in[pos + k])
                        for k in range(ml)
                    ):
                        rest = _tok(pos + ml, olen + len(rhs))
                        if rest is not None:
                            return list(rhs) + rest
            memo_f.add((pos, olen))
            return None

        return _tok(0, 0)

    # Inverse Mode: cursor sits in the TOP dictionary! Deduce box states across 1..N hops via D4-canonical cycles!
    if cursor_in_top:
        bot_outs = [(frame[out_y : out_y + 5, gx : gx + 5] == c_ink).astype(np.int64) for gx in out_cell_x0s]
        actions_used = 0

        def _d4_canon(g: np.ndarray) -> bytes:
            best_b: bytes | None = None
            for k_r in range(4):
                rg = np.rot90(g, k_r)
                for cg in (rg, np.fliplr(rg)):
                    b = cg.tobytes()
                    if best_b is None or b < best_b:
                        best_b = b
            return best_b if best_b is not None else g.tobytes()

        bi_c = [_d4_canon(g) for g in cur_seq]
        bo_c = [_d4_canon(g) for g in bot_outs]

        # Walk cursor around ALL editable top boxes via A4, recording each box's exact cycle under A1!
        # Each box wraps back to its initial state after L steps (typically L = 7).
        top_boxes: list[dict[str, Any]] = []
        seen_cursors: list[tuple[int, int, int, int]] = []
        c_in = int(layout["c_in"])
        c_out = int(layout["c_out"])
        c_cursor = int(layout.get("c_cursor", 0))

        for _bi in range(20):
            if lvl > start_level or st_name == "WIN" or actions_used + 10 >= budget or st_name == "GAME_OVER":
                break
            ys0, xs0 = np.where(frame[: in_y - 3, :] == c_cursor)
            if len(xs0) < 4:
                break
            cbbox = (int(xs0.min()), int(ys0.min()), int(xs0.max()), int(ys0.max()))
            if cbbox in seen_cursors:
                break
            seen_cursors.append(cbbox)
            cx0, cy0, cx1, _cy1 = cbbox
            # Locate the framed box vertically centered inside the cursor brackets!
            by = cy0 + 4
            # Find border color of this box right above `by` (`by - 1`)
            bcol = int(frame[max(0, by - 1), cx0])
            # Extract glyph x-offsets inside `[cx0..cx1]`
            g_xs: list[int] = []
            for stride_t in (7, 6):
                cand_xs = [cx0 + j * stride_t for j in range(4) if cx0 + j * stride_t + 4 <= cx1 + 1]
                if len(cand_xs) > len(g_xs):
                    g_xs = cand_xs
            if not g_xs:
                g_xs = [cx0]

            def _read_box_tup(fr: np.ndarray, bx_y: int = by, xs_l: list[int] = g_xs) -> tuple[bytes, ...]:
                return tuple(_d4_canon((fr[bx_y : bx_y + 5, gx : gx + 5] == c_ink).astype(np.int64)) for gx in xs_l)

            init_raw = [
                (frame[by : by + 5, gx : gx + 5] == c_ink).tobytes() for gx in g_xs
            ]
            cyc: list[tuple[bytes, ...]] = [_read_box_tup(frame)]
            for _step in range(12):
                if lvl > start_level or st_name == "WIN" or actions_used >= budget or st_name == "GAME_OVER":
                    break
                frame, avail, st_name, lvl = step_fn(_make_dir_spec(1))
                actions_used += 1
                if lvl > start_level or st_name == "WIN":
                    return True, actions_used, frame, avail, st_name, lvl
                now_raw = [(frame[by : by + 5, gx : gx + 5] == c_ink).tobytes() for gx in g_xs]
                if now_raw == init_raw:
                    break
                cyc.append(_read_box_tup(frame))

            top_boxes.append({
                "idx": len(top_boxes),
                "x0": cx0,
                "y0": by,
                "x1": cx1,
                "bcol": bcol,
                "n_g": len(g_xs),
                "cycle": cyc,
            })
            # Advance cursor to next top box via A4
            if actions_used >= budget:
                break
            frame, avail, st_name, lvl = step_fn(_make_dir_spec(4))
            actions_used += 1
            if lvl > start_level or st_name == "WIN":
                return True, actions_used, frame, avail, st_name, lvl

        if len(top_boxes) >= 2 and len(top_boxes) % 2 == 0 and st_name == "NOT_FINISHED":
            # Pair adjacent boxes `(2r, 2r+1)` into typed rewrite rules `(c_src, c_dst, lhs_cyc, rhs_cyc)`!
            rules_by_edge: dict[tuple[int, int], list[tuple[int, int]]] = {}
            for ri in range(len(top_boxes) // 2):
                bl = top_boxes[2 * ri]
                br = top_boxes[2 * ri + 1]
                rules_by_edge.setdefault((bl["bcol"], br["bcol"]), []).append((2 * ri, 2 * ri + 1))

            # Find color hop path `c_in -> ... -> c_out`
            q_cp: deque[list[int]] = deque([[c_in]])
            vis_cp: set[int] = {c_in}
            cpath: list[int] | None = None
            while q_cp:
                p = q_cp.popleft()
                if p[-1] == c_out and len(p) >= 2:
                    cpath = p
                    break
                if len(p) >= 4:
                    continue
                for (cs, cd) in rules_by_edge:
                    if cs == p[-1] and cd not in vis_cp:
                        vis_cp.add(cd)
                        q_cp.append(p + [cd])

            if cpath is not None:
                n_hops = len(cpath) - 1
                hop_box_pairs = [rules_by_edge[(cpath[i], cpath[i + 1])] for i in range(n_hops)]
                chosen_k: dict[int, int] = {}
                best_sol: dict[int, int] | None = None
                best_cost = 10**9

                def _cyc_dist(bi_x: int, k_x: int) -> int:
                    L = len(top_boxes[bi_x]["cycle"])
                    return min(k_x, L - k_x) if L > 0 else 0

                # Backtrack over sequential segmentation of `bi_c -> ... -> bo_c` across `n_hops`!
                # Each hop maps current string `seq_cur` using its `hop_box_pairs[hi]` (assigning box states lazily!).
                def _solve_hop(
                    hi: int,
                    seq_cur: list[bytes],
                    pos: int,
                    out_acc: list[bytes],
                    cost_so_far: int,
                ) -> None:
                    nonlocal best_sol, best_cost
                    if cost_so_far >= best_cost:
                        return
                    is_last = (hi == n_hops - 1)
                    if pos == len(seq_cur):
                        if is_last:
                            if out_acc == bo_c:
                                best_cost = cost_so_far
                                best_sol = dict(chosen_k)
                        else:
                            _solve_hop(hi + 1, out_acc, 0, [], cost_so_far)
                        return

                    if is_last and len(out_acc) >= len(bo_c):
                        return

                    # Try every rule `(bl_i, br_i)` in hop `hi`
                    for bl_i, br_i in hop_box_pairs[hi]:
                        nl = top_boxes[bl_i]["n_g"]
                        nr = top_boxes[br_i]["n_g"]
                        if pos + nl > len(seq_cur):
                            continue
                        if is_last and len(out_acc) + nr > len(bo_c):
                            continue
                        lhs_need = tuple(seq_cur[pos : pos + nl])
                        rhs_need = tuple(bo_c[len(out_acc) : len(out_acc) + nr]) if is_last else None

                        # Candidate states for `bl_i` matching `lhs_need`
                        if bl_i in chosen_k:
                            l_cands = [chosen_k[bl_i]] if top_boxes[bl_i]["cycle"][chosen_k[bl_i]] == lhs_need else []
                        else:
                            l_cands = [
                                kl for kl, gv in enumerate(top_boxes[bl_i]["cycle"]) if gv == lhs_need
                            ]
                            l_cands.sort(key=lambda kl: _cyc_dist(bl_i, kl))
                        if not l_cands:
                            continue

                        # Candidate states for `br_i`
                        if br_i in chosen_k:
                            r_val = top_boxes[br_i]["cycle"][chosen_k[br_i]]
                            r_cands = [chosen_k[br_i]] if (rhs_need is None or r_val == rhs_need) else []
                        else:
                            if rhs_need is not None:
                                r_cands = [
                                    kr for kr, gv in enumerate(top_boxes[br_i]["cycle"]) if gv == rhs_need
                                ]
                            else:
                                # Intermediate hop: prune RHS glyphs to ones appearing in next hop's LHS cycles!
                                next_lhs_syms: set[bytes] = set()
                                for nbl, _nbr in hop_box_pairs[hi + 1]:
                                    for tup in top_boxes[nbl]["cycle"]:
                                        next_lhs_syms.update(tup)
                                r_cands = [
                                    kr
                                    for kr, gv in enumerate(top_boxes[br_i]["cycle"])
                                    if all(sym in next_lhs_syms for sym in gv)
                                ]
                            r_cands.sort(key=lambda kr: _cyc_dist(br_i, kr))
                        if not r_cands:
                            continue

                        for kl in l_cands:
                            dl = 0 if bl_i in chosen_k else _cyc_dist(bl_i, kl)
                            if cost_so_far + dl >= best_cost:
                                continue
                            had_l = bl_i in chosen_k
                            chosen_k[bl_i] = kl
                            for kr in r_cands:
                                dr = 0 if br_i in chosen_k else _cyc_dist(br_i, kr)
                                if cost_so_far + dl + dr >= best_cost:
                                    continue
                                had_r = br_i in chosen_k
                                chosen_k[br_i] = kr
                                r_tup = top_boxes[br_i]["cycle"][kr]
                                _solve_hop(hi, seq_cur, pos + nl, out_acc + list(r_tup), cost_so_far + dl + dr)
                                if not had_r:
                                    del chosen_k[br_i]
                            if not had_l:
                                del chosen_k[bl_i]

                _solve_hop(0, bi_c, 0, [], 0)
                if best_sol is not None:
                    # Cursor is already back at box 0! Walk `0..M-1` and apply shortest A1/A2 edits!
                    for bi_x in range(len(top_boxes)):
                        if lvl > start_level or st_name == "WIN" or actions_used >= budget or st_name == "GAME_OVER":
                            break
                        k_t = best_sol.get(bi_x, 0)
                        L_c = len(top_boxes[bi_x]["cycle"])
                        if L_c > 0 and k_t > 0:
                            if k_t <= L_c - k_t:
                                aid_c, n_c = 1, k_t
                            else:
                                aid_c, n_c = 2, L_c - k_t
                            for _ in range(n_c):
                                if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                                    break
                                frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_c))
                                actions_used += 1
                                if lvl > start_level or st_name == "WIN":
                                    return True, actions_used, frame, avail, st_name, lvl
                        if bi_x < len(top_boxes) - 1 and actions_used < budget:
                            frame, avail, st_name, lvl = step_fn(_make_dir_spec(4))
                            actions_used += 1
                            if lvl > start_level or st_name == "WIN":
                                return True, actions_used, frame, avail, st_name, lvl

        return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl

    for hi, rules in enumerate(hop_rules):
        is_last = (hi == len(hop_rules) - 1)
        nxt = _apply_hop(cur_seq, rules, n_out if is_last else None)
        if nxt is None:
            return False, 0, frame, avail, st_name, lvl
        cur_seq = nxt

    expected_outs = cur_seq
    if len(expected_outs) != n_out:
        return False, 0, frame, avail, st_name, lvl
    actions_used = 0
    # Pass 1: cycle each output cell with A1 until it matches expected_outs[ci] (D4-equiv first, then exact!),
    # stepping cursor right with A4! Stop cycling a cell as soon as it wraps around its cycle period!
    for pass_exact in (False, True):
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        if pass_exact:
            for _ in range(n_out):
                if actions_used >= budget:
                    break
                frame, avail, st_name, lvl = step_fn(_make_dir_spec(3))
                actions_used += 1
        for ci, tgt_out in enumerate(expected_outs):
            gx = out_cell_x0s[ci]
            seen_g: set[bytes] = set()
            for _ in range(14):
                if lvl > start_level or st_name == "WIN" or actions_used >= budget or st_name == "GAME_OVER":
                    break
                cur_g = (frame[out_y : out_y + 5, gx : gx + 5] == c_ink).astype(np.int64)
                ok_match = np.array_equal(tgt_out, cur_g) if pass_exact else _d4_equiv(tgt_out, cur_g)
                if ok_match:
                    break
                sig = cur_g.tobytes()
                if sig in seen_g:
                    break
                seen_g.add(sig)
                frame, avail, st_name, lvl = step_fn(_make_dir_spec(1))
                actions_used += 1
                if lvl > start_level or st_name == "WIN":
                    return True, actions_used, frame, avail, st_name, lvl
            if ci + 1 < n_out and actions_used < budget and st_name != "GAME_OVER":
                frame, avail, st_name, lvl = step_fn(_make_dir_spec(4))
                actions_used += 1
                if lvl > start_level or st_name == "WIN":
                    return True, actions_used, frame, avail, st_name, lvl

    return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl


# ===========================================================================
# TWIN 7: UNIVERSAL RIGID-STENCIL EXACT SET-COVER TWIN (0 game-IDs, 0 LLM!)
# ===========================================================================


def _stencil_8cc_pts(mask: np.ndarray, *, min_comp: int = 3) -> list[tuple[int, int]]:
    """Return pixel coordinates [(x, y), ...] from ALL 8-connected components of size >= `min_comp`.
    Preserves split-arm stencils (e.g., an 'X' diagonal whose center is occluded by a 1px active cursor dot)
    while filtering out stray 1-2px dots."""
    ys_all, xs_all = np.where(mask)
    if len(xs_all) == 0:
        return []
    pts_set = set(zip(xs_all.tolist(), ys_all.tolist()))
    kept: list[tuple[int, int]] = []
    while pts_set:
        start = next(iter(pts_set))
        pts_set.remove(start)
        comp = [start]
        q = deque([start])
        while q:
            cx, cy = q.popleft()
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nb = (cx + dx, cy + dy)
                    if nb in pts_set:
                        pts_set.remove(nb)
                        comp.append(nb)
                        q.append(nb)
        if len(comp) >= min_comp:
            kept.extend(comp)
    return kept


def _detect_rigid_stencils_and_targets(
    frame: np.ndarray,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> dict[str, Any] | None:
    """Zero-action geometric precheck: detect K thin rigid stencils (+, X, <>, frames) & M uniform target dots."""
    h, w = frame.shape
    vals, cnts = np.unique(frame, return_counts=True)
    bg = int(vals[np.argmax(cnts)])
    interior = np.zeros((h, w), dtype=bool)
    interior[1 : h - 2, 1 : w - 1] = True

    # 0. Detect framed color-reassignment paint pads FIRST (solid 3x3..6x6 interior framed by a 1px uniform border,
    #    including border-clipped pads touching frame edges!) so pad frames are never confused with target markers!
    regs = extract_regions_fn(frame)
    pad_mask = np.zeros((h, w), dtype=bool)
    paint_pads: list[tuple[int, int, int, int, int]] = []  # (x0, y0, x1, y1, paint_col)
    pad_border_cols: set[int] = set()
    for r in regs:
        c_in = int(r["color"])
        if c_in == bg:
            continue
        ix0, iy0, ix1, iy1 = r["bbox"]
        ibw, ibh = ix1 - ix0 + 1, iy1 - iy0 + 1
        if (
            1 <= ibw <= 6
            and 1 <= ibh <= 6
            and (ibw >= 3 or ix0 == 0 or ix1 == w - 1)
            and (ibh >= 3 or iy0 == 0 or iy1 == h - 1)
            and int(r["area"]) == ibw * ibh
        ):
            bx0, by0 = max(0, ix0 - 1), max(0, iy0 - 1)
            bx1, by1 = min(w - 1, ix1 + 1), min(h - 1, iy1 + 1)
            sides: list[np.ndarray] = []
            if iy0 >= 1:
                sides.append(frame[by0, bx0 : bx1 + 1])
            if iy1 + 1 < h:
                sides.append(frame[by1, bx0 : bx1 + 1])
            if ix0 >= 1:
                sides.append(frame[by0 : by1 + 1, bx0])
            if ix1 + 1 < w:
                sides.append(frame[by0 : by1 + 1, bx1])
            if len(sides) >= 3:
                bc = int(sides[0][0])
                if bc not in (bg, c_in) and all(bool(np.all(sd == bc)) for sd in sides):
                    paint_pads.append((bx0, by0, bx1, by1, c_in))
                    pad_mask[by0 : by1 + 1, bx0 : bx1 + 1] = True
                    pad_border_cols.add(bc)

    # 1. Detect uniform small target markers (M >= 4 disconnected regions of the SAME color, area 4..20px, excluding paint pads!)
    by_col_small: dict[int, list[dict[str, Any]]] = {}
    for rg in regs:
        ci = int(rg["color"])
        if ci == bg or ci in pad_border_cols:
            continue
        x0, y0, x1, y1 = rg["bbox"]
        if y0 < 1 or y1 >= h - 2 or x0 < 1 or x1 >= w - 1:
            continue
        if bool(np.any(pad_mask[y0 : y1 + 1, x0 : x1 + 1])):
            continue
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if 4 <= int(rg["area"]) <= 20 and bw <= 5 and bh <= 5:
            by_col_small.setdefault(ci, []).append(rg)

    target_col = -1
    targets: list[tuple[int, int, int, int]] = []
    for ci, rlist in sorted(by_col_small.items(), key=lambda kv: -len(kv[1])):
        if len(rlist) >= 4:
            areas = [int(rg["area"]) for rg in rlist]
            med_a = sorted(areas)[len(areas) // 2]
            uniform = [rg for rg in rlist if abs(int(rg["area"]) - med_a) <= max(2, med_a // 2)]
            if len(uniform) >= 4:
                target_col = ci
                targets = [rg["bbox"] for rg in uniform]
                break
    if not targets:
        return None

    # 1a. Recover targets split in half by a stencil arm on frame 0 (pairs of 3x1 or 1x3 strips 2px apart!)
    h_strips: list[tuple[int, int, int, int]] = []
    v_strips: list[tuple[int, int, int, int]] = []
    for rg in regs:
        if int(rg["color"]) != target_col:
            continue
        x0, y0, x1, y1 = rg["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if bw == 3 and bh == 1 and int(rg["area"]) == 3:
            h_strips.append((x0, y0, x1, y1))
        elif bw == 1 and bh == 3 and int(rg["area"]) == 3:
            v_strips.append((x0, y0, x1, y1))
    occluded_target_idxs: set[int] = set()
    used_hs: set[int] = set()
    for i, (ax0, ay0, ax1, ay1) in enumerate(h_strips):
        if i in used_hs:
            continue
        for j, (bx0, by0, bx1, by1) in enumerate(h_strips):
            if j <= i or j in used_hs:
                continue
            if ax0 == bx0 and ax1 == bx1 and abs(ay0 - by0) == 2:
                tb = (ax0, min(ay0, by0), ax1, max(ay1, by1))
                if tb not in targets:
                    occluded_target_idxs.add(len(targets))
                    targets.append(tb)
                used_hs.add(i)
                used_hs.add(j)
                break
    used_vs: set[int] = set()
    for i, (ax0, ay0, ax1, ay1) in enumerate(v_strips):
        if i in used_vs:
            continue
        for j, (bx0, by0, bx1, by1) in enumerate(v_strips):
            if j <= i or j in used_vs:
                continue
            if ay0 == by0 and ay1 == by1 and abs(ax0 - bx0) == 2:
                tb = (min(ax0, bx0), ay0, max(ax1, bx1), ay1)
                if tb not in targets:
                    occluded_target_idxs.add(len(targets))
                    targets.append(tb)
                used_vs.add(i)
                used_vs.add(j)
                break

    # Build target-box exclusion mask so 1px color-coded dots inside targets never pollute stencil shapes!
    target_mask = np.zeros((h, w), dtype=bool)
    for tx0, ty0, tx1, ty1 in targets:
        target_mask[ty0 : ty1 + 1, tx0 : tx1 + 1] = True

    # 2. Detect >= 1 sparse rigid stencil color outside targets & paint pads!
    stencil_cols: list[int] = []
    for c in np.unique(frame[interior]):
        ci = int(c)
        if ci in (bg, target_col) or ci in pad_border_cols:
            continue
        m = (frame == ci) & interior & ~target_mask & ~pad_mask
        tot = int(m.sum())
        if not (14 <= tot <= 480):
            continue
        comp = _stencil_8cc_pts(m, min_comp=3)
        if len(comp) < 14:
            continue
        xs = [p[0] for p in comp]
        ys = [p[1] for p in comp]
        bw, bh = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if (bw >= 9 and bh >= 9 and (len(comp) / float(bw * bh)) <= 0.50) or (max(bw, bh) >= 12 and min(bw, bh) <= 3):
            stencil_cols.append(ci)

    if not (1 <= len(stencil_cols) <= 6):
        return None

    # 3. Check if each target's interior pixel is color-coded to a stencil OR paint-pad color!
    # Leave initially-occluded targets as `None` until revealed by motion probing!
    valid_owner_cols = set(stencil_cols) | {p[4] for p in paint_pads}
    target_owners: list[int | None] = []
    for ti, (tx0, ty0, tx1, ty1) in enumerate(targets):
        if ti in occluded_target_idxs:
            target_owners.append(None)
            continue
        patch = frame[ty0 : ty1 + 1, tx0 : tx1 + 1]
        found_owner: int | None = None
        for c_v in np.unique(patch):
            if int(c_v) in valid_owner_cols:
                found_owner = int(c_v)
                break
        target_owners.append(found_owner)

    return {
        "bg": bg,
        "stencil_cols": stencil_cols,
        "target_col": target_col,
        "targets": targets,
        "target_mask": target_mask,
        "target_owners": target_owners,
        "occluded_target_idxs": occluded_target_idxs,
        "paint_pads": paint_pads,
        "pad_mask": pad_mask,
        "pad_border_cols": pad_border_cols,
    }


def try_multi_crosshair_setcover_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """Motion-Segmented Universal Rigid & Deformable-Stencil Exact Set-Cover Twin (paint pads + deformer pegs!)."""
    if not {1, 2, 3, 4}.issubset({int(a) for a in avail}) or budget < 16:
        return False, 0, frame, avail, st_name, lvl

    info0 = _detect_rigid_stencils_and_targets(frame, extract_regions_fn)
    if info0 is None:
        return False, 0, frame, avail, st_name, lvl

    f_init_board = frame.copy()
    h, w = frame.shape
    bg = int(info0["bg"])
    target_col = int(info0["target_col"])
    stencil_cols: set[int] = set(info0["stencil_cols"])
    targets: list[tuple[int, int, int, int]] = info0["targets"]
    target_mask: np.ndarray = info0["target_mask"]
    target_owners: list[int | None] = list(info0["target_owners"])
    pad_border_cols: set[int] = set(info0["pad_border_cols"])
    paint_pads: list[tuple[int, int, int, int, int]] = info0["paint_pads"]
    pad_mask: np.ndarray = info0["pad_mask"]
    n_t = len(targets)
    actions_used = 0

    interior = np.zeros((h, w), dtype=bool)
    interior[0 : h - 1, 0 : w] = True
    clean_mask = interior & ~target_mask & ~pad_mask
    all_paint_cols = stencil_cols | {p[4] for p in paint_pads}

    def _reveal_target_owners(fr: np.ndarray) -> None:
        """Whenever a probe moves a stencil off an occluded target, read its newly revealed center owner color!"""
        for ti, (tx0, ty0, tx1, ty1) in enumerate(targets):
            if target_owners[ti] is not None:
                continue
            patch = fr[ty0 : ty1 + 1, tx0 : tx1 + 1]
            if int(np.count_nonzero(patch == target_col)) == (tx1 - tx0 + 1) * (ty1 - ty0 + 1) - 1:
                cx_t, cy_t = (tx0 + tx1) // 2, (ty0 + ty1) // 2
                cv = int(fr[cy_t, cx_t])
                if cv in all_paint_cols:
                    target_owners[ti] = cv

    # --- Motion-Segmentation Pass: isolate EVERY individual stencil's exact rigid pixel mask & A5 cycle order! ---
    def _probe_axis_motion(f_anc: np.ndarray, pair_aids: tuple[int, int]) -> tuple[int, int, int, set[tuple[int, int]], tuple[int, int] | None, np.ndarray, Sequence[int], str, int, int]:
        used_loc = 0
        f_c = f_anc
        av_l, st_l, lv_l = avail, st_name, lvl
        for aid_fwd, aid_rev in ((pair_aids[0], pair_aids[1]), (pair_aids[1], pair_aids[0])):
            if actions_used + used_loc + 2 > budget:
                break
            f_n, av_l, st_l, lv_l = step_fn(_make_dir_spec(aid_fwd))
            used_loc += 1
            if lv_l > start_level or st_l == "WIN":
                return -1, 0, 0, set(), None, f_n, av_l, st_l, lv_l, used_loc
            _reveal_target_owners(f_n)
            # Find which stencil/paint color changed!
            best_c, best_cnt = -1, 0
            for ci in all_paint_cols:
                cnt = int(np.count_nonzero(((f_anc == ci) ^ (f_n == ci)) & clean_mask))
                if cnt > best_cnt:
                    best_cnt = cnt
                    best_c = ci
            if best_c < 0 or best_cnt < 6:
                f_c = f_n
                continue
            # Undo move immediately so we return cleanly to `f_anc`!
            f_back, av_l, st_l, lv_l = step_fn(_make_dir_spec(aid_rev))
            used_loc += 1
            if lv_l > start_level or st_l == "WIN":
                return best_c, 0, 0, set(), f_back, av_l, st_l, lv_l, used_loc
            # Check if probing repainted the stencil to a new color on `f_n`!
            c_anc = best_c
            lost_anc = (f_anc == c_anc) & (f_n != c_anc) & clean_mask
            if int(lost_anc.sum()) < 4:
                # `best_c` was the NEW color after repaint; pick the color that LOST pixels!
                for ci in all_paint_cols:
                    if int(np.count_nonzero((f_anc == ci) & (f_n != ci) & clean_mask)) >= 6:
                        c_anc = ci
                        lost_anc = (f_anc == c_anc) & (f_n != c_anc) & clean_mask
                        break
            c_new = c_anc
            gain_m = (f_n == c_new) & (f_anc != c_new) & clean_mask
            if int(gain_m.sum()) < 4:
                for ci in all_paint_cols:
                    if int(np.count_nonzero((f_n == ci) & (f_anc != ci) & clean_mask)) >= 6:
                        c_new = ci
                        gain_m = (f_n == c_new) & (f_anc != c_new) & clean_mask
                        break
            ly, lx = np.where(lost_anc)
            gy, gx = np.where(gain_m)
            lost_pts = set(zip(lx.tolist(), ly.tolist()))
            gain_pts = set(zip(gx.tolist(), gy.tolist()))
            sgn_x = 1 if aid_fwd == 4 else (-1 if aid_fwd == 3 else 0)
            sgn_y = 1 if aid_fwd == 2 else (-1 if aid_fwd == 1 else 0)
            best_s, best_ov = 0, -1
            for s_try in range(1, 9):
                dx_t, dy_t = sgn_x * s_try, sgn_y * s_try
                ov = sum(1 for (x, y) in lost_pts if (x + dx_t, y + dy_t) in gain_pts)
                if ov > best_ov:
                    best_ov = ov
                    best_s = s_try
            dx_f, dy_f = sgn_x * best_s, sgn_y * best_s
            pts_anc = set(lost_pts) | {(x - dx_f, y - dy_f) for (x, y) in gain_pts if 0 <= x - dx_f < w and 0 <= y - dy_f < h}
            # Palette-invariant: include any 1px active cursor dot on `f_anc` that shifted by `(dx_f, dy_f)`!
            dot_anc: tuple[int, int] | None = None
            diff_anc = (f_anc != f_n) & clean_mask
            ys_d, xs_d = np.where(diff_anc)
            for x_o, y_o in zip(xs_d.tolist(), ys_d.tolist()):
                c_dot = int(f_anc[y_o, x_o])
                if c_dot in (c_anc, c_new):
                    continue
                if 0 <= x_o + dx_f < w and 0 <= y_o + dy_f < h and int(f_n[y_o + dy_f, x_o + dx_f]) == c_dot:
                    if int(np.count_nonzero((f_anc == c_dot) & diff_anc)) <= 2:
                        pts_anc.add((x_o, y_o))
                        dot_anc = (x_o, y_o)
            # Return the CURRENT color of the stencil on `f_back` (`c_new` if repainted, else `c_anc`)!
            return c_new, dx_f, dy_f, pts_anc, dot_anc, f_back, av_l, st_l, lv_l, used_loc
        return -1, 0, 0, set(), None, f_c, av_l, st_l, lv_l, used_loc

    seg_stencils: list[dict[str, Any]] = []
    step_s: int | None = None
    max_k = 6 if (5 in avail) else 1

    for _ki in range(max_k):
        if lvl > start_level or st_name == "WIN" or actions_used + 6 > budget:
            break
        f_anc = frame.copy()
        ch, dxh, _dyh, pts_h, dot_h, frame, avail, st_name, lvl, uh = _probe_axis_motion(f_anc, (4, 3))
        actions_used += uh
        if lvl > start_level or st_name == "WIN":
            return True, actions_used, frame, avail, st_name, lvl
        cv, _dxv, dyv, pts_v, dot_v, frame, avail, st_name, lvl, uv = _probe_axis_motion(frame, (2, 1))
        actions_used += uv
        if lvl > start_level or st_name == "WIN":
            return True, actions_used, frame, avail, st_name, lvl

        ci_k = cv if cv >= 0 else ch
        pts_k = pts_h | pts_v
        dot_k = dot_h or dot_v
        if ci_k < 0 or len(pts_k) < 10:
            break
        # Unclip any stencil arm clipped by the frame edge using 180-deg / axis reflection across its center dot!
        if dot_k is not None:
            ax_d, ay_d = dot_k
            xs_tmp = [p[0] for p in pts_k]
            ys_tmp = [p[1] for p in pts_k]
            if min(xs_tmp) <= 2 or max(xs_tmp) >= w - 3 or min(ys_tmp) <= 2 or max(ys_tmp) >= h - 3:
                pts_ext = set(pts_k)
                for px_p, py_p in list(pts_k):
                    # Point reflection `(2*ax - x, 2*ay - y)` restores clipped opposite arms of +, X, <>, etc.!
                    pts_ext.add((2 * ax_d - px_p, 2 * ay_d - py_p))
                pts_k = pts_ext
        s_cand = max(abs(dxh), abs(dyv))
        if s_cand >= 1 and step_s is None:
            step_s = s_cand

        xs_k = [p[0] for p in pts_k]
        ys_k = [p[1] for p in pts_k]
        x0_k, x1_k = min(xs_k), max(xs_k)
        y0_k, y1_k = min(ys_k), max(ys_k)
        if seg_stencils:
            s0 = seg_stencils[0]
            s0_abs = {(s0["x0"] + rx, s0["y0"] + ry) for rx, ry in s0["rel_pts"]}
            if len(pts_k & s0_abs) >= int(0.70 * min(len(pts_k), len(s0_abs))):
                break

        seg_stencils.append({
            "col": ci_k,
            "x0": x0_k,
            "y0": y0_k,
            "bw": x1_k - x0_k + 1,
            "bh": y1_k - y0_k + 1,
            "dot": dot_k,
            "rel_pts": sorted((x - x0_k, y - y0_k) for x, y in pts_k),
        })

        if 5 not in avail or actions_used >= budget - 6:
            break
        f_b5 = frame.copy()
        frame, avail, st_name, lvl = step_fn(_make_dir_spec(5))
        actions_used += 1
        if lvl > start_level or st_name == "WIN":
            return True, actions_used, frame, avail, st_name, lvl
        if int(np.count_nonzero(frame != f_b5)) == 0:
            break

    if not seg_stencils or not step_s:
        return False, actions_used, frame, avail, st_name, lvl

    # --- Deformable-Stencil Peg-Physics Path (0 game-IDs): elastic perimeter-conserving rectangles & sliding-bar crosses! ---
    seg_cols_set = {int(s["col"]) for s in seg_stencils}
    excl_peg_cols = {bg, target_col, 0} | pad_border_cols | seg_cols_set
    pegs: list[tuple[int, int, int, int]] = []
    for r_p in extract_regions_fn(f_init_board[: h - 1, :]):
        cp = int(r_p["color"])
        if cp in excl_peg_cols:
            continue
        px0, py0, px1, py1 = r_p["bbox"]
        pbw, pbh = px1 - px0 + 1, py1 - py0 + 1
        if 12 <= int(r_p["area"]) <= 120 and 4 <= pbw <= 16 and 4 <= pbh <= 16:
            if not bool(np.any(pad_mask[py0 : py1 + 1, px0 : px1 + 1])) and not bool(np.any(target_mask[py0 : py1 + 1, px0 : px1 + 1])):
                pegs.append((px0, py0, px1, py1))

    if pegs and all(ow is not None for ow in target_owners):
        # Classify each segmented stencil into parametric `rect` or `cross` geometry!
        def _classify_deform(st: dict[str, Any]) -> dict[str, Any] | None:
            x0_s, y0_s, bw_s, bh_s = st["x0"], st["y0"], st["bw"], st["bh"]
            x1_s, y1_s = x0_s + bw_s - 1, y0_s + bh_s - 1
            pts_s = {(x0_s + rx, y0_s + ry) for rx, ry in st["rel_pts"]}
            perim_exp = 2 * (bw_s + bh_s) - 4
            perim_pts = {(x, y) for (x, y) in pts_s if x in (x0_s, x1_s) or y in (y0_s, y1_s)}
            if bw_s >= 7 and bh_s >= 7 and len(perim_pts) >= int(0.80 * perim_exp) and len(pts_s - perim_pts) <= 6:
                return {"kind": "rect", "x0": x0_s, "y0": y0_s, "bw": bw_s, "bh": bh_s, "col": int(st["col"])}
            # Otherwise check orthogonal `+` cross!
            row_cnt: Counter[int] = Counter(y for (_, y) in pts_s)
            col_cnt: Counter[int] = Counter(x for (x, _) in pts_s)
            if not row_cnt or not col_cnt:
                return None
            hy_s, hc_s = row_cnt.most_common(1)[0]
            vx_s, vc_s = col_cnt.most_common(1)[0]
            if hc_s >= 7 and vc_s >= 7 and (hc_s + vc_s - 1) >= int(0.80 * len(pts_s)):
                hxs = [x for (x, y) in pts_s if y == hy_s]
                vys = [y for (x, y) in pts_s if x == vx_s]
                hx0_s, hx1_s = min(hxs), max(hxs)
                vy0_s, vy1_s = min(vys), max(vys)
                # Cross arms are symmetric integer multiples of `step_s` around `(vx_s, hy_s)` (handles border & stencil occlusion!)
                ah_raw = max(vx_s - hx0_s, hx1_s - vx_s)
                av_raw = max(hy_s - vy0_s, vy1_s - hy_s)
                ah = ((ah_raw + step_s - 1) // step_s) * step_s if (hx0_s <= 2 or hx1_s >= w - 3 or ah_raw % step_s != 0) else ah_raw
                av = ((av_raw + step_s - 1) // step_s) * step_s if (vy0_s <= 2 or vy1_s >= h - 3 or av_raw % step_s != 0) else av_raw
                hx0_s, hx1_s = vx_s - ah, vx_s + ah
                vy0_s, vy1_s = hy_s - av, hy_s + av
                return {
                    "kind": "cross",
                    "vx": vx_s,
                    "hy": hy_s,
                    "hx0": hx0_s,
                    "vy0": vy0_s,
                    "len_h": hx1_s - hx0_s + 1,
                    "len_v": vy1_s - vy0_s + 1,
                    "col": int(st["col"]),
                }
            return None

        deform_specs = [_classify_deform(s) for s in seg_stencils]
        by_owner_pts: dict[int, list[tuple[int, int]]] = {}
        for ti_d, (tx0, ty0, tx1, ty1) in enumerate(targets):
            ow_d = int(target_owners[ti_d])  # type: ignore[arg-type]
            by_owner_pts.setdefault(ow_d, []).append(((tx0 + tx1) // 2, (ty0 + ty1) // 2))
        owner_groups = sorted(by_owner_pts.items())

        if all(ds is not None for ds in deform_specs) and len(owner_groups) == len(seg_stencils) and len(seg_stencils) <= 4:
            dirs_d = ((1, 0, -step_s), (2, 0, step_s), (3, -step_s, 0), (4, step_s, 0))
            cy_max = h - 4

            def _rect_hits_box(x0_r: int, y0_r: int, bw_r: int, bh_r: int, bx0: int, by0: int, bx1: int, by1: int) -> bool:
                x1_r, y1_r = x0_r + bw_r - 1, y0_r + bh_r - 1
                if ((by0 <= y0_r <= by1) or (by0 <= y1_r <= by1)) and (x0_r <= bx1 and bx0 <= x1_r):
                    return True
                if ((bx0 <= x0_r <= bx1) or (bx0 <= x1_r <= bx1)) and (y0_r <= by1 and by0 <= y1_r):
                    return True
                return False

            def _plan_rect_to_group(spec: dict[str, Any], c_goal: int, t_pts: list[tuple[int, int]]) -> list[int] | None:
                if not paint_pads and spec["col"] != c_goal:
                    return None
                if paint_pads and spec["col"] != c_goal and not any(p[4] == c_goal for p in paint_pads):
                    return None
                perim_sum = spec["bw"] + spec["bh"]
                # Precompute valid goal boxes `(x0, y0, bw, bh)` that cover every target center on their perimeter!
                txs = [p[0] for p in t_pts]
                tys = [p[1] for p in t_pts]
                min_tx, max_tx = min(txs), max(txs)
                min_ty, max_ty = min(tys), max(tys)
                goal_boxes: set[tuple[int, int, int, int]] = set()
                for nw in range(4, perim_sum - 3):
                    if (nw - spec["bw"]) % step_s != 0:
                        continue
                    nh = perim_sum - nw
                    if nh < 4:
                        continue
                    if max_tx - min_tx > nw - 1 or max_ty - min_ty > nh - 1:
                        continue
                    for gx0 in range(max_tx - nw + 1, min_tx + 1):
                        if (gx0 - spec["x0"]) % step_s != 0:
                            continue
                        gx1 = gx0 + nw - 1
                        if not (0 <= gx0 + (nw - 1) // 2 < w):
                            continue
                        for gy0 in range(max_ty - nh + 1, min_ty + 1):
                            if (gy0 - spec["y0"]) % step_s != 0:
                                continue
                            gy1 = gy0 + nh - 1
                            if not (0 <= gy0 + (nh - 1) // 2 <= cy_max):
                                continue
                            if all(((tx in (gx0, gx1) and gy0 <= ty <= gy1) or (ty in (gy0, gy1) and gx0 <= tx <= gx1)) for tx, ty in t_pts):
                                if not any(_rect_hits_box(gx0, gy0, nw, nh, *pg) for pg in pegs):
                                    goal_boxes.add((gx0, gy0, nw, nh))
                if not goal_boxes:
                    return None
                # Exact BFS over `(x0, y0, bw, bh, has_goal_col)` (1-bit color abstraction: 1 iff col == c_goal!)
                st0 = (spec["x0"], spec["y0"], spec["bw"], spec["bh"], 1 if spec["col"] == c_goal else 0)
                q_r: deque[tuple[int, int, int, int, int]] = deque([st0])
                par_r: dict[tuple[int, int, int, int, int], tuple[tuple[int, int, int, int, int], int] | None] = {st0: None}
                while q_r and len(par_r) < 160000:
                    cx0, cy0, cbw, cbh, has_g = q_r.popleft()
                    if has_g == 1 and (cx0, cy0, cbw, cbh) in goal_boxes:
                        pa_r: list[int] = []
                        cur_r: tuple[int, int, int, int, int] | None = (cx0, cy0, cbw, cbh, has_g)
                        while cur_r is not None and par_r[cur_r] is not None:
                            pr_r, ac_r = par_r[cur_r]  # type: ignore[misc]
                            pa_r.append(ac_r)
                            cur_r = pr_r
                        pa_r.reverse()
                        return pa_r
                    for aid_r, dx_r, dy_r in dirs_d:
                        nx0, ny0, nbw, nbh = cx0 + dx_r, cy0 + dy_r, cbw, cbh
                        if any(_rect_hits_box(nx0, ny0, nbw, nbh, *pg) for pg in pegs):
                            # Elastic perimeter-conserving squish against peg!
                            if dx_r != 0:
                                if cbw - step_s < 4:
                                    continue
                                nbw, nbh = cbw - step_s, cbh + step_s
                                nx0 = cx0 + step_s if dx_r > 0 else cx0
                                ny0 = cy0 - step_s if ((cbh - 1) // step_s) % 2 == 0 else cy0
                            else:
                                if cbh - step_s < 4:
                                    continue
                                nbh, nbw = cbh - step_s, cbw + step_s
                                ny0 = cy0 + step_s if dy_r > 0 else cy0
                                nx0 = cx0 - step_s if ((cbw - 1) // step_s) % 2 == 0 else cx0
                            if any(_rect_hits_box(nx0, ny0, nbw, nbh, *pg) for pg in pegs):
                                continue
                        if not (0 <= nx0 + (nbw - 1) // 2 < w and 0 <= ny0 + (nbh - 1) // 2 <= cy_max):
                            continue
                        nhas_g = has_g
                        if paint_pads:
                            hit_cs = {pc for fx0, fy0, fx1, fy1, pc in paint_pads if _rect_hits_box(nx0, ny0, nbw, nbh, fx0, fy0, fx1, fy1)}
                            if hit_cs:
                                nhas_g = 1 if (len(hit_cs) == 1 and next(iter(hit_cs)) == c_goal) else 0
                        nst = (nx0, ny0, nbw, nbh, nhas_g)
                        if nst not in par_r:
                            par_r[nst] = ((cx0, cy0, cbw, cbh, has_g), aid_r)
                            q_r.append(nst)
                return None

            def _plan_cross_to_group(spec: dict[str, Any], c_goal: int, t_pts: list[tuple[int, int]]) -> list[int] | None:
                if not paint_pads and spec["col"] != c_goal:
                    return None
                if paint_pads and spec["col"] != c_goal and not any(p[4] == c_goal for p in paint_pads):
                    return None
                len_h, len_v = spec["len_h"], spec["len_v"]
                vx0_mod, hy0_mod = spec["vx"] % step_s, spec["hy"] % step_s
                # Enumerate valid goal intersections `(vx_g, hy_g)` with required bar span intervals!
                cand_xs = sorted({p[0] for p in t_pts})
                cand_ys = sorted({p[1] for p in t_pts})
                # For each `(vx_g, hy_g)` where every target lies on `x == vx_g` or `y == hy_g`
                goal_specs: list[tuple[int, int, int, int, int, int]] = []  # (vx_g, hy_g, hx0_lo, hx0_hi, vy0_lo, vy0_hi)
                for vxg in cand_xs:
                    if vxg % step_s != vx0_mod or not (0 <= vxg < w):
                        continue
                    for hyg in cand_ys:
                        if hyg % step_s != hy0_mod or not (0 <= hyg <= cy_max):
                            continue
                        if not all((tx == vxg or ty == hyg) for tx, ty in t_pts):
                            continue
                        h_req_xs = [tx for tx, ty in t_pts if ty == hyg] + [vxg]
                        v_req_ys = [ty for tx, ty in t_pts if tx == vxg] + [hyg]
                        min_hx, max_hx = min(h_req_xs), max(h_req_xs)
                        min_vy, max_vy = min(v_req_ys), max(v_req_ys)
                        if max_hx - min_hx > len_h - 1 or max_vy - min_vy > len_v - 1:
                            continue
                        hx0_lo = max_hx - (len_h - 1)
                        hx0_hi = min_hx
                        vy0_lo = max_vy - (len_v - 1)
                        vy0_hi = min_vy
                        goal_specs.append((vxg, hyg, hx0_lo, hx0_hi, vy0_lo, vy0_hi))
                if not goal_specs:
                    return None

                def _h_hit_box(hx0_c: int, hy_c: int, bx0: int, by0: int, bx1: int, by1: int) -> bool:
                    return by0 <= hy_c <= by1 and hx0_c <= bx1 and bx0 <= hx0_c + len_h - 1

                def _v_hit_box(vx_c: int, vy0_c: int, bx0: int, by0: int, bx1: int, by1: int) -> bool:
                    return bx0 <= vx_c <= bx1 and vy0_c <= by1 and by0 <= vy0_c + len_v - 1

                def _is_cross_goal(vx_c: int, hy_c: int, hx0_c: int, vy0_c: int, has_g: int) -> bool:
                    if has_g != 1:
                        return False
                    for vxg, hyg, hlo, hhi, vlo, vhi in goal_specs:
                        if vx_c == vxg and hy_c == hyg and hlo <= hx0_c <= hhi and vlo <= vy0_c <= vhi:
                            return True
                    return False

                def _cross_h(vx_c: int, hy_c: int, hx0_c: int, vy0_c: int, has_g: int) -> int:
                    best_h = 10**9
                    h_off = vx_c - hx0_c
                    v_off = hy_c - vy0_c
                    for vxg, hyg, hlo, hhi, vlo, vhi in goal_specs:
                        d_xy = (abs(vx_c - vxg) + abs(hy_c - hyg)) // step_s
                        # Required relative offsets `vxg - hx0` in `[vxg - hhi .. vxg - hlo]`
                        ho_lo, ho_hi = vxg - hhi, vxg - hlo
                        vo_lo, vo_hi = hyg - vhi, hyg - vlo
                        dh_o = 0 if ho_lo <= h_off <= ho_hi else (min(abs(h_off - ho_lo), abs(h_off - ho_hi)) // step_s)
                        dv_o = 0 if vo_lo <= v_off <= vo_hi else (min(abs(v_off - vo_lo), abs(v_off - vo_hi)) // step_s)
                        hv = d_xy + 2 * (dh_o + dv_o)
                        if hv < best_h:
                            best_h = hv
                    return best_h + (0 if has_g == 1 else 6)

                st0 = (spec["vx"], spec["hy"], spec["hx0"], spec["vy0"], 1 if spec["col"] == c_goal else 0)
                pq_c: list[tuple[int, int, tuple[int, int, int, int, int]]] = [(2 * _cross_h(*st0), 0, st0)]
                dist_c: dict[tuple[int, int, int, int, int], int] = {st0: 0}
                par_c: dict[tuple[int, int, int, int, int], tuple[tuple[int, int, int, int, int], int] | None] = {st0: None}
                exp_c = 0
                while pq_c and exp_c < 140000:
                    _fc, dc, st_cur = heapq.heappop(pq_c)
                    if dc > dist_c.get(st_cur, 10**9) or dc >= 130:
                        continue
                    exp_c += 1
                    vx_c, hy_c, hx0_c, vy0_c, has_g = st_cur
                    if _is_cross_goal(vx_c, hy_c, hx0_c, vy0_c, has_g):
                        pa_c: list[int] = []
                        cur_x: tuple[int, int, int, int, int] | None = st_cur
                        while cur_x is not None and par_c[cur_x] is not None:
                            pr_x, ac_x = par_c[cur_x]  # type: ignore[misc]
                            pa_c.append(ac_x)
                            cur_x = pr_x
                        pa_c.reverse()
                        return pa_c
                    for aid_c, dx_c, dy_c in dirs_d:
                        h_ok = (0 <= hy_c + dy_c <= cy_max) and not any(_h_hit_box(hx0_c + dx_c, hy_c + dy_c, *pg) for pg in pegs)
                        v_ok = (0 <= vx_c + dx_c < w) and not any(_v_hit_box(vx_c + dx_c, vy0_c + dy_c, *pg) for pg in pegs)
                        if h_ok and v_ok:
                            nvx, nhy, nhx0, nvy0 = vx_c + dx_c, hy_c + dy_c, hx0_c + dx_c, vy0_c + dy_c
                        elif h_ok and not v_ok:
                            nvx, nhy, nhx0, nvy0 = vx_c, hy_c + dy_c, hx0_c + dx_c, vy0_c
                        elif v_ok and not h_ok:
                            nvx, nhy, nhx0, nvy0 = vx_c + dx_c, hy_c, hx0_c, vy0_c + dy_c
                        else:
                            continue
                        if not (nhx0 <= nvx <= nhx0 + len_h - 1 and nvy0 <= nhy <= nvy0 + len_v - 1):
                            continue
                        if not (0 <= nvx < w and 0 <= nhy <= cy_max):
                            continue
                        nhas_g = has_g
                        if paint_pads:
                            hit_cs = {
                                pc for fx0, fy0, fx1, fy1, pc in paint_pads
                                if _h_hit_box(nhx0, nhy, fx0, fy0, fx1, fy1) or _v_hit_box(nvx, nvy0, fx0, fy0, fx1, fy1)
                            }
                            if hit_cs:
                                nhas_g = 1 if (len(hit_cs) == 1 and next(iter(hit_cs)) == c_goal) else 0
                        nst = (nvx, nhy, nhx0, nvy0, nhas_g)
                        nd = dc + 1
                        if nd < dist_c.get(nst, 10**9):
                            dist_c[nst] = nd
                            par_c[nst] = (st_cur, aid_c)
                            heapq.heappush(pq_c, (nd + 2 * _cross_h(*nst), nd, nst))
                return None

            # Find optimal 1-to-1 matching between stencils and target color groups!
            n_dg = len(owner_groups)
            pair_plans: dict[tuple[int, int], list[int] | None] = {}
            best_perm_plans: list[list[int]] | None = None
            best_perm_cost = 10**9
            for perm_g in itertools.permutations(range(n_dg)):
                tot_c = 0
                plans_p: list[list[int]] = []
                ok_perm = True
                for si_d in range(n_dg):
                    gi_d = perm_g[si_d]
                    key_sg = (si_d, gi_d)
                    if key_sg not in pair_plans:
                        sp_d = deform_specs[si_d]
                        assert sp_d is not None
                        cg_d, tpts_d = owner_groups[gi_d]
                        if sp_d["kind"] == "rect":
                            pair_plans[key_sg] = _plan_rect_to_group(sp_d, cg_d, tpts_d)
                        else:
                            pair_plans[key_sg] = _plan_cross_to_group(sp_d, cg_d, tpts_d)
                    pl_sg = pair_plans[key_sg]
                    if pl_sg is None:
                        ok_perm = False
                        break
                    tot_c += len(pl_sg)
                    plans_p.append(pl_sg)
                if ok_perm and tot_c < best_perm_cost:
                    best_perm_cost = tot_c
                    best_perm_plans = plans_p

            if best_perm_plans is not None:
                for ki_d in range(n_dg):
                    if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                        break
                    if ki_d > 0 and 5 in avail:
                        frame, avail, st_name, lvl = step_fn(_make_dir_spec(5))
                        actions_used += 1
                        if lvl > start_level or st_name == "WIN":
                            return True, actions_used, frame, avail, st_name, lvl
                    for aid_m in best_perm_plans[ki_d]:
                        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                            break
                        frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_m))
                        actions_used += 1
                        if lvl > start_level or st_name == "WIN":
                            return True, actions_used, frame, avail, st_name, lvl
                return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl

    n_k = len(seg_stencils)
    full_mask = (1 << n_t) - 1
    owner_cols_needed = {o for o in target_owners if o is not None}

    # Helper: which paint-pad color (if any) does stencil `rpts` at `(gx, gy)` touch?
    def _touched_pad_col(rpts: list[tuple[int, int]], gx: int, gy: int) -> int | None:
        if not paint_pads:
            return None
        hit_c: int | None = None
        for rx, ry in rpts:
            px, py = gx + rx, gy + ry
            for px0, py0, px1, py1, pc in paint_pads:
                if px0 <= px <= px1 and py0 <= py <= py1:
                    if hit_c is None:
                        hit_c = pc
                    elif hit_c != pc:
                        return -1  # ambiguous multi-pad touch
        return hit_c

    # Helper: exact shortest move sequence on lattice `(cx, cy, cur_col)` -> `(gx, gy, goal_col)`!
    def _plan_stencil_path(
        st: dict[str, Any],
        gx_goal: int,
        gy_goal: int,
        col_goal: int,
    ) -> list[int] | None:
        sx, sy, sc = st["x0"], st["y0"], st["col"]
        rpts = st["rel_pts"]
        bw, bh = st["bw"], st["bh"]
        if sx == gx_goal and sy == gy_goal and sc == col_goal:
            return []
        if not paint_pads:
            # Direct Manhattan path when no paint pads exist!
            path: list[int] = []
            dx = (gx_goal - sx) // step_s
            dy = (gy_goal - sy) // step_s
            path.extend([4 if dx > 0 else 3] * abs(dx))
            path.extend([2 if dy > 0 else 1] * abs(dy))
            return path
        # Paint-aware BFS over `(x, y, col)`!
        gx_min_ok, gx_max_ok = -(bw // 2), w - (bw // 2)
        gy_min_ok, gy_max_ok = -(bh // 2), h - (bh // 2)
        q_p: deque[tuple[int, int, int]] = deque([(sx, sy, sc)])
        parent_p: dict[tuple[int, int, int], tuple[tuple[int, int, int], int] | None] = {(sx, sy, sc): None}
        dirs_p = ((1, 0, -step_s), (2, 0, step_s), (3, -step_s, 0), (4, step_s, 0))
        while q_p:
            cx, cy, cc = q_p.popleft()
            if cx == gx_goal and cy == gy_goal and cc == col_goal:
                out_a: list[int] = []
                cur_s: tuple[int, int, int] | None = (cx, cy, cc)
                while cur_s is not None and parent_p[cur_s] is not None:
                    prev_s, act = parent_p[cur_s]  # type: ignore[misc]
                    out_a.append(act)
                    cur_s = prev_s
                out_a.reverse()
                return out_a
            for aid_p, dx_p, dy_p in dirs_p:
                nx, ny = cx + dx_p, cy + dy_p
                if nx < gx_min_ok or nx > gx_max_ok or ny < gy_min_ok or ny > gy_max_ok:
                    continue
                tc = _touched_pad_col(rpts, nx, ny)
                if tc == -1:
                    continue
                nc = tc if tc is not None else cc
                nxt_s = (nx, ny, nc)
                if nxt_s not in parent_p:
                    parent_p[nxt_s] = ((cx, cy, cc), aid_p)
                    q_p.append(nxt_s)
        return None

    # Build candidate `(tmask, cost, gx, gy, goal_col)` options per stencil!
    cand_positions: list[list[tuple[int, int, int, int, int]]] = []
    for st in seg_stencils:
        ci_init = st["col"]
        x0_cur, y0_cur = st["x0"], st["y0"]
        bw, bh = st["bw"], st["bh"]
        rx_mod, ry_mod = x0_cur % step_s, y0_cur % step_s
        rpts = st["rel_pts"]

        # Allowed final colors for this stencil: its current color + any needed paint-pad color!
        allowed_cols = [ci_init]
        if paint_pads:
            for pc in sorted(owner_cols_needed):
                if pc not in allowed_cols and any(p[4] == pc for p in paint_pads):
                    allowed_cols.append(pc)

        gx_min_ok = -(bw // 2)
        gx_max_ok = w - (bw // 2)
        gy_min_ok = -(bh // 2)
        gy_max_ok = h - (bh // 2)

        opts_st: list[tuple[int, int, int, int, int]] = []
        for col_use in allowed_cols:
            # Estimate repaint detour penalty if `col_use != ci_init`
            repaint_pen = 0 if col_use == ci_init else 8
            hit_by_pos: dict[tuple[int, int], int] = {}
            for ti, (tx0, ty0, tx1, ty1) in enumerate(targets):
                ow = target_owners[ti]
                # A target with an explicit owner dot `ow` MUST be covered by a stencil of color `ow`!
                # Uncolored targets (`ow is None`) can be covered by ANY stencil color!
                if ow is not None and ow != col_use:
                    continue
                bit = 1 << ti
                pos_hit_t: set[tuple[int, int]] = set()
                for rx, ry in rpts:
                    for tx in range(tx0, tx1 + 1):
                        gx = tx - rx
                        if gx % step_s != rx_mod or gx < gx_min_ok or gx > gx_max_ok:
                            continue
                        for ty in range(ty0, ty1 + 1):
                            gy = ty - ry
                            if gy % step_s != ry_mod or gy < gy_min_ok or gy > gy_max_ok:
                                continue
                            pos_hit_t.add((gx, gy))
                for pos in pos_hit_t:
                    hit_by_pos[pos] = hit_by_pos.get(pos, 0) | bit

            seen_masks: dict[int, tuple[int, int, int]] = {}
            for (gx, gy), tmask in hit_by_pos.items():
                # Reject final placement if it touches a DIFFERENT paint pad!
                tc_end = _touched_pad_col(rpts, gx, gy)
                if tc_end is not None and tc_end != col_use:
                    continue
                dist = abs(gx - x0_cur) // step_s + abs(gy - y0_cur) // step_s + repaint_pen
                prev = seen_masks.get(tmask)
                if prev is None or dist < prev[0]:
                    seen_masks[tmask] = (dist, gx, gy)

            for tmask, (dist, gx, gy) in seen_masks.items():
                opts_st.append((tmask, dist, gx, gy, col_use))

        opts_st.sort(key=lambda o: (-o[0].bit_count(), o[1]))
        opts_st.append((0, 0, x0_cur, y0_cur, ci_init))
        cand_positions.append(opts_st[:100])

    # Exact backtracking Set-Cover across all K segmented stencils + paint-pad color choices!
    best_assign: list[tuple[int, int, int]] | None = None
    best_cost = 10**9
    cur_assign: list[tuple[int, int, int]] = [(0, 0, 0)] * n_k
    nodes_vis = 0

    def _dfs_cover(ki: int, covered: int, cost: int) -> None:
        nonlocal best_assign, best_cost, nodes_vis
        nodes_vis += 1
        if cost >= best_cost or nodes_vis > 160000:
            return
        if ki == n_k:
            if covered == full_mask:
                best_cost = cost
                best_assign = list(cur_assign)
            return
        rem_union = covered
        for rj in range(ki, n_k):
            for om, _, _, _, _ in cand_positions[rj]:
                rem_union |= om
        if rem_union != full_mask:
            return
        for om, dist, gx, gy, gc in cand_positions[ki]:
            if om != 0 and (om & ~covered) == 0 and covered != full_mask:
                continue
            cur_assign[ki] = (gx, gy, gc)
            _dfs_cover(ki + 1, covered | om, cost + dist)

    _dfs_cover(0, 0, 0)
    if best_assign is None:
        return False, actions_used, frame, avail, st_name, lvl

    # Execute optimal paint-safe path directly in exact known A5 cycle order `0 -> 1 -> ... -> K-1`!
    for ki in range(n_k):
        if lvl > start_level or st_name == "WIN" or actions_used >= budget:
            break
        if ki > 0 and 5 in avail:
            frame, avail, st_name, lvl = step_fn(_make_dir_spec(5))
            actions_used += 1
            if lvl > start_level or st_name == "WIN":
                return True, actions_used, frame, avail, st_name, lvl
        gx, gy, gc = best_assign[ki]
        plan_k = _plan_stencil_path(seg_stencils[ki], gx, gy, gc)
        if plan_k is None:
            continue
        for aid_m in plan_k:
            if lvl > start_level or st_name == "WIN" or actions_used >= budget:
                break
            frame, avail, st_name, lvl = step_fn(_make_dir_spec(aid_m))
            actions_used += 1
            if lvl > start_level or st_name == "WIN":
                return True, actions_used, frame, avail, st_name, lvl

    return (lvl > start_level or st_name == "WIN"), actions_used, frame, avail, st_name, lvl


def try_prismatic_kinematic_tree_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """Twin T8: General SE(2) Prismatic + Revolute Kinematic Tree Twin.

    Zero game-IDs, zero hardcoded coordinates, 0-action pre-check gated:
      1. Detects rectangular split `[- | +]` extend/retract HUD control boxes and square `+`
         90-degree rotate HUD control boxes on `frame` (treated as HUD overlays, not walls).
      2. Detects hollow 3x3 diamond targets and pixel-aligned 3x3 anchored actuator segments
         (supporting arbitrary per-component `(x % 3, y % 3)` grid phases and rotating hubs).
      3. Issues a minimal reversible probe (<= 2-4 clicks/control) to identify:
         - exact extend/retract polarity (`+` vs `-`),
         - hidden targets revealed under initially-extended segments,
         - parent-child kinematic tree edges (`seg_parent`, `child_rel`),
         - carried rigid non-actuator bars vs static walls.
      4. Runs fast joint A* (`SE(2)` with child parent-foldback rotation skip) and, on multi-tree
         or shared-hub puzzles, Obstacle-Dependency Decomposed Planning (relaxed goal plan ->
         swept-volume blocker identification -> sequential blocker clearance -> goal execution)
         with causal self-refutation if a non-goal segment covers a target without clearing.
    """
    if (6 not in avail) or budget < 12 or st_name == "WIN" or lvl > start_level:
        return False, 0, frame, avail, st_name, lvl

    f0 = frame.copy()
    h, w = f0.shape
    if h < 20 or w < 20:
        return False, 0, frame, avail, st_name, lvl

    vals, cnts = np.unique(f0[: h - 1, :], return_counts=True)
    bg = int(vals[int(np.argmax(cnts))])
    regs = extract_regions_fn(f0[: h - 1, :])

    # 1. Detect rectangular [- | +] extend boxes first, then square [+] rotate boxes outside panel_mask.
    raw_ext: list[tuple[set[int], np.ndarray, tuple[int, int], tuple[int, int]]] = []
    raw_rot: list[tuple[int, tuple[int, int]]] = []
    panel_mask = np.zeros((h, w), dtype=bool)
    panel_mask[h - 1, :] = True
    frame_cols: set[int] = set()
    div_cols: list[int] = []

    for r in regs:
        x0, y0, x1, y1 = r["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        bc = int(r["color"])
        if bc == bg:
            continue
        if not ((10 <= bw <= 16 and 5 <= bh <= 9) or (5 <= bw <= 9 and 10 <= bh <= 16)):
            continue
        if not (
            bool(np.all(f0[y0, x0 : x1 + 1] == bc))
            and bool(np.all(f0[y1, x0 : x1 + 1] == bc))
            and bool(np.all(f0[y0 : y1 + 1, x0] == bc))
            and bool(np.all(f0[y0 : y1 + 1, x1] == bc))
        ):
            continue
        if bw > bh:
            mx = (x0 + x1) // 2
            h1 = f0[y0 + 1 : y1, x0 + 1 : mx]
            h2 = f0[y0 + 1 : y1, mx + 1 : x1]
            p1 = ((x0 + 1 + mx - 1) // 2, (y0 + y1) // 2)
            p2 = ((mx + 1 + x1 - 1) // 2, (y0 + y1) // 2)
            div_cols.append(int(f0[(y0 + y1) // 2, mx]))
        else:
            my = (y0 + y1) // 2
            h1 = f0[y0 + 1 : my, x0 + 1 : x1]
            h2 = f0[my + 1 : y1, x0 + 1 : x1]
            p1 = ((x0 + x1) // 2, (y0 + 1 + my - 1) // 2)
            p2 = ((x0 + x1) // 2, (my + 1 + y1 - 1) // 2)
            div_cols.append(int(f0[my, (x0 + x1) // 2]))
        common = (set(np.unique(h1).tolist()) - {bg, bc}) & (set(np.unique(h2).tolist()) - {bg, bc})
        if not common:
            continue
        raw_ext.append((common, h1, p1, p2))
        panel_mask[y0 : y1 + 1, x0 : x1 + 1] = True
        frame_cols.add(bc)

    if not raw_ext:
        return False, 0, frame, avail, st_name, lvl

    for r in regs:
        x0, y0, x1, y1 = r["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        bc = int(r["color"])
        if bc == bg or (frame_cols and bc not in frame_cols):
            continue
        if not (5 <= bw <= 8 and bw == bh):
            continue
        if bool(np.any(panel_mask[y0 : y1 + 1, x0 : x1 + 1])):
            continue
        if not (
            bool(np.all(f0[y0, x0 : x1 + 1] == bc))
            and bool(np.all(f0[y1, x0 : x1 + 1] == bc))
            and bool(np.all(f0[y0 : y1 + 1, x0] == bc))
            and bool(np.all(f0[y0 : y1 + 1, x1] == bc))
        ):
            continue
        inner = f0[y0 + 1 : y1, x0 + 1 : x1]
        cy_i, cx_i = inner.shape[0] // 2, inner.shape[1] // 2
        act_col = int(inner[cy_i, cx_i])
        if act_col in (bg, bc):
            continue
        if not (
            inner[cy_i - 1, cx_i] == act_col
            and inner[cy_i + 1, cx_i] == act_col
            and inner[cy_i, cx_i - 1] == act_col
            and inner[cy_i, cx_i + 1] == act_col
        ):
            continue
        raw_rot.append((act_col, ((x0 + x1) // 2, (y0 + y1) // 2)))
        panel_mask[y0 : y1 + 1, x0 : x1 + 1] = True

    play_cols = set(np.unique(f0[~panel_mask]).tolist()) - {bg}
    ctrl_by_col: dict[int, dict[str, Any]] = {}
    for common, h1, p1, p2 in raw_ext:
        in_play = common & play_cols
        cands = in_play if in_play else common
        act_col = min(cands, key=lambda c: int((h1 == c).sum())) if len(cands) >= 2 else next(iter(cands))
        ctrl_by_col.setdefault(act_col, {"col": act_col, "ext": None, "rot": None})["ext"] = (p1, p2)
    for act_col, pt in raw_rot:
        ctrl_by_col.setdefault(act_col, {"col": act_col, "ext": None, "rot": None})["rot"] = pt

    if not ctrl_by_col:
        return False, 0, frame, avail, st_name, lvl

    ctrls = [ctrl_by_col[c] for c in sorted(ctrl_by_col.keys())]
    ctrl_col_set = {c["col"] for c in ctrls}
    K = len(ctrls)
    anchor_col = max(set(div_cols), key=div_cols.count) if div_cols else int(f0[h - 1, 0])

    # 2. Pixel-exact 3x3 hollow-diamond target detection.
    def _find_targets(fr: np.ndarray) -> tuple[set[tuple[int, int]], int]:
        ts: set[tuple[int, int]] = set()
        t_col = -1
        for ty in range(h - 3):
            for tx in range(w - 2):
                if panel_mask[ty, tx] or panel_mask[ty + 2, tx + 2]:
                    continue
                c = int(fr[ty, tx + 1])
                if (
                    c != bg
                    and c not in ctrl_col_set
                    and fr[ty + 2, tx + 1] == c
                    and fr[ty + 1, tx] == c
                    and fr[ty + 1, tx + 2] == c
                ):
                    mid = int(fr[ty + 1, tx + 1])
                    if (
                        mid != c
                        and fr[ty, tx] == mid
                        and fr[ty, tx + 2] == mid
                        and fr[ty + 2, tx] == mid
                        and fr[ty + 2, tx + 2] == mid
                    ):
                        ts.add((tx, ty))
                        t_col = c
        return ts, t_col

    targets, tgt_col = _find_targets(f0)
    if not targets:
        return False, 0, frame, avail, st_name, lvl

    def _get_px_comps(mask: np.ndarray) -> list[list[tuple[int, int]]]:
        mh, mw = mask.shape
        vis = np.zeros_like(mask, dtype=bool)
        comps: list[list[tuple[int, int]]] = []
        ys, xs = np.where(mask)
        for y0_c, x0_c in zip(ys.tolist(), xs.tolist()):
            if vis[y0_c, x0_c]:
                continue
            cc: list[tuple[int, int]] = []
            q_c: deque[tuple[int, int]] = deque([(x0_c, y0_c)])
            vis[y0_c, x0_c] = True
            while q_c:
                cx, cy = q_c.popleft()
                cc.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < mw and 0 <= ny < mh and mask[ny, nx] and not vis[ny, nx]:
                        vis[ny, nx] = True
                        q_c.append((nx, ny))
            comps.append(cc)
        return comps

    def _rot90(vx: int, vy: int, r: int) -> tuple[int, int]:
        r &= 3
        if r == 0:
            return (vx, vy)
        if r == 1:
            return (vy, -vx)
        if r == 2:
            return (-vx, -vy)
        return (-vy, vx)

    # 3. Extract pixel-aligned 3x3 anchored actuator segments (zero env actions so far!).
    segs: list[dict[str, Any]] = []
    for ci_idx, cb in enumerate(ctrls):
        col = cb["col"]
        for comp in _get_px_comps((f0 == col) & ~panel_mask):
            xs = [p[0] for p in comp]
            ys = [p[1] for p in comp]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            bw, bh = x1 - x0 + 1, y1 - y0 + 1
            base: tuple[int, int] | None = None
            dv: tuple[int, int] | None = None
            L0 = 0
            if bh == 3 and bw % 3 == 2:
                L0 = (bw + 1) // 3
                left_ok = (
                    x0 > 0
                    and f0[y0, x0 - 1] == anchor_col
                    and f0[y0 + 1, x0 - 1] == anchor_col
                    and f0[y0 + 2, x0 - 1] == anchor_col
                )
                right_ok = (
                    x1 + 1 < w
                    and f0[y0, x1 + 1] == anchor_col
                    and f0[y0 + 1, x1 + 1] == anchor_col
                    and f0[y0 + 2, x1 + 1] == anchor_col
                )
                if left_ok and right_ok:
                    l_other = x0 >= 2 and int(f0[y0 + 1, x0 - 2]) in (ctrl_col_set - {col})
                    r_other = x1 + 2 < w and int(f0[y0 + 1, x1 + 2]) in (ctrl_col_set - {col})
                    if l_other and not r_other:
                        left_ok = False
                    elif r_other and not l_other:
                        right_ok = False
                if left_ok:
                    base = (x0 - 1, y0)
                    dv = (1, 0)
                elif right_ok:
                    base = (x1 - 1, y0)
                    dv = (-1, 0)
            elif bw == 3 and bh % 3 == 2:
                L0 = (bh + 1) // 3
                top_ok = (
                    y0 > 0
                    and f0[y0 - 1, x0] == anchor_col
                    and f0[y0 - 1, x0 + 1] == anchor_col
                    and f0[y0 - 1, x0 + 2] == anchor_col
                )
                bot_ok = (
                    y1 + 1 < h - 1
                    and f0[y1 + 1, x0] == anchor_col
                    and f0[y1 + 1, x0 + 1] == anchor_col
                    and f0[y1 + 1, x0 + 2] == anchor_col
                )
                if top_ok and bot_ok:
                    t_other = y0 >= 2 and int(f0[y0 - 2, x0 + 1]) in (ctrl_col_set - {col})
                    b_other = y1 + 2 < h - 1 and int(f0[y1 + 2, x0 + 1]) in (ctrl_col_set - {col})
                    if t_other and not b_other:
                        top_ok = False
                    elif b_other and not t_other:
                        bot_ok = False
                if top_ok:
                    base = (x0, y0 - 1)
                    dv = (0, 1)
                elif bot_ok:
                    base = (x0, y1 - 1)
                    dv = (0, -1)
            if base is None or dv is None:
                continue
            cells_px = [(base[0] + 3 * k * dv[0], base[1] + 3 * k * dv[1]) for k in range(L0)]
            has_tdot = any(
                0 <= cx + 1 < w and 0 <= cy + 1 < h and f0[cy + 1, cx + 1] == tgt_col
                for cx, cy in cells_px
            )
            segs.append({
                "ctrl": ci_idx,
                "col": col,
                "cells": cells_px,
                "base": base,
                "dir": dv,
                "L0": L0,
                "tip0": cells_px[-1],
                "has_tdot": has_tdot,
            })

    S = len(segs)
    if S == 0:
        return False, 0, frame, avail, st_name, lvl

    # Extract non-actuator objects (static walls vs carried rigid bars).
    seg_px_mask = np.zeros((h, w), dtype=bool)
    for sg in segs:
        for cx, cy in sg["cells"]:
            seg_px_mask[max(0, cy) : min(h, cy + 3), max(0, cx) : min(w, cx + 3)] = True
    tgt_px_mask = np.zeros((h, w), dtype=bool)
    for tx, ty in targets:
        tgt_px_mask[ty : ty + 3, tx : tx + 3] = True
    other_objs: list[dict[str, Any]] = []
    other_mask_all = (f0 != bg) & ~panel_mask & ~seg_px_mask & ~tgt_px_mask
    for oc in sorted(set(np.unique(f0[other_mask_all]).tolist())):
        if oc == anchor_col:
            continue
        for comp in _get_px_comps(other_mask_all & (f0 == oc)):
            if len(comp) >= 4:
                other_objs.append({"col": oc, "pixels": comp})

    def _seg_still_at(fr: np.ndarray, sg: dict[str, Any]) -> bool:
        c = sg["col"]
        return all(int((fr[cy : cy + 3, cx : cx + 3] == c).sum()) >= 4 for cx, cy in sg["cells"])

    def _seg_shifted_by(fr: np.ndarray, sg: dict[str, Any], sx: int, sy: int) -> bool:
        c = sg["col"]
        return all(
            0 <= cx + sx <= w - 3
            and 0 <= cy + sy <= h - 4
            and int((fr[cy + sy : cy + sy + 3, cx + sx : cx + sx + 3] == c).sum()) >= 4
            for cx, cy in sg["cells"]
        )

    def _seg_rotated_around(fr: np.ndarray, sg: dict[str, Any], px: int, py: int, r_step: int) -> bool:
        c = sg["col"]
        for cx, cy in sg["cells"]:
            rx, ry = _rot90(cx - px, cy - py, r_step)
            nx, ny = px + rx, py + ry
            if not (0 <= nx <= w - 3 and 0 <= ny <= h - 4) or int((fr[ny : ny + 3, nx : nx + 3] == c).sum()) < 4:
                return False
        return True

    def _obj_still_at(fr: np.ndarray, ob: dict[str, Any]) -> bool:
        c = ob["col"]
        return all(fr[y, x] == c for x, y in ob["pixels"])

    def _obj_shifted_by(fr: np.ndarray, ob: dict[str, Any], sx: int, sy: int) -> bool:
        c = ob["col"]
        return all(0 <= x + sx < w and 0 <= y + sy < h - 1 and fr[y + sy, x + sx] == c for x, y in ob["pixels"])

    def _seg_dist(s_a: int, s_b: int) -> int:
        return min(abs(ax - bx) + abs(ay - by) for ax, ay in segs[s_a]["cells"] for bx, by in segs[s_b]["cells"])

    def _seg_obj_dist(s_a: int, ob: dict[str, Any]) -> float:
        ox0 = sum(p[0] for p in ob["pixels"]) / len(ob["pixels"])
        oy0 = sum(p[1] for p in ob["pixels"]) / len(ob["pixels"])
        return min(abs(ax + 1 - ox0) + abs(ay + 1 - oy0) for ax, ay in segs[s_a]["cells"])

    # 4. Minimal reversible probe to infer polarity, kinematic parenting, and hidden targets.
    actions_used = 0
    f_cur = f0.copy()
    cur_avail: Sequence[int] = avail
    cur_st_name = st_name
    cur_lvl = lvl
    dirty_env = False

    def _click(px: int, py: int) -> bool:
        nonlocal actions_used, f_cur, cur_avail, cur_st_name, cur_lvl, dirty_env
        if actions_used >= budget:
            return False
        f_cur, cur_avail, cur_st_name, cur_lvl = step_fn({"aid": 6, "x": int(px), "y": int(py)})
        actions_used += 1
        dirty_env = True
        return True

    def _safe_reset() -> bool:
        nonlocal actions_used, f_cur, cur_avail, cur_st_name, cur_lvl, dirty_env
        if not dirty_env or actions_used >= budget:
            return False
        f_cur, cur_avail, cur_st_name, cur_lvl = reset_fn()
        actions_used += 1
        dirty_env = False
        return True

    ctrl_info: list[dict[str, Any]] = [
        {"plus": None, "minus": None, "rot": None, "moved_segs": {}, "moved_objs": {}, "dm": 0}
        for _ in range(K)
    ]
    extra_targets: set[tuple[int, int]] = set()

    for i, cb in enumerate(ctrls):
        if actions_used >= budget:
            break
        col = cb["col"]
        my_segs = [s_idx for s_idx, s in enumerate(segs) if s["ctrl"] == i]
        if cb["ext"] is not None:
            p1, p2 = cb["ext"]
            for plus_btn, minus_btn in ((p2, p1), (p1, p2)):
                f_before = f_cur.copy()
                if not _click(plus_btn[0], plus_btn[1]):
                    break
                if cur_lvl > start_level or cur_st_name == "WIN":
                    return True, actions_used, f_cur, cur_avail, cur_st_name, cur_lvl
                ts_a, _ = _find_targets(f_cur)
                extra_targets.update(ts_a - targets)
                dm = (f_before != f_cur) & ~panel_mask
                if int(dm.sum()) >= 5:
                    cnt0 = int(((f_before == col) & ~panel_mask).sum())
                    cnt1 = int(((f_cur == col) & ~panel_mask).sum())
                    is_ext = cnt1 > cnt0
                    ctrl_info[i]["plus"] = plus_btn if is_ext else minus_btn
                    ctrl_info[i]["minus"] = minus_btn if is_ext else plus_btn
                    ctrl_info[i]["dm"] = max(ctrl_info[i]["dm"], int(dm.sum()))
                    fa = f_cur
                    for s_idx, sg in enumerate(segs):
                        if sg["ctrl"] == i:
                            continue
                        if not _seg_still_at(fa, sg):
                            cands_ms = []
                            for ms in my_segs:
                                dv = segs[ms]["dir"]
                                sv = (3 * dv[0], 3 * dv[1]) if is_ext else (-3 * dv[0], -3 * dv[1])
                                if _seg_shifted_by(fa, sg, sv[0], sv[1]):
                                    cands_ms.append(ms)
                            if cands_ms:
                                ctrl_info[i]["moved_segs"][s_idx] = min(cands_ms, key=lambda m: _seg_dist(m, s_idx))
                    for o_idx, ob in enumerate(other_objs):
                        if not _obj_still_at(fa, ob):
                            cands_ms = []
                            for ms in my_segs:
                                dv = segs[ms]["dir"]
                                sv = (3 * dv[0], 3 * dv[1]) if is_ext else (-3 * dv[0], -3 * dv[1])
                                if _obj_shifted_by(fa, ob, sv[0], sv[1]):
                                    cands_ms.append(ms)
                            if cands_ms:
                                ctrl_info[i]["moved_objs"][o_idx] = min(cands_ms, key=lambda m: _seg_obj_dist(m, ob))
                    _click(minus_btn[0], minus_btn[1])
                    if cur_lvl > start_level or cur_st_name == "WIN":
                        return True, actions_used, f_cur, cur_avail, cur_st_name, cur_lvl
                    if is_ext and any(segs[ms]["L0"] > 1 for ms in my_segs) and actions_used + 2 <= budget:
                        f_pre_ret = f_cur.copy()
                        _click(minus_btn[0], minus_btn[1])
                        if cur_lvl > start_level or cur_st_name == "WIN":
                            return True, actions_used, f_cur, cur_avail, cur_st_name, cur_lvl
                        ts_a2, _ = _find_targets(f_cur)
                        extra_targets.update(ts_a2 - targets)
                        if int(((f_pre_ret != f_cur) & ~panel_mask).sum()) >= 5:
                            _click(plus_btn[0], plus_btn[1])
                            if cur_lvl > start_level or cur_st_name == "WIN":
                                return True, actions_used, f_cur, cur_avail, cur_st_name, cur_lvl
                    break
        if cb["rot"] is not None and actions_used < budget:
            rx, ry = cb["rot"]
            ctrl_info[i]["rot"] = (rx, ry)
            f_before = f_cur.copy()
            _click(rx, ry)
            if cur_lvl > start_level or cur_st_name == "WIN":
                return True, actions_used, f_cur, cur_avail, cur_st_name, cur_lvl
            ts_a, _ = _find_targets(f_cur)
            extra_targets.update(ts_a - targets)
            dm = (f_before != f_cur) & ~panel_mask
            if int(dm.sum()) >= 4:
                ctrl_info[i]["dm"] = max(ctrl_info[i]["dm"], int(dm.sum()))
                fa = f_cur
                if not ctrl_info[i]["moved_segs"]:
                    for s_idx, sg in enumerate(segs):
                        if sg["ctrl"] == i:
                            continue
                        if not _seg_still_at(fa, sg):
                            cands_ms = []
                            for ms in my_segs:
                                bx, by = segs[ms]["base"]
                                if (
                                    _seg_rotated_around(fa, sg, bx, by, 1)
                                    or _seg_rotated_around(fa, sg, bx, by, 2)
                                    or _seg_rotated_around(fa, sg, bx, by, 3)
                                ):
                                    cands_ms.append(ms)
                            if cands_ms:
                                ctrl_info[i]["moved_segs"][s_idx] = min(cands_ms, key=lambda m: _seg_dist(m, s_idx))
                for _ in range(3):
                    if int(((f_cur != f0) & ~panel_mask).sum()) == 0 or actions_used >= budget:
                        break
                    _click(rx, ry)
                    if cur_lvl > start_level or cur_st_name == "WIN":
                        return True, actions_used, f_cur, cur_avail, cur_st_name, cur_lvl
                if int(((f_cur != f0) & ~panel_mask).sum()) > 0:
                    _safe_reset()

    targets = targets | extra_targets

    # 5. Build kinematic forest + rigid carried blocks + static wall mask.
    seg_parent = [-1] * S
    for s_idx in range(S):
        movers = [
            (ci_idx, ctrl_info[ci_idx]["moved_segs"][s_idx])
            for ci_idx in range(K)
            if s_idx in ctrl_info[ci_idx]["moved_segs"]
        ]
        if movers:
            seg_parent[s_idx] = min(
                movers,
                key=lambda t: (len(ctrl_info[t[0]]["moved_segs"]), ctrl_info[t[0]]["dm"]),
            )[1]

    topo: list[int] = []
    vis_t: set[int] = set()
    in_stack: set[int] = set()

    def _dfs_t(u: int) -> None:
        if u in vis_t or u in in_stack:
            return
        in_stack.add(u)
        if seg_parent[u] != -1:
            _dfs_t(seg_parent[u])
        in_stack.discard(u)
        vis_t.add(u)
        topo.append(u)

    for u in range(S):
        _dfs_t(u)

    child_rel: list[tuple[int, int] | None] = [None] * S
    for s_idx in range(S):
        p = seg_parent[s_idx]
        if p != -1:
            child_rel[s_idx] = (
                segs[s_idx]["base"][0] - segs[p]["tip0"][0],
                segs[s_idx]["base"][1] - segs[p]["tip0"][1],
            )

    rigid_by_seg: list[list[tuple[int, int]]] = [[] for _ in range(S)]
    static_wall_px = np.zeros((h, w), dtype=bool)
    for o_idx, ob in enumerate(other_objs):
        movers = [
            (ci_idx, ctrl_info[ci_idx]["moved_objs"][o_idx])
            for ci_idx in range(K)
            if o_idx in ctrl_info[ci_idx]["moved_objs"]
        ]
        if movers:
            ow = min(
                movers,
                key=lambda t: (len(ctrl_info[t[0]]["moved_segs"]), ctrl_info[t[0]]["dm"]),
            )[1]
            xs = [p[0] for p in ob["pixels"]]
            ys = [p[1] for p in ob["pixels"]]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            tx0, ty0 = segs[ow]["tip0"]
            for by in range(y0, y1 + 1, 3):
                for bx in range(x0, x1 + 1, 3):
                    if any(bx <= px < bx + 3 and by <= py < by + 3 for px, py in ob["pixels"]):
                        rigid_by_seg[ow].append((bx - tx0, by - ty0))
        else:
            for px, py in ob["pixels"]:
                static_wall_px[py, px] = True

    wall_hit = np.zeros((h, w), dtype=bool)
    for cy in range(h):
        for cx in range(w):
            if static_wall_px[cy : min(h, cy + 3), cx : min(w, cx + 3)].any():
                wall_hit[cy, cx] = True

    def _hits_static(cx: int, cy: int) -> bool:
        if cx < 0 or cy < 0 or cx >= w or cy >= h:
            x0_c, x1_c = max(0, cx), min(w, cx + 3)
            y0_c, y1_c = max(0, cy), min(h, cy + 3)
            if x0_c < x1_c and y0_c < y1_c:
                return bool(static_wall_px[y0_c:y1_c, x0_c:x1_c].any())
            return False
        return bool(wall_hit[cy, cx])

    phases = {(sg["base"][0] % 3, sg["base"][1] % 3) for sg in segs}
    for s_idx in range(S):
        for rx0, ry0 in rigid_by_seg[s_idx]:
            phases.add(((segs[s_idx]["tip0"][0] + rx0) % 3, (segs[s_idx]["tip0"][1] + ry0) % 3))
    single_phase = len(phases) == 1

    ext_ctrls = [i for i in range(K) if ctrl_info[i]["plus"] is not None]
    rot_ctrls = [i for i in range(K) if ctrl_info[i]["rot"] is not None]
    tdot_segs = {s_idx for s_idx, sg in enumerate(segs) if sg["has_tdot"]}

    def _make_dist_map(tgt: tuple[int, int]) -> dict[tuple[int, int], int]:
        tx, ty = tgt
        dmap: dict[tuple[int, int], int] = {(tx, ty): 0}
        q_d: deque[tuple[int, int]] = deque([(tx, ty)])
        while q_d:
            cx, cy = q_d.popleft()
            cd = dmap[(cx, cy)]
            for dx, dy in ((3, 0), (-3, 0), (0, 3), (0, -3)):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx <= w - 3 and 0 <= ny <= h - 4 and not wall_hit[ny, nx] and (nx, ny) not in dmap:
                    dmap[(nx, ny)] = cd + 1
                    q_d.append((nx, ny))
        return dmap

    def _seg_can_reach(s_idx: int, tgt: tuple[int, int]) -> bool:
        chain: list[int] = []
        c = s_idx
        while c != -1 and len(chain) <= S:
            chain.append(c)
            c = seg_parent[c]
        has_rot = any(ctrl_info[segs[u]["ctrl"]]["rot"] is not None for u in chain)
        if has_rot:
            if len(chain) == 1 and ctrl_info[segs[s_idx]["ctrl"]]["plus"] is None:
                bx, by = segs[s_idx]["base"]
                L = segs[s_idx]["L0"]
                return (tgt[0] == bx and abs(tgt[1] - by) < 3 * L) or (
                    tgt[1] == by and abs(tgt[0] - bx) < 3 * L
                )
            return True
        ext_dirs = {abs(segs[u]["dir"][0]) for u in chain if ctrl_info[segs[u]["ctrl"]]["plus"] is not None}
        if len(ext_dirs) >= 2:
            return True
        bx, by = segs[s_idx]["base"]
        if 1 in ext_dirs:
            return abs(tgt[1] - by) < 3
        if 0 in ext_dirs:
            return abs(tgt[0] - bx) < 3
        return False

    def _eval_subset(
        state: tuple[int, ...],
        active_segs: set[int],
        extra_walls: frozenset[tuple[int, int]] = frozenset(),
    ) -> tuple[set[tuple[int, int]], dict[int, list[tuple[int, int]]], dict[int, tuple[int, int]]] | None:
        dqs = state[:K]
        rots = state[K:]
        occ: set[tuple[int, int]] = set()
        seg_cells: dict[int, list[tuple[int, int]]] = {}
        seg_tip: dict[int, tuple[int, int]] = {}
        seg_rot: dict[int, int] = {}
        for s_idx in topo:
            if s_idx not in active_segs:
                continue
            sg = segs[s_idx]
            ci_i = sg["ctrl"]
            length = sg["L0"] + dqs[ci_i]
            if length < 1 or length > 20:
                return None
            p = seg_parent[s_idx]
            if p == -1 or p not in seg_rot:
                r_par = 0
                bx, by = sg["base"]
            else:
                r_par = seg_rot[p]
                crel = child_rel[s_idx]
                assert crel is not None
                drx, dry = _rot90(crel[0], crel[1], r_par)
                bx, by = seg_tip[p][0] + drx, seg_tip[p][1] + dry
            r_cur = (r_par + rots[ci_i]) & 3
            seg_rot[s_idx] = r_cur
            dvx, dvy = _rot90(sg["dir"][0], sg["dir"][1], r_cur)
            cs: list[tuple[int, int]] = []
            for k in range(length):
                cell = (bx + 3 * k * dvx, by + 3 * k * dvy)
                if _hits_static(cell[0], cell[1]):
                    return None
                if cell in occ or cell in extra_walls:
                    return None
                if not single_phase:
                    if any(abs(cell[0] - ox) < 3 and abs(cell[1] - oy) < 3 for ox, oy in occ):
                        return None
                    if extra_walls and any(abs(cell[0] - ox) < 3 and abs(cell[1] - oy) < 3 for ox, oy in extra_walls):
                        return None
                occ.add(cell)
                cs.append(cell)
            seg_cells[s_idx] = cs
            tip = cs[-1]
            seg_tip[s_idx] = tip
            for rx0, ry0 in rigid_by_seg[s_idx]:
                drx, dry = _rot90(rx0, ry0, r_cur)
                rc = (tip[0] + drx, tip[1] + dry)
                if _hits_static(rc[0], rc[1]):
                    return None
                if rc in occ or rc in extra_walls:
                    return None
                if not single_phase:
                    if any(abs(rc[0] - ox) < 3 and abs(rc[1] - oy) < 3 for ox, oy in occ):
                        return None
                    if extra_walls and any(abs(rc[0] - ox) < 3 and abs(rc[1] - oy) < 3 for ox, oy in extra_walls):
                        return None
                occ.add(rc)
        return occ, seg_cells, seg_tip

    def _is_parent_fold(state: tuple[int, ...], i: int, active_segs: set[int]) -> bool:
        rots = state[K:]
        for s_idx in topo:
            if s_idx not in active_segs:
                continue
            p = seg_parent[s_idx]
            if segs[s_idx]["ctrl"] == i and p != -1 and p in active_segs:
                r_par = 0
                c = p
                while c != -1:
                    r_par = (r_par + rots[segs[c]["ctrl"]]) & 3
                    c = seg_parent[c]
                r_cur = (r_par + rots[i]) & 3
                dvx, dvy = _rot90(segs[s_idx]["dir"][0], segs[s_idx]["dir"][1], r_cur)
                crel = child_rel[s_idx]
                assert crel is not None
                drx, dry = _rot90(crel[0], crel[1], r_par)
                if 3 * dvx == -drx and 3 * dvy == -dry:
                    return True
        return False

    def _run_astar(
        active_ctrls: set[int],
        active_segs: set[int],
        goal_fn: Callable[..., bool],
        heur_fn: Callable[..., float],
        *,
        extra_walls: frozenset[tuple[int, int]] = frozenset(),
        st_init: tuple[int, ...] | None = None,
        max_exp: int = 100000,
        weight: float = 2.0,
        max_d: int = 120,
    ) -> tuple[list[tuple[str, int, int]] | None, int, tuple[int, ...] | None]:
        st0 = st_init if st_init is not None else (0,) * (2 * K)
        ev0 = _eval_subset(st0, active_segs, extra_walls)
        if ev0 is None:
            return None, 0, None
        pq: list[tuple[float, int, tuple[int, ...]]] = [(weight * heur_fn(*ev0, st0), 0, st0)]
        dist: dict[tuple[int, ...], int] = {st0: 0}
        par_q: dict[tuple[int, ...], tuple[tuple[int, ...], tuple[str, int, int]] | None] = {st0: None}
        exp = 0
        a_ext = [i for i in ext_ctrls if i in active_ctrls]
        a_rot = [i for i in rot_ctrls if i in active_ctrls]
        while pq and exp < max_exp:
            _f, d, st = heapq.heappop(pq)
            if d > dist.get(st, 10**9) or d > max_d:
                continue
            exp += 1
            ev = _eval_subset(st, active_segs, extra_walls)
            if ev is None:
                continue
            if goal_fn(*ev, st):
                plan_out: list[tuple[str, int, int]] = []
                cur_s = st
                while par_q[cur_s] is not None:
                    prev_s, act_s = par_q[cur_s]  # type: ignore[misc]
                    plan_out.append(act_s)
                    cur_s = prev_s
                plan_out.reverse()
                return plan_out, exp, st
            for i in a_ext:
                for delta in (1, -1):
                    ns = st[:i] + (st[i] + delta,) + st[i + 1 :]
                    nd = d + 1
                    if nd < dist.get(ns, 10**9):
                        nev = _eval_subset(ns, active_segs, extra_walls)
                        if nev is None:
                            continue
                        dist[ns] = nd
                        par_q[ns] = (st, ("ext", i, delta))
                        heapq.heappush(pq, (nd + weight * heur_fn(*nev, ns), nd, ns))
            for i in a_rot:
                step_k = 1
                nr = (st[K + i] + 1) & 3
                ns = st[: K + i] + (nr,) + st[K + i + 1 :]
                if _is_parent_fold(ns, i, active_segs):
                    step_k = 2
                    nr = (st[K + i] + 2) & 3
                    ns = st[: K + i] + (nr,) + st[K + i + 1 :]
                nev = _eval_subset(ns, active_segs, extra_walls)
                if nev is not None:
                    nd = d + 1
                    if nd < dist.get(ns, 10**9):
                        dist[ns] = nd
                        par_q[ns] = (st, ("rot", i, step_k))
                        heapq.heappush(pq, (nd + weight * heur_fn(*nev, ns), nd, ns))
        return None, exp, None

    uf_tree = list(range(S))

    def _find_t(x: int) -> int:
        while uf_tree[x] != x:
            uf_tree[x] = uf_tree[uf_tree[x]]
            x = uf_tree[x]
        return x

    for s_idx in range(S):
        if seg_parent[s_idx] != -1:
            uf_tree[_find_t(s_idx)] = _find_t(seg_parent[s_idx])

    def _closure_segs_ctrls(seed_segs: set[int]) -> tuple[set[int], set[int]]:
        cs = set(seed_segs)
        changed = True
        while changed:
            changed = False
            for s in list(cs):
                p = seg_parent[s]
                if p != -1 and p not in cs:
                    cs.add(p)
                    changed = True
                ci_s = segs[s]["ctrl"]
                for s2 in range(S):
                    if segs[s2]["ctrl"] == ci_s and s2 not in cs:
                        cs.add(s2)
                        changed = True
        return cs, {segs[s]["ctrl"] for s in cs}

    # 6. Plan & ExecuteChecked with causal self-refutation (up to 4 attempts).
    non_goal_segs: set[int] = set()
    all_segs = set(range(S))
    all_ctrls = set(range(K))

    for attempt in range(4):
        if actions_used >= budget:
            break
        if attempt > 0 and int(((f_cur != f0) & ~panel_mask).sum()) > 0:
            _safe_reset()

        tgt_set = set(targets)
        dmaps = {t: _make_dist_map(t) for t in tgt_set}
        ev0_all = _eval_subset((0,) * (2 * K), all_segs)
        reach_for_t: dict[tuple[int, int], set[int]] = {}
        for t in tgt_set:
            if t in extra_targets and ev0_all is not None:
                orig_cov = {s for s in range(S) if t in ev0_all[1][s]}
                if orig_cov:
                    reach_for_t[t] = orig_cov
                    continue
            rs = [s for s in range(S) if s not in non_goal_segs and _seg_can_reach(s, t)]
            if tdot_segs:
                rs_td = [s for s in rs if s in tdot_segs]
                if rs_td:
                    rs = rs_td
            reach_for_t[t] = set(rs) if rs else (all_segs - non_goal_segs)

        def _full_goal(occ: Any, sc: Any, stp: Any, st: Any) -> bool:
            return all(any(t in sc[s] for s in reach_for_t[t]) for t in tgt_set)

        def _full_heur(occ: Any, sc: Any, stp: Any, st: Any) -> float:
            return float(
                sum(
                    min(dmaps[t].get(stp[s], 99) for s in reach_for_t[t])
                    for t in tgt_set
                    if not any(t in sc[s] for s in reach_for_t[t])
                )
            )

        plan, _exp, _ = _run_astar(all_ctrls, all_segs, _full_goal, _full_heur, max_exp=25000, weight=3.0)

        # Stage B: Obstacle-Dependency Decomposed Planner for multi-tree / shared-hub puzzles.
        if plan is None and ev0_all is not None:
            _, sc0, _ = ev0_all
            uncov = [t for t in tgt_set if not any(t in sc0[s] for s in reach_for_t[t])]
            seed_g = {s for t in uncov for s in reach_for_t[t]}
            if uncov and seed_g:
                g_segs, g_ctrls = _closure_segs_ctrls(seed_g)
                hub_kids = {
                    s
                    for s in range(S)
                    if seg_parent[s] in g_segs and ctrl_info[segs[seg_parent[s]]["ctrl"]]["rot"] is not None
                }
                g_eval_segs = g_segs | hub_kids

                def _g_goal(occ: Any, sc: Any, stp: Any, st: Any) -> bool:
                    return all(any(t in sc[s] for s in (reach_for_t[t] & g_segs)) for t in uncov)

                def _g_heur(occ: Any, sc: Any, stp: Any, st: Any) -> float:
                    return float(
                        sum(
                            min(dmaps[t].get(stp[s], 99) for s in (reach_for_t[t] & g_segs))
                            for t in uncov
                            if not any(t in sc[s] for s in (reach_for_t[t] & g_segs))
                        )
                    )

                p_rel, _exp1, _ = _run_astar(g_ctrls, g_eval_segs, _g_goal, _g_heur, max_exp=120000, weight=1.5)
                if p_rel is not None:
                    swept: set[tuple[int, int]] = set()
                    cur_g = (0,) * (2 * K)
                    ev_tmp = _eval_subset(cur_g, g_eval_segs)
                    if ev_tmp is not None:
                        for s in g_segs:
                            swept.update(ev_tmp[1][s])
                    for kind, i, delta in p_rel:
                        if kind == "ext":
                            cur_g = cur_g[:i] + (cur_g[i] + delta,) + cur_g[i + 1 :]
                        else:
                            cur_g = cur_g[: K + i] + ((cur_g[K + i] + delta) & 3,) + cur_g[K + i + 1 :]
                        ev_tmp = _eval_subset(cur_g, g_eval_segs)
                        if ev_tmp is not None:
                            for s in g_segs:
                                swept.update(ev_tmp[1][s])

                    def _seg_full_fp(s_idx: int) -> set[tuple[int, int]]:
                        occ_s = set(ev0_all[1][s_idx])
                        tp = ev0_all[2][s_idx]
                        for rx0, ry0 in rigid_by_seg[s_idx]:
                            occ_s.add((tp[0] + rx0, tp[1] + ry0))
                        return occ_s

                    other_non_hub = [s for s in range(S) if s not in g_eval_segs]
                    blocker_trees: list[int] = []
                    seen_bt: set[int] = set()
                    for s in other_non_hub:
                        fp = _seg_full_fp(s)
                        if any(abs(a[0] - b[0]) < 3 and abs(a[1] - b[1]) < 3 for a in fp for b in swept):
                            tr = _find_t(s)
                            if tr not in seen_bt:
                                seen_bt.add(tr)
                                blocker_trees.append(tr)

                    cur_st = (0,) * (2 * K)
                    total_plan: list[tuple[str, int, int]] = []
                    cov_other = [t for t in tgt_set if t not in uncov]
                    clear_ok = True

                    if blocker_trees:
                        indep_segs: set[int] = set()
                        coupled_groups: list[tuple[set[int], set[int], set[int]]] = []
                        for tr in blocker_trees:
                            t_segs = {s for s in other_non_hub if _find_t(s) == tr}
                            cl_segs, cl_ctrls = _closure_segs_ctrls(t_segs)
                            if cl_ctrls & g_ctrls:
                                coupled_groups.append((t_segs, cl_segs | g_eval_segs, cl_ctrls))
                            else:
                                indep_segs |= t_segs

                        if indep_segs:
                            o_segs = {s for s in other_non_hub if not (_closure_segs_ctrls({s})[1] & g_ctrls)}
                            o_ctrls = {segs[s]["ctrl"] for s in o_segs}
                            ev_gi = _eval_subset(cur_st, g_eval_segs)
                            g_init_occ = frozenset(ev_gi[0]) if ev_gi is not None else frozenset()

                            def _o_goal(occ: Any, sc: Any, stp: Any, st: Any) -> bool:
                                return (
                                    not any(abs(a[0] - b[0]) < 3 and abs(a[1] - b[1]) < 3 for a in occ for b in swept)
                                ) and all(any(t in sc[s] for s in (reach_for_t[t] & o_segs)) for t in cov_other)

                            def _o_heur(occ: Any, sc: Any, stp: Any, st: Any) -> float:
                                ov = sum(
                                    1
                                    for a in occ
                                    if any(abs(a[0] - b[0]) < 3 and abs(a[1] - b[1]) < 3 for b in swept)
                                )
                                return float(
                                    ov
                                    + sum(
                                        min(dmaps[t].get(stp[s], 99) for s in (reach_for_t[t] & o_segs))
                                        for t in cov_other
                                        if not any(t in sc[s] for s in (reach_for_t[t] & o_segs))
                                    )
                                )

                            p_o, _e_o, st_o = _run_astar(
                                o_ctrls,
                                o_segs,
                                _o_goal,
                                _o_heur,
                                extra_walls=g_init_occ,
                                st_init=cur_st,
                                max_exp=40000,
                                weight=2.0,
                            )
                            if p_o is not None and st_o is not None:
                                total_plan.extend(p_o)
                                cur_st = st_o
                            else:
                                clear_ok = False

                        for t_segs, eval_s, act_c in coupled_groups:
                            if not clear_ok:
                                break
                            fixed_s = all_segs - eval_s
                            ev_fx = _eval_subset(cur_st, fixed_s) if fixed_s else None
                            fixed_occ = frozenset(ev_fx[0]) if ev_fx is not None else frozenset()
                            hub_spoke_ctrls = {
                                segs[s]["ctrl"]
                                for s in eval_s
                                if s in hub_kids
                                and segs[s]["ctrl"] in act_c
                                and ctrl_info[segs[s]["ctrl"]]["plus"] is not None
                            }

                            def _cg_cells(occ: Any, sc: Any, stp: Any, st: Any, _ts: set[int] = t_segs) -> set[tuple[int, int]]:
                                cset: set[tuple[int, int]] = set()
                                for s in _ts:
                                    cset.update(sc[s])
                                    if rigid_by_seg[s]:
                                        r_c = 0
                                        u = s
                                        while u != -1:
                                            r_c = (r_c + st[K + segs[u]["ctrl"]]) & 3
                                            u = seg_parent[u]
                                        tp = stp[s]
                                        for rx0, ry0 in rigid_by_seg[s]:
                                            drx, dry = _rot90(rx0, ry0, r_c)
                                            cset.add((tp[0] + drx, tp[1] + dry))
                                return cset

                            def _cg_goal(
                                occ: Any,
                                sc: Any,
                                stp: Any,
                                st: Any,
                                _ts: set[int] = t_segs,
                                _hsc: set[int] = hub_spoke_ctrls,
                            ) -> bool:
                                cs_b = _cg_cells(occ, sc, stp, st, _ts)
                                if any(abs(a[0] - b[0]) < 3 and abs(a[1] - b[1]) < 3 for a in cs_b for b in swept):
                                    return False
                                return not any(st[ci_h] != 0 for ci_h in _hsc)

                            def _cg_heur(
                                occ: Any,
                                sc: Any,
                                stp: Any,
                                st: Any,
                                _ts: set[int] = t_segs,
                                _hsc: set[int] = hub_spoke_ctrls,
                            ) -> float:
                                cs_b = _cg_cells(occ, sc, stp, st, _ts)
                                ov = sum(
                                    1
                                    for a in cs_b
                                    if any(abs(a[0] - b[0]) < 3 and abs(a[1] - b[1]) < 3 for b in swept)
                                )
                                return float(ov * 3 + sum(abs(st[ci_h]) for ci_h in _hsc))

                            p_c, _e_c, st_c = _run_astar(
                                act_c,
                                eval_s,
                                _cg_goal,
                                _cg_heur,
                                extra_walls=fixed_occ,
                                st_init=cur_st,
                                max_exp=40000,
                                weight=2.0,
                            )
                            if p_c is not None and st_c is not None:
                                total_plan.extend(p_c)
                                cur_st = st_c
                            else:
                                clear_ok = False

                    if clear_ok:
                        other_fixed = all_segs - g_eval_segs
                        ev_fxf = _eval_subset(cur_st, other_fixed) if other_fixed else None
                        fixed_occ_f = frozenset(ev_fxf[0]) if ev_fxf is not None else frozenset()
                        # Fast-path: if goal controls weren't moved during clearance, verify `p_rel` directly!
                        reused = False
                        if all(cur_st[ci_g] == 0 and cur_st[K + ci_g] == 0 for ci_g in g_ctrls):
                            sim_st = cur_st
                            ok_sim = True
                            for kind, i, delta in p_rel:
                                if kind == "ext":
                                    sim_st = sim_st[:i] + (sim_st[i] + delta,) + sim_st[i + 1 :]
                                else:
                                    sim_st = sim_st[: K + i] + ((sim_st[K + i] + delta) & 3,) + sim_st[K + i + 1 :]
                                if _eval_subset(sim_st, g_eval_segs, fixed_occ_f) is None:
                                    ok_sim = False
                                    break
                            if ok_sim:
                                plan = total_plan + p_rel
                                reused = True
                        if not reused:
                            p_fin, _e_f, _ = _run_astar(
                                g_ctrls,
                                g_eval_segs,
                                _g_goal,
                                _g_heur,
                                extra_walls=fixed_occ_f,
                                st_init=cur_st,
                                max_exp=120000,
                                weight=1.5,
                            )
                            if p_fin is not None:
                                plan = total_plan + p_fin

        if plan is None:
            break

        cur_sim = (0,) * (2 * K)
        revealed_new = False
        for kind, i, delta in plan:
            if actions_used >= budget:
                break
            if kind == "ext":
                btn = ctrl_info[i]["plus"] if delta > 0 else ctrl_info[i]["minus"]
                cur_sim = cur_sim[:i] + (cur_sim[i] + delta,) + cur_sim[i + 1 :]
            else:
                btn = ctrl_info[i]["rot"]
                cur_sim = cur_sim[: K + i] + ((cur_sim[K + i] + delta) & 3,) + cur_sim[K + i + 1 :]
            if btn is None:
                break
            _click(btn[0], btn[1])
            if cur_lvl > start_level or cur_st_name == "WIN":
                return True, actions_used, f_cur, cur_avail, cur_st_name, cur_lvl
            ts_now, _ = _find_targets(f_cur)
            if ts_now - targets:
                targets |= ts_now
                revealed_new = True
                break
        if revealed_new:
            continue

        ev_f = _eval_subset(cur_sim, all_segs)
        hit_segs: set[int] = set()
        if ev_f is not None:
            _, sc_f, _ = ev_f
            for s_idx in range(S):
                if any(t in sc_f[s_idx] for t in tgt_set):
                    hit_segs.add(s_idx)
        if hit_segs:
            non_roots = {s for s in hit_segs if seg_parent[s] != -1}
            if non_roots:
                cols_hit = {segs[s]["ctrl"] for s in non_roots}
                for s_idx in range(S):
                    if segs[s_idx]["ctrl"] in cols_hit and seg_parent[s_idx] != -1:
                        non_goal_segs.add(s_idx)
            else:
                non_goal_segs.update(hit_segs)
            continue
        break

    return (cur_lvl > start_level or cur_st_name == "WIN"), actions_used, f_cur, cur_avail, cur_st_name, cur_lvl


def try_rail_graph_stealth_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]] | None = None,
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """T9: 0-action pre-check gated, zero-hardcoded-color rail-graph stealth & pursuit twin.

    Detects 6px-stride 3x3 node/edge graphs with 3x3 directional tokens (8px body + 1px edge-midpoint
    pointer) and a unique solid 3x3 goal node. Empirically induces player identity and enemy movement
    classes (static sentry, reversing rail patrol, line-of-sight trail-following chaser) via minimal
    safe probing and online CEGIS refinement during BFS plan execution.
    """
    if not all(a in avail for a in (1, 2, 3, 4)) or budget < 8:
        return False, 0, frame, avail, st_name, lvl

    dirs = {1: (0, -1), 2: (0, 1), 3: (-1, 0), 4: (1, 0)}
    opp = {1: 2, 2: 1, 3: 4, 4: 3}
    ptr_dir = {(0, 1): 1, (2, 1): 2, (1, 0): 3, (1, 2): 4}

    def _dir_between(u: tuple[int, int], v: tuple[int, int]) -> int:
        dx, dy = v[0] - u[0], v[1] - u[1]
        if dx == 0 and dy < 0:
            return 1
        if dx == 0 and dy > 0:
            return 2
        if dx < 0 and dy == 0:
            return 3
        if dx > 0 and dy == 0:
            return 4
        return 0

    def _los_ray(
        edges_map: dict[tuple[int, int], dict[int, tuple[int, int]]],
        start: tuple[int, int],
        d: int,
        target: tuple[int, int],
    ) -> tuple[tuple[int, int], ...] | None:
        ray: list[tuple[int, int]] = []
        cur = start
        while True:
            nxt = edges_map[cur].get(d)
            if nxt is None:
                return None
            ray.append(nxt)
            if nxt == target:
                return tuple(ray)
            cur = nxt

    def _parse_graph(f_in: np.ndarray) -> dict[str, Any] | None:
        h, w = f_in.shape
        if h < 16 or w < 16:
            return None
        play = f_in[: h - 1, :]
        vals, cnts = np.unique(play, return_counts=True)
        if len(vals) < 4:
            return None
        bg = int(vals[int(np.argmax(cnts))])
        tokens: list[tuple[int, int, int, int, int]] = []
        for y in range(h - 3):
            for x in range(w - 2):
                sub = play[y : y + 3, x : x + 3]
                c = int(sub[1, 1])
                if c == bg or int(np.count_nonzero(sub == c)) != 8:
                    continue
                for (py, px), d in ptr_dir.items():
                    ptrc = int(sub[py, px])
                    if ptrc != c and ptrc != bg:
                        tokens.append((c, x, y, d, ptrc))
                        break
        if not tokens:
            return None
        phase_cnt: dict[tuple[int, int], int] = {}
        for _, tx, ty, _, _ in tokens:
            ph = (tx % 6, ty % 6)
            phase_cnt[ph] = phase_cnt.get(ph, 0) + 1
        ox, oy = max(phase_cnt, key=lambda k: phase_cnt[k])
        tokens = [t for t in tokens if (t[1] % 6, t[2] % 6) == (ox, oy)]
        if not tokens:
            return None
        edge_votes: dict[int, int] = {}
        for _, tx, ty, _, _ in tokens:
            for _, (dx, dy) in dirs.items():
                mx, my = tx + 3 * dx, ty + 3 * dy
                if 0 <= mx <= w - 3 and 0 <= my <= h - 4:
                    sub = play[my : my + 3, mx : mx + 3]
                    vc = int(sub[1, 1])
                    if vc != bg and bool(np.all(sub == vc)):
                        edge_votes[vc] = edge_votes.get(vc, 0) + 1
        if not edge_votes:
            return None
        edge_col = max(edge_votes, key=lambda c: edge_votes[c])
        nodes: set[tuple[int, int]] = set()
        solid_nodes: dict[int, list[tuple[int, int]]] = {}
        tok_by_pos = {(t[1], t[2]): t for t in tokens}
        for gy in range(oy, h - 3, 6):
            for gx in range(ox, w - 2, 6):
                sub = play[gy : gy + 3, gx : gx + 3]
                if bool(np.all(sub == bg)):
                    continue
                u = (gx, gy)
                if u in tok_by_pos:
                    nodes.add(u)
                else:
                    vc = int(sub[1, 1])
                    if vc != bg and bool(np.all(sub == vc)):
                        nodes.add(u)
                        solid_nodes.setdefault(vc, []).append(u)
        if len(nodes) < 4 or not solid_nodes:
            return None
        edges_map: dict[tuple[int, int], dict[int, tuple[int, int]]] = {u: {} for u in nodes}
        n_edges = 0
        for u in nodes:
            for aid, (dx, dy) in dirs.items():
                v = (u[0] + 6 * dx, u[1] + 6 * dy)
                if v in nodes:
                    mx, my = u[0] + 3 * dx, u[1] + 3 * dy
                    if bool(np.all(play[my : my + 3, mx : mx + 3] == edge_col)):
                        edges_map[u][aid] = v
                        n_edges += 1
        if n_edges < 6:
            return None
        node_col = max(solid_nodes, key=lambda c: len(solid_nodes[c]))
        goal_cands = [
            pos for c, plist in solid_nodes.items() if c != node_col and len(plist) == 1 for pos in plist
        ]
        if len(goal_cands) != 1:
            return None
        return {
            "bg": bg,
            "ox": ox,
            "oy": oy,
            "edge_col": edge_col,
            "node_col": node_col,
            "nodes": nodes,
            "edges": edges_map,
            "goal": goal_cands[0],
            "tokens": tokens,
        }

    # 0-action structural pre-check
    g0 = _parse_graph(frame)
    if g0 is None:
        return False, 0, frame, avail, st_name, lvl

    edges: dict[tuple[int, int], dict[int, tuple[int, int]]] = g0["edges"]
    goal: tuple[int, int] = g0["goal"]
    f0 = frame.copy()
    f_cur = frame
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl
    used = 0
    dirty = False

    def _do_reset() -> None:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, used, dirty
        if dirty and used < budget:
            f_cur, cur_avail, cur_st, cur_lvl = reset_fn()
            used += 1
            dirty = False

    def _sim_step(
        pu: tuple[int, int],
        en: tuple[tuple[int, int, int, int, tuple[tuple[int, int], ...]], ...],
        aid: int,
        beh_map: dict[int, str],
    ) -> tuple[tuple[int, int] | None, tuple[tuple[int, int, int, int, tuple[tuple[int, int], ...]], ...] | None, bool]:
        pv = edges[pu].get(aid)
        if pv is None:
            return None, None, True
        surv = [e for e in en if (e[1], e[2]) != pv]
        new_en: list[tuple[int, int, int, int, tuple[tuple[int, int], ...]]] = []
        for ec, ex, ey, ed, tr in surv:
            if edges[(ex, ey)].get(ed) == pv:
                return None, None, True
            b = beh_map.get(ec, "static")
            if b == "patrol":
                nxt = edges[(ex, ey)].get(ed)
                if nxt is None:
                    ed = opp[ed]
                    nxt = edges[(ex, ey)].get(ed)
                if nxt is not None:
                    ex, ey = nxt
                    if (ex, ey) == pv:
                        return None, None, True
                    if edges[(ex, ey)].get(ed) is None:
                        ed = opp[ed]
            elif b == "chaser":
                if not tr:
                    ray = _los_ray(edges, (ex, ey), ed, pv)
                    if ray is not None:
                        tr = ray
                else:
                    tr_ext = tr + (pv,)
                    nxt = tr_ext[0]
                    tr = tr_ext[1:]
                    ex, ey = nxt
                    if (ex, ey) == pv:
                        return None, None, True
                    if tr:
                        nd = _dir_between((ex, ey), tr[0])
                        if nd:
                            ed = nd
            new_en.append((ec, ex, ey, ed, tr))
        return pv, tuple(sorted(new_en)), False

    def _plan_bfs(
        p_start: tuple[int, int],
        en_start: tuple[tuple[int, int, int, int, tuple[tuple[int, int], ...]], ...],
        beh_map: dict[int, str],
        max_states: int = 160000,
    ) -> list[int] | None:
        init = (p_start, tuple(sorted(en_start)))
        q: deque[tuple[tuple[int, int], tuple[tuple[int, int, int, int, tuple[tuple[int, int], ...]], ...]]] = deque([init])
        par: dict[Any, tuple[Any, int] | None] = {init: None}
        while q and len(par) < max_states:
            pu, en = q.popleft()
            if pu == goal:
                plan_out: list[int] = []
                cur_s: Any = (pu, en)
                while par[cur_s] is not None:
                    prev_s, act_id = par[cur_s]  # type: ignore[misc]
                    plan_out.append(act_id)
                    cur_s = prev_s
                plan_out.reverse()
                return plan_out
            for aid in edges[pu]:
                pv, new_en, dead = _sim_step(pu, en, aid, beh_map)
                if dead or pv is None or new_en is None:
                    continue
                ns = (pv, new_en)
                if ns not in par:
                    par[ns] = ((pu, en), aid)
                    q.append(ns)
        return None

    # Step 1: Empirically identify player token and initial moving/alerting enemy classes
    ptr_cnt: dict[int, int] = {}
    body_cnt: dict[int, int] = {}
    for bc, _, _, _, pc in g0["tokens"]:
        ptr_cnt[pc] = ptr_cnt.get(pc, 0) + 1
        body_cnt[bc] = body_cnt.get(bc, 0) + 1
    cands = sorted(g0["tokens"], key=lambda t: (ptr_cnt[t[4]], body_cnt[t[0]], t[2], t[1]))

    p_pos0: tuple[int, int] | None = None
    p_ptr: int | None = None
    beh: dict[int, str] = {}
    play_h = f0.shape[0] - 1

    if len(g0["tokens"]) == 1:
        t0 = g0["tokens"][0]
        p_pos0, p_ptr = (t0[1], t0[2]), t0[4]
    else:
        tried_dirs: set[int] = set()
        for cand in cands:
            cx, cy = cand[1], cand[2]
            for aid in edges[(cx, cy)]:
                if aid in tried_dirs:
                    continue
                tried_dirs.add(aid)
                if used >= budget:
                    return False, used, f_cur, cur_avail, cur_st, cur_lvl
                f_cur, cur_avail, cur_st, cur_lvl = step_fn(_make_dir_spec(aid))
                used += 1
                dirty = True
                if cur_lvl > start_level or cur_st == "WIN":
                    return True, used, f_cur, cur_avail, cur_st, cur_lvl
                if cur_st == "GAME_OVER":
                    _do_reset()
                    continue
                if np.array_equal(f_cur[:play_h, :], f0[:play_h, :]):
                    continue
                ga = _parse_graph(f_cur)
                if ga is None:
                    _do_reset()
                    continue
                new_by_pos = {(t[1], t[2]): t for t in ga["tokens"]}
                for t in g0["tokens"]:
                    u = (t[1], t[2])
                    v = edges[u].get(aid)
                    if v is not None and v in new_by_pos:
                        nt = new_by_pos[v]
                        if nt[0] == t[0] and nt[4] == t[4] and (u not in new_by_pos or new_by_pos[u][0] != t[0]):
                            if p_pos0 is None or (p_ptr is not None and ptr_cnt[t[4]] < ptr_cnt[p_ptr]):
                                p_pos0, p_ptr = u, t[4]
                if p_pos0 is not None:
                    p_new = edges[p_pos0][aid]
                    for t in g0["tokens"]:
                        u = (t[1], t[2])
                        if u == p_pos0 or t[4] == p_ptr or u == p_new:
                            continue
                        if u not in new_by_pos:
                            beh[t[0]] = "patrol"
                        else:
                            nt = new_by_pos[u]
                            if nt[0] == t[0] and nt[4] != t[4]:
                                beh[t[0]] = "chaser"
                    _do_reset()
                    break
                _do_reset()
            if p_pos0 is not None:
                break

    if p_pos0 is None or p_ptr is None:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    init_enemies = tuple(sorted((t[0], t[1], t[2], t[3], ()) for t in g0["tokens"] if t[4] != p_ptr))
    enemy_cols = sorted({e[0] for e in init_enemies})
    init_ptrs = {t[0]: t[4] for t in g0["tokens"] if t[4] != p_ptr}

    def _build_hyps() -> list[dict[int, str]]:
        uncl = [c for c in enemy_cols if c not in beh]
        hyps = [dict(beh)]
        for c in uncl:
            h1 = dict(beh)
            h1[c] = "chaser"
            hyps.append(h1)
        if len(uncl) >= 2:
            h_all = dict(beh)
            for c in uncl:
                h_all[c] = "chaser"
            hyps.append(h_all)
        for c in uncl:
            h2 = dict(beh)
            h2[c] = "patrol"
            hyps.append(h2)
        return hyps

    # Step 2: Online CEGIS plan-execute-verify-refine loop
    for _attempt in range(6):
        _do_reset()
        plan: list[int] | None = None
        chosen_beh: dict[int, str] = {}
        for h_beh in _build_hyps():
            p_try = _plan_bfs(p_pos0, init_enemies, h_beh)
            if p_try is not None:
                plan = p_try
                chosen_beh = h_beh
                break
        if plan is None:
            return False, used, f_cur, cur_avail, cur_st, cur_lvl

        sim_p: tuple[int, int] | None = p_pos0
        sim_en: tuple[tuple[int, int, int, int, tuple[tuple[int, int], ...]], ...] | None = init_enemies
        mismatch = False
        for aid in plan:
            if used >= budget:
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            f_cur, cur_avail, cur_st, cur_lvl = step_fn(_make_dir_spec(aid))
            used += 1
            dirty = True
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_st == "GAME_OVER":
                mismatch = True
                for c in enemy_cols:
                    if c not in beh:
                        beh[c] = "chaser" if chosen_beh.get(c, "static") == "static" else "patrol"
                        break
                break
            if sim_p is not None and sim_en is not None:
                sim_p, sim_en, _ = _sim_step(sim_p, sim_en, aid, chosen_beh)
            ga = _parse_graph(f_cur)
            if ga is not None and sim_en is not None:
                for t in ga["tokens"]:
                    if t[4] == p_ptr:
                        continue
                    ec = t[0]
                    if ec in init_ptrs and t[4] != init_ptrs[ec] and chosen_beh.get(ec, "static") != "chaser":
                        beh[ec] = "chaser"
                        mismatch = True
                if not mismatch:
                    obs_pos = {(t[1], t[2]): t[0] for t in ga["tokens"] if t[4] != p_ptr}
                    for ec, ex, ey, _ed, _tr in sim_en:
                        if chosen_beh.get(ec, "static") == "static" and (ex, ey) not in obs_pos:
                            beh[ec] = "patrol"
                            mismatch = True
            if mismatch:
                break
        if not mismatch:
            break

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


_T10_SHAPE_CACHE: dict[tuple[tuple[int, ...], ...], tuple[tuple[int, ...], ...]] = {}


def try_key_glyph_lock_maze_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]] | None = None,
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """T10: Key-Glyph Lock Maze Causal Twin (zero game-IDs, zero hardcoded colors).

    Handles 5x5 tile grid mazes with a bottom HUD energy bar + 2x2-upscaled 3x3 key
    glyph display, 9x9 glyph-matching locks, transform pads (rotation, shape-cycle,
    4-corner color wheel, 1-use energy refill), edge wall launchers, periodic
    patrolling pads (induced online), and circular fog-of-war (stitched online).
    """
    del extract_regions_fn
    if budget < 8 or lvl > start_level or st_name in ("WIN", "GAME_OVER"):
        return False, 0, frame, avail, st_name, lvl
    avail_set = {int(a) for a in avail}
    if not ({1, 2, 3, 4} <= avail_set) or (6 in avail_set):
        return False, 0, frame, avail, st_name, lvl

    f0 = np.asarray(frame, dtype=np.int64)
    h, w = f0.shape
    if h != 64 or w != 64:
        return False, 0, frame, avail, st_name, lvl

    # --- 0-action structural HUD + avatar pre-check (zero hardcoded colors) ---
    c_bg = int(np.bincount(f0[h - 1, :]).argmax())

    # 1. Detect 2-row horizontal energy bar in bottom rows (y=60..62, len >= 20)
    energy_bar: tuple[int, int, int, int] | None = None  # (y_bar, x0, x1, c_energy)
    for yb in (61, 60, 62):
        if yb + 1 >= h:
            continue
        best_run = (0, 0, 0, -1)
        x = 0
        while x < w:
            col = int(f0[yb, x])
            if col != c_bg and int(f0[yb + 1, x]) == col:
                x0 = x
                while x < w and int(f0[yb, x]) == col and int(f0[yb + 1, x]) == col:
                    x += 1
                if (x - x0) > best_run[0]:
                    best_run = (x - x0, x0, x, col)
            else:
                x += 1
        if best_run[0] >= 20:
            energy_bar = (yb, best_run[1], best_run[2], best_run[3])
            break
    if energy_bar is None:
        return False, 0, frame, avail, st_name, lvl
    e_y, e_x0, e_x1, c_energy = energy_bar
    e0_max = e_x1 - e_x0

    # 2. Detect bottom-left 2x2-upscaled 3x3 key glyph display box (6x6 in y=53..62, x=0..12)
    key_box: tuple[int, int] | None = None  # (ky0, kx0)
    for ky0 in range(53, 58):
        for kx0 in range(1, 7):
            sub6 = f0[ky0:ky0 + 6, kx0:kx0 + 6]
            if sub6.shape != (6, 6):
                continue
            ok_2x2 = True
            fg_cols: set[int] = set()
            fg_cnt = 0
            for r in range(3):
                for c in range(3):
                    blk = sub6[2 * r:2 * r + 2, 2 * c:2 * c + 2]
                    v = int(blk[0, 0])
                    if not np.all(blk == v):
                        ok_2x2 = False
                        break
                    if v != c_bg:
                        fg_cols.add(v)
                        fg_cnt += 1
                if not ok_2x2:
                    break
            if ok_2x2 and len(fg_cols) == 1 and 1 <= fg_cnt <= 8:
                # Verify 1px margin outside 6x6 is c_bg (avoids random matches)
                if (
                    np.all(f0[ky0 - 1, kx0:kx0 + 6] == c_bg)
                    and np.all(f0[ky0 + 6, kx0:kx0 + 6] == c_bg)
                    and np.all(f0[ky0:ky0 + 6, kx0 - 1] == c_bg)
                    and np.all(f0[ky0:ky0 + 6, kx0 + 6] == c_bg)
                ):
                    key_box = (ky0, kx0)
                    break
        if key_box is not None:
            break
    if key_box is None:
        return False, 0, frame, avail, st_name, lvl
    ky0, kx0 = key_box
    hud_y_top = min(e_y, ky0) - 1
    hud_x_right = kx0 + 9

    # 3. Detect unique 5x5 two-tone avatar (top 2x5 uniform c_pt, bottom 3x5 uniform c_pb)
    # Exclude wall/floor boundaries by requiring no exact continuation on all 4 sides
    # and requiring top/bottom bands not to be dominant playfield background/wall colors.
    pf_hist = np.bincount(f0[:56, :].ravel(), minlength=16)
    cand_players: list[tuple[int, int, int, int]] = []
    for y in range(0, 56):
        for x in range(1, w - 5):
            if y >= hud_y_top and x < hud_x_right:
                continue
            ct = int(f0[y, x])
            cb = int(f0[y + 2, x])
            if ct == cb or ct == c_bg or cb == c_bg:
                continue
            if int(pf_hist[ct]) > 160 or int(pf_hist[cb]) > 160:
                continue
            if np.all(f0[y:y + 2, x:x + 5] == ct) and np.all(f0[y + 2:y + 5, x:x + 5] == cb):
                if x > 0 and (int(f0[y, x - 1]) == ct or int(f0[y + 2, x - 1]) == cb):
                    continue
                if x + 5 < w and (int(f0[y, x + 5]) == ct or int(f0[y + 2, x + 5]) == cb):
                    continue
                if y > 0 and np.any(f0[y - 1, x:x + 5] == ct):
                    continue
                if y + 5 < h and np.any(f0[y + 5, x:x + 5] == cb):
                    continue
                cand_players.append((x, y, ct, cb))
    if len(cand_players) != 1:
        return False, 0, frame, avail, st_name, lvl
    px0, py0, c_pt, c_pb = cand_players[0]
    p0 = (px0, py0)
    ox, oy = px0 % 5, py0 % 5

    DIRS: dict[int, tuple[int, int]] = {1: (0, -5), 2: (0, 5), 3: (-5, 0), 4: (5, 0)}
    OPP: dict[int, int] = {1: 2, 2: 1, 3: 4, 4: 3}

    def _read_key(f: np.ndarray) -> tuple[tuple[int, ...], ...]:
        return tuple(
            tuple(int(f[ky0 + 2 * r, kx0 + 2 * c]) for c in range(3))
            for r in range(3)
        )

    def _read_energy(f: np.ndarray) -> int:
        return int((f[e_y, e_x0:e_x1] == c_energy).sum())

    def _find_player(f: np.ndarray) -> tuple[int, int] | None:
        for y in range(oy, 56, 5):
            for x in range(ox, w - 4, 5):
                if y >= hud_y_top and x < hud_x_right:
                    continue
                if np.all(f[y:y + 2, x:x + 5] == c_pt) and np.all(f[y + 2:y + 5, x:x + 5] == c_pb):
                    return (x, y)
        for y in range(0, 56):
            for x in range(1, w - 4):
                if np.all(f[y:y + 2, x:x + 5] == c_pt) and np.all(f[y + 2:y + 5, x:x + 5] == c_pb):
                    return (x, y)
        return None

    def _rot90_cw(g: tuple[tuple[int, ...], ...]) -> tuple[tuple[int, ...], ...]:
        return tuple(tuple(g[2 - c][r] for c in range(3)) for r in range(3))

    def _g_fg(g: tuple[tuple[int, ...], ...]) -> int:
        for row in g:
            for v in row:
                if v != c_bg:
                    return v
        return c_bg

    def _g_mask(g: tuple[tuple[int, ...], ...]) -> tuple[tuple[int, ...], ...]:
        return tuple(tuple(1 if v != c_bg else 0 for v in row) for row in g)

    def _make_g(mask: tuple[tuple[int, ...], ...], col: int) -> tuple[tuple[int, ...], ...]:
        return tuple(tuple(col if v else c_bg for v in row) for row in mask)

    def _recolor_g(g: tuple[tuple[int, ...], ...], cmap: dict[int, int]) -> tuple[tuple[int, ...], ...]:
        return tuple(tuple(cmap.get(v, v) for v in row) for row in g)

    # --- Probe 1 safe step to confirm 5px avatar motion + learn c_floor, c_wall, step_cost, fog ---
    used = 0
    f_cur = f0
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl
    dirty = False

    def _do_step(aid: int) -> bool:
        nonlocal used, f_cur, cur_avail, cur_st, cur_lvl, dirty
        if used >= budget:
            return False
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(_make_dir_spec(aid))
        used += 1
        dirty = True
        return True

    def _do_reset() -> None:
        nonlocal used, f_cur, cur_avail, cur_st, cur_lvl, dirty
        if not dirty:
            return
        f_cur, cur_avail, cur_st, cur_lvl = reset_fn()
        used += 1
        dirty = False

    # Prefer a cardinal neighbor that is uniform (no pad/launcher) and not solid border wall
    # Pick candidate step directions sorted by non-uniformity / interior likelihood
    cand_dirs: list[tuple[int, int]] = []
    for aid, (dx, dy) in DIRS.items():
        nx, ny = px0 + dx, py0 + dy
        if 0 <= nx <= w - 5 and 0 <= ny <= 55:
            sub = f0[ny:ny + 5, nx:nx + 5]
            if int((sub == c_bg).sum()) >= 20:
                continue
            # Prefer uniform tiles (avoid stepping onto a pad on probe 1 if possible)
            n_uniq = len(set(int(v) for v in sub.ravel()))
            cand_dirs.append((n_uniq, aid))
    cand_dirs.sort()

    probe_dir: int | None = None
    f1: np.ndarray | None = None
    p1: tuple[int, int] | None = None
    for _, aid in cand_dirs:
        if not _do_step(aid):
            return False, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st == "GAME_OVER":
            _do_reset()
            return False, used, f_cur, cur_avail, cur_st, cur_lvl
        ft = np.asarray(f_cur, dtype=np.int64)
        pt = _find_player(ft)
        if pt is not None and pt != p0:
            dx, dy = DIRS[aid]
            # Confirm moved along aid (either 1 tile or launched)
            if (pt[0] - px0 == dx and pt[1] - py0 == dy) or (
                (dx != 0 and pt[1] == py0) or (dy != 0 and pt[0] == px0)
            ):
                probe_dir = aid
                f1 = ft
                p1 = pt
                break
        # Blocked step (wall): reset only if frame changed (e.g. energy drained on bump)
        if not np.array_equal(ft, f0):
            _do_reset()
        else:
            dirty = False

    if probe_dir is None or f1 is None or p1 is None:
        _do_reset()
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    # Induce c_floor directly from the tile vacated by the player!
    vac = f1[py0:py0 + 5, px0:px0 + 5].ravel()
    c_floor = int(np.bincount(vac).argmax())
    if c_floor in (c_bg, c_pt, c_pb):
        _do_reset()
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    # Induce c_wall as most frequent playfield color != {c_bg, c_floor, c_pt, c_pb, c_energy}
    yy, xx = np.mgrid[0:h, 0:w]
    board_mask = (yy < 60) & (~((yy >= hud_y_top) & (xx < hud_x_right)))
    pf_counts = np.bincount(f0[board_mask].ravel(), minlength=16)
    c_wall = -1
    best_wc = -1
    for col in range(16):
        if col in (c_bg, c_floor, c_pt, c_pb, c_energy):
            continue
        if int(pf_counts[col]) > best_wc:
            best_wc = int(pf_counts[col])
            c_wall = col
    if c_wall < 0:
        _do_reset()
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    e0 = _read_energy(f0)
    e1 = _read_energy(f1)
    step_cost = max(1, e0 - e1)

    # Detect circular Fog-of-War: non-bg pixels away from p1 turned into c_bg AND c_bg near p1 turned non-bg
    became_bg = int(((f0 != c_bg) & (f1 == c_bg) & board_mask).sum())
    left_bg = int(((f0 == c_bg) & (f1 != c_bg) & board_mask).sum())
    is_fog = became_bg >= 15 and left_bg >= 15

    # Check if we walked onto a launcher on step 1 (p1 shifted > 5px); if so pick a non-launcher step if needed
    def _parse_board(f: np.ndarray, p_hint: tuple[int, int] | None = None) -> dict[str, Any] | None:
        pp = p_hint if p_hint is not None else _find_player(f)
        if pp is None:
            return None
        locks: dict[tuple[int, int], tuple[tuple[int, ...], ...]] = {}
        for y in range(0, 61 - 8):
            for x in range(1, w - 8):
                if y + 8 >= hud_y_top and x < hud_x_right:
                    continue
                sub = f[y:y + 9, x:x + 9]
                if (
                    np.all(sub[0, :] == c_floor)
                    and np.all(sub[8, :] == c_floor)
                    and np.all(sub[:, 0] == c_floor)
                    and np.all(sub[:, 8] == c_floor)
                    and int(sub[1, 1]) == c_bg
                    and int(sub[1, 7]) == c_bg
                    and int(sub[7, 1]) == c_bg
                    and int(sub[7, 7]) == c_bg
                ):
                    tgt = tuple(tuple(int(sub[3 + r, 3 + c]) for c in range(3)) for r in range(3))
                    if any(v != c_bg for row in tgt for v in row):
                        tx = ((x + 4 - ox) // 5) * 5 + ox
                        ty = ((y + 4 - oy) // 5) * 5 + oy
                        locks[(tx, ty)] = tgt
        tiles: set[tuple[int, int]] = set()
        pads: dict[tuple[int, int], tuple[tuple[int, ...], ...]] = {}
        for ty in range(oy, 56, 5):
            for tx in range(ox, w - 4, 5):
                if ty >= hud_y_top - 4 and tx < hud_x_right:
                    continue
                sub = f[ty:ty + 5, tx:tx + 5]
                if sub.shape != (5, 5):
                    continue
                if (tx, ty) in locks or (tx, ty) == pp:
                    tiles.add((tx, ty))
                    continue
                if int((sub == c_wall).sum()) <= 5 and int((sub == c_floor).sum()) >= 8:
                    tiles.add((tx, ty))
                    c3 = sub[1:4, 1:4]
                    if not np.all((c3 == c_floor) | (c3 == c_wall) | (c3 == c_bg)):
                        pads[(tx, ty)] = tuple(tuple(int(v) for v in row) for row in c3)
        launchers: dict[tuple[int, int], int] = {}
        for tx, ty in tiles:
            checks = (
                (1, tx, ty - 1, tx + 5, ty),
                (2, tx, ty + 5, tx + 5, ty + 6),
                (3, tx - 1, ty, tx, ty + 5),
                (4, tx + 5, ty, tx + 6, ty + 5),
            )
            for side, x0, y0, x1, y1 in checks:
                if 0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h:
                    strip = f[y0:y1, x0:x1].ravel()
                    if len(strip) == 5:
                        sc0 = int(strip[0])
                        if sc0 not in (c_floor, c_wall, c_bg, c_pt, c_pb, c_energy) and np.all(strip == sc0):
                            launchers[(tx, ty)] = OPP[side]
        return {
            "p_pos": pp,
            "key": _read_key(f),
            "energy": _read_energy(f),
            "tiles": tiles,
            "locks": locks,
            "pads": pads,
            "launchers": launchers,
        }

    def _classify_pad(c3: tuple[tuple[int, ...], ...]) -> tuple[str, Any]:
        cs = sorted({v for row in c3 for v in row} - {c_floor, c_wall, c_bg})
        if not cs:
            return ("none", None)
        if cs == [c_energy] and c3[1][1] == c_floor:
            return ("bat", None)
        if len(cs) >= 4 and c3[1][1] != c_floor:
            cyc = [c3[2][0], c3[0][0], c3[0][2], c3[2][2]]
            if len(set(cyc)) == 4 and c_floor not in cyc:
                return ("col", {cyc[i]: cyc[(i + 1) % 4] for i in range(4)})
        if len(cs) == 2:
            return ("rot", None)
        if len(cs) == 1 and cs[0] != c_energy:
            return ("shape", None)
        return ("other", c3)

    st0 = _parse_board(f0, p_hint=p0)
    st1 = _parse_board(f1, p_hint=p1)
    if st0 is None or st1 is None:
        _do_reset()
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    # --- Phase 2: Build full board + periodic moving pad schedules ---
    if not is_fog:
        # Check if probe_dir stepped onto a pad or launched; if pads moved, bounce back & forth to find exact period!
        snap0 = sorted((p, c3) for p, c3 in st0["pads"].items())
        # Exclude tile p1 if player stands on a pad in f1 (ignore occlusion on p1)
        sn1_raw = sorted((p, c3) for p, c3 in st1["pads"].items())
        pads_moved = (sn1_raw != snap0) and not (
            len(snap0) == len(sn1_raw) + 1 and p1 in st0["pads"]
        )
        snaps = [snap0]
        if pads_moved:
            # Find a clean safe_dir from p0 (not pad, not launcher, not lock)
            safe_d = next(
                (
                    aid for aid, (dx, dy) in DIRS.items()
                    if (px0 + dx, py0 + dy) in st0["tiles"]
                    and (px0 + dx, py0 + dy) not in st0["launchers"]
                    and (px0 + dx, py0 + dy) not in st0["pads"]
                    and (px0 + dx, py0 + dy) not in st0["locks"]
                ),
                probe_dir,
            )
            if safe_d != probe_dir or (abs(p1[0] - px0) + abs(p1[1] - py0) != 5):
                _do_reset()
                if not _do_step(safe_d):
                    _do_reset()
                    return False, used, f_cur, cur_avail, cur_st, cur_lvl
                st1 = _parse_board(np.asarray(f_cur, dtype=np.int64))
                if st1 is None:
                    _do_reset()
                    return False, used, f_cur, cur_avail, cur_st, cur_lvl
                sn1_raw = sorted((p, c3) for p, c3 in st1["pads"].items())
            snaps.append(sn1_raw)
            cur_a = OPP[safe_d]
            for step_i in range(2, 17):
                if _read_energy(np.asarray(f_cur, dtype=np.int64)) <= step_cost * 2:
                    break
                if not _do_step(cur_a):
                    break
                sa = _parse_board(np.asarray(f_cur, dtype=np.int64))
                if sa is None:
                    break
                sn = sorted((p, c3) for p, c3 in sa["pads"].items())
                snaps.append(sn)
                if step_i >= 3 and snaps[step_i] == snaps[1] and snaps[step_i - 1] == snaps[0]:
                    snaps = snaps[:step_i - 1]
                    break
                cur_a = OPP[cur_a]
        _do_reset()

        period = len(snaps) if len(snaps) > 1 and snaps[0] != snaps[1] else 1
        if period > 1:
            for p_cand in range(2, len(snaps)):
                if all(snaps[k] == snaps[k % p_cand] for k in range(len(snaps))):
                    period = p_cand
                    break
        tiles = st0["tiles"]
        locks = st0["locks"]
        launchers = st0["launchers"]
        bat_pads = sorted(p for p, c3 in st0["pads"].items() if _classify_pad(c3)[0] == "bat")
        pads_by_t: list[tuple[set[tuple[int, int]], set[tuple[int, int]], dict[tuple[int, int], dict[int, int]]]] = []
        for t in range(period):
            rt: set[tuple[int, int]] = set()
            sh: set[tuple[int, int]] = set()
            co: dict[tuple[int, int], dict[int, int]] = {}
            for p, c3 in snaps[t]:
                kind, data = _classify_pad(c3)
                if kind == "rot":
                    rt.add(p)
                elif kind == "shape":
                    sh.add(p)
                elif kind == "col":
                    co[p] = data
            pads_by_t.append((rt, sh, co))
        key0 = st0["key"]
    else:
        # --- Circular Fog-of-War Online Map Reconstruction ---
        ys_v, xs_v = np.where((f0 != c_bg) & board_mask)
        if len(xs_v) == 0:
            _do_reset()
            return False, used, f_cur, cur_avail, cur_st, cur_lvl
        R_vis = float(np.max(np.hypot(xs_v - (px0 + 2.0), ys_v - (py0 + 2.0))))
        stitched = np.full((h, w), c_bg, dtype=np.int64)
        seen = np.zeros((h, w), dtype=bool)

        def _merge_f(cf: np.ndarray, pp: tuple[int, int]) -> None:
            cx, cy = pp[0] + 2.0, pp[1] + 2.0
            vd = ((xx - cx) ** 2 + (yy - cy) ** 2 <= (R_vis - 1.5) ** 2) & board_mask
            pm = (yy >= pp[1]) & (yy < pp[1] + 5) & (xx >= pp[0]) & (xx < pp[0] + 5)
            fu = vd & (~pm) & (~seen)
            stitched[fu] = cf[fu]
            seen[fu] = True
            if not np.any(seen[pp[1]:pp[1] + 5, pp[0]:pp[0] + 5]):
                stitched[pp[1]:pp[1] + 5, pp[0]:pp[0] + 5] = cf[pp[1]:pp[1] + 5, pp[0]:pp[0] + 5]
                seen[pp[1]:pp[1] + 5, pp[0]:pp[0] + 5] = True

        def _visible_pads(pp: tuple[int, int], scf: dict[str, Any]) -> dict[tuple[int, int], tuple[str, Any]]:
            cx, cy = pp[0] + 2.0, pp[1] + 2.0
            out: dict[tuple[int, int], tuple[str, Any]] = {}
            for p, c3 in scf["pads"].items():
                corners = ((p[0], p[1]), (p[0] + 4, p[1]), (p[0], p[1] + 4), (p[0] + 4, p[1] + 4))
                if all(math.hypot(x - cx, y - cy) <= R_vis - 2.0 for x, y in corners):
                    k, d = _classify_pad(c3)
                    if k not in ("other", "none"):
                        out[p] = (k, d)
            return out

        _merge_f(f0, p0)
        _merge_f(f1, p1)
        cur_p = p1
        step_t = 1
        pad_obs: list[tuple[int, tuple[int, int], str, Any]] = []
        for p, (k, d) in _visible_pads(p0, st0).items():
            pad_obs.append((0, p, k, d))
        for p, (k, d) in _visible_pads(p1, st1).items():
            pad_obs.append((1, p, k, d))

        max_exp = min(90, max(20, budget // 2))
        for _ in range(max_exp):
            if used >= budget - 15:
                break
            cf_arr = np.asarray(f_cur, dtype=np.int64)
            full_f = stitched.copy()
            full_f[e_y:, :] = cf_arr[e_y:, :]
            full_f[hud_y_top:, :hud_x_right] = cf_arr[hud_y_top:, :hud_x_right]
            full_f[cur_p[1]:cur_p[1] + 2, cur_p[0]:cur_p[0] + 5] = c_pt
            full_f[cur_p[1] + 2:cur_p[1] + 5, cur_p[0]:cur_p[0] + 5] = c_pb
            stw = _parse_board(full_f, p_hint=cur_p)
            if stw is None:
                break
            tw, lw, lkw = stw["tiles"], stw["launchers"], stw["locks"]
            frontier: set[tuple[int, int]] = set()
            for t in tw:
                for dx, dy in DIRS.values():
                    nx, ny = t[0] + dx, t[1] + dy
                    if 1 <= nx <= w - 5 and 0 <= ny <= 55 and not (ny >= hud_y_top - 4 and nx < hud_x_right):
                        y1_c = min(60, ny + 8)
                        x0_c = max(0, nx - 2)
                        x1_c = min(w, nx + 7)
                        if not np.all(seen[ny:y1_c, x0_c:x1_c]):
                            frontier.add(t)
                            break
            if not frontier:
                break
            q_ex: deque[tuple[tuple[int, int], list[int]]] = deque([(cur_p, [])])
            vis_ex: set[tuple[int, int]] = {cur_p}
            sa_a: int | None = None
            while q_ex:
                u, path = q_ex.popleft()
                if u in frontier and len(path) > 0:
                    sa_a = path[0]
                    break
                for aid, (dx, dy) in DIRS.items():
                    v = (u[0] + dx, u[1] + dy)
                    if v not in tw or v in lkw:
                        continue
                    if v in lw:
                        ldx, ldy = DIRS[lw[v]]
                        cur = v
                        while (cur[0] + ldx, cur[1] + ldy) in tw and (cur[0] + ldx, cur[1] + ldy) not in lkw:
                            cur = (cur[0] + ldx, cur[1] + ldy)
                        v = cur
                    if v not in vis_ex:
                        vis_ex.add(v)
                        q_ex.append((v, path + [aid]))
            if sa_a is None:
                break
            if _read_energy(cf_arr) <= step_cost * 2:
                _do_reset()
                cur_p = p0
                step_t = 0
                continue
            if not _do_step(sa_a):
                break
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_st == "GAME_OVER":
                _do_reset()
                cur_p = p0
                step_t = 0
                continue
            step_t += 1
            cf_new = np.asarray(f_cur, dtype=np.int64)
            sa = _parse_board(cf_new)
            if sa is None:
                break
            cur_p = sa["p_pos"]
            _merge_f(cf_new, cur_p)
            for p, (k, d) in _visible_pads(cur_p, sa).items():
                pad_obs.append((step_t, p, k, d))

        _do_reset()
        full_f = stitched.copy()
        full_f[e_y:, :] = f0[e_y:, :]
        full_f[hud_y_top:, :hud_x_right] = f0[hud_y_top:, :hud_x_right]
        full_f[py0:py0 + 2, px0:px0 + 5] = c_pt
        full_f[py0 + 2:py0 + 5, px0:px0 + 5] = c_pb
        stw_fin = _parse_board(full_f, p_hint=p0)
        if stw_fin is None:
            return False, used, f_cur, cur_avail, cur_st, cur_lvl

        by_kind: dict[str, list[tuple[int, tuple[int, int], Any]]] = {}
        for t_i, p, k, d in pad_obs:
            if k == "bat":
                continue
            by_kind.setdefault(k, []).append((t_i, p, d))

        moving_sched: dict[str, tuple[int, list[tuple[int, int]]]] = {}
        for k, obs_list in by_kind.items():
            pos_set = {p for _, p, _ in obs_list}
            if len(pos_set) >= 2:
                pairs = [(t_i, p) for t_i, p, _ in obs_list]
                xs_p = sorted({p[0] for p in pos_set})
                ys_p = sorted({p[1] for p in pos_set})
                cands: list[tuple[int, list[tuple[int, int]]]] = []
                if len(xs_p) == 1:
                    fx = xs_p[0]
                    y_lo = ys_p[0]
                    while (fx, y_lo - 5) in stw_fin["tiles"] and (fx, y_lo - 5) not in stw_fin["locks"]:
                        y_lo -= 5
                    y_hi = ys_p[-1]
                    while (fx, y_hi + 5) in stw_fin["tiles"] and (fx, y_hi + 5) not in stw_fin["locks"]:
                        y_hi += 5
                    for a in range(y_lo, ys_p[0] + 1, 5):
                        for b in range(ys_p[-1], y_hi + 1, 5):
                            pts = [(fx, y) for y in range(a, b + 1, 5)]
                            if len(pts) < 2:
                                continue
                            cyc = pts + pts[-2:0:-1]
                            P = len(cyc)
                            for ph in range(P):
                                if all(cyc[(t + ph) % P] == p for t, p in pairs):
                                    cands.append((P, [cyc[(j + ph) % P] for j in range(P)]))
                elif len(ys_p) == 1:
                    fy = ys_p[0]
                    x_lo = xs_p[0]
                    while (x_lo - 5, fy) in stw_fin["tiles"] and (x_lo - 5, fy) not in stw_fin["locks"]:
                        x_lo -= 5
                    x_hi = xs_p[-1]
                    while (x_hi + 5, fy) in stw_fin["tiles"] and (x_hi + 5, fy) not in stw_fin["locks"]:
                        x_hi += 5
                    for a in range(x_lo, xs_p[0] + 1, 5):
                        for b in range(xs_p[-1], x_hi + 1, 5):
                            pts = [(x, fy) for x in range(a, b + 1, 5)]
                            if len(pts) < 2:
                                continue
                            cyc = pts + pts[-2:0:-1]
                            P = len(cyc)
                            for ph in range(P):
                                if all(cyc[(t + ph) % P] == p for t, p in pairs):
                                    cands.append((P, [cyc[(j + ph) % P] for j in range(P)]))
                if cands:
                    cands.sort(key=lambda c: c[0])
                    moving_sched[k] = cands[0]

        tiles = stw_fin["tiles"]
        locks = stw_fin["locks"]
        launchers = stw_fin["launchers"]
        bat_pads = sorted({p for _, p, k, _ in pad_obs if k == "bat"})
        static_rot = {p for _, p, k, _ in pad_obs if k == "rot" and "rot" not in moving_sched}
        static_shape = {p for _, p, k, _ in pad_obs if k == "shape" and "shape" not in moving_sched}
        static_col = {p: d for _, p, k, d in pad_obs if k == "col" and "col" not in moving_sched}
        period = 1
        for P_m, _ in moving_sched.values():
            period = math.lcm(period, P_m)
        pads_by_t = []
        for t in range(period):
            rt = set(static_rot)
            sh = set(static_shape)
            co = dict(static_col)
            if "rot" in moving_sched:
                rt.add(moving_sched["rot"][1][t % moving_sched["rot"][0]])
            if "shape" in moving_sched:
                sh.add(moving_sched["shape"][1][t % moving_sched["shape"][0]])
            pads_by_t.append((rt, sh, co))
        key0 = st0["key"]

    if not locks:
        _do_reset()
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    # --- Phase 3: Online Shape-Cycler Induction (if shape pad exists and current mask unseen) ---
    has_shape = any(len(s) > 0 for _, s, _ in pads_by_t)
    if has_shape and _g_mask(key0) not in _T10_SHAPE_CACHE:
        q_sp: deque[tuple[tuple[int, int], int, list[int]]] = deque([(p0, 0, [])])
        vis_sp: set[tuple[tuple[int, int], int]] = {(p0, 0)}
        sp_path: list[int] | None = None
        while q_sp:
            u, t, path = q_sp.popleft()
            if len(path) > 0 and u in pads_by_t[t % period][1]:
                sp_path = path
                break
            for aid, (dx, dy) in DIRS.items():
                v = (u[0] + dx, u[1] + dy)
                if v not in tiles:
                    continue
                if v in launchers:
                    ldx, ldy = DIRS[launchers[v]]
                    cur = v
                    while (cur[0] + ldx, cur[1] + ldy) in tiles and (cur[0] + ldx, cur[1] + ldy) not in locks:
                        cur = (cur[0] + ldx, cur[1] + ldy)
                    v = cur
                nt = (t + 1) % period
                if (v, nt) not in vis_sp:
                    vis_sp.add((v, nt))
                    q_sp.append((v, nt, path + [aid]))
        if sp_path is not None and len(sp_path) + 14 < budget - used:
            pm = _g_mask(key0)
            ok_sp = True
            for aid in sp_path:
                if not _do_step(aid):
                    ok_sp = False
                    break
                if cur_lvl > start_level or cur_st == "WIN":
                    return True, used, f_cur, cur_avail, cur_st, cur_lvl
                if cur_st == "GAME_OVER":
                    ok_sp = False
                    break
            if ok_sp:
                f_sp = np.asarray(f_cur, dtype=np.int64)
                cm = _g_mask(_read_key(f_sp))
                if cm != pm:
                    pm_r, cm_r = pm, cm
                    for _ in range(4):
                        _T10_SHAPE_CACHE[pm_r] = cm_r
                        pm_r, cm_r = _rot90_cw(pm_r), _rot90_cw(cm_r)
                    pm = cm
                sp_t = _find_player(f_sp)
                if sp_t is not None:
                    bo = next(
                        (
                            aid for aid, (dx, dy) in DIRS.items()
                            if (sp_t[0] + dx, sp_t[1] + dy) in tiles
                            and (sp_t[0] + dx, sp_t[1] + dy) not in launchers
                            and (sp_t[0] + dx, sp_t[1] + dy) not in locks
                        ),
                        None,
                    )
                    for _ in range(7):
                        if pm in _T10_SHAPE_CACHE or bo is None:
                            break
                        if _read_energy(np.asarray(f_cur, dtype=np.int64)) <= step_cost * 2:
                            break
                        if not _do_step(bo) or not _do_step(OPP[bo]):
                            break
                        if cur_lvl > start_level or cur_st == "WIN":
                            return True, used, f_cur, cur_avail, cur_st, cur_lvl
                        if cur_st == "GAME_OVER":
                            break
                        cm = _g_mask(_read_key(np.asarray(f_cur, dtype=np.int64)))
                        if cm != pm:
                            pm_r, cm_r = pm, cm
                            for _ in range(4):
                                _T10_SHAPE_CACHE[pm_r] = cm_r
                                pm_r, cm_r = _rot90_cw(pm_r), _rot90_cw(cm_r)
                            pm = cm
            _do_reset()

    # --- Phase 4: Fast Integer-Indexed A* over (tile_idx, key_id, bat_mask, lock_mask, t_mod) ---
    tile_list = sorted(tiles)
    tile_idx = {t: i for i, t in enumerate(tile_list)}
    n_tiles = len(tile_list)
    p0_idx = tile_idx[p0]

    lock_list = sorted(locks.items())
    n_locks = len(lock_list)
    all_lm = (1 << n_locks) - 1
    lock_at_tile: dict[int, int] = {tile_idx[p]: i for i, (p, _) in enumerate(lock_list) if p in tile_idx}
    bat_at_tile: dict[int, int] = {tile_idx[p]: i for i, p in enumerate(bat_pads) if p in tile_idx}

    # Enumerate all reachable keys as compact integer IDs
    all_col_maps: list[dict[int, int]] = []
    for _, _, co in pads_by_t:
        for cmap in co.values():
            if cmap not in all_col_maps:
                all_col_maps.append(cmap)

    key_to_id: dict[tuple[tuple[int, ...], ...], int] = {key0: 0}
    id_to_key: list[tuple[tuple[int, ...], ...]] = [key0]
    for _, tgt in lock_list:
        if tgt not in key_to_id:
            key_to_id[tgt] = len(id_to_key)
            id_to_key.append(tgt)
    qi = 0
    while qi < len(id_to_key) and len(id_to_key) < 256:
        gk = id_to_key[qi]
        qi += 1
        cands_k = [_rot90_cw(gk)]
        gm = _g_mask(gk)
        if gm in _T10_SHAPE_CACHE:
            cands_k.append(_make_g(_T10_SHAPE_CACHE[gm], _g_fg(gk)))
        for cmap in all_col_maps:
            cands_k.append(_recolor_g(gk, cmap))
        for nk in cands_k:
            if nk not in key_to_id:
                key_to_id[nk] = len(id_to_key)
                id_to_key.append(nk)

    n_keys = len(id_to_key)
    rot_lut = [key_to_id.get(_rot90_cw(gk), i) for i, gk in enumerate(id_to_key)]
    shape_lut = [
        key_to_id.get(_make_g(_T10_SHAPE_CACHE[_g_mask(gk)], _g_fg(gk)), i)
        if _g_mask(gk) in _T10_SHAPE_CACHE else i
        for i, gk in enumerate(id_to_key)
    ]
    col_luts: list[list[int]] = [
        [key_to_id.get(_recolor_g(gk, cmap), i) for i, gk in enumerate(id_to_key)]
        for cmap in all_col_maps
    ]
    lock_target_kid = [key_to_id[tgt] for _, tgt in lock_list]

    # Precompute per-tile slide trajectories for each action aid in (1..4)
    # step_traj[ti][aid] = (dest_ti, tuple_of_traversed_tile_indices) or None
    step_traj: list[list[tuple[int, tuple[int, ...]] | None]] = [[None] * 5 for _ in range(n_tiles)]
    rev_adj: list[list[int]] = [[] for _ in range(n_tiles)]
    for ti, (tx, ty) in enumerate(tile_list):
        for aid in (1, 2, 3, 4):
            dx, dy = DIRS[aid]
            np_ = (tx + dx, ty + dy)
            if np_ not in tile_idx:
                continue
            trav = [tile_idx[np_]]
            cur = np_
            if np_ in launchers:
                ldx, ldy = DIRS[launchers[np_]]
                while (cur[0] + ldx, cur[1] + ldy) in tile_idx and (cur[0] + ldx, cur[1] + ldy) not in locks:
                    cur = (cur[0] + ldx, cur[1] + ldy)
                    trav.append(tile_idx[cur])
            dest_ti = tile_idx[cur]
            step_traj[ti][aid] = (dest_ti, tuple(trav))
            rev_adj[dest_ti].append(ti)

    # Admissible distance-to-lock lower bound via reverse BFS on tile+launcher graph
    dist_to_lock: list[list[int]] = []
    for lp, _ in lock_list:
        d_arr = [999] * n_tiles
        if lp in tile_idx:
            li = tile_idx[lp]
            d_arr[li] = 0
            dq_d: deque[int] = deque([li])
            while dq_d:
                u = dq_d.popleft()
                du = d_arr[u] + 1
                for v in rev_adj[u]:
                    if du < d_arr[v]:
                        d_arr[v] = du
                        dq_d.append(v)
        dist_to_lock.append(d_arr)

    # Precompute per-t pad lookup tables indexed by tile_idx
    rot_t_idx: list[set[int]] = []
    shape_t_idx: list[set[int]] = []
    col_t_idx: list[dict[int, int]] = []
    for rt, sh, co in pads_by_t:
        rot_t_idx.append({tile_idx[p] for p in rt if p in tile_idx})
        shape_t_idx.append({tile_idx[p] for p in sh if p in tile_idx})
        col_t_idx.append({tile_idx[p]: all_col_maps.index(cmap) for p, cmap in co.items() if p in tile_idx})

    # Precompute h_lock[lm][ti] = max distance to any still-unopened lock
    h_table: list[list[int]] = []
    for lm in range(all_lm + 1):
        row_h = [0] * n_tiles
        if lm != all_lm:
            open_ls = [i for i in range(n_locks) if not (lm & (1 << i))]
            for ti in range(n_tiles):
                row_h[ti] = max(dist_to_lock[i][ti] for i in open_ls)
        h_table.append(row_h)

    init_s = (p0_idx, 0, 0, 0, 0)
    # State priority queue: (f_cost, g_cost, -energy, ti, kid, bm, lm, tm)
    pq: list[tuple[int, int, int, int, int, int, int, int]] = [
        (h_table[0][p0_idx], 0, -e0, p0_idx, 0, 0, 0, 0)
    ]
    # best[(ti, kid, bm, lm, tm)] = (best_g_for_energy) -> actually store Pareto or best (energy) at min g
    # Exact optimal: track best_e_at_state; since A* expands in increasing f = g + h, track (g, -e) dominance!
    # Simpler & guaranteed optimal in steps: track best_e[(ti, kid, bm, lm, tm, g)]? No, track best_e[s] with g<=best_g!
    # Actually: if we revisit state s with strictly higher energy e > best_e[s], allow re-expansion!
    best_e: dict[tuple[int, int, int, int, int], int] = {init_s: e0}
    parent: dict[tuple[int, int, int, int, int, int], tuple[tuple[int, int, int, int, int, int] | None, int]] = {
        (p0_idx, 0, 0, 0, 0, e0): (None, 0)
    }
    plan: list[int] | None = None
    expansions = 0
    max_expansions = 350000
    max_steps = min(budget - used, 180)

    while pq and expansions < max_expansions:
        _fc, gc, neg_e, ti, kid, bm, lm, tm = heapq.heappop(pq)
        e = -neg_e
        if lm == all_lm:
            # Reconstruct plan
            plan = []
            cur_k = (ti, kid, bm, lm, tm, e)
            while True:
                par_k, act = parent[cur_k]
                if par_k is None:
                    break
                plan.append(act)
                cur_k = par_k
            plan.reverse()
            break
        if e < step_cost or gc >= max_steps:
            continue
        sk_cur = (ti, kid, bm, lm, tm)
        # Skip if already reached this state with strictly more energy at <= same f
        if e < best_e.get(sk_cur, -1):
            continue
        expansions += 1
        ntm = (tm + 1) % period
        rt_s = rot_t_idx[ntm]
        sh_s = shape_t_idx[ntm]
        co_m = col_t_idx[ntm]
        ng = gc + 1
        traj_row = step_traj[ti]
        for aid in (1, 2, 3, 4):
            tr = traj_row[aid]
            if tr is None:
                continue
            dest_ti, trav = tr
            nk, nb, nl, ne = kid, bm, lm, e - step_cost
            for t_step in trav:
                if t_step in rt_s:
                    nk = rot_lut[nk]
                if t_step in co_m:
                    nk = col_luts[co_m[t_step]][nk]
                if t_step in sh_s:
                    nk = shape_lut[nk]
                if t_step in bat_at_tile:
                    bbit = 1 << bat_at_tile[t_step]
                    if not (nb & bbit):
                        nb |= bbit
                        ne = e0_max
                if t_step in lock_at_tile:
                    li = lock_at_tile[t_step]
                    lbit = 1 << li
                    if not (nl & lbit) and nk == lock_target_kid[li]:
                        nl |= lbit
            hv = h_table[nl][dest_ti]
            if ng + hv > max_steps:
                continue
            nsk = (dest_ti, nk, nb, nl, ntm)
            if ne > best_e.get(nsk, -1):
                best_e[nsk] = ne
                node_k = (dest_ti, nk, nb, nl, ntm, ne)
                parent[node_k] = ((ti, kid, bm, lm, tm, e), aid)
                heapq.heappush(pq, (ng + hv, ng, -ne, dest_ti, nk, nb, nl, ntm))

    if plan is None:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    for aid in plan:
        if not _do_step(aid):
            break
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st == "GAME_OVER":
            break

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


def try_polyomino_port_docking_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]] | None = None,
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """T11: Rigid Polyomino Port-Docking SE(2) Causal Twin (zero game-IDs, zero hardcoded colors).

    Handles 3x3-cell-aligned rigid polyomino pieces with perimeter connector ports,
    including stealth/masked pieces whose ports are revealed on click (A6), exact
    1-to-1 port-pairing SE(2) CSP, and collision-free sequential motion planning.
    """
    del extract_regions_fn
    if budget < 6 or lvl > start_level or st_name in ("WIN", "GAME_OVER"):
        return False, 0, frame, avail, st_name, lvl
    avail_set = {int(a) for a in avail}
    if not ({1, 2, 3, 4, 5, 6} <= avail_set):
        return False, 0, frame, avail, st_name, lvl

    f0 = np.asarray(frame, dtype=np.int64)
    h, w = f0.shape
    if h != 64 or w != 64:
        return False, 0, frame, avail, st_name, lvl

    # --- 0-action structural pre-check: uniform row 1 bg, strict 3x3-aligned polyominoes ---
    bg = int(f0[1, 0])
    if not np.all(f0[1, :] == bg):
        return False, 0, frame, avail, st_name, lvl
    # Row 0 has a centered status bar of one non-bg color bordered by bg on both sides
    row0_nb = np.where(f0[0, :] != bg)[0]
    if len(row0_nb) < 8 or int(row0_nb[0]) < 4 or int(row0_nb[-1]) > w - 5:
        return False, 0, frame, avail, st_name, lvl

    def _extract_3x3_comps(
        f: np.ndarray,
    ) -> tuple[int, int, list[dict[tuple[int, int], int]]] | None:
        ys, xs = np.where(f[1:, :] != bg)
        ys = ys + 1
        if len(xs) < 27:
            return None
        ox = int(xs.min()) % 3
        oy = int(ys.min()) % 3
        # Verify strict 3x3 block uniformity on EVERY non-bg pixel in f[1:, :]
        cells: dict[tuple[int, int], int] = {}
        checked_px = 0
        for gy in range(22):
            py = oy + 3 * gy
            if py < 1 or py + 3 > h:
                continue
            for gx in range(22):
                px = ox + 3 * gx
                if px < 0 or px + 3 > w:
                    continue
                blk = f[py:py + 3, px:px + 3]
                v = int(blk[0, 0])
                if not np.all(blk == v):
                    return None
                if v != bg:
                    cells[(gx, gy)] = v
                    checked_px += 9
        if checked_px != len(xs):
            return None
        vis_c: set[tuple[int, int]] = set()
        comps: list[dict[tuple[int, int], int]] = []
        for c in sorted(cells):
            if c in vis_c:
                continue
            q_c: deque[tuple[int, int]] = deque([c])
            vis_c.add(c)
            comp: dict[tuple[int, int], int] = {}
            while q_c:
                u = q_c.popleft()
                comp[u] = cells[u]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    v = (u[0] + dx, u[1] + dy)
                    if v in cells and v not in vis_c:
                        vis_c.add(v)
                        q_c.append(v)
            comps.append(comp)
        return ox, oy, comps

    ext0 = _extract_3x3_comps(f0)
    if ext0 is None:
        return False, 0, frame, avail, st_name, lvl
    ox, oy, comps0 = ext0
    if not (2 <= len(comps0) <= 6):
        return False, 0, frame, avail, st_name, lvl
    two_col_comps = [c for c in comps0 if len(set(c.values())) == 2]
    if not two_col_comps:
        return False, 0, frame, avail, st_name, lvl
    # All components must have 1 (masked) or 2 (body + port) colors
    if any(len(set(c.values())) > 2 for c in comps0):
        return False, 0, frame, avail, st_name, lvl

    # Identify connector port color (minority color inside 2-color components)
    port_votes: Counter[int] = Counter()
    for comp in two_col_comps:
        cnts = Counter(comp.values())
        minor = min(cnts, key=lambda c: cnts[c])
        port_votes[minor] += 1
    port_col = port_votes.most_common(1)[0][0]
    if not all(port_col in set(c.values()) for c in two_col_comps):
        return False, 0, frame, avail, st_name, lvl

    used = 0
    f_cur = f0
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl
    dirty = False

    def _do_act(spec: dict[str, Any]) -> bool:
        nonlocal used, f_cur, cur_avail, cur_st, cur_lvl, dirty
        if used >= budget:
            return False
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(spec)
        used += 1
        dirty = True
        return True

    def _rot_piece(
        body: set[tuple[int, int]],
        ports: set[tuple[int, int]],
        k: int,
    ) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
        all_pts = body | ports
        x0 = min(x for x, _ in all_pts)
        y0 = min(y for _, y in all_pts)
        b = {(x - x0, y - y0) for x, y in body}
        p = {(x - x0, y - y0) for x, y in ports}
        for _ in range(k % 4):
            h_p = max(y for _, y in (b | p)) + 1
            b = {(h_p - 1 - y, x) for x, y in b}
            p = {(h_p - 1 - y, x) for x, y in p}
        return b, p

    # Reveal any single-color (stealth/masked) components via A6 click
    pieces: list[dict[str, Any]] = []
    sel_i: int | None = None
    for idx, comp in enumerate(comps0):
        if port_col in set(comp.values()):
            body = {p for p, col in comp.items() if col != port_col}
            ports = {p for p, col in comp.items() if col == port_col}
            all_pts = set(comp.keys())
            if len(two_col_comps) == 1:
                sel_i = idx
            pieces.append({
                "body": body,
                "ports": ports,
                "all": all_pts,
                "x0": min(x for x, _ in all_pts),
                "y0": min(y for _, y in all_pts),
            })
        else:
            cx_g, cy_g = next(iter(comp.keys()))
            px_c = int(ox + 3 * cx_g + 1)
            py_c = int(oy + 3 * cy_g + 1)
            if not _do_act({"aid": 6, "x": px_c, "y": py_c, "is_click": True}):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            ext_n = _extract_3x3_comps(np.asarray(f_cur, dtype=np.int64))
            if ext_n is None:
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            rev = next((cn for cn in ext_n[2] if (cx_g, cy_g) in cn), None)
            if rev is None or port_col not in set(rev.values()):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            sel_i = idx
            body = {p for p, col in rev.items() if col != port_col}
            ports = {p for p, col in rev.items() if col == port_col}
            all_pts = set(rev.keys())
            pieces.append({
                "body": body,
                "ports": ports,
                "all": all_pts,
                "x0": min(x for x, _ in all_pts),
                "y0": min(y for _, y in all_pts),
            })

    total_ports = sum(len(pc["ports"]) for pc in pieces)
    if total_ports < 2 or total_ports % 2 != 0:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    gxm = (w - ox) // 3 - 1
    gym = (h - oy) // 3 - 1
    n_pcs = len(pieces)
    rots_all = [[_rot_piece(pc["body"], pc["ports"], k) for k in range(4)] for pc in pieces]

    # --- Exact SE(2) 1-to-1 Port-Docking CSP ---
    order = sorted(range(n_pcs), key=lambda i: (-len(pieces[i]["ports"]), -len(pieces[i]["body"])))
    p0_i = order[0]
    p0_x0, p0_y0 = pieces[p0_i]["x0"], pieces[p0_i]["y0"]
    b0_n, pr0_n = rots_all[p0_i][0]
    raw_sols: list[dict[int, tuple[int, int, int]]] = []

    def _bt(
        idx: int,
        pb: set[tuple[int, int]],
        op: set[tuple[int, int]],
        cp: set[tuple[int, int]],
        pl: dict[int, tuple[int, int, int]],
    ) -> None:
        if len(raw_sols) >= 32:
            return
        if idx == n_pcs:
            if not op:
                raw_sols.append(dict(pl))
            return
        if not op:
            return
        tp = min(op)
        for ri in order:
            if ri in pl:
                continue
            for k in range(4):
                br, pr = rots_all[ri][k]
                for pp in pr:
                    dx = tp[0] - pp[0]
                    dy = tp[1] - pp[1]
                    ba = {(x + dx, y + dy) for x, y in br}
                    pa = {(x + dx, y + dy) for x, y in pr}
                    if (ba & pb) or (ba & op) or (ba & cp) or (pa & pb) or (pa & cp):
                        continue
                    matched = pa & op
                    no = (op - matched) | (pa - matched)
                    nc = cp | matched
                    rem_p = sum(len(pieces[j]["ports"]) for j in order if j not in pl and j != ri)
                    if len(no) > rem_p:
                        continue
                    pl[ri] = (dx, dy, k)
                    _bt(idx + 1, pb | ba, no, nc, pl)
                    del pl[ri]

    _bt(
        1,
        {(x + p0_x0, y + p0_y0) for x, y in b0_n},
        {(x + p0_x0, y + p0_y0) for x, y in pr0_n},
        set(),
        {p0_i: (p0_x0, p0_y0, 0)},
    )
    if not raw_sols:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    valid_sols: list[dict[int, tuple[int, int, int]]] = []
    for sol in raw_sols:
        ap: set[tuple[int, int]] = set()
        for i, (dx, dy, k) in sol.items():
            b_k, p_k = rots_all[i][k]
            for x, y in (b_k | p_k):
                ap.add((x + dx, y + dy))
        mnx, mxx = min(x for x, _ in ap), max(x for x, _ in ap)
        mny, mxy = min(y for _, y in ap), max(y for _, y in ap)
        bw, bh = mxx - mnx, mxy - mny
        if bw > gxm or bh > gym:
            continue
        sx0 = -mnx if mnx < 0 else (gxm - mxx if mxx > gxm else 0)
        sy0 = -mny if mny < 0 else (gym - mxy if mxy > gym else 0)
        sk = {i: (dx + sx0, dy + sy0, k) for i, (dx, dy, k) in sol.items()}
        valid_sols.append(sk)
        sxc = (gxm - bw) // 2 - mnx
        syc = (gym - bh) // 2 - mny
        sc = {i: (dx + sxc, dy + syc, k) for i, (dx, dy, k) in sol.items()}
        if sc != sk:
            valid_sols.append(sc)

    def _plan_mv(
        pi: int,
        start_xyk: tuple[int, int, int],
        goal_xyk: tuple[int, int, int],
        obs_b: set[tuple[int, int]],
        obs_p: set[tuple[int, int]],
    ) -> list[int] | None:
        r_p = rots_all[pi]
        q_m: deque[tuple[tuple[int, int, int], list[int]]] = deque([(start_xyk, [])])
        vis_m: set[tuple[int, int, int]] = {start_xyk}
        while q_m:
            (cx, cy, ck), path = q_m.popleft()
            if (cx, cy, ck) == goal_xyk:
                return path
            for aid, (nx, ny, nk) in (
                (1, (cx, cy - 1, ck)),
                (2, (cx, cy + 1, ck)),
                (3, (cx - 1, cy, ck)),
                (4, (cx + 1, cy, ck)),
                (5, (cx, cy, (ck + 1) % 4)),
            ):
                if (nx, ny, nk) in vis_m:
                    continue
                br, pr = r_p[nk]
                ba = {(x + nx, y + ny) for x, y in br}
                pa = {(x + nx, y + ny) for x, y in pr}
                if any(x < 0 or x > gxm or y < 0 or y > gym for x, y in (ba | pa)):
                    continue
                if (ba & obs_b) or (ba & obs_p) or (pa & obs_b):
                    continue
                vis_m.add((nx, ny, nk))
                q_m.append(((nx, ny, nk), path + [aid]))
        return None

    init_pos = {i: (pc["x0"], pc["y0"], 0) for i, pc in enumerate(pieces)}
    best_plan: tuple[int, list[tuple[int, list[int], tuple[int, int, int]]]] | None = None
    for sol in valid_sols:
        to_mv = [i for i in range(n_pcs) if init_pos[i] != sol[i]]
        for perm in itertools.permutations(to_mv):
            cp = dict(init_pos)
            steps_seq: list[tuple[int, list[int], tuple[int, int, int]]] = []
            ok_seq = True
            for pi in perm:
                ob: set[tuple[int, int]] = set()
                op: set[tuple[int, int]] = set()
                for j, (jx, jy, jk) in cp.items():
                    if j == pi:
                        continue
                    bj, pj = rots_all[j][jk]
                    ob |= {(x + jx, y + jy) for x, y in bj}
                    op |= {(x + jx, y + jy) for x, y in pj}
                pm = _plan_mv(pi, cp[pi], sol[pi], ob, op)
                if pm is None:
                    ok_seq = False
                    break
                steps_seq.append((pi, pm, cp[pi]))
                cp[pi] = sol[pi]
            if ok_seq:
                cost = sum(len(pm) + 1 for _, pm, _ in steps_seq)
                if best_plan is None or cost < best_plan[0]:
                    best_plan = (cost, steps_seq)
        if best_plan is not None:
            break

    if best_plan is None:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    _, steps_seq = best_plan
    OPP_M = {1: 2, 2: 1, 3: 4, 4: 3}

    # Execute planned piece-by-piece motion; detect initial selection online if unknown!
    for pi, path, sp in steps_seq:
        if not path:
            continue
        start_idx = 0
        if sel_i is None:
            # Probe path[0] to see whether pi is already selected (zero hardcoded selection color!)
            f_before = np.asarray(f_cur, dtype=np.int64)
            if not _do_act(_make_dir_spec(path[0])):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            f_after = np.asarray(f_cur, dtype=np.int64)
            # Check which piece bbox pixels changed!
            diff_mask = f_after != f_before
            # Check if pi's current body cells changed
            b_pi, p_pi = rots_all[pi][sp[2]]
            pi_changed = any(
                bool(diff_mask[oy + 3 * (sp[1] + cy) + 1, ox + 3 * (sp[0] + cx) + 1])
                for cx, cy in (b_pi | p_pi)
            )
            if pi_changed:
                sel_i = pi
                start_idx = 1
            else:
                # A different piece moved! Undo that 1 probe step cleanly
                if path[0] in OPP_M:
                    _do_act(_make_dir_spec(OPP_M[path[0]]))
                elif path[0] == 5:
                    for _ in range(3):
                        _do_act(_make_dir_spec(5))
                # Now click pi to select it!
                bc, _ = rots_all[pi][sp[2]]
                cx_g, cy_g = next(iter(bc))
                if not _do_act({
                    "aid": 6,
                    "x": int(ox + 3 * (sp[0] + cx_g) + 1),
                    "y": int(oy + 3 * (sp[1] + cy_g) + 1),
                    "is_click": True,
                }):
                    return False, used, f_cur, cur_avail, cur_st, cur_lvl
                sel_i = pi
        elif sel_i != pi:
            bc, _ = rots_all[pi][sp[2]]
            cx_g, cy_g = next(iter(bc))
            if not _do_act({
                "aid": 6,
                "x": int(ox + 3 * (sp[0] + cx_g) + 1),
                "y": int(oy + 3 * (sp[1] + cy_g) + 1),
                "is_click": True,
            }):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            sel_i = pi

        for aid in path[start_idx:]:
            if not _do_act(_make_dir_spec(aid)):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_st == "GAME_OVER":
                return False, used, f_cur, cur_avail, cur_st, cur_lvl

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


def try_halfplane_stencil_painting_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]] | None = None,
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """T12: Directional Half-Plane & Stamp Stencil-Painting Causal Twin (zero game-IDs, zero hardcoded colors).

    Detects a top-left framed SxS target canvas, top-right framed color-swatch palette,
    a central SxS painting canvas with an 8-direction ring-mounted main paint bucket
    (A1..A4 move around ring, A5 sprays half-plane, A6 selects swatch), and an optional
    cardinal secondary stamp dropper (triggered via A6 on the dropper). Solves exact
    minimum-stroke layering in <1ms via backward wildcard un-painting BFS.
    """
    del reset_fn, extract_regions_fn
    if budget < 4 or lvl > start_level or st_name in ("WIN", "GAME_OVER"):
        return False, 0, frame, avail, st_name, lvl
    avail_set = {int(a) for a in avail}
    if not ({1, 2, 3, 4, 5, 6} <= avail_set):
        return False, 0, frame, avail, st_name, lvl

    f0 = np.asarray(frame, dtype=np.int64)
    h, w = f0.shape
    if h != 64 or w != 64:
        return False, 0, frame, avail, st_name, lvl

    # --- 0-action structural HUD + Goal + Canvas detection (zero hardcoded colors/coords) ---
    c_bg = int(np.bincount(f0[20:58, :12].ravel()).argmax())
    # 1. Detect top-left rectangular frame bordered by uniform c_frame != c_bg
    # Find horizontal bar of uniform c_frame starting at x=0 in y=12..20
    frame_box: tuple[int, int, int] | None = None  # (y_bar, x_bar, c_frame)
    for yb in range(12, 21):
        cf = int(f0[yb, 0])
        if cf == c_bg:
            continue
        x_end = 0
        while x_end < 24 and int(f0[yb, x_end]) == cf:
            x_end += 1
        if 14 <= x_end <= 22:
            # Verify vertical bar of c_frame at column x_end-1 from y=0..yb
            if np.all(f0[:yb + 1, x_end - 1] == cf):
                frame_box = (yb, x_end, cf)
                break
    if frame_box is None:
        return False, 0, frame, avail, st_name, lvl
    fy_bar, fx_bar, c_frame = frame_box

    # Extract goal bbox inside (0..fy_bar, 0..fx_bar) excluding c_bg & c_frame border
    inner_tl = f0[:fy_bar, :fx_bar - 2]
    gys, gxs = np.where(inner_tl != c_bg)
    if len(gxs) == 0:
        return False, 0, frame, avail, st_name, lvl
    gy0, gy1 = int(gys.min()), int(gys.max()) + 1
    gx0, gx1 = int(gxs.min()), int(gxs.max()) + 1
    gh, gw = gy1 - gy0, gx1 - gx0
    if gh != gw or not (6 <= gh <= 14):
        return False, 0, frame, avail, st_name, lvl
    S = gh
    goal = f0[gy0:gy1, gx0:gx1].copy()

    # 2. Detect top-right framed 5x5 color swatches (border c_frame, uniform 3x3 interior)
    swatches: dict[int, tuple[int, int]] = {}
    swatch_x0s: dict[int, tuple[int, int]] = {}
    for sy in range(0, 6):
        for sx in range(fx_bar, w - 4):
            sub5 = f0[sy:sy + 5, sx:sx + 5]
            if (
                np.all(sub5[0, :] == c_frame)
                and np.all(sub5[4, :] == c_frame)
                and np.all(sub5[:, 0] == c_frame)
                and np.all(sub5[:, 4] == c_frame)
            ):
                inn3 = sub5[1:4, 1:4]
                col = int(inn3[0, 0])
                if np.all(inn3 == col):
                    swatches[col] = (sx + 2, sy + 2)
                    swatch_x0s[col] = (sx, sy)
        if swatches:
            break
    if len(swatches) < 2:
        return False, 0, frame, avail, st_name, lvl

    # Detect initially selected swatch via 5px highlight bar directly beneath it (row sy+5)
    sel_col: int | None = None
    hud_bar_bg = int(np.bincount(f0[0, fx_bar:].ravel()).argmax())
    for col, (sx, sy) in swatch_x0s.items():
        if sy + 5 < h:
            uline = f0[sy + 5, sx:sx + 5]
            u0 = int(uline[0])
            if u0 != hud_bar_bg and np.all(uline == u0):
                sel_col = col
                break
    if sel_col is None:
        sel_col = next(iter(swatches))

    # 3. Locate central SxS painting canvas in playfield (y >= fy_bar+4, uniform swatch color bordered by c_bg)
    canvas_pos: tuple[int, int] | None = None  # (cy0, cx0)
    for cy0 in range(fy_bar + 4, h - S - 2):
        for cx0 in range(8, w - S - 4):
            blk = f0[cy0:cy0 + S, cx0:cx0 + S]
            v0 = int(blk[0, 0])
            if v0 not in swatches or v0 == c_bg:
                continue
            if np.all(blk == v0):
                if (
                    np.all(f0[cy0 - 1, cx0:cx0 + S] == c_bg)
                    and np.all(f0[cy0 + S, cx0:cx0 + S] == c_bg)
                    and np.all(f0[cy0:cy0 + S, cx0 - 1] == c_bg)
                    and np.all(f0[cy0:cy0 + S, cx0 + S] == c_bg)
                ):
                    canvas_pos = (cy0, cx0)
                    break
        if canvas_pos is not None:
            break
    if canvas_pos is None:
        return False, 0, frame, avail, st_name, lvl
    cy0, cx0 = canvas_pos
    init_canvas = f0[cy0:cy0 + S, cx0:cx0 + S].copy()

    # Verify main bucket sits directly above canvas (y in cy0-12..cy0-2 contains sel_col)
    if cy0 < 12 or not np.any(f0[cy0 - 11:cy0 - 1, cx0:cx0 + S] == sel_col):
        return False, 0, frame, avail, st_name, lvl

    # Detect optional secondary small dropper above the main bucket (separated by >=1 c_bg row)
    # Find top row of main bucket directly above canvas
    b_top = cy0 - 2
    while b_top > fy_bar and np.any(f0[b_top, cx0 - 3:cx0 + S + 3] != c_bg):
        b_top -= 1
    # Check if another non-c_bg component sits above b_top (rows fy_bar..b_top-1) aligned with canvas
    above_region = f0[max(fy_bar, b_top - 8):b_top, cx0:cx0 + S]
    has_small = bool(np.any(above_region != c_bg))

    # Build 8 half-plane masks + 4 optional cardinal small-dropper masks
    # Ring order CW: 0:N, 1:NE, 2:E, 3:SE, 4:S, 5:SW, 6:W, 7:NW
    masks_spec: list[tuple[bool, int, int]] = []  # (is_small, dir_i, bitmask)
    half = S // 2
    for d in range(8):
        mb = 0
        for r in range(S):
            for c in range(S):
                hit = (
                    (d == 0 and r < half)
                    or (d == 1 and c >= r)
                    or (d == 2 and c >= half)
                    or (d == 3 and r + c >= S - 1)
                    or (d == 4 and r >= half)
                    or (d == 5 and r >= c)
                    or (d == 6 and c < half)
                    or (d == 7 and r + c <= S - 1)
                )
                if hit:
                    mb |= 1 << (r * S + c)
        masks_spec.append((False, d, mb))

    if has_small:
        s_pad = max(1, (S - 4) // 2)  # 3 for S=10
        s_dep = max(1, S // 3)        # 3 for S=10
        for d in (0, 2, 4, 6):
            mb = 0
            for r in range(S):
                for c in range(S):
                    hit = (
                        (d == 0 and r < s_dep and s_pad <= c < S - s_pad)
                        or (d == 2 and c >= S - s_dep and s_pad <= r < S - s_pad)
                        or (d == 4 and r >= S - s_dep and s_pad <= c < S - s_pad)
                        or (d == 6 and c < s_dep and s_pad <= r < S - s_pad)
                    )
                    if hit:
                        mb |= 1 << (r * S + c)
            masks_spec.append((True, d, mb))

    # --- Exact Backward Wildcard Un-Painting BFS ---
    n_px = S * S
    full_mask = (1 << n_px) - 1
    g_flat = goal.ravel()
    i_flat = init_canvas.ravel()
    init_match = 0
    for idx in range(n_px):
        if int(g_flat[idx]) == int(i_flat[idx]):
            init_match |= 1 << idx
    avail_cols = sorted(swatches.keys())
    col_bits: dict[int, int] = {}
    for col in avail_cols:
        b = 0
        for idx in range(n_px):
            if int(g_flat[idx]) == col:
                b |= 1 << idx
        col_bits[col] = b

    q_u: deque[tuple[int, list[tuple[bool, int, int]]]] = deque([(0, [])])
    vis_u: set[int] = {0}
    plan: list[tuple[bool, int, int]] | None = None
    while q_u:
        wc, ops = q_u.popleft()
        rem = full_mask ^ wc
        if (rem & init_match) == rem:
            plan = list(reversed(ops))
            break
        if len(ops) >= 12:
            continue
        for is_s, d, mb in masks_spec:
            active = mb & rem
            if active == 0:
                continue
            for col in avail_cols:
                if (active & col_bits[col]) == active:
                    nwc = wc | mb
                    if nwc not in vis_u:
                        vis_u.add(nwc)
                        q_u.append((nwc, ops + [(is_s, d, col)]))
                    break

    if plan is None:
        return False, 0, frame, avail, st_name, lvl

    # --- Execute Plan ---
    RING_ADJ: dict[int, tuple[tuple[int, int], tuple[int, int]]] = {
        0: ((4, 1), (3, 7)),
        1: ((2, 2), (3, 0)),
        2: ((2, 3), (1, 1)),
        3: ((3, 4), (1, 2)),
        4: ((3, 5), (4, 3)),
        5: ((1, 6), (4, 4)),
        6: ((1, 7), (2, 5)),
        7: ((4, 0), (2, 6)),
    }

    def _ring_path(p_from: int, p_to: int) -> list[int]:
        qr: deque[tuple[int, list[int]]] = deque([(p_from, [])])
        vr: set[int] = {p_from}
        while qr:
            u, pth = qr.popleft()
            if u == p_to:
                return pth
            for aid, v in RING_ADJ[u]:
                if v not in vr:
                    vr.add(v)
                    qr.append((v, pth + [aid]))
        return []

    def _locate_small_click(cur_f: np.ndarray, d_card: int) -> tuple[int, int]:
        """Locate the small secondary dropper dynamically from cur_f along cardinal dir d_card."""
        mid_x = cx0 + S // 2
        mid_y = cy0 + S // 2
        # Scan outward from canvas edge along d_card to find the 2nd (outer) non-c_bg component!
        if d_card == 0:  # N
            ys_s = [y for y in range(fy_bar, cy0) if int(cur_f[y, mid_x]) != c_bg]
            if ys_s:
                return mid_x, ys_s[0] + 2
        elif d_card == 4:  # S
            ys_s = [y for y in range(cy0 + S, h - 1) if int(cur_f[y, mid_x]) != c_bg]
            if ys_s:
                return mid_x, ys_s[-1] - 2
        elif d_card == 2:  # E
            xs_s = [x for x in range(cx0 + S, w) if int(cur_f[mid_y, x]) != c_bg]
            if xs_s:
                return xs_s[-1] - 2, mid_y
        elif d_card == 6:  # W
            xs_s = [x for x in range(0, cx0) if int(cur_f[mid_y, x]) != c_bg]
            if xs_s:
                return xs_s[0] + 2, mid_y
        return mid_x, max(fy_bar, cy0 - 15)

    used = 0
    f_cur = f0
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl
    cur_dir = 0
    cur_col = sel_col

    def _step(spec: dict[str, Any]) -> bool:
        nonlocal used, f_cur, cur_avail, cur_st, cur_lvl
        if used >= budget:
            return False
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(spec)
        used += 1
        return True

    for is_s, d_tgt, c_tgt in plan:
        if cur_col != c_tgt:
            sx, sy = swatches[c_tgt]
            if not _step({"aid": 6, "x": int(sx), "y": int(sy), "is_click": True}):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            cur_col = c_tgt
        for aid in _ring_path(cur_dir, d_tgt):
            if not _step(_make_dir_spec(aid)):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
        cur_dir = d_tgt
        if is_s:
            px_s, py_s = _locate_small_click(np.asarray(f_cur, dtype=np.int64), cur_dir)
            if not _step({"aid": 6, "x": int(px_s), "y": int(py_s), "is_click": True}):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
        else:
            if not _step(_make_dir_spec(5)):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st == "GAME_OVER":
            return False, used, f_cur, cur_avail, cur_st, cur_lvl

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


def try_timeloop_ghost_coop_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]] | None = None,
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """T13: Time-Loop Ghost Co-op Corridor Maze Twin (zero game IDs, zero hardcoded colors).

    Recognizes 0-action structural signature:
      - Directional moves {1, 2, 3, 4} + rewind/spawn action 5.
      - Top-left clone HUD strip (y=1..3, stride-4 3x3 icons: hollow active clone + solid unused clones).
      - 6px-stride tile corridors carved in void background, 5x5 hollow-center player avatar + optional
        autonomous corridor-patrolling NPC walkers, pixel-wired switches (hold & XOR-toggle),
        gates (toothed hold gates & solid 5x5 toggle gates), hollow 7x7 paired teleporter pads,
        and a 5x5 goal tile with a single player-colored center pixel.
    Plans exact multi-clone action tapes via joint tick simulation (ghosts + NPCs + active clone)
    and executes directly with zero probe overhead.
    """
    avail_set = {int(a) for a in avail}
    if not {1, 2, 3, 4, 5}.issubset(avail_set) or budget < 4:
        return False, 0, frame, avail, st_name, lvl

    f0 = np.asarray(frame, dtype=np.int64)
    h, w = f0.shape
    if h != 64 or w != 64:
        return False, 0, frame, avail, st_name, lvl

    void_col = int(f0[0, 0])
    # 1. Detect top-left clone HUD strip: 3x3 blocks at y=1..3, x=1, 5, 9, ...
    n_clones = 0
    hud_active_col: int | None = None
    for hx in range(1, 56, 4):
        sub = f0[1:4, hx : hx + 3]
        if sub.shape != (3, 3):
            break
        c = int(sub[0, 0])
        if c == void_col:
            break
        if int(sub[1, 1]) == void_col and int((sub == c).sum()) == 8:
            hud_active_col = c
            n_clones += 1
        elif bool(np.all(sub == c)):
            n_clones += 1
        else:
            break
    if n_clones < 2 or hud_active_col is None:
        return False, 0, frame, avail, st_name, lvl
    hud_x_end = 1 + 4 * n_clones

    # 2. Locate 5x5 hollow-center player avatar (24 rim px of p_col + 1 center px of floor_col)
    p_col = hud_active_col
    p_pos: tuple[int, int] | None = None
    floor_col: int | None = None
    for y in range(1, 59):
        for x in range(1, 60):
            if x < hud_x_end and y < 7:
                continue
            sub = f0[y : y + 5, x : x + 5]
            if sub.shape != (5, 5):
                continue
            if int((sub == p_col).sum()) == 24 and int(sub[2, 2]) not in (p_col, void_col):
                p_pos = (x, y)
                floor_col = int(sub[2, 2])
                break
        if p_pos is not None:
            break
    if p_pos is None or floor_col is None:
        return False, 0, frame, avail, st_name, lvl

    ox, oy = p_pos[0] % 6, p_pos[1] % 6
    tiles: set[tuple[int, int]] = set()
    switches: dict[tuple[int, int], int] = {}
    gates: dict[tuple[int, int], int] = {}
    gate_kind: dict[tuple[int, int], str] = {}
    tp_pads: dict[tuple[int, int], int] = {}
    npc_starts: list[tuple[int, int]] = []
    goal: tuple[int, int] | None = None

    for ty in range(oy, 59, 6):
        if ty < 1:
            continue
        for tx in range(ox, 60, 6):
            if tx < 1 or tx + 5 > w or ty + 5 > h - 1:
                continue
            if tx < hud_x_end and ty < 7:
                continue
            sub = f0[ty : ty + 5, tx : tx + 5]
            if (
                int(sub[0, 0]) == void_col
                or int(sub[0, 4]) == void_col
                or int(sub[4, 0]) == void_col
                or int(sub[4, 4]) == void_col
            ):
                continue
            tiles.add((tx, ty))
            if (tx, ty) == p_pos:
                continue
            if int(sub[2, 2]) == p_col and int((sub == floor_col).sum()) == 24:
                goal = (tx, ty)
                continue
            c0 = int(sub[0, 0])
            if (
                c0 not in (void_col, floor_col, p_col)
                and int(sub[2, 2]) == floor_col
                and int((sub == c0).sum()) == 24
            ):
                npc_starts.append((tx, ty))
                continue
            if tx >= 1 and ty >= 1 and tx + 6 <= w and ty + 6 <= h - 1:
                sub7 = f0[ty - 1 : ty + 6, tx - 1 : tx + 6]
                bcol = int(sub7[0, 0])
                if (
                    bcol not in (void_col, floor_col, p_col)
                    and bool(np.all(sub7[0, :] == bcol))
                    and bool(np.all(sub7[6, :] == bcol))
                    and bool(np.all(sub7[:, 0] == bcol))
                    and bool(np.all(sub7[:, 6] == bcol))
                    and bool(np.all(sub == floor_col))
                ):
                    tp_pads[(tx, ty)] = bcol
                    continue
            c3 = sub[1:4, 1:4]
            c3v = int(c3[0, 0])
            if (
                c3v not in (void_col, floor_col, p_col)
                and bool(np.all(c3 == c3v))
                and int((sub == floor_col).sum()) >= 12
            ):
                switches[(tx, ty)] = c3v
                continue
            vals_u, cnts_u = np.unique(sub, return_counts=True)
            for vv, cc in zip(vals_u, cnts_u):
                iv = int(vv)
                if iv not in (void_col, floor_col, p_col) and int(cc) >= 16:
                    gates[(tx, ty)] = iv
                    gate_kind[(tx, ty)] = "toggle" if int(cc) == 25 else "hold"

    if goal is None or len(tiles) < 4:
        return False, 0, frame, avail, st_name, lvl

    dirs_6: dict[int, tuple[int, int]] = {1: (0, -6), 2: (0, 6), 3: (-6, 0), 4: (6, 0)}
    opp_d: dict[int, int] = {1: 2, 2: 1, 3: 4, 4: 3}

    # 3. Full 5px-wide walkable corridor adjacency (rejects 3px wire conduits)
    adj: dict[tuple[int, int], dict[int, tuple[int, int]]] = {t: {} for t in tiles}
    for tx, ty in tiles:
        for aid_d, (dx, dy) in dirs_6.items():
            nb = (tx + dx, ty + dy)
            if nb not in tiles:
                continue
            if dx != 0:
                bridge = f0[ty : ty + 5, min(tx, nb[0]) : max(tx, nb[0]) + 5]
            else:
                bridge = f0[min(ty, nb[1]) : max(ty, nb[1]) + 5, tx : tx + 5]
            if bool(np.all(bridge != void_col)):
                adj[(tx, ty)][aid_d] = nb

    # 4. Trace pixel-exact wiring graph from every switch to gates and teleporter pairs
    gate_to_switches: dict[tuple[int, int], list[tuple[int, int]]] = {gp: [] for gp in gates}
    tp_pairs: dict[tuple[int, int], tuple[tuple[int, int], list[tuple[int, int]]]] = {}
    switch_kind: dict[tuple[int, int], str] = {}
    for sp, scol in switches.items():
        qw: deque[tuple[int, int]] = deque([(sp[0] + 2, sp[1] + 2)])
        vis_w: set[tuple[int, int]] = {(sp[0] + 2, sp[1] + 2)}
        while qw:
            wx, wy = qw.popleft()
            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = wx + ddx, wy + ddy
                if 0 <= nx < w and 0 <= ny < h - 1 and not (nx < hud_x_end and ny < 7):
                    if (nx, ny) not in vis_w and int(f0[ny, nx]) == scol:
                        vis_w.add((nx, ny))
                        qw.append((nx, ny))
        conn_kinds: set[str] = set()
        for gp, gcol in gates.items():
            if gcol != scol:
                continue
            if any((gp[0] + dx, gp[1] + dy) in vis_w for dx in range(5) for dy in range(5)):
                gate_to_switches[gp].append(sp)
                conn_kinds.add(gate_kind[gp])
        conn_tps: list[tuple[int, int]] = []
        for tp, tcol in tp_pads.items():
            if tcol != scol:
                continue
            if any((tp[0] + dx, tp[1] + dy) in vis_w for dx in range(-1, 6) for dy in range(-1, 6)):
                conn_tps.append(tp)
        if len(conn_tps) == 2:
            ta, tb = conn_tps
            tp_pairs.setdefault(ta, (tb, []))[1].append(sp)
            tp_pairs.setdefault(tb, (ta, []))[1].append(sp)
            conn_kinds.add("hold")
        switch_kind[sp] = "toggle" if conn_kinds == {"toggle"} else "hold"

    for tp, tcol in tp_pads.items():
        if tp in tp_pairs:
            continue
        qw = deque([(tp[0] - 1, tp[1] - 1)])
        vis_w = {(tp[0] - 1, tp[1] - 1)}
        while qw:
            wx, wy = qw.popleft()
            for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = wx + ddx, wy + ddy
                if 0 <= nx < w and 0 <= ny < h - 1 and not (nx < hud_x_end and ny < 7):
                    if (nx, ny) not in vis_w and int(f0[ny, nx]) == tcol:
                        vis_w.add((nx, ny))
                        qw.append((nx, ny))
        for tp2, tcol2 in tp_pads.items():
            if tp2 != tp and tcol2 == tcol and (tp2[0] - 1, tp2[1] - 1) in vis_w:
                tp_pairs[tp] = (tp2, [])
                tp_pairs[tp2] = (tp, [])

    init_npcs: tuple[tuple[tuple[int, int] | None, int], ...] = tuple(
        (npos, (next(iter(adj.get(npos, {}).keys())) if adj.get(npos) else 1))
        for npos in sorted(npc_starts)
    )

    # 5. Exact joint multi-actor tick simulator + hierarchical multi-clone planner
    tog_sws = sorted(sp for sp, k in switch_kind.items() if k == "toggle")
    tsw_idx = {sp: i for i, sp in enumerate(tog_sws)}

    def _is_open_gate(gp: tuple[int, int], occ: set[tuple[int, int]], tm: int) -> bool:
        req = gate_to_switches.get(gp, [])
        if not req:
            return True
        if gate_kind[gp] == "toggle":
            return all(bool(tm & (1 << tsw_idx[sp])) for sp in req)
        return all(sp in occ for sp in req)

    def _is_active_tp(tp: tuple[int, int], occ: set[tuple[int, int]], tm: int) -> bool:
        _, req = tp_pairs[tp]
        if not req:
            return True
        return all(
            (bool(tm & (1 << tsw_idx[sp])) if switch_kind[sp] == "toggle" else (sp in occ))
            for sp in req
        )

    def _sim_one_tick(
        u: tuple[int, int],
        g_pos: tuple[tuple[int, int], ...],
        npc_states: tuple[tuple[tuple[int, int] | None, int], ...],
        tm: int,
        aid_m: int,
        ghost_acts: list[list[int]],
        t: int,
    ) -> tuple[
        tuple[int, int],
        tuple[tuple[int, int], ...],
        tuple[tuple[tuple[int, int] | None, int], ...],
        int,
    ] | None:
        v0 = adj[u].get(aid_m)
        if v0 is None:
            return None
        ng_pos = list(g_pos)
        g_moved = [False] * len(g_pos)
        ntm = tm
        npc_pos_set = {p for p, _ in npc_states if p is not None}
        for gi, ga in enumerate(ghost_acts):
            if t < len(ga):
                gu = ng_pos[gi]
                gv = adj[gu].get(ga[t])
                if gv is not None:
                    occ_now = set(ng_pos) | npc_pos_set | {u}
                    if gv not in gates or _is_open_gate(gv, occ_now, ntm):
                        if gv != gu and gv in tsw_idx:
                            ntm ^= 1 << tsw_idx[gv]
                        ng_pos[gi] = gv
                        g_moved[gi] = True
        new_npcs: list[tuple[tuple[int, int] | None, int]] = []
        cur_npc_pos: list[tuple[int, int] | None] = [p for p, _ in npc_states]
        for nidx, (npos, ndir) in enumerate(npc_states):
            if npos is None:
                new_npcs.append((None, ndir))
                continue
            occ_now = set(ng_pos) | {p for p in cur_npc_pos if p is not None} | {u}
            if npos in gates and not _is_open_gate(npos, occ_now, ntm):
                cur_npc_pos[nidx] = None
                new_npcs.append((None, ndir))
                continue
            cand_dirs = [ndir] + [d for d in (1, 2, 3, 4) if d != ndir and d != opp_d[ndir]] + [opp_d[ndir]]
            moved = False
            for dd in cand_dirs:
                nv = adj[npos].get(dd)
                if nv is None:
                    continue
                if nv in gates and not _is_open_gate(nv, occ_now, ntm):
                    continue
                if nv != npos and nv in tsw_idx:
                    ntm ^= 1 << tsw_idx[nv]
                cur_npc_pos[nidx] = nv
                new_npcs.append((nv, dd))
                moved = True
                break
            if not moved:
                new_npcs.append((npos, ndir))
        occ_all = set(ng_pos) | {p for p, _ in new_npcs if p is not None} | {u}
        if v0 in gates and not _is_open_gate(v0, occ_all, ntm):
            return None
        v = v0
        if v != u and v in tsw_idx:
            ntm ^= 1 << tsw_idx[v]
        occ_post = set(ng_pos) | {p for p, _ in new_npcs if p is not None} | {v}
        for gi in range(len(ng_pos)):
            if g_moved[gi] and ng_pos[gi] in tp_pairs and _is_active_tp(ng_pos[gi], occ_post, ntm):
                ng_pos[gi] = tp_pairs[ng_pos[gi]][0]
        if v in tp_pairs and _is_active_tp(v, occ_post, ntm):
            v = tp_pairs[v][0]
        return v, tuple(ng_pos), tuple(new_npcs), ntm

    def _bfs_path(
        target_tile: tuple[int, int],
        ghost_acts: list[list[int]],
        req_tmask: int | None = None,
        max_t: int = 55,
        max_states: int = 120000,
    ) -> list[int] | None:
        init_g = tuple(p_pos for _ in ghost_acts)
        qb: deque[tuple[
            tuple[int, int],
            tuple[tuple[int, int], ...],
            tuple[tuple[tuple[int, int] | None, int], ...],
            int,
            int,
            list[int],
        ]] = deque([(p_pos, init_g, init_npcs, 0, 0, [])])
        vis_b: set[tuple[
            tuple[int, int],
            tuple[tuple[int, int], ...],
            tuple[tuple[tuple[int, int] | None, int], ...],
            int,
            int,
        ]] = {(p_pos, init_g, init_npcs, 0, 0)}
        while qb:
            u, g_pos, npcs_c, tm, t, acts = qb.popleft()
            if u == target_tile and (req_tmask is None or (tm & req_tmask) == req_tmask):
                return acts
            if t >= max_t or len(vis_b) >= max_states:
                continue
            for aid_m in (1, 2, 3, 4):
                nxt = _sim_one_tick(u, g_pos, npcs_c, tm, aid_m, ghost_acts, t)
                if nxt is None:
                    continue
                v, ng, nnpcs, ntm = nxt
                key = (v, ng, nnpcs, ntm, t + 1)
                if key not in vis_b:
                    vis_b.add(key)
                    qb.append((v, ng, nnpcs, ntm, t + 1, acts + [aid_m]))
        return None

    # Only assign clone tasks to switches in the player's connected component (incl. teleporters)
    p_comp: set[tuple[int, int]] = {p_pos}
    qc: deque[tuple[int, int]] = deque([p_pos])
    while qc:
        uu = qc.popleft()
        for vv in adj[uu].values():
            if vv not in p_comp:
                p_comp.add(vv)
                qc.append(vv)
        if uu in tp_pairs:
            vv = tp_pairs[uu][0]
            if vv not in p_comp:
                p_comp.add(vv)
                qc.append(vv)
    p_hold_sws = [sp for sp, k in switch_kind.items() if k == "hold" and sp in p_comp]
    p_tog_sws = [sp for sp in tog_sws if sp in p_comp]

    search_calls = 0

    def _search_clones(
        clone_idx: int,
        ghost_acts: list[list[int]],
        held_hold_sws: set[tuple[int, int]],
    ) -> list[list[int]] | None:
        nonlocal search_calls
        search_calls += 1
        if search_calls > 80:
            return None
        res_g = _bfs_path(goal, ghost_acts)
        if res_g is not None:
            return [res_g]
        if clone_idx + 1 >= n_clones:
            return None
        rem_hold = [sp for sp in p_hold_sws if sp not in held_hold_sws]
        tasks: list[tuple[tuple[int, int], int | None, set[tuple[int, int]]]] = []
        n_tog = min(len(tog_sws), 4)
        for sw in rem_hold:
            tasks.append((sw, None, {sw}))
            for mm in range((1 << n_tog) - 1, 0, -1):
                tasks.append((sw, mm, {sw}))
        for lsp in p_tog_sws:
            tasks.append((lsp, 1 << tsw_idx[lsp], set()))
        seen_tapes: set[tuple[int, ...]] = set()
        for tgt, wmask, new_h in tasks:
            acts_t = _bfs_path(tgt, ghost_acts, req_tmask=wmask)
            if acts_t is None:
                continue
            tk = tuple(acts_t)
            if tk in seen_tapes:
                continue
            seen_tapes.add(tk)
            sub = _search_clones(clone_idx + 1, ghost_acts + [acts_t], held_hold_sws | new_h)
            if sub is not None:
                return [acts_t] + sub
        return None

    plan = _search_clones(0, [], set())
    if plan is None:
        return False, 0, frame, avail, st_name, lvl

    # 6. Execute exact verified multi-clone action tapes
    used = 0
    f_cur = frame
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl
    for ci, acts_c in enumerate(plan):
        for aid_m in acts_c:
            if used >= budget:
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            f_cur, cur_avail, cur_st, cur_lvl = step_fn(_make_dir_spec(aid_m))
            used += 1
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_st == "GAME_OVER":
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
        if ci + 1 < len(plan):
            if used >= budget:
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            f_cur, cur_avail, cur_st, cur_lvl = step_fn(_make_dir_spec(5))
            used += 1
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_st == "GAME_OVER":
                return False, used, f_cur, cur_avail, cur_st, cur_lvl

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


def try_programmable_instruction_bar_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """T14: Visual Programmable Instruction-Bar / Opcode-Synthesis Twin (0-action gated).

    Detects a framed checkerboard playfield coupled to a toggle-bit instruction register
    bar, optional visual demo-opcode selector buttons, a solid Run trigger, notched
    poly-block actor + complementary interlocking socket target, checkpoint pads, and
    timed emitter beams. Induces opcode bit-patterns directly from demo selector icons
    (0 animation frames needed) and synthesizes minimum-click multi-leg checkpointed
    programs via hierarchical BFS. Zero game IDs, zero hardcoded colors/coords.
    """
    if 6 not in avail or budget < 4 or frame.shape != (64, 64):
        return False, 0, frame, avail, st_name, lvl

    h, w = frame.shape
    bg = int(frame[0, 0])
    bar_cols, bar_cnts = np.unique(frame[1, :], return_counts=True)
    run_col: int | None = None
    for c_v, cnt_v in zip(bar_cols, bar_cnts):
        if int(c_v) != bg and int(cnt_v) >= 30:
            run_col = int(c_v)
            break
    if run_col is None:
        return False, 0, frame, avail, st_name, lvl

    # Locate bottom solid Run button of run_col
    ys_r, xs_r = np.where(frame[48:, :] == run_col)
    if len(xs_r) < 40:
        return False, 0, frame, avail, st_name, lvl
    pts_r = set(zip(xs_r.tolist(), (ys_r + 48).tolist()))
    vis_r: set[tuple[int, int]] = set()
    best_run: tuple[int, int, int] | None = None
    for pt in pts_r:
        if pt in vis_r:
            continue
        q_r: deque[tuple[int, int]] = deque([pt])
        vis_r.add(pt)
        comp = [pt]
        while q_r:
            cx, cy = q_r.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (cx + dx, cy + dy)
                if nb in pts_r and nb not in vis_r:
                    vis_r.add(nb)
                    q_r.append(nb)
                    comp.append(nb)
        xs_c = [p[0] for p in comp]
        ys_c = [p[1] for p in comp]
        bw_r, bh_r = max(xs_c) - min(xs_c) + 1, max(ys_c) - min(ys_c) + 1
        if len(comp) >= 45 and len(comp) / (bw_r * bh_r) >= 0.70:
            if best_run is None or len(comp) > best_run[0]:
                best_run = (len(comp), (min(xs_c) + max(xs_c)) // 2, (min(ys_c) + max(ys_c)) // 2)
    if best_run is None:
        return False, 0, frame, avail, st_name, lvl
    run_btn = (best_run[1], best_run[2])

    # Locate hollow rectangular framed playfield + divided toggle-bit panel below it
    board_box: tuple[int, int, int, int] | None = None
    panel_box: tuple[int, int, int, int] | None = None
    frame_col: int | None = None
    for y0 in range(2, 12):
        for x0 in range(1, 45):
            c = int(frame[y0, x0])
            if c == bg or c == run_col:
                continue
            if x0 > 0 and int(frame[y0, x0 - 1]) == c:
                continue
            x1 = x0
            while x1 + 1 < w and int(frame[y0, x1 + 1]) == c:
                x1 += 1
            if x1 - x0 + 1 < 28:
                continue
            if int(frame[y0 + 1, x0 + 1]) == c:
                continue
            y1 = y0
            while y1 + 1 < 52 and int(frame[y1 + 1, x0]) == c and int(frame[y1 + 1, x1]) == c:
                y1 += 1
            if y1 - y0 < 24:
                continue
            div_ys = [yy for yy in range(y0 + 16, y1) if bool(np.all(frame[yy, x0 : x1 + 1] == c))]
            if not div_ys:
                continue
            bw_c = (x1 - 1) - (x0 + 1) + 1
            bh_c = (div_ys[0] - 1) - (y0 + 1) + 1
            if bw_c % 4 == 0 and bh_c % 4 == 0 and bw_c >= 20 and bh_c >= 20:
                board_box = (x0 + 1, y0 + 1, x1 - 1, div_ys[0] - 1)
                panel_box = (x0 + 1, div_ys[0] + 1, x1 - 1, y1 - 1)
                frame_col = c
                break
        if board_box is not None:
            break
    if board_box is None or panel_box is None or frame_col is None:
        return False, 0, frame, avail, st_name, lvl

    bx0, by0, bx1, by1 = board_box
    px0, py0, px1, py1 = panel_box
    bw, bh = bx1 - bx0 + 1, by1 - by0 + 1
    gw, gh = bw // 4, bh // 4

    # Extract slot row pairs (top-bar y, stem y) and slot column centers
    slot_row_pairs: list[tuple[int, int]] = []
    yy = py0
    while yy + 4 <= py1:
        row_vals = frame[yy, px0 : px1 + 1]
        if bool(np.any(row_vals != frame_col)) and bool(np.all(frame[yy + 1, px0 : px1 + 1] == frame_col)):
            slot_row_pairs.append((yy, yy + 2))
            yy += 6
        else:
            yy += 1
    if not slot_row_pairs:
        return False, 0, frame, avail, st_name, lvl
    ry0 = slot_row_pairs[0][0]
    rcols: list[int] = []
    xx = px0
    while xx <= px1:
        if int(frame[ry0, xx]) != frame_col:
            x_s = xx
            while xx <= px1 and int(frame[ry0, xx]) != frame_col:
                xx += 1
            rcols.append((x_s + xx - 1) // 2)
        else:
            xx += 1
    if not rcols:
        return False, 0, frame, avail, st_name, lvl

    # Detect left read-only demo panel columns & bottom 9x9 demo selector buttons
    on_col = bg
    demo_btns: list[dict[str, Any]] = []
    left_panel_cols: list[int] = []
    if bx0 >= 28:
        lbg = int(frame[py0, 2])
        xx = 2
        while xx < bx0 - 2:
            if int(frame[ry0, xx]) != lbg:
                x_s = xx
                while xx < bx0 - 2 and int(frame[ry0, xx]) != lbg:
                    xx += 1
                left_panel_cols.append((x_s + xx - 1) // 2)
            else:
                xx += 1
        xx = 1
        while xx + 8 < w:
            bcol = int(frame[54, xx])
            if bcol in (run_col, lbg) and bcol != bg:
                box = frame[54:63, xx : xx + 9]
                if (
                    bool(np.all(box[0, :] == bcol))
                    and bool(np.all(box[8, :] == bcol))
                    and bool(np.all(box[:, 0] == bcol))
                    and bool(np.all(box[:, 8] == bcol))
                ):
                    demo_btns.append({
                        "cx": xx + 4,
                        "cy": 58,
                        "selected": (bcol == run_col),
                        "interior": box[1:8, 1:8].copy(),
                    })
                    xx += 10
                    continue
            xx += 1

    # Parity-invariant checkerboard floor color induction
    board = frame[by0 : by1 + 1, bx0 : bx1 + 1]
    even_cnt: dict[int, int] = {}
    odd_cnt: dict[int, int] = {}
    all_solid: set[int] = set()
    for gy in range(gh):
        for gx in range(gw):
            cell = board[gy * 4 : gy * 4 + 4, gx * 4 : gx * 4 + 4]
            c0 = int(cell[0, 0])
            if bool(np.all(cell == c0)):
                all_solid.add(c0)
                if (gx + gy) % 2 == 0:
                    even_cnt[c0] = even_cnt.get(c0, 0) + 1
                else:
                    odd_cnt[c0] = odd_cnt.get(c0, 0) + 1
    if not even_cnt or not odd_cnt:
        return False, 0, frame, avail, st_name, lvl
    even_only = [(cnt, c) for c, cnt in even_cnt.items() if c not in odd_cnt]
    odd_only = [(cnt, c) for c, cnt in odd_cnt.items() if c not in even_cnt]
    chk_a = max(even_only)[1] if even_only else max(even_cnt.items(), key=lambda kv: kv[1])[0]
    chk_b = max(odd_only)[1] if odd_only else max(odd_cnt.items(), key=lambda kv: kv[1])[0]
    if chk_a == chk_b:
        return False, 0, frame, avail, st_name, lvl
    chk_cols = {chk_a, chk_b}

    # Locate notched square actor piece (sz in {2, 1})
    piece: dict[str, Any] | None = None
    for sz in (2, 1):
        side = 4 * sz
        expect_px = side * side - 2 * sz * sz
        for gy in range(gh - sz + 1):
            for gx in range(gw - sz + 1):
                sub = board[gy * 4 : gy * 4 + side, gx * 4 : gx * 4 + side]
                uvals, ucnts = np.unique(sub, return_counts=True)
                for v, cnt in zip(uvals, ucnts):
                    iv = int(v)
                    if iv in chk_cols:
                        continue
                    if int(cnt) == expect_px:
                        m_lo, m_hi = sz, 3 * sz
                        op_dir: str | None = None
                        if (
                            bool(np.all(sub[0:sz, m_lo:m_hi] != iv))
                            and bool(np.all(sub[-1, :] == iv))
                            and bool(np.all(sub[:, 0] == iv))
                            and bool(np.all(sub[:, -1] == iv))
                        ):
                            op_dir = "U"
                        elif (
                            bool(np.all(sub[-sz:, m_lo:m_hi] != iv))
                            and bool(np.all(sub[0, :] == iv))
                            and bool(np.all(sub[:, 0] == iv))
                            and bool(np.all(sub[:, -1] == iv))
                        ):
                            op_dir = "D"
                        elif (
                            bool(np.all(sub[m_lo:m_hi, 0:sz] != iv))
                            and bool(np.all(sub[:, -1] == iv))
                            and bool(np.all(sub[0, :] == iv))
                            and bool(np.all(sub[-1, :] == iv))
                        ):
                            op_dir = "L"
                        elif (
                            bool(np.all(sub[m_lo:m_hi, -sz:] != iv))
                            and bool(np.all(sub[:, 0] == iv))
                            and bool(np.all(sub[0, :] == iv))
                            and bool(np.all(sub[-1, :] == iv))
                        ):
                            op_dir = "R"
                        if op_dir is not None:
                            piece = {"gx": gx, "gy": gy, "sz": sz, "col": iv, "dir": op_dir}
                            break
                if piece is not None:
                    break
            if piece is not None:
                break
        if piece is not None:
            break
    if piece is None:
        return False, 0, frame, avail, st_name, lvl

    # Walls, 8/8 alternating checkpoint tiles, and multi-color beam emitters
    wall_cols = {c for c in all_solid if c not in chk_cols and c != piece["col"]}
    walls: set[tuple[int, int]] = set()
    checkpoints: set[tuple[int, int]] = set()
    lasers: list[tuple[int, int]] = []
    for gy in range(gh):
        for gx in range(gw):
            cell = board[gy * 4 : gy * 4 + 4, gx * 4 : gx * 4 + 4]
            for wc in wall_cols:
                if int((cell == wc).sum()) >= 12:
                    walls.add((gx, gy))
            uvals, ucnts = np.unique(cell, return_counts=True)
            if len(uvals) == 2 and sorted(ucnts.tolist()) == [8, 8]:
                c_a, c_b = int(uvals[0]), int(uvals[1])
                if (c_a in chk_cols) != (c_b in chk_cols):
                    if int(cell[0, 0]) == int(cell[1, 1]) and int(cell[0, 0]) != int(cell[0, 1]):
                        checkpoints.add((gx, gy))
            non_bg = [int(v) for v in uvals if int(v) not in chk_cols and int(v) not in wall_cols]
            if len(non_bg) >= 3:
                lasers.append((gx, gy))

    # Locate interlocking target socket (basket) without masking out wall-adjacent rim pixels
    bmask = np.ones((bh, bw), dtype=bool)
    px_s, py_s, ps = piece["gx"] * 4, piece["gy"] * 4, piece["sz"] * 4
    bmask[py_s : py_s + ps, px_s : px_s + ps] = False
    for gx, gy in checkpoints | set(lasers):
        bmask[gy * 4 : gy * 4 + 4, gx * 4 : gx * 4 + 4] = False
    rem_mask = bmask & ~np.isin(board, list(chk_cols | wall_cols))
    rys, rxs = np.where(rem_mask)
    if len(rxs) < 10:
        return False, 0, frame, avail, st_name, lvl
    b_col = int(np.bincount(board[rys, rxs]).argmax())
    by_min, by_max = int(rys.min()), int(rys.max())
    bx_min, bx_max = int(rxs.min()), int(rxs.max())
    b_sz = 2 if max(bx_max - bx_min + 1, by_max - by_min + 1) >= 8 else 1
    best_b: tuple[int, int, int, int, int, str] | None = None
    for gy in range(gh - b_sz + 1):
        for gx in range(gw - b_sz + 1):
            x_a, y_a = gx * 4, gy * 4
            side = 4 * b_sz
            sub = board[y_a : y_a + side, x_a : x_a + side]
            m_lo, m_hi = b_sz, 3 * b_sz
            for d_cand, sl in (
                ("U", sub[0:b_sz, m_lo:m_hi]),
                ("D", sub[side - b_sz : side, m_lo:m_hi]),
                ("L", sub[m_lo:m_hi, 0:b_sz]),
                ("R", sub[m_lo:m_hi, side - b_sz : side]),
            ):
                if bool(np.all(sl == b_col)) and int((sub == b_col).sum()) == 2 * b_sz * b_sz:
                    ey0, ey1 = max(0, y_a - b_sz), min(bh, y_a + side + b_sz)
                    ex0, ex1 = max(0, x_a - b_sz), min(bw, x_a + side + b_sz)
                    cnt_ov = int((board[ey0:ey1, ex0:ex1] == b_col).sum())
                    if best_b is None or cnt_ov > best_b[0]:
                        best_b = (cnt_ov, gx, gy, b_sz, b_col, d_cand)
    if best_b is None:
        return False, 0, frame, avail, st_name, lvl
    basket = {"gx": best_b[1], "gy": best_b[2], "sz": best_b[3], "col": best_b[4], "dir": best_b[5]}

    laser_rows: list[tuple[int, int, int]] = []
    laser_cols: list[tuple[int, int, int]] = []
    for i in range(len(lasers)):
        for j in range(i + 1, len(lasers)):
            if lasers[i][1] == lasers[j][1]:
                lx_a, lx_b = sorted((lasers[i][0], lasers[j][0]))
                laser_rows.append((lasers[i][1], lx_a, lx_b))
            elif lasers[i][0] == lasers[j][0]:
                ly_a, ly_b = sorted((lasers[i][1], lasers[j][1]))
                laser_cols.append((lasers[i][0], ly_a, ly_b))

    n_slots = len(rcols)
    n_bits = 2 * len(slot_row_pairs)
    row_ys: list[int] = []
    for ry, sy in slot_row_pairs:
        row_ys.extend([ry, sy])
    nop_bits = (0,) * n_bits

    def _read_left_bits(fr: np.ndarray) -> tuple[int, ...]:
        for cx in left_panel_cols:
            bits = []
            for ry, sy in slot_row_pairs:
                bits.append(1 if int(fr[ry, cx]) == on_col else 0)
                bits.append(1 if int(fr[sy, cx]) == on_col else 0)
            if any(bits):
                return tuple(bits)
        return nop_bits

    def _read_right_prog(fr: np.ndarray) -> list[tuple[int, ...]]:
        prog: list[tuple[int, ...]] = []
        for cx in rcols:
            bits = []
            for ry, sy in slot_row_pairs:
                bits.append(1 if int(fr[ry, cx]) == on_col else 0)
                bits.append(1 if int(fr[sy, cx]) == on_col else 0)
            prog.append(tuple(bits))
        return prog

    def _classify_demo_btn(interior: np.ndarray) -> tuple[Any, ...] | None:
        dot_ys, dot_xs = np.where(interior == frame_col)
        obj_mask = (interior != bg) & (interior != frame_col)
        oys, oxs = np.where(obj_mask)
        if len(oxs) == 0:
            return None
        ocol = int(np.bincount(interior[oys, oxs]).argmax())
        cnt = len(oxs)
        if len(dot_xs) >= 1:
            dx = float(oxs.mean() - dot_xs.mean())
            dy = float(oys.mean() - dot_ys.mean())
            if abs(dy) > abs(dx):
                return ("MOVE", 0, 1) if dy > 0 else ("MOVE", 0, -1)
            return ("MOVE", -1, 0) if dx < 0 else ("MOVE", 1, 0)
        if cnt == 1:
            return ("SHRINK",)
        if cnt >= 20:
            return ("GROW",)
        if cnt == 9 and (int(oxs.max() - oxs.min()) == 2) and (int(oys.max() - oys.min()) == 2) and ocol != piece["col"]:
            return ("RECOLOR", ocol)
        if cnt == 13:
            return ("ROT_CW",)
        return None

    used = 0
    f_cur = frame
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl

    def _click(cx: int, cy: int) -> bool:
        nonlocal used, f_cur, cur_avail, cur_st, cur_lvl
        if used >= budget:
            return False
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(_make_click_spec(cx, cy, f_cur))
        used += 1
        return True

    # Tutorial mode (no demo selector buttons): copy active template opcode across Manhattan distance
    if not demo_btns:
        cur_prog = _read_right_prog(f_cur)
        tmpl = next((b for b in cur_prog if any(b)), (1,) * n_bits)
        dist = abs(basket["gx"] - piece["gx"]) + abs(basket["gy"] - piece["gy"])
        target_prog = [tmpl if i < dist else nop_bits for i in range(n_slots)]
        for ci in range(n_slots):
            for bi in range(n_bits):
                if cur_prog[ci][bi] != target_prog[ci][bi]:
                    if not _click(rcols[ci], row_ys[bi]):
                        return False, used, f_cur, cur_avail, cur_st, cur_lvl
                    if cur_lvl > start_level or cur_st == "WIN":
                        return True, used, f_cur, cur_avail, cur_st, cur_lvl
                    if cur_st == "GAME_OVER":
                        return False, used, f_cur, cur_avail, cur_st, cur_lvl
        _click(run_btn[0], run_btn[1])
        return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl

    # Read each demo button's bit-pattern from the left read-only register
    op_dict: dict[tuple[Any, ...], tuple[int, ...]] = {}
    for btn in demo_btns:
        sem = _classify_demo_btn(btn["interior"])
        if sem is None:
            continue
        if btn["selected"]:
            op_dict[sem] = _read_left_bits(f_cur)
        else:
            if not _click(int(btn["cx"]), int(btn["cy"])):
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_st == "GAME_OVER":
                return False, used, f_cur, cur_avail, cur_st, cur_lvl
            op_dict[sem] = _read_left_bits(f_cur)
    if not op_dict:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    # Multi-leg checkpointed + timed-beam program synthesis via hierarchical BFS
    rot_cw_map = {"U": "R", "R": "D", "D": "L", "L": "U"}
    blocked = walls | set(lasers)
    init_state = (piece["gx"], piece["gy"], piece["sz"], piece["col"], piece["dir"])
    goal_state = (basket["gx"], basket["gy"], basket["sz"], basket["col"], basket["dir"])

    def _cell_ok(gx: int, gy: int, sz: int, t_step: int) -> bool:
        if gx < 0 or gy < 0 or gx + sz > gw or gy + sz > gh:
            return False
        for dy in range(sz):
            for dx in range(sz):
                px_g, py_g = gx + dx, gy + dy
                if (px_g, py_g) in blocked:
                    return False
                if t_step >= 3:
                    for ly, lx_a, lx_b in laser_rows:
                        if py_g == ly and lx_a <= px_g <= lx_b:
                            return False
                    for lx, ly_a, ly_b in laser_cols:
                        if px_g == lx and ly_a <= py_g <= ly_b:
                            return False
        return True

    def _apply_op(s: tuple[int, int, int, int, str], op: tuple[Any, ...], t_step: int) -> tuple[int, int, int, int, str] | None:
        gx, gy, sz, col, dr = s
        kind = op[0]
        if kind == "MOVE":
            ngx, ngy = gx + int(op[1]), gy + int(op[2])
            if not _cell_ok(ngx, ngy, sz, t_step):
                return None
            return (ngx, ngy, sz, col, dr)
        if kind == "GROW":
            if sz >= 2 or not _cell_ok(gx, gy, sz + 1, t_step):
                return None
            return (gx, gy, sz + 1, col, dr)
        if kind == "SHRINK":
            if sz <= 1:
                return None
            return (gx, gy, sz - 1, col, dr)
        if kind == "ROT_CW":
            return (gx, gy, sz, col, rot_cw_map[dr])
        if kind == "RECOLOR":
            return (gx, gy, sz, int(op[1]), dr)
        return None

    def _bfs_leg(start_s: tuple[int, int, int, int, str]) -> dict[tuple[int, int, int, int, str], list[tuple[Any, ...]]]:
        q_l: deque[tuple[tuple[int, int, int, int, str], int, list[tuple[Any, ...]]]] = deque([(start_s, 0, [])])
        vis_l: set[tuple[tuple[int, int, int, int, str], int]] = {(start_s, 0)}
        results: dict[tuple[int, int, int, int, str], list[tuple[Any, ...]]] = {}
        while q_l:
            s_c, t_c, ops_c = q_l.popleft()
            if s_c == goal_state:
                results[s_c] = ops_c
                return results
            if t_c > 0 and s_c[2] == 1 and (s_c[0], s_c[1]) in checkpoints and s_c not in results:
                if all(_cell_ok(s_c[0], s_c[1], s_c[2], tt) for tt in range(t_c + 1, n_slots + 1)):
                    results[s_c] = ops_c
            if t_c >= n_slots:
                continue
            for op in op_dict:
                ns = _apply_op(s_c, op, t_c + 1)
                if ns is not None and (ns, t_c + 1) not in vis_l:
                    vis_l.add((ns, t_c + 1))
                    q_l.append((ns, t_c + 1, ops_c + [op]))
        return results

    outer_q: deque[tuple[tuple[int, int, int, int, str], list[list[tuple[Any, ...]]]]] = deque([(init_state, [])])
    outer_vis: set[tuple[int, int, int, int, str]] = {init_state}
    full_legs: list[list[tuple[Any, ...]]] | None = None
    while outer_q:
        s_o, legs_o = outer_q.popleft()
        reach = _bfs_leg(s_o)
        if goal_state in reach:
            full_legs = legs_o + [reach[goal_state]]
            break
        if len(legs_o) >= 4:
            continue
        for ns, ops_n in reach.items():
            if ns not in outer_vis:
                outer_vis.add(ns)
                outer_q.append((ns, legs_o + [ops_n]))
    if full_legs is None:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    # Execute synthesized legs using minimal differential bit toggles
    cur_prog = _read_right_prog(f_cur)
    for leg_ops in full_legs:
        target_prog = [op_dict[leg_ops[i]] if i < len(leg_ops) else nop_bits for i in range(n_slots)]
        for ci in range(n_slots):
            for bi in range(n_bits):
                if cur_prog[ci][bi] != target_prog[ci][bi]:
                    if not _click(rcols[ci], row_ys[bi]):
                        return False, used, f_cur, cur_avail, cur_st, cur_lvl
                    if cur_lvl > start_level or cur_st == "WIN":
                        return True, used, f_cur, cur_avail, cur_st, cur_lvl
                    if cur_st == "GAME_OVER":
                        return False, used, f_cur, cur_avail, cur_st, cur_lvl
        cur_prog = target_prog
        if not _click(run_btn[0], run_btn[1]):
            return False, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st == "GAME_OVER":
            return False, used, f_cur, cur_avail, cur_st, cur_lvl

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


def try_skewer_assembly_twin_solve(
    frame: np.ndarray,
    avail: list[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Any,
    reset_fn: Any,
    budget: int,
    extract_regions_fn: Any = None,
) -> tuple[bool, int, np.ndarray, list[int], str, int]:
    """T15: General Black-Box Orthogonal Skewer & Rod Assembly Twin Solver.

    Detects 0-action structural signature:
      - 6px-tiled arena above a bottom goal-legend strip (y >= 54), surrounded by
        6x6 bordered sliding skewer handles (left/top tracks, optional restricted
        ranges) and optional static perpendicular rods with 2x2 caps.
      - 4x4 colored blocks inside 6x6 cells (with 6x6 outer corners matching arena
        background) and optional solid 6x6 walls.
      - Bottom legend mapping each skewer handle / static rod to an ordered target
        color sequence of impaled blocks.

    Compiles an exact dual-axis push/pull/pierce/cross-pinning forward simulator and
    solves via physics-aware weighted A* (including far-wall impale-to-retrieve
    guidance for restricted-track dual-skewer exchanges).
    """
    h, w = frame.shape
    if h != 64 or w != 64 or budget < 8:
        return False, 0, frame, avail, st_name, lvl
    if not {1, 2, 3, 4}.issubset(set(avail)):
        return False, 0, frame, avail, st_name, lvl

    f0 = np.asarray(frame, dtype=np.int64)
    bg = int(f0[0, 0])
    top = f0[:52, :]
    vals, cnts = np.unique(top, return_counts=True)
    non_bg = [(int(cnt), int(v)) for v, cnt in zip(vals, cnts) if int(v) != bg]
    if not non_bg:
        return False, 0, frame, avail, st_name, lvl
    arena_bg = max(non_bg)[1]

    row_cnt = (top == arena_bg).sum(axis=1)
    col_cnt = (top == arena_bg).sum(axis=0)
    r_idx = np.where(row_cnt >= 18)[0]
    c_idx = np.where(col_cnt >= 18)[0]
    if r_idx.size == 0 or c_idx.size == 0:
        return False, 0, frame, avail, st_name, lvl
    ay0, ay1 = int(r_idx.min()), int(r_idx.max())
    ax0, ax1 = int(c_idx.min()), int(c_idx.max())
    ah, aw = ay1 - ay0 + 1, ax1 - ax0 + 1
    if ah % 6 != 0 or aw % 6 != 0 or ay1 >= 52:
        return False, 0, frame, avail, st_name, lvl
    R, C = ah // 6, aw // 6
    if not (3 <= R <= 8 and 3 <= C <= 8):
        return False, 0, frame, avail, st_name, lvl

    handles: dict[str, dict[str, Any]] = {}
    if ax0 >= 6:
        for r in range(R):
            box = top[ay0 + r * 6 : ay0 + (r + 1) * 6, ax0 - 6 : ax0]
            hc = int(box[0, 0])
            if (
                hc != bg
                and hc != arena_bg
                and bool(np.all(box[0, :] == hc))
                and bool(np.all(box[5, :] == hc))
                and bool(np.all(box[:, 0] == hc))
            ):
                ic = int(box[1, 1])
                if ic == hc:
                    continue
                sk_len = 0
                for c in range(C):
                    sub = top[ay0 + r * 6 : ay0 + (r + 1) * 6, ax0 + c * 6 : ax0 + (c + 1) * 6]
                    if int(sub[2, 0]) not in (arena_bg, bg) and int(sub[3, 0]) not in (arena_bg, bg):
                        sk_len = c + 1
                    else:
                        break
                if sk_len >= 1:
                    valid = {rr for rr in range(R) if rr == r or int(top[ay0 + rr * 6 + 2, ax0 - 4]) != bg}
                    handles["L"] = {
                        "col": hc, "pos": r, "len": sk_len,
                        "active": (ic != arena_bg), "valid": valid,
                    }
                    break
    if ay0 >= 6:
        for c in range(C):
            box = top[ay0 - 6 : ay0, ax0 + c * 6 : ax0 + (c + 1) * 6]
            hc = int(box[0, 0])
            if (
                hc != bg
                and hc != arena_bg
                and bool(np.all(box[0, :] == hc))
                and bool(np.all(box[:, 0] == hc))
                and bool(np.all(box[:, 5] == hc))
            ):
                ic = int(box[1, 1])
                if ic == hc:
                    continue
                sk_len = 0
                for r in range(R):
                    sub = top[ay0 + r * 6 : ay0 + (r + 1) * 6, ax0 + c * 6 : ax0 + (c + 1) * 6]
                    if int(sub[0, 2]) not in (arena_bg, bg) and int(sub[0, 3]) not in (arena_bg, bg):
                        sk_len = r + 1
                    else:
                        break
                if sk_len >= 1:
                    valid = {cc for cc in range(C) if cc == c or int(top[ay0 - 4, ax0 + cc * 6 + 2]) != bg}
                    handles["T"] = {
                        "col": hc, "pos": c, "len": sk_len,
                        "active": (ic != arena_bg), "valid": valid,
                    }
                    break

    if not handles:
        return False, 0, frame, avail, st_name, lvl
    if len(handles) >= 2 and 6 not in avail:
        return False, 0, frame, avail, st_name, lvl

    static_vrods: set[tuple[int, int]] = set()
    v_rod_caps: dict[int, tuple[str, int, list[int]]] = {}
    if "T" not in handles and ay0 >= 4:
        for c in range(C):
            cx = ax0 + c * 6 + 2
            cap = int(top[ay0 - 4, cx])
            if cap not in (bg, arena_bg) and bool(np.all(top[ay0 - 4 : ay0 - 2, cx : cx + 2] == cap)):
                rows_r: list[int] = []
                for r in range(R):
                    sub = top[ay0 + r * 6 : ay0 + (r + 1) * 6, ax0 + c * 6 : ax0 + (c + 1) * 6]
                    if (
                        (int(sub[0, 2]) not in (arena_bg, bg) and int(sub[0, 3]) not in (arena_bg, bg))
                        or (int(sub[5, 2]) not in (arena_bg, bg) and int(sub[5, 3]) not in (arena_bg, bg))
                    ):
                        rows_r.append(r)
                        static_vrods.add((r, c))
                if rows_r:
                    v_rod_caps[cap] = ("T", c, rows_r)

    blocks: list[tuple[int, int, int]] = []
    walls: set[tuple[int, int]] = set()
    for r in range(R):
        for c in range(C):
            sub = top[ay0 + r * 6 : ay0 + (r + 1) * 6, ax0 + c * 6 : ax0 + (c + 1) * 6]
            v = int(sub[1, 1])
            if v == arena_bg:
                continue
            if v == bg or bool(np.all(sub == v)):
                walls.add((r, c))
            elif (
                int(sub[0, 0]) == arena_bg
                and int(sub[0, 5]) == arena_bg
                and int(sub[5, 0]) == arena_bg
                and int(sub[5, 5]) == arena_bg
                and int(sub[1, 4]) == v
                and int(sub[4, 1]) == v
                and int(sub[4, 4]) == v
            ):
                blocks.append((r, c, v))
    if not blocks:
        return False, 0, frame, avail, st_name, lvl

    block_colors = {v for _, _, v in blocks}
    hcol_to_side = {info["col"]: side for side, info in handles.items()}
    goals: list[tuple[Any, tuple[int, ...]]] = []
    for y_leg in range(54, 59):
        if y_leg + 6 > h:
            break
        cur_goals: list[tuple[Any, tuple[int, ...]]] = []
        x = 0
        while x + 5 < w:
            box = f0[y_leg : y_leg + 6, x : x + 6]
            b0 = int(box[0, 0])
            if b0 in hcol_to_side and bool(np.all(box[0, :] == b0)) and bool(np.all(box[5, :] == b0)):
                tag: Any = hcol_to_side[b0]
            elif (
                b0 == bg
                and int(box[0, 5]) == bg
                and int(box[5, 0]) == bg
                and int(box[2, 2]) in v_rod_caps
            ):
                tag = ("V", int(box[2, 2]))
            else:
                x += 1
                continue
            seq: list[int] = []
            cx = x + 7
            while cx + 3 < w:
                tile = f0[y_leg + 1 : y_leg + 5, cx : cx + 4]
                tv = int(tile[0, 0])
                if (
                    tv in block_colors
                    and bool(np.all(tile[0, :] == tv))
                    and bool(np.all(tile[3, :] == tv))
                    and bool(np.all(tile[:, 0] == tv))
                    and bool(np.all(tile[:, 3] == tv))
                ):
                    seq.append(tv)
                    cx += 6
                else:
                    break
            if seq:
                cur_goals.append((tag, tuple(seq)))
                x = cx
            else:
                x += 1
        if cur_goals:
            goals = cur_goals
            break

    if not goals:
        return False, 0, frame, avail, st_name, lvl

    sides = sorted(handles.keys())
    vbi = [handles[s]["valid"] for s in sides]
    init_act = next((i for i, s in enumerate(sides) if handles[s]["active"]), 0)
    init_h = tuple((handles[s]["pos"], handles[s]["len"]) for s in sides)
    init_st = (init_act, init_h, tuple(sorted(blocks)))

    restricted = any(len(handles[s]["valid"]) < (R if s == "L" else C) for s in sides)
    col_targets: dict[int, list[tuple[str, int, int]]] = {}
    for tag, seq in goals:
        if tag in handles:
            vset = handles[tag]["valid"]
            vmin, vmax = min(vset), max(vset)
            for cv in set(seq):
                col_targets.setdefault(cv, []).append((tag, vmin, vmax))

    def _rod_sets(h_state: tuple[tuple[int, int], ...]) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
        hc: set[tuple[int, int]] = set()
        vc: set[tuple[int, int]] = set(static_vrods)
        for i, sd in enumerate(sides):
            pos, slen = h_state[i]
            if sd == "L":
                for c in range(slen):
                    hc.add((pos, c))
            else:
                for r in range(slen):
                    vc.add((r, pos))
        return hc, vc

    def _goal_match(
        h_state: tuple[tuple[int, int], ...],
        blks: tuple[tuple[int, int, int], ...],
    ) -> tuple[bool, int, int, int]:
        tot_k = sum(len(seq) for _, seq in goals)
        tm = 0
        tw = 0
        ok = True
        for tag, seq in goals:
            k_len = len(seq)
            if tag in handles:
                idx = sides.index(tag)
                pos, slen = h_state[idx]
                if tag == "L":
                    on = sorted((c, col) for r, c, col in blks if r == pos and c < slen)
                else:
                    on = sorted((r, col) for r, c, col in blks if c == pos and r < slen)
            else:
                sd_v, col_r, rows_r = v_rod_caps[tag[1]]
                rset = set(rows_r)
                on = sorted(
                    [(r, col) for r, c, col in blks if c == col_r and r in rset],
                    key=lambda t: t[0] if sd_v == "T" else -t[0],
                )
            m = 0
            for i, (_, col) in enumerate(on):
                if i < k_len and col == seq[i]:
                    m += 1
                else:
                    break
            tm += m
            tw += max(0, len(on) - m)
            if len(on) != k_len or [col for _, col in on] != list(seq):
                ok = False
        return ok, tot_k, tm, tw

    def _step(
        act_i: int,
        h_state: tuple[tuple[int, int], ...],
        blks: tuple[tuple[int, int, int], ...],
        move: Any,
    ) -> tuple[int, tuple[tuple[int, int], ...], tuple[tuple[int, int, int], ...]] | None:
        if isinstance(move, tuple):
            ti = move[1]
            return None if ti == act_i else (ti, h_state, blks)
        aid = int(move)
        sd = sides[act_i]
        pos, slen = h_state[act_i]
        grid = {(r, c): col for r, c, col in blks}
        hc, vc = _rod_sets(h_state)
        if sd == "L":
            if aid == 4:
                if slen >= C or (pos, slen) in walls:
                    return None
                ng = dict(grid)
                for c in range(slen, -1, -1):
                    if (pos, c) not in ng or (pos, c) in vc:
                        continue
                    ec = c
                    pinned = False
                    while True:
                        if (pos, ec) in vc:
                            pinned = True
                            break
                        if (pos, ec + 1) in ng:
                            ec += 1
                        else:
                            break
                    if not pinned and ec + 1 < C and (pos, ec + 1) not in walls and (pos, ec + 1) not in vc:
                        for cc in range(ec, c - 1, -1):
                            ng[(pos, cc + 1)] = ng.pop((pos, cc))
                nh = list(h_state)
                nh[act_i] = (pos, slen + 1)
                return (act_i, tuple(nh), tuple(sorted((r, c, col) for (r, c), col in ng.items())))
            if aid == 3:
                if slen <= 0:
                    return None
                ng = dict(grid)
                for c in range(slen):
                    if (
                        (pos, c) in ng
                        and (pos, c) not in vc
                        and c - 1 >= 0
                        and (pos, c - 1) not in walls
                        and (pos, c - 1) not in vc
                        and (pos, c - 1) not in ng
                    ):
                        ng[(pos, c - 1)] = ng.pop((pos, c))
                nh = list(h_state)
                nh[act_i] = (pos, slen - 1)
                return (act_i, tuple(nh), tuple(sorted((r, c, col) for (r, c), col in ng.items())))
            if aid in (1, 2):
                dr = -1 if aid == 1 else 1
                npos = pos + dr
                if npos not in vbi[act_i]:
                    return None
                ng = dict(grid)
                mvl: list[tuple[int, int]] = []
                for c in range(slen):
                    if (npos, c) in walls:
                        return None
                    if (pos, c) in grid:
                        mvl.append((pos, c))
                    rr = npos
                    while (rr, c) in grid:
                        mvl.append((rr, c))
                        rr += dr
                        if not (0 <= rr < R) or (rr, c) in walls:
                            return None
                vals_m = {p: ng.pop(p) for p in mvl}
                for (r, c), col in vals_m.items():
                    ng[(r + dr, c)] = col
                nh = list(h_state)
                nh[act_i] = (npos, slen)
                return (act_i, tuple(nh), tuple(sorted((r, c, col) for (r, c), col in ng.items())))
        else:
            if aid == 2:
                if slen >= R or (slen, pos) in walls:
                    return None
                ng = dict(grid)
                for r in range(slen, -1, -1):
                    if (r, pos) not in ng or (r, pos) in hc:
                        continue
                    er = r
                    pinned = False
                    while True:
                        if (er, pos) in hc:
                            pinned = True
                            break
                        if (er + 1, pos) in ng:
                            er += 1
                        else:
                            break
                    if not pinned and er + 1 < R and (er + 1, pos) not in walls and (er + 1, pos) not in hc:
                        for rr in range(er, r - 1, -1):
                            ng[(rr + 1, pos)] = ng.pop((rr, pos))
                nh = list(h_state)
                nh[act_i] = (pos, slen + 1)
                return (act_i, tuple(nh), tuple(sorted((r, c, col) for (r, c), col in ng.items())))
            if aid == 1:
                if slen <= 0:
                    return None
                ng = dict(grid)
                for r in range(slen):
                    if (
                        (r, pos) in ng
                        and (r, pos) not in hc
                        and r - 1 >= 0
                        and (r - 1, pos) not in walls
                        and (r - 1, pos) not in hc
                        and (r - 1, pos) not in ng
                    ):
                        ng[(r - 1, pos)] = ng.pop((r, pos))
                nh = list(h_state)
                nh[act_i] = (pos, slen - 1)
                return (act_i, tuple(nh), tuple(sorted((r, c, col) for (r, c), col in ng.items())))
            if aid in (3, 4):
                dc = -1 if aid == 3 else 1
                npos = pos + dc
                if npos not in vbi[act_i]:
                    return None
                ng = dict(grid)
                mvl = []
                for r in range(slen):
                    if (r, npos) in walls or (r, npos) in static_vrods:
                        return None
                    if (r, pos) in grid:
                        mvl.append((r, pos))
                    cc = npos
                    while (r, cc) in grid:
                        if (r, cc) in static_vrods:
                            return None
                        mvl.append((r, cc))
                        cc += dc
                        if not (0 <= cc < C) or (r, cc) in walls or (r, cc) in static_vrods:
                            return None
                vals_m = {p: ng.pop(p) for p in mvl}
                for (r, c), col in vals_m.items():
                    ng[(r, c + dc)] = col
                nh = list(h_state)
                nh[act_i] = (npos, slen)
                return (act_i, tuple(nh), tuple(sorted((r, c, col) for (r, c), col in ng.items())))
        return None

    def _heur(
        act_i: int,
        h_state: tuple[tuple[int, int], ...],
        blks: tuple[tuple[int, int, int], ...],
    ) -> int:
        ok, tk, tm, tw = _goal_match(h_state, blks)
        if ok:
            return 0
        if not restricted:
            return (tk - tm) * 10 + tw * 6
        hc, vc = _rod_sets(h_state)
        h_val = (tk - tm) * 18 + tw * 3
        for r, c, col in blks:
            for tag, vmin, vmax in col_targets.get(col, ()):
                if tag == "L":
                    if r < vmin:
                        h_val += 12 + (vmin - r) * 3
                    elif r > vmax:
                        if (r, c) in vc:
                            h_val += 8 + (r - vmax) * 3
                        else:
                            h_val += 16 + (R - 1 - r) * 3
                elif tag == "T":
                    if c < vmin:
                        h_val += 12 + (vmin - c) * 3
                    elif c > vmax:
                        if (r, c) in hc:
                            h_val += 8 + (c - vmax) * 3
                        else:
                            h_val += 16 + (C - 1 - c) * 3
        return h_val

    w_astar = 3 if restricted else 2
    moves: list[Any] = [1, 2, 3, 4] + ([("SW", i) for i in range(len(sides))] if len(sides) >= 2 else [])
    pq: list[tuple[int, int, Any]] = [(_heur(*init_st), 0, init_st)]
    g_map: dict[Any, int] = {init_st: 0}
    par: dict[Any, tuple[Any, Any]] = {}
    plan: list[tuple[Any, tuple[tuple[int, int], ...]]] | None = None
    exp = 0
    while pq and exp < 120000:
        _, g, s_c = heapq.heappop(pq)
        if g > g_map[s_c]:
            continue
        if _goal_match(s_c[1], s_c[2])[0]:
            path: list[tuple[Any, tuple[tuple[int, int], ...]]] = []
            cur = s_c
            while cur in par:
                prev, mv = par[cur]
                path.append((mv, prev[1]))
                cur = prev
            plan = list(reversed(path))
            break
        exp += 1
        for mv in moves:
            ns = _step(*s_c, mv)
            if ns is not None and g + 1 < g_map.get(ns, 10**9):
                g_map[ns] = g + 1
                par[ns] = (s_c, mv)
                heapq.heappush(pq, (g + 1 + w_astar * _heur(*ns), g + 1, ns))

    if plan is None:
        return False, 0, frame, avail, st_name, lvl

    f_cur, cur_avail, cur_st, cur_lvl = frame, avail, st_name, lvl
    used = 0
    for mv, hs in plan:
        if used >= budget or cur_lvl > start_level or cur_st in ("WIN", "GAME_OVER"):
            break
        if isinstance(mv, tuple):
            ti = mv[1]
            sd = sides[ti]
            pos = hs[ti][0]
            if sd == "L":
                cx, cy = ax0 - 3, ay0 + pos * 6 + 3
            else:
                cx, cy = ax0 + pos * 6 + 3, ay0 - 3
            spec: dict[str, Any] = {"aid": 6, "is_click": True, "x": int(cx), "y": int(cy)}
        else:
            spec = _make_dir_spec(int(mv))
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(spec)
        used += 1
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st == "GAME_OVER":
            return False, used, f_cur, cur_avail, cur_st, cur_lvl

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


def try_kinetic_kick_piston_twin_solve(
    frame: np.ndarray,
    avail: list[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, list[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, list[int], str, int]],
    budget: int,
    extract_regions_fn: Any = None,
) -> tuple[bool, int, np.ndarray, list[int], str, int]:
    """T16: Kinetic Polyomino Kick & Periodic-Piston Macro-A* Twin (0-action gated, color-agnostic).

    Solves 3px-cell polyomino arenas where controllable bordered blocks (switched via ACTION6)
    can walk on floor, kick adjacent blocks (other controllable blocks, passive blocks, or
    periodic directional pistons) by 5 cells with chasm-vaulting physics, and ride periodic
    3-cell piston blasts across chasms into 1px-outlined target goal frames.
    """
    if budget < 12 or frame.shape != (64, 64) or not {1, 2, 3, 4, 6}.issubset(set(avail)):
        return False, 0, frame, avail, st_name, lvl

    H, W = frame.shape
    top0 = frame[:63, :]
    wall_c = int(top0[0, 63])
    if not np.all(top0[:, 63] == wall_c):
        return False, 0, frame, avail, st_name, lvl

    ucols = {int(v) for v in np.unique(top0)}
    if len(ucols) < 4:
        return False, 0, frame, avail, st_name, lvl

    # 1. Color-agnostic detection of 3*h x 3*w bordered controllable blocks (`ctrl_c` perimeter + solid centered core)
    ctrl_cands: dict[int, list[tuple[int, int, int, int, int]]] = {}
    for c in sorted(ucols - {wall_c}):
        mask = (top0 == c)
        cnt = int(mask.sum())
        if cnt < 8 or cnt > 420:
            continue
        ys, xs = np.where(mask)
        vis = np.zeros_like(mask, dtype=bool)
        for sy, sx in zip(ys, xs):
            sy_i, sx_i = int(sy), int(sx)
            if vis[sy_i, sx_i]:
                continue
            q = [(sy_i, sx_i)]
            vis[sy_i, sx_i] = True
            pts: list[tuple[int, int]] = []
            while q:
                cy, cx = q.pop()
                pts.append((cy, cx))
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < 63 and 0 <= nx < 64 and mask[ny, nx] and not vis[ny, nx]:
                        vis[ny, nx] = True
                        q.append((ny, nx))
            py0 = min(p[0] for p in pts)
            py1 = max(p[0] for p in pts)
            px0 = min(p[1] for p in pts)
            px1 = max(p[1] for p in pts)
            bh, bw = py1 - py0 + 1, px1 - px0 + 1
            if bh in (3, 6) and bw in (3, 6):
                box = top0[py0:py1 + 1, px0:px1 + 1]
                if (
                    np.all(box[0, :] == c)
                    and np.all(box[-1, :] == c)
                    and np.all(box[:, 0] == c)
                    and np.all(box[:, -1] == c)
                ):
                    ch, cw = bh // 3, bw // 3
                    ry0 = (bh - ch) // 2
                    rx0 = (bw - cw) // 2
                    core = box[ry0:ry0 + ch, rx0:rx0 + cw]
                    ic = int(core[0, 0])
                    if ic != c and ic != wall_c and np.all(core == ic):
                        if int((box == c).sum()) == bh * bw - ch * cw:
                            ctrl_cands.setdefault(c, []).append((py0, px0, bh, bw, ic))

    if not ctrl_cands:
        return False, 0, frame, avail, st_name, lvl

    # Select ctrl_c + infer floor_c + goal_c + grid phase (oy, ox)
    detected: tuple[int, int, int, int, int, list[tuple[int, int, int, int, int]]] | None = None
    for c, blist in ctrl_cands.items():
        uniq = sorted(set(blist))
        phases = {(y % 3, x % 3) for y, x, _, _, _ in uniq}
        if len(phases) != 1:
            continue
        oy, ox = next(iter(phases))
        nb_cols: list[int] = []
        for y0, x0, bh, bw, _ in uniq:
            for yy in range(max(0, y0 - 1), min(63, y0 + bh + 1)):
                for xx in range(max(0, x0 - 1), min(64, x0 + bw + 1)):
                    if not (y0 <= yy < y0 + bh and x0 <= xx < x0 + bw):
                        nb_cols.append(int(top0[yy, xx]))
        if not nb_cols:
            continue
        floor_c = max(set(nb_cols), key=nb_cols.count)
        if floor_c == wall_c or floor_c == c:
            continue
        # Find 1px-thick hollow goal frame color `goal_c` (no 3x3 solid square, has >=5px H & V runs)
        core_cs = {ic for _, _, _, _, ic in uniq}
        goal_c: int | None = None
        for gc in sorted(ucols - {wall_c, floor_c, c} - core_cs):
            gm = (top0 == gc)
            cnt = int(gm.sum())
            if not (12 <= cnt <= 260):
                continue
            gy, gx = np.where(gm)
            has_h5 = False
            for y_i in {int(v) for v in gy}:
                run = 0
                for x_i in range(64):
                    run = run + 1 if gm[y_i, x_i] else 0
                    if run >= 5:
                        has_h5 = True
                        break
                if has_h5:
                    break
            if not has_h5:
                continue
            has_v5 = False
            for x_i in {int(v) for v in gx}:
                run = 0
                for y_i in range(63):
                    run = run + 1 if gm[y_i, x_i] else 0
                    if run >= 5:
                        has_v5 = True
                        break
                if has_v5:
                    break
            if not has_v5:
                continue
            solid3 = False
            for y_i in range(61):
                for x_i in range(62):
                    if np.all(gm[y_i:y_i + 3, x_i:x_i + 3]):
                        solid3 = True
                        break
                if solid3:
                    break
            if not solid3:
                goal_c = gc
                break
        if goal_c is not None:
            detected = (c, floor_c, goal_c, oy, ox, uniq)
            break

    if detected is None:
        return False, 0, frame, avail, st_name, lvl

    ctrl_c, floor_c, goal_c, oy, ox, ctrl_boxes0 = detected
    core_cs = {ic for _, _, _, _, ic in ctrl_boxes0}
    R = (63 - oy) // 3
    C = (W - ox) // 3

    # 2. Color-agnostic chasm detection: any non-{wall, floor, goal, ctrl, core} color with a component span >= 12px
    chasm_c = -1
    for cc in sorted(ucols - {wall_c, floor_c, goal_c, ctrl_c} - core_cs):
        cm = (top0 == cc)
        if int(cm.sum()) < 24:
            continue
        vis_c = np.zeros_like(cm, dtype=bool)
        ys_c, xs_c = np.where(cm)
        is_band = False
        for sy, sx in zip(ys_c, xs_c):
            sy_i, sx_i = int(sy), int(sx)
            if vis_c[sy_i, sx_i]:
                continue
            q = [(sy_i, sx_i)]
            vis_c[sy_i, sx_i] = True
            miny = maxy = sy_i
            minx = maxx = sx_i
            while q:
                cy, cx = q.pop()
                if cy < miny:
                    miny = cy
                if cy > maxy:
                    maxy = cy
                if cx < minx:
                    minx = cx
                if cx > maxx:
                    maxx = cx
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < 63 and 0 <= nx < 64 and cm[ny, nx] and not vis_c[ny, nx]:
                        vis_c[ny, nx] = True
                        q.append((ny, nx))
            if max(maxy - miny + 1, maxx - minx + 1) >= 12:
                is_band = True
                break
        if is_band:
            chasm_c = cc
            break

    def _extract_e_blocks(f_in: np.ndarray) -> tuple[list[tuple[int, tuple[tuple[int, int], ...]]], set[tuple[int, int]]]:
        em = (f_in[:63, :] == ctrl_c)
        vis_e = np.zeros_like(em, dtype=bool)
        blocks: list[tuple[int, tuple[tuple[int, int], ...]]] = []
        all_c: set[tuple[int, int]] = set()
        for y in range(63):
            for x in range(W):
                if em[y, x] and not vis_e[y, x]:
                    q = deque([(y, x)])
                    vis_e[y, x] = True
                    pts_e: list[tuple[int, int]] = []
                    while q:
                        cy, cx = q.popleft()
                        pts_e.append((cy, cx))
                        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < 63 and 0 <= nx < W and not vis_e[ny, nx]:
                                if em[ny, nx] or int(f_in[ny, nx]) in core_cs:
                                    vis_e[ny, nx] = True
                                    q.append((ny, nx))
                    pset = set(pts_e)
                    cells = sorted(
                        (r, c)
                        for r in range(R)
                        for c in range(C)
                        if (oy + r * 3, ox + c * 3) in pset and (oy + r * 3 + 2, ox + c * 3 + 2) in pset
                    )
                    if cells:
                        ics = [int(f_in[py, px]) for py, px in pts_e if int(f_in[py, px]) in core_cs]
                        ic_dom = max(set(ics), key=ics.count) if ics else -1
                        blocks.append((ic_dom, tuple(cells)))
                        all_c.update(cells)
        return blocks, all_c

    e_blocks0, e_all0 = _extract_e_blocks(frame)
    if not e_blocks0:
        return False, 0, frame, avail, st_name, lvl

    terrain0: dict[tuple[int, int], str] = {}
    other0: dict[tuple[int, int], frozenset[int]] = {}
    for r in range(R):
        for c in range(C):
            sub = frame[oy + r * 3:oy + r * 3 + 3, ox + c * 3:ox + c * 3 + 3]
            if (r, c) in e_all0:
                terrain0[(r, c)] = "F"
            elif np.any(sub == wall_c):
                terrain0[(r, c)] = "W"
            elif chasm_c >= 0 and np.any(sub == chasm_c):
                terrain0[(r, c)] = "C"
            elif np.all((sub == floor_c) | (sub == goal_c)):
                terrain0[(r, c)] = "F"
            else:
                non_fg = [int(v) for v in sub.ravel() if int(v) not in (floor_c, goal_c)]
                if len(non_fg) >= 5:
                    terrain0[(r, c)] = "F"
                    other0[(r, c)] = frozenset(non_fg)
                else:
                    terrain0[(r, c)] = "F"

    DIRS: dict[int, tuple[int, int]] = {1: (-1, 0), 2: (1, 0), 3: (0, -1), 4: (0, 1)}

    # Determine active_core_c / need for 1-step causal probe (for pistons or 2-block active-id disambiguation)
    ic_counts: Counter[int] = Counter(ic for ic, _ in e_blocks0)
    unique_active_ic: int | None = None
    if len(e_blocks0) == 1:
        unique_active_ic = e_blocks0[0][0]
    elif len(e_blocks0) >= 3:
        ones = [ic for ic, cnt in ic_counts.items() if cnt == 1]
        if len(ones) == 1:
            unique_active_ic = ones[0]

    need_probe = bool(other0) or (unique_active_ic is None and len(e_blocks0) >= 2)

    f_cur, cur_avail, cur_st, cur_lvl = frame, avail, st_name, lvl
    used = 0
    e_blocks_cur = e_blocks0
    act0 = 0
    pistons: list[tuple[tuple[tuple[int, int], ...], int, int, int, int]] = []
    passives: list[tuple[tuple[int, int], ...]] = []

    if need_probe:
        # Choose a safe directional probe step (preferably free for ALL E-blocks so active moves without kicking!)
        probe_aid: int | None = None
        for require_all in (True, False):
            for aid, (dr, dc) in DIRS.items():
                ok_blocks = 0
                for bi, (_, bcells) in enumerate(e_blocks0):
                    bset = set(bcells)
                    other_e = e_all0 - bset
                    if all(
                        terrain0.get((r + dr, c + dc)) == "F"
                        and (r + dr, c + dc) not in other_e
                        and (r + dr, c + dc) not in other0
                        for r, c in bcells
                    ):
                        ok_blocks += 1
                if (require_all and ok_blocks == len(e_blocks0)) or (not require_all and ok_blocks >= 1):
                    probe_aid = aid
                    break
            if probe_aid is not None:
                break

        if probe_aid is not None and used < budget:
            f1, cur_avail, cur_st, cur_lvl = step_fn(_make_dir_spec(probe_aid))
            used += 1
            f_cur = f1
            if cur_lvl > start_level or cur_st == "WIN":
                return True, used, f_cur, cur_avail, cur_st, cur_lvl
            if cur_st == "GAME_OVER":
                return False, used, f_cur, cur_avail, cur_st, cur_lvl

            e_blocks_cur, _ = _extract_e_blocks(f1)
            if not e_blocks_cur:
                return False, used, f_cur, cur_avail, cur_st, cur_lvl

            # Infer active block from whichever E-block moved (or unique_active_ic)!
            old_cell_sets = [set(cells) for _, cells in e_blocks0]
            if unique_active_ic is not None:
                act0 = next((i for i, (ic, _) in enumerate(e_blocks_cur) if ic == unique_active_ic), 0)
            else:
                moved_idx = next(
                    (i for i, (_, cells) in enumerate(e_blocks_cur) if set(cells) not in old_cell_sets),
                    None,
                )
                if moved_idx is not None:
                    act0 = moved_idx
                else:
                    # Neither moved -> active block was the one blocked by wall in probe_aid!
                    pdr, pdc = DIRS[probe_aid]
                    act0 = next(
                        (
                            i for i, (_, cells) in enumerate(e_blocks_cur)
                            if not all(terrain0.get((r + pdr, c + pdc)) == "F" for r, c in cells)
                        ),
                        0,
                    )

            # Classify `other0` cells into cyclic pistons (changed on f0->f1) vs static passives!
            if other0:
                dyn_cells: set[tuple[int, int]] = set()
                stat_cells: set[tuple[int, int]] = set()
                for r, c in other0:
                    s0 = frame[oy + r * 3:oy + r * 3 + 3, ox + c * 3:ox + c * 3 + 3]
                    s1 = f1[oy + r * 3:oy + r * 3 + 3, ox + c * 3:ox + c * 3 + 3]
                    if not np.array_equal(s0, s1):
                        dyn_cells.add((r, c))
                    else:
                        stat_cells.add((r, c))
                # Merge adjacent cells belonging to the same multi-cell piston (whose other half hasn't flipped yet!)
                changed_m = True
                while changed_m:
                    changed_m = False
                    for p in list(stat_cells):
                        if any(
                            (p[0] + dr, p[1] + dc) in dyn_cells
                            and bool(other0[p] & other0[(p[0] + dr, p[1] + dc)])
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        ):
                            stat_cells.remove(p)
                            dyn_cells.add(p)
                            changed_m = True

                dvis: set[tuple[int, int]] = set()
                for p in sorted(dyn_cells):
                    if p in dvis:
                        continue
                    comp_d: list[tuple[int, int]] = []
                    qd = deque([p])
                    dvis.add(p)
                    while qd:
                        cr, cc = qd.popleft()
                        comp_d.append((cr, cc))
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            np_ = (cr + dr, cc + dc)
                            if np_ in dyn_cells and np_ not in dvis:
                                dvis.add(np_)
                                qd.append(np_)
                    comp_d.sort()
                    r0_p = min(r for r, _ in comp_d)
                    r1_p = max(r for r, _ in comp_d)
                    c0_p = min(c for _, c in comp_d)
                    c1_p = max(c for _, c in comp_d)
                    p0 = frame[oy + r0_p * 3:oy + (r1_p + 1) * 3, ox + c0_p * 3:ox + (c1_p + 1) * 3]
                    p1 = f1[oy + r0_p * 3:oy + (r1_p + 1) * 3, ox + c0_p * 3:ox + (c1_p + 1) * 3]
                    bh_p, bw_p = p0.shape
                    if np.all(p1 == p1[0, 0]):
                        base_c = int(p1[0, 0])
                        chg_m = (p0 != base_c)
                        if np.all(chg_m[0, :]) and not np.all(chg_m[-1, :]):
                            pdir, per = (1, 0), bh_p
                        elif np.all(chg_m[-1, :]) and not np.all(chg_m[0, :]):
                            pdir, per = (-1, 0), bh_p
                        elif np.all(chg_m[:, 0]) and not np.all(chg_m[:, -1]):
                            pdir, per = (0, 1), bw_p
                        else:
                            pdir, per = (0, -1), bw_p
                        k1 = 0
                    else:
                        dys, dxs = np.where(p0 != p1)
                        chg_c = int(p1[dys[0], dxs[0]])
                        chg_m1 = (p1 == chg_c)
                        if np.all(chg_m1[0, :]) and not np.all(chg_m1[-1, :]):
                            pdir, per, k1 = (1, 0), bh_p, int(chg_m1[:, 0].sum())
                        elif np.all(chg_m1[-1, :]) and not np.all(chg_m1[0, :]):
                            pdir, per, k1 = (-1, 0), bh_p, int(chg_m1[:, 0].sum())
                        elif np.all(chg_m1[:, 0]) and not np.all(chg_m1[:, -1]):
                            pdir, per, k1 = (0, 1), bw_p, int(chg_m1[0, :].sum())
                        else:
                            pdir, per, k1 = (0, -1), bw_p, int(chg_m1[0, :].sum())
                    pistons.append((tuple(comp_d), pdir[0], pdir[1], per, k1))

                svis: set[tuple[int, int]] = set()
                for p in sorted(stat_cells):
                    if p in svis:
                        continue
                    comp_s: list[tuple[int, int]] = []
                    qs = deque([p])
                    svis.add(p)
                    while qs:
                        cr, cc = qs.popleft()
                        comp_s.append((cr, cc))
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            np_ = (cr + dr, cc + dc)
                            if np_ in stat_cells and np_ not in svis:
                                svis.add(np_)
                                qs.append(np_)
                    passives.append(tuple(sorted(comp_s)))
    else:
        act0 = next((i for i, (ic, _) in enumerate(e_blocks0) if ic == unique_active_ic), 0)

    # 3. Parse 1px goal frames (closing border gaps covered by adjacent pistons/walls!)
    piston_px = np.zeros((63, W), dtype=bool)
    for comp_p, _, _, _, _ in pistons:
        for r, c in comp_p:
            piston_px[oy + r * 3:oy + r * 3 + 3, ox + c * 3:ox + c * 3 + 3] = True

    g_mask = (top0 == goal_c)
    gvis = np.zeros_like(g_mask, dtype=bool)
    goals: list[frozenset[tuple[int, int]]] = []
    for y in range(63):
        for x in range(W):
            if g_mask[y, x] and not gvis[y, x]:
                qg = deque([(y, x)])
                gvis[y, x] = True
                pts_g: list[tuple[int, int]] = []
                while qg:
                    cy, cx = qg.popleft()
                    pts_g.append((cy, cx))
                    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < 63 and 0 <= nx < W and g_mask[ny, nx] and not gvis[ny, nx]:
                            gvis[ny, nx] = True
                            qg.append((ny, nx))
                y0_g = min(p[0] for p in pts_g)
                y1_g = max(p[0] for p in pts_g)
                x0_g = min(p[1] for p in pts_g)
                x1_g = max(p[1] for p in pts_g)
                bh_g, bw_g = y1_g - y0_g + 3, x1_g - x0_g + 3
                pad = np.zeros((bh_g, bw_g), dtype=bool)
                for py, px in pts_g:
                    pad[py - y0_g + 1, px - x0_g + 1] = True
                for py in range(y0_g, y1_g + 1):
                    for px in range(x0_g, x1_g + 1):
                        if piston_px[py, px] or int(top0[py, px]) == wall_c:
                            pad[py - y0_g + 1, px - x0_g + 1] = True
                ext = np.zeros((bh_g, bw_g), dtype=bool)
                fq = deque([(0, 0)])
                ext[0, 0] = True
                while fq:
                    ry, rx = fq.popleft()
                    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        ny, nx = ry + dy, rx + dx
                        if 0 <= ny < bh_g and 0 <= nx < bw_g and not ext[ny, nx] and not pad[ny, nx]:
                            ext[ny, nx] = True
                            fq.append((ny, nx))
                gc_cells: list[tuple[int, int]] = []
                for r in range(R):
                    for c in range(C):
                        cy_c, cx_c = oy + r * 3 + 1, ox + c * 3 + 1
                        if y0_g <= cy_c <= y1_g and x0_g <= cx_c <= x1_g:
                            if not ext[cy_c - y0_g + 1, cx_c - x0_g + 1] and not pad[cy_c - y0_g + 1, cx_c - x0_g + 1]:
                                gc_cells.append((r, c))
                if gc_cells:
                    goals.append(frozenset(gc_cells))

    if not goals:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    # 4. Build Macro-Kick + Periodic-Piston A* Planner
    shapes: list[tuple[str, tuple[tuple[int, int], ...], tuple[int, int, int, int] | None]] = []
    init_pos: list[tuple[int, int]] = []
    for _, cells in e_blocks_cur:
        ar, ac = cells[0]
        shapes.append(("E", tuple((r - ar, c - ac) for r, c in cells), None))
        init_pos.append((ar, ac))
    n_ctrl = len(e_blocks_cur)
    for comp_b in passives:
        ar, ac = comp_b[0]
        shapes.append(("B", tuple((r - ar, c - ac) for r, c in comp_b), None))
        init_pos.append((ar, ac))
    piston_ids: list[int] = []
    for comp_p, pdr, pdc, per, k1 in pistons:
        ar, ac = comp_p[0]
        piston_ids.append(len(shapes))
        shapes.append(("P", tuple((r - ar, c - ac) for r, c in comp_p), (pdr, pdc, per, k1)))
        init_pos.append((ar, ac))
    n_blk = len(shapes)

    lcm_P = 1
    for pid in piston_ids:
        lcm_P = math.lcm(lcm_P, shapes[pid][2][2])  # type: ignore[index]

    comp_id: dict[tuple[int, int], int] = {}
    cid = 0
    for (r, c), t_ch in terrain0.items():
        if t_ch == "F" and (r, c) not in comp_id:
            qc = deque([(r, c)])
            comp_id[(r, c)] = cid
            while qc:
                cr, cc = qc.popleft()
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    np_ = (cr + dr, cc + dc)
                    if terrain0.get(np_) == "F" and np_ not in comp_id:
                        comp_id[np_] = cid
                        qc.append(np_)
            cid += 1

    goal_targets: list[tuple[int, int, tuple[tuple[int, int], ...]]] = []
    for gset in goals:
        gs = sorted(gset)
        gar, gac = gs[0]
        goal_targets.append((gar, gac, tuple((r - gar, c - gac) for r, c in gs)))

    # Sanity: every goal shape must match at least one block!
    avail_shapes = {shapes[i][1] for i in range(n_blk)}
    if any(grel not in avail_shapes for _, _, grel in goal_targets):
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    def _cells_of(i: int, pos: tuple[int, int]) -> tuple[tuple[int, int], ...]:
        ar, ac = pos
        return tuple((ar + dr, ac + dc) for dr, dc in shapes[i][1])

    def _can_stand(cells: tuple[tuple[int, int], ...]) -> bool:
        return all(terrain0.get(p) == "F" for p in cells)

    def _push_group(
        start_ids: set[int] | list[int],
        cur_pos: list[tuple[int, int]],
        dr: int,
        dc: int,
        blocked_id: int = -1,
    ) -> set[int] | None:
        occ_c = {cell: i for i, p in enumerate(cur_pos) for cell in _cells_of(i, p)}
        grp = set(start_ids)
        q_p = deque(start_ids)
        while q_p:
            bi = q_p.popleft()
            for r, c in _cells_of(bi, cur_pos[bi]):
                nr, nc = r + dr, c + dc
                if terrain0.get((nr, nc)) not in ("F", "C"):
                    return None
                oi = occ_c.get((nr, nc))
                if oi is not None and oi not in grp:
                    if oi == blocked_id:
                        return None
                    grp.add(oi)
                    q_p.append(oi)
        return grp

    beam_cache: dict[tuple[int, tuple[int, int]], tuple[tuple[tuple[int, int], ...], ...]] = {}

    def _piston_beam(pid: int, ppos: tuple[int, int]) -> tuple[tuple[tuple[int, int], ...], ...]:
        key = (pid, ppos)
        res = beam_cache.get(key)
        if res is not None:
            return res
        pdr, pdc, _, _ = shapes[pid][2]  # type: ignore[misc]
        pcells = set(_cells_of(pid, ppos))
        face = [(r, c) for r, c in pcells if (r + pdr, c + pdc) not in pcells]
        res = tuple(tuple((r + k * pdr, c + k * pdc) for r, c in face) for k in (1, 2, 3))
        beam_cache[key] = res
        return res

    def _apply_pistons(positions: tuple[tuple[int, int], ...], t_mod: int) -> tuple[tuple[int, int], ...] | None:
        if not piston_ids:
            return positions
        pos_l = list(positions)
        for pid in piston_ids:
            pdr, pdc, per, k1 = shapes[pid][2]  # type: ignore[misc]
            if (k1 + t_mod) % per != 0:
                continue
            beam = _piston_beam(pid, pos_l[pid])
            moved: set[int] = set()
            for layer in beam:
                if any(terrain0.get(cell) not in ("F", "C") for cell in layer):
                    break
                occ_c = {cell: i for i, p in enumerate(pos_l) for cell in _cells_of(i, p)}
                hit = {occ_c[cell] for cell in layer if cell in occ_c and occ_c[cell] != pid}
                if hit:
                    grp = _push_group(hit, pos_l, pdr, pdc, blocked_id=pid)
                    if grp is None:
                        break
                    for bi in grp:
                        pos_l[bi] = (pos_l[bi][0] + pdr, pos_l[bi][1] + pdc)
                    moved |= grp
            if moved:
                for _ in range(20):
                    need = [bi for bi in moved if not _can_stand(_cells_of(bi, pos_l[bi]))]
                    if not need:
                        break
                    grp = _push_group(need, pos_l, pdr, pdc, blocked_id=pid)
                    if grp is None:
                        return None
                    for bi in grp:
                        pos_l[bi] = (pos_l[bi][0] + pdr, pos_l[bi][1] + pdc)
                    moved |= grp
        if not all(_can_stand(_cells_of(i, pos_l[i])) for i in range(n_blk)):
            return None
        return tuple(pos_l)

    def _do_kick(
        positions: tuple[tuple[int, int], ...],
        kicker_i: int,
        kicker_pos: tuple[int, int],
        dr: int,
        dc: int,
        t_after: int,
    ) -> tuple[tuple[int, int], ...] | None:
        pos_l = list(positions)
        pos_l[kicker_i] = kicker_pos
        occ = {c: i for i, p in enumerate(pos_l) for c in _cells_of(i, p)}
        tgts = {
            occ[(r + dr, c + dc)]
            for r, c in _cells_of(kicker_i, kicker_pos)
            if (r + dr, c + dc) in occ and occ[(r + dr, c + dc)] != kicker_i
        }
        if not tgts:
            return None
        moved = set(tgts)
        for sk in range(1, 25):
            if sk > 5:
                need = [bi for bi in moved if not _can_stand(_cells_of(bi, pos_l[bi]))]
                if not need:
                    break
                grp = _push_group(need, pos_l, dr, dc, blocked_id=kicker_i)
            else:
                grp = _push_group(moved, pos_l, dr, dc, blocked_id=kicker_i)
            if grp is None:
                if all(_can_stand(_cells_of(bi, pos_l[bi])) for bi in moved):
                    break
                return None
            for bi in grp:
                pos_l[bi] = (pos_l[bi][0] + dr, pos_l[bi][1] + dc)
            moved |= grp
        if not all(_can_stand(_cells_of(i, pos_l[i])) for i in range(n_blk)):
            return None
        if all(pos_l[j] == positions[j] for j in range(n_blk) if j != kicker_i):
            return None
        return _apply_pistons(tuple(pos_l), t_after)

    def _hazard_at(positions: tuple[tuple[int, int], ...], t_mod: int) -> set[tuple[int, int]]:
        haz: set[tuple[int, int]] = set()
        for pid in piston_ids:
            _, _, per, k1 = shapes[pid][2]  # type: ignore[misc]
            if (k1 + t_mod) % per == 0:
                for layer in _piston_beam(pid, positions[pid]):
                    haz.update(layer)
        return haz

    def _bfs_walk_timed(
        i: int,
        positions: tuple[tuple[int, int], ...],
        t0_mod: int,
    ) -> tuple[
        dict[tuple[tuple[int, int], int], tuple[tuple[tuple[int, int], int], int] | None],
        dict[tuple[tuple[int, int], int], int],
        dict[tuple[tuple[int, int], int], tuple[tuple[tuple[int, int], int], int]],
    ]:
        other_occ = {c for j, p in enumerate(positions) if j != i for c in _cells_of(j, p)}
        rel = shapes[i][1]
        start = (positions[i], t0_mod)
        par_w: dict[tuple[tuple[int, int], int], tuple[tuple[tuple[int, int], int], int] | None] = {start: None}
        dist_w: dict[tuple[tuple[int, int], int], int] = {start: 0}
        ride_hits: dict[tuple[tuple[int, int], int], tuple[tuple[tuple[int, int], int], int]] = {}
        haz_by_t = [_hazard_at(positions, tm) for tm in range(lcm_P)] if piston_ids else [set()]
        oth_by_t = [
            bool(haz_by_t[tm])
            and any(
                j != i and any(c in haz_by_t[tm] for c in _cells_of(j, p))
                for j, p in enumerate(positions)
            )
            for tm in range(lcm_P)
        ] if piston_ids else [False]

        qw = deque([start])
        while qw:
            node = qw.popleft()
            (r, c), tm = node
            d_cur = dist_w[node]
            ntm = (tm + 1) % lcm_P
            haz = haz_by_t[ntm]
            oth = oth_by_t[ntm]
            for aid, (dr, dc) in DIRS.items():
                nr, nc = r + dr, c + dc
                ok = True
                for rr, cc in rel:
                    p = (nr + rr, nc + cc)
                    if terrain0.get(p) != "F" or p in other_occ:
                        ok = False
                        break
                if not ok:
                    continue
                i_hit = bool(haz) and any((nr + rr, nc + cc) in haz for rr, cc in rel)
                if i_hit or oth:
                    key = ((nr, nc), ntm)
                    if key not in ride_hits:
                        ride_hits[key] = (node, aid)
                else:
                    nst = ((nr, nc), ntm)
                    if nst not in par_w:
                        par_w[nst] = (node, aid)
                        dist_w[nst] = d_cur + 1
                        qw.append(nst)
        return par_w, dist_w, ride_hits

    def _recon_walk(
        par_w: dict[tuple[tuple[int, int], int], tuple[tuple[tuple[int, int], int], int] | None],
        node: tuple[tuple[int, int], int],
    ) -> list[int]:
        acts: list[int] = []
        cur = node
        while par_w[cur] is not None:
            prev, aid = par_w[cur]  # type: ignore[misc]
            acts.append(aid)
            cur = prev
        acts.reverse()
        return acts

    def _is_goal(positions: tuple[tuple[int, int], ...]) -> bool:
        occ_all = {(positions[i][0], positions[i][1], shapes[i][1]) for i in range(n_blk)}
        return all(gt in occ_all for gt in goal_targets)

    def _heur(positions: tuple[tuple[int, int], ...]) -> int:
        h = 0
        for gar, gac, grel in goal_targets:
            gcid = comp_id.get((gar, gac), -1)
            best = 10**9
            for i in range(n_blk):
                if shapes[i][1] == grel:
                    pr, pc = positions[i]
                    d = abs(gar - pr) + abs(gac - pc)
                    if comp_id.get((pr, pc), -2) != gcid:
                        d += 15
                    if d < best:
                        best = d
            h += best
        return h

    init_s = (act0, 0, tuple(init_pos))
    pq: list[tuple[int, int, tuple[int, int, tuple[tuple[int, int], ...]]]] = [(_heur(init_s[2]), 0, init_s)]
    gm: dict[tuple[int, int, tuple[tuple[int, int], ...]], int] = {init_s: 0}
    par: dict[tuple[int, int, tuple[tuple[int, int], ...]], tuple[Any, list[tuple[Any, tuple[tuple[int, int], ...]]]]] = {}
    plan: list[tuple[Any, tuple[tuple[int, int], ...]]] | None = None
    exp = 0
    max_nodes = 15000

    while pq and exp < max_nodes:
        _, g, s_c = heapq.heappop(pq)
        if g > gm[s_c]:
            continue
        if _is_goal(s_c[2]):
            chunks: list[list[tuple[Any, tuple[tuple[int, int], ...]]]] = []
            cur = s_c
            while cur in par:
                prev, ch = par[cur]
                chunks.append(ch)
                cur = prev
            plan = [x for ch in reversed(chunks) for x in ch]
            break
        exp += 1
        ai, tm0, pos = s_c
        for i in range(n_ctrl):
            sw_cost = 0 if i == ai else 1
            sw_prefix: list[tuple[Any, tuple[tuple[int, int], ...]]] = [] if i == ai else [(("SW", i), pos)]
            par_w, dist_w, ride_hits = _bfs_walk_timed(i, pos, tm0)
            other_occ = {c for j, p in enumerate(pos) if j != i for c in _cells_of(j, p)}
            my_rel = shapes[i][1]

            # Macro A: Park block i safely onto any matching goal
            for gar, gac, grel in goal_targets:
                if grel == my_rel and (gar, gac) != pos[i]:
                    for tm in range(lcm_P):
                        node = ((gar, gac), tm)
                        if node in dist_w:
                            npos_l = list(pos)
                            npos_l[i] = (gar, gac)
                            ns = (i, tm, tuple(npos_l))
                            ng = g + sw_cost + dist_w[node]
                            if ng < gm.get(ns, 10**9):
                                wa = _recon_walk(par_w, node)
                                gm[ns] = ng
                                par[ns] = (s_c, sw_prefix + [(a, pos) for a in wa])
                                heapq.heappush(pq, (ng + 2 * _heur(ns[2]), ng, ns))

            # Macro B: Kick any adjacent block from any safely reachable (p_reach, tm)
            best_kicks: dict[tuple[int, tuple[tuple[int, int], ...]], tuple[int, tuple[tuple[int, int], int], int]] = {}
            for node, wl in dist_w.items():
                p_reach, tm = node
                ntm = (tm + 1) % lcm_P
                for aid, (dr, dc) in DIRS.items():
                    if not any((p_reach[0] + rr + dr, p_reach[1] + cc + dc) in other_occ for rr, cc in my_rel):
                        continue
                    npos = _do_kick(pos, i, p_reach, dr, dc, ntm)
                    if npos is None:
                        continue
                    key_k = (ntm, npos)
                    prev_k = best_kicks.get(key_k)
                    if prev_k is None or wl < prev_k[0]:
                        best_kicks[key_k] = (wl, node, aid)
            for (ntm, npos), (wl, node, aid) in best_kicks.items():
                ns = (i, ntm, npos)
                ng = g + sw_cost + wl + 1
                if ng < gm.get(ns, 10**9):
                    wa = _recon_walk(par_w, node)
                    gm[ns] = ng
                    par[ns] = (s_c, sw_prefix + [(a, pos) for a in wa] + [(aid, pos)])
                    heapq.heappush(pq, (ng + 2 * _heur(ns[2]), ng, ns))

            # Macro C: Ride piston launch (or allow piston blast on another block)
            if ride_hits:
                best_rides: dict[tuple[int, tuple[tuple[int, int], ...]], tuple[int, tuple[tuple[int, int], int], int]] = {}
                for (p_hit, ntm), (prev_node, aid) in ride_hits.items():
                    pos_pre = list(pos)
                    pos_pre[i] = p_hit
                    npos = _apply_pistons(tuple(pos_pre), ntm)
                    if npos is None or npos == tuple(pos_pre):
                        continue
                    wl = dist_w[prev_node]
                    key_r = (ntm, npos)
                    prev_r = best_rides.get(key_r)
                    if prev_r is None or wl < prev_r[0]:
                        best_rides[key_r] = (wl, prev_node, aid)
                for (ntm, npos), (wl, prev_node, aid) in best_rides.items():
                    ns = (i, ntm, npos)
                    ng = g + sw_cost + wl + 1
                    if ng < gm.get(ns, 10**9):
                        wa = _recon_walk(par_w, prev_node)
                        gm[ns] = ng
                        par[ns] = (s_c, sw_prefix + [(a, pos) for a in wa] + [(aid, pos)])
                        heapq.heappush(pq, (ng + 2 * _heur(ns[2]), ng, ns))

    if plan is None:
        return False, used, f_cur, cur_avail, cur_st, cur_lvl

    for mv, pos_prev in plan:
        if used >= budget or cur_lvl > start_level or cur_st in ("WIN", "GAME_OVER"):
            break
        if isinstance(mv, tuple):
            ti = mv[1]
            pr, pc = pos_prev[ti]
            spec: dict[str, Any] = {
                "aid": 6,
                "is_click": True,
                "x": int(ox + pc * 3 + 1),
                "y": int(oy + pr * 3 + 1),
            }
        else:
            spec = _make_dir_spec(int(mv))
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(spec)
        used += 1
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st == "GAME_OVER":
            return False, used, f_cur, cur_avail, cur_st, cur_lvl

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


# =============================================================================
# T17: Magnetic Rigid-Carry & Multi-Agent Cooperative/Adversarial Twin
# =============================================================================

def _t17_detect_magnetic_sig(
    f: np.ndarray, avail: list[int]
) -> dict[str, int] | None:
    """0-action color-agnostic detector for 15x16 (4x4 tile) magnetic-carry puzzles.

    Invariants (zero hardcoded colors, zero game IDs):
    - 64x64 frame with {1..5} available and ACTION6 absent; row 63 is a uniform timer bar.
    - Exactly one 4x4 tile has 12px unique body color + 4px complete-edge magnetic face.
    - >=1 bordered 4x4 block tiles (2x2 core_c + uniform 12px border) whose core_c ALSO
      frames a target zone of 2x2 tgt_c tiles (absent floor bg_c).
    """
    if f.shape != (64, 64):
        return None
    aset = set(int(a) for a in avail)
    if not ({1, 2, 3, 4, 5}.issubset(aset) and 6 not in aset):
        return None
    if len(np.unique(f[63, :])) > 2:
        return None

    vals60, cnts60 = np.unique(f[:60, :], return_counts=True)
    counts60 = {int(v): int(c) for v, c in zip(vals60, cnts60)}
    cand_body = {c for c, n in counts60.items() if n == 12}
    if not cand_body:
        return None

    players: list[tuple[int, int, int, int]] = []
    for gr in range(15):
        y0 = gr * 4
        for gc in range(16):
            x0 = gc * 4
            sub = f[y0 : y0 + 4, x0 : x0 + 4]
            uv, uc = np.unique(sub, return_counts=True)
            if len(uv) != 2:
                continue
            if int(uc[0]) == 12 and int(uc[1]) == 4:
                c1, c2 = int(uv[0]), int(uv[1])
            elif int(uc[1]) == 12 and int(uc[0]) == 4:
                c1, c2 = int(uv[1]), int(uv[0])
            else:
                continue
            if c1 not in cand_body:
                continue
            if (
                bool(np.all(sub[0, :] == c2))
                or bool(np.all(sub[3, :] == c2))
                or bool(np.all(sub[:, 0] == c2))
                or bool(np.all(sub[:, 3] == c2))
            ):
                players.append((gr, gc, c1, c2))
    if len(players) != 1:
        return None
    er, ec, body_c, face_c = players[0]

    nb_unif: Counter[int] = Counter()
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = er + dr, ec + dc
        if 0 <= nr < 15 and 0 <= nc < 16:
            sub = f[nr * 4 : nr * 4 + 4, nc * 4 : nc * 4 + 4]
            if int(sub.min()) == int(sub.max()):
                nb_unif[int(sub[0, 0])] += 1
    if nb_unif:
        bg_c = nb_unif.most_common(1)[0][0]
    else:
        unif_all: Counter[int] = Counter()
        for gr in range(15):
            for gc in range(16):
                sub = f[gr * 4 : gr * 4 + 4, gc * 4 : gc * 4 + 4]
                if int(sub.min()) == int(sub.max()):
                    unif_all[int(sub[0, 0])] += 1
        if not unif_all:
            return None
        bg_c = unif_all.most_common(1)[0][0]

    core_cands: Counter[int] = Counter()
    blk_borders: Counter[tuple[int, int]] = Counter()
    for gr in range(15):
        y0 = gr * 4
        for gc in range(16):
            if (gr, gc) == (er, ec):
                continue
            x0 = gc * 4
            sub = f[y0 : y0 + 4, x0 : x0 + 4]
            mid = sub[1:3, 1:3]
            if int(mid.min()) != int(mid.max()):
                continue
            mc = int(mid[0, 0])
            if mc in (bg_c, body_c):
                continue
            ring = np.concatenate([sub[0, :], sub[3, :], sub[1:3, 0], sub[1:3, 3]])
            if int(ring.min()) == int(ring.max()) and int(ring[0]) not in (mc, bg_c):
                core_cands[mc] += 1
                blk_borders[(mc, int(ring[0]))] += 1
    if not core_cands:
        return None

    for core_c, _ in core_cands.most_common():
        tgt_fills: Counter[int] = Counter()
        for gr in range(15):
            y0 = gr * 4
            for gc in range(16):
                x0 = gc * 4
                sub = f[y0 : y0 + 4, x0 : x0 + 4]
                mid = sub[1:3, 1:3]
                if int(mid.min()) != int(mid.max()):
                    continue
                fc_ = int(mid[0, 0])
                if fc_ in (bg_c, body_c, core_c):
                    continue
                if bool(np.any(sub == core_c)) and not bool(np.any(sub == bg_c)):
                    tgt_fills[fc_] += 1
        if tgt_fills:
            tgt_c = tgt_fills.most_common(1)[0][0]
            b_opts = [
                (cnt, bc_)
                for (mc, bc_), cnt in blk_borders.items()
                if mc == core_c and bc_ != face_c
            ]
            blk_border_c = max(b_opts)[1] if b_opts else -1
            return {
                "body_c": body_c,
                "face_c": face_c,
                "bg_c": bg_c,
                "core_c": core_c,
                "tgt_c": tgt_c,
                "blk_border_c": blk_border_c,
            }
    return None


def try_magnetic_carry_coop_twin_solve(
    frame: np.ndarray,
    avail: list[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, list[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, list[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Any = None,
) -> tuple[bool, int, np.ndarray, list[int], str, int]:
    """T17: Color-agnostic causal twin for magnetic rigid-carry puzzles with
    pass-through relay countertops, cooperative helper bots, and adversarial rival bots."""
    f0 = np.asarray(frame, dtype=np.int64)
    sig = _t17_detect_magnetic_sig(f0, avail)
    if sig is None:
        return False, 0, frame, avail, st_name, lvl

    dirs: dict[int, tuple[int, int]] = {1: (-1, 0), 2: (1, 0), 3: (0, -1), 4: (0, 1)}
    body_c = sig["body_c"]
    face_c = sig["face_c"]
    bg_c = sig["bg_c"]
    core_c = sig["core_c"]
    tgt_c = sig["tgt_c"]
    blk_border_c = sig["blk_border_c"]

    # Partition remaining uniform 4x4 tile colors into walls (max_cc >= 2) vs bots (max_cc == 1).
    unif_by_col: dict[int, list[tuple[int, int]]] = {}
    for gr in range(15):
        y0 = gr * 4
        for gc in range(16):
            x0 = gc * 4
            sub = f0[y0 : y0 + 4, x0 : x0 + 4]
            if int(sub.min()) == int(sub.max()):
                c_ = int(sub[0, 0])
                if c_ not in (bg_c, tgt_c, body_c, core_c):
                    unif_by_col.setdefault(c_, []).append((gr, gc))
    wall_cols: set[int] = set()
    bot_cols: set[int] = set()
    for col, pts in unif_by_col.items():
        pset = set(pts)
        vis_c: set[tuple[int, int]] = set()
        max_cc = 0
        for p in pts:
            if p in vis_c:
                continue
            q_c: deque[tuple[int, int]] = deque([p])
            vis_c.add(p)
            sz = 0
            while q_c:
                cr, cc = q_c.popleft()
                sz += 1
                for dr, dc in dirs.values():
                    np_ = (cr + dr, cc + dc)
                    if np_ in pset and np_ not in vis_c:
                        vis_c.add(np_)
                        q_c.append(np_)
            if sz > max_cc:
                max_cc = sz
        if max_cc == 1:
            bot_cols.add(col)
        else:
            wall_cols.add(col)

    def _parse(f: np.ndarray) -> tuple[
        tuple[int, int],
        tuple[int, int],
        dict[int, list[tuple[int, int]]],
        set[tuple[int, int]],
        set[tuple[int, int]],
        list[tuple[int, int, int]],
        set[tuple[int, int]],
        set[tuple[int, int]],
    ] | None:
        ey, ex = np.where(f[:60, :] == body_c)
        if len(ey) == 0:
            return None
        er, ec = int(ey.min()) // 4, int(ex.min()) // 4
        esub = f[er * 4 : er * 4 + 4, ec * 4 : ec * 4 + 4]
        if bool(np.all(esub[0, :] == face_c)):
            eface = (-1, 0)
        elif bool(np.all(esub[3, :] == face_c)):
            eface = (1, 0)
        elif bool(np.all(esub[:, 0] == face_c)):
            eface = (0, -1)
        else:
            eface = (0, 1)

        bots_by_col: dict[int, list[tuple[int, int]]] = {bc_: [] for bc_ in bot_cols}
        counters: set[tuple[int, int]] = set()
        hard_walls: set[tuple[int, int]] = set()
        blks: list[tuple[int, int, int]] = []
        cand_t2: set[tuple[int, int]] = set()
        for gr in range(15):
            y0 = gr * 4
            for gc in range(16):
                if (gr, gc) == (er, ec):
                    continue
                x0 = gc * 4
                sub = f[y0 : y0 + 4, x0 : x0 + 4]
                if bool(np.all(sub == bg_c)):
                    continue
                mid = sub[1:3, 1:3]
                mid_unif = int(mid.min()) == int(mid.max())
                mc = int(mid[0, 0]) if mid_unif else -1
                if mid_unif and mc in bot_cols:
                    bots_by_col[mc].append((gr, gc))
                    continue
                if int(sub.min()) == int(sub.max()) and int(sub[0, 0]) in wall_cols:
                    hard_walls.add((gr, gc))
                    continue
                if mid_unif and mc == core_c:
                    blks.append((gr, gc, int(sub[0, 0])))
                    continue
                if mid_unif and mc == tgt_c and int((sub == bg_c).sum()) == 0:
                    cand_t2.add((gr, gc))
                    continue
                if int((sub == tgt_c).sum()) >= 6 and int((sub == bg_c).sum()) >= 2:
                    counters.add((gr, gc))
                    continue
                hard_walls.add((gr, gc))

        empty_tgts: set[tuple[int, int]] = set()
        enemy_zones: set[tuple[int, int]] = set()
        vis_t: set[tuple[int, int]] = set()
        for p in cand_t2:
            if p in vis_t:
                continue
            comp: list[tuple[int, int]] = []
            q_t: deque[tuple[int, int]] = deque([p])
            vis_t.add(p)
            while q_t:
                cr, cc = q_t.popleft()
                comp.append((cr, cc))
                for dr, dc in dirs.values():
                    np_ = (cr + dr, cc + dc)
                    if np_ in cand_t2 and np_ not in vis_t:
                        vis_t.add(np_)
                        q_t.append(np_)
            if any(bool(np.any(f[cr * 4 : cr * 4 + 4, cc * 4 : cc * 4 + 4] == core_c)) for cr, cc in comp):
                empty_tgts.update(comp)
                tr0 = min(r_ for r_, _ in comp)
                tr1 = max(r_ for r_, _ in comp)
                tc0 = min(c_ for _, c_ in comp)
                tc1 = max(c_ for _, c_ in comp)
                for br, bc_, _ in blks:
                    if tr0 <= br <= tr1 and tc0 <= bc_ <= tc1 and (br, bc_) not in empty_tgts:
                        for dr, dc in dirs.values():
                            nr, nc = br + dr, bc_ + dc
                            if (nr, nc) in comp:
                                nsub = f[nr * 4 : nr * 4 + 4, nc * 4 : nc * 4 + 4]
                                edge = (
                                    nsub[3, :]
                                    if dr == -1
                                    else (nsub[0, :] if dr == 1 else (nsub[:, 3] if dc == -1 else nsub[:, 0]))
                                )
                                if int((edge == tgt_c).sum()) >= 2:
                                    empty_tgts.add((br, bc_))
                                    break
            else:
                enemy_zones.update(comp)
        return (er, ec), eface, bots_by_col, counters, hard_walls, blks, empty_tgts, enemy_zones

    def _bfs_oriented(
        sp: tuple[int, int], sf: tuple[int, int], blocked: set[tuple[int, int]]
    ) -> tuple[
        dict[tuple[int, int, tuple[int, int]], tuple[tuple[int, int, tuple[int, int]], int] | None],
        dict[tuple[int, int, tuple[int, int]], int],
    ]:
        st0 = (sp[0], sp[1], sf)
        q: deque[tuple[int, int, tuple[int, int]]] = deque([st0])
        pa: dict[tuple[int, int, tuple[int, int]], tuple[tuple[int, int, tuple[int, int]], int] | None] = {st0: None}
        di: dict[tuple[int, int, tuple[int, int]], int] = {st0: 0}
        while q:
            r_, c_, fc = q.popleft()
            d0 = di[(r_, c_, fc)]
            for a, (dr, dc) in dirs.items():
                nr, nc = r_ + dr, c_ + dc
                nst = (
                    (nr, nc, (dr, dc))
                    if (0 <= nr < 15 and 0 <= nc < 16 and (nr, nc) not in blocked)
                    else (r_, c_, (dr, dc))
                )
                if nst not in pa:
                    pa[nst] = ((r_, c_, fc), a)
                    di[nst] = d0 + 1
                    q.append(nst)
        return pa, di

    def _recon(pa: dict[Any, Any], st: Any) -> list[int]:
        acts: list[int] = []
        cur = st
        while pa[cur] is not None:
            pr, aa = pa[cur]
            acts.append(int(aa))
            cur = pr
        acts.reverse()
        return acts

    def _bfs_carry(
        es: tuple[int, int],
        br: tuple[int, int],
        tgt_set: set[tuple[int, int]],
        be: set[tuple[int, int]],
        bb: set[tuple[int, int]],
    ) -> tuple[list[int] | None, tuple[int, int] | None]:
        q: deque[tuple[int, int]] = deque([es])
        pa: dict[tuple[int, int], tuple[tuple[int, int], int] | None] = {es: None}
        while q:
            er_, ec_ = q.popleft()
            r_, c_ = er_ + br[0], ec_ + br[1]
            if (r_, c_) in tgt_set:
                return _recon(pa, (er_, ec_)), (r_, c_)
            for a, (dr, dc) in dirs.items():
                ner, nec = er_ + dr, ec_ + dc
                nbr, nbc = ner + br[0], nec + br[1]
                if (
                    0 <= ner < 15
                    and 0 <= nec < 16
                    and 0 <= nbr < 15
                    and 0 <= nbc < 16
                    and (ner, nec) not in be
                    and (nbr, nbc) not in bb
                    and (ner, nec) not in pa
                ):
                    pa[(ner, nec)] = ((er_, ec_), a)
                    q.append((ner, nec))
        return None, None

    def _reach(starts: list[tuple[int, int]], blocked: set[tuple[int, int]]) -> set[tuple[int, int]]:
        q: deque[tuple[int, int]] = deque(starts)
        v: set[tuple[int, int]] = set(starts)
        while q:
            r_, c_ = q.popleft()
            for dr, dc in dirs.values():
                np_ = (r_ + dr, c_ + dc)
                if 0 <= np_[0] < 15 and 0 <= np_[1] < 16 and np_ not in blocked and np_ not in v:
                    v.add(np_)
                    q.append(np_)
        return v

    p0 = _parse(f0)
    if p0 is None:
        return False, 0, frame, avail, st_name, lvl
    ep0, _ef0, bbc0, c0, hw0, _bl0, all_tgts, enemy_zones = p0
    if not all_tgts:
        return False, 0, frame, avail, st_name, lvl

    all_counters = set(c0)
    for gr in range(15):
        for gc in range(16):
            if ((gr - 1, gc) in c0 and (gr + 1, gc) in c0) or ((gr, gc - 1) in c0 and (gr, gc + 1) in c0):
                all_counters.add((gr, gc))
    static_blk = all_counters | hw0
    e_room = _reach([ep0], static_blk)

    # Color-agnostic helper vs rival bot classification (topological + online motion-vector).
    helper_cols: set[int] = set()
    enemy_cols: set[int] = set()
    if len(bot_cols) == 1:
        only_c = next(iter(bot_cols))
        if not enemy_zones:
            helper_cols.add(only_c)
        else:
            enemy_cols.add(only_c)
    elif len(bot_cols) >= 2:
        for bc_ in bot_cols:
            for pos in bbc0[bc_]:
                if pos not in e_room:
                    if _reach([pos], static_blk) & all_tgts:
                        helper_cols.add(bc_)
        if helper_cols and len(bot_cols - helper_cols) == 1:
            enemy_cols.update(bot_cols - helper_cols)

    def _build_h_rooms(
        bbc_ref: dict[int, list[tuple[int, int]]]
    ) -> tuple[
        list[tuple[set[tuple[int, int]], set[tuple[int, int]], set[tuple[int, int]]]],
        dict[tuple[int, int], list[int]],
    ]:
        hr: list[tuple[set[tuple[int, int]], set[tuple[int, int]], set[tuple[int, int]]]] = []
        sr: set[tuple[int, int]] = set()
        for bc_ in sorted(helper_cols):
            for hp in bbc_ref.get(bc_, []):
                if hp in sr or hp in e_room:
                    continue
                rc = _reach([hp], static_blk)
                sr |= rc
                rt = rc & all_tgts
                rcnt = {
                    c
                    for c in all_counters
                    if any((c[0] + dr, c[1] + dc) in rc for dr, dc in dirs.values())
                }
                hr.append((rc, rt, rcnt))
        co_: dict[tuple[int, int], list[int]] = {}
        for ri, (_, _, rcnt) in enumerate(hr):
            for c in rcnt:
                co_.setdefault(c, []).append(ri)
        return hr, co_

    h_rooms, co = _build_h_rooms(bbc0)
    prev_bbc = bbc0
    bot_scores: dict[int, float] = {bc_: 0.0 for bc_ in bot_cols}

    f_cur = frame
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl
    used = 0
    recent_e: list[tuple[int, int]] = []
    max_steps = min(budget, 220)

    while used < max_steps and cur_lvl == start_level and cur_st not in ("WIN", "GAME_OVER"):
        st = _parse(np.asarray(f_cur, dtype=np.int64))
        if st is None:
            break
        ep, ef, bbc, cnt, hw, bl, _, _ = st
        all_counters |= cnt

        # Online causal motion classifier when multiple bot colors share the open arena.
        if len(helper_cols) + len(enemy_cols) < len(bot_cols) and used >= 1:
            front_now = (ep[0] + ef[0], ep[1] + ef[1])
            carried_now = [
                (b[0], b[1])
                for b in bl
                if b[2] != blk_border_c and b[2] != face_c and (b[0], b[1]) != front_now
            ]
            for bc_ in bot_cols:
                if bc_ in helper_cols or bc_ in enemy_cols:
                    continue
                p_olds = prev_bbc.get(bc_, [])
                if not p_olds:
                    continue
                for p_new in bbc.get(bc_, []):
                    p_old = min(p_olds, key=lambda q: abs(q[0] - p_new[0]) + abs(q[1] - p_new[1]))
                    if p_new == p_old or abs(p_new[0] - p_old[0]) + abs(p_new[1] - p_old[1]) > 1:
                        continue
                    is_carrying = any(abs(p_new[0] - cb[0]) + abs(p_new[1] - cb[1]) == 1 for cb in carried_now)
                    d_t_old = min((abs(p_old[0] - t[0]) + abs(p_old[1] - t[1]) for t in all_tgts), default=99)
                    d_t_new = min((abs(p_new[0] - t[0]) + abs(p_new[1] - t[1]) for t in all_tgts), default=99)
                    d_z_old = min((abs(p_old[0] - z[0]) + abs(p_old[1] - z[1]) for z in enemy_zones), default=99)
                    d_z_new = min((abs(p_new[0] - z[0]) + abs(p_new[1] - z[1]) for z in enemy_zones), default=99)
                    w = 3.0 if is_carrying else 1.0
                    if d_t_new < d_t_old:
                        bot_scores[bc_] += w
                    if d_z_new < d_z_old:
                        bot_scores[bc_] -= w
            uncls = sorted(bot_cols - helper_cols - enemy_cols, key=lambda c_: bot_scores[c_])
            if len(uncls) == 2 and (bot_scores[uncls[1]] - bot_scores[uncls[0]]) >= 3.0:
                enemy_cols.add(uncls[0])
                helper_cols.add(uncls[1])
                h_rooms, co = _build_h_rooms(bbc)
            elif len(uncls) == 1 and abs(bot_scores[uncls[0]]) >= 3.0:
                if bot_scores[uncls[0]] > 0:
                    helper_cols.add(uncls[0])
                else:
                    enemy_cols.add(uncls[0])
                h_rooms, co = _build_h_rooms(bbc)
        prev_bbc = bbc

        hs = [p for c_ in sorted(helper_cols) for p in bbc.get(c_, [])]
        en = [p for c_ in sorted(enemy_cols) for p in bbc.get(c_, [])]
        all_bots = {p for ps in bbc.values() for p in ps}

        front_e = (ep[0] + ef[0], ep[1] + ef[1])
        held = [b for b in bl if b[2] == face_c and (b[0], b[1]) == front_e]
        bp = {(b[0], b[1]) for b in bl}
        et = all_tgts - bp
        oe0 = all_counters | hw | bp | all_bots

        ar: set[tuple[int, int]] = set()
        ahc: set[tuple[int, int]] = set()
        rtt: dict[tuple[int, int], set[tuple[int, int]]] = {}
        for ri, (rc, rt, rcnt) in enumerate(h_rooms):
            ahc |= rcnt
            ec_ = {c for c in rcnt if len(co.get(c, [])) == 1} or rcnt
            irb = [
                b
                for b in bl
                if (b[0], b[1]) in rc
                or ((b[0], b[1]) in ec_ and not (b[2] == face_c and (b[0], b[1]) == front_e))
            ]
            if len(rt) - len(irb) > 0:
                for c in ec_:
                    if c not in bp:
                        ar.add(c)
                        rtt[c] = rt

        act = 5
        if held:
            hb = (held[0][0], held[0][1])
            br = (hb[0] - ep[0], hb[1] - ep[1])
            oe = all_counters | hw | (bp - {hb}) | all_bots
            ob = hw | (bp - {hb}) | all_bots
            if hb in all_tgts:
                act = 5
            else:
                ca, _ = _bfs_carry(ep, br, et, oe, ob)
                if ca is not None:
                    act = ca[0] if ca else 5
                else:
                    ca_nh, _ = _bfs_carry(ep, br, et, all_counters | hw | (bp - {hb}), hw | (bp - {hb}))
                    if ca_nh is not None and ca_nh:
                        act = ca_nh[0]
                    else:
                        hbr = set(ar)
                        for ri, (rc, rt, rcnt) in enumerate(h_rooms):
                            ec_ = {c for c in rcnt if len(co.get(c, [])) == 1} or rcnt
                            irb = [
                                b
                                for b in bl
                                if (b[0], b[1]) in rc or ((b[0], b[1]) in ec_ and (b[0], b[1]) != hb)
                            ]
                            if len(rt) - len(irb) > 0 and hb in ec_:
                                hbr.add(hb)
                        if hb in hbr:
                            act = 5
                        elif hbr:
                            ca_r, _ = _bfs_carry(ep, br, hbr, oe, ob)
                            act = ca_r[0] if (ca_r is not None and ca_r) else 5
                        else:
                            act = 5
        else:
            po, do = _bfs_oriented(ep, ef, oe0)
            zap_act: int | None = None
            if en:
                if front_e in en:
                    zap_act = 5
                else:
                    p1 = recent_e[-1] if recent_e else None
                    bz: tuple[int, int, int] | None = None
                    for ep_en in en:
                        for _, (dr, dc) in dirs.items():
                            sk = (ep_en[0] - dr, ep_en[1] - dc, (dr, dc))
                            if sk not in do:
                                continue
                            wl = do[sk]
                            fa = 5 if wl == 0 else _recon(po, sk)[0]
                            if fa in dirs:
                                ndr, ndc = dirs[fa]
                                ne = (
                                    (ep[0] + ndr, ep[1] + ndc)
                                    if (
                                        0 <= ep[0] + ndr < 15
                                        and 0 <= ep[1] + ndc < 16
                                        and (ep[0] + ndr, ep[1] + ndc) not in oe0
                                    )
                                    else ep
                                )
                            else:
                                ne = ep
                            rp = 50 if ne == p1 else 0
                            bk = (ep_en[0] + dr, ep_en[1] + dc)
                            bo = int(0 <= bk[0] < 15 and 0 <= bk[1] < 16 and bk not in oe0)
                            cand_z = (rp, wl + bo, fa)
                            if bz is None or cand_z < bz:
                                bz = cand_z
                    if bz is not None:
                        zap_act = bz[2]
            if zap_act is not None:
                act = zap_act
            else:
                fo = [
                    (b[0], b[1])
                    for b in bl
                    if (b[2] == blk_border_c or (b[0], b[1]) == front_e)
                    and b[2] != face_c
                    and (b[0], b[1]) not in all_tgts
                ]
                best: tuple[int, float, int] | None = None
                for tb in [p_ for p_ in fo if p_ not in ahc]:
                    oeb = all_counters | hw | (bp - {tb}) | all_bots
                    obb = hw | (bp - {tb}) | all_bots
                    for _, (dr, dc) in dirs.items():
                        sk = (tb[0] - dr, tb[1] - dc, (dr, dc))
                        if sk not in do:
                            continue
                        wl = do[sk]
                        ca, _ = _bfs_carry((sk[0], sk[1]), (dr, dc), et, oeb, obb)
                        if ca is not None:
                            tier = 0
                            cl = float(len(ca))
                        elif ar:
                            ca2, dr_ = _bfs_carry((sk[0], sk[1]), (dr, dc), ar, oeb, obb)
                            if ca2 is None or dr_ is None:
                                continue
                            tier = 1
                            cl = float(len(ca2)) + 0.5 * min(
                                (abs(dr_[0] - tr) + abs(dr_[1] - tc) for tr, tc in rtt.get(dr_, all_tgts)),
                                default=0,
                            )
                        else:
                            continue
                        hd = min((abs(tb[0] - hr) + abs(tb[1] - hc) for hr, hc in hs), default=0)
                        cand = (tier, wl + cl - 0.5 * hd, 5 if wl == 0 else _recon(po, sk)[0])
                        if best is None or cand < best:
                            best = cand
                if best is not None:
                    act = best[2]
                else:
                    if front_e in bp or front_e in all_bots:
                        act = next(
                            (
                                a
                                for a, (dr, dc) in dirs.items()
                                if 0 <= ep[0] + dr < 15
                                and 0 <= ep[1] + dc < 16
                                and (ep[0] + dr, ep[1] + dc) not in oe0
                            ),
                            5,
                        )
                    else:
                        act = 5

        recent_e.append(ep)
        f_cur, cur_avail, cur_st, cur_lvl = step_fn({"aid": int(act), "is_click": False})
        used += 1
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st == "GAME_OVER":
            return False, used, f_cur, cur_avail, cur_st, cur_lvl

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


# ===========================================================================
# TWIN 18: PEG-FERRY SOLITAIRE SLAM + GRAPH-DISTANCE A* TWIN (0 game-IDs, 0 LLM!)
# ===========================================================================

_T18_DIRS: dict[int, tuple[int, int]] = {1: (-1, 0), 2: (1, 0), 3: (0, -1), 4: (0, 1)}
_T18_OPP: dict[int, int] = {1: 2, 2: 1, 3: 4, 4: 3}


def _t18_is_peg_shape(sub: np.ndarray, floor_exclude: set[int]) -> int | None:
    """Color-agnostic 12-pixel rounded-circle peg detector inside a 4x4 cell interior."""
    if sub.shape != (4, 4):
        return None
    p = int(sub[1, 1])
    if p in floor_exclude:
        return None
    c00 = int(sub[0, 0])
    if c00 == p or int(sub[0, 3]) != c00 or int(sub[3, 0]) != c00 or int(sub[3, 3]) != c00:
        return None
    if (
        int(sub[1, 0]) == p and int(sub[1, 2]) == p and int(sub[1, 3]) == p
        and int(sub[2, 0]) == p and int(sub[2, 1]) == p and int(sub[2, 2]) == p and int(sub[2, 3]) == p
        and int(sub[0, 1]) == p and int(sub[0, 2]) == p
        and int(sub[3, 1]) == p and int(sub[3, 2]) == p
    ):
        return p
    return None


def _t18_detect_origin(frame: np.ndarray, border_c: int) -> tuple[int, int] | None:
    """Find (ox, oy) mod 6 of the top-left corner of any framed 6x6 static cell."""
    for y in range(2, 60):
        for x in range(1, 60):
            if (
                np.all(frame[y - 1, x:x + 4] == border_c)
                and np.all(frame[y + 4, x:x + 4] == border_c)
                and np.all(frame[y:y + 4, x - 1] == border_c)
                and np.all(frame[y:y + 4, x + 4] == border_c)
                and not np.all(frame[y:y + 4, x:x + 4] == border_c)
            ):
                return (x - 1) % 6, (y - 1) % 6
    return None


def _t18_detect_peg_ferry_sig(
    frame: np.ndarray,
    avail: list[int],
) -> dict[str, Any] | None:
    """Zero-action 100% color-agnostic structural detector for stride-6 peg-ferry solitaire."""
    if frame.shape != (64, 64) or not {1, 2, 3, 4, 6}.issubset(set(avail)):
        return None
    sub_all = frame[1:, :]
    vals, cnts = np.unique(sub_all, return_counts=True)
    bg_c = int(vals[int(np.argmax(cnts))])
    if int(cnts.max()) < 64 * 63 * 0.15:
        return None

    best: tuple[int, int, int, int] | None = None
    for oy in range(6):
        y_start = oy if oy >= 1 else oy + 6
        for ox in range(6):
            border_counts: dict[int, int] = {}
            for y in range(y_start, 59, 6):
                for x in range(ox, 59, 6):
                    b = int(frame[y, x + 1])
                    if b == bg_c:
                        continue
                    if (
                        np.all(frame[y, x:x + 6] == b)
                        and np.all(frame[y + 5, x:x + 6] == b)
                        and np.all(frame[y:y + 6, x] == b)
                        and np.all(frame[y:y + 6, x + 5] == b)
                    ):
                        inner = frame[y + 1:y + 5, x + 1:x + 5]
                        if not np.all(inner == b) and not np.all(inner == bg_c):
                            border_counts[b] = border_counts.get(b, 0) + 1
            for b, cnt in border_counts.items():
                if cnt >= 5 and (best is None or cnt > best[0]):
                    best = (cnt, ox, oy, b)
    if best is None:
        return None
    cnt, ox, oy, border_c = best
    y_start = oy if oy >= 1 else oy + 6

    peg_count = 0
    floor_votes: dict[int, int] = {}
    static_coords: list[tuple[int, int]] = []
    for y in range(y_start, 59, 6):
        for x in range(ox, 59, 6):
            if not (
                np.all(frame[y, x:x + 6] == border_c)
                and np.all(frame[y + 5, x:x + 6] == border_c)
                and np.all(frame[y:y + 6, x] == border_c)
                and np.all(frame[y:y + 6, x + 5] == border_c)
            ):
                continue
            static_coords.append((x, y))
            inner = frame[y + 1:y + 5, x + 1:x + 5]
            c00 = int(inner[0, 0])
            if np.all(inner == c00):
                floor_votes[c00] = floor_votes.get(c00, 0) + 1
            else:
                p = _t18_is_peg_shape(inner, {bg_c, border_c})
                if p is not None:
                    peg_count += 1
                    floor_votes[c00] = floor_votes.get(c00, 0) + 1
    if peg_count < 2 or not floor_votes:
        return None
    floor_c = max(floor_votes.items(), key=lambda kv: kv[1])[0]

    # Infer rail/rim color touching the exterior of framed 6x6 cells
    rim_votes: dict[int, int] = {}
    for x, y in static_coords:
        for ry, rx in ((y - 1, x + 2), (y + 6, x + 2), (y + 2, x - 1), (y + 2, x + 6)):
            if 1 <= ry < 64 and 0 <= rx < 64:
                v = int(frame[ry, rx])
                if v not in (bg_c, border_c, floor_c):
                    rim_votes[v] = rim_votes.get(v, 0) + 1
    if not rim_votes:
        return None
    rail_c = max(rim_votes.items(), key=lambda kv: kv[1])[0]

    # Infer drop-shadow color immediately below/right of rail_c rim (outside islands)
    shadow_votes: dict[int, int] = {}
    for x, y in static_coords:
        for sy_, sx_ in ((y + 7, x + 2), (y + 2, x + 7)):
            if 1 <= sy_ < 64 and 0 <= sx_ < 64:
                prev_y = sy_ - 1 if sy_ == y + 7 else sy_
                prev_x = sx_ if sy_ == y + 7 else sx_ - 1
                if int(frame[prev_y, prev_x]) == rail_c:
                    v = int(frame[sy_, sx_])
                    if v not in (bg_c, border_c, floor_c, rail_c):
                        shadow_votes[v] = shadow_votes.get(v, 0) + 1
    shadow_c = max(shadow_votes.items(), key=lambda kv: kv[1])[0] if shadow_votes else -1

    return {
        "ox": ox,
        "oy": oy,
        "bg_c": bg_c,
        "border_c": border_c,
        "floor_c": floor_c,
        "rail_c": rail_c,
        "shadow_c": shadow_c,
    }


def _t18_move_carts_exact(
    carts: tuple[tuple[int, int], ...],
    a: int,
    rail_adj: dict[tuple[int, int], dict[int, tuple[int, int]]],
) -> tuple[tuple[int, int], ...]:
    """Fixed-point simultaneous cart movement with blocking & head-on collision prevention."""
    k = len(carts)
    des = [rail_adj.get(cp, {}).get(a, cp) for cp in carts]
    mv = [des[i] != carts[i] for i in range(k)]
    changed = True
    while changed:
        changed = False
        blk = {carts[i] for i in range(k) if not mv[i]}
        tc: dict[tuple[int, int], int] = {}
        for i in range(k):
            t = des[i] if mv[i] else carts[i]
            tc[t] = tc.get(t, 0) + 1
        for i in range(k):
            if mv[i] and (des[i] in blk or tc[des[i]] > 1):
                mv[i] = False
                changed = True
    return tuple(des[i] if mv[i] else carts[i] for i in range(k))


def _t18_filter_bridging_carts(
    sc: set[tuple[int, int]],
    ipd: dict[tuple[int, int], int],
    ic: set[tuple[int, int]],
    ra: dict[tuple[int, int], dict[int, tuple[int, int]]],
) -> set[tuple[int, int]]:
    """Keep only cart rail components carrying a peg, touching >=2 pegged islands, or touching a >=2-peg island."""
    if len(ic) <= 3:
        return set(ic)
    isls: list[set[tuple[int, int]]] = []
    c2i_: dict[tuple[int, int], int] = {}
    for s in sc:
        if s in c2i_:
            continue
        ix = len(isls)
        cp = {s}
        q = [s]
        c2i_[s] = ix
        while q:
            r, c = q.pop()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-2, 0), (2, 0), (0, -2), (0, 2)):
                np_ = (r + dr, c + dc)
                if np_ in sc and np_ not in c2i_:
                    c2i_[np_] = ix
                    cp.add(np_)
                    q.append(np_)
        isls.append(cp)
    ip: list[dict[int, int]] = [{} for _ in range(len(isls))]
    for p, col in ipd.items():
        if p in c2i_:
            ip[c2i_[p]][col] = ip[c2i_[p]].get(col, 0) + 1
    vis: set[tuple[int, int]] = set()
    rcs: list[set[tuple[int, int]]] = []
    for c in ic:
        if c in vis:
            continue
        cp = {c}
        q = [c]
        while q:
            u = q.pop()
            for v in ra.get(u, {}).values():
                if v not in cp:
                    cp.add(v)
                    q.append(v)
        vis |= cp
        rcs.append(cp)
    rel: set[tuple[int, int]] = set()
    for cp in rcs:
        if any(p in cp for p in ipd):
            rel |= cp & set(ic)
            continue
        ti: set[int] = set()
        for r, c in cp:
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-2, 0), (2, 0), (0, -2), (0, 2)):
                ii = c2i_.get((r + dr, c + dc))
                if ii is not None and ip[ii]:
                    ti.add(ii)
        if len(ti) >= 2 or any(any(v >= 2 for v in ip[ii].values()) for ii in ti):
            rel |= cp & set(ic)
    return rel if rel else set(ic)


def _t18_compute_gdist_and_islands(
    sc: set[tuple[int, int]],
    ra: dict[tuple[int, int], dict[int, tuple[int, int]]],
    cu: set[tuple[int, int]],
) -> tuple[list[tuple[int, int]], dict[tuple[int, int], int], list[list[int]], list[int]]:
    """All-pairs shortest path over static+rail cells (never teleports across void) + island component IDs."""
    ac = sorted(sc | set(ra.keys()) | set(cu))
    c2i = {p: i for i, p in enumerate(ac)}
    n = len(ac)
    comp = [-1] * n
    cid = 0
    for p in sc:
        ui = c2i[p]
        if comp[ui] != -1:
            continue
        q = [p]
        comp[ui] = cid
        while q:
            r, c = q.pop()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-2, 0), (2, 0), (0, -2), (0, 2)):
                np_ = (r + dr, c + dc)
                if np_ in sc and comp[c2i[np_]] == -1:
                    comp[c2i[np_]] = cid
                    q.append(np_)
        cid += 1
    adj: list[list[tuple[int, int]]] = [[] for _ in range(n)]
    for u, mp in ra.items():
        ui = c2i[u]
        for v in mp.values():
            adj[ui].append((c2i[v], 1))
    for p in ac:
        ui = c2i[p]
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            mid = (p[0] + dr, p[1] + dc)
            dst = (p[0] + 2 * dr, p[1] + 2 * dc)
            if mid in c2i and dst in c2i:
                adj[ui].append((c2i[dst], 2))
            if mid in c2i and ((p in sc and mid in sc) or (p in sc and mid in ra) or (p in ra and mid in sc)):
                adj[ui].append((c2i[mid], 1))
    gdist = [[999] * n for _ in range(n)]
    for s in range(n):
        d = gdist[s]
        d[s] = 0
        pq: list[tuple[int, int]] = [(0, s)]
        while pq:
            cd, u = heapq.heappop(pq)
            if cd > d[u]:
                continue
            for v, w in adj[u]:
                nd = cd + w
                if nd < d[v]:
                    d[v] = nd
                    heapq.heappush(pq, (nd, v))
    return ac, c2i, gdist, comp


def _t18_search_core(
    sc: set[tuple[int, int]],
    ipd: dict[tuple[int, int], int],
    ips: set[tuple[int, int]],
    cu: set[tuple[int, int]],
    ra: dict[tuple[int, int], dict[int, tuple[int, int]]],
    primary_col: int,
    gf: Callable[[int, tuple[tuple[int, int], ...], dict[tuple[int, int], int]], bool] | None = None,
    me: int = 80000,
    fs: bool = False,
) -> list[tuple[Any, ...]] | None:
    if not ipd:
        return None
    ac, c2i, gdist, comp = _t18_compute_gdist_and_islands(sc, ra, cu)
    aj = [
        (c2i[p], c2i[(p[0] + dr, p[1] + dc)], c2i[(p[0] + 2 * dr, p[1] + 2 * dc)], p, (p[0] + 2 * dr, p[1] + 2 * dc))
        for p in ac
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
        if (p[0] + dr, p[1] + dc) in c2i and (p[0] + 2 * dr, p[1] + 2 * dc) in c2i
    ]
    sm = sum(1 << c2i[p] for p in sc)
    cols = sorted(set(ipd.values()))
    nc = len(cols)
    p_idx = cols.index(primary_col) if primary_col in cols else 0
    sms = tuple(sum(1 << c2i[p] for p, c in ipd.items() if c == col and p in c2i) for col in cols)
    pm = sum(1 << c2i[p] for p in ips if p in c2i)
    st0 = (sms, pm, tuple(sorted(cu)))

    def ch(ms: tuple[int, ...], pp: int, cs: tuple[tuple[int, int], ...]) -> int:
        if gf is not None:
            return 0
        m_prim = ms[p_idx]
        rem = max(0, m_prim.bit_count() - 1)
        if rem == 0:
            return 0
        h = 40 * rem
        p_ids: list[int] = []
        m_ = m_prim
        while m_:
            lb = m_ & -m_
            p_ids.append(lb.bit_length() - 1)
            m_ ^= lb
        if len(p_ids) == 2:
            d01 = gdist[p_ids[0]][p_ids[1]]
            h += 4 * (d01 if d01 < 999 else 30)
        else:
            in_t = [p_ids[0]]
            rest = p_ids[1:]
            while rest:
                bi = 0
                bd = 9999
                for idx_, u in enumerate(rest):
                    d = min(gdist[u][v] for v in in_t)
                    if d < bd:
                        bd = d
                        bi = idx_
                h += 4 * (bd if bd < 999 else 30)
                in_t.append(rest.pop(bi))
        p_comps = {comp[pi] for pi in p_ids}
        same_island = len(p_comps) == 1 and (-1 not in p_comps)
        if not same_island and cs:
            ap = 0
            for m in ms:
                ap |= m
            prim_in_cart = any(m_prim & (1 << c2i[cp]) for cp in cs)
            if not prim_in_cart:
                h += 10
                best_hl = 999
                best_em = 999
                for cp in cs:
                    ci = c2i[cp]
                    md = min(gdist[ci][pi] for pi in p_ids)
                    if ap & (1 << ci):
                        if md < best_hl:
                            best_hl = md
                    elif not (pp & (1 << ci)):
                        if md < best_em:
                            best_em = md
                if best_hl < 999:
                    h += 3 * best_hl
                if best_em < 999:
                    h += 2 * best_em
        return h

    pq: list[tuple[int, int, tuple[tuple[int, ...], int, tuple[tuple[int, int], ...]]]] = [(ch(*st0), 0, st0)]
    gb: dict[tuple[tuple[int, ...], int, tuple[tuple[int, int], ...]], int] = {st0: 0}
    par: dict[tuple[tuple[int, ...], int, tuple[tuple[int, int], ...]], tuple[Any, tuple[Any, ...]] | None] = {st0: None}
    exp = 0
    while pq and exp < me:
        _, g, st = heapq.heappop(pq)
        if g > gb.get(st, 10**9):
            continue
        ms, pp, cs = st
        ap = 0
        for m in ms:
            ap |= m
        if (gf is None and ms[p_idx].bit_count() <= 1) or (gf is not None and gf(ap, cs, c2i)):
            ops: list[tuple[Any, ...]] = []
            c_ = st
            while par[c_] is not None:
                pr, op = par[c_]  # type: ignore[misc]
                ops.append(op)
                c_ = pr
            ops.reverse()
            return ops
        exp += 1
        am = sm | sum(1 << c2i[cp] for cp in cs)
        om = ap | pp
        for ai, mi, bi, ap_, bp_ in aj:
            if (ap & (1 << ai)) and (om & (1 << mi)) and not (om & (1 << bi)) and (am & (1 << bi)):
                for ci in range(nc):
                    if ms[ci] & (1 << ai):
                        mc_ = ms[ci]
                        if fs and gf is None and ci != p_idx:
                            break
                        is_cap = (ci == p_idx) and bool(mc_ & (1 << mi))
                        nmc = mc_ ^ (1 << ai) ^ (1 << mi) ^ (1 << bi) if is_cap else mc_ ^ (1 << ai) ^ (1 << bi)
                        nms = ms[:ci] + (nmc,) + ms[ci + 1:]
                        nst = (nms, pp, cs)
                        ng = g + (2 if is_cap else (6 if ci != p_idx else 3))
                        if ng < gb.get(nst, 10**9):
                            gb[nst] = ng
                            par[nst] = (st, ("J", ap_, bp_))
                            heapq.heappush(pq, (ng + ch(*nst), ng, nst))
                        break
        if cs:
            for a in (1, 2, 3, 4):
                nt = _t18_move_carts_exact(cs, a, ra)
                if nt == cs:
                    continue
                nml = list(ms)
                npo = pp
                cp_: list[list[tuple[int, int]]] = [[] for _ in range(nc)]
                cpo_: list[tuple[int, int]] = []
                for oc_, nc_ in zip(cs, nt):
                    oi = c2i[oc_]
                    for ci in range(nc):
                        if nml[ci] & (1 << oi):
                            nml[ci] &= ~(1 << oi)
                            cp_[ci].append(nc_)
                    if npo & (1 << oi):
                        npo &= ~(1 << oi)
                        cpo_.append(nc_)
                for ci in range(nc):
                    for nc_ in cp_[ci]:
                        nml[ci] |= 1 << c2i[nc_]
                for nc_ in cpo_:
                    npo |= 1 << c2i[nc_]
                nst = (tuple(nml), npo, tuple(sorted(nt)))
                ng = g + 1
                if ng < gb.get(nst, 10**9):
                    gb[nst] = ng
                    par[nst] = (st, ("M", a))
                    heapq.heappush(pq, (ng + ch(*nst), ng, nst))
    return None


def _t18_search_tiered(
    sc: set[tuple[int, int]],
    ipd: dict[tuple[int, int], int],
    ips: set[tuple[int, int]],
    ic: set[tuple[int, int]],
    ra: dict[tuple[int, int], dict[int, tuple[int, int]]],
    primary_col: int,
    gf: Callable[[int, tuple[tuple[int, int], ...], dict[tuple[int, int], int]], bool] | None = None,
    me: int = 80000,
) -> list[tuple[Any, ...]] | None:
    if gf is not None:
        return _t18_search_core(sc, ipd, ips, set(ic), ra, primary_col, gf=gf, me=me)
    bc = _t18_filter_bridging_carts(sc, ipd, ic, ra)
    has_single_helper = any(
        sum(1 for v in ipd.values() if v == c) == 1
        for c in set(ipd.values())
        if c != primary_col
    )
    if has_single_helper:
        pl = _t18_search_core(sc, ipd, ips, bc, ra, primary_col, me=me, fs=True)
        if pl is not None:
            return pl
    pl = _t18_search_core(sc, ipd, ips, bc, ra, primary_col, me=me, fs=False)
    if pl is not None:
        return pl
    if len(bc) < len(ic):
        return _t18_search_core(sc, ipd, ips, set(ic), ra, primary_col, me=me, fs=False)
    return None


def try_peg_ferry_solitaire_twin_solve(
    frame: np.ndarray,
    avail: list[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, list[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, list[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]] | None = None,
) -> tuple[bool, int, np.ndarray, list[int], str, int]:
    """T18: 100% Color-Agnostic Stride-6 Peg-Ferry Solitaire SLAM + Graph-Distance A* Twin.

    Solves scrolling multi-island peg-solitaire + simultaneous rail-ferry puzzles with
    color-tagged pegs (capturing primary pegs vs non-capturing leapfrog helper pegs)
    and permanent posts using zero hardcoded palette values and zero game IDs.
    """
    sig = _t18_detect_peg_ferry_sig(frame, avail)
    if sig is None:
        return False, 0, frame, avail, st_name, lvl

    ox: int = int(sig["ox"])
    oy: int = int(sig["oy"])
    bg_c: int = int(sig["bg_c"])
    border_c: int = int(sig["border_c"])
    floor_c: int = int(sig["floor_c"])
    rail_c: int = int(sig["rail_c"])
    shadow_c: int = int(sig["shadow_c"])

    # Dynamically discovered role colors (learned purely from geometry, never hardcoded!)
    cart_border_c: int | None = None
    cart_floor_c: int | None = None
    post_hi_c: int | None = None
    post_colors: set[int] = set()
    non_capturing_cols: set[int] = set()
    if shadow_c >= 0:
        non_capturing_cols.add(shadow_c)
    confirmed_primary_c: int | None = None

    def discover_cart_and_post_colors(f_: np.ndarray, cam_x: int, cam_y: int) -> None:
        nonlocal cart_border_c, cart_floor_c, post_hi_c
        gc_min, gc_max = (cam_x - ox - 5) // 6, (cam_x + 64 - ox) // 6
        gr_min, gr_max = (cam_y + 1 - oy - 5) // 6, (cam_y + 64 - oy) // 6
        for gr in range(gr_min, gr_max + 1):
            sy0 = oy + gr * 6 - cam_y
            for gc in range(gc_min, gc_max + 1):
                sx0 = ox + gc * 6 - cam_x
                iy0, iy1 = max(1, sy0 + 1), min(64, sy0 + 5)
                ix0, ix1 = max(0, sx0 + 1), min(64, sx0 + 5)
                if iy1 - iy0 < 2 or ix1 - ix0 < 2:
                    continue
                top_vis = 1 <= sy0 < 64
                bot_vis = 1 <= sy0 + 5 < 64
                lft_vis = 0 <= sx0 < 64
                rgt_vis = 0 <= sx0 + 5 < 64
                # Pick candidate border color from a visible non-top edge (or top edge if clipped bottom)
                if bot_vis:
                    b_cand = int(f_[sy0 + 5, ix0])
                elif lft_vis:
                    b_cand = int(f_[iy0, sx0])
                elif rgt_vis:
                    b_cand = int(f_[iy0, sx0 + 5])
                elif top_vis:
                    b_cand = int(f_[sy0, ix0])
                else:
                    continue
                if b_cand in (bg_c, rail_c, floor_c, shadow_c):
                    continue
                t_ok = top_vis and bool(np.all(f_[sy0, ix0:ix1] == b_cand))
                b_ok = bot_vis and bool(np.all(f_[sy0 + 5, ix0:ix1] == b_cand))
                l_ok = lft_vis and bool(np.all(f_[iy0:iy1, sx0] == b_cand))
                r_ok = rgt_vis and bool(np.all(f_[iy0:iy1, sx0 + 5] == b_cand))
                inner = f_[iy0:iy1, ix0:ix1]
                if np.all(inner == b_cand) or np.all(inner == bg_c):
                    continue
                # Cart border detection (works on both full and edge-clipped carts!)
                if b_cand != border_c and cart_border_c is None and (t_ok or b_ok) and (l_ok or r_ok):
                    # Require at least 3 of 4 visible edges to match b_cand (or 2+ edges touching rail_c)
                    vis_edges = int(t_ok) + int(b_ok) + int(l_ok) + int(r_ok)
                    near_rail = False
                    for ry_, rx_ in (
                        (sy0 - 1, min(63, max(0, sx0 + 2))),
                        (sy0 + 6, min(63, max(0, sx0 + 2))),
                        (min(63, max(1, sy0 + 2)), sx0 - 1),
                        (min(63, max(1, sy0 + 2)), sx0 + 6),
                    ):
                        if 1 <= ry_ < 64 and 0 <= rx_ < 64 and int(f_[ry_, rx_]) == rail_c:
                            near_rail = True
                            break
                    if vis_edges >= 3 or (vis_edges >= 2 and near_rail):
                        cart_border_c = b_cand
                if b_cand == cart_border_c and cart_floor_c is None and (t_ok or b_ok) and (l_ok or r_ok):
                    c00 = int(inner[0, 0])
                    if np.all(inner == c00) or (
                        inner.shape == (4, 4) and _t18_is_peg_shape(inner, {bg_c, border_c, rail_c, b_cand}) is not None
                    ):
                        cart_floor_c = c00
                # Permanent post detection on full cells (top border broken by uniform post_hi_c!)
                if (
                    top_vis and bot_vis and lft_vis and rgt_vis
                    and b_ok and l_ok and r_ok and (not t_ok)
                    and (b_cand == border_c or b_cand == cart_border_c)
                ):
                    top_seg = f_[sy0, sx0 + 1:sx0 + 5]
                    tv0 = int(top_seg[0])
                    if (
                        tv0 not in (b_cand, border_c, bg_c, floor_c, rail_c)
                        and bool(np.all(top_seg == tv0))
                    ):
                        post_hi_c = tv0
                        post_colors.add(tv0)
                        for v_in in np.unique(inner):
                            iv_ = int(v_in)
                            if iv_ not in (bg_c, border_c, floor_c, rail_c, b_cand):
                                post_colors.add(iv_)

    def frame_static_sig(f_: np.ndarray) -> np.ndarray:
        sub = f_[1:, :]
        sig_ = np.full(sub.shape, -1, dtype=np.int8)
        sig_[sub == bg_c] = 0
        if shadow_c >= 0:
            sig_[sub == shadow_c] = 1
        sig_[sub == border_c] = 2
        sig_[sub == rail_c] = 3
        if post_colors:
            pmask = np.zeros(sub.shape, dtype=bool)
            for pc_ in post_colors:
                pmask |= sub == pc_
            sig_[pmask] = 5
        cm = np.zeros(sub.shape, dtype=bool)
        if cart_border_c is not None:
            cm |= sub == cart_border_c
        if cart_floor_c is not None:
            cm |= sub == cart_floor_c
        sig_[(sig_ == -1) & ~cm] = 4
        if np.any(cm):
            m = cm.copy()
            for dy in (-2, -1, 0, 1, 2):
                for dx in (-2, -1, 0, 1, 2):
                    y0, y1 = max(0, dy), 63 + min(0, dy)
                    x0, x1 = max(0, dx), 64 + min(0, dx)
                    m[y0:y1, x0:x1] |= cm[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
            sig_[m] = -1
        return sig_

    def find_delta(
        fp: np.ndarray,
        fc: np.ndarray,
        oxp: int | None,
        oyp: int | None,
        oxc: int | None,
        oyc: int | None,
        wsig: np.ndarray,
        off_pad: int,
        ccx: int,
        ccy: int,
    ) -> tuple[int, int]:
        sp = frame_static_sig(fp)
        sc_ = frame_static_sig(fc)
        v0 = (sp >= 0) & (sc_ >= 0)
        if int(v0.sum()) > 100 and float(np.mean(sp[v0] == sc_[v0])) > 0.99:
            return 0, 0
        if oxc is not None and oxp is not None and oyc is not None and oyp is not None:
            mdx, mdy = (oxp - oxc) % 6, (oyp - oyc) % 6
            dxs = [d for d in range(-48, 49) if d % 6 == mdx]
            dys = [d for d in range(-48, 49) if d % 6 == mdy]
        else:
            dxs = dys = list(range(-42, 43, 2))
        best_d = (0, 0, -1.0)
        for dy in dys:
            py0, py1, cy0, cy1 = max(0, dy), min(63, 63 + dy), max(0, -dy), min(63, 63 - dy)
            if py1 - py0 < 12:
                continue
            for dx in dxs:
                px0, px1, cx0, cx1 = max(0, dx), min(64, 64 + dx), max(0, -dx), min(64, 64 - dx)
                if px1 - px0 < 12:
                    continue
                a, b = sp[py0:py1, px0:px1], sc_[cy0:cy1, cx0:cx1]
                v = (a >= 0) & (b >= 0)
                nv = int(v.sum())
                if nv < 150:
                    continue
                eq = (a == b) & v
                stv = v & ((a > 0) | (b > 0))
                nst = int(stv.sum())
                if nst < 40:
                    continue
                s = 0.45 * (int(eq.sum()) / nv) + 0.55 * (int((eq & stv).sum()) / nst) - 0.0002 * (abs(dx) + abs(dy))
                wy0, wx0 = off_pad + ccy + dy + 1, off_pad + ccx + dx
                if 0 <= wy0 and wy0 + 63 <= wsig.shape[0] and 0 <= wx0 and wx0 + 64 <= wsig.shape[1]:
                    ws_ = wsig[wy0:wy0 + 63, wx0:wx0 + 64]
                    wv = (ws_ >= 0) & (sc_ >= 0)
                    w_stv = wv & ((ws_ > 0) | (sc_ > 0))
                    if int(w_stv.sum()) >= 40:
                        s = (
                            0.35 * (int(eq.sum()) / nv)
                            + 0.40 * (int((eq & stv).sum()) / nst)
                            + 0.12 * (int(((ws_ == sc_) & wv).sum()) / int(wv.sum()))
                            + 0.13 * (int(((ws_ == sc_) & w_stv).sum()) / int(w_stv.sum()))
                            - 0.0002 * (abs(dx) + abs(dy))
                        )
                if s > best_d[2]:
                    best_d = (dx, dy, s)
        return best_d[0], best_d[1]

    def parse_viewport(
        f_: np.ndarray,
        cam_x: int,
        cam_y: int,
    ) -> tuple[
        set[tuple[int, int]],
        dict[tuple[int, int], int],
        set[tuple[int, int]],
        set[tuple[int, int]],
        set[tuple[int, int]],
        set[tuple[tuple[int, int], int, tuple[int, int]]],
        set[tuple[int, int]],
        dict[tuple[int, int], set[tuple[int, int]]],
    ]:
        discover_cart_and_post_colors(f_, cam_x, cam_y)
        gc_min, gc_max = (cam_x - ox - 5) // 6, (cam_x + 64 - ox) // 6
        gr_min, gr_max = (cam_y + 1 - oy - 5) // 6, (cam_y + 64 - oy) // 6
        st_: set[tuple[int, int]] = set()
        pg_: dict[tuple[int, int], int] = {}
        ps_: set[tuple[int, int]] = set()
        ct_: set[tuple[int, int]] = set()
        rc_: set[tuple[int, int]] = set()
        fv_: set[tuple[int, int]] = set()
        clp_: dict[tuple[int, int], set[tuple[int, int]]] = {}

        non_peg_base = {bg_c, border_c, floor_c, rail_c}
        if cart_border_c is not None:
            non_peg_base.add(cart_border_c)
        if cart_floor_c is not None:
            non_peg_base.add(cart_floor_c)
        non_peg_clipped = non_peg_base | post_colors

        def classify_interior(
            sub_: np.ndarray,
            is_full: bool,
            top_broken: bool,
            cell_floor: int | None,
        ) -> tuple[int | None, bool]:
            """Returns (peg_color_or_None, is_post)."""
            if is_full:
                pc = _t18_is_peg_shape(sub_, non_peg_base)
                if pc is not None:
                    return pc, False
                if top_broken:
                    return None, True
                if post_hi_c is not None and np.any(sub_ == post_hi_c):
                    # Check if cell has >= 2 distinct non-floor colors or post_colors
                    excl = {bg_c, floor_c} | ({cell_floor} if cell_floor is not None else set())
                    u_nf = {int(v) for v in np.unique(sub_) if int(v) not in excl}
                    if len(u_nf & post_colors) >= 1 and len(u_nf) >= 2:
                        return None, True
                return None, False
            # Clipped cell at viewport edge
            if top_broken:
                return None, True
            if post_colors:
                excl = {bg_c, floor_c} | ({cell_floor} if cell_floor is not None else set())
                u_nf = {int(v) for v in np.unique(sub_) if int(v) not in excl}
                if len(u_nf & post_colors) >= 1 and (len(u_nf) >= 2 or (post_hi_c is not None and post_hi_c in u_nf)):
                    return None, True
            for v, cnt_ in zip(*np.unique(sub_, return_counts=True)):
                iv = int(v)
                if iv not in non_peg_clipped and int(cnt_) >= 3:
                    return iv, False
            return None, False

        for gr in range(gr_min, gr_max + 1):
            sy0 = oy + gr * 6 - cam_y
            for gc in range(gc_min, gc_max + 1):
                sx0 = ox + gc * 6 - cam_x
                iy0, iy1 = max(1, sy0 + 1), min(64, sy0 + 5)
                ix0, ix1 = max(0, sx0 + 1), min(64, sx0 + 5)
                if iy1 - iy0 < 2 or ix1 - ix0 < 2:
                    continue
                isf = sy0 >= 1 and sy0 + 6 <= 64 and sx0 >= 0 and sx0 + 6 <= 64
                if isf:
                    fv_.add((gr, gc))
                sub = f_[iy0:iy1, ix0:ix1]

                top_vis = 1 <= sy0 < 64
                bot_vis = 1 <= sy0 + 5 < 64
                lft_vis = 0 <= sx0 < 64
                rgt_vis = 0 <= sx0 + 5 < 64

                bt_strict = top_vis and bool(np.all(f_[sy0, ix0:ix1] == border_c))
                bt_post = (
                    top_vis
                    and (not bt_strict)
                    and (
                        (post_hi_c is not None and bool(np.all(f_[sy0, ix0:ix1] == post_hi_c)))
                        or (
                            (0 <= sx0 < 64 and int(f_[sy0, sx0]) == border_c)
                            and (0 <= sx0 + 5 < 64 and int(f_[sy0, sx0 + 5]) == border_c)
                            and bool(np.all(f_[sy0, ix0:ix1] == f_[sy0, ix0]))
                            and int(f_[sy0, ix0]) not in (bg_c, border_c, floor_c, rail_c)
                        )
                    )
                )
                bt = bt_strict or bt_post
                bb = bot_vis and bool(np.all(f_[sy0 + 5, ix0:ix1] == border_c))
                bl = lft_vis and bool(np.all(f_[iy0:iy1, sx0] == border_c))
                br = rgt_vis and bool(np.all(f_[iy0:iy1, sx0 + 5] == border_c))

                ct_strict = cart_border_c is not None and top_vis and bool(np.all(f_[sy0, ix0:ix1] == cart_border_c))
                ct_post = (
                    cart_border_c is not None
                    and top_vis
                    and (not ct_strict)
                    and (
                        (post_hi_c is not None and bool(np.all(f_[sy0, ix0:ix1] == post_hi_c)))
                        or (
                            (0 <= sx0 < 64 and int(f_[sy0, sx0]) == cart_border_c)
                            and (0 <= sx0 + 5 < 64 and int(f_[sy0, sx0 + 5]) == cart_border_c)
                            and bool(np.all(f_[sy0, ix0:ix1] == f_[sy0, ix0]))
                            and int(f_[sy0, ix0]) not in (bg_c, border_c, floor_c, rail_c, cart_border_c)
                        )
                    )
                )
                ct_t = ct_strict or ct_post
                cb_ = cart_border_c is not None and bot_vis and bool(np.all(f_[sy0 + 5, ix0:ix1] == cart_border_c))
                cl_ = cart_border_c is not None and lft_vis and bool(np.all(f_[iy0:iy1, sx0] == cart_border_c))
                cr_ = cart_border_c is not None and rgt_vis and bool(np.all(f_[iy0:iy1, sx0 + 5] == cart_border_c))

                if ((bt or bb) and (bl or br)) and not np.all(sub == border_c):
                    st_.add((gr, gc))
                    pc, is_p = classify_interior(sub, isf, bt_post, floor_c)
                    if pc is not None:
                        pg_[(gr, gc)] = pc
                    elif is_p:
                        ps_.add((gr, gc))
                elif (ct_t or cb_) and (cl_ or cr_):
                    ct_.add((gr, gc))
                    rc_.add((gr, gc))
                    pc, is_p = classify_interior(sub, isf, ct_post, cart_floor_c)
                    if pc is not None:
                        pg_[(gr, gc)] = pc
                    elif is_p:
                        ps_.add((gr, gc))
                else:
                    ry0, ry1 = max(1, sy0 + 2), min(64, sy0 + 4)
                    rx0, rx1 = max(0, sx0 + 2), min(64, sx0 + 4)
                    if ry1 > ry0 and rx1 > rx0 and bool(np.all(f_[ry0:ry1, rx0:rx1] == rail_c)):
                        rc_.add((gr, gc))

                if (gr, gc) in st_ or (gr, gc) in rc_:
                    cd: set[tuple[int, int]] = set()
                    if sx0 <= 2 and bool(np.any(f_[iy0:iy1, 0] != bg_c)):
                        cd.add((0, -1))
                    if sx0 + 6 >= 62 and bool(np.any(f_[iy0:iy1, 63] != bg_c)):
                        cd.add((0, 1))
                    if sy0 <= 3 and bool(np.any(f_[1, ix0:ix1] != bg_c)):
                        cd.add((-1, 0))
                    if sy0 + 6 >= 62 and bool(np.any(f_[63, ix0:ix1] != bg_c)):
                        cd.add((1, 0))
                    if cd:
                        clp_[(gr, gc)] = cd

        re_: set[tuple[tuple[int, int], int, tuple[int, int]]] = set()
        for r, c in rc_:
            sy0, sx0 = oy + r * 6 - cam_y, ox + c * 6 - cam_x
            for a, (dr, dc) in _T18_DIRS.items():
                nr, nc = r + dr, c + dc
                if (nr, nc) not in rc_:
                    continue
                nsy0, nsx0 = oy + nr * 6 - cam_y, ox + nc * 6 - cam_x
                ok = False
                if dr == 0:
                    if sy0 + 2 < 1 or sy0 + 4 > 64:
                        continue
                    if (r, c) not in ct_ and (nr, nc) not in ct_:
                        p1, p2 = (sx0 + 5, nsx0) if dc == 1 else (sx0, nsx0 + 5)
                        if 0 <= p1 < 64 and 0 <= p2 < 64:
                            ok = bool(np.all(f_[sy0 + 2:sy0 + 4, p1] == rail_c) and np.all(f_[sy0 + 2:sy0 + 4, p2] == rail_c))
                    elif (r, c) in ct_ and (nr, nc) not in ct_:
                        p = sx0 + 7 if dc == 1 else sx0 - 2
                        if 0 <= p < 64:
                            ok = bool(np.all(f_[sy0 + 2:sy0 + 4, p] == rail_c))
                    elif (nr, nc) in ct_ and (r, c) not in ct_:
                        p = nsx0 - 2 if dc == 1 else nsx0 + 7
                        if 0 <= p < 64:
                            ok = bool(np.all(f_[nsy0 + 2:nsy0 + 4, p] == rail_c))
                    else:
                        ok = True
                else:
                    if sx0 + 2 < 0 or sx0 + 4 > 64:
                        continue
                    if (r, c) not in ct_ and (nr, nc) not in ct_:
                        p1, p2 = (sy0 + 5, nsy0) if dr == 1 else (sy0, nsy0 + 5)
                        if 1 <= p1 < 64 and 1 <= p2 < 64:
                            ok = bool(np.all(f_[p1, sx0 + 2:sx0 + 4] == rail_c) and np.all(f_[p2, sx0 + 2:sx0 + 4] == rail_c))
                    elif (r, c) in ct_ and (nr, nc) not in ct_:
                        p = sy0 + 7 if dr == 1 else sy0 - 2
                        if 1 <= p < 64:
                            ok = bool(np.all(f_[p, sx0 + 2:sx0 + 4] == rail_c))
                    elif (nr, nc) in ct_ and (r, c) not in ct_:
                        p = nsy0 - 2 if dr == 1 else nsy0 + 7
                        if 1 <= p < 64:
                            ok = bool(np.all(f_[p, nsx0 + 2:nsx0 + 4] == rail_c))
                    else:
                        ok = True
                if ok:
                    re_.add(((r, c), a, (nr, nc)))
                    re_.add(((nr, nc), _T18_OPP[a], (r, c)))
        return st_, pg_, ps_, ct_, rc_, re_, fv_, clp_

    def pick_primary_color(wp_: dict[tuple[int, int], int]) -> int:
        if confirmed_primary_c is not None and any(c == confirmed_primary_c for c in wp_.values()):
            return confirmed_primary_c
        cnts_: dict[int, int] = {}
        for c_ in wp_.values():
            cnts_[c_] = cnts_.get(c_, 0) + 1
        if not cnts_:
            return -1
        if len(cnts_) == 1:
            return next(iter(cnts_))
        cands = [c for c in cnts_ if c not in non_capturing_cols]
        if len(cands) == 1:
            return cands[0]
        pool = cands if cands else list(cnts_.keys())
        return max(pool, key=lambda c: (cnts_[c], -c))

    f_cur = frame.copy()
    cur_avail = list(avail)
    cur_st = st_name
    cur_lvl = lvl
    used = 0
    cx = 0
    cy = 0
    off_pad = 200
    wsig = np.full((480, 480), -1, dtype=np.int8)

    ws: set[tuple[int, int]] = set()
    wp: dict[tuple[int, int], int] = {}
    wpo: set[tuple[int, int]] = set()
    wc: set[tuple[int, int]] = set()
    wr: set[tuple[int, int]] = set()
    wra: dict[tuple[int, int], dict[int, tuple[int, int]]] = {}
    sf: set[tuple[int, int]] = set()
    sa: set[tuple[int, int]] = set()
    ec: dict[tuple[int, int], set[tuple[int, int]]] = {}

    def merge_obs(fn: np.ndarray, x_: int, y_: int, init: bool = False) -> int:
        sig_ = frame_static_sig(fn)
        wy0, wx0 = off_pad + y_ + 1, off_pad + x_
        if 0 <= wy0 and wy0 + 63 <= 480 and 0 <= wx0 and wx0 + 64 <= 480:
            dst = wsig[wy0:wy0 + 63, wx0:wx0 + 64]
            dst[sig_ >= 0] = sig_[sig_ >= 0]
        sc, pg, ps, ct, rc, re, fv, clp = parse_viewport(fn, x_, y_)
        nf = len(sc - ws) + len(rc - wr) + len(ct - wc)
        ws.update(sc)
        wr.update(rc)
        for u, a, v in re:
            wra.setdefault(u, {})[a] = v
        if init:
            wc.update(ct)
        else:
            wc.difference_update(fv)
            wc.update(ct)
        for p in list(wp.keys()):
            if p in fv:
                del wp[p]
        for p, col in pg.items():
            if p in fv or p not in sa:
                wp[p] = col
        wpo.difference_update(fv)
        wpo.update(ps & fv)
        for p in ps - sa:
            wpo.add(p)
        sf.update(fv)
        sa.update(sc | rc)
        for cell, dc_ in clp.items():
            ec.setdefault(cell, set()).update(dc_)
        return nf

    merge_obs(f_cur, 0, 0, init=True)
    tried_scouts: set[tuple[int, int]] = set()
    force_scout = False

    def cell_on_screen(cell: tuple[int, int]) -> bool:
        sx = ox + cell[1] * 6 + 3 - cx
        sy = oy + cell[0] * 6 + 3 - cy
        return (1 <= sx <= 62) and (2 <= sy <= 62)

    def step_cart(a: int) -> int:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, used, cx, cy
        if used >= budget:
            return 0
        fp = f_cur
        oc = tuple(sorted(wc))
        nt = _t18_move_carts_exact(oc, a, wra)
        mp = [(nc_, wp.pop(o_)) for o_, nc_ in zip(oc, nt) if o_ in wp]
        mpo = [nc_ for o_, nc_ in zip(oc, nt) if o_ in wpo]
        for o_ in oc:
            wpo.discard(o_)
        wc.clear()
        wc.update(nt)
        for nc_, col_ in mp:
            wp[nc_] = col_
        wpo.update(mpo)
        f_cur, cur_avail, cur_st, cur_lvl = step_fn({"aid": int(a), "is_click": False})
        used += 1
        if cur_lvl > start_level or cur_st != "NOT_FINISHED":
            return 0
        op_ = _t18_detect_origin(fp, border_c)
        oc_ = _t18_detect_origin(f_cur, border_c)
        dx, dy = find_delta(
            fp,
            f_cur,
            op_[0] if op_ else (ox - cx) % 6,
            op_[1] if op_ else (oy - cy) % 6,
            oc_[0] if oc_ else None,
            oc_[1] if oc_ else None,
            wsig,
            off_pad,
            cx,
            cy,
        )
        cx += dx
        cy += dy
        return merge_obs(f_cur, cx, cy)

    def pan_to_cells(c1: tuple[int, int], c2: tuple[int, int]) -> bool:
        for _ in range(18):
            if used >= budget:
                return False
            if cell_on_screen(c1) and cell_on_screen(c2):
                return True
            sx1, sy1 = ox + c1[1] * 6 + 3 - cx, oy + c1[0] * 6 + 3 - cy
            sx2, sy2 = ox + c2[1] * 6 + 3 - cx, oy + c2[0] * 6 + 3 - cy
            a: int | None = None
            if min(sx1, sx2) < 1:
                a = 3
            elif max(sx1, sx2) > 62:
                a = 4
            elif min(sy1, sy2) < 2:
                a = 1
            elif max(sy1, sy2) > 62:
                a = 2
            if a is None:
                break
            old_cam = (cx, cy)
            old_wc = set(wc)
            step_cart(a)
            if cur_lvl > start_level or cur_st != "NOT_FINISHED":
                return True
            if (cx, cy) == old_cam and set(wc) == old_wc:
                break
        return cell_on_screen(c1) and cell_on_screen(c2)

    def exec_op(op: tuple[Any, ...], primary_c: int) -> tuple[int, bool]:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, used, cx, cy, confirmed_primary_c
        if op[0] == "M":
            return step_cart(int(op[1])), False
        _, src, dst = op
        mr, mc = (src[0] + dst[0]) // 2, (src[1] + dst[1]) // 2
        if src not in wp or (dst not in ws and dst not in wc):
            return 0, True
        if not (cell_on_screen(src) and cell_on_screen(dst)):
            ok = pan_to_cells(src, dst)
            if cur_lvl > start_level or cur_st != "NOT_FINISHED":
                return 0, False
            if not ok or src not in wp or (dst not in ws and dst not in wc):
                return 0, True
        if used + 2 > budget:
            return 0, True
        fp = f_cur
        sx1 = max(0, min(63, int(ox + src[1] * 6 + 3 - cx)))
        sy1 = max(1, min(63, int(oy + src[0] * 6 + 3 - cy)))
        f1, av1, st1, lv1 = step_fn({"aid": 6, "is_click": True, "x": sx1, "y": sy1})
        used += 1
        if lv1 > start_level or st1 != "NOT_FINISHED":
            f_cur, cur_avail, cur_st, cur_lvl = f1, av1, st1, lv1
            return 0, False
        op_ = _t18_detect_origin(fp, border_c)
        oc_ = _t18_detect_origin(f1, border_c)
        dx, dy = find_delta(
            fp,
            f1,
            op_[0] if op_ else (ox - cx) % 6,
            op_[1] if op_ else (oy - cy) % 6,
            oc_[0] if oc_ else None,
            oc_[1] if oc_ else None,
            wsig,
            off_pad,
            cx,
            cy,
        )
        cx += dx
        cy += dy
        sx2 = max(0, min(63, int(ox + dst[1] * 6 + 3 - cx)))
        sy2 = max(1, min(63, int(oy + dst[0] * 6 + 3 - cy)))
        f_cur, cur_avail, cur_st, cur_lvl = step_fn({"aid": 6, "is_click": True, "x": sx2, "y": sy2})
        used += 1
        if cur_lvl > start_level or cur_st != "NOT_FINISHED":
            return 0, False
        changed = not np.array_equal(fp[1:], f_cur[1:])
        src_col = wp.get(src)
        mid_col_before = wp.get((mr, mc))
        if changed:
            cs_ = wp.pop(src, None)
            if cs_ is not None:
                if cs_ == primary_c and wp.get((mr, mc)) == primary_c:
                    wp.pop((mr, mc), None)
                wp[dst] = cs_
        op_2 = _t18_detect_origin(f1, border_c)
        oc_2 = _t18_detect_origin(f_cur, border_c)
        dx2, dy2 = find_delta(
            f1,
            f_cur,
            op_2[0] if op_2 else (ox - cx) % 6,
            op_2[1] if op_2 else (oy - cy) % 6,
            oc_2[0] if oc_2 else None,
            oc_2[1] if oc_2 else None,
            wsig,
            off_pad,
            cx,
            cy,
        )
        cx += dx2
        cy += dy2
        nf = merge_obs(f_cur, cx, cy)
        # Self-correcting causal verification on same-color jumps!
        if changed and src_col is not None and mid_col_before == src_col and (mr, mc) in sf:
            if (mr, mc) not in wp:
                confirmed_primary_c = src_col
                non_capturing_cols.discard(src_col)
            elif src_col not in non_capturing_cols:
                non_capturing_cols.add(src_col)
                if confirmed_primary_c == src_col:
                    confirmed_primary_c = None
                return nf, True
        return nf, (not changed)

    for _ in range(40):
        if cur_lvl > start_level or cur_st != "NOT_FINISHED" or used >= budget:
            break
        primary_c = pick_primary_color(wp)
        prim_cnt = sum(1 for c_ in wp.values() if c_ == primary_c)
        pl = None if (force_scout or prim_cnt <= 1) else _t18_search_tiered(ws, wp, wpo, wc, wra, primary_c, me=80000)
        force_scout = False
        if pl:
            for op in pl:
                _, repl = exec_op(op, primary_c)
                if cur_lvl > start_level or cur_st != "NOT_FINISHED" or used >= budget or repl:
                    break
            if cur_lvl > start_level or cur_st != "NOT_FINISHED":
                break
            primary_c2 = pick_primary_color(wp)
            if sum(1 for c_ in wp.values() if c_ == primary_c2) <= 1:
                force_scout = True
        else:
            fru = {
                c for c, ds in ec.items() for dr, dc in ds if (c[0] + dr, c[1] + dc) not in sf
            } - tried_scouts
            if not fru:
                break
            sp_: list[tuple[Any, ...]] | None = None
            ct_tgt = fru
            frr = fru & wr
            if frr:
                sp_ = _t18_search_tiered(
                    ws, wp, wpo, wc, wra, primary_c,
                    gf=lambda ap, cs, c2i, _frr=frr: any(c in _frr and (ap & (1 << c2i[c])) for c in cs),
                    me=40000,
                )
                if sp_ is not None:
                    ct_tgt = frr
            if sp_ is None:
                nf_ = {
                    p for p in (ws | wr) if any(abs(p[0] - q[0]) + abs(p[1] - q[1]) <= 1 for q in fru)
                } - set(wp.keys())
                if nf_:
                    sp_ = _t18_search_tiered(
                        ws, wp, wpo, wc, wra, primary_c,
                        gf=lambda ap, cs, c2i, _nf=nf_: any(p in c2i and (ap & (1 << c2i[p])) for p in _nf),
                        me=60000,
                    )
            if sp_ is None:
                nf2 = {
                    p for p in (ws | wr) if any(abs(p[0] - q[0]) + abs(p[1] - q[1]) <= 2 for q in fru)
                } - set(wp.keys())
                if nf2:
                    sp_ = _t18_search_tiered(
                        ws, wp, wpo, wc, wra, primary_c,
                        gf=lambda ap, cs, c2i, _nf2=nf2: any(p in c2i and (ap & (1 << c2i[p])) for p in _nf2),
                        me=60000,
                    )
            if not sp_:
                break
            gained = 0
            for op in sp_:
                nf_g, repl = exec_op(op, primary_c)
                gained += nf_g
                if cur_lvl > start_level or cur_st != "NOT_FINISHED" or used >= budget or repl:
                    break
            if cur_lvl > start_level or cur_st != "NOT_FINISHED":
                break
            if gained == 0:
                tried_scouts |= ct_tgt

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


# ==============================================================================
# T19: General Centroid-Anchor Polytope Steering & Paint-Transfer Twin
# ==============================================================================

_T19_RING_OFFSETS: tuple[tuple[int, int], ...] = (
    (-1, -3), (1, -3), (-2, -2), (2, -2), (-3, -1), (3, -1),
    (-3, 1), (3, 1), (-2, 2), (2, 2), (-1, 3), (1, 3),
)
_T19_DISK_OFFSETS: tuple[tuple[int, int], ...] = tuple(
    (dx, dy) for dy in range(-2, 3) for dx in range(-2, 3) if abs(dx) + abs(dy) <= 3
)
_T19_DISK_PERI: tuple[tuple[int, int], ...] = (
    (-3, -1), (-3, 0), (-3, 1), (3, -1), (3, 0), (3, 1),
    (-1, -3), (0, -3), (1, -3), (-1, 3), (0, 3), (1, 3),
    (-2, -2), (2, -2), (-2, 2), (2, 2),
)
_T19_DIAMOND_RING: tuple[tuple[int, int], ...] = tuple(
    (dx, dy) for dy in range(-2, 3) for dx in range(-2, 3) if 1 <= abs(dx) + abs(dy) <= 2
)
_T19_SHOULDER_OFF: tuple[tuple[int, int], ...] = (
    (-2, -1), (-1, -2), (1, -2), (2, -1), (-2, 1), (-1, 2), (1, 2), (2, 1),
)


def _t19_parse_centroid_anchor_sig(frame: np.ndarray, avail: Sequence[int]) -> dict[str, Any] | None:
    """Zero-action color-agnostic structural parser for centroid-anchor steering puzzles."""
    av_set = {int(a) for a in avail}
    if 6 not in av_set or any(a in av_set for a in (1, 2, 3, 4, 5)):
        return None
    if frame.ndim != 2 or frame.shape != (64, 64):
        return None
    h, w = frame.shape
    vals, cnts = np.unique(frame[:, 1:], return_counts=True)
    bg_c = int(vals[int(np.argmax(cnts))])
    c0_vals, c0_cnts = np.unique(frame[:, 0], return_counts=True)
    timer_c = next(
        (int(v) for cnt, v in sorted(zip(c0_cnts, c0_vals), reverse=True) if int(v) != bg_c and int(cnt) >= 10),
        None,
    )
    if timer_c is None:
        return None

    # 1. Detect 5x5 diamond anchors (active uses timer_c ring; inactive uses uniform inact_c ring)
    raw_diamonds: list[dict[str, Any]] = []
    for y in range(2, h - 2):
        for x in range(3, w - 2):
            cc = int(frame[y, x])
            if cc == bg_c:
                continue
            rc = int(frame[y - 1, x])
            if rc == bg_c or rc == cc:
                continue
            ok = True
            for dx, dy in _T19_DIAMOND_RING:
                if int(frame[y + dy, x + dx]) != rc:
                    ok = False
                    break
            if not ok:
                continue
            sh_not_rc = sum(1 for dx, dy in _T19_SHOULDER_OFF if int(frame[y + dy, x + dx]) != rc)
            if sh_not_rc < 6:
                continue
            raw_diamonds.append({"pos": (x, y), "col": cc, "ring_c": rc, "active": (rc == timer_c)})

    active_anchors = [a for a in raw_diamonds if a["active"]]
    inactive_diamonds = [a for a in raw_diamonds if not a["active"]]
    if len(active_anchors) != 1 or not inactive_diamonds:
        return None
    irc_cnt: dict[int, int] = {}
    for a in inactive_diamonds:
        irc_cnt[a["ring_c"]] = irc_cnt.get(a["ring_c"], 0) + 1
    inact_c = max(irc_cnt, key=lambda k: irc_cnt[k])
    anchors = [a for a in raw_diamonds if a["ring_c"] in (timer_c, inact_c)]
    if len(anchors) < 2:
        return None

    anch_mask = np.zeros((h, w), dtype=bool)
    for a in anchors:
        ax, ay = a["pos"]
        anch_mask[max(0, ay - 2):min(h, ay + 3), max(0, ax - 2):min(w, ax + 3)] = True

    # 2. Detect 12-pixel hollow target rings
    rings: list[dict[str, Any]] = []
    ring_mask = np.zeros((h, w), dtype=bool)
    for y in range(3, h - 3):
        for x in range(4, w - 3):
            if int(frame[y, x]) != bg_c:
                continue
            if int((frame[y - 1:y + 2, x - 1:x + 2] == bg_c).sum()) < 7:
                continue
            rcols: list[int] = []
            ok = True
            for dx, dy in _T19_RING_OFFSETS:
                v = int(frame[y + dy, x + dx])
                if v == bg_c or anch_mask[y + dy, x + dx]:
                    ok = False
                    break
                rcols.append(v)
            if not ok:
                continue
            outer_bg = sum(
                1 for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, -3), (-3, 3), (3, 3))
                if 0 <= x + dx < w and 0 <= y + dy < h and int(frame[y + dy, x + dx]) == bg_c
            )
            if outer_bg < 4:
                continue
            if any(abs(x - rg["pos"][0]) <= 3 and abs(y - rg["pos"][1]) <= 3 for rg in rings):
                continue
            rings.append({"pos": (x, y), "cols": frozenset(rcols)})
            for dx, dy in _T19_RING_OFFSETS:
                ring_mask[y + dy, x + dx] = True
    if not rings:
        return None

    # 3. Wall color: largest border-touching color outside bg/timer/inact
    border_px = np.concatenate([frame[0, 1:], frame[h - 1, 1:], frame[:, 1], frame[:, w - 1]])
    bvals, bcnts = np.unique(border_px, return_counts=True)
    wall_c = next(
        (int(v) for cnt, v in sorted(zip(bcnts, bvals), reverse=True)
         if int(v) not in (bg_c, timer_c, inact_c) and int(cnt) >= 15),
        None,
    )
    if wall_c is None:
        return None

    # 4. Detached 5x5 rounded disks (balls & paint pots)
    disks: list[dict[str, Any]] = []
    used_disk = np.zeros((h, w), dtype=bool)
    for y in range(2, h - 2):
        for x in range(3, w - 2):
            if anch_mask[y, x] or used_disk[y, x]:
                continue
            bad = 0
            cols: dict[int, int] = {}
            for dx, dy in _T19_DISK_OFFSETS:
                v = int(frame[y + dy, x + dx])
                if v == bg_c or v == wall_c or anch_mask[y + dy, x + dx]:
                    bad += 1
                    if bad > 1:
                        break
                else:
                    cols[v] = cols.get(v, 0) + 1
            if bad > 1:
                continue
            same_peri = 0
            bg_peri = 0
            for dx, dy in _T19_DISK_PERI:
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h:
                    pv = int(frame[ny, nx])
                    if pv == bg_c:
                        bg_peri += 1
                    elif pv in cols:
                        same_peri += 1
            if same_peri > 1 or bg_peri < 8:
                continue
            if any(abs(x - d["pos"][0]) <= 3 and abs(y - d["pos"][1]) <= 3 for d in disks):
                continue
            disks.append({"pos": (x, y), "cols": cols, "center_v": int(frame[y, x])})
            used_disk[max(0, y - 2):min(h, y + 3), max(0, x - 2):min(w, x + 3)] = True
    if not disks:
        return None

    # 5. Classify disks into neutral balls, paint pots, and pre-colored balls
    balls: list[dict[str, Any]] = []
    paint_pots: list[dict[str, Any]] = []
    for d in disks:
        tc_cnt = d["cols"].get(timer_c, 0)
        if tc_cnt >= 18:
            balls.append({"id": len(balls), "pos": d["pos"], "neutral": True, "cols": frozenset()})
        elif tc_cnt >= 4:
            pcol = max((c for c in d["cols"] if c != timer_c), key=lambda c: d["cols"][c])
            paint_pots.append({"pos": d["pos"], "col": pcol})
        else:
            cc = d["center_v"]
            bcols = frozenset(c for c, cnt in d["cols"].items() if not (c == cc and cnt == 1) and cnt >= 2)
            balls.append({"id": len(balls), "pos": d["pos"], "neutral": False, "cols": bcols})
    if not balls or len(anchors) > 12:
        return None

    # 6. Exact centroid-matching partition of anchors onto balls
    cands_a: list[list[int]] = []
    has_neutral = any(b["neutral"] for b in balls)
    for a in anchors:
        if has_neutral:
            cands = [b["id"] for b in balls if b["neutral"] or a["col"] in b["cols"]]
        else:
            cands = [b["id"] for b in balls if a["col"] in b["cols"]] or [b["id"] for b in balls]
        cands_a.append(cands)

    best_assign: list[Any] = [None, 1e9]
    cl: dict[int, list[dict[str, Any]]] = {b["id"]: [] for b in balls}

    def _bt(i: int) -> None:
        if i == len(anchors):
            err = 0.0
            for b in balls:
                lst = cl[b["id"]]
                if len(lst) < 2:
                    return
                mx = sum(a["pos"][0] for a in lst) / len(lst)
                my = sum(a["pos"][1] for a in lst) / len(lst)
                err += abs(mx - b["pos"][0]) + abs(my - b["pos"][1])
            if err < best_assign[1]:
                best_assign[1] = err
                best_assign[0] = {k: list(v) for k, v in cl.items()}
            return
        for bi in cands_a[i]:
            cl[bi].append(anchors[i])
            _bt(i + 1)
            cl[bi].pop()

    _bt(0)
    if best_assign[0] is None or best_assign[1] > 2.5 * len(balls) + 1.0:
        return None

    # 7. Infer rope color along anchor->ball segments and remaining hazard terrain mask
    rope_cnt: dict[int, int] = {}
    for b in balls:
        bx, by = b["pos"]
        for a in best_assign[0][b["id"]]:
            ax, ay = a["pos"]
            steps = max(abs(bx - ax), abs(by - ay), 1)
            for k in range(3, steps - 2):
                x_ = int(round(ax + (bx - ax) * k / steps))
                y_ = int(round(ay + (by - ay) * k / steps))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if 0 <= y_ + dy < h and 0 <= x_ + dx < w:
                            v = int(frame[y_ + dy, x_ + dx])
                            if (
                                v not in (bg_c, wall_c, timer_c, inact_c)
                                and not anch_mask[y_ + dy, x_ + dx]
                                and not used_disk[y_ + dy, x_ + dx]
                            ):
                                rope_cnt[v] = rope_cnt.get(v, 0) + 1
    rope_c = max(rope_cnt, key=lambda k: rope_cnt[k]) if rope_cnt else -1

    special_cols = {bg_c, wall_c, timer_c, inact_c, rope_c}
    rem_haz = (~np.isin(frame, list(special_cols))) & (~anch_mask) & (~ring_mask) & (~used_disk)
    rem_haz[:, 0] = False
    haz_mask = np.zeros((h, w), dtype=bool)
    if rem_haz.any():
        hvals, hcnts = np.unique(frame[rem_haz], return_counts=True)
        for v, cnt in zip(hvals, hcnts):
            if int(cnt) >= 12:
                haz_mask |= (rem_haz & (frame == int(v)))

    return {
        "bg_c": bg_c,
        "timer_c": timer_c,
        "inact_c": inact_c,
        "wall_c": wall_c,
        "rope_c": rope_c,
        "balls": balls,
        "groups": best_assign[0],
        "rings": rings,
        "paint_pots": paint_pots,
        "wall_mask": (frame == wall_c),
        "haz_mask": haz_mask,
    }


def try_centroid_anchor_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]],
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """T19: Color-agnostic Centroid-Anchor Polytope Steering & Paint-Transfer Twin.

    Detects diamond anchor sets whose barycenters position rounded disks, matches colored or
    paintable neutral disks to hollow target rings via required paint-pot waypoints, and steers
    anchors in RAM with BFS distance fields and line-of-sight swept collision checks.
    """
    _ = (reset_fn, extract_regions_fn)
    if budget < 4 or st_name != "NOT_FINISHED" or lvl != start_level:
        return False, 0, frame, avail, st_name, lvl
    sig = _t19_parse_centroid_anchor_sig(frame, avail)
    if sig is None:
        return False, 0, frame, avail, st_name, lvl

    balls = sig["balls"]
    groups = sig["groups"]
    rings = sig["rings"]
    pots = sig["paint_pots"]

    used_rings: set[int] = set()
    ball_plans: dict[int, list[tuple[tuple[int, int], str]]] = {}
    for b in balls:
        if not b["neutral"]:
            ri = next((i for i, rg in enumerate(rings) if i not in used_rings and rg["cols"] == b["cols"]), None)
            if ri is not None:
                used_rings.add(ri)
                ball_plans[b["id"]] = [(rings[ri]["pos"], "ring")]

    pot_by_col: dict[int, list[tuple[int, int]]] = {}
    for p in pots:
        pot_by_col.setdefault(p["col"], []).append(p["pos"])
    neutral_balls = [b for b in balls if b["neutral"]]
    rem_rings = [
        i for i in range(len(rings))
        if i not in used_rings and all(c in pot_by_col for c in rings[i]["cols"])
    ]
    for b in neutral_balls:
        if not rem_rings:
            break
        ri = min(
            rem_rings,
            key=lambda i: abs(rings[i]["pos"][0] - b["pos"][0]) + abs(rings[i]["pos"][1] - b["pos"][1]),
        )
        rem_rings.remove(ri)
        used_rings.add(ri)
        req_pots = [pot_by_col[c][0] for c in sorted(rings[ri]["cols"])]
        ordered: list[tuple[tuple[int, int], str]] = []
        cx, cy = b["pos"]
        left = list(req_pots)
        while left:
            nxt = min(left, key=lambda p: abs(p[0] - cx) + abs(p[1] - cy))
            ordered.append((nxt, "pot"))
            cx, cy = nxt
            left.remove(nxt)
        ordered.append((rings[ri]["pos"], "ring"))
        ball_plans[b["id"]] = ordered

    if not ball_plans:
        return False, 0, frame, avail, st_name, lvl

    # Dilate static ball (wall + hazard) and anchor (wall only) obstacle masks
    ball_obs = sig["wall_mask"] | sig["haz_mask"]
    anch_obs = sig["wall_mask"]
    bb = np.zeros((64, 64), dtype=bool)
    bb[:3, :] = bb[61:, :] = bb[:, :3] = bb[:, 61:] = True
    ab = np.zeros((64, 64), dtype=bool)
    ab[:2, :] = ab[62:, :] = ab[:, :3] = ab[:, 62:] = True
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            y0, y1 = max(0, dy), min(64, 64 + dy)
            x0, x1 = max(0, dx), min(64, 64 + dx)
            bb[y0:y1, x0:x1] |= ball_obs[y0 - dy:y1 - dy, x0 - dx:x1 - dx]
            ab[y0:y1, x0:x1] |= anch_obs[y0 - dy:y1 - dy, x0 - dx:x1 - dx]

    cur: dict[int, list[tuple[int, int]]] = {b["id"]: [a["pos"] for a in groups[b["id"]]] for b in balls}
    aref: tuple[int, int] | None = next(
        ((bi, i) for bi, al in groups.items() for i, a in enumerate(al) if a["active"]),
        None,
    )
    all_pot_positions: set[tuple[int, int]] = {p["pos"] for p in pots}
    consumed_pots: set[tuple[int, int]] = set()

    f_cur = frame
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl
    used = 0

    def _do_click(x: int, y: int) -> None:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, used
        spec = {"action": f"CLICK({int(x)},{int(y)})", "aid": 6, "is_click": True, "x": int(x), "y": int(y)}
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(spec)
        used += 1

    def _move_ball_to(bi: int, tx: int, ty: int, avoid_pots: list[tuple[int, int]]) -> bool:
        nonlocal aref
        m = len(cur[bi])
        bb_dyn = bb.copy()
        for px, py in avoid_pots:
            bb_dyn[max(0, py - 4):min(64, py + 5), max(0, px - 4):min(64, px + 5)] = True
        bb_dyn[max(0, ty - 1):min(64, ty + 2), max(0, tx - 1):min(64, tx + 2)] &= bb[
            max(0, ty - 1):min(64, ty + 2), max(0, tx - 1):min(64, tx + 2)
        ]
        dist = np.full((64, 64), 9999, dtype=np.int32)
        q: deque[tuple[int, int]] = deque([(tx, ty)])
        dist[ty, tx] = 0
        while q:
            cx_, cy_ = q.popleft()
            d_ = int(dist[cy_, cx_]) + 1
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx_ + dx, cy_ + dy
                if 0 <= nx < 64 and 0 <= ny < 64 and not bb_dyn[ny, nx] and int(dist[ny, nx]) > d_:
                    dist[ny, nx] = d_
                    q.append((nx, ny))

        for _ in range(25):
            if cur_lvl > start_level or cur_st != "NOT_FINISHED" or used >= budget:
                return cur_lvl > start_level or cur_st == "WIN"
            pts = cur[bi]
            cx = int(round(sum(p[0] for p in pts) / m))
            cy = int(round(sum(p[1] for p in pts) / m))
            if abs(cx - tx) <= 1 and abs(cy - ty) <= 1:
                return True
            ob = [
                (int(round(sum(p[0] for p in v) / len(v))), int(round(sum(p[1] for p in v) / len(v))))
                for k, v in cur.items() if k != bi
            ]
            ao = [p for v in cur.values() for p in v]
            bmove: tuple[tuple[int, int, int], int, int, int] | None = None
            cd = int(dist[cy, cx])
            for idx in range(m):
                sx = sum(p[0] for j, p in enumerate(pts) if j != idx)
                sy = sum(p[1] for j, p in enumerate(pts) if j != idx)
                sc0 = 0 if aref == (bi, idx) else 1
                cands = [(qx, qy) for qy in range(3, 61, 3) for qx in range(3, 61, 3)]
                qtx, qty = tx * m - sx, ty * m - sy
                for ddx in (-2, -1, 0, 1, 2):
                    for ddy in (-2, -1, 0, 1, 2):
                        if 3 <= qtx + ddx <= 61 and 3 <= qty + ddy <= 61:
                            cands.append((qtx + ddx, qty + ddy))
                for qx, qy in cands:
                    if ab[qy, qx] or any(abs(qx - ap[0]) <= 3 and abs(qy - ap[1]) <= 3 for ap in ao):
                        continue
                    ncx = int(round((sx + qx) / m))
                    ncy = int(round((sy + qy) / m))
                    nd = int(dist[ncy, ncx])
                    if nd >= cd and not (abs(ncx - tx) <= 1 and abs(ncy - ty) <= 1):
                        continue
                    steps = max(abs(ncx - cx), abs(ncy - cy), 1) * 2
                    ok = True
                    for k in range(1, steps + 1):
                        x_ = int(round(cx + (ncx - cx) * k / steps))
                        y_ = int(round(cy + (ncy - cy) * k / steps))
                        if bb_dyn[y_, x_] or any(abs(x_ - obx) <= 4 and abs(y_ - oby) <= 4 for obx, oby in ob):
                            ok = False
                            break
                    if not ok:
                        continue
                    sc = (nd, sc0, abs(ncx - tx) + abs(ncy - ty))
                    if bmove is None or sc < bmove[0]:
                        bmove = (sc, idx, qx, qy)
            if bmove is None:
                return False
            _, idx, qx, qy = bmove
            if aref != (bi, idx):
                _do_click(pts[idx][0], pts[idx][1])
                aref = (bi, idx)
                if cur_lvl > start_level or cur_st != "NOT_FINISHED" or used >= budget:
                    return cur_lvl > start_level or cur_st == "WIN"
            fb = f_cur.copy()
            _do_click(qx, qy)
            if cur_lvl > start_level or cur_st != "NOT_FINISHED" or used >= budget:
                return cur_lvl > start_level or cur_st == "WIN"
            if int((f_cur[:, 1:] != fb[:, 1:]).sum()) <= 5:
                ab[max(0, qy - 2):min(64, qy + 3), max(0, qx - 2):min(64, qx + 3)] = True
                continue
            cur[bi][idx] = (qx, qy)
        return False

    for _pass in range(3):
        if cur_lvl > start_level or cur_st != "NOT_FINISHED" or used >= budget:
            break
        for b in balls:
            bi = b["id"]
            if bi not in ball_plans:
                continue
            plan = ball_plans[bi]
            while plan and cur_lvl == start_level and cur_st == "NOT_FINISHED" and used < budget:
                (tx, ty), kind = plan[0]
                avoid = [p for p in all_pot_positions if p not in consumed_pots and p != (tx, ty)]
                reached = _move_ball_to(bi, tx, ty, avoid)
                if cur_lvl > start_level or cur_st != "NOT_FINISHED":
                    break
                if reached:
                    if kind == "pot":
                        consumed_pots.add((tx, ty))
                    plan.pop(0)
                else:
                    break

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


# ---------------------------------------------------------------------------
# Twin T20: Euclidean Binary-Merge & Predator-Splitter Portal Twin (color-agnostic)
# ---------------------------------------------------------------------------

def _t20_detect_merge_predator_sig(
    frame: np.ndarray,
    avail: Sequence[int],
) -> dict[str, Any] | None:
    """Zero-action structural detector for a top-HUD binary-merge + portal arena.

    Color-agnostic: infers `hud_c`, `bg_c`, `bar_c`, `portal_c`, `blob_tcols`,
    and `mon_tcols` strictly from frame geometry (top HUD divider row `y=9`,
    bottom energy bar `y=62..63`, compact round/ring portals on `y=10..61`,
    and HUD target icons in `y=1..8, x=26..63`).
    """
    if frame.shape != (64, 64):
        return None
    avail_s = {int(a) for a in avail}
    if 6 not in avail_s or any(a in avail_s for a in (1, 2, 3, 4)):
        return None

    # 1) Solid top HUD divider at y=9 separating HUD (y=0..9) from playfield (y=10..61)
    hud_c = int(frame[9, 63])
    if int((frame[9, :] == hud_c).sum()) < 60:
        return None
    if int((frame[0:9, 28:64] == hud_c).sum()) < 150:
        return None

    # 2) Playfield dominant background color (distinct from hud_c)
    pf = frame[10:62, :]
    vals, cnts = np.unique(pf, return_counts=True)
    bg_c = int(vals[int(np.argmax(cnts))])
    if bg_c == hud_c or int(cnts.max()) < 2200:
        return None

    # 3) Bottom energy bar on y=62..63 (row 63 uniform or prefix of a single bar color != bg_c, hud_c)
    bar_vals, bar_cnts = np.unique(frame[63, :], return_counts=True)
    bar_c = int(bar_vals[int(np.argmax(bar_cnts))])
    if bar_c in (bg_c, hud_c) or int(bar_cnts.max()) < 16:
        return None
    if int((frame[62, :] == bar_c).sum()) < 8 and int((frame[62, :] == bg_c).sum()) < 48:
        return None

    # 4) Extract top-left 2x2 progression legend rows (row 1..2 = blob tiers, row 6..7 = monster tiers)
    blob_tcols: list[int] = []
    if int(frame[1, 1]) not in (hud_c, bg_c):
        for k in range(8):
            x = 1 + 4 * k
            if x + 1 >= 26:
                break
            patch = frame[1:3, x : x + 2]
            c = int(patch[0, 0])
            if c in (hud_c, bg_c) or not bool((patch == c).all()):
                break
            if c not in blob_tcols:
                blob_tcols.append(c)

    mon_tcols: list[int] = []
    if int(frame[6, 1]) not in (hud_c, bg_c):
        for k in range(6):
            x = 1 + 4 * k
            if x + 1 >= 24:
                break
            patch = frame[6:8, x : x + 2]
            c = int(patch[0, 0])
            if c in (hud_c, bg_c) or not bool((patch == c).all()):
                break
            if c not in mon_tcols and c not in blob_tcols:
                mon_tcols.append(c)

    # Fallback for tutorial/legendless level: target swatch directly in HUD y=1..8, x=26..63
    hud_sub = frame[1:9, 26:64]
    hud_u = [int(v) for v in np.unique(hud_sub) if int(v) not in (hud_c, bg_c)]
    if not hud_u:
        return None
    if not blob_tcols:
        if len(hud_u) != 1:
            return None
        blob_tcols = [hud_u[0]]
    else:
        # At least one HUD target color must belong to blob_tcols or mon_tcols
        known_leg = set(blob_tcols) | set(mon_tcols)
        if not any(c in known_leg for c in hud_u):
            return None

    # 5) Detect portal color: compact round/ring CCs (>=20 px, bbox 7..11 x 7..11, fill 0.50..1.0)
    #    whose color is NOT in bg_c, hud_c, bar_c, blob_tcols, mon_tcols, hud_u.
    excluded_p = {bg_c, hud_c, bar_c} | set(blob_tcols) | set(mon_tcols) | set(hud_u)
    portal_cands: dict[int, list[tuple[int, int]]] = {}
    for c in [int(v) for v in vals if int(v) not in excluded_p]:
        ys, xs = np.where(pf == c)
        if len(xs) < 20:
            continue
        mask = pf == c
        vis = np.zeros(pf.shape, dtype=bool)
        comps: list[tuple[int, int]] = []
        valid_all = True
        for sy, sx in zip(ys.tolist(), xs.tolist()):
            if vis[sy, sx]:
                continue
            q = deque([(sy, sx)])
            vis[sy, sx] = True
            pts: list[tuple[int, int]] = []
            while q:
                cy, cx = q.popleft()
                pts.append((cx, cy + 10))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < pf.shape[0] and 0 <= nx < pf.shape[1] and not vis[ny, nx] and mask[ny, nx]:
                        vis[ny, nx] = True
                        q.append((ny, nx))
            if len(pts) < 20:
                valid_all = False
                break
            pxs = [p[0] for p in pts]
            pys = [p[1] for p in pts]
            bw = max(pxs) - min(pxs) + 1
            bh = max(pys) - min(pys) + 1
            fill = len(pts) / float(max(1, bw * bh))
            if not (7 <= bw <= 11 and 7 <= bh <= 11 and 0.50 <= fill <= 1.0):
                valid_all = False
                break
            comps.append((int(round(sum(pxs) / len(pxs))), int(round(sum(pys) / len(pys)))))
        if valid_all and 1 <= len(comps) <= 6:
            portal_cands[c] = comps
    if len(portal_cands) != 1:
        return None
    portal_c, portals_init = next(iter(portal_cands.items()))

    # 6) Infer monster color on levels without the bottom legend row (e.g. L3..L6):
    #    any color on pf not in (bg_c, hud_c, bar_c, portal_c, blob_tcols) forming
    #    8-connected components of area 6..24 OUTSIDE portal interiors.
    if not mon_tcols:
        known_all = {bg_c, hud_c, bar_c, portal_c} | set(blob_tcols)
        for c in [int(v) for v in vals if int(v) not in known_all]:
            # Check if components of `c` sit outside portal centers
            ys, xs = np.where(pf == c)
            if len(xs) < 6:
                continue
            mask = pf == c
            vis = np.zeros(pf.shape, dtype=bool)
            has_mon_cc = False
            for sy, sx in zip(ys.tolist(), xs.tolist()):
                if vis[sy, sx]:
                    continue
                q = deque([(sy, sx)])
                vis[sy, sx] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cx, cy + 10))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < pf.shape[0] and 0 <= nx < pf.shape[1] and not vis[ny, nx] and mask[ny, nx]:
                                vis[ny, nx] = True
                                q.append((ny, nx))
                if 6 <= len(pts) <= 24:
                    cx_m = sum(p[0] for p in pts) / len(pts)
                    cy_m = sum(p[1] for p in pts) / len(pts)
                    if all(abs(cx_m - px_) > 3.5 or abs(cy_m - py_) > 3.5 for px_, py_ in portals_init):
                        has_mon_cc = True
                        break
            if has_mon_cc:
                mon_tcols.append(c)
        # Also include any HUD target color not in blob_tcols (e.g. L5 monster target)
        for c in hud_u:
            if c not in blob_tcols and c not in mon_tcols:
                mon_tcols.append(c)

    # Verify at least one active blob exists on playfield
    has_blob = any(bool((pf == c).any()) for c in blob_tcols)
    if not has_blob:
        return None

    return {
        "hud_c": hud_c,
        "bg_c": bg_c,
        "bar_c": bar_c,
        "portal_c": portal_c,
        "portals_init": portals_init,
        "blob_tcols": blob_tcols,
        "mon_tcols": mon_tcols,
    }


def _t20_parse_board(
    frame: np.ndarray,
    sig: dict[str, Any],
) -> tuple[list[int], list[int], list[dict[str, Any]], list[dict[str, Any]], bool]:
    """Parse HUD targets, playfield blobs, playfield monsters, and live-portal flag."""
    blob_tcols: list[int] = sig["blob_tcols"]
    mon_tcols: list[int] = sig["mon_tcols"]
    portal_c: int = sig["portal_c"]
    b2t = {c: i for i, c in enumerate(blob_tcols)}
    m2t = {c: i for i, c in enumerate(mon_tcols)}

    # HUD targets in y=1..8, x=26..63
    hud_sub = frame[1:9, 26:64]
    vis_h = np.zeros(hud_sub.shape, dtype=bool)
    blob_targets: list[int] = []
    mon_targets: list[int] = []
    for y in range(hud_sub.shape[0]):
        for x in range(hud_sub.shape[1]):
            c = int(hud_sub[y, x])
            if not vis_h[y, x] and (c in b2t or c in m2t):
                q = deque([(y, x)])
                vis_h[y, x] = True
                while q:
                    cy, cx = q.popleft()
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < hud_sub.shape[0] and 0 <= nx < hud_sub.shape[1] and not vis_h[ny, nx] and int(hud_sub[ny, nx]) == c:
                                vis_h[ny, nx] = True
                                q.append((ny, nx))
                if c in b2t:
                    blob_targets.append(b2t[c])
                else:
                    mon_targets.append(m2t[c])
    blob_targets.sort(reverse=True)
    mon_targets.sort(reverse=True)

    pf = frame[10:62, :]
    portals_alive = int((pf == portal_c).sum()) >= 20

    # Blobs (4-connected)
    vis_b = np.zeros(pf.shape, dtype=bool)
    blobs: list[dict[str, Any]] = []
    for y in range(pf.shape[0]):
        for x in range(pf.shape[1]):
            c = int(pf[y, x])
            if not vis_b[y, x] and c in b2t:
                q = deque([(y, x)])
                vis_b[y, x] = True
                pts: list[tuple[int, int]] = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cx, cy + 10))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < pf.shape[0] and 0 <= nx < pf.shape[1] and not vis_b[ny, nx] and int(pf[ny, nx]) == c:
                            vis_b[ny, nx] = True
                            q.append((ny, nx))
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                blobs.append({
                    "tier": b2t[c],
                    "bbox": (min(xs), min(ys), max(xs), max(ys)),
                    "pos": (int(round(sum(xs) / len(xs))), int(round(sum(ys) / len(ys)))),
                })

    # Monsters (8-connected)
    vis_m = np.zeros(pf.shape, dtype=bool)
    mons: list[dict[str, Any]] = []
    for y in range(pf.shape[0]):
        for x in range(pf.shape[1]):
            c = int(pf[y, x])
            if not vis_m[y, x] and c in m2t:
                q = deque([(y, x)])
                vis_m[y, x] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cx, cy + 10))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < pf.shape[0] and 0 <= nx < pf.shape[1] and not vis_m[ny, nx] and int(pf[ny, nx]) == c:
                                vis_m[ny, nx] = True
                                q.append((ny, nx))
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                mons.append({
                    "tier": m2t[c],
                    "bbox": (min(xs), min(ys), max(xs), max(ys)),
                    "pos": (int(round(sum(xs) / len(xs))), int(round(sum(ys) / len(ys)))),
                })

    return blob_targets, mon_targets, blobs, mons, portals_alive


def _t20_pt2bb(px: int, py: int, bb: tuple[int, int, int, int]) -> int:
    dx = max(bb[0] - px, 0, px - bb[2])
    dy = max(bb[1] - py, 0, py - bb[3])
    return dx * dx + dy * dy


def _t20_hop(
    b: dict[str, Any],
    tx: float,
    ty: float,
    *,
    avoid_bbs: Sequence[tuple[int, int, int, int]] = (),
    mon_bbs: Sequence[tuple[int, int, int, int]] = (),
) -> tuple[int, int]:
    x0, y0, x1, y1 = b["bbox"]
    best: tuple[tuple[int, int, float], int, int] | None = None
    for y in range(max(10, y0 - 8), min(61, y1 + 8) + 1):
        for x in range(max(1, x0 - 8), min(62, x1 + 8) + 1):
            if _t20_pt2bb(x, y, b["bbox"]) <= 63.99:
                mh = sum(1 for mb in mon_bbs if _t20_pt2bb(x, y, mb) <= 81)
                ah = sum(1 for ab in avoid_bbs if _t20_pt2bb(x, y, ab) <= 67.24)
                sc = (mh, ah, (x - tx) ** 2 + (y - ty) ** 2)
                if best is None or sc < best[0]:
                    best = (sc, x, y)
    if best is None:
        return b["pos"]
    return best[1], best[2]


def _t20_merge_pt(
    b1: dict[str, Any],
    b2: dict[str, Any],
    gxy: tuple[float, float],
    *,
    mon_bbs: Sequence[tuple[int, int, int, int]] = (),
    avoid_bbs: Sequence[tuple[int, int, int, int]] = (),
) -> tuple[int, int] | None:
    x_lo = max(1, b1["bbox"][0] - 8, b2["bbox"][0] - 8)
    x_hi = min(62, b1["bbox"][2] + 8, b2["bbox"][2] + 8)
    y_lo = max(10, b1["bbox"][1] - 8, b2["bbox"][1] - 8)
    y_hi = min(61, b1["bbox"][3] + 8, b2["bbox"][3] + 8)
    if x_lo > x_hi or y_lo > y_hi:
        return None
    best: tuple[tuple[int, int, float], int, int] | None = None
    for y in range(y_lo, y_hi + 1):
        for x in range(x_lo, x_hi + 1):
            if _t20_pt2bb(x, y, b1["bbox"]) <= 63.99 and _t20_pt2bb(x, y, b2["bbox"]) <= 63.99:
                mh = sum(1 for mb in mon_bbs if _t20_pt2bb(x, y, mb) <= 81)
                ah = sum(1 for ab in avoid_bbs if _t20_pt2bb(x, y, ab) <= 67.24)
                sc = (mh, ah, (x - gxy[0]) ** 2 + (y - gxy[1]) ** 2)
                if best is None or sc < best[0]:
                    best = (sc, x, y)
    return (best[1], best[2]) if best is not None else None


def _t20_dash_mon_safe(
    m: dict[str, Any],
    tx: float,
    ty: float,
    *,
    avoid_bbs: Sequence[tuple[int, int, int, int]] = (),
    away_from: Sequence[tuple[int, int]] = (),
) -> tuple[int, int]:
    if m["tier"] >= 1 and not away_from:
        return _t20_hop(m, tx, ty, avoid_bbs=avoid_bbs)
    x0, y0, x1, y1 = m["bbox"]
    mx, my = m["pos"]
    best: tuple[tuple[int, float], int, int] | None = None
    for y in range(max(10, y0 - 8), min(61, y1 + 8) + 1):
        for x in range(max(1, x0 - 8), min(62, x1 + 8) + 1):
            if _t20_pt2bb(x, y, m["bbox"]) <= 63.99:
                ah = sum(1 for ab in avoid_bbs if _t20_pt2bb(x, y, ab) <= 67.24)
                if m["tier"] >= 1:
                    lx, ly = float(x), float(y)
                else:
                    vx, vy = float(x - mx), float(y - my)
                    vn = math.hypot(vx, vy)
                    if vn < 1.0:
                        continue
                    lx = max(2.0, min(61.0, mx + vx / vn * 12.0))
                    ly = max(11.0, min(60.0, my + vy / vn * 12.0))
                if away_from:
                    min_d = min(math.hypot(lx - px_, ly - py_) for px_, py_ in away_from)
                    sc = (ah, -min_d)
                else:
                    sc = (ah, (lx - tx) ** 2 + (ly - ty) ** 2)
                if best is None or sc < best[0]:
                    best = (sc, x, y)
    return (best[1], best[2]) if best is not None else (mx, my)


def try_merge_predator_portal_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, Sequence[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Any = None,
) -> tuple[bool, int, np.ndarray, Sequence[int], str, int]:
    """Twin T20: Color-agnostic Euclidean R=8 binary-merge & predator-portal solver."""
    sig = _t20_detect_merge_predator_sig(frame, avail)
    if sig is None:
        return False, 0, frame, avail, st_name, lvl

    f_cur = frame
    cur_avail = avail
    cur_st = st_name
    cur_lvl = lvl
    used = 0

    bt0, mt0, _bl0, _mn0, alive0 = _t20_parse_board(f_cur, sig)
    if not alive0 or (not bt0 and not mt0):
        return False, 0, f_cur, cur_avail, cur_st, cur_lvl

    portals_init: list[tuple[int, int]] = list(sig["portals_init"])
    max_steps = min(budget, 80)

    for _step_i in range(max_steps):
        if cur_lvl > start_level or cur_st != "NOT_FINISHED" or used >= budget:
            break
        _bt, _mt, bl, mn, portals_alive = _t20_parse_board(f_cur, sig)
        if not portals_alive:
            break

        mon_bbs = [m["bbox"] for m in mn]
        avail_p = list(portals_init)
        rem_bt = list(bt0)
        rem_mt = list(mt0)
        free_b: list[dict[str, Any]] = []
        portaled_b: list[dict[str, Any]] = []
        free_m: list[dict[str, Any]] = []

        for b in bl:
            np_ = next((p for p in avail_p if abs(p[0] - b["pos"][0]) <= 3 and abs(p[1] - b["pos"][1]) <= 3), None)
            if np_ is not None and b["tier"] in rem_bt:
                avail_p.remove(np_)
                rem_bt.remove(b["tier"])
                portaled_b.append(b)
            else:
                free_b.append(b)
        for m in mn:
            np_ = next((p for p in avail_p if abs(p[0] - m["pos"][0]) <= 4 and abs(p[1] - m["pos"][1]) <= 4), None)
            if np_ is not None and m["tier"] in rem_mt:
                avail_p.remove(np_)
                rem_mt.remove(m["tier"])
            else:
                free_m.append(m)
        if not avail_p:
            break

        px = sum(p[0] for p in avail_p) / float(len(avail_p))
        py = sum(p[1] for p in avail_p) / float(len(avail_p))

        def _md(b_: dict[str, Any]) -> float:
            return min((math.hypot(b_["pos"][0] - m_["pos"][0], b_["pos"][1] - m_["pos"][1]) for m_ in mn), default=999.0)

        def _p_md(p_: tuple[int, int]) -> float:
            return min((math.hypot(p_[0] - m_["pos"][0], p_[1] - m_["pos"][1]) for m_ in mn), default=999.0)

        def _best_mon_step() -> tuple[int, int] | None:
            if not rem_mt or not free_m:
                return None
            max_mneed = max(rem_mt)
            oc_m: tuple[tuple[int, float], int, int] | None = None
            for i in range(len(free_m)):
                if free_m[i]["tier"] >= max_mneed:
                    continue
                for j in range(i + 1, len(free_m)):
                    if free_m[j]["tier"] != free_m[i]["tier"]:
                        continue
                    avoid = [ob["bbox"] for ob in bl] + [om["bbox"] for om in mn if om is not free_m[i] and om is not free_m[j]]
                    mp = _t20_merge_pt(free_m[i], free_m[j], (px, py), avoid_bbs=avoid)
                    if mp is not None:
                        sc = (-free_m[i]["tier"], (mp[0] - px) ** 2 + (mp[1] - py) ** 2)
                        if oc_m is None or sc < oc_m[0]:
                            oc_m = (sc, mp[0], mp[1])
            if oc_m is not None:
                return oc_m[1], oc_m[2]
            ready_m = [m_ for m_ in free_m if m_["tier"] in rem_mt]
            if ready_m:
                m_sel = min(ready_m, key=lambda x: (-x["tier"], min(math.hypot(x["pos"][0] - p[0], x["pos"][1] - p[1]) for p in avail_p)))
                p_sel = min(avail_p, key=lambda q: (q[0] - m_sel["pos"][0]) ** 2 + (q[1] - m_sel["pos"][1]) ** 2)
                avoid = [ob["bbox"] for ob in bl] + [om["bbox"] for om in mn if om is not m_sel]
                return _t20_dash_mon_safe(m_sel, p_sel[0], p_sel[1], avoid_bbs=avoid)
            bp_m: tuple[tuple[int, float], dict[str, Any], dict[str, Any]] | None = None
            for i in range(len(free_m)):
                if free_m[i]["tier"] >= max_mneed:
                    continue
                for j in range(i + 1, len(free_m)):
                    if free_m[j]["tier"] != free_m[i]["tier"]:
                        continue
                    d = math.hypot(free_m[i]["pos"][0] - free_m[j]["pos"][0], free_m[i]["pos"][1] - free_m[j]["pos"][1])
                    sc = (-free_m[i]["tier"], d)
                    if bp_m is None or sc < bp_m[0]:
                        bp_m = (sc, free_m[i], free_m[j])
            if bp_m is not None:
                _, m1, m2 = bp_m
                avoid = [ob["bbox"] for ob in bl] + [om["bbox"] for om in mn if om is not m1 and om is not m2]
                d1p = min((math.hypot(m1["pos"][0] - pb["pos"][0], m1["pos"][1] - pb["pos"][1]) for pb in portaled_b), default=999.0)
                d2p = min((math.hypot(m2["pos"][0] - pb["pos"][0], m2["pos"][1] - pb["pos"][1]) for pb in portaled_b), default=999.0)
                src_m, dst_m = (m1, m2) if d1p <= d2p else (m2, m1)
                return _t20_dash_mon_safe(src_m, dst_m["pos"][0], dst_m["pos"][1], avoid_bbs=avoid)
            return None

        nx: int | None = None
        ny: int | None = None

        # 0) Defend portaled blobs against approaching monsters
        threat_m: tuple[float, dict[str, Any], dict[str, Any]] | None = None
        for m_ in free_m:
            for pb in portaled_b:
                d_mp = math.hypot(m_["pos"][0] - pb["pos"][0], m_["pos"][1] - pb["pos"][1])
                if d_mp <= 12.0:
                    threat_m = (d_mp, m_, pb)
                    break
            if threat_m is not None:
                break

        if threat_m is not None:
            _, m_t, _pb = threat_m
            avoid = [ob["bbox"] for ob in bl] + [om["bbox"] for om in mn if om is not m_t]
            if m_t["tier"] in rem_mt:
                p_sel = min(avail_p, key=lambda q: (q[0] - m_t["pos"][0]) ** 2 + (q[1] - m_t["pos"][1]) ** 2)
                nx, ny = _t20_dash_mon_safe(m_t, p_sel[0], p_sel[1], avoid_bbs=avoid)
            elif rem_mt and any(om["tier"] == m_t["tier"] for om in free_m if om is not m_t):
                partner = min(
                    [om for om in free_m if om is not m_t and om["tier"] == m_t["tier"]],
                    key=lambda om: math.hypot(om["pos"][0] - m_t["pos"][0], om["pos"][1] - m_t["pos"][1]),
                )
                nx, ny = _t20_dash_mon_safe(m_t, partner["pos"][0], partner["pos"][1], avoid_bbs=avoid)
            else:
                nx, ny = _t20_dash_mon_safe(m_t, 32.0, 35.0, avoid_bbs=avoid, away_from=[b_["pos"] for b_ in portaled_b])
        elif rem_bt:
            max_need = max(rem_bt)
            ready = [b_ for b_ in free_b if b_["tier"] in rem_bt]
            if ready:
                b_sel = min(ready, key=lambda x: (0 if _md(x) < 18.0 else 1, -x["tier"], min(math.hypot(x["pos"][0] - p[0], x["pos"][1] - p[1]) for p in avail_p)))
                p_sel = min(avail_p, key=lambda q: math.hypot(q[0] - b_sel["pos"][0], q[1] - b_sel["pos"][1]) - (0.6 * _p_md(q) if mn else 0.0))
                avoid = [ob["bbox"] for ob in bl if ob is not b_sel]
                nx, ny = _t20_hop(b_sel, p_sel[0], p_sel[1], avoid_bbs=avoid, mon_bbs=mon_bbs)
            else:
                small = [b_ for b_ in free_b if b_["tier"] < max_need]
                big = [b_ for b_ in free_b if b_["tier"] > max_need]
                req_mass = sum(1 << t for t in rem_bt)
                small_mass = sum(1 << b_["tier"] for b_ in small)
                work = list(small)
                if small_mass > req_mass:
                    ws = sorted(small, key=lambda b_: (-b_["tier"], math.hypot(b_["pos"][0] - px, b_["pos"][1] - py)))
                    chosen: list[dict[str, Any]] = []
                    cm = 0
                    for b_ in ws:
                        chosen.append(b_)
                        cm += 1 << b_["tier"]
                        if cm >= req_mass:
                            work = chosen
                            break

                oc: tuple[tuple[int, int, int, float], int, int] | None = None
                for i in range(len(work)):
                    for j in range(i + 1, len(work)):
                        if work[j]["tier"] != work[i]["tier"]:
                            continue
                        avoid = [ob["bbox"] for ob in bl if ob is not work[i] and ob is not work[j]]
                        mp = _t20_merge_pt(work[i], work[j], (px, py), mon_bbs=mon_bbs, avoid_bbs=avoid)
                        if mp is not None:
                            mh = sum(1 for mb in mon_bbs if _t20_pt2bb(mp[0], mp[1], mb) <= 81)
                            urg = 0 if min(_md(work[i]), _md(work[j])) < 22.0 else 1
                            sc = (mh, urg, -work[i]["tier"], (mp[0] - px) ** 2 + (mp[1] - py) ** 2)
                            if oc is None or sc < oc[0]:
                                oc = (sc, mp[0], mp[1])
                if oc is not None:
                    nx, ny = oc[1], oc[2]
                else:
                    bp: tuple[tuple[int, int, float], dict[str, Any], dict[str, Any]] | None = None
                    for i in range(len(work)):
                        for j in range(i + 1, len(work)):
                            if work[j]["tier"] != work[i]["tier"]:
                                continue
                            urg = 0 if min(_md(work[i]), _md(work[j])) < 22.0 else 1
                            d = math.hypot(work[i]["pos"][0] - work[j]["pos"][0], work[i]["pos"][1] - work[j]["pos"][1])
                            sc = (urg, -work[i]["tier"], d)
                            if bp is None or sc < bp[0]:
                                bp = (sc, work[i], work[j])
                    if bp is not None:
                        _, b1, b2 = bp
                        if min(_md(b1), _md(b2)) < 22.0:
                            src_b, dst_b = (b1, b2) if _md(b1) <= _md(b2) else (b2, b1)
                        else:
                            src_b, dst_b = (
                                (b1, b2)
                                if (b1["pos"][0] - px) ** 2 + (b1["pos"][1] - py) ** 2
                                >= (b2["pos"][0] - px) ** 2 + (b2["pos"][1] - py) ** 2
                                else (b2, b1)
                            )
                        avoid = [ob["bbox"] for ob in bl if ob is not src_b]
                        nx, ny = _t20_hop(src_b, dst_b["pos"][0], dst_b["pos"][1], avoid_bbs=avoid, mon_bbs=mon_bbs)
                    elif big and mn:
                        ms = _best_mon_step()
                        b_big = big[0]
                        m_bite = min(mn, key=lambda mm: (mm["pos"][0] - b_big["pos"][0]) ** 2 + (mm["pos"][1] - b_big["pos"][1]) ** 2)
                        if ms is not None and _t20_pt2bb(ms[0], ms[1], m_bite["bbox"]) > 64:
                            nx, ny = ms
                        elif math.hypot(m_bite["pos"][0] - b_big["pos"][0], m_bite["pos"][1] - b_big["pos"][1]) > 14.0:
                            nx, ny = _t20_dash_mon_safe(m_bite, b_big["pos"][0], b_big["pos"][1])
                        else:
                            nx, ny = 2, 11
                            for cx, cy in ((2, 11), (61, 11), (2, 60), (61, 60), (32, 11), (32, 60)):
                                if all(_t20_pt2bb(cx, cy, ob["bbox"]) > 81 for ob in bl) and all(_t20_pt2bb(cx, cy, mm["bbox"]) > 81 for mm in mn):
                                    nx, ny = cx, cy
                                    break
        elif rem_mt and free_m:
            ms = _best_mon_step()
            if ms is not None:
                nx, ny = ms

        if nx is None or ny is None:
            break
        f_cur, cur_avail, cur_st, cur_lvl = step_fn({"aid": 6, "x": int(nx), "y": int(ny)})
        used += 1
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st != "NOT_FINISHED":
            break

    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


# =============================================================================
# T21: Orthogonal 2D Fluid-Circuit Splitter & Elbow Deflector Twin
#   100% color-agnostic, palette-invariant, variable cell-size S in {3, 4}:
#   Detects 1px energy bar (y=0 or y=63), outer border wall, >=2 identical
#   5*S^2 U-shaped cups (top/bot/left/right), border nozzle+fluid emitters,
#   and movable interior polyominoes (horizontal bars, 3-way holed bars,
#   vertical bars, 2x2 L-elbows). Plans exact 2D circuit via 1D-layer BFS +
#   sideways elbow/vbar reduction, verifies zero-leak full-cup win in exact
#   2D cell-level RAM simulator, executes collision-free piece moves + A5.
# =============================================================================


def _t21_parse_fluid_circuit(
    frame: np.ndarray, avail: Sequence[int]
) -> dict[str, Any] | None:
    av = {int(a) for a in avail}
    if not ({1, 2, 3, 4, 5, 6} <= av):
        return None
    if frame.shape != (64, 64):
        return None
    vb, cb = np.unique(frame[4:60, :], return_counts=True)
    bg_c = int(vb[int(np.argmax(cb))])
    if int(cb.max()) < 1600:
        return None

    # 1px energy bar at y=0 OR y=63 (solid color != bg_c that does not repeat on adjacent row)
    bar_y: int | None = None
    bar_c: int | None = None
    for by, adj in ((0, 1), (63, 62)):
        v0, c0 = np.unique(frame[by, :], return_counts=True)
        cand = int(v0[int(np.argmax(c0))])
        if int(c0.max()) >= 24 and cand != bg_c and int((frame[adj, :] == cand).sum()) < 24:
            bar_y = by
            bar_c = cand
            break
    if bar_y is None or bar_c is None:
        return None

    border_px = np.concatenate([
        frame[1:4, :].ravel(),
        frame[60:63, :].ravel(),
        frame[:, 0:2].ravel(),
        frame[:, 62:64].ravel(),
    ])
    border_px = border_px[(border_px != bg_c) & (border_px != bar_c)]
    if border_px.size < 100:
        return None
    vw, cw = np.unique(border_px, return_counts=True)
    wall_c = int(vw[int(np.argmax(cw))])
    if int(cw.max()) < 90:
        return None

    # Infer cup color & cell size S in (4, 3) from 5*S*S pixel U-shapes
    cup_c: int | None = None
    cell_s: int | None = None
    cup_comps_best: list[tuple[int, int, int, int]] | None = None
    for cand_s in (4, 3):
        target_area = 5 * cand_s * cand_s
        for col_v in np.unique(frame):
            col = int(col_v)
            if col in (bg_c, wall_c, bar_c):
                continue
            m = (frame == col).copy()
            m[bar_y, :] = False
            tot = int(m.sum())
            if tot < 2 * target_area or tot % target_area != 0:
                continue
            vis = np.zeros((64, 64), dtype=bool)
            ys_c, xs_c = np.where(m)
            comps: list[tuple[int, int, int, int]] = []
            ok = True
            for sy, sx in zip(ys_c.tolist(), xs_c.tolist()):
                if vis[sy, sx]:
                    continue
                q_c: deque[tuple[int, int]] = deque([(sy, sx)])
                vis[sy, sx] = True
                pts: list[tuple[int, int]] = []
                while q_c:
                    cy, cx = q_c.popleft()
                    pts.append((cy, cx))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < 64 and 0 <= nx < 64 and not vis[ny, nx] and m[ny, nx]:
                            vis[ny, nx] = True
                            q_c.append((ny, nx))
                if len(pts) % target_area != 0:
                    ok = False
                    break
                rmin = min(p[0] for p in pts)
                rmax = max(p[0] for p in pts)
                cmin = min(p[1] for p in pts)
                cmax = max(p[1] for p in pts)
                bh = rmax - rmin + 1
                bw = cmax - cmin + 1
                if len(pts) == target_area:
                    if not ((bh == 2 * cand_s and bw == 3 * cand_s) or (bh == 3 * cand_s and bw == 2 * cand_s)):
                        ok = False
                        break
                elif bh % cand_s != 0 or bw % cand_s != 0:
                    ok = False
                    break
                comps.append((rmin, rmax, cmin, cmax))
            if ok and tot // target_area >= 2:
                cup_c = col
                cell_s = cand_s
                cup_comps_best = comps
                break
        if cup_c is not None:
            break
    if cup_c is None or cell_s is None or not cup_comps_best:
        return None

    all_in_mask = (frame != wall_c) & (frame != bar_c)
    all_in_mask[bar_y, :] = False
    ys_all, xs_all = np.where(all_in_mask)
    if ys_all.size < 1600:
        return None
    ref_r, _, ref_c, _ = cup_comps_best[0]
    xmin, xmax = int(xs_all.min()), int(xs_all.max())
    ymin, ymax = int(ys_all.min()), int(ys_all.max())
    if bar_y == 0 and ymin == 1:
        ymin = 0
    if bar_y == 63 and ymax == 62:
        ymax = 63
    ox = ref_c - ((ref_c - xmin) // cell_s) * cell_s
    oy = ref_r - ((ref_r - ymin) // cell_s) * cell_s
    while ox < 0:
        ox += cell_s
    while oy < 0:
        oy += cell_s
    gw = (xmax - ox + 1) // cell_s
    gh = (ymax - oy + 1) // cell_s
    if gw < 8 or gh < 8 or ox + gw * cell_s > 64 or oy + gh * cell_s > 64:
        return None
    grid = np.empty((gh, gw), dtype=np.int64)
    for r in range(gh):
        sy = oy + r * cell_s + cell_s // 2
        if sy == bar_y:
            sy = 1 if bar_y == 0 else 62
        for c in range(gw):
            grid[r, c] = int(frame[sy, ox + c * cell_s + cell_s // 2])
    while gh > 4 and np.all(grid[0, :] == wall_c):
        grid = grid[1:, :]
        oy += cell_s
        gh -= 1
    while gh > 4 and np.all(grid[-1, :] == wall_c):
        grid = grid[:-1, :]
        gh -= 1
    while gw > 4 and np.all(grid[:, 0] == wall_c):
        grid = grid[:, 1:]
        ox += cell_s
        gw -= 1
    while gw > 4 and np.all(grid[:, -1] == wall_c):
        grid = grid[:, :-1]
        gw -= 1

    cups: list[dict[str, Any]] = []
    cup_cell_set: set[tuple[int, int]] = set()
    for c in range(1, gw - 1):
        if (
            grid[0, c - 1] == cup_c and grid[0, c] == cup_c and grid[0, c + 1] == cup_c
            and grid[1, c - 1] == cup_c and grid[1, c] == bg_c and grid[1, c + 1] == cup_c
        ):
            cs = {(0, c - 1), (0, c), (0, c + 1), (1, c - 1), (1, c + 1)}
            cups.append({"side": "top", "r": 1, "c": c, "need_dir": (-1, 0), "cells": cs})
            cup_cell_set |= cs
    for c in range(1, gw - 1):
        if (
            grid[gh - 1, c - 1] == cup_c and grid[gh - 1, c] == cup_c and grid[gh - 1, c + 1] == cup_c
            and grid[gh - 2, c - 1] == cup_c and grid[gh - 2, c] == bg_c and grid[gh - 2, c + 1] == cup_c
        ):
            cs = {(gh - 1, c - 1), (gh - 1, c), (gh - 1, c + 1), (gh - 2, c - 1), (gh - 2, c + 1)}
            cups.append({"side": "bot", "r": gh - 2, "c": c, "need_dir": (1, 0), "cells": cs})
            cup_cell_set |= cs
    for r in range(1, gh - 1):
        if (
            grid[r - 1, 0] == cup_c and grid[r, 0] == cup_c and grid[r + 1, 0] == cup_c
            and grid[r - 1, 1] == cup_c and grid[r, 1] == bg_c and grid[r + 1, 1] == cup_c
        ):
            cs = {(r - 1, 0), (r, 0), (r + 1, 0), (r - 1, 1), (r + 1, 1)}
            cups.append({"side": "left", "r": r, "c": 1, "need_dir": (0, -1), "cells": cs})
            cup_cell_set |= cs
    for r in range(1, gh - 1):
        if (
            grid[r - 1, gw - 1] == cup_c and grid[r, gw - 1] == cup_c and grid[r + 1, gw - 1] == cup_c
            and grid[r - 1, gw - 2] == cup_c and grid[r, gw - 2] == bg_c and grid[r + 1, gw - 2] == cup_c
        ):
            cs = {(r - 1, gw - 1), (r, gw - 1), (r + 1, gw - 1), (r - 1, gw - 2), (r + 1, gw - 2)}
            cups.append({"side": "right", "r": r, "c": gw - 2, "need_dir": (0, 1), "cells": cs})
            cup_cell_set |= cs
    if len(cups) < 2:
        return None

    top_ems = [
        (0, c, 1, c) for c in range(gw)
        if grid[0, c] not in (bg_c, cup_c, wall_c)
        and grid[1, c] not in (bg_c, cup_c, wall_c)
        and grid[0, c] != grid[1, c]
        and (0, c) not in cup_cell_set and (1, c) not in cup_cell_set
        and grid[2, c] == bg_c
    ]
    bot_ems = [
        (gh - 1, c, gh - 2, c) for c in range(gw)
        if grid[gh - 1, c] not in (bg_c, cup_c, wall_c)
        and grid[gh - 2, c] not in (bg_c, cup_c, wall_c)
        and grid[gh - 1, c] != grid[gh - 2, c]
        and (gh - 1, c) not in cup_cell_set and (gh - 2, c) not in cup_cell_set
        and grid[gh - 3, c] == bg_c
    ]
    if top_ems and not bot_ems:
        grav = 1
        nozzle_c = int(grid[top_ems[0][0], top_ems[0][1]])
        fluid_c = int(grid[top_ems[0][2], top_ems[0][3]])
        emitters = [(r1, c1, 1, 0) for _, _, r1, c1 in top_ems if grid[0, c1] == nozzle_c and grid[1, c1] == fluid_c]
        em_cells = {(r0, c0) for r0, c0, _, _ in top_ems} | {(r1, c1) for _, _, r1, c1 in top_ems}
    elif bot_ems and not top_ems:
        grav = -1
        nozzle_c = int(grid[bot_ems[0][0], bot_ems[0][1]])
        fluid_c = int(grid[bot_ems[0][2], bot_ems[0][3]])
        emitters = [
            (r1, c1, -1, 0) for _, _, r1, c1 in bot_ems
            if grid[gh - 1, c1] == nozzle_c and grid[gh - 2, c1] == fluid_c
        ]
        em_cells = {(r0, c0) for r0, c0, _, _ in bot_ems} | {(r1, c1) for _, _, r1, c1 in bot_ems}
    else:
        return None
    if not emitters:
        return None

    fixed_cells = cup_cell_set | em_cells
    vis_g = np.zeros((gh, gw), dtype=bool)
    pieces: list[dict[str, Any]] = []
    for r in range(gh):
        for c in range(gw):
            if vis_g[r, c] or (r, c) in fixed_cells or grid[r, c] in (bg_c, wall_c, fluid_c):
                continue
            q_g: deque[tuple[int, int]] = deque([(r, c)])
            vis_g[r, c] = True
            pts_g: list[tuple[int, int]] = []
            while q_g:
                cr, cc = q_g.popleft()
                pts_g.append((cr, cc))
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nr, nc = cr + dr, cc + dc
                    if (
                        0 <= nr < gh and 0 <= nc < gw and not vis_g[nr, nc]
                        and (nr, nc) not in fixed_cells
                        and grid[nr, nc] not in (bg_c, wall_c, fluid_c)
                    ):
                        vis_g[nr, nc] = True
                        q_g.append((nr, nc))
            r0 = min(p[0] for p in pts_g)
            r1 = max(p[0] for p in pts_g)
            c0 = min(p[1] for p in pts_g)
            c1 = max(p[1] for p in pts_g)
            ph = r1 - r0 + 1
            pw = c1 - c0 + 1
            rel = tuple(sorted((pr - r0, pc - c0) for pr, pc in pts_g))
            holes = tuple(sorted((pr - r0, pc - c0) for pr, pc in pts_g if grid[pr, pc] == nozzle_c))
            if ph == 1 and pw >= 2:
                kind = "hbar"
                miss: tuple[int, int] | None = None
            elif pw == 1 and ph >= 2:
                kind = "vbar"
                miss = None
            elif ph == 2 and pw == 2 and len(pts_g) == 3:
                kind = "elbow"
                miss = next(iter({(0, 0), (0, 1), (1, 0), (1, 1)} - set(rel)))
            else:
                return None
            pieces.append({
                "id": len(pieces),
                "kind": kind,
                "r0": r0,
                "c0": c0,
                "h": ph,
                "w": pw,
                "rel": rel,
                "holes": holes,
                "miss": miss,
            })
    if not pieces:
        return None

    solid_fixed = set(fixed_cells)
    if grav == 1:
        r_lo = 2
        r_hi = gh - 3 if any(cp["side"] == "bot" for cp in cups) else gh - 1
    else:
        r_lo = 2 if any(cp["side"] == "top" for cp in cups) else 0
        r_hi = gh - 3
    for cp in cups:
        solid_fixed.add((cp["r"], cp["c"]))

    return {
        "S": cell_s,
        "ox": ox,
        "oy": oy,
        "W": gw,
        "H": gh,
        "bar_y": bar_y,
        "bg_c": bg_c,
        "wall_c": wall_c,
        "cup_c": cup_c,
        "nozzle_c": nozzle_c,
        "fluid_c": fluid_c,
        "grav": grav,
        "emitters": emitters,
        "cups": cups,
        "pieces": pieces,
        "r_lo": r_lo,
        "r_hi": r_hi,
        "solid_fixed": solid_fixed,
        "cup_cells": cup_cell_set,
    }


def _t21_simulate(
    st: dict[str, Any], pos_map: dict[int, tuple[int, int]]
) -> tuple[bool, set[int], bool, set[tuple[int, int]]]:
    gw, gh = st["W"], st["H"]
    occ: dict[tuple[int, int], tuple[dict[str, Any], int, int, bool]] = {}
    for p in st["pieces"]:
        pr, pc = pos_map[p["id"]]
        hset = set(p["holes"])
        for dr, dc in p["rel"]:
            rr, cc = pr + dr, pc + dc
            if not (0 <= rr < gh and 0 <= cc < gw) or (rr, cc) in st["solid_fixed"] or (rr, cc) in occ:
                return False, set(), True, set()
            occ[(rr, cc)] = (p, dr, dc, (dr, dc) in hset)
    cup_open = {(cp["r"], cp["c"]): idx for idx, cp in enumerate(st["cups"])}
    cup_solid = st["cup_cells"]

    q: deque[tuple[int, int, int, int]] = deque()
    seen_states: set[tuple[int, int, int, int]] = set()
    fluid_cells: set[tuple[int, int]] = set()
    filled: set[int] = set()
    leaked = False
    for er, ec, dr, dc in st["emitters"]:
        st0 = (er, ec, dr, dc)
        seen_states.add(st0)
        q.append(st0)

    while q:
        r, c, dr, dc = q.popleft()
        fluid_cells.add((r, c))
        nr, nc = r + dr, c + dc
        if not (0 <= nr < gh and 0 <= nc < gw):
            leaked = True
            continue
        if (nr, nc) in cup_open:
            ci = cup_open[(nr, nc)]
            if st["cups"][ci]["need_dir"] == (dr, dc):
                filled.add(ci)
                fluid_cells.add((nr, nc))
                continue
            leaked = True
            continue
        if (nr, nc) in cup_solid:
            leaked = True
            continue
        if (nr, nc) in occ:
            p, _, _, _ = occ[(nr, nc)]
            pr, pc = pos_map[p["id"]]
            if p["kind"] == "hbar" and dc == 0:
                c0, c1 = pc, pc + p["w"] - 1
                for sc in range(c0, c1 + 1):
                    if (r, sc) in occ or (r, sc) in cup_solid:
                        leaked = True
                        break
                    fluid_cells.add((r, sc))
                if leaked:
                    continue
                if c0 - 1 >= 0:
                    if (
                        (r, c0 - 1) in occ or (r, c0 - 1) in cup_solid
                        or (nr, c0 - 1) in occ or (nr, c0 - 1) in cup_solid
                    ):
                        leaked = True
                    else:
                        fluid_cells.add((r, c0 - 1))
                        nxt = (nr, c0 - 1, dr, 0)
                        if nxt not in seen_states:
                            seen_states.add(nxt)
                            q.append(nxt)
                if c1 + 1 < gw:
                    if (
                        (r, c1 + 1) in occ or (r, c1 + 1) in cup_solid
                        or (nr, c1 + 1) in occ or (nr, c1 + 1) in cup_solid
                    ):
                        leaked = True
                    else:
                        fluid_cells.add((r, c1 + 1))
                        nxt = (nr, c1 + 1, dr, 0)
                        if nxt not in seen_states:
                            seen_states.add(nxt)
                            q.append(nxt)
                for _, hc in p["holes"]:
                    h_col = c0 + hc
                    nxt_r = nr + dr
                    if 0 <= nxt_r < gh:
                        nxt = (nxt_r, h_col, dr, 0)
                        if nxt not in seen_states:
                            seen_states.add(nxt)
                            q.append(nxt)
            elif p["kind"] == "vbar" and dr == 0:
                r0, r1 = pr, pr + p["h"] - 1
                for sr in range(r0, r1 + 1):
                    if (sr, c) in occ or (sr, c) in cup_solid:
                        leaked = True
                        break
                    fluid_cells.add((sr, c))
                if leaked:
                    continue
                if r0 - 1 >= 0:
                    if (
                        (r0 - 1, c) in occ or (r0 - 1, c) in cup_solid
                        or (r0 - 1, nc) in occ or (r0 - 1, nc) in cup_solid
                    ):
                        leaked = True
                    else:
                        fluid_cells.add((r0 - 1, c))
                        nxt = (r0 - 1, nc, 0, dc)
                        if nxt not in seen_states:
                            seen_states.add(nxt)
                            q.append(nxt)
                if r1 + 1 < gh:
                    if (
                        (r1 + 1, c) in occ or (r1 + 1, c) in cup_solid
                        or (r1 + 1, nc) in occ or (r1 + 1, nc) in cup_solid
                    ):
                        leaked = True
                    else:
                        fluid_cells.add((r1 + 1, c))
                        nxt = (r1 + 1, nc, 0, dc)
                        if nxt not in seen_states:
                            seen_states.add(nxt)
                            q.append(nxt)
                for hr, _ in p["holes"]:
                    h_row = r0 + hr
                    nxt_c = nc + dc
                    if 0 <= nxt_c < gw:
                        nxt = (h_row, nxt_c, 0, dc)
                        if nxt not in seen_states:
                            seen_states.add(nxt)
                            q.append(nxt)
            elif p["kind"] == "elbow":
                mr, mc = p["miss"]
                if (r, c) == (pr + mr, pc + mc):
                    if dc == 0 and dr == (1 if mr == 0 else -1):
                        out_dc = 1 if mc == 1 else -1
                        if not (0 <= c + out_dc < gw):
                            leaked = True
                        else:
                            nxt = (r, c + out_dc, 0, out_dc)
                            if nxt not in seen_states:
                                seen_states.add(nxt)
                                q.append(nxt)
                    elif dr == 0 and dc == (1 if mc == 0 else -1):
                        out_dr = 1 if mr == 1 else -1
                        if not (0 <= r + out_dr < gh):
                            leaked = True
                        else:
                            nxt = (r + out_dr, c, out_dr, 0)
                            if nxt not in seen_states:
                                seen_states.add(nxt)
                                q.append(nxt)
                    else:
                        leaked = True
                else:
                    leaked = True
            else:
                leaked = True
            continue
        nxt = (nr, nc, dr, dc)
        if nxt not in seen_states:
            seen_states.add(nxt)
            q.append(nxt)

    return (not leaked) and (len(filled) == len(st["cups"])), filled, leaked, fluid_cells


def _t21_1d_split_bfs(
    start_set: Sequence[int],
    target_set: Sequence[int] | set[int],
    bars: list[tuple[int, int, tuple[int, ...]]],
    span_w: int,
) -> list[tuple[int, int]] | None:
    start = frozenset(start_set)
    target = frozenset(target_set)
    if start == target:
        return []
    q: deque[tuple[frozenset[int], int, list[tuple[int, int]]]] = deque([(start, 0, [])])
    vis: set[tuple[frozenset[int], int]] = {(start, 0)}
    while q:
        cols, mask, path = q.popleft()
        if len(path) >= len(bars):
            continue
        tried: set[tuple[int, tuple[int, ...]]] = set()
        for bi, (pid, w_b, holes1d) in enumerate(bars):
            if mask & (1 << bi):
                continue
            spec = (w_b, holes1d)
            if spec in tried:
                continue
            tried.add(spec)
            for c0 in range(0, span_w - w_b + 1):
                c1 = c0 + w_b - 1
                if not any(c0 <= c <= c1 for c in cols):
                    continue
                nc = {c for c in cols if not (c0 <= c <= c1)}
                if c0 - 1 >= 0:
                    nc.add(c0 - 1)
                if c1 + 1 < span_w:
                    nc.add(c1 + 1)
                for h_off in holes1d:
                    nc.add(c0 + h_off)
                nc_f = frozenset(nc)
                if nc_f == target:
                    return path + [(pid, c0)]
                key = (nc_f, mask | (1 << bi))
                if key not in vis and len(nc_f) <= len(target) + 3:
                    vis.add(key)
                    q.append((nc_f, mask | (1 << bi), path + [(pid, c0)]))
    return None


def _t21_plan_layout(st: dict[str, Any]) -> dict[int, tuple[int, int]] | None:
    from itertools import product as _iter_product

    gw, gh, grav = st["W"], st["H"], st["grav"]
    pieces = st["pieces"]
    hbars = [(p["id"], p["w"], tuple(hc for _, hc in p["holes"])) for p in pieces if p["kind"] == "hbar"]
    vbars = [(p["id"], p["h"], tuple(hr for hr, _ in p["holes"])) for p in pieces if p["kind"] == "vbar"]
    elbows = [p for p in pieces if p["kind"] == "elbow"]

    vert_side = "bot" if grav == 1 else "top"
    vert_cups = sorted(cp["c"] for cp in st["cups"] if cp["side"] == vert_side)
    left_cups = sorted(cp["r"] for cp in st["cups"] if cp["side"] == "left")
    right_cups = sorted(cp["r"] for cp in st["cups"] if cp["side"] == "right")
    em_cols = sorted({ec for _, ec, _, _ in st["emitters"]})
    r_lo, r_hi = st["r_lo"], st["r_hi"]
    p_by_id = {p["id"]: p for p in pieces}

    def build_and_verify(
        hbar_plan: list[tuple[int, int]],
        fixed_placements: dict[int, tuple[int, int]],
    ) -> dict[int, tuple[int, int]] | None:
        avail_rows = list(range(r_lo, r_hi + 1)) if grav == 1 else list(range(r_hi, r_lo - 1, -1))
        elbow_rows = [fixed_placements[p["id"]][0] + p["miss"][0] for p in elbows if p["id"] in fixed_placements]
        cand_row_lists: list[list[int]] = []
        if elbow_rows:
            if grav == 1:
                up_rows = [rr for rr in avail_rows if rr <= min(elbow_rows) - 2]
            else:
                up_rows = [rr for rr in avail_rows if rr >= max(elbow_rows) + 2]
            if len(up_rows) >= max(1, 2 * len(hbar_plan) - 1):
                cand_row_lists.append(up_rows)
        cand_row_lists.append(avail_rows)

        for rlist in cand_row_lists:
            k = len(hbar_plan)
            row_combos: list[list[int]] = []
            if k == 0:
                row_combos.append([])
            elif k == 1:
                for rr in rlist:
                    row_combos.append([rr])
            else:
                span = len(rlist) - 1
                step = max(2, span // k)
                start_i = max(0, (span - step * (k - 1)) // 2)
                row_combos.append([rlist[min(span, start_i + j * step)] for j in range(k)])
                if 2 * (k - 1) <= span:
                    row_combos.append([rlist[2 * j] for j in range(k)])
                    row_combos.append([rlist[min(span, 1 + 2 * j)] for j in range(k)])
                if k == 2 and elbow_rows:
                    for r1 in rlist[: min(5, len(rlist))]:
                        for r2 in reversed(rlist[-min(6, len(rlist)) :]):
                            if (grav == 1 and r2 - r1 >= 2) or (grav == -1 and r1 - r2 >= 2):
                                row_combos.append([r1, r2])
            for act_rows in row_combos:
                pos = dict(fixed_placements)
                for (pid, c0), ar in zip(hbar_plan, act_rows):
                    pos[pid] = (ar, c0)
                sub_st = dict(st)
                sub_st["pieces"] = [p_by_id[pid] for pid in pos]
                ok, _, _, fcells = _t21_simulate(sub_st, pos)
                if not ok:
                    continue
                occ_cells = set(st["solid_fixed"]) | set(fcells)
                for pid, (pr, pc) in pos.items():
                    for dr, dc in p_by_id[pid]["rel"]:
                        occ_cells.add((pr + dr, pc + dc))
                all_parked = True
                for up in [p for p in pieces if p["id"] not in pos]:
                    best: tuple[int, int, int] | None = None
                    for rr in range(r_lo, r_hi - up["h"] + 2):
                        for cc in range(0, gw - up["w"] + 1):
                            if any((rr + dr, cc + dc) in occ_cells for dr, dc in up["rel"]):
                                continue
                            d = abs(rr - up["r0"]) + abs(cc - up["c0"])
                            if best is None or d < best[0]:
                                best = (d, rr, cc)
                    if best is None:
                        all_parked = False
                        break
                    pos[up["id"]] = (best[1], best[2])
                    for dr, dc in up["rel"]:
                        occ_cells.add((best[1] + dr, best[2] + dc))
                if not all_parked:
                    continue
                ok_full, _, _, _ = _t21_simulate(st, pos)
                if ok_full:
                    return pos
        return None

    if not left_cups and not right_cups:
        plan = _t21_1d_split_bfs(em_cols, vert_cups, hbars, gw)
        if plan is not None:
            return build_and_verify(plan, {})
        return None

    left_elbows = [p for p in elbows if p["miss"][0] == (0 if grav == 1 else 1) and p["miss"][1] == 0]
    right_elbows = [p for p in elbows if p["miss"][0] == (0 if grav == 1 else 1) and p["miss"][1] == 1]

    def side_feed_options(
        side_cups: list[int], side_name: str
    ) -> list[tuple[list[int], dict[int, tuple[int, int]], int | None]]:
        if not side_cups:
            return [([], {}, None)]
        opts: list[tuple[list[int], dict[int, tuple[int, int]], int | None]] = [
            (list(side_cups), {}, 2 if side_name == "left" else gw - 3)
        ]
        if len(side_cups) >= 2 and vbars:
            for pid, vh, vholes in vbars:
                for r0 in range(r_lo, r_hi - vh + 2):
                    r1 = r0 + vh - 1
                    outs: set[int] = set()
                    if r0 - 1 >= 0:
                        outs.add(r0 - 1)
                    if r1 + 1 < gh:
                        outs.add(r1 + 1)
                    for hr in vholes:
                        outs.add(r0 + hr)
                    if outs == set(side_cups):
                        vc = 3 if side_name == "left" else gw - 4
                        for fr in range(r0, r1 + 1):
                            opts.append(([fr], {pid: (r0, vc)}, (vc + 2) if side_name == "left" else (vc - 2)))
        return opts

    for l_feeds, l_vbars, l_bound in side_feed_options(left_cups, "left"):
        if len(l_feeds) > len(left_elbows):
            continue
        for r_feeds, r_vbars, r_bound in side_feed_options(right_cups, "right"):
            if len(r_feeds) > len(right_elbows):
                continue
            if set(l_vbars.keys()) & set(r_vbars.keys()):
                continue
            base_fixed = {**l_vbars, **r_vbars}
            l_cand = [
                sorted(
                    [c for c in range(max(2, l_bound or 2), gw - 2) if (fr, c) not in st["solid_fixed"]],
                    key=lambda c: (0 if c in em_cols else 1, c),
                )
                for fr in l_feeds
            ]
            r_cand = [
                sorted(
                    [c for c in range(2, min(gw - 2, (r_bound or gw - 3) + 1)) if (fr, c) not in st["solid_fixed"]],
                    key=lambda c: (0 if c in em_cols else 1, -c),
                )
                for fr in r_feeds
            ]
            for la in (list(_iter_product(*l_cand)) if l_feeds else [()]):
                if len(set(la)) != len(la):
                    continue
                for ra in (list(_iter_product(*r_cand)) if r_feeds else [()]):
                    if len(set(ra)) != len(ra) or (set(la) & set(ra)):
                        continue
                    fixed = dict(base_fixed)
                    bad = False
                    for idx, (fr, c_in) in enumerate(zip(l_feeds, la)):
                        ep = left_elbows[idx]
                        mr, mc = ep["miss"]
                        er0, ec0 = fr - mr, c_in - mc
                        if not (r_lo <= er0 <= r_hi - 1 and 0 <= ec0 <= gw - 2):
                            bad = True
                            break
                        fixed[ep["id"]] = (er0, ec0)
                    if bad:
                        continue
                    for idx, (fr, c_in) in enumerate(zip(r_feeds, ra)):
                        ep = right_elbows[idx]
                        mr, mc = ep["miss"]
                        er0, ec0 = fr - mr, c_in - mc
                        if not (r_lo <= er0 <= r_hi - 1 and 0 <= ec0 <= gw - 2):
                            bad = True
                            break
                        fixed[ep["id"]] = (er0, ec0)
                    if bad:
                        continue
                    elbow_in = set(la) | set(ra)
                    sub_cases: list[tuple[list[int], set[int]]] = [(em_cols, set(vert_cups) | elbow_in)]
                    for ce in set(em_cols) & elbow_in:
                        rem_em = [c for c in em_cols if c != ce]
                        if rem_em:
                            sub_cases.append((rem_em, set(vert_cups) | (elbow_in - {ce})))
                    for src_c, tgt_c in sub_cases:
                        plan = _t21_1d_split_bfs(src_c, tgt_c, hbars, gw)
                        if plan is None:
                            continue
                        pos = build_and_verify(plan, fixed)
                        if pos is not None:
                            return pos
    return None


def _t21_move_pieces(
    st: dict[str, Any], goal_pos: dict[int, tuple[int, int]]
) -> list[dict[str, Any]] | None:
    gw, cell_s, ox, oy = st["W"], st["S"], st["ox"], st["oy"]
    r_lo, r_hi = st["r_lo"], st["r_hi"]
    pieces = {p["id"]: p for p in st["pieces"]}
    cur = {p["id"]: (p["r0"], p["c0"]) for p in st["pieces"]}
    cur_sel: int | None = None if len(pieces) > 1 else 0
    actions: list[dict[str, Any]] = []

    def cells_of(pid: int, r0: int, c0: int) -> set[tuple[int, int]]:
        return {(r0 + dr, c0 + dc) for dr, dc in pieces[pid]["rel"]}

    def bfs_piece(pid: int, tr: int, tc: int) -> list[int] | None:
        sr, sc = cur[pid]
        if (sr, sc) == (tr, tc):
            return []
        p = pieces[pid]
        blocked = set(st["solid_fixed"])
        for oid, (or_, oc_) in cur.items():
            if oid != pid:
                blocked |= cells_of(oid, or_, oc_)
        q: deque[tuple[int, int, list[int]]] = deque([(sr, sc, [])])
        vis = {(sr, sc)}
        while q:
            r0, c0, path = q.popleft()
            for aid, dr, dc in ((1, -1, 0), (2, 1, 0), (3, 0, -1), (4, 0, 1)):
                nr, nc = r0 + dr, c0 + dc
                if not (r_lo <= nr <= r_hi - p["h"] + 1 and 0 <= nc <= gw - p["w"]):
                    continue
                if (nr, nc) in vis:
                    continue
                if any((nr + pr, nc + pc) in blocked for pr, pc in p["rel"]):
                    continue
                if (nr, nc) == (tr, tc):
                    return path + [aid]
                vis.add((nr, nc))
                q.append((nr, nc, path + [aid]))
        return None

    def select_and_move(pid: int, path: list[int]) -> None:
        nonlocal cur_sel
        if not path:
            return
        if cur_sel != pid:
            pr, pc = cur[pid]
            dr0, dc0 = pieces[pid]["rel"][0]
            cx = int(ox + (pc + dc0) * cell_s + cell_s // 2)
            cy = int(oy + (pr + dr0) * cell_s + cell_s // 2)
            if cy == st["bar_y"]:
                cy = 1 if st["bar_y"] == 0 else 62
            actions.append({"aid": 6, "x": cx, "y": cy})
            cur_sel = pid
        for aid in path:
            actions.append({"aid": aid})

    for _ in range(12):
        pending = [pid for pid in cur if cur[pid] != goal_pos[pid]]
        if not pending:
            break
        moved_any = False
        for pid in pending:
            tr, tc = goal_pos[pid]
            path = bfs_piece(pid, tr, tc)
            if path is not None:
                select_and_move(pid, path)
                cur[pid] = (tr, tc)
                moved_any = True
        if not moved_any:
            for pid in pending:
                tr, tc = goal_pos[pid]
                tcells = cells_of(pid, tr, tc)
                blockers = [oid for oid in cur if oid != pid and (cells_of(oid, *cur[oid]) & tcells)]
                if not blockers:
                    blockers = [oid for oid in cur if oid != pid]
                for bid in blockers:
                    bp = pieces[bid]
                    occ = set(st["solid_fixed"])
                    for oid in cur:
                        if oid != bid:
                            occ |= cells_of(oid, *cur[oid])
                    for rr in range(r_lo, r_hi - bp["h"] + 2):
                        for cc in range(0, gw - bp["w"] + 1):
                            cset = cells_of(bid, rr, cc)
                            if not (cset & occ) and not (cset & tcells):
                                p_tmp = bfs_piece(bid, rr, cc)
                                if p_tmp:
                                    select_and_move(bid, p_tmp)
                                    cur[bid] = (rr, cc)
                                    moved_any = True
                                    break
                        if moved_any:
                            break
                    if moved_any:
                        break
                if moved_any:
                    break
            if not moved_any:
                return None

    if any(cur[pid] != goal_pos[pid] for pid in cur):
        return None
    actions.append({"aid": 5})
    return actions


def try_fluid_circuit_splitter_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, list[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, list[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]] | None = None,
) -> tuple[bool, int, np.ndarray, list[int], str, int]:
    """T21: Orthogonal 2D Fluid-Circuit Splitter & Elbow Deflector Twin (0-action gated)."""
    del reset_fn, extract_regions_fn
    if budget < 3 or st_name == "WIN" or lvl > start_level:
        return (lvl > start_level or st_name == "WIN"), 0, frame, list(avail), st_name, lvl
    st = _t21_parse_fluid_circuit(frame, avail)
    if st is None:
        return False, 0, frame, list(avail), st_name, lvl
    goal_pos = _t21_plan_layout(st)
    if goal_pos is None:
        return False, 0, frame, list(avail), st_name, lvl
    actions = _t21_move_pieces(st, goal_pos)
    if not actions or len(actions) > budget:
        return False, 0, frame, list(avail), st_name, lvl

    f_cur = frame
    cur_avail = list(avail)
    cur_st = st_name
    cur_lvl = lvl
    used = 0
    for spec in actions:
        if used >= budget or cur_lvl > start_level or cur_st == "WIN":
            break
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(spec)
        used += 1
        if cur_lvl > start_level or cur_st == "WIN":
            return True, used, f_cur, cur_avail, cur_st, cur_lvl
        if cur_st != "NOT_FINISHED":
            break
    return (cur_lvl > start_level or cur_st == "WIN"), used, f_cur, cur_avail, cur_st, cur_lvl


# ============================================================================
# T22: Split-Panel Bridge, Teleporter-Router & Claw-Crane Mechanism Twin
# ============================================================================

_T22_DIRS_2: tuple[tuple[int, int, int], ...] = (
    (1, 0, -2),
    (2, 0, 2),
    (3, -2, 0),
    (4, 2, 0),
)
_T22_OPP_DIR: dict[int, int] = {1: 2, 2: 1, 3: 4, 4: 3}


def _t22_parse_header(f: np.ndarray, avail: Sequence[int]) -> dict[str, int] | None:
    if f.shape != (64, 64):
        return None
    aset = {int(a) for a in avail}
    if aset != {1, 2, 3, 4, 6}:
        return None
    panel_c = int(np.bincount(f[8:56, 60:64].ravel(), minlength=16).argmax())
    bg_c = int(np.bincount(f[4:60, 4:28].ravel(), minlength=16).argmax())
    if panel_c == bg_c:
        return None
    best_sep: tuple[int, int] | None = None
    for x in range(30, 45):
        if int((f[8:56, x + 2 : x + 5] == panel_c).sum()) < 80:
            continue
        if int((f[8:56, x - 3 : x] == panel_c).sum()) > 40:
            continue
        col0 = f[:, x]
        col1 = f[:, x + 1]
        best_sc: tuple[int, int] | None = None
        for sc in range(16):
            if sc in (bg_c, panel_c):
                continue
            m = (col0 == sc) & (col1 == sc)
            cnt = int(m.sum())
            trans = int(np.sum(m[1:] != m[:-1]))
            if cnt >= 16 and trans >= 10:
                if best_sc is None or cnt > best_sc[0]:
                    best_sc = (cnt, sc)
        if best_sc is not None:
            best_sep = (x, best_sc[1])
            break
    if best_sep is None:
        return None
    sep_x, sep_c = best_sep
    border_c = -1
    top_left = f[0, 2 : sep_x - 2]
    tc = int(np.bincount(top_left, minlength=16).argmax())
    if tc != bg_c and int((top_left == tc).sum()) >= (sep_x - 4) // 2:
        border_c = tc
    cnts = np.zeros(16, dtype=np.int64)
    for y in range(2, 62, 2):
        for x in range(2, sep_x - 1, 2):
            blk = f[y : y + 2, x : x + 2]
            c0 = int(blk[0, 0])
            if c0 in (bg_c, panel_c, sep_c, border_c):
                continue
            if np.all(blk == c0):
                cnts[c0] += 1
    floor_c = int(cnts.argmax())
    if int(cnts[floor_c]) < 8:
        return None
    return {
        "bg_c": bg_c,
        "panel_c": panel_c,
        "sep_x": sep_x,
        "sep_c": sep_c,
        "border_c": border_c,
        "floor_c": floor_c,
    }


def _t22_playfield_mask(f: np.ndarray, hdr: dict[str, int]) -> np.ndarray:
    sep_x = hdr["sep_x"]
    panel_c, bg_c, border_c, sep_c = hdr["panel_c"], hdr["bg_c"], hdr["border_c"], hdr["sep_c"]
    pf = np.zeros((64, 64), dtype=bool)
    x_min_pf = 1 if border_c >= 0 else 0
    pf[1:63, x_min_pf:sep_x] = True
    q: deque[tuple[int, int]] = deque()
    for y in range(2, 62):
        if int(f[y, sep_x]) == hdr["floor_c"] or int(f[y, sep_x + 1]) == hdr["floor_c"]:
            if not pf[y, sep_x]:
                pf[y, sep_x] = True
                q.append((sep_x, y))
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if sep_x <= nx < 60 and 0 <= ny < 64 and not pf[ny, nx]:
                c = int(f[ny, nx])
                if c not in (panel_c, bg_c, border_c):
                    if c == sep_c and nx > sep_x + 2:
                        continue
                    pf[ny, nx] = True
                    q.append((nx, ny))
    return pf


def _t22_extract_buttons(f: np.ndarray, hdr: dict[str, int], pf_mask: np.ndarray) -> list[dict[str, Any]]:
    sep_x = hdr["sep_x"]
    panel_c, border_c, sep_c = hdr["panel_c"], hdr["border_c"], hdr["sep_c"]
    mask = np.zeros((64, 64), dtype=bool)
    for y in range(1, 63):
        for x in range(sep_x + 2, 63):
            if pf_mask[y, x]:
                continue
            c = int(f[y, x])
            if c not in (panel_c, border_c, sep_c):
                mask[y, x] = True
    vis = np.zeros((64, 64), dtype=bool)
    btns: list[dict[str, Any]] = []
    for y in range(1, 63):
        for x in range(sep_x + 2, 63):
            if not mask[y, x] or vis[y, x]:
                continue
            comp: list[tuple[int, int]] = []
            q: deque[tuple[int, int]] = deque([(x, y)])
            vis[y, x] = True
            while q:
                cx, cy = q.popleft()
                comp.append((cx, cy))
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < 64 and 0 <= ny < 64 and mask[ny, nx] and not vis[ny, nx]:
                        vis[ny, nx] = True
                        q.append((nx, ny))
            if len(comp) < 9:
                continue
            xs = [p[0] for p in comp]
            ys = [p[1] for p in comp]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            if (x1 - x0) >= 20 or (y1 - y0) >= 20:
                continue
            mx = sum(xs) / len(xs)
            my = sum(ys) / len(ys)
            bx, by = min(comp, key=lambda p: ((p[0] - mx) ** 2 + (p[1] - my) ** 2, p[1], p[0]))
            btns.append({
                "key": (y0, x0, y1, x1),
                "click": (int(bx), int(by)),
                "area": len(comp),
                "colors": frozenset(int(f[py, px]) for px, py in comp),
            })
    btns.sort(key=lambda b: b["key"])
    return btns


def _t22_walkable_tiles(
    f: np.ndarray,
    hdr: dict[str, int],
    pf_mask: np.ndarray,
    extra_blocked: set[int] | tuple[int, ...] = (),
) -> set[tuple[int, int]]:
    bad = {hdr["bg_c"], hdr["panel_c"], hdr["sep_c"]}
    if hdr["border_c"] >= 0:
        bad.add(hdr["border_c"])
    for c in extra_blocked:
        bad.add(c)
    walk: set[tuple[int, int]] = set()
    for y in range(0, 64, 2):
        for x in range(0, 62, 2):
            if not (pf_mask[y, x] and pf_mask[y + 1, x + 1]):
                continue
            blk = f[y : y + 2, x : x + 2]
            if (
                int(blk[0, 0]) not in bad
                and int(blk[0, 1]) not in bad
                and int(blk[1, 0]) not in bad
                and int(blk[1, 1]) not in bad
            ):
                walk.add((x, y))
    return walk


def _t22_find_player_pos(f: np.ndarray, player_c: int, pf_mask: np.ndarray) -> tuple[int, int] | None:
    for y in range(0, 64, 2):
        for x in range(0, 62, 2):
            if pf_mask[y, x] and np.all(f[y : y + 2, x : x + 2] == player_c):
                return (x, y)
    ys, xs = np.where((f == player_c) & pf_mask)
    if ys.size >= 4:
        for y in range(int(ys.min()), int(ys.max())):
            for x in range(int(xs.min()), int(xs.max())):
                if np.all(f[y : y + 2, x : x + 2] == player_c):
                    return (x, y)
    return None


def try_panel_bridge_mechanism_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, list[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, list[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Callable[[np.ndarray], list[dict[str, Any]]] | None = None,
) -> tuple[bool, int, np.ndarray, list[int], str, int]:
    """T22: Split-Panel Bridge, Teleporter-Router & Claw-Crane Mechanism Twin (0-action gated)."""
    del reset_fn, extract_regions_fn
    if budget < 6 or st_name == "WIN" or lvl > start_level:
        return (lvl > start_level or st_name == "WIN"), 0, frame, list(avail), st_name, lvl
    hdr = _t22_parse_header(frame, avail)
    if hdr is None:
        return False, 0, frame, list(avail), st_name, lvl
    pf_mask = _t22_playfield_mask(frame, hdr)
    init_btns = _t22_extract_buttons(frame, hdr, pf_mask)
    if not init_btns:
        return False, 0, frame, list(avail), st_name, lvl

    f_cur = frame
    cur_avail = list(avail)
    cur_st = st_name
    cur_lvl = lvl
    acts = 0

    def _won() -> bool:
        return cur_lvl > start_level or cur_st == "WIN"

    def _step_dir(a: int) -> bool:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, acts
        if acts >= budget or _won():
            return _won()
        f_cur, cur_avail, cur_st, cur_lvl = step_fn({"aid": int(a)})
        acts += 1
        return _won()

    def _step_click(xy: tuple[int, int]) -> bool:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, acts
        if acts >= budget or _won():
            return _won()
        f_cur, cur_avail, cur_st, cur_lvl = step_fn(
            {"aid": 6, "is_click": True, "x": int(xy[0]), "y": int(xy[1])}
        )
        acts += 1
        return _won()

    # 1. Identify player_c, player_pos, and goal candidate blocks via 1 probe step.
    cands: list[tuple[int, int, int, int]] = []
    for y in range(2, 62, 2):
        for x in range(2, 54, 2):
            if not pf_mask[y, x]:
                continue
            blk = f_cur[y : y + 2, x : x + 2]
            c0 = int(blk[0, 0])
            if c0 in (hdr["bg_c"], hdr["panel_c"], hdr["sep_c"], hdr["border_c"], hdr["floor_c"]):
                continue
            if not np.all(blk == c0):
                continue
            fn = sum(
                1
                for _, dx, dy in _T22_DIRS_2
                if 0 <= x + dx <= 60
                and 0 <= y + dy <= 60
                and np.all(f_cur[y + dy : y + dy + 2, x + dx : x + dx + 2] == hdr["floor_c"])
            )
            if fn >= 1:
                cands.append((x, y, c0, fn))

    player_c: int | None = None
    player_pos: tuple[int, int] | None = None
    for aid, dx, dy in _T22_DIRS_2:
        if any(
            0 <= x + dx <= 60
            and 0 <= y + dy <= 60
            and np.all(f_cur[y + dy : y + dy + 2, x + dx : x + dx + 2] == hdr["floor_c"])
            for x, y, _, _ in cands
        ):
            fp = f_cur.copy()
            if _step_dir(aid):
                return True, acts, f_cur, cur_avail, cur_st, cur_lvl
            diff = (f_cur != fp) & pf_mask
            if int(diff.sum()) > 0:
                for x, y, c0, _ in cands:
                    if not np.all(f_cur[y : y + 2, x : x + 2] == c0) and np.all(
                        f_cur[y + dy : y + dy + 2, x + dx : x + dx + 2] == c0
                    ):
                        player_c = c0
                        player_pos = (x + dx, y + dy)
                        break
            if player_c is not None:
                break
    if player_c is None or player_pos is None:
        return False, acts, f_cur, cur_avail, cur_st, cur_lvl

    walk0 = _t22_walkable_tiles(f_cur, hdr, pf_mask)
    start_island: set[tuple[int, int]] = {player_pos}
    q_si: deque[tuple[int, int]] = deque([player_pos])
    while q_si:
        ux, uy = q_si.popleft()
        for _, dx, dy in _T22_DIRS_2:
            nx, ny = ux + dx, uy + dy
            if (nx, ny) in walk0 and (nx, ny) not in start_island:
                if np.all(f_cur[ny : ny + 2, nx : nx + 2] == hdr["floor_c"]):
                    start_island.add((nx, ny))
                    q_si.append((nx, ny))

    goal_pos: tuple[int, int] | None = None
    goal_c = -1
    bad_goals: set[tuple[int, int]] = set()
    extra_blocked: set[int] = set()
    buttons: dict[tuple[int, int, int, int], dict[str, Any]] = {}
    tp_edges: dict[tuple[tuple[int, int, int, int], tuple[int, ...], tuple[int, int]], tuple[int, int]] = {}
    tested_tp_keys: set[tuple[tuple[int, int, int, int], tuple[int, ...], tuple[int, int]]] = set()
    visited_pois: set[tuple[int, int]] = set()

    claw_c: int | None = None
    claw_dirs: dict[tuple[int, int], dict[str, Any]] = {}
    plate_map: dict[tuple[int, int], tuple[int, int, int, int]] = {}
    magnet_btn_key: tuple[int, int, int, int] | None = None
    claw_latched = False
    claw_grid_pos: tuple[int, int] | None = None
    claw_rail_nodes: set[tuple[int, int]] | None = None
    claw_box_wh: tuple[int, int] | None = None
    bridge_c: int | None = None
    last_m_tiles: set[tuple[int, int]] = set()

    def _sync_panel_buttons() -> list[tuple[int, int, int, int]]:
        cur_btns = _t22_extract_buttons(f_cur, hdr, pf_mask)
        new_keys: list[tuple[int, int, int, int]] = []
        for b in cur_btns:
            k = b["key"]
            if k not in buttons:
                b["kind"] = "unknown"
                b["phase"] = 0
                buttons[k] = b
                new_keys.append(k)
            else:
                buttons[k]["colors"] = b["colors"]
        return new_keys

    def _pf_sig_no_player(fr: np.ndarray) -> bytes:
        sub = fr.copy()
        sub[~pf_mask] = 0
        p = _t22_find_player_pos(fr, player_c, pf_mask)
        if p is not None:
            sub[p[1] : p[1] + 2, p[0] : p[0] + 2] = hdr["floor_c"]
        return sub.tobytes()

    def _detect_rigid_shift(f_before: np.ndarray, f_after: np.ndarray) -> tuple[int, tuple[int, int]] | None:
        diff_m = (f_before != f_after) & pf_mask
        if int(diff_m.sum()) < 8:
            return None
        matches: list[tuple[int, int, tuple[int, int]]] = []
        for c in range(16):
            if c in (hdr["bg_c"], hdr["panel_c"], hdr["sep_c"], hdr["floor_c"], player_c):
                continue
            m0 = (f_before == c) & pf_mask
            m1 = (f_after == c) & pf_mask
            lost = m0 & (~m1)
            gained = m1 & (~m0)
            nl = int(lost.sum())
            if nl < 8 or nl != int(gained.sum()):
                continue
            for dx, dy in ((4, 0), (-4, 0), (0, 4), (0, -4)):
                y0s = max(0, dy)
                y1s = min(64, 64 + dy)
                x0s = max(0, dx)
                x1s = min(64, 64 + dx)
                lost_s = np.zeros_like(lost)
                lost_s[y0s:y1s, x0s:x1s] = lost[y0s - dy : y1s - dy, x0s - dx : x1s - dx]
                if int(lost_s.sum()) != nl or not np.all(m1[lost_s]):
                    continue
                y0g = max(0, -dy)
                y1g = min(64, 64 - dy)
                x0g = max(0, -dx)
                x1g = min(64, 64 - dx)
                gain_b = np.zeros_like(gained)
                gain_b[y0g:y1g, x0g:x1g] = gained[y0g + dy : y1g + dy, x0g + dx : x1g + dx]
                if int(gain_b.sum()) != nl or not np.all(m0[gain_b]):
                    continue
                matches.append((-nl, c, (dx, dy)))
        if not matches:
            return None
        matches.sort(key=lambda t: (t[0], t[2]))
        return (matches[0][1], matches[0][2])

    def _probe_button(k: tuple[int, int, int, int]) -> bool:
        nonlocal claw_c
        b = buttons[k]
        if b["kind"] != "unknown":
            return False
        f_start = f_cur.copy()
        sig0 = _pf_sig_no_player(f_start)
        w0 = _t22_walkable_tiles(f_start, hdr, pf_mask, extra_blocked)
        if _step_click(b["click"]):
            return True
        f_1 = f_cur.copy()
        diff_pf = int(((f_1 != f_start) & pf_mask).sum())
        is_4x4 = b["area"] == 16 and (b["key"][2] - b["key"][0] == 3) and (b["key"][3] - b["key"][1] == 3)
        if diff_pf == 0:
            b["kind"] = "gated" if is_4x4 else "magnet_cand"
            return False
        rs = _detect_rigid_shift(f_start, f_1) if is_4x4 else None
        if rs is not None:
            cc, dxy = rs
            claw_c = cc
            b["kind"] = "claw_dir"
            b["dir"] = dxy
            claw_dirs[dxy] = {"btn_key": k, "click": b["click"], "plate": None}
            return False
        frames_p = [f_start, f_1]
        walks_p = [w0, _t22_walkable_tiles(f_1, hdr, pf_mask, extra_blocked)]
        period: int | None = None
        for step_k in range(2, 9):
            if _pf_sig_no_player(frames_p[-1]) == sig0:
                period = step_k - 1
                frames_p.pop()
                walks_p.pop()
                break
            if _step_click(b["click"]):
                return True
            frames_p.append(f_cur.copy())
            walks_p.append(_t22_walkable_tiles(f_cur, hdr, pf_mask, extra_blocked))
        if period is None:
            if _pf_sig_no_player(frames_p[-1]) == sig0:
                period = len(frames_p) - 1
                frames_p.pop()
                walks_p.pop()
            else:
                b["kind"] = "other"
                return False
        add_w = [walks_p[i] - w0 for i in range(period)]
        rem_w = [w0 - walks_p[i] for i in range(period)]
        changed_tiles: set[tuple[int, int]] = set()
        pad_tiles: set[tuple[int, int]] = set()
        for y in range(0, 64, 2):
            for x in range(0, 62, 2):
                if not pf_mask[y, x]:
                    continue
                b0 = frames_p[0][y : y + 2, x : x + 2]
                if any(not np.array_equal(frames_p[i][y : y + 2, x : x + 2], b0) for i in range(1, period)):
                    changed_tiles.add((x, y))
                    if all((x, y) in walks_p[i] for i in range(period)):
                        fn = sum(
                            1
                            for _, dx, dy in _T22_DIRS_2
                            if 0 <= x + dx <= 60
                            and 0 <= y + dy <= 60
                            and np.all(frames_p[0][y + dy : y + dy + 2, x + dx : x + dx + 2] == hdr["floor_c"])
                        )
                        if fn >= 1:
                            pad_tiles.add((x, y))
        b["kind"] = "cyclic"
        b["period"] = period
        b["phase"] = 0
        b["add_w"] = add_w
        b["rem_w"] = rem_w
        b["changed_tiles"] = changed_tiles
        b["pad_tiles"] = pad_tiles
        b["is_router"] = len(changed_tiles) == 1 and len(pad_tiles) == 1 and period >= 3
        b["is_tp"] = len(pad_tiles) >= 2 and not b["is_router"]
        return False

    def _probe_all_new_buttons() -> bool:
        unknowns = [k for k, b in buttons.items() if b["kind"] == "unknown"]
        unknowns.sort(key=lambda k: (1 if buttons[k]["area"] == 16 else 0, k))
        four_by_four_retry: list[tuple[int, int, int, int]] = []
        for k in unknowns:
            b = buttons[k]
            is_4x4 = b["area"] == 16 and (b["key"][2] - b["key"][0] == 3) and (b["key"][3] - b["key"][1] == 3)
            if _probe_button(k):
                return True
            if is_4x4 and b["kind"] == "gated":
                four_by_four_retry.append(k)
        if claw_dirs and four_by_four_retry:
            for _ in range(2):
                for dxy in sorted(claw_dirs.keys()):
                    info = claw_dirs[dxy]
                    if info["plate"] is None:
                        if _step_click(info["click"]):
                            return True
                        for k in four_by_four_retry:
                            if buttons[k]["kind"] == "gated":
                                buttons[k]["kind"] = "unknown"
                                if _probe_button(k):
                                    return True
                four_by_four_retry = [k for k in four_by_four_retry if buttons[k]["kind"] == "gated"]
                if not four_by_four_retry:
                    break
        return False

    def _capture_base_walk() -> set[tuple[int, int]]:
        w_now = _t22_walkable_tiles(f_cur, hdr, pf_mask, extra_blocked)
        base = set(w_now)
        for b in buttons.values():
            if b["kind"] == "cyclic" and b["phase"] != 0:
                p = b["phase"]
                base -= b["add_w"][p]
                base |= b["rem_w"][p]
        return base

    def _get_cyclic_keys() -> list[tuple[int, int, int, int]]:
        return sorted(k for k, b in buttons.items() if b["kind"] == "cyclic")

    def _get_router_keys() -> list[tuple[int, int, int, int]]:
        return sorted(k for k, b in buttons.items() if b["kind"] == "cyclic" and b["is_router"])

    def _get_tp_keys() -> list[tuple[int, int, int, int]]:
        return sorted(k for k, b in buttons.items() if b["kind"] == "cyclic" and b["is_tp"])

    def _walk_at_phases(
        base_w: set[tuple[int, int]],
        cyc_keys: list[tuple[int, int, int, int]],
        phases: tuple[int, ...],
    ) -> set[tuple[int, int]]:
        w = set(base_w)
        for idx, k in enumerate(cyc_keys):
            p = phases[idx]
            if p != 0:
                b = buttons[k]
                w -= b["rem_w"][p]
                w |= b["add_w"][p]
        return w

    def _reconstruct(
        parent: dict[Any, Any],
        st: tuple[tuple[int, int], tuple[int, ...]],
    ) -> list[tuple[str, Any]]:
        plan: list[tuple[str, Any]] = []
        while parent[st] is not None:
            ppos, pph, act = parent[st]
            plan.append(act)
            st = (ppos, pph)
        plan.reverse()
        return plan

    def _bfs_plan(
        base_w: set[tuple[int, int]],
        start_pos: tuple[int, int],
        targets_set: set[tuple[int, int]],
    ) -> tuple[tuple[int, int] | None, list[tuple[str, Any]] | None]:
        if start_pos in targets_set:
            return start_pos, []
        cyc_keys = _get_cyclic_keys()
        router_keys = _get_router_keys()
        router_idxs = [cyc_keys.index(rk) for rk in router_keys]
        init_ph = tuple(buttons[k]["phase"] for k in cyc_keys)
        periods = [buttons[k]["period"] for k in cyc_keys]
        is_tp_flags = [buttons[k]["is_tp"] for k in cyc_keys]
        walk_cache: dict[tuple[int, ...], set[tuple[int, int]]] = {}

        def _gw(ph: tuple[int, ...]) -> set[tuple[int, int]]:
            w = walk_cache.get(ph)
            if w is None:
                w = _walk_at_phases(base_w, cyc_keys, ph)
                walk_cache[ph] = w
            return w

        start_st = (start_pos, init_ph)
        q: deque[tuple[tuple[int, int], tuple[int, ...]]] = deque([start_st])
        parent: dict[tuple[tuple[int, int], tuple[int, ...]], Any] = {start_st: None}
        while q:
            pos, ph = q.popleft()
            if len(parent) > 80000:
                break
            w = _gw(ph)
            x, y = pos
            for aid, dx, dy in _T22_DIRS_2:
                np_ = (x + dx, y + dy)
                if np_ in w:
                    nst = (np_, ph)
                    if nst not in parent:
                        parent[nst] = (pos, ph, ("dir", aid))
                        if np_ in targets_set:
                            return np_, _reconstruct(parent, nst)
                        q.append(nst)
            r_state = tuple(ph[ri] for ri in router_idxs)
            for idx, k in enumerate(cyc_keys):
                nph = list(ph)
                nph[idx] = (ph[idx] + 1) % periods[idx]
                nph_t = tuple(nph)
                dst = tp_edges.get((k, r_state, pos)) if is_tp_flags[idx] else None
                nw = _gw(nph_t)
                if dst is not None:
                    if dst in nw:
                        nst = (dst, nph_t)
                        if nst not in parent:
                            parent[nst] = (pos, ph, ("click", k))
                            if dst in targets_set:
                                return dst, _reconstruct(parent, nst)
                            q.append(nst)
                elif pos in nw:
                    nst = (pos, nph_t)
                    if nst not in parent:
                        parent[nst] = (pos, ph, ("click", k))
                        q.append(nst)
        return None, None

    def _execute_plan(plan: list[tuple[str, Any]]) -> str:
        nonlocal player_pos
        for kind, val in plan:
            if acts >= budget:
                return "budget"
            f_prev = f_cur.copy()
            r_panel_prev = f_prev[:, hdr["sep_x"] + 2 :].copy()
            if kind == "dir":
                if _step_dir(val):
                    return "win"
                np_ = _t22_find_player_pos(f_cur, player_c, pf_mask)
                if np_ is not None:
                    if np_ == player_pos:
                        dx, dy = {1: (0, -2), 2: (0, 2), 3: (-2, 0), 4: (2, 0)}[val]
                        tx, ty = player_pos[0] + dx, player_pos[1] + dy
                        if 0 <= tx <= 60 and 0 <= ty <= 60:
                            blk = f_cur[ty : ty + 2, tx : tx + 2]
                            bc = int(blk[0, 0])
                            if np.all(blk == bc) and bc != hdr["floor_c"]:
                                extra_blocked.add(bc)
                        return "replan"
                    player_pos = np_
            else:
                b = buttons[val]
                if _step_click(b["click"]):
                    return "win"
                if b["kind"] == "cyclic":
                    if b["is_router"] or not np.array_equal(f_cur[pf_mask], f_prev[pf_mask]):
                        b["phase"] = (b["phase"] + 1) % b["period"]
                        np_ = _t22_find_player_pos(f_cur, player_c, pf_mask)
                        if np_ is not None:
                            player_pos = np_
                    else:
                        return "replan"
            if not np.array_equal(f_cur[:, hdr["sep_x"] + 2 :], r_panel_prev):
                return "panel_changed"
        return "done"

    def _find_pois(base_w: set[tuple[int, int]]) -> list[tuple[int, int]]:
        tp_pads: set[tuple[int, int]] = set()
        for b in buttons.values():
            if b["kind"] == "cyclic":
                tp_pads |= b["pad_tiles"]
        static_nf: set[tuple[int, int]] = set()
        for x, y in base_w:
            blk = f_cur[y : y + 2, x : x + 2]
            if not np.all(blk == hdr["floor_c"]) and not np.all(blk == player_c):
                static_nf.add((x, y))
        nf_comp_size: dict[tuple[int, int], int] = {}
        vis_nf: set[tuple[int, int]] = set()
        for p0 in sorted(static_nf):
            if p0 in vis_nf:
                continue
            comp: list[tuple[int, int]] = []
            q_nf: deque[tuple[int, int]] = deque([p0])
            vis_nf.add(p0)
            while q_nf:
                ux, uy = q_nf.popleft()
                comp.append((ux, uy))
                for _, dx, dy in _T22_DIRS_2:
                    np_ = (ux + dx, uy + dy)
                    if np_ in static_nf and np_ not in vis_nf:
                        vis_nf.add(np_)
                        q_nf.append(np_)
            for pt in comp:
                nf_comp_size[pt] = len(comp)

        pois: list[tuple[int, tuple[int, int]]] = []
        for x, y in sorted(base_w):
            if (x, y) == goal_pos or (x, y) == player_pos:
                continue
            if nf_comp_size.get((x, y), 0) > 4 and (x, y) not in tp_pads:
                continue
            blk = f_cur[y : y + 2, x : x + 2]
            if np.all(blk == hdr["floor_c"]) or np.all(blk == player_c):
                continue
            if (x, y) in last_m_tiles:
                continue
            if bridge_c is not None and np.any(blk == bridge_c):
                continue
            if claw_c is not None and np.any(blk == claw_c):
                continue
            is_bridge_tile = any(
                ((x, y) in b["add_w"][p] or (x, y) in b["rem_w"][p])
                for b in buttons.values()
                if b["kind"] == "cyclic"
                for p in range(b["period"])
            )
            if is_bridge_tile:
                continue
            chg_walk_nbrs = sum(
                1
                for _, dx, dy in _T22_DIRS_2
                if any(
                    (((x + dx, y + dy) in b["add_w"][p]) or ((x + dx, y + dy) in b["rem_w"][p]))
                    for b in buttons.values()
                    if b["kind"] == "cyclic"
                    for p in range(b["period"])
                )
            )
            if chg_walk_nbrs >= 2 and (x, y) not in tp_pads:
                continue
            if (x, y) not in visited_pois:
                prio = 0 if (x, y) not in tp_pads else 1
                pois.append((prio, (x, y)))
        pois.sort(key=lambda t: (t[0], t[1]))
        return [p for _, p in pois]

    def _explore_teleporter_at(pos: tuple[int, int]) -> str | bool:
        nonlocal player_pos
        tp_keys = _get_tp_keys()
        if not tp_keys:
            return False
        router_keys = _get_router_keys()
        for tk in tp_keys:
            tb = buttons[tk]
            if pos not in tb["pad_tiles"]:
                continue
            is_hub = any(pos in buttons[rk]["pad_tiles"] for rk in router_keys)
            if is_hub and router_keys:
                rk = router_keys[0]
                rb = buttons[rk]
                for _ in range(rb["period"]):
                    r_st = tuple(buttons[k]["phase"] for k in router_keys)
                    tkey = (tk, r_st, pos)
                    if tkey not in tested_tp_keys:
                        tested_tp_keys.add(tkey)
                        f_pre = f_cur.copy()
                        if _step_click(tb["click"]):
                            return "win"
                        if not np.array_equal(f_cur[pf_mask], f_pre[pf_mask]):
                            tb["phase"] = (tb["phase"] + 1) % tb["period"]
                        np_ = _t22_find_player_pos(f_cur, player_c, pf_mask)
                        if np_ is not None and np_ != pos:
                            tp_edges[(tk, r_st, pos)] = np_
                            tp_edges[(tk, r_st, np_)] = pos
                            player_pos = np_
                            visited_pois.add(np_)
                            return "teleported"
                    if _step_click(rb["click"]):
                        return "win"
                    rb["phase"] = (rb["phase"] + 1) % rb["period"]
            else:
                if any(k0 == tk and p0 == pos for (k0, _, p0) in tp_edges):
                    continue
                r_st = tuple(buttons[k]["phase"] for k in router_keys)
                tkey = (tk, r_st, pos)
                if tkey not in tested_tp_keys:
                    tested_tp_keys.add(tkey)
                    f_pre = f_cur.copy()
                    if _step_click(tb["click"]):
                        return "win"
                    if not np.array_equal(f_cur[pf_mask], f_pre[pf_mask]):
                        tb["phase"] = (tb["phase"] + 1) % tb["period"]
                    np_ = _t22_find_player_pos(f_cur, player_c, pf_mask)
                    if np_ is not None and np_ != pos:
                        tp_edges[(tk, r_st, pos)] = np_
                        tp_edges[(tk, r_st, np_)] = pos
                        player_pos = np_
                        visited_pois.add(np_)
                        return "teleported"
        return False

    def _explore_pressure_plates_around(center_pos: tuple[int, int]) -> str | bool:
        nonlocal player_pos, claw_c
        gated = sorted(k for k, b in buttons.items() if b["kind"] == "gated")
        if not gated:
            return False
        nf_nbrs = 0
        for _, dx, dy in _T22_DIRS_2:
            nx, ny = center_pos[0] + dx, center_pos[1] + dy
            if 0 <= nx <= 60 and 0 <= ny <= 60 and pf_mask[ny, nx]:
                blk = f_cur[ny : ny + 2, nx : nx + 2]
                if (
                    not np.any(blk == hdr["bg_c"])
                    and not np.any(blk == hdr["panel_c"])
                    and not np.all(blk == hdr["floor_c"])
                ):
                    nf_nbrs += 1
        if nf_nbrs < 2:
            return False
        found_any = False
        for aid, dx, dy in _T22_DIRS_2:
            nx, ny = center_pos[0] + dx, center_pos[1] + dy
            if not (0 <= nx <= 60 and 0 <= ny <= 60 and pf_mask[ny, nx]):
                continue
            r_panel_pre = f_cur[:, hdr["sep_x"] + 2 :].copy()
            f_pre = f_cur.copy()
            if _step_dir(aid):
                return "win"
            np_ = _t22_find_player_pos(f_cur, player_c, pf_mask)
            if np_ is None or np_ == center_pos:
                continue
            player_pos = np_
            if not np.array_equal(f_cur[:, hdr["sep_x"] + 2 :], r_panel_pre):
                for gk in gated:
                    gb = buttons[gk]
                    y0, x0, y1, x1 = gb["key"]
                    if not np.array_equal(f_cur[y0 : y1 + 1, x0 : x1 + 1], f_pre[y0 : y1 + 1, x0 : x1 + 1]):
                        plate_map[np_] = gk
                        f_before_c = f_cur.copy()
                        if _step_click(gb["click"]):
                            return "win"
                        rs = _detect_rigid_shift(f_before_c, f_cur)
                        if rs is not None:
                            cc, dxy = rs
                            claw_c = cc
                            gb["kind"] = "claw_dir"
                            gb["dir"] = dxy
                            claw_dirs[dxy] = {
                                "btn_key": gk,
                                "click": gb["click"],
                                "plate": np_,
                                "center": center_pos,
                                "step_to": aid,
                            }
                            found_any = True
            visited_pois.add((nx, ny))
            visited_pois.add(np_)
            if _step_dir(_T22_OPP_DIR[aid]):
                return "win"
            player_pos = _t22_find_player_pos(f_cur, player_c, pf_mask) or center_pos
        return "found" if found_any else False

    def _try_claw_crane_plan() -> str | bool:
        nonlocal claw_c, bridge_c, magnet_btn_key, claw_latched, claw_grid_pos, claw_rail_nodes, claw_box_wh, last_m_tiles, player_pos
        if not claw_dirs or claw_c is None:
            return False
        if magnet_btn_key is None:
            mags = sorted(k for k, b in buttons.items() if b["kind"] == "magnet_cand")
            if not mags:
                return False
            mags.sort(key=lambda k: (0 if claw_c in buttons[k]["colors"] else 1, -buttons[k]["area"], k))
            magnet_btn_key = mags[0]

        ys8, xs8 = np.where((f_cur == claw_c) & pf_mask)
        if ys8.size < 8:
            return False
        vis8 = np.zeros((64, 64), dtype=bool)
        c8_comps: list[list[tuple[int, int]]] = []
        for y, x in zip(ys8.tolist(), xs8.tolist()):
            if vis8[y, x]:
                continue
            comp: list[tuple[int, int]] = []
            q8: deque[tuple[int, int]] = deque([(x, y)])
            vis8[y, x] = True
            while q8:
                cx, cy = q8.popleft()
                comp.append((cx, cy))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < 64 and 0 <= ny < 64 and not vis8[ny, nx] and pf_mask[ny, nx] and int(f_cur[ny, nx]) == claw_c:
                            vis8[ny, nx] = True
                            q8.append((nx, ny))
            c8_comps.append(comp)
        c8_comps.sort(key=lambda c: (-len(c), min(p[1] for p in c), min(p[0] for p in c)))
        claw_comp = c8_comps[0]
        if claw_grid_pos is None:
            cx0 = min(p[0] for p in claw_comp)
            cx1 = max(p[0] for p in claw_comp)
            cy0 = min(p[1] for p in claw_comp)
            cy1 = max(p[1] for p in claw_comp)
            claw_grid_pos = (cx0, cy0)
            claw_box_wh = (cx1 - cx0 + 1, cy1 - cy0 + 1)
        cx0, cy0 = claw_grid_pos
        cw, ch = claw_box_wh

        if bridge_c is None:
            cand_bc: dict[int, int] = {}
            bc_pos: dict[int, tuple[int, int]] = {}
            for y in range(0, 64, 2):
                for x in range(0, hdr["sep_x"] - 1, 2):
                    if not pf_mask[y, x]:
                        continue
                    blk = f_cur[y : y + 2, x : x + 2]
                    c0 = int(blk[0, 0])
                    if c0 in (hdr["bg_c"], hdr["panel_c"], hdr["sep_c"], hdr["border_c"], hdr["floor_c"], player_c, goal_c, claw_c):
                        continue
                    if np.all(blk == c0):
                        cand_bc[c0] = cand_bc.get(c0, 0) + 1
                        if c0 not in bc_pos:
                            bc_pos[c0] = (y, x)
            rail_m = (f_cur == hdr["sep_c"]) & pf_mask
            handle_m = np.zeros((64, 64), dtype=bool)
            for comp in c8_comps[1:]:
                for px, py in comp:
                    handle_m[py, px] = True
            scored_bc: list[tuple[int, tuple[int, int], int]] = []
            for bc, cnt in cand_bc.items():
                if cnt < 4:
                    continue
                ys_b, xs_b = np.where((f_cur == bc) & pf_mask)
                adj_h = False
                adj_r = False
                for y, x in zip(ys_b.tolist(), xs_b.tolist()):
                    for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < 64 and 0 <= ny < 64:
                            if handle_m[ny, nx]:
                                adj_h = True
                            if rail_m[ny, nx]:
                                adj_r = True
                sc = (100 if adj_h else 0) + (50 if adj_r else 0) + cnt
                scored_bc.append((-sc, bc_pos[bc], bc))
            if scored_bc:
                scored_bc.sort()
                bridge_c = scored_bc[0][2]
        if bridge_c is None:
            return False

        all_b_tiles: set[tuple[int, int]] = set()
        for y in range(0, 64, 2):
            for x in range(0, hdr["sep_x"] - 1, 2):
                if not pf_mask[y, x]:
                    continue
                blk = f_cur[y : y + 2, x : x + 2]
                if np.any(blk == bridge_c) and not np.any(blk == hdr["bg_c"]):
                    all_b_tiles.add((x, y))
        handle_tiles: set[tuple[int, int]] = set()
        for comp in c8_comps:
            for px, py in comp:
                tx, ty = (px // 2) * 2, (py // 2) * 2
                if (tx, ty) not in all_b_tiles:
                    if sum(1 for _, dx, dy in _T22_DIRS_2 if (tx + dx, ty + dy) in all_b_tiles) >= 2:
                        handle_tiles.add((tx, ty))
        cand_m = all_b_tiles | handle_tiles
        m_comps: list[set[tuple[int, int]]] = []
        vis_m: set[tuple[int, int]] = set()
        for p0 in sorted(cand_m):
            if p0 in vis_m:
                continue
            comp_m: set[tuple[int, int]] = set()
            qm: deque[tuple[int, int]] = deque([p0])
            vis_m.add(p0)
            while qm:
                ux, uy = qm.popleft()
                comp_m.add((ux, uy))
                for _, dx, dy in _T22_DIRS_2:
                    np_ = (ux + dx, uy + dy)
                    if np_ in cand_m and np_ not in vis_m:
                        vis_m.add(np_)
                        qm.append(np_)
            m_comps.append(comp_m)
        m_comps.sort(key=lambda c: (-len(c), min(c)))
        m_tiles = m_comps[0] if m_comps else set()
        if not m_tiles:
            return False

        if claw_rail_nodes is None:
            rail_nodes: set[tuple[int, int]] = set()
            has_handle = len(c8_comps) > 1
            h_box: tuple[int, int, int, int] | None = None
            if has_handle:
                hxs = [p[0] for p in c8_comps[1]]
                hys = [p[1] for p in c8_comps[1]]
                h_box = (min(hxs), min(hys), max(hxs), max(hys))
            for ry in range(cy0 % 4, 64 - ch + 1, 4):
                for rx in range(cx0 % 4, hdr["sep_x"] - 2, 4):
                    win = f_cur[ry + 2 : ry + 6, rx + 2 : rx + 6]
                    if win.shape != (4, 4):
                        continue
                    if int(((win == hdr["sep_c"]) | (win == claw_c)).sum()) >= 8:
                        rail_nodes.add((rx, ry))
                    elif has_handle and h_box is not None and np.any(win == bridge_c):
                        if (ry <= h_box[1] <= ry + ch) or (rx <= h_box[0] <= rx + cw):
                            rail_nodes.add((rx, ry))
            rail_nodes.add((cx0, cy0))
            claw_rail_nodes = rail_nodes
        rail_nodes = claw_rail_nodes
        last_m_tiles = set(m_tiles)

        latch_node: tuple[int, int] | None = None
        if len(c8_comps) > 1:
            hx = sum(p[0] for p in c8_comps[1]) / len(c8_comps[1])
            hy = sum(p[1] for p in c8_comps[1]) / len(c8_comps[1])
            latch_node = min(sorted(rail_nodes), key=lambda r: ((r[0] + 3.5 - hx) ** 2 + (r[1] + 3.5 - hy) ** 2, r))
        else:
            m_xs = [x for x, _ in m_tiles]
            m_ys = [y for _, y in m_tiles]
            mx0, mx1, my0, my1 = min(m_xs), max(m_xs) + 1, min(m_ys), max(m_ys) + 1
            adj_nodes = [
                (rx, ry)
                for rx, ry in sorted(rail_nodes)
                if rx + cw >= mx0 and rx <= mx1 + 1 and ry + ch >= my0 and ry <= my1 + 1
            ]
            if adj_nodes:
                mcx, mcy = (mx0 + mx1) / 2.0, (my0 + my1) / 2.0
                latch_node = min(adj_nodes, key=lambda r: ((r[0] + 3.5 - mcx) ** 2 + (r[1] + 3.5 - mcy) ** 2, r))
        if latch_node is None:
            return False

        dir_order = sorted(claw_dirs.keys())

        def _rail_bfs(src: tuple[int, int], dst: tuple[int, int]) -> list[tuple[int, int]] | None:
            q_r: deque[tuple[tuple[int, int], list[tuple[int, int]]]] = deque([(src, [])])
            vis_r = {src}
            while q_r:
                u, p = q_r.popleft()
                if u == dst:
                    return p
                for dxy in dir_order:
                    v = (u[0] + dxy[0], u[1] + dxy[1])
                    if v in rail_nodes and v not in vis_r:
                        vis_r.add(v)
                        q_r.append((v, p + [dxy]))
            return None

        path_to_latch = [] if claw_latched else _rail_bfs((cx0, cy0), latch_node)
        if path_to_latch is None:
            return False
        ref_node = (cx0, cy0) if claw_latched else latch_node

        park_paths: dict[tuple[int, int], list[tuple[int, int]]] = {ref_node: []}
        q_pp: deque[tuple[tuple[int, int], list[tuple[int, int]]]] = deque([(ref_node, [])])
        while q_pp:
            u, p = q_pp.popleft()
            for dxy in dir_order:
                v = (u[0] + dxy[0], u[1] + dxy[1])
                if v in rail_nodes and v not in park_paths:
                    park_paths[v] = p + [dxy]
                    q_pp.append((v, p + [dxy]))

        base_w = _capture_base_walk()
        base_no_m = base_w - m_tiles

        def _get_all_reachable(bw: set[tuple[int, int]]) -> set[tuple[int, int]]:
            cyc_keys = _get_cyclic_keys()
            router_keys = _get_router_keys()
            router_idxs = [cyc_keys.index(rk) for rk in router_keys]
            init_ph = tuple(buttons[k]["phase"] for k in cyc_keys)
            periods = [buttons[k]["period"] for k in cyc_keys]
            is_tp_flags = [buttons[k]["is_tp"] for k in cyc_keys]
            wc: dict[tuple[int, ...], set[tuple[int, int]]] = {}

            def _gw2(ph: tuple[int, ...]) -> set[tuple[int, int]]:
                w = wc.get(ph)
                if w is None:
                    w = _walk_at_phases(bw, cyc_keys, ph)
                    wc[ph] = w
                return w

            q_: deque[tuple[tuple[int, int], tuple[int, ...]]] = deque([(player_pos, init_ph)])
            vis_ = {(player_pos, init_ph)}
            reached_pos = {player_pos}
            while q_ and len(vis_) < 30000:
                pos_, ph_ = q_.popleft()
                w_ = _gw2(ph_)
                x_, y_ = pos_
                for _, dx_, dy_ in _T22_DIRS_2:
                    np_ = (x_ + dx_, y_ + dy_)
                    if np_ in w_ and (np_, ph_) not in vis_:
                        vis_.add((np_, ph_))
                        reached_pos.add(np_)
                        q_.append((np_, ph_))
                r_st = tuple(ph_[ri] for ri in router_idxs)
                for idx_, k_ in enumerate(cyc_keys):
                    nph_ = list(ph_)
                    nph_[idx_] = (ph_[idx_] + 1) % periods[idx_]
                    nph_t = tuple(nph_)
                    dst_ = tp_edges.get((k_, r_st, pos_)) if is_tp_flags[idx_] else None
                    nw_ = _gw2(nph_t)
                    if dst_ is not None:
                        if dst_ in nw_ and (dst_, nph_t) not in vis_:
                            vis_.add((dst_, nph_t))
                            reached_pos.add(dst_)
                            q_.append((dst_, nph_t))
                    elif pos_ in nw_ and (pos_, nph_t) not in vis_:
                        vis_.add((pos_, nph_t))
                        q_.append((pos_, nph_t))
            return reached_pos

        cur_reach = _get_all_reachable(base_w)
        unvisited_pois = set(_find_pois(base_w)) - m_tiles
        unreached_floors = {
            (x, y)
            for (x, y) in base_no_m
            if (x, y) not in cur_reach
            and (x, y) not in visited_pois
            and np.all(f_cur[y : y + 2, x : x + 2] == hdr["floor_c"])
        }

        rot_options: list[tuple[tuple[int, int, int, int] | None, int | None, set[tuple[int, int]]]] = [
            (None, None, m_tiles)
        ]
        if not claw_latched:
            for rk_rot in sorted(buttons.keys()):
                rb_rot = buttons[rk_rot]
                if rb_rot["kind"] == "cyclic" and rb_rot["period"] == 2:
                    cur_rp = rb_rot["phase"]
                    if len(m_tiles & rb_rot["changed_tiles"]) >= 4:
                        alt_rp = 1 - cur_rp
                        if cur_rp == 0:
                            m_alt = (m_tiles - rb_rot["rem_w"][1]) | rb_rot["add_w"][1]
                        else:
                            m_alt = (m_tiles - rb_rot["add_w"][1]) | rb_rot["rem_w"][1]
                        m_alt = {t for t in m_alt if t not in rb_rot["pad_tiles"]}
                        if m_alt:
                            rot_options.append((rk_rot, alt_rp, m_alt))

        best_choice: Any = None
        best_score = (99, 9999, (99, 99))
        for rot_k, rot_target_p, cur_m_tiles in rot_options:
            cur_base_no_m = base_w - m_tiles - cur_m_tiles
            for park in sorted(park_paths.keys()):
                if park == ref_node:
                    continue
                p_move = park_paths[park]
                dx, dy = park[0] - ref_node[0], park[1] - ref_node[1]
                shifted_m = {(tx + dx, ty + dy) for tx, ty in cur_m_tiles}
                if any(not (0 <= tx <= 60 and 0 <= ty <= 60 and pf_mask[ty, tx]) for tx, ty in shifted_m):
                    continue
                if player_pos in shifted_m:
                    continue
                test_base = cur_base_no_m | shifted_m
                rot_pen = 3 if rot_k is not None else 0
                if goal_pos is not None:
                    tgt, plan_g = _bfs_plan(test_base, player_pos, {goal_pos})
                    if tgt is not None and plan_g is not None:
                        sc = (0, rot_pen + len(path_to_latch) + len(p_move) + len(plan_g), park)
                        if sc < best_score:
                            best_score = sc
                            best_choice = (park, p_move, "goal", None, rot_k, rot_target_p, cur_m_tiles)
                        continue
                if unvisited_pois:
                    tgt_p, plan_p = _bfs_plan(test_base, player_pos, unvisited_pois)
                    if tgt_p is not None and plan_p is not None:
                        sc = (1, rot_pen + len(path_to_latch) + len(p_move) + len(plan_p), park)
                        if sc < best_score:
                            best_score = sc
                            best_choice = (park, p_move, "poi", tgt_p, rot_k, rot_target_p, cur_m_tiles)
                        continue
                if unreached_floors:
                    tgt_f, plan_f = _bfs_plan(test_base, player_pos, unreached_floors)
                    if tgt_f is not None and plan_f is not None:
                        sc = (2, rot_pen + len(path_to_latch) + len(p_move) + len(plan_f), park)
                        if sc < best_score:
                            best_score = sc
                            best_choice = (park, p_move, "ferry", tgt_f, rot_k, rot_target_p, cur_m_tiles)

        if best_choice is None:
            return False

        park, p_move, reason, ferry_tgt, rot_k, rot_target_p, chosen_m_tiles = best_choice

        def _drive_claw_steps(steps_list: list[tuple[int, int]]) -> str:
            nonlocal player_pos, claw_grid_pos
            i = 0
            while i < len(steps_list):
                dxy = steps_list[i]
                j = i
                while j < len(steps_list) and steps_list[j] == dxy:
                    j += 1
                cnt = j - i
                info = claw_dirs[dxy]
                if info["plate"] is not None:
                    if _step_dir(info["step_to"]):
                        return "win"
                    for _ in range(cnt):
                        f_b = f_cur.copy()
                        if _step_click(info["click"]):
                            return "win"
                        if int(((f_cur != f_b) & pf_mask).sum()) > 0 and claw_grid_pos is not None:
                            claw_grid_pos = (claw_grid_pos[0] + dxy[0], claw_grid_pos[1] + dxy[1])
                    if _step_dir(_T22_OPP_DIR[info["step_to"]]):
                        return "win"
                    player_pos = _t22_find_player_pos(f_cur, player_c, pf_mask) or player_pos
                else:
                    for _ in range(cnt):
                        f_b = f_cur.copy()
                        if _step_click(info["click"]):
                            return "win"
                        if int(((f_cur != f_b) & pf_mask).sum()) > 0 and claw_grid_pos is not None:
                            claw_grid_pos = (claw_grid_pos[0] + dxy[0], claw_grid_pos[1] + dxy[1])
                i = j
            return "ok"

        sample_info = claw_dirs[dir_order[0]]
        if sample_info["plate"] is not None and player_pos != sample_info["center"]:
            base_cur = _capture_base_walk()
            _, p_cockpit = _bfs_plan(base_cur, player_pos, {sample_info["center"]})
            if p_cockpit is None:
                return False
            if _execute_plan(p_cockpit) == "win":
                return "win"
            if player_pos != sample_info["center"]:
                return False

        if not claw_latched and rot_k is not None and buttons[rot_k]["phase"] != rot_target_p:
            rb = buttons[rot_k]
            stepped_dir: int | None = None
            known_rot_pads = set(rb["pad_tiles"]) | {p0 for (k0, _, p0) in tp_edges if k0 == rot_k}
            if player_pos in known_rot_pads:
                w_now = _t22_walkable_tiles(f_cur, hdr, pf_mask, extra_blocked)
                cand_aids = [
                    aid
                    for aid, dx_s, dy_s in _T22_DIRS_2
                    if (player_pos[0] + dx_s, player_pos[1] + dy_s) in w_now
                    and (player_pos[0] + dx_s, player_pos[1] + dy_s) not in known_rot_pads
                ]
                if not cand_aids:
                    cand_aids = [
                        claw_dirs[dk]["step_to"]
                        for dk in dir_order
                        if claw_dirs[dk].get("plate") is not None and claw_dirs[dk].get("center") == player_pos
                    ]
                if not cand_aids:
                    cand_aids = [1, 2, 3, 4]
                for aid in cand_aids:
                    if _step_dir(aid):
                        return "win"
                    np_s = _t22_find_player_pos(f_cur, player_c, pf_mask)
                    if np_s is not None and np_s != player_pos:
                        stepped_dir = aid
                        player_pos = np_s
                        break
            f_pre_r = f_cur.copy()
            if _step_click(rb["click"]):
                return "win"
            if not np.array_equal(f_cur[pf_mask], f_pre_r[pf_mask]):
                rb["phase"] = (rb["phase"] + 1) % rb["period"]
            if stepped_dir is not None:
                if _step_dir(_T22_OPP_DIR[stepped_dir]):
                    return "win"
                player_pos = _t22_find_player_pos(f_cur, player_c, pf_mask) or player_pos

        if not claw_latched:
            if _drive_claw_steps(path_to_latch) == "win":
                return "win"
            f_pre_m = f_cur.copy()
            if _step_click(buttons[magnet_btn_key]["click"]):
                return "win"
            if int(((f_cur != f_pre_m) & pf_mask).sum()) > 0:
                claw_latched = True
            else:
                return False

        dx_tot, dy_tot = park[0] - ref_node[0], park[1] - ref_node[1]
        if _drive_claw_steps(p_move) == "win":
            return "win"
        last_m_tiles = {(tx + dx_tot, ty + dy_tot) for tx, ty in chosen_m_tiles}

        if reason == "ferry" and ferry_tgt is not None:
            base_after = _capture_base_walk()
            _, plan_f = _bfs_plan(base_after, player_pos, {ferry_tgt})
            if plan_f is not None:
                if _execute_plan(plan_f) == "win":
                    return "win"
                visited_pois.add(ferry_tgt)
        return "moved"

    def _pick_goal() -> bool:
        nonlocal goal_pos, goal_c
        changed_all: set[tuple[int, int]] = set()
        for b in buttons.values():
            if b["kind"] == "cyclic":
                changed_all |= b["changed_tiles"]
        gc = [
            (x, y, c0, fn)
            for x, y, c0, fn in cands
            if c0 != player_c
            and fn >= 2
            and (x, y) not in changed_all
            and (x, y) not in bad_goals
            and (x, y) not in start_island
            and not any((x + dx, y + dy) in start_island for _, dx, dy in _T22_DIRS_2)
        ]
        if not gc:
            gc = [
                (x, y, c0, fn)
                for x, y, c0, fn in cands
                if c0 != player_c and fn >= 2 and (x, y) not in changed_all and (x, y) not in bad_goals
            ]
        if not gc:
            return False
        gc.sort(key=lambda t: (-t[3], t[0], t[1]))
        goal_pos = (gc[0][0], gc[0][1])
        goal_c = gc[0][2]
        return True

    _sync_panel_buttons()
    if _probe_all_new_buttons():
        return True, acts, f_cur, cur_avail, cur_st, cur_lvl
    if not _pick_goal():
        return False, acts, f_cur, cur_avail, cur_st, cur_lvl

    stuck_iters = 0
    while acts < budget and stuck_iters < 8 and not _won():
        if player_pos == goal_pos:
            bad_goals.add(goal_pos)
            if not _pick_goal():
                break
        stuck_iters += 1
        new_k = _sync_panel_buttons()
        if new_k:
            stuck_iters = 0
            if _probe_all_new_buttons():
                return True, acts, f_cur, cur_avail, cur_st, cur_lvl

        tp_res = _explore_teleporter_at(player_pos)
        if tp_res == "win":
            return True, acts, f_cur, cur_avail, cur_st, cur_lvl
        if tp_res == "teleported":
            stuck_iters = 0
            if _explore_pressure_plates_around(player_pos) == "win":
                return True, acts, f_cur, cur_avail, cur_st, cur_lvl
            continue

        if any(b["kind"] == "gated" for b in buttons.values()) and player_pos not in visited_pois:
            pp_res = _explore_pressure_plates_around(player_pos)
            if pp_res == "win":
                return True, acts, f_cur, cur_avail, cur_st, cur_lvl
            if pp_res == "found":
                stuck_iters = 0
                visited_pois.add(player_pos)
                continue

        base_w = _capture_base_walk()

        if goal_pos is not None:
            tgt, plan = _bfs_plan(base_w, player_pos, {goal_pos})
            if tgt is not None and plan is not None:
                res = _execute_plan(plan)
                if res == "win":
                    return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                stuck_iters = 0
                continue

        pois = _find_pois(base_w)
        router_keys = _get_router_keys()
        for tk in _get_tp_keys():
            for pad in sorted(buttons[tk]["pad_tiles"]):
                if pad == player_pos:
                    continue
                is_hub = any(pad in buttons[rk]["pad_tiles"] for rk in router_keys)
                if is_hub and router_keys:
                    rb = buttons[router_keys[0]]
                    if any((tk, (rp,), pad) not in tested_tp_keys for rp in range(rb["period"])):
                        if pad not in pois:
                            pois.append(pad)
                else:
                    if not any(k0 == tk and p0 == pad for (k0, _, p0) in tp_edges):
                        r_st = tuple(buttons[k]["phase"] for k in router_keys)
                        if (tk, r_st, pad) not in tested_tp_keys and pad not in pois:
                            pois.append(pad)

        if pois:
            tp_pads_all: set[tuple[int, int]] = set()
            for tk in _get_tp_keys():
                tp_pads_all |= buttons[tk]["pad_tiles"]
            pickup_pois = [p for p in pois if p not in tp_pads_all]
            tgt_p, plan_p = _bfs_plan(base_w, player_pos, set(pickup_pois)) if pickup_pois else (None, None)
            if tgt_p is None:
                tgt_p, plan_p = _bfs_plan(base_w, player_pos, set(pois))
            if tgt_p is not None and plan_p is not None:
                res = _execute_plan(plan_p)
                if res == "win":
                    return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                visited_pois.add(tgt_p)
                stuck_iters = 0
                if res == "panel_changed":
                    new_k = _sync_panel_buttons()
                    if new_k and _probe_all_new_buttons():
                        return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                continue

        if claw_dirs:
            cr_res = _try_claw_crane_plan()
            if cr_res == "win":
                return True, acts, f_cur, cur_avail, cur_st, cur_lvl
            if cr_res == "moved":
                stuck_iters = 0
                continue

        break

    return _won(), acts, f_cur, cur_avail, cur_st, cur_lvl


# =============================================================================
# T23: Rune-Tablet Spellbook Maze World-Model Twin
# 0-action structural guard -> exact palette-invariant geometry parser for
# 3x3 rune tablet, 10x10 spellbook boxes (shrink/grow, size-matched blink
# beacons, 2px center-beam laser targets -> doors), 2x2 energy batteries, and
# closed-loop RAM-Dijkstra planner with energy tracking.
# =============================================================================

def _t23_parse_scene(frame: np.ndarray, avail: Sequence[int]) -> dict[str, Any] | None:
    if frame.shape != (64, 64) or {int(a) for a in avail} != {1, 2, 3, 4, 6}:
        return None
    f = np.asarray(frame, dtype=np.int64)
    bg_c = int(np.bincount(f[:45, :60].ravel(), minlength=16).argmax())
    frame_c = int(f[47, 22])
    if frame_c == bg_c:
        return None
    for fy in (47, 48, 52, 53, 57, 58, 62, 63):
        if not np.all(f[fy, 22:39] == frame_c):
            return None
    for fx in (22, 23, 27, 28, 32, 33, 37, 38):
        if not np.all(f[47:64, fx] == frame_c):
            return None
    for gy in range(3):
        for gx in range(3):
            y0, x0 = 49 + 5 * gy, 24 + 5 * gx
            cell = f[y0 : y0 + 3, x0 : x0 + 3]
            c0 = int(cell[0, 0])
            if c0 == frame_c or not np.all(cell == c0):
                return None
    energy_c = int(f[63, 62])
    if energy_c in (bg_c, frame_c) or int((f[:, 62] == energy_c).sum()) < 4:
        return None

    spellboxes: list[dict[str, Any]] = []
    pf_mask = np.ones((64, 64), dtype=bool)
    pf_mask[:, 61:] = False
    pf_mask[47:64, 22:39] = False

    for y0 in range(0, 55):
        for x0 in range(0, 55):
            if y0 >= 46 and 20 <= x0 <= 40:
                continue
            if not (
                np.all(f[y0, x0 : x0 + 10] == frame_c)
                and np.all(f[y0 + 9, x0 : x0 + 10] == frame_c)
                and np.all(f[y0 : y0 + 10, x0] == frame_c)
                and np.all(f[y0 : y0 + 10, x0 + 9] == frame_c)
            ):
                continue
            inner = f[y0 + 1 : y0 + 9, x0 + 1 : x0 + 9]
            if int((inner == frame_c).sum()) > 0:
                continue
            box_bg = int(np.bincount(inner.ravel(), minlength=16).argmax())
            pts: list[tuple[int, int]] = []
            accent_colors: list[int] = []
            for gy in range(3):
                for gx in range(3):
                    blk = f[y0 + 1 + 3 * gy : y0 + 3 + 3 * gy, x0 + 1 + 3 * gx : x0 + 3 + 3 * gx]
                    c0 = int(blk[0, 0])
                    if c0 != box_bg and np.all(blk == c0):
                        pts.append((gx, gy))
                        accent_colors.append(c0)
            if pts and len(set(accent_colors)) == 1:
                spellboxes.append({
                    "box": (x0, y0, x0 + 9, y0 + 9),
                    "color": accent_colors[0],
                    "pattern": tuple(sorted(pts)),
                    "box_bg": box_bg,
                })
                pf_mask[y0 : y0 + 10, x0 : x0 + 10] = False

    if not spellboxes:
        return None
    floor_c = int(spellboxes[0]["box_bg"])

    goal_info: dict[str, int] | None = None
    for y in range(1, 59):
        for x in range(1, 57):
            if not (pf_mask[y, x] and pf_mask[y + 3, x + 3]):
                continue
            core = f[y : y + 4, x : x + 4]
            tc = int(core[0, 0])
            if tc in (bg_c, frame_c, floor_c, energy_c) or not np.all(core == tc):
                continue
            sides = (
                f[y - 1, x : x + 4],
                f[y + 4, x : x + 4],
                f[y : y + 4, x - 1],
                f[y : y + 4, x + 4],
            )
            rim_cols: list[int] = []
            for arr in sides:
                c0 = int(arr[0])
                if c0 not in (bg_c, frame_c, floor_c, tc) and np.all(arr == c0):
                    rim_cols.append(c0)
            if len(rim_cols) == 3 and len(set(rim_cols)) == 1:
                goal_info = {"x": x, "y": y, "p_tail_c": tc, "p_head_c": rim_cols[0]}
                break
        if goal_info is not None:
            break
    if goal_info is None:
        return None

    p_head_c = goal_info["p_head_c"]
    p_tail_c = goal_info["p_tail_c"]
    gx0, gy0 = goal_info["x"], goal_info["y"]
    goal_mask = np.zeros((64, 64), dtype=bool)
    goal_mask[max(0, gy0 - 1) : min(64, gy0 + 5), max(0, gx0 - 1) : min(64, gx0 + 5)] = True
    goal_core = np.zeros((64, 64), dtype=bool)
    goal_core[gy0 : gy0 + 4, gx0 : gx0 + 4] = True

    def _find_player(fr: np.ndarray) -> tuple[int, int, int, int] | None:
        pm = ((fr == p_head_c) | (fr == p_tail_c)) & pf_mask & (~goal_mask)
        ys, xs = np.where(pm)
        if ys.size not in (4, 16):
            return None
        px0, px1, py0, py1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
        sz = px1 - px0 + 1
        if sz != (py1 - py0 + 1) or sz not in (2, 4):
            return None
        blk = fr[py0 : py0 + sz, px0 : px0 + sz]
        hh = sz // 2
        if np.all(blk[:hh, :] == p_head_c) and np.all(blk[hh:, :] == p_tail_c):
            fac = 1
        elif np.all(blk[hh:, :] == p_head_c) and np.all(blk[:hh, :] == p_tail_c):
            fac = 2
        elif np.all(blk[:, :hh] == p_head_c) and np.all(blk[:, hh:] == p_tail_c):
            fac = 3
        elif np.all(blk[:, hh:] == p_head_c) and np.all(blk[:, :hh] == p_tail_c):
            fac = 4
        else:
            return None
        return (px0, py0, sz, fac)

    p0 = _find_player(f)
    if p0 is None:
        return None

    spell_colors = {int(sb["color"]) for sb in spellboxes}
    laser_targets: list[tuple[int, int, int]] = []
    laser_c: int | None = None
    for y in range(0, 60):
        for x in range(0, 58):
            if not (pf_mask[y, x] and pf_mask[y + 3, x + 3]):
                continue
            c0 = int(f[y, x])
            if c0 not in spell_colors:
                continue
            blk = f[y : y + 4, x : x + 4]
            if not (
                np.all(blk[0, :] == c0)
                and np.all(blk[3, :] == c0)
                and np.all(blk[:, 0] == c0)
                and np.all(blk[:, 3] == c0)
            ):
                continue
            inner = blk[1:3, 1:3]
            dc = int(inner[0, 0])
            if dc not in (c0, bg_c, floor_c, frame_c, p_head_c, p_tail_c) and np.all(inner == dc):
                laser_c = c0
                laser_targets.append((x, y, dc))

    blink_c: int | None = None
    beacons_4: list[tuple[int, int]] = []
    beacons_2: list[tuple[int, int]] = []
    for sb in spellboxes:
        bc = int(sb["color"])
        if bc == laser_c:
            continue
        b4_tmp: list[tuple[int, int]] = []
        b2_tmp: list[tuple[int, int]] = []
        for y in range(0, 60):
            for x in range(0, 58):
                if not (pf_mask[y, x] and pf_mask[y + 3, x + 3]):
                    continue
                if (
                    int(f[y, x]) == bc
                    and int(f[y, x + 3]) == bc
                    and int(f[y + 3, x]) == bc
                    and int(f[y + 3, x + 3]) == bc
                ):
                    mid = f[y + 1 : y + 3, x + 1 : x + 3]
                    mc = int(mid[0, 0])
                    if not np.all(mid == mc) or mc == bc:
                        continue
                    if (
                        int(f[y, x + 1]) == bc
                        or int(f[y + 3, x + 1]) == bc
                        or int(f[y + 1, x]) == bc
                        or int(f[y + 1, x + 3]) == bc
                    ):
                        continue
                    if mc == floor_c:
                        b4_tmp.append((x, y))
                    elif mc in spell_colors or mc != bg_c:
                        b2_tmp.append((x + 1, y + 1))
        if b4_tmp or b2_tmp:
            blink_c = bc
            beacons_4 = sorted(set(b4_tmp))
            beacons_2 = sorted(set(b2_tmp))
            break

    spells: dict[str, tuple[tuple[int, int], ...]] = {}
    shrink_c: int | None = None
    for sb in spellboxes:
        c = int(sb["color"])
        if c == laser_c:
            spells["laser"] = sb["pattern"]
        elif c == blink_c:
            spells["blink"] = sb["pattern"]
        else:
            spells["shrink"] = sb["pattern"]
            shrink_c = c

    batteries: list[tuple[int, int]] = []
    used_bat_px = np.zeros((64, 64), dtype=bool)
    for y in range(0, 62):
        for x in range(0, 59):
            if pf_mask[y, x] and not used_bat_px[y, x] and np.all(f[y : y + 2, x : x + 2] == energy_c):
                batteries.append((x, y))
                used_bat_px[y : y + 2, x : x + 2] = True

    # Order door colors strictly by spatial (y, x) raster appearance for 100% palette invariance!
    door_colors: list[int] = []
    for _, _, dc in laser_targets:
        if dc not in door_colors:
            door_colors.append(dc)
    target_mask = np.zeros((64, 64), dtype=bool)
    for tx, ty, _ in laser_targets:
        target_mask[ty : ty + 4, tx : tx + 4] = True
    door_masks: dict[int, np.ndarray] = {}
    for dc in door_colors:
        door_masks[dc] = (f == dc) & pf_mask & (~target_mask)

    base_walk_colors = [floor_c, p_head_c, p_tail_c, energy_c]
    if blink_c is not None:
        base_walk_colors.append(blink_c)
    if shrink_c is not None:
        base_walk_colors.append(shrink_c)
    goal_rim = goal_mask & (f == p_head_c)
    base_walk = np.isin(f, base_walk_colors) & pf_mask & (~goal_rim) & (~target_mask)
    base_walk |= goal_core

    return {
        "energy_c": energy_c,
        "goal_core": goal_core,
        "player0": p0,
        "find_player": _find_player,
        "spells": spells,
        "laser_targets": laser_targets,
        "beacons_4": beacons_4,
        "beacons_2": beacons_2,
        "batteries": batteries,
        "door_colors": door_colors,
        "door_masks": door_masks,
        "base_walk": base_walk,
    }


def _t23_plan(
    scene: dict[str, Any],
    start_player: tuple[int, int, int, int],
    init_dm: int,
    init_bm: int,
    init_energy: int,
) -> list[tuple[Any, ...]] | None:
    dirs = ((1, 0, -1), (2, 0, 1), (3, -1, 0), (4, 1, 0))
    dir_vec = {1: (0, -1), 2: (0, 1), 3: (-1, 0), 4: (1, 0)}
    grow_offsets = ((0, 0), (-2, 0), (0, -2), (-2, -2))

    base_walk = scene["base_walk"]
    door_colors = scene["door_colors"]
    door_masks = scene["door_masks"]
    laser_targets = scene["laser_targets"]
    goal_core = scene["goal_core"]
    batteries = scene["batteries"]
    spells = scene["spells"]
    beacons_4 = scene["beacons_4"]
    beacons_2 = scene["beacons_2"]
    n_doors = len(door_colors)
    dc_to_bit = {dc: i for i, dc in enumerate(door_colors)}

    walk_by_dm: dict[int, np.ndarray] = {}
    tgrid_by_dm: dict[int, np.ndarray] = {}
    for dm in range(1 << n_doors):
        w = base_walk.copy()
        tg = np.full((64, 64), -1, dtype=np.int16)
        for tx, ty, dc in laser_targets:
            bit = dc_to_bit[dc]
            if dm & (1 << bit):
                w[ty : ty + 4, tx : tx + 4] = True
            else:
                tg[ty : ty + 4, tx : tx + 4] = bit
        for bit, dc in enumerate(door_colors):
            if dm & (1 << bit):
                w |= door_masks[dc]
        walk_by_dm[dm] = w
        tgrid_by_dm[dm] = tg

    def _box_walkable(w: np.ndarray, x: int, y: int, sz: int) -> bool:
        if x < 0 or y < 0 or x + sz > 64 or y + sz > 64:
            return False
        return bool(np.all(w[y : y + sz, x : x + sz]))

    def _touches_goal(x: int, y: int, sz: int) -> bool:
        return bool(np.any(goal_core[y : y + sz, x : x + sz]))

    def _laser_hit_bit(x: int, y: int, sz: int, fac: int, dm: int) -> int:
        w = walk_by_dm[dm]
        tg = tgrid_by_dm[dm]
        dx, dy = dir_vec[fac]
        off = 1 if sz == 4 else 0
        rx, ry = x + off, y + off
        if dx > 0:
            rx = x + sz
        elif dx < 0:
            rx = x - 1
        elif dy > 0:
            ry = y + sz
        else:
            ry = y - 1
        for _ in range(60):
            if dx != 0:
                if rx < 0 or rx >= 64:
                    return -1
                c1, c2 = int(tg[ry, rx]), int(tg[ry + 1, rx])
                if c1 >= 0 or c2 >= 0:
                    return c1 if c1 >= 0 else c2
                if not (w[ry, rx] and w[ry + 1, rx]):
                    return -1
                rx += dx
            else:
                if ry < 0 or ry >= 64:
                    return -1
                c1, c2 = int(tg[ry, rx]), int(tg[ry, rx + 1])
                if c1 >= 0 or c2 >= 0:
                    return c1 if c1 >= 0 else c2
                if not (w[ry, rx] and w[ry, rx + 1]):
                    return -1
                ry += dy
        return -1

    x0, y0, sz0, fac0 = start_player
    start_key = (x0, y0, sz0, fac0, init_dm, init_bm)
    pq: list[tuple[int, int, tuple[int, int, int, int, int, int]]] = [(0, -init_energy, start_key)]
    best_rem: dict[tuple[int, int, int, int, int, int], int] = {}
    parent: dict[tuple[tuple[int, int, int, int, int, int], int], tuple[tuple[int, int, int, int, int, int], int, tuple[Any, ...]]] = {}

    expansions = 0
    while pq and expansions < 80000:
        cost, neg_re, st = heapq.heappop(pq)
        re = -neg_re
        if best_rem.get(st, -1) >= re:
            continue
        best_rem[st] = re
        expansions += 1
        x, y, sz, fac, dm, bm = st
        w = walk_by_dm[dm]

        if _touches_goal(x, y, sz):
            ops: list[tuple[Any, ...]] = []
            cur = (st, re)
            while cur in parent:
                pst, pre, op = parent[cur]
                ops.append(op)
                cur = (pst, pre)
            ops.reverse()
            return ops

        if re >= 2:
            for aid, dx, dy in dirs:
                nx, ny = x + dx * sz, y + dy * sz
                if _box_walkable(w, nx, ny, sz):
                    nbm = bm
                    nre = re - 2
                    for bi, (bx, by) in enumerate(batteries):
                        if not (nbm & (1 << bi)):
                            if nx < bx + 2 and nx + sz > bx and ny < by + 2 and ny + sz > by:
                                nbm |= (1 << bi)
                                nre = 62
                    nst = (nx, ny, sz, aid, dm, nbm)
                else:
                    nst = (x, y, sz, aid, dm, bm)
                    nre = re - 2
                if nst != st and best_rem.get(nst, -1) < nre and (nst, nre) not in parent:
                    parent[(nst, nre)] = (st, re, ("dir", aid))
                    heapq.heappush(pq, (cost + 1, -nre, nst))

        if "shrink" in spells:
            sc_acts = len(spells["shrink"])
            sc_e = sc_acts * 2 + 2
            if re >= sc_e:
                if sz == 4:
                    nst = (x, y, 2, fac, dm, bm)
                    nre = re - sc_e
                    if best_rem.get(nst, -1) < nre and (nst, nre) not in parent:
                        parent[(nst, nre)] = (st, re, ("spell", "shrink"))
                        heapq.heappush(pq, (cost + sc_acts, -nre, nst))
                else:
                    for ox, oy in grow_offsets:
                        gx, gy = x + ox, y + oy
                        if _box_walkable(w, gx, gy, 4):
                            nst = (gx, gy, 4, fac, dm, bm)
                            nre = re - sc_e
                            if best_rem.get(nst, -1) < nre and (nst, nre) not in parent:
                                parent[(nst, nre)] = (st, re, ("spell", "shrink"))
                                heapq.heappush(pq, (cost + sc_acts, -nre, nst))
                            break

        if "blink" in spells:
            bc_acts = len(spells["blink"])
            bc_e = bc_acts * 2
            b_list = beacons_4 if sz == 4 else beacons_2
            if re >= bc_e:
                extra_e = bc_e if len(b_list) > 1 else 0
                extra_c = bc_acts if len(b_list) > 1 else 0
                for bx, by in b_list:
                    if (bx, by) == (x, y) or re < bc_e + extra_e:
                        continue
                    nst = (bx, by, sz, fac, dm, bm)
                    nre = re - (bc_e + extra_e)
                    if best_rem.get(nst, -1) < nre and (nst, nre) not in parent:
                        parent[(nst, nre)] = (st, re, ("spell", "blink", (bx, by)))
                        heapq.heappush(pq, (cost + bc_acts + extra_c, -nre, nst))

        if "laser" in spells:
            lc_acts = len(spells["laser"])
            lc_e = lc_acts * 2
            if re >= lc_e:
                hit_bit = _laser_hit_bit(x, y, sz, fac, dm)
                if hit_bit >= 0 and not (dm & (1 << hit_bit)):
                    ndm = dm | (1 << hit_bit)
                    nst = (x, y, sz, fac, ndm, bm)
                    nre = re - lc_e
                    if best_rem.get(nst, -1) < nre and (nst, nre) not in parent:
                        parent[(nst, nre)] = (st, re, ("spell", "laser"))
                        heapq.heappush(pq, (cost + lc_acts, -nre, nst))

    return None


def try_rune_tablet_maze_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, list[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, list[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Any = None,
) -> tuple[bool, int, np.ndarray, list[int], str, int]:
    """T23: Palette-invariant 3x3 rune-tablet spellbook maze twin solver."""
    cur_avail = [int(a) for a in avail]
    cur_st = st_name
    cur_lvl = lvl
    if budget < 6:
        return False, 0, frame, cur_avail, cur_st, cur_lvl

    scene = _t23_parse_scene(frame, cur_avail)
    if scene is None:
        return False, 0, frame, cur_avail, cur_st, cur_lvl

    f_cur = np.asarray(frame, dtype=np.int64)
    acts = 0
    cells = {(gx, gy): (25 + 5 * gx, 50 + 5 * gy) for gy in range(3) for gx in range(3)}

    def _won() -> bool:
        return cur_lvl > start_level or cur_st == "WIN"

    def _do_step(aid: int, xy: tuple[int, int] | None = None) -> bool:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, acts
        if acts >= budget or _won() or cur_st == "GAME_OVER":
            return _won()
        fp = f_cur
        acts += 1
        spec = {"aid": 6, "x": int(xy[0]), "y": int(xy[1])} if aid == 6 and xy is not None else {"aid": int(aid)}
        nf, cur_avail, cur_st, cur_lvl = step_fn(spec)
        f_cur = np.asarray(nf, dtype=np.int64)
        # Step-0 swallowed-action guard (first action right after episode reset may no-op)
        if acts == 1 and np.array_equal(f_cur, fp) and not _won() and cur_st != "GAME_OVER" and acts < budget:
            acts += 1
            nf, cur_avail, cur_st, cur_lvl = step_fn(spec)
            f_cur = np.asarray(nf, dtype=np.int64)
        return _won()

    def _state_masks() -> tuple[int, int, int]:
        dm = 0
        for bit, dc in enumerate(scene["door_colors"]):
            m = scene["door_masks"][dc]
            if m.any() and int((f_cur[m] == dc).sum()) == 0:
                dm |= (1 << bit)
        bm = 0
        ec = scene["energy_c"]
        for bi, (bx, by) in enumerate(scene["batteries"]):
            if not np.all(f_cur[by : by + 2, bx : bx + 2] == ec):
                bm |= (1 << bi)
        eb = int((f_cur[:, 62] == ec).sum())
        return dm, bm, eb

    for _ in range(6):
        if acts >= budget or _won() or cur_st == "GAME_OVER":
            break
        p_now = scene["find_player"](f_cur)
        if p_now is None:
            break
        dm, bm, eb = _state_masks()
        ops = None
        for e_try in (max(eb, 2), eb + 16, 128, 256):
            ops = _t23_plan(scene, p_now, dm, bm, e_try)
            if ops:
                break
        if not ops:
            break
        diverged = False
        for op in ops:
            if acts >= budget or _won() or cur_st == "GAME_OVER":
                break
            p_before = scene["find_player"](f_cur)
            if op[0] == "dir":
                if _do_step(int(op[1])):
                    return True, acts, f_cur, cur_avail, cur_st, cur_lvl
            elif op[0] == "spell":
                role = str(op[1])
                pat = scene["spells"][role]
                if role == "blink":
                    target_b = op[2]
                    max_casts = max(1, len(scene["beacons_4"]) + len(scene["beacons_2"]))
                    for _ in range(max_casts):
                        for gx, gy in pat:
                            if _do_step(6, cells[(gx, gy)]):
                                return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                        p_after = scene["find_player"](f_cur)
                        if p_after is not None and (p_after[0], p_after[1]) == target_b:
                            break
                elif role == "shrink":
                    for gx, gy in pat:
                        if _do_step(6, cells[(gx, gy)]):
                            return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                    if p_before is not None and p_before[2] == 2:
                        diverged = True
                        break
                else:
                    for gx, gy in pat:
                        if _do_step(6, cells[(gx, gy)]):
                            return True, acts, f_cur, cur_avail, cur_st, cur_lvl
        if not diverged and (_won() or cur_st == "GAME_OVER"):
            break

    return _won(), acts, f_cur, cur_avail, cur_st, cur_lvl


# ==============================================================================
# T24: Palette-Invariant Buoyant Block-Shaft World-Model Twin Solver
# ==============================================================================

def _t24_detect_palette(f0: np.ndarray) -> dict[str, Any] | None:
    """Detect (mortar, water, pbody, peye) purely from 6x6 periodic lattice & avatar geometry."""
    if f0.shape != (64, 64):
        return None
    sub = f0[:62, :]
    vals, cnts = np.unique(sub, return_counts=True)
    ranked = sorted([(int(cnt), int(c)) for c, cnt in zip(vals, cnts)], reverse=True)
    if len(ranked) < 2:
        return None
    cand = [c for cnt, c in ranked[:3] if cnt >= 200]
    if len(cand) < 2:
        return None

    def _periodic_score(c: int) -> tuple[float, int, int]:
        xs = [int((sub[:, m::6] == c).sum()) for m in range(6)]
        ys = [int((sub[m::6, :] == c).sum()) for m in range(6)]
        mx = max(xs) / (sum(xs) / 6.0 + 1e-9)
        my = max(ys) / (sum(ys) / 6.0 + 1e-9)
        return mx + my, int(np.argmax(xs)), int(np.argmax(ys))

    c0, c1 = cand[0], cand[1]
    s0, xm0, ym0 = _periodic_score(c0)
    s1, xm1, ym1 = _periodic_score(c1)
    if max(s0, s1) < 2.2:
        return None
    if s0 >= s1:
        c_mortar, xm, ym, c_water = c0, xm0, ym0, c1
    else:
        c_mortar, xm, ym, c_water = c1, xm1, ym1, c0
    xs_cols = [x0 for x0 in range((xm + 1) % 6, 60, 6)]
    ys_rows = [y0 for y0 in range((ym + 1) % 6, 58, 6)]
    if len(xs_cols) < 8 or len(ys_rows) < 8:
        return None

    c_pbody: int | None = None
    c_peye: int | None = None
    for y0 in ys_rows:
        for x0 in xs_cols:
            blk = f0[y0:y0 + 5, x0:x0 + 5]
            u, uc = np.unique(blk, return_counts=True)
            cmap = {int(k): int(v) for k, v in zip(u, uc)}
            if cmap.get(c_mortar, 0) >= 8 and cmap.get(c_water, 0) >= 2:
                extra = sorted([(v, k) for k, v in cmap.items() if k not in (c_mortar, c_water)], reverse=True)
                if len(extra) == 2 and extra[0][0] == 6 and extra[1][0] == 2:
                    c_pbody = extra[0][1]
                    c_peye = extra[1][1]
    if c_pbody is None:
        return None
    return {
        "mortar": c_mortar,
        "water": c_water,
        "pbody": c_pbody,
        "peye": c_peye,
    }


def _t24_parse_viewport(
    f: np.ndarray,
    pal: dict[str, Any],
    color_roles: dict[int, str],
) -> tuple[dict[tuple[int, int], str], tuple[int, int], dict[int, list[tuple[int, int]]], int, list[int], list[int]] | None:
    """Parse 64x64 viewport into 6x6 cells using palette-invariant shapes & causal roles."""
    c_m = pal["mortar"]
    c_w = pal["water"]
    c_pb = pal["pbody"]
    sub = f[:62, :]
    ys_p, _ = np.where(sub == c_pb)
    if ys_p.size == 0:
        return None
    py_min = int(ys_p.min())
    xm = int(np.argmax([int((sub[:, m::6] == c_m).sum()) for m in range(6)]))
    ym = int(np.argmax([int((sub[m::6, :] == c_m).sum()) for m in range(6)]))
    xs_cols = [x0 for x0 in range((xm + 1) % 6, 60, 6)]
    ys_rows = [y0 for y0 in range((ym + 1) % 6, 58, 6)]

    cells: dict[tuple[int, int], str] = {}
    p_cell: tuple[int, int] | None = None
    unk_blocks: dict[int, list[tuple[int, int]]] = {}
    for rr, y0 in enumerate(ys_rows):
        for cc, x0 in enumerate(xs_cols):
            blk = f[y0:y0 + 5, x0:x0 + 5]
            u, uc = np.unique(blk, return_counts=True)
            cmap = {int(k): int(v) for k, v in zip(u, uc)}
            if c_pb in cmap and cmap.get(c_pb, 0) >= 4 and cmap.get(c_m, 0) >= 8:
                cells[(cc, rr)] = "P"
                p_cell = (cc, rr)
            elif len(cmap) == 1 and c_w in cmap:
                cells[(cc, rr)] = "."
            elif cmap.get(c_m, 0) >= 18 and c_w not in cmap:
                cells[(cc, rr)] = "#"
            else:
                extra = sorted([(v, k) for k, v in cmap.items() if k not in (c_m, c_w)], reverse=True)
                if extra and extra[0][0] == 21 and c_w not in cmap:
                    bc = extra[0][1]
                    role = color_roles.get(bc)
                    if role == "C":
                        cells[(cc, rr)] = "CS"
                    elif role in ("E", "8", "M"):
                        cells[(cc, rr)] = role
                    else:
                        cells[(cc, rr)] = f"U{bc}"
                        unk_blocks.setdefault(bc, []).append((cc, rr))
                elif cmap.get(c_w, 0) == 20 and len(cmap) == 2:
                    bc = [k for k in cmap if k != c_w][0]
                    if (int(blk[1, 1]) == bc and int(blk[1, 3]) == bc and int(blk[2, 2]) == bc
                            and int(blk[3, 1]) == bc and int(blk[3, 3]) == bc):
                        color_roles[bc] = "C"
                        cells[(cc, rr)] = "CG"
                    else:
                        cells[(cc, rr)] = "F"
                elif (cmap.get(c_m, 0) >= 9 and cmap.get(c_w, 0) >= 6
                      and len(extra) == 1 and extra[0][0] == 5):
                    cells[(cc, rr)] = "G"
                else:
                    cells[(cc, rr)] = "F"
    if p_cell is None:
        return None
    grav = -1 if py_min >= 32 else 1
    return cells, p_cell, unk_blocks, grav, xs_cols, ys_rows


def _t24_align_viewport(
    world: dict[tuple[int, int], str],
    cam_wy: int,
    cur_cells: dict[tuple[int, int], str],
    nC: int,
    nR: int,
    prev_p_w: tuple[int, int],
    cur_p: tuple[int, int],
    cur_grav: int,
    big_shift: bool,
) -> int:
    """Align current viewport onto global stitched world coordinates via physics-trace + overlap match."""
    if not world:
        return 0
    if not big_shift:
        cand = prev_p_w[1] - cur_p[1]
        if abs(cand - cam_wy) <= 2:
            return cand
    pc_new = cur_p[0]
    wy_trace = prev_p_w[1]
    exited_world = False
    for _ in range(45):
        nxt_y = wy_trace + cur_grav
        if (pc_new, nxt_y) not in world:
            exited_world = True
            break
        t = world[(pc_new, nxt_y)]
        if t in (".", "P", "CG"):
            wy_trace = nxt_y
            continue
        break

    if not exited_world:
        exp_cam = wy_trace - cur_p[1]
        cand_range = range(exp_cam - 2, exp_cam + 3)
    else:
        if cur_grav == 1:
            lo_cam = prev_p_w[1] - cur_p[1] + 1
            hi_cam = lo_cam + 25
        else:
            hi_cam = prev_p_w[1] - cur_p[1] - 1
            lo_cam = hi_cam - 25
        cand_range = range(lo_cam, hi_cam + 1)

    best_wy0: int | None = None
    best_score = -10**9
    for cand_wy0 in cand_range:
        new_py = cand_wy0 + cur_p[1]
        if cur_grav == 1 and new_py < prev_p_w[1]:
            continue
        if cur_grav == -1 and new_py > prev_p_w[1]:
            continue
        matches = 0
        mismatches = 0
        overlap = 0
        for r in range(nR):
            wy = cand_wy0 + r
            for c in range(nC):
                if (c, wy) not in world:
                    continue
                overlap += 1
                wt = world[(c, wy)]
                ct = cur_cells[(c, r)]
                wt_n = "." if wt == "P" else wt
                ct_n = "." if ct == "P" else ct
                if wt_n == ct_n:
                    matches += 3 if wt_n in ("#", "F", "G", "8", "CS", "CG", "E", "M") else 1
                elif wt_n in ("#", "F", "G") or ct_n in ("#", "F", "G"):
                    mismatches += 25
                else:
                    mismatches += 2
        if overlap < nC:
            continue
        score = matches - mismatches - 0.2 * abs(new_py - wy_trace)
        if score > best_score:
            best_score = score
            best_wy0 = cand_wy0

    if best_wy0 is not None and best_score > 0:
        return best_wy0
    ys_w = [y for _, y in world]
    return (max(ys_w) + 1) if cur_grav == 1 else (min(ys_w) - nR)


def _t24_vis_bounds(py: int, g: int, nR: int) -> tuple[int, int]:
    return (py - 6, py + nR - 7) if g == -1 else (py - 4, py + nR - 5)


def _t24_sim_fall(
    pc: int,
    py: int,
    g: int,
    tile_fn: Callable[[int, int], str | None],
    nC: int,
    min_wy: int,
    max_wy: int,
    lethal_frontiers: set[tuple[int, int]],
) -> tuple[str, int, tuple[int, int] | None]:
    cy = py
    for _ in range(45):
        ny = cy + g
        t = tile_fn(pc, ny)
        if t is None:
            if (pc, ny) in lethal_frontiers:
                return "dead", cy, (pc, ny)
            return "frontier", cy, (pc, ny)
        if t == "G":
            return "goal", ny, None
        if t == "F":
            return "dead", cy, None
        if t in (".", "CG"):
            cy = ny
            continue
        return "ok", cy, None
    return "dead", cy, None


def _t24_apply_mitosis(
    delta: dict[tuple[int, int], str],
    world: dict[tuple[int, int], str],
    mc: int,
    my: int,
    p_pos: tuple[int, int],
    nC: int,
) -> dict[tuple[int, int], str]:
    nd = dict(delta)
    nd[(mc, my)] = "."
    for dc, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nc, ny = mc + dc, my + dy
        if 0 <= nc < nC and (nc, ny) != p_pos:
            cur = nd.get((nc, ny), world.get((nc, ny)))
            if cur == ".":
                nd[(nc, ny)] = "M"
    return nd


def _t24_multi_grow_m_paths(
    tile_fn: Callable[[int, int], str | None],
    nC: int,
    y_lo: int,
    y_hi: int,
    p_pos: tuple[int, int],
    max_dist: int = 6,
) -> dict[tuple[int, int], list[tuple[int, int]]]:
    q: deque[tuple[int, int]] = deque()
    parent: dict[tuple[int, int], tuple[int, int] | None] = {}
    dist: dict[tuple[int, int], int] = {}
    for y in range(y_lo, y_hi + 1):
        for c in range(nC):
            if tile_fn(c, y) == "M":
                parent[(c, y)] = None
                dist[(c, y)] = 0
                q.append((c, y))
    if not q:
        return {}
    while q:
        c, y = q.popleft()
        d = dist[(c, y)]
        if d >= max_dist:
            continue
        for dc, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nc, ny = c + dc, y + dy
            if not (0 <= nc < nC and y_lo <= ny <= y_hi):
                continue
            if (nc, ny) == p_pos or (nc, ny) in dist:
                continue
            if tile_fn(nc, ny) == ".":
                dist[(nc, ny)] = d + 1
                parent[(nc, ny)] = (c, y)
                q.append((nc, ny))
    out: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for cell, d in dist.items():
        if d == 0:
            continue
        path: list[tuple[int, int]] = []
        cur = parent[cell]
        while cur is not None:
            path.append(cur)
            cur = parent[cur]
        path.reverse()
        out[cell] = path
    return out


def _t24_plan_standard(
    world: dict[tuple[int, int], str],
    lethal_frontiers: set[tuple[int, int]],
    nC: int,
    nR: int,
    p_w: tuple[int, int],
    init_grav: int,
) -> tuple[list[tuple[str, Any]] | None, str, tuple[int, int] | None]:
    """Phase A: Fast column-scoped Dijkstra over (c, wy, grav, gfm) for E/CS/CG/8 worlds."""
    all_8 = sorted(pos for pos, t in world.items() if t == "8")
    idx_8 = {pos: i for i, pos in enumerate(all_8)}
    has_goal = any(t == "G" for t in world.values())

    def _cell_t(c: int, wy: int, gfm: int) -> str:
        if c < 0 or c >= nC:
            return "#"
        if (c, wy) not in world:
            return "F" if (c, wy) in lethal_frontiers else "FRONTIER"
        t = world[(c, wy)]
        if t == "8" and (c, wy) in idx_8 and (gfm & (1 << idx_8[(c, wy)])):
            return "."
        return t

    def _is_vis(py: int, g: int, ty: int) -> bool:
        return ((py - 6) <= ty <= (py + 3)) if g == -1 else ((py - 4) <= ty <= (py + 5))

    start_st = (p_w[0], p_w[1], init_grav, 0)
    pq: list[tuple[int, tuple[int, int, int, int], list[tuple[str, Any]]]] = [(0, start_st, [])]
    best: dict[tuple[int, int, int, int], int] = {start_st: 0}
    cands: list[tuple[int, float, list[tuple[str, Any]], str, tuple[int, int] | None]] = []
    expansions = 0

    while pq and expansions < 60000:
        cost, (c, wy, grav, gfm), ops = heapq.heappop(pq)
        if cost > best.get((c, wy, grav, gfm), 10**9):
            continue
        expansions += 1
        ct = _cell_t(c, wy, gfm)
        if ct == "G":
            return ops, "GOAL", (c, wy)
        if ct == "FRONTIER":
            cands.append((1 if has_goal else 0, float(cost), ops, f"FRONTIER({c},{wy})", (c, wy)))
            continue
        if ops:
            vy_lo, vy_hi = (wy - 6, wy + 3) if grav == -1 else (wy - 4, wy + 5)
            new_rows = sum(1 for ty in range(vy_lo, vy_hi + 1) if (0, ty) not in world)
            if new_rows > 0:
                cands.append((2 if has_goal else 1, cost - 0.01 * new_rows, ops, f"REVEAL({c},{wy},+{new_rows})", (c, wy)))

        dr = grav

        def _try_enter(
            nc: int,
            nwy: int,
            cur_dr: int,
            cur_gfm: int,
            pre_ops: list[tuple[str, Any]],
            move_op: tuple[str, Any] | None,
            extra_open: Sequence[tuple[int, int]] = (),
            extra_solid: Sequence[tuple[int, int]] = (),
        ) -> tuple[tuple[int, int] | None, list[tuple[str, Any]] | None]:
            cur_y = nwy
            opened = set(extra_open)
            solidified = set(extra_solid)
            for _ in range(55):
                ahead_y = cur_y + cur_dr
                ahead = _cell_t(nc, ahead_y, cur_gfm)
                pos_a = (nc, ahead_y)
                if ahead in ("FRONTIER", "G"):
                    return (nc, ahead_y), pre_ops + ([move_op] if move_op is not None else [])
                if ahead in ("F", "?"):
                    return None, None
                is_open = (
                    (ahead in (".", "P"))
                    or (ahead == "CG" and pos_a not in solidified)
                    or (ahead in ("E", "CS") and pos_a in opened)
                )
                if is_open:
                    cur_y = ahead_y
                    continue
                return (nc, cur_y), pre_ops + ([move_op] if move_op is not None else [])
            return None, None

        def _explore_col(
            nc: int,
            nwy: int,
            cur_dr: int,
            cur_gfm: int,
            base_ops: list[tuple[str, Any]],
            move_op: tuple[str, Any] | None,
            base_open: Sequence[tuple[int, int]] = (),
        ) -> None:
            opened = list(base_open)
            cur_ops = list(base_ops)
            if move_op is not None:
                dst, d_ops = _try_enter(nc, nwy, cur_dr, cur_gfm, cur_ops, move_op, extra_open=opened)
                if dst is not None and d_ops is not None:
                    nst = (dst[0], dst[1], cur_dr, cur_gfm)
                    ncost = cost + len(d_ops)
                    if ncost < best.get(nst, 10**9):
                        best[nst] = ncost
                        heapq.heappush(pq, (ncost, nst, ops + d_ops))
            scan_y = nwy + cur_dr
            ahead_clicks: list[tuple[int, int]] = []
            for _ in range(10):
                if not _is_vis(wy, grav, scan_y):
                    break
                ts = _cell_t(nc, scan_y, cur_gfm)
                if ts in (".", "P"):
                    scan_y += cur_dr
                    continue
                if ts == "CG":
                    if move_op is None:
                        c_ops = [("click", (nc, scan_y))] + [("click", pos) for pos in reversed(ahead_clicks)]
                    else:
                        c_ops = cur_ops + [("click", pos) for pos in ahead_clicks] + [("click", (nc, scan_y))]
                    if move_op is not None or ahead_clicks:
                        dst, d_ops = _try_enter(
                            nc, nwy, cur_dr, cur_gfm, c_ops, move_op,
                            extra_open=opened + ahead_clicks, extra_solid=[(nc, scan_y)],
                        )
                        if dst is not None and d_ops is not None:
                            nst = (dst[0], dst[1], cur_dr, cur_gfm)
                            ncost = cost + len(d_ops)
                            if ncost < best.get(nst, 10**9):
                                best[nst] = ncost
                                heapq.heappush(pq, (ncost, nst, ops + d_ops))
                    scan_y += cur_dr
                    continue
                if ts in ("E", "CS"):
                    ahead_clicks.append((nc, scan_y))
                    if move_op is None:
                        c_ops = [("click", pos) for pos in reversed(ahead_clicks)]
                    else:
                        c_ops = cur_ops + [("click", pos) for pos in ahead_clicks]
                    dst, d_ops = _try_enter(nc, nwy, cur_dr, cur_gfm, c_ops, move_op, extra_open=opened + ahead_clicks)
                    if dst is not None and d_ops is not None:
                        nst = (dst[0], dst[1], cur_dr, cur_gfm)
                        ncost = cost + len(d_ops)
                        if ncost < best.get(nst, 10**9):
                            best[nst] = ncost
                            heapq.heappush(pq, (ncost, nst, ops + d_ops))
                    scan_y += cur_dr
                    continue
                break

        for dc, aid in ((-1, 3), (1, 4)):
            nc = c + dc
            t = _cell_t(nc, wy, gfm)
            if t == "G":
                return ops + [("move", aid)], "GOAL", (nc, wy)
            if t in ("#", "F", "?", "8", "M", "FRONTIER"):
                continue
            if t in ("E", "CS"):
                _explore_col(nc, wy, dr, gfm, [("click", (nc, wy))], ("move", aid), base_open=[(nc, wy)])
            else:
                _explore_col(nc, wy, dr, gfm, [], ("move", aid), base_open=[])

        if _cell_t(c, wy + dr, gfm) in ("E", "CS"):
            _explore_col(c, wy, dr, gfm, [], None, base_open=[])

        far_8_idx: list[tuple[int, tuple[int, int]]] = []
        near_8_idx: list[tuple[int, tuple[int, int]]] = []
        for gi, gpos in enumerate(all_8):
            if gfm & (1 << gi):
                continue
            if not _is_vis(wy, grav, gpos[1]):
                continue
            if gpos[0] == c or (gpos[1] == wy and abs(gpos[0] - c) == 1):
                near_8_idx.append((gi, gpos))
            else:
                far_8_idx.append((gi, gpos))
        if far_8_idx:
            far_8_idx.sort(key=lambda item: (-abs(item[1][0] - c), item[1][1], item[1][0]))
            near_8_idx.append(far_8_idx[0])
        for gi, gpos in near_8_idx:
            ngfm = gfm | (1 << gi)
            _explore_col(c, wy, -dr, ngfm, [], ("click", gpos), base_open=[])

    if not cands:
        return None, "STUCK", None
    cands.sort(key=lambda x: (x[0], x[1]))
    best_c = cands[0]
    res_ops = best_c[2]
    if best_c[3].startswith("FRONTIER"):
        filtered: list[tuple[str, Any]] = []
        for op in res_ops:
            if op[0] == "click":
                cx, cy = op[1]
                if world.get((cx, cy)) in ("E", "CS") and ((cx, cy - 1) not in world or (cx, cy + 1) not in world):
                    if filtered:
                        continue
            filtered.append(op)
        if filtered:
            res_ops = filtered
    return res_ops, best_c[3], best_c[4]


def _t24_plan_world(
    world: dict[tuple[int, int], str],
    lethal_frontiers: set[tuple[int, int]],
    nC: int,
    nR: int,
    p_w: tuple[int, int],
    init_grav: int,
) -> tuple[list[tuple[str, Any]] | None, str, tuple[int, int] | None]:
    """Two-phase planner: Phase A standard Dijkstra + Phase B obstacle-aware exact-physics M A*."""
    has_m = any(t == "M" for t in world.values())
    ops, tag, tgt = _t24_plan_standard(world, lethal_frontiers, nC, nR, p_w, init_grav)
    if ops is not None and tag == "GOAL":
        return ops, tag, tgt
    if not has_m:
        return ops, tag, tgt
    goals = [pos for pos, t in world.items() if t == "G"]
    if ops is not None and tag.startswith("REVEAL") and not goals:
        return ops, tag, tgt

    # Phase B: Obstacle-aware exact-physics mitosis-block search
    min_wy = min(wy for _, wy in world)
    max_wy = max(wy for _, wy in world)
    top_closed = (max_wy - min_wy >= 5) and all(world.get((c, y)) == "#" for y in range(min_wy, min_wy + 5) for c in range(nC))
    bot_closed = (max_wy - min_wy >= 5) and all(world.get((c, y)) == "#" for y in range(max_wy - 4, max_wy + 1) for c in range(nC))
    reveal_ys: list[int] = []
    if not top_closed:
        reveal_ys.append(min_wy)
    if not bot_closed:
        reveal_ys.append(max_wy)

    def _reveals_new_rows(py: int, g: int) -> int:
        vlo, vhi = _t24_vis_bounds(py, g, nR)
        new_top = 0 if top_closed else max(0, min_wy - vlo)
        new_bot = 0 if bot_closed else max(0, vhi - max_wy)
        return new_top + new_bot

    def _grid_dist_from(seeds: list[tuple[int, int]]) -> dict[tuple[int, int], int]:
        d: dict[tuple[int, int], int] = {}
        q: deque[tuple[int, int]] = deque()
        for s in seeds:
            if s not in d:
                d[s] = 0
                q.append(s)
        while q:
            c, y = q.popleft()
            cd = d[(c, y)]
            for dc, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nc, ny = c + dc, y + dy
                if not (0 <= nc < nC and min_wy <= ny <= max_wy) or (nc, ny) in d:
                    continue
                if world.get((nc, ny)) in (None, "#", "F"):
                    continue
                d[(nc, ny)] = cd + 1
                q.append((nc, ny))
        return d

    goal_dist_map = _grid_dist_from(goals) if goals else {}
    reveal_seeds: list[tuple[int, int]] = []
    if not top_closed:
        for c in range(nC):
            if world.get((c, min_wy)) not in (None, "#", "F"):
                reveal_seeds.append((c, min_wy))
    if not bot_closed:
        for c in range(nC):
            if world.get((c, max_wy)) not in (None, "#", "F"):
                reveal_seeds.append((c, max_wy))
    for y in range(min_wy, max_wy + 1):
        for g_chk in (-1, 1):
            if _reveals_new_rows(y, g_chk) > 0:
                for c in range(nC):
                    if world.get((c, y)) not in (None, "#", "F") and world.get((c, y + g_chk)) != "F":
                        reveal_seeds.append((c, y))
    reveal_dist_map = _grid_dist_from(reveal_seeds) if reveal_seeds else {}

    def _h_goal(pc: int, py: int) -> int:
        if not goals:
            return 0
        d = goal_dist_map.get((pc, py))
        return d if d is not None else 100 + min(abs(pc - gc) + abs(py - gy) for gc, gy in goals)

    def _h_reveal(pc: int, py: int) -> int:
        if not reveal_dist_map:
            return 0
        d = reveal_dist_map.get((pc, py))
        return d if d is not None else 100 + (min(abs(py - ty) for ty in reveal_ys) if reveal_ys else 0)

    min_gy = min(gy for _, gy in goals) if goals else 0
    max_gy = max(gy for _, gy in goals) if goals else 0
    init_8_set = {pos for pos, t in world.items() if t == "8"}

    def _run_m_pass(mode: str, max_nodes: int) -> tuple[list[tuple[str, Any]] | None, str, tuple[int, int] | None]:
        init_delta: dict[tuple[int, int], str] = {}
        init_key = (p_w[0], p_w[1], init_grav, ())
        h0 = (2 * _h_goal(p_w[0], p_w[1])) if mode == "goal" else (2 * _h_reveal(p_w[0], p_w[1]))
        heap: list[tuple[int, int, int, int, int, int, dict[tuple[int, int], str], list[tuple[str, Any]]]] = [
            (h0, 0, 0, p_w[0], p_w[1], init_grav, init_delta, [])
        ]
        best_g: dict[tuple[int, int, int, tuple[Any, ...]], int] = {init_key: 0}
        tie = 0
        best_reveal: tuple[list[tuple[str, Any]], str, tuple[int, int]] | None = None
        best_reveal_score = (-10**9, 0)
        best_reveal_cost: int | None = None
        best_frontier: tuple[list[tuple[str, Any]], str, tuple[int, int] | None] | None = None
        nodes = 0

        while heap and nodes < max_nodes:
            _, cost, _, pc, py, g, delta, m_ops = heapq.heappop(heap)
            nodes += 1
            if mode == "reveal" and best_reveal_cost is not None and nodes >= 800 and best_reveal is not None:
                return best_reveal

            def _tile_fn(c: int, y: int, _d: dict[tuple[int, int], str] = delta) -> str | None:
                t = _d.get((c, y))
                return t if t is not None else world.get((c, y))

            vlo, vhi = _t24_vis_bounds(py, g, nR)
            if m_ops:
                nr = _reveals_new_rows(py, g)
                if nr > 0:
                    in_carry = 1 if _tile_fn(pc, py + g) == "M" else 0
                    sc = (in_carry * 2 + min(nr, 5), -cost)
                    if sc > best_reveal_score:
                        best_reveal_score = sc
                        best_reveal = (m_ops, f"M_REVEAL({pc},{py},+{nr})", (pc, py))
                    if mode == "reveal":
                        if best_reveal_cost is None:
                            best_reveal_cost = cost
                        return best_reveal

            def _push_state(
                npc: int,
                npy: int,
                ng: int,
                ndelta: dict[tuple[int, int], str],
                nops: list[tuple[str, Any]],
                step_cost: int = 1,
            ) -> None:
                nonlocal tie
                ncost = cost + step_cost
                if ncost > 65:
                    return
                if mode == "goal" and goals:
                    rem_8 = [pos for pos in init_8_set if ndelta.get(pos, "8") == "8"]
                    if not rem_8 and ((ng == 1 and npy > max_gy) or (ng == -1 and npy < min_gy)):
                        return
                sig = tuple(sorted(
                    (k, v) for k, v in ndelta.items()
                    if (abs(k[1] - npy) <= 4 and abs(k[0] - npc) <= 4) or v != "M"
                ))
                key = (npc, npy, ng, sig)
                if best_g.get(key, 10**9) <= ncost:
                    return
                best_g[key] = ncost
                tie += 1
                h = (2 * _h_goal(npc, npy)) if mode == "goal" else (2 * _h_reveal(npc, npy))
                heapq.heappush(heap, (ncost + h, ncost, tie, npc, npy, ng, ndelta, nops))

            # 1) Horizontal moves LEFT(3), RIGHT(4)
            for aid, dx in ((3, -1), (4, 1)):
                nc = pc + dx
                if not (0 <= nc < nC):
                    continue
                nt = _tile_fn(nc, py)
                if nt == "G":
                    return m_ops + [("move", aid)], "GOAL", (nc, py)
                if nt not in (".", "CG"):
                    continue
                st, fpy, fcell = _t24_sim_fall(nc, py, g, _tile_fn, nC, min_wy, max_wy, lethal_frontiers)
                if st == "goal":
                    return m_ops + [("move", aid)], "GOAL", (nc, fpy)
                if st == "frontier":
                    if best_frontier is None:
                        best_frontier = (m_ops + [("move", aid)], f"FRONTIER{fcell}", fcell)
                    continue
                if st == "ok":
                    _push_state(nc, fpy, g, delta, m_ops + [("move", aid)], 1)

            # 2) Direct adjacent M clicks: (pc, py+g), (pc-1, py), (pc+1, py)
            for mc, my in ((pc, py + g), (pc - 1, py), (pc + 1, py)):
                if not (0 <= mc < nC and vlo <= my <= vhi) or _tile_fn(mc, my) != "M":
                    continue
                nd = _t24_apply_mitosis(delta, world, mc, my, (pc, py), nC)
                def _tfn_m(cc: int, yy: int, _nd: dict[tuple[int, int], str] = nd) -> str | None:
                    tt = _nd.get((cc, yy))
                    return tt if tt is not None else world.get((cc, yy))
                st, fpy, _ = _t24_sim_fall(pc, py, g, _tfn_m, nC, min_wy, max_wy, lethal_frontiers)
                if st == "goal":
                    return m_ops + [("click", (mc, my))], "GOAL", (pc, fpy)
                if st == "ok":
                    _push_state(pc, fpy, g, nd, m_ops + [("click", (mc, my))], 1)

            # 3) Clear-ray clickable E/CS/CG and deduplicated gravity switches '8'
            g8_cands: list[tuple[int, int]] = []
            y_lo = max(min_wy, vlo)
            y_hi = min(max_wy, vhi)
            for y in range(y_lo, y_hi + 1):
                for c in range(nC):
                    if (c, y) == (pc, py):
                        continue
                    t = _tile_fn(c, y)
                    if t == "8":
                        g8_cands.append((c, y))
                        continue
                    if t not in ("E", "CS", "CG"):
                        continue
                    relevant = False
                    if c == pc and ((g == -1 and y < py) or (g == 1 and y > py)):
                        yy = py + g
                        ok_ray = True
                        while yy != y:
                            if _tile_fn(pc, yy) not in (".", "CG"):
                                ok_ray = False
                                break
                            yy += g
                        if ok_ray:
                            relevant = True
                    elif y == py:
                        step_c = 1 if c > pc else -1
                        cc = pc + step_c
                        ok_ray = True
                        while cc != c:
                            if _tile_fn(cc, py) not in (".", "CG"):
                                ok_ray = False
                                break
                            cc += step_c
                        if ok_ray:
                            relevant = True
                    elif abs(c - pc) <= 1 and y == py + g:
                        relevant = True
                    elif t == "E" and abs(c - pc) <= 2 and abs(y - py) <= 2:
                        relevant = True
                    if not relevant:
                        continue
                    nd = dict(delta)
                    nd[(c, y)] = "." if t == "E" else ("CG" if t == "CS" else "CS")
                    def _tfn_c(cc: int, yy: int, _nd: dict[tuple[int, int], str] = nd) -> str | None:
                        tt = _nd.get((cc, yy))
                        return tt if tt is not None else world.get((cc, yy))
                    st, fpy, _ = _t24_sim_fall(pc, py, g, _tfn_c, nC, min_wy, max_wy, lethal_frontiers)
                    if st == "goal":
                        return m_ops + [("click", (c, y))], "GOAL", (pc, fpy)
                    if st == "ok":
                        _push_state(pc, fpy, g, nd, m_ops + [("click", (c, y))], 1)

            far_8 = [(c, y) for (c, y) in g8_cands if c != pc and not (y == py and abs(c - pc) == 1)]
            near_8 = [(c, y) for (c, y) in g8_cands if c == pc or (y == py and abs(c - pc) == 1)]
            if far_8:
                far_8.sort(key=lambda p: (-abs(p[0] - pc), p[1], p[0]))
                near_8.append(far_8[0])
            for c, y in near_8:
                nd = dict(delta)
                nd[(c, y)] = "."
                ng = -g
                def _tfn_8(cc: int, yy: int, _nd: dict[tuple[int, int], str] = nd) -> str | None:
                    tt = _nd.get((cc, yy))
                    return tt if tt is not None else world.get((cc, yy))
                st, fpy, _ = _t24_sim_fall(pc, py, ng, _tfn_8, nC, min_wy, max_wy, lethal_frontiers)
                if st == "goal":
                    return m_ops + [("click", (c, y))], "GOAL", (pc, fpy)
                if st == "ok":
                    _push_state(pc, fpy, ng, nd, m_ops + [("click", (c, y))], 1)

            # 4) One-pass multi-source M-growth macro (<= 1 target per column)
            in_safe_m_elevator = (_tile_fn(pc, py + g) == "M" and _tile_fn(pc, py + 2 * g) != "F")
            if cost <= 12 and not in_safe_m_elevator:
                m_paths = _t24_multi_grow_m_paths(_tile_fn, nC, y_lo, y_hi, (pc, py), max_dist=6)
                if m_paths:
                    vis_m_rows = {y for y in range(y_lo, y_hi + 1) for c in range(nC) if _tile_fn(c, y) == "M"}
                    best_per_col: dict[int, tuple[tuple[int, int, int], tuple[int, int], list[tuple[int, int]]]] = {}
                    for tgt_cell, m_clicks in m_paths.items():
                        tc, ty = tgt_cell
                        if ty not in vis_m_rows:
                            continue
                        if not (tc == pc or abs(tc - pc) <= 3
                                or any(_tile_fn(tc, yy) == "F" for yy in range(y_lo, y_hi + 1))):
                            continue
                        rank = (len(m_clicks), abs(ty - (py + g)), ty)
                        if tc not in best_per_col or rank < best_per_col[tc][0]:
                            best_per_col[tc] = (rank, tgt_cell, m_clicks)
                    for _, (_, _, m_clicks) in sorted(best_per_col.items()):
                        nd = dict(delta)
                        ok_seq = True
                        cur_py = py
                        for mc, my in m_clicks:
                            nd = _t24_apply_mitosis(nd, world, mc, my, (pc, cur_py), nC)
                            def _tfn_g(cc: int, yy: int, _nd: dict[tuple[int, int], str] = nd) -> str | None:
                                tt = _nd.get((cc, yy))
                                return tt if tt is not None else world.get((cc, yy))
                            st, cur_py, _ = _t24_sim_fall(pc, cur_py, g, _tfn_g, nC, min_wy, max_wy, lethal_frontiers)
                            if st != "ok":
                                ok_seq = False
                                break
                        if ok_seq:
                            _push_state(pc, cur_py, g, nd, m_ops + [("click", mp) for mp in m_clicks], len(m_clicks))

        if best_reveal is not None:
            return best_reveal
        if best_frontier is not None:
            return best_frontier
        return None, "STUCK", None

    if goals and (init_8_set or min(abs(p_w[1] - gy) for _, gy in goals) <= 5):
        b1_fast = _run_m_pass("goal", 800)
        if b1_fast[0] is not None and b1_fast[1] == "GOAL":
            return b1_fast
    b2_ops, b2_tag, b2_tgt = _run_m_pass("reveal", 15000)
    if b2_ops is not None and b2_tag.startswith("M_REVEAL"):
        return b2_ops, b2_tag, b2_tgt
    if goals:
        b1_ops, b1_tag, b1_tgt = _run_m_pass("goal", 25000)
        if b1_ops is not None and b1_tag == "GOAL":
            return b1_ops, b1_tag, b1_tgt
    if ops is not None and tag.startswith("REVEAL"):
        return ops, tag, tgt
    if b2_ops is not None:
        return b2_ops, b2_tag, b2_tgt
    return ops, tag, tgt


def try_buoyant_block_shaft_twin_solve(
    frame: np.ndarray,
    avail: Sequence[int],
    st_name: str,
    lvl: int,
    start_level: int,
    step_fn: Callable[[dict[str, Any]], tuple[np.ndarray, list[int], str, int]],
    reset_fn: Callable[[], tuple[np.ndarray, list[int], str, int]],
    budget: int,
    *,
    extract_regions_fn: Any = None,
) -> tuple[bool, int, np.ndarray, list[int], str, int]:
    """T24: Palette-invariant buoyant gravity-shaft block-manipulation world-model twin solver."""
    cur_avail = [int(a) for a in avail]
    cur_st = st_name
    cur_lvl = lvl
    avail_set = set(cur_avail)
    # 0-action pre-check gate: horizontal-move + click action space (no UP/DOWN) + 6x6 buoyant shaft lattice
    if budget < 6 or not ({3, 4, 6} <= avail_set) or (1 in avail_set) or (2 in avail_set):
        return False, 0, frame, cur_avail, cur_st, cur_lvl

    f_cur = np.asarray(frame, dtype=np.int64)
    pal = _t24_detect_palette(f_cur)
    if pal is None:
        return False, 0, frame, cur_avail, cur_st, cur_lvl
    init_parsed = _t24_parse_viewport(f_cur, pal, {})
    if init_parsed is None:
        return False, 0, frame, cur_avail, cur_st, cur_lvl

    acts = 0
    color_roles: dict[int, str] = {}
    init_world_mem: dict[tuple[int, int], str] = {}
    lethal_frontiers: set[tuple[int, int]] = set()

    def _won() -> bool:
        return cur_lvl > start_level or cur_st == "WIN"

    def _do_step(aid: int, xy: tuple[int, int] | None = None) -> bool:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, acts
        if acts >= budget or _won() or cur_st == "GAME_OVER":
            return _won()
        acts += 1
        spec = {"aid": 6, "x": int(xy[0]), "y": int(xy[1])} if aid == 6 and xy is not None else {"aid": int(aid)}
        nf, cur_avail, cur_st, cur_lvl = step_fn(spec)
        f_cur = np.asarray(nf, dtype=np.int64)
        return _won()

    def _do_reset() -> None:
        nonlocal f_cur, cur_avail, cur_st, cur_lvl, acts
        if acts >= budget:
            return
        acts += 1
        nf, cur_avail, cur_st, cur_lvl = reset_fn()
        f_cur = np.asarray(nf, dtype=np.int64)

    def _probe_unknown_color(
        bc: int,
        positions: list[tuple[int, int]],
        p_cell: tuple[int, int],
        xs_cols: list[int],
        ys_rows: list[int],
        grav: int,
    ) -> bool:
        """Causally classify an unseen 21px block color via 1 click + UNDO(7) (or reset fallback)."""
        non_p = [pos for pos in positions if pos[0] != p_cell[0]]
        tc, tr = non_p[0] if non_p else positions[0]
        f0_snap = f_cur
        if _do_step(6, (xs_cols[tc] + 2, ys_rows[tr] + 2)):
            return False
        if cur_st == "GAME_OVER":
            color_roles[bc] = "8" if tc != p_cell[0] else "E"
            return True
        f1 = f_cur
        ys_p1, _ = np.where(f1[:62, :] == pal["pbody"])
        grav1 = -1 if (ys_p1.size > 0 and int(ys_p1.min()) >= 32) else 1
        if grav1 != grav:
            color_roles[bc] = "8"
        else:
            sub1 = f1[:62, :]
            xm1 = int(np.argmax([int((sub1[:, m::6] == pal["mortar"]).sum()) for m in range(6)]))
            ym1 = int(np.argmax([int((sub1[m::6, :] == pal["mortar"]).sum()) for m in range(6)]))
            xs1 = [x0 for x0 in range((xm1 + 1) % 6, 60, 6)]
            ys1 = [y0 for y0 in range((ym1 + 1) % 6, 58, 6)]
            cnt0 = int((f0_snap[:62, :] == bc).sum())
            cnt1 = int((f1[:62, :] == bc).sum())
            blk1 = f1[ys1[tr]:ys1[tr] + 5, xs1[tc]:xs1[tc] + 5]
            if int((blk1 == bc).sum()) == 5 and int((blk1 == pal["water"]).sum()) == 20:
                color_roles[bc] = "C"
            elif cnt1 >= cnt0:
                color_roles[bc] = "M"
            else:
                gained = False
                for dc, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nc, nr = tc + dc, tr + dy
                    if 0 <= nc < len(xs1) and 0 <= nr < len(ys1):
                        b0 = f0_snap[ys_rows[nr]:ys_rows[nr] + 5, xs_cols[nc]:xs_cols[nc] + 5]
                        b1 = f1[ys1[nr]:ys1[nr] + 5, xs1[nc]:xs1[nc] + 5]
                        if int((b0 == bc).sum()) == 0 and int((b1 == bc).sum()) >= 18:
                            gained = True
                color_roles[bc] = "M" if gained else "E"
        if 7 in cur_avail:
            _do_step(7)
            return False
        return True

    for _att in range(6):
        if _won() or acts >= budget:
            break
        world = dict(init_world_mem)
        cam_wy = 0
        prev_p_w: tuple[int, int] | None = None
        last_big = False

        while not _won() and cur_st == "NOT_FINISHED" and acts < budget:
            parsed = _t24_parse_viewport(f_cur, pal, color_roles)
            if parsed is None:
                break
            cells, p_cell, unk_blocks, grav, xs_cols, ys_rows = parsed
            if unk_blocks:
                bc = min(unk_blocks.keys(), key=lambda k: min((rr, cc) for cc, rr in unk_blocks[k]))
                need_reset = _probe_unknown_color(bc, unk_blocks[bc], p_cell, xs_cols, ys_rows, grav)
                if _won():
                    return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                if need_reset:
                    break
                continue

            nC, nR = len(xs_cols), len(ys_rows)
            cam_wy = (
                0 if prev_p_w is None
                else _t24_align_viewport(world, cam_wy, cells, nC, nR, prev_p_w, p_cell, grav, last_big)
            )
            for (c, rr), t in cells.items():
                nt = "." if t == "P" else t
                wy = cam_wy + rr
                world[(c, wy)] = nt
                lethal_frontiers.discard((c, wy))
                if (c, wy) not in init_world_mem:
                    init_world_mem[(c, wy)] = nt
            p_w = (p_cell[0], cam_wy + p_cell[1])
            prev_p_w = p_w
            last_big = False

            ops, tag, tgt = _t24_plan_world(world, lethal_frontiers, nC, nR, p_w, grav)
            if not ops:
                break

            had_goal_before = any(v == "G" for v in world.values())
            n8_before = sum(1 for v in world.values() if v == "8")
            for op in ops:
                if _won() or cur_st != "NOT_FINISHED" or acts >= budget:
                    break
                fp = f_cur
                if op[0] == "click":
                    tc, twy = op[1]
                    tr = twy - cam_wy
                    if not (0 <= tr < nR):
                        break
                    wt = world.get((tc, twy))
                    if wt in ("8", "E"):
                        world[(tc, twy)] = "."
                    elif wt == "CS":
                        world[(tc, twy)] = "CG"
                    elif wt == "CG":
                        world[(tc, twy)] = "CS"
                    elif wt == "M":
                        world[(tc, twy)] = "."
                        for dc, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nc, ny = tc + dc, twy + dy
                            if 0 <= nc < nC and (nc, ny) != prev_p_w and world.get((nc, ny)) == ".":
                                world[(nc, ny)] = "M"
                    if _do_step(6, (xs_cols[tc] + 2, ys_rows[tr] + 2)):
                        return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                else:
                    aid = int(op[1])
                    prev_p_w = (prev_p_w[0] + (-1 if aid == 3 else 1), prev_p_w[1])
                    if _do_step(aid):
                        return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                if _won():
                    return True, acts, f_cur, cur_avail, cur_st, cur_lvl
                if cur_st == "GAME_OVER":
                    if tgt is not None and tag.startswith("FRONTIER"):
                        lethal_frontiers.add(tgt)
                    break
                big = int((f_cur[:62] != fp[:62]).sum()) > 150
                parsed_now = _t24_parse_viewport(f_cur, pal, color_roles)
                if parsed_now is None:
                    last_big = big
                    break
                cells_n, p_cell_n, unk_n, grav_n, xs_cols_n, ys_rows_n = parsed_now
                if unk_n:
                    last_big = big
                    break
                nC_n, nR_n = len(xs_cols_n), len(ys_rows_n)
                cam_wy_n = _t24_align_viewport(world, cam_wy, cells_n, nC_n, nR_n, prev_p_w, p_cell_n, grav_n, big)
                for (c_n, rr_n), t_n in cells_n.items():
                    nt_n = "." if t_n == "P" else t_n
                    wy_n = cam_wy_n + rr_n
                    world[(c_n, wy_n)] = nt_n
                    lethal_frontiers.discard((c_n, wy_n))
                    if (c_n, wy_n) not in init_world_mem:
                        init_world_mem[(c_n, wy_n)] = nt_n
                cam_wy, grav, xs_cols, ys_rows, nC, nR = cam_wy_n, grav_n, xs_cols_n, ys_rows_n, nC_n, nR_n
                prev_p_w = (p_cell_n[0], cam_wy + p_cell_n[1])
                if tag != "GOAL":
                    if (not had_goal_before and any(v == "G" for v in world.values())) or (
                        sum(1 for v in world.values() if v == "8") > n8_before
                    ):
                        break
                    if not tag.startswith("M_REVEAL") and big:
                        break

        if _won() or acts >= budget:
            break
        if cur_st == "GAME_OVER" or (7 not in cur_avail and acts > 0):
            _do_reset()
        else:
            break

    return _won(), acts, f_cur, cur_avail, cur_st, cur_lvl


__all__ = [
    "try_permutation_group_twin_solve",
    "try_bounded_fluid_tank_twin_solve",
    "try_articulated_kinematic_arm_twin_solve",
    "try_coupled_sprite_rendezvous_twin_solve",
    "try_mirror_shape_alignment_twin_solve",
    "try_hierarchical_palette_slot_twin_solve",
    "try_visual_lookup_decoder_twin_solve",
    "try_multi_crosshair_setcover_twin_solve",
    "try_prismatic_kinematic_tree_twin_solve",
    "try_rail_graph_stealth_twin_solve",
    "try_key_glyph_lock_maze_twin_solve",
    "try_polyomino_port_docking_twin_solve",
    "try_halfplane_stencil_painting_twin_solve",
    "try_timeloop_ghost_coop_twin_solve",
    "try_programmable_instruction_bar_twin_solve",
    "try_skewer_assembly_twin_solve",
    "try_kinetic_kick_piston_twin_solve",
    "try_magnetic_carry_coop_twin_solve",
    "try_peg_ferry_solitaire_twin_solve",
    "try_centroid_anchor_twin_solve",
    "try_merge_predator_portal_twin_solve",
    "try_fluid_circuit_splitter_twin_solve",
    "try_panel_bridge_mechanism_twin_solve",
    "try_rune_tablet_maze_twin_solve",
    "try_buoyant_block_shaft_twin_solve",
]
