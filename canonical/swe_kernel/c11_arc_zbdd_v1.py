"""Pure C11 Bitboard + Minato-ZBDD-Style Canonical DAG ARC Compiler Wrapper (0 weights, 0 `-lm`).

Lazily compiles `canonical/swe_kernel/_c11_arc_zbdd.c` with `gcc -O3 -std=c11 -shared -fPIC`
into `/tmp/brain_c11_arc_zbdd_<sha256[:16]>.so` (never writes compiled `.so` artifacts to Git).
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

_C_SRC = Path(__file__).with_name("_c11_arc_zbdd.c")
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
        so_path = Path(tempfile.gettempdir()) / f"brain_c11_arc_zbdd_{sha}.so"
        if not so_path.exists():
            cc = shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")
            if not cc:
                _BUILD_ERR = "no_c_compiler"
                return None
            tmp_so = Path(tempfile.gettempdir()) / f"brain_c11_arc_zbdd_{sha}_{os.getpid()}.tmp.so"
            cmd = [cc, "-O3", "-std=c11", "-shared", "-fPIC", str(_C_SRC), "-o", str(tmp_so)]
            try:
                cp = subprocess.run(cmd, capture_output=True, text=True, timeout=60.0)
                if cp.returncode != 0:
                    _BUILD_ERR = (cp.stderr or cp.stdout or "compile_failed")[:400]
                    tmp_so.unlink(missing_ok=True)
                    return None
                os.replace(tmp_so, so_path)
            except Exception as exc:
                _BUILD_ERR = f"compile_exc:{exc}"[:200]
                return None
        lib = ctypes.CDLL(str(so_path))
        lib.zbdd_solve_task.argtypes = [
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.c_char_p,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_uint8),
        ]
        lib.zbdd_solve_task.restype = ctypes.c_int
        _CACHED_LIB = lib
        _CACHED_SHA = sha
        _BUILD_ERR = ""
        return lib


def solve_arc_task_c11_zbdd(
    train_pairs: Sequence[Mapping[str, Any]],
    test_inputs: Sequence[Sequence[Sequence[int]]],
    *,
    budget_ms: int = 120,
) -> Dict[str, Any]:
    t0 = time.monotonic()
    lib = _load_lib()
    if lib is None:
        return {"solved_train": False, "solutions": [], "backend": f"unavailable:{_BUILD_ERR}", "weights": 0}
    n_tr = len(train_pairs)
    n_te = len(test_inputs)
    if n_tr <= 0 or n_tr > MAX_PAIRS or n_te <= 0 or n_te > MAX_TEST:
        return {"solved_train": False, "solutions": [], "backend": "c11_zbdd_dims_skip", "weights": 0}

    tr_in_dims = (ctypes.c_int * (2 * MAX_PAIRS))()
    tr_out_dims = (ctypes.c_int * (2 * MAX_PAIRS))()
    tr_in_cells = (ctypes.c_uint8 * (MAX_PAIRS * MAX_CELLS))()
    tr_out_cells = (ctypes.c_uint8 * (MAX_PAIRS * MAX_CELLS))()
    te_in_dims = (ctypes.c_int * (2 * MAX_TEST))()
    te_in_cells = (ctypes.c_uint8 * (MAX_TEST * MAX_CELLS))()

    for k, pair in enumerate(train_pairs):
        gi = pair["input"]
        go = pair["output"]
        hi, wi = len(gi), (len(gi[0]) if gi else 0)
        ho, wo = len(go), (len(go[0]) if go else 0)
        if not (1 <= hi <= MAX_DIM and 1 <= wi <= MAX_DIM and 1 <= ho <= MAX_DIM and 1 <= wo <= MAX_DIM):
            return {"solved_train": False, "solutions": [], "backend": "c11_zbdd_grid_too_big", "weights": 0}
        tr_in_dims[2 * k] = hi
        tr_in_dims[2 * k + 1] = wi
        tr_out_dims[2 * k] = ho
        tr_out_dims[2 * k + 1] = wo
        base = k * MAX_CELLS
        for r in range(hi):
            for c in range(wi):
                tr_in_cells[base + r * wi + c] = int(gi[r][c]) & 0xFF
        for r in range(ho):
            for c in range(wo):
                tr_out_cells[base + r * wo + c] = int(go[r][c]) & 0xFF

    for k, gt in enumerate(test_inputs):
        ht, wt = len(gt), (len(gt[0]) if gt else 0)
        if not (1 <= ht <= MAX_DIM and 1 <= wt <= MAX_DIM):
            return {"solved_train": False, "solutions": [], "backend": "c11_zbdd_test_too_big", "weights": 0}
        te_in_dims[2 * k] = ht
        te_in_dims[2 * k + 1] = wt
        base = k * MAX_CELLS
        for r in range(ht):
            for c in range(wt):
                te_in_cells[base + r * wt + c] = int(gt[r][c]) & 0xFF

    out_n_sols = ctypes.c_int(0)
    out_costs = (ctypes.c_int * MAX_SOLS)()
    out_names = ctypes.create_string_buffer(MAX_SOLS * NAME_STRIDE)
    out_te_dims = (ctypes.c_int * (2 * MAX_SOLS * MAX_TEST))()
    out_te_cells = (ctypes.c_uint8 * (MAX_SOLS * MAX_TEST * MAX_CELLS))()

    rc = lib.zbdd_solve_task(
        n_tr, tr_in_dims, tr_in_cells, tr_out_dims, tr_out_cells,
        n_te, te_in_dims, te_in_cells, int(budget_ms),
        ctypes.byref(out_n_sols), out_costs, out_names, out_te_dims, out_te_cells,
    )
    sols: List[Dict[str, Any]] = []
    n_sols = max(0, min(MAX_SOLS, int(out_n_sols.value)))
    for s in range(n_sols):
        raw_nm = bytes(out_names[s * NAME_STRIDE : (s + 1) * NAME_STRIDE]).split(b"\x00", 1)[0]
        nm = raw_nm.decode("utf-8", errors="replace")
        preds: List[List[List[int]]] = []
        for k in range(n_te):
            idx = s * MAX_TEST + k
            h = int(out_te_dims[2 * idx])
            w = int(out_te_dims[2 * idx + 1])
            base = idx * MAX_CELLS
            preds.append([
                [int(out_te_cells[base + r * w + c]) for c in range(w)]
                for r in range(h)
            ])
        sols.append({"name": nm, "cost": int(out_costs[s]), "predictions": preds})

    return {
        "solved_train": rc == 1 and bool(sols),
        "solutions": sols,
        "elapsed_ms": round((time.monotonic() - t0) * 1000.0, 2),
        "backend": "c11_zbdd",
        "weights": 0,
    }
