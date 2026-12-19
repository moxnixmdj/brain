"""Zero-Weight Slotted & Versioned E-Graph + SWE-RL Self-Play Morphism Engine.

Synthesizes ideas from:
- Slotted E-Graphs (PLDI 2025): alpha-equivalent slot canonicalization (`$s0, $s1, ...`)
  and commutative symmetry normalization so `a + b`, `c + d`, and `d + c` share one e-class.
- Versioned E-Graphs (PLDI 2026): lightweight branching equivalence relations (`version -> parent`)
  so candidate repair branches share the base term table without copying the e-graph.
- Meta SWE-RL (2025/2026): deterministic zero-weight bug-injection/repair self-play over
  local source corpora to induce reusable multi-hunk `SlottedMorphism` rewrites.
"""
from __future__ import annotations

import ast
import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

_COMMUTATIVE_AST = frozenset({"Add", "Mult", "BitAnd", "BitOr", "BitXor", "Eq", "NotEq"})


def _slot_canonical_ir(
    node: ast.AST,
    slot_map: Optional[Dict[str, str]] = None,
    *,
    preserve_builtins: bool = True,
) -> Tuple[Any, Dict[str, str]]:
    """Convert an AST subtree into a slot-canonical immutable IR tuple."""
    if slot_map is None:
        slot_map = {}

    def _slot_for(name: str) -> str:
        if preserve_builtins and name in (
            "None", "True", "False", "len", "isinstance", "str", "int", "float", "bool",
            "list", "dict", "set", "tuple", "frozenset", "ValueError", "TypeError", "KeyError",
            "RuntimeError", "IndexError", "AttributeError", "LookupError", "Exception",
            "any", "all", "min", "max", "sum", "sorted", "enumerate", "zip", "range",
        ):
            return f"B:{name}"
        if name not in slot_map:
            slot_map[name] = f"$s{len(slot_map)}"
        return slot_map[name]

    def _conv(n: Any) -> Any:
        if isinstance(n, ast.Name):
            return ("Slot", _slot_for(n.id))
        if isinstance(n, ast.Constant):
            return ("Const", type(n.value).__name__, repr(n.value))
        if isinstance(n, ast.Attribute):
            return ("Attr", _conv(n.value), n.attr)
        if isinstance(n, ast.BinOp):
            op_name = type(n.op).__name__
            lhs = _conv(n.left)
            rhs = _conv(n.right)
            if op_name in _COMMUTATIVE_AST and repr(rhs) < repr(lhs):
                lhs, rhs = rhs, lhs
            return ("BinOp", op_name, lhs, rhs)
        if isinstance(n, ast.Compare):
            left = _conv(n.left)
            ops = tuple(type(o).__name__ for o in n.ops)
            comps = tuple(_conv(c) for c in n.comparators)
            if len(ops) == 1 and ops[0] in _COMMUTATIVE_AST and repr(comps[0]) < repr(left):
                left, comps = comps[0], (left,)
            return ("Compare", left, ops, comps)
        if isinstance(n, ast.BoolOp):
            op_name = type(n.op).__name__
            vals = tuple(_conv(v) for v in n.values)
            return ("BoolOp", op_name, vals)
        if isinstance(n, ast.Call):
            fn = _conv(n.func)
            args = tuple(_conv(a) for a in n.args)
            kws = tuple((kw.arg, _conv(kw.value)) for kw in n.keywords)
            return ("Call", fn, args, kws)
        if isinstance(n, ast.Subscript):
            return ("Subscript", _conv(n.value), _conv(n.slice))
        if isinstance(n, ast.UnaryOp):
            return ("UnaryOp", type(n.op).__name__, _conv(n.operand))
        if isinstance(n, ast.IfExp):
            return ("IfExp", _conv(n.test), _conv(n.body), _conv(n.orelse))
        if isinstance(n, ast.AST):
            fields = []
            for fname, fval in ast.iter_fields(n):
                if fname == "ctx":
                    continue
                if isinstance(fval, list):
                    fields.append((fname, tuple(_conv(x) for x in fval)))
                elif isinstance(fval, ast.AST):
                    fields.append((fname, _conv(fval)))
                else:
                    fields.append((fname, fval))
            return (type(n).__name__, tuple(fields))
        return n

    return _conv(node), slot_map


def _match_ast_against_ir(
    node: ast.AST,
    ir: Any,
    env: Dict[str, ast.AST],
) -> bool:
    """Alpha-match a concrete AST subtree against a slot-canonical IR, binding `$sN -> AST`."""
    if not isinstance(ir, tuple) or not ir:
        return node == ir
    tag = ir[0]
    if tag == "Slot":
        slot_key = ir[1]
        if slot_key.startswith("B:"):
            return isinstance(node, ast.Name) and node.id == slot_key[2:]
        if slot_key in env:
            return ast.dump(env[slot_key], include_attributes=False) == ast.dump(node, include_attributes=False)
        env[slot_key] = node
        return True
    if tag == "Const":
        return isinstance(node, ast.Constant) and type(node.value).__name__ == ir[1] and repr(node.value) == ir[2]
    if tag == "Attr":
        return isinstance(node, ast.Attribute) and node.attr == ir[2] and _match_ast_against_ir(node.value, ir[1], env)
    if tag == "BinOp":
        if not (isinstance(node, ast.BinOp) and type(node.op).__name__ == ir[1]):
            return False
        snap = dict(env)
        if _match_ast_against_ir(node.left, ir[2], env) and _match_ast_against_ir(node.right, ir[3], env):
            return True
        if ir[1] in _COMMUTATIVE_AST:
            env.clear()
            env.update(snap)
            return _match_ast_against_ir(node.right, ir[2], env) and _match_ast_against_ir(node.left, ir[3], env)
        return False
    if tag == "Compare":
        if not isinstance(node, ast.Compare):
            return False
        ops = tuple(type(o).__name__ for o in node.ops)
        if ops != ir[2] or len(node.comparators) != len(ir[3]):
            return False
        snap = dict(env)
        if _match_ast_against_ir(node.left, ir[1], env) and all(
            _match_ast_against_ir(c, ci, env) for c, ci in zip(node.comparators, ir[3])
        ):
            return True
        if len(ops) == 1 and ops[0] in _COMMUTATIVE_AST:
            env.clear()
            env.update(snap)
            return _match_ast_against_ir(node.comparators[0], ir[1], env) and _match_ast_against_ir(node.left, ir[3][0], env)
        return False
    if tag == "BoolOp":
        if not (isinstance(node, ast.BoolOp) and type(node.op).__name__ == ir[1] and len(node.values) == len(ir[2])):
            return False
        return all(_match_ast_against_ir(v, vi, env) for v, vi in zip(node.values, ir[2]))
    if tag == "Call":
        if not (isinstance(node, ast.Call) and len(node.args) == len(ir[2]) and len(node.keywords) == len(ir[3])):
            return False
        if not _match_ast_against_ir(node.func, ir[1], env):
            return False
        if not all(_match_ast_against_ir(a, ai, env) for a, ai in zip(node.args, ir[2])):
            return False
        return all(kw.arg == kwi[0] and _match_ast_against_ir(kw.value, kwi[1], env) for kw, kwi in zip(node.keywords, ir[3]))
    if tag == "Subscript":
        return isinstance(node, ast.Subscript) and _match_ast_against_ir(node.value, ir[1], env) and _match_ast_against_ir(node.slice, ir[2], env)
    if tag == "UnaryOp":
        return isinstance(node, ast.UnaryOp) and type(node.op).__name__ == ir[1] and _match_ast_against_ir(node.operand, ir[2], env)
    if tag == "IfExp":
        return (
            isinstance(node, ast.IfExp)
            and _match_ast_against_ir(node.test, ir[1], env)
            and _match_ast_against_ir(node.body, ir[2], env)
            and _match_ast_against_ir(node.orelse, ir[3], env)
        )
    return False


def _ir_to_ast(ir: Any, env: Mapping[str, ast.AST]) -> Optional[ast.AST]:
    """Materialize a slot-canonical IR back into a concrete Python AST under `env`."""
    if not isinstance(ir, tuple) or not ir:
        return None
    tag = ir[0]
    if tag == "Slot":
        key = ir[1]
        if key.startswith("B:"):
            return ast.Name(id=key[2:], ctx=ast.Load())
        bound = env.get(key)
        return ast.parse(ast.unparse(bound), mode="eval").body if bound is not None else None
    if tag == "Const":
        return ast.Constant(value=ast.literal_eval(ir[2]))
    if tag == "Attr":
        val = _ir_to_ast(ir[1], env)
        return ast.Attribute(value=val, attr=ir[2], ctx=ast.Load()) if isinstance(val, ast.expr) else None
    if tag == "BinOp":
        l = _ir_to_ast(ir[2], env)
        r = _ir_to_ast(ir[3], env)
        op_cls = getattr(ast, ir[1], None)
        if isinstance(l, ast.expr) and isinstance(r, ast.expr) and op_cls is not None:
            return ast.BinOp(left=l, op=op_cls(), right=r)
        return None
    if tag == "Compare":
        l = _ir_to_ast(ir[1], env)
        ops = [getattr(ast, o)() for o in ir[2] if hasattr(ast, o)]
        comps = [_ir_to_ast(c, env) for c in ir[3]]
        if isinstance(l, ast.expr) and len(ops) == len(ir[2]) and all(isinstance(c, ast.expr) for c in comps):
            return ast.Compare(left=l, ops=ops, comparators=comps)  # type: ignore[arg-type]
        return None
    if tag == "BoolOp":
        op_cls = getattr(ast, ir[1], None)
        vals = [_ir_to_ast(v, env) for v in ir[2]]
        if op_cls is not None and all(isinstance(v, ast.expr) for v in vals):
            return ast.BoolOp(op=op_cls(), values=vals)  # type: ignore[arg-type]
        return None
    if tag == "Call":
        fn = _ir_to_ast(ir[1], env)
        args = [_ir_to_ast(a, env) for a in ir[2]]
        kws = [(k, _ir_to_ast(v, env)) for k, v in ir[3]]
        if isinstance(fn, ast.expr) and all(isinstance(a, ast.expr) for a in args) and all(isinstance(v, ast.expr) for _, v in kws):
            return ast.Call(func=fn, args=args, keywords=[ast.keyword(arg=k, value=v) for k, v in kws])  # type: ignore[arg-type]
        return None
    if tag == "Subscript":
        v = _ir_to_ast(ir[1], env)
        s = _ir_to_ast(ir[2], env)
        return ast.Subscript(value=v, slice=s, ctx=ast.Load()) if isinstance(v, ast.expr) and isinstance(s, ast.expr) else None
    if tag == "UnaryOp":
        op_cls = getattr(ast, ir[1], None)
        o = _ir_to_ast(ir[2], env)
        return ast.UnaryOp(op=op_cls(), operand=o) if op_cls is not None and isinstance(o, ast.expr) else None
    if tag == "IfExp":
        t = _ir_to_ast(ir[1], env)
        b = _ir_to_ast(ir[2], env)
        e = _ir_to_ast(ir[3], env)
        return ast.IfExp(test=t, body=b, orelse=e) if isinstance(t, ast.expr) and isinstance(b, ast.expr) and isinstance(e, ast.expr) else None
    return None


@dataclass(frozen=True)
class SlottedMorphism:
    """Alpha-slotted rewrite morphism applicable to single or multi-hunk sites."""

    rule_id: str
    lhs_ir: Any
    rhs_ir: Any
    count: int = 1
    kind: str = "expr"


class SlottedVersionedEGraph:
    """Branch-versioned e-graph with alpha-slotted canonicalization."""

    def __init__(self) -> None:
        self.term_to_id: Dict[Any, int] = {}
        self.id_to_term: List[Any] = []
        self.version_parents: List[Optional[int]] = [None]  # version 0 = root
        self.version_unions: List[Dict[int, int]] = [{}]
        self.morphisms: Dict[str, SlottedMorphism] = {}

    def intern_ast(self, node: ast.AST) -> Tuple[int, Any, Dict[str, str]]:
        ir, smap = _slot_canonical_ir(node)
        if ir not in self.term_to_id:
            cid = len(self.id_to_term)
            self.term_to_id[ir] = cid
            self.id_to_term.append(ir)
        return self.term_to_id[ir], ir, smap

    def branch_version(self, parent_version: int = 0) -> int:
        vid = len(self.version_parents)
        self.version_parents.append(parent_version)
        self.version_unions.append({})
        return vid

    def find(self, version: int, eclass_id: int) -> int:
        cur = eclass_id
        while True:
            nxt: Optional[int] = None
            v: Optional[int] = version
            while v is not None:
                tbl = self.version_unions[v]
                if cur in tbl:
                    nxt = tbl[cur]
                    break
                v = self.version_parents[v]
            if nxt is None or nxt == cur:
                return cur
            cur = nxt

    def union(self, version: int, a: int, b: int) -> int:
        ra = self.find(version, a)
        rb = self.find(version, b)
        if ra == rb:
            return ra
        lo, hi = (ra, rb) if ra < rb else (rb, ra)
        self.version_unions[version][hi] = lo
        return lo

    def learn_pair(self, before_src: str, after_src: str, version: int = 0) -> int:
        """Extract slot-canonical expression/condition morphisms from a `(before, after)` pair."""
        try:
            tb = ast.parse(before_src)
            ta = ast.parse(after_src)
        except SyntaxError:
            return 0
        added = 0
        b_fns = {n.name: n for n in ast.walk(tb) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        a_fns = {n.name: n for n in ast.walk(ta) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for fname, bfn in b_fns.items():
            afn = a_fns.get(fname)
            if afn is None or len(bfn.body) != len(afn.body):
                continue
            for bs, as_ in zip(bfn.body, afn.body):
                if ast.dump(bs, include_attributes=False) == ast.dump(as_, include_attributes=False):
                    continue
                b_exprs = [n for n in ast.walk(bs) if isinstance(n, ast.expr) and not isinstance(n, (ast.Name, ast.Constant))]
                a_exprs = [n for n in ast.walk(as_) if isinstance(n, ast.expr) and not isinstance(n, (ast.Name, ast.Constant))]
                if not b_exprs or not a_exprs:
                    continue
                lhs_node, rhs_node = b_exprs[0], a_exprs[0]
                lhs_ir, lmap = _slot_canonical_ir(lhs_node)
                rhs_ir, _ = _slot_canonical_ir(rhs_node, slot_map=dict(lmap))
                if lhs_ir == rhs_ir:
                    continue
                # Ensure every non-builtin slot in rhs_ir comes from lhs_ir
                rhs_slots = {x for x in _collect_slots(rhs_ir) if not x.startswith("B:")}
                lhs_slots = {x for x in _collect_slots(lhs_ir) if not x.startswith("B:")}
                if not rhs_slots.issubset(lhs_slots):
                    continue
                id_l, _, _ = self.intern_ast(lhs_node)
                id_r, _, _ = self.intern_ast(rhs_node)
                self.union(version, id_l, id_r)
                rid = hashlib.blake2b(repr((lhs_ir, rhs_ir)).encode("utf-8"), digest_size=6).hexdigest()
                if rid in self.morphisms:
                    prev = self.morphisms[rid]
                    self.morphisms[rid] = SlottedMorphism(rid, lhs_ir, rhs_ir, prev.count + 1, prev.kind)
                else:
                    self.morphisms[rid] = SlottedMorphism(rid, lhs_ir, rhs_ir, 1, "expr")
                added += 1
        return added

    def propose_multi_hunk_rewrites(
        self,
        source: str,
        *,
        focus_lines: Optional[Set[int]] = None,
        max_candidates: int = 16,
    ) -> List[Tuple[str, str, float]]:
        """Apply learned slotted morphisms uniformly across all matching sites (multi-hunk) and per-site."""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return []
        src_lines = source.splitlines(keepends=True)
        ranked = sorted(self.morphisms.values(), key=lambda m: -m.count)[:24]
        out: List[Tuple[str, str, float]] = []
        seen: Set[str] = {source}

        for m in ranked:
            hits: List[Tuple[int, int, int, int, str]] = []
            for node in ast.walk(tree):
                if not isinstance(node, ast.expr):
                    continue
                ln = int(getattr(node, "lineno", 0))
                if focus_lines and ln not in focus_lines:
                    continue
                env: Dict[str, ast.AST] = {}
                if _match_ast_against_ir(node, m.lhs_ir, env):
                    new_ast = _ir_to_ast(m.rhs_ir, env)
                    if new_ast is not None:
                        try:
                            repl = ast.unparse(new_ast)
                            lo = int(getattr(node, "lineno", 0))
                            hi = int(getattr(node, "end_lineno", lo) or lo)
                            c0 = int(getattr(node, "col_offset", 0))
                            c1 = int(getattr(node, "end_col_offset", c0) or c0)
                            if lo == hi and 1 <= lo <= len(src_lines):
                                hits.append((lo, c0, c1, m.count, repl))
                        except Exception:
                            continue
            if not hits:
                continue
            # Emit simultaneous multi-hunk rewrite if >=2 sites match, plus single-site rewrites
            if len(hits) >= 2:
                patched_lines = list(src_lines)
                # Apply right-to-left per line so column offsets stay valid
                for lo, c0, c1, _, repl in sorted(hits, key=lambda h: (h[0], h[1]), reverse=True):
                    ln_s = patched_lines[lo - 1]
                    patched_lines[lo - 1] = ln_s[:c0] + repl + ln_s[c1:]
                cand_multi = "".join(patched_lines)
                if cand_multi not in seen:
                    seen.add(cand_multi)
                    out.append((cand_multi, f"slotted_multi:{m.rule_id}x{len(hits)}", 2.35 + 0.05 * min(10, m.count)))
            for lo, c0, c1, _, repl in hits[:3]:
                patched_lines = list(src_lines)
                ln_s = patched_lines[lo - 1]
                patched_lines[lo - 1] = ln_s[:c0] + repl + ln_s[c1:]
                cand_one = "".join(patched_lines)
                if cand_one not in seen:
                    seen.add(cand_one)
                    out.append((cand_one, f"slotted:{m.rule_id}@L{lo}", 2.15 + 0.05 * min(10, m.count)))
            if len(out) >= max_candidates:
                break
        return out[:max_candidates]


def _collect_slots(ir: Any) -> Set[str]:
    out: Set[str] = set()
    if isinstance(ir, tuple):
        if len(ir) == 2 and ir[0] == "Slot" and isinstance(ir[1], str):
            out.add(ir[1])
        else:
            for item in ir:
                out.update(_collect_slots(item))
    return out


class SWERLSelfPlayMiner:
    """Zero-weight SWE-RL self-play bug-injector/solver mining `(mutant, clean)` pairs."""

    @staticmethod
    def inject_and_mine(
        sources: Sequence[str],
        egraph: Optional[SlottedVersionedEGraph] = None,
        *,
        max_pairs: int = 40,
    ) -> Tuple[SlottedVersionedEGraph, List[Tuple[str, str]]]:
        eg = egraph or SlottedVersionedEGraph()
        pairs: List[Tuple[str, str]] = []
        for src in sources:
            if len(pairs) >= max_pairs:
                break
            lines = src.splitlines(keepends=True)
            if not (4 <= len(lines) <= 400):
                continue
            for idx, ln in enumerate(lines):
                if len(pairs) >= max_pairs:
                    break
                mut_ln: Optional[str] = None
                if " is not None" in ln:
                    mut_ln = ln.replace(" is not None", "", 1)
                elif " <= " in ln:
                    mut_ln = ln.replace(" <= ", " < ", 1)
                elif " >= " in ln:
                    mut_ln = ln.replace(" >= ", " > ", 1)
                elif ".get(" in ln and ", " in ln:
                    # Drop fallback default inside .get(k, d) -> .get(k)
                    p0 = ln.find(".get(")
                    p1 = ln.find(")", p0)
                    if p0 != -1 and p1 != -1 and "," in ln[p0:p1]:
                        k_part = ln[p0 + 5 : p1].split(",", 1)[0]
                        mut_ln = ln[:p0] + f".get({k_part})" + ln[p1 + 1 :]
                if mut_ln and mut_ln != ln:
                    mut_src = "".join(lines[:idx] + [mut_ln] + lines[idx + 1 :])
                    try:
                        ast.parse(mut_src)
                        eg.learn_pair(mut_src, src)
                        pairs.append((mut_src, src))
                    except SyntaxError:
                        continue
        return eg, pairs
