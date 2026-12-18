"""N-ary Hash-Consed Term DAG + Top-Down Branch-and-Bound E-Stitch (zero weights).

Replaces binary `Cons` list encoding and uncached O(K * N^2) subterm sizing/depth walks
with ONE domain-agnostic integer hash-consed DAG:

  - Bijective positional `ast.AST` <-> n-ary `Term` (`node._fields` order, `Seq` for lists,
    tagged literal leaves so string constants can never collide with constructor heads).
  - Bottom-up interning assigns every child a smaller integer id than its parent, so
    node ids are topologically sorted: exact corpus occurrence counts, non-overlapping
    bottom-up rewriting, and lossless expansion checks run as O(N + E) integer array passes.
  - Corpus-guided top-down branch-and-bound abstraction search (Stitch CTS / E-Stitch):
    refines partial patterns against incremental match columns only (never rescans the
    corpus), merges equal-binding hole columns (repeated-variable constraints), specializes
    invariant holes to exact subtrees, and prunes any refinement whose admissible MDL
    upper bound cannot beat the incumbent (including one-time macro definition cost).

Pure Python stdlib, 0 parameters, 0 model calls, deterministic, anytime-bounded.
"""
from __future__ import annotations

import ast
import heapq
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

Term = Union[str, int, float, bool, None, Tuple[Any, ...]]

# Pattern nodes during search:
#   int < 0                     -> open hole with index -(p + 1)
#   (int_head, *child_patterns) -> constructor pattern (int_head >= 0)
#   ("exact", nid)              -> concrete subtree fixed to DAG node `nid`
Pat = Any


def ast_leaf(value: Any) -> Term:
    if value is None:
        return ("None",)
    if isinstance(value, bool):
        return ("Bool", value)
    if isinstance(value, int):
        return ("Int", value)
    if isinstance(value, float):
        return ("Float", repr(value))
    if isinstance(value, str):
        return ("Str", value)
    if isinstance(value, bytes):
        return ("Bytes", repr(value))
    if isinstance(value, complex):
        return ("Complex", repr(value))
    if isinstance(value, Ellipsis.__class__):
        return ("Ellipsis",)
    return ("Obj", type(value).__name__, repr(value))


def _ast_unleaf(t: Term) -> Any:
    assert isinstance(t, tuple) and t
    h = t[0]
    if h == "None":
        return None
    if h == "Bool":
        return bool(t[1])
    if h == "Int":
        return int(t[1])
    if h == "Float":
        return float(t[1])
    if h == "Str":
        return str(t[1])
    if h == "Bytes":
        return ast.literal_eval(t[1])
    if h == "Complex":
        return complex(t[1])
    if h == "Ellipsis":
        return Ellipsis
    if h == "Obj":
        return ast.literal_eval(t[2])
    raise ValueError(f"not a literal leaf term: {t!r}")


_AST_LEAF_HEADS = frozenset({"None", "Bool", "Int", "Float", "Str", "Bytes", "Complex", "Ellipsis", "Obj"})


def python_ast_to_nary_term(node: ast.AST, *, cons_seq: bool = False) -> Term:
    """Bijectively encode any `ast.AST` into an n-ary positional term.

    Nullary AST singleton children (`Load()`, `Add()`, `Eq()`, ...) and empty-list fields
    (`keywords=[]`, `decorator_list=[]`, ...) carry zero degrees of freedom beyond their tag;
    folding them into the head as explicit `"field:Tag"` / `"field:[]"` entries deletes ~40%
    of codec nodes and prevents nullary tags from masquerading as repeated-variable holes.
    Every field name is explicit in the head, so decoding is exact for any AST class.
    When `cons_seq=True`, non-empty lists use a right-nested `("Cons", head, tail)` / `("Nil",)`
    spine so E-Stitch anti-unifies multi-statement AST blocks across functions of any length.
    """
    if isinstance(node, ast.Name):
        # Variable reference is ONE 0-child leaf with tuple head ('Name', 'Load'|'Store'|'Del', id).
        return (("Name", type(node.ctx).__name__, node.id),)
    if isinstance(node, ast.Constant):
        # Literal constant is ONE 0-child leaf, preserving exact type (bool vs int) and `kind`.
        leaf = ast_leaf(node.value)
        return (("Const", node.kind or "", *leaf),)

    folded: List[str] = []
    children: List[Term] = []
    for fname in node._fields:
        val = getattr(node, fname, None)
        if val is None:
            folded.append(f"{fname}:None")
        elif isinstance(val, ast.AST):
            if not val._fields:
                folded.append(f"{fname}:{type(val).__name__}")
            else:
                children.append(python_ast_to_nary_term(val, cons_seq=cons_seq))
        elif isinstance(val, list):
            if not val:
                folded.append(f"{fname}:[]")
            elif cons_seq:
                spine: Term = ("Nil",)
                for x in reversed(val):
                    elem = python_ast_to_nary_term(x, cons_seq=True) if isinstance(x, ast.AST) else ast_leaf(x)
                    spine = ("Cons", elem, spine)
                children.append(spine)
            else:
                children.append(
                    ("Seq", *(python_ast_to_nary_term(x) if isinstance(x, ast.AST) else ast_leaf(x) for x in val))
                )
        else:
            children.append(ast_leaf(val))
    head: Any = (type(node).__name__, *folded) if folded else type(node).__name__
    return (head, *children)


_AST_NULLARY_BASES = (ast.expr_context, ast.operator, ast.unaryop, ast.boolop, ast.cmpop)
_AST_NULLARY = {
    name: getattr(ast, name)()
    for name in dir(ast)
    if isinstance(getattr(ast, name), type)
    and issubclass(getattr(ast, name), _AST_NULLARY_BASES)
    and not getattr(ast, name)._fields
}


def python_ast_from_nary_term(t: Term) -> Any:
    """Exact inverse of `python_ast_to_nary_term` (reconstructs AST nodes/lists/scalars)."""
    if not isinstance(t, tuple) or not t:
        raise ValueError(f"invalid n-ary AST term: {t!r}")
    h = t[0]
    if isinstance(h, str):
        if h in _AST_LEAF_HEADS:
            return _ast_unleaf(t)
        if h == "Seq":
            return [python_ast_from_nary_term(c) for c in t[1:]]
        if h == "Nil":
            return []
        if h == "Cons" and len(t) == 3:
            out_list = [python_ast_from_nary_term(t[1])]
            cur = t[2]
            while isinstance(cur, tuple) and cur and cur[0] == "Cons" and len(cur) == 3:
                out_list.append(python_ast_from_nary_term(cur[1]))
                cur = cur[2]
            if not (isinstance(cur, tuple) and cur and cur[0] == "Nil"):
                raise ValueError(f"malformed Cons spine tail: {cur!r}")
            return out_list
        if h == "$var":
            return ast.Name(id=f"__hole_{t[1]}", ctx=ast.Load())
        cls = getattr(ast, h, None)
        if cls is None or not issubclass(cls, ast.AST):
            raise ValueError(f"unknown AST node head: {h!r}")
        return cls(*(python_ast_from_nary_term(c) for c in t[1:]))
    if h[0] == "Name" and len(h) == 3 and h[1] in _AST_NULLARY:
        return ast.Name(id=str(h[2]), ctx=_AST_NULLARY[h[1]])
    if h[0] == "Const" and len(h) >= 3:
        return ast.Constant(value=_ast_unleaf(h[2:]), kind=(h[1] or None))
    cls = getattr(ast, str(h[0]), None)
    if cls is None or not issubclass(cls, ast.AST):
        raise ValueError(f"unknown folded AST node head: {h!r}")
    fixed: Dict[str, Any] = {}
    for spec in h[1:]:
        fname, _, tag = spec.partition(":")
        if tag == "[]":
            fixed[fname] = []
        elif tag == "None":
            fixed[fname] = None
        elif tag in _AST_NULLARY:
            fixed[fname] = _AST_NULLARY[tag]
        else:
            raise ValueError(f"unknown folded field tag: {spec!r}")
    remaining = [f for f in cls._fields if f not in fixed]
    if len(remaining) != len(t) - 1:
        raise ValueError(f"arity mismatch on folded AST head: {h!r}")
    fields = dict(fixed)
    for fname, c in zip(remaining, t[1:]):
        fields[fname] = python_ast_from_nary_term(c)
    return cls(**fields)


def term_size(t: Term) -> int:
    if not isinstance(t, tuple) or not t:
        return 1
    return 1 + sum(term_size(c) for c in t[1:])


def term_depth(t: Term) -> int:
    if not isinstance(t, tuple) or len(t) <= 1:
        return 1
    return 1 + max(term_depth(c) for c in t[1:])


def iter_subterms(t: Term, min_size: int = 3) -> Iterable[Term]:
    """O(N) subterm iteration using a single bottom-up size table (no per-node re-walking)."""
    sizes: Dict[Term, int] = {}
    order: List[Term] = []
    stack: List[Tuple[Term, bool]] = [(t, False)]
    while stack:
        cur, done = stack.pop()
        if not isinstance(cur, tuple) or not cur:
            continue
        if done:
            sizes[cur] = 1 + sum(sizes.get(c, 1) for c in cur[1:])
            order.append(cur)
        else:
            stack.append((cur, True))
            for c in cur[1:]:
                if isinstance(c, tuple) and c:
                    stack.append((c, False))
    for node in order:
        if sizes[node] >= min_size:
            yield node


class NaryDag:
    """Integer hash-consed term DAG; every child id < parent id (topologically sorted)."""

    def __init__(self) -> None:
        self.heads: List[Any] = []
        self.head_ids: Dict[Any, int] = {}
        self.nodes: List[Tuple[int, ...]] = []
        self.sizes: List[int] = []
        self.depths: List[int] = []
        self.interned: Dict[Tuple[int, ...], int] = {}
        self.parents: List[List[int]] = []
        self.node_keys: List[Tuple[int, int]] = []
        # Start every term head with a tuple tag so raw source strings never collide.
        self._memo_term: Dict[Term, int] = {}

    def head_id(self, key: Any) -> int:
        hid = self.head_ids.get(key)
        if hid is None:
            hid = len(self.heads)
            self.head_ids[key] = hid
            self.heads.append(key)
        return hid

    def intern_enode(self, enode: Tuple[int, ...]) -> int:
        nid = self.interned.get(enode)
        if nid is not None:
            return nid
        nid = len(self.nodes)
        self.interned[enode] = nid
        self.nodes.append(enode)
        self.parents.append([])
        self.node_keys.append((enode[0], len(enode) - 1))
        if len(enode) == 1:
            self.sizes.append(1)
            self.depths.append(1)
            return nid
        sizes = self.sizes
        depths = self.depths
        parents = self.parents
        sz = 1
        dp = 1
        for c in enode[1:]:
            sz += sizes[c]
            dc = depths[c] + 1
            if dc > dp:
                dp = dc
            parents[c].append(nid)
        sizes.append(sz)
        depths.append(dp)
        return nid

    def intern_all(self, terms: Sequence[Term]) -> List[int]:
        """O(N) iterative post-order interning: hashes flat int enodes, never nested tuples."""
        id_map: Dict[int, int] = {}
        roots: List[int] = []
        head_id = self.head_id
        intern_enode = self.intern_enode
        for t in terms:
            if not isinstance(t, tuple) or not t or len(t) == 1 or (isinstance(t[0], str) and t[0] in _AST_LEAF_HEADS):
                roots.append(intern_enode((head_id(("lit", t)),)))
                continue
            id_get = id_map.get
            stack: List[Tuple[Term, bool]] = [(t, False)]
            while stack:
                node, done = stack.pop()
                if done:
                    nid = id_get(id(node))
                    if nid is not None and nid >= 0:
                        continue
                    if len(node) == 1 or (isinstance(node[0], str) and node[0] in _AST_LEAF_HEADS):
                        nid = intern_enode((head_id(("lit", node)),))
                    else:
                        hid = head_id(("ctor", node[0]))
                        nid = intern_enode((hid, *map(id_get, map(id, node[1:]))))
                    id_map[id(node)] = nid
                elif id_get(id(node)) is None:
                    id_map[id(node)] = -1  # on-stack sentinel: never schedule twice
                    stack.append((node, True))
                    for c in node[1:]:
                        if isinstance(c, tuple) and c and id_get(id(c)) is None:
                            stack.append((c, False))
            roots.append(id_map[id(t)])
        return roots

    def intern(self, t: Term) -> int:
        hit = self._memo_term.get(t)
        if hit is not None:
            return hit
        if not isinstance(t, tuple) or not t:
            hid = self.head_id(("lit", t))
            nid = self.intern_enode((hid,))
        elif len(t) == 1 or (isinstance(t[0], str) and t[0] in _AST_LEAF_HEADS):
            # Tagged scalar leaf: ('Str', s), ('Int', n), ('None',), ('Name', 'x') is ONE atom.
            # Never open expression holes inside a scalar payload.
            hid = self.head_id(("lit", t))
            nid = self.intern_enode((hid,))
        else:
            hid = self.head_id(("ctor", t[0]))
            child_ids = tuple(self.intern(c) for c in t[1:])
            nid = self.intern_enode((hid, *child_ids))
        self._memo_term[t] = nid
        return nid

    def intern_ast_all(self, ast_nodes: Sequence[ast.AST], *, cons_seq: bool = False) -> List[int]:
        """Direct post-order `ast.AST -> integer enode` with integer shape keys + C attrgetters."""
        import operator

        head_ids = self.head_ids
        heads = self.heads
        interned = self.interned
        nodes = self.nodes
        sizes = self.sizes
        depths = self.depths
        parents = self.parents
        nullary_codes: Dict[type, int] = {cls: i + 3 for i, cls in enumerate(sorted(
            (c for c in (getattr(ast, n) for n in dir(ast))
             if isinstance(c, type) and issubclass(c, _AST_NULLARY_BASES) and not c._fields),
            key=lambda c: c.__name__,
        ))}

        def head_id(key: Any) -> int:
            hid = head_ids.get(key)
            if hid is None:
                hid = len(heads)
                head_ids[key] = hid
                heads.append(key)
            return hid

        def leaf_nid(tag: Any) -> int:
            en = (head_id(("lit", tag)),)
            nid = interned.get(en)
            if nid is None:
                nid = len(nodes)
                interned[en] = nid
                nodes.append(en)
                sizes.append(1)
                depths.append(1)
                parents.append([])
                self.node_keys.append((en[0], 0))
            return nid

        name_nids: Dict[Tuple[str, str], int] = {}
        const_nids: Dict[Any, int] = {}

        def atom_ast_nid(obj: ast.AST) -> int:
            if type(obj) is ast.Name:
                nkey = (type(obj.ctx).__name__, obj.id)
                nid = name_nids.get(nkey)
                if nid is None:
                    nid = leaf_nid((("Name", nkey[0], nkey[1]),))
                    name_nids[nkey] = nid
                return nid
            v = obj.value
            ckey = (obj.kind or "", type(v), v)
            nid = const_nids.get(ckey)
            if nid is None:
                nid = leaf_nid((("Const", obj.kind or "", *ast_leaf(v)),))
                const_nids[ckey] = nid
            return nid

        getters: Dict[type, Any] = {}
        plans: Dict[Tuple[type, int], Tuple[int, Tuple[Tuple[int, int], ...]]] = {}
        scalar_nids: Dict[Any, int] = {}
        id_map: Dict[int, int] = {}
        id_get = id_map.get
        roots: List[int] = []
        seq_hid = head_id(("ctor", "Seq"))
        cons_hid = head_id(("ctor", "Cons"))
        nil_nid = -1
        if cons_seq:
            en_nil = (head_id(("ctor", "Nil")),)
            nil_nid = interned.get(en_nil, -1)
            if nil_nid < 0:
                nil_nid = len(nodes)
                interned[en_nil] = nil_nid
                nodes.append(en_nil)
                parents.append([])
                self.node_keys.append((en_nil[0], 0))
                sizes.append(1)
                depths.append(1)

        def _intern_enode_fast(en_t: Tuple[int, ...]) -> int:
            hit = interned.get(en_t)
            if hit is not None:
                return hit
            nid_new = len(nodes)
            interned[en_t] = nid_new
            nodes.append(en_t)
            parents.append([])
            self.node_keys.append((en_t[0], len(en_t) - 1))
            sz_l = 1
            dp_l = 1
            for c_l in en_t[1:]:
                sz_l += sizes[c_l]
                dc_l = depths[c_l] + 1
                if dc_l > dp_l:
                    dp_l = dc_l
                parents[c_l].append(nid_new)
            sizes.append(sz_l)
            depths.append(dp_l)
            return nid_new

        for root in ast_nodes:
            if type(root) is ast.Name or type(root) is ast.Constant:
                roots.append(atom_ast_nid(root))
                continue
            stack: List[Tuple[Any, bool]] = [(root, False)]
            while stack:
                obj, done = stack.pop()
                oid = id(obj)
                if done:
                    prev = id_get(oid)
                    if prev is not None and prev >= 0:
                        continue
                    if type(obj) is list:
                        if cons_seq:
                            cur_nid = nil_nid
                            for x in reversed(obj):
                                elem_nid = id_get(id(x)) if isinstance(x, ast.AST) else leaf_nid(ast_leaf(x))
                                cur_nid = _intern_enode_fast((cons_hid, elem_nid, cur_nid))
                            id_map[oid] = cur_nid
                            continue
                        en = (seq_hid, *(
                            id_get(id(x)) if isinstance(x, ast.AST) else leaf_nid(ast_leaf(x))
                            for x in obj
                        ))
                    else:
                        cls = type(obj)
                        g_entry = getters.get(cls)
                        if g_entry is None:
                            fnames = obj._fields
                            fn = (operator.attrgetter(fnames[0]) if len(fnames) == 1
                                  else operator.attrgetter(*fnames) if fnames else (lambda _o: ()))
                            g_entry = (fn, len(fnames) == 1)
                            getters[cls] = g_entry
                        vals = g_entry[0](obj)
                        if g_entry[1]:
                            vals = (vals,)
                        sig = 0
                        for val in vals:
                            if val is None:
                                code = 1
                            else:
                                tv = type(val)
                                if tv is list:
                                    code = 2 if not val else 0
                                elif isinstance(val, ast.AST) and not val._fields:
                                    code = nullary_codes.get(tv, 0)
                                else:
                                    code = 0
                            sig = (sig << 6) | code  # positional: 0-code fields must also shift
                        pkey = (cls, sig)
                        plan_entry = plans.get(pkey)
                        if plan_entry is None:
                            folded: List[str] = []
                            for fname, val in zip(obj._fields, vals):
                                if val is None:
                                    folded.append(f"{fname}:None")
                                elif type(val) is list and not val:
                                    folded.append(f"{fname}:[]")
                                elif isinstance(val, ast.AST) and not val._fields:
                                    folded.append(f"{fname}:{type(val).__name__}")
                            plan: List[Tuple[int, int]] = []
                            for idx, (fname, val) in enumerate(zip(obj._fields, vals)):
                                if val is None or (type(val) is list and not val):
                                    continue
                                if isinstance(val, ast.AST):
                                    if val._fields:
                                        plan.append((idx, 0))
                                elif type(val) is list:
                                    plan.append((idx, 1))
                                else:
                                    plan.append((idx, 2))
                            hid = head_id(("ctor", (cls.__name__, *folded) if folded else cls.__name__))
                            plan_entry = (hid, tuple(plan))
                            plans[pkey] = plan_entry
                        hid, plan_t = plan_entry
                        child_nids: List[int] = []
                        for idx, kind in plan_t:
                            if kind < 2:
                                child_nids.append(id_get(id(vals[idx])))
                            else:
                                leaf = ast_leaf(vals[idx])
                                ln = scalar_nids.get(leaf)
                                if ln is None:
                                    ln = leaf_nid(leaf)
                                    scalar_nids[leaf] = ln
                                child_nids.append(ln)
                        en = (hid, *child_nids)
                    nid = interned.get(en)
                    if nid is None:
                        nid = len(nodes)
                        interned[en] = nid
                        nodes.append(en)
                        parents.append([])
                        self.node_keys.append((en[0], len(en) - 1))
                        sz = 1
                        dp = 1
                        for c in en[1:]:
                            sz += sizes[c]
                            dc = depths[c] + 1
                            if dc > dp:
                                dp = dc
                            parents[c].append(nid)
                        sizes.append(sz)
                        depths.append(dp)
                    id_map[oid] = nid
                elif id_get(oid) is None:
                    id_map[oid] = -1
                    stack.append((obj, True))
                    if type(obj) is list:
                        for x in obj:
                            if isinstance(x, ast.AST):
                                tx = type(x)
                                if tx is ast.Name or tx is ast.Constant:
                                    id_map[id(x)] = atom_ast_nid(x)
                                elif not x._fields:
                                    id_map[id(x)] = leaf_nid((tx.__name__,))
                                elif id_get(id(x)) is None:
                                    stack.append((x, False))
                    else:
                        cls = type(obj)
                        g_entry = getters.get(cls)
                        if g_entry is None:
                            fnames = obj._fields
                            fn = (operator.attrgetter(fnames[0]) if len(fnames) == 1
                                  else operator.attrgetter(*fnames) if fnames else (lambda _o: ()))
                            g_entry = (fn, len(fnames) == 1)
                            getters[cls] = g_entry
                        vals = g_entry[0](obj)
                        if g_entry[1]:
                            vals = (vals,)
                        for val in vals:
                            if isinstance(val, ast.AST):
                                tv = type(val)
                                if tv is ast.Name or tv is ast.Constant:
                                    id_map[id(val)] = atom_ast_nid(val)
                                elif val._fields and id_get(id(val)) is None:
                                    stack.append((val, False))
                            elif type(val) is list and val and id_get(id(val)) is None:
                                stack.append((val, False))
            roots.append(id_map[id(root)])
        return roots

    def to_term(self, nid: int, _memo: Optional[Dict[int, Term]] = None) -> Term:
        memo = _memo if _memo is not None else {}
        hit = memo.get(nid)
        if hit is not None:
            return hit
        en = self.nodes[nid]
        hk = self.heads[en[0]]
        if hk[0] == "lit":
            val: Term = hk[1]
        else:
            val = (hk[1], *(self.to_term(c, memo) for c in en[1:]))
        memo[nid] = val
        return val

    def occurrence_freq(self, roots: Sequence[int]) -> List[int]:
        """Exact total occurrences of every DAG node across `roots` in O(N + E)."""
        freq = [0] * len(self.nodes)
        for r in roots:
            freq[r] += 1
        nodes = self.nodes
        for nid in range(len(nodes) - 1, -1, -1):
            f = freq[nid]
            if f:
                for c in nodes[nid][1:]:
                    freq[c] += f
        return freq


def _pat_size(p: Pat, dag: NaryDag) -> int:
    if isinstance(p, int):
        return 1
    if isinstance(p[0], str):
        return dag.sizes[p[1]]
    return 1 + sum(_pat_size(c, dag) for c in p[1:])


def _renumber(p: Pat, mapping: Dict[int, int]) -> Pat:
    if isinstance(p, int):
        idx = -(p + 1)
        return -1 - mapping[idx]
    if isinstance(p[0], str):
        return p
    return (p[0], *(_renumber(c, mapping) for c in p[1:]))


def _leftmost_hole_path(p: Pat) -> Optional[List[int]]:
    """Child-index path from root to hole 0 (None if pattern has no holes)."""
    path: List[int] = []
    cur = p
    while not isinstance(cur, int):
        if isinstance(cur[0], str):
            return None
        nxt = None
        for i in range(1, len(cur)):
            c = cur[i]
            if isinstance(c, int):
                if -(c + 1) == 0:
                    path.append(i)
                    return path
            elif not (isinstance(c[0], str)):
                sub = _leftmost_hole_path(c)
                if sub is not None:
                    path.append(i)
                    path.extend(sub)
                    return path
            elif c[0] == "exact":
                continue
        return None
    return path


def _shift_holes_ge1(x: Pat, shift: int) -> Pat:
    if isinstance(x, int):
        idx = -(x + 1)
        return -1 - (idx + shift) if idx >= 1 else x
    if isinstance(x[0], str):
        return x
    return (x[0], *(_shift_holes_ge1(c, shift) for c in x[1:]))


def _replace_on_path(p: Pat, path: Sequence[int], repl: Pat, shift: int, depth: int = 0) -> Pat:
    if depth == len(path):
        return repl
    idx = path[depth]
    return (
        p[0],
        *(
            _replace_on_path(c, path, repl, shift, depth + 1) if i == idx
            else (_shift_holes_ge1(c, shift) if shift else c)
            for i, c in enumerate(p[1:], start=1)
        ),
    )


def _count_holes(p: Pat) -> int:
    if isinstance(p, int):
        return -(p + 1) + 1
    if isinstance(p[0], str):
        return 0
    acc = 0
    for c in p[1:]:
        acc = max(acc, _count_holes(c))
    return acc


def _match_pat(p: Pat, nid: int, dag: NaryDag, env: Dict[int, int]) -> bool:
    if isinstance(p, int):
        idx = -(p + 1)
        prev = env.get(idx)
        if prev is None:
            env[idx] = nid
            return True
        return prev == nid
    if isinstance(p[0], str):
        return nid == p[1]
    en = dag.nodes[nid]
    if en[0] != p[0] or len(en) != len(p):
        return False
    return all(_match_pat(pc, mc, dag, env) for pc, mc in zip(p[1:], en[1:]))


def _instantiate_pat(
    p: Pat,
    args: Sequence[int],
    dag: NaryDag,
    expanded: Optional[Sequence[int]] = None,
    macro_expand_enode: Optional[Dict[int, Pat]] = None,
) -> int:
    if isinstance(p, int):
        return args[-(p + 1)]
    if isinstance(p[0], str):
        return expanded[p[1]] if expanded is not None else p[1]
    sub_args = [_instantiate_pat(c, args, dag, expanded, macro_expand_enode) for c in p[1:]]
    if expanded is not None and macro_expand_enode is not None and p[0] in macro_expand_enode:
        return _instantiate_pat(macro_expand_enode[p[0]], sub_args, dag, expanded, macro_expand_enode)
    return dag.intern_enode((p[0], *sub_args))


def _ub_gain(p: Pat, col_gain: Sequence[int], dag: NaryDag) -> int:
    """Sum of per-hole weighted gain upper bounds over pattern `p` in O(|p|)."""
    if isinstance(p, int):
        return col_gain[-(p + 1)]
    if isinstance(p[0], str):
        return 0
    return sum(_ub_gain(c, col_gain, dag) for c in p[1:])


def _pat_to_term(p: Pat, dag: NaryDag) -> Term:
    if isinstance(p, int):
        return ("$var", -(p + 1))
    if isinstance(p[0], str):
        return dag.to_term(p[1])
    hk = dag.heads[p[0]]
    return (hk[1], *(_pat_to_term(c, dag) for c in p[1:]))


@dataclass(frozen=True)
class NaryMacro:
    name: str
    pattern: Term
    arity: int
    occurrences: int
    pattern_nodes: int
    net_nodes_saved: int
    digest: str
    head_key: Tuple[str, str] = field(repr=False, compare=False)


@dataclass
class NaryCompressionResult:
    compressed_terms: List[Term]
    corpus_size: int
    total_nodes_before: int
    total_nodes_after: int
    mean_depth_before: float
    mean_depth_after: float
    depth_collapse_k: float
    node_compression_ratio: float
    macros: List[NaryMacro]
    macro_defs: Dict[str, Term]
    elapsed_ms: float
    lossless_verified: bool
    expansions_used: int
    round_results: List[Dict[str, Any]] = field(default_factory=list)


def compress_terms(
    terms: Sequence[Term],
    *,
    max_macros: int = 32,
    min_pattern_nodes: int = 2,
    min_occurrences: int = 2,
    min_spm: int = 1,
    max_expansions_per_step: int = 600,
    verify_lossless: bool = True,
    materialize_terms: bool = True,
    enable_phase_b: bool = True,
) -> NaryCompressionResult:
    """Compress any corpus of term trees via top-down branch-and-bound E-Stitch on an integer DAG."""
    t0 = time.perf_counter()
    dag = NaryDag()
    orig_roots = dag.intern_all(terms)
    return _compress_dag(
        dag, orig_roots, t0, max_macros=max_macros, min_pattern_nodes=min_pattern_nodes,
        min_occurrences=min_occurrences, min_spm=min_spm,
        max_expansions_per_step=max_expansions_per_step, verify_lossless=verify_lossless,
        materialize_terms=materialize_terms,
        enable_phase_b=enable_phase_b,
    )


def compress_ast_nodes(
    ast_nodes: Sequence[ast.AST],
    *,
    max_macros: int = 32,
    min_pattern_nodes: int = 2,
    min_occurrences: int = 2,
    min_spm: int = 1,
    max_expansions_per_step: int = 600,
    verify_lossless: bool = True,
    materialize_terms: bool = True,
    enable_phase_b: bool = True,
    block_spine: bool = False,
) -> NaryCompressionResult:
    """Compress Python AST nodes directly (no intermediate nested term allocation)."""
    t0 = time.perf_counter()
    dag = NaryDag()
    orig_roots = dag.intern_ast_all(ast_nodes, cons_seq=bool(block_spine))
    return _compress_dag(
        dag, orig_roots, t0, max_macros=max_macros, min_pattern_nodes=min_pattern_nodes,
        min_occurrences=min_occurrences, min_spm=min_spm,
        max_expansions_per_step=max_expansions_per_step, verify_lossless=verify_lossless,
        materialize_terms=materialize_terms,
        enable_phase_b=enable_phase_b,
    )


def _compress_dag(
    dag: NaryDag,
    orig_roots: List[int],
    t0: float,
    *,
    max_macros: int = 32,
    min_pattern_nodes: int = 2,
    min_occurrences: int = 2,
    min_spm: int = 1,
    max_expansions_per_step: int = 600,
    verify_lossless: bool = True,
    materialize_terms: bool = True,
    enable_phase_b: bool = True,
) -> NaryCompressionResult:
    import hashlib

    n_terms = len(orig_roots)
    if not orig_roots:
        return NaryCompressionResult([], 0, 0, 0, 0.0, 0.0, 1.0, 1.0, [], {}, 0.0, True, 0)

    total_before = sum(dag.sizes[r] for r in orig_roots)
    depth_before = sum(dag.depths[r] for r in orig_roots) / n_terms
    roots = list(orig_roots)
    macros: List[NaryMacro] = []
    macro_defs: Dict[str, Term] = {}
    macro_expand_enode: Dict[int, Pat] = {}
    total_expansions = 0

    sizes = dag.sizes
    nodes_ref = dag.nodes
    node_keys = dag.node_keys
    scalar_heads = _AST_LEAF_HEADS - {"None"}

    def _col_gain(col: Sequence[int], weights: Sequence[int], depth: int = 2) -> int:
        if depth == 2 and len(col) > 128:
            depth = 1
        """Admissible max weighted gain from refining one hole column.

        For any pattern T matching every member of a head/arity group g:
          `spm_contrib(T) = |T| - distinct_holes(T) <= min_{i in g} sizes[v_i]`.
        Moreover either T specializes an identical subgroup to exact `v` (gain `sizes[v]*W_v`),
        or T refines the root constructor on g (`W_g + sum_k child_gain_k`). Recursing 2 levels
        with each subgroup's own weight prevents large heterogeneous `Seq`/body columns from
        inflating the branch-and-bound heap.
        """
        groups: Dict[Tuple[int, int], List[Tuple[int, int]]] = {}
        for v, w in zip(col, weights):
            groups.setdefault(node_keys[v], []).append((v, w))
        best_val = 0
        for (ch, carity), items in groups.items():
            if len(items) < min_occurrences:
                continue
            if carity == 0:
                # All items share the same leaf head id -> identical 1-node leaf (spm +1).
                val = sum(w for _, w in items)
                if val > best_val:
                    best_val = val
                continue
            w_tot = 0
            min_sz = 1 << 60
            by_nid: Dict[int, List[int]] = {}
            for v, w in items:
                w_tot += w
                sv = sizes[v]
                if sv < min_sz:
                    min_sz = sv
                ent = by_nid.get(v)
                if ent is None:
                    by_nid[v] = [w, 1]
                else:
                    ent[0] += w
                    ent[1] += 1
            exact_best = 0
            for v, (wv, cv) in by_nid.items():
                if cv >= min_occurrences and sizes[v] * wv > exact_best:
                    exact_best = sizes[v] * wv
            if depth <= 0:
                val = max(exact_best, min_sz * w_tot)
            else:
                rec = w_tot
                for k in range(carity):
                    c_col = [nodes_ref[v][1 + k] for v, _ in items]
                    c_w = [w for _, w in items]
                    rec += _col_gain(c_col, c_w, depth - 1)
                val = max(exact_best, rec)
            if val > best_val:
                best_val = val
        return best_val

    def _make_ub(pat: Pat, cg: Sequence[int], n_h: int, mf_v: int, r_s: int, rep: int = 0) -> int:
        # Banked repeated-hole saving is rep * mf_v. Each future merge of d holes adds +d*mf_v
        # AND shrinks pattern cost by d (slack mf_v + 1); refined lazily on pop below.
        return rep * mf_v + _ub_gain(pat, cg, dag) + max(0, n_h - 1) * (mf_v + 1) - r_s

    from collections import deque

    def _is_scalar_col(col: Sequence[int]) -> bool:
        if not col:
            return False
        hk0 = dag.heads[nodes_ref[col[0]][0]]
        return hk0[0] == "lit" and isinstance(hk0[1], tuple) and hk0[1][0] in scalar_heads

    # State: (neg_ub, serial, pattern, matches, match_weights, hole_cols, col_gain, hole_scalar,
    #         match_freq, n_holes, replaced_sz, repeated_holes_merged)
    State = Tuple[
        int, int, Pat, List[int], List[int], List[List[int]], List[int], List[bool], int, int, int, int
    ]
    # Monotone UB across steps: any changed enode gets a fresh id >= prev_n, so surviving old
    # nodes never gain occurrence paths. Seeds with ub <= best_gain retire permanently; seeds
    # whose matches and weights are unchanged reuse their columns/bounds exactly.
    seed_cache: Dict[Tuple[int, int], State] = {}
    all_by_key: Dict[Tuple[int, int], List[int]] = {}
    for nid, en in enumerate(nodes_ref):
        all_by_key.setdefault((en[0], len(en) - 1), []).append(nid)
    freq = dag.occurrence_freq(roots)
    live_sets: Dict[Tuple[int, int], set[int]] = {}
    live1_sets: Dict[Tuple[int, int], set[int]] = {}
    # Phase A anchors seeds on exact-repeating enodes (high precision, tiny columns). When it
    # stalls with macro slots remaining, Phase B opens all-sibling anti-unification so idioms
    # like `{0} * {0}` across non-identical siblings are still discovered.
    anchor_exact = True
    min_f = min_occurrences
    dirty_keys: Optional[set[Tuple[int, int]]] = None  # None => rebuild all
    phase_b_left = max_expansions_per_step

    for step in range(max_macros):
        step_cap = max_expansions_per_step if anchor_exact else min(64, phase_b_left)
        if dirty_keys is None:
            live_sets = {}
            live1_sets = {}
            for nid, f in enumerate(freq):
                if f >= 1:
                    en = nodes_ref[nid]
                    key0 = (en[0], len(en) - 1)
                    live1_sets.setdefault(key0, set()).add(nid)
                    if f >= min_f:
                        live_sets.setdefault(key0, set()).add(nid)
            seed_cache.clear()
            keys_iter = sorted(live_sets)
        else:
            for key in dirty_keys:
                seed_cache.pop(key, None)
            keys_iter = sorted(k for k, v in live_sets.items() if v)

        seed_heaps: List[List[State]] = []
        serial = 0
        for key in keys_iter:
            hid, arity = key
            if arity < 1:
                continue
            hk = dag.heads[hid]
            if hk[0] in ("lit", "macro"):
                continue
            if hk == ("ctor", "Seq") and arity < 2:
                continue
            cached = seed_cache.get(key)
            if cached is not None:
                seed_heaps.append([cached])
                continue
            members = live_sets.get(key)
            if not members:
                continue
            matches = sorted(members)
            m_weights = [freq[m] for m in matches]
            mf = sum(m_weights)
            if mf < min_occurrences:
                continue
            n_holes = arity
            r_sz = 1 + arity
            pat: Pat = (hid, *(-1 - i for i in range(arity)))
            cols = [[nodes_ref[m][1 + j] for m in matches] for j in range(arity)]
            cg = [_col_gain(c, m_weights) for c in cols]
            hs = [_is_scalar_col(c) for c in cols]
            ub = _make_ub(pat, cg, n_holes, mf, r_sz)
            if ub <= 0:
                continue
            st = (-ub, serial, pat, matches, m_weights, cols, cg, hs, mf, n_holes, r_sz, 0)
            seed_cache[key] = st
            seed_heaps.append([st])
            serial += 1

        # Fair round-robin across root-constructor seeds (ordered by initial UB) prevents a few
        # loose-bound large-body branches from starving the other constructor families.
        seed_heaps.sort(key=lambda h: h[0][0])
        active = deque(seed_heaps)
        best_gain = 0
        best: Optional[Tuple[Pat, int, int, int]] = None  # (pattern, n_holes, r_sz, hits_ub)
        expansions = 0

        while active and expansions < step_cap:
            heap = active.popleft()
            did_expand = False
            while heap:
                while heap and best is not None and -heap[0][0] <= best_gain:
                    heapq.heappop(heap)  # Admissible prune against global incumbent.
                if not heap:
                    break
                (neg_ub, _, pat, matches, m_weights, cols, cg, hscalar, mf, n_holes, r_sz, rep_saved) = heapq.heappop(heap)
                if n_holes >= 2 and len(matches) > 1:
                    # Lazy exact merge-slack tightening: a pair of columns can merge in any
                    # descendant only on rows already equal now. If max diagonal weight <
                    # min_occurrences, NO further merge is possible (slack 0, not mf+1).
                    max_pw = 0
                    for i in range(n_holes):
                        ci = cols[i]
                        for j in range(i + 1, n_holes):
                            pw = sum(w for a, b, w in zip(ci, cols[j], m_weights) if a == b)
                            if pw > max_pw:
                                max_pw = pw
                    merge_cap = max_pw if max_pw >= min_occurrences else 0
                    tight_ub = (
                        rep_saved * mf + _ub_gain(pat, cg, dag)
                        + max(0, n_holes - 1) * (merge_cap + 1) - r_sz
                    )
                    if tight_ub < -neg_ub:
                        if tight_ub > best_gain:
                            heapq.heappush(
                                heap,
                                (-tight_ub, serial, pat, matches, m_weights, cols, cg, hscalar,
                                 mf, n_holes, r_sz, rep_saved),
                            )
                            serial += 1
                        continue
                # Internal-node spm is (r_sz - 1 - n_holes); each merged repeated hole
                # (`{0} * {0}`) saves one more argument node per use: `@M(x)` has 2 nodes where
                # `x * x` has 3. Distinct-hole `{0} * {1}` has rep_saved == 0 (spm 0, rejected).
                spm = r_sz - 1 - n_holes + rep_saved
                # Raw scalar AST fields (identifier/attr/arg names) must be concrete in an admitted
                # macro: `{0}.{1}({2})` is not an expression production and blocks method idioms.
                if r_sz >= min_pattern_nodes and spm >= min_spm and not any(hscalar):
                    gain = spm * mf - r_sz
                    if gain > best_gain:
                        best_gain = gain
                        best = (pat, n_holes, r_sz, mf)

                if n_holes == 0:
                    continue

                # Merge hole columns that bind identical subterms across every match (repeated vars).
                merged = False
                if n_holes >= 2:
                    keep_cols: List[List[int]] = []
                    keep_gain: List[int] = []
                    keep_scalar: List[bool] = []
                    mapping: Dict[int, int] = {}
                    col_owner: Dict[Tuple[int, ...], int] = {}
                    for j, col in enumerate(cols):
                        key = tuple(col)
                        owner = col_owner.get(key)
                        if owner is not None:
                            mapping[j] = owner
                            merged = True
                        else:
                            mapping[j] = len(keep_cols)
                            col_owner[key] = len(keep_cols)
                            keep_cols.append(col)
                            keep_gain.append(cg[j])
                            keep_scalar.append(hscalar[j])
                    if merged:
                        new_n = len(keep_cols)
                        n_merged = n_holes - new_n
                        new_r_sz = r_sz - n_merged
                        new_pat = _renumber(pat, mapping)
                        new_rep = rep_saved + n_merged
                        new_ub = _make_ub(new_pat, keep_gain, new_n, mf, new_r_sz, new_rep)
                        if new_ub > 0:
                            heapq.heappush(
                                heap,
                                (-new_ub, serial, new_pat, matches, m_weights, keep_cols, keep_gain, keep_scalar, mf, new_n, new_r_sz, new_rep),
                            )
                            serial += 1
                        continue

                # Always refine raw-scalar holes first so identifier slots specialize immediately;
                # otherwise refine the highest-gain argument column (collapses deep recursive
                # spines like Cons(head, tail) into balanced multi-step combinators automatically).
                if any(hscalar):
                    ref_idx = hscalar.index(True)
                else:
                    ref_idx = max(range(n_holes), key=lambda j: (cg[j], -j))
                if ref_idx != 0:
                    order = [ref_idx] + [j for j in range(n_holes) if j != ref_idx]
                    remap = {old: new for new, old in enumerate(order)}
                    pat = _renumber(pat, remap)
                    cols = [cols[j] for j in order]
                    cg = [cg[j] for j in order]
                    hscalar = [hscalar[j] for j in order]
                hole0_path = _leftmost_hole_path(pat)
                col0 = cols[0]

                # Invariant hole: every match binds the exact same subtree -> specialize for free.
                first_v = col0[0]
                if all(v == first_v for v in col0):
                    new_pat = _replace_on_path(pat, hole0_path, ("exact", first_v), -1)
                    new_cols = cols[1:]
                    new_gain = cg[1:]
                    new_sc = hscalar[1:]
                    new_n = n_holes - 1
                    new_r_sz = r_sz - 1 + sizes[first_v]
                    new_ub = _make_ub(new_pat, new_gain, new_n, mf, new_r_sz, rep_saved)
                    if new_ub > 0:
                        heapq.heappush(
                            heap,
                            (-new_ub, serial, new_pat, matches, m_weights, new_cols, new_gain, new_sc, mf, new_n, new_r_sz, rep_saved),
                        )
                        serial += 1
                    continue

                # Real constructor refinement: counts toward budget and rotates to next seed.
                expansions += 1
                did_expand = True
                groups: Dict[Tuple[int, int], List[int]] = {}
                for idx, v in enumerate(col0):
                    groups.setdefault(node_keys[v], []).append(idx)

                # Only branches capable of a scalar-free pattern with spm >= min_spm can win.
                eff_min_spm = max(0, min_spm - rep_saved) + sum(hscalar[1:])
                group_items = list(groups.items())
                if not anchor_exact and len(group_items) > 8:
                    # Phase B beam on heterogeneous all-sibling columns: rank subgroups by
                    # their immediate exact/invariant weight before expanding columns.
                    group_items.sort(
                        key=lambda kv: sum(m_weights[i] for i in kv[1])
                        if kv[0][1] == 0 else sum(m_weights[i] for i in kv[1]) // max(1, len(kv[1])),
                        reverse=True,
                    )
                    group_items = group_items[:8]
                for (ch, carity), idxs in group_items:
                    if len(idxs) < min_occurrences:
                        continue
                    sub_m = [matches[i] for i in idxs]
                    sub_w = [m_weights[i] for i in idxs]
                    sub_mf = sum(sub_w)
                    if carity == 0:
                        # All nodes in this group share head id ch -> identical literal leaf.
                        leaf_nid = col0[idxs[0]]
                        new_pat = _replace_on_path(pat, hole0_path, ("exact", leaf_nid), -1)
                        new_cols = [[c[i] for i in idxs] for c in cols[1:]]
                        new_gain = cg[1:]
                        new_sc = hscalar[1:]
                        new_n = n_holes - 1
                        new_r_sz = r_sz - 1 + sizes[leaf_nid]
                    else:
                        sub_vals = [col0[i] for i in idxs]
                        repl: Pat = (ch, *(-1 - k for k in range(carity)))
                        new_pat = _replace_on_path(pat, hole0_path, repl, carity - 1)
                        new_cols = [[dag.nodes[v][1 + k] for v in sub_vals] for k in range(carity)] + [
                            [c[i] for i in idxs] for c in cols[1:]
                        ]
                        new_gain = [_col_gain(c, sub_w, 1) for c in new_cols[:carity]] + cg[1:]
                        new_sc = [_is_scalar_col(c) for c in new_cols[:carity]] + hscalar[1:]
                        new_n = n_holes - 1 + carity
                        new_r_sz = r_sz + carity
                    new_ub = _make_ub(new_pat, new_gain, new_n, sub_mf, new_r_sz, rep_saved)
                    if new_ub > 0:
                        heapq.heappush(
                            heap, (-new_ub, serial, new_pat, sub_m, sub_w, new_cols, new_gain, new_sc, sub_mf, new_n, new_r_sz, rep_saved)
                        )
                        serial += 1

                # Diagonal equality-subset refinement: whole-group column merge requires EVERY
                # match to satisfy col0 == colj. When mixed siblings (e.g. `m * (v * v)`) break
                # global equality and constructor columns split into singletons, `{0} * {0}` is
                # unreachable unless we branch on the row subset where col0[i] == colj[i].
                if n_holes >= 2 and not hscalar[0] and len(matches) >= min_occurrences + 1:
                    c0_vals = col0
                    for j in range(1, n_holes):
                        if hscalar[j]:
                            continue
                        cj = cols[j]
                        eq_idxs = [i for i in range(len(matches)) if c0_vals[i] == cj[i]]
                        if not (min_occurrences <= len(eq_idxs) < len(matches)):
                            continue
                        sub_m = [matches[i] for i in eq_idxs]
                        sub_w = [m_weights[i] for i in eq_idxs]
                        sub_mf = sum(sub_w)
                        remap = {j: 0}
                        remap.update({k: (k if k < j else k - 1) for k in range(n_holes) if k != j})
                        eq_pat = _renumber(pat, remap)
                        eq_cols = [[c[i] for i in eq_idxs] for k, c in enumerate(cols) if k != j]
                        eq_gain = [cg[k] for k in range(n_holes) if k != j]
                        eq_sc = [hscalar[k] for k in range(n_holes) if k != j]
                        eq_n = n_holes - 1
                        eq_r_sz = r_sz - 1
                        eq_ub = _make_ub(eq_pat, eq_gain, eq_n, sub_mf, eq_r_sz, rep_saved + 1)
                        if eq_ub > 0:
                            heapq.heappush(
                                heap,
                                (-eq_ub, serial, eq_pat, sub_m, sub_w, eq_cols, eq_gain, eq_sc,
                                 sub_mf, eq_n, eq_r_sz, rep_saved + 1),
                            )
                            serial += 1
                break  # rotate to next seed after one real expansion

            if heap and (best is None or -heap[0][0] > best_gain) and (
                did_expand or expansions < step_cap
            ):
                active.append(heap)

        total_expansions += expansions
        if not anchor_exact:
            phase_b_left -= expansions
        if best is not None:
            for k in [k for k, v in seed_cache.items() if -v[0] <= best_gain]:
                del seed_cache[k]
        if best is None or (not anchor_exact and phase_b_left <= 0):
            if anchor_exact and enable_phase_b:
                anchor_exact = False
                min_f = 1
                dirty_keys = None
                continue
            break

        best_pat, best_arity, best_rsz, _ = best
        macro_name = f"@M{len(macros)}"
        macro_hid = dag.head_id(("macro", macro_name))
        macro_expand_enode[macro_hid] = best_pat

        # Hit-anchored rewrite: match ONLY enodes with the pattern's root (head, arity), then
        # rebuild ONLY their ancestor cone via reverse BFS over maintained parent pointers.
        orig_n = len(dag.nodes)
        new_id = list(range(orig_n))
        nodes = dag.nodes
        sizes = dag.sizes
        parents = dag.parents
        if isinstance(best_pat[0], str):
            cand_nids = [best_pat[1]]
        else:
            cand_nids = live1_sets.get((best_pat[0], len(best_pat) - 1), ())
        hit_envs: Dict[int, Dict[int, int]] = {}
        exact0_pos = -1
        exact0_want = -1
        if not isinstance(best_pat[0], str):
            for pos, sub in enumerate(best_pat[1:], start=1):
                if isinstance(sub, tuple) and isinstance(sub[0], str) and sub[0] == "exact":
                    exact0_pos, exact0_want = pos, sub[1]
                    break
        for nid in cand_nids:
            if nid < orig_n and freq[nid] > 0 and best_rsz <= sizes[nid]:
                if exact0_pos >= 0 and nodes[nid][exact0_pos] != exact0_want:
                    continue
                env: Dict[int, int] = {}
                if _match_pat(best_pat, nid, dag, env):
                    hit_envs[nid] = env
        total_hits = sum(freq[nid] for nid in hit_envs)
        if total_hits < min_occurrences:
            break

        mark = bytearray(orig_n)
        cone: List[int] = []
        stack_up = list(hit_envs)
        while stack_up:
            u = stack_up.pop()
            if u >= orig_n or mark[u]:
                continue
            mark[u] = 1
            cone.append(u)
            # Historical rewrite versions remain interned with freq == 0: never climb dead parents.
            stack_up.extend(p for p in parents[u] if p < orig_n and freq[p] > 0)
        cone.sort()
        resolved: Dict[int, int] = {}
        interned_rw = dag.interned

        def _resolve(u: int) -> int:
            hit = resolved.get(u)
            if hit is not None:
                return hit
            env = hit_envs.get(u)
            if env is not None:
                args = tuple(_resolve(env[k]) if (env[k] < orig_n and mark[env[k]]) else env[k]
                             for k in range(best_arity))
                en_new = (macro_hid, *args)
                d = interned_rw.get(en_new)
                if d is None:
                    d = dag.intern_enode(en_new)
            else:
                en = nodes[u]
                rw = tuple(_resolve(c) if (c < orig_n and mark[c]) else c for c in en[1:])
                if rw == en[1:]:
                    resolved[u] = u
                    return u
                en_new = (en[0], *rw)
                d = interned_rw.get(en_new)
                if d is None:
                    d = dag.intern_enode(en_new)
            # Hash-consing may return a pre-existing live enode d < orig_n that is ALSO in this
            # rewrite cone. Its stored children are already final (`args`/`rw`), so following
            # _resolve(d) is acyclic and yields the true final representative.
            if d < orig_n and mark[d] and d != u:
                d = _resolve(d)
            resolved[u] = d
            return d

        for nid in cone:
            new_id[nid] = _resolve(nid)

        new_roots = [new_id[r] for r in roots]
        old_total = sum(dag.sizes[r] for r in roots)
        new_total = sum(dag.sizes[r] for r in new_roots)
        net_saved = old_total - new_total
        if total_hits < min_occurrences or net_saved <= 0:
            break

        # Register any newly interned enodes in all_by_key and extend freq.
        n_now = len(nodes)
        for nid in range(orig_n, n_now):
            en = nodes[nid]
            all_by_key.setdefault((en[0], len(en) - 1), []).append(nid)
        if n_now > len(freq):
            freq.extend([0] * (n_now - len(freq)))

        # Exact net-edge delta update: compute removed vs added edge weights at the rewrite
        # frontier FIRST so unchanged children cancel to 0 and are never descended into.
        delta: Dict[int, int] = {}
        gain: Dict[int, int] = {}
        for r_old, r_new in zip(roots, new_roots):
            if r_old != r_new:
                delta[r_old] = delta.get(r_old, 0) - 1
                gain[r_new] = gain.get(r_new, 0) + 1
        for u in reversed(cone):
            d = delta.pop(u, 0)
            fu = freq[u]
            arrive = fu + d
            un = new_id[u]
            if un == u:
                if d:
                    delta[u] = d
                    for c in nodes[u][1:]:
                        delta[c] = delta.get(c, 0) + d
            else:
                freq[u] = 0
                if fu:
                    for c in nodes[u][1:]:
                        delta[c] = delta.get(c, 0) - fu
                if arrive:
                    gain[un] = gain.get(un, 0) + arrive
        # Fold all new frontier nodes: bump their freq directly and emit their outgoing edges.
        for v, g in gain.items():
            if not g:
                continue
            freq[v] += g
            for c in nodes[v][1:]:
                delta[c] = delta.get(c, 0) + g

        freq_changed: set[int] = set(gain)
        freq_changed.update(u for u in cone if new_id[u] != u)
        dirty_keys = set()
        nodes_local = nodes

        def _touch(u: int) -> None:
            key = node_keys[u]
            dirty_keys.add(key)
            s_live = live_sets.get(key)
            if freq[u] >= min_f:
                if s_live is None:
                    live_sets[key] = {u}
                else:
                    s_live.add(u)
            elif s_live is not None:
                s_live.discard(u)
            s_live1 = live1_sets.get(key)
            if freq[u] >= 1:
                if s_live1 is None:
                    live1_sets[key] = {u}
                else:
                    s_live1.add(u)
            elif s_live1 is not None:
                s_live1.discard(u)

        for u in freq_changed:
            _touch(u)

        pq = [-u for u, d in delta.items() if d]
        heapq.heapify(pq)
        while pq:
            u = -heapq.heappop(pq)
            d = delta.pop(u, 0)
            if not d:
                continue
            freq[u] += d
            _touch(u)
            for c in nodes_local[u][1:]:
                if c not in delta:
                    if d:
                        heapq.heappush(pq, -c)
                        delta[c] = d
                else:
                    delta[c] += d

        if __debug__ and __import__("os").environ.get("NARY_CHECK_FREQ") == "1":
            assert freq == dag.occurrence_freq(new_roots), f"freq drift at step {step}"

        roots = new_roots
        pat_term = _pat_to_term(best_pat, dag)
        macro_defs[macro_name] = pat_term
        digest = hashlib.sha256(repr(pat_term).encode("utf-8")).hexdigest()[:16]
        macros.append(
            NaryMacro(
                name=macro_name,
                pattern=pat_term,
                arity=best_arity,
                occurrences=total_hits,
                pattern_nodes=best_rsz,
                net_nodes_saved=net_saved,
                digest=digest,
                head_key=("macro", macro_name),
            )
        )

    lossless = True
    if verify_lossless and macros:
        # Only enodes with a macro descendant can change under expansion (~1% of the DAG).
        # Macro-free enodes map to themselves; fresh expanded enodes get ids >= n_final so
        # they can never collide with any existing DAG id in `dag.interned`.
        n_final = len(dag.nodes)
        nodes_v = dag.nodes
        heads_v = dag.heads
        has_macro = bytearray(n_final)
        for nid in range(n_final):
            # Must cover ALL interned nodes, not just root-live ones: ("exact", nid) inside an
            # earlier macro body can still reference a node no longer reachable from roots.
            en = nodes_v[nid]
            if heads_v[en[0]][0] == "macro":
                has_macro[nid] = 1
            else:
                for c in en[1:]:
                    if has_macro[c]:
                        has_macro[nid] = 1
                        break
        interned_v = dag.interned
        scratch: Dict[Tuple[int, ...], int] = {}
        next_cid = n_final

        def _canon(en: Tuple[int, ...]) -> int:
            nonlocal next_cid
            hit = interned_v.get(en)
            if hit is not None:
                return hit
            hit = scratch.get(en)
            if hit is not None:
                return hit
            cid = next_cid
            next_cid += 1
            scratch[en] = cid
            return cid

        def _exp_pat(p: Pat, args: Sequence[int], exp: List[int]) -> int:
            if isinstance(p, int):
                return args[-(p + 1)]
            if isinstance(p[0], str):
                return exp[p[1]]
            sub = tuple(_exp_pat(c, args, exp) for c in p[1:])
            nested = macro_expand_enode.get(p[0])
            if nested is not None:
                return _exp_pat(nested, sub, exp)
            return _canon((p[0], *sub))

        expanded = list(range(n_final))
        for nid in range(n_final):
            if not has_macro[nid]:
                continue
            en = nodes_v[nid]
            if heads_v[en[0]][0] == "macro":
                args = [expanded[c] for c in en[1:]]
                expanded[nid] = _exp_pat(macro_expand_enode[en[0]], args, expanded)
            else:
                expanded[nid] = _canon((en[0], *(expanded[c] for c in en[1:])))
        lossless = all(expanded[c] == o for c, o in zip(roots, orig_roots))
        if not lossless:
            raise AssertionError("N-ary E-Stitch lossless round-trip verification failed")

    total_after = sum(dag.sizes[r] for r in roots)
    depth_after = sum(dag.depths[r] for r in roots) / n_terms
    memo: Dict[int, Term] = {}
    comp_terms = [dag.to_term(r, memo) for r in roots] if materialize_terms else []
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return NaryCompressionResult(
        compressed_terms=comp_terms,
        corpus_size=n_terms,
        total_nodes_before=total_before,
        total_nodes_after=total_after,
        mean_depth_before=round(depth_before, 3),
        mean_depth_after=round(depth_after, 3),
        depth_collapse_k=round(depth_before / depth_after, 3) if depth_after > 0 else 1.0,
        node_compression_ratio=round(total_before / total_after, 3) if total_after > 0 else 1.0,
        macros=macros,
        macro_defs=macro_defs,
        elapsed_ms=elapsed_ms,
        lossless_verified=lossless,
        expansions_used=total_expansions,
    )


def expand_nary_term(t: Term, macro_defs: Dict[str, Term]) -> Term:
    """Losslessly expand `@M*` macro heads (whose bodies use `('$var', i)` holes) on any term tree."""
    if not isinstance(t, tuple) or not t:
        return t
    head = t[0]
    children = tuple(expand_nary_term(c, macro_defs) for c in t[1:])
    if isinstance(head, str) and head in macro_defs:
        pat = macro_defs[head]

        def _subst(p: Term) -> Term:
            if isinstance(p, tuple) and p:
                if p[0] == "$var":
                    return children[int(p[1])]
                return (p[0], *(_subst(c) for c in p[1:]))
            return p

        return expand_nary_term(_subst(pat), macro_defs)
    return (head, *children)


_AC_NARY_OPS = frozenset({"BinOp:Add", "BinOp:Mult", "BinOp:BitAnd", "BinOp:BitOr", "BinOp:BitXor", "BoolOp:And", "BoolOp:Or"})


def canonicalize_ac_nary_term(t: Term) -> Term:
    """Flatten & canonically sort AC AST nodes for order-invariant E-Stitch matching."""
    if not isinstance(t, tuple) or not t:
        return t
    head = t[0]
    ch = [canonicalize_ac_nary_term(c) for c in t[1:]]
    if isinstance(head, str) and head in _AC_NARY_OPS:
        flat: List[Term] = []
        for c in ch:
            if isinstance(c, tuple) and c and c[0] == head:
                flat.extend(c[1:])
            else:
                flat.append(c)
        flat.sort(key=repr)
        if len(flat) == 1:
            return flat[0]
        acc = flat[0]
        for nxt in flat[1:]:
            acc = (head, acc, nxt)
        return acc
    return (head, *ch)


def compress_terms_hierarchical(
    terms: Sequence[Term],
    *,
    rounds: int = 4,
    max_macros: int = 32,
    min_occurrences: int = 2,
    max_expansions_per_step: int = 900,
    ac_canon: bool = False,
) -> NaryCompressionResult:
    """Multi-round Wake-Sleep hierarchical N-ary E-Stitch (macro-over-macro depth collapse)."""
    t0 = time.perf_counter()
    base_terms = [canonicalize_ac_nary_term(t) for t in terms] if ac_canon else list(terms)
    cur_terms = list(base_terms)
    all_macros: List[NaryMacro] = []
    all_defs: Dict[str, Term] = {}
    round_results: List[Dict[str, Any]] = []
    orig_nodes = 0
    orig_depth = 0.0
    total_exp = 0
    for rnd in range(max(1, rounds)):
        res = compress_terms(
            cur_terms,
            max_macros=max_macros,
            min_occurrences=min_occurrences,
            max_expansions_per_step=max_expansions_per_step,
            materialize_terms=True,
            verify_lossless=True,
        )
        if rnd == 0:
            orig_nodes = res.total_nodes_before
            orig_depth = res.mean_depth_before
        total_exp += res.expansions_used
        if not res.macros:
            break
        round_results.append({
            "round": rnd,
            "macros": len(res.macros),
            "nodes_before": res.total_nodes_before,
            "nodes_after": res.total_nodes_after,
            "depth_before": res.mean_depth_before,
            "depth_after": res.mean_depth_after,
        })
        # Prefix round macro names cleanly so nested macro definitions never collide
        rnd_map = {m.name: f"@R{rnd}_{m.name.lstrip('@')}" for m in res.macros}
        def _rename(t: Term) -> Term:
            if not isinstance(t, tuple) or not t:
                return t
            h = rnd_map.get(t[0], t[0]) if isinstance(t[0], str) else t[0]
            return (h, *(_rename(c) for c in t[1:]))
        for old_nm, new_nm in rnd_map.items():
            all_defs[new_nm] = _rename(res.macro_defs[old_nm])
        for m in res.macros:
            new_nm = rnd_map[m.name]
            all_macros.append(
                NaryMacro(
                    name=new_nm,
                    pattern=all_defs[new_nm],
                    arity=m.arity,
                    occurrences=m.occurrences,
                    pattern_nodes=m.pattern_nodes,
                    net_nodes_saved=m.net_nodes_saved,
                    digest=m.digest,
                    head_key=("macro", new_nm),
                )
            )
        cur_terms = [_rename(ct) for ct in res.compressed_terms]
    dag_fin = NaryDag()
    fin_roots = [dag_fin.intern(t) for t in cur_terms]
    nodes_after = sum(dag_fin.sizes[r] for r in fin_roots)
    depth_after = sum(dag_fin.depths[r] for r in fin_roots) / max(1, len(cur_terms))
    lossless = all(expand_nary_term(ct, all_defs) == ot for ct, ot in zip(cur_terms, base_terms))
    if not lossless:
        raise AssertionError("Hierarchical N-ary E-Stitch lossless round-trip failed")
    return NaryCompressionResult(
        compressed_terms=cur_terms,
        corpus_size=len(terms),
        total_nodes_before=orig_nodes,
        total_nodes_after=nodes_after,
        mean_depth_before=round(orig_depth, 3),
        mean_depth_after=round(depth_after, 3),
        depth_collapse_k=round(orig_depth / depth_after, 3) if depth_after > 0 else 1.0,
        node_compression_ratio=round(orig_nodes / nodes_after, 3) if nodes_after > 0 else 1.0,
        macros=all_macros,
        macro_defs=all_defs,
        elapsed_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        lossless_verified=lossless,
        expansions_used=total_exp,
        round_results=round_results,
    )


_PURE_MACRO_BUILTINS = frozenset({
    "abs", "all", "any", "bool", "dict", "divmod", "enumerate", "float", "frozenset",
    "getattr", "hasattr", "int", "isinstance", "len", "list", "max", "min", "pow",
    "range", "reversed", "round", "set", "sorted", "str", "sum", "tuple", "zip",
})
_PURE_MACRO_METHODS = frozenset({
    "strip", "lstrip", "rstrip", "lower", "upper", "casefold", "split", "rsplit", "splitlines",
    "startswith", "endswith", "replace", "join", "title", "capitalize", "swapcase", "find",
    "rfind", "index", "count", "isdigit", "isalpha", "isalnum", "isspace", "islower", "isupper",
    "zfill", "format", "encode", "decode", "get", "keys", "values", "items", "copy",
    "bit_length", "conjugate", "is_integer",
})


def _is_pure_expr_template(node: ast.AST, hole_names: set[str]) -> bool:
    """Speculative search evaluates candidate expressions on live caller objects: only pure forms."""
    if isinstance(node, ast.Attribute):
        # Bare bound-method values (`d.get`, `xs.append`, `''.join`) are not data attributes.
        if node.attr in _PURE_MACRO_METHODS or node.attr in {
            "append", "add", "extend", "insert", "remove", "pop", "clear", "update", "sort", "reverse",
        }:
            return False
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name):
            if node.func.id not in _PURE_MACRO_BUILTINS:
                return False
        elif isinstance(node.func, ast.Attribute):
            if node.func.attr not in _PURE_MACRO_METHODS:
                return False
        else:
            return False
    if isinstance(node, (ast.Lambda, ast.Await, ast.Yield, ast.YieldFrom, ast.NamedExpr)):
        return False
    if isinstance(node, ast.Name) and not (node.id in hole_names or node.id in _PURE_MACRO_BUILTINS):
        # Local variable names specialized as constants (`lines[{0}]`, `m1 + {0}`) are not general
        # grammar productions; only holes and pure builtins/types may appear as free names.
        return False
    return all(_is_pure_expr_template(c, hole_names) for c in ast.iter_child_nodes(node))


def expression_macro_to_template(pattern: Term) -> Optional[Tuple[str, int, List[Tuple[int, int]]]]:
    """Convert an expression-level n-ary AST macro pattern into `(src_template, arity, repeated_pairs)`.

    `src_template` uses `{0}`, `{1}`, ... holes accepted by the live synthesizer's weight bank.
    Statement-only patterns (FunctionDef, Assign, If, Seq, ...) return None fail-closed.
    Repeated-hole pairs `(i, j)` tell the synthesizer those two slots MUST bind the same term.
    """
    holes: List[int] = []

    def _collect(t: Term) -> None:
        if isinstance(t, tuple) and t:
            if t[0] == "$var":
                holes.append(int(t[1]))
            else:
                for c in t[1:]:
                    _collect(c)

    _collect(pattern)
    if not holes:
        return None
    arity = max(holes) + 1
    try:
        node = python_ast_from_nary_term(pattern)
    except (ValueError, TypeError):
        return None
    if not isinstance(node, ast.expr):
        return None
    # Annotation-only constructs (typing subscriptions `list[T]`, PEP 604 unions `A | B`)
    # are not runtime value-producing idioms for program synthesis.
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return None
    if (
        isinstance(node, ast.Subscript)
        and isinstance(node.value, ast.Name)
        and node.value.id in {"list", "dict", "set", "tuple", "frozenset", "type"}
        and isinstance(node.slice, ast.Name)
    ):
        return None
    try:
        src = ast.unparse(ast.fix_missing_locations(node))
    except (KeyError, TypeError, ValueError, AttributeError):
        # Hole occupies an operator/context/identifier slot rather than an expression slot.
        return None
    check_src = src
    for i in range(arity):
        src = src.replace(f"__hole_{i}", "{%d}" % i)
        check_src = check_src.replace(f"__hole_{i}", f"__h{i}")
    try:
        parsed = ast.parse(check_src, mode="eval").body
    except SyntaxError:
        return None

    # Exact codec round-trip proof: re-encoding the parsed template with each hole bound to
    # `__h{i}` MUST reproduce `pattern` identically. This rejects any hole in an identifier,
    # operator, context, or non-expression slot instead of trusting `ast.unparse`.
    hole_terms = {
        i: python_ast_to_nary_term(ast.Name(id=f"__h{i}", ctx=ast.Load())) for i in range(arity)
    }

    def _subst_holes(t: Term) -> Term:
        if isinstance(t, tuple) and t:
            if t[0] == "$var":
                return hole_terms[int(t[1])]
            return (t[0], *(_subst_holes(c) for c in t[1:]))
        return t

    if python_ast_to_nary_term(parsed) != _subst_holes(pattern):
        return None
    if not _is_pure_expr_template(parsed, {f"__h{i}" for i in range(arity)}):
        return None

    src_holes = [int(tok) for tok in re_find_holes(src)]
    if set(src_holes) != set(range(arity)):
        return None
    first_slot: Dict[int, int] = {}
    repeated: List[Tuple[int, int]] = []
    for slot, h in enumerate(src_holes):
        if h in first_slot:
            repeated.append((first_slot[h], slot))
        else:
            first_slot[h] = slot
    return src, len(src_holes), repeated


def re_find_holes(src: str) -> List[str]:
    import re

    return re.findall(r"\{(\d+)\}", src)
