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


__all__ = [
    "try_permutation_group_twin_solve",
    "try_bounded_fluid_tank_twin_solve",
    "try_articulated_kinematic_arm_twin_solve",
]
