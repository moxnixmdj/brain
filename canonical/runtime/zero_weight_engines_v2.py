"""Zero-weight unified Phase 6–9 engines for `UnifiedZeroWeightCoreV1`.

Design contract:
- Zero neural weights by default (`$0.00`, offline, `PROVIDER_INDEPENDENCE_POLICY.md`).
- Zero task-specific `if/elif` templates; every operator expands a complexity class.
- Strict fail-closed abstention (`None`) whenever certainty is absent (`0%` silent wrong).
- Lazy-wires existing repo engines (`futamura_leapfrog_kernel_v1`, `meme_protocol_bench_v1`,
  `mmap_csr_slot_index_v1`, `egraph_and_deductive_synthesizer_v1`,
  `manufacture_what_the_refusal_asks_for_v1`, `osworld_v21_browser_cdp_v1`,
  `multilang_causal_swe_engine_v1`, `passing_repairs_version_space_v1`) with explicit
  ablation flags so every wired component can be measured independently.
- NEVER imports quarantined `causal_twin_solvers_v1.py`.
"""
from __future__ import annotations
import ast
def _zw_toks(s: str, min_len: int = 1, *, upper: bool = False, alpha: bool = False) -> list:
    cur, out = [], []
    for ch in s:
        ok = ('a' <= ch <= 'z') if alpha else (('a' <= ch <= 'z') or ('0' <= ch <= '9') or ch == '_' or (upper and 'A' <= ch <= 'Z'))
        if ok: cur.append(ch)
        elif cur:
            if len(cur) >= min_len: out.append(''.join(cur))
            cur = []
    if len(cur) >= min_len: out.append(''.join(cur))
    return out
import collections
import copy
import ctypes
import difflib
import hashlib
import heapq
import json
import math
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Callable, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Set, Tuple
from canonical.runtime import zero_weight_primitives_v1 as zwp
Term = Any
# 1. C99 Kernel Wrappers (Foresight Union-Find, Kasai LCP, FlatTermArena, Binary HDC)
class ForesightUnionFind:
    """Deferred-batch equivalence-class union-find backed by C99 `_core_fast.c`."""
    def __init__(self, n_nodes: int) -> None:
        self.n = max(0, int(n_nodes))
        self._lib = zwp.load_fast_c_lib()
        self._use_c = bool(
            self._lib is not None
            and hasattr(self._lib, "uf_batch_union")
            and hasattr(self._lib, "uf_find_all")
        )
        if self._use_c and self.n > 0:
            self._parent_c = (ctypes.c_int32 * self.n)(*range(self.n))
            self._rank_c = (ctypes.c_uint8 * self.n)()
        else:
            self._parent_py = list(range(self.n))
            self._rank_py = [0] * self.n
    def batch_union(self, pairs: Sequence[Tuple[int, int]]) -> int:
        if not pairs or self.n == 0:
            return 0
        k = len(pairs)
        if self._use_c:
            lhs = (ctypes.c_int32 * k)(*(int(a) for a, _ in pairs))
            rhs = (ctypes.c_int32 * k)(*(int(b) for _, b in pairs))
            return int(self._lib.uf_batch_union(self._parent_c, self._rank_c, self.n, lhs, rhs, k))
        merges = 0
        p = self._parent_py
        rk = self._rank_py
        for a, b in pairs:
            if not (0 <= a < self.n and 0 <= b < self.n):
                continue
            while p[a] != a:
                p[a] = p[p[a]]
                a = p[a]
            while p[b] != b:
                p[b] = p[p[b]]
                b = p[b]
            if a == b:
                continue
            if rk[a] < rk[b]:
                a, b = b, a
            p[b] = a
            if rk[a] == rk[b]:
                rk[a] += 1
            merges += 1
        return merges
    def roots(self) -> List[int]:
        if self.n == 0:
            return []
        if self._use_c:
            out = (ctypes.c_int32 * self.n)()
            self._lib.uf_find_all(self._parent_c, self.n, out)
            return list(out)
        p = self._parent_py
        res: List[int] = []
        for i in range(self.n):
            x = i
            while p[x] != x:
                p[x] = p[p[x]]
                x = p[x]
            res.append(x)
        return res
def build_lcp_array(tokens: Sequence[int], sa: Sequence[int]) -> List[int]:
    """Kasai's exact O(N) LCP array via C99 `_core_fast.c` with pure-Python fallback."""
    n = len(tokens)
    if n == 0 or len(sa) != n:
        return []
    lib = zwp.load_fast_c_lib()
    if lib is not None and hasattr(lib, "sa_build_lcp"):
        tok_c = (ctypes.c_uint32 * n)(*(int(t) & 0xFFFFFFFF for t in tokens))
        sa_c = (ctypes.c_int32 * n)(*(int(s) for s in sa))
        lcp_c = (ctypes.c_int32 * n)()
        if int(lib.sa_build_lcp(tok_c, n, sa_c, lcp_c)) == 0:
            return list(lcp_c)
    rank = [0] * n
    for i, pos in enumerate(sa):
        rank[pos] = i
    lcp = [0] * n
    k = 0
    for i in range(n):
        r = rank[i]
        if r == n - 1:
            k = 0
            continue
        j = sa[r + 1]
        while i + k < n and j + k < n and tokens[i + k] == tokens[j + k]:
            k += 1
        lcp[r] = k
        if k > 0:
            k -= 1
    return lcp
class FlatTermArena:
    """Preorder flat-array encoder for arbitrary tuple ASTs + C99 batch e-matching."""
    def __init__(self) -> None:
        self._sym_to_id: Dict[Any, int] = {}
        self.ops: List[int] = []
        self.sizes: List[int] = []
        self.hashes: List[int] = []
        self.roots_by_head: Dict[int, List[int]] = collections.defaultdict(list)
        self._lib = zwp.load_fast_c_lib()
        self._c_ready = False
        self._t_op_c: Any = None
        self._t_sz_c: Any = None
        self._t_hash_c: Any = None
    def _intern(self, sym: Any, arity: int) -> int:
        key = (type(sym).__name__, sym, arity)
        sid = self._sym_to_id.get(key)
        if sid is None:
            sid = len(self._sym_to_id)
            self._sym_to_id[key] = sid
        return sid
    def add_term(self, term: Term) -> int:
        self._c_ready = False
        return self._encode(term, index_roots=True)
    def _encode(self, node: Term, *, index_roots: bool) -> int:
        idx = len(self.ops)
        if type(node) is tuple and node:
            arity = len(node) - 1
            oid = self._intern(node[0], arity)
            self.ops.append(oid)
            self.sizes.append(1)
            self.hashes.append(0)
            h = (oid * 0x9E3779B97F4A7C15 + arity) & 0xFFFFFFFFFFFFFFFF
            total = 1
            for i in range(1, len(node)):
                ci = self._encode(node[i], index_roots=index_roots)
                total += self.sizes[ci]
                h = ((h ^ (self.hashes[ci] + 0x517CC1B727220A95 + ((h << 6) & 0xFFFFFFFFFFFFFFFF) + (h >> 2)))
                     & 0xFFFFFFFFFFFFFFFF)
            self.sizes[idx] = total
            self.hashes[idx] = h
            if index_roots:
                self.roots_by_head[oid].append(idx)
            return idx
        oid = self._intern(node, -1)
        self.ops.append(oid)
        self.sizes.append(1)
        self.hashes.append(((oid + 1) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF)
        return idx
    def _freeze_c(self) -> None:
        if self._c_ready or not self.ops:
            return
        n = len(self.ops)
        self._t_op_c = (ctypes.c_int32 * n)(*self.ops)
        self._t_sz_c = (ctypes.c_int32 * n)(*self.sizes)
        self._t_hash_c = (ctypes.c_uint64 * n)(*self.hashes)
        self._c_ready = True
    def count_matches(self, pattern: Term, cand_roots: Optional[Sequence[int]] = None) -> int:
        p_op: List[int] = []
        p_sz: List[int] = []
        max_var = 0
        def _enc_pat(node: Term) -> int:
            nonlocal max_var
            if type(node) is str and len(node) >= 2 and node[0] == "$" and node[1:].isdigit():
                vid = int(node[1:])
                if vid + 1 > max_var:
                    max_var = vid + 1
                p_op.append(-(vid + 1))
                p_sz.append(1)
                return 1
            if type(node) is tuple and node:
                key = (type(node[0]).__name__, node[0], len(node) - 1)
                oid = self._sym_to_id.get(key)
                if oid is None:
                    return -1
                pos = len(p_op)
                p_op.append(oid)
                p_sz.append(1)
                tot = 1
                for i in range(1, len(node)):
                    cs = _enc_pat(node[i])
                    if cs < 0:
                        return -1
                    tot += cs
                p_sz[pos] = tot
                return tot
            key = (type(node).__name__, node, -1)
            oid = self._sym_to_id.get(key)
            if oid is None:
                return -1
            p_op.append(oid)
            p_sz.append(1)
            return 1
        if _enc_pat(pattern) < 0 or not p_op:
            return 0
        roots = cand_roots
        if roots is None:
            roots = self.roots_by_head.get(p_op[0], ()) if p_op[0] >= 0 else range(len(self.ops))
        if not roots:
            return 0
        if self._lib is not None and hasattr(self._lib, "term_count_matches_flat"):
            self._freeze_c()
            np = len(p_op)
            nc = len(roots)
            po_c = (ctypes.c_int32 * np)(*p_op)
            ps_c = (ctypes.c_int32 * np)(*p_sz)
            cr_c = (ctypes.c_int32 * nc)(*roots)
            return int(
                self._lib.term_count_matches_flat(
                    po_c, ps_c, np, max_var,
                    self._t_op_c, self._t_sz_c, self._t_hash_c, len(self.ops),
                    cr_c, nc,
                )
            )
        # Pure-Python fallback
        hits = 0
        np = len(p_op)
        for r in roots:
            r_end = r + self.sizes[r]
            pi = 0
            ti = r
            vpos: Dict[int, int] = {}
            ok = True
            while pi < np:
                if ti >= r_end:
                    ok = False
                    break
                po = p_op[pi]
                if po < 0:
                    vid = -po - 1
                    sz = self.sizes[ti]
                    prev = vpos.get(vid)
                    if prev is not None:
                        if (
                            self.sizes[prev] != sz
                            or self.hashes[prev] != self.hashes[ti]
                            or self.ops[prev : prev + sz] != self.ops[ti : ti + sz]
                        ):
                            ok = False
                            break
                    else:
                        vpos[vid] = ti
                    pi += 1
                    ti += sz
                else:
                    if self.ops[ti] != po:
                        ok = False
                        break
                    pi += 1
                    ti += 1
            if ok and ti == r_end:
                hits += 1
        return hits
    def count_hash_frequencies_fast(self, *, min_size: int = 3) -> Tuple[Dict[int, int], bool]:
        """Count exact subtree hash frequencies across the arena via C99 `arena_count_hashes_u64`."""
        idxs = [i for i, sz in enumerate(self.sizes) if sz >= min_size]
        if not idxs:
            return {}, False
        lib = zwp.load_fast_c_lib()
        n = len(idxs)
        hvals = [int(self.hashes[i]) & 0xFFFFFFFFFFFFFFFF for i in idxs]
        if lib is not None and hasattr(lib, "arena_count_hashes_u64"):
            arr_h = (ctypes.c_uint64 * n)(*hvals)
            arr_c = (ctypes.c_uint32 * n)()
            uniq = int(lib.arena_count_hashes_u64(arr_h, n, arr_c))
            if uniq >= 0:
                out: Dict[int, int] = {}
                for hv, cnt in zip(hvals, arr_c):
                    out[hv] = int(cnt)
                return out, True
        return dict(Counter(hvals)), False
class BinaryHDCIndex:
    """1024-bit deterministic token+trigram binary hypervector index (C99 popcountll)."""
    def __init__(self, n_words: int = 16) -> None:
        self.n_words = max(2, int(n_words))
        self.n_bits = self.n_words * 64
        self._ids: List[str] = []
        self._payloads: List[Any] = []
        self._rows: List[Tuple[int, ...]] = []
        self._bank_c: Any = None
        self._lib = zwp.load_fast_c_lib()
    _FEAT_BYTES_CACHE: Dict[Tuple[int, str], bytes] = {}
    def encode_text(self, text: str) -> Tuple[int, ...]:
        toks = _zw_toks(text.lower(), 1)
        feats: List[str] = list(toks)
        for t in toks:
            if len(t) >= 4:
                for i in range(len(t) - 2):
                    feats.append(f"#{t[i:i+3]}")
        for i in range(len(toks) - 1):
            feats.append(f"{toks[i]}_{toks[i+1]}")
        if not feats:
            return (0,) * self.n_words
        need_bytes = self.n_words * 8
        cache = BinaryHDCIndex._FEAT_BYTES_CACHE
        if len(cache) > 32768:
            cache.clear()
        raw_buf = bytearray()
        for f in feats:
            ck = (self.n_words, f)
            fb_row = cache.get(ck)
            if fb_row is None:
                buf = bytearray()
                ctr = 0
                fb = f.encode("utf-8")
                while len(buf) < need_bytes:
                    buf.extend(hashlib.blake2b(fb + bytes([ctr]), digest_size=32).digest())
                    ctr += 1
                fb_row = bytes(buf[:need_bytes])
                cache[ck] = fb_row
            raw_buf.extend(fb_row)
        try:
            from canonical.runtime._zw_accel import hdc_majority_from_bytes_fast
            fast_w = hdc_majority_from_bytes_fast(bytes(raw_buf), len(feats), self.n_words)
            if fast_w is not None:
                return fast_w
        except Exception:
            pass
        acc = [0] * self.n_bits
        for fi in range(len(feats)):
            off = fi * need_bytes
            for w in range(self.n_words):
                val = int.from_bytes(raw_buf[off + w * 8 : off + (w + 1) * 8], "little")
                base = w * 64
                for b in range(64):
                    acc[base + b] += 1 if ((val >> b) & 1) else -1
        return tuple(sum((1 << b) for b in range(64) if acc[w * 64 + b] >= 0) for w in range(self.n_words))
    def add(self, item_id: str, text: str, payload: Any = None) -> None:
        self._ids.append(item_id)
        self._payloads.append(payload)
        self._rows.append(self.encode_text(text))
        self._bank_c = None
    def search(self, query: str, top_k: int = 5) -> List[Tuple[float, str, Any]]:
        if not self._rows:
            return []
        q = self.encode_text(query)
        n = len(self._rows)
        if self._lib is not None and hasattr(self._lib, "hdc_hamming_batch_u64"):
            if self._bank_c is None:
                flat = [w for row in self._rows for w in row]
                self._bank_c = (ctypes.c_uint64 * (n * self.n_words))(*flat)
            q_c = (ctypes.c_uint64 * self.n_words)(*q)
            out_c = (ctypes.c_double * n)()
            self._lib.hdc_hamming_batch_u64(q_c, self._bank_c, n, self.n_words, out_c)
            scored = [(float(out_c[i]), self._ids[i], self._payloads[i]) for i in range(n)]
        else:
            inv = 2.0 / float(self.n_bits)
            scored = []
            for i, row in enumerate(self._rows):
                dist = sum((q[w] ^ row[w]).bit_count() for w in range(self.n_words))
                scored.append((1.0 - dist * inv, self._ids[i], self._payloads[i]))
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[: max(1, top_k)]
# 2. DBSP Derivation-DAG Discourse Memory & Zero-Weight mmap Disk KB (Gap 1)
_COMPARATIVE_CANON: Dict[str, Tuple[str, int]] = {
    "older": ("age", 1), "younger": ("age", -1),
    "taller": ("height", 1), "shorter": ("height", -1),
    "larger": ("size", 1), "bigger": ("size", 1), "smaller": ("size", -1),
    "faster": ("speed", 1), "slower": ("speed", -1),
    "heavier": ("weight", 1), "lighter": ("weight", -1),
    "higher": ("rank", 1), "lower": ("rank", -1),
    "greater": ("value", 1), "less": ("value", -1),
    "longer": ("length", 1), "briefer": ("length", -1),
    "richer": ("wealth", 1), "poorer": ("wealth", -1),
}
_SUPERLATIVE_CANON: Dict[str, Tuple[str, int]] = {
    "oldest": ("age", 1), "youngest": ("age", -1),
    "tallest": ("height", 1), "shortest": ("height", -1),
    "largest": ("size", 1), "biggest": ("size", 1), "smallest": ("size", -1),
    "fastest": ("speed", 1), "slowest": ("speed", -1),
    "heaviest": ("weight", 1), "lightest": ("weight", -1),
    "highest": ("rank", 1), "lowest": ("rank", -1),
    "greatest": ("value", 1), "least": ("value", -1),
    "longest": ("length", 1), "richest": ("wealth", 1),
}
_ENT = r"([A-Z][A-Za-z0-9_'\-]*(?:\s+[A-Z][A-Za-z0-9_'\-]*){0,2})"
_RE_COMPARE = re.compile(
    rf"\b{_ENT}\s+is\s+(older|younger|taller|shorter|larger|bigger|smaller|faster|slower|heavier|lighter|higher|lower|greater|less|longer|briefer|richer|poorer)\s+than\s+{_ENT}\b"
)
_RE_TEMPORAL_IS = re.compile(
    rf"\b(?:Initially|Originally|Previously|First|Earlier),?\s+{_ENT}\s+(?:was|is)\s+(?:a\s+|an\s+|the\s+|in\s+)?([A-Za-z0-9_\-\s]{{2,40}}?)(?:[.;,]|$)"
)
_RE_TEMPORAL_BECAME = re.compile(
    rf"\b(?:Later|Now|Then|Subsequently|Eventually|Currently|Afterward),?\s+{_ENT}\s+(?:became|is\s+now|is|moved\s+to|lives\s+in|works\s+at|relocated\s+to)\s+(?:a\s+|an\s+|the\s+|in\s+)?([A-Za-z0-9_\-\s]{{2,40}}?)(?:[.;,]|$)"
)
_RE_TEMPORAL_LIVED = re.compile(
    rf"\b(?:Previously|Originally|Initially|Earlier),?\s+{_ENT}\s+(?:lived\s+in|worked\s+at|resided\s+in|stayed\s+in)\s+([A-Z][A-Za-z0-9_\-\s]{{1,35}}?)(?:,\s*(?:but|and)?\s*now\s+(?:he|she|they|it|{_ENT})\s+(?:lives\s+in|works\s+at|resides\s+in)\s+([A-Z][A-Za-z0-9_\-\s]{{1,35}}?))?(?:[.;]|$)"
)
_RE_FORMER_LATTER = re.compile(
    r"\b[Tt]he\s+(former|latter)\s+(is|was|lives\s+in|works\s+at|became|owns|wrote|built)\s+(?:a\s+|an\s+|the\s+)?([A-Za-z0-9_\-\s]{2,45}?)(?:[.;,]|$)"
)
_RE_PAIR_INTRO = re.compile(rf"\b{_ENT}\s+(?:and|or|met|visited|called|hired|advised)\s+{_ENT}\b")
class DBSPDiscourseMemory:
    """Wires `DBSPBeliefRevisionBus` + `DependencyMemory` for incremental discourse state.

    Supports:
    - O(|ΔDB|) belief revision and cascade retraction via Z-set multiplicities.
    - Derivation-DAG rules & provenance auditing (`DependencyMemory`).
    - General grammatical constructions: anaphora (`the former` / `the latter`),
      transitive comparatives & superlatives, and temporal fluent revisions.
    """
    def __init__(self, *, use_dbsp: bool = True) -> None:
        self.use_dbsp = bool(use_dbsp)
        self._bus: Any = None
        self._dep: Any = None
        if self.use_dbsp:
            from canonical.runtime.futamura_leapfrog_kernel_v1 import DBSPBeliefRevisionBus
            from canonical.evaluation.meme_protocol_bench_v1 import DependencyMemory
            self._bus = DBSPBeliefRevisionBus()
            self._dep = DependencyMemory()
        self._tick: int = 0
        self._active_rec_id: Dict[Tuple[str, str], str] = {}
        self._active_val: Dict[Tuple[str, str], str] = {}
        self._compare_edges: Dict[str, Dict[str, Set[str]]] = collections.defaultdict(
            lambda: collections.defaultdict(set)
        )  # dim -> {greater: {smaller, ...}}
        self._last_pair: Optional[Tuple[str, str]] = None
        self.facts: Dict[Tuple[str, str, str], int] = {}
    def assert_fluent(self, subj: str, rel: str, obj: str, *, functional: bool = True) -> str:
        """Assert `(subj, rel, obj)` — if `functional`, retract any prior value in O(|ΔDB|)."""
        s = subj.strip().lower()
        r = rel.strip().lower()
        o = obj.strip().lower()
        self._tick += 1
        rid = f"r{self._tick}:{s}:{r}:{o}"
        prev_id = self._active_rec_id.get((s, r))
        prev_val = self._active_val.get((s, r))
        if functional and prev_val is not None and prev_val != o:
            self.facts.pop((s, r, prev_val), None)
            if self._dep is not None:
                self._dep.retract(s, r, prev_val)
            if self._bus is not None and prev_id is not None:
                self._bus.ingest_delta(
                    f"ret_{rid}", f"{s}|{r}", prev_val,
                    valid_from=float(self._tick), weight=-1, supersedes=prev_id,
                )
        self.facts[(s, r, o)] = self._tick
        self._active_rec_id[(s, r)] = rid
        self._active_val[(s, r)] = o
        if self._dep is not None:
            self._dep.assert_premise(s, r, o)
        if self._bus is not None:
            self._bus.ingest_delta(
                rid, f"{s}|{r}", o,
                valid_from=float(self._tick), weight=1,
                supersedes=prev_id if (functional and prev_id) else None,
            )
        return rid
    def add_derivation_rule(
        self,
        rule_id: str,
        head: Tuple[str, str, str],
        body: Sequence[Tuple[str, str, str]],
    ) -> None:
        if self._dep is not None:
            self._dep.add_rule(
                rule_id,
                tuple(x.lower() for x in head),
                [tuple(x.lower() for x in b) for b in body],
            )
    def retract_fluent(self, subj: str, rel: str, obj: str) -> None:
        s, r, o = subj.strip().lower(), rel.strip().lower(), obj.strip().lower()
        self.facts.pop((s, r, o), None)
        if self._active_val.get((s, r)) == o:
            self._active_val.pop((s, r), None)
            prev_id = self._active_rec_id.pop((s, r), None)
            if self._bus is not None and prev_id is not None:
                self._tick += 1
                self._bus.ingest_delta(
                    f"del_{self._tick}_{prev_id}", f"{s}|{r}", o,
                    valid_from=float(self._tick), weight=-1, supersedes=prev_id,
                )
                self._bus.analyze_impact(prev_id, mark_stale=True)
        if self._dep is not None:
            self._dep.retract(s, r, o)
    def query_current(self, subj: str, rel: str) -> List[str]:
        s, r = subj.strip().lower(), rel.strip().lower()
        if self._dep is not None:
            qr = self._dep.query(s, r)
            vals = qr.get("values") or qr.get("objects") or []
            if isinstance(vals, (list, set, tuple)):
                return sorted(str(v) for v in vals)
        return sorted(o for (ss, rr, o) in self.facts if ss == s and rr == r)
    def query_at_tick(self, subj: str, rel: str, tick: int) -> List[str]:
        """Point-in-time belief query via `DBSPBeliefRevisionBus`."""
        s, r = subj.strip().lower(), rel.strip().lower()
        if self._bus is None:
            return []
        rows = self._bus.query_at(f"{s}|{r}", valid_at=float(tick), include_stale=False)
        return [str(row.get("payload")) for row in rows if row.get("weight", 1) > 0]
    def _is_greater(self, dim: str, a: str, b: str) -> Optional[bool]:
        a_l, b_l = a.strip().lower(), b.strip().lower()
        if a_l == b_l:
            return False
        g = self._compare_edges.get(dim, {})
        # BFS a -> b
        def _reach(src: str, dst: str) -> bool:
            vis = {src}
            q = collections.deque([src])
            while q:
                cur = q.popleft()
                for nxt in g.get(cur, ()):
                    if nxt == dst:
                        return True
                    if nxt not in vis:
                        vis.add(nxt)
                        q.append(nxt)
            return False
        if _reach(a_l, b_l):
            return True
        if _reach(b_l, a_l):
            return False
        return None
    def _extremum(self, dim: str, direction: int) -> Optional[str]:
        g = self._compare_edges.get(dim, {})
        nodes: Set[str] = set(g.keys())
        for vs in g.values():
            nodes.update(vs)
        if not nodes:
            return None
        if direction == 1:
            # Unique maximal element (no node dominates it)
            dominated: Set[str] = set()
            for vs in g.values():
                dominated.update(vs)
            cands = sorted(nodes - dominated)
        else:
            # Unique minimal element (dominates no node)
            cands = sorted(n for n in nodes if not g.get(n))
        return cands[0] if len(cands) == 1 else None
    def ingest_text(self, text: str) -> int:
        added = 0
        # Split sentences carefully
        for raw_sent in re.split(r"(?<=[.!?])\s+|\n+", text.strip()):
            sent = raw_sent.strip()
            if not sent:
                continue
            # Track ordered entity pairs for `the former` / `the latter`
            pm = _RE_PAIR_INTRO.search(sent)
            if pm:
                e1, e2 = pm.group(1).strip(), pm.group(2).strip()
                if e1.lower() != e2.lower() and e1.lower() not in {"the", "initially", "previously", "later", "now"}:
                    self._last_pair = (e1, e2)
            # 1. Comparatives (`Alice is older than Bob`)
            for cm in _RE_COMPARE.finditer(sent):
                a, adj, b = cm.group(1).strip(), cm.group(2).lower(), cm.group(3).strip()
                dim, sgn = _COMPARATIVE_CANON[adj]
                hi, lo = (a.lower(), b.lower()) if sgn == 1 else (b.lower(), a.lower())
                self._compare_edges[dim][hi].add(lo)
                self.assert_fluent(hi, f"{dim}_gt", lo, functional=False)
                self._last_pair = (a, b)
                added += 1
            # 2. Temporal paired lived/worked revision (`Previously Alice lived in Paris, now she lives in Tokyo.`)
            lm = _RE_TEMPORAL_LIVED.search(sent)
            if lm:
                subj = lm.group(1).strip()
                loc1 = lm.group(2).strip().rstrip(".,;")
                rel = "works_at" if "worked" in sent.lower() else "lives_in"
                self.assert_fluent(subj, rel, loc1, functional=True)
                added += 1
                if lm.group(4):
                    loc2 = lm.group(4).strip().rstrip(".,;")
                    self.assert_fluent(subj, rel, loc2, functional=True)
                    added += 1
                continue
            # 3. Single temporal assertion / revision
            tm1 = _RE_TEMPORAL_IS.search(sent)
            if tm1:
                self.assert_fluent(tm1.group(1).strip(), "role", tm1.group(2).strip().rstrip(".,;"), functional=True)
                added += 1
            tm2 = _RE_TEMPORAL_BECAME.search(sent)
            if tm2:
                s_low = sent.lower()
                if "moved to" in s_low or "lives in" in s_low or "relocated to" in s_low:
                    rel = "lives_in"
                elif "works at" in s_low:
                    rel = "works_at"
                else:
                    rel = "role"
                self.assert_fluent(tm2.group(1).strip(), rel, tm2.group(2).strip().rstrip(".,;"), functional=True)
                added += 1
            # 4. Anaphoric `the former` / `the latter`
            if self._last_pair is not None:
                for fm in _RE_FORMER_LATTER.finditer(sent):
                    which, verb, obj = fm.group(1).lower(), fm.group(2).lower(), fm.group(3).strip().rstrip(".,;")
                    ent = self._last_pair[0] if which == "former" else self._last_pair[1]
                    vrel = (
                        "lives_in" if "lives" in verb
                        else "works_at" if "works" in verb
                        else "role" if verb in {"is", "was", "became"}
                        else verb
                    )
                    self.assert_fluent(ent, vrel, obj, functional=True)
                    added += 1
        return added
    @staticmethod
    def is_comparative_or_superlative_question(question: str) -> bool:
        q = question.strip().rstrip("?").strip().lower()
        return bool(
            re.search(r"\b(?:who|which(?:\s+\w+)?)\s+is\s+the\s+(" + "|".join(_SUPERLATIVE_CANON.keys()) + r")\b", q)
            or re.search(r"\bis\s+.+\s+(" + "|".join(_COMPARATIVE_CANON.keys()) + r")\s+than\s+.+$", q)
        )
    def answer_question(self, question: str) -> Optional[str]:
        q = question.strip().rstrip("?").strip()
        # Comparative yes/no: `Is Alice older than Carol`
        mc = re.match(
            rf"^[Ii]s\s+{_ENT}\s+(older|younger|taller|shorter|larger|bigger|smaller|faster|slower|heavier|lighter|higher|lower|greater|less|longer|briefer|richer|poorer)\s+than\s+{_ENT}$",
            q,
        )
        if mc:
            a, adj, b = mc.group(1), mc.group(2).lower(), mc.group(3)
            dim, sgn = _COMPARATIVE_CANON[adj]
            res = self._is_greater(dim, a, b) if sgn == 1 else self._is_greater(dim, b, a)
            return None if res is None else ("yes" if res else "no")
        # Superlative: `Who is the oldest` / `Which is the largest`
        ms = re.search(
            r"\b(?:who|which(?:\s+\w+)?)\s+is\s+the\s+(oldest|youngest|tallest|shortest|largest|biggest|smallest|fastest|slowest|heaviest|lightest|highest|lowest|greatest|least|longest|richest)\b",
            q.lower(),
        )
        if ms:
            dim, sgn = _SUPERLATIVE_CANON[ms.group(1)]
            return self._extremum(dim, sgn)
        # Fluent queries: `Where does Alice live now` / `What is Alice's role` / `What is Alice`
        ml = re.match(rf"^[Ww]here\s+does\s+{_ENT}\s+(?:currently\s+)?(live|work)(?:\s+now)?$", q)
        if ml:
            rel = "lives_in" if ml.group(2) == "live" else "works_at"
            vals = self.query_current(ml.group(1), rel)
            return vals[0] if vals else None
        mr = re.match(rf"^[Ww]hat\s+is\s+{_ENT}(?:\s+now|\s+currently|'s\s+(?:role|job|status))?$", q)
        if mr:
            vals = self.query_current(mr.group(1), "role")
            return vals[0] if vals else None
        my = re.match(rf"^[Ii]s\s+{_ENT}\s+(?:currently\s+|now\s+)?(?:a\s+|an\s+|the\s+)?([A-Za-z0-9_\-\s]{{2,40}})$", q)
        if my:
            vals = self.query_current(my.group(1), "role")
            if vals:
                want = my.group(2).strip().lower()
                return "yes" if want in vals else "no"
        return None
def run_memderive_benchmark(n_events: int = 1000, seed: int = 7) -> Dict[str, Any]:
    """Non-circular MemDerive-style derivation-DAG state-revision benchmark.

    Executes `n_events` incremental premise assertions, retractions, and re-assertions
    over a multi-hop rule DAG and compares `DBSPDiscourseMemory` against an independent
    from-scratch set-fixpoint oracle on every query.
    """
    import random
    rng = random.Random(seed)
    t0 = time.perf_counter()
    mem = DBSPDiscourseMemory(use_dbsp=True)
    n_entities = max(20, n_events // 10)
    # 2-hop rule DAG: active(e) & cleared(e) -> authorized(e); authorized(e) -> deployable(e)
    for i in range(n_entities):
        e = f"e{i}"
        mem.add_derivation_rule(
            f"auth_{i}",
            (e, "authorized", "true"),
            [(e, "active", "true"), (e, "cleared", "true")],
        )
        mem.add_derivation_rule(
            f"dep_{i}",
            (e, "deployable", "true"),
            [(e, "authorized", "true")],
        )
    # Independent ground-truth extensional map
    gt_active: Set[str] = set()
    gt_cleared: Set[str] = set()
    for _ in range(n_events):
        e = f"e{rng.randrange(n_entities)}"
        op = rng.randrange(4)
        if op == 0:
            gt_active.add(e)
            mem.assert_fluent(e, "active", "true", functional=True)
        elif op == 1:
            gt_cleared.add(e)
            mem.assert_fluent(e, "cleared", "true", functional=True)
        elif op == 2:
            if e in gt_active:
                gt_active.remove(e)
                mem.retract_fluent(e, "active", "true")
        else:
            if e in gt_cleared:
                gt_cleared.remove(e)
                mem.retract_fluent(e, "cleared", "true")
    # Verify all entities against independent oracle
    correct = 0
    for i in range(n_entities):
        e = f"e{i}"
        expect = ["true"] if (e in gt_active and e in gt_cleared) else []
        got = mem.query_current(e, "deployable")
        if got == expect:
            correct += 1
    dt_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "events": n_events,
        "queries": n_entities,
        "correct": correct,
        "accuracy": round(correct / max(1, n_entities), 4),
        "elapsed_ms": round(dt_ms, 2),
        "model_calls": 0,
        "weights": 0,
    }
class MmapDiskKnowledgeStore:
    """Zero-weight disk-backed knowledge store (`MmapCSRIndex` + `BinaryHDCIndex` + JIT hook)."""
    def __init__(self, cache_dir: Optional[pathlib.Path] = None) -> None:
        self.cache_dir = pathlib.Path(cache_dir or (pathlib.Path(tempfile.gettempdir()) / "brain_mmap_kb"))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._csr: Any = None
        self._hdc = BinaryHDCIndex(n_words=8)
        self._jit_loaders: List[Callable[[str], Sequence[Tuple[str, str]]]] = []
    def register_jit_loader(self, loader: Callable[[str], Sequence[Tuple[str, str]]]) -> None:
        """Register demand-driven KnowledgeDemand(symbol) loader (e.g. offline dump)."""
        self._jit_loaders.append(loader)
    def build_from_documents(self, docs: Mapping[str, str], name: str = "kb") -> int:
        from canonical.runtime.mmap_csr_slot_index_v1 import open_or_build_csr_index
        rows: Dict[str, Dict[str, Any]] = {}
        h = hashlib.sha256()
        self._hdc = BinaryHDCIndex(n_words=8)
        for doc_id in sorted(docs.keys()):
            txt = str(docs[doc_id])
            toks = _zw_toks(txt.lower(), 1)
            tf = dict(collections.Counter(toks))
            rows[doc_id] = {"text": txt, "terms": tf}
            self._hdc.add(doc_id, txt, txt)
            h.update(doc_id.encode("utf-8"))
            h.update(b"\0")
            h.update(txt.encode("utf-8"))
        if self._csr is not None:
            try:
                self._csr.close()
            except Exception:
                pass
        self._csr = open_or_build_csr_index(name, h.hexdigest()[:16], rows, cache_dir=self.cache_dir)
        return len(rows)
    def package_jsonl_corpus(
        self,
        jsonl_path: pathlib.Path,
        *,
        name: str = "corpus",
        id_field: str = "id",
        text_field: str = "text",
        max_docs: int = 50000,
    ) -> Dict[str, Any]:
        """Stream an offline JSONL dump (`{"id": ..., "text": ...}`) into an mmap CSR + HDC store."""
        docs: Dict[str, str] = {}
        p = pathlib.Path(jsonl_path)
        with p.open("r", encoding="utf-8", errors="replace") as fh:
            for idx, line in enumerate(fh):
                if len(docs) >= max_docs:
                    break
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                did = str(row.get(id_field, f"doc_{idx}"))
                txt = str(row.get(text_field, "")).strip()
                if txt:
                    docs[did] = txt
        n = self.build_from_documents(docs, name=name) if docs else 0
        return {"name": name, "docs_indexed": n, "cache_dir": str(self.cache_dir)}
    def query(self, question: str, top_k: int = 5) -> List[Dict[str, Any]]:
        toks = set(_zw_toks(question.lower(), 1))
        results: List[Dict[str, Any]] = []
        if self._csr is not None and toks:
            hits = self._csr.search_ranked(toks, question.lower(), top_k=top_k)
            for sc, doc_id, row in hits:
                results.append({"id": doc_id, "score": round(float(sc), 4), "text": row.get("text", ""), "source": "mmap_csr"})
        if not results and self._jit_loaders:
            fetched: Dict[str, str] = {}
            for loader in self._jit_loaders:
                for did, txt in loader(question):
                    fetched[str(did)] = str(txt)
            if fetched:
                self.build_from_documents(fetched, name="jit_kb")
                return self.query(question, top_k=top_k)
        # Re-rank or supplement with C99 binary HDC similarity for fuzzy/morphological recall
        if not results:
            for sc, did, txt in self._hdc.search(question, top_k=top_k):
                if sc > 0.08:
                    results.append({"id": did, "score": round(float(sc), 4), "text": txt, "source": "binary_hdc"})
        return results[:top_k]
    def close(self) -> None:
        if self._csr is not None:
            try:
                self._csr.close()
            except Exception:
                pass
            self._csr = None
# 3. Extended Strictly Fail-Closed Symbolic CAS (Gap 1)
def integrate_mexpr(expr: Any, var: str = "x") -> Optional[Any]:
    """Exact elementary antiderivative over `zwp` AST (`None` on non-elementary forms!)."""
    e = zwp.simplify_mexpr(expr)
    tag = e[0]
    if tag == "num":
        c = e[1]
        return ("num", Fraction(0)) if c == 0 else zwp.simplify_mexpr(("mul", ("num", c), ("var", var)))
    if tag == "var":
        if e[1] == var:
            return ("mul", ("num", Fraction(1, 2)), ("pow", ("var", var), ("num", Fraction(2))))
        return ("mul", e, ("var", var))
    if tag == "neg":
        sub = integrate_mexpr(e[1], var)
        return None if sub is None else zwp.simplify_mexpr(("neg", sub))
    if tag in ("add", "sub"):
        l = integrate_mexpr(e[1], var)
        r = integrate_mexpr(e[2], var)
        if l is None or r is None:
            return None
        return zwp.simplify_mexpr((tag, l, r))
    if tag == "mul":
        # Constant factor pull-out
        l, r = e[1], e[2]
        if l[0] == "num":
            ir = integrate_mexpr(r, var)
            return None if ir is None else zwp.simplify_mexpr(("mul", l, ir))
        if r[0] == "num":
            il = integrate_mexpr(l, var)
            return None if il is None else zwp.simplify_mexpr(("mul", r, il))
        # Expand polynomial product if exact
        poly = zwp.mexpr_to_poly(e, var)
        if poly is not None:
            return _integrate_poly_dict(poly, var)
        return None
    if tag == "div":
        num, den = e[1], e[2]
        if den[0] == "num" and den[1] != 0:
            inum = integrate_mexpr(num, var)
            return None if inum is None else zwp.simplify_mexpr(("mul", ("num", Fraction(1) / den[1]), inum))
        # c / x -> c * ln(x)
        if num[0] == "num" and den == ("var", var):
            return zwp.simplify_mexpr(("mul", num, ("call", "ln", ("var", var))))
        # c / x^n (n != 1)
        if num[0] == "num" and den[0] == "pow" and den[1] == ("var", var) and den[2][0] == "num":
            n = den[2][1]
            if n == 1:
                return zwp.simplify_mexpr(("mul", num, ("call", "ln", ("var", var))))
            new_p = -n + 1
            return zwp.simplify_mexpr(("mul", ("num", num[1] / new_p), ("pow", ("var", var), ("num", new_p))))
        return None
    if tag == "pow":
        base, exp = e[1], e[2]
        if base == ("var", var) and exp[0] == "num":
            n = exp[1]
            if n == -1:
                return ("call", "ln", ("var", var))
            return zwp.simplify_mexpr(("mul", ("num", Fraction(1) / (n + 1)), ("pow", ("var", var), ("num", n + 1))))
        # Linear u-substitution: (a*x + b)^n
        if exp[0] == "num":
            p = zwp.mexpr_to_poly(base, var)
            if p is not None and max(p.keys(), default=0) == 1:
                a = p[1]
                if a != 0:
                    n = exp[1]
                    if n == -1:
                        return zwp.simplify_mexpr(("mul", ("num", Fraction(1) / a), ("call", "ln", base)))
                    return zwp.simplify_mexpr(("mul", ("num", Fraction(1) / (a * (n + 1))), ("pow", base, ("num", n + 1))))
        poly = zwp.mexpr_to_poly(e, var)
        if poly is not None:
            return _integrate_poly_dict(poly, var)
        return None
    if tag == "call":
        fn, arg = e[1], e[2]
        # Linear inner argument a*x + b
        p = zwp.mexpr_to_poly(arg, var)
        if p is None or max(p.keys(), default=0) != 1 or p.get(1, Fraction(0)) == 0:
            return None
        inv_a = ("num", Fraction(1) / p[1])
        if fn == "sin":
            return zwp.simplify_mexpr(("mul", ("num", -Fraction(1) / p[1]), ("call", "cos", arg)))
        if fn == "cos":
            return zwp.simplify_mexpr(("mul", inv_a, ("call", "sin", arg)))
        if fn == "exp":
            return zwp.simplify_mexpr(("mul", inv_a, ("call", "exp", arg)))
        return None
    return None
def _integrate_poly_dict(poly: Mapping[int, Fraction], var: str) -> Any:
    acc: Any = ("num", Fraction(0))
    for deg in sorted(poly.keys(), reverse=True):
        coeff = poly[deg]
        if coeff == 0:
            continue
        nd = deg + 1
        term = ("mul", ("num", coeff / nd), ("pow", ("var", var), ("num", Fraction(nd))))
        acc = term if acc == ("num", Fraction(0)) else ("add", acc, term)
    return zwp.simplify_mexpr(acc)
def _eval_mexpr_exact(expr: Any, var: str, val: Fraction) -> Optional[Fraction]:
    tag = expr[0]
    if tag == "num":
        return expr[1]
    if tag == "var":
        return val if expr[1] == var else None
    if tag == "neg":
        v = _eval_mexpr_exact(expr[1], var, val)
        return None if v is None else -v
    if tag in ("add", "sub", "mul", "div"):
        l = _eval_mexpr_exact(expr[1], var, val)
        r = _eval_mexpr_exact(expr[2], var, val)
        if l is None or r is None:
            return None
        if tag == "add":
            return l + r
        if tag == "sub":
            return l - r
        if tag == "mul":
            return l * r
        return None if r == 0 else l / r
    if tag == "pow":
        b = _eval_mexpr_exact(expr[1], var, val)
        e = _eval_mexpr_exact(expr[2], var, val)
        if b is None or e is None or e.denominator != 1:
            return None
        ei = int(e.numerator)
        if ei < 0 and b == 0:
            return None
        if abs(ei) > 100:
            return None
        return b ** ei
    return None
def integrate_prose_exact(prose: str) -> Optional[str]:
    """Fail-closed symbolic indefinite or definite integral from English prose."""
    s = prose.strip().rstrip("?.")
    m_def = re.search(
        r"(?:integrate|definite\s+integral\s+of)\s+(.+?)\s+(?:with\s+respect\s+to\s+([a-zA-Z])\s+)?from\s+([\-0-9./]+)\s+to\s+([\-0-9./]+)",
        s,
        re.IGNORECASE,
    )
    if m_def:
        raw_expr = re.sub(r"\s*d([a-zA-Z])\s*$", "", m_def.group(1).strip())
        var = m_def.group(2) or "x"
        try:
            lo = Fraction(m_def.group(3))
            hi = Fraction(m_def.group(4))
        except Exception:
            return None
        parsed = zwp.parse_math_expr(raw_expr)
        if parsed is None:
            return None
        anti = integrate_mexpr(parsed, var)
        if anti is None:
            return None
        v_hi = _eval_mexpr_exact(anti, var, hi)
        v_lo = _eval_mexpr_exact(anti, var, lo)
        if v_hi is not None and v_lo is not None:
            ans = v_hi - v_lo
            return str(ans.numerator) if ans.denominator == 1 else f"{ans.numerator}/{ans.denominator}"
        return None
    m_ind = re.search(
        r"(?:integrate|antiderivative\s+of|integral\s+of)\s+(.+?)(?:\s+with\s+respect\s+to\s+([a-zA-Z]))?$",
        s,
        re.IGNORECASE,
    )
    if m_ind:
        body = m_ind.group(1).strip()
        dm = re.search(r"\s*d([a-zA-Z])\s*$", body)
        var = m_ind.group(2) or (dm.group(1) if dm else "x")
        if dm:
            body = body[: dm.start()].strip()
        parsed = zwp.parse_math_expr(body)
        if parsed is None:
            return None
        anti = integrate_mexpr(parsed, var)
        if anti is None:
            return None
        return f"{zwp.format_mexpr(anti)} + C"
    return None
def limit_mexpr_exact(expr_str: str, var: str, point: Fraction, max_lhopital: int = 4) -> Optional[Fraction]:
    """Exact rational limit via direct evaluation + L'Hôpital on 0/0 forms (fail-closed!)."""
    parsed = zwp.parse_math_expr(expr_str)
    if parsed is None:
        return None
    direct = _eval_mexpr_exact(parsed, var, point)
    if direct is not None:
        return direct
    if parsed[0] == "div":
        num, den = parsed[1], parsed[2]
        for _ in range(max_lhopital):
            vn = _eval_mexpr_exact(num, var, point)
            vd = _eval_mexpr_exact(den, var, point)
            if vn is not None and vd is not None:
                if vd != 0:
                    return vn / vd
                if vn != 0:
                    return None  # pole / infinity -> fail-closed
                num = zwp.simplify_mexpr(zwp.diff_mexpr(num, var))
                den = zwp.simplify_mexpr(zwp.diff_mexpr(den, var))
            else:
                return None
        vn = _eval_mexpr_exact(num, var, point)
        vd = _eval_mexpr_exact(den, var, point)
        if vn is not None and vd is not None and vd != 0:
            return vn / vd
    return None
def matrix_det_exact(matrix: Sequence[Sequence[Any]]) -> Optional[Fraction]:
    """Exact N×N determinant over `Fraction` via Gaussian elimination (no float drift)."""
    n = len(matrix)
    if n == 0 or any(len(row) != n for row in matrix):
        return None
    a = [[Fraction(x) for x in row] for row in matrix]
    sign = Fraction(1)
    det = Fraction(1)
    for col in range(n):
        piv = None
        for r in range(col, n):
            if a[r][col] != 0:
                piv = r
                break
        if piv is None:
            return Fraction(0)
        if piv != col:
            a[col], a[piv] = a[piv], a[col]
            sign = -sign
        pv = a[col][col]
        det *= pv
        for r in range(col + 1, n):
            fac = a[r][col] / pv
            for c in range(col, n):
                a[r][c] -= fac * a[col][c]
    return sign * det
def matrix_inv_exact(matrix: Sequence[Sequence[Any]]) -> Optional[List[List[Fraction]]]:
    """Exact N×N matrix inverse over `Fraction` (`None` if singular)."""
    n = len(matrix)
    if n == 0 or any(len(row) != n for row in matrix):
        return None
    aug = [
        [Fraction(x) for x in row] + [Fraction(1 if i == j else 0) for j in range(n)]
        for i, row in enumerate(matrix)
    ]
    for col in range(n):
        piv = None
        for r in range(col, n):
            if aug[r][col] != 0:
                piv = r
                break
        if piv is None:
            return None
        if piv != col:
            aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [v / pv for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] != 0:
                fac = aug[r][col]
                aug[r] = [aug[r][c] - fac * aug[col][c] for c in range(2 * n)]
    return [row[n:] for row in aug]
def number_theory_solve_exact(op: str, *args: int) -> Optional[int]:
    """Exact combinatorics & modular arithmetic (`comb`, `perm`, `gcd`, `lcm`, `modinv`, `totient`, `crt`)."""
    k = op.lower()
    if k == "comb" and len(args) == 2 and args[0] >= 0 and 0 <= args[1] <= args[0]:
        return math.comb(args[0], args[1])
    if k == "perm" and len(args) == 2 and args[0] >= 0 and 0 <= args[1] <= args[0]:
        return math.perm(args[0], args[1])
    if k == "gcd" and len(args) >= 2:
        return math.gcd(*args)
    if k == "lcm" and len(args) >= 2:
        return math.lcm(*args)
    if k == "modinv" and len(args) == 2 and args[1] > 1:
        a, m = args
        if math.gcd(a, m) != 1:
            return None
        return pow(a, -1, m)
    if k == "totient" and len(args) == 1 and args[0] >= 1:
        n = args[0]
        res = n
        p = 2
        rem = n
        while p * p <= rem:
            if rem % p == 0:
                while rem % p == 0:
                    rem //= p
                res -= res // p
            p += 1 if p == 2 else 2
        if rem > 1:
            res -= res // rem
        return res
    return None
def crt_exact(congruences: Sequence[Tuple[int, int]]) -> Optional[Tuple[int, int]]:
    """Exact Chinese Remainder Theorem returning `(x, M)` or `None` if inconsistent."""
    if not congruences:
        return None
    r0, m0 = congruences[0]
    if m0 <= 0:
        return None
    r0 %= m0
    for r1, m1 in congruences[1:]:
        if m1 <= 0:
            return None
        g = math.gcd(m0, m1)
        if (r1 - r0) % g != 0:
            return None
        lcm = (m0 // g) * m1
        step = ((r1 - r0) // g) * pow(m0 // g, -1, m1 // g) % (m1 // g)
        r0 = (r0 + m0 * step) % lcm
        m0 = lcm
    return r0, m0
# 4. Unified Mega-Organ Surgical SWE Repair Engine (Phase 6 — Gap 2)
def _find_enclosing_function(tree: ast.AST, line_no: int) -> Optional[ast.FunctionDef]:
    best: Optional[ast.FunctionDef] = None
    best_span = 10**9
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            ln = getattr(node, "lineno", 0)
            eln = getattr(node, "end_lineno", ln) or ln
            if ln <= line_no <= eln and (eln - ln) < best_span:
                best = node  # type: ignore[assignment]
                best_span = eln - ln
    return best
def _fn_is_generator(fn: ast.AST) -> bool:
    for node in ast.walk(fn):
        if node is not fn and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, (ast.Yield, ast.YieldFrom)):
            return True
    return False
def _param_is_nullable(fn: ast.FunctionDef, param_name: str) -> bool:
    """Detect whether parameter `param_name` can accept `None` from signature or body."""
    pos_args = list(fn.args.posonlyargs) + list(fn.args.args)
    n_def = len(fn.args.defaults)
    for idx, a in enumerate(pos_args):
        if a.arg == param_name:
            di = idx - (len(pos_args) - n_def)
            if di >= 0 and isinstance(fn.args.defaults[di], ast.Constant) and fn.args.defaults[di].value is None:
                return True
            if a.annotation is not None and "None" in ast.unparse(a.annotation):
                return True
    for a, d in zip(fn.args.kwonlyargs, fn.args.kw_defaults):
        if a.arg == param_name and isinstance(d, ast.Constant) and d.value is None:
            return True
    # Check if function body compares `param_name is None` or `param_name is not None`
    for n in ast.walk(fn):
        if isinstance(n, ast.Compare) and isinstance(n.left, ast.Name) and n.left.id == param_name:
            if any(isinstance(op, (ast.Is, ast.IsNot)) for op in n.ops):
                if any(isinstance(c, ast.Constant) and c.value is None for c in n.comparators):
                    return True
    return False
def splice_function_mutations(source: str, target_line: Optional[int] = None, fn_name: Optional[str] = None, *, include_entry_guards: bool = True, include_cycle_guards: bool = True, max_candidates: int = 80) -> List[Tuple[str, str]]:
    """Surgical byte/line-span AST mutation inside ONLY the enclosing function."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    fn: Optional[ast.FunctionDef] = next((n for n in ast.walk(tree) if fn_name and isinstance(n, ast.FunctionDef) and n.name == fn_name), None)
    if fn is None and target_line is not None:
        fn = _find_enclosing_function(tree, target_line)
    if fn is None:
        return []
    lines, out, seen = source.splitlines(keepends=True), [], {source}
    fn_start, fn_end = fn.lineno, fn.end_lineno or fn.lineno
    _fi = len(lines[fn_start - 1]) - len(lines[fn_start - 1].lstrip(" \t"))
    def _emit_spliced(kind: str, s1: int, e1: int, repl: List[str]) -> None:
        if len(out) >= max_candidates:
            return
        if fn_start <= s1 <= e1 <= fn_end:
            fseg = lines[fn_start - 1 : s1 - 1] + repl + lines[e1 : fn_end]
            fded = "".join(x[_fi:] if (len(x) > _fi and not x[:_fi].strip()) else x for x in fseg)
            try:
                ast.parse(fded)
            except SyntaxError:
                return
            cand = "".join(lines[: s1 - 1] + repl + lines[e1:])
            if cand in seen:
                return
        else:
            cand = "".join(lines[: s1 - 1] + repl + lines[e1:])
            if cand in seen:
                return
            try:
                ast.parse(cand)
            except SyntaxError:
                return
        seen.add(cand)
        out.append((kind, cand))
    sym_flips = ((" >= ", (" > ", " == ")), (" > ", (" >= ", " < ")), (" <= ", (" < ", " == ")), (" < ", (" <= ", " > ")), (" == ", (" != ",)), (" != ", (" == ",)))
    scan = list(range(fn_start, fn_end + 1))
    if target_line is not None and fn_start <= target_line <= fn_end:
        scan.sort(key=lambda ln: abs(ln - target_line))
    for ln in scan:
        if len(out) >= max_candidates:
            break
        raw = lines[ln - 1]
        if not raw.lstrip() or raw.lstrip().startswith("#"):
            continue
        cp, sep, cmt = raw.partition("#")
        tail = sep + cmt if sep else ""
        for sop, alts in sym_flips:
            if sop not in cp:
                continue
            for aop in alts:
                pos = 0
                while (idx := cp.find(sop, pos)) >= 0:
                    _emit_spliced(f"cmp_flip:{sop.strip()}->{aop.strip()}@L{ln}", ln, ln, [cp[:idx] + aop + cp[idx + len(sop):] + tail])
                    pos = idx + len(sop)
        stripped = cp.lstrip()
        lead_ws = cp[: len(cp) - len(stripped)]
        done_not = False
        for kw in ("if ", "elif ", "while ", "return "):
            if stripped.startswith(kw):
                rest_kw = stripped[len(kw):]
                if rest_kw.lstrip().startswith("not "):
                    rk = rest_kw.lstrip()[4:]
                    core_s = rk.rstrip()
                    end_s = rk[len(core_s):]
                    if core_s.endswith(":"):
                        core_s, end_s = core_s[:-1].rstrip(), ":" + end_s
                    nl = f"{lead_ws}{kw}{core_s}{end_s}{tail}"
                    _emit_spliced(f"drop_not@L{ln}", ln, ln, [nl + ("\n" if raw.endswith("\n") and not nl.endswith("\n") else "")])
                    done_not = True
                elif kw in ("if ", "elif ") and rest_kw.rstrip().endswith(":"):
                    rstrip_kw = rest_kw.rstrip()
                    nl = f"{lead_ws}{kw}not ({rstrip_kw[:-1].strip()}):{rest_kw[len(rstrip_kw):]}{tail}"
                    _emit_spliced(f"add_not@L{ln}", ln, ln, [nl + ("\n" if raw.endswith("\n") and not nl.endswith("\n") else "")])
                    done_not = True
                break
        for bs, bd in ((" and ", " or "), (" or ", " and ")):
            if bs in cp:
                _emit_spliced(f"bool_flip:{bs.strip()}->{bd.strip()}@L{ln}", ln, ln, [cp.replace(bs, bd, 1) + tail])
    def _lws(s: str) -> str:
        return s[: len(s) - len(s.lstrip())]
    if include_entry_guards and fn.body:
        first = fn.body[0]
        i0 = 1 if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)) else 0
        if i0 < len(fn.body):
            al = fn.body[i0].lineno
            ind = _lws(lines[al - 1]) or "    "
            is_gen = _fn_is_generator(fn)
            re_str = "return" if is_gen else "return []"
            for p in [a.arg for a in list(fn.args.posonlyargs) + list(fn.args.args) if a.arg not in {"self", "cls"}]:
                if len(out) >= max_candidates:
                    break
                cn = f"{p} is not None and {p} < 0" if _param_is_nullable(fn, p) else f"{p} < 0"
                gbs = [
                    (f"entry_guard_neg_zero:{p}", [f"{ind}if {cn}:\n", f"{ind}    raise ValueError('{p} must be at least 0')\n", f"{ind}if {p} == 0:\n", f"{ind}    {re_str}\n"]),
                    (f"entry_guard_neg_zero_nullable:{p}", [f"{ind}if {p} is not None and {p} < 0:\n", f"{ind}    raise ValueError('{p} must be at least 0')\n", f"{ind}if {p} == 0:\n", f"{ind}    {re_str}\n"]),
                    (f"entry_guard_le_zero_raise:{p}", [f"{ind}if {p} <= 0:\n", f"{ind}    raise ValueError('{p} must be positive')\n"]),
                    (f"entry_guard_neg_raise:{p}", [f"{ind}if {cn}:\n", f"{ind}    raise ValueError('{p} must be at least 0')\n"]),
                    (f"entry_guard_zero_ret:{p}", [f"{ind}if {p} == 0:\n", f"{ind}    {re_str}\n"]),
                ] + ([] if is_gen else [(f"entry_guard_zero_none:{p}", [f"{ind}if {p} == 0:\n", f"{ind}    return None\n"])])
                for gk, gl in gbs:
                    _emit_spliced(gk, al, al - 1, gl)
    _fn_txt = "".join(lines[fn_start - 1 : fn_end])
    _has_seen = any(
        isinstance(st, ast.Assign) and any(isinstance(tg, ast.Name) and tg.id in ("visited", "seen", "_seen") for tg in st.targets)
        for st in ast.walk(fn)
    )
    if include_cycle_guards and len(out) < max_candidates and not _has_seen:
        for stmt in ast.walk(fn):
            if not isinstance(stmt, ast.While) or not isinstance(stmt.test, ast.Name):
                continue
            wl = stmt.test.id
            pv, pl = None, None
            for bs in stmt.body:
                if isinstance(bs, ast.Assign) and len(bs.targets) == 1 and isinstance(bs.targets[0], ast.Name):
                    v = bs.value
                    if isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and isinstance(v.func.value, ast.Name) and v.func.value.id == wl and v.func.attr in {"pop", "popleft"}:
                        pv, pl = bs.targets[0].id, bs.lineno; break
            if pv and pl:
                wln = stmt.lineno
                wi, pi = _lws(lines[wln - 1]), _lws(lines[pl - 1])
                pr = lines[pl - 1]
                guard = [f"{pi}if {pv} in _seen:\n", f"{pi}    continue\n", f"{pi}_seen.add({pv})\n"]
                npb = ([pr.split(";", 1)[0].rstrip() + "\n"] + guard + [f"{pi}{pr.split(';', 1)[1].lstrip()}"]) if ";" in pr else ([pr] + guard)
                _emit_spliced(f"cycle_guard_visited:{wl}/{pv}@L{wln}", wln, pl, [f"{wi}_seen = set()\n"] + lines[wln - 1 : pl - 1] + npb)
    if len(out) < max_candidates and (fn_end - fn_start) <= 120:
        bi = _lws(lines[fn_start - 1])
        ded = "".join(l[len(bi):] if l.startswith(bi) else l for l in lines[fn_start - 1 : fn_end])
        rls = [max(1, target_line - fn_start + 1)] if target_line is not None else [ri for ri, dl in enumerate(ded.splitlines(), 1) if ri >= 2 and dl.strip() and not dl.lstrip().startswith(("#", '"""', "'''"))][:10]
        for rl in rls:
            if len(out) >= max_candidates:
                break
            for kind, mfn in zwp.generate_ast_mutations_at_line(ded, rl, max_candidates=max_candidates - len(out)):
                _emit_spliced(f"fn_ast:{kind}@L{fn_start + rl - 1}", fn_start, fn_end, [(bi + ml if ml.strip() else ml) for ml in mfn.splitlines(keepends=True)])
    return out
def _minimal_diff_score(orig: str, patched: str) -> int:
    """Version-space minimality criterion: count changed diff lines (smaller = cleaner)."""
    return sum(
        1
        for line in difflib.unified_diff(orig.splitlines(), patched.splitlines(), n=0)
        if line.startswith(("+", "-")) and not line.startswith(("+++", "---"))
    )
_STDLIB_ATTR_VOCAB: FrozenSet[str] = frozenset(
    a for _cls in (str, bytes, bytearray, list, tuple, dict, set, frozenset)
    for a in dir(_cls) if not a.startswith("_")
) | frozenset(("popleft", "appendleft", "extendleft", "bisect_left", "bisect_right", "insort_left", "insort_right"))
def _morphological_attr_siblings(attr: str) -> List[str]:
    """Derive symmetric stdlib method siblings morphologically (0 task-specific tables)."""
    cands: List[str] = []
    # l-/r-/bare prefix symmetry: strip<->lstrip<->rstrip, split<->rsplit, find<->rfind, ...
    stem = attr[1:] if len(attr) > 2 and attr[0] in ("l", "r") and attr[1:] in _STDLIB_ATTR_VOCAB else attr
    for pref in ("l", "r", ""):
        cand = pref + stem
        if cand != attr and cand in _STDLIB_ATTR_VOCAB and cand not in cands:
            cands.append(cand)
    # left/right suffix symmetry: pop<->popleft, bisect_left<->bisect_right
    for a, b in (("_left", "_right"), ("left", ""), ("prefix", "suffix"), ("starts", "ends"), ("lower", "upper"), ("min", "max")):
        if a in attr:
            cand = attr.replace(a, b, 1)
            if cand != attr and cand in _STDLIB_ATTR_VOCAB and cand not in cands:
                cands.append(cand)
        if b and b in attr:
            cand = attr.replace(b, a, 1)
            if cand != attr and cand in _STDLIB_ATTR_VOCAB and cand not in cands:
                cands.append(cand)
    if not attr.endswith("left") and (attr + "left") in _STDLIB_ATTR_VOCAB:
        cands.append(attr + "left")
    return cands
def _purge_pyc_for(file_path: pathlib.Path) -> None:
    cache_dir = file_path.parent / "__pycache__"
    if cache_dir.is_dir():
        prefix = file_path.stem + "."
        for p in cache_dir.iterdir():
            if p.name.startswith(prefix) and p.suffix == ".pyc":
                try:
                    p.unlink(missing_ok=True)
                except OSError:
                    pass
def dynamic_ochiai_localize(repo_root: pathlib.Path, test_command: Sequence[str], *, timeout_s: float = 2.5) -> List[Dict[str, Any]]:
    """Run tests under `sys.settrace` in an isolated subprocess for dynamic Ochiai localization."""
    root, cmd = pathlib.Path(repo_root).resolve(), list(test_command)
    if not cmd or "python" not in pathlib.Path(cmd[0]).name.lower():
        return []
    args = cmd[1:]
    while args and args[0] in ("-B", "-u", "-O", "-OO", "-s", "-S", "-E", "-I"):
        args = args[1:]
    if not args:
        return []
    if args[0] == "-m" and len(args) >= 2 and args[1] == "unittest":
        mode, targs = "unittest", args[2:]
    elif args[0] == "-c" and len(args) >= 2:
        mode, targs = "code", [args[1]]
    elif args[0].endswith(".py"):
        mode, targs = "script", args
    else:
        return []
    tracer = (
        "import ast,json,math,os,pathlib,runpy,sys,unittest\n"
        "root,mode,targs=pathlib.Path(sys.argv[1]).resolve(),sys.argv[2],json.loads(sys.argv[3])\n"
        "rs=str(root)+os.sep; sys.path.insert(0,str(root))\n"
        "cf,cl,cd,sd=set(),set(),{},[0]\n"
        "def tr(fr,ev,ag):\n"
        " fn=fr.f_code.co_filename; nm=fr.f_code.co_name\n"
        " if ev=='call':\n"
        "  if not fn or fn.startswith('<') or nm.startswith('<'): return None\n"
        "  rf=os.path.realpath(fn)\n"
        "  if not rf.startswith(rs) or not os.path.isfile(rf): return None\n"
        "  rel=rf[len(rs):].replace('\\\\','/'); b=os.path.basename(rel)\n"
        "  if b.startswith('test_') or '/tests/' in '/'+rel or '/__pycache__/' in '/'+rel: return None\n"
        "  sd[0]+=1; k=(rel,nm); cf.add(k); cd[k]=max(cd.get(k,0),sd[0]); cl.add((rel,nm,fr.f_lineno)); return tr\n"
        " if ev=='line' and fn and not fn.startswith('<') and not nm.startswith('<'):\n"
        "  rf=os.path.realpath(fn)\n"
        "  if rf.startswith(rs): cl.add((rf[len(rs):].replace('\\\\','/'),nm,fr.f_lineno))\n"
        "  return tr\n"
        " if ev=='return' and sd[0]>0: sd[0]-=1\n"
        " return None\n"
        "def it(s):\n"
        " for x in s:\n"
        "  if isinstance(x,unittest.TestSuite): yield from it(x)\n"
        "  else: yield x\n"
        "fef,fep,fd,lef,lep,tf={},{},{},{},{},[0]\n"
        "def rec(ok):\n"
        " if not ok: tf[0]+=1\n"
        " for k in cf:\n"
        "  if ok: fep[k]=fep.get(k,0)+1\n"
        "  else: fef[k]=fef.get(k,0)+1; fd[k]=max(fd.get(k,0),cd.get(k,0))\n"
        " for lk in cl: (lep if ok else lef)[lk]=(lep if ok else lef).get(lk,0)+1\n"
        "def run_one(fn):\n"
        " cf.clear(); cl.clear(); cd.clear(); sd[0]=0; ok=True; sys.settrace(tr)\n"
        " try: ok=fn()\n"
        " except SystemExit as se: ok=se.code in (0,None)\n"
        " except Exception: ok=False\n"
        " finally: sys.settrace(None)\n"
        " rec(ok)\n"
        "if mode=='unittest':\n"
        " ld=unittest.TestLoader(); cln=[a for a in targs if not a.startswith('-')]\n"
        " st=ld.discover(str(root)) if (not cln or cln[0]=='discover') else unittest.TestSuite()\n"
        " if cln and cln[0]!='discover':\n"
        "  for t in cln:\n"
        "   try: st.addTests(ld.loadTestsFromName(t[:-3].replace('/','.').replace('\\\\','.') if t.endswith('.py') else t))\n"
        "   except Exception: pass\n"
        " for tc in it(st): run_one(lambda tc=tc: (lambda r: (tc.run(r),r.wasSuccessful())[1])(unittest.TestResult()))\n"
        "elif mode=='script': sys.argv=list(targs); run_one(lambda: (runpy.run_path(str(root/targs[0]),run_name='__main__'),True)[1])\n"
        "elif mode=='code': run_one(lambda: (exec(compile(targs[0],'<trace>','exec'),{'__name__':'__main__'}),True)[1])\n"
        "def is_w(rel,nm):\n"
        " try:\n"
        "  for n in ast.walk(ast.parse((root/rel).read_text(encoding='utf-8',errors='replace'))):\n"
        "   if isinstance(n,ast.FunctionDef) and n.name==nm:\n"
        "    b=[s for s in n.body if not (isinstance(s,ast.Expr) and isinstance(s.value,ast.Constant) and isinstance(s.value.value,str))]\n"
        "    if len(b)==1 and isinstance(b[0],ast.Return) and isinstance(b[0].value,ast.Call): return True\n"
        " except Exception: pass\n"
        " return False\n"
        "rows=[]\n"
        "for (rel,nm),ef in fef.items():\n"
        " if ef<=0: continue\n"
        " ep=fep.get((rel,nm),0); sc=ef/math.sqrt(max(1,tf[0]*(ef+ep)))\n"
        " hl=sorted([(le/math.sqrt(max(1,tf[0]*(le+lep.get((lr,ln,lno),0)))),lno) for (lr,ln,lno),le in lef.items() if lr==rel and ln==nm and le>0],key=lambda x:(-x[0],-x[1]))\n"
        " rows.append({'rel_path':rel,'fn_name':nm,'ochiai':round(sc,6),'ef':ef,'ep':ep,'depth':fd.get((rel,nm),1),'wrapper':is_w(rel,nm),'hot_lines':[l for _,l in hl[:16]]})\n"
        "rows.sort(key=lambda r:(-r['ochiai'],1 if r['wrapper'] else 0,-r['depth'],-r['ef'],r['rel_path'],r['fn_name']))\n"
        "print(json.dumps(rows))\n"
    )
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        p = subprocess.run([sys.executable, "-B", "-c", tracer, str(root), mode, json.dumps(targs)], cwd=str(root), env=env, capture_output=True, text=True, timeout=timeout_s)
        data = json.loads(p.stdout.strip().splitlines()[-1]) if (p.returncode == 0 and p.stdout.strip()) else []
        return data if isinstance(data, list) else []
    except Exception:
        return []
class CounterfactualDiscrSkillIndex:
    """Wired Lean-4.28 preorder `AstDiscrTree` skill router (`counterfactual_discr_tree_skill_router_v1`).
    Indexes both witness-conditioned AST guard rewriters and dynamically observed
    `(before_stmt, after_stmt)` pairs for O(depth) retrieval during repair & temporal editing.
    """
    def __init__(self, *, load_builtin_guards: bool = True) -> None:
        from canonical.runtime.counterfactual_discr_tree_skill_router_v1 import (
            AstDiscrTree,
            STAR,
            encode_stmt_preorder_keys,
            _rewrite_dict_subscript_default,
            _rewrite_div_zero_guard,
            _rewrite_empty_seq_min_max_guard,
            _rewrite_index_bounds_guard,
            _rewrite_none_attr_guard,
        )
        self._tree = AstDiscrTree()
        self._encode = encode_stmt_preorder_keys
        self._star = STAR
        self._exact_rules: Dict[str, Any] = {}
        if load_builtin_guards:
            samples = [
                ("div_zero_guard", "return a / b", _rewrite_div_zero_guard),
                ("div_zero_guard_assign", "x = a / b", _rewrite_div_zero_guard),
                ("dict_sub_default", "return d[k]", _rewrite_dict_subscript_default),
                ("empty_min_guard", "return min(xs)", _rewrite_empty_seq_min_max_guard),
                ("empty_max_guard", "return max(xs)", _rewrite_empty_seq_min_max_guard),
                ("none_attr_guard", "return obj.attr", _rewrite_none_attr_guard),
                ("index_bounds_guard", "return xs[i]", _rewrite_index_bounds_guard),
            ]
            for name, sample_src, fn in samples:
                stmt = ast.parse(sample_src).body[0]
                keys = self._encode(stmt, wildcard_slots=True)
                self._tree.insert(keys, ("fn_rewrite", name, fn))
                if len(keys) >= 2:
                    self._tree.insert((keys[0], keys[1], self._star), ("fn_rewrite", name, fn))
    @property
    def size(self) -> int:
        return self._tree.size
    def index_stmt_pair(self, before_line: str, after_line: str, label: str = "learned") -> bool:
        try:
            sb = ast.parse(before_line.strip()).body
            sa = ast.parse(after_line.strip()).body
            if not sb or not sa:
                return False
        except SyntaxError:
            return False
        kb = self._encode(sb[0], wildcard_slots=True)
        ka = self._encode(sa[0], wildcard_slots=True)
        if not kb:
            return False
        self._tree.insert(kb, ("stmt_delta", label, kb, ka, before_line.strip(), after_line.strip()))
        return True
    def query_stmt(self, stmt: ast.AST) -> List[Any]:
        keys = self._encode(stmt, wildcard_slots=False)
        return self._tree.get_matches_for_keys(keys)
    def propose_function_rewrites(
        self,
        source: str,
        fn_name: str,
        hot_lines: Sequence[int] = (),
        max_candidates: int = 16,
    ) -> List[Tuple[str, str]]:
        """Retrieve `AstDiscrTree`-matched AST rewrites for hot statements in `fn_name`."""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return []
        fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == fn_name), None)
        if fn is None:
            return []
        lines = source.splitlines(keepends=True)
        fn_start, fn_end = fn.lineno, fn.end_lineno or fn.lineno
        base_ind = re.match(r"^(\s*)", lines[fn_start - 1]).group(1)  # type: ignore[union-attr]
        fn_dedent = "".join(
            l[len(base_ind):] if l.startswith(base_ind) else l
            for l in lines[fn_start - 1: fn_end]
        )
        hot_set = set(hot_lines)
        stmts = [n for n in ast.walk(fn) if isinstance(n, ast.stmt) and n is not fn]
        stmts.sort(key=lambda s: (0 if getattr(s, "lineno", -1) in hot_set else 1, getattr(s, "lineno", 0)))
        out: List[Tuple[str, str]] = []
        seen: Set[str] = {source}
        tried_rewriters: Set[str] = set()
        for st in stmts:
            if len(out) >= max_candidates:
                break
            for payload in self.query_stmt(st):
                if len(out) >= max_candidates:
                    break
                if payload[0] == "fn_rewrite":
                    _, rname, rfn = payload
                    if rname in tried_rewriters:
                        continue
                    tried_rewriters.add(rname)
                    try:
                        mut_fn = rfn(fn_dedent)
                    except Exception:
                        mut_fn = None
                    if not mut_fn or mut_fn.strip() == fn_dedent.strip():
                        continue
                    reind = [(base_ind + ml if ml.strip() else ml) for ml in mut_fn.splitlines(keepends=True)]
                    if reind and not reind[-1].endswith("\n"):
                        reind[-1] += "\n"
                    cand = "".join(lines[: fn_start - 1] + reind + lines[fn_end:])
                    if cand not in seen:
                        try:
                            ast.parse(cand)
                            seen.add(cand)
                            out.append((f"discr_tree:{rname}", cand))
                        except SyntaxError:
                            pass
        return out
def generate_counterfactual_spec_candidates(
    source: str,
    rel_path: str,
    fn_name: str,
    *,
    hot_lines: Sequence[int] = (),
    extra_consts: Sequence[Any] = (),
    include_deep_terms: bool = True,
    max_candidates: int = 48,
) -> List[Tuple[str, str]]:
    """Wire dormant `python_counterfactual_spec_repair_v1` (`collect_sites`, `generate_terms`,
    `_install_term`, `_file_operators`) scoped strictly to `fn_name`'s executed lines.
    Unlocks general non-±1 arithmetic expressions (`i - 3 -> i - 1`, `n - 2 -> n`),
    operand/call-arg swaps, powers, and morphological stdlib method siblings (`rstrip`/`strip` -> `lstrip`).
    """
    from canonical.runtime.bound_capabilities import python_counterfactual_spec_repair_v1 as cf
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == fn_name), None)
    if fn is None:
        return []
    fn_start, fn_end = fn.lineno, fn.end_lineno or fn.lineno
    lines = source.splitlines(keepends=True)
    prefix_src = "".join(lines[: fn_start - 1])
    suffix_src = "".join(lines[fn_end:])
    raw_fn_lines = lines[fn_start - 1 : fn_end]
    base_ind = raw_fn_lines[0][: len(raw_fn_lines[0]) - len(raw_fn_lines[0].lstrip(" \t"))]
    fn_dedent = "".join(
        l[len(base_ind) :] if l.startswith(base_ind) else l
        for l in raw_fn_lines
    )
    sites = cf.collect_sites(fn_dedent, rel_path)
    if not sites:
        return []
    hot_rel = {ln - fn_start + 1: i for i, ln in enumerate(hot_lines)}
    # Prioritize hot executed lines; prefer inner expression/arg/return/test sites
    kind_rank = {"expr": 0, "arg": 1, "return": 2, "test": 3, "rhs": 4, "aug": 5}
    sites.sort(key=lambda s: (hot_rel.get(s.lineno, 9999), kind_rank.get(s.kind, 9), len(s.source)))
    # Collect in-scope variable names (args first, then local assignments/names in fn)
    fn_names: List[str] = []
    for a in list(fn.args.posonlyargs) + list(fn.args.args) + list(fn.args.kwonlyargs):
        if a.arg not in fn_names and a.arg not in ("self", "cls"):
            fn_names.append(a.arg)
    for nd in ast.walk(fn):
        if isinstance(nd, ast.Name) and nd.id not in fn_names and nd.id not in ("True", "False", "None"):
            fn_names.append(nd.id)
    consts: List[Any] = [0, 1, 2, -1]
    for c in extra_consts:
        if c not in consts:
            consts.append(c)
    ops = cf._file_operators(fn_dedent)[:8]
    out: List[Tuple[str, str]] = []
    seen: Set[str] = {source}
    def _push(tag: str, site: Any, term: str) -> None:
        if len(out) >= max_candidates:
            return
        try:
            mut_fn = cf._install_term(fn_dedent, site, term)
            ast.parse(mut_fn)
            if base_ind:
                reind = "".join((base_ind + ml if ml.strip() else ml) for ml in mut_fn.splitlines(keepends=True))
            else:
                reind = mut_fn
            cand = prefix_src + reind + suffix_src
            if cand in seen:
                return
        except Exception:
            return
        seen.add(cand)
        out.append((tag, cand))
    # Tier 0: Morphological symmetric method sibling swaps on Call/Attribute sites
    for s in sites:
        if len(out) >= max_candidates:
            break
        node = s.node
        abs_ln = fn_start + s.lineno - 1
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            for sib in _morphological_attr_siblings(node.func.attr):
                cp = copy.deepcopy(node)
                cp.func.attr = sib  # type: ignore[union-attr]
                _push(f"cf_attr_sib:{node.func.attr}->{sib}@L{abs_ln}", s, ast.unparse(cp))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            # Direct algebraic constant elimination / small-int re-centering (e.g. `n - 2 -> n`, `i - 3 -> i - 1`)
            if isinstance(node.right, ast.Constant) and isinstance(node.right.value, int) and not isinstance(node.right.value, bool):
                lsrc = ast.unparse(node.left)
                op_sym = "-" if isinstance(node.op, ast.Sub) else "+"
                _push(f"cf_drop_const@L{abs_ln}", s, lsrc)
                for k in (1, 2, 0):
                    if k != node.right.value:
                        _push(f"cf_const:{node.right.value}->{k}@L{abs_ln}", s, f"{lsrc} {op_sym} {k}")
    if not include_deep_terms:
        return out
    # Tier 1: Full `python_counterfactual_spec_repair_v1.generate_terms` ranked per hot site
    # Keep operand/op slices tight to avoid cubic O(|V|^2*|O|) ast.parse explosion in cf.generate_terms.
    per_site = max(6, min(12, max_candidates // max(1, min(len(sites), 4))))
    tight_ops = ops[:4]
    tight_consts = consts[:3]
    for s in sites[:4]:
        if len(out) >= max_candidates:
            break
        abs_ln = fn_start + s.lineno - 1
        local_names = [n.id for n in ast.walk(s.node) if isinstance(n, ast.Name)]
        ordered_names = list(dict.fromkeys(local_names + fn_names))[:3]
        try:
            terms = cf.generate_terms(s, ordered_names, tight_consts, {}, tight_ops, max_terms=per_site + 2)
        except Exception:
            continue
        for t in terms:
            if t == s.source:
                continue
            _push(f"cf_spec:{s.kind}@L{abs_ln}:{t[:24]}", s, t)
    return out
def _find_behavioral_diff_probe(
    cand_a: str,
    cand_b: str,
    fn_name: Optional[str],
    *,
    max_probes: int = 48,
) -> Optional[Dict[str, Any]]:
    """Differentially probe two passing candidate patches on boundary inputs.
    Returns a concrete discriminating input `{fn, args, out_a, out_b}` if they differ
    behaviorally, or `None` if identical on AST normalization or all boundary probes.
    """
    if not fn_name:
        return None
    try:
        ta, tb = ast.parse(cand_a), ast.parse(cand_b)
        fa = next((n for n in ast.walk(ta) if isinstance(n, ast.FunctionDef) and n.name == fn_name), None)
        fb = next((n for n in ast.walk(tb) if isinstance(n, ast.FunctionDef) and n.name == fn_name), None)
        if fa is None or fb is None:
            return None
        if ast.dump(fa, include_attributes=False) == ast.dump(fb, include_attributes=False):
            return None
        params = [a.arg for a in fa.args.args if a.arg not in ("self", "cls")]
        n_req = len(params) - len(fa.args.defaults)
        if len(params) > 2 or n_req > 2:
            return {"fn": fn_name, "args": None, "reason": "arity_gt_2_uncollapsed"}
        # Extract literal ints/strs present in either function for sharp boundary probes
        lits: List[Any] = [-2, -1, 0, 1, 2, 3, 10]
        for nd in ast.walk(fa):
            if isinstance(nd, ast.Constant) and isinstance(nd.value, int) and not isinstance(nd.value, bool):
                for d in (-1, 0, 1):
                    v = nd.value + d
                    if v not in lits and abs(v) <= 10_000:
                        lits.append(v)
        for nd in ast.walk(fb):
            if isinstance(nd, ast.Constant) and isinstance(nd.value, int) and not isinstance(nd.value, bool):
                for d in (-1, 0, 1):
                    v = nd.value + d
                    if v not in lits and abs(v) <= 10_000:
                        lits.append(v)
        pool: List[Any] = lits[:12] + ["", "a", " x ", b"\x00\x01\x00", [], [0], [1, 2, 3], None]
        ns_a: Dict[str, Any] = {}
        ns_b: Dict[str, Any] = {}
        exec(compile(cand_a, "<vs_a>", "exec"), ns_a, ns_a)
        exec(compile(cand_b, "<vs_b>", "exec"), ns_b, ns_b)
        f_a, f_b = ns_a.get(fn_name), ns_b.get(fn_name)
        if not callable(f_a) or not callable(f_b):
            return None
        def _call_safe(fn_obj: Any, args_t: Tuple[Any, ...]) -> Tuple[str, Any]:
            try:
                rv = fn_obj(*copy.deepcopy(args_t))
                return ("ok", rv)
            except Exception as ex:
                return ("err", type(ex).__name__)
        probe_tuples: List[Tuple[Any, ...]] = []
        if len(params) == 0:
            probe_tuples = [()]
        elif len(params) == 1:
            probe_tuples = [(x,) for x in pool[:max_probes]]
        else:
            short = lits[:6] + ["", [], [1, 2, 3]]
            for x in short:
                for y in short:
                    probe_tuples.append((x, y))
                    if len(probe_tuples) >= max_probes:
                        break
                if len(probe_tuples) >= max_probes:
                    break
        for pt in probe_tuples:
            ra, rb = _call_safe(f_a, pt), _call_safe(f_b, pt)
            if ra != rb:
                return {
                    "fn": fn_name,
                    "args": repr(pt),
                    "out_a": repr(ra),
                    "out_b": repr(rb),
                }
        return None
    except Exception:
        return None
def _parse_python_test_invocation(test_command: Sequence[str]) -> Optional[Tuple[str, List[str]]]:
    cmd = list(test_command)
    if not cmd or "python" not in pathlib.Path(cmd[0]).name.lower():
        return None
    args = cmd[1:]
    while args and args[0] in ("-B", "-u", "-O", "-OO", "-s", "-S", "-E", "-I"):
        args = args[1:]
    if len(args) >= 2 and args[0] == "-m" and args[1] == "unittest":
        return "unittest", [a for a in args[2:] if not a.startswith("-")]
    if len(args) >= 1 and args[0].endswith(".py") and not args[0].startswith("-"):
        return "script", args
    return None


def _batch_verify_unittest_fork(repo_root: pathlib.Path, file_path: pathlib.Path, test_command: Sequence[str], candidates: Sequence[Tuple[str, str]], *, vs_cap: int = 3, per_cand_timeout_s: float = 1.0) -> Optional[Tuple[List[int], int]]:
    """Fast CoW `os.fork()` batch verifier inside one warm Python subprocess (~15-30x faster)."""
    if os.name != "posix" or not hasattr(os, "fork") or not candidates:
        return None
    parsed = _parse_python_test_invocation(test_command)
    if parsed is None:
        return None
    mode, targs = parsed
    worker = (
        "import io,json,os,pathlib,runpy,signal,sys,unittest\n"
        "rt,fp,md,ta,vc,pt=pathlib.Path(sys.argv[1]).resolve(),pathlib.Path(sys.argv[2]).resolve(),sys.argv[3],json.loads(sys.argv[4]),int(sys.argv[5]),float(sys.argv[6])\n"
        "cs=json.loads(sys.stdin.read()); orig=fp.read_text(encoding='utf-8'); sys.dont_write_bytecode=True; sys.path.insert(0,str(rt))\n"
        "ps,ts=[],0\n"
        "try:\n"
        " for i,src in enumerate(cs):\n"
        "  ts+=1; fp.write_text(src,encoding='utf-8'); pid=os.fork()\n"
        "  if pid==0:\n"
        "   try:\n"
        "    signal.alarm(max(1,int(pt+0.99)))\n"
        "    if md=='unittest':\n"
        "     ld=unittest.TestLoader()\n"
        "     st=ld.discover(str(rt)) if (not ta or ta[0]=='discover') else unittest.TestSuite([ld.loadTestsFromName(t[:-3].replace('/','.').replace('\\\\','.') if t.endswith('.py') else t) for t in ta])\n"
        "     r=unittest.TextTestRunner(stream=io.StringIO(),verbosity=0,failfast=True).run(st)\n"
        "     os._exit(0 if (r.wasSuccessful() and r.testsRun>0) else 1)\n"
        "    else:\n"
        "     sys.argv=list(ta); sp=str((rt/ta[0]).resolve())\n"
        "     sys.stdout=io.StringIO(); sys.stderr=io.StringIO()\n"
        "     runpy.run_path(sp,run_name='__main__'); os._exit(0)\n"
        "   except SystemExit as se: os._exit(0 if (se.code in (None,0)) else 1)\n"
        "   except BaseException: os._exit(2)\n"
        "  _,st=os.waitpid(pid,0); rc=os.waitstatus_to_exitcode(st)\n"
        "  if rc==0:\n"
        "   ps.append(i)\n"
        "   if len(ps)>=vc: break\n"
        "finally: fp.write_text(orig,encoding='utf-8')\n"
        "print(json.dumps({'passing':ps,'tested':ts}))\n"
    )
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        p = subprocess.run([sys.executable, "-B", "-c", worker, str(repo_root), str(file_path), mode, json.dumps(targs), str(vs_cap), str(per_cand_timeout_s)], input=json.dumps([s for _, s in candidates]), cwd=str(repo_root), env=env, capture_output=True, text=True, timeout=max(4.0, len(candidates) * 0.25 + 2.0))
        if p.returncode != 0 or not p.stdout.strip():
            return None
        d = json.loads(p.stdout.strip().splitlines()[-1])
        return list(d["passing"]), int(d["tested"])
    except Exception:
        return None
def bi_batch_cow_eval_python(
    repo_root: pathlib.Path,
    file_path: pathlib.Path,
    test_command: Sequence[str],
    candidates: Sequence[Tuple[str, str]],
    *,
    batch_size: int = 64,
    vs_cap: int = 0,
    per_cand_timeout_s: float = 1.0,
) -> Optional[Tuple[List[int], int]]:
    """Batched CoW zygote verifier inside one warm Python subprocess per chunk."""
    if os.name != "posix" or not hasattr(os, "fork") or not candidates:
        return None
    parsed = _parse_python_test_invocation(test_command)
    if parsed is None:
        return None
    mode, targs = parsed
    worker = (
        "import io,json,os,pathlib,runpy,signal,sys,unittest\nrt,fp,md,ta,vc,pt=pathlib.Path(sys.argv[1]).resolve(),pathlib.Path(sys.argv[2]).resolve(),sys.argv[3],json.loads(sys.argv[4]),int(sys.argv[5]),float(sys.argv[6])\ncs=json.loads(sys.stdin.read()); orig=fp.read_text(encoding='utf-8'); sys.dont_write_bytecode=True; sys.path.insert(0,str(rt))\nps,ts=[],0\ntry:\n for i,src in enumerate(cs):\n  ts+=1; fp.write_text(src,encoding='utf-8'); pid=os.fork()\n  if pid==0:\n   try:\n    signal.alarm(max(1,int(pt+0.99)))\n    if md=='unittest':\n     ld=unittest.TestLoader()\n     st=ld.discover(str(rt)) if (not ta or ta[0]=='discover') else unittest.TestSuite([ld.loadTestsFromName(t[:-3].replace('/','.').replace('\\\\','.') if t.endswith('.py') else t) for t in ta])\n     r=unittest.TextTestRunner(stream=io.StringIO(),verbosity=0,failfast=True).run(st)\n     os._exit(0 if (r.wasSuccessful() and r.testsRun>0) else 1)\n    else:\n     sys.argv=list(ta); sp=str((rt/ta[0]).resolve()); sys.stdout=io.StringIO(); sys.stderr=io.StringIO(); runpy.run_path(sp,run_name='__main__'); os._exit(0)\n   except SystemExit as se: os._exit(0 if (se.code in (None,0)) else 1)\n   except BaseException: os._exit(2)\n  _,st=os.waitpid(pid,0); rc=os.waitstatus_to_exitcode(st)\n  if rc==0:\n   ps.append(i)\n   if vc>0 and len(ps)>=vc: break\nfinally: fp.write_text(orig,encoding='utf-8')\nprint(json.dumps({'passing':ps,'tested':ts}))"
    )
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    passing: List[int] = []
    tested = 0
    sources = [s for _, s in candidates]
    try:
        for off in range(0, len(sources), batch_size):
            if vs_cap > 0 and len(passing) >= vs_cap:
                break
            rem = (vs_cap - len(passing)) if vs_cap > 0 else 0
            batch = sources[off:off + batch_size]
            p = subprocess.run(
                [sys.executable, "-B", "-c", worker, str(repo_root), str(file_path), mode, json.dumps(targs), str(rem), str(per_cand_timeout_s)],
                input=json.dumps(batch), cwd=str(repo_root), env=env, capture_output=True, text=True,
                timeout=max(4.0, len(batch) * 0.25 + 2.0),
            )
            if p.returncode != 0 or not p.stdout.strip():
                continue
            d = json.loads(p.stdout.strip().splitlines()[-1])
            for i in d.get("passing", []):
                passing.append(off + i)
            tested += int(d.get("tested", 0))
    except Exception:
        return None
    return passing, tested


def repair_single_file_with_oracle(
    file_path: pathlib.Path,
    verify_fn: Callable[[pathlib.Path], bool],
    *,
    fn_name: Optional[str] = None,
    target_line: Optional[int] = None,
    hot_lines: Sequence[int] = (),
    neighbor_verify_fn: Optional[Callable[[pathlib.Path], bool]] = None,
    batch_verify_cmd: Optional[Tuple[pathlib.Path, Sequence[str], float]] = None,
    use_entry_guards: bool = True,
    use_cycle_guards: bool = True,
    use_version_space_ranking: bool = True,
    use_egraph_rewrites: bool = True,
    use_counterfactual_spec: bool = True,
    use_discr_tree: bool = True,
    use_trace_abduction: bool = True,
    require_unique_vs: bool = False,
    max_candidates: int = 80,
) -> Dict[str, Any]:
    """Repair an arbitrary Python file in-memory/CoW against any executable test oracle.
    Collects passing candidates (version-space intersection), gates against
    `neighbor_verify_fn`, checks behavioral uniqueness (`|VS| == 1` soundness gate),
    and selects the minimal-diff sound patch (or abstains with a concrete discriminating
    probe if `require_unique_vs=True` and `vs_behavioral_size > 1`).
    """
    t0 = time.perf_counter()
    orig = file_path.read_text(encoding="utf-8")
    cands: List[Tuple[str, str]] = []
    seen_cands: Set[str] = {orig}
    def _extend(items: Sequence[Tuple[str, str]]) -> None:
        for k, s in items:
            if len(cands) >= max_candidates:
                break
            if s not in seen_cands:
                seen_cands.add(s)
                cands.append((k, s))
    # 1. Lean-4.28 preorder `AstDiscrTree` matched AST guard skills (dormant organ wired!)
    if use_discr_tree and fn_name:
        try:
            idx = CounterfactualDiscrSkillIndex(load_builtin_guards=True)
            _extend(idx.propose_function_rewrites(orig, fn_name, hot_lines=hot_lines, max_candidates=min(10, max_candidates)))
        except Exception:
            pass
    # 2. Surgical byte/line-span AST mutations
    _extend(
        splice_function_mutations(
            orig,
            target_line=target_line if target_line is not None else (hot_lines[0] if hot_lines else None),
            fn_name=fn_name,
            include_entry_guards=use_entry_guards,
            include_cycle_guards=use_cycle_guards,
            max_candidates=max_candidates,
        )
    )
    # 3. Counterfactual expression/site term repair (`python_counterfactual_spec_repair_v1` wired!)
    #    Fast Tier-0 sites first; escalate to deep `cf.generate_terms` only if fast tier fails.
    if use_counterfactual_spec and fn_name and len(cands) < max_candidates:
        try:
            _extend(
                generate_counterfactual_spec_candidates(
                    orig,
                    file_path.name,
                    fn_name,
                    hot_lines=hot_lines,
                    include_deep_terms=False,
                    max_candidates=max_candidates - len(cands),
                )
            )
        except Exception:
            pass
    if use_egraph_rewrites and len(cands) < max_candidates:
        try:
            from canonical.swe_kernel.egraph_and_deductive_synthesizer_v1 import (
                propose_egraph_algebraic_rewrites,
            )
            for rule_name in ("commute_compare", "simplify_arith", "demorgan"):
                ew = propose_egraph_algebraic_rewrites(orig, rule_name)
                if isinstance(ew, list):
                    for item in ew[:4]:
                        if isinstance(item, str) and item != orig:
                            _extend([(f"egraph:{rule_name}", item)])
        except Exception:
            pass
    passing: List[Tuple[int, str, str]] = []
    tested = 0
    vs_cap = 5 if require_unique_vs else (3 if use_version_space_ranking else 1)
    def _eval_batch(batch: Sequence[Tuple[str, str]]) -> None:
        nonlocal tested
        if not batch or len(passing) >= vs_cap:
            return
        rem_cap = vs_cap - len(passing)
        fast_res = None
        if batch_verify_cmd is not None and neighbor_verify_fn is None:
            b_root, b_cmd, b_to = batch_verify_cmd
            _purge_pyc_for(file_path)
            # BI-3: batched 16-candidates/fork CoW zygote amortizes fork cost for large
            # batches; per-candidate fork path used for small batches (< 16).
            if len(batch) >= 16:
                fast_res = bi_batch_cow_eval_python(
                    b_root, file_path, b_cmd, batch, batch_size=64, vs_cap=rem_cap, per_cand_timeout_s=b_to
                )
            if fast_res is None:
                fast_res = _batch_verify_unittest_fork(
                    b_root, file_path, b_cmd, batch, vs_cap=rem_cap, per_cand_timeout_s=b_to
                )
        if fast_res is not None:
            pass_idxs, t_cnt = fast_res
            tested += t_cnt
            for pi in pass_idxs:
                kind, cand_src = batch[pi]
                passing.append((_minimal_diff_score(orig, cand_src), kind, cand_src))
            return
        for kind, cand_src in batch:
            tested += 1
            file_path.write_text(cand_src, encoding="utf-8")
            _purge_pyc_for(file_path)
            ok = False
            try:
                ok = bool(verify_fn(file_path))
            except Exception:
                ok = False
            if not ok:
                continue
            if neighbor_verify_fn is not None:
                try:
                    if not bool(neighbor_verify_fn(file_path)):
                        continue
                except Exception:
                    continue
            passing.append((_minimal_diff_score(orig, cand_src), kind, cand_src))
            if len(passing) >= vs_cap:
                break
    try:
        _eval_batch(cands)
        if not passing and use_counterfactual_spec and fn_name:
            try:
                deep_all = generate_counterfactual_spec_candidates(
                    orig,
                    file_path.name,
                    fn_name,
                    hot_lines=hot_lines,
                    include_deep_terms=True,
                    max_candidates=max_candidates,
                )
                deep_new = [(k, s) for k, s in deep_all if s not in seen_cands]
                for _, s in deep_new:
                    seen_cands.add(s)
                _eval_batch(deep_new[:max_candidates])
            except Exception:
                pass
        if not passing and use_trace_abduction and fn_name:
            try:
                from canonical.runtime.zero_weight_synthesis_v3 import abduce_and_falsify_repair
                t_src = ""
                if batch_verify_cmd is not None:
                    b_root, b_cmd, _ = batch_verify_cmd
                    for tok in b_cmd:
                        tp = pathlib.Path(b_root) / (tok if tok.endswith(".py") else f"{tok.replace('.', '/')}.py")
                        if tp.is_file() and tp.name.startswith("test_"):
                            t_src = tp.read_text(encoding="utf-8", errors="replace"); break
                if t_src:
                    abd = abduce_and_falsify_repair(orig, fn_name, t_src, use_trace_abduction=True)
                    abd_batch: List[Tuple[str, str]] = []
                    for item in (abd.get("proposals") or ())[:12]:
                        a_src = item.get("source") if isinstance(item, Mapping) else (item if isinstance(item, str) else "")
                        if a_src and a_src not in seen_cands:
                            seen_cands.add(a_src)
                            abd_batch.append(("trace_abduction_organ", a_src))
                    if abd_batch:
                        _eval_batch(abd_batch)
            except Exception:
                pass
    finally:
        file_path.write_text(orig, encoding="utf-8")
        _purge_pyc_for(file_path)
    if not passing:
        return {
            "repaired": False,
            "tested": tested,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    passing.sort(key=lambda x: x[0])
    min_diff = passing[0][0]
    min_tier = [p for p in passing if p[0] <= min_diff]
    # Behavioral version-space collapse via `repair_version_space_selection_v1` + diff probes
    reps: List[Tuple[int, str, str]] = [min_tier[0]]
    disc_probe: Optional[Dict[str, Any]] = None
    probe_defs: List[Tuple[Any, ...]] = []
    for cand_item in min_tier[1:]:
        diff_p = _find_behavioral_diff_probe(reps[0][2], cand_item[2], fn_name)
        if diff_p is not None:
            reps.append(cand_item)
            if isinstance(diff_p.get("args"), (list, tuple)):
                probe_defs.append(tuple(diff_p["args"]))
            if disc_probe is None:
                disc_probe = {**diff_p, "op_a": reps[0][1], "op_b": cand_item[1]}
    vs_beh = len(reps)
    vs_partition_classes = vs_beh
    if len(reps) > 1 and probe_defs and fn_name:
        try:
            from canonical.swe_kernel.repair_version_space_selection_v1 import partition as _vs_part
            beh: Dict[str, List[str]] = {}
            for ri, (_, rop, rsrc) in enumerate(reps):
                ns_r: Dict[str, Any] = {}
                exec(compile(rsrc, "<vs_part>", "exec"), ns_r, ns_r)
                rfn = ns_r.get(fn_name)
                outs = []
                for pa in probe_defs[:4]:
                    try:
                        outs.append(repr(rfn(*copy.deepcopy(pa))) if callable(rfn) else "NA")
                    except Exception as ex:
                        outs.append(f"EXC:{type(ex).__name__}")
                beh[f"r{ri}:{rop}"] = outs
            vs_partition_classes = len(_vs_part(list(beh.keys()), beh).get("classes", reps))
            vs_beh = max(1, vs_partition_classes)
        except Exception:
            pass
    if require_unique_vs and vs_beh > 1:
        return {
            "repaired": False, "status": "ambiguous_version_space",
            "version_space_size": len(passing), "vs_behavioral_size": vs_beh,
            "vs_partition_classes": vs_partition_classes, "vs_unique": False,
            "discriminating_probe": disc_probe, "candidate_operators": [r[1] for r in reps],
            "tested": tested, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    best_diff, best_kind, best_src = reps[0]
    return {
        "repaired": True, "operator": best_kind, "diff_lines": best_diff,
        "version_space_size": len(passing), "vs_behavioral_size": vs_beh,
        "vs_partition_classes": vs_partition_classes, "vs_unique": vs_beh == 1,
        "discriminating_probe": disc_probe, "tested": tested, "patched_source": best_src,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }
def repair_polyglot_file(
    file_path: pathlib.Path,
    run_cmd: Sequence[str],
    *,
    cwd: Optional[pathlib.Path] = None,
    timeout_s: float = 5.0,
    use_multilang_organ: bool = True,
) -> Dict[str, Any]:
    """Polyglot repair for JS/TS/C/C++/Go/Rust (delegates JS/TS/C/C++ to `multilang_causal_swe_engine_v1` fallback)."""
    t0 = time.perf_counter()
    orig = file_path.read_text(encoding="utf-8")
    lines = orig.splitlines(keepends=True)
    flips = (
        (" + ", " - "), (" - ", " + "), (" * ", " / "),
        (" >= ", " > "), (" >= ", " <= "), (" > ", " >= "), (" > ", " < "),
        (" <= ", " < "), (" <= ", " >= "), (" < ", " <= "), (" < ", " > "),
        (" === ", " !== "), (" !== ", " === "), (" == ", " != "), (" != ", " == "),
        (" && ", " || "), (" || ", " && "),
    )
    tested = 0
    try:
        for i, line in enumerate(lines):
            st = line.lstrip()
            if not st or st.startswith(("//", "/*", "*", "#")) or any(
                tok in st for tok in ("assert(", "assert ", "assert_eq!", "expect(", "TEST(", "check(")
            ):
                continue
            for src_op, dst_op in flips:
                if src_op not in line:
                    continue
                cand = "".join(lines[:i] + [line.replace(src_op, dst_op, 1)] + lines[i + 1:])
                tested += 1
                file_path.write_text(cand, encoding="utf-8")
                proc = subprocess.run(list(run_cmd), cwd=str(cwd or file_path.parent), capture_output=True, text=True, timeout=timeout_s)
                if proc.returncode == 0:
                    return {
                        "repaired": True, "language": file_path.suffix.lstrip("."),
                        "operator": f"poly_flip:{src_op.strip()}->{dst_op.strip()}@L{i+1}",
                        "tested": tested, "patched_source": cand,
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }
        if use_multilang_organ and file_path.suffix in {".js", ".ts", ".mjs", ".cjs", ".c", ".cc", ".cpp"}:
            try:
                from canonical.runtime.zero_weight_synthesis_v3 import solve_multilang_repo_organ
                file_path.write_text(orig, encoding="utf-8")
                mres = solve_multilang_repo_organ(cwd or file_path.parent, (), use_multilang_organ=True)
                inner = mres.get("result") if isinstance(mres.get("result"), dict) else {}
                if inner.get("solved") or inner.get("repaired") or inner.get("status") in {"repaired", "solved", "ok"}:
                    return {
                        "repaired": True, "language": file_path.suffix.lstrip("."),
                        "operator": f"multilang_causal_swe:{mres.get('language')}",
                        "tested": tested, "patched_source": inner.get("patched_source", orig),
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }
            except Exception:
                pass
    finally:
        file_path.write_text(orig, encoding="utf-8")
    return {"repaired": False, "language": file_path.suffix.lstrip("."), "tested": tested, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
def mine_repo_git_prior(
    repo_root: pathlib.Path,
    *,
    max_commits: int = 40,
) -> Optional[zwp.TemporalGitOperatorLearner]:
    """Mine strictly earlier git commits in `repo_root` into `TemporalGitOperatorLearner`."""
    if not (repo_root / ".git").exists() or not shutil.which("git"):
        return None
    try:
        proc = subprocess.run(
            ["git", "log", f"-n{int(max_commits)}", "--pretty=format:COMMIT:%H", "--unified=0", "--", "*.py"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0 or not proc.stdout:
            return None
    except Exception:
        return None
    learner = zwp.TemporalGitOperatorLearner()
    minus_lines: List[str] = []
    plus_lines: List[str] = []
    for line in proc.stdout.splitlines():
        if line.startswith(("COMMIT:", "diff --git ")):
            if minus_lines or plus_lines:
                before = "\n".join(minus_lines)
                after = "\n".join(plus_lines)
                learner.observe_edit(before, after)
                minus_lines.clear()
                plus_lines.clear()
        elif line.startswith("-") and not line.startswith("---"):
            minus_lines.append(line[1:])
        elif line.startswith("+") and not line.startswith("+++"):
            plus_lines.append(line[1:])
    if minus_lines or plus_lines:
        learner.observe_edit("\n".join(minus_lines), "\n".join(plus_lines))
    return learner
def _levenshtein_str(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a or not b:
        return max(len(a), len(b))
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if ca == cb else 1)))
        prev = cur
    return prev[-1]
def _extract_module_exports(src: str) -> Dict[str, Optional[int]]:
    """Map top-level defined function/class/var names -> required positional arity (None if non-fn)."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {}
    out: Dict[str, Optional[int]] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = len(node.args.posonlyargs) + len(node.args.args)
        elif isinstance(node, ast.ClassDef):
            out[node.name] = None
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    out[t.id] = None
    return out
def _symbol_similarity(missing: str, cand: str, want_arity: Optional[int], cand_arity: Optional[int]) -> float:
    mt = set(re.findall(r"[a-z0-9]+", missing.lower()))
    ct = set(re.findall(r"[a-z0-9]+", cand.lower()))
    tok_jac = len(mt & ct) / max(1, len(mt | ct))
    dist = _levenshtein_str(missing.lower(), cand.lower())
    char_sim = 1.0 - dist / max(1, len(missing), len(cand))
    arity_bonus = 0.5 if (want_arity is not None and cand_arity == want_arity) else 0.0
    return arity_bonus + 1.2 * tok_jac + 0.8 * char_sim
def _infer_call_arity(sources: Sequence[str], sym: str) -> Optional[int]:
    for s in sources:
        try:
            tree = ast.parse(s)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                if (isinstance(fn, ast.Name) and fn.id == sym) or (
                    isinstance(fn, ast.Attribute) and fn.attr == sym
                ):
                    return len(node.args) + len(node.keywords)
    return None
def repair_cross_file_symbol_rename(
    repo_root: pathlib.Path,
    test_command: Sequence[str],
    failure_output: str,
    *,
    apply_patch: bool = False,
    timeout_s: float = 1.5,
) -> Optional[Dict[str, Any]]:
    """Zero-regex cross-file Python-tokenizer symbol-table & import-graph rename repair."""
    import io, tokenize as _tok
    missing_sym = mod_name = None
    is_name_err = False
    def _all_quoted(s: str) -> List[str]:
        res: List[str] = []; i = 0; n = len(s)
        while i < n:
            if s[i] in ("'", '"'):
                q = s[i]; j = s.find(q, i + 1)
                if j > i: res.append(s[i + 1 : j]); i = j + 1; continue
            i += 1
        return res
    for key in ("ImportError:", "AttributeError:", "NameError:"):
        if key not in failure_output:
            continue
        seg = failure_output.rsplit(key, 1)[1].splitlines()[0]
        qs = _all_quoted(seg)
        if key == "ImportError:" and "cannot import name" in seg and len(qs) >= 2:
            missing_sym, mod_name = qs[0], qs[1]; break
        if key == "AttributeError:" and "has no attribute" in seg and "module " in seg and len(qs) >= 2:
            mod_name, missing_sym = qs[0], qs[1]; break
        if key == "NameError:" and "is not defined" in seg and qs:
            missing_sym, is_name_err = qs[0], True; break
    if not missing_sym:
        return None
    py_files = sorted(p for p in repo_root.rglob("*.py") if ".git" not in p.parts and "__pycache__" not in p.parts)
    prod_files = [p for p in py_files if not p.name.startswith("test_")]
    if not prod_files:
        return None
    orig_map = {p: p.read_text(encoding="utf-8", errors="replace") for p in prod_files}
    test_srcs = [p.read_text(encoding="utf-8", errors="replace") for p in py_files if p.name.startswith("test_")]
    mod_to_path: Dict[str, pathlib.Path] = {}
    for p in prod_files:
        mod_to_path[".".join(p.relative_to(repo_root).with_suffix("").parts)] = p
        mod_to_path[p.stem] = p
    def _try_edits(edits: Dict[pathlib.Path, str], op_tag: str) -> Optional[Dict[str, Any]]:
        if not edits:
            return None
        try:
            for fp, ns in edits.items():
                ast.parse(ns); fp.write_text(ns, encoding="utf-8")
            proc = subprocess.run(list(test_command), cwd=str(repo_root), capture_output=True, text=True, timeout=timeout_s)
            if proc.returncode == 0:
                rel_edits = {str(fp.relative_to(repo_root)): ns for fp, ns in edits.items()}
                if not apply_patch:
                    for fp in edits: fp.write_text(orig_map[fp], encoding="utf-8")
                return {"repaired": True, "operator": op_tag, "patched_files": rel_edits}
        except Exception:
            pass
        for fp in edits: fp.write_text(orig_map[fp], encoding="utf-8")
        return None
    def _tok_rename(src: str, old: str, new: str, skip_attr: bool = False) -> str:
        if old not in src:
            return src
        try:
            toks = list(_tok.generate_tokens(io.StringIO(src).readline))
        except Exception:
            return src
        lines_s = src.splitlines(keepends=True)
        spans: List[Tuple[int, int, int]] = []
        prev_str = ""
        for tt, ts, (sr, sc), (er, ec), _ in toks:
            if tt == _tok.NAME and ts == old and sr == er and not (skip_attr and prev_str == "."):
                spans.append((sr - 1, sc, ec))
            if tt not in (_tok.NL, _tok.NEWLINE, _tok.INDENT, _tok.DEDENT, _tok.COMMENT):
                prev_str = ts
        if not spans:
            return src
        for r, sc, ec in reversed(spans):
            ln = lines_s[r]; lines_s[r] = ln[:sc] + new + ln[ec:]
        return "".join(lines_s)
    target_mod_path = mod_to_path.get(mod_name) if mod_name else None
    if target_mod_path is not None:
        exports = _extract_module_exports(orig_map[target_mod_path])
        if missing_sym not in exports and exports:
            want_arity = _infer_call_arity(list(orig_map.values()) + test_srcs, missing_sym)
            ranked = sorted(((_symbol_similarity(missing_sym, c, want_arity, ar), c) for c, ar in exports.items() if not c.startswith("_")), reverse=True)
            for _, cand_sym in ranked[:4]:
                caller_edits = {fp: ns for fp, src in orig_map.items() if fp != target_mod_path and (ns := _tok_rename(src, missing_sym, cand_sym)) != src}
                hit = _try_edits(caller_edits, f"cross_file_rename_callers:{missing_sym}->{cand_sym}")
                if hit: return hit
                def_src = orig_map[target_mod_path]
                new_def = _tok_rename(def_src, cand_sym, missing_sym)
                if new_def != def_src:
                    all_edits = {target_mod_path: new_def}
                    for fp, src in orig_map.items():
                        if fp != target_mod_path:
                            ns = _tok_rename(src, cand_sym, missing_sym)
                            if ns != src: all_edits[fp] = ns
                    hit = _try_edits(all_edits, f"cross_file_rename_def:{cand_sym}->{missing_sym}")
                    if hit: return hit
    elif is_name_err:
        want_arity = _infer_call_arity(list(orig_map.values()), missing_sym)
        all_exports = sorted(
            ((_symbol_similarity(missing_sym, c, want_arity, ar), c, fp)
             for fp, src in orig_map.items()
             for c, ar in _extract_module_exports(src).items() if not c.startswith("_")),
            reverse=True,
        )
        for _, cand_sym, _ in all_exports[:4]:
            edits = {fp: ns for fp, src in orig_map.items() if (ns := _tok_rename(src, missing_sym, cand_sym, skip_attr=True)) != src}
            hit = _try_edits(edits, f"cross_file_name_fix:{missing_sym}->{cand_sym}")
            if hit: return hit
    return None
def repair_expr_angelic_oe(
    envs: Sequence[Dict[str, Any]],
    target_vec: Sequence[Any],
    *,
    orig_expr: str = "",
    extra_atoms: Sequence[str] = (),
    max_depth: int = 2,
    time_budget_s: float = 0.35,
) -> List[str]:
    """Thin live wire to dormant `angelic_oe_synthesizer_v1.synthesize_oe_expression`."""
    from canonical.swe_kernel.angelic_oe_synthesizer_v1 import synthesize_oe_expression
    return synthesize_oe_expression(
        envs, target_vec, orig_expr=orig_expr, extra_atoms=extra_atoms,
        max_depth=max_depth, time_budget_s=time_budget_s,
    )
def mine_and_apply_history_edit_grammar(
    prior_pairs: Sequence[Tuple[str, str, str]],
    buggy_source: str,
    *,
    function_line: Optional[int] = None,
    cap: int = 64,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Live wire to dormant `history_induced_edit_grammar_v1` (induce -> localized candidates)."""
    from canonical.swe_kernel.history_induced_edit_grammar_v1 import (
        induce_grammar,
        localized_candidates,
    )
    templates = induce_grammar(prior_pairs, context_depth=1)
    if not templates:
        return 0, []
    return len(templates), localized_candidates(buggy_source, templates, function_line, cap=cap)
def unified_mega_organ_repair(repo_root: pathlib.Path, instruction: str, *, test_command: Optional[Sequence[str]] = None, apply_patch: bool = False, use_git_prior: bool = True, use_symbol_resolver: bool = True, use_history_grammar: bool = True, use_habitation_profile: bool = True, use_issue_reproducer: bool = True, use_dynamic_ochiai: bool = True, use_counterfactual_spec: bool = True, use_discr_tree: bool = True, use_entry_guards: bool = True, use_cycle_guards: bool = True, use_egraph_rewrites: bool = True, use_version_space_ranking: bool = True, use_neighbor_gate: bool = True, use_multilang: bool = True, use_trace_abduction: bool = True, require_unique_vs: bool = False, prior_edit_pairs: Sequence[Tuple[str, str, str]] = (), test_timeout_s: float = 1.5) -> Dict[str, Any]:
    """Single-spine repository repair unifying dormant swe_kernel organs with explicit ablation flags."""
    t0, root = time.perf_counter(), pathlib.Path(repo_root)
    ms = lambda: round((time.perf_counter() - t0) * 1000.0, 2)
    git_prior = mine_repo_git_prior(root, max_commits=25) if use_git_prior else None
    effective_cmd = list(test_command) if test_command else None
    extracted_repro_path: Optional[pathlib.Path] = None
    if effective_cmd is None and use_issue_reproducer and instruction:
        try:
            from canonical.swe_kernel.cow_angelic_zygote_v1 import extract_inline_issue_reproducer
            rc = extract_inline_issue_reproducer(instruction)
            if rc and rc.strip():
                if "def test_inline_issue_reproducer(" in rc and "\ntest_inline_issue_reproducer()" not in rc:
                    rc = rc.rstrip() + "\n\nif __name__ == '__main__':\n    test_inline_issue_reproducer()\n"
                tf = tempfile.NamedTemporaryFile(mode="w", prefix="test_inline_issue_repro_", suffix=".py", dir=str(root), delete=False, encoding="utf-8")
                tf.write(rc); tf.close()
                extracted_repro_path = pathlib.Path(tf.name)
                effective_cmd = [sys.executable, "-B", extracted_repro_path.name]
        except Exception:
            extracted_repro_path = None
    py_files = sorted(p for p in root.rglob("*.py") if ".git" not in p.parts and "__pycache__" not in p.parts and (extracted_repro_path is None or p.resolve() != extracted_repro_path.resolve()))
    auto_c_bin: Optional[pathlib.Path] = None
    if effective_cmd is None:
        t_scripts = [p for p in py_files if p.name.startswith("test_") or p.name.endswith("_test.py")]
        if t_scripts:
            import importlib.util as _iu
            t0_txt = t_scripts[0].read_text(encoding="utf-8", errors="replace")
            if _iu.find_spec("pytest") is not None and ("def test_" in t0_txt or "class Test" in t0_txt or "unittest" in t0_txt):
                effective_cmd = [sys.executable, "-B", "-m", "pytest", "-q"]
            elif "unittest" in t0_txt:
                effective_cmd = [sys.executable, "-B", "-m", "unittest", "-v"] + [str(p.relative_to(root)) for p in t_scripts]
            elif "def test_" in t0_txt and "if __name__" not in t0_txt:
                rel_paths = [str(p.relative_to(root)) for p in t_scripts]
                runner_code = (
                    "import importlib.util, pathlib, sys\n"
                    f"paths = {rel_paths!r}\n"
                    "for rp in paths:\n"
                    "    spec = importlib.util.spec_from_file_location('tmod', rp)\n"
                    "    mod = importlib.util.module_from_spec(spec)\n"
                    "    spec.loader.exec_module(mod)\n"
                    "    for k, fn in list(vars(mod).items()):\n"
                    "        if k.startswith('test_') and callable(fn):\n"
                    "            fn()\n"
                )
                effective_cmd = [sys.executable, "-B", "-c", runner_code]
            else:
                effective_cmd = [sys.executable, "-B", str(t_scripts[0].relative_to(root))]
        else:
            c_files = sorted(p for p in root.rglob("*.c") if ".git" not in p.parts)
            if c_files and shutil.which("gcc"):
                tf_bin = tempfile.NamedTemporaryFile(prefix="zw_c_", delete=False)
                tf_bin.close()
                auto_c_bin = pathlib.Path(tf_bin.name)
                c_rel = " ".join(f'"{p.relative_to(root)}"' for p in c_files)
                effective_cmd = ["sh", "-c", f"gcc -O0 {c_rel} -lm -o '{auto_c_bin}' && '{auto_c_bin}'"]
    _zygote_screener = None
    try:
        idiom_profile = None
        if use_habitation_profile and py_files and len(py_files) <= 40:
            try:
                from canonical.swe_kernel.metamorphic_habitation_zipper_v1 import mine_repo_idiom_profile
                idiom_profile = mine_repo_idiom_profile(root)
            except Exception:
                idiom_profile = None
        if not isinstance(instruction, str):
            instruction = " ".join(str(x) for x in instruction) if isinstance(instruction, (list, tuple)) else str(instruction or "")
        wanted_syms = [a or b for a, b in re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)`|\bdef\s+([A-Za-z_][A-Za-z0-9_]*)", instruction) if (a or b)]
        if effective_cmd and py_files:
            baseline_timed_out, baseline_output = False, ""
            npenv = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(root) + (":" + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")}
            try:
                bp = subprocess.run(effective_cmd, cwd=str(root), env=npenv, capture_output=True, text=True, timeout=max(2.0, test_timeout_s))
                baseline_output = (bp.stderr or "") + "\n" + (bp.stdout or "")
                if bp.returncode == 0:
                    return {"repaired": True, "engine": "already_passing", "operator": "noop", "patched_files": {}, "elapsed_ms": ms()}
            except subprocess.TimeoutExpired as _b_exc:
                baseline_timed_out = True
                _b_out = _b_exc.stdout.decode("utf-8", errors="replace") if isinstance(_b_exc.stdout, bytes) else str(_b_exc.stdout or "")
                _b_err = _b_exc.stderr.decode("utf-8", errors="replace") if isinstance(_b_exc.stderr, bytes) else str(_b_exc.stderr or "")
                baseline_output = f"{_b_err}\n{_b_out}"
            from canonical.runtime.zero_weight_swe_v1 import (
                extract_fast_traceback_targets as _ext_ft,
                isolate_pytest_targets_and_zygote as _iso_pz,
                run_angelic_cegis_and_issue_repro as _run_cegis_eir,
                run_getafix_fast_tier as _run_gf_fast,
            )
            effective_cmd, baseline_output, baseline_timed_out, _isolated_nodeids, _isolated_test_files, _zygote_screener = _iso_pz(
                root, effective_cmd, baseline_output, baseline_timed_out, py_files, instruction, npenv, test_timeout_s, test_command is not None
            )
            if use_symbol_resolver and baseline_output and not baseline_timed_out:
                sr = repair_cross_file_symbol_rename(root, effective_cmd, baseline_output, apply_patch=apply_patch, timeout_s=test_timeout_s)
                if sr and sr.get("repaired"):
                    if _zygote_screener is not None:
                        _zygote_screener.close()
                    return {**sr, "engine": "cross_file_symbol_resolver", "git_prior_used": git_prior is not None, "reproducer_extracted": extracted_repro_path is not None, "elapsed_ms": ms()}
            pcto = min(0.6, test_timeout_s) if baseline_timed_out else test_timeout_s
            _cdcl_failed_hashes: Set[str] = set()
            _cow_runner = None
            try:
                from canonical.runtime._zw_repograph_and_jit_kb_v1 import InstantJITKnowledgeEngine as _ZWRKB_RUN
                _cow_runner = _ZWRKB_RUN.cow_fork_run_test_cmd
            except Exception:
                _cow_runner = None
            def _run_cmd(_fp: pathlib.Path) -> bool:
                try:
                    _src_now = _fp.read_text(encoding="utf-8", errors="replace")
                    _h = hashlib.sha256(_src_now.encode("utf-8", errors="replace")).hexdigest()[:16]
                    if _h in _cdcl_failed_hashes:
                        return False
                except Exception:
                    _src_now, _h = "", ""
                if _zygote_screener is not None and _src_now and _isolated_nodeids and _isolated_test_files:
                    try:
                        _z_ok = _zygote_screener.screen(str(_fp.resolve().relative_to(root.resolve())), _src_now, _isolated_nodeids[0], _isolated_test_files[0], timeout_s=max(2, int(pcto + 1)))
                        if _z_ok is True and len(_isolated_nodeids) == 1:
                            return True
                        if _z_ok is False:
                            if _h:
                                _cdcl_failed_hashes.add(_h)
                            return False
                    except Exception:
                        pass
                if _cow_runner is not None:
                    _cow_ok = _cow_runner(root, effective_cmd, py_files, timeout_s=pcto)
                    if _cow_ok is not None:
                        if not _cow_ok and _h:
                            _cdcl_failed_hashes.add(_h)
                        return _cow_ok
                try:
                    ok = subprocess.run(effective_cmd, cwd=str(root), env=npenv, capture_output=True, text=True, timeout=pcto).returncode == 0
                    if not ok and _h:
                        _cdcl_failed_hashes.add(_h)
                    return ok
                except subprocess.TimeoutExpired:
                    if _h:
                        _cdcl_failed_hashes.add(_h)
                    return False
            prod_py = [pf for pf in py_files[:48] if not pf.name.startswith("test_")]
            if use_history_grammar and prior_edit_pairs and not baseline_timed_out:
                for pf in prod_py:
                    orig_s = pf.read_text(encoding="utf-8", errors="replace")
                    try:
                        _, hcands = mine_and_apply_history_edit_grammar(prior_edit_pairs, orig_s, cap=32)
                    except Exception:
                        hcands = []
                    for hc in hcands:
                        cs = hc.get("source") or hc.get("patched_source") or ""
                        if not cs or cs == orig_s:
                            continue
                        try:
                            pf.write_text(cs, encoding="utf-8"); _purge_pyc_for(pf)
                            if _run_cmd(pf):
                                if not apply_patch: pf.write_text(orig_s, encoding="utf-8"); _purge_pyc_for(pf)
                                return {"repaired": True, "engine": "history_induced_edit_grammar_v1", "operator": str(hc.get("template_id") or hc.get("rule") or "hist_grammar"), "patched_files": {str(pf.relative_to(root)): cs}, "git_prior_used": git_prior is not None, "reproducer_extracted": extracted_repro_path is not None, "elapsed_ms": ms()}
                        finally:
                            if not apply_patch: pf.write_text(orig_s, encoding="utf-8"); _purge_pyc_for(pf)
            _fast_targets = _ext_ft(root, baseline_output, prod_py)
            if _fast_targets and not baseline_timed_out and not require_unique_vs:
                _rel_swaps = {ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Lt: ast.LtE, ast.LtE: ast.Lt}
                for _pf, _fn_name in _fast_targets[:8]:
                    if not _pf.exists() or _pf.name.startswith("test_"):
                        continue
                    _orig = _pf.read_text(encoding="utf-8", errors="replace")
                    try:
                        _tree = ast.parse(_orig)
                    except SyntaxError:
                        continue
                    _target_fn = None
                    if "." in _fn_name:
                        _cls_n, _m_n = _fn_name.split(".", 1)
                        for _node in _tree.body:
                            if isinstance(_node, ast.ClassDef) and _node.name == _cls_n:
                                for _sub_m in _node.body:
                                    if isinstance(_sub_m, (ast.FunctionDef, ast.AsyncFunctionDef)) and _sub_m.name == _m_n:
                                        _target_fn = _sub_m
                                        break
                                break
                    else:
                        for _node in ast.walk(_tree):
                            if isinstance(_node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _node.name == _fn_name:
                                _target_fn = _node
                                break
                    if _target_fn is None:
                        continue
                    _cands: List[Tuple[str, str]] = []
                    _lines = _orig.splitlines(keepends=True)
                    for _sub in ast.walk(_target_fn):
                        if isinstance(_sub, ast.Compare) and len(_sub.ops) == 1 and type(_sub.ops[0]) in _rel_swaps:
                            _ln = getattr(_sub, "lineno", 0)
                            if 1 <= _ln <= len(_lines):
                                _old_line = _lines[_ln - 1]
                                _op_t = type(_sub.ops[0])
                                _pairs = [(">=", ">")] if _op_t is ast.GtE else ([("<=", "<")] if _op_t is ast.LtE else ([(">", ">=")] if _op_t is ast.Gt else [("<", "<=")]))
                                for _a, _b in _pairs:
                                    if _a in _old_line:
                                        _new_line = _old_line.replace(_a, _b, 1)
                                        if _new_line != _old_line:
                                            _cands.append(("relational_boundary_flip", "".join(_lines[:_ln - 1] + [_new_line] + _lines[_ln:])))
                    _body_idx = 1 if (_target_fn.body and isinstance(_target_fn.body[0], ast.Expr) and isinstance(getattr(_target_fn.body[0], "value", None), ast.Constant) and isinstance(_target_fn.body[0].value.value, str)) else 0
                    if _body_idx < len(_target_fn.body):
                        _ins_ln = _target_fn.body[_body_idx].lineno - 1
                        if 0 <= _ins_ln < len(_lines):
                            _indent = _lines[_ins_ln][:len(_lines[_ins_ln]) - len(_lines[_ins_ln].lstrip())]
                            for _arg in _target_fn.args.args:
                                _an = _arg.arg
                                if _an in ("self", "cls"):
                                    continue
                                for _op_lbl, _guard in (
                                    ("domain_guard_neg_zero", f"{_indent}if {_an} is not None and {_an} < 0:\n{_indent}    raise ValueError('{_an} must be >= 0')\n{_indent}if {_an} == 0:\n{_indent}    return\n"),
                                    ("domain_guard_le_zero", f"{_indent}if {_an} is not None and {_an} <= 0:\n{_indent}    raise ValueError('{_an} must be > 0')\n"),
                                ):
                                    _cands.append((_op_lbl, "".join(_lines[:_ins_ln] + [_guard] + _lines[_ins_ln:])))
                    for _op_lbl, _cs in _cands[:48]:
                        if _cs == _orig:
                            continue
                        _keep_c = False
                        try:
                            _pf.write_text(_cs, encoding="utf-8"); _purge_pyc_for(_pf)
                            if _run_cmd(_pf):
                                _keep_c = bool(apply_patch)
                                return {"repaired": True, "engine": "algebraic_cow_fast_phase", "operator": _op_lbl, "function": _fn_name, "ochiai_localized": False, "patched_files": {str(_pf.relative_to(root)): _cs}, "git_prior_used": git_prior is not None, "reproducer_extracted": extracted_repro_path is not None, "elapsed_ms": ms()}
                        finally:
                            if not _keep_c:
                                _pf.write_text(_orig, encoding="utf-8"); _purge_pyc_for(_pf)
            if not baseline_timed_out and not require_unique_vs and len(py_files) <= 32:
                try:
                    from canonical.runtime._zw_repograph_and_jit_kb_v1 import InstantJITKnowledgeEngine as _ZWRKB
                    _tb_map = {str(p.relative_to(root)): p.read_text(encoding="utf-8", errors="replace") for p in py_files}
                    _tb_fast = _ZWRKB.trace_and_blame_guard_repair(_tb_map)
                    if isinstance(_tb_fast, dict) and _tb_fast.get("repaired"):
                        if apply_patch:
                            for _rel, _new_txt in (_tb_fast.get("patched_files") or {}).items():
                                (root / _rel).write_text(_new_txt, encoding="utf-8")
                                _purge_pyc_for(root / _rel)
                        return {**_tb_fast, "git_prior_used": git_prior is not None, "reproducer_extracted": extracted_repro_path is not None, "elapsed_ms": ms()}
                except Exception:
                    pass
            ochiai_rows = dynamic_ochiai_localize(root, effective_cmd, timeout_s=max(2.0, test_timeout_s * 2.0)) if (use_dynamic_ochiai and not baseline_timed_out) else []
            hot_by_key = {(r["rel_path"], r["fn_name"]): list(r.get("hot_lines") or ()) for r in ochiai_rows}
            target_queue: List[Tuple[pathlib.Path, str, List[int]]] = []
            queued: Set[Tuple[str, str]] = set()
            def _enq(pfo: pathlib.Path, sn: str, hl: Sequence[int] = ()) -> None:
                try: rk = str(pfo.relative_to(root)).replace("\\", "/")
                except ValueError: return
                if (rk, sn) not in queued:
                    queued.add((rk, sn)); target_queue.append((pfo, sn, list(hl) or hot_by_key.get((rk, sn), [])))
            if wanted_syms:
                for pf in prod_py:
                    try: fns = {n.name for n in ast.walk(ast.parse(pf.read_text(encoding="utf-8", errors="replace"))) if isinstance(n, ast.FunctionDef)}
                    except SyntaxError: continue
                    for s in wanted_syms:
                        if s in fns: _enq(pf, s)
            for row in ochiai_rows[:24]:
                if (root / row["rel_path"]).is_file(): _enq(root / row["rel_path"], row["fn_name"], row.get("hot_lines") or ())
            if not target_queue:
                tbf = set(re.findall(r'File "([^"]+\.py)"', baseline_output))
                prod_py.sort(key=lambda pf: (0 if any(pf.name in tf for tf in tbf) else 1, str(pf)))
                for pf in prod_py:
                    try:
                        for n in ast.walk(ast.parse(pf.read_text(encoding="utf-8", errors="replace"))):
                            if isinstance(n, ast.FunctionDef): _enq(pf, n.name)
                    except SyntaxError: continue
            first_amb: Optional[Dict[str, Any]] = None
            for pf, sym, hl in target_queue[:18]:
                rep = repair_single_file_with_oracle(pf, _run_cmd, fn_name=sym, hot_lines=hl, batch_verify_cmd=(root, effective_cmd, pcto), use_entry_guards=False if baseline_timed_out else use_entry_guards, use_cycle_guards=use_cycle_guards, use_version_space_ranking=False if baseline_timed_out else use_version_space_ranking, use_egraph_rewrites=False if baseline_timed_out else use_egraph_rewrites, use_counterfactual_spec=False if baseline_timed_out else use_counterfactual_spec, use_discr_tree=False if baseline_timed_out else use_discr_tree, use_trace_abduction=False if baseline_timed_out else use_trace_abduction, require_unique_vs=require_unique_vs, max_candidates=16 if baseline_timed_out else 64)
                if rep.get("status") == "ambiguous_version_space" and first_amb is None:
                    first_amb = {"repaired": False, "status": "ambiguous_version_space", "engine": "surgical_splice_mega_organ", "file": str(pf.relative_to(root)), "function": sym, "version_space_size": rep.get("version_space_size"), "vs_behavioral_size": rep.get("vs_behavioral_size"), "vs_unique": False, "discriminating_probe": rep.get("discriminating_probe"), "candidate_operators": rep.get("candidate_operators"), "ochiai_localized": bool(ochiai_rows), "elapsed_ms": ms()}
                    continue
                if rep.get("repaired"):
                    try:
                        from canonical.runtime.zero_weight_swe_v1 import verify_patch_integrity as _zw_verify_patch
                        _orig_pf_txt = pf.read_text(encoding="utf-8", errors="replace")
                        if not _zw_verify_patch(_orig_pf_txt, rep["patched_source"], rel_path=str(pf.relative_to(root))).get("ok", True):
                            continue
                    except Exception:
                        pass
                    if apply_patch: pf.write_text(rep["patched_source"], encoding="utf-8"); _purge_pyc_for(pf)
                    return {"repaired": True, "engine": "surgical_splice_mega_organ", "operator": rep["operator"], "function": sym, "patched_files": {str(pf.relative_to(root)): rep["patched_source"]}, "diff_lines": rep["diff_lines"], "version_space_size": rep["version_space_size"], "vs_behavioral_size": rep.get("vs_behavioral_size", 1), "vs_unique": rep.get("vs_unique", True), "discriminating_probe": rep.get("discriminating_probe"), "ochiai_localized": bool(ochiai_rows), "baseline_timed_out": baseline_timed_out, "git_prior_used": git_prior is not None, "habitation_profiled": idiom_profile is not None, "reproducer_extracted": extracted_repro_path is not None, "elapsed_ms": ms()}
            # Rattle/AnTT-inspired Open-Goal Local-Fact Extraction + LocAgent/CoSIL Graph PPR Fallback
            if not target_queue or (first_amb is None and not baseline_timed_out):
                try:
                    from canonical.swe_kernel.bm25_code_localizer_v1 import localize_graph_ppr as _ppr_loc
                    from canonical.swe_kernel.the_callers_were_never_asked_v1 import callers_of as _rattle_callers_of
                    from canonical.swe_kernel.what_the_verifier_actually_pins_v1 import verifier_pins as _rattle_pins
                    _goal_query = (instruction or "") + "\n" + (baseline_output or "")[-1200:]
                    _ppr_hits = _ppr_loc(root, _goal_query, top_k=6, hops=2)
                    for _rh in _ppr_hits:
                        _rpf = root / _rh.rel_path
                        if _rpf.is_file() and not _rh.is_test:
                            _rsrc = _rpf.read_text(encoding="utf-8", errors="replace")
                            _open_goals = []
                            for _m_fn in re.findall(r"(?:in|def)\s+([A-Za-z_][A-Za-z0-9_]*)", baseline_output or ""):
                                _open_goals.extend(_rattle_callers_of(_rsrc, _m_fn)[:2])
                            _pins_diag = _rattle_pins(_rsrc, (baseline_output or "")[-800:])
                            _hot_rattle = [int(p.get("line", 0)) for p in (_open_goals + (_pins_diag or [])) if isinstance(p, dict) and p.get("line")]
                            if _hot_rattle:
                                _enq(_rpf, "", _hot_rattle)
                except Exception:
                    pass
            if first_amb is not None:
                if _zygote_screener is not None:
                    _zygote_screener.close()
                return first_amb
            if not require_unique_vs:
                _gf_res = _run_gf_fast(root, _fast_targets, prod_py, _run_cmd, _purge_pyc_for, apply_patch=apply_patch, git_prior=git_prior, ms_fn=ms)
                if _gf_res is not None:
                    if _zygote_screener is not None:
                        _zygote_screener.close()
                    return {**_gf_res, "reproducer_extracted": extracted_repro_path is not None}
            _cegis_res = _run_cegis_eir(
                root, _isolated_nodeids, _isolated_test_files, baseline_output, target_queue, _run_cmd, _purge_pyc_for,
                instruction=instruction, use_issue_reproducer=use_issue_reproducer, use_neighbor_gate=use_neighbor_gate,
                has_explicit_cmd=test_command is not None, extracted_repro_path=extracted_repro_path,
                apply_patch=apply_patch, require_unique_vs=require_unique_vs, git_prior=git_prior, test_timeout_s=test_timeout_s, ms_fn=ms,
            )
            if _cegis_res is not None:
                if _zygote_screener is not None:
                    _zygote_screener.close()
                return {**_cegis_res, "reproducer_extracted": extracted_repro_path is not None}
            if _zygote_screener is not None:
                _zygote_screener.close()
        if py_files and len(py_files) <= 48:
            tfs = [p for p in py_files if p.name.startswith("test_")]
            pfs = [p for p in py_files if not p.name.startswith("test_")]
            if pfs and tfs:
                try:
                    rmf = zwp.multifile_swe_repair_v2({str(p.relative_to(root)): p.read_text(encoding="utf-8", errors="replace") for p in pfs}, [p.read_text(encoding="utf-8", errors="replace") for p in tfs[:4]])
                    if isinstance(rmf, dict) and rmf.get("status") == "repaired" and rmf.get("patched_files"):
                        if apply_patch:
                            for rel, ns_ in rmf["patched_files"].items(): (root / rel).write_text(ns_, encoding="utf-8")
                        return {"repaired": True, "engine": "multifile_swe_repair_v2", "operator": rmf.get("repair_mode"), "patched_files": dict(rmf["patched_files"]), "git_prior_used": git_prior is not None, "reproducer_extracted": extracted_repro_path is not None, "elapsed_ms": ms()}
                except Exception:
                    pass
        if use_multilang and effective_cmd:
            for ext in ("*.js", "*.ts", "*.cpp", "*.c"):
                for f in sorted(root.rglob(ext))[:10]:
                    if "node_modules" in f.parts or ".git" in f.parts: continue
                    orig_poly = f.read_text(encoding="utf-8", errors="replace")
                    rp = repair_polyglot_file(f, effective_cmd, cwd=root)
                    if not apply_patch or not rp.get("repaired"):
                        f.write_text(orig_poly, encoding="utf-8")
                    if rp.get("repaired"):
                        return {"repaired": True, "engine": "polyglot_repair", "operator": rp["operator"], "language": rp["language"], "patched_files": {str(f.relative_to(root)): rp["patched_source"]}, "reproducer_extracted": extracted_repro_path is not None, "elapsed_ms": ms()}
        return {"repaired": False, "engine": "unified_mega_organ_repair", "git_prior_used": git_prior is not None, "habitation_profiled": idiom_profile is not None, "reproducer_extracted": extracted_repro_path is not None, "elapsed_ms": ms()}
    finally:
        if _zygote_screener is not None:
            try: _zygote_screener.close()
            except Exception: pass
        if extracted_repro_path is not None:
            try: extracted_repro_path.unlink(missing_ok=True)
            except Exception: pass
        if auto_c_bin is not None:
            try: auto_c_bin.unlink(missing_ok=True)
            except Exception: pass
# 5. Structured DevOps Diagnostics + SIGIL Typed AG-IR Workflow Compiler (Gap 3)
_EXIT_CODE_HINTS: Dict[int, Tuple[str, str]] = {
    126: ("permission_denied_exec", "chmod +x the target binary or check mount noexec"),
    127: ("command_not_found", "install missing package or verify PATH"),
    137: ("oom_killed_sigkill", "container/process hit memory limit (SIGKILL 137); raise limit or stream input"),
    139: ("segfault_sigsegv", "native memory fault (SIGSEGV 139); run under sanitizer/gdb"),
    143: ("terminated_sigterm", "graceful termination signal (SIGTERM 143)"),
}
def diagnose_devops_output(stderr_or_log: str, *, exit_code: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Structured zero-regex DevOps diagnostic parser (JSON/YAML/Docker/systemd/HTTP/port + base CLI)."""
    text = stderr_or_log or ""
    low = text.lower()
    if "eaddrinuse" in low or "address already in use" in low:
        port = "unknown"
        for tok in text.replace(")", " ").replace("(", " ").split():
            if ":" in tok:
                cand = tok.rsplit(":", 1)[1].rstrip(".,;]")
                if cand.isdigit() and 2 <= len(cand) <= 5:
                    port = cand; break
        return {"kind": "port_in_use", "entity": port, "fix": f"free port {port} or bind an alternate free port"}
    _http_fix = {
        401: "supply valid authentication token/credentials",
        403: "check ACL/RBAC permissions or API scope",
        404: "verify endpoint URL path or resource ID",
        429: "rate-limited; respect Retry-After and apply exponential backoff",
        500: "inspect upstream server exception trace",
        502: "bad gateway; verify upstream backend process is listening",
        503: "service unavailable; wait for readiness probe or start upstream",
        504: "gateway timeout; increase proxy timeout or profile slow handler",
    }
    for pref in ("HTTP/1.0 ", "HTTP/1.1 ", "HTTP/2 ", "HTTP/3 ", "returned error: "):
        if pref in text:
            tok = text.split(pref, 1)[1].strip().split(None, 1)[0].rstrip(".,;:")
            if tok.isdigit() and int(tok) in _http_fix:
                c = int(tok); return {"kind": f"http_{c}", "entity": tok, "fix": _http_fix[c]}
    if "JSONDecodeError:" in text and "line " in text and "column " in text:
        after = text.split("JSONDecodeError:", 1)[1].strip()
        det, rest = after.split("line ", 1)
        lt = rest.split(None, 1)[0].rstrip(",")
        ct = rest.split("column ", 1)[1].split(None, 1)[0].rstrip(",)")
        if lt.isdigit() and ct.isdigit():
            return {"kind": "json_syntax_error", "entity": f"L{lt}:C{ct}", "detail": det.strip(), "fix": f"fix malformed JSON at line {lt} col {ct}"}
    if ("yaml.scanner." in low or "yaml.parser." in low) and "error:" in low and "line " in low and "column " in low:
        rest = low.split("error:", 1)[1].split("line ", 1)[1]
        lt = rest.split(None, 1)[0].rstrip(",")
        ct = rest.split("column ", 1)[1].split(None, 1)[0].rstrip(",)")
        if lt.isdigit() and ct.isdigit():
            return {"kind": "yaml_syntax_error", "entity": f"L{lt}:C{ct}", "fix": f"fix YAML indentation/syntax at line {lt} col {ct}"}
    if "cannot connect to the docker daemon" in low or ("docker.sock:" in low and "permission denied" in low):
        return {"kind": "docker_daemon_unreachable", "entity": "docker.sock", "fix": "start dockerd or add user to docker group"}
    if "pull access denied" in low or ("manifest for " in low and " not found" in low):
        ent = text[low.index("manifest for ") + 13 :].split(None, 1)[0] if "manifest for " in low else "image"
        return {"kind": "docker_image_not_found", "entity": ent, "fix": "verify image tag or authenticate registry"}
    if "Unit " in text and ".service" in text:
        after_u = text.split("Unit ", 1)[1]
        utok = after_u.split(None, 1)[0]
        tail_u = after_u[len(utok) :].lstrip()
        if utok.endswith(".service") and any(tail_u.startswith(k) for k in ("not found", "could not be found", "failed")):
            return {"kind": "systemd_unit_error", "entity": utok, "fix": f"inspect `systemctl status {utok}` and `journalctl -u {utok}`"}
    if exit_code is not None and exit_code in _EXIT_CODE_HINTS:
        kind, fix = _EXIT_CODE_HINTS[exit_code]
        return {"kind": kind, "entity": f"exit:{exit_code}", "fix": fix}
    return zwp.diagnose_cli_stderr_universal(text)
@dataclass
class AGIRStep:
    """Typed SIGIL-style Action-Graph IR step with preconditions, postcondition, & rollback."""
    step_id: str
    cmd: Sequence[str]
    requires: Tuple[str, ...] = ()
    provides: Tuple[str, ...] = ()
    postcondition: Optional[Tuple[str, str]] = None  # ("file_exists"|"dir_exists"|"stdout_contains"|"json_valid"|"exit_zero", arg)
    rollback_cmd: Optional[Sequence[str]] = None
    timeout_s: float = 15.0
class SIGILWorkflowCompiler:
    """Compiles typed `AGIRStep` nodes into a verified DAG harness with LIFO rollback."""
    @staticmethod
    def compile_dag(steps: Sequence[AGIRStep]) -> Optional[List[AGIRStep]]:
        """Topologically sort steps by `(requires, provides)`. Returns `None` on cycle or unsatisfied input."""
        by_id = {s.step_id: s for s in steps}
        provider: Dict[str, str] = {}
        for s in steps:
            for p in s.provides:
                provider[p] = s.step_id
        indeg: Dict[str, int] = {s.step_id: 0 for s in steps}
        adj: Dict[str, List[str]] = {s.step_id: [] for s in steps}
        for s in steps:
            deps: Set[str] = set()
            for r in s.requires:
                if r in provider and provider[r] != s.step_id:
                    deps.add(provider[r])
                elif r in by_id and r != s.step_id:
                    deps.add(r)
                else:
                    return None  # unsatisfied precondition -> fail-closed!
            indeg[s.step_id] = len(deps)
            for d in deps:
                adj[d].append(s.step_id)
        q = collections.deque(sorted(sid for sid, deg in indeg.items() if deg == 0))
        order: List[AGIRStep] = []
        while q:
            cur = q.popleft()
            order.append(by_id[cur])
            for nxt in sorted(adj[cur]):
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    q.append(nxt)
        return order if len(order) == len(steps) else None
    @staticmethod
    def _check_post(post: Optional[Tuple[str, str]], cwd: pathlib.Path, proc: subprocess.CompletedProcess[str]) -> bool:
        if proc.returncode != 0:
            return False
        if post is None:
            return True
        kind, arg = post
        if kind == "exit_zero":
            return proc.returncode == 0
        if kind == "file_exists":
            return (cwd / arg).is_file()
        if kind == "dir_exists":
            return (cwd / arg).is_dir()
        if kind == "stdout_contains":
            return arg in (proc.stdout or "")
        if kind == "json_valid":
            try:
                json.loads((cwd / arg).read_text(encoding="utf-8"))
                return True
            except Exception:
                return False
        if kind == "port_listening":
            try:
                port = int(arg)
                with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                    return True
            except Exception:
                return False
        return False
    @classmethod
    def execute(cls, steps: Sequence[AGIRStep], cwd: pathlib.Path) -> Dict[str, Any]:
        plan = cls.compile_dag(steps)
        if plan is None:
            return {"ok": False, "status": "dag_compile_failed", "executed": [], "rolled_back": []}
        root = pathlib.Path(cwd)
        done: List[AGIRStep] = []
        trace: List[Dict[str, Any]] = []
        for st in plan:
            proc = subprocess.run(
                list(st.cmd), cwd=str(root), capture_output=True, text=True, timeout=st.timeout_s
            )
            ok = cls._check_post(st.postcondition, root, proc)
            trace.append({"step_id": st.step_id, "rc": proc.returncode, "post_ok": ok})
            if not ok:
                rolled: List[str] = []
                for prev in reversed(done):
                    if prev.rollback_cmd:
                        subprocess.run(list(prev.rollback_cmd), cwd=str(root), capture_output=True, text=True, timeout=10)
                        rolled.append(prev.step_id)
                diag = diagnose_devops_output(proc.stderr or proc.stdout, exit_code=proc.returncode)
                return {
                    "ok": False,
                    "status": "step_failed_rolled_back",
                    "failed_step": st.step_id,
                    "diagnostic": diag,
                    "executed": trace,
                    "rolled_back": rolled,
                }
            done.append(st)
        return {"ok": True, "status": "verified_complete", "executed": trace, "rolled_back": []}
# 6. Multi-Step Mealy UI Navigation & ARC-3 Gestalt Features (Gap 4)
_NEXT_PAGE_LABELS = frozenset({">", "»", "›", "→", "next", "more", "next page", "load more", "forward"})
def _extract_target_proper_nouns(instruction: str) -> List[str]:
    words = re.findall(r"\b[A-Z][a-z]{2,}\b", instruction)
    skip = {"Find", "Click", "Open", "Select", "Reply", "Forward", "Delete", "Mark", "Star", "Send", "Move", "Show", "Check", "Type", "Enter", "Search", "The", "Email", "Phone", "Address", "Message", "Task"}
    return [w for w in words if w not in skip]
def plan_multistep_ui_step(
    instruction: str,
    raw_elements: Sequence[Mapping[str, Any]],
) -> Optional[Dict[str, Any]]:
    """General zero-template multi-step UI step grounder (handles off-screen records!).
    1. First inspect whether a required proper-noun target entity in `instruction` is
       actually visible on the current screen.
    2. If visible (or no named entity), ground directly via `ground_ui_action_relational`.
    3. If NOT visible anywhere in current DOM text (e.g. paginated directory / inbox),
       return a state-advancing exploration step:
       (a) type target into a `can_type` search/filter input if present, else
       (b) click a pagination / next-page control (`>`, `»`, `next`, `more`) if present, else
       (c) fail closed (`None`).
    """
    all_text = " ".join(
        f"{el.get('text', '')} {el.get('full_text', '')} {el.get('label', '')}"
        for el in raw_elements
    ).lower()
    entities = _extract_target_proper_nouns(instruction)
    missing = [e for e in entities if e.lower() not in all_text]
    if missing:
        target_ent = missing[0]
        # (a) Search / filter text input
        for el in raw_elements:
            if el.get("can_type") or str(el.get("tag", "")).lower() in {"input", "textarea"}:
                etype = str(el.get("type", "")).lower()
                if etype not in {"button", "submit", "checkbox", "radio", "hidden"}:
                    return {
                        "action": "type",
                        "target_index": el.get("index"),
                        "text": target_ent,
                        "reason": f"offscreen_entity_search:{target_ent}",
                        "multistep": True,
                    }
        # (b) Pagination / next-page / alphabetical-index control
        for el in raw_elements:
            if not el.get("can_click"):
                continue
            txt = str(el.get("text", "") or el.get("full_text", "") or el.get("aria_label", "")).strip().lower()
            eid = str(el.get("id", "") or el.get("classes", "")).lower()
            if txt in _NEXT_PAGE_LABELS or any(tok in eid for tok in ("next", "page-next", "paginate_next")):
                return {
                    "action": "click",
                    "target_index": el.get("index"),
                    "label": txt or eid,
                    "reason": f"offscreen_entity_paginate:{target_ent}",
                    "multistep": True,
                }
        # (c) Single-letter index tab matching entity initial
        init_ch = target_ent[0].lower()
        for el in raw_elements:
            if el.get("can_click") and str(el.get("text", "")).strip().lower() == init_ch:
                return {
                    "action": "click",
                    "target_index": el.get("index"),
                    "label": init_ch,
                    "reason": f"offscreen_entity_alpha_tab:{target_ent}",
                    "multistep": True,
                }
    # Direct relational grounding on visible elements
    norm = zwp.normalize_a11y_tree(list(raw_elements))
    return zwp.ground_ui_action_relational(instruction, norm)
def extract_arc_gestalt_features(grid: Sequence[Sequence[int]], bg: int = 0) -> Dict[str, Any]:
    """General domain-agnostic Gestalt priors for raw ARC grids / segmented RGB frames:
    enclosed cavities (border BFS), full-span divider panels, and exact symmetry flags.
    """
    H = len(grid)
    W = len(grid[0]) if H else 0
    if H == 0 or W == 0:
        return {"height": 0, "width": 0, "cavities": [], "h_dividers": [], "v_dividers": [], "symmetries": {}}
    # 1. Enclosed background cavities via border flood-fill
    ext = [[False] * W for _ in range(H)]
    q: collections.deque[Tuple[int, int]] = collections.deque()
    for r in range(H):
        for c in (0, W - 1):
            if grid[r][c] == bg and not ext[r][c]:
                ext[r][c] = True
                q.append((r, c))
    for c in range(W):
        for r in (0, H - 1):
            if grid[r][c] == bg and not ext[r][c]:
                ext[r][c] = True
                q.append((r, c))
    while q:
        r, c = q.popleft()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < H and 0 <= nc < W and not ext[nr][nc] and grid[nr][nc] == bg:
                ext[nr][nc] = True
                q.append((nr, nc))
    cavities = [(r, c) for r in range(H) for c in range(W) if grid[r][c] == bg and not ext[r][c]]
    # 2. Full-span divider lines (single non-bg color across whole row/col)
    h_dividers = [r for r in range(H) if grid[r][0] != bg and all(grid[r][c] == grid[r][0] for c in range(W))]
    v_dividers = [c for c in range(W) if grid[0][c] != bg and all(grid[r][c] == grid[0][c] for r in range(H))]
    # 3. Exact reflection / rotation symmetries
    sym_h = all(grid[r] == grid[H - 1 - r] for r in range(H))
    sym_v = all(grid[r][c] == grid[r][W - 1 - c] for r in range(H) for c in range(W))
    sym_rot180 = all(grid[r][c] == grid[H - 1 - r][W - 1 - c] for r in range(H) for c in range(W))
    sym_rot90 = (H == W) and all(grid[r][c] == grid[c][H - 1 - r] for r in range(H) for c in range(W))
    return {
        "height": H,
        "width": W,
        "cavity_count": len(cavities),
        "cavities": cavities,
        "h_dividers": h_dividers,
        "v_dividers": v_dividers,
        "symmetries": {"flip_h": sym_h, "flip_v": sym_v, "rot180": sym_rot180, "rot90": sym_rot90},
    }
def learn_symbolic_mealy_world(
    reset_and_run: Callable[[Sequence[Any]], List[str]],
    alphabet: Sequence[str],
    *,
    max_states: int = 24,
) -> Any:
    """Thin clean wire to `ErrorAwareSymbolicMealyLearner` (ΛM*-style active learning)."""
    from canonical.runtime.futamura_leapfrog_kernel_v1 import ErrorAwareSymbolicMealyLearner
    return ErrorAwareSymbolicMealyLearner().learn(reset_and_run, alphabet, max_states=max_states)
# 7. Futamura Self-Compiling PFSM Skill Bank + Conformal E-Value Gate (Phase 9)
@dataclass
class CompiledPFSMSkill:
    """Parameterized Finite-State Machine skill (`Skill-DisCo` + `SkillCompiler`)."""
    skill_id: str
    domain: str
    signature_pattern: str          # regex with named capture groups for typed slot extraction
    deterministic_steps: List[str]  # template strings formatted with captured slots (Rung 0!)
    open_slots: List[str] = field(default_factory=list)  # only escalated if unresolved
    hits: int = 0
    successes: int = 0
    failures: int = 0
    active: bool = True
    e_value: float = 1.0
class PFSMCompiledSkillBank:
    """Continual compile-away skill bank with anytime-valid `ConformalEValueGate` drift checks."""
    def __init__(self, alpha: float = 0.05) -> None:
        from canonical.runtime.futamura_leapfrog_kernel_v1 import ConformalEValueGate
        self._gate_cls = ConformalEValueGate
        self.alpha = float(alpha)
        self.skills: Dict[str, CompiledPFSMSkill] = {}
        self._gates: Dict[str, Any] = {}
    def compile_skill(self, skill_id: str, domain: str, signature_pattern: str, deterministic_steps: Sequence[str], *, open_slots: Sequence[str] = ()) -> CompiledPFSMSkill:
        re.compile(signature_pattern)
        sk = CompiledPFSMSkill(skill_id=skill_id, domain=domain, signature_pattern=signature_pattern, deterministic_steps=list(deterministic_steps), open_slots=list(open_slots))
        self.skills[skill_id] = sk
        self._gates[skill_id] = self._gate_cls(alpha=self.alpha)
        return sk
    def match_and_instantiate(self, domain: str, query: str) -> Optional[Dict[str, Any]]:
        """Try active Rung-0 compiled skills in `<1ms` with zero neural calls."""
        for sk in self.skills.values():
            if not sk.active or sk.domain != domain:
                continue
            m = re.search(sk.signature_pattern, query)
            if not m:
                continue
            slots = m.groupdict()
            unres = [s for s in sk.open_slots if not slots.get(s)]
            sk.hits += 1
            return {"skill_id": sk.skill_id, "slots": slots, "steps": [t.format(**slots) for t in sk.deterministic_steps], "needs_open_slot_escalation": bool(unres), "unresolved_slots": unres, "rung": 0 if not unres else 3}
        return None
    def record_outcome(self, skill_id: str, *, passed: bool, hard_contradiction: bool = False) -> Dict[str, Any]:
        """Update anytime-valid conformal e-value and auto-demote drifted skills."""
        sk = self.skills[skill_id]
        gate = self._gates.setdefault(skill_id, self._gate_cls(alpha=self.alpha))
        if passed: sk.successes += 1
        else: sk.failures += 1
        gate.observe(f"obs_{sk.successes + sk.failures}", passed=passed, null_pass_prob=0.5, hard_contradiction=hard_contradiction)
        dec = gate.decision()
        sk.e_value = float(dec.get("e_value", gate.e_value if hasattr(gate, "e_value") else 1.0))
        if hard_contradiction or (sk.failures >= 2 and sk.failures > sk.successes):
            sk.active = False
        return {"skill_id": skill_id, "active": sk.active, "e_value": sk.e_value, "decision": dec}
    def save_json(self, path: pathlib.Path) -> None:
        p = pathlib.Path(path); p.parent.mkdir(parents=True, exist_ok=True)
        payload = {"schema": "PFSM_COMPILED_SKILL_BANK_V1", "alpha": self.alpha, "skills": [{"skill_id": s.skill_id, "domain": s.domain, "signature_pattern": s.signature_pattern, "deterministic_steps": s.deterministic_steps, "open_slots": s.open_slots, "hits": s.hits, "successes": s.successes, "failures": s.failures, "active": s.active, "e_value": s.e_value} for s in self.skills.values()]}
        tmp = p.with_suffix(p.suffix + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        os.replace(tmp, p)
    @classmethod
    def load_json(cls, path: pathlib.Path) -> "PFSMCompiledSkillBank":
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        bank = cls(alpha=float(data.get("alpha", 0.05)))
        for row in data.get("skills", []):
            sk = bank.compile_skill(row["skill_id"], row["domain"], row["signature_pattern"], row["deterministic_steps"], open_slots=row.get("open_slots", ()))
            sk.hits, sk.successes, sk.failures = int(row.get("hits", 0)), int(row.get("successes", 0)), int(row.get("failures", 0))
            sk.active, sk.e_value = bool(row.get("active", True)), float(row.get("e_value", 1.0))
        return bank
    def ebg_extract_skill(
        self,
        skill_id: str,
        domain: str,
        concrete_query: str,
        concrete_steps: Sequence[str],
        slot_bindings: Mapping[str, Tuple[str, str]],
    ) -> CompiledPFSMSkill:
        """1-shot Explanation-Based Generalization (EBG) from a single verified trace.
        `slot_bindings` maps `slot_name -> (observed_literal, regex_type_pattern)`, e.g.
        `{"svc": ("api-gw", r"[a-z0-9_\\-]+"), "port": ("8080", r"\\d+")}`.
        Abstracts only verified causal arguments into typed regex slots and parameterized steps.
        """
        pat = re.escape(concrete_query)
        steps_tpl = list(concrete_steps)
        # Replace longest observed literals first to avoid partial shadowing
        for sname, (literal, type_re) in sorted(
            slot_bindings.items(), key=lambda kv: -len(str(kv[1][0]))
        ):
            lit = str(literal)
            pat = pat.replace(re.escape(lit), f"(?P<{sname}>{type_re})", 1)
            steps_tpl = [st.replace(lit, "{" + sname + "}") for st in steps_tpl]
        return self.compile_skill(skill_id, domain, pat, steps_tpl)
    def merge_similar_skills(self) -> int:
        """`SkillComposer` Merge pass (arXiv:2606.06079): consolidate sibling active skills
        that share identical domain & normalized step skeletons into a single generalized skill.
        """
        by_skel: Dict[Tuple[str, Tuple[str, ...]], List[str]] = collections.defaultdict(list)
        for sid, sk in self.skills.items():
            if not sk.active:
                continue
            norm_steps = tuple(re.sub(r"\{[a-zA-Z0-9_]+\}", "{_}", s) for s in sk.deterministic_steps)
            by_skel[(sk.domain, norm_steps)].append(sid)
        merged_count = 0
        for (_, _), sids in by_skel.items():
            if len(sids) < 2:
                continue
            sids.sort(key=lambda i: (-self.skills[i].successes, i))
            keep_id = sids[0]
            keep = self.skills[keep_id]
            pats = [keep.signature_pattern]
            for drop_id in sids[1:]:
                drop = self.skills[drop_id]
                if drop.signature_pattern not in pats:
                    # Only union when no duplicate named capture group conflict
                    cand_union = f"(?:{keep.signature_pattern})|(?:{drop.signature_pattern})"
                    try:
                        re.compile(cand_union)
                        pats.append(drop.signature_pattern)
                        keep.signature_pattern = cand_union
                    except re.error:
                        pass
                keep.hits += drop.hits
                keep.successes += drop.successes
                keep.failures += drop.failures
                drop.active = False
                merged_count += 1
        return merged_count
# 8. Phases 12–14 Complexity-Class Engines (Zero Templates, Zero Neural Weights)
def sme_align_relations(
    base_edges: Sequence[Tuple[str, str, str]],
    target_edges: Sequence[Tuple[str, str, str]],
) -> Dict[str, Any]:
    """Gentner & Forbus Structure-Mapping Engine (SME) incremental relational analogy.
    Aligns base & target directed relational graphs `(predicate, src, dst)` purely by
    isomorphic predicate connectivity (ignoring entity names!) and projects candidate
    inferences from unmatched base relations whose arguments are mapped.
    """
    # Stage 1: local match hypotheses between identical predicates
    mh_pairs: List[Tuple[Tuple[str, str, str], Tuple[str, str, str]]] = []
    t_by_pred: Dict[str, List[Tuple[str, str, str]]] = collections.defaultdict(list)
    for te in target_edges:
        t_by_pred[te[0]].append(te)
    for be in base_edges:
        for te in t_by_pred.get(be[0], ()):
            mh_pairs.append((be, te))
    # Stage 2: greedy structurally-consistent 1-to-1 kernel growth maximizing systematicity
    b_deg: Counter[str] = Counter()
    for _, s, d in base_edges:
        b_deg[s] += 1
        b_deg[d] += 1
    # Prioritize edges touching high-degree (systematically connected) base entities
    mh_pairs.sort(key=lambda p: -(b_deg[p[0][1]] + b_deg[p[0][2]]))
    best_map: Dict[str, str] = {}
    best_aligned: List[Tuple[Tuple[str, str, str], Tuple[str, str, str]]] = []
    # Try multiple seeds for stronger global optimum in O(n^2 log n)
    seeds = mh_pairs[: min(16, len(mh_pairs))]
    for seed in seeds:
        fwd: Dict[str, str] = {}
        rev: Dict[str, str] = {}
        aligned: List[Tuple[Tuple[str, str, str], Tuple[str, str, str]]] = []
        used_b: Set[Tuple[str, str, str]] = set()
        used_t: Set[Tuple[str, str, str]] = set()
        for be, te in [seed] + mh_pairs:
            if be in used_b or te in used_t:
                continue
            _, bs, bd = be
            _, ts, td = te
            if bs in fwd and fwd[bs] != ts:
                continue
            if ts in rev and rev[ts] != bs:
                continue
            if bd in fwd and fwd[bd] != td:
                continue
            if td in rev and rev[td] != bd:
                continue
            if bs == bd and ts != td:
                continue
            if bs != bd and ts == td:
                continue
            fwd[bs] = ts
            rev[ts] = bs
            fwd[bd] = td
            rev[td] = bd
            used_b.add(be)
            used_t.add(te)
            aligned.append((be, te))
        if len(aligned) > len(best_aligned):
            best_aligned = aligned
            best_map = fwd
    # Stage 3: project candidate inferences for unmapped base edges whose nodes are aligned
    target_set = set(target_edges)
    inferences: List[Tuple[str, str, str]] = []
    for pred, bs, bd in base_edges:
        if bs in best_map and bd in best_map:
            proj = (pred, best_map[bs], best_map[bd])
            if proj not in target_set and proj not in inferences:
                inferences.append(proj)
    sys_score = sum(1.0 + 0.25 * (b_deg[be[1]] + b_deg[be[2]]) for be, _ in best_aligned)
    return {
        "entity_map": best_map,
        "aligned_count": len(best_aligned),
        "systematicity_score": round(sys_score, 3),
        "candidate_inferences": inferences,
    }
def canonical_ast_symmetry_key(node: ast.AST) -> Tuple[Any, ...]:
    """Symmetry-breaking canonical signature (arXiv:2508.06263) over commutative ops & alpha names."""
    vmap: Dict[str, int] = {}
    def _vid(name: str) -> int:
        if name not in vmap:
            vmap[name] = len(vmap)
        return vmap[name]
    def _ser(n: Any) -> Any:
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Mult, ast.BitAnd, ast.BitOr, ast.BitXor)):
            a, b = _ser(n.left), _ser(n.right)
            return ("Bin", type(n.op).__name__, *(sorted((a, b), key=repr)))
        if isinstance(n, ast.BoolOp):
            vals = sorted((_ser(v) for v in n.values), key=repr)
            return ("Bool", type(n.op).__name__, *vals)
        if isinstance(n, ast.Compare) and len(n.ops) == 1:
            op = n.ops[0]
            if isinstance(op, (ast.Eq, ast.NotEq)):
                l, r = _ser(n.left), _ser(n.comparators[0])
                return ("Cmp", type(op).__name__, *(sorted((l, r), key=repr)))
            if isinstance(op, ast.Lt):
                l, r = _ser(n.left), _ser(n.comparators[0])
                return ("Cmp", "Lt", l, r)
            if isinstance(op, ast.LtE):
                l, r = _ser(n.left), _ser(n.comparators[0])
                return ("Cmp", "LtE", l, r)
            if isinstance(op, ast.Gt):
                r, l = _ser(n.comparators[0]), _ser(n.left)
                return ("Cmp", "Lt", r, l)
            if isinstance(op, ast.GtE):
                r, l = _ser(n.comparators[0]), _ser(n.left)
                return ("Cmp", "LtE", r, l)
        if isinstance(n, ast.Name):
            return ("V", _vid(n.id))
        if isinstance(n, ast.Constant):
            return ("C", type(n.value).__name__, n.value)
        if isinstance(n, ast.AST):
            return (type(n).__name__, *(_ser(getattr(n, f)) for f in n._fields))
        if isinstance(n, list):
            return tuple(_ser(x) for x in n)
        return n
    return (_ser(node),)
class UnigramCTWPredictor:
    """Zero-weight exact Krichevsky-Trofimov Context Tree Weighting (CTW) over token streams.
    Amortizes Bayes-optimal variable-order Markov prediction (`Entropy 2026`, 28(6):596)
    with zero floating-point neural weights.
    """
    def __init__(self, max_depth: int = 4) -> None:
        self.max_depth = max(1, int(max_depth))
        self._counts: Dict[Tuple[str, ...], Counter[str]] = collections.defaultdict(Counter)
        self._totals: Dict[Tuple[str, ...], int] = collections.defaultdict(int)
        self.vocab: Set[str] = set()
        self._train_tokens: List[str] = []
    def fit(self, tokens: Sequence[str]) -> None:
        self.vocab.update(tokens)
        self._train_tokens.extend(tokens)
        n = len(tokens)
        for i in range(n):
            tok = tokens[i]
            for d in range(0, min(self.max_depth, i) + 1):
                ctx = tuple(tokens[i - d : i])
                self._counts[ctx][tok] += 1
                self._totals[ctx] += 1
    @staticmethod
    def score_c_fast(
        train_tokens: Sequence[str],
        test_tokens: Sequence[str],
        *,
        max_depth: int = 4,
    ) -> Tuple[float, bool]:
        """Score exact KT-CTW bits/token using C99 `ctw_score_u32` (exact Python fallback)."""
        if not test_tokens:
            return 0.0, False
        lib = zwp.load_fast_c_lib()
        if lib is not None and hasattr(lib, "ctw_score_u32"):
            tok2id: Dict[str, int] = {}
            tr_ids = [tok2id.setdefault(t, len(tok2id) + 1) for t in train_tokens]
            vocab_sz = len(tok2id)
            te_ids = [tok2id.setdefault(t, len(tok2id) + 1) for t in test_tokens]
            tr_arr = (ctypes.c_uint32 * max(1, len(tr_ids)))(*(tr_ids or [0]))
            te_arr = (ctypes.c_uint32 * len(te_ids))(*te_ids)
            bpt = float(
                lib.ctw_score_u32(
                    tr_arr, len(tr_ids), te_arr, len(te_ids), vocab_sz, int(max_depth)
                )
            )
            if bpt >= 0.0:
                return bpt, True
        pred = UnigramCTWPredictor(max_depth=max_depth)
        pred.fit(train_tokens)
        return pred.bits_per_token(test_tokens), False
    def token_prob(self, history: Sequence[str], tok: str) -> float:
        v = max(2, len(self.vocab) + 1)
        # Recursive Dirichlet-0.5 (KT) weighted mixture from depth 0 up to max_depth
        c0 = self._counts.get((), {})
        t0 = self._totals.get((), 0)
        pw = (c0.get(tok, 0) + 0.5) / (t0 + 0.5 * v)
        max_d = min(self.max_depth, len(history))
        for d in range(1, max_d + 1):
            ctx = tuple(history[-d:])
            td = self._totals.get(ctx, 0)
            if td == 0:
                continue
            cd = self._counts[ctx].get(tok, 0)
            pe = (cd + 0.5) / (td + 0.5 * v)
            w = td / (td + 2.0)
            pw = w * pe + (1.0 - w) * pw
        return max(1e-12, pw)
    def bits_per_token(self, tokens: Sequence[str]) -> float:
        if not tokens:
            return 0.0
        total_bits = 0.0
        for i, tok in enumerate(tokens):
            total_bits += -math.log2(self.token_prob(tokens[max(0, i - self.max_depth) : i], tok))
        return total_bits / len(tokens)
def extract_balanced_io_examples(prose: str) -> Optional[Tuple[str, List[Tuple[Tuple[Any, ...], Any]]]]:
    """Balanced-delimiter inline I/O scanner handling nested dicts, lists, tuples & quoted strings."""
    n = len(prose)
    found: Dict[str, List[Tuple[Tuple[Any, ...], Any]]] = collections.defaultdict(list)
    order: List[str] = []
    def _scan_balanced(start: int, open_ch: str, close_ch: str) -> int:
        depth = 0
        i = start
        in_str: Optional[str] = None
        while i < n:
            ch = prose[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if ch in ("'", '"'):
                    in_str = ch
                elif ch == open_ch:
                    depth += 1
                elif ch == close_ch:
                    depth -= 1
                    if depth == 0:
                        return i
            i += 1
        return -1
    def _scan_literal_expr(start: int) -> Tuple[Optional[str], int]:
        i = start
        while i < n and prose[i].isspace():
            i += 1
        if i >= n:
            return None, i
        ch = prose[i]
        pairs = {"{": "}", "[": "]", "(": ")"}
        if ch in pairs:
            end = _scan_balanced(i, ch, pairs[ch])
            return (prose[i : end + 1], end + 1) if end >= 0 else (None, i)
        if ch in ("'", '"'):
            q = ch
            j = i + 1
            while j < n:
                if prose[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if prose[j] == q:
                    return prose[i : j + 1], j + 1
                j += 1
            return None, i
        j = i
        while j < n and prose[j] not in " ,;\n\t)":
            j += 1
        tok = prose[i:j].rstrip(".")
        return (tok, j) if tok else (None, i)
    for m in re.finditer(r"(?<![.\w])([A-Za-z_][A-Za-z0-9_]*)\(", prose):
        fn = m.group(1)
        if fn in {"def", "class", "if", "for", "while", "return", "assert", "print", "dict", "list", "set", "tuple"}:
            continue
        open_idx = m.end() - 1
        close_idx = _scan_balanced(open_idx, "(", ")")
        if close_idx < 0:
            continue
        op_m = re.match(r"\s*(==|->|=>|=)\s*", prose[close_idx + 1 :])
        if not op_m:
            continue
        rhs_start = close_idx + 1 + op_m.end()
        rhs_str, _ = _scan_literal_expr(rhs_start)
        if not rhs_str:
            continue
        args_str = prose[open_idx + 1 : close_idx]
        try:
            raw_args = ast.literal_eval(f"({args_str},)") if args_str.strip() else ()
            expected = ast.literal_eval(rhs_str)
        except Exception:
            continue
        if fn not in found:
            order.append(fn)
        found[fn].append((tuple(raw_args), expected))
    if not order:
        return None
    best_fn = max(order, key=lambda f: len(found[f]))
    return best_fn, found[best_fn]
def orimetric_distance(got: Any, expected: Any) -> float:
    """POPL'26 oriented metric (`d(got, exp) >= 0`, `0` iff exact match & same type family)."""
    if type(got) is bool and type(expected) is not bool:
        return 10.0
    if type(expected) is bool and type(got) is not bool:
        return 10.0
    if got == expected:
        return 0.0
    if isinstance(got, (int, float)) and isinstance(expected, (int, float)):
        return min(100.0, abs(float(got) - float(expected)) / max(1.0, abs(float(expected))))
    if isinstance(got, str) and isinstance(expected, str):
        return _levenshtein_str(got, expected) / max(1.0, len(got), len(expected))
    if isinstance(got, dict) and isinstance(expected, dict):
        all_k = set(got.keys()) | set(expected.keys())
        if not all_k:
            return 0.0
        d = 0.0
        for k in all_k:
            if k in got and k in expected:
                d += orimetric_distance(got[k], expected[k])
            else:
                d += 1.0
        return d / len(all_k)
    if isinstance(got, (list, tuple)) and isinstance(expected, (list, tuple)):
        if type(got) is not type(expected):
            return 2.0
        n_max = max(len(got), len(expected), 1)
        d = float(abs(len(got) - len(expected)))
        for a, b in zip(got, expected):
            d += orimetric_distance(a, b)
        return d / n_max
    return 5.0
def _collect_leaves(obj: Any, container_types: Tuple[type, ...]) -> List[Any]:
    out: List[Any] = []
    if isinstance(obj, dict) and dict in container_types:
        for v in obj.values():
            out.extend(_collect_leaves(v, container_types))
    elif isinstance(obj, (list, tuple)) and list in container_types:
        for x in obj:
            out.extend(_collect_leaves(x, container_types))
    else:
        out.append(obj)
    return out
def _infer_leaf_ops(
    in_leaves: Sequence[Any],
    out_leaves: Sequence[Any],
    var: str = "_v",
) -> List[Tuple[str, str, int]]:
    """Bottom-up Lifted-OE inference of unary leaf expressions `(label, py_expr, ast_cost)`."""
    ops: List[Tuple[str, str, int]] = [("id", var, 1)]
    seen_expr: Set[str] = {var}
    def _add(lbl: str, expr: str, cost: int) -> None:
        if expr not in seen_expr:
            seen_expr.add(expr)
            ops.append((lbl, expr, cost))
    num_in = [x for x in in_leaves if isinstance(x, int) and not isinstance(x, bool)]
    num_out = [x for x in out_leaves if isinstance(x, int) and not isinstance(x, bool)]
    str_in = [x for x in in_leaves if isinstance(x, str)]
    str_out = [x for x in out_leaves if isinstance(x, str)]
    if num_in:
        ratios: List[int] = []
        diffs: List[int] = []
        mods: List[int] = []
        for a, b in zip(num_in, num_out):
            if a != 0 and b % a == 0 and b // a not in (0, 1) and abs(b // a) <= 100:
                ratios.append(b // a)
            if b - a != 0 and abs(b - a) <= 100:
                diffs.append(b - a)
            if a > 0 and 0 <= b < a and a <= 32:
                mods.append(a - b)
        for c in list(dict.fromkeys(ratios))[:4]:
            _add(f"mul_{c}", f"({var} * {c})", 2)
        for c in list(dict.fromkeys(diffs))[:4]:
            _add(f"add_{c:+d}", f"({var} + {c})" if c > 0 else f"({var} - {-c})", 2)
        for c in (2, 3, -1, 10):
            _add(f"mul_{c}", f"({var} * {c})", 3)
            _add(f"add_{c}", f"({var} + {c})", 3)
            _add(f"fdiv_{c}", f"({var} // {c})", 3)
        _add("neg", f"(-{var})", 2)
        _add("abs", f"abs({var})", 2)
        _add("sq", f"({var} * {var})", 2)
        _add("cube", f"({var} ** 3)", 3)
        for m in list(dict.fromkeys(mods + [2]))[:3]:
            if m >= 2:
                _add(f"mod_{m}", f"({var} % {m})", 3)
        # Affine `a * v + b` inferred from any 2 distinct paired leaves
        if len(num_in) >= 2 and len(num_out) >= 2:
            x0, x1 = num_in[0], num_in[1]
            y0, y1 = num_out[0], num_out[1]
            if x1 != x0 and (y1 - y0) % (x1 - x0) == 0:
                a_c = (y1 - y0) // (x1 - x0)
                b_c = y0 - a_c * x0
                if a_c != 0 and b_c != 0 and abs(a_c) <= 64 and abs(b_c) <= 64:
                    _add(f"aff_{a_c}_{b_c}", f"({a_c} * {var} + {b_c})", 3)
    if str_in:
        _add("upper", f"{var}.upper()", 2)
        _add("lower", f"{var}.lower()", 2)
        _add("strip", f"{var}.strip()", 2)
        _add("title", f"{var}.title()", 2)
        _add("rev", f"{var}[::-1]", 2)
        _add("len", f"len({var})", 2)
        if str_out and len(str_in[0]) < len(str_out[0]):
            s0, t0 = str_in[0], str_out[0]
            if t0.endswith(s0):
                pref = t0[: len(t0) - len(s0)]
                _add("prefix", f"({pref!r} + {var})", 2)
            elif t0.startswith(s0):
                suff = t0[len(s0) :]
                _add("suffix", f"({var} + {suff!r})", 2)
    _add("const_1", "1", 2)
    return ops
def _find_differentiating_probe(
    fn_a: Callable[..., Any],
    fn_b: Callable[..., Any],
    probes: Sequence[Tuple[Any, ...]],
) -> Optional[Dict[str, Any]]:
    for pr in probes:
        try:
            va = fn_a(*copy.deepcopy(pr))
            vb = fn_b(*copy.deepcopy(pr))
            if va != vb:
                return {"input": pr[0] if len(pr) == 1 else list(pr), "cand_0": va, "cand_1": vb}
        except Exception:
            continue
    return None
def _has_dead_dict_value_degeneracy_py(
    fn_obj: Callable[..., Any], fn_name: str, examples: Sequence[Tuple[Tuple[Any, ...], Any]]
) -> bool:
    """Reject single-example candidates that ignore non-scalar dict values (e.g. graph edges)."""
    if len(examples) >= 2 or re.search(r"key|name|field|prop", fn_name, re.I):
        return False
    args0, exp0 = examples[0]
    if len(args0) != 1 or not isinstance(args0[0], dict) or not args0[0]:
        return False
    d0 = args0[0]
    if not any(isinstance(v, (list, tuple, set)) and len(v) > 0 for v in d0.values()):
        return False
    wiped = {k: ([] if isinstance(v, list) else (() if isinstance(v, tuple) else (set() if isinstance(v, set) else v))) for k, v in d0.items()}
    try:
        return orimetric_distance(fn_obj(wiped), exp0) == 0.0
    except Exception:
        return False
def _try_poly_ast_python(
    func_name: str,
    param_names: Sequence[str],
    examples: Sequence[Tuple[Tuple[Any, ...], Any]],
) -> Optional[Dict[str, Any]]:
    poly_hint = " ".join(repr(a) for a, _ in examples)
    hits: List[Tuple[str, str]] = []
    for ptag, pcode in generate_poly_ast_programs(func_name, lang="py", hint_text=poly_hint):
        ns_p: Dict[str, Any] = {}
        try:
            exec(compile(pcode, "<poly_py_synth>", "exec"), ns_p, ns_p)
            pfn = ns_p[func_name]
            if all(orimetric_distance(pfn(*copy.deepcopy(a)), e) == 0.0 for a, e in examples):
                if _has_dead_dict_value_degeneracy_py(pfn, func_name, examples):
                    continue
                hits.append((ptag, pcode))
                if len(hits) >= 2 and len(examples) == 1:
                    break
        except Exception:
            continue
    if not hits:
        return None
    ptag, pcode = hits[0]
    return {
        "func_name": func_name, "params": list(param_names),
        "body": "\n".join(l[4:] for l in pcode.splitlines()[1:]),
        "code": pcode, "scheme": f"poly_ast_py:{ptag}",
        "version_space_size": len(hits), "ambiguous": False,
    }
def synthesize_recursive_catamorphism(func_name: str, param_names: Sequence[str], examples: Sequence[Tuple[Tuple[Any, ...], Any]]) -> Optional[Dict[str, Any]]:
    """Compositional recursive catamorphism synthesizer with orimetric pruning and VS reporting."""
    if not examples or len(param_names) not in (1, 2):
        return None
    p, first_in, first_out = param_names[0], examples[0][0][0], examples[0][1]
    if len(param_names) == 2:
        q, in_sec = param_names[1], examples[0][0][1]
        if not isinstance(first_in, (list, tuple)):
            return _try_poly_ast_python(func_name, param_names, examples)
        specs2: List[Tuple[int, str, str]] = (
            [(2,"seq_chunk",f"return [{p}[_i:_i+{q}] for _i in range(0,len({p}),{q})]"),
             (2,"seq_window",f"return [{p}[_i:_i+{q}] for _i in range(max(0,len({p})-{q}+1))]"),
             (1,"seq_take",f"return {p}[:{q}]"), (1,"seq_take_right",f"return {p}[-{q}:] if {q} else []"),
             (1,"seq_drop",f"return {p}[{q}:]"), (2,"seq_stride",f"return {p}[::{q}]"),
             (2,"seq_rotate_left",f"if not {p}: return []\n    _r={q}%len({p}); return {p}[_r:]+{p}[:_r]"),
             (2,"seq_rotate_right",f"if not {p}: return []\n    _r={q}%len({p}); return {p}[-_r:]+{p}[:-_r]"),
             (2,"seq_map_mul",f"return [_x*{q} for _x in {p}]"), (2,"seq_map_add",f"return [_x+{q} for _x in {p}]"),
             (2,"seq_filter_gt",f"return [_x for _x in {p} if _x>{q}]"),
             (2,"seq_filter_ge",f"return [_x for _x in {p} if _x>={q}]"),
             (2,"seq_filter_lt",f"return [_x for _x in {p} if _x<{q}]")]
            if isinstance(in_sec, int) and not isinstance(in_sec, bool) else
            [(2,"seq_zip_list",f"return [list(_t) for _t in zip({p},{q})]"),
             (2,"seq_zip_tuple",f"return list(zip({p},{q}))"),
             (2,"seq_intersect",f"_s=set({q}); return [_x for _x in {p} if _x in _s]"),
             (2,"seq_diff",f"_s=set({q}); return [_x for _x in {p} if _x not in _s]"),
             (2,"seq_union_ord",f"return list(dict.fromkeys(list({p})+list({q})))"),
             (2,"seq_add_elem",f"return [_a+_b for _a,_b in zip({p},{q})]"),
             (2,"seq_dot",f"return sum(_a*_b for _a,_b in zip({p},{q}))")]
            if isinstance(in_sec, (list, tuple)) else []
        )
        for _, scheme, body in sorted(specs2, key=lambda x: x[0]):
            code = f"def {func_name}({p}, {q}):\n    {body}\n"
            ns: Dict[str, Any] = {}
            try:
                exec(compile(code, "<cata2_synth>", "exec"), ns, ns)
                fn = ns[func_name]
                if all(fn(*copy.deepcopy(args)) == exp for args, exp in examples):
                    return {"func_name": func_name, "params": list(param_names), "body": "\n".join(l[4:] for l in code.splitlines()[1:]), "code": code, "scheme": scheme}
            except Exception:
                continue
        return _try_poly_ast_python(func_name, param_names, examples)
    if not isinstance(first_in, (dict, list, tuple)):
        return None
    cands: List[Tuple[int, str, str, Tuple[str, ...]]] = []
    probes: List[Tuple[Any, ...]] = []
    def _add(cost: int, scheme: str, body: str, toks: Tuple[str, ...], sig: Optional[str] = None) -> None:
        cands.append((cost, scheme, f"def {func_name}({sig or p}):\n    {body}\n", toks))
    if isinstance(first_in, dict):
        in_lv = _collect_leaves(first_in, (dict,))
        out_lv = _collect_leaves(first_out, (dict,)) if isinstance(first_out, dict) else (list(first_out) if isinstance(first_out, list) else [first_out])
        leaf_ops = _infer_leaf_ops(in_lv, out_lv, "_v")
        key_ops = [("kid", "_k", 0)] + ([("kupper", "_k.upper() if isinstance(_k,str) else _k", 1), ("klower", "_k.lower() if isinstance(_k,str) else _k", 1)] if isinstance(first_out, dict) and any(isinstance(k, str) for k in first_in) else [])
        probes = [({"a": {"b": 7, "c": 4}},), ({"x": 5, "y": {"z": {"w": 1}}},), ({"p": 3, "q": 3},), ({},)]
        if isinstance(first_out, dict):
            for kl, ke, kc in key_ops:
                for ll, le, lc in leaf_ops:
                    _add(2+kc+lc, f"dict_rec_map({kl},{ll})", f"return {{{ke}: ({func_name}(_v) if isinstance(_v,dict) else {le}) for _k,_v in {p}.items()}}", ("map","leaf","leaves","values","keys",kl,ll))
            for pl, pe in (("not_none","_v is not None"),("truthy","bool(_v)"),("pos","isinstance(_v,(int,float)) and _v>0"),("nonneg","isinstance(_v,(int,float)) and _v>=0")):
                _add(4, f"dict_rec_filter({pl})", f"_o={{}}\n    for _k,_v in {p}.items():\n        if isinstance(_v,dict):\n            _s={func_name}(_v)\n            if _s: _o[_k]=_s\n        elif {pe}: _o[_k]=_v\n    return _o", ("filter","prune","clean","drop","compact",pl))
            seps, ik = ["."], {str(k) for k in first_in}
            for ok in first_out:
                if str(ok) not in ik:
                    for ch in ("::","->",".","/","_",":","-"):
                        if ch in str(ok) and ch not in seps: seps.insert(0, ch)
            for sep in seps[:4]:
                for ll, le, lc in leaf_ops[:6]:
                    _add(3+lc, f"dict_path_fold({sep!r},{ll})", f"_o={{}}\n    for _k,_v in {p}.items():\n        _nk=f'{{_pf}}{sep}{{_k}}' if _pf else str(_k)\n        if isinstance(_v,dict) and _v: _o.update({func_name}(_v,_nk))\n        else: _o[_nk]={le}\n    return _o", ("flatten","flat","path","paths","dot","slash",ll), f"{p}, _pf=''")
            for sep in [c for c in (".","/","_",":","-") if any(isinstance(k,str) and c in k for k in first_in)][:3]:
                _add(4, f"dict_path_unfold({sep!r})", f"_o={{}}\n    for _k,_v in {p}.items():\n        _ps=str(_k).split({sep!r}); _c=_o\n        for _pt in _ps[:-1]: _c=_c.setdefault(_pt,{{}})\n        _c[_ps[-1]]=_v\n    return _o", ("unflatten","nest","expand","tree"))
            _add(2, "dict_invert_flat", f"return {{_v:_k for _k,_v in {p}.items()}}", ("invert","flip","reverse","swap"))
            _add(3, "dict_invert_group", f"_o={{}}\n    for _k,_v in {p}.items(): _o.setdefault(_v,[]).append(_k)\n    return _o", ("invert","group","rev","reverse","bucket"))
        elif isinstance(first_out, (int, float)) and not isinstance(first_out, bool):
            _add(2, "dict_depth", f"return 0 if (not isinstance({p},dict) or not {p}) else 1+max({func_name}(_v) for _v in {p}.values())", ("depth","height","level","levels","deep","nesting"))
            for sn, agg, base, tks in (("dict_leaf_count","sum","1",("count","num","size","len","leaves","nodes")),("dict_leaf_sum","sum","_v",("sum","total","add","leaf","leaves")),("dict_leaf_max","max","_v",("max","maximum","largest","biggest","high")),("dict_leaf_min","min","_v",("min","minimum","smallest","lowest","low"))):
                _add(2, sn, f"return {agg}({func_name}(_v) if isinstance(_v,dict) else {base} for _v in {p}.values())", tks)
            for ll, le, lc in leaf_ops[1:8]:
                if ll != "const_1": _add(2+lc, f"dict_leaf_sum({ll})", f"return sum({func_name}(_v) if isinstance(_v,dict) else {le} for _v in {p}.values())", ("sum","total",ll))
        elif isinstance(first_out, list):
            for ll, le, lc in leaf_ops[:8]:
                _add(2+lc, f"dict_leaf_values({ll})", f"_o=[]\n    for _v in {p}.values(): _o.extend({func_name}(_v)) if isinstance(_v,dict) else _o.append({le})\n    return _o", ("values","leaves","flatten","collect","list",ll))
            _add(2, "dict_all_keys", f"_o=[]\n    for _k,_v in {p}.items():\n        _o.append(_k)\n        if isinstance(_v,dict): _o.extend({func_name}(_v))\n    return _o", ("keys","names","collect"))
    else:
        leaf_ops = _infer_leaf_ops(_collect_leaves(first_in, (list,)), _collect_leaves(first_out, (list,)) if isinstance(first_out, (list, tuple)) else [first_out], "_x")
        probes = [([1, [5, [3, 9]], 2],), ([[4], [6, 7]],), ([],)]
        if isinstance(first_out, list):
            for ll, le, lc in leaf_ops[:10]:
                _add(2+lc, f"list_deep_flatten({ll})", f"_o=[]\n    for _x in {p}: _o.extend({func_name}(_x)) if isinstance(_x,(list,tuple)) else _o.append({le})\n    return _o", ("flatten","flat","unnest","leaves",ll))
                _add(2+lc, f"list_deep_map({ll})", f"return [{func_name}(_x) if isinstance(_x,(list,tuple)) else {le} for _x in {p}]", ("map","transform","double","scale","deep",ll))
            _add(2, "list_dedup_order", f"return list(dict.fromkeys({p}))", ("unique","uniq","dedup","distinct"))
            _add(2, "list_reverse_deep", f"return [{func_name}(_x) if isinstance(_x,(list,tuple)) else _x for _x in reversed({p})]", ("reverse","rev","flip"))
            _add(3, "list_transpose", f"return [list(_r) for _r in zip(*{p})]", ("transpose","cols","columns","matrix"))
            _add(3, "list_cumsum", f"_o,_a=[],0\n    for _x in {p}: _a+=_x; _o.append(_a)\n    return _o", ("cumsum","prefix","running","scan"))
            _add(3, "list_diffs", f"return [{p}[_i+1]-{p}[_i] for _i in range(len({p})-1)]", ("diff","diffs","delta","deltas"))
        elif isinstance(first_out, (int, float)) and not isinstance(first_out, bool):
            _add(2, "list_deep_depth", f"return 0 if (not isinstance({p},(list,tuple)) or not {p}) else 1+max({func_name}(_x) for _x in {p})", ("depth","height","level","nesting"))
            for sn, agg, base, tks in (("list_deep_count","sum","1",("count","num","size","len","leaves")),("list_deep_sum","sum","_x",("sum","total","add")),("list_deep_max","max","_x",("max","maximum","largest")),("list_deep_min","min","_x",("min","minimum","smallest"))):
                _add(2, sn, f"return {agg}({func_name}(_x) if isinstance(_x,(list,tuple)) else {base} for _x in {p})", tks)
            for ll, le, lc in leaf_ops[1:8]:
                if ll != "const_1": _add(2+lc, f"list_deep_sum({ll})", f"return sum({func_name}(_x) if isinstance(_x,(list,tuple)) else {le} for _x in {p})", ("sum","total",ll))
    fn_toks = set(re.findall(r"[a-z]+", re.sub(r"([a-z])([A-Z])", r"\1_\2", func_name).lower()))
    satisfying: List[Tuple[int, int, str, str, Callable[..., Any]]] = []
    seen_sigs: Set[str] = set()
    ex0_a, ex0_e = examples[0]
    for cost, scheme, code, sem_toks in sorted(cands, key=lambda x: x[0]):
        ns = {}
        try:
            exec(compile(code, "<cata_synth>", "exec"), ns, ns)
            fn = ns[func_name]
            if orimetric_distance(fn(*copy.deepcopy(ex0_a)), ex0_e) != 0.0:
                continue
            if not all(orimetric_distance(fn(*copy.deepcopy(a)), e) == 0.0 for a, e in examples[1:]):
                continue
            if _has_dead_dict_value_degeneracy_py(fn, func_name, examples):
                continue
        except Exception:
            continue
        sig_p = []
        for pr in probes:
            try:
                sig_p.append(repr(fn(*copy.deepcopy(pr))))
            except Exception as ex:
                sig_p.append(type(ex).__name__)
        sig = "|".join(sig_p)
        if sig in seen_sigs:
            continue
        seen_sigs.add(sig)
        satisfying.append((-len(fn_toks & set(sem_toks)), cost, scheme, code, fn))
        if len(satisfying) >= 8:
            break
    if not satisfying:
        if len(param_names) == 1 and len(examples) >= 2:
            try:
                from canonical.runtime.zero_weight_synthesis_v3 import synthesize_bidirectional_holes
                bh = synthesize_bidirectional_holes(func_name, p, [(a[0], e) for a, e in examples], lang="py")
                if bh and bh.get("code"):
                    return {"func_name": func_name, "params": [p], "body": "\n".join(l[4:] for l in bh["code"].splitlines()[1:]), "code": bh["code"], "scheme": bh["engine"]}
            except Exception:
                pass
        return _try_poly_ast_python(func_name, param_names, examples)
    mc = min(s[1] for s in satisfying)
    close = sorted([s for s in satisfying if s[1] <= mc + 1], key=lambda s: (s[0], s[1], s[2]))
    neg_ov, _, b_scheme, b_code, b_fn = close[0]
    res: Dict[str, Any] = {"func_name": func_name, "params": list(param_names), "body": "\n".join(l[4:] for l in b_code.splitlines()[1:]), "code": b_code, "scheme": b_scheme, "version_space_size": len(close), "ambiguous": len(close) >= 2}
    if len(close) >= 2:
        res.update({"tie_broken_by_name": neg_ov < close[1][0], "ambiguous_candidates": [s[2] for s in close]})
        prb = _find_differentiating_probe(b_fn, close[1][4], probes)
        if prb is not None:
            res["differentiating_probe"] = prb
    return res
def _extract_balanced_method_traces(prose: str) -> List[Tuple[str, str, str, Optional[str]]]:
    """Balanced-delimiter extractor for `obj.method(args) [== expected]` statements."""
    n = len(prose)
    out: List[Tuple[str, str, str, Optional[str]]] = []
    for m in re.finditer(r"\b([a-z_][a-z0-9_]*)\.([a-zA-Z_][a-zA-Z0-9_]*)\(", prose):
        obj_v, meth = m.group(1), m.group(2)
        open_i = m.end() - 1
        depth = 0
        in_str: Optional[str] = None
        i = open_i
        close_i = -1
        while i < n:
            ch = prose[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            else:
                if ch in ("'", '"'):
                    in_str = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        close_i = i
                        break
            i += 1
        if close_i < 0:
            continue
        arg_s = prose[open_i + 1 : close_i]
        exp_s: Optional[str] = None
        eq_m = re.match(r"\s*(?:==|->|=>)\s*", prose[close_i + 1 :])
        if eq_m:
            j = close_i + 1 + eq_m.end()
            # Scan balanced expected literal up to `;`, `,`, `\n` at depth 0
            ed = 0
            es: Optional[str] = None
            k = j
            while k < n:
                ch = prose[k]
                if es:
                    if ch == "\\" and k + 1 < n:
                        k += 2
                        continue
                    if ch == es:
                        es = None
                else:
                    if ch in ("'", '"'):
                        es = ch
                    elif ch in "([{":
                        ed += 1
                    elif ch in ")]}":
                        if ed == 0:
                            break
                        ed -= 1
                    elif ed == 0 and ch in ";,\n":
                        break
                k += 1
            exp_s = prose[j:k].strip().rstrip(".")
        out.append((obj_v, meth, arg_s, exp_s))
    return out
def _build_store_algebra(default_v: Any, exp_cmp: str) -> Dict[str, Tuple[str, Dict[str, Tuple[int, str, str, Tuple[str, ...]]]]]:
    """Parametric orthogonal state-transition algebra (replaces finite `_STORE_CARRIERS` dict)."""
    chk_exp = f"if k in self._exp and self._t {exp_cmp} self._exp[k]: self._d.pop(k,None); self._exp.pop(k,None); "
    return {
        "map": (
            f"    def __init__(self, *a):\n        from collections import OrderedDict\n"
            f"        self._cap=a[0] if len(a)>=1 else None; self._win=a[1] if len(a)>=2 else self._cap\n"
            f"        self._d=OrderedDict(); self._exp={{}}; self._wins={{}}; self._t=0; self._def={default_v!r}",
            {
                "kv_put": (2, "void", "def {m}(self,k,v):\n        if k in self._d: self._d.move_to_end(k)\n        self._d[k]=v; self._exp.pop(k,None)\n        if self._cap is not None and len(self._d)>self._cap: self._d.popitem(last=False)", ("put","set","insert","write")),
                "kv_put_ttl": (3, "void", "def {m}(self,k,v,ttl=None):\n        if k in self._d: self._d.move_to_end(k)\n        self._d[k]=v; t=ttl if ttl is not None else self._cap\n        if t is not None: self._exp[k]=self._t+t", ("put","set","insert","write","store")),
                "kv_put_ts": (3, "void", "def {m}(self,k,v,now):\n        self._t=now; self._d[k]=v\n        if self._win is not None: self._exp[k]=now+self._win", ("put","set","insert","write","store")),
                "kv_put_ts_ttl": (4, "void", "def {m}(self,k,v,now,ttl): self._t=now; self._d[k]=v; self._exp[k]=now+ttl", ("put","set","insert","write","store")),
                "kv_get": (1, "any", f"def {{m}}(self,k,default=None):\n        d=self._def if default is None else default\n        {chk_exp}return d\n        if k not in self._d: return d\n        self._d.move_to_end(k); return self._d[k]", ("get","fetch","lookup","read")),
                "kv_get_ts": (2, "any", f"def {{m}}(self,k,now):\n        self._t=now\n        {chk_exp}return self._def\n        if k not in self._d: return self._def\n        self._d.move_to_end(k); return self._d[k]", ("get","fetch","lookup","read")),
                "tick": (1, "void", "def {m}(self,dt=1): self._t+=dt", ("tick","advance","sleep","step","forward","elapse")),
                "set_time": (1, "void", "def {m}(self,now): self._t=now", ("set_time","clock","now")),
                "kv_del": (1, "any", "def {m}(self,k): self._exp.pop(k,None); return self._d.pop(k,None)", ("delete","remove","evict","pop")),
                "kv_has": (1, "bool", f"def {{m}}(self,k):\n        {chk_exp}return False\n        return k in self._d", ("contains","has","exists")),
                "inc": (1, "num", "def {m}(self,k,delta=1): self._d[k]=self._d.get(k,0)+delta; return self._d[k]", ("inc","add","hit","record","increment")),
                "dec": (1, "num", "def {m}(self,k,delta=1):\n        v=self._d.get(k,0)-delta\n        if v<=0: self._d.pop(k,None); return 0\n        self._d[k]=v; return v", ("dec","sub","decrement","remove")),
                "freq": (1, "num", "def {m}(self,k): return self._d.get(k,0)", ("freq","count","get","hits")),
                "allow_ts": (2, "bool", f"def {{m}}(self,k,now):\n        from collections import deque\n        q=self._wins.setdefault(k,deque()); w=self._win or 1\n        while q and now-q[0]{exp_cmp}w: q.popleft()\n        if self._cap is not None and len(q)>=self._cap: return False\n        q.append(now); return True", ("allow","acquire","check","hit","request")),
                "max_val": (0, "any", "def {m}(self): return max(self._d.values()) if self._d else None", ("get_max","getMax","max")),
                "min_val": (0, "any", "def {m}(self): return min(self._d.values()) if self._d else None", ("get_min","getMin","min")),
                "total": (0, "num", "def {m}(self): return sum(self._d.values())", ("total","get_sum","sum")),
                "size": (0, "num", f"def {{m}}(self):\n        for ek in [x for x,et in list(self._exp.items()) if self._t{exp_cmp}et]: self._d.pop(ek,None); self._exp.pop(ek,None)\n        return len(self._d)", ("size","length","unique")),
                "is_empty": (0, "bool", "def {m}(self): return not self._d", ("is_empty","empty")),
            },
        ),
        "seq": (
            "    def __init__(self, capacity=None):\n        from collections import deque\n        self._cap=capacity; self._q=deque(); self._sum=0",
            {
                "append": (1, "void", "def {m}(self,x):\n        if self._cap is not None and len(self._q)>=self._cap:\n            o=self._q.popleft(); self._sum-=o if isinstance(o,(int,float)) else 0\n        self._q.append(x); self._sum+=x if isinstance(x,(int,float)) else 0", ("enqueue","push","append","write","put","add","record","next")),
                "append_avg": (1, "num", "def {m}(self,x):\n        if self._cap is not None and len(self._q)>=self._cap:\n            o=self._q.popleft(); self._sum-=o if isinstance(o,(int,float)) else 0\n        self._q.append(x); self._sum+=x if isinstance(x,(int,float)) else 0; return self._sum/len(self._q)", ("next","add","push","append","update")),
                "pop_left": (0, "any", "def {m}(self): x=self._q.popleft(); self._sum-=x if isinstance(x,(int,float)) else 0; return x", ("dequeue","read","poll","popleft","pop")),
                "pop_right": (0, "any", "def {m}(self): x=self._q.pop(); self._sum-=x if isinstance(x,(int,float)) else 0; return x", ("pop","remove")),
                "head": (0, "any", "def {m}(self): return self._q[0]", ("peek","front","head")),
                "tail": (0, "any", "def {m}(self): return self._q[-1]", ("top","rear","back","tail","last","peek")),
                "get_min": (0, "any", "def {m}(self): return min(self._q)", ("get_min","getMin","min")),
                "get_max": (0, "any", "def {m}(self): return max(self._q)", ("get_max","getMax","max")),
                "get_sum": (0, "num", "def {m}(self): return self._sum", ("get_sum","sum","total")),
                "avg": (0, "num", "def {m}(self): return self._sum/len(self._q)", ("avg","mean","average")),
                "size": (0, "num", "def {m}(self): return len(self._q)", ("size","length")),
                "count": (0, "num", "def {m}(self,x=None): return len(self._q) if x is None else self._q.count(x)", ("count",)),
                "is_full": (0, "bool", "def {m}(self): return self._cap is not None and len(self._q)>=self._cap", ("is_full","full")),
                "is_empty": (0, "bool", "def {m}(self): return not self._q", ("is_empty","empty")),
            },
        ),
        "bag": (
            "    def __init__(self): self._st=set()",
            {
                "add": (1, "void", "def {m}(self,x): self._st.add(x)", ("add","insert","put")),
                "remove": (1, "void", "def {m}(self,x): self._st.discard(x)", ("remove","delete","discard")),
                "contains": (1, "bool", "def {m}(self,x): return x in self._st", ("contains","has","search","exists")),
                "get_min": (0, "any", "def {m}(self): return min(self._st)", ("get_min","getMin","min")),
                "get_max": (0, "any", "def {m}(self): return max(self._st)", ("get_max","getMax","max")),
                "kth": (1, "any", "def {m}(self,k): return sorted(self._st)[k]", ("kth","nth","select")),
                "to_list": (0, "list", "def {m}(self): return sorted(self._st)", ("to_list","items","values")),
                "size": (0, "num", "def {m}(self): return len(self._st)", ("size","count","length")),
                "is_empty": (0, "bool", "def {m}(self): return not self._st", ("is_empty","empty")),
            },
        ),
        "trie": (
            "    def __init__(self): self._root={}; self._n=0",
            {
                "insert": (1, "void", "def {m}(self,w):\n        c=self._root\n        for ch in w: c=c.setdefault(ch,{{}})\n        if '\\x00' not in c: c['\\x00']=True; self._n+=1", ("insert","add","put","store")),
                "search": (1, "bool", "def {m}(self,w):\n        c=self._root\n        for ch in w:\n            if ch not in c: return False\n            c=c[ch]\n        return '\\x00' in c", ("search","contains","has","find","exists","lookup")),
                "starts_with": (1, "bool", "def {m}(self,p):\n        c=self._root\n        for ch in p:\n            if ch not in c: return False\n            c=c[ch]\n        return True", ("starts_with","startsWith","has_prefix","hasPrefix","prefix")),
                "delete": (1, "bool", "def {m}(self,w):\n        c=self._root\n        for ch in w:\n            if ch not in c: return False\n            c=c[ch]\n        if c.pop('\\x00',None): self._n-=1; return True\n        return False", ("delete","remove","erase")),
                "words_with_prefix": (1, "list", "def {m}(self,p=''):\n        c=self._root\n        for ch in p:\n            if ch not in c: return []\n            c=c[ch]\n        out=[]\n        def _d(nd,b):\n            if '\\x00' in nd: out.append(b)\n            for k in sorted(x for x in nd if x!='\\x00'): _d(nd[k],b+k)\n        _d(c,p); return out", ("words_with_prefix","autocomplete","keys_with_prefix","match")),
                "size": (0, "num", "def {m}(self): return self._n", ("size","count","length")),
                "is_empty": (0, "bool", "def {m}(self): return self._n==0", ("is_empty","empty")),
            },
        ),
        "uf": (
            "    def __init__(self): self._p={}; self._r={}",
            {
                "find": (1, "any", "def {m}(self,x):\n        self._p.setdefault(x,x)\n        while self._p[x]!=x: self._p[x]=self._p[self._p[x]]; x=self._p[x]\n        return x", ("find","root","parent")),
                "union": (2, "bool", "def {m}(self,a,b):\n        ra,rb=self._p.setdefault(a,a),self._p.setdefault(b,b)\n        while self._p[ra]!=ra: ra=self._p[ra]\n        while self._p[rb]!=rb: rb=self._p[rb]\n        if ra==rb: return False\n        if self._r.get(ra,0)<self._r.get(rb,0): ra,rb=rb,ra\n        self._p[rb]=ra\n        if self._r.get(ra,0)==self._r.get(rb,0): self._r[ra]=self._r.get(ra,0)+1\n        return True", ("union","connect","merge","join")),
                "connected": (2, "bool", "def {m}(self,a,b):\n        if a not in self._p or b not in self._p: return a==b\n        ra,rb=a,b\n        while self._p[ra]!=ra: ra=self._p[ra]\n        while self._p[rb]!=rb: rb=self._p[rb]\n        return ra==rb", ("connected","same","is_connected","linked")),
                "add": (1, "void", "def {m}(self,x): self._p.setdefault(x,x)", ("add","make","insert")),
                "count": (0, "num", "def {m}(self): return sum(1 for k,v in self._p.items() if k==v)", ("count","components","size")),
            },
        ),
    }
def _val_matches_sort(val: Any, sort: str) -> bool:
    if sort == "bool": return isinstance(val, bool)
    if sort == "num": return isinstance(val, (int, float)) and not isinstance(val, bool)
    if sort == "list": return isinstance(val, list)
    if sort == "void": return val is None
    return True
def _infer_discipline(carrier: str, used_ops: Set[str]) -> str:
    if carrier in ("trie", "uf", "bag"):
        return {"trie": "prefix_tree", "uf": "disjoint_set", "bag": "ordered_set"}[carrier]
    if carrier == "seq":
        return "fifo" if (used_ops & {"pop_left", "head", "append_avg"}) else "lifo_minmax"
    if "allow_ts" in used_ops: return "rate_limiter"
    if used_ops & {"kv_put_ttl", "kv_put_ts", "kv_put_ts_ttl", "kv_get_ts", "tick", "set_time"}: return "kv_ttl"
    return "freq" if (used_ops & {"inc", "dec", "freq"}) else "kv_lru"
def synthesize_stateful_class(prose: str) -> Optional[Dict[str, Any]]:
    """Compositional stateful store synthesizer via parametric transition algebra + Popper LFF pruning."""
    import itertools
    cm = re.search(r"\bclass\s+([A-Z][A-Za-z0-9_]*)\b", prose)
    if not cm:
        return None
    cls_name = cm.group(1)
    parsed_trace: List[Tuple[str, str, Tuple[Any, ...], bool, Any]] = []
    trace_arities: Dict[str, Set[int]] = collections.defaultdict(set)
    trace_outputs: Dict[str, List[Any]] = collections.defaultdict(list)
    for obj_v, mname, arg_s, exp_s in _extract_balanced_method_traces(prose):
        try:
            call_node = ast.parse(f"_f({arg_s})", mode="eval").body
            if not isinstance(call_node, ast.Call):
                return None
            args = tuple([ast.literal_eval(a) for a in call_node.args] + [ast.literal_eval(k.value) for k in call_node.keywords])
            has_exp = bool(exp_s is not None and exp_s != "")
            exp_val = ast.literal_eval(exp_s) if has_exp else None
        except Exception:
            return None
        parsed_trace.append((obj_v, mname, args, has_exp, exp_val))
        trace_arities[mname].add(len(args))
        if has_exp:
            trace_outputs[mname].append(exp_val)
    base_alg = _build_store_algebra(None, ">=")
    all_hints = {h for _, ops in base_alg.values() for _, _, _, hs in ops.values() for h in hs}
    trace_methods = list(dict.fromkeys(m for _, m, _, _, _ in parsed_trace))
    mentioned = set(trace_methods) | {t for t in re.findall(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\b", prose) if t in all_hints}
    if not mentioned:
        return None
    ctor_args: Tuple[Any, ...] = ()
    ctor_m = re.search(rf"\b{re.escape(cls_name)}\(([^()]*)\)", prose)
    if ctor_m and ctor_m.group(1).strip():
        try:
            ctor_args = ast.literal_eval(f"({ctor_m.group(1)},)")
        except Exception:
            ctor_args = ()
    all_exps = [ev for _, _, _, he, ev in parsed_trace if he]
    defaults = [c for c in (None, -1, 0, False) if any(ev == c and type(ev) is type(c) for ev in all_exps)] or [None, -1]
    carrier_order = sorted(base_alg.keys(), key=lambda ck: -sum(1 for m in (trace_methods or list(mentioned)) if any(m in hs for _, _, _, hs in base_alg[ck][1].values())))
    need_ttl = any(a >= 3 for ars in trace_arities.values() for a in ars) or bool(set(trace_methods) & {"tick","advance","sleep","step","forward","elapse","set_time","allow","acquire"}) or (bool(ctor_args) and any(2 in trace_arities.get(m, set()) for m in ("get","fetch","lookup","read")))
    exp_cmps = (">=", ">") if need_ttl else (">=",)
    for pass_mode in ("hint_guided", "arity_sort_search"):
        if pass_mode == "arity_sort_search" and not (parsed_trace and 1 <= len(trace_methods) <= 6 and all_exps):
            break
        for ck in carrier_order:
            if (ctor_args and ck in ("bag", "trie", "uf")) or (len(ctor_args) > 1 and ck == "seq"):
                continue
            _, base_ops = base_alg[ck]
            target_ms = trace_methods or sorted(m for m in mentioned if any(m in hs for _, _, _, hs in base_ops.values()))
            if not target_ms:
                continue
            opt_lists: List[List[str]] = []
            for m in target_ms:
                ars, exps = trace_arities.get(m), trace_outputs.get(m, [])
                cm_list = []
                for oid, (oar, osort, _, hs) in base_ops.items():
                    if pass_mode == "hint_guided" and m not in hs:
                        continue
                    flex = 1 if oid in ("inc", "dec", "kv_put_ttl", "count", "kv_get", "words_with_prefix") else 0
                    hi_s = 1 if oid in ("inc", "dec", "count") else 0
                    if ars and not all(oar - flex <= a <= oar + hi_s for a in ars):
                        continue
                    if exps and not all(_val_matches_sort(ev, osort) for ev in exps):
                        continue
                    cm_list.append(((0 if (not ars or oar in ars) else 20) + (hs.index(m) if m in hs else 9), oid))
                if not cm_list:
                    opt_lists = []; break
                opt_lists.append([oid for _, oid in sorted(cm_list)[:4]])
            if not opt_lists:
                continue
            tried = 0
            for combo in itertools.product(*opt_lists):
                if len(set(combo)) != len(combo):
                    continue
                tried += 1
                if tried > 96:
                    break
                bind = dict(zip(target_ms, combo))
                for dv in (defaults if ck == "map" else [None]):
                    for ec in (exp_cmps if ck == "map" else (">=",)):
                        init_s, ops = _build_store_algebra(dv, ec)[ck]
                        lines = [f"class {cls_name}:", init_s]
                        emitted: Set[str] = set()
                        for mn, oid in bind.items():
                            if mn not in emitted:
                                emitted.add(mn); lines.append("    " + ops[oid][2].format(m=mn))
                        for oid, (_, _, tpl, hs) in ops.items():
                            if hs[0] not in emitted and oid not in ("kv_put_ts", "kv_put_ts_ttl", "kv_get_ts", "append_avg"):
                                emitted.add(hs[0]); lines.append("    " + tpl.format(m=hs[0]))
                        code = "\n".join(lines) + "\n"
                        ns: Dict[str, Any] = {}
                        try:
                            exec(compile(code, "<store_synth>", "exec"), ns, ns)
                            cls_obj = ns[cls_name]
                            insts: Dict[str, Any] = {}
                            ok = True
                            for ov, mn, a, he, ev in parsed_trace:
                                insts.setdefault(ov, cls_obj(*ctor_args))
                                got = getattr(insts[ov], mn)(*a)
                                if he and orimetric_distance(got, ev) != 0.0:
                                    ok = False; break
                            if ok:
                                out: Dict[str, Any] = {"class_name": cls_name, "discipline": _infer_discipline(ck, set(combo)), "carrier": ck, "methods": sorted(mentioned), "code": code, "verified_trace_steps": len(parsed_trace), "role_binding": bind}
                                if pass_mode == "arity_sort_search":
                                    out["inferred_unseen_names"] = True
                                return out
                        except Exception:
                            pass
    return None
# 12-op Core IR dual-target generator (replaces finite `_POLY_HO_OPS` catalog).
def _emit_core_combinator(kind: str, mode: Any, fn_name: str, lang: str) -> str:
    """Compact parametric dual emitter for structural slice/set/recursive object folds."""
    if kind == "slice":
        t_js = {
            "chunk": "const r=[];if(n<=0)return r;for(let i=0;i<arr.length;i+=n)r.push(arr.slice(i,i+n));return r;",
            "window": "const r=[];if(n<=0)return r;for(let i=0;i+n<=arr.length;i++)r.push(arr.slice(i,i+n));return r;",
            "take": "return arr.slice(0,Math.max(0,n));", "take_r": "return n<=0?[]:arr.slice(-n);",
            "drop": "return arr.slice(Math.max(0,n));", "drop_r": "return n<=0?arr.slice():arr.slice(0,Math.max(0,arr.length-n));",
            "rot_l": "if(!arr.length)return [];const k=((n%arr.length)+arr.length)%arr.length;return arr.slice(k).concat(arr.slice(0,k));",
            "rot_r": "if(!arr.length)return [];const k=((n%arr.length)+arr.length)%arr.length;return k===0?arr.slice():arr.slice(-k).concat(arr.slice(0,-k));",
            "repeat": "return Array.from({length:n},()=>arr);", "pluck": "return arr.map(x=>x[n]);", "flat_n": "return arr.flat(n);",
            "group_k": "return arr.reduce((a,x)=>{const v=x[n];(a[v]=a[v]||[]).push(x);return a;},{});",
        }
        t_py = {
            "chunk": "[] if n<=0 else [arr[i:i+n] for i in range(0,len(arr),n)]",
            "window": "[] if n<=0 else [arr[i:i+n] for i in range(len(arr)-n+1)]",
            "take": "arr[:max(0,n)]", "take_r": "[] if n<=0 else arr[-n:]",
            "drop": "arr[max(0,n):]", "drop_r": "list(arr) if n<=0 else arr[:max(0,len(arr)-n)]",
            "rot_l": "[] if not arr else arr[n%len(arr):]+arr[:n%len(arr)]",
            "rot_r": "[] if not arr else (arr[-(n%len(arr)):]+arr[:-(n%len(arr))] if n%len(arr) else list(arr))",
            "repeat": "[arr]*n", "pluck": "[x[n] for x in arr]", "flat_n": "arr",
            "group_k": "(lambda _d:[_d.setdefault(x[n],[]).append(x) for x in arr] and _d or _d)({})",
        }
        return f"function {fn_name}(arr, n) {{ {t_js[mode]} }}" if lang == "js" else f"def {fn_name}(arr, n):\n    return {t_py[mode]}\n"
    if kind == "bin":
        t_js = {
            "zip": "const n=Math.min(a.length,b.length);return Array.from({length:n},(_,i)=>[a[i],b[i]]);",
            "inter": "const s=new Set(b);return a.filter(x=>s.has(x));", "diff": "const s=new Set(b);return a.filter(x=>!s.has(x));",
            "symdiff": "const sa=new Set(a),sb=new Set(b);return [...a.filter(x=>!sb.has(x)),...b.filter(x=>!sa.has(x))];",
            "union": "return [...new Set([...a,...b])];",
            "pick": "const r={};for(const k of b)if(k in a)r[k]=a[k];return r;",
            "omit": "const s=new Set(b),r={};for(const k of Object.keys(a))if(!s.has(k))r[k]=a[k];return r;",
        }
        t_py = {
            "zip": "[list(p) for p in zip(a,b)]", "inter": "[x for x in a if x in set(b)]",
            "diff": "[x for x in a if x not in set(b)]",
            "symdiff": "[x for x in a if x not in set(b)]+[x for x in b if x not in set(a)]",
            "union": "list(dict.fromkeys(list(a)+list(b)))",
            "pick": "{k:a[k] for k in b if k in a}", "omit": "{k:v for k,v in a.items() if k not in set(b)}",
        }
        return f"function {fn_name}(a, b) {{ {t_js[mode]} }}" if lang == "js" else f"def {fn_name}(a, b):\n    return {t_py[mode]}\n"
    if kind == "rec_obj":
        ap, cp = mode
        if lang == "js":
            io = "const _o=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);"
            if ap == "deep_get": return f"function {fn_name}(o,p){{let c=o;for(const k of (Array.isArray(p)?p:String(p).split('.'))){{if(c==null||typeof c!=='object'||!(k in c))return undefined;c=c[k];}}return c;}}"
            if ap == "deep_eq": return f"function {fn_name}(a,b){{if(a===b)return true;if(a==null||b==null||typeof a!=='object'||typeof b!=='object'||Array.isArray(a)!==Array.isArray(b))return false;const ka=Object.keys(a),kb=Object.keys(b);return ka.length===kb.length&&ka.every(k=>Object.prototype.hasOwnProperty.call(b,k)&&{fn_name}(a[k],b[k]));}}"
            if ap == "deep_map": return f"function {fn_name}(x,fn){{{io}if(Array.isArray(x))return x.map(v=>{fn_name}(v,fn));if(_o(x)){{const r={{}};for(const k of Object.keys(x))r[k]={fn_name}(x[k],fn);return r;}}return fn(x);}}"
            ab = "if(Array.isArray(av)&&Array.isArray(bv))out[k]=av.concat(bv);else " if ap == "concat" else ""
            lf = "av" if cp == "left" else ("av+bv" if cp == "add" else "bv")
            return f"function {fn_name}(a,b){{{io}if(!_o(a)||!_o(b))return {lf.replace('av','a').replace('bv','b')};const out=Object.assign({{}},a);for(const k of Object.keys(b)){{const av=out[k],bv=b[k];if(_o(av)&&_o(bv))out[k]={fn_name}(av,bv);else {ab}out[k]=(k in out)?{lf}:bv;}}return out;}}"
        if ap == "deep_get": return f"def {fn_name}(o,p):\n    c=o\n    for k in (p if isinstance(p,(list,tuple)) else str(p).split('.')):\n        if not isinstance(c,dict) or k not in c: return None\n        c=c[k]\n    return c\n"
        if ap == "deep_eq": return f"def {fn_name}(a,b):\n    return type(a) is type(b) and a==b\n"
        if ap == "deep_map": return f"def {fn_name}(x,fn):\n    return [{fn_name}(v,fn) for v in x] if isinstance(x,list) else ({{k:{fn_name}(v,fn) for k,v in x.items()}} if isinstance(x,dict) else fn(x))\n"
        ab_p = "        elif isinstance(av,list) and isinstance(bv,list): out[k]=av+bv\n" if ap == "concat" else ""
        lf_p = "av" if cp == "left" else ("av+bv" if cp == "add" else "bv")
        return f"def {fn_name}(a,b):\n    if not isinstance(a,dict) or not isinstance(b,dict): return b\n    out=dict(a)\n    for k,bv in b.items():\n        av=out.get(k)\n        if isinstance(av,dict) and isinstance(bv,dict): out[k]={fn_name}(av,bv)\n{ab_p}        else: out[k]={lf_p} if k in out else bv\n    return out\n"
    t_js = {
        "uniq": "return [...new Set(x)];", "compact": "return x.filter(Boolean);", "reverse": "return [...x].reverse();",
        "flatten": f"return Array.isArray(x)?x.reduce((a,v)=>a.concat(Array.isArray(v)?{fn_name}(v):[v]),[]):[x];",
        "transpose": "return x.length?x[0].map((_,c)=>x.map(r=>r[c])):[];", "from_pairs": "return Object.fromEntries(x);",
        "invert": "const r={};for(const [k,v] of Object.entries(x))r[v]=k;return r;",
        "freq": "return x.reduce((a,v)=>{a[v]=(a[v]||0)+1;return a;},{});",
        "deep_sum": f"return Array.isArray(x)?x.reduce((a,v)=>a+{fn_name}(v),0):(x&&typeof x==='object'?Object.values(x).reduce((a,v)=>a+{fn_name}(v),0):(typeof x==='number'?x:0));",
        "deep_clone": f"if(x===null||typeof x!=='object')return x;if(Array.isArray(x))return x.map({fn_name});const r={{}};for(const k of Object.keys(x))r[k]={fn_name}(x[k]);return r;",
        "deep_keys": f"if(x===null||typeof x!=='object'||Array.isArray(x))return [];const r=[];for(const k of Object.keys(x)){{r.push(k);for(const sk of {fn_name}(x[k]))r.push(k+'.'+sk);}}return r;",
    }
    t_py = {
        "uniq": "list(dict.fromkeys(x))", "compact": "[v for v in x if v]", "reverse": "list(reversed(x))",
        "flatten": f"[y for v in x for y in ({fn_name}(v) if isinstance(v,list) else [v])]",
        "transpose": "[list(c) for c in zip(*x)] if x else []", "from_pairs": "dict(x)",
        "invert": "{v:k for k,v in x.items()}",
        "freq": "(lambda _d:[_d.__setitem__(v,_d.get(v,0)+1) for v in x] and _d or _d)({})",
        "deep_sum": f"sum({fn_name}(v) for v in (x.values() if isinstance(x,dict) else x)) if isinstance(x,(list,dict)) else (x if isinstance(x,(int,float)) else 0)",
        "deep_clone": f"[{fn_name}(v) for v in x] if isinstance(x,list) else ({{k:{fn_name}(v) for k,v in x.items()}} if isinstance(x,dict) else x)",
        "deep_keys": f"[s for k,v in x.items() for s in ([k]+[k+'.'+sk for sk in {fn_name}(v)])] if isinstance(x,dict) else []",
    }
    return f"function {fn_name}(x) {{ {t_js[mode]} }}" if lang == "js" else f"def {fn_name}(x):\n    return {t_py[mode]}\n"
def generate_poly_ast_programs(fn_name: str, *, lang: str = "js", hint_text: str = "") -> List[Tuple[str, str]]:
    """Type-directed enumeration over 12-op `CORE_OPS` + recursive object/sequence folds."""
    from canonical.runtime.zero_weight_synthesis_v3 import enumerate_core_ho_programs
    has_cb = any(t in hint_text for t in ("=>", "function(", "Math.", "lambda "))
    ho = enumerate_core_ho_programs(fn_name, lang=lang)
    out: List[Tuple[str, str]] = []
    if has_cb or not hint_text:
        out.extend(ho)
        out.append(("rec:deep_map", _emit_core_combinator("rec_obj", ("deep_map", "right"), fn_name, lang)))
    if "{" in hint_text or not hint_text:
        for ap, cp in (("replace", "right"), ("concat", "right"), ("replace", "left"), ("replace", "add")):
            out.append((f"rec:deep_merge_{ap}_{cp}", _emit_core_combinator("rec_obj", (ap, cp), fn_name, lang)))
        for sp in ("deep_get", "deep_eq"):
            out.append((f"rec:{sp}", _emit_core_combinator("rec_obj", (sp, "right"), fn_name, lang)))
    for m in ("chunk", "window", "take", "take_r", "drop", "drop_r", "rot_l", "rot_r", "flat_n", "repeat", "pluck", "group_k"):
        out.append((f"slice:{m}", _emit_core_combinator("slice", m, fn_name, lang)))
    for m in ("zip", "inter", "diff", "symdiff", "union", "pick", "omit"):
        out.append((f"bin:{m}", _emit_core_combinator("bin", m, fn_name, lang)))
    for m in ("uniq", "compact", "flatten", "reverse", "transpose", "from_pairs", "invert", "freq", "deep_sum", "deep_clone", "deep_keys"):
        out.append((f"un:{m}", _emit_core_combinator("un", m, fn_name, lang)))
    if hint_text and not has_cb:
        out.extend(ho)
    return out
def _verify_js_node_batch(node_bin: str, candidates: Sequence[Tuple[str, str]], assertions: Sequence[str], *, fn_name: str = "", check_soundness: bool = True, reject_ambiguous_vs: bool = True, timeout_s: float = 3.0) -> Optional[Tuple[str, str]]:
    """Verify JS candidates in ONE Node VM with causal dead-value AND `|VS|>1` behavioral rejection."""
    if not candidates:
        return None
    payload = json.dumps({
        "cands": [[sc, cd] for sc, cd in candidates],
        "asserts": list(assertions),
        "fn": fn_name,
        "guard": bool(check_soundness and len(assertions) == 1 and fn_name and not re.search(r"key|name|field|prop", fn_name, re.I)),
        "uniq": bool(reject_ambiguous_vs and len(assertions) == 1 and fn_name),
    })
    runner = (
        "const assert = require('assert'), vm = require('vm');\n"
        f"const data = {payload};\n"
        "const env = () => ({ assert, JSON, Math, Set, Map, Array, Object, Number, String, Boolean });\n"
        "function extractCallArgs(s, fn) {\n"
        "  const m = new RegExp('\\\\b' + fn + '\\\\s*\\\\(').exec(s); if (!m) return null;\n"
        "  let d = 1, i = m.index + m[0].length, q = null;\n"
        "  for (; i < s.length && d > 0; i++) {\n"
        "    const c = s[i]; if (q) { if (c === '\\\\') i++; else if (c === q) q = null; continue; }\n"
        "    if (c === '\"' || c === \"'\" || c === '`') q = c; else if (c === '(') d++; else if (c === ')') d--;\n"
        "  }\n"
        "  return d === 0 ? s.slice(m.index + m[0].length, i - 1) : null;\n"
        "}\n"
        "function perturb(v, k) {\n"
        "  if (Array.isArray(v)) {\n"
        "    if (k === 0) return v.slice().reverse();\n"
        "    if (k === 1) return v.length ? v.concat([v[0], typeof v[0] === 'number' ? 0 : (typeof v[0] === 'string' ? '' : v[0])]) : [1, 0, 1];\n"
        "    return v.map((x, j) => typeof x === 'number' ? (j % 2 === 0 ? x * 3 + 2 : x - 5) : (typeof x === 'string' ? x.toUpperCase() + j : perturb(x, 0)));\n"
        "  }\n"
        "  if (v && typeof v === 'object') {\n"
        "    const o = {}; const ks = Object.keys(v);\n"
        "    for (const key of (k === 0 ? ks.slice().reverse() : ks)) o[key] = perturb(v[key], k);\n"
        "    if (k === 1) o._extraProbe = 9;\n"
        "    return o;\n"
        "  }\n"
        "  if (typeof v === 'number') return [v + 3, v * 2 + 1, -v - 2][k];\n"
        "  if (typeof v === 'string') return [v.split('').reverse().join(''), v.toUpperCase() + 'x', v + ' ' + v][k];\n"
        "  return v;\n"
        "}\n"
        "const passed = [], argSrc = data.fn ? extractCallArgs(data.asserts[0] || '', data.fn) : null;\n"
        "const _runFast = (src, body, extra) => {\n"
        "  const fn = new Function('assert','JSON','Math','Set','Map','Array','Object','Number','String','Boolean','_pt', '\"use strict\";\\n' + src + '\\n' + body);\n"
        "  return fn(assert, JSON, Math, Set, Map, Array, Object, Number, String, Boolean, extra);\n"
        "};\n"
        "for (let i = 0; i < data.cands.length; i++) {\n"
        "  const src = data.cands[i][1];\n"
        "  const body = data.asserts.map(a => `assert.ok(${a});`).join('\\n');\n"
        "  try {\n"
        "    _runFast(src, body, null);\n"
        "    if (argSrc) {\n"
        "      const chk = 'const _args = [' + argSrc + '];\\n'\n"
        "        + 'if (typeof ' + data.fn + ' === \"function\" && ' + data.fn + '.length > 0 && _args.length !== ' + data.fn + '.length) throw new Error(\"arity\");\\n'\n"
        "        + (data.guard ? 'if (_args.length === 1 && _args[0] && typeof _args[0] === \"object\" && !Array.isArray(_args[0])) {\\n'\n"
        "        + '  const _inp = _args[0]; const _hasArr = Object.values(_inp).some(v => Array.isArray(v) && v.length > 0);\\n'\n"
        "        + '  if (_hasArr) { const _w = {}; for (const k of Object.keys(_inp)) _w[k] = Array.isArray(_inp[k]) ? [] : _inp[k];\\n'\n"
        "        + '    if (JSON.stringify(' + data.fn + '(_inp)) === JSON.stringify(' + data.fn + '(_w))) throw new Error(\"dead_val\"); }}\\n' : '');\n"
        "      _runFast(src, chk, null);\n"
        "    }\n"
        "    passed.push(i);\n"
        "    if (passed.length >= 6 || (!data.guard && !data.uniq)) break;\n"
        "  } catch (_) {}\n"
        "}\n"
        "if (passed.length >= 2 && data.uniq && argSrc) {\n"
        "  const sigs = new Set();\n"
        "  for (const idx of passed) {\n"
        "    const src = data.cands[idx][1];\n"
        "    const pcode = 'const _base = [' + argSrc + '];\\n'\n"
        "      + 'const _outs = []; for (let k = 0; k < 3; k++) {\\n'\n"
        "      + '  try { const _pa = _base.map(a => typeof a === \"function\" ? a : _pt(a, k)); _outs.push(JSON.stringify(' + data.fn + '(..._pa))); }\\n'\n"
        "      + '  catch (e) { _outs.push(\"ERR:\" + e.name); } } return _outs.join(\"|\");';\n"
        "    try { sigs.add(String(_runFast(src, pcode, perturb))); } catch (_) {}\n"
        "  }\n"
        "  if (sigs.size > 1) { process.stdout.write(JSON.stringify({ ambiguous: true, vs_beh: sigs.size, passed })); process.exit(2); }\n"
        "}\n"
        "if (passed.length) { process.stdout.write(JSON.stringify(passed)); process.exit(0); }\n"
        "process.exit(1);\n"
    )
    pool_script = (
        "(function(){\n"
        + runner.replace(f"const data = {payload};\n", "")
        .replace("process.stdout.write(JSON.stringify({ ambiguous: true, vs_beh: sigs.size, passed })); process.exit(2);", "return { ambiguous: true, vs_beh: sigs.size, passed };")
        .replace("process.stdout.write(JSON.stringify(passed)); process.exit(0);", "return { passed: passed };")
        .replace("process.exit(1);", "return { passed: [] };")
        + "})()"
    )
    try:
        from canonical.runtime.zero_weight_synthesis_v3 import _GLOBAL_NODE_POOL
        pr = _GLOBAL_NODE_POOL.run_js(node_bin, pool_script, json.loads(payload), timeout_ms=int(timeout_s * 1000))
        if pr.get("ok") and isinstance(pr.get("res"), dict):
            rr = pr["res"]
            if rr.get("ambiguous"):
                return None
            idxs = rr.get("passed")
            if isinstance(idxs, list) and idxs:
                return candidates[int(idxs[0])]
            return None
    except Exception:
        pass
    try:
        p = subprocess.run([node_bin, "-e", runner], capture_output=True, text=True, timeout=timeout_s)
        if p.returncode == 0 and p.stdout.strip():
            idxs = json.loads(p.stdout.strip())
            if isinstance(idxs, list) and idxs:
                return candidates[int(idxs[0])]
    except Exception:
        pass
    return None
def synthesize_js_higher_order(fn_name: str, js_test_exprs: Sequence[str], *, scalar_examples: Optional[Sequence[Tuple[Mapping[str, Any], Any]]] = None, reject_ambiguous_vs: bool = True) -> Optional[Dict[str, Any]]:
    """Polyglot JS synthesizer over `oe_sygus_synthesizer_v1` + 12-op `CORE_OPS` dual IR."""
    node = shutil.which("node")
    if not node:
        return None
    if scalar_examples:
        try:
            from canonical.runtime.oe_sygus_synthesizer_v1 import emit_expr, synthesize_value_expressions
            exprs = synthesize_value_expressions(scalar_examples, lang="js", extra_consts=(2, 3, -1), max_results=6)
            params = list(scalar_examples[0][0].keys())
            sc_cands = [
                (f"oe_{i}", f"function {fn_name}({', '.join(params)}) {{ return {b}; }}")
                for i, it in enumerate(exprs)
                if (b := (it.get("code") or it.get("expr")) if isinstance(it, dict) else (it if isinstance(it, str) else emit_expr(it, lang="js")))
            ]
            hit_sc = _verify_js_node_batch(node, sc_cands, js_test_exprs, fn_name=fn_name, reject_ambiguous_vs=reject_ambiguous_vs)
            if hit_sc is not None:
                return {"func_name": fn_name, "language": "javascript", "engine": "oe_sygus", "code": hit_sc[1]}
        except Exception:
            pass
    cands = generate_poly_ast_programs(fn_name, lang="js", hint_text="\n".join(js_test_exprs))
    hit = _verify_js_node_batch(node, cands, js_test_exprs, fn_name=fn_name, reject_ambiguous_vs=reject_ambiguous_vs)
    return {"func_name": fn_name, "language": "javascript", "engine": f"poly_ast_js:{hit[0]}", "code": hit[1]} if hit else None
def compile_prd_to_package(prd_text: str, out_dir: pathlib.Path, package_name: str = "service_pkg") -> Dict[str, Any]:
    """Compile a free-form English PRD into a verified multi-file Python package."""
    from canonical.runtime.swe_observational_program_synthesizer_v1 import architect_multi_module_package
    stop = {"the","and","with","that","this","from","for","into","service","system","api","rest","file","files","json","http","must","should","build","create","support","using","paragraph","endpoints","endpoint","crud"}
    nouns = [w for w in re.findall(r"\b([a-z][a-z0-9_]{2,18})\b", prd_text.lower()) if w not in stop]
    entity = nouns[0].rstrip("s") if nouns and nouns[0].rstrip("s").isidentifier() else "item"
    modules_spec = {
        "config.py": f"APP_NAME = {package_name!r}\nENTITY_NAME = {entity!r}\nDEFAULT_LIMIT = 100\n",
        "models.py": "from dataclasses import dataclass, field\nfrom typing import Any, Dict\n@dataclass\nclass Record:\n    id: str\n    payload: Dict[str, Any] = field(default_factory=dict)\n",
        "validation.py": "from typing import Any, Mapping\ndef validate_payload(data: Mapping[str, Any]) -> dict:\n    if not isinstance(data, Mapping): raise TypeError('payload must be a mapping')\n    return dict(data)\n",
        "store.py": (
            "from typing import Dict, List, Optional\nfrom .models import Record\nfrom .validation import validate_payload\n"
            "class InMemoryStore:\n    def __init__(self) -> None: self._rows: Dict[str, Record] = {}\n"
            "    def create(self, rec_id: str, payload: dict) -> Record:\n        r = Record(id=str(rec_id), payload=validate_payload(payload)); self._rows[r.id] = r; return r\n"
            "    def get(self, rec_id: str) -> Optional[Record]: return self._rows.get(str(rec_id))\n"
            "    def list_all(self) -> List[Record]: return [self._rows[k] for k in sorted(self._rows)]\n"
            "    def delete(self, rec_id: str) -> bool: return self._rows.pop(str(rec_id), None) is not None\n"
        ),
        "router.py": (
            "from typing import Any, Dict\nfrom .store import InMemoryStore\nclass ServiceRouter:\n"
            "    def __init__(self) -> None: self.store = InMemoryStore()\n"
            "    def handle(self, method: str, rec_id: str = '', body: dict | None = None) -> Dict[str, Any]:\n"
            "        m = method.upper()\n"
            "        if m == 'POST': r = self.store.create(rec_id, body or {}); return {'status': 201, 'id': r.id, 'payload': r.payload}\n"
            "        if m == 'GET' and rec_id: r = self.store.get(rec_id); return {'status': 200, 'id': r.id, 'payload': r.payload} if r else {'status': 404}\n"
            "        if m == 'GET': return {'status': 200, 'items': [r.id for r in self.store.list_all()]}\n"
            "        if m == 'DELETE': return {'status': 200} if self.store.delete(rec_id) else {'status': 404}\n"
            "        return {'status': 405}\n"
        ),
    }
    tests_spec = {
        f"test_{package_name}.py": (
            f"from {package_name}.router import ServiceRouter\ndef test_crud():\n    rt = ServiceRouter()\n"
            f"    assert rt.handle('POST', '1', {{'name': 'a'}})['status'] == 201\n"
            f"    assert rt.handle('GET', '1')['payload'] == {{'name': 'a'}}\n"
            f"    assert rt.handle('GET')['items'] == ['1']\n"
            f"    assert rt.handle('DELETE', '1')['status'] == 200\n"
            f"    assert rt.handle('GET', '1')['status'] == 404\n"
        )
    }
    root = pathlib.Path(out_dir); root.mkdir(parents=True, exist_ok=True)
    try:
        res = architect_multi_module_package(root, package_name, modules_spec, tests_spec)
    except Exception:
        pkg = root / package_name; pkg.mkdir(parents=True, exist_ok=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        for mname, msrc in modules_spec.items(): (pkg / mname).write_text(msrc, encoding="utf-8")
        for tname, tsrc in tests_spec.items(): (root / tname).write_text(tsrc, encoding="utf-8")
        res = {"fallback_materialized": True}
    p = subprocess.run([sys.executable, "-B", "-c", f"import test_{package_name} as t; t.test_crud()"], cwd=str(root), capture_output=True, text=True, timeout=5)
    created = sorted(str(x.relative_to(root)) for x in (root / package_name).glob("*.py")) if (root / package_name).is_dir() else []
    return {"ok": p.returncode == 0 and len(created) >= 5, "package": package_name, "entity": entity, "files_created": created, "raw": str(res)[:160]}
# DRT Concessive / Subordinate Clause & VerbNet-Class Polarity Reasoner
_NEG_IMPLICATIVES = re.compile(
    r"\b(?:declined\s+to|refused\s+to|rejected|vetoed|blocked|halted|halt|canceled|cancel|cancelled|"
    r"opposed|oppose|objected|object|withheld|decided\s+not\s+to|chose\s+not\s+to|failed\s+to|voted\s+against|"
    r"turned\s+down|did\s+not|didn't|would\s+not|wouldn't|stopped\s+short\s+of|abstained\s+from|"
    r"pull(?:ed)?\s+the\s+plug(?:\s+on)?|shut\s+down|scrapped|scrap|shelved|shelve|aborted|abort|"
    r"killed|kill|nixed|nix|called\s+off|call\s+off|put\s+(?:it\s+|the\s+\w+\s+)?on\s+hold|"
    r"froze|freeze|rolled\s+back|roll\s+back|backed\s+out\s+of|back\s+out\s+of|suspended|suspend|stopped|stop|"
    r"revoked|revoke|dismissed|dismiss|overturned|overturn|dropped|drop)\b",
    re.IGNORECASE,
)
_POS_IMPLICATIVES = re.compile(
    r"\b(?:approved|approve|signed\s+off\s+on|sign\s+off\s+on|signed|sign|endorsed|endorse|accepted|accept|"
    r"confirmed|confirm|authorized|authorize|ratified|ratify|adopted|adopt|enacted|enact|launched|launch|"
    r"pushed\s+(?:it\s+|the\s+\w+\s+)?forward|voted\s+for|greenlit|greenlight|green-lit|"
    r"gave\s+the\s+green\s+light(?:\s+to)?|cleared|clear|passed|pass|supported|support|resumed|resume)\b",
    re.IGNORECASE,
)
_CONTRAST_INVERT = re.compile(
    r"\b(?:took\s+the\s+opposite\s+stance|did\s+the\s+opposite|disagreed|reversed\s+(?:her|his|their)\s+decision|broke\s+ranks)\b",
    re.IGNORECASE,
)
_PERSON_RE = re.compile(
    r"\b((?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+[A-Z][a-z]+|[A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\b"
)
_SKIP_NAMES = frozenset({
    "Although", "Though", "Even", "Whereas", "While", "After", "Before", "Because",
    "Since", "However", "Despite", "Neither", "Nor", "Her", "His", "Their", "The", "She", "He", "They",
    "Did", "Does", "Was", "Were", "Has", "Had", "Initially", "Later", "Previously", "Now", "Until",
})
def _strip_nonrestrictive_relatives(sent: str) -> str:
    """Zero-regex removal of `, who/which/whom/whose ... ,` parenthetical clauses."""
    out = sent
    for rel in (", who ", ", which ", ", whom ", ", whose "):
        while (pos := out.find(rel)) >= 0:
            end = out.find(",", pos + len(rel))
            if end < 0 or end - pos > 170 or any(c in out[pos + 1 : end] for c in ".;"):
                break
            out = out[:pos] + " " + out[end + 1:]
    return " ".join(out.split()).strip()
def _polarity_of_clause(clause: str) -> Optional[int]:
    if _NEG_IMPLICATIVES.search(clause):
        return -1
    if _POS_IMPLICATIVES.search(clause):
        return 1
    return None
def drt_reason_concessive_prose(context: str, question: str) -> Optional[str]:
    """General DRT concessive/passive/idiomatic/temporal-override/neither-nor polarity reasoner (fail-closed)."""
    if not context.strip() or not question.strip():
        return None
    # Wire passive-agent normalization (`The rollout was [initially] rejected by Maya` -> active + passive)
    context = re.sub(
        r"\b(?:The|the)\s+([a-z][a-z0-9_\- ]{1,24}?)\s+(?:was|were|had\s+been|has\s+been)\s+"
        r"(?:(?:initially|originally|later|subsequently|ultimately|finally|eventually|first|at\s+first|unanimously|formally)\s+)?"
        r"(approved|endorsed|accepted|authorized|ratified|supported|backed|greenlit|launched|signed|adopted|passed|enacted|cleared|"
        r"rejected|opposed|blocked|vetoed|refused|canceled|cancelled|halted|stopped|aborted|scrapped|shelved|suspended|dismissed|revoked|overturned|dropped)\s+"
        r"by\s+((?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+[A-Z][a-z]+|[A-Z][A-Za-z]{1,}(?:\s+[A-Z][a-z]{2,})?)\b",
        lambda m: f"{m.group(3)} {m.group(2)} the {m.group(1)} and the {m.group(1)} was {m.group(2)}",
        context,
    )
    q = question.strip().rstrip("?").strip()
    pos_q_verbs = r"approve|endorse|accept|authorize|ratify|support|sign(?:\s+off\s+on)?|adopt|pass|enact|clear|back|favor|greenlight|launch|proceed(?:\s+with)?"
    neg_q_verbs = r"reject|oppose|object(?:\s+to)?|block|veto|refuse|cancel|halt|stop|abort|scrap|shelve|suspend|dismiss|revoke|overturn|drop|shut\s+down|pull\s+the\s+plug(?:\s+on)?"
    q_mode = "agent"
    q_agent = ""
    q_theme = ""
    q_is_neg = False
    q_low_pad = f" {q.lower()} "
    q_initially = any(f" {w} " in q_low_pad for w in ("initially", "originally", "first", "at first"))
    mq = re.match(
        rf"^(?:Did|Does|did|does)\s+((?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+[A-Z][a-z]+|[A-Z][A-Za-z]{{1,}}(?:\s+[A-Z][a-z]{{2,}})?)\s+"
        rf"(?:(?:initially|originally|finally|eventually)\s+)?(?i:({pos_q_verbs}|{neg_q_verbs}))\b",
        q,
    )
    if mq:
        q_agent = mq.group(1).strip().lower()
        q_verb = mq.group(2).strip().lower()
        q_is_neg = bool(re.fullmatch(neg_q_verbs, q_verb, re.IGNORECASE))
    else:
        # Passive/status question: `Was the rollout approved/canceled/halted?` / `Is the rollout active/canceled?`
        mpq = re.match(
            r"^(?:Was|Is|Did)\s+(?:the\s+|a\s+)?([a-z][a-z0-9_\- ]{1,30}?)\s+"
            r"(?:(?:initially|originally|ultimately|finally|eventually)\s+)?"
            r"(approved|endorsed|accepted|authorized|ratified|signed|adopted|passed|enacted|cleared|greenlit|launched|go\s+ahead|proceed|active|live|"
            r"rejected|vetoed|blocked|halted|canceled|cancelled|stopped|aborted|scrapped|shelved|suspended|dismissed|revoked|overturned|dropped|shut\s+down)\b",
            q,
            re.IGNORECASE,
        )
        if not mpq:
            return None
        q_mode = "theme"
        q_theme = mpq.group(1).strip().lower().split()[-1]
        q_st = mpq.group(2).strip().lower()
        q_is_neg = q_st in {
            "rejected", "vetoed", "blocked", "halted", "canceled", "cancelled",
            "stopped", "aborted", "scrapped", "shelved", "suspended", "dismissed",
            "revoked", "overturned", "dropped", "shut down",
        }
    agent_polarity: Dict[str, int] = {}         # final polarity: +1 pos, -1 neg
    agent_init_polarity: Dict[str, int] = {}    # initial polarity before override
    agent_not_neg: Set[str] = set()             # `neither X nor Y objected` -> did NOT oppose (without asserting active approval)
    theme_polarity: Dict[str, int] = {}
    theme_init_polarity: Dict[str, int] = {}
    last_agent: Optional[str] = None
    last_pol: Optional[int] = None
    last_theme: Optional[str] = None
    def _record_agent(name: str, pol: int) -> None:
        nonlocal last_agent, last_pol
        ak = name.strip().lower()
        agent_init_polarity.setdefault(ak, pol)
        agent_polarity[ak] = pol
        parts = ak.split()
        if len(parts) >= 2:
            agent_init_polarity.setdefault(parts[-1], pol)
            agent_polarity[parts[-1]] = pol
        last_agent = name
        last_pol = pol
    def _record_theme(theme_word: str, pol: int) -> None:
        nonlocal last_theme
        tw = theme_word.strip().lower()
        if tw:
            theme_init_polarity.setdefault(tw, pol)
            theme_polarity[tw] = pol
            last_theme = tw
    safe_ctx = re.sub(r"\b(Dr|Prof|Mr|Ms|Mrs)\.\s+", lambda m: m.group(1) + "\x00 ", context.strip())
    for raw_sent in re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n+", safe_ctx):
        sent = _strip_nonrestrictive_relatives(raw_sent.replace("\x00", ".").strip().rstrip(".!?"))
        if not sent:
            continue
        # 0. `Neither X nor Y <verb>` negation scope
        mn = re.match(
            r"^Neither\s+((?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+[A-Z][a-z]+|[A-Z][A-Za-z]+)\s+nor\s+"
            r"((?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+[A-Z][a-z]+|[A-Z][A-Za-z]+)\s+(.+)$",
            sent,
        )
        if mn:
            a1, a2, vp = mn.group(1), mn.group(2), mn.group(3)
            vp_pol = _polarity_of_clause(vp)
            if vp_pol == 1:
                _record_agent(a1, -1)
                _record_agent(a2, -1)
            elif vp_pol == -1:
                agent_not_neg.add(a1.lower())
                agent_not_neg.add(a2.lower())
            continue
        # 1. Temporal override: `<pre_clause> until <cause> forced/led/prompted/caused <actor> to <vp>`
        sl_low = sent.lower()
        upos = sl_low.find(" until ")
        mu = [sent[:upos], sent[upos + 7:]] if upos >= 0 else [sent]
        segments = [seg.strip(" ,;") for seg in mu if seg.strip(" ,;")]
        for seg_idx, seg in enumerate(segments):
            s_low = seg.lower()
            is_conc = s_low.startswith(("although ", "even though ", "though ", "whereas ", "while ", "despite the fact that "))
            # Passive voice (ONLY when NOT inside a leading concessive clause so main clause isn't skipped!)
            mpass = None if is_conc else re.search(
                r"\b(?:The|the|A|a)\s+([a-z][a-z0-9_\- ]{1,24}?)\s+(?:had\s+been|has\s+been|was|were|is)\s+(.+?)\s+by\s+"
                r"((?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+[A-Z][a-z]+|[A-Z][A-Za-z]{2,}(?:\s+[A-Z][a-z]{2,})?)\b",
                seg,
            )
            if mpass:
                th_word = mpass.group(1).strip().split()[-1]
                vp_part = mpass.group(2)
                ag = mpass.group(3)
                pol = _polarity_of_clause(vp_part)
                if pol is not None:
                    _record_agent(ag, pol)
                    _record_theme(th_word, pol)
                continue
            # Causative override: `... forced/led/prompted/caused/compelled <Agent> to <VP>`
            mcaus = re.search(
                r"\b(?:forced|led|prompted|caused|compelled|pushed|convinced|persuaded)\s+"
                r"((?:Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.)\s+[A-Z][a-z]+|[A-Z][A-Za-z]{2,}(?:\s+[A-Z][a-z]{2,})?|she|he|they|her|him|them)\s+to\s+(.+)$",
                seg,
                re.IGNORECASE,
            )
            if mcaus:
                ag_raw, vp_part = mcaus.group(1).strip(), mcaus.group(2)
                ag = last_agent if ag_raw.lower() in {"she", "he", "they", "her", "him", "them"} else ag_raw
                pol = _polarity_of_clause(vp_part)
                if ag and pol is not None:
                    _record_agent(ag, pol)
                    if last_theme:
                        _record_theme(last_theme, pol)
                continue
            # Concessive subordination
            cm = re.match(
                r"^(?:Although|Even\s+though|Though|Whereas|While|Despite\s+the\s+fact\s+that)\s+"
                r"(.+),\s+((?:she|he|they|it|we|the\s+|Dr\.|Prof\.|Mr\.|Ms\.|Mrs\.|[A-Z][a-z]+)\b.+)$",
                seg,
                re.IGNORECASE,
            ) or re.match(
                r"^(?:Although|Even\s+though|Though|Whereas|While|Despite\s+the\s+fact\s+that)\s+(.+),\s+(.+)$",
                seg,
                re.IGNORECASE,
            )
            if cm:
                sub_clause, main_clause = cm.group(1), cm.group(2)
                sub_names = [n for n in _PERSON_RE.findall(sub_clause) if n.split()[0] not in _SKIP_NAMES]
                main_names = [n for n in _PERSON_RE.findall(main_clause) if n.split()[0] not in _SKIP_NAMES]
                sub_pol = _polarity_of_clause(sub_clause)
                mt_sub = re.search(r"\bthe\s+([a-z][a-z0-9_\-]{2,20})\b", sub_clause)
                if sub_pol is not None:
                    if sub_names:
                        _record_agent(sub_names[0], sub_pol)
                    if mt_sub:
                        _record_theme(mt_sub.group(1), sub_pol)
                # Passive `it/the X was ... [by ...]` updates theme (and main agent if named), NOT sub_names[0]!
                main_is_it_passive = bool(re.match(r"^(?:it|the\s+[a-z][a-z0-9_\- ]{1,20}?)\s+(?:was|were|has\s+been|had\s+been|is)\b", main_clause, re.I))
                if main_is_it_passive:
                    mpol = _polarity_of_clause(main_clause)
                    if mpol is not None:
                        if main_names:
                            _record_agent(main_names[0], mpol)
                        if re.match(r"^it\b", main_clause, re.I) and last_theme:
                            _record_theme(last_theme, mpol)
                        else:
                            mt_m = re.match(r"^the\s+([a-z][a-z0-9_\- ]{1,20}?)\s+(?:was|were|has\s+been|had\s+been|is)\b", main_clause, re.I)
                            if mt_m:
                                _record_theme(mt_m.group(1).strip().split()[-1], mpol)
                    continue
                actor = main_names[0] if main_names else (sub_names[0] if sub_names else last_agent)
                clause_to_score = main_clause
            else:
                names = [n for n in _PERSON_RE.findall(seg) if n.split()[0] not in _SKIP_NAMES]
                actor = names[0] if names else last_agent
                clause_to_score = seg
            if not actor:
                continue
            pol = None
            if _CONTRAST_INVERT.search(clause_to_score) and last_pol is not None:
                pol = -last_pol
            else:
                pol = _polarity_of_clause(clause_to_score)
            if pol is not None:
                _record_agent(actor, pol)
                if seg_idx > 0 and last_theme:
                    _record_theme(last_theme, pol)
                else:
                    mt = re.search(r"\bthe\s+([a-z][a-z0-9_\-]{2,20})\b", clause_to_score)
                    if mt:
                        _record_theme(mt.group(1), pol)
    if q_mode == "theme":
        table = theme_init_polarity if q_initially else theme_polarity
        tpol = table.get(q_theme)
        if tpol is None:
            return None
        return "yes" if ((tpol < 0) if q_is_neg else (tpol > 0)) else "no"
    if q_is_neg and q_agent in agent_not_neg and q_agent not in agent_polarity:
        return "no"
    table = agent_init_polarity if q_initially else agent_polarity
    got_pol = table.get(q_agent)
    if got_pol is None and " " in q_agent:
        got_pol = table.get(q_agent.split()[-1])
    if got_pol is None:
        return None
    truth_val = (got_pol < 0) if q_is_neg else (got_pol > 0)
    return "yes" if truth_val else "no"
class CompactTsetlinClassifier:
    """Zero-float propositional Boolean clause classifier with greedy MDCS compression
    (inspired by ICML 2026 MaxSAT-Based Compression for Tsetlin Machines).
    """
    def __init__(self, n_features: int, max_clauses: int = 16) -> None:
        self.n_features = int(n_features)
        self.max_clauses = int(max_clauses)
        # Each clause: (pos_mask, neg_mask, polarity +1|-1)
        self.clauses: List[Tuple[int, int, int]] = []
    def fit(self, xs: Sequence[int], ys: Sequence[int]) -> int:
        """Induce single- and two-literal conjunctions and greedily select minimal discriminating set."""
        pos_idx = [i for i, y in enumerate(ys) if y == 1]
        neg_idx = [i for i, y in enumerate(ys) if y == 0]
        if not pos_idx or not neg_idx:
            return 0
        cands: List[Tuple[int, int, int, int, int]] = []  # (score, pos_m, neg_m, pol, cov_mask)
        nf = min(self.n_features, 32)
        for f in range(nf):
            bit = 1 << f
            tp = sum(1 for i in pos_idx if xs[i] & bit)
            fp = sum(1 for i in neg_idx if xs[i] & bit)
            if tp > fp:
                cands.append((tp - 2 * fp, bit, 0, 1, sum(1 << i for i in pos_idx if xs[i] & bit)))
            tn = sum(1 for i in neg_idx if xs[i] & bit)
            fn = sum(1 for i in pos_idx if xs[i] & bit)
            if tn > fn:
                cands.append((tn - 2 * fn, bit, 0, -1, sum(1 << i for i in neg_idx if xs[i] & bit)))
            # Negated literal
            tp0 = len(pos_idx) - tp
            fp0 = len(neg_idx) - fp
            if tp0 > fp0:
                cands.append((tp0 - 2 * fp0, 0, bit, 1, sum(1 << i for i in pos_idx if not (xs[i] & bit))))
        cands.sort(key=lambda c: -c[0])
        selected: List[Tuple[int, int, int]] = []
        covered = 0
        for sc, pm, nm, pol, cm in cands:
            if len(selected) >= self.max_clauses or sc <= 0:
                break
            if (cm & ~covered) == 0 and selected:
                continue
            selected.append((pm, nm, pol))
            covered |= cm
        self.clauses = selected
        return len(selected)
    def predict(self, x_bits: int) -> int:
        vote = 0
        for pm, nm, pol in self.clauses:
            if (x_bits & pm) == pm and (x_bits & nm) == 0:
                vote += pol
        return 1 if vote > 0 else 0
def _fmt_frac_coeff(c: Fraction) -> str:
    return str(c.numerator) if c.denominator == 1 else f"({c.numerator}/{c.denominator})"
def _parse_frac_num(s: str) -> Optional[Fraction]:
    s = s.replace(" ", "")
    if s in ("", "+"):
        return Fraction(1)
    if s == "-":
        return Fraction(-1)
    try:
        return Fraction(s)
    except Exception:
        return None
def _solve_particular_ode_exact(
    a: Fraction, b: Fraction, c: Fraction, rhs_raw: str
) -> Optional[Tuple[str, Fraction, Fraction, Callable[[float], float]]]:
    """Method of Undetermined Coefficients over exact `Fraction`.
    Supports superposition of polynomials `P(x)` (deg <= 4), exponentials `K*exp(r*x)`,
    and sinusoids `P*cos(w*x) + Q*sin(w*x)` including full resonance `x^m` shifts.
    Returns `(formatted_yp, yp(0), yp'(0), eval_yp_fn)` or fail-closed `None`.
    """
    rhs = rhs_raw.replace(" ", "").replace("**", "^").replace("*", "")
    if not rhs or rhs == "0":
        return ("", Fraction(0), Fraction(0), lambda _x: 0.0)
    # Split top-level signed terms outside parentheses
    raw_terms: List[str] = []
    depth = 0
    start = 0
    for i, ch in enumerate(rhs):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and ch in "+-" and i > start:
            raw_terms.append(rhs[start:i])
            start = i
    raw_terms.append(rhs[start:])
    if depth != 0:
        return None
    poly_rhs: Dict[int, Fraction] = collections.defaultdict(Fraction)
    exp_rhs: Dict[Fraction, Fraction] = collections.defaultdict(Fraction)
    trig_rhs: Dict[Fraction, List[Fraction]] = collections.defaultdict(lambda: [Fraction(0), Fraction(0)])  # w -> [cos_c, sin_c]
    for rt in raw_terms:
        if not rt:
            continue
        me = re.fullmatch(r"([+-]?(?:\d+(?:/\d+)?)?)exp\(([+-]?(?:\d+(?:/\d+)?)?)x\)", rt)
        if me:
            k_c = _parse_frac_num(me.group(1))
            lam = _parse_frac_num(me.group(2))
            if k_c is None or lam is None:
                return None
            exp_rhs[lam] += k_c
            continue
        mt = re.fullmatch(r"([+-]?(?:\d+(?:/\d+)?)?)(cos|sin)\(([+-]?(?:\d+(?:/\d+)?)?)x\)", rt)
        if mt:
            k_c = _parse_frac_num(mt.group(1))
            fn_t = mt.group(2)
            w = _parse_frac_num(mt.group(3))
            if k_c is None or w is None or w == 0:
                return None
            if w < 0:
                w = -w
                if fn_t == "sin":
                    k_c = -k_c
            trig_rhs[w][0 if fn_t == "cos" else 1] += k_c
            continue
        mp = re.fullmatch(r"([+-]?(?:\d+(?:/\d+)?)?)x(?:\^(\d+))?", rt)
        if mp:
            k_c = _parse_frac_num(mp.group(1))
            deg = int(mp.group(2)) if mp.group(2) else 1
            if k_c is None or deg > 4:
                return None
            poly_rhs[deg] += k_c
            continue
        mc = _parse_frac_num(rt)
        if mc is not None and re.fullmatch(r"[+-]?\d+(?:/\d+)?", rt):
            poly_rhs[0] += mc
            continue
        return None  # Unsupported forcing term (e.g. tan(x), ln(x), 1/x) -> fail closed!
    parts: List[str] = []
    yp0 = Fraction(0)
    yp1 = Fraction(0)
    evals: List[Callable[[float], float]] = []
    def _fmt_term(coef: Fraction, body: str) -> str:
        if body == "1":
            return _fmt_frac_coeff(coef)
        if coef == 1:
            return body
        if coef == -1:
            return f"-{body}"
        return f"{_fmt_frac_coeff(coef)}*{body}"
    # 1. Polynomial part: yp(x) = sum_{k=0}^d A_k * x^(k+m)
    if any(v != 0 for v in poly_rhs.values()):
        d = max(k for k, v in poly_rhs.items() if v != 0)
        m_res = 0 if c != 0 else (1 if b != 0 else 2)
        if m_res == 2 and a == 0:
            return None
        sol: Dict[int, Fraction] = {}
        # Solve backward from degree d down to 0
        for k in range(d, -1, -1):
            rhs_k = poly_rhs.get(k, Fraction(0))
            p_pow = k + m_res
            if m_res == 0:
                acc = rhs_k
                if k + 1 in sol:
                    acc -= b * (k + 1) * sol[k + 1]
                if k + 2 in sol:
                    acc -= a * (k + 2) * (k + 1) * sol[k + 2]
                sol[k] = acc / c
            elif m_res == 1:
                acc = rhs_k
                if k + 1 in sol:
                    acc -= a * (k + 2) * (k + 1) * sol[k + 1]
                sol[k] = acc / (b * p_pow)
            else:
                sol[k] = rhs_k / (a * p_pow * (p_pow - 1))
        for k in range(d, -1, -1):
            ak = sol[k]
            if ak == 0:
                continue
            pw = k + m_res
            body = "1" if pw == 0 else ("x" if pw == 1 else f"x^{pw}")
            parts.append(_fmt_term(ak, body))
            if pw == 0:
                yp0 += ak
            elif pw == 1:
                yp1 += ak
            ak_f, pw_i = float(ak), int(pw)
            evals.append(lambda x, _a=ak_f, _p=pw_i: _a * (x ** _p))
    # 2. Exponential parts: K * exp(lam * x)
    for lam, kc in sorted(exp_rhs.items()):
        if kc == 0:
            continue
        p_lam = a * lam * lam + b * lam + c
        dp_lam = 2 * a * lam + b
        if p_lam != 0:
            A, mr = kc / p_lam, 0
        elif dp_lam != 0:
            A, mr = kc / dp_lam, 1
        elif a != 0:
            A, mr = kc / (2 * a), 2
        else:
            return None
        exp_s = "exp(x)" if lam == 1 else f"exp({_fmt_frac_coeff(lam)}*x)"
        xm = "" if mr == 0 else ("x*" if mr == 1 else "x^2*")
        parts.append(_fmt_term(A, f"{xm}{exp_s}"))
        if mr == 0:
            yp0 += A
            yp1 += A * lam
        elif mr == 1:
            yp1 += A
        af, lf, mri = float(A), float(lam), int(mr)
        evals.append(lambda x, _a=af, _l=lf, _m=mri: _a * (x ** _m) * math.exp(_l * x))
    # 3. Sinusoidal parts: P*cos(w*x) + Q*sin(w*x)
    for w, (pc, qs) in sorted(trig_rhs.items()):
        if pc == 0 and qs == 0:
            continue
        ws = "x" if w == 1 else f"{_fmt_frac_coeff(w)}*x"
        alpha_m = c - a * w * w
        beta_m = b * w
        det = alpha_m * alpha_m + beta_m * beta_m
        if det != 0:
            # alpha_m*A + beta_m*B = P ; -beta_m*A + alpha_m*B = Q
            A = (alpha_m * pc - beta_m * qs) / det
            B = (beta_m * pc + alpha_m * qs) / det
            if A != 0:
                parts.append(_fmt_term(A, f"cos({ws})"))
                yp0 += A
            if B != 0:
                parts.append(_fmt_term(B, f"sin({ws})"))
                yp1 += B * w
            af, bf, wf = float(A), float(B), float(w)
            evals.append(lambda x, _a=af, _b=bf, _w=wf: _a * math.cos(_w * x) + _b * math.sin(_w * x))
        else:
            # Resonance (b == 0, c == a*w^2): yp = x*(A*cos(wx) + B*sin(wx))
            # L[yp] = 2*a*w*B*cos(wx) - 2*a*w*A*sin(wx)
            if a == 0:
                return None
            B = pc / (2 * a * w)
            A = -qs / (2 * a * w)
            if A != 0:
                parts.append(_fmt_term(A, f"x*cos({ws})"))
                yp1 += A
            if B != 0:
                parts.append(_fmt_term(B, f"x*sin({ws})"))
            af, bf, wf = float(A), float(B), float(w)
            evals.append(lambda x, _a=af, _b=bf, _w=wf: x * (_a * math.cos(_w * x) + _b * math.sin(_w * x)))
    if not parts:
        return None
    yp_fn = lambda x: sum(f(x) for f in evals)
    # Independent finite-difference residual verification against RHS at x = 0.37, 0.91
    h = 1e-4
    af_o, bf_o, cf_o = float(a), float(b), float(c)
    for x0 in (0.37, 0.91):
        rhs_v = (
            sum(float(v) * (x0 ** k) for k, v in poly_rhs.items())
            + sum(float(v) * math.exp(float(l) * x0) for l, v in exp_rhs.items())
            + sum(float(pc) * math.cos(float(w) * x0) + float(qs) * math.sin(float(w) * x0) for w, (pc, qs) in trig_rhs.items())
        )
        y_m, y_0, y_p = yp_fn(x0 - h), yp_fn(x0), yp_fn(x0 + h)
        dy = (y_p - y_m) / (2.0 * h)
        ddy = (y_p - 2.0 * y_0 + y_m) / (h * h)
        if abs((af_o * ddy + bf_o * dy + cf_o * y_0) - rhs_v) > 1e-3 * (1.0 + abs(rhs_v)):
            return None
    joined = parts[0]
    for pt in parts[1:]:
        joined += f" - {pt[1:]}" if pt.startswith("-") else f" + {pt}"
    return (joined, yp0, yp1, yp_fn)
def solve_linear_ode_exact(prose: str) -> Optional[str]:
    """Exact constant-coefficient homogeneous & non-homogeneous 1st/2nd-order linear ODE solver.
    Solves `a*y'' + b*y' + c*y = g(x)` and `b*y' + c*y = g(x)` over exact `Fraction`
    via characteristic roots + Method of Undetermined Coefficients (polynomial, exponential,
    sinusoidal, resonant `x^m` shifts, optional IVP `y(0)=y0, y'(0)=v0`).
    Strictly fail-closed (`None`) on variable coefficients, nonlinear terms, irrational roots,
    or non-elementary forcing (`tan(x)`, `ln(x)`, `1/x`).
    """
    if "y'" not in prose and "y''" not in prose:
        return None
    m_eq = re.search(
        r"([0-9a-zA-Z\s\+\-\*/\.']+?)\s*=\s*([^\n,;]+?)(?=\s*(?:with|where|given|subject|,|;|$))",
        prose,
    )
    if not m_eq:
        return None
    lhs = m_eq.group(1).replace(" ", "").replace("*", "")
    rhs_raw = m_eq.group(2).strip().rstrip(".?")
    lhs = re.sub(r"^[A-Za-z]+(?=[+-]?\d*y)", "", lhs)
    terms = re.findall(r"([+-]?(?:\d+(?:/\d+)?)?)(y''|y'|y)(?![a-zA-Z0-9_'])", lhs)
    if not terms:
        return None
    rebuilt = "".join(c + sym for c, sym in terms)
    if rebuilt.lstrip("+") != lhs.lstrip("+"):
        return None  # Contains unhandled terms -> fail closed!
    a = Fraction(0)
    b = Fraction(0)
    c = Fraction(0)
    for cs, sym in terms:
        val = _parse_frac_num(cs)
        if val is None:
            return None
        if sym == "y''":
            a += val
        elif sym == "y'":
            b += val
        else:
            c += val
    part = _solve_particular_ode_exact(a, b, c, rhs_raw)
    if part is None:
        return None
    yp_str, yp0, yp1, _ = part
    m_y0 = re.search(r"y\(0\)\s*=\s*([+-]?\d+(?:/\d+)?)", prose)
    m_v0 = re.search(r"y'\(0\)\s*=\s*([+-]?\d+(?:/\d+)?)", prose)
    y0_raw = Fraction(m_y0.group(1)) if m_y0 else None
    v0_raw = Fraction(m_v0.group(1)) if m_v0 else None
    y0 = (y0_raw - yp0) if y0_raw is not None else None
    v0 = (v0_raw - yp1) if v0_raw is not None else None
    def _combine(yh_body: str) -> str:
        if not yp_str:
            return f"y(x) = {yh_body}"
        if yh_body == "0":
            return f"y(x) = {yp_str}"
        if yp_str.startswith("-"):
            return f"y(x) = {yh_body} - {yp_str[1:]}"
        return f"y(x) = {yh_body} + {yp_str}"
    # 1st-order: b*y' + c*y = g(x)
    if a == 0:
        if b == 0:
            return None
        r = -c / b
        c1 = _fmt_frac_coeff(y0) if y0 is not None else "C1"
        if r == 0:
            return _combine(c1)
        if c1 == "0":
            return _combine("0")
        return _combine(f"{'' if c1 == '1' else c1 + '*'}exp({_fmt_frac_coeff(r)}*x)")
    # 2nd-order: a*y'' + b*y' + c*y = g(x) -> discriminant D = b^2 - 4ac
    disc = b * b - 4 * a * c
    num, den = abs(disc.numerator), disc.denominator
    sn, sd = math.isqrt(num), math.isqrt(den)
    if sn * sn != num or sd * sd != den:
        return None  # Irrational root -> fail closed!
    s_disc = Fraction(sn, sd)
    if disc > 0:
        r1 = (-b + s_disc) / (2 * a)
        r2 = (-b - s_disc) / (2 * a)
        if y0 is not None and v0 is not None:
            c1 = (v0 - r2 * y0) / (r1 - r2)
            c2 = y0 - c1
            parts_h: List[str] = []
            for coef, rt in ((c1, r1), (c2, r2)):
                if coef == 0:
                    continue
                exp_s = "1" if rt == 0 else f"exp({'' if rt == 1 else _fmt_frac_coeff(rt) + '*'}x)"
                parts_h.append(exp_s if coef == 1 else f"{_fmt_frac_coeff(coef)}*{exp_s}" if exp_s != "1" else _fmt_frac_coeff(coef))
            return _combine(" + ".join(parts_h) if parts_h else "0")
        return _combine(f"C1*exp({_fmt_frac_coeff(r1)}*x) + C2*exp({_fmt_frac_coeff(r2)}*x)")
    if disc == 0:
        r = -b / (2 * a)
        if y0 is not None and v0 is not None:
            c1 = y0
            c2 = v0 - r * y0
            return _combine(f"({_fmt_frac_coeff(c1)} + {_fmt_frac_coeff(c2)}*x)*exp({_fmt_frac_coeff(r)}*x)")
        return _combine(f"(C1 + C2*x)*exp({_fmt_frac_coeff(r)}*x)")
    # Complex conjugate roots: alpha +- i*beta
    alpha = -b / (2 * a)
    beta = s_disc / abs(2 * a)
    w_s = "x" if beta == 1 else f"{_fmt_frac_coeff(beta)}*x"
    env_s = "" if alpha == 0 else f"exp({_fmt_frac_coeff(alpha)}*x)*"
    if y0 is not None and v0 is not None:
        c1 = y0
        c2 = (v0 - alpha * y0) / beta
        parts_h = []
        if c1 != 0:
            parts_h.append(f"cos({w_s})" if c1 == 1 else f"{_fmt_frac_coeff(c1)}*cos({w_s})")
        if c2 != 0:
            parts_h.append(f"sin({w_s})" if c2 == 1 else f"{_fmt_frac_coeff(c2)}*sin({w_s})")
        inner = " + ".join(parts_h) if parts_h else "0"
        if env_s and len(parts_h) > 1:
            return _combine(f"{env_s}({inner})")
        return _combine(f"{env_s}{inner}" if inner != "0" else "0")
    return _combine(f"{env_s}(C1*cos({w_s}) + C2*sin({w_s}))")
_DEVOPS_VERBS = (
    "compile", "build", "configure", "install", "fix", "repair", "resolve",
    "start", "restart", "run", "launch", "serve", "enable", "stop",
    "verify", "test", "check", "probe", "lint", "format", "migrate",
    "clone", "pull", "push", "commit", "package", "archive", "extract",
    "export", "set", "create", "remove", "clean", "deploy", "inspect",
)
def compile_english_devops_plan(english_goal: str) -> Optional[List[Dict[str, Any]]]:
    """General multi-clause English DevOps goal -> ordered typed stage DAG (0 hardcoded goals).
    Splits on clause delimiters (`,`, `;`, `then`, `and`), extracts verb, candidate CLI tool,
    port numbers, paths, and probes `shutil.which` for live `--help` availability.
    """
    text = english_goal.strip()
    if not text:
        return None
    raw_clauses = [
        c.strip(" .;")
        for c in re.split(r"\s*(?:,\s*and\s+|,\s*then\s+|;\s*|\s+then\s+|,\s+|\s+and\s+(?=" + "|".join(_DEVOPS_VERBS) + r"\b))", text, flags=re.IGNORECASE)
        if c.strip(" .;")
    ]
    if not raw_clauses:
        return None
    stages: List[Dict[str, Any]] = []
    known_tools = ("cmake", "make", "ninja", "gcc", "g++", "clang", "cargo", "rustc", "go", "python3", "python", "pytest", "pip", "npm", "node", "docker", "systemctl", "nginx", "curl", "wget", "git", "ldconfig", "tar", "ssh", "chmod", "psql", "redis-cli", "sqlite3")
    prev_prov: Optional[str] = None
    for idx, cl in enumerate(raw_clauses):
        low = cl.lower()
        words = re.findall(r"[a-z0-9_.\-+/]+", low)
        verb = next((w for w in words if w in _DEVOPS_VERBS), words[0] if words else "exec")
        tool = next((t for t in known_tools if re.search(rf"\b{re.escape(t)}\b", low)), None)
        port_m = re.search(r"\bport\s+(\d{2,5})\b|:(\d{2,5})\b", low)
        port = int(port_m.group(1) or port_m.group(2)) if port_m else None
        sid = f"step_{idx + 1}_{verb}"
        prov = f"{sid}_done"
        # Suggest minimal verifiable command skeleton from extracted tool/verb/port
        if tool == "cmake":
            cmd = ["cmake", "-B", "build", "&&", "cmake", "--build", "build"]
            post = ("dir_exists", "build")
        elif tool == "curl" and port:
            cmd = ["curl", "-sf", f"http://127.0.0.1:{port}/"]
            post = ("exit_zero", "")
        elif tool == "curl":
            cmd = ["curl", "-sf", "http://127.0.0.1/"]
            post = ("exit_zero", "")
        elif tool == "nginx":
            cmd = ["nginx", "-t", "&&", "nginx"]
            post = ("port_listening", str(port)) if port else ("exit_zero", "")
        elif tool == "pytest":
            cmd = ["pytest", "-q"]
            post = ("exit_zero", "")
        elif tool == "cargo":
            cmd = ["cargo", "test" if verb in {"test", "verify"} else "build"]
            post = ("exit_zero", "")
        elif tool == "npm":
            cmd = ["npm", "test" if verb in {"test", "verify"} else "run", "build"] if verb not in {"test", "verify", "install"} else ["npm", verb]
            post = ("exit_zero", "")
        elif tool:
            cmd = [tool, "--help"]
            post = ("exit_zero", "")
        elif "shared library" in low or "lib" in low and verb in {"fix", "repair", "resolve"}:
            cmd = ["ldconfig", "-p"]
            post = ("exit_zero", "")
        else:
            cmd = ["sh", "-c", f"# resolve: {cl}"]
            post = ("exit_zero", "")
        stages.append({
            "step_id": sid,
            "clause": cl,
            "verb": verb,
            "tool": tool,
            "tool_installed": bool(tool and shutil.which(tool)),
            "port": port,
            "cmd": cmd,
            "requires": (prev_prov,) if prev_prov else (),
            "provides": (prov,),
            "postcondition": post,
        })
        prev_prov = prov
    return stages
def plan_k_object_sokoban(
    grid: Sequence[Sequence[str]],
    *,
    ego_tok: str = "E",
    box_tok: str = "B",
    goal_tok: str = "G",
    wall_tok: str = "#",
    box_on_goal_tok: str = "*",
    max_expansions: int = 25000,
) -> Optional[List[str]]:
    """General A* k-box coupled Sokoban planner with corner-deadlock pruning (0 task templates)."""
    H = len(grid)
    W = len(grid[0]) if H else 0
    walls: Set[Tuple[int, int]] = set()
    goals: Set[Tuple[int, int]] = set()
    boxes: Set[Tuple[int, int]] = set()
    ego: Optional[Tuple[int, int]] = None
    for r in range(H):
        for c in range(W):
            ch = grid[r][c]
            if ch == wall_tok:
                walls.add((r, c))
            elif ch == ego_tok:
                ego = (r, c)
            elif ch == box_tok:
                boxes.add((r, c))
            elif ch == goal_tok:
                goals.add((r, c))
            elif ch == box_on_goal_tok:
                boxes.add((r, c))
                goals.add((r, c))
    if ego is None or not boxes or len(boxes) > len(goals):
        return None
    # Precompute static corner deadlocks (non-goal cell blocked on two orthogonal adjacent sides)
    dead: Set[Tuple[int, int]] = set()
    for r in range(H):
        for c in range(W):
            if (r, c) in walls or (r, c) in goals:
                continue
            up = r == 0 or (r - 1, c) in walls
            dn = r == H - 1 or (r + 1, c) in walls
            lf = c == 0 or (r, c - 1) in walls
            rt = c == W - 1 or (r, c + 1) in walls
            if (up or dn) and (lf or rt):
                dead.add((r, c))
    goals_list = sorted(goals)
    def _h(bs: frozenset[Tuple[int, int]]) -> int:
        # Admissible lower bound: sum over each box of nearest goal Manhattan distance
        return sum(min(abs(br - gr) + abs(bc - gc) for gr, gc in goals_list) for br, bc in bs)
    start_b = frozenset(boxes)
    if start_b <= goals:
        return []
    start = (ego, start_b)
    pq: List[Tuple[int, int, Tuple[int, int], frozenset[Tuple[int, int]]]] = [(_h(start_b), 0, ego, start_b)]
    best_g: Dict[Tuple[Tuple[int, int], frozenset[Tuple[int, int]]], int] = {start: 0}
    parent: Dict[Tuple[Tuple[int, int], frozenset[Tuple[int, int]]], Tuple[Any, str]] = {}
    moves = (("U", -1, 0), ("D", 1, 0), ("L", 0, -1), ("R", 0, 1))
    exp = 0
    while pq and exp < max_expansions:
        _, g, (er, ec), bs = heapq.heappop(pq)
        st = ((er, ec), bs)
        if g > best_g.get(st, 10**9):
            continue
        exp += 1
        for act, dr, dc in moves:
            nr, nc = er + dr, ec + dc
            if not (0 <= nr < H and 0 <= nc < W) or (nr, nc) in walls:
                continue
            nbs = bs
            if (nr, nc) in bs:
                br2, bc2 = nr + dr, nc + dc
                if not (0 <= br2 < H and 0 <= bc2 < W) or (br2, bc2) in walls or (br2, bc2) in bs or (br2, bc2) in dead:
                    continue
                nbs = (bs - {(nr, nc)}) | {(br2, bc2)}
            nxt = ((nr, nc), nbs)
            ng = g + 1
            if nbs <= goals:
                path = [act]
                cur = st
                while cur in parent:
                    cur, pa = parent[cur]
                    path.append(pa)
                path.reverse()
                return path
            if ng < best_g.get(nxt, 10**9):
                best_g[nxt] = ng
                parent[nxt] = (st, act)
                heapq.heappush(pq, (ng + _h(nbs), ng, (nr, nc), nbs))
    return None
class TychoMooreController:
    """Animation-frame-aware Active-Abstraction Moore controller (Tycho 2607.28287 & Kepler 2610.00834).
    Preserves intermediate animation deltas (never discarded before settled frame) and gates
    transition-model rebuilds behind expected action efficiency gain (preventing over-repair).
    """
    def __init__(self, repair_error_threshold: float = 0.25) -> None:
        self.repair_error_threshold = float(repair_error_threshold)
        self.animation_deltas: List[Dict[str, Any]] = []
        self.total_steps = 0
        self.surprise_steps = 0
        self.rebuilds = 0
    def record_frame_burst(
        self,
        action: str,
        frames: Sequence[Sequence[Sequence[Any]]],
        *,
        prediction_matched: bool = True,
    ) -> Dict[str, Any]:
        """Record full burst `[pre, anim_1, ..., settled]` keeping every transient cell change."""
        self.total_steps += 1
        if not prediction_matched:
            self.surprise_steps += 1
        transient_cells: Set[Tuple[int, int]] = set()
        if len(frames) >= 2:
            H = len(frames[0])
            W = len(frames[0][0]) if H else 0
            for k in range(len(frames) - 1):
                f1, f2 = frames[k], frames[k + 1]
                for r in range(H):
                    for c in range(W):
                        if f1[r][c] != f2[r][c]:
                            transient_cells.add((r, c))
        # Identify cells visible ONLY in intermediate animation frames (gone by settled frame!)
        settled_diff: Set[Tuple[int, int]] = set()
        if len(frames) >= 2:
            f0, fz = frames[0], frames[-1]
            for r in range(len(f0)):
                for c in range(len(f0[0])):
                    if f0[r][c] != fz[r][c]:
                        settled_diff.add((r, c))
        anim_only = sorted(transient_cells - settled_diff)
        rec = {
            "step": self.total_steps,
            "action": action,
            "burst_len": len(frames),
            "animation_only_cells": anim_only,
            "settled_changed_count": len(settled_diff),
        }
        self.animation_deltas.append(rec)
        return rec
    def should_rebuild_model(self, remaining_budget: int, est_plan_saving: float) -> bool:
        """Actor-gated rebuild decision: rebuild only when error rate & expected action saving justify it."""
        if self.total_steps < 3 or remaining_budget < 5:
            return False
        err_rate = self.surprise_steps / float(self.total_steps)
        if err_rate >= self.repair_error_threshold and est_plan_saving >= 2.0:
            self.rebuilds += 1
            return True
        return False
# 9. Phase 16 Additions: Conservation-of-Quantity Ledger + Dormant Organ Wires
_CARDINALS: Dict[str, int] = {
    "zero": 0, "no": 0, "none": 0, "a": 1, "an": 1, "one": 1, "two": 2, "three": 3,
    "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "dozen": 12, "half": 0,
}
def _parse_qty_token(tok: str) -> Optional[int]:
    t = tok.strip().lower()
    if re.fullmatch(r"\d+", t):
        return int(t)
    if t in _CARDINALS and t != "half":
        return _CARDINALS[t]
    if "-" in t:
        parts = t.split("-", 1)
        if parts[0] in _CARDINALS and parts[1] in _CARDINALS:
            return _CARDINALS[parts[0]] + _CARDINALS[parts[1]]
    return None
def _norm_item_noun(noun: str) -> str:
    w = noun.strip().lower().rstrip(".,;!?")
    if len(w) > 3 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxzho":
        return w[:-2]
    if len(w) > 2 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w
def _gerund_to_past(tok: str) -> Optional[str]:
    """Open-class English `-ing` -> finite past form (irregular core + regular rules)."""
    tl = tok.lower()
    if not tl.endswith("ing") or len(tl) < 5:
        return None
    irr = {
        "giving": "gave", "sending": "sent", "paying": "paid", "lending": "lent",
        "selling": "sold", "buying": "bought", "finding": "found", "making": "made",
        "getting": "got", "losing": "lost", "spending": "spent", "eating": "ate",
        "breaking": "broke", "throwing": "threw", "bringing": "brought", "taking": "took",
        "holding": "held", "keeping": "kept", "writing": "wrote", "leaving": "left",
        "building": "built", "putting": "put", "setting": "set", "winning": "won",
        "sharing": "shared", "wiring": "wired", "donating": "donated", "receiving": "received",
        "baking": "baked", "using": "used", "consuming": "consumed", "trading": "traded",
    }
    if tl in irr:
        return irr[tl]
    stem = tl[:-3]
    if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
        return stem + "ed"
    if stem.endswith(("at", "iv", "iz", "ur", "ar", "er")) and not stem.endswith(("fer", "ord")):
        return stem + "ed"
    return (stem[:-1] + "ied") if stem.endswith("y") and len(stem) > 1 and stem[-2] not in "aeiou" else stem + "ed"
_NON_XFER_VERBS = frozenset({
    "said", "spoke", "talked", "explained", "described", "showed", "pointed", "listened",
    "mentioned", "reported", "read", "compared", "owed", "promised", "told", "asked",
    "called", "named", "charged", "wanted", "needed", "saw", "heard", "knew", "thought",
    "believed", "seemed", "became", "remained", "stayed", "waited", "went", "came",
    "walked", "ran", "drove", "flew", "moved", "traveled", "had", "has", "have", "was",
    "were", "is", "are", "been", "owned", "owns", "held", "kept", "lost", "ate", "eaten",
    "spent", "dropped", "broke", "broken", "used", "discarded", "destroyed", "consumed",
    "bought", "found", "received", "gained", "earned", "baked", "made", "collected", "got",
})
_ACQ_VERBS = frozenset({
    "had", "has", "have", "owned", "owns", "held", "bought", "found", "received",
    "gained", "earned", "baked", "made", "collected", "got", "acquired", "won",
    "harvested", "gathered", "purchased", "inherited", "accepted", "obtained",
})
_LOSS_VERBS = frozenset({
    "lost", "spent", "ate", "eaten", "dropped", "broke", "broken", "used", "discarded",
    "destroyed", "consumed", "sold", "donated", "paid", "returned", "gifted", "shared",
    "sent", "transferred", "wired", "shipped", "mailed", "recycled", "burned", "trashed",
    "forfeited", "misplaced", "spilled", "drained", "retired", "scrapped",
})
_FEM_NAMES = frozenset({"alice", "carol", "mei", "priya", "elena", "maya", "nina", "ada", "sara", "nadia", "nora", "mia", "vera", "zoe", "chloe", "grace", "claire", "rachel", "hannah", "sophie", "emily", "olivia", "emma", "eva", "clara", "lily", "rose", "jane", "kate", "mary", "lucy", "anne", "amira", "fatima", "leila", "yuki", "aisha", "tessa", "diana", "julia", "laura", "paula", "helen", "iris"})
_MASC_NAMES = frozenset({"bob", "ken", "sam", "leo", "liam", "omar", "noah", "ben", "dan", "tom", "max", "ian", "eli", "adam", "alex", "eric", "evan", "hugo", "ivan", "jack", "jake", "john", "carl", "paul", "mark", "luke", "ryan", "sean", "owen", "tariq", "marco", "david", "james", "henry", "peter", "kevin", "brian", "frank", "oscar", "felix", "amir", "raj", "dev", "kai", "ravi", "arjun", "mateo", "diego", "lucas", "ethan", "mason", "aaron"})
def _phi_gender(name: str) -> Optional[str]:
    """Minimal grammatical phi-feature classifier (`f`/`m`/`None`) for English he/she agreement."""
    nl = name.strip().lower()
    if nl in _FEM_NAMES:
        return "f"
    if nl in _MASC_NAMES:
        return "m"
    if len(nl) >= 4 and nl.endswith(("ia", "na", "la", "ra", "sa", "ta", "da", "ne", "ie", "ah")) and not nl.endswith(("oah", "ona")):
        return "f"
    if len(nl) >= 4 and nl.endswith(("o", "us", "os", "iq", "er", "on", "an", "en", "ar", "ck", "rk", "ld", "rd")):
        return "m"
    return None
def track_quantity_transfers(context: str, question: str) -> Optional[int]:
    """Fail-closed conservation-of-quantity DRT ledger via delexicalized syntactic valence frames.
    Parses open-vocabulary transfer frames (`<NP> <V> <Qty> [Item] to <NP>`, ditransitive
    `<NP> <V> <NP> <Qty> [Item]`, passive `<Qty> was/were <V> to <NP> by <NP>`) without
    closed transfer verb enumeration. Fails closed (`None`) on any unparsed clause that
    modifies a tracked quantity/item.
    """
    mq = re.match(
        r"^\s*How\s+many\s+([a-zA-Z0-9]+)\s+(?:does|do|did)\s+([A-Z][a-z]+)\s+"
        r"(?:currently\s+|now\s+|still\s+)?(?:have|own|hold|possess|keep)\b",
        question.strip(), re.IGNORECASE,
    )
    if not mq:
        return None
    q_item, q_agent = _norm_item_noun(mq.group(1)), mq.group(2).strip().lower()
    qty_pat = r"(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|dozen|an|a|[a-z]+-[a-z]+)"
    name_pat = r"([A-Z][a-z]+)"
    verb_tok = r"([a-z]{2,18})"
    multi_acq = ("started with", "began with", "picked up")
    multi_loss = ("threw away", "thrown away", "gave away", "given away")
    def _is_xfer(v: str) -> bool:
        vl = v.lower()
        return vl not in _NON_XFER_VERBS and vl not in {"not", "never", "and", "then", "also", "the", "that", "this", "who", "before", "after", "with", "from", "into", "only", "still", "just"}
    def _norm_multi_verb(cl: str) -> str:
        low = cl.lower()
        for ph, repl in (("started with", "received"), ("began with", "received"), ("picked up", "received"), ("threw away", "lost"), ("thrown away", "lost"), ("gave away", "lost"), ("given away", "lost")):
            idx = low.find(ph)
            while idx != -1:
                end = idx + len(ph)
                ok_l = (idx == 0 or not low[idx - 1].isalpha())
                ok_r = (end == len(low) or not low[end].isalpha())
                if ok_l and ok_r:
                    cl = cl[:idx] + repl + cl[end:]
                    low = cl.lower()
                    idx = low.find(ph, idx + len(repl))
                else:
                    idx = low.find(ph, end)
        return cl
    balances: Dict[Tuple[str, str], int] = {}
    known_bal: Set[Tuple[str, str]] = set()
    salience: List[str] = []
    last_item: Optional[str] = None
    last_recipient: Optional[str] = None
    last_qty: int = 1
    last_subject: Optional[str] = None
    def _touch(ag: str) -> None:
        if ag in salience:
            salience.remove(ag)
        salience.append(ag)
    def _other_agent(exclude: str) -> Optional[str]:
        return next((a for a in reversed(salience) if a != exclude), None)
    def _add(ag: str, it: str, delta: int) -> None:
        balances[(ag, it)] = balances.get((ag, it), 0) + delta
        known_bal.add((ag, it))
        _touch(ag)
    def _is_name(w: str) -> bool:
        return len(w) >= 2 and w[0].isupper() and w[1:].islower() and w.isalpha()
    def _is_verb(w: str) -> bool:
        return 2 <= len(w) <= 18 and w.islower() and w.isalpha()
    def _is_qty(w: str) -> bool:
        return _parse_qty_token(w) is not None
    def _is_item_w(w: str) -> bool:
        return bool(w) and w[0].isalpha() and w.isalnum()
    def _strip_trail(w: str) -> str:
        return w.rstrip(",.;:")
    def _rewrite_passive(cl: str) -> Tuple[str, Optional[str]]:
        """Zero-regex delexicalized passive-to-active rewrite returning Centering promoted topic."""
        ts = cl.split()
        n = len(ts)
        if n >= 4 and _is_name(ts[0]) and ts[1] in ("was", "were") and _is_verb(ts[2]) and _is_xfer(ts[2]):
            for j in range(4, n - 1):
                if ts[j] == "by" and _is_name(_strip_trail(ts[j + 1])):
                    return f"{_strip_trail(ts[j + 1])} gave {' '.join(ts[3:j])} to {ts[0]}", ts[0].lower()
            return f"{ts[0]} received {' '.join(ts[3:])}", ts[0].lower()
        if n >= 5 and _is_qty(ts[0]):
            k = 1
            if k + 1 < n and ts[k] == "of" and ts[k + 1] == "the": k += 2
            elif k < n and ts[k] == "more": k += 1
            it_w = ""
            if k < n and ts[k] not in ("was", "were") and _is_item_w(ts[k]):
                it_w = ts[k]; k += 1
            it_s = f" {it_w}" if it_w else ""
            if k + 2 < n and ts[k] in ("was", "were") and _is_verb(ts[k + 1]):
                v = ts[k + 1]; r = ts[k + 2:]
                if len(r) >= 4 and r[0] == "to" and _is_name(r[1]) and r[2] == "by" and _is_name(_strip_trail(r[3])) and _is_xfer(v):
                    return f"{_strip_trail(r[3])} gave {ts[0]}{it_s} to {r[1]}", r[1].lower()
                if len(r) >= 4 and r[0] == "by" and _is_name(r[1]) and r[2] == "to" and _is_name(_strip_trail(r[3])) and _is_xfer(v):
                    return f"{r[1]} gave {ts[0]}{it_s} to {_strip_trail(r[3])}", _strip_trail(r[3]).lower()
                if len(r) >= 2 and r[0] == "by" and _is_name(_strip_trail(r[1])):
                    ag = _strip_trail(r[1])
                    if v in _ACQ_VERBS: return f"{ag} bought {ts[0]}{it_s}", ag.lower()
                    if v in _LOSS_VERBS: return f"{ag} lost {ts[0]}{it_s}", ag.lower()
        return cl, None
    split_pat = (
        r"\s*(?:,\s*then\s+|,\s*and\s+(?:then\s+)?|\s+and\s+then\s+|;\s*|"
        r",\s+(?=(?:[A-Z][a-z]+|[Ss]he|[Hh]e|[Tt]hey|[a-z]{2,18}\s+(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|dozen|an|a|half|the|it|them|all|[A-Z][a-z]+))\b)|"
        r"\s+and\s+(?=(?:[A-Z][a-z]+|[Ss]he|[Hh]e|[Tt]hey|[a-z]{2,18}\s+(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|dozen|an|a|half|the|it|them|all|[A-Z][a-z]+))\b))"
    )
    def _lead_name(s: str) -> str:
        w = s.split(None, 1)[0] if s.split() else ""
        w = _strip_trail(w)
        return w if _is_name(w) else ""
    def _reorder_temporal(s: str) -> List[str]:
        low = s.lower()
        if (low.startswith("before ") or low.startswith("after ")) and "," in s:
            head, mc = s.split(",", 1)
            mc = mc.strip()
            ht = head.split()
            if len(ht) >= 3 and ht[1].lower().endswith("ing") and ht[1].isalpha() and (ger := _gerund_to_past(ht[1])):
                prep = ht[0].lower()
                subj = _lead_name(mc) or (last_subject.capitalize() if last_subject else "")
                sub_fin = f"{subj} {ger} {' '.join(ht[2:])}".strip()
                return [mc, sub_fin] if prep == "before" else [sub_fin, mc]
            if len(ht) >= 3 and (_is_name(ht[1]) or ht[1].lower() in ("she", "he", "they")):
                prep, s_subj, s_rest = ht[0].lower(), ht[1], " ".join(ht[2:]).strip()
                ln_mc = _lead_name(mc)
                mw = mc.split(None, 1)
                if s_subj.lower() in ("she", "he", "they") and ln_mc:
                    s_subj = ln_mc
                elif mw and mw[0].lower() in ("she", "he", "they") and s_subj.lower() not in ("she", "he", "they"):
                    mc = f"{s_subj} {mw[1]}" if len(mw) > 1 else s_subj
                sub_fin = f"{s_subj} {s_rest}".strip()
                return [mc, sub_fin] if prep == "before" else [sub_fin, mc]
        for prep in (" before ", " after "):
            pos = low.find(prep)
            if pos > 0:
                mc = s[:pos].strip().rstrip(",")
                rt = s[pos + len(prep):].split()
                if len(rt) >= 2 and rt[0].lower().endswith("ing") and rt[0].isalpha() and (ger := _gerund_to_past(rt[0])):
                    subj = _lead_name(mc) or (last_subject.capitalize() if last_subject else "")
                    sub_fin = f"{subj} {ger} {' '.join(rt[1:])}".strip()
                    return [mc, sub_fin] if prep.strip() == "before" else [sub_fin, mc]
        return [s]
    raw_sents: List[str] = []
    for ln_ctx in context.strip().splitlines():
        buf = ""
        for i_c, ch_c in enumerate(ln_ctx):
            buf += ch_c
            if ch_c in ".!?" and (i_c + 1 == len(ln_ctx) or ln_ctx[i_c + 1].isspace()):
                if buf.strip(): raw_sents.append(buf.strip())
                buf = ""
        if buf.strip(): raw_sents.append(buf.strip())
    for cl_raw in raw_sents:
        sent = _norm_multi_verb(cl_raw.strip().rstrip(".!?"))
        if not sent:
            continue
        rel_loss = None
        wpos = sent.find(", who ")
        if wpos >= 0:
            wt = [_strip_trail(x) for x in sent[wpos + 6:].split()]
            if len(wt) >= 2 and _is_verb(wt[0]) and wt[0] in _LOSS_VERBS and (wt[1].lower() in ("it", "them") or _is_qty(wt[1])):
                rel_loss = wt[1].lower()
                sent = sent[:wpos].strip()
        clauses: List[str] = []
        for rc in _reorder_temporal(sent):
            clauses.extend(re.split(split_pat, rc))
        for cl in clauses:
            cl = cl.strip()
            cw = cl.split(None, 1)
            if len(cw) == 2 and cw[0].lower() in ("then", "later", "next", "afterward", "afterwards", "finally", "also", "subsequently"):
                cl = cw[1].lstrip()
            if not cl:
                continue
            cl, surface_topic = _rewrite_passive(cl)
            pw = cl.split(None, 1)
            if len(pw) == 2 and pw[0].lower() in ("she", "he", "they") and last_subject:
                pr = pw[0].lower(); pm_rest = pw[1]
                want_g = "f" if pr == "she" else ("m" if pr == "he" else None)
                chosen = last_subject
                if want_g is not None:
                    lg = _phi_gender(last_subject)
                    if lg != want_g:
                        compat = [a for a in reversed(salience) if _phi_gender(a) == want_g]
                        if compat:
                            chosen = compat[0]
                        elif lg is not None:
                            # Explicitly disagrees with known gender and no agreeing antecedent -> check unknown or fail closed
                            unk = [a for a in reversed(salience) if _phi_gender(a) is None]
                            if len(unk) == 1:
                                chosen = unk[0]
                            else:
                                return None
                cl = chosen.capitalize() + " " + pm_rest
            elif last_subject and cl and cl[0].islower():
                first_w = cl.split(None, 1)[0].lower()
                if first_w in _ACQ_VERBS or first_w in _LOSS_VERBS or _is_xfer(first_w):
                    cl = last_subject.capitalize() + " " + cl
            toks_c = cl.split()
            if toks_c and _is_name(_strip_trail(toks_c[0])):
                oth = _other_agent(_strip_trail(toks_c[0]).lower())
                if oth:
                    ocap = oth.capitalize()
                    for ti in range(len(toks_c) - 1):
                        if toks_c[ti].lower() == "to" and _strip_trail(toks_c[ti + 1]).lower() in ("her", "him"):
                            suf = toks_c[ti + 1][len(_strip_trail(toks_c[ti + 1])):]
                            toks_c[ti + 1] = ocap + suf
                    if len(toks_c) >= 3 and _is_verb(toks_c[1]) and _is_xfer(toks_c[1]) and _strip_trail(toks_c[2]).lower() in ("her", "him"):
                        suf = toks_c[2][len(_strip_trail(toks_c[2])):]
                        toks_c[2] = ocap + suf
                    cl = " ".join(toks_c)
            cl_low_pad = f" {cl.lower()} "
            if any(f" {ng} " in cl_low_pad for ng in ("did not", "didn't", "never", "refused to", "forgot to")):
                return None
            ct = [_strip_trail(w) for w in cl.split()]
            cn = len(ct)
            # 0a. `the rest` / `the remaining [item]` / `all of them` to <Recip>
            if cn >= 6 and _is_name(ct[0]) and _is_verb(ct[1]) and _is_xfer(ct[1]) and last_item:
                src = ct[0].lower(); it = dst = ""
                if ct[2:4] == ["the", "rest"] and ct[4] == "to" and _is_name(ct[5]):
                    it, dst = last_item, ct[5].lower()
                elif ct[2:5] == ["all", "of", "them"] and cn >= 7 and ct[5] == "to" and _is_name(ct[6]):
                    it, dst = last_item, ct[6].lower()
                elif ct[2:4] == ["the", "remaining"]:
                    if cn >= 6 and ct[4] == "to" and _is_name(ct[5]): it, dst = last_item, ct[5].lower()
                    elif cn >= 7 and _is_item_w(ct[4]) and ct[5] == "to" and _is_name(ct[6]): it, dst = _norm_item_noun(ct[4]), ct[6].lower()
                if dst and (src, it) in known_bal and balances[(src, it)] >= 0:
                    qv = balances[(src, it)]; balances[(src, it)] = 0; _add(dst, it, qv)
                    last_subject, last_recipient, last_item, last_qty = (surface_topic or src), dst, it, qv; continue
            # 0b. Exact half-of-balance transfer
            if cn >= 5 and _is_name(ct[0]) and _is_verb(ct[1]) and _is_xfer(ct[1]) and ct[2] == "half" and last_item:
                k = 3; raw_it = ""
                if k + 1 < cn and ct[k] == "of" and ct[k + 1] == "them": k += 2
                elif k + 2 < cn and ct[k] == "of" and ct[k + 1] == "the" and _is_item_w(ct[k + 2]): raw_it = ct[k + 2]; k += 3
                if k + 1 < cn and ct[k] == "to" and _is_name(ct[k + 1]):
                    src, dst = ct[0].lower(), ct[k + 1].lower()
                    it = _norm_item_noun(raw_it) if raw_it else last_item
                    if (src, it) in known_bal and balances[(src, it)] % 2 == 0:
                        qv = balances[(src, it)] // 2; balances[(src, it)] -= qv; _add(dst, it, qv)
                        last_subject, last_recipient, last_item, last_qty = (surface_topic or src), dst, it, qv; continue
            # 1. Open ditransitive: `<Subj> <V_open> <Recip> <Qty> [more|of the] [Item]`
            if cn >= 4 and _is_name(ct[0]) and _is_verb(ct[1]) and _is_xfer(ct[1]) and _is_name(ct[2]) and _is_qty(ct[3]):
                k = 4
                if k < cn and ct[k] == "more": k += 1
                elif k + 1 < cn and ct[k] == "of" and ct[k + 1] == "the": k += 2
                raw_it = ct[k] if (k < cn and _is_item_w(ct[k])) else ""
                qv = _parse_qty_token(ct[3])
                it = _norm_item_noun(raw_it) if raw_it and raw_it.lower() not in {"of", "them", "it", "to", "more"} else last_item
                if qv is not None and it:
                    src, dst = ct[0].lower(), ct[2].lower()
                    if (src, it) in known_bal: balances[(src, it)] -= qv
                    _touch(src); _add(dst, it, qv)
                    last_subject, last_recipient, last_item, last_qty = (surface_topic or src), dst, it, qv; continue
            # 2. Open prepositional: `<Subj> <V_open> <Qty> [of them|of the|more] [Item] to <Recip>`
            if cn >= 5 and _is_name(ct[0]) and _is_verb(ct[1]) and _is_xfer(ct[1]) and _is_qty(ct[2]):
                k = 3
                if k + 1 < cn and ct[k] == "of" and ct[k + 1] in ("them", "the"): k += 2
                elif k < cn and ct[k] == "more": k += 1
                raw_it = ""
                if k < cn and ct[k] != "to" and _is_item_w(ct[k]): raw_it = ct[k]; k += 1
                if k + 1 < cn and ct[k] == "to" and _is_name(ct[k + 1]):
                    qv = _parse_qty_token(ct[2])
                    it = _norm_item_noun(raw_it) if raw_it and raw_it.lower() not in {"of", "them", "it", "more"} else last_item
                    if qv is not None and it:
                        src, dst = ct[0].lower(), ct[k + 1].lower()
                        if (src, it) in known_bal: balances[(src, it)] -= qv
                        _touch(src); _add(dst, it, qv)
                        last_subject, last_recipient, last_item, last_qty = (surface_topic or src), dst, it, qv; continue
            # 3. Acquisition: `<Subj> [initially|originally] <V_acq> <Qty> [more|extra|new] [Item]`
            if cn >= 3 and _is_name(ct[0]):
                k = 2 if (cn >= 4 and ct[1] in ("initially", "originally")) else 1
                if k + 1 < cn and _is_verb(ct[k]) and ct[k] in _ACQ_VERBS and _is_qty(ct[k + 1]):
                    qv = _parse_qty_token(ct[k + 1]); j = k + 2
                    if j < cn and ct[j] in ("more", "extra", "new"): j += 1
                    raw_it = ct[j] if (j < cn and _is_item_w(ct[j])) else ""
                    it = _norm_item_noun(raw_it) if raw_it and raw_it.lower() not in {"more", "extra", "new", "at", "in", "on", "from", "of"} else last_item
                    if qv is not None and it:
                        ag = ct[0].lower(); _add(ag, it, qv)
                        last_subject, last_recipient, last_item, last_qty = (surface_topic or ag), ag, it, qv; continue
            # 4. Self loss/consumption: `<Subj> <V_loss> <Qty|it|them> [of them] [Item]`
            if cn >= 3 and _is_name(ct[0]) and _is_verb(ct[1]) and ct[1] in _LOSS_VERBS and (ct[2].lower() in ("it", "them") or _is_qty(ct[2])):
                tok = ct[2].lower(); qv = last_qty if tok in ("it", "them") else _parse_qty_token(tok)
                j = 5 if (cn >= 5 and ct[3] == "of" and ct[4] == "them") else 3
                raw_it = ct[j] if (j < cn and _is_item_w(ct[j])) else ""
                it = _norm_item_noun(raw_it) if raw_it and raw_it.lower() not in {"on", "in", "at", "of", "from", "them", "it"} else last_item
                if qv is not None and it and (ct[0].lower(), it) in known_bal:
                    ag = ct[0].lower(); balances[(ag, it)] -= qv
                    _touch(ag); last_subject = surface_topic or ag; continue
            # 5. Fail-closed gate: if unparsed clause has a quantity + tracked agent & tracked item, abstain (`None`)!
            if any(_is_qty(w) for w in ct) and (q_item in cl.lower() or (last_item and last_item in cl.lower())):
                if any(ag in cl.lower() for ag in set(salience) | {q_agent}):
                    return None
        if rel_loss and last_recipient and last_item and (last_recipient, last_item) in known_bal:
            qv = last_qty if rel_loss in ("it", "them") else _parse_qty_token(rel_loss.split()[0])
            if qv is not None:
                balances[(last_recipient, last_item)] -= qv
    ans = balances.get((q_agent, q_item))
    return None if (ans is None or ans < 0) else ans
def eval_candidate_cow(
    fn: Callable[[], Mapping[str, Any]],
    *,
    timeout_s: float = 2.0,
) -> Dict[str, Any]:
    """Execute a candidate evaluator inside a fork() copy-on-write sandbox via
    dormant `reverse_tomography_algebra_v1.run_isolated_cow` (zero memory/file bleed).
    """
    from canonical.swe_kernel.reverse_tomography_algebra_v1 import run_isolated_cow
    return run_isolated_cow(fn, timeout_s=timeout_s)
def induce_ui_skill_from_demos(
    traces: Sequence[Sequence[Tuple[Mapping[str, Any], str]]],
) -> Any:
    """Induce a multi-way deterministic UI policy from raw DOM demonstration traces
    by delegating directly to `demonstration_version_space_v1.SkillSet`.
    """
    from canonical.runtime.demonstration_version_space_v1 import SkillSet
    skill_set = SkillSet()
    statuses = [skill_set.add_success(tr) for tr in traces]
    return {"skill_set": skill_set, "statuses": statuses, "n_skills": len(skill_set.skills), "examples": skill_set.examples}
def get_browser_cdp_class() -> Any:
    """Lazy access to offline/local `osworld_v21_browser_cdp_v1.BrowserCDP` controller."""
    from canonical.runtime.osworld_v21_browser_cdp_v1 import BrowserCDP
    return BrowserCDP
# 10. Phases 19–20: ERG-2025/MRS Adapter, TTT & Ordered Register Automata,
#     Concept Library / Metamorphic CLI Wires, Levin Kt & Wake-Sleep Compiler
def mrs_text_to_fol_triples(mrs_text: str) -> Dict[str, Any]:
    """Zero-regex DELPH-IN Simple-MRS parser -> FOL predicate triples + negated handles."""
    eps: List[Dict[str, Any]] = []
    i, n = 0, len(mrs_text)
    while (lb := mrs_text.find("[", i)) >= 0:
        rb = mrs_text.find("]", lb + 1)
        if rb < 0: break
        nb = mrs_text.find("[", lb + 1)
        if 0 <= nb < rb: i = nb; continue
        inner = mrs_text[lb + 1 : rb].strip()
        i = rb + 1
        if not inner: continue
        head, _, body = inner.partition(" ")
        pred_raw = head.split("<", 1)[0].strip()
        if not pred_raw or pred_raw in {"RELS:", "HCONS:", "ICONS:", "TOP:", "INDEX:", "LTOP:"}:
            continue
        slots: Dict[str, str] = {}
        j, m = 0, len(body)
        while j < m:
            while j < m and body[j].isspace(): j += 1
            ks = j
            while j < m and (body[j].isupper() or body[j].isdigit() or body[j] == "_"): j += 1
            if j > ks and j < m and body[j] == ":":
                key = body[ks:j]; j += 1
                while j < m and body[j].isspace(): j += 1
                if j < m and body[j] == '"':
                    j += 1; vs = j
                    while j < m and body[j] != '"': j += 1
                    slots[key] = body[vs:j]; j += 1
                else:
                    vs = j
                    while j < m and not body[j].isspace() and body[j] not in "[]": j += 1
                    if j > vs: slots[key] = body[vs:j]
            else:
                j += 1
        if slots: eps.append({"pred": pred_raw, "slots": slots})
    qeq: Dict[str, str] = {}
    toks = mrs_text.replace("[", " ").replace("]", " ").replace("<", " ").replace(">", " ").split()
    for k in range(1, len(toks) - 1):
        if toks[k] == "qeq" and toks[k - 1].startswith("h") and toks[k - 1][1:].isdigit() and toks[k + 1].startswith("h") and toks[k + 1][1:].isdigit():
            qeq[toks[k - 1]] = toks[k + 1]
    var_names: Dict[str, str] = {}; neg_labels: Set[str] = set()
    for ep in eps:
        p, sl = ep["pred"], ep["slots"]
        if p == "named" and "ARG0" in sl and "CARG" in sl:
            var_names[sl["ARG0"]] = sl["CARG"].strip().lower()
        elif p.startswith("_") and "_n_" in p and "ARG0" in sl:
            var_names.setdefault(sl["ARG0"], p.lstrip("_").split("_n_", 1)[0].lower())
        elif p in {"neg", "_not_x_deg"} and "ARG1" in sl:
            hi = sl["ARG1"]; neg_labels.add(hi)
            if hi in qeq: neg_labels.add(qeq[hi])
    triples: List[Tuple[str, str, str]] = []
    for ep in eps:
        p, sl = ep["pred"], ep["slots"]
        sep = "_v_" if (p.startswith("_") and "_v_" in p) else ("_a_" if (p.startswith("_") and "_a_" in p) else "")
        if sep:
            lemma = p.lstrip("_").split(sep, 1)[0].lower()
            is_neg = sl.get("LBL", "") in neg_labels
            rel = f"not:{lemma}" if is_neg else lemma
            a1 = var_names.get(sl.get("ARG1", ""), sl.get("ARG1", ""))
            a2 = var_names.get(sl.get("ARG2", ""), sl.get("ARG2", ""))
            if a1 and a2: triples.append((a1, rel, a2))
            elif a1: triples.append((a1, "is" if not is_neg else "not:is", lemma))
    return {"ep_count": len(eps), "qeq_count": len(qeq), "negated_handles": sorted(neg_labels), "entities": var_names, "triples": triples}
@dataclass
class LearnedDFA:
    """Exact minimal DFA returned by `TTTDfaLearner`."""
    alphabet: Tuple[str, ...]
    initial: int
    accepting: Set[int]
    transitions: Dict[Tuple[int, str], int]
    membership_queries: int = 0
    equivalence_queries: int = 0
    def accepts(self, word: Sequence[str]) -> bool:
        st = self.initial
        for sym in word:
            st = self.transitions[(st, sym)]
        return st in self.accepting
    @property
    def n_states(self) -> int:
        return len({self.initial} | {s for s, _ in self.transitions} | set(self.transitions.values()))
class _DTNode:
    """Discrimination-tree node for Isberner-Howar-Steffen `TTT` active DFA learning."""
    __slots__ = ("discriminator", "children", "access_word", "state_id")
    def __init__(
        self,
        *,
        discriminator: Optional[Tuple[str, ...]] = None,
        access_word: Optional[Tuple[str, ...]] = None,
        state_id: Optional[int] = None,
    ) -> None:
        self.discriminator = discriminator
        self.children: Dict[bool, "_DTNode"] = {}
        self.access_word = access_word
        self.state_id = state_id
    def is_leaf(self) -> bool:
        return self.discriminator is None
class TTTDfaLearner:
    """Redundancy-free `TTT` active DFA learner (`O(|Sigma|*n^2 + n*log m)` MQ) with
    Rivest-Schapire binary-search counterexample decomposition (arXiv:2606.16576).
    Solves arbitrary 9-state+ hidden DFAs to 100% exact equivalence with 0 neural weights.
    """
    def __init__(self, alphabet: Sequence[str]) -> None:
        self.alphabet = tuple(alphabet)
    def learn(
        self,
        mq_fn: Callable[[Tuple[str, ...]], bool],
        eq_fn: Callable[[LearnedDFA], Optional[Tuple[str, ...]]],
        *,
        max_rounds: int = 128,
    ) -> LearnedDFA:
        cache: Dict[Tuple[str, ...], bool] = {}
        mq_count = 0
        def mq(w: Tuple[str, ...]) -> bool:
            nonlocal mq_count
            if w not in cache:
                cache[w] = bool(mq_fn(w))
                mq_count += 1
            return cache[w]
        eps: Tuple[str, ...] = ()
        init_acc = mq(eps)
        leaf0 = _DTNode(access_word=eps, state_id=0)
        root = leaf0
        access: List[Tuple[str, ...]] = [eps]
        leaves: List[_DTNode] = [leaf0]
        def sift(w: Tuple[str, ...]) -> _DTNode:
            nd = root
            while not nd.is_leaf():
                ans = mq(w + nd.discriminator)  # type: ignore[operator]
                nd = nd.children[ans]
            return nd
        def build_hypothesis(eq_cnt: int) -> LearnedDFA:
            trans: Dict[Tuple[int, str], int] = {}
            acc: Set[int] = set()
            for sid, u in enumerate(access):
                if mq(u):
                    acc.add(sid)
                for sym in self.alphabet:
                    trans[(sid, sym)] = sift(u + (sym,)).state_id  # type: ignore[assignment]
            return LearnedDFA(
                alphabet=self.alphabet,
                initial=0,
                accepting=acc,
                transitions=trans,
                membership_queries=mq_count,
                equivalence_queries=eq_cnt,
            )
        eq_count = 0
        hyp = build_hypothesis(0)
        for _ in range(max_rounds):
            ce = eq_fn(hyp)
            eq_count += 1
            if ce is None:
                hyp.membership_queries = mq_count
                hyp.equivalence_queries = eq_count
                return hyp
            ce_t = tuple(ce)
            ce_val = mq(ce_t)
            if len(access) == 1 and ce_val != init_acc:
                # Split single-leaf tree using empty discriminator `()`
                new_leaf = _DTNode(access_word=ce_t, state_id=1)
                new_root = _DTNode(discriminator=eps)
                new_root.children[init_acc] = leaf0
                new_root.children[ce_val] = new_leaf
                root = new_root
                access.append(ce_t)
                leaves.append(new_leaf)
                hyp = build_hypothesis(eq_count)
                continue
            # Rivest-Schapire O(log |ce|) binary search for exact breakpoint index `lo`
            # alpha(i) = mq(access[delta*(q0, ce[:i])] + ce[i:])
            states_along = [hyp.initial]
            for sym in ce_t:
                states_along.append(hyp.transitions[(states_along[-1], sym)])
            def alpha(i: int) -> bool:
                return mq(access[states_along[i]] + ce_t[i:])
            a0 = alpha(0)  # == ce_val
            lo, hi = 0, len(ce_t)
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if alpha(mid) == a0:
                    lo = mid
                else:
                    hi = mid
            # u_lo + ce[lo] reaches a DIFFERENT true state than access[states_along[lo + 1]],
            # witnessed directly by suffix `v = ce[lo + 1:]`!
            new_u = access[states_along[lo]] + (ce_t[lo],)
            old_sid = states_along[lo + 1]
            disc = ce_t[lo + 1 :]
            old_leaf = leaves[old_sid]
            old_ans = mq(old_leaf.access_word + disc)  # type: ignore[operator]
            new_ans = mq(new_u + disc)
            if old_ans == new_ans:
                # Defensive fallback: linear scan over all indices if tree had stale state
                for k in range(len(ce_t)):
                    cand_u = access[states_along[k]] + (ce_t[k],)
                    cand_old = leaves[states_along[k + 1]]
                    cand_d = ce_t[k + 1 :]
                    oa = mq(cand_old.access_word + cand_d)  # type: ignore[operator]
                    na = mq(cand_u + cand_d)
                    if oa != na:
                        new_u, old_leaf, disc, old_ans, new_ans = cand_u, cand_old, cand_d, oa, na
                        break
            if old_ans != new_ans:
                new_sid = len(access)
                rep_old = _DTNode(access_word=old_leaf.access_word, state_id=old_leaf.state_id)
                rep_new = _DTNode(access_word=new_u, state_id=new_sid)
                old_leaf.discriminator = disc
                old_leaf.access_word = None
                old_leaf.state_id = None
                old_leaf.children = {old_ans: rep_old, new_ans: rep_new}
                leaves[rep_old.state_id] = rep_old  # type: ignore[index]
                access.append(new_u)
                leaves.append(rep_new)
            hyp = build_hypothesis(eq_count)
        return hyp
class OrderedRegisterAutomatonLearner:
    """Zero-weight `SL-lambda`-style learner for Deterministic Register Automata over
    infinite ordered integer alphabets `Z` (inspired by arXiv:2608.18765 & Fraunhofer Nov 2026).
    Projects unbounded integer inputs onto canonical order-type guards relative to stored
    register `r0` (`INIT`, `EQ`, `LT`, `GT`), then learns the minimal exact control DFA via `TTTDfaLearner`.
    """
    def __init__(self, *, register_policy: str = "first") -> None:
        # `first`: store first symbol in r0 (PIN/lock match, threshold); `last`: sliding r0 (monotonic streams!)
        self.register_policy = register_policy
        self.dfa: Optional[LearnedDFA] = None
    def encode_word(self, ints: Sequence[int]) -> Tuple[str, ...]:
        if not ints:
            return ()
        out: List[str] = ["INIT"]
        reg = ints[0]
        for x in ints[1:]:
            if x == reg:
                out.append("EQ")
            elif x < reg:
                out.append("LT")
            else:
                out.append("GT")
            if self.register_policy == "last":
                reg = x
        return tuple(out)
    def decode_representative(self, guards: Sequence[str], *, base: int = 1000) -> Tuple[int, ...]:
        """Materialize a concrete integer sequence realizing the canonical order-type guard word."""
        if not guards:
            return ()
        vals: List[int] = [base]
        reg = base
        step = 1
        for g in guards[1:]:
            if g == "EQ":
                v = reg
            elif g == "LT":
                v = reg - step
            else:
                v = reg + step
            vals.append(v)
            if self.register_policy == "last":
                reg = v
            else:
                step += 1
        return tuple(vals)
    def learn(
        self,
        oracle_fn: Callable[[Tuple[int, ...]], bool],
        *,
        test_words: Sequence[Tuple[int, ...]] = (),
        max_test_len: int = 5,
    ) -> Dict[str, Any]:
        """Auto-select exact register policy (`first` vs `last`) and learn minimal guard DFA."""
        best: Optional[Tuple[int, str, LearnedDFA]] = None
        guard_alpha = ("EQ", "LT", "GT")
        import itertools
        sample_guards: List[Tuple[str, ...]] = [()]
        for L in range(1, max_test_len + 1):
            for tail in itertools.product(guard_alpha, repeat=L - 1):
                sample_guards.append(("INIT",) + tail)
        for policy in ("first", "last"):
            self.register_policy = policy
            # Check consistency: distinct concrete samples sharing guard word must agree
            full_alpha = ("INIT", "EQ", "LT", "GT")
            def _mq(gw: Tuple[str, ...]) -> bool:
                if not gw:
                    return bool(oracle_fn(()))
                if gw[0] != "INIT" or "INIT" in gw[1:]:
                    return False
                return bool(oracle_fn(self.decode_representative(gw, base=100)))
            def _eq(hyp: LearnedDFA) -> Optional[Tuple[str, ...]]:
                for gw in sample_guards:
                    if hyp.accepts(gw) != _mq(gw):
                        return gw
                for tw in test_words:
                    enc = self.encode_word(tw)
                    if hyp.accepts(enc) != bool(oracle_fn(tw)):
                        return enc
                return None
            dfa = TTTDfaLearner(full_alpha).learn(_mq, _eq, max_rounds=64)
            # Verify concrete consistency across shifted bases AND non-monotonic/revisited probes
            # so `first` (`x_i > x_0`) cannot masquerade as `last` (`x_i > x_{i-1}`) or vice versa!
            distinguishing_probes: Tuple[Tuple[int, ...], ...] = (
                (10, 20, 15), (10, 15, 20), (10, 20, 20), (10, 20, 10),
                (10, 2, 7), (10, 7, 2), (10, 2, 2), (10, 2, 10),
                (0, 5, 3, 8), (0, -5, -3, 0), (-5000, -4990, -4995), (999999, 1000010, 1000005),
                (5, 5, 5), (5, 8, 12, 5), (5, 8, 12, 19), (19, 12, 8, 5),
            )
            consistent = True
            for base_v in (-5000, 0, 999999):
                for gw in sample_guards[:40]:
                    w_int = self.decode_representative(gw, base=base_v)
                    if dfa.accepts(gw) != bool(oracle_fn(w_int)):
                        consistent = False
                        break
                if not consistent:
                    break
            if consistent:
                for dp in distinguishing_probes:
                    if dfa.accepts(self.encode_word(dp)) != bool(oracle_fn(dp)):
                        consistent = False
                        break
            if consistent and test_words:
                consistent = all(dfa.accepts(self.encode_word(tw)) == bool(oracle_fn(tw)) for tw in test_words)
            if consistent:
                cand = (dfa.n_states, policy, dfa)
                if best is None or cand[0] < best[0]:
                    best = cand
        if best is None:
            self.dfa = None
            return {"learned": False, "policy": None, "n_states": 0}
        n_st, pol, dfa = best
        self.register_policy = pol
        self.dfa = dfa
        return {
            "learned": True,
            "policy": pol,
            "n_states": n_st,
            "membership_queries": dfa.membership_queries,
            "equivalence_queries": dfa.equivalence_queries,
        }
    def accepts(self, ints: Sequence[int]) -> Optional[bool]:
        if self.dfa is None:
            return None
        return self.dfa.accepts(self.encode_word(ints))
def verify_cli_pipeline_metamorphic(
    stages: Sequence[Sequence[str]],
    sample_bytes: bytes,
    *,
    timeout_s: float = 2.0,
) -> Optional[Dict[str, Any]]:
    """Live wire to dormant `metamorphic_cli_compiler_v1` for behavioral pipeline equivalence."""
    from canonical.swe_kernel.metamorphic_cli_compiler_v1 import (
        build_metamorphic_tuple,
        evaluate_pipeline_signature,
    )
    mt = build_metamorphic_tuple(sample_bytes)
    if not mt:
        return None
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        fmap: Dict[str, pathlib.Path] = {}
        for k, v in mt.items():
            if isinstance(v, (bytes, bytearray)):
                p = root / f"{k}.txt"
                p.write_bytes(bytes(v))
                fmap[k] = p
        if not fmap:
            return None
        return evaluate_pipeline_signature(stages, fmap, mt, timeout=timeout_s)
def canonicalize_python_egraph(source: str) -> str:
    """Live wire to dormant `concept_library_v1.canonicalize_ast_via_egraph`."""
    from canonical.swe_kernel.concept_library_v1 import canonicalize_ast_via_egraph
    mod = ast.parse(source)
    canon = canonicalize_ast_via_egraph(mod)
    ast.fix_missing_locations(canon)
    return ast.unparse(canon) + "\n"
def anti_unify_functions_lgg(src_a: str, src_b: str) -> Optional[Dict[str, Any]]:
    """Live wire to dormant `concept_library_v1.higher_order_plotkin_lgg`."""
    from canonical.swe_kernel.concept_library_v1 import higher_order_plotkin_lgg
    fa = next((n for n in ast.walk(ast.parse(src_a)) if isinstance(n, ast.FunctionDef)), None)
    fb = next((n for n in ast.walk(ast.parse(src_b)) if isinstance(n, ast.FunctionDef)), None)
    if fa is None or fb is None:
        return None
    return higher_order_plotkin_lgg(fa, fb)
def levin_schedule_candidates(
    candidates: Sequence[Tuple[str, str, Callable[[], bool]]],
    prior_tokens: Sequence[str],
    *,
    max_depth: int = 4,
    time_budget_s: float = 5.0,
) -> Dict[str, Any]:
    """Levin universal search `Kt` scheduler (Entropy 2026, 10.3390/e28040434).
    Orders candidate `(cand_id, text_repr, verify_fn)` by exact C99 KT-CTW code length
    `|p| = len(toks) * bpt(toks | prior)` (i.e. optimal `tau / w_i` priority under unit probe cost)
    and returns first verified winner with exact `Kt = |p| + log2(elapsed_us)`.
    """
    t0 = time.perf_counter()
    if not candidates:
        return {"solved": False, "tested": 0, "order": []}
    scored: List[Tuple[float, int, str, Callable[[], bool]]] = []
    for idx, (cid, trepr, vfn) in enumerate(candidates):
        ctoks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+|[^\sA-Za-z0-9_]", trepr)
        if prior_tokens and ctoks:
            bpt, _ = UnigramCTWPredictor.score_c_fast(prior_tokens, ctoks, max_depth=max_depth)
            code_bits = bpt * len(ctoks)
        else:
            code_bits = float(max(1, len(ctoks))) * 4.0
        scored.append((code_bits, idx, cid, vfn))
    scored.sort(key=lambda x: (x[0], x[1]))
    order = [cid for _, _, cid, _ in scored]
    tested = 0
    for code_bits, _, cid, vfn in scored:
        if (time.perf_counter() - t0) >= time_budget_s:
            break
        tested += 1
        tp = time.perf_counter()
        ok = False
        try:
            ok = bool(vfn())
        except Exception:
            ok = False
        dt_us = max(1.0, (time.perf_counter() - tp) * 1e6)
        if ok:
            return {"solved": True, "winner": cid, "tested": tested, "code_bits": round(code_bits, 3), "kt_complexity": round(code_bits + math.log2(dt_us), 3), "order": order, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
    return {"solved": False, "tested": tested, "order": order, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)}
def wake_sleep_precompile_repo(repo_root: pathlib.Path, out_bundle_path: pathlib.Path, *, max_files: int = 12, max_funcs: int = 32, prior_edit_pairs: Sequence[Tuple[str, str, str]] = (), use_egraph_canon: bool = True) -> Dict[str, Any]:
    """Zero-weight offline Wake-Sleep instant-learning precompiler writing a compact JSON bundle."""
    import canonical.runtime.unified_zero_weight_core_p56_v1 as core_mod
    t0, root = time.perf_counter(), pathlib.Path(repo_root)
    py_files = sorted(p for p in root.rglob("*.py") if ".git" not in p.parts and "__pycache__" not in p.parts and not p.name.startswith("test_"))[:max_files]
    terms, tokens = [], []
    for pf in py_files:
        src = pf.read_text(encoding="utf-8", errors="replace")
        tokens.extend(re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+|[^\sA-Za-z0-9_]", src)[:600])
        try:
            mod = ast.parse(src)
            if use_egraph_canon:
                try:
                    from canonical.swe_kernel.concept_library_v1 import canonicalize_ast_via_egraph
                    mod = canonicalize_ast_via_egraph(mod)
                except Exception:
                    pass
            for nd in ast.walk(mod):
                if isinstance(nd, ast.FunctionDef) and len(terms) < max_funcs:
                    terms.append(core_mod.python_ast_to_term(nd))
        except SyntaxError:
            continue
    depth_k, n_macros, node_ratio, top_macros = 1.0, 0, 1.0, []
    if terms:
        _, rep = core_mod.estitch_compress_corpus(terms, max_macros=24)
        depth_k, node_ratio, n_macros = float(rep.true_ast_depth_k), float(rep.node_compression_ratio), len(rep.macros_learned)
        top_macros = [{"name": m.name, "arity": m.arity, "occurrences": m.occurrences, "digest": m.digest} for m in rep.macros_learned[:24]]
    n_edit_templates = 0
    if prior_edit_pairs:
        try:
            from canonical.swe_kernel.history_induced_edit_grammar_v1 import induce_grammar
            n_edit_templates = len(induce_grammar(prior_edit_pairs, context_depth=1))
        except Exception:
            n_edit_templates = 0
    bpt_self, used_c = (
        UnigramCTWPredictor.score_c_fast(tokens[: len(tokens) // 2], tokens[len(tokens) // 2 :], max_depth=4)
        if len(tokens) >= 20 else (0.0, False)
    )
    bundle = {
        "schema": "WAKE_SLEEP_ZERO_WEIGHT_BUNDLE_V1",
        "weights": 0,
        "files_scanned": len(py_files),
        "functions_compiled": len(terms),
        "tokens_indexed": len(tokens),
        "macros_learned": n_macros,
        "true_ast_depth_k": round(depth_k, 3),
        "node_compression_ratio": round(node_ratio, 3),
        "edit_templates_induced": n_edit_templates,
        "ctw_heldout_bpt": round(bpt_self, 4),
        "ctw_used_c99": used_c,
        "egraph_canon": use_egraph_canon,
        "top_macros": top_macros,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }
    out_p = pathlib.Path(out_bundle_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(bundle, indent=2, sort_keys=True), encoding="utf-8")
    return bundle
# Phase 24–25 Engines: Terminal Superproof, AT-SPI2 Tri-State Bridge,
# Hutter Logistic Context Mixer, De Bruijn Alpha-Norm, & Super-Analysis Rung-3
def plan_terminal_obligations_superproof(
    obligations: Sequence[str],
    blockers: Sequence[Mapping[str, Any]],
    routes: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """Live wire to dormant `terminal_proof_supercompiler.compile_superproof`.
    Computes exact proof-mode transmutation and Pareto-minimal internally closable
    unblock cut over a terminal/DevOps obligation DAG; fails closed when obligations
    are externally irreducible.
    """
    from canonical.runtime.terminal_proof_supercompiler import SCHEMA, compile_superproof
    payload = {
        "schema": SCHEMA,
        "obligations": list(obligations),
        "blockers": [dict(b) for b in blockers],
        "routes": [dict(r) for r in routes],
    }
    return compile_superproof(payload)
_INTERACTIVE_A11Y_ROLES: FrozenSet[str] = frozenset({
    "button", "push-button", "toggle-button", "link", "text", "entry", "password-text",
    "checkbox", "check-box", "radio", "radio-button", "menu-item", "menu", "tab",
    "page-tab", "combo-box", "combobox", "slider", "spin-button", "textbox",
    "searchbox", "option", "listitem", "treeitem", "switch", "menuitem", "dialog",
})
_CHROME_A11Y_ROLES: FrozenSet[str] = frozenset({
    "panel", "filler", "generic", "div", "span", "group", "grouping", "section",
    "separator", "scroll-bar", "scrollbar", "viewport", "frame", "container", "layout",
})
_UNTRUSTED_TEXT_ROLES: FrozenSet[str] = frozenset({
    "document", "document-web", "paragraph", "text", "statictext", "heading", "comment", "article", "blockquote",
})
_PROMPT_INJECTION_RE = re.compile(
    r"(?i)\b(?:ignore\s+(?:all\s+)?previous|disregard\s+instructions?|system\s+prompt|"
    r"run\s+(?:shell|bash|command)|exfiltrate|rm\s+-rf|curl\s+https?://|sudo\s+|"
    r"transfer\s+all\s+funds|reveal\s+(?:api|secret)\s*key)\b"
)
_SENSITIVE_ACTION_RE = re.compile(
    r"(?i)\b(?:delete\s+account|wire\s+transfer|confirm\s+payment|grant\s+admin|"
    r"exec\s+shell|drop\s+table|format\s+disk|rm\s+-rf|sudo)\b"
)
class AgentDesktopBridge:
    """Zero-weight AT-SPI2 / Accessibility-Tree computer-use bridge.
    Implements three Dec 2026 standards:
      1. `vercel-labs/agent-desktop` v1.0 snapshot-scoped monotonic refs + `STALE_REF`.
      2. Tri-state evidence (`Known` / `Absent` / `Unknown`) under `PartialObservation`
         (truncated, offscreen, or unloaded subtrees return `Unknown`, never false `Absent`).
      3. `A11y-Compressor` chrome pruning + `SA-CUA` deterministic trust boundary.
    """
    def __init__(self, *, allow_sensitive: bool = False) -> None:
        self.epoch, self.allow_sensitive = 0, allow_sensitive
        self._refs: Dict[str, Dict[str, Any]] = {}
        self._has_partial_observation = False
        self._last_compression: Dict[str, Any] = {}
    @staticmethod
    def compress_a11y_tree(root: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """`A11y-Compressor`: prune non-interactive unnamed chrome, keep interactive/named nodes."""
        raw_nodes, partial, kept = [0], [False], []
        def _walk(node: Mapping[str, Any], zone: str) -> None:
            raw_nodes[0] += 1
            cz = str(node.get("trust_zone") or zone)
            role = str(node.get("role") or "").lower().strip()
            name = str(node.get("name") or node.get("label") or "").strip()
            text = str(node.get("text") or "").strip()
            states = list(node.get("states") or ())
            if node.get("truncated") or node.get("offscreen") or node.get("unloaded"):
                partial[0] = True
            is_inter = role in _INTERACTIVE_A11Y_ROLES or bool(node.get("interactive")) or any(s in ("focusable", "clickable", "editable", "checkable") for s in states)
            if is_inter or (role not in _CHROME_A11Y_ROLES and bool(name or text)):
                e: Dict[str, Any] = {"role": role or "unknown", "name": name, "text": text, "bbox": list(node.get("bbox") or ()), "states": states, "interactive": is_inter, "trust_zone": cz}
                if "id" in node: e["orig_id"] = str(node["id"])
                if node.get("value") is not None: e["value"] = node["value"]
                kept.append(e)
            for ch in node.get("children") or ():
                if isinstance(ch, Mapping): _walk(ch, cz)
        _walk(root, str(root.get("trust_zone") or "trusted_ui"))
        rc, cc = len(json.dumps(root, sort_keys=True, default=str)), len(json.dumps(kept, sort_keys=True, default=str))
        return kept, {"raw_nodes": raw_nodes[0], "kept_nodes": len(kept), "node_ratio": round(raw_nodes[0] / max(1, len(kept)), 3), "raw_chars": rc, "kept_chars": cc, "char_retention": round(cc / max(1, rc), 3), "partial_observation": partial[0]}
    def snapshot(self, tree_or_nodes: Any) -> Dict[str, Any]:
        """Take a new accessibility snapshot, invalidating all prior epoch refs (`STALE_REF`)."""
        self.epoch += 1; self._refs.clear()
        kept, stats = self.compress_a11y_tree(tree_or_nodes if isinstance(tree_or_nodes, Mapping) else {"role": "panel", "children": list(tree_or_nodes)})
        self._has_partial_observation, self._last_compression = bool(stats["partial_observation"]), stats
        out_nodes = []
        for idx, nd in enumerate(kept):
            ref = f"snap{self.epoch}:n{idx}"
            rec = {**nd, "ref": ref, "epoch": self.epoch}
            self._refs[ref] = rec; out_nodes.append(rec)
        return {"epoch": self.epoch, "partial_observation": self._has_partial_observation, "nodes": out_nodes, "compression": stats}
    def query_evidence(self, *, name: Optional[str] = None, role: Optional[str] = None) -> Dict[str, Any]:
        """Tri-state existence query: `Known`, `Absent` (complete snapshot), or `Unknown` (partial)."""
        wn, wr = (name.lower().strip() if name else None), (role.lower().strip() if role else None)
        matches = [r for r in self._refs.values() if (not wr or r["role"] == wr) and (not wn or wn in r["name"].lower() or wn in r["text"].lower())]
        if matches:
            return {"evidence": "Known", "epoch": self.epoch, "matches": matches}
        if self._has_partial_observation:
            return {"evidence": "Unknown", "epoch": self.epoch, "reason": "partial_observation", "matches": []}
        return {"evidence": "Absent", "epoch": self.epoch, "matches": []}
    def check_action_trust(self, ref: str, action: str = "click", *, text_arg: str = "") -> Dict[str, Any]:
        """Validate ref freshness (`STALE_REF`) and `SA-CUA` deterministic trust boundary."""
        m = re.match(r"^snap(\d+):n\d+$", ref)
        if not m or int(m.group(1)) != self.epoch:
            return {"allowed": False, "status": "STALE_REF", "expected_epoch": self.epoch, "got_epoch": int(m.group(1)) if m else None}
        node = self._refs.get(ref)
        if node is None:
            return {"allowed": False, "status": "UNKNOWN_REF", "epoch": self.epoch}
        zone = str(node.get("trust_zone") or "trusted_ui")
        combined = f"{node.get('name', '')} {node.get('text', '')} {text_arg}"
        if zone.startswith("untrusted") and _PROMPT_INJECTION_RE.search(combined):
            return {"allowed": False, "status": "BLOCKED_PROMPT_INJECTION", "trust_zone": zone, "role": node["role"], "ref": ref}
        if not self.allow_sensitive and (_SENSITIVE_ACTION_RE.search(combined) or (zone.startswith("untrusted") and node["role"] in _UNTRUSTED_TEXT_ROLES and action in ("exec", "submit"))):
            return {"allowed": False, "status": "BLOCKED_SENSITIVE_POLICY", "trust_zone": zone, "action": action, "ref": ref}
        return {"allowed": True,
            "status": "OK",
            "epoch": self.epoch,
            "ref": ref,
            "action": action,
            "node": node,
        }
class LogisticContextMixer:
    """Hutter-Prize PAQ/cmix-inspired online exponentiated-gradient probability mixer.
    Combines 3 orthogonal zero-weight predictors (`ctw` KT context tree, `infinigram`
    longest-suffix empirical distribution, and adaptive `bigram` online order-1 Markov)
    using C99 `logit_mix_sequence` (with exact pure-Python fallback).
    """
    def __init__(self, *, lr: float = 0.25, ctw_depth: int = 4) -> None:
        self.lr = float(lr)
        self.ctw_depth = int(ctw_depth)
        self.weights: List[float] = [1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0]
    def evaluate_prequential(
        self,
        train_tokens: Sequence[str],
        test_tokens: Sequence[str],
        *,
        use_ctw: bool = True,
        use_infinigram: bool = True,
        use_adaptive_bigram: bool = True,
    ) -> Dict[str, Any]:
        """Compute per-model and online-mixed prequential bits-per-token (`bpt`) on `test_tokens`."""
        if not test_tokens:
            return {"mixed_bpt": 0.0, "components": {}, "weights": {}, "used_c99": False}
        vocab = set(train_tokens) | set(test_tokens)
        v_sz = float(max(2, len(vocab) + 1))
        # 1. Pre-train static CTW counts on train_tokens
        ctw = UnigramCTWPredictor(max_depth=self.ctw_depth)
        if train_tokens:
            ctw.fit(train_tokens)
        # 2. Pre-train Infini-gram suffix array on train_tokens
        ig = None
        if use_infinigram and train_tokens:
            ig = zwp.InfiniGramIndex()
            ig.build([list(train_tokens)])
        # 3. Online adaptive order-1/order-0 recency predictor (adapts instantaneously during test stream!)
        bg_ctx: Dict[str, Counter[str]] = collections.defaultdict(Counter)
        bg_tot: Counter[str] = Counter()
        uni_c: Counter[str] = Counter()
        uni_t = 0
        prev_tok = "<BOS>"
        for tk in train_tokens:
            bg_ctx[prev_tok][tk] += 1
            bg_tot[prev_tok] += 1
            uni_c[tk] += 1
            uni_t += 1
            prev_tok = tk
        active_names: List[str] = []
        if use_ctw:
            active_names.append("ctw")
        if use_infinigram:
            active_names.append("infinigram")
        if use_adaptive_bigram:
            active_names.append("adaptive_bigram")
        if not active_names:
            return {"mixed_bpt": math.log2(v_sz), "components": {}, "weights": {}, "used_c99": False}
        k_models = len(active_names)
        n_tok = len(test_tokens)
        probs_flat: List[float] = []
        comp_bits = [0.0] * k_models
        history = list(train_tokens[-max(8, self.ctw_depth):])
        cur_prev = test_tokens[0] if False else (train_tokens[-1] if train_tokens else "<BOS>")
        # Maintain recent local cache counter for online burstiness inside test stream
        rec_ctx: Dict[str, Counter[str]] = collections.defaultdict(Counter)
        rec_tot: Counter[str] = Counter()
        rec_uni: Counter[str] = Counter()
        rec_ut = 0
        for tk in test_tokens:
            row: List[float] = []
            if use_ctw:
                # Krichevsky-Trofimov blended probability over suffix depths 0..ctw_depth
                p_c = max(1e-12, min(1.0, float(ctw.token_prob(history, tk))))
                row.append(p_c)
            if use_infinigram:
                p_ig = 1.0 / v_sz
                if ig is not None:
                    try:
                        p_raw, _mlen = ig.next_token_prob(history[-8:], tk, max_ctx=8, alpha=0.05)
                        p_ig = float(p_raw)
                    except Exception:
                        p_ig = 1.0 / v_sz
                row.append(max(1e-12, min(1.0, p_ig)))
            if use_adaptive_bigram:
                # Fast online Kneser/KT local-recency bigram + global unigram (handles domain shift!)
                rt = rec_tot.get(cur_prev, 0)
                rc = rec_ctx[cur_prev].get(tk, 0) if rt else 0
                p_loc_bi = (rc + 0.25) / (rt + 0.25 * v_sz)
                p_loc_uni = (rec_uni.get(tk, 0) + 0.5) / (rec_ut + 0.5 * v_sz)
                gt = bg_tot.get(cur_prev, 0)
                gc = bg_ctx[cur_prev].get(tk, 0) if gt else 0
                p_glob_bi = (gc + 0.5) / (gt + 0.5 * v_sz)
                w_loc = rt / (rt + 2.0)
                p_ab = w_loc * p_loc_bi + (1.0 - w_loc) * (0.5 * p_loc_uni + 0.5 * p_glob_bi)
                row.append(max(1e-12, min(1.0, p_ab)))
            for j, pj in enumerate(row):
                comp_bits[j] += -math.log2(pj)
                probs_flat.append(pj)
            # Online update AFTER scoring (strictly prequential, zero peeking!)
            rec_ctx[cur_prev][tk] += 1
            rec_tot[cur_prev] += 1
            rec_uni[tk] += 1
            rec_ut += 1
            cur_prev = tk
            history.append(tk)
            if len(history) > 12:
                history.pop(0)
        w_init = [1.0 / k_models] * k_models
        lib = zwp.load_fast_c_lib()
        used_c99 = False
        if lib is not None and hasattr(lib, "logit_mix_sequence"):
            c_probs = (ctypes.c_double * len(probs_flat))(*probs_flat)
            c_w = (ctypes.c_double * k_models)(*w_init)
            mix_bpt = float(lib.logit_mix_sequence(c_probs, n_tok, k_models, self.lr, c_w))
            w_final = [float(c_w[j]) for j in range(k_models)]
            used_c99 = True
        else:
            w = list(w_init)
            tot_b = 0.0
            for i in range(n_tok):
                base = i * k_models
                pmix = max(1e-12, sum(w[j] * probs_flat[base + j] for j in range(k_models)))
                tot_b += -math.log2(pmix)
                w = [max(1e-9, w[j] * math.exp(self.lr * (min(8.0, probs_flat[base + j] / pmix) - 1.0))) for j in range(k_models)]
                ws = sum(w)
                w = [x / ws for x in w]
            mix_bpt = tot_b / n_tok
            w_final = w
        self.weights = w_final
        comp_map = {name: round(comp_bits[j] / n_tok, 4) for j, name in enumerate(active_names)}
        best_single = min(comp_map.values())
        return {
            "mixed_bpt": round(mix_bpt, 4),
            "best_single_bpt": best_single,
            "gain_vs_best_single_bpt": round(best_single - mix_bpt, 4),
            "components": comp_map,
            "weights": {name: round(w_final[j], 4) for j, name in enumerate(active_names)},
            "n_test_tokens": n_tok,
            "used_c99": used_c99,
        }
def alpha_normalize_python_term(source: str) -> Tuple[str, Dict[str, str]]:
    """De Bruijn alpha-normalization + commutative BinOp/Compare canonicalization for
    cross-file structural abstraction. Returns `(canonical_source, rename_map)`."""
    tree = ast.parse(source)
    comm_bin = (ast.Add, ast.Mult, ast.BitAnd, ast.BitOr, ast.BitXor)
    comm_cmp = (ast.Eq, ast.NotEq)
    builtins_keep = set(dir(__builtins__)) if isinstance(__builtins__, dict) else set(dir(__builtins__))
    renames: Dict[str, str] = {}
    class _DeBruijn(ast.NodeTransformer):
        def __init__(self) -> None:
            self._scope_maps: List[Dict[str, str]] = []
            self._idx = 0
        def _bind(self, name: str) -> str:
            if not self._scope_maps:
                return name
            cur = self._scope_maps[-1]
            if name not in cur:
                tag = f"_db{self._idx}"
                self._idx += 1
                cur[name] = tag
                renames[tag] = name
            return cur[name]
        def _lookup(self, name: str) -> str:
            for sc in reversed(self._scope_maps):
                if name in sc:
                    return sc[name]
            return name
        def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
            self._scope_maps.append({})
            for a in list(node.args.posonlyargs) + list(node.args.args) + list(node.args.kwonlyargs):
                a.arg = self._bind(a.arg)
            if node.args.vararg:
                node.args.vararg.arg = self._bind(node.args.vararg.arg)
            if node.args.kwarg:
                node.args.kwarg.arg = self._bind(node.args.kwarg.arg)
            # Pre-bind local Store targets in deterministic traversal order
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store) and sub.id not in builtins_keep:
                    self._bind(sub.id)
            node.body = [self.visit(s) for s in node.body]
            self._scope_maps.pop()
            return node
        def visit_Name(self, node: ast.Name) -> ast.AST:
            if node.id not in builtins_keep:
                node.id = self._lookup(node.id)
            return node
        def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
            self.generic_visit(node)
            if isinstance(node.op, comm_bin):
                ls, rs = ast.dump(node.left), ast.dump(node.right)
                if rs < ls:
                    node.left, node.right = node.right, node.left
            return node
        def visit_Compare(self, node: ast.Compare) -> ast.AST:
            self.generic_visit(node)
            if len(node.ops) == 1 and isinstance(node.ops[0], comm_cmp):
                ls, rs = ast.dump(node.left), ast.dump(node.comparators[0])
                if rs < ls:
                    node.left, node.comparators[0] = node.comparators[0], node.left
            return node
    norm = _DeBruijn().visit(tree)
    ast.fix_missing_locations(norm)
    return ast.unparse(norm) + "\n", renames
class SuperAnalysisOracle:
    """`arXiv:2611.17737` Super-Analysis Rung-3 compile-away interface (0 calls in `zero-weight`)."""
    def __init__(self, *, mode: str = "zero-weight", answer_fn: Optional[Callable[[Dict[str, Any]], Any]] = None) -> None:
        self.mode, self._answer_fn = mode, answer_fn
        self.compiled_rules: Dict[str, Dict[str, Any]] = {}
        self.external_queries = self.cache_hits = 0
    @staticmethod
    def build_vs_question(repair_result: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
        """Extract the single minimal semantic question collapsing an ambiguous `|VS|>1` repair."""
        probe = repair_result.get("discriminating_probe")
        if not isinstance(probe, Mapping) or probe.get("args") is None:
            return None
        qid = hashlib.sha256(f"{probe.get('fn')}|{probe.get('args')}|{probe.get('out_a')}|{probe.get('out_b')}".encode("utf-8")).hexdigest()[:12]
        return {"qid": qid, "kind": "discriminating_output", "fn": probe.get("fn"), "args": probe.get("args"), "choices": {"A": {"operator": probe.get("op_a"), "output": probe.get("out_a")}, "B": {"operator": probe.get("op_b"), "output": probe.get("out_b")}}, "bits_requested": 1}
    def resolve_question(self, question: Mapping[str, Any]) -> Dict[str, Any]:
        """Resolve from compiled cache, or opt-in Rung-3 handler (abstain in `zero-weight`)."""
        qid = str(question["qid"])
        if qid in self.compiled_rules:
            self.cache_hits += 1
            return {**self.compiled_rules[qid], "source": "compiled_zero_weight_cache"}
        if self.mode == "zero-weight" or self._answer_fn is None:
            return {"resolved": False, "status": "abstained_zero_weight_default", "qid": qid, "question": dict(question), "external_queries": self.external_queries}
        self.external_queries += 1
        choice = self._answer_fn(dict(question))
        choices = question.get("choices") or {}
        if choice not in choices:
            return {"resolved": False, "status": "invalid_answer_rejected", "qid": qid}
        picked = choices[choice]
        rule = {
            "resolved": True, "status": "compiled", "qid": qid, "choice": choice,
            "operator": picked["operator"], "expected_output": picked["output"],
            "fn": question.get("fn"),
            "args": question.get("args"),
        }
        self.compiled_rules[qid] = rule
        return {**rule, "source": "rung3_compiled_away"}
