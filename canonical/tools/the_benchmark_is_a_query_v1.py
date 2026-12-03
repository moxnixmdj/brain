#!/usr/bin/env python3
"""The benchmark is a query: real fixes mined from real histories, measured against a declared grammar.

WHAT THIS DELETES
-----------------
Every stored benchmark in this tree. A stored task set is a possession: it can be memorised, it can be
taught to, it goes stale, and its score stops measuring anything. The same law that deleted the world
model (r27: the successor is had, not predicted) and the repertoire (r29: the catalogue is re-derived
from the machine in 47 s) deletes the benchmark here: **a real repository's own history is an
unbounded supply of real, external, never-designed-against tasks with a verifier the repository
itself supplies.** This tool mines them on demand, and measures the two factors of the pre-action
gate that a hand-written probe cannot measure honestly:

    P_real(pass) = P(x in G) x P(found | x in G, T_max) x P(sound | found)

Factor 1 -- P(x in G), GRAMMAR COVERAGE -- is measured by asking, for every real fix, whether the
fix's edit script is inside a *task-independent* grammar whose atoms are only what the task itself
supplies (the changed source file, the changed test files, Python's builtins). An edit that
introduces an identifier or call that exists nowhere in the task is **invention**, and no
enumerative search over supplied atoms can produce it. That is the honest version of the question
Phase 11 answered by assumption.

Factor 2 -- P(found | x in G, T_max), REACHABILITY -- is measured combinatorially, not by running
anything: the declared grammar's candidate count at the real edit's own site (the ceiling with
perfect localisation) and over the whole file (the floor with none). Those two numbers bracket the
budget any search must pay, and they are computed from the file's own AST.

Factor 3 is NOT measured here. This tool never runs a test. It measures the gold patch's reach, which
is a LOWER BOUND on real performance (a different patch may pass the tests earlier), and it says so.

WHAT THIS IS NOT
----------------
Not a solver, not a capability claim, not a receipt of anything passing. It measures the size of the
space a solver would have to cross, on tasks nobody in this repository chose.

Authority NONE. Producer-run measurement. No model, no parameters, no network at analysis time
(one clone per repository at mining time).

Usage:
    python3 canonical/tools/the_benchmark_is_a_query_v1.py --receipt /tmp/receipt.json
    python3 canonical/tools/the_benchmark_is_a_query_v1.py --repos mahmoud/boltons --max-tasks 20
"""
from __future__ import annotations

import argparse
import ast
import builtins
import collections
import difflib
import json
import math
import pathlib
import subprocess
import sys
import time
from typing import Any, Sequence

SCHEMA = "BRAIN_THE_BENCHMARK_IS_A_QUERY_V1"
ROOT = pathlib.Path(__file__).resolve().parents[2]

DEFAULT_REPOS: tuple[str, ...] = (
    "mahmoud/boltons",
    "more-itertools/more-itertools",
    "pallets/click",
    "pallets/itsdangerous",
    "pypa/packaging",
    "tqdm/tqdm",
    "jd/tenacity",
    "marshmallow-code/marshmallow",
    "jazzband/prettytable",
    "python-attrs/attrs",
)

# --------------------------------------------------------------------------------------
# The declared grammar. Fixed before any repository is read. No per-task, per-repo or
# per-identifier branch exists anywhere in this file: the repositories are an input.
# --------------------------------------------------------------------------------------

#: operators an operator-swap may produce, by the class of site they apply to
OP_CLASSES: dict[str, tuple[str, ...]] = {
    "BinOp": ("Add", "Sub", "Mult", "Div", "FloorDiv", "Mod", "Pow", "LShift", "RShift",
              "BitOr", "BitXor", "BitAnd", "MatMult"),
    "UnaryOp": ("UAdd", "USub", "Not", "Invert"),
    "BoolOp": ("And", "Or"),
    "AugAssign": ("Add", "Sub", "Mult", "Div", "FloorDiv", "Mod", "Pow", "LShift", "RShift",
                  "BitOr", "BitXor", "BitAnd"),
}
#: every comparison operator is interchangeable with every other at a Compare site
COMPARE_OPS: tuple[str, ...] = ("Eq", "NotEq", "Lt", "LtE", "Gt", "GtE", "Is", "IsNot", "In", "NotIn")
#: fixed unary wrappers an expression site may be wrapped in
WRAPPERS: tuple[str, ...] = ("not", "-", "+", "~", "abs", "len", "bool", "int", "float", "str",
                             "list", "tuple", "set", "dict", "sorted", "reversed", "sum", "max",
                             "min", "any", "all", "round", "is None", "is not None")
#: binary pairings over two atoms
PAIR_OPS: tuple[str, ...] = ("+", "-", "*", "/", "//", "%", "**", "<", "<=", ">", ">=", "==", "!=",
                             "and", "or", "in", "is")
#: statement templates an insertion may produce (atoms fill the holes)
STMT_TEMPLATES: tuple[str, ...] = ("{a} = {b}", "{a} += {b}", "{a} -= {b}", "return {a}",
                                   "raise {a}", "pass", "continue", "break", "{a}({b})",
                                   "del {a}", "assert {a}")
#: guards an insertion may produce before a statement
GUARD_BODIES: tuple[str, ...] = ("pass", "return", "continue", "break", "raise", "the statement")

#: edit kinds the grammar can produce. Everything else is outside G.
GRAMMAR_KINDS: frozenset[str] = frozenset({
    "identifier-substitution", "literal-substitution", "operator-swap", "attribute-substitution",
    "call-target-substitution", "keyword-rename", "parameter-rename", "definition-rename",
    "import-rename", "detail-substitution", "delete-statement", "delete-expression",
    "guard-insertion", "insert-statement", "insert-expression", "structural-substitution",
})

BUILTIN_NAMES: frozenset[str] = frozenset(
    {n for n in dir(builtins) if not n.startswith("_")} | {"self", "cls", "__name__", "__file__", "__doc__"})
BUILTIN_CONSTS: frozenset[str] = frozenset(
    {"None", "True", "False", "0", "1", "2", "0.0", "1.0", "''", '""', "[]", "{}", "()", "...", "b''"})


# --------------------------------------------------------------------------------------
# AST flattening and labelling
# --------------------------------------------------------------------------------------

class Flat:
    """Preorder flattening of an AST with parent links and subtree sizes."""

    __slots__ = ("nodes", "parent", "field", "index", "depth", "_size", "_children")

    def __init__(self, tree: ast.AST) -> None:
        self.nodes: list[ast.AST] = []
        self.parent: list[int] = []
        self.field: list[str | None] = []
        self.index: list[int | None] = []
        self.depth: list[int] = []
        self._walk(tree, -1, None, None, 0)
        self._size: list[int] | None = None
        self._children: list[list[int]] | None = None

    def _walk(self, node: ast.AST, parent: int, field: str | None, index: int | None, depth: int) -> None:
        me = len(self.nodes)
        self.nodes.append(node)
        self.parent.append(parent)
        self.field.append(field)
        self.index.append(index)
        self.depth.append(depth)
        for name, value in ast.iter_fields(node):
            if isinstance(value, list):
                for i, child in enumerate(value):
                    if isinstance(child, ast.AST):
                        self._walk(child, me, name, i, depth + 1)
            elif isinstance(value, ast.AST):
                self._walk(value, me, name, None, depth + 1)

    def subtree_size(self, i: int) -> int:
        if self._size is None:
            n = len(self.nodes)
            sizes = [1] * n
            for idx in range(n - 1, -1, -1):
                p = self.parent[idx]
                if p >= 0:
                    sizes[p] += sizes[idx]
            self._size = sizes
        return self._size[i]

    def children_of(self, i: int) -> list[int]:
        if self._children is None:
            children: list[list[int]] = [[] for _ in self.nodes]
            for idx, p in enumerate(self.parent):
                if p >= 0:
                    children[p].append(idx)
            self._children = children
        return self._children[i]


def shape(node: ast.AST) -> str:
    """Structural shape. Operator tokens share one shape so that an operator change is a detail
    change at its parent expression, not a structural rewrite of the subtree."""
    if isinstance(node, ast.operator):
        return "operator"
    if isinstance(node, ast.unaryop):
        return "unaryop"
    if isinstance(node, ast.boolop):
        return "boolop"
    if isinstance(node, ast.cmpop):
        return "cmpop"
    return type(node).__name__


def detail(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Constant):
        return repr(node.value)
    if isinstance(node, (ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.AugAssign)):
        return type(node.op).__name__
    if isinstance(node, ast.Compare):
        return ",".join(type(o).__name__ for o in node.ops)
    if isinstance(node, ast.Call):
        return ast.dump(node.func)
    if isinstance(node, ast.keyword):
        return node.arg or "**"
    if isinstance(node, ast.arg):
        return node.arg
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name
    if isinstance(node, ast.alias):
        return (node.asname or node.name).split(".")[0]
    return ""


def full(node: ast.AST) -> str:
    return shape(node) + "|" + detail(node)


def atoms_of(tree: ast.AST) -> list[str]:
    """Every identifier, attribute, definition name, parameter, keyword, import and constant in a tree."""
    counts: collections.Counter[str] = collections.Counter()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name):
            counts[n.id] += 1
        elif isinstance(n, ast.Attribute):
            counts[n.attr] += 1
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            counts[n.name] += 1
        elif isinstance(n, ast.arg):
            counts[n.arg] += 1
        elif isinstance(n, ast.keyword) and n.arg:
            counts[n.arg] += 1
        elif isinstance(n, ast.alias):
            counts[(n.asname or n.name).split(".")[0]] += 1
        elif isinstance(n, ast.Constant) and isinstance(n.value, (int, float, complex, str, bytes, bool, type(None))):
            counts[repr(n.value)] += 1
    return [k for k, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


def strip_docstrings(tree: ast.AST) -> ast.AST:
    """Remove docstrings. A docstring edit is documentation, not a change to what the program does."""
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if not isinstance(body, list) or not body:
            continue
        first = body[0]
        if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)):
            del body[0]
            if not body and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                body.append(ast.Pass())
    return tree


def operator_class_of_insertion(node: ast.AST) -> str:
    """Which declared operator produces an inserted node, judged by the node's own shape."""
    if isinstance(node, ast.If):
        return "GUARD"
    if isinstance(node, ast.stmt):
        return "INSERT"
    if isinstance(node, (ast.Name, ast.Constant, ast.Attribute)):
        return "SUB"
    if isinstance(node, ast.UnaryOp):
        return "WRAP"
    if isinstance(node, (ast.BinOp, ast.Compare, ast.BoolOp)):
        return "PAIR"
    if isinstance(node, ast.Call):
        func = node.func
        name = func.id if isinstance(func, ast.Name) else None
        if name in WRAPPERS and len(node.args) == 1 and not node.keywords:
            return "WRAP"
        return "CALLNEW"
    return "EXPRESSIVE"


#: operator classes whose candidate count at one site is O(|A|) rather than O(|A|^2)
CHEAP_CLASSES: frozenset[str] = frozenset({"SUB", "OP", "WRAP", "DEL", "CALLARG"})


def operator_class_of_edit(kind: str, after_node: ast.AST | None) -> str:
    if kind in {"identifier-substitution", "literal-substitution", "attribute-substitution",
                "call-target-substitution", "keyword-rename", "parameter-rename",
                "definition-rename", "import-rename", "detail-substitution"}:
        return "SUB"
    if kind == "operator-swap":
        return "OP"
    if kind in {"delete-statement", "delete-expression"}:
        return "DEL"
    if kind == "structural-substitution":
        return "EXPRESSIVE"
    return operator_class_of_insertion(after_node) if after_node is not None else "EXPRESSIVE"


def is_atom_available(atom: str, available: frozenset[str]) -> bool:
    if atom in available:
        return True
    if atom in BUILTIN_NAMES or atom in BUILTIN_CONSTS:
        return True
    # a call target is dumped as an expression; accept it if every name inside it is available
    if atom.startswith("Name(") or atom.startswith("Attribute("):
        try:
            node = ast.parse(atom, mode="eval").body
        except SyntaxError:
            return False
        return all(is_atom_available(a, available) for a in atoms_of(node))
    return False


# --------------------------------------------------------------------------------------
# The edit script between two versions of one file
# --------------------------------------------------------------------------------------

def kind_of_substitution(before: ast.AST, after: ast.AST) -> str:
    if shape(before) != shape(after):
        return "structural-substitution"
    if isinstance(before, (ast.operator, ast.unaryop, ast.boolop, ast.cmpop)):
        return "operator-swap"
    if isinstance(before, (ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.AugAssign)):
        return "operator-swap"
    if isinstance(before, ast.Name):
        return "identifier-substitution"
    if isinstance(before, ast.Constant):
        return "literal-substitution"
    if isinstance(before, ast.Attribute):
        return "attribute-substitution"
    if isinstance(before, ast.Call):
        return "call-target-substitution"
    if isinstance(before, ast.keyword):
        return "keyword-rename"
    if isinstance(before, ast.arg):
        return "parameter-rename"
    if isinstance(before, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return "definition-rename"
    if isinstance(before, ast.alias):
        return "import-rename"
    return "detail-substitution"


#: nodes whose own detail is not determined by their children, so a change to it is an edit at the node
OWN_DETAIL: tuple[type, ...] = (ast.Attribute, ast.keyword, ast.alias, ast.arg, ast.FunctionDef,
                                ast.AsyncFunctionDef, ast.ClassDef, ast.Name, ast.Constant)


def is_token(node: ast.AST) -> bool:
    """Context and operator tokens are representation, not program text: never an edit of their own."""
    return isinstance(node, (ast.expr_context, ast.operator, ast.unaryop, ast.boolop, ast.cmpop))


def _edit(kind: str, cls: str, site: int, site_shape: str, before: str, after: str,
          after_atoms: Sequence[str], size: int) -> dict[str, Any]:
    return {"kind": kind, "class": cls, "site": site, "site_shape": site_shape, "before": before,
            "after": after, "after_atoms": sorted(after_atoms), "size": size}


def aligned_edits(fb: Flat, i: int, fa: Flat, j: int, out: list[dict[str, Any]]) -> None:
    """The minimal edits between two subtrees of identical shape, found by descending where they differ."""
    b, a = fb.nodes[i], fa.nodes[j]
    if full(b) == full(a):
        return
    if shape(b) != shape(a):
        out.append(_edit("structural-substitution", "EXPRESSIVE", i, shape(b), detail(b), detail(a),
                         atoms_of(a), fb.subtree_size(i)))
        return
    bc = fb.children_of(i)
    ac = fa.children_of(j)
    if len(bc) != len(ac):
        out.append(_edit("structural-substitution", "EXPRESSIVE", i, shape(b), detail(b), detail(a),
                         atoms_of(a), fb.subtree_size(i)))
        return
    if all(full(fb.nodes[x]) == full(fa.nodes[y]) for x, y in zip(bc, ac)):
        # the difference is this node's own detail
        if isinstance(b, (ast.operator, ast.unaryop, ast.boolop, ast.cmpop)):
            p = fb.parent[i]
            out.append(_edit("operator-swap", "OP", p, shape(fb.nodes[p]), detail(b), detail(a), [], 1))
        else:
            kind = kind_of_substitution(b, a)
            out.append(_edit(kind, operator_class_of_edit(kind, a), i, shape(b), detail(b), detail(a),
                             atoms_of(a), fb.subtree_size(i)))
        return
    if isinstance(b, (ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.AugAssign)) and detail(b) != detail(a):
        # the operator tokens themselves carry no distinguishing label, so the change is read here
        out.append(_edit("operator-swap", "OP", i, shape(b), detail(b), detail(a), [], 1))
    elif isinstance(b, OWN_DETAIL) and detail(b) != detail(a):
        kind = kind_of_substitution(b, a)
        out.append(_edit(kind, operator_class_of_edit(kind, a), i, shape(b), detail(b), detail(a),
                         atoms_of(a), fb.subtree_size(i)))
    for x, y in zip(bc, ac):
        aligned_edits(fb, x, fa, y, out)


def edit_script(before_src: str, after_src: str) -> dict[str, Any]:
    """The edit script between two versions of one file, as a list of single-site edits."""
    tb = strip_docstrings(ast.parse(before_src))
    ta = strip_docstrings(ast.parse(after_src))
    fb = Flat(tb)
    fa = Flat(ta)
    lb = [full(n) for n in fb.nodes]
    la = [full(n) for n in fa.nodes]

    a2b: dict[int, int] = {}
    gaps: list[tuple[int, int, int, int]] = []
    bi = fi = 0
    for blk in difflib.SequenceMatcher(None, lb, la, autojunk=False).get_matching_blocks():
        if blk.a > bi or blk.b > fi:
            gaps.append((bi, blk.a, fi, blk.b))
        for k in range(blk.size):
            a2b[fi + k] = bi + k
        bi = blk.a + blk.size
        fi = blk.b + blk.size
    if bi < len(lb) or fi < len(la):
        gaps.append((bi, len(lb), fi, len(la)))

    subs: list[tuple[int, int]] = []
    dels: list[int] = []
    ins: list[int] = []
    for a0, a1, b0, b1 in gaps:
        sb = [shape(n) for n in fb.nodes[a0:a1]]
        sa = [shape(n) for n in fa.nodes[b0:b1]]
        pa = pb = 0
        for blk in difflib.SequenceMatcher(None, sb, sa, autojunk=False).get_matching_blocks():
            for k in range(pa, blk.a):
                dels.append(a0 + k)
            for k in range(pb, blk.b):
                ins.append(b0 + k)
            for k in range(blk.size):
                subs.append((a0 + blk.a + k, b0 + blk.b + k))
            pa = blk.a + blk.size
            pb = blk.b + blk.size
        for k in range(pa, len(sb)):
            dels.append(a0 + k)
        for k in range(pb, len(sa)):
            ins.append(b0 + k)

    edits: list[dict[str, Any]] = []
    covered_b: set[int] = set()
    covered_a: set[int] = set()
    for i, j in sorted(subs):
        if i in covered_b:
            continue
        szb = fb.subtree_size(i)
        sza = fa.subtree_size(j)
        same_shape = szb == sza and all(shape(fb.nodes[i + t]) == shape(fa.nodes[j + t]) for t in range(szb))
        if not same_shape:
            edits.append(_edit("structural-substitution", "EXPRESSIVE", i, shape(fb.nodes[i]),
                               detail(fb.nodes[i]), detail(fa.nodes[j]), atoms_of(fa.nodes[j]), szb))
        else:
            aligned_edits(fb, i, fa, j, edits)
        covered_b.update(range(i, i + szb))
        covered_a.update(range(j, j + sza))
    del_set = {d for d in dels if d not in covered_b and not is_token(fb.nodes[d])}
    ins_set = {a for a in ins if a not in covered_a and not is_token(fa.nodes[a])}
    for d in sorted(del_set):
        if fb.parent[d] in del_set:
            continue
        edits.append(_edit("delete-statement" if isinstance(fb.nodes[d], ast.stmt) else "delete-expression",
                           "DEL", d, shape(fb.nodes[d]), detail(fb.nodes[d]), "", [], fb.subtree_size(d)))
    for a in sorted(ins_set):
        if fa.parent[a] in ins_set:
            continue
        node = fa.nodes[a]
        if isinstance(node, ast.If):
            kind = "guard-insertion"
        else:
            kind = "insert-statement" if isinstance(node, ast.stmt) else "insert-expression"
        edits.append(_edit(kind, operator_class_of_insertion(node), a2b.get(fa.parent[a], -1), shape(node),
                           "", detail(node), atoms_of(node), fa.subtree_size(a)))
    return {"edits": edits, "before_tree": tb, "after_tree": ta, "before_flat": fb, "after_flat": fa}


# --------------------------------------------------------------------------------------
# The declared grammar's candidate counts
# --------------------------------------------------------------------------------------

def site_count(node: ast.AST, n_atoms: int) -> tuple[int, int]:
    """(cheap, expressive) single edits the declared grammar offers at one site.

    Cheap operators are O(|A|) at a site: substitute an atom, swap an operator, wrap, drop a call
    argument, delete a statement. Expressive operators are O(|A|^2) or worse: build a new binary
    expression from two atoms, insert a guard, insert a statement, call an existing name with new
    arguments. The split is the whole story: the operators that make the grammar able to express
    real fixes are the ones that multiply the branching factor.
    """
    if isinstance(node, ast.expr):
        cheap = n_atoms                                        # SUB
        if isinstance(node, (ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.AugAssign)):
            cheap += len(OP_CLASSES[shape(node)]) - 1          # OP
        elif isinstance(node, ast.Compare):
            cheap += len(COMPARE_OPS) - 1
        cheap += len(WRAPPERS)                                 # WRAP
        if isinstance(node, ast.Call):
            cheap += len(node.args) + n_atoms                  # CALLARG
        expressive = n_atoms * n_atoms * len(PAIR_OPS)         # PAIR
        return cheap, expressive
    cheap = 1                                                 # DEL
    expressive = n_atoms * n_atoms * len(PAIR_OPS[:6]) * len(GUARD_BODIES)   # GUARD
    expressive += n_atoms * n_atoms * len(STMT_TEMPLATES)     # INSERT
    return cheap, expressive


def file_candidates(flat: Flat, n_atoms: int) -> tuple[int, int, list[int], list[int]]:
    """(cheap total, expressive total, cumulative cheap, cumulative expressive) over a file."""
    cheap_cum: list[int] = []
    expr_cum: list[int] = []
    cheap_run = expr_run = 0
    for n in flat.nodes:
        c, e = site_count(n, n_atoms)
        cheap_cum.append(cheap_run)
        expr_cum.append(expr_run)
        cheap_run += c
        expr_run += e
    return cheap_run, expr_run, cheap_cum, expr_cum


def enclosing_function_sites(flat: Flat, site: int) -> tuple[int, int]:
    """(index of the enclosing function, number of sites inside it) for a site, or (-1, 0)."""
    if site < 0:
        return -1, 0
    i = site
    while i >= 0 and not isinstance(flat.nodes[i], (ast.FunctionDef, ast.AsyncFunctionDef)):
        i = flat.parent[i]
    if i < 0:
        return -1, 0
    return i, flat.subtree_size(i)


# --------------------------------------------------------------------------------------
# Mining real fixes
# --------------------------------------------------------------------------------------

def git(repo: pathlib.Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)
    return proc.stdout


def is_test_path(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return name.startswith("test_") or name.endswith("_test.py") or "/tests/" in f"/{path}" or name == "conftest.py"


def clone(repo: str, cache: pathlib.Path, depth: int) -> pathlib.Path | None:
    dest = cache / repo.replace("/", "__")
    if (dest / ".git").exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["git", "clone", "--quiet", "--depth", str(depth), "--single-branch",
         f"https://github.com/{repo}.git", str(dest)],
        capture_output=True, text=True, check=False)
    return dest if proc.returncode == 0 else None


def repo_atoms(repo_dir: pathlib.Path, commit: str, limit: int = 400) -> set[str]:
    """Every atom in the repository at a commit. The best case for a solver that may read the whole tree."""
    atoms: set[str] = set()
    files = [f for f in git(repo_dir, "ls-tree", "-r", "--name-only", commit).split() if f.endswith(".py")]
    for f in files[:limit]:
        text = git(repo_dir, "show", f"{commit}:{f}")
        if not text or len(text) > 400_000:
            continue
        try:
            atoms.update(atoms_of(ast.parse(text)))
        except (SyntaxError, ValueError):
            continue
    return atoms


def analyse_task(repo_dir: pathlib.Path, sha: str, parent: str, src_files: Sequence[str],
                 test_files: Sequence[str], subject: str, repo: str,
                 whole_repo: bool = False) -> dict[str, Any] | None:
    test_atoms: set[str] = set()
    for tf in test_files:
        text = git(repo_dir, "show", f"{sha}:{tf}")
        if not text:
            continue
        try:
            test_atoms.update(atoms_of(ast.parse(text)))
        except SyntaxError:
            continue
    if whole_repo:
        test_atoms.update(repo_atoms(repo_dir, parent))

    per_file: list[dict[str, Any]] = []
    for sf in src_files:
        before = git(repo_dir, "show", f"{parent}:{sf}")
        after = git(repo_dir, "show", f"{sha}:{sf}")
        if not before or not after or before == after:
            continue
        if len(before) > 400_000 or len(after) > 400_000:
            continue
        try:
            script = edit_script(before, after)
        except SyntaxError:
            continue
        if not script["edits"]:
            continue
        fb: Flat = script["before_flat"]
        base_atoms = atoms_of(script["before_tree"])
        available = frozenset(set(base_atoms) | test_atoms)
        n_atoms = len(base_atoms) + len(BUILTIN_NAMES) + len(BUILTIN_CONSTS)

        novel: set[str] = set()
        for e in script["edits"]:
            for atom in e["after_atoms"]:
                if not is_atom_available(atom, available):
                    novel.add(atom)

        cheap_total, expr_total, cheap_cum, expr_cum = file_candidates(fb, n_atoms)
        # per-edit reach: the candidate count at the edit's own site, and the count before it
        for e in script["edits"]:
            site = e["site"]
            if site < 0:
                e["site_cheap"] = e["site_expressive"] = None
                e["rank_file_low"] = e["rank_file_high"] = None
                e["rank_function_low"] = e["rank_function_high"] = None
                continue
            c, x = site_count(fb.nodes[site], n_atoms)
            e["site_cheap"], e["site_expressive"] = c, x
            e["rank_file_low"] = cheap_cum[site] + expr_cum[site]
            e["rank_file_high"] = e["rank_file_low"] + c + x
            fidx, _ = enclosing_function_sites(fb, site)
            if fidx < 0:
                e["rank_function_low"] = e["rank_file_low"]
                e["rank_function_high"] = e["rank_file_high"]
            else:
                low = sum(sum(site_count(fb.nodes[t], n_atoms)) for t in range(fidx, site))
                e["rank_function_low"] = low
                e["rank_function_high"] = low + c + x

        per_file.append({
            "file": sf,
            "edits": [{k: v for k, v in e.items() if k != "after_atoms"} for e in script["edits"]],
            "kinds": sorted({e["kind"] for e in script["edits"]}),
            "classes": sorted({e["class"] for e in script["edits"]}),
            "novel_atoms": sorted(novel),
            "atoms": len(base_atoms),
            "atoms_with_builtins": n_atoms,
            "sites": len(fb.nodes),
            "file_candidates_cheap": cheap_total,
            "file_candidates_expressive": expr_total,
        })
    if not per_file:
        return None
    edits = [e for f in per_file for e in f["edits"]]
    novel = sorted({a for f in per_file for a in f["novel_atoms"]})
    kinds = sorted({k for f in per_file for k in f["kinds"]})
    classes = sorted({c for f in per_file for c in f["classes"]})
    k = len(edits)
    novel_identifiers = [a for a in novel if not (a[:1] in "'\"" or a[:1].isdigit() or a in BUILTIN_CONSTS)]
    return {
        "repo": repo, "sha": sha, "parent": parent, "subject": subject[:160],
        "source_files": [f["file"] for f in per_file], "test_files": list(test_files),
        "k": k, "kinds": kinds, "classes": classes,
        "novel_atoms": novel, "novel_identifiers": novel_identifiers,
        "needs_invention": bool(novel),
        "in_grammar": all(x in GRAMMAR_KINDS for x in kinds),
        "needs_expressive": any(c not in CHEAP_CLASSES for c in classes),
        "file_candidates_cheap": sum(f["file_candidates_cheap"] for f in per_file),
        "file_candidates_expressive": sum(f["file_candidates_expressive"] for f in per_file),
        "site_cheap_max": max((e["site_cheap"] or 0) for e in edits),
        "site_expressive_max": max((e["site_expressive"] or 0) for e in edits),
        "rank_file_low": sum(e["rank_file_low"] or 0 for e in edits),
        "rank_function_low": sum(e["rank_function_low"] or 0 for e in edits),
        "per_file": per_file,
    }


def mine(repo: str, cache: pathlib.Path, max_tasks: int, depth: int,
         whole_repo_sample: int = 0) -> list[dict[str, Any]]:
    repo_dir = clone(repo, cache, depth)
    if repo_dir is None:
        return []
    shas = git(repo_dir, "log", "--no-merges", "--format=%H", "-n", str(depth)).split()
    tasks: list[dict[str, Any]] = []
    for sha in shas:
        if len(tasks) >= max_tasks:
            break
        parent = git(repo_dir, "rev-parse", "--verify", f"{sha}^").strip()
        if not parent:
            continue
        files = [f for f in git(repo_dir, "diff-tree", "--no-commit-id", "--name-only", "-r", sha).split()
                 if f.endswith(".py")]
        src = [f for f in files if not is_test_path(f)]
        tst = [f for f in files if is_test_path(f) and not f.endswith("conftest.py")]
        if not src or not tst or len(src) > 4:
            continue
        subject = git(repo_dir, "log", "-1", "--format=%s", sha).strip()
        whole = whole_repo_sample > 0 and len(tasks) < whole_repo_sample
        row = analyse_task(repo_dir, sha, parent, src, tst, subject, repo, whole_repo=whole)
        if row is not None:
            row["whole_repo_atoms"] = whole
            tasks.append(row)
    return tasks


# --------------------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------------------

def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def summarise(tasks: Sequence[dict[str, Any]]) -> dict[str, Any]:
    n = len(tasks)
    if n == 0:
        return {"tasks": 0}
    in_g = [t for t in tasks if t["in_grammar"] and not t["needs_invention"]]
    invention = [t for t in tasks if t["needs_invention"]]
    cheap_only = [t for t in in_g if not t["needs_expressive"]]
    k1 = [t for t in tasks if t["k"] == 1]
    k1_closed = [t for t in in_g if t["k"] == 1]
    k1_cheap = [t for t in cheap_only if t["k"] == 1]
    k2_closed = [t for t in in_g if t["k"] <= 2]
    kdist = collections.Counter(min(t["k"], 6) for t in tasks)
    kind_count: collections.Counter[str] = collections.Counter()
    class_count: collections.Counter[str] = collections.Counter()
    for t in tasks:
        for k in t["kinds"]:
            kind_count[k] += 1
        for c in t["classes"]:
            class_count[c] += 1

    def frac(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
        m = len(rows)
        lo, hi = wilson(m, n)
        return {"count": m, "of": n, "p": round(m / n, 4), "ci95": [round(lo, 4), round(hi, 4)]}

    def median(values: Sequence[float]) -> float:
        s = sorted(values)
        return float(s[len(s) // 2]) if s else 0.0

    site_cheap = [t["site_cheap_max"] for t in tasks]
    site_expr = [t["site_expressive_max"] for t in tasks]
    return {
        "tasks": n,
        "repos": sorted({t["repo"] for t in tasks}),
        "P_x_in_G_closed": frac(in_g),
        "P_x_in_G_closed_cheap_operators_only": frac(cheap_only),
        "P_needs_invention": frac(invention),
        "P_k_eq_1": frac(k1),
        "P_k_le_2": frac([t for t in tasks if t["k"] <= 2]),
        "P_k_eq_1_and_closed": frac(k1_closed),
        "P_k_eq_1_and_closed_and_cheap": frac(k1_cheap),
        "P_k_le_2_and_closed": frac(k2_closed),
        "k_distribution": {str(k): v for k, v in sorted(kdist.items())},
        "median_k": median([t["k"] for t in tasks]),
        "edit_kinds": dict(kind_count.most_common()),
        "operator_classes": dict(class_count.most_common()),
        "median_site_candidates_cheap": median(site_cheap),
        "median_site_candidates_expressive": median(site_expr),
        "p90_site_candidates_cheap": sorted(site_cheap)[int(0.9 * (n - 1))],
        "tasks_with_site_cheap_le_1e3": sum(1 for c in site_cheap if c <= 1e3),
        "tasks_with_site_cheap_le_1e5": sum(1 for c in site_cheap if c <= 1e5),
        "tasks_with_site_expressive_le_1e7": sum(1 for c in site_expr if c <= 1e7),
        "median_file_candidates_cheap": median([t["file_candidates_cheap"] for t in tasks]),
        "median_file_candidates_expressive": median([t["file_candidates_expressive"] for t in tasks]),
    }


def instrument_selfcheck() -> dict[str, Any]:
    """Invariants the instrument must satisfy before any number it prints is believed.

    A silent defect in the measuring tool is the failure mode this whole round exists to avoid, so
    the tool checks its own arithmetic on trees whose answer is known by hand.
    """
    checks: dict[str, bool] = {}

    flat = Flat(ast.parse("def f(a, b):\n    if a > b:\n        return a - b\n    return b\n"))
    checks["root_subtree_is_whole_tree"] = flat.subtree_size(0) == len(flat.nodes)
    checks["leaf_size_is_one"] = all(flat.subtree_size(i) == 1 for i in range(len(flat.nodes))
                                     if not list(ast.iter_child_nodes(flat.nodes[i])))
    checks["subtree_is_contiguous"] = all(
        all(flat.parent[t] == i or (i < t < i + flat.subtree_size(i)) for t in range(i + 1, i + flat.subtree_size(i)))
        for i in range(len(flat.nodes)))

    # a known single operator swap must be read as exactly one operator-swap edit
    script = edit_script("def f(a, b):\n    return a + b\n", "def f(a, b):\n    return a - b\n")
    checks["operator_swap_is_one_edit"] = [e["kind"] for e in script["edits"]] == ["operator-swap"]
    checks["operator_swap_class_is_OP"] = [e["class"] for e in script["edits"]] == ["OP"]

    # a known guard insertion must be one GUARD edit, not a pile of insertions
    script = edit_script("def f(a):\n    return a\n", "def f(a):\n    if a is None:\n        return None\n    return a\n")
    checks["guard_is_one_edit"] = [e["class"] for e in script["edits"]] == ["GUARD"]

    # a known statement deletion must be one DEL edit
    script = edit_script("def f(a):\n    a += 1\n    return a\n", "def f(a):\n    return a\n")
    checks["deletion_is_one_edit"] = [e["class"] for e in script["edits"]] == ["DEL"]

    # a known invention must be refused: a name that exists nowhere in the task
    script = edit_script("def f(a):\n    return a\n", "def f(a):\n    return frobnicate(a)\n")
    novel = {atom for e in script["edits"] for atom in e["after_atoms"]}
    checks["invention_is_detected"] = "frobnicate" in novel

    # an operand swap is two cheap edits, and no context token is ever counted as an edit
    script = edit_script("def f(a, b):\n    return a + b\n", "def f(a, b):\n    return b + a\n")
    checks["swap_is_two_cheap_edits"] = ([e["class"] for e in script["edits"]].count("DEL") == 1
                                         and all(e["class"] in CHEAP_CLASSES for e in script["edits"])
                                         and len(script["edits"]) == 2)

    # a two-site change must be two edits, not one blob
    script = edit_script("def f(a, b):\n    return a + b\n", "def f(a, b):\n    return a - c\n")
    checks["two_sites_are_two_edits"] = sorted(e["class"] for e in script["edits"]) == ["OP", "SUB"]

    # a docstring-only change must be no edit at all
    script = edit_script('def f(a):\n    """old"""\n    return a\n', 'def f(a):\n    """new"""\n    return a\n')
    checks["docstring_change_is_not_an_edit"] = script["edits"] == []

    # the cheap/expressive split must be the order of magnitude the plan assumes
    cheap, expressive = site_count(ast.parse("a + b", mode="eval").body, 300)
    checks["cheap_is_linear_in_atoms"] = cheap < 10 * 300
    checks["expressive_is_quadratic_in_atoms"] = expressive > 300 * 300

    failed = sorted(k for k, v in checks.items() if not v)
    if failed:
        raise SystemExit(f"instrument self-check failed: {failed}")
    return {"checks": checks, "all_passed": True}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repos", nargs="*", default=list(DEFAULT_REPOS))
    parser.add_argument("--max-tasks", type=int, default=40, help="tasks per repository")
    parser.add_argument("--depth", type=int, default=400, help="commits of history to mine")
    parser.add_argument("--cache", default="/tmp/brain_benchmark_query_cache")
    parser.add_argument("--receipt", default=None)
    parser.add_argument("--whole-repo-sample", type=int, default=0,
                        help="for the first N tasks of each repository, also count atoms from the whole "
                             "repository at the base commit (the best case for a solver that may read the tree)")
    args = parser.parse_args(argv)

    selfcheck = instrument_selfcheck()
    cache = pathlib.Path(args.cache)
    started = time.time()
    all_tasks: list[dict[str, Any]] = []
    per_repo: dict[str, int] = {}
    for repo in args.repos:
        t0 = time.time()
        tasks = mine(repo, cache, args.max_tasks, args.depth, args.whole_repo_sample)
        per_repo[repo] = len(tasks)
        all_tasks.extend(tasks)
        print(f"{repo}: {len(tasks)} tasks in {time.time() - t0:.1f}s", file=sys.stderr)

    summary = summarise(all_tasks)
    receipt = {
        "schema": SCHEMA,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "authority": "NONE",
        "model_calls": 0, "stored_parameters": 0, "tests_run": 0,
        "network": "one shallow clone per repository at mining time; none during analysis",
        "declared_before_the_run": {
            "Q1_every_task_is_a_real_commit": "each row carries a real sha, its parent, and both a source and a test change",
            "Q2_the_grammar_is_task_independent": "the operator vocabulary is a module constant; no repository name, "
                                                  "identifier or task appears in the analysis path",
            "Q3_coverage_is_measured_not_assumed": "P(x in G) is counted over mined tasks and reported with a CI",
            "Q4_the_rank_is_a_lower_bound_on_difficulty": "the gold patch's rank is never better than the best "
                                                          "test-passing patch's rank, so every P(found) here is a floor",
            "Q5_no_test_is_run": "factor 3 (soundness) is not measured by this tool and is not claimed",
            "falsifier_1": "if P(x in G_closed) >= 0.5 the zero-parameter enumerative path is viable and this "
                           "round's prior is wrong",
            "falsifier_2": "if the median k is 1, depth-1 enumeration reaches most real fixes and the proposer "
                           "is not the bottleneck",
        },
        "grammar": {
            "atoms": "identifiers, attributes, definition names, parameters, imports and constants of the changed "
                     "source file, plus the changed test files, plus Python builtins",
            "site_operators": ["SUB", "OP", "WRAP", "CALLARG", "PAIR", "DEL", "GUARD", "INSERT"],
            "wrappers": len(WRAPPERS), "pair_ops": len(PAIR_OPS), "stmt_templates": len(STMT_TEMPLATES),
            "guard_bodies": len(GUARD_BODIES), "kinds": sorted(GRAMMAR_KINDS),
        },
        "repos_requested": list(args.repos), "tasks_per_repo": per_repo,
        "instrument_selfcheck": selfcheck,
        "summary": summary,
        "elapsed_s": round(time.time() - started, 1),
        "tasks": [{k: v for k, v in t.items() if k != "per_file"} for t in all_tasks],
    }
    if args.receipt:
        path = pathlib.Path(args.receipt)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(receipt, indent=2, sort_keys=True))
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
