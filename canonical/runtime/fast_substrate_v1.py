"""Shared zero-weight high-speed substrate for UnifiedZeroWeightCoreV1.

Implements:
  1. Lazy C11 shared-library accelerator (`_fast_core.c` -> `/tmp` cached `.so`)
     with seamless pure-Python fallback:
       - `batch_cvec_hash64`: bit-parallel ObsEGraph/COGS cvec hashing
       - `fast_segment_rgb_cc`: quantized 4-connected-component flood-fill
       - `fast_frame_motion_delta`: pixel motion-delta mask & bbox
  2. `SuffixArrayIndex` (Infini-gram-style unbounded n-gram non-parametric
     language/code/AST index with selective back-off interpolation + save/load).
  3. `SQLiteKnowledgeStore` (lossless FTS5 + triple knowledge bank with fast
     mmap queries for Wikipedia/Wikidata/WordNet/arXiv/manpage/commit shards).
  4. `RawTraceLedger` (PRO-LONG / Meta-Harness unbounded raw interaction &
     failure trace log with programmatic query support).
  5. `JitRLAdvantageTable` (ICML 2026 JitRL closed-form KL-constrained
     non-parametric advantage update: z'(s, a) = z(s, a) + beta * A_hat(s, a)).
  6. `StructureMappingEngine` (Gentner SME highest-order relational subgraph
     analogy mapper over DRS/MRS & AST term trees).
"""

from __future__ import annotations

import bisect
import ctypes
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

_C_SRC = Path(__file__).resolve().parent / "_fast_core.c"
_LIB_HANDLE: Optional[ctypes.CDLL] = None
_LIB_TRIED: bool = False


def get_fast_c_lib() -> Optional[ctypes.CDLL]:
    """Compile `_fast_core.c` lazily into a temp cache dir and load via ctypes."""
    global _LIB_HANDLE, _LIB_TRIED
    if _LIB_TRIED:
        return _LIB_HANDLE
    _LIB_TRIED = True
    if os.environ.get("BRAIN_DISABLE_C_CORE") == "1":
        return None
    if not _C_SRC.is_file():
        return None
    cc = shutil.which("gcc") or shutil.which("clang")
    if not cc:
        return None
    try:
        src_bytes = _C_SRC.read_bytes()
        digest = hashlib.sha256(src_bytes).hexdigest()[:16]
        cache_dir = Path(tempfile.gettempdir()) / "brain_fast_core_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        so_path = cache_dir / f"fast_core_{digest}.so"
        if not so_path.is_file():
            tmp_so = cache_dir / f"fast_core_{digest}_{os.getpid()}.so"
            res = subprocess.run(
                [cc, "-O3", "-shared", "-fPIC", "-std=c11", str(_C_SRC), "-o", str(tmp_so)],
                capture_output=True,
                timeout=15,
            )
            if res.returncode != 0:
                tmp_so.unlink(missing_ok=True)
                return None
            os.replace(tmp_so, so_path)
        lib = ctypes.CDLL(str(so_path))
        lib.batch_cvec_hash64.argtypes = [
            ctypes.POINTER(ctypes.c_int64),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint64),
        ]
        lib.batch_cvec_hash64.restype = None
        lib.segment_rgb_cc.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
        ]
        lib.segment_rgb_cc.restype = ctypes.c_int32
        lib.frame_motion_delta.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.frame_motion_delta.restype = ctypes.c_int32
        lib.hdc_bind_words.argtypes = [
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint64),
        ]
        lib.hdc_bind_words.restype = None
        lib.hdc_batch_topk.argtypes = [
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.hdc_batch_topk.restype = ctypes.c_int32
        lib.egraph_uf_batch_union.argtypes = [
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
        ]
        lib.egraph_uf_batch_union.restype = ctypes.c_int32
        lib.egraph_congruence_closure.argtypes = [
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
        ]
        lib.egraph_congruence_closure.restype = ctypes.c_int32
        lib.obsequiv_dedup_hashes.argtypes = [
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.obsequiv_dedup_hashes.restype = ctypes.c_int32
        lib.osworld_patch_sad_topk.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.osworld_patch_sad_topk.restype = ctypes.c_int32
        lib.osworld_patch_norm_topk.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.osworld_patch_norm_topk.restype = ctypes.c_int32
        lib.osworld_patch_edge_topk.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.osworld_patch_edge_topk.restype = ctypes.c_int32
        lib.canon_py_tokens_hash64.argtypes = [ctypes.c_char_p, ctypes.c_int32]
        lib.canon_py_tokens_hash64.restype = ctypes.c_uint64
        lib.batch_canon_py_dedup.argtypes = [
            ctypes.c_char_p,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.batch_canon_py_dedup.restype = ctypes.c_int32
        lib.batch_ast_subtree_canon_dedup.argtypes = [
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.batch_ast_subtree_canon_dedup.restype = ctypes.c_int32
        _LIB_HANDLE = lib
        return lib
    except Exception:
        return None


def _mix64_py(x: int) -> int:
    mask = 0xFFFFFFFFFFFFFFFF
    x = (x + 0x9E3779B97F4A7C15) & mask
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & mask
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & mask
    return (x ^ (x >> 31)) & mask


def batch_cvec_hash64(rows: Sequence[Sequence[int]]) -> List[int]:
    """Hash integer observational-equivalence characteristic vectors at native speed."""
    n_rows = len(rows)
    if n_rows == 0:
        return []
    row_len = len(rows[0])
    if row_len == 0:
        return [0] * n_rows
    lib = get_fast_c_lib()
    if lib is not None:
        flat = (ctypes.c_int64 * (n_rows * row_len))()
        idx = 0
        mask64 = 0x7FFFFFFFFFFFFFFF
        for r in rows:
            for v in r:
                flat[idx] = int(v) & mask64 if v >= 0 else -((-int(v)) & mask64)
                idx += 1
        out = (ctypes.c_uint64 * n_rows)()
        lib.batch_cvec_hash64(flat, n_rows, row_len, out)
        return [int(out[i]) for i in range(n_rows)]
    mask = 0xFFFFFFFFFFFFFFFF
    hashes: List[int] = []
    for r in rows:
        h = 0xCBF29CE484222325 ^ row_len
        for c, v in enumerate(r):
            h ^= _mix64_py(((int(v) & mask) + c * 0x9E3779B97F4A7C15) & mask)
            h = (h * 0x100000001B3) & mask
        hashes.append(h)
    return hashes


def fast_segment_rgb_cc(
    flat_rgb: bytes,
    height: int,
    width: int,
    quant_step: int,
    bg_rgb: Tuple[int, int, int],
    max_objs: int = 4096,
) -> Tuple[List[int], List[Dict[str, Any]], int]:
    """Quantized 4-connected-component segmentation returning `(labels, stats, total_objs)`."""
    n = height * width
    if n == 0:
        return [], [], 0
    qstep = max(1, int(quant_step))
    lib = get_fast_c_lib()
    if lib is not None:
        buf = (ctypes.c_uint8 * (n * 3)).from_buffer_copy(flat_rgb)
        labels = (ctypes.c_int32 * n)()
        stats_buf = (ctypes.c_int32 * (max_objs * 10))()
        total = int(
            lib.segment_rgb_cc(
                buf,
                height,
                width,
                qstep,
                bg_rgb[0],
                bg_rgb[1],
                bg_rgb[2],
                labels,
                stats_buf,
                max_objs,
            )
        )
        if total >= 0:
            stats: List[Dict[str, Any]] = []
            limit = min(total, max_objs)
            for oid in range(limit):
                base = oid * 10
                area = int(stats_buf[base])
                min_r, min_c, max_r, max_c = (
                    int(stats_buf[base + 1]),
                    int(stats_buf[base + 2]),
                    int(stats_buf[base + 3]),
                    int(stats_buf[base + 4]),
                )
                sum_r, sum_c = int(stats_buf[base + 5]), int(stats_buf[base + 6])
                perim = int(stats_buf[base + 7])
                rep_r, rep_c = int(stats_buf[base + 8]), int(stats_buf[base + 9])
                pidx = (rep_r * width + rep_c) * 3
                stats.append(
                    {
                        "obj_id": oid,
                        "area": area,
                        "bbox": (min_r, min_c, max_r, max_c),
                        "centroid": (sum_r / area, sum_c / area),
                        "perimeter": perim,
                        "color": (flat_rgb[pidx], flat_rgb[pidx + 1], flat_rgb[pidx + 2]),
                        "rep_pos": (rep_r, rep_c),
                    }
                )
            return list(labels), stats, total

    # Pure-Python fallback
    qkeys = [
        ((flat_rgb[3 * i] // qstep) << 16)
        | ((flat_rgb[3 * i + 1] // qstep) << 8)
        | (flat_rgb[3 * i + 2] // qstep)
        for i in range(n)
    ]
    bg_key = ((bg_rgb[0] // qstep) << 16) | ((bg_rgb[1] // qstep) << 8) | (bg_rgb[2] // qstep)
    labels_py = [-1 if qkeys[i] == bg_key else -2 for i in range(n)]
    stats_py: List[Dict[str, Any]] = []
    n_objs = 0
    for i in range(n):
        if labels_py[i] != -2:
            continue
        target = qkeys[i]
        oid = n_objs
        n_objs += 1
        stack = [i]
        labels_py[i] = oid
        r0, c0 = divmod(i, width)
        area = sum_r = sum_c = perim = 0
        min_r = max_r = r0
        min_c = max_c = c0
        while stack:
            cur = stack.pop()
            cr, cc = divmod(cur, width)
            area += 1
            if cr < min_r:
                min_r = cr
            if cr > max_r:
                max_r = cr
            if cc < min_c:
                min_c = cc
            if cc > max_c:
                max_c = cc
            sum_r += cr
            sum_c += cc
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < height and 0 <= nc < width:
                    ni = nr * width + nc
                    if qkeys[ni] != target:
                        perim += 1
                    elif labels_py[ni] == -2:
                        labels_py[ni] = oid
                        stack.append(ni)
                else:
                    perim += 1
        if oid < max_objs:
            pidx = i * 3
            stats_py.append(
                {
                    "obj_id": oid,
                    "area": area,
                    "bbox": (min_r, min_c, max_r, max_c),
                    "centroid": (sum_r / area, sum_c / area),
                    "perimeter": perim,
                    "color": (flat_rgb[pidx], flat_rgb[pidx + 1], flat_rgb[pidx + 2]),
                    "rep_pos": (r0, c0),
                }
            )
    return labels_py, stats_py, n_objs


def fast_frame_motion_delta(
    before_rgb: bytes,
    after_rgb: bytes,
    height: int,
    width: int,
    tol: int = 0,
) -> Tuple[int, Optional[Tuple[int, int, int, int]], bytes]:
    """Compute pixel-level motion delta mask and tight bounding box."""
    n = height * width
    if n == 0:
        return 0, None, b""
    lib = get_fast_c_lib()
    if lib is not None:
        b_buf = (ctypes.c_uint8 * (n * 3)).from_buffer_copy(before_rgb)
        a_buf = (ctypes.c_uint8 * (n * 3)).from_buffer_copy(after_rgb)
        mask = (ctypes.c_uint8 * n)()
        bbox = (ctypes.c_int32 * 4)()
        cnt = int(lib.frame_motion_delta(b_buf, a_buf, height, width, int(tol), mask, bbox))
        box = (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])) if cnt > 0 else None
        return cnt, box, bytes(mask)
    mask_ba = bytearray(n)
    cnt = 0
    min_r, min_c, max_r, max_c = height, width, -1, -1
    for i in range(n):
        j = 3 * i
        if (
            abs(before_rgb[j] - after_rgb[j]) > tol
            or abs(before_rgb[j + 1] - after_rgb[j + 1]) > tol
            or abs(before_rgb[j + 2] - after_rgb[j + 2]) > tol
        ):
            mask_ba[i] = 1
            cnt += 1
            r, c = divmod(i, width)
            if r < min_r:
                min_r = r
            if r > max_r:
                max_r = r
            if c < min_c:
                min_c = c
            if c > max_c:
                max_c = c
    box = (min_r, min_c, max_r, max_c) if cnt > 0 else None
    return cnt, box, bytes(mask_ba)


# ---------------------------------------------------------------------------
# Infini-gram-style Unbounded n-gram Suffix Array Index (0 neural weights)
# ---------------------------------------------------------------------------


class SuffixArrayIndex:
    """Non-parametric unbounded n-gram index with selective back-off interpolation.

    Supports sub-millisecond O(m log N) counting and continuation probability
    queries over arbitrary token streams (English prose, Python AST tokens,
    manpages, git commit diffs) with zero gradient training.
    """

    def __init__(self, tokens: Sequence[str] = ()) -> None:
        self.tokens: List[str] = list(tokens)
        self.vocab: Dict[str, int] = {}
        self.inv_vocab: List[str] = []
        self.ids: List[int] = []
        self.sa: List[int] = []
        if self.tokens:
            self.build(self.tokens)

    def build(self, tokens: Sequence[str]) -> None:
        self.tokens = list(tokens)
        self.vocab.clear()
        self.inv_vocab.clear()
        ids: List[int] = []
        for tok in self.tokens:
            tid = self.vocab.get(tok)
            if tid is None:
                tid = len(self.inv_vocab)
                self.vocab[tok] = tid
                self.inv_vocab.append(tok)
            ids.append(tid)
        self.ids = ids
        n = len(ids)
        if n == 0:
            self.sa = []
            return
        # Fast prefix-doubling suffix-array construction (O(n log^2 n) stdlib)
        sa = list(range(n))
        rank = list(ids)
        tmp = [0] * n
        k = 1
        while k < n:
            sa.sort(key=lambda i: (rank[i], rank[i + k] if i + k < n else -1))
            tmp[sa[0]] = 0
            for idx in range(1, n):
                prev_i, cur_i = sa[idx - 1], sa[idx]
                same = rank[prev_i] == rank[cur_i] and (
                    (rank[prev_i + k] if prev_i + k < n else -1)
                    == (rank[cur_i + k] if cur_i + k < n else -1)
                )
                tmp[cur_i] = tmp[prev_i] if same else tmp[prev_i] + 1
            rank, tmp = tmp, rank
            if rank[sa[-1]] == n - 1:
                break
            k <<= 1
        self.sa = sa

    def _range_for_ids(self, q_ids: Sequence[int]) -> Tuple[int, int]:
        n = len(self.ids)
        m = len(q_ids)
        if m == 0 or n == 0:
            return 0, n
        lo, hi = 0, n
        for pos in range(m):
            target = q_ids[pos]
            # lower bound
            l, r = lo, hi
            while l < r:
                mid = (l + r) // 2
                si = self.sa[mid] + pos
                val = self.ids[si] if si < n else -1
                if val < target:
                    l = mid + 1
                else:
                    r = mid
            new_lo = l
            # upper bound
            l, r = new_lo, hi
            while l < r:
                mid = (l + r) // 2
                si = self.sa[mid] + pos
                val = self.ids[si] if si < n else -1
                if val <= target:
                    l = mid + 1
                else:
                    r = mid
            lo, hi = new_lo, l
            if lo >= hi:
                return lo, lo
        return lo, hi

    def count(self, ngram: Sequence[str]) -> int:
        q_ids: List[int] = []
        for tok in ngram:
            tid = self.vocab.get(tok)
            if tid is None:
                return 0
            q_ids.append(tid)
        lo, hi = self._range_for_ids(q_ids)
        return hi - lo

    def next_token_distribution(
        self,
        prefix: Sequence[str],
        *,
        max_backoff_orders: int = 4,
        top_k: int = 8,
        sample_cap: int = 2048,
    ) -> Tuple[int, List[Tuple[str, float]]]:
        """Infini-gram selective back-off interpolated next-token probabilities.

        Returns `(effective_n, [(token, prob), ...])`. Interpolates longest
        matching suffix with shorter suffixes to avoid zero-probability sparsity.
        """
        n = len(self.ids)
        if n == 0:
            return 0, []
        eff_n = 0
        blended: Dict[int, float] = defaultdict(float)
        total_w = 0.0
        orders_used = 0
        start_len = len(prefix)
        for length in range(start_len, -1, -1):
            sub = prefix[start_len - length :]
            q_ids: List[int] = []
            missing = False
            for tok in sub:
                tid = self.vocab.get(tok)
                if tid is None:
                    missing = True
                    break
                q_ids.append(tid)
            if missing:
                continue
            lo, hi = self._range_for_ids(q_ids)
            span = hi - lo
            if span == 0:
                continue
            if eff_n == 0:
                eff_n = length + 1
            step = max(1, span // sample_cap)
            counts: Counter[int] = Counter()
            for pos in range(lo, hi, step):
                nxt_idx = self.sa[pos] + length
                if nxt_idx < n:
                    counts[self.ids[nxt_idx]] += 1
            denom = sum(counts.values())
            if denom == 0:
                continue
            # Longer exact context gets exponentially higher interpolation weight
            w = float(2 ** min(length, 16)) * (1.0 - 0.5 / (denom + 1.0))
            for tid, c in counts.items():
                blended[tid] += w * (c / denom)
            total_w += w
            orders_used += 1
            if orders_used >= max_backoff_orders and denom >= 4:
                break
        if total_w <= 0:
            return 0, []
        ranked = sorted(blended.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        return eff_n, [(self.inv_vocab[tid], prob / total_w) for tid, prob in ranked]

    def save(self, path: str | Path) -> Dict[str, Any]:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = {"inv_vocab": self.inv_vocab, "ids": self.ids, "sa": self.sa}
        p.write_text(json.dumps(payload), encoding="utf-8")
        return {"path": str(p), "tokens": len(self.ids), "vocab": len(self.inv_vocab)}

    @classmethod
    def load(cls, path: str | Path) -> "SuffixArrayIndex":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        inst = cls()
        inst.inv_vocab = list(data.get("inv_vocab", []))
        inst.vocab = {tok: i for i, tok in enumerate(inst.inv_vocab)}
        inst.ids = list(data.get("ids", []))
        inst.sa = list(data.get("sa", []))
        inst.tokens = [inst.inv_vocab[i] for i in inst.ids]
        return inst


# ---------------------------------------------------------------------------
# Lossless SQLite FTS5 + Triple Civilization Knowledge Store
# ---------------------------------------------------------------------------


class SQLiteKnowledgeStore:
    """Zero-weight external knowledge shard store (Wikipedia/Wikidata/manpages/code).

    Uses Python's built-in SQLite FTS5 BM25 ranking + indexed SPO triples so
    arbitrary external corpora stay on disk with millisecond retrieval and
    exact source provenance (0 neural weights, 0 hallucination).
    """

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA journal_mode=WAL") if self.db_path != ":memory:" else None
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS docs (
                doc_id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
                doc_id UNINDEXED, title, body, tokenize='porter unicode61'
            );
            CREATE TABLE IF NOT EXISTS triples (
                subj TEXT NOT NULL,
                pred TEXT NOT NULL,
                obj TEXT NOT NULL,
                source TEXT NOT NULL DEFAULT 'local',
                PRIMARY KEY (subj, pred, obj)
            );
            CREATE INDEX IF NOT EXISTS idx_triples_s ON triples(subj);
            CREATE INDEX IF NOT EXISTS idx_triples_o ON triples(obj);
            CREATE INDEX IF NOT EXISTS idx_triples_p ON triples(pred);
            """
        )
        self.conn.commit()

    def add_document(self, doc_id: str, title: str, body: str, source: str = "local") -> None:
        cur = self.conn.execute("SELECT 1 FROM docs WHERE doc_id = ?", (doc_id,))
        if cur.fetchone():
            self.conn.execute("DELETE FROM docs_fts WHERE doc_id = ?", (doc_id,))
        self.conn.execute(
            "INSERT OR REPLACE INTO docs (doc_id, source, title, body) VALUES (?, ?, ?, ?)",
            (doc_id, source, title, body),
        )
        self.conn.execute(
            "INSERT INTO docs_fts (doc_id, title, body) VALUES (?, ?, ?)",
            (doc_id, title, body),
        )

    def add_documents_bulk(self, rows: Iterable[Tuple[str, str, str, str]]) -> int:
        count = 0
        for doc_id, title, body, source in rows:
            self.add_document(doc_id, title, body, source)
            count += 1
        self.conn.commit()
        return count

    def add_triples(self, rows: Iterable[Tuple[str, str, str, str]]) -> int:
        batch = [(s.lower(), p.lower(), o.lower(), src) for s, p, o, src in rows]
        self.conn.executemany(
            "INSERT OR IGNORE INTO triples (subj, pred, obj, source) VALUES (?, ?, ?, ?)",
            batch,
        )
        self.conn.commit()
        return len(batch)

    def search_docs(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        toks = [t for t in re.findall(r"[A-Za-z0-9_]+", query) if len(t) >= 2]
        if not toks:
            return []
        fts_q = " OR ".join(f'"{t}"' for t in toks[:12])
        rows = self.conn.execute(
            """
            SELECT d.doc_id, d.source, d.title, d.body, bm25(docs_fts) AS rank
            FROM docs_fts f
            JOIN docs d ON d.doc_id = f.doc_id
            WHERE docs_fts MATCH ?
            ORDER BY rank
            LIMIT ?
            """,
            (fts_q, int(limit)),
        ).fetchall()
        return [
            {"doc_id": r[0], "source": r[1], "title": r[2], "body": r[3], "bm25": float(r[4])}
            for r in rows
        ]

    def query_triples(
        self,
        subj: Optional[str] = None,
        pred: Optional[str] = None,
        obj: Optional[str] = None,
        limit: int = 50,
    ) -> List[Tuple[str, str, str, str]]:
        clauses: List[str] = []
        params: List[Any] = []
        if subj is not None:
            clauses.append("subj = ?")
            params.append(subj.lower())
        if pred is not None:
            clauses.append("pred = ?")
            params.append(pred.lower())
        if obj is not None:
            clauses.append("obj = ?")
            params.append(obj.lower())
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        params.append(int(limit))
        return list(
            self.conn.execute(
                f"SELECT subj, pred, obj, source FROM triples {where} LIMIT ?",
                params,
            ).fetchall()
        )

    def multihop_path(
        self, start: str, target: str, max_hops: int = 3
    ) -> Optional[List[Tuple[str, str, str]]]:
        """Exact BFS multi-hop path over SPO triples with provenance."""
        s0, tgt = start.lower(), target.lower()
        if s0 == tgt:
            return []
        frontier: List[Tuple[str, List[Tuple[str, str, str]]]] = [(s0, [])]
        visited = {s0}
        for _ in range(max_hops):
            nxt_frontier: List[Tuple[str, List[Tuple[str, str, str]]]] = []
            for cur, path in frontier:
                for s, p, o, _ in self.query_triples(subj=cur, limit=64):
                    new_path = path + [(s, p, o)]
                    if o == tgt:
                        return new_path
                    if o not in visited:
                        visited.add(o)
                        nxt_frontier.append((o, new_path))
            frontier = nxt_frontier
            if not frontier:
                break
        return None

    def close(self) -> None:
        self.conn.close()


# ---------------------------------------------------------------------------
# PRO-LONG / Meta-Harness Raw Execution Trace Ledger
# ---------------------------------------------------------------------------


class RawTraceLedger:
    """Append-only raw execution & failure trace store (never lossy summaries)."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def record(self, event: Dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        row = {"ts": round(time.time(), 4), **event}
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, default=str) + "\n")

    def query(
        self,
        *,
        domain: Optional[str] = None,
        status: Optional[str] = None,
        substring: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        if not self.path.is_file():
            return []
        hits: List[Dict[str, Any]] = []
        sub_low = substring.lower() if substring else None
        with self.path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                if sub_low and sub_low not in line.lower():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if domain is not None and obj.get("domain") != domain:
                    continue
                if status is not None and obj.get("status") != status:
                    continue
                hits.append(obj)
                if len(hits) >= limit:
                    break
        return hits


# ---------------------------------------------------------------------------
# JitRL (ICML 2026): Closed-Form Non-Parametric Advantage Reweighting
# ---------------------------------------------------------------------------


class JitRLAdvantageTable:
    """Closed-form KL-constrained test-time policy optimization (0 gradients).

    Implements z'(s, a) = z(s, a) + beta * A_hat(s, a), where A_hat(s, a) is the
    retrieved return relative to the state-cluster baseline return V_hat(s).
    """

    def __init__(self, beta: float = 1.5, optimism: float = 0.15) -> None:
        self.beta = float(beta)
        self.optimism = float(optimism)
        # state_key -> action_key -> [sum_return, count]
        self._stats: Dict[str, Dict[str, List[float]]] = defaultdict(dict)

    def observe(self, state_key: str, action_key: str, ret: float) -> None:
        bucket = self._stats[state_key].get(action_key)
        if bucket is None:
            self._stats[state_key][action_key] = [float(ret), 1.0]
        else:
            bucket[0] += float(ret)
            bucket[1] += 1.0

    def advantage(self, state_key: str, action_key: str) -> float:
        actions = self._stats.get(state_key)
        if not actions:
            return self.optimism
        tot_r = sum(v[0] for v in actions.values())
        tot_n = sum(v[1] for v in actions.values())
        baseline = tot_r / tot_n if tot_n > 0 else 0.0
        bucket = actions.get(action_key)
        if bucket is None:
            return self.optimism
        q_val = bucket[0] / bucket[1]
        return q_val - baseline

    def cobra_ucb(self, state_key: str, action_key: str, c: float = 0.25) -> float:
        """COBRA-Skills contextual bandit UCB1 bonus for budgeted candidate prioritization."""
        actions = self._stats.get(state_key)
        if not actions:
            return self.optimism
        tot_r = sum(v[0] for v in actions.values())
        tot_n = sum(v[1] for v in actions.values())
        baseline = tot_r / tot_n if tot_n > 0 else 0.0
        bucket = actions.get(action_key)
        if bucket is None:
            return self.optimism + c * math.sqrt(math.log(max(2.0, tot_n + 1.0)))
        q_val = bucket[0] / bucket[1]
        return (q_val - baseline) + c * math.sqrt(math.log(max(2.0, tot_n + 1.0)) / (bucket[1] + 1.0))

    def rerank(
        self,
        state_key: str,
        candidates: Sequence[Tuple[str, float]],
    ) -> List[Tuple[str, float]]:
        """Return candidates sorted by updated logit z' = z + beta * A_hat."""
        scored = [
            (act, float(z) + self.beta * self.advantage(state_key, act))
            for act, z in candidates
        ]
        scored.sort(key=lambda kv: (-kv[1], kv[0]))
        return scored

    def to_dict(self) -> Dict[str, Any]:
        return {
            "beta": self.beta,
            "optimism": self.optimism,
            "stats": {sk: dict(av) for sk, av in self._stats.items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "JitRLAdvantageTable":
        inst = cls(beta=float(data.get("beta", 1.5)), optimism=float(data.get("optimism", 0.15)))
        for sk, av in data.get("stats", {}).items():
            for ak, pair in av.items():
                if isinstance(pair, list) and len(pair) == 2:
                    inst._stats[str(sk)][str(ak)] = [float(pair[0]), float(pair[1])]
        return inst


# ---------------------------------------------------------------------------
# Gentner Structure-Mapping Engine (SME) — Zero-Weight Relational Analogy
# ---------------------------------------------------------------------------


class StructureMappingEngine:
    """Highest-order relational subgraph alignment between base & target graphs.

    Given base relational assertions (e.g. from physics, math proofs, or a prior
    bug-fix commit) and target assertions, aligns identical relational predicates
    with consistent 1-to-1 entity bindings (systematicity weights higher-order
    relations exponentially) and produces candidate analogical inferences.
    """

    @staticmethod
    def _is_expr(x: Any) -> bool:
        return isinstance(x, tuple) and len(x) >= 2 and isinstance(x[0], str)

    @classmethod
    def _order(cls, expr: Any) -> int:
        if not cls._is_expr(expr):
            return 0
        return 1 + max((cls._order(a) for a in expr[1:]), default=0)

    @classmethod
    def _match_expr(
        cls, base: Any, target: Any, mapping: Dict[str, str]
    ) -> Optional[Tuple[Dict[str, str], float]]:
        if cls._is_expr(base) and cls._is_expr(target):
            if base[0] != target[0] or len(base) != len(target):
                return None
            cur = dict(mapping)
            score = float(2 ** cls._order(base))
            for ba, ta in zip(base[1:], target[1:]):
                res = cls._match_expr(ba, ta, cur)
                if res is None:
                    return None
                cur, sub_s = res
                score += sub_s
            return cur, score
        if isinstance(base, str) and isinstance(target, str):
            existing = mapping.get(base)
            if existing is not None:
                return (mapping, 0.5) if existing == target else None
            # Enforce 1-to-1 injectivity
            if target in mapping.values():
                return None
            cur = dict(mapping)
            cur[base] = target
            return cur, 1.0 if base == target else 0.5
        return (mapping, 0.25) if base == target else None

    @classmethod
    def _substitute(cls, expr: Any, mapping: Dict[str, str]) -> Any:
        if cls._is_expr(expr):
            return (expr[0],) + tuple(cls._substitute(a, mapping) for a in expr[1:])
        if isinstance(expr, str):
            return mapping.get(expr, f"?{expr}")
        return expr

    @classmethod
    def align(
        cls,
        base_graph: Sequence[Tuple[Any, ...]],
        target_graph: Sequence[Tuple[Any, ...]],
    ) -> Dict[str, Any]:
        """Align `base_graph` onto `target_graph` and project unmapped inferences."""
        # Collect local match hypotheses sorted by relational order (systematicity)
        hyps: List[Tuple[float, int, int, Dict[str, str]]] = []
        for bi, be in enumerate(base_graph):
            for ti, te in enumerate(target_graph):
                m = cls._match_expr(be, te, {})
                if m is not None:
                    bmap, sc = m
                    hyps.append((sc, bi, ti, bmap))
        hyps.sort(key=lambda h: -h[0])
        if not hyps:
            return {"score": 0.0, "mapping": {}, "matched_pairs": [], "inferences": []}

        # Greedy best-seed consistent merge (fast polynomial global interpretation)
        best_score = 0.0
        best_map: Dict[str, str] = {}
        best_pairs: List[Tuple[int, int]] = []
        for seed in hyps[:16]:
            sc, bi0, ti0, cur_map = seed[0], seed[1], seed[2], dict(seed[3])
            used_b, used_t = {bi0}, {ti0}
            pairs = [(bi0, ti0)]
            for h_sc, bi, ti, h_map in hyps:
                if bi in used_b or ti in used_t:
                    continue
                # Check 1-to-1 consistency
                conflict = False
                inv_cur = {v: k for k, v in cur_map.items()}
                for bk, tv in h_map.items():
                    if bk in cur_map and cur_map[bk] != tv:
                        conflict = True
                        break
                    if tv in inv_cur and inv_cur[tv] != bk:
                        conflict = True
                        break
                if conflict:
                    continue
                cur_map.update(h_map)
                used_b.add(bi)
                used_t.add(ti)
                pairs.append((bi, ti))
                sc += h_sc
            if sc > best_score:
                best_score = sc
                best_map = cur_map
                best_pairs = pairs

        matched_b = {bi for bi, _ in best_pairs}
        target_set = set(target_graph)
        inferences: List[Any] = []
        for bi, be in enumerate(base_graph):
            if bi in matched_b:
                continue
            proj = cls._substitute(be, best_map)
            # Only project inferences whose arguments are grounded in the aligned mapping
            if proj not in target_set and "?" not in repr(proj):
                inferences.append(proj)
        return {
            "score": round(best_score, 3),
            "mapping": best_map,
            "matched_pairs": best_pairs,
            "inferences": inferences,
        }


# ---------------------------------------------------------------------------
# Phase B C11 Wrappers: 10k-bit HDC, Flat SSA E-Graph Congruence, ObsEquiv Dedup
# ---------------------------------------------------------------------------


def hdc_bind_words(a: Sequence[int], b: Sequence[int]) -> List[int]:
    """XOR-bind two equal-length 64-bit word vectors (e.g. 160 words = 10,240 bits)."""
    n = min(len(a), len(b))
    if n <= 0:
        return []
    lib = get_fast_c_lib()
    if lib is not None:
        ca = (ctypes.c_uint64 * n)(*(int(x) & 0xFFFFFFFFFFFFFFFF for x in a[:n]))
        cb = (ctypes.c_uint64 * n)(*(int(x) & 0xFFFFFFFFFFFFFFFF for x in b[:n]))
        co = (ctypes.c_uint64 * n)()
        lib.hdc_bind_words(ca, cb, n, co)
        return [int(co[i]) for i in range(n)]
    return [(int(a[i]) ^ int(b[i])) & 0xFFFFFFFFFFFFFFFF for i in range(n)]


def hdc_batch_topk(
    query: Sequence[int],
    corpus: Sequence[Sequence[int]],
    k: int = 5,
) -> List[Tuple[int, int]]:
    """Return top-k `(index, hamming_distance)` pairs over 64-bit word hypervectors."""
    n_items = len(corpus)
    n_words = len(query)
    if n_items == 0 or n_words == 0 or k <= 0:
        return []
    k_eff = min(int(k), n_items)
    lib = get_fast_c_lib()
    if lib is not None:
        cq = (ctypes.c_uint64 * n_words)(*(int(x) & 0xFFFFFFFFFFFFFFFF for x in query))
        cc = (ctypes.c_uint64 * (n_items * n_words))()
        idx = 0
        for row in corpus:
            for w in range(n_words):
                cc[idx] = int(row[w]) & 0xFFFFFFFFFFFFFFFF if w < len(row) else 0
                idx += 1
        oidx = (ctypes.c_int32 * k_eff)()
        odist = (ctypes.c_int32 * k_eff)()
        got = int(lib.hdc_batch_topk(cq, cc, n_items, n_words, k_eff, oidx, odist))
        return [(int(oidx[j]), int(odist[j])) for j in range(got) if oidx[j] >= 0]
    scored = []
    for i, row in enumerate(corpus):
        d = sum((int(query[w]) ^ int(row[w] if w < len(row) else 0)).bit_count() for w in range(n_words))
        scored.append((d, i))
    scored.sort()
    return [(i, d) for d, i in scored[:k_eff]]


def egraph_congruence_closure(
    enodes: Sequence[Tuple[int, int, int]],
    unions: Sequence[Tuple[int, int]] = (),
) -> Dict[str, Any]:
    """Run C11 union-find + congruence closure over `(op_id, arg0, arg1)` E-nodes."""
    n = len(enodes)
    if n == 0:
        return {"parents": [], "classes": 0, "merges": 0, "c11": False}
    lib = get_fast_c_lib()
    if lib is not None:
        parent = (ctypes.c_int32 * n)(*range(n))
        op = (ctypes.c_int32 * n)(*(int(e[0]) for e in enodes))
        a0 = (ctypes.c_int32 * n)(*(int(e[1]) for e in enodes))
        a1 = (ctypes.c_int32 * n)(*(int(e[2]) for e in enodes))
        merges = 0
        if unions:
            up = (ctypes.c_int32 * (2 * len(unions)))()
            for ui, (x, y) in enumerate(unions):
                up[2 * ui] = int(x)
                up[2 * ui + 1] = int(y)
            merges += max(0, int(lib.egraph_uf_batch_union(parent, n, up, len(unions))))
        cm = int(lib.egraph_congruence_closure(parent, op, a0, a1, n))
        if cm >= 0:
            merges += cm
            p_list = [int(parent[i]) for i in range(n)]
            return {"parents": p_list, "classes": len(set(p_list)), "merges": merges, "c11": True}
    # Pure-Python fallback
    par = list(range(n))

    def _find(x: int) -> int:
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    def _union(x: int, y: int) -> int:
        rx, ry = _find(x), _find(y)
        if rx == ry:
            return 0
        if rx < ry:
            par[ry] = rx
        else:
            par[rx] = ry
        return 1

    merges = sum(_union(x, y) for x, y in unions if 0 <= x < n and 0 <= y < n)
    while True:
        seen: Dict[Tuple[int, int, int], int] = {}
        pm = 0
        for i, (o, x, y) in enumerate(enodes):
            key = (o, _find(x) if 0 <= x < n else x, _find(y) if 0 <= y < n else y)
            if key in seen:
                pm += _union(seen[key], i)
            else:
                seen[key] = i
        merges += pm
        if pm == 0:
            break
    p_list = [_find(i) for i in range(n)]
    return {"parents": p_list, "classes": len(set(p_list)), "merges": merges, "c11": False}


def obsequiv_dedup_hashes(hashes: Sequence[int]) -> List[int]:
    """Return indices of first occurrences of unique 64-bit ObsEquiv trace hashes."""
    n = len(hashes)
    if n == 0:
        return []
    lib = get_fast_c_lib()
    if lib is not None:
        ch = (ctypes.c_uint64 * n)(*(int(h) & 0xFFFFFFFFFFFFFFFF for h in hashes))
        keep = (ctypes.c_int32 * n)()
        cnt = int(lib.obsequiv_dedup_hashes(ch, n, keep))
        if cnt >= 0:
            return [int(keep[i]) for i in range(cnt)]
    seen: set[int] = set()
    out: List[int] = []
    for i, h in enumerate(hashes):
        hv = int(h) & 0xFFFFFFFFFFFFFFFF
        if hv not in seen:
            seen.add(hv)
            out.append(i)
    return out


# ---------------------------------------------------------------------------
# Phase C/D: HyperSkill + KEEL Dual-Memory Claim Lifecycle (arXiv:2608.16114 & 2610.34043)
# ---------------------------------------------------------------------------


class HyperSkillMemory:
    """Hypergraph experiential skill memory + KEEL claim-level Expertise & Lessons.

    Implements dual-path retrieval (subtask-token + trajectory-level) with
    co-occurrence skill ranking, quality-weighted pruning/merging, and KEEL
    corrective lessons (`support`, `contradict`, `replace`, `retire` with
    evidence provenance hashes).
    """

    def __init__(self, *, beta: float = 0.7, min_retrievals: int = 3, prune_tau: float = 0.2) -> None:
        self.beta = float(beta)
        self.min_retrievals = int(min_retrievals)
        self.prune_tau = float(prune_tau)
        self.skills: Dict[str, Dict[str, Any]] = {}
        self.lessons: Dict[str, Dict[str, Any]] = {}
        self.hyperedges: List[Dict[str, Any]] = []

    @staticmethod
    def _toks(text: str) -> set[str]:
        return {t for t in re.findall(r"[a-zA-Z0-9_]{2,}", str(text).lower())}

    def record_trajectory(
        self,
        goal: str,
        subtasks: Sequence[str],
        skills_used: Sequence[str],
        *,
        success: bool,
        efficiency: float = 1.0,
        macro_ast: str = "",
        evidence_hash: str = "",
    ) -> Dict[str, Any]:
        eff = max(0.0, min(1.0, float(efficiency)))
        rew = self.beta * (1.0 if success else 0.0) + (1.0 - self.beta) * eff
        edge = {
            "goal": str(goal),
            "goal_toks": self._toks(goal) | set().union(*(self._toks(st) for st in subtasks)) if subtasks else self._toks(goal),
            "subtasks": [str(s) for s in subtasks],
            "skills": [str(s) for s in skills_used],
            "success": bool(success),
            "utility": round(rew, 4),
            "evidence_hash": str(evidence_hash),
        }
        self.hyperedges.append(edge)
        for sk in skills_used:
            sk_s = str(sk)
            rec = self.skills.setdefault(
                sk_s,
                {
                    "skill_id": sk_s,
                    "uses": 0,
                    "retrievals": 0,
                    "successes": 0,
                    "supports": 0,
                    "contradictions": 0,
                    "status": "active",
                    "utility_sum": 0.0,
                    "utility": 0.5,
                    "macro_ast": macro_ast,
                    "provenance": [],
                },
            )
            rec["uses"] += 1
            if success:
                rec["successes"] += 1
                rec["supports"] += 1
            else:
                rec["contradictions"] += 1
            rec["utility_sum"] += rew
            rec["utility"] = round(rec["utility_sum"] / max(1, rec["uses"]), 4)
            if evidence_hash and evidence_hash not in rec["provenance"]:
                rec["provenance"].append(str(evidence_hash))
            if macro_ast and not rec["macro_ast"]:
                rec["macro_ast"] = macro_ast
        return {"edges": len(self.hyperedges), "skills": len(self.skills), "trajectory_utility": edge["utility"]}

    def record_lesson(
        self,
        lesson_id: str,
        failure_sig: str,
        violated_invariant: str,
        recovery_action: str,
        *,
        evidence_hash: str = "",
        tags: Sequence[str] = (),
    ) -> Dict[str, Any]:
        """Record a KEEL corrective lesson (mistake -> invariant -> recovery) with provenance."""
        lid = str(lesson_id)
        toks = self._toks(failure_sig) | self._toks(violated_invariant) | {str(t).lower() for t in tags}
        rec = self.lessons.get(lid)
        if rec is None:
            rec = {
                "lesson_id": lid,
                "failure_sig": str(failure_sig),
                "violated_invariant": str(violated_invariant),
                "recovery_action": str(recovery_action),
                "tokens": toks,
                "supports": 1,
                "contradictions": 0,
                "status": "active",
                "replaced_by": "",
                "provenance": [str(evidence_hash)] if evidence_hash else [],
            }
            self.lessons[lid] = rec
        else:
            rec["supports"] += 1
            rec["tokens"] |= toks
            if recovery_action:
                rec["recovery_action"] = str(recovery_action)
            if evidence_hash and evidence_hash not in rec["provenance"]:
                rec["provenance"].append(str(evidence_hash))
        return {"lesson_id": lid, "status": rec["status"], "supports": rec["supports"]}

    def support_claim(self, claim_id: str, evidence_hash: str = "") -> Dict[str, Any]:
        """KEEL claim support update across skills or lessons."""
        cid = str(claim_id)
        target = self.skills.get(cid) or self.lessons.get(cid)
        if target is None:
            return {"found": False, "claim_id": cid}
        target["supports"] = int(target.get("supports", 0)) + 1
        if "utility_sum" in target:
            target["uses"] = int(target.get("uses", 0)) + 1
            target["successes"] = int(target.get("successes", 0)) + 1
            target["utility_sum"] += 1.0
            target["utility"] = round(target["utility_sum"] / max(1, target["uses"]), 4)
        if evidence_hash and evidence_hash not in target.get("provenance", []):
            target.setdefault("provenance", []).append(str(evidence_hash))
        return {"found": True, "claim_id": cid, "supports": target["supports"], "status": target.get("status", "active")}

    def contradict_claim(self, claim_id: str, counterexample_hash: str = "") -> Dict[str, Any]:
        """KEEL claim contradiction & automatic retirement when contradicted."""
        cid = str(claim_id)
        target = self.skills.get(cid) or self.lessons.get(cid)
        if target is None:
            return {"found": False, "claim_id": cid}
        target["contradictions"] = int(target.get("contradictions", 0)) + 1
        if "utility_sum" in target:
            target["uses"] = int(target.get("uses", 0)) + 1
            target["utility"] = round(target["utility_sum"] / max(1, target["uses"]), 4)
        if counterexample_hash:
            target.setdefault("provenance", []).append(f"contradict:{counterexample_hash}")
        if target["contradictions"] > int(target.get("supports", 0)):
            target["status"] = "retired"
        return {
            "found": True,
            "claim_id": cid,
            "contradictions": target["contradictions"],
            "status": target.get("status", "active"),
        }

    def replace_claim(
        self,
        old_id: str,
        new_id: str,
        *,
        recovery_action: str = "",
        failure_sig: str = "",
        violated_invariant: str = "",
        evidence_hash: str = "",
    ) -> Dict[str, Any]:
        """KEEL claim replacement: retire `old_id` with explicit pointer to `new_id`."""
        oid, nid = str(old_id), str(new_id)
        if oid in self.lessons:
            self.lessons[oid]["status"] = "replaced"
            self.lessons[oid]["replaced_by"] = nid
        elif oid in self.skills:
            self.skills[oid]["status"] = "replaced"
            self.skills[oid]["replaced_by"] = nid
        if failure_sig or recovery_action:
            self.record_lesson(
                nid,
                failure_sig or oid,
                violated_invariant or "superseded_claim",
                recovery_action or nid,
                evidence_hash=evidence_hash,
            )
        return {"old_id": oid, "new_id": nid, "status": "replaced"}

    def retrieve(self, query: str, subtasks: Sequence[str] = (), top_k: int = 5) -> List[Dict[str, Any]]:
        qtoks = self._toks(query) | (set().union(*(self._toks(s) for s in subtasks)) if subtasks else set())
        if not qtoks or not self.hyperedges:
            return []
        co_scores: Dict[str, float] = defaultdict(float)
        for edge in self.hyperedges:
            etoks = edge["goal_toks"]
            if not etoks:
                continue
            jacc = len(qtoks & etoks) / max(1, len(qtoks | etoks))
            if jacc <= 0.0:
                continue
            sub_match = 0.0
            if subtasks and edge["subtasks"]:
                st_q = set().union(*(self._toks(s) for s in subtasks))
                st_e = set().union(*(self._toks(s) for s in edge["subtasks"]))
                sub_match = len(st_q & st_e) / max(1, len(st_q | st_e))
            w = (0.6 * jacc + 0.4 * sub_match) * (0.2 + float(edge["utility"]))
            for sk in edge["skills"]:
                rec = self.skills.get(sk)
                if rec is not None and rec.get("status", "active") == "active":
                    co_scores[sk] += w * (0.5 + float(rec["utility"]))
        ranked = sorted(co_scores.items(), key=lambda kv: (-kv[1], kv[0]))[: max(1, int(top_k))]
        out: List[Dict[str, Any]] = []
        for sk, sc in ranked:
            self.skills[sk]["retrievals"] += 1
            out.append({"skill_id": sk, "score": round(sc, 4), "utility": self.skills[sk]["utility"], "macro_ast": self.skills[sk]["macro_ast"]})
        return out

    def retrieve_with_lessons(self, query: str, subtasks: Sequence[str] = (), top_k: int = 5) -> Dict[str, Any]:
        """Return both ranked active Expertise skills and active KEEL corrective Lessons."""
        expertise = self.retrieve(query, subtasks, top_k=top_k)
        qtoks = self._toks(query) | (set().union(*(self._toks(s) for s in subtasks)) if subtasks else set())
        lesson_hits: List[Tuple[float, Dict[str, Any]]] = []
        for lid, lrec in self.lessons.items():
            if lrec.get("status", "active") != "active":
                continue
            ltoks = lrec.get("tokens") or set()
            if not ltoks or not qtoks:
                continue
            ov = len(qtoks & ltoks) / max(1, len(qtoks | ltoks))
            if ov > 0.0:
                conf = (1.0 + lrec.get("supports", 1)) / (1.0 + lrec.get("contradictions", 0))
                lesson_hits.append((ov * conf, lrec))
        lesson_hits.sort(key=lambda x: (-x[0], x[1]["lesson_id"]))
        return {
            "expertise": expertise,
            "lessons": [
                {
                    "lesson_id": rec["lesson_id"],
                    "score": round(sc, 4),
                    "violated_invariant": rec["violated_invariant"],
                    "recovery_action": rec["recovery_action"],
                    "supports": rec["supports"],
                    "contradictions": rec["contradictions"],
                }
                for sc, rec in lesson_hits[: max(1, int(top_k))]
            ],
        }

    def maintain(self) -> Dict[str, int]:
        """Prune consistently failing/contradicted skills & lessons and merge duplicate macro AST skills."""
        to_prune = [
            sk
            for sk, rec in self.skills.items()
            if rec.get("status") in ("retired", "replaced")
            or (rec["retrievals"] >= self.min_retrievals and rec["utility"] < self.prune_tau)
        ]
        for sk in to_prune:
            del self.skills[sk]
        retired_lessons = [
            lid for lid, rec in self.lessons.items() if rec.get("status") in ("retired", "replaced")
        ]
        for lid in retired_lessons:
            del self.lessons[lid]
        # Merge skills with identical non-empty macro_ast keeping highest utility
        by_macro: Dict[str, str] = {}
        merged = 0
        for sk in sorted(list(self.skills.keys()), key=lambda s: -self.skills[s]["utility"]):
            mast = self.skills[sk].get("macro_ast") or ""
            if not mast:
                continue
            if mast in by_macro:
                keeper = by_macro[mast]
                self.skills[keeper]["uses"] += self.skills[sk]["uses"]
                self.skills[keeper]["successes"] += self.skills[sk]["successes"]
                del self.skills[sk]
                merged += 1
            else:
                by_macro[mast] = sk
        return {
            "pruned": len(to_prune),
            "retired_lessons": len(retired_lessons),
            "merged": merged,
            "remaining_skills": len(self.skills),
            "remaining_lessons": len(self.lessons),
        }


# ---------------------------------------------------------------------------
# OSWorld 2.1 Zero-Model Deterministic 5x7 Bitmap Glyph OCR & C11 Patch Matcher
# ---------------------------------------------------------------------------

_FONT_5X7: Dict[str, Tuple[int, ...]] = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1C, 0x12, 0x11, 0x11, 0x11, 0x12, 0x1C),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    "X": (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F),
    "3": (0x1E, 0x01, 0x01, 0x0E, 0x01, 0x01, 0x1E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x0E, 0x10, 0x1E, 0x11, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x01, 0x0E),
    " ": (0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00),
}


def rasterize_text_5x7(
    text: str,
    *,
    scale: int = 1,
    fg: int = 255,
    bg: int = 0,
) -> Tuple[bytes, int, int]:
    """Render ASCII text into an 8-bit grayscale bitmap template `(bytes, tw, th)`."""
    s = max(1, min(4, int(scale)))
    chars = [ch.upper() for ch in str(text or "") if ch.upper() in _FONT_5X7]
    if not chars:
        return b"", 0, 0
    gw = len(chars) * 6 - 1
    gh = 7
    tw, th = gw * s, gh * s
    buf = bytearray([bg] * (tw * th))
    for ci, ch in enumerate(chars):
        rows = _FONT_5X7[ch]
        ox = ci * 6
        for ry in range(7):
            bits = rows[ry]
            for rx in range(5):
                if (bits >> (4 - rx)) & 1:
                    for sy in range(s):
                        row_off = (ry * s + sy) * tw
                        for sx in range(s):
                            buf[row_off + (ox + rx) * s + sx] = fg
    return bytes(buf), tw, th


def _bilinear_resample_gray(
    gray: Sequence[int],
    w: int,
    h: int,
    x0: int,
    y0: int,
    cw: int,
    ch: int,
    tw: int,
    th: int,
) -> bytearray:
    """Fast integer-friendly bilinear crop normalization to `(tw, th)` for anti-aliased fonts."""
    out = bytearray(tw * th)
    if cw <= 0 or ch <= 0 or tw <= 0 or th <= 0:
        return out
    pmin, pmax = 255, 0
    raw = [0] * (tw * th)
    for ty in range(th):
        sy_f = y0 + (ty + 0.5) * ch / float(th) - 0.5
        sy0 = max(0, min(h - 1, int(sy_f)))
        sy1 = max(0, min(h - 1, sy0 + 1))
        fy = max(0.0, min(1.0, sy_f - sy0))
        for tx in range(tw):
            sx_f = x0 + (tx + 0.5) * cw / float(tw) - 0.5
            sx0 = max(0, min(w - 1, int(sx_f)))
            sx1 = max(0, min(w - 1, sx0 + 1))
            fx = max(0.0, min(1.0, sx_f - sx0))
            v00 = gray[sy0 * w + sx0]
            v10 = gray[sy0 * w + sx1]
            v01 = gray[sy1 * w + sx0]
            v11 = gray[sy1 * w + sx1]
            val = int(round((1.0 - fy) * ((1.0 - fx) * v00 + fx * v10) + fy * ((1.0 - fx) * v01 + fx * v11)))
            raw[ty * tw + tx] = val
            if val < pmin:
                pmin = val
            if val > pmax:
                pmax = val
    span = pmax - pmin
    if span >= 18:
        for i, val in enumerate(raw):
            out[i] = ((val - pmin) * 255) // span
    return out


def osworld_match_text_regions(
    rgb_grid: Sequence[Sequence[Tuple[int, int, int]]],
    query_tokens: Sequence[str],
    *,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
    top_k: int = 3,
) -> List[Dict[str, Any]]:
    """Locate rendered or anti-aliased text labels in RGB grids via C11 SAD + contrast-normalized coarse-to-fine OCR."""
    h = len(rgb_grid)
    w = len(rgb_grid[0]) if h else 0
    if h < 7 or w < 5 or not query_tokens:
        return []
    gray = bytearray(h * w)
    inv_gray = bytearray(h * w)
    flat_rgb = bytearray(h * w * 3)
    for y, row in enumerate(rgb_grid):
        off = y * w
        for x, (r, g, b) in enumerate(row):
            ri, gi, bi = int(r) & 0xFF, int(g) & 0xFF, int(b) & 0xFF
            lum = (299 * ri + 587 * gi + 114 * bi) // 1000
            gray[off + x] = lum & 0xFF
            inv_gray[off + x] = (255 - lum) & 0xFF
            p = (off + x) * 3
            flat_rgb[p] = ri
            flat_rgb[p + 1] = gi
            flat_rgb[p + 2] = bi

    lib = get_fast_c_lib()
    hits: List[Dict[str, Any]] = []
    img_buf = (ctypes.c_uint8 * (h * w)).from_buffer_copy(gray) if lib is not None else None
    inv_buf = (ctypes.c_uint8 * (h * w)).from_buffer_copy(inv_gray) if lib is not None else None

    # Coarse CC-box proposals for non-integer font scales (`GUI-Lens` style widget/text priming)
    cc_boxes: List[Tuple[int, int, int, int]] = []
    try:
        bg_rgb = tuple(int(v) for v in rgb_grid[0][0])
        _, stats, _ = fast_segment_rgb_cc(bytes(flat_rgb), h, w, quant_step=24, bg_rgb=(bg_rgb[0], bg_rgb[1], bg_rgb[2]), max_objs=256)
        for st in stats:
            bw = int(st["max_c"]) - int(st["min_c"]) + 1
            bh = int(st["max_r"]) - int(st["min_r"]) + 1
            if bw >= 8 and 5 <= bh <= max(28, h // 2):
                cc_boxes.append((int(st["min_c"]), int(st["min_r"]), bw, bh))
    except Exception:
        pass

    for tok in query_tokens:
        clean = "".join(c for c in str(tok).upper() if c in _FONT_5X7)
        if len(clean) < 2:
            continue
        for sc in (1, 2, 3):
            tmpl_b, tw, th = rasterize_text_5x7(clean, scale=sc, fg=255, bg=0)
            if tw <= 0 or th <= 0 or tw > w or th > h:
                continue
            area = tw * th
            if lib is not None and img_buf is not None and inv_buf is not None:
                t_buf = (ctypes.c_uint8 * area).from_buffer_copy(tmpl_b)
                oxy = (ctypes.c_int32 * 4)()
                osad = (ctypes.c_int32 * 2)()
                for polarity, gbuf in (("light_on_dark", img_buf), ("dark_on_light", inv_buf)):
                    # Exact pixel SAD pass
                    got = int(lib.osworld_patch_sad_topk(gbuf, w, h, t_buf, tw, th, 1, 1, oxy, osad))
                    if got > 0 and oxy[0] >= 0:
                        norm_err = osad[0] / float(255 * area)
                        if norm_err <= 0.36:
                            cx = oxy[0] + tw * 0.5
                            cy = oxy[1] + th * 0.5
                            hits.append({
                                "token": clean,
                                "scale": sc,
                                "polarity": polarity,
                                "mode": "exact_sad",
                                "score": round(1.0 - norm_err, 4),
                                "screen_x": int(round(cx * scale_x)),
                                "screen_y": int(round(cy * scale_y)),
                                "bbox": (int(oxy[0]), int(oxy[1]), int(oxy[0] + tw), int(oxy[1] + th)),
                            })
                    # Contrast-normalized anti-aliased pass (arbitrary fg/bg intensity)
                    got_n = int(lib.osworld_patch_norm_topk(gbuf, w, h, t_buf, tw, th, 1, 1, oxy, osad))
                    if got_n > 0 and oxy[0] >= 0:
                        norm_err = osad[0] / float(255 * area)
                        if norm_err <= 0.38:
                            cx = oxy[0] + tw * 0.5
                            cy = oxy[1] + th * 0.5
                            hits.append({
                                "token": clean,
                                "scale": sc,
                                "polarity": polarity,
                                "mode": "norm_aa_sad",
                                "score": round(1.0 - norm_err, 4),
                                "screen_x": int(round(cx * scale_x)),
                                "screen_y": int(round(cy * scale_y)),
                                "bbox": (int(oxy[0]), int(oxy[1]), int(oxy[0] + tw), int(oxy[1] + th)),
                            })
        # Coarse-to-fine CC-box rescaled OCR for non-integer / arbitrary anti-aliased font sizes
        if cc_boxes:
            tmpl1_b, tw1, th1 = rasterize_text_5x7(clean, scale=1, fg=255, bg=0)
            if tw1 > 0 and th1 > 0:
                t1_bytes = tmpl1_b
                area1 = tw1 * th1
                aspect_t = tw1 / float(th1)
                for bx, by, bw, bh in cc_boxes[:48]:
                    aspect_b = bw / float(bh)
                    if not (0.65 * aspect_t <= aspect_b <= 1.55 * aspect_t):
                        continue
                    for polarity, gsrc in (("light_on_dark", gray), ("dark_on_light", inv_gray)):
                        resamp = _bilinear_resample_gray(gsrc, w, h, bx, by, bw, bh, tw1, th1)
                        sad_c = sum(abs(int(resamp[i]) - int(t1_bytes[i])) for i in range(area1))
                        norm_err = sad_c / float(255 * area1)
                        if norm_err <= 0.36:
                            cx = bx + bw * 0.5
                            cy = by + bh * 0.5
                            hits.append({
                                "token": clean,
                                "scale": round(bh / float(th1), 2),
                                "polarity": polarity,
                                "mode": "cc_bilinear_coarse_to_fine",
                                "score": round(1.0 - norm_err, 4),
                                "screen_x": int(round(cx * scale_x)),
                                "screen_y": int(round(cy * scale_y)),
                                "bbox": (bx, by, bx + bw, by + bh),
                            })
    hits.sort(key=lambda d: (-d["score"], -len(d["token"])))
    # Deduplicate overlapping bboxes for the same token keeping highest confidence
    dedup: List[Dict[str, Any]] = []
    for h_item in hits:
        if any(
            d["token"] == h_item["token"]
            and abs(d["screen_x"] - h_item["screen_x"]) <= 4
            and abs(d["screen_y"] - h_item["screen_y"]) <= 4
            for d in dedup
        ):
            continue
        dedup.append(h_item)
        if len(dedup) >= max(1, int(top_k)):
            break
    return dedup


_ICON_TEMPLATES_9X9: Dict[str, Tuple[str, ...]] = {
    "close": (
        "#.......#",
        ".#.....#.",
        "..#...#..",
        "...#.#...",
        "....#....",
        "...#.#...",
        "..#...#..",
        ".#.....#.",
        "#.......#",
    ),
    "add": (
        "....#....",
        "....#....",
        "....#....",
        "....#....",
        "#########",
        "....#....",
        "....#....",
        "....#....",
        "....#....",
    ),
    "play": (
        ".#.......",
        ".###.....",
        ".#####...",
        ".#######.",
        ".########",
        ".#######.",
        ".#####...",
        ".###.....",
        ".#.......",
    ),
    "search": (
        "..####...",
        ".#....#..",
        "#......#.",
        "#......#.",
        ".#....#..",
        "..####...",
        ".....##..",
        "......##.",
        ".......##",
    ),
    "back": (
        "....#....",
        "...##....",
        "..###....",
        ".####....",
        "#########",
        ".####....",
        "..###....",
        "...##....",
        "....#....",
    ),
    "next": (
        "....#....",
        "....##...",
        "....###..",
        "....####.",
        "#########",
        "....####.",
        "....###..",
        "....##...",
        "....#....",
    ),
    "menu": (
        "#########",
        ".........",
        ".........",
        "#########",
        ".........",
        ".........",
        "#########",
        ".........",
        ".........",
    ),
}


def osworld_match_icon_regions(
    rgb_grid: Sequence[Sequence[Tuple[int, int, int]]],
    instruction: str,
    *,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
    top_k: int = 3,
) -> List[Dict[str, Any]]:
    """Locate label-free desktop icons via C11 Sobel edge-magnitude template matching."""
    h = len(rgb_grid)
    w = len(rgb_grid[0]) if h else 0
    if h < 11 or w < 11 or not instruction:
        return []
    ilow = instruction.lower()
    alias_map = {
        "close": ("close", "dismiss", "exit", "cancel", "cross", "x button"),
        "add": ("add", "new", "create", "plus", "+"),
        "play": ("play", "start", "run", "resume"),
        "search": ("search", "find", "magnify", "lookup"),
        "back": ("back", "previous", "prev", "undo"),
        "next": ("next", "forward", "continue"),
        "menu": ("menu", "hamburger", "more", "options"),
    }
    targets = [k for k, words in alias_map.items() if any(wd in ilow for wd in words)]
    if not targets:
        return []
    lib = get_fast_c_lib()
    if lib is None or not hasattr(lib, "osworld_patch_edge_topk"):
        return []
    gray = bytearray(h * w)
    for y, row in enumerate(rgb_grid):
        off = y * w
        for x, (r, g, b) in enumerate(row):
            gray[off + x] = ((299 * int(r) + 587 * int(g) + 114 * int(b)) // 1000) & 0xFF
    img_buf = (ctypes.c_uint8 * (h * w)).from_buffer_copy(gray)
    hits: List[Dict[str, Any]] = []
    for icon_name in targets:
        pat = _ICON_TEMPLATES_9X9[icon_name]
        th, tw = len(pat), len(pat[0])
        # Compute identical Sobel edge magnitude on padded pattern so edges align 1:1 on center!
        pw, ph = tw + 2, th + 2
        p_gray = [[240 if (1 <= r <= th and 1 <= c <= tw and pat[r - 1][c - 1] == "#") else 20 for c in range(pw)] for r in range(ph)]
        edge_vals: List[int] = []
        for r in range(1, th + 1):
            for c in range(1, tw + 1):
                gx = -p_gray[r - 1][c - 1] + p_gray[r - 1][c + 1] - 2 * p_gray[r][c - 1] + 2 * p_gray[r][c + 1] - p_gray[r + 1][c - 1] + p_gray[r + 1][c + 1]
                gy = -p_gray[r - 1][c - 1] - 2 * p_gray[r - 1][c] - p_gray[r - 1][c + 1] + p_gray[r + 1][c - 1] + 2 * p_gray[r + 1][c] + p_gray[r + 1][c + 1]
                mag = min(255, (abs(gx) + abs(gy)) // 4)
                edge_vals.append(mag)
        t_edge = (ctypes.c_uint8 * (tw * th))(*edge_vals)
        oxy = (ctypes.c_int32 * 4)()
        osad = (ctypes.c_int32 * 2)()
        got = int(lib.osworld_patch_edge_topk(img_buf, w, h, t_edge, tw, th, 1, 1, oxy, osad))
        if got > 0 and oxy[0] >= 0:
            norm_err = osad[0] / float(max(1, sum(edge_vals)))
            if norm_err <= 0.45:
                cx = oxy[0] + tw * 0.5
                cy = oxy[1] + th * 0.5
                hits.append({
                    "icon": icon_name,
                    "score": round(max(0.0, 1.0 - norm_err), 4),
                    "screen_x": int(round(cx * scale_x)),
                    "screen_y": int(round(cy * scale_y)),
                    "bbox": (int(oxy[0]), int(oxy[1]), int(oxy[0] + tw), int(oxy[1] + th)),
                })
    hits.sort(key=lambda d: -d["score"])
    return hits[: max(1, int(top_k))]


def canon_py_tokens_hash64(src: str) -> int:
    """C11 single-pass Python lexical-canonical hash (strips comments, whitespace, trailing commas)."""
    if not src:
        return 0
    raw = src.encode("utf-8", errors="ignore")
    lib = get_fast_c_lib()
    if lib is not None and hasattr(lib, "canon_py_tokens_hash64"):
        return int(lib.canon_py_tokens_hash64(raw, len(raw)))
    norm = re.sub(r"#[^\n]*", "", src)
    norm = re.sub(r"\s+", " ", norm).strip()
    return int.from_bytes(hashlib.blake2b(norm.encode("utf-8"), digest_size=8).digest(), "little")


def batch_canon_py_dedup(sources: Sequence[str]) -> Tuple[List[int], List[int]]:
    """Deduplicate Python candidate sources via C11 canonical token hashing.

    Returns `(keep_indices, hashes)`.
    """
    n = len(sources)
    if n == 0:
        return [], []
    lib = get_fast_c_lib()
    if lib is not None and hasattr(lib, "batch_canon_py_dedup"):
        parts = [s.encode("utf-8", errors="ignore") for s in sources]
        concat = b"".join(parts)
        offs = (ctypes.c_int32 * n)()
        lens = (ctypes.c_int32 * n)()
        cur = 0
        for i, b in enumerate(parts):
            offs[i] = cur
            lens[i] = len(b)
            cur += len(b)
        hashes_buf = (ctypes.c_uint64 * n)()
        keep_buf = (ctypes.c_int32 * n)()
        k = int(lib.batch_canon_py_dedup(concat, offs, lens, n, hashes_buf, keep_buf))
        return [int(keep_buf[i]) for i in range(k)], [int(hashes_buf[i]) for i in range(n)]
    hashes = [canon_py_tokens_hash64(s) for s in sources]
    seen: set[int] = set()
    keep: List[int] = []
    for i, h in enumerate(hashes):
        if h not in seen:
            seen.add(h)
            keep.append(i)
    return keep, hashes


def batch_ast_subtree_canon_dedup(
    subtree_hashes: Sequence[int],
    spans: Optional[Sequence[Tuple[int, int]]] = None,
) -> List[int]:
    """Deduplicate canonicalized AST subtree hashes (with optional spans) in C11."""
    n = len(subtree_hashes)
    if n == 0:
        return []
    lib = get_fast_c_lib()
    if lib is not None and hasattr(lib, "batch_ast_subtree_canon_dedup"):
        h_arr = (ctypes.c_uint64 * n)(*(int(x) & 0xFFFFFFFFFFFFFFFF for x in subtree_hashes))
        sp_arr = None
        if spans is not None and len(spans) == n:
            sp_arr = (ctypes.c_int32 * (n * 2))()
            for i, (lo, hi) in enumerate(spans):
                sp_arr[2 * i] = int(lo)
                sp_arr[2 * i + 1] = int(hi)
        keep_buf = (ctypes.c_int32 * n)()
        k = int(lib.batch_ast_subtree_canon_dedup(h_arr, sp_arr, n, keep_buf))
        return [int(keep_buf[i]) for i in range(k)]
    seen: set[Tuple[int, Optional[Tuple[int, int]]]] = set()
    keep: List[int] = []
    for i, h in enumerate(subtree_hashes):
        key = (int(h), tuple(spans[i]) if spans is not None else None)
        if key not in seen:
            seen.add(key)
            keep.append(i)
    return keep




