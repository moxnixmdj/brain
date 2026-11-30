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
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "brain.arc_gestalt_estitch_organ.v1"

Grid = tuple[tuple[int, ...], ...]


def to_grid(raw: Sequence[Sequence[int]]) -> Grid:
    return tuple(tuple(int(v) for v in row) for row in raw)


def grid_dims(g: Grid) -> tuple[int, int]:
    return (len(g), len(g[0]) if g else 0)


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


def extract_objects(g: Grid, *, bg: int | None = None, conn8: bool = False, same_color: bool = True) -> list[GridObject]:
    """Segment connected components with bounding boxes, color counts, and enclosed-hole counts."""
    h, w = grid_dims(g)
    if h == 0 or w == 0:
        return []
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
    return objs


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
    for seed_c in common:
        for conn8 in (False, True):
            for paint_same in (True, False):
                # Infer fill color if paint_same=False
                fill_cands = [seed_c] if paint_same else sorted({
                    y[r][c] for x, y in train_pairs for r in range(len(x)) for c in range(len(x[0]))
                    if x[r][c] == bg_color_of(x) and y[r][c] != x[r][c]
                })[:3]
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

    def solve_task(
        self,
        train_raw: Sequence[Mapping[str, Any]],
        test_raw: Sequence[Mapping[str, Any]],
        *,
        learn_macros: bool = True,
    ) -> dict[str, Any]:
        """Induce an exact verified grid program on `train_raw` and predict `test_raw`."""
        t0 = time.perf_counter()
        train_pairs = [(to_grid(p["input"]), to_grid(p["output"])) for p in train_raw]
        test_inputs = [to_grid(t["input"]) for t in test_raw]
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

        # 1. Depth-1 Single Algebraic Operator (+ exact color bijection)
        for name, fn in ops.items():
            ok, cmap = self._check_program(fn, train_pairs)
            if ok:
                return _finish(name, fn, cmap, (name,))

        # 2. Universal Object-Graph & Relational Program Synthesizers (Zero Task Hardcoding!)
        for synth_name, synth_fn in (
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
        ):
            induced = synth_fn(train_pairs)
            if induced is not None:
                return _finish(synth_name, induced, None)

        # 3. Depth-2 Composition (`op2(op1(x))` + exact color bijection)
        # Pre-compute op1 results on training inputs once for speed!
        op1_cache: list[tuple[str, list[Grid]]] = []
        for n1, f1 in ops.items():
            if n1 == "id":
                continue
            try:
                outs1 = [f1(x) for x, _ in train_pairs]
            except Exception:
                continue
            # Skip no-op transforms
            if all(o == x for o, (x, _) in zip(outs1, train_pairs)):
                continue
            op1_cache.append((n1, outs1))

        # Prune op2 candidates to fast dimension-compatible subset
        for n1, outs1 in op1_cache:
            for n2, f2 in ops.items():
                if n2 == "id" or n2 == n1:
                    continue
                preds2: list[Grid] = []
                dim_ok = True
                for o1, (_, y) in zip(outs1, train_pairs):
                    try:
                        p2 = f2(o1)
                    except Exception:
                        dim_ok = False
                        break
                    if grid_dims(p2) != grid_dims(y):
                        dim_ok = False
                        break
                    preds2.append(p2)
                if not dim_ok:
                    continue
                targets = [y for _, y in train_pairs]
                if all(p == t for p, t in zip(preds2, targets)):
                    return _finish(f"{n1} >> {n2}", lambda g, _f1=ops[n1], _f2=f2: _f2(_f1(g)), None, (n1, n2))
                cmap = induce_color_map(preds2, targets)
                if cmap is not None:
                    return _finish(f"{n1} >> {n2}", lambda g, _f1=ops[n1], _f2=f2: _f2(_f1(g)), cmap, (n1, n2))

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
    "CompiledGridMacro",
    "ArcGestaltEStitchSolver",
]
