"""Organ 1 + Organ 3 + Organ 5: Zero-LLM Multi-Scale Gestalt/Object ARC Solver
with Bidirectional Algebraic DSL + E-Stitch Continual Abstraction Learning.

Zero LLM calls. Zero neural weights. Zero task-specific hardcoding. Every operator
is a universal geometric, topological, physical, lattice, or relational primitive:
  - Dihedral symmetry group D4 & symmetry completion
  - Multi-scale connected components (4/8-conn), bounding boxes, negative-space holes
  - Divider-line sub-panel decomposition + Boolean/overlay panel algebra (AND/OR/XOR/NOR/DIFF)
  - Kronecker / upscale / downscale / periodic-lattice tiling & masked-patch repair
  - Gravity, same-color orthogonal ray connection, hollow/fill cavities, outline, denoise
  - Exact color bijection induction & local 3x3 cellular-automaton rule induction
  - Depth-1 & Depth-2 bidirectional composition + MDL-ranked E-Stitch macro library
"""

from __future__ import annotations

import functools
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "brain.arc_gestalt_estitch_organ.v1"

Grid = tuple[tuple[int, ...], ...]


def to_grid(raw: Sequence[Sequence[int]]) -> Grid:
    return tuple(tuple(int(v) for v in row) for row in raw)


def grid_dims(g: Grid) -> tuple[int, int]:
    return (len(g), len(g[0]) if g else 0)


@functools.lru_cache(maxsize=4096)
def bg_color_of(g: Grid) -> int:
    flat = [v for row in g for v in row]
    if not flat:
        return 0
    cnt = Counter(flat)
    top_count = cnt.most_common(1)[0][1]
    if 0 in cnt and cnt[0] >= top_count * 0.5:
        return 0
    return cnt.most_common(1)[0][0]


# ---------------------------------------------------------------------------
# 1. Organ 1: Multi-Scale Visual Gestalt & Topology Perceptor
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GridObject:
    cells: tuple[tuple[int, int], ...]
    color: int  # -1 if multicolor object
    bbox: tuple[int, int, int, int]  # (r0, c0, r1, c1) inclusive
    subgrid: Grid
    area: int
    n_holes: int
    n_colors: int

    @property
    def top(self) -> int:
        return self.bbox[0]

    @property
    def left(self) -> int:
        return self.bbox[1]

    @property
    def bottom(self) -> int:
        return self.bbox[2]

    @property
    def right(self) -> int:
        return self.bbox[3]

    @property
    def height(self) -> int:
        return self.bbox[2] - self.bbox[0] + 1

    @property
    def width(self) -> int:
        return self.bbox[3] - self.bbox[1] + 1


@functools.lru_cache(maxsize=4096)
def _extract_objects_cached(g: Grid, bg: int | None, conn8: bool, same_color: bool) -> tuple[GridObject, ...]:
    h, w = grid_dims(g)
    if h == 0 or w == 0:
        return ()
    b = bg_color_of(g) if bg is None else bg
    visited = [[False] * w for _ in range(h)]
    nbrs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if not conn8 else (
        (-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)
    )
    objs: list[GridObject] = []
    for r in range(h):
        for c in range(w):
            if visited[r][c] or g[r][c] == b:
                continue
            target_c = g[r][c]
            q: deque[tuple[int, int]] = deque([(r, c)])
            visited[r][c] = True
            cells: list[tuple[int, int]] = []
            colors: set[int] = set()
            r0 = r1 = r
            c0 = c1 = c
            while q:
                cr, cc = q.popleft()
                cells.append((cr, cc))
                colors.add(g[cr][cc])
                if cr < r0: r0 = cr
                if cr > r1: r1 = cr
                if cc < c0: c0 = cc
                if cc > c1: c1 = cc
                for dr, dc in nbrs:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < h and 0 <= nc < w and not visited[nr][nc]:
                        v = g[nr][nc]
                        if v != b and (not same_color or v == target_c):
                            visited[nr][nc] = True
                            q.append((nr, nc))
            cell_set = set(cells)
            sh, sw = r1 - r0 + 1, c1 - c0 + 1
            sub = tuple(
                tuple(g[r0 + dr][c0 + dc] if (r0 + dr, c0 + dc) in cell_set else b for dc in range(sw))
                for dr in range(sh)
            )
            holes = count_enclosed_holes(sub, b) if (sh >= 3 and sw >= 3 and len(cells) >= 4) else 0
            objs.append(GridObject(
                cells=tuple(cells),
                color=target_c if len(colors) == 1 else -1,
                bbox=(r0, c0, r1, c1),
                subgrid=sub,
                area=len(cells),
                n_holes=holes,
                n_colors=len(colors),
            ))
    return tuple(objs)


def extract_objects(g: Grid, *, bg: int | None = None, conn8: bool = False, same_color: bool = True) -> list[GridObject]:
    """Segment connected components with bounding boxes, color counts, and enclosed-hole counts."""
    return list(_extract_objects_cached(g, bg, conn8, same_color))


def enclosed_cavity_cells(g: Grid, bg: int) -> set[tuple[int, int]]:
    """Return all `bg`-colored cells that CANNOT reach the outer grid border (negative-space holes)."""
    h, w = grid_dims(g)
    if h <= 2 or w <= 2:
        return set()
    ext = [[False] * w for _ in range(h)]
    q: deque[tuple[int, int]] = deque()
    for r in range(h):
        for c in (0, w - 1):
            if g[r][c] == bg and not ext[r][c]:
                ext[r][c] = True
                q.append((r, c))
    for c in range(w):
        for r in (0, h - 1):
            if g[r][c] == bg and not ext[r][c]:
                ext[r][c] = True
                q.append((r, c))
    while q:
        cr, cc = q.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = cr + dr, cc + dc
            if 0 <= nr < h and 0 <= nc < w and not ext[nr][nc] and g[nr][nc] == bg:
                ext[nr][nc] = True
                q.append((nr, nc))
    return {(r, c) for r in range(h) for c in range(w) if g[r][c] == bg and not ext[r][c]}


def count_enclosed_holes(g: Grid, bg: int) -> int:
    cav = enclosed_cavity_cells(g, bg)
    if not cav:
        return 0
    seen: set[tuple[int, int]] = set()
    cnt = 0
    for cell in cav:
        if cell in seen:
            continue
        cnt += 1
        q = deque([cell])
        seen.add(cell)
        while q:
            r, c = q.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nb = (r + dr, c + dc)
                if nb in cav and nb not in seen:
                    seen.add(nb)
                    q.append(nb)
    return cnt


@functools.lru_cache(maxsize=4096)
def _detect_divider_panels_cached(g: Grid) -> tuple[int | None, tuple[tuple[Grid, ...], ...]]:
    h, w = grid_dims(g)
    if h < 3 and w < 3:
        return (None, ())
    bg = bg_color_of(g)
    cand_colors = sorted({v for row in g for v in row}, key=lambda c: (c == bg, c))
    for div_c in cand_colors:
        div_rows = [r for r in range(h) if all(g[r][c] == div_c for c in range(w))]
        div_cols = [c for c in range(w) if all(g[r][c] == div_c for r in range(h))]
        if not div_rows and not div_cols:
            continue
        r_spans: list[tuple[int, int]] = []
        start = 0
        for r in div_rows + [h]:
            if r > start:
                r_spans.append((start, r))
            start = r + 1
        c_spans: list[tuple[int, int]] = []
        start = 0
        for c in div_cols + [w]:
            if c > start:
                c_spans.append((start, c))
            start = c + 1
        if len(r_spans) * len(c_spans) >= 2:
            ph0, pw0 = r_spans[0][1] - r_spans[0][0], c_spans[0][1] - c_spans[0][0]
            if ph0 >= 1 and pw0 >= 1 and all((r1 - r0) == ph0 for r0, r1 in r_spans) and all((c1 - c0) == pw0 for c0, c1 in c_spans):
                panels = tuple(
                    tuple(
                        tuple(tuple(g[r][c0:c1]) for r in range(r0, r1))
                        for c0, c1 in c_spans
                    )
                    for r0, r1 in r_spans
                )
                return (div_c, panels)
    return (None, ())


def detect_divider_panels(g: Grid) -> tuple[int | None, list[list[Grid]]]:
    """Detect uniform full-row / full-column divider lines splitting grid into an R x C panel matrix."""
    div_c, p_tup = _detect_divider_panels_cached(g)
    return (div_c, [list(row) for row in p_tup])


# ---------------------------------------------------------------------------
# 2. Organ 3: Universal Algebraic Grid Operators (Zero Task Hardcoding)
# ---------------------------------------------------------------------------

def op_identity(g: Grid) -> Grid: return g
def op_rot90(g: Grid) -> Grid: return tuple(tuple(g[len(g) - 1 - r][c] for r in range(len(g))) for c in range(len(g[0])))
def op_rot180(g: Grid) -> Grid: return tuple(tuple(reversed(row)) for row in reversed(g))
def op_rot270(g: Grid) -> Grid: return tuple(tuple(g[r][len(g[0]) - 1 - c] for r in range(len(g))) for c in range(len(g[0])))
def op_flip_h(g: Grid) -> Grid: return tuple(tuple(reversed(row)) for row in g)
def op_flip_v(g: Grid) -> Grid: return tuple(reversed(g))
def op_transpose(g: Grid) -> Grid: return tuple(tuple(g[r][c] for r in range(len(g))) for c in range(len(g[0])))
def op_anti_transpose(g: Grid) -> Grid: return op_rot90(op_flip_h(g))


def op_crop_nonbg(g: Grid) -> Grid:
    b = bg_color_of(g)
    pts = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v != b]
    if not pts:
        return g
    r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
    c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
    return tuple(tuple(g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))


def op_crop_largest_obj(g: Grid) -> Grid:
    objs = extract_objects(g, same_color=True)
    if not objs:
        return g
    return max(objs, key=lambda o: o.area).subgrid


def op_crop_smallest_obj(g: Grid) -> Grid:
    objs = extract_objects(g, same_color=True)
    if not objs:
        return g
    return min(objs, key=lambda o: o.area).subgrid


def op_crop_most_colorful_obj(g: Grid) -> Grid:
    objs = extract_objects(g, conn8=True, same_color=False)
    if not objs:
        return g
    return max(objs, key=lambda o: (o.n_colors, o.area)).subgrid


def op_crop_unique_color_obj(g: Grid) -> Grid:
    b = bg_color_of(g)
    objs = extract_objects(g, same_color=True)
    if not objs:
        return g
    cc = Counter(o.color for o in objs)
    uniq = [o for o in objs if cc[o.color] == 1]
    if len(uniq) == 1:
        return uniq[0].subgrid
    # Else rarest color overall
    pix = Counter(v for row in g for v in row if v != b)
    if not pix:
        return g
    rc = min(pix.items(), key=lambda kv: kv[1])[0]
    pts = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if v == rc]
    r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
    c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
    return tuple(tuple(g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))


def op_crop_most_holes_obj(g: Grid) -> Grid:
    objs = extract_objects(g, same_color=True)
    if not objs:
        return g
    return max(objs, key=lambda o: (o.n_holes, o.area)).subgrid


def op_gravity(g: Grid, direction: str) -> Grid:
    h, w = grid_dims(g)
    b = bg_color_of(g)
    out = [[b] * w for _ in range(h)]
    if direction == "S":
        for c in range(w):
            col = [g[r][c] for r in range(h) if g[r][c] != b]
            for i, v in enumerate(reversed(col)):
                out[h - 1 - i][c] = v
    elif direction == "N":
        for c in range(w):
            col = [g[r][c] for r in range(h) if g[r][c] != b]
            for i, v in enumerate(col):
                out[i][c] = v
    elif direction == "E":
        for r in range(h):
            row = [v for v in g[r] if v != b]
            for i, v in enumerate(reversed(row)):
                out[r][w - 1 - i] = v
    elif direction == "W":
        for r in range(h):
            row = [v for v in g[r] if v != b]
            for i, v in enumerate(row):
                out[r][i] = v
    return tuple(tuple(row) for row in out)


def op_ray_connect_same_color(g: Grid) -> Grid:
    """Connect collinear same-color non-bg pixels horizontally and vertically."""
    h, w = grid_dims(g)
    b = bg_color_of(g)
    out = [list(row) for row in g]
    for r in range(h):
        by_c: dict[int, list[int]] = defaultdict(list)
        for c in range(w):
            if g[r][c] != b:
                by_c[g[r][c]].append(c)
        for col, cs in by_c.items():
            if len(cs) >= 2:
                for c in range(cs[0], cs[-1] + 1):
                    if out[r][c] == b:
                        out[r][c] = col
    for c in range(w):
        by_r: dict[int, list[int]] = defaultdict(list)
        for r in range(h):
            if g[r][c] != b:
                by_r[g[r][c]].append(r)
        for col, rs in by_r.items():
            if len(rs) >= 2:
                for r in range(rs[0], rs[-1] + 1):
                    if out[r][c] == b:
                        out[r][c] = col
    return tuple(tuple(row) for row in out)


def op_fill_holes(g: Grid, fill_color: int | None = None) -> Grid:
    b = bg_color_of(g)
    cav = enclosed_cavity_cells(g, b)
    if not cav:
        return g
    out = [list(row) for row in g]
    h, w = grid_dims(g)
    for r, c in cav:
        if fill_color is not None:
            out[r][c] = fill_color
        else:
            # Fill with surrounding non-bg boundary color
            nbs = [g[r + dr][c + dc] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != b]
            if nbs:
                out[r][c] = Counter(nbs).most_common(1)[0][0]
    return tuple(tuple(row) for row in out)


def op_complete_symmetry(g: Grid, mode: str) -> Grid:
    """Repair masked/missing cells (bg OR minority mask color) via global H/V/rot180/transpose symmetry."""
    h, w = grid_dims(g)
    b = bg_color_of(g)
    out = [list(row) for row in g]
    for r in range(h):
        for c in range(w):
            if out[r][c] != b:
                continue
            mirrors: list[tuple[int, int]] = []
            if "H" in mode:
                mirrors.append((r, w - 1 - c))
            if "V" in mode:
                mirrors.append((h - 1 - r, c))
            if mode == "HV":
                mirrors.append((h - 1 - r, w - 1 - c))
            if mode == "ROT180":
                mirrors.append((h - 1 - r, w - 1 - c))
            if mode == "DIAG" and h == w:
                mirrors.append((c, r))
            vals = [g[mr][mc] for mr, mc in mirrors if g[mr][mc] != b]
            if vals:
                out[r][c] = Counter(vals).most_common(1)[0][0]
    return tuple(tuple(row) for row in out)


def op_complete_periodic_tile(g: Grid) -> Grid:
    """Detect dominant 2D periodic lattice (pr, pc) and reconstruct occluded/bg cells."""
    h, w = grid_dims(g)
    if h < 4 or w < 4:
        return g
    b = bg_color_of(g)
    best_p = (h, w)
    best_score = -1.0
    for pr in range(1, min(h, 10)):
        for pc in range(1, min(w, 10)):
            if pr == h and pc == w:
                continue
            agree = total = 0
            for r in range(h):
                for c in range(w):
                    v1 = g[r][c]
                    if v1 == b:
                        continue
                    r2, c2 = r + pr, c + pc
                    if r2 < h and g[r2][c] != b:
                        total += 1
                        agree += int(g[r2][c] == v1)
                    if c2 < w and g[r][c2] != b:
                        total += 1
                        agree += int(g[r][c2] == v1)
            if total >= 6:
                sc = agree / total
                if sc > best_score and sc >= 0.85:
                    best_score = sc
                    best_p = (pr, pc)
    if best_score < 0.85:
        return g
    pr, pc = best_p
    buckets: dict[tuple[int, int], Counter[int]] = defaultdict(Counter)
    for r in range(h):
        for c in range(w):
            if g[r][c] != b:
                buckets[(r % pr, c % pc)][g[r][c]] += 1
    out = [list(row) for row in g]
    for r in range(h):
        for c in range(w):
            if out[r][c] == b and buckets[(r % pr, c % pc)]:
                out[r][c] = buckets[(r % pr, c % pc)].most_common(1)[0][0]
    return tuple(tuple(row) for row in out)


def op_denoise_isolated(g: Grid) -> Grid:
    """Remove 1-pixel isolated noise specks whose 4-neighbors are all background."""
    h, w = grid_dims(g)
    b = bg_color_of(g)
    out = [list(row) for row in g]
    for r in range(h):
        for c in range(w):
            if g[r][c] != b:
                nbs = [g[r + dr][c + dc] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w]
                if nbs and all(v == b for v in nbs):
                    out[r][c] = b
    return tuple(tuple(row) for row in out)


def op_upscale(g: Grid, kr: int, kc: int) -> Grid:
    return tuple(
        tuple(g[r // kr][c // kc] for c in range(len(g[0]) * kc))
        for r in range(len(g) * kr)
    )


def op_downscale_stride(g: Grid, kr: int, kc: int) -> Grid:
    h, w = grid_dims(g)
    if h % kr != 0 or w % kc != 0:
        return g
    return tuple(tuple(g[r * kr][c * kc] for c in range(w // kc)) for r in range(h // kr))


def op_downscale_mode(g: Grid, kr: int, kc: int) -> Grid:
    h, w = grid_dims(g)
    if h % kr != 0 or w % kc != 0:
        return g
    out = []
    for br in range(h // kr):
        row = []
        for bc in range(w // kc):
            vals = [g[br * kr + dr][bc * kc + dc] for dr in range(kr) for dc in range(kc)]
            row.append(Counter(vals).most_common(1)[0][0])
        out.append(tuple(row))
    return tuple(out)


def op_tile_repeat(g: Grid, nr: int, nc: int) -> Grid:
    h, w = grid_dims(g)
    return tuple(tuple(g[r % h][c % w] for c in range(w * nc)) for r in range(h * nr))


def op_kronecker_self(g: Grid) -> Grid:
    h, w = grid_dims(g)
    b = bg_color_of(g)
    if h * h > 30 or w * w > 30:
        return g
    out = [[b] * (w * w) for _ in range(h * h)]
    for br in range(h):
        for bc in range(w):
            if g[br][bc] != b:
                for dr in range(h):
                    for dc in range(w):
                        out[br * h + dr][bc * w + dc] = g[dr][dc]
    return tuple(tuple(row) for row in out)


def op_kronecker_self_recolor(g: Grid) -> Grid:
    h, w = grid_dims(g)
    b = bg_color_of(g)
    if h * h > 30 or w * w > 30:
        return g
    out = [[b] * (w * w) for _ in range(h * h)]
    for br in range(h):
        for bc in range(w):
            c_big = g[br][bc]
            if c_big != b:
                for dr in range(h):
                    for dc in range(w):
                        if g[dr][dc] != b:
                            out[br * h + dr][bc * w + dc] = c_big
    return tuple(tuple(row) for row in out)


def op_kronecker_self_inverted(g: Grid) -> Grid:
    h, w = grid_dims(g)
    b = bg_color_of(g)
    if h * h > 30 or w * w > 30:
        return g
    out = [[b] * (w * w) for _ in range(h * h)]
    for br in range(h):
        for bc in range(w):
            if g[br][bc] == b:
                for dr in range(h):
                    for dc in range(w):
                        out[br * h + dr][bc * w + dc] = g[dr][dc]
    return tuple(tuple(row) for row in out)


def op_mirror_concat_h(g: Grid) -> Grid:
    return tuple(row + tuple(reversed(row)) for row in g)


def op_mirror_concat_v(g: Grid) -> Grid:
    return g + tuple(reversed(g))


def op_mirror_concat_4way(g: Grid) -> Grid:
    top = op_mirror_concat_h(g)
    return top + tuple(reversed(top))


def op_crop_unique_shape_obj(g: Grid) -> Grid:
    objs = extract_objects(g, conn8=True, same_color=False)
    if len(objs) < 2:
        return g
    b = bg_color_of(g)
    sigs = [tuple(tuple(int(v != b) for v in row) for row in o.subgrid) for o in objs]
    cnt = Counter(sigs)
    uniq = [o for o, s in zip(objs, sigs) if cnt[s] == 1]
    return uniq[0].subgrid if len(uniq) == 1 else g


def op_crop_enclosed_interior(g: Grid) -> Grid:
    b = bg_color_of(g)
    cav = enclosed_cavity_cells(g, b)
    if not cav:
        return g
    r0, r1 = min(p[0] for p in cav), max(p[0] for p in cav)
    c0, c1 = min(p[1] for p in cav), max(p[1] for p in cav)
    return tuple(tuple(g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))


def op_hollow_objects(g: Grid) -> Grid:
    h, w = grid_dims(g)
    b = bg_color_of(g)
    out = [list(row) for row in g]
    for r in range(1, h - 1):
        for c in range(1, w - 1):
            v = g[r][c]
            if v != b and all(g[r + dr][c + dc] == v for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                out[r][c] = b
    return tuple(tuple(row) for row in out)


def op_outline_objects(g: Grid) -> Grid:
    h, w = grid_dims(g)
    b = bg_color_of(g)
    out = [list(row) for row in g]
    for r in range(h):
        for c in range(w):
            if g[r][c] == b:
                adj = [g[r + dr][c + dc] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != b]
                if adj:
                    out[r][c] = Counter(adj).most_common(1)[0][0]
    return tuple(tuple(row) for row in out)


def op_ray_connect_diagonal(g: Grid) -> Grid:
    """Connect any two same-color pixels aligned on a 45-degree diagonal."""
    h, w = grid_dims(g)
    b = bg_color_of(g)
    out = [list(row) for row in g]
    by_col: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for r in range(h):
        for c in range(w):
            if g[r][c] != b:
                by_col[g[r][c]].append((r, c))
    for col, pts in by_col.items():
        if len(pts) > 20:
            continue
        for i in range(len(pts)):
            r1, c1 = pts[i]
            for j in range(i + 1, len(pts)):
                r2, c2 = pts[j]
                dr, dc = r2 - r1, c2 - c1
                if abs(dr) == abs(dc) and abs(dr) >= 2:
                    sr = 1 if dr > 0 else -1
                    sc = 1 if dc > 0 else -1
                    # Draw only if intermediate cells are empty
                    if all(g[r1 + k * sr][c1 + k * sc] == b for k in range(1, abs(dr))):
                        for k in range(1, abs(dr)):
                            out[r1 + k * sr][c1 + k * sc] = col
    return tuple(tuple(row) for row in out)


def _reduce_panels(flat_p: list[Grid], b: int, mode: str) -> Grid:
    ph, pw = grid_dims(flat_p[0])
    if mode == "UNIQUE":
        cnt = Counter(flat_p)
        uniq = [p for p in flat_p if cnt[p] == 1]
        return uniq[0] if len(uniq) == 1 else flat_p[0]
    if mode == "MAJORITY":
        return tuple(
            tuple(Counter(p[r][c] for p in flat_p).most_common(1)[0][0] for c in range(pw))
            for r in range(ph)
        )
    if mode == "MINORITY":
        return tuple(
            tuple(Counter(p[r][c] for p in flat_p).most_common()[-1][0] for c in range(pw))
            for r in range(ph)
        )
    out = [[b] * pw for _ in range(ph)]
    for r in range(ph):
        for c in range(pw):
            vals = [p[r][c] for p in flat_p]
            non_b = [v for v in vals if v != b]
            if mode == "AND":
                if len(non_b) == len(vals):
                    out[r][c] = non_b[0]
            elif mode == "OR":
                if non_b:
                    out[r][c] = non_b[0]
            elif mode == "XOR":
                if len(non_b) == 1:
                    out[r][c] = non_b[0]
            elif mode == "NOR":
                if len(non_b) == 0:
                    out[r][c] = 1
            elif mode == "DIFF_AB" and len(vals) == 2:
                if vals[0] != b and vals[1] == b:
                    out[r][c] = vals[0]
            elif mode == "DIFF_BA" and len(vals) == 2:
                if vals[1] != b and vals[0] == b:
                    out[r][c] = vals[1]
            elif mode == "OVERLAY":
                out[r][c] = non_b[-1] if non_b else b
            elif mode == "OVERLAY_REV":
                out[r][c] = non_b[0] if non_b else b
    return tuple(tuple(row) for row in out)


def op_panel_algebra(g: Grid, mode: str) -> Grid:
    """Divider-panel Boolean / Overlay / Unique-Panel algebraic reduction."""
    div_c, panels = detect_divider_panels(g)
    if not panels:
        return g
    flat_p = [p for row in panels for p in row]
    if len(flat_p) < 2:
        return g
    return _reduce_panels(flat_p, bg_color_of(g), mode)


def op_equal_split_panel(g: Grid, split: str, mode: str) -> Grid:
    """Split grid into equal halves/thirds WITHOUT divider lines and reduce algebraically."""
    h, w = grid_dims(g)
    panels: list[Grid] = []
    if split == "V2" and h % 2 == 0 and h >= 2:
        m = h // 2
        panels = [g[:m], g[m:]]
    elif split == "H2" and w % 2 == 0 and w >= 2:
        m = w // 2
        panels = [tuple(row[:m] for row in g), tuple(row[m:] for row in g)]
    elif split == "V3" and h % 3 == 0 and h >= 3:
        m = h // 3
        panels = [g[:m], g[m : 2 * m], g[2 * m :]]
    elif split == "H3" and w % 3 == 0 and w >= 3:
        m = w // 3
        panels = [tuple(row[:m] for row in g), tuple(row[m : 2 * m] for row in g), tuple(row[2 * m :] for row in g)]
    elif split == "Q2x2" and h % 2 == 0 and w % 2 == 0 and h >= 2 and w >= 2:
        mh, mw = h // 2, w // 2
        panels = [
            tuple(row[:mw] for row in g[:mh]),
            tuple(row[mw:] for row in g[:mh]),
            tuple(row[:mw] for row in g[mh:]),
            tuple(row[mw:] for row in g[mh:]),
        ]
    else:
        return g
    return _reduce_panels(panels, bg_color_of(g), mode)


# ---------------------------------------------------------------------------
# 3B. Universal Object-Graph Relational Synthesizers (Zero Hardcoding)
# ---------------------------------------------------------------------------


def _object_norm_shape(obj: GridObject, bg: int) -> tuple[tuple[int, ...], ...]:
    return tuple(tuple(1 if v != bg else 0 for v in row) for row in obj.subgrid)


def _object_features(g: Grid, objs: list[GridObject], bg: int) -> list[dict[str, Any]]:
    h, w = grid_dims(g)
    areas = [o.area for o in objs]
    max_a = max(areas) if areas else 0
    min_a = min(areas) if areas else 0
    shape_cnt = Counter(_object_norm_shape(o, bg) for o in objs)
    color_cnt = Counter(o.color for o in objs)
    uniq_areas = sorted(set(areas))
    feats: list[dict[str, Any]] = []
    for o in objs:
        r0, c0, r1, c1 = o.bbox
        bh, bw = r1 - r0 + 1, c1 - c0 + 1
        sh = _object_norm_shape(o, bg)
        feats.append({
            "area": o.area,
            "is_largest": o.area == max_a,
            "is_smallest": o.area == min_a,
            "is_square": bh == bw and o.area == bh * bw,
            "is_rect": o.area == bh * bw,
            "has_hole": o.n_holes > 0,
            "n_holes": o.n_holes,
            "touches_border": r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1,
            "is_unique_shape": shape_cnt[sh] == 1,
            "is_unique_color": color_cnt[o.color] == 1,
            "color": o.color,
            "area_rank": uniq_areas.index(o.area) if o.area in uniq_areas else 0,
            "is_1px": o.area == 1,
            "shape_sig": sh,
            "bbox_dims": (bh, bw),
        })
    return feats


def induce_object_property_recolor(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce exact per-object conditional recoloring / filtering rule `prop(obj) -> new_color`."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    prop_keys = (
        "is_largest", "is_smallest", "has_hole", "n_holes", "is_square", "is_rect",
        "touches_border", "is_unique_shape", "is_unique_color", "is_1px", "area", "area_rank",
        "bbox_dims", "color",
    )
    for conn8 in (False, True):
        for same_color in (True, False):
            # First verify every object maps to a uniform output color & background stays background
            pair_obs: list[tuple[list[GridObject], list[dict[str, Any]], list[int]]] = []
            valid_seg = True
            for x, y in train_pairs:
                bg = bg_color_of(x)
                objs = extract_objects(x, bg=bg, conn8=conn8, same_color=same_color)
                if not objs:
                    valid_seg = False
                    break
                covered = {pt for o in objs for pt in o.cells}
                # Check background didn't change
                h, w = grid_dims(x)
                if any(y[r][c] != x[r][c] for r in range(h) for c in range(w) if (r, c) not in covered):
                    valid_seg = False
                    break
                target_cols: list[int] = []
                for o in objs:
                    ys = {y[r][c] for r, c in o.cells}
                    if len(ys) != 1:
                        valid_seg = False
                        break
                    target_cols.append(next(iter(ys)))
                if not valid_seg:
                    break
                pair_obs.append((objs, _object_features(x, objs, bg), target_cols))
            if not valid_seg:
                continue

            # Try single-property rules `p(obj) -> target_color` (and `"keep"` = preserve obj.color!)
            for pk in prop_keys:
                # Try both direct target color and relative mode (KEEP vs DELETE vs CONST)
                for keep_mode in (True, False):
                    rule: dict[Any, Any] = {}
                    ok = True
                    for objs, feats, tcols in pair_obs:
                        for o, f, tc in zip(objs, feats, tcols):
                            key = f[pk]
                            act = ("KEEP", None) if (keep_mode and o.color != -1 and tc == o.color) else ("SET", tc)
                            if key in rule and rule[key] != act:
                                ok = False
                                break
                            rule[key] = act
                        if not ok:
                            break
                    if ok and 1 <= len(rule) <= 12:
                        # Verify non-trivial (at least one object changed!) and LOO check for multi-key rules
                        changed = any(
                            tc != o.color for objs, _, tcols in pair_obs for o, tc in zip(objs, tcols)
                        )
                        if not changed:
                            continue
                        if len(rule) > 3 and len(train_pairs) >= 2:
                            # LOO check: every key in held-out must be seen in other pairs
                            loo_ok = True
                            for hi in range(len(pair_obs)):
                                seen_k = {f[pk] for j, (_, fs, _) in enumerate(pair_obs) if j != hi for f in fs}
                                if not all(f[pk] in seen_k for f in pair_obs[hi][1]):
                                    loo_ok = False
                                    break
                            if not loo_ok:
                                continue

                        cap_c8, cap_sc, cap_pk, cap_rule = conn8, same_color, pk, dict(rule)

                        def _apply_obj_rule(
                            g: Grid,
                            _c8: bool = cap_c8,
                            _sc: bool = cap_sc,
                            _pk: str = cap_pk,
                            _r: dict[Any, Any] = cap_rule,
                        ) -> Grid:
                            b = bg_color_of(g)
                            objs_g = extract_objects(g, bg=b, conn8=_c8, same_color=_sc)
                            feats_g = _object_features(g, objs_g, b)
                            out = [list(row) for row in g]
                            for o, f in zip(objs_g, feats_g):
                                act = _r.get(f[_pk])
                                if act is not None and act[0] == "SET":
                                    nc = act[1]
                                    for r, c in o.cells:
                                        out[r][c] = nc
                            return tuple(tuple(row) for row in out)

                        if all(_apply_obj_rule(x) == y for x, y in train_pairs):
                            return _apply_obj_rule
    return None


def induce_occlusion_inpaint(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal occluded-patch denoising / restoration over periodic OR symmetric backgrounds.

    Handles BOTH full repaired grid (`SAME_SHAPE`) AND cropped restored patch (`SHRINK`).
    """
    same_shape = all(grid_dims(x) == grid_dims(y) for x, y in train_pairs)
    shrink_shape = all(grid_dims(y)[0] <= grid_dims(x)[0] and grid_dims(y)[1] <= grid_dims(x)[1] for x, y in train_pairs)
    if not (same_shape or shrink_shape):
        return None

    def _find_solid_mask(g: Grid, mask_c: int | None) -> tuple[int, tuple[int, int, int, int]] | None:
        h, w = grid_dims(g)
        cands = [mask_c] if mask_c is not None else sorted({v for row in g for v in row})
        best: tuple[int, tuple[int, int, int, int]] | None = None
        for mc in cands:
            pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == mc]
            if len(pts) < 4 or len(pts) >= h * w * 0.65:
                continue
            r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
            c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
            # Solid filled rectangle of color mc (exact match)
            if len(pts) == (r1 - r0 + 1) * (c1 - c0 + 1):
                if best is None or len(pts) > (best[1][2] - best[1][0] + 1) * (best[1][3] - best[1][1] + 1):
                    best = (mc, (r0, c0, r1, c1))
        return best

    def _restore_grid(g: Grid, mc: int, bbox: tuple[int, int, int, int], method: str) -> Grid | None:
        h, w = grid_dims(g)
        r0, c0, r1, c1 = bbox
        out = [list(row) for row in g]
        if method == "PERIODIC":
            best_p: tuple[int, int, dict[tuple[int, int], int]] | None = None
            for pr in range(1, min(h, 12) + 1):
                for pc in range(1, min(w, 12) + 1):
                    if pr == h and pc == w:
                        continue
                    tile: dict[tuple[int, int], int] = {}
                    ok = True
                    for r in range(h):
                        for c in range(w):
                            if r0 <= r <= r1 and c0 <= c <= c1:
                                continue
                            k = (r % pr, c % pc)
                            v = g[r][c]
                            if k in tile and tile[k] != v:
                                ok = False
                                break
                            tile[k] = v
                        if not ok:
                            break
                    if ok and all((r % pr, c % pc) in tile for r in range(r0, r1 + 1) for c in range(c0, c1 + 1)):
                        best_p = (pr, pc, tile)
                        break
                if best_p is not None:
                    break
            if best_p is None:
                return None
            pr, pc, tile = best_p
            for r in range(r0, r1 + 1):
                for c in range(c0, c1 + 1):
                    out[r][c] = tile[(r % pr, c % pc)]
            return tuple(tuple(row) for row in out)

        # Symmetry restoration (H, V, HV, ROT180, DIAG)
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                mirrors: list[tuple[int, int]] = []
                if method in ("H", "HV"):
                    mirrors.append((r, w - 1 - c))
                if method in ("V", "HV"):
                    mirrors.append((h - 1 - r, c))
                if method in ("ROT180", "HV"):
                    mirrors.append((h - 1 - r, w - 1 - c))
                if method == "DIAG" and h == w:
                    mirrors.append((c, r))
                if method == "ANTI_DIAG" and h == w:
                    mirrors.append((w - 1 - c, h - 1 - r))
                filled = False
                for mr, mc_i in mirrors:
                    if not (r0 <= mr <= r1 and c0 <= mc_i <= c1):
                        out[r][c] = g[mr][mc_i]
                        filled = True
                        break
                if not filled:
                    return None
        return tuple(tuple(row) for row in out)

    # Infer candidate mask color consistent across all training inputs
    common_colors = set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs])
    mask_cands: list[int | None] = [None] + sorted(common_colors)
    for mc_cand in mask_cands:
        for method in ("PERIODIC", "HV", "H", "V", "ROT180", "DIAG", "ANTI_DIAG"):
            for crop_only in (False, True):
                if crop_only and same_shape:
                    continue
                if not crop_only and not same_shape:
                    continue
                ok_all = True
                for x, y in train_pairs:
                    found = _find_solid_mask(x, mc_cand)
                    if found is None:
                        ok_all = False
                        break
                    mc, bbox = found
                    r0, c0, r1, c1 = bbox
                    if crop_only and grid_dims(y) != (r1 - r0 + 1, c1 - c0 + 1):
                        ok_all = False
                        break
                    rest = _restore_grid(x, mc, bbox, method)
                    if rest is None:
                        ok_all = False
                        break
                    pred = tuple(tuple(rest[r][c0 : c1 + 1]) for r in range(r0, r1 + 1)) if crop_only else rest
                    if pred != y:
                        ok_all = False
                        break
                if ok_all:
                    cap_mc, cap_meth, cap_crop = mc_cand, method, crop_only

                    def _apply_inpaint(
                        g: Grid,
                        _mc: int | None = cap_mc,
                        _m: str = cap_meth,
                        _cr: bool = cap_crop,
                    ) -> Grid:
                        f = _find_solid_mask(g, _mc)
                        if f is None:
                            return g
                        mc_v, bb = f
                        rest_g = _restore_grid(g, mc_v, bb, _m)
                        if rest_g is None:
                            return g
                        if _cr:
                            r0, c0, r1, c1 = bb
                            return tuple(tuple(rest_g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))
                        return rest_g

                    return _apply_inpaint
    return None


def induce_marker_transfer_and_stamp(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal marker-to-object color transfer & cavity-marker fill & template stamping."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    # Mode A: Recolor each object's enclosed cavity using the single marker pixel inside it (or recolor object to touching 1px marker)
    for mode in ("CAVITY_MARKER", "TOUCHING_1PX_RECOLOR", "TOUCHING_1PX_RECOLOR_ERASE"):
        def _run_m(g: Grid, _mode: str = mode) -> Grid:
            h, w = grid_dims(g)
            b = bg_color_of(g)
            out = [list(row) for row in g]
            if _mode == "CAVITY_MARKER":
                # Identify hollow frames (color with largest bbox enclosing interior) and fill interior with interior non-bg color
                objs = extract_objects(g, bg=b, conn8=False, same_color=True)
                for o in objs:
                    if o.area < 8:
                        continue
                    r0, c0, r1, c1 = o.bbox
                    sub = tuple(tuple(g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))
                    # Replace non-frame pixels temporarily with bg to detect enclosed interior
                    mask_sub = tuple(tuple(o.color if v == o.color else b for v in row) for row in sub)
                    cav = enclosed_cavity_cells(mask_sub, b)
                    if not cav:
                        continue
                    markers = [g[r0 + dr][c0 + dc] for dr, dc in cav if g[r0 + dr][c0 + dc] not in (b, o.color)]
                    if len(set(markers)) == 1:
                        mc = markers[0]
                        for dr, dc in cav:
                            out[r0 + dr][c0 + dc] = mc
                return tuple(tuple(row) for row in out)

            # Touching 1px marker transfers its color to adjacent multi-cell object
            objs = extract_objects(g, bg=b, conn8=False, same_color=True)
            singles = [o for o in objs if o.area == 1]
            multis = [o for o in objs if o.area >= 2]
            for mo in multis:
                mset = set(mo.cells)
                touch_cols: list[tuple[int, tuple[int, int]]] = []
                for so in singles:
                    sr, sc = so.cells[0]
                    if any((sr + dr, sc + dc) in mset for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))):
                        touch_cols.append((so.color, (sr, sc)))
                if len({c for c, _ in touch_cols}) == 1:
                    nc = touch_cols[0][0]
                    for r, c in mo.cells:
                        out[r][c] = nc
                    if _mode == "TOUCHING_1PX_RECOLOR_ERASE":
                        for _, (sr, sc) in touch_cols:
                            out[sr][sc] = b
            return tuple(tuple(row) for row in out)

        if all(_run_m(x) == y for x, y in train_pairs):
            return _run_m

    # Mode B: Template-at-Marker Stamping (unique multicolor motif stamped at every 1px marker)
    for recolor_to_marker in (False, True):
        for erase_template in (False, True):
            def _stamp(g: Grid, _rc: bool = recolor_to_marker, _et: bool = erase_template) -> Grid:
                h, w = grid_dims(g)
                b = bg_color_of(g)
                objs = extract_objects(g, bg=b, conn8=True, same_color=False)
                multis = [o for o in objs if o.area >= 2]
                singles = [o for o in objs if o.area == 1]
                if len(multis) != 1 or not singles:
                    return g
                tpl = multis[0]
                r0, c0, r1, c1 = tpl.bbox
                cr, cc = (r0 + r1) // 2, (c0 + c1) // 2
                # Find anchor pixel inside template matching marker color if unique
                m_colors = {s.color for s in singles}
                anchor_pts = [(r, c) for r, c in tpl.cells if g[r][c] in m_colors]
                if len(anchor_pts) == 1:
                    cr, cc = anchor_pts[0]
                out = [list(row) for row in g]
                if _et:
                    for r, c in tpl.cells:
                        out[r][c] = b
                for s in singles:
                    sr, sc = s.cells[0]
                    for tr, tc in tpl.cells:
                        nr, nc = sr + (tr - cr), sc + (tc - cc)
                        if 0 <= nr < h and 0 <= nc < w:
                            out[nr][nc] = s.color if _rc else g[tr][tc]
                return tuple(tuple(row) for row in out)

            if all(_stamp(x) == y for x, y in train_pairs):
                return _stamp
    return None


def induce_object_slide_physics(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal gravity/attraction slide of movable objects until collision with static walls."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    common_colors = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    if len(common_colors) < 3:
        return None
    dirs = {"N": (-1, 0), "S": (1, 0), "W": (0, -1), "E": (0, 1)}
    for wall_c in common_colors:
        for dname, (dr, dc) in dirs.items():
            def _slide(g: Grid, _wc: int = wall_c, _dr: int = dr, _dc: int = dc) -> Grid:
                h, w = grid_dims(g)
                b = bg_color_of(g)
                if _wc == b:
                    return g
                out = [list(row) for row in g]
                # Slide every non-bg, non-wall pixel until hitting wall/occupied/border
                r_ord = range(h) if _dr <= 0 else range(h - 1, -1, -1)
                c_ord = range(w) if _dc <= 0 else range(w - 1, -1, -1)
                for r in r_ord:
                    for c in c_ord:
                        v = out[r][c]
                        if v == b or v == _wc:
                            continue
                        cr, cc = r, c
                        while True:
                            nr, nc = cr + _dr, cc + _dc
                            if 0 <= nr < h and 0 <= nc < w and out[nr][nc] == b:
                                out[nr][nc] = v
                                out[cr][cc] = b
                                cr, cc = nr, nc
                            else:
                                break
                return tuple(tuple(row) for row in out)

            if all(_slide(x) == y for x, y in train_pairs):
                return _slide
    return None


def induce_generalized_pixel_rule(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Global row/col/cavity context pixel rule learner with strict Leave-One-Out verification."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    def _ctx_feat(g: Grid, r: int, c: int, mode: int, row_sets: list[frozenset[int]], col_sets: list[frozenset[int]], cav: set[tuple[int, int]]) -> tuple[Any, ...]:
        h, w = grid_dims(g)
        v = g[r][c]
        if mode == 0:
            # Cross-line / row-col color presence intersection!
            return (v, tuple(sorted(row_sets[r])), tuple(sorted(col_sets[c])))
        if mode == 1:
            # Shared non-bg colors present in BOTH this row and this column!
            b = bg_color_of(g)
            both = tuple(sorted((row_sets[r] & col_sets[c]) - {b}))
            return (v, both)
        # Mode 2: local non-bg neighbor count + enclosed cavity
        b = bg_color_of(g)
        n4 = sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != b)
        n8 = sum(1 for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr or dc) and 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != b)
        return (v, n4, n8, int((r, c) in cav))

    def _prep(g: Grid, mode: int):
        h, w = grid_dims(g)
        rs = [frozenset(g[r]) for r in range(h)]
        cs = [frozenset(g[r][c] for r in range(h)) for c in range(w)]
        cav = enclosed_cavity_cells(g, bg_color_of(g)) if mode == 2 else set()
        return rs, cs, cav

    for mode in (1, 2, 0):
        table: dict[tuple[Any, ...], int] = {}
        ok = True
        prepped = [(_prep(x, mode), x, y) for x, y in train_pairs]
        for (rs, cs, cav), x, y in prepped:
            h, w = grid_dims(x)
            for r in range(h):
                for c in range(w):
                    k = _ctx_feat(x, r, c, mode, rs, cs, cav)
                    if k in table and table[k] != y[r][c]:
                        ok = False
                        break
                    table[k] = y[r][c]
                if not ok:
                    break
            if not ok:
                break
        if ok and len(table) <= 64:
            if len(train_pairs) >= 2:
                loo_hits = 0
                for hi in range(len(prepped)):
                    sub_t: dict[tuple[Any, ...], int] = {}
                    for j, ((rs, cs, cav), x, y) in enumerate(prepped):
                        if j == hi:
                            continue
                        for r in range(len(x)):
                            for c in range(len(x[0])):
                                sub_t[_ctx_feat(x, r, c, mode, rs, cs, cav)] = y[r][c]
                    (rs, cs, cav), hx, hy = prepped[hi]
                    if all(sub_t.get(_ctx_feat(hx, r, c, mode, rs, cs, cav), hx[r][c]) == hy[r][c] for r in range(len(hx)) for c in range(len(hx[0]))):
                        loo_hits += 1
                if loo_hits < len(train_pairs):
                    continue
            cap_m, cap_tb = mode, dict(table)

            def _apply_ctx(g: Grid, _m: int = cap_m, _tb: dict[tuple[Any, ...], int] = cap_tb) -> Grid:
                rs, cs, cav = _prep(g, _m)
                h, w = grid_dims(g)
                return tuple(
                    tuple(_tb.get(_ctx_feat(g, r, c, _m, rs, cs, cav), g[r][c]) for c in range(w))
                    for r in range(h)
                )

            return _apply_ctx
    return None


# ---------------------------------------------------------------------------
# 3. Color Map Induction & Exact Local 3x3 Cellular-Automaton Inducer
# ---------------------------------------------------------------------------


def op_lattice_collapse(g: Grid, mode: str = "NONBG") -> Grid:
    """Detect uniform divider lattice splitting grid into R x C tiles and collapse each tile to 1 pixel."""
    div_c, panels = detect_divider_panels(g)
    if not panels:
        return g
    b = bg_color_of(g)
    out: list[tuple[int, ...]] = []
    for prow in panels:
        orow: list[int] = []
        for p in prow:
            vals = [v for r in p for v in r]
            non_b = [v for v in vals if v != b]
            if mode == "NONBG":
                orow.append(Counter(non_b).most_common(1)[0][0] if non_b else b)
            elif mode == "HAS_NONBG":
                orow.append(1 if non_b else 0)
            elif mode == "MODE":
                orow.append(Counter(vals).most_common(1)[0][0])
            elif mode == "COUNT":
                orow.append(min(9, len(non_b)))
            else:
                orow.append(b)
        out.append(tuple(orow))
    return tuple(out)


def op_fill_bbox_of_objects(g: Grid) -> Grid:
    """Fill the tight bounding box of every same-color connected component with its color."""
    b = bg_color_of(g)
    out = [list(row) for row in g]
    for o in extract_objects(g, bg=b, conn8=True, same_color=True):
        if o.area >= 2:
            r0, c0, r1, c1 = o.bbox
            for r in range(r0, r1 + 1):
                for c in range(c0, c1 + 1):
                    if out[r][c] == b:
                        out[r][c] = o.color
    return tuple(tuple(row) for row in out)


def op_extend_aligned_rays_to_wall(g: Grid) -> Grid:
    """Extend any horizontal/vertical 2-pixel pointer/segment forward until hitting a non-bg wall or border."""
    h, w = grid_dims(g)
    b = bg_color_of(g)
    out = [list(row) for row in g]
    for o in extract_objects(g, bg=b, conn8=False, same_color=True):
        r0, c0, r1, c1 = o.bbox
        bh, bw = r1 - r0 + 1, c1 - c0 + 1
        if bh == 1 and bw >= 2 and o.area == bw:
            # Horizontal bar: extend left & right until obstacle
            for dc in (-1, 1):
                c = (c0 - 1) if dc < 0 else (c1 + 1)
                while 0 <= c < w and g[r0][c] == b:
                    out[r0][c] = o.color
                    c += dc
        elif bw == 1 and bh >= 2 and o.area == bh:
            for dr in (-1, 1):
                r = (r0 - 1) if dr < 0 else (r1 + 1)
                while 0 <= r < h and g[r][c0] == b:
                    out[r][c0] = o.color
                    r += dr
    return tuple(tuple(row) for row in out)


def induce_anchor_copy_or_snap(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal anchor-aligned object copy/translation: copy multi-color template onto every matching anchor pixel."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    for erase_src in (False, True):
        for allow_d4 in (False, True):
            def _anchor_stamp(g: Grid, _er: bool = erase_src, _d4: bool = allow_d4) -> Grid:
                h, w = grid_dims(g)
                b = bg_color_of(g)
                objs = extract_objects(g, bg=b, conn8=True, same_color=False)
                if len(objs) < 2:
                    return g
                # Candidate template: unique object with the highest color count (or largest area if tied)
                tpl = max(objs, key=lambda o: (o.n_colors, o.area))
                if tpl.n_colors < 2 or tpl.area < 3:
                    return g
                tpl_cells = [(r, c, g[r][c]) for r, c in tpl.cells]
                tpl_set = set(tpl.cells)
                out = [list(row) for row in g]
                if _er:
                    for r, c in tpl.cells:
                        out[r][c] = b
                # For every OTHER object, try matching its cells to a subset of tpl (possibly rotated if _d4)
                # Center relative to (0,0)
                r0, c0, _, _ = tpl.bbox
                rel_tpl = [(r - r0, c - c0, v) for r, c, v in tpl_cells]
                variants = [rel_tpl]
                if _d4:
                    for _ in range(3):
                        prev = variants[-1]
                        mh = max(rr for rr, _, _ in prev)
                        variants.append([(cc, mh - rr, vv) for rr, cc, vv in prev])
                    variants.extend([[(rr, -cc, vv) for rr, cc, vv in v] for v in list(variants)])
                for other in objs:
                    if other is tpl:
                        continue
                    o_pts = [(r, c, g[r][c]) for r, c in other.cells]
                    matched_var = None
                    for var in variants:
                        # Pick first pixel of other and try aligning with every same-color pixel in var
                        pr0, pc0, pv0 = o_pts[0]
                        for vr, vc, vv in var:
                            if vv != pv0:
                                continue
                            dr, dc = pr0 - vr, pc0 - vc
                            var_map = {(r + dr, c + dc): v for r, c, v in var}
                            if all(var_map.get((r, c)) == v for r, c, v in o_pts):
                                # Check no conflict with non-bg pixels outside `other`
                                if all(
                                    0 <= r < h and 0 <= c < w and (g[r][c] == b or (r, c) in set(other.cells) or g[r][c] == v)
                                    for (r, c), v in var_map.items()
                                ):
                                    matched_var = var_map
                                    break
                        if matched_var is not None:
                            break
                    if matched_var is not None:
                        for (r, c), v in matched_var.items():
                            if (r, c) not in tpl_set or _er:
                                out[r][c] = v
                return tuple(tuple(row) for row in out)

            if all(_anchor_stamp(x) == y for x, y in train_pairs):
                return _anchor_stamp
    return None


def induce_axis_reflection(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal reflection of foreground across an in-grid horizontal/vertical axis bar of color `axis_c`."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    common = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    for axis_c in common:
        for keep_orig in (True, False):
            def _reflect(g: Grid, _ac: int = axis_c, _keep: bool = keep_orig) -> Grid:
                h, w = grid_dims(g)
                b = bg_color_of(g)
                if _ac == b:
                    return g
                pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == _ac]
                if len(pts) < 2:
                    return g
                rows = {r for r, _ in pts}
                cols = {c for _, c in pts}
                out = [list(row) for row in g]
                if not _keep:
                    for r in range(h):
                        for c in range(w):
                            if g[r][c] != _ac:
                                out[r][c] = b
                if len(rows) == 1:
                    ar = next(iter(rows))
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if v != b and v != _ac:
                                nr = 2 * ar - r
                                if 0 <= nr < h and out[nr][c] == b:
                                    out[nr][c] = v
                elif len(cols) == 1:
                    ac = next(iter(cols))
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if v != b and v != _ac:
                                nc = 2 * ac - c
                                if 0 <= nc < w and out[r][nc] == b:
                                    out[r][nc] = v
                else:
                    return g
                return tuple(tuple(row) for row in out)

            if all(_reflect(x) == y for x, y in train_pairs):
                return _reflect
    return None


def induce_object_translation(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal constant-vector translation (or copy-with-offset) of foreground objects (optionally filtered by color)."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    # Infer exact candidate shift (dr, dc) from bounding-box delta of first training pair!
    x0, y0 = train_pairs[0]
    b0 = bg_color_of(x0)
    h0, w0 = grid_dims(x0)
    common = [None] + sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    for filt_c in common:
        if filt_c == b0:
            continue
        x_pts = [(r, c) for r in range(h0) for c in range(w0) if (x0[r][c] != b0 if filt_c is None else x0[r][c] == filt_c)]
        y_pts = [(r, c) for r in range(h0) for c in range(w0) if (y0[r][c] != b0 if filt_c is None else y0[r][c] == filt_c)]
        if not x_pts or not y_pts:
            continue
        dr = min(p[0] for p in y_pts) - min(p[0] for p in x_pts)
        dc = min(p[1] for p in y_pts) - min(p[1] for p in x_pts)
        if dr == 0 and dc == 0:
            # Also try max-corner delta (for copy-with-offset!)
            dr = max(p[0] for p in y_pts) - max(p[0] for p in x_pts)
            dc = max(p[1] for p in y_pts) - max(p[1] for p in x_pts)
        if dr == 0 and dc == 0:
            continue
        for keep_orig in (False, True):
            for wrap in (False, True):
                def _shift(g: Grid, _fc: int | None = filt_c, _dr: int = dr, _dc: int = dc, _kp: bool = keep_orig, _wr: bool = wrap) -> Grid:
                    h, w = grid_dims(g)
                    b = bg_color_of(g)
                    out = [list(row) for row in g]
                    src_pts = [(r, c, g[r][c]) for r in range(h) for c in range(w) if (g[r][c] != b if _fc is None else g[r][c] == _fc)]
                    if not _kp:
                        for r, c, _ in src_pts:
                            out[r][c] = b
                    for r, c, v in src_pts:
                        nr, nc = r + _dr, c + _dc
                        if _wr:
                            nr %= h
                            nc %= w
                        if 0 <= nr < h and 0 <= nc < w:
                            out[nr][nc] = v
                    return tuple(tuple(row) for row in out)

                if all(_shift(x) == y for x, y in train_pairs):
                    return _shift
    return None


def induce_monotone_fixpoint_flood(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal fixpoint flood-fill: flood background reachable from color `seed_c` stopping at walls."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    common = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    bgs = [bg_color_of(x) for x, _ in train_pairs]
    inferred_fills = sorted({
        y[r][c]
        for (x, y), bx in zip(train_pairs, bgs)
        for r in range(len(x))
        for c in range(len(x[0]))
        if x[r][c] == bx and y[r][c] != x[r][c]
    })[:3]
    for seed_c in common:
        for conn8 in (False, True):
            for paint_same in (True, False):
                fill_cands = [seed_c] if paint_same else inferred_fills
                for fc in fill_cands:
                    def _flood(g: Grid, _sc: int = seed_c, _c8: bool = conn8, _fc: int = fc) -> Grid:
                        h, w = grid_dims(g)
                        b = bg_color_of(g)
                        if _sc == b:
                            return g
                        out = [list(row) for row in g]
                        nbrs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if not _c8 else (
                            (-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)
                        )
                        q = deque([(r, c) for r in range(h) for c in range(w) if g[r][c] == _sc])
                        seen = set(q)
                        while q:
                            cr, cc = q.popleft()
                            for dr, dc in nbrs:
                                nr, nc = cr + dr, cc + dc
                                if 0 <= nr < h and 0 <= nc < w and (nr, nc) not in seen and out[nr][nc] == b:
                                    seen.add((nr, nc))
                                    out[nr][nc] = _fc
                                    q.append((nr, nc))
                        return tuple(tuple(row) for row in out)

                    if all(_flood(x) == y for x, y in train_pairs):
                        return _flood
    return None


def induce_color_map(preds: Sequence[Grid], targets: Sequence[Grid]) -> dict[int, int] | None:
    """Induce an exact global color substitution map f(c) -> c' across all training pairs."""
    cmap: dict[int, int] = {}
    for p, t in zip(preds, targets):
        if grid_dims(p) != grid_dims(t):
            return None
        for r in range(len(p)):
            for c in range(len(p[0])):
                pv, tv = p[r][c], t[r][c]
                if pv in cmap and cmap[pv] != tv:
                    return None
                cmap[pv] = tv
    return cmap


def apply_color_map(g: Grid, cmap: Mapping[int, int]) -> Grid:
    return tuple(tuple(cmap.get(v, v) for v in row) for row in g)


def induce_local_3x3_ca(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce an exact 3x3 neighborhood cellular-automaton transition table with MDL verification."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    # Feature modes ordered from most general (lowest MDL!) to richest:
    # (1) (center, sorted_4nbr_colors), (2) (center, exact_4nbr_tuple), (3) (center, is_hole, exact_4nbr_tuple)
    def _feat(g: Grid, r: int, c: int, mode: int, cav: set[tuple[int, int]]) -> tuple[Any, ...]:
        h, w = grid_dims(g)
        v = g[r][c]
        n4 = tuple(g[r + dr][c + dc] if 0 <= r + dr < h and 0 <= c + dc < w else -1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)))
        if mode == 0:
            return (v, tuple(sorted(n4)))
        if mode == 1:
            return (v, n4)
        return (v, int((r, c) in cav), n4)

    for mode in (0, 1, 2):
        table: dict[tuple[Any, ...], int] = {}
        consistent = True
        for x, y in train_pairs:
            cav = enclosed_cavity_cells(x, bg_color_of(x)) if mode == 2 else set()
            h, w = grid_dims(x)
            for r in range(h):
                for c in range(w):
                    k = _feat(x, r, c, mode, cav)
                    if k in table and table[k] != y[r][c]:
                        consistent = False
                        break
                    table[k] = y[r][c]
                if not consistent:
                    break
            if not consistent:
                break
        if consistent and len(table) <= 64:
            # Leave-one-out generalization check across training pairs (anti-memorization MDL gate!)
            if len(train_pairs) >= 2:
                loo_hits = 0
                for hold_i in range(len(train_pairs)):
                    sub_t: dict[tuple[Any, ...], int] = {}
                    for j, (x, y) in enumerate(train_pairs):
                        if j == hold_i:
                            continue
                        cav = enclosed_cavity_cells(x, bg_color_of(x)) if mode == 2 else set()
                        for r in range(len(x)):
                            for c in range(len(x[0])):
                                sub_t[_feat(x, r, c, mode, cav)] = y[r][c]
                    hx, hy = train_pairs[hold_i]
                    cav_h = enclosed_cavity_cells(hx, bg_color_of(hx)) if mode == 2 else set()
                    ok_h = all(
                        sub_t.get(_feat(hx, r, c, mode, cav_h), hx[r][c]) == hy[r][c]
                        for r in range(len(hx))
                        for c in range(len(hx[0]))
                    )
                    loo_hits += int(ok_h)
                if loo_hits < len(train_pairs):
                    continue

            captured_mode = mode
            captured_table = dict(table)

            def _apply_ca(g: Grid, _m: int = captured_mode, _tb: dict[tuple[Any, ...], int] = captured_table) -> Grid:
                cav_g = enclosed_cavity_cells(g, bg_color_of(g)) if _m == 2 else set()
                h, w = grid_dims(g)
                return tuple(
                    tuple(_tb.get(_feat(g, r, c, _m, cav_g), g[r][c]) for c in range(w))
                    for r in range(h)
                )

            return _apply_ca
    return None


# ---------------------------------------------------------------------------
# 4. Organ 3 + Organ 5: Bidirectional Algebraic Solver + E-Stitch Library
# ---------------------------------------------------------------------------


@dataclass
class CompiledGridMacro:
    name: str
    op_chain: tuple[str, ...]
    reuse_count: int = 1


def _oriented_grid_similarity(preds: Sequence[Grid], targets: Sequence[Grid]) -> float:
    """Zero-weight `Oriented Metrics` heuristic scoring intermediate grid tuples toward target outputs."""
    total = 0.0
    for p, t in zip(preds, targets):
        hp, wp = grid_dims(p)
        ht, wt = grid_dims(t)
        if hp == 0 or wp == 0 or ht == 0 or wt == 0:
            continue
        score = 0.0
        if (hp, wp) == (ht, wt):
            score += 2.0
            same = sum(1 for r in range(hp) for c in range(wp) if p[r][c] == t[r][c])
            score += 3.0 * (same / (hp * wp))
        else:
            if (hp % ht == 0 and wp % wt == 0) or (ht % hp == 0 and wt % wp == 0):
                score += 0.6
        cp = Counter(v for row in p for v in row)
        ct = Counter(v for row in t for v in row)
        tot_p, tot_t = max(1, hp * wp), max(1, ht * wt)
        l1 = sum(abs(cp.get(c, 0) / tot_p - ct.get(c, 0) / tot_t) for c in set(cp) | set(ct))
        score += max(0.0, 1.0 - 0.5 * l1)
        total += score
    return total / max(1, len(targets))


def induce_per_color_microtile_upscale(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce a deterministic per-color k_r x k_c micro-tile expansion when H_out = k_r*H_in, W_out = k_c*W_in."""
    ratios = set()
    for x, y in train_pairs:
        hx, wx = grid_dims(x)
        hy, wy = grid_dims(y)
        if hx == 0 or wx == 0 or hy % hx != 0 or wy % wx != 0:
            return None
        ratios.add((hy // hx, wy // wx))
    if len(ratios) != 1:
        return None
    kr, kc = next(iter(ratios))
    if (kr == 1 and kc == 1) or kr > 6 or kc > 6:
        return None
    tile_map: dict[int, Grid] = {}
    for x, y in train_pairs:
        hx, wx = grid_dims(x)
        for r in range(hx):
            for c in range(wx):
                col = x[r][c]
                blk = tuple(tuple(y[r * kr + dr][c * kc + dc] for dc in range(kc)) for dr in range(kr))
                if col in tile_map and tile_map[col] != blk:
                    return None
                tile_map[col] = blk
    # Ensure every color appearing in training inputs has a learned tile (unseen test color defaults to uniform block)
    def _expand(g: Grid, _kr: int = kr, _kc: int = kc, _tm: dict[int, Grid] = dict(tile_map)) -> Grid:
        h, w = grid_dims(g)
        out = [[0] * (w * _kc) for _ in range(h * _kr)]
        for r in range(h):
            for c in range(w):
                col = g[r][c]
                blk = _tm.get(col)
                if blk is None:
                    blk = tuple((col,) * _kc for _ in range(_kr))
                for dr in range(_kr):
                    for dc in range(_kc):
                        out[r * _kr + dr][c * _kc + dc] = blk[dr][dc]
        return tuple(tuple(row) for row in out)

    if all(_expand(x) == y for x, y in train_pairs):
        return _expand
    return None


def induce_occluded_patch_crop(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Reconstruct a solid-colored rectangular occlusion mask via D4 symmetry or 2D periodicity and crop the patch."""
    if not all(grid_dims(y)[0] < grid_dims(x)[0] or grid_dims(y)[1] < grid_dims(x)[1] for x, y in train_pairs):
        return None

    def _find_mask_bbox(g: Grid, mask_c: int) -> tuple[int, int, int, int] | None:
        pts = [(r, c) for r in range(len(g)) for c in range(len(g[0])) if g[r][c] == mask_c]
        if not pts:
            return None
        r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
        c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
        if len(pts) != (r1 - r0 + 1) * (c1 - c0 + 1):
            return None
        return (r0, c0, r1, c1)

    # Identify candidate mask color: either constant across training inputs or unique solid rectangle matching output dims
    common_colors = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    mask_modes: list[int | None] = [c for c in common_colors] + [None]

    for mc in mask_modes:
        bboxes: list[tuple[int, int, int, int]] = []
        valid_mc = True
        for x, y in train_pairs:
            hy, wy = grid_dims(y)
            if mc is not None:
                bb = _find_mask_bbox(x, mc)
                if bb is None or (bb[2] - bb[0] + 1, bb[3] - bb[1] + 1) != (hy, wy):
                    valid_mc = False
                    break
                bboxes.append(bb)
            else:
                # Dynamic mask color: unique color forming a solid rectangle of size > 1 that is absent from `y`!
                yc_set = {v for row in y for v in row}
                cands_bb = []
                for cc in sorted({v for row in x for v in row} - yc_set):
                    bb = _find_mask_bbox(x, cc)
                    if bb is not None and (bb[2] - bb[0] + 1, bb[3] - bb[1] + 1) == (hy, wy):
                        cands_bb.append(bb)
                if len(cands_bb) != 1:
                    valid_mc = False
                    break
                bboxes.append(cands_bb[0])
        if not valid_mc:
            continue

        # Mode A: D4 symmetry orbit reconstruction (`H`, `V`, `ROT180`, `TRANSPOSE`, `ROT90`, `D4_VOTE`)
        def _reconstruct_patch_sym(g: Grid, _mc: int | None = mc) -> Grid:
            h, w = grid_dims(g)
            cur_mc = _mc
            bb: tuple[int, int, int, int] | None = None
            if cur_mc is not None:
                bb = _find_mask_bbox(g, cur_mc)
            else:
                bg = bg_color_of(g)
                best_area = -1
                for cc in {v for row in g for v in row}:
                    if cc == bg:
                        continue
                    cand_b = _find_mask_bbox(g, cc)
                    if cand_b is not None:
                        ar = (cand_b[2] - cand_b[0] + 1) * (cand_b[3] - cand_b[1] + 1)
                        if ar > 1 and ar > best_area:
                            best_area = ar
                            bb = cand_b
                            cur_mc = cc
            if bb is None or cur_mc is None:
                return g
            r0, c0, r1, c1 = bb
            # Score which symmetry transform holds on unmasked pixels!
            active_syms = []
            for s_kind in ("H", "V", "ROT180", "TRANS", "ROT90"):
                if s_kind in ("TRANS", "ROT90") and h != w:
                    continue
                ok_s, tot_s = 0, 0
                for r in range(h):
                    for c in range(w):
                        if g[r][c] == cur_mc:
                            continue
                        sr, sc = (
                            (r, w - 1 - c) if s_kind == "H" else
                            (h - 1 - r, c) if s_kind == "V" else
                            (h - 1 - r, w - 1 - c) if s_kind == "ROT180" else
                            (c, r) if s_kind == "TRANS" else
                            (c, h - 1 - r)
                        )
                        if g[sr][sc] != cur_mc:
                            tot_s += 1
                            if g[r][c] == g[sr][sc]:
                                ok_s += 1
                if tot_s > 0 and ok_s / tot_s >= 0.96:
                    active_syms.append(s_kind)

            # Also check 2D translational periods `(pr, pc)` on unmasked cells!
            best_period: tuple[int, int] | None = None
            if not active_syms:
                for pr in range(1, max(2, h // 2 + 1)):
                    for pc in range(1, max(2, w // 2 + 1)):
                        if pr == h and pc == w:
                            continue
                        # Check row-period `pr` and col-period `pc` separately or jointly
                        pass
                # Fast row/col period orbit lookup via residue classes `(r % pr, c % pc)`
                for pr in range(1, min(12, h)):
                    for pc in range(1, min(12, w)):
                        buckets: dict[tuple[int, int], int] = {}
                        consistent = True
                        for r in range(h):
                            for c in range(w):
                                v = g[r][c]
                                if v == cur_mc:
                                    continue
                                k = (r % pr, c % pc)
                                if k in buckets and buckets[k] != v:
                                    consistent = False
                                    break
                                buckets[k] = v
                            if not consistent:
                                break
                        if consistent and len(buckets) == pr * pc:
                            best_period = (pr, pc)
                            break
                    if best_period is not None:
                        break

            out = [[0] * (c1 - c0 + 1) for _ in range(r1 - r0 + 1)]
            if best_period is not None:
                pr, pc = best_period
                buckets_p: dict[tuple[int, int], int] = {}
                for r in range(h):
                    for c in range(w):
                        if g[r][c] != cur_mc:
                            buckets_p[(r % pr, c % pc)] = g[r][c]
                for r in range(r0, r1 + 1):
                    for c in range(c0, c1 + 1):
                        out[r - r0][c - c0] = buckets_p.get((r % pr, c % pc), g[r][c])
                return tuple(tuple(row) for row in out)

            if not active_syms:
                return g
            for r in range(r0, r1 + 1):
                for c in range(c0, c1 + 1):
                    votes: list[int] = []
                    for s_kind in active_syms:
                        sr, sc = (
                            (r, w - 1 - c) if s_kind == "H" else
                            (h - 1 - r, c) if s_kind == "V" else
                            (h - 1 - r, w - 1 - c) if s_kind == "ROT180" else
                            (c, r) if s_kind == "TRANS" else
                            (c, h - 1 - r)
                        )
                        if g[sr][sc] != cur_mc:
                            votes.append(g[sr][sc])
                        if s_kind == "ROT90":
                            for sr2, sc2 in ((h - 1 - r, w - 1 - c), (w - 1 - c, r)):
                                if g[sr2][sc2] != cur_mc:
                                    votes.append(g[sr2][sc2])
                    out[r - r0][c - c0] = Counter(votes).most_common(1)[0][0] if votes else g[r][c]
            return tuple(tuple(row) for row in out)

        if all(_reconstruct_patch_sym(x) == y for x, y in train_pairs):
            return _reconstruct_patch_sym
    return None


def induce_divider_panel_selection_or_fold(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce N-panel selection or cellwise boolean/overlay fold across divider-separated R x C subpanels."""
    parsed_panels = []
    for x, y in train_pairs:
        div_c, pmat = detect_divider_panels(x)
        if div_c is None or not pmat or not pmat[0]:
            return None
        flat = [p for row_p in pmat for p in row_p]
        if len(flat) < 2:
            return None
        ph, pw = grid_dims(flat[0])
        if not all(grid_dims(p) == (ph, pw) for p in flat) or grid_dims(y) != (ph, pw):
            return None
        parsed_panels.append((x, y, flat))

    # Family A: Panel Selection by Structural Property (`unique`, `majority`, `max_fg`, `min_fg`, `max_colors`, `sym_h`)
    for sel_mode in ("unique", "majority", "max_fg", "min_fg", "max_colors", "min_colors", "sym"):
        def _select(g: Grid, _m: str = sel_mode) -> Grid:
            _, pmat = detect_divider_panels(g)
            if not pmat or not pmat[0]:
                return g
            flat = [p for row_p in pmat for p in row_p]
            bg = bg_color_of(flat[0])
            if _m == "unique":
                cnt = Counter(flat)
                uniq = [p for p in flat if cnt[p] == 1]
                return uniq[0] if len(uniq) == 1 else flat[0]
            if _m == "majority":
                return Counter(flat).most_common(1)[0][0]
            if _m == "max_fg":
                return max(flat, key=lambda p: sum(1 for r in p for v in r if v != bg))
            if _m == "min_fg":
                non_empty = [p for p in flat if any(v != bg for r in p for v in r)] or flat
                return min(non_empty, key=lambda p: sum(1 for r in p for v in r if v != bg))
            if _m == "max_colors":
                return max(flat, key=lambda p: len({v for r in p for v in r if v != bg}))
            if _m == "min_colors":
                non_empty = [p for p in flat if any(v != bg for r in p for v in r)] or flat
                return min(non_empty, key=lambda p: len({v for r in p for v in r if v != bg}))
            sym_p = [p for p in flat if p == op_flip_h(p) or p == op_flip_v(p)]
            return sym_p[0] if len(sym_p) == 1 else flat[0]

        if all(_select(x) == y for x, y in train_pairs):
            return _select

    # Family B: N-panel Cellwise Fold (`OVERLAY`, `OVERLAY_REV`, `ALL_NONBG`, `ANY_NONBG`, `ODD_PARITY`, `EXACT_ONE`)
    # Infer output foreground color if boolean fold produces binary mask
    out_fgs = sorted({
        v for _, y, _ in parsed_panels for row in y for v in row if v != 0
    })[:4]
    for fold_mode in ("OVERLAY", "OVERLAY_REV", "ALL_NONBG", "ANY_NONBG", "ODD_PARITY", "EXACT_ONE", "NOR_BG"):
        if fold_mode in ("OVERLAY", "OVERLAY_REV"):
            def _fold_ov(g: Grid, _fm: str = fold_mode) -> Grid:
                div_c, pmat = detect_divider_panels(g)
                if div_c is None or not pmat:
                    return g
                flat = [p for row_p in pmat for p in row_p]
                if _fm == "OVERLAY_REV":
                    flat = list(reversed(flat))
                ph, pw = grid_dims(flat[0])
                bg = Counter(v for p in flat for r in p for v in r).most_common(1)[0][0]
                out = [[bg] * pw for _ in range(ph)]
                for p in flat:
                    for r in range(ph):
                        for c in range(pw):
                            if p[r][c] != bg:
                                out[r][c] = p[r][c]
                return tuple(tuple(row) for row in out)

            if all(_fold_ov(x) == y for x, y in train_pairs):
                return _fold_ov
        else:
            for out_c in out_fgs:
                def _fold_bool(g: Grid, _fm: str = fold_mode, _oc: int = out_c) -> Grid:
                    div_c, pmat = detect_divider_panels(g)
                    if div_c is None or not pmat:
                        return g
                    flat = [p for row_p in pmat for p in row_p]
                    ph, pw = grid_dims(flat[0])
                    bg = Counter(v for p in flat for r in p for v in r).most_common(1)[0][0]
                    n_p = len(flat)
                    out = [[bg] * pw for _ in range(ph)]
                    for r in range(ph):
                        for c in range(pw):
                            k = sum(1 for p in flat if p[r][c] != bg)
                            cond = (
                                (k == n_p) if _fm == "ALL_NONBG" else
                                (k >= 1) if _fm == "ANY_NONBG" else
                                (k % 2 == 1) if _fm == "ODD_PARITY" else
                                (k == 1) if _fm == "EXACT_ONE" else
                                (k == 0)
                            )
                            if cond:
                                out[r][c] = _oc
                    return tuple(tuple(row) for row in out)

                if all(_fold_bool(x) == y for x, y in train_pairs):
                    return _fold_bool
    return None


def induce_corner_or_frame_crop(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Crop the bounding box (or strict interior) delimited by a consistent marker/frame color."""
    common_colors = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    for mc in common_colors:
        for interior in (False, True):
            for erase_marker in (False, True):
                def _crop_m(g: Grid, _mc: int = mc, _int: bool = interior, _em: bool = erase_marker) -> Grid:
                    h, w = grid_dims(g)
                    bg = bg_color_of(g)
                    if _mc == bg:
                        return g
                    pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == _mc]
                    if not pts:
                        return g
                    r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
                    c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
                    if _int:
                        r0, c0, r1, c1 = r0 + 1, c0 + 1, r1 - 1, c1 - 1
                    if r0 > r1 or c0 > c1 or (r1 - r0 + 1 == h and c1 - c0 + 1 == w):
                        return g
                    return tuple(
                        tuple((bg if (_em and g[r][c] == _mc) else g[r][c]) for c in range(c0, c1 + 1))
                        for r in range(r0, r1 + 1)
                    )

                if all(_crop_m(x) == y for x, y in train_pairs):
                    return _crop_m
    return None


def induce_cavity_fill_by_attribute(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Fill enclosed background cavities according to an induced attribute (`border_color`, `area`, `dims`, `is_rect`)."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    def _cavities(g: Grid) -> list[tuple[list[tuple[int, int]], int, tuple[int, int], int]]:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        cav = enclosed_cavity_cells(g, bg)
        if not cav:
            return []
        seen: set[tuple[int, int]] = set()
        comps = []
        for start in sorted(cav):
            if start in seen:
                continue
            q = deque([start])
            seen.add(start)
            cells: list[tuple[int, int]] = []
            border_colors: Counter[int] = Counter()
            while q:
                cr, cc = q.popleft()
                cells.append((cr, cc))
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        if (nr, nc) in cav and (nr, nc) not in seen:
                            seen.add((nr, nc))
                            q.append((nr, nc))
                        elif g[nr][nc] != bg:
                            border_colors[g[nr][nc]] += 1
            r0, r1 = min(p[0] for p in cells), max(p[0] for p in cells)
            c0, c1 = min(p[1] for p in cells), max(p[1] for p in cells)
            dom_border = border_colors.most_common(1)[0][0] if border_colors else bg
            is_rect = int(len(cells) == (r1 - r0 + 1) * (c1 - c0 + 1))
            comps.append((cells, dom_border, (r1 - r0 + 1, c1 - c0 + 1), is_rect))
        return comps

    # Check that only cavity cells change between `x` and `y`
    parsed = []
    for x, y in train_pairs:
        bg = bg_color_of(x)
        cav_set = enclosed_cavity_cells(x, bg)
        if not cav_set:
            return None
        h, w = grid_dims(x)
        if any(x[r][c] != y[r][c] for r in range(h) for c in range(w) if (r, c) not in cav_set):
            return None
        parsed.append((x, y, bg, _cavities(x)))

    for attr_mode in ("border", "area", "min_dim", "is_rect"):
        rule: dict[Any, int] = {}
        ok_rule = True
        for _x, y, _bg, comps in parsed:
            for cells, bcol, (ch, cw), is_r in comps:
                out_cols = {y[r][c] for r, c in cells}
                if len(out_cols) != 1:
                    ok_rule = False
                    break
                oc = next(iter(out_cols))
                key = (
                    bcol if attr_mode == "border" else
                    len(cells) if attr_mode == "area" else
                    min(ch, cw) if attr_mode == "min_dim" else
                    is_r
                )
                if key in rule and rule[key] != oc:
                    ok_rule = False
                    break
                rule[key] = oc
            if not ok_rule:
                break
        if ok_rule and rule:
            def _fill_cav(g: Grid, _am: str = attr_mode, _rl: dict[Any, int] = dict(rule)) -> Grid:
                out = [list(row) for row in g]
                for cells, bcol, (ch, cw), is_r in _cavities(g):
                    key = (
                        bcol if _am == "border" else
                        len(cells) if _am == "area" else
                        min(ch, cw) if _am == "min_dim" else
                        is_r
                    )
                    fc = _rl.get(key)
                    if fc is not None:
                        for r, c in cells:
                            out[r][c] = fc
                return tuple(tuple(row) for row in out)

            if all(_fill_cav(x) == y for x, y in train_pairs):
                return _fill_cav
    return None


def induce_contextual_legend_recolor(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """In-grid contextual interpretation (ARC-2 core law): extract per-input 2xK / Kx2 color-pair legend and recolor main canvas."""
    # Variant A: Uniform divider line splits grid into 2 unequal or equal panels (a 2xK/Kx2 legend panel + main canvas!)
    for split_dir in ("V_DIV", "H_DIV"):
        for legend_first in (True, False):
            for pair_axis in ("H", "V"):
                def _apply_div_legend(g: Grid, _sd: str = split_dir, _lf: bool = legend_first, _pa: str = pair_axis) -> Grid:
                    h, w = grid_dims(g)
                    bg_g = bg_color_of(g)
                    leg: Grid | None = None
                    canvas: Grid | None = None
                    if _sd == "V_DIV":
                        div_cols = [c for c in range(1, w - 1) if len({g[r][c] for r in range(h)}) == 1 and g[0][c] != bg_g]
                        if len(div_cols) != 1:
                            return g
                        dc = div_cols[0]
                        left_p = tuple(row[:dc] for row in g)
                        right_p = tuple(row[dc + 1:] for row in g)
                        leg, canvas = (left_p, right_p) if _lf else (right_p, left_p)
                    else:
                        div_rows = [r for r in range(1, h - 1) if len(set(g[r])) == 1 and g[r][0] != bg_g]
                        if len(div_rows) != 1:
                            return g
                        dr = div_rows[0]
                        top_p, bot_p = g[:dr], g[dr + 1:]
                        leg, canvas = (top_p, bot_p) if _lf else (bot_p, top_p)
                    bg = bg_color_of(canvas)
                    lh, lw = grid_dims(leg)
                    bg_l = bg if ((_pa == "H" and lw == 2) or (_pa == "V" and lh == 2)) else bg_color_of(leg)
                    cmap: dict[int, int] = {}
                    if _pa == "H":
                        for r in range(lh):
                            non_b = [leg[r][c] for c in range(lw) if leg[r][c] != bg_l]
                            if len(non_b) == 2:
                                cmap[non_b[0]] = non_b[1]
                    else:
                        for c in range(lw):
                            non_b = [leg[r][c] for r in range(lh) if leg[r][c] != bg_l]
                            if len(non_b) == 2:
                                cmap[non_b[0]] = non_b[1]
                    if not cmap:
                        return g
                    return tuple(tuple(cmap.get(v, v) if v != bg else bg for v in row) for row in canvas)

                if all(grid_dims(_apply_div_legend(x)) == grid_dims(y) and _apply_div_legend(x) == y for x, y in train_pairs):
                    return _apply_div_legend

    # Variant B: Free-standing 2-pixel dominoes `(c_from, c_to)` on the canvas recolor the largest multi-cell object (and dominoes are erased or cropped!)
    for crop_main in (True, False):
        for rev_dom in (False, True):
            def _apply_domino_legend(g: Grid, _cm: bool = crop_main, _rv: bool = rev_dom) -> Grid:
                bg = bg_color_of(g)
                objs = extract_objects(g, bg=bg, conn8=False, same_color=False)
                if len(objs) < 2:
                    return g
                dominoes = [o for o in objs if o.area == 2 and o.n_colors == 2]
                others = [o for o in objs if o.area > 2]
                if not dominoes or not others:
                    return g
                cmap: dict[int, int] = {}
                dom_cells: set[tuple[int, int]] = set()
                for d_obj in dominoes:
                    pts = sorted(d_obj.cells)
                    c1, c2 = g[pts[0][0]][pts[0][1]], g[pts[1][0]][pts[1][1]]
                    if _rv:
                        c1, c2 = c2, c1
                    cmap[c1] = c2
                    dom_cells.update(pts)
                if _cm and len(others) == 1:
                    r0, c0, r1, c1 = others[0].bbox
                    return tuple(
                        tuple(cmap.get(g[r][c], g[r][c]) for c in range(c0, c1 + 1))
                        for r in range(r0, r1 + 1)
                    )
                h, w = grid_dims(g)
                out = [list(row) for row in g]
                for r, c in dom_cells:
                    out[r][c] = bg
                for o in others:
                    for r, c in o.cells:
                        out[r][c] = cmap.get(g[r][c], g[r][c])
                return tuple(tuple(row) for row in out)

            if all(grid_dims(_apply_domino_legend(x)) == grid_dims(y) and _apply_domino_legend(x) == y for x, y in train_pairs):
                return _apply_domino_legend

    # Variant C: Floating `2xK` or `Kx2` (`K >= 2`) rectangular key-table block on background recolors remaining objects/canvas
    for crop_main_c in (True, False):
        for erase_leg_c in (True, False):
            if crop_main_c and not erase_leg_c:
                continue
            for rev_c in (False, True):
                def _apply_rect_keytable(
                    g: Grid, _cm: bool = crop_main_c, _el: bool = erase_leg_c, _rv: bool = rev_c
                ) -> Grid:
                    bg = bg_color_of(g)
                    objs = extract_objects(g, bg=bg, conn8=False, same_color=False)
                    if len(objs) < 2:
                        return g
                    rect_legs = []
                    rest_objs = []
                    for o in objs:
                        r0, c0, r1, c1 = o.bbox
                        bh, bw = r1 - r0 + 1, c1 - c0 + 1
                        if o.area == bh * bw and o.n_colors >= 2 and ((bh == 2 and bw >= 2) or (bw == 2 and bh >= 2)):
                            rect_legs.append(o)
                        else:
                            rest_objs.append(o)
                    if len(rect_legs) != 1 or not rest_objs:
                        return g
                    leg_o = rect_legs[0]
                    lr0, lc0, lr1, lc1 = leg_o.bbox
                    bh, bw = lr1 - lr0 + 1, lc1 - lc0 + 1
                    cmap: dict[int, int] = {}
                    if bw == 2:
                        for rr in range(lr0, lr1 + 1):
                            ca, cb = g[rr][lc0], g[rr][lc1]
                            if _rv:
                                ca, cb = cb, ca
                            cmap[ca] = cb
                    else:
                        for cc in range(lc0, lc1 + 1):
                            ca, cb = g[lr0][cc], g[lr1][cc]
                            if _rv:
                                ca, cb = cb, ca
                            cmap[ca] = cb
                    if not cmap:
                        return g
                    if _cm:
                        mr0 = min(o.bbox[0] for o in rest_objs)
                        mc0 = min(o.bbox[1] for o in rest_objs)
                        mr1 = max(o.bbox[2] for o in rest_objs)
                        mc1 = max(o.bbox[3] for o in rest_objs)
                        return tuple(
                            tuple(cmap.get(g[r][c], g[r][c]) if g[r][c] != bg else bg for c in range(mc0, mc1 + 1))
                            for r in range(mr0, mr1 + 1)
                        )
                    out = [list(row) for row in g]
                    if _el:
                        for r, c in leg_o.cells:
                            out[r][c] = bg
                    for o in rest_objs:
                        for r, c in o.cells:
                            out[r][c] = cmap.get(g[r][c], g[r][c])
                    return tuple(tuple(row) for row in out)

                if all(grid_dims(_apply_rect_keytable(x)) == grid_dims(y) and _apply_rect_keytable(x) == y for x, y in train_pairs):
                    return _apply_rect_keytable
    return None


def induce_color_count_bar_summary(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Summarize foreground color frequencies as sorted 1D/2D histogram bars or ranked color strips."""
    for desc in (True, False):
        for axis in ("V_STRIP", "H_STRIP"):
            def _rank_strip(g: Grid, _desc: bool = desc, _ax: str = axis) -> Grid:
                bg = bg_color_of(g)
                cnt = Counter(v for r in g for v in r if v != bg)
                if not cnt:
                    return g
                ranked = [c for c, _ in sorted(cnt.items(), key=lambda kv: (-kv[1] if _desc else kv[1], kv[0]))]
                if _ax == "H_STRIP":
                    return (tuple(ranked),)
                return tuple((c,) for c in ranked)

            if all(_rank_strip(x) == y for x, y in train_pairs):
                return _rank_strip
    return None


def induce_row_col_line_projection(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    common = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    out_new = sorted({v for _, y in train_pairs for r in y for v in r} - {0})[:5]
    for src_c in common:
        for axes in ("HV", "H", "V"):
            for line_c in [src_c] + [c for c in out_new if c != src_c][:2]:
                for inter_c in [line_c] + [c for c in out_new if c not in (src_c, line_c)][:2]:
                    def _proj(g: Grid, _sc: int = src_c, _ax: str = axes, _lc: int = line_c, _ic: int = inter_c) -> Grid:
                        h, w = grid_dims(g)
                        bg = bg_color_of(g)
                        if _sc == bg:
                            return g
                        pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == _sc]
                        if not pts:
                            return g
                        rows_hit = {r for r, _ in pts} if "H" in _ax else set()
                        cols_hit = {c for _, c in pts} if "V" in _ax else set()
                        out = [list(row) for row in g]
                        for r in range(h):
                            for c in range(w):
                                if g[r][c] == _sc:
                                    continue
                                hr, hc = (r in rows_hit), (c in cols_hit)
                                if hr and hc:
                                    out[r][c] = _ic
                                elif hr or hc:
                                    if out[r][c] == bg:
                                        out[r][c] = _lc
                        return tuple(tuple(row) for row in out)

                    if all(_proj(x) == y for x, y in train_pairs):
                        return _proj
    return None


def op_kronecker_zero(g: Grid) -> Grid:
    """Kronecker self-product X (x) 1_{X != 0} using 0 as additive background."""
    h, w = grid_dims(g)
    if h == 0 or w == 0 or h * h > 30 or w * w > 30:
        return g
    out = [[0] * (w * w) for _ in range(h * h)]
    for br in range(h):
        for bc in range(w):
            if g[br][bc] != 0:
                for dr in range(h):
                    for dc in range(w):
                        out[br * h + dr][bc * w + dc] = g[dr][dc]
    return tuple(tuple(row) for row in out)


def induce_periodic_wavefront_or_extrapolation(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce linear modular wavefront completion `(r+c)%P` / `(r-c)%P` / `(r%Pr,c%Pc)` or 1D periodic sequence extrapolation."""
    if not train_pairs:
        return None
    # Case A: Same-dimensions modular wavefront completion from sparse non-bg pixels
    if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        for key_mode in ("SUM", "DIFF", "ROW", "COL"):
            for period in range(2, 9):
                def _fill_wave(g: Grid, _km: str = key_mode, _p: int = period) -> Grid:
                    h, w = grid_dims(g)
                    bg = bg_color_of(g)
                    table: dict[int, int] = {}
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if v == bg:
                                continue
                            k = ((r + c) % _p) if _km == "SUM" else (((r - c) % _p) if _km == "DIFF" else ((r % _p) if _km == "ROW" else (c % _p)))
                            if k in table and table[k] != v:
                                return g
                            table[k] = v
                    if len(table) < _p:
                        return g
                    return tuple(
                        tuple(
                            table[((r + c) % _p) if _km == "SUM" else (((r - c) % _p) if _km == "DIFF" else ((r % _p) if _km == "ROW" else (c % _p)))]
                            for c in range(w)
                        )
                        for r in range(h)
                    )

                if all(_fill_wave(x) == y for x, y in train_pairs):
                    return _fill_wave

    # Case B: 1D vertical or horizontal periodic sequence extrapolation to constant target size (+ optional color bijection)
    out_dims = {grid_dims(y) for _, y in train_pairs}
    if len(out_dims) == 1:
        hy, wy = next(iter(out_dims))
        if all(grid_dims(x)[1] == wy and grid_dims(x)[0] < hy for x, _ in train_pairs):
            def _extrap_v_raw(g: Grid, _hy: int = hy) -> Grid:
                h, _w = grid_dims(g)
                best_p = h
                for p in range(1, h):
                    if all(g[r] == g[r - p] for r in range(p, h)):
                        best_p = p
                        break
                return tuple(g[r % best_p] for r in range(_hy))

            preds_v = [_extrap_v_raw(x) for x, _ in train_pairs]
            targets = [y for _, y in train_pairs]
            if preds_v == targets:
                return _extrap_v_raw
            cmap = induce_color_map(preds_v, targets)
            if cmap is not None:
                return lambda g, _cm=cmap: apply_color_map(_extrap_v_raw(g), _cm)

        if all(grid_dims(x)[0] == hy and grid_dims(x)[1] < wy for x, _ in train_pairs):
            def _extrap_h_raw(g: Grid, _wy: int = wy) -> Grid:
                h, w = grid_dims(g)
                best_p = w
                for p in range(1, w):
                    if all(g[r][c] == g[r][c - p] for r in range(h) for c in range(p, w)):
                        best_p = p
                        break
                return tuple(tuple(g[r][c % best_p] for c in range(_wy)) for r in range(h))

            preds_h = [_extrap_h_raw(x) for x, _ in train_pairs]
            targets = [y for _, y in train_pairs]
            if preds_h == targets:
                return _extrap_h_raw
            cmap = induce_color_map(preds_h, targets)
            if cmap is not None:
                return lambda g, _cm=cmap: apply_color_map(_extrap_h_raw(g), _cm)
    return None


def induce_seed_neighborhood_stencil(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce radius-2 neighborhood expansion stencils around isolated small foreground seeds (with LOO validation)."""
    if len(train_pairs) < 2 or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    def _extract_seeds(g: Grid) -> list[tuple[int, int, tuple[tuple[int, ...], ...], tuple[int, ...]]]:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        objs = extract_objects(g, bg=bg, conn8=True, same_color=False)
        if not objs or len(objs) > 16:
            return []
        seeds: list[tuple[int, int, tuple[tuple[int, ...], ...], tuple[int, ...]]] = []
        for ob in objs:
            r0, c0, r1, c1 = ob.bbox
            sh, sw = r1 - r0 + 1, c1 - c0 + 1
            if sh > 3 or sw > 3 or ob.area > 9:
                return []
            rc = (r0 + r1) // 2
            cc = (c0 + c1) // 2
            role_cols: list[int] = []
            # Center color first, then remaining colors in scan order
            center_v = g[rc][cc]
            if center_v != bg:
                role_cols.append(center_v)
            for dr in range(sh):
                for dc in range(sw):
                    v = ob.subgrid[dr][dc]
                    if v != bg and v not in role_cols:
                        role_cols.append(v)
            role_idx_grid = tuple(
                tuple(-1 if ob.subgrid[dr][dc] == bg else role_cols.index(ob.subgrid[dr][dc]) for dc in range(sw))
                for dr in range(sh)
            )
            seeds.append((rc, cc, role_idx_grid, tuple(role_cols)))
        return seeds

    # Mode 1: Role-parametric relative stencil (generalizes to unseen colors on test!)
    def _fit_role_stencil(pairs: Sequence[tuple[Grid, Grid]]) -> dict[tuple[tuple[int, ...], ...], dict[tuple[int, int], int]] | None:
        rules: dict[tuple[tuple[int, ...], ...], dict[tuple[int, int], int]] = {}
        for x, y in pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            seeds = _extract_seeds(x)
            if not seeds:
                return None
            for rc, cc, shape_sig, rcols in seeds:
                st = rules.setdefault(shape_sig, {})
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        nr, nc = rc + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and y[nr][nc] != x[nr][nc]:
                            yv = y[nr][nc]
                            if yv == bg or yv not in rcols:
                                return None
                            ridx = rcols.index(yv)
                            if (dr, dc) in st and st[(dr, dc)] != ridx:
                                return None
                            st[(dr, dc)] = ridx
        return rules if any(rules.values()) else None

    def _apply_role_stencil(g: Grid, rules: dict[tuple[tuple[int, ...], ...], dict[tuple[int, int], int]]) -> Grid:
        h, w = grid_dims(g)
        seeds = _extract_seeds(g)
        if not seeds:
            return g
        out = [list(row) for row in g]
        for rc, cc, shape_sig, rcols in seeds:
            st = rules.get(shape_sig)
            if not st:
                continue
            for (dr, dc), ridx in st.items():
                nr, nc = rc + dr, cc + dc
                if 0 <= nr < h and 0 <= nc < w and ridx < len(rcols):
                    out[nr][nc] = rcols[ridx]
        return tuple(tuple(row) for row in out)

    full_role = _fit_role_stencil(train_pairs)
    if full_role is not None and all(_apply_role_stencil(x, full_role) == y for x, y in train_pairs):
        # Leave-one-out check whenever all seed shapes appear in >=2 pairs
        loo_ok = True
        for i in range(len(train_pairs)):
            sub_r = _fit_role_stencil([p for j, p in enumerate(train_pairs) if j != i])
            if sub_r is None or _apply_role_stencil(train_pairs[i][0], sub_r) != train_pairs[i][1]:
                loo_ok = False
                break
        if loo_ok:
            return lambda g, _r=full_role: _apply_role_stencil(g, _r)

    # Mode 2: Exact-color 1x1 seed -> fixed `(dr, dc) -> color` stamp (radius `rad = 1` + LOO validation!)
    def _fit_color_stencil(pairs: Sequence[tuple[Grid, Grid]]) -> dict[int, dict[tuple[int, int], int]] | None:
        rules_c: dict[int, dict[tuple[int, int], int]] = {}
        for x, y in pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            seeds = _extract_seeds(x)
            if not seeds or any(len(rc_t) != 1 or sh != ((0,),) for _, _, sh, rc_t in seeds):
                return None
            for rc, cc, _sh, rcols in seeds:
                scol = rcols[0]
                st = rules_c.setdefault(scol, {})
                for dr in range(-1, 2):
                    for dc in range(-1, 2):
                        nr, nc = rc + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and y[nr][nc] != x[nr][nc]:
                            yv = y[nr][nc]
                            if yv == bg:
                                return None
                            if (dr, dc) in st and st[(dr, dc)] != yv:
                                return None
                            st[(dr, dc)] = yv
        return rules_c if any(rules_c.values()) else None

    def _apply_color_stencil(g: Grid, rules_c: dict[int, dict[tuple[int, int], int]]) -> Grid:
        h, w = grid_dims(g)
        seeds = _extract_seeds(g)
        if not seeds:
            return g
        out = [list(row) for row in g]
        for rc, cc, sh, rcols in seeds:
            if sh != ((0,),) or len(rcols) != 1:
                continue
            st = rules_c.get(rcols[0])
            if not st:
                continue
            for (dr, dc), cv in st.items():
                nr, nc = rc + dr, cc + dc
                if 0 <= nr < h and 0 <= nc < w:
                    out[nr][nc] = cv
        return tuple(tuple(row) for row in out)

    full_col = _fit_color_stencil(train_pairs)
    if full_col is not None and all(_apply_color_stencil(x, full_col) == y for x, y in train_pairs):
        loo_c_ok = True
        for i in range(len(train_pairs)):
            sub_c = _fit_color_stencil([p for j, p in enumerate(train_pairs) if j != i])
            if sub_c is None or _apply_color_stencil(train_pairs[i][0], sub_c) != train_pairs[i][1]:
                loo_c_ok = False
                break
        if loo_c_ok:
            return lambda g, _rc=full_col: _apply_color_stencil(g, _rc)
    return None


def induce_panel_lattice_microtile(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Select an extremal divider panel (`argmin`/`argmax` non-bg cells or colors) and upscale it over the panel lattice."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    for crit in ("MIN_NONBG", "MAX_NONBG", "MIN_COLORS", "MAX_COLORS"):
        def _run_panel_zoom(g: Grid, _cr: str = crit) -> Grid:
            div_c, panels = detect_divider_panels(g)
            if div_c is None or not panels:
                return g
            nr, nc = len(panels), len(panels[0])
            ph, pw = grid_dims(panels[0][0])
            if (ph, pw) != (nr, nc):
                return g
            bg = bg_color_of(g)
            scored_p: list[tuple[int, Grid]] = []
            for r in range(nr):
                for c in range(nc):
                    p = panels[r][c]
                    nonbg_vals = [v for row in p for v in row if v != bg and v != div_c]
                    if not nonbg_vals:
                        continue
                    val = len(nonbg_vals) if "NONBG" in _cr else len(set(nonbg_vals))
                    scored_p.append((val, p))
            if not scored_p:
                return g
            scored_p.sort(key=lambda kv: kv[0], reverse=("MAX" in _cr))
            # Require strict unique winner to prevent ambiguity
            if len(scored_p) >= 2 and scored_p[0][0] == scored_p[1][0]:
                return g
            chosen_p = scored_p[0][1]
            # Reconstruct full grid keeping divider lines intact and filling panel (r, c) with chosen_p[r][c]
            h, w = grid_dims(g)
            div_rows = [r for r in range(h) if all(g[r][c] == div_c for c in range(w))]
            div_cols = [c for c in range(w) if all(g[r][c] == div_c for r in range(h))]
            r_spans = []
            st = 0
            for r in div_rows + [h]:
                if r > st:
                    r_spans.append((st, r))
                st = r + 1
            c_spans = []
            st = 0
            for c in div_cols + [w]:
                if c > st:
                    c_spans.append((st, c))
                st = c + 1
            out = [list(row) for row in g]
            for pr, (r0, r1) in enumerate(r_spans):
                for pc, (c0, c1) in enumerate(c_spans):
                    fill_v = chosen_p[pr][pc]
                    for rr in range(r0, r1):
                        for cc in range(c0, c1):
                            out[rr][cc] = fill_v
            return tuple(tuple(row) for row in out)

        if all(_run_panel_zoom(x) == y for x, y in train_pairs):
            return _run_panel_zoom
    return None


def induce_relational_object_query(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Relational Gestalt selection query `sigma_{phi}(O)` with strict unique-extremum verification."""
    if len(train_pairs) < 2:
        return None
    same_dims = all(grid_dims(x) == grid_dims(y) for x, y in train_pairs)
    d4_list: tuple[Callable[[Grid], Grid], ...] = (
        op_identity, op_rot90, op_rot180, op_rot270, op_flip_h, op_flip_v, op_transpose,
    )

    def _obj_features(objs: Sequence[GridObject], bg: int) -> list[dict[str, float]]:
        col_cnt = Counter(o.color for o in objs)
        mask_cnt = Counter(
            tuple(tuple(1 if v != bg else 0 for v in row) for row in o.subgrid)
            for o in objs
        )
        feats: list[dict[str, float]] = []
        for o in objs:
            r0, c0, r1, c1 = o.bbox
            bh, bw = r1 - r0 + 1, c1 - c0 + 1
            b_area = max(1, bh * bw)
            sub = o.subgrid
            sym_s = float(int(sub == op_flip_h(sub)) + int(sub == op_flip_v(sub)) + int(sub == op_rot180(sub)))
            mask_k = tuple(tuple(1 if v != bg else 0 for v in row) for row in sub)
            feats.append({
                "area": float(o.area),
                "neg_area": float(-o.area),
                "holes": float(o.n_holes),
                "n_colors": float(o.n_colors),
                "neg_n_colors": float(-o.n_colors),
                "hollow_def": float(b_area - o.area),
                "solid_ratio": float(o.area) / float(b_area),
                "sym": sym_s,
                "asym": -sym_s,
                "uniq_color": -float(col_cnt[o.color]),
                "uniq_mask": -float(mask_cnt[mask_k]),
            })
        return feats

    feat_keys = (
        "area", "neg_area", "holes", "n_colors", "neg_n_colors",
        "hollow_def", "solid_ratio", "sym", "asym", "uniq_color", "uniq_mask",
    )
    modes = ("ISOLATE", "ERASE", "CROP") if same_dims else ("CROP",)

    for c8 in (False, True):
        for sc in (True, False):
            # Pre-extract objects + features on train inputs once per (c8, sc)!
            tr_data: list[tuple[Grid, int, tuple[GridObject, ...], list[dict[str, float]], Grid]] = []
            ok_extract = True
            for x, y in train_pairs:
                bx = bg_color_of(x)
                objs_x = extract_objects(x, bg=bx, conn8=c8, same_color=sc)
                if len(objs_x) < 2:
                    ok_extract = False
                    break
                tr_data.append((x, bx, objs_x, _obj_features(objs_x, bx), y))
            if not ok_extract:
                continue

            for fkey in feat_keys:
                # Require strict unique maximum on EVERY training grid (prevents arbitrary tie-break overfit!)
                sel_indices: list[int] = []
                unique_ok = True
                for _x, _bx, objs_x, flist, _y in tr_data:
                    vals = [fd[fkey] for fd in flist]
                    top_v = max(vals)
                    winners = [ idx_o for idx_o, v in enumerate(vals) if abs(v - top_v) <= 1e-9 ]
                    if len(winners) != 1:
                        unique_ok = False
                        break
                    sel_indices.append(winners[0])
                if not unique_ok:
                    continue

                for mode in modes:
                    if mode == "CROP":
                        for d4_fn in d4_list:
                            if all(d4_fn(tr_data[i][2][sel_indices[i]].subgrid) == tr_data[i][4] for i in range(len(tr_data))):
                                def _exec_crop(
                                    g: Grid,
                                    _c8: bool = c8,
                                    _sc: bool = sc,
                                    _fk: str = fkey,
                                    _d4: Callable[[Grid], Grid] = d4_fn,
                                ) -> Grid:
                                    bg_g = bg_color_of(g)
                                    ob_g = extract_objects(g, bg=bg_g, conn8=_c8, same_color=_sc)
                                    if not ob_g:
                                        return g
                                    fl_g = _obj_features(ob_g, bg_g)
                                    best_i = max(range(len(ob_g)), key=lambda idx: fl_g[idx][_fk])
                                    return _d4(ob_g[best_i].subgrid)
                                return _exec_crop
                    elif mode == "ISOLATE":
                        match_iso = True
                        for i, (x, bx, objs_x, _fl, y) in enumerate(tr_data):
                            h_x, w_x = grid_dims(x)
                            keep = set(objs_x[sel_indices[i]].cells)
                            cand_g = tuple(
                                tuple(x[r][c] if (r, c) in keep else bx for c in range(w_x))
                                for r in range(h_x)
                            )
                            if cand_g != y:
                                match_iso = False
                                break
                        if match_iso:
                            def _exec_iso(g: Grid, _c8: bool = c8, _sc: bool = sc, _fk: str = fkey) -> Grid:
                                bg_g = bg_color_of(g)
                                ob_g = extract_objects(g, bg=bg_g, conn8=_c8, same_color=_sc)
                                if not ob_g:
                                    return g
                                fl_g = _obj_features(ob_g, bg_g)
                                best_i = max(range(len(ob_g)), key=lambda idx: fl_g[idx][_fk])
                                keep_s = set(ob_g[best_i].cells)
                                hg, wg = grid_dims(g)
                                return tuple(
                                    tuple(g[r][c] if (r, c) in keep_s else bg_g for c in range(wg))
                                    for r in range(hg)
                                )
                            return _exec_iso
                    elif mode == "ERASE":
                        match_er = True
                        for i, (x, bx, objs_x, _fl, y) in enumerate(tr_data):
                            h_x, w_x = grid_dims(x)
                            drop = set(objs_x[sel_indices[i]].cells)
                            cand_g = tuple(
                                tuple(bx if (r, c) in drop else x[r][c] for c in range(w_x))
                                for r in range(h_x)
                            )
                            if cand_g != y:
                                match_er = False
                                break
                        if match_er:
                            def _exec_er(g: Grid, _c8: bool = c8, _sc: bool = sc, _fk: str = fkey) -> Grid:
                                bg_g = bg_color_of(g)
                                ob_g = extract_objects(g, bg=bg_g, conn8=_c8, same_color=_sc)
                                if not ob_g:
                                    return g
                                fl_g = _obj_features(ob_g, bg_g)
                                best_i = max(range(len(ob_g)), key=lambda idx: fl_g[idx][_fk])
                                drop_s = set(ob_g[best_i].cells)
                                hg, wg = grid_dims(g)
                                return tuple(
                                    tuple(bg_g if (r, c) in drop_s else g[r][c] for c in range(wg))
                                    for r in range(hg)
                                )
                            return _exec_er
    return None


def induce_object_packing_concatenation(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """1D horizontal/vertical flush concatenation of disconnected foreground objects sorted by Gestalt key."""
    if len(train_pairs) < 2:
        return None
    sort_specs: tuple[tuple[str, Callable[[GridObject], tuple[Any, ...]]], ...] = (
        ("col_asc", lambda o: (o.bbox[1], o.bbox[0])),
        ("row_asc", lambda o: (o.bbox[0], o.bbox[1])),
        ("area_asc", lambda o: (o.area, o.bbox[0], o.bbox[1])),
        ("area_desc", lambda o: (-o.area, o.bbox[0], o.bbox[1])),
        ("holes_asc", lambda o: (o.n_holes, o.area, o.bbox[1])),
    )
    for c8 in (True, False):
        for sc in (False, True):
            for axis in ("H", "V"):
                for _sname, skey in sort_specs:
                    def _pack_fn(
                        g: Grid,
                        _c8: bool = c8,
                        _sc: bool = sc,
                        _ax: str = axis,
                        _sk: Callable[[GridObject], tuple[Any, ...]] = skey,
                    ) -> Grid:
                        bg_g = bg_color_of(g)
                        objs = sorted(extract_objects(g, bg=bg_g, conn8=_c8, same_color=_sc), key=_sk)
                        if not objs:
                            return g
                        subs = [o.subgrid for o in objs]
                        if _ax == "H":
                            out_h = max(len(s) for s in subs)
                            out_w = sum(len(s[0]) for s in subs)
                            canvas = [[bg_g] * out_w for _ in range(out_h)]
                            cur_c = 0
                            for s in subs:
                                sh, sw = len(s), len(s[0])
                                for rr in range(sh):
                                    for cc in range(sw):
                                        canvas[rr][cur_c + cc] = s[rr][cc]
                                cur_c += sw
                            return tuple(tuple(row) for row in canvas)
                        else:
                            out_h = sum(len(s) for s in subs)
                            out_w = max(len(s[0]) for s in subs)
                            canvas = [[bg_g] * out_w for _ in range(out_h)]
                            cur_r = 0
                            for s in subs:
                                sh, sw = len(s), len(s[0])
                                for rr in range(sh):
                                    for cc in range(sw):
                                        canvas[cur_r + rr][cc] = s[rr][cc]
                                cur_r += sh
                            return tuple(tuple(row) for row in canvas)

                    ok_all = True
                    for x, y in train_pairs:
                        bx = bg_color_of(x)
                        objs_x = extract_objects(x, bg=bx, conn8=c8, same_color=sc)
                        if len(objs_x) < 2:
                            ok_all = False
                            break
                        if _pack_fn(x) != y:
                            ok_all = False
                            break
                    if ok_all:
                        return _pack_fn
    return None


def _eval_local_bbox_morphism(sub: Grid, bg: int, mode: str) -> Grid:
    """Evaluate a pure local geometric/topological morphism inside an object's bounding-box subgrid."""
    sh, sw = grid_dims(sub)
    if mode == "ID":
        return sub
    if mode == "DELETE":
        return tuple(tuple(bg for _ in row) for row in sub)
    if mode == "FLIP_H":
        return op_flip_h(sub)
    if mode == "FLIP_V":
        return op_flip_v(sub)
    if mode == "ROT180":
        return op_rot180(sub)
    if mode == "ROT90_SQ":
        return op_rot90(sub) if sh == sw else sub
    if mode == "ROT270_SQ":
        return op_rot270(sub) if sh == sw else sub
    if mode == "TRANSPOSE_SQ":
        return op_transpose(sub) if sh == sw else sub
    if mode == "SYM_H":
        return op_complete_symmetry(sub, "H")
    if mode == "SYM_V":
        return op_complete_symmetry(sub, "V")
    if mode == "SYM_HV":
        return op_complete_symmetry(sub, "HV")
    if mode == "SYM_ROT180":
        return op_complete_symmetry(sub, "ROT180")
    if mode == "FILL_HOLES_OWN":
        return op_fill_holes(sub)
    non_bg = [v for row in sub for v in row if v != bg]
    dom_c = Counter(non_bg).most_common(1)[0][0] if non_bg else bg
    if mode == "FILL_SOLID":
        return tuple(tuple(dom_c for _ in range(sw)) for _ in range(sh))
    if mode == "HOLLOW_BBOX":
        return tuple(
            tuple(sub[r][c] if (r in (0, sh - 1) or c in (0, sw - 1)) else bg for c in range(sw))
            for r in range(sh)
        )
    if mode == "INVERT_BBOX":
        return tuple(tuple(dom_c if v == bg else bg for v in row) for row in sub)
    if mode.startswith("RECOLOR_"):
        fc = int(mode.split("_")[1])
        return tuple(tuple(fc if v != bg else bg for v in row) for row in sub)
    if mode.startswith("FILL_HOLES_"):
        fc = int(mode.split("_")[2])
        return op_fill_holes(sub, fc)
    if mode.startswith("FILL_BG_"):
        fc = int(mode.split("_")[2])
        return tuple(tuple(fc if v == bg else v for v in row) for row in sub)
    return sub


def _scene_graph_object_predicates(objs: Sequence[GridObject], h: int, w: int, bg: int) -> list[dict[str, bool]]:
    """Compute universal relational Gestalt scene-graph predicates `phi(o, G)` for every object `o in G`."""
    if not objs:
        return []
    areas = [o.area for o in objs]
    max_a, min_a = max(areas), min(areas)
    area_cnt = Counter(areas)
    col_cnt = Counter(o.color for o in objs)
    maj_col = col_cnt.most_common(1)[0][0]
    shape_masks = [
        tuple(tuple(1 if v != bg else 0 for v in row) for row in o.subgrid)
        for o in objs
    ]
    shape_cnt = Counter(shape_masks)
    out: list[dict[str, bool]] = []
    for idx, o in enumerate(objs):
        r0, c0, r1, c1 = o.bbox
        bh, bw = r1 - r0 + 1, c1 - c0 + 1
        sym_h = op_flip_h(o.subgrid) == o.subgrid
        sym_v = op_flip_v(o.subgrid) == o.subgrid
        sym_r = op_rot180(o.subgrid) == o.subgrid
        out.append({
            "HAS_HOLES": o.n_holes > 0,
            "IS_MAX_AREA": o.area == max_a and max_a > min_a,
            "IS_MIN_AREA": o.area == min_a and max_a > min_a,
            "IS_UNIQUE_AREA": area_cnt[o.area] == 1,
            "IS_UNIQUE_COLOR": col_cnt[o.color] == 1,
            "IS_MAJ_COLOR": o.color == maj_col and len(col_cnt) > 1,
            "IS_UNIQUE_SHAPE": shape_cnt[shape_masks[idx]] == 1,
            "IS_REPEATED_SHAPE": shape_cnt[shape_masks[idx]] > 1,
            "IS_SYM_H": sym_h,
            "IS_SYM_V": sym_v,
            "IS_SYM_ANY": sym_h or sym_v or sym_r,
            "IS_SOLID_RECT": o.area == bh * bw,
            "IS_SQUARE_BBOX": bh == bw,
            "IS_MULTICOLOR": o.n_colors > 1,
            "TOUCHES_BORDER": r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1,
        })
    return out


def induce_bipartite_scene_graph_dpo(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce unconditional (`forall o: tau(o)`) or conditional (`forall o: if phi(o, G) then tau1(o) else tau2(o)`)
    per-object scene-graph rewrite rules in O(N_objects) via exact morphism-set intersection."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    extra_colors = sorted({v for _, y in train_pairs for r in y for v in r} - {0})[:5]
    base_modes = [
        "ID", "DELETE", "FLIP_H", "FLIP_V", "ROT180", "ROT90_SQ", "ROT270_SQ", "TRANSPOSE_SQ",
        "SYM_H", "SYM_V", "SYM_HV", "SYM_ROT180", "FILL_HOLES_OWN", "FILL_SOLID", "HOLLOW_BBOX", "INVERT_BBOX",
    ]
    for fc in extra_colors:
        base_modes.extend([f"RECOLOR_{fc}", f"FILL_HOLES_{fc}", f"FILL_BG_{fc}"])

    for c8, sc in ((False, True), (True, True), (True, False)):
        pair_records: list[tuple[list[set[str]], list[dict[str, bool]]]] = []
        valid_seg = True
        for x, y in train_pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            objs = extract_objects(x, bg=bg, conn8=c8, same_color=sc)
            if not (1 <= len(objs) <= 28):
                valid_seg = False
                break
            # Check pairwise bbox disjointness & zero residual outside object bboxes
            covered = [[False] * w for _ in range(h)]
            overlap = False
            for o in objs:
                r0, c0, r1, c1 = o.bbox
                for rr in range(r0, r1 + 1):
                    for cc in range(c0, c1 + 1):
                        if covered[rr][cc]:
                            overlap = True
                            break
                        covered[rr][cc] = True
                    if overlap:
                        break
                if overlap:
                    break
            if overlap:
                valid_seg = False
                break
            if any(x[rr][cc] != y[rr][cc] for rr in range(h) for cc in range(w) if not covered[rr][cc]):
                valid_seg = False
                break

            obj_morph_sets: list[set[str]] = []
            for o in objs:
                r0, c0, r1, c1 = o.bbox
                target_patch = tuple(tuple(y[rr][cc] for cc in range(c0, c1 + 1)) for rr in range(r0, r1 + 1))
                if o.subgrid == target_patch:
                    matched_m = {"ID"}
                    if op_flip_h(o.subgrid) == o.subgrid:
                        matched_m.update(("FLIP_H", "SYM_H"))
                    if op_flip_v(o.subgrid) == o.subgrid:
                        matched_m.update(("FLIP_V", "SYM_V"))
                else:
                    matched_m = {
                        m for m in base_modes
                        if m != "ID"
                        and (o.n_holes > 0 or not m.startswith("FILL_HOLES"))
                        and _eval_local_bbox_morphism(o.subgrid, bg, m) == target_patch
                    }
                if not matched_m:
                    valid_seg = False
                    break
                obj_morph_sets.append(matched_m)
            if not valid_seg:
                break
            preds_list = _scene_graph_object_predicates(objs, h, w, bg)
            pair_records.append((obj_morph_sets, preds_list))

        if not valid_seg or not pair_records:
            continue

        # 1. Unconditional Per-Object Rule: `forall o in G: tau(o)`
        common_all = set(base_modes)
        for m_sets, _ in pair_records:
            for ms in m_sets:
                common_all &= ms
        common_all.discard("ID")
        if common_all:
            chosen_u = sorted(common_all, key=lambda s: base_modes.index(s))[0]

            def _apply_uncond(g: Grid, _c8: bool = c8, _sc: bool = sc, _m: str = chosen_u) -> Grid:
                bg_g = bg_color_of(g)
                canvas = [list(row) for row in g]
                for o in extract_objects(g, bg=bg_g, conn8=_c8, same_color=_sc):
                    r0, c0, r1, c1 = o.bbox
                    patch = _eval_local_bbox_morphism(o.subgrid, bg_g, _m)
                    for dr in range(r1 - r0 + 1):
                        for dc in range(c1 - c0 + 1):
                            canvas[r0 + dr][c0 + dc] = patch[dr][dc]
                return tuple(tuple(row) for row in canvas)

            if all(_apply_uncond(x) == y for x, y in train_pairs):
                return _apply_uncond

        # 2. Conditional Scene-Graph Rule: `forall o in G: if phi(o, G) then tau1(o) else tau2(o)`
        pred_names = list(pair_records[0][1][0].keys())
        for p_nm in pred_names:
            t_true = set(base_modes)
            t_false = set(base_modes)
            n_true = n_false = 0
            for m_sets, p_dicts in pair_records:
                for ms, pd in zip(m_sets, p_dicts):
                    if pd[p_nm]:
                        t_true &= ms
                        n_true += 1
                    else:
                        t_false &= ms
                        n_false += 1
            if n_true == 0 or n_false == 0 or not t_true or not t_false:
                continue
            m1 = sorted(t_true, key=lambda s: base_modes.index(s))[0]
            m2 = sorted(t_false, key=lambda s: base_modes.index(s))[0]
            if m1 == m2:
                if len(t_true) > 1:
                    m1 = sorted(t_true - {m2}, key=lambda s: base_modes.index(s))[0]
                elif len(t_false) > 1:
                    m2 = sorted(t_false - {m1}, key=lambda s: base_modes.index(s))[0]
                else:
                    continue

            def _apply_cond(
                g: Grid,
                _c8: bool = c8,
                _sc: bool = sc,
                _pn: str = p_nm,
                _m1: str = m1,
                _m2: str = m2,
            ) -> Grid:
                gh, gw = grid_dims(g)
                bg_g = bg_color_of(g)
                objs_g = extract_objects(g, bg=bg_g, conn8=_c8, same_color=_sc)
                if not objs_g:
                    return g
                p_list = _scene_graph_object_predicates(objs_g, gh, gw, bg_g)
                canvas = [list(row) for row in g]
                for o, pd in zip(objs_g, p_list):
                    r0, c0, r1, c1 = o.bbox
                    chosen_m = _m1 if pd[_pn] else _m2
                    patch = _eval_local_bbox_morphism(o.subgrid, bg_g, chosen_m)
                    for dr in range(r1 - r0 + 1):
                        for dc in range(c1 - c0 + 1):
                            canvas[r0 + dr][c0 + dc] = patch[dr][dc]
                return tuple(tuple(row) for row in canvas)

            if all(_apply_cond(x) == y for x, y in train_pairs):
                return _apply_cond
    return None


def induce_keypoint_d4_template_registration(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Register a multi-color prototype sprite across `D4` orientations onto matching keypoint markers."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    d4_fns: tuple[Callable[[Grid], Grid], ...] = (
        op_identity, op_rot90, op_rot180, op_rot270, op_flip_h, op_flip_v, op_transpose, op_anti_transpose
    )

    for keep_tmpl in (True, False):
        for allow_d4 in (False, True):
            def _stamp_d4(g: Grid, _keep: bool = keep_tmpl, _d4: bool = allow_d4) -> Grid:
                h, w = grid_dims(g)
                bg = bg_color_of(g)
                objs = extract_objects(g, bg=bg, conn8=True, same_color=False)
                if len(objs) < 2:
                    return g
                objs_sorted = sorted(objs, key=lambda o: (-o.n_colors, -o.area))
                tmpl = objs_sorted[0]
                if tmpl.n_colors < 2 or not (3 <= tmpl.area <= 48):
                    return g
                markers = [o for o in objs if o is not tmpl and o.area < tmpl.area]
                if not (1 <= len(markers) <= 10):
                    return g
                variants = [fn(tmpl.subgrid) for fn in (d4_fns if _d4 else (op_identity,))]
                canvas = [[bg] * w for _ in range(h)]
                if _keep:
                    for r, c in tmpl.cells:
                        canvas[r][c] = g[r][c]
                for mk in markers:
                    mk_pts = [(r, c, g[r][c]) for r, c in mk.cells]
                    stamped = False
                    for v_sub in variants:
                        vh, vw = grid_dims(v_sub)
                        # Align first marker pixel `(mr0, mc0, mcol0)` with matching color in `v_sub`
                        mr0, mc0, mcol0 = mk_pts[0]
                        for vr in range(vh):
                            if stamped:
                                break
                            for vc in range(vw):
                                if v_sub[vr][vc] != mcol0:
                                    continue
                                tr, tc = mr0 - vr, mc0 - vc
                                if all(
                                    0 <= mr - tr < vh and 0 <= mc - tc < vw and v_sub[mr - tr][mc - tc] == mcol
                                    for mr, mc, mcol in mk_pts
                                ):
                                    for rr in range(vh):
                                        for cc in range(vw):
                                            if v_sub[rr][cc] != bg and 0 <= tr + rr < h and 0 <= tc + cc < w:
                                                canvas[tr + rr][tc + cc] = v_sub[rr][cc]
                                    stamped = True
                                    break
                        if stamped:
                            break
                    if not stamped:
                        for r, c, col in mk_pts:
                            canvas[r][c] = col
                return tuple(tuple(row) for row in canvas)

            if all(_stamp_d4(x) == y for x, y in train_pairs):
                return _stamp_d4
    return None


def induce_contextual_attractor_or_pointer_physics(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """In-Grid Contextual Control Physics (ARC-2 law):
    1) Colored border strip on (N, S, E, W) pulls matching-color (or all) interior pixels/objects toward that border.
    2) Two-color (body + 1-pixel directional pointer) sprites shoot a ray or slide along the pointer vector.
    """
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    # Law 1: Colored border attractor gravity (per-pixel or whole-object slide toward matching-color border strip)
    for match_color_only in (True, False):
        def _border_grav(g: Grid, _mc: bool = match_color_only) -> Grid:
            h, w = grid_dims(g)
            if h < 4 or w < 4:
                return g
            bg = bg_color_of(g)
            # Detect uniform or dominant (>50%) non-bg border edges
            edges: list[tuple[str, int]] = []
            top_c = Counter(g[0][c] for c in range(w) if g[0][c] != bg)
            if top_c and top_c.most_common(1)[0][1] >= max(2, w // 2):
                edges.append(("N", top_c.most_common(1)[0][0]))
            bot_c = Counter(g[h - 1][c] for c in range(w) if g[h - 1][c] != bg)
            if bot_c and bot_c.most_common(1)[0][1] >= max(2, w // 2):
                edges.append(("S", bot_c.most_common(1)[0][0]))
            left_c = Counter(g[r][0] for r in range(h) if g[r][0] != bg)
            if left_c and left_c.most_common(1)[0][1] >= max(2, h // 2):
                edges.append(("W", left_c.most_common(1)[0][0]))
            right_c = Counter(g[r][w - 1] for r in range(h) if g[r][w - 1] != bg)
            if right_c and right_c.most_common(1)[0][1] >= max(2, h // 2):
                edges.append(("E", right_c.most_common(1)[0][0]))
            if not edges:
                return g
            canvas = [list(row) for row in g]
            border_coords = (
                {(0, c) for d, _ in edges if d == "N" for c in range(w) if g[0][c] != bg}
                | {(h - 1, c) for d, _ in edges if d == "S" for c in range(w) if g[h - 1][c] != bg}
                | {(r, 0) for d, _ in edges if d == "W" for r in range(h) if g[r][0] != bg}
                | {(r, w - 1) for d, _ in edges if d == "E" for r in range(h) if g[r][w - 1] != bg}
            )
            objs = [
                o for o in extract_objects(g, bg=bg, conn8=False, same_color=True)
                if not (set(o.cells) <= border_coords)
            ]
            # Erase mobile objects first, then slide each toward its matching border!
            edge_map = {ec: ed for ed, ec in edges}
            default_dir = edges[0][0] if len(edges) == 1 else None
            moving: list[tuple[GridObject, str]] = []
            for o in objs:
                d_use = edge_map.get(o.color) if _mc else (edge_map.get(o.color) or default_dir)
                if d_use is not None:
                    moving.append((o, d_use))
                    for r, c in o.cells:
                        if (r, c) not in border_coords:
                            canvas[r][c] = bg
            vec_map = {"N": (-1, 0), "S": (1, 0), "W": (0, -1), "E": (0, 1)}
            # Sort objects closest to target border first so stacking works cleanly
            for o, d_use in sorted(
                moving,
                key=lambda it: (
                    it[0].bbox[0] if it[1] == "N" else
                    -it[0].bbox[2] if it[1] == "S" else
                    it[0].bbox[1] if it[1] == "W" else
                    -it[0].bbox[3]
                ),
            ):
                dr, dc = vec_map[d_use]
                pts = [(r, c, g[r][c]) for r, c in o.cells if (r, c) not in border_coords]
                step = 0
                while True:
                    nxt = [(r + (step + 1) * dr, c + (step + 1) * dc) for r, c, _ in pts]
                    if all(0 <= nr < h and 0 <= nc < w and canvas[nr][nc] == bg for nr, nc in nxt):
                        step += 1
                    else:
                        break
                for r, c, col in pts:
                    canvas[r + step * dr][c + step * dc] = col
            return tuple(tuple(row) for row in canvas)

        if all(_border_grav(x) == y for x, y in train_pairs):
            return _border_grav

    # Law 2: 2-color Sprite with 1-pixel directional pointer shoots ray of pointer (or body) color!
    for use_ptr_color in (True, False):
        def _pointer_ray(g: Grid, _upc: bool = use_ptr_color) -> Grid:
            h, w = grid_dims(g)
            bg = bg_color_of(g)
            objs = extract_objects(g, bg=bg, conn8=True, same_color=False)
            if not (1 <= len(objs) <= 16):
                return g
            canvas = [list(row) for row in g]
            changed = False
            for o in objs:
                if o.n_colors != 2 or o.area < 3:
                    continue
                cnt = Counter(g[r][c] for r, c in o.cells)
                (c_maj, n_maj), (c_min, n_min) = cnt.most_common(2)
                if n_min != 1 or n_maj < 2:
                    continue
                pr, pc = next((r, c) for r, c in o.cells if g[r][c] == c_min)
                body_pts = [(r, c) for r, c in o.cells if g[r][c] == c_maj]
                avg_r = sum(r for r, _ in body_pts) / len(body_pts)
                avg_c = sum(c for _, c in body_pts) / len(body_pts)
                dr = 0 if abs(pr - avg_r) < 0.35 else (1 if pr > avg_r else -1)
                dc = 0 if abs(pc - avg_c) < 0.35 else (1 if pc > avg_c else -1)
                if dr == 0 and dc == 0:
                    continue
                ray_c = c_min if _upc else c_maj
                cr, cc = pr + dr, pc + dc
                while 0 <= cr < h and 0 <= cc < w and canvas[cr][cc] == bg:
                    canvas[cr][cc] = ray_c
                    changed = True
                    cr += dr
                    cc += dc
            return tuple(tuple(row) for row in canvas) if changed else g

        if all(_pointer_ray(x) == y for x, y in train_pairs):
            return _pointer_ray
    return None


def _symmetry_score_grid(g: Grid) -> int:
    """Count exact reflection/180-rotation symmetries (0..3) of subgrid `g`."""
    s = 0
    if g == op_flip_h(g):
        s += 1
    if g == op_flip_v(g):
        s += 1
    if g == op_rot180(g):
        s += 1
    return s


def induce_joint_multiparser_delta_correspondence(
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> Callable[[Grid], Grid] | None:
    """Joint Multi-Hypothesis Gestalt Parser (`4-mono`, `8-mono`, `8-multicolor`) -> Delta-G Object Transform.

    Implements the FairlySymbolic / ARCANA joint scene-parser + bipartite correspondence principle:
      - Searches parser hypotheses `(conn8, same_color)` jointly with object-level selector / harmonizer laws,
      - Verified by Leave-One-Out (`LOO`) holdout pair generalization when `len(train_pairs) >= 3`.
    """
    if not train_pairs:
        return None
    parser_hypotheses: tuple[tuple[bool, bool], ...] = (
        (True, False),   # 8-connected multicolor composite sprites
        (True, True),    # 8-connected monochromatic shapes (diagonals connected)
        (False, True),   # 4-connected monochromatic shapes
    )

    # Law 1: Same-dimension Multicolor Composite Object Color Harmonization / Involution (`8-conn` or `4-conn` multicolor)
    if all(grid_dims(x) == grid_dims(y) and x != y for x, y in train_pairs):
        for conn8_h in (True, False):
            for mode_h in ("MIN_TO_MAJ", "MAJ_TO_MIN", "SWAP_2COL"):
                def _harmonize(g: Grid, _c8: bool = conn8_h, _md: str = mode_h) -> Grid:
                    bg = bg_color_of(g)
                    objs = extract_objects(g, bg=bg, conn8=_c8, same_color=False)
                    if not (1 <= len(objs) <= 24):
                        return g
                    canvas = [list(row) for row in g]
                    changed = False
                    for o in objs:
                        if o.n_colors != 2 or o.area < 2:
                            continue
                        cnt = Counter(g[r][c] for r, c in o.cells)
                        (c_maj, n_maj), (c_min, n_min) = cnt.most_common(2)
                        if _md in ("MIN_TO_MAJ", "MAJ_TO_MIN") and n_maj == n_min:
                            continue
                        for r, c in o.cells:
                            orig_v = g[r][c]
                            if _md == "MIN_TO_MAJ":
                                nv = c_maj
                            elif _md == "MAJ_TO_MIN":
                                nv = c_min
                            else:
                                nv = c_min if orig_v == c_maj else c_maj
                            if nv != orig_v:
                                canvas[r][c] = nv
                                changed = True
                    return tuple(tuple(row) for row in canvas) if changed else g

                if all(_harmonize(x) == y for x, y in train_pairs):
                    return _harmonize

    # Law 2: Dimension-Reducing Joint Multi-Parser Invariant Object Selection (`crop` under learned parser hypothesis)
    if all(
        grid_dims(y)[0] <= grid_dims(x)[0] and grid_dims(y)[1] <= grid_dims(x)[1] and grid_dims(x) != grid_dims(y)
        for x, y in train_pairs
    ):
        selectors: tuple[tuple[str, Callable[[list[GridObject]], GridObject | None]], ...] = (
            ("MAX_SYM", lambda obs: max(obs, key=lambda o: (_symmetry_score_grid(o.subgrid), o.area)) if obs else None),
            ("MIN_SYM", lambda obs: min(obs, key=lambda o: (_symmetry_score_grid(o.subgrid), -o.area)) if obs else None),
            ("MAX_NCOLORS", lambda obs: max(obs, key=lambda o: (o.n_colors, o.area)) if obs else None),
            ("MAX_AREA_C8", lambda obs: max(obs, key=lambda o: o.area) if obs else None),
            ("MIN_AREA_GT1", lambda obs: min((o for o in obs if o.area > 1), key=lambda o: o.area, default=None)),
            ("MAX_HOLES", lambda obs: max(obs, key=lambda o: (o.n_holes, o.area)) if any(o.n_holes > 0 for o in obs) else None),
            (
                "UNIQUE_AREA",
                lambda obs: next(
                    (o for o in obs if sum(1 for q in obs if q.area == o.area) == 1),
                    None,
                ),
            ),
        )
        for conn8_p, same_col_p in parser_hypotheses:
            for _sel_nm, sel_fn in selectors:
                def _crop_sel(
                    g: Grid,
                    _c8: bool = conn8_p,
                    _sc: bool = same_col_p,
                    _sf: Callable[[list[GridObject]], GridObject | None] = sel_fn,
                ) -> Grid:
                    bg = bg_color_of(g)
                    objs = extract_objects(g, bg=bg, conn8=_c8, same_color=_sc)
                    chosen = _sf(objs)
                    return chosen.subgrid if chosen is not None else g

                if all(_crop_sel(x) == y for x, y in train_pairs):
                    return _crop_sel
    return None


def induce_galois_object_delta_version_space(
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> Callable[[Grid], Grid] | None:
    """Wave-7 Move 3: Task-Local Galois Version-Space Instant Learner over Multi-Parser Scene Graphs.

    Learns a task-local object/panel micro-DSL directly from the training examples in `< 8 ms`:
      - Law A: Object Keep/Delete Filter Version Space (intersects boolean object descriptors across pairs).
      - Law B: Additive Object Halo / Corner / Orthogonal-Ray / Corridor-Bridge Version Space.
      - Law C: Divider-Cell Matrix Homomorphism (`R x C -> 1px` summary) & Outlier-Panel Selector.
      - Law D: Mobile-to-Anchor Contact Docking Translation along cardinal axes.
    """
    if not train_pairs:
        return None
    same_dims = all(grid_dims(x) == grid_dims(y) and x != y for x, y in train_pairs)

    # Law A: Same-dimension Galois Object Keep/Delete Filter Version Space
    if same_dims and all(
        all(y[r][c] in (bg_color_of(x), x[r][c]) for r in range(len(x)) for c in range(len(x[0])))
        for x, y in train_pairs
    ):
        for conn8_p, same_col_p in ((False, True), (True, True), (True, False)):
            candidate_preds: dict[str, Callable[[GridObject, list[GridObject], int, int], bool]] | None = None
            valid_part = True
            for x, y in train_pairs:
                bg = bg_color_of(x)
                h, w = grid_dims(x)
                objs = extract_objects(x, bg=bg, conn8=conn8_p, same_color=same_col_p)
                if not (2 <= len(objs) <= 120):
                    valid_part = False
                    break
                kept: list[GridObject] = []
                deleted: list[GridObject] = []
                for o in objs:
                    all_kept = all(y[r][c] == x[r][c] for r, c in o.cells)
                    all_bg = all(y[r][c] == bg for r, c in o.cells)
                    if all_kept:
                        kept.append(o)
                    elif all_bg:
                        deleted.append(o)
                    else:
                        valid_part = False
                        break
                if not valid_part or not kept or not deleted:
                    valid_part = False
                    break
                max_a = max(o.area for o in objs)
                min_a = min(o.area for o in objs)
                col_freq = Counter(o.color for o in objs)
                shape_freq = Counter(_object_norm_shape(o, bg) for o in objs)
                area_freq = Counter(o.area for o in objs)

                preds_all: dict[str, Callable[[GridObject, list[GridObject], int, int, int], bool]] = {
                    "IS_MAX_AREA": lambda o, obs, hh, ww, b: o.area == max(q.area for q in obs),
                    "IS_NOT_MAX_AREA": lambda o, obs, hh, ww, b: o.area < max(q.area for q in obs),
                    "IS_MIN_AREA": lambda o, obs, hh, ww, b: o.area == min(q.area for q in obs),
                    "IS_NOT_MIN_AREA": lambda o, obs, hh, ww, b: o.area > min(q.area for q in obs),
                    "AREA_GT_1": lambda o, obs, hh, ww, b: o.area > 1,
                    "HAS_HOLES": lambda o, obs, hh, ww, b: o.n_holes > 0,
                    "NO_HOLES": lambda o, obs, hh, ww, b: o.n_holes == 0,
                    "IS_SOLID_RECT": lambda o, obs, hh, ww, b: o.area == o.height * o.width,
                    "NOT_SOLID_RECT": lambda o, obs, hh, ww, b: o.area < o.height * o.width,
                    "IS_SQUARE_BBOX": lambda o, obs, hh, ww, b: o.height == o.width,
                    "IS_SYMMETRIC": lambda o, obs, hh, ww, b: _symmetry_score_grid(o.subgrid) >= 1,
                    "TOUCHES_BORDER": lambda o, obs, hh, ww, b: o.top == 0 or o.left == 0 or o.bottom == hh - 1 or o.right == ww - 1,
                    "INTERIOR_ONLY": lambda o, obs, hh, ww, b: o.top > 0 and o.left > 0 and o.bottom < hh - 1 and o.right < ww - 1,
                    "UNIQUE_COLOR_OBJ": lambda o, obs, hh, ww, b: sum(1 for q in obs if q.color == o.color) == 1,
                    "DUPLICATE_COLOR_OBJ": lambda o, obs, hh, ww, b: sum(1 for q in obs if q.color == o.color) > 1,
                    "UNIQUE_SHAPE_OBJ": lambda o, obs, hh, ww, b: sum(1 for q in obs if _object_norm_shape(q, b) == _object_norm_shape(o, b)) == 1,
                    "DUPLICATE_SHAPE_OBJ": lambda o, obs, hh, ww, b: sum(1 for q in obs if _object_norm_shape(q, b) == _object_norm_shape(o, b)) > 1,
                    "MOST_COMMON_OBJ_COLOR": lambda o, obs, hh, ww, b: sum(1 for q in obs if q.color == o.color) == max(Counter(q.color for q in obs).values()),
                }
                pair_survivors = {
                    p_nm: p_fn
                    for p_nm, p_fn in preds_all.items()
                    if all(p_fn(ko, objs, h, w, bg) for ko in kept) and not any(p_fn(do, objs, h, w, bg) for do in deleted)
                }
                if candidate_preds is None:
                    candidate_preds = pair_survivors
                else:
                    candidate_preds = {k: v for k, v in candidate_preds.items() if k in pair_survivors}
                if not candidate_preds:
                    valid_part = False
                    break
            if valid_part and candidate_preds:
                best_nm = next(iter(candidate_preds))
                best_pred = candidate_preds[best_nm]

                def _apply_filter(
                    g: Grid,
                    _c8: bool = conn8_p,
                    _sc: bool = same_col_p,
                    _pr: Callable[[GridObject, list[GridObject], int, int, int], bool] = best_pred,
                ) -> Grid:
                    bg = bg_color_of(g)
                    hh, ww = grid_dims(g)
                    obs = extract_objects(g, bg=bg, conn8=_c8, same_color=_sc)
                    if not obs:
                        return g
                    out = [[bg] * ww for _ in range(hh)]
                    for o in obs:
                        if _pr(o, obs, hh, ww, bg):
                            for r, c in o.cells:
                                out[r][c] = g[r][c]
                    return tuple(tuple(row) for row in out)

                if all(_apply_filter(x) == y for x, y in train_pairs):
                    return _apply_filter

    # Law B: Additive Bbox-Corridor Bridge & Halo/Corner Stencil Version Space
    if same_dims and all(
        all(x[r][c] in (bg_color_of(x), y[r][c]) for r in range(len(x)) for c in range(len(x[0])))
        for x, y in train_pairs
    ):
        # Determine if added pixels use a single constant color across all pairs or each object's own color
        added_colors_per_pair: list[set[int]] = []
        for x, y in train_pairs:
            ac = {y[r][c] for r in range(len(x)) for c in range(len(x[0])) if y[r][c] != x[r][c]}
            added_colors_per_pair.append(ac)
        const_draw_colors: list[int | None] = [None]  # None = object's own primary color
        common_added = set.intersection(*added_colors_per_pair) if added_colors_per_pair else set()
        if len(common_added) == 1 and all(len(s) == 1 for s in added_colors_per_pair):
            const_draw_colors.insert(0, next(iter(common_added)))

        for dc_opt in const_draw_colors:
            # B1: Wide Aligned Object-Corridor Bridge (connects facing bbox spans of same-color objects on bg cells)
            def _corridor_bridge(g: Grid, _dc: int | None = dc_opt) -> Grid:
                bg = bg_color_of(g)
                hh, ww = grid_dims(g)
                obs = extract_objects(g, bg=bg, conn8=True, same_color=True)
                if not (2 <= len(obs) <= 24):
                    return g
                out = [list(row) for row in g]
                for i in range(len(obs)):
                    for j in range(i + 1, len(obs)):
                        a, b = obs[i], obs[j]
                        if a.color != b.color:
                            continue
                        fill_c = a.color if _dc is None else _dc
                        r_lo, r_hi = max(a.top, b.top), min(a.bottom, b.bottom)
                        if r_lo <= r_hi:
                            c_start, c_end = (a.right + 1, b.left - 1) if a.right < b.left else (b.right + 1, a.left - 1)
                            if 0 <= c_start <= c_end < ww and all(
                                g[rr][cc] == bg for rr in range(r_lo, r_hi + 1) for cc in range(c_start, c_end + 1)
                            ):
                                for rr in range(r_lo, r_hi + 1):
                                    for cc in range(c_start, c_end + 1):
                                        out[rr][cc] = fill_c
                        c_lo, c_hi = max(a.left, b.left), min(a.right, b.right)
                        if c_lo <= c_hi:
                            r_start, r_end = (a.bottom + 1, b.top - 1) if a.bottom < b.top else (b.bottom + 1, a.top - 1)
                            if 0 <= r_start <= r_end < hh and all(
                                g[rr][cc] == bg for rr in range(r_start, r_end + 1) for cc in range(c_lo, c_hi + 1)
                            ):
                                for rr in range(r_start, r_end + 1):
                                    for cc in range(c_lo, c_hi + 1):
                                        out[rr][cc] = fill_c
                return tuple(tuple(row) for row in out)

            if all(_corridor_bridge(x) == y for x, y in train_pairs):
                return _corridor_bridge

            # B2: 1px Exterior Halo / 4-Corner Halo around Objects
            if dc_opt is not None:
                for halo_mode in ("RING8", "RING4", "CORNERS4"):
                    def _draw_halo(g: Grid, _dc: int = dc_opt, _hm: str = halo_mode) -> Grid:
                        bg = bg_color_of(g)
                        hh, ww = grid_dims(g)
                        obs = extract_objects(g, bg=bg, conn8=True, same_color=False)
                        if not (1 <= len(obs) <= 24):
                            return g
                        out = [list(row) for row in g]
                        for o in obs:
                            if _hm == "CORNERS4":
                                for rr, cc in ((o.top - 1, o.left - 1), (o.top - 1, o.right + 1), (o.bottom + 1, o.left - 1), (o.bottom + 1, o.right + 1)):
                                    if 0 <= rr < hh and 0 <= cc < ww and out[rr][cc] == bg:
                                        out[rr][cc] = _dc
                            else:
                                deltas = ((-1, 0), (1, 0), (0, -1), (0, 1)) if _hm == "RING4" else (
                                    (-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)
                                )
                                for r, c in o.cells:
                                    for dr, dc in deltas:
                                        nr, nc = r + dr, c + dc
                                        if 0 <= nr < hh and 0 <= nc < ww and out[nr][nc] == bg:
                                            out[nr][nc] = _dc
                        return tuple(tuple(row) for row in out)

                    if all(_draw_halo(x) == y for x, y in train_pairs):
                        return _draw_halo

    # Law C: Divider-Panel Matrix Summary (`R x C` cells -> `R x C` output pixels) & Outlier Panel Crop
    panel_parses = [detect_divider_panels(x) for x, _ in train_pairs]
    if all(pp[0] is not None and bool(pp[1]) for pp in panel_parses):
        # C1: Each cell `(r, c)` of the divider matrix maps to 1 pixel `Y[r][c]`!
        if all(
            len(pp[1]) == grid_dims(y)[0] and len(pp[1][0]) == grid_dims(y)[1]
            for pp, (_, y) in zip(panel_parses, train_pairs)
        ):
            for cell_mode in ("DOMINANT_NONBG", "UNIQUE_NONBG"):
                def _panel_to_pixel_grid(g: Grid, _cm: str = cell_mode) -> Grid:
                    div_c, pmat = detect_divider_panels(g)
                    if div_c is None or not pmat:
                        return g
                    bg = bg_color_of(g)
                    out_rows: list[tuple[int, ...]] = []
                    for prow in pmat:
                        orow: list[int] = []
                        for sub in prow:
                            vals = [v for r in sub for v in r if v not in (bg, div_c)]
                            if not vals:
                                orow.append(0 if bg == div_c else bg)
                            elif _cm == "DOMINANT_NONBG":
                                orow.append(Counter(vals).most_common(1)[0][0])
                            else:
                                cnt_v = Counter(vals)
                                uniq = [k for k, cnt in cnt_v.items() if cnt == 1]
                                orow.append(uniq[0] if len(uniq) == 1 else cnt_v.most_common(1)[0][0])
                        out_rows.append(tuple(orow))
                    return tuple(out_rows)

                preds_pm = [_panel_to_pixel_grid(x) for x, _ in train_pairs]
                targs_pm = [y for _, y in train_pairs]
                if preds_pm == targs_pm:
                    return _panel_to_pixel_grid
                cmap_pm = induce_color_map(preds_pm, targs_pm)
                if cmap_pm is not None:
                    return lambda g, _fn=_panel_to_pixel_grid, _cm=cmap_pm: apply_color_map(_fn(g), _cm)

        # C2: Select the single outlier / unique / extrema panel whose dimensions match `Y`!
        if all(
            len(pp[1]) * len(pp[1][0]) >= 2 and grid_dims(pp[1][0][0]) == grid_dims(y)
            for pp, (_, y) in zip(panel_parses, train_pairs)
        ):
            for p_sel in ("UNIQUE_PANEL", "MAJORITY_PANEL", "MAX_NONBG_PANEL", "MIN_NONBG_GT0_PANEL", "MAX_COLORS_PANEL"):
                def _select_panel(g: Grid, _ps: str = p_sel) -> Grid:
                    div_c, pmat = detect_divider_panels(g)
                    if div_c is None or not pmat:
                        return g
                    flat = [sub for prow in pmat for sub in prow]
                    if not flat:
                        return g
                    bg = bg_color_of(g)
                    if _ps == "UNIQUE_PANEL":
                        cnt = Counter(flat)
                        u = [s for s in flat if cnt[s] == 1]
                        return u[0] if len(u) == 1 else flat[0]
                    if _ps == "MAJORITY_PANEL":
                        return Counter(flat).most_common(1)[0][0]
                    if _ps == "MAX_NONBG_PANEL":
                        return max(flat, key=lambda s: sum(1 for r in s for v in r if v not in (bg, div_c)))
                    if _ps == "MIN_NONBG_GT0_PANEL":
                        ne = [s for s in flat if sum(1 for r in s for v in r if v not in (bg, div_c)) > 0]
                        return min(ne, key=lambda s: sum(1 for r in s for v in r if v not in (bg, div_c))) if ne else flat[0]
                    return max(flat, key=lambda s: len({v for r in s for v in r if v not in (bg, div_c)}))

                if all(_select_panel(x) == y for x, y in train_pairs):
                    return _select_panel

    # Law E: Object-Local Bounding-Box Morphisms (`sym_H`, `sym_V`, `sym_HV`, `sym_ROT180`, `grav_S`, `grav_N`, `fill_holes`)
    if same_dims:
        local_ops: tuple[Callable[[Grid], Grid], ...] = (
            lambda sg: op_complete_symmetry(sg, "H"),
            lambda sg: op_complete_symmetry(sg, "V"),
            lambda sg: op_complete_symmetry(sg, "HV"),
            lambda sg: op_complete_symmetry(sg, "ROT180"),
            lambda sg: op_complete_symmetry(sg, "DIAG"),
            op_fill_holes,
            lambda sg: op_gravity(sg, "S"),
            lambda sg: op_gravity(sg, "N"),
            op_rot90,
            op_rot180,
            op_flip_h,
            op_flip_v,
        )
        for conn8_l, same_col_l in ((True, False), (False, False)):
            for lop in local_ops:
                def _apply_local_op(
                    g: Grid,
                    _c8: bool = conn8_l,
                    _sc: bool = same_col_l,
                    _fn: Callable[[Grid], Grid] = lop,
                ) -> Grid:
                    bg = bg_color_of(g)
                    obs = extract_objects(g, bg=bg, conn8=_c8, same_color=_sc)
                    if not (1 <= len(obs) <= 24):
                        return g
                    out = [list(row) for row in g]
                    for o in obs:
                        if o.height < 2 and o.width < 2:
                            continue
                        sub = tuple(tuple(g[r][c] for c in range(o.left, o.right + 1)) for r in range(o.top, o.bottom + 1))
                        tr_sub = _fn(sub)
                        if grid_dims(tr_sub) != (o.height, o.width):
                            return g
                        for dr in range(o.height):
                            for dc in range(o.width):
                                out[o.top + dr][o.left + dc] = tr_sub[dr][dc]
                    return tuple(tuple(row) for row in out)

                if all(_apply_local_op(x) == y for x, y in train_pairs):
                    return _apply_local_op

    # Law F: Multicolor Template Stamp Broadcast onto Isolated 1px Key/Color Markers (with optional marker-color recoloring)
    if same_dims:
        for recolor_body in (False, True):
            for erase_template in (False, True):
                def _broadcast_template(
                    g: Grid,
                    _rc: bool = recolor_body,
                    _et: bool = erase_template,
                ) -> Grid:
                    bg = bg_color_of(g)
                    hh, ww = grid_dims(g)
                    obs = extract_objects(g, bg=bg, conn8=True, same_color=False)
                    big = [o for o in obs if o.area >= 3 and o.n_colors >= 2]
                    dots = [o for o in obs if o.area == 1]
                    if len(big) != 1 or not dots:
                        return g
                    tmpl = big[0]
                    cnt_t = Counter(g[r][c] for r, c in tmpl.cells)
                    if len(cnt_t) != 2:
                        return g
                    # Anchor pixel inside template is the unique/minority color of `tmpl`
                    (c_body, _), (c_anc, n_anc) = cnt_t.most_common(2)
                    if n_anc != 1:
                        return g
                    anc_rc = next((r, c) for r, c in tmpl.cells if g[r][c] == c_anc)
                    rel_offsets = [(r - anc_rc[0], c - anc_rc[1], g[r][c]) for r, c in tmpl.cells]
                    out = [list(row) for row in g]
                    if _et:
                        for r, c in tmpl.cells:
                            out[r][c] = bg
                    for d in dots:
                        dr0, dc0 = next(iter(d.cells))
                        d_col = g[dr0][dc0]
                        if not _rc and d_col != c_anc:
                            continue
                        for rr, cc, vc in rel_offsets:
                            nr, nc = dr0 + rr, dc0 + cc
                            if 0 <= nr < hh and 0 <= nc < ww:
                                if _rc:
                                    out[nr][nc] = d_col if vc == c_body else c_anc
                                else:
                                    out[nr][nc] = vc
                    return tuple(tuple(row) for row in out)

                if all(_broadcast_template(x) == y for x, y in train_pairs):
                    return _broadcast_template

    # Law G: Marker-Pin Bounding-Box Subgrid Crop (inclusive or strict interior of rarest marker color)
    if all(grid_dims(y)[0] < grid_dims(x)[0] or grid_dims(y)[1] < grid_dims(x)[1] for x, y in train_pairs):
        for interior_only in (False, True):
            for scrub_marker in (False, True):
                def _pin_crop(g: Grid, _int: bool = interior_only, _scb: bool = scrub_marker) -> Grid:
                    bg = bg_color_of(g)
                    cnt = Counter(v for row in g for v in row if v != bg)
                    if not cnt:
                        return g
                    pin_c = min(cnt.keys(), key=lambda k: (cnt[k], k))
                    pts = [(r, c) for r in range(len(g)) for c in range(len(g[0])) if g[r][c] == pin_c]
                    if len(pts) < 2:
                        return g
                    r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
                    c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
                    if _int:
                        r0, r1, c0, c1 = r0 + 1, r1 - 1, c0 + 1, c1 - 1
                    if r0 > r1 or c0 > c1:
                        return g
                    return tuple(
                        tuple((bg if (_scb and g[r][c] == pin_c) else g[r][c]) for c in range(c0, c1 + 1))
                        for r in range(r0, r1 + 1)
                    )

                if all(_pin_crop(x) == y for x, y in train_pairs):
                    return _pin_crop

    # Law H: Checkerboard / Wallpaper D4 Self-Tiling (`dims(Y) == (hx * 2, wx * 2)` or `(hx * kh, wx * kw)`)
    if all(
        grid_dims(y)[0] == grid_dims(x)[0] * 2 and grid_dims(y)[1] == grid_dims(x)[1] * 2
        for x, y in train_pairs
    ):
        quad_ops: dict[str, Callable[[Grid], Grid]] = {
            "ID": op_identity,
            "FH": op_flip_h,
            "FV": op_flip_v,
            "R180": op_rot180,
            "R90": op_rot90,
            "R270": op_rot270,
            "TR": op_transpose,
        }
        # Infer exact D4 quadrant operators `(q00, q01, q10, q11)` via Galois intersection across pairs!
        q_cands: list[set[str]] = [set(quad_ops.keys()) for _ in range(4)]
        valid_q = True
        for x, y in train_pairs:
            hx, wx = grid_dims(x)
            quads = [
                tuple(tuple(y[r][c] for c in range(0, wx)) for r in range(0, hx)),
                tuple(tuple(y[r][c] for c in range(wx, 2 * wx)) for r in range(0, hx)),
                tuple(tuple(y[r][c] for c in range(0, wx)) for r in range(hx, 2 * hx)),
                tuple(tuple(y[r][c] for c in range(wx, 2 * wx)) for r in range(hx, 2 * hx)),
            ]
            for qi, sub_q in enumerate(quads):
                surv_q = set()
                for qnm, qfn in quad_ops.items():
                    if qnm in ("R90", "R270", "TR") and hx != wx:
                        continue
                    if qfn(x) == sub_q:
                        surv_q.add(qnm)
                q_cands[qi] &= surv_q
                if not q_cands[qi]:
                    valid_q = False
                    break
            if not valid_q:
                break
        if valid_q and all(q_cands):
            chosen_q = tuple(next(iter(s)) for s in q_cands)

            def _apply_quad_wallpaper(g: Grid, _cq: tuple[str, ...] = chosen_q) -> Grid:
                q00 = quad_ops[_cq[0]](g)
                q01 = quad_ops[_cq[1]](g)
                q10 = quad_ops[_cq[2]](g)
                q11 = quad_ops[_cq[3]](g)
                top_rows = [r0 + r1 for r0, r1 in zip(q00, q01)]
                bot_rows = [r0 + r1 for r0, r1 in zip(q10, q11)]
                return tuple(top_rows + bot_rows)

            if all(_apply_quad_wallpaper(x) == y for x, y in train_pairs):
                return _apply_quad_wallpaper

    # Law I: Orthogonal Crosshair / Ray-Intersection Painting from Isolated Seed Pixels
    if same_dims and all(
        all(x[r][c] in (bg_color_of(x), y[r][c]) for r in range(len(x)) for c in range(len(x[0])))
        for x, y in train_pairs
    ):
        for cross_mode in ("FULL_CROSS_OWN_COLOR", "DIAG_X_OWN_COLOR"):
            def _seed_cross(g: Grid, _cm: str = cross_mode) -> Grid:
                bg = bg_color_of(g)
                hh, ww = grid_dims(g)
                obs = extract_objects(g, bg=bg, conn8=True, same_color=True)
                if not (1 <= len(obs) <= 16) or not all(o.area == 1 for o in obs):
                    return g
                out = [list(row) for row in g]
                for o in obs:
                    r0, c0 = next(iter(o.cells))
                    col = o.color
                    if _cm == "FULL_CROSS_OWN_COLOR":
                        for cc in range(ww):
                            if out[r0][cc] == bg:
                                out[r0][cc] = col
                        for rr in range(hh):
                            if out[rr][c0] == bg:
                                out[rr][c0] = col
                    else:
                        for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                            nr, nc = r0 + dr, c0 + dc
                            while 0 <= nr < hh and 0 <= nc < ww:
                                if out[nr][nc] == bg:
                                    out[nr][nc] = col
                                nr += dr
                                nc += dc
                return tuple(tuple(row) for row in out)

            if all(_seed_cross(x) == y for x, y in train_pairs):
                return _seed_cross

    return None


def induce_relational_scene_apartness_transducer(
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> Callable[[Grid], Grid] | None:
    """Wave-8 Primitive 4: Relational Scene-Graph Apartness & Fiber-Quotient Transducer (`0` templates).

    Unifies 4 pure mathematical scene morphisms under exact multi-pair consistency:
      1. Divider-Fiber Quotient Homomorphism: `detect_divider_panels(x)` (`R x C` cells) -> `(R, C)` summary grid
         (`dominant_nonbg`, `minority_nonbg`, `nonempty_indicator(c_out)`).
      2. Arbitrary `R*C` Panel Boolean Fiber Synthesis (`count_nonbg(r, c)` in `{==0, >=1, ==1, ==N, ==majority}` -> `c_out`).
      3. Multicolor Motif Stamp Homomorphism: unique multicolor object `T` with anchor color `c_pin` stamped onto
         all isolated `1x1` `c_pin` pins (`keep_template in {True, False}`).
      4. Directional 2-Color Pointer Ray-Casting: `(body, adjacent 1x1 tip)` shoots ray along `(dr, dc)` until obstacle/border.
    """
    if len(train_pairs) < 2:
        return None

    # --- Morphism 1: Divider-Fiber Quotient `PanelMatrix(R, C) -> Grid(R, C)` ---
    quot_modes = ["dom", "min", "ind"]
    panel_checks_1: list[tuple[int, list[list[Grid]], Grid]] = []
    ok_q_shape = True
    ind_colors: set[int] = set()
    for x, y in train_pairs:
        div_c, pmat = detect_divider_panels(x)
        if div_c is None or not pmat or not pmat[0]:
            ok_q_shape = False
            break
        pr, pc = len(pmat), len(pmat[0])
        if grid_dims(y) != (pr, pc):
            ok_q_shape = False
            break
        bg_x = bg_color_of(x)
        panel_checks_1.append((bg_x, pmat, y))
        for row_y in y:
            for vy in row_y:
                if vy != bg_x and vy != 0:
                    ind_colors.add(vy)
    if ok_q_shape and panel_checks_1:
        for qm in quot_modes:
            c_ind_list = sorted(ind_colors)[:3] if qm == "ind" else [0]
            for c_ind in c_ind_list:
                for empty_bg in ("bg_x", "zero"):
                    consistent_q = True
                    for bg_x, pmat, y in panel_checks_1:
                        ebg = bg_x if empty_bg == "bg_x" else 0
                        for rr in range(len(pmat)):
                            for cc in range(len(pmat[0])):
                                sub = pmat[rr][cc]
                                cnts = Counter(v for row_s in sub for v in row_s if v != bg_x)
                                if not cnts:
                                    pred_v = ebg
                                elif qm == "dom":
                                    pred_v = sorted(cnts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
                                elif qm == "min":
                                    pred_v = sorted(cnts.items(), key=lambda kv: (kv[1], kv[0]))[0][0]
                                else:
                                    pred_v = c_ind
                                if pred_v != y[rr][cc]:
                                    consistent_q = False
                                    break
                            if not consistent_q:
                                break
                        if not consistent_q:
                            break
                    if consistent_q:
                        def _apply_quot(g: Grid, _qm: str = qm, _ci: int = c_ind, _eb: str = empty_bg) -> Grid:
                            dc, pm = detect_divider_panels(g)
                            if dc is None or not pm or not pm[0]:
                                return g
                            bx = bg_color_of(g)
                            eb_v = bx if _eb == "bg_x" else 0
                            out_rows: list[tuple[int, ...]] = []
                            for r_i in range(len(pm)):
                                row_o: list[int] = []
                                for c_i in range(len(pm[0])):
                                    sb = pm[r_i][c_i]
                                    cs = Counter(v for rs in sb for v in rs if v != bx)
                                    if not cs:
                                        row_o.append(eb_v)
                                    elif _qm == "dom":
                                        row_o.append(sorted(cs.items(), key=lambda kv: (-kv[1], kv[0]))[0][0])
                                    elif _qm == "min":
                                        row_o.append(sorted(cs.items(), key=lambda kv: (kv[1], kv[0]))[0][0])
                                    else:
                                        row_o.append(_ci)
                                out_rows.append(tuple(row_o))
                            return tuple(out_rows)
                        return _apply_quot

    # --- Morphism 2: Arbitrary `R*C` Divider-Panel Fiber Boolean Folding (`(ph, pw) == grid_dims(y)`) ---
    ok_f_shape = True
    fiber_data: list[tuple[int, list[Grid], Grid]] = []
    out_fg_set: set[int] = set()
    for x, y in train_pairs:
        div_c, pmat = detect_divider_panels(x)
        if div_c is None or not pmat or not pmat[0]:
            ok_f_shape = False
            break
        flat_p = [cell_g for row_p in pmat for cell_g in row_p]
        if len(flat_p) < 2:
            ok_f_shape = False
            break
        p_dim = grid_dims(flat_p[0])
        if p_dim != grid_dims(y) or any(grid_dims(fp) != p_dim for fp in flat_p):
            ok_f_shape = False
            break
        bg_p = 0 if all(0 in {v for r in fp for v in r} for fp in flat_p) else bg_color_of(x)
        fiber_data.append((bg_p, flat_p, y))
        for ry in y:
            for vy in ry:
                if vy != bg_p:
                    out_fg_set.add(vy)
    if ok_f_shape and fiber_data and len(out_fg_set) == 1:
        c_fg_out = next(iter(out_fg_set))
        for pred_kind in ("eq_0", "ge_1", "eq_1", "eq_all", "odd", "even_pos", "gt_half"):
            ok_fk = True
            for bg_p, flat_p, y in fiber_data:
                n_pan = len(flat_p)
                ph, pw = grid_dims(y)
                for rr in range(ph):
                    for cc in range(pw):
                        k_on = sum(1 for fp in flat_p if fp[rr][cc] != bg_p)
                        fire = (
                            (k_on == 0) if pred_kind == "eq_0" else
                            (k_on >= 1) if pred_kind == "ge_1" else
                            (k_on == 1) if pred_kind == "eq_1" else
                            (k_on == n_pan) if pred_kind == "eq_all" else
                            (k_on % 2 == 1) if pred_kind == "odd" else
                            (k_on > 0 and k_on % 2 == 0) if pred_kind == "even_pos" else
                            (k_on * 2 > n_pan)
                        )
                        if (c_fg_out if fire else bg_p) != y[rr][cc]:
                            ok_fk = False
                            break
                    if not ok_fk:
                        break
                if not ok_fk:
                    break
            if ok_fk:
                def _apply_fiber_bool(g: Grid, _pk: str = pred_kind, _cfg: int = c_fg_out) -> Grid:
                    dc, pm = detect_divider_panels(g)
                    if dc is None or not pm or not pm[0]:
                        return g
                    fl = [cg for rp in pm for cg in rp]
                    ph, pw = grid_dims(fl[0])
                    if any(grid_dims(fp) != (ph, pw) for fp in fl):
                        return g
                    bgp = 0 if all(0 in {v for r in fp for v in r} for fp in fl) else bg_color_of(g)
                    np_n = len(fl)
                    rows_o: list[tuple[int, ...]] = []
                    for rr in range(ph):
                        ro: list[int] = []
                        for cc in range(pw):
                            kon = sum(1 for fp in fl if fp[rr][cc] != bgp)
                            fr = (
                                (kon == 0) if _pk == "eq_0" else
                                (kon >= 1) if _pk == "ge_1" else
                                (kon == 1) if _pk == "eq_1" else
                                (kon == np_n) if _pk == "eq_all" else
                                (kon % 2 == 1) if _pk == "odd" else
                                (kon > 0 and kon % 2 == 0) if _pk == "even_pos" else
                                (kon * 2 > np_n)
                            )
                            ro.append(_cfg if fr else bgp)
                        rows_o.append(tuple(ro))
                    return tuple(rows_o)
                return _apply_fiber_bool

    # --- Morphism 5: Masked-Window Global Symmetry/Period Inpaint + Crop (`grid_dims(y) < grid_dims(x)`) ---
    if all(
        grid_dims(y)[0] <= grid_dims(x)[0]
        and grid_dims(y)[1] <= grid_dims(x)[1]
        and grid_dims(y) != grid_dims(x)
        for x, y in train_pairs
    ):
        cand_mask_colors: set[int] | None = None
        for x, y in train_pairs:
            yh, yw = grid_dims(y)
            bg = bg_color_of(x)
            objs = extract_objects(x, bg=bg, conn8=False, same_color=True)
            rects = {
                o.color
                for o in objs
                if o.height == yh and o.width == yw and o.area == yh * yw
            }
            cand_mask_colors = rects if cand_mask_colors is None else (cand_mask_colors & rects)
            if not cand_mask_colors:
                break
        if cand_mask_colors:
            for mc in sorted(cand_mask_colors):
                ok_mask = True
                for x, y in train_pairs:
                    yh, yw = grid_dims(y)
                    bg = bg_color_of(x)
                    objs = [
                        o for o in extract_objects(x, bg=bg, conn8=False, same_color=True)
                        if o.color == mc and o.height == yh and o.width == yw and o.area == yh * yw
                    ]
                    if len(objs) != 1:
                        ok_mask = False
                        break
                    r0, c0, r1, c1 = objs[0].bbox
                    rec = _reconstruct_mask_window(x, mc, r0, c0, r1, c1)
                    if rec != y:
                        ok_mask = False
                        break
                if ok_mask:
                    def _apply_mask_inpaint(g: Grid, _mc: int = mc) -> Grid:
                        bg_g = bg_color_of(g)
                        rects_g = [
                            o for o in extract_objects(g, bg=bg_g, conn8=False, same_color=True)
                            if o.color == _mc and o.area == o.height * o.width and o.area >= 4
                        ]
                        if not rects_g:
                            return g
                        rects_g.sort(key=lambda o: -o.area)
                        r0, c0, r1, c1 = rects_g[0].bbox
                        rec_g = _reconstruct_mask_window(g, _mc, r0, c0, r1, c1)
                        return rec_g if rec_g is not None else g[r0:r1 + 1]
                    return _apply_mask_inpaint

    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    # --- Morphism 3: Multicolor Motif Stamp onto Isolated `1x1` Anchor Pins ---
    for conn8_flag in (True, False):
        for keep_tpl in (True, False):
            ok_stamp = True
            for x, y in train_pairs:
                h, w = grid_dims(x)
                bg = bg_color_of(x)
                mc_objs = extract_objects(x, bg=bg, conn8=conn8_flag, same_color=False)
                templates = [o for o in mc_objs if o.n_colors >= 2 and o.area >= 2]
                if len(templates) != 1:
                    ok_stamp = False
                    break
                tpl = templates[0]
                tpl_set = set(tpl.cells)
                pins = [o for o in mc_objs if o.area == 1 and o.cells[0] not in tpl_set]
                if not pins:
                    ok_stamp = False
                    break
                pin_colors = {o.color for o in pins}
                if len(pin_colors) != 1:
                    ok_stamp = False
                    break
                c_pin = next(iter(pin_colors))
                anchors = [(r, c) for (r, c) in tpl.cells if x[r][c] == c_pin]
                if len(anchors) != 1:
                    ok_stamp = False
                    break
                ar, ac = anchors[0]
                canvas = [[bg] * w for _ in range(h)]
                if keep_tpl:
                    for r, c in tpl.cells:
                        canvas[r][c] = x[r][c]
                for po in pins:
                    pr, pc = po.cells[0]
                    for r, c in tpl.cells:
                        nr, nc = pr + (r - ar), pc + (c - ac)
                        if 0 <= nr < h and 0 <= nc < w:
                            canvas[nr][nc] = x[r][c]
                if tuple(tuple(r) for r in canvas) != y:
                    ok_stamp = False
                    break
            if ok_stamp:
                def _apply_stamp(g: Grid, _c8: bool = conn8_flag, _kt: bool = keep_tpl) -> Grid:
                    h, w = grid_dims(g)
                    bg = bg_color_of(g)
                    mco = extract_objects(g, bg=bg, conn8=_c8, same_color=False)
                    tpls = [o for o in mco if o.n_colors >= 2 and o.area >= 2]
                    if len(tpls) != 1:
                        return g
                    tp = tpls[0]
                    tset = set(tp.cells)
                    pns = [o for o in mco if o.area == 1 and o.cells[0] not in tset]
                    pcols = {o.color for o in pns}
                    if len(pcols) != 1:
                        return g
                    cp = next(iter(pcols))
                    ancs = [(r, c) for (r, c) in tp.cells if g[r][c] == cp]
                    if len(ancs) != 1:
                        return g
                    ar, ac = ancs[0]
                    cv = [list(row) for row in g]
                    if not _kt:
                        for r, c in tp.cells:
                            cv[r][c] = bg
                    for po in pns:
                        pr, pc = po.cells[0]
                        for r, c in tp.cells:
                            nr, nc = pr + (r - ar), pc + (c - ac)
                            if 0 <= nr < h and 0 <= nc < w:
                                cv[nr][nc] = g[r][c]
                    return tuple(tuple(r) for r in cv)
                return _apply_stamp

    # --- Morphism 4: 2-Cell Directional Pointer Ray-Casting (`(base_cell, tip_cell)` -> ray across `bg`) ---
    for ray_src in ("tip", "base"):
        ok_ray = True
        inferred_tip_role: str | None = None
        for x, y in train_pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            mco = extract_objects(x, bg=bg, conn8=True, same_color=False)
            twos = [o for o in mco if o.area == 2 and o.n_colors == 2]
            if not twos or len(twos) != len([o for o in mco if o.area >= 2 and o.n_colors >= 2]):
                ok_ray = False
                break
            matched_role = None
            for role in (("c_min", "c_max") if inferred_tip_role is None else (inferred_tip_role,)):
                cv = [list(row) for row in x]
                valid_r = True
                for ptr in twos:
                    (r1, c1), (r2, c2) = ptr.cells[0], ptr.cells[1]
                    v1, v2 = x[r1][c1], x[r2][c2]
                    if (role == "c_min" and v1 < v2) or (role == "c_max" and v1 > v2):
                        tr, tc, br, bc = r1, c1, r2, c2
                    else:
                        tr, tc, br, bc = r2, c2, r1, c1
                    dr, dc = tr - br, tc - bc
                    if max(abs(dr), abs(dc)) != 1:
                        valid_r = False
                        break
                    rc_draw = x[tr][tc] if ray_src == "tip" else x[br][bc]
                    cr, cc = tr + dr, tc + dc
                    while 0 <= cr < h and 0 <= cc < w and cv[cr][cc] == bg:
                        cv[cr][cc] = rc_draw
                        cr += dr
                        cc += dc
                if valid_r and tuple(tuple(r) for r in cv) == y:
                    matched_role = role
                    break
            if matched_role is None:
                ok_ray = False
                break
            inferred_tip_role = matched_role
        if ok_ray and inferred_tip_role is not None:
            def _apply_ptr_ray(g: Grid, _role: str = inferred_tip_role, _rs: str = ray_src) -> Grid:
                h, w = grid_dims(g)
                bg = bg_color_of(g)
                mco = extract_objects(g, bg=bg, conn8=True, same_color=False)
                twos = [o for o in mco if o.area == 2 and o.n_colors == 2]
                cv = [list(row) for row in g]
                for ptr in twos:
                    (r1, c1), (r2, c2) = ptr.cells[0], ptr.cells[1]
                    v1, v2 = g[r1][c1], g[r2][c2]
                    if (_role == "c_min" and v1 < v2) or (_role == "c_max" and v1 > v2):
                        tr, tc, br, bc = r1, c1, r2, c2
                    else:
                        tr, tc, br, bc = r2, c2, r1, c1
                    dr, dc = tr - br, tc - bc
                    if max(abs(dr), abs(dc)) != 1:
                        continue
                    rc_draw = g[tr][tc] if _rs == "tip" else g[br][bc]
                    cr, cc = tr + dr, tc + dc
                    while 0 <= cr < h and 0 <= cc < w and cv[cr][cc] == bg:
                        cv[cr][cc] = rc_draw
                        cr += dr
                        cc += dc
                return tuple(tuple(r) for r in cv)
            return _apply_ptr_ray

    # --- Morphism 6: 2-Color Anchor Rigid D4 + Translation Registration (`D_4 \ltimes Z^2`) ---
    d4_ops_sub: tuple[Callable[[Grid], Grid], ...] = (
        op_identity, op_rot90, op_rot180, op_rot270, op_flip_h, op_flip_v, op_transpose, op_anti_transpose,
    )
    for erase_src in (False, True):
        ok_reg = True
        for x, y in train_pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            mco = extract_objects(x, bg=bg, conn8=True, same_color=False)
            bigs = [o for o in mco if o.n_colors >= 2 and o.area >= 3]
            if len(bigs) != 1:
                ok_reg = False
                break
            src_obj = bigs[0]
            src_set = set(src_obj.cells)
            other_cells = [(r, c, x[r][c]) for r in range(h) for c in range(w) if x[r][c] != bg and (r, c) not in src_set]
            if len(other_cells) < 2 or len(other_cells) > 24:
                ok_reg = False
                break
            other_by_c: dict[int, list[tuple[int, int]]] = {}
            for r, c, v in other_cells:
                other_by_c.setdefault(v, []).append((r, c))
            src_by_c: dict[int, list[tuple[int, int]]] = {}
            for r, c in src_obj.cells:
                src_by_c.setdefault(x[r][c], []).append((r, c))
            shared_cs = [c_k for c_k in other_by_c if c_k in src_by_c and len(src_by_c[c_k]) == 1 and len(other_by_c[c_k]) == 1]
            if len(shared_cs) < 2:
                ok_reg = False
                break
            c1, c2 = shared_cs[0], shared_cs[1]
            t1, t2 = other_by_c[c1][0], other_by_c[c2][0]
            valid_iso: tuple[Grid, int, int] | None = None
            iso_cnt = 0
            for dop in d4_ops_sub:
                sg = dop(src_obj.subgrid)
                sh, sw = grid_dims(sg)
                p1s = [(rr, cc) for rr in range(sh) for cc in range(sw) if sg[rr][cc] == c1]
                p2s = [(rr, cc) for rr in range(sh) for cc in range(sw) if sg[rr][cc] == c2]
                if len(p1s) != 1 or len(p2s) != 1:
                    continue
                dr, dc = t1[0] - p1s[0][0], t1[1] - p1s[0][1]
                if (p2s[0][0] + dr, p2s[0][1] + dc) == t2:
                    iso_cnt += 1
                    valid_iso = (sg, dr, dc)
            if iso_cnt != 1 or valid_iso is None:
                ok_reg = False
                break
            sg, dr, dc = valid_iso
            sh, sw = grid_dims(sg)
            cv = [list(row) for row in x]
            if erase_src:
                for r, c in src_obj.cells:
                    cv[r][c] = bg
            for rr in range(sh):
                for cc in range(sw):
                    if sg[rr][cc] != bg:
                        nr, nc = rr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w:
                            cv[nr][nc] = sg[rr][cc]
            if tuple(tuple(r) for r in cv) != y:
                ok_reg = False
                break
        if ok_reg:
            def _apply_rigid_reg(g: Grid, _es: bool = erase_src) -> Grid:
                h, w = grid_dims(g)
                bg = bg_color_of(g)
                mco = extract_objects(g, bg=bg, conn8=True, same_color=False)
                bigs = [o for o in mco if o.n_colors >= 2 and o.area >= 3]
                if len(bigs) != 1:
                    return g
                so = bigs[0]
                sset = set(so.cells)
                ocells = [(r, c, g[r][c]) for r in range(h) for c in range(w) if g[r][c] != bg and (r, c) not in sset]
                obc: dict[int, list[tuple[int, int]]] = {}
                for r, c, v in ocells:
                    obc.setdefault(v, []).append((r, c))
                sbc: dict[int, list[tuple[int, int]]] = {}
                for r, c in so.cells:
                    sbc.setdefault(g[r][c], []).append((r, c))
                scs = [ck for ck in obc if ck in sbc and len(sbc[ck]) == 1 and len(obc[ck]) == 1]
                if len(scs) < 2:
                    return g
                c1, c2 = scs[0], scs[1]
                t1, t2 = obc[c1][0], obc[c2][0]
                for dop in d4_ops_sub:
                    sg = dop(so.subgrid)
                    sh, sw = grid_dims(sg)
                    p1s = [(rr, cc) for rr in range(sh) for cc in range(sw) if sg[rr][cc] == c1]
                    p2s = [(rr, cc) for rr in range(sh) for cc in range(sw) if sg[rr][cc] == c2]
                    if len(p1s) == 1 and len(p2s) == 1:
                        dr, dc = t1[0] - p1s[0][0], t1[1] - p1s[0][1]
                        if (p2s[0][0] + dr, p2s[0][1] + dc) == t2:
                            cv = [list(row) for row in g]
                            if _es:
                                for r, c in so.cells:
                                    cv[r][c] = bg
                            for rr in range(sh):
                                for cc in range(sw):
                                    if sg[rr][cc] != bg:
                                        nr, nc = rr + dr, cc + dc
                                        if 0 <= nr < h and 0 <= nc < w:
                                            cv[nr][nc] = sg[rr][cc]
                            return tuple(tuple(r) for r in cv)
                return g
            return _apply_rigid_reg

    # --- Morphism 7: Topological Containment Transfer (`Frame <-> Enclosed Marker`) ---
    for mode_ct in ("frame_takes_inner", "frame_takes_inner_erase_dot", "fill_cavity_with_inner", "inner_takes_frame"):
        ok_ct = True
        any_transfer = False
        for x, y in train_pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            objs = extract_objects(x, bg=bg, conn8=False, same_color=True)
            frames = [o for o in objs if o.area >= 8 and o.height >= 3 and o.width >= 3]
            if not frames:
                ok_ct = False
                break
            cv = [list(row) for row in x]
            pair_fired = False
            for fr in frames:
                r0, c0, r1, c1 = fr.bbox
                fcells = set(fr.cells)
                inners = [
                    o for o in objs
                    if o is not fr
                    and o.top > r0 and o.bottom < r1 and o.left > c0 and o.right < c1
                    and not (set(o.cells) & fcells)
                ]
                if not inners:
                    continue
                inner_cols = {o.color for o in inners}
                if mode_ct in ("frame_takes_inner", "frame_takes_inner_erase_dot", "fill_cavity_with_inner") and len(inner_cols) != 1:
                    continue
                pair_fired = True
                ic = next(iter(inner_cols))
                if mode_ct in ("frame_takes_inner", "frame_takes_inner_erase_dot"):
                    for r, c in fr.cells:
                        cv[r][c] = ic
                    if mode_ct == "frame_takes_inner_erase_dot":
                        for io in inners:
                            for r, c in io.cells:
                                cv[r][c] = bg
                elif mode_ct == "fill_cavity_with_inner":
                    for rr in range(r0 + 1, r1):
                        for cc in range(c0 + 1, c1):
                            if (rr, cc) not in fcells:
                                cv[rr][cc] = ic
                elif mode_ct == "inner_takes_frame":
                    for io in inners:
                        for r, c in io.cells:
                            cv[r][c] = fr.color
            if not pair_fired or tuple(tuple(r) for r in cv) != y:
                ok_ct = False
                break
            any_transfer = True
        if ok_ct and any_transfer:
            def _apply_containment(g: Grid, _mct: str = mode_ct) -> Grid:
                bg = bg_color_of(g)
                objs = extract_objects(g, bg=bg, conn8=False, same_color=True)
                frames = [o for o in objs if o.area >= 8 and o.height >= 3 and o.width >= 3]
                cv = [list(row) for row in g]
                for fr in frames:
                    r0, c0, r1, c1 = fr.bbox
                    fcells = set(fr.cells)
                    inners = [
                        o for o in objs
                        if o is not fr
                        and o.top > r0 and o.bottom < r1 and o.left > c0 and o.right < c1
                        and not (set(o.cells) & fcells)
                    ]
                    if not inners:
                        continue
                    inner_cols = {o.color for o in inners}
                    if _mct in ("frame_takes_inner", "frame_takes_inner_erase_dot", "fill_cavity_with_inner") and len(inner_cols) != 1:
                        continue
                    ic = next(iter(inner_cols))
                    if _mct in ("frame_takes_inner", "frame_takes_inner_erase_dot"):
                        for r, c in fr.cells:
                            cv[r][c] = ic
                        if _mct == "frame_takes_inner_erase_dot":
                            for io in inners:
                                for r, c in io.cells:
                                    cv[r][c] = bg
                    elif _mct == "fill_cavity_with_inner":
                        for rr in range(r0 + 1, r1):
                            for cc in range(c0 + 1, c1):
                                if (rr, cc) not in fcells:
                                    cv[rr][cc] = ic
                    elif _mct == "inner_takes_frame":
                        for io in inners:
                            for r, c in io.cells:
                                cv[r][c] = fr.color
                return tuple(tuple(r) for r in cv)
            return _apply_containment

    return None


def _reconstruct_mask_window(g: Grid, mask_c: int, r0: int, c0: int, r1: int, c1: int) -> Grid | None:
    """Reconstruct rectangular mask `[r0..r1, c0..c1]` of `mask_c` via verified global symmetries & 2D periods on `g \\ mask`."""
    h, w = grid_dims(g)
    in_mask = lambda r, c: r0 <= r <= r1 and c0 <= c <= c1

    # Discover which global D4 reflections hold EXACTLY on all unmasked pairs `(r, c)`
    sym_fns: list[Callable[[int, int], tuple[int, int]]] = []
    cand_syms: list[Callable[[int, int], tuple[int, int]]] = [
        lambda r, c: (h - 1 - r, c),
        lambda r, c: (r, w - 1 - c),
        lambda r, c: (h - 1 - r, w - 1 - c),
    ]
    if h == w:
        cand_syms.extend([
            lambda r, c: (c, r),
            lambda r, c: (w - 1 - c, h - 1 - r),
            lambda r, c: (c, h - 1 - r),
            lambda r, c: (w - 1 - c, r),
        ])
    for sf in cand_syms:
        matches = 0
        ok_s = True
        for r in range(h):
            for c in range(w):
                if in_mask(r, c) or g[r][c] == mask_c:
                    continue
                sr, sc = sf(r, c)
                if not (0 <= sr < h and 0 <= sc < w) or in_mask(sr, sc) or g[sr][sc] == mask_c:
                    continue
                if g[r][c] != g[sr][sc]:
                    ok_s = False
                    break
                matches += 1
            if not ok_s:
                break
        if ok_s and matches >= 4:
            sym_fns.append(sf)

    # Also discover exact minimal row/col periods `(pr, pc)` holding on `g \ mask`
    valid_periods: list[tuple[int, int]] = []
    for pr in range(1, min(12, h)):
        ok_pr = True
        cnt_pr = 0
        for r in range(h - pr):
            for c in range(w):
                if in_mask(r, c) or in_mask(r + pr, c) or g[r][c] == mask_c or g[r + pr][c] == mask_c:
                    continue
                if g[r][c] != g[r + pr][c]:
                    ok_pr = False
                    break
                cnt_pr += 1
            if not ok_pr:
                break
        if ok_pr and cnt_pr >= max(6, w):
            valid_periods.append((pr, 0))
            break
    for pc in range(1, min(12, w)):
        ok_pc = True
        cnt_pc = 0
        for r in range(h):
            for c in range(w - pc):
                if in_mask(r, c) or in_mask(r, c + pc) or g[r][c] == mask_c or g[r][c + pc] == mask_c:
                    continue
                if g[r][c] != g[r][c + pc]:
                    ok_pc = False
                    break
                cnt_pc += 1
            if not ok_pc:
                break
        if ok_pc and cnt_pc >= max(6, h):
            valid_periods.append((0, pc))
            break

    if not sym_fns and not valid_periods:
        return None

    out_rows: list[tuple[int, ...]] = []
    for r in range(r0, r1 + 1):
        row_o: list[int] = []
        for c in range(c0, c1 + 1):
            if g[r][c] != mask_c:
                row_o.append(g[r][c])
                continue
            votes: set[int] = set()
            for sf in sym_fns:
                sr, sc = sf(r, c)
                if 0 <= sr < h and 0 <= sc < w and not in_mask(sr, sc) and g[sr][sc] != mask_c:
                    votes.add(g[sr][sc])
            for pr, pc in valid_periods:
                if pr > 0:
                    for k_mul in range(-h // pr - 1, h // pr + 2):
                        nr = r + k_mul * pr
                        if 0 <= nr < h and not in_mask(nr, c) and g[nr][c] != mask_c:
                            votes.add(g[nr][c])
                            break
                if pc > 0:
                    for k_mul in range(-w // pc - 1, w // pc + 2):
                        nc = c + k_mul * pc
                        if 0 <= nc < w and not in_mask(r, nc) and g[r][nc] != mask_c:
                            votes.add(g[r][nc])
                            break
            if len(votes) != 1:
                return None
            row_o.append(next(iter(votes)))
        out_rows.append(tuple(row_o))
    return tuple(out_rows)


def _passes_loo_pair_gate(
    synth_fn: Callable[[Sequence[tuple[Grid, Grid]]], Callable[[Grid], Grid] | None],
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> bool:
    """Leave-One-Out (`LOO`) pair cross-validation gate: rejects pair-lookup overfitting when `len(train_pairs) >= 3`."""
    if len(train_pairs) < 3:
        return True
    sub_pairs = train_pairs[:-1]
    hx, hy = train_pairs[-1]
    try:
        fn_sub = synth_fn(sub_pairs)
        if fn_sub is None:
            return False
        return fn_sub(hx) == hy
    except Exception:
        return False


def induce_split_tile_lattice_fold(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Wave-9 Op-2: Divider-free equal `R x C` subgrid partition selection or cellwise boolean/overlay fold."""
    if not train_pairs:
        return None
    ratios: set[tuple[int, int]] = set()
    for x, y in train_pairs:
        xh, xw = grid_dims(x)
        yh, yw = grid_dims(y)
        if yh == 0 or yw == 0 or xh % yh != 0 or xw % yw != 0:
            return None
        kr, kc = xh // yh, xw // yw
        if kr * kc < 2 or kr * kc > 9:
            return None
        ratios.add((kr, kc))
    if len(ratios) != 1:
        return None
    kr, kc = next(iter(ratios))

    def _split_tiles(g: Grid) -> list[Grid]:
        gh, gw = grid_dims(g)
        th, tw = gh // kr, gw // kc
        if th <= 0 or tw <= 0:
            return [g]
        return [
            tuple(tuple(g[r * th + dr][c * tw + dc] for dc in range(tw)) for dr in range(th))
            for r in range(kr)
            for c in range(kc)
        ]

    for sel_m in ("unique", "majority"):
        def _sel_tile(g: Grid, _m: str = sel_m) -> Grid:
            tiles = _split_tiles(g)
            cnt = Counter(tiles)
            if _m == "unique":
                u = [t for t in tiles if cnt[t] == 1]
                return u[0] if len(u) == 1 else tiles[0]
            return cnt.most_common(1)[0][0]
        if all(_sel_tile(x) == y for x, y in train_pairs):
            return _sel_tile

    out_fgs = sorted({v for _, y in train_pairs for row in y for v in row if v != 0})[:4]
    for fm in ("OVERLAY", "OVERLAY_REV", "ALL_NONBG", "ANY_NONBG", "ODD_PARITY", "EXACT_ONE", "NOR_BG"):
        if fm in ("OVERLAY", "OVERLAY_REV"):
            def _ov_tile(g: Grid, _fm: str = fm) -> Grid:
                tiles = _split_tiles(g)
                if _fm == "OVERLAY_REV":
                    tiles = list(reversed(tiles))
                th, tw = grid_dims(tiles[0])
                bg = bg_color_of(g)
                out = [[bg] * tw for _ in range(th)]
                for t in tiles:
                    for r in range(th):
                        for c in range(tw):
                            if t[r][c] != bg:
                                out[r][c] = t[r][c]
                return tuple(tuple(row) for row in out)
            if all(_ov_tile(x) == y for x, y in train_pairs):
                return _ov_tile
        else:
            for oc in out_fgs:
                def _bool_tile(g: Grid, _fm: str = fm, _oc: int = oc) -> Grid:
                    tiles = _split_tiles(g)
                    th, tw = grid_dims(tiles[0])
                    bg = bg_color_of(g)
                    nt = len(tiles)
                    out = [[bg] * tw for _ in range(th)]
                    for r in range(th):
                        for c in range(tw):
                            k = sum(1 for t in tiles if t[r][c] != bg)
                            hit = (
                                (k == nt) if _fm == "ALL_NONBG" else
                                (k >= 1) if _fm == "ANY_NONBG" else
                                (k % 2 == 1) if _fm == "ODD_PARITY" else
                                (k == 1) if _fm == "EXACT_ONE" else
                                (k == 0)
                            )
                            if hit:
                                out[r][c] = _oc
                    return tuple(tuple(row) for row in out)
                if all(_bool_tile(x) == y for x, y in train_pairs):
                    return _bool_tile
    return None


def induce_popper_dcc_xfta_chain(
    train_pairs: Sequence[tuple[Grid, Grid]],
    *,
    deadline: float | None = None,
    max_depth: int = 3,
    verify_loo: bool = True,
) -> tuple[str, Callable[[Grid], Grid]] | None:
    """Wave-9 Op-2: Popper Divide-Constrain-Conquer (`DCC`) + Metric `XFTA` Residual-Shrinking Scene-Delta Chain."""
    if len(train_pairs) < 2 or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    dl = deadline if deadline is not None else (time.perf_counter() + 0.35)
    sub_synths: tuple[tuple[str, Callable[[Sequence[tuple[Grid, Grid]]], Callable[[Grid], Grid] | None], bool], ...] = (
        ("CAVITY_FILL_BY_ATTR", induce_cavity_fill_by_attribute, False),
        ("OCCLUSION_INPAINT", induce_occlusion_inpaint, False),
        ("AXIS_REFLECTION", induce_axis_reflection, False),
        ("ROW_COL_LINE_PROJECTION", induce_row_col_line_projection, False),
        ("MONOTONE_FIXPOINT_FLOOD", induce_monotone_fixpoint_flood, False),
        ("OBJECT_TRANSLATION", induce_object_translation, False),
        ("ANCHOR_COPY_OR_SNAP", induce_anchor_copy_or_snap, False),
        ("MARKER_TRANSFER_OR_STAMP", induce_marker_transfer_and_stamp, False),
        ("KEYPOINT_D4_TEMPLATE_STAMP", induce_keypoint_d4_template_registration, False),
        ("CONTEXTUAL_ATTRACTOR_OR_POINTER", induce_contextual_attractor_or_pointer_physics, False),
        ("OBJECT_SLIDE_PHYSICS", induce_object_slide_physics, False),
        ("CONTEXTUAL_LEGEND_RECOLOR", induce_contextual_legend_recolor, False),
        ("BIPARTITE_SCENE_GRAPH_DPO", induce_bipartite_scene_graph_dpo, False),
        ("RELATIONAL_OBJECT_KINEMATICS", induce_relational_object_kinematics, True),
        ("GALOIS_OBJECT_DELTA_VS", induce_galois_object_delta_version_space, True),
        ("RELATIONAL_SCENE_APARTNESS", induce_relational_scene_apartness_transducer, True),
        ("SEED_NEIGHBORHOOD_STENCIL", induce_seed_neighborhood_stencil, True),
        ("OBJECT_PROPERTY_RECOLOR", induce_object_property_recolor, True),
        ("LOCAL_3x3_CA_LOO", induce_local_3x3_ca, True),
    )

    def _build_partitions(cur_pairs: Sequence[tuple[Grid, Grid]]) -> list[tuple[str, list[tuple[Grid, Grid]]]]:
        parts: list[tuple[str, tuple[tuple[Grid, Grid], ...]]] = []
        for rname in ("in_x_nonbg_tgt", "fresh_tgt", "add_on_bg", "erase_to_bg", "rank_max_tgt", "rank_min_tgt"):
            sub_p: list[tuple[Grid, Grid]] = []
            ok_r = True
            for x, y in cur_pairs:
                bg = bg_color_of(x)
                x_cols = {v for row in x for v in row if v != bg}
                cnt = Counter(y[r][c] for r in range(len(y)) for c in range(len(y[0])) if x[r][c] != y[r][c])
                if not cnt:
                    ok_r = False
                    break
                max_c = max(cnt.items(), key=lambda kv: (kv[1], kv[0]))[0]
                min_c = min(cnt.items(), key=lambda kv: (kv[1], kv[0]))[0]

                def _keep(rr: int, cc: int) -> bool:
                    if x[rr][cc] == y[rr][cc]:
                        return False
                    yv, xv = y[rr][cc], x[rr][cc]
                    if rname == "in_x_nonbg_tgt":
                        return yv in x_cols
                    if rname == "fresh_tgt":
                        return yv not in x_cols and yv != bg
                    if rname == "add_on_bg":
                        return xv == bg and yv != bg
                    if rname == "erase_to_bg":
                        return yv == bg
                    if rname == "rank_max_tgt":
                        return yv == max_c
                    return yv == min_c

                sy = tuple(tuple(y[r][c] if _keep(r, c) else x[r][c] for c in range(len(y[0]))) for r in range(len(y)))
                dt = sum(cnt.values())
                ds = sum(1 for r in range(len(y)) for c in range(len(y[0])) if x[r][c] != sy[r][c])
                if not (0 < ds < dt):
                    ok_r = False
                    break
                sub_p.append((x, sy))
            if ok_r:
                parts.append((rname, tuple(sub_p)))

        tgt_sets = [{y[r][c] for r in range(len(y)) for c in range(len(y[0])) if x[r][c] != y[r][c]} for x, y in cur_pairs]
        for c_val in sorted(set.intersection(*tgt_sets))[:4]:
            sub_c: list[tuple[Grid, Grid]] = []
            ok_c = True
            for x, y in cur_pairs:
                sy = tuple(tuple(y[r][k] if (x[r][k] != y[r][k] and y[r][k] == c_val) else x[r][k] for k in range(len(y[0]))) for r in range(len(y)))
                dt = sum(1 for r in range(len(y)) for k in range(len(y[0])) if x[r][k] != y[r][k])
                ds = sum(1 for r in range(len(y)) for k in range(len(y[0])) if x[r][k] != sy[r][k])
                if not (0 < ds < dt):
                    ok_c = False
                    break
                sub_c.append((x, sy))
            if ok_c:
                parts.append((f"tgt={c_val}", tuple(sub_c)))

        dedup: list[tuple[str, list[tuple[Grid, Grid]]]] = []
        seen_sp: set[tuple[tuple[Grid, Grid], ...]] = set()
        for lbl, sp in parts:
            if sp not in seen_sp:
                seen_sp.add(sp)
                dedup.append((lbl, list(sp)))
        return dedup[:6]

    visited_states: set[tuple[Grid, ...]] = set()

    def _step(cur_pairs: Sequence[tuple[Grid, Grid]], depth: int) -> tuple[str, Callable[[Grid], Grid]] | None:
        if time.perf_counter() > dl:
            return None
        skey = tuple(x for x, _ in cur_pairs)
        if skey in visited_states:
            return None
        visited_states.add(skey)
        if depth > 1:
            for nm, fn, need_loo in sub_synths:
                if time.perf_counter() > dl:
                    return None
                try:
                    ind = fn(cur_pairs)
                except Exception:
                    ind = None
                if ind is not None:
                    if need_loo and len(cur_pairs) >= 2 and not _passes_loo_pair_gate(fn, cur_pairs):
                        continue
                    return (nm, ind)
        if depth >= max_depth:
            return None
        for plbl, sub_pairs in _build_partitions(cur_pairs):
            if time.perf_counter() > dl:
                return None
            for nm, fn, need_loo in sub_synths:
                if time.perf_counter() > dl:
                    return None
                try:
                    ind1 = fn(sub_pairs)
                except Exception:
                    ind1 = None
                if ind1 is None:
                    continue
                if need_loo and len(sub_pairs) >= 2 and not _passes_loo_pair_gate(fn, sub_pairs):
                    continue
                rem_pairs: list[tuple[Grid, Grid]] = []
                ok_sh = True
                for x, y in cur_pairs:
                    try:
                        s1 = ind1(x)
                    except Exception:
                        ok_sh = False
                        break
                    if grid_dims(s1) != grid_dims(y):
                        ok_sh = False
                        break
                    d0 = sum(1 for r in range(len(y)) for c in range(len(y[0])) if x[r][c] != y[r][c])
                    d1 = sum(1 for r in range(len(y)) for c in range(len(y[0])) if s1[r][c] != y[r][c])
                    if not (0 < d1 < d0):
                        ok_sh = False
                        break
                    rem_pairs.append((s1, y))
                if not ok_sh:
                    continue
                tail = _step(rem_pairs, depth + 1)
                if tail is not None:
                    tnm, tind = tail
                    return (f"DCC[{plbl}:{nm}] >> {tnm}", lambda g, _a=ind1, _b=tind: _b(_a(g)))
        return None

    res = _step(train_pairs, 1)
    if res is None:
        return None
    if verify_loo and len(train_pairs) >= 3:
        ok_loo = _passes_loo_pair_gate(
            lambda sp: (induce_popper_dcc_xfta_chain(sp, deadline=time.perf_counter() + 0.20, max_depth=max_depth, verify_loo=False) or ("", None))[1],  # type: ignore[return-value]
            train_pairs,
        )
        if not ok_loo:
            return None
    return res


def induce_shape_homomorphism_witness(
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> Callable[[Grid], Grid] | None:
    """Wave-10 Core-Knowledge Shape-Homomorphism Witness Inducer (`0` task IDs, `0` memorized grids):
    1. Per-quadrant O(1)-intersected Dihedral D4 2x2 quad (`2H x 2W`, including pinwheel & mirror quads).
    2. Separator-delimited cell-grid summary homomorphism (`(R_cells, C_cells)`).
    3. 4-corner pin crop (inclusive or strict interior) & symmetry-inpainted mask-bbox extraction.
    """
    if not train_pairs:
        return None
    if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    d4_ops: tuple[tuple[str, Callable[[Grid], Grid]], ...] = (
        ("id", op_identity),
        ("flip_h", op_flip_h),
        ("flip_v", op_flip_v),
        ("rot180", op_rot180),
        ("rot90", op_rot90),
        ("rot270", op_rot270),
        ("transpose", op_transpose),
        ("anti_transpose", op_anti_transpose),
    )
    d4_map = dict(d4_ops)

    # Law 1: Exact 2x2 Dihedral D4 Quadrant Homomorphism (O(32) factored intersection!)
    if all(grid_dims(y) == (2 * grid_dims(x)[0], 2 * grid_dims(x)[1]) for x, y in train_pairs):
        quad_cands: list[set[str]] = [{nm for nm, _ in d4_ops} for _ in range(4)]
        for x, y in train_pairs:
            h, w = grid_dims(x)
            sub_targets = (
                tuple(y[r][:w] for r in range(h)),
                tuple(y[r][w:] for r in range(h)),
                tuple(y[h + r][:w] for r in range(h)),
                tuple(y[h + r][w:] for r in range(h)),
            )
            for qi in range(4):
                matched = {nm for nm, fn in d4_ops if grid_dims(fn(x)) == (h, w) and fn(x) == sub_targets[qi]}
                quad_cands[qi] &= matched
        if all(quad_cands):
            order_pref = [nm for nm, _ in d4_ops]
            chosen = tuple(min(qs, key=lambda k: order_pref.index(k)) for qs in quad_cands)

            def _apply_d4_quad(g: Grid, _q: tuple[str, ...] = chosen) -> Grid:
                tl = d4_map[_q[0]](g)
                tr = d4_map[_q[1]](g)
                bl = d4_map[_q[2]](g)
                br = d4_map[_q[3]](g)
                top_rows = [tl[r] + tr[r] for r in range(len(tl))]
                bot_rows = [bl[r] + br[r] for r in range(len(bl))]
                return tuple(top_rows + bot_rows)

            if all(_apply_d4_quad(x) == y for x, y in train_pairs):
                return _apply_d4_quad

    # Law 2: Separator-Delimited Cell-Grid Compression (`x` split by full uniform separator rows/cols -> `(R_b, C_b)`)
    def _split_by_separators(g: Grid) -> tuple[list[list[Grid]], int] | None:
        h, w = grid_dims(g)
        if h < 3 or w < 3:
            return None
        bg = bg_color_of(g)
        # Find separator color whose full uniform rows/cols partition g into non-empty bands
        colors = {v for row in g for v in row}
        for sc in sorted(colors, key=lambda c: (c == bg, c)):
            r_seps = [r for r in range(h) if all(g[r][c] == sc for c in range(w))]
            c_seps = [c for c in range(w) if all(g[r][c] == sc for r in range(h))]
            if not r_seps and not c_seps:
                continue
            r_bounds = [-1] + r_seps + [h]
            c_bounds = [-1] + c_seps + [w]
            r_spans = [(r_bounds[i] + 1, r_bounds[i + 1]) for i in range(len(r_bounds) - 1) if r_bounds[i] + 1 < r_bounds[i + 1]]
            c_spans = [(c_bounds[j] + 1, c_bounds[j + 1]) for j in range(len(c_bounds) - 1) if c_bounds[j] + 1 < c_bounds[j + 1]]
            if len(r_spans) >= 1 and len(c_spans) >= 1 and (len(r_spans) > 1 or len(c_spans) > 1):
                cells_grid = [
                    [tuple(g[r][c0:c1] for r in range(r0, r1)) for (c0, c1) in c_spans]
                    for (r0, r1) in r_spans
                ]
                return (cells_grid, sc)
        return None

    parsed_seps = [_split_by_separators(x) for x, _ in train_pairs]
    if all(ps is not None for ps in parsed_seps):
        dims_ok = all(
            (len(ps[0]), len(ps[0][0])) == grid_dims(y)  # type: ignore[index]
            for ps, (_, y) in zip(parsed_seps, train_pairs)
        )
        if dims_ok:
            # Mode A: dominant non-(bg, sep) color in cell, else 0/bg
            for empty_default_mode in ("zero", "bg"):
                ok_dom = True
                for ps, (x, y) in zip(parsed_seps, train_pairs):
                    assert ps is not None
                    cgrid, sc = ps
                    bg = bg_color_of(x)
                    dflt = 0 if empty_default_mode == "zero" else bg
                    for br in range(len(cgrid)):
                        for bc in range(len(cgrid[0])):
                            vals = [v for row in cgrid[br][bc] for v in row if v != sc and v != bg]
                            pred_v = Counter(vals).most_common(1)[0][0] if vals else dflt
                            if pred_v != y[br][bc]:
                                ok_dom = False
                                break
                        if not ok_dom:
                            break
                    if not ok_dom:
                        break
                if ok_dom:
                    def _apply_sep_dom(g: Grid, _edm: str = empty_default_mode) -> Grid:
                        sp = _split_by_separators(g)
                        if sp is None:
                            return g
                        cg, sc = sp
                        bg = bg_color_of(g)
                        dflt = 0 if _edm == "zero" else bg
                        return tuple(
                            tuple(
                                Counter([v for row in cg[r][c] for v in row if v != sc and v != bg]).most_common(1)[0][0]
                                if [v for row in cg[r][c] for v in row if v != sc and v != bg]
                                else dflt
                                for c in range(len(cg[0]))
                            )
                            for r in range(len(cg))
                        )
                    return _apply_sep_dom

            # Mode B: boolean presence of non-(bg, sep) mapped to constant `(true_c, false_c)` across all pairs
            tf_map: dict[bool, int] = {}
            ok_tf = True
            for ps, (x, y) in zip(parsed_seps, train_pairs):
                assert ps is not None
                cgrid, sc = ps
                bg = bg_color_of(x)
                for br in range(len(cgrid)):
                    for bc in range(len(cgrid[0])):
                        has_fg = any(v != sc and v != bg for row in cgrid[br][bc] for v in row)
                        yv = y[br][bc]
                        if has_fg in tf_map and tf_map[has_fg] != yv:
                            ok_tf = False
                            break
                        tf_map[has_fg] = yv
                    if not ok_tf:
                        break
                if not ok_tf:
                    break
            if ok_tf and len(tf_map) == 2 and tf_map[True] != tf_map[False]:
                tc_v, fc_v = tf_map[True], tf_map[False]

                def _apply_sep_bool(g: Grid, _tc: int = tc_v, _fc: int = fc_v) -> Grid:
                    sp = _split_by_separators(g)
                    if sp is None:
                        return g
                    cg, sc = sp
                    bg = bg_color_of(g)
                    return tuple(
                        tuple(_tc if any(v != sc and v != bg for row in cg[r][c] for v in row) else _fc for c in range(len(cg[0])))
                        for r in range(len(cg))
                    )
                return _apply_sep_bool

    # Law 3: 4-Corner Pin Bounding-Box Extraction (inclusive or strict interior)
    if all(grid_dims(y)[0] <= grid_dims(x)[0] and grid_dims(y)[1] <= grid_dims(x)[1] for x, y in train_pairs):
        for interior in (False, True):
            ok_pin = True
            for x, y in train_pairs:
                bg = bg_color_of(x)
                cnt = Counter(v for row in x for v in row if v != bg)
                pin_colors = [c for c, k in cnt.items() if k == 4]
                matched_one = False
                # Prefer unique 4-pixel minority color
                if len(pin_colors) == 1:
                    pc = pin_colors[0]
                    pts = [(r, c) for r in range(len(x)) for c in range(len(x[0])) if x[r][c] == pc]
                    rs = sorted({r for r, _ in pts})
                    cs = sorted({c for _, c in pts})
                    if len(rs) == 2 and len(cs) == 2:
                        r0, r1 = (rs[0] + 1, rs[1] - 1) if interior else (rs[0], rs[1])
                        c0, c1 = (cs[0] + 1, cs[1] - 1) if interior else (cs[0], cs[1])
                        if 0 <= r0 <= r1 < len(x) and 0 <= c0 <= c1 < len(x[0]):
                            sub = tuple(x[r][c0:c1 + 1] for r in range(r0, r1 + 1))
                            if sub == y:
                                matched_one = True
                if not matched_one:
                    ok_pin = False
                    break
            if ok_pin:
                def _apply_pin_crop(g: Grid, _in: bool = interior) -> Grid:
                    bg = bg_color_of(g)
                    cnt = Counter(v for row in g for v in row if v != bg)
                    pcs = [c for c, k in cnt.items() if k == 4]
                    if len(pcs) != 1:
                        return g
                    pts = [(r, c) for r in range(len(g)) for c in range(len(g[0])) if g[r][c] == pcs[0]]
                    rs, cs = sorted({r for r, _ in pts}), sorted({c for _, c in pts})
                    if len(rs) != 2 or len(cs) != 2:
                        return g
                    r0, r1 = (rs[0] + 1, rs[1] - 1) if _in else (rs[0], rs[1])
                    c0, c1 = (cs[0] + 1, cs[1] - 1) if _in else (cs[0], cs[1])
                    if 0 <= r0 <= r1 < len(g) and 0 <= c0 <= c1 < len(g[0]):
                        return tuple(g[r][c0:c1 + 1] for r in range(r0, r1 + 1))
                    return g
                return _apply_pin_crop

    return None


def induce_relational_object_kinematics(
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> Callable[[Grid], Grid] | None:
    """Wave-10 Core-Knowledge Multi-Object Kinematics & Keypoint Stamp Inducer (`0` task IDs):
    1. Multi-color keypoint template-to-marker registration & stamp (`keep_template` in `{True, False}`).
    2. Typed collinear orthogonal/diagonal ray-bridge (`under` existing objects on `bg`).
    3. Obstacle-stopping rigid contact slide of mobile single-color objects toward unique attractor color.
    """
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    # Law 1: Multi-Color Keypoint Template-to-Marker Stamp (`keep_template` in `{True, False}`)
    for conn8 in (True, False):
        for keep_tmpl in (True, False):
            ok_stamp = True
            for x, y in train_pairs:
                h, w = grid_dims(x)
                bg = bg_color_of(x)
                objs = _extract_objects_cached(x, bg, conn8, False)
                multi = [o for o in objs if o.n_colors >= 2 and o.area >= 2]
                singles = [o for o in objs if o.n_colors == 1 and o.area == 1]
                if len(multi) != 1 or not singles:
                    ok_stamp = False
                    break
                tmpl = multi[0]
                marker_colors = {o.color for o in singles}
                # Find unique keypoint color appearing exactly once inside template `tmpl` and matching singleton markers
                tmpl_counts = Counter(x[r][c] for r, c in tmpl.cells)
                cand_pins = [c for c, k in tmpl_counts.items() if k == 1 and c in marker_colors]
                if len(cand_pins) != 1:
                    ok_stamp = False
                    break
                pin_c = cand_pins[0]
                pin_rc = next((r, c) for r, c in tmpl.cells if x[r][c] == pin_c)
                offsets = [(r - pin_rc[0], c - pin_rc[1], x[r][c]) for r, c in tmpl.cells]
                canvas = [list(row) for row in x]
                if not keep_tmpl:
                    for r, c in tmpl.cells:
                        canvas[r][c] = bg
                for mk in singles:
                    if mk.color != pin_c:
                        continue
                    mr, mc = mk.cells[0]
                    for dr, dc, vc in offsets:
                        nr, nc = mr + dr, mc + dc
                        if 0 <= nr < h and 0 <= nc < w:
                            canvas[nr][nc] = vc
                if tuple(tuple(row) for row in canvas) != y:
                    ok_stamp = False
                    break
            if ok_stamp:
                def _apply_keypoint_stamp(g: Grid, _c8: bool = conn8, _kt: bool = keep_tmpl) -> Grid:
                    h, w = grid_dims(g)
                    bg = bg_color_of(g)
                    objs = _extract_objects_cached(g, bg, _c8, False)
                    multi = [o for o in objs if o.n_colors >= 2 and o.area >= 2]
                    singles = [o for o in objs if o.n_colors == 1 and o.area == 1]
                    if len(multi) != 1 or not singles:
                        return g
                    tmpl = multi[0]
                    mcols = {o.color for o in singles}
                    tcnt = Counter(g[r][c] for r, c in tmpl.cells)
                    cpins = [c for c, k in tcnt.items() if k == 1 and c in mcols]
                    if len(cpins) != 1:
                        return g
                    pin_c = cpins[0]
                    prc = next((r, c) for r, c in tmpl.cells if g[r][c] == pin_c)
                    offs = [(r - prc[0], c - prc[1], g[r][c]) for r, c in tmpl.cells]
                    canv = [list(row) for row in g]
                    if not _kt:
                        for r, c in tmpl.cells:
                            canv[r][c] = bg
                    for mk in singles:
                        if mk.color == pin_c:
                            mr, mc = mk.cells[0]
                            for dr, dc, vc in offs:
                                nr, nc = mr + dr, mc + dc
                                if 0 <= nr < h and 0 <= nc < w:
                                    canv[nr][nc] = vc
                    return tuple(tuple(row) for row in canv)
                return _apply_keypoint_stamp

    # Law 2: Same-Color Collinear Anchor Bridge with Learned Constant or Self Bridge Color (`orth` / `diag` / `both`)
    for axis_mode in ("orth", "diag", "both"):
        # Check whether bridging same-color singleton/small anchors on `bg` with either `self_color` or a single invariant bridge color matches all pairs
        inferred_bridge_colors: set[int] | None = None
        self_ok = True
        for x, y in train_pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            by_col: dict[int, list[tuple[int, int]]] = defaultdict(list)
            for r in range(h):
                for c in range(w):
                    if x[r][c] != bg:
                        by_col[x[r][c]].append((r, c))
            # Build expected bridge mask
            bridge_cells: list[tuple[int, int, int]] = []
            for ac, pts in by_col.items():
                if len(pts) < 2 or len(pts) > 12:
                    continue
                for i in range(len(pts)):
                    r1, c1 = pts[i]
                    for j in range(i + 1, len(pts)):
                        r2, c2 = pts[j]
                        dr, dc = r2 - r1, c2 - c1
                        is_orth = (dr == 0 or dc == 0)
                        is_diag = (abs(dr) == abs(dc) and dr != 0)
                        if (axis_mode == "orth" and not is_orth) or (axis_mode == "diag" and not is_diag) or (axis_mode == "both" and not (is_orth or is_diag)):
                            continue
                        steps = max(abs(dr), abs(dc))
                        sr = 0 if dr == 0 else (1 if dr > 0 else -1)
                        sc = 0 if dc == 0 else (1 if dc > 0 else -1)
                        for k in range(1, steps):
                            rr, cc = r1 + k * sr, c1 + k * sc
                            if x[rr][cc] == bg:
                                bridge_cells.append((rr, cc, ac))
            if not bridge_cells:
                self_ok = False
                inferred_bridge_colors = set()
                break
            # Check self-color bridge
            canv_self = [list(row) for row in x]
            for rr, cc, ac in bridge_cells:
                canv_self[rr][cc] = ac
            if tuple(tuple(row) for row in canv_self) != y:
                self_ok = False
            # Check constant bridge color
            b_cols_here = {y[rr][cc] for rr, cc, _ in bridge_cells}
            if len(b_cols_here) == 1:
                bc_only = next(iter(b_cols_here))
                canv_c = [list(row) for row in x]
                for rr, cc, _ in bridge_cells:
                    canv_c[rr][cc] = bc_only
                if tuple(tuple(row) for row in canv_c) == y:
                    inferred_bridge_colors = b_cols_here if inferred_bridge_colors is None else (inferred_bridge_colors & b_cols_here)
                else:
                    inferred_bridge_colors = set()
            else:
                inferred_bridge_colors = set()

        if self_ok or (inferred_bridge_colors and len(inferred_bridge_colors) == 1):
            const_bc = None if self_ok else next(iter(inferred_bridge_colors))  # type: ignore[arg-type]

            def _apply_collinear_bridge(g: Grid, _am: str = axis_mode, _cbc: int | None = const_bc) -> Grid:
                h, w = grid_dims(g)
                bg = bg_color_of(g)
                by_c: dict[int, list[tuple[int, int]]] = defaultdict(list)
                for r in range(h):
                    for c in range(w):
                        if g[r][c] != bg:
                            by_c[g[r][c]].append((r, c))
                canv = [list(row) for row in g]
                for ac, pts in by_c.items():
                    if len(pts) < 2 or len(pts) > 12:
                        continue
                    for i in range(len(pts)):
                        r1, c1 = pts[i]
                        for j in range(i + 1, len(pts)):
                            r2, c2 = pts[j]
                            dr, dc = r2 - r1, c2 - c1
                            is_orth = (dr == 0 or dc == 0)
                            is_diag = (abs(dr) == abs(dc) and dr != 0)
                            if (_am == "orth" and not is_orth) or (_am == "diag" and not is_diag) or (_am == "both" and not (is_orth or is_diag)):
                                continue
                            steps = max(abs(dr), abs(dc))
                            sr = 0 if dr == 0 else (1 if dr > 0 else -1)
                            sc = 0 if dc == 0 else (1 if dc > 0 else -1)
                            for k in range(1, steps):
                                rr, cc = r1 + k * sr, c1 + k * sc
                                if g[rr][cc] == bg:
                                    canv[rr][cc] = ac if _cbc is None else _cbc
                return tuple(tuple(row) for row in canv)

            return _apply_collinear_bridge

    # Law 3: Rigid Obstacle-Stopping Contact Slide toward Largest Full-Span Attractor Bar
    def _simulate_slide_to_bar(g: Grid) -> Grid | None:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        objs = _extract_objects_cached(g, bg, False, True)
        if len(objs) < 2:
            return None
        bars = [o for o in objs if (o.height == h and o.width >= 1) or (o.width == w and o.height >= 1)]
        if len(bars) != 1:
            return None
        bar = bars[0]
        canv = [[bg] * w for _ in range(h)]
        for r, c in bar.cells:
            canv[r][c] = bar.color
        mobiles = [o for o in objs if o is not bar]
        # Sort mobiles closest-to-bar first so stacked objects stop cleanly against one another
        if bar.height == h:
            bar_c = bar.left
            mobiles.sort(key=lambda o: min(abs(c - bar_c) for _, c in o.cells))
        else:
            bar_r = bar.top
            mobiles.sort(key=lambda o: min(abs(r - bar_r) for r, _ in o.cells))
        for mob in mobiles:
            if bar.height == h:
                dc = 1 if mob.right < bar.left else (-1 if mob.left > bar.right else 0)
                dr = 0
            else:
                dr = 1 if mob.bottom < bar.top else (-1 if mob.top > bar.bottom else 0)
                dc = 0
            cur_cells = list(mob.cells)
            if dr != 0 or dc != 0:
                while True:
                    nxt = [(r + dr, c + dc) for r, c in cur_cells]
                    if all(0 <= nr < h and 0 <= nc < w and canv[nr][nc] == bg for nr, nc in nxt):
                        cur_cells = nxt
                    else:
                        break
            for r, c in cur_cells:
                canv[r][c] = mob.color
        return tuple(tuple(row) for row in canv)

    ok_bar_slide = True
    for x, y in train_pairs:
        sim = _simulate_slide_to_bar(x)
        if sim is None or sim != y:
            ok_bar_slide = False
            break
    if ok_bar_slide:
        return lambda g: _simulate_slide_to_bar(g) or g

    return None


def induce_d4_c4_orbit_consensus(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Wave-11 Group-Orbit Consensus Completion (`C4`, `V4`, `D4`, and Divider-Panel Orbits).

    General group-theoretic inpainting & panel-consensus law (`0` task templates):
      1. Whole-grid subgroup orbits (`C4` 90-deg rotations, `V4` Klein reflections, `D4` dihedral):
         identifies the unique corruption/mask color `m_col` overwritten by non-mask orbit consensus.
      2. Divider-separated equal-shape subpanels (` translational` or `C4` panel orbits):
         reconstructs the uncorrupted latent panel and projects either the repaired full grid or
         the single reconstructed subpanel (when `grid_dims(y) == panel_dims`).
    """
    if not train_pairs:
        return None

    def _orbit_coords(h: int, w: int, group: str, r: int, c: int) -> list[tuple[int, int]]:
        pts = [(r, c)]
        if group in ("V4", "D4"):
            pts.extend([(r, w - 1 - c), (h - 1 - r, c), (h - 1 - r, w - 1 - c)])
        if h == w and group in ("C4", "D4"):
            pts.extend([(c, h - 1 - r), (h - 1 - r, w - 1 - c), (w - 1 - c, r)])
        if h == w and group == "D4":
            pts.extend([(c, r), (w - 1 - c, h - 1 - r)])
        return list(dict.fromkeys(pts))

    # Mode 1: Same-shape whole-grid group-orbit consensus (`C4`, `V4`, `D4`)
    if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        for grp in ("C4", "V4", "D4"):
            if grp in ("C4", "D4") and not all(len(x) == len(x[0]) for x, _ in train_pairs):
                continue

            # Candidate mask color per grid: either `bg_color_of(x)` or a fixed color `mc` across pairs
            mask_modes: list[tuple[str, int | None]] = [("bg", None)]
            changed_src_colors: set[int] = set()
            for x, y in train_pairs:
                for r in range(len(x)):
                    for c in range(len(x[0])):
                        if x[r][c] != y[r][c]:
                            changed_src_colors.add(x[r][c])
            if len(changed_src_colors) == 1:
                only_mc = next(iter(changed_src_colors))
                mask_modes.insert(0, ("const", only_mc))

            for m_kind, m_fixed in mask_modes:
                def _apply_grp(g: Grid, _g_nm: str = grp, _mk: str = m_kind, _mf: int | None = m_fixed) -> Grid | None:
                    h, w = grid_dims(g)
                    if _g_nm in ("C4", "D4") and h != w:
                        return None
                    mc = bg_color_of(g) if _mk == "bg" else int(_mf or 0)
                    out = [list(row) for row in g]
                    for r in range(h):
                        for c in range(w):
                            if g[r][c] != mc:
                                continue
                            orb = _orbit_coords(h, w, _g_nm, r, c)
                            vals = [g[rr][cc] for rr, cc in orb if g[rr][cc] != mc]
                            if vals:
                                cnt = Counter(vals)
                                top_v, top_n = cnt.most_common(1)[0]
                                if list(cnt.values()).count(top_n) == 1:
                                    out[r][c] = top_v
                    return tuple(tuple(row) for row in out)

                if all(_apply_grp(x) == y for x, y in train_pairs):
                    return lambda g, _fn=_apply_grp: _fn(g) or g

    # Mode 2: Divider-panel translational / C4 consensus -> output single reconstructed panel!
    def _reconstruct_panel(g: Grid, use_c4: bool) -> Grid | None:
        panels_info = detect_divider_panels(g)
        if panels_info is None:
            return None
        _div_c, panel_grid = panels_info
        flat_panels = [p for row_p in panel_grid for p in row_p]
        if len(flat_panels) < 2:
            return None
        ph, pw = grid_dims(flat_panels[0])
        if ph == 0 or pw == 0 or not all(grid_dims(p) == (ph, pw) for p in flat_panels):
            return None
        if use_c4 and (ph != pw or len(flat_panels) != 4):
            return None
        aligned: list[Grid] = []
        if not use_c4:
            aligned = flat_panels
        else:
            # 2x2 quadrants `[TL, TR, BL, BR]` aligned to TL frame under C4
            aligned = [
                flat_panels[0],
                op_rot270(flat_panels[1]),
                op_rot90(flat_panels[2]),
                op_rot180(flat_panels[3]),
            ]
        bg = bg_color_of(g)
        res = [[bg] * pw for _ in range(ph)]
        for r in range(ph):
            for c in range(pw):
                vals = [ap[r][c] for ap in aligned if ap[r][c] != bg]
                if vals:
                    res[r][c] = Counter(vals).most_common(1)[0][0]
                else:
                    res[r][c] = aligned[0][r][c]
        return tuple(tuple(row) for row in res)

    for use_c4_flag in (False, True):
        if all(_reconstruct_panel(x, use_c4_flag) == y for x, y in train_pairs):
            return lambda g, _uc=use_c4_flag: _reconstruct_panel(g, _uc) or g

    return None


def induce_contextual_object_decision_tree(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Wave-11 `Cell-Tree` / `distinction_creation_v1` Contextual Multi-Rule Object Decision Tree.

    Partitions foreground objects by an induced structural distinction key (`color`, `has_hole`,
    `is_square`, `is_singleton`) and learns exact per-branch local object morphisms (`KEEP`, `ERASE`,
    `RECOLOR(c)`, `FILL_BBOX(c)`, `FILL_HOLES(c)`, `ABSORB_ADJACENT_SINGLETON_TO_CENTER`),
    enforcing strict consistency across all training pairs (`0` templates).
    """
    if len(train_pairs) < 2 or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    # Branch Type A: Marker-Block Contextual Interaction (e.g., singleton pixel `m` adjacent to block `B`:
    # depending on `B.color`, either stamp `m` at `B`'s center & erase outer `m`, or erase `B` & extend `m`!)
    def _try_marker_block_interaction() -> Callable[[Grid], Grid] | None:
        branch_action_by_bcolor: dict[int, str] = {}
        marker_color_seen: set[int] = set()
        for x, y in train_pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            if bg_color_of(y) != bg:
                return None
            objs = _extract_objects_cached(x, bg, False, True)
            if len(objs) < 2 or len(objs) > 24:
                return None
            singletons = [o for o in objs if o.area == 1]
            blocks = [o for o in objs if o.area >= 4]
            if not singletons or not blocks:
                return None
            paired_s: set[int] = set()
            for b_idx, blk in enumerate(blocks):
                r0, c0, r1, c1 = blk.bbox
                adj_s = [
                    (s_idx, s)
                    for s_idx, s in enumerate(singletons)
                    if (r0 - 1 <= s.top <= r1 + 1 and c0 - 1 <= s.left <= c1 + 1)
                ]
                if len(adj_s) != 1:
                    continue
                s_idx, mk = adj_s[0]
                paired_s.add(s_idx)
                marker_color_seen.add(mk.color)
                mr, mc = mk.top, mk.left
                cr, cc = (r0 + r1) // 2, (c0 + c1) // 2
                # Inspect what `y` did on `blk.bbox` + `(mr, mc)`
                if (r1 - r0) % 2 == 0 and (c1 - c0) % 2 == 0 and y[cr][cc] == mk.color and y[mr][mc] == bg:
                    act = "CENTER_ABSORB"
                elif all(y[r][c] in (bg, mk.color) for r, c in blk.cells) and y[mr][mc] == mk.color:
                    act = "ERASE_BLOCK_EXTEND_INWARD"
                elif all(y[r][c] == mk.color for r, c in blk.cells) and y[mr][mc] == bg:
                    act = "RECOLOR_BLOCK_TO_MARKER"
                else:
                    return None
                prev = branch_action_by_bcolor.get(blk.color)
                if prev is not None and prev != act:
                    return None
                branch_action_by_bcolor[blk.color] = act
        if not branch_action_by_bcolor:
            return None

        def _exec_marker_block(g: Grid, _rules: dict[int, str] = dict(branch_action_by_bcolor)) -> Grid:
            h, w = grid_dims(g)
            bg = bg_color_of(g)
            objs = _extract_objects_cached(g, bg, False, True)
            singletons = [o for o in objs if o.area == 1]
            blocks = [o for o in objs if o.area >= 4]
            out = [list(row) for row in g]
            for blk in blocks:
                act = _rules.get(blk.color)
                if act is None:
                    continue
                r0, c0, r1, c1 = blk.bbox
                adj_s = [s for s in singletons if (r0 - 1 <= s.top <= r1 + 1 and c0 - 1 <= s.left <= c1 + 1)]
                if len(adj_s) != 1:
                    continue
                mk = adj_s[0]
                mr, mc = mk.top, mk.left
                if act == "CENTER_ABSORB":
                    out[mr][mc] = bg
                    out[(r0 + r1) // 2][(c0 + c1) // 2] = mk.color
                elif act == "ERASE_BLOCK_EXTEND_INWARD":
                    for r, c in blk.cells:
                        out[r][c] = bg
                    dr = 1 if mr < r0 else (-1 if mr > r1 else 0)
                    dc = 1 if mc < c0 else (-1 if mc > c1 else 0)
                    if 0 <= mr + dr < h and 0 <= mc + dc < w:
                        out[mr + dr][mc + dc] = mk.color
                elif act == "RECOLOR_BLOCK_TO_MARKER":
                    out[mr][mc] = bg
                    for r, c in blk.cells:
                        out[r][c] = mk.color
            return tuple(tuple(row) for row in out)

        if all(_exec_marker_block(x) == y for x, y in train_pairs):
            return _exec_marker_block
        return None

    mb_fn = _try_marker_block_interaction()
    if mb_fn is not None:
        return mb_fn

    # Branch Type B: Partition Foreground Objects by Feature (`has_hole`, `is_square`, `area == 1`, `color`)
    # -> Per-branch action (`KEEP`, `ERASE`, `RECOLOR:c`, `FILL_INTERIOR:c`)
    key_extractors: tuple[tuple[str, Callable[[GridObject], Any]], ...] = (
        ("has_hole", lambda o: o.n_holes > 0),
        ("n_holes", lambda o: o.n_holes),
        ("is_square_solid", lambda o: (o.height == o.width) and (o.area == o.height * o.width)),
        ("is_singleton", lambda o: o.area == 1),
        ("color", lambda o: o.color),
    )
    for _k_name, k_fn in key_extractors:
        rule_table: dict[Any, tuple[str, int]] = {}
        consistent = True
        non_trivial = False
        for x, y in train_pairs:
            bg = bg_color_of(x)
            objs = _extract_objects_cached(x, bg, False, True)
            if not objs or len(objs) > 32:
                consistent = False
                break
            for o in objs:
                kv = k_fn(o)
                y_vals = [y[r][c] for r, c in o.cells]
                if all(v == o.color for v in y_vals):
                    # Check if enclosed bbox interior changed from `bg` to a single fill color `fc`
                    r0, c0, r1, c1 = o.bbox
                    cell_set = set(o.cells)
                    bg_inside = [(r, c) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1) if (r, c) not in cell_set and x[r][c] == bg]
                    if bg_inside and len({y[r][c] for r, c in bg_inside}) == 1 and y[bg_inside[0][0]][bg_inside[0][1]] != bg:
                        act_t = ("FILL_BBOX_BG", y[bg_inside[0][0]][bg_inside[0][1]])
                        non_trivial = True
                    else:
                        act_t = ("KEEP", 0)
                elif all(v == bg for v in y_vals):
                    act_t = ("ERASE", 0)
                    non_trivial = True
                elif len(set(y_vals)) == 1:
                    act_t = ("RECOLOR", y_vals[0])
                    non_trivial = True
                else:
                    consistent = False
                    break
                prev_r = rule_table.get(kv)
                if prev_r is not None and prev_r != act_t:
                    consistent = False
                    break
                rule_table[kv] = act_t
            if not consistent:
                break
        if not consistent or not non_trivial or len(set(rule_table.values())) < 2:
            continue

        def _exec_obj_tree(
            g: Grid,
            _kf: Callable[[GridObject], Any] = k_fn,
            _rt: dict[Any, tuple[str, int]] = dict(rule_table),
        ) -> Grid:
            bg = bg_color_of(g)
            objs = _extract_objects_cached(g, bg, False, True)
            out = [list(row) for row in g]
            for o in objs:
                act_nm, arg_c = _rt.get(_kf(o), ("KEEP", 0))
                if act_nm == "ERASE":
                    for r, c in o.cells:
                        out[r][c] = bg
                elif act_nm == "RECOLOR":
                    for r, c in o.cells:
                        out[r][c] = arg_c
                elif act_nm == "FILL_BBOX_BG":
                    r0, c0, r1, c1 = o.bbox
                    cset = set(o.cells)
                    for r in range(r0, r1 + 1):
                        for c in range(c0, c1 + 1):
                            if (r, c) not in cset and g[r][c] == bg:
                                out[r][c] = arg_c
            return tuple(tuple(row) for row in out)

        if all(_exec_obj_tree(x) == y for x, y in train_pairs):
            return _exec_obj_tree

    return None


def induce_in_grid_legend_scene_projector(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Wave-11 `FairlySymbolic` In-Grid Key-Table Legend + Scene Canvas Projector (`ARC-1` & `ARC-2`).

    Detects a `2xK` or `Kx2` 2-color-per-entry legend block inside the input grid that defines
    a task-specific color map `M_task: src_c -> dst_c`, applies `M_task` to the remaining scene,
    and projects the non-legend canvas bounding box (or divider main panel) when output dims shrink!
    """
    if len(train_pairs) < 2:
        return None

    for orient in ("2xK_top_to_bot", "2xK_bot_to_top", "Kx2_left_to_right", "Kx2_right_to_left"):
        def _run_legend_proj(g: Grid, _or: str = orient, crop_scene: bool = True) -> Grid | None:
            h, w = grid_dims(g)
            bg = bg_color_of(g)
            objs = _extract_objects_cached(g, bg, False, False)  # multicolor 4-conn components!
            if len(objs) < 2:
                return None
            # Find candidate `2xK` or `Kx2` legend block (`K >= 2`, completely non-bg filled!)
            leg_cands: list[GridObject] = []
            for o in objs:
                if o.area != o.height * o.width or o.n_colors < 2:
                    continue
                if _or.startswith("2xK") and o.height == 2 and o.width >= 2:
                    leg_cands.append(o)
                elif _or.startswith("Kx2") and o.width == 2 and o.height >= 2:
                    leg_cands.append(o)
            if len(leg_cands) != 1:
                return None
            leg = leg_cands[0]
            cmap: dict[int, int] = {}
            sg = leg.subgrid
            if _or.startswith("2xK"):
                for c in range(leg.width):
                    k_c = sg[0][c] if _or == "2xK_top_to_bot" else sg[1][c]
                    v_c = sg[1][c] if _or == "2xK_top_to_bot" else sg[0][c]
                    if k_c in cmap and cmap[k_c] != v_c:
                        return None
                    cmap[k_c] = v_c
            else:
                for r in range(leg.height):
                    k_c = sg[r][0] if _or == "Kx2_left_to_right" else sg[r][1]
                    v_c = sg[r][1] if _or == "Kx2_left_to_right" else sg[r][0]
                    if k_c in cmap and cmap[k_c] != v_c:
                        return None
                    cmap[k_c] = v_c
            leg_cells = set(leg.cells)
            out = [list(row) for row in g]
            scene_pts: list[tuple[int, int]] = []
            for r in range(h):
                for c in range(w):
                    if (r, c) in leg_cells:
                        if crop_scene:
                            out[r][c] = bg
                        continue
                    if g[r][c] != bg:
                        scene_pts.append((r, c))
                        out[r][c] = cmap.get(g[r][c], g[r][c])
            if not crop_scene:
                return tuple(tuple(row) for row in out)
            if not scene_pts:
                return None
            r0 = min(r for r, _ in scene_pts)
            r1 = max(r for r, _ in scene_pts)
            c0 = min(c for _, c in scene_pts)
            c1 = max(c for _, c in scene_pts)
            return tuple(tuple(out[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))

        for crop_flag in (True, False):
            if all(_run_legend_proj(x, orient, crop_flag) == y for x, y in train_pairs):
                return lambda g, _o=orient, _cf=crop_flag: _run_legend_proj(g, _o, _cf) or g

    return None


class ArcGestaltEStitchSolver:
    """Zero-LLM algebraic grid solver with continual E-Stitch macro library learning."""

    def __init__(self) -> None:
        self.base_ops: dict[str, Callable[[Grid], Grid]] = {
            "id": op_identity,
            "rot90": op_rot90,
            "rot180": op_rot180,
            "rot270": op_rot270,
            "flip_h": op_flip_h,
            "flip_v": op_flip_v,
            "transpose": op_transpose,
            "anti_transpose": op_anti_transpose,
            "crop_nonbg": op_crop_nonbg,
            "crop_largest": op_crop_largest_obj,
            "crop_smallest": op_crop_smallest_obj,
            "crop_most_colorful": op_crop_most_colorful_obj,
            "crop_unique_color": op_crop_unique_color_obj,
            "crop_unique_shape": op_crop_unique_shape_obj,
            "crop_most_holes": op_crop_most_holes_obj,
            "crop_enclosed_interior": op_crop_enclosed_interior,
            "grav_N": lambda g: op_gravity(g, "N"),
            "grav_S": lambda g: op_gravity(g, "S"),
            "grav_E": lambda g: op_gravity(g, "E"),
            "grav_W": lambda g: op_gravity(g, "W"),
            "ray_connect": op_ray_connect_same_color,
            "ray_connect_diag": op_ray_connect_diagonal,
            "extend_aligned_rays": op_extend_aligned_rays_to_wall,
            "fill_holes": op_fill_holes,
            "fill_bbox_objects": op_fill_bbox_of_objects,
            "hollow_objects": op_hollow_objects,
            "outline_objects": op_outline_objects,
            "lattice_NONBG": lambda g: op_lattice_collapse(g, "NONBG"),
            "lattice_HAS_NONBG": lambda g: op_lattice_collapse(g, "HAS_NONBG"),
            "lattice_MODE": lambda g: op_lattice_collapse(g, "MODE"),
            "lattice_COUNT": lambda g: op_lattice_collapse(g, "COUNT"),
            "sym_H": lambda g: op_complete_symmetry(g, "H"),
            "sym_V": lambda g: op_complete_symmetry(g, "V"),
            "sym_HV": lambda g: op_complete_symmetry(g, "HV"),
            "sym_ROT180": lambda g: op_complete_symmetry(g, "ROT180"),
            "sym_DIAG": lambda g: op_complete_symmetry(g, "DIAG"),
            "periodic_complete": op_complete_periodic_tile,
            "denoise": op_denoise_isolated,
            "kronecker_self": op_kronecker_self,
            "kronecker_zero": op_kronecker_zero,
            "kronecker_recolor": op_kronecker_self_recolor,
            "kronecker_inverted": op_kronecker_self_inverted,
            "mirror_concat_h": op_mirror_concat_h,
            "mirror_concat_v": op_mirror_concat_v,
            "mirror_concat_4way": op_mirror_concat_4way,
            "panel_AND": lambda g: op_panel_algebra(g, "AND"),
            "panel_OR": lambda g: op_panel_algebra(g, "OR"),
            "panel_XOR": lambda g: op_panel_algebra(g, "XOR"),
            "panel_NOR": lambda g: op_panel_algebra(g, "NOR"),
            "panel_DIFF_AB": lambda g: op_panel_algebra(g, "DIFF_AB"),
            "panel_DIFF_BA": lambda g: op_panel_algebra(g, "DIFF_BA"),
            "panel_OVERLAY": lambda g: op_panel_algebra(g, "OVERLAY"),
            "panel_OVERLAY_REV": lambda g: op_panel_algebra(g, "OVERLAY_REV"),
            "panel_UNIQUE": lambda g: op_panel_algebra(g, "UNIQUE"),
            "panel_MAJORITY": lambda g: op_panel_algebra(g, "MAJORITY"),
            "panel_MINORITY": lambda g: op_panel_algebra(g, "MINORITY"),
        }
        # Continual E-Stitch library of discovered depth-2 composite macros + relational 2-stage schemas!
        self.learned_macros: dict[tuple[str, ...], CompiledGridMacro] = {}
        self.learned_relational_schemas: dict[tuple[str, str], int] = {}

    def _dynamic_scale_ops(self, train_pairs: Sequence[tuple[Grid, Grid]]) -> dict[str, Callable[[Grid], Grid]]:
        """Derive shape-guided dynamic operators strictly from observed training input->output dimensions."""
        dyn: dict[str, Callable[[Grid], Grid]] = {}
        ratios_up = set()
        ratios_dn = set()
        for x, y in train_pairs:
            hx, wx = grid_dims(x)
            hy, wy = grid_dims(y)
            if hx > 0 and wx > 0 and hy > 0 and wy > 0:
                if hy % hx == 0 and wy % wx == 0 and (hy // hx > 1 or wy // wx > 1):
                    ratios_up.add((hy // hx, wy // wx))
                if hx % hy == 0 and wx % wy == 0 and (hx // hy > 1 or wx // wy > 1):
                    ratios_dn.add((hx // hy, wx // wy))
        if len(ratios_up) == 1:
            kr, kc = next(iter(ratios_up))
            if kr <= 6 and kc <= 6:
                dyn[f"upscale({kr},{kc})"] = lambda g, _kr=kr, _kc=kc: op_upscale(g, _kr, _kc)
                dyn[f"tile({kr},{kc})"] = lambda g, _kr=kr, _kc=kc: op_tile_repeat(g, _kr, _kc)
        if len(ratios_dn) == 1:
            kr, kc = next(iter(ratios_dn))
            if kr <= 6 and kc <= 6:
                dyn[f"downscale_stride({kr},{kc})"] = lambda g, _kr=kr, _kc=kc: op_downscale_stride(g, _kr, _kc)
                dyn[f"downscale_mode({kr},{kc})"] = lambda g, _kr=kr, _kc=kc: op_downscale_mode(g, _kr, _kc)
            # Equal-split panel algebra when exact divisor is 2 or 3!
            split_tag = None
            if (kr, kc) == (2, 1):
                split_tag = "V2"
            elif (kr, kc) == (1, 2):
                split_tag = "H2"
            elif (kr, kc) == (3, 1):
                split_tag = "V3"
            elif (kr, kc) == (1, 3):
                split_tag = "H3"
            elif (kr, kc) == (2, 2):
                split_tag = "Q2x2"
            if split_tag is not None:
                for pmode in ("AND", "OR", "XOR", "NOR", "DIFF_AB", "DIFF_BA", "OVERLAY", "OVERLAY_REV", "UNIQUE", "MAJORITY", "MINORITY"):
                    dyn[f"split_{split_tag}_{pmode}"] = lambda g, _sp=split_tag, _pm=pmode: op_equal_split_panel(g, _sp, _pm)
        # Constant-color hole fill when output introduces a consistent new color
        out_colors = set()
        for x, y in train_pairs:
            xc = {v for row in x for v in row}
            yc = {v for row in y for v in row}
            out_colors.update(yc - xc)
        for fc in sorted(out_colors)[:3]:
            dyn[f"fill_holes({fc})"] = lambda g, _c=fc: op_fill_holes(g, _c)
        return dyn

    def _check_program(
        self,
        fn: Callable[[Grid], Grid],
        train_pairs: Sequence[tuple[Grid, Grid]],
    ) -> tuple[bool, dict[int, int] | None]:
        preds: list[Grid] = []
        targets: list[Grid] = []
        for x, y in train_pairs:
            try:
                p = fn(x)
            except Exception:
                return (False, None)
            if grid_dims(p) != grid_dims(y):
                return (False, None)
            preds.append(p)
            targets.append(y)
        if all(p == t for p, t in zip(preds, targets)):
            return (True, None)
        cmap = induce_color_map(preds, targets)
        if cmap is not None:
            return (True, cmap)
        return (False, None)

    def _record_macro(self, chain: tuple[str, ...]) -> None:
        if len(chain) >= 2 and all(op in self.base_ops for op in chain):
            if chain in self.learned_macros:
                self.learned_macros[chain].reuse_count += 1
            else:
                self.learned_macros[chain] = CompiledGridMacro(
                    name=" >> ".join(chain),
                    op_chain=chain,
                    reuse_count=1,
                )

    def prune_low_utility_macros(self, max_macros: int = 64) -> int:
        """Wave-9 Wake-Sleep Macro Pruning: bound continual library to top-`max_macros` high-reuse abstractions."""
        if len(self.learned_macros) <= max_macros:
            return 0
        ranked = sorted(self.learned_macros.items(), key=lambda kv: (-kv[1].reuse_count, len(kv[0]), kv[1].name))
        pruned = len(ranked) - max_macros
        self.learned_macros = dict(ranked[:max_macros])
        return pruned

    def warm_from_public_training_dirs(self, train_dirs: Sequence[Any], *, max_tasks_per_dir: int = 400) -> dict[str, Any]:
        """Wake-sleep E-Stitch macro compression strictly over PUBLIC training splits (`0` eval tasks)."""
        import json as _json
        import pathlib as _pathlib

        scanned = 0
        solved = 0
        for raw_d in train_dirs:
            d = _pathlib.Path(raw_d)
            if not d.is_dir() or "eval" in d.name.lower() or "test" in d.name.lower():
                continue
            for jf in sorted(d.glob("*.json"))[:max_tasks_per_dir]:
                try:
                    data = _json.loads(jf.read_text(encoding="utf-8"))
                    res = self.solve_task(data.get("train") or [], data.get("test") or [], learn_macros=True, budget_s=0.35)
                    scanned += 1
                    if res.get("solved_train"):
                        solved += 1
                except Exception:
                    continue
        self.prune_low_utility_macros(max_macros=64)
        return {
            "training_tasks_scanned": scanned,
            "training_tasks_solved": solved,
            "macros_learned": len(self.learned_macros) + len(self.learned_relational_schemas),
        }

    def solve_task(
        self,
        train_raw: Sequence[Mapping[str, Any]],
        test_raw: Sequence[Mapping[str, Any]],
        *,
        learn_macros: bool = True,
        budget_s: float = 1.6,
    ) -> dict[str, Any]:
        """Induce an exact verified grid program on `train_raw` and predict `test_raw`."""
        t0 = time.perf_counter()
        deadline = t0 + budget_s
        train_pairs = [(to_grid(p["input"]), to_grid(p["output"])) for p in train_raw]
        test_inputs = [to_grid(t["input"]) for t in test_raw]
        targets = [y for _, y in train_pairs]
        ops = dict(self.base_ops)
        ops.update(self._dynamic_scale_ops(train_pairs))

        def _finish(prog_name: str, fn: Callable[[Grid], Grid], cmap: dict[int, int] | None, chain: tuple[str, ...] = ()) -> dict[str, Any]:
            if learn_macros and len(chain) >= 2:
                self._record_macro(chain)
            preds = []
            for ti in test_inputs:
                pr = fn(ti)
                if cmap:
                    pr = apply_color_map(pr, cmap)
                preds.append([list(row) for row in pr])
            return {
                "schema": SCHEMA,
                "solved_train": True,
                "program": prog_name + (" + color_map" if cmap else ""),
                "predictions": preds,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                "model_calls": 0,
            }

        # 0. Continual E-Stitch Learned Macros FIRST (ranked by reuse count -> <0.1 ms!)
        for chain, macro in sorted(self.learned_macros.items(), key=lambda kv: -kv[1].reuse_count):
            if not all(nm in ops for nm in chain):
                continue
            def _run_chain(g: Grid, _ch: tuple[str, ...] = chain) -> Grid:
                cur = g
                for nm in _ch:
                    cur = ops[nm](cur)
                return cur
            ok, cmap = self._check_program(_run_chain, train_pairs)
            if ok:
                return _finish(f"E_STITCH[{macro.name}]", _run_chain, cmap, chain)

        # 1. Depth-1 Single Algebraic Operator (+ exact color bijection)
        for name, fn in ops.items():
            ok, cmap = self._check_program(fn, train_pairs)
            if ok:
                return _finish(name, fn, cmap, (name,))

        # 2. Structural, Joint Multi-Parser, Symmetry-Orbit, Relational & LOO-Gated Synthesizers
        loo_gated_names = {
            "OBJECT_PROPERTY_RECOLOR",
            "SEED_NEIGHBORHOOD_STENCIL",
            "PANEL_LATTICE_MICROTILE",
            "GALOIS_OBJECT_DELTA_VS",
            "RELATIONAL_SCENE_APARTNESS",
            "SHAPE_HOMOMORPHISM_WITNESS",
            "RELATIONAL_OBJECT_KINEMATICS",
            "CONTEXTUAL_OBJECT_DECISION_TREE",
            "IN_GRID_LEGEND_SCENE_PROJECTOR",
        }
        fast_synthesizers: tuple[tuple[str, Callable[[Sequence[tuple[Grid, Grid]]], Callable[[Grid], Grid] | None]], ...] = (
            ("D4_C4_ORBIT_CONSENSUS", induce_d4_c4_orbit_consensus),
            ("CONTEXTUAL_OBJECT_DECISION_TREE", induce_contextual_object_decision_tree),
            ("IN_GRID_LEGEND_SCENE_PROJECTOR", induce_in_grid_legend_scene_projector),
            ("SHAPE_HOMOMORPHISM_WITNESS", induce_shape_homomorphism_witness),
            ("RELATIONAL_OBJECT_KINEMATICS", induce_relational_object_kinematics),
            ("RELATIONAL_SCENE_APARTNESS", induce_relational_scene_apartness_transducer),
            ("GALOIS_OBJECT_DELTA_VS", induce_galois_object_delta_version_space),
            ("PER_COLOR_MICROTILE", induce_per_color_microtile_upscale),
            ("PERIODIC_WAVEFRONT_OR_EXTRAP", induce_periodic_wavefront_or_extrapolation),
            ("PANEL_LATTICE_MICROTILE", induce_panel_lattice_microtile),
            ("SEED_NEIGHBORHOOD_STENCIL", induce_seed_neighborhood_stencil),
            ("CONTEXTUAL_LEGEND_RECOLOR", induce_contextual_legend_recolor),
            ("COLOR_COUNT_SUMMARY", induce_color_count_bar_summary),
            ("OCCLUDED_PATCH_CROP", induce_occluded_patch_crop),
            ("DIVIDER_PANEL_SELECT_OR_FOLD", induce_divider_panel_selection_or_fold),
            ("SPLIT_TILE_LATTICE_FOLD", induce_split_tile_lattice_fold),
            ("CORNER_OR_FRAME_CROP", induce_corner_or_frame_crop),
            ("JOINT_MULTIPARSER_DELTA", induce_joint_multiparser_delta_correspondence),
            ("RELATIONAL_OBJECT_QUERY", induce_relational_object_query),
            ("BIPARTITE_SCENE_GRAPH_DPO", induce_bipartite_scene_graph_dpo),
            ("KEYPOINT_D4_TEMPLATE_STAMP", induce_keypoint_d4_template_registration),
            ("CONTEXTUAL_ATTRACTOR_OR_POINTER", induce_contextual_attractor_or_pointer_physics),
            ("OBJECT_PACKING_CONCAT", induce_object_packing_concatenation),
            ("CAVITY_FILL_BY_ATTR", induce_cavity_fill_by_attribute),
            ("ROW_COL_LINE_PROJECTION", induce_row_col_line_projection),
            ("OCCLUSION_INPAINT", induce_occlusion_inpaint),
            ("AXIS_REFLECTION", induce_axis_reflection),
            ("OBJECT_TRANSLATION", induce_object_translation),
            ("ANCHOR_COPY_OR_SNAP", induce_anchor_copy_or_snap),
            ("MONOTONE_FIXPOINT_FLOOD", induce_monotone_fixpoint_flood),
            ("OBJECT_PROPERTY_RECOLOR", induce_object_property_recolor),
            ("MARKER_TRANSFER_OR_STAMP", induce_marker_transfer_and_stamp),
            ("OBJECT_SLIDE_PHYSICS", induce_object_slide_physics),
            ("LOCAL_3x3_CA_LOO", induce_local_3x3_ca),
            ("GENERALIZED_PIXEL_RULE_LOO", induce_generalized_pixel_rule),
        )
        for synth_name, synth_fn in fast_synthesizers:
            if time.perf_counter() > deadline:
                break
            try:
                induced = synth_fn(train_pairs)
            except Exception:
                induced = None
            if induced is not None:
                if synth_name in loo_gated_names and not _passes_loo_pair_gate(synth_fn, train_pairs):
                    continue
                return _finish(synth_name, induced, None)

        # 3. Observational-Equivalence (`OE`) Deduplicated Depth-1 Cache + `Oriented Metrics` Beam Ranking
        seen_oe: set[tuple[Grid, ...]] = {tuple(x for x, _ in train_pairs)}
        op1_beam: list[tuple[float, str, tuple[Grid, ...]]] = []
        must_keep_ops = {"crop_nonbg", "crop_largest", "crop_smallest", "crop_enclosed_interior", "rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "fill_holes", "denoise"}
        for n1, f1 in ops.items():
            if n1 == "id" or time.perf_counter() > deadline:
                continue
            try:
                outs1_list: list[Grid] = []
                valid_1 = True
                for x, _ in train_pairs:
                    g1 = f1(x)
                    h1, w1 = grid_dims(g1)
                    if h1 == 0 or w1 == 0 or h1 > 64 or w1 > 64:
                        valid_1 = False
                        break
                    outs1_list.append(g1)
                if not valid_1:
                    continue
                outs1 = tuple(outs1_list)
            except Exception:
                continue
            if outs1 in seen_oe:
                continue
            seen_oe.add(outs1)
            sim1 = _oriented_grid_similarity(outs1, targets) + (1.5 if n1 in must_keep_ops else 0.0)
            op1_beam.append((sim1, n1, outs1))

        op1_beam.sort(key=lambda item: -item[0])

        # 4. Depth-2 Composition (`op1 >> op2` + exact color bijection + O(1) Bidirectional D4 Inverse Target Join)
        d4_inv_pairs = (
            ("rot90", "rot270"),
            ("rot270", "rot90"),
            ("rot180", "rot180"),
            ("flip_h", "flip_h"),
            ("flip_v", "flip_v"),
            ("transpose", "transpose"),
        )
        inv_target_map: dict[tuple[Grid, ...], str] = {}
        for fwd_nm, inv_nm in d4_inv_pairs:
            if fwd_nm in ops and inv_nm in ops:
                try:
                    inv_t = tuple(ops[inv_nm](t) for t in targets)
                    if inv_t not in inv_target_map:
                        inv_target_map[inv_t] = fwd_nm
                except Exception:
                    pass

        heavy_op2_skip = {"periodic_complete", "complete_symmetry", "crop_unique_shape", "crop_most_holes", "kronecker_self", "kronecker_zero", "kronecker_recolor", "kronecker_inverted"}
        op2_beam: list[tuple[float, str, str, tuple[Grid, ...]]] = []
        for _sim1, n1, outs1 in op1_beam[:22]:
            if time.perf_counter() > deadline:
                break
            for n2, f2 in ops.items():
                if n2 == "id" or n2 == n1 or n2 in heavy_op2_skip:
                    continue
                preds2_list: list[Grid] = []
                ok_2 = True
                for o1 in outs1:
                    try:
                        p2 = f2(o1)
                    except Exception:
                        ok_2 = False
                        break
                    h2, w2 = grid_dims(p2)
                    if h2 == 0 or w2 == 0 or h2 > 64 or w2 > 64:
                        ok_2 = False
                        break
                    preds2_list.append(p2)
                if not ok_2:
                    continue
                preds2 = tuple(preds2_list)
                if all(grid_dims(p) == grid_dims(t) for p, t in zip(preds2, targets)):
                    if all(p == t for p, t in zip(preds2, targets)):
                        return _finish(f"{n1} >> {n2}", lambda g, _f1=ops[n1], _f2=f2: _f2(_f1(g)), None, (n1, n2))
                    cmap = induce_color_map(preds2, targets)
                    if cmap is not None:
                        return _finish(f"{n1} >> {n2}", lambda g, _f1=ops[n1], _f2=f2: _f2(_f1(g)), cmap, (n1, n2))
                if preds2 in inv_target_map:
                    fwd_d4 = inv_target_map[preds2]
                    f3_d4 = ops[fwd_d4]
                    return _finish(
                        f"{n1} >> {n2} >> {fwd_d4}",
                        lambda g, _f1=ops[n1], _f2=f2, _f3=f3_d4: _f3(_f2(_f1(g))),
                        None,
                        (n1, n2, fwd_d4),
                    )
                if len(op2_beam) < 120 and preds2 not in seen_oe:
                    seen_oe.add(preds2)
                    op2_beam.append((_oriented_grid_similarity(preds2, targets), n1, n2, preds2))

        # 6. Bidirectional Relational Join (`op1 >> fast_synthesizer` AND `fast_synthesizer >> d4_op`)
        fast_tail_synths: tuple[tuple[str, Callable[[Sequence[tuple[Grid, Grid]]], Callable[[Grid], Grid] | None]], ...] = (
            ("D4_C4_ORBIT_CONSENSUS", induce_d4_c4_orbit_consensus),
            ("CONTEXTUAL_OBJECT_DECISION_TREE", induce_contextual_object_decision_tree),
            ("IN_GRID_LEGEND_SCENE_PROJECTOR", induce_in_grid_legend_scene_projector),
            ("SHAPE_HOMOMORPHISM_WITNESS", induce_shape_homomorphism_witness),
            ("RELATIONAL_OBJECT_KINEMATICS", induce_relational_object_kinematics),
            ("RELATIONAL_SCENE_APARTNESS", induce_relational_scene_apartness_transducer),
            ("GALOIS_OBJECT_DELTA_VS", induce_galois_object_delta_version_space),
            ("PER_COLOR_MICROTILE", induce_per_color_microtile_upscale),
            ("PERIODIC_WAVEFRONT_OR_EXTRAP", induce_periodic_wavefront_or_extrapolation),
            ("PANEL_LATTICE_MICROTILE", induce_panel_lattice_microtile),
            ("SEED_NEIGHBORHOOD_STENCIL", induce_seed_neighborhood_stencil),
            ("CONTEXTUAL_LEGEND_RECOLOR", induce_contextual_legend_recolor),
            ("DIVIDER_PANEL_SELECT_OR_FOLD", induce_divider_panel_selection_or_fold),
            ("CORNER_OR_FRAME_CROP", induce_corner_or_frame_crop),
            ("RELATIONAL_OBJECT_QUERY", induce_relational_object_query),
            ("BIPARTITE_SCENE_GRAPH_DPO", induce_bipartite_scene_graph_dpo),
            ("KEYPOINT_D4_TEMPLATE_STAMP", induce_keypoint_d4_template_registration),
            ("CONTEXTUAL_ATTRACTOR_OR_POINTER", induce_contextual_attractor_or_pointer_physics),
            ("OBJECT_PACKING_CONCAT", induce_object_packing_concatenation),
            ("CAVITY_FILL_BY_ATTR", induce_cavity_fill_by_attribute),
            ("ROW_COL_LINE_PROJECTION", induce_row_col_line_projection),
            ("OBJECT_PROPERTY_RECOLOR", induce_object_property_recolor),
            ("OCCLUSION_INPAINT", induce_occlusion_inpaint),
            ("AXIS_REFLECTION", induce_axis_reflection),
            ("OBJECT_SLIDE_PHYSICS", induce_object_slide_physics),
            ("MARKER_TRANSFER_OR_STAMP", induce_marker_transfer_and_stamp),
        )
        synth_map_tail = dict(fast_tail_synths)
        op1_outs_map = {n1: outs1 for _, n1, outs1 in op1_beam}
        # Replay Continual E-Stitch Learned Relational 2-Stage Schemas `(op1 >> synth)` FIRST!
        for (l_op1, l_syn), _cnt_s in sorted(self.learned_relational_schemas.items(), key=lambda kv: -kv[1])[:12]:
            if time.perf_counter() > deadline:
                break
            if l_op1 in op1_outs_map and l_syn in synth_map_tail:
                try:
                    ind_l = synth_map_tail[l_syn](list(zip(op1_outs_map[l_op1], targets)))
                except Exception:
                    ind_l = None
                if ind_l is not None:
                    if learn_macros:
                        self.learned_relational_schemas[(l_op1, l_syn)] = _cnt_s + 1
                    return _finish(f"E_STITCH_REL[{l_op1} >> {l_syn}]", lambda g, _f1=ops[l_op1], _ind=ind_l: _ind(_f1(g)), None)

        for _sim1, n1, outs1 in op1_beam[:14]:
            if time.perf_counter() > deadline:
                break
            mid_pairs = list(zip(outs1, targets))
            for s_name, s_fn in fast_tail_synths:
                if time.perf_counter() > deadline:
                    break
                try:
                    ind = s_fn(mid_pairs)
                except Exception:
                    ind = None
                if ind is not None:
                    if s_name in loo_gated_names and not _passes_loo_pair_gate(s_fn, mid_pairs):
                        continue
                    if learn_macros and n1 in self.base_ops:
                        self.learned_relational_schemas[(n1, s_name)] = self.learned_relational_schemas.get((n1, s_name), 0) + 1
                    return _finish(f"{n1} >> {s_name}", lambda g, _f1=ops[n1], _ind=ind: _ind(_f1(g)), None)

        xs_orig = [x for x, _ in train_pairs]
        for inv_t, fwd_nm in inv_target_map.items():
            if time.perf_counter() > deadline:
                break
            inv_pairs = list(zip(xs_orig, inv_t))
            for s_name, s_fn in fast_tail_synths:
                if time.perf_counter() > deadline:
                    break
                try:
                    ind = s_fn(inv_pairs)
                except Exception:
                    ind = None
                if ind is not None:
                    if s_name in loo_gated_names and not _passes_loo_pair_gate(s_fn, inv_pairs):
                        continue
                    f_post = ops[fwd_nm]
                    return _finish(f"{s_name} >> {fwd_nm}", lambda g, _ind=ind, _fp=f_post: _fp(_ind(g)), None)

        # 7. Depth-3 Guided Beam Composition (`op1 >> op2 >> op3` + color map) on Top-8 Depth-2 States!
        op2_beam.sort(key=lambda item: -item[0])
        for _sim2, n1, n2, outs2 in op2_beam[:8]:
            if time.perf_counter() > deadline:
                break
            for n3, f3 in ops.items():
                if n3 == "id" or n3 == n2:
                    continue
                preds3: list[Grid] = []
                dim_ok = True
                for o2, y in zip(outs2, targets):
                    try:
                        p3 = f3(o2)
                    except Exception:
                        dim_ok = False
                        break
                    if grid_dims(p3) != grid_dims(y):
                        dim_ok = False
                        break
                    preds3.append(p3)
                if not dim_ok:
                    continue
                if all(p == t for p, t in zip(preds3, targets)):
                    return _finish(
                        f"{n1} >> {n2} >> {n3}",
                        lambda g, _f1=ops[n1], _f2=ops[n2], _f3=f3: _f3(_f2(_f1(g))),
                        None,
                        (n1, n2, n3),
                    )
                cmap = induce_color_map(preds3, targets)
                if cmap is not None:
                    return _finish(
                        f"{n1} >> {n2} >> {n3}",
                        lambda g, _f1=ops[n1], _f2=ops[n2], _f3=f3: _f3(_f2(_f1(g))),
                        cmap,
                        (n1, n2, n3),
                    )

        # 8. Counterfactual Residual Two-Stage Factorization (`op2_beam -> residual_synth`):
        # When a Depth-2 intermediate state has exact target dimensions and sparse pixel residual (`<= 35%` of initial error),
        # close the remaining counterfactual error map via fast object/cavity/CA residual induction!
        if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs) and time.perf_counter() < deadline:
            init_err = sum(
                1 for x, y in train_pairs for r in range(len(x)) for c in range(len(x[0])) if x[r][c] != y[r][c]
            )
            residual_synths: tuple[tuple[str, Callable[[Sequence[tuple[Grid, Grid]]], Callable[[Grid], Grid] | None]], ...] = (
                ("RELATIONAL_SCENE_APARTNESS", induce_relational_scene_apartness_transducer),
                ("GALOIS_OBJECT_DELTA_VS", induce_galois_object_delta_version_space),
                ("BIPARTITE_SCENE_GRAPH_DPO", induce_bipartite_scene_graph_dpo),
                ("CAVITY_FILL_BY_ATTR", induce_cavity_fill_by_attribute),
                ("OBJECT_PROPERTY_RECOLOR", induce_object_property_recolor),
                ("OCCLUSION_INPAINT", induce_occlusion_inpaint),
                ("LOCAL_3x3_CA_LOO", induce_local_3x3_ca),
            )
            for _sim2, n1, n2, outs2 in op2_beam[:6]:
                if time.perf_counter() > deadline:
                    break
                if not all(grid_dims(o2) == grid_dims(y) for o2, y in zip(outs2, targets)):
                    continue
                rem_err = sum(
                    1 for o2, y in zip(outs2, targets) for r in range(len(y)) for c in range(len(y[0])) if o2[r][c] != y[r][c]
                )
                if init_err > 0 and 0 < rem_err <= max(16, int(0.40 * init_err)):
                    res_pairs = list(zip(outs2, targets))
                    for rs_nm, rs_fn in residual_synths:
                        if time.perf_counter() > deadline:
                            break
                        try:
                            ind_r = rs_fn(res_pairs)
                        except Exception:
                            ind_r = None
                        if ind_r is not None:
                            if rs_nm in loo_gated_names and not _passes_loo_pair_gate(rs_fn, res_pairs):
                                continue
                            return _finish(
                                f"{n1} >> {n2} >> {rs_nm}",
                                lambda g, _f1=ops[n1], _f2=ops[n2], _ir=ind_r: _ir(_f2(_f1(g))),
                                None,
                            )

            # 9. Sequential MDL-Decreasing Partial-Credit Residual Chain (`op1` reducing every pair's Hamming error -> `residual_synth`)
            for _sim1, n1, outs1 in op1_beam[:10]:
                if time.perf_counter() > deadline:
                    break
                if not all(grid_dims(o1) == grid_dims(y) for o1, y in zip(outs1, targets)):
                    continue
                strictly_closer = True
                for (x_i, y_i), o1_i in zip(train_pairs, outs1):
                    d_before = sum(1 for r in range(len(y_i)) for c in range(len(y_i[0])) if x_i[r][c] != y_i[r][c])
                    d_after = sum(1 for r in range(len(y_i)) for c in range(len(y_i[0])) if o1_i[r][c] != y_i[r][c])
                    if not (0 < d_after < d_before):
                        strictly_closer = False
                        break
                if not strictly_closer:
                    continue
                res1_pairs = list(zip(outs1, targets))
                for rs_nm, rs_fn in (
                    ("RELATIONAL_SCENE_APARTNESS", induce_relational_scene_apartness_transducer),
                    ("GALOIS_OBJECT_DELTA_VS", induce_galois_object_delta_version_space),
                    ("CONTEXTUAL_LEGEND_RECOLOR", induce_contextual_legend_recolor),
                    ("BIPARTITE_SCENE_GRAPH_DPO", induce_bipartite_scene_graph_dpo),
                    ("CAVITY_FILL_BY_ATTR", induce_cavity_fill_by_attribute),
                    ("OCCLUSION_INPAINT", induce_occlusion_inpaint),
                    ("OBJECT_PROPERTY_RECOLOR", induce_object_property_recolor),
                    ("LOCAL_3x3_CA_LOO", induce_local_3x3_ca),
                ):
                    if time.perf_counter() > deadline:
                        break
                    try:
                        ind_r1 = rs_fn(res1_pairs)
                    except Exception:
                        ind_r1 = None
                    if ind_r1 is not None:
                        if rs_nm in loo_gated_names and not _passes_loo_pair_gate(rs_fn, res1_pairs):
                            continue
                        return _finish(
                            f"{n1} >> {rs_nm}",
                            lambda g, _f1=ops[n1], _ir=ind_r1: _ir(_f1(g)),
                            None,
                        )

        # 10. Induced-Extractor >> Unary Post-Op (`fast_synth >> unary_op` + color map, e.g. legend/inpaint -> crop/symmetry)
        if time.perf_counter() < deadline:
            post_crop_ops = [nm for nm in ("crop_nonbg", "crop_largest", "crop_smallest", "crop_enclosed_interior", "complete_symmetry", "fill_holes", "denoise") if nm in ops]
            for post_nm in post_crop_ops:
                if time.perf_counter() > deadline:
                    break
                f_post = ops[post_nm]
                # Only test when target dims could match a post-crop or same-dim completion
                if post_nm.startswith("crop_") and all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
                    continue
                # Test `CONTEXTUAL_LEGEND_RECOLOR` or `OCCLUSION_INPAINT` on full grid followed by `f_post`
                for pre_nm in ("fill_holes", "denoise", "complete_symmetry"):
                    if pre_nm not in ops or pre_nm == post_nm:
                        continue
                    f_pre = ops[pre_nm]
                    try:
                        chained = [f_post(f_pre(x)) for x, _ in train_pairs]
                    except Exception:
                        continue
                    if all(grid_dims(p) == grid_dims(t) and p == t for p, t in zip(chained, targets)):
                        return _finish(f"{pre_nm} >> {post_nm}", lambda g, _a=f_pre, _b=f_post: _b(_a(g)), None, (pre_nm, post_nm))

        # 11. Wave-9 Op-2 Popper Divide-Constrain-Conquer (`DCC`) + Metric `XFTA` Multi-Step Residual Chain (`Depth 2..3`)
        dcc_deadline = min(t0 + budget_s * 1.12, time.perf_counter() + 0.22)
        if time.perf_counter() < dcc_deadline:
            dcc_res = induce_popper_dcc_xfta_chain(train_pairs, deadline=dcc_deadline, max_depth=3, verify_loo=True)
            if dcc_res is not None:
                dcc_name, dcc_fn = dcc_res
                return _finish(dcc_name, dcc_fn, None)

        return {
            "schema": SCHEMA,
            "solved_train": False,
            "program": None,
            "predictions": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "model_calls": 0,
        }


__all__ = [
    "SCHEMA",
    "GridObject",
    "extract_objects",
    "enclosed_cavity_cells",
    "detect_divider_panels",
    "induce_bipartite_scene_graph_dpo",
    "induce_joint_multiparser_delta_correspondence",
    "induce_keypoint_d4_template_registration",
    "induce_relational_scene_apartness_transducer",
    "induce_split_tile_lattice_fold",
    "induce_popper_dcc_xfta_chain",
    "induce_shape_homomorphism_witness",
    "induce_relational_object_kinematics",
    "induce_d4_c4_orbit_consensus",
    "induce_contextual_object_decision_tree",
    "induce_in_grid_legend_scene_projector",
    "CompiledGridMacro",
    "ArcGestaltEStitchSolver",
]
