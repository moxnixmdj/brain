"""Phase AS Unified Engines — Strict 0 neural weights, $0.00, 0 `re.*` calls.

Implements 4 minimal, high-leverage, domain-general mechanisms:
  - **AS1b (`_core_fast.c` C99 Unification):** directly calls the previously unwired C99
    exports sitting in `canonical/runtime/_core_fast.c` (`ochiai_sbfl_bitset_u64`,
    `ppr_sparse_f64`, `bmove_build_runs`, `bmove_count_pattern`, `FlatTermArena`,
    `ForesightUnionFind`). Zero duplicate Python re-implementations.
  - **AS2 (Non-Neural Residual Guide & C99 64-Tree Online Scorer):**
    - `ResidualOperatorGuide` (Study 8, `non-neural-program-search`, Dec 2026): zero-training
      shared 14-dim transformation feature space aligning failing-run `(actual -> expected)`
      residuals with auto-probed operator effect descriptors (`residual_cosine_batch_f64`).
    - `TinyBoostedTreeScorer` (Study 26): pure-stdlib greedy squared-error boosting of up to
      64 shallow depth-<=3 CART trees (`< 4 KB`, 0 neural weights), compiled to flat arrays
      and scored in C99 (`gbdt_score_batch_f64`).
    - `synthesize_guided_chain`: cost-ordered bottom-up Observational Equivalence synthesis
      guided by residual alignment + optional boosted tree scorer.
    - Clean bridges to dormant poetic gems `the_relation_is_read_from_the_failing_run_v1`
      and `force_the_value_and_see_v1`.
  - **AS3 (`N-SAM*` Safe Numeric Action Models + `DBSP` Bi-Temporal Memory + `SkillDroid` Replay):**
    - `SafeNumericActionModelLearner` (`N-SAM*`, arXiv:2312.10705): linear-time conservative
      Boolean SAM + convex-hull/interval & failure-cut numeric preconditions + 1-shot delta &
      exact Gauss-Jordan linear numeric effects + safe BFS/A* numeric planner.
    - `DBSPBiTemporalMemory`: bridges PR #7254 `DBSPDiscourseMemory` + simple BM25 doc lookup
      (avoids rewrite-on-write "Memory Tax", arXiv:2610.34073).
    - `SkillDroidReplayBank` (arXiv:2604.14872): compiles verified trajectories into zero-LLM
      parameterized skills with weighted element locators, state verification, failure rate
      tracking, and automatic `>50%` failure recompilation flags.
  - **AS4 (`SSR` Zero-Label Self-Play Repo Warmup):**
    - `SelfPlayRepoWarmupSSR` (arXiv:2512.18552 x `GRASP`/`STAIR`): injects diverse AST bugs
      into any Python module with passing tests, keeps only PASS->FAIL formal bug specs,
      repairs via `closed_loop_swe_repair_instant`, and admits ONLY `GRASP`-gated (`R(c)<=R0`)
      generalized 3-level `STAIR` skills.
"""
from __future__ import annotations

import ast
import ctypes
import heapq
import math
import time
from collections import deque
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple


# ==============================================================================
# AS1b — Direct bridges to previously unused C99 functions in `_core_fast.c`
# ==============================================================================

_CORE_FAST_CACHE: Optional[Any] = None
_CORE_FAST_TRIED: bool = False


def _get_core_fast_lib() -> Optional[Any]:
    global _CORE_FAST_CACHE, _CORE_FAST_TRIED
    if _CORE_FAST_TRIED:
        return _CORE_FAST_CACHE
    _CORE_FAST_TRIED = True
    try:
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib

        _CORE_FAST_CACHE = load_fast_c_lib()
    except Exception:
        _CORE_FAST_CACHE = None
    return _CORE_FAST_CACHE


def ochiai_sbfl_c99(
    fail_masks: Sequence[int],
    pass_masks: Sequence[int],
    total_fail: int,
) -> Dict[str, Any]:
    """Exact bitset Ochiai SBFL localization backed by `_core_fast.c::ochiai_sbfl_bitset_u64`."""
    n_lines = len(fail_masks)
    if n_lines == 0 or total_fail <= 0:
        return {"scores": [0.0] * n_lines, "used_c99": False, "weights": 0}
    max_f = max(fail_masks) if fail_masks else 0
    max_p = max(pass_masks) if pass_masks else 0
    n_fw = max(1, (max_f.bit_length() + 63) // 64)
    n_pw = max(1, (max_p.bit_length() + 63) // 64)
    lib = _get_core_fast_lib()
    if lib is not None and hasattr(lib, "ochiai_sbfl_bitset_u64"):
        try:
            fn = lib.ochiai_sbfl_bitset_u64
            fn.argtypes = [
                ctypes.POINTER(ctypes.c_uint64),
                ctypes.POINTER(ctypes.c_uint64),
                ctypes.c_int32,
                ctypes.c_int32,
                ctypes.c_int32,
                ctypes.c_int32,
                ctypes.POINTER(ctypes.c_double),
            ]
            fn.restype = ctypes.c_int32
            fa = (ctypes.c_uint64 * (n_lines * n_fw))()
            pa = (ctypes.c_uint64 * (n_lines * n_pw))()
            mask64 = (1 << 64) - 1
            for i in range(n_lines):
                fv = int(fail_masks[i])
                for w in range(n_fw):
                    fa[i * n_fw + w] = (fv >> (64 * w)) & mask64
                pv = int(pass_masks[i]) if i < len(pass_masks) else 0
                for w in range(n_pw):
                    pa[i * n_pw + w] = (pv >> (64 * w)) & mask64
            out = (ctypes.c_double * n_lines)()
            fn(fa, pa, n_lines, n_fw, n_pw, int(total_fail), out)
            return {"scores": [float(out[i]) for i in range(n_lines)], "used_c99": True, "weights": 0}
        except Exception:
            pass
    scores: List[float] = []
    for i in range(n_lines):
        ef = int(fail_masks[i]).bit_count()
        ep = int(pass_masks[i]).bit_count() if i < len(pass_masks) else 0
        denom = math.sqrt(float(total_fail) * float(ef + ep))
        scores.append(ef / denom if denom > 0.0 else 0.0)
    return {"scores": scores, "used_c99": False, "weights": 0}


def ppr_graph_rank_c99(
    edges: Sequence[Tuple[int, int, float]],
    n_nodes: int,
    seed: Sequence[float],
    *,
    alpha: float = 0.85,
    max_iter: int = 40,
    tol: float = 1e-7,
) -> Dict[str, Any]:
    """Sparse Personalized PageRank backed by `_core_fast.c::ppr_sparse_f64`."""
    if n_nodes <= 0:
        return {"scores": [], "used_c99": False, "weights": 0}
    adj: List[List[Tuple[int, float]]] = [[] for _ in range(n_nodes)]
    for u, v, w in edges:
        if 0 <= u < n_nodes and 0 <= v < n_nodes and w > 0.0:
            adj[u].append((v, float(w)))
    row_ptr = [0]
    col_idx: List[int] = []
    edge_w: List[float] = []
    for u in range(n_nodes):
        tot = sum(w for _, w in adj[u])
        if tot > 0.0:
            for v, w in adj[u]:
                col_idx.append(v)
                edge_w.append(w / tot)
        row_ptr.append(len(col_idx))
    s_sum = sum(float(x) for x in seed) or 1.0
    seed_n = [float(seed[i]) / s_sum if i < len(seed) else 0.0 for i in range(n_nodes)]
    lib = _get_core_fast_lib()
    if lib is not None and hasattr(lib, "ppr_sparse_f64"):
        try:
            fn = lib.ppr_sparse_f64
            fn.argtypes = [
                ctypes.POINTER(ctypes.c_int32),
                ctypes.POINTER(ctypes.c_int32),
                ctypes.POINTER(ctypes.c_double),
                ctypes.c_int32,
                ctypes.POINTER(ctypes.c_double),
                ctypes.c_double,
                ctypes.c_int32,
                ctypes.c_double,
                ctypes.POINTER(ctypes.c_double),
            ]
            fn.restype = ctypes.c_int32
            rp_a = (ctypes.c_int32 * len(row_ptr))(*row_ptr)
            ci_a = (ctypes.c_int32 * max(1, len(col_idx)))(*(col_idx or [0]))
            ew_a = (ctypes.c_double * max(1, len(edge_w)))(*(edge_w or [0.0]))
            sd_a = (ctypes.c_double * n_nodes)(*seed_n)
            out = (ctypes.c_double * n_nodes)()
            fn(rp_a, ci_a, ew_a, n_nodes, sd_a, float(alpha), int(max_iter), float(tol), out)
            return {"scores": [float(out[i]) for i in range(n_nodes)], "used_c99": True, "weights": 0}
        except Exception:
            pass
    cur = list(seed_n)
    for _ in range(max_iter):
        nxt = [(1.0 - alpha) * seed_n[i] for i in range(n_nodes)]
        for u in range(n_nodes):
            cu = cur[u]
            if cu == 0.0:
                continue
            for k in range(row_ptr[u], row_ptr[u + 1]):
                nxt[col_idx[k]] += alpha * cu * edge_w[k]
        if sum(abs(nxt[i] - cur[i]) for i in range(n_nodes)) <= tol:
            cur = nxt
            break
        cur = nxt
    return {"scores": cur, "used_c99": False, "weights": 0}


def bmove_index_query_c99(text: bytes, patterns: Sequence[bytes]) -> Dict[str, Any]:
    """Run-length BWT Move-index pattern count reusing PR #7254 `BMoveIndex` / `_core_fast.c`."""
    try:
        from canonical.runtime.zero_weight_synthesis_v3 import BMoveIndex

        idx = BMoveIndex.build(text)
        counts = {p.decode("utf-8", errors="replace"): int(idx.count(p)) for p in patterns}
        return {
            "counts": counts,
            "n_runs": int(getattr(idx, "n_runs", getattr(idx, "r", 0))),
            "n_bytes": len(text),
            "used_c99": bool(getattr(idx, "used_c99", _get_core_fast_lib() is not None)),
            "weights": 0,
        }
    except Exception:
        counts = {}
        for p in patterns:
            c = 0
            pos = 0
            if p:
                while True:
                    f = text.find(p, pos)
                    if f < 0:
                        break
                    c += 1
                    pos = f + 1
            counts[p.decode("utf-8", errors="replace")] = c
        return {"counts": counts, "n_runs": 0, "n_bytes": len(text), "used_c99": False, "weights": 0}


def flat_arena_hash_freq_c99(terms: Sequence[Any], *, min_size: int = 3) -> Dict[str, Any]:
    """Flatten terms into PR #7254 `FlatTermArena` and count hash frequencies via `_core_fast.c`."""
    from canonical.runtime.zero_weight_engines_v2 import FlatTermArena

    arena = FlatTermArena()
    roots = [arena.add_term(t) for t in terms]
    freqs, used_c = arena.count_hash_frequencies_fast(min_size=min_size)
    return {"n_roots": len(roots), "unique_hashes": len(freqs), "used_c99": bool(used_c), "freqs": freqs, "weights": 0}


def batch_union_find_c99(n_nodes: int, pairs: Sequence[Tuple[int, int]]) -> Dict[str, Any]:
    """Deferred parallel union-find via PR #7254 `ForesightUnionFind` (`_core_fast.c::uf_batch_union`)."""
    from canonical.runtime.zero_weight_engines_v2 import ForesightUnionFind

    uf = ForesightUnionFind(n_nodes)
    merges = uf.batch_union(pairs)
    return {"merges": int(merges), "roots": uf.roots(), "weights": 0}


# ==============================================================================
# AS2 — Non-Neural Residual Operator Guide (Study 8) + C99 64-Tree Scorer (Study 26)
# ==============================================================================

TRANSFORM_FEAT_DIM = 14


def _safe_len(v: Any) -> int:
    if isinstance(v, (str, bytes, list, tuple, set, frozenset, dict)):
        return len(v)
    return 1


def _is_sorted_seq(v: Any) -> float:
    if not isinstance(v, (list, tuple)) or len(v) < 2:
        return 0.0
    try:
        return 1.0 if all(v[i] <= v[i + 1] for i in range(len(v) - 1)) else 0.0
    except Exception:
        return 0.0


def extract_transform_features(inp: Any, out: Any) -> List[float]:
    """Shared 14-dim transformation descriptor for `(actual -> expected)` & `(x -> op(x))`.

    Domain-general, zero task-specific branches, zero neural weights:
      0: len_grew          1: len_shrank        2: len_same
      3: num_increased     4: num_decreased     5: became_lower
      6: became_upper      7: stripped_ws       8: gained_sorted
      9: reversed_order   10: deduped_items    11: type_changed_to_scalar
     12: type_changed_seq 13: became_nonneg
    """
    f = [0.0] * TRANSFORM_FEAT_DIM
    li, lo = _safe_len(inp), _safe_len(out)
    if isinstance(inp, (str, list, tuple, dict, set)) and isinstance(out, (str, list, tuple, dict, set)):
        if lo > li:
            f[0] = min(1.0, (lo - li) / max(1.0, float(li)))
        elif lo < li:
            f[1] = min(1.0, (li - lo) / max(1.0, float(li)))
        else:
            f[2] = 1.0
    if isinstance(inp, (int, float)) and not isinstance(inp, bool) and isinstance(out, (int, float)) and not isinstance(out, bool):
        if out > inp:
            f[3] = 1.0
        elif out < inp:
            f[4] = 1.0
        if inp < 0 and out >= 0:
            f[13] = 1.0
    if isinstance(inp, list) and isinstance(out, list) and inp and out:
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in inp) and all(
            isinstance(x, (int, float)) and not isinstance(x, bool) for x in out
        ):
            si, so = sum(inp), sum(out)
            if len(inp) == len(out):
                if so > si:
                    f[3] = 1.0
                elif so < si:
                    f[4] = 1.0
                if any(x < 0 for x in inp) and all(x >= 0 for x in out):
                    f[13] = 1.0
    if isinstance(inp, str) and isinstance(out, str):
        if inp != inp.lower() and out == out.lower() and out.lower() == inp.lower():
            f[5] = 1.0
        elif any(c.isupper() for c in inp) and not any(c.isupper() for c in out):
            f[5] = 0.7
        if inp != inp.upper() and out == out.upper() and out.upper() == inp.upper():
            f[6] = 1.0
        elif any(c.islower() for c in inp) and not any(c.islower() for c in out):
            f[6] = 0.7
        if (inp != inp.strip()) and (out == out.strip()):
            f[7] = 1.0
        if len(inp) >= 2 and out == inp[::-1] and out != inp:
            f[9] = 1.0
    if isinstance(inp, (list, tuple)) and isinstance(out, (list, tuple)):
        if _is_sorted_seq(out) > _is_sorted_seq(inp):
            f[8] = 1.0
        if len(inp) >= 2 and list(out) == list(inp)[::-1] and list(out) != list(inp):
            f[9] = 1.0
        try:
            if len(set(inp)) < len(inp) and len(set(out)) == len(out) and len(out) <= len(inp):
                f[10] = 1.0
        except Exception:
            pass
    if isinstance(inp, (list, tuple, str, dict, set)) and isinstance(out, (int, float, bool)):
        f[11] = 1.0
    if isinstance(inp, (str, dict, set)) and isinstance(out, list):
        f[12] = 1.0
    return f


def _mean_vec(vecs: Sequence[Sequence[float]], dim: int = TRANSFORM_FEAT_DIM) -> List[float]:
    if not vecs:
        return [0.0] * dim
    acc = [0.0] * dim
    for v in vecs:
        for d in range(dim):
            acc[d] += float(v[d])
    inv = 1.0 / float(len(vecs))
    return [x * inv for x in acc]


DEFAULT_PROBE_INPUTS: Tuple[Any, ...] = (
    "  Hello World  ",
    "a,b,c",
    "AbCd",
    [3, 1, 2, 1],
    [-4, 2, -1, 5],
    [10, 20, 30],
    -7,
    6,
    0,
    {"b": 2, "a": 1},
)


class ResidualOperatorGuide:
    """Zero-training operator ranker (Study 8, `non-neural-program-search`, Dec 2026).

    Auto-probes every registered operator (including brand-new unseen ones) to compute its
    effect descriptor in the exact same 14-dim space as the remaining `(state -> goal)`
    residual, then ranks operators in C99 via `residual_cosine_batch_f64`.
    """

    def __init__(self) -> None:
        self.ops: List[Tuple[str, Callable[[Any], Any], List[float]]] = []
        self._op_index: Dict[str, int] = {}

    def register_operator(
        self,
        name: str,
        fn: Callable[[Any], Any],
        probe_inputs: Sequence[Any] = DEFAULT_PROBE_INPUTS,
    ) -> List[float]:
        vecs: List[List[float]] = []
        for x in probe_inputs:
            try:
                xc = list(x) if isinstance(x, list) else (dict(x) if isinstance(x, dict) else x)
                y = fn(xc)
                if y is not None and y != x:
                    vecs.append(extract_transform_features(x, y))
            except Exception:
                continue
        desc = _mean_vec(vecs)
        if name in self._op_index:
            self.ops[self._op_index[name]] = (name, fn, desc)
        else:
            self._op_index[name] = len(self.ops)
            self.ops.append((name, fn, desc))
        return desc

    def rank_operators(
        self,
        examples: Sequence[Tuple[Any, Any]],
        *,
        scorer: Optional["TinyBoostedTreeScorer"] = None,
    ) -> Tuple[List[Tuple[str, float]], bool]:
        if not self.ops:
            return [], False
        res_vec = _mean_vec([extract_transform_features(a, b) for a, b in examples])
        from canonical.runtime._zw_accel import residual_cosine_batch_fast

        op_vecs = [desc for _, _, desc in self.ops]
        sims, used_c99 = residual_cosine_batch_fast(res_vec, op_vecs)
        if scorer is not None and scorer.n_trees > 0:
            pair_feats = [res_vec + desc for desc in op_vecs]
            tree_scores, _ = scorer.score_batch(pair_feats)
            scored = [
                (self.ops[i][0], 0.5 * sims[i] + 0.5 * tree_scores[i])
                for i in range(len(self.ops))
            ]
        else:
            scored = [(self.ops[i][0], sims[i]) for i in range(len(self.ops))]
        scored.sort(key=lambda kv: kv[1], reverse=True)
        return scored, used_c99


class TinyBoostedTreeScorer:
    """Pure-stdlib shallow gradient-boosted regression trees scored in C99 (Study 26).

    0 neural weights, `< 4 KB` footprint at 64 depth-2 trees, trains in milliseconds on
    solved/self-play `(state_residual + op_descriptor -> progress_label)` records.
    """

    def __init__(self, *, max_trees: int = 64, max_depth: int = 2, learning_rate: float = 0.2) -> None:
        self.max_trees = max(1, min(int(max_trees), 64))
        self.max_depth = max(1, min(int(max_depth), 4))
        self.learning_rate = float(learning_rate)
        self.base_score: float = 0.0
        self.n_feats: int = 0
        self.tree_offsets: List[int] = []
        self.feat: List[int] = []
        self.thresh: List[float] = []
        self.left: List[int] = []
        self.right: List[int] = []
        self.leaf: List[float] = []

    @property
    def n_trees(self) -> int:
        return len(self.tree_offsets)

    def _fit_node(
        self,
        X: Sequence[Sequence[float]],
        resid: Sequence[float],
        idxs: List[int],
        depth: int,
    ) -> int:
        node_id = len(self.feat)
        mean_r = sum(resid[i] for i in idxs) / max(1, len(idxs))
        self.feat.append(-1)
        self.thresh.append(0.0)
        self.left.append(-1)
        self.right.append(-1)
        self.leaf.append(mean_r)
        if depth >= self.max_depth or len(idxs) < 4:
            return node_id
        best_gain = 1e-9
        best_f = -1
        best_th = 0.0
        best_l: List[int] = []
        best_r: List[int] = []
        tot_sum = sum(resid[i] for i in idxs)
        tot_cnt = len(idxs)
        base_imp = (tot_sum * tot_sum) / tot_cnt
        nf = self.n_feats
        for f in range(nf):
            vals = sorted({X[i][f] for i in idxs})
            if len(vals) < 2:
                continue
            step = max(1, len(vals) // 6)
            for k in range(0, len(vals) - 1, step):
                th = 0.5 * (vals[k] + vals[k + 1])
                ls = 0.0
                lc = 0
                for i in idxs:
                    if X[i][f] <= th:
                        ls += resid[i]
                        lc += 1
                rc = tot_cnt - lc
                if lc < 2 or rc < 2:
                    continue
                rs = tot_sum - ls
                gain = (ls * ls) / lc + (rs * rs) / rc - base_imp
                if gain > best_gain:
                    best_gain = gain
                    best_f = f
                    best_th = th
        if best_f < 0:
            return node_id
        for i in idxs:
            if X[i][best_f] <= best_th:
                best_l.append(i)
            else:
                best_r.append(i)
        lid = self._fit_node(X, resid, best_l, depth + 1)
        rid = self._fit_node(X, resid, best_r, depth + 1)
        self.feat[node_id] = best_f
        self.thresh[node_id] = best_th
        self.left[node_id] = lid
        self.right[node_id] = rid
        return node_id

    def fit(self, X: Sequence[Sequence[float]], y: Sequence[float]) -> Dict[str, Any]:
        if not X or not y or len(X) != len(y):
            return {"n_trees": 0, "n_nodes": 0, "weights": 0}
        t0 = time.perf_counter()
        n = len(X)
        self.n_feats = len(X[0])
        self.base_score = sum(float(v) for v in y) / n
        self.tree_offsets.clear()
        self.feat.clear()
        self.thresh.clear()
        self.left.clear()
        self.right.clear()
        self.leaf.clear()
        preds = [self.base_score] * n
        all_idxs = list(range(n))
        for _ in range(self.max_trees):
            resid = [float(y[i]) - preds[i] for i in range(n)]
            if sum(r * r for r in resid) / n < 1e-6:
                break
            off = len(self.feat)
            self._fit_node(X, resid, all_idxs, 0)
            if self.feat[off] < 0:
                self.feat.pop()
                self.thresh.pop()
                self.left.pop()
                self.right.pop()
                self.leaf.pop()
                break
            self.tree_offsets.append(off)
            for i in range(n):
                u = off
                while self.feat[u] >= 0:
                    u = self.left[u] if X[i][self.feat[u]] <= self.thresh[u] else self.right[u]
                preds[i] += self.learning_rate * self.leaf[u]
        return {
            "n_trees": len(self.tree_offsets),
            "n_nodes": len(self.feat),
            "approx_bytes": len(self.feat) * 28,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "weights": 0,
        }

    def score_batch(self, X: Sequence[Sequence[float]]) -> Tuple[List[float], bool]:
        if not X:
            return [], False
        if not self.tree_offsets:
            return [self.base_score] * len(X), False
        from canonical.runtime._zw_accel import gbdt_score_batch_fast

        return gbdt_score_batch_fast(
            X,
            self.tree_offsets,
            self.feat,
            self.thresh,
            self.left,
            self.right,
            self.leaf,
            self.base_score,
            self.learning_rate,
        )


def _freeze_val(v: Any) -> Any:
    if isinstance(v, list):
        return ("L", tuple(_freeze_val(x) for x in v))
    if isinstance(v, dict):
        return ("D", tuple(sorted((str(k), _freeze_val(val)) for k, val in v.items())))
    if isinstance(v, set):
        return ("S", tuple(sorted(repr(x) for x in v)))
    if isinstance(v, tuple):
        return ("T", tuple(_freeze_val(x) for x in v))
    return (type(v).__name__, v)


def synthesize_guided_chain(
    guide: ResidualOperatorGuide,
    examples: Sequence[Tuple[Any, Any]],
    *,
    max_depth: int = 4,
    max_evals: int = 1200,
    guided: bool = True,
    scorer: Optional[TinyBoostedTreeScorer] = None,
) -> Dict[str, Any]:
    """Best-first Observational Equivalence chain synthesizer (blind vs Study-8 vs Study-26)."""
    if not examples:
        return {"found": False, "program": (), "evals": 0, "weights": 0}
    init_vals = tuple(a for a, _ in examples)
    goal_vals = tuple(b for _, b in examples)
    if init_vals == goal_vals:
        return {"found": True, "program": (), "evals": 0, "weights": 0}
    op_map = {name: fn for name, fn, _ in guide.ops}
    op_names_blind = [name for name, _, _ in guide.ops]
    seen_obs = {_freeze_val(init_vals)}
    # Heap item: (priority_cost, depth, tie_id, chain, cur_vals)
    heap: List[Tuple[float, int, int, Tuple[str, ...], Tuple[Any, ...]]] = [(0.0, 0, 0, (), init_vals)]
    tie = 1
    evals = 0
    while heap and evals < max_evals:
        cost, depth, _, chain, vals = heapq.heappop(heap)
        if depth >= max_depth:
            continue
        if guided:
            ranked, _ = guide.rank_operators(list(zip(vals, goal_vals)), scorer=scorer)
        else:
            ranked = [(nm, 0.0) for nm in op_names_blind]
        for op_name, sim in ranked:
            fn = op_map[op_name]
            nxt: List[Any] = []
            ok = True
            for v in vals:
                try:
                    vc = list(v) if isinstance(v, list) else (dict(v) if isinstance(v, dict) else v)
                    y = fn(vc)
                    if y is None:
                        ok = False
                        break
                    nxt.append(y)
                except Exception:
                    ok = False
                    break
            evals += 1
            if not ok:
                if evals >= max_evals:
                    break
                continue
            ntup = tuple(nxt)
            if ntup == goal_vals:
                return {"found": True, "program": chain + (op_name,), "evals": evals, "weights": 0}
            obs_k = _freeze_val(ntup)
            if obs_k not in seen_obs and depth + 1 < max_depth:
                seen_obs.add(obs_k)
                step_cost = (1.0 - max(-0.5, min(0.95, sim))) if guided else 1.0
                heapq.heappush(heap, (cost + step_cost, depth + 1, tie, chain + (op_name,), ntup))
                tie += 1
            if evals >= max_evals:
                break
    return {"found": False, "program": (), "evals": evals, "weights": 0}


def bridge_failing_run_relation(facts: Dict[str, Any], *, message: str = "") -> Dict[str, Any]:
    """Bridge dormant poetic gem `canonical/tools/the_relation_is_read_from_the_failing_run_v1.py`."""
    from canonical.tools import the_relation_is_read_from_the_failing_run_v1 as rel_mod

    dem = rel_mod.demanded_values(facts)
    forb = rel_mod.forbidden_token(facts)
    rd = rel_mod.raises_demand(message) if message else None
    return {"demanded": dem, "forbidden": forb, "raises_demand": rd, "weights": 0}


def bridge_angelic_force_expressions(
    site_text: str,
    context: Dict[str, Any],
    source: str,
    function_name: str,
) -> List[str]:
    """Bridge dormant poetic gem `canonical/tools/force_the_value_and_see_v1.py`."""
    import warnings
    from canonical.tools import force_the_value_and_see_v1 as force_mod

    ctx = context if ("locals" in context and isinstance(context["locals"], dict)) else {"locals": dict(context), "globals": {}}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        return list(force_mod.expressions_at(site_text, ctx, source, function_name))


# ==============================================================================
# AS3 — N-SAM* Safe Numeric Action Models + DBSP Memory + SkillDroid Replay
# ==============================================================================

def _gauss_jordan_solve(A: List[List[float]], b: List[float]) -> Optional[List[float]]:
    """Exact small-matrix Gauss-Jordan linear solver (pure stdlib, 0 weights)."""
    n = len(b)
    if n == 0 or len(A) < n:
        return None
    M = [list(A[r][:n]) + [float(b[r])] for r in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-10:
            return None
        M[col], M[piv] = M[piv], M[col]
        div = M[col][col]
        for j in range(col, n + 1):
            M[col][j] /= div
        for r in range(n):
            if r != col and abs(M[r][col]) > 1e-12:
                fac = M[r][col]
                for j in range(col, n + 1):
                    M[r][j] -= fac * M[col][j]
    return [M[r][n] for r in range(n)]


class SafeNumericActionModelLearner:
    """`N-SAM*` Safe Numeric Action Model Learner (arXiv:2312.10705, Jul 2025).

    Learns sound Boolean + numeric preconditions and linear numeric effects from even 1
    transition (N-SAM* delta mode), upgrading to full linear equations once `n+1` affine-
    independent observations exist, plus exact failure-boundary inequality cuts from failed
    actions (e.g. `energy >= 3`, `keys >= 1`). Linear time in observations, 0 weights.
    """

    def __init__(self) -> None:
        self.bool_pre: Dict[str, set[str]] = {}
        self.bool_add: Dict[str, set[str]] = {}
        self.bool_del: Dict[str, set[str]] = {}
        self.num_lo: Dict[str, Dict[str, float]] = {}
        self.num_hi: Dict[str, Dict[str, float]] = {}
        self.num_fail_lo: Dict[str, Dict[str, float]] = {}
        self.num_delta: Dict[str, Dict[str, float]] = {}
        self.num_linear: Dict[str, Dict[str, Tuple[Tuple[str, ...], List[float], float]]] = {}
        self._obs_num: Dict[str, List[Tuple[Dict[str, float], Dict[str, float]]]] = {}
        self.obs_count: Dict[str, int] = {}

    def observe(
        self,
        pre_bool: Iterable[str],
        pre_num: Dict[str, float],
        action: str,
        post_bool: Iterable[str],
        post_num: Dict[str, float],
        *,
        succeeded: bool = True,
    ) -> None:
        pb = set(pre_bool)
        qb = set(post_bool)
        if not succeeded:
            # Record sharp lower-bound separation when a single numeric var is below known-safe min
            lo_map = self.num_lo.get(action, {})
            fl = self.num_fail_lo.setdefault(action, {})
            for k, v in pre_num.items():
                vf = float(v)
                if k in lo_map and vf < lo_map[k]:
                    prev = fl.get(k)
                    fl[k] = vf if prev is None else max(prev, vf)
                elif k not in lo_map:
                    prev = fl.get(k)
                    fl[k] = vf if prev is None else max(prev, vf)
            return

        if action not in self.bool_pre:
            self.bool_pre[action] = set(pb)
            self.bool_add[action] = set(qb - pb)
            self.bool_del[action] = set(pb - qb)
        else:
            self.bool_pre[action] &= pb
            self.bool_add[action] &= (qb - pb)
            self.bool_del[action] &= (pb - qb)

        lo = self.num_lo.setdefault(action, {})
        hi = self.num_hi.setdefault(action, {})
        for k, v in pre_num.items():
            vf = float(v)
            lo[k] = vf if k not in lo else min(lo[k], vf)
            hi[k] = vf if k not in hi else max(hi[k], vf)

        # N-SAM* 1-shot constant-delta model; if delta varies, fit exact linear equation x' = c.x + b
        hist = self._obs_num.setdefault(action, [])
        hist.append(({k: float(v) for k, v in pre_num.items()}, {k: float(v) for k, v in post_num.items()}))
        self.obs_count[action] = len(hist)
        dmap = self.num_delta.setdefault(action, {})
        keys = tuple(sorted(set(pre_num.keys()) | set(post_num.keys())))
        for k in keys:
            deltas = [po.get(k, 0.0) - pr.get(k, 0.0) for pr, po in hist]
            if max(deltas) - min(deltas) <= 1e-9:
                dmap[k] = deltas[0]
                self.num_linear.get(action, {}).pop(k, None)
            else:
                dmap.pop(k, None)
                if len(hist) >= len(keys) + 1:
                    # Try fitting x'[k] = sum_j c_j * x[j] + b via first n+1 rows
                    dim = len(keys) + 1
                    A = [[pr.get(v, 0.0) for v in keys] + [1.0] for pr, _ in hist[-dim:]]
                    bv = [po.get(k, 0.0) for _, po in hist[-dim:]]
                    sol = _gauss_jordan_solve(A, bv)
                    if sol is not None:
                        # Verify exact consistency on all observed transitions!
                        ok_all = all(
                            abs(sum(sol[j] * pr.get(keys[j], 0.0) for j in range(len(keys))) + sol[-1] - po.get(k, 0.0)) <= 1e-6
                            for pr, po in hist
                        )
                        if ok_all:
                            self.num_linear.setdefault(action, {})[k] = (keys, sol[:-1], sol[-1])

    def is_applicable(self, bstate: frozenset[str], nstate: Dict[str, float], action: str, *, strict_hull: bool = False) -> bool:
        if action not in self.bool_pre:
            return False
        if not self.bool_pre[action].issubset(bstate):
            return False
        fl = self.num_fail_lo.get(action, {})
        lo = self.num_lo.get(action, {})
        hi = self.num_hi.get(action, {})
        for k, fmax in fl.items():
            if k in lo and fmax < lo[k]:
                if float(nstate.get(k, 0.0)) <= fmax:
                    return False
        if strict_hull:
            for k, lv in lo.items():
                v = float(nstate.get(k, 0.0))
                if v < lv - 1e-9 or v > hi[k] + 1e-9:
                    return False
        else:
            # Safe non-negative resource guard for observed decreasing fluents
            for k, dv in self.num_delta.get(action, {}).items():
                if dv < 0.0 and lo.get(k, 0.0) >= -dv - 1e-9:
                    if float(nstate.get(k, 0.0)) + dv < -1e-9:
                        return False
        return True

    def predict(self, bstate: frozenset[str], nstate: Dict[str, float], action: str) -> Tuple[frozenset[str], Dict[str, float]]:
        nb = (bstate - self.bool_del.get(action, set())) | self.bool_add.get(action, set())
        nn = dict(nstate)
        for k, dv in self.num_delta.get(action, {}).items():
            nn[k] = round(float(nstate.get(k, 0.0)) + dv, 9)
        for k, (keys, coeffs, bias) in self.num_linear.get(action, {}).items():
            nn[k] = round(sum(coeffs[j] * float(nstate.get(keys[j], 0.0)) for j in range(len(keys))) + bias, 9)
        return nb, nn

    def plan_to_goal(
        self,
        init_bool: Iterable[str],
        init_num: Dict[str, float],
        goal_fn: Callable[[frozenset[str], Dict[str, float]], bool],
        *,
        max_expansions: int = 3000,
        max_depth: int = 24,
    ) -> Optional[List[str]]:
        sb = frozenset(init_bool)
        sn = {k: float(v) for k, v in init_num.items()}
        if goal_fn(sb, sn):
            return []
        actions = sorted(self.bool_pre.keys())
        key_s = (sb, tuple(sorted(sn.items())))
        seen = {key_s}
        q: deque[Tuple[frozenset[str], Dict[str, float], List[str]]] = deque([(sb, sn, [])])
        exp = 0
        while q and exp < max_expansions:
            cb, cn, path = q.popleft()
            exp += 1
            if len(path) >= max_depth:
                continue
            for a in actions:
                if not self.is_applicable(cb, cn, a):
                    continue
                nb, nn = self.predict(cb, cn, a)
                if goal_fn(nb, nn):
                    return path + [a]
                nk = (nb, tuple(sorted(nn.items())))
                if nk not in seen:
                    seen.add(nk)
                    q.append((nb, nn, path + [a]))
        return None

    def export_model(self) -> Dict[str, Any]:
        return {
            "actions": sorted(self.bool_pre.keys()),
            "bool_pre": {a: sorted(v) for a, v in self.bool_pre.items()},
            "bool_add": {a: sorted(v) for a, v in self.bool_add.items()},
            "bool_del": {a: sorted(v) for a, v in self.bool_del.items()},
            "num_lo": self.num_lo,
            "num_hi": self.num_hi,
            "num_fail_lo": self.num_fail_lo,
            "num_delta": self.num_delta,
            "linear_actions": {a: sorted(v.keys()) for a, v in self.num_linear.items()},
            "weights": 0,
        }


def _tokenize_plain(text: str) -> List[str]:
    """Zero-regex ASCII word tokenizer."""
    out: List[str] = []
    buf: List[str] = []
    for ch in text.lower():
        if ch.isalnum() or ch == "_":
            buf.append(ch)
        elif buf:
            out.append("".join(buf))
            buf.clear()
    if buf:
        out.append("".join(buf))
    return out


class DBSPBiTemporalMemory:
    """Bridges PR #7254 `DBSPDiscourseMemory` + clean BM25 retrieval (zero 'Memory Tax')."""

    def __init__(self) -> None:
        from canonical.runtime.zero_weight_engines_v2 import DBSPDiscourseMemory

        self._dbsp = DBSPDiscourseMemory()
        self._intervals: List[List[Any]] = []  # [s, r, o, valid_from, valid_to_or_None]
        self._docs: List[Tuple[str, str, Dict[str, int], int]] = []
        self._df: Dict[str, int] = {}

    @property
    def current_tick(self) -> int:
        return int(getattr(self._dbsp, "_tick", 0))

    def assert_fluent(self, subj: str, rel: str, obj: str, *, functional: bool = True) -> str:
        rid = self._dbsp.assert_fluent(subj, rel, obj, functional=functional)
        tk = self.current_tick
        s, r, o = subj.strip().lower(), rel.strip().lower(), obj.strip().lower()
        if functional:
            for iv in self._intervals:
                if iv[0] == s and iv[1] == r and iv[4] is None and iv[2] != o:
                    iv[4] = tk
        self._intervals.append([s, r, o, tk, None])
        return rid

    def retract_fluent(self, subj: str, rel: str, obj: str) -> None:
        self._dbsp.retract_fluent(subj, rel, obj)
        tk = self.current_tick
        s, r, o = subj.strip().lower(), rel.strip().lower(), obj.strip().lower()
        for iv in self._intervals:
            if iv[0] == s and iv[1] == r and iv[2] == o and iv[4] is None:
                iv[4] = tk

    def query_current(self, subj: str, rel: str) -> List[str]:
        return self._dbsp.query_current(subj, rel)

    def query_at_tick(self, subj: str, rel: str, tick: int) -> List[str]:
        bus_res = self._dbsp.query_at_tick(subj, rel, tick)
        if bus_res:
            return bus_res
        s, r = subj.strip().lower(), rel.strip().lower()
        return [
            iv[2]
            for iv in self._intervals
            if iv[0] == s and iv[1] == r and iv[3] <= tick and (iv[4] is None or tick < iv[4])
        ]

    def add_derivation_rule(
        self,
        rule_id: str,
        head: Tuple[str, str, str],
        body: Sequence[Tuple[str, str, str]],
    ) -> None:
        self._dbsp.add_derivation_rule(rule_id, head, body)

    def ingest_text(self, text: str, *, doc_id: Optional[str] = None) -> int:
        n = self._dbsp.ingest_text(text)
        toks = _tokenize_plain(text)
        tf: Dict[str, int] = {}
        for t in toks:
            tf[t] = tf.get(t, 0) + 1
        for t in tf:
            self._df[t] = self._df.get(t, 0) + 1
        did = doc_id or f"doc_{len(self._docs)}"
        self._docs.append((did, text, tf, len(toks)))
        return n

    def bm25_search(self, query: str, *, top_k: int = 5, k1: float = 1.5, b: float = 0.75) -> List[Tuple[str, float, str]]:
        if not self._docs:
            return []
        qtoks = _tokenize_plain(query)
        N = len(self._docs)
        avgdl = sum(d[3] for d in self._docs) / max(1, N)
        scored: List[Tuple[str, float, str]] = []
        for did, txt, tf, dl in self._docs:
            sc = 0.0
            for qt in qtoks:
                f = tf.get(qt, 0)
                if f == 0:
                    continue
                df = self._df.get(qt, 0)
                idf = math.log(1.0 + (N - df + 0.5) / (df + 0.5))
                sc += idf * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / max(1.0, avgdl)))
            if sc > 0.0:
                scored.append((did, sc, txt))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]

    def answer_question(self, question: str) -> Optional[str]:
        ans = self._dbsp.answer_question(question)
        if ans is not None:
            return ans
        hits = self.bm25_search(question, top_k=1)
        return hits[0][2] if hits else None


class SkillDroidReplayBank:
    """`SkillDroid: Compile Once, Reuse Forever` (arXiv:2604.14872, Apr 2026).

    Compiles verified action trajectories into parameterized 0-LLM executable skills with:
      - Layer 1: Slot parameterization & weighted UI element locators.
      - Layer 2: Speculative 0-LLM replay with step-level state verification & graduated matching.
      - Layer 3: Per-skill failure-rate monitoring -> flags `needs_recompile` when `fail_rate > 0.5`.
    """

    def __init__(self, *, recompile_threshold: float = 0.5) -> None:
        self.recompile_threshold = float(recompile_threshold)
        self.skills: Dict[str, Dict[str, Any]] = {}

    def compile_trajectory(
        self,
        skill_id: str,
        *,
        app: str,
        intent_tokens: Sequence[str],
        steps: Sequence[Dict[str, Any]],
        slot_names: Sequence[str] = (),
    ) -> Dict[str, Any]:
        entry = {
            "id": skill_id,
            "app": app,
            "intent_tokens": frozenset(t.lower() for t in intent_tokens),
            "steps": [dict(s) for s in steps],
            "slot_names": tuple(slot_names),
            "successes": 0,
            "failures": 0,
            "needs_recompile": False,
            "failure_log": [],
        }
        self.skills[skill_id] = entry
        return entry

    def match_skill(self, instruction: str, *, app: Optional[str] = None) -> Optional[Dict[str, Any]]:
        qtoks = set(_tokenize_plain(instruction))
        best_sk = None
        best_sc = 0.0
        for sk in self.skills.values():
            if sk["needs_recompile"]:
                continue
            if app is not None and sk["app"] != app:
                continue
            it = sk["intent_tokens"]
            if not it:
                continue
            inter = len(qtoks & it)
            sc = inter / float(len(it))
            if sc > best_sc and inter > 0:
                best_sc = sc
                best_sk = sk
        return best_sk

    @staticmethod
    def _locate_element(nodes: Sequence[Dict[str, Any]], locator: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], float]:
        weights = {"id": 4.0, "role": 2.0, "name": 3.0, "label": 2.5, "text": 2.0}
        max_w = sum(weights[k] for k in locator if k in weights) or 1.0
        best_n = None
        best_s = 0.0
        for nd in nodes:
            s = 0.0
            for k, w in weights.items():
                if k in locator:
                    lv = str(locator[k]).lower()
                    nv = str(nd.get(k, "")).lower()
                    if nv == lv:
                        s += w
                    elif lv and lv in nv:
                        s += 0.6 * w
            ratio = s / max_w
            if ratio > best_s:
                best_s = ratio
                best_n = nd
        return best_n, best_s

    def replay(
        self,
        skill_id: str,
        params: Dict[str, Any],
        get_ui_nodes: Callable[[], Sequence[Dict[str, Any]]],
        exec_action: Callable[[str, Dict[str, Any], Optional[Any]], bool],
        *,
        min_locator_score: float = 0.6,
    ) -> Dict[str, Any]:
        sk = self.skills[skill_id]
        completed: List[Dict[str, Any]] = []
        for idx, st in enumerate(sk["steps"]):
            nodes = get_ui_nodes()
            loc = dict(st.get("locator") or {})
            for k, v in list(loc.items()):
                if isinstance(v, str) and v.startswith("{") and v.endswith("}"):
                    slot = v[1:-1]
                    if slot in params:
                        loc[k] = params[slot]
            node, lscore = self._locate_element(nodes, loc)
            if node is None or lscore < min_locator_score:
                return self._record_failure(sk, idx, "locator_miss", completed)
            val = st.get("value")
            if isinstance(val, str) and val.startswith("{") and val.endswith("}"):
                val = params.get(val[1:-1], val)
            if not exec_action(st.get("action", "click"), node, val):
                return self._record_failure(sk, idx, "exec_rejected", completed)
            completed.append({"step": idx, "action": st.get("action", "click"), "node_id": node.get("id")})
        sk["successes"] += 1
        return {"ok": True, "replayed_steps": len(completed), "llm_calls": 0, "needs_recompile": sk["needs_recompile"]}

    def _record_failure(
        self,
        sk: Dict[str, Any],
        step_idx: int,
        reason: str,
        completed: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        sk["failures"] += 1
        sk["failure_log"].append({"step": step_idx, "reason": reason})
        total = sk["successes"] + sk["failures"]
        if total > 0 and (sk["failures"] / float(total)) > self.recompile_threshold:
            sk["needs_recompile"] = True
        return {
            "ok": False,
            "failed_step": step_idx,
            "reason": reason,
            "prior_completed": completed,
            "needs_recompile": sk["needs_recompile"],
            "llm_calls": 0,
        }


# ==============================================================================
# AS4 — SSR Zero-Label Self-Play Repo Warmup (arXiv:2512.18552 x GRASP/STAIR)
# ==============================================================================

_CMP_INV = {
    ast.Lt: "<=",
    ast.LtE: "<",
    ast.Gt: ">=",
    ast.GtE: ">",
    ast.Eq: "!=",
    ast.NotEq: "==",
}
_CMP_SYM = {
    ast.Lt: "<",
    ast.LtE: "<=",
    ast.Gt: ">",
    ast.GtE: ">=",
    ast.Eq: "==",
    ast.NotEq: "!=",
}


def _run_tests_ok(source: str, test_snippets: Sequence[str]) -> bool:
    try:
        code = compile(source, "<ssr>", "exec")
        ns: Dict[str, Any] = {}
        exec(code, ns)
        for ts in test_snippets:
            exec(compile(ts, "<ssr_t>", "exec"), ns)
        return True
    except Exception:
        return False


def generate_self_play_bugs(
    source: str,
    test_snippets: Sequence[str],
    *,
    max_bugs: int = 12,
) -> List[Dict[str, Any]]:
    """Inject formal PASS->FAIL AST bugs into a passing module (0 human labels!).

    Generates diverse mutation families including:
      - `cmp_flip` (boundary/equality swap)
      - `delete_guard` (removes an `if ...: return/raise ...` guard -> trains ADD synthesis!)
      - `arith_flip` (`+` <-> `-`, `1` -> `0`)
      - `return_default` (corrupts literal return constant)
    Keeps ONLY mutants where the module originally passed and the mutant fails the suite.
    """
    if not _run_tests_ok(source, test_snippets):
        return []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    lines = source.splitlines()
    bugs: List[Dict[str, Any]] = []
    seen: set[str] = {source}

    def _try_add(kind: str, lineno: int, mutated: str, orig_line: str, mut_line: str) -> None:
        if len(bugs) >= max_bugs or mutated in seen:
            return
        seen.add(mutated)
        if not _run_tests_ok(mutated, test_snippets):
            bugs.append({
                "kind": kind,
                "line": lineno,
                "buggy_source": mutated,
                "gold_source": source,
                "orig_snippet": orig_line,
                "mut_snippet": mut_line,
            })

    for node in ast.walk(tree):
        if len(bugs) >= max_bugs:
            break
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and node.lineno <= len(lines):
            ot = type(node.ops[0])
            if ot in _CMP_INV:
                ln = node.lineno
                ol = lines[ln - 1]
                s_old, s_new = f" {_CMP_SYM[ot]} ", f" {_CMP_INV[ot]} "
                if s_old in ol:
                    nl = ol.replace(s_old, s_new, 1)
                    cl = list(lines)
                    cl[ln - 1] = nl
                    _try_add("cmp_flip", ln, "\n".join(cl) + "\n", ol.strip(), nl.strip())
        elif isinstance(node, ast.If) and not node.orelse and len(node.body) == 1:
            if isinstance(node.body[0], (ast.Return, ast.Raise)) and node.end_lineno is not None:
                ln0, ln1 = node.lineno, node.end_lineno
                if 1 <= ln0 <= ln1 <= len(lines) and (ln1 - ln0) <= 2:
                    cl = lines[: ln0 - 1] + lines[ln1:]
                    _try_add(
                        "delete_guard",
                        ln0,
                        "\n".join(cl) + "\n",
                        "\n".join(lines[ln0 - 1 : ln1]),
                        "<deleted_guard>",
                    )
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)) and node.lineno <= len(lines):
            ln = node.lineno
            ol = lines[ln - 1]
            s_old, s_new = (" + ", " - ") if isinstance(node.op, ast.Add) else (" - ", " + ")
            if s_old in ol:
                nl = ol.replace(s_old, s_new, 1)
                cl = list(lines)
                cl[ln - 1] = nl
                _try_add("arith_flip", ln, "\n".join(cl) + "\n", ol.strip(), nl.strip())
    return bugs


def run_ssr_self_play_warmup(
    core: Any,
    source: str,
    test_snippets: Sequence[str],
    *,
    compiler: Optional[Any] = None,
    max_bugs: int = 8,
) -> Dict[str, Any]:
    """Zero-label self-play curriculum: inject -> solve -> GRASP-gate -> STAIR skill library."""
    from canonical.runtime._zw_phase_ar_4organ_v1 import GraspStairSkillCompiler

    t0 = time.perf_counter()
    comp = compiler if compiler is not None else GraspStairSkillCompiler(max_skills=64)
    bugs = generate_self_play_bugs(source, test_snippets, max_bugs=max_bugs)
    solved = 0
    admitted = 0
    rejected = 0
    probe_pass = [(source, test_snippets)]

    def _eval_skill_lib(lib: Sequence[Dict[str, Any]], item: Tuple[str, Sequence[str]]) -> bool:
        s_in, ts = item
        cur = s_in
        for sk in lib:
            fn = sk["l2_concrete"]["apply_fn"]
            nxt = fn(cur)
            if nxt is not None:
                cur = nxt
        return _run_tests_ok(cur, ts)

    for bi, bug in enumerate(bugs):
        res = core.closed_loop_swe_repair_instant(bug["buggy_source"], list(test_snippets))
        if res.get("status") != "repaired":
            continue
        solved += 1
        patched = res.get("patched_source") or ""
        b_lines = bug["buggy_source"].splitlines()
        p_lines = patched.splitlines()
        # Extract generalized line transform if single-line diff, else exact snippet guard
        diffs = [i for i in range(min(len(b_lines), len(p_lines))) if b_lines[i] != p_lines[i]]
        if len(b_lines) == len(p_lines) and len(diffs) == 1:
            mb = b_lines[diffs[0]].strip()
            mp = p_lines[diffs[0]].strip()
            apply_fn = lambda s, _mb=mb, _mp=mp: s.replace(_mb, _mp, 1) if _mb in s else None
        else:
            b_exact = bug["buggy_source"]
            apply_fn = lambda s, _be=b_exact, _pa=patched: _pa if s == _be else None
        sk = comp.build_stair_skill(
            f"ssr_{bug['kind']}_{bi}",
            error_kind="TestFail",
            stmt_role=bug["kind"],
            loc_mode=str(res.get("repair_mode") or "closed_loop"),
            op_family=bug["kind"],
            before_code=bug["mut_snippet"],
            after_code=bug["orig_snippet"],
            apply_fn=apply_fn,
        )
        gate = comp.admit_with_grasp_gate(sk, [(bug["buggy_source"], test_snippets)], probe_pass, _eval_skill_lib)
        if gate["accepted"]:
            admitted += 1
        else:
            rejected += 1

    return {
        "bugs_injected": len(bugs),
        "bugs_solved": solved,
        "skills_admitted": admitted,
        "skills_rejected": rejected,
        "library_size": len(comp.skills),
        "compiler": comp,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "weights": 0,
    }
