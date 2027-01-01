"""Extracted E-Stitch hierarchical & slotted compression helpers for `unified_zero_weight_core_v1`."""
from __future__ import annotations

import ast
import hashlib
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple



def _bind_core_symbols(core_ns: Dict[str, Any]) -> None:
    globals()['CompressionReport'] = core_ns['CompressionReport']
    globals()['LearnedMacro'] = core_ns['LearnedMacro']
    globals()['Term'] = core_ns['Term']
    globals()['_intersect_ha_trees'] = core_ns['_intersect_ha_trees']
    globals()['_match_linear_rec'] = core_ns['_match_linear_rec']
    globals()['_match_rec'] = core_ns['_match_rec']
    globals()['_pattern_is_linear'] = core_ns['_pattern_is_linear']
    globals()['_rewrite_with_macro'] = core_ns['_rewrite_with_macro']
    globals()['_term_mdl_bits'] = core_ns['_term_mdl_bits']
    globals()['anti_unify'] = core_ns['anti_unify']
    globals()['expand_term'] = core_ns['expand_term']
    globals()['is_var'] = core_ns['is_var']
    globals()['match_pattern'] = core_ns['match_pattern']
    globals()['term_depth'] = core_ns['term_depth']
    globals()['term_size'] = core_ns['term_size']

def _core_mod():
    from canonical.runtime import unified_zero_weight_core_v1 as m
    return m


def __getattr__(name: str) -> Any:
    return getattr(_core_mod(), name)


def _collapse_flat_sequences(
    terms: List[Term],
    macro_map: Dict[str, Term],
    seq_counter: List[int],
    min_window: int = 2,
) -> Tuple[List[Term], int]:
    """Lossless, bijective sequence/block anti-unification over tuple children.

    Groups contiguous `min_window`-element slices by their structural head signature,
    anti-unifies all occurrences into a parameterized tuple pattern with $0, $1, ...
    holes, records the exact pattern in `macro_map`, and replaces matches with
    `(@SEQ_k, arg_0, arg_1, ...)` so `expand_term` reconstructs the original AST bit-for-bit.
    """
    buckets: Dict[Tuple[Any, ...], List[Tuple[Term, ...]]] = {}

    def _collect(t: Term) -> None:
        if not isinstance(t, tuple) or len(t) <= 2:
            return
        head = t[0]
        children = t[1:]
        if len(children) >= min_window:
            for i in range(len(children) - min_window + 1):
                win = children[i : i + min_window]
                sig = (head, tuple(c[0] if isinstance(c, tuple) and c else c for c in win))
                b = buckets.setdefault(sig, [])
                if len(b) < 20:
                    b.append(win)
        for c in children:
            if isinstance(c, tuple):
                _collect(c)

    for root in terms:
        _collect(root)

    # Pick the single most frequent bucket with >= 3 occurrences and anti-unify it
    candidates = [(sig, wins) for sig, wins in buckets.items() if len(wins) >= 3]
    if not candidates:
        return terms, 0
    candidates.sort(key=lambda x: len(x[1]), reverse=True)

    chosen_sig, wins = candidates[0]
    pat: Term = ("__SEQ__", *wins[0])
    for w in wins[1:]:
        pat, _ = anti_unify(pat, ("__SEQ__", *w))
    # Count unique $i holes
    holes: set[str] = set()

    def _find_holes(x: Term) -> None:
        if is_var(x):
            assert isinstance(x, str)
            holes.add(x)
        elif isinstance(x, tuple):
            for c in x:
                _find_holes(c)

    _find_holes(pat)
    arity = len(holes)
    macro_name = f"@SEQ_{seq_counter[0]}"
    seq_counter[0] += 1
    macro_map[macro_name] = pat

    rewrites = 0

    def _rewrite(t: Term) -> Term:
        nonlocal rewrites
        if not isinstance(t, tuple) or len(t) <= 2:
            return t
        head = t[0]
        children = [_rewrite(c) if isinstance(c, tuple) else c for c in t[1:]]
        out: List[Term] = []
        i = 0
        n = len(children)
        while i < n:
            if i + min_window <= n:
                win = tuple(children[i : i + min_window])
                env = match_pattern(pat, ("__SEQ__", *win))
                if env is not None:
                    args = tuple(env[f"${k}"] for k in range(arity))
                    out.append((macro_name, *args))
                    rewrites += 1
                    i += min_window
                    continue
            out.append(children[i])
            i += 1
        return (head, *out)

    new_terms = [_rewrite(r) for r in terms]
    return new_terms, rewrites


def _vertical_spine_anti_unify(
    terms: List[Term],
    macro_map: Dict[str, Term],
    spine_counter: List[int],
    min_depth: int = 4,
    *,
    _state: Optional[Dict[str, Any]] = None,
    spine_prefix: str = "@V",
) -> Tuple[List[Term], int]:
    """Lossless vertical-spine anti-unification with branch-and-bound, `(head, arity)` index &
    version-tagged per-skeleton memoization (Phase AH1 — bit-exact output, skips unchanged buckets)."""
    def _collect_one(
        t: Term,
        hset: set[Any],
        haset: set[Tuple[Any, int]],
        tb: Dict[Tuple[Any, ...], List[Tuple[int, Term]]],
    ) -> int:
        _tuple = tuple
        _type = type
        _len = len
        _hadd = hset.add
        _haadd = haset.add
        _tbget = tb.get

        def _rec(nd: Term) -> int:
            ln = _len(nd)
            if ln <= 1:
                return 1
            head = nd[0]
            _hadd(head)
            _haadd((head, ln))
            max_cd = 0
            for i in range(1, ln):
                c = nd[i]
                cd = _rec(c) if _type(c) is _tuple else 1
                if cd > max_cd:
                    max_cd = cd
            d = 1 + max_cd
            if d >= min_depth:
                c1 = nd[1]
                t1 = c1[0] if (_type(c1) is _tuple and c1) else _type(c1)
                if ln == 2:
                    ctags: Tuple[Any, ...] = (t1,)
                elif ln == 3:
                    c2 = nd[2]
                    ctags = (t1, c2[0] if (_type(c2) is _tuple and c2) else _type(c2))
                else:
                    c2 = nd[2]
                    c3 = nd[3]
                    ctags = (
                        t1,
                        c2[0] if (_type(c2) is _tuple and c2) else _type(c2),
                        c3[0] if (_type(c3) is _tuple and c3) else _type(c3),
                    )
                skel2 = (head, ln - 1, ctags)
                b = _tbget(skel2)
                if b is None:
                    tb[skel2] = [(d, nd)]
                elif _len(b) < 16:
                    b.append((d, nd))
                elif d > b[-1][0]:
                    b[-1] = (d, nd)
            return d

        if _type(t) is not _tuple:
            return 1
        return _rec(t)

    if _state is not None and _state.get("init"):
        root_heads: List[set[Any]] = _state["root_heads"]
        root_ha: List[set[Tuple[Any, int]]] = _state["root_ha"]
        tree_tb: List[Dict[Tuple[Any, ...], List[Tuple[int, Term]]]] = _state["tree_tb"]
        skel_trees: Dict[Tuple[Any, ...], set[int]] = _state["skel_trees"]
        skel_depth_sum: Dict[Tuple[Any, ...], int] = _state["skel_depth_sum"]
        skel_item_cnt: Dict[Tuple[Any, ...], int] = _state["skel_item_cnt"]
        head_trees: Dict[Any, set[int]] = _state["head_trees"]
        ha_trees: Dict[Tuple[Any, int], set[int]] = _state["ha_trees"]
        skel_ver: Dict[Tuple[Any, ...], int] = _state["skel_ver"]
        skel_best: Dict[Tuple[Any, ...], Tuple[int, Optional[Tuple[int, Term, int]]]] = _state["skel_best"]
    else:
        root_heads = []
        root_ha = []
        tree_tb = []
        skel_trees = {}
        skel_depth_sum = {}
        skel_item_cnt = {}
        head_trees = {}
        ha_trees = {}
        skel_ver = {}
        skel_best = {}
        for ti, root in enumerate(terms):
            hs: set[Any] = set()
            has: set[Tuple[Any, int]] = set()
            tb: Dict[Tuple[Any, ...], List[Tuple[int, Term]]] = {}
            _collect_one(root, hs, has, tb)
            root_heads.append(hs)
            root_ha.append(has)
            tree_tb.append(tb)
            for sk, lst in tb.items():
                st = skel_trees.get(sk)
                if st is None:
                    skel_trees[sk] = {ti}
                else:
                    st.add(ti)
                skel_item_cnt[sk] = skel_item_cnt.get(sk, 0) + len(lst)
                skel_depth_sum[sk] = skel_depth_sum.get(sk, 0) + sum(dd for dd, _ in lst)
                skel_ver[sk] = 0
            for h in hs:
                ht = head_trees.get(h)
                if ht is None:
                    head_trees[h] = {ti}
                else:
                    ht.add(ti)
            for ha in has:
                hat = ha_trees.get(ha)
                if hat is None:
                    ha_trees[ha] = {ti}
                else:
                    hat.add(ti)
        if _state is not None:
            _state.update({
                "init": True,
                "root_heads": root_heads,
                "root_ha": root_ha,
                "tree_tb": tree_tb,
                "skel_trees": skel_trees,
                "skel_depth_sum": skel_depth_sum,
                "skel_item_cnt": skel_item_cnt,
                "head_trees": head_trees,
                "ha_trees": ha_trees,
                "skel_ver": skel_ver,
                "skel_best": skel_best,
            })

    cand_skels = [sk for sk, cnt in skel_item_cnt.items() if cnt >= 2]
    if not cand_skels:
        return terms, 0
    cand_skels.sort(key=lambda sk: skel_depth_sum[sk] * min(skel_item_cnt[sk], 28), reverse=True)

    best: Optional[Tuple[int, Term, int]] = None
    best_score = 0
    for sk in cand_skels[:24]:
        ver_now = skel_ver.get(sk, 0)
        cached = skel_best.get(sk)
        if cached is not None and cached[0] == ver_now:
            sk_cand = cached[1]
        else:
            raw_b: List[Tuple[int, Term]] = []
            for ti in skel_trees[sk]:
                raw_b.extend(tree_tb[ti][sk])
            raw_b.sort(key=lambda x: x[0], reverse=True)
            if len(raw_b) > 28:
                raw_b = raw_b[:28]
            b = [t for _, t in raw_b]
            nb = len(b)
            reps_lim = 4 if nb > 4 else nb
            sk_cand = None
            sk_best_sc = 0
            seen_vpats: set[Term] = set()
            for i in range(reps_lim):
                ri = b[i]
                j_end = i + 6 if (i + 6) < nb else nb
                for j in range(i + 1, j_end):
                    bj = b[j]
                    if ri == bj:
                        continue
                    pat, subst = anti_unify(ri, bj)
                    if type(pat) is not tuple or pat in seen_vpats:
                        continue
                    seen_vpats.add(pat)
                    p_depth = term_depth(pat)
                    arity = len(subst)
                    p_nodes = term_size(pat)
                    non_hole = p_nodes - arity
                    if p_depth < 2 or (p_depth == 2 and non_hole < 3) or non_hole < 2:
                        continue
                    if (non_hole - 1) * nb - p_nodes <= 0:
                        continue
                    w_pd = (p_depth * p_depth) * non_hole
                    if w_pd * nb <= sk_best_sc:
                        continue
                    min_h = max(2, p_nodes // (non_hole - 1) + 1, sk_best_sc // w_pd + 1)
                    # Phase AS1c: pat = anti_unify(ri, bj) ALWAYS matches b[i] and b[j] (exact skip!).
                    hits = 2
                    rem_after = nb - 2
                    if hits < min_h and _pattern_is_linear(pat):
                        for idx_it in range(nb):
                            if idx_it == i or idx_it == j:
                                continue
                            if hits + rem_after < min_h:
                                break
                            rem_after -= 1
                            if _match_linear_rec(pat, b[idx_it]):
                                hits += 1
                    elif _pattern_is_linear(pat):
                        for idx_it in range(nb):
                            if idx_it == i or idx_it == j:
                                continue
                            if _match_linear_rec(pat, b[idx_it]):
                                hits += 1
                    else:
                        for idx_it in range(nb):
                            if idx_it == i or idx_it == j:
                                continue
                            if hits + rem_after < min_h:
                                break
                            rem_after -= 1
                            if _match_rec(pat, b[idx_it], {}):
                                hits += 1
                    if hits < min_h:
                        continue
                    score = w_pd * hits
                    if score > sk_best_sc:
                        sk_best_sc = score
                        sk_cand = (score, pat, arity)
            skel_best[sk] = (ver_now, sk_cand)
        if sk_cand is not None and sk_cand[0] > best_score:
            best_score = sk_cand[0]
            best = sk_cand

    if best is None:
        return terms, 0

    _, pat, arity = best
    macro_name = f"{spine_prefix}{spine_counter[0]}"
    spine_counter[0] += 1
    macro_map[macro_name] = pat

    target_idxs = _intersect_ha_trees(pat, ha_trees, len(terms))
    changed: List[Tuple[int, Term]] = []
    total_hits = 0
    for ti in target_idxs:
        rw, hits = _rewrite_with_macro(terms[ti], pat, macro_name, arity)
        if hits:
            changed.append((ti, rw))
            total_hits += hits
    if total_hits < 2:
        macro_map.pop(macro_name, None)
        return terms, 0

    rewritten = terms if _state is not None else list(terms)
    for ti, rw in changed:
        rewritten[ti] = rw
        if _state is not None:
            for sk, lst in tree_tb[ti].items():
                skel_trees[sk].discard(ti)
                skel_ver[sk] = skel_ver.get(sk, 0) + 1
                nc = skel_item_cnt[sk] - len(lst)
                if nc > 0:
                    skel_item_cnt[sk] = nc
                    skel_depth_sum[sk] -= sum(dd for dd, _ in lst)
                else:
                    skel_item_cnt.pop(sk, None)
                    skel_depth_sum.pop(sk, None)
                    skel_best.pop(sk, None)
            for h in root_heads[ti]:
                head_trees[h].discard(ti)
            for ha in root_ha[ti]:
                ha_trees[ha].discard(ti)
            nhs: set[Any] = set()
            nhas: set[Tuple[Any, int]] = set()
            ntb: Dict[Tuple[Any, ...], List[Tuple[int, Term]]] = {}
            _collect_one(rw, nhs, nhas, ntb)
            root_heads[ti] = nhs
            root_ha[ti] = nhas
            tree_tb[ti] = ntb
            for sk, lst in ntb.items():
                st = skel_trees.get(sk)
                if st is None:
                    skel_trees[sk] = {ti}
                else:
                    st.add(ti)
                skel_item_cnt[sk] = skel_item_cnt.get(sk, 0) + len(lst)
                skel_depth_sum[sk] = skel_depth_sum.get(sk, 0) + sum(dd for dd, _ in lst)
                skel_ver[sk] = skel_ver.get(sk, 0) + 1
            for h in nhs:
                ht = head_trees.get(h)
                if ht is None:
                    head_trees[h] = {ti}
                else:
                    ht.add(ti)
            for ha in nhas:
                hat = ha_trees.get(ha)
                if hat is None:
                    ha_trees[ha] = {ti}
                else:
                    hat.add(ti)
    return rewritten, total_hits


def _collect_subterms_single_pass(
    root: Term,
    min_size: int,
    exact_counts: Counter[Term],
    buckets: Dict[Tuple[Any, ...], List[Term]],
    max_bucket: int = 20,
    heads: Optional[set[Any]] = None,
    size_map: Optional[Dict[Term, int]] = None,
    head_arities: Optional[set[Tuple[Any, int]]] = None,
) -> int:
    """Single-pass bottom-up subterm collector recording sizes, head symbols & `(head, arity)`.
    Phase AL1: tight 1-arg inner walker + unrolled 1..4-child skeleton tuples (zero listcomps)."""
    if type(root) is not tuple or not root:
        return 1
    _tuple = tuple
    _type = type
    _len = len
    _hadd = heads.add if heads is not None else None
    _haadd = head_arities.add if head_arities is not None else None
    _bget = buckets.get
    _ec = exact_counts
    _ecget = exact_counts.get
    _smap = size_map

    def _walk(nd: Term) -> int:
        ln = _len(nd)
        if ln == 0:
            return 1
        head = nd[0]
        if _hadd is not None:
            _hadd(head)
        if _haadd is not None:
            _haadd((head, ln))
        sz = 1
        for i in range(1, ln):
            c = nd[i]
            if _type(c) is _tuple:
                sz += _walk(c)
            else:
                sz += 1
        if sz >= min_size:
            prev_c = _ecget(nd)
            _ec[nd] = 1 if prev_c is None else prev_c + 1
            if _smap is not None:
                _smap[nd] = sz
            if ln == 1:
                ctags: Tuple[Any, ...] = ()
            elif ln == 2:
                c1 = nd[1]
                ctags = (c1[0] if (_type(c1) is _tuple and c1) else _type(c1),)
            elif ln == 3:
                c1, c2 = nd[1], nd[2]
                ctags = (
                    c1[0] if (_type(c1) is _tuple and c1) else _type(c1),
                    c2[0] if (_type(c2) is _tuple and c2) else _type(c2),
                )
            elif ln == 4:
                c1, c2, c3 = nd[1], nd[2], nd[3]
                ctags = (
                    c1[0] if (_type(c1) is _tuple and c1) else _type(c1),
                    c2[0] if (_type(c2) is _tuple and c2) else _type(c2),
                    c3[0] if (_type(c3) is _tuple and c3) else _type(c3),
                )
            else:
                c1, c2, c3, c4 = nd[1], nd[2], nd[3], nd[4]
                ctags = (
                    c1[0] if (_type(c1) is _tuple and c1) else _type(c1),
                    c2[0] if (_type(c2) is _tuple and c2) else _type(c2),
                    c3[0] if (_type(c3) is _tuple and c3) else _type(c3),
                    c4[0] if (_type(c4) is _tuple and c4) else _type(c4),
                )
            skel = (head, ln - 1, ctags)
            b = _bget(skel)
            if b is None:
                buckets[skel] = [nd]
            elif _len(b) < max_bucket:
                b.append(nd)
        return sz

    return _walk(root)


def _joint_mdl_grammar_postpass(
    current: List[Term],
    macro_map: Dict[str, Term],
    spine_prefix: str,
    macro_prefix: str,
    orig_terms: Sequence[Term],
) -> Tuple[List[Term], Dict[str, Term]]:
    """Strict two-part MDL joint grammar post-pass over (corpus + macro_map).

    Combines batched exact frequent-subtree folding, constant-argument specialization,
    joint parent-child digram folding, post-digram cross-tree anti-unification, and
    negative-MDL macro pruning. Every step is gated on strict two-part MDL decrease
    and 100% lossless `expand_term` round-trip equality.
    """
    cur = list(current)
    mm = dict(macro_map)

    def _mdl_cost(c_list: List[Term], m_map: Dict[str, Term]) -> int:
        return sum(term_size(t) for t in c_list) + sum(
            term_size(p)
            for k, p in m_map.items()
            if k.startswith(spine_prefix) or k.startswith(macro_prefix)
        )

    v_idx = (
        max(
            [
                int(k[len(spine_prefix) :])
                for k in mm
                if k.startswith(spine_prefix) and k[len(spine_prefix) :].isdigit()
            ]
            + [-1]
        )
        + 1
    )

    def _canon_var_pat(t: Term) -> Tuple[Term, Tuple[str, ...]]:
        vmap: Dict[str, str] = {}
        ordered: List[str] = []

        def _c(x: Any) -> Any:
            if type(x) is str and x.startswith("$"):
                if x not in vmap:
                    vmap[x] = f"${len(ordered)}"
                    ordered.append(x)
                return vmap[x]
            if type(x) is not tuple or not x:
                return x
            return (x[0], *(_c(ch) for ch in x[1:]))

        return _c(t), tuple(ordered)

    def _batch_exact_cspec_digram(
        cur_in: List[Term], mm_in: Dict[str, Term], v0: int, rounds: int
    ) -> Tuple[List[Term], Dict[str, Term], int]:
        c_cur, c_mm, vi = cur_in, mm_in, v0
        for _ in range(rounds):
            exact: Counter[Term] = Counter()
            alpha_sub: Counter[Term] = Counter()
            const_spec: Counter[Tuple[Any, int, int, Any]] = Counter()
            digrams: Counter[Tuple[Any, int, int, Any, int]] = Counter()
            sz_cache: Dict[Term, int] = {}

            def _walk(t: Term, in_mm: bool = False) -> None:
                if type(t) is not tuple or not t:
                    return
                sz = term_size(t)
                sz_cache[t] = sz
                if sz >= 2 and "$" not in repr(t):
                    exact[t] += 1
                elif in_mm and sz >= 3:
                    cp, ov = _canon_var_pat(t)
                    if ov and (sz - len(ov)) >= 2:
                        alpha_sub[cp] += 1
                pa = len(t) - 1
                ph = t[0]
                for ci in range(1, len(t)):
                    ch = t[ci]
                    if type(ch) is not tuple:
                        if pa >= 1 and not (type(ch) is str and ch.startswith("$")):
                            const_spec[(ph, pa, ci, ch)] += 1
                    elif len(ch) == 1:
                        const_spec[(ph, pa, ci, ch)] += 1
                    else:
                        ca = len(ch) - 1
                        if pa <= 24 and ca <= 24:
                            digrams[(ph, pa, ci, ch[0], ca)] += 1
                        _walk(ch, in_mm)

            for r in c_cur:
                _walk(r, False)
            for p_m in c_mm.values():
                _walk(p_m, True)

            cands: List[Tuple[int, str, Any, Any]] = []
            for sub, fr in exact.items():
                s = sz_cache[sub]
                g = (s - 1) * fr - s
                if g > 0:
                    cands.append((g, "exact", sub, sub[0]))
            for cp, fr in alpha_sub.items():
                s = term_size(cp)
                ar = len({x for x in repr(cp).split("'") if x.startswith("$")})
                g = fr * (s - ar - 1) - s
                if g > 0:
                    cands.append((g, "alpha", cp, cp[0]))
            for k_cs, fr in const_spec.items():
                ph, pa, ci, cv = k_cs
                g = fr - (1 + pa + (1 if type(cv) is tuple else 0))
                if g > 0:
                    cands.append((g, "cspec", k_cs, ph))
            for k_dg, fr in digrams.items():
                ph, pa, ci, ch, ca = k_dg
                g = fr - (pa + ca + 1)
                if g > 0:
                    cands.append((g, "digram", k_dg, ph))
            if not cands:
                break
            cands.sort(key=lambda x: x[0], reverse=True)
            used_heads: set[Any] = set()
            batch: List[Tuple[str, Any]] = []
            for _, kd, ky, hd in cands:
                if hd in used_heads:
                    continue
                if kd == "digram" and ky[3] in used_heads:
                    continue
                used_heads.add(hd)
                if kd == "digram":
                    used_heads.add(ky[3])
                batch.append((kd, ky))
                if len(batch) >= 16:
                    break
            applied = 0
            for best_kind, best_key in batch:
                mn = f"{spine_prefix}{vi}"
                vi += 1
                if best_kind == "exact":
                    pat = best_key

                    def _rw_e(t: Term) -> Term:
                        if t == pat:
                            return (mn,)
                        if type(t) is not tuple or len(t) <= 1:
                            return t
                        return (t[0], *(_rw_e(c) if type(c) is tuple else c for c in t[1:]))

                    nxt = [_rw_e(r) for r in c_cur]
                    mm_try = {kk: _rw_e(vv) for kk, vv in c_mm.items()}
                elif best_kind == "alpha":
                    pat = best_key
                    ar = len({x for x in repr(pat).split("'") if x.startswith("$")})

                    def _rw_a(t: Term) -> Term:
                        if type(t) is not tuple or len(t) <= 1:
                            return t
                        nt = (t[0], *(_rw_a(c) if type(c) is tuple else c for c in t[1:]))
                        cp, ov = _canon_var_pat(nt)
                        if cp == pat and len(ov) == ar:
                            return (mn, *ov)
                        return nt

                    nxt = list(c_cur)
                    mm_try = {kk: _rw_a(vv) for kk, vv in c_mm.items()}
                elif best_kind == "cspec":
                    ph, pa, ci, cv = best_key
                    hi = 0
                    pargs: List[Any] = []
                    for i in range(1, pa + 1):
                        if i == ci:
                            pargs.append(cv)
                        else:
                            pargs.append(f"${hi}")
                            hi += 1
                    pat = (ph, *pargs)

                    def _rw_c(t: Term) -> Term:
                        if type(t) is not tuple or len(t) <= 1:
                            return t
                        nt = (t[0], *(_rw_c(c) if type(c) is tuple else c for c in t[1:]))
                        if nt[0] == ph and len(nt) - 1 == pa and nt[ci] == cv:
                            return (mn, *(nt[i] for i in range(1, pa + 1) if i != ci))
                        return nt

                    nxt = [_rw_c(r) for r in c_cur]
                    mm_try = {kk: _rw_c(vv) for kk, vv in c_mm.items()}
                else:
                    ph, pa, ci, ch, ca = best_key
                    hi = 0
                    pargs = []
                    for i in range(1, pa + 1):
                        if i == ci:
                            pargs.append((ch, *(f"${hi + j}" for j in range(ca))))
                            hi += ca
                        else:
                            pargs.append(f"${hi}")
                            hi += 1
                    pat = (ph, *pargs)

                    def _rw_d(t: Term) -> Term:
                        if type(t) is not tuple or len(t) <= 1:
                            return t
                        nt = (t[0], *(_rw_d(c) if type(c) is tuple else c for c in t[1:]))
                        if nt[0] == ph and len(nt) - 1 == pa:
                            c = nt[ci]
                            if type(c) is tuple and c and c[0] == ch and len(c) - 1 == ca:
                                fl: List[Any] = []
                                for i in range(1, pa + 1):
                                    if i == ci:
                                        fl.extend(c[1:])
                                    else:
                                        fl.append(nt[i])
                                return (mn, *fl)
                        return nt

                    nxt = [_rw_d(r) for r in c_cur]
                    mm_try = {kk: _rw_d(vv) for kk, vv in c_mm.items()}
                mm_try[mn] = pat
                if _mdl_cost(nxt, mm_try) < _mdl_cost(c_cur, c_mm):
                    c_cur, c_mm = nxt, mm_try
                    applied += 1
            if applied == 0:
                break
        return c_cur, c_mm, vi

    def _fold_cons_cascade(
        c_list: List[Term], m_map: Dict[str, Term], v0: int
    ) -> Tuple[List[Term], Dict[str, Term], int]:
        def _chain(t: Term) -> Tuple[List[Term], Any]:
            el: List[Term] = []
            c: Any = t
            while type(c) is tuple and len(c) == 3 and c[0] == "Cons":
                el.append(c[1])
                c = c[2]
            return el, c

        len_nil: Counter[int] = Counter()

        def _scan(t: Term) -> None:
            if type(t) is not tuple or not t:
                return
            if t[0] == "Cons" and len(t) == 3:
                el, tail = _chain(t)
                if tail == ("Nil",) and 2 <= len(el) <= 20:
                    len_nil[len(el)] += 1
                    for e in el:
                        if type(e) is tuple:
                            _scan(e)
                    return
            for c in t[1:]:
                if type(c) is tuple:
                    _scan(c)

        for r in c_list:
            _scan(r)
        for v in m_map.values():
            _scan(v)
        if not len_nil:
            return c_list, m_map, v0
        mm_n = dict(m_map)
        lmap: Dict[int, str] = {}
        prev_mn: Optional[str] = None
        vi_n = v0
        max_l = max(len_nil)
        for l_len in range(2, min(max_l, 20) + 1):
            if sum(v for k, v in len_nil.items() if k >= l_len) >= 2:
                mn = f"{spine_prefix}{vi_n}"
                vi_n += 1
                if prev_mn is None:
                    mm_n[mn] = ("Cons", "$0", ("Cons", "$1", ("Nil",)))
                else:
                    mm_n[mn] = ("Cons", "$0", (prev_mn, *(f"${i}" for i in range(1, l_len))))
                lmap[l_len] = mn
                prev_mn = mn
        if not lmap:
            return c_list, m_map, v0

        def _rw_c(t: Term) -> Term:
            if type(t) is not tuple or not t:
                return t
            if t[0] == "Cons" and len(t) == 3:
                el, tail = _chain(t)
                if tail == ("Nil",) and len(el) in lmap:
                    return (lmap[len(el)], *(_rw_c(e) if type(e) is tuple else e for e in el))
            return (t[0], *(_rw_c(c) if type(c) is tuple else c for c in t[1:]))

        nxt_c = [_rw_c(r) for r in c_list]
        mm_try = {k: (v if k not in m_map else _rw_c(v)) for k, v in mm_n.items()}
        if _mdl_cost(nxt_c, mm_try) < _mdl_cost(c_list, m_map):
            c_list, m_map, v0 = nxt_c, mm_try, vi_n

        # Open-tail Cons(a, Cons(b, tail)) pair-step folding across remaining chains
        open_cnt = 0
        def _count_open(t: Term) -> None:
            nonlocal open_cnt
            if type(t) is not tuple or not t:
                return
            if t[0] == "Cons" and len(t) == 3 and type(t[2]) is tuple and len(t[2]) == 3 and t[2][0] == "Cons":
                open_cnt += 1
                _count_open(t[1])
                _count_open(t[2][1])
                _count_open(t[2][2])
                return
            for c in t[1:]:
                if type(c) is tuple:
                    _count_open(c)
        for r in c_list:
            _count_open(r)
        for v in m_map.values():
            _count_open(v)
        if open_cnt >= 4:
            mn_op = f"{spine_prefix}{v0}"
            mm_op = dict(m_map)
            mm_op[mn_op] = ("Cons", "$0", ("Cons", "$1", "$2"))
            def _rw_op(t: Term) -> Term:
                if type(t) is not tuple or not t:
                    return t
                if t[0] == "Cons" and len(t) == 3 and type(t[2]) is tuple and len(t[2]) == 3 and t[2][0] == "Cons":
                    return (mn_op, _rw_op(t[1]), _rw_op(t[2][1]), _rw_op(t[2][2]))
                return (t[0], *(_rw_op(c) if type(c) is tuple else c for c in t[1:]))
            nxt_op = [_rw_op(r) for r in c_list]
            mm_op_try = {k: (v if k not in m_map else _rw_op(v)) for k, v in mm_op.items()}
            if _mdl_cost(nxt_op, mm_op_try) < _mdl_cost(c_list, m_map):
                return nxt_op, mm_op_try, v0 + 1
        return c_list, m_map, v0

    cur, mm, v_idx = _fold_cons_cascade(cur, mm, v_idx)
    cur, mm, v_idx = _batch_exact_cspec_digram(cur, mm, v_idx, 36)

    # Cross-tree post-digram anti-unification (frequency-sorted top reps)
    for _ in range(18):
        buckets: Dict[Tuple[Any, int], List[Term]] = {}
        for r in cur:
            per_tree: Counter[Tuple[Any, int]] = Counter()

            def _col_au(t: Term) -> None:
                if type(t) is not tuple or len(t) <= 1:
                    return
                if term_size(t) >= 3:
                    sk = (t[0], len(t))
                    if per_tree[sk] < 8:
                        b = buckets.setdefault(sk, [])
                        if len(b) < 96:
                            b.append(t)
                            per_tree[sk] += 1
                for c in t[1:]:
                    if type(c) is tuple:
                        _col_au(c)

            _col_au(r)
        au_cands: List[Tuple[int, Term, int]] = []
        for _, b in sorted(buckets.items(), key=lambda kv: len(kv[1]), reverse=True)[:48]:
            if len(b) < 2:
                continue
            cnt_b = Counter(b)
            reps = [u for u, _ in cnt_b.most_common(12)]
            best_b: Optional[Tuple[int, Term, int]] = None
            seen_p: set[Term] = set()
            for i in range(len(reps)):
                for j in range(i + 1, len(reps)):
                    pat, subst = anti_unify(reps[i], reps[j])
                    if type(pat) is not tuple or pat in seen_p:
                        continue
                    seen_p.add(pat)
                    ar = len(subst)
                    psz = term_size(pat)
                    p_nonhole = psz - ar
                    if p_nonhole < 2:
                        continue
                    hits = sum(cnt_b[u] for u in cnt_b if match_pattern(pat, u) is not None)
                    if hits < 2:
                        continue
                    g = hits * (p_nonhole - 1) - psz
                    if g >= 2 and (best_b is None or g > best_b[0]):
                        best_b = (g, pat, ar)
            if best_b is not None:
                au_cands.append(best_b)
        if not au_cands:
            break
        au_cands.sort(key=lambda x: x[0], reverse=True)
        applied = 0
        for _, best_pat, best_ar in au_cands[:8]:
            mn = f"{spine_prefix}{v_idx}"
            v_idx += 1

            def _rw_au(t: Term) -> Term:
                if type(t) is not tuple or len(t) <= 1:
                    return t
                nt = (t[0], *(_rw_au(c) if type(c) is tuple else c for c in t[1:]))
                m = match_pattern(best_pat, nt)
                if m is not None:
                    return (mn, *(m[f"${k}"] for k in range(best_ar)))
                return nt

            nxt = [_rw_au(r) for r in cur]
            mm_try = dict(mm)
            mm_try[mn] = best_pat
            if _mdl_cost(nxt, mm_try) < _mdl_cost(cur, mm):
                cur, mm = nxt, mm_try
                applied += 1
        if applied == 0:
            break

    cur, mm, v_idx = _batch_exact_cspec_digram(cur, mm, v_idx, 32)
    cur, mm, v_idx = _fold_cons_cascade(cur, mm, v_idx)

    # Sweep residual ground exact subterms across cur + mm (size >= 2, gain > 0)
    for _ in range(8):
        g_cnt: Counter[Term] = Counter()
        for t_all in cur + list(mm.values()):
            def _scan_g(x: Term) -> None:
                if type(x) is not tuple or not x:
                    return
                if term_size(x) >= 2 and "$" not in repr(x):
                    g_cnt[x] += 1
                for ch in x[1:]:
                    if type(ch) is tuple:
                        _scan_g(ch)

            _scan_g(t_all)
        g_cands = sorted(
            [((term_size(k) - 1) * v - term_size(k), k) for k, v in g_cnt.items() if (term_size(k) - 1) * v - term_size(k) > 0],
            key=lambda x: -x[0],
        )
        if not g_cands:
            break
        chosen_g: Dict[Term, str] = {}
        for _, pat_g in g_cands[:32]:
            rp_g = repr(pat_g)
            if any(rp_g in repr(p) or repr(p) in rp_g for p in chosen_g):
                continue
            chosen_g[pat_g] = f"{spine_prefix}{v_idx}"
            v_idx += 1
        if not chosen_g:
            break

        def _rw_g(t: Term) -> Term:
            if t in chosen_g:
                return (chosen_g[t],)
            if type(t) is not tuple or len(t) <= 1:
                return t
            return (t[0], *(_rw_g(c) if type(c) is tuple else c for c in t[1:]))

        nxt_g = [_rw_g(r) for r in cur]
        mm_g = {k: _rw_g(v) for k, v in mm.items()}
        for pat_g, mn_g in chosen_g.items():
            mm_g[mn_g] = pat_g
        if _mdl_cost(nxt_g, mm_g) < _mdl_cost(cur, mm):
            cur, mm = nxt_g, mm_g
        else:
            break

    # Prune negative-MDL @V rules
    for _ in range(3):
        uses: Counter[str] = Counter()

        def _cu(t: Term) -> None:
            if type(t) is not tuple or not t:
                return
            if type(t[0]) is str and (t[0].startswith(spine_prefix) or t[0].startswith(macro_prefix)):
                uses[t[0]] += 1
            for c in t[1:]:
                if type(c) is tuple:
                    _cu(c)

        for r in cur:
            _cu(r)
        for p_m in mm.values():
            _cu(p_m)
        drop: Dict[str, Term] = {}
        for k, p in mm.items():
            if not (k.startswith(spine_prefix) or k.startswith(macro_prefix)):
                continue
            u = uses[k]
            psz = term_size(p)
            ar = len({x for x in repr(p).split("'") if x.startswith("$")})
            if u * (psz - 1 - ar) <= psz:
                drop[k] = p
        if not drop:
            break
        mm_keep = {k: v for k, v in mm.items() if k not in drop}
        cur_try = [expand_term(r, drop) for r in cur]
        mm_try = {k: expand_term(v, drop) for k, v in mm_keep.items()}
        if _mdl_cost(cur_try, mm_try) <= _mdl_cost(cur, mm):
            cur, mm = cur_try, mm_try
        else:
            break

    if _mdl_cost(cur, mm) < _mdl_cost(current, macro_map) and all(
        expand_term(c, mm) == o for o, c in zip(orig_terms, cur)
    ):
        return cur, mm
    return current, macro_map


def estitch_compress_corpus(
    terms: Sequence[Term],
    max_macros: int = 32,
    min_pattern_nodes: int = 3,
    min_occurrences: int = 2,
    *,
    max_spine_rounds: int = 120,
    macro_prefix: str = "@M",
    spine_prefix: str = "@V",
    out_macro_map: Optional[Dict[str, Term]] = None,
) -> Tuple[List[Term], CompressionReport]:
    """Discover compressive parameterized abstractions across ANY corpus of term trees.

    Phase O0++ incremental index: collects subterms ONCE per tree, maintains incremental
    global `exact_counts` + skeleton counts + head-symbol sets, and on each rewrite round
    ONLY rewrites & re-indexes trees that actually contain `best_pat`'s root head symbol.
    Preserves exact lossless reconstruction & MDL accounting with 5-10x less tree walking.
    """
    t0 = time.perf_counter()
    current = list(terms)
    n_trees = len(current)
    mean_depth_before = (
        sum(term_depth(t) for t in current) / n_trees if n_trees else 0.0
    )
    mdl_before = _term_mdl_bits(current)

    # Phase AT1a: C99 hash-consed flat term arena fast path (bit-exact S1+S2+S3 parity).
    _c99_used = False
    _c99_res = None
    _c99_macros = min(max_macros, 8) if (max_spine_rounds > 0 and n_trees >= 4 and max_macros > 8) else max_macros
    if n_trees > 0 and macro_prefix == "@M" and spine_prefix == "@V":
        try:
            from canonical.runtime._zw_accel import estitch_arena_compress_fast
            _c99_res = estitch_arena_compress_fast(
                current,
                max_macros=_c99_macros,
                min_pattern_nodes=min_pattern_nodes,
                min_occurrences=min_occurrences,
                max_spine_rounds=max_spine_rounds,
            )
        except Exception:
            _c99_res = None
    elif n_trees > 0:
        try:
            from canonical.runtime._zw_accel import estitch_arena_compress_fast
            _raw_c99 = estitch_arena_compress_fast(
                current,
                max_macros=_c99_macros,
                min_pattern_nodes=min_pattern_nodes,
                min_occurrences=min_occurrences,
                max_spine_rounds=max_spine_rounds,
            )
            if _raw_c99 is not None:
                _c_cur, _c_mt, _c_mm = _raw_c99
                _remap: Dict[str, str] = {}
                for _k in _c_mm:
                    if _k.startswith("@C"):
                        _remap[_k] = f"{macro_prefix}{_k[2:]}"
                    elif _k.startswith("@V"):
                        _remap[_k] = f"{spine_prefix}{_k[2:]}"
                def _rn(nd: Any) -> Any:
                    if type(nd) is tuple and nd:
                        _hd = _remap.get(nd[0], nd[0]) if type(nd[0]) is str else nd[0]
                        return (_hd,) + tuple(_rn(x) for x in nd[1:])
                    return nd
                _c_cur = [_rn(t) for t in _c_cur]
                _c_mm = {_remap.get(k, k): _rn(v) for k, v in _c_mm.items()}
                _c_mt = [(_remap.get(mn, mn), _rn(mp), mar, mocc, msav) for (mn, mp, mar, mocc, msav) in _c_mt]
                _c99_res = (_c_cur, _c_mt, _c_mm)
        except Exception:
            _c99_res = None
    if _c99_res is not None:
        current, _m_tuples, macro_map = _c99_res
        total_before = sum(term_size(t) for t in terms)
        learned: List[LearnedMacro] = [
            LearnedMacro(
                name=_mn,
                pattern=_mp,
                arity=_mar,
                occurrences=_mocc,
                pattern_nodes=term_size(_mp),
                net_nodes_saved=_msav,
                digest=hashlib.sha256(repr(_mp).encode("utf-8")).hexdigest()[:16],
            )
            for (_mn, _mp, _mar, _mocc, _msav) in _m_tuples
        ]
        # Verify 100% bit-for-bit lossless reconstruction on every compressed term
        _rt_ok = True
        for orig, comp in zip(terms, current):
            if expand_term(comp, macro_map) != orig:
                _rt_ok = False
                break
        if _rt_ok:
            _c99_used = True
        else:
            current = list(terms)

    if _c99_used:
        if max_spine_rounds > 0 and total_before >= 2000:
            current, macro_map = _joint_mdl_grammar_postpass(
                current, macro_map, spine_prefix, macro_prefix, terms
            )
            learned = [
                LearnedMacro(
                    name=m.name,
                    pattern=macro_map.get(m.name, m.pattern),
                    arity=m.arity,
                    occurrences=m.occurrences,
                    pattern_nodes=term_size(macro_map.get(m.name, m.pattern)),
                    net_nodes_saved=m.net_nodes_saved,
                    digest=m.digest,
                )
                for m in learned
            ]
        if out_macro_map is not None:
            out_macro_map.update(macro_map)
        total_after = sum(term_size(t) for t in current)
        dict_nodes = sum(term_size(p) for k, p in macro_map.items() if k.startswith(macro_prefix))
        spine_dict_nodes = sum(term_size(p) for k, p in macro_map.items() if k.startswith(spine_prefix))
        true_mdl_nodes = total_after + dict_nodes + spine_dict_nodes
        true_mdl_ratio = total_before / true_mdl_nodes if true_mdl_nodes > 0 else 1.0
        lib_nodes = sum(term_size(p) for p in macro_map.values())
        mdl_after = _term_mdl_bits(current, macro_map)
        mean_depth_after = (
            sum(term_depth(t) for t in current) / len(current) if current else 0.0
        )
        depth_k = (
            mean_depth_before / mean_depth_after if mean_depth_after > 0 else 1.0
        )
        node_ratio = total_before / total_after if total_after > 0 else 1.0
        mdl_ratio = mdl_before / mdl_after if mdl_after > 0 else 1.0
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return current, CompressionReport(
            corpus_size=len(terms),
            total_nodes_before=total_before,
            total_nodes_after=total_after,
            mean_depth_before=round(mean_depth_before, 3),
            mean_depth_after=round(mean_depth_after, 3),
            depth_collapse_k=round(depth_k, 3),
            node_compression_ratio=round(node_ratio, 3),
            macros_learned=learned,
            dictionary_nodes=dict_nodes,
            spine_dictionary_nodes=spine_dict_nodes,
            true_mdl_nodes_after=true_mdl_nodes,
            true_mdl_compression_ratio=round(true_mdl_ratio, 3),
            elapsed_ms=round(elapsed_ms, 2),
            raw_ast_nodes_before=total_before,
            raw_ast_nodes_after=total_after,
            raw_ast_mean_depth_before=round(mean_depth_before, 3),
            raw_ast_mean_depth_after=round(mean_depth_after, 3),
            raw_ast_depth_collapse_k=round(depth_k, 3),
            raw_ast_node_compression_ratio=round(node_ratio, 3),
            library_definition_nodes=lib_nodes,
            mdl_bits_before=mdl_before,
            mdl_bits_after=mdl_after,
            mdl_compression_ratio=round(mdl_ratio, 3),
            metric_mode="direct_term_and_mdl",
        )

    size_map: Dict[Term, int] = {}
    tree_sizes: List[int] = [0] * n_trees
    tree_counts: List[Counter[Term]] = []
    tree_buckets: List[Dict[Tuple[Any, ...], List[Term]]] = []
    tree_heads: List[set[Any]] = []
    tree_ha: List[set[Tuple[Any, int]]] = []
    exact_counts: Counter[Term] = Counter()
    skel_counts: Counter[Tuple[Any, ...]] = Counter()
    skel_trees: Dict[Tuple[Any, ...], set[int]] = {}
    head_trees: Dict[Any, set[int]] = {}
    ha_trees_m: Dict[Tuple[Any, int], set[int]] = {}
    m_skel_ver: Dict[Tuple[Any, ...], int] = {}
    m_skel_cache: Dict[Tuple[Any, ...], Tuple[int, List[Tuple[int, int, Term, int]]]] = {}

    def _index_tree(
        ti: int, node: Term
    ) -> Tuple[int, Dict[Term, int], Dict[Tuple[Any, ...], List[Term]], set[Any], set[Tuple[Any, int]]]:
        tc: Dict[Term, int] = {}
        tb: Dict[Tuple[Any, ...], List[Term]] = {}
        th: set[Any] = set()
        tha: set[Tuple[Any, int]] = set()
        sz = _collect_subterms_single_pass(node, min_pattern_nodes, tc, tb, 20, th, size_map, tha)
        return sz, tc, tb, th, tha

    for ti, root in enumerate(current):
        sz, tc, tb, th, tha = _index_tree(ti, root)
        tree_sizes[ti] = sz
        tree_counts.append(tc)
        tree_buckets.append(tb)
        tree_heads.append(th)
        tree_ha.append(tha)
        exact_counts.update(tc)
        for sk, lst in tb.items():
            skel_counts[sk] += len(lst)
            st_s = skel_trees.get(sk)
            if st_s is None:
                skel_trees[sk] = {ti}
            else:
                st_s.add(ti)
            m_skel_ver[sk] = 0
        for h in th:
            ht_s = head_trees.get(h)
            if ht_s is None:
                head_trees[h] = {ti}
            else:
                ht_s.add(ti)
        for ha in tha:
            hat_s = ha_trees_m.get(ha)
            if hat_s is None:
                ha_trees_m[ha] = {ti}
            else:
                hat_s.add(ti)

    total_before = sum(tree_sizes)
    learned: List[LearnedMacro] = []
    cur_total = total_before
    # Phase AM1: incremental non-singleton subterm index (avoids scanning ~95% singletons 48x)
    multi_counts: Dict[Term, int] = {sub: fr for sub, fr in exact_counts.items() if fr >= min_occurrences}
    import heapq as _hq_est

    for step in range(max_macros):
        candidates: List[Tuple[int, int, Term, int]] = []
        seen_patterns: set[Term] = set()

        top_exact = _hq_est.nlargest(32, multi_counts.items(), key=lambda kv: kv[1])
        for sub, freq in top_exact:
            p_nodes = size_map.get(sub)
            if p_nodes is None:
                p_nodes = term_size(sub)
                size_map[sub] = p_nodes
            gain = (p_nodes - 1) * freq - p_nodes
            if gain > 0 and sub not in seen_patterns:
                seen_patterns.add(sub)
                candidates.append((gain, 0, sub, p_nodes))

        for sk, sk_cnt in skel_counts.most_common(22):
            if sk_cnt < min_occurrences:
                break
            sv_now = m_skel_ver.get(sk, 0)
            sc = m_skel_cache.get(sk)
            if sc is not None and sc[0] == sv_now:
                sk_list = sc[1]
            else:
                b: List[Term] = []
                for ti in sorted(skel_trees.get(sk, ())):
                    lst = tree_buckets[ti].get(sk)
                    if lst:
                        need = 20 - len(b)
                        b.extend(lst[:need])
                        if len(b) >= 20:
                            break
                sk_list = []
                if len(b) >= min_occurrences:
                    sk_seen: set[Term] = set()
                    reps = b[:3]
                    for i in range(len(reps)):
                        for j in range(i + 1, min(len(b), i + 5)):
                            if reps[i] == b[j]:
                                continue
                            pat, subst = anti_unify(reps[i], b[j])
                            if type(pat) is not tuple or pat in sk_seen:
                                continue
                            arity = len(subst)
                            p_nodes = size_map.get(pat)
                            if p_nodes is None:
                                p_nodes = term_size(pat)
                                size_map[pat] = p_nodes
                            if p_nodes < min_pattern_nodes or arity > max(8, p_nodes - 2):
                                continue
                            non_hole = p_nodes - arity
                            if _pattern_is_linear(pat):
                                hits = 0
                                for item in b:
                                    if _match_linear_rec(pat, item):
                                        hits += 1
                            else:
                                hits = 0
                                for item in b:
                                    if _match_rec(pat, item, {}):
                                        hits += 1
                            if hits < min_occurrences:
                                continue
                            p_depth = term_depth(pat)
                            gain = ((non_hole - 1) * hits - p_nodes) * max(1, p_depth - 1)
                            if gain > 0:
                                sk_seen.add(pat)
                                sk_list.append((gain, arity, pat, p_nodes))
                m_skel_cache[sk] = (sv_now, sk_list)
            for item_c in sk_list:
                pat_c = item_c[2]
                if pat_c not in seen_patterns:
                    seen_patterns.add(pat_c)
                    candidates.append(item_c)

        if not candidates:
            break

        candidates.sort(key=lambda x: x[0], reverse=True)
        _, arity, best_pat, p_nodes = candidates[0]
        macro_name = f"{macro_prefix}{step}"

        target_idxs = _intersect_ha_trees(best_pat, ha_trees_m, n_trees)
        if arity == 0:
            target_idxs = [ti for ti in target_idxs if best_pat in tree_counts[ti]]
        updates: List[Tuple[int, Term]] = []
        total_hits = 0
        for ti in target_idxs:
            rw, hits = _rewrite_with_macro(current[ti], best_pat, macro_name, arity)
            if hits:
                updates.append((ti, rw))
                total_hits += hits

        if total_hits < min_occurrences:
            break

        new_indexed = [(ti, rw, *_index_tree(ti, rw)) for ti, rw in updates]
        delta_sz = sum(nsz - tree_sizes[ti] for ti, _rw, nsz, _tc, _tb, _th, _tha in new_indexed)
        net_saved = -delta_sz
        if net_saved <= 0:
            break

        for ti, rw, nsz, new_tc, new_tb, new_th, new_tha in new_indexed:
            # Remove old tree contributions incrementally
            old_tc = tree_counts[ti]
            for k, v in old_tc.items():
                nv = exact_counts[k] - v
                if nv > 0:
                    exact_counts[k] = nv
                    if nv >= min_occurrences:
                        multi_counts[k] = nv
                    else:
                        multi_counts.pop(k, None)
                else:
                    exact_counts.pop(k, None)
                    multi_counts.pop(k, None)
            old_tb = tree_buckets[ti]
            for sk, lst in old_tb.items():
                m_skel_ver[sk] = m_skel_ver.get(sk, 0) + 1
                nv = skel_counts[sk] - len(lst)
                if nv > 0:
                    skel_counts[sk] = nv
                else:
                    skel_counts.pop(sk, None)
                    m_skel_cache.pop(sk, None)
                st_s = skel_trees.get(sk)
                if st_s is not None:
                    st_s.discard(ti)
            for h in tree_heads[ti]:
                ht_s = head_trees.get(h)
                if ht_s is not None:
                    ht_s.discard(ti)
            for ha in tree_ha[ti]:
                hat_s = ha_trees_m.get(ha)
                if hat_s is not None:
                    hat_s.discard(ti)
            # Apply new tree contributions incrementally
            current[ti] = rw
            tree_sizes[ti] = nsz
            tree_counts[ti] = new_tc
            tree_buckets[ti] = new_tb
            tree_heads[ti] = new_th
            tree_ha[ti] = new_tha
            for k, v in new_tc.items():
                nv = exact_counts.get(k, 0) + v
                exact_counts[k] = nv
                if nv >= min_occurrences:
                    multi_counts[k] = nv
            for sk, lst in new_tb.items():
                m_skel_ver[sk] = m_skel_ver.get(sk, 0) + 1
                skel_counts[sk] += len(lst)
                st_s = skel_trees.get(sk)
                if st_s is None:
                    skel_trees[sk] = {ti}
                else:
                    st_s.add(ti)
            for h in new_th:
                ht_s = head_trees.get(h)
                if ht_s is None:
                    head_trees[h] = {ti}
                else:
                    ht_s.add(ti)
            for ha in new_tha:
                hat_s = ha_trees_m.get(ha)
                if hat_s is None:
                    ha_trees_m[ha] = {ti}
                else:
                    hat_s.add(ti)

        cur_total -= net_saved
        digest = hashlib.sha256(repr(best_pat).encode("utf-8")).hexdigest()[:16]
        learned.append(
            LearnedMacro(
                name=macro_name,
                pattern=best_pat,
                arity=arity,
                occurrences=total_hits,
                pattern_nodes=p_nodes,
                net_nodes_saved=net_saved,
                digest=digest,
            )
        )

    # Hierarchical lossless vertical-spine depth-collapse pass (incremental per-tree index!)
    macro_map: Dict[str, Term] = {m.name: m.pattern for m in learned}
    spine_counter = [0]
    spine_state: Dict[str, Any] = {}
    for _ in range(max_spine_rounds):
        current, v_hits = _vertical_spine_anti_unify(
            current,
            macro_map,
            spine_counter,
            min_depth=3,
            _state=spine_state,
            spine_prefix=spine_prefix,
        )
        if v_hits == 0:
            break

    # Phase AE3 + AI1 incremental per-tree index: Lossless TreeRePair vertical parent-child digram
    # folding, stored under `@V*` so EVERY macro is fully billed in `true_mdl_nodes` & `_term_mdl_bits`!
    if max_spine_rounds > 0 and current:
        _tr_rounds = min(64, max_spine_rounds)
        _dg_cnt: Dict[Tuple[Any, int, int, Any, int], int] = {}
        _dg_trees: Dict[Tuple[Any, int, int, Any, int], set[int]] = {}
        _tree_dg: List[Dict[Tuple[Any, int, int, Any, int], int]] = []

        def _scan_dg_one(t: Term, out_d: Dict[Tuple[Any, int, int, Any, int], int]) -> None:
            if type(t) is not tuple or len(t) <= 1:
                return
            pa = len(t) - 1
            ph = t[0]
            for ci in range(1, len(t)):
                c = t[ci]
                if type(c) is tuple and c:
                    ca = len(c) - 1
                    if pa <= 24 and ca <= 24:
                        k_dg = (ph, pa, ci, c[0], ca)
                        out_d[k_dg] = out_d.get(k_dg, 0) + 1
                    _scan_dg_one(c, out_d)

        for _ti, _rt in enumerate(current):
            _td: Dict[Tuple[Any, int, int, Any, int], int] = {}
            _scan_dg_one(_rt, _td)
            _tree_dg.append(_td)
            for _dk, _dv in _td.items():
                _dg_cnt[_dk] = _dg_cnt.get(_dk, 0) + _dv
                _ts = _dg_trees.get(_dk)
                if _ts is None:
                    _dg_trees[_dk] = {_ti}
                else:
                    _ts.add(_ti)

        for _ in range(_tr_rounds):
            _best_dg: Optional[Tuple[Any, int, int, Any, int]] = None
            _best_gain = 0
            for _dg, _fr in _dg_cnt.items():
                _pn = _dg[1] + _dg[4] + 1
                _g = _fr - _pn
                if _fr >= max(5, _pn + 2) and _g > _best_gain:
                    _best_gain = _g
                    _best_dg = _dg
            if _best_dg is None:
                break
            _ph, _pa, _ci, _ch, _ca = _best_dg
            _mname = f"{spine_prefix}{spine_counter[0]}"
            _hi = 0
            _pargs: List[Any] = []
            for _i in range(1, _pa + 1):
                if _i == _ci:
                    _pargs.append((_ch,) + tuple(f"${_hi + _j}" for _j in range(_ca)))
                    _hi += _ca
                else:
                    _pargs.append(f"${_hi}")
                    _hi += 1
            _pat_dg: Term = (_ph,) + tuple(_pargs)
            _dhits = [0]

            def _rw_dg(t: Term) -> Term:
                if type(t) is not tuple or len(t) <= 1:
                    return t
                ln = len(t)
                changed = False
                buf: Optional[List[Any]] = None
                for i in range(1, ln):
                    ci_v = t[i]
                    if type(ci_v) is tuple and len(ci_v) > 1:
                        rv = _rw_dg(ci_v)
                        if rv is not ci_v:
                            if not changed:
                                buf = list(t)
                                changed = True
                            buf[i] = rv  # type: ignore[index]
                cur_n = tuple(buf) if changed else t
                if cur_n[0] == _ph and (len(cur_n) - 1) == _pa:
                    c = cur_n[_ci]
                    if type(c) is tuple and c and c[0] == _ch and (len(c) - 1) == _ca:
                        _dhits[0] += 1
                        fl: List[Any] = []
                        for i in range(1, _pa + 1):
                            if i == _ci:
                                fl.extend(c[1:])
                            else:
                                fl.append(cur_n[i])
                        return (_mname,) + tuple(fl)
                return cur_n

            _cand_tis = list(_dg_trees.get(_best_dg, ()))
            _dg_updates: List[Tuple[int, Term]] = []
            for _ti in _cand_tis:
                _old_r = current[_ti]
                _new_r = _rw_dg(_old_r)
                if _new_r is not _old_r:
                    _dg_updates.append((_ti, _new_r))
            if _dhits[0] <= _pa + _ca + 2:
                break
            spine_counter[0] += 1
            macro_map[_mname] = _pat_dg
            for _ti, _new_r in _dg_updates:
                for _dk, _dv in _tree_dg[_ti].items():
                    _nf = _dg_cnt[_dk] - _dv
                    if _nf > 0:
                        _dg_cnt[_dk] = _nf
                    else:
                        _dg_cnt.pop(_dk, None)
                    _ts = _dg_trees.get(_dk)
                    if _ts is not None:
                        _ts.discard(_ti)
                current[_ti] = _new_r
                _ntd: Dict[Tuple[Any, int, int, Any, int], int] = {}
                _scan_dg_one(_new_r, _ntd)
                _tree_dg[_ti] = _ntd
                for _dk, _dv in _ntd.items():
                    _dg_cnt[_dk] = _dg_cnt.get(_dk, 0) + _dv
                    _ts = _dg_trees.get(_dk)
                    if _ts is None:
                        _dg_trees[_dk] = {_ti}
                    else:
                        _ts.add(_ti)

    # Verify 100% bit-for-bit lossless reconstruction on every compressed term
    for orig, comp in zip(terms, current):
        assert expand_term(comp, macro_map) == orig, "Lossless round-trip check failed!"
    if out_macro_map is not None:
        out_macro_map.update(macro_map)

    total_after = sum(term_size(t) for t in current)
    dict_nodes = sum(term_size(m.pattern) for m in learned)
    spine_dict_nodes = sum(term_size(p) for k, p in macro_map.items() if k.startswith(spine_prefix))
    true_mdl_nodes = total_after + dict_nodes + spine_dict_nodes
    true_mdl_ratio = total_before / true_mdl_nodes if true_mdl_nodes > 0 else 1.0
    lib_nodes = sum(term_size(p) for p in macro_map.values())
    mdl_after = _term_mdl_bits(current, macro_map)
    mean_depth_after = (
        sum(term_depth(t) for t in current) / len(current) if current else 0.0
    )
    depth_k = (
        mean_depth_before / mean_depth_after if mean_depth_after > 0 else 1.0
    )
    node_ratio = total_before / total_after if total_after > 0 else 1.0
    mdl_ratio = mdl_before / mdl_after if mdl_after > 0 else 1.0
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    return current, CompressionReport(
        corpus_size=len(terms),
        total_nodes_before=total_before,
        total_nodes_after=total_after,
        mean_depth_before=round(mean_depth_before, 3),
        mean_depth_after=round(mean_depth_after, 3),
        depth_collapse_k=round(depth_k, 3),
        node_compression_ratio=round(node_ratio, 3),
        macros_learned=learned,
        dictionary_nodes=dict_nodes,
        spine_dictionary_nodes=spine_dict_nodes,
        true_mdl_nodes_after=true_mdl_nodes,
        true_mdl_compression_ratio=round(true_mdl_ratio, 3),
        elapsed_ms=round(elapsed_ms, 2),
        raw_ast_nodes_before=total_before,
        raw_ast_nodes_after=total_after,
        raw_ast_mean_depth_before=round(mean_depth_before, 3),
        raw_ast_mean_depth_after=round(mean_depth_after, 3),
        raw_ast_depth_collapse_k=round(depth_k, 3),
        raw_ast_node_compression_ratio=round(node_ratio, 3),
        library_definition_nodes=lib_nodes,
        mdl_bits_before=mdl_before,
        mdl_bits_after=mdl_after,
        mdl_compression_ratio=round(mdl_ratio, 3),
        metric_mode="direct_term_and_mdl",
    )


def babble_canonicalize_ast(tree: ast.AST) -> ast.AST:
    """babble-style LLMT equational AST normalization modulo commutativity & relational duality."""
    class _Canon(ast.NodeTransformer):
        def visit_Compare(self, node: ast.Compare) -> ast.AST:
            node = self.generic_visit(node)
            if len(node.ops) == 1 and len(node.comparators) == 1:
                op = node.ops[0]
                if isinstance(op, ast.Gt):
                    node.left, node.comparators[0] = node.comparators[0], node.left
                    node.ops = [ast.Lt()]
                elif isinstance(op, ast.GtE):
                    node.left, node.comparators[0] = node.comparators[0], node.left
                    node.ops = [ast.LtE()]
                elif isinstance(op, (ast.Eq, ast.NotEq)):
                    if isinstance(node.comparators[0], ast.Constant) and node.comparators[0].value is None:
                        node.ops = [ast.Is() if isinstance(op, ast.Eq) else ast.IsNot()]
                    elif ast.dump(node.left) > ast.dump(node.comparators[0]):
                        node.left, node.comparators[0] = node.comparators[0], node.left
            return node

        def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
            node = self.generic_visit(node)
            if isinstance(node.op, (ast.Add, ast.Mult, ast.BitAnd, ast.BitOr, ast.BitXor)):
                if ast.dump(node.left) > ast.dump(node.right):
                    node.left, node.right = node.right, node.left
            return node

        def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
            node = self.generic_visit(node)
            node.values = sorted(node.values, key=lambda v: ast.dump(v))
            return node

    return _Canon().visit(tree)


def estitch_compress_hierarchical(
    terms: Sequence[Term],
    *,
    rounds: int = 4,
    max_macros_per_round: int = 64,
    min_pattern_nodes: int = 3,
    min_occurrences: int = 2,
    max_spine_rounds: int = 160,
    apply_top_dag: bool = True,
    top_dag_rounds: int = 10,
    top_dag_max_per_round: int = 48,
    max_contracted_arity: int = 32,
    mdl_gated: bool = True,
) -> Dict[str, Any]:
    """Phase AV2: Multi-round stacked C99 E-Stitch + lossless Top-DAG vertical edge contraction.

    Each round renames newly minted `@M*`/`@V*`/`@T*` macros into a disjoint namespace
    `@R{r}_*` so subsequent rounds learn higher-order abstractions *over* earlier macros.
    Then Bille-style vertical edge-pair contraction (`@TD_*`) merges repeated `(P, idx, C)`
    parent-child pairs across all trees with 100% verified lossless `expand_term` round-trip.
    When `mdl_gated=True` (default), every E-Stitch & Top-DAG macro/round is accepted ONLY
    when true prefix-code MDL (bodies + ENTIRE stacked dictionary) strictly decreases —
    preventing dictionary bloat from masquerading as depth collapse.
    """
    from canonical.runtime._zw_accel import estitch_arena_compress_fast

    t0 = time.perf_counter()
    orig_terms = list(terms)
    n_trees = len(orig_terms)
    if n_trees == 0:
        return {
            "corpus_size": 0,
            "raw_ast_nodes_before": 0,
            "raw_ast_nodes_after": 0,
            "raw_ast_mean_depth_before": 0.0,
            "raw_ast_mean_depth_after": 0.0,
            "estitch_only_depth_k": 1.0,
            "raw_ast_depth_collapse_k": 1.0,
            "node_compression_ratio": 1.0,
            "mdl_bits_before": 0,
            "estitch_only_mdl_bits": 0,
            "mdl_bits_after": 0,
            "mdl_compression_ratio": 1.0,
            "estitch_macros": 0,
            "top_dag_macros": 0,
            "total_macros": 0,
            "library_definition_nodes": 0,
            "rounds_completed": 0,
            "roundtrip_verified": True,
            "round_trace": [],
            "elapsed_ms": 0.0,
            "weights": 0,
        }

    _tuple = tuple
    _str = str
    nodes_before = sum(term_size(t) for t in orig_terms)
    depth_before = sum(term_depth(t) for t in orig_terms) / n_trees
    mdl_before = _term_mdl_bits(orig_terms)

    def _rename_heads(node: Term, rmap: Dict[str, str]) -> Term:
        if type(node) is not _tuple or not node:
            return node
        h = node[0]
        nh = rmap.get(h, h) if type(h) is _str else h
        if len(node) == 1:
            return (nh,)
        return (nh, *(_rename_heads(c, rmap) for c in node[1:]))

    current = list(orig_terms)
    full_macro_map: Dict[str, Term] = {}
    round_trace: List[Dict[str, Any]] = []
    dyn_cap = max(int(max_macros_per_round), min(192, n_trees * 2))

    estitch_macros = 0
    best_mdl = mdl_before
    for r in range(max(1, int(rounds))):
        res = estitch_arena_compress_fast(
            current,
            max_macros=dyn_cap,
            min_pattern_nodes=min_pattern_nodes,
            min_occurrences=min_occurrences,
            max_spine_rounds=max_spine_rounds,
        )
        if res is None:
            break
        nxt, _mt, mmap = res
        if not mmap:
            break
        prefix = f"@R{r}_"
        rmap = {k: f"{prefix}{k[1:]}" if k.startswith("@") else f"{prefix}{k}" for k in mmap}
        nxt_ren = [_rename_heads(t, rmap) for t in nxt]
        added_map = {rmap[old_k]: _rename_heads(pat, rmap) for old_k, pat in mmap.items()}
        trial_map = dict(full_macro_map)
        trial_map.update(added_map)
        cur_nodes = sum(term_size(t) for t in nxt_ren)
        prev_nodes = sum(term_size(t) for t in current)
        trial_mdl = _term_mdl_bits(nxt_ren, trial_map)
        if mdl_gated and trial_mdl >= best_mdl:
            break
        full_macro_map = trial_map
        best_mdl = trial_mdl
        cur_depth = sum(term_depth(t) for t in nxt_ren) / n_trees
        estitch_macros += len(mmap)
        current = nxt_ren
        round_trace.append({
            "stage": f"estitch_r{r}",
            "macros_added": len(mmap),
            "nodes": cur_nodes,
            "mdl_bits": trial_mdl,
            "mean_depth": round(cur_depth, 3),
            "depth_k": round(depth_before / cur_depth if cur_depth > 0 else 1.0, 3),
        })
        if cur_nodes >= prev_nodes:
            break

    estitch_depth = sum(term_depth(t) for t in current) / n_trees
    estitch_depth_k = depth_before / estitch_depth if estitch_depth > 0 else 1.0
    estitch_mdl = _term_mdl_bits(current, full_macro_map)
    best_mdl = estitch_mdl

    # Stage 2: Lossless Bille-style Top-DAG critical-path vertical edge contraction (`@TD_*`)
    # Contracts genuinely repeated `(parent_head, parent_arity, child_idx, child_head, child_arity)`
    # edges. Under `mdl_gated=True`, requires `cnt >= par + car + 2` (positive net node savings!)
    # AND rolls back any round that fails to strictly lower total prefix-code MDL bits.
    td_id = 0
    td_macros = 0
    if apply_top_dag and top_dag_rounds > 0:
        min_occ_td = max(2, int(min_occurrences))
        eff_max_ar = int(max_contracted_arity) if mdl_gated else max(128, int(max_contracted_arity))
        eff_rounds = int(top_dag_rounds) if mdl_gated else max(int(top_dag_rounds), 18)
        eff_per_round = int(top_dag_max_per_round) if mdl_gated else max(int(top_dag_max_per_round), 96)
        for tr in range(eff_rounds):
            edge_counts: Dict[Tuple[Any, int, int, Any, int], int] = {}
            edge_crit: Dict[Tuple[Any, int, int, Any, int], int] = {}

            def _tally_depth(nd: Term) -> int:
                if type(nd) is not _tuple or len(nd) <= 1:
                    return 1
                ph = nd[0]
                par = len(nd) - 1
                k_depths: List[int] = []
                mx = 0
                for ci in range(1, len(nd)):
                    ch = nd[ci]
                    cd = _tally_depth(ch) if (type(ch) is _tuple and len(ch) > 1) else 1
                    k_depths.append(cd)
                    if cd > mx:
                        mx = cd
                for ci in range(1, len(nd)):
                    ch = nd[ci]
                    if type(ch) is _tuple and len(ch) >= 1:
                        car = len(ch) - 1
                        if (par - 1 + car) <= eff_max_ar:
                            ek = (ph, par, ci - 1, ch[0], car)
                            edge_counts[ek] = edge_counts.get(ek, 0) + 1
                            if k_depths[ci - 1] >= mx and mx >= 2:
                                edge_crit[ek] = edge_crit.get(ek, 0) + mx
                return 1 + mx

            for root in current:
                _tally_depth(root)

            if mdl_gated:
                # Positive net-MDL pre-filter (full prefix-code MDL decrease still verified below!)
                ranked = sorted(
                    (
                        (cnt - ((ek[1] + ek[4]) // 2 + 1), edge_crit.get(ek, 0), cnt, ek)
                        for ek, cnt in edge_counts.items()
                        if cnt >= max(min_occ_td, (ek[1] + ek[4]) // 2 + 2)
                    ),
                    key=lambda x: (-x[0], -x[1], -x[2], str(x[3][0]), x[3][1], x[3][2]),
                )
            else:
                ranked = sorted(
                    (
                        (edge_crit.get(ek, 0), cnt, cnt, ek)
                        for ek, cnt in edge_counts.items()
                        if cnt >= min_occ_td
                    ),
                    key=lambda x: (-x[0], -x[1], str(x[3][0]), x[3][1], x[3][2]),
                )
            if not ranked:
                break
            chosen_edges: Dict[Tuple[Any, int, int, Any, int], str] = {}
            by_parent_slot: Dict[Tuple[Any, int], List[Tuple[int, Any, int, str]]] = {}
            busy_children: set[Tuple[Any, int]] = set()
            added_td_map: Dict[str, Term] = {}
            for _sav, _crit, _cnt, ek in ranked:
                if len(chosen_edges) >= eff_per_round:
                    break
                ph, par, cidx, ch, car = ek
                if (ph, par) in busy_children:
                    continue
                mname = f"@TD_{td_id}"
                td_id += 1
                inner_vars = _tuple(f"${cidx + j}" for j in range(car))
                inner_pat = (ch, *inner_vars)
                outer_args: List[Term] = []
                for j in range(cidx):
                    outer_args.append(f"${j}")
                outer_args.append(inner_pat)
                for j in range(cidx + 1, par):
                    outer_args.append(f"${j - 1 + car}")
                added_td_map[mname] = (ph, *outer_args)
                chosen_edges[ek] = mname
                by_parent_slot.setdefault((ph, par), []).append((cidx, ch, car, mname))
                busy_children.add((ch, car))

            if not chosen_edges:
                break
            rewrites = 0

            def _apply_td(nd: Term) -> Term:
                nonlocal rewrites
                if type(nd) is not _tuple or len(nd) <= 1:
                    return nd
                kids = [_apply_td(c) for c in nd[1:]]
                ph = nd[0]
                par = len(kids)
                rules = by_parent_slot.get((ph, par))
                if rules is not None:
                    for cidx, ch_h, ch_ar, mn in rules:
                        target = kids[cidx]
                        if type(target) is _tuple and len(target) == ch_ar + 1 and target[0] == ch_h:
                            rewrites += 1
                            merged = kids[:cidx] + list(target[1:]) + kids[cidx + 1 :]
                            return (mn, *merged)
                return (ph, *kids)

            new_cur = [_apply_td(root) for root in current]
            if rewrites == 0:
                break
            # Prune any chosen macro with 0 actual rewrites
            used_td: set[str] = set()

            def _scan_used(nd: Term) -> None:
                if type(nd) is not _tuple or not nd:
                    return
                h = nd[0]
                if type(h) is _str and h.startswith("@TD_"):
                    used_td.add(h)
                for c in nd[1:]:
                    if type(c) is _tuple:
                        _scan_used(c)

            for root in new_cur:
                _scan_used(root)
            kept_map = {mn: pat for mn, pat in added_td_map.items() if mn in used_td}
            if not kept_map:
                break
            trial_map = dict(full_macro_map)
            trial_map.update(kept_map)
            trial_mdl = _term_mdl_bits(new_cur, trial_map)
            if mdl_gated and trial_mdl >= best_mdl:
                break
            full_macro_map = trial_map
            best_mdl = trial_mdl
            td_macros += len(kept_map)
            current = new_cur
            cur_d = sum(term_depth(t) for t in current) / n_trees
            cur_n = sum(term_size(t) for t in current)
            round_trace.append({
                "stage": f"top_dag_r{tr}",
                "macros_added": len(kept_map),
                "rewrites": rewrites,
                "nodes": cur_n,
                "mdl_bits": trial_mdl,
                "mean_depth": round(cur_d, 3),
                "depth_k": round(depth_before / cur_d if cur_d > 0 else 1.0, 3),
            })
            if cur_d <= 2.2 or rewrites < 3:
                break

    # 100% bit-for-bit lossless round-trip verification (now O(|output|) via linear expand_term!)
    rt_ok = all(expand_term(comp, full_macro_map) == orig for orig, comp in zip(orig_terms, current))
    nodes_after = sum(term_size(t) for t in current)
    depth_after = sum(term_depth(t) for t in current) / n_trees
    lib_nodes = sum(term_size(p) for p in full_macro_map.values())
    mdl_after = _term_mdl_bits(current, full_macro_map)
    depth_k = depth_before / depth_after if depth_after > 0 else 1.0
    node_ratio = nodes_before / nodes_after if nodes_after > 0 else 1.0
    mdl_ratio = mdl_before / mdl_after if mdl_after > 0 else 1.0
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "corpus_size": n_trees,
        "raw_ast_nodes_before": nodes_before,
        "raw_ast_nodes_after": nodes_after,
        "raw_ast_mean_depth_before": round(depth_before, 3),
        "raw_ast_mean_depth_after": round(depth_after, 3),
        "estitch_only_depth_k": round(estitch_depth_k, 3),
        "raw_ast_depth_collapse_k": round(depth_k, 3),
        "node_compression_ratio": round(node_ratio, 3),
        "mdl_bits_before": mdl_before,
        "estitch_only_mdl_bits": estitch_mdl,
        "estitch_only_mdl_ratio": round(mdl_before / estitch_mdl if estitch_mdl > 0 else 1.0, 3),
        "mdl_bits_after": mdl_after,
        "mdl_compression_ratio": round(mdl_ratio, 3),
        "estitch_macros": estitch_macros,
        "top_dag_macros": td_macros,
        "total_macros": len(full_macro_map),
        "library_definition_nodes": lib_nodes,
        "rounds_completed": len(round_trace),
        "roundtrip_verified": rt_ok,
        "round_trace": round_trace,
        "elapsed_ms": round(elapsed_ms, 2),
        "compressed_terms": current,
        "macro_map": full_macro_map,
        "weights": 0,
    }


def estitch_compress_hierarchical_slotted(
    terms: Sequence[Term],
    rounds: int = 3,
    max_macros: int = 48,
    min_pattern_nodes: int = 3,
    min_occurrences: int = 2,
    *,
    max_spine_rounds: int = 160,
) -> Tuple[List[Term], CompressionReport, Dict[str, Term]]:
    """Multi-round wake-sleep hierarchical E-Stitch with unique round prefixes.

    Allows Round r+1 macros to compose Round r macros with 100% bit-for-bit lossless
    reconstruction back to `terms`, and full cumulative MDL accounting across all rounds.
    """
    t0 = time.perf_counter()
    orig_list = list(terms)
    n_trees = len(orig_list)
    total_before = sum(term_size(t) for t in orig_list)
    mean_depth_before = sum(term_depth(t) for t in orig_list) / n_trees if n_trees else 0.0
    mdl_before = _term_mdl_bits(orig_list)

    cur = list(orig_list)
    full_macro_map: Dict[str, Term] = {}
    all_learned: List[LearnedMacro] = []
    dict_nodes_total = 0
    spine_dict_nodes_total = 0

    # Associative Cons-spine balancing (collapses linear right-nested statement lists L -> log2(L))
    _cons_specs: List[Tuple[str, Term, int]] = [
        ("@CB2", ("Cons", "$0", ("Cons", "$1", "$2")), 3),
        ("@CB4", ("@CB2", "$0", "$1", ("@CB2", "$2", "$3", "$4")), 5),
        ("@CB8", ("@CB4", "$0", "$1", "$2", "$3", ("@CB4", "$4", "$5", "$6", "$7", "$8")), 9),
        ("@CB16", ("@CB8", "$0", "$1", "$2", "$3", "$4", "$5", "$6", "$7", ("@CB8", "$8", "$9", "$10", "$11", "$12", "$13", "$14", "$15", "$16")), 17),
    ]
    for _cname, _cpat, _car in _cons_specs:
        _used = False
        for _ in range(24):
            _nxt_c: List[Term] = []
            _chits = 0
            for _r in cur:
                _rw, _h = _rewrite_with_macro(_r, _cpat, _cname, _car)
                _nxt_c.append(_rw)
                _chits += _h
            if _chits == 0:
                break
            cur = _nxt_c
            _used = True
        if _used:
            full_macro_map[_cname] = _cpat
            spine_dict_nodes_total += term_size(_cpat)

    for r in range(max(1, rounds)):
        rmap: Dict[str, Term] = {}
        mp = f"@R{r}M"
        sp = f"@R{r}V"
        prev_nodes = sum(term_size(t) for t in cur)
        nxt, rep = estitch_compress_corpus(
            cur,
            max_macros=max_macros,
            min_pattern_nodes=min_pattern_nodes,
            min_occurrences=min_occurrences,
            max_spine_rounds=max_spine_rounds,
            macro_prefix=mp,
            spine_prefix=sp,
            out_macro_map=rmap,
        )
        new_nodes = sum(term_size(t) for t in nxt)
        if new_nodes >= prev_nodes and not rmap:
            break
        cur = nxt
        full_macro_map.update(rmap)
        all_learned.extend(rep.macros_learned)
        dict_nodes_total += rep.dictionary_nodes
        spine_dict_nodes_total += rep.spine_dictionary_nodes
        if new_nodes >= prev_nodes:
            break

    # Verify 100% bit-for-bit lossless round-trip across ALL rounds back to original ASTs
    for orig, comp in zip(orig_list, cur):
        assert expand_term(comp, full_macro_map) == orig, "Hierarchical lossless round-trip failed!"

    # Slotted alpha-normalized e-graph depth-collapse pass (strictly MDL-positive & lossless)
    def _slotted_abstract(node: Term, max_d: int = 2) -> Tuple[Term, int]:
        slot = [0]

        def _rec(n: Any, d: int) -> Any:
            if type(n) is not tuple or not n or d >= max_d:
                s = f"${slot[0]}"
                slot[0] += 1
                return s
            return (n[0],) + tuple(_rec(c, d + 1) for c in n[1:])

        return _rec(node, 0), slot[0]

    slotted_idx = 0
    for _ in range(48):
        s_counts: Counter[Term] = Counter()
        s_arities: Dict[Term, int] = {}
        depth_cache: Dict[int, int] = {}

        def _fast_depth(nd: Any) -> int:
            if type(nd) is not tuple or not nd:
                return 1
            nid = id(nd)
            cached = depth_cache.get(nid)
            if cached is not None:
                return cached
            d = 1 + max((_fast_depth(c) for c in nd[1:]), default=0)
            depth_cache[nid] = d
            return d

        for root in cur:
            stack = [root]
            while stack:
                nd = stack.pop()
                if type(nd) is tuple and nd:
                    if _fast_depth(nd) >= 3:
                        for md in (4, 3, 2):
                            spat, sar = _slotted_abstract(nd, max_d=md)
                            if _fast_depth(spat) >= 3 and sar <= 16:
                                s_counts[spat] += 1
                                s_arities[spat] = sar
                    for ch in nd[1:]:
                        if type(ch) is tuple:
                            stack.append(ch)
        best_spat: Optional[Term] = None
        best_sgain = 0
        for spat, sfreq in s_counts.most_common(60):
            if sfreq < 2:
                break
            sar = s_arities[spat]
            p_nodes = term_size(spat)
            non_hole = p_nodes - sar
            sgain = (non_hole - 1) * sfreq - p_nodes
            if sgain > best_sgain:
                best_sgain = sgain
                best_spat = spat
        if best_spat is None:
            break
        smname = f"@S{slotted_idx}"
        slotted_idx += 1
        full_macro_map[smname] = best_spat
        sar = s_arities[best_spat]
        nxt_cur: List[Term] = []
        s_hits = 0
        for r in cur:
            rw, h = _rewrite_with_macro(r, best_spat, smname, sar)
            nxt_cur.append(rw)
            s_hits += h
        if s_hits < 2:
            full_macro_map.pop(smname, None)
            break
        cur = nxt_cur
        spine_dict_nodes_total += term_size(best_spat)

    # Final 100% bit-for-bit lossless round-trip check including slotted macros
    for orig, comp in zip(orig_list, cur):
        assert expand_term(comp, full_macro_map) == orig, "Slotted hierarchical lossless round-trip failed!"

    total_after = sum(term_size(t) for t in cur)
    true_mdl_nodes = total_after + dict_nodes_total + spine_dict_nodes_total
    true_mdl_ratio = total_before / true_mdl_nodes if true_mdl_nodes > 0 else 1.0
    lib_nodes = sum(term_size(p) for p in full_macro_map.values())
    mdl_after = _term_mdl_bits(cur, full_macro_map)
    mean_depth_after = sum(term_depth(t) for t in cur) / n_trees if n_trees else 0.0
    depth_k = mean_depth_before / mean_depth_after if mean_depth_after > 0 else 1.0
    node_ratio = total_before / total_after if total_after > 0 else 1.0
    mdl_ratio = mdl_before / mdl_after if mdl_after > 0 else 1.0
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    report = CompressionReport(
        corpus_size=n_trees,
        total_nodes_before=total_before,
        total_nodes_after=total_after,
        mean_depth_before=round(mean_depth_before, 3),
        mean_depth_after=round(mean_depth_after, 3),
        depth_collapse_k=round(depth_k, 3),
        node_compression_ratio=round(node_ratio, 3),
        macros_learned=all_learned,
        dictionary_nodes=dict_nodes_total,
        spine_dictionary_nodes=spine_dict_nodes_total,
        true_mdl_nodes_after=true_mdl_nodes,
        true_mdl_compression_ratio=round(true_mdl_ratio, 3),
        elapsed_ms=round(elapsed_ms, 2),
        raw_ast_nodes_before=total_before,
        raw_ast_nodes_after=total_after,
        raw_ast_mean_depth_before=round(mean_depth_before, 3),
        raw_ast_mean_depth_after=round(mean_depth_after, 3),
        raw_ast_depth_collapse_k=round(depth_k, 3),
        raw_ast_node_compression_ratio=round(node_ratio, 3),
        library_definition_nodes=lib_nodes,
        mdl_bits_before=mdl_before,
        mdl_bits_after=mdl_after,
        mdl_compression_ratio=round(mdl_ratio, 3),
        metric_mode="hierarchical_direct_term_and_mdl",
    )
    return cur, report, full_macro_map
