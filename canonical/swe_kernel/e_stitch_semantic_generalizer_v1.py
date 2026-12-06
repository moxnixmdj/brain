#!/usr/bin/env python3
"""Variable-Arity Semantic-IR Plotkin LGG, E-Stitch Library Compression,
Target-Repo Rosetta Stone (<= base_commit), Intra-Repo Sibling-Method LGG,
and Reverse Differential Witness Verifier v1.

Zero-LLM (`model_calls=0`), zero external dependencies (Python stdlib only).

Resolves the `ARITY_MISMATCH_BEFORE` barrier diagnosed in
`one_or_two_witness_generalization_probe_20261126_v1.json`:
  1. Minimal-Edit Hunk Decomposition + Recursive Block Alignment extracts atomic
     Semantic-IR edits instead of raw fixed-arity function-body slices.
  2. Variable-Arity Plotkin Least-General Generalization (`plotkin_lgg_ir` /
     `anti_unify_semantic_witnesses`) aligns arbitrary statement arities using
     LCS + typed variadic sequence holes (`$S*:STMT_SEQ`) and typed expression
     holes (`$V:VAR`, `$A:ATTR`, `$C:CONST`, `$E:EXPR`), preserving shared
     variable bindings across `before -> after`.
  3. Target-Repo Rosetta Stone (`mine_target_repo_rosetta_stone`) mines paired
     fixes strictly reachable from `base_commit` (`git merge-base --is-ancestor`,
     zero future leakage) plus Intra-Repo Sibling-Method Plotkin LGG
     (`induce_sibling_method_invariants`) directly at `base_commit`.
  4. Real Empirical `E-Stitch` Library Learning (`run_e_stitch_compression`)
     performs greedy MDL description-length compression over Semantic-IR edit
     witnesses and measures honest empirical reuse factor `k_hat` and strict
     temporal train/test held-out transfer on unmodified OSS repositories.
  5. Reverse Differential Witness (`verify_reverse_differential_witness` /
     `synthesize_and_verify_patch`) proves a test fails on `before_source`,
     instantiates learned rules/sibling invariants into target AST scope, and
     verifies the patched source passes in an isolated subprocess.
"""
from __future__ import annotations

import ast
import copy
import difflib
import hashlib
import pathlib
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

SCHEMA = "BRAIN_E_STITCH_SEMANTIC_GENERALIZER_V1"
PRODUCER_MODEL_CALLS = 0


# ---------------------------------------------------------------------------
# 1. Typed Variable-Arity Semantic-IR Representation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class IRNode:
    """Language-normalized Semantic-IR tree node with typed & variadic holes."""

    op: str
    value: str = ""
    children: tuple["IRNode", ...] = ()
    hole_type: str = ""  # "", "VAR", "ATTR", "CONST", "EXPR", "OP", "STMT", "STMT_SEQ"

    def is_hole(self) -> bool:
        return self.op in ("Hole", "HoleStar")

    def size(self) -> int:
        return 1 + sum(c.size() for c in self.children)

    def concrete_nodes(self) -> int:
        base = 0 if self.is_hole() else 1
        return base + sum(c.concrete_nodes() for c in self.children)

    def hole_names(self) -> set[str]:
        out: set[str] = set()
        if self.is_hole() and self.value:
            out.add(self.value)
        elif self.value.startswith("$"):
            out.add(self.value)
        for c in self.children:
            out.update(c.hole_names())
        return out

    def hole_types_map(self) -> dict[str, str]:
        out: dict[str, str] = {}
        if self.is_hole() and self.value:
            out[self.value] = self.hole_type or "EXPR"
        elif self.value.startswith("$"):
            out[self.value] = "ATTR"
        for c in self.children:
            out.update(c.hole_types_map())
        return out

    def canonical_str(self) -> str:
        if not self.children:
            if self.hole_type:
                return f"{self.op}({self.value}:{self.hole_type})"
            return f"{self.op}({self.value})" if self.value else self.op
        inner = ",".join(c.canonical_str() for c in self.children)
        head = f"{self.op}[{self.value}]" if self.value else self.op
        return f"{head}({inner})"

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"op": self.op}
        if self.value:
            d["value"] = self.value
        if self.hole_type:
            d["hole_type"] = self.hole_type
        if self.children:
            d["children"] = [c.to_dict() for c in self.children]
        return d


def _op_name(node: ast.AST) -> str:
    return type(node).__name__


def ast_to_ir(node: ast.AST | None) -> IRNode:
    """Lift a Python AST statement or expression into canonical Semantic-IR."""
    if node is None:
        return IRNode("NoneNode")
    if isinstance(node, ast.Name):
        return IRNode("Var", node.id)
    if isinstance(node, ast.Constant):
        v = node.value
        if v is None:
            return IRNode("Lit", "None")
        if isinstance(v, bool):
            return IRNode("Lit", "True" if v else "False")
        if isinstance(v, (int, float)):
            return IRNode("Lit", repr(v))
        if isinstance(v, str):
            tag = repr(v[:24]) if len(v) <= 24 else f"STR_LEN_{len(v)}"
            return IRNode("Lit", tag)
        return IRNode("Lit", type(v).__name__)
    if isinstance(node, ast.Attribute):
        return IRNode("Attr", node.attr, (ast_to_ir(node.value),))
    if isinstance(node, ast.Subscript):
        return IRNode("Subscript", "", (ast_to_ir(node.value), ast_to_ir(node.slice)))
    if isinstance(node, ast.Slice):
        return IRNode(
            "Slice",
            "",
            (ast_to_ir(node.lower), ast_to_ir(node.upper), ast_to_ir(node.step)),
        )
    if isinstance(node, ast.UnaryOp):
        return IRNode("UnaryOp", _op_name(node.op), (ast_to_ir(node.operand),))
    if isinstance(node, ast.BinOp):
        return IRNode(
            "BinOp",
            _op_name(node.op),
            (ast_to_ir(node.left), ast_to_ir(node.right)),
        )
    if isinstance(node, ast.BoolOp):
        return IRNode(
            "BoolOp",
            _op_name(node.op),
            tuple(ast_to_ir(v) for v in node.values),
        )
    if isinstance(node, ast.Compare):
        ops_str = ",".join(_op_name(o) for o in node.ops)
        # Canonicalize `None is x` / `None is not x` -> `x is None` / `x is not None`
        if (
            len(node.ops) == 1
            and len(node.comparators) == 1
            and isinstance(node.ops[0], (ast.Is, ast.IsNot, ast.Eq, ast.NotEq))
            and isinstance(node.left, ast.Constant)
            and node.left.value is None
        ):
            return IRNode(
                "Compare",
                ops_str,
                (ast_to_ir(node.comparators[0]), ast_to_ir(node.left)),
            )
        return IRNode(
            "Compare",
            ops_str,
            (ast_to_ir(node.left),) + tuple(ast_to_ir(c) for c in node.comparators),
        )
    if isinstance(node, ast.Call):
        kw_nodes = tuple(
            IRNode("KwArg", kw.arg or "**", (ast_to_ir(kw.value),))
            for kw in node.keywords
        )
        args_nodes = tuple(ast_to_ir(a) for a in node.args)
        if isinstance(node.func, ast.Attribute):
            return IRNode(
                "MethodCall",
                node.func.attr,
                (ast_to_ir(node.func.value), IRNode("Args", "", args_nodes), IRNode("KwArgs", "", kw_nodes)),
            )
        if isinstance(node.func, ast.Name) and node.func.id == "len" and len(node.args) == 1 and not node.keywords:
            return IRNode("Len", "", (ast_to_ir(node.args[0]),))
        if isinstance(node.func, ast.Name) and node.func.id == "isinstance" and len(node.args) == 2:
            return IRNode("IsInstance", "", (ast_to_ir(node.args[0]), ast_to_ir(node.args[1])))
        return IRNode(
            "Call",
            "",
            (ast_to_ir(node.func), IRNode("Args", "", args_nodes), IRNode("KwArgs", "", kw_nodes)),
        )
    if isinstance(node, ast.IfExp):
        return IRNode(
            "IfExp",
            "",
            (ast_to_ir(node.test), ast_to_ir(node.body), ast_to_ir(node.orelse)),
        )
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return IRNode(
            type(node).__name__,
            "",
            tuple(ast_to_ir(e) for e in node.elts),
        )
    if isinstance(node, ast.Dict):
        pairs = tuple(
            IRNode("Pair", "", (ast_to_ir(k), ast_to_ir(v)))
            for k, v in zip(node.keys, node.values)
        )
        return IRNode("Dict", "", pairs)
    if isinstance(node, ast.JoinedStr):
        return IRNode("FString", "", tuple(ast_to_ir(v) for v in node.values))
    if isinstance(node, ast.FormattedValue):
        return IRNode("FmtVal", "", (ast_to_ir(node.value),))
    if isinstance(node, ast.Return):
        return IRNode("Return", "", (ast_to_ir(node.value),))
    if isinstance(node, ast.Raise):
        return IRNode("Raise", "", (ast_to_ir(node.exc), ast_to_ir(node.cause)))
    if isinstance(node, ast.Assign):
        tgts = IRNode("Targets", "", tuple(ast_to_ir(t) for t in node.targets))
        return IRNode("Assign", "", (tgts, ast_to_ir(node.value)))
    if isinstance(node, ast.AnnAssign):
        return IRNode("AnnAssign", "", (ast_to_ir(node.target), ast_to_ir(node.value)))
    if isinstance(node, ast.AugAssign):
        return IRNode(
            "AugAssign",
            _op_name(node.op),
            (ast_to_ir(node.target), ast_to_ir(node.value)),
        )
    if isinstance(node, ast.Expr):
        return IRNode("ExprStmt", "", (ast_to_ir(node.value),))
    if isinstance(node, ast.If):
        body_ir = IRNode("Block", "", tuple(ast_to_ir(s) for s in node.body))
        else_ir = IRNode("Block", "", tuple(ast_to_ir(s) for s in node.orelse))
        # Distinguish canonical early-exit guards (`if cond: return/raise/continue/break`)
        if (
            not node.orelse
            and len(node.body) == 1
            and isinstance(node.body[0], (ast.Return, ast.Raise, ast.Continue, ast.Break))
        ):
            return IRNode("GuardStmt", _op_name(node.body[0]), (ast_to_ir(node.test), ast_to_ir(node.body[0])))
        return IRNode("IfStmt", "", (ast_to_ir(node.test), body_ir, else_ir))
    if isinstance(node, ast.For):
        return IRNode(
            "ForStmt",
            "",
            (
                ast_to_ir(node.target),
                ast_to_ir(node.iter),
                IRNode("Block", "", tuple(ast_to_ir(s) for s in node.body)),
            ),
        )
    if isinstance(node, ast.While):
        return IRNode(
            "WhileStmt",
            "",
            (
                ast_to_ir(node.test),
                IRNode("Block", "", tuple(ast_to_ir(s) for s in node.body)),
            ),
        )
    if isinstance(node, ast.Try):
        handlers = tuple(
            IRNode(
                "ExceptHandler",
                h.name or "",
                (ast_to_ir(h.type), IRNode("Block", "", tuple(ast_to_ir(s) for s in h.body))),
            )
            for h in node.handlers
        )
        return IRNode(
            "TryStmt",
            "",
            (
                IRNode("Block", "", tuple(ast_to_ir(s) for s in node.body)),
                IRNode("Handlers", "", handlers),
                IRNode("Block", "", tuple(ast_to_ir(s) for s in node.finalbody)),
            ),
        )
    if isinstance(node, ast.With):
        items = tuple(ast_to_ir(it.context_expr) for it in node.items)
        return IRNode(
            "WithStmt",
            "",
            (IRNode("WithItems", "", items), IRNode("Block", "", tuple(ast_to_ir(s) for s in node.body))),
        )
    if isinstance(node, (ast.Continue, ast.Break, ast.Pass)):
        return IRNode(_op_name(node))
    return IRNode(f"Py_{_op_name(node)}")


def ir_to_ast(ir: IRNode) -> ast.AST | None:
    """Lower a concrete (hole-free) Semantic-IR node back to a Python AST node."""
    if ir.is_hole():
        return None
    op = ir.op
    ch = ir.children
    if op == "NoneNode":
        return None
    if op == "Var":
        return ast.Name(id=ir.value, ctx=ast.Load())
    if op == "Lit":
        if ir.value == "None":
            return ast.Constant(value=None)
        if ir.value == "True":
            return ast.Constant(value=True)
        if ir.value == "False":
            return ast.Constant(value=False)
        try:
            return ast.Constant(value=ast.literal_eval(ir.value))
        except Exception:
            return ast.Constant(value=ir.value)
    if op == "Attr" and len(ch) == 1:
        v = ir_to_ast(ch[0])
        if isinstance(v, ast.expr):
            return ast.Attribute(value=v, attr=ir.value, ctx=ast.Load())
    if op == "Subscript" and len(ch) == 2:
        v, sl = ir_to_ast(ch[0]), ir_to_ast(ch[1])
        if isinstance(v, ast.expr) and isinstance(sl, ast.expr):
            return ast.Subscript(value=v, slice=sl, ctx=ast.Load())
    if op == "Len" and len(ch) == 1:
        a = ir_to_ast(ch[0])
        if isinstance(a, ast.expr):
            return ast.Call(func=ast.Name(id="len", ctx=ast.Load()), args=[a], keywords=[])
    if op == "IsInstance" and len(ch) == 2:
        a, b = ir_to_ast(ch[0]), ir_to_ast(ch[1])
        if isinstance(a, ast.expr) and isinstance(b, ast.expr):
            return ast.Call(func=ast.Name(id="isinstance", ctx=ast.Load()), args=[a, b], keywords=[])
    if op == "UnaryOp" and len(ch) == 1:
        uop_cls = getattr(ast, ir.value, None)
        operand = ir_to_ast(ch[0])
        if uop_cls is not None and isinstance(operand, ast.expr):
            return ast.UnaryOp(op=uop_cls(), operand=operand)
    if op == "BinOp" and len(ch) == 2:
        bop_cls = getattr(ast, ir.value, None)
        l, r = ir_to_ast(ch[0]), ir_to_ast(ch[1])
        if bop_cls is not None and isinstance(l, ast.expr) and isinstance(r, ast.expr):
            return ast.BinOp(left=l, op=bop_cls(), right=r)
    if op == "BoolOp" and ch:
        bop_cls = getattr(ast, ir.value, None)
        vals = [ir_to_ast(c) for c in ch]
        if bop_cls is not None and all(isinstance(x, ast.expr) for x in vals):
            return ast.BoolOp(op=bop_cls(), values=vals)  # type: ignore[arg-type]
    if op == "Compare" and len(ch) >= 2:
        op_names = [o for o in ir.value.split(",") if o]
        ops = [getattr(ast, o)() for o in op_names if hasattr(ast, o)]
        left = ir_to_ast(ch[0])
        comps = [ir_to_ast(c) for c in ch[1:]]
        if len(ops) == len(comps) and isinstance(left, ast.expr) and all(isinstance(c, ast.expr) for c in comps):
            return ast.Compare(left=left, ops=ops, comparators=comps)  # type: ignore[arg-type]
    if op == "MethodCall" and len(ch) == 3:
        recv = ir_to_ast(ch[0])
        args = [ir_to_ast(a) for a in ch[1].children]
        kws: list[ast.keyword] = []
        for kw in ch[2].children:
            kv = ir_to_ast(kw.children[0]) if kw.children else None
            if not isinstance(kv, ast.expr):
                return None
            kws.append(ast.keyword(arg=None if kw.value == "**" else kw.value, value=kv))
        if isinstance(recv, ast.expr) and all(isinstance(a, ast.expr) for a in args):
            return ast.Call(
                func=ast.Attribute(value=recv, attr=ir.value, ctx=ast.Load()),
                args=args,  # type: ignore[arg-type]
                keywords=kws,
            )
    if op == "Call" and len(ch) == 3:
        fn = ir_to_ast(ch[0])
        args = [ir_to_ast(a) for a in ch[1].children]
        kws = []
        for kw in ch[2].children:
            kv = ir_to_ast(kw.children[0]) if kw.children else None
            if not isinstance(kv, ast.expr):
                return None
            kws.append(ast.keyword(arg=None if kw.value == "**" else kw.value, value=kv))
        if isinstance(fn, ast.expr) and all(isinstance(a, ast.expr) for a in args):
            return ast.Call(func=fn, args=args, keywords=kws)  # type: ignore[arg-type]
    if op == "IfExp" and len(ch) == 3:
        t, b, e = ir_to_ast(ch[0]), ir_to_ast(ch[1]), ir_to_ast(ch[2])
        if isinstance(t, ast.expr) and isinstance(b, ast.expr) and isinstance(e, ast.expr):
            return ast.IfExp(test=t, body=b, orelse=e)
    if op in ("List", "Tuple", "Set"):
        elts = [ir_to_ast(c) for c in ch]
        if all(isinstance(e, ast.expr) for e in elts):
            if op == "List":
                return ast.List(elts=elts, ctx=ast.Load())  # type: ignore[arg-type]
            if op == "Tuple":
                return ast.Tuple(elts=elts, ctx=ast.Load())  # type: ignore[arg-type]
            return ast.Set(elts=elts)  # type: ignore[arg-type]
    if op == "Return" and len(ch) == 1:
        v = ir_to_ast(ch[0])
        if v is None or isinstance(v, ast.expr):
            return ast.Return(value=v)
    if op == "Raise" and len(ch) == 2:
        exc = ir_to_ast(ch[0])
        cause = ir_to_ast(ch[1])
        if (exc is None or isinstance(exc, ast.expr)) and (cause is None or isinstance(cause, ast.expr)):
            return ast.Raise(exc=exc, cause=cause)
    if op == "Assign" and len(ch) == 2:
        tgts: list[ast.expr] = []
        for t in ch[0].children:
            tn = ir_to_ast(t)
            if not isinstance(tn, ast.expr):
                return None
            tn_s = copy.deepcopy(tn)
            if hasattr(tn_s, "ctx"):
                tn_s.ctx = ast.Store()  # type: ignore[attr-defined]
            tgts.append(tn_s)
        val = ir_to_ast(ch[1])
        if tgts and isinstance(val, ast.expr):
            return ast.Assign(targets=tgts, value=val)
    if op == "ExprStmt" and len(ch) == 1:
        v = ir_to_ast(ch[0])
        if isinstance(v, ast.expr):
            return ast.Expr(value=v)
    if op == "GuardStmt" and len(ch) == 2:
        test = ir_to_ast(ch[0])
        body_s = ir_to_ast(ch[1])
        if isinstance(test, ast.expr) and isinstance(body_s, ast.stmt):
            return ast.If(test=test, body=[body_s], orelse=[])
    if op == "IfStmt" and len(ch) == 3:
        test = ir_to_ast(ch[0])
        body = [ir_to_ast(s) for s in ch[1].children]
        orelse = [ir_to_ast(s) for s in ch[2].children]
        if (
            isinstance(test, ast.expr)
            and body
            and all(isinstance(s, ast.stmt) for s in body)
            and all(isinstance(s, ast.stmt) for s in orelse)
        ):
            return ast.If(test=test, body=body, orelse=orelse)  # type: ignore[arg-type]
    if op in ("Continue", "Break", "Pass"):
        return getattr(ast, op)()
    return None


# ---------------------------------------------------------------------------
# 2. Minimal-Edit Hunk Decomposition (Kills Whole-Slice Arity Explosion!)
# ---------------------------------------------------------------------------


@dataclass
class SemanticEditWitness:
    """Atomic minimal-edit witness lifted from a real `(before, after)` pair."""

    witness_id: str
    function_name: str
    edit_kind: str
    before_ir: tuple[IRNode, ...]
    after_ir: tuple[IRNode, ...]
    context_op: str = "FunctionDef"
    source_repo: str = ""
    source_commit: str = ""
    source_file: str = ""

    @property
    def before_arity(self) -> int:
        return len(self.before_ir)

    @property
    def after_arity(self) -> int:
        return len(self.after_ir)

    @property
    def node_count(self) -> int:
        return sum(n.size() for n in self.before_ir) + sum(n.size() for n in self.after_ir)

    def to_edit_tree(self) -> IRNode:
        return IRNode(
            "EditHunk",
            self.edit_kind,
            (
                IRNode("BeforeSeq", "", self.before_ir),
                IRNode("AfterSeq", "", self.after_ir),
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "witness_id": self.witness_id,
            "function_name": self.function_name,
            "edit_kind": self.edit_kind,
            "before_arity": self.before_arity,
            "after_arity": self.after_arity,
            "node_count": self.node_count,
            "context_op": self.context_op,
            "source_repo": self.source_repo,
            "source_commit": self.source_commit,
            "source_file": self.source_file,
            "before_summary": [n.canonical_str()[:96] for n in self.before_ir[:4]],
            "after_summary": [n.canonical_str()[:96] for n in self.after_ir[:4]],
        }


def _collect_functions(tree: ast.AST) -> dict[str, ast.FunctionDef | ast.AsyncFunctionDef]:
    out: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {}

    def walk(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                walk(child, f"{prefix}{child.name}.")
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qname = f"{prefix}{child.name}"
                out[qname] = child
                walk(child, f"{qname}.")

    walk(tree, "")
    return out


def _classify_edit_kind(before_ir: Sequence[IRNode], after_ir: Sequence[IRNode]) -> str:
    if not before_ir and after_ir:
        if any(n.op in ("GuardStmt", "IfStmt") for n in after_ir):
            return "GUARD_INSERT"
        if any(n.op == "TryStmt" for n in after_ir):
            return "TRY_EXCEPT_WRAP"
        return "STMT_INSERT"
    if before_ir and not after_ir:
        return "STMT_DELETE"
    b_ops = {n.op for n in before_ir}
    a_ops = {n.op for n in after_ir}
    if "TryStmt" in a_ops and "TryStmt" not in b_ops:
        return "TRY_EXCEPT_WRAP"
    if len(before_ir) == 1 and len(after_ir) == 1:
        b0, a0 = before_ir[0], after_ir[0]
        if b0.op in ("IfStmt", "GuardStmt") and a0.op in ("IfStmt", "GuardStmt"):
            if b0.children and a0.children and b0.children[0].canonical_str() != a0.children[0].canonical_str():
                return "COND_REWRITE"
            return "BRANCH_REWRITE"
        if b0.op == "Return" and a0.op == "Return":
            return "RETURN_REWRITE"
        if b0.op == "Assign" and a0.op == "Assign":
            return "ASSIGN_REWRITE"
        if b0.op == a0.op:
            return f"{b0.op.upper()}_REWRITE"
    if any(n.op in ("GuardStmt", "IfStmt") for n in after_ir) and not any(
        n.op in ("GuardStmt", "IfStmt") for n in before_ir
    ):
        return "GUARD_WRAP"
    return "BLOCK_REWRITE"


def _ir_free_names(node: IRNode) -> set[str]:
    """Collect concrete identifier names referenced in an IRNode subtree."""
    names: set[str] = set()
    if node.op in ("Var", "Name", "StoreName", "Param") and node.value:
        names.add(str(node.value))
    for c in node.children:
        names.update(_ir_free_names(c))
    return names


def egraph_canonicalize_ir(node: IRNode) -> IRNode:
    """E-Graph Modulo-Theory Equational Canonicalizer (MIT PLDI-2026 E-Stitch style).

    Collapses semantically equivalent syntactic variants into one canonical representative:
      - Double negation: `not (not x)` -> `x`, `--x` -> `x`
      - Negated comparison: `not (a == b)` -> `a != b`, `not (a is None)` -> `a is not None`
      - Identity None check: `x == None` -> `x is None`, `x != None` -> `x is not None`
      - Canonical comparison orientation: `a > b` -> `b < a`, `a >= b` -> `b <= a`
    """
    ch = tuple(egraph_canonicalize_ir(c) for c in node.children)
    op, val = node.op, node.value
    # Unary double negation / negated comparison
    if op == "UnaryOp" and val == "Not" and len(ch) == 1:
        inner = ch[0]
        if inner.op == "UnaryOp" and inner.value == "Not" and len(inner.children) == 1:
            return inner.children[0]
        if inner.op == "Compare" and inner.value in ("Eq", "NotEq", "Is", "IsNot", "In", "NotIn"):
            flip = {
                "Eq": "NotEq", "NotEq": "Eq",
                "Is": "IsNot", "IsNot": "Is",
                "In": "NotIn", "NotIn": "In",
            }
            return IRNode("Compare", flip[inner.value], inner.children, inner.hole_type)
    if op == "UnaryOp" and val == "USub" and len(ch) == 1:
        inner = ch[0]
        if inner.op == "UnaryOp" and inner.value == "USub" and len(inner.children) == 1:
            return inner.children[0]
    # None identity normalization + canonical comparison orientation
    if op == "Compare" and len(ch) == 2:
        lhs, rhs = ch
        if val == "Eq" and rhs.op in ("Lit", "Const") and rhs.value == "None":
            return IRNode("Compare", "Is", (lhs, rhs), node.hole_type)
        if val == "NotEq" and rhs.op in ("Lit", "Const") and rhs.value == "None":
            return IRNode("Compare", "IsNot", (lhs, rhs), node.hole_type)
        if val == "Gt":
            return IRNode("Compare", "Lt", (rhs, lhs), node.hole_type)
        if val == "GtE":
            return IRNode("Compare", "LtE", (rhs, lhs), node.hole_type)
    return IRNode(op, val, ch, node.hole_type)


def _compute_copy_alias_map(ir_stmts: Sequence[IRNode]) -> dict[str, str]:
    """Compute pure local copy-chain e-classes (`y = c; z = y` -> `{y: c, z: c}`)."""
    aliases: dict[str, str] = {}
    for st in ir_stmts:
        if st.op == "Assign" and len(st.children) == 2:
            tgt, rhs = st.children
            tname = ""
            if tgt.op == "Targets" and len(tgt.children) == 1 and tgt.children[0].op in ("Var", "StoreName", "Name"):
                tname = str(tgt.children[0].value)
            elif tgt.op in ("Var", "StoreName", "Name") and tgt.value:
                tname = str(tgt.value)
            if tname:
                if rhs.op in ("Var", "Name") and rhs.value:
                    src_name = str(rhs.value)
                    aliases[tname] = aliases.get(src_name, src_name)
                else:
                    # Non-copy reassignment kills previous alias for tname
                    aliases.pop(tname, None)
    return aliases


def _rewrite_ir_names(node: IRNode, name_map: Mapping[str, str]) -> IRNode:
    """Substitute read Var/Name references through a copy-alias e-class map (preserving Targets)."""
    if not name_map:
        return node
    if node.op == "Targets":
        return node
    if node.op in ("Var", "Name") and node.value in name_map:
        return IRNode(node.op, name_map[node.value], (), node.hole_type)
    if not node.children:
        return node
    return IRNode(
        node.op,
        node.value,
        tuple(_rewrite_ir_names(c, name_map) for c in node.children),
        node.hole_type,
    )


def _egraph_canonicalize_stmt_seq(seq: Sequence[IRNode]) -> tuple[IRNode, ...]:
    """Canonicalize a statement sequence modulo equational identities and prefix copy-alias e-classes."""
    if not seq:
        return ()
    out = [egraph_canonicalize_ir(s) for s in seq]
    if len(out) >= 2:
        aliases = _compute_copy_alias_map(out[:-1])
        if aliases:
            out[-1] = egraph_canonicalize_ir(_rewrite_ir_names(out[-1], aliases))
    return tuple(out)


def _is_pure_copy_assign(st: IRNode) -> bool:
    """Return True if IR statement is a pure variable-to-variable copy (`x = b`)."""
    if st.op != "Assign" or len(st.children) != 2:
        return False
    tgt, rhs = st.children
    if rhs.op not in ("Var", "Name") or not rhs.value:
        return False
    if tgt.op == "Targets" and len(tgt.children) == 1 and tgt.children[0].op in ("Var", "StoreName", "Name"):
        return True
    return tgt.op in ("Var", "StoreName", "Name") and bool(tgt.value)


def _iter_stmt_block_paths(stmts: list[ast.stmt], path: tuple[Any, ...] = ()) -> list[tuple[tuple[Any, ...], list[ast.stmt]]]:
    """Enumerate all mutable statement lists inside a function (top-level + nested if/for/while/with/try)."""
    blocks: list[tuple[tuple[Any, ...], list[ast.stmt]]] = [(path, stmts)]
    for idx, s in enumerate(stmts):
        if isinstance(s, (ast.If, ast.For, ast.AsyncFor, ast.While)):
            blocks.extend(_iter_stmt_block_paths(s.body, path + (idx, "body")))
            if s.orelse:
                blocks.extend(_iter_stmt_block_paths(s.orelse, path + (idx, "orelse")))
        elif isinstance(s, (ast.With, ast.AsyncWith)):
            blocks.extend(_iter_stmt_block_paths(s.body, path + (idx, "body")))
        elif isinstance(s, ast.Try):
            blocks.extend(_iter_stmt_block_paths(s.body, path + (idx, "body")))
            for h_i, h in enumerate(s.handlers):
                blocks.extend(_iter_stmt_block_paths(h.body, path + (idx, "handlers", h_i, "body")))
            if s.orelse:
                blocks.extend(_iter_stmt_block_paths(s.orelse, path + (idx, "orelse")))
            if s.finalbody:
                blocks.extend(_iter_stmt_block_paths(s.finalbody, path + (idx, "finalbody")))
    return blocks


def _resolve_stmt_block_path(root_body: list[ast.stmt], path: tuple[Any, ...]) -> list[ast.stmt] | None:
    """Resolve a block path produced by `_iter_stmt_block_paths` onto a deep-copied function body."""
    cur: Any = root_body
    idx = 0
    while idx < len(path):
        step = path[idx]
        if isinstance(step, int):
            if not isinstance(cur, list) or step >= len(cur):
                return None
            cur = cur[step]
            idx += 1
        elif step == "handlers":
            h_i = path[idx + 1]
            cur = getattr(cur, "handlers")[h_i]
            idx += 2
        else:
            cur = getattr(cur, step)
            idx += 1
    return cur if isinstance(cur, list) else None


def _diff_stmt_blocks(
    before_stmts: Sequence[ast.stmt],
    after_stmts: Sequence[ast.stmt],
    context_op: str,
    out_hunks: list[tuple[str, tuple[IRNode, ...], tuple[IRNode, ...], str]],
    depth: int = 0,
) -> None:
    """Recursively align statement lists via LCS and descend into matching compound headers."""
    b_ir = [ast_to_ir(s) for s in before_stmts]
    a_ir = [ast_to_ir(s) for s in after_stmts]
    b_keys = [n.canonical_str() for n in b_ir]
    a_keys = [n.canonical_str() for n in a_ir]
    sm = difflib.SequenceMatcher(None, b_keys, a_keys, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace" and (i2 - i1) == 1 and (j2 - j1) == 1 and depth < 4:
            bs = before_stmts[i1]
            as_ = after_stmts[j1]
            # Descend into compound statements when their header matches so nested edits stay atomic!
            if isinstance(bs, ast.If) and isinstance(as_, ast.If):
                if ast_to_ir(bs.test).canonical_str() == ast_to_ir(as_.test).canonical_str():
                    _diff_stmt_blocks(bs.body, as_.body, "IfBody", out_hunks, depth + 1)
                    _diff_stmt_blocks(bs.orelse, as_.orelse, "IfElse", out_hunks, depth + 1)
                    continue
                elif [ast_to_ir(s).canonical_str() for s in bs.body] == [
                    ast_to_ir(s).canonical_str() for s in as_.body
                ] and [ast_to_ir(s).canonical_str() for s in bs.orelse] == [
                    ast_to_ir(s).canonical_str() for s in as_.orelse
                ]:
                    # Pure condition edit! Emit compact CondRewrite hunk directly!
                    out_hunks.append(
                        (
                            "COND_REWRITE",
                            (IRNode("Cond", "", (ast_to_ir(bs.test),)),),
                            (IRNode("Cond", "", (ast_to_ir(as_.test),)),),
                            "IfTest",
                        )
                    )
                    continue
            if isinstance(bs, ast.For) and isinstance(as_, ast.For):
                if (
                    ast_to_ir(bs.target).canonical_str() == ast_to_ir(as_.target).canonical_str()
                    and ast_to_ir(bs.iter).canonical_str() == ast_to_ir(as_.iter).canonical_str()
                ):
                    _diff_stmt_blocks(bs.body, as_.body, "ForBody", out_hunks, depth + 1)
                    continue
            if isinstance(bs, ast.With) and isinstance(as_, ast.With):
                if [ast_to_ir(x.context_expr).canonical_str() for x in bs.items] == [
                    ast_to_ir(x.context_expr).canonical_str() for x in as_.items
                ]:
                    _diff_stmt_blocks(bs.body, as_.body, "WithBody", out_hunks, depth + 1)
                    continue
            if isinstance(bs, ast.Try) and isinstance(as_, ast.Try):
                if len(bs.handlers) == len(as_.handlers) and all(
                    ast_to_ir(h1.type).canonical_str() == ast_to_ir(h2.type).canonical_str()
                    for h1, h2 in zip(bs.handlers, as_.handlers)
                ):
                    _diff_stmt_blocks(bs.body, as_.body, "TryBody", out_hunks, depth + 1)
                    for h1, h2 in zip(bs.handlers, as_.handlers):
                        _diff_stmt_blocks(h1.body, h2.body, "ExceptBody", out_hunks, depth + 1)
                    continue
        b_slice = tuple(b_ir[i1:i2])
        a_slice = tuple(a_ir[j1:j2])
        # Anchored Insertion Witness Extraction: when inserting a guard/statement before unchanged code,
        # anchor to the first dependent statement referencing an inserted variable (preserving intermediate
        # statements so Plotkin LGG automatically lifts variable-arity gaps into shared `$S*` holes!).
        if tag == "insert" and not b_slice and a_slice and i2 < len(b_ir):
            ins_vars: set[str] = set()
            for n in a_slice:
                ins_vars.update(_ir_free_names(n))
            anchor_end = i2
            max_look = min(len(b_ir), i2 + 6)
            found_anchor = False
            fallback_copy_end: int | None = None
            for k in range(i2, max_look):
                alias_k = _compute_copy_alias_map(b_ir[i2 : k + 1])
                ref_k = _ir_free_names(b_ir[k])
                resolved_k = ref_k | {alias_k[v] for v in ref_k if v in alias_k}
                if resolved_k & ins_vars:
                    if _is_pure_copy_assign(b_ir[k]):
                        # Pure alias (`x = b`): record fallback, keep looking for the actual sink!
                        if fallback_copy_end is None:
                            fallback_copy_end = k + 1
                        continue
                    anchor_end = k + 1
                    found_anchor = True
                    break
            if not found_anchor:
                anchor_end = fallback_copy_end if fallback_copy_end is not None else (i2 + 1)
            b_anchored = tuple(b_ir[i2:anchor_end])
            a_anchored = a_slice + b_anchored
            kind = _classify_edit_kind(b_slice, a_slice)
            out_hunks.append((kind, b_anchored, a_anchored, context_op))
            continue
        kind = _classify_edit_kind(b_slice, a_slice)
        out_hunks.append((kind, b_slice, a_slice, context_op))


def extract_semantic_edit_witnesses(
    before_source: str,
    after_source: str,
    *,
    source_repo: str = "",
    source_commit: str = "",
    source_file: str = "",
    max_hunks: int = 16,
) -> list[SemanticEditWitness]:
    """Extract atomic minimal-edit Semantic-IR witnesses from a `(before, after)` Python source pair."""
    try:
        t_before = ast.parse(before_source)
        t_after = ast.parse(after_source)
    except SyntaxError:
        return []

    f_before = _collect_functions(t_before)
    f_after = _collect_functions(t_after)
    witnesses: list[SemanticEditWitness] = []
    for fname in sorted(set(f_before) & set(f_after)):
        fb, fa = f_before[fname], f_after[fname]
        hunks: list[tuple[str, tuple[IRNode, ...], tuple[IRNode, ...], str]] = []
        _diff_stmt_blocks(fb.body, fa.body, "FunctionDef", hunks, depth=0)
        for idx, (kind, b_seq, a_seq, ctx_op) in enumerate(hunks):
            if not b_seq and not a_seq:
                continue
            wid_raw = f"{source_repo}:{source_commit}:{source_file}:{fname}:{idx}:{kind}"
            wid = hashlib.sha256(wid_raw.encode("utf-8")).hexdigest()[:12]
            witnesses.append(
                SemanticEditWitness(
                    witness_id=wid,
                    function_name=fname,
                    edit_kind=kind,
                    before_ir=b_seq,
                    after_ir=a_seq,
                    context_op=ctx_op,
                    source_repo=source_repo,
                    source_commit=source_commit,
                    source_file=source_file,
                )
            )
            if len(witnesses) >= max_hunks:
                return witnesses
    return witnesses


# ---------------------------------------------------------------------------
# 3. Variable-Arity Plotkin LGG (Anti-Unification with Typed & Variadic Holes)
# ---------------------------------------------------------------------------


@dataclass
class SemanticEditRule:
    """Generalized variable-arity Semantic-IR rewrite rule induced by Plotkin LGG."""

    rule_id: str
    edit_kind: str
    before_pattern: tuple[IRNode, ...]
    after_template: tuple[IRNode, ...]
    hole_types: dict[str, str]
    shared_holes: tuple[str, ...]
    specificity: float
    concrete_anchors: int
    support_witnesses: tuple[str, ...] = ()
    mdl_gain: float = 0.0

    def pattern_size(self) -> int:
        return sum(n.size() for n in self.before_pattern) + sum(n.size() for n in self.after_template)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "edit_kind": self.edit_kind,
            "before_arity": len(self.before_pattern),
            "after_arity": len(self.after_template),
            "has_variadic_holes": any(
                n.op == "HoleStar" for n in (*self.before_pattern, *self.after_template)
            ),
            "hole_types": dict(self.hole_types),
            "shared_holes": list(self.shared_holes),
            "specificity": round(self.specificity, 4),
            "concrete_anchors": self.concrete_anchors,
            "support_count": len(self.support_witnesses),
            "support_witnesses": list(self.support_witnesses[:8]),
            "mdl_gain": round(self.mdl_gain, 2),
            "before_pattern": [n.canonical_str()[:110] for n in self.before_pattern[:4]],
            "after_template": [n.canonical_str()[:110] for n in self.after_template[:4]],
        }


def _infer_hole_type(t1: IRNode, t2: IRNode) -> str:
    if t1.op == "Var" and t2.op == "Var":
        return "VAR"
    if t1.op == "Lit" and t2.op == "Lit":
        return "CONST"
    if t1.op == "Attr" and t2.op == "Attr":
        return "ATTR"
    if t1.op in ("Compare", "BoolOp", "UnaryOp") and t2.op in ("Compare", "BoolOp", "UnaryOp"):
        return "BOOL"
    if t1.op in ("Return", "Raise", "Assign", "IfStmt", "GuardStmt", "ExprStmt", "ForStmt", "WhileStmt", "TryStmt") and (
        t2.op in ("Return", "Raise", "Assign", "IfStmt", "GuardStmt", "ExprStmt", "ForStmt", "WhileStmt", "TryStmt")
    ):
        return "STMT"
    return "EXPR"


def _node_similarity(a: IRNode, b: IRNode) -> float:
    if a.canonical_str() == b.canonical_str():
        return 3.0
    if a.op == b.op:
        val_bonus = 0.8 if (a.value and a.value == b.value) else 0.0
        arity_bonus = 0.5 if len(a.children) == len(b.children) else 0.1
        return 1.2 + val_bonus + arity_bonus
    # Compatible control/guard statements still align weakly
    if {a.op, b.op} <= {"GuardStmt", "IfStmt"}:
        return 0.9
    return 0.0


def _align_ir_sequences(
    seq1: Sequence[IRNode],
    seq2: Sequence[IRNode],
) -> list[tuple[IRNode | None, IRNode | None]]:
    """Optimal needleman-wunsch / LCS sequence alignment for variable-arity IR blocks."""
    n, m = len(seq1), len(seq2)
    if n == 0 and m == 0:
        return []
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    bt = [[0] * (m + 1) for _ in range(n + 1)]  # 1=diag, 2=up(seq1 only), 3=left(seq2 only)
    for i in range(1, n + 1):
        bt[i][0] = 2
    for j in range(1, m + 1):
        bt[0][j] = 3
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            sim = _node_similarity(seq1[i - 1], seq2[j - 1])
            d = dp[i - 1][j - 1] + (sim if sim > 0.0 else -0.35)
            u = dp[i - 1][j] - 0.15
            l = dp[i][j - 1] - 0.15
            if d >= u and d >= l:
                dp[i][j] = d
                bt[i][j] = 1
            elif u >= l:
                dp[i][j] = u
                bt[i][j] = 2
            else:
                dp[i][j] = l
                bt[i][j] = 3
    aligned: list[tuple[IRNode | None, IRNode | None]] = []
    i, j = n, m
    while i > 0 or j > 0:
        mv = bt[i][j]
        if mv == 1 and i > 0 and j > 0:
            aligned.append((seq1[i - 1], seq2[j - 1]))
            i -= 1
            j -= 1
        elif mv == 2 and i > 0:
            aligned.append((seq1[i - 1], None))
            i -= 1
        else:
            aligned.append((None, seq2[j - 1]))
            j -= 1
    aligned.reverse()
    return aligned


class _PlotkinState:
    """Bijection table `phi[(canon_t1, canon_t2)] -> hole_node` preserving shared variables."""

    def __init__(self) -> None:
        self.phi: dict[tuple[str, str], IRNode] = {}
        self.counter = 0
        self.star_counter = 0

    def hole_for(self, t1: IRNode, t2: IRNode) -> IRNode:
        key = (t1.canonical_str(), t2.canonical_str())
        existing = self.phi.get(key)
        if existing is not None:
            return existing
        htype = _infer_hole_type(t1, t2)
        prefix = {
            "VAR": "V",
            "CONST": "C",
            "ATTR": "A",
            "BOOL": "B",
            "STMT": "T",
            "EXPR": "E",
        }.get(htype, "H")
        name = f"${prefix}{self.counter}"
        self.counter += 1
        h = IRNode("Hole", name, (), hole_type=htype)
        self.phi[key] = h
        return h

    def star_hole(self, seq1_extra: Sequence[IRNode] = (), seq2_extra: Sequence[IRNode] = ()) -> IRNode:
        key = (
            tuple(n.canonical_str() for n in seq1_extra),
            tuple(n.canonical_str() for n in seq2_extra),
        )
        if key != ((), ()):
            existing = self.phi.get(("STAR", str(key)))
            if existing is not None:
                return existing
        name = f"$S{self.star_counter}*"
        self.star_counter += 1
        h = IRNode("HoleStar", name, (), hole_type="STMT_SEQ")
        if key != ((), ()):
            self.phi[("STAR", str(key))] = h
        return h

    def attr_hole(self, op: str, v1: str, v2: str) -> str:
        key = (f"ATTRVAL:{op}:{v1}", f"ATTRVAL:{op}:{v2}")
        existing = self.phi.get(key)
        if existing is not None:
            return existing.value
        name = f"$A{self.counter}"
        self.counter += 1
        h = IRNode("Hole", name, (), hole_type="ATTR")
        self.phi[key] = h
        return name


def plotkin_lgg_ir(t1: IRNode, t2: IRNode, state: _PlotkinState | None = None) -> IRNode:
    """Exact Plotkin Least-General Generalization over two Semantic-IR trees (with variadic Block support)."""
    st = state if state is not None else _PlotkinState()
    if t1.canonical_str() == t2.canonical_str():
        return t1
    if t1.is_hole() or t2.is_hole():
        return st.hole_for(t1, t2)

    # Normalize GuardStmt <-> single-branch IfStmt seamlessly so guard rules unify across styles!
    if t1.op == "GuardStmt" and t2.op == "IfStmt" and len(t1.children) == 2 and len(t2.children) == 3:
        t1_as_if = IRNode("IfStmt", "", (t1.children[0], IRNode("Block", "", (t1.children[1],)), IRNode("Block", "", ())))
        return plotkin_lgg_ir(t1_as_if, t2, st)
    if t2.op == "GuardStmt" and t1.op == "IfStmt" and len(t2.children) == 2 and len(t1.children) == 3:
        t2_as_if = IRNode("IfStmt", "", (t2.children[0], IRNode("Block", "", (t2.children[1],)), IRNode("Block", "", ())))
        return plotkin_lgg_ir(t1, t2_as_if, st)

    # Variadic sequence blocks (`Block`, `Args`, `KwArgs`, `BoolOp`, `List`, `Tuple`)
    if t1.op == t2.op and t1.op in ("Block", "Args", "KwArgs", "BoolOp", "List", "Tuple"):
        val = t1.value if t1.value == t2.value else ""
        if len(t1.children) == len(t2.children):
            return IRNode(t1.op, val, tuple(plotkin_lgg_ir(c1, c2, st) for c1, c2 in zip(t1.children, t2.children)))
        seq = plotkin_lgg_sequence(t1.children, t2.children, st)
        return IRNode(t1.op, val, seq)

    if t1.op == t2.op and len(t1.children) == len(t2.children):
        # For leaf nodes (`Var`, `Lit`), differing values generalize to a typed hole
        if not t1.children:
            return st.hole_for(t1, t2)
        # Preserve matching op attribute (`BinOp.Add`, `Compare.Is`, `MethodCall.strip`),
        # else bind a shared attribute hole (`$A0`) so before->after preserves the exact method/attr name!
        val = t1.value if t1.value == t2.value else st.attr_hole(t1.op, t1.value, t2.value)
        children = tuple(plotkin_lgg_ir(c1, c2, st) for c1, c2 in zip(t1.children, t2.children))
        return IRNode(t1.op, val, children)

    return st.hole_for(t1, t2)


def plotkin_lgg_sequence(
    seq1: Sequence[IRNode],
    seq2: Sequence[IRNode],
    state: _PlotkinState,
) -> tuple[IRNode, ...]:
    """Variable-arity Plotkin LGG over two statement/arg sequences with shared-context `$S*` holes."""
    if not seq1 and not seq2:
        return ()
    if not seq1 or not seq2:
        return (state.star_hole(seq1, seq2),)
    aligned = _align_ir_sequences(seq1, seq2)
    out: list[IRNode] = []
    idx = 0
    while idx < len(aligned):
        a, b = aligned[idx]
        if a is not None and b is not None:
            out.append(plotkin_lgg_ir(a, b, state))
            idx += 1
        else:
            s1_ex: list[IRNode] = []
            s2_ex: list[IRNode] = []
            while idx < len(aligned) and (aligned[idx][0] is None or aligned[idx][1] is None):
                ea, eb = aligned[idx]
                if ea is not None:
                    s1_ex.append(ea)
                if eb is not None:
                    s2_ex.append(eb)
                idx += 1
            out.append(state.star_hole(s1_ex, s2_ex))
    return tuple(out)


def anti_unify_semantic_witnesses(
    w1: SemanticEditWitness,
    w2: SemanticEditWitness,
    *,
    min_concrete_anchors: int = 2,
) -> SemanticEditRule | None:
    """Variable-arity Plotkin LGG over two SemanticEditWitnesses (exact + E-Graph modulo copy/equational theory)."""
    state = _PlotkinState()
    before_pat = plotkin_lgg_sequence(w1.before_ir, w2.before_ir, state)
    after_tpl = plotkin_lgg_sequence(w1.after_ir, w2.after_ir, state)

    raw_b_holes = set().union(*(n.hole_names() for n in before_pat)) if before_pat else set()
    raw_a_holes = set().union(*(n.hole_names() for n in after_tpl)) if after_tpl else set()
    raw_unbound = len(raw_a_holes - raw_b_holes)
    raw_concrete = sum(n.concrete_nodes() for n in (*before_pat, *after_tpl))
    # E-Graph Modulo-Theory LGG (MIT PLDI-2026 E-Stitch): try canonical e-class representatives
    # and adopt them when they reduce unbound template holes OR strictly increase concrete anchors!
    cb1 = _egraph_canonicalize_stmt_seq(w1.before_ir)
    cb2 = _egraph_canonicalize_stmt_seq(w2.before_ir)
    ca1 = _egraph_canonicalize_stmt_seq(w1.after_ir)
    ca2 = _egraph_canonicalize_stmt_seq(w2.after_ir)
    if (cb1, cb2, ca1, ca2) != (w1.before_ir, w2.before_ir, w1.after_ir, w2.after_ir):
        st_eq = _PlotkinState()
        bp_eq = plotkin_lgg_sequence(cb1, cb2, st_eq)
        at_eq = plotkin_lgg_sequence(ca1, ca2, st_eq)
        eq_b_holes = set().union(*(n.hole_names() for n in bp_eq)) if bp_eq else set()
        eq_a_holes = set().union(*(n.hole_names() for n in at_eq)) if at_eq else set()
        eq_unbound = len(eq_a_holes - eq_b_holes)
        eq_concrete = sum(n.concrete_nodes() for n in (*bp_eq, *at_eq))
        if eq_unbound < raw_unbound or (eq_unbound == raw_unbound and eq_concrete > raw_concrete):
            before_pat, after_tpl = bp_eq, at_eq

    all_nodes = (*before_pat, *after_tpl)
    if not all_nodes:
        return None
    total_sz = sum(n.size() for n in all_nodes)
    concrete = sum(n.concrete_nodes() for n in all_nodes)
    if concrete < min_concrete_anchors:
        return None

    hole_types: dict[str, str] = {}
    before_holes: set[str] = set()
    after_holes: set[str] = set()
    for n in before_pat:
        before_holes.update(n.hole_names())
        hole_types.update(n.hole_types_map())
    for n in after_tpl:
        after_holes.update(n.hole_names())
        hole_types.update(n.hole_types_map())

    # Reject mathematically degenerate wildcard rules:
    # 1. before_pattern with zero concrete AST anchors (matches every function in Python)
    # 2. unbound variadic star holes (`$S*`) introduced on the RHS (unexecutable arbitrary code)
    # 3. identity/no-op rules where before_pattern == after_template
    before_concrete = sum(n.concrete_nodes() for n in before_pat)
    unbound_after_stars = [h for h in (after_holes - before_holes) if h.endswith("*")]
    if before_concrete < 1 or unbound_after_stars:
        return None
    if tuple(n.canonical_str() for n in before_pat) == tuple(n.canonical_str() for n in after_tpl):
        return None

    shared = tuple(sorted(h for h in (before_holes & after_holes) if not h.endswith("*")))
    specificity = concrete / max(1, total_sz)
    kind = w1.edit_kind if w1.edit_kind == w2.edit_kind else f"{w1.edit_kind}_OR_{w2.edit_kind}"
    sig_raw = "|".join([kind] + [n.canonical_str() for n in before_pat] + ["=>"] + [n.canonical_str() for n in after_tpl])
    rid = "ESTITCH_" + hashlib.sha256(sig_raw.encode("utf-8")).hexdigest()[:12]
    return SemanticEditRule(
        rule_id=rid,
        edit_kind=kind,
        before_pattern=before_pat,
        after_template=after_tpl,
        hole_types=hole_types,
        shared_holes=shared,
        specificity=specificity,
        concrete_anchors=concrete,
        support_witnesses=(w1.witness_id, w2.witness_id),
    )


def is_closed_executable_rule(
    rule: SemanticEditRule,
    *,
    max_unbound_scalar: int = 0,
) -> bool:
    """Return True iff `rule` is executable from `before_pattern` alone without peeking at the answer.

    Enforces:
      - at least 1 concrete AST anchor in `before_pattern` (not pure `$S0*` wildcard),
      - zero unbound variadic `$S*` holes introduced on `after_template`,
      - at most `max_unbound_scalar` unbound scalar holes on `after_template` (0 = strictly closed),
      - non-identity transformation (`before_pattern != after_template`).
    """
    if not rule.before_pattern or not rule.after_template:
        return False
    if sum(n.concrete_nodes() for n in rule.before_pattern) < 1:
        return False
    before_holes = set().union(*(n.hole_names() for n in rule.before_pattern))
    after_holes = set().union(*(n.hole_names() for n in rule.after_template))
    unbound = after_holes - before_holes
    if any(h.endswith("*") for h in unbound):
        return False
    if len(unbound) > max_unbound_scalar:
        return False
    if tuple(n.canonical_str() for n in rule.before_pattern) == tuple(
        n.canonical_str() for n in rule.after_template
    ):
        return False
    return True


# ---------------------------------------------------------------------------
# 4. Pattern Unification & Rule Application (Variable-Arity Matching!)
# ---------------------------------------------------------------------------


def unify_ir_pattern(
    pattern: IRNode,
    target: IRNode,
    bindings: dict[str, IRNode],
) -> bool:
    """Match a Semantic-IR pattern with typed holes against a concrete target IRNode."""
    if pattern.op == "Hole":
        name = pattern.value
        ht = pattern.hole_type
        if ht == "VAR" and target.op != "Var":
            return False
        if ht == "CONST" and target.op != "Lit":
            return False
        if ht == "BOOL" and target.op not in ("Compare", "BoolOp", "UnaryOp", "Var", "Attr", "MethodCall", "Call", "IsInstance"):
            return False
        prev = bindings.get(name)
        if prev is not None:
            return prev.canonical_str() == target.canonical_str()
        bindings[name] = target
        return True
    if pattern.op == "HoleStar":
        return True
    # Allow GuardStmt <-> IfStmt unification
    if pattern.op == "IfStmt" and target.op == "GuardStmt" and len(target.children) == 2:
        target = IRNode("IfStmt", "", (target.children[0], IRNode("Block", "", (target.children[1],)), IRNode("Block", "", ())))
    if pattern.op == "GuardStmt" and target.op == "IfStmt" and len(target.children) == 3 and len(target.children[1].children) == 1 and not target.children[2].children:
        target = IRNode("GuardStmt", target.children[1].children[0].op, (target.children[0], target.children[1].children[0]))

    if pattern.op != target.op:
        return False
    if pattern.value.startswith("$"):
        prev_attr = bindings.get(pattern.value)
        if prev_attr is not None:
            if prev_attr.value != target.value:
                return False
        else:
            bindings[pattern.value] = IRNode("AttrVal", target.value)
    elif pattern.value and pattern.value != "*" and pattern.value != target.value:
        return False
    if pattern.op in ("Block", "Args", "KwArgs", "BoolOp", "List", "Tuple") and any(
        c.op == "HoleStar" for c in pattern.children
    ):
        return unify_ir_sequence(pattern.children, target.children, bindings)
    if len(pattern.children) != len(target.children):
        return False
    for pc, tc in zip(pattern.children, target.children):
        if not unify_ir_pattern(pc, tc, bindings):
            return False
    return True


def unify_ir_sequence(
    pattern_seq: Sequence[IRNode],
    target_seq: Sequence[IRNode],
    bindings: dict[str, IRNode],
) -> bool:
    """Backtracking variable-arity sequence matcher supporting `$S*` Kleene-star holes."""
    plen, tlen = len(pattern_seq), len(target_seq)

    def _match(pi: int, ti: int, cur_b: dict[str, IRNode]) -> dict[str, IRNode] | None:
        if pi == plen:
            return cur_b if ti == tlen else None
        p = pattern_seq[pi]
        if p.op == "HoleStar":
            prev_s = cur_b.get(p.value)
            if prev_s is not None and prev_s.op == "SeqSlice":
                want = prev_s.children
                k_end = ti + len(want)
                if k_end <= tlen and all(
                    want[j].canonical_str() == target_seq[ti + j].canonical_str()
                    for j in range(len(want))
                ):
                    return _match(pi + 1, k_end, cur_b)
                return None
            # Try matching 0..remaining elements greedily (shortest first for minimal match)
            for k in range(ti, tlen + 1):
                nb = dict(cur_b)
                nb[p.value] = IRNode("SeqSlice", "", tuple(target_seq[ti:k]))
                res = _match(pi + 1, k, nb)
                if res is not None:
                    return res
            return None
        if ti >= tlen:
            return None
        nb = dict(cur_b)
        if not unify_ir_pattern(p, target_seq[ti], nb):
            return None
        return _match(pi + 1, ti + 1, nb)

    res = _match(0, 0, dict(bindings))
    if res is None:
        return False
    bindings.clear()
    bindings.update(res)
    return True


def instantiate_ir_template(template: IRNode, bindings: Mapping[str, IRNode]) -> IRNode:
    """Substitute bound holes (including `$A*` attribute holes) into an IR template."""
    if template.op == "Hole":
        return bindings.get(template.value, template)
    if template.op == "HoleStar":
        return bindings.get(template.value, IRNode("SeqSlice", "", ()))
    val = template.value
    if val.startswith("$") and val in bindings:
        val = bindings[val].value
    new_children: list[IRNode] = []
    for c in template.children:
        inst = instantiate_ir_template(c, bindings)
        if inst.op == "SeqSlice":
            new_children.extend(inst.children)
        else:
            new_children.append(inst)
    return IRNode(template.op, val, tuple(new_children), template.hole_type)


def _instantiate_seq(template_seq: Sequence[IRNode], bindings: Mapping[str, IRNode]) -> tuple[IRNode, ...]:
    out: list[IRNode] = []
    for n in template_seq:
        inst = instantiate_ir_template(n, bindings)
        if inst.op == "SeqSlice":
            out.extend(inst.children)
        else:
            out.append(inst)
    return tuple(out)


def rule_matches_witness(
    rule: SemanticEditRule,
    witness: SemanticEditWitness,
    *,
    require_closed: bool = True,
) -> tuple[bool, dict[str, IRNode]]:
    """Check whether a generalized SemanticEditRule compresses/matches a concrete witness.

    When `require_closed=True` (default), enforces strict forward executability:
      - `is_closed_executable_rule(rule)` must hold (zero unbound RHS wildcards/holes),
      - bindings are inferred strictly from `witness.before_ir` alone (never by peeking at `after_ir`),
      - instantiating `rule.after_template` with those bindings must exactly match `witness.after_ir`
        (or its e-graph canonical form).
    """
    if require_closed and not is_closed_executable_rule(rule):
        return False, {}
    bindings: dict[str, IRNode] = {}
    if unify_ir_sequence(rule.before_pattern, witness.before_ir, bindings):
        if require_closed:
            pred = _instantiate_seq(rule.after_template, bindings)
            if len(pred) == len(witness.after_ir) and all(
                p.canonical_str() == w.canonical_str() for p, w in zip(pred, witness.after_ir)
            ):
                return True, bindings
        elif unify_ir_sequence(rule.after_template, witness.after_ir, bindings):
            return True, bindings
    # E-Graph Modulo-Theory fallback: canonicalize both pattern and witness modulo equational theory
    cb_pat = tuple(egraph_canonicalize_ir(n) for n in rule.before_pattern)
    ca_tpl = tuple(egraph_canonicalize_ir(n) for n in rule.after_template)
    cb_wit = tuple(egraph_canonicalize_ir(n) for n in witness.before_ir)
    ca_wit = tuple(egraph_canonicalize_ir(n) for n in witness.after_ir)
    bindings_eq: dict[str, IRNode] = {}
    if unify_ir_sequence(cb_pat, cb_wit, bindings_eq):
        if require_closed:
            pred_eq = tuple(egraph_canonicalize_ir(n) for n in _instantiate_seq(ca_tpl, bindings_eq))
            if len(pred_eq) == len(ca_wit) and all(
                p.canonical_str() == w.canonical_str() for p, w in zip(pred_eq, ca_wit)
            ):
                return True, bindings_eq
        elif unify_ir_sequence(ca_tpl, ca_wit, bindings_eq):
            return True, bindings_eq
    return False, {}


def _splice_mutated_function(
    src_lines: list[str],
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    mutate_fn: Callable[[ast.FunctionDef | ast.AsyncFunctionDef], bool],
) -> str | None:
    """Copy and splice ONLY `fn_node` back into `src_lines` (100x faster than deepcopying full module)."""
    fn_copy = copy.deepcopy(fn_node)
    if not mutate_fn(fn_copy):
        return None
    ast.fix_missing_locations(fn_copy)
    try:
        unparsed = ast.unparse(fn_copy)
    except Exception:
        return None
    indent = " " * getattr(fn_node, "col_offset", 0)
    if indent:
        unparsed = "\n".join((indent + ln) if ln else "" for ln in unparsed.splitlines())
    decs = getattr(fn_node, "decorator_list", ()) or ()
    start_ln = (min(getattr(d, "lineno", fn_node.lineno) for d in decs) if decs else fn_node.lineno) - 1
    end_ln = getattr(fn_node, "end_lineno", None)
    if end_ln is None or start_ln < 0 or end_ln > len(src_lines):
        return None
    new_lines = src_lines[:start_ln] + unparsed.splitlines() + src_lines[end_ln:]
    return "\n".join(new_lines) + ("\n" if src_lines else "")


def apply_semantic_edit_rule_to_source(
    rule: SemanticEditRule,
    target_source: str,
    *,
    target_function: str | None = None,
    extra_bindings: Mapping[str, IRNode] | None = None,
) -> list[dict[str, Any]]:
    """Apply a generalized SemanticEditRule to candidate sites in `target_source` (exact + E-Graph modulo copy/equational theory)."""
    try:
        tree = ast.parse(target_source)
    except SyntaxError:
        return []
    src_lines = target_source.splitlines()
    funcs = _collect_functions(tree)
    candidates: list[dict[str, Any]] = []
    seen_srcs: set[str] = set()

    # Non-star concrete pattern nodes required for matching
    has_non_star_before = any(n.op != "HoleStar" for n in rule.before_pattern)
    if not has_non_star_before:
        return []

    canon_before_pat = tuple(egraph_canonicalize_ir(n) for n in rule.before_pattern)

    is_cond_rule = (
        len(rule.before_pattern) == 1
        and len(rule.after_template) == 1
        and rule.before_pattern[0].op == "Cond"
        and rule.after_template[0].op == "Cond"
    )

    for fname, fn_node in funcs.items():
        if target_function and fname != target_function and not fname.endswith(f".{target_function}"):
            continue

        # Fast path for pure condition-rewrite rules (`COND_REWRITE`) on any `if` test inside the function
        if is_cond_rule:
            b_pat = rule.before_pattern[0]
            cb_pat = canon_before_pat[0]
            a_tpl = rule.after_template[0]
            for blk_path, blk_stmts in _iter_stmt_block_paths(fn_node.body):
                for s_idx, stmt in enumerate(blk_stmts):
                    if not isinstance(stmt, ast.If):
                        continue
                    cond_ir = IRNode("Cond", "", (ast_to_ir(stmt.test),))
                    bmap: dict[str, IRNode] = dict(extra_bindings or {})
                    matched = unify_ir_pattern(b_pat, cond_ir, bmap)
                    if not matched:
                        bmap_eq: dict[str, IRNode] = dict(extra_bindings or {})
                        if unify_ir_pattern(cb_pat, egraph_canonicalize_ir(cond_ir), bmap_eq):
                            bmap = bmap_eq
                            matched = True
                    if not matched:
                        continue
                    inst = instantiate_ir_template(a_tpl, bmap)
                    if inst.hole_names() or not inst.children:
                        continue
                    new_test = ir_to_ast(inst.children[0])
                    if not isinstance(new_test, ast.expr):
                        continue
                    def _mut_cond(fc: ast.FunctionDef | ast.AsyncFunctionDef, bp=blk_path, si=s_idx, nt=new_test) -> bool:
                        blk_copy = _resolve_stmt_block_path(fc.body, bp)
                        if blk_copy is None or si >= len(blk_copy) or not isinstance(blk_copy[si], ast.If):
                            return False
                        blk_copy[si].test = nt
                        return True
                    patched = _splice_mutated_function(src_lines, fn_node, _mut_cond)
                    if not patched:
                        continue
                    if patched != target_source and patched not in seen_srcs:
                        seen_srcs.add(patched)
                        candidates.append(
                            {
                                "rule_id": rule.rule_id,
                                "function": fname,
                                "window": [s_idx, s_idx + 1],
                                "patched_source": patched,
                                "bindings": {k: v.canonical_str()[:64] for k, v in bmap.items() if not k.endswith("*")},
                            }
                        )
                    if len(candidates) >= 8:
                        return candidates
            continue

        # General statement-block matching across top-level AND nested blocks (`If`, `For`, `While`, `With`, `Try`)
        for blk_path, blk_stmts in _iter_stmt_block_paths(fn_node.body):
            body_ir = [ast_to_ir(s) for s in blk_stmts]
            n_b = len(body_ir)
            if n_b == 0:
                continue
            windows: list[tuple[int, int]] = []
            if any(p.op == "HoleStar" for p in rule.before_pattern):
                windows.append((0, n_b))
                for i in range(n_b):
                    for j in range(i + 1, min(n_b, i + 6) + 1):
                        windows.append((i, j))
            else:
                k = len(rule.before_pattern)
                for i in range(max(0, n_b - k + 1)):
                    windows.append((i, i + k))

            for wi, wj in windows:
                raw_slice = body_ir[wi:wj]
                bmap = dict(extra_bindings or {})
                matched = unify_ir_sequence(rule.before_pattern, raw_slice, bmap)
                if not matched:
                    # E-Graph Modulo-Theory & Copy-Alias E-Class Matching:
                    # Resolve pure local alias chains (`y = c; z = y` -> `c`) AND equational identities
                    # while preserving the raw un-rewritten statements for any `$S*` SeqSlice!
                    alias_map = _compute_copy_alias_map(body_ir[:wj])
                    canon_slice = [
                        egraph_canonicalize_ir(_rewrite_ir_names(st, alias_map)) for st in raw_slice
                    ]
                    bmap_eq = dict(extra_bindings or {})
                    if unify_ir_sequence(canon_before_pat, canon_slice, bmap_eq):
                        if any(k.endswith("*") for k in bmap_eq):
                            raw_idx = 0
                            for pat_n in canon_before_pat:
                                if pat_n.op == "HoleStar" and pat_n.value in bmap_eq:
                                    sl_len = len(bmap_eq[pat_n.value].children)
                                    bmap_eq[pat_n.value] = IRNode(
                                        "SeqSlice", "", tuple(raw_slice[raw_idx : raw_idx + sl_len])
                                    )
                                    raw_idx += sl_len
                                else:
                                    raw_idx += 1
                        bmap = bmap_eq
                        matched = True
                if not matched:
                    continue
                # Instantiate `after_template`
                new_ir_stmts: list[IRNode] = []
                for tnode in rule.after_template:
                    inst = instantiate_ir_template(tnode, bmap)
                    if inst.op == "SeqSlice":
                        new_ir_stmts.extend(inst.children)
                    else:
                        new_ir_stmts.append(inst)
                if any(n.hole_names() for n in new_ir_stmts):
                    continue
                ast_stmts: list[ast.stmt] = []
                ok_lower = True
                for n in new_ir_stmts:
                    a_n = ir_to_ast(n)
                    if not isinstance(a_n, ast.stmt):
                        ok_lower = False
                        break
                    ast_stmts.append(a_n)
                if not ok_lower:
                    continue
                def _mut_blk(fc: ast.FunctionDef | ast.AsyncFunctionDef, bp=blk_path, i0=wi, i1=wj, st=ast_stmts) -> bool:
                    blk_copy = _resolve_stmt_block_path(fc.body, bp)
                    if blk_copy is None:
                        return False
                    blk_copy[i0:i1] = copy.deepcopy(st)
                    if not blk_copy:
                        blk_copy[:] = [ast.Pass()]
                    return True
                patched = _splice_mutated_function(src_lines, fn_node, _mut_blk)
                if not patched:
                    continue
                if patched != target_source and patched not in seen_srcs:
                    seen_srcs.add(patched)
                    candidates.append(
                        {
                            "rule_id": rule.rule_id,
                            "function": fname,
                            "window": [wi, wj],
                            "patched_source": patched,
                            "bindings": {k: v.canonical_str()[:64] for k, v in bmap.items() if not k.endswith("*")},
                        }
                    )
            if len(candidates) >= 8:
                return candidates
    return candidates


def _ir_structural_sig(seq: Sequence[IRNode]) -> tuple[str, ...]:
    return tuple(n.op for n in seq[:4])


def _extract_minimal_subtree_deltas(w: SemanticEditWitness) -> list[SemanticEditWitness]:
    """Decompose a single-statement rewrite witness into its minimal differing subtree edit witness."""
    out: list[SemanticEditWitness] = []
    if len(w.before_ir) != 1 or len(w.after_ir) != 1:
        return out
    b, a = w.before_ir[0], w.after_ir[0]
    depth = 0
    while b.op == a.op and b.value == a.value and len(b.children) == len(a.children) and depth < 6:
        diff_idx = [i for i, (bc, ac) in enumerate(zip(b.children, a.children)) if bc.canonical_str() != ac.canonical_str()]
        if len(diff_idx) != 1:
            break
        idx = diff_idx[0]
        b, a = b.children[idx], a.children[idx]
        depth += 1
        if b.size() >= 2 and a.size() >= 2 and b.canonical_str() != w.before_ir[0].canonical_str():
            out.append(
                SemanticEditWitness(
                    witness_id=f"{w.witness_id}_sub{depth}",
                    function_name=w.function_name,
                    edit_kind=f"SUB_{b.op}_TO_{a.op}",
                    before_ir=(b,),
                    after_ir=(a,),
                    context_op=w.context_op,
                    source_repo=w.source_repo,
                    source_commit=w.source_commit,
                    source_file=w.source_file,
                )
            )
    return out


def induce_open_hole_operators(
    witnesses: Sequence[SemanticEditWitness],
    *,
    max_library_size: int = 48,
    max_unbound_scalar: int = 3,
    min_specificity: float = 0.22,
    include_subtree_deltas: bool = True,
) -> dict[str, Any]:
    """Induce composable Open-Hole E-Stitch Edit Operators across repos (holes filled at test time).

    Unlike closed-template memorization (`require_closed=True`), retains generalized operators
    with 1..`max_unbound_scalar` typed holes (`VAR`, `CONST`, `BOOL`, `EXPR`, `STMT`) while
    still rejecting degenerate no-anchor wildcards (`before_concrete < 1`) and unbound `$S*`
    star-insertions. Groups candidates by structural signature so cross-repo patterns unify.
    """
    t0 = time.perf_counter()
    expanded: list[SemanticEditWitness] = []
    for w in witnesses:
        if w.node_count >= 2:
            expanded.append(w)
            if include_subtree_deltas:
                expanded.extend(_extract_minimal_subtree_deltas(w))

    raw_nodes = sum(w.node_count for w in expanded)
    if len(expanded) < 2 or raw_nodes == 0:
        return {
            "schema": SCHEMA,
            "witnesses_total": len(expanded),
            "library_size": 0,
            "covered_witnesses": 0,
            "coverage_rate": 0.0,
            "empirical_k_hat": 0.0,
            "library": [],
            "_rules": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "model_calls": PRODUCER_MODEL_CALLS,
        }

    uncovered_idx = list(range(len(expanded)))
    library: list[SemanticEditRule] = []
    covered_set: set[int] = set()
    total_apps = 0
    total_saved = 0
    pair_rule_cache: dict[tuple[int, int], SemanticEditRule | None] = {}
    root_ops_by_idx: list[tuple[str, str]] = [
        (w.before_ir[0].op if w.before_ir else "", w.after_ir[0].op if w.after_ir else "")
        for w in expanded
    ]

    for _round in range(max_library_size):
        if len(uncovered_idx) < 2:
            break
        # Group by (edit_kind, before_root_ops, after_root_ops) so structural siblings across ALL repos pair!
        by_sig: dict[tuple[Any, ...], list[int]] = defaultdict(list)
        by_kind: dict[str, list[int]] = defaultdict(list)
        for idx in uncovered_idx:
            w = expanded[idx]
            by_sig[(w.edit_kind, _ir_structural_sig(w.before_ir), _ir_structural_sig(w.after_ir))].append(idx)
            by_kind[w.edit_kind].append(idx)

        pair_cands: list[tuple[int, int]] = []
        seen_pairs: set[tuple[int, int]] = set()
        for idxs in sorted(by_sig.values(), key=len, reverse=True):
            for a_i in range(min(len(idxs), 10)):
                for b_i in range(a_i + 1, min(len(idxs), a_i + 6)):
                    p = (idxs[a_i], idxs[b_i])
                    if p not in seen_pairs:
                        seen_pairs.add(p)
                        pair_cands.append(p)
                    if len(pair_cands) >= 160:
                        break
                if len(pair_cands) >= 160:
                    break
            if len(pair_cands) >= 160:
                break
        if len(pair_cands) < 160:
            for idxs in sorted(by_kind.values(), key=len, reverse=True):
                for a_i in range(min(len(idxs), 10)):
                    for b_i in range(a_i + 1, min(len(idxs), a_i + 5)):
                        p = (idxs[a_i], idxs[b_i])
                        if p not in seen_pairs:
                            seen_pairs.add(p)
                            pair_cands.append(p)
                        if len(pair_cands) >= 200:
                            break
                    if len(pair_cands) >= 200:
                        break
                if len(pair_cands) >= 200:
                    break

        seen_rids: set[str] = set()
        best_rule: SemanticEditRule | None = None
        best_matches: list[int] = []
        best_gain = 0.0

        for i1, i2 in pair_cands:
            if (i1, i2) not in pair_rule_cache:
                pair_rule_cache[(i1, i2)] = anti_unify_semantic_witnesses(
                    expanded[i1], expanded[i2], min_concrete_anchors=2
                )
            rule = pair_rule_cache[(i1, i2)]
            if rule is None or rule.rule_id in seen_rids:
                continue
            seen_rids.add(rule.rule_id)
            if not is_closed_executable_rule(rule, max_unbound_scalar=max_unbound_scalar):
                continue
            if rule.specificity < min_specificity:
                continue

            b_req = rule.before_pattern[0].op if rule.before_pattern and rule.before_pattern[0].op not in ("Hole", "HoleStar") else ""
            a_req = rule.after_template[0].op if rule.after_template and rule.after_template[0].op not in ("Hole", "HoleStar") else ""

            matched: list[int] = []
            savings_sum = 0
            for idx in uncovered_idx:
                rb, ra = root_ops_by_idx[idx]
                if b_req and rb != b_req and not (b_req in ("IfStmt", "GuardStmt") and rb in ("IfStmt", "GuardStmt")):
                    continue
                if a_req and ra != a_req and not (a_req in ("IfStmt", "GuardStmt") and ra in ("IfStmt", "GuardStmt")):
                    continue
                ok, bmap = rule_matches_witness(rule, expanded[idx], require_closed=False)
                if ok:
                    arg_cost = sum(v.size() for k, v in bmap.items() if not k.endswith("*"))
                    star_cost = sum(v.size() - 1 for k, v in bmap.items() if k.endswith("*") and v.size() > 1)
                    call_cost = 1 + arg_cost + star_cost
                    if call_cost < expanded[idx].node_count:
                        matched.append(idx)
                        savings_sum += expanded[idx].node_count - call_cost

            if len(matched) < 2:
                continue
            delta_dl = float(savings_sum - max(1, rule.pattern_size() // 2))
            if delta_dl > best_gain:
                best_gain = delta_dl
                best_matches = matched
                best_rule = SemanticEditRule(
                    rule_id=rule.rule_id,
                    edit_kind=rule.edit_kind,
                    before_pattern=rule.before_pattern,
                    after_template=rule.after_template,
                    hole_types=rule.hole_types,
                    shared_holes=rule.shared_holes,
                    specificity=rule.specificity,
                    concrete_anchors=rule.concrete_anchors,
                    support_witnesses=tuple(expanded[m].witness_id for m in matched),
                    mdl_gain=delta_dl,
                )

        if best_rule is None or best_gain <= 0.0:
            break
        library.append(best_rule)
        total_saved += int(best_gain)
        total_apps += len(best_matches)
        for m in best_matches:
            covered_set.add(m)
        uncovered_idx = [idx for idx in uncovered_idx if idx not in covered_set]

    k_hat = (total_apps / len(library)) if library else 0.0
    return {
        "schema": SCHEMA,
        "witnesses_total": len(expanded),
        "raw_ast_nodes": raw_nodes,
        "mdl_nodes_saved": total_saved,
        "library_size": len(library),
        "covered_witnesses": len(covered_set),
        "coverage_rate": round(len(covered_set) / max(1, len(expanded)), 4),
        "total_applications": total_apps,
        "empirical_k_hat": round(k_hat, 4),
        "library": [r.to_dict() for r in library],
        "_rules": library,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


def instantiate_open_holes_from_scope(
    rule: SemanticEditRule,
    target_source: str,
    *,
    max_bindings_per_rule: int = 24,
) -> list[dict[str, IRNode]]:
    """Generate type-compatible scope/OE-SyGuS bindings for any unbound RHS holes in `rule`."""
    unbound_after = sorted(
        {h for n in rule.after_template for h in n.hole_names() if not h.endswith("*")}
        - {h for n in rule.before_pattern for h in n.hole_names() if not h.endswith("*")}
    )
    if not unbound_after:
        return [{}]
    if len(unbound_after) > 2:
        return []

    var_names: list[str] = []
    const_vals: list[str] = ["None", "0", "1", "''", "False", "True", "-1"]
    try:
        t_bug = ast.parse(target_source)
        seen_v: set[str] = set()
        for n in ast.walk(t_bug):
            if isinstance(n, ast.FunctionDef):
                for a in n.args.args:
                    if a.arg != "self" and a.arg not in seen_v:
                        seen_v.add(a.arg)
                        var_names.append(a.arg)
            elif isinstance(n, ast.Name) and n.id not in seen_v and not n.id.startswith("__"):
                seen_v.add(n.id)
                var_names.append(n.id)
            elif isinstance(n, ast.Constant) and isinstance(n.value, (int, str, bool)):
                rep = repr(n.value)
                if len(rep) <= 16 and rep not in const_vals:
                    const_vals.append(rep)
    except SyntaxError:
        pass
    var_names = var_names[:8] or ["x"]

    def _cands_for_hole(uh: str) -> list[IRNode]:
        ht = rule.hole_types.get(uh, "EXPR")
        if ht == "CONST":
            return [IRNode("Lit", v) for v in const_vals[:8]]
        if ht == "VAR":
            return [IRNode("Var", vn) for vn in var_names[:6]]
        if ht == "BOOL":
            out: list[IRNode] = []
            for vn in var_names[:4]:
                v = IRNode("Var", vn)
                out.append(IRNode("Compare", "Is", (v, IRNode("Lit", "None"))))
                out.append(IRNode("UnaryOp", "Not", (v,)))
                out.append(IRNode("Compare", "Eq", (v, IRNode("Lit", "0"))))
                out.append(IRNode("Compare", "LtE", (v, IRNode("Lit", "0"))))
            return out
        # EXPR / STMT fallback
        out = [IRNode("Lit", v) for v in const_vals[:4]] + [IRNode("Var", vn) for vn in var_names[:4]]
        if ht == "STMT":
            out = [
                IRNode("Return", "", (IRNode("Lit", "None"),)),
                IRNode("Return", "", (IRNode("Lit", "0"),)),
                IRNode("Return", "", (IRNode("Lit", "''"),)),
                IRNode("Return", "", (IRNode("Lit", "False"),)),
                IRNode("Continue", "", ()),
            ]
        return out

    if len(unbound_after) == 1:
        uh = unbound_after[0]
        return [{uh: node} for node in _cands_for_hole(uh)[:max_bindings_per_rule]]

    u0, u1 = unbound_after[0], unbound_after[1]
    c0, c1 = _cands_for_hole(u0)[:5], _cands_for_hole(u1)[:5]
    combos: list[dict[str, IRNode]] = []
    for n0 in c0:
        for n1 in c1:
            combos.append({u0: n0, u1: n1})
            if len(combos) >= max_bindings_per_rule:
                return combos
    return combos


def run_e_stitch_compression(
    witnesses: Sequence[SemanticEditWitness],
    *,
    max_library_size: int = 24,
    max_pairs_per_round: int = 600,
    require_closed: bool = True,
) -> dict[str, Any]:
    """Greedy MDL E-Stitch library induction over lifted SemanticEditWitnesses.

    Every abstraction added to the library MUST:
      (a) compress >= 2 distinct witnesses via variable-arity Plotkin LGG,
      (b) when `require_closed=True` (default), pass `is_closed_executable_rule(rule)`
          so degenerate unbound-RHS wildcard rules (`$S0* -> $S4*`, unbound `$E`/`$B`)
          can NEVER inflate coverage or `empirical_k_hat`, and
      (c) yield strictly positive MDL AST-node savings `delta_dl > 0`:
            delta_dl = sum_{w in matches}(w.node_count - call_cost(w)) - rule.pattern_size().

    Returns honest empirical compression & reuse metrics (`empirical_k_hat`, `compression_ratio`,
    `mdl_nodes_saved`, `coverage_rate`, `rejected_open_wildcard_rules`) with zero synthetic inflation.
    """
    t0 = time.perf_counter()
    valid = [w for w in witnesses if w.node_count >= 2]
    raw_nodes = sum(w.node_count for w in valid)
    if len(valid) < 2 or raw_nodes == 0:
        return {
            "schema": SCHEMA,
            "witnesses_total": len(valid),
            "raw_ast_nodes": raw_nodes,
            "compressed_ast_nodes": raw_nodes,
            "compression_ratio": 1.0,
            "mdl_nodes_saved": 0,
            "library_size": 0,
            "covered_witnesses": 0,
            "coverage_rate": 0.0,
            "total_applications": 0,
            "empirical_k_hat": 0.0,
            "rejected_open_wildcard_rules": 0,
            "require_closed": require_closed,
            "library": [],
            "_rules": [],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "model_calls": PRODUCER_MODEL_CALLS,
        }

    uncovered_idx = list(range(len(valid)))
    library: list[SemanticEditRule] = []
    covered_set: set[int] = set()
    total_apps = 0
    total_saved = 0
    rejected_open = 0

    for _round in range(max_library_size):
        if len(uncovered_idx) < 2:
            break
        # Group by edit_kind first for fast high-yield candidate pairs, plus cross-kind pairs
        by_kind: dict[str, list[int]] = defaultdict(list)
        for idx in uncovered_idx:
            by_kind[valid[idx].edit_kind].append(idx)

        pair_cands: list[tuple[int, int]] = []
        for idxs in by_kind.values():
            for a_i in range(len(idxs)):
                for b_i in range(a_i + 1, min(len(idxs), a_i + 12)):
                    pair_cands.append((idxs[a_i], idxs[b_i]))
                    if len(pair_cands) >= max_pairs_per_round:
                        break
                if len(pair_cands) >= max_pairs_per_round:
                    break
        if len(pair_cands) < max_pairs_per_round:
            for a_i in range(min(len(uncovered_idx), 25)):
                for b_i in range(a_i + 1, min(len(uncovered_idx), a_i + 12)):
                    pair_cands.append((uncovered_idx[a_i], uncovered_idx[b_i]))
                    if len(pair_cands) >= max_pairs_per_round:
                        break

        seen_rids: set[str] = set()
        best_rule: SemanticEditRule | None = None
        best_matches: list[int] = []
        best_gain = 0.0

        for i1, i2 in pair_cands:
            rule = anti_unify_semantic_witnesses(valid[i1], valid[i2], min_concrete_anchors=3)
            if rule is None or rule.rule_id in seen_rids:
                continue
            seen_rids.add(rule.rule_id)
            if require_closed and not is_closed_executable_rule(rule):
                rejected_open += 1
                continue
            if rule.specificity < 0.35:
                continue

            matched: list[int] = []
            savings_sum = 0
            for idx in uncovered_idx:
                ok, bmap = rule_matches_witness(rule, valid[idx], require_closed=require_closed)
                if ok:
                    # Call-site cost = 1 (abstraction call) + size of concrete hole arguments
                    arg_cost = sum(v.size() for k, v in bmap.items() if not k.endswith("*"))
                    # Variadic star-slice cost = size of matched extra stmts
                    star_cost = sum(v.size() - 1 for k, v in bmap.items() if k.endswith("*") and v.size() > 1)
                    call_cost = 1 + arg_cost + star_cost
                    if call_cost < valid[idx].node_count:
                        matched.append(idx)
                        savings_sum += valid[idx].node_count - call_cost

            if len(matched) < 2:
                continue
            delta_dl = float(savings_sum - rule.pattern_size())
            if delta_dl > best_gain:
                best_gain = delta_dl
                best_matches = matched
                best_rule = SemanticEditRule(
                    rule_id=rule.rule_id,
                    edit_kind=rule.edit_kind,
                    before_pattern=rule.before_pattern,
                    after_template=rule.after_template,
                    hole_types=rule.hole_types,
                    shared_holes=rule.shared_holes,
                    specificity=rule.specificity,
                    concrete_anchors=rule.concrete_anchors,
                    support_witnesses=tuple(valid[m].witness_id for m in matched),
                    mdl_gain=delta_dl,
                )

        if best_rule is None or best_gain <= 0.0:
            break
        library.append(best_rule)
        total_saved += int(best_gain)
        total_apps += len(best_matches)
        for m in best_matches:
            covered_set.add(m)
        uncovered_idx = [idx for idx in uncovered_idx if idx not in covered_set]

    compressed_nodes = max(1, raw_nodes - total_saved)
    k_hat = (total_apps / len(library)) if library else 0.0
    return {
        "schema": SCHEMA,
        "witnesses_total": len(valid),
        "raw_ast_nodes": raw_nodes,
        "compressed_ast_nodes": compressed_nodes,
        "compression_ratio": round(compressed_nodes / max(1, raw_nodes), 4),
        "mdl_nodes_saved": total_saved,
        "library_size": len(library),
        "covered_witnesses": len(covered_set),
        "coverage_rate": round(len(covered_set) / max(1, len(valid)), 4),
        "total_applications": total_apps,
        "empirical_k_hat": round(k_hat, 4),
        "rejected_open_wildcard_rules": rejected_open,
        "require_closed": require_closed,
        "library": [r.to_dict() for r in library],
        "_rules": library,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


# ---------------------------------------------------------------------------
# 6. Target-Repo Rosetta Stone (Strictly <= base_commit!) & Sibling-Method LGG
# ---------------------------------------------------------------------------


def _git_cmd(repo: pathlib.Path, *args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        capture_output=True,
        timeout=timeout,
    )


def _is_ancestor(repo: pathlib.Path, candidate_sha: str, base_commit: str) -> bool:
    cp = _git_cmd(repo, "merge-base", "--is-ancestor", candidate_sha, base_commit)
    return cp.returncode == 0


def induce_sibling_method_invariants(
    source_files: Mapping[str, str],
    *,
    min_sibling_support: int = 2,
) -> list[dict[str, Any]]:
    """Intra-Repo Sibling-Method Plotkin LGG directly at `base_commit` (0 git history needed!).

    Groups sibling methods within each class (and module-level sibling functions sharing
    leading parameter names) and anti-unifies their leading guard statements via Plotkin LGG.
    When >= `min_sibling_support` siblings share a generalized guard pattern and another
    sibling referencing the guarded parameter omits it, emits an explicit missing-guard
    invariant candidate.
    """
    invariants: list[dict[str, Any]] = []
    for fpath, src in sorted(source_files.items()):
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        groups: list[tuple[str, list[ast.FunctionDef | ast.AsyncFunctionDef]]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                methods = [
                    m for m in node.body
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("__")
                ]
                if len(methods) >= min_sibling_support + 1:
                    groups.append((f"{fpath}::{node.name}", methods))
        top_fns = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        if len(top_fns) >= min_sibling_support + 1:
            groups.append((f"{fpath}::<module>", top_fns))

        for group_name, fns in groups:
            # Extract leading guard IR from each sibling
            guard_by_fn: dict[str, list[IRNode]] = {}
            params_by_fn: dict[str, set[str]] = {}
            for fn in fns:
                pnames = {a.arg for a in fn.args.args if a.arg != "self"}
                params_by_fn[fn.name] = pnames
                guards: list[IRNode] = []
                for stmt in fn.body[:3]:
                    ir_s = ast_to_ir(stmt)
                    if ir_s.op == "GuardStmt":
                        guards.append(ir_s)
                    elif ir_s.op == "IfStmt" and not stmt.orelse and len(stmt.body) == 1:  # type: ignore[attr-defined]
                        guards.append(ir_s)
                if guards:
                    guard_by_fn[fn.name] = guards

            guarded_names = sorted(guard_by_fn)
            if len(guarded_names) < min_sibling_support:
                continue
            # Anti-unify leading guards across sibling pairs using Plotkin LGG
            cluster_patterns: dict[str, tuple[IRNode, set[str]]] = {}
            for i in range(len(guarded_names)):
                for j in range(i + 1, min(len(guarded_names), i + 8)):
                    f1, f2 = guarded_names[i], guarded_names[j]
                    for g1 in guard_by_fn[f1][:2]:
                        for g2 in guard_by_fn[f2][:2]:
                            lgg_g = plotkin_lgg_ir(g1, g2)
                            if lgg_g.concrete_nodes() >= 3 and not lgg_g.is_hole():
                                key = lgg_g.canonical_str()
                                if key not in cluster_patterns:
                                    cluster_patterns[key] = (lgg_g, {f1, f2})
                                else:
                                    cluster_patterns[key][1].add(f1)
                                    cluster_patterns[key][1].add(f2)

            for key, (pat_ir, supporters) in sorted(
                cluster_patterns.items(), key=lambda kv: (-len(kv[1][1]), kv[0])
            )[:3]:
                if len(supporters) < min_sibling_support:
                    continue
                # Find sibling methods with overlapping parameter names that omit this guard
                common_params = set.intersection(*(params_by_fn[s] for s in supporters)) if supporters else set()
                missing = [
                    fn.name for fn in fns
                    if fn.name not in supporters and (not common_params or bool(params_by_fn[fn.name] & common_params))
                ]
                invariants.append(
                    {
                        "group": group_name,
                        "guard_pattern": key[:140],
                        "support_count": len(supporters),
                        "supporters": sorted(supporters)[:8],
                        "missing_siblings": missing[:8],
                        "common_params": sorted(common_params),
                        "_pattern_ir": pat_ir,
                    }
                )
    return invariants


def mine_target_repo_rosetta_stone(
    repo_path: str | pathlib.Path,
    base_commit: str = "HEAD",
    *,
    max_commits: int = 80,
    max_witnesses: int = 120,
    include_sibling_invariants: bool = True,
) -> dict[str, Any]:
    """Mine paired bug-fix edit witnesses strictly `<= base_commit` + sibling invariants at `base_commit`.

    Enforces fail-closed temporal causality: every single mined commit SHA is verified via
    `git merge-base --is-ancestor <sha> <base_commit>` (`future_commits_leaked == 0`).
    """
    t0 = time.perf_counter()
    repo = pathlib.Path(repo_path).resolve()
    resolved_base = _git_cmd(repo, "rev-parse", base_commit).stdout.strip()
    if not resolved_base:
        return {"schema": SCHEMA, "error": f"INVALID_BASE_COMMIT:{base_commit}", "model_calls": PRODUCER_MODEL_CALLS}

    log_cp = _git_cmd(
        repo,
        "log",
        resolved_base,
        "--no-merges",
        f"-n{max_commits * 2}",
        "--format=%H\t%s",
    )
    witnesses: list[SemanticEditWitness] = []
    commits_scanned = 0
    commits_with_witnesses = 0
    ancestry_verified_count = 0
    future_leaked = 0

    for line in log_cp.stdout.splitlines():
        if not line.strip() or "\t" not in line:
            continue
        sha, subj = line.split("\t", 1)
        if commits_scanned >= max_commits or len(witnesses) >= max_witnesses:
            break
        # Fail-closed strict ancestry verification (<= base_commit)
        if not _is_ancestor(repo, sha, resolved_base):
            future_leaked += 1
            continue
        ancestry_verified_count += 1
        commits_scanned += 1

        # Prefer bug-fix / edge-case commits, but also accept small non-test .py patches
        diff_files = [
            f for f in _git_cmd(repo, "diff", "--name-only", f"{sha}^", sha).stdout.splitlines()
            if f.endswith(".py") and not f.startswith(("tests/", "test/", "docs/", "examples/"))
        ]
        if not diff_files or len(diff_files) > 5:
            continue
        found_here = False
        for rel in diff_files[:2]:
            b_cp = _git_cmd(repo, "show", f"{sha}^:{rel}")
            a_cp = _git_cmd(repo, "show", f"{sha}:{rel}")
            if b_cp.returncode != 0 or a_cp.returncode != 0:
                continue
            ws = extract_semantic_edit_witnesses(
                b_cp.stdout,
                a_cp.stdout,
                source_repo=repo.name,
                source_commit=sha[:12],
                source_file=rel,
                max_hunks=6,
            )
            if ws:
                found_here = True
                witnesses.extend(ws)
                if len(witnesses) >= max_witnesses:
                    break
        if found_here:
            commits_with_witnesses += 1

    estitch = run_e_stitch_compression(witnesses)

    sibling_invs: list[dict[str, Any]] = []
    if include_sibling_invariants:
        ls_cp = _git_cmd(repo, "ls-tree", "-r", "--name-only", resolved_base)
        py_files = [
            f for f in ls_cp.stdout.splitlines()
            if f.endswith(".py") and not f.startswith(("tests/", "test/", "docs/", "examples/"))
        ][:16]
        src_map: dict[str, str] = {}
        for rel in py_files:
            sc = _git_cmd(repo, "show", f"{resolved_base}:{rel}")
            if sc.returncode == 0 and sc.stdout:
                src_map[rel] = sc.stdout
        sibling_invs = induce_sibling_method_invariants(src_map)

    return {
        "schema": SCHEMA,
        "repo": repo.name,
        "base_commit": resolved_base[:12],
        "ancestry_verified": future_leaked == 0,
        "ancestry_verified_commits": ancestry_verified_count,
        "future_commits_leaked": future_leaked,
        "commits_scanned": commits_scanned,
        "commits_with_witnesses": commits_with_witnesses,
        "witnesses_mined": len(witnesses),
        "e_stitch": {k: v for k, v in estitch.items() if k != "_rules"},
        "sibling_invariants_count": len(sibling_invs),
        "sibling_invariants": [
            {k: v for k, v in inv.items() if k != "_pattern_ir"} for inv in sibling_invs[:20]
        ],
        "_witnesses": witnesses,
        "_rules": estitch.get("_rules") or [],
        "_sibling_invariants": sibling_invs,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


def measure_empirical_k_hat_temporal_split(
    repo_path: str | pathlib.Path,
    *,
    train_commits: int = 80,
    held_out_commits: int = 40,
    head_ref: str = "HEAD",
) -> dict[str, Any]:
    """Strict non-circular empirical measurement of `E-Stitch` compression & held-out transfer on a real git repo.

    Splits git history strictly chronologically:
      - `held_out_commits` most recent commits (strictly AFTER `split_commit`) are HELD OUT.
      - Rosetta Stone + E-Stitch trains ONLY on commits strictly `<= split_commit` (`ancestry_verified=True`).
      - Evaluates how many UNSEEN future edit witnesses match the learned E-Stitch library!
    """
    t0 = time.perf_counter()
    repo = pathlib.Path(repo_path).resolve()
    log_cp = _git_cmd(repo, "log", head_ref, "--no-merges", f"-n{held_out_commits + 2}", "--format=%H")
    shas = [s.strip() for s in log_cp.stdout.splitlines() if s.strip()]
    if len(shas) < held_out_commits + 1:
        return {"schema": SCHEMA, "error": "INSUFFICIENT_COMMIT_HISTORY", "model_calls": PRODUCER_MODEL_CALLS}

    held_out_shas = shas[:held_out_commits]
    split_commit = shas[held_out_commits]

    train_res = mine_target_repo_rosetta_stone(
        repo,
        base_commit=split_commit,
        max_commits=train_commits,
        max_witnesses=140,
        include_sibling_invariants=True,
    )
    rules: list[SemanticEditRule] = list(train_res.get("_rules") or [])

    # Extract held-out witnesses strictly AFTER split_commit
    held_out_witnesses: list[SemanticEditWitness] = []
    for sha in held_out_shas:
        if _is_ancestor(repo, sha, split_commit):
            continue  # guarantee strictly future relative to split_commit
        diff_files = [
            f for f in _git_cmd(repo, "diff", "--name-only", f"{sha}^", sha).stdout.splitlines()
            if f.endswith(".py") and not f.startswith(("tests/", "test/", "docs/", "examples/"))
        ]
        for rel in diff_files[:2]:
            b_cp = _git_cmd(repo, "show", f"{sha}^:{rel}")
            a_cp = _git_cmd(repo, "show", f"{sha}:{rel}")
            if b_cp.returncode == 0 and a_cp.returncode == 0:
                held_out_witnesses.extend(
                    extract_semantic_edit_witnesses(
                        b_cp.stdout,
                        a_cp.stdout,
                        source_repo=repo.name,
                        source_commit=sha[:12],
                        source_file=rel,
                        max_hunks=4,
                    )
                )

    matched_held_out = 0
    matched_rules: Counter[str] = Counter()
    for hw in held_out_witnesses:
        for r in rules:
            ok, _ = rule_matches_witness(r, hw)
            if ok:
                matched_held_out += 1
                matched_rules[r.rule_id] += 1
                break

    train_es = train_res.get("e_stitch") or {}
    return {
        "schema": SCHEMA,
        "repo": repo.name,
        "split_commit": split_commit[:12],
        "ancestry_verified": train_res.get("ancestry_verified", False),
        "future_commits_leaked": train_res.get("future_commits_leaked", 0),
        "train_witnesses": train_es.get("witnesses_total", 0),
        "train_library_size": train_es.get("library_size", 0),
        "train_compression_ratio": train_es.get("compression_ratio", 1.0),
        "train_mdl_nodes_saved": train_es.get("mdl_nodes_saved", 0),
        "train_coverage_rate": train_es.get("coverage_rate", 0.0),
        "train_empirical_k_hat": train_es.get("empirical_k_hat", 0.0),
        "sibling_invariants_count": train_res.get("sibling_invariants_count", 0),
        "held_out_witnesses": len(held_out_witnesses),
        "held_out_matched": matched_held_out,
        "held_out_match_rate": round(matched_held_out / max(1, len(held_out_witnesses)), 4),
        "held_out_active_rules": len(matched_rules),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


# ---------------------------------------------------------------------------
# 7. Reverse Differential Witness (Isolated Before-Fail / After-Pass Oracle)
# ---------------------------------------------------------------------------


def _run_python_witness(source_code: str, test_code: str, timeout_s: float = 3.0) -> tuple[bool, str]:
    """Execute `source_code + '\\n' + test_code` in a clean isolated subprocess."""
    script = source_code + "\n\n# --- WITNESS TEST ---\n" + test_code + "\n"
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(script)
        tpath = pathlib.Path(tf.name)
    try:
        cp = subprocess.run(
            [sys.executable, "-I", str(tpath)],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        ok = cp.returncode == 0
        diag = (cp.stderr or cp.stdout or "").strip()
        return ok, diag[-600:]
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    finally:
        try:
            tpath.unlink(missing_ok=True)
        except Exception:
            pass


def verify_reverse_differential_witness(
    before_source: str,
    after_source: str,
    test_code: str,
    *,
    timeout_s: float = 3.0,
) -> dict[str, Any]:
    """Prove a genuine Reverse Differential Witness: `before_source` FAILS and `after_source` PASSES."""
    t0 = time.perf_counter()
    before_ok, before_diag = _run_python_witness(before_source, test_code, timeout_s=timeout_s)
    if before_ok:
        return {
            "schema": SCHEMA,
            "verified": False,
            "reason": "BEFORE_ALREADY_PASSED_NO_FAILURE_WITNESS",
            "before_passed": True,
            "after_passed": None,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "model_calls": PRODUCER_MODEL_CALLS,
        }
    after_ok, after_diag = _run_python_witness(after_source, test_code, timeout_s=timeout_s)
    diff_lines = list(
        difflib.unified_diff(
            before_source.splitlines(),
            after_source.splitlines(),
            fromfile="before.py",
            tofile="after.py",
            lineterm="",
        )
    )
    err_lines = [ln for ln in before_diag.splitlines() if ln.strip()]
    return {
        "schema": SCHEMA,
        "verified": (not before_ok) and after_ok,
        "before_passed": before_ok,
        "after_passed": after_ok,
        "before_failure_signature": err_lines[-1][:180] if err_lines else "NONZERO_EXIT",
        "after_diagnostic": "" if after_ok else after_diag[-200:],
        "diff_line_count": sum(1 for ln in diff_lines if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


def synthesize_and_verify_patch(
    buggy_source: str,
    test_code: str,
    rules: Sequence[SemanticEditRule],
    *,
    target_function: str | None = None,
    timeout_s: float = 3.0,
) -> dict[str, Any]:
    """Transfer learned E-Stitch / Plotkin-LGG rules to a buggy function and verify via Reverse Differential Witness."""
    t0 = time.perf_counter()
    before_ok, before_diag = _run_python_witness(buggy_source, test_code, timeout_s=timeout_s)
    if before_ok:
        return {
            "schema": SCHEMA,
            "fixed": False,
            "reason": "NO_FAILURE_WITNESS",
            "candidates_tested": 0,
            "model_calls": PRODUCER_MODEL_CALLS,
        }

    tested = 0
    for rule in rules:
        bind_sets = instantiate_open_holes_from_scope(rule, buggy_source)
        if not bind_sets:
            bind_sets = [{}]

        for eb in bind_sets:
            cands = apply_semantic_edit_rule_to_source(
                rule, buggy_source, target_function=target_function, extra_bindings=eb
            )
            for cand in cands:
                tested += 1
                wit = verify_reverse_differential_witness(
                    buggy_source, cand["patched_source"], test_code, timeout_s=timeout_s
                )
                if wit["verified"]:
                    return {
                        "schema": SCHEMA,
                        "fixed": True,
                        "rule_id": rule.rule_id,
                        "function": cand["function"],
                        "patched_source": cand["patched_source"],
                        "bindings": cand["bindings"],
                        "witness": wit,
                        "candidates_tested": tested,
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                        "model_calls": PRODUCER_MODEL_CALLS,
                    }
    return {
        "schema": SCHEMA,
        "fixed": False,
        "reason": "NO_VERIFIED_RULE_TRANSFER",
        "before_failure_signature": (before_diag.splitlines()[-1][:180] if before_diag else ""),
        "candidates_tested": tested,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


__all__ = [
    "SCHEMA",
    "IRNode",
    "SemanticEditWitness",
    "SemanticEditRule",
    "ast_to_ir",
    "ir_to_ast",
    "extract_semantic_edit_witnesses",
    "plotkin_lgg_ir",
    "plotkin_lgg_sequence",
    "anti_unify_semantic_witnesses",
    "unify_ir_pattern",
    "unify_ir_sequence",
    "instantiate_ir_template",
    "rule_matches_witness",
    "apply_semantic_edit_rule_to_source",
    "run_e_stitch_compression",
    "induce_open_hole_operators",
    "instantiate_open_holes_from_scope",
    "induce_sibling_method_invariants",
    "mine_target_repo_rosetta_stone",
    "measure_empirical_k_hat_temporal_split",
    "verify_reverse_differential_witness",
    "synthesize_and_verify_patch",
]
