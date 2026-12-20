"""Zero-Weight Bottom-Up Observational Equivalence (OE) & Computed-Basis ARC Synthesizer.

Implements Iteration-3 `UCB-OSV` for discrete 2D grid transformations (0 neural weights,
0 task names, 0 network calls):
  1. Computed relational & topological basis extraction (bg color, 4/8-conn objects,
     holes/cavities, bounding boxes, divider lattices, periodic sub-blocks, point sequences).
  2. Compositional typed operators:
     - D4-parity & alternating-flip/rot180 tilings and subgrid Kronecker complements
     - 1D/2D minimal-period extrapolation across target dimensions
     - Arbitrary-divider-color lattice cell selection (min/max/unique color/count) + upscale,
       lattice same-color connection, and object/lattice summary packing
     - Predicate-gated object algebra (auto-induce invariant predicate separating modified
       from preserved objects across all train pairs -> universal object transform)
     - Repeated noisy sub-block consensus template denoising
     - Seeded interior flood into enclosing/same-color regions
     - Parallel periodic stripe/ray propagation & collinear point-sequence extrapolation
     - Corner-to-corner / scan-order compact object packing
  3. Bottom-up Observational Equivalence (OE) DAG search (`depth 1..3`) with Blake2b-16
     GridSet equivalence collapsing, Hamming+IoU+CC+MDL ranking, functional color bijection,
     and E-Stitch macro export.
"""

from __future__ import annotations

import hashlib
import time
from collections import Counter, deque
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

Grid = Tuple[Tuple[int, ...], ...]
GridOp = Callable[[Grid], Grid]


def _to_grid(g: Sequence[Sequence[int]]) -> Grid:
    return tuple(tuple(int(v) for v in row) for row in g)


def _to_list(g: Grid) -> List[List[int]]:
    return [list(r) for r in g]


def _dims(g: Grid) -> Tuple[int, int]:
    return (len(g), len(g[0])) if g and g[0] else (0, 0)


def _bg_color(g: Grid) -> int:
    if not g or not g[0]:
        return 0
    cnt = Counter(v for row in g for v in row)
    # Prefer 0 on ties (standard ARC background convention), otherwise modal color.
    best_c = max(cnt.values())
    if cnt.get(0, -1) == best_c:
        return 0
    return max(cnt.items(), key=lambda kv: (kv[1], -kv[0]))[0]


def _gridset_digest(grids: Sequence[Grid]) -> bytes:
    h = hashlib.blake2b(digest_size=16)
    for g in grids:
        r, c = _dims(g)
        h.update(bytes((r & 0xFF, c & 0xFF)))
        for row in g:
            h.update(bytes(v & 0xFF for v in row))
    return h.digest()


def _induce_color_bijection(preds: Sequence[Grid], targets: Sequence[Grid]) -> Optional[Dict[int, int]]:
    cmap: Dict[int, int] = {}
    used_vals: set[int] = set()
    for p, t in zip(preds, targets):
        if _dims(p) != _dims(t):
            return None
        for rp, rt in zip(p, t):
            for vp, vt in zip(rp, rt):
                prev = cmap.get(vp)
                if prev is None:
                    if vt in used_vals and vp != vt:
                        return None
                    cmap[vp] = vt
                    used_vals.add(vt)
                elif prev != vt:
                    return None
    if not cmap or all(k == v for k, v in cmap.items()):
        return None
    return cmap


def _apply_cmap(g: Grid, cmap: Mapping[int, int]) -> Grid:
    return tuple(tuple(cmap.get(v, v) for v in row) for row in g)


def _extract_components(g: Grid, *, bg: Optional[int] = None, diag: bool = False, same_color: bool = True) -> List[Dict[str, Any]]:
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
            touches_border = False
            while q:
                cr, cc = q.popleft()
                cv = g[cr][cc]
                cells.append((cr, cc, cv))
                if cr == 0 or cc == 0 or cr == h - 1 or cc == w - 1:
                    touches_border = True
                for dr, dc in nbrs:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc]:
                        nv = g[nr][nc]
                        if nv != bg and (not same_color or nv == v0):
                            vis[nr][nc] = True
                            q.append((nr, nc))
            rs = [x for x, _, _ in cells]
            cs = [y for _, y, _ in cells]
            r0, r1, c0, c1 = min(rs), max(rs), min(cs), max(cs)
            colors = {cv for _, _, cv in cells}
            # Count enclosed holes inside padded bounding box
            bh, bw = r1 - r0 + 3, c1 - c0 + 3
            box = [[0] * bw for _ in range(bh)]
            for cr, cc, _ in cells:
                box[cr - r0 + 1][cc - c0 + 1] = 1
            bvis = [[False] * bw for _ in range(bh)]
            holes = 0
            for br in range(bh):
                for bc in range(bw):
                    if box[br][bc] == 0 and not bvis[br][bc]:
                        bq = deque([(br, bc)])
                        bvis[br][bc] = True
                        border = False
                        while bq:
                            xr, xc = bq.popleft()
                            if xr == 0 or xc == 0 or xr == bh - 1 or xc == bw - 1:
                                border = True
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                nr, nc = xr + dr, xc + dc
                                if 0 <= nr < bh and 0 <= nc < bw and not bvis[nr][nc] and box[nr][nc] == 0:
                                    bvis[nr][nc] = True
                                    bq.append((nr, nc))
                        if not border:
                            holes += 1
            # Canonical relative shape mask (rotation/scale-preserving)
            rel_mask = frozenset((cr - r0, cc - c0) for cr, cc, _ in cells)
            objs.append(
                {
                    "cells": cells,
                    "pts": frozenset((cr, cc) for cr, cc, _ in cells),
                    "bbox": (r0, c0, r1, c1),
                    "bh": r1 - r0 + 1,
                    "bw": c1 - c0 + 1,
                    "area": len(cells),
                    "holes": holes,
                    "colors": frozenset(colors),
                    "color": next(iter(colors)) if len(colors) == 1 else -1,
                    "touches_border": touches_border,
                    "rel_mask": rel_mask,
                    "is_rect": len(cells) == (r1 - r0 + 1) * (c1 - c0 + 1),
                }
            )
    return objs


def _crop_nonbg(g: Grid) -> Grid:
    bg = _bg_color(g)
    pts = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v != bg]
    if not pts:
        return g
    r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
    c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
    return tuple(row[c0 : c1 + 1] for row in g[r0 : r1 + 1])


# ---------------------------------------------------------------------------
# Family 1: Alternating-Flip / D4-Parity Tiling & Subgrid Kronecker Families
# ---------------------------------------------------------------------------

def _tile_alt_rows_flip_h(g: Grid, ky: int, kx: int) -> Grid:
    h, w = _dims(g)
    if h == 0 or w == 0:
        return g
    out: List[Tuple[int, ...]] = []
    for br in range(ky):
        for r in range(h):
            row = g[r][::-1] if (br % 2 == 1) else g[r]
            out.append(row * kx)
    return tuple(out)


def _tile_alt_cols_flip_v(g: Grid, ky: int, kx: int) -> Grid:
    h, w = _dims(g)
    if h == 0 or w == 0:
        return g
    gv = g[::-1]
    out: List[Tuple[int, ...]] = []
    for _ in range(ky):
        for r in range(h):
            row_cells: List[int] = []
            for bc in range(kx):
                row_cells.extend(gv[r] if (bc % 2 == 1) else g[r])
            out.append(tuple(row_cells))
    return tuple(out)


def _tile_checker_flip(g: Grid, ky: int, kx: int) -> Grid:
    h, w = _dims(g)
    if h == 0 or w == 0:
        return g
    out: List[Tuple[int, ...]] = []
    for br in range(ky):
        for r in range(h):
            sr = h - 1 - r if (br % 2 == 1) else r
            row_cells: List[int] = []
            for bc in range(kx):
                row_cells.extend(g[sr][::-1] if ((br + bc) % 2 == 1) else g[sr])
            out.append(tuple(row_cells))
    return tuple(out)


def _kronecker_mask(g: Grid, *, invert: bool = False, alt_color: Optional[int] = None) -> Grid:
    h, w = _dims(g)
    if h == 0 or w == 0 or h * h > 30 or w * w > 30:
        return g
    bg = _bg_color(g)
    out = [[bg] * (w * w) for _ in range(h * h)]
    for br in range(h):
        for bc in range(w):
            v = g[br][bc]
            trigger = (v == bg) if invert else (v != bg)
            if not trigger:
                continue
            for ir in range(h):
                for ic in range(w):
                    sv = g[ir][ic]
                    if sv != bg:
                        out[br * h + ir][bc * w + ic] = alt_color if alt_color is not None else (sv if not invert else sv)
    return tuple(tuple(r) for r in out)


def _induce_tiling_and_kronecker(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    if not train_pairs:
        return None
    ratios: set[Tuple[int, int]] = set()
    square_kron = True
    for x, y in train_pairs:
        hx, wx = _dims(x)
        hy, wy = _dims(y)
        if hx == 0 or wx == 0 or hy % hx != 0 or wy % wx != 0:
            ratios.clear()
            break
        ratios.add((hy // hx, wy // wx))
        if hy != hx * hx or wy != wx * wx:
            square_kron = False
    if len(ratios) == 1:
        ky, kx = next(iter(ratios))
        if 1 <= ky <= 6 and 1 <= kx <= 6 and (ky > 1 or kx > 1):
            cands: List[Tuple[str, GridOp]] = [
                (f"TILE_ALT_ROWS_FLIPH({ky},{kx})", lambda g, _ky=ky, _kx=kx: _tile_alt_rows_flip_h(g, _ky, _kx)),
                (f"TILE_ALT_COLS_FLIPV({ky},{kx})", lambda g, _ky=ky, _kx=kx: _tile_alt_cols_flip_v(g, _ky, _kx)),
                (f"TILE_CHECKER_FLIP({ky},{kx})", lambda g, _ky=ky, _kx=kx: _tile_checker_flip(g, _ky, _kx)),
            ]
            if square_kron:
                cands.extend(
                    [
                        ("KRONECKER_STD", lambda g: _kronecker_mask(g, invert=False)),
                        ("KRONECKER_INVERTED", lambda g: _kronecker_mask(g, invert=True)),
                    ]
                )
            for name, fn in cands:
                try:
                    preds = [fn(x) for x, _ in train_pairs]
                    tgts = [y for _, y in train_pairs]
                    if preds == tgts:
                        return name, fn
                    cmap = _induce_color_bijection(preds, tgts)
                    if cmap is not None:
                        return f"{name}+CMAP", lambda g, _f=fn, _cm=dict(cmap): _apply_cmap(_f(g), _cm)
                except Exception:
                    continue
    return None


# ---------------------------------------------------------------------------
# Family 2: Minimal-Period 1D/2D Sequence Extrapolation (+ Color Map)
# ---------------------------------------------------------------------------

def _minimal_row_period(g: Grid) -> int:
    h = len(g)
    for p in range(1, h):
        if all(g[r] == g[r - p] for r in range(p, h)):
            return p
    return h


def _minimal_col_period(g: Grid) -> int:
    if not g or not g[0]:
        return 0
    w = len(g[0])
    for p in range(1, w):
        if all(row[c] == row[c - p] for row in g for c in range(p, w)):
            return p
    return w


def _induce_periodic_extrapolation(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    if not train_pairs or not any(_dims(y) != _dims(x) for x, y in train_pairs):
        return None
    fixed_dims = { _dims(y) for _, y in train_pairs }
    if len(fixed_dims) == 1:
        hy, wy = next(iter(fixed_dims))
        if hy > 0 and wy > 0:
            def _extrap_fixed(g: Grid, _hy: int = hy, _wy: int = wy) -> Grid:
                h, w = _dims(g)
                if h == 0 or w == 0:
                    return g
                pr = _minimal_row_period(g)
                pc = _minimal_col_period(g)
                # Prefer repeating full rows if period < h; else reflect-or-repeat period
                out_rows: List[Tuple[int, ...]] = []
                for r in range(_hy):
                    sr = r % pr
                    row = g[sr]
                    if _wy == w:
                        out_rows.append(row)
                    else:
                        out_rows.append(tuple(row[c % pc] for c in range(_wy)))
                return tuple(out_rows)

            preds = [_extrap_fixed(x) for x, _ in train_pairs]
            tgts = [y for _, y in train_pairs]
            if preds == tgts:
                return f"PERIODIC_EXTRAP_FIXED({hy},{wy})", _extrap_fixed
            cmap = _induce_color_bijection(preds, tgts)
            if cmap is not None:
                return f"PERIODIC_EXTRAP_FIXED({hy},{wy})+CMAP", lambda g, _f=_extrap_fixed, _cm=dict(cmap): _apply_cmap(_f(g), _cm)

    # Also handle uniform +delta height/width growth or factor growth preserving row/col period
    h_ratios = { _dims(y)[0] - _dims(x)[0] for x, y in train_pairs }
    w_ratios = { _dims(y)[1] - _dims(x)[1] for x, y in train_pairs }
    if len(h_ratios) == 1 and len(w_ratios) == 1:
        dh, dw = next(iter(h_ratios)), next(iter(w_ratios))
        if dh >= 0 and dw >= 0 and (dh > 0 or dw > 0):
            def _extrap_delta(g: Grid, _dh: int = dh, _dw: int = dw) -> Grid:
                h, w = _dims(g)
                if h == 0 or w == 0:
                    return g
                pr = _minimal_row_period(g)
                pc = _minimal_col_period(g)
                nh, nw = h + _dh, w + _dw
                return tuple(tuple(g[r % pr][c % pc] for c in range(nw)) for r in range(nh))
            preds = [_extrap_delta(x) for x, _ in train_pairs]
            tgts = [y for _, y in train_pairs]
            if preds == tgts:
                return f"PERIODIC_EXTRAP_DELTA({dh},{dw})", _extrap_delta
            cmap = _induce_color_bijection(preds, tgts)
            if cmap is not None:
                return f"PERIODIC_EXTRAP_DELTA({dh},{dw})+CMAP", lambda g, _f=_extrap_delta, _cm=dict(cmap): _apply_cmap(_f(g), _cm)
    return None


# ---------------------------------------------------------------------------
# Family 3: Arbitrary-Divider Lattice Select / Connect / Summary Pack
# ---------------------------------------------------------------------------

def _detect_divider_lattice(g: Grid) -> Optional[Tuple[int, List[Tuple[int, int]], List[Tuple[int, int]]]]:
    h, w = _dims(g)
    if h < 3 or w < 3:
        return None
    # A full row or full col of one uniform color (not equal to modal bg if possible)
    row_c = {r: g[r][0] for r in range(h) if len(set(g[r])) == 1}
    col_c = {c: g[0][c] for c in range(w) if len({g[r][c] for r in range(h)}) == 1}
    cand_colors = set(row_c.values()) | set(col_c.values())
    bg = _bg_color(g)
    # Try non-bg uniform lines first, then bg lines
    ordered = sorted(cand_colors, key=lambda c: (c == bg, c))
    for dc in ordered:
        r_divs = sorted(r for r, v in row_c.items() if v == dc)
        c_divs = sorted(c for c, v in col_c.items() if v == dc)
        if not r_divs and not c_divs:
            continue
        def _spans(divs: List[int], lim: int) -> List[Tuple[int, int]]:
            out: List[Tuple[int, int]] = []
            prev = 0
            for d in divs:
                if d > prev:
                    out.append((prev, d))
                prev = d + 1
            if prev < lim:
                out.append((prev, lim))
            return out
        rspans = _spans(r_divs, h) if r_divs else [(0, h)]
        cspans = _spans(c_divs, w) if c_divs else [(0, w)]
        if len(rspans) * len(cspans) >= 2:
            return dc, rspans, cspans
    return None


def _induce_lattice_operators(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    if not train_pairs:
        return None

    # 3A. Lattice Panel Selection + Upscale/Preserve-Cell (e.g., 09629e4f)
    def _panel_select_fill(g: Grid, mode: str) -> Grid:
        lat = _detect_divider_lattice(g)
        if lat is None:
            return g
        dc, rspans, cspans = lat
        bg = _bg_color(g)
        panels: List[Tuple[int, int, Grid, int, int]] = []
        for ri, (r0, r1) in enumerate(rspans):
            for ci, (c0, c1) in enumerate(cspans):
                sub = tuple(tuple(g[r][c] for c in range(c0, c1)) for r in range(r0, r1))
                non_bg = sum(1 for row in sub for v in row if v != bg and v != dc)
                n_cols = len({v for row in sub for v in row if v != bg and v != dc})
                panels.append((ri, ci, sub, non_bg, n_cols))
        if not panels:
            return g
        ph_set = {r1 - r0 for r0, r1 in rspans}
        pw_set = {c1 - c0 for c0, c1 in cspans}
        if len(ph_set) != 1 or len(pw_set) != 1:
            return g
        ph, pw = next(iter(ph_set)), next(iter(pw_set))
        if mode == "min_nonbg_nz":
            nz = [p for p in panels if p[3] > 0]
            if not nz:
                return g
            best = min(nz, key=lambda p: (p[3], p[4], p[0], p[1]))[2]
        elif mode == "max_nonbg":
            best = max(panels, key=lambda p: (p[3], p[4], -p[0], -p[1]))[2]
        elif mode == "min_colors_nz":
            nz = [p for p in panels if p[4] > 0]
            if not nz:
                return g
            best = min(nz, key=lambda p: (p[4], p[3], p[0], p[1]))[2]
        else:
            best = max(panels, key=lambda p: (p[4], p[3], -p[0], -p[1]))[2]
        if ph != len(rspans) or pw != len(cspans):
            # Also works if panel dims match cell grid dims
            if len(best) != len(rspans) or len(best[0]) != len(cspans):
                return g
        out = [list(row) for row in g]
        for ri, (r0, r1) in enumerate(rspans):
            for ci, (c0, c1) in enumerate(cspans):
                fill_c = best[ri][ci] if (ri < len(best) and ci < len(best[0])) else bg
                for r in range(r0, r1):
                    for c in range(c0, c1):
                        out[r][c] = fill_c if fill_c != bg else bg
        return tuple(tuple(r) for r in out)

    for mode in ("min_nonbg_nz", "max_nonbg", "min_colors_nz", "max_colors"):
        fn = lambda g, _m=mode: _panel_select_fill(g, _m)
        if all(fn(x) == y for x, y in train_pairs):
            return f"LATTICE_PANEL_UPSCALE({mode})", fn

    # 3B. Lattice Connect Same-Color Cells in Same Row/Col Span (e.g., 06df4c85)
    def _lattice_connect_cells(g: Grid, bridge_over_div: bool = True) -> Grid:
        lat = _detect_divider_lattice(g)
        if lat is None:
            return g
        dc, rspans, cspans = lat
        bg = _bg_color(g)
        h, w = _dims(g)
        out = [list(r) for r in g]
        # Determine dominant non-bg, non-dc color of each lattice cell
        cell_col: Dict[Tuple[int, int], int] = {}
        for ri, (r0, r1) in enumerate(rspans):
            for ci, (c0, c1) in enumerate(cspans):
                cols = [g[r][c] for r in range(r0, r1) for c in range(c0, c1) if g[r][c] not in (bg, dc)]
                if cols:
                    cell_col[(ri, ci)] = Counter(cols).most_common(1)[0][0]
        # Connect pairs in same lattice row
        for ri, (r0, r1) in enumerate(rspans):
            by_c: Dict[int, List[int]] = {}
            for ci in range(len(cspans)):
                col = cell_col.get((ri, ci))
                if col is not None:
                    by_c.setdefault(col, []).append(ci)
            for col, cis in by_c.items():
                if len(cis) >= 2:
                    c_start = cspans[min(cis)][0]
                    c_end = cspans[max(cis)][1]
                    for r in range(r0, r1):
                        for c in range(c_start, c_end):
                            if bridge_over_div or g[r][c] != dc:
                                if out[r][c] == bg:
                                    out[r][c] = col
        # Connect pairs in same lattice col
        for ci, (c0, c1) in enumerate(cspans):
            by_c: Dict[int, List[int]] = {}
            for ri in range(len(rspans)):
                col = cell_col.get((ri, ci))
                if col is not None:
                    by_c.setdefault(col, []).append(ri)
            for col, ris in by_c.items():
                if len(ris) >= 2:
                    r_start = rspans[min(ris)][0]
                    r_end = rspans[max(ris)][1]
                    for r in range(r_start, r_end):
                        for c in range(c0, c1):
                            if bridge_over_div or g[r][c] != dc:
                                if out[r][c] == bg:
                                    out[r][c] = col
        return tuple(tuple(r) for r in out)

    for bridge in (False, True):
        fn = lambda g, _b=bridge: _lattice_connect_cells(g, _b)
        if all(fn(x) == y for x, y in train_pairs):
            return f"LATTICE_CONNECT_CELLS(bridge={bridge})", fn

    # 3C. Object Layout / Rectangular Block Summary Grid (e.g., 0a1d4ef5: (30,30)->(R,C))
    if all(_dims(y)[0] <= 6 and _dims(y)[1] <= 6 and _dims(x)[0] >= _dims(y)[0] * 2 for x, y in train_pairs):
        for min_area in (4, 2, 1):
            def _pack_obj_layout(g: Grid, _ma: int = min_area) -> Grid:
                bg = _bg_color(g)
                objs = [o for o in _extract_components(g, bg=bg, diag=False, same_color=True) if o["area"] >= _ma and o["is_rect"]]
                if not objs:
                    objs = [o for o in _extract_components(g, bg=bg, diag=False, same_color=True) if o["area"] >= _ma]
                if not objs:
                    return g
                # Cluster centers into rows by vertical overlap / y-coordinate sorting
                objs_sorted = sorted(objs, key=lambda o: (o["bbox"][0], o["bbox"][1]))
                rows: List[List[Dict[str, Any]]] = []
                for o in objs_sorted:
                    r0, _, r1, _ = o["bbox"]
                    cy = 0.5 * (r0 + r1)
                    placed = False
                    for grp in rows:
                        gr0, _, gr1, _ = grp[0]["bbox"]
                        if gr0 <= cy <= gr1 or r0 <= 0.5 * (gr0 + gr1) <= r1:
                            grp.append(o)
                            placed = True
                            break
                    if not placed:
                        rows.append([o])
                if not rows:
                    return g
                # Sort each row left-to-right; pad if uniform length
                w = max(len(grp) for grp in rows)
                if any(len(grp) != w for grp in rows):
                    return g
                out: List[Tuple[int, ...]] = []
                for grp in rows:
                    grp.sort(key=lambda o: o["bbox"][1])
                    out.append(tuple(int(o["color"]) if o["color"] >= 0 else bg for o in grp))
                return tuple(out)
            if all(_pack_obj_layout(x) == y for x, y in train_pairs):
                return f"OBJECT_LAYOUT_SUMMARY_GRID(min_area={min_area})", lambda g, _ma=min_area: _pack_obj_layout(g, _ma)

    # 3D. Framed / Shared-Border Panel Outlier & Consensus Selector (e.g., 38007db0)
    def _extract_framed_panels(g: Grid) -> Optional[Tuple[str, List[Grid]]]:
        h, w = _dims(g)
        if h < 3 or w < 3:
            return None
        # Check vertical shared-border panels: border columns all have identical uniform border color bc
        # (including col 0 and col w-1, e.g. cols 0, 6, 12, 18 in 19x19)
        bc_v = g[0][0]
        v_borders = [c for c in range(w) if all(g[r][c] == bc_v for r in range(h))]
        if len(v_borders) >= 4 and v_borders[0] == 0 and v_borders[-1] == w - 1:
            steps = {v_borders[i + 1] - v_borders[i] for i in range(len(v_borders) - 1)}
            if len(steps) == 1:
                step = next(iter(steps))
                if step >= 2:
                    panels = [
                        tuple(tuple(g[r][c] for c in range(v_borders[i], v_borders[i + 1] + 1)) for r in range(h))
                        for i in range(len(v_borders) - 1)
                    ]
                    return "v_shared", panels
        # Check horizontal shared-border panels
        h_borders = [r for r in range(h) if len(set(g[r])) == 1 and g[r][0] == bc_v]
        if len(h_borders) >= 4 and h_borders[0] == 0 and h_borders[-1] == h - 1:
            steps = {h_borders[i + 1] - h_borders[i] for i in range(len(h_borders) - 1)}
            if len(steps) == 1:
                step = next(iter(steps))
                if step >= 2:
                    panels = [
                        tuple(g[r] for r in range(h_borders[i], h_borders[i + 1] + 1))
                        for i in range(len(h_borders) - 1)
                    ]
                    return "h_shared", panels
        return None

    def _framed_panel_select(g: Grid, mode: str) -> Grid:
        res = _extract_framed_panels(g)
        if res is None:
            return g
        _, panels = res
        if len(panels) < 3:
            return g
        counts = Counter(panels)
        if mode == "outlier":
            uniq = [p for p, cnt in counts.items() if cnt == 1]
            return uniq[0] if len(uniq) == 1 else g
        return counts.most_common(1)[0][0]

    for fmode in ("outlier", "majority"):
        fn = lambda g, _m=fmode: _framed_panel_select(g, _m)
        if all(fn(x) == y for x, y in train_pairs):
            return f"FRAMED_PANEL_SELECT({fmode})", fn

    # 3D-2. Row-Band / Col-Band Subcell Outlier Collapse (e.g., 38007db0)
    def _framed_subcell_outlier_collapse(g: Grid) -> Grid:
        h, w = _dims(g)
        if h < 5 or w < 5:
            return g
        bc = g[0][0]
        vb = [c for c in range(w) if all(g[r][c] == bc for r in range(h))]
        hb = [r for r in range(h) if all(g[r][c] == bc for c in range(w))]
        if len(vb) >= 3 and len(hb) >= 2 and vb[0] == 0 and vb[-1] == w - 1 and hb[0] == 0 and hb[-1] == h - 1:
            # For each row band (hb[ri]..hb[ri+1]), inspect all column subcells and pick the unique outlier
            out_rows: List[Tuple[int, ...]] = []
            for ri in range(len(hb) - 1):
                r0, r1 = hb[ri], hb[ri + 1]
                r_start = r0 if ri == 0 else r0 + 1
                subcells = [
                    tuple(tuple(g[r][c] for c in range(vb[ci], vb[ci + 1] + 1)) for r in range(r_start, r1 + 1))
                    for ci in range(len(vb) - 1)
                ]
                cnt = Counter(subcells)
                uniq = [sc for sc, n in cnt.items() if n == 1]
                picked = uniq[0] if len(uniq) == 1 else subcells[0]
                out_rows.extend(picked)
            return tuple(out_rows)
        return g

    if all(_framed_subcell_outlier_collapse(x) == y for x, y in train_pairs):
        return "FRAMED_SUBCELL_OUTLIER_COLLAPSE", _framed_subcell_outlier_collapse

    # 3E. Divider-Split Panel Boolean Algebra (AND / OR / XOR / XNOR / NOR)
    def _split_divider_panels(g: Grid) -> Optional[List[Grid]]:
        h, w = _dims(g)
        bg = _bg_color(g)
        # Single or periodic vertical divider columns of uniform non-bg color
        v_divs = [c for c in range(1, w - 1) if len({g[r][c] for r in range(h)}) == 1 and g[r][c] != bg] if False else None
        v_divs = [c for c in range(1, w - 1) if len({g[r][c] for r in range(h)}) == 1 and g[0][c] != bg]
        if v_divs:
            bounds = [-1] + v_divs + [w]
            cspans = [(bounds[i] + 1, bounds[i + 1]) for i in range(len(bounds) - 1) if bounds[i + 1] > bounds[i] + 1]
            if len(cspans) >= 2 and len({c1 - c0 for c0, c1 in cspans}) == 1:
                return [tuple(tuple(g[r][c] for c in range(c0, c1)) for r in range(h)) for c0, c1 in cspans]
        h_divs = [r for r in range(1, h - 1) if len(set(g[r])) == 1 and g[r][0] != bg]
        if h_divs:
            bounds = [-1] + h_divs + [h]
            rspans = [(bounds[i] + 1, bounds[i + 1]) for i in range(len(bounds) - 1) if bounds[i + 1] > bounds[i] + 1]
            if len(rspans) >= 2 and len({r1 - r0 for r0, r1 in rspans}) == 1:
                return [tuple(g[r] for r in range(r0, r1)) for r0, r1 in rspans]
        return None

    # Infer boolean mode and output color directly from training outputs
    sample_panels = _split_divider_panels(train_pairs[0][0])
    if sample_panels is not None:
        ph, pw = _dims(sample_panels[0])
        if all(_dims(y) == (ph, pw) for _, y in train_pairs):
            out_bg = _bg_color(train_pairs[0][1])
            cand_cols = sorted({v for _, y in train_pairs for row in y for v in row if v != out_bg})
            for bool_op in ("xor", "and", "or", "nor", "xnor", "majority", "unique"):
                for out_c in cand_cols[:4]:
                    def _apply_panel_bool(g: Grid, _op: str = bool_op, _oc: int = out_c, _obg: int = out_bg) -> Grid:
                        ps = _split_divider_panels(g)
                        if not ps:
                            return g
                        bh, bw = _dims(ps[0])
                        bg = _bg_color(g)
                        n = len(ps)
                        out: List[Tuple[int, ...]] = []
                        for r in range(bh):
                            row: List[int] = []
                            for c in range(bw):
                                hits = sum(1 for p in ps if p[r][c] != bg)
                                if _op == "and":
                                    on = (hits == n)
                                elif _op == "or":
                                    on = (hits >= 1)
                                elif _op == "xor":
                                    on = (hits % 2 == 1)
                                elif _op == "nor":
                                    on = (hits == 0)
                                elif _op == "majority":
                                    on = (hits * 2 > n)
                                elif _op == "unique":
                                    on = (hits == 1)
                                else:  # xnor / all-equal
                                    on = (hits == 0 or hits == n)
                                row.append(_oc if on else _obg)
                            out.append(tuple(row))
                        return tuple(out)
                    if all(_apply_panel_bool(x) == y for x, y in train_pairs):
                        return f"PANEL_BOOL({bool_op},c={out_c})", _apply_panel_bool

            for preserve_op in ("consensus_fg", "first_fg", "last_fg"):
                def _apply_panel_preserve(g: Grid, _op: str = preserve_op, _obg: int = out_bg) -> Grid:
                    ps = _split_divider_panels(g)
                    if not ps:
                        return g
                    bh, bw = _dims(ps[0])
                    bg = _bg_color(g)
                    out: List[Tuple[int, ...]] = []
                    for r in range(bh):
                        row: List[int] = []
                        for c in range(bw):
                            vals = [p[r][c] for p in ps]
                            fg_vals = [v for v in vals if v != bg]
                            if _op == "consensus_fg":
                                row.append(vals[0] if fg_vals and all(v == vals[0] for v in vals) else _obg)
                            elif _op == "first_fg":
                                row.append(fg_vals[0] if fg_vals else _obg)
                            else:
                                row.append(fg_vals[-1] if fg_vals else _obg)
                        out.append(tuple(row))
                    return tuple(out)
                if all(_apply_panel_preserve(x) == y for x, y in train_pairs):
                    return f"PANEL_BOOL({preserve_op})", _apply_panel_preserve

    return None


# ---------------------------------------------------------------------------
# Family 4: Seeded Interior Flood, Consensus Block Denoise, Ray/Stripe/Pack
# ---------------------------------------------------------------------------

def _induce_structural_domain_ops(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    if not train_pairs:
        return None
    same_dim = all(_dims(x) == _dims(y) for x, y in train_pairs)

    # 4A. Seeded Interior Flood into Enclosing/Surrounding Region (e.g., 09c534e7)
    def _seeded_region_flood(g: Grid, flood_all_nonbg_container: bool = False) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        # Find 4-connected non-bg multi-color components or isolated seed dots inside larger mono-color objects
        comps_any = _extract_components(g, bg=bg, diag=False, same_color=False)
        out = [list(r) for r in g]
        for comp in comps_any:
            if len(comp["colors"]) < 2:
                continue
            # Dominant color = frame/container color; minority/single-pixel colors = seeds
            cnt = Counter(cv for _, _, cv in comp["cells"])
            frame_c, _ = cnt.most_common(1)[0]
            seeds = [(r, c, cv) for r, c, cv in comp["cells"] if cv != frame_c]
            if not seeds:
                continue
            # Find enclosed bg pockets or interior cells inside this component's bbox
            r0, c0, r1, c1 = comp["bbox"]
            pts_frame = {(r, c) for r, c, cv in comp["cells"] if cv == frame_c}
            pts_seed = {(r, c): cv for r, c, cv in seeds}
            # Flood from each seed across non-frame_c cells (and bg cells inside bbox)
            for sr, sc, scv in seeds:
                if flood_all_nonbg_container:
                    for cr, cc, _ in comp["cells"]:
                        out[cr][cc] = scv
                    continue
                q = deque([(sr, sc)])
                seen = {(sr, sc)}
                region: List[Tuple[int, int]] = []
                touches_outside = False
                while q:
                    cr, cc = q.popleft()
                    region.append((cr, cc))
                    if cr <= r0 or cr >= r1 or cc <= c0 or cc >= c1:
                        touches_outside = True
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if r0 <= nr <= r1 and c0 <= nc <= c1 and (nr, nc) not in seen and (nr, nc) not in pts_frame:
                            seen.add((nr, nc))
                            q.append((nr, nc))
                if not touches_outside:
                    for rr, rc in region:
                        out[rr][rc] = scv
        return tuple(tuple(r) for r in out)

    if same_dim:
        for fa in (False, True):
            fn = lambda g, _fa=fa: _seeded_region_flood(g, _fa)
            if all(fn(x) == y for x, y in train_pairs):
                return f"SEEDED_INTERIOR_FLOOD(all={fa})", fn

    # 4B. Parallel Periodic Stripe Propagation from Seed Markers (e.g., 0a938d79)
    def _stripe_period_propagate(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        pts = [(r, c, g[r][c]) for r in range(h) for c in range(w) if g[r][c] != bg]
        if len(pts) < 2 or len(pts) > 12:
            return g
        out = [list(r) for r in g]
        # Horizontal orientation (seeds on top/bottom edges or columns close)
        if h >= w and len({r for r, _, _ in pts}) >= 2:
            pts_r = sorted(pts, key=lambda p: p[0])
            step = pts_r[1][0] - pts_r[0][0]
            if step >= 1:
                cycle = [p[2] for p in pts_r]
                period = step * len(cycle)
                r_start = pts_r[0][0]
                idx = 0
                r = r_start
                while r < h:
                    col = cycle[idx % len(cycle)]
                    out[r] = [col] * w
                    r += step
                    idx += 1
                return tuple(tuple(r) for r in out)
        elif w > h and len({c for _, c, _ in pts}) >= 2:
            pts_c = sorted(pts, key=lambda p: p[1])
            step = pts_c[1][1] - pts_c[0][1]
            if step >= 1:
                cycle = [p[2] for p in pts_c]
                idx = 0
                c = pts_c[0][1]
                while c < w:
                    col = cycle[idx % len(cycle)]
                    for r in range(h):
                        out[r][c] = col
                    c += step
                    idx += 1
                return tuple(tuple(r) for r in out)
        return g

    if same_dim and all(_stripe_period_propagate(x) == y for x, y in train_pairs):
        return "PARALLEL_PERIODIC_STRIPE_PROPAGATE", _stripe_period_propagate

    # 4C. Repeated Sub-Block Consensus Denoising (e.g., 0607ce86)
    def _repeated_subblock_consensus(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        # Find dense row bands & col bands (objects of area >= 4)
        row_cnt = [sum(1 for c in range(w) if g[r][c] != bg) for r in range(h)]
        thr_r = max(2, w // 6)
        rbands: List[Tuple[int, int]] = []
        r = 0
        while r < h:
            if row_cnt[r] >= thr_r:
                r0 = r
                while r < h and row_cnt[r] >= thr_r:
                    r += 1
                if r - r0 >= 2:
                    rbands.append((r0, r))
            else:
                r += 1
        if not rbands:
            return g
        bh_set = {r1 - r0 for r0, r1 in rbands}
        if len(bh_set) != 1:
            return g
        bh = next(iter(bh_set))
        # Find col spans across the first band
        col_hits = [sum(1 for r0, r1 in rbands for rr in range(r0, r1) if g[rr][c] != bg) for c in range(w)]
        thr_c = max(1, len(rbands) * bh // 4)
        cbands: List[Tuple[int, int]] = []
        c = 0
        while c < w:
            if col_hits[c] >= thr_c:
                c0 = c
                while c < w and col_hits[c] >= thr_c:
                    c += 1
                if c - c0 >= 2:
                    cbands.append((c0, c))
            else:
                c += 1
        if len(rbands) * len(cbands) < 2 or len({c1 - c0 for c0, c1 in cbands}) != 1:
            return g
        bw = cbands[0][1] - cbands[0][0]
        consensus = [[bg] * bw for _ in range(bh)]
        for dr in range(bh):
            for dc in range(bw):
                vals = [g[r0 + dr][c0 + dc] for r0, _ in rbands for c0, _ in cbands]
                consensus[dr][dc] = Counter(vals).most_common(1)[0][0]
        out = [[bg] * w for _ in range(h)]
        for r0, _ in rbands:
            for c0, _ in cbands:
                for dr in range(bh):
                    for dc in range(bw):
                        out[r0 + dr][c0 + dc] = consensus[dr][dc]
        return tuple(tuple(r) for r in out)

    if same_dim and all(_repeated_subblock_consensus(x) == y for x, y in train_pairs):
        return "REPEATED_SUBBLOCK_CONSENSUS_DENOISE", _repeated_subblock_consensus

    # 4D. Corner-to-Corner Compact Object Packing (e.g., 03560426)
    def _pack_objects_diag_from_bottom_left(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        objs = _extract_components(g, bg=bg, diag=False, same_color=True)
        if len(objs) < 2:
            return g
        # Sort left-to-right by min col
        objs.sort(key=lambda o: (o["bbox"][1], o["bbox"][0]))
        out = [[bg] * w for _ in range(h)]
        cur_r, cur_c = 0, 0
        for idx, o in enumerate(objs):
            r0, c0, r1, c1 = o["bbox"]
            for cr, cc, cv in o["cells"]:
                nr = cur_r + (cr - r0)
                nc = cur_c + (cc - c0)
                if 0 <= nr < h and 0 <= nc < w:
                    out[nr][nc] = cv
            cur_r += o["bh"] - 1
            cur_c += o["bw"] - 1
        return tuple(tuple(r) for r in out)

    if same_dim and all(_pack_objects_diag_from_bottom_left(x) == y for x, y in train_pairs):
        return "OBJECT_PACK_DIAGONAL_CORNER", _pack_objects_diag_from_bottom_left

    # 4E. Plus-Cross Motif Diagonal Ray Extension (e.g., 0962bcdd)
    def _cross_motif_diag_rays(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        out = [list(r) for r in g]
        found = False
        for r in range(1, h - 1):
            for c in range(1, w - 1):
                cc = g[r][c]
                if cc == bg:
                    continue
                arms = [g[r - 1][c], g[r + 1][c], g[r][c - 1], g[r][c + 1]]
                if len(set(arms)) == 1 and arms[0] != bg and arms[0] != cc:
                    if g[r - 1][c - 1] == bg and g[r - 1][c + 1] == bg and g[r + 1][c - 1] == bg and g[r + 1][c + 1] == bg:
                        found = True
                        arm_c = arms[0]
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            rr, rc = r + dr, c + dc
                            while 0 <= rr < h and 0 <= rc < w:
                                if out[rr][rc] == bg:
                                    out[rr][rc] = arm_c
                                rr += dr
                                rc += dc
                        for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                            rr, rc = r + dr, c + dc
                            while 0 <= rr < h and 0 <= rc < w:
                                if out[rr][rc] == bg:
                                    out[rr][rc] = cc
                                rr += dr
                                rc += dc
        return tuple(tuple(r) for r in out) if found else g

    if same_dim and all(_cross_motif_diag_rays(x) == y for x, y in train_pairs):
        return "CROSS_MOTIF_DIAG_RAYS", _cross_motif_diag_rays

    # 4F. Divider-Split Glyph-Legend Turtle Trajectory Induction (e.g. 136b0064)
    def _induce_glyph_turtle() -> Optional[Tuple[str, GridOp]]:
        # Check if every training pair has a full-height vertical divider column `div_c`
        def _find_vdiv(g: Grid) -> Optional[Tuple[int, int]]:
            h, w = _dims(g)
            bg = _bg_color(g)
            for c in range(1, w - 1):
                col_vals = {g[r][c] for r in range(h)}
                if len(col_vals) == 1 and next(iter(col_vals)) != bg:
                    return c, next(iter(col_vals))
            return None

        if not all(_find_vdiv(x) is not None for x, _ in train_pairs):
            return None
        glyph_rules: Dict[Tuple[Tuple[int, int], ...], Tuple[int, int, int]] = {}
        start_cols: set[int] = set()
        for x, y in train_pairs:
            dv = _find_vdiv(x)
            if dv is None:
                return None
            div_c, _ = dv
            hx, wx = _dims(x)
            hy, wy = _dims(y)
            if hy != hx or wy != (wx - div_c - 1):
                return None
            bg = _bg_color(x)
            left = tuple(row[:div_c] for row in x)
            right = tuple(row[div_c + 1 :] for row in x)
            # Find unique start marker pixel in right canvas
            r_pts = [(r, c, right[r][c]) for r in range(hy) for c in range(wy) if right[r][c] != bg]
            if len(r_pts) != 1:
                return None
            cr, cc, sc_col = r_pts[0]
            start_cols.add(sc_col)
            # Extract glyph objects on left ordered top-to-bottom (row-major)
            lobjs = _extract_components(left, bg=bg, diag=True, same_color=True)
            if not lobjs:
                return None
            lobjs.sort(key=lambda o: (o["bbox"][0], o["bbox"][1]))
            # Trace colored segments in y starting from (cr, cc)
            for o in lobjs:
                ocol = o["color"]
                seg_pts = [(r, c) for r in range(hy) for c in range(wy) if y[r][c] == ocol]
                if not seg_pts:
                    return None
                # Find axis-aligned ray from current (cr, cc) onto seg_pts
                best_move: Optional[Tuple[int, int, int, int, int]] = None
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    for start_step in (0, 1):
                        nr, nc = cr + dr * start_step, cc + dc * start_step
                        steps = 0
                        hit: List[Tuple[int, int]] = []
                        while 0 <= nr < hy and 0 <= nc < wy and y[nr][nc] == ocol:
                            hit.append((nr, nc))
                            steps += 1
                            nr += dr
                            nc += dc
                        if steps > 0 and set(hit) == set(seg_pts):
                            end_r, end_c = hit[-1]
                            best_move = (dr, dc, steps, end_r, end_c)
                            break
                    if best_move is not None:
                        break
                if best_move is None:
                    return None
                dr, dc, steps, cr, cc = best_move
                sig = o["norm_mask"]
                prev = glyph_rules.get(sig)
                if prev is None:
                    glyph_rules[sig] = (dr, dc, steps)
                elif prev != (dr, dc, steps):
                    return None
        if not glyph_rules:
            return None

        def _exec_turtle(g: Grid, _rules=dict(glyph_rules)) -> Grid:
            dv = _find_vdiv(g)
            if dv is None:
                return g
            div_c, _ = dv
            h, w = _dims(g)
            bg = _bg_color(g)
            left = tuple(row[:div_c] for row in g)
            right = tuple(row[div_c + 1 :] for row in g)
            rh, rw = _dims(right)
            r_pts = [(r, c, right[r][c]) for r in range(rh) for c in range(rw) if right[r][c] != bg]
            if len(r_pts) != 1:
                return g
            cr, cc, sc_col = r_pts[0]
            out = [[bg] * rw for _ in range(rh)]
            out[cr][cc] = sc_col
            lobjs = _extract_components(left, bg=bg, diag=True, same_color=True)
            lobjs.sort(key=lambda o: (o["bbox"][0], o["bbox"][1]))
            for o in lobjs:
                mv = _rules.get(o["norm_mask"])
                if mv is None:
                    return g
                dr, dc, steps = mv
                # Start adjacent if current cell already occupied by previous color
                nr, nc = cr + dr, cc + dc
                if not (0 <= nr < rh and 0 <= nc < rw):
                    return g
                for _ in range(steps):
                    if 0 <= nr < rh and 0 <= nc < rw:
                        out[nr][nc] = o["color"]
                        cr, cc = nr, nc
                    nr += dr
                    nc += dc
            return tuple(tuple(r) for r in out)

        if all(_exec_turtle(x) == y for x, y in train_pairs):
            return "DIVIDER_GLYPH_TURTLE", _exec_turtle
        return None

    gt_res = _induce_glyph_turtle()
    if gt_res is not None:
        return gt_res

    # 4G. Non-bg Object Compact Packing / Stacking (e.g. 2ba387bc)
    def _pack_objects_vertical_or_grid(g: Grid, mode: int = 0) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        objs = _extract_components(g, bg=bg, diag=False, same_color=True)
        if not objs:
            return g
        if mode == 0:
            # Filter hollow vs solid or stack uniform-bbox objects
            objs.sort(key=lambda o: (o["bbox"][0], o["bbox"][1]))
        elif mode == 1:
            objs = [o for o in objs if o["holes"] > 0] + [o for o in objs if o["holes"] == 0]
        bw = max(o["bw"] for o in objs)
        bh = max(o["bh"] for o in objs)
        if len(objs) == 1:
            return g
        # 2-column grid of equal cells if even count, else 1-col stack
        cols = 2 if (mode == 2 and len(objs) % 2 == 0) else 1
        rows = (len(objs) + cols - 1) // cols
        out = [[bg] * (cols * bw) for _ in range(rows * bh)]
        for idx, o in enumerate(objs):
            gr, gc = divmod(idx, cols)
            r0, c0, _, _ = o["bbox"]
            for cr, cc, cv in o["cells"]:
                out[gr * bh + (cr - r0)][gc * bw + (cc - c0)] = cv
        return tuple(tuple(r) for r in out)

    for pm in (0, 1, 2):
        pfn = lambda g, _m=pm: _pack_objects_vertical_or_grid(g, _m)
        if all(pfn(x) == y for x, y in train_pairs):
            return f"OBJECT_GRID_PACK(m={pm})", pfn

    # 4H. 2-Column Topological Split Packing (hollow/holes>0 on left, solid/holes==0 on right, e.g. 2ba387bc)
    def _pack_objects_split_by_holes(g: Grid) -> Grid:
        bg = _bg_color(g)
        objs = _extract_components(g, bg=bg, diag=False, same_color=True)
        if len(objs) < 2:
            return g
        left = sorted((o for o in objs if o["holes"] > 0), key=lambda o: (o["bbox"][0], o["bbox"][1]))
        right = sorted((o for o in objs if o["holes"] == 0), key=lambda o: (o["bbox"][0], o["bbox"][1]))
        if not left or not right:
            return g
        bw = max(o["bw"] for o in objs)
        bh = max(o["bh"] for o in objs)
        rows = max(len(left), len(right))
        out = [[bg] * (2 * bw) for _ in range(rows * bh)]
        for col_idx, col_objs in ((0, left), (1, right)):
            for r_idx, o in enumerate(col_objs):
                r0, c0, _, _ = o["bbox"]
                for cr, cc, cv in o["cells"]:
                    out[r_idx * bh + (cr - r0)][col_idx * bw + (cc - c0)] = cv
        return tuple(tuple(r) for r in out)

    if all(_pack_objects_split_by_holes(x) == y for x, y in train_pairs):
        return "OBJECT_SPLIT_BY_HOLES_PACK", _pack_objects_split_by_holes

    # 4I. Edge-Anchored 1D Arithmetic Lattice Progression Ray with Optional Stop-Marker Recolor (e.g. 16de56c4)
    def _arithmetic_lattice_ray_fill(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        out = [list(r) for r in g]

        def _ray_from_edge(vals: List[int], from_end: bool) -> List[int]:
            seq = list(reversed(vals)) if from_end else list(vals)
            n = len(seq)
            if seq[0] == bg:
                return vals
            acol = seq[0]
            # Find next dot of acol
            p1 = next((i for i in range(1, n) if seq[i] == acol), None)
            if p1 is None:
                return vals
            step = p1
            res = list(seq)
            pts: List[int] = [0]
            stop_col = acol
            stop_hit = False
            pos = step
            while pos < n:
                pts.append(pos)
                v = seq[pos]
                if v != bg and v != acol:
                    stop_col = v
                    stop_hit = True
                    break
                pos += step
            fill_c = stop_col if stop_hit else acol
            for p in pts:
                res[p] = fill_c
            return list(reversed(res)) if from_end else res

        # Count edge anchors on each of the 4 borders; fire along the axis with >= 2 edge dots
        left_hits = sum(1 for r in range(h) if g[r][0] != bg)
        right_hits = sum(1 for r in range(h) if g[r][w - 1] != bg)
        top_hits = sum(1 for c in range(w) if g[0][c] != bg)
        bot_hits = sum(1 for c in range(w) if g[h - 1][c] != bg)
        changed = False
        if max(left_hits, right_hits) >= max(top_hits, bot_hits) and max(left_hits, right_hits) >= 1:
            from_end = right_hits > left_hits
            for r in range(h):
                nl = _ray_from_edge(list(g[r]), from_end)
                if nl != list(g[r]):
                    out[r] = nl
                    changed = True
        elif max(top_hits, bot_hits) >= 1:
            from_end = bot_hits > top_hits
            for c in range(w):
                col_vals = [g[r][c] for r in range(h)]
                nl = _ray_from_edge(col_vals, from_end)
                if nl != col_vals:
                    for r in range(h):
                        out[r][c] = nl[r]
                    changed = True
        return tuple(tuple(r) for r in out) if changed else g

    if same_dim and all(_arithmetic_lattice_ray_fill(x) == y for x, y in train_pairs):
        return "ARITHMETIC_LATTICE_RAY_FILL", _arithmetic_lattice_ray_fill

    def _lattice_cell_same_color_connect(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = 0 if any(0 in r for r in g) and _bg_color(g) != 0 and any(len(set(r)) == 1 and r[0] == _bg_color(g) for r in g) else _bg_color(g)
        # Detect uniform lattice separator lines
        div_rows = [r for r in range(h) if len(set(g[r])) == 1 and g[r][0] != bg]
        div_cols = [c for c in range(w) if len({g[r][c] for r in range(h)}) == 1 and g[0][c] != bg]
        if not div_rows and not div_cols:
            return g

        def _bands(n: int, divs: List[int]) -> List[Tuple[int, int]]:
            res: List[Tuple[int, int]] = []
            prev = 0
            for dv in divs + [n]:
                if dv > prev:
                    res.append((prev, dv))
                prev = dv + 1
            return res

        rbands = _bands(h, div_rows)
        cbands = _bands(w, div_cols)
        if len(rbands) < 2 and len(cbands) < 2:
            return g
        # Extract uniform/dominant non-bg color of each lattice cell
        cell_col: List[List[int]] = []
        for r0, r1 in rbands:
            crow: List[int] = []
            for c0, c1 in cbands:
                cols = [g[r][c] for r in range(r0, r1) for c in range(c0, c1) if g[r][c] != bg]
                crow.append(Counter(cols).most_common(1)[0][0] if cols else bg)
            cell_col.append(crow)
        nr, nc = len(rbands), len(cbands)
        out = [list(r) for r in g]
        # Connect matching colors along each lattice row and column
        for ri in range(nr):
            by_c: Dict[int, List[int]] = {}
            for ci in range(nc):
                if cell_col[ri][ci] != bg:
                    by_c.setdefault(cell_col[ri][ci], []).append(ci)
            for col, cis in by_c.items():
                if len(cis) >= 2:
                    r0, r1 = rbands[ri]
                    for ci in range(min(cis), max(cis) + 1):
                        c0, c1 = cbands[ci]
                        for rr in range(r0, r1):
                            for cc in range(c0, c1):
                                if out[rr][cc] == bg:
                                    out[rr][cc] = col
        for ci in range(nc):
            by_r: Dict[int, List[int]] = {}
            for ri in range(nr):
                if cell_col[ri][ci] != bg:
                    by_r.setdefault(cell_col[ri][ci], []).append(ri)
            for col, ris in by_r.items():
                if len(ris) >= 2:
                    c0, c1 = cbands[ci]
                    for ri in range(min(ris), max(ris) + 1):
                        r0, r1 = rbands[ri]
                        for rr in range(r0, r1):
                            for cc in range(c0, c1):
                                if out[rr][cc] == bg:
                                    out[rr][cc] = col
        return tuple(tuple(r) for r in out)

    if same_dim and all(_lattice_cell_same_color_connect(x) == y for x, y in train_pairs):
        return "LATTICE_CELL_SAME_COLOR_CONNECT", _lattice_cell_same_color_connect

    # 4J. Cross-dim Integer Block Unscale (H,W)->(H//k,W//k) & Extremum Object Crop
    if not same_dim:
        ratios = {(_dims(x)[0] // max(1, _dims(y)[0]), _dims(x)[1] // max(1, _dims(y)[1])) for x, y in train_pairs}
        if len(ratios) == 1:
            kr, kc = next(iter(ratios))
            if kr >= 2 and kc >= 2 and all(_dims(x)[0] == _dims(y)[0] * kr and _dims(x)[1] == _dims(y)[1] * kc for x, y in train_pairs):
                for u_mode in ("mode", "nonbg_mode"):
                    def _block_unscale(g: Grid, _kr: int = kr, _kc: int = kc, _um: str = u_mode) -> Grid:
                        h, w = _dims(g)
                        bg = _bg_color(g)
                        oh, ow = max(1, h // _kr), max(1, w // _kc)
                        out: List[Tuple[int, ...]] = []
                        for r in range(oh):
                            row: List[int] = []
                            for c in range(ow):
                                blk = [g[r * _kr + dr][c * _kc + dc] for dr in range(_kr) for dc in range(_kc) if r * _kr + dr < h and c * _kc + dc < w]
                                if _um == "nonbg_mode":
                                    fg = [v for v in blk if v != bg]
                                    row.append(Counter(fg).most_common(1)[0][0] if fg else bg)
                                else:
                                    row.append(Counter(blk).most_common(1)[0][0] if blk else bg)
                            out.append(tuple(row))
                        return tuple(out)
                    if all(_block_unscale(x) == y for x, y in train_pairs):
                        return f"BLOCK_UNSCALE({kr}x{kc},{u_mode})", _block_unscale

        # Extremum single-object bounding-box crop (smallest/largest/most_holes/unique_color)
        for ex_mode in ("max_area", "min_area", "max_holes", "unique_color"):
            def _crop_extremum_obj(g: Grid, _em: str = ex_mode) -> Grid:
                bg = _bg_color(g)
                objs = _extract_components(g, bg=bg, diag=False, same_color=False)
                if len(objs) < 2:
                    objs = _extract_components(g, bg=bg, diag=False, same_color=True)
                if not objs:
                    return g
                if _em == "max_area":
                    pick = max(objs, key=lambda o: (o["area"], -o["bbox"][0], -o["bbox"][1]))
                elif _em == "min_area":
                    pick = min(objs, key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
                elif _em == "max_holes":
                    pick = max(objs, key=lambda o: (o["holes"], o["area"], -o["bbox"][0]))
                else:
                    ccnt = Counter(o["color"] for o in objs if o["color"] >= 0)
                    uniqs = [o for o in objs if ccnt.get(o["color"], 0) == 1]
                    pick = uniqs[0] if uniqs else objs[0]
                r0, c0, r1, c1 = pick["bbox"]
                pts = {(r, c) for r, c, _ in pick["cells"]}
                return tuple(tuple(g[r][c] if (r, c) in pts else bg for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))
            if all(_crop_extremum_obj(x) == y for x, y in train_pairs):
                return f"OBJECT_EXTREMUM_CROP({ex_mode})", _crop_extremum_obj

    # 4K. D4-Symmetry Occluded Patch Restoration (inpaint solid mask color via grid symmetry orbit)
    if same_dim:
        sym_ops: List[Tuple[str, Callable[[int, int, int, int], Tuple[int, int]]]] = [
            ("flip_h", lambda r, c, h, w: (r, w - 1 - c)),
            ("flip_v", lambda r, c, h, w: (h - 1 - r, c)),
            ("rot180", lambda r, c, h, w: (h - 1 - r, w - 1 - c)),
            ("transpose", lambda r, c, h, w: (c, r) if h == w else (r, c)),
            ("anti_transpose", lambda r, c, h, w: (w - 1 - c, h - 1 - r) if h == w else (r, c)),
        ]
        # Candidate occluder color: color that disappears or shrinks in y vs x
        occ_cands: set[int] = set()
        for x, y in train_pairs:
            for rx, ry in zip(x, y):
                for vx, vy in zip(rx, ry):
                    if vx != vy:
                        occ_cands.add(vx)
        for oc in sorted(occ_cands):
            for sname, sfn in sym_ops:
                def _restore_sym(g: Grid, _oc: int = oc, _sf=sfn) -> Grid:
                    h, w = _dims(g)
                    out = [list(row) for row in g]
                    for r in range(h):
                        for c in range(w):
                            if g[r][c] == _oc:
                                nr, nc = _sf(r, c, h, w)
                                if 0 <= nr < h and 0 <= nc < w and g[nr][nc] != _oc:
                                    out[r][c] = g[nr][nc]
                                else:
                                    # Also try composed 4-fold orbit (flip_h / flip_v / rot180)
                                    for r2, c2 in ((r, w - 1 - c), (h - 1 - r, c), (h - 1 - r, w - 1 - c)):
                                        if g[r2][c2] != _oc:
                                            out[r][c] = g[r2][c2]
                                            break
                    return tuple(tuple(row) for row in out)
                if all(_restore_sym(x) == y for x, y in train_pairs):
                    return f"SYM_OCCLUDE_RESTORE({sname},mask={oc})", _restore_sym

    # 4L. Same-Color H/V Line Segment Bridging & Local Neighborhood Transduction
    if same_dim:
        # Collect candidate fill colors (including -1 = endpoint color itself)
        fill_cands: List[int] = [-1]
        for x, y in train_pairs:
            for rx, ry in zip(x, y):
                for vx, vy in zip(rx, ry):
                    if vx != vy and vy not in fill_cands:
                        fill_cands.append(vy)
        for fc in fill_cands[:4]:
            for gap_only in (True, False):
                def _bridge_hv(g: Grid, _fc: int = fc, _go: bool = gap_only) -> Grid:
                    h, w = _dims(g)
                    bg = _bg_color(g)
                    out = [list(row) for row in g]
                    # Rows
                    for r in range(h):
                        pos_by_c: Dict[int, List[int]] = {}
                        for c in range(w):
                            if g[r][c] != bg:
                                pos_by_c.setdefault(g[r][c], []).append(c)
                        for col, cs in pos_by_c.items():
                            if len(cs) >= 2:
                                c_a, c_b = cs[0], cs[-1]
                                if not _go or all(g[r][cc] == bg or g[r][cc] == col for cc in range(c_a, c_b + 1)):
                                    for cc in range(c_a + 1, c_b):
                                        if out[r][cc] == bg:
                                            out[r][cc] = col if _fc == -1 else _fc
                    # Cols
                    for c in range(w):
                        pos_by_c2: Dict[int, List[int]] = {}
                        for r in range(h):
                            if g[r][c] != bg:
                                pos_by_c2.setdefault(g[r][c], []).append(r)
                        for col, rs in pos_by_c2.items():
                            if len(rs) >= 2:
                                r_a, r_b = rs[0], rs[-1]
                                if not _go or all(g[rr][c] == bg or g[rr][c] == col for rr in range(r_a, r_b + 1)):
                                    for rr in range(r_a + 1, r_b):
                                        if out[rr][c] == bg:
                                            out[rr][c] = col if _fc == -1 else _fc
                    return tuple(tuple(row) for row in out)
                if all(_bridge_hv(x) == y for x, y in train_pairs):
                    return f"HV_SAME_COLOR_BRIDGE(fc={fc},gap={gap_only})", _bridge_hv

        # Local deterministic neighborhood rule: (center, n4_nonbg_cnt, n8_nonbg_cnt, same_4_cnt) -> out_color
        rule_tab: Dict[Tuple[int, int, int, int], int] = {}
        consistent = True
        changed_any = False
        for x, y in train_pairs:
            hx, wx = _dims(x)
            bg = _bg_color(x)
            for r in range(hx):
                for c in range(wx):
                    cv = x[r][c]
                    n4 = 0
                    s4 = 0
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < hx and 0 <= nc < wx:
                            if x[nr][nc] != bg:
                                n4 += 1
                            if x[nr][nc] == cv:
                                s4 += 1
                    n8 = 0
                    for dr in (-1, 0, 1):
                        for dc in (-1, 0, 1):
                            if dr == 0 and dc == 0:
                                continue
                            nr, nc = r + dr, c + dc
                            if 0 <= nr < hx and 0 <= nc < wx and x[nr][nc] != bg:
                                n8 += 1
                    key = (1 if cv != bg else 0, n4, n8, s4)
                    tgt = y[r][c]
                    if tgt != cv:
                        changed_any = True
                    prev = rule_tab.get(key)
                    if prev is None:
                        rule_tab[key] = tgt
                    elif prev != tgt:
                        consistent = False
                        break
                if not consistent:
                    break
            if not consistent:
                break
        if consistent and changed_any and rule_tab:
            def _apply_local_ca(g: Grid, _rt=dict(rule_tab)) -> Grid:
                h, w = _dims(g)
                bg = _bg_color(g)
                out = [list(row) for row in g]
                for r in range(h):
                    for c in range(w):
                        cv = g[r][c]
                        n4 = sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg)
                        s4 = sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] == cv)
                        n8 = sum(1 for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr or dc) and 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg)
                        key = (1 if cv != bg else 0, n4, n8, s4)
                        if key in _rt:
                            out[r][c] = _rt[key]
                return tuple(tuple(row) for row in out)
            if all(_apply_local_ca(x) == y for x, y in train_pairs):
                return "LOCAL_CA_COUNT_TRANSDUCER", _apply_local_ca

    # 4M. Cross-dim Integer Block Upscale (H,W)->(k*H,k*W) & Color-Count Palette Strip
    if not same_dim:
        up_ratios = {(_dims(y)[0] // max(1, _dims(x)[0]), _dims(y)[1] // max(1, _dims(x)[1])) for x, y in train_pairs}
        if len(up_ratios) == 1:
            ur, uc = next(iter(up_ratios))
            if ur >= 2 and uc >= 2 and all(_dims(y)[0] == _dims(x)[0] * ur and _dims(y)[1] == _dims(x)[1] * uc for x, y in train_pairs):
                def _block_upscale(g: Grid, _ur: int = ur, _uc: int = uc) -> Grid:
                    return tuple(tuple(v for v in row for _ in range(_uc)) for row in g for _ in range(_ur))
                if all(_block_upscale(x) == y for x, y in train_pairs):
                    return f"BLOCK_UPSCALE({ur}x{uc})", _block_upscale

    # 4N. Hydrostatic Water/Fluid Pouring & Basin Filling Under Gravity (general physical simulator)
    if same_dim:
        # Identify liquid color (present at top/source or changes count upward) vs solid container colors
        all_cols = sorted({v for x, _ in train_pairs for row in x for v in row if v != _bg_color(x)})
        for liq in all_cols[:6]:
            for drain_top in (True, False):
                def _hydrostatic_fill(g: Grid, _liq: int = liq, _dt: bool = drain_top) -> Grid:
                    h, w = _dims(g)
                    bg = _bg_color(g)
                    out = [list(row) for row in g]
                    # Remove existing liquid if draining source above walls
                    liq_cells = [(r, c) for r in range(h) for c in range(w) if g[r][c] == _liq]
                    if not liq_cells:
                        return g
                    if _dt:
                        for r, c in liq_cells:
                            out[r][c] = bg
                    # Pour from every original liquid column downward until hitting non-bg solid,
                    # then fill horizontal basins enclosed on both left and right by non-bg walls
                    seeds = set()
                    for r0, c0 in liq_cells:
                        rr = r0
                        while rr + 1 < h and out[rr + 1][c0] == bg:
                            rr += 1
                        seeds.add((rr, c0))
                    # Flood downward and horizontally only inside bounded troughs
                    for _step in range(h * w + 2):
                        changed = False
                        # Gravity drop from active seeds
                        new_seeds = set()
                        for r, c in list(seeds):
                            if out[r][c] == bg:
                                if r + 1 < h and out[r + 1][c] == bg:
                                    if (r + 1, c) not in seeds:
                                        new_seeds.add((r + 1, c))
                                        changed = True
                                    continue
                                # Check if row r around c is bounded on both left and right AND has floor underneath
                                lc = c
                                while lc >= 0 and out[r][lc] == bg and (r + 1 == h or out[r + 1][lc] != bg):
                                    lc -= 1
                                rc = c
                                while rc < w and out[r][rc] == bg and (r + 1 == h or out[r + 1][rc] != bg):
                                    rc += 1
                                if lc >= 0 and rc < w and out[r][lc] not in (bg, _liq) and out[r][rc] not in (bg, _liq):
                                    for cc in range(lc + 1, rc):
                                        if out[r][cc] == bg:
                                            out[r][cc] = _liq
                                            changed = True
                                    # Spill up one row above filled trough if original seed was above
                                    if r - 1 >= 0 and (r - 1, c) not in seeds:
                                        new_seeds.add((r - 1, c))
                                        changed = True
                        seeds |= new_seeds
                        if not changed:
                            break
                    return tuple(tuple(row) for row in out)
                if all(_hydrostatic_fill(x) == y for x, y in train_pairs):
                    return f"HYDROSTATIC_BASIN_FILL(liq={liq},drain={drain_top})", _hydrostatic_fill

    # 4O. Diagonal L-Corner Ray Emitter & Single-Pixel Mirror Reflection (general optics)
    if same_dim:
        def _diagonal_l_emitter_and_mirror(g: Grid) -> Grid:
            h, w = _dims(g)
            bg = _bg_color(g)
            out = [list(row) for row in g]
            # Find 3-cell L-corners (center cell + 2 orthogonal neighbors of same color) -> emit diagonal
            emitters: List[Tuple[int, int, int, int, int]] = []
            used_l: set[Tuple[int, int]] = set()
            for r in range(h):
                for c in range(w):
                    col = g[r][c]
                    if col == bg:
                        continue
                    for dr1, dc1, dr2, dc2 in (
                        (-1, 0, 0, -1), (-1, 0, 0, 1), (1, 0, 0, -1), (1, 0, 0, 1)
                    ):
                        r1, c1 = r + dr1, c + dc1
                        r2, c2 = r + dr2, c + dc2
                        if 0 <= r1 < h and 0 <= c1 < w and 0 <= r2 < h and 0 <= c2 < w:
                            if g[r1][c1] == col and g[r2][c2] == col:
                                # Tip points opposite the L arms: (-dr1-dr2, -dc1-dc2) or outward (dr1+dr2, dc1+dc2)
                                nr, nc = r - (dr1 + dr2), c - (dc1 + dc2)
                                if 0 <= nr < h and 0 <= nc < w and g[nr][nc] == bg:
                                    emitters.append((r, c, -(dr1 + dr2), -(dc1 + dc2), col))
                                    used_l.update(((r, c), (r1, c1), (r2, c2)))
            if not emitters:
                return g
            # Trace each diagonal ray with orthogonal bounce off single-cell mirrors
            for sr, sc, dr, dc, col in emitters:
                r, c = sr, sc
                cur_col = col
                for _ in range(h * w):
                    nr, nc = r + dr, c + dc
                    if not (0 <= nr < h and 0 <= nc < w):
                        break
                    # Check if diagonal step hits a mirror directly OR grazes an orthogonal mirror cell
                    if g[nr][nc] != bg and (nr, nc) not in used_l:
                        cur_col = g[nr][nc]
                        if 0 <= r < h and 0 <= nc < w and g[r][nc] == bg:
                            dr = -dr
                        elif 0 <= nr < h and 0 <= c < w and g[nr][c] == bg:
                            dc = -dc
                        else:
                            break
                        continue
                    if 0 <= r + dr < h and g[r + dr][c] != bg and (r + dr, c) not in used_l:
                        if out[r][c] == bg:
                            out[r][c] = cur_col
                        dr = -dr
                        nr, nc = r + dr, c + dc
                        if not (0 <= nr < h and 0 <= nc < w):
                            break
                    elif 0 <= c + dc < w and g[r][c + dc] != bg and (r, c + dc) not in used_l:
                        if out[r][c] == bg:
                            out[r][c] = cur_col
                        dc = -dc
                        nr, nc = r + dr, c + dc
                        if not (0 <= nr < h and 0 <= nc < w):
                            break
                    r, c = nr, nc
                    if out[r][c] == bg:
                        out[r][c] = cur_col
            return tuple(tuple(row) for row in out)

        if all(_diagonal_l_emitter_and_mirror(x) == y for x, y in train_pairs):
            return "DIAGONAL_L_RAY_MIRROR", _diagonal_l_emitter_and_mirror

    # 4P. Vertical-Divider Segment Run-Length Periodic Projection
    if same_dim:
        def _divider_runlength_periodic_proj(g: Grid) -> Grid:
            h, w = _dims(g)
            bg = _bg_color(g)
            div_c = None
            for c in range(1, w - 1):
                col_vals = [g[r][c] for r in range(h) if g[r][c] != bg]
                if len(col_vals) >= max(3, h // 2) and len(set(col_vals)) == 1:
                    # Ensure it is a solid vertical bar (not scattered dots) and right side is empty
                    div_c = c
                    break
            if div_c is None:
                return g
            out = [list(row) for row in g]
            changed = False
            left_empty = all(g[r][c] == bg for r in range(h) for c in range(div_c))
            right_empty = all(g[r][c] == bg for r in range(h) for c in range(div_c + 1, w))
            for r in range(h):
                runs: List[Tuple[int, int]] = []
                if right_empty:
                    c = 0
                    while c < div_c:
                        if g[r][c] != bg:
                            col = g[r][c]
                            j = c
                            while j < div_c and g[r][j] == col:
                                j += 1
                            runs.append((col, j - c))
                            c = j
                        else:
                            c += 1
                    for col, period in runs:
                        pos = div_c + 1
                        while pos < w:
                            out[r][pos] = col
                            changed = True
                            pos += period
                elif left_empty:
                    c = w - 1
                    while c > div_c:
                        if g[r][c] != bg:
                            col = g[r][c]
                            j = c
                            while j > div_c and g[r][j] == col:
                                j -= 1
                            runs.append((col, c - j))
                            c = j
                        else:
                            c -= 1
                    for col, period in runs:
                        pos = div_c - 1
                        while pos >= 0:
                            out[r][pos] = col
                            changed = True
                            pos -= period
            return tuple(tuple(row) for row in out) if changed else g

        if all(_divider_runlength_periodic_proj(x) == y for x, y in train_pairs):
            return "DIVIDER_RUNLENGTH_PERIODIC_PROJ", _divider_runlength_periodic_proj

    return None


# ---------------------------------------------------------------------------
# Family 5: Predicate-Gated Object Algebra (Auto-Induce Filter + Transform)
# ---------------------------------------------------------------------------

def _induce_predicate_object_transform(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Induce a universal predicate P(obj) over computed invariants separating modified
    from preserved objects across ALL train pairs, paired with a universal object action."""
    if not train_pairs or not all(_dims(x) == _dims(y) for x, y in train_pairs):
        return None

    def _obj_feats(g: Grid, bg: int) -> List[Dict[str, Any]]:
        objs = _extract_components(g, bg=bg, diag=False, same_color=True)
        if not objs:
            return []
        areas = [o["area"] for o in objs]
        min_a, max_a = min(areas), max(areas)
        shape_cnt = Counter(o["rel_mask"] for o in objs)
        col_cnt = Counter(o["color"] for o in objs)
        hole_max = max(o["holes"] for o in objs)
        for o in objs:
            o["is_largest"] = o["area"] == max_a
            o["is_smallest"] = o["area"] == min_a
            o["unique_shape"] = shape_cnt[o["rel_mask"]] == 1
            o["unique_color"] = col_cnt[o["color"]] == 1
            o["has_holes"] = o["holes"] > 0
            o["most_holes"] = hole_max > 0 and o["holes"] == hole_max
        return objs

    predicates: List[Tuple[str, Callable[[Dict[str, Any]], bool]]] = [
        ("all", lambda o: True),
        ("has_holes", lambda o: o["has_holes"]),
        ("no_holes", lambda o: not o["has_holes"]),
        ("most_holes", lambda o: o["most_holes"]),
        ("touches_border", lambda o: o["touches_border"]),
        ("interior", lambda o: not o["touches_border"]),
        ("is_rect", lambda o: o["is_rect"]),
        ("not_rect", lambda o: not o["is_rect"]),
        ("is_largest", lambda o: o["is_largest"]),
        ("is_smallest", lambda o: o["is_smallest"]),
        ("unique_shape", lambda o: o["unique_shape"]),
        ("unique_color", lambda o: o["unique_color"]),
        ("area_gt_1", lambda o: o["area"] > 1),
        ("area_eq_1", lambda o: o["area"] == 1),
    ]

    # Collect distinct non-bg output colors observed in diff cells across train
    diff_colors: set[int] = set()
    for x, y in train_pairs:
        bg = _bg_color(x)
        for rx, ry in zip(x, y):
            for vx, vy in zip(rx, ry):
                if vx != vy and vy != bg:
                    diff_colors.add(vy)
    if len(diff_colors) > 5:
        diff_colors = set(sorted(diff_colors)[:5])

    def _make_action(act_kind: str, param: int = 0) -> Callable[[Grid, List[Dict[str, Any]], int], Grid]:
        def _run(g: Grid, objs: List[Dict[str, Any]], bg: int) -> Grid:
            out = [list(r) for r in g]
            for o in objs:
                if act_kind == "erase":
                    for cr, cc, _ in o["cells"]:
                        out[cr][cc] = bg
                elif act_kind == "recolor":
                    for cr, cc, _ in o["cells"]:
                        out[cr][cc] = param
                elif act_kind == "fill_bbox":
                    r0, c0, r1, c1 = o["bbox"]
                    col = param if param >= 0 else o["color"]
                    for rr in range(r0, r1 + 1):
                        for cc in range(c0, c1 + 1):
                            if out[rr][cc] == bg:
                                out[rr][cc] = col
                elif act_kind == "fill_holes":
                    r0, c0, r1, c1 = o["bbox"]
                    col = param if param >= 0 else o["color"]
                    pts = o["pts"]
                    # Enclosed bg cells inside bbox
                    for rr in range(r0 + 1, r1):
                        for cc in range(c0 + 1, c1):
                            if (rr, cc) not in pts and out[rr][cc] == bg:
                                out[rr][cc] = col
                elif act_kind == "hollow":
                    pts = o["pts"]
                    for cr, cc, _ in o["cells"]:
                        if all((cr + dr, cc + dc) in pts for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                            out[cr][cc] = bg
            return tuple(tuple(r) for r in out)
        return _run

    actions: List[Tuple[str, Callable[[Grid, List[Dict[str, Any]], int], Grid]]] = [
        ("erase", _make_action("erase", 0)),
        ("hollow", _make_action("hollow", 0)),
        ("fill_bbox_self", _make_action("fill_bbox", -1)),
        ("fill_holes_self", _make_action("fill_holes", -1)),
    ]
    for dc in sorted(diff_colors):
        actions.append((f"recolor({dc})", _make_action("recolor", dc)))
        actions.append((f"fill_bbox({dc})", _make_action("fill_bbox", dc)))
        actions.append((f"fill_holes({dc})", _make_action("fill_holes", dc)))

    for p_name, p_fn in predicates:
        for a_name, a_fn in actions:
            def _candidate(g: Grid, _pf=p_fn, _af=a_fn) -> Grid:
                bg = _bg_color(g)
                objs = [o for o in _obj_feats(g, bg) if _pf(o)]
                return _af(g, objs, bg)
            if all(_candidate(x) == y for x, y in train_pairs):
                return f"PRED_OBJ[{p_name}->{a_name}]", _candidate

    # Rank-ordered object recoloring (area_desc, area_asc, top_down, left_right, holes_desc)
    rank_orders: List[Tuple[str, Callable[[Dict[str, Any]], Tuple[Any, ...]]]] = [
        ("area_desc", lambda o: (-o["area"], o["bbox"][0], o["bbox"][1])),
        ("area_asc", lambda o: (o["area"], o["bbox"][0], o["bbox"][1])),
        ("top_down", lambda o: (o["bbox"][0], o["bbox"][1])),
        ("left_right", lambda o: (o["bbox"][1], o["bbox"][0])),
        ("holes_desc", lambda o: (-o["holes"], -o["area"], o["bbox"][0], o["bbox"][1])),
    ]
    x0, y0 = train_pairs[0]
    bg0 = _bg_color(x0)
    objs0 = _extract_components(x0, bg=bg0, diag=False, same_color=True)
    if len(objs0) >= 2:
        for ord_name, key_fn in rank_orders:
            ordered0 = sorted(objs0, key=key_fn)
            palette: List[int] = []
            valid = True
            for o in ordered0:
                cols = {y0[r][c] for r, c, _ in o["cells"]}
                if len(cols) != 1:
                    valid = False
                    break
                palette.append(next(iter(cols)))
            if not valid or len(set(palette)) < 2:
                continue

            def _rank_recolor(g: Grid, _kf=key_fn, _pal=tuple(palette)) -> Grid:
                bg = _bg_color(g)
                objs = sorted(_extract_components(g, bg=bg, diag=False, same_color=True), key=_kf)
                out = [list(r) for r in g]
                for idx_o, o in enumerate(objs):
                    col = _pal[idx_o] if idx_o < len(_pal) else _pal[-1]
                    for cr, cc, _ in o["cells"]:
                        out[cr][cc] = col
                return tuple(tuple(r) for r in out)

            if all(_rank_recolor(x) == y for x, y in train_pairs):
                return f"RANK_OBJ_RECOLOR[{ord_name}]", _rank_recolor
    return None


# ---------------------------------------------------------------------------
# Family 6: Bottom-Up OE DAG Search over Composable Primitives
# ---------------------------------------------------------------------------

def _oe_score(preds: Sequence[Grid], targets: Sequence[Grid]) -> Tuple[int, int, int]:
    """Lower is better: (dim_mismatch_penalty, mismatched_cells, -matching_cells)."""
    dim_err = 0
    cell_err = 0
    for p, t in zip(preds, targets):
        hp, wp = _dims(p)
        ht, wt = _dims(t)
        if (hp, wp) != (ht, wt):
            dim_err += abs(hp - ht) + abs(wp - wt) + 1
            cell_err += abs(hp * wp - ht * wt) + ht * wt
        else:
            for rp, rt in zip(p, t):
                for vp, vt in zip(rp, rt):
                    if vp != vt:
                        cell_err += 1
    return (dim_err, cell_err, 0)


_ARC_WAKE_SLEEP_DAG = None
_ARC_WAKE_SLEEP_MACROS: Dict[str, GridOp] = {}


def _register_wake_sleep_chain(full_name: str, fns: Sequence[GridOp]) -> None:
    """Register a solved multi-op ARC chain in `nary_estitch_v1.NaryDag` for cross-task reuse."""
    global _ARC_WAKE_SLEEP_DAG
    if len(fns) < 2 or len(_ARC_WAKE_SLEEP_MACROS) >= 24:
        return
    try:
        from canonical.runtime.nary_estitch_v1 import NaryDag, ast_leaf, Term

        if _ARC_WAKE_SLEEP_DAG is None:
            _ARC_WAKE_SLEEP_DAG = NaryDag()
        parts = [p.strip() for p in full_name.split(">>")]
        t = ast_leaf(parts[0])
        for p in parts[1:]:
            t = Term("compose", (t, ast_leaf(p)))
        _ARC_WAKE_SLEEP_DAG.intern(t)
        if full_name not in _ARC_WAKE_SLEEP_MACROS:
            chain_copy = list(fns)

            def _macro(g: Grid, _fs: List[GridOp] = chain_copy) -> Grid:
                cur = g
                for f in _fs:
                    cur = f(cur)
                return cur

            _ARC_WAKE_SLEEP_MACROS[f"ws:{full_name}"] = _macro
    except Exception:
        pass


def _induce_arcgraph_object_relational(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """ARCGraph typed object-relational induction: area-rank recolor & anchor-object alignment (`0` weights)."""
    if not train_pairs or any(_dims(x) != _dims(y) for x, y in train_pairs):
        return None
    # 1. Area-rank recolor map (strictly induced from training pairs, never hardcoded colors)
    rank_to_color: Dict[int, int] = {}
    consistent_rank = True
    for x, y in train_pairs:
        bg = _bg_color(x)
        objs = sorted(_extract_components(x, bg=bg, diag=False, same_color=True), key=lambda o: (-o["area"], o["bbox"][0], o["bbox"][1]))
        if not objs:
            consistent_rank = False
            break
        for rnk, obj in enumerate(objs):
            y_cols = {int(y[r][c]) for r, c in obj["pts"]}
            if len(y_cols) != 1:
                consistent_rank = False
                break
            tc = next(iter(y_cols))
            if rnk in rank_to_color and rank_to_color[rnk] != tc:
                consistent_rank = False
                break
            rank_to_color[rnk] = tc
        if not consistent_rank:
            break
    if consistent_rank and rank_to_color:
        def _apply_area_rank(g: Grid, _rmap=dict(rank_to_color)) -> Grid:
            bg = _bg_color(g)
            out = [list(r) for r in g]
            objs = sorted(_extract_components(g, bg=bg, diag=False, same_color=True), key=lambda o: (-o["area"], o["bbox"][0], o["bbox"][1]))
            for rnk, obj in enumerate(objs):
                if rnk in _rmap:
                    nc = _rmap[rnk]
                    for rr, cc in obj["pts"]:
                        out[rr][cc] = nc
            return tuple(tuple(r) for r in out)

        if all(_apply_area_rank(x) == y for x, y in train_pairs):
            return "arcgraph_area_rank_recolor", _apply_area_rank
    return None


def _induce_cell_tree_rule(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Rule-structure cell-tree learner: maps local (fg_bool, n_orth_fg, n_diag_fg, eq_self_orth) -> target_color."""
    if not train_pairs or any(_dims(x) != _dims(y) for x, y in train_pairs):
        return None

    def _cell_key(g: Grid, r: int, c: int, bg: int) -> Tuple[int, int, int, int]:
        h, w = _dims(g)
        v = int(g[r][c])
        orth = [g[r + dr][c + dc] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w]
        diag = [g[r + dr][c + dc] for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)) if 0 <= r + dr < h and 0 <= c + dc < w]
        n_orth = sum(1 for u in orth if u != bg)
        n_diag = sum(1 for u in diag if u != bg)
        return (1 if v != bg else 0, n_orth, n_diag, sum(1 for u in orth if u == v))

    rule_map: Dict[Tuple[int, int, int, int], Tuple[str, int]] = {}  # key -> ("keep"|"const", val)
    for x, y in train_pairs:
        bg = _bg_color(x)
        h, w = _dims(x)
        for r in range(h):
            for c in range(w):
                ck = _cell_key(x, r, c, bg)
                xv, yv = int(x[r][c]), int(y[r][c])
                cur = rule_map.get(ck)
                if cur is None:
                    rule_map[ck] = ("keep", 0) if xv == yv else ("const", yv)
                elif cur[0] == "keep":
                    if xv != yv:
                        rule_map[ck] = ("const", yv)
                elif cur[1] != yv:
                    return None

    if not any(kind == "const" for kind, _ in rule_map.values()):
        return None

    def _apply_cell_tree(g: Grid, _rm=dict(rule_map)) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        out = [list(row) for row in g]
        for r in range(h):
            for c in range(w):
                act = _rm.get(_cell_key(g, r, c, bg))
                if act is not None and act[0] == "const":
                    out[r][c] = act[1]
        return tuple(tuple(row) for row in out)

    if all(_apply_cell_tree(x) == y for x, y in train_pairs):
        return "arc_cell_tree_rule", _apply_cell_tree
    return None


def _zbdd_grid_signature(g: Grid) -> Tuple[Tuple[int, int], int]:
    """ARC-AGI-HIN ZBDD-style sparse non-background canonical bitset signature (O(|non_bg|))."""
    h, w = _dims(g)
    bg = _bg_color(g)
    acc = 0
    for r in range(h):
        row = g[r]
        for c in range(w):
            v = int(row[c])
            if v != bg:
                acc ^= (1 << (((r * w + c) * 10 + (v % 10)) & 63))
                acc = (acc * 1315423911 + ((r + 1) << 16) + ((c + 1) << 8) + v) & ((1 << 64) - 1)
    return ((h, w), acc)


def _induce_arcgraph_relational_anchor_move(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """ARCGraph object-relational translation: move smallest (or rarest) object by exact relation toward largest anchor object."""
    if not train_pairs or any(_dims(x) != _dims(y) for x, y in train_pairs):
        return None
    for mode in ("to_anchor_center", "adjacent_anchor_top", "adjacent_anchor_right", "adjacent_anchor_bottom", "adjacent_anchor_left"):
        def _apply_rel(g: Grid, _mode: str = mode) -> Grid:
            bg = _bg_color(g)
            objs = sorted(_extract_components(g, bg=bg, diag=False, same_color=True), key=lambda o: (-o["area"], o["bbox"][0], o["bbox"][1]))
            if len(objs) < 2:
                return g
            anchor = objs[0]
            mover = objs[-1]
            ar0, ac0, ar1, ac1 = anchor["bbox"]
            mr0, mc0, mr1, mc1 = mover["bbox"]
            mh, mw = mr1 - mr0 + 1, mc1 - mc0 + 1
            if _mode == "to_anchor_center":
                tr0 = (ar0 + ar1 - mh + 1) // 2
                tc0 = (ac0 + ac1 - mw + 1) // 2
            elif _mode == "adjacent_anchor_top":
                tr0 = ar0 - mh
                tc0 = (ac0 + ac1 - mw + 1) // 2
            elif _mode == "adjacent_anchor_bottom":
                tr0 = ar1 + 1
                tc0 = (ac0 + ac1 - mw + 1) // 2
            elif _mode == "adjacent_anchor_left":
                tr0 = (ar0 + ar1 - mh + 1) // 2
                tc0 = ac0 - mw
            else:
                tr0 = (ar0 + ar1 - mh + 1) // 2
                tc0 = ac1 + 1
            dr, dc = tr0 - mr0, tc0 - mc0
            h, w = _dims(g)
            out = [list(row) for row in g]
            for rr, cc, _ in mover["cells"]:
                out[rr][cc] = bg
            for rr, cc, cv in mover["cells"]:
                nr, nc = rr + dr, cc + dc
                if 0 <= nr < h and 0 <= nc < w:
                    out[nr][nc] = cv
            return tuple(tuple(row) for row in out)

        if all(_apply_rel(x) == y for x, y in train_pairs):
            return f"arcgraph_rel_{mode}", _apply_rel
    return None


def _induce_arcgraph_raycast_or_spawn(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """ARC-AGI-2 topology-changing primitives: directional ray-casting from markers & orthogonal halo spawn."""
    if not train_pairs or any(_dims(x) != _dims(y) for x, y in train_pairs):
        return None
    # 1. Orthogonal or diagonal ray-casting from singleton marker cells (until non-bg obstacle or edge)
    dir_sets = (
        ("ray_hv", ((0, 1), (0, -1), (1, 0), (-1, 0))),
        ("ray_right", ((0, 1),)),
        ("ray_down", ((1, 0),)),
        ("ray_diag", ((1, 1), (1, -1), (-1, 1), (-1, -1))),
    )
    for d_name, dirs in dir_sets:
        def _apply_ray(g: Grid, _dirs=dirs) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            objs = _extract_components(g, bg=bg, diag=False, same_color=True)
            out = [list(r) for r in g]
            for obj in objs:
                if obj["area"] != 1:
                    continue
                r0, c0, col = obj["cells"][0]
                for dr, dc in _dirs:
                    rr, cc = r0 + dr, c0 + dc
                    while 0 <= rr < h and 0 <= cc < w and g[rr][cc] == bg:
                        out[rr][cc] = col
                        rr += dr
                        cc += dc
            return tuple(tuple(r) for r in out)

        if all(_apply_ray(x) == y for x, y in train_pairs):
            return f"arcgraph_{d_name}", _apply_ray

    # 2. Orthogonal 4-neighbor halo spawn around foreground cells (induced halo color)
    halo_colors: set[int] = set()
    for x, y in train_pairs:
        bg = _bg_color(x)
        h, w = _dims(x)
        for r in range(h):
            for c in range(w):
                if x[r][c] == bg and y[r][c] != bg:
                    if any(0 <= r + dr < h and 0 <= c + dc < w and x[r + dr][c + dc] != bg for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                        halo_colors.add(int(y[r][c]))
    if len(halo_colors) == 1:
        hc = next(iter(halo_colors))

        def _apply_halo(g: Grid, _hc: int = hc) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            out = [list(r) for r in g]
            for r in range(h):
                for c in range(w):
                    if g[r][c] == bg and any(0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                        out[r][c] = _hc
            return tuple(tuple(r) for r in out)

        if all(_apply_halo(x) == y for x, y in train_pairs):
            return f"arcgraph_ortho_halo:{hc}", _apply_halo
    return None


def _induce_arcgraph_inverse_diff_vsa(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """ARC-AGI-2 demand-driven inverse-diff + VSAJoin compositional families:
    1) Enclosed-hole fill (constant or enclosing-border color);
    2) 2D tiling / mirror-tiling / Kronecker self-fractal;
    3) Bounding-box crop (non-bg, largest object, rarest color).
    """
    if not train_pairs:
        return None
    train_pairs = [
        (tuple(tuple(int(v) for v in r) for r in x), tuple(tuple(int(v) for v in r) for r in y))
        for x, y in train_pairs
    ]
    # 1. Enclosed-hole fill (same dims)
    if all(_dims(x) == _dims(y) for x, y in train_pairs):
        def _find_holes(g: Grid) -> List[Tuple[List[Tuple[int, int]], set[int]]]:
            bg = _bg_color(g)
            h, w = _dims(g)
            vis = [[False] * w for _ in range(h)]
            holes: List[Tuple[List[Tuple[int, int]], set[int]]] = []
            for r in range(h):
                for c in range(w):
                    if g[r][c] == bg and not vis[r][c]:
                        q = [(r, c)]
                        vis[r][c] = True
                        comp: List[Tuple[int, int]] = []
                        borders: set[int] = set()
                        touches_edge = False
                        i = 0
                        while i < len(q):
                            rr, cc = q[i]
                            i += 1
                            comp.append((rr, cc))
                            if rr == 0 or rr == h - 1 or cc == 0 or cc == w - 1:
                                touches_edge = True
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                nr, nc = rr + dr, cc + dc
                                if 0 <= nr < h and 0 <= nc < w:
                                    if g[nr][nc] == bg and not vis[nr][nc]:
                                        vis[nr][nc] = True
                                        q.append((nr, nc))
                                    elif g[nr][nc] != bg:
                                        borders.add(int(g[nr][nc]))
                        if not touches_edge and borders:
                            holes.append((comp, borders))
            return holes

        # Try border-color hole fill, then uniform induced hole-fill color
        def _fill_hole_border(g: Grid) -> Grid:
            out = [list(r) for r in g]
            for comp, borders in _find_holes(g):
                if len(borders) == 1:
                    bc = next(iter(borders))
                    for rr, cc in comp:
                        out[rr][cc] = bc
            return tuple(tuple(r) for r in out)

        if any(_find_holes(x) for x, _ in train_pairs) and all(_fill_hole_border(x) == y for x, y in train_pairs):
            return "arcgraph_hole_fill_border", _fill_hole_border

        hole_fill_cols: set[int] = set()
        for x, y in train_pairs:
            for comp, _ in _find_holes(x):
                for rr, cc in comp:
                    if y[rr][cc] != x[rr][cc]:
                        hole_fill_cols.add(int(y[rr][cc]))
        if len(hole_fill_cols) == 1:
            fc = next(iter(hole_fill_cols))

            def _fill_hole_const(g: Grid, _fc: int = fc) -> Grid:
                out = [list(r) for r in g]
                for comp, _ in _find_holes(g):
                    for rr, cc in comp:
                        out[rr][cc] = _fc
                return tuple(tuple(r) for r in out)

            if all(_fill_hole_const(x) == y for x, y in train_pairs):
                return f"arcgraph_hole_fill_const:{fc}", _fill_hole_const

    # 2. 2D Tiling / Mirror-Tiling / Kronecker self-fractal (dims(y) = (kh*h, kw*w))
    ratios = []
    for x, y in train_pairs:
        hx, wx = _dims(x)
        hy, wy = _dims(y)
        if hx > 0 and wx > 0 and hy >= hx and wy >= wx and hy % hx == 0 and wy % wx == 0:
            ratios.append((hy // hx, wy // wx))
        else:
            ratios = []
            break
    if ratios and len(set(ratios)) == 1 and ratios[0] != (1, 1):
        kh, kw = ratios[0]
        for tmode in ("plain", "checker_hflip", "checker_hvflip", "kronecker_self"):
            def _apply_tile(g: Grid, _kh: int = kh, _kw: int = kw, _tm: str = tmode) -> Grid:
                h, w = _dims(g)
                bg = _bg_color(g)
                out = [[bg] * (w * _kw) for _ in range(h * _kh)]
                for br in range(_kh):
                    for bc in range(_kw):
                        if _tm == "kronecker_self":
                            if br >= h or bc >= w or g[br][bc] == bg:
                                continue
                        for r in range(h):
                            for c in range(w):
                                sr = (h - 1 - r) if (_tm == "checker_hvflip" and (br % 2 == 1)) else r
                                sc = (w - 1 - c) if (_tm in ("checker_hflip", "checker_hvflip") and ((br + bc) % 2 == 1 if _tm == "checker_hflip" else bc % 2 == 1)) else c
                                out[br * h + r][bc * w + c] = g[sr][sc]
                return tuple(tuple(row) for row in out)

            if all(_apply_tile(x) == y for x, y in train_pairs):
                return f"arcgraph_vsa_tile:{tmode}:{kh}x{kw}", _apply_tile

    # 3. Bounding-box crop (non-bg, largest object, smallest object)
    if all(_dims(y)[0] <= _dims(x)[0] and _dims(y)[1] <= _dims(x)[1] for x, y in train_pairs):
        for cmode in ("crop_non_bg", "crop_largest_obj", "crop_smallest_obj"):
            def _apply_crop(g: Grid, _cm: str = cmode) -> Grid:
                bg = _bg_color(g)
                h, w = _dims(g)
                if _cm == "crop_non_bg":
                    pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != bg]
                    if not pts:
                        return g
                    r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
                    c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
                    return tuple(tuple(g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))
                objs = _extract_components(g, bg=bg, diag=False, same_color=True)
                if not objs:
                    return g
                objs.sort(key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
                target = objs[-1] if _cm == "crop_largest_obj" else objs[0]
                r0, c0, r1, c1 = target["bbox"]
                return tuple(tuple(g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))

            if all(_apply_crop(x) == y for x, y in train_pairs):
                return f"arcgraph_{cmode}", _apply_crop
    return None


def _induce_arcgraph_object_rank_ops(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """arXiv:2611.13831 object-aware rank selection & rank recoloring across arbitrary object counts/colors."""
    if not train_pairs:
        return None
    pairs = [
        (tuple(tuple(int(v) for v in r) for r in x), tuple(tuple(int(v) for v in r) for r in y))
        for x, y in train_pairs
    ]
    if any(_dims(x) != _dims(y) for x, y in pairs):
        return None

    # 1. Mask-keep only largest or smallest object (or unique-color singleton object)
    for kmode in ("keep_largest_obj", "keep_smallest_obj"):
        def _apply_keep(g: Grid, _km: str = kmode) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            objs = sorted(_extract_components(g, bg=bg, diag=False, same_color=True), key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
            if not objs:
                return g
            pick = objs[-1] if _km == "keep_largest_obj" else objs[0]
            out = [[bg] * w for _ in range(h)]
            for rr, cc, cv in pick["cells"]:
                out[rr][cc] = cv
            return tuple(tuple(r) for r in out)

        if all(_apply_keep(x) == y for x, y in pairs):
            return f"arcgraph_{kmode}", _apply_keep

    # 2. Recolor largest/smallest object to induced constant color or rank palette
    target_cols_largest: set[int] = set()
    for x, y in pairs:
        bg = _bg_color(x)
        objs = sorted(_extract_components(x, bg=bg, diag=False, same_color=True), key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
        if not objs:
            continue
        for rr, cc, cv in objs[-1]["cells"]:
            if y[rr][cc] != cv:
                target_cols_largest.add(int(y[rr][cc]))
    if len(target_cols_largest) == 1:
        tc_l = next(iter(target_cols_largest))

        def _apply_recolor_largest(g: Grid, _tc: int = tc_l) -> Grid:
            bg = _bg_color(g)
            objs = sorted(_extract_components(g, bg=bg, diag=False, same_color=True), key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
            if not objs:
                return g
            out = [list(r) for r in g]
            for rr, cc, _ in objs[-1]["cells"]:
                out[rr][cc] = _tc
            return tuple(tuple(r) for r in out)

        if all(_apply_recolor_largest(x) == y for x, y in pairs):
            return f"arcgraph_recolor_largest:{tc_l}", _apply_recolor_largest
    return None


def _induce_arcgraph_vsa_object_recolor_map(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Two-stage ARC-VSA object-relational synthesis: invariant object-shape matching & conditional recolor."""
    if not train_pairs:
        return None
    pairs = [
        (tuple(tuple(int(v) for v in r) for r in x), tuple(tuple(int(v) for v in r) for r in y))
        for x, y in train_pairs
    ]
    if any(_dims(x) != _dims(y) for x, y in pairs):
        return None

    # Predicate-conditioned object recoloring: touches_border vs interior
    border_cols: set[int] = set()
    interior_cols: set[int] = set()
    for x, y in pairs:
        bg = _bg_color(x)
        h, w = _dims(x)
        for obj in _extract_components(x, bg=bg, diag=False, same_color=True):
            r0, c0, r1, c1 = obj["bbox"]
            touches = r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1
            out_cols = {int(y[rr][cc]) for rr, cc, _ in obj["cells"]}
            if len(out_cols) != 1:
                border_cols.add(-1)
                break
            oc = next(iter(out_cols))
            (border_cols if touches else interior_cols).add(oc)
    if -1 not in border_cols and len(border_cols) == 1 and len(interior_cols) == 1 and border_cols != interior_cols:
        bc, ic = next(iter(border_cols)), next(iter(interior_cols))

        def _apply_bi(g: Grid, _bc: int = bc, _ic: int = ic) -> Grid:
            bg = _bg_color(g)
            h, w = _dims(g)
            out = [list(r) for r in g]
            for obj in _extract_components(g, bg=bg, diag=False, same_color=True):
                r0, c0, r1, c1 = obj["bbox"]
                touches = r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1
                col = _bc if touches else _ic
                for rr, cc, _ in obj["cells"]:
                    out[rr][cc] = col
            return tuple(tuple(r) for r in out)

        if all(_apply_bi(x) == y for x, y in pairs):
            return f"arcgraph_vsa_border_interior:{bc}:{ic}", _apply_bi

    # Deterministic input-color -> output-color global map (excluding bg)
    cmap: Dict[int, int] = {}
    for x, y in pairs:
        bg = _bg_color(x)
        h, w = _dims(x)
        for r in range(h):
            for c in range(w):
                xv, yv = int(x[r][c]), int(y[r][c])
                if xv != bg:
                    if xv in cmap and cmap[xv] != yv:
                        return None
                    cmap[xv] = yv
    if cmap and any(k != v for k, v in cmap.items()):
        def _apply_cmap(g: Grid, _cm: Dict[int, int] = dict(cmap)) -> Grid:
            return tuple(tuple(_cm.get(int(v), int(v)) for v in r) for r in g)

        if all(_apply_cmap(x) == y for x, y in pairs):
            return "arcgraph_vsa_color_map", _apply_cmap
    return None


def _induce_object_relational_summary(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Compositional object-to-grid summarizer: extract objects -> sort -> project scalar metric to bar/row/col grid."""
    if not pairs or any(len(y) == 0 or len(y[0]) == 0 for _, y in pairs):
        return None
    order_modes = ("reading", "area_desc", "area_asc", "color_asc", "col_first")
    metric_modes = ("area", "bh", "bw", "max_dim", "holes_plus1")
    # Trigger 1D object-palette sequences when all outputs are 1xN or Nx1
    if all(len(y) == 1 or len(y[0]) == 1 for _, y in pairs):
        for diag_flag in (True, False):
            for same_col_flag in (True, False):
                for om in order_modes:
                    for orient in ("palette_row", "palette_col"):
                        def _make_pal(
                            _diag: bool = diag_flag,
                            _sc: bool = same_col_flag,
                            _om: str = om,
                            _or: str = orient,
                        ) -> GridOp:
                            def _pfn(g: Grid) -> Grid:
                                bg = _bg_color(g)
                                objs = _extract_components(g, bg=bg, diag=_diag, same_color=_sc)
                                if not objs:
                                    return g
                                if _om == "reading":
                                    objs.sort(key=lambda o: (o["bbox"][0], o["bbox"][1]))
                                elif _om == "area_desc":
                                    objs.sort(key=lambda o: (-o["area"], o["bbox"][0], o["bbox"][1]))
                                elif _om == "area_asc":
                                    objs.sort(key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
                                elif _om == "color_asc":
                                    objs.sort(key=lambda o: (o["color"], o["bbox"][0], o["bbox"][1]))
                                else:
                                    objs.sort(key=lambda o: (o["bbox"][1], o["bbox"][0]))
                                cols = [
                                    int(o["color"]) if int(o["color"]) >= 0 else Counter(cv for _, _, cv in o["cells"]).most_common(1)[0][0]
                                    for o in objs
                                ]
                                return (tuple(cols),) if _or == "palette_row" else tuple((c,) for c in cols)
                            return _pfn
                        pfn = _make_pal()
                        try:
                            if all(pfn(x) == y for x, y in pairs):
                                return f"obj_rel_summary:{om}:{orient}:d{int(diag_flag)}s{int(same_col_flag)}", pfn
                        except Exception:
                            continue
    # Trigger when output dims match object counts or scalar object metrics (bars/ranks)
    for diag_flag in (True, False):
        for same_col_flag in (True, False):
            for om in order_modes:
                for mm in metric_modes:
                    for orient in ("hbar", "vbar"):
                        for pad_input_dim in (False, True):
                            def _make_summary(
                                _diag: bool = diag_flag,
                                _sc: bool = same_col_flag,
                                _om: str = om,
                                _mm: str = mm,
                                _or: str = orient,
                                _pin: bool = pad_input_dim,
                            ) -> GridOp:
                                def _fn(g: Grid) -> Grid:
                                    bg = _bg_color(g)
                                    gh, gw = _dims(g)
                                    objs = _extract_components(g, bg=bg, diag=_diag, same_color=_sc)
                                    if not objs:
                                        return g
                                    if _om == "reading":
                                        objs.sort(key=lambda o: (o["bbox"][0], o["bbox"][1]))
                                    elif _om == "area_desc":
                                        objs.sort(key=lambda o: (-o["area"], o["bbox"][0], o["bbox"][1]))
                                    elif _om == "area_asc":
                                        objs.sort(key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
                                    elif _om == "color_asc":
                                        objs.sort(key=lambda o: (o["color"], o["bbox"][0], o["bbox"][1]))
                                    else:
                                        objs.sort(key=lambda o: (o["bbox"][1], o["bbox"][0]))

                                    def _metric(o: Mapping[str, Any]) -> int:
                                        if _mm == "area":
                                            return int(o["area"])
                                        if _mm == "bh":
                                            return int(o["bh"])
                                        if _mm == "bw":
                                            return int(o["bw"])
                                        if _mm == "max_dim":
                                            return max(int(o["bh"]), int(o["bw"]))
                                        return int(o["holes"]) + 1

                                    def _obj_color(o: Mapping[str, Any]) -> int:
                                        if int(o["color"]) >= 0:
                                            return int(o["color"])
                                        return Counter(cv for _, _, cv in o["cells"]).most_common(1)[0][0]

                                    lengths = [_metric(o) for o in objs]
                                    colors = [_obj_color(o) for o in objs]
                                    span = (gw if _or == "hbar" else gh) if _pin else (max(lengths) if lengths else 1)
                                    if span <= 0 or span > 64 or (_pin and max(lengths) > span):
                                        return g
                                    if _or == "hbar":
                                        return tuple(tuple(([col] * ln) + [bg] * (span - ln)) for col, ln in zip(colors, lengths))
                                    cols_n = len(objs)
                                    return tuple(tuple(colors[c] if (span - 1 - r) < lengths[c] else bg for c in range(cols_n)) for r in range(span))

                                return _fn

                            cand_fn = _make_summary()
                            try:
                                if all(cand_fn(x) == y for x, y in pairs):
                                    return f"obj_rel_summary:{om}:{mm}:{orient}:d{int(diag_flag)}s{int(same_col_flag)}p{int(pad_input_dim)}", cand_fn
                            except Exception:
                                continue
    return None


def _induce_pairwise_object_relational(pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    """Pairwise object-relational operators: connect aligned pairs, keep/crop extrema, or recolor extrema objects."""
    if not pairs:
        return None
    same_dims = all(_dims(x) == _dims(y) for x, y in pairs)

    # 0. Two-step extrema selection -> tight bounding-box crop (works across dimension changes)
    def _crop_nonbg(g: Grid, bg: int) -> Grid:
        h, w = _dims(g)
        pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != bg]
        if not pts:
            return g
        r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
        c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
        return tuple(tuple(g[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))

    if not same_dims:
        for pred_name in ("largest_area", "smallest_area", "unique_color", "has_holes"):
            def _make_keep_crop(_pn: str = pred_name) -> GridOp:
                def _kcfn(g: Grid) -> Grid:
                    bg = _bg_color(g)
                    h, w = _dims(g)
                    objs = _extract_components(g, bg=bg, diag=False, same_color=True)
                    if not objs:
                        return g
                    max_a = max(o["area"] for o in objs)
                    min_a = min(o["area"] for o in objs)
                    col_cnt = Counter(o["color"] for o in objs)
                    out = [[bg] * w for _ in range(h)]
                    for o in objs:
                        keep = (
                            (o["area"] == max_a) if _pn == "largest_area"
                            else (o["area"] == min_a) if _pn == "smallest_area"
                            else (col_cnt[o["color"]] == 1) if _pn == "unique_color"
                            else (o["holes"] > 0)
                        )
                        if keep:
                            for rr, cc, cv in o["cells"]:
                                out[rr][cc] = cv
                    return _crop_nonbg(tuple(tuple(r) for r in out), bg)
                return _kcfn
            kcfn = _make_keep_crop()
            try:
                if all(kcfn(x) == y for x, y in pairs):
                    return f"pairwise_keep_crop:{pred_name}", kcfn
            except Exception:
                continue
        return None

    # 1. Connect horizontally or vertically aligned pairs of objects (same color or any color)
    for same_col_req in (True, False):
        for axis in ("hv", "h", "v"):
            def _make_conn(_sc: bool = same_col_req, _ax: str = axis) -> GridOp:
                def _cfn(g: Grid) -> Grid:
                    bg = _bg_color(g)
                    h, w = _dims(g)
                    objs = _extract_components(g, bg=bg, diag=False, same_color=True)
                    out = [list(r) for r in g]
                    for i in range(len(objs)):
                        for j in range(i + 1, len(objs)):
                            o1, o2 = objs[i], objs[j]
                            if _sc and o1["color"] != o2["color"]:
                                continue
                            col = int(o1["color"]) if o1["color"] == o2["color"] else int(o1["color"])
                            for r1, c1, _ in o1["cells"]:
                                for r2, c2, _ in o2["cells"]:
                                    if _ax in ("hv", "h") and r1 == r2 and abs(c1 - c2) > 1:
                                        lo_c, hi_c = min(c1, c2), max(c1, c2)
                                        if all(g[r1][cc] == bg for cc in range(lo_c + 1, hi_c)):
                                            for cc in range(lo_c + 1, hi_c):
                                                out[r1][cc] = col
                                    if _ax in ("hv", "v") and c1 == c2 and abs(r1 - r2) > 1:
                                        lo_r, hi_r = min(r1, r2), max(r1, r2)
                                        if all(g[rr][c1] == bg for rr in range(lo_r + 1, hi_r)):
                                            for rr in range(lo_r + 1, hi_r):
                                                out[rr][c1] = col
                    return tuple(tuple(r) for r in out)
                return _cfn
            cfn = _make_conn()
            if all(cfn(x) == y for x, y in pairs):
                return f"pairwise_connect:{axis}:sc{int(same_col_req)}", cfn

    # 2. Keep only objects satisfying an extrema/uniqueness predicate relative to all other objects
    for pred_name in ("largest_area", "smallest_area", "unique_color", "has_holes"):
        def _make_ext(_pn: str = pred_name) -> GridOp:
            def _efn(g: Grid) -> Grid:
                bg = _bg_color(g)
                h, w = _dims(g)
                objs = _extract_components(g, bg=bg, diag=False, same_color=True)
                if not objs:
                    return g
                max_a = max(o["area"] for o in objs)
                min_a = min(o["area"] for o in objs)
                col_cnt = Counter(o["color"] for o in objs)
                out = [[bg] * w for _ in range(h)]
                for o in objs:
                    keep = (
                        (o["area"] == max_a) if _pn == "largest_area"
                        else (o["area"] == min_a) if _pn == "smallest_area"
                        else (col_cnt[o["color"]] == 1) if _pn == "unique_color"
                        else (o["holes"] > 0)
                    )
                    if keep:
                        for rr, cc, cv in o["cells"]:
                            out[rr][cc] = cv
                return tuple(tuple(r) for r in out)
            return _efn
        efn = _make_ext()
        if all(efn(x) == y for x, y in pairs):
            return f"pairwise_keep:{pred_name}", efn

    # 3. Recolor ONLY objects satisfying an extrema/uniqueness predicate to an induced color
    cand_colors = sorted({int(v) for _, y in pairs for r in y for v in r if int(v) != _bg_color(y)})
    for pred_name in ("largest_area", "smallest_area", "unique_color", "has_holes"):
        for tc in cand_colors:
            def _make_recol(_pn: str = pred_name, _tc: int = tc) -> GridOp:
                def _rfn(g: Grid) -> Grid:
                    bg = _bg_color(g)
                    objs = _extract_components(g, bg=bg, diag=False, same_color=True)
                    if not objs:
                        return g
                    max_a = max(o["area"] for o in objs)
                    min_a = min(o["area"] for o in objs)
                    col_cnt = Counter(o["color"] for o in objs)
                    out = [list(r) for r in g]
                    for o in objs:
                        hit = (
                            (o["area"] == max_a) if _pn == "largest_area"
                            else (o["area"] == min_a) if _pn == "smallest_area"
                            else (col_cnt[o["color"]] == 1) if _pn == "unique_color"
                            else (o["holes"] > 0)
                        )
                        if hit:
                            for rr, cc, _ in o["cells"]:
                                out[rr][cc] = _tc
                    return tuple(tuple(r) for r in out)
                return _rfn
            rfn = _make_recol()
            if all(rfn(x) == y for x, y in pairs):
                return f"pairwise_recolor:{pred_name}:{tc}", rfn
    return None


def synthesize_arc_oe_program(
    train_pairs: Sequence[Tuple[Sequence[Sequence[int]], Sequence[Sequence[int]]]],
    *,
    budget_ms: float = 350.0,
    extra_ops: Optional[Mapping[str, GridOp]] = None,
) -> Optional[Tuple[str, GridOp, Optional[Dict[int, int]]]]:
    """Run computed-basis families + bounded bottom-up OE beam search (`depth <= 3`) + Wake-Sleep E-Stitch."""
    t0 = time.perf_counter()
    deadline = t0 + max(0.02, budget_ms / 1000.0)
    pairs: List[Tuple[Grid, Grid]] = [(_to_grid(x), _to_grid(y)) for x, y in train_pairs]
    if not pairs:
        return None
    targets = [y for _, y in pairs]

    # 1. Computed-basis analytical families (fast, exact, O(1..k) per task)
    for family_fn in (
        _induce_tiling_and_kronecker,
        _induce_periodic_extrapolation,
        _induce_lattice_operators,
        _induce_structural_domain_ops,
        _induce_object_relational_summary,
        _induce_pairwise_object_relational,
        _induce_predicate_object_transform,
        _induce_arcgraph_object_relational,
        _induce_arcgraph_relational_anchor_move,
        _induce_arcgraph_raycast_or_spawn,
        _induce_arcgraph_inverse_diff_vsa,
        _induce_arcgraph_object_rank_ops,
        _induce_arcgraph_vsa_object_recolor_map,
        _induce_cell_tree_rule,
    ):
        if time.perf_counter() > deadline:
            break
        res = family_fn(pairs)
        if res is not None:
            return res[0], res[1], None

    # 2. Bidirectional Meet-in-the-Middle Bottom-Up OE Beam Search (`depth 1..3` x inverse target D4/crop)
    def _drop_bg_rows(g: Grid) -> Grid:
        bg = _bg_color(g)
        kept = tuple(r for r in g if any(v != bg for v in r))
        return kept if kept else g

    def _drop_bg_cols(g: Grid) -> Grid:
        bg = _bg_color(g)
        h, w = _dims(g)
        cols = [c for c in range(w) if any(g[r][c] != bg for r in range(h))]
        return tuple(tuple(g[r][c] for c in cols) for r in range(h)) if cols else g

    def _dedup_rows(g: Grid) -> Grid:
        out = [g[0]]
        for r in g[1:]:
            if r != out[-1]:
                out.append(r)
        return tuple(out)

    def _dedup_cols(g: Grid) -> Grid:
        h, w = _dims(g)
        if w <= 1:
            return g
        keep = [0]
        for c in range(1, w):
            if any(g[r][c] != g[r][keep[-1]] for r in range(h)):
                keep.append(c)
        return tuple(tuple(g[r][c] for c in keep) for r in range(h))

    def _grav(g: Grid, direction: int) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        if direction == 0:  # down
            cols = [[g[r][c] for r in range(h) if g[r][c] != bg] for c in range(w)]
            return tuple(tuple((bg if r < h - len(cols[c]) else cols[c][r - (h - len(cols[c]))]) for c in range(w)) for r in range(h))
        if direction == 1:  # up
            cols = [[g[r][c] for r in range(h) if g[r][c] != bg] for c in range(w)]
            return tuple(tuple((cols[c][r] if r < len(cols[c]) else bg) for c in range(w)) for r in range(h))
        if direction == 2:  # left
            return tuple(tuple([v for v in row if v != bg] + [bg] * row.count(bg)) for row in g)
        return tuple(tuple([bg] * row.count(bg) + [v for v in row if v != bg]) for row in g)

    def _fill_enclosed_holes(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        open_bg = [[False] * w for _ in range(h)]
        q: deque[Tuple[int, int]] = deque()
        for r in range(h):
            for c in (0, w - 1):
                if g[r][c] == bg and not open_bg[r][c]:
                    open_bg[r][c] = True
                    q.append((r, c))
        for c in range(w):
            for r in (0, h - 1):
                if g[r][c] == bg and not open_bg[r][c]:
                    open_bg[r][c] = True
                    q.append((r, c))
        while q:
            cr, cc = q.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < h and 0 <= nc < w and not open_bg[nr][nc] and g[nr][nc] == bg:
                    open_bg[nr][nc] = True
                    q.append((nr, nc))
        # Recolor enclosed bg cells using nearest enclosing non-bg color
        out = [list(row) for row in g]
        for r in range(h):
            for c in range(w):
                if g[r][c] == bg and not open_bg[r][c]:
                    nbr_cols = [g[r + dr][c + dc] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg]
                    if nbr_cols:
                        out[r][c] = Counter(nbr_cols).most_common(1)[0][0]
        # Propagate one flood pass across multi-pixel cavities
        changed = True
        while changed:
            changed = False
            for r in range(h):
                for c in range(w):
                    if out[r][c] == bg and not open_bg[r][c]:
                        nbr_cols = [out[r + dr][c + dc] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and out[r + dr][c + dc] != bg]
                        if nbr_cols:
                            out[r][c] = Counter(nbr_cols).most_common(1)[0][0]
                            changed = True
        return tuple(tuple(row) for row in out)

    def _hollow_interior(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        out = [list(row) for row in g]
        for r in range(h):
            for c in range(w):
                if g[r][c] != bg:
                    if all(0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] == g[r][c] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                        out[r][c] = bg
        return tuple(tuple(row) for row in out)

    def _keep_obj_by(g: Grid, mode: str) -> Grid:
        objs = _extract_components(g, diag=True, same_color=False)
        if not objs:
            return g
        if mode == "largest":
            sel = max(objs, key=lambda o: o["area"])
        elif mode == "smallest":
            sel = min(objs, key=lambda o: o["area"])
        elif mode == "most_holes":
            sel = max(objs, key=lambda o: (o["holes"], o["area"]))
        elif mode == "rarest_color":
            cnt = Counter(v for row in g for v in row if v != _bg_color(g))
            sel = min(objs, key=lambda o: min(cnt[c] for c in o["colors"]))
        else:
            sel = objs[0]
        r0, r1, c0, c1 = sel["r0"], sel["r1"], sel["c0"], sel["c1"]
        return tuple(tuple(g[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))

    def _mirror_inpaint_h(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        return tuple(tuple(g[r][c] if g[r][c] != bg else g[r][w - 1 - c] for c in range(w)) for r in range(h))

    def _mirror_inpaint_v(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        return tuple(tuple(g[r][c] if g[r][c] != bg else g[h - 1 - r][c] for c in range(w)) for r in range(h))

    def _connect_same_color_hv(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        out = [list(row) for row in g]
        for r in range(h):
            by_col: Dict[int, List[int]] = {}
            for c in range(w):
                if g[r][c] != bg:
                    by_col.setdefault(g[r][c], []).append(c)
            for col, cs in by_col.items():
                if len(cs) >= 2:
                    for c in range(cs[0], cs[-1] + 1):
                        if out[r][c] == bg:
                            out[r][c] = col
        for c in range(w):
            by_col_r: Dict[int, List[int]] = {}
            for r in range(h):
                if g[r][c] != bg:
                    by_col_r.setdefault(g[r][c], []).append(r)
            for col, rs in by_col_r.items():
                if len(rs) >= 2:
                    for r in range(rs[0], rs[-1] + 1):
                        if out[r][c] == bg:
                            out[r][c] = col
        return tuple(tuple(row) for row in out)

    def _drop_singletons(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        out = [list(row) for row in g]
        for r in range(h):
            for c in range(w):
                if g[r][c] != bg and not any(0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                    out[r][c] = bg
        return tuple(tuple(row) for row in out)

    def _outline_fg(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        out = [[bg] * w for _ in range(h)]
        for r in range(h):
            for c in range(w):
                if g[r][c] != bg:
                    continue
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < h and 0 <= nc < w and g[nr][nc] != bg:
                        out[r][c] = g[nr][nc]
                        break
        return tuple(tuple(row) for row in out)

    def _fill_bbox_fg(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg_color(g)
        out = [list(row) for row in g]
        for o in _extract_components(g, bg=bg, diag=False, same_color=True):
            r0, c0, r1, c1 = o["bbox"]
            col = o["color"]
            for rr in range(r0, r1 + 1):
                for cc in range(c0, c1 + 1):
                    if out[rr][cc] == bg:
                        out[rr][cc] = col
        return tuple(tuple(row) for row in out)

    base_ops: Dict[str, GridOp] = {
        "crop_nonbg": _crop_nonbg,
        "drop_bg_rows": _drop_bg_rows,
        "drop_bg_cols": _drop_bg_cols,
        "dedup_rows": _dedup_rows,
        "dedup_cols": _dedup_cols,
        "fill_holes": _fill_enclosed_holes,
        "hollow": _hollow_interior,
        "outline_fg": _outline_fg,
        "fill_bbox_fg": _fill_bbox_fg,
        "keep_largest": lambda g: _keep_obj_by(g, "largest"),
        "keep_smallest": lambda g: _keep_obj_by(g, "smallest"),
        "keep_most_holes": lambda g: _keep_obj_by(g, "most_holes"),
        "keep_rarest_obj": lambda g: _keep_obj_by(g, "rarest_color"),
        "mirror_inpaint_h": _mirror_inpaint_h,
        "mirror_inpaint_v": _mirror_inpaint_v,
        "connect_hv": _connect_same_color_hv,
        "drop_singletons": _drop_singletons,
        "gravity_down": lambda g: _grav(g, 0),
        "gravity_up": lambda g: _grav(g, 1),
        "gravity_left": lambda g: _grav(g, 2),
        "gravity_right": lambda g: _grav(g, 3),
        "rot90": lambda g: tuple(tuple(r) for r in zip(*g[::-1])) if g else g,
        "rot180": lambda g: tuple(r[::-1] for r in g[::-1]),
        "rot270": lambda g: tuple(tuple(r) for r in zip(*g))[::-1] if g else g,
        "flip_h": lambda g: tuple(r[::-1] for r in g),
        "flip_v": lambda g: g[::-1],
        "transpose": lambda g: tuple(tuple(r) for r in zip(*g)) if g else g,
    }
    if _ARC_WAKE_SLEEP_MACROS:
        for k, fn in _ARC_WAKE_SLEEP_MACROS.items():
            if k not in base_ops:
                base_ops[k] = fn
    try:
        from canonical.swe_kernel.arc_fairly_symbolic_v1 import build_hypergraph_relational_ops

        for k, fn in build_hypergraph_relational_ops(pairs).items():
            if k not in base_ops:
                base_ops[k] = fn
    except Exception:
        pass
    if extra_ops:
        for k, fn in extra_ops.items():
            if k not in base_ops and k != "id":
                base_ops[k] = fn

    # Backward meet-in-the-middle target pre-images under D4 symmetries
    inv_targets: List[Tuple[str, GridOp, List[Grid]]] = [
        ("rot90", base_ops["rot90"], [base_ops["rot270"](y) for y in targets]),
        ("rot180", base_ops["rot180"], [base_ops["rot180"](y) for y in targets]),
        ("rot270", base_ops["rot270"], [base_ops["rot90"](y) for y in targets]),
        ("flip_h", base_ops["flip_h"], [base_ops["flip_h"](y) for y in targets]),
        ("flip_v", base_ops["flip_v"], [base_ops["flip_v"](y) for y in targets]),
        ("transpose", base_ops["transpose"], [base_ops["transpose"](y) for y in targets]),
    ]

    init_states = [x for x, _ in pairs]
    seen: set[bytes] = {_gridset_digest(init_states)}
    seen_p0: set[bytes] = {_gridset_digest([init_states[0]])}
    beam: List[Tuple[Tuple[int, int, int], str, List[GridOp], List[Grid]]] = [
        (_oe_score(init_states, targets), "id", [], init_states)
    ]
    beam_deadline = t0 + 0.72 * (deadline - t0)

    for depth in range(1, 4):
        if time.perf_counter() > beam_deadline:
            break
        nxt_beam: List[Tuple[Tuple[int, int, int], str, List[GridOp], List[Grid]]] = []
        for _, nm_chain, fn_chain, cur_gs in beam[:12]:
            for op_name, op_fn in base_ops.items():
                if time.perf_counter() > beam_deadline:
                    break
                try:
                    # Demand-driven pair-0 provenance pruning: reject no-op/duplicate on pair 0 before touching pairs 1..N
                    g0 = op_fn(cur_gs[0])
                    if not g0 or not g0[0]:
                        continue
                    if len(cur_gs) > 1 and g0 == cur_gs[0] and _gridset_digest([g0]) in seen_p0:
                        if all(op_fn(g) == g for g in cur_gs[1:]):
                            continue
                    nxt_gs = [g0] + [op_fn(g) for g in cur_gs[1:]]
                except Exception:
                    continue
                dig = (_gridset_digest(nxt_gs), tuple(_zbdd_grid_signature(g) for g in nxt_gs))
                if dig in seen:
                    continue
                seen.add(dig)
                seen_p0.add(_gridset_digest([g0]))
                full_chain = fn_chain + [op_fn]
                full_name = op_name if nm_chain == "id" else f"{nm_chain} >> {op_name}"
                if nxt_gs == targets:
                    def _composed(g: Grid, _fns=list(full_chain)) -> Grid:
                        cur = g
                        for f in _fns:
                            cur = f(cur)
                        return cur
                    _register_wake_sleep_chain(full_name, full_chain)
                    return f"OE_D{depth}({full_name})", _composed, None
                # Meet-in-the-middle check against inverse D4 target pre-images (exact + color-permuted)
                for b_name, b_fn, b_pre in inv_targets:
                    if nxt_gs == b_pre:
                        def _composed_mitm(g: Grid, _fns=list(full_chain) + [b_fn]) -> Grid:
                            cur = g
                            for f in _fns:
                                cur = f(cur)
                            return cur
                        _register_wake_sleep_chain(f"{full_name} >> {b_name}", list(full_chain) + [b_fn])
                        return f"OE_MITM_D{depth + 1}({full_name} >> {b_name})", _composed_mitm, None
                    cmap_b = _induce_color_bijection(nxt_gs, b_pre)
                    if cmap_b is not None:
                        def _composed_mitm_c(g: Grid, _fns=list(full_chain), _bf=b_fn, _cm=dict(cmap_b)) -> Grid:
                            cur = g
                            for f in _fns:
                                cur = f(cur)
                            return _bf(_apply_cmap(cur, _cm))
                        _register_wake_sleep_chain(f"{full_name} >> {b_name}", list(full_chain) + [b_fn])
                        return f"OE_MITM_D{depth + 1}({full_name} >> {b_name})+CMAP", _composed_mitm_c, cmap_b
                cmap = _induce_color_bijection(nxt_gs, targets)
                if cmap is not None:
                    def _composed_c(g: Grid, _fns=list(full_chain), _cm=dict(cmap)) -> Grid:
                        cur = g
                        for f in _fns:
                            cur = f(cur)
                        return _apply_cmap(cur, _cm)
                    _register_wake_sleep_chain(full_name, full_chain)
                    return f"OE_D{depth}({full_name})+CMAP", _composed_c, cmap
                sc = _oe_score(nxt_gs, targets)
                nxt_beam.append((sc, full_name, full_chain, nxt_gs))
        if not nxt_beam:
            break
        nxt_beam.sort(key=lambda item: (item[0], len(item[2]), item[1]))
        # Pareto H-JEPA / Causal-JEPA diversity: preserve top-8 pixel-Hamming + add top-4 topological JEPA winners
        try:
            from canonical.runtime.symbolic_hjepa_v1 import jepa_grid_energy

            kept = list(nxt_beam[:8])
            kept_names = {item[1] for item in kept}
            jepa_pool = sorted(
                nxt_beam[8:36],
                key=lambda item: (
                    item[0][0],
                    sum(jepa_grid_energy(p, t) for p, t in zip(item[3], targets)),
                    item[0][1],
                    len(item[2]),
                    item[1],
                ),
            )
            for item in jepa_pool:
                if len(kept) >= 12:
                    break
                if item[1] not in kept_names:
                    kept.append(item)
                    kept_names.add(item[1])
            beam = kept
        except Exception:
            beam = nxt_beam[:12]

    # 3. `vc-refine` Near-Miss Residual Snapping, Backward SP Panel-Boolean MITM & Object-Docking Composition
    if time.perf_counter() <= deadline and beam:
        try:
            from canonical.runtime._zw_arc_relational_v1 import (
                induce_cell_tree_local_rules,
                induce_object_docking_and_ray_bounce,
                induce_panel_boolean_overlay,
            )

            for _, nm_chain, fn_chain, cur_gs in beam[:8]:
                if time.perf_counter() > deadline:
                    break
                if all(_dims(cg) == _dims(tg) for cg, tg in zip(cur_gs, targets)):
                    refine_fn = induce_cell_tree_local_rules(list(zip(cur_gs, targets)))
                    if refine_fn is not None:
                        def _refined(g: Grid, _fns=list(fn_chain), _rf=refine_fn) -> Grid:
                            cur = g
                            for f in _fns:
                                cur = f(cur)
                            return _rf(cur)

                        _register_wake_sleep_chain(f"{nm_chain} >> vc_refine", list(fn_chain) + [refine_fn])
                        return f"OE_VCREFINE({nm_chain})", _refined, None
                    dock_res = induce_object_docking_and_ray_bounce(list(zip(cur_gs, targets)))
                    if dock_res is not None:
                        d_nm, d_fn = dock_res
                        def _docked(g: Grid, _fns=list(fn_chain), _df=d_fn) -> Grid:
                            cur = g
                            for f in _fns:
                                cur = f(cur)
                            return _df(cur)

                        _register_wake_sleep_chain(f"{nm_chain} >> {d_nm}", list(fn_chain) + [d_fn])
                        return f"OE_DOCK({nm_chain} >> {d_nm})", _docked, None
                elif all(len(tg) <= len(cg) and len(tg[0]) <= len(cg[0]) and (len(tg) < len(cg) or len(tg[0]) < len(cg[0])) for cg, tg in zip(cur_gs, targets)):
                    sp_panel = induce_panel_boolean_overlay(list(zip(cur_gs, targets)))
                    if sp_panel is not None:
                        def _panel_mitm(g: Grid, _fns=list(fn_chain), _sp=sp_panel) -> Grid:
                            cur = g
                            for f in _fns:
                                cur = f(cur)
                            return _sp(cur)

                        _register_wake_sleep_chain(f"{nm_chain} >> sp_panel", list(fn_chain) + [sp_panel])
                        return f"OE_SP_PANEL({nm_chain})", _panel_mitm, None
        except Exception:
            pass

    return None
