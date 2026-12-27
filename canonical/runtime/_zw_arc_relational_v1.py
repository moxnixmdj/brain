"""Zero-Weight Compositional Object-Relational & MDL ARC-AGI Synthesizers.

Pure universal geometric, topological, symmetry, ray-visibility, divider-panel,
object-graph, and MDL-ranked cellular induction primitives (0 neural weights,
0 task-specific hardcoding). Designed to compose cleanly inside
`ArcGestaltEStitchSolver.solve_task`.
"""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

Grid = tuple[tuple[int, ...], ...]


def _dims(g: Grid) -> tuple[int, int]:
    return (len(g), len(g[0]) if g else 0)


def _bg(g: Grid) -> int:
    flat = [v for row in g for v in row]
    if not flat:
        return 0
    cnt = Counter(flat)
    top = cnt.most_common(1)[0][1]
    if 0 in cnt and cnt[0] >= top * 0.5:
        return 0
    return cnt.most_common(1)[0][0]


# ---------------------------------------------------------------------------
# 1. Test-Time MDL Symmetry & 2D Lattice Inpainting (CompressARC-inspired)
# ---------------------------------------------------------------------------

def induce_mdl_symmetry_and_lattice(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Infer exact dihedral/translational symmetry + optional mask/occluder color via MDL."""
    if not train_pairs or not all(_dims(x) == _dims(y) for x, y in train_pairs):
        return None

    # Identify candidate mask/bg colors that get overwritten in outputs
    overwritten: Counter[int] = Counter()
    for x, y in train_pairs:
        h, w = _dims(x)
        for r in range(h):
            for c in range(w):
                if x[r][c] != y[r][c]:
                    overwritten[x[r][c]] += 1
    if not overwritten:
        return None
    mask_cands: List[Optional[int]] = [c for c, _ in overwritten.most_common(3)]

    def _orbit(r: int, c: int, h: int, w: int, mode: str) -> list[tuple[int, int]]:
        if mode == "H":
            return [(r, c), (r, w - 1 - c)]
        if mode == "V":
            return [(r, c), (h - 1 - r, c)]
        if mode == "HV":
            return [(r, c), (r, w - 1 - c), (h - 1 - r, c), (h - 1 - r, w - 1 - c)]
        if mode == "ROT180":
            return [(r, c), (h - 1 - r, w - 1 - c)]
        if mode == "D1" and h == w:
            return [(r, c), (c, r)]
        if mode == "D2" and h == w:
            return [(r, c), (w - 1 - c, h - 1 - r)]
        if mode == "D4_4" and h == w:
            return [
                (r, c),
                (c, h - 1 - r),
                (h - 1 - r, w - 1 - c),
                (w - 1 - c, r),
            ]
        if mode == "D4_8" and h == w:
            return [
                (r, c), (r, w - 1 - c), (h - 1 - r, c), (h - 1 - r, w - 1 - c),
                (c, r), (c, h - 1 - r), (w - 1 - c, r), (w - 1 - c, h - 1 - r),
            ]
        return [(r, c)]

    for mask_c in mask_cands:
        for mode in ("D4_8", "D4_4", "HV", "D1", "D2", "ROT180", "H", "V"):
            def _sym_fill(g: Grid, _mc: int = mask_c, _md: str = mode) -> Grid:
                h, w = _dims(g)
                out = [list(row) for row in g]
                for r in range(h):
                    for c in range(w):
                        if out[r][c] == _mc:
                            vals = [g[or_][oc_] for or_, oc_ in _orbit(r, c, h, w, _md) if g[or_][oc_] != _mc]
                            if vals:
                                out[r][c] = Counter(vals).most_common(1)[0][0]
                return tuple(tuple(row) for row in out)

            if all(_sym_fill(x) == y for x, y in train_pairs):
                return _sym_fill

        # Periodic 2D lattice completion with masked color `_mc` (early bailout if any non-mask cell changes)
        if all(
            x[r][c] == y[r][c] or x[r][c] == mask_c
            for x, y in train_pairs
            for r in range(len(x))
            for c in range(len(x[0]))
        ):
            def _lattice_fill(g: Grid, _mc: int = mask_c) -> Grid:
                h, w = _dims(g)
                best_p: Optional[tuple[int, int]] = None
                best_score = 0.0
                for pr in range(1, min(10, h // 2 + 1)):
                    for pc in range(1, min(10, w // 2 + 1)):
                        if pr == 1 and pc == 1:
                            continue
                        agree = 0
                        total = 0
                        for r in range(h):
                            for c in range(w):
                                v = g[r][c]
                                if v == _mc:
                                    continue
                                if r + pr < h and g[r + pr][c] != _mc:
                                    total += 1
                                    agree += int(g[r + pr][c] == v)
                                if c + pc < w and g[r][c + pc] != _mc:
                                    total += 1
                                    agree += int(g[r][c + pc] == v)
                        if total >= 4:
                            sc = agree / total
                            if sc > best_score and sc >= 0.92:
                                best_score = sc
                                best_p = (pr, pc)
                if best_p is None:
                    return g
                pr, pc = best_p
                buckets: dict[tuple[int, int], Counter[int]] = defaultdict(Counter)
                for r in range(h):
                    for c in range(w):
                        if g[r][c] != _mc:
                            buckets[(r % pr, c % pc)][g[r][c]] += 1
                out = [list(row) for row in g]
                for r in range(h):
                    for c in range(w):
                        if out[r][c] == _mc and buckets[(r % pr, c % pc)]:
                            out[r][c] = buckets[(r % pr, c % pc)].most_common(1)[0][0]
                return tuple(tuple(row) for row in out)

            if all(_lattice_fill(x) == y for x, y in train_pairs):
                return _lattice_fill

    # Local foreground bounding-box symmetry completion (highest symmetry group first for MDL generalization)
    for bbox_mode in ("D4_8", "D4_4", "HV", "D1", "D2", "ROT180", "H", "V"):
        def _bbox_sym(g: Grid, _bm: str = bbox_mode) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != b]
            if not pts:
                return g
            r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
            c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
            sh, sw = r1 - r0 + 1, c1 - c0 + 1
            out = [list(row) for row in g]
            for dr in range(sh):
                for dc in range(sw):
                    r, c = r0 + dr, c0 + dc
                    if out[r][c] == b:
                        vals = [
                            g[r0 + or_][c0 + oc_]
                            for or_, oc_ in _orbit(dr, dc, sh, sw, _bm)
                            if g[r0 + or_][c0 + oc_] != b
                        ]
                        if vals:
                            out[r][c] = Counter(vals).most_common(1)[0][0]
            return tuple(tuple(row) for row in out)

        if all(_bbox_sym(x) == y for x, y in train_pairs):
            return _bbox_sym

    return None


# ---------------------------------------------------------------------------
# 2. Universal Ray-Connection, Line-Extension & Bounding-Box Primitives
# ---------------------------------------------------------------------------

def induce_ray_and_line_rules(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Connect matching-color pixels along H/V/D axes or extend directional rays."""
    if not train_pairs or not all(_dims(x) == _dims(y) for x, y in train_pairs):
        return None

    # Infer candidate fill color (same color vs new constant color)
    new_colors: set[int] = set()
    for x, y in train_pairs:
        xb = _bg(x)
        for r in range(len(x)):
            for c in range(len(x[0])):
                if x[r][c] == xb and y[r][c] != xb:
                    new_colors.add(y[r][c])
    fill_cands: List[Optional[int]] = [None] + sorted(new_colors)[:3]

    # Mode A: Connect pairs of same-color cells along cardinal and/or diagonal axes
    for diag in (False, True):
        for through_non_bg in (False, True):
            for fc in fill_cands:
                def _connect_same(g: Grid, _dg: bool = diag, _thru: bool = through_non_bg, _fc: Optional[int] = fc) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    out = [list(row) for row in g]
                    dirs = ((0, 1), (1, 0)) if not _dg else ((0, 1), (1, 0), (1, 1), (1, -1))
                    by_color: dict[int, list[tuple[int, int]]] = defaultdict(list)
                    for r in range(h):
                        for c in range(w):
                            if g[r][c] != b:
                                by_color[g[r][c]].append((r, c))
                    for col_v, pts in by_color.items():
                        if len(pts) < 2:
                            continue
                        pts_set = set(pts)
                        for r, c in pts:
                            for dr, dc in dirs:
                                cr, cc = r + dr, c + dc
                                path: list[tuple[int, int]] = []
                                hit = False
                                while 0 <= cr < h and 0 <= cc < w:
                                    if (cr, cc) in pts_set:
                                        hit = True
                                        break
                                    if not _thru and g[cr][cc] != b:
                                        break
                                    path.append((cr, cc))
                                    cr += dr
                                    cc += dc
                                if hit and path:
                                    paint = col_v if _fc is None else _fc
                                    for pr, pc in path:
                                        if out[pr][pc] == b:
                                            out[pr][pc] = paint
                    return tuple(tuple(row) for row in out)

                if all(_connect_same(x) == y for x, y in train_pairs):
                    return _connect_same

    # Mode B: Draw bounding-box or 1-pixel halo around foreground objects (precompute comps once!)
    comps_cache = {}
    for x, _ in train_pairs:
        h, w = _dims(x)
        b = _bg(x)
        visited = [[False] * w for _ in range(h)]
        comps = []
        for r in range(h):
            for c in range(w):
                if x[r][c] == b or visited[r][c]:
                    continue
                comp: list[tuple[int, int]] = []
                q = deque([(r, c)])
                visited[r][c] = True
                while q:
                    cr, cc = q.popleft()
                    comp.append((cr, cc))
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not visited[nr][nc] and x[nr][nc] != b:
                            visited[nr][nc] = True
                            q.append((nr, nc))
                comps.append(comp)
        comps_cache[x] = comps

    def _apply_halo_with_comps(g: Grid, comps: list[list[tuple[int, int]]], hm: str, fc: int) -> Grid:
        h, w = _dims(g)
        b = _bg(g)
        out = [list(row) for row in g]
        for comp in comps:
            r0, r1 = min(p[0] for p in comp), max(p[0] for p in comp)
            c0, c1 = min(p[1] for p in comp), max(p[1] for p in comp)
            if hm == "bbox_fill":
                for rr in range(r0, r1 + 1):
                    for cc in range(c0, c1 + 1):
                        if out[rr][cc] == b:
                            out[rr][cc] = fc
            elif hm == "bbox_outline":
                for rr in range(max(0, r0 - 1), min(h, r1 + 2)):
                    for cc in range(max(0, c0 - 1), min(w, c1 + 2)):
                        if rr in (r0 - 1, r1 + 1) or cc in (c0 - 1, c1 + 1):
                            if out[rr][cc] == b:
                                out[rr][cc] = fc
            else:
                nbrs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if hm == "halo4" else (
                    (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)
                )
                for pr, pc in comp:
                    for dr, dc in nbrs:
                        nr, nc = pr + dr, pc + dc
                        if 0 <= nr < h and 0 <= nc < w and out[nr][nc] == b:
                            out[nr][nc] = fc
        return tuple(tuple(row) for row in out)

    for halo_mode in ("bbox_outline", "bbox_fill", "halo4", "halo8"):
        for fc in sorted(new_colors)[:2]:
            if all(_apply_halo_with_comps(x, comps_cache[x], halo_mode, fc) == y for x, y in train_pairs):
                def _halo(g: Grid, _hm: str = halo_mode, _fc: int = fc) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    visited = [[False] * w for _ in range(h)]
                    comps = []
                    for r in range(h):
                        for c in range(w):
                            if g[r][c] == b or visited[r][c]:
                                continue
                            comp: list[tuple[int, int]] = []
                            q = deque([(r, c)])
                            visited[r][c] = True
                            while q:
                                cr, cc = q.popleft()
                                comp.append((cr, cc))
                                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                                    nr, nc = cr + dr, cc + dc
                                    if 0 <= nr < h and 0 <= nc < w and not visited[nr][nc] and g[nr][nc] != b:
                                        visited[nr][nc] = True
                                        q.append((nr, nc))
                            comps.append(comp)
                    return _apply_halo_with_comps(g, comps, _hm, _fc)
                return _halo

    # Mode C: Directional / Diagonal Ray Extension & Collision Deflection toward/from marker color
    x0 = train_pairs[0][0]
    b0 = _bg(x0)
    fg0 = sorted({v for row in x0 for v in row if v != b0})
    if len(fg0) >= 2:
        for mc in fg0[:6]:
            for reflect_on_hit in (False, True):
                for fc in fill_cands[:3]:
                    def _ray_toward_marker(g: Grid, _mc: int = mc, _refl: bool = reflect_on_hit, _fc: Optional[int] = fc) -> Grid:
                        h, w = _dims(g)
                        b = _bg(g)
                        out = [list(row) for row in g]
                        markers = [(r, c) for r in range(h) for c in range(w) if g[r][c] == _mc]
                        if not markers:
                            return g
                        seeds = [(r, c, g[r][c]) for r in range(h) for c in range(w) if g[r][c] not in (b, _mc)]
                        for sr, sc, col_v in seeds:
                            mr, mc_c = min(markers, key=lambda m: abs(m[0] - sr) + abs(m[1] - sc))
                            dr = (1 if mr > sr else (-1 if mr < sr else 0))
                            dc = (1 if mc_c > sc else (-1 if mc_c < sc else 0))
                            if dr == 0 and dc == 0:
                                continue
                            paint = col_v if _fc is None else _fc
                            cr, cc = sr + dr, sc + dc
                            steps = 0
                            while 0 <= cr < h and 0 <= cc < w and steps < h * w:
                                steps += 1
                                if g[cr][cc] == _mc:
                                    if not _refl:
                                        break
                                    if 0 <= cr - dr < h and 0 <= cc + dc < w and g[cr - dr][cc + dc] != _mc:
                                        dr = -dr
                                    elif 0 <= cr + dr < h and 0 <= cc - dc < w and g[cr + dr][cc - dc] != _mc:
                                        dc = -dc
                                    else:
                                        break
                                    cr += dr
                                    cc += dc
                                    continue
                                if out[cr][cc] == b:
                                    out[cr][cc] = paint
                                cr += dr
                                cc += dc
                        return tuple(tuple(row) for row in out)

                    if all(_ray_toward_marker(x) == y for x, y in train_pairs):
                        return _ray_toward_marker

    return None


# ---------------------------------------------------------------------------
# 3. Generalized Arbitrary NxM Divider Sub-Panel & Color-Crop Algebra
# ---------------------------------------------------------------------------

def _split_by_dividers_spans(
    g: Grid,
) -> Optional[tuple[int, list[tuple[int, int]], list[tuple[int, int]], list[list[Grid]]]]:
    h, w = _dims(g)
    if h < 3 or w < 3:
        return None
    b = _bg(g)
    cand_colors = [c for c in range(10) if c != b] + [b]
    for div_c in cand_colors:
        div_rows = [r for r in range(h) if all(g[r][c] == div_c for c in range(w))]
        div_cols = [c for c in range(w) if all(g[r][c] == div_c for r in range(h))]
        if not div_rows and not div_cols:
            continue
        if len(div_rows) > h // 2 or len(div_cols) > w // 2:
            continue
        if div_c == b:
            if any(r == 0 or r == h - 1 for r in div_rows) or any(c == 0 or c == w - 1 for c in div_cols):
                continue
            if any(div_rows[i + 1] == div_rows[i] + 1 for i in range(len(div_rows) - 1)):
                continue
            if any(div_cols[i + 1] == div_cols[i] + 1 for i in range(len(div_cols) - 1)):
                continue
        r_spans: list[tuple[int, int]] = []
        prev = 0
        for dr in div_rows + [h]:
            if dr > prev:
                r_spans.append((prev, dr))
            prev = dr + 1
        c_spans: list[tuple[int, int]] = []
        prev = 0
        for dc in div_cols + [w]:
            if dc > prev:
                c_spans.append((prev, dc))
            prev = dc + 1
        if len(r_spans) * len(c_spans) < 2:
            continue
        panels = [
            [tuple(tuple(g[r][c0:c1]) for r in range(r0, r1)) for (c0, c1) in c_spans]
            for (r0, r1) in r_spans
        ]
        return div_c, r_spans, c_spans, panels
    return None


def _split_by_dividers(g: Grid) -> Optional[list[list[Grid]]]:
    res = _split_by_dividers_spans(g)
    return res[3] if res is not None else None


def induce_subpanel_and_crop_rules(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Arbitrary NxM divider-panel selection/overlay, cell summary & color-keyed crop primitives."""
    if not train_pairs:
        return None

    # A0. Divider-grid cell-count -> R x C summary grid (one pixel per cell!)
    sp0 = _split_by_dividers(train_pairs[0][0])
    if sp0 is not None and _dims(train_pairs[0][1]) == (len(sp0), len(sp0[0])):
        def _divider_summary(g: Grid) -> Grid:
            ps = _split_by_dividers(g)
            if not ps:
                return g
            b = _bg(g)
            out_rows = []
            for row_p in ps:
                rvals = []
                for p in row_p:
                    nbg = [v for prow in p for v in prow if v != b]
                    rvals.append(Counter(nbg).most_common(1)[0][0] if nbg else b)
                out_rows.append(tuple(rvals))
            return tuple(out_rows)

        if all(_divider_summary(x) == y for x, y in train_pairs):
            return _divider_summary

    # A1. Remove interior uniform divider lines and concatenate panels
    if sp0 is not None:
        def _remove_dividers(g: Grid) -> Grid:
            ps = _split_by_dividers(g)
            if not ps:
                return g
            rows_out: list[tuple[int, ...]] = []
            for row_p in ps:
                ph = len(row_p[0])
                for ir in range(ph):
                    rows_out.append(tuple(v for p in row_p for v in p[ir]))
            return tuple(rows_out)

        if all(_remove_dividers(x) == y for x, y in train_pairs):
            return _remove_dividers

    # A2. Squeeze consecutive duplicate rows / cols (run-length axis deduplication)
    def _dedup_grid(g: Grid, do_r: bool, do_c: bool) -> Grid:
        rows_ = list(g)
        if do_r:
            dr = [rows_[0]]
            for r in rows_[1:]:
                if r != dr[-1]:
                    dr.append(r)
            rows_ = dr
        if do_c and rows_:
            cols = [tuple(row[c] for row in rows_) for c in range(len(rows_[0]))]
            dc = [cols[0]]
            for col in cols[1:]:
                if col != dc[-1]:
                    dc.append(col)
            rows_ = [tuple(dc[c][r] for c in range(len(dc))) for r in range(len(dc[0]))]
        return tuple(tuple(r) for r in rows_)

    for dr_f, dc_f in ((True, True), (True, False), (False, True)):
        if all(_dedup_grid(x, dr_f, dc_f) == y for x, y in train_pairs):
            return lambda g, _dr=dr_f, _dc=dc_f: _dedup_grid(g, _dr, _dc)

    # A3. Divider-panel key -> quadrant recolor of mask panel (handles 2x2 corner/panel keys)
    if sp0 is not None:
        def _extract_mask_and_key(g: Grid) -> Optional[tuple[Grid, tuple[tuple[int, ...], ...]]]:
            ps = _split_by_dividers(g)
            if not ps:
                return None
            b = _bg(g)
            nr, nc = len(ps), len(ps[0])
            # Case 1: 3x3 divider panels where center is mask (R,C) and 4 corners are 1x1 color keys
            if nr == 3 and nc == 3 and _dims(ps[0][0]) == (1, 1) and _dims(ps[0][2]) == (1, 1) and _dims(ps[2][0]) == (1, 1) and _dims(ps[2][2]) == (1, 1):
                key = ((ps[0][0][0][0], ps[0][2][0][0]), (ps[2][0][0][0], ps[2][2][0][0]))
                return (ps[1][1], key)
            # Case 2: 2x2 divider panels where one panel is 2x2 (or Rk x Ck) color key and opposite/largest non-empty panel is mask
            flat_rc = [(ri, ci, ps[ri][ci]) for ri in range(nr) for ci in range(nc)]
            key_cands = [(ri, ci, p) for ri, ci, p in flat_rc if _dims(p) == (2, 2) and any(v != b for row in p for v in row)]
            non_key = [(ri, ci, p) for ri, ci, p in flat_rc if len(p) >= 2 and len(p[0]) >= 2 and _dims(p) != (2, 2) and any(v != b for row in p for v in row)]
            if len(key_cands) == 1 and len(non_key) == 1:
                return (non_key[0][2], tuple(tuple(row) for row in key_cands[0][2]))
            return None

        def _apply_quadrant_key(g: Grid) -> Grid:
            ext = _extract_mask_and_key(g)
            if ext is None:
                return g
            mask, key = ext
            mh, mw = _dims(mask)
            kh, kw = len(key), len(key[0])
            if mh % kh != 0 or mw % kw != 0:
                return g
            b = _bg(g)
            qh, qw = mh // kh, mw // kw
            return tuple(
                tuple(key[r // qh][c // qw] if mask[r][c] != b else b for c in range(mw))
                for r in range(mh)
            )

        if all(_apply_quadrant_key(x) == y for x, y in train_pairs):
            return _apply_quadrant_key

    # A3b. Divider-panel (nr x nc) key broadcast -> color each panel (ri, ci) by K[ri][ci]
    if sp0 is not None and all(_dims(x) == _dims(y) for x, y in train_pairs):
        for mode_fg_only in (True, False):
            def _panel_broadcast(g: Grid, _fg: bool = mode_fg_only) -> Grid:
                ps = _split_by_dividers(g)
                if not ps:
                    return g
                nr, nc = len(ps), len(ps[0])
                if nr < 2 or nc < 2:
                    return g
                b = _bg(g)
                key_p = None
                for ri in range(nr):
                    for ci in range(nc):
                        p = ps[ri][ci]
                        if _dims(p) == (nr, nc):
                            nonbg = sum(v != b for row in p for v in row)
                            if nonbg >= max(nr, nc):
                                key_p = p
                                break
                    if key_p is not None:
                        break
                if key_p is None:
                    return g
                # Reconstruct grid with dividers intact, recoloring panels according to key_p
                h, w = _dims(g)
                dc = next((c for c in range(10) if c != b and any(all(g[r][cc] == c for cc in range(w)) for r in range(h))), b)
                div_rows = [r for r in range(h) if all(g[r][c] == dc for c in range(w))] if dc != b else []
                div_cols = [c for c in range(w) if all(g[r][c] == dc for r in range(h))] if dc != b else []
                r_spans: list[tuple[int, int]] = []
                prev = 0
                for dr in div_rows + [h]:
                    if dr > prev:
                        r_spans.append((prev, dr))
                    prev = dr + 1
                c_spans: list[tuple[int, int]] = []
                prev = 0
                for dc_i in div_cols + [w]:
                    if dc_i > prev:
                        c_spans.append((prev, dc_i))
                    prev = dc_i + 1
                if len(r_spans) != nr or len(c_spans) != nc:
                    return g
                out = [list(row) for row in g]
                for ri, (r0, r1) in enumerate(r_spans):
                    for ci, (c0, c1) in enumerate(c_spans):
                        tc = key_p[ri][ci]
                        for r in range(r0, r1):
                            for c in range(c0, c1):
                                if not _fg or g[r][c] != b:
                                    out[r][c] = tc
                return tuple(tuple(row) for row in out)

            if all(_panel_broadcast(x) == y for x, y in train_pairs):
                return _panel_broadcast

    # A3c. Divider-grid same-color panel connection along panel rows/cols (06df4c85 family)
    if sp0 is not None and all(_dims(x) == _dims(y) for x, y in train_pairs):
        def _panel_connect_same_color(g: Grid) -> Grid:
            sp = _split_by_dividers_spans(g)
            if sp is None:
                return g
            div_c, r_spans, c_spans, panels = sp
            nr, nc = len(panels), len(panels[0])
            b = _bg(g)
            # Dominant non-bg color of each panel (only if homogeneous non-bg color)
            pcol: list[list[Optional[int]]] = [[None] * nc for _ in range(nr)]
            for ri in range(nr):
                for ci in range(nc):
                    nb = {v for row in panels[ri][ci] for v in row if v != b and v != div_c}
                    if len(nb) == 1:
                        pcol[ri][ci] = next(iter(nb))
            out = [list(row) for row in g]
            # Connect horizontally along panel rows
            for ri in range(nr):
                by_c: dict[int, list[int]] = defaultdict(list)
                for ci in range(nc):
                    if pcol[ri][ci] is not None:
                        by_c[int(pcol[ri][ci])].append(ci)
                for col_v, cis in by_c.items():
                    if len(cis) >= 2:
                        c_lo, c_hi = min(cis), max(cis)
                        for ci in range(c_lo, c_hi + 1):
                            if pcol[ri][ci] is None:
                                r0, r1 = r_spans[ri]
                                c0, c1 = c_spans[ci]
                                for rr in range(r0, r1):
                                    for cc in range(c0, c1):
                                        out[rr][cc] = col_v
            # Connect vertically along panel cols
            for ci in range(nc):
                by_c2: dict[int, list[int]] = defaultdict(list)
                for ri in range(nr):
                    if pcol[ri][ci] is not None:
                        by_c2[int(pcol[ri][ci])].append(ri)
                for col_v, ris in by_c2.items():
                    if len(ris) >= 2:
                        r_lo, r_hi = min(ris), max(ris)
                        for ri in range(r_lo, r_hi + 1):
                            if pcol[ri][ci] is None:
                                r0, r1 = r_spans[ri]
                                c0, c1 = c_spans[ci]
                                for rr in range(r0, r1):
                                    for cc in range(c0, c1):
                                        out[rr][cc] = col_v
            return tuple(tuple(row) for row in out)

        if all(_panel_connect_same_color(x) == y for x, y in train_pairs):
            return _panel_connect_same_color

    # A3d. Divider-grid unique-extreme-count panel broadcast (09629e4f family)
    if sp0 is not None and all(_dims(x) == _dims(y) for x, y in train_pairs):
        for pick_min in (True, False):
            def _panel_unique_count_broadcast(g: Grid, _pm: bool = pick_min) -> Grid:
                sp = _split_by_dividers_spans(g)
                if sp is None:
                    return g
                div_c, r_spans, c_spans, panels = sp
                nr, nc = len(panels), len(panels[0])
                b = _bg(g)
                matching = []
                for ri in range(nr):
                    for ci in range(nc):
                        p = panels[ri][ci]
                        if _dims(p) == (nr, nc):
                            cnt = sum(v != b for row in p for v in row)
                            matching.append((cnt, p))
                if len(matching) < 2:
                    return g
                counts = Counter(c for c, _ in matching)
                target_cnt = min(counts) if _pm else max(counts)
                if counts[target_cnt] != 1:
                    return g
                key_p = next(p for c, p in matching if c == target_cnt)
                out = [list(row) for row in g]
                for ri, (r0, r1) in enumerate(r_spans):
                    for ci, (c0, c1) in enumerate(c_spans):
                        tc = key_p[ri][ci]
                        for rr in range(r0, r1):
                            for cc in range(c0, c1):
                                out[rr][cc] = tc
                return tuple(tuple(row) for row in out)

            if all(_panel_unique_count_broadcast(x) == y for x, y in train_pairs):
                return _panel_unique_count_broadcast

    # A4. 2x2 divider grid with 1 active panel -> 4-way dihedral reflection (no dividers)
    if sp0 is not None and len(sp0) == 2 and len(sp0[0]) == 2:
        def _dihedral_2x2(g: Grid, use_div_color: bool) -> Grid:
            ps = _split_by_dividers(g)
            if not ps or len(ps) != 2 or len(ps[0]) != 2:
                return g
            b = _bg(g)
            # Detect divider color
            h, w = _dims(g)
            dc = next((c for c in range(10) if c != b and any(all(g[r][cc] == c for cc in range(w)) for r in range(h))), b)
            active = [(ri, ci, ps[ri][ci]) for ri in range(2) for ci in range(2) if any(v != b for row in ps[ri][ci] for v in row)]
            if len(active) != 1:
                return g
            ari, aci, p = active[0]
            ph, pw = _dims(p)
            if use_div_color and dc != b:
                p = tuple(tuple(dc if v != b else b for v in row) for row in p)
            # Place p in its original quadrant and reflect into the other 3 quadrants
            tl = p
            if ari == 0 and aci == 1:
                tl = tuple(tuple(reversed(row)) for row in p)
            elif ari == 1 and aci == 0:
                tl = tuple(reversed(p))
            elif ari == 1 and aci == 1:
                tl = tuple(tuple(reversed(row)) for row in reversed(p))
            tr = tuple(tuple(reversed(row)) for row in tl)
            bl = tuple(reversed(tl))
            br = tuple(reversed(tr))
            top = tuple(tl[r] + tr[r] for r in range(ph))
            bot = tuple(bl[r] + br[r] for r in range(ph))
            return top + bot

        for udc in (True, False):
            if all(_dihedral_2x2(x, udc) == y for x, y in train_pairs):
                return lambda g, _u=udc: _dihedral_2x2(g, _u)

    # A. Color-specific tight crop (`crop_color(c)`)
    common_colors = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    for cc in common_colors:
        def _crop_c(g: Grid, _c: int = cc) -> Grid:
            pts = [(r, c) for r in range(len(g)) for c in range(len(g[0])) if g[r][c] == _c]
            if not pts:
                return g
            r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
            c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
            return tuple(tuple(g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))

        if all(_crop_c(x) == y for x, y in train_pairs):
            return _crop_c

    # B. Divider-panel (or exact equal-tile) selection & panel boolean algebra
    def _panels_for(g: Grid, yh: int, yw: int) -> Optional[list[Grid]]:
        sp = _split_by_dividers(g)
        if sp is not None:
            flat = [p for row in sp for p in row]
            if all(_dims(p) == (yh, yw) for p in flat):
                return flat
        gh, gw = _dims(g)
        if yh > 0 and yw > 0 and gh % yh == 0 and gw % yw == 0 and (gh // yh) * (gw // yw) >= 2:
            return [
                tuple(tuple(g[r][c0 : c0 + yw]) for r in range(r0, r0 + yh))
                for r0 in range(0, gh, yh)
                for c0 in range(0, gw, yw)
            ]
        return None

    splits_by_grid: dict[Grid, list[Grid]] = {}
    for x, y in train_pairs:
        yh, yw = _dims(y)
        flat = _panels_for(x, yh, yw)
        if not flat:
            return None
        splits_by_grid[x] = flat

    def _apply_sel(g: Grid, flat: list[Grid], sm: str) -> Grid:
        b = _bg(g)
        if sm == "unique":
            cnt = Counter(flat)
            u = [p for p in flat if cnt[p] == 1]
            return u[0] if len(u) == 1 else flat[0]
        if sm == "max_fg":
            return max(flat, key=lambda p: sum(v != b for row in p for v in row))
        if sm == "min_fg_nonempty":
            non_e = [p for p in flat if any(v != b for row in p for v in row)]
            return min(non_e, key=lambda p: sum(v != b for row in p for v in row)) if non_e else flat[0]
        if sm.startswith("idx:"):
            k = int(sm.split(":", 1)[1])
            return flat[k] if -len(flat) <= k < len(flat) else flat[0]
        return max(flat, key=lambda p: len({v for row in p for v in row if v != b}))

    min_panels = min(len(v) for v in splits_by_grid.values())
    sel_modes = ["unique", "max_fg", "min_fg_nonempty", "max_colors"] + [f"idx:{k}" for k in range(min(6, min_panels))]
    for sel_mode in sel_modes:
        if all(_apply_sel(x, splits_by_grid[x], sel_mode) == y for x, y in train_pairs):
            def _sel_panel(g: Grid, _sm: str = sel_mode) -> Grid:
                # Try divider split first, else exact tile split matching training ratio
                sp = _split_by_dividers(g)
                if sp is not None:
                    return _apply_sel(g, [p for row in sp for p in row], _sm)
                x0, y0 = train_pairs[0]
                kr, kc = max(1, len(x0) // max(1, len(y0))), max(1, len(x0[0]) // max(1, len(y0[0])))
                ph, pw = max(1, len(g) // kr), max(1, len(g[0]) // kc)
                flat = _panels_for(g, ph, pw)
                return _apply_sel(g, flat, _sm) if flat else g
            return _sel_panel

    def _apply_red(g: Grid, flat: list[Grid], rm: str, fc: Optional[int]) -> Grid:
        ph, pw = _dims(flat[0])
        b = _bg(g)
        n_p = len(flat)
        out = [[b] * pw for _ in range(ph)]
        for r in range(ph):
            for c in range(pw):
                vals = [p[r][c] for p in flat]
                nbg = [v for v in vals if v != b]
                if rm == "OR_FIRST_COLOR" and nbg:
                    out[r][c] = fc if fc is not None else nbg[0]
                elif rm == "AND_NONBG" and len(nbg) == n_p:
                    out[r][c] = fc if fc is not None else nbg[0]
                elif rm == "XOR_ODD" and (len(nbg) % 2 == 1):
                    out[r][c] = fc if fc is not None else nbg[0]
                elif rm == "NOR" and len(nbg) == 0:
                    out[r][c] = fc if fc is not None else 1
                elif rm == "NAND" and 0 < len(nbg) < n_p:
                    out[r][c] = fc if fc is not None else nbg[0]
                elif rm == "DIFF_AB" and len(vals) == 2 and vals[0] != b and vals[1] == b:
                    out[r][c] = fc if fc is not None else vals[0]
                elif rm == "DIFF_BA" and len(vals) == 2 and vals[1] != b and vals[0] == b:
                    out[r][c] = fc if fc is not None else vals[1]
                elif rm == "SAME_NONBG" and len(nbg) == n_p and len(set(nbg)) == 1:
                    out[r][c] = fc if fc is not None else nbg[0]
                elif rm == "MAJORITY" and len(nbg) > n_p // 2:
                    out[r][c] = Counter(nbg).most_common(1)[0][0]
                elif rm == "OVERLAY_ORDER" and nbg:
                    out[r][c] = nbg[-1]
        return tuple(tuple(row) for row in out)

    out_colors = sorted({v for _, y in train_pairs for row in y for v in row})
    fill_cands: List[Optional[int]] = [None] + out_colors[:2]
    for red_mode in (
        "OR_FIRST_COLOR", "AND_NONBG", "XOR_ODD", "NOR", "NAND",
        "DIFF_AB", "DIFF_BA", "SAME_NONBG", "MAJORITY", "OVERLAY_ORDER",
    ):
        for fc in fill_cands:
            if all(_apply_red(x, splits_by_grid[x], red_mode, fc) == y for x, y in train_pairs):
                x0, y0 = train_pairs[0]
                kr, kc = max(1, len(x0) // max(1, len(y0))), max(1, len(x0[0]) // max(1, len(y0[0])))
                def _red_panel(g: Grid, _rm: str = red_mode, _fc: Optional[int] = fc, _kr: int = kr, _kc: int = kc) -> Grid:
                    sp = _split_by_dividers(g)
                    if sp is not None:
                        flat = [p for row in sp for p in row]
                        ph, pw = _dims(flat[0])
                        if all(_dims(p) == (ph, pw) for p in flat):
                            return _apply_red(g, flat, _rm, _fc)
                    flat = _panels_for(g, max(1, len(g) // _kr), max(1, len(g[0]) // _kc))
                    return _apply_red(g, flat, _rm, _fc) if flat else g
                return _red_panel

    return None


# ---------------------------------------------------------------------------
# 4. Ray-Visibility & Periodic Parity Cellular Rules (MDL-Verified)
# ---------------------------------------------------------------------------

def induce_ray_visibility_and_parity_ca(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce exact pixel transition rules combining (cell_val, ray_visibility_4dir, parity)."""
    if len(train_pairs) < 2 or not all(_dims(x) == _dims(y) for x, y in train_pairs):
        return None

    def _ray_sig(g: Grid, r: int, c: int, b: int) -> tuple[int, ...]:
        h, w = _dims(g)
        hits: list[int] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            cr, cc = r + dr, c + dc
            found = b
            while 0 <= cr < h and 0 <= cc < w:
                if g[cr][cc] != b:
                    found = g[cr][cc]
                    break
                cr += dr
                cc += dc
            hits.append(found)
        return tuple(hits)

    def _ray_sig_8dir(g: Grid, r: int, c: int, b: int) -> tuple[int, ...]:
        h, w = _dims(g)
        hits: list[int] = []
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            cr, cc = r + dr, c + dc
            found = b
            while 0 <= cr < h and 0 <= cc < w:
                if g[cr][cc] != b:
                    found = g[cr][cc]
                    break
                cr += dr
                cc += dc
            hits.append(found)
        return tuple(hits)

    for mode in ("ray_first_color", "ray_bool_any_pair", "ray_8dir_cross", "parity_2x2", "parity_3x3"):
        def _feat(g: Grid, r: int, c: int, b: int, _m: str = mode) -> tuple[Any, ...]:
            if _m == "ray_first_color":
                return (g[r][c], _ray_sig(g, r, c, b))
            if _m == "ray_bool_any_pair":
                rs = _ray_sig(g, r, c, b)
                h_pair = rs[2] != b and rs[3] != b
                v_pair = rs[0] != b and rs[1] != b
                return (g[r][c], h_pair, v_pair, rs[0] == rs[1] != b, rs[2] == rs[3] != b)
            if _m == "ray_8dir_cross":
                rs8 = _ray_sig_8dir(g, r, c, b)
                orth_n = sum(1 for v in rs8[:4] if v != b)
                diag_n = sum(1 for v in rs8[4:] if v != b)
                orth_axis = (rs8[0] != b and rs8[1] != b) or (rs8[2] != b and rs8[3] != b)
                diag_axis = (rs8[4] != b and rs8[7] != b) or (rs8[5] != b and rs8[6] != b)
                return (g[r][c], orth_n > 0, diag_n > 0, orth_axis, diag_axis)
            if _m == "parity_2x2":
                return (g[r][c], r % 2, c % 2)
            return (g[r][c], r % 3, c % 3)

        table: dict[tuple[Any, ...], int] = {}
        ok = True
        for x, y in train_pairs:
            bx = _bg(x)
            h, w = _dims(x)
            for r in range(h):
                for c in range(w):
                    k = _feat(x, r, c, bx)
                    v = y[r][c]
                    if k in table and table[k] != v:
                        ok = False
                        break
                    table[k] = v
                if not ok:
                    break
            if not ok:
                break
        if not ok:
            continue

        # Leave-one-pair-out generalization check (zero overfit!)
        loo_ok = True
        for hold_i in range(len(train_pairs)):
            sub_tab: dict[tuple[Any, ...], int] = {}
            for ti, (x, y) in enumerate(train_pairs):
                if ti == hold_i:
                    continue
                bx = _bg(x)
                for r in range(len(x)):
                    for c in range(len(x[0])):
                        sub_tab[_feat(x, r, c, bx)] = y[r][c]
            xh, yh = train_pairs[hold_i]
            bh = _bg(xh)
            for r in range(len(xh)):
                for c in range(len(xh[0])):
                    k = _feat(xh, r, c, bh)
                    if k not in sub_tab or sub_tab[k] != yh[r][c]:
                        loo_ok = False
                        break
                if not loo_ok:
                    break
            if not loo_ok:
                break
        if not loo_ok:
            continue

        def _apply(g: Grid, _m: str = mode, _tb: dict[tuple[Any, ...], int] = table) -> Grid:
            b = _bg(g)
            return tuple(
                tuple(_tb.get(_feat(g, r, c, b), g[r][c]) for c in range(len(g[0])))
                for r in range(len(g))
            )

        return _apply

    return None


def induce_color_sort_or_histogram(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Color-frequency reduction: 1x1 dominant/minority, 1xK/Kx1 sorted color strip, or histogram bars."""
    if not train_pairs:
        return None
    for mode in ("dom_1x1", "min_1x1", "strip_h_desc", "strip_h_asc", "strip_v_desc", "strip_v_asc"):
        def _apply_cs(g: Grid, _m: str = mode) -> Grid:
            b = _bg(g)
            cnt = Counter(v for row in g for v in row if v != b)
            if not cnt:
                return ((b,),)
            ordered = sorted(cnt.items(), key=(lambda kv: (-kv[1], kv[0])) if _m.endswith("desc") or _m == "dom_1x1" else (lambda kv: (kv[1], kv[0])))
            if _m in ("dom_1x1", "min_1x1"):
                return ((ordered[0][0],),)
            cols = tuple(c for c, _ in ordered)
            return (cols,) if "_h_" in _m else tuple((c,) for c in cols)

        if all(_apply_cs(x) == y for x, y in train_pairs):
            return _apply_cs
    return None


def _d4_op(g: Grid, op_name: str) -> Grid:
    if op_name == "id":
        return g
    if op_name == "flip_h":
        return tuple(tuple(reversed(row)) for row in g)
    if op_name == "flip_v":
        return tuple(reversed(g))
    if op_name == "rot180":
        return tuple(tuple(reversed(row)) for row in reversed(g))
    if op_name == "rot90":
        h, w = len(g), len(g[0])
        return tuple(tuple(g[h - 1 - r][c] for r in range(h)) for c in range(w))
    if op_name == "rot270":
        h, w = len(g), len(g[0])
        return tuple(tuple(g[r][w - 1 - c] for r in range(h)) for c in range(w))
    if op_name == "transpose":
        return tuple(zip(*g))
    return g


def _invert_fg_bg(g: Grid) -> Grid:
    b = _bg(g)
    cols = [v for row in g for v in row if v != b]
    if not cols:
        return g
    fg = Counter(cols).most_common(1)[0][0]
    return tuple(tuple(b if v != b else fg for v in row) for row in g)


def induce_kronecker_and_tiling_rules(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Kronecker self-mask tiling, uniform/alternating D4 tiling, feature-count tiling, and 4-quadrant mosaics."""
    if not train_pairs:
        return None

    # 1. Kronecker self-tiling: out is (H*H, W*W) where each (r, c) block is a tile variant or solid bg
    if all(len(y) == len(x) * len(x) and len(y[0]) == len(x[0]) * len(x[0]) for x, y in train_pairs):
        for bg_mode in ("zero_first", "freq_mode"):
            for pred_name in ("nonbg", "bg", "mode_fg", "min_fg"):
                for tile_mode in ("id", "invert_fg_bg", "flip_h", "flip_v", "rot180"):
                    def _apply_kron(g: Grid, _bm: str = bg_mode, _pn: str = pred_name, _tm: str = tile_mode) -> Grid:
                        h, w = _dims(g)
                        b = 0 if (_bm == "zero_first" and any(0 in row for row in g)) else _bg(g)
                        cnt = Counter(v for row in g for v in row if v != b)
                        if _pn == "mode_fg":
                            target_c = cnt.most_common(1)[0][0] if cnt else b
                        elif _pn == "min_fg":
                            target_c = min(cnt.items(), key=lambda kv: (kv[1], kv[0]))[0] if cnt else b
                        else:
                            target_c = b
                        if _tm == "invert_fg_bg":
                            cols = [v for row in g for v in row if v != b]
                            fg = Counter(cols).most_common(1)[0][0] if cols else b
                            tg = tuple(tuple(b if v != b else fg for v in row) for row in g)
                        else:
                            tg = _d4_op(g, _tm)
                        out = [[b] * (w * w) for _ in range(h * h)]
                        for br in range(h):
                            for bc in range(w):
                                v = g[br][bc]
                                ok = (
                                    (v != b) if _pn == "nonbg"
                                    else (v == b) if _pn == "bg"
                                    else (v == target_c)
                                )
                                if ok:
                                    r0, c0 = br * h, bc * w
                                    for ir in range(h):
                                        out[r0 + ir][c0 : c0 + w] = tg[ir]
                        return tuple(tuple(row) for row in out)

                    if all(_apply_kron(x) == y for x, y in train_pairs):
                        return _apply_kron

    # 1B. Tiled (k*H, k*W) + Learned 3x3 Neighbor Halo Stencil on Background Cells (e.g. 10fcaaa3)
    if all(len(y) >= len(x) * 2 and len(y[0]) >= len(x[0]) * 2 and len(y) % len(x) == 0 and len(y[0]) % len(x[0]) == 0 for x, y in train_pairs):
        ratios = {(len(y) // len(x), len(y[0]) // len(x[0])) for x, y in train_pairs}
        if len(ratios) == 1:
            ky0, kx0 = next(iter(ratios))
            if 2 <= ky0 <= 4 and 2 <= kx0 <= 4:
                b0 = 0 if any(0 in row for row in train_pairs[0][0]) else _bg(train_pairs[0][0])
                # Learn consistent relative (dr, dc) -> halo_color offsets around every non-bg pixel in tiled(x)
                offset_votes: dict[tuple[int, int], set[int]] = defaultdict(set)
                for x, y in train_pairs:
                    th, tw = len(x) * ky0, len(x[0]) * kx0
                    tiled = [[x[r % len(x)][c % len(x[0])] for c in range(tw)] for r in range(th)]
                    for r in range(th):
                        for c in range(tw):
                            if tiled[r][c] == b0 and y[r][c] != b0:
                                for dr in (-1, 0, 1):
                                    for dc in (-1, 0, 1):
                                        if (dr or dc) and 0 <= r + dr < th and 0 <= c + dc < tw and tiled[r + dr][c + dc] != b0:
                                            offset_votes[(-dr, -dc)].add(y[r][c])
                clean_offsets = {off: next(iter(cols)) for off, cols in offset_votes.items() if len(cols) == 1}
                if clean_offsets:
                    def _apply_tiled_halo(g: Grid, _ky: int = ky0, _kx: int = kx0, _offs: dict[tuple[int, int], int] = clean_offsets) -> Grid:
                        h, w = _dims(g)
                        b = 0 if any(0 in row for row in g) else _bg(g)
                        th, tw = h * _ky, w * _kx
                        out = [[g[r % h][c % w] for c in range(tw)] for r in range(th)]
                        src = [row[:] for row in out]
                        for r in range(th):
                            for c in range(tw):
                                if src[r][c] != b:
                                    for (dr, dc), hc in _offs.items():
                                        nr, nc = r + dr, c + dc
                                        if 0 <= nr < th and 0 <= nc < tw and out[nr][nc] == b:
                                            out[nr][nc] = hc
                        return tuple(tuple(row) for row in out)

                    if all(_apply_tiled_halo(x) == y for x, y in train_pairs):
                        return _apply_tiled_halo

    # 2. Uniform / Alternating D4 Tiling (including dynamic k = distinct non-bg/all colors)
    if all(len(y) >= len(x) and len(y[0]) >= len(x[0]) and len(y) % len(x) == 0 and len(y[0]) % len(x[0]) == 0 for x, y in train_pairs):
        ratios = {(len(y) // len(x), len(y[0]) // len(x[0])) for x, y in train_pairs}
        factor_modes: List[Tuple[str, Optional[Tuple[int, int]]]] = []
        if len(ratios) == 1:
            ky0, kx0 = next(iter(ratios))
            if ky0 * kx0 > 1 and ky0 <= 12 and kx0 <= 12:
                factor_modes.append(("const", (ky0, kx0)))
        if all(len(y) // len(x) == len(y[0]) // len(x[0]) for x, y in train_pairs):
            if all(len({v for r in x for v in r if v != _bg(x)}) == len(y) // len(x) for x, y in train_pairs):
                factor_modes.append(("distinct_nonbg", None))
            if all(len({v for r in x for v in r}) == len(y) // len(x) for x, y in train_pairs):
                factor_modes.append(("distinct_all", None))

        for fmode, fconst in factor_modes:
            for base_op in ("id", "invert_fg_bg"):
                for r_alt in ("id", "flip_h", "flip_v", "rot180"):
                    for c_alt in ("id", "flip_h", "flip_v", "rot180"):
                        def _apply_tile(g: Grid, _fm: str = fmode, _fc: Optional[Tuple[int, int]] = fconst, _bo: str = base_op, _ra: str = r_alt, _ca: str = c_alt) -> Grid:
                            if _fm == "const" and _fc is not None:
                                ky, kx = _fc
                            elif _fm == "distinct_nonbg":
                                k = max(1, len({v for row in g for v in row if v != _bg(g)}))
                                ky = kx = k
                            else:
                                k = max(1, len({v for row in g for v in row}))
                                ky = kx = k
                            base = _invert_fg_bg(g) if _bo == "invert_fg_bg" else g
                            rows: List[Tuple[int, ...]] = []
                            for bi in range(ky):
                                row_tiles = []
                                for bj in range(kx):
                                    tg = base
                                    if bi % 2 == 1 and _ra != "id":
                                        tg = _d4_op(tg, _ra)
                                    if bj % 2 == 1 and _ca != "id":
                                        tg = _d4_op(tg, _ca)
                                    row_tiles.append(tg)
                                for r_i in range(len(base)):
                                    merged: List[int] = []
                                    for tg in row_tiles:
                                        merged.extend(tg[r_i])
                                    rows.append(tuple(merged))
                            return tuple(rows)

                        if all(_apply_tile(x) == y for x, y in train_pairs):
                            return _apply_tile

    # 3. 4-Quadrant Rotational / Mirror Mosaic on full grid or fg bbox (optional 1-cell overlap)
    for use_crop in (False, True):
        for overlap in (0, 1):
            for mode in ("d4_rot_cw", "d4_mirror"):
                def _apply_quad(g: Grid, _uc: bool = use_crop, _ov: int = overlap, _md: str = mode) -> Grid:
                    src = g
                    if _uc:
                        b = _bg(g)
                        pts = [(r, c) for r in range(len(g)) for c in range(len(g[0])) if g[r][c] != b]
                        if not pts:
                            return g
                        r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
                        c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
                        src = tuple(g[r][c0 : c1 + 1] for r in range(r0, r1 + 1))
                    h, w = _dims(src)
                    if _ov >= min(h, w):
                        return g
                    if _md == "d4_rot_cw":
                        if h != w:
                            return g
                        tl, tr, bl, br = src, _d4_op(src, "rot90"), _d4_op(src, "rot270"), _d4_op(src, "rot180")
                    else:
                        tl, tr, bl, br = src, _d4_op(src, "flip_h"), _d4_op(src, "flip_v"), _d4_op(src, "rot180")
                    b = _bg(g)
                    H, W = 2 * h - _ov, 2 * w - _ov
                    out = [[b] * W for _ in range(H)]
                    for qr, qc, blk in ((0, 0, tl), (0, w - _ov, tr), (h - _ov, 0, bl), (h - _ov, w - _ov, br)):
                        for r in range(h):
                            for c in range(w):
                                if blk[r][c] != b or out[qr + r][qc + c] == b:
                                    out[qr + r][qc + c] = blk[r][c]
                    return tuple(tuple(row) for row in out)

                if all(_apply_quad(x) == y for x, y in train_pairs):
                    return _apply_quad

    return None


def induce_block_downsample_and_symmetry_inpaint(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Block-grid downsampling (unique/majority color per cell block) & occluded-patch symmetry inpainting."""
    if not train_pairs:
        return None

    # 1. Equal-stride block downsampling: H_in = k_r * H_out, W_in = k_c * W_out
    if all(len(x) >= len(y) and len(x[0]) >= len(y[0]) and len(x) % len(y) == 0 and len(x[0]) % len(y[0]) == 0 for x, y in train_pairs):
        if any(len(x) > len(y) or len(x[0]) > len(y[0]) for x, y in train_pairs):
            for mode in ("mode_nonbg", "first_nonbg"):
                def _apply_ds(g: Grid, _oh: int = len(train_pairs[0][1]), _ow: int = len(train_pairs[0][1][0]), _m: str = mode) -> Grid:
                    h, w = _dims(g)
                    if h % _oh != 0 or w % _ow != 0:
                        return g
                    kr, kc = h // _oh, w // _ow
                    b = _bg(g)
                    out = [[b] * _ow for _ in range(_oh)]
                    for br in range(_oh):
                        for bc in range(_ow):
                            vals = [g[br * kr + ir][bc * kc + ic] for ir in range(kr) for ic in range(kc) if g[br * kr + ir][bc * kc + ic] != b]
                            if vals:
                                out[br][bc] = vals[0] if _m == "first_nonbg" else Counter(vals).most_common(1)[0][0]
                    return tuple(tuple(row) for row in out)

                # Only valid if all training outputs share dimensions (constant output grid shape)
                if len({_dims(y) for _, y in train_pairs}) == 1 and all(_apply_ds(x) == y for x, y in train_pairs):
                    return _apply_ds

    # 2. Occluded solid-rectangle symmetry inpainting (full grid or cropped patch)
    def _find_solid_occluder_bbox(g: Grid) -> Optional[Tuple[int, int, int, int, int]]:
        h, w = _dims(g)
        cnt = Counter(v for row in g for v in row)
        for col, c_num in sorted(cnt.items(), key=lambda kv: kv[1]):
            if c_num < 4:
                continue
            pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == col]
            r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
            c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
            if (r1 - r0 + 1) * (c1 - c0 + 1) == len(pts) and r1 > r0 and c1 > c0:
                if (r1 - r0 + 1) < h and (c1 - c0 + 1) < w:
                    return (col, r0, c0, r1, c1)
        return None

    for return_patch in (True, False):
        def _apply_inpaint(g: Grid, _rp: bool = return_patch) -> Grid:
            occ = _find_solid_occluder_bbox(g)
            if occ is None:
                return g
            ocol, r0, c0, r1, c1 = occ
            h, w = _dims(g)
            # Test which symmetry maps outside cells to equal outside cells
            sym_ops = ["flip_h", "flip_v", "rot180"]
            if h == w:
                sym_ops.extend(["transpose", "rot90", "rot270"])
            best_op = None
            best_score = -1
            for sop in sym_ops:
                sg = _d4_op(g, sop)
                tot = 0
                ok = 0
                for r in range(h):
                    for c in range(w):
                        if g[r][c] != ocol and sg[r][c] != ocol:
                            tot += 1
                            if g[r][c] == sg[r][c]:
                                ok += 1
                if tot > 0 and ok == tot and tot > best_score:
                    best_score = tot
                    best_op = sop
            if best_op is None:
                return g
            sg = _d4_op(g, best_op)
            if _rp:
                return tuple(tuple(sg[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))
            out = [list(row) for row in g]
            for r in range(r0, r1 + 1):
                for c in range(c0, c1 + 1):
                    out[r][c] = sg[r][c]
            return tuple(tuple(row) for row in out)

        if all(_apply_inpaint(x) == y for x, y in train_pairs):
            return _apply_inpaint

    return None


def induce_object_relational_and_cavity_rules(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Enclosed cavity seed-flood, framed hollow-rect interior extraction, 2x2 corner-legend color swap, and marker-ray recolor."""
    if not train_pairs:
        return None
    same_shape = all(_dims(x) == _dims(y) for x, y in train_pairs)

    # 1. Framed hollow-rectangle interior extraction (len(y) < len(x) and len(y[0]) < len(x[0]))
    if all(len(y) < len(x) and len(y[0]) < len(x[0]) for x, y in train_pairs):
        for sel in ("max_area", "min_area"):
            def _apply_frame(g: Grid, _sel: str = sel) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                cands: List[Tuple[int, int, int, int, int]] = []
                # Collect candidate solid horizontal border segments by color
                by_col: Dict[int, List[Tuple[int, int]]] = {}
                for r in range(h):
                    for c in range(w):
                        v = g[r][c]
                        if v != b:
                            by_col.setdefault(v, []).append((r, c))
                for col, pts in by_col.items():
                    if len(pts) < 8:
                        continue
                    rows_p = sorted({p[0] for p in pts})
                    cols_p = sorted({p[1] for p in pts})
                    for i, r0 in enumerate(rows_p):
                        for r1 in rows_p[i + 1 :]:
                            if r1 - r0 < 2:
                                continue
                            for j, c0 in enumerate(cols_p):
                                for c1 in cols_p[j + 1 :]:
                                    if c1 - c0 < 2:
                                        continue
                                    if (
                                        all(g[r0][c] == col and g[r1][c] == col for c in range(c0, c1 + 1))
                                        and all(g[r][c0] == col and g[r][c1] == col for r in range(r0, r1 + 1))
                                    ):
                                        cands.append(((r1 - r0 - 1) * (c1 - c0 - 1), r0, c0, r1, c1))
                if not cands:
                    return g
                _, r0, c0, r1, c1 = max(cands) if _sel == "max_area" else min(cands)
                return tuple(tuple(g[r][c0 + 1 : c1]) for r in range(r0 + 1, r1))

            if all(_apply_frame(x) == y for x, y in train_pairs):
                return _apply_frame

    if not same_shape:
        return None

    # 2. Enclosed cavity flood by internal seed pixel (e.g. wall=mode_nonbg enclosing bg + 1 seed pixel)
    def _apply_cavity_seed(g: Grid) -> Grid:
        h, w = _dims(g)
        b = _bg(g)
        cnt = Counter(v for row in g for v in row if v != b)
        if not cnt:
            return g
        wall = cnt.most_common(1)[0][0]
        # BFS exterior non-wall cells reachable from border
        ext = [[False] * w for _ in range(h)]
        dq: List[Tuple[int, int]] = []
        for r in range(h):
            for c in (0, w - 1):
                if g[r][c] != wall and not ext[r][c]:
                    ext[r][c] = True
                    dq.append((r, c))
        for c in range(w):
            for r in (0, h - 1):
                if g[r][c] != wall and not ext[r][c]:
                    ext[r][c] = True
                    dq.append((r, c))
        while dq:
            cr, cc = dq.pop()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < h and 0 <= nc < w and not ext[nr][nc] and g[nr][nc] != wall:
                    ext[nr][nc] = True
                    dq.append((nr, nc))
        # Connected interior non-wall components
        vis = [[False] * w for _ in range(h)]
        out = [list(row) for row in g]
        for r in range(h):
            for c in range(w):
                if not ext[r][c] and not vis[r][c] and g[r][c] != wall:
                    comp: List[Tuple[int, int]] = [(r, c)]
                    vis[r][c] = True
                    seeds: set[int] = set()
                    idx = 0
                    while idx < len(comp):
                        cr, cc = comp[idx]
                        idx += 1
                        if g[cr][cc] != b:
                            seeds.add(g[cr][cc])
                        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            nr, nc = cr + dr, cc + dc
                            if 0 <= nr < h and 0 <= nc < w and not ext[nr][nc] and not vis[nr][nc] and g[nr][nc] != wall:
                                vis[nr][nc] = True
                                comp.append((nr, nc))
                    if len(seeds) == 1:
                        sc = next(iter(seeds))
                        for cr, cc in comp:
                            out[cr][cc] = sc
        return tuple(tuple(row) for row in out)

    if all(_apply_cavity_seed(x) == y for x, y in train_pairs):
        return _apply_cavity_seed

    # 3. 2x2 Corner-Legend Color Swap (outside the 2x2 legend)
    if all(len(x) >= 4 and len(x[0]) >= 4 for x, _ in train_pairs):
        for corner in ("tl", "tr", "bl", "br"):
            for swap_kind in ("horiz", "vert", "diag"):
                def _apply_legend_swap(g: Grid, _cn: str = corner, _sk: str = swap_kind) -> Grid:
                    h, w = _dims(g)
                    r0 = 0 if _cn.startswith("t") else h - 2
                    c0 = 0 if _cn.endswith("l") else w - 2
                    a, b0 = g[r0][c0], g[r0][c0 + 1]
                    c1, d = g[r0 + 1][c0], g[r0 + 1][c0 + 1]
                    bg_c = _bg(g)
                    if bg_c in (a, b0, c1, d) or len({a, b0, c1, d}) < 4:
                        return g
                    if _sk == "horiz":
                        mp = {a: b0, b0: a, c1: d, d: c1}
                    elif _sk == "vert":
                        mp = {a: c1, c1: a, b0: d, d: b0}
                    else:
                        mp = {a: d, d: a, b0: c1, c1: b0}
                    out = [list(row) for row in g]
                    for r in range(h):
                        for c in range(w):
                            if not (r0 <= r <= r0 + 1 and c0 <= c <= c0 + 1):
                                if g[r][c] in mp:
                                    out[r][c] = mp[g[r][c]]
                    return tuple(tuple(row) for row in out)

                if all(_apply_legend_swap(x) == y for x, y in train_pairs):
                    return _apply_legend_swap

    # 4. Singleton Marker-Ray Recolor Objects (shoot straight rays from isolated 1x1 markers, recolor hit objects)
    for paint_ray in (True, False):
        def _apply_marker_ray(g: Grid, _pr: bool = paint_ray) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            cnt = Counter(v for row in g for v in row if v != b)
            if len(cnt) < 2:
                return g
            # Singleton pixels whose color count == 1 or isolated 1x1 pixel with no same-color neighbor
            markers: List[Tuple[int, int, int]] = []
            for r in range(h):
                for c in range(w):
                    v = g[r][c]
                    if v == b:
                        continue
                    has_same = any(
                        0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] == v
                        for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                        if (dr, dc) != (0, 0)
                    )
                    if not has_same:
                        markers.append((r, c, v))
            if not markers:
                return g
            # Connected non-bg components
            comp_id = [[-1] * w for _ in range(h)]
            comps: List[List[Tuple[int, int]]] = []
            for r in range(h):
                for c in range(w):
                    if g[r][c] != b and comp_id[r][c] == -1:
                        cid = len(comps)
                        q = [(r, c)]
                        comp_id[r][c] = cid
                        i = 0
                        while i < len(q):
                            cr, cc = q[i]
                            i += 1
                            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                                nr, nc = cr + dr, cc + dc
                                if 0 <= nr < h and 0 <= nc < w and g[nr][nc] != b and comp_id[nr][nc] == -1:
                                    comp_id[nr][nc] = cid
                                    q.append((nr, nc))
                        comps.append(q)
            out = [list(row) for row in g]
            for mr, mc, mcol in markers:
                mcid = comp_id[mr][mc]
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    path: List[Tuple[int, int]] = []
                    nr, nc = mr + dr, mc + dc
                    hit_cid = -1
                    while 0 <= nr < h and 0 <= nc < w:
                        if comp_id[nr][nc] != -1 and comp_id[nr][nc] != mcid:
                            hit_cid = comp_id[nr][nc]
                            break
                        path.append((nr, nc))
                        nr += dr
                        nc += dc
                    if hit_cid != -1 and len(comps[hit_cid]) > 1:
                        if _pr:
                            for pr, pc in path:
                                out[pr][pc] = mcol
                        for hr, hc in comps[hit_cid]:
                            out[hr][hc] = mcol
            return tuple(tuple(row) for row in out)

        if all(_apply_marker_ray(x) == y for x, y in train_pairs):
            return _apply_marker_ray

    return None


def _extract_objects_fs(g: Grid, *, conn8: bool = True, same_color: bool = False) -> List[Dict[str, Any]]:
    """FairlySymbolic object-multigraph extractor with topological hole & symmetry attributes."""
    h, w = _dims(g)
    b = _bg(g)
    vis = [[False] * w for _ in range(h)]
    nbrs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if not conn8 else (
        (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)
    )
    objs: List[Dict[str, Any]] = []
    for r in range(h):
        for c in range(w):
            v0 = g[r][c]
            if v0 == b or vis[r][c]:
                continue
            q = [(r, c)]
            vis[r][c] = True
            i = 0
            while i < len(q):
                cr, cc = q[i]
                i += 1
                for dr, dc in nbrs:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc]:
                        nv = g[nr][nc]
                        if (nv == v0) if same_color else (nv != b):
                            vis[nr][nc] = True
                            q.append((nr, nc))
            r0, r1 = min(p[0] for p in q), max(p[0] for p in q)
            c0, c1 = min(p[1] for p in q), max(p[1] for p in q)
            oh, ow = r1 - r0 + 1, c1 - c0 + 1
            patch = tuple(
                tuple(g[r0 + dr][c0 + dc] if (r0 + dr, c0 + dc) in set(q) else b for dc in range(ow))
                for dr in range(oh)
            )
            cols = {g[pr][pc] for pr, pc in q}
            # Count enclosed background holes inside bbox
            pts_set = {(pr - r0, pc - c0) for pr, pc in q}
            bg_vis = [[False] * ow for _ in range(oh)]
            edge_q: deque[tuple[int, int]] = deque()
            for ir in range(oh):
                for ic in range(ow):
                    if (ir in (0, oh - 1) or ic in (0, ow - 1)) and (ir, ic) not in pts_set and not bg_vis[ir][ic]:
                        bg_vis[ir][ic] = True
                        edge_q.append((ir, ic))
            while edge_q:
                er, ec = edge_q.popleft()
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = er + dr, ec + dc
                    if 0 <= nr < oh and 0 <= nc < ow and (nr, nc) not in pts_set and not bg_vis[nr][nc]:
                        bg_vis[nr][nc] = True
                        edge_q.append((nr, nc))
            holes = 0
            for ir in range(oh):
                for ic in range(ow):
                    if (ir, ic) not in pts_set and not bg_vis[ir][ic]:
                        holes += 1
                        hq = deque([(ir, ic)])
                        bg_vis[ir][ic] = True
                        while hq:
                            hr, hc = hq.popleft()
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                nr, nc = hr + dr, hc + dc
                                if 0 <= nr < oh and 0 <= nc < ow and (nr, nc) not in pts_set and not bg_vis[nr][nc]:
                                    bg_vis[nr][nc] = True
                                    hq.append((nr, nc))
            sym_h = sum(1 for ir in range(oh) for ic in range(ow) if patch[ir][ic] == patch[ir][ow - 1 - ic])
            sym_v = sum(1 for ir in range(oh) for ic in range(ow) if patch[ir][ic] == patch[oh - 1 - ir][ic])
            objs.append({
                "r0": r0, "c0": c0, "h": oh, "w": ow, "area": len(q),
                "n_colors": len(cols), "colors": cols, "main_color": Counter(g[pr][pc] for pr, pc in q).most_common(1)[0][0],
                "holes": holes, "sym": sym_h + sym_v, "pts": [(pr - r0, pc - c0, g[pr][pc]) for pr, pc in q],
                "patch": patch,
            })
    return objs


def induce_fairly_symbolic_and_periodic(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """FairlySymbolic (arXiv:2611.13831) object-multigraph selection/stamping + 2D periodic autocorrelation consensus."""
    if not train_pairs:
        return None

    # 1. Object-Property Extract / Crop (FairlySymbolic parser -> selector -> crop projector)
    if all(len(y) <= len(x) and len(y[0]) <= len(x[0]) for x, y in train_pairs):
        for conn8 in (True, False):
            for same_color in (False, True):
                objs_by_x = [_extract_objects_fs(x, conn8=conn8, same_color=same_color) for x, _ in train_pairs]
                if any(len(os_) < 2 for os_ in objs_by_x):
                    continue
                for sel_key in (
                    "max_area", "min_area", "max_colors", "max_holes",
                    "min_holes_nonzero", "max_sym", "min_sym", "unique_color", "unique_shape",
                ):
                    def _pick_obj(os_: List[Dict[str, Any]], _sk: str = sel_key) -> Optional[Dict[str, Any]]:
                        if not os_:
                            return None
                        if _sk == "max_area":
                            return max(os_, key=lambda o: o["area"])
                        if _sk == "min_area":
                            return min(os_, key=lambda o: o["area"])
                        if _sk == "max_colors":
                            return max(os_, key=lambda o: (o["n_colors"], o["area"]))
                        if _sk == "max_holes":
                            return max(os_, key=lambda o: (o["holes"], o["area"]))
                        if _sk == "min_holes_nonzero":
                            hw = [o for o in os_ if o["holes"] > 0]
                            return min(hw, key=lambda o: o["area"]) if hw else None
                        if _sk == "max_sym":
                            return max(os_, key=lambda o: (o["sym"], o["area"]))
                        if _sk == "min_sym":
                            return min(os_, key=lambda o: (o["sym"], -o["area"]))
                        if _sk == "unique_color":
                            cc = Counter(o["main_color"] for o in os_)
                            u = [o for o in os_ if cc[o["main_color"]] == 1]
                            return u[0] if len(u) == 1 else None
                        shc = Counter((o["h"], o["w"], o["area"]) for o in os_)
                        u = [o for o in os_ if shc[(o["h"], o["w"], o["area"])] == 1]
                        return u[0] if len(u) == 1 else None

                    picked = [_pick_obj(os_) for os_ in objs_by_x]
                    if all(po is not None and po["patch"] == y for po, (_, y) in zip(picked, train_pairs)):
                        def _obj_crop(g: Grid, _c8: bool = conn8, _sc: bool = same_color, _sk: str = sel_key) -> Grid:
                            os_ = _extract_objects_fs(g, conn8=_c8, same_color=_sc)
                            if _sk == "max_area":
                                o = max(os_, key=lambda z: z["area"]) if os_ else None
                            elif _sk == "min_area":
                                o = min(os_, key=lambda z: z["area"]) if os_ else None
                            elif _sk == "max_colors":
                                o = max(os_, key=lambda z: (z["n_colors"], z["area"])) if os_ else None
                            elif _sk == "max_holes":
                                o = max(os_, key=lambda z: (z["holes"], z["area"])) if os_ else None
                            elif _sk == "min_holes_nonzero":
                                hw = [z for z in os_ if z["holes"] > 0]
                                o = min(hw, key=lambda z: z["area"]) if hw else (os_[0] if os_ else None)
                            elif _sk == "max_sym":
                                o = max(os_, key=lambda z: (z["sym"], z["area"])) if os_ else None
                            elif _sk == "min_sym":
                                o = min(os_, key=lambda z: (z["sym"], -z["area"])) if os_ else None
                            elif _sk == "unique_color":
                                cc = Counter(z["main_color"] for z in os_)
                                u = [z for z in os_ if cc[z["main_color"]] == 1]
                                o = u[0] if u else (os_[0] if os_ else None)
                            else:
                                shc = Counter((z["h"], z["w"], z["area"]) for z in os_)
                                u = [z for z in os_ if shc[(z["h"], z["w"], z["area"])] == 1]
                                o = u[0] if u else (os_[0] if os_ else None)
                            return o["patch"] if o is not None else g
                        return _obj_crop

    # 2. 2D Autocorrelation Periodic Consensus Denoising (tolerates touching noise & partial borders!)
    if all(_dims(x) == _dims(y) and len(x) >= 6 and len(x[0]) >= 6 for x, y in train_pairs):
        def _apply_periodic_autocorr(g: Grid) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            # Find period (pr, pc) in 2..h//2 x 2..w//2 maximizing non-bg shift agreement
            best_p: Optional[Tuple[int, int]] = None
            best_sc = 0.0
            for pr in range(2, min(14, h // 2 + 1)):
                for pc in range(2, min(14, w // 2 + 1)):
                    agree = 0
                    total = 0
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if r + pr < h and (v != b or g[r + pr][c] != b):
                                total += 1
                                if v == g[r + pr][c]:
                                    agree += 1
                            if c + pc < w and (v != b or g[r][c + pc] != b):
                                total += 1
                                if v == g[r][c + pc]:
                                    agree += 1
                    if total >= 8:
                        sc = agree / total
                        if sc > best_sc and sc >= 0.72:
                            best_sc = sc
                            best_p = (pr, pc)
            if best_p is None:
                return g
            pr, pc = best_p
            # Check phase offset across row/col modulus (or tile-grid offset)
            buckets: Dict[Tuple[int, int], Counter[int]] = defaultdict(Counter)
            for r in range(h):
                for c in range(w):
                    buckets[(r % pr, c % pc)][g[r][c]] += 1
            return tuple(
                tuple(buckets[(r % pr, c % pc)].most_common(1)[0][0] for c in range(w))
                for r in range(h)
            )

        if all(_apply_periodic_autocorr(x) == y for x, y in train_pairs):
            return _apply_periodic_autocorr

    # 3. Diagonal & Anti-Diagonal Periodic Stripes ((r + c) % k, (r - c) % k)
    if all(_dims(x) == _dims(y) for x, y in train_pairs):
        for diag_sign in (1, -1):
            for k in range(2, 9):
                def _apply_diag_period(g: Grid, _ds: int = diag_sign, _k: int = k) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    buckets: Dict[int, Counter[int]] = defaultdict(Counter)
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if v != b:
                                buckets[(r + _ds * c) % _k][v] += 1
                    if len(buckets) < 2:
                        return g
                    fill_map = {m: cnt.most_common(1)[0][0] for m, cnt in buckets.items()}
                    return tuple(
                        tuple(fill_map.get((r + _ds * c) % _k, g[r][c]) for c in range(w))
                        for r in range(h)
                    )

                if all(_apply_diag_period(x) == y for x, y in train_pairs):
                    return _apply_diag_period

    # 4. Local Foreground Bounding-Box D4 Symmetry Completion (inpaint bg pixels inside fg bbox)
    if all(_dims(x) == _dims(y) for x, y in train_pairs):
        for sym_mode in ("rot180", "flip_h", "flip_v", "four_way"):
            def _apply_bbox_sym(g: Grid, _sm: str = sym_mode) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != b]
                if not pts:
                    return g
                r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
                c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
                out = [list(row) for row in g]
                for r in range(r0, r1 + 1):
                    for c in range(c0, c1 + 1):
                        if out[r][c] != b:
                            continue
                        mr, mc = r0 + r1 - r, c0 + c1 - c
                        if _sm == "rot180":
                            cands = (g[mr][mc],)
                        elif _sm == "flip_h":
                            cands = (g[r][mc],)
                        elif _sm == "flip_v":
                            cands = (g[mr][c],)
                        else:
                            cands = (g[r][mc], g[mr][c], g[mr][mc])
                        nbg = [v for v in cands if v != b]
                        if nbg:
                            out[r][c] = nbg[0]
                return tuple(tuple(row) for row in out)

            if all(_apply_bbox_sym(x) == y for x, y in train_pairs):
                return _apply_bbox_sym

    return None


def induce_object_slide_and_stripes(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal arithmetic-progression stripe broadcast + cardinal object-to-anchor attraction."""
    if not train_pairs or not all(_dims(x) == _dims(y) for x, y in train_pairs):
        return None

    # 1. Seeded arithmetic-progression multi-stripe wave (horizontal or vertical)
    for axis in ("col", "row"):
        def _apply_stripe_wave(g: Grid, _ax: str = axis) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            pts = [(r, c, g[r][c]) for r in range(h) for c in range(w) if g[r][c] != b]
            if len(pts) < 2 or len(pts) > 6:
                return g
            # Require each marker on a distinct coordinate along the stripe axis
            coords = sorted(
                ((c if _ax == "col" else r), col)
                for r, c, col in pts
            )
            pos = [p for p, _ in coords]
            if len(set(pos)) != len(pos):
                return g
            step = pos[1] - pos[0]
            if step <= 0 or any(pos[i + 1] - pos[i] != step for i in range(len(pos) - 1)):
                return g
            limit = w if _ax == "col" else h
            cols = [c for _, c in coords]
            out = [list(row) for row in g]
            k = 0
            p = pos[0]
            while p < limit:
                col_v = cols[k % len(cols)]
                if _ax == "col":
                    for rr in range(h):
                        out[rr][p] = col_v
                else:
                    for cc in range(w):
                        out[p][cc] = col_v
                p += step
                k += 1
            return tuple(tuple(row) for row in out)

        if all(_apply_stripe_wave(x) == y for x, y in train_pairs):
            return _apply_stripe_wave

    # 2. Object-to-Anchor Slide / Magnetize (move secondary object straight along N/S/E/W until 4-adjacent to anchor)
    for anchor_mode in ("second_color", "border_or_largest"):
        def _apply_slide(g: Grid, _am: str = anchor_mode) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            objs = _extract_objects_fs(g, conn8=False, same_color=True)
            if len(objs) != 2:
                return g
            # Identify anchor vs mover: anchor stays fixed, mover slides toward anchor
            o0, o1 = objs[0], objs[1]
            # Anchor touches border more or is ordered by color/area
            if _am == "border_or_largest":
                def _on_border(o: Dict[str, Any]) -> int:
                    return int(any(o["r0"] + dr in (0, h - 1) or o["c0"] + dc in (0, w - 1) for dr, dc, _ in o["pts"]))
                anchor, mover = (o0, o1) if (_on_border(o0), o0["area"]) >= (_on_border(o1), o1["area"]) else (o1, o0)
            else:
                anchor, mover = (o1, o0)
            anc_cells = {(anchor["r0"] + dr, anchor["c0"] + dc) for dr, dc, _ in anchor["pts"]}
            mov_cells = [(mover["r0"] + dr, mover["c0"] + dc, col) for dr, dc, col in mover["pts"]]
            # Try straight cardinal directions (dr, dc) and pick the unique direction that touches anchor without overlapping
            best_shifted = None
            for d_r, d_c in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                step = 1
                while True:
                    shifted = [(r + step * d_r, c + step * d_c, col) for r, c, col in mov_cells]
                    if any(not (0 <= r < h and 0 <= c < w) for r, c, _ in shifted):
                        break
                    if any((r, c) in anc_cells for r, c, _ in shifted):
                        if step > 1:
                            # Stop 1 step before collision
                            prev_s = [(r + (step - 1) * d_r, c + (step - 1) * d_c, col) for r, c, col in mov_cells]
                            best_shifted = prev_s
                        break
                    step += 1
                if best_shifted is not None:
                    break
            if best_shifted is None:
                return g
            out = [list(row) for row in g]
            for r, c, _ in mov_cells:
                out[r][c] = b
            for r, c, col in best_shifted:
                out[r][c] = col
            return tuple(tuple(row) for row in out)

        if all(_apply_slide(x) == y for x, y in train_pairs):
            return _apply_slide

    return None


def induce_motif_stencil_stamp(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Zero-conflict local cellular stencil learner for isolated pixels and 5-cell `+` motifs."""
    if not train_pairs or not all(_dims(x) == _dims(y) for x, y in train_pairs):
        return None

    # Mode 1: Isolated-pixel stencil: keyed by pixel color -> {(dr, dc): out_color} in [-2..2]
    b0 = _bg(train_pairs[0][0])
    iso_votes: dict[int, dict[tuple[int, int], set[int]]] = defaultdict(lambda: defaultdict(set))
    iso_bad = False
    for x, y in train_pairs:
        h, w = _dims(x)
        b = _bg(x)
        for r in range(h):
            for c in range(w):
                v = x[r][c]
                if v == b:
                    continue
                if any(
                    0 <= r + dr < h and 0 <= c + dc < w and x[r + dr][c + dc] != b
                    for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr or dc)
                ):
                    iso_bad = True
                    continue
                for dr in range(-1, 2):
                    for dc in range(-1, 2):
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < h and 0 <= nc < w and x[nr][nc] == b:
                            iso_votes[v][(dr, dc)].add(y[nr][nc])
    if iso_votes and not iso_bad:
        stencils: dict[int, dict[tuple[int, int], int]] = {}
        ok_iso = True
        for col, offs in iso_votes.items():
            stencils[col] = {}
            for off, vals in offs.items():
                if len(vals) != 1:
                    ok_iso = False
                    break
                val = next(iter(vals))
                if val != b0:
                    stencils[col][off] = val
            if not ok_iso:
                break
        if ok_iso and any(stencils.values()):
            def _apply_iso_stencil(g: Grid, _st: dict[int, dict[tuple[int, int], int]] = stencils) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                out = [list(row) for row in g]
                for r in range(h):
                    for c in range(w):
                        v = g[r][c]
                        if v in _st:
                            for (dr, dc), nv in _st[v].items():
                                nr, nc = r + dr, c + dc
                                if 0 <= nr < h and 0 <= nc < w and out[nr][nc] == b:
                                    out[nr][nc] = nv
                return tuple(tuple(row) for row in out)

            if all(_apply_iso_stencil(x) == y for x, y in train_pairs):
                return _apply_iso_stencil

    # Mode 2: 5-cell `+` motif stencil: (center_c, arm_c) -> {(dr, dc): out_color} in [-2..2]
    plus_votes: dict[tuple[int, int], dict[tuple[int, int], set[int]]] = defaultdict(lambda: defaultdict(set))
    for x, y in train_pairs:
        h, w = _dims(x)
        b = _bg(x)
        for r in range(1, h - 1):
            for c in range(1, w - 1):
                vc = x[r][c]
                if vc == b:
                    continue
                arms = {x[r - 1][c], x[r + 1][c], x[r][c - 1], x[r][c + 1]}
                if len(arms) == 1:
                    va = next(iter(arms))
                    if va != b and va != vc:
                        for dr in range(-2, 3):
                            for dc in range(-2, 3):
                                nr, nc = r + dr, c + dc
                                if 0 <= nr < h and 0 <= nc < w and x[nr][nc] == b:
                                    plus_votes[(vc, va)][(dr, dc)].add(y[nr][nc])
    if plus_votes:
        pstencils: dict[tuple[int, int], dict[tuple[int, int], int]] = {}
        ok_p = True
        for key, offs in plus_votes.items():
            pstencils[key] = {}
            for off, vals in offs.items():
                if len(vals) != 1:
                    ok_p = False
                    break
                val = next(iter(vals))
                if val != b0:
                    pstencils[key][off] = val
            if not ok_p:
                break
        if ok_p and any(pstencils.values()):
            # First try role-parameterized `+` stencil ('center' / 'arm' / constant color) for color-invariant generalization
            role_offsets: dict[tuple[int, int], set[str | int]] = defaultdict(set)
            for (vc, va), offs in pstencils.items():
                for off, nv in offs.items():
                    if nv == vc:
                        role_offsets[off].add("center")
                    elif nv == va:
                        role_offsets[off].add("arm")
                    else:
                        role_offsets[off].add(nv)
            if role_offsets and all(len(v) == 1 for v in role_offsets.values()):
                role_map: dict[tuple[int, int], str | int] = {off: next(iter(vs)) for off, vs in role_offsets.items()}

                def _apply_role_plus(g: Grid, _rm: dict[tuple[int, int], str | int] = role_map) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    out = [list(row) for row in g]
                    for r in range(1, h - 1):
                        for c in range(1, w - 1):
                            vc = g[r][c]
                            if vc == b:
                                continue
                            arms = {g[r - 1][c], g[r + 1][c], g[r][c - 1], g[r][c + 1]}
                            if len(arms) == 1:
                                va = next(iter(arms))
                                if va != b and va != vc:
                                    for (dr, dc), spec in _rm.items():
                                        nr, nc = r + dr, c + dc
                                        if 0 <= nr < h and 0 <= nc < w and out[nr][nc] == b:
                                            out[nr][nc] = vc if spec == "center" else (va if spec == "arm" else int(spec))
                    return tuple(tuple(row) for row in out)

                if all(_apply_role_plus(x) == y for x, y in train_pairs):
                    return _apply_role_plus

            def _apply_plus_stencil(g: Grid, _st: dict[tuple[int, int], dict[tuple[int, int], int]] = pstencils) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                out = [list(row) for row in g]
                for r in range(1, h - 1):
                    for c in range(1, w - 1):
                        vc = g[r][c]
                        if vc == b:
                            continue
                        arms = {g[r - 1][c], g[r + 1][c], g[r][c - 1], g[r][c + 1]}
                        if len(arms) == 1:
                            key = (vc, next(iter(arms)))
                            if key in _st:
                                for (dr, dc), nv in _st[key].items():
                                    nr, nc = r + dr, c + dc
                                    if 0 <= nr < h and 0 <= nc < w and out[nr][nc] == b:
                                        out[nr][nc] = nv
                return tuple(tuple(row) for row in out)

            if all(_apply_plus_stencil(x) == y for x, y in train_pairs):
                return _apply_plus_stencil

    return None


def induce_symetric_near_miss_repair(
    train_pairs: Sequence[tuple[Grid, Grid]],
    candidates: Sequence[tuple[str, Callable[[Grid], Grid], list[Grid]]],
) -> Optional[tuple[str, Callable[[Grid], Grid]]]:
    """SyMetric Observational-Similarity Local Repair (arXiv:2206.06164).

    Scores existing dimensional-matching candidates by Hamming similarity; for top near-misses
    (>= 70% cell agreement), induces a clean local residual repair (object/interior shift or
    residual bbox fill) and accepts ONLY if composed program achieves 100% exact match on all train pairs.
    """
    if not train_pairs:
        return None
    targets = [y for _, y in train_pairs]
    scored: list[tuple[float, str, Callable[[Grid], Grid], list[Grid]]] = []
    for name, fn, preds in candidates:
        if len(preds) != len(targets) or any(_dims(p) != _dims(t) for p, t in zip(preds, targets)):
            continue
        tot = sum(len(t) * len(t[0]) for t in targets)
        same = sum(1 for p, t in zip(preds, targets) for r in range(len(t)) for c in range(len(t[0])) if p[r][c] == t[r][c])
        sim = same / max(1, tot)
        if 0.68 <= sim < 1.0:
            scored.append((sim, name, fn, preds))
    scored.sort(key=lambda item: -item[0])

    for _sim, name, fn, preds in scored[:4]:
        # Try 1: residual interior-shear / object-shift by (dr, dc) for each non-bg color or all fg
        for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1)):
            for interior_only in (True, False):
                def _shift_res(g: Grid, _dr: int = dr, _dc: int = dc, _io: bool = interior_only) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    out = [list(row) for row in g]
                    objs = _extract_objects_fs(g, conn8=True, same_color=True)
                    for o in objs:
                        r0, c0 = o["r0"], o["c0"]
                        r1, c1 = r0 + o["h"] - 1, c0 + o["w"] - 1
                        pts = [(r0 + pr, c0 + pc, col) for pr, pc, col in o["pts"]]
                        if _io:
                            pts_to_move = [(r, c, col) for r, c, col in pts if r0 < r < r1]
                        else:
                            pts_to_move = pts
                        if not pts_to_move:
                            continue
                        for r, c, _ in pts_to_move:
                            out[r][c] = b
                        for r, c, col in pts_to_move:
                            nr, nc = r + _dr, c + _dc
                            if 0 <= nr < h and 0 <= nc < w:
                                out[nr][nc] = col
                    return tuple(tuple(row) for row in out)

                if all(_shift_res(p) == t for p, t in zip(preds, targets)):
                    return (
                        f"SYMETRIC[{name} >> shift({dr},{dc},io={interior_only})]",
                        lambda g, _f=fn, _sr=_shift_res: _sr(_f(g)),
                    )

        # Try 2: residual uniform-color fill on symmetric difference bbox if residual is monochromatic
        res_cols = {t[r][c] for p, t in zip(preds, targets) for r in range(len(t)) for c in range(len(t[0])) if p[r][c] != t[r][c]}
        if len(res_cols) == 1:
            rc = next(iter(res_cols))
            sub_pairs = list(zip(preds, targets))
            # Check if a local 3x3 neighbor condition predicts rc exactly
            for n_req in (2, 3, 4, 1):
                def _fill_nbr(g: Grid, _rc: int = rc, _nr: int = n_req) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    out = [list(row) for row in g]
                    for r in range(h):
                        for c in range(w):
                            if g[r][c] == b:
                                cnt_nb = sum(1 for d_r, d_c in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + d_r < h and 0 <= c + d_c < w and g[r + d_r][c + d_c] != b)
                                if cnt_nb >= _nr:
                                    out[r][c] = _rc
                    return tuple(tuple(row) for row in out)

                if all(_fill_nbr(p) == t for p, t in sub_pairs):
                    return (
                        f"SYMETRIC[{name} >> nbr_fill({rc},{n_req})]",
                        lambda g, _f=fn, _fn2=_fill_nbr: _fn2(_f(g)),
                    )

    return None


def induce_geometric_and_alignment_rules(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal geometric/relational operators: Voronoi edge magnet, ortho projection onto rect,
    row/col object alignment, highlight-color D4 symmetry repair, panel consensus fill, and shared-anchor overlay."""
    if not train_pairs:
        return None

    # G1. Nearest-Border Voronoi Recolor (2204b7a8 family: opposite border walls recolor interior pixels)
    if all(_dims(x) == _dims(y) and len(x) >= 4 and len(x[0]) >= 4 for x, y in train_pairs):
        for axis in ("lr", "tb", "all4"):
            def _voronoi_edge(g: Grid, _ax: str = axis) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                top_c = g[0][0] if len(set(g[0])) == 1 and g[0][0] != b else None
                bot_c = g[h - 1][0] if len(set(g[h - 1])) == 1 and g[h - 1][0] != b else None
                left_c = g[0][0] if len({g[r][0] for r in range(h)}) == 1 and g[0][0] != b else None
                right_c = g[0][w - 1] if len({g[r][w - 1] for r in range(h)}) == 1 and g[0][w - 1] != b else None
                edges: list[tuple[str, int]] = []
                if _ax in ("lr", "all4") and left_c is not None and right_c is not None and left_c != right_c:
                    edges.extend([("L", left_c), ("R", right_c)])
                if _ax in ("tb", "all4") and top_c is not None and bot_c is not None and top_c != bot_c:
                    edges.extend([("T", top_c), ("B", bot_c)])
                if not edges:
                    return g
                out = [list(row) for row in g]
                edge_cols = {ec for _, ec in edges}
                for r in range(h):
                    for c in range(w):
                        v = g[r][c]
                        if v == b or v in edge_cols:
                            continue
                        dists = []
                        for kind, ec in edges:
                            d = c if kind == "L" else (w - 1 - c) if kind == "R" else r if kind == "T" else (h - 1 - r)
                            dists.append((d, ec))
                        dists.sort(key=lambda t: t[0])
                        if len(dists) == 1 or dists[0][0] < dists[1][0]:
                            out[r][c] = dists[0][1]
                return tuple(tuple(row) for row in out)

            if all(_voronoi_edge(x) == y for x, y in train_pairs):
                return _voronoi_edge

    # G2. Orthogonal Projection of Isolated Markers onto Primary Object BBox Face (1f642eb9 family)
    if all(_dims(x) == _dims(y) for x, y in train_pairs):
        for overwrite_edge in (True, False):
            def _proj_onto_main(g: Grid, _ov: bool = overwrite_edge) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                objs = _extract_objects_fs(g, conn8=False, same_color=True)
                if len(objs) < 2:
                    return g
                main = max(objs, key=lambda o: o["area"])
                if main["area"] < 4:
                    return g
                r0, c0 = main["r0"], main["c0"]
                r1, c1 = r0 + main["h"] - 1, c0 + main["w"] - 1
                out = [list(row) for row in g]
                for o in objs:
                    if o is main or o["area"] != 1:
                        continue
                    mr, mc, col = o["r0"], o["c0"], o["main_color"]
                    if r0 <= mr <= r1 and mc < c0:
                        tc = c0 if _ov else c0 - 1
                        if 0 <= tc < w:
                            out[mr][tc] = col
                    elif r0 <= mr <= r1 and mc > c1:
                        tc = c1 if _ov else c1 + 1
                        if 0 <= tc < w:
                            out[mr][tc] = col
                    elif c0 <= mc <= c1 and mr < r0:
                        tr = r0 if _ov else r0 - 1
                        if 0 <= tr < h:
                            out[tr][mc] = col
                    elif c0 <= mc <= c1 and mr > r1:
                        tr = r1 if _ov else r1 + 1
                        if 0 <= tr < h:
                            out[tr][mc] = col
                return tuple(tuple(row) for row in out)

            if all(_proj_onto_main(x) == y for x, y in train_pairs):
                return _proj_onto_main

    # G3. Object Row/Col Alignment to Anchor Object (1caeab9d family)
    if all(_dims(x) == _dims(y) for x, y in train_pairs):
        for axis in ("row", "col"):
            for anchor_rule in ("min_c", "max_c", "min_r", "max_r", "min_color", "max_color"):
                def _align_objs(g: Grid, _ax: str = axis, _ar: str = anchor_rule) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    objs = _extract_objects_fs(g, conn8=True, same_color=True)
                    if len(objs) < 2:
                        return g
                    if _ar == "min_c":
                        anc = min(objs, key=lambda o: o["c0"])
                    elif _ar == "max_c":
                        anc = max(objs, key=lambda o: o["c0"])
                    elif _ar == "min_r":
                        anc = min(objs, key=lambda o: o["r0"])
                    elif _ar == "max_r":
                        anc = max(objs, key=lambda o: o["r0"])
                    elif _ar == "min_color":
                        anc = min(objs, key=lambda o: o["main_color"])
                    else:
                        anc = max(objs, key=lambda o: o["main_color"])
                    out = [[b] * w for _ in range(h)]
                    for o in objs:
                        dr = (anc["r0"] - o["r0"]) if _ax == "row" else 0
                        dc = (anc["c0"] - o["c0"]) if _ax == "col" else 0
                        for pr, pc, col in o["pts"]:
                            nr, nc = o["r0"] + pr + dr, o["c0"] + pc + dc
                            if 0 <= nr < h and 0 <= nc < w:
                                out[nr][nc] = col
                    return tuple(tuple(row) for row in out)

                if all(_align_objs(x) == y for x, y in train_pairs):
                    return _align_objs

    # G4. Highlight-Color Symmetry Completion inside Foreground BBox (1b60fb0c family)
    if all(_dims(x) == _dims(y) for x, y in train_pairs):
        new_cols = sorted({v for _, y in train_pairs for row in y for v in row} - {v for x, _ in train_pairs for row in x for v in row})
        for hc in new_cols[:3]:
            for sym_mode in ("rot90_cw", "rot90_ccw", "rot180", "flip_h", "flip_v", "four_way"):
                def _sym_highlight(g: Grid, _hc: int = hc, _sm: str = sym_mode) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != b]
                    if not pts:
                        return g
                    r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
                    c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
                    bh, bw = r1 - r0 + 1, c1 - c0 + 1
                    out = [list(row) for row in g]
                    for r in range(r0, r1 + 1):
                        for c in range(c0, c1 + 1):
                            if out[r][c] != b:
                                continue
                            ir, ic = r - r0, c - c0
                            cands: list[tuple[int, int]] = []
                            if _sm == "rot180":
                                cands.append((r0 + bh - 1 - ir, c0 + bw - 1 - ic))
                            elif _sm == "flip_h":
                                cands.append((r, c0 + bw - 1 - ic))
                            elif _sm == "flip_v":
                                cands.append((r0 + bh - 1 - ir, c))
                            elif _sm == "four_way":
                                cands.extend([(r, c0 + bw - 1 - ic), (r0 + bh - 1 - ir, c), (r0 + bh - 1 - ir, c0 + bw - 1 - ic)])
                            elif _sm == "rot90_cw" and bh == bw:
                                cands.extend([(r0 + bw - 1 - ic, c0 + ir), (r0 + ic, c0 + bh - 1 - ir), (r0 + bh - 1 - ir, c0 + bw - 1 - ic)])
                            elif _sm == "rot90_ccw" and bh == bw:
                                cands.extend([(r0 + ic, c0 + bh - 1 - ir), (r0 + bw - 1 - ic, c0 + ir)])
                            if any(0 <= rr < h and 0 <= cc < w and g[rr][cc] != b for rr, cc in cands):
                                out[r][c] = _hc
                    return tuple(tuple(row) for row in out)

                if all(_sym_highlight(x) == y for x, y in train_pairs):
                    return _sym_highlight

    # G5. Divider-Panel Consensus Union Fill (1e32b0e9 family: divider color fills missing motif cells in panels)
    sp0 = _split_by_dividers_spans(train_pairs[0][0])
    if sp0 is not None and all(_dims(x) == _dims(y) for x, y in train_pairs):
        def _panel_union_fill(g: Grid) -> Grid:
            sp = _split_by_dividers_spans(g)
            if sp is None:
                return g
            div_c, r_spans, c_spans, panels = sp
            nr, nc = len(panels), len(panels[0])
            dims_set = {_dims(panels[ri][ci]) for ri in range(nr) for ci in range(nc)}
            if len(dims_set) != 1:
                return g
            ph, pw = next(iter(dims_set))
            b = _bg(g)
            # Consensus template mask: cells non-bg in the reference/majority foreground panel (top-left or max non-bg)
            flat = [panels[ri][ci] for ri in range(nr) for ci in range(nc)]
            ref = max(flat, key=lambda p: sum(v != b for row in p for v in row))
            out = [list(row) for row in g]
            for ri, (r0, r1) in enumerate(r_spans):
                for ci, (c0, c1) in enumerate(c_spans):
                    p = panels[ri][ci]
                    for ir in range(ph):
                        for ic in range(pw):
                            if ref[ir][ic] != b and p[ir][ic] == b:
                                out[r0 + ir][c0 + ic] = div_c
            return tuple(tuple(row) for row in out)

        if all(_panel_union_fill(x) == y for x, y in train_pairs):
            return _panel_union_fill

    # G6. Shared-Anchor Component Assembly / Overlay (137eaa0f family)
    if all(len(y) <= len(x) and len(y[0]) <= len(x[0]) for x, y in train_pairs):
        yh, yw = _dims(train_pairs[0][1])
        if all(_dims(y) == (yh, yw) for _, y in train_pairs):
            common_cols = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
            for anchor_c in common_cols:
                def _anchor_overlay(g: Grid, _ac: int = anchor_c, _yh: int = yh, _yw: int = yw) -> Grid:
                    b = _bg(g)
                    if _ac == b:
                        return g
                    objs = _extract_objects_fs(g, conn8=True, same_color=False)
                    if len(objs) < 2:
                        return g
                    anchored: list[tuple[int, int, list[tuple[int, int, int]]]] = []
                    for o in objs:
                        apts = [(r, c) for r, c, col in o["pts"] if col == _ac]
                        if len(apts) != 1:
                            return g
                        anchored.append((apts[0][0], apts[0][1], o["pts"]))
                    # Align all objects on their shared anchor so the combined bounding box fits tightly at (0, 0) in _yh x _yw
                    rel_pts: list[tuple[int, int, int]] = []
                    for ar, ac, pts in anchored:
                        for pr, pc, col in pts:
                            rel_pts.append((pr - ar, pc - ac, col))
                    if not rel_pts:
                        return g
                    min_dr = min(dr for dr, _, _ in rel_pts)
                    min_dc = min(dc for _, dc, _ in rel_pts)
                    cr, cc = -min_dr, -min_dc
                    out = [[b] * _yw for _ in range(_yh)]
                    for dr, dc, col in rel_pts:
                        tr, tc = cr + dr, cc + dc
                        if not (0 <= tr < _yh and 0 <= tc < _yw):
                            return g
                        if out[tr][tc] != b and out[tr][tc] != col:
                            return g
                        out[tr][tc] = col
                    return tuple(tuple(row) for row in out)

                if all(_anchor_overlay(x) == y for x, y in train_pairs):
                    return _anchor_overlay

    return None


def induce_universal_frontier_relational(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Nine universal geometric/relational ARC operator families (0 neural weights, 0 task IDs)."""
    if not train_pairs:
        return None
    same_dims_all = all(_dims(x) == _dims(y) for x, y in train_pairs)

    # U1. Color-Partitioned Object-to-Anchor Slide (works for multi-component objects by color)
    if same_dims_all:
        for role_rule in ("largest_anchor", "smallest_anchor", "border_anchor"):
            def _color_slide(g: Grid, _rr: str = role_rule) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                by_col: dict[int, list[tuple[int, int]]] = defaultdict(list)
                for r in range(h):
                    for c in range(w):
                        if g[r][c] != b:
                            by_col[g[r][c]].append((r, c))
                if len(by_col) != 2:
                    return g
                cols = sorted(by_col.keys())
                c0, c1 = cols[0], cols[1]
                pts0, pts1 = by_col[c0], by_col[c1]
                if _rr == "largest_anchor":
                    anc_col, mov_col = (c0, c1) if len(pts0) >= len(pts1) else (c1, c0)
                elif _rr == "smallest_anchor":
                    anc_col, mov_col = (c0, c1) if len(pts0) <= len(pts1) else (c1, c0)
                else:
                    b0 = sum(r in (0, h - 1) or c in (0, w - 1) for r, c in pts0)
                    b1 = sum(r in (0, h - 1) or c in (0, w - 1) for r, c in pts1)
                    anc_col, mov_col = (c0, c1) if (b0, len(pts0)) >= (b1, len(pts1)) else (c1, c0)
                anc_set = set(by_col[anc_col])
                mov_pts = by_col[mov_col]
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    step = 1
                    while True:
                        shifted = [(r + step * dr, c + step * dc) for r, c in mov_pts]
                        if any(not (0 <= r < h and 0 <= c < w) for r, c in shifted):
                            break
                        if any((r, c) in anc_set for r, c in shifted):
                            if step > 1:
                                out = [list(row) for row in g]
                                for r, c in mov_pts:
                                    out[r][c] = b
                                for r, c in mov_pts:
                                    out[r + (step - 1) * dr][c + (step - 1) * dc] = mov_col
                                return tuple(tuple(row) for row in out)
                            break
                        step += 1
                return g

            if all(_color_slide(x) == y for x, y in train_pairs):
                return _color_slide

    # U2. Color-Conditioned Full-Line Ray Emission (row / col / both / diag) with learned priority
    if same_dims_all:
        col_modes: dict[int, set[str]] = defaultdict(lambda: {"row", "col", "both", "none"})
        for x, y in train_pairs:
            h, w = _dims(x)
            b = _bg(x)
            by_c: dict[int, list[tuple[int, int]]] = defaultdict(list)
            for r in range(h):
                for c in range(w):
                    if x[r][c] != b:
                        by_c[x[r][c]].append((r, c))
            for col_v, pts in by_c.items():
                row_ok = all(all(y[r][cc] != b for cc in range(w)) for r, _ in pts)
                col_ok = all(all(y[rr][c] != b for rr in range(h)) for _, c in pts)
                allowed: set[str] = {"none"}
                if row_ok:
                    allowed.add("row")
                if col_ok:
                    allowed.add("col")
                if row_ok and col_ok:
                    allowed.add("both")
                col_modes[col_v] &= allowed
        active_cols = [c for c, ms in col_modes.items() if ms - {"none"}]
        if 1 <= len(active_cols) <= 4:
            choices_per_col = [sorted((col_modes[c] - {"none"}) | {"none"}) for c in active_cols]
            import itertools as _it

            for combo in _it.product(*choices_per_col):
                if all(m == "none" for m in combo):
                    continue
                mode_map = dict(zip(active_cols, combo))
                for order in _it.permutations(active_cols):
                    def _ray_emit(g: Grid, _mm: dict[int, str] = mode_map, _ord: tuple[int, ...] = order) -> Grid:
                        h, w = _dims(g)
                        b = _bg(g)
                        out = [list(row) for row in g]
                        for c_v in _ord:
                            m = _mm.get(c_v, "none")
                            if m == "none":
                                continue
                            for r in range(h):
                                for c in range(w):
                                    if g[r][c] == c_v:
                                        if m in ("row", "both"):
                                            for cc in range(w):
                                                out[r][cc] = c_v
                                        if m in ("col", "both"):
                                            for rr in range(h):
                                                out[rr][c] = c_v
                        return tuple(tuple(row) for row in out)

                    if all(_ray_emit(x) == y for x, y in train_pairs):
                        return _ray_emit

    # U3. Full-Line Magnet Snap & Stray Purge (stray pixels snap to matching full line; unmatched vanish)
    if same_dims_all:
        def _snap_to_full_lines(g: Grid) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            row_lines: dict[int, list[int]] = defaultdict(list)
            col_lines: dict[int, list[int]] = defaultdict(list)
            for r in range(h):
                vals = set(g[r])
                if len(vals) == 1 and next(iter(vals)) != b:
                    row_lines[g[r][0]].append(r)
            for c in range(w):
                vals = {g[r][c] for r in range(h)}
                if len(vals) == 1 and next(iter(vals)) != b:
                    col_lines[g[0][c]].append(c)
            if not row_lines and not col_lines:
                return g
            out = [[b] * w for _ in range(h)]
            for col_v, rs in row_lines.items():
                for r in rs:
                    for c in range(w):
                        out[r][c] = col_v
            for col_v, cs in col_lines.items():
                for c in cs:
                    for r in range(h):
                        out[r][c] = col_v
            for r in range(h):
                for c in range(w):
                    v = g[r][c]
                    if v == b:
                        continue
                    if v in row_lines and r not in row_lines[v]:
                        nr = min(row_lines[v], key=lambda lr: abs(lr - r))
                        sr = nr - 1 if r < nr else nr + 1
                        if 0 <= sr < h:
                            out[sr][c] = v
                    elif v in col_lines and c not in col_lines[v]:
                        nc = min(col_lines[v], key=lambda lc: abs(lc - c))
                        sc = nc - 1 if c < nc else nc + 1
                        if 0 <= sc < w:
                            out[r][sc] = v
            return tuple(tuple(row) for row in out)

        if all(_snap_to_full_lines(x) == y for x, y in train_pairs):
            return _snap_to_full_lines

    # U4. Split-Band Dual Seed Mirror & Border Frame
    if same_dims_all:
        def _split_band_frame(g: Grid) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            pts = [(r, c, g[r][c]) for r in range(h) for c in range(w) if g[r][c] != b]
            if len(pts) != 2 or h < 4 or w < 4:
                return g
            pts.sort(key=lambda t: t[0])
            (r1, c1, k1), (r2, c2, k2) = pts
            mid = h // 2
            if not (r1 < mid <= r2):
                return g
            out = [[b] * w for _ in range(h)]
            for r in range(h):
                kv = k1 if r < mid else k2
                out[r][0] = kv
                out[r][w - 1] = kv
            for c in range(w):
                out[0][c] = k1
                out[h - 1][c] = k2
                out[r1][c] = k1
                out[r2][c] = k2
            for r in range(0, r1 + 1):
                out[r][c1] = k1
            for r in range(r2, h):
                out[r][c2] = k2
            return tuple(tuple(row) for row in out)

        if all(_split_band_frame(x) == y for x, y in train_pairs):
            return _split_band_frame

    # U5. Block / Component Census Unary Bar (counts 2x2 blocks or components -> 1xK or HxW bar)
    yh0, yw0 = _dims(train_pairs[0][1])
    if all(_dims(y) == (yh0, yw0) for _, y in train_pairs) and min(yh0, yw0) <= 3:
        out_cols = sorted({v for _, y in train_pairs for row in y for v in row})
        in_cols = sorted({v for x, _ in train_pairs for row in x for v in row})
        for c_cnt in in_cols:
            for c_fill in out_cols:
                for mode in ("comp4", "block2x2"):
                    def _census_bar(g: Grid, _cc: int = c_cnt, _cf: int = c_fill, _m: str = mode, _yh: int = yh0, _yw: int = yw0) -> Grid:
                        h, w = _dims(g)
                        b = _bg(g)
                        if _cc == b or _cf == b:
                            return tuple(tuple(b for _ in range(_yw)) for _ in range(_yh))
                        if _m == "block2x2":
                            cnt = sum(
                                1 for r in range(h - 1) for c in range(w - 1)
                                if g[r][c] == _cc and g[r + 1][c] == _cc and g[r][c + 1] == _cc and g[r + 1][c + 1] == _cc
                            )
                        else:
                            objs = [o for o in _extract_objects_fs(g, conn8=False, same_color=True) if o["main_color"] == _cc]
                            cnt = len(objs)
                        out = [[b] * _yw for _ in range(_yh)]
                        if _yh == 1:
                            for idx in range(min(cnt, _yw)):
                                out[0][idx] = _cf
                        elif _yw == 1:
                            for idx in range(min(cnt, _yh)):
                                out[idx][0] = _cf
                        else:
                            for idx in range(min(cnt, _yh * _yw)):
                                out[idx // _yw][idx % _yw] = _cf
                        return tuple(tuple(row) for row in out)

                    if all(_census_bar(x) == y for x, y in train_pairs):
                        return _census_bar

    # U6. Periodic Row/Col Motif Inference & Dimension Extension (with optional uniform recolor)
    for axis in ("rows", "cols"):
        periods: list[int] = []
        cmaps: list[dict[int, int]] = []
        valid_u6 = True
        for x, y in train_pairs:
            xh, xw = _dims(x)
            yh, yw = _dims(y)
            if axis == "rows" and xw == yw and yh > xh:
                seq_x = list(x)
                seq_y = list(y)
            elif axis == "cols" and xh == yh and yw > xw:
                seq_x = [tuple(x[r][c] for r in range(xh)) for c in range(xw)]
                seq_y = [tuple(y[r][c] for r in range(yh)) for c in range(yw)]
            else:
                valid_u6 = False
                break
            # Try infer color map & minimal period p
            found_p = None
            for p in range(1, len(seq_x) + 1):
                if all(seq_x[i] == seq_x[i % p] for i in range(len(seq_x))):
                    # Check if seq_y is periodic with period p under a bijective/functional color map
                    cm: dict[int, int] = {}
                    ok_cm = True
                    for i, row_y in enumerate(seq_y):
                        row_x = seq_x[i % p]
                        for vx, vy in zip(row_x, row_y):
                            if vx in cm and cm[vx] != vy:
                                ok_cm = False
                                break
                            cm[vx] = vy
                        if not ok_cm:
                            break
                    if ok_cm:
                        found_p = p
                        periods.append(p)
                        cmaps.append(cm)
                        break
            if found_p is None:
                valid_u6 = False
                break
        if valid_u6 and periods:
            # Merge color maps across all train pairs
            merged_cm: dict[int, int] = {}
            ok_merge = True
            for cm in cmaps:
                for k, v in cm.items():
                    if k in merged_cm and merged_cm[k] != v:
                        ok_merge = False
                        break
                    merged_cm[k] = v
                if not ok_merge:
                    break
            # Infer target length ratio or fixed size
            out_lens = [len(y) if axis == "rows" else len(y[0]) for _, y in train_pairs]
            in_lens = [len(x) if axis == "rows" else len(x[0]) for x, _ in train_pairs]
            fixed_out = out_lens[0] if len(set(out_lens)) == 1 else None
            mult_k = (out_lens[0] // in_lens[0]) if all(o % i == 0 and o // i == out_lens[0] // in_lens[0] for i, o in zip(in_lens, out_lens)) else None
            if ok_merge and (fixed_out is not None or mult_k is not None):
                def _periodic_extend(g: Grid, _ax: str = axis, _cm: dict[int, int] = merged_cm, _fo: int | None = fixed_out, _mk: int | None = mult_k) -> Grid:
                    h, w = _dims(g)
                    seq = list(g) if _ax == "rows" else [tuple(g[r][c] for r in range(h)) for c in range(w)]
                    p = next((pp for pp in range(1, len(seq) + 1) if all(seq[i] == seq[i % pp] for i in range(len(seq)))), len(seq))
                    target_n = _fo if _fo is not None else len(seq) * (_mk or 1)
                    ext = [tuple(_cm.get(v, v) for v in seq[i % p]) for i in range(target_n)]
                    if _ax == "rows":
                        return tuple(ext)
                    return tuple(tuple(ext[c][r] for c in range(target_n)) for r in range(h))

                if all(_periodic_extend(x) == y for x, y in train_pairs):
                    return _periodic_extend

    # U7. D4 Symmetry Occlusion Inpainting (global D4 partner OR local 1-cell border-ring D4 match)
    for sym in ("rot180", "flip_h", "flip_v", "four_way", "transpose", "anti_transpose"):
        def _d4_occlude_inpaint(g: Grid, _sym: str = sym) -> Grid:
            h, w = _dims(g)
            counts = Counter(v for row in g for v in row)
            # Candidate occluder color forms a strict rectangular mask inside g
            for occ_c, cnt in counts.most_common():
                if cnt < 2 or cnt == h * w:
                    continue
                pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == occ_c]
                r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
                c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
                bh, bw = r1 - r0 + 1, c1 - c0 + 1
                if bh * bw != cnt or (bh == h and bw == w):
                    continue
                out = [[occ_c] * bw for _ in range(bh)]
                ok_all = True
                for r in range(r0, r1 + 1):
                    for c in range(c0, c1 + 1):
                        partners: list[tuple[int, int]] = []
                        if _sym in ("flip_h", "four_way"):
                            partners.append((r, w - 1 - c))
                        if _sym in ("flip_v", "four_way"):
                            partners.append((h - 1 - r, c))
                        if _sym in ("rot180", "four_way"):
                            partners.append((h - 1 - r, w - 1 - c))
                        if _sym == "transpose" and h == w:
                            partners.append((c, r))
                        if _sym == "anti_transpose" and h == w:
                            partners.append((w - 1 - c, h - 1 - r))
                        picked = None
                        for pr, pc in partners:
                            if 0 <= pr < h and 0 <= pc < w and g[pr][pc] != occ_c:
                                picked = g[pr][pc]
                                break
                        if picked is None:
                            ok_all = False
                            break
                        out[r - r0][c - c0] = picked
                    if not ok_all:
                        break
                if ok_all:
                    return tuple(tuple(row) for row in out)
            return g

        if all(_d4_occlude_inpaint(x) == y for x, y in train_pairs):
            return _d4_occlude_inpaint

    # U7b: Local-Context D4 Wallpaper / Reflection Patch Recovery (when symmetry axis is arbitrary)
    def _local_d4_occlude_patch(g: Grid) -> Grid:
        h, w = _dims(g)
        counts = Counter(v for row in g for v in row)
        def _map_pt(dr: int, dc: int, th: int, tw: int, op: int) -> tuple[int, int]:
            if op == 0:
                return dr, dc
            if op == 1:
                return dr, tw - 1 - dc
            if op == 2:
                return th - 1 - dr, dc
            if op == 3:
                return th - 1 - dr, tw - 1 - dc
            if op == 4:
                return dc, dr
            if op == 5:
                return dc, tw - 1 - dr
            if op == 6:
                return th - 1 - dc, dr
            return th - 1 - dc, tw - 1 - dr

        for occ_c, cnt in counts.most_common():
            if cnt < 4 or cnt == h * w:
                continue
            pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == occ_c]
            r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
            c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
            bh, bw = r1 - r0 + 1, c1 - c0 + 1
            if bh * bw != cnt or (bh == h and bw == w):
                continue
            ring: list[tuple[int, int, int]] = []
            for dr in range(-1, bh + 1):
                for dc in range(-1, bw + 1):
                    if 0 <= dr < bh and 0 <= dc < bw:
                        continue
                    rr, cc = r0 + dr, c0 + dc
                    if 0 <= rr < h and 0 <= cc < w and g[rr][cc] != occ_c:
                        ring.append((dr, dc, g[rr][cc]))
            if len(ring) < 4:
                continue
            ring_sample = ring[:24]
            n_rs = len(ring_sample)
            best_score = -1
            best_cfg: Optional[tuple[int, int, int]] = None
            for op in range(8):
                th, tw = (bh, bw) if op < 4 else (bw, bh)
                mapped = [(*_map_pt(dr, dc, bh, bw, op), val) for dr, dc, val in ring_sample]
                m0r, m0c, m0v = mapped[0]
                for sr0 in range(0, h - th + 1):
                    for sc0 in range(0, w - tw + 1):
                        g0r, g0c = sr0 + m0r, sc0 + m0c
                        if 0 <= g0r < h and 0 <= g0c < w and g[g0r][g0c] != m0v:
                            continue
                        if any(g[sr0 + rr][sc0 + cc] == occ_c for rr in range(th) for cc in range(tw)):
                            continue
                        sc_hit = 0
                        for mr, mc, val in mapped:
                            gr, gc = sr0 + mr, sc0 + mc
                            if 0 <= gr < h and 0 <= gc < w and g[gr][gc] == val:
                                sc_hit += 1
                        if sc_hit > best_score:
                            best_score = sc_hit
                            best_cfg = (op, sr0, sc0)
                            if best_score == n_rs:
                                break
                if best_score == n_rs:
                    break
            if best_cfg is not None and best_score >= max(4, int(0.6 * n_rs)):
                op, sr0, sc0 = best_cfg
                return tuple(
                    tuple(g[sr0 + mr][sc0 + mc] for dc in range(bw) for mr, mc in (_map_pt(dr, dc, bh, bw, op),))
                    for dr in range(bh)
                )
        return g

    if all(_dims(x) != _dims(y) for x, y in train_pairs):
        def _has_solid_rect_matching_out(x: Grid, y: Grid) -> bool:
            th, tw = len(y), len(y[0])
            need = th * tw
            counts = Counter(v for row in x for v in row)
            if not any(cnt == need for cnt in counts.values()):
                return False
            return True
        if all(_has_solid_rect_matching_out(x, y) for x, y in train_pairs) and all(_local_d4_occlude_patch(x) == y for x, y in train_pairs):
            return _local_d4_occlude_patch

    # U8. Separated Colored Rectangle Matrix Downsample (R x C block cluster compression, noise-tolerant)
    if all(len(y) < len(x) and len(y[0]) < len(x[0]) for x, y in train_pairs):
        def _rect_matrix_downsample(g: Grid) -> Grid:
            b = _bg(g)
            all_rect = [o for o in _extract_objects_fs(g, conn8=False, same_color=True) if o["h"] >= 2 and o["w"] >= 2 and o["area"] == o["h"] * o["w"]]
            big_rect = [o for o in all_rect if o["h"] >= 3 and o["w"] >= 3]
            objs = big_rect if len(big_rect) >= 2 else all_rect
            if len(objs) >= 2:
                # Cluster object bounding boxes into row bands and col bands
                def _cluster_1d(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
                    pts = sorted(intervals)
                    groups: list[tuple[int, int]] = []
                    cs, ce = pts[0]
                    for s, e in pts[1:]:
                        if s <= ce:
                            ce = max(ce, e)
                        else:
                            groups.append((cs, ce))
                            cs, ce = s, e
                    groups.append((cs, ce))
                    return groups
                rbands = _cluster_1d([(o["r0"], o["r0"] + o["h"]) for o in objs])
                cbands = _cluster_1d([(o["c0"], o["c0"] + o["w"]) for o in objs])
                out_m = [[b] * len(cbands) for _ in range(len(rbands))]
                for o in objs:
                    rm = o["r0"] + o["h"] / 2.0
                    cm = o["c0"] + o["w"] / 2.0
                    ri = next((i for i, (s, e) in enumerate(rbands) if s <= rm <= e), None)
                    ci = next((i for i, (s, e) in enumerate(cbands) if s <= cm <= e), None)
                    if ri is not None and ci is not None:
                        out_m[ri][ci] = o["main_color"]
                return tuple(tuple(r) for r in out_m)
            return g

        if all(_rect_matrix_downsample(x) == y for x, y in train_pairs):
            return _rect_matrix_downsample

    # U9. Self-Similar Pattern Stamp / Prefix-Band Completion
    if same_dims_all:
        # U9a: Prefix-band vertical/horizontal periodic completion (or col-0/row-0 marker prefix-band fill)
        for ax in ("rows", "cols"):
            def _prefix_band_complete(g: Grid, _ax: str = ax) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                seq = list(g) if _ax == "rows" else [tuple(g[r][c] for r in range(h)) for c in range(w)]
                # Mode 1: border-marker color on col-0 / row-0 marks the motif prefix length k; trailing empty rows repeat prefix[1:]
                edge_vals = [vec[0] for vec in seq]
                if edge_vals[0] != b:
                    mk = edge_vals[0]
                    k_len = 0
                    while k_len < len(seq) and edge_vals[k_len] == mk:
                        k_len += 1
                    if 1 <= k_len < len(seq) and all(v == b for v in edge_vals[k_len:]):
                        # Find first trailing completely-empty row/col index
                        last_ne = max((i for i, vec in enumerate(seq) if any(v != b for v in vec)), default=-1)
                        if last_ne >= k_len - 1 and last_ne + 1 < len(seq):
                            motif = [(b,) + vec[1:] for vec in seq[:k_len]]
                            out_seq = list(seq)
                            for idx in range(last_ne + 1, len(seq)):
                                out_seq[idx] = motif[(idx - (last_ne + 1)) % k_len]
                            if _ax == "rows":
                                return tuple(out_seq)
                            return tuple(tuple(out_seq[c][r] for c in range(w)) for r in range(h))
                # Mode 2: prefix itself is already periodic, fill trailing empty vectors
                non_empty = [i for i, vec in enumerate(seq) if any(v != b for v in vec)]
                if not non_empty or len(non_empty) == len(seq):
                    return g
                pref_end = max(non_empty) + 1
                if pref_end >= len(seq):
                    return g
                pref = seq[:pref_end]
                for p in range(1, max(2, pref_end // 2 + 1)):
                    if all(pref[i] == pref[i % p] for i in range(len(pref))):
                        filled = [pref[i % p] for i in range(len(seq))]
                        if _ax == "rows":
                            return tuple(filled)
                        return tuple(tuple(filled[c][r] for c in range(w)) for r in range(h))
                return g

            if all(_prefix_band_complete(x) == y for x, y in train_pairs):
                return _prefix_band_complete

    # U9b: Self-Similar Uniform-Row/Col Stencil Expansion (`N x N` block tiling)
    if all(len(y) == len(x) * len(x) and len(y[0]) == len(x[0]) * len(x[0]) for x, y in train_pairs):
        for stamp_mode in ("uniform_row_or_col_mask", "nonzero_mask"):
            def _self_fractal(g: Grid, _sm: str = stamp_mode) -> Grid:
                h, w = _dims(g)
                b = 0 if 0 not in {v for row in g for v in row} else _bg(g)
                mask = [[False] * w for _ in range(h)]
                if _sm == "uniform_row_or_col_mask":
                    target_c = None
                    for r in range(h):
                        vals = set(g[r])
                        if len(vals) == 1 and g[r][0] != 0:
                            target_c = g[r][0]
                            break
                    if target_c is None:
                        for c in range(w):
                            vals = {g[r][c] for r in range(h)}
                            if len(vals) == 1 and g[0][c] != 0:
                                target_c = g[0][c]
                                break
                    if target_c is None:
                        return g
                    for r in range(h):
                        for c in range(w):
                            mask[r][c] = (g[r][c] == target_c)
                else:
                    for r in range(h):
                        for c in range(w):
                            mask[r][c] = (g[r][c] != b)
                out = [[b] * (w * w) for _ in range(h * h)]
                for br in range(h):
                    for bc in range(w):
                        if mask[br][bc]:
                            for sr in range(h):
                                for sc in range(w):
                                    out[br * h + sr][bc * w + sc] = g[sr][sc]
                return tuple(tuple(row) for row in out)

            if all(_self_fractal(x) == y for x, y in train_pairs):
                return _self_fractal

    # U10. Enclosed-Cavity Interior Fill (fill all 4-enclosed background cavities inside closed walls)
    if same_dims_all:
        y_cols = sorted({v for _, y in train_pairs for row in y for v in row})
        fill_modes: list[tuple[str, int]] = [("border_color", 0)] + [("const", fc) for fc in y_cols[:8]]
        for fmode, fval in fill_modes:
            def _fill_enclosed_cavities(g: Grid, _fm: str = fmode, _fv: int = fval) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                if _fm == "const" and _fv == b:
                    return g
                # Flood exterior background from border
                ext = [[False] * w for _ in range(h)]
                q: list[tuple[int, int]] = []
                for r in range(h):
                    for c in (0, w - 1):
                        if g[r][c] == b and not ext[r][c]:
                            ext[r][c] = True
                            q.append((r, c))
                for c in range(w):
                    for r in (0, h - 1):
                        if g[r][c] == b and not ext[r][c]:
                            ext[r][c] = True
                            q.append((r, c))
                qi = 0
                while qi < len(q):
                    rr, cc = q[qi]
                    qi += 1
                    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nr, nc = rr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not ext[nr][nc] and g[nr][nc] == b:
                            ext[nr][nc] = True
                            q.append((nr, nc))
                out = [list(row) for row in g]
                for r in range(h):
                    for c in range(w):
                        if g[r][c] == b and not ext[r][c]:
                            if _fm == "border_color":
                                nbrs = [
                                    g[r + dr][c + dc]
                                    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                                    if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != b
                                ]
                                if nbrs:
                                    out[r][c] = nbrs[0]
                            else:
                                out[r][c] = _fv
                return tuple(tuple(row) for row in out)

            if all(_fill_enclosed_cavities(x) == y for x, y in train_pairs):
                return _fill_enclosed_cavities

    # U11. Diagonal Ray / Segment Extension (extend 2+ diagonal runs of same color to borders)
    if same_dims_all:
        def _extend_diagonal_runs(g: Grid) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            out = [list(row) for row in g]
            for r in range(h):
                for c in range(w):
                    v = g[r][c]
                    if v == b:
                        continue
                    for dr, dc in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                        pr, pc = r + dr, c + dc
                        if 0 <= pr < h and 0 <= pc < w and g[pr][pc] == v:
                            # Extend both forward and backward along (dr, dc)
                            for sgn in (1, -1):
                                rr, cc = r, c
                                while 0 <= rr < h and 0 <= cc < w:
                                    if out[rr][cc] == b:
                                        out[rr][cc] = v
                                    rr += sgn * dr
                                    cc += sgn * dc
            return tuple(tuple(row) for row in out)

        if all(_extend_diagonal_runs(x) == y for x, y in train_pairs):
            return _extend_diagonal_runs

    # U12. Non-Background Bounding-Box Quadrant Extraction (TL, TR, BL, BR)
    if all(len(y) < len(x) and len(y[0]) < len(x[0]) for x, y in train_pairs):
        for quad in ("TL", "TR", "BL", "BR"):
            def _bbox_quadrant(g: Grid, _q: str = quad) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != b]
                if not pts:
                    return g
                r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
                c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
                sh, sw = r1 - r0 + 1, c1 - c0 + 1
                if sh < 2 or sw < 2 or sh % 2 != 0 or sw % 2 != 0:
                    return g
                qh, qw = sh // 2, sw // 2
                sr = r0 if _q in ("TL", "TR") else r0 + qh
                sc = c0 if _q in ("TL", "BL") else c0 + qw
                return tuple(tuple(g[r][c] for c in range(sc, sc + qw)) for r in range(sr, sr + qh))

            if all(_bbox_quadrant(x) == y for x, y in train_pairs):
                return _bbox_quadrant

    # U13. Foreground-BBox Symmetry Inpainting with Novel Highlight Color (or self-color)
    if same_dims_all:
        added_cols: set[int] = set()
        bad_inpaint = False
        for x, y in train_pairs:
            bx = _bg(x)
            for r in range(len(x)):
                for c in range(len(x[0])):
                    if x[r][c] != y[r][c]:
                        if x[r][c] == bx:
                            added_cols.add(y[r][c])
                        else:
                            bad_inpaint = True
                            break
                if bad_inpaint:
                    break
            if bad_inpaint:
                break
        if not bad_inpaint and added_cols:
            fill_opts: list[Optional[int]] = [next(iter(added_cols))] if len(added_cols) == 1 else [None]

            def _bbox_orbit(dr: int, dc: int, sh: int, sw: int, md: str) -> list[tuple[int, int]]:
                if md == "D4_4" and sh == sw:
                    return [(dr, dc), (dc, sh - 1 - dr), (sh - 1 - dr, sw - 1 - dc), (sw - 1 - dc, dr)]
                if md == "D4_8" and sh == sw:
                    return [
                        (dr, dc), (dr, sw - 1 - dc), (sh - 1 - dr, dc), (sh - 1 - dr, sw - 1 - dc),
                        (dc, dr), (dc, sh - 1 - dr), (sw - 1 - dc, dr), (sw - 1 - dc, sh - 1 - dr),
                    ]
                if md == "HV":
                    return [(dr, dc), (dr, sw - 1 - dc), (sh - 1 - dr, dc), (sh - 1 - dr, sw - 1 - dc)]
                if md == "ROT180":
                    return [(dr, dc), (sh - 1 - dr, sw - 1 - dc)]
                if md == "H":
                    return [(dr, dc), (dr, sw - 1 - dc)]
                if md == "V":
                    return [(dr, dc), (sh - 1 - dr, dc)]
                return [(dr, dc)]

            for sym_md in ("D4_8", "D4_4", "HV", "ROT180", "H", "V"):
                for fcol in fill_opts:
                    for anchor_mode in ("tight", "square_tl", "square_tr", "square_bl", "square_br"):
                        if anchor_mode != "tight" and sym_md not in ("D4_8", "D4_4"):
                            continue

                        def _bbox_highlight_inpaint(g: Grid, _md: str = sym_md, _fc: Optional[int] = fcol, _am: str = anchor_mode) -> Grid:
                            h, w = _dims(g)
                            b = _bg(g)
                            pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != b]
                            if not pts:
                                return g
                            r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
                            c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
                            sh, sw = r1 - r0 + 1, c1 - c0 + 1
                            if _am != "tight":
                                s = max(sh, sw)
                                if sh == sw or s > h or s > w:
                                    return g
                                if _am == "square_tl":
                                    sr, sc = r0, c0
                                elif _am == "square_tr":
                                    sr, sc = r0, max(0, c1 - s + 1)
                                elif _am == "square_bl":
                                    sr, sc = max(0, r1 - s + 1), c0
                                else:
                                    sr, sc = max(0, r1 - s + 1), max(0, c1 - s + 1)
                                if sr + s > h or sc + s > w:
                                    return g
                                r0, c0, sh, sw = sr, sc, s, s
                            out = [list(row) for row in g]
                            for dr in range(sh):
                                for dc in range(sw):
                                    r, c = r0 + dr, c0 + dc
                                    if out[r][c] == b:
                                        vals = [
                                            g[r0 + or_][c0 + oc_]
                                            for or_, oc_ in _bbox_orbit(dr, dc, sh, sw, _md)
                                            if g[r0 + or_][c0 + oc_] != b
                                        ]
                                        if vals:
                                            out[r][c] = _fc if _fc is not None else Counter(vals).most_common(1)[0][0]
                            return tuple(tuple(row) for row in out)

                        if all(_bbox_highlight_inpaint(x) == y for x, y in train_pairs):
                            return _bbox_highlight_inpaint

    # U14. 2-Anchor Periodic Alternating Stripe Extrapolation (Columns or Rows, auto-selected by border/spacing)
    if same_dims_all:
        def _anchor_periodic_stripes(g: Grid) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            pts = [(r, c, g[r][c]) for r in range(h) for c in range(w) if g[r][c] != b]
            if len(pts) != 2:
                return g
            (r1, c1, v1), (r2, c2, v2) = pts[0], pts[1]
            # Decide cols vs rows by which axis has boundary anchor points (r in {0, h-1} -> cols; c in {0, w-1} -> rows)
            on_tb = (r1 in (0, h - 1) or r2 in (0, h - 1)) and c1 != c2
            on_lr = (c1 in (0, w - 1) or c2 in (0, w - 1)) and r1 != r2
            use_cols = on_tb and not on_lr
            if not use_cols and not on_lr:
                use_cols = abs(c2 - c1) >= abs(r2 - r1)
            out = [[b] * w for _ in range(h)]
            if use_cols and c1 != c2:
                pos1, col1, pos2, col2 = (c1, v1, c2, v2) if c1 < c2 else (c2, v2, c1, v1)
                step = pos2 - pos1
                idx = 0
                cur = pos1
                while cur < w:
                    cv = col1 if idx % 2 == 0 else col2
                    for r in range(h):
                        out[r][cur] = cv
                    cur += step
                    idx += 1
                return tuple(tuple(row) for row in out)
            if r1 != r2:
                pos1, col1, pos2, col2 = (r1, v1, r2, v2) if r1 < r2 else (r2, v2, r1, v1)
                step = pos2 - pos1
                idx = 0
                cur = pos1
                while cur < h:
                    cv = col1 if idx % 2 == 0 else col2
                    for c in range(w):
                        out[cur][c] = cv
                    cur += step
                    idx += 1
                return tuple(tuple(row) for row in out)
            return g

        if all(_anchor_periodic_stripes(x) == y for x, y in train_pairs):
            return _anchor_periodic_stripes

    # U15. k x k Grid Tiling + Foreground-Neighbor Halo Overlay (diag / ortho / moore)
    if all(len(y) >= len(x) * 2 and len(y[0]) >= len(x[0]) * 2 and len(y) % len(x) == 0 and len(y[0]) % len(x[0]) == 0 for x, y in train_pairs):
        halo_cands_set: set[int] = set()
        valid_tile = True
        for x, y in train_pairs:
            hx, wx = _dims(x)
            hy, wy = _dims(y)
            bx = _bg(x)
            for r in range(hy):
                for c in range(wy):
                    tv = x[r % hx][c % wx]
                    if tv != bx and y[r][c] != tv:
                        valid_tile = False
                        break
                    if tv == bx and y[r][c] != bx:
                        halo_cands_set.add(y[r][c])
                if not valid_tile:
                    break
            if not valid_tile:
                break
        if valid_tile and len(halo_cands_set) == 1:
            hc = next(iter(halo_cands_set))
            nb_sets = (
                ("diag", ((-1, -1), (-1, 1), (1, -1), (1, 1))),
                ("ortho", ((-1, 0), (1, 0), (0, -1), (0, 1))),
                ("moore", ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))),
            )
            h0, w0 = _dims(train_pairs[0][0])
            hy0, wy0 = _dims(train_pairs[0][1])
            kr0, kc0 = max(1, hy0 // h0), max(1, wy0 // w0)
            for _nb_name, deltas in nb_sets:
                def _tile_plus_halo(g: Grid, _deltas: tuple[tuple[int, int], ...] = deltas, _hc: int = hc, _kr: int = kr0, _kc: int = kc0) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    H, W = h * _kr, w * _kc
                    out = [[g[r % h][c % w] for c in range(W)] for r in range(H)]
                    src = [list(row) for row in out]
                    for r in range(H):
                        for c in range(W):
                            if src[r][c] != b:
                                for dr, dc in _deltas:
                                    nr, nc = r + dr, c + dc
                                    if 0 <= nr < H and 0 <= nc < W and out[nr][nc] == b:
                                        out[nr][nc] = _hc
                    return tuple(tuple(row) for row in out)

                if all(_tile_plus_halo(x) == y for x, y in train_pairs):
                    return _tile_plus_halo

    # U16. 2x2 Block Tiling Cover vs Residual Bar Recolor (monochromatic foreground -> c_sq / c_bar)
    if same_dims_all:
        # Strict foreground-mask preservation check before testing 2x2 cover
        _bg_xy = [(_bg(x), _bg(y)) for x, y in train_pairs]
        mask_preserved = all(
            (x[r][c] == bx) == (y[r][c] == by)
            for (x, y), (bx, by) in zip(train_pairs, _bg_xy)
            for r in range(len(x))
            for c in range(len(x[0]))
        )
        y_nonbg0 = sorted({v for (_, y), (_, by) in zip(train_pairs, _bg_xy) for row in y for v in row if v != by}) if mask_preserved else []
        x_nonbg0 = sorted({v for (x, _), (bx, _) in zip(train_pairs, _bg_xy) for row in x for v in row if v != bx}) if mask_preserved else []
        if mask_preserved and len(x_nonbg0) == 1 and len(y_nonbg0) == 2:
            for c_sq, c_bar in ((y_nonbg0[0], y_nonbg0[1]), (y_nonbg0[1], y_nonbg0[0])):
                def _cover_2x2_vs_bar(g: Grid, _csq: int = c_sq, _cbar: int = c_bar) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    fg = {(r, c) for r in range(h) for c in range(w) if g[r][c] != b}
                    if not fg:
                        return g
                    # Exact greedy/order-independent 2x2 cover: collect non-overlapping 2x2 squares
                    # preferring squares whose corners are isolated from ambiguous overlaps
                    squares = [
                        (r, c) for r in range(h - 1) for c in range(w - 1)
                        if {(r, c), (r + 1, c), (r, c + 1), (r + 1, c + 1)}.issubset(fg)
                    ]
                    best_sq: set[tuple[int, int]] = set()
                    def _bt(idx: int, used: set[tuple[int, int]]) -> None:
                        nonlocal best_sq
                        if len(used) > len(best_sq):
                            best_sq = set(used)
                        if idx >= len(squares) or len(used) + (len(squares) - idx) * 4 <= len(best_sq):
                            return
                        r, c = squares[idx]
                        blk = {(r, c), (r + 1, c), (r, c + 1), (r + 1, c + 1)}
                        if not (blk & used):
                            _bt(idx + 1, used | blk)
                        _bt(idx + 1, used)
                    if len(squares) <= 10:
                        _bt(0, set())
                    else:
                        used_g: set[tuple[int, int]] = set()
                        for r, c in squares:
                            blk = {(r, c), (r + 1, c), (r, c + 1), (r + 1, c + 1)}
                            if not (blk & used_g):
                                used_g |= blk
                        best_sq = used_g
                    out = [list(row) for row in g]
                    for r, c in fg:
                        out[r][c] = _csq if (r, c) in best_sq else _cbar
                    return tuple(tuple(row) for row in out)

                if all(_cover_2x2_vs_bar(x) == y for x, y in train_pairs):
                    return _cover_2x2_vs_bar

    # U17. Uniform-Row / Uniform-Column Monochromatic Highlight Mask
    if same_dims_all and all(len({v for row in y for v in row}) <= 2 for _, y in train_pairs):
        y_cols_u = sorted({v for _, y in train_pairs for row in y for v in row if v != _bg(y)})
        out_bg_u = _bg(train_pairs[0][1])
        for axis in ("rows", "cols"):
            for fc in y_cols_u[:4]:
                def _uniform_line_mask(g: Grid, _ax: str = axis, _fc: int = fc, _ob: int = out_bg_u) -> Grid:
                    h, w = _dims(g)
                    out = [[_ob] * w for _ in range(h)]
                    if _ax == "rows":
                        for r in range(h):
                            if len(set(g[r])) == 1:
                                for c in range(w):
                                    out[r][c] = _fc
                    else:
                        for c in range(w):
                            col = {g[r][c] for r in range(h)}
                            if len(col) == 1:
                                for r in range(h):
                                    out[r][c] = _fc
                    return tuple(tuple(row) for row in out)

                if all(_uniform_line_mask(x) == y for x, y in train_pairs):
                    return _uniform_line_mask

    # Helper: ultra-fast foreground connected components returning [(r, c), ...]
    def _fg_comps(g: Grid, *, conn8: bool = False, same_color: bool = False) -> list[list[tuple[int, int]]]:
        h, w = _dims(g)
        b = _bg(g)
        vis = [[False] * w for _ in range(h)]
        nbrs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if not conn8 else (
            (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)
        )
        res_c: list[list[tuple[int, int]]] = []
        for r in range(h):
            for c in range(w):
                v0 = g[r][c]
                if v0 == b or vis[r][c]:
                    continue
                q = [(r, c)]
                vis[r][c] = True
                i = 0
                while i < len(q):
                    cr, cc = q[i]
                    i += 1
                    for dr, dc in nbrs:
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc]:
                            nv = g[nr][nc]
                            if (nv == v0) if same_color else (nv != b):
                                vis[nr][nc] = True
                                q.append((nr, nc))
                res_c.append(q)
        return res_c

    _bg_only_overwritten = same_dims_all and all(
        x[r][c] == y[r][c] or x[r][c] == bx
        for x, y in train_pairs
        for bx in (_bg(x),)
        for r in range(len(x))
        for c in range(len(x[0]))
    )

    # U18. Minority-Marker-to-Majority-Centroid Orthogonal Ray
    if _bg_only_overwritten:
        def _marker_centroid_ray(g: Grid) -> Grid:
            h, w = _dims(g)
            b = _bg(g)
            out = [list(row) for row in g]
            for cells in _fg_comps(g, conn8=False, same_color=False):
                cols: dict[int, list[tuple[int, int]]] = defaultdict(list)
                for r, c in cells:
                    cols[g[r][c]].append((r, c))
                if len(cols) != 2:
                    continue
                ordered = sorted(cols.items(), key=lambda kv: len(kv[1]))
                (mc, m_pts), (_majc, maj_pts) = ordered[0], ordered[1]
                if len(m_pts) >= len(maj_pts):
                    continue
                mr = sum(p[0] for p in m_pts) / len(m_pts)
                mc_pos = sum(p[1] for p in m_pts) / len(m_pts)
                cr = sum(p[0] for p in maj_pts) / len(maj_pts)
                cc = sum(p[1] for p in maj_pts) / len(maj_pts)
                dr, dc = cr - mr, cc - mc_pos
                if abs(dr) >= abs(dc):
                    ur, uc = (1 if dr > 0 else -1), 0
                else:
                    ur, uc = 0, (1 if dc > 0 else -1)
                for sr, sc in m_pts:
                    rr, cc2 = sr + ur, sc + uc
                    while 0 <= rr < h and 0 <= cc2 < w:
                        if out[rr][cc2] == b:
                            out[rr][cc2] = mc
                        rr += ur
                        cc2 += uc
            return tuple(tuple(row) for row in out)

        if all(_marker_centroid_ray(x) == y for x, y in train_pairs):
            return _marker_centroid_ray

    # U19. Foreground Bounding-Box Crop + Grid Tiling (1x2, 2x1, 2x2, 1x3, 3x1)
    def _crop_bbox(g: Grid) -> Grid:
        h, w = _dims(g)
        b = _bg(g)
        pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != b]
        if not pts:
            return g
        r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
        c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
        return tuple(tuple(g[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))

    _sub0 = _crop_bbox(train_pairs[0][0])
    _sh0, _sw0 = _dims(_sub0)
    _yh0, _yw0 = _dims(train_pairs[0][1])
    for kr, kc in ((1, 2), (2, 1), (2, 2), (1, 3), (3, 1)):
        if _sh0 * kr != _yh0 or _sw0 * kc != _yw0:
            continue
        def _crop_and_tile(g: Grid, _kr: int = kr, _kc: int = kc) -> Grid:
            sub = _crop_bbox(g)
            sh, sw = _dims(sub)
            return tuple(tuple(sub[r % sh][c % sw] for c in range(sw * _kc)) for r in range(sh * _kr))

        if all(_crop_and_tile(x) == y for x, y in train_pairs):
            return _crop_and_tile

    # U20. 1x1 Scalar Topological Property Classifier (strict direct identity only — zero memorization)
    if len(train_pairs) >= 3 and all(_dims(y) == (1, 1) for _, y in train_pairs):
        y_vals = [y[0][0] for _, y in train_pairs]
        if len(set(y_vals)) >= 2:
            def _feat_fg_comps4(g: Grid) -> int:
                return len(_fg_comps(g, conn8=False, same_color=True))
            def _feat_fg_comps8(g: Grid) -> int:
                return len(_fg_comps(g, conn8=True, same_color=True))
            def _feat_bg_pockets(g: Grid) -> int:
                h, w = _dims(g)
                b = _bg(g)
                seen = [[False] * w for _ in range(h)]
                cnt = 0
                for r in range(h):
                    for c in range(w):
                        if g[r][c] == b and not seen[r][c]:
                            cnt += 1
                            q = [(r, c)]
                            seen[r][c] = True
                            while q:
                                cr, cc = q.pop()
                                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                    nr, nc = cr + dr, cc + dc
                                    if 0 <= nr < h and 0 <= nc < w and not seen[nr][nc] and g[nr][nc] == b:
                                        seen[nr][nc] = True
                                        q.append((nr, nc))
                return cnt
            def _feat_has_2x2_pair_connected(g: Grid) -> int:
                b = _bg(g)
                for col in sorted({v for row in g for v in row if v != b}):
                    comps = [c for c in _fg_comps(g, conn8=True, same_color=True) if g[c[0][0]][c[0][1]] == col]
                    if len(comps) == 1 and len(comps[0]) >= 8:
                        return col
                return 0

            for feat_fn in (_feat_bg_pockets, _feat_fg_comps4, _feat_fg_comps8, _feat_has_2x2_pair_connected):
                if all(feat_fn(x) == y[0][0] for x, y in train_pairs):
                    return lambda g, _ff=feat_fn: ((_ff(g),),)

    # U21. 2-Cell Diagonal Pair Perpendicular Endcap Stamping
    if _bg_only_overwritten:
        y_cols21 = sorted({v for _, y in train_pairs for by in (_bg(y),) for row in y for v in row if v != by})
        x_cols21 = sorted({v for x, _ in train_pairs for row in x for v in row if v != _bg(x)})
        stamp_cands = [c for c in y_cols21 if c not in x_cols21][:4]
        for mc in stamp_cands:
            def _diag_pair_endcaps(g: Grid, _mc: int = mc) -> Grid:
                h, w = _dims(g)
                b = _bg(g)
                out = [list(row) for row in g]
                for cells in _fg_comps(g, conn8=True, same_color=True):
                    if len(cells) != 2:
                        continue
                    (r1, c1), (r2, c2) = sorted(cells)
                    dr, dc = r2 - r1, c2 - c1
                    if abs(dr) == 1 and abs(dc) == 1:
                        for er, ec in ((r1 - dr, c1 + 2 * dc), (r2 + dr, c2 - 2 * dc)):
                            if 0 <= er < h and 0 <= ec < w and out[er][ec] == b:
                                out[er][ec] = _mc
                return tuple(tuple(row) for row in out)

            if all(_diag_pair_endcaps(x) == y for x, y in train_pairs):
                return _diag_pair_endcaps

    # U22. Marker-Corner Block Diagonal Extrusion (kxk block with corner indicator color -> extrude each marked corner vector)
    if same_dims_all:
        # Fast pre-check on train_pairs[0][0]: must contain a >=2x2 rectangular 2-color block
        _has_rect22 = False
        for _c22 in _fg_comps(train_pairs[0][0], conn8=False, same_color=False):
            _rs22 = [p[0] for p in _c22]
            _cs22 = [p[1] for p in _c22]
            _bh22, _bw22 = max(_rs22) - min(_rs22) + 1, max(_cs22) - min(_cs22) + 1
            if _bh22 >= 2 and _bw22 >= 2 and len(_c22) == _bh22 * _bw22 and len({train_pairs[0][0][r][c] for r, c in _c22}) == 2:
                _has_rect22 = True
                break
        if _has_rect22:
            _x_cols_sets = [{v for row in x for v in row if v != _bg(x)} for x, _ in train_pairs]
            _shared_x_cols = set.intersection(*_x_cols_sets) if _x_cols_sets else set()
            _marker_cands22 = [None] + sorted(_shared_x_cols)
            for _forced_mc in _marker_cands22:
                def _corner_block_extrude(g: Grid, _fmc: int | None = _forced_mc) -> Grid:
                    h, w = _dims(g)
                    b = _bg(g)
                    out = [list(row) for row in g]
                    for cells in _fg_comps(g, conn8=False, same_color=False):
                        rs = [p[0] for p in cells]
                        cs = [p[1] for p in cells]
                        r0, r1 = min(rs), max(rs)
                        c0, c1 = min(cs), max(cs)
                        bh, bw = r1 - r0 + 1, c1 - c0 + 1
                        if bh < 2 or bw < 2 or len(cells) != bh * bw:
                            continue
                        cnt: dict[int, list[tuple[int, int]]] = defaultdict(list)
                        for r, c in cells:
                            cnt[g[r][c]].append((r, c))
                        if len(cnt) != 2:
                            continue
                        if _fmc is not None and _fmc in cnt:
                            mc = _fmc
                            ac = next(k for k in cnt if k != mc)
                            mpts = cnt[mc]
                        else:
                            ordered = sorted(cnt.items(), key=lambda kv: len(kv[1]))
                            (mc, mpts), (ac, _apts) = ordered[0], ordered[1]
                            if len(mpts) >= len(_apts):
                                continue
                        if not all(mr in (r0, r1) and mcol in (c0, c1) for mr, mcol in mpts):
                            continue
                        for r in range(r0, r1 + 1):
                            for c in range(c0, c1 + 1):
                                out[r][c] = ac
                        for mr, mcol in mpts:
                            dr = -1 if mr == r0 else 1
                            dc = -1 if mcol == c0 else 1
                            step = 1
                            while True:
                                placed = False
                                for r in range(r0 + step * dr, r1 + 1 + step * dr):
                                    for c in range(c0 + step * dc, c1 + 1 + step * dc):
                                        if 0 <= r < h and 0 <= c < w:
                                            placed = True
                                            if out[r][c] == b:
                                                out[r][c] = ac
                                if not placed:
                                    break
                                step += 1
                    return tuple(tuple(row) for row in out)

                if all(_corner_block_extrude(x) == y for x, y in train_pairs):
                    return _corner_block_extrude

    return None


# ---------------------------------------------------------------------------
# 14. Cell-Tree Local Neighborhood & Enclosure Rule Learner (MDL-guarded)
# ---------------------------------------------------------------------------

def induce_cell_tree_local_rules(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce compact local neighborhood/enclosure cellular automata rules via MDL."""
    if not train_pairs or not all(_dims(x) == _dims(y) for x, y in train_pairs):
        return None
    # Skip tasks where >70% of cells change (unlikely purely local cell rule) or 0 cells change
    total_cells = sum(len(x) * len(x[0]) for x, _ in train_pairs)
    changed_cells = sum(
        1 for x, y in train_pairs for rx, ry in zip(x, y) for vx, vy in zip(rx, ry) if vx != vy
    )
    if changed_cells == 0 or total_cells == 0 or changed_cells > 0.65 * total_cells:
        return None

    def _enclosed_mask(g: Grid, bg: int) -> set[tuple[int, int]]:
        h, w = _dims(g)
        open_bg: set[tuple[int, int]] = set()
        q: deque[tuple[int, int]] = deque()
        for r in range(h):
            for c in (0, w - 1):
                if g[r][c] == bg and (r, c) not in open_bg:
                    open_bg.add((r, c))
                    q.append((r, c))
        for c in range(w):
            for r in (0, h - 1):
                if g[r][c] == bg and (r, c) not in open_bg:
                    open_bg.add((r, c))
                    q.append((r, c))
        while q:
            cr, cc = q.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < h and 0 <= nc < w and (nr, nc) not in open_bg and g[nr][nc] == bg:
                    open_bg.add((nr, nc))
                    q.append((nr, nc))
        return {(r, c) for r in range(h) for c in range(w) if g[r][c] == bg and (r, c) not in open_bg}

    def _extract_cell_features(g: Grid, bg: int, enc: set[tuple[int, int]]) -> list[list[tuple[Any, ...]]]:
        h, w = _dims(g)
        row_nb = [sum(1 for v in row if v != bg) for row in g]
        col_nb = [sum(1 for r in range(h) if g[r][c] != bg) for c in range(w)]
        feats: list[list[tuple[Any, ...]]] = []
        for r in range(h):
            frow: list[tuple[Any, ...]] = []
            for c in range(w):
                v = g[r][c]
                n4 = [g[r + dr][c + dc] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w]
                n8 = [
                    g[r + dr][c + dc]
                    for dr in (-1, 0, 1)
                    for dc in (-1, 0, 1)
                    if (dr or dc) and 0 <= r + dr < h and 0 <= c + dc < w
                ]
                nb4_cnt = sum(1 for x in n4 if x != bg)
                nb8_cnt = sum(1 for x in n8 if x != bg)
                same4 = sum(1 for x in n4 if x == v)
                dom4 = max((x for x in n4 if x != bg), key=lambda x: n4.count(x), default=bg)
                is_enc = (r, c) in enc
                cross_fg = (row_nb[r] >= 2 and col_nb[c] >= 2)
                frow.append((v == bg, v, nb4_cnt, nb8_cnt, same4, dom4, is_enc, cross_fg))
            feats.append(frow)
        return feats

    # Try minimal 1- and 2-feature deterministic maps over the discrete cell feature tuple
    feat_subsets: list[tuple[int, ...]] = [
        (0, 6),          # (is_bg, is_enclosed)
        (1, 2),          # (color, nb4_cnt)
        (1, 3),          # (color, nb8_cnt)
        (1, 4),          # (color, same4_cnt)
        (0, 2, 5),       # (is_bg, nb4_cnt, dominant_nbr_color)
        (0, 6, 5),       # (is_bg, is_enclosed, dominant_nbr_color)
        (1, 2, 7),       # (color, nb4_cnt, cross_fg)
        (0, 3, 6),       # (is_bg, nb8_cnt, is_enclosed)
    ]

    pair_feats = []
    for x, y in train_pairs:
        bg = _bg(x)
        enc = _enclosed_mask(x, bg)
        pair_feats.append((x, y, bg, _extract_cell_features(x, bg, enc)))

    for cols in feat_subsets:
        mapping: dict[tuple[Any, ...], int] = {}
        consistent = True
        changed_keys: set[tuple[Any, ...]] = set()
        for x, y, _bg_c, fgrid in pair_feats:
            for r in range(len(x)):
                for c in range(len(x[0])):
                    key = tuple(fgrid[r][c][idx] for idx in cols)
                    tgt = y[r][c]
                    prev = mapping.get(key)
                    if prev is None:
                        mapping[key] = tgt
                    elif prev != tgt:
                        consistent = False
                        break
                    if x[r][c] != tgt:
                        changed_keys.add(key)
                if not consistent:
                    break
            if not consistent:
                break
        if consistent and 1 <= len(changed_keys) <= 6:
            # Verify rule reproduces all train pairs identically (fallback = keep input cell)
            def _apply_cell_tree(g: Grid, _cols: tuple[int, ...] = cols, _mp: dict[tuple[Any, ...], int] = dict(mapping)) -> Grid:
                bg_l = _bg(g)
                enc_l = _enclosed_mask(g, bg_l)
                fg_l = _extract_cell_features(g, bg_l, enc_l)
                return tuple(
                    tuple(_mp.get(tuple(fg_l[r][c][idx] for idx in _cols), g[r][c]) for c in range(len(g[0])))
                    for r in range(len(g))
                )

            if all(_apply_cell_tree(x) == y for x, y in train_pairs):
                return _apply_cell_tree
    return None


# ---------------------------------------------------------------------------
# 15. Sub-Panel Split & Boolean/Priority Overlay Shrink Synthesizer
# ---------------------------------------------------------------------------

def induce_panel_boolean_overlay(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Detect divider-line or equal-ratio k-panel splits and synthesize exact boolean/priority overlay."""
    if not train_pairs:
        return None
    if not all(len(y) <= len(x) and len(y[0]) <= len(x[0]) and (len(y) < len(x) or len(y[0]) < len(x[0])) for x, y in train_pairs):
        return None

    def _split_panels(g: Grid, th: int, tw: int) -> Optional[list[Grid]]:
        h, w = _dims(g)
        if th <= 0 or tw <= 0:
            return None
        # Case 1: Vertical split into panels of shape (th, tw) with optional 1-col divider
        if h == th and w >= 2 * tw:
            for step in (tw, tw + 1):
                if (w - tw) % step == 0:
                    k = (w - tw) // step + 1
                    return [tuple(row[i * step : i * step + tw] for row in g) for i in range(k)]
        # Case 2: Horizontal split into panels of shape (th, tw) with optional 1-row divider
        if w == tw and h >= 2 * th:
            for step in (th, th + 1):
                if (h - th) % step == 0:
                    k = (h - th) // step + 1
                    return [g[i * step : i * step + th] for i in range(k)]
        return None

    # Check if every train pair splits cleanly into >=2 subpanels matching output dimensions
    first_panels = _split_panels(train_pairs[0][0], len(train_pairs[0][1]), len(train_pairs[0][1][0]))
    if not first_panels or len(first_panels) < 2:
        return None

    # Infer candidate fill color when boolean mode produces a uniform constant color
    out_fg = Counter(v for _, y in train_pairs for r in y for v in r if v != _bg(y))
    const_cands = [c for c, _ in out_fg.most_common(3)] or [1]

    for mode in ("OR_FIRST", "OR_LAST", "AND_FIRST", "XOR_CONST", "AND_CONST", "NOR_CONST"):
        c_list = const_cands if mode.endswith("_CONST") else [0]
        for fc in c_list:
            def _overlay(g: Grid, _mode: str = mode, _fc: int = fc) -> Grid:
                h, w = _dims(g)
                # Detect divider line or half split dynamically
                bg = _bg(g)
                div_cols = [c for c in range(w) if len({g[r][c] for r in range(h)}) == 1 and g[0][c] != bg]
                div_rows = [r for r in range(h) if len(set(g[r])) == 1 and g[r][0] != bg]
                panels: list[Grid] = []
                if len(div_cols) == 1 and 0 < div_cols[0] < w - 1:
                    dc = div_cols[0]
                    if dc == w - dc - 1:
                        panels = [tuple(r[:dc] for r in g), tuple(r[dc + 1 :] for r in g)]
                elif len(div_rows) == 1 and 0 < div_rows[0] < h - 1:
                    dr = div_rows[0]
                    if dr == h - dr - 1:
                        panels = [g[:dr], g[dr + 1 :]]
                elif w % 2 == 0 and h % 2 != 0:
                    panels = [tuple(r[: w // 2] for r in g), tuple(r[w // 2 :] for r in g)]
                elif h % 2 == 0 and w % 2 != 0:
                    panels = [g[: h // 2], g[h // 2 :]]
                elif w >= 2 * h and w % h == 0:
                    k = w // h
                    panels = [tuple(r[i * h : (i + 1) * h] for r in g) for i in range(k)]
                elif w % 2 == 0:
                    panels = [tuple(r[: w // 2] for r in g), tuple(r[w // 2 :] for r in g)]
                elif h % 2 == 0:
                    panels = [g[: h // 2], g[h // 2 :]]
                if len(panels) < 2:
                    return g
                ph, pw = _dims(panels[0])
                out: list[tuple[int, ...]] = []
                for r in range(ph):
                    row_out: list[int] = []
                    for c in range(pw):
                        vals = [p[r][c] for p in panels]
                        non_bg = [v for v in vals if v != bg]
                        if _mode == "OR_FIRST":
                            row_out.append(non_bg[0] if non_bg else bg)
                        elif _mode == "OR_LAST":
                            row_out.append(non_bg[-1] if non_bg else bg)
                        elif _mode == "AND_FIRST":
                            row_out.append(vals[0] if len(non_bg) == len(vals) else bg)
                        elif _mode == "XOR_CONST":
                            row_out.append(_fc if len(non_bg) == 1 else bg)
                        elif _mode == "AND_CONST":
                            row_out.append(_fc if len(non_bg) == len(vals) else bg)
                        elif _mode == "NOR_CONST":
                            row_out.append(_fc if len(non_bg) == 0 else bg)
                        else:
                            row_out.append(bg)
                    out.append(tuple(row_out))
                return tuple(out)

            if all(_overlay(x) == y for x, y in train_pairs):
                return _overlay
    return None


# ---------------------------------------------------------------------------
# 16. Object-to-Anchor Docking & Ray-Bounce Reflection
# ---------------------------------------------------------------------------

def induce_object_docking_and_ray_bounce(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Slide small foreground objects to dock against stationary anchors or trace 90-deg ray reflections."""
    if not train_pairs or not all(_dims(x) == _dims(y) for x, y in train_pairs):
        return None

    def _comp_cells(g: Grid, bg: int) -> list[list[tuple[int, int]]]:
        h, w = _dims(g)
        vis = [[False] * w for _ in range(h)]
        comps: list[list[tuple[int, int]]] = []
        for r in range(h):
            for c in range(w):
                if g[r][c] == bg or vis[r][c]:
                    continue
                v0 = g[r][c]
                vis[r][c] = True
                q = [(r, c)]
                qi = 0
                while qi < len(q):
                    cr, cc = q[qi]
                    qi += 1
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] == v0:
                            vis[nr][nc] = True
                            q.append((nr, nc))
                comps.append(q)
        return comps

    # Mode A: Slide non-anchor objects toward stationary anchor color along cardinal axis
    shared_fg = set.intersection(*[{v for row in x for v in row if v != _bg(x)} for x, _ in train_pairs])
    for anchor_c in sorted(shared_fg):
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            def _dock(g: Grid, _ac: int = anchor_c, _dr: int = dr, _dc: int = dc) -> Grid:
                h, w = _dims(g)
                bg = _bg(g)
                out = [[bg] * w for _ in range(h)]
                movers: list[list[tuple[int, int, int]]] = []
                for cells in _comp_cells(g, bg):
                    col = g[cells[0][0]][cells[0][1]]
                    if col == _ac:
                        for r, c in cells:
                            out[r][c] = col
                    else:
                        movers.append([(r, c, col) for r, c in cells])
                movers.sort(key=lambda pts: -sum(r * _dr + c * _dc for r, c, _ in pts))
                for m in movers:
                    sr, sc = 0, 0
                    while True:
                        nr_pts = [(r + sr + _dr, c + sc + _dc) for r, c, _ in m]
                        if all(0 <= nr < h and 0 <= nc < w and out[nr][nc] == bg for nr, nc in nr_pts):
                            sr += _dr
                            sc += _dc
                        else:
                            break
                    for r, c, col in m:
                        out[r + sr][c + sc] = col
                return tuple(tuple(row) for row in out)

            if all(_dock(x) == y for x, y in train_pairs):
                return _dock

    # Mode B: Re-anchor non-anchor objects onto nearest/matching anchor via bounding-box docking
    for anchor_c in sorted(shared_fg):
        for align_mode in ("touch_nearest_cardinal", "move_to_anchor_center"):
            def _dock_anchor(g: Grid, _ac: int = anchor_c, _am: str = align_mode) -> Grid:
                h, w = _dims(g)
                bg = _bg(g)
                out = [[bg] * w for _ in range(h)]
                anchors: list[list[tuple[int, int]]] = []
                movers: list[list[tuple[int, int, int]]] = []
                for cells in _comp_cells(g, bg):
                    col = g[cells[0][0]][cells[0][1]]
                    if col == _ac:
                        anchors.append(cells)
                        for r, c in cells:
                            out[r][c] = col
                    else:
                        movers.append([(r, c, col) for r, c in cells])
                if not anchors:
                    return g
                ar0 = min(r for a in anchors for r, _ in a)
                ar1 = max(r for a in anchors for r, _ in a)
                ac0 = min(c for a in anchors for _, c in a)
                ac1 = max(c for a in anchors for _, c in a)
                for m in movers:
                    mr0 = min(r for r, _, _ in m)
                    mr1 = max(r for r, _, _ in m)
                    mc0 = min(c for _, c, _ in m)
                    mc1 = max(c for _, c, _ in m)
                    # Determine shortest cardinal shift to dock flush against anchor bbox
                    cands_sh = [
                        (ar0 - 1 - mr1, 0),
                        (ar1 + 1 - mr0, 0),
                        (0, ac0 - 1 - mc1),
                        (0, ac1 + 1 - mc0),
                    ]
                    best_sh = min(cands_sh, key=lambda sc_t: abs(sc_t[0]) + abs(sc_t[1]))
                    sr, sc = best_sh if _am == "touch_nearest_cardinal" else (
                        ((ar0 + ar1) // 2) - ((mr0 + mr1) // 2),
                        ((ac0 + ac1) // 2) - ((mc0 + mc1) // 2),
                    )
                    for r, c, col in m:
                        nr, nc = r + sr, c + sc
                        if 0 <= nr < h and 0 <= nc < w and out[nr][nc] == bg:
                            out[nr][nc] = col
                return tuple(tuple(row) for row in out)

            if all(_dock_anchor(x) == y for x, y in train_pairs):
                return _dock_anchor

    # Mode C: Volume-preserving hydrostatic liquid pour into concave basins
    for liq_c in sorted(shared_fg):
        def _hydro_pour(g: Grid, _lc: int = liq_c) -> Grid:
            h, w = _dims(g)
            bg = _bg(g)
            vol = sum(1 for r in range(h) for c in range(w) if g[r][c] == _lc)
            if vol == 0:
                return g
            # Clear liquid cells, keep solid walls
            out = [[bg if g[r][c] == _lc else g[r][c] for c in range(w)] for r in range(h)]
            # Find enclosed basin cells row-by-row from bottom up (cells bounded left and right by solid walls)
            basin_cells: list[tuple[int, int]] = []
            for r in range(h - 1, -1, -1):
                walls = [c for c in range(w) if out[r][c] != bg]
                if len(walls) >= 2:
                    # Any contiguous bg run strictly between two walls on row r (and supported below)
                    for c in range(walls[0] + 1, walls[-1]):
                        if out[r][c] == bg:
                            has_l = any(out[r][lc] != bg for lc in range(c))
                            has_r = any(out[r][rc] != bg for rc in range(c + 1, w))
                            supported = (r == h - 1) or (out[r + 1][c] != bg) or ((r + 1, c) in basin_cells)
                            if has_l and has_r and supported:
                                basin_cells.append((r, c))
            if not basin_cells:
                return g
            # Fill basins bottom-to-top up to conserved volume `vol`, placing overflow directly above filled basins
            placed = 0
            for r, c in basin_cells:
                if placed >= vol:
                    break
                out[r][c] = _lc
                placed += 1
            # Remaining liquid settles on top of solid/filled liquid cells in original liquid columns
            if placed < vol:
                liq_cols = sorted({c for r in range(h) for c in range(w) if g[r][c] == _lc})
                for r in range(h - 1, -1, -1):
                    for c in liq_cols:
                        if placed >= vol:
                            break
                        if out[r][c] == bg and (r == h - 1 or out[r + 1][c] != bg):
                            out[r][c] = _lc
                            placed += 1
                    if placed >= vol:
                        break
            return tuple(tuple(row) for row in out)

        if all(_hydro_pour(x) == y for x, y in train_pairs):
            return _hydro_pour

    # Mode D: 3-cell L-triomino diagonal ray emitter & specular reflection off obstacles/reflectors
    def _l_triomino_ray(g: Grid) -> Grid:
        h, w = _dims(g)
        bg = _bg(g)
        out = [list(row) for row in g]
        comps = _comp_cells(g, bg)
        emitters = []
        for cells in comps:
            if len(cells) == 3:
                rs = [r for r, _ in cells]
                cs = [c for _, c in cells]
                r0, r1, c0, c1 = min(rs), max(rs), min(cs), max(cs)
                if r1 - r0 == 1 and c1 - c0 == 1:
                    missing = {(r, c) for r in (r0, r1) for c in (c0, c1)} - set(cells)
                    if len(missing) == 1:
                        mr, mc = next(iter(missing))
                        # Corner opposite missing cell points toward missing cell: dr = +1 if mr==r1 else -1
                        dr = 1 if mr == r1 else -1
                        dc = 1 if mc == c1 else -1
                        col = g[cells[0][0]][cells[0][1]]
                        emitters.append((mr, mc, dr, dc, col))
        if not emitters:
            return g
        for sr, sc, dr, dc, col in emitters:
            r, c = sr, sc
            for _ in range(h * w):
                if not (0 <= r < h and 0 <= c < w):
                    break
                if g[r][c] == bg:
                    out[r][c] = col
                elif g[r][c] != col:
                    # Specular reflection off single-cell reflector: bounce perpendicular back
                    r -= dr
                    c -= dc
                    # Flip whichever axis hits obstacle next
                    if 0 <= r + dr < h and g[r + dr][c] != bg:
                        dr = -dr
                    else:
                        dc = -dc
                r += dr
                c += dc
        return tuple(tuple(row) for row in out)

    if all(_l_triomino_ray(x) == y for x, y in train_pairs):
        return _l_triomino_ray

    return None


from canonical.swe_kernel.arc_fairly_symbolic_v1 import (
    induce_bidirectional_arc_program,
    induce_hypergraph_relational_rules,
    induce_object_conditional_and_band_generator,
)


def induce_relational_arc_program(train_pairs: Sequence[tuple[Grid, Grid]]) -> Optional[tuple[str, Callable[[Grid], Grid]]]:
    """Run all compositional relational/MDL/ray/subpanel/cell-tree ARC synthesizers."""
    for name, fn in (
        ("MDL_SYMMETRY_LATTICE", induce_mdl_symmetry_and_lattice),
        ("HYPERGRAPH_RELATIONAL", induce_hypergraph_relational_rules),
        ("SUBPANEL_OR_COLOR_CROP", induce_subpanel_and_crop_rules),
        ("PANEL_BOOLEAN_OVERLAY", induce_panel_boolean_overlay),
        ("CELL_TREE_LOCAL_RULE", induce_cell_tree_local_rules),
        ("OBJECT_CONDITIONAL_BAND", induce_object_conditional_and_band_generator),
        ("BIDIRECTIONAL_OBJECT_COMPOSE", induce_bidirectional_arc_program),
        ("OBJECT_DOCKING_RAY", induce_object_docking_and_ray_bounce),
        ("COLOR_SORT_OR_HISTOGRAM", induce_color_sort_or_histogram),
        ("KRONECKER_OR_D4_TILING", induce_kronecker_and_tiling_rules),
        ("BLOCK_DOWNSAMPLE_OR_INPAINT", induce_block_downsample_and_symmetry_inpaint),
        ("OBJECT_CAVITY_OR_MARKER", induce_object_relational_and_cavity_rules),
        ("OBJECT_SLIDE_AND_STRIPES", induce_object_slide_and_stripes),
        ("MOTIF_STENCIL_STAMP", induce_motif_stencil_stamp),
        ("GEOMETRIC_AND_ALIGNMENT", induce_geometric_and_alignment_rules),
        ("UNIVERSAL_FRONTIER_RELATIONAL", induce_universal_frontier_relational),
        ("FAIRLY_SYMBOLIC_AND_PERIODIC", induce_fairly_symbolic_and_periodic),
        ("RAY_CONNECT_OR_HALO", induce_ray_and_line_rules),
        ("RAY_VISIBILITY_PARITY_CA", induce_ray_visibility_and_parity_ca),
    ):
        res = fn(train_pairs)
        if res is not None:
            return (name, res)
    return None
