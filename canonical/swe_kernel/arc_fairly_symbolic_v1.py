"""Pure C99 `FairlySymbolic`-style Co-Evolved Multigraph ARC Solver Wrapper (0 weights, 0 `-lm`).

Lazily compiles `canonical/swe_kernel/_arc_fairly_symbolic.c` with `gcc -O3 -shared -fPIC`
into `/tmp/brain_arc_fs_<sha256[:16]>.so` (never commits compiled `.so` artifacts into Git)
and returns up to 2 distinct train-exact test predictions (`pass@2`) ranked by MDL cost.
Gracefully degrades to `{"solved_train": False, "solutions": [], "backend": "unavailable"}`
if no C compiler is present.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

MAX_DIM = 30
MAX_CELLS = 900
MAX_PAIRS = 12
MAX_TEST = 8
MAX_SOLS = 2
NAME_STRIDE = 128

_C_SRC = Path(__file__).with_name("_arc_fairly_symbolic.c")
_LIB_LOCK = threading.Lock()
_CACHED_LIB: Optional[ctypes.CDLL] = None
_CACHED_SHA: str = ""
_BUILD_ERR: str = ""


def _load_lib() -> Optional[ctypes.CDLL]:
    global _CACHED_LIB, _CACHED_SHA, _BUILD_ERR
    if not _C_SRC.exists():
        _BUILD_ERR = "missing_c_source"
        return None
    raw = _C_SRC.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()[:16]
    with _LIB_LOCK:
        if _CACHED_LIB is not None and _CACHED_SHA == sha:
            return _CACHED_LIB
        so_path = Path(tempfile.gettempdir()) / f"brain_arc_fs_{sha}.so"
        if not so_path.exists():
            cc = shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")
            if not cc:
                _BUILD_ERR = "no_c_compiler"
                return None
            tmp_so = Path(tempfile.gettempdir()) / f"brain_arc_fs_{sha}_{os.getpid()}.tmp.so"
            cmd = [cc, "-O2", "-std=c99", "-shared", "-fPIC", str(_C_SRC), "-o", str(tmp_so)]
            try:
                cp = subprocess.run(cmd, capture_output=True, text=True, timeout=60.0)
                if cp.returncode != 0:
                    _BUILD_ERR = (cp.stderr or cp.stdout or "compile_failed")[:400]
                    try:
                        tmp_so.unlink(missing_ok=True)
                    except OSError:
                        pass
                    return None
                os.replace(tmp_so, so_path)
            except Exception as exc:
                _BUILD_ERR = f"{type(exc).__name__}: {exc}"[:400]
                return None
        try:
            lib = ctypes.CDLL(str(so_path))
            lib.arc_fs_solve_task.argtypes = [
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_uint8),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_uint8),
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_uint8),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_uint8),
                ctypes.POINTER(ctypes.c_int),
                ctypes.c_char_p,
                ctypes.c_int,
            ]
            lib.arc_fs_solve_task.restype = ctypes.c_int
            if hasattr(lib, "arc_fs_reset_bigram_prior"):
                lib.arc_fs_reset_bigram_prior.argtypes = []
                lib.arc_fs_reset_bigram_prior.restype = None
            if hasattr(lib, "arc_fs_set_bigram_prior"):
                lib.arc_fs_set_bigram_prior.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
                lib.arc_fs_set_bigram_prior.restype = None
            _CACHED_LIB = lib
            _CACHED_SHA = sha
            _BUILD_ERR = ""
            return lib
        except Exception as exc:
            _BUILD_ERR = f"dlopen:{type(exc).__name__}: {exc}"[:400]
            return None


def _pack_grids(grids: Sequence[Sequence[Sequence[int]]], cap: int) -> Optional[tuple]:
    n = len(grids)
    if n <= 0 or n > cap:
        return None
    hs = (ctypes.c_int * n)()
    ws = (ctypes.c_int * n)()
    buf = (ctypes.c_uint8 * (n * MAX_CELLS))()
    for gi, g in enumerate(grids):
        h = len(g)
        if h <= 0 or h > MAX_DIM:
            return None
        w = len(g[0])
        if w <= 0 or w > MAX_DIM:
            return None
        hs[gi] = h
        ws[gi] = w
        base = gi * MAX_CELLS
        for r in range(h):
            row = g[r]
            if len(row) != w:
                return None
            rb = base + r * w
            for c in range(w):
                v = int(row[c])
                buf[rb + c] = v if 0 <= v <= 9 else 0
    return hs, ws, buf


def solve_arc_task_c99(
    train_pairs: Sequence[Mapping[str, Any]],
    test_inputs: Sequence[Mapping[str, Any]],
    *,
    budget_ms: int = 600,
) -> Dict[str, Any]:
    """Run C99 `FairlySymbolic` solver on one ARC task; returns up to 2 train-exact solutions."""
    t0 = time.perf_counter()
    lib = _load_lib()
    if lib is None:
        return {
            "solved_train": False,
            "solutions": [],
            "predictions": [],
            "backend": "unavailable",
            "error": _BUILD_ERR,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "weights": 0,
        }
    tr_in = [p["input"] for p in train_pairs]
    tr_out = [p["output"] for p in train_pairs]
    te_in = [p["input"] if isinstance(p, Mapping) else p for p in test_inputs]
    pk_ti = _pack_grids(tr_in, MAX_PAIRS)
    pk_to = _pack_grids(tr_out, MAX_PAIRS)
    pk_te = _pack_grids(te_in, MAX_TEST)
    if pk_ti is None or pk_to is None or pk_te is None:
        return {
            "solved_train": False,
            "solutions": [],
            "predictions": [],
            "backend": "c99",
            "error": "grid_dim_out_of_bounds",
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "weights": 0,
        }
    nt = len(te_in)
    out_h = (ctypes.c_int * (MAX_SOLS * nt))()
    out_w = (ctypes.c_int * (MAX_SOLS * nt))()
    out_buf = (ctypes.c_uint8 * (MAX_SOLS * nt * MAX_CELLS))()
    out_costs = (ctypes.c_int * MAX_SOLS)()
    out_names = ctypes.create_string_buffer(MAX_SOLS * NAME_STRIDE)

    nsols = int(
        lib.arc_fs_solve_task(
            len(tr_in),
            pk_ti[0], pk_ti[1], pk_ti[2],
            pk_to[0], pk_to[1], pk_to[2],
            nt,
            pk_te[0], pk_te[1], pk_te[2],
            out_h, out_w, out_buf,
            out_costs, out_names,
            int(max(20, budget_ms)),
        )
    )
    sols: List[Dict[str, Any]] = []
    raw_names = out_names.raw
    for si in range(max(0, min(MAX_SOLS, nsols))):
        nm_bytes = raw_names[si * NAME_STRIDE : (si + 1) * NAME_STRIDE].split(b"\x00", 1)[0]
        nm = nm_bytes.decode("ascii", errors="replace")
        preds: List[List[List[int]]] = []
        valid = True
        for ti in range(nt):
            idx = si * nt + ti
            h = int(out_h[idx])
            w = int(out_w[idx])
            if not (1 <= h <= MAX_DIM and 1 <= w <= MAX_DIM):
                valid = False
                break
            base = idx * MAX_CELLS
            g = [
                [int(out_buf[base + r * w + c]) for c in range(w)]
                for r in range(h)
            ]
            preds.append(g)
        if valid:
            sols.append({
                "program": nm,
                "mdl_cost": int(out_costs[si]),
                "predictions": preds,
            })
    return {
        "solved_train": bool(sols),
        "solutions": sols,
        "predictions": sols[0]["predictions"] if sols else [],
        "backend": "c99",
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "weights": 0,
    }


def reset_arc_bigram_prior() -> bool:
    """Zero out the discrete C99 GraphTM-style op-bigram prior table."""
    lib = _load_lib()
    if lib is None or not hasattr(lib, "arc_fs_reset_bigram_prior"):
        return False
    lib.arc_fs_reset_bigram_prior()
    return True


def _extract_op_sequence(program_name: str) -> List[int]:
    """Parse sequential base-op IDs (`op<N>`) from a C99 program string (zero regex)."""
    text = str(program_name or "")
    if text.startswith("w6lut:"):
        text = text[6:]
    ops: List[int] = []
    for tok in text.split("|"):
        t = tok.strip()
        if t.startswith("op"):
            digits = []
            for ch in t[2:]:
                if "0" <= ch <= "9":
                    digits.append(ch)
                else:
                    break
            if digits:
                val = int("".join(digits))
                if 0 <= val < 96:
                    ops.append(val)
    return ops


def induce_object_conditional_and_band_generator(
    train_pairs: Sequence[tuple],
    *,
    bg_color: Optional[int] = None,
) -> Optional[Any]:
    """Example-parameterized object-conditional local edits + 2D periodic band completion."""
    if not train_pairs:
        return None

    def _dims(g):
        return (len(g), len(g[0]) if g else 0)

    def _bg(g):
        if bg_color is not None:
            return bg_color
        counts: Dict[int, int] = {}
        for row in g:
            for v in row:
                counts[v] = counts.get(v, 0) + 1
        return max(counts, key=counts.get) if counts else 0

    def _comp_cells(g, bg: int) -> List[List[tuple]]:
        h, w = _dims(g)
        vis = [[False] * w for _ in range(h)]
        comps: List[List[tuple]] = []
        for r in range(h):
            for c in range(w):
                v0 = g[r][c]
                if v0 == bg or vis[r][c]:
                    continue
                q = [(r, c)]
                vis[r][c] = True
                i = 0
                while i < len(q):
                    cr, cc = q[i]
                    i += 1
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] == v0:
                            vis[nr][nc] = True
                            q.append((nr, nc))
                comps.append(q)
        return comps

    if all(_dims(x) == _dims(y) for x, y in train_pairs):
        preds = ("is_largest", "is_smallest", "has_hole", "is_solid", "touches_border", "is_square")

        def _obj_feats(g):
            h, w = _dims(g)
            bg = _bg(g)
            comps = _comp_cells(g, bg)
            feats: List[Dict[str, Any]] = []
            areas = [len(cs) for cs in comps]
            max_a = max(areas) if areas else 0
            min_a = min(areas) if areas else 0
            for cs in comps:
                cset = set(cs)
                rs = [r for r, _ in cs]
                cs_x = [c for _, c in cs]
                r0, r1, c0, c1 = min(rs), max(rs), min(cs_x), max(cs_x)
                bh, bw = r1 - r0 + 1, c1 - c0 + 1
                outer_bg = set()
                q_h = []
                for rr in range(r0, r1 + 1):
                    for cc in (c0, c1):
                        if (rr, cc) not in cset and (rr, cc) not in outer_bg:
                            outer_bg.add((rr, cc))
                            q_h.append((rr, cc))
                for cc in range(c0, c1 + 1):
                    for rr in (r0, r1):
                        if (rr, cc) not in cset and (rr, cc) not in outer_bg:
                            outer_bg.add((rr, cc))
                            q_h.append((rr, cc))
                while q_h:
                    qr, qc = q_h.pop()
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = qr + dr, qc + dc
                        if r0 <= nr <= r1 and c0 <= nc <= c1 and (nr, nc) not in cset and (nr, nc) not in outer_bg:
                            outer_bg.add((nr, nc))
                            q_h.append((nr, nc))
                holes = [
                    (rr, cc)
                    for rr in range(r0, r1 + 1)
                    for cc in range(c0, c1 + 1)
                    if (rr, cc) not in cset and (rr, cc) not in outer_bg
                ]
                feats.append({
                    "cells": cs,
                    "holes": holes,
                    "is_largest": len(cs) == max_a and areas.count(max_a) == 1,
                    "is_smallest": len(cs) == min_a and areas.count(min_a) == 1,
                    "has_hole": len(holes) > 0,
                    "is_solid": len(holes) == 0,
                    "touches_border": r0 == 0 or c0 == 0 or r1 == h - 1 or c1 == w - 1,
                    "is_square": bh == bw and len(cs) == bh * bw,
                })
            return bg, feats

        for pred in preds:
            for op_kind in ("recolor", "fill_holes", "erase"):
                inferred_col: Optional[int] = None
                possible = True
                for x, y in train_pairs:
                    bg, feats = _obj_feats(x)
                    matched = [f for f in feats if f[pred]]
                    if not matched:
                        continue
                    for f in matched:
                        pts = f["holes"] if op_kind == "fill_holes" else f["cells"]
                        if not pts:
                            continue
                        cols = {y[r][c] for r, c in pts}
                        if len(cols) != 1:
                            possible = False
                            break
                        cval = bg if op_kind == "erase" else next(iter(cols))
                        if inferred_col is None:
                            inferred_col = cval
                        elif inferred_col != cval:
                            possible = False
                            break
                    if not possible:
                        break
                if not possible or inferred_col is None:
                    continue

                def _apply_obj_cond(g, _p: str = pred, _op: str = op_kind, _col: int = inferred_col):
                    bg, feats = _obj_feats(g)
                    out = [list(r) for r in g]
                    for f in feats:
                        if not f[_p]:
                            continue
                        pts = f["holes"] if _op == "fill_holes" else f["cells"]
                        target_c = bg if _op == "erase" else _col
                        for r, c in pts:
                            out[r][c] = target_c
                    return tuple(tuple(r) for r in out)

                if all(_apply_obj_cond(x) == y for x, y in train_pairs):
                    return _apply_obj_cond

        def _complete_2d_period(g):
            h, w = _dims(g)
            bg = _bg(g)
            for pr in range(1, max(2, h // 2 + 1)):
                for pc in range(1, max(2, w // 2 + 1)):
                    if pr == 1 and pc == 1:
                        continue
                    tile: Dict[tuple, int] = {}
                    ok = True
                    for r in range(h):
                        for c in range(w):
                            v = g[r][c]
                            if v == bg:
                                continue
                            key = (r % pr, c % pc)
                            if key in tile and tile[key] != v:
                                ok = False
                                break
                            tile[key] = v
                        if not ok:
                            break
                    if ok and len(tile) >= 2:
                        return tuple(tuple(tile.get((r % pr, c % pc), bg) for c in range(w)) for r in range(h))
            return g

        if all(_complete_2d_period(x) == y for x, y in train_pairs):
            return _complete_2d_period

        # Object 8-neighbor outline painting with an inferred border color
        for r_col_cands in (sorted({v for _, y in train_pairs for row in y for v in row})[:5],):
            for out_c in r_col_cands:
                def _outline_objs(g, _oc: int = out_c):
                    h, w = _dims(g)
                    bg = _bg(g)
                    out = [list(r) for r in g]
                    for r in range(h):
                        for c in range(w):
                            if g[r][c] == bg:
                                if any(
                                    0 <= r + dr < h and 0 <= c + dc < w and g[r + dr][c + dc] != bg
                                    for dr in (-1, 0, 1)
                                    for dc in (-1, 0, 1)
                                    if (dr or dc)
                                ):
                                    out[r][c] = _oc
                    return tuple(tuple(r) for r in out)

                if all(_outline_objs(x) == y for x, y in train_pairs):
                    return _outline_objs

        # Directional object gravity / slide-to-collision along N/S/E/W
        for dr_g, dc_g in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            def _slide_gravity(g, _dr: int = dr_g, _dc: int = dc_g):
                h, w = _dims(g)
                bg = _bg(g)
                cur = [list(r) for r in g]
                moved = True
                while moved:
                    moved = False
                    r_rng = range(h - 1, -1, -1) if _dr > 0 else range(h)
                    c_rng = range(w - 1, -1, -1) if _dc > 0 else range(w)
                    for r in r_rng:
                        for c in c_rng:
                            v = cur[r][c]
                            if v == bg:
                                continue
                            nr, nc = r + _dr, c + _dc
                            if 0 <= nr < h and 0 <= nc < w and cur[nr][nc] == bg:
                                cur[nr][nc] = v
                                cur[r][c] = bg
                                moved = True
                return tuple(tuple(r) for r in cur)

            if all(_slide_gravity(x) == y for x, y in train_pairs):
                return _slide_gravity

    # 2-Panel / Divider-Split Subgrid Boolean Composition (AND / OR / XOR / DIFF)
    for split_axis in ("row", "col"):
        out_dims = {_dims(y) for _, y in train_pairs}
        if len(out_dims) != 1:
            continue
        oh, ow = next(iter(out_dims))
        can_split = True
        for x, _ in train_pairs:
            ih, iw = _dims(x)
            if split_axis == "row" and not (ih == 2 * oh + 1 and iw == ow):
                can_split = False
                break
            if split_axis == "col" and not (ih == oh and iw == 2 * ow + 1):
                can_split = False
                break
        if not can_split:
            continue
        out_cols = sorted({v for _, y in train_pairs for row in y for v in row})[:5]
        y_bg_cands = [0] + [c for c in out_cols if c != 0][:2]
        for x_bg_mode in ("zero_if_present", "majority"):
            for y_bg_c in y_bg_cands:
                for op_bool in ("and", "or", "xor", "diff"):
                    for fill_c in out_cols:
                        if fill_c == y_bg_c:
                            continue
                        def _panel_bool(
                            g,
                            _ax: str = split_axis,
                            _op: str = op_bool,
                            _fc: int = fill_c,
                            _yb: int = y_bg_c,
                            _xm: str = x_bg_mode,
                            _oh: int = oh,
                            _ow: int = ow,
                        ):
                            bg = 0 if (_xm == "zero_if_present" and any(v == 0 for row in g for v in row)) else _bg(g)
                            if _ax == "row":
                                a = g[:_oh]
                                b = g[_oh + 1 : 2 * _oh + 1]
                            else:
                                a = tuple(row[:_ow] for row in g)
                                b = tuple(row[_ow + 1 : 2 * _ow + 1] for row in g)
                            out = [[_yb] * _ow for _ in range(_oh)]
                            for r in range(_oh):
                                for c in range(_ow):
                                    va = a[r][c] != bg
                                    vb = b[r][c] != bg
                                    hit = (
                                        (va and vb) if _op == "and"
                                        else (va or vb) if _op == "or"
                                        else (va != vb) if _op == "xor"
                                        else (va and not vb)
                                    )
                                    if hit:
                                        out[r][c] = _fc
                            return tuple(tuple(r) for r in out)

                        if all(_panel_bool(x) == y for x, y in train_pairs):
                            return _panel_bool

    return None


def induce_bidirectional_arc_program(train_pairs: Sequence[tuple]) -> Optional[Any]:
    """Bidirectional meet-in-the-middle ARC-AGI-2 synthesizer: forward abstraction Phi_1 -> local Phi_2."""
    if not train_pairs:
        return None

    def _dims(g):
        return (len(g), len(g[0]) if g else 0)

    def _bg(g):
        counts: Dict[int, int] = {}
        for row in g:
            for v in row:
                counts[v] = counts.get(v, 0) + 1
        return max(counts, key=counts.get) if counts else 0

    def _crop_pts(g, pts):
        if not pts:
            return g
        r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
        c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
        bg = _bg(g)
        pset = set(pts)
        return tuple(
            tuple(g[r][c] if (r, c) in pset else bg for c in range(c0, c1 + 1))
            for r in range(r0, r1 + 1)
        )

    def _crop_non_bg(g):
        bg = _bg(g)
        h, w = _dims(g)
        pts = [(r, c) for r in range(h) for c in range(w) if g[r][c] != bg]
        if not pts:
            return g
        r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
        c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
        return tuple(tuple(g[r][c] for c in range(c0, c1 + 1)) for r in range(r0, r1 + 1))

    def _comps(g):
        h, w = _dims(g)
        bg = _bg(g)
        vis = [[False] * w for _ in range(h)]
        out = []
        for r in range(h):
            for c in range(w):
                v0 = g[r][c]
                if v0 == bg or vis[r][c]:
                    continue
                q = [(r, c)]
                vis[r][c] = True
                i = 0
                while i < len(q):
                    cr, cc = q[i]
                    i += 1
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] == v0:
                            vis[nr][nc] = True
                            q.append((nr, nc))
                out.append(q)
        return out

    def _extract_largest(g):
        cs = _comps(g)
        return _crop_pts(g, max(cs, key=len)) if cs else g

    def _extract_smallest(g):
        cs = _comps(g)
        return _crop_pts(g, min(cs, key=len)) if cs else g

    def _rot90(g):
        h, w = _dims(g)
        return tuple(tuple(g[h - 1 - r][c] for r in range(h)) for c in range(w))

    def _flip_h(g):
        return tuple(tuple(reversed(row)) for row in g)

    def _flip_v(g):
        return tuple(reversed(g))

    phi1_ops = [
        ("crop_non_bg", _crop_non_bg),
        ("extract_largest", _extract_largest),
        ("extract_smallest", _extract_smallest),
        ("rot90", _rot90),
        ("rot180", lambda g: _rot90(_rot90(g))),
        ("flip_h", _flip_h),
        ("flip_v", _flip_v),
    ]

    for n1, f1 in phi1_ops:
        _c1 = "crop_nonbg" if n1 == "crop_non_bg" else n1
        mid_pairs = [(f1(x), y) for x, y in train_pairs]
        if all(mx == y for mx, y in mid_pairs):
            try:
                setattr(f1, "_op_chain", (_c1,))
            except Exception:
                pass
            return f1
        if all(_dims(mx) == _dims(y) for mx, y in mid_pairs):
            orig_bgs = {_bg(x) for x, _ in train_pairs}
            shared_bg = next(iter(orig_bgs)) if len(orig_bgs) == 1 else None
            f2 = induce_object_conditional_and_band_generator(mid_pairs, bg_color=shared_bg)
            if f2 is not None:
                _fn_b = lambda g, _a=f1, _b=f2: _b(_a(g))
                _c2 = getattr(f2, "_op_chain", ())
                if _c2:
                    _fn_b._op_chain = (_c1, *_c2)
                return _fn_b
            for n2, g2 in phi1_ops[3:]:
                if all(g2(mx) == y for mx, y in mid_pairs):
                    _fn_g = lambda g, _a=f1, _b=g2: _b(_a(g))
                    _fn_g._op_chain = (_c1, n2)
                    return _fn_g
            # Exact bijective pixel color map after structural extraction
            cmap: Dict[int, int] = {}
            ok_c = True
            for mx, y in mid_pairs:
                for mr, yr in zip(mx, y):
                    for mv, yv in zip(mr, yr):
                        if mv in cmap and cmap[mv] != yv:
                            ok_c = False
                            break
                        cmap[mv] = yv
                    if not ok_c:
                        break
                if not ok_c:
                    break
            if ok_c and cmap:
                _non_id = {k: v for k, v in cmap.items() if k != v}
                _pair_in_cols = [set(v for r in x for v in r) for x, _ in train_pairs]
                _pair_out_cols = [set(v for r in y for v in r) for _, y in train_pairs]
                _disjoint_pair_targets = (
                    len(train_pairs) >= 2
                    and len(set(_non_id.values())) >= 2
                    and all(oc and oc <= ic for ic, oc in zip(_pair_in_cols, _pair_out_cols))
                    and len(set().union(*_pair_out_cols)) > max(len(oc) for oc in _pair_out_cols)
                )
                if not _disjoint_pair_targets:
                    _fn_cm = lambda g, _a=f1, _cm=dict(cmap): tuple(tuple(_cm.get(v, v) for v in row) for row in _a(g))
                    _fn_cm._op_chain = (_c1,)
                    return _fn_cm

    return None


def fit_arc_bigram_prior_from_programs(programs: Sequence[str], *, max_bonus: int = 24) -> int:
    """Populate the discrete integer op-bigram table from *training-only* solved programs."""
    lib = _load_lib()
    if lib is None or not hasattr(lib, "arc_fs_set_bigram_prior"):
        return 0
    lib.arc_fs_reset_bigram_prior()
    counts: Dict[tuple, int] = {}
    for prog in programs:
        seq = _extract_op_sequence(prog)
        for i in range(len(seq) - 1):
            pair = (seq[i], seq[i + 1])
            counts[pair] = counts.get(pair, 0) + 1
    cap = max(1, min(64, int(max_bonus)))
    for (prev_op, next_op), cnt in counts.items():
        bonus = min(cap, 4 + cnt * 4)
        lib.arc_fs_set_bigram_prior(int(prev_op), int(next_op), int(bonus))
    return len(counts)


def induce_hypergraph_relational_rules(train_pairs: Sequence[tuple]) -> Optional[Callable]:
    """MLA-Learning v4.1 relational hypergraph lifting: INSIDE containment, CAVITY holes, & rank-size recolor."""
    from collections import Counter, deque

    if not train_pairs or any(len(x) != len(y) or len(x[0]) != len(y[0]) for x, y in train_pairs):
        return None

    def _bg_c(g):
        return Counter(v for r in g for v in r).most_common(1)[0][0]

    def _comps(g, b):
        h, w = len(g), len(g[0])
        vis = [[False] * w for _ in range(h)]
        out = []
        for r in range(h):
            for c in range(w):
                if g[r][c] == b or vis[r][c]:
                    continue
                col = g[r][c]
                cp = []
                q = deque([(r, c)])
                vis[r][c] = True
                while q:
                    cr, cc = q.popleft()
                    cp.append((cr, cc))
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] == col:
                            vis[nr][nc] = True
                            q.append((nr, nc))
                out.append(cp)
        return out

    def _enclosed_cavities(g):
        h, w = len(g), len(g[0])
        b = _bg_c(g)
        ext = [[False] * w for _ in range(h)]
        q = deque()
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
        while q:
            cr, cc = q.popleft()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < h and 0 <= nc < w and not ext[nr][nc] and g[nr][nc] == b:
                    ext[nr][nc] = True
                    q.append((nr, nc))
        return [(r, c) for r in range(h) for c in range(w) if g[r][c] == b and not ext[r][c]]

    x0, y0 = train_pairs[0]
    b0 = _bg_c(x0)
    fg_y = sorted({v for row in y0 for v in row if v != b0})
    new_colors = sorted({v for _, y in train_pairs for row in y for v in row if v != b0})

    for fc in new_colors[:5]:
        def _fill_all_cavities(g, _fc: int = fc):
            cavs = _enclosed_cavities(g)
            if not cavs:
                return g
            out = [list(row) for row in g]
            for r, c in cavs:
                out[r][c] = _fc
            return tuple(tuple(row) for row in out)

        if all(_fill_all_cavities(x) == y for x, y in train_pairs):
            return _fill_all_cavities

    for mode in ("parent_color", *(f"const:{c}" for c in fg_y[:4])):
        def _recolor_inside(g, _mode: str = mode):
            b = _bg_c(g)
            comps = _comps(g, b)
            if len(comps) < 2:
                return g
            bboxes = [(min(r for r, _ in cp), max(r for r, _ in cp), min(c for _, c in cp), max(c for _, c in cp)) for cp in comps]
            out = [list(row) for row in g]
            for i, cp in enumerate(comps):
                r0, r1, c0, c1 = bboxes[i]
                for j, ocp in enumerate(comps):
                    if i == j or len(ocp) <= len(cp):
                        continue
                    or0, or1, oc0, oc1 = bboxes[j]
                    if or0 < r0 and r1 < or1 and oc0 < c0 and c1 < oc1:
                        nc = g[ocp[0][0]][ocp[0][1]] if _mode == "parent_color" else int(_mode.split(":")[1])
                        for pr, pc in cp:
                            out[pr][pc] = nc
                        break
            return tuple(tuple(row) for row in out)

        if all(_recolor_inside(x) == y for x, y in train_pairs):
            return _recolor_inside

    for target in ("largest", "smallest"):
        for paint in ("comp_count", *(f"const:{c}" for c in new_colors[:4])):
            def _recolor_extremum(g, _tgt: str = target, _pt: str = paint):
                b = _bg_c(g)
                comps = _comps(g, b)
                if not comps:
                    return g
                chosen = max(comps, key=len) if _tgt == "largest" else min(comps, key=len)
                nc = (len(comps) % 10) if _pt == "comp_count" else int(_pt.split(":")[1])
                out = [list(row) for row in g]
                for r, c in chosen:
                    out[r][c] = nc
                return tuple(tuple(row) for row in out)

            if all(_recolor_extremum(x) == y for x, y in train_pairs):
                return _recolor_extremum

    # Object/Color-count -> prefix bar / sorted-component bars (low-MDL relational summary)
    for count_kind in ("comp_count", "fg_cell_count", "unique_color_count"):
        for orient in ("row0", "col0"):
            for bar_col in new_colors[:4]:
                def _count_to_bar(g, _ck: str = count_kind, _or: str = orient, _bc: int = bar_col):
                    b = _bg_c(g)
                    h, w = len(g), len(g[0])
                    if _ck == "comp_count":
                        cnt = len(_comps(g, b))
                    elif _ck == "fg_cell_count":
                        cnt = sum(1 for row in g for v in row if v != b)
                    else:
                        cnt = len({v for row in g for v in row if v != b})
                    out = [[b] * w for _ in range(h)]
                    if _or == "row0":
                        for idx in range(min(cnt, h * w)):
                            out[idx // w][idx % w] = _bc
                    else:
                        for idx in range(min(cnt, h * w)):
                            out[idx % h][idx // h] = _bc
                    return tuple(tuple(row) for row in out)

                if all(_count_to_bar(x) == y for x, y in train_pairs):
                    return _count_to_bar

    # Example-parameterized object-relational combinators (induced directly from train_pairs, zero hardcoded tasks):
    # 1) Object property -> color map inferred from (x_i, y_i)
    if all(len(x) == len(y) and len(x[0]) == len(y[0]) for x, y in train_pairs):
        for prop_name in ("is_square", "rank_area", "has_hole"):
            prop_to_col: Dict[Any, int] = {}
            consistent = True
            for x, y in train_pairs:
                bx = _bg_c(x)
                comps_x = _comps(x, bx)
                if not comps_x:
                    continue
                areas_sorted = sorted(range(len(comps_x)), key=lambda i: len(comps_x[i]))
                rank_of = {idx: rk for rk, idx in enumerate(areas_sorted)}
                for ci, cp in enumerate(comps_x):
                    r0, r1 = min(r for r, _ in cp), max(r for r, _ in cp)
                    c0, c1 = min(c for _, c in cp), max(c for _, c in cp)
                    bh, bw = r1 - r0 + 1, c1 - c0 + 1
                    if prop_name == "is_square":
                        pv: Any = (bh == bw and len(cp) == bh * bw)
                    elif prop_name == "rank_area":
                        pv = 0 if rank_of[ci] == 0 else (-1 if rank_of[ci] == len(comps_x) - 1 else 1)
                    else:
                        pv = len(cp) < bh * bw
                    y_cols = {y[r][c] for r, c in cp}
                    if len(y_cols) != 1:
                        consistent = False
                        break
                    yc = next(iter(y_cols))
                    if pv in prop_to_col and prop_to_col[pv] != yc:
                        consistent = False
                        break
                    prop_to_col[pv] = yc
                if not consistent:
                    break
            if consistent and len(prop_to_col) >= 1:
                def _apply_prop_recolor(g, _pn: str = prop_name, _mp: Dict[Any, int] = dict(prop_to_col)):
                    bx = _bg_c(g)
                    comps_g = _comps(g, bx)
                    if not comps_g:
                        return g
                    areas_sorted = sorted(range(len(comps_g)), key=lambda i: len(comps_g[i]))
                    rank_of = {idx: rk for rk, idx in enumerate(areas_sorted)}
                    out = [list(row) for row in g]
                    for ci, cp in enumerate(comps_g):
                        r0, r1 = min(r for r, _ in cp), max(r for r, _ in cp)
                        c0, c1 = min(c for _, c in cp), max(c for _, c in cp)
                        bh, bw = r1 - r0 + 1, c1 - c0 + 1
                        if _pn == "is_square":
                            pv: Any = (bh == bw and len(cp) == bh * bw)
                        elif _pn == "rank_area":
                            pv = 0 if rank_of[ci] == 0 else (-1 if rank_of[ci] == len(comps_g) - 1 else 1)
                        else:
                            pv = len(cp) < bh * bw
                        if pv in _mp:
                            nc = _mp[pv]
                            for r, c in cp:
                                out[r][c] = nc
                    return tuple(tuple(row) for row in out)

                if all(_apply_prop_recolor(x) == y for x, y in train_pairs):
                    return _apply_prop_recolor

        # 2) Same-color aligned object connector (horizontal/vertical bridge between matching components)
        for bridge_mode in ("same", *(f"const:{c}" for c in new_colors[:4])):
            def _connect_aligned(g, _bm: str = bridge_mode):
                bx = _bg_c(g)
                h, w = len(g), len(g[0])
                comps_g = _comps(g, bx)
                out = [list(row) for row in g]
                for i in range(len(comps_g)):
                    ci_col = g[comps_g[i][0][0]][comps_g[i][0][1]]
                    rows_i = {r for r, _ in comps_g[i]}
                    cols_i = {c for _, c in comps_g[i]}
                    for j in range(i + 1, len(comps_g)):
                        cj_col = g[comps_g[j][0][0]][comps_g[j][0][1]]
                        if ci_col != cj_col:
                            continue
                        fill_c = ci_col if _bm == "same" else int(_bm.split(":")[1])
                        rows_j = {r for r, _ in comps_g[j]}
                        cols_j = {c for _, c in comps_g[j]}
                        for r in rows_i & rows_j:
                            cs = [c for rr, c in comps_g[i] if rr == r] + [c for rr, c in comps_g[j] if rr == r]
                            for cc in range(min(cs), max(cs) + 1):
                                if out[r][cc] == bx:
                                    out[r][cc] = fill_c
                        for c in cols_i & cols_j:
                            rs = [r for r, cc in comps_g[i] if cc == c] + [r for r, cc in comps_g[j] if cc == c]
                            for rr in range(min(rs), max(rs) + 1):
                                if out[rr][c] == bx:
                                    out[rr][c] = fill_c
                return tuple(tuple(row) for row in out)

            if all(_connect_aligned(x) == y for x, y in train_pairs):
                return _connect_aligned

        # 3) Per-object 1px bounding-box frame
        for frame_col in new_colors[:4]:
            def _frame_objects(g, _fc: int = frame_col):
                bx = _bg_c(g)
                h, w = len(g), len(g[0])
                comps_g = _comps(g, bx)
                out = [list(row) for row in g]
                for cp in comps_g:
                    r0, r1 = max(0, min(r for r, _ in cp) - 1), min(h - 1, max(r for r, _ in cp) + 1)
                    c0, c1 = max(0, min(c for _, c in cp) - 1), min(w - 1, max(c for _, c in cp) + 1)
                    for rr in range(r0, r1 + 1):
                        for cc in range(c0, c1 + 1):
                            if rr in (r0, r1) or cc in (c0, c1):
                                if out[rr][cc] == bx:
                                    out[rr][cc] = _fc
                return tuple(tuple(row) for row in out)

            if all(_frame_objects(x) == y for x, y in train_pairs):
                return _frame_objects

        # 4) MLA-Learning v4 ADJACENT relation: recolor objects touching another object (4/8-conn)
        for diag_adj in (False, True):
            adj_map: Dict[bool, int] = {}
            ok_adj = True
            for x, y in train_pairs:
                bx = _bg_c(x)
                comps_x = _comps(x, bx)
                if len(comps_x) < 2:
                    continue
                cell_owner = {pt: ci for ci, cp in enumerate(comps_x) for pt in cp}
                nbr_ds = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)) if diag_adj else ((-1, 0), (1, 0), (0, -1), (0, 1))
                for ci, cp in enumerate(comps_x):
                    touches_other = any(
                        cell_owner.get((r + dr, c + dc), ci) != ci
                        for r, c in cp
                        for dr, dc in nbr_ds
                    )
                    y_cols = {y[r][c] for r, c in cp}
                    if len(y_cols) != 1:
                        ok_adj = False
                        break
                    yc = next(iter(y_cols))
                    if touches_other in adj_map and adj_map[touches_other] != yc:
                        ok_adj = False
                        break
                    adj_map[touches_other] = yc
                if not ok_adj:
                    break
            if ok_adj and len(adj_map) == 2 and len(set(adj_map.values())) == 2:
                def _recolor_adjacent(g, _da: bool = diag_adj, _mp: Dict[bool, int] = dict(adj_map)):
                    bx = _bg_c(g)
                    comps_g = _comps(g, bx)
                    cell_owner = {pt: ci for ci, cp in enumerate(comps_g) for pt in cp}
                    nbr_ds = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)) if _da else ((-1, 0), (1, 0), (0, -1), (0, 1))
                    out = [list(row) for row in g]
                    for ci, cp in enumerate(comps_g):
                        touches_other = any(
                            cell_owner.get((r + dr, c + dc), ci) != ci
                            for r, c in cp
                            for dr, dc in nbr_ds
                        )
                        nc = _mp.get(touches_other)
                        if nc is not None:
                            for r, c in cp:
                                out[r][c] = nc
                    return tuple(tuple(row) for row in out)

                if all(_recolor_adjacent(x) == y for x, y in train_pairs):
                    return _recolor_adjacent

        # 5) MLA-Learning v4 CAVITY_COUNT / NEST_DEPTH topological recolor
        def _obj_cavity_count(g, cp, bx):
            r0, r1 = min(r for r, _ in cp), max(r for r, _ in cp)
            c0, c1 = min(c for _, c in cp), max(c for _, c in cp)
            sub_h, sub_w = r1 - r0 + 3, c1 - c0 + 3
            cp_set = set(cp)
            sub = [[0] * sub_w for _ in range(sub_h)]
            for r, c in cp:
                sub[r - r0 + 1][c - c0 + 1] = 1
            ext = [[False] * sub_w for _ in range(sub_h)]
            q = deque([(0, 0)])
            ext[0][0] = True
            while q:
                cr, cc = q.popleft()
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < sub_h and 0 <= nc < sub_w and not ext[nr][nc] and sub[nr][nc] == 0:
                        ext[nr][nc] = True
                        q.append((nr, nc))
            holes = 0
            for sr in range(1, sub_h - 1):
                for sc in range(1, sub_w - 1):
                    if sub[sr][sc] == 0 and not ext[sr][sc]:
                        holes += 1
                        hq = deque([(sr, sc)])
                        ext[sr][sc] = True
                        while hq:
                            hr, hc = hq.popleft()
                            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                                nr, nc = hr + dr, hc + dc
                                if 0 <= nr < sub_h and 0 <= nc < sub_w and not ext[nr][nc] and sub[nr][nc] == 0:
                                    ext[nr][nc] = True
                                    hq.append((nr, nc))
            return holes

        cav_map: Dict[int, int] = {}
        ok_cav = True
        for x, y in train_pairs:
            bx = _bg_c(x)
            comps_x = _comps(x, bx)
            for cp in comps_x:
                hc = _obj_cavity_count(x, cp, bx)
                y_cols = {y[r][c] for r, c in cp}
                if len(y_cols) != 1:
                    ok_cav = False
                    break
                yc = next(iter(y_cols))
                if hc in cav_map and cav_map[hc] != yc:
                    ok_cav = False
                    break
                cav_map[hc] = yc
            if not ok_cav:
                break
        if ok_cav and len(cav_map) >= 2 and len(set(cav_map.values())) >= 2:
            def _recolor_by_cavity_count(g, _mp: Dict[int, int] = dict(cav_map)):
                bx = _bg_c(g)
                out = [list(row) for row in g]
                for cp in _comps(g, bx):
                    hc = _obj_cavity_count(g, cp, bx)
                    if hc in _mp:
                        nc = _mp[hc]
                        for r, c in cp:
                            out[r][c] = nc
                return tuple(tuple(row) for row in out)

            if all(_recolor_by_cavity_count(x) == y for x, y in train_pairs):
                return _recolor_by_cavity_count

    return None


def build_hypergraph_relational_ops(train_pairs: Sequence[tuple]) -> Dict[str, Callable]:
    """Export MLA-Learning v4 relational hypergraph operators as composable ObsEGraph primitives."""
    from collections import Counter, deque

    if not train_pairs:
        return {}

    def _bg_c(g):
        return Counter(v for r in g for v in r).most_common(1)[0][0]

    def _comps(g, b):
        h, w = len(g), len(g[0])
        vis = [[False] * w for _ in range(h)]
        out = []
        for r in range(h):
            for c in range(w):
                if g[r][c] == b or vis[r][c]:
                    continue
                col = g[r][c]
                cp = []
                q = deque([(r, c)])
                vis[r][c] = True
                while q:
                    cr, cc = q.popleft()
                    cp.append((cr, cc))
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and g[nr][nc] == col:
                            vis[nr][nc] = True
                            q.append((nr, nc))
                out.append(cp)
        return out

    ops: Dict[str, Callable] = {}
    all_colors = sorted({v for _, y in train_pairs for row in y for v in row})
    b0 = _bg_c(train_pairs[0][0])
    fg_cols = [c for c in all_colors if c != b0][:3]

    def _recolor_inside_parent(g):
        b = _bg_c(g)
        comps = _comps(g, b)
        if len(comps) < 2:
            return g
        bboxes = [(min(r for r, _ in cp), max(r for r, _ in cp), min(c for _, c in cp), max(c for _, c in cp)) for cp in comps]
        out = [list(row) for row in g]
        for i, cp in enumerate(comps):
            r0, r1, c0, c1 = bboxes[i]
            for j, ocp in enumerate(comps):
                if i == j or len(ocp) <= len(cp):
                    continue
                or0, or1, oc0, oc1 = bboxes[j]
                if or0 < r0 and r1 < or1 and oc0 < c0 and c1 < oc1:
                    nc = g[ocp[0][0]][ocp[0][1]]
                    for pr, pc in cp:
                        out[pr][pc] = nc
                    break
        return tuple(tuple(row) for row in out)

    ops["hg_inside_parent"] = _recolor_inside_parent
    for fc in fg_cols:
        def _frame_c(g, _fc: int = fc):
            bx = _bg_c(g)
            h, w = len(g), len(g[0])
            out = [list(row) for row in g]
            for cp in _comps(g, bx):
                r0, r1 = max(0, min(r for r, _ in cp) - 1), min(h - 1, max(r for r, _ in cp) + 1)
                c0, c1 = max(0, min(c for _, c in cp) - 1), min(w - 1, max(c for _, c in cp) + 1)
                for rr in range(r0, r1 + 1):
                    for cc in range(c0, c1 + 1):
                        if (rr in (r0, r1) or cc in (c0, c1)) and out[rr][cc] == bx:
                            out[rr][cc] = _fc
            return tuple(tuple(row) for row in out)

        ops[f"hg_frame_{fc}"] = _frame_c

    # MDL Periodic-Band & Symmetry Completion (CompressARC / ARC-AGI-2 48/120 periodic motifs)
    def _complete_periodic(g, axis: str):
        h, w = len(g), len(g[0])
        bg_cands = [0, _bg_c(g)] if any(0 in row for row in g) else [_bg_c(g)]
        for b in dict.fromkeys(bg_cands):
            if axis == "h":
                for per in range(1, max(2, h // 2 + 1)):
                    ok = True
                    cols = []
                    for c in range(w):
                        col_vals = [None] * per
                        for r in range(h):
                            v = g[r][c]
                            if v != b:
                                slot = r % per
                                if col_vals[slot] is not None and col_vals[slot] != v:
                                    ok = False
                                    break
                                col_vals[slot] = v
                        if not ok:
                            break
                        cols.append(col_vals)
                    if ok:
                        out_g = tuple(tuple(g[r][c] if g[r][c] != b else (cols[c][r % per] if cols[c][r % per] is not None else b) for c in range(w)) for r in range(h))
                        if out_g != g:
                            return out_g
            elif axis == "v":
                for per in range(1, max(2, w // 2 + 1)):
                    ok = True
                    rows = []
                    for r in range(h):
                        row_vals = [None] * per
                        for c in range(w):
                            v = g[r][c]
                            if v != b:
                                slot = c % per
                                if row_vals[slot] is not None and row_vals[slot] != v:
                                    ok = False
                                    break
                                row_vals[slot] = v
                        if not ok:
                            break
                        rows.append(row_vals)
                    if ok:
                        out_g = tuple(tuple(g[r][c] if g[r][c] != b else (rows[r][c % per] if rows[r][c % per] is not None else b) for c in range(w)) for r in range(h))
                        if out_g != g:
                            return out_g
        return g

    def _sym_complete(g, mode: str):
        h, w = len(g), len(g[0])
        bg_cands = [0, _bg_c(g)] if any(0 in row for row in g) else [_bg_c(g)]
        for b in dict.fromkeys(bg_cands):
            out = [list(r) for r in g]
            changed = False
            for r in range(h):
                for c in range(w):
                    if out[r][c] != b:
                        continue
                    cands = []
                    if mode in ("h", "4way"):
                        cands.append(g[r][w - 1 - c])
                    if mode in ("v", "4way"):
                        cands.append(g[h - 1 - r][c])
                    if mode == "4way":
                        cands.append(g[h - 1 - r][w - 1 - c])
                    for cv in cands:
                        if cv != b:
                            out[r][c] = cv
                            changed = True
                            break
            if changed:
                return tuple(tuple(r) for r in out)
        return g

    ops["hg_periodic_h"] = lambda g: _complete_periodic(g, "h")
    ops["hg_periodic_v"] = lambda g: _complete_periodic(g, "v")
    ops["hg_sym_h"] = lambda g: _sym_complete(g, "h")
    ops["hg_sym_v"] = lambda g: _sym_complete(g, "v")
    ops["hg_sym_4way"] = lambda g: _sym_complete(g, "4way")
    return ops



