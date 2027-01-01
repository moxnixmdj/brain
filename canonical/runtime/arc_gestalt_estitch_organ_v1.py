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

import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "brain.arc_gestalt_estitch_organ.v1"

Grid = tuple[tuple[int, ...], ...]


def to_grid(raw: Sequence[Sequence[int]]) -> Grid:
    return tuple(tuple(int(v) for v in row) for row in raw)


def grid_dims(g: Grid) -> tuple[int, int]:
    return (len(g), len(g[0]) if g else 0)


@lru_cache(maxsize=4096)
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


@dataclass
class GridObject:
    cells: tuple[tuple[int, int], ...]
    color: int  # -1 if multicolor object
    bbox: tuple[int, int, int, int]  # (r0, c0, r1, c1) inclusive
    subgrid: Grid
    area: int
    n_holes: int
    n_colors: int

    @property
    def holes(self) -> int:
        return self.n_holes

    @property
    def bbox_height(self) -> int:
        return self.bbox[2] - self.bbox[0] + 1

    @property
    def bbox_width(self) -> int:
        return self.bbox[3] - self.bbox[1] + 1

    @property
    def norm_mask(self) -> tuple[tuple[int, int], ...]:
        return tuple(sorted((r - self.bbox[0], c - self.bbox[1]) for r, c in self.cells))


@lru_cache(maxsize=4096)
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
            holes = count_enclosed_holes(sub, b)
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


def extract_components(g: Grid, *, bg: int | None = None, connectivity: int = 4) -> list[GridObject]:
    return extract_objects(g, bg=bg, conn8=(connectivity == 8))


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


@lru_cache(maxsize=4096)
def detect_divider_panels(g: Grid) -> tuple[int | None, list[list[Grid]]]:
    """Detect uniform full-row / full-column divider lines splitting grid into an R x C panel matrix."""
    h, w = grid_dims(g)
    if h < 3 and w < 3:
        return (None, [])
    # Find rows / cols with uniform single color (prefer non-bg, fall back to any divider)
    bg = bg_color_of(g)
    cand_colors = sorted({v for row in g for v in row}, key=lambda c: (c == bg, c))
    for div_c in cand_colors:
        div_rows = [r for r in range(h) if all(g[r][c] == div_c for c in range(w))]
        div_cols = [c for c in range(w) if all(g[r][c] == div_c for r in range(h))]
        if not div_rows and not div_cols:
            continue
        # Partition indices between divider lines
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
            # Verify all panels have identical dimensions
            ph0, pw0 = r_spans[0][1] - r_spans[0][0], c_spans[0][1] - c_spans[0][0]
            if ph0 >= 1 and pw0 >= 1 and all((r1 - r0) == ph0 for r0, r1 in r_spans) and all((c1 - c0) == pw0 for c0, c1 in c_spans):
                panels = [
                    [
                        tuple(tuple(g[r][c0:c1]) for r in range(r0, r1))
                        for c0, c1 in c_spans
                    ]
                    for r0, r1 in r_spans
                ]
                return (div_c, panels)
    return (None, [])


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

            # Also test binary threshold predicates on numeric properties: `area <= k`, `area >= k`, `n_holes >= k`
            for num_pk in ("area", "n_holes", "area_rank"):
                vals = sorted({int(f[num_pk]) for _, fs, _ in pair_obs for f in fs})
                if len(vals) < 2:
                    continue
                for thr in vals[:-1][:6]:
                    for op_le in (True, False):
                        b_rule: dict[bool, Any] = {}
                        b_ok = True
                        for objs, feats, tcols in pair_obs:
                            for o, f, tc in zip(objs, feats, tcols):
                                cond = (int(f[num_pk]) <= thr) if op_le else (int(f[num_pk]) > thr)
                                act = ("KEEP", None) if (o.color != -1 and tc == o.color) else ("SET", tc)
                                if cond in b_rule and b_rule[cond] != act:
                                    b_ok = False
                                    break
                                b_rule[cond] = act
                            if not b_ok:
                                break
                        if b_ok and len(b_rule) == 2 and any(v[0] == "SET" for v in b_rule.values()):
                            cap_c8, cap_sc, cap_npk, cap_thr, cap_le, cap_br = conn8, same_color, num_pk, thr, op_le, dict(b_rule)

                            def _apply_thr_rule(
                                g: Grid,
                                _c8: bool = cap_c8,
                                _sc: bool = cap_sc,
                                _pk: str = cap_npk,
                                _thr: int = cap_thr,
                                _le: bool = cap_le,
                                _br: dict[bool, Any] = cap_br,
                            ) -> Grid:
                                b = bg_color_of(g)
                                objs_g = extract_objects(g, bg=b, conn8=_c8, same_color=_sc)
                                feats_g = _object_features(g, objs_g, b)
                                out = [list(row) for row in g]
                                for o, f in zip(objs_g, feats_g):
                                    cnd = (int(f[_pk]) <= _thr) if _le else (int(f[_pk]) > _thr)
                                    act = _br.get(cnd)
                                    if act is not None and act[0] == "SET":
                                        nc = act[1]
                                        for r, c in o.cells:
                                            out[r][c] = nc
                                return tuple(tuple(row) for row in out)

                            if all(_apply_thr_rule(x) == y for x, y in train_pairs):
                                return _apply_thr_rule
    return None


def induce_key_object_recolor(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """When a small key/indicator object K controls the target color of the primary object M (and optionally vanishes)."""
    if len(train_pairs) < 2 or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    for erase_key in (True, False):
        for key_feat in ("shape", "area", "color", "n_holes"):
            mapping: dict[Any, int] = {}
            ok = True
            for x, y in train_pairs:
                b = bg_color_of(x)
                objs = extract_objects(x, bg=b, conn8=True, same_color=True)
                if len(objs) < 2:
                    ok = False
                    break
                objs_sorted = sorted(objs, key=lambda o: o.area, reverse=True)
                main_obj = objs_sorted[0]
                key_objs = objs_sorted[1:]
                # Primary object must map to a uniform output color
                my_cols = {y[r][c] for r, c in main_obj.cells}
                if len(my_cols) != 1:
                    ok = False
                    break
                target_c = next(iter(my_cols))
                # Verify key objects match expected erase/preserve behavior and background stays unchanged
                covered = {pt for o in objs for pt in o.cells}
                if any(y[r][c] != x[r][c] for r in range(len(x)) for c in range(len(x[0])) if (r, c) not in covered):
                    ok = False
                    break
                for ko in key_objs:
                    if erase_key and any(y[r][c] != b for r, c in ko.cells):
                        ok = False
                        break
                    if not erase_key and any(y[r][c] != x[r][c] for r, c in ko.cells):
                        ok = False
                        break
                if not ok or len(key_objs) != 1:
                    ok = False
                    break
                ko0 = key_objs[0]
                if key_feat == "shape":
                    r0_k, c0_k = ko0.bbox[0], ko0.bbox[1]
                    kf: Any = tuple(sorted((r - r0_k, c - c0_k) for r, c in ko0.cells))
                elif key_feat == "area":
                    kf = ko0.area
                elif key_feat == "color":
                    kf = ko0.color
                else:
                    kf = ko0.n_holes
                if kf in mapping and mapping[kf] != target_c:
                    ok = False
                    break
                mapping[kf] = target_c
            if ok and mapping:
                def _apply_key_recolor(
                    g: Grid,
                    _ek: bool = erase_key,
                    _kf: str = key_feat,
                    _mp: dict[Any, int] = dict(mapping),
                ) -> Grid:
                    b = bg_color_of(g)
                    objs = extract_objects(g, bg=b, conn8=True, same_color=True)
                    if len(objs) != 2:
                        return g
                    objs_sorted = sorted(objs, key=lambda o: o.area, reverse=True)
                    main_obj, ko0 = objs_sorted[0], objs_sorted[1]
                    if _kf == "shape":
                        r0_k, c0_k = ko0.bbox[0], ko0.bbox[1]
                        kval: Any = tuple(sorted((r - r0_k, c - c0_k) for r, c in ko0.cells))
                    elif _kf == "area":
                        kval = ko0.area
                    elif _kf == "color":
                        kval = ko0.color
                    else:
                        kval = ko0.n_holes
                    if kval not in _mp:
                        return g
                    nc = _mp[kval]
                    out = [list(row) for row in g]
                    for r, c in main_obj.cells:
                        out[r][c] = nc
                    if _ek:
                        for r, c in ko0.cells:
                            out[r][c] = b
                    return tuple(tuple(row) for row in out)

                if all(_apply_key_recolor(x) == y for x, y in train_pairs):
                    return _apply_key_recolor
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


def _d4_canonical_mask(sub: Grid, bg: int) -> tuple[tuple[int, ...], ...]:
    """Canonical D4-invariant binary mask of an object's subgrid (0/1)."""
    bin_g = tuple(tuple(1 if v != bg else 0 for v in row) for row in sub)
    cands: list[Grid] = []
    cur = bin_g
    for _ in range(4):
        cands.append(cur)
        cands.append(op_flip_h(cur))
        cur = op_rot90(cur)
    return min(cands)


def induce_per_object_transform(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal object-graph invariant recoloring & frequency-sorted summary grid synthesizer (LOO-verified)."""
    if not train_pairs:
        return None

    # Mode A: Same-dims object recoloring as a pure function of universal geometric/topological invariants
    if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        feat_names = (
            "n_holes",
            "is_full_bbox",
            "is_square_bbox",
            "touches_border",
            "is_largest",
            "is_smallest",
            "is_unique_area",
            "is_unique_shape",
            "area",
            "area_rank_asc",
            "area_rank_desc",
        )

        def _extract_obj_feats(g: Grid, conn8: bool) -> list[tuple[GridObject, dict[str, int]]]:
            h, w = grid_dims(g)
            b = bg_color_of(g)
            objs = extract_objects(g, bg=b, conn8=conn8, same_color=True)
            if not objs:
                return []
            areas = sorted({o.area for o in objs})
            area_cnt = Counter(o.area for o in objs)
            shapes = [_d4_canonical_mask(o.subgrid, b) for o in objs]
            shape_cnt = Counter(shapes)
            max_a, min_a = areas[-1], areas[0]
            res: list[tuple[GridObject, dict[str, int]]] = []
            for o, sh in zip(objs, shapes):
                r0, c0, r1, c1 = o.bbox
                bh, bw = r1 - r0 + 1, c1 - c0 + 1
                feats = {
                    "n_holes": min(o.n_holes, 4),
                    "is_full_bbox": int(o.area == bh * bw),
                    "is_square_bbox": int(bh == bw),
                    "touches_border": int(r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1),
                    "is_largest": int(o.area == max_a),
                    "is_smallest": int(o.area == min_a),
                    "is_unique_area": int(area_cnt[o.area] == 1),
                    "is_unique_shape": int(shape_cnt[sh] == 1),
                    "area": o.area,
                    "area_rank_asc": areas.index(o.area),
                    "area_rank_desc": len(areas) - 1 - areas.index(o.area),
                }
                res.append((o, feats))
            return res

        for conn8 in (False, True):
            for fname in feat_names:
                table: dict[int, int] = {}
                consistent = True
                per_pair_records: list[list[tuple[int, int]]] = []
                for x, y in train_pairs:
                    b = bg_color_of(x)
                    obj_feats = _extract_obj_feats(x, conn8)
                    if not obj_feats:
                        consistent = False
                        break
                    covered_cells: set[tuple[int, int]] = set()
                    pair_recs: list[tuple[int, int]] = []
                    for o, fdict in obj_feats:
                        out_cols = {y[r][c] for r, c in o.cells}
                        if len(out_cols) != 1:
                            consistent = False
                            break
                        tc = next(iter(out_cols))
                        fv = fdict[fname]
                        if fv in table and table[fv] != tc:
                            consistent = False
                            break
                        table[fv] = tc
                        pair_recs.append((fv, tc))
                        covered_cells.update(o.cells)
                    if not consistent:
                        break
                    # Background cells outside objects must remain unchanged
                    if any(
                        x[r][c] != y[r][c]
                        for r in range(len(x))
                        for c in range(len(x[0]))
                        if (r, c) not in covered_cells
                    ):
                        consistent = False
                        break
                    per_pair_records.append(pair_recs)
                if consistent and len(table) >= 1 and any(y != x for x, y in train_pairs):
                    # Strict LOO check when >= 2 training pairs
                    loo_ok = True
                    if len(train_pairs) >= 2:
                        for hi in range(len(train_pairs)):
                            sub_tb = {fv: tc for j, recs in enumerate(per_pair_records) if j != hi for fv, tc in recs}
                            if not all(sub_tb.get(fv) == tc for fv, tc in per_pair_records[hi]):
                                loo_ok = False
                                break
                    if not loo_ok:
                        continue
                    cap_c8, cap_fn, cap_tb = conn8, fname, dict(table)

                    def _recolor_obj(g: Grid, _c8: bool = cap_c8, _fn: str = cap_fn, _tb: dict[int, int] = cap_tb) -> Grid:
                        out = [list(row) for row in g]
                        for o, fdict in _extract_obj_feats(g, _c8):
                            nc = _tb.get(fdict[_fn])
                            if nc is not None:
                                for r, c in o.cells:
                                    out[r][c] = nc
                        return tuple(tuple(row) for row in out)

                    if all(_recolor_obj(x) == y for x, y in train_pairs):
                        return _recolor_obj

    # Mode B: Color-frequency palette summary (1xK or Kx1 sorted by pixel count)
    for horiz in (True, False):
        for desc in (True, False):
            def _palette_bar(g: Grid, _hz: bool = horiz, _ds: bool = desc) -> Grid:
                b = bg_color_of(g)
                cnt = Counter(v for row in g for v in row if v != b)
                if not cnt:
                    return g
                ordered = [c for c, _ in sorted(cnt.items(), key=lambda kv: (-kv[1] if _ds else kv[1], kv[0]))]
                return (tuple(ordered),) if _hz else tuple((c,) for c in ordered)

            if all(_palette_bar(x) == y for x, y in train_pairs):
                return _palette_bar
    return None


def induce_object_packing_or_align(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal object summary/packing: 1xK / Kx1 object-color strip or stacked object subgrids."""
    if not train_pairs:
        return None
    for conn8 in (False, True):
        for same_c in (True, False):
            for sort_key_name in ("reading", "area_desc", "area_asc", "color"):
                def _key_fn(o: GridObject, _sk: str = sort_key_name) -> Any:
                    if _sk == "reading":
                        return (o.bbox[0], o.bbox[1])
                    if _sk == "area_desc":
                        return (-o.area, o.bbox[0], o.bbox[1])
                    if _sk == "area_asc":
                        return (o.area, o.bbox[0], o.bbox[1])
                    return (o.color, o.bbox[0], o.bbox[1])

                # 1. 1xK or Kx1 strip of object colors (only for same-color objects)
                if same_c:
                    for horiz in (True, False):
                        def _obj_strip(g: Grid, _c8: bool = conn8, _kf: Any = _key_fn, _hz: bool = horiz) -> Grid:
                            objs = extract_objects(g, conn8=_c8, same_color=True)
                            if not objs:
                                return g
                            cols = tuple(o.color for o in sorted(objs, key=_kf))
                            return (cols,) if _hz else tuple((c,) for c in cols)

                        if all(_obj_strip(x) == y for x, y in train_pairs):
                            return _obj_strip

                # 2. Horizontal or vertical concatenation of extracted object subgrids (padded with bg)
                for horiz in (True, False):
                    def _pack_subs(g: Grid, _c8: bool = conn8, _sc: bool = same_c, _kf: Any = _key_fn, _hz: bool = horiz) -> Grid:
                        b = bg_color_of(g)
                        objs = sorted(extract_objects(g, bg=b, conn8=_c8, same_color=_sc), key=_kf)
                        if not objs or len(objs) > 16:
                            return g
                        if _hz:
                            max_h = max(len(o.subgrid) for o in objs)
                            rows = [[b] * sum(len(o.subgrid[0]) for o in objs) for _ in range(max_h)]
                            col_off = 0
                            for o in objs:
                                sh, sw = grid_dims(o.subgrid)
                                for r in range(sh):
                                    for c in range(sw):
                                        rows[r][col_off + c] = o.subgrid[r][c]
                                col_off += sw
                            return tuple(tuple(r) for r in rows)
                        max_w = max(len(o.subgrid[0]) for o in objs)
                        rows_v: list[tuple[int, ...]] = []
                        for o in objs:
                            sw = len(o.subgrid[0])
                            pad = (b,) * (max_w - sw)
                            for r in o.subgrid:
                                rows_v.append(r + pad)
                        return tuple(rows_v)

                    if all(_pack_subs(x) == y for x, y in train_pairs):
                        return _pack_subs

                # 3. Same-grid diagonal corner-to-corner object chaining (e.g. `03560426`!)
                if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
                    for overlap in (True, False):
                        for sort_col_first in (True, False):
                            def _diag_chain(
                                g: Grid,
                                _c8: bool = conn8,
                                _sc: bool = same_c,
                                _ov: bool = overlap,
                                _cf: bool = sort_col_first,
                            ) -> Grid:
                                b = bg_color_of(g)
                                h, w = grid_dims(g)
                                objs = extract_objects(g, bg=b, conn8=_c8, same_color=_sc)
                                if not objs or len(objs) > 16:
                                    return g
                                objs_s = sorted(objs, key=(lambda o: (o.bbox[1], o.bbox[0])) if _cf else (lambda o: (o.bbox[0], o.bbox[1])))
                                out = [[b] * w for _ in range(h)]
                                cr, cc = 0, 0
                                for o in objs_s:
                                    r0, c0, r1, c1 = o.bbox
                                    for pr, pc in o.cells:
                                        nr, nc = cr + (pr - r0), cc + (pc - c0)
                                        if 0 <= nr < h and 0 <= nc < w:
                                            out[nr][nc] = g[pr][pc]
                                    sh, sw = r1 - r0 + 1, c1 - c0 + 1
                                    step = 1 if not _ov else 0
                                    cr = cr + sh - 1 + step
                                    cc = cc + sw - 1 + step
                                return tuple(tuple(row) for row in out)

                            if all(_diag_chain(x) == y for x, y in train_pairs):
                                return _diag_chain
    return None


def induce_seeded_interior_flood(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Flood eroded interior components of foreground regions that contain a unique non-frame seed color."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    common = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    for fc in common:
        def _flood_int(g: Grid, _fc: int = fc) -> Grid:
            b = bg_color_of(g)
            if _fc == b:
                return g
            h, w = grid_dims(g)
            # Interior cells: non-bg cells whose in-bounds 8 neighbors are all non-bg
            is_int = [[False] * w for _ in range(h)]
            for r in range(h):
                for c in range(w):
                    if g[r][c] != b and all(
                        g[r + dr][c + dc] != b
                        for dr in (-1, 0, 1)
                        for dc in (-1, 0, 1)
                        if 0 <= r + dr < h and 0 <= c + dc < w
                    ):
                        is_int[r][c] = True
            seen = [[False] * w for _ in range(h)]
            out = [list(row) for row in g]
            for r in range(h):
                for c in range(w):
                    if is_int[r][c] and not seen[r][c]:
                        q = [(r, c)]
                        seen[r][c] = True
                        comp: list[tuple[int, int]] = []
                        seeds: set[int] = set()
                        qi = 0
                        while qi < len(q):
                            cr, cc = q[qi]
                            qi += 1
                            comp.append((cr, cc))
                            if g[cr][cc] != _fc:
                                seeds.add(g[cr][cc])
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                nr, nc = cr + dr, cc + dc
                                if 0 <= nr < h and 0 <= nc < w and is_int[nr][nc] and not seen[nr][nc]:
                                    seen[nr][nc] = True
                                    q.append((nr, nc))
                        if len(seeds) == 1:
                            mc = next(iter(seeds))
                            for pr, pc in comp:
                                out[pr][pc] = mc
            return tuple(tuple(row) for row in out)

        if all(_flood_int(x) == y for x, y in train_pairs) and any(_flood_int(x) != x for x, _ in train_pairs):
            return _flood_int
    return None


def induce_diagonal_or_cross_extension(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Extend isolated 1px markers along (+ / x / *) rays or complete axis-aligned rectangles from corners."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    # Mode A: Cross / Diagonal / 8-way ray cast from 1px markers (self color or consistent target color)
    added_colors = sorted({
        y[r][c] for x, y in train_pairs for r in range(len(x)) for c in range(len(x[0]))
        if x[r][c] == bg_color_of(x) and y[r][c] != x[r][c]
    })
    if added_colors and len(added_colors) <= 5:
        dir_sets = (
            ("ORTHO", ((-1, 0), (1, 0), (0, -1), (0, 1))),
            ("DIAG", ((-1, -1), (-1, 1), (1, -1), (1, 1))),
            ("STAR8", ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))),
        )
        for _dname, dirs in dir_sets:
            for stop_at_wall in (True, False):
                for fc in ([None] + added_colors[:3]):
                    def _ray_cast(g: Grid, _ds: Any = dirs, _sw: bool = stop_at_wall, _fc: int | None = fc) -> Grid:
                        h, w = grid_dims(g)
                        b = bg_color_of(g)
                        objs = extract_objects(g, bg=b, conn8=True, same_color=False)
                        singles = [o for o in objs if o.area == 1]
                        if not singles or len(singles) > 12:
                            return g
                        out = [list(row) for row in g]
                        for s in singles:
                            sr, sc = s.cells[0]
                            col = s.color if _fc is None else _fc
                            for dr, dc in _ds:
                                r, c = sr + dr, sc + dc
                                while 0 <= r < h and 0 <= c < w:
                                    if _sw and g[r][c] != b:
                                        break
                                    if out[r][c] == b:
                                        out[r][c] = col
                                    r += dr
                                    c += dc
                        return tuple(tuple(row) for row in out)

                    if all(_ray_cast(x) == y for x, y in train_pairs):
                        return _ray_cast

    # Mode B: Complete hollow or filled bounding rectangle of >=2 same-color isolated corner pixels
    for fill_interior in (False, True):
        def _rect_corners(g: Grid, _fill: bool = fill_interior) -> Grid:
            h, w = grid_dims(g)
            b = bg_color_of(g)
            by_c: dict[int, list[tuple[int, int]]] = defaultdict(list)
            for r in range(h):
                for c in range(w):
                    if g[r][c] != b:
                        by_c[g[r][c]].append((r, c))
            out = [list(row) for row in g]
            for col, pts in by_c.items():
                if 2 <= len(pts) <= 4:
                    rs = [p[0] for p in pts]
                    cs = [p[1] for p in pts]
                    r0, r1 = min(rs), max(rs)
                    c0, c1 = min(cs), max(cs)
                    if r1 - r0 >= 2 and c1 - c0 >= 2 and all(r in (r0, r1) and c in (c0, c1) for r, c in pts):
                        for r in range(r0, r1 + 1):
                            for c in range(c0, c1 + 1):
                                if _fill or r in (r0, r1) or c in (c0, c1):
                                    if out[r][c] == b:
                                        out[r][c] = col
            return tuple(tuple(row) for row in out)

        if all(_rect_corners(x) == y for x, y in train_pairs):
            return _rect_corners
    return None


def induce_per_object_d4_or_move(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Transform every individual object independently inside its own bbox (D4 ops or hollow/fill)."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    sub_ops: list[tuple[str, Callable[[Grid], Grid]]] = [
        ("rot90", op_rot90),
        ("rot180", op_rot180),
        ("rot270", op_rot270),
        ("flip_h", op_flip_h),
        ("flip_v", op_flip_v),
        ("hollow", op_hollow_objects),
        ("outline", op_outline_objects),
    ]
    for conn8 in (False, True):
        for same_c in (True, False):
            for _oname, ofn in sub_ops:
                def _per_obj_op(g: Grid, _c8: bool = conn8, _sc: bool = same_c, _of: Callable[[Grid], Grid] = ofn) -> Grid:
                    h, w = grid_dims(g)
                    b = bg_color_of(g)
                    objs = extract_objects(g, bg=b, conn8=_c8, same_color=_sc)
                    if not objs or len(objs) > 20:
                        return g
                    out = [list(row) for row in g]
                    for o in objs:
                        r0, c0, r1, c1 = o.bbox
                        sh, sw = r1 - r0 + 1, c1 - c0 + 1
                        tsub = _of(o.subgrid)
                        if grid_dims(tsub) != (sh, sw):
                            continue
                        for r, c in o.cells:
                            out[r][c] = b
                        for dr in range(sh):
                            for dc in range(sw):
                                if tsub[dr][dc] != b:
                                    out[r0 + dr][c0 + dc] = tsub[dr][dc]
                    return tuple(tuple(row) for row in out)

                if all(_per_obj_op(x) == y for x, y in train_pairs):
                    return _per_obj_op
    return None


def induce_object_attract_to_anchor(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Slide every `mover_c` pixel orthogonally toward row/col-aligned `anchor_c` pixel until adjacent."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    common = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    if len(common) < 3:
        return None
    for mover_c in common:
        for anchor_c in common:
            if mover_c == anchor_c:
                continue

            def _attract(g: Grid, _mc: int = mover_c, _ac: int = anchor_c) -> Grid:
                h, w = grid_dims(g)
                b = bg_color_of(g)
                if _mc == b or _ac == b:
                    return g
                anchors_r: dict[int, list[int]] = defaultdict(list)
                anchors_c: dict[int, list[int]] = defaultdict(list)
                movers: list[tuple[int, int]] = []
                for r in range(h):
                    for c in range(w):
                        if g[r][c] == _ac:
                            anchors_r[r].append(c)
                            anchors_c[c].append(r)
                        elif g[r][c] == _mc:
                            movers.append((r, c))
                if not movers or (not anchors_r and not anchors_c):
                    return g
                out = [list(row) for row in g]
                for mr, mc in movers:
                    best_pos = (mr, mc)
                    best_d = 10**9
                    for ac in anchors_r.get(mr, ()):
                        dc = 1 if ac > mc else -1
                        c = mc
                        while 0 <= c + dc < w and out[mr][c + dc] == b:
                            c += dc
                        if 0 <= c + dc < w and g[mr][c + dc] == _ac:
                            d = abs(c - mc)
                            if d < best_d:
                                best_d = d
                                best_pos = (mr, c)
                    for ar in anchors_c.get(mc, ()):
                        dr = 1 if ar > mr else -1
                        r = mr
                        while 0 <= r + dr < h and out[r + dr][mc] == b:
                            r += dr
                        if 0 <= r + dr < h and g[r + dr][mc] == _ac:
                            d = abs(r - mr)
                            if d < best_d:
                                best_d = d
                                best_pos = (r, mc)
                    if best_pos != (mr, mc):
                        out[mr][mc] = b
                        out[best_pos[0]][best_pos[1]] = _mc
                return tuple(tuple(row) for row in out)

            if all(_attract(x) == y for x, y in train_pairs):
                return _attract
    return None


def induce_masked_periodic_tile(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Repair a 2D periodic wallpaper occluded by an arbitrary solid mask color `mask_c`."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    common = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    for mask_c in common:
        def _repair_tile(g: Grid, _mc: int = mask_c) -> Grid:
            h, w = grid_dims(g)
            for pr in range(1, min(10, h + 1)):
                for pc in range(1, min(10, w + 1)):
                    if pr == 1 and pc == 1:
                        continue
                    tile: list[list[int | None]] = [[None] * pc for _ in range(pr)]
                    ok = True
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if v == _mc:
                                continue
                            tv = tile[r % pr][c % pc]
                            if tv is None:
                                tile[r % pr][c % pc] = v
                            elif tv != v:
                                ok = False
                                break
                        if not ok:
                            break
                    if ok and all(tile[r][c] is not None for r in range(pr) for c in range(pc)):
                        return tuple(
                            tuple(int(tile[r % pr][c % pc]) if g[r][c] == _mc else g[r][c] for c in range(w))
                            for r in range(h)
                        )
            return g

        if all(_repair_tile(x) == y for x, y in train_pairs) and any(_repair_tile(x) != x for x, _ in train_pairs):
            return _repair_tile
    return None


def induce_frame_interior_crop(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Crop the interior of the bounding hollow frame of a marker/border color (even when interior is non-empty)."""
    if not train_pairs:
        return None
    common = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    for fc in common:
        for include_border in (False, True):
            def _crop_frame(g: Grid, _fc: int = fc, _ib: bool = include_border) -> Grid:
                h, w = grid_dims(g)
                b = bg_color_of(g)
                if _fc == b:
                    return g
                pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == _fc]
                if len(pts) < 4:
                    return g
                r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
                c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
                if not _ib:
                    r0, c0, r1, c1 = r0 + 1, c0 + 1, r1 - 1, c1 - 1
                if r0 > r1 or c0 > c1:
                    return g
                return tuple(tuple(g[r][c0 : c1 + 1]) for r in range(r0, r1 + 1))

            if all(_crop_frame(x) == y for x, y in train_pairs):
                return _crop_frame
    return None


def induce_wallpaper_or_kronecker_upscale(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal group-theoretic 2D tiling (`tile` / alternating `flip_h`/`flip_v` wallpaper / bg-inverted Kronecker)."""
    if not train_pairs:
        return None
    ratios: list[tuple[int, int]] = []
    for x, y in train_pairs:
        hx, wx = grid_dims(x)
        hy, wy = grid_dims(y)
        if hx == 0 or wx == 0 or hy < hx or wy < wx or hy % hx != 0 or wy % wx != 0:
            return None
        ratios.append((hy // hx, wy // wx))
    if not ratios or all(r == (1, 1) for r in ratios):
        return None
    kr0, kc0 = ratios[0]
    fixed_k = all(r == (kr0, kc0) for r in ratios)

    # Mode 1: Direct/alternating dihedral wallpaper tiling (`(kr, kc)` copies with optional odd-row/odd-col flip)
    if fixed_k and (kr0 > 1 or kc0 > 1):
        def _flip_h(g: Grid) -> Grid:
            return tuple(tuple(reversed(row)) for row in g)

        def _flip_v(g: Grid) -> Grid:
            return tuple(reversed(g))

        for alt_r in (False, True):
            for alt_c in (False, True):
                def _tile_wp(g: Grid, _kr: int = kr0, _kc: int = kc0, _ar: bool = alt_r, _ac: bool = alt_c) -> Grid:
                    h, w = grid_dims(g)
                    rows: list[tuple[int, ...]] = []
                    for br in range(_kr):
                        g_r = _flip_v(g) if (_ar and br % 2 == 1) else g
                        for r in range(h):
                            row_cells: list[int] = []
                            for bc in range(_kc):
                                g_rc = _flip_h(g_r) if (_ac and bc % 2 == 1) else g_r
                                row_cells.extend(g_rc[r])
                            rows.append(tuple(row_cells))
                    return tuple(rows)

                if all(_tile_wp(x) == y for x, y in train_pairs):
                    return _tile_wp

    # Mode 2: Kronecker self-fractal where mask condition is `v != bg`, `v == bg`, or `v == max_color`
    if all(r == grid_dims(x) for r, (x, _) in zip(ratios, train_pairs)):
        for cond_mode in ("nonbg", "bg_fill", "nonbg_flip_h"):
            def _kron_m(g: Grid, _cm: str = cond_mode) -> Grid:
                h, w = grid_dims(g)
                b = bg_color_of(g)
                sub = tuple(tuple(reversed(row)) for row in g) if _cm == "nonbg_flip_h" else g
                out = [[b] * (w * w) for _ in range(h * h)]
                for br in range(h):
                    for bc in range(w):
                        use = (g[br][bc] == b) if _cm == "bg_fill" else (g[br][bc] != b)
                        if use:
                            for sr in range(h):
                                for sc in range(w):
                                    out[br * h + sr][bc * w + sc] = sub[sr][sc]
                return tuple(tuple(row) for row in out)

            if all(_kron_m(x) == y for x, y in train_pairs):
                return _kron_m
    return None


def induce_repaired_mask_crop(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Inpaint a `mask_c`-occluded symmetric or periodic grid, then crop the repaired `mask_c` bounding box."""
    if not train_pairs:
        return None
    common = sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs]))
    for mask_c in common:
        # Pre-check that bounding box of `mask_c` matches output dims on every train pair
        ok_dims = True
        for x, y in train_pairs:
            pts = [(r, c) for r in range(len(x)) for c in range(len(x[0])) if x[r][c] == mask_c]
            if not pts:
                ok_dims = False
                break
            r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
            c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
            if (r1 - r0 + 1, c1 - c0 + 1) != grid_dims(y):
                ok_dims = False
                break
        if not ok_dims:
            continue

        # Try 4 symmetries (H, V, Rot180, Transpose) then 2D periodic tile
        for sym_mode in ("H", "V", "ROT180", "TRANSPOSE", "PERIODIC"):
            def _repair_and_crop(g: Grid, _mc: int = mask_c, _sm: str = sym_mode) -> Grid:
                h, w = grid_dims(g)
                pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] == _mc]
                if not pts:
                    return g
                r0, r1 = min(p[0] for p in pts), max(p[0] for p in pts)
                c0, c1 = min(p[1] for p in pts), max(p[1] for p in pts)
                if _sm == "PERIODIC":
                    for pr in range(1, min(10, h + 1)):
                        for pc in range(1, min(10, w + 1)):
                            if pr == 1 and pc == 1:
                                continue
                            tile: list[list[int | None]] = [[None] * pc for _ in range(pr)]
                            ok = True
                            for r in range(h):
                                for c in range(w):
                                    v = g[r][c]
                                    if v == _mc:
                                        continue
                                    tv = tile[r % pr][c % pc]
                                    if tv is None:
                                        tile[r % pr][c % pc] = v
                                    elif tv != v:
                                        ok = False
                                        break
                                if not ok:
                                    break
                            if ok and all(tile[r][c] is not None for r in range(pr) for c in range(pc)):
                                return tuple(
                                    tuple(int(tile[r % pr][c % pc]) if g[r][c] == _mc else g[r][c] for c in range(c0, c1 + 1))
                                    for r in range(r0, r1 + 1)
                                )
                    return g
                out: list[tuple[int, ...]] = []
                for r in range(r0, r1 + 1):
                    row_o: list[int] = []
                    for c in range(c0, c1 + 1):
                        v = g[r][c]
                        if v == _mc:
                            cands_s = []
                            if _sm == "H":
                                cands_s = [(r, w - 1 - c)]
                            elif _sm == "V":
                                cands_s = [(h - 1 - r, c)]
                            elif _sm == "ROT180":
                                cands_s = [(h - 1 - r, w - 1 - c), (r, w - 1 - c), (h - 1 - r, c)]
                            elif _sm == "TRANSPOSE" and h == w:
                                cands_s = [(c, r), (w - 1 - c, h - 1 - r)]
                            for sr, sc in cands_s:
                                if 0 <= sr < h and 0 <= sc < w and g[sr][sc] != _mc:
                                    v = g[sr][sc]
                                    break
                        row_o.append(v)
                    out.append(tuple(row_o))
                return tuple(out)

            if all(_repair_and_crop(x) == y for x, y in train_pairs):
                return _repair_and_crop
    return None


def induce_cavity_property_or_marker_fill(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Fill each enclosed `bg` cavity by a deterministic mapping from cavity `area` / `(h, w)` / border color."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    for feat_mode in ("area", "dims", "border_color"):
        mapping: dict[Any, int] = {}
        ok = True
        any_filled = False
        for x, y in train_pairs:
            b = bg_color_of(x)
            h, w = grid_dims(x)
            # Find bg components NOT touching grid border
            seen = [[False] * w for _ in range(h)]
            for r in range(h):
                for c in range(w):
                    if x[r][c] == b and not seen[r][c]:
                        q = [(r, c)]
                        seen[r][c] = True
                        comp: list[tuple[int, int]] = []
                        touches_edge = False
                        qi = 0
                        while qi < len(q):
                            cr, cc = q[qi]
                            qi += 1
                            comp.append((cr, cc))
                            if cr == 0 or cr == h - 1 or cc == 0 or cc == w - 1:
                                touches_edge = True
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                nr, nc = cr + dr, cc + dc
                                if 0 <= nr < h and 0 <= nc < w and not seen[nr][nc] and x[nr][nc] == b:
                                    seen[nr][nc] = True
                                    q.append((nr, nc))
                        if touches_edge:
                            continue
                        y_vals = {y[pr][pc] for pr, pc in comp}
                        if len(y_vals) != 1:
                            ok = False
                            break
                        fill_c = next(iter(y_vals))
                        if fill_c != b:
                            any_filled = True
                        if feat_mode == "area":
                            key: Any = len(comp)
                        elif feat_mode == "dims":
                            r0, r1 = min(p[0] for p in comp), max(p[0] for p in comp)
                            c0, c1 = min(p[1] for p in comp), max(p[1] for p in comp)
                            key = (r1 - r0 + 1, c1 - c0 + 1)
                        else:
                            b_cols = sorted({
                                x[pr + dr][pc + dc]
                                for pr, pc in comp
                                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                                if 0 <= pr + dr < h and 0 <= pc + dc < w and x[pr + dr][pc + dc] != b
                            })
                            key = tuple(b_cols)
                        if key in mapping and mapping[key] != fill_c:
                            ok = False
                            break
                        mapping[key] = fill_c
                if not ok:
                    break
            if not ok:
                break
        if ok and any_filled and mapping:
            def _fill_cav(g: Grid, _fm: str = feat_mode, _mp: dict[Any, int] = dict(mapping)) -> Grid:
                b = bg_color_of(g)
                h, w = grid_dims(g)
                seen = [[False] * w for _ in range(h)]
                out = [list(row) for row in g]
                for r in range(h):
                    for c in range(w):
                        if g[r][c] == b and not seen[r][c]:
                            q = [(r, c)]
                            seen[r][c] = True
                            comp: list[tuple[int, int]] = []
                            touches_edge = False
                            qi = 0
                            while qi < len(q):
                                cr, cc = q[qi]
                                qi += 1
                                comp.append((cr, cc))
                                if cr == 0 or cr == h - 1 or cc == 0 or cc == w - 1:
                                    touches_edge = True
                                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                    nr, nc = cr + dr, cc + dc
                                    if 0 <= nr < h and 0 <= nc < w and not seen[nr][nc] and g[nr][nc] == b:
                                        seen[nr][nc] = True
                                        q.append((nr, nc))
                            if touches_edge:
                                continue
                            if _fm == "area":
                                key: Any = len(comp)
                            elif _fm == "dims":
                                r0, r1 = min(p[0] for p in comp), max(p[0] for p in comp)
                                c0, c1 = min(p[1] for p in comp), max(p[1] for p in comp)
                                key = (r1 - r0 + 1, c1 - c0 + 1)
                            else:
                                key = tuple(sorted({
                                    g[pr + dr][pc + dc]
                                    for pr, pc in comp
                                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                                    if 0 <= pr + dr < h and 0 <= pc + dc < w and g[pr + dr][pc + dc] != b
                                }))
                            if key in _mp:
                                fc = _mp[key]
                                for pr, pc in comp:
                                    out[pr][pc] = fc
                return tuple(tuple(row) for row in out)

            if all(_fill_cav(x) == y for x, y in train_pairs):
                return _fill_cav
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
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    x0, y0 = train_pairs[0]
    b0 = bg_color_of(x0)
    bg_by_x = [bg_color_of(x) for x, _ in train_pairs]
    fill_added = sorted({
        y[r][c] for (x, y), bx in zip(train_pairs, bg_by_x) for r in range(len(x)) for c in range(len(x[0]))
        if x[r][c] == bx and y[r][c] != x[r][c]
    })
    if not fill_added:
        return None
    common = [c for c in sorted(set.intersection(*[{v for row in x for v in row} for x, _ in train_pairs])) if c != b0]
    for seed_c in common[:4]:
        for conn8 in (False, True):
            fill_cands = ([seed_c] if seed_c in fill_added else []) + [c for c in fill_added[:2] if c != seed_c]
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

                if _flood(x0) == y0 and all(_flood(x) == y for x, y in train_pairs[1:]):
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


def induce_compositional_object_program(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Bidirectional object-property relational recolor / rank-preserving transform with strict LOO check."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None
    # Mode 0: connected-component size-rank -> output color mapping; Mode 1: unique color vs non-unique
    for mode in (0, 1):
        rank_to_color: dict[int, int] = {}
        ok = True
        for x, y in train_pairs:
            bg = bg_color_of(x)
            objs = extract_components(x, bg=bg, connectivity=4)
            if not objs:
                ok = False
                break
            ordered = sorted(objs, key=lambda o: (-len(o.cells), o.color, o.bbox))
            # Determine rank: 0 = largest, 1 = next (or smallest)
            for idx, ob in enumerate(ordered):
                key = idx if mode == 0 else (1 if len(ob.cells) == 1 else 0)
                outs = {y[r][c] for r, c in ob.cells}
                if len(outs) != 1:
                    ok = False
                    break
                oc = next(iter(outs))
                if key in rank_to_color and rank_to_color[key] != oc:
                    ok = False
                    break
                rank_to_color[key] = oc
            if not ok:
                break
        if ok and rank_to_color and len(train_pairs) >= 2:
            # Strict LOO check
            loo_ok = True
            for hi in range(len(train_pairs)):
                sub_map: dict[int, int] = {}
                for j, (x, y) in enumerate(train_pairs):
                    if j == hi:
                        continue
                    bg = bg_color_of(x)
                    objs = sorted(extract_components(x, bg=bg, connectivity=4), key=lambda o: (-len(o.cells), o.color, o.bbox))
                    for idx, ob in enumerate(objs):
                        key = idx if mode == 0 else (1 if len(ob.cells) == 1 else 0)
                        sub_map[key] = next(iter({y[r][c] for r, c in ob.cells}))
                hx, hy = train_pairs[hi]
                hbg = bg_color_of(hx)
                hobjs = sorted(extract_components(hx, bg=hbg, connectivity=4), key=lambda o: (-len(o.cells), o.color, o.bbox))
                pred = [list(row) for row in hx]
                for idx, ob in enumerate(hobjs):
                    key = idx if mode == 0 else (1 if len(ob.cells) == 1 else 0)
                    if key not in sub_map:
                        loo_ok = False
                        break
                    for r, c in ob.cells:
                        pred[r][c] = sub_map[key]
                if not loo_ok or tuple(tuple(row) for row in pred) != hy:
                    loo_ok = False
                    break
            if not loo_ok:
                continue
            cap_m, cap_map = mode, dict(rank_to_color)
            def _apply_obj(g: Grid, _m: int = cap_m, _mp: dict[int, int] = cap_map) -> Grid:
                bg = bg_color_of(g)
                objs = sorted(extract_components(g, bg=bg, connectivity=4), key=lambda o: (-len(o.cells), o.color, o.bbox))
                out = [list(row) for row in g]
                for idx, ob in enumerate(objs):
                    key = idx if _m == 0 else (1 if len(ob.cells) == 1 else 0)
                    if key in _mp:
                        nc = _mp[key]
                        for r, c in ob.cells:
                            out[r][c] = nc
                return tuple(tuple(row) for row in out)
            return _apply_obj
    return None


def induce_concentric_band_repair(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Zhiyilang/ARC-AGI-2 concentric Chebyshev ring / border-band period generator (`0` weights)."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) or min(grid_dims(x)) < 4 for x, y in train_pairs):
        return None
    def _band_key(v: int, d: int, m: int) -> tuple[int, int, int]:
        if m == 0:
            return (v, 1 if d == 0 else 0, 0)
        if m == 1:
            return (v, d % 2, 0)
        return (v, d, 0)

    for feat_mode in (0, 1, 2):
        table: dict[tuple[int, int, int], int] = {}
        consistent = True
        for x, y in train_pairs:
            h, w = grid_dims(x)
            for r in range(h):
                for c in range(w):
                    d = min(r, c, h - 1 - r, w - 1 - c)
                    key = _band_key(x[r][c], d, feat_mode)
                    if key in table and table[key] != y[r][c]:
                        consistent = False
                        break
                    table[key] = y[r][c]
                if not consistent:
                    break
            if not consistent:
                break
        if consistent and len(table) <= 64:
            if len(train_pairs) >= 2:
                loo_ok = True
                for hi in range(len(train_pairs)):
                    sub_t: dict[tuple[int, int, int], int] = {}
                    for j, (x, y) in enumerate(train_pairs):
                        if j == hi:
                            continue
                        h, w = grid_dims(x)
                        for r in range(h):
                            for c in range(w):
                                d = min(r, c, h - 1 - r, w - 1 - c)
                                sub_t[_band_key(x[r][c], d, feat_mode)] = y[r][c]
                    hx, hy = train_pairs[hi]
                    hh, hw = grid_dims(hx)
                    for r in range(hh):
                        for c in range(hw):
                            d = min(r, c, hh - 1 - r, hw - 1 - c)
                            if sub_t.get(_band_key(hx[r][c], d, feat_mode), hx[r][c]) != hy[r][c]:
                                loo_ok = False
                                break
                        if not loo_ok:
                            break
                    if not loo_ok:
                        break
                if not loo_ok:
                    continue
            cap_m, cap_t = feat_mode, dict(table)
            def _apply_band(g: Grid, _m: int = cap_m, _tb: dict[tuple[int, int, int], int] = cap_t) -> Grid:
                h, w = grid_dims(g)
                return tuple(
                    tuple(
                        _tb.get(_band_key(g[r][c], min(r, c, h - 1 - r, w - 1 - c), _m), g[r][c])
                        for c in range(w)
                    )
                    for r in range(h)
                )
            return _apply_band
    return None


def induce_periodic_band_generator(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Zhiyilang-style periodic nested-band / frame generator inferred from input palette order.

    Handles outputs whose cells are generated as periodic concentric Chebyshev bands or
    striped bands with palette extracted purely from each input grid (order of appearance,
    frequency rank, or top-to-bottom non-bg sequence) with strict exact-pair verification.
    """
    if not train_pairs or any(grid_dims(x) != grid_dims(y) or min(grid_dims(x)) < 3 for x, y in train_pairs):
        return None

    def _palette_from(g: Grid, mode: str) -> tuple[int, ...]:
        bg = bg_color_of(g)
        seen: list[int] = []
        cnt: Counter[int] = Counter()
        for row in g:
            for v in row:
                if v != bg:
                    cnt[v] += 1
                    if v not in seen:
                        seen.append(v)
        if not seen:
            return (0,)
        if mode == "appear":
            return tuple(seen)
        if mode == "rev_appear":
            return tuple(reversed(seen))
        if mode == "freq_desc":
            return tuple(c for c, _ in cnt.most_common())
        if mode == "freq_asc":
            return tuple(reversed([c for c, _ in cnt.most_common()]))
        return tuple(sorted(seen))

    for coord_mode in ("chebyshev_outer", "chebyshev_inner", "manhattan", "row_stripe", "col_stripe"):
        for pal_mode in ("appear", "rev_appear", "freq_desc", "freq_asc", "sorted"):
            for bg_mode in ("use_pal", "keep_bg"):
                def _gen(g: Grid, _cm: str = coord_mode, _pm: str = pal_mode, _bm: str = bg_mode) -> Grid:
                    h, w = grid_dims(g)
                    pal = _palette_from(g, _pm)
                    p_len = len(pal)
                    bg = bg_color_of(g)
                    max_d = min((h - 1) // 2, (w - 1) // 2)
                    rows_out: list[tuple[int, ...]] = []
                    for r in range(h):
                        r_out: list[int] = []
                        for c in range(w):
                            if _bm == "keep_bg" and g[r][c] == bg and False:
                                r_out.append(bg)
                                continue
                            if _cm == "chebyshev_outer":
                                k = min(r, c, h - 1 - r, w - 1 - c)
                            elif _cm == "chebyshev_inner":
                                k = max_d - min(r, c, h - 1 - r, w - 1 - c)
                            elif _cm == "manhattan":
                                k = r + c
                            elif _cm == "row_stripe":
                                k = r
                            else:
                                k = c
                            r_out.append(pal[k % p_len])
                        rows_out.append(tuple(r_out))
                    return tuple(rows_out)

                if all(_gen(x) == y for x, y in train_pairs):
                    return _gen
    return None


def induce_diagonal_ray_connect(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Connect same-color foreground cells aligned on 45-degree diagonals (`|dr| == |dc|`)."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None
    for overwrite_fg in (False, True):
        def _apply(g: Grid, _ow: bool = overwrite_fg) -> Grid:
            h, w = grid_dims(g)
            bg = bg_color_of(g)
            out = [list(row) for row in g]
            by_col: dict[int, list[tuple[int, int]]] = defaultdict(list)
            for r in range(h):
                for c in range(w):
                    if g[r][c] != bg:
                        by_col[g[r][c]].append((r, c))
            for col, pts in by_col.items():
                if len(pts) < 2 or len(pts) > 32:
                    continue
                for i in range(len(pts)):
                    r1, c1 = pts[i]
                    for j in range(i + 1, len(pts)):
                        r2, c2 = pts[j]
                        dr, dc = r2 - r1, c2 - c1
                        if dr != 0 and abs(dr) == abs(dc):
                            sr = 1 if dr > 0 else -1
                            sc = 1 if dc > 0 else -1
                            cr, cc = r1 + sr, c1 + sc
                            while (cr, cc) != (r2, c2):
                                if _ow or out[cr][cc] == bg:
                                    out[cr][cc] = col
                                cr += sr
                                cc += sc
            return tuple(tuple(r) for r in out)

        if all(_apply(x) == y for x, y in train_pairs) and any(_apply(x) != x for x, _ in train_pairs):
            return _apply
    return None


def hungarian_min_assignment(cost: Sequence[Sequence[float]]) -> tuple[float, list[tuple[int, int]]]:
    """Exact O(N^3) Kuhn-Munkres / Hungarian minimum-cost bipartite matching (pure Python)."""
    n_rows = len(cost)
    n_cols = len(cost[0]) if n_rows else 0
    if n_rows == 0 or n_cols == 0:
        return 0.0, []
    transposed = n_rows > n_cols
    mat = (
        [[float(cost[j][i]) for j in range(n_rows)] for i in range(n_cols)]
        if transposed
        else [[float(cost[i][j]) for j in range(n_cols)] for i in range(n_rows)]
    )
    n, m = len(mat), len(mat[0])
    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)
    inf = 1e18
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [inf] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = inf
            j1 = 0
            row_i0 = mat[i0 - 1]
            for j in range(1, m + 1):
                if not used[j]:
                    cur = row_i0[j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    pairs: list[tuple[int, int]] = []
    tot = 0.0
    for j in range(1, m + 1):
        if p[j] > 0:
            r_i, c_j = p[j] - 1, j - 1
            tot += mat[r_i][c_j]
            pairs.append((c_j, r_i) if transposed else (r_i, c_j))
    pairs.sort()
    return tot, pairs


def _grid_features_50d(g: Grid) -> list[float]:
    """Deterministic 50D topological + geometric + color feature vector (aviad12g Tier-1 L2)."""
    h, w = grid_dims(g)
    area = float(max(1, h * w))
    bg = bg_color_of(g)
    counts = [0] * 10
    nz_cells = 0
    r_sum = 0.0
    c_sum = 0.0
    h_sym = 0
    v_sym = 0
    t_sym = 0
    edges = 0
    for r in range(h):
        row = g[r]
        for c in range(w):
            v = row[c] % 10
            counts[v] += 1
            if row[c] != bg:
                nz_cells += 1
                r_sum += r
                c_sum += c
            if row[c] == row[w - 1 - c]:
                h_sym += 1
            if row[c] == g[h - 1 - r][c]:
                v_sym += 1
            if r < w and c < h and row[c] == g[c][r]:
                t_sym += 1
            if r + 1 < h and row[c] != g[r + 1][c]:
                edges += 1
            if c + 1 < w and row[c] != row[c + 1]:
                edges += 1
    objs = extract_components(g, bg=bg, connectivity=4)
    n_objs = len(objs)
    areas = sorted((len(o.cells) for o in objs), reverse=True)
    holes_sum = sum(o.holes for o in objs)
    row_nz = sum(1 for r in range(h) if any(x != bg for x in g[r])) / float(max(1, h))
    col_nz = sum(1 for c in range(w) if any(g[r][c] != bg for r in range(h))) / float(max(1, w))
    feats: list[float] = [
        h / 30.0, w / 30.0, area / 900.0, nz_cells / area,
        (r_sum / max(1, nz_cells)) / max(1, h), (c_sum / max(1, nz_cells)) / max(1, w),
        h_sym / area, v_sym / area, t_sym / area, edges / (2.0 * area),
        n_objs / 20.0, (areas[0] / area) if areas else 0.0,
        (areas[1] / area) if len(areas) > 1 else 0.0,
        (areas[-1] / area) if areas else 0.0,
        holes_sum / 10.0, row_nz, col_nz,
        float(len({o.color for o in objs})) / 10.0,
        float(bg) / 9.0,
        float(h == w),
    ]
    # 10 normalized color frequencies + 20 structural quadrant/ring density projections = 50 dims
    feats.extend(cnt / area for cnt in counts)
    mh, mw = max(1, h // 2), max(1, w // 2)
    quad_nz = [0, 0, 0, 0]
    quad_tot = [0, 0, 0, 0]
    for r in range(h):
        qi = 0 if r < mh else 2
        for c in range(w):
            q = qi + (0 if c < mw else 1)
            quad_tot[q] += 1
            if g[r][c] != bg:
                quad_nz[q] += 1
    feats.extend(quad_nz[q] / max(1, quad_tot[q]) for q in range(4))
    # 16 compact spatial/shape signatures
    feats.extend([
        sum(1 for o in objs if o.bbox_height == o.bbox_width) / max(1, n_objs),
        sum(1 for o in objs if len(o.cells) == 1) / max(1, n_objs),
        sum(1 for o in objs if o.holes > 0) / max(1, n_objs),
        sum(1 for o in objs if len(o.cells) == o.bbox_height * o.bbox_width) / max(1, n_objs),
        (sum(o.bbox_height for o in objs) / max(1, n_objs)) / max(1, h),
        (sum(o.bbox_width for o in objs) / max(1, n_objs)) / max(1, w),
        float(sum(1 for c in counts if c > 0)) / 10.0,
        float(h > w), float(w > h),
        float(n_objs == 1), float(n_objs == 2), float(n_objs >= 3),
        edges / max(1.0, float(nz_cells)),
        float(max(counts) / area),
        float(nz_cells > 0),
        float(holes_sum > 0),
    ])
    return feats[:50]


def _hungarian_object_cost(g1: Grid, g2: Grid) -> float:
    """Tier-2 optimal blob-to-blob assignment cost between two grids."""
    o1 = extract_components(g1, bg=bg_color_of(g1), connectivity=4)[:12]
    o2 = extract_components(g2, bg=bg_color_of(g2), connectivity=4)[:12]
    if not o1 and not o2:
        return 0.0
    if not o1 or not o2:
        return float(len(o1) + len(o2)) * 2.0
    h1, w1 = grid_dims(g1)
    h2, w2 = grid_dims(g2)
    cmat: list[list[float]] = []
    for a in o1:
        row_c: list[float] = []
        ca_r = (a.bbox[0] + a.bbox[2]) / (2.0 * max(1, h1))
        ca_c = (a.bbox[1] + a.bbox[3]) / (2.0 * max(1, w1))
        for b in o2:
            cb_r = (b.bbox[0] + b.bbox[2]) / (2.0 * max(1, h2))
            cb_c = (b.bbox[1] + b.bbox[3]) / (2.0 * max(1, w2))
            cost_val = (
                abs(len(a.cells) - len(b.cells)) / float(max(1, len(a.cells), len(b.cells)))
                + abs(a.bbox_height - b.bbox_height) * 0.2
                + abs(a.bbox_width - b.bbox_width) * 0.2
                + (0.0 if a.color == b.color else 0.35)
                + abs(a.holes - b.holes) * 0.5
                + abs(ca_r - cb_r) + abs(ca_c - cb_c)
            )
            row_c.append(cost_val)
        cmat.append(row_c)
    tot, _ = hungarian_min_assignment(cmat)
    return tot + abs(len(o1) - len(o2)) * 1.5


def induce_hungarian_object_cond(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Induce component-count-shift & per-object conditional rules via Hungarian blob assignment."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None
    # Family A: keep/drop/recolor connected components by invariant structural predicate
    # (directly targets component-count shifts: e.g., keep only objects with holes, squares, max/min area, or >=2 cells)
    predicates: tuple[tuple[str, Callable[[GridObject, Sequence[GridObject]], bool]], ...] = (
        ("is_max_area", lambda o, all_o: len(o.cells) == max(len(z.cells) for z in all_o)),
        ("is_min_area", lambda o, all_o: len(o.cells) == min(len(z.cells) for z in all_o)),
        ("has_holes", lambda o, all_o: o.holes > 0),
        ("no_holes", lambda o, all_o: o.holes == 0),
        ("is_square_bbox", lambda o, all_o: o.bbox_height == o.bbox_width and len(o.cells) > 1),
        ("is_singleton", lambda o, all_o: len(o.cells) == 1),
        ("multi_cell", lambda o, all_o: len(o.cells) > 1),
        ("is_full_rect", lambda o, all_o: len(o.cells) == o.bbox_height * o.bbox_width and len(o.cells) > 1),
    )
    for pred_name, pred_fn in predicates:
        # Mode 0: erase non-matching objects to bg (component-count drop!)
        def _keep_pred(g: Grid, _pf: Callable[[GridObject, Sequence[GridObject]], bool] = pred_fn) -> Grid:
            bg = bg_color_of(g)
            objs = extract_components(g, bg=bg, connectivity=4)
            out = [[bg] * len(g[0]) for _ in range(len(g))]
            for ob in objs:
                if _pf(ob, objs):
                    for r, c in ob.cells:
                        out[r][c] = g[r][c]
            return tuple(tuple(row) for row in out)

        if all(_keep_pred(x) == y for x, y in train_pairs) and any(_keep_pred(x) != x for x, _ in train_pairs):
            return _keep_pred

        # Mode 1: recolor matching objects to an invariant color (or swap to majority/minority color)
        true_cols: set[int] = set()
        false_cols: set[int] = set()
        ok_r = True
        for x, y in train_pairs:
            bg = bg_color_of(x)
            objs = extract_components(x, bg=bg, connectivity=4)
            if not objs:
                ok_r = False
                break
            for ob in objs:
                outs = {y[r][c] for r, c in ob.cells}
                if len(outs) != 1:
                    ok_r = False
                    break
                oc = next(iter(outs))
                if pred_fn(ob, objs):
                    true_cols.add(oc)
                else:
                    false_cols.add(oc)
            if not ok_r:
                break
        if ok_r and len(true_cols) == 1 and len(false_cols) <= 1 and len(train_pairs) >= 2:
            tc = next(iter(true_cols))
            fc = next(iter(false_cols)) if false_cols else None

            def _recolor_pred(
                g: Grid,
                _pf: Callable[[GridObject, Sequence[GridObject]], bool] = pred_fn,
                _tc: int = tc,
                _fc: int | None = fc,
            ) -> Grid:
                bg = bg_color_of(g)
                objs = extract_components(g, bg=bg, connectivity=4)
                out = [list(row) for row in g]
                for ob in objs:
                    nc = _tc if _pf(ob, objs) else _fc
                    if nc is not None:
                        for r, c in ob.cells:
                            out[r][c] = nc
                return tuple(tuple(row) for row in out)

            if all(_recolor_pred(x) == y for x, y in train_pairs) and any(_recolor_pred(x) != x for x, _ in train_pairs):
                return _recolor_pred

    # Family B: Hungarian matched per-object constant (dr, dc) shift (handles multi-object independent shifts!)
    shift_by_rank: dict[int, tuple[int, int]] = {}
    ok_h = True
    for x, y in train_pairs:
        bgx = bg_color_of(x)
        bgy = bg_color_of(y)
        o1 = sorted(extract_components(x, bg=bgx, connectivity=4), key=lambda o: (-len(o.cells), o.color, o.bbox))
        o2 = extract_components(y, bg=bgy, connectivity=4)
        if not o1 or len(o1) != len(o2) or len(o1) > 10:
            ok_h = False
            break
        cmat = [
            [
                (0.0 if a.norm_mask == b.norm_mask else 10.0) + (0.0 if a.color == b.color else 1.0)
                for b in o2
            ]
            for a in o1
        ]
        tot_c, pairs_h = hungarian_min_assignment(cmat)
        if tot_c >= 10.0 or len(pairs_h) != len(o1):
            ok_h = False
            break
        for i1, i2 in pairs_h:
            dr = o2[i2].bbox[0] - o1[i1].bbox[0]
            dc = o2[i2].bbox[1] - o1[i1].bbox[1]
            if i1 in shift_by_rank and shift_by_rank[i1] != (dr, dc):
                ok_h = False
                break
            shift_by_rank[i1] = (dr, dc)
        if not ok_h:
            break
    if ok_h and shift_by_rank and any(v != (0, 0) for v in shift_by_rank.values()):
        cap_sh = dict(shift_by_rank)

        def _shift_hung(g: Grid, _sh: dict[int, tuple[int, int]] = cap_sh) -> Grid:
            bg = bg_color_of(g)
            h, w = grid_dims(g)
            objs = sorted(extract_components(g, bg=bg, connectivity=4), key=lambda o: (-len(o.cells), o.color, o.bbox))
            out = [[bg] * w for _ in range(h)]
            for idx, ob in enumerate(objs):
                dr, dc = _sh.get(idx, (0, 0))
                for r, c in ob.cells:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        out[nr][nc] = g[r][c]
            return tuple(tuple(row) for row in out)

        if all(_shift_hung(x) == y for x, y in train_pairs):
            return _shift_hung
    return None


def induce_celltree_feature_ca(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """joyboseroy/celltree5 + CHIMERA invariant feature-projection CA with strict LOO verification."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) or min(grid_dims(x)) < 3 for x, y in train_pairs):
        return None
    for fmode in (0, 1):
        table: dict[tuple[Any, ...], int] = {}
        consistent = True
        for x, y in train_pairs:
            h, w = grid_dims(x)
            bg = bg_color_of(x)
            row_has = [any(x[r][cc] != bg for cc in range(w)) for r in range(h)]
            col_has = [any(x[rr][c] != bg for rr in range(h)) for c in range(w)]
            for r in range(h):
                for c in range(w):
                    n4_nz = sum(
                        1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        if 0 <= r + dr < h and 0 <= c + dc < w and x[r + dr][c + dc] != bg
                    )
                    k = (
                        (x[r][c], n4_nz, int(row_has[r]), int(col_has[c]))
                        if fmode == 0
                        else (x[r][c], r % 2, c % 2, n4_nz)
                    )
                    if k in table and table[k] != y[r][c]:
                        consistent = False
                        break
                    table[k] = y[r][c]
                if not consistent:
                    break
            if not consistent:
                break
        if consistent and len(table) <= 64 and len(train_pairs) >= 2:
            loo_ok = True
            for hi in range(len(train_pairs)):
                sub_t: dict[tuple[Any, ...], int] = {}
                for j, (x, y) in enumerate(train_pairs):
                    if j == hi:
                        continue
                    h, w = grid_dims(x)
                    bg = bg_color_of(x)
                    row_has = [any(x[r][cc] != bg for cc in range(w)) for r in range(h)]
                    col_has = [any(x[rr][c] != bg for rr in range(h)) for c in range(w)]
                    for r in range(h):
                        for c in range(w):
                            n4_nz = sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and x[r + dr][c + dc] != bg)
                            k = (x[r][c], n4_nz, int(row_has[r]), int(col_has[c])) if fmode == 0 else (x[r][c], r % 2, c % 2, n4_nz)
                            sub_t[k] = y[r][c]
                hx, hy = train_pairs[hi]
                hh, hw = grid_dims(hx)
                hbg = bg_color_of(hx)
                hrow_has = [any(hx[r][cc] != hbg for cc in range(hw)) for r in range(hh)]
                hcol_has = [any(hx[rr][c] != hbg for rr in range(hh)) for c in range(hw)]
                for r in range(hh):
                    for c in range(hw):
                        n4_nz = sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < hh and 0 <= c + dc < hw and hx[r + dr][c + dc] != hbg)
                        k = (hx[r][c], n4_nz, int(hrow_has[r]), int(hcol_has[c])) if fmode == 0 else (hx[r][c], r % 2, c % 2, n4_nz)
                        if sub_t.get(k, hx[r][c]) != hy[r][c]:
                            loo_ok = False
                            break
                    if not loo_ok:
                        break
                if not loo_ok:
                    break
            if not loo_ok:
                continue
            cap_fm, cap_tb = fmode, dict(table)
            def _apply_ct(g: Grid, _m: int = cap_fm, _tb: dict[tuple[Any, ...], int] = cap_tb) -> Grid:
                h, w = grid_dims(g)
                bg = bg_color_of(g)
                row_has = [any(g[r][cc] != bg for cc in range(w)) for r in range(h)]
                col_has = [any(g[rr][c] != bg for rr in range(h)) for c in range(w)]
                return tuple(
                    tuple(
                        _tb.get(
                            (
                                g[r][c],
                                sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg),
                                int(row_has[r]),
                                int(col_has[c]),
                            ) if _m == 0 else (
                                g[r][c],
                                r % 2,
                                c % 2,
                                sum(1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg),
                            ),
                            g[r][c],
                        )
                        for c in range(w)
                    )
                    for r in range(h)
                )
            return _apply_ct
    return None


# ---------------------------------------------------------------------------
# 4. Organ 3 + Organ 5: Bidirectional Algebraic Solver + E-Stitch Library
# ---------------------------------------------------------------------------


@dataclass
class CompiledGridMacro:
    name: str
    op_chain: tuple[str, ...]
    reuse_count: int = 1


def induce_interior_cavity_fill(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Universal topological hole filler: fill border-unreachable `bg` cavities inside closed objects."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    from collections import deque

    def _cavities(g: Grid, b: int) -> list[tuple[int, int]]:
        h, w = grid_dims(g)
        vis = [[False] * w for _ in range(h)]
        q: deque[tuple[int, int]] = deque()
        for r in range(h):
            for c in (0, w - 1):
                if g[r][c] == b and not vis[r][c]:
                    vis[r][c] = True
                    q.append((r, c))
        for c in range(w):
            for r in (0, h - 1):
                if g[r][c] == b and not vis[r][c]:
                    vis[r][c] = True
                    q.append((r, c))
        while q:
            r, c = q.popleft()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] == b:
                    vis[nr][nc] = True
                    q.append((nr, nc))
        return [(r, c) for r in range(h) for c in range(w) if g[r][c] == b and not vis[r][c]]

    # Try filling interior cavities with a consistent color (or neighbor-boundary color)
    cand_colors: list[int] = []
    for x, y in train_pairs:
        b = bg_color_of(x)
        for r, c in _cavities(x, b):
            if y[r][c] != b and y[r][c] not in cand_colors:
                cand_colors.append(y[r][c])
    for fill_mode in (["boundary"] + cand_colors[:4]):
        def _fn(g: Grid, _fm=fill_mode) -> Grid:
            h, w = grid_dims(g)
            b = bg_color_of(g)
            out = [list(row) for row in g]
            for r, c in _cavities(g, b):
                if _fm == "boundary":
                    neigh = [g[r + dr][c + dc] for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != b]
                    if neigh:
                        out[r][c] = Counter(neigh).most_common(1)[0][0]
                else:
                    out[r][c] = int(_fm)
            return tuple(tuple(row) for row in out)

        if all(_fn(x) == y for x, y in train_pairs):
            return _fn
    return None


def induce_raycast_connect(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Connect aligned same-color endpoints horizontally/vertically (and optionally diagonally) across `bg`."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    for diag in (False, True):
        def _fn(g: Grid, _diag: bool = diag) -> Grid:
            h, w = grid_dims(g)
            b = bg_color_of(g)
            out = [list(row) for row in g]
            by_color: dict[int, list[tuple[int, int]]] = {}
            for r in range(h):
                for c in range(w):
                    if g[r][c] != b:
                        by_color.setdefault(g[r][c], []).append((r, c))
            for col, pts in by_color.items():
                if len(pts) < 2:
                    continue
                for i in range(len(pts)):
                    r1, c1 = pts[i]
                    for j in range(i + 1, len(pts)):
                        r2, c2 = pts[j]
                        dr, dc = r2 - r1, c2 - c1
                        if dr == 0 and dc != 0:
                            step = 1 if dc > 0 else -1
                            if all(g[r1][cc] == b for cc in range(c1 + step, c2, step)):
                                for cc in range(c1 + step, c2, step):
                                    out[r1][cc] = col
                        elif dc == 0 and dr != 0:
                            step = 1 if dr > 0 else -1
                            if all(g[rr][c1] == b for rr in range(r1 + step, r2, step)):
                                for rr in range(r1 + step, r2, step):
                                    out[rr][c1] = col
                        elif _diag and abs(dr) == abs(dc) and abs(dr) > 1:
                            sr = 1 if dr > 0 else -1
                            sc = 1 if dc > 0 else -1
                            steps = abs(dr)
                            if all(g[r1 + k * sr][c1 + k * sc] == b for k in range(1, steps)):
                                for k in range(1, steps):
                                    out[r1 + k * sr][c1 + k * sc] = col
            return tuple(tuple(row) for row in out)

        if all(_fn(x) == y for x, y in train_pairs):
            return _fn
    return None


def induce_orthogonal_ray_intersect(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Connect pairs of non-bg markers via orthogonal axis-ray intersections (`(r1,c1) -> corner -> (r2,c2)` or corner-only)."""
    if not train_pairs or not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    paint_colors: set[int] = set()
    for x, y in train_pairs:
        b = bg_color_of(x)
        h, w = grid_dims(x)
        for r in range(h):
            for c in range(w):
                if x[r][c] == b and y[r][c] != b:
                    paint_colors.add(y[r][c])
    if len(paint_colors) != 1:
        return None
    paint_col = next(iter(paint_colors))

    for mode in ("v_then_h_all", "h_then_v_all", "both_corners", "corner_only_vh", "corner_only_hv", "same_color_l"):
        def _fn(g: Grid, _mode: str = mode, _pcol: int = paint_col) -> Grid:
            h, w = grid_dims(g)
            b = bg_color_of(g)
            out = [list(row) for row in g]
            pts = [(r, c, g[r][c]) for r in range(h) for c in range(w) if g[r][c] != b]
            if len(pts) < 2 or len(pts) > 24:
                return g
            for i in range(len(pts)):
                r1, c1, col1 = pts[i]
                for j in range(i + 1, len(pts)):
                    r2, c2, col2 = pts[j]
                    if r1 == r2 or c1 == c2:
                        continue
                    if _mode == "same_color_l" and col1 != col2:
                        continue
                    up_r, up_c = (r1, c1) if r1 < r2 else (r2, c2)
                    lo_r, lo_c = (r2, c2) if r1 < r2 else (r1, c1)
                    if _mode in ("v_then_h_all", "same_color_l"):
                        cr, cc = lo_r, up_c
                        if out[cr][cc] == b or out[cr][cc] == _pcol:
                            for rr in range(up_r + 1, lo_r + 1):
                                if g[rr][up_c] == b:
                                    out[rr][up_c] = _pcol
                            step = 1 if up_c > lo_c else -1
                            for cx in range(lo_c + step, up_c + step, step):
                                if g[lo_r][cx] == b:
                                    out[lo_r][cx] = _pcol
                    elif _mode == "h_then_v_all":
                        cr, cc = up_r, lo_c
                        if out[cr][cc] == b or out[cr][cc] == _pcol:
                            step = 1 if lo_c > up_c else -1
                            for cx in range(up_c + step, lo_c + step, step):
                                if g[up_r][cx] == b:
                                    out[up_r][cx] = _pcol
                            for rr in range(up_r, lo_r):
                                if g[rr][lo_c] == b:
                                    out[rr][lo_c] = _pcol
                    elif _mode == "both_corners":
                        for cr, cc in ((lo_r, up_c), (up_r, lo_c)):
                            if g[cr][cc] == b:
                                out[cr][cc] = _pcol
                    elif _mode == "corner_only_vh":
                        if g[lo_r][up_c] == b:
                            out[lo_r][up_c] = _pcol
                    elif _mode == "corner_only_hv":
                        if g[up_r][lo_c] == b:
                            out[up_r][lo_c] = _pcol
            return tuple(tuple(row) for row in out)

        if all(_fn(x) == y for x, y in train_pairs):
            return _fn
    return None


def induce_periodic_tiling(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Inpaint masked/incomplete cells (`bg` or a consistent mask color) by minimal 2D period `(pr, pc)`."""
    if not all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None
    for mask_mode in ("bg", "mode_hole"):
        def _fn(g: Grid, _mm: str = mask_mode) -> Grid:
            h, w = grid_dims(g)
            mask_c = bg_color_of(g) if _mm == "bg" else min(
                {v for row in g for v in row},
                key=lambda c: sum(1 for row in g for v in row if v == c),
            )
            for pr in range(1, min(h, 10) + 1):
                for pc in range(1, min(w, 10) + 1):
                    if pr == h and pc == w:
                        continue
                    tile: dict[tuple[int, int], int] = {}
                    consistent = True
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if v == mask_c:
                                continue
                            k = (r % pr, c % pc)
                            if k in tile and tile[k] != v:
                                consistent = False
                                break
                            tile[k] = v
                        if not consistent:
                            break
                    if consistent and len(tile) == pr * pc:
                        return tuple(tuple(tile[(r % pr, c % pc)] for c in range(w)) for r in range(h))
            return g

        if all(_fn(x) == y for x, y in train_pairs):
            return _fn
    return None


def induce_relational_object_interaction(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Pairwise object-to-object relational transformations for multi-rule ARC-AGI-2 grids (`0` weights).

    Synthesizes general object-relation programs without task templates:
      1. Shape-match legend recolor: objects whose relative geometry matches an anchor/legend object
         (smallest / unique-color / 1-cell / D4-invariant shape) adopt that anchor's color (or the
         anchor adopts the matched object's color).
      2. Enclosure / contact predicate: keep, delete, or recolor objects that lie strictly inside
         another object's bounding box, or touch/share row-or-col span with a distinct anchor object.
    """
    if not train_pairs or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None
    from collections import Counter as _Ctr, deque as _dq

    def _bg_of(g: Grid) -> int:
        flat = [c for row in g for c in row]
        return _Ctr(flat).most_common(1)[0][0] if flat else 0

    def _comps(g: Grid, same_color: bool = True) -> list[dict[str, Any]]:
        h, w = len(g), len(g[0]) if g else 0
        bg = _bg_of(g)
        vis = [[False] * w for _ in range(h)]
        out: list[dict[str, Any]] = []
        for r in range(h):
            for c in range(w):
                if g[r][c] == bg or vis[r][c]:
                    continue
                target_c = g[r][c]
                q = _dq([(r, c)])
                vis[r][c] = True
                pts: list[tuple[int, int, int]] = []
                while q:
                    cr, cc = q.popleft()
                    pts.append((cr, cc, g[cr][cc]))
                    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] != bg:
                            if not same_color or g[nr][nc] == target_c:
                                vis[nr][nc] = True
                                q.append((nr, nc))
                r0 = min(p[0] for p in pts)
                c0 = min(p[1] for p in pts)
                r1 = max(p[0] for p in pts)
                c1 = max(p[1] for p in pts)
                shape = frozenset((pr - r0, pc - c0) for pr, pc, _ in pts)
                out.append({
                    "pts": pts,
                    "color": target_c,
                    "area": len(pts),
                    "bbox": (r0, c0, r1, c1),
                    "shape": shape,
                    "bg": bg,
                })
        return out

    # Strategy 1: Shape-signature recolor from smallest/largest matching-area or matching-shape anchor
    for match_by in ("shape", "area"):
        for anchor_mode in ("smallest_with_match", "largest_with_match"):
            def _shape_match_recolor(g: Grid, _mb=match_by, _am=anchor_mode) -> Grid:
                bg = _bg_of(g)
                cs = _comps(g, same_color=True)
                if len(cs) < 2:
                    return g
                out = [list(row) for row in g]
                groups: dict[Any, list[dict[str, Any]]] = {}
                for o in cs:
                    groups.setdefault(o[_mb], []).append(o)
                for _k, grp in groups.items():
                    if len(grp) < 2:
                        continue
                    anchor = min(grp, key=lambda o: o["color"]) if _am == "smallest_with_match" else max(grp, key=lambda o: o["color"])
                    for o in grp:
                        for pr, pc, _ in o["pts"]:
                            out[pr][pc] = anchor["color"]
                return tuple(tuple(row) for row in out)

            try:
                if all(_shape_match_recolor(x) == y for x, y in train_pairs):
                    return _shape_match_recolor
            except Exception:
                pass

    # Strategy 2: Containment / adjacency / row-col alignment filter or recolor relative to largest object
    for rel_mode in ("inside_largest_keep", "inside_largest_delete", "touch_largest_recolor", "aligned_with_largest_keep"):
        def _rel_op(g: Grid, _rm=rel_mode) -> Grid:
            bg = _bg_of(g)
            cs = _comps(g, same_color=True)
            if len(cs) < 2:
                return g
            largest = max(cs, key=lambda o: o["area"])
            lr0, lc0, lr1, lc1 = largest["bbox"]
            l_pts = {(pr, pc) for pr, pc, _ in largest["pts"]}
            out = [list(row) for row in g]

            def _inside(o: dict[str, Any]) -> bool:
                r0, c0, r1, c1 = o["bbox"]
                return r0 >= lr0 and r1 <= lr1 and c0 >= lc0 and c1 <= lc1

            def _touches(o: dict[str, Any]) -> bool:
                for pr, pc, _ in o["pts"]:
                    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        if (pr + dr, pc + dc) in l_pts:
                            return True
                return False

            def _aligned(o: dict[str, Any]) -> bool:
                r0, c0, r1, c1 = o["bbox"]
                return not (r1 < lr0 or r0 > lr1) or not (c1 < lc0 or c0 > lc1)

            for o in cs:
                if o is largest:
                    continue
                if _rm == "inside_largest_keep" and not _inside(o):
                    for pr, pc, _ in o["pts"]:
                        out[pr][pc] = bg
                elif _rm == "inside_largest_delete" and _inside(o):
                    for pr, pc, _ in o["pts"]:
                        out[pr][pc] = bg
                elif _rm == "touch_largest_recolor" and _touches(o):
                    for pr, pc, _ in o["pts"]:
                        out[pr][pc] = largest["color"]
                elif _rm == "aligned_with_largest_keep" and not _aligned(o):
                    for pr, pc, _ in o["pts"]:
                        out[pr][pc] = bg
            return tuple(tuple(row) for row in out)

        try:
            if all(_rel_op(x) == y for x, y in train_pairs):
                return _rel_op
        except Exception:
            pass
    return None


def induce_flood_fill_enclosed(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Fill 4-connected background cavities strictly enclosed from the grid border."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None
    from collections import Counter as _Ctr, deque as _dq

    def _bg_of(g: Grid) -> int:
        flat = [c for row in g for c in row]
        return _Ctr(flat).most_common(1)[0][0] if flat else 0

    def _enclosed_cells(g: Grid, bg: int) -> tuple[list[tuple[int, int]], int | None]:
        h, w = len(g), len(g[0]) if g else 0
        reach = [[False] * w for _ in range(h)]
        q = _dq()
        for r in range(h):
            for c in (0, w - 1):
                if g[r][c] == bg and not reach[r][c]:
                    reach[r][c] = True
                    q.append((r, c))
        for c in range(w):
            for r in (0, h - 1):
                if g[r][c] == bg and not reach[r][c]:
                    reach[r][c] = True
                    q.append((r, c))
        while q:
            cr, cc = q.popleft()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < h and 0 <= nc < w and not reach[nr][nc] and g[nr][nc] == bg:
                    reach[nr][nc] = True
                    q.append((nr, nc))
        enc = [(r, c) for r in range(h) for c in range(w) if g[r][c] == bg and not reach[r][c]]
        bcols: list[int] = []
        for er, ec in enc:
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = er + dr, ec + dc
                if 0 <= nr < h and 0 <= nc < w and g[nr][nc] != bg:
                    bcols.append(g[nr][nc])
        dom_border = _Ctr(bcols).most_common(1)[0][0] if bcols else None
        return enc, dom_border

    const_fills: set[int] = set()
    for x, y in train_pairs:
        bg = _bg_of(x)
        enc, _ = _enclosed_cells(x, bg)
        if not enc:
            return None
        fcols = {y[r][c] for r, c in enc}
        if len(fcols) != 1:
            return None
        const_fills.update(fcols)

    candidates: list[Callable[[Grid], Grid]] = []
    if len(const_fills) == 1:
        fc = next(iter(const_fills))
        def _fill_const(g: Grid, _fc=fc) -> Grid:
            bg = _bg_of(g)
            enc, _ = _enclosed_cells(g, bg)
            out = [list(row) for row in g]
            for r, c in enc:
                out[r][c] = _fc
            return tuple(tuple(row) for row in out)
        candidates.append(_fill_const)

    def _fill_border(g: Grid) -> Grid:
        bg = _bg_of(g)
        enc, dom = _enclosed_cells(g, bg)
        if dom is None:
            return g
        out = [list(row) for row in g]
        for r, c in enc:
            out[r][c] = dom
        return tuple(tuple(row) for row in out)
    candidates.append(_fill_border)

    for _fn in candidates:
        if all(_fn(x) == y for x, y in train_pairs):
            return _fn
    return None


def induce_raycast_projection(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Project colored marker cells along learned cardinal directions until barrier or border."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None
    from collections import Counter as _Ctr

    def _bg_of(g: Grid) -> int:
        flat = [c for row in g for c in row]
        return _Ctr(flat).most_common(1)[0][0] if flat else 0

    dirs = ((-1, 0), (1, 0), (0, -1), (0, 1))
    for dr, dc in dirs:
        for use_marker_color in (True, False):
            ray_col_fixed: int | None = None
            if not use_marker_color:
                new_cols: set[int] = set()
                for x, y in train_pairs:
                    for r, row in enumerate(x):
                        for c, v in enumerate(row):
                            if v != y[r][c]:
                                new_cols.add(y[r][c])
                if len(new_cols) != 1:
                    continue
                ray_col_fixed = next(iter(new_cols))
            for marker_mode in ("minor_color", "all_nonbg"):
                def _ray_fn(g: Grid, _dr=dr, _dc=dc, _um=use_marker_color, _rf=ray_col_fixed, _mm=marker_mode) -> Grid:
                    h, w = len(g), len(g[0]) if g else 0
                    bg = _bg_of(g)
                    cnt = _Ctr(c for row in g for c in row if c != bg)
                    if not cnt:
                        return g
                    minor = min(cnt, key=lambda k: cnt[k])
                    out = [list(row) for row in g]
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if v == bg:
                                continue
                            if _mm == "minor_color" and v != minor:
                                continue
                            rc = v if _um else (_rf if _rf is not None else v)
                            nr, nc = r + _dr, c + _dc
                            while 0 <= nr < h and 0 <= nc < w and g[nr][nc] == bg:
                                out[nr][nc] = rc
                                nr += _dr
                                nc += _dc
                    return tuple(tuple(row) for row in out)
                if all(_ray_fn(x) == y for x, y in train_pairs):
                    return _ray_fn
    return None


def induce_divider_split_combine(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Detect uniform divider line splitting grid into >=2 identical panels and induce
    boolean overlay (`OR`, `AND`, `XOR`, `NOR`, `OVER_A`, `OVER_B`) + output color."""
    if not train_pairs:
        return None
    flat_panels: list[tuple[list[Grid], Grid]] = []
    for x, y in train_pairs:
        _, pmat = detect_divider_panels(x)
        panels = [p for row in pmat for p in row]
        if len(panels) < 2 or grid_dims(panels[0]) != grid_dims(y):
            return None
        flat_panels.append((panels, y))

    modes = ("or", "and", "xor", "nor", "over_a", "over_b")
    bg_y_est = bg_color_of(train_pairs[0][1])
    bg_cands = [0] if bg_y_est == 0 else [0, bg_y_est]
    for bg in bg_cands:
        for mode in modes:
            # Infer consistent output color for active boolean pixels (`and`/`or`/`xor`/`nor`)
            out_cols: set[int] = set()
            valid = True
            if mode in ("or", "and", "xor", "nor"):
                for panels, y in flat_panels:
                    p0, p1 = panels[0], panels[1]
                    bg0, bg1 = bg_color_of(p0), bg_color_of(p1)
                    for r in range(len(y)):
                        for c in range(len(y[0])):
                            a_on = p0[r][c] != bg0
                            b_on = p1[r][c] != bg1
                            hit = (
                                (a_on or b_on) if mode == "or"
                                else (a_on and b_on) if mode == "and"
                                else (a_on != b_on) if mode == "xor"
                                else (not a_on and not b_on)
                            )
                            if hit:
                                out_cols.add(y[r][c])
                                if y[r][c] == bg:
                                    valid = False
                                    break
                            elif y[r][c] != bg:
                                valid = False
                                break
                        if not valid:
                            break
                    if not valid:
                        break
                if not valid or len(out_cols) != 1:
                    continue
                fg = next(iter(out_cols))
            else:
                fg = 0

            bg0_train = [bg_color_of(ps[0]) for ps, _ in flat_panels]
            bg1_train = [bg_color_of(ps[1]) for ps, _ in flat_panels]
            fixed_bg0 = bg0_train[0] if len(set(bg0_train)) == 1 else None
            fixed_bg1 = bg1_train[0] if len(set(bg1_train)) == 1 else None

            def _apply_div(
                g: Grid, _mode=mode, _fg=fg, _bg=bg, _fbg0=fixed_bg0, _fbg1=fixed_bg1
            ) -> Grid:
                _, pmat = detect_divider_panels(g)
                panels = [p for row in pmat for p in row]
                if len(panels) < 2:
                    return g
                p0, p1 = panels[0], panels[1]
                bg0 = _fbg0 if _fbg0 is not None else bg_color_of(p0)
                bg1 = _fbg1 if _fbg1 is not None else bg_color_of(p1)
                ph, pw = len(p0), len(p0[0])
                out: list[tuple[int, ...]] = []
                for r in range(ph):
                    row_vals: list[int] = []
                    for c in range(pw):
                        v0, v1 = p0[r][c], p1[r][c]
                        a_on, b_on = v0 != bg0, v1 != bg1
                        if _mode == "over_a":
                            row_vals.append(v0 if a_on else (v1 if b_on else _bg))
                        elif _mode == "over_b":
                            row_vals.append(v1 if b_on else (v0 if a_on else _bg))
                        else:
                            hit = (
                                (a_on or b_on) if _mode == "or"
                                else (a_on and b_on) if _mode == "and"
                                else (a_on != b_on) if _mode == "xor"
                                else (not a_on and not b_on)
                            )
                            row_vals.append(_fg if hit else _bg)
                    out.append(tuple(row_vals))
                return tuple(out)

            if all(_apply_div(x) == y for x, y in train_pairs):
                return _apply_div
    return None


def induce_symmetry_repair_with_mask(train_pairs: Sequence[tuple[Grid, Grid]]) -> Callable[[Grid], Grid] | None:
    """Inpaint a masked occlusion patch in a symmetric grid via H / V / 180 reflection."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None
    mask_cands: set[int] = set()
    for x, y in train_pairs:
        changed = {x[r][c] for r in range(len(x)) for c in range(len(x[0])) if x[r][c] != y[r][c]}
        if len(changed) != 1:
            return None
        mask_cands.update(changed)
    if len(mask_cands) != 1:
        return None
    mc = next(iter(mask_cands))
    for mode in ("h", "v", "rot180"):
        def _sym_fill(g: Grid, _mc=mc, _m=mode) -> Grid:
            h, w = len(g), len(g[0]) if g else 0
            out = [list(row) for row in g]
            for r in range(h):
                for c in range(w):
                    if out[r][c] == _mc:
                        if _m == "h":
                            mr, mc2 = r, w - 1 - c
                        elif _m == "v":
                            mr, mc2 = h - 1 - r, c
                        else:
                            mr, mc2 = h - 1 - r, w - 1 - c
                        if g[mr][mc2] != _mc:
                            out[r][c] = g[mr][mc2]
            return tuple(tuple(row) for row in out)
        if all(_sym_fill(x) == y for x, y in train_pairs):
            return _sym_fill
    return None


def _induce_madil_part_composition(
    train_pairs: Sequence[tuple[Grid, Grid]],
    ops: Mapping[str, Callable[[Grid], Grid]],
) -> tuple[str, Callable[[Grid], Grid]] | None:
    """MADIL (arXiv:2505.01081) invertible part-decomposition & per-object transform induction."""
    if not train_pairs:
        return None
    from collections import Counter as _Ctr, deque as _dq

    def _bg_of(g: Grid) -> int:
        flat = [c for row in g for c in row]
        return _Ctr(flat).most_common(1)[0][0] if flat else 0

    def _extract_comps(g: Grid) -> list[dict[str, Any]]:
        h, w = len(g), len(g[0]) if g else 0
        bg = _bg_of(g)
        vis = [[False] * w for _ in range(h)]
        comps: list[dict[str, Any]] = []
        for r in range(h):
            for c in range(w):
                if g[r][c] == bg or vis[r][c]:
                    continue
                q = _dq([(r, c)])
                vis[r][c] = True
                pts: list[tuple[int, int, int]] = []
                r0 = r1 = r
                c0 = c1 = c
                cols: set[int] = set()
                while q:
                    cr, cc = q.popleft()
                    v = g[cr][cc]
                    pts.append((cr, cc, v))
                    cols.add(v)
                    r0, r1 = min(r0, cr), max(r1, cr)
                    c0, c1 = min(c0, cc), max(c1, cc)
                    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] != bg:
                            vis[nr][nc] = True
                            q.append((nr, nc))
                sub = [[bg] * (c1 - c0 + 1) for _ in range(r1 - r0 + 1)]
                for pr, pc, pv in pts:
                    sub[pr - r0][pc - c0] = pv
                comps.append({
                    "r0": r0, "c0": c0, "r1": r1, "c1": c1,
                    "area": len(pts), "colors": len(cols),
                    "sub": tuple(tuple(row) for row in sub),
                    "bg": bg,
                })
        return comps

    selectors: list[tuple[str, Callable[[list[dict[str, Any]]], dict[str, Any] | None]]] = [
        ("largest_obj", lambda cs: max(cs, key=lambda o: o["area"]) if cs else None),
        ("smallest_obj", lambda cs: min(cs, key=lambda o: o["area"]) if cs else None),
        ("multicolor_obj", lambda cs: next((o for o in cs if o["colors"] > 1), None)),
        ("unique_color_obj", lambda cs: next((o for o in cs if sum(1 for x in cs if x["sub"][0][0] == o["sub"][0][0]) == 1), None)),
    ]
    d4_list = ("id", "rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose")
    for sel_name, sel_fn in selectors:
        for d_name in d4_list:
            d_fn = ops.get(d_name)
            if d_fn is None:
                continue
            def _cand(g: Grid, _sf=sel_fn, _df=d_fn) -> Grid:
                cs = _extract_comps(g)
                obj = _sf(cs)
                if obj is None:
                    return g
                return _df(obj["sub"])
            try:
                if all(_cand(x) == y for x, y in train_pairs):
                    return (f"MADIL[{sel_name} >> {d_name}]", _cand)
            except Exception:
                continue

    def _fill_sub_cavity(sub: Grid, bg: int) -> Grid:
        sh, sw = len(sub), len(sub[0]) if sub else 0
        if sh < 3 or sw < 3:
            return sub
        cols = [sub[r][c] for r in range(sh) for c in range(sw) if sub[r][c] != bg]
        if not cols:
            return sub
        fill_c = _Ctr(cols).most_common(1)[0][0]
        ext = [[False] * sw for _ in range(sh)]
        q = _dq()
        for r in range(sh):
            for c in (0, sw - 1):
                if sub[r][c] == bg and not ext[r][c]:
                    ext[r][c] = True
                    q.append((r, c))
        for c in range(sw):
            for r in (0, sh - 1):
                if sub[r][c] == bg and not ext[r][c]:
                    ext[r][c] = True
                    q.append((r, c))
        while q:
            cr, cc = q.popleft()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < sh and 0 <= nc < sw and not ext[nr][nc] and sub[nr][nc] == bg:
                    ext[nr][nc] = True
                    q.append((nr, nc))
        return tuple(
            tuple(fill_c if (sub[r][c] == bg and not ext[r][c]) else sub[r][c] for c in range(sw))
            for r in range(sh)
        )

    part_ops: list[tuple[str, Callable[[Grid, int], Grid]]] = [
        ("fill_cavity", lambda s, bg: _fill_sub_cavity(s, bg)),
        ("fill_bbox", lambda s, bg: tuple(tuple(next((c for row in s for c in row if c != bg), bg) for _ in row) for row in s)),
        ("rot90_local", lambda s, _bg: ops["rot90"](s) if len(s) == len(s[0]) else s),
        ("rot180_local", lambda s, _bg: ops["rot180"](s)),
        ("flip_h_local", lambda s, _bg: ops["flip_h"](s)),
        ("flip_v_local", lambda s, _bg: ops["flip_v"](s)),
    ]
    for p_name, p_fn in part_ops:
        def _part_tx(g: Grid, _pf=p_fn) -> Grid:
            bg = _bg_of(g)
            out = [list(row) for row in g]
            for obj in _extract_comps(g):
                tx = _pf(obj["sub"], bg)
                if len(tx) == len(obj["sub"]) and len(tx[0]) == len(obj["sub"][0]):
                    for dr, row in enumerate(tx):
                        for dc, v in enumerate(row):
                            out[obj["r0"] + dr][obj["c0"] + dc] = v
            return tuple(tuple(row) for row in out)
        try:
            if all(_part_tx(x) == y for x, y in train_pairs):
                return (f"MADIL_PART[{p_name}]", _part_tx)
        except Exception:
            continue

    # Object-filter masks (keep/delete largest, smallest, multicolor, or cavity-bearing objects)
    def _has_cavity(sub: Grid, bg: int) -> bool:
        return _fill_sub_cavity(sub, bg) != sub

    pred_filters: list[tuple[str, Callable[[dict[str, Any], list[dict[str, Any]]], bool]]] = [
        ("keep_largest", lambda o, cs: o["area"] == max(x["area"] for x in cs)),
        ("keep_smallest", lambda o, cs: o["area"] == min(x["area"] for x in cs)),
        ("delete_smallest", lambda o, cs: o["area"] != min(x["area"] for x in cs)),
        ("keep_multicolor", lambda o, _cs: o["colors"] > 1),
        ("keep_with_cavity", lambda o, _cs: _has_cavity(o["sub"], o["bg"])),
        ("delete_with_cavity", lambda o, _cs: not _has_cavity(o["sub"], o["bg"])),
    ]
    for f_name, f_pred in pred_filters:
        def _filter_tx(g: Grid, _fp=f_pred) -> Grid:
            bg = _bg_of(g)
            cs = _extract_comps(g)
            out = [[bg] * len(g[0]) for _ in range(len(g))]
            for obj in cs:
                if _fp(obj, cs):
                    for dr, row in enumerate(obj["sub"]):
                        for dc, v in enumerate(row):
                            if v != bg:
                                out[obj["r0"] + dr][obj["c0"] + dc] = v
            return tuple(tuple(row) for row in out)
        try:
            if all(_filter_tx(x) == y for x, y in train_pairs):
                return (f"MADIL_FILTER[{f_name}]", _filter_tx)
        except Exception:
            continue
        # 2-step sequential composition: object filter >> global operator (crop_nonbg / D4 / ray_connect)
        for post_nm in ("crop_nonbg", "rot90", "rot180", "rot270", "flip_h", "flip_v", "ray_connect", "fill_holes"):
            post_fn = ops.get(post_nm)
            if post_fn is None:
                continue
            def _seq_tx(g: Grid, _ft=_filter_tx, _pf=post_fn) -> Grid:
                return _pf(_ft(g))
            try:
                if all(_seq_tx(x) == y for x, y in train_pairs):
                    return (f"MADIL_FILTER[{f_name}] >> {post_nm}", _seq_tx)
            except Exception:
                continue
    return None


def adjudicate_hypotheses(
    candidates: Sequence[tuple[str, int, Callable[[Grid], Grid]]],
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> tuple[str, Callable[[Grid], Grid]] | None:
    """Dual-Hypothesis Adjudicator: among candidate programs `(name, mdl_cost, fn)` that fit
    all training pairs, select the lowest-MDL, highest-invariance program deterministically."""
    valid: list[tuple[int, int, int, str, Callable[[Grid], Grid]]] = []
    for idx, (name, mdl_cost, fn) in enumerate(candidates):
        try:
            if all(fn(x) == y for x, y in train_pairs):
                # Prefer lower MDL cost, then more general lifted predicates (fewer literal constants)
                n_digits = sum(1 for ch in name if ch.isdigit())
                valid.append((int(mdl_cost), n_digits, idx, name, fn))  # type: ignore[arg-type]
        except Exception:
            continue
    if not valid:
        return None
    valid.sort(key=lambda item: (item[0], item[1], item[2]))
    _, _, _, best_name, best_fn = valid[0]
    return (best_name, best_fn)


def induce_lifted_mil_relational(
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> Callable[[Grid], Grid] | None:
    """Online Meta-Interpretive Learning (MIL) + Predicate Invention over Gestalt objects,
    coupled with Dual-Hypothesis Adjudication (minimum MDL + invariant predicate preference)."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None
    if all(x == y for x, y in train_pairs):
        return None

    def _pred_specs() -> list[tuple[str, int, Callable[[GridObject, list[GridObject], int, int], bool]]]:
        return [
            ("largest", 1, lambda o, objs, h, w: o.area == max(a.area for a in objs)),
            ("smallest", 1, lambda o, objs, h, w: o.area == min(a.area for a in objs)),
            ("unique_color", 2, lambda o, objs, h, w: sum(1 for a in objs if a.color == o.color) == 1),
            ("touches_border", 1, lambda o, objs, h, w: o.bbox[0] == 0 or o.bbox[1] == 0 or o.bbox[2] == h - 1 or o.bbox[3] == w - 1),
            ("interior", 1, lambda o, objs, h, w: o.bbox[0] > 0 and o.bbox[1] > 0 and o.bbox[2] < h - 1 and o.bbox[3] < w - 1),
            ("square_bbox", 2, lambda o, objs, h, w: (o.bbox[2] - o.bbox[0]) == (o.bbox[3] - o.bbox[1])),
            ("has_cavity", 2, lambda o, objs, h, w: o.n_holes > 0),
        ]

    # Collect candidate output colors appearing in outputs but invariant across pairs
    out_colors: set[int] = set()
    for _, y in train_pairs:
        for row in y:
            for v in row:
                if v != 0:
                    out_colors.add(v)

    hypotheses: list[tuple[str, int, Callable[[Grid], Grid]]] = []
    for p_name, p_mdl, p_fn in _pred_specs():
        # 1. Delete matching objects
        def _del_fn(g: Grid, _pf=p_fn) -> Grid:
            h, w = grid_dims(g)
            objs = extract_objects(g, bg=0)
            out = [list(r) for r in g]
            for o in objs:
                if _pf(o, objs, h, w):
                    for r, c in o.cells:
                        out[r][c] = 0
            return tuple(tuple(r) for r in out)
        hypotheses.append((f"MIL_DEL({p_name})", p_mdl + 1, _del_fn))

        # 2. Keep ONLY matching objects
        def _keep_fn(g: Grid, _pf=p_fn) -> Grid:
            h, w = grid_dims(g)
            objs = extract_objects(g, bg=0)
            out = [[0] * w for _ in range(h)]
            for o in objs:
                if _pf(o, objs, h, w):
                    for r, c in o.cells:
                        out[r][c] = o.color
            return tuple(tuple(r) for r in out)
        hypotheses.append((f"MIL_KEEP({p_name})", p_mdl + 1, _keep_fn))

        # 3. Recolor matching objects to `c_new`
        for c_new in sorted(out_colors):
            def _recol_fn(g: Grid, _pf=p_fn, _cn=c_new) -> Grid:
                h, w = grid_dims(g)
                objs = extract_objects(g, bg=0)
                out = [list(r) for r in g]
                for o in objs:
                    if _pf(o, objs, h, w):
                        for r, c in o.cells:
                            out[r][c] = _cn
                return tuple(tuple(r) for r in out)
            hypotheses.append((f"MIL_RECOLOR({p_name}->{c_new})", p_mdl + 2, _recol_fn))

    adj = adjudicate_hypotheses(hypotheses, train_pairs)
    return adj[1] if adj is not None else None


def op_keep_largest_obj(g: Grid) -> Grid:
    h, w = grid_dims(g)
    bg = bg_color_of(g)
    objs = extract_objects(g, bg=bg, conn8=True, same_color=False)
    if not objs:
        return g
    best = max(objs, key=lambda o: (o.area, -o.bbox[0], -o.bbox[1]))
    out = [[bg] * w for _ in range(h)]
    for r, c in best.cells:
        out[r][c] = g[r][c]
    return tuple(tuple(r) for r in out)


def op_keep_smallest_obj(g: Grid) -> Grid:
    h, w = grid_dims(g)
    bg = bg_color_of(g)
    objs = extract_objects(g, bg=bg, conn8=True, same_color=False)
    if not objs:
        return g
    best = min(objs, key=lambda o: (o.area, o.bbox[0], o.bbox[1]))
    out = [[bg] * w for _ in range(h)]
    for r, c in best.cells:
        out[r][c] = g[r][c]
    return tuple(tuple(r) for r in out)


def op_recolor_by_area_rank(g: Grid) -> Grid:
    h, w = grid_dims(g)
    bg = bg_color_of(g)
    objs = sorted(extract_objects(g, bg=bg, conn8=False, same_color=True), key=lambda o: (o.area, o.bbox[0], o.bbox[1]))
    if not objs:
        return g
    out = [list(row) for row in g]
    for rank, o in enumerate(objs, start=1):
        col = min(9, rank)
        for r, c in o.cells:
            out[r][c] = col
    return tuple(tuple(r) for r in out)


def op_recolor_by_hole_count(g: Grid) -> Grid:
    bg = bg_color_of(g)
    objs = extract_objects(g, bg=bg, conn8=False, same_color=True)
    if not objs:
        return g
    out = [list(row) for row in g]
    for o in objs:
        col = min(9, int(o.holes) + 1)
        for r, c in o.cells:
            out[r][c] = col
    return tuple(tuple(r) for r in out)


def op_recolor_by_enclosing_container(g: Grid) -> Grid:
    """Recolor interior objects to match their enclosing container object's color."""
    bg = bg_color_of(g)
    objs = extract_objects(g, bg=bg, conn8=False, same_color=True)
    if len(objs) < 2:
        return g
    out = [list(row) for row in g]
    changed = False
    for inner in objs:
        ir0, ic0, ir1, ic1 = inner.bbox
        for outer in objs:
            if outer is inner or outer.area <= inner.area:
                continue
            or0, oc0, or1, oc1 = outer.bbox
            if or0 <= ir0 and oc0 <= ic0 and or1 >= ir1 and oc1 >= ic1 and (or0 < ir0 or oc0 < ic0 or or1 > ir1 or oc1 > ic1):
                for r, c in inner.cells:
                    out[r][c] = int(outer.color)
                changed = True
                break
    return tuple(tuple(r) for r in out) if changed else g


def op_gravity_toward_largest_anchor(g: Grid) -> Grid:
    """Translate secondary objects orthogonally toward the largest anchor object until contact."""
    bg = bg_color_of(g)
    objs = extract_objects(g, bg=bg, conn8=False, same_color=True)
    if len(objs) < 2:
        return g
    anchor = max(objs, key=lambda o: (o.area, -o.bbox[0], -o.bbox[1]))
    h, w = grid_dims(g)
    out = [[bg for _ in range(w)] for _ in range(h)]
    occupied = set(anchor.cells)
    for r, c in anchor.cells:
        out[r][c] = g[r][c]
    ar, ac = anchor.centroid
    for o in objs:
        if o is anchor:
            continue
        cr, cc = o.centroid
        dr = 1 if ar > cr else (-1 if ar < cr else 0)
        dc = 1 if ac > cc else (-1 if ac < cc else 0)
        if abs(ar - cr) >= abs(ac - cc):
            step = (dr, 0) if dr != 0 else (0, dc)
        else:
            step = (0, dc) if dc != 0 else (dr, 0)
        sr, sc = 0, 0
        while step != (0, 0):
            nxt = {(r + sr + step[0], c + sc + step[1]) for r, c in o.cells}
            if all(0 <= r < h and 0 <= c < w and (r, c) not in occupied for r, c in nxt):
                sr += step[0]
                sc += step[1]
            else:
                break
        for r, c in o.cells:
            out[r + sr][c + sc] = g[r][c]
            occupied.add((r + sr, c + sc))
    return tuple(tuple(r) for r in out)


def induce_periodic_band_or_frame(train_pairs: Sequence[tuple[Grid, Grid]]) -> Optional[tuple[str, Callable[[Grid], Grid]]]:
    """Induce nested concentric frames, 2D periodic bands, or dihedral checkerboard tilings (`ARC-AGI-2` 40% motif)."""
    if not train_pairs:
        return None
    # 1. Dihedral/periodic tiling when output dimensions are integer multiples of input dimensions
    if all(
        grid_dims(x)[0] > 0 and grid_dims(x)[1] > 0
        and grid_dims(y)[0] >= grid_dims(x)[0] and grid_dims(y)[1] >= grid_dims(x)[1]
        and grid_dims(y)[0] % grid_dims(x)[0] == 0 and grid_dims(y)[1] % grid_dims(x)[1] == 0
        and (grid_dims(y) != grid_dims(x))
        for x, y in train_pairs
    ):
        ratios = {(grid_dims(y)[0] // grid_dims(x)[0], grid_dims(y)[1] // grid_dims(x)[1]) for x, y in train_pairs}
        if len(ratios) == 1:
            kr, kc = next(iter(ratios))
            for flip_r_alt in (False, True):
                for flip_c_alt in (False, True):
                    def _make_tile(fr: bool, fc: bool, r_m: int, c_m: int) -> Callable[[Grid], Grid]:
                        def _fn(g: Grid) -> Grid:
                            ih, iw = grid_dims(g)
                            oh, ow = ih * r_m, iw * c_m
                            out = []
                            for r in range(oh):
                                br, sr = r // ih, r % ih
                                if fr and (br % 2 == 1):
                                    sr = ih - 1 - sr
                                row = []
                                for c in range(ow):
                                    bc, sc = c // iw, c % iw
                                    if fc and (bc % 2 == 1):
                                        sc = iw - 1 - sc
                                    row.append(g[sr][sc])
                                out.append(tuple(row))
                            return tuple(out)
                        return _fn
                    tfn = _make_tile(flip_r_alt, flip_c_alt, kr, kc)
                    if all(tfn(x) == y for x, y in train_pairs):
                        return (f"PERIODIC_TILE({kr}x{kc},fr={int(flip_r_alt)},fc={int(flip_c_alt)})", tfn)

    # 2. Concentric Chebyshev frames & modular coordinate bands on same-shape or fixed-palette grids
    if not all(grid_dims(x) == grid_dims(y) and min(grid_dims(x)) >= 3 for x, y in train_pairs):
        return None

    def _ordered_palette(g: Grid) -> list[int]:
        bg = bg_color_of(g)
        pal: list[int] = []
        for row in g:
            for v in row:
                if v != bg and v not in pal:
                    pal.append(v)
        return pal

    coord_laws: tuple[tuple[str, Callable[[int, int, int, int], int]], ...] = (
        ("ring_cheb", lambda r, c, h, w: min(r, h - 1 - r, c, w - 1 - c)),
        ("row_band", lambda r, c, h, w: r),
        ("col_band", lambda r, c, h, w: c),
        ("diag_sum", lambda r, c, h, w: r + c),
        ("diag_diff", lambda r, c, h, w: r - c),
    )
    for lname, lfn in coord_laws:
        for period in range(2, 9):
            # 2a. Input-derived cyclic palette (`palette[idx % period]`)
            pal_ok = True
            for rev_pal in (False, True):
                pal_ok = True
                for x, y in train_pairs:
                    pal = _ordered_palette(x)
                    if rev_pal:
                        pal = list(reversed(pal))
                    if len(pal) < period or not pal:
                        pal_ok = False
                        break
                    pal_p = pal[:period]
                    h, w = grid_dims(x)
                    if any(y[r][c] != pal_p[lfn(r, c, h, w) % period] for r in range(h) for c in range(w)):
                        pal_ok = False
                        break
                if pal_ok:
                    def _make_pal_fn(fn_idx: Callable[[int, int, int, int], int], p_val: int, rev: bool) -> Callable[[Grid], Grid]:
                        def _fn(g: Grid) -> Grid:
                            pal_g = _ordered_palette(g)
                            if rev:
                                pal_g = list(reversed(pal_g))
                            if not pal_g:
                                return g
                            pal_use = pal_g[:p_val]
                            h, w = grid_dims(g)
                            return tuple(
                                tuple(pal_use[fn_idx(r, c, h, w) % len(pal_use)] for c in range(w))
                                for r in range(h)
                            )
                        return _fn
                    return (f"BAND_PAL({lname},p={period},rev={int(rev_pal)})", _make_pal_fn(lfn, period, rev_pal))
            # 2b. Shared constant lookup table across >= 2 train pairs
            if len(train_pairs) >= 2:
                table: dict[int, int] = {}
                consistent = True
                for x, y in train_pairs:
                    h, w = grid_dims(x)
                    for r in range(h):
                        for c in range(w):
                            key = lfn(r, c, h, w) % period
                            tgt = y[r][c]
                            prev = table.get(key)
                            if prev is not None and prev != tgt:
                                consistent = False
                                break
                            table[key] = tgt
                        if not consistent:
                            break
                    if not consistent:
                        break
                if consistent and len(table) >= 2:
                    def _make_tab_fn(fn_idx: Callable[[int, int, int, int], int], p_val: int, tab: dict[int, int]) -> Callable[[Grid], Grid]:
                        def _fn(g: Grid) -> Grid:
                            h, w = grid_dims(g)
                            bg = bg_color_of(g)
                            return tuple(
                                tuple(tab.get(fn_idx(r, c, h, w) % p_val, bg) for c in range(w))
                                for r in range(h)
                            )
                        return _fn
                    return (f"BAND_TAB({lname},p={period})", _make_tab_fn(lfn, period, dict(table)))
    return None


def induce_subgrid_periodic_repair_and_pulse(
    train_pairs: Sequence[tuple[Grid, Grid]],
) -> Optional[tuple[str, Callable[[Grid], Grid]]]:
    """Universal 0-weight inducers for:
      1. Arbitrary uniform divider-line panel decomposition & Boolean/overlay/selection algebra
      2. Subgrid / framed-box 2D periodic modal self-repair (`ARC-AGI-2` periodic boxes)
      3. Same-row/same-col periodic dot-spacing extrapolation & divider-run pulse projection
    """
    if not train_pairs:
        return None

    # --- 1. Arbitrary Uniform Divider-Line Panel Algebra (`smaller_out` or congruent panel output) ---
    def _split_panels_by_dividers(g: Grid) -> list[Grid]:
        h, w = grid_dims(g)
        r_splits = {r for r in range(h) if len(set(g[r])) == 1}
        c_splits = {c for c in range(w) if len({g[r][c] for r in range(h)}) == 1}
        def _segs(n: int, sp: set[int]) -> list[tuple[int, int]]:
            res: list[tuple[int, int]] = []
            cur_s: int | None = None
            for i in range(n):
                if i in sp:
                    if cur_s is not None:
                        res.append((cur_s, i))
                        cur_s = None
                elif cur_s is None:
                    cur_s = i
            if cur_s is not None:
                res.append((cur_s, n))
            return res
        rs = _segs(h, r_splits)
        cs = _segs(w, c_splits)
        if len(rs) * len(cs) < 2:
            return []
        panels: list[Grid] = []
        for r0, r1 in rs:
            for c0, c1 in cs:
                panels.append(tuple(tuple(g[r][c] for c in range(c0, c1)) for r in range(r0, r1)))
        return panels

    y0_dims = grid_dims(train_pairs[0][1])
    if all(grid_dims(y) == grid_dims(train_pairs[0][1]) or True for _, y in train_pairs):
        panels0 = _split_panels_by_dividers(train_pairs[0][0])
        congruent0 = [p for p in panels0 if grid_dims(p) == y0_dims]
        if len(congruent0) >= 2 and all(
            len([p for p in _split_panels_by_dividers(x) if grid_dims(p) == grid_dims(y)]) >= 2
            for x, y in train_pairs
        ):
            def _combine_panels(mode: str) -> Callable[[Grid], Grid]:
                def _fn(g: Grid) -> Grid:
                    bg = bg_color_of(g)
                    ps = _split_panels_by_dividers(g)
                    if not ps:
                        return g
                    # Keep congruent majority-dimension panels
                    dim_cnt = Counter(grid_dims(p) for p in ps)
                    target_d = dim_cnt.most_common(1)[0][0]
                    cps = [p for p in ps if grid_dims(p) == target_d]
                    if len(cps) < 2:
                        return ps[0]
                    ph, pw = target_d
                    if mode == "SELECT_MOST_DENSE":
                        return max(cps, key=lambda p: sum(v != bg for row in p for v in row))
                    if mode == "SELECT_LEAST_DENSE":
                        return min(cps, key=lambda p: sum(v != bg for row in p for v in row))
                    if mode == "UNIQUE_PANEL":
                        cnt_p = Counter(cps)
                        uniq = [p for p in cps if cnt_p[p] == 1]
                        return uniq[0] if uniq else cps[0]
                    out = [[bg] * pw for _ in range(ph)]
                    for r in range(ph):
                        for c in range(pw):
                            vals = [p[r][c] for p in cps]
                            nz = [v for v in vals if v != bg]
                            if mode == "AND":
                                out[r][c] = nz[0] if len(nz) == len(cps) else bg
                            elif mode == "OR":
                                out[r][c] = nz[0] if nz else bg
                            elif mode == "XOR":
                                out[r][c] = nz[0] if len(nz) % 2 == 1 else bg
                            elif mode == "NOR":
                                out[r][c] = 1 if not nz else bg
                            elif mode == "OVERLAY":
                                out[r][c] = nz[-1] if nz else bg
                            elif mode == "OVERLAY_REV":
                                out[r][c] = nz[0] if nz else bg
                            elif mode == "MAJORITY":
                                out[r][c] = Counter(vals).most_common(1)[0][0]
                            elif mode == "DIFF_AB":
                                out[r][c] = cps[0][r][c] if cps[0][r][c] != bg and cps[1][r][c] == bg else bg
                            elif mode == "DIFF_BA":
                                out[r][c] = cps[1][r][c] if cps[1][r][c] != bg and cps[0][r][c] == bg else bg
                    return tuple(tuple(row) for row in out)
                return _fn

            for pmode in (
                "AND", "OR", "XOR", "NOR", "OVERLAY", "OVERLAY_REV",
                "MAJORITY", "DIFF_AB", "DIFF_BA", "UNIQUE_PANEL",
                "SELECT_MOST_DENSE", "SELECT_LEAST_DENSE",
            ):
                pfn = _combine_panels(pmode)
                if all(pfn(x) == y for x, y in train_pairs):
                    return (f"DIV_PANEL({pmode})", pfn)
                cmap_p = induce_color_map([pfn(x) for x, _ in train_pairs], [y for _, y in train_pairs])
                if cmap_p is not None:
                    return (
                        f"DIV_PANEL({pmode})+cmap",
                        lambda g, _f=pfn, _cm=cmap_p: apply_color_map(_f(g), _cm),
                    )

    if not all(grid_dims(x) == grid_dims(y) and min(grid_dims(x)) >= 4 for x, y in train_pairs):
        return None

    # --- 2. Subgrid / Framed-Box / Divider-Panel 2D Periodic Modal Self-Repair ---
    def _peel_frame_box(g: Grid, min_r: int, max_r: int, min_c: int, max_c: int) -> tuple[int, int, int, int]:
        bg_p = bg_color_of(g)
        ir0, ir1, ic0, ic1 = min_r, max_r + 1, min_c, max_c + 1
        while ir1 - ir0 >= 3 and ic1 - ic0 >= 3:
            border_vals = (
                set(g[ir0][ic0:ic1])
                | set(g[ir1 - 1][ic0:ic1])
                | {g[rr][ic0] for rr in range(ir0, ir1)}
                | {g[rr][ic1 - 1] for rr in range(ir0, ir1)}
            )
            if len(border_vals) == 1 and next(iter(border_vals)) != bg_p:
                ir0 += 1; ir1 -= 1; ic0 += 1; ic1 -= 1
            else:
                break
        if ir1 - ir0 == 1 and ic1 - ic0 >= 4:
            fc_row = g[ir0 - 1][ic0] if ir0 > 0 else (g[ir0 + 1][ic0] if ir0 + 1 < len(g) else None)
            while ic1 - ic0 >= 4 and fc_row is not None and fc_row != bg_p and g[ir0][ic0] == fc_row and g[ir0][ic1 - 1] == fc_row:
                ic0 += 1; ic1 -= 1
        return (ir0, ir1, ic0, ic1)

    def _repair_framed_boxes(g: Grid) -> Grid:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        out = [list(row) for row in g]
        boxes: list[tuple[int, int, int, int]] = []
        # 2a. First check divider-row / divider-col partitioned subpanels
        r_divs = {r for r in range(h) if len(set(g[r])) == 1}
        c_divs = {c for c in range(w) if len({g[r][c] for r in range(h)}) == 1}
        def _segs_d(n: int, sp: set[int]) -> list[tuple[int, int]]:
            res_s: list[tuple[int, int]] = []
            cs0: int | None = None
            for i in range(n):
                if i in sp:
                    if cs0 is not None:
                        res_s.append((cs0, i))
                        cs0 = None
                elif cs0 is None:
                    cs0 = i
            if cs0 is not None:
                res_s.append((cs0, n))
            return res_s
        rs_d = _segs_d(h, r_divs)
        cs_d = _segs_d(w, c_divs)
        strip_groups: list[list[tuple[int, int, int, int]]] = []
        if len(rs_d) * len(cs_d) >= 1 and (len(r_divs) >= 2 or len(c_divs) >= 2):
            panel_grid: dict[tuple[int, int], tuple[int, int, int, int]] = {}
            for ri, (r0, r1) in enumerate(rs_d):
                for ci, (c0, c1) in enumerate(cs_d):
                    # Sub-split by local uniform divider rows/cols inside this strip (handles nested frame grids)
                    loc_r_divs = {r for r in range(r0, r1) if len(set(g[r][c0:c1])) == 1}
                    loc_c_divs = {c for c in range(c0, c1) if len({g[r][c] for r in range(r0, r1)}) == 1}
                    sub_rs = [seg for seg in _segs_d(r1, loc_r_divs | set(range(0, r0))) if seg[0] >= r0]
                    if not sub_rs:
                        sub_rs = [(r0, r1)]
                    for sri, (sr0, sr1) in enumerate(sub_rs):
                        frame_cs = {g[lr][c0] for lr in loc_r_divs}
                        sub_c_divs = (
                            {c for c in range(c0, c1) if len({g[r][c] for r in range(sr0, sr1)}) == 1 and g[sr0][c] in frame_cs}
                            if frame_cs
                            else set()
                        )
                        sub_cs = [seg for seg in _segs_d(c1, sub_c_divs | set(range(0, c0))) if seg[0] >= c0]
                        if not sub_cs:
                            sub_cs = [(c0, c1)]
                        for sci, (sc0, sc1) in enumerate(sub_cs):
                            ir0, ir1, ic0, ic1 = _peel_frame_box(g, sr0, sr1 - 1, sc0, sc1 - 1)
                            if ir1 - ir0 >= 1 and ic1 - ic0 >= 3:
                                box_t = (ir0, ir1, ic0, ic1)
                                boxes.append(box_t)
                                panel_grid[(ri * 100 + sri, ci * 100 + sci)] = box_t
            by_col_2a: dict[tuple[int, int], list[tuple[int, int, int, int]]] = defaultdict(list)
            by_row_2a: dict[tuple[int, int], list[tuple[int, int, int, int]]] = defaultdict(list)
            for b_t in boxes:
                by_col_2a[(b_t[2], b_t[3])].append(b_t)
                by_row_2a[(b_t[0], b_t[1])].append(b_t)
            for grp_c in by_col_2a.values():
                if len(grp_c) >= 2:
                    strip_groups.append(grp_c)
            for grp_r in by_row_2a.values():
                if len(grp_r) >= 2:
                    strip_groups.append(grp_r)
        # 2b. Connected non-bg rectangular blocks (with nested uniform frames)
        # Run whenever 2a did not already split cleanly into >= 2 boxes!
        if len(boxes) < 2:
            b_2b: list[tuple[int, int, int, int]] = []
            vis = [[False] * w for _ in range(h)]
            for r0 in range(h):
                for c0 in range(w):
                    if vis[r0][c0] or g[r0][c0] == bg:
                        continue
                    q = deque([(r0, c0)])
                    vis[r0][c0] = True
                    cells = []
                    min_r = max_r = r0
                    min_c = max_c = c0
                    while q:
                        cr, cc = q.popleft()
                        cells.append((cr, cc))
                        if cr < min_r: min_r = cr
                        if cr > max_r: max_r = cr
                        if cc < min_c: min_c = cc
                        if cc > max_c: max_c = cc
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nr, nc = cr + dr, cc + dc
                            if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] != bg:
                                vis[nr][nc] = True
                                q.append((nr, nc))
                    bh, bw = max_r - min_r + 1, max_c - min_c + 1
                    if bh >= 3 and bw >= 5:
                        outer_vals = (
                            set(g[min_r][min_c : max_c + 1])
                            | set(g[max_r][min_c : max_c + 1])
                            | {g[rr][min_c] for rr in range(min_r, max_r + 1)}
                            | {g[rr][max_c] for rr in range(min_r, max_r + 1)}
                        )
                        if len(outer_vals) == 1 or len(cells) >= bh * bw * 0.7:
                            ir0, ir1, ic0, ic1 = _peel_frame_box(g, min_r, max_r, min_c, max_c)
                            if ir1 - ir0 >= 1 and ic1 - ic0 >= 3:
                                b_2b.append((ir0, ir1, ic0, ic1))
            if len(b_2b) > len(boxes) or not boxes:
                boxes = b_2b
                strip_groups = []
        if not boxes and h >= 5 and w >= 5:
            boxes.append((1, h - 1, 1, w - 1))
        if not strip_groups and len(boxes) >= 2:
            by_col: dict[tuple[int, int], list[tuple[int, int, int, int]]] = defaultdict(list)
            by_row: dict[tuple[int, int], list[tuple[int, int, int, int]]] = defaultdict(list)
            for b_t in boxes:
                by_col[(b_t[2], b_t[3])].append(b_t)
                by_row[(b_t[0], b_t[1])].append(b_t)
            for grp_c in by_col.values():
                if len(grp_c) >= 2:
                    strip_groups.append(grp_c)
            for grp_r in by_row.values():
                if len(grp_r) >= 2:
                    strip_groups.append(grp_r)

        def _fit_periodic_region(coords: list[tuple[int, int]], *, max_pr: int, max_pc: int, rel_r0: int = 0, rel_c0: int = 0) -> tuple[int, int, float, dict[tuple[int, int], int], float] | None:
            n_tot = len(coords)
            if n_tot < 4:
                return None
            best_p: tuple[int, int, float, dict[tuple[int, int], int], float] | None = None
            for pr in range(1, max_pr + 1):
                for pc in range(1, max_pc + 1):
                    if pr == 1 and pc == 1:
                        continue
                    if pr * pc >= n_tot:
                        continue
                    buckets: dict[tuple[int, int], Counter[int]] = defaultdict(Counter)
                    for r, c in coords:
                        buckets[((r - rel_r0) % pr, (c - rel_c0) % pc)][g[r][c]] += 1
                    if min(sum(cnt.values()) for cnt in buckets.values()) < 2:
                        continue
                    mode_map = {k: cnt.most_common(1)[0][0] for k, cnt in buckets.items()}
                    agree = sum(1 for r, c in coords if g[r][c] == mode_map[((r - rel_r0) % pr, (c - rel_c0) % pc)])
                    frac = agree / float(n_tot)
                    mdl_sc = agree - 0.5 * (pr * pc)
                    if 0.72 <= frac < 1.0:
                        if best_p is None or (mdl_sc > best_p[2] + 1e-6) or (abs(mdl_sc - best_p[2]) < 1e-6 and pr * pc < best_p[0] * best_p[1]):
                            best_p = (pr, pc, mdl_sc, mode_map, frac)
            return best_p

        # Fit strip_groups first (higher statistical support across congruent panels) when >= 0.85,
        # then fit remaining individual boxes!
        repaired_boxes: set[tuple[int, int, int, int]] = set()
        for grp in strip_groups:
            coords_g = [(r, c) for (r0, r1, c0, c1) in grp for r in range(r0, r1) for c in range(c0, c1)]
            min_bw = min((c1 - c0) for _, _, c0, c1 in grp)
            min_bh = min((r1 - r0) for r0, r1, _, _ in grp)
            same_col_strip = len({(c0, c1) for _, _, c0, c1 in grp}) == 1
            bp_g = _fit_periodic_region(
                coords_g,
                max_pr=8 if same_col_strip else min(6, min_bh),
                max_pc=min(6, min_bw) if same_col_strip else 8,
                rel_r0=0,
                rel_c0=0,
            )
            if bp_g is not None and bp_g[4] >= 0.85:
                pr, pc, _, mode_map, _ = bp_g
                for b_box in grp:
                    repaired_boxes.add(b_box)
                for r, c in coords_g:
                    out[r][c] = mode_map[(r % pr, c % pc)]
        for b_box in boxes:
            if b_box in repaired_boxes:
                continue
            r0, r1, c0, c1 = b_box
            sh, sw = r1 - r0, c1 - c0
            coords = [(r, c) for r in range(r0, r1) for c in range(c0, c1)]
            bp = _fit_periodic_region(coords, max_pr=min(6, sh), max_pc=min(6, sw), rel_r0=r0, rel_c0=c0)
            if bp is not None and (len(coords) >= 24 or bp[4] >= 0.85):
                pr, pc, _, mode_map, _ = bp
                repaired_boxes.add(b_box)
                for r, c in coords:
                    out[r][c] = mode_map[((r - r0) % pr, (c - c0) % pc)]
        return tuple(tuple(row) for row in out)

    if all(_repair_framed_boxes(x) == y for x, y in train_pairs):
        return ("SUBGRID_PERIODIC_REPAIR", _repair_framed_boxes)

    # --- 3. Same-Row / Same-Col Per-Color Periodic Dot-Spacing & Divider-Run-Count Pulse ---
    def _periodic_dot_extrap(recolor_to_last: bool) -> Callable[[Grid], Grid]:
        def _fn(g: Grid) -> Grid:
            h, w = grid_dims(g)
            bg = bg_color_of(g)
            out = [list(row) for row in g]
            for r in range(h):
                pts = [(c, g[r][c]) for c in range(w) if g[r][c] != bg]
                if len(pts) >= 2:
                    cols = [c for c, _ in pts]
                    diffs = [cols[i + 1] - cols[i] for i in range(len(cols) - 1)]
                    step = min(diffs)
                    if step >= 1 and all((c - cols[0]) % step == 0 for c in cols):
                        if not recolor_to_last and all(v == pts[0][1] for _, v in pts):
                            for cc in range(cols[0] % step, w, step):
                                out[r][cc] = pts[0][1]
                        elif recolor_to_last and len({v for _, v in pts}) >= 2:
                            tgt_c = pts[-1][1]
                            for cc in range(cols[0], cols[-1] + 1, step):
                                out[r][cc] = tgt_c
            for c in range(w):
                pts = [(r, g[r][c]) for r in range(h) if g[r][c] != bg]
                if len(pts) >= 2:
                    rows = [r for r, _ in pts]
                    diffs = [rows[i + 1] - rows[i] for i in range(len(rows) - 1)]
                    step = min(diffs)
                    if step >= 1 and all((r - rows[0]) % step == 0 for r in rows):
                        if not recolor_to_last and all(v == pts[0][1] for _, v in pts):
                            for rr in range(rows[0] % step, h, step):
                                out[rr][c] = pts[0][1]
                        elif recolor_to_last and len({v for _, v in pts}) >= 2:
                            tgt_c = pts[-1][1]
                            for rr in range(rows[0], rows[-1] + 1, step):
                                out[rr][c] = tgt_c
            return tuple(tuple(row) for row in out)
        return _fn

    for rflag in (False, True):
        pdot_fn = _periodic_dot_extrap(rflag)
        if all(pdot_fn(x) == y for x, y in train_pairs):
            return (f"PERIODIC_LINE_PULSE(recolor={int(rflag)})", pdot_fn)

    def _per_color_line_pulse_fn(g: Grid) -> Grid:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        out = [list(row) for row in g]
        # Pass 1: Bounded recolor rays (same-color arithmetic dots + 1 marker color on the lattice)
        # Running bounded recolor rays before unbounded extension avoids spurious extension from absorbed anchors.
        for r in range(h):
            pts = [(c, out[r][c]) for c in range(w) if out[r][c] != bg]
            by_col_c: dict[int, list[int]] = defaultdict(list)
            for c, v in pts:
                by_col_c[v].append(c)
            for v, cs in by_col_c.items():
                if len(cs) < 2:
                    continue
                step = cs[1] - cs[0]
                if step >= 1 and all(cs[i + 1] - cs[i] == step for i in range(len(cs) - 1)):
                    markers = [(mc, mv) for mc, mv in pts if mv != v and (mc - cs[0]) % step == 0]
                    if len(markers) == 1:
                        mc, mv = markers[0]
                        lo_c, hi_c = min(cs[0], mc), max(cs[-1], mc)
                        for cc in range(lo_c, hi_c + 1, step):
                            out[r][cc] = mv
        for c in range(w):
            pts = [(r, out[r][c]) for r in range(h) if out[r][c] != bg]
            by_row_c: dict[int, list[int]] = defaultdict(list)
            for r, v in pts:
                by_row_c[v].append(r)
            for v, rs in by_row_c.items():
                if len(rs) < 2:
                    continue
                step = rs[1] - rs[0]
                if step >= 1 and all(rs[i + 1] - rs[i] == step for i in range(len(rs) - 1)):
                    markers = [(mr, mv) for mr, mv in pts if mv != v and (mr - rs[0]) % step == 0]
                    if len(markers) == 1:
                        mr, mv = markers[0]
                        lo_r, hi_r = min(rs[0], mr), max(rs[-1], mr)
                        for rr in range(lo_r, hi_r + 1, step):
                            out[rr][c] = mv
        # Pass 2: Unbounded uniform-step extension from remaining multi-dot lattices
        snap = [row[:] for row in out]
        for r in range(h):
            pts = [(c, snap[r][c]) for c in range(w) if snap[r][c] != bg]
            by_col_c = defaultdict(list)
            for c, v in pts:
                by_col_c[v].append(c)
            for v, cs in by_col_c.items():
                if len(cs) < 2:
                    continue
                step = cs[1] - cs[0]
                if step >= 1 and all(cs[i + 1] - cs[i] == step for i in range(len(cs) - 1)):
                    if not any(mv != v and (mc - cs[0]) % step == 0 for mc, mv in pts):
                        for cc in range(cs[0] % step, w, step):
                            if out[r][cc] == bg:
                                out[r][cc] = v
        for c in range(w):
            pts = [(r, snap[r][c]) for r in range(h) if snap[r][c] != bg]
            by_row_c = defaultdict(list)
            for r, v in pts:
                by_row_c[v].append(r)
            for v, rs in by_row_c.items():
                if len(rs) < 2:
                    continue
                step = rs[1] - rs[0]
                if step >= 1 and all(rs[i + 1] - rs[i] == step for i in range(len(rs) - 1)):
                    if not any(mv != v and (mr - rs[0]) % step == 0 for mr, mv in pts):
                        for rr in range(rs[0] % step, h, step):
                            if out[rr][c] == bg:
                                out[rr][c] = v
        return tuple(tuple(row) for row in out)

    if all(_per_color_line_pulse_fn(x) == y for x, y in train_pairs):
        return ("PER_COLOR_LINE_PULSE", _per_color_line_pulse_fn)

    def _divider_count_pulse_fn(g: Grid) -> Grid:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        out = [list(row) for row in g]
        # Vertical divider column (full or partial bar of a single non-bg color) splitting seed side vs all-bg side
        v_cand: list[tuple[int, int, int, str]] = []
        for dc in range(1, w - 1):
            col_nz = [g[r][dc] for r in range(h) if g[r][dc] != bg]
            if len(col_nz) >= max(3, h // 2) and len(set(col_nz)) == 1:
                left_nz = sum(1 for r in range(h) for c in range(0, dc) if g[r][c] != bg)
                right_nz = sum(1 for r in range(h) for c in range(dc + 1, w) if g[r][c] != bg)
                if left_nz > 0 and right_nz == 0:
                    v_cand.append((len(col_nz), dc, col_nz[0], "R"))
                elif right_nz > 0 and left_nz == 0:
                    v_cand.append((len(col_nz), dc, col_nz[0], "L"))
        if v_cand:
            # Prefer full-height divider, else leftmost/rightmost cleanest boundary
            v_cand.sort(key=lambda x: (-x[0], x[1]))
            _, dc, bar_c, side = v_cand[0]
            for r in range(h):
                if g[r][dc] != bar_c:
                    continue
                seen_order: list[int] = []
                counts: Counter[int] = Counter()
                c_rng = range(dc - 1, -1, -1) if side == "R" else range(dc + 1, w)
                for c in c_rng:
                    v = g[r][c]
                    if v != bg:
                        counts[v] += 1
                        if v not in seen_order:
                            seen_order.append(v)
                span = (w - (dc + 1)) if side == "R" else dc
                for k_c in reversed(seen_order):
                    per = counts[k_c]
                    for off in range(0, span, per):
                        tc = (dc + 1 + off) if side == "R" else (dc - 1 - off)
                        out[r][tc] = k_c
            return tuple(tuple(row) for row in out)
        # Horizontal divider row splitting seed side vs all-bg side
        h_cand: list[tuple[int, int, int, str]] = []
        for dr in range(1, h - 1):
            row_nz = [g[dr][c] for c in range(w) if g[dr][c] != bg]
            if len(row_nz) >= max(3, w // 2) and len(set(row_nz)) == 1:
                top_nz = sum(1 for r in range(0, dr) for c in range(w) if g[r][c] != bg)
                bot_nz = sum(1 for r in range(dr + 1, h) for c in range(w) if g[r][c] != bg)
                if top_nz > 0 and bot_nz == 0:
                    h_cand.append((len(row_nz), dr, row_nz[0], "D"))
                elif bot_nz > 0 and top_nz == 0:
                    h_cand.append((len(row_nz), dr, row_nz[0], "U"))
        if h_cand:
            h_cand.sort(key=lambda x: (-x[0], x[1]))
            _, dr, bar_c, side = h_cand[0]
            for c in range(w):
                if g[dr][c] != bar_c:
                    continue
                seen_order = []
                counts = Counter()
                r_rng = range(dr - 1, -1, -1) if side == "D" else range(dr + 1, h)
                for r in r_rng:
                    v = g[r][c]
                    if v != bg:
                        counts[v] += 1
                        if v not in seen_order:
                            seen_order.append(v)
                span = (h - (dr + 1)) if side == "D" else dr
                for k_c in reversed(seen_order):
                    per = counts[k_c]
                    for off in range(0, span, per):
                        tr = (dr + 1 + off) if side == "D" else (dr - 1 - off)
                        out[tr][c] = k_c
        return tuple(tuple(row) for row in out)

    if all(_divider_count_pulse_fn(x) == y for x, y in train_pairs):
        return ("DIVIDER_COUNT_PULSE", _divider_count_pulse_fn)

    return None


def induce_cell_decision_tree(
    train_pairs: Sequence[tuple[Grid, Grid]],
    *,
    max_depth: int = 4,
    max_leaves: int = 12,
) -> Optional[tuple[str, Callable[[Grid], Grid]]]:
    """MDL depth-<=4 cell-level symbolic decision tree learner (joyboseroy/arc-agi2-symbolic-synthesis).

    Learns pure geometric/topological cell rules over color-equivariant & dimension-equivariant
    actions (`KEEP`, `DOM_N4`, `SYM_H`, `SYM_V`, `ORTH_RAY`, `DIAG_RAY`, or literal `LIT:c`)
    with 100% exact train fit.
    """
    if not train_pairs or any(grid_dims(x) != grid_dims(y) or min(grid_dims(x)) < 3 for x, y in train_pairs):
        return None
    total_cells = sum(grid_dims(x)[0] * grid_dims(x)[1] for x, _ in train_pairs)
    if total_cells > 6000 or total_cells == 0:
        return None

    def _cell_ctx(g: Grid) -> tuple[list[tuple[int, ...]], list[dict[str, int]]]:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        cav = enclosed_cavity_cells(g, bg)
        row_nb = [sum(1 for c in range(w) if g[r][c] != bg) for r in range(h)]
        col_nb = [sum(1 for r in range(h) if g[r][c] != bg) for c in range(w)]
        # Precompute same-color 4-neighbor degree per cell for 1-hop graph / motif recognition
        n4_same_grid = [
            [
                sum(
                    1 for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                    if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] == g[r][c]
                )
                for c in range(w)
            ]
            for r in range(h)
        ]
        feats: list[tuple[int, ...]] = []
        dyn_vals: list[dict[str, int]] = []
        for r in range(h):
            for c in range(w):
                self_c = g[r][c]
                n4 = [g[r + dr][c + dc] for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if 0 <= r + dr < h and 0 <= c + dc < w]
                n8 = [
                    g[r + dr][c + dc]
                    for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                    if (dr != 0 or dc != 0) and 0 <= r + dr < h and 0 <= c + dc < w
                ]
                n4_nb = [v for v in n4 if v != bg]
                dom_n4 = Counter(n4_nb).most_common(1)[0][0] if n4_nb else self_c
                friend_n4_same = [
                    n4_same_grid[r + dr][c + dc]
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                    if 0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] == self_c
                ]
                max_friend_n4 = max(friend_n4_same) if friend_n4_same else 0
                is_plus_cross = 1 if (self_c != bg and (n4_same_grid[r][c] == 4 or max_friend_n4 == 4)) else 0
                has_2x2 = 0
                if self_c != bg:
                    for dr0 in (-1, 0):
                        for dc0 in (-1, 0):
                            if 0 <= r + dr0 and r + dr0 + 1 < h and 0 <= c + dc0 and c + dc0 + 1 < w:
                                if (
                                    g[r + dr0][c + dc0] == self_c
                                    and g[r + dr0 + 1][c + dc0] == self_c
                                    and g[r + dr0][c + dc0 + 1] == self_c
                                    and g[r + dr0 + 1][c + dc0 + 1] == self_c
                                ):
                                    has_2x2 = 1
                                    break
                        if has_2x2:
                            break
                # Check if `(r, c)` lies between two identical non-bg colors horizontally or vertically
                orth_ray_c = -1
                if self_c == bg:
                    left_cols = [g[r][cc] for cc in range(c - 1, -1, -1) if g[r][cc] != bg]
                    right_cols = [g[r][cc] for cc in range(c + 1, w) if g[r][cc] != bg]
                    if left_cols and right_cols and left_cols[0] == right_cols[0]:
                        orth_ray_c = left_cols[0]
                    else:
                        up_cols = [g[rr][c] for rr in range(r - 1, -1, -1) if g[rr][c] != bg]
                        dn_cols = [g[rr][c] for rr in range(r + 1, h) if g[rr][c] != bg]
                        if up_cols and dn_cols and up_cols[0] == dn_cols[0]:
                            orth_ray_c = up_cols[0]
                diag_ray_c = -1
                if self_c == bg:
                    for sdr, sdc in ((1, 1), (1, -1)):
                        p1, p2 = -1, -1
                        k = 1
                        while 0 <= r - k * sdr < h and 0 <= c - k * sdc < w:
                            v = g[r - k * sdr][c - k * sdc]
                            if v != bg:
                                p1 = v
                                break
                            k += 1
                        k = 1
                        while 0 <= r + k * sdr < h and 0 <= c + k * sdc < w:
                            v = g[r + k * sdr][c + k * sdc]
                            if v != bg:
                                p2 = v
                                break
                            k += 1
                        if p1 >= 0 and p1 == p2:
                            diag_ray_c = p1
                            break
                is_border = 1 if (r == 0 or c == 0 or r == h - 1 or c == w - 1) else 0
                dist_b = min(r, c, h - 1 - r, w - 1 - c)
                feats.append((
                    self_c,
                    1 if self_c == bg else 0,
                    len(n4_nb),
                    sum(1 for v in n8 if v != bg),
                    n4_same_grid[r][c],
                    sum(1 for v in n8 if v == self_c),
                    max_friend_n4,
                    is_plus_cross,
                    has_2x2,
                    len(set(n4_nb)),
                    row_nb[r],
                    col_nb[c],
                    is_border,
                    dist_b,
                    r % 2,
                    c % 2,
                    1 if orth_ray_c >= 0 else 0,
                    1 if diag_ray_c >= 0 else 0,
                    1 if (r, c) in cav else 0,
                    1 if g[r][w - 1 - c] != bg else 0,
                    1 if g[h - 1 - r][c] != bg else 0,
                ))
                dyn_vals.append({
                    "KEEP": self_c,
                    "DOM_N4": dom_n4,
                    "SYM_H": g[r][w - 1 - c],
                    "SYM_V": g[h - 1 - r][c],
                    "ORTH_RAY": orth_ray_c if orth_ray_c >= 0 else self_c,
                    "DIAG_RAY": diag_ray_c if diag_ray_c >= 0 else self_c,
                })
        return feats, dyn_vals

    samples: list[tuple[tuple[int, ...], dict[str, int], int]] = []
    for x, y in train_pairs:
        fx, dx = _cell_ctx(x)
        h, w = grid_dims(x)
        for idx, (fvec, dmap) in enumerate(zip(fx, dx)):
            r, c = divmod(idx, w)
            samples.append((fvec, dmap, y[r][c]))

    _dyn_actions = ("KEEP", "ORTH_RAY", "DIAG_RAY", "DOM_N4", "SYM_H", "SYM_V")

    def _find_pure_action(idxs: list[int]) -> Optional[str]:
        for act in _dyn_actions:
            if all(samples[i][1][act] == samples[i][2] for i in idxs):
                return act
        tgt0 = samples[idxs[0]][2]
        if all(samples[i][2] == tgt0 for i in idxs):
            return f"LIT:{tgt0}"
        return None

    leaf_counter = [0]

    def _fit(idxs: list[int], depth: int) -> Optional[Any]:
        if not idxs:
            return ("LIT", 0)
        pure = _find_pure_action(idxs)
        if pure is not None:
            leaf_counter[0] += 1
            if leaf_counter[0] > max_leaves:
                return None
            return ("LEAF", pure)
        if depth >= max_depth:
            return None
        n_feats = len(samples[0][0])
        best_split: Optional[tuple[int, int, int, list[int], list[int]]] = None
        for f_i in range(n_feats):
            vals = sorted({samples[i][0][f_i] for i in idxs})
            if len(vals) < 2 or len(vals) > 12:
                continue
            for val in vals:
                left = [i for i in idxs if samples[i][0][f_i] == val]
                right = [i for i in idxs if samples[i][0][f_i] != val]
                if not left or not right:
                    continue
                # Score split by immediate purity / size balance
                l_pure = 1 if _find_pure_action(left) is not None else 0
                r_pure = 1 if _find_pure_action(right) is not None else 0
                bal = min(len(left), len(right))
                sc = (l_pure + r_pure) * 10000 + bal
                if best_split is None or sc > best_split[0]:
                    best_split = (sc, f_i, val, left, right)
        if best_split is None:
            return None
        _, f_i, val, left, right = best_split
        lnode = _fit(left, depth + 1)
        if lnode is None:
            return None
        rnode = _fit(right, depth + 1)
        if rnode is None:
            return None
        return ("SPLIT", f_i, val, lnode, rnode)

    tree = _fit(list(range(len(samples))), 0)
    if tree is None:
        return None

    def _eval_tree(node: Any, fvec: tuple[int, ...], dmap: dict[str, int]) -> int:
        cur = node
        while cur[0] == "SPLIT":
            _, f_i, val, lnode, rnode = cur
            cur = lnode if fvec[f_i] == val else rnode
        act = cur[1]
        if act.startswith("LIT:"):
            return int(act[4:])
        return dmap[act]

    def _run_tree(g: Grid, _tree: Any = tree) -> Grid:
        h, w = grid_dims(g)
        fx, dx = _cell_ctx(g)
        out = [[0] * w for _ in range(h)]
        for idx, (fvec, dmap) in enumerate(zip(fx, dx)):
            r, c = divmod(idx, w)
            out[r][c] = _eval_tree(_tree, fvec, dmap)
        return tuple(tuple(row) for row in out)

    if all(_run_tree(x) == y for x, y in train_pairs):
        return (f"CELL_TREE(leaves={leaf_counter[0]})", _run_tree)
    return None


def induce_hdc_stencil_transduction(train_pairs: Sequence[tuple[Grid, Grid]]) -> Optional[Callable[[Grid], Grid]]:
    """Zero-weight axial cross-stencil exact transducer over same-shape grids (anti-memorization >=4x4)."""
    if not train_pairs or any(grid_dims(x) != grid_dims(y) or min(grid_dims(x)) < 4 for x, y in train_pairs):
        return None
    table: dict[tuple[int, ...], int] = {}
    for x, y in train_pairs:
        h, w = grid_dims(x)
        bg = bg_color_of(x)
        for r in range(h):
            for c in range(w):
                sig = (
                    x[r][c],
                    x[r - 1][c] if r > 0 else -1,
                    x[r + 1][c] if r + 1 < h else -1,
                    x[r][c - 1] if c > 0 else -1,
                    x[r][c + 1] if c + 1 < w else -1,
                    1 if x[r][c] == bg else 0,
                )
                tgt = y[r][c]
                prev = table.get(sig)
                if prev is not None and prev != tgt:
                    return None
                table[sig] = tgt

    def _run(g: Grid, _tab: dict[tuple[int, ...], int] = table) -> Grid:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        out = [list(row) for row in g]
        for r in range(h):
            for c in range(w):
                sig = (
                    g[r][c],
                    g[r - 1][c] if r > 0 else -1,
                    g[r + 1][c] if r + 1 < h else -1,
                    g[r][c - 1] if c > 0 else -1,
                    g[r][c + 1] if c + 1 < w else -1,
                    1 if g[r][c] == bg else 0,
                )
                if sig in _tab:
                    out[r][c] = _tab[sig]
        return tuple(tuple(row) for row in out)

    return _run


def induce_compdsl_fold_repaint(train_pairs: Sequence[tuple[Grid, Grid]]) -> Optional[Callable[[Grid], Grid]]:
    """CompDSL-style typed object fold (`Global Infer -> Local Render`, O(n^2) termination, zero task names)."""
    if len(train_pairs) < 2 or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None

    def _global_stats_ex(g: Grid) -> dict[str, Any]:
        bg = bg_color_of(g)
        objs = extract_objects(g, bg=bg, conn8=False, same_color=True)
        h, w = grid_dims(g)
        freq: dict[int, int] = {}
        obj_color_cnt: dict[int, int] = {}
        for row in g:
            for v in row:
                if v != bg:
                    freq[v] = freq.get(v, 0) + 1
        for o in objs:
            obj_color_cnt[o.color] = obj_color_cnt.get(o.color, 0) + 1
        max_area = max((o.area for o in objs), default=0)
        min_area = min((o.area for o in objs), default=0)
        most_freq = max(freq, key=lambda c: (freq[c], -c)) if freq else bg
        least_freq = min(freq, key=lambda c: (freq[c], c)) if freq else bg
        largest_c = max(objs, key=lambda o: (o.area, -o.bbox[0], -o.bbox[1])).color if objs else bg
        smallest_c = min(objs, key=lambda o: (o.area, o.bbox[0], o.bbox[1])).color if objs else bg
        maj_obj_c = max(obj_color_cnt, key=lambda c: (obj_color_cnt[c], -c)) if obj_color_cnt else bg
        min_obj_c = min(obj_color_cnt, key=lambda c: (obj_color_cnt[c], c)) if obj_color_cnt else bg
        sorted_cols = sorted(freq.keys())
        comp_map = {sorted_cols[i]: sorted_cols[-1 - i] for i in range(len(sorted_cols))} if len(sorted_cols) >= 2 else {}
        area_ranks = sorted({o.area for o in objs})
        rank_color = {a: sorted_cols[min(i, len(sorted_cols) - 1)] for i, a in enumerate(area_ranks)} if sorted_cols else {}
        return {
            "bg": bg, "h": h, "w": w, "objs": objs, "max_area": max_area, "min_area": min_area,
            "most_freq": most_freq, "least_freq": least_freq, "largest_c": largest_c, "smallest_c": smallest_c,
            "maj_obj_c": maj_obj_c, "min_obj_c": min_obj_c, "comp_map": comp_map, "rank_color": rank_color,
            "grid": g,
        }

    def _is_full_rect(o: GridObject) -> bool:
        r0, c0, r1, c1 = o.bbox
        return o.area == (r1 - r0 + 1) * (c1 - c0 + 1)

    def _is_square(o: GridObject) -> bool:
        r0, c0, r1, c1 = o.bbox
        return (r1 - r0) == (c1 - c0) and _is_full_rect(o)

    def _is_line(o: GridObject) -> bool:
        r0, c0, r1, c1 = o.bbox
        return o.area >= 2 and (r0 == r1 or c0 == c1) and _is_full_rect(o)

    def _maj_neighbor_col(o: GridObject, st: dict[str, Any]) -> int:
        g = st["grid"]
        h, w, bg = st["h"], st["w"], st["bg"]
        cset = set(o.cells)
        nc: dict[int, int] = {}
        for r, c in o.cells:
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc_c = r + dr, c + dc
                if 0 <= nr < h and 0 <= nc_c < w and (nr, nc_c) not in cset:
                    v = g[nr][nc_c]
                    if v != bg:
                        nc[v] = nc.get(v, 0) + 1
        return max(nc, key=lambda k: (nc[k], -k)) if nc else int(o.color)

    predicates: tuple[tuple[str, Callable[[GridObject, dict[str, Any]], bool]], ...] = (
        ("is_largest", lambda o, st: o.area == st["max_area"]),
        ("is_smallest", lambda o, st: o.area == st["min_area"]),
        ("has_holes", lambda o, st: o.n_holes > 0),
        ("no_holes", lambda o, st: o.n_holes == 0),
        ("touches_border", lambda o, st: o.bbox[0] == 0 or o.bbox[1] == 0 or o.bbox[2] == st["h"] - 1 or o.bbox[3] == st["w"] - 1),
        ("interior_only", lambda o, st: o.bbox[0] > 0 and o.bbox[1] > 0 and o.bbox[2] < st["h"] - 1 and o.bbox[3] < st["w"] - 1),
        ("is_singleton", lambda o, st: o.area == 1),
        ("area_gt_1", lambda o, st: o.area > 1),
        ("area_eq_2", lambda o, st: o.area == 2),
        ("area_eq_3", lambda o, st: o.area == 3),
        ("is_square", lambda o, st: _is_square(o)),
        ("is_rect", lambda o, st: _is_full_rect(o) and o.area >= 2),
        ("is_line", lambda o, st: _is_line(o)),
        ("is_majority_color", lambda o, st: o.color == st["maj_obj_c"]),
        ("is_minority_color", lambda o, st: o.color == st["min_obj_c"]),
        ("is_symmetric_h", lambda o, st: o.subgrid == tuple(tuple(reversed(r)) for r in o.subgrid)),
        ("is_symmetric_v", lambda o, st: o.subgrid == tuple(reversed(o.subgrid))),
    )
    color_rules: tuple[tuple[str, Callable[[GridObject, dict[str, Any]], int]], ...] = (
        ("most_freq_fg", lambda o, st: int(st["most_freq"])),
        ("least_freq_fg", lambda o, st: int(st["least_freq"])),
        ("largest_obj_color", lambda o, st: int(st["largest_c"])),
        ("smallest_obj_color", lambda o, st: int(st["smallest_c"])),
        ("erase_to_bg", lambda o, st: int(st["bg"])),
        ("majority_neighbor_color", _maj_neighbor_col),
        ("swap_complement_color", lambda o, st: int(st["comp_map"].get(o.color, o.color))),
        ("recolor_by_area_rank", lambda o, st: int(st["rank_color"].get(o.area, o.color))),
    )

    partial_folds: list[tuple[int, Callable[[GridObject, dict[str, Any]], bool], Callable[[GridObject, dict[str, Any]], int]]] = []
    for _pname, pred_fn in predicates:
        for _cname, col_fn in color_rules:
            def _apply_fold(g: Grid, _pf=pred_fn, _cf=col_fn) -> Grid:
                st = _global_stats_ex(g)
                if not st["objs"]:
                    return g
                out = [list(row) for row in g]
                for o in st["objs"]:
                    if _pf(o, st):
                        nc = _cf(o, st)
                        for r, c in o.cells:
                            out[r][c] = nc
                return tuple(tuple(r) for r in out)

            ok_all = True
            changed_any = False
            exact_cells = 0
            for x, y in train_pairs:
                px = _apply_fold(x)
                if px != x:
                    changed_any = True
                if px != y:
                    ok_all = False
                exact_cells += sum(1 for r in range(len(y)) for c in range(len(y[0])) if px[r][c] == y[r][c])
            if ok_all and changed_any:
                return _apply_fold
            if changed_any:
                partial_folds.append((exact_cells, pred_fn, col_fn))

    # 2-rule compositional CompDSL fold (`pred1 -> col1` then `pred2 -> col2`)
    if len(partial_folds) >= 2:
        partial_folds.sort(key=lambda t: -t[0])
        top_pf = partial_folds[:10]
        for i in range(len(top_pf)):
            _, pf1, cf1 = top_pf[i]
            for j in range(len(top_pf)):
                if i == j:
                    continue
                _, pf2, cf2 = top_pf[j]
                def _apply_fold2(g: Grid, _p1=pf1, _c1=cf1, _p2=pf2, _c2=cf2) -> Grid:
                    st = _global_stats_ex(g)
                    if not st["objs"]:
                        return g
                    out = [list(row) for row in g]
                    for o in st["objs"]:
                        if _p1(o, st):
                            nc = _c1(o, st)
                            for r, c in o.cells:
                                out[r][c] = nc
                        elif _p2(o, st):
                            nc = _c2(o, st)
                            for r, c in o.cells:
                                out[r][c] = nc
                    return tuple(tuple(r) for r in out)
                if all(_apply_fold2(x) == y for x, y in train_pairs) and any(_apply_fold2(x) != x for x, _ in train_pairs):
                    return _apply_fold2

    # CompDSL fill_bbox_with_obj_color for non-rectangular objects
    def _apply_fill_bbox(g: Grid) -> Grid:
        st = _global_stats_ex(g)
        out = [list(row) for row in g]
        for o in st["objs"]:
            r0, c0, r1, c1 = o.bbox
            for rr in range(r0, r1 + 1):
                for cc in range(c0, c1 + 1):
                    if out[rr][cc] == st["bg"]:
                        out[rr][cc] = o.color
        return tuple(tuple(r) for r in out)

    if all(_apply_fill_bbox(x) == y for x, y in train_pairs) and any(_apply_fill_bbox(x) != x for x, _ in train_pairs):
        return _apply_fill_bbox
    return None


def induce_arc_tsl_typed_anti_unification(train_pairs: Sequence[tuple[Grid, Grid]]) -> Optional[Callable[[Grid], Grid]]:
    """ARC-TSL Typed Anti-Unification over object-attribute schemas (`selector -> transform`).

    Extracts typed object descriptors per `(input, output)` pair, anti-unifies invariant
    selector attributes across all training pairs (`is_largest`, `is_smallest`, `has_holes`,
    `unique_color`, `all`), and synthesizes a typed geometric/color object transform
    (align to border, reflect inside bbox, translate by constant/relative delta, or swap colors).
    """
    if len(train_pairs) < 2 or any(grid_dims(x) != grid_dims(y) for x, y in train_pairs):
        return None

    def _describe(g: Grid) -> tuple[int, list[GridObject], dict[int, int]]:
        bg = bg_color_of(g)
        objs = extract_objects(g, bg=bg, conn8=False, same_color=True)
        ccnt: dict[int, int] = {}
        for o in objs:
            ccnt[o.color] = ccnt.get(o.color, 0) + 1
        return bg, objs, ccnt

    def _sel_objs(objs: list[GridObject], ccnt: dict[int, int], sel_kind: str) -> list[GridObject]:
        if not objs:
            return []
        if sel_kind == "largest":
            mx = max(o.area for o in objs)
            return [o for o in objs if o.area == mx]
        if sel_kind == "smallest":
            mn = min(o.area for o in objs)
            return [o for o in objs if o.area == mn]
        if sel_kind == "has_holes":
            return [o for o in objs if o.n_holes > 0]
        if sel_kind == "unique_color":
            return [o for o in objs if ccnt.get(o.color, 0) == 1]
        return list(objs)

    # Anti-unify constant displacement `(dr, dc)` of selected objects across input->output pairs
    for sel_kind in ("largest", "smallest", "has_holes", "unique_color", "all"):
        deltas: list[tuple[int, int]] = []
        valid = True
        for x, y in train_pairs:
            bx, ox, cx = _describe(x)
            by, oy, cy = _describe(y)
            sx = _sel_objs(ox, cx, sel_kind)
            sy = _sel_objs(oy, cy, sel_kind)
            if len(sx) != 1 or len(sy) != 1 or sx[0].area != sy[0].area:
                valid = False
                break
            dr = sy[0].bbox[0] - sx[0].bbox[0]
            dc = sy[0].bbox[1] - sx[0].bbox[1]
            if (dr, dc) == (0, 0):
                valid = False
                break
            deltas.append((dr, dc))
        if valid and len(set(deltas)) == 1:
            dr0, dc0 = deltas[0]
            def _tsl_shift(g: Grid, _sk=sel_kind, _dr=dr0, _dc=dc0) -> Grid:
                bg, objs, ccnt = _describe(g)
                h, w = grid_dims(g)
                picked = _sel_objs(objs, ccnt, _sk)
                pset = {id(o) for o in picked}
                out = [list(row) for row in g]
                for o in picked:
                    for r, c in o.cells:
                        out[r][c] = bg
                for o in picked:
                    for r, c in o.cells:
                        nr, nc = r + _dr, c + _dc
                        if 0 <= nr < h and 0 <= nc < w:
                            out[nr][nc] = o.color
                return tuple(tuple(r) for r in out)
            if all(_tsl_shift(x) == y for x, y in train_pairs):
                return _tsl_shift

        # Anti-unify border alignment (`top`, `bottom`, `left`, `right`) or bbox flip (`flip_h`, `flip_v`, `rot90`)
        for mode in ("align_top", "align_bottom", "align_left", "align_right", "bbox_flip_h", "bbox_flip_v"):
            def _tsl_geom(g: Grid, _sk=sel_kind, _md=mode) -> Grid:
                bg, objs, ccnt = _describe(g)
                h, w = grid_dims(g)
                picked = _sel_objs(objs, ccnt, _sk)
                out = [list(row) for row in g]
                for o in picked:
                    r0, c0, r1, c1 = o.bbox
                    for r, c in o.cells:
                        out[r][c] = bg
                    for r, c in o.cells:
                        if _md == "align_top":
                            nr, nc = r - r0, c
                        elif _md == "align_bottom":
                            nr, nc = r + (h - 1 - r1), c
                        elif _md == "align_left":
                            nr, nc = r, c - c0
                        elif _md == "align_right":
                            nr, nc = r, c + (w - 1 - c1)
                        elif _md == "bbox_flip_h":
                            nr, nc = r, c0 + (c1 - c)
                        else:
                            nr, nc = r0 + (r1 - r), c
                        if 0 <= nr < h and 0 <= nc < w:
                            out[nr][nc] = o.color
                return tuple(tuple(r) for r in out)
            if all(_tsl_geom(x) == y for x, y in train_pairs) and any(_tsl_geom(x) != x for x, _ in train_pairs):
                return _tsl_geom
    return None


def induce_compdsl_object_crop(train_pairs: Sequence[tuple[Grid, Grid]]) -> Optional[Callable[[Grid], Grid]]:
    """CompDSL typed object-selection crop (`Global Infer -> Local Extract`, size-changing ARC tasks)."""
    if len(train_pairs) < 2:
        return None
    if not all(grid_dims(y)[0] <= grid_dims(x)[0] and grid_dims(y)[1] <= grid_dims(x)[1] for x, y in train_pairs):
        return None
    if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        return None

    def _objs_of(g: Grid) -> list[GridObject]:
        bg = bg_color_of(g)
        return extract_objects(g, bg=bg, conn8=False, same_color=True)

    selectors: tuple[tuple[str, Callable[[list[GridObject], Grid], Optional[GridObject]]], ...] = (
        ("largest", lambda objs, g: max(objs, key=lambda o: (o.area, -o.bbox[0], -o.bbox[1])) if objs else None),
        ("smallest", lambda objs, g: min(objs, key=lambda o: (o.area, o.bbox[0], o.bbox[1])) if objs else None),
        ("most_holes", lambda objs, g: max(objs, key=lambda o: (o.n_holes, o.area, -o.bbox[0])) if objs else None),
        ("most_colors", lambda objs, g: max(objs, key=lambda o: (o.n_colors, o.area, -o.bbox[0])) if objs else None),
        ("border_obj", lambda objs, g: next((o for o in objs if o.bbox[0] == 0 or o.bbox[1] == 0 or o.bbox[2] == len(g) - 1 or o.bbox[3] == len(g[0]) - 1), None)),
        ("interior_obj", lambda objs, g: next((o for o in objs if o.bbox[0] > 0 and o.bbox[1] > 0 and o.bbox[2] < len(g) - 1 and o.bbox[3] < len(g[0]) - 1), None)),
    )

    for _sname, sel_fn in selectors:
        def _apply_crop(g: Grid, _sf=sel_fn) -> Grid:
            objs = _objs_of(g)
            chosen = _sf(objs, g)
            return chosen.subgrid if chosen is not None else g

        if all(_apply_crop(x) == y for x, y in train_pairs):
            return _apply_crop
    return None


def induce_mla_v4_relational_and_obsegraph(train_pairs: Sequence[tuple[Grid, Grid]]) -> Optional[Callable[[Grid], Grid]]:
    """MLA-Learning v4.1 (Serana Grup): O(|V|^2) Relational Hypergraph + Blake2b Obs-EGraph.

    Stage 1 lifts each grid into an attributed relational hypergraph H(G) = (V, E) with
    topological `INSIDE` containment (enclosing parent + hole flags), `ADJACENT` edges,
    and deduces relational witness rules (`FILL_HOLES_WITH_ENCLOSING_PARENT_COLOR`,
    `RECOLOR_BY_ENCLOSING_PARENT`, `KEEP_ONLY_ENCLOSED`, `ERASE_OUTSIDE_ENCLOSING`).
    Stage 2 runs 16-byte `Blake2b` Observational E-Graph Equality Saturation up to depth 3
    over an orthogonal spatial+object algebra (`rot90`, `flip_h/v`, `transpose`,
    `gravity_S/N/E/W`, `crop_fg`, `fill_holes_parent`, `hollow`, `tile_2x2`, `mirror_h/v`).
    """
    if not train_pairs:
        return None
    import hashlib as _hl
    from collections import deque as _dq

    def _lift_hypergraph(g: Grid) -> list[dict[str, Any]]:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        vis = [[False] * w for _ in range(h)]
        nodes: list[dict[str, Any]] = []
        for r in range(h):
            for c in range(w):
                if vis[r][c]:
                    continue
                col = g[r][c]
                q = _dq([(r, c)])
                vis[r][c] = True
                px: list[tuple[int, int]] = []
                r0 = r1 = r
                c0 = c1 = c
                while q:
                    cr, cc = q.popleft()
                    px.append((cr, cc))
                    if cr < r0: r0 = cr
                    if cr > r1: r1 = cr
                    if cc < c0: c0 = cc
                    if cc > c1: c1 = cc
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] == col:
                            vis[nr][nc] = True
                            q.append((nr, nc))
                touches_border = (r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1)
                if col == bg and touches_border:
                    continue
                nodes.append({
                    "uid": len(nodes),
                    "color": col,
                    "pixels": tuple(px),
                    "bbox": (r0, c0, r1, c1),
                    "area": len(px),
                    "is_hole": (col == bg),
                    "parent_inside": None,
                })
        # O(|V|^2) topological INSIDE hyperedges (tightest enclosing bounding box)
        for i, a in enumerate(nodes):
            best_area = 10**9
            ar0, ac0, ar1, ac1 = a["bbox"]
            for j, b in enumerate(nodes):
                if i == j or b["area"] <= a["area"]:
                    continue
                br0, bc0, br1, bc1 = b["bbox"]
                if br0 <= ar0 and bc0 <= ac0 and br1 >= ar1 and bc1 >= ac1:
                    if b["area"] < best_area:
                        best_area = b["area"]
                        a["parent_inside"] = j
        return nodes

    def _fill_holes_parent(g: Grid) -> Grid:
        nodes = _lift_hypergraph(g)
        if not nodes:
            return g
        out = [list(row) for row in g]
        for u in nodes:
            pid = u["parent_inside"]
            if u["is_hole"] and pid is not None:
                pcol = nodes[pid]["color"]
                for r, c in u["pixels"]:
                    out[r][c] = pcol
        return tuple(tuple(r) for r in out)

    def _recolor_enclosed_to_parent(g: Grid) -> Grid:
        nodes = _lift_hypergraph(g)
        if not nodes:
            return g
        out = [list(row) for row in g]
        for u in nodes:
            pid = u["parent_inside"]
            if not u["is_hole"] and pid is not None:
                pcol = nodes[pid]["color"]
                for r, c in u["pixels"]:
                    out[r][c] = pcol
        return tuple(tuple(r) for r in out)

    def _keep_only_enclosed_fg(g: Grid) -> Grid:
        nodes = _lift_hypergraph(g)
        if not nodes:
            return g
        bg = bg_color_of(g)
        out = [list(row) for row in g]
        for u in nodes:
            if not u["is_hole"] and u["parent_inside"] is None:
                for r, c in u["pixels"]:
                    out[r][c] = bg
        return tuple(tuple(r) for r in out)

    # Stage 1: Relational witness deduction
    if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
        for rel_fn in (_fill_holes_parent, _recolor_enclosed_to_parent, _keep_only_enclosed_fg):
            if all(rel_fn(x) == y for x, y in train_pairs) and any(rel_fn(x) != x for x, _ in train_pairs):
                return rel_fn

    # Stage 2: 16-byte Blake2b Observational E-Graph Equality Saturation (depth <= 3, <= 20ms)
    def _rot90(g: Grid) -> Grid:
        h, w = grid_dims(g)
        return tuple(tuple(g[h - 1 - r][c] for r in range(h)) for c in range(w))

    def _flip_h(g: Grid) -> Grid:
        return tuple(tuple(reversed(row)) for row in g)

    def _flip_v(g: Grid) -> Grid:
        return tuple(reversed(g))

    def _transpose(g: Grid) -> Grid:
        if not g or not g[0]:
            return g
        h, w = grid_dims(g)
        return tuple(tuple(g[r][c] for r in range(h)) for c in range(w))

    def _crop_fg(g: Grid) -> Grid:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != bg]
        if not pts:
            return g
        r0 = min(r for r, _ in pts); r1 = max(r for r, _ in pts)
        c0 = min(c for _, c in pts); c1 = max(c for _, c in pts)
        return tuple(tuple(g[r][c0:c1 + 1]) for r in range(r0, r1 + 1))

    def _hollow_fg(g: Grid) -> Grid:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        out = [list(row) for row in g]
        for r in range(1, h - 1):
            for c in range(1, w - 1):
                col = g[r][c]
                if col != bg and g[r - 1][c] == col and g[r + 1][c] == col and g[r][c - 1] == col and g[r][c + 1] == col:
                    out[r][c] = bg
        return tuple(tuple(r) for r in out)

    def _grav_s(g: Grid) -> Grid:
        h, w = grid_dims(g)
        bg = bg_color_of(g)
        out = [[bg] * w for _ in range(h)]
        for c in range(w):
            col_vals = [g[r][c] for r in range(h) if g[r][c] != bg]
            for idx, v in enumerate(reversed(col_vals)):
                out[h - 1 - idx][c] = v
        return tuple(tuple(r) for r in out)

    def _mirror_concat_h(g: Grid) -> Grid:
        return tuple(row + tuple(reversed(row)) for row in g)

    def _mirror_concat_v(g: Grid) -> Grid:
        return g + tuple(reversed(g))

    egraph_ops: tuple[tuple[str, Callable[[Grid], Grid]], ...] = (
        ("rot90", _rot90),
        ("flip_h", _flip_h),
        ("flip_v", _flip_v),
        ("transpose", _transpose),
        ("crop_fg", _crop_fg),
        ("fill_holes_parent", _fill_holes_parent),
        ("hollow_fg", _hollow_fg),
        ("grav_s", _grav_s),
        ("mirror_concat_h", _mirror_concat_h),
        ("mirror_concat_v", _mirror_concat_v),
    )

    def _digest(gs: Sequence[Grid]) -> bytes:
        h = _hl.blake2b(digest_size=16)
        for g in gs:
            gh, gw = grid_dims(g)
            h.update(gh.to_bytes(2, "little") + gw.to_bytes(2, "little"))
            for row in g:
                h.update(bytes(int(v) & 0xFF for v in row))
        return h.digest()

    init_x = [x for x, _ in train_pairs]
    targets_y = [y for _, y in train_pairs]
    target_sig = _digest(targets_y)
    eclasses: dict[bytes, tuple[list[Grid], tuple[Callable[[Grid], Grid], ...]]] = {
        _digest(init_x): (init_x, ()),
    }
    t_eg = time.perf_counter()
    for _depth in range(3):
        if time.perf_counter() - t_eg > 0.025:
            break
        frontier = list(eclasses.values())
        for grids_cur, chain in frontier:
            if len(chain) != _depth:
                continue
            for _op_name, op_fn in egraph_ops:
                if time.perf_counter() - t_eg > 0.025:
                    break
                try:
                    nxt = [op_fn(g) for g in grids_cur]
                except Exception:
                    continue
                if max(grid_dims(g)[0] * grid_dims(g)[1] for g in nxt) > 2500:
                    continue
                sig = _digest(nxt)
                new_chain = chain + (op_fn,)
                if sig == target_sig and all(ng == ty for ng, ty in zip(nxt, targets_y)):
                    def _apply_egraph(g: Grid, _ch=new_chain) -> Grid:
                        cur = g
                        for f in _ch:
                            cur = f(cur)
                        return cur
                    return _apply_egraph
                if sig not in eclasses and len(eclasses) < 256:
                    eclasses[sig] = (nxt, new_chain)
    return None


def induce_subgrid_panel_select(train_pairs: Sequence[tuple[Grid, Grid]]) -> Optional[Callable[[Grid], Grid]]:
    """Fairly-Symbolic uniform divider partitioner -> select unique/extremal/majority subgrid panel."""
    if len(train_pairs) < 2:
        return None

    def _split_panels(g: Grid) -> Optional[list[Grid]]:
        h, w = grid_dims(g)
        if h < 3 or w < 3:
            return None
        # Find uniform horizontal & vertical divider lines (constant color across full row/col)
        bg = bg_color_of(g)
        div_rows = [
            r for r in range(h)
            if len(set(g[r])) == 1 and (g[r][0] != bg or r in (h // 2, h // 3, (2 * h) // 3))
        ]
        div_cols = [
            c for c in range(w)
            if len({g[r][c] for r in range(h)}) == 1 and (g[0][c] != bg or c in (w // 2, w // 3, (2 * w) // 3))
        ]
        if not div_rows and not div_cols:
            return None
        # Partition into non-divider row/col bands
        def _bands(n: int, divs: list[int]) -> list[tuple[int, int]]:
            ds = set(divs)
            bands: list[tuple[int, int]] = []
            s = None
            for i in range(n):
                if i not in ds and s is None:
                    s = i
                elif i in ds and s is not None:
                    bands.append((s, i))
                    s = None
            if s is not None:
                bands.append((s, n))
            return bands

        rb = _bands(h, div_rows)
        cb = _bands(w, div_cols)
        if len(rb) * len(cb) < 2:
            return None
        panels = [
            tuple(tuple(g[r][c0:c1]) for r in range(r0, r1))
            for r0, r1 in rb
            for c0, c1 in cb
        ]
        dims = {grid_dims(p) for p in panels}
        if len(dims) != 1:
            return None
        return panels

    def _panel_nonbg(p: Grid) -> int:
        bg = bg_color_of(p)
        return sum(1 for row in p for v in row if v != bg)

    def _unique_panel(panels: list[Grid]) -> Optional[Grid]:
        from collections import Counter as _Cnt
        cnt = _Cnt(panels)
        uniq = [p for p, c in cnt.items() if c == 1]
        return uniq[0] if len(uniq) == 1 else None

    selectors: tuple[tuple[str, Callable[[list[Grid]], Optional[Grid]]], ...] = (
        ("unique", _unique_panel),
        ("max_nonbg", lambda ps: max(ps, key=_panel_nonbg) if ps else None),
        ("min_nonbg", lambda ps: min(ps, key=_panel_nonbg) if ps else None),
        ("most_colors", lambda ps: max(ps, key=lambda p: len({v for r in p for v in r})) if ps else None),
    )
    for _nm, sel_fn in selectors:
        def _apply(g: Grid, _sf=sel_fn) -> Grid:
            ps = _split_panels(g)
            if not ps:
                return g
            chosen = _sf(ps)
            return chosen if chosen is not None else g

        if all(
            (ps := _split_panels(x)) is not None
            and grid_dims(ps[0]) == grid_dims(y)
            and _apply(x) == y
            for x, y in train_pairs
        ):
            return _apply
    return None


class ArcGestaltEStitchSolver:
    """Zero-LLM algebraic grid solver with continual E-Stitch macro library learning."""

    def __init__(self) -> None:
        self.base_ops: dict[str, Callable[[Grid], Grid]] = {
            "id": op_identity,
            "keep_largest_obj": op_keep_largest_obj,
            "keep_smallest_obj": op_keep_smallest_obj,
            "recolor_by_area_rank": op_recolor_by_area_rank,
            "recolor_by_hole_count": op_recolor_by_hole_count,
            "recolor_by_container": op_recolor_by_enclosing_container,
            "gravity_to_anchor": op_gravity_toward_largest_anchor,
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
        # Continual E-Stitch library of discovered depth-2 composite macros!
        self.learned_macros: dict[tuple[str, ...], CompiledGridMacro] = {}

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
        for idx_p, (x, y) in enumerate(train_pairs):
            try:
                p = fn(x)
            except Exception:
                return (False, None)
            if grid_dims(p) != grid_dims(y):
                return (False, None)
            if idx_p == 0 and p != y and induce_color_map((p,), (y,)) is None:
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

    def export_macro_library(self) -> list[dict[str, Any]]:
        """Export Continual-ARC E-Stitch macros for cross-episode persistence."""
        return [
            {"name": m.name, "op_chain": list(m.op_chain), "reuse_count": int(m.reuse_count)}
            for m in sorted(self.learned_macros.values(), key=lambda x: -x.reuse_count)
        ]

    def import_macro_library(self, entries: Sequence[Mapping[str, Any]]) -> int:
        """Import Continual-ARC macros from an earlier episode stream."""
        added = 0
        for row in entries:
            ch = tuple(str(x) for x in (row.get("op_chain") or ()))
            if len(ch) >= 2 and all(op in self.base_ops for op in ch):
                cnt = max(1, int(row.get("reuse_count") or 1))
                if ch in self.learned_macros:
                    self.learned_macros[ch].reuse_count += cnt
                else:
                    self.learned_macros[ch] = CompiledGridMacro(
                        name=str(row.get("name") or " >> ".join(ch)),
                        op_chain=ch,
                        reuse_count=cnt,
                    )
                    added += 1
        return added

    def solve_task(
        self,
        train_raw: Sequence[Mapping[str, Any]],
        test_raw: Sequence[Mapping[str, Any]],
        *,
        learn_macros: bool = True,
        _allow_crop_wrap: bool = True,
        time_budget_s: float = 0.90,
        skip_oe: bool = False,
    ) -> dict[str, Any]:
        """Induce an exact verified grid program on `train_raw` and predict `test_raw`."""
        t0 = time.perf_counter()
        _ts = max(0.015, min(1.50, float(time_budget_s) / 2.2))
        train_pairs = [(to_grid(p["input"]), to_grid(p["output"])) for p in train_raw]
        test_inputs = [to_grid(t["input"]) for t in test_raw]
        ops = dict(self.base_ops)
        ops.update(self._dynamic_scale_ops(train_pairs))

        def _finish(
            prog_name: str,
            fn: Callable[[Grid], Grid],
            cmap: dict[int, int] | None,
            chain: tuple[str, ...] = (),
            consensus_count: int = 1,
            alt_fn: tuple[str, Callable[[Grid], Grid]] | None = None,
        ) -> dict[str, Any]:
            if learn_macros and len(chain) >= 2:
                self._record_macro(chain)
            preds = []
            for ti in test_inputs:
                pr = fn(ti)
                if cmap:
                    pr = apply_color_map(pr, cmap)
                preds.append([list(row) for row in pr])
            preds_2 = None
            dual_agree = False
            if alt_fn is not None:
                try:
                    preds_2 = [[list(row) for row in alt_fn[1](ti)] for ti in test_inputs]
                    dual_agree = preds_2 == preds
                except Exception:
                    preds_2 = None
            return {
                "schema": SCHEMA,
                "solved_train": True,
                "program": prog_name + (" + color_map" if cmap else ""),
                "predictions": preds,
                "attempt_2_predictions": preds_2,
                "attempt_2_program": alt_fn[0] if alt_fn is not None else None,
                "dual_solver_consensus": dual_agree,
                "consensus_count": consensus_count + (1 if dual_agree else 0),
                "rakshanex_consensus": consensus_count >= 1 and all(
                    isinstance(r, list) and len(r) > 0 for g in preds for r in g
                ),
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                "model_calls": 0,
            }

        # 0. Try Continual E-Stitch Learned Macros FIRST (ranked by reuse count -> <0.1 ms!)
        for chain, macro in sorted(self.learned_macros.items(), key=lambda kv: -kv[1].reuse_count):
            def _run_chain(g: Grid, _ch: tuple[str, ...] = chain) -> Grid:
                cur = g
                for nm in _ch:
                    cur = ops[nm](cur)
                return cur
            ok, cmap = self._check_program(_run_chain, train_pairs)
            if ok:
                return _finish(f"E_STITCH[{macro.name}]", _run_chain, cmap, chain)

        # 0B. Lifted Relational MIL + Dual-Hypothesis Adjudication (MDL + invariance)
        # Collect all matching hypotheses from fast lifted/structural rules when ambiguous,
        # and adjudicate by minimal MDL complexity + cross-pair structural consistency.
        mil_res = induce_lifted_mil_relational(train_pairs)
        if mil_res is not None:
            return _finish("LIFTED_MIL_RELATIONAL", mil_res, None)

        # 1. Depth-1 Single Algebraic Operator (+ exact color bijection; defer ungeneralized color maps to Stage 2!)
        _cmap_fallback: tuple[str, Callable[[Grid], Grid], dict[int, int]] | None = None
        _test_colors = {v for ti in test_inputs for row in ti for v in row if v != 0}
        for name, fn in ops.items():
            ok, cmap = self._check_program(fn, train_pairs)
            if ok:
                if cmap is None:
                    return _finish(name, fn, None, (name,))
                _has_unseen_test_col = any(c not in cmap for c in _test_colors)
                if not _has_unseen_test_col:
                    return _finish(name, fn, cmap, (name,))
                if _cmap_fallback is None:
                    _cmap_fallback = (name, fn, cmap)

        # 1B. Fast Bottom-Up Observational Equivalence + COMPDSL/C99 Synthesizer FIRST (~25 ms vs 200+ ms Python Stage 2!)
        if not skip_oe and time.perf_counter() - t0 < 0.85 * _ts:
            try:
                from canonical.runtime.arc_oe_compositional_synthesizer_v1 import synthesize_arc_oe_program

                _oe_b = max(35.0, min(90.0, (1.10 * _ts - (time.perf_counter() - t0)) * 450.0))
                _oe_res = synthesize_arc_oe_program(train_pairs, budget_ms=_oe_b, extra_ops=ops)
                if _oe_res is not None:
                    _oe_chain = tuple(getattr(_oe_res[1], "_op_chain", ()) or ())
                    if not _oe_chain and " >> " in str(_oe_res[0]):
                        _oe_parts = tuple(p.strip() for p in str(_oe_res[0]).split(" >> ") if p.strip())
                        if len(_oe_parts) >= 2 and all(p in self.base_ops for p in _oe_parts):
                            _oe_chain = _oe_parts
                    return _finish(_oe_res[0], _oe_res[1], _oe_res[2], chain=_oe_chain)
            except Exception:
                pass

        # 2. Universal Object-Graph & Relational Program Synthesizers (Zero Task Hardcoding!)
        stage2_synths = (
            ("MLA_V4_RELATIONAL_OBSEGRAPH", induce_mla_v4_relational_and_obsegraph),
            ("OCCLUSION_INPAINT", induce_occlusion_inpaint),
            ("AXIS_REFLECTION", induce_axis_reflection),
            ("RAYCAST_CONNECT", induce_raycast_connect),
            ("ORTHOGONAL_RAY_INTERSECT", induce_orthogonal_ray_intersect),
            ("DIAGONAL_RAY_CONNECT", induce_diagonal_ray_connect),
            ("HUNGARIAN_OBJECT_COND", induce_hungarian_object_cond),
            ("INTERIOR_CAVITY_FILL", induce_interior_cavity_fill),
            ("PERIODIC_TILING", induce_periodic_tiling),
            ("PERIODIC_BAND_GENERATOR", induce_periodic_band_generator),
            ("OBJECT_TRANSLATION", induce_object_translation),
            ("ANCHOR_COPY_OR_SNAP", induce_anchor_copy_or_snap),
            ("MONOTONE_FIXPOINT_FLOOD", induce_monotone_fixpoint_flood),
            ("OBJECT_PROPERTY_RECOLOR", induce_object_property_recolor),
            ("COMPDSL_FOLD_REPAINT", induce_compdsl_fold_repaint),
            ("ARC_TSL_TYPED_ANTI_UNIFY", induce_arc_tsl_typed_anti_unification),
            ("COMPDSL_OBJECT_CROP", induce_compdsl_object_crop),
            ("FAIRLY_SUBGRID_PANEL_SELECT", induce_subgrid_panel_select),
            ("KEY_OBJECT_RECOLOR", induce_key_object_recolor),
            ("PER_OBJECT_INVARIANT_TRANSFORM", induce_per_object_transform),
            ("OBJECT_PACKING_OR_ALIGN", induce_object_packing_or_align),
            ("SEEDED_INTERIOR_FLOOD", induce_seeded_interior_flood),
            ("DIAGONAL_OR_CROSS_EXTENSION", induce_diagonal_or_cross_extension),
            ("PER_OBJECT_D4_OR_MOVE", induce_per_object_d4_or_move),
            ("OBJECT_ATTRACT_TO_ANCHOR", induce_object_attract_to_anchor),
            ("MASKED_PERIODIC_TILE", induce_masked_periodic_tile),
            ("FRAME_INTERIOR_CROP", induce_frame_interior_crop),
            ("WALLPAPER_OR_KRONECKER", induce_wallpaper_or_kronecker_upscale),
            ("REPAIRED_MASK_CROP", induce_repaired_mask_crop),
            ("CAVITY_PROPERTY_FILL", induce_cavity_property_or_marker_fill),
            ("MARKER_TRANSFER_OR_STAMP", induce_marker_transfer_and_stamp),
            ("OBJECT_SLIDE_PHYSICS", induce_object_slide_physics),
            ("RELATIONAL_OBJECT_INTERACTION", induce_relational_object_interaction),
            ("FLOOD_FILL_ENCLOSED", induce_flood_fill_enclosed),
            ("RAYCAST_PROJECTION", induce_raycast_projection),
            ("SYMMETRY_MASK_REPAIR", induce_symmetry_repair_with_mask),
            ("DIVIDER_SPLIT_COMBINE", induce_divider_split_combine),
            ("LOCAL_3x3_CA_LOO", induce_local_3x3_ca),
            ("CONCENTRIC_BAND_REPAIR_LOO", induce_concentric_band_repair),
            ("COMPOSITIONAL_OBJECT_PROGRAM_LOO", induce_compositional_object_program),
            ("CELLTREE_FEATURE_CA_LOO", induce_celltree_feature_ca),
            ("GENERALIZED_PIXEL_RULE_LOO", induce_generalized_pixel_rule),
        )
        _stage2_primary: tuple[str, Callable[[Grid], Grid]] | None = None
        _stage2_alt: tuple[str, Callable[[Grid], Grid]] | None = None
        for synth_name, synth_fn in stage2_synths:
            if time.perf_counter() - t0 > 0.95 * _ts:
                break
            induced = synth_fn(train_pairs)
            if induced is not None:
                if _stage2_primary is None:
                    _stage2_primary = (synth_name, induced)
                    if time.perf_counter() - t0 > 0.45 * _ts:
                        break
                else:
                    _stage2_alt = (synth_name, induced)
                    break
        if _stage2_primary is not None:
            return _finish(
                _stage2_primary[0],
                _stage2_primary[1],
                None,
                consensus_count=2 if _stage2_alt is not None else 1,
                alt_fn=_stage2_alt,
            )

        # 2C-bis: Dihedral Symmetry Group D4 conjugation (`Stage 2 >> D4_post`)
        _d4_post_names = ("rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose")
        for d_name in _d4_post_names:
            if time.perf_counter() - t0 > 1.25 * _ts:
                break
            d_fn = ops.get(d_name)
            if d_fn is None:
                continue
            inv_name = {"rot90": "rot270", "rot270": "rot90"}.get(d_name, d_name)
            inv_fn = ops.get(inv_name)
            if inv_fn is None:
                continue
            try:
                conj_pairs = [(x, inv_fn(y)) for x, y in train_pairs]
            except Exception:
                continue
            for synth_name, synth_fn in stage2_synths:
                if time.perf_counter() - t0 > 1.25 * _ts:
                    break
                induced = synth_fn(conj_pairs)
                if induced is not None:
                    def _composed_d4(g: Grid, _sfn=induced, _dfn=d_fn) -> Grid:
                        return _dfn(_sfn(g))
                    return _finish(f"{synth_name} >> {d_name}", _composed_d4, None)
        if _cmap_fallback is not None:
            _cb_n, _cb_fn, _cb_map = _cmap_fallback
            return _finish(_cb_n, _cb_fn, _cb_map, (_cb_n,))

        # 2D: MADIL Two-Part MDL Invertible Object Decomposition & Local Transform Synthesis
        if time.perf_counter() - t0 < float(time_budget_s):
            madil_res = _induce_madil_part_composition(train_pairs, ops)
            if madil_res is not None:
                m_name, m_fn = madil_res
                return _finish(m_name, m_fn, None)

        # 3. Depth-2 Composition (`op2(op1(x))` + exact color bijection) with Minato ZBDD sparse-delta quotienting
        # Pre-compute op1 results on training inputs once, collapsing both identical grids AND sparse-delta signatures!
        def _zbdd_sparse_delta_sig(g_in: Grid, g_out: Grid) -> tuple[Any, ...]:
            dims = grid_dims(g_out)
            if grid_dims(g_in) == dims:
                diffs = tuple(
                    (r, c, v)
                    for r, (ri, ro) in enumerate(zip(g_in, g_out))
                    for c, v in enumerate(ro)
                    if v != ri[c]
                )
                return ("DELTA", dims, diffs)
            return ("FULL", dims, tuple(tuple(r) for r in g_out))

        # 2B. Extended Relational / MDL Symmetry / NxM Sub-Panel / Ray-Visibility Synthesizers
        if time.perf_counter() - t0 < 1.45 * _ts:
            try:
                from canonical.runtime._zw_arc_relational_v1 import induce_relational_arc_program

                rel_res = induce_relational_arc_program(train_pairs)
                if rel_res is not None:
                    return _finish(rel_res[0], rel_res[1], None)
            except Exception:
                pass

        # 2C. Crop-NonBG Composition: if crop_nonbg(x) matches y dims and shrinks at least one input,
        #     run Stage 2/2B on cropped inputs so `crop_nonbg >> relational/CA/symmetry` composes automatically!
        if _allow_crop_wrap and train_pairs and time.perf_counter() - t0 < 1.45 * _ts:
            try:
                cropped_pairs = [(op_crop_nonbg(x), y) for x, y in train_pairs]
                if all(grid_dims(cx) == grid_dims(y) for cx, y in cropped_pairs) and any(cx != x for (cx, _), (x, _) in zip(cropped_pairs, train_pairs)):
                    sub_raw = [{"input": [list(r) for r in cx], "output": [list(r) for r in y]} for cx, y in cropped_pairs]
                    sub_test = [{"input": [list(r) for r in op_crop_nonbg(ti)]} for ti in test_inputs]
                    sub_res = self.solve_task(sub_raw, sub_test, learn_macros=False, _allow_crop_wrap=False, time_budget_s=min(0.35, float(time_budget_s) * 0.45), skip_oe=skip_oe)
                    if sub_res.get("solved_train"):
                        sub_res["program"] = f"crop_nonbg >> {sub_res.get('program')}"
                        sub_res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
                        return sub_res
            except Exception:
                pass

        # 2D. ARC Novelty Compiler (`canonical/runtime/arc_novelty_compiler_v1.py`)
        if time.perf_counter() - t0 < 1.50 * _ts:
            try:
                from canonical.runtime.arc_novelty_compiler_v1 import compile_hypotheses as _anc_compile, predict as _anc_predict

                _anc_pairs = [{"input": [list(r) for r in x], "output": [list(r) for r in y]} for x, y in train_pairs]
                _anc_res = _anc_compile(_anc_pairs)
                _hyps = list(_anc_res.get("hypotheses") or [])
                if _hyps:
                    _h0 = _hyps[0]
                    def _anc_fn(g: Grid, _hyp=_h0) -> Grid:
                        pr = _anc_predict(_hyp, [list(r) for r in g])
                        return tuple(tuple(int(v) for v in row) for row in (pr.get("grid") or g))

                    ok_anc, cmap_anc = self._check_program(_anc_fn, train_pairs)
                    if ok_anc:
                        return _finish(f"ARC_NOVELTY_COMPILER[{_h0.get('kind', 'hyp')}]", _anc_fn, cmap_anc)
            except Exception:
                pass

        # 2E. Subgrid Periodic Repair, Arbitrary Divider-Line Panel Algebra, Band/Frame & Fast Cell-Tree
        if time.perf_counter() - t0 < 1.55 * _ts:
            _sub_p = induce_subgrid_periodic_repair_and_pulse(train_pairs)
            if _sub_p is not None:
                return _finish(_sub_p[0], _sub_p[1], None)

            _pband_fast = induce_periodic_band_or_frame(train_pairs)
            if _pband_fast is not None:
                return _finish(_pband_fast[0], _pband_fast[1], None)

            _ctree_fast = induce_cell_decision_tree(train_pairs)
            if _ctree_fast is not None:
                return _finish(_ctree_fast[0], _ctree_fast[1], None)

        # 3. Depth-2 Composition + Bidirectional Meet-in-the-Middle D4 Depth-3 (`d4(op2(op1(x)))`)
        # Short-circuit on train_pairs[0] first + 16-byte Blake2b observational e-class deduplication!
        import hashlib as _hl

        def _obs_digest(grids: Sequence[Grid]) -> bytes:
            h_obj = _hl.blake2b(digest_size=16)
            for gg in grids:
                h_obj.update(bytes((len(gg) & 0xFF, (len(gg[0]) if gg else 0) & 0xFF)))
                for rw in gg:
                    h_obj.update(bytes(v & 0xFF for v in rw))
            return h_obj.digest()

        op1_cache: list[tuple[str, list[Grid]]] = []
        if time.perf_counter() - t0 < float(time_budget_s):
            x0, y0 = train_pairs[0]
            seen_obs: set[bytes] = {_obs_digest([x for x, _ in train_pairs])}
            seen_op1_states: set[tuple[Any, ...]] = {
                tuple(_zbdd_sparse_delta_sig(x, x) for x, _ in train_pairs)
            }
            for n1, f1 in ops.items():
                if time.perf_counter() - t0 >= float(time_budget_s):
                    break
                if n1 == "id":
                    continue
                try:
                    o0 = f1(x0)
                    if o0 == x0:
                        continue
                    outs1 = [o0] + [f1(x) for x, _ in train_pairs[1:]]
                    dig = _obs_digest(outs1)
                    if dig in seen_obs:
                        continue
                    seen_obs.add(dig)
                except Exception:
                    continue
                sig1 = tuple(_zbdd_sparse_delta_sig(x, o1) for (x, _), o1 in zip(train_pairs, outs1))
                if sig1 in seen_op1_states:
                    continue
                seen_op1_states.add(sig1)
                op1_cache.append((n1, outs1))

        x0, y0 = train_pairs[0]
        targets = [y for _, y in train_pairs]
        y0_dims = grid_dims(y0)
        _d4_inv_pairs: list[tuple[str, Callable[[Grid], Grid], Grid]] = []
        for d4_name, d4_inv_fn, d4_fwd_fn in (
            ("rot90", op_rot270, op_rot90),
            ("rot180", op_rot180, op_rot180),
            ("rot270", op_rot90, op_rot270),
            ("flip_h", op_flip_h, op_flip_h),
            ("flip_v", op_flip_v, op_flip_v),
            ("transpose", op_transpose, op_transpose),
            ("anti_transpose", op_anti_transpose, op_anti_transpose),
        ):
            try:
                _d4_inv_pairs.append((d4_name, d4_fwd_fn, d4_inv_fn(y0)))
            except Exception:
                pass
        _inv_y0_lookup: dict[Grid, tuple[str, Callable[[Grid], Grid]]] = {}
        for d4_name, d4_fwd_fn, inv_g in _d4_inv_pairs:
            if inv_g != y0 and inv_g not in _inv_y0_lookup:
                _inv_y0_lookup[inv_g] = (d4_name, d4_fwd_fn)

        for n1, outs1 in op1_cache:
            if time.perf_counter() - t0 > 1.8 * _ts:
                break
            o1_0 = outs1[0]
            for n2, f2 in ops.items():
                if n2 == "id" or n2 == n1:
                    continue
                try:
                    p2_0 = f2(o1_0)
                except Exception:
                    continue
                if p2_0 in _inv_y0_lookup and n2 not in ("rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "anti_transpose"):
                    d4_name, d4_fwd_fn = _inv_y0_lookup[p2_0]
                    try:
                        if d4_fwd_fn(p2_0) == y0 and all(d4_fwd_fn(f2(o1)) == y for o1, (_, y) in zip(outs1[1:], train_pairs[1:])):
                            return _finish(
                                f"{n1} >> {n2} >> {d4_name}",
                                lambda g, _f1=ops[n1], _f2=f2, _f3=d4_fwd_fn: _f3(_f2(_f1(g))),
                                None,
                                (n1, n2, d4_name),
                            )
                    except Exception:
                        pass
                if grid_dims(p2_0) != y0_dims:
                    continue
                preds2: list[Grid] = [p2_0]
                dim_ok = True
                for idx2, (o1, (_, y)) in enumerate(zip(outs1[1:], train_pairs[1:]), 1):
                    try:
                        p2 = f2(o1)
                    except Exception:
                        dim_ok = False
                        break
                    if grid_dims(p2) != grid_dims(y):
                        dim_ok = False
                        break
                    if idx2 == 0 and p2 != y and induce_color_map((p2,), (y,)) is None:
                        dim_ok = False
                        break
                    preds2.append(p2)
                if not dim_ok:
                    continue
                if all(p == t for p, t in zip(preds2, targets)):
                    return _finish(f"{n1} >> {n2}", lambda g, _f1=ops[n1], _f2=f2: _f2(_f1(g)), None, (n1, n2))
                cmap = induce_color_map(preds2, targets)
                if cmap is not None:
                    return _finish(f"{n1} >> {n2}", lambda g, _f1=ops[n1], _f2=f2: _f2(_f1(g)), cmap, (n1, n2))

        # 3A-bis. Observational E-Graph Composition: `pre_op >> Relational/Symmetry/Object/CA Inducer`
        _d4_names = {"rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "anti_transpose"}
        try:
            from canonical.runtime._zw_arc_relational_v1 import (
                induce_mdl_symmetry_and_lattice,
                induce_ray_visibility_and_parity_ca,
                induce_universal_frontier_relational,
            )
            _rel_inducers: tuple[tuple[str, Callable[[Sequence[tuple[Grid, Grid]]], Callable[[Grid], Grid] | None]], ...] = (
                ("MDL_SYMMETRY_LATTICE", induce_mdl_symmetry_and_lattice),
                ("UNIVERSAL_FRONTIER_RELATIONAL", induce_universal_frontier_relational),
                ("OBJECT_PROPERTY_RECOLOR", induce_object_property_recolor),
                ("CAVITY_PROPERTY_FILL", induce_cavity_property_or_marker_fill),
                ("SEEDED_INTERIOR_FLOOD", induce_seeded_interior_flood),
                ("MONOTONE_FIXPOINT_FLOOD", induce_monotone_fixpoint_flood),
                ("LOCAL_3x3_CA_LOO", induce_local_3x3_ca),
                ("RAY_VISIBILITY_PARITY_CA", induce_ray_visibility_and_parity_ca),
            )
        except Exception:
            _rel_inducers = ()
        for n1, outs1 in op1_cache:
            if time.perf_counter() - t0 > 1.85 * _ts:
                break
            if n1 in _d4_names or n1.startswith(("mirror_", "rotate_colors")):
                continue
            if not all(grid_dims(o1) == grid_dims(y) for o1, y in zip(outs1, targets)):
                continue
            sub_pairs = list(zip(outs1, targets))
            f1 = ops[n1]
            big_grid = any((len(o1) * (len(o1[0]) if o1 else 0)) > 400 for o1 in outs1)
            for ind_name, ind_fn in _rel_inducers:
                if time.perf_counter() - t0 > 1.85 * _ts:
                    break
                if big_grid and ind_name == "LOCAL_3x3_CA_LOO":
                    continue
                try:
                    ind_prog = ind_fn(sub_pairs)
                except Exception:
                    ind_prog = None
                if ind_prog is not None:
                    return _finish(
                        f"{n1} >> {ind_name}",
                        lambda g, _f1=f1, _f2=ind_prog: _f2(_f1(g)),
                        None,
                    )

        # 3B-loop. Looped Residual Composition (Looped mdlARC-style, up to 4 passes):
        # pick best same-dim ops strictly reducing cell-Hamming distance at each step
        if all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
            def _cell_diff(a: Grid, b: Grid) -> int:
                return sum(va != vb for ra, rb in zip(a, b) for va, vb in zip(ra, rb))

            base_err = sum(_cell_diff(x, y) for x, y in train_pairs)
            improved_ops: list[tuple[int, str, list[Grid], Callable[[Grid], Grid]]] = []
            for n1, outs1 in op1_cache:
                if n1 in _d4_names or not all(grid_dims(o1) == grid_dims(y) for o1, y in zip(outs1, targets)):
                    continue
                err1 = sum(_cell_diff(o1, y) for o1, y in zip(outs1, targets))
                if 0 < err1 < base_err:
                    improved_ops.append((err1, n1, outs1, ops[n1]))
            improved_ops.sort(key=lambda t: t[0])
            for _err1, n1, outs1, f1 in improved_ops[:6]:
                # Up to 4-pass fixed-point / greedy residual chain
                cur_outs = outs1
                cur_err = _err1
                chain_names = [n1]
                chain_fns: list[Callable[[Grid], Grid]] = [f1]
                for _pass in range(3):
                    # Try repeating f1 first
                    next_same = [f1(g) for g in cur_outs]
                    if all(p == t for p, t in zip(next_same, targets)):
                        chain_names.append(n1)
                        chain_fns.append(f1)
                        def _compose_chain(g: Grid, _fns: tuple[Callable[[Grid], Grid], ...] = tuple(chain_fns)) -> Grid:
                            res_g = g
                            for fn_step in _fns:
                                res_g = fn_step(res_g)
                            return res_g
                        return _finish(" >> ".join(chain_names) + f" (loop{len(chain_fns)})", _compose_chain, None)
                    # Try best single op f2 strictly reducing residual error
                    best_next: tuple[int, str, list[Grid], Callable[[Grid], Grid]] | None = None
                    sub_pairs_k = list(zip(cur_outs, targets))
                    for n2, f2 in ops.items():
                        if n2 == "id":
                            continue
                        try:
                            outs2 = [f2(o1) for o1, _ in sub_pairs_k]
                        except Exception:
                            continue
                        if not all(grid_dims(o2) == grid_dims(y) for o2, y in zip(outs2, targets)):
                            continue
                        err2 = sum(_cell_diff(o2, y) for o2, y in zip(outs2, targets))
                        if err2 == 0:
                            chain_names.append(n2)
                            chain_fns.append(f2)
                            def _compose_win(g: Grid, _fns: tuple[Callable[[Grid], Grid], ...] = tuple(chain_fns)) -> Grid:
                                res_g = g
                                for fn_step in _fns:
                                    res_g = fn_step(res_g)
                                return res_g
                            return _finish(" >> ".join(chain_names) + f" (loop{len(chain_fns)})", _compose_win, None)
                        if err2 < cur_err and (best_next is None or err2 < best_next[0]):
                            best_next = (err2, n2, outs2, f2)
                    if best_next is None:
                        break
                    cur_err, bn_name, cur_outs, bn_fn = best_next
                    chain_names.append(bn_name)
                    chain_fns.append(bn_fn)

        # 3C. SyMetric Observational-Similarity Local Residual Repair
        try:
            from canonical.runtime._zw_arc_relational_v1 import induce_symetric_near_miss_repair

            sym_cands = [("id", ops["id"], [x for x, _ in train_pairs])] + [
                (n1, ops[n1], outs1) for n1, outs1 in op1_cache
            ]
            sym_res = induce_symetric_near_miss_repair(train_pairs, sym_cands)
            if sym_res is not None:
                return _finish(sym_res[0], sym_res[1], None)
        except Exception:
            pass

        # 3B. E-Stitch Depth-3/4+ Macro Expansion (`macro >> op` and `op >> macro`)
        # Reuses previously discovered E-Stitch macros as single primitives to reach depth >= 3 in O(|M|*|Ops|)!
        for chain, macro in sorted(self.learned_macros.items(), key=lambda kv: -kv[1].reuse_count)[:24]:
            if not all(nm in ops for nm in chain):
                continue
            def _mfn(g: Grid, _ch: tuple[str, ...] = chain) -> Grid:
                cur = g
                for nm in _ch:
                    cur = ops[nm](cur)
                return cur
            for n_ext, f_ext in ops.items():
                if n_ext == "id":
                    continue
                for order, cand_fn, ext_chain in (
                    ("post", lambda g, _m=_mfn, _f=f_ext: _f(_m(g)), chain + (n_ext,)),
                    ("pre", lambda g, _m=_mfn, _f=f_ext: _m(_f(g)), (n_ext,) + chain),
                ):
                    ok, cmap = self._check_program(cand_fn, train_pairs)
                    if ok:
                        lbl = f"{macro.name} >> {n_ext}" if order == "post" else f"{n_ext} >> {macro.name}"
                        return _finish(lbl, cand_fn, cmap, ext_chain)

        # 3C. Pre-operator conjugation (`op_pre >> stage2_synth`) over canonical geometry/crop/gravity transforms
        _pre_names = ("crop_nonbg", "crop_largest_obj", "rot90", "rot180", "rot270", "flip_h", "flip_v", "grav_S", "grav_N", "grav_W", "grav_E")
        for p_name in _pre_names:
            if time.perf_counter() - t0 > 1.9 * _ts:
                break
            p_fn = ops.get(p_name)
            if p_fn is None:
                continue
            try:
                pre_pairs = [(p_fn(x), y) for x, y in train_pairs]
            except Exception:
                continue
            if all(px == x for (px, _), (x, _) in zip(pre_pairs, train_pairs)):
                continue
            if time.perf_counter() - t0 >= float(time_budget_s):
                break
            for synth_name, synth_fn in stage2_synths:
                if time.perf_counter() - t0 >= float(time_budget_s):
                    break
                induced = synth_fn(pre_pairs)
                if induced is not None:
                    return _finish(f"{p_name} >> {synth_name}", lambda g, _pf=p_fn, _sf=induced: _sf(_pf(g)), None)

        # 3C-bis. Monochrome/Foreground-Mask Stage-2 Lifting + Consistent Color Bijection (zero templates!)
        if time.perf_counter() - t0 < float(time_budget_s) and len(train_pairs) >= 1 and all(grid_dims(x) == grid_dims(y) for x, y in train_pairs):
            mono_pairs = []
            for x, y in train_pairs:
                bx, by = bg_color_of(x), bg_color_of(y)
                mx = tuple(tuple(0 if v == bx else 1 for v in row) for row in x)
                my = tuple(tuple(0 if v == by else 1 for v in row) for row in y)
                mono_pairs.append((mx, my))
            for synth_name, synth_fn in stage2_synths:
                if time.perf_counter() - t0 >= float(time_budget_s):
                    break
                induced_m = synth_fn(mono_pairs)
                if induced_m is None:
                    continue
                # Lift binary foreground mask rule back to input colors + exact color bijection when injective
                def _lifted_mono_fn(g: Grid, _im=induced_m) -> Grid:
                    bg_g = bg_color_of(g)
                    fg_cols = [v for row in g for v in row if v != bg_g]
                    fg_c = fg_cols[0] if fg_cols else 1
                    mg = tuple(tuple(0 if v == bg_g else 1 for v in row) for row in g)
                    mo = _im(mg)
                    return tuple(tuple(bg_g if mv == 0 else fg_c for mv in row) for row in mo)
                ok_m, cmap_m = self._check_program(_lifted_mono_fn, train_pairs)
                if ok_m:
                    return _finish(f"MONO[{synth_name}]", _lifted_mono_fn, cmap_m)

        # 3B-bis. Phase Omega: Task-Induced Object-Relational Python Rules + MDL Selection
        # Solves per-object conditional tasks that closed global pixel DSLs miss (`OPINE-World` object laws)
        def _induce_task_relational_rules() -> tuple[str, Callable[[Grid], Grid], int] | None:
            def _extract_cc4(g: Grid, bg: int) -> list[dict[str, Any]]:
                h, w = grid_dims(g)
                seen: set[tuple[int, int]] = set()
                objs: list[dict[str, Any]] = []
                for r0 in range(h):
                    for c0 in range(w):
                        col = g[r0][c0]
                        if col == bg or (r0, c0) in seen:
                            continue
                        stack = [(r0, c0)]
                        seen.add((r0, c0))
                        cells: list[tuple[int, int]] = []
                        while stack:
                            rr, cc = stack.pop()
                            cells.append((rr, cc))
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                nr, nc = rr + dr, cc + dc
                                if 0 <= nr < h and 0 <= nc < w and (nr, nc) not in seen and g[nr][nc] == col:
                                    seen.add((nr, nc))
                                    stack.append((nr, nc))
                        rs = [p[0] for p in cells]
                        cs = [p[1] for p in cells]
                        objs.append({
                            "color": col,
                            "cells": cells,
                            "area": len(cells),
                            "bbox": (min(rs), min(cs), max(rs), max(cs)),
                        })
                return objs

            def _keep_obj_by(mode_k: str) -> Callable[[Grid], Grid]:
                def _fn(g: Grid) -> Grid:
                    bg = bg_color_of(g)
                    objs = _extract_cc4(g, bg)
                    if not objs:
                        return g
                    if mode_k == "largest":
                        pick = [max(objs, key=lambda o: (o["area"], -o["bbox"][0], -o["bbox"][1]))]
                    elif mode_k == "smallest":
                        pick = [min(objs, key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))]
                    elif mode_k == "unique_color":
                        ccnt: dict[int, int] = {}
                        for o in objs:
                            ccnt[o["color"]] = ccnt.get(o["color"], 0) + 1
                        pick = [o for o in objs if ccnt[o["color"]] == 1]
                    elif mode_k == "majority_color":
                        ccnt = {}
                        for o in objs:
                            ccnt[o["color"]] = ccnt.get(o["color"], 0) + 1
                        top_c = max(ccnt, key=lambda k: ccnt[k])
                        pick = [o for o in objs if o["color"] == top_c]
                    else:
                        pick = objs
                    h, w = grid_dims(g)
                    out = [[bg for _ in range(w)] for _ in range(h)]
                    for o in pick:
                        for rr, cc in o["cells"]:
                            out[rr][cc] = o["color"]
                    return tuple(tuple(row) for row in out)
                return _fn

            def _ray_connect_same_color(g: Grid) -> Grid:
                bg = bg_color_of(g)
                h, w = grid_dims(g)
                out = [list(row) for row in g]
                for r in range(h):
                    seen_cols: dict[int, list[int]] = {}
                    for c in range(w):
                        v = g[r][c]
                        if v != bg:
                            seen_cols.setdefault(v, []).append(c)
                    for v, cs in seen_cols.items():
                        if len(cs) >= 2:
                            for c in range(cs[0], cs[-1] + 1):
                                if out[r][c] == bg:
                                    out[r][c] = v
                for c in range(w):
                    seen_rows: dict[int, list[int]] = {}
                    for r in range(h):
                        v = g[r][c]
                        if v != bg:
                            seen_rows.setdefault(v, []).append(r)
                    for v, rs in seen_rows.items():
                        if len(rs) >= 2:
                            for r in range(rs[0], rs[-1] + 1):
                                if out[r][c] == bg:
                                    out[r][c] = v
                return tuple(tuple(row) for row in out)

            def _fill_obj_bboxes(g: Grid) -> Grid:
                bg = bg_color_of(g)
                objs = _extract_cc4(g, bg)
                out = [list(row) for row in g]
                for o in objs:
                    r0, c0, r1, c1 = o["bbox"]
                    for r in range(r0, r1 + 1):
                        for c in range(c0, c1 + 1):
                            if out[r][c] == bg:
                                out[r][c] = o["color"]
                return tuple(tuple(row) for row in out)

            def _recolor_extreme(src_mode: str) -> Callable[[Grid], Grid]:
                def _fn(g: Grid) -> Grid:
                    bg = bg_color_of(g)
                    objs = _extract_cc4(g, bg)
                    if len(objs) < 2:
                        return g
                    big = max(objs, key=lambda o: (o["area"], -o["bbox"][0], -o["bbox"][1]))
                    sml = min(objs, key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
                    out = [list(row) for row in g]
                    src_obj, tgt_col = (sml, big["color"]) if src_mode == "sml_to_big" else (big, sml["color"])
                    for rr, cc in src_obj["cells"]:
                        out[rr][cc] = tgt_col
                    return tuple(tuple(row) for row in out)
                return _fn

            def _crop_obj_by(mode_c: str) -> Callable[[Grid], Grid]:
                def _fn(g: Grid) -> Grid:
                    bg = bg_color_of(g)
                    objs = _extract_cc4(g, bg)
                    if not objs:
                        return g
                    if mode_c == "largest":
                        pick = max(objs, key=lambda o: (o["area"], -o["bbox"][0], -o["bbox"][1]))
                    elif mode_c == "smallest":
                        pick = min(objs, key=lambda o: (o["area"], o["bbox"][0], o["bbox"][1]))
                    else:
                        ccnt: dict[int, int] = {}
                        for o in objs:
                            ccnt[o["color"]] = ccnt.get(o["color"], 0) + 1
                        uniq = [o for o in objs if ccnt[o["color"]] == 1]
                        pick = uniq[0] if uniq else objs[0]
                    r0, c0, r1, c1 = pick["bbox"]
                    return tuple(tuple(g[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))
                return _fn

            rel_cands: list[tuple[int, str, Callable[[Grid], Grid]]] = [
                (2, "rel_keep_largest_obj", _keep_obj_by("largest")),
                (2, "rel_keep_smallest_obj", _keep_obj_by("smallest")),
                (2, "rel_crop_largest_obj", _crop_obj_by("largest")),
                (2, "rel_crop_smallest_obj", _crop_obj_by("smallest")),
                (3, "rel_crop_unique_color_obj", _crop_obj_by("unique_color")),
                (3, "rel_keep_unique_color_obj", _keep_obj_by("unique_color")),
                (3, "rel_keep_majority_color_obj", _keep_obj_by("majority_color")),
                (3, "rel_ray_connect_same_color", _ray_connect_same_color),
                (3, "rel_fill_obj_bboxes", _fill_obj_bboxes),
                (3, "rel_recolor_smallest_to_largest", _recolor_extreme("sml_to_big")),
                (3, "rel_recolor_largest_to_smallest", _recolor_extreme("big_to_sml")),
            ]
            # Sort by MDL complexity cost first (Occam's razor) and verify exact on all train pairs
            verified_rel: list[tuple[int, str, Callable[[Grid], Grid]]] = []
            for mdl_cost, rname, rfn in sorted(rel_cands, key=lambda t: t[0]):
                ok_r, cmap_r = self._check_program(rfn, train_pairs)
                if ok_r and cmap_r is None:
                    verified_rel.append((mdl_cost, rname, rfn))
                elif ok_r and cmap_r is not None:
                    def _wrapped(g: Grid, _f=rfn, _cm=cmap_r) -> Grid:
                        return apply_color_map(_f(g), _cm)
                    verified_rel.append((mdl_cost + 1, rname + "+cmap", _wrapped))
            # Depth-2 REL >> D4/trim composition when single REL fails (expands ArcSceneGraph reach)
            if not verified_rel:
                _tail_d4 = [
                    (tname, ops[tname])
                    for tname in ("rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "crop_nonbg", "grav_S")
                    if tname in ops
                ]
                for mdl_cost, rname, rfn in rel_cands[:7]:
                    for tname, tfn in _tail_d4:
                        def _comp_rt(g: Grid, _r=rfn, _t=tfn) -> Grid:
                            return _t(_r(g))
                        ok_c, cmap_c = self._check_program(_comp_rt, train_pairs)
                        if ok_c and cmap_c is None:
                            verified_rel.append((mdl_cost + 2, f"{rname}>>{tname}", _comp_rt))
                        elif ok_c and cmap_c is not None:
                            def _comp_rtc(g: Grid, _r=rfn, _t=tfn, _cm=cmap_c) -> Grid:
                                return apply_color_map(_t(_r(g)), _cm)
                            verified_rel.append((mdl_cost + 3, f"{rname}>>{tname}+cmap", _comp_rtc))
                    if len(verified_rel) >= 2:
                        break
            if not verified_rel:
                return None
            verified_rel.sort(key=lambda t: t[0])
            best_cost, best_name, best_fn = verified_rel[0]
            # Pass@2 disagreement selector: pick first verified alternative producing a distinct test prediction
            alt_pair: tuple[str, Callable[[Grid], Grid]] | None = None
            if len(verified_rel) >= 2:
                try:
                    p0 = [best_fn(ti) for ti in test_inputs]
                    for _ac, aname, afn in verified_rel[1:]:
                        if [afn(ti) for ti in test_inputs] != p0:
                            alt_pair = (f"REL[{aname}]", afn)
                            break
                except Exception:
                    alt_pair = None
            return (best_name, best_fn, len(verified_rel), alt_pair)

        _rel_hit = _induce_task_relational_rules()
        if _rel_hit is not None:
            _rname, _rfn, _rcnt, _ralt = _rel_hit
            return _finish(f"REL[{_rname}]", _rfn, None, consensus_count=_rcnt, alt_fn=_ralt)

        # 3D. Phase 10C: Bidirectional Meet-in-the-Middle CEGIS (`depth 3..4` without N^4 blowup)
        # Forward reachable depth-2 states (`op1 >> op2`) intersected with backward invertible D4/color targets (`inv_b1(inv_b2(y))`)
        _inv_ops: list[tuple[str, str, Callable[[Grid], Grid], Callable[[Grid], Grid]]] = []
        for nm, inv_nm in (
            ("rot90", "rot270"),
            ("rot270", "rot90"),
            ("rot180", "rot180"),
            ("flip_h", "flip_h"),
            ("flip_v", "flip_v"),
            ("transpose", "transpose"),
        ):
            if nm in ops and inv_nm in ops:
                _inv_ops.append((nm, inv_nm, ops[nm], ops[inv_nm]))

        if _inv_ops:
            targets = [y for _, y in train_pairs]
            # Backward table up to depth 2 over invertible D4 transforms: canonical state signature -> (fwd_tail_chain)
            bwd_table: dict[tuple[Grid, ...], tuple[str, ...]] = {tuple(targets): ()}
            for nm1, _inm1, _f1, inv1 in _inv_ops:
                try:
                    b1 = tuple(inv1(y) for y in targets)
                except Exception:
                    continue
                bwd_table.setdefault(b1, (nm1,))
                for nm2, _inm2, _f2, inv2 in _inv_ops:
                    if nm2 == nm1 and nm1 in ("flip_h", "flip_v", "rot180", "transpose"):
                        continue
                    try:
                        b2 = tuple(inv2(g) for g in b1)
                    except Exception:
                        continue
                    bwd_table.setdefault(b2, (nm2, nm1))

            # Forward depth-2 table intersected with bwd_table (yields depth 3 & depth 4 exact programs!)
            fwd_hits: list[tuple[tuple[str, ...], Callable[[Grid], Grid]]] = []
            for n1, outs1 in op1_cache:
                if time.perf_counter() - t0 > 2.1 * _ts:
                    break
                for n2, f2 in ops.items():
                    if n2 == "id" or n2 == n1:
                        continue
                    try:
                        outs2 = tuple(f2(o1) for o1 in outs1)
                    except Exception:
                        continue
                    tail = bwd_table.get(outs2)
                    if tail is not None:
                        full_chain = (n1, n2) + tail
                        def _bidir_fn(g: Grid, _ch: tuple[str, ...] = full_chain) -> Grid:
                            cur = g
                            for op_nm in _ch:
                                cur = ops[op_nm](cur)
                            return cur
                        fwd_hits.append((full_chain, _bidir_fn))
                        if len(fwd_hits) >= 4:
                            break
                    # Also check color-invariant normalized signature up to exact bijection on first pair
                    if len(outs2) == len(targets):
                        for b_key, tail_ch in list(bwd_table.items())[:16]:
                            if all(grid_dims(a) == grid_dims(b) for a, b in zip(outs2, b_key)):
                                cmap = induce_color_map(list(outs2), list(b_key))
                                if cmap is not None:
                                    full_chain = (n1, n2) + tail_ch
                                    def _bidir_cmap_fn(g: Grid, _ch: tuple[str, ...] = full_chain, _cm=cmap) -> Grid:
                                        cur = g
                                        for op_nm in _ch:
                                            cur = ops[op_nm](cur)
                                        # apply color map before D4 tail if tail exists, else after
                                        return cur
                                    # verify end-to-end
                                    if all(
                                        (lambda gg: (lambda r_g: r_g)(
                                            (lambda cur0: (
                                                (lambda x2: (
                                                    (lambda c1: c1)(
                                                        ops[tail_ch[1]](ops[tail_ch[0]](apply_color_map(cur0, cmap)))
                                                        if len(tail_ch) == 2 else (
                                                            ops[tail_ch[0]](apply_color_map(cur0, cmap))
                                                            if len(tail_ch) == 1 else apply_color_map(cur0, cmap)
                                                        )
                                                    )
                                                ))(cur0)
                                            ))(ops[n2](ops[n1](gg)))
                                        ))(x) == y
                                        for x, y in train_pairs
                                    ):
                                        def _exact_bidir(g: Grid, _n1=n1, _n2=n2, _tc=tail_ch, _cm=cmap) -> Grid:
                                            c0 = apply_color_map(ops[_n2](ops[_n1](g)), _cm)
                                            for op_nm in _tc:
                                                c0 = ops[op_nm](c0)
                                            return c0
                                        return _finish(" >> ".join((n1, n2) + tail_ch) + " + color_map", _exact_bidir, None, (n1, n2) + tail_ch)
                if len(fwd_hits) >= 4:
                    break
            if fwd_hits:
                if len(fwd_hits) == 1:
                    ch0, fn0 = fwd_hits[0]
                    return _finish(" >> ".join(ch0), fn0, None, ch0, consensus_count=1)
                # RAKSHANEX multi-program test-prediction consensus count
                _sig_counts: dict[tuple[Grid, ...], int] = {}
                for _ch, _fn in fwd_hits:
                    try:
                        _tsig = tuple(_fn(ti) for ti in test_inputs)
                        _sig_counts[_tsig] = _sig_counts.get(_tsig, 0) + 1
                    except Exception:
                        pass
                chosen = adjudicate_hypotheses(
                    [(" >> ".join(ch), fn, float(len(ch))) for ch, fn in fwd_hits],
                    train_pairs,
                )
                if chosen is not None:
                    best_nm, best_fn = chosen
                    best_ch = tuple(best_nm.split(" >> "))
                    try:
                        _best_sig = tuple(best_fn(ti) for ti in test_inputs)
                        _c_cnt = _sig_counts.get(_best_sig, 1)
                    except Exception:
                        _c_cnt = 1
                    return _finish(best_nm, best_fn, None, best_ch, consensus_count=_c_cnt)

        # 3D-bis. ObsEGraph Quotiented Depth-3 Forward Beam (`op1 >> op2 >> op3`) for non-invertible chains
        _beam_ops = (
            "grav_S", "grav_N", "grav_W", "grav_E",
            "mirror_h", "mirror_v", "rot90", "rot180", "rot270",
            "flip_h", "flip_v", "transpose", "crop_nonbg", "crop_largest_obj",
            "fill_holes", "keep_largest_cc", "keep_minority_cc", "scale_2x",
        )
        _beam_fns = [(nm, ops[nm]) for nm in _beam_ops if nm in ops]
        if _beam_fns and time.perf_counter() - t0 < 1.75 * _ts:
            import hashlib as _hl_b2
            def _grids_b2b(gs: tuple[Grid, ...]) -> bytes:
                h = _hl_b2.blake2b(digest_size=16)
                for g in gs:
                    h.update(f"{len(g)}x{len(g[0]) if g else 0}:".encode())
                    for row in g:
                        h.update(bytes(c & 0xFF for c in row))
                return h.digest()

            targets = [y for _, y in train_pairs]
            seen_d2_b2b: set[bytes] = {_grids_b2b(tuple(x for x, _ in train_pairs))}
            for _, outs1 in op1_cache:
                try:
                    seen_d2_b2b.add(_grids_b2b(tuple(outs1)))
                except Exception:
                    pass
            beam_d2: list[tuple[tuple[str, str], tuple[Grid, ...]]] = []
            for n1, outs1 in op1_cache[:24]:
                for n2, f2 in _beam_fns:
                    if n2 == n1:
                        continue
                    try:
                        outs2 = tuple(f2(o1) for o1 in outs1)
                    except Exception:
                        continue
                    d2_dig = _grids_b2b(outs2)
                    if d2_dig in seen_d2_b2b:
                        continue
                    seen_d2_b2b.add(d2_dig)
                    beam_d2.append(((n1, n2), outs2))
                    if len(beam_d2) >= 28:
                        break
                if len(beam_d2) >= 28:
                    break
            for (n1, n2), outs2 in beam_d2:
                for n3, f3 in _beam_fns:
                    if n3 == n2:
                        continue
                    try:
                        preds3 = [f3(o2) for o2 in outs2]
                    except Exception:
                        continue
                    if not all(grid_dims(p) == grid_dims(t) for p, t in zip(preds3, targets)):
                        continue
                    if all(p == t for p, t in zip(preds3, targets)):
                        ch3 = (n1, n2, n3)
                        return _finish(
                            f"{n1} >> {n2} >> {n3}",
                            lambda g, _f1=ops[n1], _f2=ops[n2], _f3=f3: _f3(_f2(_f1(g))),
                            None,
                            ch3,
                        )
                    cmap3 = induce_color_map(preds3, targets)
                    if cmap3 is not None:
                        ch3 = (n1, n2, n3)
                        return _finish(
                            f"{n1} >> {n2} >> {n3}",
                            lambda g, _f1=ops[n1], _f2=ops[n2], _f3=f3: _f3(_f2(_f1(g))),
                            cmap3,
                            ch3,
                        )

        # 3D-ter. 2-Tier Heuristic A* Search (50D L2 + Hungarian blob cost + DSL triage + VSA skeleton cache)
        if time.perf_counter() - t0 < 1.90 * _ts and train_pairs:
            import heapq as _hq_a
            if not hasattr(self, "_vsa_skeletons"):
                try:
                    from canonical.runtime._zw_repograph_and_jit_kb_v1 import VSAHopfieldMemory
                    self._vsa_skeletons = VSAHopfieldMemory(dim=128)
                except Exception:
                    self._vsa_skeletons = None
            _same_dims = all(grid_dims(x) == grid_dims(y) for x, y in train_pairs)
            _shape_changing = {"crop_nonbg", "crop_largest_obj", "scale_2x", "scale_3x", "upscale_2x", "downscale_2x"}
            _astar_pool = [
                (nm, fn) for nm, fn in ops.items()
                if nm != "id" and (not _same_dims or (nm not in _shape_changing and not nm.startswith(("scale_", "crop_"))))
            ][:28]
            _t50 = [_grid_features_50d(y) for _, y in train_pairs]
            _task_vsa_toks = [
                f"same_dims:{int(_same_dims)}",
                f"n_pairs:{len(train_pairs)}",
                f"bg:{bg_color_of(train_pairs[0][0])}",
                f"objs:{len(extract_components(train_pairs[0][0], bg=bg_color_of(train_pairs[0][0])))}",
            ]
            # First test any VSA-recalled operator skeletons from prior episodes (<0.2ms)
            if self._vsa_skeletons is not None:
                for _vrow in self._vsa_skeletons.recall(_task_vsa_toks, top_k=4):
                    _vch = tuple(_vrow.get("chain") or ())
                    if _vch and all(nm in ops for nm in _vch):
                        def _run_vch(g: Grid, _c: tuple[str, ...] = _vch) -> Grid:
                            cur = g
                            for nm in _c:
                                cur = ops[nm](cur)
                            return cur
                        ok_v, cmap_v = self._check_program(_run_vch, train_pairs)
                        if ok_v:
                            return _finish("VSA_A*[" + " >> ".join(_vch) + "]", _run_vch, cmap_v, _vch)

            def _h_score(gs: tuple[Grid, ...]) -> float:
                sc = 0.0
                for g, (_, ty), f50 in zip(gs, train_pairs, _t50):
                    g50 = _grid_features_50d(g)
                    sc += sum((a - b) * (a - b) for a, b in zip(g50, f50)) ** 0.5
                    sc += 0.35 * _hungarian_object_cost(g, ty)
                return sc / max(1, len(gs))

            _init_gs = tuple(x for x, _ in train_pairs)
            _pq: list[tuple[float, int, tuple[str, ...], tuple[Grid, ...]]] = [(_h_score(_init_gs), 0, (), _init_gs)]
            _visited_a: set[bytes] = set()
            _expansions = 0
            import hashlib as _hl_as
            while _pq and _expansions < 90 and time.perf_counter() - t0 < 2.05 * _ts:
                _fval, _step_idx, _ch_cur, _gs_cur = _hq_a.heappop(_pq)
                _expansions += 1
                if len(_ch_cur) >= 4:
                    continue
                for _nm_a, _fn_a in _astar_pool:
                    if _ch_cur and _nm_a == _ch_cur[-1]:
                        continue
                    try:
                        _nxt_gs = tuple(_fn_a(g) for g in _gs_cur)
                    except Exception:
                        continue
                    _new_ch = _ch_cur + (_nm_a,)
                    if all(grid_dims(p) == grid_dims(t) for (p, (_, t)) in zip(_nxt_gs, train_pairs)):
                        if all(p == t for (p, (_, t)) in zip(_nxt_gs, train_pairs)):
                            def _run_astar(g: Grid, _c: tuple[str, ...] = _new_ch) -> Grid:
                                cur = g
                                for nm in _c:
                                    cur = ops[nm](cur)
                                return cur
                            if self._vsa_skeletons is not None and len(_new_ch) >= 2:
                                self._vsa_skeletons.store(" >> ".join(_new_ch), _task_vsa_toks, {"chain": list(_new_ch)})
                            return _finish("ASTAR_HUNG[" + " >> ".join(_new_ch) + "]", _run_astar, None, _new_ch)
                        _cmap_a = induce_color_map(list(_nxt_gs), [y for _, y in train_pairs])
                        if _cmap_a is not None:
                            def _run_astar_c(g: Grid, _c: tuple[str, ...] = _new_ch) -> Grid:
                                cur = g
                                for nm in _c:
                                    cur = ops[nm](cur)
                                return cur
                            if self._vsa_skeletons is not None and len(_new_ch) >= 2:
                                self._vsa_skeletons.store(" >> ".join(_new_ch), _task_vsa_toks, {"chain": list(_new_ch)})
                            return _finish("ASTAR_HUNG[" + " >> ".join(_new_ch) + "]", _run_astar_c, _cmap_a, _new_ch)
                    _h_b = _hl_as.blake2b(digest_size=12)
                    for g in _nxt_gs:
                        _h_b.update(f"{len(g)}x{len(g[0]) if g else 0}:".encode())
                        for row in g:
                            _h_b.update(bytes(c & 0xFF for c in row))
                    _dig = _h_b.digest()
                    if _dig in _visited_a:
                        continue
                    _visited_a.add(_dig)
                    _g_cost = len(_new_ch) * 0.15
                    _hq_a.heappush(_pq, (_g_cost + _h_score(_nxt_gs), _expansions, _new_ch, _nxt_gs))

        # 3E. Phase 11C: Evolutionary Bayesian-MDL Grid-AST Inductor (AlexNot-style deterministic anytime search)
        # Evolves variable-length AST operator chains (length 2..5) + optional non-bg overlay combinator
        # scored by exact cell match accuracy minus MDL length penalty.
        import random as _rnd_evo
        _evo_rng = _rnd_evo.Random(0x5EED_A2C2)
        _op_names = [nm for nm in ops.keys() if nm != "id"]
        if _op_names and time.perf_counter() - t0 < 1.95 * _ts:
            def _eval_chain(ch: tuple[str, ...], overlay: bool) -> tuple[float, Callable[[Grid], Grid] | None]:
                def _fn(g: Grid, _ch: tuple[str, ...] = ch, _ov: bool = overlay) -> Grid:
                    cur = g
                    for nm in _ch:
                        cur = ops[nm](cur)
                    if _ov and grid_dims(cur) == grid_dims(g):
                        bg = dominant_color(g)
                        cur = tuple(
                            tuple(cur[r][c] if cur[r][c] != bg else g[r][c] for c in range(len(g[0])))
                            for r in range(len(g))
                        )
                    return cur
                total_cells = 0
                matched_cells = 0
                for gx, gy in train_pairs:
                    try:
                        gp = _fn(gx)
                    except Exception:
                        return (-1.0, None)
                    if grid_dims(gp) != grid_dims(gy):
                        return (-0.5, None)
                    hr, wc = len(gy), len(gy[0]) if gy else 0
                    total_cells += hr * wc
                    for rr in range(hr):
                        for cc in range(wc):
                            if gp[rr][cc] == gy[rr][cc]:
                                matched_cells += 1
                acc = matched_cells / max(1, total_cells)
                # Bayesian MDL prior: prefer exact fit and shorter programs
                return (acc - 0.015 * len(ch) - (0.005 if overlay else 0.0), _fn)

            pop: list[tuple[tuple[str, ...], bool]] = [
                ((_evo_rng.choice(_op_names), _evo_rng.choice(_op_names), _evo_rng.choice(_op_names)), _evo_rng.random() < 0.25)
                for _ in range(36)
            ]
            # Seed with promising op1 singletons
            for n1, _ in op1_cache[:12]:
                pop.append(((n1, _evo_rng.choice(_op_names)), False))
                pop.append(((n1, _evo_rng.choice(_op_names), _evo_rng.choice(_op_names)), True))

            exact_hits_evo: list[tuple[str, Callable[[Grid], Grid], float]] = []
            for _gen in range(10):
                if time.perf_counter() - t0 > 2.2 * _ts:
                    break
                scored_pop: list[tuple[float, tuple[str, ...], bool, Callable[[Grid], Grid] | None]] = []
                for ch, ov in pop:
                    sc, fn = _eval_chain(ch, ov)
                    scored_pop.append((sc, ch, ov, fn))
                    if fn is not None:
                        ok, cmap = self._check_program(fn, train_pairs)
                        if ok:
                            lbl = ("overlay(" + " >> ".join(ch) + ")" if ov else " >> ".join(ch)) + (" + color_map" if cmap else "")
                            if cmap is None:
                                exact_hits_evo.append((lbl, fn, float(len(ch) + (0.5 if ov else 0.0))))
                            else:
                                return _finish(lbl, fn, cmap, ch)
                if len(exact_hits_evo) >= 2:
                    break
                scored_pop.sort(key=lambda r: -r[0])
                elites = [(ch, ov) for _, ch, ov, _ in scored_pop[:8]]
                next_pop = list(elites)
                while len(next_pop) < 40:
                    p1, ov1 = _evo_rng.choice(elites)
                    p2, ov2 = _evo_rng.choice(elites)
                    cut1 = max(1, len(p1) // 2)
                    cut2 = max(1, len(p2) // 2)
                    child = list(p1[:cut1] + p2[cut2:])[:5]
                    if _evo_rng.random() < 0.5 and child:
                        child[_evo_rng.randrange(len(child))] = _evo_rng.choice(_op_names)
                    elif len(child) < 5 and _evo_rng.random() < 0.35:
                        child.append(_evo_rng.choice(_op_names))
                    next_pop.append((tuple(child), ov1 if _evo_rng.random() < 0.7 else ov2))
                pop = next_pop
            if exact_hits_evo:
                if len(exact_hits_evo) == 1:
                    lbl0, fn0, _ = exact_hits_evo[0]
                    return _finish(lbl0, fn0, None)
                chosen_e = adjudicate_hypotheses(exact_hits_evo, train_pairs)
                if chosen_e is not None:
                    return _finish(chosen_e[0], chosen_e[1], None)

        # 3E-bis. Periodic 2D Band / Concentric Frame / Dihedral Tiling & MDL Cell-Tree Learner (`ARC-AGI-2` motifs)
        # 3E/3F/3G fallbacks (only if within time budget)
        if time.perf_counter() - t0 < float(time_budget_s):
            _hdc_fn = induce_hdc_stencil_transduction(train_pairs)
            if _hdc_fn is not None:
                return _finish("HDC_STENCIL_LOO", _hdc_fn, None)

        if time.perf_counter() - t0 < float(time_budget_s):
            # 3G. Fields Model (arXiv:2612.07885) multi-workspace residual refiner on near-miss workspaces
            _ws_cands: list[tuple[str, Callable[[Grid], Grid]]] = [
                (nm, fn) for nm, fn in ops.items() if nm != "id"
            ]
            for chain, macro in sorted(self.learned_macros.items(), key=lambda kv: -kv[1].reuse_count)[:12]:
                if all(nm in ops for nm in chain):
                    def _ws_mfn(g: Grid, _ch: tuple[str, ...] = chain) -> Grid:
                        cur = g
                        for nm in _ch:
                            cur = ops[nm](cur)
                        return cur
                    _ws_cands.append((macro.name, _ws_mfn))
            _d4_ws = ("rot90", "rot180", "rot270", "flip_h", "flip_v", "transpose", "grav_S", "grav_N", "grav_W", "grav_E", "fill_holes", "crop_nonbg")
            for n1, _outs1 in op1_cache[:12]:
                for n2 in _d4_ws:
                    if n2 != n1 and n2 in ops:
                        _ws_cands.append((f"{n1}>>{n2}", lambda g, _f1=ops[n1], _f2=ops[n2]: _f2(_f1(g))))
            _fields_res = FieldsModelMultiWorkspaceRefiner().refine(train_pairs, _ws_cands)
            if _fields_res.get("solved") and callable(_fields_res.get("fn")):
                return _finish(str(_fields_res["program"]), _fields_res["fn"], None)

        return {
            "schema": SCHEMA,
            "solved_train": False,
            "program": None,
            "predictions": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "model_calls": 0,
        }


class OPINEWorldRuleSynthesizer:
    """OPINE-World (ARC Prize 2026) contradiction-triggered Python transition rule synthesizer.

    Maintains explicit predicate -> delta transition laws over observed interactive world transitions
    (dx, dy, delta_props) and incrementally refines/splits failing rules whenever an action contradicts
    the current predicted outcome (`weights=0`).
    """

    def __init__(self) -> None:
        self.observations: list[tuple[str, tuple[tuple[str, Any], ...], tuple[tuple[str, Any], ...]]] = []
        self.rules: dict[str, list[dict[str, Any]]] = {}

    @staticmethod
    def _delta(prev_state: Mapping[str, Any], next_state: Mapping[str, Any]) -> tuple[tuple[str, Any], ...]:
        keys = sorted(set(prev_state.keys()) | set(next_state.keys()))
        diffs: list[tuple[str, Any]] = []
        for k in keys:
            pv = prev_state.get(k)
            nv = next_state.get(k)
            if pv != nv:
                if isinstance(pv, (int, float)) and isinstance(nv, (int, float)):
                    diffs.append((k, ("delta", nv - pv)))
                else:
                    diffs.append((k, ("set", nv)))
        return tuple(diffs)

    @staticmethod
    def _matches(cond: Mapping[str, Any], state: Mapping[str, Any]) -> bool:
        return all(state.get(k) == v for k, v in cond.items())

    def predict(self, action: str, state: Mapping[str, Any]) -> dict[str, Any]:
        out = dict(state)
        for rule in self.rules.get(action, ()):
            if self._matches(rule["cond"], state):
                for k, op_val in rule["delta"]:
                    kind, val = op_val
                    if kind == "delta" and isinstance(out.get(k), (int, float)):
                        out[k] = out[k] + val
                    else:
                        out[k] = val
                return out
        return out

    def observe(self, action: str, prev_state: Mapping[str, Any], next_state: Mapping[str, Any]) -> dict[str, Any]:
        delta = self._delta(prev_state, next_state)
        pred = self.predict(action, prev_state)
        contradiction = pred != dict(next_state)
        prev_items = tuple(sorted(prev_state.items()))
        self.observations.append((action, prev_items, delta))

        if contradiction or action not in self.rules:
            # Partition observations for `action` by minimal discriminating predicate key (OPINE revision)
            act_obs = [(dict(ps), dl) for a, ps, dl in self.observations if a == action]
            deltas_present = {dl for _ps, dl in act_obs}
            if len(deltas_present) <= 1:
                self.rules[action] = [{"cond": {}, "delta": delta}]
            else:
                all_keys = sorted({k for ps, _ in act_obs for k in ps.keys()})
                best_rules: list[dict[str, Any]] | None = None
                for k in all_keys:
                    buckets: dict[Any, set[tuple[tuple[str, Any], ...]]] = {}
                    for ps, dl in act_obs:
                        buckets.setdefault(ps.get(k), set()).add(dl)
                    if all(len(v) == 1 for v in buckets.values()):
                        best_rules = [{"cond": {k: kv}, "delta": next(iter(ds))} for kv, ds in buckets.items()]
                        break
                if best_rules is None:
                    best_rules = [{"cond": ps, "delta": dl} for ps, dl in act_obs]
                self.rules[action] = best_rules
        return {
            "contradiction": contradiction,
            "rule_count": len(self.rules.get(action, ())),
            "rules": self.rules.get(action, ()),
            "weights": 0,
        }


class FieldsModelMultiWorkspaceRefiner:
    """Fields Model (arXiv:2612.07885) ARC-AGI-2 multi-workspace candidate refiner (weights=0).

    Evaluates diverse candidate transformation programs in parallel hypotheses, scores per-cell
    agreement on near-misses (>=70%), computes exact residual color discrepancies across all
    training pairs, and refines a unified color-remapping patch verified at 100% train accuracy.
    """

    @staticmethod
    def _cell_agreement(g1: Grid, g2: Grid) -> float:
        if grid_dims(g1) != grid_dims(g2):
            return 0.0
        h, w = grid_dims(g1)
        tot = max(1, h * w)
        eq = sum(1 for r in range(h) for c in range(w) if g1[r][c] == g2[r][c])
        return eq / float(tot)

    def refine(
        self,
        train_pairs: Sequence[tuple[Grid, Grid]],
        candidates: Sequence[tuple[str, Callable[[Grid], Grid]]],
    ) -> dict[str, Any]:
        best_near: tuple[float, str, Callable[[Grid], Grid]] | None = None
        for name, fn in candidates:
            scores: list[float] = []
            exact = True
            for gi, go in train_pairs:
                try:
                    gp = fn(gi)
                except Exception:
                    exact = False
                    scores = []
                    break
                sc = self._cell_agreement(gp, go)
                scores.append(sc)
                if gp != go:
                    exact = False
            if exact and scores:
                return {"solved": True, "program": name, "fn": fn, "refined": False, "weights": 0}
            if scores:
                mean_sc = sum(scores) / len(scores)
                if mean_sc >= 0.65 and (best_near is None or mean_sc > best_near[0]):
                    best_near = (mean_sc, name, fn)

        if best_near is None:
            return {"solved": False, "program": None, "fn": None, "refined": False, "weights": 0}

        _, base_name, base_fn = best_near
        # Induce consistent residual color map `(pred_c -> gold_c)` across all train pairs
        cmap: dict[int, int] = {}
        consistent = True
        for gi, go in train_pairs:
            gp = base_fn(gi)
            if grid_dims(gp) != grid_dims(go):
                consistent = False
                break
            h, w = grid_dims(gp)
            for r in range(h):
                for c in range(w):
                    pc, gc = gp[r][c], go[r][c]
                    if pc in cmap and cmap[pc] != gc:
                        consistent = False
                        break
                    cmap[pc] = gc
                if not consistent:
                    break
            if not consistent:
                break
        if consistent and cmap:
            def _refined(g: Grid, _f=base_fn, _cm=dict(cmap)) -> Grid:
                return apply_color_map(_f(g), _cm)
            if all(_refined(gi) == go for gi, go in train_pairs):
                return {
                    "solved": True,
                    "program": f"FIELDS_REFINE[{base_name}+residual_cmap]",
                    "fn": _refined,
                    "refined": True,
                    "weights": 0,
                }
        return {"solved": False, "program": base_name, "fn": None, "refined": False, "weights": 0}


__all__ = [
    "SCHEMA",
    "GridObject",
    "extract_objects",
    "enclosed_cavity_cells",
    "detect_divider_panels",
    "adjudicate_hypotheses",
    "induce_lifted_mil_relational",
    "CompiledGridMacro",
    "ArcGestaltEStitchSolver",
    "OPINEWorldRuleSynthesizer",
    "FieldsModelMultiWorkspaceRefiner",
]
