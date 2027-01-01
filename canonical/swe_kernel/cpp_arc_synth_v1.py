"""Pure C++17 Compositional Object-Graph + Observational-Equivalence ARC Synthesizer Wrapper (0 neural weights)."""
from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

MAX_DIM = 32
MAX_CELLS = 1024
MAX_PAIRS = 12
MAX_TEST = 8

_CPP_SRC = Path(__file__).with_name("_cpp_arc_synth.cpp")
_LOCK = threading.Lock()
_LIB: Optional[ctypes.CDLL] = None
_SHA: str = ""
_BUILD_ERR: str = ""


def _load_lib() -> Optional[ctypes.CDLL]:
    global _LIB, _SHA, _BUILD_ERR
    if not _CPP_SRC.exists():
        _BUILD_ERR = "missing_cpp_source"
        return None
    raw = _CPP_SRC.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()[:16]
    with _LOCK:
        if _LIB is not None and _SHA == sha:
            return _LIB
        local_so = _CPP_SRC.with_suffix(".so")
        if local_so.exists() and local_so.stat().st_mtime >= _CPP_SRC.stat().st_mtime:
            so_path = local_so
        else:
            so_path = Path(tempfile.gettempdir()) / f"brain_cpp_arc_synth_{sha}.so"
        if not so_path.exists():
            cxx = shutil.which("g++") or shutil.which("clang++") or shutil.which("c++")
            if not cxx:
                _BUILD_ERR = "no_cpp_compiler"
                return None
            tmp_so = Path(tempfile.gettempdir()) / f"brain_cpp_arc_synth_{sha}_{os.getpid()}.tmp.so"
            cmd = [cxx, "-O3", "-std=c++17", "-shared", "-fPIC", str(_CPP_SRC), "-o", str(tmp_so)]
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
        lib.cpp_arc_solve_task.argtypes = [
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
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_char_p,
            ctypes.c_int,
        ]
        lib.cpp_arc_solve_task.restype = ctypes.c_int
        if hasattr(lib, "cpp_arc_solve_task_dual"):
            lib.cpp_arc_solve_task_dual.argtypes = [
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
                ctypes.POINTER(ctypes.c_uint8),
                ctypes.c_char_p,
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_uint8),
                ctypes.c_char_p,
                ctypes.c_int,
            ]
            lib.cpp_arc_solve_task_dual.restype = ctypes.c_int
        lib.cpp_arc_get_atau_count.argtypes = []
        lib.cpp_arc_get_atau_count.restype = ctypes.c_int
        lib.cpp_arc_add_atau.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
        lib.cpp_arc_add_atau.restype = ctypes.c_int
        lib.cpp_arc_export_atau.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int]
        lib.cpp_arc_export_atau.restype = ctypes.c_int
        _LIB = lib
        _SHA = sha
        _BUILD_ERR = ""
        return _LIB


def _pack_grid(g: Sequence[Sequence[Any]], dims_arr: Any, cells_arr: Any, idx: int) -> bool:
    h = len(g)
    w = len(g[0]) if h else 0
    if h <= 0 or h > MAX_DIM or w <= 0 or w > MAX_DIM:
        return False
    dims_arr[2 * idx] = h
    dims_arr[2 * idx + 1] = w
    off = idx * MAX_CELLS
    for r in range(h):
        row = g[r]
        for c in range(w):
            cells_arr[off + r * w + c] = int(row[c]) & 0xFF
    return True


def solve_arc_task_cpp(
    train_pairs: Sequence[Mapping[str, Any]],
    test_inputs: Sequence[Sequence[Sequence[Any]]],
    budget_ms: int = 80,
) -> Dict[str, Any]:
    lib = _load_lib()
    if lib is None:
        return {"solved_train": False, "predictions": [], "program": "", "build_err": _BUILD_ERR, "weights": 0}
    n_tr = len(train_pairs)
    n_te = len(test_inputs)
    if n_tr <= 0 or n_tr > MAX_PAIRS or n_te <= 0 or n_te > MAX_TEST:
        return {"solved_train": False, "predictions": [], "program": "", "weights": 0}

    tr_in_dims = (ctypes.c_int * (2 * n_tr))()
    tr_in_cells = (ctypes.c_uint8 * (n_tr * MAX_CELLS))()
    tr_out_dims = (ctypes.c_int * (2 * n_tr))()
    tr_out_cells = (ctypes.c_uint8 * (n_tr * MAX_CELLS))()
    for i, tp in enumerate(train_pairs):
        if not _pack_grid(tp["input"], tr_in_dims, tr_in_cells, i) or not _pack_grid(tp["output"], tr_out_dims, tr_out_cells, i):
            return {"solved_train": False, "predictions": [], "program": "", "weights": 0}

    te_in_dims = (ctypes.c_int * (2 * n_te))()
    te_in_cells = (ctypes.c_uint8 * (n_te * MAX_CELLS))()
    for i, gi in enumerate(test_inputs):
        if not _pack_grid(gi, te_in_dims, te_in_cells, i):
            return {"solved_train": False, "predictions": [], "program": "", "weights": 0}

    te_out_dims = (ctypes.c_int * (2 * n_te))()
    te_out_cells = (ctypes.c_uint8 * (n_te * MAX_CELLS))()
    name_buf = ctypes.create_string_buffer(128)

    rc = lib.cpp_arc_solve_task(
        n_tr,
        tr_in_dims,
        tr_in_cells,
        tr_out_dims,
        tr_out_cells,
        n_te,
        te_in_dims,
        te_in_cells,
        int(budget_ms),
        te_out_dims,
        te_out_cells,
        name_buf,
        128,
    )
    if rc != 1:
        return {"solved_train": False, "predictions": [], "program": "", "weights": 0}

    preds: List[List[List[int]]] = []
    for i in range(n_te):
        oh = int(te_out_dims[2 * i])
        ow = int(te_out_dims[2 * i + 1])
        off = i * MAX_CELLS
        preds.append([[int(te_out_cells[off + r * ow + c]) for c in range(ow)] for r in range(oh)])
    return {
        "solved_train": True,
        "predictions": preds,
        "program": name_buf.value.decode("utf-8", errors="replace"),
        "weights": 0,
    }


def solve_arc_task_dual_cpp(
    train_pairs: Sequence[Mapping[str, Any]],
    test_inputs: Sequence[Sequence[Sequence[Any]]],
    budget_ms: int = 80,
) -> Dict[str, Any]:
    """Return up to 2 diverse distinct-family candidate predictions (`attempt_1` + `attempt_2`)."""
    lib = _load_lib()
    if lib is None or not hasattr(lib, "cpp_arc_solve_task_dual"):
        base = solve_arc_task_cpp(train_pairs, test_inputs, budget_ms=budget_ms)
        return {
            **base,
            "attempt_count": 1 if base.get("solved_train") else 0,
            "predictions_alt": [],
            "program_alt": "",
        }
    n_tr = len(train_pairs)
    n_te = len(test_inputs)
    if n_tr <= 0 or n_tr > MAX_PAIRS or n_te <= 0 or n_te > MAX_TEST:
        return {"solved_train": False, "attempt_count": 0, "predictions": [], "predictions_alt": [], "program": "", "program_alt": "", "weights": 0}

    tr_in_dims = (ctypes.c_int * (2 * n_tr))()
    tr_in_cells = (ctypes.c_uint8 * (n_tr * MAX_CELLS))()
    tr_out_dims = (ctypes.c_int * (2 * n_tr))()
    tr_out_cells = (ctypes.c_uint8 * (n_tr * MAX_CELLS))()
    for i, tp in enumerate(train_pairs):
        if not _pack_grid(tp["input"], tr_in_dims, tr_in_cells, i) or not _pack_grid(tp["output"], tr_out_dims, tr_out_cells, i):
            return {"solved_train": False, "attempt_count": 0, "predictions": [], "predictions_alt": [], "program": "", "program_alt": "", "weights": 0}

    te_in_dims = (ctypes.c_int * (2 * n_te))()
    te_in_cells = (ctypes.c_uint8 * (n_te * MAX_CELLS))()
    for i, gi in enumerate(test_inputs):
        if not _pack_grid(gi, te_in_dims, te_in_cells, i):
            return {"solved_train": False, "attempt_count": 0, "predictions": [], "predictions_alt": [], "program": "", "program_alt": "", "weights": 0}

    te_out_dims1 = (ctypes.c_int * (2 * n_te))()
    te_out_cells1 = (ctypes.c_uint8 * (n_te * MAX_CELLS))()
    name_buf1 = ctypes.create_string_buffer(128)
    te_out_dims2 = (ctypes.c_int * (2 * n_te))()
    te_out_cells2 = (ctypes.c_uint8 * (n_te * MAX_CELLS))()
    name_buf2 = ctypes.create_string_buffer(128)

    rc = int(lib.cpp_arc_solve_task_dual(
        n_tr, tr_in_dims, tr_in_cells, tr_out_dims, tr_out_cells,
        n_te, te_in_dims, te_in_cells, int(budget_ms),
        te_out_dims1, te_out_cells1, name_buf1,
        te_out_dims2, te_out_cells2, name_buf2, 128,
    ))
    if rc <= 0:
        return {"solved_train": False, "attempt_count": 0, "predictions": [], "predictions_alt": [], "program": "", "program_alt": "", "weights": 0}

    def _unpack(dims, cells):
        out = []
        for i in range(n_te):
            oh, ow = int(dims[2 * i]), int(dims[2 * i + 1])
            off = i * MAX_CELLS
            out.append([[int(cells[off + r * ow + c]) for c in range(ow)] for r in range(oh)])
        return out

    preds1 = _unpack(te_out_dims1, te_out_cells1)
    preds2 = _unpack(te_out_dims2, te_out_cells2) if rc >= 2 else []
    return {
        "solved_train": True,
        "attempt_count": rc,
        "predictions": preds1,
        "program": name_buf1.value.decode("utf-8", errors="replace"),
        "predictions_alt": preds2,
        "program_alt": name_buf2.value.decode("utf-8", errors="replace") if rc >= 2 else "",
        "weights": 0,
    }


def export_a_tau_macros() -> List[Dict[str, int]]:
    lib = _load_lib()
    if lib is None:
        return []
    max_n = 64
    buf = (ctypes.c_int * (3 * max_n))()
    n = int(lib.cpp_arc_export_atau(buf, max_n))
    return [{"op1": int(buf[3 * i]), "op2": int(buf[3 * i + 1]), "hits": int(buf[3 * i + 2])} for i in range(n)]


def import_a_tau_macros(macros: Sequence[Mapping[str, int]]) -> int:
    lib = _load_lib()
    if lib is None:
        return 0
    added = 0
    for m in macros:
        added += int(lib.cpp_arc_add_atau(int(m["op1"]), int(m["op2"]), int(m.get("hits", 1))))
    return added


def solve_arc_corpus_wake_sleep(
    tasks: Sequence[Mapping[str, Any]],
    *,
    budget_ms: int = 40,
) -> Dict[str, Any]:
    """Two-pass Wake-Sleep `A_tau` corpus solver (`0` weights):
    Pass 1 solves tasks & accumulates newly discovered `A_tau` macros (plus `op1->op2` chains).
    Pass 2 imports the consolidated `A_tau` library and re-runs only unsolved tasks.
    """
    import re as _re_ws

    results: List[Dict[str, Any]] = []
    unsolved_idx: List[int] = []
    for idx, t in enumerate(tasks):
        te_ins = [x["input"] for x in t["test"]]
        r = solve_arc_task_cpp(t["train"], te_ins, budget_ms=budget_ms)
        results.append(r)
        if not r.get("solved_train"):
            unsolved_idx.append(idx)
        else:
            prog = str(r.get("program") or "")
            m = _re_ws.search(r"\((\d+)->(\d+)->(\d+)\)", prog)
            if m:
                import_a_tau_macros([{"op1": int(m.group(2)), "op2": int(m.group(3)), "hits": 1}])

    pass1_solved = len(tasks) - len(unsolved_idx)
    macros = export_a_tau_macros()
    pass2_gains = 0
    for idx in unsolved_idx:
        t = tasks[idx]
        r2 = solve_arc_task_cpp(t["train"], [x["input"] for x in t["test"]], budget_ms=budget_ms)
        if r2.get("solved_train"):
            results[idx] = r2
            pass2_gains += 1
    return {
        "total": len(tasks),
        "pass1_solved": pass1_solved,
        "pass2_gains": pass2_gains,
        "solved_train_count": pass1_solved + pass2_gains,
        "a_tau_macro_count": len(macros),
        "results": results,
        "weights": 0,
    }
