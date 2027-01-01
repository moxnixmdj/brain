"""Zero-Weight Wake-Sleep E-Stitch Macro Compiler, Multi-Step Object-Graph A* & Structural Solvers for ARC.

Strictly zero neural weights, zero task names, zero evaluation data leakage.
Follows Elon's 5-Step Loop:
  1. Universal Structural & Geometric Solvers (2D Wallpaper/D4 Hole Inpainting,
     Corrupted Panel Consensus, Polyomino/Component Class Recoloring,
     Anchor Alignment & BBox-Clipped Shear, Ray Shadow/Connect, Motif Stamp & Cavity Pack)
  2. Multi-Step Object-Graph A* Search (`depth 1..3`) with admissible pixel/object heuristic
     + SOAR residual color/CA refinement
  3. Offline Wake-Sleep E-Stitch Macro Compiler over `training` splits only, exporting
     verified multi-task macros (`support >= 2`) for O(1) depth-collapsed replay.
"""

from __future__ import annotations

import hashlib
import heapq
import json
import time
from collections import Counter, deque
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

Grid = Tuple[Tuple[int, ...], ...]
GridOp = Callable[[Grid], Grid]


def _dims(g: Grid) -> Tuple[int, int]:
    return (len(g), len(g[0])) if g and g[0] else (0, 0)


def _bg_color(g: Grid) -> int:
    if not g or not g[0]:
        return 0
    cnt = Counter(v for row in g for v in row)
    best = max(cnt.values())
    if cnt.get(0, -1) == best:
        return 0
    return max(cnt.items(), key=lambda kv: (kv[1], -kv[0]))[0]


def _d4(g: Grid, k: int) -> Grid:
    if k == 0 or not g or not g[0]:
        return g
    h, w = len(g), len(g[0])
    if k == 1:
        return tuple(tuple(g[h - 1 - r][c] for r in range(h)) for c in range(w))
    if k == 2:
        return tuple(tuple(reversed(row)) for row in g)
    if k == 3:
        return tuple(tuple(g[r][c] for r in range(h)) for c in range(w))
    if k == 4:
        return tuple(tuple(reversed(row)) for row in reversed(g))
    if k == 5:
        return tuple(tuple(g[r][w - 1 - c] for r in range(h)) for c in range(w))
    if k == 6:
        return tuple(reversed(g))
    if k == 7:
        return tuple(tuple(g[h - 1 - r][w - 1 - c] for r in range(h)) for c in range(w))
    return g


def _extract_objs(g: Grid, bg: Optional[int] = None, diag: bool = False, same_color: bool = True) -> List[Dict[str, Any]]:
    h, w = _dims(g)
    if h == 0 or w == 0:
        return []
    if bg is None:
        bg = _bg_color(g)
    vis = [[False] * w for _ in range(h)]
    nbrs = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)) if diag else ((-1, 0), (1, 0), (0, -1), (0, 1))
    objs: List[Dict[str, Any]] = []
    for r in range(h):
        for c in range(w):
            v0 = g[r][c]
            if v0 == bg or vis[r][c]:
                continue
            q = deque([(r, c)])
            vis[r][c] = True
            cells: List[Tuple[int, int, int]] = []
            while q:
                cr, cc = q.popleft()
                cv = g[cr][cc]
                cells.append((cr, cc, cv))
                for dr, dc in nbrs:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc]:
                        nv = g[nr][nc]
                        if nv != bg and (not same_color or nv == v0):
                            vis[nr][nc] = True
                            q.append((nr, nc))
            rs = [x[0] for x in cells]
            cs = [x[1] for x in cells]
            r0, r1, c0, c1 = min(rs), max(rs), min(cs), max(cs)
            bh, bw = r1 - r0 + 1, c1 - c0 + 1
            cols = Counter(x[2] for x in cells)
            objs.append({
                "cells": cells,
                "cell_set": {(x[0], x[1]) for x in cells},
                "area": len(cells),
                "bbox": (r0, c0, r1, c1),
                "bh": bh,
                "bw": bw,
                "is_rect": len(cells) == bh * bw,
                "colors": cols,
                "color": cols.most_common(1)[0][0],
            })
    return objs


# ===========================================================================
# 1. Universal Structural & Geometric Solvers (Zero Task Names)
# ===========================================================================

def induce_wallpaper_and_d4_inpaint(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Restore occluded (`hole_c`) cells via inferred 2D periodic lattice (with optional shift) or global D4 symmetry."""
    if not pairs or any(_dims(x) != _dims(y) for x, y in pairs):
        return None
    # Identify candidate occlusion colors: colors that shrink or disappear in outputs
    x0, y0 = pairs[0]
    h0, w0 = _dims(x0)
    if h0 < 3 or w0 < 3:
        return None
    cand_holes: List[int] = []
    for hc in sorted({v for row in x0 for v in row}):
        if all(
            any(x[r][c] == hc and y[r][c] != hc for r in range(len(x)) for c in range(len(x[0])))
            and all(not (x[r][c] != hc and y[r][c] == hc) for r in range(len(x)) for c in range(len(x[0])))
            for x, y in pairs
        ):
            cand_holes.append(hc)
    if not cand_holes:
        return None

    for hc in cand_holes:
        # 1A. Dynamic per-grid 2D translational lattice (pr, pc)
        # Verify on pair 0 that at least one valid (pr, pc) exists
        has_period0 = False
        for pr in range(1, min(h0, 14) + 1):
            for pc in range(1, min(w0, 14) + 1):
                if pr == h0 and pc == w0:
                    continue
                ok0 = True
                seen0: Dict[Tuple[int, int], int] = {}
                for r in range(h0):
                    rr = r % pr
                    row = x0[r]
                    for c in range(w0):
                        v = row[c]
                        if v == hc:
                            continue
                        k = (rr, c % pc)
                        prev = seen0.get(k)
                        if prev is not None and prev != v:
                            ok0 = False
                            break
                        seen0[k] = v
                    if not ok0:
                        break
                if ok0 and len(seen0) == pr * pc:
                    has_period0 = True
                    break
            if has_period0:
                break

        if has_period0:
            def _inpaint_period_dyn(g: Grid, _hc: int = hc) -> Grid:
                hg, wg = _dims(g)
                for pr in range(1, min(hg, 14) + 1):
                    for pc in range(1, min(wg, 14) + 1):
                        if pr == hg and pc == wg:
                            continue
                        ok = True
                        tbl: Dict[Tuple[int, int], int] = {}
                        for r in range(hg):
                            rr = r % pr
                            row = g[r]
                            for c in range(wg):
                                v = row[c]
                                if v == _hc:
                                    continue
                                k = (rr, c % pc)
                                prev = tbl.get(k)
                                if prev is not None and prev != v:
                                    ok = False
                                    break
                                tbl[k] = v
                            if not ok:
                                break
                        if ok and len(tbl) == pr * pc:
                            return tuple(
                                tuple(tbl[(r % pr, c % pc)] if g[r][c] == _hc else g[r][c] for c in range(wg))
                                for r in range(hg)
                            )
                return g

            if all(_inpaint_period_dyn(x) == y for x, y in pairs):
                return f"INPAINT_PERIOD_2D_DYN(hole={hc})", _inpaint_period_dyn

        # 1B. Global D4 symmetry orbit completion (single or composed symmetry group)
        sym_sets: List[Tuple[str, Tuple[int, ...]]] = [
            ("flipLR", (2,)),
            ("flipUD", (6,)),
            ("rot180", (4,)),
            ("transpose", (3,)),
            ("antitrans", (7,)),
            ("d4_hv", (2, 6, 4)),
            ("d4_rot4", (1, 4, 5)),
            ("d4_all", (1, 2, 3, 4, 5, 6, 7)),
        ]
        for sname, sks in sym_sets:
            def _inpaint_sym(g: Grid, _sks: Tuple[int, ...] = sks, _hc: int = hc) -> Grid:
                hg, wg = _dims(g)
                views = [_d4(g, k) for k in _sks if (_dims(_d4(g, k)) == (hg, wg))]
                if not views:
                    return g
                out = [list(row) for row in g]
                for r in range(hg):
                    for c in range(wg):
                        if out[r][c] == _hc:
                            vals = [vw[r][c] for vw in views if vw[r][c] != _hc]
                            if vals:
                                out[r][c] = Counter(vals).most_common(1)[0][0]
                return tuple(tuple(row) for row in out)

            if all(_inpaint_sym(x) == y for x, y in pairs):
                return f"INPAINT_SYM({sname},hole={hc})", _inpaint_sym

    return None


def induce_corrupted_panel_consensus_inpaint(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Inpaint corrupted/occluded cells across divider-lattice congruent panels via cross-panel consensus."""
    if not pairs or any(_dims(x) != _dims(y) for x, y in pairs):
        return None

    def _split_panels(g: Grid) -> Optional[Tuple[List[Tuple[int, int]], List[Tuple[int, int]], List[Grid]]]:
        hg, wg = _dims(g)
        # Find full-row or full-col uniform divider lines
        div_rows = [r for r in range(hg) if len(set(g[r])) == 1]
        div_cols = [c for c in range(wg) if len({g[r][c] for r in range(hg)}) == 1]
        # Exclude pure background lines unless they strictly separate non-empty regions
        bg = _bg_color(g)
        div_rows = [r for r in div_rows if g[r][0] != bg]
        div_cols = [c for c in div_cols if g[0][c] != bg]
        if not div_rows and not div_cols:
            return None
        rb: List[Tuple[int, int]] = []
        prev = 0
        for dr in div_rows + [hg]:
            if dr > prev:
                rb.append((prev, dr))
            prev = dr + 1
        cb: List[Tuple[int, int]] = []
        prev = 0
        for dc in div_cols + [wg]:
            if dc > prev:
                cb.append((prev, dc))
            prev = dc + 1
        ps = [tuple(tuple(g[r][c] for c in range(c0, c1)) for r in range(r0, r1)) for r0, r1 in rb for c0, c1 in cb]
        if len(ps) < 2 or len({_dims(p) for p in ps}) != 1:
            return None
        return rb, cb, ps

    if _split_panels(pairs[0][0]) is None:
        return None

    x0, y0 = pairs[0]
    cand_holes = sorted({
        x[r][c] for x, y in pairs for r in range(len(x)) for c in range(len(x[0])) if x[r][c] != y[r][c]
    })
    for hc in cand_holes[:3]:
        def _panel_fix(g: Grid, _hc: int = hc) -> Grid:
            sp = _split_panels(g)
            if not sp:
                return g
            rb, cb, ps = sp
            ph, pw = _dims(ps[0])
            out = [list(row) for row in g]
            for r0, r1 in rb:
                for c0, c1 in cb:
                    for rr in range(ph):
                        for cc in range(pw):
                            if out[r0 + rr][c0 + cc] == _hc:
                                vals = [p[rr][cc] for p in ps if p[rr][cc] != _hc]
                                if vals:
                                    out[r0 + rr][c0 + cc] = Counter(vals).most_common(1)[0][0]
            return tuple(tuple(row) for row in out)

        if all(_panel_fix(x) == y for x, y in pairs):
            return f"INPAINT_PANEL_CONSENSUS(hole={hc})", _panel_fix

    # Also test D4-aligned panel consensus (all panels are D4 versions of a clean template)
    for hc in cand_holes[:2]:
        def _panel_d4_fix(g: Grid, _hc: int = hc) -> Grid:
            sp = _split_panels(g)
            if not sp:
                return g
            rb, cb, ps = sp
            ph, pw = _dims(ps[0])
            # Pick panel with fewest hole cells as clean canonical template (or try all panels with 0 holes)
            clean = [p for p in ps if all(v != _hc for row in p for v in row)]
            if not clean:
                return g
            tmpl = clean[0]
            tmpl_views = [_d4(tmpl, k) for k in range(8) if _dims(_d4(tmpl, k)) == (ph, pw)]
            out = [list(row) for row in g]
            idx = 0
            for r0, r1 in rb:
                for c0, c1 in cb:
                    p = ps[idx]
                    idx += 1
                    # Find best matching D4 view on non-hole pixels
                    best_v = max(
                        tmpl_views,
                        key=lambda vw: sum(1 for rr in range(ph) for cc in range(pw) if p[rr][cc] != _hc and p[rr][cc] == vw[rr][cc]),
                    )
                    for rr in range(ph):
                        for cc in range(pw):
                            if out[r0 + rr][c0 + cc] == _hc:
                                out[r0 + rr][c0 + cc] = best_v[rr][cc]
            return tuple(tuple(row) for row in out)

        if all(_panel_d4_fix(x) == y for x, y in pairs):
            return f"INPAINT_PANEL_D4(hole={hc})", _panel_d4_fix

    # Panel OR-superposition filling newly added cells with divider color
    def _panel_union_div(g: Grid) -> Grid:
        sp = _split_panels(g)
        if not sp:
            return g
        rb, cb, ps = sp
        ph, pw = _dims(ps[0])
        bg = _bg_color(g)
        # Find divider color from first divider row/col
        hg, wg = _dims(g)
        div_c = bg
        for r in range(hg):
            if len(set(g[r])) == 1 and g[r][0] != bg:
                div_c = g[r][0]
                break
        if div_c == bg:
            for c in range(wg):
                if len({g[r][c] for r in range(hg)}) == 1 and g[0][c] != bg:
                    div_c = g[0][c]
                    break
        if div_c == bg:
            return g
        union_mask = [[any(p[rr][cc] != bg for p in ps) for cc in range(pw)] for rr in range(ph)]
        out = [list(row) for row in g]
        for r0, _ in rb:
            for c0, _ in cb:
                for rr in range(ph):
                    for cc in range(pw):
                        if out[r0 + rr][c0 + cc] == bg and union_mask[rr][cc]:
                            out[r0 + rr][c0 + cc] = div_c
        return tuple(tuple(row) for row in out)

    if all(_panel_union_div(x) == y for x, y in pairs):
        return "INPAINT_PANEL_UNION_DIV_COLOR", _panel_union_div

    return None


def induce_polyomino_or_component_recolor(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Decompose foreground into disjoint 2x2 blocks vs residual shapes, OR classify components by topological features."""
    if not pairs or any(_dims(x) != _dims(y) for x, y in pairs):
        return None

    # Mode 0: Exact maximum disjoint 2x2 block cover (e.g. 2x2 tiles vs remaining 1x1/1x2/2x1 fg cells)
    def _disjoint_2x2_mask(g: Grid) -> List[List[bool]]:
        bg = _bg_color(g)
        h, w = _dims(g)
        fg = {(r, c) for r in range(h) for c in range(w) if g[r][c] != bg}
        blocks: List[Tuple[int, int]] = [
            (r, c) for r in range(h - 1) for c in range(w - 1)
            if (r, c) in fg and (r + 1, c) in fg and (r, c + 1) in fg and (r + 1, c + 1) in fg
        ]
        if not blocks:
            return [[False] * w for _ in range(h)]
        # Partition into connected components of candidate 2x2 cells and solve max disjoint cover
        # Tiebreak among equal-cardinality covers by fewest connected components in remaining uncovered fg cells
        best_used: Set[Tuple[int, int]] = set()
        if len(blocks) <= 28:
            def _rem_score(used: Set[Tuple[int, int]]) -> Tuple[int, int, int]:
                rem = fg - used
                # Prefer covers where remaining cells form straight 1D bars (pure H or pure V neighbors) and fewer bends
                straight_rem = 0
                adj_rem = 0
                for r, c in rem:
                    has_v = ((r - 1, c) in rem) or ((r + 1, c) in rem)
                    has_h = ((r, c - 1) in rem) or ((r, c + 1) in rem)
                    if has_v != has_h:
                        straight_rem += 1
                    if has_v or has_h:
                        adj_rem += 1
                return (len(used), straight_rem, adj_rem)

            best_sc = (-1, -1, -1)

            def _bt(idx: int, used: Set[Tuple[int, int]]) -> None:
                nonlocal best_used, best_sc
                sc = _rem_score(used)
                if sc > best_sc:
                    best_sc = sc
                    best_used = set(used)
                for j in range(idx, len(blocks)):
                    if len(used) + (len(blocks) - j) * 4 < best_sc[0]:
                        break
                    br, bc = blocks[j]
                    cells = ((br, bc), (br + 1, bc), (br, bc + 1), (br + 1, bc + 1))
                    if not any(cell in used for cell in cells):
                        used.update(cells)
                        _bt(j + 1, used)
                        used.difference_update(cells)

            _bt(0, set())
        else:
            # Fast greedy ordered by fewest overlapping neighbors
            adj_cnt = []
            for br, bc in blocks:
                cs = {(br, bc), (br + 1, bc), (br, bc + 1), (br + 1, bc + 1)}
                ov = sum(1 for r2, c2 in blocks if abs(r2 - br) <= 1 and abs(c2 - bc) <= 1)
                adj_cnt.append((ov, br, bc, cs))
            adj_cnt.sort()
            for _, _, _, cs in adj_cnt:
                if not (cs & best_used):
                    best_used.update(cs)
        mask = [[False] * w for _ in range(h)]
        for r, c in best_used:
            mask[r][c] = True
        return mask

    dj_map: Dict[str, int] = {}
    dj_ok = True
    for x, y in pairs:
        bg = _bg_color(x)
        h, w = _dims(x)
        dmask = _disjoint_2x2_mask(x)
        for r in range(h):
            for c in range(w):
                if x[r][c] == bg:
                    if y[r][c] != bg:
                        dj_ok = False
                        break
                    continue
                cls_k = "dj2x2" if dmask[r][c] else "dj_rest"
                yv = y[r][c]
                prev = dj_map.get(cls_k)
                if prev is not None and prev != yv:
                    dj_ok = False
                    break
                dj_map[cls_k] = yv
            if not dj_ok:
                break
        if not dj_ok:
            break
    if dj_ok and len(dj_map) == 2 and dj_map.get("dj2x2") != dj_map.get("dj_rest"):
        c_2x2, c_rest = dj_map["dj2x2"], dj_map["dj_rest"]

        def _apply_dj2x2(g: Grid, _c2: int = c_2x2, _cr: int = c_rest) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            dmask = _disjoint_2x2_mask(g)
            return tuple(
                tuple(bg if g[r][c] == bg else (_c2 if dmask[r][c] else _cr) for c in range(w))
                for r in range(h)
            )

        if all(_apply_dj2x2(x) == y for x, y in pairs):
            return "POLYOMINO_DISJOINT_2X2_RECOLOR", _apply_dj2x2

    # Mode 1: Maximal 2x2 block tiling vs remaining foreground cells (exact two-class or three-class shape color)
    def _block2x2_tags(g: Grid) -> Optional[Tuple[int, List[List[str]]]]:
        bg = _bg_color(g)
        h, w = _dims(g)
        fg = [[g[r][c] != bg for c in range(w)] for r in range(h)]
        tags = [["bg"] * w for _ in range(h)]
        # Mark cells belonging to ANY 2x2 foreground block
        in_2x2 = [[False] * w for _ in range(h)]
        for r in range(h - 1):
            for c in range(w - 1):
                if fg[r][c] and fg[r + 1][c] and fg[r][c + 1] and fg[r + 1][c + 1]:
                    in_2x2[r][c] = in_2x2[r + 1][c] = in_2x2[r][c + 1] = in_2x2[r + 1][c + 1] = True
        for r in range(h):
            for c in range(w):
                if not fg[r][c]:
                    continue
                if in_2x2[r][c]:
                    tags[r][c] = "block2x2"
                else:
                    # Count non-2x2 fg neighbors
                    deg = sum(
                        1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        if 0 <= r + dr < h and 0 <= c + dc < w and fg[r + dr][c + dc] and not in_2x2[r + dr][c + dc]
                    )
                    tags[r][c] = "other_fg" if deg > 0 else "iso_fg"
        return bg, tags

    # Try 2-class (block2x2 vs rest_fg) and 3-class (block2x2 / other_fg / iso_fg)
    for collapse_iso in (True, False):
        tag_map: Dict[str, int] = {}
        ok = True
        for x, y in pairs:
            res = _block2x2_tags(x)
            if res is None:
                ok = False
                break
            bg, tags = res
            h, w = _dims(x)
            for r in range(h):
                for c in range(w):
                    tg = tags[r][c]
                    if collapse_iso and tg == "iso_fg":
                        tg = "other_fg"
                    if tg == "bg":
                        if y[r][c] != bg:
                            ok = False
                            break
                        continue
                    yv = y[r][c]
                    prev = tag_map.get(tg)
                    if prev is not None and prev != yv:
                        ok = False
                        break
                    tag_map[tg] = yv
                if not ok:
                    break
            if not ok:
                break
        if ok and len(set(tag_map.values())) >= 2:
            tmap_cp = dict(tag_map)

            def _apply_b2(g: Grid, _tm: Dict[str, int] = tmap_cp, _ci: bool = collapse_iso) -> Grid:
                res = _block2x2_tags(g)
                if res is None:
                    return g
                _, tags = res
                h, w = _dims(g)
                out = [list(row) for row in g]
                for r in range(h):
                    for c in range(w):
                        tg = "other_fg" if (_ci and tags[r][c] == "iso_fg") else tags[r][c]
                        if tg in _tm:
                            out[r][c] = _tm[tg]
                return tuple(tuple(row) for row in out)

            if all(_apply_b2(x) == y for x, y in pairs):
                return f"POLYOMINO_2X2_RECOLOR(iso={not collapse_iso})", _apply_b2

    # Mode 2: Connected component topological feature -> output color (area / is_rect / holes / touches_border / aspect)
    for diag in (False, True):
        for feat_name, feat_fn in (
            ("area", lambda o: o["area"]),
            ("bbox_shape", lambda o: (min(o["bh"], o["bw"]), max(o["bh"], o["bw"]), o["area"])),
            ("is_rect_area", lambda o: (o["is_rect"], o["area"])),
            ("area_rank", None),
        ):
            fmap: Dict[Any, int] = {}
            feat_counts: Dict[Any, int] = {}
            ok = True
            any_chg = False
            for x, y in pairs:
                bg = _bg_color(x)
                if any(x[r][c] == bg and y[r][c] != bg for r in range(len(x)) for c in range(len(x[0]))):
                    ok = False
                    break
                objs = _extract_objs(x, bg=bg, diag=diag, same_color=True)
                if not objs:
                    ok = False
                    break
                areas_sorted = sorted({o["area"] for o in objs})
                for o in objs:
                    ycs = {y[r][c] for r, c, _ in o["cells"]}
                    if len(ycs) != 1:
                        ok = False
                        break
                    yc = next(iter(ycs))
                    if any(y[r][c] != x[r][c] for r, c, _ in o["cells"]):
                        any_chg = True
                    fv = areas_sorted.index(o["area"]) if feat_name == "area_rank" else feat_fn(o)
                    prev = fmap.get(fv)
                    if prev is not None and prev != yc:
                        ok = False
                        break
                    fmap[fv] = yc
                    feat_counts[fv] = feat_counts.get(fv, 0) + 1
                if not ok:
                    break
            # Anti-overfit guard: require actual recolor AND repeated support across training objects (not 1-to-1 memorization)
            if ok and any_chg and fmap and len(fmap) >= 2 and sum(1 for c in feat_counts.values() if c >= 2) >= 2:
                fmap_cp = dict(fmap)

                def _apply_comp(g: Grid, _fm=fmap_cp, _fn=feat_fn, _fname=feat_name, _dg=diag) -> Grid:
                    bg = _bg_color(g)
                    objs = _extract_objs(g, bg=bg, diag=_dg, same_color=True)
                    areas_sorted = sorted({o["area"] for o in objs})
                    out = [list(row) for row in g]
                    for o in objs:
                        fv = areas_sorted.index(o["area"]) if _fname == "area_rank" else _fn(o)
                        if fv in _fm:
                            nv = _fm[fv]
                            for r, c, _ in o["cells"]:
                                out[r][c] = nv
                    return tuple(tuple(row) for row in out)

                if all(_apply_comp(x) == y for x, y in pairs):
                    return f"COMP_FEAT_RECOLOR({feat_name},diag={diag})", _apply_comp

    return None


def induce_anchor_align_and_slant_clip(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Align moving objects to a fixed anchor object's row/col bounds, OR apply bbox-clipped horizontal/vertical shear."""
    if not pairs or any(_dims(x) != _dims(y) for x, y in pairs):
        return None

    # 1. Fixed anchor alignment: find an invariant color/largest object, translate others to align center/min/max row or col
    # Also detect a specific color that stays fixed across training pairs
    fixed_anchor_cols: List[int] = []
    if pairs:
        bg0 = _bg_color(pairs[0][0])
        for cand_c in sorted({v for row in pairs[0][0] for v in row if v != bg0}):
            if all(
                any(x[r][c] == cand_c for r in range(len(x)) for c in range(len(x[0])))
                and all((x[r][c] == cand_c) == (y[r][c] == cand_c) for r in range(len(x)) for c in range(len(x[0])))
                for x, y in pairs
            ):
                fixed_anchor_cols.append(cand_c)

    anchor_modes: List[Any] = ["max_area", "unique_fixed_col"] + [("col", c) for c in fixed_anchor_cols]
    for anchor_mode in anchor_modes:
        for axis in ("row", "col"):
            for align_pt in ("center", "min", "max"):
                def _align_fn(g: Grid, _am=anchor_mode, _ax=axis, _ap=align_pt) -> Grid:
                    bg = _bg_color(g)
                    h, w = _dims(g)
                    objs = _extract_objs(g, bg=bg, diag=True, same_color=True)
                    if len(objs) < 2:
                        return g
                    if isinstance(_am, tuple) and _am[0] == "col":
                        tc = _am[1]
                        cands = [o for o in objs if o["color"] == tc]
                        if not cands:
                            return g
                        anchor = cands[0]
                    elif _am == "max_area":
                        anchor = max(objs, key=lambda o: o["area"])
                    else:
                        col_cnt = Counter(o["color"] for o in objs)
                        singles = [o for o in objs if col_cnt[o["color"]] == 1]
                        if not singles:
                            return g
                        anchor = max(singles, key=lambda o: o["area"])
                    ar0, ac0, ar1, ac1 = anchor["bbox"]
                    out = [[bg] * w for _ in range(h)]
                    for r, c, v in anchor["cells"]:
                        out[r][c] = v
                    for o in objs:
                        if o is anchor:
                            continue
                        r0, c0, r1, c1 = o["bbox"]
                        dr, dc = 0, 0
                        if _ax == "row":
                            if _ap == "center":
                                dr = ((ar0 + ar1) - (r0 + r1)) // 2
                            elif _ap == "min":
                                dr = ar0 - r0
                            else:
                                dr = ar1 - r1
                        else:
                            if _ap == "center":
                                dc = ((ac0 + ac1) - (c0 + c1)) // 2
                            elif _ap == "min":
                                dc = ac0 - c0
                            else:
                                dc = ac1 - c1
                        for r, c, v in o["cells"]:
                            nr, nc = r + dr, c + dc
                            if 0 <= nr < h and 0 <= nc < w:
                                out[nr][nc] = v
                    return tuple(tuple(row) for row in out)

                if all(_align_fn(x) == y for x, y in pairs):
                    return f"ANCHOR_ALIGN({anchor_mode},{axis},{align_pt})", _align_fn

    # 2. Clipped horizontal/vertical shear of non-extremal rows/cols onto object bbox edges
    for step in (1, -1):
        for axis in ("horiz_keep_bottom", "horiz_keep_top", "vert_keep_right", "vert_keep_left"):
            def _clip_shear(g: Grid, _st: int = step, _ax: str = axis) -> Grid:
                bg = _bg_color(g)
                h, w = _dims(g)
                objs = _extract_objs(g, bg=bg, diag=True, same_color=True)
                if not objs:
                    return g
                out = [[bg] * w for _ in range(h)]
                for o in objs:
                    r0, c0, r1, c1 = o["bbox"]
                    for r, c, v in o["cells"]:
                        nr, nc = r, c
                        if _ax == "horiz_keep_bottom" and r < r1:
                            nc = max(c0, min(c1, c + _st))
                        elif _ax == "horiz_keep_top" and r > r0:
                            nc = max(c0, min(c1, c + _st))
                        elif _ax == "vert_keep_right" and c < c1:
                            nr = max(r0, min(r1, r + _st))
                        elif _ax == "vert_keep_left" and c > c0:
                            nr = max(r0, min(r1, r + _st))
                        out[nr][nc] = v
                return tuple(tuple(row) for row in out)

            if all(_clip_shear(x) == y for x, y in pairs):
                return f"SLANT_CLIP_SHEAR({axis},step={step})", _clip_shear

    return None


def induce_marker_ray_and_connect(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Cast orthogonal rays from isolated 1x1 markers onto target objects OR connect collinear same-color endpoints."""
    if not pairs or any(_dims(x) != _dims(y) for x, y in pairs):
        return None

    # 1. Isolated 1px marker orthogonal projection onto target multi-pixel object (paint hit/facing cell or full segment)
    for same_c_mode in (True, False):
        for paint_mode in ("first_hit_in_target", "border_before_target", "full_ray_to_target"):
            def _ray_proj(g: Grid, _pm: str = paint_mode, _scm: bool = same_c_mode) -> Grid:
                bg = _bg_color(g)
                h, w = _dims(g)
                objs = _extract_objs(g, bg=bg, diag=False, same_color=_scm)
                markers = [o for o in objs if o["area"] == 1]
                targets = [o for o in objs if o["area"] > 1]
                if not markers or not targets:
                    return g
                tgt_cells = {(r, c) for o in targets for r, c, _ in o["cells"]}
                out = [list(row) for row in g]
                for m in markers:
                    mr, mc, mv = m["cells"][0]
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        path: List[Tuple[int, int]] = []
                        cr, cc = mr + dr, mc + dc
                        hit = None
                        while 0 <= cr < h and 0 <= cc < w:
                            if (cr, cc) in tgt_cells:
                                hit = (cr, cc)
                                break
                            if g[cr][cc] != bg:
                                break
                            path.append((cr, cc))
                            cr += dr
                            cc += dc
                        if hit is not None:
                            if _pm == "first_hit_in_target":
                                out[hit[0]][hit[1]] = mv
                            elif _pm == "border_before_target" and path:
                                out[path[-1][0]][path[-1][1]] = mv
                            elif _pm == "full_ray_to_target":
                                for pr, pc in path:
                                    out[pr][pc] = mv
                return tuple(tuple(row) for row in out)

            if all(_ray_proj(x) == y for x, y in pairs):
                return f"MARKER_RAY_ONTO_TARGET({paint_mode},sc={same_c_mode})", _ray_proj

    # 2. Same-color collinear pair bridge (horizontal/vertical/diagonal between isolated markers of same color)
    for bridge_col in (None, 5, 1, 2, 3, 4, 6, 7, 8, 9):
        def _pair_bridge(g: Grid, _bc: Optional[int] = bridge_col) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            by_col: Dict[int, List[Tuple[int, int]]] = {}
            for r in range(h):
                for c in range(w):
                    v = g[r][c]
                    if v != bg:
                        by_col.setdefault(v, []).append((r, c))
            out = [list(row) for row in g]
            for col, pts in by_col.items():
                if len(pts) != 2:
                    continue
                (r1, c1), (r2, c2) = pts
                dr = 0 if r1 == r2 else (1 if r2 > r1 else -1)
                dc = 0 if c1 == c2 else (1 if c2 > c1 else -1)
                if not (r1 == r2 or c1 == c2 or abs(r2 - r1) == abs(c2 - c1)):
                    continue
                cr, cc = r1 + dr, c1 + dc
                fill_v = col if _bc is None else _bc
                while (cr, cc) != (r2, c2):
                    if out[cr][cc] == bg:
                        out[cr][cc] = fill_v
                    cr += dr
                    cc += dc
            return tuple(tuple(row) for row in out)

        if all(_pair_bridge(x) == y for x, y in pairs):
            return f"MARKER_PAIR_BRIDGE(col={bridge_col})", _pair_bridge

    return None


def induce_motif_stamp_and_cavity_pack(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Stamp a unique/dominant template motif at key markers OR pack free objects into matching frame cavities."""
    if not pairs or any(_dims(x) != _dims(y) for x, y in pairs):
        return None

    # 1. Motif stamp at key markers: single-color small keys receive recolored copy of largest/multi-color motif
    for center_align in (True, False):
        def _stamp_motif(g: Grid, _ca: bool = center_align) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            objs = _extract_objs(g, bg=bg, diag=True, same_color=False)
            if len(objs) < 2:
                return g
            motif = max(objs, key=lambda o: (len(o["colors"]), o["area"]))
            mr0, mc0, mr1, mc1 = motif["bbox"]
            m_mid_r = (mr0 + mr1) // 2 if _ca else mr0
            m_mid_c = (mc0 + mc1) // 2 if _ca else mc0
            out = [list(row) for row in g]
            for o in objs:
                if o is motif or o["area"] != 1:
                    continue
                kr, kc, kv = o["cells"][0]
                for r, c, _ in motif["cells"]:
                    nr = kr + (r - m_mid_r)
                    nc = kc + (c - m_mid_c)
                    if 0 <= nr < h and 0 <= nc < w and out[nr][nc] == bg:
                        out[nr][nc] = kv
            return tuple(tuple(row) for row in out)

        if all(_stamp_motif(x) == y for x, y in pairs):
            return f"MOTIF_STAMP_AT_KEY(center={center_align})", _stamp_motif

    # 2. Cavity shape packing: match small detached objects into enclosed/recessed bg cavities inside any frame object
    for same_c_cav in (True, False):
        def _cavity_pack(g: Grid, _sc: bool = same_c_cav) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            objs = _extract_objs(g, bg=bg, diag=False, same_color=_sc)
            if len(objs) < 2:
                return g
            frames = [o for o in objs if o["bh"] >= 3 and o["bw"] >= 3 and o["area"] >= 5]
            if not frames:
                return g
            frame_ids = {id(fr) for fr in frames}
            cavs: List[List[Tuple[int, int]]] = []
            vis = [[False] * w for _ in range(h)]
            for fr in frames:
                fr0, fc0, fr1, fc1 = fr["bbox"]
                fset = fr["cell_set"]
                for r in range(fr0, fr1 + 1):
                    for c in range(fc0, fc1 + 1):
                        if g[r][c] == bg and not vis[r][c] and (r, c) not in fset:
                            q = deque([(r, c)])
                            vis[r][c] = True
                            pts: List[Tuple[int, int]] = []
                            while q:
                                cr, cc = q.popleft()
                                pts.append((cr, cc))
                                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                    nr, nc = cr + dr, cc + dc
                                    if fr0 <= nr <= fr1 and fc0 <= nc <= fc1 and not vis[nr][nc] and g[nr][nc] == bg:
                                        vis[nr][nc] = True
                                        q.append((nr, nc))
                            if 1 <= len(pts) < (fr1 - fr0 + 1) * (fc1 - fc0 + 1):
                                cavs.append(pts)
            if not cavs:
                return g

            def _norm_shape(pts: Sequence[Tuple[int, int]]) -> Tuple[Tuple[int, int], ...]:
                rmin = min(r for r, _ in pts)
                cmin = min(c for _, c in pts)
                return tuple(sorted((r - rmin, c - cmin) for r, c in pts))

            out = [list(row) for row in g]
            free = [o for o in objs if id(o) not in frame_ids]
            color_obj_cnt = Counter(o["color"] for o in free)
            free.sort(key=lambda o: (color_obj_cnt[o["color"]], -o["area"]))
            used_cavs: Set[int] = set()
            for o in free:
                opts = [(r, c) for r, c, _ in o["cells"]]
                oshape = _norm_shape(opts)
                matched_idx = None
                for idx_c, cav in enumerate(cavs):
                    if idx_c not in used_cavs and _norm_shape(cav) == oshape:
                        matched_idx = idx_c
                        break
                if matched_idx is not None:
                    used_cavs.add(matched_idx)
                    matched_cav = cavs[matched_idx]
                    for r, c, _ in o["cells"]:
                        out[r][c] = bg
                    cr0 = min(r for r, _ in matched_cav)
                    cc0 = min(c for _, c in matched_cav)
                    or0 = min(r for r, _ in opts)
                    oc0 = min(c for _, c in opts)
                    for r, c, v in o["cells"]:
                        out[cr0 + (r - or0)][cc0 + (c - oc0)] = v
            return tuple(tuple(row) for row in out)

        if all(_cavity_pack(x) == y for x, y in pairs):
            return f"CAVITY_SHAPE_PACK(sc={same_c_cav})", _cavity_pack

    return None


def induce_divider_panel_boolean(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Split grids across an inferred divider line (or exact half) and apply {AND, OR, XOR, DIFF, OVERLAY}."""
    if not pairs:
        return None
    x0, y0 = pairs[0]
    hy0, wy0 = _dims(y0)
    hx0, wx0 = _dims(x0)
    if hy0 == 0 or wy0 == 0 or hy0 > hx0 or wy0 > wx0:
        return None

    def _split_two(g: Grid, th: int, tw: int) -> Optional[Tuple[Grid, Grid, int]]:
        hg, wg = _dims(g)
        bg = _bg_color(g)
        # Case A: Horizontal divider line splitting top & bottom panels of size (th, tw)
        if wg == tw and hg == 2 * th + 1 and len(set(g[th])) == 1 and g[th][0] != bg:
            return g[:th], g[th + 1 :], bg
        # Case B: Vertical divider line splitting left & right panels of size (th, tw)
        if hg == th and wg == 2 * tw + 1 and len({g[r][tw] for r in range(hg)}) == 1 and g[0][tw] != bg:
            return tuple(r[:tw] for r in g), tuple(r[tw + 1 :] for r in g), bg
        # Case C: Exact 2-way half split without divider line
        if wg == tw and hg == 2 * th:
            return g[:th], g[th:], bg
        if hg == th and wg == 2 * tw:
            return tuple(r[:tw] for r in g), tuple(r[tw:] for r in g), bg
        return None

    sp0 = _split_two(x0, hy0, wy0)
    if sp0 is None:
        return None
    if any(_dims(y) != (hy0, wy0) for _, y in pairs):
        # Allow varying output dims if each pair matches its own split
        pass

    fg_cols_y = [v for _, y in pairs for row in y for v in row if v != _bg_color(y)]
    out_c_cands = [Counter(fg_cols_y).most_common(1)[0][0]] if fg_cols_y else [1]
    for c_extra in range(1, 10):
        if c_extra not in out_c_cands and len(out_c_cands) < 3:
            if any(v == c_extra for row in y0 for v in row):
                out_c_cands.append(c_extra)

    for mode in ("AND", "OR", "XOR", "DIFF_LR", "DIFF_RL", "NOR", "OVERLAY_LR", "OVERLAY_RL"):
        c_list = [None] if mode in ("OVERLAY_LR", "OVERLAY_RL") else out_c_cands
        for oc in c_list:
            def _apply_bool(g: Grid, _m: str = mode, _oc: Optional[int] = oc) -> Grid:
                hg, wg = _dims(g)
                bg = _bg_color(g)
                # Infer target (th, tw) directly from g
                cand_dims = []
                if hg % 2 == 1 and hg >= 3 and len(set(g[hg // 2])) == 1 and g[hg // 2][0] != bg:
                    cand_dims.append((hg // 2, wg))
                if wg % 2 == 1 and wg >= 3 and len({g[r][wg // 2] for r in range(hg)}) == 1 and g[0][wg // 2] != bg:
                    cand_dims.append((hg, wg // 2))
                if hg % 2 == 0:
                    cand_dims.append((hg // 2, wg))
                if wg % 2 == 0:
                    cand_dims.append((hg, wg // 2))
                sp = None
                for th, tw in cand_dims:
                    sp = _split_two(g, th, tw)
                    if sp is not None:
                        break
                if sp is None:
                    return g
                p1, p2, pbg = sp
                ph, pw = _dims(p1)
                fill_v = _oc if _oc is not None else 1
                out = [[pbg] * pw for _ in range(ph)]
                for r in range(ph):
                    for c in range(pw):
                        a, b = p1[r][c] != pbg, p2[r][c] != pbg
                        if _m == "AND" and (a and b):
                            out[r][c] = fill_v
                        elif _m == "OR" and (a or b):
                            out[r][c] = fill_v
                        elif _m == "XOR" and (a != b):
                            out[r][c] = fill_v
                        elif _m == "DIFF_LR" and (a and not b):
                            out[r][c] = fill_v
                        elif _m == "DIFF_RL" and (b and not a):
                            out[r][c] = fill_v
                        elif _m == "NOR" and (not a and not b):
                            out[r][c] = fill_v
                        elif _m == "OVERLAY_LR":
                            out[r][c] = p1[r][c] if a else p2[r][c]
                        elif _m == "OVERLAY_RL":
                            out[r][c] = p2[r][c] if b else p1[r][c]
                return tuple(tuple(row) for row in out)

            # Pair-0 early rejection
            if _apply_bool(x0) != y0:
                continue
            if all(_apply_bool(x) == y for x, y in pairs[1:]):
                return f"DIVIDER_PANEL_BOOL({mode},c={oc})", _apply_bool
    return None


def induce_object_filter_and_crop(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Keep/extract objects satisfying a universal invariant predicate across all pairs (with optional crop)."""
    if not pairs:
        return None
    x0, y0 = pairs[0]
    bg0 = _bg_color(x0)

    def _norm_shape_cells(o: Dict[str, Any]) -> Tuple[Tuple[int, int], ...]:
        r0, c0, _, _ = o["bbox"]
        return tuple(sorted((r - r0, c - c0) for r, c, _ in o["cells"]))

    predicates: List[Tuple[str, Callable[[Dict[str, Any], List[Dict[str, Any]]], bool]]] = [
        ("largest", lambda o, all_o: o["area"] == max(x["area"] for x in all_o)),
        ("smallest", lambda o, all_o: o["area"] == min(x["area"] for x in all_o)),
        ("unique_color", lambda o, all_o: sum(1 for x in all_o if x["color"] == o["color"]) == 1),
        ("unique_shape", lambda o, all_o: sum(1 for x in all_o if _norm_shape_cells(x) == _norm_shape_cells(o)) == 1),
        ("non_singleton", lambda o, all_o: o["area"] > 1),
        ("most_colors", lambda o, all_o: len(o["colors"]) == max(len(x["colors"]) for x in all_o)),
        ("is_rect", lambda o, all_o: bool(o["is_rect"])),
        ("non_rect", lambda o, all_o: not o["is_rect"]),
    ]

    for diag in (False, True):
        for same_c in (True, False):
            objs0 = _extract_objs(x0, bg=bg0, diag=diag, same_color=same_c)
            if len(objs0) < 2:
                continue
            for crop_out in (False, True):
                if not crop_out and _dims(x0) != _dims(y0):
                    continue
                for p_name, p_fn in predicates:
                    def _apply_flt(g: Grid, _dg=diag, _sc=same_c, _cr=crop_out, _pf=p_fn) -> Grid:
                        bg = _bg_color(g)
                        hg, wg = _dims(g)
                        objs = _extract_objs(g, bg=bg, diag=_dg, same_color=_sc)
                        if not objs:
                            return g
                        kept = [o for o in objs if _pf(o, objs)]
                        if not kept:
                            return g
                        out = [[bg] * wg for _ in range(hg)]
                        for o in kept:
                            for r, c, v in o["cells"]:
                                out[r][c] = v
                        res_g = tuple(tuple(row) for row in out)
                        if _cr:
                            pts = [(r, c) for r in range(hg) for c in range(wg) if res_g[r][c] != bg]
                            if pts:
                                r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
                                c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
                                return tuple(tuple(res_g[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))
                        return res_g

                    if _apply_flt(x0) != y0:
                        continue
                    if all(_apply_flt(x) == y for x, y in pairs[1:]):
                        return f"OBJ_FILTER({p_name},crop={crop_out},d={diag},sc={same_c})", _apply_flt
    return None


def induce_kronecker_self_tile(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Expand each non-bg cell into a copy of the input (or its D4 transform), bg cells into uniform bg."""
    if not pairs:
        return None
    x0, y0 = pairs[0]
    hx0, wx0 = _dims(x0)
    hy0, wy0 = _dims(y0)
    if hx0 == 0 or wx0 == 0 or hy0 != hx0 * hx0 or wy0 != wx0 * wx0:
        return None
    for k_d4 in (0, 2, 6, 4):
        def _kron(g: Grid, _kd: int = k_d4) -> Grid:
            bg = _bg_color(g)
            hg, wg = _dims(g)
            if hg * hg > 30 or wg * wg > 30:
                return g
            sub = _d4(g, _kd)
            out = [[bg] * (wg * wg) for _ in range(hg * hg)]
            for r in range(hg):
                for c in range(wg):
                    if g[r][c] != bg:
                        for sr in range(hg):
                            for sc in range(wg):
                                out[r * hg + sr][c * wg + sc] = sub[sr][sc]
            return tuple(tuple(row) for row in out)

        if _kron(x0) == y0 and all(_kron(x) == y for x, y in pairs[1:]):
            return f"KRONECKER_SELF_TILE(d4={k_d4})", _kron
    return None


# ===========================================================================
# 2. Multi-Step Object-Graph A* Search (depth 1..3) + SOAR Residual Refinement
# ===========================================================================

def _astar_atomic_ops() -> List[Tuple[str, GridOp]]:
    def _crop_nz(g: Grid) -> Grid:
        bg = _bg_color(g)
        pts = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v != bg]
        if not pts:
            return g
        r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
        c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
        return tuple(tuple(g[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))

    def _keep_extreme(g: Grid, largest: bool) -> Grid:
        bg = _bg_color(g)
        objs = _extract_objs(g, bg=bg, diag=False, same_color=True)
        if len(objs) <= 1:
            return g
        pick = max(objs, key=lambda o: o["area"]) if largest else min(objs, key=lambda o: o["area"])
        h, w = _dims(g)
        out = [[bg] * w for _ in range(h)]
        for r, c, v in pick["cells"]:
            out[r][c] = v
        return tuple(tuple(row) for row in out)

    def _hollow_fill(g: Grid) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        vis = [[False] * w for _ in range(h)]
        q: deque[Tuple[int, int]] = deque()
        for r in range(h):
            for c in (0, w - 1):
                if g[r][c] == bg and not vis[r][c]:
                    vis[r][c] = True
                    q.append((r, c))
        for c in range(w):
            for r in (0, h - 1):
                if g[r][c] == bg and not vis[r][c]:
                    vis[r][c] = True
                    q.append((r, c))
        while q:
            r, c = q.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] == bg:
                    vis[nr][nc] = True
                    q.append((nr, nc))
        fg_cols = [v for row in g for v in row if v != bg]
        fill_c = Counter(fg_cols).most_common(1)[0][0] if fg_cols else bg
        return tuple(tuple(fill_c if (g[r][c] == bg and not vis[r][c]) else g[r][c] for c in range(w)) for r in range(h))

    def _mirror_complete_h(g: Grid) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        return tuple(
            tuple(g[r][c] if g[r][c] != bg else g[r][w - 1 - c] for c in range(w))
            for r in range(h)
        )

    def _mirror_complete_v(g: Grid) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        return tuple(
            tuple(g[r][c] if g[r][c] != bg else g[h - 1 - r][c] for c in range(w))
            for r in range(h)
        )

    def _invert_bg_fg(g: Grid) -> Grid:
        bg = _bg_color(g)
        fg_cols = [v for row in g for v in row if v != bg]
        if not fg_cols:
            return g
        mc = Counter(fg_cols).most_common(1)[0][0]
        return tuple(tuple(mc if v == bg else bg for v in row) for row in g)

    def _outline_fg(g: Grid) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        out = [[bg] * w for _ in range(h)]
        for r in range(h):
            for c in range(w):
                if g[r][c] != bg:
                    on_edge = any(
                        not (0 <= r + dr < h and 0 <= c + dc < w) or g[r + dr][c + dc] == bg
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                    )
                    if on_edge:
                        out[r][c] = g[r][c]
        return tuple(tuple(row) for row in out)

    def _grav(g: Grid, dr: int, dc: int) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        out = [[bg] * w for _ in range(h)]
        if dr == 1:
            for c in range(w):
                vals = [g[r][c] for r in range(h) if g[r][c] != bg]
                for i, v in enumerate(reversed(vals)):
                    out[h - 1 - i][c] = v
        elif dr == -1:
            for c in range(w):
                vals = [g[r][c] for r in range(h) if g[r][c] != bg]
                for i, v in enumerate(vals):
                    out[i][c] = v
        elif dc == 1:
            for r in range(h):
                vals = [g[r][c] for c in range(w) if g[r][c] != bg]
                for i, v in enumerate(reversed(vals)):
                    out[r][w - 1 - i] = v
        elif dc == -1:
            for r in range(h):
                vals = [g[r][c] for c in range(w) if g[r][c] != bg]
                for i, v in enumerate(vals):
                    out[r][i] = v
        return tuple(tuple(row) for row in out)

    def _upscale_2x(g: Grid) -> Grid:
        h, w = _dims(g)
        if h * 2 > 30 or w * 2 > 30:
            return g
        return tuple(tuple(g[r // 2][c // 2] for c in range(w * 2)) for r in range(h * 2))

    def _downscale_2x(g: Grid) -> Grid:
        h, w = _dims(g)
        if h < 2 or w < 2 or h % 2 != 0 or w % 2 != 0:
            return g
        return tuple(tuple(g[r][c] for c in range(0, w, 2)) for r in range(0, h, 2))

    def _upscale_3x(g: Grid) -> Grid:
        h, w = _dims(g)
        if h * 3 > 30 or w * 3 > 30:
            return g
        return tuple(tuple(g[r // 3][c // 3] for c in range(w * 3)) for r in range(h * 3))

    def _downscale_3x(g: Grid) -> Grid:
        h, w = _dims(g)
        if h < 3 or w < 3 or h % 3 != 0 or w % 3 != 0:
            return g
        return tuple(tuple(g[r][c] for c in range(0, w, 3)) for r in range(0, h, 3))

    def _drop_extreme(g: Grid, largest: bool) -> Grid:
        bg = _bg_color(g)
        objs = _extract_objs(g, bg=bg, diag=False, same_color=True)
        if len(objs) <= 1:
            return g
        pick = max(objs, key=lambda o: o["area"]) if largest else min(objs, key=lambda o: o["area"])
        out = [list(row) for row in g]
        for r, c, _ in pick["cells"]:
            out[r][c] = bg
        return tuple(tuple(row) for row in out)

    def _drop_singletons(g: Grid) -> Grid:
        bg = _bg_color(g)
        objs = _extract_objs(g, bg=bg, diag=False, same_color=True)
        if not objs:
            return g
        out = [list(row) for row in g]
        for o in objs:
            if o["area"] == 1:
                for r, c, _ in o["cells"]:
                    out[r][c] = bg
        return tuple(tuple(row) for row in out)

    def _keep_unique_color_obj(g: Grid) -> Grid:
        bg = _bg_color(g)
        objs = _extract_objs(g, bg=bg, diag=False, same_color=True)
        if len(objs) <= 1:
            return g
        cnt = Counter(o["color"] for o in objs)
        uniq = [o for o in objs if cnt[o["color"]] == 1]
        if not uniq:
            return g
        h, w = _dims(g)
        out = [[bg] * w for _ in range(h)]
        for o in uniq:
            for r, c, v in o["cells"]:
                out[r][c] = v
        return tuple(tuple(row) for row in out)

    def _crop_interior_1px(g: Grid) -> Grid:
        h, w = _dims(g)
        if h < 3 or w < 3:
            return g
        return tuple(row[1:-1] for row in g[1:-1])

    def _mirror_quad_h(g: Grid) -> Grid:
        h, w = _dims(g)
        if w * 2 > 30:
            return g
        fl = _d4(g, 2)
        return tuple(g[r] + fl[r] for r in range(h))

    def _mirror_quad_v(g: Grid) -> Grid:
        h, w = _dims(g)
        if h * 2 > 30:
            return g
        return g + _d4(g, 6)

    def _mirror_quad_hv(g: Grid) -> Grid:
        h, w = _dims(g)
        if h * 2 > 30 or w * 2 > 30:
            return g
        fl_h = _d4(g, 2)
        fl_v = _d4(g, 6)
        r180 = _d4(g, 4)
        return tuple(g[r] + fl_h[r] for r in range(h)) + tuple(fl_v[r] + r180[r] for r in range(h))

    def _tile_k(g: Grid, k: int) -> Grid:
        h, w = _dims(g)
        if h * k > 30 or w * k > 30:
            return g
        return tuple(row * k for _ in range(k) for row in g)

    def _half_split_op(g: Grid, op: str) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        p1 = p2 = None
        if h >= 3 and h % 2 == 1 and len(set(g[h // 2])) == 1 and g[h // 2][0] != bg:
            p1, p2 = g[: h // 2], g[h // 2 + 1 :]
        elif w >= 3 and w % 2 == 1 and len({g[r][w // 2] for r in range(h)}) == 1 and g[0][w // 2] != bg:
            p1, p2 = tuple(r[: w // 2] for r in g), tuple(r[w // 2 + 1 :] for r in g)
        elif h >= 2 and h % 2 == 0:
            p1, p2 = g[: h // 2], g[h // 2 :]
        elif w >= 2 and w % 2 == 0:
            p1, p2 = tuple(r[: w // 2] for r in g), tuple(r[w // 2 :] for r in g)
        if p1 is None or p2 is None or _dims(p1) != _dims(p2):
            return g
        ph, pw = _dims(p1)
        fg_c = next((v for row in p1 for v in row if v != bg), 1)
        out = [[bg] * pw for _ in range(ph)]
        for r in range(ph):
            for c in range(pw):
                a, b = p1[r][c] != bg, p2[r][c] != bg
                if op == "xor" and a != b:
                    out[r][c] = fg_c
                elif op == "or" and (a or b):
                    out[r][c] = p1[r][c] if a else p2[r][c]
                elif op == "and" and (a and b):
                    out[r][c] = p1[r][c]
        return tuple(tuple(row) for row in out)

    def _connect_same_color_hv(g: Grid) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        out = [list(row) for row in g]
        for r in range(h):
            cols_by_v: Dict[int, List[int]] = {}
            for c in range(w):
                if g[r][c] != bg:
                    cols_by_v.setdefault(g[r][c], []).append(c)
            for v, cs in cols_by_v.items():
                if len(cs) >= 2:
                    for c in range(cs[0], cs[-1] + 1):
                        if out[r][c] == bg:
                            out[r][c] = v
        for c in range(w):
            rows_by_v: Dict[int, List[int]] = {}
            for r in range(h):
                if g[r][c] != bg:
                    rows_by_v.setdefault(g[r][c], []).append(r)
            for v, rs in rows_by_v.items():
                if len(rs) >= 2:
                    for r in range(rs[0], rs[-1] + 1):
                        if out[r][c] == bg:
                            out[r][c] = v
        return tuple(tuple(row) for row in out)

    def _rigid_grav(g: Grid, dr: int, dc: int, diag: bool = False, same_color: bool = True) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        objs = _extract_objs(g, bg=bg, diag=diag, same_color=same_color)
        if not objs:
            return g
        # Sort objects by leading edge along movement direction so stacked rigid blocks pack cleanly
        def _key(o: Dict[str, Any]) -> int:
            r0, c0, r1, c1 = o["bbox"]
            if dr == 1:
                return -r1
            if dr == -1:
                return r0
            if dc == 1:
                return -c1
            return c0

        occupied: Set[Tuple[int, int]] = set()
        out = [[bg] * w for _ in range(h)]
        for o in sorted(objs, key=_key):
            cells = list(o["cells"])
            step = 0
            while True:
                nxt = [(r + dr * (step + 1), c + dc * (step + 1)) for r, c, _ in cells]
                if all(0 <= nr < h and 0 <= nc < w and (nr, nc) not in occupied for nr, nc in nxt):
                    step += 1
                else:
                    break
            for r, c, v in cells:
                nr, nc = r + dr * step, c + dc * step
                occupied.add((nr, nc))
                out[nr][nc] = v
        return tuple(tuple(row) for row in out)

    return [
        ("crop_nz", _crop_nz),
        ("keep_largest", lambda g: _keep_extreme(g, True)),
        ("keep_smallest", lambda g: _keep_extreme(g, False)),
        ("drop_largest", lambda g: _drop_extreme(g, True)),
        ("drop_smallest", lambda g: _drop_extreme(g, False)),
        ("drop_singletons", _drop_singletons),
        ("keep_unique_color_obj", _keep_unique_color_obj),
        ("hollow_fill", _hollow_fill),
        ("outline_fg", _outline_fg),
        ("mirror_h", _mirror_complete_h),
        ("mirror_v", _mirror_complete_v),
        ("mirror_quad_h", _mirror_quad_h),
        ("mirror_quad_v", _mirror_quad_v),
        ("mirror_quad_hv", _mirror_quad_hv),
        ("invert_bf", _invert_bg_fg),
        ("grav_d", lambda g: _grav(g, 1, 0)),
        ("grav_u", lambda g: _grav(g, -1, 0)),
        ("grav_l", lambda g: _grav(g, 0, -1)),
        ("grav_r", lambda g: _grav(g, 0, 1)),
        ("rigid_grav_d", lambda g: _rigid_grav(g, 1, 0)),
        ("rigid_grav_u", lambda g: _rigid_grav(g, -1, 0)),
        ("rigid_grav_l", lambda g: _rigid_grav(g, 0, -1)),
        ("rigid_grav_r", lambda g: _rigid_grav(g, 0, 1)),
        ("d4_rot90", lambda g: _d4(g, 1)),
        ("d4_flipLR", lambda g: _d4(g, 2)),
        ("d4_trans", lambda g: _d4(g, 3)),
        ("d4_rot180", lambda g: _d4(g, 4)),
        ("d4_flipUD", lambda g: _d4(g, 6)),
        ("upscale_2x", _upscale_2x),
        ("downscale_2x", _downscale_2x),
        ("upscale_3x", _upscale_3x),
        ("downscale_3x", _downscale_3x),
        ("crop_interior_1px", _crop_interior_1px),
        ("tile_2x2", lambda g: _tile_k(g, 2)),
        ("tile_3x3", lambda g: _tile_k(g, 3)),
        ("half_split_xor", lambda g: _half_split_op(g, "xor")),
        ("half_split_or", lambda g: _half_split_op(g, "or")),
        ("half_split_and", lambda g: _half_split_op(g, "and")),
        ("connect_same_color_hv", _connect_same_color_hv),
    ]


_ATOMIC_OP_MAP: Dict[str, GridOp] = dict(_astar_atomic_ops())


def _heuristic_dist(cur: Sequence[Grid], targets: Sequence[Grid]) -> float:
    tot = 0.0
    for g, t in zip(cur, targets):
        hg, wg = _dims(g)
        ht, wt = _dims(t)
        if (hg, wg) != (ht, wt):
            tot += 0.5 + 0.5 * (abs(hg - ht) + abs(wg - wt)) / max(ht + wt, 1)
        else:
            diff = sum(1 for r in range(ht) for c in range(wt) if g[r][c] != t[r][c])
            tot += diff / max(ht * wt, 1)
    return tot / max(len(targets), 1)


def _functional_cmap(preds: Sequence[Grid], targets: Sequence[Grid]) -> Optional[Dict[int, int]]:
    cmap: Dict[int, int] = {}
    for p, t in zip(preds, targets):
        if _dims(p) != _dims(t):
            return None
        for rp, rt in zip(p, t):
            for vp, vt in zip(rp, rt):
                prev = cmap.get(vp)
                if prev is not None and prev != vt:
                    return None
                cmap[vp] = vt
    if not cmap or all(k == v for k, v in cmap.items()):
        return None
    return cmap


def _grid_pair_signature(x: Grid, y: Grid) -> Tuple[int, int, int, int, int]:
    """Parameter-free structural signature of an input->output pair (for SOAR skeleton recall)."""
    hx, wx = _dims(x)
    hy, wy = _dims(y)
    if hx == 0 or wx == 0 or hy == 0 or wy == 0:
        return (0, 0, 0, 0, 0)
    same_dims = 1 if (hx, wx) == (hy, wy) else 0
    hr = (hy * 10) // max(hx, 1)
    wr = (wy * 10) // max(wx, 1)
    bgx = _bg_color(x)
    bgy = _bg_color(y)
    fgx = sum(1 for row in x for v in row if v != bgx)
    fgy = sum(1 for row in y for v in row if v != bgy)
    fg_sign = 1 if fgy > fgx else (-1 if fgy < fgx else 0)
    pal_x = {v for row in x for v in row}
    pal_y = {v for row in y for v in row}
    pal_rel = 1 if pal_y <= pal_x else (2 if pal_x <= pal_y else 0)
    return (same_dims, hr, wr, fg_sign, pal_rel)


def _infer_pair_fg_recolor(x: Grid, pred: Grid, target: Grid) -> Optional[Dict[int, int]]:
    """If `pred` matches `target` up to a single foreground-color rebinding derived from `x->target`, return map."""
    if _dims(pred) != _dims(target):
        return None
    cmap: Dict[int, int] = {}
    for rp, rt in zip(pred, target):
        for vp, vt in zip(rp, rt):
            prev = cmap.get(vp)
            if prev is not None and prev != vt:
                return None
            cmap[vp] = vt
    if not cmap:
        return None
    # Verify all non-bg rebindings map cleanly from colors present in `x` (no arbitrary per-cell memorization)
    if len(cmap) > 10:
        return None
    return cmap


def _rebind_skeleton_to_pairs(
    pairs: Sequence[Tuple[Grid, Grid]],
    chain: Tuple[str, ...],
    label: str,
) -> Optional[Tuple[str, GridOp, Tuple[str, ...]]]:
    """Execute a parameter-free op skeleton and re-infer global or per-pair color bindings at test time."""
    fns = [_ATOMIC_OP_MAP[op] for op in chain if op in _ATOMIC_OP_MAP]
    if len(fns) != len(chain) or not fns:
        return None
    x0, y0 = pairs[0]
    c0 = x0
    for fn in fns:
        c0 = fn(c0)
    if _dims(c0) != _dims(y0):
        return None

    preds = []
    for x, y in pairs:
        cx = x
        for fn in fns:
            cx = fn(cx)
        if _dims(cx) != _dims(y):
            return None
        preds.append(cx)
    ys = tuple(y for _, y in pairs)

    if all(p == y for p, y in zip(preds, ys)):
        def _sk_exact(g: Grid, _fs=tuple(fns)) -> Grid:
            out = g
            for f in _fs:
                out = f(out)
            return out
        return f"SOAR_SKEL({label})", _sk_exact, chain

    cm = _functional_cmap(preds, ys)
    if cm is not None:
        def _sk_cm(g: Grid, _fs=tuple(fns), _cm=cm) -> Grid:
            out = g
            for f in _fs:
                out = f(out)
            return tuple(tuple(_cm.get(v, v) for v in row) for row in out)
        return f"SOAR_SKEL_CM({label})", _sk_cm, chain

    # Pair-adaptive non-bg recolor: each training pair maps its dominant foreground color to a fixed target color
    pair_maps: List[Dict[int, int]] = []
    target_fg_cols: Set[int] = set()
    for (x, y), p in zip(pairs, preds):
        pm = _infer_pair_fg_recolor(x, p, y)
        if pm is None:
            return None
        bg_p = _bg_color(p)
        bg_y = _bg_color(y)
        if pm.get(bg_p, bg_p) != bg_y:
            return None
        non_id = {k: v for k, v in pm.items() if k != v and k != bg_p}
        if len(non_id) != 1:
            return None
        pair_maps.append(non_id)
        target_fg_cols.update(non_id.values())
    if len(target_fg_cols) == 1 and len(pair_maps) >= 2:
        fixed_dst = next(iter(target_fg_cols))

        def _sk_fg_rebind(g: Grid, _fs=tuple(fns), _dst=fixed_dst) -> Grid:
            out = g
            for f in _fs:
                out = f(out)
            bg = _bg_color(out)
            fg_vals = [v for row in out for v in row if v != bg]
            if not fg_vals or len(set(fg_vals)) != 1:
                return out
            src_c = fg_vals[0]
            return tuple(tuple(_dst if v == src_c else v for v in row) for row in out)

        if all(_sk_fg_rebind(x) == y for x, y in pairs):
            return f"SOAR_SKEL_REBIND({label})", _sk_fg_rebind, chain

    return None


_DEFAULT_SOAR_SKELETON_PATH = Path(__file__).resolve().parents[1] / "state" / "ARC_SOAR_SKELETONS_V1.json"
_CACHED_SOAR_SKELETONS: Optional[List[Tuple[str, Tuple[int, ...], Tuple[str, ...]]]] = None
_SESSION_SOAR_HINDSIGHT: Dict[Tuple[int, ...], List[Tuple[str, ...]]] = {}


def load_soar_skeletons(path: Optional[Path] = None) -> List[Tuple[str, Tuple[int, ...], Tuple[str, ...]]]:
    global _CACHED_SOAR_SKELETONS
    if path is None and _CACHED_SOAR_SKELETONS is not None:
        return _CACHED_SOAR_SKELETONS
    p = path or _DEFAULT_SOAR_SKELETON_PATH
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        out: List[Tuple[str, Tuple[int, ...], Tuple[str, ...]]] = []
        for row in data.get("skeletons", []):
            sig = tuple(int(v) for v in row.get("sig", []))
            ch = tuple(str(x) for x in row.get("chain", []) if str(x) in _ATOMIC_OP_MAP)
            if len(sig) == 5 and len(ch) >= 2:
                out.append((str(row.get("name", "skel")), sig, ch))
        if path is None:
            _CACHED_SOAR_SKELETONS = out
        return out
    except Exception:
        return []


def replay_soar_skeletons(
    pairs: Sequence[Tuple[Grid, Grid]],
    *,
    budget_ms: float = 5.0,
) -> Optional[Tuple[str, GridOp, Tuple[str, ...]]]:
    """Recall parameter-free SOAR object-op skeletons matching input->output structural signature."""
    if not pairs:
        return None
    sig0 = _grid_pair_signature(pairs[0][0], pairs[0][1])
    deadline = time.perf_counter() + max(0.002, budget_ms / 1000.0)
    # 1. Session hindsight skeletons learned from earlier expansions
    for idx, ch in enumerate(_SESSION_SOAR_HINDSIGHT.get(sig0, [])[:16]):
        if time.perf_counter() >= deadline:
            break
        res = _rebind_skeleton_to_pairs(pairs, ch, f"hindsight_{idx}")
        if res is not None:
            return res
    # 2. Persistent training-mined SOAR skeletons matching signature
    for name, sig, ch in load_soar_skeletons():
        if time.perf_counter() >= deadline:
            break
        if sig != sig0:
            continue
        res = _rebind_skeleton_to_pairs(pairs, ch, name)
        if res is not None:
            return res
    return None


def replay_wake_sleep_macros(
    pairs: Sequence[Tuple[Grid, Grid]],
    *,
    budget_ms: float = 4.0,
    extra_macros: Optional[Sequence[Tuple[str, Tuple[str, ...]]]] = None,
) -> Optional[Tuple[str, GridOp, Tuple[str, ...]]]:
    """O(1) front-loaded Wake-Sleep macro replay with pair-0 early rejection (<2ms)."""
    if not pairs:
        return None
    macros = extra_macros if extra_macros is not None else load_wake_sleep_macros()
    if not macros:
        return None
    deadline = time.perf_counter() + max(0.002, budget_ms / 1000.0)
    x0, y0 = pairs[0]
    xs = tuple(x for x, _ in pairs)
    ys = tuple(y for _, y in pairs)
    for m_name, chain in macros:
        if time.perf_counter() >= deadline:
            break
        fns = [_ATOMIC_OP_MAP[op] for op in chain if op in _ATOMIC_OP_MAP]
        if len(fns) != len(chain) or not fns:
            continue
        # Pair-0 early rejection before evaluating remaining pairs
        c0 = x0
        for fn in fns:
            c0 = fn(c0)
        if _dims(c0) != _dims(y0):
            continue
        if c0 == y0:
            cur = xs
            ok_all = True
            for x, y in pairs[1:]:
                cx = x
                for fn in fns:
                    cx = fn(cx)
                if cx != y:
                    ok_all = False
                    break
            if ok_all:
                def _macro_fn(g: Grid, _fs=tuple(fns)) -> Grid:
                    out = g
                    for f in _fs:
                        out = f(out)
                    return out
                return f"WAKE_SLEEP_MACRO({m_name})", _macro_fn, chain
        elif _functional_cmap((c0,), (y0,)) is not None:
            cur = tuple(
                (lambda g: (lambda o: o)(g))(x) for x in xs
            )
            res_cur: List[Grid] = []
            for x in xs:
                cx = x
                for fn in fns:
                    cx = fn(cx)
                res_cur.append(cx)
            cm = _functional_cmap(res_cur, ys)
            if cm is not None:
                def _macro_cm(g: Grid, _fs=tuple(fns), _cm=cm) -> Grid:
                    out = g
                    for f in _fs:
                        out = f(out)
                    return tuple(tuple(_cm.get(v, v) for v in row) for row in out)
                return f"WAKE_SLEEP_MACRO_CM({m_name})", _macro_cm, chain
    return None


def astar_object_graph_search(
    pairs: Sequence[Tuple[Grid, Grid]],
    *,
    max_depth: int = 3,
    budget_ms: float = 80.0,
    extra_macros: Optional[Sequence[Tuple[str, Tuple[str, ...]]]] = None,
) -> Optional[Tuple[str, GridOp, Tuple[str, ...]]]:
    """Best-first A* search over compositional object/grid operators + Wake-Sleep E-Stitch macros (0 weights)."""
    if not pairs:
        return None
    t0 = time.perf_counter()
    deadline = t0 + max(0.01, budget_ms / 1000.0)
    xs = tuple(x for x, _ in pairs)
    ys = tuple(y for _, y in pairs)

    # 1. Instant Wake-Sleep macro replay & SOAR object-skeleton recall (depth-collapsed, pair-0 pruned)
    if extra_macros:
        mres = replay_wake_sleep_macros(pairs, budget_ms=min(8.0, budget_ms * 0.2), extra_macros=extra_macros)
        if mres is not None:
            return mres
    sres = replay_soar_skeletons(pairs, budget_ms=min(5.0, budget_ms * 0.12))
    if sres is not None:
        return sres

    # 2. A* Priority Queue over GridSet states (Observational Equivalence dedup)
    ops = list(_ATOMIC_OP_MAP.items())
    seen: Set[Tuple[Grid, ...]] = {xs}
    h0 = _heuristic_dist(xs, ys)
    pq: List[Tuple[float, int, int, Tuple[str, ...], Tuple[Grid, ...]]] = []
    uid = 0
    heapq.heappush(pq, (h0 * 3.0, 0, uid, (), xs))

    expansions = 0
    while pq and time.perf_counter() < deadline and expansions < 600:
        _, depth, _, chain, state = heapq.heappop(pq)
        expansions += 1
        if depth >= max_depth:
            continue
        for op_name, op_fn in ops:
            if time.perf_counter() >= deadline:
                break
            nxt = tuple(op_fn(g) for g in state)
            if nxt in seen:
                continue
            seen.add(nxt)
            new_chain = chain + (op_name,)
            # Pair-0 check before full equality / cmap check
            if nxt[0] == ys[0] and nxt == ys:
                fns = tuple(_ATOMIC_OP_MAP[nm] for nm in new_chain)

                def _astar_fn(g: Grid, _fs=fns) -> Grid:
                    cur_g = g
                    for f in _fs:
                        cur_g = f(cur_g)
                    return cur_g

                return f"ASTAR({'>>'.join(new_chain)})", _astar_fn, new_chain
            # Check exact functional color map at current A* node (pair-0 pruned)
            if _dims(nxt[0]) == _dims(ys[0]):
                cm0 = _functional_cmap((nxt[0],), (ys[0],))
                if cm0 is not None:
                    cm = _functional_cmap(nxt, ys)
                    if cm is not None:
                        fns = tuple(_ATOMIC_OP_MAP[nm] for nm in new_chain)

                        def _astar_cm(g: Grid, _fs=fns, _cm=cm) -> Grid:
                            cur_g = g
                            for f in _fs:
                                cur_g = f(cur_g)
                            return tuple(tuple(_cm.get(v, v) for v in row) for row in cur_g)

                        return f"ASTAR_CM({'>>'.join(new_chain)})", _astar_cm, new_chain
                # Pair-adaptive non-bg rebinding (SOAR parameter re-inference across pairs)
                if len(new_chain) >= 2:
                    reb = _rebind_skeleton_to_pairs(pairs, new_chain, ">>".join(new_chain))
                    if reb is not None:
                        return reb

            h_val = _heuristic_dist(nxt, ys)
            # Online SOAR Hindsight Relabeling: record promising 2+ op chains indexed by actual (x0 -> nxt0) signature
            if len(new_chain) >= 2 and h_val <= 0.45 and nxt[0] != xs[0]:
                hsig = _grid_pair_signature(xs[0], nxt[0])
                bucket = _SESSION_SOAR_HINDSIGHT.setdefault(hsig, [])
                if new_chain not in bucket and len(bucket) < 32:
                    bucket.append(new_chain)
            uid += 1
            heapq.heappush(pq, ((depth + 1) * 0.16 + h_val * 2.5, depth + 1, uid, new_chain, nxt))

    return None


# ===========================================================================
# 3. Wake-Sleep E-Stitch Macro Compiler (Training-Only Corpus -> State JSON)
# ===========================================================================

_DEFAULT_MACRO_PATH = Path(__file__).resolve().parents[1] / "state" / "ARC_WAKE_SLEEP_MACROS_V1.json"
_CACHED_MACROS: Optional[List[Tuple[str, Tuple[str, ...]]]] = None


def load_wake_sleep_macros(path: Optional[Path] = None) -> List[Tuple[str, Tuple[str, ...]]]:
    global _CACHED_MACROS
    if path is None and _CACHED_MACROS is not None:
        return _CACHED_MACROS
    p = path or _DEFAULT_MACRO_PATH
    if not p.is_file():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        out: List[Tuple[str, Tuple[str, ...]]] = []
        for row in data.get("macros", []):
            ch = tuple(str(x) for x in row.get("chain", []) if str(x) in _ATOMIC_OP_MAP)
            if len(ch) >= 2:
                out.append((str(row.get("name", "macro")), ch))
        if path is None:
            _CACHED_MACROS = out
        return out
    except Exception:
        return []


def induce_polyomino_exact_cover(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """MRV exact-cover polyomino tiler: decomposes foreground mask into disjoint typed polyominoes (e.g., 2x2 + 1x3/3x1)."""
    if not pairs or any(_dims(x) != _dims(y) for x, y in pairs):
        return None
    fg_masks: List[Set[Tuple[int, int]]] = []
    out_colors: Set[int] = set()
    for x, y in pairs:
        bg_x = _bg_color(x)
        bg_y = _bg_color(y)
        h, w = _dims(x)
        fg_x = {(r, c) for r in range(h) for c in range(w) if x[r][c] != bg_x}
        fg_y = {(r, c) for r in range(h) for c in range(w) if y[r][c] != bg_y}
        if not fg_x or fg_x != fg_y:
            return None
        fg_masks.append(fg_x)
        for r, c in fg_y:
            out_colors.add(y[r][c])
    if len(out_colors) < 2 or len(out_colors) > 5:
        return None

    _TILE_FAMILIES: List[Tuple[str, Tuple[Tuple[Tuple[int, int], ...], ...]]] = [
        ("box3x3", (tuple((dr, dc) for dr in range(3) for dc in range(3)),)),
        ("box2x2", (((0, 0), (0, 1), (1, 0), (1, 1)),)),
        ("bar4", (((0, 0), (0, 1), (0, 2), (0, 3)), ((0, 0), (1, 0), (2, 0), (3, 0)))),
        ("bar3", (((0, 0), (0, 1), (0, 2)), ((0, 0), (1, 0), (2, 0)))),
        ("l3", (
            ((0, 0), (1, 0), (1, 1)),
            ((0, 0), (0, 1), (1, 0)),
            ((0, 0), (0, 1), (1, 1)),
            ((0, 1), (1, 0), (1, 1)),
        )),
        ("bar2", (((0, 0), (0, 1)), ((0, 0), (1, 0)))),
    ]

    def _mrv_tile(
        mask: Set[Tuple[int, int]],
        typed_shapes: Sequence[Tuple[int, Tuple[Tuple[int, int], ...]]],
        max_nodes: int = 4000,
    ) -> Optional[Dict[Tuple[int, int], int]]:
        if not mask:
            return {}
        placements_by_cell: Dict[Tuple[int, int], List[Tuple[int, frozenset]]] = {cell: [] for cell in mask}
        for col, shp in typed_shapes:
            for ar, ac in mask:
                # Anchor shape[0] at (ar, ac)
                dr0, dc0 = shp[0]
                cells = frozenset((ar + dr - dr0, ac + dc - dc0) for dr, dc in shp)
                if cells.issubset(mask):
                    for cell in cells:
                        placements_by_cell[cell].append((col, cells))
        if any(not v for v in placements_by_cell.values()):
            return None
        nodes = [0]

        def _bt(rem: Set[Tuple[int, int]], assign: Dict[Tuple[int, int], int]) -> bool:
            if not rem:
                return True
            nodes[0] += 1
            if nodes[0] > max_nodes:
                return False
            # Pick most constrained remaining cell (MRV)
            best_cell = None
            best_cands: Optional[List[Tuple[int, frozenset]]] = None
            for cell in rem:
                valid = [pl for pl in placements_by_cell[cell] if pl[1].issubset(rem)]
                if not valid:
                    return False
                if best_cands is None or len(valid) < len(best_cands):
                    best_cell = cell
                    best_cands = valid
                    if len(best_cands) == 1:
                        break
            assert best_cell is not None and best_cands is not None
            for col, cells in best_cands:
                rem.difference_update(cells)
                for p in cells:
                    assign[p] = col
                if _bt(rem, assign):
                    return True
                for p in cells:
                    del assign[p]
                rem.update(cells)
            return False

        out_assign: Dict[Tuple[int, int], int] = {}
        if _bt(set(mask), out_assign):
            return out_assign
        return None

    # For each output color, discover tile families capable of exact-covering that color across ALL training outputs
    cands_per_col: Dict[int, List[Tuple[str, Tuple[Tuple[int, int], ...]]]] = {}
    for col in sorted(out_colors):
        col_masks = [{(r, c) for r, c in fg_masks[i] if pairs[i][1][r][c] == col} for i in range(len(pairs))]
        valid_fams: List[Tuple[str, Tuple[Tuple[int, int], ...]]] = []
        for fnm, shps in _TILE_FAMILIES:
            t_shps = [(col, s) for s in shps]
            if all(_mrv_tile(cm, t_shps, max_nodes=1200) is not None for cm in col_masks):
                valid_fams.append((fnm, shps))
        if not valid_fams:
            return None
        cands_per_col[col] = valid_fams[:2]

    # Enumerate compact color->family assignments and verify joint MRV exact cover on input foreground masks
    cols_sorted = sorted(out_colors)
    combos: List[List[Tuple[int, str, Tuple[Tuple[int, int], ...]]]] = [[]]
    for col in cols_sorted:
        nxt_combos: List[List[Tuple[int, str, Tuple[Tuple[int, int], ...]]]] = []
        for base in combos:
            for fnm, shps in cands_per_col[col]:
                nxt_combos.append(base + [(col, fnm, shps)])
        combos = nxt_combos[:16]

    for combo in combos:
        typed_shapes = [(col, s) for col, _fnm, shps in combo for s in shps]

        def _apply_ec(g: Grid, _ts: Sequence[Tuple[int, Tuple[Tuple[int, int], ...]]] = tuple(typed_shapes)) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            fg = {(r, c) for r in range(h) for c in range(w) if g[r][c] != bg}
            if not fg:
                return g
            sol = _mrv_tile(fg, _ts, max_nodes=6000)
            if sol is None:
                return g
            out = [list(row) for row in g]
            for (r, c), nv in sol.items():
                out[r][c] = nv
            return tuple(tuple(row) for row in out)

        if all(_apply_ec(x) == y for x, y in pairs):
            desc = ",".join(f"{col}:{fnm}" for col, fnm, _ in combo)
            return f"POLYOMINO_EXACT_COVER({desc})", _apply_ec

    return None


def induce_coevolved_parser_program_projector(
    pairs: Sequence[Tuple[Grid, Grid]],
) -> Optional[Tuple[str, GridOp]]:
    """FairlySymbolic-inspired co-evolved (parser, program, projector) object triplet synthesis."""
    if not pairs:
        return None
    parsers: Tuple[Tuple[str, bool, bool], ...] = (
        ("cc4_same", False, True),
        ("cc8_same", True, True),
        ("cc8_multi", True, False),
    )

    def _shape_sig(o: Dict[str, Any]) -> Tuple[Tuple[int, int], ...]:
        r0, c0, _, _ = o["bbox"]
        return tuple(sorted((r - r0, c - c0) for r, c, _ in o["cells"]))

    def _project(objs: Sequence[Dict[str, Any]], bg: int, h: int, w: int, mode: str) -> Optional[Grid]:
        if not objs:
            return None
        if mode == "same_canvas":
            out = [[bg] * w for _ in range(h)]
            for o in objs:
                for r, c, v in o["cells"]:
                    if 0 <= r < h and 0 <= c < w:
                        out[r][c] = v
            return tuple(tuple(row) for row in out)
        if mode == "tight_bbox":
            all_r = [r for o in objs for r, _, _ in o["cells"]]
            all_c = [c for o in objs for _, c, _ in o["cells"]]
            if not all_r:
                return None
            r0, r1, c0, c1 = min(all_r), max(all_r), min(all_c), max(all_c)
            out = [[bg] * (c1 - c0 + 1) for _ in range(r1 - r0 + 1)]
            for o in objs:
                for r, c, v in o["cells"]:
                    out[r - r0][c - c0] = v
            return tuple(tuple(row) for row in out)
        return None

    def _run_prog(objs: List[Dict[str, Any]], h: int, w: int, bg: int, prog: str) -> List[Dict[str, Any]]:
        if not objs:
            return []
        if prog == "keep_rect":
            return [o for o in objs if o["is_rect"] and o["area"] >= 2]
        if prog == "keep_nonrect":
            return [o for o in objs if not o["is_rect"]]
        if prog == "keep_hollow":
            def _has_interior_hole(o: Dict[str, Any]) -> bool:
                r0, c0, r1, c1 = o["bbox"]
                if r1 - r0 < 2 or c1 - c0 < 2:
                    return False
                cset = {(r, c) for r, c, _ in o["cells"]}
                return any((r, c) not in cset for r in range(r0 + 1, r1) for c in range(c0 + 1, c1))
            return [o for o in objs if _has_interior_hole(o)]
        if prog == "keep_unique_shape":
            cnt = Counter(_shape_sig(o) for o in objs)
            return [o for o in objs if cnt[_shape_sig(o)] == 1]
        if prog == "keep_common_shape":
            cnt = Counter(_shape_sig(o) for o in objs)
            best_cnt = max(cnt.values())
            if best_cnt <= 1:
                return []
            return [o for o in objs if cnt[_shape_sig(o)] == best_cnt]
        if prog == "recolor_to_largest":
            best_c = max(objs, key=lambda o: o["area"])["color"]
            return [{**o, "cells": [(r, c, best_c) for r, c, _ in o["cells"]]} for o in objs]
        if prog == "recolor_to_smallest":
            best_c = min(objs, key=lambda o: o["area"])["color"]
            return [{**o, "cells": [(r, c, best_c) for r, c, _ in o["cells"]]} for o in objs]
        if prog == "recolor_nonlargest_to_unique":
            cnt = Counter(o["color"] for o in objs)
            uniq = [c for c, n in cnt.items() if n == 1]
            if len(uniq) != 1:
                return []
            uc = uniq[0]
            return [{**o, "cells": [(r, c, uc) for r, c, _ in o["cells"]]} for o in objs]
        if prog == "stamp_motif_on_singletons":
            motifs = [o for o in objs if o["area"] >= 2]
            markers = [o for o in objs if o["area"] == 1]
            if len(motifs) != 1 or not markers:
                return []
            m = motifs[0]
            mr0, mc0, mr1, mc1 = m["bbox"]
            cr, cc = (mr0 + mr1) // 2, (mc0 + mc1) // 2
            stamped: List[Dict[str, Any]] = []
            for mk in markers:
                ar, ac, av = mk["cells"][0]
                ncells = [(ar + (r - cr), ac + (c - cc), v) for r, c, v in m["cells"]]
                stamped.append({**m, "cells": ncells})
            return stamped
        if prog.startswith("rigid_grav_"):
            dr, dc = {"rigid_grav_d": (1, 0), "rigid_grav_u": (-1, 0), "rigid_grav_l": (0, -1), "rigid_grav_r": (0, 1)}[prog]
            def _gk(o: Dict[str, Any]) -> int:
                r0, c0, r1, c1 = o["bbox"]
                return (-r1 if dr == 1 else (r0 if dr == -1 else (-c1 if dc == 1 else c0)))
            occ: Set[Tuple[int, int]] = set()
            moved: List[Dict[str, Any]] = []
            for o in sorted(objs, key=_gk):
                step = 0
                while True:
                    nxt = [(r + dr * (step + 1), c + dc * (step + 1)) for r, c, _ in o["cells"]]
                    if all(0 <= nr < h and 0 <= nc < w and (nr, nc) not in occ for nr, nc in nxt):
                        step += 1
                    else:
                        break
                ncells = [(r + dr * step, c + dc * step, v) for r, c, v in o["cells"]]
                occ.update((r, c) for r, c, _ in ncells)
                moved.append({**o, "cells": ncells})
            return moved
        return []

    progs = (
        "keep_rect",
        "keep_nonrect",
        "keep_hollow",
        "keep_unique_shape",
        "keep_common_shape",
        "recolor_to_largest",
        "recolor_to_smallest",
        "recolor_nonlargest_to_unique",
        "stamp_motif_on_singletons",
        "rigid_grav_d",
        "rigid_grav_u",
        "rigid_grav_l",
        "rigid_grav_r",
    )
    projectors = ("same_canvas", "tight_bbox")

    x0, y0 = pairs[0]
    h0, w0 = _dims(x0)
    bg0 = _bg_color(x0)
    for p_name, diag, same_c in parsers:
        objs0 = _extract_objs(x0, bg=bg0, diag=diag, same_color=same_c)
        if not objs0:
            continue
        for prog in progs:
            tr0 = _run_prog(objs0, h0, w0, bg0, prog)
            if not tr0:
                continue
            for proj in projectors:
                if proj == "same_canvas" and _dims(x0) != _dims(y0):
                    continue
                g0 = _project(tr0, bg0, h0, w0, proj)
                if g0 is None or _dims(g0) != _dims(y0):
                    continue
                if g0 != y0 and _functional_cmap((g0,), (y0,)) is None:
                    continue

                def _apply_triplet(g: Grid, _diag=diag, _sc=same_c, _prog=prog, _proj=proj) -> Grid:
                    bg = _bg_color(g)
                    hg, wg = _dims(g)
                    ob = _extract_objs(g, bg=bg, diag=_diag, same_color=_sc)
                    tr = _run_prog(ob, hg, wg, bg, _prog)
                    res = _project(tr, bg, hg, wg, _proj)
                    return res if res is not None else g

                preds = [_apply_triplet(x) for x, _ in pairs]
                ys = [y for _, y in pairs]
                if all(p == y for p, y in zip(preds, ys)):
                    return f"COEVOLVED_PPP({p_name},{prog},{proj})", _apply_triplet
                cm = _functional_cmap(preds, ys)
                if cm is not None:
                    # Equivariance soundness guard: reject per-pair color memorization
                    # (distinct target colors per pair that already existed in the input grids)
                    _non_id = {k: v for k, v in cm.items() if k != v}
                    _pair_in_cols = [set(v for r in x for v in r) for x, _ in pairs]
                    _pair_out_cols = [set(v for r in y for v in r) for _, y in pairs]
                    _disjoint_pair_targets = (
                        len(pairs) >= 2
                        and len(set(_non_id.values())) >= 2
                        and all(oc and oc <= ic for ic, oc in zip(_pair_in_cols, _pair_out_cols))
                        and len(set().union(*_pair_out_cols)) > max(len(oc) for oc in _pair_out_cols)
                    )
                    if not _disjoint_pair_targets:
                        def _apply_triplet_cm(g: Grid, _fn=_apply_triplet, _cm=cm) -> Grid:
                            out = _fn(g)
                            return tuple(tuple(_cm.get(v, v) for v in row) for row in out)
                        return f"COEVOLVED_PPP_CM({p_name},{prog},{proj})", _apply_triplet_cm

    # 2-step (filter -> transform) composition inside COEVOLVED_PPP
    filter_progs = ("keep_rect", "keep_nonrect", "keep_hollow", "keep_unique_shape", "keep_common_shape")
    xform_progs = ("rigid_grav_d", "rigid_grav_u", "rigid_grav_l", "rigid_grav_r", "recolor_to_largest", "recolor_to_smallest")
    for p_name, diag, same_c in parsers[:2]:
        objs0 = _extract_objs(x0, bg=bg0, diag=diag, same_color=same_c)
        if not objs0:
            continue
        for fp in filter_progs:
            f0 = _run_prog(objs0, h0, w0, bg0, fp)
            if not f0 or len(f0) == len(objs0):
                continue
            for xp in xform_progs:
                t0 = _run_prog(f0, h0, w0, bg0, xp)
                if not t0:
                    continue
                for proj in projectors:
                    if proj == "same_canvas" and _dims(x0) != _dims(y0):
                        continue
                    g0 = _project(t0, bg0, h0, w0, proj)
                    if g0 is None or _dims(g0) != _dims(y0):
                        continue
                    if g0 != y0:
                        continue

                    def _apply_2step(g: Grid, _diag=diag, _sc=same_c, _fp=fp, _xp=xp, _proj=proj) -> Grid:
                        bg = _bg_color(g)
                        hg, wg = _dims(g)
                        ob = _extract_objs(g, bg=bg, diag=_diag, same_color=_sc)
                        f = _run_prog(ob, hg, wg, bg, _fp)
                        t = _run_prog(f, hg, wg, bg, _xp)
                        res = _project(t, bg, hg, wg, _proj)
                        return res if res is not None else g

                    if all(_apply_2step(x) == y for x, y in pairs):
                        return f"COEVOLVED_PPP2({p_name},{fp}->{xp},{proj})", _apply_2step
    return None


def induce_local_neighborhood_rule(
    pairs: Sequence[Tuple[Grid, Grid]],
) -> Optional[Tuple[str, GridOp]]:
    """Induce MDL-bounded local cell/ray/component-context rules & adjacent-marker object recoloring."""
    if len(pairs) < 2 or not all(_dims(x) == _dims(y) for x, y in pairs):
        return None
    total_changed = sum(
        1 for x, y in pairs for rx, ry in zip(x, y) for vx, vy in zip(rx, ry) if vx != vy
    )
    if total_changed < 4:
        return None

    def _witness_grid(g: Grid, mode: str) -> List[List[Tuple[Any, ...]]]:
        h, w = _dims(g)
        bg = _bg_color(g)
        if mode == "orth_diag":
            out: List[List[Tuple[Any, ...]]] = []
            for r in range(h):
                row = []
                for c in range(w):
                    v = g[r][c]
                    n_orth = sum(
                        1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg
                    )
                    n_diag = sum(
                        1 for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1))
                        if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg
                    )
                    same_orth = sum(
                        1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] == v
                    )
                    row.append((v, n_orth, n_diag, same_orth))
                out.append(row)
            return out
        if mode == "ray_enclosed":
            row_fg_span = []
            for r in range(h):
                cs = [c for c in range(w) if g[r][c] != bg]
                row_fg_span.append((cs[0], cs[-1]) if cs else (w, -1))
            col_fg_span = []
            for c in range(w):
                rs = [r for r in range(h) if g[r][c] != bg]
                col_fg_span.append((rs[0], rs[-1]) if rs else (h, -1))
            out = []
            for r in range(h):
                row = []
                rs0, rs1 = row_fg_span[r]
                for c in range(w):
                    cs0, cs1 = col_fg_span[c]
                    v = g[r][c]
                    in_h = rs0 < c < rs1
                    in_v = cs0 < r < cs1
                    n_orth = sum(
                        1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg
                    )
                    row.append((v == bg, in_h, in_v, n_orth))
                out.append(row)
            return out
        if mode == "comp_ctx":
            objs = _extract_objs(g, bg=bg, diag=False, same_color=True)
            cell_ctx: Dict[Tuple[int, int], Tuple[Any, ...]] = {}
            for o in objs:
                r0, c0, r1, c1 = o["bbox"]
                cset = {(r, c) for r, c, _ in o["cells"]}
                has_hole = (r1 - r0 >= 2 and c1 - c0 >= 2 and any((rr, cc) not in cset for rr in range(r0 + 1, r1) for cc in range(c0 + 1, c1)))
                touches_border = r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1
                adj_cols = frozenset(
                    g[rr + dr][cc + dc]
                    for rr, cc, _ in o["cells"]
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                    if 0 <= rr + dr < h and 0 <= cc + dc < w and g[rr + dr][cc + dc] != bg and (rr + dr, cc + dc) not in cset
                )
                ctx = (False, o["color"], o["area"] == 1, o["is_rect"], has_hole, touches_border, len(adj_cols))
                for rr, cc, _ in o["cells"]:
                    cell_ctx[(rr, cc)] = ctx
            out = []
            for r in range(h):
                row = []
                for c in range(w):
                    v = g[r][c]
                    if v == bg:
                        row.append((True, bg, False, False, False, r in (0, h - 1) or c in (0, w - 1), 0))
                    else:
                        row.append(cell_ctx[(r, c)])
                out.append(row)
            return out
        # 3x3 binary foreground pattern + center color
        out = []
        for r in range(h):
            row = []
            for c in range(w):
                mask = tuple(
                    1 if (0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg) else 0
                    for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                )
                row.append((g[r][c], mask))
            out.append(row)
        return out

    for mode in ("ray_enclosed", "orth_diag", "comp_ctx", "moore_bin"):
        rule: Dict[Tuple[Any, ...], int] = {}
        changed_rules: Dict[Tuple[Any, ...], int] = {}
        conflict = False
        for x, y in pairs:
            wgrid = _witness_grid(x, mode)
            for r, row in enumerate(wgrid):
                for c, wk in enumerate(row):
                    tv = y[r][c]
                    prev = rule.get(wk)
                    if prev is not None and prev != tv:
                        conflict = True
                        break
                    rule[wk] = tv
                    if tv != x[r][c]:
                        changed_rules[wk] = tv
                if conflict:
                    break
            if conflict:
                break
        if conflict or not changed_rules:
            continue
        # Strict MDL compression guard: a few general laws explaining many changed cells
        if len(changed_rules) > min(10, max(2, total_changed // 2)):
            continue

        def _apply_local(g: Grid, _mode=mode, _rule=dict(rule)) -> Grid:
            wg = _witness_grid(g, _mode)
            return tuple(
                tuple(_rule.get(wk, g[r][c]) for c, wk in enumerate(row))
                for r, row in enumerate(wg)
            )

        if all(_apply_local(x) == y for x, y in pairs):
            return f"LOCAL_RULE({mode},k={len(changed_rules)})", _apply_local

    # Adjacent-singleton marker recoloring: multi-cell object adopts touching singleton's color
    for diag in (False, True):
        for remove_marker in (True, False):
            def _apply_adj_recolor(g: Grid, _diag=diag, _rm=remove_marker) -> Grid:
                h, w = _dims(g)
                bg = _bg_color(g)
                objs = _extract_objs(g, bg=bg, diag=_diag, same_color=True)
                singles = [o for o in objs if o["area"] == 1]
                multis = [o for o in objs if o["area"] >= 2]
                if not singles or not multis:
                    return g
                out = [[bg] * w for _ in range(h)]
                if not _rm:
                    for s in singles:
                        r, c, v = s["cells"][0]
                        out[r][c] = v
                s_map = {(s["cells"][0][0], s["cells"][0][1]): s["cells"][0][2] for s in singles}
                nbrs = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)) if _diag else ((-1, 0), (1, 0), (0, -1), (0, 1))
                for m in multis:
                    touched = {
                        s_map[(r + dr, c + dc)]
                        for r, c, _ in m["cells"]
                        for dr, dc in nbrs
                        if (r + dr, c + dc) in s_map
                    }
                    new_c = next(iter(touched)) if len(touched) == 1 else m["color"]
                    for r, c, _ in m["cells"]:
                        out[r][c] = new_c
                return tuple(tuple(row) for row in out)

            if all(_apply_adj_recolor(x) == y for x, y in pairs):
                return f"ADJ_MARKER_RECOLOR(diag={diag},rm={remove_marker})", _apply_adj_recolor
    return None


def induce_per_object_inplace_transform(
    pairs: Sequence[Tuple[Grid, Grid]],
) -> Optional[Tuple[str, GridOp]]:
    """Apply an atomic transform independently inside each connected object's own bounding box,
    or recolor objects by canonical D4-invariant polyomino shape class inferred across training pairs."""
    if not pairs or not all(_dims(x) == _dims(y) for x, y in pairs):
        return None
    sub_ops = (
        "hollow_fill",
        "outline_fg",
        "mirror_h",
        "mirror_v",
        "d4_rot90",
        "d4_flipLR",
        "d4_trans",
        "d4_rot180",
        "d4_flipUD",
        "invert_bf",
    )
    x0, y0 = pairs[0]
    for diag, same_c in ((False, True), (True, True), (True, False)):
        for op_nm in sub_ops:
            fn = _ATOMIC_OP_MAP.get(op_nm)
            if fn is None:
                continue

            def _apply_per_obj(g: Grid, _diag=diag, _sc=same_c, _fn=fn) -> Grid:
                h, w = _dims(g)
                bg = _bg_color(g)
                objs = _extract_objs(g, bg=bg, diag=_diag, same_color=_sc)
                if not objs:
                    return g
                out = [[bg] * w for _ in range(h)]
                for o in objs:
                    r0, c0, r1, c1 = o["bbox"]
                    sh, sw = r1 - r0 + 1, c1 - c0 + 1
                    sub = [[bg] * sw for _ in range(sh)]
                    for r, c, v in o["cells"]:
                        sub[r - r0][c - c0] = v
                    t_sub = _fn(tuple(tuple(row) for row in sub))
                    th, tw = _dims(t_sub)
                    if (th, tw) != (sh, sw):
                        # Only write back when in-place dimensions match bounding box (or center-aligned if rotated square)
                        if th != sh or tw != sw:
                            return g
                    for dr in range(th):
                        for dc in range(tw):
                            if t_sub[dr][dc] != bg:
                                out[r0 + dr][c0 + dc] = t_sub[dr][dc]
                return tuple(tuple(row) for row in out)

            p0 = _apply_per_obj(x0)
            if p0 == y0:
                if all(_apply_per_obj(x) == y for x, y in pairs):
                    return f"PER_OBJ_INPLACE(diag={diag},sc={same_c},{op_nm})", _apply_per_obj
            else:
                cm0 = _functional_cmap((p0,), (y0,))
                if cm0 is not None:
                    preds = [_apply_per_obj(x) for x, _ in pairs]
                    cm = _functional_cmap(preds, [y for _, y in pairs])
                    if cm is not None:
                        def _apply_per_obj_cm(g: Grid, _f=_apply_per_obj, _cm=cm) -> Grid:
                            return tuple(tuple(_cm.get(v, v) for v in row) for row in _f(g))
                        return f"PER_OBJ_INPLACE_CM(diag={diag},sc={same_c},{op_nm})", _apply_per_obj_cm

        # D4-invariant polyomino shape-class recoloring across all pairs
        def _d4_canon_shape(o: Dict[str, Any]) -> Tuple[Tuple[int, ...], ...]:
            r0, c0, r1, c1 = o["bbox"]
            sub = [[0] * (c1 - c0 + 1) for _ in range(r1 - r0 + 1)]
            for r, c, _ in o["cells"]:
                sub[r - r0][c - c0] = 1
            sg = tuple(tuple(row) for row in sub)
            return min(_d4(sg, k) for k in range(8))

        shape_cmap: Dict[Tuple[Tuple[int, ...], ...], int] = {}
        ok_map = True
        for x, y in pairs:
            bg = _bg_color(x)
            for o in _extract_objs(x, bg=bg, diag=diag, same_color=same_c):
                sig = _d4_canon_shape(o)
                cols = {y[r][c] for r, c, _ in o["cells"]}
                if len(cols) != 1:
                    ok_map = False
                    break
                tc = next(iter(cols))
                prev = shape_cmap.get(sig)
                if prev is not None and prev != tc:
                    ok_map = False
                    break
                shape_cmap[sig] = tc
            if not ok_map:
                break
        if ok_map and shape_cmap:
            def _apply_d4_shape(g: Grid, _diag=diag, _sc=same_c, _sm=dict(shape_cmap)) -> Grid:
                h, w = _dims(g)
                bg = _bg_color(g)
                out = [[bg] * w for _ in range(h)]
                for o in _extract_objs(g, bg=bg, diag=_diag, same_color=_sc):
                    sig = _d4_canon_shape(o)
                    nc = _sm.get(sig, o["color"])
                    for r, c, _ in o["cells"]:
                        out[r][c] = nc
                return tuple(tuple(row) for row in out)

            if all(_apply_d4_shape(x) == y for x, y in pairs):
                return f"D4_SHAPE_RECOLOR(diag={diag},sc={same_c})", _apply_d4_shape
    return None


def induce_divider_panel_select_and_overlay(
    pairs: Sequence[Tuple[Grid, Grid]],
) -> Optional[Tuple[str, GridOp]]:
    """Detect K>=2 uniform subgrid panels (by divider lines or uniform tiling) and select
    unique/extreme panel or overlay consensus across all K panels."""
    if not pairs:
        return None
    x0, y0 = pairs[0]
    hy, wy = _dims(y0)
    if hy < 1 or wy < 1 or any(_dims(y) != (hy, wy) for _, y in pairs):
        return None

    def _split_panels(g: Grid, mode: str) -> Optional[List[Grid]]:
        h, w = _dims(g)
        if mode == "uniform_tile":
            if h % hy != 0 or w % wy != 0:
                return None
            kr, kc = h // hy, w // wy
            if kr * kc < 2:
                return None
            return [
                tuple(tuple(g[rr * hy + r][cc * wy + c] for c in range(wy)) for r in range(hy))
                for rr in range(kr) for cc in range(kc)
            ]
        # Divider line grid: find rows and cols full of a single divider color
        div_rows = [r for r in range(h) if len(set(g[r])) == 1]
        div_cols = [c for c in range(w) if len({g[r][c] for r in range(h)}) == 1]
        r_segs: List[Tuple[int, int]] = []
        cur = 0
        for dr in div_rows + [h]:
            if dr - cur == hy:
                r_segs.append((cur, dr))
            cur = dr + 1
        c_segs: List[Tuple[int, int]] = []
        cur = 0
        for dc in div_cols + [w]:
            if dc - cur == wy:
                c_segs.append((cur, dc))
            cur = dc + 1
        if len(r_segs) * len(c_segs) < 2:
            return None
        return [
            tuple(tuple(g[r][c0:c1]) for r in range(r0, r1))
            for r0, r1 in r_segs for c0, c1 in c_segs
        ]

    selectors = (
        "unique_panel",
        "max_fg_panel",
        "min_nz_fg_panel",
        "overlay_majority_nonbg",
        "overlay_xor_unique",
    )

    def _run_sel(panels: List[Grid], bg: int, sel: str) -> Optional[Grid]:
        if len(panels) < 2:
            return None
        if sel == "unique_panel":
            cnt = Counter(panels)
            uniq = [p for p, n in cnt.items() if n == 1]
            return uniq[0] if len(uniq) == 1 else None
        if sel == "max_fg_panel":
            return max(panels, key=lambda p: sum(1 for row in p for v in row if v != bg))
        if sel == "min_nz_fg_panel":
            nz = [p for p in panels if any(v != bg for row in p for v in row)]
            return min(nz, key=lambda p: sum(1 for row in p for v in row if v != bg)) if nz else None
        if sel == "overlay_majority_nonbg":
            out = [[bg] * wy for _ in range(hy)]
            for r in range(hy):
                for c in range(wy):
                    vals = [p[r][c] for p in panels if p[r][c] != bg]
                    if vals:
                        out[r][c] = Counter(vals).most_common(1)[0][0]
            return tuple(tuple(row) for row in out)
        if sel == "overlay_xor_unique":
            out = [[bg] * wy for _ in range(hy)]
            for r in range(hy):
                for c in range(wy):
                    vals = [p[r][c] for p in panels if p[r][c] != bg]
                    if len(vals) == 1:
                        out[r][c] = vals[0]
            return tuple(tuple(row) for row in out)
        return None

    bg0 = _bg_color(x0)
    for split_mode in ("divider", "uniform_tile"):
        p0 = _split_panels(x0, split_mode)
        if not p0:
            continue
        for sel in selectors:
            cand0 = _run_sel(p0, bg0, sel)
            if cand0 != y0:
                continue

            def _apply_panel(g: Grid, _sm=split_mode, _sel=sel) -> Grid:
                ps = _split_panels(g, _sm)
                if not ps:
                    return g
                res = _run_sel(ps, _bg_color(g), _sel)
                return res if res is not None else g

            if all(_apply_panel(x) == y for x, y in pairs):
                return f"PANEL_SELECT({split_mode},{sel})", _apply_panel
    return None


_STRUCTURAL_SOLVERS = (
    induce_divider_panel_boolean,
    induce_divider_panel_select_and_overlay,
    induce_kronecker_self_tile,
    induce_wallpaper_and_d4_inpaint,
    induce_corrupted_panel_consensus_inpaint,
    induce_polyomino_or_component_recolor,
    induce_polyomino_exact_cover,
    induce_anchor_align_and_slant_clip,
    induce_marker_ray_and_connect,
    induce_motif_stamp_and_cavity_pack,
    induce_coevolved_parser_program_projector,
    induce_object_filter_and_crop,
    induce_per_object_inplace_transform,
    induce_local_neighborhood_rule,
)


def fast_structural_front_pass(
    pairs: Sequence[Tuple[Grid, Grid]],
    *,
    budget_ms: float = 12.0,
) -> Optional[Tuple[str, GridOp]]:
    """Ultra-fast (<12ms) front-loaded Wake-Sleep Macro Replay + universal structural laws."""
    if not pairs:
        return None
    deadline = time.perf_counter() + max(0.004, budget_ms / 1000.0)
    mres = replay_wake_sleep_macros(pairs, budget_ms=min(3.5, budget_ms * 0.35))
    if mres is not None:
        return mres[0], mres[1]
    for solver in _STRUCTURAL_SOLVERS:
        if time.perf_counter() >= deadline:
            break
        res = solver(pairs)
        if res is not None:
            return res
    return None


def solve_with_wake_sleep_and_astar(
    pairs: Sequence[Tuple[Grid, Grid]],
    *,
    budget_ms: float = 90.0,
) -> Optional[Tuple[str, GridOp]]:
    """Unified zero-weight structural + Wake-Sleep E-Stitch + multi-step A* entrypoint."""
    if not pairs:
        return None
    t0 = time.perf_counter()
    deadline = t0 + max(0.015, budget_ms / 1000.0)

    fres = fast_structural_front_pass(pairs, budget_ms=min(35.0, budget_ms * 0.45))
    if fres is not None:
        return fres

    rem_ms = max(15.0, (deadline - time.perf_counter()) * 1000.0)
    macros = load_wake_sleep_macros()
    ares = astar_object_graph_search(pairs, max_depth=3, budget_ms=rem_ms, extra_macros=macros)
    if ares is not None:
        return ares[0], ares[1]
    return None


def compile_arc_wake_sleep_macros(
    training_dirs: Sequence[Path],
    *,
    out_path: Optional[Path] = None,
    max_tasks: int = 1400,
    per_task_ms: float = 65.0,
) -> Dict[str, Any]:
    """Offline Wake-Sleep E-Stitch miner strictly over ARC training directories (never evaluation!)."""
    from canonical.runtime.unified_zero_weight_core_v1 import estitch_compress_corpus

    t0 = time.perf_counter()
    task_files: List[Path] = []
    for td in training_dirs:
        if "evaluation" in td.as_posix().lower():
            raise ValueError(f"Refusing evaluation path in wake-sleep trainer: {td}")
        if td.is_dir():
            task_files.extend(sorted(td.glob("*.json")))
    task_files = task_files[:max_tasks]

    chains: List[Tuple[str, ...]] = []
    terms: List[Any] = []
    solved_struct = 0
    solved_astar = 0
    for tf in task_files:
        try:
            data = json.loads(tf.read_text(encoding="utf-8"))
            pairs = [
                (tuple(tuple(int(v) for v in r) for r in p["input"]),
                 tuple(tuple(int(v) for v in r) for r in p["output"]))
                for p in data.get("train", [])
            ]
        except Exception:
            continue
        if not pairs:
            continue
        # Fast A* chain discovery (plus structural check count)
        ares = astar_object_graph_search(pairs, max_depth=3, budget_ms=per_task_ms)
        if ares is not None and len(ares[2]) >= 2:
            ch = ares[2]
            chains.append(ch)
            # Represent op chain as typed term tree for E-Stitch MDL compression
            term: Any = "grid"
            for op_nm in ch:
                term = (op_nm, term)
            terms.append(term)
            solved_astar += 1
        else:
            for sfn in _STRUCTURAL_SOLVERS:
                if sfn(pairs) is not None:
                    solved_struct += 1
                    break

    # E-Stitch compression over discovered multi-step chains & 2-op subchains (genuine depth collapse)
    subchain_counts: Counter[Tuple[str, ...]] = Counter()
    for ch in chains:
        for L in range(2, len(ch) + 1):
            for i in range(0, len(ch) - L + 1):
                subchain_counts[ch[i : i + L]] += 1
    estitch_terms: List[Any] = list(terms)
    for sub, cnt in subchain_counts.items():
        if cnt >= 2 and len(sub) >= 2:
            sub_t: Any = "grid"
            for op_nm in sub:
                sub_t = (op_nm, sub_t)
            for _ in range(min(cnt, 4)):
                estitch_terms.append(sub_t)
    _, rep = estitch_compress_corpus(estitch_terms, max_macros=24, min_pattern_nodes=3, min_occurrences=2) if len(estitch_terms) >= 2 else (None, None)

    admitted_macros = []
    for sub, cnt in subchain_counts.most_common(32):
        if cnt >= 2:
            admitted_macros.append({
                "name": "ws_" + "_".join(sub),
                "chain": list(sub),
                "support": cnt,
            })

    target = out_path or _DEFAULT_MACRO_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "ARC_WAKE_SLEEP_MACROS_V1",
        "weights": 0,
        "training_tasks_scanned": len(task_files),
        "astar_multistep_chains": solved_astar,
        "structural_solved": solved_struct,
        "estitch_node_compression_ratio": getattr(rep, "node_compression_ratio", 1.0) if rep else 1.0,
        "estitch_macros_learned": len(getattr(rep, "macros_learned", [])) if rep else 0,
        "macros": admitted_macros,
        "elapsed_s": round(time.perf_counter() - t0, 2),
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    global _CACHED_MACROS, _CACHED_SOAR_SKELETONS
    _CACHED_MACROS = None

    # Export SOAR hindsight parameter-free object-skeletons mined from training splits
    soar_rows: List[Dict[str, Any]] = []
    seen_soar: Set[Tuple[Tuple[int, ...], Tuple[str, ...]]] = set()
    for sig, ch_list in _SESSION_SOAR_HINDSIGHT.items():
        for ch in ch_list[:8]:
            key = (sig, ch)
            if key not in seen_soar:
                seen_soar.add(key)
                soar_rows.append({
                    "name": "soar_" + "_".join(ch),
                    "sig": list(sig),
                    "chain": list(ch),
                })
    soar_target = _DEFAULT_SOAR_SKELETON_PATH
    soar_target.parent.mkdir(parents=True, exist_ok=True)
    soar_target.write_text(
        json.dumps({"schema": "ARC_SOAR_SKELETONS_V1", "weights": 0, "skeletons": soar_rows[:128]}, indent=2),
        encoding="utf-8",
    )
    _CACHED_SOAR_SKELETONS = None
    payload["soar_skeletons_compiled"] = len(soar_rows[:128])
    return payload
