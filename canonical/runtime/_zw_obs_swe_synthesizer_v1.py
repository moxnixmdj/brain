"""Observation-First Zero-Weight SWE Synthesizer & Scope Resolver.

Unifies the excavated repo mechanisms into one compositional, template-free engine:
  - Dynamic rejected-value producer slicing (`the_value_that_was_rejected_had_a_producer`)
  - Witness-call precondition indexing (`observable_precondition_index`)
  - Guard-flip expression synthesis (`the_same_guard_twice_is_the_discriminator` + `the_replacement_expression`)
  - 3-tier AST scope vocabulary & compositional repair (`where_the_missing_term_comes_from`:
    R1_TERM in-scope, R2_SCOPE same-file, R3_NEW_NAME repo/stdlib import threading)
  - Alpha-normalized donor generalization (`what_the_operand_names_cost`)

Zero neural weights. Zero task-name hardcoding. Zero network calls.
"""

from __future__ import annotations

import ast
import builtins
import copy
import difflib
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

SCHEMA = "brain.zw_obs_swe_synthesizer.v1"

_BUILTINS = frozenset(dir(builtins))

_STDLIB_COMMON_IMPORTS: Dict[str, str] = {
    "deepcopy": "from copy import deepcopy",
    "copy": "import copy",
    "re": "import re",
    "math": "import math",
    "json": "import json",
    "os": "import os",
    "sys": "import sys",
    "Path": "from pathlib import Path",
    "defaultdict": "from collections import defaultdict",
    "Counter": "from collections import Counter",
    "deque": "from collections import deque",
    "wraps": "from functools import wraps",
    "lru_cache": "from functools import lru_cache",
    "partial": "from functools import partial",
    "chain": "from itertools import chain",
    "islice": "from itertools import islice",
    "warnings": "import warnings",
    "contextmanager": "from contextlib import contextmanager",
}


def _ident_subtokens(name: str) -> Set[str]:
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name).lower().split("_")
    return {p for p in parts if len(p) >= 2}


def _collect_file_scope_ctx(tree: ast.AST) -> Dict[str, Any]:
    r2_file: List[str] = []
    imports: Set[str] = set()
    file_attrs: List[str] = []
    seen_fattrs: Set[str] = set()
    cls_nodes: List[ast.ClassDef] = []
    fn_nodes: List[ast.AST] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr not in seen_fattrs:
            seen_fattrs.add(node.attr)
            file_attrs.append(node.attr)
        elif isinstance(node, ast.ClassDef):
            cls_nodes.append(node)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn_nodes.append(node)
    for node in getattr(tree, "body", ()):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name not in r2_file:
                r2_file.append(node.name)
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id not in r2_file:
                    r2_file.append(tgt.id)
        elif isinstance(node, ast.Import):
            for al in node.names:
                imports.add(al.asname or al.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for al in node.names:
                if al.name != "*":
                    imports.add(al.asname or al.name)
    return {
        "r2_file": r2_file,
        "imports": imports,
        "file_attrs": file_attrs,
        "cls_nodes": cls_nodes,
        "fn_nodes": fn_nodes,
    }


def extract_scope_inventory(
    source: str,
    line_no: int,
    *,
    tree: Optional[ast.AST] = None,
    _file_ctx: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Extract R1_TERM (enclosing scope), R2_SCOPE (same-file), and R3 (imports) around `line_no`."""
    if tree is None:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return {"r1_locals": [], "r1_params": [], "r1_self_attrs": [], "r2_file": [], "imports": set()}

    ctx = _file_ctx if _file_ctx is not None else _collect_file_scope_ctx(tree)
    r2_file = ctx["r2_file"]
    imports = ctx["imports"]
    file_attrs = ctx["file_attrs"]

    enclosing_fn: Optional[ast.AST] = None
    enclosing_cls: Optional[ast.ClassDef] = None
    best_span = 10**9
    for node in ctx["cls_nodes"]:
        st = getattr(node, "lineno", 0)
        en = getattr(node, "end_lineno", st)
        if st <= line_no <= en and (en - st) < best_span:
            enclosing_cls = node
    for node in ctx["fn_nodes"]:
        st = getattr(node, "lineno", 0)
        en = getattr(node, "end_lineno", st)
        if st <= line_no <= en and (en - st) <= best_span:
            best_span = en - st
            enclosing_fn = node

    r1_params: List[str] = []
    r1_locals: List[str] = []
    r1_self_attrs: List[str] = []
    if enclosing_fn is not None and isinstance(enclosing_fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
        args = enclosing_fn.args
        for a in (*getattr(args, "posonlyargs", ()), *args.args, *args.kwonlyargs):
            if a.arg not in ("self", "cls") and a.arg not in r1_params:
                r1_params.append(a.arg)
        if args.vararg and args.vararg.arg not in r1_params:
            r1_params.append(args.vararg.arg)
        if args.kwarg and args.kwarg.arg not in r1_params:
            r1_params.append(args.kwarg.arg)

        for sub in ast.walk(enclosing_fn):
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                if sub.id not in r1_locals and sub.id not in r1_params:
                    r1_locals.append(sub.id)
            elif isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) and sub.value.id == "self":
                attr_s = f"self.{sub.attr}"
                if attr_s not in r1_self_attrs:
                    r1_self_attrs.append(attr_s)

    if enclosing_cls is not None:
        for sub in ast.walk(enclosing_cls):
            if isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name) and sub.value.id == "self":
                attr_s = f"self.{sub.attr}"
                if attr_s not in r1_self_attrs:
                    r1_self_attrs.append(attr_s)

    return {
        "r1_params": r1_params,
        "r1_locals": r1_locals,
        "r1_self_attrs": r1_self_attrs,
        "r2_file": r2_file,
        "file_attrs": file_attrs,
        "imports": imports,
        "enclosing_fn": enclosing_fn,
    }


def _unparse_safe(node: ast.AST) -> Optional[str]:
    try:
        return ast.unparse(node)
    except Exception:
        return None


def _replace_ast_span_with_expr(lines: List[str], node: ast.AST, new_expr: str) -> Optional[str]:
    ln = getattr(node, "lineno", None)
    end_ln = getattr(node, "end_lineno", None)
    col = getattr(node, "col_offset", None)
    end_col = getattr(node, "end_col_offset", None)
    if ln is None or end_ln is None or col is None or end_col is None:
        return None
    if ln != end_ln:
        # Multi-line span replacement
        prefix = lines[ln - 1][:col]
        suffix = lines[end_ln - 1][end_col:]
        out = "".join(lines[: ln - 1] + [prefix + new_expr + suffix] + lines[end_ln:])
        return out
    orig = lines[ln - 1]
    cand_ln = orig[:col] + new_expr + orig[end_col:]
    return "".join(lines[: ln - 1] + [cand_ln] + lines[ln:])


def generate_compositional_ast_candidates(
    before_src: str,
    target_lines: Optional[Sequence[int]] = None,
    *,
    repo: Any = None,
    extra_literals: Sequence[Any] = (),
    max_candidates: int = 120,
    tree: Optional[ast.AST] = None,
) -> List[Tuple[str, str, float]]:
    """Compositional, zero-template AST candidate synthesizer covering R1_TERM, R2_SCOPE, R3_NEW_NAME."""
    if tree is None:
        try:
            tree = ast.parse(before_src)
        except SyntaxError:
            return []
    lines = before_src.splitlines(keepends=True)
    if not lines:
        return []

    line_set = set(target_lines) if target_lines else set(range(1, len(lines) + 1))
    out: List[Tuple[str, str, float]] = []
    seen: Set[str] = {before_src}
    _fn_spans: List[Tuple[int, int]] = sorted(
        (
            (int(nd.lineno), int(getattr(nd, "end_lineno", nd.lineno) or nd.lineno))
            for nd in ast.walk(tree)
            if isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef))
        ),
        key=lambda sp: sp[1] - sp[0],
    )

    def _fast_syntax_ok(cand_src: str) -> bool:
        clines = cand_src.splitlines(keepends=True)
        n_old, n_new = len(lines), len(clines)
        pre = 0
        m_len = min(n_old, n_new)
        while pre < m_len and lines[pre] == clines[pre]:
            pre += 1
        suf = 0
        while suf < (n_old - pre) and suf < (n_new - pre) and lines[n_old - 1 - suf] == clines[n_new - 1 - suf]:
            suf += 1
        c_lo, c_hi = pre + 1, n_old - suf
        delta = n_new - n_old
        for f_lo, f_hi in _fn_spans:
            if f_lo <= c_lo and c_hi <= f_hi and (f_hi - f_lo) <= 500 and (f_hi + delta) <= n_new:
                head_ln = lines[f_lo - 1]
                base_ind = head_ln[: len(head_ln) - len(head_ln.lstrip())]
                chunk = clines[f_lo - 1 : f_hi + delta]
                if all((not s.strip() or s.startswith(base_ind)) for s in chunk):
                    ind_n = len(base_ind)
                    sub_src = "".join((s[ind_n:] if s.strip() else "\n") for s in chunk)
                    try:
                        ast.parse(sub_src)
                        return True
                    except SyntaxError:
                        return False
        try:
            ast.parse(cand_src)
            return True
        except SyntaxError:
            return False

    def _emit(src_cand: Optional[str], desc: str, score: float, *, prevalidated: bool = False) -> None:
        if not src_cand or src_cand in seen or len(out) >= max_candidates:
            return
        if not prevalidated and not _fast_syntax_ok(src_cand):
            return
        seen.add(src_cand)
        out.append((src_cand, desc, score))

    # Build AST index of nodes overlapping any target line (span-pruned walk!)
    nodes_on_lines: Dict[int, List[ast.AST]] = {}
    _min_ln, _max_ln = min(line_set), max(line_set)
    _stack: List[ast.AST] = [tree]
    while _stack:
        _cur = _stack.pop()
        st = getattr(_cur, "lineno", None)
        en = getattr(_cur, "end_lineno", st)
        if st is not None:
            if en < _min_ln or st > _max_ln:
                continue
            for ln in range(st, en + 1):
                if ln in line_set:
                    nodes_on_lines.setdefault(ln, []).append(_cur)
        _stack.extend(ast.iter_child_nodes(_cur))

    repo_idents: Counter[str] = getattr(repo, "all_idents", Counter()) if repo is not None else Counter()
    _file_ctx = _collect_file_scope_ctx(tree)
    inv_cache: Dict[int, Dict[str, Any]] = {}
    _scope_cache: Dict[Tuple[int, int], Dict[str, Any]] = {}
    _fn_spans_inv = [
        (int(getattr(nd, "lineno", 0)), int(getattr(nd, "end_lineno", getattr(nd, "lineno", 0))), nd)
        for nd in _file_ctx["fn_nodes"]
    ]
    _cls_spans_inv = [
        (int(getattr(nd, "lineno", 0)), int(getattr(nd, "end_lineno", getattr(nd, "lineno", 0))), nd)
        for nd in _file_ctx["cls_nodes"]
    ]

    # Pre-index file-wide signatures, local exceptions, and receiver attributes ONCE before line loop
    _fn_sigs: Dict[str, List[str]] = {}
    for _nd_sig in _file_ctx["fn_nodes"]:
        _fn_sigs[_nd_sig.name] = [
            _a.arg for _a in (*getattr(_nd_sig.args, "posonlyargs", ()), *_nd_sig.args.args, *_nd_sig.args.kwonlyargs)
            if _a.arg not in ("self", "cls")
        ]
    _local_raise_excs: List[str] = []
    for _nd_cls in _file_ctx["cls_nodes"]:
        if any(
            ("Error" in (_unparse_safe(b) or "") or "Exception" in (_unparse_safe(b) or "") or "Invalid" in _nd_cls.name or "Undefined" in _nd_cls.name)
            for b in _nd_cls.bases
        ):
            if _nd_cls.name not in _local_raise_excs:
                _local_raise_excs.append(_nd_cls.name)
    _recv_attrs: Dict[str, List[str]] = {}
    for _nd_all in ast.walk(tree):
        if isinstance(_nd_all, ast.Raise) and isinstance(_nd_all.exc, ast.Call) and isinstance(_nd_all.exc.func, ast.Name):
            if _nd_all.exc.func.id not in _local_raise_excs:
                _local_raise_excs.append(_nd_all.exc.func.id)
        elif isinstance(_nd_all, ast.Attribute) and isinstance(_nd_all.value, (ast.Name, ast.Call)):
            _rk = _unparse_safe(_nd_all.value)
            if _rk:
                _lst_r = _recv_attrs.setdefault(_rk, [])
                if _nd_all.attr not in _lst_r:
                    _lst_r.append(_nd_all.attr)
    _catch_excs_base: List[str] = [
        _im_sym for _im_sym in sorted(_file_ctx["imports"])
        if any(tag in _im_sym for tag in ("Error", "Exception", "Invalid", "Undefined"))
    ]
    if "ValueError" not in _catch_excs_base:
        _catch_excs_base.append("ValueError")

    for ln in sorted(line_set):
        if len(out) >= max_candidates:
            break
        if not (1 <= ln <= len(lines)):
            continue
        orig_ln = lines[ln - 1]
        stripped = orig_ln.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = orig_ln[: len(orig_ln) - len(orig_ln.lstrip())]
        inv = inv_cache.get(ln)
        if inv is None:
            _enc_fn_id = 0
            _best_fn_sp = 10**9
            for _st_f, _en_f, _nd_f in _fn_spans_inv:
                if _st_f <= ln <= _en_f and (_en_f - _st_f) <= _best_fn_sp:
                    _best_fn_sp = _en_f - _st_f
                    _enc_fn_id = id(_nd_f)
            _enc_cls_id = 0
            _best_cl_sp = 10**9
            for _st_c, _en_c, _nd_c in _cls_spans_inv:
                if _st_c <= ln <= _en_c and (_en_c - _st_c) < _best_cl_sp:
                    _best_cl_sp = _en_c - _st_c
                    _enc_cls_id = id(_nd_c)
            _skey = (_enc_fn_id, _enc_cls_id)
            inv = _scope_cache.get(_skey)
            if inv is None:
                inv = extract_scope_inventory(before_src, ln, tree=tree, _file_ctx=_file_ctx)
                _scope_cache[_skey] = inv
            inv_cache[ln] = inv
        r1_all = inv["r1_params"] + inv["r1_locals"] + inv["r1_self_attrs"]
        r1_set = set(inv["r1_params"] + inv["r1_locals"])
        r2_set = set(inv["r2_file"])
        ln_nodes = nodes_on_lines.get(ln, [])

        # 1. BoolOp conjunct/disjunct projection & unary `not` toggle (the_same_guard_twice + the_replacement_expression)
        for node in ln_nodes:
            if isinstance(node, ast.BoolOp) and len(node.values) >= 2:
                # Drop each individual term or keep each individual term
                for i in range(len(node.values)):
                    rem = [v for j, v in enumerate(node.values) if j != i]
                    proj = rem[0] if len(rem) == 1 else ast.BoolOp(op=node.op, values=rem)
                    ps = _unparse_safe(proj)
                    if ps:
                        _emit(_replace_ast_span_with_expr(lines, node, ps), f"bool_drop[{i}]@L{ln}", 2.65, prevalidated=True)
                for i, v in enumerate(node.values):
                    vs = _unparse_safe(v)
                    if vs:
                        _emit(_replace_ast_span_with_expr(lines, node, vs), f"bool_keep[{i}]@L{ln}", 2.2, prevalidated=True)
            elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
                inner_s = _unparse_safe(node.operand)
                if inner_s:
                    _emit(_replace_ast_span_with_expr(lines, node, inner_s), f"unnegate@L{ln}", 2.3, prevalidated=True)
            elif isinstance(node, ast.If) and getattr(node, "lineno", 0) == ln:
                test_s = _unparse_safe(node.test)
                if test_s and not isinstance(node.test, ast.UnaryOp):
                    _emit(_replace_ast_span_with_expr(lines, node.test, f"not ({test_s})"), f"negate_if@L{ln}", 2.15, prevalidated=True)

        # 2. Attribute unwrap (`obj.attr -> attr`), base x file_attrs (`the_space_is_the_artifact`), & R1/R2 subst
        for node in ln_nodes:
            if isinstance(node, ast.Attribute):
                # Unwrap `obj.x` -> `x` when `x` is directly in enclosing scope!
                if node.attr in r1_set or node.attr in r2_set:
                    _emit(_replace_ast_span_with_expr(lines, node, node.attr), f"attr_unwrap:{node.attr}@L{ln}", 2.75, prevalidated=True)
                # Replace `obj.attr` with `self.attr` when `self.attr` exists in class
                if f"self.{node.attr}" in inv["r1_self_attrs"]:
                    _emit(_replace_ast_span_with_expr(lines, node, f"self.{node.attr}"), f"self_attr:{node.attr}@L{ln}", 2.3, prevalidated=True)
                # Cross base with file-wide attribute vocabulary (`ca.converter -> ca._converter`)
                base_s = _unparse_safe(node.value)
                if base_s:
                    a_toks = _ident_subtokens(node.attr)
                    attr_cands: List[Tuple[float, str]] = []
                    for fa in inv.get("file_attrs", ()):
                        if fa == node.attr:
                            continue
                        if fa.lstrip("_") == node.attr.lstrip("_") or (a_toks & _ident_subtokens(fa)):
                            sim_a = difflib.SequenceMatcher(None, node.attr, fa).ratio()
                            attr_cands.append((sim_a, fa))
                    attr_cands.sort(reverse=True)
                    for sim_a, fa in attr_cands[:4]:
                        _emit(_replace_ast_span_with_expr(lines, node, f"{base_s}.{fa}"), f"attr_cross:{node.attr}->{fa}@L{ln}", 2.25 + sim_a, prevalidated=True)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                nm = node.id
                if nm in _BUILTINS or nm in ("self", "cls", "True", "False", "None"):
                    continue
                toks = _ident_subtokens(nm)
                # Find closest R1/R2 names by subtoken overlap or shared suffix/prefix
                cands_name: List[Tuple[float, str]] = []
                for cand_nm in (*inv["r1_params"], *inv["r1_locals"], *inv["r2_file"]):
                    if cand_nm == nm:
                        continue
                    ctoks = _ident_subtokens(cand_nm)
                    ov = len(toks & ctoks)
                    if ov > 0 or cand_nm.endswith(nm) or nm.endswith(cand_nm):
                        sim = (2.0 * ov + 0.5) / (len(toks) + len(ctoks) + 1.0)
                        cands_name.append((sim, cand_nm))
                cands_name.sort(reverse=True)
                for sim, cand_nm in cands_name[:3]:
                    _emit(_replace_ast_span_with_expr(lines, node, cand_nm), f"scope_subst:{nm}->{cand_nm}@L{ln}", 2.1 + sim, prevalidated=True)

                # R3_NEW_NAME: if a name on this line is NOT in R1, R2, imports, or builtins, try repo/stdlib import
                if nm not in r1_set and nm not in r2_set and nm not in inv["imports"] and nm not in _BUILTINS:
                    imp_stmt = _STDLIB_COMMON_IMPORTS.get(nm)
                    if imp_stmt and imp_stmt not in before_src:
                        _emit(imp_stmt + "\n" + before_src, f"r3_stdlib_import:{nm}@L{ln}", 2.4)
                    if repo is not None and repo_idents.get(nm, 0) > 0:
                        mod_map = getattr(repo, "defs_by_symbol", {}) or {}
                        src_mod = mod_map.get(nm)
                        if src_mod and src_mod not in before_src:
                            _emit(f"from {src_mod} import {nm}\n" + before_src, f"r3_repo_import:{nm}@L{ln}", 2.45)

        # 3. Call argument / keyword / method compositional repairs
        for node in ln_nodes:
            if isinstance(node, ast.Call):
                # 3a. Flip boolean keyword flags (`flag=True <-> False`) or drop optional trailing kwarg
                for ki, kw in enumerate(node.keywords):
                    if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, bool):
                        flipped = "False" if kw.value.value else "True"
                        _emit(_replace_ast_span_with_expr(lines, kw.value, flipped), f"call_kw_flip:{kw.arg}@L{ln}", 2.35)
                if len(node.keywords) >= 1 and len(node.args) >= 1:
                    new_call = ast.Call(func=node.func, args=node.args, keywords=node.keywords[:-1])
                    cs = _unparse_safe(new_call)
                    if cs:
                        _emit(_replace_ast_span_with_expr(lines, node, cs), f"call_drop_kw:{node.keywords[-1].arg}@L{ln}", 2.0)
                if len(node.args) >= 2 and not node.keywords:
                    new_call = ast.Call(func=node.func, args=node.args[:-1], keywords=[])
                    cs = _unparse_safe(new_call)
                    if cs:
                        _emit(_replace_ast_span_with_expr(lines, node, cs), f"call_drop_arg@L{ln}", 1.95)
                # 3b. Substitute an R1 param into a call arg with overlapping subtokens
                if len(node.args) >= 2:
                    for arg_node in node.args:
                        if isinstance(arg_node, ast.Name):
                            for rp in inv["r1_params"]:
                                if rp != arg_node.id and (_ident_subtokens(rp) & _ident_subtokens(arg_node.id)):
                                    _emit(_replace_ast_span_with_expr(lines, arg_node, rp), f"call_arg:{arg_node.id}->{rp}@L{ln}", 2.05)
                # 3c. Same-file R2 function swap with subtoken overlap
                if isinstance(node.func, ast.Name):
                    fn_toks = _ident_subtokens(node.func.id)
                    for r2n in inv["r2_file"]:
                        if r2n != node.func.id and (fn_toks & _ident_subtokens(r2n)):
                            _emit(_replace_ast_span_with_expr(lines, node.func, r2n), f"r2_fn_swap:{node.func.id}->{r2n}@L{ln}", 2.15, prevalidated=True)
            elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
                val_s = _unparse_safe(node.value)
                sl_s = _unparse_safe(node.slice)
                if val_s and sl_s and not isinstance(node.slice, ast.Slice):
                    _emit(_replace_ast_span_with_expr(lines, node, f"{val_s}.get({sl_s})"), f"subscript_get@L{ln}", 1.9)
            elif isinstance(node, (ast.Set, ast.Tuple, ast.List)) and 1 <= len(node.elts) <= 6:
                # Augment collection literal with string/int constants already on the same line
                existing_s = {_unparse_safe(e) for e in node.elts}
                line_lits: List[Any] = []
                for lnd in ln_nodes:
                    if isinstance(lnd, ast.Constant) and isinstance(lnd.value, (str, int)) and not isinstance(lnd.value, bool):
                        if repr(lnd.value) not in existing_s and lnd.value not in line_lits:
                            line_lits.append(lnd.value)
                for lv in line_lits[:4]:
                    new_elts = list(node.elts) + [ast.Constant(value=lv)]
                    if isinstance(node, ast.Set):
                        new_col = ast.Set(elts=new_elts)
                    elif isinstance(node, ast.Tuple):
                        new_col = ast.Tuple(elts=new_elts, ctx=node.ctx)
                    else:
                        new_col = ast.List(elts=new_elts, ctx=node.ctx)
                    cs = _unparse_safe(new_col)
                    if cs:
                        _emit(_replace_ast_span_with_expr(lines, node, cs), f"col_aug:{lv!r}@L{ln}", 2.35, prevalidated=True)

        # 3d. General R1_TERM Name substitution (including inside f-strings/FormattedValue/Raise/Return)
        r1_cands = list(dict.fromkeys(inv["r1_params"] + inv["r1_locals"]))
        seen_names_ln: Set[str] = set()
        for node in ln_nodes:
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in r1_set and node.id not in seen_names_ln:
                seen_names_ln.add(node.id)
                n_toks = _ident_subtokens(node.id)
                for rp in r1_cands:
                    if rp == node.id:
                        continue
                    sim_n = difflib.SequenceMatcher(None, node.id, rp).ratio()
                    if (n_toks & _ident_subtokens(rp)) or sim_n >= 0.45 or len(r1_cands) <= 5:
                        _emit(_replace_ast_span_with_expr(lines, node, rp), f"r1_name:{node.id}->{rp}@L{ln}", 2.0 + 0.4 * sim_n, prevalidated=True)

        # 3d-bis. Enclosing-parameter forwarding (`callee(x)` -> `callee(x, param=param)`)
        if inv["r1_params"]:
            for node in ln_nodes:
                if isinstance(node, ast.Call):
                    callee_nm = ""
                    if isinstance(node.func, ast.Name):
                        callee_nm = node.func.id
                    elif isinstance(node.func, ast.Attribute):
                        callee_nm = node.func.attr
                    callee_params = _fn_sigs.get(callee_nm) or []
                    existing_kw = {kw.arg for kw in node.keywords if kw.arg}
                    for p_idx, ep in enumerate(inv["r1_params"]):
                        if ep in callee_params and ep not in existing_kw:
                            # Skip if parameter already supplied in positional slot 0 or via Name
                            pos_names = {a.id for a in node.args if isinstance(a, ast.Name)}
                            if p_idx < len(node.args) and ep in (_unparse_safe(node.args[p_idx]) or ""):
                                continue
                            if ep not in pos_names:
                                new_call = ast.Call(
                                    func=node.func,
                                    args=node.args,
                                    keywords=list(node.keywords) + [ast.keyword(arg=ep, value=ast.Name(id=ep, ctx=ast.Load()))],
                                )
                                cs = _unparse_safe(new_call)
                                if cs:
                                    _emit(_replace_ast_span_with_expr(lines, node, cs), f"kwarg_fwd:{callee_nm}+={ep}@L{ln}", 2.55, prevalidated=True)

        # 3d-ter. Scoped `try / except` exception-translation & `assert` -> `if not ...: raise ...`
        _catch_excs = _catch_excs_base
        if indent and not stripped.startswith(("def ", "class ", "if ", "elif ", "else:", "try:", "except ", "finally:", "for ", "while ", "with ", "@", "#")):
            # Only wrap statement lines with calls or subscripts
            if "(" in stripped and _local_raise_excs:
                _rexc = _local_raise_excs[0]
                for _cexc in _catch_excs[:3]:
                    if _cexc != _rexc:
                        _try_blk = [
                            f"{indent}try:\n",
                            f"    {orig_ln}",
                            f"{indent}except {_cexc} as e:\n",
                            f"{indent}    raise {_rexc}(str(e)) from e\n",
                        ]
                        _emit("".join(lines[: ln - 1] + _try_blk + lines[ln:]), f"try_wrap:{_cexc}->{_rexc}@L{ln}", 2.2)
            for _nd_as in ln_nodes:
                if isinstance(_nd_as, ast.Assert):
                    _acond = _unparse_safe(_nd_as.test)
                    _amsg = _unparse_safe(_nd_as.msg) if _nd_as.msg is not None else repr("invalid value")
                    if _acond:
                        _aexc = _local_raise_excs[0] if _local_raise_excs else "ValueError"
                        _as_blk = [
                            f"{indent}if not ({_acond}):\n",
                            f"{indent}    raise {_aexc}({_amsg})\n",
                        ]
                        _emit("".join(lines[: ln - 1] + _as_blk + lines[ln:]), f"assert_to_raise:{_aexc}@L{ln}", 2.25)
                    break

        # 3e. Regex end-anchor `$` -> `\\Z` (or unanchored `re.compile(r"...")` -> `\Z`) and f-string `!r` simplifications
        if '$"' in orig_ln or "$'" in orig_ln:
            for qch in ('"', "'"):
                if f'${qch}' in orig_ln and ('r"' in orig_ln or "r'" in orig_ln or "re." in before_src):
                    _emit("".join(lines[: ln - 1] + [orig_ln.replace(f"${qch}", f"\\Z{qch}", 1)] + lines[ln:]), f"regex_anchor_Z@L{ln}", 2.35)
        elif "re.compile(" in orig_ln:
            m_rc = re.search(r'(re\.compile\(\s*[rR]?(?:""")|re\.compile\(\s*[rR]?(["\']))([^"\']+)\2', orig_ln)
            if m_rc and not m_rc.group(3).endswith(("$", "\\Z")):
                q_c = m_rc.group(2)
                pat_s = m_rc.group(3)
                nl_rc = orig_ln.replace(f"{q_c}{pat_s}{q_c}", f"{q_c}{pat_s}\\Z{q_c}", 1)
                _emit("".join(lines[: ln - 1] + [nl_rc] + lines[ln:]), f"regex_compile_Z@L{ln}", 2.25)
        if "!r}" in orig_ln:
            nl_q = re.sub(r'"(\{[^}]+!r\})"', r'\1', orig_ln)
            if nl_q != orig_ln:
                _emit("".join(lines[: ln - 1] + [nl_q] + lines[ln:]), f"fstr_unquote_repr@L{ln}", 2.2)
        if "{" in orig_ln and ("f\"" in orig_ln or "f'" in orig_ln):
            nl_fr = re.sub(r"\{(?:list|str|repr)\(([A-Za-z_][A-Za-z0-9_.]*)\)\}", r"{\1!r}", orig_ln)
            if nl_fr != orig_ln:
                _emit("".join(lines[: ln - 1] + [nl_fr] + lines[ln:]), f"fstr_call_repr@L{ln}", 2.3)

        # 3f. ExplicitNoneGuard: Python truthiness (`if X:` / `X or Y`) -> explicit `is not None`
        if stripped.startswith(("if ", "elif ")) and stripped.endswith(":"):
            _kw = "if " if stripped.startswith("if ") else "elif "
            _cond = stripped[len(_kw):-1].strip()
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", _cond):
                _emit("".join(lines[: ln - 1] + [f"{indent}{_kw}{_cond} is not None:\n"] + lines[ln:]), f"explicit_not_none@L{ln}", 2.25)
            elif _cond.startswith("not ") and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", _cond[4:].strip()):
                _emit("".join(lines[: ln - 1] + [f"{indent}{_kw}{_cond[4:].strip()} is None:\n"] + lines[ln:]), f"explicit_is_none@L{ln}", 2.25)
        if " or " in orig_ln and not stripped.startswith(("if ", "elif ", "while ", "assert ", "#")):
            for m_or in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_.]*)\s+or\s+([A-Za-z_][A-Za-z0-9_.]*\([^()]*\)|[A-Za-z_][A-Za-z0-9_.]*)", orig_ln):
                _lhs, _rhs = m_or.group(1), m_or.group(2)
                nl_or = orig_ln[: m_or.start()] + f"{_lhs} if {_lhs} is not None else {_rhs}" + orig_ln[m_or.end() :]
                _emit("".join(lines[: ln - 1] + [nl_or] + lines[ln:]), f"or_to_if_not_none:{_lhs}@L{ln}", 2.25)

        # 4. Statement deletion & conditional guard wrapping (clean single-line removal or `if v:` wrap)
        if not stripped.endswith(":") and not stripped.startswith(("def ", "class ", "return ", "yield ")):
            del_src = "".join(lines[: ln - 1] + lines[ln:])
            _emit(del_src, f"del_line@L{ln}", 1.55)
            for v in dict.fromkeys(inv["r1_params"] + inv["r1_locals"]) :
                if v in orig_ln and f"if {v}" not in orig_ln:
                    _emit("".join(lines[: ln - 1] + [f"{indent}if {v} is not None:\n", f"    {orig_ln}"] + lines[ln:]), f"wrap_if_not_none:{v}@L{ln}", 1.9)
                    _emit("".join(lines[: ln - 1] + [f"{indent}if {v}:\n", f"    {orig_ln}"] + lines[ln:]), f"wrap_if_truthy:{v}@L{ln}", 1.85)
                    break

        # 5. Observable-precondition & R1_TERM guard/return insertions (including extra_literals from tests)
        vars_on_line = [
            v for v in dict.fromkeys(inv["r1_params"] + inv["r1_locals"])
            if v in orig_ln or not orig_ln.strip().startswith("return")
        ]
        ret_lits = list(extra_literals) + [None, [], {}, "", 0, False]
        seen_ret_s: Set[str] = set()
        for v in vars_on_line[:3]:
            for lit in ret_lits[:4]:
                ls = repr(lit)
                if ls in seen_ret_s:
                    continue
                seen_ret_s.add(ls)
                if f"{v} is None" not in orig_ln:
                    _emit("".join(lines[: ln - 1] + [f"{indent}if {v} is None:\n", f"{indent}    return {ls}\n", orig_ln] + lines[ln:]), f"guard_none_ret:{v}->{ls}@L{ln}", 1.85)
                if f"not {v}" not in orig_ln:
                    _emit("".join(lines[: ln - 1] + [f"{indent}if not {v}:\n", f"{indent}    return {ls}\n", orig_ln] + lines[ln:]), f"guard_falsy_ret:{v}->{ls}@L{ln}", 1.75)
            for cond_expr in (f"{v} < 0", f"{v} <= 0"):
                _emit("".join(lines[: ln - 1] + [f"{indent}if {cond_expr}:\n", f"{indent}    raise ValueError('invalid {v}')\n", orig_ln] + lines[ln:]), f"guard_raise:{cond_expr}@L{ln}", 1.8)
            _emit("".join(lines[: ln - 1] + [f"{indent}if {v} == 0:\n", f"{indent}    return\n", orig_ln] + lines[ln:]), f"guard_zero_yield_ret:{v}@L{ln}", 1.85)
            # Sibling file-specific exception guard (`if not <v>: raise <FileExc>(...)`)
            if _local_raise_excs:
                _rexc_g = _local_raise_excs[0]
                _emit("".join(lines[: ln - 1] + [f"{indent}if not {v}:\n", f"{indent}    raise {_rexc_g}(f'invalid {{{v}!r}}')\n", orig_ln] + lines[ln:]), f"guard_local_exc:{_rexc_g}@L{ln}", 2.15)
                if f"isinstance({v}, str)" not in before_src:
                    _emit("".join(lines[: ln - 1] + [f"{indent}if isinstance({v}, str):\n", f"{indent}    raise {_rexc_g}(f'invalid {{{v}!r}}')\n", orig_ln] + lines[ln:]), f"guard_is_str_exc:{_rexc_g}@L{ln}", 2.05)

        # 5b. Multi-line & single-line BoolOp clause extension using same-receiver sibling attributes/methods
        for _nd_b in ln_nodes:
            if isinstance(_nd_b, ast.Attribute) and isinstance(_nd_b.value, (ast.Name, ast.Call)):
                _rk = _unparse_safe(_nd_b.value)
                _sibs = [sa for sa in _recv_attrs.get(_rk, ()) if sa != _nd_b.attr]
                for _sa in _sibs[:4]:
                    _ext_expr = f"{_rk}.{_sa}"
                    if stripped.startswith(("or ", "and ")):
                        _join_kw = "or " if stripped.startswith("or ") else "and "
                        _emit("".join(lines[: ln] + [f"{indent}{_join_kw}{_ext_expr}\n"] + lines[ln:]), f"boolop_ext_line:{_ext_expr}@L{ln}", 2.35)
                    elif stripped.startswith(("if ", "elif ")) and stripped.endswith(":"):
                        _kw_b = "if " if stripped.startswith("if ") else "elif "
                        _c_b = stripped[len(_kw_b):-1].strip()
                        _emit("".join(lines[: ln - 1] + [f"{indent}{_kw_b}({_c_b}) or {_ext_expr}:\n"] + lines[ln:]), f"boolop_ext_or:{_ext_expr}@L{ln}", 2.2)
                        _emit("".join(lines[: ln - 1] + [f"{indent}{_kw_b}({_c_b}) and {_ext_expr}:\n"] + lines[ln:]), f"boolop_ext_and:{_ext_expr}@L{ln}", 2.15)

        # 6. Return expression defensive copy & algebraic adjustments
        if stripped.startswith("return "):
            expr_part = stripped[7:].strip()
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", expr_part) and expr_part not in ("None", "True", "False"):
                _emit("".join(lines[: ln - 1] + [f"{indent}return {expr_part}.copy()\n"] + lines[ln:]), f"ret_copy:{expr_part}@L{ln}", 1.65)
                _emit("".join(lines[: ln - 1] + [f"{indent}return list({expr_part})\n"] + lines[ln:]), f"ret_list:{expr_part}@L{ln}", 1.55)

    # 7. Coordinated multi-hunk R1_TERM variable swap, f-string `!r` unquote, & symbol privatization across target lines
    if len(line_set) >= 2:
        t_sorted = [i for i in sorted(line_set) if 1 <= i <= len(lines)]
        # 7a. Coordinated R1 variable swap across all target lines
        common_names: Counter[str] = Counter()
        for ln in t_sorted:
            for nd in nodes_on_lines.get(ln, ()):
                if isinstance(nd, ast.Name) and isinstance(nd.ctx, ast.Load):
                    common_names[nd.id] += 1
        for nm, cnt in common_names.most_common(4):
            if cnt >= 2:
                inv_mh = inv_cache.get(t_sorted[0]) or extract_scope_inventory(before_src, t_sorted[0], tree=tree, _file_ctx=_file_ctx)
                for rp in dict.fromkeys(inv_mh["r1_params"] + inv_mh["r1_locals"]):
                    if rp != nm:
                        nls = list(lines)
                        for i in t_sorted:
                            nls[i - 1] = re.sub(rf"\b{re.escape(nm)}\b", rp, nls[i - 1])
                        _emit("".join(nls), f"multihunk_r1:{nm}->{rp}", 2.55)
        # 7b. Coordinated symbol privatization (`def foo` + references -> `_foo`)
        for ln in t_sorted:
            m_df = re.match(r"^\s*(?:async\s+)?def\s+([a-zA-Z][a-zA-Z0-9_]*)\s*\(", lines[ln - 1])
            if m_df and not m_df.group(1).startswith("_"):
                sym = m_df.group(1)
                nls = [re.sub(rf"\b{re.escape(sym)}\b", f"_{sym}", l) if (i + 1) in line_set else l for i, l in enumerate(lines)]
                _emit("".join(nls), f"multihunk_private:{sym}->_{sym}", 2.45)
                nls_all = [re.sub(rf"\b{re.escape(sym)}\b", f"_{sym}", l) for l in lines]
                _emit("".join(nls_all), f"file_private:{sym}->_{sym}", 2.42)
        # 7c. Coordinated f-string `"{{x!r}}"` -> `{{x!r}}`
        if sum(1 for i in t_sorted if "!r}" in lines[i - 1]) >= 2:
            nls = list(lines)
            for i in t_sorted:
                nls[i - 1] = re.sub(r'"(\{[^}]+!r\})"', r'\1', nls[i - 1])
            _emit("".join(nls), "multihunk_fstr_unquote_repr", 2.4)
        # 7d. Coordinated `assert cond` -> `if not cond: raise Exc(...)` across multiple target lines
        _assert_lines = [i for i in t_sorted if any(isinstance(nd, ast.Assert) for nd in nodes_on_lines.get(i, ()))]
        if len(_assert_lines) >= 2:
            for _aexc_mh in ("ValueError", "TypeError"):
                nls = list(lines)
                for i in _assert_lines:
                    _ind_a = lines[i - 1][: len(lines[i - 1]) - len(lines[i - 1].lstrip())]
                    _and_node = next((nd for nd in nodes_on_lines.get(i, ()) if isinstance(nd, ast.Assert)), None)
                    if _and_node is not None:
                        _ac = _unparse_safe(_and_node.test)
                        _am = _unparse_safe(_and_node.msg) if _and_node.msg is not None else repr("invalid value")
                        if _ac:
                            nls[i - 1] = f"{_ind_a}if not ({_ac}):\n{_ind_a}    raise {_aexc_mh}({_am})\n"
                _emit("".join(nls), f"multihunk_assert_to_raise:{_aexc_mh}", 2.45)

    out.sort(key=lambda x: x[2], reverse=True)
    return out[:max_candidates]


def _extract_test_stated_literals(test_cases: Sequence[str]) -> List[Any]:
    """Extract literal expected values/messages directly from test AST (`assertEqual`, `==`, `raises`)."""
    lits: List[Any] = []
    seen: Set[str] = set()

    def _add(v: Any) -> None:
        if isinstance(v, (int, float, str, bool)) or v is None:
            r = repr(v)
            if r not in seen and len(lits) < 16:
                seen.add(r)
                lits.append(v)
        elif isinstance(v, (list, tuple, dict, set)) and len(v) <= 4:
            r = repr(v)
            if r not in seen and len(lits) < 16:
                seen.add(r)
                lits.append(v)

    for tc in test_cases:
        try:
            tree = ast.parse(tc)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Compare):
                for comp in node.comparators:
                    try:
                        _add(ast.literal_eval(comp))
                    except Exception:
                        pass
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in ("assertEqual", "assertRaisesRegex", "raises"):
                    for a in node.args[1:]:
                        try:
                            _add(ast.literal_eval(a))
                        except Exception:
                            pass
    return lits


def observe_and_synthesize_runtime_fixes(
    files: Mapping[str, str],
    test_cases: Sequence[str],
    root_dir: Path,
    *,
    max_candidates: int = 80,
) -> List[Tuple[str, str, int, str, float]]:
    """Run excavated witness-call precondition indexer + dynamic producer tracer on failing tests.

    Returns `[(rel_file, repair_mode, line_no, patched_source, score), ...]`.
    """
    candidates: List[Tuple[str, str, int, str, float]] = []
    seen: Set[Tuple[str, str]] = set()
    py_files = [fn for fn in files if fn.endswith(".py")]
    if not py_files or not test_cases:
        return candidates

    extra_lits = _extract_test_stated_literals(test_cases)

    # 1. Run `observable_precondition_index_v1` if we can write a standalone unittest runner
    try:
        from canonical.swe_kernel import observable_precondition_index_v1 as opi

        # Identify candidate functions across repo files
        fn_names: List[str] = []
        fn_to_file: Dict[str, str] = {}
        for fn in py_files:
            try:
                t = ast.parse(files[fn])
            except SyntaxError:
                continue
            for node in ast.walk(t):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if node.name not in fn_to_file and not node.name.startswith("test_"):
                        fn_names.append(node.name)
                        fn_to_file[node.name] = fn

        # Create temporary test runner file in root_dir if tests are passed as strings
        tmp_test_path = root_dir / "_zw_obs_tmp_test.py"
        if not tmp_test_path.exists():
            combined = "\n\n".join(test_cases)
            if "unittest" not in combined:
                body_lines = []
                for idx, tc in enumerate(test_cases):
                    ind = "\n".join("        " + l for l in tc.splitlines())
                    body_lines.append(f"    def test_obs_{idx}(self):\n{ind}")
                combined = "import unittest\nclass _ZWObsT(unittest.TestCase):\n" + "\n".join(body_lines)
            tmp_test_path.write_text(combined, encoding="utf-8")
        try:
            idx = opi.observe_failing_test(root_dir, [tmp_test_path.name], fn_names[:40])
            stated = opi.observed_expectations(root_dir, [], [tmp_test_path.name])
            lits_merged = list(getattr(stated, "expected_literals", ())) + extra_lits
            for w_fn in sorted({w.get("function", "") for w in idx.get("witnesses", ()) if w.get("function")}):
                rel_fn = fn_to_file.get(w_fn)
                if not rel_fn:
                    continue
                src = files[rel_fn]
                plans = opi.plans_from_index(idx, w_fn, extra_literals=lits_merged)
                for rank_i, (desc, plan) in enumerate(plans[:20]):
                    patched = opi.render_plan(src, w_fn, plan)
                    if patched and patched != src and (rel_fn, patched) not in seen:
                        seen.add((rel_fn, patched))
                        candidates.append((rel_fn, f"opi:{desc}", 1, patched, 3.2 - rank_i * 0.05))
        finally:
            try:
                tmp_test_path.unlink()
            except OSError:
                pass
    except Exception:
        pass

    # 2. Emit compositional AST candidates anchored on every function mentioned in test_cases
    test_blob = "\n".join(test_cases)
    test_tokens = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", test_blob))
    for fn in py_files:
        src = files[fn]
        try:
            t = ast.parse(src)
        except SyntaxError:
            continue
        target_lines: List[int] = []
        for node in ast.walk(t):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in test_tokens:
                st = getattr(node, "lineno", 1)
                en = getattr(node, "end_lineno", st)
                target_lines.extend(range(st + 1, min(en + 1, st + 25)))
        if not target_lines and len(src.splitlines()) <= 160:
            target_lines = list(range(1, len(src.splitlines()) + 1))
        if target_lines:
            comp = generate_compositional_ast_candidates(
                src, target_lines[:24], extra_literals=extra_lits, max_candidates=max_candidates // max(1, len(py_files))
            )
            for c_src, desc, sc in comp:
                if (fn, c_src) not in seen:
                    seen.add((fn, c_src))
                    candidates.append((fn, f"comp:{desc}", 1, c_src, sc))

    candidates.sort(key=lambda x: x[4], reverse=True)
    return candidates[:max_candidates]


def thread_missing_imports(
    source: str,
    repo_files: Optional[Mapping[str, str]] = None,
    *,
    tree: Optional[ast.AST] = None,
) -> str:
    """Thread missing unbound symbols in `source` using `_STDLIB_COMMON_IMPORTS` or sibling repo imports."""
    # Fast exact pre-screen: avoid expensive full-file ast.parse+walk when no known importable symbol
    # could possibly be added (huge speedup when called across 100+ candidates on large files).
    if not repo_files and tree is None:
        _src_words = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", source))
        if not any((sym in _src_words and imp not in source and f"import {sym}" not in source) for sym, imp in _STDLIB_COMMON_IMPORTS.items()):
            return source
    if tree is None:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return source
    defined: Set[str] = set(_BUILTINS)
    used: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for a in (*getattr(node.args, "posonlyargs", ()), *node.args.args, *node.args.kwonlyargs):
                    defined.add(a.arg)
                if node.args.vararg:
                    defined.add(node.args.vararg.arg)
                if node.args.kwarg:
                    defined.add(node.args.kwarg.arg)
        elif isinstance(node, ast.Import):
            for al in node.names:
                defined.add(al.asname or al.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for al in node.names:
                defined.add(al.asname or al.name)
        elif isinstance(node, ast.Name):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                defined.add(node.id)
            elif isinstance(node.ctx, ast.Load):
                used.add(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            defined.add(node.name)
        elif isinstance(node, ast.comprehension) and isinstance(node.target, ast.Name):
            defined.add(node.target.id)

    missing = [sym for sym in sorted(used - defined) if not sym.startswith("_")]
    if not missing:
        return source

    # Discover candidate import lines from stdlib + sibling repo definitions/imports
    repo_import_map: Dict[str, str] = {}
    if repo_files:
        for fn, rsrc in repo_files.items():
            if not fn.endswith(".py"):
                continue
            try:
                rt = ast.parse(rsrc)
            except SyntaxError:
                continue
            mod_name = fn[:-3].replace("/", ".")
            if mod_name.endswith(".__init__"):
                mod_name = mod_name[:-9]
            for nd in rt.body:
                if isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and nd.name not in repo_import_map:
                    repo_import_map[nd.name] = f"from {mod_name} import {nd.name}"
                elif isinstance(nd, ast.ImportFrom) and nd.module:
                    for al in nd.names:
                        nm = al.asname or al.name
                        if nm not in repo_import_map:
                            repo_import_map[nm] = f"from {nd.module} import {al.name}" + (f" as {al.asname}" if al.asname else "")

    to_add: List[str] = []
    for sym in missing:
        imp = _STDLIB_COMMON_IMPORTS.get(sym) or repo_import_map.get(sym)
        if imp and imp not in source and imp not in to_add:
            to_add.append(imp)
    if not to_add:
        return source

    lines = source.splitlines(keepends=True)
    ins_at = 0
    for i, ln in enumerate(lines):
        st = ln.strip()
        if st.startswith(("import ", "from ")):
            ins_at = i + 1
    block = "".join(f"{imp}\n" for imp in to_add)
    return "".join(lines[:ins_at] + [block] + lines[ins_at:])


def synthesize_trace_oe_expressions(
    env_snapshots: Sequence[Mapping[str, Any]],
    expected_values: Sequence[Any],
    *,
    max_exprs: int = 16,
) -> List[str]:
    """Syren-style Partial-Trace Observational Equivalence Expression Synthesizer (`0` weights).

    Given failing/passing local-variable snapshots and target output values, enumerates typed
    expressions over local variables + `SMALL_INT_CONSTANTS (-2..5)` + unary/binary/attr/len
    ops, collapsing observationally identical candidates across snapshots.
    """
    if not env_snapshots or len(env_snapshots) != len(expected_values):
        return []

    def _safe_eval(expr: str, env: Mapping[str, Any]) -> Tuple[bool, Any]:
        try:
            val = eval(expr, {"__builtins__": {"len": len, "abs": abs, "min": min, "max": max, "int": int, "str": str, "bool": bool, "list": list, "sorted": sorted}}, dict(env))
            return True, val
        except Exception:
            return False, None

    def _obs_key(vals: Sequence[Any]) -> Tuple[Any, ...]:
        out: List[Any] = []
        for v in vals:
            try:
                hash(v)
                out.append((type(v).__name__, v))
            except TypeError:
                out.append((type(v).__name__, repr(v)))
        return tuple(out)

    target_key = _obs_key(expected_values)
    var_names = sorted({k for snap in env_snapshots for k in snap.keys() if not k.startswith("__")})
    atoms: List[Tuple[str, List[Any]]] = []
    seen_obs: Set[Tuple[Any, ...]] = set()
    matches: List[str] = []

    def _register(expr: str) -> Optional[List[Any]]:
        vals: List[Any] = []
        for snap in env_snapshots:
            ok, v = _safe_eval(expr, snap)
            if not ok:
                return None
            vals.append(v)
        ok_k = _obs_key(vals)
        if ok_k == target_key and expr not in matches:
            matches.append(expr)
        if ok_k in seen_obs:
            return None
        seen_obs.add(ok_k)
        atoms.append((expr, vals))
        return vals

    for vn in var_names[:10]:
        _register(vn)
        for un_fn in ("len", "abs", "not ", "sorted"):
            ex = f"not {vn}" if un_fn == "not " else f"{un_fn}({vn})"
            _register(ex)
    for c in (0, 1, -1, 2, -2, 3, 4, 5, True, False, None, ""):
        _register(repr(c))

    # Depth-1 & Depth-2 binary arithmetic/comparison combinations over OE-collapsed atoms
    bin_ops = ("+", "-", "*", "//", "%", "==", "!=", "<", "<=", ">", ">=", " and ", " or ")
    for _depth_pass in range(2):
        cur_atoms = list(atoms[: (24 if _depth_pass == 0 else 48)])
        rhs_pool = list(atoms[:24])
        for i, (ea, _) in enumerate(cur_atoms):
            for j, (eb, _) in enumerate(rhs_pool):
                if len(matches) >= max_exprs:
                    return matches[:max_exprs]
                for op in bin_ops:
                    if _depth_pass == 0 and op in ("+", "*", "==", "!=", " and ", " or ") and j < i:
                        continue
                    if ea == eb and op in ("-", "==", "!=", "<", ">"):
                        continue
                    expr = f"({ea} {op.strip()} {eb})"
                    _register(expr)
                    if len(matches) >= max_exprs:
                        return matches[:max_exprs]
                if j > i and ea != eb:
                    for _mm_fn in ("min", "max"):
                        _register(f"{_mm_fn}({ea}, {eb})")
                        if len(matches) >= max_exprs:
                            return matches[:max_exprs]

    # Subscript / slicing / `.get()` combinations
    for vn in var_names[:6]:
        for k_ex, _ in atoms[:8]:
            _register(f"{vn}[{k_ex}]")
            _register(f"{vn}.get({k_ex})")
            if len(matches) >= max_exprs:
                return matches[:max_exprs]

    return matches[:max_exprs]

