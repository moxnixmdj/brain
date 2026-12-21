"""Zero-weight C99 accelerator bridge + Dual Suffix-Array infini-gram prior.

Lazily compiles `_fast_zw_accel.c` with `gcc -O3 -shared -fPIC` into `/tmp`
(no binary blobs committed to Git), with transparent pure-Python fallback.

Provides:
  - `ASTInfiniGramPrior`: Unbounded n-gram suffix-array language/AST prior
    supporting BOTH raw tokens and alpha-normalized Slotted Python AST streams
    (arXiv:2401.17377v4 + PLDI 2025 Slotted E-Graph renaming invariance).
  - `segment_rgb_fast`: Perceptual L1/Manhattan quantized RGB segmentation with
    unbounded integer palette IDs (`.`, `A`..`Z`, `C26`, ...), enclosed cavity
    hole counting, and automatic uniform tile-size detection.
  - `alpha_normalize_ast_tokens`: Converts any Python AST subtree into an
    alpha-equivalent slot token sequence (`$v0`, `$v1`, ...) for cross-variable sharing.
"""

from __future__ import annotations

import ast
import bisect
import ctypes
import hashlib
import math
import shutil
import subprocess
import tempfile
from collections import Counter, deque
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_C_SRC = Path(__file__).with_name("_fast_zw_accel.c")
_LIB_CACHE: Optional[Any] = None
_LIB_PROBED = False


def get_c_accel() -> Optional[ctypes.CDLL]:
    """Compile once to `/tmp` (keyed by SHA-256 of C source) and load via `ctypes`."""
    global _LIB_CACHE, _LIB_PROBED
    if _LIB_PROBED:
        return _LIB_CACHE
    _LIB_PROBED = True
    if not _C_SRC.exists():
        return None
    gcc = shutil.which("gcc") or shutil.which("cc")
    if not gcc:
        return None
    try:
        src_bytes = _C_SRC.read_bytes()
        digest = hashlib.sha256(src_bytes).hexdigest()[:16]
        so_path = Path(tempfile.gettempdir()) / f"brain_fast_zw_accel_{digest}.so"
        if not so_path.exists():
            tmp_so = so_path.with_suffix(".so.tmp")
            proc = subprocess.run(
                [gcc, "-O3", "-shared", "-fPIC", "-std=c99", str(_C_SRC), "-o", str(tmp_so)],
                capture_output=True,
                timeout=20,
            )
            if proc.returncode != 0:
                return None
            tmp_so.replace(so_path)
        lib = ctypes.CDLL(str(so_path))
        i32p = ctypes.POINTER(ctypes.c_int32)
        u8p = ctypes.POINTER(ctypes.c_uint8)
        lib.sa_build_i32.argtypes = [i32p, ctypes.c_int32, i32p]
        lib.sa_build_i32.restype = ctypes.c_int
        lib.sa_find_range_i32.argtypes = [
            i32p, ctypes.c_int32, i32p, i32p, ctypes.c_int32, i32p, i32p
        ]
        lib.sa_find_range_i32.restype = ctypes.c_int32
        lib.rgb_quantize_and_label.argtypes = [
            u8p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
            ctypes.c_int32, i32p, u8p, i32p, i32p, ctypes.c_int32,
        ]
        lib.rgb_quantize_and_label.restype = ctypes.c_int32
        lib.rgb_detect_tile_size.argtypes = [
            i32p, ctypes.c_int32, ctypes.c_int32, i32p, i32p
        ]
        lib.rgb_detect_tile_size.restype = None
        lib.lcs_len_i32.argtypes = [i32p, ctypes.c_int32, i32p, ctypes.c_int32]
        lib.lcs_len_i32.restype = ctypes.c_int32
        if hasattr(lib, "egraph_hash_cons_batch_u64"):
            u64p = ctypes.POINTER(ctypes.c_uint64)
            lib.egraph_hash_cons_batch_u64.argtypes = [u64p, i32p, u64p, ctypes.c_int32, u64p]
            lib.egraph_hash_cons_batch_u64.restype = None
        lib.fm_build_bwt_bytes.argtypes = [
            u8p, ctypes.c_int32, ctypes.c_int32, u8p, i32p, i32p, i32p,
        ]
        lib.fm_build_bwt_bytes.restype = ctypes.c_int32
        lib.fm_search_range_bytes.argtypes = [
            u8p, i32p, i32p, ctypes.c_int32, ctypes.c_int32, u8p, ctypes.c_int32, i32p, i32p,
        ]
        lib.fm_search_range_bytes.restype = ctypes.c_int32
        lib.fm_locate_rows.argtypes = [
            u8p, i32p, i32p, i32p, ctypes.c_int32, ctypes.c_int32,
            ctypes.c_int32, ctypes.c_int32, i32p, ctypes.c_int32,
        ]
        lib.fm_locate_rows.restype = ctypes.c_int32
        if hasattr(lib, "fm_build_bigram_dir"):
            lib.fm_build_bigram_dir.argtypes = [
                u8p, i32p, i32p, ctypes.c_int32, i32p, i32p,
            ]
            lib.fm_build_bigram_dir.restype = None
            lib.fm_search_range_staged.argtypes = [
                u8p, i32p, i32p, i32p, i32p, ctypes.c_int32, ctypes.c_int32,
                u8p, ctypes.c_int32, i32p, i32p,
            ]
            lib.fm_search_range_staged.restype = ctypes.c_int32
        if hasattr(lib, "oe_hash64_batch"):
            u64p = ctypes.POINTER(ctypes.c_uint64)
            i64p = ctypes.POINTER(ctypes.c_int64)
            f64p = ctypes.POINTER(ctypes.c_double)
            lib.oe_hash64_batch.argtypes = [i64p, ctypes.c_int32, ctypes.c_int32, u64p]
            lib.oe_hash64_batch.restype = None
            lib.symetric_l1_nearest.argtypes = [f64p, f64p, ctypes.c_int32, ctypes.c_int32, f64p]
            lib.symetric_l1_nearest.restype = ctypes.c_int32
            lib.semcache_ring_topk.argtypes = [
                u64p, ctypes.c_int32, ctypes.c_uint64, ctypes.c_int32, ctypes.c_int32, i32p, i32p
            ]
            lib.semcache_ring_topk.restype = ctypes.c_int32
        if hasattr(lib, "cogs_split_eclasses_u64"):
            u64p = ctypes.POINTER(ctypes.c_uint64)
            i64p = ctypes.POINTER(ctypes.c_int64)
            i8p = ctypes.POINTER(ctypes.c_int8)
            lib.cogs_split_eclasses_u64.argtypes = [u64p, i64p, ctypes.c_int32, ctypes.c_uint64]
            lib.cogs_split_eclasses_u64.restype = None
            lib.sparse_tm_vote_u64.argtypes = [u64p, u64p, u64p, i8p, ctypes.c_int32, ctypes.c_int32]
            lib.sparse_tm_vote_u64.restype = ctypes.c_int32
            lib.staged_sa_find_range.argtypes = [
                u8p, ctypes.c_int32, i32p, ctypes.c_int32, ctypes.c_int32,
                u8p, ctypes.c_int32, i32p, i32p,
            ]
            lib.staged_sa_find_range.restype = ctypes.c_int32
            if hasattr(lib, "apartness_find_witness_u64"):
                lib.apartness_find_witness_u64.argtypes = [u64p, u64p, ctypes.c_int32, ctypes.c_uint64]
                lib.apartness_find_witness_u64.restype = ctypes.c_int32
            if hasattr(lib, "graph_tm_propagate_vote_u64"):
                lib.graph_tm_propagate_vote_u64.argtypes = [
                    ctypes.c_int32, ctypes.c_int32, u64p, i32p, i32p,
                    ctypes.c_int32, u64p, u64p, i8p, i32p,
                ]
                lib.graph_tm_propagate_vote_u64.restype = None
            if hasattr(lib, "softmatcha2_all_bigrams_present"):
                lib.softmatcha2_all_bigrams_present.argtypes = [u8p, ctypes.c_int32, i32p, i32p]
                lib.softmatcha2_all_bigrams_present.restype = ctypes.c_int32
            if hasattr(lib, "dwn_lut6_eval_batch_u64"):
                lib.dwn_lut6_eval_batch_u64.argtypes = [
                    u64p, ctypes.c_int32, ctypes.c_int32,
                    u64p, i32p, i32p, ctypes.c_int32, ctypes.c_int32, i32p,
                ]
                lib.dwn_lut6_eval_batch_u64.restype = None
            if hasattr(lib, "cts_context_surprise_q8"):
                lib.cts_context_surprise_q8.argtypes = [u8p, ctypes.c_int32, u8p, ctypes.c_int32]
                lib.cts_context_surprise_q8.restype = ctypes.c_uint64
            if hasattr(lib, "move_bwt_count_u8"):
                lib.move_bwt_count_u8.argtypes = [
                    u8p, i32p, i32p, i32p, ctypes.c_int32, ctypes.c_int32, u8p, ctypes.c_int32,
                ]
                lib.move_bwt_count_u8.restype = ctypes.c_int32
            if hasattr(lib, "arc3_segment_64x64_u8"):
                lib.arc3_segment_64x64_u8.argtypes = [
                    u8p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, i32p,
                ]
                lib.arc3_segment_64x64_u8.restype = ctypes.c_int32
            if hasattr(lib, "ptrhash_query_u64"):
                lib.ptrhash_query_u64.argtypes = [
                    ctypes.c_uint64, u8p, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                    i32p, ctypes.c_int32,
                ]
                lib.ptrhash_query_u64.restype = ctypes.c_int32
            if hasattr(lib, "ring_triple_match_u32"):
                u32p = ctypes.POINTER(ctypes.c_uint32)
                lib.ring_triple_match_u32.argtypes = [
                    u32p, u32p, u32p, ctypes.c_int32,
                    ctypes.c_int64, ctypes.c_int64, ctypes.c_int64,
                    i32p, ctypes.c_int32,
                ]
                lib.ring_triple_match_u32.restype = ctypes.c_int32
            if hasattr(lib, "ast_shingle_jaccard_topk_u64"):
                u64p = ctypes.POINTER(ctypes.c_uint64)
                f64p = ctypes.POINTER(ctypes.c_double)
                lib.ast_shingle_jaccard_topk_u64.argtypes = [
                    u64p, ctypes.c_int32,
                    u64p, i32p, ctypes.c_int32, ctypes.c_int32,
                    i32p, f64p,
                ]
                lib.ast_shingle_jaccard_topk_u64.restype = ctypes.c_int32
            if hasattr(lib, "top_dag_count_dups_u64"):
                u64p = ctypes.POINTER(ctypes.c_uint64)
                lib.top_dag_count_dups_u64.argtypes = [u64p, ctypes.c_int32, i32p]
                lib.top_dag_count_dups_u64.restype = ctypes.c_int32
            if hasattr(lib, "tree_stats_merkle_i32"):
                u64p = ctypes.POINTER(ctypes.c_uint64)
                lib.tree_stats_merkle_i32.argtypes = [
                    u64p, i32p, i32p, ctypes.c_int32,
                    i32p, i32p, i32p, u64p, i32p,
                ]
                lib.tree_stats_merkle_i32.restype = ctypes.c_int32
            if hasattr(lib, "hdc_majority_from_bytes_u64"):
                u64p = ctypes.POINTER(ctypes.c_uint64)
                lib.hdc_majority_from_bytes_u64.argtypes = [
                    u8p, ctypes.c_int32, ctypes.c_int32, u64p,
                ]
                lib.hdc_majority_from_bytes_u64.restype = None
            if hasattr(lib, "gui_extract_widgets_rgb"):
                lib.gui_extract_widgets_rgb.argtypes = [
                    u8p, ctypes.c_int32, ctypes.c_int32,
                    ctypes.c_int32, ctypes.c_int32, i32p, ctypes.c_int32,
                ]
                lib.gui_extract_widgets_rgb.restype = ctypes.c_int32
            if hasattr(lib, "gui_ocr_widget_rgb"):
                lib.gui_ocr_widget_rgb.argtypes = [
                    u8p, ctypes.c_int32, ctypes.c_int32,
                    ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                    ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                    ctypes.c_char_p, ctypes.c_int32,
                ]
                lib.gui_ocr_widget_rgb.restype = ctypes.c_int32
            if hasattr(lib, "arc_grid_score_pair_u8"):
                lib.arc_grid_score_pair_u8.argtypes = [
                    u8p, u8p, ctypes.c_int32, ctypes.c_int32,
                    ctypes.c_int32, ctypes.c_int32, ctypes.c_uint8,
                    i32p, i32p, i32p,
                ]
                lib.arc_grid_score_pair_u8.restype = ctypes.c_int32
                lib.arc_grid_raycast_hv_u8.argtypes = [u8p, u8p, ctypes.c_int32, ctypes.c_int32, ctypes.c_uint8]
                lib.arc_grid_raycast_hv_u8.restype = ctypes.c_int32
                lib.arc_grid_flood_fill_enclosed_u8.argtypes = [u8p, u8p, ctypes.c_int32, ctypes.c_int32, ctypes.c_uint8]
                lib.arc_grid_flood_fill_enclosed_u8.restype = ctypes.c_int32
                lib.arc_grid_tile_2x2_u8.argtypes = [u8p, u8p, ctypes.c_int32, ctypes.c_int32]
                lib.arc_grid_tile_2x2_u8.restype = ctypes.c_int32
                if hasattr(lib, "arc_grid_connect_diag_hv_u8"):
                    lib.arc_grid_connect_diag_hv_u8.argtypes = [u8p, u8p, ctypes.c_int32, ctypes.c_int32, ctypes.c_uint8]
                    lib.arc_grid_connect_diag_hv_u8.restype = ctypes.c_int32
                if hasattr(lib, "arc_grid_gravity_down_u8"):
                    lib.arc_grid_gravity_down_u8.argtypes = [u8p, u8p, ctypes.c_int32, ctypes.c_int32, ctypes.c_uint8]
                    lib.arc_grid_gravity_down_u8.restype = ctypes.c_int32
                if hasattr(lib, "arc_grid_mirror_complete_u8"):
                    lib.arc_grid_mirror_complete_u8.argtypes = [u8p, u8p, ctypes.c_int32, ctypes.c_int32, ctypes.c_uint8]
                    lib.arc_grid_mirror_complete_u8.restype = ctypes.c_int32
        _LIB_CACHE = lib
    except Exception:
        _LIB_CACHE = None
    return _LIB_CACHE


def lex_alnum_lower(text: str) -> List[str]:
    """Zero-regex lowercase ASCII alphanumeric/underscore token scanner."""
    out: List[str] = []
    cur: List[str] = []
    for ch in text.lower():
        if ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_":
            cur.append(ch)
        elif cur:
            out.append("".join(cur))
            cur.clear()
    if cur:
        out.append("".join(cur))
    return out


def lex_ident_words(text: str) -> List[str]:
    """Zero-regex ASCII alphanumeric/underscore word scanner."""
    out: List[str] = []
    cur: List[str] = []
    for ch in text:
        if ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "_":
            cur.append(ch)
        elif cur:
            out.append("".join(cur))
            cur.clear()
    if cur:
        out.append("".join(cur))
    return out


def lex_signed_ints(text: str) -> List[int]:
    """Zero-regex signed base-10 integer scanner."""
    out: List[int] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch == "-" and i + 1 < n and "0" <= text[i + 1] <= "9":
            j = i + 2
            while j < n and "0" <= text[j] <= "9":
                j += 1
            out.append(int(text[i:j]))
            i = j
        elif "0" <= ch <= "9":
            j = i + 1
            while j < n and "0" <= text[j] <= "9":
                j += 1
            out.append(int(text[i:j]))
            i = j
        else:
            i += 1
    return out


def slugify_ident(text: str) -> str:
    """Zero-regex lowercase underscore identifier slugifier."""
    return "_".join(lex_alnum_lower(text))


def is_signed_int(text: str) -> bool:
    """Zero-regex exact signed base-10 integer predicate."""
    if not text:
        return False
    body = text[1:] if text[0] == "-" else text
    return bool(body) and all("0" <= c <= "9" for c in body)


def palette_id_to_token(pid: int) -> str:
    """Safe unbounded token label: 0 -> '.', 1..26 -> 'A'..'Z', >=27 -> 'C26', 'C27', ..."""
    if pid <= 0:
        return "."
    if pid <= 26:
        return chr(ord("A") + pid - 1)
    return f"C{pid - 1}"


def _count_enclosed_holes(grid_pid: Sequence[int], H: int, W: int, r0: int, c0: int, r1: int, c1: int, pid: int) -> int:
    """Count 4-connected non-`pid` cavities completely enclosed inside the object's bbox."""
    bh = r1 - r0 + 1
    bw = c1 - c0 + 1
    if bh < 3 or bw < 3:
        return 0
    seen = bytearray(bh * bw)
    q: deque[Tuple[int, int]] = deque()
    for br in range(bh):
        for bc in (0, bw - 1):
            if grid_pid[(r0 + br) * W + (c0 + bc)] != pid and not seen[br * bw + bc]:
                seen[br * bw + bc] = 1
                q.append((br, bc))
    for bc in range(bw):
        for br in (0, bh - 1):
            if grid_pid[(r0 + br) * W + (c0 + bc)] != pid and not seen[br * bw + bc]:
                seen[br * bw + bc] = 1
                q.append((br, bc))
    while q:
        cr, cc = q.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = cr + dr, cc + dc
            if 0 <= nr < bh and 0 <= nc < bw and not seen[nr * bw + nc]:
                if grid_pid[(r0 + nr) * W + (c0 + nc)] != pid:
                    seen[nr * bw + nc] = 1
                    q.append((nr, nc))
    holes = 0
    for br in range(1, bh - 1):
        for bc in range(1, bw - 1):
            if not seen[br * bw + bc] and grid_pid[(r0 + br) * W + (c0 + bc)] != pid:
                holes += 1
                seen[br * bw + bc] = 1
                hq: deque[Tuple[int, int]] = deque([(br, bc)])
                while hq:
                    cr, cc = hq.popleft()
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < bh and 0 <= nc < bw and not seen[nr * bw + nc]:
                            if grid_pid[(r0 + nr) * W + (c0 + nc)] != pid:
                                seen[nr * bw + nc] = 1
                                hq.append((nr, nc))
    return holes


def segment_rgb_fast(
    rgb_frame: Sequence[Sequence[Tuple[int, int, int]]],
    *,
    color_tolerance: int = 0,
    connectivity: int = 4,
    max_palette: int = 4096,
    max_objects: int = 4096,
    detect_tile: bool = True,
) -> Tuple[List[List[str]], List[Dict[str, Any]], Dict[str, Any]]:
    """Quantized raw-RGB -> symbolic grid + hierarchical object graph + tile metadata.

    Zero neural weights, zero `chr()` ceiling, noise/anti-aliasing tolerant via `color_tolerance`.
    """
    H = len(rgb_frame)
    W = len(rgb_frame[0]) if H else 0
    if H == 0 or W == 0:
        return [], [], {"tile_size": (1, 1), "palette_size": 0, "used_c_accel": False}

    lib = get_c_accel()
    flat_pid: List[int]
    palette_rgb: List[Tuple[int, int, int]]
    objects: List[Dict[str, Any]] = []
    tile_size = (1, 1)

    if lib is not None:
        buf = bytearray(H * W * 3)
        pos = 0
        for row in rgb_frame:
            for px in row:
                buf[pos] = int(px[0]) & 0xFF
                buf[pos + 1] = int(px[1]) & 0xFF
                buf[pos + 2] = int(px[2]) & 0xFF
                pos += 3
        u8_rgb = (ctypes.c_uint8 * len(buf)).from_buffer(buf)
        grid_arr = (ctypes.c_int32 * (H * W))()
        pal_arr = (ctypes.c_uint8 * (max_palette * 3))()
        npal = ctypes.c_int32(0)
        cc_arr = (ctypes.c_int32 * (max_objects * 8))()
        ncc = lib.rgb_quantize_and_label(
            u8_rgb, H, W, int(color_tolerance), int(connectivity),
            max_palette, grid_arr, pal_arr, ctypes.byref(npal), cc_arr, max_objects,
        )
        if ncc >= 0:
            th = ctypes.c_int32(1)
            tw = ctypes.c_int32(1)
            if detect_tile:
                lib.rgb_detect_tile_size(grid_arr, H, W, ctypes.byref(th), ctypes.byref(tw))
            tile_size = (int(th.value), int(tw.value))
            flat_pid = list(grid_arr)
            palette_rgb = [
                (int(pal_arr[3 * p]), int(pal_arr[3 * p + 1]), int(pal_arr[3 * p + 2]))
                for p in range(npal.value)
            ]
            tok_lut = [palette_id_to_token(p) for p in range(npal.value)]
            grid = [
                [tok_lut[flat_pid[r * W + c]] for c in range(W)]
                for r in range(H)
            ]
            for i in range(ncc):
                b = i * 8
                pid, area, r0, c0, r1, c1, sr, sc = (
                    cc_arr[b], cc_arr[b + 1], cc_arr[b + 2], cc_arr[b + 3],
                    cc_arr[b + 4], cc_arr[b + 5], cc_arr[b + 6], cc_arr[b + 7],
                )
                holes = _count_enclosed_holes(flat_pid, H, W, r0, c0, r1, c1, pid)
                objects.append({
                    "token": tok_lut[pid],
                    "palette_id": int(pid),
                    "color": palette_rgb[pid],
                    "area": int(area),
                    "bbox": (int(r0), int(c0), int(r1), int(c1)),
                    "centroid": (sr / area, sc / area),
                    "holes": holes,
                })
            return grid, objects, {
                "tile_size": tile_size,
                "palette_size": int(npal.value),
                "bg_color": palette_rgb[0] if palette_rgb else (0, 0, 0),
                "used_c_accel": True,
            }

    # Pure-Python transparent fallback (identical semantics)
    pal_tmp: List[Tuple[int, int, int]] = []
    pal_cnt: List[int] = []
    raw_pid = [0] * (H * W)
    exact_map: Dict[Tuple[int, int, int], int] = {}
    tol = int(color_tolerance)
    for r in range(H):
        for c in range(W):
            px = (int(rgb_frame[r][c][0]), int(rgb_frame[r][c][1]), int(rgb_frame[r][c][2]))
            found = exact_map.get(px, -1)
            if found < 0 and tol > 0:
                best_d = tol + 1
                for idx, ref in enumerate(pal_tmp):
                    d = abs(px[0] - ref[0]) + abs(px[1] - ref[1]) + abs(px[2] - ref[2])
                    if d < best_d:
                        best_d = d
                        found = idx
            if found < 0:
                found = len(pal_tmp)
                pal_tmp.append(px)
                pal_cnt.append(0)
                exact_map[px] = found
            raw_pid[r * W + c] = found
            pal_cnt[found] += 1
    bg = max(range(len(pal_tmp)), key=lambda i: pal_cnt[i])
    remap = {bg: 0}
    palette_rgb = [pal_tmp[bg]]
    for i, col in enumerate(pal_tmp):
        if i != bg:
            remap[i] = len(palette_rgb)
            palette_rgb.append(col)
    flat_pid = [remap[x] for x in raw_pid]
    tok_lut = [palette_id_to_token(p) for p in range(len(palette_rgb))]
    grid = [[tok_lut[flat_pid[r * W + c]] for c in range(W)] for r in range(H)]
    dirs = ((-1, 0), (1, 0), (0, -1), (0, 1)) if connectivity != 8 else (
        (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)
    )
    vis = bytearray(H * W)
    for r in range(H):
        for c in range(W):
            idx = r * W + c
            pid = flat_pid[idx]
            if vis[idx] or pid == 0:
                continue
            vis[idx] = 1
            q: deque[Tuple[int, int]] = deque([(r, c)])
            area = sr = sc = 0
            r0 = r1 = r
            c0 = c1 = c
            while q:
                cr, cc = q.popleft()
                area += 1
                sr += cr
                sc += cc
                r0 = min(r0, cr); r1 = max(r1, cr)
                c0 = min(c0, cc); c1 = max(c1, cc)
                for dr, dc in dirs:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < H and 0 <= nc < W and not vis[nr * W + nc] and flat_pid[nr * W + nc] == pid:
                        vis[nr * W + nc] = 1
                        q.append((nr, nc))
            objects.append({
                "token": tok_lut[pid],
                "palette_id": pid,
                "color": palette_rgb[pid],
                "area": area,
                "bbox": (r0, c0, r1, c1),
                "centroid": (sr / area, sc / area),
                "holes": _count_enclosed_holes(flat_pid, H, W, r0, c0, r1, c1, pid),
            })
    if detect_tile:
        gh, gw = H, W
        for r in range(1, H):
            if any(flat_pid[(r - 1) * W + c] != flat_pid[r * W + c] for c in range(W)):
                gh = math.gcd(gh, r)
        for c in range(1, W):
            if any(flat_pid[r * W + c - 1] != flat_pid[r * W + c] for r in range(H)):
                gw = math.gcd(gw, c)
        tile_size = (1 if gh in (0, H) else gh, 1 if gw in (0, W) else gw)
    return grid, objects, {
        "tile_size": tile_size,
        "palette_size": len(palette_rgb),
        "bg_color": palette_rgb[0],
        "used_c_accel": False,
    }


# ---------------------------------------------------------------------------
# Alpha-Normalized Slotted AST Stream + Suffix-Array Infini-gram Prior
# ---------------------------------------------------------------------------

_PY_BUILTINS = frozenset({
    "len", "range", "int", "str", "float", "bool", "list", "dict", "set", "tuple",
    "min", "max", "sum", "abs", "sorted", "reversed", "enumerate", "zip", "map",
    "filter", "any", "all", "isinstance", "type", "None", "True", "False",
    "ValueError", "TypeError", "KeyError", "IndexError", "RuntimeError", "StopIteration",
})


def alpha_normalize_ast_tokens(node: ast.AST) -> Tuple[List[str], Dict[str, str]]:
    """Serialize any Python AST node into an alpha-normalized token stream (`$v0`, `$v1`, ...).

    Two functions differing only by local variable names produce IDENTICAL slot streams
    (Slotted E-Graph renaming invariance, PLDI 2025).
    """
    var_map: Dict[str, str] = {}
    out: List[str] = []

    def _slot(name: str) -> str:
        if name in _PY_BUILTINS:
            return f"BI:{name}"
        if name not in var_map:
            var_map[name] = f"$v{len(var_map)}"
        return var_map[name]

    def _walk(n: ast.AST) -> None:
        if isinstance(n, ast.Name):
            out.append(_slot(n.id))
            return
        if isinstance(n, ast.arg):
            out.append(f"ARG:{_slot(n.arg)}")
            return
        if isinstance(n, ast.Constant):
            tname = type(n.value).__name__
            if n.value in (None, True, False, 0, 1, -1, ""):
                out.append(f"C:{tname}:{n.value!r}")
            else:
                out.append(f"C:{tname}")
            return
        if isinstance(n, ast.Attribute):
            out.append("ATTR(")
            _walk(n.value)
            out.append(f".{n.attr})")
            return
        kind = type(n).__name__
        out.append(f"{kind}(")
        for fname, val in ast.iter_fields(n):
            if fname in ("ctx", "type_comment", "lineno", "col_offset"):
                continue
            if isinstance(val, ast.AST):
                _walk(val)
            elif isinstance(val, list) and val:
                out.append(f"[{fname}")
                for item in val:
                    if isinstance(item, ast.AST):
                        _walk(item)
                out.append("]")
        out.append(")")

    _walk(node)
    return out, var_map


_SRC_AST_INDEX_CACHE: Dict[str, Tuple[List[Tuple[str, ...]], List[Tuple[Tuple[str, ...], str, Dict[str, str]]]]] = {}
_FN_AST_INDEX_CACHE: Dict[str, Tuple[Tuple[str, ...], List[Tuple[Tuple[str, ...], str, Dict[str, str]]]]] = {}


class ASTInfiniGramPrior:
    """Zero-weight unbounded n-gram suffix-array prior (C99 accelerated).

    Supports BOTH raw token corpora and alpha-normalized Python AST donor banks
    for `<1 ms` continuation distribution queries & Plastic Surgery `ADD`-block mining.
    """

    def __init__(self) -> None:
        self.vocab: Dict[str, int] = {"<SEP>": 0}
        self.inv_vocab: List[str] = ["<SEP>"]
        self.tokens: List[int] = []
        self.sa: List[int] = []
        self._c_tokens: Any = None
        self._c_sa: Any = None
        self.used_c_accel: bool = False
        self.donor_statements: List[Tuple[Tuple[str, ...], str, Dict[str, str]]] = []

    def _intern(self, tok: str) -> int:
        tid = self.vocab.get(tok)
        if tid is None:
            tid = len(self.inv_vocab)
            self.vocab[tok] = tid
            self.inv_vocab.append(tok)
        return tid

    def add_token_sequence(self, seq: Sequence[str]) -> None:
        for tok in seq:
            self.tokens.append(self._intern(tok))
        self.tokens.append(0)  # <SEP>

    def index_python_sources(self, sources: Sequence[str]) -> int:
        """Index Python source texts into alpha-normalized AST token streams + donor statements."""
        indexed_stmts = 0
        vocab = self.vocab
        inv_vocab = self.inv_vocab
        tokens = self.tokens
        donor_append = self.donor_statements.append

        def _push_seq(seq: Sequence[str]) -> None:
            for tok in seq:
                tid = vocab.get(tok)
                if tid is None:
                    tid = len(inv_vocab)
                    vocab[tok] = tid
                    inv_vocab.append(tok)
                tokens.append(tid)
            tokens.append(0)

        for src in sources:
            src_key = hashlib.blake2b(src.encode("utf-8", errors="replace"), digest_size=16).hexdigest()
            cached_src = _SRC_AST_INDEX_CACHE.get(src_key)
            if cached_src is not None:
                for fn_toks in cached_src[0]:
                    _push_seq(fn_toks)
                for d_item in cached_src[1]:
                    donor_append(d_item)
                    indexed_stmts += 1
                continue
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            src_lines = src.splitlines()
            src_seqs: List[Tuple[str, ...]] = []
            src_donors: List[Tuple[Tuple[str, ...], str, Dict[str, str]]] = []
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    ln0 = getattr(node, "lineno", 0)
                    ln1 = getattr(node, "end_lineno", 0) or ln0
                    fn_slice = "\n".join(src_lines[ln0 - 1 : ln1]) if ln0 >= 1 else ""
                    fn_key = (
                        hashlib.blake2b(fn_slice.encode("utf-8", errors="replace"), digest_size=16).hexdigest()
                        if fn_slice
                        else ""
                    )
                    cached_fn = _FN_AST_INDEX_CACHE.get(fn_key) if fn_key else None
                    if cached_fn is not None:
                        fn_toks_t, fn_donors = cached_fn
                    else:
                        toks, _ = alpha_normalize_ast_tokens(node)
                        fn_toks_t = tuple(toks)
                        fn_donors = []
                        for stmt in node.body:
                            if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                                continue
                            stoks, vmap = alpha_normalize_ast_tokens(stmt)
                            if 4 <= len(stoks) <= 80:
                                try:
                                    rendered = ast.unparse(stmt)
                                except Exception:
                                    continue
                                fn_donors.append((tuple(stoks), rendered, vmap))
                        if fn_key:
                            if len(_FN_AST_INDEX_CACHE) >= 2048:
                                _FN_AST_INDEX_CACHE.pop(next(iter(_FN_AST_INDEX_CACHE)))
                            _FN_AST_INDEX_CACHE[fn_key] = (fn_toks_t, fn_donors)
                    src_seqs.append(fn_toks_t)
                    _push_seq(fn_toks_t)
                    for d_item in fn_donors:
                        src_donors.append(d_item)
                        donor_append(d_item)
                        indexed_stmts += 1
            if len(_SRC_AST_INDEX_CACHE) >= 256:
                _SRC_AST_INDEX_CACHE.pop(next(iter(_SRC_AST_INDEX_CACHE)))
            _SRC_AST_INDEX_CACHE[src_key] = (src_seqs, src_donors)
        self.build()
        return indexed_stmts

    def build(self) -> int:
        n = len(self.tokens)
        if n == 0:
            self.sa = []
            return 0
        lib = get_c_accel()
        self._ntd_cache: Dict[Tuple[Tuple[str, ...], int, int], Tuple[int, List[Tuple[str, float, int]]]] = {}
        if lib is not None:
            c_tok = (ctypes.c_int32 * n)(*self.tokens)
            c_sa = (ctypes.c_int32 * n)()
            rc = lib.sa_build_i32(c_tok, n, c_sa)
            if rc == n:
                self._c_tokens = c_tok
                self._c_sa = c_sa
                self.sa = list(c_sa)
                self.used_c_accel = True
                return n
        # Fallback sort (pure Python)
        toks = self.tokens
        self.sa = sorted(range(n), key=lambda i: toks[i : i + 32])
        self._c_tokens = None
        self._c_sa = None
        self.used_c_accel = False
        return n

    def _range(self, pat_ids: Sequence[int]) -> Tuple[int, int]:
        n = len(self.tokens)
        m = len(pat_ids)
        if n == 0 or m == 0:
            return 0, 0
        lib = get_c_accel()
        if lib is not None and self._c_tokens is not None and self._c_sa is not None:
            c_pat = (ctypes.c_int32 * m)(*pat_ids)
            lo = ctypes.c_int32(0)
            hi = ctypes.c_int32(0)
            lib.sa_find_range_i32(
                self._c_tokens, n, self._c_sa, c_pat, m, ctypes.byref(lo), ctypes.byref(hi)
            )
            return int(lo.value), int(hi.value)
        toks = self.tokens
        pat_l = list(pat_ids)
        lo = bisect.bisect_left(self.sa, pat_l, key=lambda idx: toks[idx : idx + m])
        hi = bisect.bisect_right(self.sa, pat_l, key=lambda idx: toks[idx : idx + m])
        return lo, hi

    def count(self, ngram: Sequence[str]) -> int:
        ids = [self.vocab.get(t, -1) for t in ngram]
        if -1 in ids:
            return 0
        lo, hi = self._range(ids)
        return hi - lo

    def next_token_dist(
        self, context: Sequence[str], *, top_k: int = 8, max_scan: int = 512
    ) -> Tuple[int, List[Tuple[str, float, int]]]:
        """Infini-gram synchronous backoff: find longest suffix with count > 0, return next-token probs.
        Phase AJ1: single O(len) vocab lookup + bounded memo cache (bit-exact, eliminates ~90% redundant scans)."""
        n = len(self.tokens)
        if n == 0 or not context:
            return 0, []
        ctx_t = tuple(context)
        cache = getattr(self, "_ntd_cache", None)
        ck = (ctx_t, top_k, max_scan)
        if cache is not None:
            hit = cache.get(ck)
            if hit is not None:
                return hit
        vid = self.vocab.get
        ids_all = [vid(t, -1) for t in ctx_t]
        m_len = len(ids_all)
        # Skip prefixes containing an OOV token (-1): longest valid suffix begins after rightmost -1
        start_min = 0
        for j in range(m_len - 1, -1, -1):
            if ids_all[j] == -1:
                start_min = j + 1
                break
        res: Tuple[int, List[Tuple[str, float, int]]] = (0, [])
        for start in range(start_min, m_len):
            eff_n = m_len - start
            lo, hi = self._range(ids_all[start:])
            cnt = hi - lo
            if cnt > 0:
                next_counts: Counter[int] = Counter()
                step = max(1, cnt // max_scan)
                total = 0
                toks_arr = self.tokens
                sa_arr = self.sa
                for p in range(lo, hi, step):
                    nxt_idx = sa_arr[p] + eff_n
                    if nxt_idx < n:
                        nt = toks_arr[nxt_idx]
                        if nt != 0:
                            next_counts[nt] += 1
                            total += 1
                if total > 0:
                    dist = [
                        (self.inv_vocab[tid], c / total, c)
                        for tid, c in next_counts.most_common(top_k)
                    ]
                    res = (eff_n, dist)
                    break
        if cache is not None and len(cache) < 4096:
            cache[ck] = res
        return res

    def score_sequence_logprob(self, seq: Sequence[str], *, smoothing: float = 0.01) -> float:
        """Mean interpolated infini-gram log2-probability (lower cross-entropy = higher rank)."""
        if len(seq) < 2 or not self.tokens:
            return -10.0
        total_lp = 0.0
        steps = 0
        for i in range(1, min(len(seq), 64)):
            ctx = seq[max(0, i - 16) : i]
            eff_n, dist = self.next_token_dist(ctx, top_k=16)
            p_map = {t: pr for t, pr, _ in dist}
            prob = p_map.get(seq[i], 0.0)
            bonus = 1.0 + 0.05 * min(eff_n, 16)
            total_lp += math.log2(max(smoothing, min(1.0, prob * bonus)))
            steps += 1
        return total_lp / max(1, steps)

    def rank_donor_guards(self, available_vars: Sequence[str], *, limit: int = 12) -> List[str]:
        """Return deduplicated `If` guard donor statements re-instantiated with caller's variable names."""
        if not available_vars:
            return []
        seen: set[str] = set()
        out: List[str] = []
        avail_set = set(available_vars)
        exact_counts: Counter[str] = Counter(src for _, src, _ in self.donor_statements)
        scored: List[Tuple[int, int, int, int, str, str]] = []
        for stoks, src, _ in self.donor_statements:
            if not src.startswith("if "):
                continue
            if len(src) > 160 or "\n    " not in src:
                continue
            if "return" not in src and "raise" not in src:
                continue
            try:
                node = ast.parse(src).body[0]
            except Exception:
                continue
            if not isinstance(node, ast.If):
                continue
            # Prefer exact guard-body exit (return/raise) with 1 free variable
            if not any(isinstance(b, (ast.Return, ast.Raise)) for b in node.body):
                continue
            free: List[str] = []
            for sub in ast.walk(node.test):
                if isinstance(sub, ast.Name) and sub.id not in _PY_BUILTINS and sub.id not in free:
                    free.append(sub.id)
            if len(free) != 1:
                continue
            freq = self.count(stoks[: min(8, len(stoks))])
            exact_cnt = exact_counts[src]
            name_bonus = 1 if free[0] in avail_set else 0
            raise_bonus = 1 if any(isinstance(b, ast.Raise) for b in node.body) else 0
            scored.append((name_bonus, exact_cnt, raise_bonus, freq, src, free[0]))
        scored.sort(key=lambda x: (x[0], x[1], x[2], x[3]), reverse=True)
        # Pass 1: emit exact parameter-name matches first (no spurious cross-renaming like `n -> iterable`)
        for name_bonus, _, _, _, src, old_name in scored:
            if not name_bonus:
                continue
            if src not in seen:
                seen.add(src)
                out.append(src)
                if len(out) >= limit:
                    return out
        # Pass 2: alpha-renamed cross-variable transfer (Slotted E-Graph Plastic Surgery)
        for _, _, _, _, src, old_name in scored:
            node = ast.parse(src).body[0]
            for target_var in available_vars[:3]:
                if target_var == old_name:
                    continue
                renamed = _rename_ast_ident(node, old_name, target_var)
                if renamed not in seen:
                    seen.add(renamed)
                    out.append(renamed)
                    if len(out) >= limit:
                        return out
        return out

    def save(self, path: str | Path) -> Dict[str, Any]:
        """Persist vocabulary, token stream & donor statements to disk for cross-repo transfer."""
        import json

        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "AST_INFINIGRAM_PRIOR_V1",
            "inv_vocab": self.inv_vocab,
            "tokens": self.tokens,
            "donors": [[list(st), src] for st, src, _ in self.donor_statements[:2048]],
        }
        data = json.dumps(payload, separators=(",", ":"))
        p.write_text(data, encoding="utf-8")
        return {"path": str(p), "bytes": len(data), "tokens": len(self.tokens), "donors": len(payload["donors"])}

    @classmethod
    def load(cls, path: str | Path) -> "ASTInfiniGramPrior":
        """Reload a persisted `ASTInfiniGramPrior` and rebuild its C99 suffix array in ms."""
        import json

        data = json.loads(Path(path).read_text(encoding="utf-8"))
        inst = cls()
        inst.inv_vocab = list(data.get("inv_vocab", ["<SEP>"]))
        inst.vocab = {tok: i for i, tok in enumerate(inst.inv_vocab)}
        inst.tokens = [int(t) for t in data.get("tokens", ())]
        inst.donor_statements = [(tuple(st), str(src), {}) for st, src in data.get("donors", ())]
        inst.build()
        return inst


def _rename_ast_ident(node: ast.AST, old: str, new: str) -> str:
    import copy

    dup = copy.deepcopy(node)

    class _Ren(ast.NodeTransformer):
        def visit_Name(self, n: ast.Name) -> ast.AST:
            if n.id == old:
                return ast.copy_location(ast.Name(id=new, ctx=n.ctx), n)
            return n

    return ast.unparse(_Ren().visit(dup))


# ---------------------------------------------------------------------------
# 4. Compact C99 BWT + Checkpointed FM-Index (`infini-gram mini` architecture)
#    + Cross-Repo `ASTDiffFMIndex` for systematic edit retrieval (0 weights)
# ---------------------------------------------------------------------------

class CompactFMIndex:
    """Compact BWT + sampled-checkpoint FM-Index over raw UTF-8/byte corpora.

    Uses C99 `fm_build_bwt_bytes` / `fm_search_range_bytes` / `fm_locate_rows`
    when `_fast_zw_accel.so` is compiled, giving exact `O(|Q|)` backward-search
    counts independent of corpus size `N` and binary on-disk persistence (`ZWFM`).
    """

    _MAGIC = b"ZWFM\x01\x00\x00\x00"
    _CKPT = 64

    def __init__(self, sa_stride: int = 16) -> None:
        self.sa_stride = max(1, int(sa_stride))
        self.n = 0
        self.m = 0
        self.primary_row = 0
        self._bwt: Any = None
        self._c_arr: Any = None
        self._occ: Any = None
        self._sa_samp: Any = None
        self._dir_lo: Any = None
        self._dir_hi: Any = None
        self._raw_fallback: bytes = b""
        self.backend = "empty"

    def build_bigram_directory(self) -> bool:
        """Build SoftMatcha 2-style 65,536-bucket 2-byte prefix directory in C99 (<2ms)."""
        if self.backend != "c99_fm" or self._bwt is None:
            return False
        lib = get_c_accel()
        if lib is None or not hasattr(lib, "fm_build_bigram_dir"):
            return False
        d_lo = (ctypes.c_int32 * 65536)()
        d_hi = (ctypes.c_int32 * 65536)()
        lib.fm_build_bigram_dir(self._bwt, self._c_arr, self._occ, self.primary_row, d_lo, d_hi)
        self._dir_lo = d_lo
        self._dir_hi = d_hi
        return True

    def build(self, data: bytes, *, staged_dir: bool = True) -> "CompactFMIndex":
        if not data:
            self.n = 0
            self.m = 0
            self.backend = "empty"
            return self
        self.n = len(data)
        self.m = self.n + 1
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "fm_build_bwt_bytes"):
            n_ckpts = (self.m // self._CKPT) + 1
            n_samp = (self.m + self.sa_stride - 1) // self.sa_stride
            text_buf = (ctypes.c_uint8 * self.n).from_buffer_copy(data)
            bwt = (ctypes.c_uint8 * self.m)()
            c_arr = (ctypes.c_int32 * 257)()
            occ = (ctypes.c_int32 * (n_ckpts * 256))()
            sa_samp = (ctypes.c_int32 * n_samp)()
            prow = int(lib.fm_build_bwt_bytes(text_buf, self.n, self.sa_stride, bwt, c_arr, occ, sa_samp))
            if prow >= 0:
                self.primary_row = prow
                self._bwt = bwt
                self._c_arr = c_arr
                self._occ = occ
                self._sa_samp = sa_samp
                self._dir_lo = None
                self._dir_hi = None
                self._raw_fallback = b""
                self.backend = "c99_fm"
                if staged_dir:
                    self.build_bigram_directory()
                return self
        self._raw_fallback = bytes(data)
        self.backend = "py_bytes"
        return self

    def count(self, pattern: bytes | str) -> int:
        pat = pattern.encode("utf-8") if isinstance(pattern, str) else bytes(pattern)
        if not pat or self.n == 0:
            return 0
        if self.backend == "c99_fm":
            lib = get_c_accel()
            pbuf = (ctypes.c_uint8 * len(pat)).from_buffer_copy(pat)
            lo = ctypes.c_int32(0)
            hi = ctypes.c_int32(0)
            if self._dir_lo is not None and hasattr(lib, "fm_search_range_staged"):
                return int(lib.fm_search_range_staged(
                    self._bwt, self._c_arr, self._occ, self._dir_lo, self._dir_hi,
                    self.m, self.primary_row, pbuf, len(pat), ctypes.byref(lo), ctypes.byref(hi),
                ))
            return int(lib.fm_search_range_bytes(
                self._bwt, self._c_arr, self._occ, self.m, self.primary_row,
                pbuf, len(pat), ctypes.byref(lo), ctypes.byref(hi),
            ))
        # Exact overlapping count fallback
        cnt, start = 0, 0
        while True:
            idx = self._raw_fallback.find(pat, start)
            if idx < 0:
                break
            cnt += 1
            start = idx + 1
        return cnt

    def soft_search(
        self,
        tokens: Sequence[str],
        synonyms: Optional[Dict[str, Sequence[str]]] = None,
        *,
        sep: str = " ",
        max_edits: int = 1,
        max_results: int = 16,
    ) -> Dict[str, Any]:
        """SoftMatcha 2-inspired dynamic corpus-aware soft phrase search (0 neural weights).

        Expands right-to-left (matching FM-index backward search order) allowing synonym
        substitution (`cost=1`) or single-token deletion (`cost=1`) and IMMEDIATELY PRUNES
        any suffix whose exact corpus count is `0`! Returns surviving matched phrases + counts + pruned count.
        """
        toks = [t for t in tokens if t]
        if not toks or self.n == 0:
            return {"hits": [], "pruned_branches": 0, "exact_checks": 0}
        syn_map = synonyms or {}
        n_tok = len(toks)
        pruned = 0
        checks = 0
        # Beam state walking from index n_tok - 1 down to 0: (suffix_str, edits_used, edit_log)
        frontier: List[Tuple[str, int, Tuple[str, ...]]] = [("", 0, ())]
        for idx in range(n_tok - 1, -1, -1):
            base_tok = toks[idx]
            next_frontier: List[Tuple[str, int, Tuple[str, ...]]] = []
            seen_suf: set[Tuple[str, int]] = set()
            for suf, used, elog in frontier:
                # 1. Exact token (cost 0)
                cand_s = f"{base_tok}{sep}{suf}" if suf else base_tok
                checks += 1
                cnt = self.count(cand_s)
                if cnt > 0:
                    key = (cand_s, used)
                    if key not in seen_suf:
                        seen_suf.add(key)
                        next_frontier.append((cand_s, used, elog))
                else:
                    pruned += 1
                if used < max_edits:
                    # 2. Synonym substitutions (cost 1) — immediately corpus-pruned!
                    for alt in syn_map.get(base_tok.lower(), syn_map.get(base_tok, ())):
                        if alt == base_tok:
                            continue
                        alt_s = f"{alt}{sep}{suf}" if suf else alt
                        checks += 1
                        if self.count(alt_s) > 0:
                            key = (alt_s, used + 1)
                            if key not in seen_suf:
                                seen_suf.add(key)
                                next_frontier.append((alt_s, used + 1, (f"sub:{base_tok}->{alt}",) + elog))
                        else:
                            pruned += 1
                    # 3. Token deletion (cost 1, keep at least 1 token in total phrase)
                    if n_tok >= 2 and (suf or idx > 0):
                        key = (suf, used + 1)
                        if key not in seen_suf:
                            seen_suf.add(key)
                            next_frontier.append((suf, used + 1, (f"del:{base_tok}",) + elog))
            if not next_frontier:
                break
            next_frontier.sort(key=lambda x: (x[1], -len(x[0])))
            frontier = next_frontier[: max_results * 3]

        hits: List[Dict[str, Any]] = []
        seen_phrase: set[str] = set()
        for phrase, edits, elog in frontier:
            if not phrase or phrase in seen_phrase:
                continue
            seen_phrase.add(phrase)
            c = self.count(phrase)
            if c > 0:
                hits.append({
                    "phrase": phrase,
                    "count": c,
                    "edits": edits,
                    "ops": list(elog),
                    "positions": self.locate(phrase, max_hits=4),
                })
        hits.sort(key=lambda h: (h["edits"], -h["count"]))
        return {
            "hits": hits[:max_results],
            "pruned_branches": pruned,
            "exact_checks": checks,
            "staged_dir": self._dir_lo is not None,
        }

    def locate(self, pattern: bytes | str, max_hits: int = 32) -> List[int]:
        pat = pattern.encode("utf-8") if isinstance(pattern, str) else bytes(pattern)
        if not pat or self.n == 0 or max_hits <= 0:
            return []
        if self.backend == "c99_fm":
            lib = get_c_accel()
            pbuf = (ctypes.c_uint8 * len(pat)).from_buffer_copy(pat)
            lo = ctypes.c_int32(0)
            hi = ctypes.c_int32(0)
            cnt = int(lib.fm_search_range_bytes(
                self._bwt, self._c_arr, self._occ, self.m, self.primary_row,
                pbuf, len(pat), ctypes.byref(lo), ctypes.byref(hi),
            ))
            if cnt <= 0:
                return []
            k = min(cnt, int(max_hits))
            out = (ctypes.c_int32 * k)()
            got = int(lib.fm_locate_rows(
                self._bwt, self._c_arr, self._occ, self._sa_samp,
                self.sa_stride, self.primary_row, lo.value, hi.value, out, k,
            ))
            return sorted(int(out[i]) for i in range(got))
        hits: List[int] = []
        start = 0
        while len(hits) < max_hits:
            idx = self._raw_fallback.find(pat, start)
            if idx < 0:
                break
            hits.append(idx)
            start = idx + 1
        return hits

    def save(self, path: str | Path) -> Dict[str, Any]:
        import struct

        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        if self.backend == "c99_fm":
            hdr = struct.pack(
                "<8sIIIIII",
                self._MAGIC,
                1,  # mode=c99_fm
                self.n,
                self.m,
                self.sa_stride,
                self.primary_row,
                len(self._sa_samp),
            )
            occ_bytes = bytes(self._occ)
            blob = hdr + bytes(self._bwt) + bytes(self._c_arr) + struct.pack("<I", len(occ_bytes)) + occ_bytes + bytes(self._sa_samp)
        else:
            hdr = struct.pack("<8sII", self._MAGIC, 0, len(self._raw_fallback))
            blob = hdr + self._raw_fallback
        p.write_bytes(blob)
        return {"path": str(p), "bytes": len(blob), "corpus_bytes": self.n, "backend": self.backend}

    @classmethod
    def load(cls, path: str | Path) -> "CompactFMIndex":
        import struct

        blob = Path(path).read_bytes()
        magic, mode = struct.unpack_from("<8sI", blob, 0)
        if magic != cls._MAGIC:
            raise ValueError("Invalid CompactFMIndex binary header")
        inst = cls()
        if mode == 1:
            _, _, n, m, sa_stride, prow, n_samp = struct.unpack_from("<8sIIIIII", blob, 0)
            off = struct.calcsize("<8sIIIIII")
            inst.n, inst.m, inst.sa_stride, inst.primary_row = n, m, sa_stride, prow
            inst._bwt = (ctypes.c_uint8 * m).from_buffer_copy(blob[off : off + m])
            off += m
            c_sz = 257 * 4
            inst._c_arr = (ctypes.c_int32 * 257).from_buffer_copy(blob[off : off + c_sz])
            off += c_sz
            (occ_len,) = struct.unpack_from("<I", blob, off)
            off += 4
            inst._occ = (ctypes.c_int32 * (occ_len // 4)).from_buffer_copy(blob[off : off + occ_len])
            off += occ_len
            s_sz = n_samp * 4
            inst._sa_samp = (ctypes.c_int32 * n_samp).from_buffer_copy(blob[off : off + s_sz])
            inst.backend = "c99_fm"
        else:
            (ln,) = struct.unpack_from("<I", blob, 12)
            inst._raw_fallback = blob[16 : 16 + ln]
            inst.n = ln
            inst.m = ln + 1
            inst.backend = "py_bytes"
        return inst


class ASTDiffFMIndex:
    """Cross-repo alpha-normalized edit-shape index backed by `CompactFMIndex` (0 weights).

    Indexes JSONL commit corpora such as `systematic_edit_corpus_v1.jsonl` (393 commits / 5 repos)
    and supports exact `O(|Q|)` backward-search queries over normalized AST/diff edit shapes.
    """

    def __init__(self) -> None:
        self.fm = CompactFMIndex(sa_stride=16)
        self.corpus_text = ""
        self.records: List[Dict[str, Any]] = []
        self._offsets: List[int] = []

    @staticmethod
    def normalize_line_shape(line: str) -> str:
        """Alpha-normalize a source line to its structural edit shape (zero-regex scanner)."""
        kw = {
            "if", "elif", "else", "for", "while", "return", "raise", "yield", "import", "from",
            "def", "class", "try", "except", "finally", "with", "as", "in", "is", "not", "and",
            "or", "None", "True", "False", "pass", "break", "continue", "lambda", "assert",
        }
        s = line.strip()
        if not s:
            return ""
        out: List[str] = []
        n = len(s)
        i = 0
        while i < n:
            ch = s[i]
            if ch in ("'", '"'):
                q = ch
                j = i + 1
                while j < n:
                    if s[j] == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if s[j] == q:
                        j += 1
                        break
                    j += 1
                out.append("STR")
                i = j
            elif "0" <= ch <= "9":
                j = i + 1
                seen_dot = False
                while j < n and (("0" <= s[j] <= "9") or (s[j] == "." and not seen_dot and j + 1 < n and "0" <= s[j + 1] <= "9")):
                    if s[j] == ".":
                        seen_dot = True
                    j += 1
                out.append("NUM")
                i = j
            elif ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch == "_":
                j = i + 1
                while j < n and (("a" <= s[j] <= "z") or ("A" <= s[j] <= "Z") or ("0" <= s[j] <= "9") or s[j] == "_"):
                    j += 1
                tok = s[i:j]
                out.append(tok if tok in kw else "ID")
                i = j
            elif ch.isspace():
                if not out or out[-1] != " ":
                    out.append(" ")
                i += 1
            else:
                out.append(ch)
                i += 1
        return "".join(out).strip()

    def index_jsonl(self, path: str | Path, *, max_records: int = 5000) -> Dict[str, Any]:
        import json

        chunks: List[str] = []
        offsets: List[int] = []
        recs: List[Dict[str, Any]] = []
        cur = 0
        with Path(path).open("r", encoding="utf-8") as fh:
            for i, raw in enumerate(fh):
                if i >= max_records:
                    break
                raw = raw.strip()
                if not raw:
                    continue
                obj = json.loads(raw)
                repo = str(obj.get("repo") or obj.get("project") or "unknown")
                diff_txt = str(obj.get("patch") or obj.get("diff") or "")
                added: List[str] = []
                removed: List[str] = []
                if diff_txt:
                    for dl in diff_txt.splitlines():
                        if dl.startswith("+") and not dl.startswith("+++"):
                            sh = self.normalize_line_shape(dl[1:])
                            if sh:
                                added.append(sh)
                        elif dl.startswith("-") and not dl.startswith("---"):
                            sh = self.normalize_line_shape(dl[1:])
                            if sh:
                                removed.append(sh)
                else:
                    for al in (obj.get("added_lines") or obj.get("after_lines") or ()):
                        sh = self.normalize_line_shape(str(al))
                        if sh:
                            added.append(sh)
                    for rl in (obj.get("removed_lines") or obj.get("before_lines") or ()):
                        sh = self.normalize_line_shape(str(rl))
                        if sh:
                            removed.append(sh)
                    if not added and not removed:
                        bsrc = str(obj.get("before") or obj.get("before_source") or "")
                        asrc = str(obj.get("after") or obj.get("after_source") or "")
                        bset = set(bsrc.splitlines())
                        aset = set(asrc.splitlines())
                        removed = [self.normalize_line_shape(x) for x in bsrc.splitlines() if x not in aset]
                        added = [self.normalize_line_shape(x) for x in asrc.splitlines() if x not in bset]
                        removed = [x for x in removed if x]
                        added = [x for x in added if x]
                entry = (
                    "\n".join(f"-{x}" for x in removed[:24])
                    + "\n"
                    + "\n".join(f"+{x}" for x in added[:24])
                    + "\n\x1e"
                )
                offsets.append(cur)
                chunks.append(entry)
                cur += len(entry.encode("utf-8"))
                recs.append({
                    "repo": repo,
                    "commit": str(obj.get("commit") or obj.get("sha") or obj.get("id") or i),
                    "removed_shapes": removed[:24],
                    "added_shapes": added[:24],
                })
        self.records = recs
        self._offsets = offsets
        self.corpus_text = "".join(chunks)
        self.fm.build(self.corpus_text.encode("utf-8"))
        return {
            "records": len(recs),
            "bytes": self.fm.n,
            "backend": self.fm.backend,
            "repos": sorted({r["repo"] for r in recs}),
        }

    def _rebuild_fm_from_records(self) -> Dict[str, Any]:
        chunks: List[str] = []
        offsets: List[int] = []
        cur = 0
        for rec in self.records:
            entry = (
                "\n".join(f"-{x}" for x in rec["removed_shapes"][:24])
                + "\n"
                + "\n".join(f"+{x}" for x in rec["added_shapes"][:24])
                + "\n\x1e"
            )
            offsets.append(cur)
            chunks.append(entry)
            cur += len(entry.encode("utf-8"))
        self._offsets = offsets
        self.corpus_text = "".join(chunks)
        self.fm.build(self.corpus_text.encode("utf-8"))
        return {
            "records": len(self.records),
            "bytes": self.fm.n,
            "backend": self.fm.backend,
            "repos": sorted({r["repo"] for r in self.records}),
        }

    def index_real_fix_pairs_json(
        self,
        path: str | Path,
        *,
        exclude_shas: Optional[Sequence[str] | set[str]] = None,
        max_records: int = 5000,
        append: bool = True,
        records_key: Optional[str] = None,
        dedup_commits: bool = True,
    ) -> Dict[str, Any]:
        """Phase R2/S2: Index real `(before, after)` or `(defective, repaired)` fix-pair JSON
        corpora via exact `difflib` line deltas, strictly skipping any commit SHA in
        `exclude_shas` (zero blind leakage) and deduplicating `(repo, sha[:12])`."""
        import difflib
        import json

        excl = {str(s)[:12].lower() for s in (exclude_shas or ()) if s}
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            if records_key is not None:
                tasks = data.get(records_key, [])
            else:
                tasks = data.get("tasks") or data.get("grammar") or []
        else:
            tasks = data if isinstance(data, list) else []
        if not append:
            self.records = []
        seen_keys: set[Tuple[str, str]] = (
            {(str(r.get("repo") or ""), str(r.get("commit") or "")[:12].lower()) for r in self.records}
            if dedup_commits
            else set()
        )
        added_cnt = 0
        skipped_overlap = 0
        skipped_dup = 0
        for i, obj in enumerate(tasks):
            if added_cnt >= max_records:
                break
            if not isinstance(obj, dict):
                continue
            sha = str(obj.get("sha") or obj.get("commit") or obj.get("id") or i)
            sha12 = sha[:12].lower()
            if sha12 in excl:
                skipped_overlap += 1
                continue
            repo_s = str(obj.get("repo") or obj.get("project") or "unknown")
            if dedup_commits and (repo_s, sha12) in seen_keys:
                skipped_dup += 1
                continue
            bsrc = str(obj.get("before") or obj.get("before_source") or obj.get("defective") or "")
            asrc = str(obj.get("after") or obj.get("after_source") or obj.get("repaired") or "")
            if not bsrc or not asrc or bsrc == asrc:
                continue
            removed: List[str] = []
            added: List[str] = []
            for dl in difflib.unified_diff(bsrc.splitlines(), asrc.splitlines(), n=0):
                if dl.startswith("-") and not dl.startswith("---"):
                    sh = self.normalize_line_shape(dl[1:])
                    if sh:
                        removed.append(sh)
                elif dl.startswith("+") and not dl.startswith("+++"):
                    sh = self.normalize_line_shape(dl[1:])
                    if sh:
                        added.append(sh)
            if not removed and not added:
                continue
            self.records.append({
                "repo": repo_s,
                "commit": sha[:16],
                "removed_shapes": removed[:24],
                "added_shapes": added[:24],
            })
            seen_keys.add((repo_s, sha12))
            added_cnt += 1
        meta = self._rebuild_fm_from_records()
        meta["pairs_added"] = added_cnt
        meta["overlap_excluded"] = skipped_overlap
        meta["duplicates_skipped"] = skipped_dup
        return meta

    def add_verified_edit(
        self,
        before_source: str,
        after_source: str,
        *,
        repo: str = "live",
        commit: str = "live",
        rebuild: bool = True,
    ) -> bool:
        """Phase R2: Instant continual update — index a freshly verified `(before, after)` fix."""
        import difflib

        if not before_source or not after_source or before_source == after_source:
            return False
        removed: List[str] = []
        added: List[str] = []
        for dl in difflib.unified_diff(before_source.splitlines(), after_source.splitlines(), n=0):
            if dl.startswith("-") and not dl.startswith("---"):
                sh = self.normalize_line_shape(dl[1:])
                if sh:
                    removed.append(sh)
            elif dl.startswith("+") and not dl.startswith("+++"):
                sh = self.normalize_line_shape(dl[1:])
                if sh:
                    added.append(sh)
        if not removed and not added:
            return False
        self.records.append({
            "repo": repo,
            "commit": commit[:16],
            "removed_shapes": removed[:24],
            "added_shapes": added[:24],
        })
        if rebuild:
            self._rebuild_fm_from_records()
        return True

    def query_shape(self, line: str, *, mode: str = "any", limit: int = 8) -> Dict[str, Any]:
        import bisect

        sh = self.normalize_line_shape(line)
        if not sh or not self.records:
            return {"shape": sh, "count": 0, "matches": []}
        prefix = "+" if mode == "added" else ("-" if mode == "removed" else "")
        pat = f"{prefix}{sh}"
        cnt = self.fm.count(pat)
        pos_list = self.fm.locate(pat, max_hits=limit * 3)
        seen_idx: set[int] = set()
        matches: List[Dict[str, Any]] = []
        for pos in pos_list:
            idx = bisect.bisect_right(self._offsets, pos) - 1
            if 0 <= idx < len(self.records) and idx not in seen_idx:
                seen_idx.add(idx)
                matches.append(self.records[idx])
                if len(matches) >= limit:
                    break
        return {"shape": sh, "count": cnt, "matches": matches}

    def predict_next_shape_gated(
        self,
        removed_line: str,
        *,
        entropy_threshold: float = 1.5,
        min_support: int = 2,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        """Phase R2: Nacrith-style (arXiv:2602.19626) Shannon-entropy confidence gate over
        exact C99 FM-index matches. Returns `confident=True` when `H(p_after | before) < tau`."""
        q = self.query_shape(removed_line, mode="removed", limit=64)
        sh = q["shape"]
        if not sh or not q["matches"]:
            return {
                "shape": sh,
                "support": 0,
                "entropy_bits": 99.0,
                "confident": False,
                "route": "cold_miss",
                "candidates": [],
            }
        counts: Dict[str, int] = {}
        total = 0
        for rec in q["matches"]:
            if sh not in rec["removed_shapes"]:
                continue
            for ash in rec["added_shapes"]:
                if ash and ash != sh:
                    counts[ash] = counts.get(ash, 0) + 1
                    total += 1
        if total == 0:
            return {
                "shape": sh,
                "support": 0,
                "entropy_bits": 99.0,
                "confident": False,
                "route": "cold_miss",
                "candidates": [],
            }
        h_bits = 0.0
        for c in counts.values():
            p = c / total
            h_bits -= p * math.log2(p)
        ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        confident = (total >= min_support) and (h_bits < entropy_threshold)
        return {
            "shape": sh,
            "support": total,
            "entropy_bits": round(h_bits, 4),
            "confident": confident,
            "route": "warm_fm_index" if confident else "cold_miss",
            "candidates": [
                {"added_shape": ash, "count": c, "prob": round(c / total, 4)}
                for ash, c in ranked
            ],
        }


# ---------------------------------------------------------------------------
# 5. MemRL Two-Phase Q-Utility Memory + JitRL Advantage Modulation +
#    HippoRAG 2-Style Bipartite Entity-Passage Personalized PageRank (0 regex!)
# ---------------------------------------------------------------------------

def _tokenize_plain(text: str) -> List[str]:
    """Zero-regex ASCII alphanumeric tokenizer."""
    out: List[str] = []
    cur: List[str] = []
    for ch in text.lower():
        if ch.isalnum() or ch == "_":
            cur.append(ch)
        elif cur:
            tok = "".join(cur)
            if len(tok) >= 2:
                out.append(tok)
            cur.clear()
    if cur:
        tok = "".join(cur)
        if len(tok) >= 2:
            out.append(tok)
    return out


class MemRLUtilityMemory:
    """Non-parametric continual episodic memory unifying:
      1. `MemRL` (arXiv:2601.03192): `(intent, experience, q_utility)` triples with
         two-phase recall (semantic overlap -> utility reranking) & MC Q-updates.
      2. `JitRL` (ICML 2026, arXiv:2601.18510): closed-form KL-constrained logit
         modulation `z' = z + beta * A_hat(s, a)` without backprop.
      3. `HippoRAG 2` (ICML 2025, arXiv:2502.14802): bipartite entity-passage
         Personalized PageRank (PPR) for multi-hop non-parametric retrieval.
    Zero neural weights, zero regex, O(|E|) power iteration.
    """

    def __init__(self, *, alpha: float = 0.35, beta: float = 1.5, q_init: float = 0.5) -> None:
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.q_init = float(q_init)
        self.episodes: Dict[str, Dict[str, Any]] = {}
        self.entity_to_eps: Dict[str, set[str]] = {}
        self.ep_to_entities: Dict[str, set[str]] = {}
        self._seq = 0

    def record_experience(
        self,
        intent: str,
        experience: Any,
        *,
        reward: Optional[float] = None,
        entities: Sequence[str] = (),
        ep_id: Optional[str] = None,
    ) -> str:
        eid = ep_id or f"ep_{self._seq}"
        if eid not in self.episodes:
            self._seq += 1
        toks = set(_tokenize_plain(intent))
        ents = {e.strip().lower() for e in entities if e and e.strip()} | {t for t in toks if len(t) >= 3}
        if eid in self.episodes:
            rec = self.episodes[eid]
            rec["intent"] = intent
            rec["experience"] = experience
            rec["tokens"] = toks
            if reward is not None:
                rec["q"] = rec["q"] + self.alpha * (float(reward) - rec["q"])
                rec["visits"] += 1
        else:
            q0 = float(reward) if reward is not None else self.q_init
            self.episodes[eid] = {
                "id": eid,
                "intent": intent,
                "experience": experience,
                "tokens": toks,
                "q": q0,
                "visits": 1 if reward is not None else 0,
            }
        # Update bipartite entity <-> passage edges
        old_ents = self.ep_to_entities.get(eid, set())
        for oe in old_ents - ents:
            s = self.entity_to_eps.get(oe)
            if s:
                s.discard(eid)
        for ne in ents:
            self.entity_to_eps.setdefault(ne, set()).add(eid)
        self.ep_to_entities[eid] = ents
        return eid

    def update_utility(self, ep_id: str, reward: float) -> float:
        rec = self.episodes.get(ep_id)
        if rec is None:
            return self.q_init
        rec["q"] = rec["q"] + self.alpha * (float(reward) - rec["q"])
        rec["visits"] += 1
        return rec["q"]

    def retrieve(
        self,
        intent_query: str,
        *,
        top_k: int = 5,
        pool_k: int = 20,
        utility_weight: float = 0.55,
    ) -> List[Dict[str, Any]]:
        """Two-phase MemRL retrieval: Phase A similarity pool -> Phase B Q-utility + JitRL rerank."""
        qtoks = set(_tokenize_plain(intent_query))
        if not qtoks or not self.episodes:
            return []
        scored_sim: List[Tuple[float, str]] = []
        for eid, rec in self.episodes.items():
            rt = rec["tokens"]
            inter = len(qtoks & rt)
            if inter == 0:
                continue
            sim = inter / max(1.0, (len(qtoks) * len(rt)) ** 0.5)
            scored_sim.append((sim, eid))
        if not scored_sim:
            return []
        scored_sim.sort(reverse=True)
        pool = scored_sim[:pool_k]
        mean_q = sum(self.episodes[eid]["q"] for _, eid in pool) / len(pool)
        out: List[Dict[str, Any]] = []
        for sim, eid in pool:
            rec = self.episodes[eid]
            adv = rec["q"] - mean_q  # JitRL baseline-centered advantage A_hat(s, a)
            combined = (1.0 - utility_weight) * sim + utility_weight * rec["q"] + 0.1 * self.beta * adv
            out.append({
                "id": eid,
                "score": round(combined, 6),
                "similarity": round(sim, 6),
                "q_utility": round(rec["q"], 6),
                "advantage": round(adv, 6),
                "visits": rec["visits"],
                "intent": rec["intent"],
                "experience": rec["experience"],
            })
        out.sort(key=lambda r: r["score"], reverse=True)
        return out[:top_k]

    def ppr_retrieve(
        self,
        seed_query: str,
        *,
        top_k: int = 5,
        damping: float = 0.85,
        iters: int = 16,
    ) -> List[Dict[str, Any]]:
        """HippoRAG 2-style multi-hop Personalized PageRank over bipartite `(entity <-> episode)` graph."""
        seeds = [t for t in _tokenize_plain(seed_query) if t in self.entity_to_eps]
        if not seeds:
            return []
        # Specificity weighting (1 / log(1 + deg)) so rare entities drive multi-hop walks
        seed_w: Dict[str, float] = {}
        for s in seeds:
            deg = len(self.entity_to_eps[s])
            seed_w[s] = 1.0 / max(1.0, math.log1p(deg))
        sw_sum = sum(seed_w.values()) or 1.0
        p_ent: Dict[str, float] = {s: w / sw_sum for s, w in seed_w.items()}
        r_ent: Dict[str, float] = dict(p_ent)
        r_ep: Dict[str, float] = {}

        for _ in range(iters):
            new_ep: Dict[str, float] = {}
            for ent, mass in r_ent.items():
                nbrs = self.entity_to_eps.get(ent)
                if not nbrs or mass < 1e-12:
                    continue
                share = damping * mass / len(nbrs)
                for eid in nbrs:
                    new_ep[eid] = new_ep.get(eid, 0.0) + share
            new_ent: Dict[str, float] = {s: (1.0 - damping) * w for s, w in p_ent.items()}
            for eid, mass in new_ep.items():
                enbrs = self.ep_to_entities.get(eid)
                if not enbrs or mass < 1e-12:
                    continue
                share = damping * mass / len(enbrs)
                for ent in enbrs:
                    new_ent[ent] = new_ent.get(ent, 0.0) + share
            r_ep = new_ep
            r_ent = new_ent

        ranked = sorted(r_ep.items(), key=lambda kv: kv[1] * (0.5 + self.episodes[kv[0]]["q"]), reverse=True)[:top_k]
        return [
            {
                "id": eid,
                "ppr": round(sc, 6),
                "q_utility": round(self.episodes[eid]["q"], 6),
                "intent": self.episodes[eid]["intent"],
                "experience": self.episodes[eid]["experience"],
            }
            for eid, sc in ranked
        ]


# ---------------------------------------------------------------------------
# Phase J3: C99 OE-SyGuS Signature Deduplicator, SyMetric L1 Nearest, &
#           PRO-LONG / SEMCACHE Append-Only 64-bit SimHash Episode Ring (0 re.)
# ---------------------------------------------------------------------------

def _fnv1a64_bytes(b: bytes) -> int:
    h = 0xCBF29CE484222325
    for byte in b:
        h ^= byte
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def simhash64_tokens(text: str) -> int:
    """Zero-regex 64-bit SimHash over tokens + token bigrams (for sub-us C99 Hamming search)."""
    toks = _tokenize_plain(text)
    if not toks:
        return 0
    feats = list(toks)
    for i in range(len(toks) - 1):
        feats.append(f"{toks[i]}_{toks[i + 1]}")
    acc = [0] * 64
    for f in feats:
        hv = _fnv1a64_bytes(f.encode("utf-8", errors="ignore"))
        for bit in range(64):
            if (hv >> bit) & 1:
                acc[bit] += 1
            else:
                acc[bit] -= 1
    out = 0
    for bit in range(64):
        if acc[bit] >= 0:
            out |= 1 << bit
    return out


def oe_hash64_rows(rows: Sequence[Sequence[int]]) -> List[int]:
    """Batch-hash integer execution output vectors into 64-bit observational-equivalence keys."""
    if not rows:
        return []
    m = len(rows)
    k = len(rows[0])
    lib = get_c_accel()
    if lib is not None and hasattr(lib, "oe_hash64_batch") and k > 0:
        flat = (ctypes.c_int64 * (m * k))()
        idx = 0
        for row in rows:
            for v in row:
                flat[idx] = int(v) & 0x7FFFFFFFFFFFFFFF if int(v) >= 0 else -((-int(v)) & 0x7FFFFFFFFFFFFFFF)
                idx += 1
        out = (ctypes.c_uint64 * m)()
        lib.oe_hash64_batch(flat, m, k, out)
        return [int(out[i]) for i in range(m)]
    return [hash(tuple(int(v) for v in row)) & 0xFFFFFFFFFFFFFFFF for row in rows]


def symetric_nearest_row(
    candidates: Sequence[Sequence[float]],
    target: Sequence[float],
) -> Tuple[int, float]:
    """SyMetric XFTA L1 observational similarity: pick candidate closest to target vector."""
    if not candidates or not target:
        return (-1, float("inf"))
    m = len(candidates)
    k = len(target)
    lib = get_c_accel()
    if lib is not None and hasattr(lib, "symetric_l1_nearest"):
        flat = (ctypes.c_double * (m * k))()
        idx = 0
        for row in candidates:
            for v in row:
                flat[idx] = float(v)
                idx += 1
        tgt = (ctypes.c_double * k)(*(float(v) for v in target))
        best_d = ctypes.c_double(0.0)
        bi = int(lib.symetric_l1_nearest(flat, tgt, m, k, ctypes.byref(best_d)))
        return (bi, float(best_d.value))
    best_i, best_d_py = -1, float("inf")
    for i, row in enumerate(candidates):
        d = sum(abs(float(a) - float(b)) for a, b in zip(row, target))
        if d < best_d_py:
            best_d_py = d
            best_i = i
    return (best_i, best_d_py)


class SEMCACHERing:
    """PRO-LONG (ARC Prize 2026 #1) + SEMCACHE (cmix-neif 2.0) append-only episode ring.

    Stores every executed trace (failed patch diff, shell refusal, DOM transition, ARC move)
    as a zero-bit 'free context' record indexed by C99 64-bit SimHash Hamming probe.
    """

    def __init__(self, capacity: int = 8192) -> None:
        self.capacity = max(16, int(capacity))
        self._keys = (ctypes.c_uint64 * self.capacity)()
        self._records: List[Optional[Dict[str, Any]]] = [None] * self.capacity
        self._count = 0
        self._write_pos = 0

    def __len__(self) -> int:
        return self._count

    def record(self, key_text: str, payload: Dict[str, Any], *, tag: str = "ep") -> int:
        fp = simhash64_tokens(key_text)
        slot = self._write_pos
        self._keys[slot] = fp
        self._records[slot] = {"slot": slot, "tag": tag, "key_text": key_text, "payload": payload, "fp": fp}
        self._write_pos = (self._write_pos + 1) % self.capacity
        if self._count < self.capacity:
            self._count += 1
        return slot

    def probe(
        self,
        query_text: str,
        *,
        top_k: int = 5,
        max_hamming: int = 24,
        tag: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if self._count == 0 or top_k <= 0:
            return []
        qfp = simhash64_tokens(query_text)
        fetch_k = min(self._count, top_k * 4 if tag else top_k)
        lib = get_c_accel()
        hits: List[Tuple[int, int]] = []
        if lib is not None and hasattr(lib, "semcache_ring_topk"):
            oidx = (ctypes.c_int32 * fetch_k)()
            odist = (ctypes.c_int32 * fetch_k)()
            got = int(lib.semcache_ring_topk(self._keys, self._count, qfp, int(max_hamming), fetch_k, oidx, odist))
            for i in range(got):
                hits.append((int(odist[i]), int(oidx[i])))
        else:
            for i in range(self._count):
                d = (int(self._keys[i]) ^ qfp).bit_count()
                if d <= max_hamming:
                    hits.append((d, i))
            hits.sort()
            hits = hits[:fetch_k]
        out: List[Dict[str, Any]] = []
        for dist, slot in hits:
            rec = self._records[slot]
            if rec is None:
                continue
            if tag and rec["tag"] != tag:
                continue
            out.append({
                "slot": slot,
                "tag": rec["tag"],
                "hamming": dist,
                "similarity": round(1.0 - dist / 64.0, 4),
                "key_text": rec["key_text"],
                "payload": rec["payload"],
            })
            if len(out) >= top_k:
                break
        return out

    def query_where(self, predicate: Callable[[Dict[str, Any]], bool], *, limit: int = 20) -> List[Dict[str, Any]]:
        """PRO-LONG programmatic history search over recorded episodes (newest first)."""
        out: List[Dict[str, Any]] = []
        for offset in range(1, self._count + 1):
            slot = (self._write_pos - offset) % self.capacity
            rec = self._records[slot]
            if rec is not None and predicate(rec):
                out.append(rec)
                if len(out) >= limit:
                    break
        return out


# ---------------------------------------------------------------------------
# Phase K2/K3: COGS ObsEGraph (FMCAD 2026), Contracting Sparse Tsetlin Machine,
#              JitRL Closed-Form Advantage Ranker (ICML 2026), & StagedSuffixArray
# ---------------------------------------------------------------------------

def _value_to_i64(val: Any) -> int:
    """Deterministic loss-minimizing mapping of any Python runtime value to signed int64."""
    if isinstance(val, bool):
        return 1 if val else 0
    if isinstance(val, int) and -(1 << 62) <= val <= (1 << 62):
        return int(val)
    h = _fnv1a64_bytes(f"{type(val).__name__}:{repr(val)}".encode("utf-8", errors="replace"))
    return h - (1 << 64) if h >= (1 << 63) else h


class COGSObsEGraph:
    """Counterexample-Guided Observational Equivalence Graph (FMCAD 2026, COGS).

    Dual of rewrite e-graphs: starts with all candidate programs in one coarse e-class
    and SPLITS e-classes in O(N) via C99 `cogs_split_eclasses_u64` whenever a new
    counterexample input arrives — never discarding a term prematurely before CEGIS sees
    a distinguishing input.
    """

    def __init__(self) -> None:
        self.terms: List[Any] = []
        self.costs: List[float] = []
        self._sigs: List[int] = []
        self.counterexamples: List[Any] = []
        self.num_splits: int = 0

    def add_term(self, term: Any, *, cost: float = 1.0, obs_vals: Optional[Sequence[Any]] = None) -> int:
        idx = len(self.terms)
        self.terms.append(term)
        self.costs.append(float(cost))
        sig = 0xCBF29CE484222325
        if obs_vals:
            for step, ov in enumerate(obs_vals):
                sig = self._mix_py(sig, _value_to_i64(ov), step + 1)
        self._sigs.append(sig)
        return idx

    @staticmethod
    def _mix_py(sig: int, obs_i64: int, salt: int) -> int:
        m = 0xFFFFFFFFFFFFFFFF
        def _sm(x: int) -> int:
            x = (x + 0x9E3779B97F4A7C15) & m
            x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & m
            x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & m
            return (x ^ (x >> 31)) & m
        s = _sm((salt ^ 0x9E3779B97F4A7C15) & m)
        v = _sm(((obs_i64 & m) ^ s) & m)
        return _sm((sig ^ ((v * 0x100000001B3) & m)) & m)

    def refine_counterexample(self, eval_fn: Callable[[Any, Any], Any], cex: Any) -> int:
        """Evaluate every term on `cex` and split observational e-classes in C99."""
        n = len(self.terms)
        if n == 0:
            self.counterexamples.append(cex)
            return 0
        before_classes = len(set(self._sigs))
        step_salt = len(self.counterexamples) + 1
        self.counterexamples.append(cex)
        obs = [_value_to_i64(eval_fn(t, cex)) for t in self.terms]
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "cogs_split_eclasses_u64"):
            sigs_arr = (ctypes.c_uint64 * n)(*self._sigs)
            obs_arr = (ctypes.c_int64 * n)(*obs)
            lib.cogs_split_eclasses_u64(sigs_arr, obs_arr, n, ctypes.c_uint64(step_salt))
            self._sigs = [int(sigs_arr[i]) for i in range(n)]
        else:
            self._sigs = [self._mix_py(self._sigs[i], obs[i], step_salt) for i in range(n)]
        after_classes = len(set(self._sigs))
        delta = max(0, after_classes - before_classes)
        self.num_splits += delta
        return delta

    def class_count(self) -> int:
        return len(set(self._sigs))

    def representatives(self) -> List[Any]:
        """Return the minimum-cost representative term from each observational e-class."""
        best: Dict[int, Tuple[float, int]] = {}
        for i, (sig, c) in enumerate(zip(self._sigs, self.costs)):
            prev = best.get(sig)
            if prev is None or c < prev[0]:
                best[sig] = (c, i)
        ordered = sorted(best.values(), key=lambda x: (x[0], x[1]))
        return [self.terms[i] for _, i in ordered]

    def matching_class(self, target_obs: Sequence[Any]) -> List[Any]:
        """Return all terms whose observational signature matches `target_obs` exactly."""
        sig = 0xCBF29CE484222325
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "cogs_split_eclasses_u64"):
            sa = (ctypes.c_uint64 * 1)(sig)
            oa = (ctypes.c_int64 * 1)(0)
            for step, tv in enumerate(target_obs, 1):
                oa[0] = _value_to_i64(tv)
                lib.cogs_split_eclasses_u64(sa, oa, 1, ctypes.c_uint64(step))
            sig = int(sa[0])
        else:
            for step, tv in enumerate(target_obs, 1):
                sig = self._mix_py(sig, _value_to_i64(tv), step)
        hits = [(self.costs[i], self.terms[i]) for i, s in enumerate(self._sigs) if s == sig]
        hits.sort(key=lambda x: x[0])
        return [t for _, t in hits]


def synthesize_cogs_obsegraph(
    examples: Sequence[Tuple[Tuple[Any, ...], Any]],
    *,
    param_names: Optional[Sequence[str]] = None,
    extra_constants: Sequence[Any] = (),
    max_depth: int = 2,
    max_terms: int = 1600,
    oracle_fn: Optional[Callable[[Callable[..., Any]], Optional[Tuple[Tuple[Any, ...], Any]]]] = None,
    max_cegis_rounds: int = 6,
) -> Dict[str, Any]:
    """Phase T2: Counterexample-Guided Observational Equivalence Graph (COGS, FMCAD 2026)
    typed bottom-up program synthesizer backed by C99 `cogs_split_eclasses_u64`.

    Supports `int`, `bool`, `str`, `list`, `dict` multi-argument functions + conditional
    `body if pred else orelse` branching over synthesized boolean predicates, with zero
    neural weights, zero hardcoded task templates, and zero regex.
    """
    if not examples:
        return {"found": False, "expr": None, "eclasses": 0, "cegis_rounds": 0, "weights": 0}

    import time as _time

    t0 = _time.perf_counter()
    ex_list: List[Tuple[Tuple[Any, ...], Any]] = [
        (tuple(inp) if isinstance(inp, (tuple, list)) else (inp,), out)
        for inp, out in examples
    ]
    arity = len(ex_list[0][0])
    pnames = list(param_names) if param_names else [f"x{i}" for i in range(arity)]
    if len(pnames) != arity:
        pnames = [f"x{i}" for i in range(arity)]

    def _ty(v: Any) -> str:
        if isinstance(v, bool):
            return "bool"
        if isinstance(v, int):
            return "int"
        if isinstance(v, str):
            return "str"
        if isinstance(v, list):
            return "list"
        if isinstance(v, dict):
            return "dict"
        return "other"

    def _safe_eval(fn_obj: Callable[..., Any], args: Tuple[Any, ...]) -> Tuple[bool, Any]:
        try:
            return True, fn_obj(*args)
        except Exception:
            return False, None

    def _exact_match(obs: Sequence[Any], targets: Sequence[Any]) -> bool:
        for a, b in zip(obs, targets):
            if type(a) is not type(b) or a != b:
                return False
        return True

    def _obs_key(ty: str, vals: Sequence[Any]) -> str:
        return ty + ":" + repr(tuple(vals))

    # Build a rich typed bank once (expr_str, ty, cost, callable)
    bank_by_ty: Dict[str, List[Tuple[str, float, Callable[..., Any]]]] = {
        "int": [], "bool": [], "str": [], "list": [], "dict": [], "other": []
    }
    seen_expr: set[str] = set()
    seen_obs: set[str] = set()
    cogs = COGSObsEGraph()

    inputs0 = [e[0] for e in ex_list]
    targets0 = [e[1] for e in ex_list]
    target_ty = _ty(targets0[0])

    def _register(expr: str, cost: float, fn_obj: Callable[..., Any]) -> Optional[str]:
        if expr in seen_expr or len(cogs.terms) >= max_terms:
            return None
        vals: List[Any] = []
        for inp in inputs0:
            ok, v = _safe_eval(fn_obj, inp)
            if not ok:
                return None
            vals.append(v)
        ty = _ty(vals[0])
        if any(_ty(v) != ty for v in vals[1:]):
            return None
        okey = _obs_key(ty, vals)
        seen_expr.add(expr)
        is_new_obs = okey not in seen_obs
        if is_new_obs:
            seen_obs.add(okey)
            bank_by_ty[ty].append((expr, cost, fn_obj))
            cogs.add_term((expr, ty, fn_obj), cost=cost, obs_vals=vals)
            return ty
        # COGS (FMCAD 2026): when a CEGIS oracle is attached, retain equivalent terms inside
        # the same coarse e-class so later counterexamples can split them without re-search!
        if oracle_fn is not None:
            cogs.add_term((expr, ty, fn_obj), cost=cost, obs_vals=vals)
            return ty
        return None

    # Depth 0: parameters & compact domain-independent constants (+ mined output/input constants)
    for i, pn in enumerate(pnames):
        _register(pn, 1.0, lambda *a, idx=i: a[idx])
    int_consts: List[int] = [0, 1, 2, -1]
    str_consts: List[str] = ["", " ", ",", ".", "_", "-", "/"]
    for c in extra_constants:
        if isinstance(c, int) and not isinstance(c, bool) and c not in int_consts:
            int_consts.append(c)
        elif isinstance(c, str) and c not in str_consts:
            str_consts.append(c)
    for ic in int_consts[:10]:
        _register(repr(ic), 1.1, lambda *a, v=ic: v)
    for sc in str_consts[:8]:
        _register(repr(sc), 1.2, lambda *a, v=sc: v)
    _register("True", 1.2, lambda *a: True)
    _register("False", 1.2, lambda *a: False)

    # Bottom-up typed observational-equivalence enumeration (depth 1 .. max_depth)
    for _depth in range(1, max_depth + 1):
        ints = list(bank_by_ty["int"])[:28]
        strs = list(bank_by_ty["str"])[:18]
        lsts = list(bank_by_ty["list"])[:14]
        dcts = list(bank_by_ty["dict"])[:10]
        bools = list(bank_by_ty["bool"])[:16]

        # Unary primitives
        for e, c, f in ints:
            _register(f"abs({e})", c + 0.8, lambda *a, fn=f: abs(fn(*a)))
            _register(f"(-({e}))", c + 0.8, lambda *a, fn=f: -fn(*a))
        for e, c, f in strs:
            _register(f"len({e})", c + 0.7, lambda *a, fn=f: len(fn(*a)))
            _register(f"({e}).strip()", c + 0.7, lambda *a, fn=f: fn(*a).strip())
            _register(f"({e}).lower()", c + 0.7, lambda *a, fn=f: fn(*a).lower())
            _register(f"({e}).upper()", c + 0.7, lambda *a, fn=f: fn(*a).upper())
            _register(f"({e})[::-1]", c + 0.8, lambda *a, fn=f: fn(*a)[::-1])
            _register(f"({e}).split()", c + 0.9, lambda *a, fn=f: fn(*a).split())
        for e, c, f in lsts:
            _register(f"len({e})", c + 0.7, lambda *a, fn=f: len(fn(*a)))
            _register(f"sum({e})", c + 0.8, lambda *a, fn=f: sum(fn(*a)))
            _register(f"min({e})", c + 0.8, lambda *a, fn=f: min(fn(*a)))
            _register(f"max({e})", c + 0.8, lambda *a, fn=f: max(fn(*a)))
            _register(f"sorted({e})", c + 0.8, lambda *a, fn=f: sorted(fn(*a)))
            _register(f"sorted(set({e}))", c + 1.0, lambda *a, fn=f: sorted(set(fn(*a))))
            _register(f"list(reversed({e}))", c + 0.9, lambda *a, fn=f: list(reversed(fn(*a))))
        for e, c, f in dcts:
            _register(f"len({e})", c + 0.7, lambda *a, fn=f: len(fn(*a)))
            _register(f"sorted({e}.keys())", c + 0.9, lambda *a, fn=f: sorted(fn(*a).keys()))
            _register(f"list({e}.values())", c + 0.9, lambda *a, fn=f: list(fn(*a).values()))
            _register(f"sum({e}.values())", c + 0.9, lambda *a, fn=f: sum(fn(*a).values()))
        for e, c, f in bools:
            _register(f"(not ({e}))", c + 0.6, lambda *a, fn=f: not fn(*a))

        # Binary primitives (bounded for speed)
        for i1, (e1, c1, f1) in enumerate(ints[:18]):
            for i2, (e2, c2, f2) in enumerate(ints[:18]):
                if len(cogs.terms) >= max_terms:
                    break
                if i1 <= i2:
                    _register(f"({e1} + {e2})", c1 + c2 + 0.5, lambda *a, g=f1, h=f2: g(*a) + h(*a))
                    _register(f"({e1} * {e2})", c1 + c2 + 0.6, lambda *a, g=f1, h=f2: g(*a) * h(*a))
                    _register(f"min({e1}, {e2})", c1 + c2 + 0.7, lambda *a, g=f1, h=f2: min(g(*a), h(*a)))
                    _register(f"max({e1}, {e2})", c1 + c2 + 0.7, lambda *a, g=f1, h=f2: max(g(*a), h(*a)))
                    _register(f"({e1} == {e2})", c1 + c2 + 0.6, lambda *a, g=f1, h=f2: g(*a) == h(*a))
                if i1 != i2:
                    _register(f"({e1} - {e2})", c1 + c2 + 0.5, lambda *a, g=f1, h=f2: g(*a) - h(*a))
                    _register(f"({e1} // {e2})", c1 + c2 + 0.8, lambda *a, g=f1, h=f2: g(*a) // h(*a))
                    _register(f"({e1} % {e2})", c1 + c2 + 0.8, lambda *a, g=f1, h=f2: g(*a) % h(*a))
                    _register(f"({e1} < {e2})", c1 + c2 + 0.6, lambda *a, g=f1, h=f2: g(*a) < h(*a))
                    _register(f"({e1} <= {e2})", c1 + c2 + 0.6, lambda *a, g=f1, h=f2: g(*a) <= h(*a))

        for e1, c1, f1 in strs[:10]:
            for e2, c2, f2 in strs[:10]:
                if len(cogs.terms) >= max_terms:
                    break
                if e1 != e2:
                    _register(f"({e1} + {e2})", c1 + c2 + 0.5, lambda *a, g=f1, h=f2: g(*a) + h(*a))
                    _register(f"({e1}).split({e2})", c1 + c2 + 0.8, lambda *a, g=f1, h=f2: g(*a).split(h(*a)))
                    _register(f"({e2} in {e1})", c1 + c2 + 0.6, lambda *a, g=f1, h=f2: h(*a) in g(*a))
            for el, cl, fl in lsts[:8]:
                _register(f"({e1}).join({el})", c1 + cl + 0.8, lambda *a, g=f1, h=fl: g(*a).join(h(*a)))

        for el, cl, fl in lsts[:10]:
            for ei, ci, fi in ints[:10]:
                _register(f"({el})[{ei}]", cl + ci + 0.7, lambda *a, g=fl, h=fi: g(*a)[h(*a)])

        # CEGIS conditional synthesis `b1 if pred else b2` when direct term isn't found yet
        if target_ty in ("int", "str", "list"):
            cands_t = bank_by_ty[target_ty][:14]
            preds = bank_by_ty["bool"][:18]
            for pe, pc, pf in preds:
                if len(cogs.terms) >= max_terms:
                    break
                for b1e, b1c, b1f in cands_t:
                    for b2e, b2c, b2f in cands_t:
                        if b1e == b2e or len(cogs.terms) >= max_terms:
                            continue
                        _register(
                            f"({b1e} if {pe} else {b2e})",
                            pc + b1c + b2c + 0.9,
                            lambda *a, p=pf, t_fn=b1f, e_fn=b2f: t_fn(*a) if p(*a) else e_fn(*a),
                        )

    # CEGIS refinement loop via C99 `cogs_split_eclasses_u64`
    # Seed `cogs.counterexamples` with initial inputs so `step_salt` aligns with `matching_class`!
    cogs.counterexamples.extend(inputs0)
    cur_targets = list(targets0)
    cegis_rounds = 0
    best_expr: Optional[str] = None
    best_code: Optional[str] = None
    for rnd in range(max(1, max_cegis_rounds)):
        cegis_rounds = rnd + 1
        hits = cogs.matching_class(cur_targets)
        verified_hit: Optional[Tuple[str, str, Callable[..., Any]]] = None
        for expr_s, ty_s, fn_o in hits:
            vals_all: List[Any] = []
            ok_all = True
            for inp, _ in ex_list:
                ok_v, vv = _safe_eval(fn_o, inp)
                if not ok_v:
                    ok_all = False
                    break
                vals_all.append(vv)
            if ok_all and _exact_match(vals_all, cur_targets):
                verified_hit = (expr_s, ty_s, fn_o)
                break
        if verified_hit is None:
            break
        expr_s, _, fn_o = verified_hit
        code_s = f"def synthesized({', '.join(pnames)}):\n    return {expr_s}\n"
        if oracle_fn is None:
            best_expr = expr_s
            best_code = code_s
            break
        cex = oracle_fn(fn_o)
        if cex is None:
            best_expr = expr_s
            best_code = code_s
            break
        cex_in = tuple(cex[0]) if isinstance(cex[0], (tuple, list)) else (cex[0],)
        cex_out = cex[1]
        ex_list.append((cex_in, cex_out))
        cur_targets.append(cex_out)
        cogs.refine_counterexample(lambda item, ci: _safe_eval(item[2], ci)[1], cex_in)

    return {
        "found": best_expr is not None,
        "expr": best_expr,
        "source": best_code,
        "terms_explored": len(cogs.terms),
        "eclasses": cogs.class_count(),
        "cogs_splits": cogs.num_splits,
        "cegis_rounds": cegis_rounds,
        "examples_used": len(ex_list),
        "elapsed_ms": round((_time.perf_counter() - t0) * 1000.0, 2),
        "weights": 0,
    }


class ContractingSparseTsetlinMachine:
    """Zero-float Contracting Sparse Tsetlin Machine with absorbing automata states.

    Learns interpretable conjunctive propositional clauses per label using integer
    Tsetlin automata; automata that hit `0` (Exclude) or `2*n_states` (Include) absorb
    permanently. Inference evaluates 64-bit literal bitsets in C99 `sparse_tm_vote_u64`.
    """

    def __init__(self, n_features: int = 256, n_clauses: int = 24, *, n_states: int = 6, threshold: int = 8) -> None:
        self.n_features = max(64, ((int(n_features) + 63) // 64) * 64)
        self.n_words = self.n_features // 64
        self.n_clauses = max(2, (int(n_clauses) // 2) * 2)
        self.n_states = max(2, int(n_states))
        self.threshold = max(2, int(threshold))
        self._labels: Dict[str, Dict[str, Any]] = {}
        self.absorbed_literals: int = 0

    def _hash_tokens(self, tokens: Sequence[str]) -> List[int]:
        words = [0] * self.n_words
        for tok in tokens:
            bit = _fnv1a64_bytes(tok.lower().encode("utf-8")) % self.n_features
            words[bit >> 6] |= 1 << (bit & 63)
        return words

    def _ensure_label(self, label: str) -> Dict[str, Any]:
        st = self._labels.get(label)
        if st is None:
            # Sparse dict per clause: feature_idx -> integer TA state in [0, 2*n_states]
            st = {
                "pos_ta": [{} for _ in range(self.n_clauses)],
                "neg_ta": [{} for _ in range(self.n_clauses)],
                "pos_masks": (ctypes.c_uint64 * (self.n_clauses * self.n_words))(),
                "neg_masks": (ctypes.c_uint64 * (self.n_clauses * self.n_words))(),
                "polarity": (ctypes.c_int8 * self.n_clauses)(*[1 if i % 2 == 0 else -1 for i in range(self.n_clauses)]),
                "absorbed_inc": [set() for _ in range(self.n_clauses)],
                "absorbed_exc": [set() for _ in range(self.n_clauses)],
            }
            self._labels[label] = st
        return st

    def _sync_masks(self, st: Dict[str, Any], c: int) -> None:
        base = c * self.n_words
        for w in range(self.n_words):
            st["pos_masks"][base + w] = 0
            st["neg_masks"][base + w] = 0
        for f, v in st["pos_ta"][c].items():
            if v > self.n_states:
                st["pos_masks"][base + (f >> 6)] |= 1 << (f & 63)
        for f in st["absorbed_inc"][c]:
            st["pos_masks"][base + (f >> 6)] |= 1 << (f & 63)
        for f, v in st["neg_ta"][c].items():
            if v > self.n_states:
                st["neg_masks"][base + (f >> 6)] |= 1 << (f & 63)

    def fit_example(self, tokens: Sequence[str], positive_label: str, *, all_labels: Optional[Sequence[str]] = None) -> None:
        feats = sorted({_fnv1a64_bytes(t.lower().encode("utf-8")) % self.n_features for t in tokens if t})
        if not feats:
            return
        targets = list(all_labels) if all_labels else list(set(self._labels.keys()) | {positive_label})
        if positive_label not in targets:
            targets.append(positive_label)
        hi = self.n_states * 2
        for lbl in targets:
            st = self._ensure_label(lbl)
            is_pos = (lbl == positive_label)
            # Deterministic sparse clause allocation: 1-literal & 2-literal conjunctive clauses
            # so partial unseen token subsets still fire with strong polarity votes (0 floats!)
            nf = len(feats)
            half = self.n_clauses // 2
            for k in range(min(nf, half)):
                f_primary = feats[k]
                c_pos = (f_primary % half) * 2
                c_upd = c_pos if is_pos else (c_pos + 1)
                pta = st["pos_ta"][c_upd]
                exc = st["absorbed_exc"][c_upd]
                inc = st["absorbed_inc"][c_upd]
                pair = (f_primary,) if (k % 2 == 0 or nf < 2) else (f_primary, feats[(k + 1) % nf])
                for f in pair:
                    if f in exc or f in inc:
                        continue
                    nv = pta.get(f, self.n_states) + 1
                    if nv >= hi:
                        inc.add(f)
                        pta.pop(f, None)
                        self.absorbed_literals += 1
                    else:
                        pta[f] = nv
                # Contracting pressure on literals not in current positive example
                fset = set(feats)
                for f in list(pta.keys()):
                    if f not in fset:
                        nv = pta[f] - 1
                        if nv <= 0:
                            exc.add(f)
                            pta.pop(f, None)
                            self.absorbed_literals += 1
                        else:
                            pta[f] = nv
                self._sync_masks(st, c_upd)

    def score_label(self, tokens: Sequence[str], label: str) -> int:
        st = self._labels.get(label)
        if st is None:
            return 0
        fw = self._hash_tokens(tokens)
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "sparse_tm_vote_u64"):
            f_arr = (ctypes.c_uint64 * self.n_words)(*fw)
            return int(lib.sparse_tm_vote_u64(
                f_arr, st["pos_masks"], st["neg_masks"], st["polarity"], self.n_clauses, self.n_words
            ))
        total = 0
        for c in range(self.n_clauses):
            base = c * self.n_words
            ok = True
            active = 0
            for w in range(self.n_words):
                p = int(st["pos_masks"][base + w])
                n = int(st["neg_masks"][base + w])
                active |= (p | n)
                if ((fw[w] & p) != p) or ((fw[w] & n) != 0):
                    ok = False
                    break
            if ok and active:
                total += int(st["polarity"][c])
        return total

    def predict(self, tokens: Sequence[str]) -> Tuple[Optional[str], Dict[str, int]]:
        scores = {lbl: self.score_label(tokens, lbl) for lbl in self._labels}
        if not scores:
            return None, {}
        best_lbl = max(scores, key=lambda k: (scores[k], k))
        vals = sorted(scores.values(), reverse=True)
        if vals[0] <= 0 or (len(vals) > 1 and vals[0] == vals[1]):
            return None, scores
        return best_lbl, scores


class JitRLAdvantageRanker:
    """Just-In-Time RL (ICML 2026, arXiv:2601.18510) training-free policy modulator.

    Exact closed-form KL-constrained advantage update: `z' = z + beta * A_hat(s, a)`,
    where `A_hat(s, a) = Q_hat(s, a) - V_hat(s)` is computed on the fly from non-parametric
    retrieved trajectory triplets `(context_key, action, reward)` with ZERO gradient updates.
    """

    def __init__(self, *, beta: float = 1.5, capacity: int = 2048) -> None:
        self.beta = float(beta)
        self._ring = SEMCACHERing(capacity=capacity)
        self._global_sum: Dict[str, float] = {}
        self._global_cnt: Dict[str, int] = {}

    def observe(self, context: str, action: str, reward: float) -> None:
        r = float(reward)
        self._ring.record(context, {"action": action, "reward": r}, tag="jitrl")
        self._global_sum[action] = self._global_sum.get(action, 0.0) + r
        self._global_cnt[action] = self._global_cnt.get(action, 0) + 1

    def advantage(self, context: str, action: str, *, top_k: int = 24, max_hamming: int = 26) -> float:
        hits = self._ring.probe(context, top_k=top_k, max_hamming=max_hamming, tag="jitrl")
        w_all = 0.0
        r_all = 0.0
        w_act = 0.0
        r_act = 0.0
        for h in hits:
            w = max(0.05, float(h["similarity"]))
            pl = h["payload"]
            r = float(pl["reward"])
            w_all += w
            r_all += w * r
            if pl["action"] == action:
                w_act += w
                r_act += w * r
        if w_all > 0.0 and w_act > 0.0:
            v_hat = r_all / w_all
            q_hat = r_act / w_act
            return q_hat - v_hat
        # Shrink back to empirical global action baseline if unseen in local neighborhood
        tot_n = sum(self._global_cnt.values())
        if tot_n > 0 and self._global_cnt.get(action, 0) > 0:
            v_g = sum(self._global_sum.values()) / tot_n
            q_g = self._global_sum[action] / self._global_cnt[action]
            return 0.5 * (q_g - v_g)
        return 0.0

    def rank_candidates(
        self, context: str, candidates: Sequence[Tuple[str, float, Any]]
    ) -> List[Tuple[str, float, Any]]:
        """Modulate prior logits `z` -> `z + beta * A_hat(context, action)` and sort descending."""
        rescored = [
            (act, float(z) + self.beta * self.advantage(context, act), payload)
            for act, z, payload in candidates
        ]
        rescored.sort(key=lambda x: x[1], reverse=True)
        return rescored


class StagedSuffixArray:
    """SoftMatcha 2 (ICML 2026) staged 2-byte directory exact byte suffix array (0 weights)."""

    def __init__(self, data: bytes = b"") -> None:
        self._data = bytes(data)
        self._n = len(self._data)
        self._sa: Any = None
        self._text_buf: Any = None
        self._dir_lo: List[int] = [0] * 65536
        self._dir_hi: List[int] = [0] * 65536
        if self._n > 0:
            self._build()

    def _build(self) -> None:
        d = self._data
        n = self._n
        self._text_buf = (ctypes.c_uint8 * n).from_buffer_copy(d)
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "build_sa_doubling"):
            sa_arr = (ctypes.c_int32 * n)()
            lib.build_sa_doubling(self._text_buf, n, sa_arr)
            self._sa = sa_arr
            sa_py = [int(sa_arr[i]) for i in range(n)]
        else:
            sa_py = sorted(range(n), key=lambda i: d[i:])
            self._sa = (ctypes.c_int32 * n)(*sa_py)
        lo = [n] * 65536
        hi = [0] * 65536
        for rank, pos in enumerate(sa_py):
            b0 = d[pos]
            b1 = d[pos + 1] if pos + 1 < n else 0
            key = (b0 << 8) | b1
            if rank < lo[key]:
                lo[key] = rank
            if rank + 1 > hi[key]:
                hi[key] = rank + 1
        self._dir_lo = lo
        self._dir_hi = hi
        self._dir_lo_c = (ctypes.c_int32 * 65536)(*lo)
        self._dir_hi_c = (ctypes.c_int32 * 65536)(*hi)

    def bigram_min_support(self, pattern: bytes) -> int:
        """SoftMatcha 2 (ICML 2026) O(|pat|) corpus-aware bigram pruning check (0 SA seeks)."""
        if not pattern or self._n == 0:
            return 0
        if len(pattern) < 2:
            return 1
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "softmatcha2_all_bigrams_present"):
            pb = (ctypes.c_uint8 * len(pattern)).from_buffer_copy(pattern)
            return int(lib.softmatcha2_all_bigrams_present(pb, len(pattern), self._dir_lo_c, self._dir_hi_c))
        min_span = self._n
        for i in range(len(pattern) - 1):
            bg = (pattern[i] << 8) | pattern[i + 1]
            sp = self._dir_hi[bg] - self._dir_lo[bg]
            if sp <= 0:
                return 0
            if sp < min_span:
                min_span = sp
        return min_span

    def soft_search_pruned(
        self,
        tokens: Sequence[str],
        synonyms: Optional[Dict[str, Sequence[str]]] = None,
        *,
        sep: str = " ",
        allow_skip_one: bool = True,
        max_candidates: int = 128,
        max_hits_per_cand: int = 8,
    ) -> Dict[str, Any]:
        """SoftMatcha 2 dynamic corpus-aware soft pattern matching (sub + optional deletion).

        Prunes dead prefix expansions immediately via `bigram_min_support` before touching
        the suffix array, avoiding exponential blowup with zero neural weights.
        """
        syn_map = synonyms or {}
        if not tokens or self._n == 0:
            return {"matches": [], "pruned": 0, "sa_lookups": 0}
        # Beam of byte prefixes surviving corpus bigram support check
        beam: List[Tuple[int, Tuple[str, ...]]] = [(self._n, ())]
        pruned = 0
        for tok in tokens:
            alts = [tok] + [a for a in syn_map.get(tok, ()) if a != tok]
            nxt: List[Tuple[int, Tuple[str, ...]]] = []
            for _, pref in beam:
                for alt in alts:
                    cand_t = pref + (alt,)
                    raw = sep.join(cand_t).encode("utf-8", errors="ignore")
                    sup = self.bigram_min_support(raw)
                    if sup > 0:
                        nxt.append((sup, cand_t))
                    else:
                        pruned += 1
            if allow_skip_one and len(tokens) >= 3 and len(nxt) == 0:
                nxt = list(beam)
            nxt.sort(key=lambda x: x[0], reverse=True)
            beam = nxt[:max_candidates]
            if not beam:
                break
        matches: List[Dict[str, Any]] = []
        sa_lookups = 0
        for _, cand_t in beam:
            if not cand_t:
                continue
            raw = sep.join(cand_t).encode("utf-8", errors="ignore")
            sa_lookups += 1
            cnt, locs = self.count_and_locate(raw, max_hits=max_hits_per_cand)
            if cnt > 0:
                matches.append({"phrase": sep.join(cand_t), "count": cnt, "positions": locs})
        matches.sort(key=lambda m: (len(m["phrase"]), m["count"]), reverse=True)
        return {"matches": matches, "pruned": pruned, "sa_lookups": sa_lookups}

    def count_and_locate(self, pattern: bytes, *, max_hits: int = 32) -> Tuple[int, List[int]]:
        if not pattern or self._n == 0:
            return 0, []
        if len(pattern) >= 2:
            key = (pattern[0] << 8) | pattern[1]
            lo_i, hi_i = self._dir_lo[key], self._dir_hi[key]
            if lo_i >= hi_i:
                return 0, []
        else:
            lo_i, hi_i = 0, self._n
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "staged_sa_find_range"):
            pb = (ctypes.c_uint8 * len(pattern)).from_buffer_copy(pattern)
            olo = ctypes.c_int32(0)
            ohi = ctypes.c_int32(0)
            cnt = int(lib.staged_sa_find_range(
                self._text_buf, self._n, self._sa, lo_i, hi_i, pb, len(pattern),
                ctypes.byref(olo), ctypes.byref(ohi),
            ))
            locs = [int(self._sa[i]) for i in range(olo.value, min(ohi.value, olo.value + max_hits))]
            return cnt, locs
        d = self._data
        m = len(pattern)
        matches = [int(self._sa[r]) for r in range(lo_i, hi_i) if d[self._sa[r] : self._sa[r] + m] == pattern]
        return len(matches), matches[:max_hits]


class ApartnessAutomataOracle:
    """Phase L2: C99-accelerated L# constructive apartness helper (Vaandrager et al. 2022).

    Maintains partial Mealy/Moore observation rows `(state_id -> {input_sym: output_val})`
    and computes exact separating input witnesses `q # p` without bloated tables.
    """

    _UNK_U64 = 0xFFFFFFFFFFFFFFFF

    def __init__(self, alphabet: Sequence[str]) -> None:
        self.alphabet: Tuple[str, ...] = tuple(alphabet)
        self._sym_idx: Dict[str, int] = {s: i for i, s in enumerate(self.alphabet)}
        self._rows: Dict[str, List[int]] = {}

    @staticmethod
    def _hash_obs(val: Any) -> int:
        h = int.from_bytes(hashlib.blake2b(repr(val).encode("utf-8"), digest_size=8).digest(), "little")
        return h if h != 0xFFFFFFFFFFFFFFFF else 0xFFFFFFFFFFFFFFFE

    def observe(self, state_id: str, inp: str, output: Any) -> None:
        if inp not in self._sym_idx:
            self._sym_idx[inp] = len(self.alphabet)
            self.alphabet = self.alphabet + (inp,)
            for row in self._rows.values():
                row.append(self._UNK_U64)
        row = self._rows.setdefault(state_id, [self._UNK_U64] * len(self.alphabet))
        row[self._sym_idx[inp]] = self._hash_obs(output)

    def find_witness(self, s_a: str, s_b: str) -> Optional[str]:
        ra = self._rows.get(s_a)
        rb = self._rows.get(s_b)
        if ra is None or rb is None:
            return None
        n = min(len(ra), len(rb))
        if n == 0:
            return None
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "apartness_find_witness_u64"):
            ca = (ctypes.c_uint64 * n)(*ra[:n])
            cb = (ctypes.c_uint64 * n)(*rb[:n])
            k = int(lib.apartness_find_witness_u64(ca, cb, n, ctypes.c_uint64(self._UNK_U64)))
            return self.alphabet[k] if 0 <= k < n else None
        for k in range(n):
            if ra[k] != self._UNK_U64 and rb[k] != self._UNK_U64 and ra[k] != rb[k]:
                return self.alphabet[k]
        return None

    def basis_partition(self) -> List[List[str]]:
        """Greedy clique/compatibility quotient grouping non-apart states."""
        groups: List[List[str]] = []
        for sid in sorted(self._rows.keys()):
            placed = False
            for grp in groups:
                if all(self.find_witness(sid, other) is None for other in grp):
                    grp.append(sid)
                    placed = True
                    break
            if not placed:
                groups.append([sid])
        return groups


class GraphTsetlinMachine:
    """Phase L3: Zero-float 1-hop Graph Tsetlin Machine (Granmo et al., arXiv:2507.14874).

    Operates over arbitrary directed/undirected graphs (Python ASTs, DOM/AXTrees,
    RGB Gestalt object graphs, DRS semantic graphs) using pure bitwise C99 clauses
    over `[own_features | OR(neighbor_features)]` — zero floating-point weights.
    """

    def __init__(self, n_features: int = 128, n_clauses: int = 16, n_states: int = 4) -> None:
        self.n_words = max(1, (int(n_features) + 63) // 64)
        self.n_features = self.n_words * 64
        self.stride = self.n_words * 2  # [own | 1-hop OR-aggregated neighbors]
        self.n_clauses = max(2, int(n_clauses) - (int(n_clauses) % 2))
        self.n_states = max(2, int(n_states))
        self._pos_state: Dict[str, List[List[int]]] = {}
        self._neg_state: Dict[str, List[List[int]]] = {}
        self._pol: List[int] = [1 if i % 2 == 0 else -1 for i in range(self.n_clauses)]
        self._feat_map: Dict[str, int] = {}

    def _feat_bit(self, tok: str) -> int:
        idx = self._feat_map.get(tok)
        if idx is None:
            h = int.from_bytes(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest(), "little")
            idx = h % self.n_features
            self._feat_map[tok] = idx
        return idx

    def _encode_graph(
        self, node_tokens: Sequence[Sequence[str]], edges: Sequence[Tuple[int, int]]
    ) -> Tuple[List[int], List[int], List[int]]:
        n = len(node_tokens)
        feats = [0] * (n * self.n_words)
        for u, toks in enumerate(node_tokens):
            base = u * self.n_words
            for t in toks:
                b = self._feat_bit(str(t))
                feats[base + (b >> 6)] |= 1 << (b & 63)
        adj: List[List[int]] = [[] for _ in range(n)]
        for u, v in edges:
            if 0 <= u < n and 0 <= v < n and u != v:
                adj[u].append(v)
        offs = [0]
        nbrs: List[int] = []
        for u in range(n):
            nbrs.extend(adj[u])
            offs.append(len(nbrs))
        return feats, offs, nbrs

    def _ensure_label(self, label: str) -> None:
        if label not in self._pos_state:
            width = self.n_features * 2
            self._pos_state[label] = [[0] * width for _ in range(self.n_clauses)]
            self._neg_state[label] = [[0] * width for _ in range(self.n_clauses)]

    def _compile_masks(self, label: str) -> Tuple[List[int], List[int]]:
        ps = self._pos_state[label]
        ns = self._neg_state[label]
        thr = self.n_states // 2
        pm = [0] * (self.n_clauses * self.stride)
        nm = [0] * (self.n_clauses * self.stride)
        for c in range(self.n_clauses):
            base = c * self.stride
            psc, nsc = ps[c], ns[c]
            for b, st in enumerate(psc):
                if st >= thr:
                    pm[base + (b >> 6)] |= 1 << (b & 63)
            for b, st in enumerate(nsc):
                if st >= thr:
                    nm[base + (b >> 6)] |= 1 << (b & 63)
        return pm, nm

    def fit_node(
        self,
        node_tokens: Sequence[Sequence[str]],
        edges: Sequence[Tuple[int, int]],
        target_node: int,
        label: str,
        *,
        all_labels: Sequence[str] = (),
    ) -> None:
        """Deterministic Type-I / Type-II Tsetlin automaton update on a single graph node."""
        n = len(node_tokens)
        if not (0 <= target_node < n):
            return
        feats, offs, nbrs = self._encode_graph(node_tokens, edges)
        own = feats[target_node * self.n_words : (target_node + 1) * self.n_words]
        nbr = [0] * self.n_words
        for e in range(offs[target_node], offs[target_node + 1]):
            v = nbrs[e]
            for w in range(self.n_words):
                nbr[w] |= feats[v * self.n_words + w]
        aug = own + nbr
        labels = list(dict.fromkeys([label] + list(all_labels)))
        width = self.n_features * 2
        hi = self.n_states
        for lb in labels:
            self._ensure_label(lb)
            is_pos = lb == label
            ps, ns = self._pos_state[lb], self._neg_state[lb]
            for c in range(self.n_clauses):
                pol = self._pol[c]
                want_fire = (is_pos and pol > 0) or ((not is_pos) and pol < 0)
                if want_fire:
                    # Include active bits of matching node+neighborhood, forget absent ones
                    for w in range(self.stride):
                        word = aug[w]
                        base_b = w * 64
                        for bit in range(64):
                            idx = base_b + bit
                            if idx >= width:
                                break
                            if (word >> bit) & 1:
                                if ps[c][idx] < hi:
                                    ps[c][idx] += 1
                                if ns[c][idx] > 0:
                                    ns[c][idx] -= 1
                            else:
                                if ps[c][idx] > 0:
                                    ps[c][idx] -= 1
                else:
                    # Exclude false-firing positive clauses by reinforcing negated witness bits
                    for w in range(self.stride):
                        word = aug[w]
                        base_b = w * 64
                        for bit in range(64):
                            idx = base_b + bit
                            if idx >= width:
                                break
                            if ((word >> bit) & 1) and ps[c][idx] == 0:
                                if ns[c][idx] < hi:
                                    ns[c][idx] += 1

    def score_nodes(
        self, node_tokens: Sequence[Sequence[str]], edges: Sequence[Tuple[int, int]], label: str
    ) -> List[int]:
        n = len(node_tokens)
        if n == 0 or label not in self._pos_state:
            return [0] * n
        feats, offs, nbrs = self._encode_graph(node_tokens, edges)
        pm, nm = self._compile_masks(label)
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "graph_tm_propagate_vote_u64"):
            c_feats = (ctypes.c_uint64 * len(feats))(*feats)
            c_offs = (ctypes.c_int32 * len(offs))(*offs)
            c_nbrs = (ctypes.c_int32 * max(1, len(nbrs)))(*(nbrs if nbrs else [0]))
            c_pm = (ctypes.c_uint64 * len(pm))(*pm)
            c_nm = (ctypes.c_uint64 * len(nm))(*nm)
            c_pol = (ctypes.c_int8 * len(self._pol))(*self._pol)
            c_out = (ctypes.c_int32 * n)()
            lib.graph_tm_propagate_vote_u64(
                n, self.n_words, c_feats, c_offs, c_nbrs,
                self.n_clauses, c_pm, c_nm, c_pol, c_out,
            )
            return [int(c_out[i]) for i in range(n)]
        out = [0] * n
        for u in range(n):
            own = feats[u * self.n_words : (u + 1) * self.n_words]
            nbr = [0] * self.n_words
            for e in range(offs[u], offs[u + 1]):
                v = nbrs[e]
                for w in range(self.n_words):
                    nbr[w] |= feats[v * self.n_words + w]
            aug = own + nbr
            vote = 0
            for c in range(self.n_clauses):
                base = c * self.stride
                ok = True
                act = 0
                for w in range(self.stride):
                    p, ng = pm[base + w], nm[base + w]
                    act |= p | ng
                    if ((aug[w] & p) != p) or ((aug[w] & ng) != 0):
                        ok = False
                        break
                if ok and act:
                    vote += self._pol[c]
            out[u] = vote
        return out

    def predict_node(
        self, node_tokens: Sequence[Sequence[str]], edges: Sequence[Tuple[int, int]], target_node: int
    ) -> Tuple[Optional[str], Dict[str, int]]:
        scores = {lb: self.score_nodes(node_tokens, edges, lb)[target_node] for lb in sorted(self._pos_state)}
        if not scores:
            return None, {}
        best = max(scores.items(), key=lambda kv: (kv[1], kv[0]))[0]
        return best, scores


class MaxSynthMDLCombiner:
    """Phase L3: Noise-tolerant MDL rule combiner inspired by MaxSynth (AAAI 2024/2026).

    Minimizes exact `Cost(H) = sum(size(r)) + w_fp * |FP(H)| + w_fn * |FN(H)|` with
    optimally sound pruning (`size(r) >= w_fn * |TP_new(r)| - w_fp * |FP_new(r)|`),
    tolerating up to 30-40% label noise without overfitting single noisy outliers.
    """

    @staticmethod
    def select_mdl_rules(
        candidates: Sequence[Dict[str, Any]],
        n_pos: int,
        n_neg: int,
        *,
        w_fp: float = 1.0,
        w_fn: float = 1.0,
        exact_branch_limit: int = 16,
    ) -> Dict[str, Any]:
        """Each candidate dict: `{id, size, pos_mask (int bitset), neg_mask (int bitset)}`."""
        all_pos = (1 << n_pos) - 1 if n_pos > 0 else 0
        # Optimally sound pruning (MaxSynth Prop. 2): drop any rule whose individual cost
        # cannot beat leaving its own covered positives uncovered!
        surviving: List[Dict[str, Any]] = []
        pruned = 0
        for r in candidates:
            pm = int(r["pos_mask"]) & all_pos
            nm = int(r["neg_mask"]) & ((1 << n_neg) - 1 if n_neg > 0 else 0)
            sz = float(r.get("size", 1))
            max_gain = w_fn * pm.bit_count() - w_fp * nm.bit_count() - sz
            if max_gain <= 0:
                pruned += 1
                continue
            surviving.append({"id": r["id"], "size": sz, "pos_mask": pm, "neg_mask": nm, "solo_gain": max_gain})

        surviving.sort(key=lambda r: (-r["solo_gain"], r["size"], str(r["id"])))
        base_cost = w_fn * n_pos
        best_cost = base_cost
        best_ids: List[Any] = []
        best_pm = 0
        best_nm = 0

        if len(surviving) <= exact_branch_limit:
            # Exact branch-and-bound optimal MDL subset (deterministic MaxSAT equivalent)
            m = len(surviving)
            suffix_pos = [0] * (m + 1)
            for i in range(m - 1, -1, -1):
                suffix_pos[i] = suffix_pos[i + 1] | surviving[i]["pos_mask"]

            def _dfs(idx: int, cur_sz: float, cur_pm: int, cur_nm: int, chosen: List[Any]) -> None:
                nonlocal best_cost, best_ids, best_pm, best_nm
                fp = cur_nm.bit_count()
                fn = (all_pos & ~cur_pm).bit_count()
                cost = cur_sz + w_fp * fp + w_fn * fn
                if cost < best_cost - 1e-9 or (abs(cost - best_cost) <= 1e-9 and len(chosen) < len(best_ids)):
                    best_cost = cost
                    best_ids = list(chosen)
                    best_pm = cur_pm
                    best_nm = cur_nm
                if idx >= m:
                    return
                # Sound lower bound: even if all remaining positives are covered at 0 size & 0 new FP
                min_fn = (all_pos & ~(cur_pm | suffix_pos[idx])).bit_count()
                if cur_sz + w_fp * fp + w_fn * min_fn >= best_cost - 1e-9:
                    return
                r = surviving[idx]
                if r["pos_mask"] & ~cur_pm:
                    chosen.append(r["id"])
                    _dfs(idx + 1, cur_sz + r["size"], cur_pm | r["pos_mask"], cur_nm | r["neg_mask"], chosen)
                    chosen.pop()
                _dfs(idx + 1, cur_sz, cur_pm, cur_nm, chosen)

            _dfs(0, 0.0, 0, 0, [])
        else:
            # Greedy net-MDL gain selection for large candidate pools
            cur_sz = 0.0
            cur_pm = 0
            cur_nm = 0
            used: set[int] = set()
            while True:
                best_i = -1
                best_delta = 1e-9
                for i, r in enumerate(surviving):
                    if i in used:
                        continue
                    new_tp = (r["pos_mask"] & ~cur_pm).bit_count()
                    new_fp = (r["neg_mask"] & ~cur_nm).bit_count()
                    delta = w_fn * new_tp - w_fp * new_fp - r["size"]
                    if delta > best_delta:
                        best_delta = delta
                        best_i = i
                if best_i < 0:
                    break
                used.add(best_i)
                r = surviving[best_i]
                cur_sz += r["size"]
                cur_pm |= r["pos_mask"]
                cur_nm |= r["neg_mask"]
                best_ids.append(r["id"])
            best_pm, best_nm = cur_pm, cur_nm
            best_cost = cur_sz + w_fp * best_nm.bit_count() + w_fn * (all_pos & ~best_pm).bit_count()

        return {
            "selected_ids": best_ids,
            "mdl_cost": round(best_cost, 4),
            "baseline_cost": round(base_cost, 4),
            "mdl_saved": round(base_cost - best_cost, 4),
            "tp": best_pm.bit_count(),
            "fp": best_nm.bit_count(),
            "fn": (all_pos & ~best_pm).bit_count(),
            "pruned_candidates": pruned,
        }


class ACEDeltaPlaybook:
    """Phase L4: Deterministic ACE Delta Playbook (ICLR 2026, arXiv:2510.04618v3) + Memento-Skills.

    Replaces monolithic context rewriting (which suffers context collapse) with itemized,
    content-addressed atomic delta bullets tracking `(helpful, harmful, counterexamples)`.
    Supports lossless JSONL persistence and instant rollback / refutation.
    """

    def __init__(self, *, max_entries: int = 2048) -> None:
        self.max_entries = max(16, int(max_entries))
        self._entries: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _bullet_id(domain: str, trigger: str, transform: str) -> str:
        raw = f"{domain.strip().lower()}|{trigger.strip()}|{transform.strip()}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:16]

    def merge_delta(
        self,
        domain: str,
        trigger: str,
        transform: str,
        *,
        preconditions: Sequence[str] = (),
        payload: Optional[Dict[str, Any]] = None,
        helpful_inc: int = 1,
        harmful_inc: int = 0,
        counterexample: Optional[str] = None,
        scope_facts: Optional[Sequence[str]] = None,
        run_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Deterministic grow-and-refine merge with observed scope intersection & run/repo isolation.

        Per SkillsBench / Live-SWE-agent (2026) and `skill_scope_acquisition_v1`:
          - `run_id` entries are disposable single-task notes (`clear_run_scope(run_id)` drops them).
          - `scope_facts` tightens via intersection on repeated successful firings.
        """
        bid = self._bullet_id(domain, trigger, transform)
        cur = self._entries.get(bid)
        if cur is None:
            cur = {
                "id": bid,
                "domain": domain,
                "trigger": trigger,
                "trigger_tokens": sorted(set(lex_alnum_lower(trigger))),
                "transform": transform,
                "preconditions": list(preconditions),
                "scope_facts": sorted(set(scope_facts)) if scope_facts is not None else [],
                "scope_tier": "run" if run_id else "repo",
                "run_id": run_id,
                "payload": dict(payload or {}),
                "helpful": 0,
                "harmful": 0,
                "counterexamples": [],
                "refuted": False,
            }
            self._entries[bid] = cur
        elif scope_facts is not None and helpful_inc > 0 and harmful_inc == 0:
            if cur.get("scope_facts"):
                cur["scope_facts"] = sorted(set(cur["scope_facts"]) & set(scope_facts))
            else:
                cur["scope_facts"] = sorted(set(scope_facts))
        cur["helpful"] += int(helpful_inc)
        cur["harmful"] += int(harmful_inc)
        if counterexample:
            ch = hashlib.sha256(counterexample.encode("utf-8")).hexdigest()[:12]
            if ch not in cur["counterexamples"]:
                cur["counterexamples"].append(ch)
        if cur["harmful"] >= 2 and cur["harmful"] > cur["helpful"]:
            cur["refuted"] = True
        if len(self._entries) > self.max_entries:
            self.prune_dominated()
        return dict(cur)

    def clear_run_scope(self, run_id: str) -> int:
        """Evict disposable single-ticket notes (`Live-SWE-agent` discipline)."""
        drop = [k for k, v in self._entries.items() if v.get("scope_tier") == "run" and v.get("run_id") == run_id]
        for k in drop:
            del self._entries[k]
        return len(drop)

    def retire_unprofitable(self, *, min_trials: int = 3, min_precision: float = 0.65) -> List[str]:
        """Contribution-ledger self-pruning: retire skills whose verified precision drops under drift."""
        retired: List[str] = []
        for e in self._entries.values():
            if e["refuted"]:
                continue
            tot = int(e["helpful"]) + int(e["harmful"])
            if tot >= min_trials and (int(e["helpful"]) / max(1, tot)) < min_precision:
                e["refuted"] = True
                retired.append(e["id"])
        return retired

    def refute(self, bullet_id: str, counterexample: str = "") -> bool:
        e = self._entries.get(bullet_id)
        if e is None:
            return False
        e["harmful"] += 2
        e["refuted"] = True
        if counterexample:
            e["counterexamples"].append(hashlib.sha256(counterexample.encode("utf-8")).hexdigest()[:12])
        return True

    def update_q(self, bullet_id: str, reward: float, *, alpha: float = 0.30) -> Optional[float]:
        """MemRL (arXiv:2601.03192) non-parametric Q-value utility update (zero weight drift)."""
        e = self._entries.get(bullet_id)
        if e is None:
            return None
        prev_q = float(e.get("q_value", 0.5))
        new_q = prev_q + float(alpha) * (float(reward) - prev_q)
        e["q_value"] = round(new_q, 6)
        if reward > 0.0:
            e["helpful"] = int(e["helpful"]) + 1
        elif reward < 0.0:
            e["harmful"] = int(e["harmful"]) + 1
        return e["q_value"]

    @staticmethod
    def canonicalize_episode_constants(expr: str) -> Tuple[str, Dict[str, str]]:
        """Parameterize hardcoded numeric/quoted constants before promoting a skill across task boundaries
        (fixes the 74% episode-script abandonment failure measured in arXiv:2610.11450)."""
        out: List[str] = []
        bindings: Dict[str, str] = {}
        i, n = 0, len(expr)
        slot_k = 0
        while i < n:
            ch = expr[i]
            if ch in ("'", '"'):
                j = expr.find(ch, i + 1)
                if j != -1:
                    lit = expr[i : j + 1]
                    key = f"$STR_{slot_k}"
                    slot_k += 1
                    bindings[key] = lit
                    out.append(key)
                    i = j + 1
                    continue
            if ch.isdigit() and (i == 0 or not (expr[i - 1].isalnum() or expr[i - 1] == "_")):
                j = i + 1
                while j < n and (expr[j].isdigit() or (expr[j] == "." and j + 1 < n and expr[j + 1].isdigit())):
                    j += 1
                num = expr[i:j]
                key = f"$NUM_{slot_k}"
                slot_k += 1
                bindings[key] = num
                out.append(key)
                i = j
                continue
            out.append(ch)
            i += 1
        return "".join(out), bindings

    def query(
        self,
        domain: str,
        text: str,
        *,
        top_k: int = 5,
        include_refuted: bool = False,
        observed_facts: Optional[Sequence[str]] = None,
        run_id: Optional[str] = None,
        two_phase_q: bool = False,
        pool_k: int = 16,
    ) -> List[Dict[str, Any]]:
        q_toks = set(lex_alnum_lower(text))
        obs_set = set(observed_facts) if observed_facts is not None else None
        scored: List[Tuple[float, float, Dict[str, Any]]] = []
        for e in self._entries.values():
            if not include_refuted and e["refuted"]:
                continue
            if domain and e["domain"] != domain:
                continue
            if e.get("scope_tier") == "run" and e.get("run_id") != run_id:
                continue
            req = e.get("scope_facts")
            if obs_set is not None and req and not set(req).issubset(obs_set):
                continue
            et = set(e["trigger_tokens"])
            ov = len(q_toks & et) / max(1, len(q_toks | et)) if (q_toks or et) else 0.0
            if ov <= 0.0 and q_toks:
                continue
            net = (e["helpful"] + 0.5) / (e["helpful"] + e["harmful"] + 1.0)
            q_val = float(e.get("q_value", net))
            sem_sc = ov * net + 0.05 * math.log1p(e["helpful"])
            scored.append((sem_sc, q_val, e))
        scored.sort(key=lambda x: x[0], reverse=True)
        if two_phase_q:
            # Phase 1: semantic candidate pool; Phase 2: rank by learned Q-value utility!
            pool = scored[: max(top_k, pool_k)]
            pool.sort(key=lambda x: (x[1], x[0]), reverse=True)
            return [{**e, "score": round(sc, 4), "q_value": round(qv, 4)} for sc, qv, e in pool[:top_k]]
        return [{**e, "score": round(sc, 4)} for sc, _qv, e in scored[:top_k]]

    def prune_dominated(self) -> int:
        before = len(self._entries)
        ranked = sorted(
            self._entries.values(),
            key=lambda e: (not e["refuted"], e["helpful"] - e["harmful"], e["helpful"]),
            reverse=True,
        )
        self._entries = {e["id"]: e for e in ranked[: self.max_entries]}
        return before - len(self._entries)

    def save_jsonl(self, path: str | Path) -> int:
        import json as _json
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        lines = [_json.dumps(e, sort_keys=True) for e in self._entries.values()]
        p.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        return len(lines)

    def load_jsonl(self, path: str | Path) -> int:
        import json as _json
        p = Path(path)
        if not p.exists():
            return 0
        cnt = 0
        for raw in p.read_text(encoding="utf-8").splitlines():
            raw = raw.strip()
            if not raw:
                continue
            e = _json.loads(raw)
            if isinstance(e, dict) and "id" in e:
                self._entries[str(e["id"])] = e
                cnt += 1
        return cnt

    def __len__(self) -> int:
        return len(self._entries)


class DWNLut6Router:
    """Phase M2/M3: Differentiable/Online Weightless Network (`LUT-6`, NeurIPS 2024 / BitLogic 2026).

    Strictly ZERO floating-point weights and ZERO multiply-adds during inference:
    each node is a 64-bit Boolean truth table (`uint64_t`) addressed by 6 hashed binary
    feature bits (VC-dimension `2^6 = 64` vs `7` for a linear neuron). Evaluated in C99 via
    `dwn_lut6_eval_batch_u64` when compiled.
    """

    def __init__(self, labels: Sequence[str], *, n_features: int = 128, luts_per_class: int = 16) -> None:
        self.labels = list(labels)
        self._l2i = {lb: i for i, lb in enumerate(self.labels)}
        self.n_features = max(64, ((int(n_features) + 63) // 64) * 64)
        self.n_words = self.n_features // 64
        self.luts_per_class = max(1, int(luts_per_class))
        self.n_luts = len(self.labels) * self.luts_per_class
        self._wiring: List[Tuple[int, ...]] = []
        self._lut_class: List[int] = []
        self._counts: List[List[int]] = []  # signed int polarity counters per 64-entry LUT
        self._tables: List[int] = [0] * self.n_luts
        for ci in range(len(self.labels)):
            for li in range(self.luts_per_class):
                seed = (ci * 1315423911 + li * 2654435761 + 0x9E3779B9) & 0xFFFFFFFFFFFFFFFF
                bits: List[int] = []
                for k in range(6):
                    seed = ((seed ^ (seed >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
                    bits.append(int(seed % self.n_features))
                self._wiring.append(tuple(bits))
                self._lut_class.append(ci)
                self._counts.append([0] * 64)

    def encode_tokens(self, tokens: Sequence[str]) -> List[int]:
        words = [0] * self.n_words
        for tok in tokens:
            h = _fnv1a64_bytes(tok.lower().encode("utf-8", errors="ignore"))
            bi = int(h % self.n_features)
            words[bi >> 6] |= 1 << (bi & 63)
            # Second independent hash bit (Bloom-RAM BTHOWeN encoding)
            bi2 = int(((h >> 17) ^ (h * 0x9E3779B97F4A7C15)) % self.n_features)
            words[bi2 >> 6] |= 1 << (bi2 & 63)
        return words

    def _addr(self, words: Sequence[int], w_idx: Tuple[int, ...]) -> int:
        addr = 0
        for k, bi in enumerate(w_idx):
            if (words[bi >> 6] >> (bi & 63)) & 1:
                addr |= 1 << k
        return addr

    def fit_one(self, tokens: Sequence[str], label: str) -> None:
        if label not in self._l2i:
            return
        tgt = self._l2i[label]
        words = self.encode_tokens(tokens)
        for li in range(self.n_luts):
            addr = self._addr(words, self._wiring[li])
            cnt = self._counts[li]
            delta = 2 if self._lut_class[li] == tgt else -1
            cnt[addr] = max(-16, min(16, cnt[addr] + delta))
            if cnt[addr] > 0:
                self._tables[li] |= 1 << addr
            else:
                self._tables[li] &= ~(1 << addr)

    def predict_batch(self, token_lists: Sequence[Sequence[str]]) -> List[Tuple[str, Dict[str, int]]]:
        n_s = len(token_lists)
        n_c = len(self.labels)
        if n_s == 0 or n_c == 0:
            return []
        encoded = [self.encode_tokens(ts) for ts in token_lists]
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "dwn_lut6_eval_batch_u64"):
            flat_f = (ctypes.c_uint64 * (n_s * self.n_words))(*[w for row in encoded for w in row])
            t_arr = (ctypes.c_uint64 * self.n_luts)(*self._tables)
            w_arr = (ctypes.c_int32 * (self.n_luts * 6))(*[b for wt in self._wiring for b in wt])
            c_arr = (ctypes.c_int32 * self.n_luts)(*self._lut_class)
            out_v = (ctypes.c_int32 * (n_s * n_c))()
            lib.dwn_lut6_eval_batch_u64(flat_f, n_s, self.n_words, t_arr, w_arr, c_arr, self.n_luts, n_c, out_v)
            res: List[Tuple[str, Dict[str, int]]] = []
            for si in range(n_s):
                base = si * n_c
                votes = {self.labels[ci]: int(out_v[base + ci]) for ci in range(n_c)}
                best = max(self.labels, key=lambda lb: (votes[lb], -self._l2i[lb]))
                res.append((best, votes))
            return res
        res_py: List[Tuple[str, Dict[str, int]]] = []
        for words in encoded:
            votes = {lb: 0 for lb in self.labels}
            for li in range(self.n_luts):
                if (self._tables[li] >> self._addr(words, self._wiring[li])) & 1:
                    votes[self.labels[self._lut_class[li]]] += 1
            best = max(self.labels, key=lambda lb: (votes[lb], -self._l2i[lb]))
            res_py.append((best, votes))
        return res_py

    def predict(self, tokens: Sequence[str]) -> Tuple[str, Dict[str, int]]:
        return self.predict_batch([tokens])[0]


class CompressionNCDCTS:
    """Phase M2/M3: Parameter-free compression similarity (`NCD`, arXiv:2609.21309) + C99 byte-context
    surprise (`cts_context_surprise_q8`). Strictly zero weights, zero embeddings, zero regex.
    """

    @staticmethod
    def ncd(a: str | bytes, b: str | bytes) -> float:
        import zlib

        ba = a.encode("utf-8", errors="ignore") if isinstance(a, str) else bytes(a)
        bb = b.encode("utf-8", errors="ignore") if isinstance(b, str) else bytes(b)
        if not ba and not bb:
            return 0.0
        ca = len(zlib.compress(ba, level=6))
        cb = len(zlib.compress(bb, level=6))
        cab = len(zlib.compress(ba + b"\x00" + bb, level=6))
        return max(0.0, (cab - min(ca, cb)) / max(1, max(ca, cb)))

    @staticmethod
    def surprise_bits(reference: str | bytes, query: str | bytes) -> float:
        br = reference.encode("utf-8", errors="ignore") if isinstance(reference, str) else bytes(reference)
        bq = query.encode("utf-8", errors="ignore") if isinstance(query, str) else bytes(query)
        if not bq:
            return 0.0
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "cts_context_surprise_q8"):
            ra = (ctypes.c_uint8 * max(1, len(br))).from_buffer_copy(br if br else b"\x00")
            qa = (ctypes.c_uint8 * len(bq)).from_buffer_copy(bq)
            q8 = int(lib.cts_context_surprise_q8(ra, len(br), qa, len(bq)))
            return round(q8 / 256.0, 4)
        # Pure-Python fallback
        seen = {br[i : i + 3] for i in range(max(0, len(br) - 2))}
        bits = 0.0
        for i in range(len(bq)):
            bits += 1.25 if (i >= 2 and bq[i - 2 : i + 1] in seen) else 6.0
        return round(bits, 4)

    @classmethod
    def classify_nearest(cls, query: str, labeled_docs: Sequence[Tuple[str, str]]) -> Optional[str]:
        if not labeled_docs:
            return None
        best_lb: Optional[str] = None
        best_d = 1e9
        for lb, doc in labeled_docs:
            d = cls.ncd(query, doc) + 0.05 * (cls.surprise_bits(doc, query) / max(1, len(query)))
            if d < best_d:
                best_d = d
                best_lb = lb
        return best_lb


class ECTASynthesizer:
    """Phase M1: Equality-Constrained Tree Automaton synthesizer (*Hectare*, Koppel et al. PLDI).

    Compactly represents entangled typed program spaces with static domain reduction
    (eliminating transitions whose required argument type has empty intersection with any
    inhabited state) + dynamic equality constraints (reusing a single unification variable
    across constrained positions, e.g. `eq(arg0, arg1)` or polymorphic type `T` binding).
    Zero neural weights, zero regex.
    """

    def __init__(self) -> None:
        # Components: `(name, param_types_tuple, ret_type, eq_groups_tuple)`
        # Type variables start with `'$'` (e.g. `'$T'`, `'list[$T]'`).
        self._components: List[Tuple[str, Tuple[str, ...], str, Tuple[Tuple[int, int], ...]]] = []

    def add_atom(self, name: str, typ: str) -> None:
        self._components.append((name, (), typ, ()))

    def add_func(
        self,
        name: str,
        param_types: Sequence[str],
        ret_type: str,
        *,
        equal_arg_pairs: Sequence[Tuple[int, int]] = (),
    ) -> None:
        self._components.append((name, tuple(param_types), ret_type, tuple(equal_arg_pairs)))

    @staticmethod
    def _unify_type(pat: str, concrete: str, env: Dict[str, str]) -> Optional[Dict[str, str]]:
        if pat == concrete:
            return env
        if pat.startswith("$"):
            if pat in env:
                return env if env[pat] == concrete else None
            nxt = dict(env)
            nxt[pat] = concrete
            return nxt
        if "[" in pat and pat.endswith("]") and "[" in concrete and concrete.endswith("]"):
            ph, pb = pat.split("[", 1)
            ch, cb = concrete.split("[", 1)
            if ph != ch:
                return None
            return ECTASynthesizer._unify_type(pb[:-1], cb[:-1], env)
        return None

    @staticmethod
    def _subst_type(pat: str, env: Dict[str, str]) -> str:
        out = pat
        for k, v in env.items():
            out = out.replace(k, v)
        return out

    def static_reduce(self, max_depth: int = 3) -> Tuple[List[Tuple[str, Tuple[str, ...], str, Tuple[Tuple[int, int], ...]]], int]:
        """Fixpoint static reduction removing transitions that can never be inhabited."""
        inhabited: set[str] = {ret for _, ps, ret, _ in self._components if not ps}
        kept_funcs = [c for c in self._components if not c[1]]
        remaining = [c for c in self._components if c[1]]
        for _ in range(max_depth):
            changed = False
            for comp in list(remaining):
                _, ps, ret, _ = comp
                # Check if at least one assignment from `inhabited` unifies all polymorphic params
                envs: List[Dict[str, str]] = [{}]
                for p in ps:
                    nxt_envs: List[Dict[str, str]] = []
                    for e in envs:
                        for ct in inhabited:
                            u = self._unify_type(p, ct, e)
                            if u is not None:
                                nxt_envs.append(u)
                    envs = nxt_envs
                    if not envs:
                        break
                if envs:
                    for e in envs:
                        rt = self._subst_type(ret, e)
                        if "$" not in rt and rt not in inhabited:
                            inhabited.add(rt)
                            changed = True
                    if comp not in kept_funcs:
                        kept_funcs.append(comp)
                        changed = True
            if not changed:
                break
        pruned = len(self._components) - len(kept_funcs)
        return kept_funcs, pruned

    def enumerate(self, target_type: str, *, max_depth: int = 2, limit: int = 32) -> Dict[str, Any]:
        reduced, pruned = self.static_reduce(max_depth=max_depth)
        memo: Dict[Tuple[str, int], List[str]] = {}

        def _inhabit(t_want: str, d: int) -> List[str]:
            key = (t_want, d)
            if key in memo:
                return memo[key]
            results: List[str] = []
            seen: set[str] = set()
            for name, ps, ret, eq_pairs in reduced:
                if len(results) >= limit:
                    break
                if not ps:
                    if ret == t_want and name not in seen:
                        seen.add(name)
                        results.append(name)
                    continue
                if d <= 0:
                    continue
                env0 = self._unify_type(ret, t_want, {})
                if env0 is None:
                    continue
                # Dynamic reduction: unify polymorphic params & enforce equal-subterm constraints
                known_types = sorted({r for _, p2, r, _ in reduced if not p2 and "$" not in r} | {t_want})

                def _fill(idx: int, env: Dict[str, str], chosen: List[str]) -> None:
                    if len(results) >= limit:
                        return
                    if idx == len(ps):
                        expr = f"{name}({', '.join(chosen)})"
                        if expr not in seen:
                            seen.add(expr)
                            results.append(expr)
                        return
                    # Enforce equality constraint against an earlier argument (no spurious enumeration!)
                    forced_idx = next((a for a, b in eq_pairs if b == idx and a < idx), None)
                    if forced_idx is not None:
                        _fill(idx + 1, env, chosen + [chosen[forced_idx]])
                        return
                    pt = self._subst_type(ps[idx], env)
                    cand_types = [pt] if "$" not in pt else [ct for ct in known_types if self._unify_type(pt, ct, env) is not None]
                    for ct in cand_types:
                        ne = self._unify_type(pt, ct, env)
                        if ne is None:
                            continue
                        for sub in _inhabit(ct, d - 1):
                            _fill(idx + 1, ne, chosen + [sub])
                            if len(results) >= limit:
                                return

                _fill(0, env0, [])
            memo[key] = results
            return results

        progs = _inhabit(target_type, max_depth)
        return {"target_type": target_type, "programs": progs, "pruned_transitions": pruned}


class SCIPSymbolGraph:
    """Phase M1: Incremental, evidence-backed code symbol graph (SCIP / `sinter` discipline).

    Design rule: **evidence or nothing.** Uniquely resolved definitions emit exact edges;
    overloaded / ambiguous calls are returned explicitly as `UNRESOLVED` instead of guessed.
    Incremental `reindex_file` produces the exact same SHA-256 `digest()` as a cold rebuild.
    Zero embeddings, zero neural weights, zero regex.
    """

    def __init__(self) -> None:
        self._file_defs: Dict[str, List[Dict[str, Any]]] = {}
        self._file_refs: Dict[str, List[Dict[str, Any]]] = {}
        self._file_imports: Dict[str, Dict[str, str]] = {}
        self._file_hashes: Dict[str, str] = {}

    def reindex_file(self, rel_path: str, source: str) -> bool:
        import ast as _ast

        rel = rel_path.replace("\\", "/")
        h = hashlib.sha256(source.encode("utf-8", errors="replace")).hexdigest()[:16]
        if self._file_hashes.get(rel) == h:
            return False
        defs: List[Dict[str, Any]] = []
        refs: List[Dict[str, Any]] = []
        imports: Dict[str, str] = {}
        try:
            tree = _ast.parse(source)
        except SyntaxError:
            self._file_defs[rel] = []
            self._file_refs[rel] = []
            self._file_imports[rel] = {}
            self._file_hashes[rel] = h
            return True
        mod_stem = rel[:-3].replace("/", ".") if rel.endswith(".py") else rel
        for nd in _ast.walk(tree):
            if isinstance(nd, _ast.ImportFrom) and nd.module:
                for alias in nd.names:
                    local = alias.asname or alias.name
                    imports[local] = f"{nd.module}.{alias.name}"
            elif isinstance(nd, _ast.Import):
                for alias in nd.names:
                    local = alias.asname or alias.name.split(".")[0]
                    imports[local] = alias.name
            elif isinstance(nd, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
                defs.append({
                    "symbol": f"{mod_stem}.{nd.name}",
                    "name": nd.name,
                    "kind": "class" if isinstance(nd, _ast.ClassDef) else "func",
                    "file": rel,
                    "line": int(nd.lineno),
                })
            elif isinstance(nd, _ast.Call):
                if isinstance(nd.func, _ast.Name):
                    refs.append({"name": nd.func.id, "file": rel, "line": int(nd.lineno), "attr": False})
                elif isinstance(nd.func, _ast.Attribute):
                    refs.append({"name": nd.func.attr, "file": rel, "line": int(nd.lineno), "attr": True})
        defs.sort(key=lambda d: (d["symbol"], d["line"]))
        refs.sort(key=lambda r: (r["file"], r["line"], r["name"]))
        self._file_defs[rel] = defs
        self._file_refs[rel] = refs
        self._file_imports[rel] = imports
        self._file_hashes[rel] = h
        return True

    def remove_file(self, rel_path: str) -> None:
        rel = rel_path.replace("\\", "/")
        self._file_defs.pop(rel, None)
        self._file_refs.pop(rel, None)
        self._file_imports.pop(rel, None)
        self._file_hashes.pop(rel, None)

    def resolve_call(self, caller_file: str, call_name: str) -> Dict[str, Any]:
        """Resolve a call target with explicit provenance; NEVER guess on ambiguous overloads."""
        rel = caller_file.replace("\\", "/")
        all_defs = [d for ds in self._file_defs.values() for d in ds]
        by_sym = {d["symbol"]: d for d in all_defs}
        imp = self._file_imports.get(rel, {}).get(call_name)
        if imp and imp in by_sym:
            return {"status": "RESOLVED", "evidence": "import_binding", "targets": [by_sym[imp]]}
        local = [d for d in self._file_defs.get(rel, ()) if d["name"] == call_name]
        if len(local) == 1:
            return {"status": "RESOLVED", "evidence": "local_scope", "targets": local}
        global_m = sorted([d for d in all_defs if d["name"] == call_name], key=lambda d: (d["file"], d["line"]))
        if len(global_m) == 1:
            return {"status": "RESOLVED", "evidence": "unique_repo_def", "targets": global_m}
        if len(global_m) > 1:
            return {"status": "UNRESOLVED", "evidence": "ambiguous_overload", "targets": global_m}
        return {"status": "UNRESOLVED", "evidence": "external_or_missing", "targets": []}

    def reverse_impact(self, symbol_name: str) -> Dict[str, Any]:
        """Return files that definitely reference `symbol_name` + explicitly flagged ambiguous callers."""
        certain: List[Dict[str, Any]] = []
        ambiguous: List[Dict[str, Any]] = []
        for frel, rlist in sorted(self._file_refs.items()):
            for r in rlist:
                if r["name"] != symbol_name:
                    continue
                res = self.resolve_call(frel, symbol_name)
                if res["status"] == "RESOLVED":
                    certain.append({"file": frel, "line": r["line"], "evidence": res["evidence"]})
                elif res["evidence"] == "ambiguous_overload":
                    ambiguous.append({"file": frel, "line": r["line"], "candidates": [t["symbol"] for t in res["targets"]]})
        return {"symbol": symbol_name, "certain_callers": certain, "ambiguous_callers": ambiguous}

    def digest(self) -> str:
        """Deterministic SHA-256 digest invariant to incremental vs cold build order."""
        import json as _json

        canon = {
            "files": {
                k: {"defs": self._file_defs[k], "refs": self._file_refs[k], "imports": sorted(self._file_imports[k].items())}
                for k in sorted(self._file_defs.keys())
            }
        }
        return hashlib.sha256(_json.dumps(canon, sort_keys=True).encode("utf-8")).hexdigest()[:24]


# ---------------------------------------------------------------------------
# Phase N0/N1/N4 Zero-Weight C99-Accelerated Engines
# ---------------------------------------------------------------------------


class MoveStructureBWTIndex:
    """RLBWT Move Structure (Nishimoto-Tabei / arXiv:2603.22147, 0 neural weights, 0 re.).

    Stores ONLY a single flat table of `r` maximal equal-character BWT runs:
    `(c, p, pi=LF(p), xi=run_containing(pi))` -> `O(r)` space, `O(1)` arithmetic LF step
    with no wavelet trees or bitvectors. Delegates backward search to C99 `move_bwt_count_u8`.
    """

    def __init__(self, data: bytes) -> None:
        if not data.endswith(b"\x00"):
            data = data + b"\x00"
        n = len(data)
        self.text_len = n
        # Suffix array sorted over rotations (fast doubling O(n log n))
        sa = self._build_sa(data)
        bwt = bytes(data[(p - 1) % n] for p in sa)
        # C-table (start offsets in F column)
        freq = [0] * 256
        for b in bwt:
            freq[b] += 1
        c_off = [0] * 256
        acc = 0
        for ch in range(256):
            c_off[ch] = acc
            acc += freq[ch]
        # Build maximal RLBWT runs
        run_c: List[int] = []
        run_p: List[int] = []
        run_pi: List[int] = []
        occ = [0] * 256
        i = 0
        while i < n:
            ch = bwt[i]
            run_c.append(ch)
            run_p.append(i)
            run_pi.append(c_off[ch] + occ[ch])
            j = i + 1
            while j < n and bwt[j] == ch:
                j += 1
            occ[ch] += j - i
            i = j
        import bisect as _bisect

        r = len(run_p)
        run_xi = [_bisect.bisect_right(run_p, pi) - 1 for pi in run_pi]
        self.n_runs = r
        self.run_ratio = round(n / max(1, r), 3)
        self._run_c = run_c
        self._run_p = run_p
        self._run_pi = run_pi
        self._run_xi = run_xi
        self._c_arr = (ctypes.c_uint8 * r)(*run_c)
        self._p_arr = (ctypes.c_int32 * r)(*run_p)
        self._pi_arr = (ctypes.c_int32 * r)(*run_pi)
        self._xi_arr = (ctypes.c_int32 * r)(*run_xi)

    @staticmethod
    def _build_sa(data: bytes) -> List[int]:
        n = len(data)
        sa = list(range(n))
        rk = list(data)
        tmp = [0] * n
        k = 1
        while k < n:
            sa.sort(key=lambda i: (rk[i], rk[i + k] if i + k < n else -1))
            tmp[sa[0]] = 0
            for idx in range(1, n):
                p, q = sa[idx - 1], sa[idx]
                kp = rk[p + k] if p + k < n else -1
                kq = rk[q + k] if q + k < n else -1
                tmp[q] = tmp[p] + (1 if (rk[p] != rk[q] or kp != kq) else 0)
            rk, tmp = tmp, rk
            if rk[sa[-1]] == n - 1:
                break
            k <<= 1
        return sa

    def count(self, pattern: bytes | str) -> int:
        pb = pattern.encode("utf-8", errors="ignore") if isinstance(pattern, str) else bytes(pattern)
        if not pb or self.n_runs == 0:
            return 0
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "move_bwt_count_u8"):
            pa = (ctypes.c_uint8 * len(pb)).from_buffer_copy(pb)
            return int(lib.move_bwt_count_u8(
                self._c_arr, self._p_arr, self._pi_arr, self._xi_arr,
                self.n_runs, self.text_len, pa, len(pb),
            ))
        # Exact Python mirror
        s, e = 0, self.text_len
        rs, re_ = 0, self.n_runs - 1
        rc, rp, rpi, rxi = self._run_c, self._run_p, self._run_pi, self._run_xi
        nr = self.n_runs
        for c in reversed(pb):
            fs = rs
            while fs <= re_ and rc[fs] != c:
                fs += 1
            if fs > re_:
                return 0
            sc = s if fs == rs else rp[fs]
            fe = re_
            while fe >= fs and rc[fe] != c:
                fe -= 1
            if fe < fs:
                return 0
            rend = rp[fe + 1] if fe + 1 < nr else self.text_len
            ec = (e if fe == re_ else rend) - 1
            if sc > ec:
                return 0
            s = rpi[fs] + (sc - rp[fs])
            rs = rxi[fs]
            while rs + 1 < nr and rp[rs + 1] <= s:
                rs += 1
            e_in = rpi[fe] + (ec - rp[fe])
            re_ = rxi[fe]
            while re_ + 1 < nr and rp[re_ + 1] <= e_in:
                re_ += 1
            e = e_in + 1
            if s >= e:
                return 0
        return e - s

    def complete_next_bytes(
        self,
        prefix: bytes | str,
        *,
        top_k: int = 5,
        max_len: int = 1,
        stop_bytes: bytes = b"\n",
    ) -> Dict[str, Any]:
        """Phase O3: Infini-gram (`COLM '24 / Apr 2025`) unbounded-n backoff completion over RLBWT.

        Starts from the longest suffix of `prefix` with nonzero corpus count (`effective_n`)
        and ranks candidate next bytes/tokens by exact conditional frequency — 0 neural weights.
        """
        pb = prefix.encode("utf-8", errors="ignore") if isinstance(prefix, str) else bytes(prefix)
        alpha = sorted({c for c in self._run_c if c != 0})
        if not alpha or self.n_runs == 0:
            return {"effective_n": 0, "context_count": 0, "candidates": [], "completion": b""}

        def _rank_one(ctx: bytes) -> Tuple[int, int, List[Tuple[int, int, float]]]:
            for start in range(len(ctx)):
                suf = ctx[start:]
                denom = self.count(suf)
                if denom > 0:
                    scored: List[Tuple[int, int, float]] = []
                    for ch in alpha:
                        cn = self.count(suf + bytes((ch,)))
                        if cn > 0:
                            scored.append((ch, cn, round(cn / denom, 4)))
                    if scored:
                        scored.sort(key=lambda t: (-t[1], t[0]))
                        return (len(suf), denom, scored)
            return (0, 0, [])

        eff_n, denom, scored = _rank_one(pb)
        top = [(bytes((c,)), cn, pr) for c, cn, pr in scored[: max(1, top_k)]]
        gen = bytearray()
        if max_len > 1 and scored:
            cur = pb
            for _ in range(max_len):
                _, _, sc = _rank_one(cur)
                if not sc:
                    break
                best_b = sc[0][0]
                if best_b in stop_bytes:
                    break
                gen.append(best_b)
                cur = (cur + bytes((best_b,)))[-64:]
        elif scored:
            gen.append(scored[0][0])
        return {
            "effective_n": eff_n,
            "context_count": denom,
            "candidates": top,
            "completion": bytes(gen),
        }


class SlottedEGraph:
    """Slotted E-Graph (PLDI 2025) + Deferred Batch Rewriting (Foresight, ACM CC'26).

    First-class bound/free variable slots ensure alpha-equivalent terms such as
    `lambda x: x + 1` and `lambda y: y + 1` share ONE canonical e-class automatically,
    eliminating variable-name blowup in library learning and program synthesis.
    """

    def __init__(self) -> None:
        self._parent: List[int] = []
        self._hashcons: Dict[Any, int] = {}
        self._classes: Dict[int, List[Any]] = {}
        self._pending_unions: List[Tuple[int, int]] = []
        self._alpha_merges = 0

    def find(self, eid: int) -> int:
        while self._parent[eid] != eid:
            self._parent[eid] = self._parent[self._parent[eid]]
            eid = self._parent[eid]
        return eid

    @staticmethod
    def alpha_canonicalize(term: Any) -> Tuple[Any, Tuple[str, ...]]:
        """Normalize free/bound variable names into positional slots `('$s0', '$s1', ...)`."""
        mapping: Dict[str, str] = {}
        order: List[str] = []

        def _walk(node: Any) -> Any:
            if isinstance(node, tuple) and node:
                op = node[0]
                if op == "var" and len(node) == 2 and isinstance(node[1], str):
                    nm = node[1]
                    if nm not in mapping:
                        mapping[nm] = f"$s{len(mapping)}"
                        order.append(nm)
                    return ("slot", mapping[nm])
                if op == "lam" and len(node) == 3 and isinstance(node[1], str):
                    param = node[1]
                    old = mapping.get(param)
                    slot = f"$b{len(mapping)}"
                    mapping[param] = slot
                    body = _walk(node[2])
                    if old is None:
                        del mapping[param]
                    else:
                        mapping[param] = old
                    return ("lam", slot, body)
                return (op, *(_walk(c) for c in node[1:]))
            return node

        return _walk(term), tuple(order)

    def add_term(self, term: Any) -> int:
        canon, _slots = self.alpha_canonicalize(term)
        return self._add_canon(canon)

    def _add_canon(self, node: Any) -> int:
        if isinstance(node, tuple) and node:
            op = node[0]
            if op in ("slot", "lit"):
                key = node
            else:
                ch = tuple(self._add_canon(c) if isinstance(c, tuple) else c for c in node[1:])
                key = (op, *ch)
        else:
            key = ("atom", node)
        existing = self._hashcons.get(key)
        if existing is not None:
            self._alpha_merges += 1
            return self.find(existing)
        eid = len(self._parent)
        self._parent.append(eid)
        self._hashcons[key] = eid
        self._classes[eid] = [key]
        return eid

    def defer_union(self, a: int, b: int) -> None:
        """Foresight-style deferred rewrite command (batch applied in `rebuild`)."""
        self._pending_unions.append((a, b))

    def rebuild(self) -> int:
        merged = 0
        while self._pending_unions:
            a, b = self._pending_unions.pop()
            ra, rb = self.find(a), self.find(b)
            if ra == rb:
                continue
            if ra > rb:
                ra, rb = rb, ra
            self._parent[rb] = ra
            self._classes[ra].extend(self._classes.pop(rb, ()))
            merged += 1
        # Congruence closure pass
        if merged:
            new_hc: Dict[Any, int] = {}
            for key, eid in list(self._hashcons.items()):
                r = self.find(eid)
                if isinstance(key, tuple) and key and key[0] not in ("slot", "lit", "atom"):
                    nkey = (key[0], *(self.find(c) if isinstance(c, int) and 0 <= c < len(self._parent) else c for c in key[1:]))
                else:
                    nkey = key
                prev = new_hc.get(nkey)
                if prev is not None and self.find(prev) != r:
                    self._pending_unions.append((prev, r))
                else:
                    new_hc[nkey] = r
            self._hashcons = new_hc
            if self._pending_unions:
                merged += self.rebuild()
        return merged

    def stats(self) -> Dict[str, int]:
        return {
            "eclasses": len(self._classes),
            "enodes": len(self._hashcons),
            "alpha_or_hc_merges": self._alpha_merges,
        }


class BalancedTopDAG:
    """Linear-time Balanced Top-DAG / Heavy-Path Tree SLP (Ganardi-Jez-Lohrey, ACM JACM).

    Collapses arbitrarily deep call chains, statement blocks, or trajectory trees of
    height `H` into a balanced grammar DAG of depth `O(log H)` with real `k >= 3.5x`
    depth collapse on tall hierarchies (H >= 50), plus DAG sharing of identical subtrees.
    """

    @staticmethod
    def _tree_height(node: Any) -> int:
        if not isinstance(node, tuple) or len(node) <= 1:
            return 1
        return 1 + max(BalancedTopDAG._tree_height(c) for c in node[1:])

    @staticmethod
    def _tree_size(node: Any) -> int:
        if not isinstance(node, tuple) or not node:
            return 1
        return 1 + sum(BalancedTopDAG._tree_size(c) for c in node[1:])

    @classmethod
    def compress(cls, root: Any) -> Dict[str, Any]:
        # Phase AO1: single-pass O(n) bottom-up subtree size & height memo (eliminates O(n^2) walk)
        sizes: Dict[int, int] = {}
        heights: Dict[int, int] = {}

        def _measure(n: Any) -> Tuple[int, int]:
            nid = id(n)
            prev_s = sizes.get(nid)
            if prev_s is not None:
                return prev_s, heights[nid]
            if not isinstance(n, tuple) or len(n) <= 1:
                sizes[nid] = 1
                heights[nid] = 1
                return 1, 1
            s = 1
            mh = 0
            for c in n[1:]:
                cs, ch = _measure(c)
                s += cs
                if ch > mh:
                    mh = ch
            sizes[nid] = s
            heights[nid] = 1 + mh
            return s, 1 + mh

        raw_sz, raw_h = _measure(root)
        memo: Dict[Any, int] = {}
        dag_nodes: List[Any] = []
        dag_depth: List[int] = []

        def _intern(spec: Any, d: int) -> int:
            prev = memo.get(spec)
            if prev is not None:
                return prev
            nid = len(dag_nodes)
            memo[spec] = nid
            dag_nodes.append(spec)
            dag_depth.append(d)
            return nid

        def _balance_chain(items: List[Tuple[str, Tuple[int, ...]]]) -> int:
            """Balanced binary vertical merge (O(log L) depth for a spine of length L!)."""
            if len(items) == 1:
                lbl, side = items[0]
                sd = max((dag_depth[s] for s in side), default=0)
                return _intern(("leaf_seg", lbl, side), 1 + sd)
            mid = len(items) >> 1
            left_id = _balance_chain(items[:mid])
            right_id = _balance_chain(items[mid:])
            return _intern(("vmerge", left_id, right_id), 1 + max(dag_depth[left_id], dag_depth[right_id]))

        def _decompose(node: Any) -> int:
            if not isinstance(node, tuple) or len(node) <= 1:
                return _intern(("atom", node), 1)
            # Extract heavy path (always descend into largest subtree -> each light edge halves size!)
            chain: List[Tuple[str, Tuple[int, ...]]] = []
            cur: Any = node
            while isinstance(cur, tuple) and len(cur) > 1:
                lbl = str(cur[0])
                children = cur[1:]
                heavy_i = max(range(len(children)), key=lambda i: sizes[id(children[i])])
                side_ids: List[int] = []
                for i, c in enumerate(children):
                    if i != heavy_i:
                        side_ids.append(_decompose(c))
                chain.append((lbl, tuple(side_ids)))
                cur = children[heavy_i]
            chain.append(("end:" + str(cur), ()))
            return _balance_chain(chain)

        root_id = _decompose(root)
        comp_h = dag_depth[root_id]
        return {
            "raw_height": raw_h,
            "compressed_height": comp_h,
            "depth_collapse_k": round(raw_h / max(1, comp_h), 3),
            "raw_nodes": raw_sz,
            "dag_nodes": len(dag_nodes),
            "node_ratio": round(raw_sz / max(1, len(dag_nodes)), 3),
            "root_id": root_id,
        }

    @staticmethod
    def ast_to_tuple(node: Any, *, binarize_lists: bool = False) -> Tuple[Any, ...]:
        """Convert a Python `ast.AST` into a canonical labeled ordered tuple tree.

        When `binarize_lists=True`, encodes statement/argument lists as right-nested `CONS`
        chains matching Lohrey-Reh-Sieber (arXiv:1712.05822) optimal Top-DAG compression.
        """
        import ast as _ast

        if isinstance(node, _ast.AST):
            ch: List[Any] = []
            for fn, fv in _ast.iter_fields(node):
                if isinstance(fv, _ast.AST):
                    ch.append(BalancedTopDAG.ast_to_tuple(fv, binarize_lists=binarize_lists))
                elif isinstance(fv, list):
                    if fv:
                        items = [BalancedTopDAG.ast_to_tuple(x, binarize_lists=binarize_lists) for x in fv]
                        if binarize_lists and len(items) > 1:
                            cur: Tuple[Any, ...] = items[-1]
                            for it in reversed(items[:-1]):
                                cur = (f"CONS:{fn}", it, cur)
                            ch.append(cur)
                        else:
                            ch.append((f"LIST:{fn}",) + tuple(items))
                elif fv is not None:
                    ch.append((f"VAL:{fn}={type(fv).__name__}:{fv!r}",))
            return (type(node).__name__,) + tuple(ch)
        return (f"LIT:{node!r}",)

    @classmethod
    def compress_lossless(cls, root: Any) -> Dict[str, Any]:
        """Linear-time O(n) weight-balanced lossless Top-DAG (Bille arXiv:1304.5702, Lohrey arXiv:1712.05822).

        Records each heavy child's slot index `heavy_i` so `decompress(payload) == root` is
        bit-exact lossless, and splits heavy chains by depth-weight (`1 << min(side_d, 20)`)
        to minimize DAG height `O(log n)` even on skewed real ASTs.
        """
        import sys as _sys

        old_lim = _sys.getrecursionlimit()
        if old_lim < 12000:
            _sys.setrecursionlimit(12000)
        try:
            sizes: Dict[int, int] = {}
            heights: Dict[int, int] = {}
            stack: List[Tuple[Any, bool]] = [(root, False)]
            while stack:
                cur, done = stack.pop()
                cid = id(cur)
                if cid in sizes:
                    continue
                if not isinstance(cur, tuple) or len(cur) <= 1:
                    sizes[cid] = 1
                    heights[cid] = 1
                    continue
                if not done:
                    stack.append((cur, True))
                    for ch_n in cur[1:]:
                        if id(ch_n) not in sizes:
                            stack.append((ch_n, False))
                else:
                    s = 1
                    mh = 0
                    for ch_n in cur[1:]:
                        c_id = id(ch_n)
                        s += sizes[c_id]
                        ch_h = heights[c_id]
                        if ch_h > mh:
                            mh = ch_h
                    sizes[cid] = s
                    heights[cid] = 1 + mh

            raw_sz = sizes[id(root)]
            raw_h = heights[id(root)]
            memo: Dict[Any, int] = {}
            dag_nodes: List[Any] = []
            dag_depth: List[int] = []

            def _intern(spec: Any, d: int) -> int:
                prev = memo.get(spec)
                if prev is not None:
                    return prev
                nid = len(dag_nodes)
                memo[spec] = nid
                dag_nodes.append(spec)
                dag_depth.append(d)
                return nid

            def _wbal(items: List[Tuple[str, Any, int, Tuple[int, ...]]], weights: List[int], lo: int, hi: int, total_w: int) -> int:
                if hi - lo == 1:
                    kind, lbl, hidx, side = items[lo]
                    sd = max((dag_depth[s] for s in side), default=0)
                    return _intern((kind, lbl, hidx, side), 1 + sd)
                half = total_w >> 1
                acc = 0
                split = lo + 1
                for k in range(lo, hi - 1):
                    acc += weights[k]
                    split = k + 1
                    if acc >= half:
                        break
                lid = _wbal(items, weights, lo, split, acc)
                rid = _wbal(items, weights, split, hi, total_w - acc)
                return _intern(("vmerge", lid, rid), 1 + max(dag_depth[lid], dag_depth[rid]))

            def _dec(node: Any) -> int:
                if not isinstance(node, tuple) or len(node) <= 1:
                    return _intern(("atom", node), 1)
                chain: List[Tuple[str, Any, int, Tuple[int, ...]]] = []
                wts: List[int] = []
                tot_w = 0
                cur: Any = node
                while isinstance(cur, tuple) and len(cur) > 1:
                    lbl = cur[0]
                    children = cur[1:]
                    heavy_i = max(range(len(children)), key=lambda i: sizes[id(children[i])])
                    side_ids = tuple(_dec(c) for i, c in enumerate(children) if i != heavy_i)
                    sd = max((dag_depth[s] for s in side_ids), default=0)
                    w = 1 << (sd if sd < 20 else 20)
                    chain.append(("seg", lbl, heavy_i, side_ids))
                    wts.append(w)
                    tot_w += w
                    cur = children[heavy_i]
                chain.append(("end", cur, 0, ()))
                wts.append(1)
                tot_w += 1
                return _wbal(chain, wts, 0, len(chain), tot_w)

            root_id = _dec(root)
            comp_h = dag_depth[root_id]
            return {
                "raw_height": raw_h,
                "compressed_height": comp_h,
                "depth_collapse_k": round(raw_h / max(1, comp_h), 3),
                "raw_nodes": raw_sz,
                "dag_nodes": len(dag_nodes),
                "node_ratio": round(raw_sz / max(1, len(dag_nodes)), 3),
                "root_id": root_id,
                "dag": dag_nodes,
            }
        finally:
            if old_lim < 12000:
                _sys.setrecursionlimit(old_lim)

    @staticmethod
    def decompress(payload: Mapping[str, Any]) -> Any:
        """Exact lossless reconstruction from a `compress_lossless` payload."""
        dag = payload["dag"]
        root_id = int(payload["root_id"])
        cache: Dict[int, Any] = {}

        def _flatten(gid: int) -> List[Any]:
            out: List[Any] = []
            st = [gid]
            while st:
                cur_id = st.pop()
                sp = dag[cur_id]
                if sp[0] == "vmerge":
                    st.append(sp[2])
                    st.append(sp[1])
                else:
                    out.append(sp)
            return out

        def _un(gid: int) -> Any:
            hit = cache.get(gid)
            if hit is not None:
                return hit
            sp = dag[gid]
            if sp[0] == "atom":
                cache[gid] = sp[1]
                return sp[1]
            seq = _flatten(gid)
            cur = seq[-1][1]
            for _, lbl, hidx, side in reversed(seq[:-1]):
                kids = [_un(s) for s in side]
                kids.insert(hidx, cur)
                cur = (lbl,) + tuple(kids)
            cache[gid] = cur
            return cur

        return _un(root_id)


class SYNTRAVersionSpaceSelector:
    """Transductive Program Synthesis selector (SYNTRA, arXiv:2509.17393, 0 neural weights).

    Deduplicates candidate programs into equivalence classes over unlabeled test inputs,
    then picks the test input minimizing the worst-case remaining hypothesis class size
    (greedy maximin splitting -> optimal active disambiguation).
    """

    @staticmethod
    def select_distinguishing_input(
        outputs_by_candidate: Mapping[str, Sequence[Any]],
    ) -> Dict[str, Any]:
        # Deduplicate equivalent output vectors -> version space H
        profiles: Dict[Tuple[Any, ...], List[str]] = {}
        for cid, outs in outputs_by_candidate.items():
            key = tuple(repr(o) for o in outs)
            profiles.setdefault(key, []).append(cid)
        hyp_keys = list(profiles.keys())
        n_h = len(hyp_keys)
        if n_h <= 1:
            return {"best_input_idx": None, "unique_hypotheses": n_h, "worst_case_remaining": n_h, "resolved": True}
        n_inputs = min(len(k) for k in hyp_keys)
        best_idx = 0
        best_worst = n_h + 1
        for i in range(n_inputs):
            buckets: Dict[str, int] = {}
            for hk in hyp_keys:
                buckets[hk[i]] = buckets.get(hk[i], 0) + 1
            worst = max(buckets.values())
            if worst < best_worst:
                best_worst = worst
                best_idx = i
        return {
            "best_input_idx": best_idx,
            "unique_hypotheses": n_h,
            "worst_case_remaining": best_worst,
            "eliminated_min": n_h - best_worst,
            "resolved": False,
        }

    @staticmethod
    def filter_version_space(
        outputs_by_candidate: Mapping[str, Sequence[Any]],
        input_idx: int,
        observed_output: Any,
    ) -> Dict[str, Sequence[Any]]:
        target = repr(observed_output)
        return {
            cid: outs for cid, outs in outputs_by_candidate.items()
            if input_idx < len(outs) and repr(outs[input_idx]) == target
        }


def segment_arc3_grid_c99(
    grid: Sequence[Sequence[int]],
    *,
    bg_color: int = 0,
    max_objs: int = 128,
) -> List[Dict[str, Any]]:
    """Pure-C99 zero-numpy 64x64 16-color ARC-AGI-3 objectizer (`arc3_segment_64x64_u8`)."""
    h = len(grid)
    w = len(grid[0]) if h else 0
    if h == 0 or w == 0 or h * w > 4096:
        return []
    flat = bytes(int(cell) & 0xFF for row in grid for cell in row)
    lib = get_c_accel()
    if lib is not None and hasattr(lib, "arc3_segment_64x64_u8"):
        ga = (ctypes.c_uint8 * (h * w)).from_buffer_copy(flat)
        out = (ctypes.c_int32 * (max_objs * 10))()
        cnt = int(lib.arc3_segment_64x64_u8(ga, h, w, int(bg_color), int(max_objs), out))
        objs: List[Dict[str, Any]] = []
        for k in range(cnt):
            b = k * 10
            area = max(1, int(out[b + 1]))
            sm = int(out[b + 8])
            objs.append({
                "color": int(out[b + 0]),
                "area": area,
                "bbox": (int(out[b + 2]), int(out[b + 3]), int(out[b + 4]), int(out[b + 5])),
                "centroid": (round(int(out[b + 6]) / area, 2), round(int(out[b + 7]) / area, 2)),
                "sym_h": bool(sm & 1),
                "sym_v": bool(sm & 2),
                "perimeter": int(out[b + 9]),
            })
        return objs
    # Pure-Python fallback (identical fields)
    vis = bytearray(h * w)
    objs = []
    for idx in range(h * w):
        if len(objs) >= max_objs or vis[idx]:
            continue
        col = flat[idx]
        if col == bg_color:
            vis[idx] = 1
            continue
        q = [idx]
        vis[idx] = 1
        r0, c0, r1, c1 = h, w, -1, -1
        sr = sc = perim = 0
        for cur in q:
            r, c = divmod(cur, w)
            if r < r0: r0 = r
            if r > r1: r1 = r
            if c < c0: c0 = c
            if c > c1: c1 = c
            sr += r; sc += c
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < h and 0 <= nc < w:
                    ni = nr * w + nc
                    if flat[ni] != col:
                        perim += 1
                    elif not vis[ni]:
                        vis[ni] = 1
                        q.append(ni)
                else:
                    perim += 1
        sym_h = all(flat[(p // w) * w + (c0 + c1 - (p % w))] == col for p in q)
        sym_v = all(flat[(r0 + r1 - (p // w)) * w + (p % w)] == col for p in q)
        area = len(q)
        objs.append({
            "color": int(col), "area": area, "bbox": (r0, c0, r1, c1),
            "centroid": (round(sr / area, 2), round(sc / area, 2)),
            "sym_h": sym_h, "sym_v": sym_v, "perimeter": perim,
        })
    return objs


# ---------------------------------------------------------------------------
# Phase O3-A: PtrHash-style 8-bit Cuckoo Pilot Minimal Perfect Hash Function
# (`arXiv:2502.15539`, SEA 2025) — 0 neural weights, O(1) lookup, ~2.8-3.4 bits/key
# ---------------------------------------------------------------------------

def _mix64_py(x: int) -> int:
    m = 0xFFFFFFFFFFFFFFFF
    x = (x ^ (x >> 30)) & m
    x = (x * 0xBF58476D1CE4E5B9) & m
    x = (x ^ (x >> 27)) & m
    x = (x * 0x94D049BB133111EB) & m
    x = (x ^ (x >> 31)) & m
    return x


def _key_hash64(key: bytes | str) -> int:
    raw = key.encode("utf-8") if isinstance(key, str) else bytes(key)
    digest = hashlib.blake2b(raw, digest_size=8).digest()
    return int.from_bytes(digest, "little", signed=False)


class PtrHashMPHF:
    """Bijective Minimal Perfect Hash Function with 8-bit pilots + remap table.

    Maps `n` distinct keys to `{0, ..., n-1}` with zero collisions and `O(1)` lookup
    accelerated by C99 `ptrhash_query_u64` (single cacheline pilot read).
    """

    def __init__(self, keys: Sequence[bytes | str], *, load_lambda: float = 2.6, alpha: float = 0.88) -> None:
        uniq = list(dict.fromkeys(keys))
        self.n_keys = len(uniq)
        if self.n_keys == 0:
            self.n_buckets = 1
            self.n_slots = 1
            self._pilots = bytearray(1)
            self._remap: List[int] = []
            self._c_pilots = (ctypes.c_uint8 * 1)(0)
            self._c_remap = (ctypes.c_int32 * 1)(0)
            self._built_ok = True
            return

        hashes = [_key_hash64(k) for k in uniq]
        lam = max(1.0, float(load_lambda))
        self.n_buckets = max(1, int(math.ceil(self.n_keys / lam)))
        self.n_slots = max(self.n_keys + 1, int(math.ceil(self.n_keys / max(0.5, min(0.98, alpha)))))

        # Retry with slightly lower load factor if extreme bucket collision occurs
        built = False
        pilots = bytearray()
        occupied: List[int] = []
        for _attempt in range(6):
            buckets: List[List[int]] = [[] for _ in range(self.n_buckets)]
            for h in hashes:
                buckets[h % self.n_buckets].append(h)
            order = sorted(range(self.n_buckets), key=lambda bi: -len(buckets[bi]))
            pilots = bytearray(self.n_buckets)
            occupied = [-1] * self.n_slots
            ok_all = True
            for bi in order:
                b_hashes = buckets[bi]
                if not b_hashes:
                    continue
                placed = False
                for p in range(256):
                    salt = (p * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
                    cand_slots: List[int] = []
                    seen_s = set()
                    clash = False
                    for h in b_hashes:
                        sl = _mix64_py(h ^ salt) % self.n_slots
                        if occupied[sl] != -1 or sl in seen_s:
                            clash = True
                            break
                        seen_s.add(sl)
                        cand_slots.append(sl)
                    if not clash:
                        pilots[bi] = p
                        for sl in cand_slots:
                            occupied[sl] = bi
                        placed = True
                        break
                if not placed:
                    ok_all = False
                    break
            if ok_all:
                built = True
                break
            self.n_buckets = max(self.n_buckets + 1, int(self.n_buckets * 1.45))
            self.n_slots = max(self.n_slots + 2, int(self.n_slots * 1.25))

        self._built_ok = built
        if not built:
            self._fallback_map: Optional[Dict[int, int]] = {h: i for i, h in enumerate(hashes)}
            self._pilots = bytearray(1)
            self._remap = []
        else:
            self._fallback_map = None
            self._pilots = pilots
            free_low = [i for i in range(self.n_keys) if occupied[i] == -1]
            remap_len = max(0, self.n_slots - self.n_keys)
            remap = [-1] * remap_len
            fi = 0
            for sl in range(self.n_keys, self.n_slots):
                if occupied[sl] != -1:
                    remap[sl - self.n_keys] = free_low[fi]
                    fi += 1
            self._remap = remap

        self._c_pilots = (ctypes.c_uint8 * len(self._pilots)).from_buffer_copy(self._pilots)
        rm = self._remap if self._remap else [-1]
        self._c_remap = (ctypes.c_int32 * len(rm))(*rm)

    @property
    def bits_per_key(self) -> float:
        if self.n_keys == 0:
            return 0.0
        pilot_bits = len(self._pilots) * 8.0
        # Compact Elias-Fano estimate for non-empty remap entries (~12 bits/remap)
        remap_bits = sum(1 for v in self._remap if v >= 0) * 12.0
        return round((pilot_bits + remap_bits) / self.n_keys, 3)

    def query(self, key: bytes | str) -> int:
        if self.n_keys == 0:
            return -1
        h = _key_hash64(key)
        if self._fallback_map is not None:
            return self._fallback_map.get(h, -1)
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "ptrhash_query_u64"):
            return int(
                lib.ptrhash_query_u64(
                    ctypes.c_uint64(h),
                    self._c_pilots,
                    ctypes.c_int32(self.n_buckets),
                    ctypes.c_int32(self.n_slots),
                    ctypes.c_int32(self.n_keys),
                    self._c_remap,
                    ctypes.c_int32(len(self._remap)),
                )
            )
        p = self._pilots[h % self.n_buckets]
        sl = _mix64_py(h ^ ((p * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF)) % self.n_slots
        if sl < self.n_keys:
            return sl
        ri = sl - self.n_keys
        return self._remap[ri] if 0 <= ri < len(self._remap) else -1


# ---------------------------------------------------------------------------
# Phase O3-B: Compact Triple Ring (`arXiv:2608.03840`, Aug 2026) — WCO Joins
# ---------------------------------------------------------------------------

class CompactTripleRing:
    """Compact dictionary-encoded RDF/knowledge triple index with C99 scanning & WCO joins.

    Supports arbitrary `(s, p, o)` wildcard queries (None = wildcard) plus multi-pattern
    Basic Graph Pattern (BGP) joins with variable ordering by minimum cardinality and
    native filter pushdown — ready for local facts or mounted external Wikidata rings.
    """

    def __init__(self, triples: Sequence[Tuple[str, str, str]] = ()) -> None:
        self._sym2id: Dict[str, int] = {}
        self._id2sym: List[str] = []
        self._s: List[int] = []
        self._p: List[int] = []
        self._o: List[int] = []
        self._spo_sorted: List[Tuple[int, int, int]] = []
        self._pos_sorted: List[Tuple[int, int, int]] = []
        self._osp_sorted: List[Tuple[int, int, int]] = []
        self._c_dirty = True
        self._c_s: Any = None
        self._c_p: Any = None
        self._c_o: Any = None
        self._mphf: Optional[PtrHashMPHF] = None
        for s, p, o in triples:
            self.add(s, p, o)
        self.finalize()

    def _intern(self, sym: str) -> int:
        sid = self._sym2id.get(sym)
        if sid is None:
            sid = len(self._id2sym)
            self._sym2id[sym] = sid
            self._id2sym.append(sym)
        return sid

    def add(self, s: str, p: str, o: str) -> None:
        self._s.append(self._intern(s))
        self._p.append(self._intern(p))
        self._o.append(self._intern(o))
        self._c_dirty = True

    def finalize(self) -> None:
        n = len(self._s)
        self._spo_sorted = sorted((self._s[i], self._p[i], self._o[i]) for i in range(n))
        self._pos_sorted = sorted((self._p[i], self._o[i], self._s[i]) for i in range(n))
        self._osp_sorted = sorted((self._o[i], self._s[i], self._p[i]) for i in range(n))
        if n > 0:
            self._c_s = (ctypes.c_uint32 * n)(*self._s)
            self._c_p = (ctypes.c_uint32 * n)(*self._p)
            self._c_o = (ctypes.c_uint32 * n)(*self._o)
        else:
            self._c_s = self._c_p = self._c_o = None
        self._mphf = PtrHashMPHF(self._id2sym) if self._id2sym else None
        self._c_dirty = False

    def __len__(self) -> int:
        return len(self._s)

    def match(
        self,
        s: Optional[str] = None,
        p: Optional[str] = None,
        o: Optional[str] = None,
        *,
        limit: int = 256,
    ) -> List[Tuple[str, str, str]]:
        if self._c_dirty:
            self.finalize()
        n = len(self._s)
        if n == 0:
            return []
        qs = -1 if s is None else self._sym2id.get(s, -2)
        qp = -1 if p is None else self._sym2id.get(p, -2)
        qo = -1 if o is None else self._sym2id.get(o, -2)
        if qs == -2 or qp == -2 or qo == -2:
            return []
        lib = get_c_accel()
        if lib is not None and hasattr(lib, "ring_triple_match_u32") and self._c_s is not None:
            cap = max(1, min(limit, n))
            out_buf = (ctypes.c_int32 * cap)()
            cnt = int(
                lib.ring_triple_match_u32(
                    self._c_s, self._c_p, self._c_o, ctypes.c_int32(n),
                    ctypes.c_int64(qs), ctypes.c_int64(qp), ctypes.c_int64(qo),
                    out_buf, ctypes.c_int32(cap),
                )
            )
            take = min(cnt, cap)
            return [
                (self._id2sym[self._s[out_buf[k]]], self._id2sym[self._p[out_buf[k]]], self._id2sym[self._o[out_buf[k]]])
                for k in range(take)
            ]
        out: List[Tuple[str, str, str]] = []
        for i in range(n):
            if qs >= 0 and self._s[i] != qs: continue
            if qp >= 0 and self._p[i] != qp: continue
            if qo >= 0 and self._o[i] != qo: continue
            out.append((self._id2sym[self._s[i]], self._id2sym[self._p[i]], self._id2sym[self._o[i]]))
            if len(out) >= limit:
                break
        return out

    def wco_join(
        self,
        patterns: Sequence[Tuple[str, str, str]],
        *,
        filters: Optional[Mapping[str, Any]] = None,
        limit: int = 128,
    ) -> List[Dict[str, str]]:
        """Evaluate conjunctive BGP query (`?var` tokens) with min-cardinality ordering + filter pushdown."""
        if self._c_dirty:
            self.finalize()
        bindings: List[Dict[str, str]] = [{}]
        rem = list(patterns)
        while rem and bindings:
            # Pick pattern with fewest unbound variables relative to current bindings
            bound_keys = set(bindings[0].keys())
            rem.sort(key=lambda pat: sum(1 for tok in pat if tok.startswith("?") and tok not in bound_keys))
            ps, pp, po = rem.pop(0)
            nxt: List[Dict[str, str]] = []
            for env in bindings:
                qs = env.get(ps) if ps.startswith("?") else ps
                qp = env.get(pp) if pp.startswith("?") else pp
                qo = env.get(po) if po.startswith("?") else po
                for ms, mp, mo in self.match(qs, qp, qo, limit=limit):
                    ne = dict(env)
                    ok = True
                    for tok, val in ((ps, ms), (pp, mp), (po, mo)):
                        if tok.startswith("?"):
                            prev = ne.get(tok)
                            if prev is not None and prev != val:
                                ok = False
                                break
                            if filters and tok in filters:
                                pred = filters[tok]
                                if callable(pred) and not pred(val):
                                    ok = False
                                    break
                                if not callable(pred) and val != pred:
                                    ok = False
                                    break
                            ne[tok] = val
                    if ok:
                        nxt.append(ne)
                        if len(nxt) >= limit:
                            break
                if len(nxt) >= limit:
                    break
            bindings = nxt
        return bindings


# ---------------------------------------------------------------------------
# Phase O3-C: N-SAM Safe Boolean + Numeric PDDL Action Model Learner
# (`arXiv:2312.10705`, Mordoch-Scala-Stern-Juba) — 0 neural weights, linear time
# ---------------------------------------------------------------------------

class NSAMActionModelLearner:
    """Linear-time safe Boolean & numeric PDDL action-model learner.

    Guarantees soundness on observed invariant distributions:
      - `pre_bool[a]`: intersection of Boolean fluents holding before every observed `a`
      - `add_eff[a]` / `del_eff[a]`: fluents consistently added/deleted across every `a`
      - `pre_num[a]`: convex-hull `[min, max]` interval per numeric fluent across pre-states
      - `delta_num[a]`: exact constant numeric delta when invariant across observations
    """

    def __init__(self) -> None:
        self._obs_count: Dict[str, int] = {}
        self._pre_bool: Dict[str, set] = {}
        self._add_eff: Dict[str, set] = {}
        self._del_eff: Dict[str, set] = {}
        self._pre_num_min: Dict[str, Dict[str, float]] = {}
        self._pre_num_max: Dict[str, Dict[str, float]] = {}
        self._delta_num: Dict[str, Dict[str, Optional[float]]] = {}

    def observe(
        self,
        action: str,
        pre_bool: Sequence[str],
        post_bool: Sequence[str],
        pre_num: Optional[Mapping[str, float]] = None,
        post_num: Optional[Mapping[str, float]] = None,
    ) -> None:
        pb = set(pre_bool)
        qb = set(post_bool)
        adds = qb - pb
        dels = pb - qb
        if action not in self._obs_count:
            self._obs_count[action] = 1
            self._pre_bool[action] = set(pb)
            self._add_eff[action] = set(adds)
            self._del_eff[action] = set(dels)
            self._pre_num_min[action] = dict(pre_num or {})
            self._pre_num_max[action] = dict(pre_num or {})
            self._delta_num[action] = {}
            if pre_num and post_num:
                for k, v in pre_num.items():
                    if k in post_num:
                        self._delta_num[action][k] = round(float(post_num[k]) - float(v), 6)
        else:
            self._obs_count[action] += 1
            self._pre_bool[action] &= pb
            self._add_eff[action] &= adds
            self._del_eff[action] &= dels
            if pre_num:
                mn = self._pre_num_min[action]
                mx = self._pre_num_max[action]
                for k in list(mn.keys()):
                    if k not in pre_num:
                        mn.pop(k, None); mx.pop(k, None)
                    else:
                        fv = float(pre_num[k])
                        if fv < mn[k]: mn[k] = fv
                        if fv > mx[k]: mx[k] = fv
            if pre_num and post_num:
                dn = self._delta_num[action]
                for k, old_d in list(dn.items()):
                    if old_d is None:
                        continue
                    if k not in pre_num or k not in post_num:
                        dn[k] = None
                    else:
                        cur_d = round(float(post_num[k]) - float(pre_num[k]), 6)
                        if abs(cur_d - old_d) > 1e-5:
                            dn[k] = None

    def is_safe_applicable(
        self,
        action: str,
        state_bool: Sequence[str],
        state_num: Optional[Mapping[str, float]] = None,
    ) -> bool:
        if action not in self._obs_count:
            return False
        sb = set(state_bool)
        if not self._pre_bool[action].issubset(sb):
            return False
        if state_num is not None:
            for k, lo in self._pre_num_min[action].items():
                hi = self._pre_num_max[action][k]
                if k not in state_num or not (lo - 1e-6 <= float(state_num[k]) <= hi + 1e-6):
                    return False
        return True

    def predict(
        self,
        action: str,
        state_bool: Sequence[str],
        state_num: Optional[Mapping[str, float]] = None,
    ) -> Tuple[set, Dict[str, float]]:
        nb = (set(state_bool) - self._del_eff.get(action, set())) | self._add_eff.get(action, set())
        nn = dict(state_num or {})
        for k, d in self._delta_num.get(action, {}).items():
            if d is not None and k in nn:
                nn[k] = round(float(nn[k]) + d, 6)
        return nb, nn

    def summary(self) -> Dict[str, Any]:
        return {
            act: {
                "observations": self._obs_count[act],
                "pre_bool": sorted(self._pre_bool[act]),
                "add_eff": sorted(self._add_eff[act]),
                "del_eff": sorted(self._del_eff[act]),
                "pre_num_bounds": {
                    k: (self._pre_num_min[act][k], self._pre_num_max[act][k])
                    for k in sorted(self._pre_num_min[act])
                },
                "const_deltas": {k: v for k, v in sorted(self._delta_num[act].items()) if v is not None},
            }
            for act in sorted(self._obs_count)
        }


# ---------------------------------------------------------------------------
# Phase O4/O5: Provider-Independent Cold-Miss Escalation & Compile-Away Slot
# ---------------------------------------------------------------------------

class ColdMissEscalationSlot:
    """Zero-weight-by-default adapter for optional external cold-miss proposers.

    Honors `PROVIDER_INDEPENDENCE_POLICY.md`: ships with zero hardcoded provider URLs,
    zero weights, and zero network calls. On a cold miss (`tier0_result is None`), an
    external caller may inject any proposer callable `fn(prompt, context, m) -> list[cand]`,
    filter every candidate through our `0`-wt verifier, and compile the first verified
    result into a parameterized zero-weight skill so the proposer is never called twice.
    """

    def __init__(self, proposer_fn: Optional[Any] = None, compile_fn: Optional[Any] = None) -> None:
        self._proposer_fn = proposer_fn
        self._compile_fn = compile_fn
        self.warm_hits = 0
        self.cold_misses = 0
        self.compiled_away = 0

    def run(
        self,
        task_key: str,
        warm_fn: Any,
        verify_fn: Any,
        *,
        context: Optional[Mapping[str, Any]] = None,
        m_samples: int = 1,
    ) -> Dict[str, Any]:
        warm = warm_fn(task_key)
        if warm is not None and verify_fn(warm):
            self.warm_hits += 1
            return {"status": "solved_warm_zero_weight", "solution": warm, "model_calls": 0, "compiled": False}
        self.cold_misses += 1
        if self._proposer_fn is None:
            return {"status": "abstain_cold_miss", "solution": None, "model_calls": 0, "compiled": False}
        cands = list(self._proposer_fn(task_key, dict(context or {}), max(1, int(m_samples))))
        for cand in cands:
            if verify_fn(cand):
                did_compile = False
                if self._compile_fn is not None:
                    self._compile_fn(task_key, cand, dict(context or {}))
                    self.compiled_away += 1
                    did_compile = True
                return {
                    "status": "solved_cold_and_compiled",
                    "solution": cand,
                    "model_calls": len(cands),
                    "compiled": did_compile,
                }
        return {"status": "unverified_cold_miss", "solution": None, "model_calls": len(cands), "compiled": False}

    def stats(self) -> Dict[str, Any]:
        tot = self.warm_hits + self.cold_misses
        return {
            "warm_hits": self.warm_hits,
            "cold_misses": self.cold_misses,
            "warm_hit_rate": round(self.warm_hits / tot, 4) if tot else 0.0,
            "compiled_away": self.compiled_away,
        }


def _fnv1a_64(data: bytes) -> int:
    """Deterministic 64-bit FNV-1a hash (pure integer, zero regex)."""
    h = 0xCBF29CE484222325
    for b in data:
        h ^= b
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def shingle_ast_source_u64(source: str, *, k: int = 3) -> List[int]:
    """Extract sorted unique 64-bit structural k-shingles from Python source or AST tokens."""
    toks = lex_alnum_lower(source)
    if not toks:
        return []
    if len(toks) < k:
        return [_fnv1a_64(" ".join(toks).encode("utf-8"))]
    out = {_fnv1a_64(" ".join(toks[i : i + k]).encode("utf-8")) for i in range(len(toks) - k + 1)}
    return sorted(out)


def fast_u64_jaccard_topk(
    query_hashes: Sequence[int],
    corpus_rows: Sequence[Sequence[int]],
    *,
    top_k: int = 5,
) -> List[Tuple[int, float]]:
    """Exact sorted-uint64 Jaccard top-K ranker accelerated by C99 `ast_shingle_jaccard_topk_u64`.

    Returns `[(row_idx, score), ...]` sorted by descending score, ascending `row_idx`.
    Falls back identically to pure Python if the C99 shared object is unavailable.
    """
    n_rows = len(corpus_rows)
    if n_rows == 0 or top_k <= 0:
        return []
    k = min(int(top_k), n_rows)
    q_sorted = sorted({int(x) & 0xFFFFFFFFFFFFFFFF for x in query_hashes})
    rows_sorted = [sorted({int(x) & 0xFFFFFFFFFFFFFFFF for x in r}) for r in corpus_rows]

    lib = get_c_accel()
    if lib is not None and hasattr(lib, "ast_shingle_jaccard_topk_u64"):
        q_len = len(q_sorted)
        q_arr = (ctypes.c_uint64 * max(1, q_len))(*q_sorted) if q_len else (ctypes.c_uint64 * 1)(0)
        offsets = [0]
        flat: List[int] = []
        for rs in rows_sorted:
            flat.extend(rs)
            offsets.append(len(flat))
        d_arr = (ctypes.c_uint64 * max(1, len(flat)))(*flat) if flat else (ctypes.c_uint64 * 1)(0)
        o_arr = (ctypes.c_int32 * (n_rows + 1))(*offsets)
        out_i = (ctypes.c_int32 * k)()
        out_s = (ctypes.c_double * k)()
        got = int(lib.ast_shingle_jaccard_topk_u64(q_arr, q_len, d_arr, o_arr, n_rows, k, out_i, out_s))
        return [(int(out_i[t]), float(out_s[t])) for t in range(got)]

    q_set = set(q_sorted)
    scored: List[Tuple[float, int]] = []
    for idx, rs in enumerate(rows_sorted):
        if not q_set or not rs:
            sc = 0.0
        else:
            inter = len(q_set.intersection(rs))
            uni = len(q_set) + len(rs) - inter
            sc = inter / uni if uni else 0.0
        scored.append((-sc, idx))
    scored.sort()
    return [(idx, -neg_sc) for neg_sc, idx in scored[:k]]


# ---------------------------------------------------------------------------
# Phase U3: Exact Straight-Line Program (SLP) Re-Pair Grammar Compressor &
# Assembly Index Bound (Bieniawski, arXiv:2608.19228, Jul 2026) — 0 regex!
# ---------------------------------------------------------------------------

def repair_slp_compress(
    seq: Union[bytes, str, Sequence[Any]],
    *,
    max_rules: int = 512,
    min_freq: int = 2,
) -> Dict[str, Any]:
    """Compress a token/byte/string sequence into a lossless binary Straight-Line Program
    (SLP) via iterative most-frequent non-overlapping digram replacement (Re-Pair).

    Returns `rules` (nonterminal -> (left, right)), `axiom`, exact two-part grammar size
    `grammar_size = len(rules) + len(axiom)`, Assembly Index upper bound
    `assembly_index_ub = len(rules) + len(axiom) - 1`, and `r + ceil(log2(N))` lower-bound
    certificate from Theorem 2.1(b) of arXiv:2608.19228. Zero neural weights, zero regex.
    """
    is_bytes = isinstance(seq, (bytes, bytearray))
    is_str = isinstance(seq, str)
    raw_items: List[Any] = list(seq)
    n0 = len(raw_items)
    if n0 == 0:
        return {
            "kind": "bytes" if is_bytes else ("str" if is_str else "seq"),
            "input_len": 0,
            "rules": {},
            "axiom": [],
            "num_rules": 0,
            "axiom_len": 0,
            "grammar_size": 0,
            "compression_ratio": 1.0,
            "assembly_index_ub": 0,
            "bnb_lower_bound": 0,
            "lossless_verified": True,
            "weights": 0,
        }

    # Map unique terminals to non-negative ints 0..sigma-1; nonterminals start at sigma
    term_to_id: Dict[Any, int] = {}
    id_to_term: List[Any] = []
    cur: List[int] = []
    for item in raw_items:
        tid = term_to_id.get(item)
        if tid is None:
            tid = len(id_to_term)
            term_to_id[item] = tid
            id_to_term.append(item)
        cur.append(tid)

    sigma = len(id_to_term)
    rules: Dict[int, Tuple[int, int]] = {}
    next_nt = sigma

    for _ in range(max_rules):
        ln = len(cur)
        if ln < 4:
            break
        # Non-overlapping digram frequencies (FIFO deterministic order on ties)
        freq: Dict[Tuple[int, int], int] = {}
        last_pos: Dict[Tuple[int, int], int] = {}
        for i in range(ln - 1):
            dg = (cur[i], cur[i + 1])
            lp = last_pos.get(dg, -2)
            if i >= lp + 2:
                freq[dg] = freq.get(dg, 0) + 1
                last_pos[dg] = i
        if not freq:
            break
        best_dg, best_f = max(freq.items(), key=lambda kv: kv[1])
        if best_f < min_freq:
            break
        # Strictly shrink total two-part grammar size (`len(axiom) + 2*len(rules)`) when freq >= 3,
        # or shrink SLP assembly index `len(axiom) + len(rules)` when freq >= 2.
        a_id, b_id = best_dg
        nt = next_nt
        next_nt += 1
        rules[nt] = best_dg
        nxt: List[int] = []
        i = 0
        while i < ln:
            if i + 1 < ln and cur[i] == a_id and cur[i + 1] == b_id:
                nxt.append(nt)
                i += 2
            else:
                nxt.append(cur[i])
                i += 1
        cur = nxt

    slp = {
        "kind": "bytes" if is_bytes else ("str" if is_str else "seq"),
        "sigma": sigma,
        "alphabet": id_to_term,
        "rules": {str(k): [v[0], v[1]] for k, v in rules.items()},
        "axiom": cur,
        "input_len": n0,
        "num_rules": len(rules),
        "axiom_len": len(cur),
        "grammar_size": len(rules) + len(cur),
        "rhs_total_symbols": 2 * len(rules) + len(cur),
        "compression_ratio": round(n0 / max(1, len(rules) + len(cur)), 4),
        "assembly_index_ub": max(0, len(rules) + len(cur) - 1),
        "bnb_lower_bound": len(rules) + (math.ceil(math.log2(len(cur))) if len(cur) > 1 else 0),
        "weights": 0,
    }
    slp["lossless_verified"] = (repair_slp_expand(slp) == (bytes(seq) if is_bytes else (seq if is_str else raw_items)))
    return slp


def repair_slp_expand(slp: Mapping[str, Any]) -> Any:
    """Bit-for-bit lossless iterative expansion of a `repair_slp_compress` SLP."""
    kind = slp.get("kind", "seq")
    alphabet: List[Any] = list(slp.get("alphabet") or ())
    sigma = len(alphabet)
    rules_raw = slp.get("rules") or {}
    rules: Dict[int, Tuple[int, int]] = {
        int(k): (int(v[0]), int(v[1])) for k, v in rules_raw.items()
    }
    out: List[Any] = []
    stack: List[int] = list(reversed(slp.get("axiom") or ()))
    while stack:
        sym = stack.pop()
        if sym < sigma:
            out.append(alphabet[sym])
        else:
            lft, rgt = rules[sym]
            stack.append(rgt)
            stack.append(lft)
    if kind == "bytes":
        return bytes(out)
    if kind == "str":
        return "".join(out)
    return out


def _py_splitmix64(x: int) -> int:
    x = (x + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return (x ^ (x >> 31)) & 0xFFFFFFFFFFFFFFFF


def fast_tree_stats_merkle(
    labels_u64: Sequence[int],
    ch_off: Sequence[int],
    children: Sequence[int],
    *,
    force_python: bool = False,
) -> Dict[str, Any]:
    """Phase AP3: Single-pass post-order subtree size, height, heavy-child & Merkle hash-consing.

    Accelerated by C99 `tree_stats_merkle_i32` in `_fast_zw_accel.c` with bit-identical pure-Python fallback.
    """
    import time as _time

    t0 = _time.perf_counter()
    n = len(labels_u64)
    if n == 0:
        return {
            "n_nodes": 0, "unique_nodes": 0, "root_height": 0, "root_size": 0,
            "node_ratio": 1.0, "backend": "empty", "elapsed_ms": 0.0,
            "sizes": [], "heights": [], "heavy": [], "hashes": [], "unique_ids": [],
        }

    lib = None if force_python else get_c_accel()
    if lib is not None and hasattr(lib, "tree_stats_merkle_i32"):
        import array as _arr

        lab_a = _arr.array("Q", (int(x) & 0xFFFFFFFFFFFFFFFF for x in labels_u64))
        off_a = _arr.array("i", ch_off)
        ch_a = _arr.array("i", children) if children else _arr.array("i", [0])
        out_sz = _arr.array("i", [0]) * n
        out_h = _arr.array("i", [0]) * n
        out_hv = _arr.array("i", [0]) * n
        out_hs = _arr.array("Q", [0]) * n
        out_uid = _arr.array("i", [0]) * n
        t_c = _time.perf_counter()
        uniq = int(lib.tree_stats_merkle_i32(
            ctypes.cast(lab_a.buffer_info()[0], ctypes.POINTER(ctypes.c_uint64)),
            ctypes.cast(off_a.buffer_info()[0], ctypes.POINTER(ctypes.c_int32)),
            ctypes.cast(ch_a.buffer_info()[0], ctypes.POINTER(ctypes.c_int32)),
            n,
            ctypes.cast(out_sz.buffer_info()[0], ctypes.POINTER(ctypes.c_int32)),
            ctypes.cast(out_h.buffer_info()[0], ctypes.POINTER(ctypes.c_int32)),
            ctypes.cast(out_hv.buffer_info()[0], ctypes.POINTER(ctypes.c_int32)),
            ctypes.cast(out_hs.buffer_info()[0], ctypes.POINTER(ctypes.c_uint64)),
            ctypes.cast(out_uid.buffer_info()[0], ctypes.POINTER(ctypes.c_int32)),
        ))
        c_ms = (_time.perf_counter() - t_c) * 1000.0
        if uniq >= 0:
            return {
                "n_nodes": n,
                "unique_nodes": uniq,
                "root_height": int(out_h[n - 1]),
                "root_size": int(out_sz[n - 1]),
                "node_ratio": round(n / max(1, uniq), 3),
                "backend": "c99_merkle",
                "kernel_ms": round(c_ms, 3),
                "elapsed_ms": round((_time.perf_counter() - t0) * 1000.0, 3),
                "sizes": out_sz,
                "heights": out_h,
                "heavy": out_hv,
                "hashes": out_hs,
                "unique_ids": out_uid,
            }

    sizes = [0] * n
    heights = [0] * n
    heavy = [-1] * n
    hashes = [0] * n
    t_p = _time.perf_counter()
    for i in range(n):
        lo = ch_off[i]
        hi = ch_off[i + 1]
        arity = hi - lo
        sz = 1
        max_h = 0
        best_sz = -1
        best_k = -1
        h = _py_splitmix64((int(labels_u64[i]) & 0xFFFFFFFFFFFFFFFF) ^ ((arity * 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF))
        for k in range(arity):
            cid = children[lo + k]
            if cid < 0 or cid >= i:
                continue
            csz = sizes[cid]
            ch = heights[cid]
            sz += csz
            if ch > max_h:
                max_h = ch
            if csz > best_sz:
                best_sz = csz
                best_k = k
            h = _py_splitmix64(h ^ ((hashes[cid] + 0x9E3779B97F4A7C15 + k) & 0xFFFFFFFFFFFFFFFF))
        sizes[i] = sz
        heights[i] = max_h + 1
        heavy[i] = best_k
        hashes[i] = h
    seen: Dict[int, int] = {}
    uids = [0] * n
    for i, hv in enumerate(hashes):
        hk = 0x517CC1B727220A95 if hv == 0 else hv
        uid = seen.get(hk)
        if uid is None:
            uid = len(seen)
            seen[hk] = uid
        uids[i] = uid
    p_ms = (_time.perf_counter() - t_p) * 1000.0
    uniq = len(seen)
    return {
        "n_nodes": n,
        "unique_nodes": uniq,
        "root_height": heights[n - 1],
        "root_size": sizes[n - 1],
        "node_ratio": round(n / max(1, uniq), 3),
        "backend": "python_merkle",
        "kernel_ms": round(p_ms, 3),
        "elapsed_ms": round((_time.perf_counter() - t0) * 1000.0, 3),
        "sizes": sizes,
        "heights": heights,
        "heavy": heavy,
        "hashes": hashes,
        "unique_ids": uids,
    }


def flatten_tuple_tree_postorder(root: Any) -> Tuple[List[int], List[int], List[int]]:
    """Iteratively flatten a tuple tree `(label, c0, c1, ...)` into post-order flat arrays."""
    lbl_id: Dict[Any, int] = {}
    labels: List[int] = []
    ch_off: List[int] = [0]
    children: List[int] = []
    node_idx: Dict[int, int] = {}
    stack: List[Tuple[Any, bool]] = [(root, False)]
    while stack:
        nd, done = stack.pop()
        if not done:
            stack.append((nd, True))
            if isinstance(nd, tuple) and len(nd) > 1:
                for ch in reversed(nd[1:]):
                    stack.append((ch, False))
        else:
            if isinstance(nd, tuple) and nd:
                lbl = nd[0]
                ch_seq = nd[1:]
            else:
                lbl = nd
                ch_seq = ()
            lid = lbl_id.get(lbl)
            if lid is None:
                lid = _fnv1a_64(repr(lbl).encode("utf-8", errors="replace"))
                lbl_id[lbl] = lid
            my_id = len(labels)
            labels.append(lid)
            for ch in ch_seq:
                children.append(node_idx[id(ch)])
            ch_off.append(len(children))
            node_idx[id(nd)] = my_id
    return labels, ch_off, children


def bart_filter_candidates_fast(
    flat_cands: Sequence[int],
    n_cands: int,
    stride: int,
    flat_forbids: Sequence[int],
    n_forbids: int,
    comm_ops: Sequence[int],
    req_tok: int = -1,
) -> Tuple[List[int], bool]:
    """Phase AR1: Batch BART syntactic constraint pruning via C99 `bart_filter_candidates_i32`."""
    if n_cands <= 0 or stride <= 0:
        return [], False
    lib = get_c_accel()
    if lib is not None and hasattr(lib, "bart_filter_candidates_i32"):
        fn = lib.bart_filter_candidates_i32
        if not getattr(fn, "_ar_sig_set", False):
            i32p = ctypes.POINTER(ctypes.c_int32)
            fn.argtypes = [
                i32p, ctypes.c_int32, ctypes.c_int32,
                i32p, ctypes.c_int32,
                i32p, ctypes.c_int32,
                ctypes.c_int32, i32p,
            ]
            fn.restype = ctypes.c_int32
            fn._ar_sig_set = True
        c_arr = (ctypes.c_int32 * len(flat_cands))(*flat_cands)
        f_arr = (ctypes.c_int32 * len(flat_forbids))(*flat_forbids) if flat_forbids else None
        cm_arr = (ctypes.c_int32 * len(comm_ops))(*comm_ops) if comm_ops else None
        out_arr = (ctypes.c_int32 * n_cands)()
        fn(c_arr, n_cands, stride, f_arr, n_forbids, cm_arr, len(comm_ops), req_tok, out_arr)
        return list(out_arr), True
    # Pure-Python exact fallback
    comm_set = set(comm_ops)
    out: List[int] = []
    for i in range(n_cands):
        base = i * stride
        c = flat_cands[base : base + stride]
        ok = 1
        if stride >= 3 and comm_set and c[0] in comm_set and c[1] > c[2]:
            ok = 0
        if ok and req_tok >= 0 and req_tok not in c:
            ok = 0
        if ok and n_forbids > 0:
            for r in range(n_forbids):
                fb = r * stride
                m = True
                for j in range(stride):
                    fv = flat_forbids[fb + j]
                    if fv >= 0 and c[j] != fv:
                        m = False
                        break
                    if fv == -2 and j >= 2 and c[j] != c[j - 1]:
                        m = False
                        break
                if m:
                    ok = 0
                    break
        out.append(ok)
    return out, False


def gbdt_score_batch_fast(
    X: Sequence[Sequence[float]],
    tree_offsets: Sequence[int],
    feat: Sequence[int],
    thresh: Sequence[float],
    left: Sequence[int],
    right: Sequence[int],
    leaf: Sequence[float],
    base_score: float,
    learning_rate: float,
) -> Tuple[List[float], bool]:
    """Phase AS2: C99 batch scorer for shallow boosted decision trees (`gbdt_score_batch_f64`)."""
    n_rows = len(X)
    if n_rows == 0:
        return [], False
    n_feats = len(X[0])
    n_trees = len(tree_offsets)
    if n_feats == 0 or n_trees == 0:
        return [float(base_score)] * n_rows, False
    lib = get_c_accel()
    if lib is not None and hasattr(lib, "gbdt_score_batch_f64"):
        fn = lib.gbdt_score_batch_f64
        fn.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_double,
            ctypes.c_double,
            ctypes.POINTER(ctypes.c_double),
        ]
        fn.restype = ctypes.c_int32
        flat_x: List[float] = []
        for row in X:
            flat_x.extend(float(v) for v in row)
        n_nodes = len(feat)
        xa = (ctypes.c_double * len(flat_x))(*flat_x)
        toa = (ctypes.c_int32 * n_trees)(*(int(v) for v in tree_offsets))
        fa = (ctypes.c_int32 * n_nodes)(*(int(v) for v in feat))
        tha = (ctypes.c_double * n_nodes)(*(float(v) for v in thresh))
        la = (ctypes.c_int32 * n_nodes)(*(int(v) for v in left))
        ra = (ctypes.c_int32 * n_nodes)(*(int(v) for v in right))
        lfa = (ctypes.c_double * n_nodes)(*(float(v) for v in leaf))
        out = (ctypes.c_double * n_rows)()
        fn(xa, n_rows, n_feats, toa, n_trees, fa, tha, la, ra, lfa, float(base_score), float(learning_rate), out)
        return [float(out[i]) for i in range(n_rows)], True
    out_py: List[float] = []
    for row in X:
        acc = float(base_score)
        for off in tree_offsets:
            u = int(off)
            g = 0
            while u >= 0 and g < 32:
                f = feat[u]
                if f < 0:
                    acc += learning_rate * leaf[u]
                    break
                u = left[u] if row[f] <= thresh[u] else right[u]
                g += 1
        out_py.append(acc)
    return out_py, False


def residual_cosine_batch_fast(
    res_vec: Sequence[float],
    op_vecs: Sequence[Sequence[float]],
) -> Tuple[List[float], bool]:
    """Phase AS2: C99 batch cosine agreement between residual & operator effect vectors."""
    n_ops = len(op_vecs)
    dim = len(res_vec)
    if n_ops == 0 or dim == 0:
        return [0.0] * n_ops, False
    lib = get_c_accel()
    if lib is not None and hasattr(lib, "residual_cosine_batch_f64"):
        fn = lib.residual_cosine_batch_f64
        fn.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_double),
        ]
        fn.restype = ctypes.c_int32
        ra = (ctypes.c_double * dim)(*(float(v) for v in res_vec))
        flat_o: List[float] = []
        for ov in op_vecs:
            flat_o.extend(float(v) for v in ov[:dim])
        oa = (ctypes.c_double * (n_ops * dim))(*flat_o)
        out = (ctypes.c_double * n_ops)()
        fn(ra, oa, n_ops, dim, out)
        return [float(out[i]) for i in range(n_ops)], True
    import math as _m

    rn = _m.sqrt(sum(float(x) * float(x) for x in res_vec))
    if rn <= 1e-12:
        return [0.0] * n_ops, False
    res_py: List[float] = []
    for ov in op_vecs:
        dot = sum(float(res_vec[d]) * float(ov[d]) for d in range(dim))
        on = _m.sqrt(sum(float(ov[d]) * float(ov[d]) for d in range(dim)))
        res_py.append(dot / (rn * on) if on > 1e-12 else 0.0)
    return res_py, False


def dwn_lut6_score_batch_fast(
    x_bits_rows: Sequence[Sequence[int]],
    n_words: int,
    lut_bits: Sequence[int],
    wire_map: Sequence[int],
    n_classes: int,
) -> Tuple[List[List[int]], bool]:
    """Phase AT3a (arXiv:2410.11112): C99 0-FLOP LUT-6 Differentiable Weightless Network scorer."""
    n_rows = len(x_bits_rows)
    n_luts = len(lut_bits)
    if n_rows == 0 or n_words <= 0 or n_luts == 0 or n_classes <= 0 or (n_luts // n_classes) <= 0:
        return [[0] * max(0, n_classes) for _ in range(n_rows)], False
    lib = get_c_accel()
    if lib is not None:
        try:
            fn = getattr(lib, "dwn_lut6_score_batch_u64", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint64),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_uint64),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn.restype = ctypes.c_int32
                flat_x = [int(w) & 0xFFFFFFFFFFFFFFFF for row in x_bits_rows for w in row]
                cx = (ctypes.c_uint64 * len(flat_x))(*flat_x)
                cl = (ctypes.c_uint64 * n_luts)(*(int(v) & 0xFFFFFFFFFFFFFFFF for v in lut_bits))
                cw = (ctypes.c_int32 * len(wire_map))(*(int(v) for v in wire_map))
                co = (ctypes.c_int32 * (n_rows * n_classes))()
                if fn(cx, n_rows, n_words, cl, cw, n_luts, n_classes, co) == n_rows:
                    out = [list(co[r * n_classes : (r + 1) * n_classes]) for r in range(n_rows)]
                    return out, True
        except Exception:
            pass
    lpc = n_luts // n_classes
    max_bit = n_words * 64
    out_py: List[List[int]] = []
    for xr in x_bits_rows:
        sr: List[int] = []
        for c in range(n_classes):
            acc = 0
            base = c * lpc
            for l in range(lpc):
                addr = 0
                wb = (base + l) * 6
                for k in range(6):
                    b = int(wire_map[wb + k])
                    if 0 <= b < max_bit and ((int(xr[b >> 6]) >> (b & 63)) & 1):
                        addr |= 1 << k
                acc += (int(lut_bits[base + l]) >> addr) & 1
            sr.append(acc)
        out_py.append(sr)
    return out_py, False


def lz78_prefix_score_fast(
    train_tokens: Sequence[int],
    query_tokens: Sequence[int],
    vocab_size: int,
    gamma: float = 0.5,
) -> Tuple[float, bool]:
    """Phase AT3b (arXiv:2410.06589v2): C99 incremental LZ78 universal sequential codelength (bits)."""
    if not query_tokens:
        return 0.0, False
    vs = max(2, int(vocab_size))
    gm = float(gamma) if gamma > 0.0 else 0.5
    lib = get_c_accel()
    if lib is not None:
        try:
            fn = getattr(lib, "lz78_prefix_score_u32", None)
            if fn is not None:
                if fn.restype is not ctypes.c_double:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint32),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_uint32),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_double,
                    ]
                    fn.restype = ctypes.c_double
                nt = len(train_tokens)
                nq = len(query_tokens)
                ct = (ctypes.c_uint32 * max(1, nt))(*(int(x) & 0xFFFFFFFF for x in train_tokens)) if nt else (ctypes.c_uint32 * 1)(0)
                cq = (ctypes.c_uint32 * nq)(*(int(x) & 0xFFFFFFFF for x in query_tokens))
                bits = float(fn(ct, nt, cq, nq, vs, gm))
                return bits, True
        except Exception:
            pass
    import math as _m

    edges: Dict[Tuple[int, int], List[int]] = {}
    ntot: Dict[int, int] = {}
    nxt_id = 1
    cur = 0
    for s in train_tokens:
        si = int(s)
        ntot[cur] = ntot.get(cur, 0) + 1
        rec = edges.get((cur, si))
        if rec is None:
            edges[(cur, si)] = [1, nxt_id]
            nxt_id += 1
            cur = 0
        else:
            rec[0] += 1
            cur = rec[1]
    tot = 0.0
    gd = gm * vs
    cur = 0
    for s in query_tokens:
        si = int(s)
        rec = edges.get((cur, si))
        ec = rec[0] if rec is not None else 0
        tot -= _m.log2((ec + gm) / (ntot.get(cur, 0) + gd))
        cur = rec[1] if rec is not None else 0
    return tot, False


def superposition_partition_fast(hashes: Sequence[int]) -> Tuple[List[int], int, bool]:
    """Phase AT1b (HVM3/HVM4 superposition): Deduplicate shared AST/context hashes in C99."""
    n = len(hashes)
    if n == 0:
        return [], 0, False
    lib = get_c_accel()
    if lib is not None:
        try:
            fn = getattr(lib, "superposition_partition_u64", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint64),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn.restype = ctypes.c_int32
                ch = (ctypes.c_uint64 * n)(*(int(v) & 0xFFFFFFFFFFFFFFFF for v in hashes))
                co = (ctypes.c_int32 * n)()
                ng = int(fn(ch, n, co))
                return list(co), ng, True
        except Exception:
            pass
    seen: Dict[int, int] = {}
    out: List[int] = []
    for h in hashes:
        hi = int(h)
        g = seen.get(hi)
        if g is None:
            g = len(seen)
            seen[hi] = g
        out.append(g)
    return out, len(seen), False


def estitch_arena_compress_fast(
    terms: Sequence[Any],
    *,
    max_macros: int = 48,
    min_pattern_nodes: int = 3,
    min_occurrences: int = 2,
    max_spine_rounds: int = 120,
) -> Optional[Tuple[List[Any], List[Tuple[str, Any, int, int, int]], Dict[str, Any]]]:
    """Phase AT1a: C99 flat-arena E-Stitch + Vertical-Spine + TreeRePair compressor.

    Returns `(compressed_terms, m_macro_tuples, macro_map)` or `None` to fall back to Python.
    """
    if not terms:
        return None
    lib = get_c_accel()
    if lib is None:
        return None
    fn = getattr(lib, "estitch_arena_compress_c99", None)
    if fn is None:
        return None
    try:
        if fn.restype is not ctypes.c_int32:
            p_i32 = ctypes.POINTER(ctypes.c_int32)
            fn.argtypes = [
                p_i32, p_i32, p_i32, p_i32, ctypes.c_int32,
                p_i32, ctypes.c_int32,
                p_i32, ctypes.c_int32,
                ctypes.c_int32, ctypes.c_int32,
                ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                p_i32, p_i32, ctypes.c_int32,
                p_i32, p_i32, p_i32, p_i32, ctypes.c_int32,
                p_i32, ctypes.c_int32,
                p_i32,
            ]
            fn.restype = ctypes.c_int32
        _tuple = tuple
        _type = type
        sym_map: Dict[Any, int] = {}
        id_to_sym: List[Any] = []
        type_map: Dict[type, int] = {}
        tuple_type_id = -1
        type_map[tuple] = tuple_type_id
        next_tid = [-2]

        def _get_sym(val: Any) -> int:
            key = (val,) if _type(val) is str else (_type(val), val)
            sid = sym_map.get(key)
            if sid is None:
                sid = len(id_to_sym)
                sym_map[key] = sid
                id_to_sym.append(val)
            return sid

        def _get_tid(tp: type) -> int:
            tid = type_map.get(tp)
            if tid is None:
                tid = next_tid[0]
                next_tid[0] -= 1
                type_map[tp] = tid
            return tid

        in_sym: List[int] = []
        in_arity: List[int] = []
        in_fc: List[int] = []
        in_ctag: List[int] = []
        in_ch: List[int] = []
        atom_nid: Dict[Any, int] = {}

        def _flat(nd: Any) -> int:
            tp = _type(nd)
            if tp is not _tuple:
                ak = (nd,) if tp is str else (tp, nd)
                ex = atom_nid.get(ak)
                if ex is not None:
                    return ex
                nid = len(in_sym)
                in_sym.append(_get_sym(nd))
                in_arity.append(-1)
                in_fc.append(0)
                in_ctag.append(_get_tid(tp))
                atom_nid[ak] = nid
                return nid
            ln = len(nd)
            if ln == 0:
                nid = len(in_sym)
                in_sym.append(-1)
                in_arity.append(-2)
                in_fc.append(0)
                in_ctag.append(tuple_type_id)
                return nid
            head = nd[0]
            if _type(head) is _tuple:
                raise ValueError("tuple_head")
            if ln > 1:
                cids = [_flat(nd[i]) for i in range(1, ln)]
                fc = len(in_ch)
                in_ch.extend(cids)
            else:
                fc = 0
            nid = len(in_sym)
            in_sym.append(_get_sym(head))
            in_arity.append(ln - 1)
            in_fc.append(fc)
            in_ctag.append(0)
            return nid

        in_roots = [_flat(t) for t in terms]
        nn = len(in_sym)
        nc = len(in_ch)
        nt = len(in_roots)
        n_init_syms = len(id_to_sym)
        max_out_m = max(1, max_macros + max_spine_rounds + 68)
        out_node_cap = max(65536, nn * 6)
        out_ch_cap = max(131072, nc * 6 + 4096)

        c_in_sym = (ctypes.c_int32 * nn)(*in_sym)
        c_in_ar = (ctypes.c_int32 * nn)(*in_arity)
        c_in_fc = (ctypes.c_int32 * nn)(*in_fc)
        c_in_ct = (ctypes.c_int32 * nn)(*in_ctag)
        c_in_ch = (ctypes.c_int32 * max(1, nc))(*in_ch) if nc else (ctypes.c_int32 * 1)(0)
        c_in_rt = (ctypes.c_int32 * nt)(*in_roots)

        c_out_rt = (ctypes.c_int32 * nt)()
        c_out_mm = (ctypes.c_int32 * (max_out_m * 6))()
        c_out_sym = (ctypes.c_int32 * out_node_cap)()
        c_out_ar = (ctypes.c_int32 * out_node_cap)()
        c_out_fc = (ctypes.c_int32 * out_node_cap)()
        c_out_ct = (ctypes.c_int32 * out_node_cap)()
        c_out_ch = (ctypes.c_int32 * out_ch_cap)()
        c_out_cnt = (ctypes.c_int32 * 3)()

        rc = int(fn(
            c_in_sym, c_in_ar, c_in_fc, c_in_ct, nn,
            c_in_ch, nc,
            c_in_rt, nt,
            n_init_syms, tuple_type_id,
            int(max_macros), int(min_pattern_nodes), int(min_occurrences), int(max_spine_rounds),
            c_out_rt, c_out_mm, max_out_m,
            c_out_sym, c_out_ar, c_out_fc, c_out_ct, out_node_cap,
            c_out_ch, out_ch_cap,
            c_out_cnt,
        ))
        if rc < 0:
            return None
        # Assign macro names to new symbol IDs
        m_idx = 0
        v_idx = 0
        macro_names_by_sym: Dict[int, str] = {}
        meta_rows: List[Tuple[int, str, int, int, int, int]] = []
        for mi in range(rc):
            base = mi * 6
            kind = int(c_out_mm[base])
            msym = int(c_out_mm[base + 1])
            pnid = int(c_out_mm[base + 2])
            ar = int(c_out_mm[base + 3])
            occ = int(c_out_mm[base + 4])
            saved = int(c_out_mm[base + 5])
            if kind == 0:
                mname = f"@M{m_idx}"
                m_idx += 1
            else:
                mname = f"@V{v_idx}"
                v_idx += 1
            macro_names_by_sym[msym] = mname
            meta_rows.append((kind, mname, pnid, ar, occ, saved))

        memo: Dict[int, Any] = {}

        def _unflat(nid: int) -> Any:
            ex = memo.get(nid)
            if ex is not None:
                return ex
            ar = int(c_out_ar[nid])
            if ar == -1:
                v = id_to_sym[int(c_out_sym[nid])]
            elif ar == -2:
                v = ()
            elif ar == -3:
                v = f"${int(c_out_sym[nid])}"
            else:
                sy = int(c_out_sym[nid])
                hd = id_to_sym[sy] if sy < n_init_syms else macro_names_by_sym[sy]
                if ar == 0:
                    v = (hd,)
                else:
                    fc = int(c_out_fc[nid])
                    v = (hd,) + tuple(_unflat(int(c_out_ch[fc + j])) for j in range(ar))
            memo[nid] = v
            return v

        comp_terms = [_unflat(int(c_out_rt[ti])) for ti in range(nt)]
        macro_map: Dict[str, Any] = {}
        m_tuples: List[Tuple[str, Any, int, int, int]] = []
        for kind, mname, pnid, ar, occ, saved in meta_rows:
            pat = _unflat(pnid)
            macro_map[mname] = pat
            if kind == 0:
                m_tuples.append((mname, pat, ar, occ, saved))
        return comp_terms, m_tuples, macro_map
    except Exception:
        return None


def hdc_binary_topk_fast(
    query_words: Sequence[int],
    db_words_flat: Sequence[int],
    n_rows: int,
    n_words: int,
    *,
    top_k: int = 5,
    max_dist: int = -1,
) -> Tuple[List[Tuple[int, int]], bool]:
    """Phase AU4: C99 binary HV Hamming top-k scan (`hdc_binary_topk_u64`) w/ Python fallback."""
    if n_rows <= 0 or n_words <= 0 or top_k <= 0 or len(query_words) < n_words:
        return [], False
    k = min(int(top_k), int(n_rows))
    lib = get_c_accel()
    if lib is not None:
        try:
            fn = getattr(lib, "hdc_binary_topk_u64", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint64),
                        ctypes.POINTER(ctypes.c_uint64),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn.restype = ctypes.c_int32
                cq = (ctypes.c_uint64 * n_words)(*(int(w) & 0xFFFFFFFFFFFFFFFF for w in query_words[:n_words]))
                cdb = (ctypes.c_uint64 * (n_rows * n_words))(
                    *(int(w) & 0xFFFFFFFFFFFFFFFF for w in db_words_flat[: n_rows * n_words])
                )
                oi = (ctypes.c_int32 * k)()
                od = (ctypes.c_int32 * k)()
                found = int(fn(cq, cdb, n_rows, n_words, k, int(max_dist), oi, od))
                return [(int(oi[j]), int(od[j])) for j in range(max(0, found))], True
        except Exception:
            pass
    q = [int(w) & 0xFFFFFFFFFFFFFFFF for w in query_words[:n_words]]
    hits: List[Tuple[int, int]] = []
    for r in range(n_rows):
        base = r * n_words
        d = 0
        for w in range(n_words):
            d += (q[w] ^ (int(db_words_flat[base + w]) & 0xFFFFFFFFFFFFFFFF)).bit_count()
        if max_dist < 0 or d <= max_dist:
            hits.append((d, r))
    hits.sort()
    return [(r, d) for d, r in hits[:k]], False


def tsetlin_wisard_step_fast(
    rams: bytearray,
    addr_rows_flat: Sequence[int],
    n_rows: int,
    n_classes: int,
    n_rams: int,
    ram_size: int,
    *,
    n_states: int = 8,
    labels: Optional[Sequence[int]] = None,
) -> Tuple[List[List[int]], bool]:
    """Phase AU4 (DAC 2026 arXiv:2603.24186): C99 online TsetlinWiSARD RAM-LUT step (0 FLOPs)."""
    if n_rows <= 0 or n_classes <= 0 or n_rams <= 0 or ram_size <= 0:
        return [], False
    train_flag = 1 if labels is not None else 0
    lib = get_c_accel()
    if lib is not None:
        try:
            fn = getattr(lib, "tsetlin_wisard_step_u8", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn.restype = ctypes.c_int32
                cr = (ctypes.c_uint8 * len(rams)).from_buffer(rams)
                ca = (ctypes.c_int32 * (n_rows * n_rams))(*(int(v) for v in addr_rows_flat[: n_rows * n_rams]))
                cl = (ctypes.c_int32 * n_rows)(*(int(v) for v in labels[:n_rows])) if labels is not None else None
                co = (ctypes.c_int32 * (n_rows * n_classes))()
                rc = int(fn(cr, ca, cl, n_rows, n_classes, n_rams, ram_size, int(n_states), train_flag, co))
                if rc == n_rows:
                    return [list(co[r * n_classes : (r + 1) * n_classes]) for r in range(n_rows)], True
        except Exception:
            pass
    max_st = min(255, max(1, n_states * 2 - 1))
    mid = max(1, n_states)
    cstride = n_rams * ram_size
    out: List[List[int]] = []
    for r in range(n_rows):
        base = r * n_rams
        srow: List[int] = []
        best_c, best_s = 0, -1
        for c in range(n_classes):
            cb = c * cstride
            acc = 0
            for m in range(n_rams):
                a = int(addr_rows_flat[base + m])
                if 0 <= a < ram_size and rams[cb + m * ram_size + a] >= mid:
                    acc += 1
            srow.append(acc)
            if acc > best_s:
                best_s, best_c = acc, c
        out.append(srow)
        if train_flag and labels is not None:
            y = int(labels[r])
            if 0 <= y < n_classes:
                yb = y * cstride
                for m in range(n_rams):
                    a = int(addr_rows_flat[base + m])
                    if 0 <= a < ram_size:
                        off = yb + m * ram_size + a
                        if rams[off] < max_st:
                            rams[off] += 1
                neg_c = best_c if best_c != y else -1
                if neg_c < 0 and n_classes > 1:
                    sec_c, sec_s = -1, -1
                    for c in range(n_classes):
                        if c != y and srow[c] > sec_s:
                            sec_s, sec_c = srow[c], c
                    if sec_c >= 0 and srow[y] <= sec_s + (n_rams >> 2) + 1:
                        neg_c = sec_c
                if neg_c >= 0:
                    nb = neg_c * cstride
                    for m in range(n_rams):
                        a = int(addr_rows_flat[base + m])
                        if 0 <= a < ram_size:
                            off = nb + m * ram_size + a
                            if rams[off] > 0:
                                rams[off] -= 1
    return out, False


def ecosearch_min_cost_partition_fast(
    sig_hashes: Sequence[int],
    costs: Sequence[int],
) -> Tuple[List[int], bool]:
    """Phase AU2 (arXiv:2412.17330): C99 O(N) observational-equivalence min-cost dedup."""
    n = min(len(sig_hashes), len(costs))
    if n <= 0:
        return [], False
    lib = get_c_accel()
    if lib is not None:
        try:
            fn = getattr(lib, "ecosearch_min_cost_partition_u64", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint64),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn.restype = ctypes.c_int32
                ch = (ctypes.c_uint64 * n)(*(int(h) & 0xFFFFFFFFFFFFFFFF for h in sig_hashes[:n]))
                cc = (ctypes.c_int32 * n)(*(int(c) for c in costs[:n]))
                ok = (ctypes.c_int32 * n)()
                nu = int(fn(ch, cc, n, ok))
                if nu >= 0:
                    return [int(ok[j]) for j in range(nu)], True
        except Exception:
            pass
    best_by_sig: Dict[int, int] = {}
    order: List[int] = []
    for i in range(n):
        h = int(sig_hashes[i]) & 0xFFFFFFFFFFFFFFFF
        prev = best_by_sig.get(h)
        if prev is None:
            best_by_sig[h] = i
            order.append(h)
        elif int(costs[i]) < int(costs[prev]):
            best_by_sig[h] = i
    return [best_by_sig[h] for h in order], False


def fm_build_index_fast(
    text: bytes,
    *,
    stride: int = 64,
) -> Tuple[bytes, int, List[int], List[int], List[int], bool]:
    """Phase AV5a: Build raw UTF-8 FM-index `(bwt, primary, c256, occ_flat, sa, used_c99)`."""
    n = len(text)
    m = n + 1
    stride = max(16, int(stride))
    lib = get_c_accel()
    if lib is not None:
        try:
            fn_sa = getattr(lib, "fm_build_sa_bwt_u8", None)
            fn_ck = getattr(lib, "fm_build_checkpoints_u8", None)
            if fn_sa is not None and fn_ck is not None:
                if fn_sa.restype is not ctypes.c_int32:
                    fn_sa.argtypes = [
                        ctypes.c_char_p,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn_sa.restype = ctypes.c_int32
                if fn_ck.restype is not ctypes.c_int32:
                    fn_ck.argtypes = [
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn_ck.restype = ctypes.c_int32
                c_sa = (ctypes.c_int32 * m)()
                c_bwt = (ctypes.c_uint8 * m)()
                c_prim = ctypes.c_int32(0)
                rc = int(fn_sa(text, n, c_sa, c_bwt, ctypes.byref(c_prim)))
                if rc == m:
                    n_chk = (m // stride) + 1
                    c_c256 = (ctypes.c_int32 * 256)()
                    c_occ = (ctypes.c_int32 * (n_chk * 256))()
                    rc2 = int(fn_ck(c_bwt, m, int(c_prim.value), stride, c_c256, c_occ))
                    if rc2 > 0:
                        return (
                            bytes(c_bwt),
                            int(c_prim.value),
                            [int(c_c256[i]) for i in range(256)],
                            [int(c_occ[i]) for i in range(rc2 * 256)],
                            [int(c_sa[i]) for i in range(m)],
                            True,
                        )
        except Exception:
            pass
    # Pure-Python exact fallback
    sa = sorted(range(m), key=lambda i: text[i:])
    bwt_ba = bytearray(m)
    primary = 0
    for i, pos in enumerate(sa):
        if pos == 0:
            bwt_ba[i] = 0
            primary = i
        else:
            bwt_ba[i] = text[pos - 1]
    counts = [0] * 256
    occ: List[int] = []
    for i in range(m):
        if i % stride == 0:
            occ.extend(counts)
        if i != primary:
            counts[bwt_ba[i]] += 1
    if m % stride == 0:
        occ.extend(counts)
    c256 = [0] * 256
    acc = 1
    for c in range(256):
        c256[c] = acc
        acc += counts[c]
    return bytes(bwt_ba), primary, c256, occ, sa, False


def fm_backward_search_fast(
    bwt: bytes,
    primary: int,
    c256_buf: Any,
    occ_buf: Any,
    stride: int,
    pattern: bytes,
) -> Tuple[int, int, int, bool]:
    """Phase AV5a: Exact `O(|pattern| * stride)` FM-index backward search `(count, lo, hi, used_c99)`."""
    m = len(bwt)
    if m <= 0:
        return 0, 0, 0, False
    lib = get_c_accel()
    if lib is not None and isinstance(c256_buf, ctypes.Array) and isinstance(occ_buf, ctypes.Array):
        try:
            fn = getattr(lib, "fm_backward_search_u8", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn.restype = ctypes.c_int32
                cb = (ctypes.c_uint8 * m).from_buffer_copy(bwt) if isinstance(bwt, bytes) else bwt
                cp = (ctypes.c_uint8 * max(1, len(pattern))).from_buffer_copy(pattern if pattern else b"\x00")
                lo = ctypes.c_int32(0)
                hi = ctypes.c_int32(0)
                cnt = int(fn(cb, m, primary, c256_buf, occ_buf, stride, cp, len(pattern), ctypes.byref(lo), ctypes.byref(hi)))
                if cnt >= 0:
                    return cnt, int(lo.value), int(hi.value), True
        except Exception:
            pass
    lo_i, hi_i = 0, m
    for sym in reversed(pattern):
        b_lo = lo_i // stride
        o_lo = occ_buf[b_lo * 256 + sym]
        for idx in range(b_lo * stride, lo_i):
            if idx != primary and bwt[idx] == sym:
                o_lo += 1
        b_hi = hi_i // stride
        o_hi = occ_buf[b_hi * 256 + sym]
        for idx in range(b_hi * stride, hi_i):
            if idx != primary and bwt[idx] == sym:
                o_hi += 1
        lo_i = int(c256_buf[sym]) + int(o_lo)
        hi_i = int(c256_buf[sym]) + int(o_hi)
        if lo_i >= hi_i:
            return 0, lo_i, lo_i, False
    return hi_i - lo_i, lo_i, hi_i, False


def fm_backward_search_cbuf_fast(
    bwt_cbuf: Any,
    m: int,
    primary: int,
    c256_cbuf: Any,
    occ_cbuf: Any,
    stride: int,
    pattern: bytes,
    *,
    want_hist: bool = False,
) -> Tuple[int, int, int, Optional[List[int]], bool]:
    """Zero-copy C99 FM-index backward search (+ optional 256-byte histogram in `bwt[lo:hi]`)."""
    lib = get_c_accel()
    if lib is not None and bwt_cbuf is not None and c256_cbuf is not None and occ_cbuf is not None:
        try:
            fn = getattr(lib, "fm_backward_search_u8", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_int32),
                    ]
                    fn.restype = ctypes.c_int32
                cp = (ctypes.c_uint8 * max(1, len(pattern))).from_buffer_copy(pattern if pattern else b"\x00")
                lo = ctypes.c_int32(0)
                hi = ctypes.c_int32(0)
                cnt = int(fn(bwt_cbuf, m, primary, c256_cbuf, occ_cbuf, stride, cp, len(pattern), ctypes.byref(lo), ctypes.byref(hi)))
                if cnt >= 0:
                    hist: Optional[List[int]] = None
                    if want_hist and cnt > 0:
                        fnh = getattr(lib, "fm_range_hist_u8", None)
                        if fnh is not None:
                            if fnh.restype is not ctypes.c_int32:
                                fnh.argtypes = [
                                    ctypes.POINTER(ctypes.c_uint8),
                                    ctypes.c_int32,
                                    ctypes.c_int32,
                                    ctypes.POINTER(ctypes.c_int32),
                                    ctypes.c_int32,
                                    ctypes.c_int32,
                                    ctypes.c_int32,
                                    ctypes.POINTER(ctypes.c_int32),
                                ]
                                fnh.restype = ctypes.c_int32
                            ch = (ctypes.c_int32 * 256)()
                            fnh(bwt_cbuf, m, primary, occ_cbuf, stride, int(lo.value), int(hi.value), ch)
                            hist = [int(ch[c]) for c in range(256)]
                    return cnt, int(lo.value), int(hi.value), hist, True
        except Exception:
            pass
    return 0, 0, 0, None, False


def cmix_adaptive_mix_fast(
    data: bytes,
    *,
    eval_start: int = 0,
    max_order: int = 6,
    table_bits: int = 14,
    want_next_probs: bool = False,
) -> Dict[str, Any]:
    """Phase AV5b: Pure 0-weight C99 online adaptive multi-order + match byte mixer."""
    n = len(data)
    if n <= 0:
        return {
            "total_bits": 0.0,
            "bpb": 0.0,
            "eval_bytes": 0,
            "compression_ratio": 1.0,
            "order_weights": [],
            "next_probs": [],
            "used_c99": False,
            "weights": 0,
        }
    mo = max(1, min(8, int(max_order)))
    tb = max(10, min(18, int(table_bits)))
    es = max(0, min(n, int(eval_start)))
    eval_bytes = max(0, n - es)
    lib = get_c_accel()
    if lib is not None:
        try:
            fn = getattr(lib, "cmix_adaptive_mix_u8", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_double),
                        ctypes.POINTER(ctypes.c_double),
                        ctypes.POINTER(ctypes.c_double),
                    ]
                    fn.restype = ctypes.c_int32
                cd = (ctypes.c_uint8 * n).from_buffer_copy(data)
                out_b = ctypes.c_double(0.0)
                nm = mo + 2
                ow = (ctypes.c_double * nm)()
                np256 = (ctypes.c_double * 256)() if want_next_probs else None
                rc = int(fn(cd, n, es, mo, tb, ctypes.byref(out_b), ow, np256 if np256 is not None else ctypes.POINTER(ctypes.c_double)()))
                if rc == nm:
                    tbits = float(out_b.value)
                    bpb = (tbits / eval_bytes) if eval_bytes > 0 else 0.0
                    crat = (8.0 / bpb) if bpb > 1e-9 else 1.0
                    return {
                        "total_bits": round(tbits, 4),
                        "bpb": round(bpb, 5),
                        "eval_bytes": eval_bytes,
                        "compression_ratio": round(crat, 4),
                        "order_weights": [round(float(ow[i]), 5) for i in range(nm)],
                        "next_probs": [float(np256[i]) for i in range(256)] if np256 is not None else [],
                        "used_c99": True,
                        "weights": 0,
                    }
        except Exception:
            pass
    # Pure-Python order-0 fallback
    import math as _m

    cnts = [0] * 256
    tot = 0
    tbits = 0.0
    for i, b in enumerate(data):
        p = (cnts[b] + 0.5) / (tot + 128.0)
        if i >= es:
            tbits += -_m.log2(p)
        cnts[b] += 1
        tot += 1
    bpb = (tbits / eval_bytes) if eval_bytes > 0 else 0.0
    return {
        "total_bits": round(tbits, 4),
        "bpb": round(bpb, 5),
        "eval_bytes": eval_bytes,
        "compression_ratio": round((8.0 / bpb) if bpb > 1e-9 else 1.0, 4),
        "order_weights": [1.0],
        "next_probs": [(cnts[c] + 0.5) / (tot + 128.0) for c in range(256)] if want_next_probs else [],
        "used_c99": False,
        "weights": 0,
    }


def rlbwt_encode_runs_fast(bwt: bytes) -> Tuple[bytes, List[int], bool]:
    """Phase AW3a: `Move-r` style O(r) run-length BWT encoder `(run_syms, run_lens, used_c99)`."""
    m = len(bwt)
    if m == 0:
        return b"", [], False
    lib = get_c_accel()
    if lib is not None:
        try:
            fn = getattr(lib, "rlbwt_encode_runs_u8", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.c_int32,
                    ]
                    fn.restype = ctypes.c_int32
                cb = (ctypes.c_uint8 * m).from_buffer_copy(bwt)
                osym = (ctypes.c_uint8 * m)()
                olen = (ctypes.c_int32 * m)()
                nr = int(fn(cb, m, osym, olen, m))
                if nr >= 0:
                    return bytes(osym[:nr]), [int(olen[i]) for i in range(nr)], True
        except Exception:
            pass
    syms = bytearray()
    lens: List[int] = []
    i = 0
    while i < m:
        s = bwt[i]
        j = i + 1
        while j < m and bwt[j] == s:
            j += 1
        syms.append(s)
        lens.append(j - i)
        i = j
    return bytes(syms), lens, False


def rlbwt_decode_fast(run_syms: bytes, run_lens: Sequence[int]) -> Tuple[bytes, bool]:
    """Phase AW3a: Exact O(m) decoder for run-length BWT `(bwt, used_c99)`."""
    nr = min(len(run_syms), len(run_lens))
    if nr == 0:
        return b"", False
    total_m = sum(int(x) for x in run_lens[:nr])
    lib = get_c_accel()
    if lib is not None and total_m > 0:
        try:
            fn = getattr(lib, "rlbwt_decode_u8", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.c_int32,
                        ctypes.POINTER(ctypes.c_uint8),
                        ctypes.c_int32,
                    ]
                    fn.restype = ctypes.c_int32
                cs = (ctypes.c_uint8 * nr).from_buffer_copy(run_syms[:nr])
                cl = (ctypes.c_int32 * nr)(*(int(x) for x in run_lens[:nr]))
                ob = (ctypes.c_uint8 * total_m)()
                rc = int(fn(cs, cl, nr, ob, total_m))
                if rc == total_m:
                    return bytes(ob), True
        except Exception:
            pass
    out = bytearray()
    for i in range(nr):
        out.extend(bytes((run_syms[i],)) * int(run_lens[i]))
    return bytes(out), False


def hdc_resonator_factorize_fast(
    target_words: Sequence[int],
    codebooks: Sequence[Sequence[Sequence[int]]],
    *,
    max_iters: int = 24,
    n_restarts: int = 16,
    seed: int = 42,
) -> Tuple[List[int], float, int, bool]:
    """Phase AW3b: C99 binary VSA Resonator Network factorizer `(indices, sim, steps, used_c99)`."""
    nf = len(codebooks)
    nw = len(target_words)
    if nf == 0 or nw == 0 or any(len(cb) == 0 for cb in codebooks):
        return [], 0.0, 0, False
    offsets: List[int] = []
    sizes: List[int] = []
    flat: List[int] = []
    acc_off = 0
    for cb in codebooks:
        offsets.append(acc_off)
        sizes.append(len(cb))
        acc_off += len(cb)
        for vec in cb:
            for w in range(nw):
                flat.append(int(vec[w]) & 0xFFFFFFFFFFFFFFFF)
    lib = get_c_accel()
    if lib is not None and nf <= 16 and nw <= 128:
        try:
            fn = getattr(lib, "hdc_resonator_factorize_u64", None)
            if fn is not None:
                if fn.restype is not ctypes.c_int32:
                    fn.argtypes = [
                        ctypes.POINTER(ctypes.c_uint64),
                        ctypes.POINTER(ctypes.c_uint64),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_int32,
                        ctypes.c_uint64,
                        ctypes.POINTER(ctypes.c_int32),
                        ctypes.POINTER(ctypes.c_double),
                    ]
                    fn.restype = ctypes.c_int32
                ct = (ctypes.c_uint64 * nw)(*(int(x) & 0xFFFFFFFFFFFFFFFF for x in target_words))
                cf = (ctypes.c_uint64 * len(flat))(*flat)
                co = (ctypes.c_int32 * nf)(*offsets)
                cs = (ctypes.c_int32 * nf)(*sizes)
                oi = (ctypes.c_int32 * nf)()
                osim = ctypes.c_double(0.0)
                steps = int(
                    fn(
                        ct, cf, co, cs, nf, nw,
                        max(1, int(max_iters)), max(1, int(n_restarts)),
                        int(seed) & 0xFFFFFFFFFFFFFFFF,
                        oi, ctypes.byref(osim),
                    )
                )
                if steps >= 0:
                    return [int(oi[k]) for k in range(nf)], float(osim.value), steps, True
        except Exception:
            pass
    # Pure-Python fallback
    import random as _rnd

    rng = _rnd.Random(seed)
    total_bits = nw * 64
    best_ham = total_bits + 1
    best_idx = [0] * nf
    steps = 0
    for rs in range(max(1, int(n_restarts))):
        cur = [0 if rs == 0 else rng.randrange(len(codebooks[f])) for f in range(nf)]
        for _ in range(max(1, int(max_iters))):
            changed = False
            steps += 1
            for f in range(nf):
                q = list(target_words)
                for j in range(nf):
                    if j != f:
                        cv = codebooks[j][cur[j]]
                        for w in range(nw):
                            q[w] ^= cv[w]
                bf, bh = cur[f], total_bits + 1
                for j, cand in enumerate(codebooks[f]):
                    hd = sum((q[w] ^ cand[w]).bit_count() for w in range(nw))
                    if hd < bh:
                        bh, bf = hd, j
                        if hd == 0:
                            break
                if bf != cur[f]:
                    cur[f] = bf
                    changed = True
                if bh < best_ham:
                    best_ham = bh
                    best_idx = list(cur)
                    if best_ham == 0:
                        return best_idx, 1.0, steps, False
            if not changed:
                break
    return best_idx, 1.0 - (2.0 * best_ham / total_bits), steps, False


def hdc_majority_from_bytes_fast(
    feat_bytes: bytes,
    n_feats: int,
    n_words: int,
) -> Optional[Tuple[int, ...]]:
    """C99 majority-pack over concatenated feature byte rows (`n_feats * n_words * 8` bytes)."""
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "hdc_majority_from_bytes_u64"):
        return None
    try:
        arr_in = (ctypes.c_uint8 * len(feat_bytes)).from_buffer_copy(feat_bytes)
        out_w = (ctypes.c_uint64 * n_words)()
        lib.hdc_majority_from_bytes_u64(arr_in, int(n_feats), int(n_words), out_w)
        return tuple(int(out_w[i]) for i in range(n_words))
    except Exception:
        return None


def _pack_rgb_flat_u8(rgb_frame: Sequence[Sequence[Any]]) -> Optional[Tuple[Any, int, int]]:
    ph = len(rgb_frame)
    pw = len(rgb_frame[0]) if ph else 0
    if ph <= 0 or pw <= 0:
        return None
    flat = bytearray(ph * pw * 3)
    idx = 0
    for row in rgb_frame:
        for px in row:
            if isinstance(px, (list, tuple)) and len(px) >= 3:
                flat[idx] = int(px[0]) & 0xFF
                flat[idx + 1] = int(px[1]) & 0xFF
                flat[idx + 2] = int(px[2]) & 0xFF
            else:
                iv = int(px) & 0xFF
                flat[idx] = iv
                flat[idx + 1] = iv
                flat[idx + 2] = iv
            idx += 3
    return (ctypes.c_uint8 * len(flat)).from_buffer(flat), ph, pw


def _gui_color_tag(rgb: Tuple[int, int, int]) -> str:
    r_v, g_v, b_v = rgb
    if r_v > g_v + 40 and r_v > b_v + 40:
        return "red"
    if g_v > r_v + 40 and g_v > b_v + 40:
        return "green"
    if b_v > r_v + 40 and b_v > g_v + 40:
        return "blue"
    if r_v > 180 and g_v > 140 and b_v < 90:
        return "yellow"
    if r_v > 210 and g_v > 210 and b_v > 210:
        return "white"
    if r_v < 55 and g_v < 55 and b_v < 55:
        return "black"
    return "gray"


def extract_gui_widgets_and_ocr_fast(
    rgb_frame: Sequence[Sequence[Any]],
    *,
    bg_tol: int = 20,
    region_tol: int = 36,
    max_widgets: int = 256,
) -> Optional[List[Dict[str, Any]]]:
    """C99/C11 connected-component widget parser + multi-scale 8-24px proportional OCR."""
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "gui_extract_widgets_rgb") or not hasattr(lib, "gui_ocr_widget_rgb"):
        return None
    packed = _pack_rgb_flat_u8(rgb_frame)
    if packed is None:
        return None
    arr_rgb, ph, pw = packed
    try:
        out_raw = (ctypes.c_int32 * (max_widgets * 8))()
        nw = int(lib.gui_extract_widgets_rgb(arr_rgb, ph, pw, int(bg_tol), int(region_tol), out_raw, int(max_widgets)))
        if nw < 0:
            return None
        txt_buf = ctypes.create_string_buffer(512)
        widgets: List[Dict[str, Any]] = []
        for i in range(nw):
            base = i * 8
            x0, y0, x1, y1, area, ar, ag, ab = [int(out_raw[base + k]) for k in range(8)]
            bw, bh = max(1, x1 - x0), max(1, y1 - y0)
            cx, cy = (x0 + x1 - 1) // 2, (y0 + y1 - 1) // 2
            avg_rgb = (ar, ag, ab)
            aspect = float(bw) / float(bh)
            shape_role = "input" if aspect >= 2.6 else ("panel" if area >= (ph * pw) * 0.12 else "button")
            tlen = int(lib.gui_ocr_widget_rgb(arr_rgb, ph, pw, x0, y0, x1, y1, ar, ag, ab, txt_buf, 512))
            ocr_s = txt_buf.raw[: max(0, tlen)].decode("ascii", "ignore").strip() if tlen > 0 else ""
            widgets.append({
                "bbox": [x0, y0, x1, y1],
                "x": cx,
                "y": cy,
                "x_rel": round(float(cx) / max(1.0, float(pw)), 4),
                "y_rel": round(float(cy) / max(1.0, float(ph)), 4),
                "area": area,
                "avg_rgb": avg_rgb,
                "color": _gui_color_tag(avg_rgb),
                "role": shape_role,
                "ocr_text": ocr_s,
            })
        return widgets
    except Exception:
        return None


def ocr_widget_rgb_fast(
    rgb_frame: Sequence[Sequence[Any]],
    bbox: Sequence[int],
    avg_rgb: Sequence[int],
) -> Optional[str]:
    """C99/C11 multi-scale 8-24px proportional OCR on one widget bbox."""
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "gui_ocr_widget_rgb"):
        return None
    packed = _pack_rgb_flat_u8(rgb_frame)
    if packed is None:
        return None
    arr_rgb, ph, pw = packed
    try:
        txt_buf = ctypes.create_string_buffer(512)
        tlen = int(
            lib.gui_ocr_widget_rgb(
                arr_rgb, ph, pw,
                int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]),
                int(avg_rgb[0]), int(avg_rgb[1]), int(avg_rgb[2]),
                txt_buf, 512,
            )
        )
        return txt_buf.raw[: max(0, tlen)].decode("ascii", "ignore").strip() if tlen > 0 else ""
    except Exception:
        return None


def _pack_arc_grid_u8(grid: Sequence[Sequence[int]]) -> Optional[Tuple[Any, int, int]]:
    if not grid or not grid[0]:
        return None
    h, w = len(grid), len(grid[0])
    flat = bytearray(h * w)
    idx = 0
    for row in grid:
        if len(row) != w:
            return None
        for v in row:
            flat[idx] = int(v) & 0xFF
            idx += 1
    return (ctypes.c_uint8 * len(flat)).from_buffer(flat), h, w


def arc_grid_score_pair_fast(
    pred: Sequence[Sequence[int]],
    tgt: Sequence[Sequence[int]],
    bg_t: int = 0,
) -> Optional[Tuple[int, int, int]]:
    """C99 fast `(hamming, fg_collapse, color_hist_diff)` scorer for ARC-AGI-2."""
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "arc_grid_score_pair_u8"):
        return None
    pp = _pack_arc_grid_u8(pred)
    tp = _pack_arc_grid_u8(tgt)
    if pp is None or tp is None:
        return None
    pa, ph, pw = pp
    ta, th, tw = tp
    oh, ofg, ocd = ctypes.c_int32(0), ctypes.c_int32(0), ctypes.c_int32(0)
    if lib.arc_grid_score_pair_u8(pa, ta, ph, pw, th, tw, int(bg_t) & 0xFF, ctypes.byref(oh), ctypes.byref(ofg), ctypes.byref(ocd)) != 0:
        return None
    return int(oh.value), int(ofg.value), int(ocd.value)


def arc_grid_raycast_hv_fast(grid: Sequence[Sequence[int]], bg: int = 0) -> Optional[Tuple[Tuple[int, ...], ...]]:
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "arc_grid_raycast_hv_u8"):
        return None
    pp = _pack_arc_grid_u8(grid)
    if pp is None:
        return None
    pa, h, w = pp
    out = (ctypes.c_uint8 * (h * w))()
    if lib.arc_grid_raycast_hv_u8(pa, out, h, w, int(bg) & 0xFF) != 0:
        return None
    return tuple(tuple(int(out[r * w + c]) for c in range(w)) for r in range(h))


def arc_grid_flood_fill_fast(grid: Sequence[Sequence[int]], bg: int = 0) -> Optional[Tuple[Tuple[int, ...], ...]]:
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "arc_grid_flood_fill_enclosed_u8"):
        return None
    pp = _pack_arc_grid_u8(grid)
    if pp is None:
        return None
    pa, h, w = pp
    out = (ctypes.c_uint8 * (h * w))()
    if lib.arc_grid_flood_fill_enclosed_u8(pa, out, h, w, int(bg) & 0xFF) != 0:
        return None
    return tuple(tuple(int(out[r * w + c]) for c in range(w)) for r in range(h))


def arc_grid_tile_2x2_fast(grid: Sequence[Sequence[int]]) -> Optional[Tuple[Tuple[int, ...], ...]]:
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "arc_grid_tile_2x2_u8"):
        return None
    pp = _pack_arc_grid_u8(grid)
    if pp is None:
        return None
    pa, h, w = pp
    oh, ow = h * 2, w * 2
    out = (ctypes.c_uint8 * (oh * ow))()
    if lib.arc_grid_tile_2x2_u8(pa, out, h, w) != 0:
        return None
    return tuple(tuple(int(out[r * ow + c]) for c in range(ow)) for r in range(oh))


def arc_grid_connect_diag_hv_fast(grid: Sequence[Sequence[int]], bg: int = 0) -> Optional[Tuple[Tuple[int, ...], ...]]:
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "arc_grid_connect_diag_hv_u8"):
        return None
    pp = _pack_arc_grid_u8(grid)
    if pp is None:
        return None
    pa, h, w = pp
    out = (ctypes.c_uint8 * (h * w))()
    if lib.arc_grid_connect_diag_hv_u8(pa, out, h, w, int(bg) & 0xFF) != 0:
        return None
    return tuple(tuple(int(out[r * w + c]) for c in range(w)) for r in range(h))


def arc_grid_gravity_down_fast(grid: Sequence[Sequence[int]], bg: int = 0) -> Optional[Tuple[Tuple[int, ...], ...]]:
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "arc_grid_gravity_down_u8"):
        return None
    pp = _pack_arc_grid_u8(grid)
    if pp is None:
        return None
    pa, h, w = pp
    out = (ctypes.c_uint8 * (h * w))()
    if lib.arc_grid_gravity_down_u8(pa, out, h, w, int(bg) & 0xFF) != 0:
        return None
    return tuple(tuple(int(out[r * w + c]) for c in range(w)) for r in range(h))


def arc_grid_mirror_complete_fast(grid: Sequence[Sequence[int]], bg: int = 0) -> Optional[Tuple[Tuple[int, ...], ...]]:
    lib = get_c_accel()
    if lib is None or not hasattr(lib, "arc_grid_mirror_complete_u8"):
        return None
    pp = _pack_arc_grid_u8(grid)
    if pp is None:
        return None
    pa, h, w = pp
    out = (ctypes.c_uint8 * (h * w))()
    if lib.arc_grid_mirror_complete_u8(pa, out, h, w, int(bg) & 0xFF) != 0:
        return None
    return tuple(tuple(int(out[r * w + c]) for c in range(w)) for r in range(h))








