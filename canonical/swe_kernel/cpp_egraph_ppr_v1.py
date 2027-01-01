#!/usr/bin/env python3
"""Python ctypes bridge for `_cpp_egraph_ppr.so` (`0` weights)."""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


_CPP_SRC = Path(__file__).resolve().with_name("_cpp_egraph_ppr.cpp")
_SO_PATH = Path(__file__).resolve().with_name("_cpp_egraph_ppr.so")
_LOCK = threading.Lock()
_LIB: Optional[ctypes.CDLL] = None
_SHA: str = ""


def _get_lib() -> Optional[ctypes.CDLL]:
    global _LIB, _SHA
    raw = _CPP_SRC.read_bytes() if _CPP_SRC.is_file() else b""
    sha = hashlib.sha256(raw).hexdigest()[:16] if raw else ""
    with _LOCK:
        if _LIB is not None and (not sha or _SHA == sha):
            return _LIB
        so_path: Optional[Path] = None
        if _SO_PATH.is_file() and (not _CPP_SRC.is_file() or _SO_PATH.stat().st_mtime >= _CPP_SRC.stat().st_mtime):
            so_path = _SO_PATH
        elif _CPP_SRC.is_file():
            so_path = Path(tempfile.gettempdir()) / f"brain_cpp_egraph_ppr_{sha}.so"
            if not so_path.is_file():
                cxx = shutil.which("g++") or shutil.which("clang++") or shutil.which("c++")
                if not cxx:
                    return None
                tmp_so = Path(tempfile.gettempdir()) / f"brain_cpp_egraph_ppr_{sha}_{os.getpid()}.tmp.so"
                cmd = [cxx, "-O3", "-std=c++17", "-shared", "-fPIC", str(_CPP_SRC), "-o", str(tmp_so)]
                try:
                    cp = subprocess.run(cmd, capture_output=True, text=True, timeout=60.0)
                    if cp.returncode != 0:
                        tmp_so.unlink(missing_ok=True)
                        return None
                    os.replace(tmp_so, so_path)
                except Exception:
                    tmp_so.unlink(missing_ok=True)
                    return None
        if so_path is None or not so_path.is_file():
            return None
        lib = ctypes.CDLL(str(so_path))
    lib.cpp_ppr_retrieve.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_double, ctypes.c_int]
    lib.cpp_ppr_retrieve.restype = ctypes.c_char_p
    lib.cpp_plotkin_lgg.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    lib.cpp_plotkin_lgg.restype = ctypes.c_char_p
    lib.cpp_egraph_canon.argtypes = [ctypes.c_char_p]
    lib.cpp_egraph_canon.restype = ctypes.c_char_p
    lib.cpp_git_ast_congruence.argtypes = [ctypes.c_char_p]
    lib.cpp_git_ast_congruence.restype = ctypes.c_char_p
    lib.cpp_estitch_compress_batch.argtypes = [ctypes.c_char_p, ctypes.c_int]
    lib.cpp_estitch_compress_batch.restype = ctypes.c_char_p
    if hasattr(lib, "cpp_delta_egraph_saturate"):
        lib.cpp_delta_egraph_saturate.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        lib.cpp_delta_egraph_saturate.restype = ctypes.c_char_p
    if hasattr(lib, "cpp_ruler_infer_rules"):
        lib.cpp_ruler_infer_rules.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        lib.cpp_ruler_infer_rules.restype = ctypes.c_char_p
    if hasattr(lib, "cpp_segment_ui_widgets_2d"):
        lib.cpp_segment_ui_widgets_2d.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        lib.cpp_segment_ui_widgets_2d.restype = ctypes.c_char_p
    if hasattr(lib, "cpp_slotted_alpha_canon"):
        lib.cpp_slotted_alpha_canon.argtypes = [ctypes.c_char_p]
        lib.cpp_slotted_alpha_canon.restype = ctypes.c_char_p
    if hasattr(lib, "cpp_ocr_widgets_5x7"):
        lib.cpp_ocr_widgets_5x7.argtypes = [ctypes.c_char_p]
        lib.cpp_ocr_widgets_5x7.restype = ctypes.c_char_p
    if hasattr(lib, "cpp_wcoj_freejoin_match"):
        lib.cpp_wcoj_freejoin_match.argtypes = [ctypes.c_char_p]
        lib.cpp_wcoj_freejoin_match.restype = ctypes.c_char_p
        if hasattr(lib, "cpp_slotted_ce_unify"):
            lib.cpp_slotted_ce_unify.argtypes = [ctypes.c_char_p]
            lib.cpp_slotted_ce_unify.restype = ctypes.c_char_p
        _LIB = lib
        _SHA = sha
        return _LIB


def cpp_ppr_available() -> bool:
    return _get_lib() is not None


def cpp_ppr_retrieve(
    query_tokens: Sequence[str],
    doc_token_rows: Sequence[Sequence[str]],
    *,
    limit: int = 5,
    alpha: float = 0.85,
    iters: int = 12,
) -> Optional[Dict[str, Any]]:
    lib = _get_lib()
    if lib is None:
        return None
    lines = ["\x1f".join(str(t) for t in query_tokens if t)]
    for idx, toks in enumerate(doc_token_rows):
        lines.append(f"{idx}\t" + "\x1f".join(str(t) for t in toks if t))
    payload = "\n".join(lines).encode("utf-8", errors="ignore")
    raw = lib.cpp_ppr_retrieve(payload, int(limit), float(alpha), int(iters))
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_ppr"
    out["weights"] = 0
    return out


def cpp_plotkin_lgg(expr_a: str, expr_b: str) -> Optional[Dict[str, Any]]:
    lib = _get_lib()
    if lib is None:
        return None
    raw = lib.cpp_plotkin_lgg(expr_a.encode("utf-8"), expr_b.encode("utf-8"))
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_egraph"
    out["weights"] = 0
    return out


def cpp_egraph_canon(expr: str) -> Optional[str]:
    lib = _get_lib()
    if lib is None:
        return None
    raw = lib.cpp_egraph_canon(expr.encode("utf-8"))
    return raw.decode("utf-8") if raw else None


def cpp_git_ast_congruence(hunk_rows: Sequence[Sequence[str]]) -> Optional[Dict[str, Any]]:
    """Group `(hunk_id, before_ir, after_ir)` tuples by alpha-normalized E-Graph congruence."""
    lib = _get_lib()
    if lib is None:
        return None
    lines = []
    for row in hunk_rows:
        if len(row) >= 3:
            hid = str(row[0]).replace("\t", " ").replace("\n", " ")
            b_ir = str(row[1]).replace("\t", " ").replace("\n", " ")
            a_ir = str(row[2]).replace("\t", " ").replace("\n", " ")
            lines.append(f"{hid}\t{b_ir}\t{a_ir}")
    payload = "\n".join(lines).encode("utf-8", errors="ignore")
    raw = lib.cpp_git_ast_congruence(payload)
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_vestige_congruence"
    out["weights"] = 0
    return out


def cpp_estitch_compress_batch(exprs: Sequence[str], *, min_savings: int = 1) -> Optional[Dict[str, Any]]:
    """Batch C++17 E-Stitch depth-collapse compression over IR expressions (`0` weights)."""
    lib = _get_lib()
    if lib is None:
        return None
    payload = "\n".join(str(e).replace("\n", " ") for e in exprs if e).encode("utf-8", errors="ignore")
    raw = lib.cpp_estitch_compress_batch(payload, int(min_savings))
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_estitch_batch"
    out["weights"] = 0
    return out


def cpp_delta_egraph_saturate(
    expr_a: str,
    expr_b: str = "",
    *,
    rules: Sequence[str] = (),
    max_iters: int = 12,
    max_nodes: int = 4096,
) -> Optional[Dict[str, Any]]:
    """Semi-naive DeltaNodeTracker C++17 E-Graph saturation & equivalence proof (`0` weights)."""
    lib = _get_lib()
    if lib is None or not hasattr(lib, "cpp_delta_egraph_saturate"):
        return None
    lines = [str(expr_a).replace("\n", " "), str(expr_b or "").replace("\n", " ")]
    for r in rules:
        rs = str(r).replace("\n", " ").strip()
        if rs:
            lines.append(rs)
    payload = "\n".join(lines).encode("utf-8", errors="ignore")
    raw = lib.cpp_delta_egraph_saturate(payload, int(max_iters), int(max_nodes))
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_delta_egraph"
    out["weights"] = 0
    return out


def cpp_ruler_infer_rules(
    exprs: Sequence[str] = (),
    *,
    seed_rules: Sequence[str] = (),
    max_depth: int = 2,
    max_rules: int = 16,
) -> Optional[Dict[str, Any]]:
    """Ruler-style C++17 `cvec` algebraic rewrite-rule synthesis inside `DeltaEGraph` (`0` weights)."""
    lib = _get_lib()
    if lib is None or not hasattr(lib, "cpp_ruler_infer_rules"):
        return None
    lines = [str(e).replace("\n", " ").strip() for e in exprs if str(e).strip()]
    for r in seed_rules:
        rs = str(r).replace("\n", " ").strip()
        if rs:
            lines.append(f"RULE:{rs}")
    payload = "\n".join(lines).encode("utf-8", errors="ignore")
    raw = lib.cpp_ruler_infer_rules(payload, int(max_depth), int(max_rules))
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_ruler_delta_egraph"
    out["weights"] = 0
    return out


def cpp_segment_ui_widgets_2d(
    canvas_2d: Sequence[Sequence[Any]],
    *,
    min_w: int = 2,
    min_h: int = 2,
) -> Optional[List[Dict[str, Any]]]:
    """C++17 8-connected 2D UI widget / icon segmentation (`0` weights)."""
    lib = _get_lib()
    if lib is None or not hasattr(lib, "cpp_segment_ui_widgets_2d") or not canvas_2d:
        return None
    payload = "\n".join("\t".join(str(cell) for cell in row) for row in canvas_2d).encode("utf-8", errors="ignore")
    raw = lib.cpp_segment_ui_widgets_2d(payload, int(min_w), int(min_h))
    if not raw:
        return None
    boxes = json.loads(raw.decode("utf-8"))
    out: List[Dict[str, Any]] = []
    for b in boxes:
        x0, y0, x1, y1 = b["bbox"]
        crop = [[canvas_2d[rr][cc] for cc in range(x0, x1)] for rr in range(y0, y1)]
        b["crop"] = crop
        b["backend"] = "cpp17_ui_segment"
        out.append(b)
    return out


def cpp_slotted_alpha_canon(expr: str) -> Optional[Dict[str, Any]]:
    """PLDI-2025 Slotted E-Graph alpha-equivalence + AC symmetry canonicalizer (`0` weights)."""
    lib = _get_lib()
    if lib is None or not hasattr(lib, "cpp_slotted_alpha_canon") or not expr:
        return None
    raw = lib.cpp_slotted_alpha_canon(str(expr).encode("utf-8", errors="ignore"))
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_slotted_alpha"
    out["weights"] = 0
    return out


def cpp_ocr_widgets_5x7(canvas_2d: Sequence[Sequence[Any]]) -> Optional[List[Dict[str, Any]]]:
    """C++17 deterministic 5x7 bitmap glyph OCR over quantized 2D UI grids (`0` weights)."""
    lib = _get_lib()
    if lib is None or not hasattr(lib, "cpp_ocr_widgets_5x7") or not canvas_2d:
        return None
    payload = "\n".join("\t".join(str(cell) for cell in row) for row in canvas_2d).encode("utf-8", errors="ignore")
    raw = lib.cpp_ocr_widgets_5x7(payload)
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    for tok in out:
        tok["backend"] = "cpp17_ocr_5x7"
    return out


def cpp_wcoj_freejoin_match(
    facts_or_exprs: Sequence[str],
    query_atoms: Sequence[str],
) -> Optional[Dict[str, Any]]:
    """C++17 AGM/min-fanout ordered WCOJ FreeJoin relational & e-graph pattern matcher (`0` weights)."""
    lib = _get_lib()
    if lib is None or not hasattr(lib, "cpp_wcoj_freejoin_match") or not query_atoms:
        return None
    lines = [str(x).replace("\n", " ").strip() for x in facts_or_exprs if str(x).strip()]
    lines.append("---")
    lines.extend(str(q).replace("\n", " ").strip() for q in query_atoms if str(q).strip())
    raw = lib.cpp_wcoj_freejoin_match("\n".join(lines).encode("utf-8", errors="ignore"))
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_wcoj_freejoin"
    out["weights"] = 0
    return out


def cpp_slotted_ce_unify(
    expr_a: str,
    expr_b: str,
    *,
    rules: Sequence[str] = (),
) -> Optional[Dict[str, Any]]:
    """C++17 PLDI-2025 slotted alpha-canon + DeltaEGraph + 16-pt CE-witness unification (`0` weights)."""
    lib = _get_lib()
    if lib is None or not hasattr(lib, "cpp_slotted_ce_unify") or not expr_a or not expr_b:
        return None
    lines = [str(expr_a).replace("\n", " "), str(expr_b).replace("\n", " ")]
    for r in rules:
        rs = str(r).replace("\n", " ").strip()
        if rs:
            lines.append(f"RULE:{rs}")
    raw = lib.cpp_slotted_ce_unify("\n".join(lines).encode("utf-8", errors="ignore"))
    if not raw:
        return None
    out = json.loads(raw.decode("utf-8"))
    out["backend"] = "cpp17_slotted_ce_unify"
    out["weights"] = 0
    return out


