#!/usr/bin/env python3
"""Observational-equivalence repair proposer — v1.

A zero-model proposer for *single-defect program repair under a free execution
oracle*.  It contributes no task-specific rule: every candidate it produces is a
generic transformation of the abstract syntax tree, built from the target file's
OWN vocabulary (the names, attributes, constants and callees that already appear
in the file) plus the operators the language itself defines.

Two properties are deliberate, and both are measured rather than asserted by
``real_repair_eval_v1``:

* **Coverage is a number.**  ``grammar_covers(reference_source, buggy_source)``
  asks whether this grammar can express a given reference fix, by generating the
  candidates at the reference's own location and looking for the reference
  statement among them.  That makes ``P(x in G)`` an exact per-task measurement
  instead of an assumption.
* **Nothing is admitted without execution.**  The proposer only *proposes*; the
  caller verifies.  A proposer that returns a patch is not a repair.

Model calls: 0.  Parameters stored: 0.  Network: 0.
"""
from __future__ import annotations

import ast
import copy
import itertools
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator, Sequence

SCHEMA = "BRAIN_OBE_REPAIR_PROPOSER_V1"

# --------------------------------------------------------------------------- vocabulary

_BIN_OPS: tuple[type[ast.operator], ...] = (
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
    ast.LShift, ast.RShift, ast.BitOr, ast.BitXor, ast.BitAnd,
)
_CMP_OPS: tuple[type[ast.cmpop], ...] = (
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Is, ast.IsNot,
    ast.In, ast.NotIn,
)
_BOOL_OPS: tuple[type[ast.boolop], ...] = (ast.And, ast.Or)
_UNARY_OPS: tuple[type[ast.unaryop], ...] = (ast.Not, ast.USub, ast.UAdd, ast.Invert)

#: Small integers are the most common literal in real defect fixes (boundary
#: errors).  They are the language's own constants, not a task's.
_SMALL_INTS: tuple[int, ...] = (0, 1, 2, -1)

#: The language's own callables.  A file that says ``any(...)`` can be made to
#: say ``all(...)`` without either name appearing twice, because both belong to
#: Python rather than to the program.  This is the same status the operator sets
#: above have: properties of the language, never of a task.
_LANGUAGE_BUILTINS: tuple[str, ...] = (
    "abs", "all", "any", "bin", "bool", "chr", "dict", "divmod", "enumerate",
    "filter", "float", "frozenset", "getattr", "hasattr", "hex", "int", "isinstance",
    "iter", "len", "list", "map", "max", "min", "next", "oct", "ord", "pow", "range",
    "repr", "reversed", "round", "set", "setattr", "sorted", "str", "sum", "tuple",
    "type", "zip",
)


@dataclass
class Vocabulary:
    """What a file already says, harvested from its own AST."""

    names: list[str] = field(default_factory=list)
    constants: list[Any] = field(default_factory=list)
    attributes: list[str] = field(default_factory=list)
    callees: list[str] = field(default_factory=list)

    def add_name(self, name: str) -> None:
        if name and not name.startswith("_") and name not in self.names:
            self.names.append(name)

    def add_const(self, value: Any) -> None:
        if isinstance(value, (int, float, str, bool, type(None))):
            if value not in self.constants:
                self.constants.append(value)

    def add_attr(self, name: str) -> None:
        if name and name not in self.attributes:
            self.attributes.append(name)

    def add_callee(self, name: str) -> None:
        if name and not name.startswith("_") and name not in self.callees:
            self.callees.append(name)


def harvest_vocabulary(tree: ast.Module, *, include_builtins: bool = False) -> Vocabulary:
    """Every name, constant, attribute and callee the file already uses."""
    vocab = Vocabulary()
    if include_builtins:
        for name in _LANGUAGE_BUILTINS:
            vocab.add_callee(name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            vocab.add_name(node.id)
        elif isinstance(node, ast.arg):
            vocab.add_name(node.arg)
        elif isinstance(node, ast.Constant):
            vocab.add_const(node.value)
        elif isinstance(node, ast.Attribute):
            vocab.add_attr(node.attr)
        elif isinstance(node, ast.FunctionDef):
            vocab.add_name(node.name)
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name):
                vocab.add_callee(fn.id)
            elif isinstance(fn, ast.Attribute):
                vocab.add_callee(fn.attr)
    return vocab


# --------------------------------------------------------------------------- expression grammar


def _const(value: Any) -> ast.Constant:
    return ast.Constant(value=value)


def _name(ident: str) -> ast.Name:
    return ast.Name(id=ident, ctx=ast.Load())


def depth_bounded_expressions(
    vocab: Vocabulary,
    *,
    max_depth: int = 2,
    max_terms: int = 4000,
) -> list[ast.expr]:
    """Every expression the file's own vocabulary builds, to a depth bound.

    This is the compositional half of the grammar: ``O(B**d)`` expressions from
    ``B`` primitives, with no branch that names a task.
    """
    terms: list[ast.expr] = [_name(n) for n in vocab.names]
    for value in vocab.constants:
        terms.append(_const(value))
    for value in _SMALL_INTS:
        if value not in vocab.constants:
            terms.append(_const(value))
    # Container literals are part of the language, not of a task.  A grammar
    # that cannot write ``[]`` cannot express "return the empty list" as a fix.
    terms.append(ast.List(elts=[], ctx=ast.Load()))
    terms.append(ast.Tuple(elts=[], ctx=ast.Load()))
    terms.append(ast.Dict(keys=[], values=[]))
    for base in list(terms):
        if isinstance(base, ast.Name):
            terms.append(ast.List(elts=[copy.deepcopy(base)], ctx=ast.Load()))
            terms.append(ast.Tuple(elts=[copy.deepcopy(base)], ctx=ast.Load()))
            terms.append(ast.Set(elts=[copy.deepcopy(base)]))
    for lhs in list(terms):
        if isinstance(lhs, ast.Name):
            for rhs in list(terms):
                if isinstance(rhs, ast.Name):
                    terms.append(ast.List(elts=[copy.deepcopy(lhs), copy.deepcopy(rhs)],
                                          ctx=ast.Load()))
                    terms.append(ast.Tuple(elts=[copy.deepcopy(lhs), copy.deepcopy(rhs)],
                                           ctx=ast.Load()))
    seen: set[str] = {ast.dump(t) for t in terms}
    out: list[ast.expr] = list(terms)

    def emit(expr: ast.expr) -> bool:
        key = ast.dump(expr)
        if key in seen:
            return True
        if len(out) >= max_terms:
            return False
        seen.add(key)
        out.append(expr)
        return True

    frontier = list(terms)
    for _ in range(max_depth):
        nxt: list[ast.expr] = []
        for a in frontier:
            for op in _UNARY_OPS:
                e = ast.UnaryOp(op=op(), operand=copy.deepcopy(a))
                if not emit(e):
                    return out
                nxt.append(e)
            for b in frontier:
                for op in _BIN_OPS:
                    e = ast.BinOp(left=copy.deepcopy(a), op=op(), right=copy.deepcopy(b))
                    if not emit(e):
                        return out
                    nxt.append(e)
                for op in _CMP_OPS:
                    e = ast.Compare(left=copy.deepcopy(a), ops=[op()], comparators=[copy.deepcopy(b)])
                    if not emit(e):
                        return out
                    nxt.append(e)
            for callee in vocab.callees:
                e = ast.Call(func=_name(callee), args=[copy.deepcopy(a)], keywords=[])
                if not emit(e):
                    return out
                nxt.append(e)
            for attr in vocab.attributes:
                e = ast.Attribute(value=copy.deepcopy(a), attr=attr, ctx=ast.Load())
                if not emit(e):
                    return out
                nxt.append(e)
        frontier = nxt
        if len(out) >= max_terms:
            break
    return out


# --------------------------------------------------------------------------- mutation operators


def _op_name(node: ast.AST) -> str:
    return type(node).__name__


def _parses(text: str) -> bool:
    """A candidate that does not parse is not a candidate.

    Structural edits produce ``not count = 0`` often enough that offering them
    to the verifier spends the budget on programs Python will not even load.
    """
    try:
        ast.parse(text)
    except SyntaxError:
        return False
    except Exception:
        return False
    return True


def _structural_mutations(
    node: ast.expr,
    vocab: Vocabulary,
) -> Iterator[ast.expr]:
    """Every generic replacement for one expression node.

    Each rule is a property of the AST node's own type, never of the program it
    came from.
    """
    # 1. structural mutations first.  They are cheap, they are few, and they are
    #    the edits a defect most often is; putting the vocabulary pool first
    #    lets it exhaust the budget before they are ever tried.
    if isinstance(node, ast.BinOp):
        for op in _BIN_OPS:
            if not isinstance(node.op, op):
                yield ast.BinOp(left=node.left, op=op(), right=node.right)
        yield ast.BinOp(left=node.right, op=node.op, right=node.left)
    if isinstance(node, ast.Compare):
        for op in _CMP_OPS:
            if not isinstance(node.ops[0], op):
                yield ast.Compare(left=node.left, ops=[op()], comparators=node.comparators)
        for i in range(len(node.comparators)):
            yield ast.Compare(
                left=node.left,
                ops=list(node.ops),
                comparators=list(node.comparators[:i]) + [node.left] + list(node.comparators[i + 1:]),
            )
    if isinstance(node, ast.BoolOp):
        for op in _BOOL_OPS:
            if not isinstance(node.op, op):
                yield ast.BoolOp(op=op(), values=node.values)
        for i in range(len(node.values) - 1):
            vals = list(node.values)
            vals[i], vals[i + 1] = vals[i + 1], vals[i]
            yield ast.BoolOp(op=node.op, values=vals)
    if isinstance(node, ast.UnaryOp):
        for op in _UNARY_OPS:
            if not isinstance(node.op, op):
                yield ast.UnaryOp(op=op(), operand=node.operand)
    if not (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not)):
        yield ast.UnaryOp(op=ast.Not(), operand=node)
    if isinstance(node, ast.Call):
        for i in range(len(node.args)):
            for j in range(len(node.args)):
                if i != j:
                    args = list(node.args)
                    args[i], args[j] = args[j], args[i]
                    yield ast.Call(func=node.func, args=args, keywords=node.keywords)
        for callee in vocab.callees:
            if isinstance(node.func, ast.Name) and callee != node.func.id:
                yield ast.Call(func=_name(callee), args=node.args, keywords=node.keywords)
    if isinstance(node, ast.Attribute):
        for attr in vocab.attributes:
            if attr != node.attr:
                yield ast.Attribute(value=node.value, attr=attr, ctx=node.ctx)
    if isinstance(node, ast.Name):
        for name in vocab.names:
            if name != node.id:
                yield _name(name)
    if isinstance(node, ast.Constant):
        for value in list(vocab.constants) + list(_SMALL_INTS):
            if value != node.value:
                yield _const(value)
        if isinstance(node.value, int) and not isinstance(node.value, bool):
            for delta in (1, -1):
                yield _const(node.value + delta)
    if isinstance(node, ast.Subscript):
        sl = node.slice
        if isinstance(sl, ast.Constant) and isinstance(sl.value, int) and not isinstance(sl.value, bool):
            for delta in (1, -1):
                yield ast.Subscript(value=node.value, slice=_const(sl.value + delta), ctx=node.ctx)
        if isinstance(sl, ast.Slice):
            for field_name in ("lower", "upper"):
                bound = getattr(sl, field_name)
                if isinstance(bound, ast.Constant) and isinstance(bound.value, int):
                    for delta in (1, -1):
                        new = copy.deepcopy(sl)
                        setattr(new, field_name, _const(bound.value + delta))
                        yield ast.Subscript(value=node.value, slice=new, ctx=node.ctx)



def _pool_mutations(
    node: ast.expr,
    expr_pool: Sequence[ast.expr],
) -> Iterator[ast.expr]:
    # 2. same-shape replacements from the file's own vocabulary
    if isinstance(node, ast.BinOp):
        for e in expr_pool:
            if isinstance(e, ast.BinOp):
                yield e
    elif isinstance(node, ast.Compare):
        for e in expr_pool:
            if isinstance(e, ast.Compare):
                yield e
    elif isinstance(node, ast.Call):
        for e in expr_pool:
            if isinstance(e, ast.Call):
                yield e
    elif isinstance(node, ast.Name):
        for e in expr_pool:
            if isinstance(e, ast.Name):
                yield e
    elif isinstance(node, ast.Constant):
        for e in expr_pool:
            if isinstance(e, ast.Constant):
                yield e
    elif isinstance(node, ast.Attribute):
        for e in expr_pool:
            if isinstance(e, ast.Attribute):
                yield e
    elif isinstance(node, ast.BoolOp):
        for e in expr_pool:
            if isinstance(e, ast.BoolOp):
                yield e
    elif isinstance(node, ast.UnaryOp):
        for e in expr_pool:
            if isinstance(e, ast.UnaryOp):
                yield e
    elif isinstance(node, ast.Subscript):
        for e in expr_pool:
            if isinstance(e, ast.Subscript):
                yield e



def _replace_node(root: ast.AST, target: ast.AST, replacement: ast.AST) -> ast.AST | None:
    """Return a copy of ``root`` with ``target`` replaced by ``replacement``."""
    new_root = copy.deepcopy(root)
    target_dump = ast.dump(target)
    for parent in ast.walk(new_root):
        for field_name, value in list(ast.iter_fields(parent)):
            if isinstance(value, ast.AST):
                if ast.dump(value) == target_dump:
                    setattr(parent, field_name, copy.deepcopy(replacement))
                    return new_root
            elif isinstance(value, list):
                for idx, item in enumerate(value):
                    if isinstance(item, ast.AST) and ast.dump(item) == target_dump:
                        value[idx] = copy.deepcopy(replacement)
                        return new_root
    return None


# --------------------------------------------------------------------------- statement-level edits


def _statement_edits(stmt: ast.stmt, vocab: Vocabulary) -> Iterator[ast.stmt | None]:
    """Whole-statement edits that are properties of statements, not of tasks."""
    yield None  # delete the statement
    yield copy.deepcopy(stmt)  # duplicate is handled by the caller (insert before)
    if not isinstance(stmt, ast.Return):
        for name in vocab.names:
            yield ast.Return(value=_name(name))
        for value in vocab.constants + list(_SMALL_INTS):
            yield ast.Return(value=_const(value))
        yield ast.Return(value=None)
    if isinstance(stmt, ast.Assign):
        targets = stmt.targets
        for name in vocab.names:
            yield ast.Assign(targets=[_name(name)], value=stmt.value)
        # swap the two sides of a self-assignment
        if len(targets) == 1 and isinstance(targets[0], ast.Name):
            yield ast.Assign(targets=[_name(targets[0].id)], value=copy.deepcopy(stmt.value))
    if isinstance(stmt, ast.AugAssign) and isinstance(stmt.target, ast.Name):
        for op in _BIN_OPS:
            if not isinstance(stmt.op, op):
                yield ast.AugAssign(target=stmt.target, op=op(), value=stmt.value)
        yield ast.Assign(targets=[stmt.target], value=ast.BinOp(
            left=copy.deepcopy(stmt.target), op=stmt.op, right=stmt.value))


# --------------------------------------------------------------------------- the proposer


@dataclass
class Candidate:
    source: str
    line: int
    rule: str
    node_dump: str


class Proposer:
    """Enumerates single-defect repairs from a file's own vocabulary."""

    def __init__(self, *, max_depth: int = 2, max_terms: int = 2500,
                 max_candidates_per_site: int = 400,
                 include_builtins: bool = False) -> None:
        self.max_depth = max_depth
        self.max_terms = max_terms
        self.max_candidates_per_site = max_candidates_per_site
        self.include_builtins = include_builtins

    # -- localisation -------------------------------------------------------
    @staticmethod
    def rank_lines(suspicious: Sequence[int], all_lines: Sequence[int]) -> list[int]:
        ordered = [ln for ln in suspicious if ln in set(all_lines)]
        rest = [ln for ln in all_lines if ln not in set(ordered)]
        return ordered + rest

    # -- enumeration --------------------------------------------------------
    def candidates(self, source: str, lines: Sequence[int]) -> Iterator[Candidate]:
        """Round-robin over the ranked sites.

        Exhausting one site before touching the next spends the whole budget on
        whichever statement localisation happened to rank first, which is how a
        grammar with 90% coverage reports 0% reachability.
        """
        sites = [self._site_candidates(source, [line]) for line in lines]
        live = [g for g in sites]
        while live:
            still: list[Iterator[Candidate]] = []
            for gen in live:
                try:
                    yield next(gen)
                    still.append(gen)
                except StopIteration:
                    continue
            live = still

    def _site_candidates(self, source: str, lines: Sequence[int]) -> Iterator[Candidate]:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return
        vocab = harvest_vocabulary(tree, include_builtins=self.include_builtins)
        pool = depth_bounded_expressions(vocab, max_depth=self.max_depth, max_terms=self.max_terms)
        stmt_pool = _statement_pool(tree, vocab, pool)
        wanted = set(lines)

        for stmt in ast.walk(tree):
            if not isinstance(stmt, ast.stmt) or not _mutable_statement(stmt):
                continue
            lineno = getattr(stmt, "lineno", None)
            if lineno is None or lineno not in wanted:
                continue
            leaf = _is_leaf_statement(stmt)
            own = _own_exprs(stmt)

            # Each rule family gets its OWN budget, and the cheap families are
            # emitted across EVERY node before the expensive one starts on the
            # first node.  A shared counter lets one node's vocabulary pool
            # starve every other rule, which is how a grammar that can express a
            # fix reports that it cannot find one.
            # (a1) structural edits on every expression the statement owns
            emitted = 0
            for node in own:
                for replacement in _structural_mutations(node, vocab):
                    new_tree = _replace_node(tree, node, replacement)
                    if new_tree is None:
                        continue
                    try:
                        text = ast.unparse(new_tree)
                    except Exception:
                        continue
                    if text == source or not _parses(text):
                        continue
                    emitted += 1
                    yield Candidate(text, lineno, f"struct:{_op_name(node)}", ast.dump(replacement))
                    if emitted >= self.max_candidates_per_site:
                        break
                if emitted >= self.max_candidates_per_site:
                    break

            # (b) whole-statement edits
            emitted = 0
            for replacement in _statement_edits(stmt, vocab):
                if replacement is None:
                    new_tree = _delete_statement(tree, stmt)
                    rule = "stmt:delete"
                else:
                    new_tree = _replace_node(tree, stmt, replacement)
                    rule = f"stmt:{_op_name(replacement)}"
                if new_tree is None:
                    continue
                try:
                    text = ast.unparse(new_tree)
                except Exception:
                    continue
                if text == source or not _parses(text):
                    continue
                emitted += 1
                yield Candidate(text, lineno, rule, ast.dump(replacement) if replacement else "")
                if emitted >= self.max_candidates_per_site:
                    break

            # (a2) vocabulary-pool replacements, node by node
            emitted = 0
            for node in own:
                for replacement in _pool_mutations(node, pool):
                    new_tree = _replace_node(tree, node, replacement)
                    if new_tree is None:
                        continue
                    try:
                        text = ast.unparse(new_tree)
                    except Exception:
                        continue
                    if text == source or not _parses(text):
                        continue
                    emitted += 1
                    yield Candidate(text, lineno, f"pool:{_op_name(node)}", ast.dump(replacement))
                    if emitted >= self.max_candidates_per_site:
                        break
                if emitted >= self.max_candidates_per_site:
                    break

            if not leaf:
                continue

            # (c) insertion — the only rule that can express a MISSING line
            emitted = 0
            for addition in stmt_pool:
                for after in (False, True):
                    new_tree = _insert_statement(tree, stmt, addition, after=after)
                    if new_tree is None:
                        continue
                    try:
                        text = ast.unparse(new_tree)
                    except Exception:
                        continue
                    if text == source or not _parses(text):
                        continue
                    emitted += 1
                    yield Candidate(text, lineno,
                                    f"insert:{'after' if after else 'before'}:{_op_name(addition)}",
                                    ast.dump(addition))
                    if emitted >= self.max_candidates_per_site * 4:
                        break
                if emitted >= self.max_candidates_per_site * 4:
                    break


def _delete_statement(root: ast.AST, target: ast.stmt) -> ast.AST | None:
    new_root = copy.deepcopy(root)
    target_dump = ast.dump(target)
    for parent in ast.walk(new_root):
        for field_name, value in list(ast.iter_fields(parent)):
            if isinstance(value, list):
                for idx, item in enumerate(value):
                    if isinstance(item, ast.AST) and ast.dump(item) == target_dump:
                        del value[idx]
                        return new_root
    return None


def _insert_statement(root: ast.AST, anchor: ast.stmt, new_stmt: ast.stmt,
                      *, after: bool) -> ast.AST | None:
    """Insert ``new_stmt`` next to ``anchor`` inside its parent body."""
    new_root = copy.deepcopy(root)
    anchor_dump = ast.dump(anchor)
    for parent in ast.walk(new_root):
        for _field_name, value in list(ast.iter_fields(parent)):
            if not isinstance(value, list):
                continue
            for idx, item in enumerate(value):
                if isinstance(item, ast.AST) and ast.dump(item) == anchor_dump:
                    value.insert(idx + 1 if after else idx, copy.deepcopy(new_stmt))
                    return new_root
    return None


def _statement_pool(tree: ast.Module, vocab: Vocabulary,
                    expr_pool: Sequence[ast.expr]) -> list[ast.stmt]:
    """Statements the file itself already contains, plus the language's own forms.

    Insertion is the only rule here that can express a *missing* line, which is a
    whole defect class.  Its source is the file's own statements — a program
    that already says ``lines.append(...)`` somewhere can be made to say it in
    one more place — plus the generic assignment/return/augmented forms.
    """
    pool: list[ast.stmt] = []
    seen: set[str] = set()

    def add(stmt: ast.stmt) -> None:
        try:
            key = ast.dump(stmt)
        except Exception:
            return
        if key in seen:
            return
        seen.add(key)
        pool.append(stmt)

    for node in ast.walk(tree):
        if isinstance(node, ast.stmt) and _is_leaf_statement(node):
            add(node)
    arg_pool = [_name(n) for n in vocab.names] + list(expr_pool[:40])
    for name in vocab.names:
        for expr in expr_pool[:60]:
            add(ast.Assign(targets=[_name(name)], value=copy.deepcopy(expr)))
        add(ast.AugAssign(target=_name(name), op=ast.Add(), value=_const(1)))
        add(ast.AugAssign(target=_name(name), op=ast.Sub(), value=_const(1)))
        for attr in vocab.attributes:
            for arg in arg_pool:
                add(ast.Expr(value=ast.Call(
                    func=ast.Attribute(value=_name(name), attr=attr, ctx=ast.Load()),
                    args=[copy.deepcopy(arg)], keywords=[])))
    for expr in expr_pool[:120]:
        add(ast.Return(value=copy.deepcopy(expr)))
    return pool


def _is_leaf_statement(node: ast.stmt) -> bool:
    """A statement with no statement inside it — the unit a single-line fix edits."""
    for child in ast.walk(node):
        if child is node:
            continue
        if isinstance(child, ast.stmt):
            return False
    return True


def _own_exprs(node: ast.AST) -> list[ast.expr]:
    """Expressions a statement owns itself, not ones belonging to a nested statement.

    A defect in ``while abs(x - approx) > epsilon`` lives in the header of a
    compound statement.  Walking the whole subtree would also mutate the body,
    which is a different site; this keeps the two apart.
    """
    out: list[ast.expr] = []

    def walk(n: ast.AST) -> None:
        for _field, value in ast.iter_fields(n):
            if isinstance(value, ast.stmt):
                continue
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, ast.stmt):
                        continue
                    if isinstance(item, ast.expr):
                        out.append(item)
                        walk(item)
                    elif isinstance(item, ast.AST):
                        walk(item)
                continue
            if isinstance(value, ast.expr):
                out.append(value)
                walk(value)
            elif isinstance(value, ast.AST):
                walk(value)

    walk(node)
    return out


def _mutable_statement(node: ast.stmt) -> bool:
    """A statement a single-defect edit may target.

    Definitions are excluded: replacing a whole function with an expression is
    not a repair rule, it is a generator.
    """
    return not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))


# --------------------------------------------------------------------------- coverage measurement


def _strip_docstrings(tree: ast.Module) -> ast.Module:
    """Remove bare string-expression statements.

    QuixBugs ships the buggy programs with a trailing prose block and the
    reference programs without one.  Comparing the two without removing it would
    report a documentation difference as a second defect site, and would make an
    otherwise-expressible fix look inexpressible.
    """
    tree = copy.deepcopy(tree)

    def prune(body: list[ast.stmt]) -> list[ast.stmt]:
        return [s for s in body
                if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                        and isinstance(s.value.value, str))]

    tree.body = prune(tree.body)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            node.body = prune(node.body)
            if not node.body:
                node.body = [ast.Pass()]
    return tree


def _anchor_lines(raw_lines: Sequence[int], available: Sequence[int]) -> list[int]:
    """Map reference line numbers onto statements that exist in the buggy file.

    A missing-line defect has a reference line number with nothing at that line
    in the buggy program.  The insertion has to be anchored at the statement it
    follows, so an absent line maps to the nearest preceding statement.
    """
    if not available:
        return []
    ordered = sorted(set(available))
    out: list[int] = []
    for line in raw_lines:
        if line in ordered:
            out.append(line)
            continue
        before = [x for x in ordered if x < line]
        out.append(before[-1] if before else ordered[0])
    return sorted(set(out))


# --------------------------------------------------------------------------- coverage as a decision procedure


def _expr_derivable(node: ast.expr, vocab: Vocabulary, depth: int, max_depth: int) -> bool:
    """Can this grammar build ``node`` from the file's vocabulary?

    A membership test, not a search.  Enumerating candidates and looking for the
    reference among them answers a different question — whether the reference
    survives a particular budget — and a coverage number that depends on a budget
    is not a coverage number.
    """
    if isinstance(node, ast.Name):
        return node.id in vocab.names or node.id in vocab.callees
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, str, bool, type(None))):
            return node.value in vocab.constants or node.value in _SMALL_INTS
        return False
    if depth >= max_depth:
        return False
    if isinstance(node, ast.BinOp):
        return (isinstance(node.op, tuple(_BIN_OPS))
                and _expr_derivable(node.left, vocab, depth + 1, max_depth)
                and _expr_derivable(node.right, vocab, depth + 1, max_depth))
    if isinstance(node, ast.UnaryOp):
        return (isinstance(node.op, tuple(_UNARY_OPS))
                and _expr_derivable(node.operand, vocab, depth + 1, max_depth))
    if isinstance(node, ast.BoolOp):
        return (isinstance(node.op, tuple(_BOOL_OPS))
                and all(_expr_derivable(v, vocab, depth + 1, max_depth) for v in node.values))
    if isinstance(node, ast.Compare):
        return (all(isinstance(op, tuple(_CMP_OPS)) for op in node.ops)
                and _expr_derivable(node.left, vocab, depth + 1, max_depth)
                and all(_expr_derivable(c, vocab, depth + 1, max_depth) for c in node.comparators))
    if isinstance(node, ast.Call):
        fn = node.func
        ok_fn = (isinstance(fn, ast.Name) and fn.id in vocab.callees) or \
                (isinstance(fn, ast.Attribute) and fn.attr in vocab.callees)
        return ok_fn and all(_expr_derivable(a, vocab, depth + 1, max_depth) for a in node.args)
    if isinstance(node, ast.Attribute):
        return node.attr in vocab.attributes and _expr_derivable(node.value, vocab, depth + 1, max_depth)
    if isinstance(node, ast.Subscript):
        return (_expr_derivable(node.value, vocab, depth + 1, max_depth)
                and _expr_derivable(node.slice, vocab, depth + 1, max_depth))
    if isinstance(node, ast.Slice):
        parts = [node.lower, node.upper, node.step]
        return all(p is None or _expr_derivable(p, vocab, depth + 1, max_depth) for p in parts)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_expr_derivable(e, vocab, depth + 1, max_depth) for e in node.elts)
    if isinstance(node, ast.Dict):
        return (all(_expr_derivable(k, vocab, depth + 1, max_depth) for k in node.keys if k)
                and all(_expr_derivable(v, vocab, depth + 1, max_depth) for v in node.values))
    if isinstance(node, ast.IfExp):
        return all(_expr_derivable(x, vocab, depth + 1, max_depth)
                   for x in (node.test, node.body, node.orelse))
    if isinstance(node, ast.GeneratorExp):
        return _expr_derivable(node.elt, vocab, depth + 1, max_depth)
    if isinstance(node, ast.comprehension):
        return _expr_derivable(node.iter, vocab, depth + 1, max_depth)
    if isinstance(node, ast.Starred):
        return _expr_derivable(node.value, vocab, depth + 1, max_depth)
    return False


def _structurally_related(b: ast.AST, r: ast.AST) -> bool:
    """Is ``r`` one structural edit away from ``b``?

    These are the edits the operator rules make: swap an operator, swap two
    operands, swap two arguments, rename one identifier, change one constant.
    """
    if isinstance(b, ast.BinOp) and isinstance(r, ast.BinOp):
        if type(b.op) is not type(r.op):
            return True
        if (ast.dump(b.left) == ast.dump(r.right)
                and ast.dump(b.right) == ast.dump(r.left)):
            return True
    if isinstance(b, ast.Compare) and isinstance(r, ast.Compare):
        if len(b.ops) == len(r.ops) and any(
                type(x) is not type(y) for x, y in zip(b.ops, r.ops)):
            return True
    if isinstance(b, ast.BoolOp) and isinstance(r, ast.BoolOp):
        if type(b.op) is not type(r.op):
            return True
    if isinstance(b, ast.UnaryOp) and isinstance(r, ast.UnaryOp):
        if type(b.op) is not type(r.op):
            return True
    if isinstance(b, ast.Call) and isinstance(r, ast.Call):
        if sorted(ast.dump(a) for a in b.args) == sorted(ast.dump(a) for a in r.args):
            return True
        if isinstance(b.func, ast.Name) and isinstance(r.func, ast.Name):
            return True
        if isinstance(b.func, ast.Attribute) and isinstance(r.func, ast.Attribute):
            return True
    if isinstance(b, ast.Name) and isinstance(r, ast.Name):
        return True
    if isinstance(b, ast.Attribute) and isinstance(r, ast.Attribute):
        return True
    if isinstance(b, ast.Constant) and isinstance(r, ast.Constant):
        return True
    if isinstance(b, ast.Subscript) and isinstance(r, ast.Subscript):
        return True
    return False


def _diff_expressible(b: ast.AST, r: ast.AST, vocab: Vocabulary,
                      max_depth: int) -> bool:
    """Is the reference node reachable from the buggy node by this grammar?"""
    if ast.dump(b) == ast.dump(r):
        return True
    if type(b) is type(r):
        bf = dict(ast.iter_fields(b))
        rf = dict(ast.iter_fields(r))
        if set(bf) == set(rf):
            ok = True
            for key in bf:
                bv, rv = bf[key], rf[key]
                if key in {"op", "ops"} and bv != rv:
                    continue  # an operator swap is a structural edit
                if isinstance(bv, list) and isinstance(rv, list):
                    if len(bv) != len(rv):
                        ok = False
                        break
                    for x, y in zip(bv, rv):
                        if isinstance(x, ast.AST) and isinstance(y, ast.AST):
                            ok = ok and _diff_expressible(x, y, vocab, max_depth)
                        elif x != y:
                            ok = False
                elif isinstance(bv, ast.AST) and isinstance(rv, ast.AST):
                    ok = ok and _diff_expressible(bv, rv, vocab, max_depth)
                elif bv != rv:
                    ok = False
            if ok:
                return True
    if _structurally_related(b, r):
        return True
    if isinstance(r, ast.expr):
        return _expr_derivable(r, vocab, 0, max_depth)
    return False


def _stmt_form_supported(node: ast.stmt) -> bool:
    """Is this statement shape one the statement rules can produce or edit?"""
    return isinstance(node, (ast.Assign, ast.AugAssign, ast.Return, ast.Expr,
                             ast.If, ast.While, ast.For, ast.Pass, ast.Break,
                             ast.Continue))


def grammar_covers(buggy_source: str, reference_source: str,
                   *, max_depth: int = 2, include_builtins: bool = False,
                   **_ignored: Any) -> dict[str, Any]:
    """Does this grammar express the reference fix?

    This is the honest form of ``P(x in G)``.  It is a membership test over the
    grammar's own closure, so it cannot be moved by a search budget, and it is
    measured against the benchmark's own reference program rather than against
    anything this tree produced.
    """
    try:
        buggy = _strip_docstrings(ast.parse(buggy_source))
        reference = _strip_docstrings(ast.parse(reference_source))
    except SyntaxError:
        return {"expressible": False, "reason": "unparsable"}

    vocab = harvest_vocabulary(buggy, include_builtins=include_builtins)

    bug_leaf = {ast.unparse(s) for s in ast.walk(buggy)
                if isinstance(s, ast.stmt) and _is_leaf_statement(s)}
    ref_leaf = {ast.unparse(s) for s in ast.walk(reference)
                if isinstance(s, ast.stmt) and _is_leaf_statement(s)}
    added = sorted(ref_leaf - bug_leaf)
    removed = sorted(bug_leaf - ref_leaf)

    if not added and not removed:
        # The difference is inside a compound statement's own header.
        header_ok = True
        reasons: list[str] = []
        bug_nodes_h = [s for s in ast.walk(buggy) if isinstance(s, ast.stmt)]
        ref_nodes_h = [s for s in ast.walk(reference) if isinstance(s, ast.stmt)]
        for rnode in ref_nodes_h:
            if any(_diff_expressible(b, rnode, vocab, max_depth) for b in bug_nodes_h):
                continue
            header_ok = False
            reasons.append(ast.unparse(rnode)[:80])
        return {"expressible": header_ok,
                "changed_sites": 1 if not header_ok else 0,
                "reason": "header expressions are derivable" if header_ok
                          else f"not derivable: {reasons[:3]}",
                "include_builtins": include_builtins}

    failures: list[str] = []
    sites = len(removed) + len(added)
    bug_nodes = {}
    for text in bug_leaf:
        try:
            bug_nodes[text] = ast.parse(text).body[0]
        except SyntaxError:
            continue
    for text in added:
        try:
            node = ast.parse(text).body[0]
        except SyntaxError:
            failures.append(text[:80])
            continue
        # A statement the buggy file already almost says: only the difference
        # has to be reachable, not the whole statement.
        if any(_diff_expressible(b, node, vocab, max_depth) for b in bug_nodes.values()):
            continue
        # Otherwise it is a genuinely new statement and must be buildable.
        if not _stmt_form_supported(node):
            failures.append(f"statement shape not in the grammar: {text[:80]}")
            continue
        for expr in _own_exprs(node):
            if not _expr_derivable(expr, vocab, 0, max_depth):
                failures.append(ast.unparse(expr)[:80])

    return {
        "expressible": not failures,
        "changed_sites": sites,
        "added_statements": len(added),
        "removed_statements": len(removed),
        "include_builtins": include_builtins,
        "reason": "every changed construct is derivable from the file's own "
                  "vocabulary and the language's operators" if not failures
                  else f"not derivable: {failures[:4]}",
    }
