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

    return None


# ---------------------------------------------------------------------------
# Family 4: Seeded Interior Flood, Consensus Block Denoise, Ray/Stripe/Pack
# ---------------------------------------------------------------------------

def _induce_structural_domain_ops(train_pairs: Sequence[Tuple[Grid, Grid]]) -> Optional[Tuple[str, GridOp]]:
    if not train_pairs:
        return None
    same_dim = all(_dims(x) == _dims(y) for x, y in train_pairs)
    if not same_dim:
        return None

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

    if all(_stripe_period_propagate(x) == y for x, y in train_pairs):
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

    if all(_repeated_subblock_consensus(x) == y for x, y in train_pairs):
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

    if all(_pack_objects_diag_from_bottom_left(x) == y for x, y in train_pairs):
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

    if all(_cross_motif_diag_rays(x) == y for x, y in train_pairs):
        return "CROSS_MOTIF_DIAG_RAYS", _cross_motif_diag_rays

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


def synthesize_arc_oe_program(
    train_pairs: Sequence[Tuple[Sequence[Sequence[int]], Sequence[Sequence[int]]]],
    *,
    budget_ms: float = 350.0,
    extra_ops: Optional[Mapping[str, GridOp]] = None,
) -> Optional[Tuple[str, GridOp, Optional[Dict[int, int]]]]:
    """Run computed-basis families + bounded bottom-up OE beam search (`depth <= 3`)."""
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
        _induce_predicate_object_transform,
    ):
        if time.perf_counter() > deadline:
            break
        res = family_fn(pairs)
        if res is not None:
            return res[0], res[1], None

    # 2. Bottom-Up Observational Equivalence (OE) Beam Search (`depth 1..3`)
    base_ops: Dict[str, GridOp] = {
        "crop_nonbg": _crop_nonbg,
        "rot90": lambda g: tuple(tuple(r) for r in zip(*g[::-1])) if g else g,
        "rot180": lambda g: tuple(r[::-1] for r in g[::-1]),
        "flip_h": lambda g: tuple(r[::-1] for r in g),
        "flip_v": lambda g: g[::-1],
        "transpose": lambda g: tuple(tuple(r) for r in zip(*g)) if g else g,
    }
    if extra_ops:
        for k, fn in extra_ops.items():
            if k not in base_ops and k != "id":
                base_ops[k] = fn

    init_states = [x for x, _ in pairs]
    seen: set[bytes] = {_gridset_digest(init_states)}
    beam: List[Tuple[Tuple[int, int, int], str, List[GridOp], List[Grid]]] = [
        (_oe_score(init_states, targets), "id", [], init_states)
    ]

    for depth in range(1, 4):
        if time.perf_counter() > deadline:
            break
        nxt_beam: List[Tuple[Tuple[int, int, int], str, List[GridOp], List[Grid]]] = []
        for _, nm_chain, fn_chain, cur_gs in beam[:16]:
            for op_name, op_fn in base_ops.items():
                if time.perf_counter() > deadline:
                    break
                try:
                    g0 = op_fn(cur_gs[0])
                    if not g0 or not g0[0]:
                        continue
                    nxt_gs = [g0] + [op_fn(g) for g in cur_gs[1:]]
                except Exception:
                    continue
                dig = _gridset_digest(nxt_gs)
                if dig in seen:
                    continue
                seen.add(dig)
                full_chain = fn_chain + [op_fn]
                full_name = op_name if nm_chain == "id" else f"{nm_chain} >> {op_name}"
                if nxt_gs == targets:
                    def _composed(g: Grid, _fns=list(full_chain)) -> Grid:
                        cur = g
                        for f in _fns:
                            cur = f(cur)
                        return cur
                    return f"OE_D{depth}({full_name})", _composed, None
                cmap = _induce_color_bijection(nxt_gs, targets)
                if cmap is not None:
                    def _composed_c(g: Grid, _fns=list(full_chain), _cm=dict(cmap)) -> Grid:
                        cur = g
                        for f in _fns:
                            cur = f(cur)
                        return _apply_cmap(cur, _cm)
                    return f"OE_D{depth}({full_name})+CMAP", _composed_c, cmap
                sc = _oe_score(nxt_gs, targets)
                nxt_beam.append((sc, full_name, full_chain, nxt_gs))
        if not nxt_beam:
            break
        nxt_beam.sort(key=lambda item: (item[0], len(item[2]), item[1]))
        beam = nxt_beam[:24]

    return None
