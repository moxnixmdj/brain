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
            cmd = [cc, "-O3", "-std=c99", "-shared", "-fPIC", str(_C_SRC), "-o", str(tmp_so)]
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

