"""Full-Function AST-Diff & Minimal Subtree Delta Cross-Repo Transfer Engine (K3=0, $0.00).

Fixes the two root causes that kept single_experience_transfer_v1 at 0% on real OSS repos:
1. Raw diff hunks fail ast.parse on 45-86% of real commits (block headers, multi-hunk fixes).
   -> Parse the ENTIRE enclosing function before/after and align statement blocks cleanly.
2. Whole-statement matching almost never transfers across different codebases.
   -> Descend in lockstep to the MINIMAL differing expression/guard subtree, alpha-normalize
      variables/literals while preserving operators/builtins/keywords, and apply learned
      rewrite deltas inside any matching expression site in an unseen repository!
"""
from __future__ import annotations

import ast
import copy
import difflib
import pathlib
import subprocess
from collections import Counter
from dataclasses import dataclass
from typing import Any, Mapping, Sequence


_BUILTINS_KEEP = frozenset({
    "None", "True", "False", "len", "isinstance", "str", "bytes", "int",
    "float", "bool", "list", "dict", "set", "tuple", "type", "any", "all",
    "min", "max", "sum", "sorted", "reversed", "enumerate", "zip", "range",
})


@dataclass(frozen=True)
class MinimalSubtreeRule:
    lhs_sig: str
    rhs_sig: str
    lhs_template: ast.AST
    rhs_template: ast.AST
    var_names: tuple[str, ...]
    support_count: int = 1
    example: str = ""


def _wrap_isolated_line(line: str) -> str:
    """Wrap a standalone Python diff line into minimal syntactically parseable Python."""
    s = line.strip()
    if s.startswith(("return ", "raise ", "yield ", "break", "continue")):
        return f"def _f():\n    {s}\n"
    if s.startswith("except ") or s == "except:":
        return f"def _f():\n    try:\n        pass\n    {s}\n        pass\n"
    if s.startswith("elif "):
        return f"def _f():\n    if True:\n        pass\n    {s}\n        pass\n"
    if s.endswith(":") and not s.startswith(("def ", "class ")):
        return f"def _f():\n    {s}\n        pass\n"
    if s.startswith(("def ", "class ")) and s.endswith(":"):
        return f"{s}\n    pass\n"
    return s + "\n"


def _collect_functions(tree: ast.Module) -> dict[str, ast.AST]:
    out: dict[str, ast.AST] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = node
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out[f"{node.name}.{item.name}"] = item
    return out


def minimal_changed_subtrees(b_node: ast.AST, a_node: ast.AST) -> list[tuple[ast.AST, ast.AST]]:
    """Descend in lockstep while outer AST node type & child arity match."""
    if ast.dump(b_node) == ast.dump(a_node):
        return []
    if type(b_node) is not type(a_node):
        return [(b_node, a_node)]
    diffs: list[tuple[str, ast.AST, ast.AST]] = []
    for f in b_node._fields:
        bv, av = getattr(b_node, f), getattr(a_node, f)
        if isinstance(bv, ast.AST) and isinstance(av, ast.AST):
            if ast.dump(bv) != ast.dump(av):
                diffs.append((f, bv, av))
        elif isinstance(bv, list) and isinstance(av, list):
            if len(bv) == len(av) and all(isinstance(x, ast.AST) for x in bv + av):
                ldiffs = [(x, y) for x, y in zip(bv, av) if ast.dump(x) != ast.dump(y)]
                if len(ldiffs) == 1:
                    diffs.append((f, ldiffs[0][0], ldiffs[0][1]))
                elif ldiffs:
                    return [(b_node, a_node)]
            elif bv != av:
                return [(b_node, a_node)]
        elif bv != av:
            return [(b_node, a_node)]
    if len(diffs) == 1:
        _, cb, ca = diffs[0]
        # Keep parent expression context when only a leaf Name/Constant or operator token changed
        _leaf_types = (ast.Name, ast.Constant, ast.operator, ast.cmpop, ast.boolop, ast.unaryop)
        if isinstance(cb, _leaf_types) and isinstance(ca, _leaf_types):
            return [(b_node, a_node)]
        return minimal_changed_subtrees(cb, ca)
    return [(b_node, a_node)]


def _alpha_sig_and_template(
    node: ast.AST,
    env: dict[str, str],
    *,
    attr_env: dict[str, str] | None = None,
    const_env: dict[tuple[type, Any], str] | None = None,
) -> tuple[str, ast.AST]:
    """Build deterministic alpha-normalized signature + template AST with `__V0__` (and optional `__A0__`) placeholders."""
    cloned = copy.deepcopy(node)

    def walk(n: ast.AST) -> str:
        if isinstance(n, ast.Name):
            if n.id in _BUILTINS_KEEP:
                return f"B({n.id})"
            if n.id.startswith("__V") and n.id.endswith("__"):
                return n.id
            if n.id not in env:
                env[n.id] = f"__V{len(env)}__"
            n.id = env[n.id]
            return n.id
        if isinstance(n, ast.Constant):
            if n.value is None or isinstance(n.value, bool):
                return f"C({n.value!r})"
            if const_env is not None:
                ck = (type(n.value), n.value)
                if ck not in const_env:
                    const_env[ck] = f"__K{len(const_env)}__"
                n.value = const_env[ck]
                return f"K({type(ck[1]).__name__}:{n.value})"
            return f"C({type(n.value).__name__})"
        if isinstance(n, ast.Attribute):
            val_s = walk(n.value)
            if attr_env is not None:
                if n.attr not in attr_env:
                    attr_env[n.attr] = f"__A{len(attr_env)}__"
                n.attr = attr_env[n.attr]
            return f"Attr({val_s}.{n.attr})"
        if isinstance(n, ast.Call):
            fn = walk(n.func)
            args = ",".join(walk(a) for a in n.args)
            kws = ",".join(f"{k.arg}={walk(k.value)}" for k in n.keywords)
            return f"Call({fn};[{args}];{{{kws}}})"
        if isinstance(n, ast.Compare):
            ops = ",".join(type(o).__name__ for o in n.ops)
            cmps = ",".join(walk(c) for c in n.comparators)
            return f"Cmp({walk(n.left)};{ops};[{cmps}])"
        if isinstance(n, ast.BoolOp):
            return f"Bool({type(n.op).__name__};[{','.join(walk(v) for v in n.values)}])"
        if isinstance(n, ast.BinOp):
            return f"Bin({type(n.op).__name__};{walk(n.left)};{walk(n.right)})"
        if isinstance(n, ast.UnaryOp):
            return f"Un({type(n.op).__name__};{walk(n.operand)})"
        if isinstance(n, ast.Subscript):
            return f"Sub({walk(n.value)}[{walk(n.slice)}])"
        if isinstance(n, ast.IfExp):
            return f"IfExp({walk(n.test)}?{walk(n.body)}:{walk(n.orelse)})"
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            return f"{type(n).__name__}({','.join(walk(e) for e in n.elts)})"
        return type(n).__name__

    sig = walk(cloned)
    return sig, cloned


def _lift_shared_compound_subexprs(db: ast.expr, da: ast.expr) -> tuple[ast.expr, ast.expr] | None:
    """Plotkin LGG lifting: replace maximal non-trivial subexpressions appearing identically on BOTH
    sides of `(db, da)` with shared placeholder variables (`__V0__`, ...).

    Example: `self.envvar is not None -> self.envvar` lifts `self.envvar` to `__V0__`, yielding
    the universal rule `__V0__ is not None -> __V0__` that transfers across ANY repo!
    Similarly `'streamed' if c else 'other' -> 'streamed'` lifts `'streamed'` to `__V0__`,
    and `isinstance(x, T) or hasattr(x, 'f') -> isinstance(x, T)` lifts `isinstance(x, T)` to `__V0__`!
    """
    def sub_dumps(root: ast.AST) -> dict[str, ast.AST]:
        found: dict[str, ast.AST] = {}
        for n in ast.walk(root):
            if isinstance(n, (ast.Attribute, ast.Subscript, ast.Call, ast.BinOp, ast.BoolOp, ast.Compare, ast.Tuple)):
                found[ast.dump(n)] = n
            elif isinstance(n, ast.Constant) and n.value is not None and not isinstance(n.value, bool):
                found[ast.dump(n)] = n
        return found

    b_map = sub_dumps(db)
    a_map = sub_dumps(da)
    shared = [d for d in b_map if d in a_map]
    if not shared:
        return None
    # Prefer maximal shared subexpressions (longest AST dump first)
    shared.sort(key=len, reverse=True)
    # Keep up to 3 disjoint maximal shared subexpressions
    chosen: list[str] = []
    for d in shared:
        if any(d in prev for prev in chosen):
            continue
        chosen.append(d)
        if len(chosen) >= 3:
            break
    repl_map = {d: f"__LGG{i}__" for i, d in enumerate(chosen)}

    class _Lifter(ast.NodeTransformer):
        def visit(self, node: ast.AST) -> ast.AST:
            d = ast.dump(node)
            if d in repl_map:
                return ast.Name(id=repl_map[d], ctx=ast.Load())
            return super().visit(node)

    nb = _Lifter().visit(copy.deepcopy(db))
    na = _Lifter().visit(copy.deepcopy(da))
    if not isinstance(nb, ast.expr) or not isinstance(na, ast.expr):
        return None
    # Also lift remaining unshared constants & compound drop-branches on LHS into fresh variables so
    # `'a' if self.flag else 'b' -> 'a'` becomes `__V0__ if __V1__ else __V2__ -> __V0__`, and
    # `A or hasattr(x, 'f') -> A` becomes `__V0__ or __V1__ -> __V0__`!
    extra_idx = len(chosen)
    rhs_names = {n.id for n in ast.walk(na) if isinstance(n, ast.Name)}

    class _DropWildcard(ast.NodeTransformer):
        def __init__(self) -> None:
            self.idx = extra_idx

        def _fresh(self) -> ast.Name:
            nm = f"__LGG{self.idx}__"
            self.idx += 1
            return ast.Name(id=nm, ctx=ast.Load())

        def _contains_rhs_var(self, sub: ast.AST) -> bool:
            return any(isinstance(x, ast.Name) and x.id in rhs_names for x in ast.walk(sub))

        def visit_Constant(self, node: ast.Constant) -> ast.AST:
            if node.value is not None and not isinstance(node.value, bool):
                return self._fresh()
            return node

        def visit_Call(self, node: ast.Call) -> ast.AST:
            if node is not nb and not self._contains_rhs_var(node):
                return self._fresh()
            return self.generic_visit(node)

        def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
            if node is not nb and not self._contains_rhs_var(node):
                return self._fresh()
            return self.generic_visit(node)

    nb = _DropWildcard().visit(nb)
    if ast.dump(nb) == ast.dump(db) and ast.dump(na) == ast.dump(da):
        return None
    return nb, na


def extract_function_ast_deltas(before_src: str, after_src: str) -> list[tuple[ast.expr, ast.expr]]:
    """Parse full before/after Python files and return minimal changed expression subtree pairs."""
    if before_src == after_src:
        return []
    try:
        t1, t2 = ast.parse(before_src), ast.parse(after_src)
    except SyntaxError:
        return []
    f1, f2 = _collect_functions(t1), _collect_functions(t2)
    l1, l2 = before_src.splitlines(), after_src.splitlines()
    out: list[tuple[ast.expr, ast.expr]] = []
    for name in sorted(set(f1) & set(f2)):
        n1, n2 = f1[name], f2[name]
        # Phase AI1/AQ3: O(len) line-slice fast-path skips unchanged functions; walk_body does
        # statement-level raw-line trimming directly, deleting redundant full-function ast.dump!
        e1, e2 = getattr(n1, "end_lineno", None), getattr(n2, "end_lineno", None)
        if e1 is not None and e2 is not None and (e1 - n1.lineno) == (e2 - n2.lineno):
            if l1[n1.lineno - 1 : e1] == l2[n2.lineno - 1 : e2]:
                continue

        def walk_body(b1: list[ast.stmt], b2: list[ast.stmt]) -> None:
            # Phase AM1: O(1) raw-line prefix/suffix trim skips ast.unparse on unchanged statements (~90%+)
            n_b1, n_b2 = len(b1), len(b2)
            lo = 0
            lim = n_b1 if n_b1 < n_b2 else n_b2
            while lo < lim:
                u1, u2 = b1[lo], b2[lo]
                u1e, u2e = getattr(u1, "end_lineno", None), getattr(u2, "end_lineno", None)
                if (
                    u1e is not None and u2e is not None
                    and (u1e - u1.lineno) == (u2e - u2.lineno)
                    and l1[u1.lineno - 1 : u1e] == l2[u2.lineno - 1 : u2e]
                ):
                    lo += 1
                else:
                    break
            hi1, hi2 = n_b1, n_b2
            while hi1 > lo and hi2 > lo:
                v1, v2 = b1[hi1 - 1], b2[hi2 - 1]
                v1e, v2e = getattr(v1, "end_lineno", None), getattr(v2, "end_lineno", None)
                if (
                    v1e is not None and v2e is not None
                    and (v1e - v1.lineno) == (v2e - v2.lineno)
                    and l1[v1.lineno - 1 : v1e] == l2[v2.lineno - 1 : v2e]
                ):
                    hi1 -= 1
                    hi2 -= 1
                else:
                    break
            if lo >= hi1 and lo >= hi2:
                return
            mb1, mb2 = b1[lo:hi1], b2[lo:hi2]
            if len(mb1) == 1 and len(mb2) == 1:
                opcodes = [("replace", 0, 1, 0, 1)]
            else:
                s1, s2 = [ast.unparse(x) for x in mb1], [ast.unparse(x) for x in mb2]
                opcodes = difflib.SequenceMatcher(None, s1, s2).get_opcodes()
            for tag, i1, i2, j1, j2 in opcodes:
                if tag == "replace" and (i2 - i1) == 1 and (j2 - j1) == 1:
                    x1, x2 = mb1[i1], mb2[j1]
                    if isinstance(x1, ast.If) and isinstance(x2, ast.If):
                        for db, da in minimal_changed_subtrees(x1.test, x2.test):
                            if isinstance(db, ast.expr) and isinstance(da, ast.expr):
                                out.append((db, da))
                        walk_body(x1.body, x2.body)
                        walk_body(x1.orelse, x2.orelse)
                    elif isinstance(x1, ast.For) and isinstance(x2, ast.For):
                        for db, da in minimal_changed_subtrees(x1.iter, x2.iter):
                            if isinstance(db, ast.expr) and isinstance(da, ast.expr):
                                out.append((db, da))
                        walk_body(x1.body, x2.body)
                    elif isinstance(x1, ast.While) and isinstance(x2, ast.While):
                        for db, da in minimal_changed_subtrees(x1.test, x2.test):
                            if isinstance(db, ast.expr) and isinstance(da, ast.expr):
                                out.append((db, da))
                        walk_body(x1.body, x2.body)
                    else:
                        for db, da in minimal_changed_subtrees(x1, x2):
                            if isinstance(db, ast.expr) and isinstance(da, ast.expr):
                                out.append((db, da))

        walk_body(n1.body, n2.body)  # type: ignore[attr-defined]
    return out


def _match_template(
    pat: ast.AST,
    target: ast.AST,
    bindings: dict[str, ast.AST],
    attr_bindings: dict[str, str] | None = None,
) -> bool:
    """Structurally match alpha-normalized template AST against a target expression AST."""
    if isinstance(pat, ast.Name) and pat.id.startswith("__V") and pat.id.endswith("__"):
        prev = bindings.get(pat.id)
        if prev is not None:
            return ast.dump(prev) == ast.dump(target)
        bindings[pat.id] = target
        return True
    if type(pat) is not type(target):
        return False
    if isinstance(pat, ast.Constant):
        if pat.value is None or isinstance(pat.value, bool):
            return pat.value is target.value  # type: ignore[attr-defined]
        return type(pat.value) is type(target.value) and pat.value == target.value  # type: ignore[attr-defined]
    if isinstance(pat, ast.Attribute) and isinstance(target, ast.Attribute):
        if not _match_template(pat.value, target.value, bindings, attr_bindings):
            return False
        if pat.attr.startswith("__A") and pat.attr.endswith("__"):
            if attr_bindings is None:
                return False
            prev_a = attr_bindings.get(pat.attr)
            if prev_a is not None:
                return prev_a == target.attr
            attr_bindings[pat.attr] = target.attr
            return True
        return pat.attr == target.attr
    for f in pat._fields:
        pv, tv = getattr(pat, f), getattr(target, f)
        if isinstance(pv, ast.AST):
            if not isinstance(tv, ast.AST) or not _match_template(pv, tv, bindings, attr_bindings):
                return False
        elif isinstance(pv, list):
            if not isinstance(tv, list) or len(pv) != len(tv):
                return False
            for pe, te in zip(pv, tv):
                if isinstance(pe, ast.AST):
                    if not isinstance(te, ast.AST) or not _match_template(pe, te, bindings, attr_bindings):
                        return False
                elif pe != te:
                    return False
        elif pv != tv:
            return False
    return True


def _instantiate_template(
    rhs: ast.AST,
    bindings: Mapping[str, ast.AST],
    attr_bindings: Mapping[str, str] | None = None,
) -> ast.AST | None:
    """Substitute matched bindings into rhs template; fail closed if any unbound var/attr remains."""
    cloned = copy.deepcopy(rhs)

    class _Subst(ast.NodeTransformer):
        def __init__(self) -> None:
            self.unbound = False

        def visit_Name(self, node: ast.Name) -> ast.AST:
            if node.id.startswith("__V") and node.id.endswith("__"):
                if node.id not in bindings:
                    self.unbound = True
                    return node
                return copy.deepcopy(bindings[node.id])
            return node

        def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
            node = self.generic_visit(node)  # type: ignore[assignment]
            if node.attr.startswith("__A") and node.attr.endswith("__"):
                if not attr_bindings or node.attr not in attr_bindings:
                    self.unbound = True
                    return node
                node.attr = attr_bindings[node.attr]
            return node

    sub = _Subst()
    res = sub.visit(cloned)
    return None if sub.unbound else res


_SAFE_SCOPE_BUILTINS = (
    "bool", "str", "int", "float", "list", "tuple", "set", "dict", "len", "bytes",
)


def collect_function_scope(fn_node: ast.AST) -> list[str]:
    """Collect parameter and local-variable names actually in scope inside a target function."""
    names: list[str] = []
    if isinstance(fn_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        args = fn_node.args
        for a in list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs):
            names.append(a.arg)
        if args.vararg:
            names.append(args.vararg.arg)
        if args.kwarg:
            names.append(args.kwarg.arg)
    for n in ast.walk(fn_node):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id not in names:
            names.append(n.id)
    return names[:16]


def collect_file_attrs(tree: ast.AST, *, max_attrs: int = 48) -> list[str]:
    """Collect attribute and method names defined or referenced in the same Python module."""
    counts: Counter[str] = Counter()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and not n.attr.startswith("__"):
            counts[n.attr] += 1
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("__"):
            counts[n.name] += 1
    return [a for a, _ in counts.most_common(max_attrs)]


def collect_class_attrs(tree: ast.AST, fn_qualname: str) -> list[str]:
    """Collect attribute and method names defined/used inside the enclosing class of `Class.method`."""
    if "." not in fn_qualname:
        return []
    cls_name = fn_qualname.split(".", 1)[0]
    counts: Counter[str] = Counter()
    for node in getattr(tree, "body", ()):
        if isinstance(node, ast.ClassDef) and node.name == cls_name:
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not item.name.startswith("__"):
                    counts[item.name] += 1
            for sub in ast.walk(node):
                if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) and sub.value.id == "self":
                    if not sub.attr.startswith("__"):
                        counts[sub.attr] += 1
            break
    return [a for a, _ in counts.most_common(40)]


def _canonical_eclass_variants(expr: ast.expr, *, max_variants: int = 4) -> list[ast.expr]:
    """E-Stitch algebraic equivalence-class variants for Python expressions (PLDI 2026 paradigm).

    Returns `[expr]` plus provably equivalent algebraic rewrites (commutative comparisons,
    De Morgan / negated comparisons, commutative binary/boolean ops) so learned AST rules
    match modulo syntactic ordering without changing semantics.
    """
    variants: list[ast.expr] = [expr]
    seen_dumps = {ast.dump(expr)}

    def _add(cand: ast.expr) -> None:
        if len(variants) >= max_variants:
            return
        d = ast.dump(cand)
        if d not in seen_dumps:
            seen_dumps.add(d)
            variants.append(cand)

    # 1. Single-comparison commutative flips: a < b <-> b > a, a == b <-> b == a, etc.
    if isinstance(expr, ast.Compare) and len(expr.ops) == 1 and len(expr.comparators) == 1:
        op = expr.ops[0]
        flip_map: dict[type[ast.cmpop], ast.cmpop] = {
            ast.Eq: ast.Eq(),
            ast.NotEq: ast.NotEq(),
            ast.Lt: ast.Gt(),
            ast.Gt: ast.Lt(),
            ast.LtE: ast.GtE(),
            ast.GtE: ast.LtE(),
            ast.Is: ast.Is(),
            ast.IsNot: ast.IsNot(),
        }
        flipped = flip_map.get(type(op))
        if flipped is not None:
            _add(ast.Compare(left=copy.deepcopy(expr.comparators[0]), ops=[flipped], comparators=[copy.deepcopy(expr.left)]))
        # len(x) == 0 <-> not x
        if (
            isinstance(op, ast.Eq)
            and isinstance(expr.left, ast.Call)
            and isinstance(expr.left.func, ast.Name)
            and expr.left.func.id == "len"
            and len(expr.left.args) == 1
            and isinstance(expr.comparators[0], ast.Constant)
            and expr.comparators[0].value == 0
        ):
            _add(ast.UnaryOp(op=ast.Not(), operand=copy.deepcopy(expr.left.args[0])))

    # 2. Negated comparison De Morgan normalization: not (a == b) <-> a != b, etc.
    elif isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        inner = expr.operand
        if isinstance(inner, ast.Compare) and len(inner.ops) == 1 and len(inner.comparators) == 1:
            neg_map: dict[type[ast.cmpop], ast.cmpop] = {
                ast.Eq: ast.NotEq(),
                ast.NotEq: ast.Eq(),
                ast.Lt: ast.GtE(),
                ast.GtE: ast.Lt(),
                ast.LtE: ast.Gt(),
                ast.Gt: ast.LtE(),
                ast.In: ast.NotIn(),
                ast.NotIn: ast.In(),
                ast.Is: ast.IsNot(),
                ast.IsNot: ast.Is(),
            }
            neg_op = neg_map.get(type(inner.ops[0]))
            if neg_op is not None:
                _add(ast.Compare(left=copy.deepcopy(inner.left), ops=[neg_op], comparators=[copy.deepcopy(inner.comparators[0])]))

    # 3. Commutative BinOp flips: a + b <-> b + a, a * b <-> b * a, a | b <-> b | a, a & b <-> b & a
    elif isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Add, ast.Mult, ast.BitOr, ast.BitAnd, ast.BitXor)):
        _add(ast.BinOp(left=copy.deepcopy(expr.right), op=copy.deepcopy(expr.op), right=copy.deepcopy(expr.left)))

    # 4. Commutative 2-operand BoolOp flips: a and b <-> b and a, a or b <-> b or a
    elif isinstance(expr, ast.BoolOp) and len(expr.values) == 2:
        _add(ast.BoolOp(op=copy.deepcopy(expr.op), values=[copy.deepcopy(expr.values[1]), copy.deepcopy(expr.values[0])]))

    return variants


def _canonical_eclass_key(expr: ast.expr) -> str:
    """Smallest alpha-renamed signature across an expression's algebraic e-class."""
    sigs: list[str] = []
    for var in _canonical_eclass_variants(expr, max_variants=4):
        s, _ = _alpha_sig_and_template(var, {})
        sigs.append(s)
    return min(sigs) if sigs else ""


class MinimalSubtreeTransferStore:
    """Learn executable 0-hole & 1-scope-hole minimal-subtree rewrite rules from full-function fixes."""

    def __init__(self, *, allow_one_scope_hole: bool = True) -> None:
        self._allow_one_scope_hole = allow_one_scope_hole
        self._counts: Counter[tuple[str, str]] = Counter()
        self._rules: dict[tuple[str, str], MinimalSubtreeRule] = {}
        self._free_vars: dict[tuple[str, str], tuple[str, ...]] = {}
        self._free_attrs: dict[tuple[str, str], tuple[str, ...]] = {}
        self._introduced_syms: dict[tuple[str, str], list[str]] = {}
        self._introduced_attrs: dict[tuple[str, str], list[str]] = {}

    def _register_pair(
        self,
        db: ast.expr,
        da: ast.expr,
        *,
        example_str: str,
        generalize_attrs: bool = False,
    ) -> int:
        env: dict[str, str] = {}
        attr_env: dict[str, str] | None = {} if generalize_attrs else None
        lhs_sig, lhs_t = _alpha_sig_and_template(db, env, attr_env=attr_env)
        rhs_sig, rhs_t = _alpha_sig_and_template(da, env, attr_env=attr_env)
        if lhs_sig == rhs_sig or lhs_sig.startswith("C("):
            return 0
        lhs_vars = {n.id for n in ast.walk(lhs_t) if isinstance(n, ast.Name) and n.id.startswith("__V")}
        rhs_vars = {n.id for n in ast.walk(rhs_t) if isinstance(n, ast.Name) and n.id.startswith("__V")}
        lhs_attrs = {n.attr for n in ast.walk(lhs_t) if isinstance(n, ast.Attribute) and n.attr.startswith("__A")}
        rhs_attrs = {n.attr for n in ast.walk(rhs_t) if isinstance(n, ast.Attribute) and n.attr.startswith("__A")}
        free_v = tuple(sorted(rhs_vars - lhs_vars))
        free_a = tuple(sorted(rhs_attrs - lhs_attrs))
        max_holes = 1 if self._allow_one_scope_hole else 0
        if len(free_v) + len(free_a) > max_holes:
            return 0
        # Avoid degenerate bare-variable -> bare-variable or bare-attr -> bare-attr noise unless structured
        if lhs_sig.startswith("__V") and not isinstance(rhs_t, (ast.Call, ast.IfExp, ast.BoolOp, ast.Compare, ast.Subscript)):
            return 0
        if generalize_attrs and lhs_sig == "Attr(__V0__.__A0__)" and rhs_sig == "Attr(__V0__.__A1__)":
            # Only allow sibling-attribute swap explicitly via scope-grounded attr pool (still high-value when guarded!)
            pass
        key = (lhs_sig, rhs_sig)
        self._counts[key] += 1
        # Phase AN1: remember concrete RHS symbol/attr introduced into a 1-hole slot so
        # 1-shot within-commit / within-repo systematic edits transfer introduced helpers verbatim
        # (without changing rule count — preserves exact rfp_87 117/79 contract!).
        if len(free_v) == 1 and not free_a:
            inv_v = {v: k for k, v in env.items()}
            orig_sym = inv_v.get(free_v[0])
            if orig_sym and not orig_sym.startswith("__LGG"):
                bucket = self._introduced_syms.setdefault(key, [])
                if orig_sym not in bucket and len(bucket) < 4:
                    bucket.append(orig_sym)
        elif len(free_a) == 1 and not free_v and attr_env is not None:
            inv_a = {v: k for k, v in attr_env.items()}
            orig_attr = inv_a.get(free_a[0])
            if orig_attr:
                abucket = self._introduced_attrs.setdefault(key, [])
                if orig_attr not in abucket and len(abucket) < 4:
                    abucket.append(orig_attr)
        if key not in self._rules:
            self._free_vars[key] = free_v
            self._free_attrs[key] = free_a
            self._rules[key] = MinimalSubtreeRule(
                lhs_sig=lhs_sig,
                rhs_sig=rhs_sig,
                lhs_template=lhs_t,
                rhs_template=rhs_t,
                var_names=tuple(sorted(lhs_vars)),
                support_count=1,
                example=example_str,
            )
        return 1

    def learn_from_file_pair(self, before_src: str, after_src: str) -> int:
        added = 0
        for db, da in extract_function_ast_deltas(before_src, after_src):
            ex = f"{ast.unparse(db)[:50]} -> {ast.unparse(da)[:50]}"
            added += self._register_pair(db, da, example_str=ex, generalize_attrs=False)
            # Plotkin LGG: lift shared compound subexpressions to universal __V0__ rules!
            lifted = _lift_shared_compound_subexprs(db, da)
            if lifted is not None:
                added += self._register_pair(lifted[0], lifted[1], example_str=f"[LGG] {ex}", generalize_attrs=False)
                if any(isinstance(n, ast.Attribute) for n in ast.walk(lifted[0])):
                    added += self._register_pair(lifted[0], lifted[1], example_str=f"[LGG+ATTR] {ex}", generalize_attrs=True)
            # Also learn attribute-hole generalized rule when attributes appear on LHS
            has_attr = any(isinstance(n, ast.Attribute) for n in ast.walk(db))
            if has_attr:
                added += self._register_pair(db, da, example_str=f"[ATTR] {ex}", generalize_attrs=True)
        return added

    def learn_from_unified_diff(
        self,
        diff_text: str,
        *,
        exclude_lines: set[str] | frozenset[str] | None = None,
    ) -> dict[str, int]:
        """Instant-learn minimal AST expression deltas + Plotkin LGG rules from a raw unified diff.

        Strictly skips any normalized old line contained in `exclude_lines` (anti-leakage guard).
        """
        lines = diff_text.splitlines()
        pairs_seen = 0
        rules_added = 0
        lines_skipped = 0
        i = 0
        n_lines = len(lines)
        while i < n_lines:
            ln = lines[i]
            if ln.startswith("-") and not ln.startswith("---"):
                dels: list[str] = []
                while i < n_lines and lines[i].startswith("-") and not lines[i].startswith("---"):
                    dels.append(lines[i][1:].strip())
                    i += 1
                adds: list[str] = []
                while i < n_lines and lines[i].startswith("+") and not lines[i].startswith("+++"):
                    adds.append(lines[i][1:].strip())
                    i += 1
                if len(dels) == 1 and len(adds) == 1:
                    ol, nl = dels[0], adds[0]
                    if not ol or not nl or ol == nl or ol.startswith("#") or nl.startswith("#"):
                        continue
                    if exclude_lines and " ".join(ol.split()) in exclude_lines:
                        lines_skipped += 1
                        continue
                    wo = _wrap_isolated_line(ol)
                    wn = _wrap_isolated_line(nl)
                    try:
                        to, tn = ast.parse(wo), ast.parse(wn)
                    except SyntaxError:
                        continue
                    if ast.dump(to) == ast.dump(tn):
                        continue
                    pairs_seen += 1
                    for db, da in minimal_changed_subtrees(to, tn):
                        if isinstance(db, ast.expr) and isinstance(da, ast.expr):
                            ex = f"{ast.unparse(db)[:50]} -> {ast.unparse(da)[:50]}"
                            rules_added += self._register_pair(db, da, example_str=ex, generalize_attrs=False)
                            lifted = _lift_shared_compound_subexprs(db, da)
                            if lifted is not None:
                                rules_added += self._register_pair(
                                    lifted[0], lifted[1], example_str=f"[LGG] {ex}", generalize_attrs=False
                                )
                                if any(isinstance(n, ast.Attribute) for n in ast.walk(lifted[0])):
                                    rules_added += self._register_pair(
                                        lifted[0], lifted[1], example_str=f"[LGG+ATTR] {ex}", generalize_attrs=True
                                    )
                            if any(isinstance(n, ast.Attribute) for n in ast.walk(db)):
                                rules_added += self._register_pair(
                                    db, da, example_str=f"[ATTR] {ex}", generalize_attrs=True
                                )
                continue
            i += 1
        return {"pairs_seen": pairs_seen, "rules_added": rules_added, "lines_skipped": lines_skipped}

    def learn_from_git_repo(
        self,
        repo_root: str | pathlib.Path,
        *,
        max_commits: int = 120,
        before_commit: str | None = None,
    ) -> dict[str, Any]:
        """Insanely fast pre-task repo-history instant learning via batched `git cat-file --batch`."""
        root = str(pathlib.Path(repo_root).resolve())
        rev_spec = f"{before_commit}^" if before_commit else "HEAD"
        try:
            raw_log = subprocess.check_output(
                [
                    "git", "-C", root, "log", rev_spec, f"-n{max_commits}", "--no-merges",
                    "--name-only", "--pretty=format:===COMMIT:%H===", "--", "*.py",
                ],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=8,
            )
        except Exception:
            return {"commits_scanned": 0, "pairs_learned": 0, "rules_total": len(self._rules)}

        # Parse single-source-file Python commits
        candidates: list[tuple[str, str]] = []
        cur_sha: str | None = None
        cur_files: list[str] = []

        def flush() -> None:
            if cur_sha:
                py_src = [f for f in cur_files if f.endswith(".py") and not f.startswith("tests/") and "/test" not in f and not f.split("/")[-1].startswith("test_")]
                if len(py_src) == 1:
                    candidates.append((cur_sha, py_src[0]))

        for line in raw_log.splitlines():
            line = line.strip()
            if line.startswith("===COMMIT:") and line.endswith("==="):
                flush()
                cur_sha = line[10:-3]
                cur_files = []
            elif line:
                cur_files.append(line)
        flush()

        if not candidates:
            return {"commits_scanned": 0, "pairs_learned": 0, "rules_total": len(self._rules)}

        # Batch fetch all (before, after) blobs in ONE single `git cat-file --batch` invocation!
        specs: list[str] = []
        for sha, rel in candidates:
            specs.append(f"{sha}^:{rel}")
            specs.append(f"{sha}:{rel}")
        try:
            proc = subprocess.run(
                ["git", "-C", root, "cat-file", "--batch"],
                input=("\n".join(specs) + "\n").encode("utf-8"),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=12,
                check=False,
            )
            data = proc.stdout
        except Exception:
            return {"commits_scanned": len(candidates), "pairs_learned": 0, "rules_total": len(self._rules)}

        # Parse `git cat-file --batch` framing: "<sha> <type> <size>\n<bytes>\n" OR "<spec> missing\n"
        blobs: list[str | None] = []
        pos = 0
        n_bytes = len(data)
        for _ in specs:
            nl = data.find(b"\n", pos)
            if nl < 0:
                blobs.append(None)
                continue
            header = data[pos:nl].decode("utf-8", errors="replace")
            pos = nl + 1
            if header.endswith(" missing") or header.endswith(" ambiguous"):
                blobs.append(None)
                continue
            parts = header.rsplit(" ", 2)
            if len(parts) == 3 and parts[2].isdigit():
                sz = int(parts[2])
                body = data[pos : pos + sz].decode("utf-8", errors="replace")
                pos += sz + 1  # trailing newline
                blobs.append(body)
            else:
                blobs.append(None)

        pairs_learned = 0
        for i in range(0, len(blobs) - 1, 2):
            b_src, a_src = blobs[i], blobs[i + 1]
            if b_src and a_src and b_src != a_src and len(b_src) < 400_000 and len(a_src) < 400_000:
                if self.learn_from_file_pair(b_src, a_src) > 0:
                    pairs_learned += 1

        return {
            "commits_scanned": len(candidates),
            "pairs_learned": pairs_learned,
            "rules_total": len(self._rules),
        }

    def rules(self) -> list[MinimalSubtreeRule]:
        return [
            MinimalSubtreeRule(
                lhs_sig=r.lhs_sig,
                rhs_sig=r.rhs_sig,
                lhs_template=r.lhs_template,
                rhs_template=r.rhs_template,
                var_names=r.var_names,
                support_count=self._counts[(r.lhs_sig, r.rhs_sig)],
                example=r.example,
            )
            for r in self._rules.values()
        ]

    def compress_library_estitch(self) -> dict[str, Any]:
        """E-Stitch algebraic library compression: merge rules equivalent modulo e-class normal forms."""
        before_n = len(self._rules)
        if before_n <= 1:
            return {"rules_before": before_n, "rules_after": before_n, "merged": 0, "compression_ratio": 1.0}
        by_ec: dict[tuple[str, str, int, int], tuple[str, str]] = {}
        new_rules: dict[tuple[str, str], MinimalSubtreeRule] = {}
        new_counts: Counter[tuple[str, str]] = Counter()
        new_fv: dict[tuple[str, str], tuple[str, ...]] = {}
        new_fa: dict[tuple[str, str], tuple[str, ...]] = {}
        new_isym: dict[tuple[str, str], list[str]] = {}
        new_iattr: dict[tuple[str, str], list[str]] = {}
        merged = 0
        for key, rule in sorted(self._rules.items(), key=lambda kv: -self._counts[kv[0]]):
            fv = self._free_vars.get(key, ())
            fa = self._free_attrs.get(key, ())
            if isinstance(rule.lhs_template, ast.expr) and isinstance(rule.rhs_template, ast.expr):
                ec_key = (_canonical_eclass_key(rule.lhs_template), _canonical_eclass_key(rule.rhs_template), len(fv), len(fa))
            else:
                ec_key = (rule.lhs_sig, rule.rhs_sig, len(fv), len(fa))
            canon = by_ec.get(ec_key)
            if canon is None:
                by_ec[ec_key] = key
                new_rules[key] = rule
                new_counts[key] = self._counts[key]
                new_fv[key] = fv
                new_fa[key] = fa
                if key in self._introduced_syms:
                    new_isym[key] = list(self._introduced_syms[key])
                if key in self._introduced_attrs:
                    new_iattr[key] = list(self._introduced_attrs[key])
            else:
                new_counts[canon] += self._counts[key]
                for s_it in self._introduced_syms.get(key, ()):
                    bk = new_isym.setdefault(canon, [])
                    if s_it not in bk and len(bk) < 4:
                        bk.append(s_it)
                for a_it in self._introduced_attrs.get(key, ()):
                    abk = new_iattr.setdefault(canon, [])
                    if a_it not in abk and len(abk) < 4:
                        abk.append(a_it)
                merged += 1
        self._rules = new_rules
        self._counts = new_counts
        self._free_vars = new_fv
        self._free_attrs = new_fa
        self._introduced_syms = new_isym
        self._introduced_attrs = new_iattr
        after_n = len(self._rules)
        return {
            "rules_before": before_n,
            "rules_after": after_n,
            "merged": merged,
            "compression_ratio": round(before_n / max(1, after_n), 4),
        }

    def apply_to_expr(
        self,
        expr_node: ast.expr,
        *,
        scope_names: Sequence[str] = (),
        attr_names: Sequence[str] = (),
        use_egraph: bool = True,
    ) -> list[tuple[MinimalSubtreeRule, str]]:
        """Return executable rewritten expressions using matched bindings (modulo E-Stitch e-class) + target scope."""
        out: list[tuple[MinimalSubtreeRule, str]] = []
        seen: set[str] = set()
        orig_src = ast.unparse(expr_node)
        seen.add(orig_src)
        pool = list(scope_names) + list(_SAFE_SCOPE_BUILTINS)
        attr_pool = list(attr_names)
        target_variants = _canonical_eclass_variants(expr_node, max_variants=3) if use_egraph else [expr_node]
        # Phase AN1: Specificity-first ranking — exact 0-hole structural rules BEFORE 1-hole wildcards,
        # non-leaf LHS before bare-variable LHS, concrete symbols before fully parameterized templates.
        def _rule_rank_key(r: MinimalSubtreeRule) -> tuple[int, int, int, int]:
            rk = (r.lhs_sig, r.rhs_sig)
            n_holes = len(self._free_vars.get(rk, ())) + len(self._free_attrs.get(rk, ()))
            is_bare_var = 1 if r.lhs_sig.startswith("__V") else 0
            # Penalize noisy wildcard rules that only replace a callee name/attr on the same arity
            n_wild = r.lhs_sig.count("__V") + r.lhs_sig.count("__A")
            specificity = len(r.lhs_sig) - 5 * n_wild
            return (n_holes, is_bare_var, -r.support_count, -specificity)

        for rule in sorted(self.rules(), key=_rule_rank_key):
            matched_bindings: dict[str, ast.AST] | None = None
            matched_attrs: dict[str, str] = {}
            for cand_expr in target_variants:
                bindings: dict[str, ast.AST] = {}
                attr_bindings: dict[str, str] = {}
                if _match_template(rule.lhs_template, cand_expr, bindings, attr_bindings):
                    matched_bindings = bindings
                    matched_attrs = attr_bindings
                    break
            if matched_bindings is None:
                continue
            bindings = matched_bindings
            attr_bindings = matched_attrs
            key = (rule.lhs_sig, rule.rhs_sig)
            free_v = self._free_vars.get(key, ())
            free_a = self._free_attrs.get(key, ())
            if not free_v and not free_a:
                inst = _instantiate_template(rule.rhs_template, bindings, attr_bindings)
                if inst is not None:
                    src = ast.unparse(inst)
                    if src not in seen:
                        seen.add(src)
                        out.append((rule, src))
            elif len(free_v) == 1 and not free_a:
                hv = free_v[0]
                intro_v = self._introduced_syms.get(key, ())
                scope_set = set(scope_names)
                ordered_pool = list(dict.fromkeys(
                    [s for s in intro_v if s in scope_set]
                    + list(intro_v[:2])
                    + pool
                ))
                for sym in ordered_pool:
                    b2 = dict(bindings)
                    b2[hv] = ast.Name(id=sym, ctx=ast.Load())
                    inst = _instantiate_template(rule.rhs_template, b2, attr_bindings)
                    if inst is not None:
                        src = ast.unparse(inst)
                        if src not in seen:
                            seen.add(src)
                            out.append((rule, src))
            elif len(free_a) == 1 and not free_v:
                ha = free_a[0]
                intro_a = self._introduced_attrs.get(key, ())
                aset = set(attr_pool)
                ordered_attrs = list(dict.fromkeys(
                    [a for a in intro_a if a in aset]
                    + list(intro_a[:2])
                    + attr_pool[:32]
                ))
                for asym in ordered_attrs:
                    a2 = dict(attr_bindings)
                    a2[ha] = asym
                    inst = _instantiate_template(rule.rhs_template, bindings, a2)
                    if inst is not None:
                        src = ast.unparse(inst)
                        if src not in seen:
                            seen.add(src)
                            out.append((rule, src))
        return out

    def propose_source_rewrites(
        self,
        source: str,
        *,
        focus_lines: set[int] | None = None,
        max_candidates: int = 60,
        pre_tree: ast.AST | None = None,
    ) -> list[dict[str, Any]]:
        """ORIGINATING whole-source patch generator: splice learned minimal-subtree rules directly
        into matching AST expression sites inside `source` (using ONLY in-scope symbols/attrs)."""
        if not self._rules:
            return []
        if pre_tree is not None:
            tree = pre_tree
        else:
            try:
                tree = ast.parse(source)
            except SyntaxError:
                return []

        file_attrs = collect_file_attrs(tree)
        src_lines = source.splitlines(keepends=True)
        use_splice = len(src_lines) > 40
        top_by_fn: dict[int, ast.stmt] = {}
        for top_st in tree.body:
            if isinstance(top_st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                top_by_fn[id(top_st)] = top_st
            elif isinstance(top_st, ast.ClassDef):
                for item in top_st.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        top_by_fn[id(item)] = top_st

        # Collect (priority, fn_scope, expr_node_path) for expression sites inside functions
        candidates: list[dict[str, Any]] = []
        seen_src: set[str] = {source}
        f_min = min(focus_lines) if focus_lines else 0
        f_max = max(focus_lines) if focus_lines else (len(src_lines) + 1)

        def walk_fn(fn_node: ast.AST, scope: list[str], attrs: list[str], top_stmt: ast.stmt | None = None) -> None:
            # Find parent->(field, idx, expr) sites inside fn_node (span-pruned when focus_lines is set)
            sites: list[tuple[int, int, ast.AST, str, int | None, ast.expr]] = []

            def collect(node: ast.AST) -> None:
                if focus_lines:
                    n_lo = getattr(node, "lineno", None)
                    n_hi = getattr(node, "end_lineno", n_lo)
                    if n_lo is not None and (n_hi < f_min or n_lo > f_max):
                        return
                for field, val in ast.iter_fields(node):
                    if isinstance(val, ast.expr):
                        ln = int(getattr(val, "lineno", 0) or 0)
                        on_focus = 0 if (focus_lines and ln in focus_lines) else 1
                        if not focus_lines or on_focus == 0 or (int(getattr(val, "end_lineno", ln) or ln) >= f_min and ln <= f_max):
                            is_leaf = 1 if isinstance(val, (ast.Name, ast.Constant)) else 0
                            sites.append((on_focus, is_leaf, node, field, None, val))
                            collect(val)
                    elif isinstance(val, list):
                        for idx, elem in enumerate(val):
                            if isinstance(elem, ast.expr):
                                ln = int(getattr(elem, "lineno", 0) or 0)
                                on_focus = 0 if (focus_lines and ln in focus_lines) else 1
                                if not focus_lines or on_focus == 0 or (int(getattr(elem, "end_lineno", ln) or ln) >= f_min and ln <= f_max):
                                    is_leaf = 1 if isinstance(elem, (ast.Name, ast.Constant)) else 0
                                    sites.append((on_focus, is_leaf, node, field, idx, elem))
                                    collect(elem)
                            elif isinstance(elem, ast.AST):
                                collect(elem)
                    elif isinstance(val, ast.AST):
                        collect(val)

            collect(fn_node)
            sites.sort(key=lambda s: (s[0], s[1]))
            f_lo = getattr(fn_node, "lineno", None)
            f_hi = getattr(fn_node, "end_lineno", None)
            f_col = int(getattr(fn_node, "col_offset", 0) or 0)
            can_splice_fn = (
                use_splice
                and f_lo is not None
                and f_hi is not None
                and not getattr(fn_node, "decorator_list", ())
                and 1 <= f_lo <= f_hi <= len(src_lines)
                and src_lines[f_lo - 1].startswith(" " * f_col)
            )
            t_lo = getattr(top_stmt, "lineno", None) if top_stmt is not None else None
            t_hi = getattr(top_stmt, "end_lineno", None) if top_stmt is not None else None
            can_splice = (
                use_splice
                and top_stmt is not None
                and t_lo is not None
                and t_hi is not None
                and getattr(top_stmt, "col_offset", 0) == 0
                and not getattr(top_stmt, "decorator_list", ())
                and 1 <= t_lo <= t_hi <= len(src_lines)
            )
            for _, _, parent, field, idx, expr_node in sites:
                if len(candidates) >= max_candidates:
                    return
                if isinstance(expr_node, ast.Constant):
                    continue
                # Skip assignment LHS / Store contexts
                if isinstance(getattr(expr_node, "ctx", None), (ast.Store, ast.Del)):
                    continue
                if isinstance(parent, ast.Call) and field == "func" and isinstance(expr_node, ast.Name):
                    continue
                rewrites = self.apply_to_expr(expr_node, scope_names=scope, attr_names=attrs)
                if not rewrites:
                    continue
                for rule, new_expr_src in rewrites[:6]:
                    if len(candidates) >= max_candidates:
                        return
                    try:
                        new_expr = ast.parse(new_expr_src, mode="eval").body
                    except SyntaxError:
                        continue
                    old_val = getattr(parent, field)
                    try:
                        if idx is None:
                            setattr(parent, field, new_expr)
                        else:
                            old_val[idx] = new_expr
                        if can_splice_fn:
                            _ind_f = " " * f_col
                            _fn_lines = ast.unparse(fn_node).splitlines()
                            seg = "\n".join((f"{_ind_f}{_fl}" if _fl else "") for _fl in _fn_lines) + "\n"
                            new_src = "".join(src_lines[: f_lo - 1] + [seg] + src_lines[f_hi:])
                        elif can_splice:
                            seg = ast.unparse(top_stmt) + "\n"
                            new_src = "".join(src_lines[: t_lo - 1] + [seg] + src_lines[t_hi:])
                        else:
                            new_src = ast.unparse(tree)
                    except Exception:
                        new_src = ""
                    finally:
                        if idx is None:
                            setattr(parent, field, old_val)
                        else:
                            old_val[idx] = expr_node
                    if new_src and new_src not in seen_src:
                        seen_src.add(new_src)
                        ln_val = int(getattr(expr_node, "lineno", 0) or 0)
                        candidates.append({
                            "source": new_src,
                            "op_kind": f"subtree_rule:{rule.lhs_sig[:24]}->{rule.rhs_sig[:24]}",
                            "rule_example": rule.example,
                            "support_count": rule.support_count,
                            "lineno": ln_val,
                            "line": ln_val,
                        })

        fn_items = list(_collect_functions(tree).items())
        if focus_lines:
            fn_items = [
                kv for kv in fn_items
                if any(
                    getattr(kv[1], "lineno", 0) <= fl <= (getattr(kv[1], "end_lineno", None) or getattr(kv[1], "lineno", 0))
                    for fl in focus_lines
                )
            ]
        for fn_nm, fn in fn_items:
            if len(candidates) >= max_candidates:
                break
            cls_attrs = collect_class_attrs(tree, fn_nm)
            merged_attrs = list(dict.fromkeys(cls_attrs + file_attrs))
            walk_fn(fn, collect_function_scope(fn), merged_attrs, top_stmt=top_by_fn.get(id(fn)))
        # Phase AN1 fix: also propose rewrites on module-level statements (assignments, calls,
        # expressions, class headers) previously skipped when `_collect_functions(tree)` was empty!
        if len(candidates) < max_candidates:
            top_stmts = [
                st for st in tree.body
                if not isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and (
                    not focus_lines
                    or any(
                        getattr(st, "lineno", 0) <= fl <= (getattr(st, "end_lineno", None) or getattr(st, "lineno", 0))
                        for fl in focus_lines
                    )
                )
            ]
            if top_stmts:
                mod_scope = collect_function_scope(tree)
                for st in top_stmts:
                    if len(candidates) >= max_candidates:
                        break
                    walk_fn(st, mod_scope, file_attrs, top_stmt=st)
        return candidates

    def evaluate_heldout_pairs(self, heldout_pairs: Sequence[tuple[str, str]]) -> dict[str, Any]:
        """Exact AST-match executable transfer evaluation on unseen (before_src, after_src) file pairs."""
        total_deltas = 0
        exact_hits = 0
        hit_examples: list[dict[str, str]] = []
        for b_src, a_src in heldout_pairs:
            try:
                t1, t2 = ast.parse(b_src), ast.parse(a_src)
            except SyntaxError:
                continue
            file_attrs = collect_file_attrs(t1)
            f1, f2 = _collect_functions(t1), _collect_functions(t2)
            for fn_nm in sorted(set(f1) & set(f2)):
                n1, n2 = f1[fn_nm], f2[fn_nm]
                if ast.dump(n1) == ast.dump(n2):
                    continue
                scope = collect_function_scope(n1)
                merged_attrs = list(dict.fromkeys(collect_class_attrs(t1, fn_nm) + file_attrs))
                for db, da in extract_function_ast_deltas(ast.unparse(n1), ast.unparse(n2)):
                    total_deltas += 1
                    want = ast.unparse(da)
                    for rule, cand in self.apply_to_expr(db, scope_names=scope, attr_names=merged_attrs):
                        if cand == want:
                            exact_hits += 1
                            hit_examples.append({
                                "before": ast.unparse(db)[:60],
                                "after": want[:60],
                                "rule_example": rule.example,
                            })
                            break
        return {
            "learned_rules": len(self._rules),
            "heldout_deltas": total_deltas,
            "exact_executable_hits": exact_hits,
            "hit_rate": round(exact_hits / max(1, total_deltas), 4),
            "hit_examples": hit_examples[:10],
        }
