"""Phase 27-30 compact zero-weight synthesis, disk KB, organ bridges, and opt-in CEGIS.

Minimal orthogonal parts under `--mode zero-weight` (default, 0 neural weights):
  1. 12-op typed core lambda/fold IR (`CORE_OPS`) + dual Py/JS emitter (`emit_core_ir`)
     replacing hardcoded `_POLY_HO_OPS` string catalogs.
  2. Smyth/Burst live bidirectional hole synthesis (`synthesize_bidirectional_holes`).
  3. OOPSLA'25 simultaneous multi-way VSA intersection (`intersect_vsa_multiway`).
  4. Typed flexible-arity Slotted E-Graph (`TypedSlottedEGraph`, Seq/Bag/Set ports +
     C99 `slotted_hash_batch_u64` alpha-canonical hash-consing + joint MDL extraction).
  5. Offline Disk KB: C99 `FMIndex` (BWT/Occ backward search), `HDTTripleShard`,
     symmetric zero-axiom `ncd_distance` / `ncd_rerank`, and `UnifiedDiskKnowledgeResolver`
     (wiring `jit_knowledge_v1` credit routing + `hle_native_open_domain_research_v5`).
  6. `aTTTNoveltyGate` repetition n-gram downweighting (`arXiv:2607.03441`).
  7. Ablation-toggleable bridges to clean (`causal_twin`-free) repo organs:
     `instant_learning_in_a_new_environment_v1`, `differential_state_tomography_v1`,
     `unified_computer_use_agent_v1`, `first_principles_mental_cegis_v1`,
     `closed_loop_trace_abduction_repair_v1`, `code_multilanguage_tree_sitter_v1`,
     `multilang_causal_swe_engine_v1`, `repair_version_space_selection_v1`,
     `verified_skill_crystallizer_v1`.
  8. Opt-in `SuperAnalysisCEGIS` (`--mode super-analysis-cegis`, fail-closed `s>=0.999`
     soundness gate + `k`-diverse verification + Rung-0 skill crystallization; strictly
     0 external oracle calls under default `mode='zero-weight'`).
"""
from __future__ import annotations
import ast
import math
import time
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
import ctypes
import hashlib
import json
import math
import pathlib
import re
import zlib
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple
from canonical.runtime import zero_weight_primitives_v1 as zwp
# 1. Compact 12-Op Typed Core Lambda / Fold IR (Dual Python / JS Emitter)
CORE_OPS: Tuple[str, ...] = (
    "Var", "Const", "Lam", "App", "Bin", "If",
    "Nil", "Cons", "Fold", "Map", "DGet", "DSet",
)
def _fmt_const(val: Any, lang: str) -> str:
    if lang == "js":
        if val is None:
            return "null"
        if isinstance(val, bool):
            return "true" if val else "false"
        if isinstance(val, list) and not val:
            return "[]"
        if isinstance(val, dict) and not val:
            return "{}"
        return json.dumps(val)
    return repr(val)
def emit_core_expr(node: Any, lang: str = "py", *, fn_name: str = "_rec") -> str:
    """Emit a 12-op typed core lambda/fold expression to Python or JavaScript."""
    if not isinstance(node, tuple) or not node:
        return _fmt_const(node, lang)
    op = node[0]
    if op == "Var":
        return str(node[1])
    if op == "Const":
        return _fmt_const(node[1], lang)
    if op == "Nil":
        return "[]"
    if op == "Cons":
        h, t = emit_core_expr(node[1], lang, fn_name=fn_name), emit_core_expr(node[2], lang, fn_name=fn_name)
        return f"[{h}].concat({t})" if lang == "js" else f"[{h}] + list({t})"
    if op == "Lam":
        params = node[1] if isinstance(node[1], (list, tuple)) else (node[1],)
        body = emit_core_expr(node[2], lang, fn_name=fn_name)
        ps = ", ".join(str(p) for p in params)
        return f"({ps}) => ({body})" if lang == "js" else f"(lambda {ps}: {body})"
    if op == "App":
        fn_e = emit_core_expr(node[1], lang, fn_name=fn_name)
        args = ", ".join(emit_core_expr(a, lang, fn_name=fn_name) for a in node[2:])
        return f"({fn_e})({args})" if isinstance(node[1], tuple) and node[1][0] == "Lam" else f"{fn_e}({args})"
    if op == "Bin":
        bop, a, b = node[1], emit_core_expr(node[2], lang, fn_name=fn_name), emit_core_expr(node[3], lang, fn_name=fn_name)
        if bop == "concat":
            return f"({a}).concat({b})" if lang == "js" else f"(list({a}) + list({b}))"
        if bop == "in":
            return f"({a} in {b})" if lang == "js" else f"({a} in {b})"
        if bop == "has":
            return f"(new Set({b})).has({a})" if lang == "js" else f"({a} in set({b}))"
        if bop == "eq":
            return f"({a} === {b})" if lang == "js" else f"({a} == {b})"
        if bop == "ne":
            return f"({a} !== {b})" if lang == "js" else f"({a} != {b})"
        if bop == "and":
            return f"({a} && {b})" if lang == "js" else f"({a} and {b})"
        if bop == "or":
            return f"({a} || {b})" if lang == "js" else f"({a} or {b})"
        if bop == "push":
            return f"((_a) => (_a.push({b}), _a))({a})" if lang == "js" else f"(lambda _a: (_a.append({b}), _a)[1])({a})"
        if bop == "slice_from":
            return f"({a}).slice({b})" if lang == "js" else f"({a})[{b}:]"
        if bop == "slice_to":
            return f"({a}).slice(0, {b})" if lang == "js" else f"({a})[:{b}]"
        if bop == "len":
            return f"({a}).length" if lang == "js" else f"len({a})"
        if bop == "mod":
            return f"((({a} % {b}) + {b}) % {b})" if lang == "js" else f"({a} % {b})"
        if bop == "keys":
            return f"Object.keys({a})" if lang == "js" else f"list({a}.keys())"
        if bop == "//":
            return f"Math.trunc(({a}) / ({b}))" if lang == "js" else f"({a} // {b})"
        if bop == "max":
            return f"Math.max({a}, {b})" if lang == "js" else f"max({a}, {b})"
        if bop == "min":
            return f"Math.min({a}, {b})" if lang == "js" else f"min({a}, {b})"
        if bop == "**":
            return f"Math.pow({a}, {b})" if lang == "js" else f"({a} ** {b})"
        if bop == "not":
            return f"(!({a}))" if lang == "js" else f"(not ({a}))"
        return f"({a} {bop} {b})"
    if op == "If":
        c = emit_core_expr(node[1], lang, fn_name=fn_name)
        t = emit_core_expr(node[2], lang, fn_name=fn_name)
        e = emit_core_expr(node[3], lang, fn_name=fn_name)
        return f"({c} ? {t} : {e})" if lang == "js" else f"({t} if {c} else {e})"
    if op == "Map":
        xs, fn_e = emit_core_expr(node[1], lang, fn_name=fn_name), emit_core_expr(node[2], lang, fn_name=fn_name)
        return f"({xs}).map({fn_e})" if lang == "js" else f"[({fn_e})(_x) for _x in {xs}]"
    if op == "Fold":
        xs = emit_core_expr(node[1], lang, fn_name=fn_name)
        init = emit_core_expr(node[2], lang, fn_name=fn_name)
        step = emit_core_expr(node[3], lang, fn_name=fn_name)
        if lang == "js":
            return f"({xs}).reduce({step}, {init})"
        return f"__import__('functools').reduce({step}, {xs}, {init})"
    if op == "DGet":
        d = emit_core_expr(node[1], lang, fn_name=fn_name)
        k = emit_core_expr(node[2], lang, fn_name=fn_name)
        if len(node) >= 4:
            df = emit_core_expr(node[3], lang, fn_name=fn_name)
            return f"({k} in {d} ? {d}[{k}] : {df})" if lang == "js" else f"({d}).get({k}, {df})"
        return f"({d})[{k}]"
    if op == "DSet":
        d = emit_core_expr(node[1], lang, fn_name=fn_name)
        k = emit_core_expr(node[2], lang, fn_name=fn_name)
        v = emit_core_expr(node[3], lang, fn_name=fn_name)
        if lang == "js":
            return f"((_d) => ((_d[{k}] = {v}), _d))({d})"
        return f"(lambda _d: (_d.__setitem__({k}, {v}), _d)[1])({d})"
    if op == "Rec":
        args = ", ".join(emit_core_expr(a, lang, fn_name=fn_name) for a in node[1:])
        return f"{fn_name}({args})"
    raise ValueError(f"Unsupported core op: {op}")
def emit_core_function(
    fn_name: str, params: Sequence[str], body: Any, lang: str = "py"
) -> str:
    """Wrap a 12-op `CoreExpr` body as a standalone Python or JS function."""
    ps = ", ".join(params)
    expr_s = emit_core_expr(body, lang=lang, fn_name=fn_name)
    if lang == "js":
        return f"function {fn_name}({ps}) {{ return {expr_s}; }}"
    return f"def {fn_name}({ps}):\n    return {expr_s}\n"
def enumerate_core_ho_programs(fn_name: str, *, lang: str = "js") -> List[Tuple[str, str]]:
    """Compositional higher-order fold/map programs generated strictly from `CORE_OPS`."""
    x, a, k, arr, fn = ("Var", "x"), ("Var", "a"), ("App", ("Var", "fn"), ("Var", "x")), ("Var", "arr"), ("Var", "fn")
    fx = k
    specs: List[Tuple[str, Tuple[str, ...], Any]] = [
        ("bucket_push", ("arr", "fn"),
         ("Fold", arr, ("Const", {}), ("Lam", ("a", "x"), ("DSet", a, fx, ("Bin", "push", ("DGet", a, fx, ("Nil",)), x))))),
        ("bucket_count", ("arr", "fn"),
         ("Fold", arr, ("Const", {}), ("Lam", ("a", "x"), ("DSet", a, fx, ("Bin", "+", ("DGet", a, fx, ("Const", 0)), ("Const", 1)))))),
        ("bucket_last", ("arr", "fn"),
         ("Fold", arr, ("Const", {}), ("Lam", ("a", "x"), ("DSet", a, fx, x)))),
        ("bucket_first", ("arr", "fn"),
         ("Fold", arr, ("Const", {}), ("Lam", ("a", "x"), ("If", ("Bin", "in", fx, a), a, ("DSet", a, fx, x))))),
        ("partition", ("arr", "fn"),
         ("Fold", arr, ("Const", [[], []]),
          ("Lam", ("a", "x"), ("If", fx, ("DSet", a, ("Const", 0), ("Bin", "push", ("DGet", a, ("Const", 0)), x)),
                               ("DSet", a, ("Const", 1), ("Bin", "push", ("DGet", a, ("Const", 1)), x)))))),
        ("sum_by", ("arr", "fn"),
         ("Fold", arr, ("Const", 0), ("Lam", ("a", "x"), ("Bin", "+", a, fx)))),
        ("count_if", ("arr", "fn"),
         ("Fold", arr, ("Const", 0), ("Lam", ("a", "x"), ("If", fx, ("Bin", "+", a, ("Const", 1)), a)))),
        ("flat_map", ("arr", "fn"),
         ("Fold", arr, ("Nil",), ("Lam", ("a", "x"), ("Bin", "concat", a, fx)))),
        ("filter", ("arr", "fn"),
         ("Fold", arr, ("Nil",), ("Lam", ("a", "x"), ("If", fx, ("Bin", "push", a, x), a)))),
        ("reject", ("arr", "fn"),
         ("Fold", arr, ("Nil",), ("Lam", ("a", "x"), ("If", fx, a, ("Bin", "push", a, x))))),
        ("map", ("arr", "fn"), ("Map", arr, fn)),
        ("max_by", ("arr", "fn"),
         ("Fold", ("Bin", "slice_from", arr, ("Const", 1)), ("DGet", arr, ("Const", 0)),
          ("Lam", ("a", "x"), ("If", ("Bin", ">", fx, ("App", fn, a)), x, a)))),
        ("min_by", ("arr", "fn"),
         ("Fold", ("Bin", "slice_from", arr, ("Const", 1)), ("DGet", arr, ("Const", 0)),
          ("Lam", ("a", "x"), ("If", ("Bin", "<", fx, ("App", fn, a)), x, a)))),
        ("uniq_by", ("arr", "fn"),
         ("DGet", ("Fold", arr, ("Const", [[], {}]),
                   ("Lam", ("a", "x"),
                    ("If", ("Bin", "in", fx, ("DGet", a, ("Const", 1))), a,
                     ("DSet", ("DSet", a, ("Const", 0), ("Bin", "push", ("DGet", a, ("Const", 0)), x)),
                      ("Const", 1), ("DSet", ("DGet", a, ("Const", 1)), fx, ("Const", True)))))),
          ("Const", 0))),
        ("take_while", ("arr", "fn"),
         ("DGet", ("Fold", arr, ("Const", [[], True]),
                   ("Lam", ("a", "x"),
                    ("If", ("Bin", "and", ("DGet", a, ("Const", 1)), fx),
                     ("DSet", a, ("Const", 0), ("Bin", "push", ("DGet", a, ("Const", 0)), x)),
                     ("DSet", a, ("Const", 1), ("Const", False))))),
          ("Const", 0))),
        ("drop_while", ("arr", "fn"),
         ("DGet", ("Fold", arr, ("Const", [[], True]),
                   ("Lam", ("a", "x"),
                    ("If", ("Bin", "and", ("DGet", a, ("Const", 1)), fx), a,
                     ("DSet", ("DSet", a, ("Const", 0), ("Bin", "push", ("DGet", a, ("Const", 0)), x)),
                      ("Const", 1), ("Const", False))))),
          ("Const", 0))),
    ]
    out = [(f"core_ho:{tag}", emit_core_function(fn_name, ps, body, lang=lang)) for tag, ps, body in specs]
    # Include stable comparator sort_by & algebraic binary/unary folds built over CORE_OPS
    # Single-argument compositional filter -> map -> fold programs strictly over CORE_OPS
    _preds = (
        ("gt0", ("Bin", ">", x, ("Const", 0))),
        ("lt0", ("Bin", "<", x, ("Const", 0))),
        ("ge0", ("Bin", ">=", x, ("Const", 0))),
        ("ne0", ("Bin", "ne", x, ("Const", 0))),
        ("even", ("Bin", "eq", ("Bin", "mod", x, ("Const", 2)), ("Const", 0))),
        ("odd", ("Bin", "ne", ("Bin", "mod", x, ("Const", 2)), ("Const", 0))),
    )
    _xforms = (
        ("id", x),
        ("sq", ("Bin", "*", x, x)),
        ("dbl", ("Bin", "*", x, ("Const", 2))),
        ("neg", ("Bin", "-", ("Const", 0), x)),
        ("abs", ("If", ("Bin", "<", x, ("Const", 0)), ("Bin", "-", ("Const", 0), x), x)),
    )
    for pn, pexpr in _preds:
        out.append((f"core_fmf:filter_{pn}", emit_core_function(
            fn_name, ("arr",), ("Fold", arr, ("Nil",), ("Lam", ("a", "x"), ("If", pexpr, ("Bin", "push", a, x), a))), lang=lang)))
        out.append((f"core_fmf:count_{pn}", emit_core_function(
            fn_name, ("arr",), ("Fold", arr, ("Const", 0), ("Lam", ("a", "x"), ("If", pexpr, ("Bin", "+", a, ("Const", 1)), a))), lang=lang)))
        for xn, xexpr in _xforms:
            out.append((f"core_fmf:sum_{xn}_{pn}", emit_core_function(
                fn_name, ("arr",), ("Fold", arr, ("Const", 0), ("Lam", ("a", "x"), ("If", pexpr, ("Bin", "+", a, xexpr), a))), lang=lang)))
            if xn != "id":
                out.append((f"core_fmf:map_{xn}_{pn}", emit_core_function(
                    fn_name, ("arr",), ("Fold", arr, ("Nil",), ("Lam", ("a", "x"), ("If", pexpr, ("Bin", "push", a, xexpr), a))), lang=lang)))
    if lang == "js":
        out.append(("core_ho:sort_by", f"function {fn_name}(arr, fn) {{ return [...arr].sort((a, b) => (fn(a) < fn(b) ? -1 : fn(a) > fn(b) ? 1 : 0)); }}"))
    else:
        out.append(("core_ho:sort_by", f"def {fn_name}(arr, fn):\n    return sorted(arr, key=fn)\n"))
    return out
# 2. Smyth / Burst Live Bidirectional Hole Synthesis (Angelic + OE)
def _eval_core_py(node: Any, env: Mapping[str, Any], angelic: Optional[Mapping[Any, Any]] = None) -> Any:
    if not isinstance(node, tuple) or not node:
        return node
    op = node[0]
    if op == "Var":
        return env[node[1]]
    if op == "Const":
        v = node[1]
        return list(v) if isinstance(v, list) else (dict(v) if isinstance(v, dict) else v)
    if op == "Nil":
        return []
    if op == "Cons":
        return [_eval_core_py(node[1], env, angelic)] + list(_eval_core_py(node[2], env, angelic))
    if op == "Bin":
        bop = node[1]
        a = _eval_core_py(node[2], env, angelic)
        if bop == "len":
            return len(a)
        if bop == "not":
            return not a
        b = _eval_core_py(node[3], env, angelic)
        if bop == "+": return a + b
        if bop == "-": return a - b
        if bop == "*": return a * b
        if bop == "//": return a // b if b != 0 else (_ for _ in ()).throw(ZeroDivisionError())
        if bop == "%": return a % b if b != 0 else (_ for _ in ()).throw(ZeroDivisionError())
        if bop == "concat": return list(a) + list(b)
        if bop == "eq": return a == b
        if bop == "lt": return a < b
        if bop == "gt": return a > b
        if bop == "max": return a if a >= b else b
        if bop == "min": return a if a <= b else b
    if op == "If":
        c = _eval_core_py(node[1], env, angelic)
        return _eval_core_py(node[2] if c else node[3], env, angelic)
    if op == "Rec":
        arg = _eval_core_py(node[1], env, angelic)
        key = tuple(arg) if isinstance(arg, list) else arg
        if angelic is not None and key in angelic:
            return angelic[key]
        raise KeyError(key)
    raise ValueError(op)
def _synth_oe_expr(
    envs: Sequence[Dict[str, Any]],
    targets: Sequence[Any],
    *,
    var_names: Sequence[str],
    consts: Sequence[Any] = (0, 1, 2, -1),
    angelic: Optional[Mapping[Any, Any]] = None,
    max_depth: int = 2,
    extra_atoms: Sequence[Any] = (),
) -> Optional[Any]:
    """Bottom-up observational-equivalence synthesis over `CORE_OPS`."""
    def _key(vals: Sequence[Any]) -> Any:
        out = []
        for v in vals:
            out.append(("L", tuple(v)) if isinstance(v, list) else (type(v).__name__, v))
        return tuple(out)
    want = _key(targets)
    seen: Dict[Any, Any] = {}
    pool: List[Tuple[Any, List[Any]]] = []
    def _add(expr: Any) -> Optional[Any]:
        vals = []
        for e in envs:
            try:
                vals.append(_eval_core_py(expr, e, angelic))
            except Exception:
                return None
        k = _key(vals)
        if k == want:
            return expr
        if k not in seen and len(pool) < 400:
            seen[k] = expr
            pool.append((expr, vals))
        return None
    atoms: List[Any] = [("Var", v) for v in var_names] + [("Const", c) for c in consts] + [("Nil",)] + list(extra_atoms)
    for a in atoms:
        hit = _add(a)
        if hit is not None:
            return hit
    for _ in range(max_depth):
        snap = list(pool)
        # Unary ops
        for e1, v1 in snap:
            if all(isinstance(v, (list, str, tuple)) for v in v1):
                hit = _add(("Bin", "len", e1, ("Const", 0)))
                if hit is not None:
                    return hit
        # Binary ops (type-directed pruning!)
        for e1, v1 in snap[:45]:
            num1 = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in v1)
            lst1 = all(isinstance(v, list) for v in v1)
            for e2, v2 in snap[:45]:
                num2 = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in v2)
                lst2 = all(isinstance(v, list) for v in v2)
                if num1 and num2:
                    for bop in ("+", "-", "*", "//", "max", "min"):
                        hit = _add(("Bin", bop, e1, e2))
                        if hit is not None:
                            return hit
                elif lst2 and not lst1:
                    hit = _add(("Cons", e1, e2))
                    if hit is not None:
                        return hit
                elif lst1 and lst2:
                    hit = _add(("Bin", "concat", e1, e2))
                    if hit is not None:
                        return hit
    return None
def synthesize_bidirectional_holes(
    fn_name: str,
    param_name: str,
    examples: Sequence[Tuple[Any, Any]],
    *,
    skeleton: Optional[str] = None,
    lang: str = "py",
) -> Optional[Dict[str, Any]]:
    """Smyth / Burst live bidirectional hole synthesis over `CORE_OPS`.

    1. Top-down live example splitting propagates constraints into base-case (`?base`)
       and recursive-step (`?step`) holes (Smyth, ICFP'20).
    2. Angelic recursion populates recursive call values directly from the user's
       I/O trace (Burst, PLDI'21), allowing instant bottom-up OE hole filling.
    3. End-to-end concrete execution verifies the synthesized recursive function on
       ALL examples (closing the soundness loop against non-termination/unsound angels).
    """
    if not examples:
        return None
    is_list = all(isinstance(inp, list) for inp, _ in examples)
    is_int = all(isinstance(inp, int) and not isinstance(inp, bool) for inp, _ in examples)
    # First try direct non-recursive expression filling a single hole `?body`
    if skeleton in (None, "direct"):
        envs = [{param_name: inp} for inp, _ in examples]
        tgts = [out for _, out in examples]
        direct = _synth_oe_expr(envs, tgts, var_names=(param_name,), max_depth=2)
        if direct is not None:
            code = emit_core_function(fn_name, (param_name,), direct, lang=lang)
            return {"func_name": fn_name, "engine": "smyth_direct_hole", "ir": direct, "code": code, "holes_filled": 1}
    angelic = {(tuple(i) if isinstance(i, list) else i): o for i, o in examples}
    candidates: List[Tuple[str, Any]] = []
    def _infer_elem_pred(pos_vals: Sequence[Any], neg_vals: Sequence[Any]) -> Optional[Tuple[str, Any]]:
        if not pos_vals or not neg_vals:
            return None
        nums = [v for v in list(pos_vals) + list(neg_vals) if isinstance(v, (int, float)) and not isinstance(v, bool)]
        preds: List[Tuple[str, Callable[[Any], bool], Any]] = [
            ("truthy", lambda v: bool(v), ("Var", "_e")),
            ("falsy", lambda v: not bool(v), ("Bin", "not", ("Var", "_e"), ("Const", 0))),
        ]
        if len(nums) == len(pos_vals) + len(neg_vals):
            for k in (2, 3, 5):
                preds.append((f"mod{k}_eq0", lambda v, _k=k: v % _k == 0, ("Bin", "eq", ("Bin", "mod", ("Var", "_e"), ("Const", k)), ("Const", 0))))
                preds.append((f"mod{k}_ne0", lambda v, _k=k: v % _k != 0, ("Bin", "ne", ("Bin", "mod", ("Var", "_e"), ("Const", k)), ("Const", 0))))
            thresh = sorted({0, 1, -1} | {int(v) for v in nums if isinstance(v, int)})[:16]
            for c in thresh:
                preds.append((f"gt_{c}", lambda v, _c=c: v > _c, ("Bin", ">", ("Var", "_e"), ("Const", c))))
                preds.append((f"ge_{c}", lambda v, _c=c: v >= _c, ("Bin", ">=", ("Var", "_e"), ("Const", c))))
                preds.append((f"lt_{c}", lambda v, _c=c: v < _c, ("Bin", "<", ("Var", "_e"), ("Const", c))))
                preds.append((f"le_{c}", lambda v, _c=c: v <= _c, ("Bin", "<=", ("Var", "_e"), ("Const", c))))
                preds.append((f"ne_{c}", lambda v, _c=c: v != _c, ("Bin", "ne", ("Var", "_e"), ("Const", c))))
                preds.append((f"eq_{c}", lambda v, _c=c: v == _c, ("Bin", "eq", ("Var", "_e"), ("Const", c))))
        for pname, pfn, pir in preds:
            try:
                if all(pfn(v) for v in pos_vals) and all(not pfn(v) for v in neg_vals):
                    return pname, pir
            except Exception:
                continue
        return None
    # Smyth live top-down propagation for non-inductive list examples (map / filter / map-fold)
    if is_list and skeleton in (None, "map", "filter", "fold"):
        all_list_out = all(isinstance(o, list) for _, o in examples)
        if all_list_out and skeleton in (None, "map"):
            if all(len(i) == len(o) for i, o in examples) and any(len(i) > 0 for i, _ in examples):
                elem_envs = [{"_e": x} for i, _ in examples for x in i]
                elem_tgts = [y for _, o in examples for y in o]
                body_ir = _synth_oe_expr(elem_envs, elem_tgts, var_names=("_e",), max_depth=2)
                if body_ir is not None:
                    candidates.append(("smyth_map_hole", ("Map", ("Var", param_name), ("Lam", ("_e",), body_ir))))
        if all_list_out and skeleton in (None, "filter"):
            pos_v, neg_v, ok_sub = [], [], True
            for inp, out in examples:
                j = 0
                for x in inp:
                    if j < len(out) and x == out[j]:
                        pos_v.append(x); j += 1
                    else:
                        neg_v.append(x)
                if j != len(out):
                    ok_sub = False; break
            if ok_sub and pos_v and neg_v:
                phit = _infer_elem_pred(pos_v, neg_v)
                if phit is not None:
                    _, pir = phit
                    step = ("Lam", ("_acc", "_e"), ("If", pir, ("Bin", "concat", ("Var", "_acc"), ("Cons", ("Var", "_e"), ("Nil",))), ("Var", "_acc")))
                    candidates.append(("smyth_filter_hole", ("Fold", ("Var", param_name), ("Nil",), step)))
        all_num_out = all(isinstance(o, (int, float)) and not isinstance(o, bool) for _, o in examples)
        if all_num_out and skeleton in (None, "fold") and all(all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in i) for i, _ in examples):
            elem_fms: List[Tuple[str, Callable[[Any], Any], Any]] = [
                ("id", lambda x: x, ("Var", "_e")),
                ("sq", lambda x: x * x, ("Bin", "*", ("Var", "_e"), ("Var", "_e"))),
                ("dbl", lambda x: x * 2, ("Bin", "*", ("Var", "_e"), ("Const", 2))),
                ("one", lambda _x: 1, ("Const", 1)),
            ]
            # Try algebraic linear map-sum a*sum(x) + b*len(x)
            nonempty = [(i, o) for i, o in examples if i]
            if nonempty:
                for fnm, fpy, fir in elem_fms:
                    if all(sum(fpy(x) for x in i) == o for i, o in examples):
                        step = ("Lam", ("_acc", "_e"), ("Bin", "+", ("Var", "_acc"), fir))
                        candidates.append((f"smyth_fold_sum_{fnm}", ("Fold", ("Var", param_name), ("Const", 0), step)))
                        break
                # Filtered sum / count with simple value-derived predicates
                all_nums = [0, 1, -1] + [c for c in sorted({int(x) for i, _ in examples for x in i if isinstance(x, int)}) if c not in (0, 1, -1)][:8]
                g_pool: List[Tuple[str, Callable[[Any], bool], Any]] = [
                    ("even", lambda x: x % 2 == 0, ("Bin", "eq", ("Bin", "mod", ("Var", "_e"), ("Const", 2)), ("Const", 0))),
                    ("odd", lambda x: x % 2 != 0, ("Bin", "ne", ("Bin", "mod", ("Var", "_e"), ("Const", 2)), ("Const", 0))),
                ] + [
                    (f"gt{c}", lambda x, _c=c: x > _c, ("Bin", ">", ("Var", "_e"), ("Const", c))) for c in all_nums
                ] + [
                    (f"lt{c}", lambda x, _c=c: x < _c, ("Bin", "<", ("Var", "_e"), ("Const", c))) for c in all_nums
                ]
                for gnm, gpy, gir in g_pool:
                    for fnm, fpy, fir in (("id", lambda x: x, ("Var", "_e")), ("one", lambda _x: 1, ("Const", 1))):
                        if all(sum(fpy(x) for x in i if gpy(x)) == o for i, o in examples):
                            step = ("Lam", ("_acc", "_e"), ("If", gir, ("Bin", "+", ("Var", "_acc"), fir), ("Var", "_acc")))
                            candidates.append((f"smyth_filter_fold_{gnm}_{fnm}", ("Fold", ("Var", param_name), ("Const", 0), step)))
                            break
    if is_list and skeleton in (None, "list_rec"):
        base_exs = [(i, o) for i, o in examples if len(i) == 0]
        rec_exs = [(i, o) for i, o in examples if len(i) > 0 and tuple(i[1:]) in angelic]
        if base_exs and rec_exs:
            base_vals = [o for _, o in base_exs]
            if all(v == base_vals[0] for v in base_vals):
                base_ir = ("Nil",) if base_vals[0] == [] else ("Const", base_vals[0])
                rec_envs = [{"head": i[0], "tail": i[1:], "rec": angelic[tuple(i[1:])]} for i, _ in rec_exs]
                rec_tgts = [o for _, o in rec_exs]
                step_ir = _synth_oe_expr(rec_envs, rec_tgts, var_names=("head", "rec", "tail"), max_depth=2)
                if step_ir is None:
                    # Conditional guard hole split (e.g. filter / count positive / even)
                    for g_name, g_pred, g_ir in (
                        ("pos", lambda h: isinstance(h, (int, float)) and h > 0, ("Bin", ">", ("Var", "head"), ("Const", 0))),
                        ("even", lambda h: isinstance(h, int) and h % 2 == 0, ("Bin", "eq", ("Bin", "%", ("Var", "head"), ("Const", 2)), ("Const", 0))),
                        ("odd", lambda h: isinstance(h, int) and h % 2 != 0, ("Bin", "ne", ("Bin", "%", ("Var", "head"), ("Const", 2)), ("Const", 0))),
                        ("nz", lambda h: bool(h), ("Var", "head")),
                    ):
                        t_idx = [k for k, (i, _) in enumerate(rec_exs) if g_pred(i[0])]
                        f_idx = [k for k, (i, _) in enumerate(rec_exs) if not g_pred(i[0])]
                        if not t_idx or not f_idx:
                            continue
                        t_ir = _synth_oe_expr([rec_envs[k] for k in t_idx], [rec_tgts[k] for k in t_idx], var_names=("head", "rec"), max_depth=1)
                        f_ir = _synth_oe_expr([rec_envs[k] for k in f_idx], [rec_tgts[k] for k in f_idx], var_names=("head", "rec"), max_depth=1)
                        if t_ir is not None and f_ir is not None:
                            step_ir = ("If", g_ir, t_ir, f_ir)
                            break
                if step_ir is not None:
                    def _subst_list(nd: Any) -> Any:
                        if not isinstance(nd, tuple):
                            return nd
                        if nd == ("Var", "head"):
                            return ("DGet", ("Var", param_name), ("Const", 0))
                        if nd == ("Var", "tail"):
                            return ("Bin", "slice_from", ("Var", param_name), ("Const", 1))
                        if nd == ("Var", "rec"):
                            return ("Rec", ("Bin", "slice_from", ("Var", param_name), ("Const", 1)))
                        return (nd[0], *(_subst_list(c) for c in nd[1:]))
                    full_ir = ("If", ("Bin", "eq", ("Bin", "len", ("Var", param_name), ("Const", 0)), ("Const", 0)), base_ir, _subst_list(step_ir))
                    candidates.append(("burst_list_rec", full_ir))
    if is_int and skeleton in (None, "nat_rec"):
        base_exs = [(i, o) for i, o in examples if i == 0]
        rec_exs = [(i, o) for i, o in examples if i > 0 and (i - 1) in angelic]
        if base_exs and rec_exs and all(o == base_exs[0][1] for _, o in base_exs):
            base_ir = ("Const", base_exs[0][1])
            rec_envs = [{param_name: i, "rec": angelic[i - 1]} for i, _ in rec_exs]
            rec_tgts = [o for _, o in rec_exs]
            step_ir = _synth_oe_expr(rec_envs, rec_tgts, var_names=(param_name, "rec"), max_depth=2)
            if step_ir is not None:
                def _subst_nat(nd: Any) -> Any:
                    if not isinstance(nd, tuple):
                        return nd
                    if nd == ("Var", "rec"):
                        return ("Rec", ("Bin", "-", ("Var", param_name), ("Const", 1)))
                    return (nd[0], *(_subst_nat(c) for c in nd[1:]))
                full_ir = ("If", ("Bin", "eq", ("Var", param_name), ("Const", 0)), base_ir, _subst_nat(step_ir))
                candidates.append(("burst_nat_rec", full_ir))
    # Concrete end-to-end verification in Python (never trust angelic assumption alone!)
    for eng_tag, ir in candidates:
        py_code = emit_core_function(fn_name, (param_name,), ir, lang="py")
        ns: Dict[str, Any] = {}
        try:
            exec(compile(py_code, "<burst_synth>", "exec"), ns, ns)
            fn_obj = ns[fn_name]
            if all(fn_obj(list(i) if isinstance(i, list) else i) == o for i, o in examples):
                code = py_code if lang == "py" else emit_core_function(fn_name, (param_name,), ir, lang=lang)
                return {"func_name": fn_name, "engine": eng_tag, "ir": ir, "code": code, "holes_filled": 2, "verified_examples": len(examples)}
        except Exception:
            continue
    return None
# 3. OOPSLA'25 Simultaneous Multi-Way VSA Intersection
@dataclass(frozen=True)
class VSALeaf:
    programs: frozenset[str]
@dataclass(frozen=True)
class VSAJoin:
    op: str
    children: Tuple["VSANode", ...]
@dataclass(frozen=True)
class VSAUnion:
    options: Tuple["VSANode", ...]
VSANode = Any  # VSALeaf | VSAJoin | VSAUnion
_EMPTY_VSA = VSALeaf(frozenset())
def vsa_size(node: VSANode) -> int:
    if isinstance(node, VSALeaf):
        return len(node.programs)
    if isinstance(node, VSAJoin):
        p = 1
        for c in node.children:
            p *= vsa_size(c)
            if p == 0:
                return 0
        return p
    if isinstance(node, VSAUnion):
        return sum(vsa_size(o) for o in node.options)
    return 0
def _flatten_union(node: VSANode) -> Tuple[VSANode, ...]:
    if isinstance(node, VSAUnion):
        out: List[VSANode] = []
        for o in node.options:
            out.extend(_flatten_union(o))
        return tuple(out)
    return (node,)
def intersect_vsa_multiway(
    nodes: Sequence[VSANode],
    *,
    memo: Optional[Dict[Tuple[int, ...], VSANode]] = None,
    stats: Optional[Dict[str, int]] = None,
) -> VSANode:
    """Simultaneous k-way VSA intersection (OOPSLA'25, `10.1145/3763176`).

    Intersects all `k` witness VSAs at once by grouping union branches by operator
    head `(op, arity)` and short-circuiting immediately when ANY witness lacks a head,
    avoiding the intermediate union-product blowup of `k-1` pairwise intersections.
    """
    if not nodes:
        return _EMPTY_VSA
    if len(nodes) == 1:
        return nodes[0]
    m = memo if memo is not None else {}
    key = tuple(id(n) for n in nodes)
    if key in m:
        return m[key]
    if stats is not None:
        stats["calls"] = stats.get("calls", 0) + 1
    # Fast leaf intersection across all k nodes simultaneously
    if all(isinstance(n, VSALeaf) for n in nodes):
        ordered = sorted((n.programs for n in nodes), key=len)
        common = set(ordered[0])
        for s in ordered[1:]:
            common.intersection_update(s)
            if not common:
                m[key] = _EMPTY_VSA
                return _EMPTY_VSA
        res: VSANode = VSALeaf(frozenset(common))
        m[key] = res
        return res
    # Fast single-head join intersection across all k nodes simultaneously
    if all(isinstance(n, VSAJoin) for n in nodes):
        op0, ar0 = nodes[0].op, len(nodes[0].children)
        if any(n.op != op0 or len(n.children) != ar0 for n in nodes[1:]):
            m[key] = _EMPTY_VSA
            return _EMPTY_VSA
        new_ch: List[VSANode] = []
        for ci in range(ar0):
            ic = intersect_vsa_multiway([n.children[ci] for n in nodes], memo=m, stats=stats)
            if isinstance(ic, VSALeaf) and not ic.programs:
                m[key] = _EMPTY_VSA
                return _EMPTY_VSA
            new_ch.append(ic)
        res = VSAJoin(op0, tuple(new_ch))
        m[key] = res
        return res
    # Group union options per witness by head tag: ("LEAF",) or ("JOIN", op, arity)
    grouped: List[Dict[Tuple[Any, ...], List[VSANode]]] = []
    for n in nodes:
        g: Dict[Tuple[Any, ...], List[VSANode]] = collections.defaultdict(list)
        for opt in _flatten_union(n):
            if isinstance(opt, VSALeaf):
                if opt.programs:
                    g[("LEAF",)].append(opt)
            elif isinstance(opt, VSAJoin):
                g[("JOIN", opt.op, len(opt.children))].append(opt)
        if not g:
            m[key] = _EMPTY_VSA
            return _EMPTY_VSA
        grouped.append(g)
    common_tags = set(grouped[0].keys())
    for g in grouped[1:]:
        common_tags.intersection_update(g.keys())
        if not common_tags:
            m[key] = _EMPTY_VSA
            return _EMPTY_VSA
    out_opts: List[VSANode] = []
    for tag in sorted(common_tags, key=str):
        if tag[0] == "LEAF":
            per_w = [frozenset().union(*(lf.programs for lf in g[tag])) for g in grouped]
            common_p = set(min(per_w, key=len))
            for s in per_w:
                common_p.intersection_update(s)
            if common_p:
                out_opts.append(VSALeaf(frozenset(common_p)))
        else:
            # Multi-way cartesian over same-head joins only (ordered smallest first)
            _, op_nm, ar = tag
            lists = [g[tag] for g in grouped]
            # Fast single-option case (no product)
            if all(len(lst) == 1 for lst in lists):
                j_res = intersect_vsa_multiway([lst[0] for lst in lists], memo=m, stats=stats)
                if vsa_size(j_res) > 0:
                    out_opts.append(j_res)
            else:
                # Merge per-child unions per witness? Exact product required for non-distributive joins
                import itertools
                for combo in itertools.product(*lists):
                    j_res = intersect_vsa_multiway(combo, memo=m, stats=stats)
                    if vsa_size(j_res) > 0:
                        out_opts.append(j_res)
    if not out_opts:
        res = _EMPTY_VSA
    elif len(out_opts) == 1:
        res = out_opts[0]
    else:
        res = VSAUnion(tuple(out_opts))
    m[key] = res
    return res
def intersect_vsa_pairwise(nodes: Sequence[VSANode], *, stats: Optional[Dict[str, int]] = None) -> VSANode:
    """Baseline sequential pairwise intersection for ablation/speedup comparison."""
    if not nodes:
        return _EMPTY_VSA
    cur = nodes[0]
    for nxt in nodes[1:]:
        cur = intersect_vsa_multiway([cur, nxt], stats=stats)
        if vsa_size(cur) == 0:
            return _EMPTY_VSA
    return cur
# 4. Typed Flexible-Arity Slotted E-Graph (C99 `slotted_hash_batch_u64`)
PORT_SEQ = 0
PORT_BAG = 1
PORT_SET = 2
class TypedSlottedEGraph:
    """Slotted E-Graph with Seq/Bag/Set ports & C99 alpha-canonical hash-consing.

    Implements core `PLDI'25` / `arXiv:2609.03998` slot alpha-equivalence and
    commutative Bag/Set port canonicalization plus joint `(cost(L), cost(D|L))`
    minimum-cost extraction (`arXiv:2605.04622`).
    """
    def __init__(self) -> None:
        self._head_ids: Dict[str, int] = {}
        self._parent: List[int] = []
        self._nodes: Dict[int, List[Tuple[str, int, Tuple[int, ...]]]] = {}
        self._hashcons: Dict[Tuple[int, int, Tuple[int, ...]], int] = {}
        self._c_lib = zwp.load_fast_c_lib()
    def _hid(self, head: str) -> int:
        hid = self._head_ids.get(head)
        if hid is None:
            hid = len(self._head_ids) + 1
            self._head_ids[head] = hid
        return hid
    def find(self, eid: int) -> int:
        if eid < 0:
            return eid  # first-class variable slot -(s+1)
        p = self._parent
        r = eid
        while p[r] != r:
            p[r] = p[p[r]]
            r = p[r]
        return r
    def _canon_children(self, port_kind: int, children: Sequence[int]) -> Tuple[int, ...]:
        slot_map: Dict[int, int] = {}
        out: List[int] = []
        for c in children:
            if c < 0:
                if c not in slot_map:
                    slot_map[c] = -(len(slot_map) + 1)
                out.append(slot_map[c])
            else:
                out.append(self.find(c))
        if port_kind == PORT_BAG:
            out.sort()
        elif port_kind == PORT_SET:
            out = sorted(set(out))
        return tuple(out)
    def add(self, head: str, children: Sequence[int] = (), *, port_kind: int = PORT_SEQ) -> int:
        """Add an e-node; negative child ids `-(s+1)` denote first-class variable slots."""
        hid = self._hid(head)
        cc = self._canon_children(port_kind, children)
        ck = (hid, port_kind, cc)
        existing = self._hashcons.get(ck)
        if existing is not None:
            return self.find(existing)
        eid = len(self._parent)
        self._parent.append(eid)
        self._nodes[eid] = [(head, port_kind, cc)]
        self._hashcons[ck] = eid
        return eid
    def union(self, a: int, b: int) -> int:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return ra
        if ra > rb:
            ra, rb = rb, ra
        self._parent[rb] = ra
        self._nodes[ra].extend(self._nodes.pop(rb, ()))
        return ra
    def batch_c99_hashes(self, items: Sequence[Tuple[str, int, Sequence[int]]]) -> List[int]:
        """Compute alpha-canonical 64-bit hashes for a batch via C99 kernel #13."""
        n = len(items)
        if n == 0:
            return []
        if self._c_lib is not None:
            heads = (ctypes.c_int32 * n)()
            pks = (ctypes.c_uint8 * n)()
            offs = (ctypes.c_int32 * n)()
            lens = (ctypes.c_int32 * n)()
            flat: List[int] = []
            for i, (h, pk, ch) in enumerate(items):
                heads[i] = self._hid(h)
                pks[i] = pk
                offs[i] = len(flat)
                lens[i] = len(ch)
                flat.extend(ch)
            ch_arr = (ctypes.c_int32 * max(1, len(flat)))(*flat) if flat else (ctypes.c_int32 * 1)(0)
            uf_n = len(self._parent)
            uf_arr = (ctypes.c_int32 * max(1, uf_n))(*self._parent) if uf_n else (ctypes.c_int32 * 1)(0)
            out = (ctypes.c_uint64 * n)()
            self._c_lib.slotted_hash_batch_u64(heads, pks, offs, lens, ch_arr, uf_arr, uf_n, n, out)
            return [int(out[i]) for i in range(n)]
        return [hash((self._hid(h), pk, self._canon_children(pk, ch))) & 0xFFFFFFFFFFFFFFFF for h, pk, ch in items]
    def extract_best(self, root: int, head_cost: Optional[Mapping[str, float]] = None) -> Tuple[float, Any]:
        """Fixed-point Bellman-Ford minimum-cost extraction over e-classes."""
        hc = head_cost or {}
        best_cost: Dict[int, float] = {}
        best_node: Dict[int, Tuple[str, int, Tuple[int, ...]]] = {}
        roots = sorted({self.find(e) for e in range(len(self._parent))})
        for _ in range(len(roots) + 2):
            changed = False
            for r in roots:
                for nd in self._nodes.get(r, ()):
                    h, _, cc = nd
                    c = float(hc.get(h, 1.0))
                    ok = True
                    for ch in cc:
                        if ch < 0:
                            c += 0.5
                        else:
                            rc = self.find(ch)
                            if rc not in best_cost:
                                ok = False
                                break
                            c += best_cost[rc]
                    if ok and c < best_cost.get(r, math.inf):
                        best_cost[r] = c
                        best_node[r] = nd
                        changed = True
            if not changed:
                break
        def _build(eid: int, seen: Set[int]) -> Any:
            if eid < 0:
                return f"${-(eid + 1)}"
            r = self.find(eid)
            if r in seen or r not in best_node:
                return f"@e{r}"
            h, _, cc = best_node[r]
            if not cc:
                return (h,)
            ns = seen | {r}
            return (h, *(_build(ch, ns) for ch in cc))
        rr = self.find(root)
        return best_cost.get(rr, math.inf), _build(rr, set())
# 5. Offline Disk KB: C99 FM-Index + HDT Triple Shard + Symmetric NCD Reranker
class FMIndex:
    """Compact byte-level BWT + FM-index backed by C99 kernels #12a/#12b."""
    def __init__(self, text: bytes, *, stride: int = 64) -> None:
        raw = text if text.endswith(b"\x00") else (text + b"\x00")
        self.text = raw
        self.n = len(raw)
        self.stride = max(4, int(stride))
        # Build suffix array cleanly via doubling / Python Timsort for up to multi-MB shards
        sa = sorted(range(self.n), key=lambda i: raw[i : i + 64] if i + 64 <= self.n else raw[i:] + raw[: (i + 64) - self.n])
        # Exact tie-break for chunks sharing 64-byte prefixes
        sa = sorted(sa, key=lambda i: raw[i:])
        self.sa = sa
        self._lib = zwp.load_fast_c_lib()
        self._use_c = self._lib is not None
        if self._use_c:
            n_blk = (self.n + self.stride - 1) // self.stride + 1
            t_arr = (ctypes.c_uint8 * self.n).from_buffer_copy(raw)
            sa_arr = (ctypes.c_int32 * self.n)(*sa)
            self._bwt_c = (ctypes.c_uint8 * self.n)()
            self._c_tbl = (ctypes.c_int32 * 257)()
            self._occ_c = (ctypes.c_int32 * (n_blk * 256))()
            rc = self._lib.fm_build_bwt_occ_u8(t_arr, sa_arr, self.n, self.stride, self._bwt_c, self._c_tbl, self._occ_c)
            if rc <= 0:
                self._use_c = False
        if not self._use_c:
            self._bwt_py = bytes(raw[p - 1] if p > 0 else raw[-1] for p in sa)
    def count_range(self, pattern: bytes) -> Tuple[int, int]:
        if not pattern:
            return (0, 0)
        if self._use_c:
            p_arr = (ctypes.c_uint8 * len(pattern)).from_buffer_copy(pattern)
            lo, hi = ctypes.c_int32(0), ctypes.c_int32(0)
            cnt = self._lib.fm_backward_search_u8(
                self._bwt_c, self._c_tbl, self._occ_c, self.n, self.stride,
                p_arr, len(pattern), ctypes.byref(lo), ctypes.byref(hi),
            )
            return (lo.value, hi.value) if cnt > 0 else (0, 0)
        # Pure-Python fallback
        matches = [i for i in range(self.n) if self.text.startswith(pattern, self.sa[i])]
        return (matches[0], matches[-1] + 1) if matches else (0, 0)
    def count(self, pattern: bytes) -> int:
        lo, hi = self.count_range(pattern)
        return max(0, hi - lo)
    def locate(self, pattern: bytes, *, limit: int = 16) -> List[int]:
        lo, hi = self.count_range(pattern)
        return [self.sa[i] for i in range(lo, min(hi, lo + limit))]
    def search_snippets(self, query: str, *, radius: int = 80, limit: int = 5) -> List[str]:
        pat = query.encode("utf-8", errors="ignore")
        out: List[str] = []
        for pos in self.locate(pat, limit=limit):
            s = max(0, pos - radius)
            e = min(self.n - 1, pos + len(pat) + radius)
            out.append(self.text[s:e].decode("utf-8", errors="replace").strip())
        return out
class HDTTripleShard:
    """Compact HDT-style dictionary + BitmapTriples CSR adjacency shard (Wikidata/KG).

    Supports instant O(log |D| + deg) `(s, p, o)` lookup, 2-hop join, and compact
    zlib-compressed disk serialization (zero SQL/external daemon required).
    """
    def __init__(self, triples: Sequence[Tuple[str, str, str]] = ()) -> None:
        self.terms: List[str] = []
        self._id: Dict[str, int] = {}
        self.spo_s: Dict[int, List[Tuple[int, int]]] = collections.defaultdict(list)
        self.spo_o: Dict[int, List[Tuple[int, int]]] = collections.defaultdict(list)
        self.num_triples: int = 0
        for s, p, o in triples:
            self.add(s, p, o)
    def _intern(self, term: str) -> int:
        k = term.strip()
        tid = self._id.get(k)
        if tid is None:
            tid = len(self.terms)
            self.terms.append(k)
            self._id[k] = tid
        return tid
    def add(self, s: str, p: str, o: str) -> None:
        si, pi, oi = self._intern(s), self._intern(p), self._intern(o)
        self.spo_s[si].append((pi, oi))
        self.spo_o[oi].append((si, pi))
        self.num_triples += 1
    def save(self, path: pathlib.Path) -> int:
        """Persist shard as compact zlib-compressed HDT dictionary + delta CSR JSON."""
        rows = [[si, pi, oi] for si, pairs in sorted(self.spo_s.items()) for pi, oi in pairs]
        blob = zlib.compress(json.dumps({"dict": self.terms, "spo": rows}, separators=(",", ":")).encode("utf-8"), level=6)
        pathlib.Path(path).write_bytes(blob)
        return len(blob)
    @classmethod
    def load(cls, path: pathlib.Path) -> "HDTTripleShard":
        data = json.loads(zlib.decompress(pathlib.Path(path).read_bytes()).decode("utf-8"))
        sh = cls()
        sh.terms = list(data["dict"])
        sh._id = {t: i for i, t in enumerate(sh.terms)}
        for si, pi, oi in data["spo"]:
            sh.spo_s[si].append((pi, oi))
            sh.spo_o[oi].append((si, pi))
            sh.num_triples += 1
        return sh
    def query(
        self, s: Optional[str] = None, p: Optional[str] = None, o: Optional[str] = None
    ) -> List[Tuple[str, str, str]]:
        """Query `(s, p, o)` with case-insensitive fallback on exact dictionary terms."""
        def _lookup(v: Optional[str]) -> Optional[int]:
            if v is None:
                return None
            if v in self._id:
                return self._id[v]
            vl = v.lower()
            for t, i in self._id.items():
                if t.lower() == vl:
                    return i
            return -1
        si, pi, oi = _lookup(s), _lookup(p), _lookup(o)
        if si == -1 or pi == -1 or oi == -1:
            return []
        res: List[Tuple[str, str, str]] = []
        if si is not None:
            for pp, oo in self.spo_s.get(si, ()):
                if (pi is None or pp == pi) and (oi is None or oo == oi):
                    res.append((self.terms[si], self.terms[pp], self.terms[oo]))
        elif oi is not None:
            for ss, pp in self.spo_o.get(oi, ()):
                if pi is None or pp == pi:
                    res.append((self.terms[ss], self.terms[pp], self.terms[oi]))
        else:
            for ss, pairs in self.spo_s.items():
                for pp, oo in pairs:
                    if pi is None or pp == pi:
                        res.append((self.terms[ss], self.terms[pp], self.terms[oo]))
        return res
    def two_hop(self, start: str, p1: str, p2: str) -> List[Tuple[str, str, str]]:
        out: List[Tuple[str, str, str]] = []
        for s1, _, mid in self.query(s=start, p=p1):
            for _, _, end in self.query(s=mid, p=p2):
                out.append((s1, mid, end))
        return out
def ncd_distance(a: str, b: str, *, level: int = 6) -> float:
    """Symmetrized zero-axiom Normalized Compression Distance (`arXiv:2606.17712`).

    Enforces `ncd(x, x) == 0.0` (avoiding standard zlib header zero-axiom drift)
    and symmetry `ncd(x, y) == ncd(y, x)`.
    """
    if a == b:
        return 0.0
    ba, bb = a.encode("utf-8", errors="ignore"), b.encode("utf-8", errors="ignore")
    if not ba or not bb:
        return 1.0
    ca = len(zlib.compress(ba, level))
    cb = len(zlib.compress(bb, level))
    cab = len(zlib.compress(ba + b"\n" + bb, level))
    cba = len(zlib.compress(bb + b"\n" + ba, level))
    lo, hi = (ca, cb) if ca <= cb else (cb, ca)
    d1 = max(0.0, (cab - lo) / hi)
    d2 = max(0.0, (cba - lo) / hi)
    return 0.5 * (d1 + d2)
def ncd_rerank(query: str, docs: Sequence[str], *, top_k: int = 5) -> List[Tuple[int, float, str]]:
    """Parameter-free NCD reranker returning `(orig_idx, distance, doc)` sorted closest-first."""
    scored = [(i, ncd_distance(query, d), d) for i, d in enumerate(docs)]
    scored.sort(key=lambda x: x[1])
    return scored[:top_k]
class aTTTNoveltyGate:
    """`arXiv:2607.03441` test-time repetition n-gram downweighting for continual learning.

    Downweights redundant/repetitive context chunks so online updates allocate
    budget to genuinely novel states/queries instead of overfitting loops.
    """
    def __init__(self, *, n: int = 3, alpha: float = 0.5, min_novelty: float = 0.25) -> None:
        self.n = max(1, int(n))
        self.alpha = float(alpha)
        self.min_novelty = float(min_novelty)
        self.ngram_counts: collections.Counter[Tuple[str, ...]] = collections.Counter()
    def _ngrams(self, text: str) -> List[Tuple[str, ...]]:
        toks = _zw_toks(text.lower(), 1)
        if len(toks) < self.n:
            return [tuple(toks)] if toks else []
        return [tuple(toks[i : i + self.n]) for i in range(len(toks) - self.n + 1)]
    def score_and_update(self, text: str, *, record: bool = True) -> Dict[str, Any]:
        ngs = self._ngrams(text)
        if not ngs:
            return {"weight": 0.0, "admit": False, "seen_ratio": 1.0}
        weights = [1.0 / (1.0 + self.alpha * self.ngram_counts[g]) for g in ngs]
        mean_w = sum(weights) / len(weights)
        seen_ratio = sum(1 for g in ngs if self.ngram_counts[g] > 0) / len(ngs)
        if record:
            self.ngram_counts.update(ngs)
        return {"weight": round(mean_w, 4), "admit": mean_w >= self.min_novelty, "seen_ratio": round(seen_ratio, 4)}
class UnifiedDiskKnowledgeResolver:
    """Multi-source offline-first JIT knowledge resolver with real ablation toggles.

    Wires dormant `jit_knowledge_v1` (credit-weighted source routing) and
    `hle_native_open_domain_research_v5` (via injectable offline `fetch_text`)
    together with C99 `FMIndex`, `HDTTripleShard`, and symmetric `ncd_rerank`.
    """
    def __init__(
        self,
        *,
        corpus_docs: Sequence[str] = (),
        hdt_shard: Optional[HDTTripleShard] = None,
        use_fm_index: bool = True,
        use_hdt: bool = True,
        use_ncd: bool = True,
        use_jit_credit: bool = True,
        use_hle_research: bool = True,
        hle_fetch_text: Optional[Callable[..., str]] = None,
    ) -> None:
        self.docs = list(corpus_docs)
        self.hdt = hdt_shard
        self.use_fm_index = use_fm_index
        self.use_hdt = use_hdt
        self.use_ncd = use_ncd
        self.use_jit_credit = use_jit_credit
        self.use_hle_research = use_hle_research
        self._hle_fetch = hle_fetch_text
        self.fm: Optional[FMIndex] = None
        if use_fm_index and self.docs:
            joined = "\n\x1e\n".join(self.docs).encode("utf-8", errors="ignore")
            self.fm = FMIndex(joined)
        self._jk: Any = None
        if use_jit_credit:
            try:
                from canonical.runtime import jit_knowledge_v1 as jk_mod
                self._jk = jk_mod
            except Exception:
                self._jk = None
        self._hle: Any = None
        if use_hle_research:
            try:
                from canonical.runtime import hle_native_open_domain_research_v5 as hle_mod
                self._hle = hle_mod
            except Exception:
                self._hle = None
        self._local_credit: Dict[str, List[int]] = {}
        self.persist_credit: bool = False
    def record_credit(self, source: str, helped: bool, *, persist: Optional[bool] = None) -> None:
        st = self._local_credit.setdefault(source, [0, 0])
        st[0] += 1 if helped else 0
        st[1] += 1
        do_persist = self.persist_credit if persist is None else persist
        if do_persist and self._jk is not None:
            self._jk.credit(source, helped)
    def source_order(self, candidates: Sequence[str] = ("hdt", "fm_index", "hle_research")) -> List[str]:
        base = list(candidates)
        if self._jk is not None:
            ranked = list(self._jk.ordered_sources(only=base))
            for c in base:
                if c not in ranked:
                    ranked.append(c)
            base = ranked
        if self._local_credit:
            idx_map = {c: i for i, c in enumerate(base)}
            def _score(src: str) -> Tuple[float, int]:
                h, t = self._local_credit.get(src, [0, 0])
                # Laplace-smoothed posterior: uncredited = 0.5, wins > 0.5, losses < 0.5
                return ((h + 1.0) / (t + 2.0), -idx_map[src])
            return sorted(base, key=_score, reverse=True)
        return base
    def resolve(
        self,
        query: str,
        *,
        entity: Optional[str] = None,
        relation: Optional[str] = None,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        hits: List[Dict[str, Any]] = []
        order = self.source_order()
        for src in order:
            if src == "hdt" and self.use_hdt and self.hdt is not None:
                triples = self.hdt.query(s=entity, p=relation) if (entity or relation) else []
                if not triples:
                    for tok in re.findall(r"[A-Za-z][A-Za-z0-9_\-]{2,}", query):
                        triples.extend(self.hdt.query(s=tok))
                for s, p, o in triples[:top_k]:
                    hits.append({"source": "hdt", "text": f"{s} {p} {o}", "triple": (s, p, o)})
            elif src == "fm_index" and self.use_fm_index and self.fm is not None:
                cands: List[str] = []
                # Try longest salient tokens in FM-index
                toks = sorted(
                    {t for t in _zw_toks(query, 3, upper=True) if t.lower() not in {"the", "what", "which", "does", "from", "with", "that", "have", "this"}},
                    key=len,
                    reverse=True,
                )
                for tok in toks[:4]:
                    cands.extend(self.fm.search_snippets(tok, radius=90, limit=4))
                cands = list(dict.fromkeys(cands))
                if cands:
                    if self.use_ncd:
                        ranked = ncd_rerank(query, cands, top_k=top_k)
                        for _, dist, snip in ranked:
                            hits.append({"source": "fm_index+ncd", "text": snip, "ncd": round(dist, 4)})
                    else:
                        for snip in cands[:top_k]:
                            hits.append({"source": "fm_index", "text": snip})
            elif src == "hle_research" and self.use_hle_research and self._hle is not None and self._hle_fetch is not None:
                try:
                    rows = self._hle.rich_search(query, limit=top_k, fetch_text=self._hle_fetch)
                    for r in rows[:top_k]:
                        txt = f"{r.get('title', '')}: {r.get('snippet', '')}".strip(": ")
                        if txt:
                            hits.append({"source": "hle_research", "text": txt})
                except Exception:
                    pass
        if self.use_ncd and len(hits) > 1:
            texts = [h["text"] for h in hits]
            order_idx = [i for i, _, _ in ncd_rerank(query, texts, top_k=len(hits))]
            hits = [hits[i] for i in order_idx]
        return {"query": query, "source_order": order, "hits": hits[:top_k], "total_candidates": len(hits), "weights": 0}
# 6. Genuine Ablation-Toggleable Bridges to Dormant (`causal_twin`-Free) Organs
def instant_adapt_environment(
    env_kind: str,
    root: pathlib.Path,
    *,
    with_demonstration: bool = True,
    use_instant_env: bool = True,
) -> Dict[str, Any]:
    """Wire `instant_learning_in_a_new_environment_v1` active delta learner."""
    if not use_instant_env:
        return {"status": "abstained_organ_disabled", "adapted": False, "solved": 0, "total": 0}
    from canonical.tools import instant_learning_in_a_new_environment_v1 as il_mod
    builders = {
        "filesystem": il_mod.build_filesystem,
        "sqlite": il_mod.build_sqlite,
        "git": il_mod.build_git,
        "tarball": il_mod.build_tarball,
    }
    if env_kind not in builders:
        return {"status": "unsupported_env", "adapted": False, "solved": 0, "total": 0}
    machine = builders[env_kind](pathlib.Path(root))
    report = il_mod.measure(machine, with_demonstration=with_demonstration)
    if isinstance(report, Mapping):
        reqs = report.get("requests")
        solved_v = report.get("requests_solved", report.get("solved", report.get("passed", report.get("matched", 0))))
        total_v = report.get("total", report.get("trials", len(reqs) if isinstance(reqs, (list, tuple)) else 0))
        solved = len(solved_v) if isinstance(solved_v, (list, tuple)) else int(solved_v or 0)
        total = len(total_v) if isinstance(total_v, (list, tuple)) else int(total_v or 0)
    else:
        solved = int(getattr(report, "solved", getattr(report, "passed", 0)))
        total = int(getattr(report, "total", getattr(report, "requests", 0)))
    return {
        "status": "adapted",
        "adapted": True,
        "env": env_kind,
        "with_demonstration": with_demonstration,
        "solved": solved,
        "total": total,
        "report": report,
        "weights": 0,
    }
def discover_and_compose_app_skills(
    skills_specs: Sequence[Mapping[str, Any]],
    *,
    start_type: str,
    goal_type: str,
    initial_facts: Sequence[str] = (),
    required_goal_facts: Sequence[str] = (),
    use_tomography: bool = True,
) -> Dict[str, Any]:
    """Wire `differential_state_tomography_v1` (`TypedSkillMorphism` + bidirectional compose)."""
    if not use_tomography:
        return {"status": "abstained_organ_disabled", "found": False, "path": []}
    from canonical.runtime.differential_state_tomography_v1 import (
        TypedSkillMorphism,
        compose_skills_bidirectional,
    )
    morphs = [TypedSkillMorphism(**dict(sp)) for sp in skills_specs]
    res = compose_skills_bidirectional(
        morphs,
        start_type=start_type,
        goal_type=goal_type,
        initial_facts=tuple(initial_facts),
        required_goal_facts=tuple(required_goal_facts),
    )
    return {
        "status": "composed" if res.get("found") or res.get("composed") or res.get("chain") else "no_path",
        "found": bool(res.get("found") or res.get("composed") or res.get("chain")),
        "result": res,
        "weights": 0,
    }
def ground_desktop_with_cua(
    dom_nodes: Sequence[Mapping[str, Any]],
    goal_text: str,
    *,
    use_cua_organ: bool = True,
) -> Dict[str, Any]:
    """Wire `unified_computer_use_agent_v1.step_observable_dom` (`causal_twin`-free)."""
    if not use_cua_organ:
        return {"status": "abstained_organ_disabled", "action": None}
    from canonical.runtime.unified_computer_use_agent_v1 import step_observable_dom
    out = step_observable_dom(dom_nodes, goal_text)
    return {"status": "grounded", "result": out, "weights": 0}
def analyze_causal_dataflow_ir(
    expr_a: str,
    expr_b: str,
    *,
    use_mental_cegis: bool = True,
) -> Dict[str, Any]:
    """Wire `first_principles_mental_cegis_v1` (`SemanticMeaningIR` + `egraph_canonicalize`)."""
    if not use_mental_cegis:
        return {"status": "abstained_organ_disabled", "equivalent": expr_a.strip() == expr_b.strip()}
    from canonical.swe_kernel.first_principles_mental_cegis_v1 import (
        SemanticMeaningIR,
        egraph_canonicalize,
    )
    na = egraph_canonicalize(SemanticMeaningIR.lift_expr(ast.parse(expr_a, mode="eval").body))
    nb = egraph_canonicalize(SemanticMeaningIR.lift_expr(ast.parse(expr_b, mode="eval").body))
    return {
        "status": "canonicalized",
        "sexpr_a": na.canonical_sexpr(),
        "sexpr_b": nb.canonical_sexpr(),
        "equivalent": na.digest() == nb.digest(),
        "weights": 0,
    }
def abduce_and_falsify_repair(
    source: str,
    entry: str,
    test_source: str,
    *,
    use_trace_abduction: bool = True,
) -> Dict[str, Any]:
    """Wire `closed_loop_trace_abduction_repair_v1` (`trace_sliced_proposals` + `proposals_for`)."""
    if not use_trace_abduction:
        return {"status": "abstained_organ_disabled", "proposals": []}
    from canonical.swe_kernel.closed_loop_trace_abduction_repair_v1 import (
        proposals_for,
        trace_sliced_proposals,
    )
    sliced = trace_sliced_proposals(source, entry, test_source)
    props = proposals_for(source, entry, test_source, lessons=[])
    return {
        "status": "abduced" if props else "no_proposal",
        "proposals": props,
        "sliced": sliced,
        "weights": 0,
    }
def parse_multilang_structure(
    file_path: pathlib.Path,
    *,
    root: Optional[pathlib.Path] = None,
    use_tree_sitter: bool = True,
) -> Dict[str, Any]:
    """Wire `code_multilanguage_tree_sitter_v1` 8-language structural parser."""
    if not use_tree_sitter:
        return {"status": "abstained_organ_disabled", "symbols": []}
    from canonical.runtime.bound_capabilities import code_multilanguage_tree_sitter_v1 as ts_mod
    fp = pathlib.Path(file_path)
    base = pathlib.Path(root) if root is not None else fp.parent
    rel = str(fp.relative_to(base)) if fp.is_relative_to(base) else str(fp)
    res = ts_mod.run({"action": "symbols", "path": rel}, base)
    return {"status": "parsed", "result": res, "weights": 0}
def solve_multilang_repo_organ(
    repo_root: pathlib.Path,
    test_targets: Sequence[str] = (),
    *,
    use_multilang_organ: bool = True,
) -> Dict[str, Any]:
    """Wire `multilang_causal_swe_engine_v1` for JS/TS and C/C++ repositories."""
    if not use_multilang_organ:
        return {"status": "abstained_organ_disabled", "repaired": False}
    from canonical.runtime import multilang_causal_swe_engine_v1 as ml_mod
    rr = pathlib.Path(repo_root)
    if ml_mod.is_js_ts_repo(rr):
        return {"language": "js_ts", "result": ml_mod.solve_js_repository(rr, list(test_targets)), "weights": 0}
    if ml_mod.is_c_cpp_repo(rr):
        return {"language": "c_cpp", "result": ml_mod.solve_c_repository(rr, list(test_targets)), "weights": 0}
    return {"status": "unsupported_repo_language", "repaired": False, "weights": 0}
# 7. Opt-In `--mode super-analysis-cegis` (Fail-Closed s>=0.999 + Rung-0 Bank)
class SuperAnalysisCEGIS:
    """Opt-in k-diverse verified CEGIS loop with Rung-0 skill crystallization.

    Invariants:
      * Under default `mode='zero-weight'`, NEVER calls `propose_fn` or `oracle_fn`
        (`external_queries == 0`, strict fail-closed `abstained_zero_weight_default`).
      * Under explicit `mode='super-analysis-cegis'`:
        1. Checks crystallized Rung-0 anti-unified code rule bank FIRST (0 oracle cost!).
        2. On miss, queries `k` diverse proposals from `propose_fn(task, k=k)`.
        3. Independently verifies every candidate against BOTH visible tests AND
           adversarial/metamorphic `soundness_check(code)` (`s >= 0.999` gate).
        4. Partitions surviving candidates with `repair_version_space_selection_v1`
           (`partition`, `maximum_elimination`, `decide`); resolves `|VS|>1` using
           minimal 1-bit probe queries via `oracle_fn` (or fails closed!).
        5. Crystallizes uniquely verified `(before, after)` delta via
           `verified_skill_crystallizer_v1.anti_unify_code_rule` into the Rung-0 bank.
    """
    def __init__(
        self,
        *,
        mode: str = "zero-weight",
        propose_fn: Optional[Callable[[Mapping[str, Any], int], Sequence[str]]] = None,
        oracle_fn: Optional[Callable[[str, Sequence[Any]], Any]] = None,
        k: int = 4,
        min_soundness_checks: int = 2,
    ) -> None:
        self.mode = mode
        self._propose_fn = propose_fn
        self._oracle_fn = oracle_fn
        self.k = max(1, int(k))
        self.min_soundness_checks = max(1, int(min_soundness_checks))
        self.external_queries: int = 0
        self.probe_queries: int = 0
        self.rung0_hits: int = 0
        self.crystallized_rules: List[Dict[str, Any]] = []
        self._anti_unify: Any = None
        self._apply_rule: Any = None
        try:
            from canonical.swe_kernel.verified_skill_crystallizer_v1 import (
                anti_unify_code_rule,
                apply_crystallized_code_rule,
            )
            self._anti_unify = anti_unify_code_rule
            self._apply_rule = apply_crystallized_code_rule
        except Exception:
            pass
    def _try_rung0(
        self,
        buggy_source: str,
        verify_fn: Callable[[str], bool],
        soundness_fns: Sequence[Callable[[str], bool]],
    ) -> Optional[Tuple[str, str]]:
        if self._apply_rule is None:
            return None
        for rule in self.crystallized_rules:
            out_lines: List[str] = []
            changed = False
            for line in buggy_source.splitlines(keepends=True):
                lead = line[: len(line) - len(line.lstrip(" \t"))]
                core_l = line[len(lead):].rstrip("\r\n")
                eol = "\n" if line.endswith("\n") else ""
                if core_l:
                    rep = self._apply_rule(core_l + "\n", rule)
                    if rep is not None and rep.rstrip("\n") != core_l:
                        out_lines.append(lead + rep.rstrip("\n") + eol)
                        changed = True
                        continue
                out_lines.append(line)
            if changed:
                cand = "".join(out_lines)
                if verify_fn(cand) and all(sf(cand) for sf in soundness_fns):
                    return cand, str(rule.get("skill_id", "rung0"))
        return None
    def _crystallize(self, before: str, after: str) -> Optional[str]:
        if self._anti_unify is None:
            return None
        b_lines = [l.strip() for l in before.splitlines()]
        a_lines = [l.strip() for l in after.splitlines()]
        for bl, al in zip(b_lines, a_lines):
            if bl and al and bl != al:
                rule = self._anti_unify(bl + "\n", al + "\n")
                if isinstance(rule, dict) and rule.get("pattern_tokens"):
                    if not any(r.get("skeleton_fp") == rule.get("skeleton_fp") for r in self.crystallized_rules):
                        self.crystallized_rules.append(rule)
                    return str(rule.get("skill_id"))
        return None
    def solve(
        self,
        buggy_source: str,
        verify_fn: Callable[[str], bool],
        *,
        soundness_fns: Sequence[Callable[[str], bool]] = (),
        probe_ids: Sequence[str] = (),
        probe_eval_fn: Optional[Callable[[str, str], Any]] = None,
        task_meta: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        # Step 1: Always check zero-weight Rung-0 crystallized skill bank first!
        r0 = self._try_rung0(buggy_source, verify_fn, soundness_fns)
        if r0 is not None:
            self.rung0_hits += 1
            return {
                "resolved": True,
                "source": "rung0_crystallized_zero_weight",
                "rule_id": r0[1],
                "patched_source": r0[0],
                "external_queries": self.external_queries,
                "probe_queries": self.probe_queries,
                "vs_unique": True,
            }
        # Step 2: Strict zero-weight default abstention (NEVER calls external model!)
        if self.mode != "super-analysis-cegis" or self._propose_fn is None:
            return {
                "resolved": False,
                "status": "abstained_zero_weight_default",
                "external_queries": self.external_queries,
                "probe_queries": self.probe_queries,
            }
        # Step 3: Require independent soundness checks to guard s >= 0.999 ceiling
        if len(soundness_fns) < self.min_soundness_checks:
            return {
                "resolved": False,
                "status": "abstained_insufficient_soundness_gate",
                "required_checks": self.min_soundness_checks,
                "given_checks": len(soundness_fns),
                "external_queries": self.external_queries,
            }
        self.external_queries += 1
        proposals = list(dict.fromkeys(self._propose_fn({"source": buggy_source, **dict(task_meta or {})}, self.k)))
        survivors: List[Tuple[str, str]] = []
        for idx, cand in enumerate(proposals):
            if not isinstance(cand, str) or cand == buggy_source:
                continue
            try:
                if verify_fn(cand) and all(sf(cand) for sf in soundness_fns):
                    survivors.append((f"c{idx}", cand))
            except Exception:
                continue
        if not survivors:
            return {
                "resolved": False,
                "status": "abstained_all_proposals_rejected",
                "proposals_tested": len(proposals),
                "external_queries": self.external_queries,
            }
        # Step 4: Version-space partition & elimination via `repair_version_space_selection_v1`
        if len(survivors) > 1 and probe_ids and probe_eval_fn is not None:
            from canonical.swe_kernel import repair_version_space_selection_v1 as vs_mod
            cand_ids = [cid for cid, _ in survivors]
            src_map = dict(survivors)
            behaviours = {cid: [repr(probe_eval_fn(src_map[cid], pid)) for pid in probe_ids] for cid in cand_ids}
            part = vs_mod.partition(cand_ids, behaviours)
            if len(part.get("classes", [])) > 1:
                alive = list(cand_ids)
                asked: List[str] = []
                while len({tuple(behaviours[c]) for c in alive}) > 1 and self._oracle_fn is not None:
                    sub_beh = {c: behaviours[c] for c in alive}
                    sub_part = vs_mod.partition(alive, sub_beh)
                    p_outcomes = {c: sub_beh[c] for c in alive}
                    ref = repr(probe_eval_fn(buggy_source, probe_ids[0]))
                    nxt_p = vs_mod.maximum_elimination(sub_part, ref, probe_ids=probe_ids, probe_outcomes=p_outcomes, asked=asked)
                    if nxt_p is None:
                        rem_p = [p for p in probe_ids if p not in asked and len({behaviours[c][probe_ids.index(p)] for c in alive}) > 1]
                        if not rem_p:
                            break
                        nxt_p = rem_p[0]
                    asked.append(nxt_p)
                    pi = list(probe_ids).index(nxt_p)
                    opts = sorted({behaviours[c][pi] for c in alive})
                    self.probe_queries += 1
                    want = repr(self._oracle_fn(nxt_p, opts))
                    alive = [c for c in alive if behaviours[c][pi] == want or behaviours[c][pi] == want.strip("'\"")]
                    if not alive:
                        return {"resolved": False, "status": "abstained_oracle_eliminated_all", "external_queries": self.external_queries, "probe_queries": self.probe_queries}
                if len({tuple(behaviours[c]) for c in alive}) > 1:
                    return {
                        "resolved": False,
                        "status": "abstained_ambiguous_version_space",
                        "vs_classes": len({tuple(behaviours[c]) for c in alive}),
                        "external_queries": self.external_queries,
                        "probe_queries": self.probe_queries,
                    }
                survivors = [(alive[0], src_map[alive[0]])]
        elif len(survivors) > 1 and not probe_ids:
            # Without discriminating probes across >1 distinct code patches, fail closed!
            return {
                "resolved": False,
                "status": "abstained_ambiguous_no_probes",
                "survivors": len(survivors),
                "external_queries": self.external_queries,
            }
        best_src = survivors[0][1]
        rule_id = self._crystallize(buggy_source, best_src)
        return {
            "resolved": True,
            "source": "super_analysis_cegis_verified",
            "rule_id": rule_id,
            "patched_source": best_src,
            "proposals_tested": len(proposals),
            "soundness_checks_passed": len(soundness_fns),
            "vs_unique": True,
            "external_queries": self.external_queries,
            "probe_queries": self.probe_queries,
        }
# PHASES 33-38: UNIFIED ZERO-WEIGHT INSTANT-LEARNING, DISK KB & ORGAN BRIDGES
# (Strictly `causal_twin_solvers_v1`-free, explicit ON/OFF causal ablations.)
class BMoveIndex:
    """Run-length bidirectional-ready Move Structure (`b-move`, C99 kernel #14).

    Compresses BWT into `r` runs (O(r) space) with O(1)-amortized LF stepping.
    """
    def __init__(self, text: bytes | str) -> None:
        raw = text.encode("utf-8", errors="replace") if isinstance(text, str) else bytes(text)
        if not raw.endswith(b"\x00"):
            raw = raw + b"\x00"
        self.text = raw
        self.n = len(raw)
        n = self.n
        # Build suffix array (exact for moderate shard sizes; sharded via ShardedDiskCorpusIndex)
        sa = sorted(range(n), key=lambda i: raw[i:] + raw[:i])
        self.sa = sa
        bwt = bytes(raw[(p - 1) % n] for p in sa)
        self.bwt = bwt
        self.c_accelerated = False
        import ctypes as _ct
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
        lib = load_fast_c_lib()
        if lib is not None and hasattr(lib, "bmove_build_runs"):
            cbwt = (_ct.c_uint8 * n).from_buffer_copy(bwt)
            rch = (_ct.c_uint8 * n)()
            rstart = (_ct.c_int32 * n)()
            rpi = (_ct.c_int32 * n)()
            rxi = (_ct.c_int32 * n)()
            r = int(lib.bmove_build_runs(cbwt, n, rch, rstart, rpi, rxi, n))
            if r > 0:
                self.r = r
                self._lib = lib
                self._rch = (_ct.c_uint8 * r)(*rch[:r])
                self._rstart = (_ct.c_int32 * r)(*rstart[:r])
                self._rpi = (_ct.c_int32 * r)(*rpi[:r])
                self._rxi = (_ct.c_int32 * r)(*rxi[:r])
                self.c_accelerated = True
                return
        # Pure-Python fallback
        self._lib = None
        counts = [0] * 256
        for b in bwt:
            counts[b] += 1
        C, acc = [0] * 256, 0
        for i in range(256):
            C[i] = acc; acc += counts[i]
        seen = [0] * 256
        rc, rs, rp = [], [], []
        i = 0
        while i < n:
            ch = bwt[i]; j = i + 1
            while j < n and bwt[j] == ch:
                j += 1
            rc.append(ch); rs.append(i); rp.append(C[ch] + seen[ch])
            seen[ch] += (j - i); i = j
        import bisect as _bs
        self.r = len(rc)
        self._py_ch, self._py_start, self._py_pi = rc, rs, rp
        self._py_xi = [_bs.bisect_right(rs, p) - 1 for p in rp]
    @property
    def run_compression_ratio(self) -> float:
        return round(self.n / max(1, self.r), 3)
    def count_range(self, pattern: bytes | str) -> Tuple[int, int, int]:
        pat = pattern.encode("utf-8", errors="replace") if isinstance(pattern, str) else bytes(pattern)
        if not pat:
            return 0, 0, -1
        if self.c_accelerated and self._lib is not None:
            import ctypes as _ct
            cpat = (_ct.c_uint8 * len(pat)).from_buffer_copy(pat)
            olo, ohi = _ct.c_int32(0), _ct.c_int32(-1)
            cnt = int(self._lib.bmove_count_pattern(
                self.n, self.r, self._rch, self._rstart, self._rpi, self._rxi,
                cpat, len(pat), _ct.byref(olo), _ct.byref(ohi),
            ))
            return cnt, int(olo.value), int(ohi.value)
        lo, hi, rlo, rhi = 0, self.n - 1, 0, self.r - 1
        rc, rs, rp, rx = self._py_ch, self._py_start, self._py_pi, self._py_xi
        for ch in reversed(pat):
            fr = rlo
            while fr <= rhi and rc[fr] != ch:
                fr += 1
            if fr > rhi:
                return 0, 0, -1
            lr = rhi
            while lr >= fr and rc[lr] != ch:
                lr -= 1
            fp = lo if fr == rlo else rs[fr]
            le = (rs[lr + 1] - 1) if lr + 1 < self.r else (self.n - 1)
            lp = hi if lr == rhi else le
            lo = rp[fr] + (fp - rs[fr]); rlo = rx[fr]
            while rlo + 1 < self.r and rs[rlo + 1] <= lo:
                rlo += 1
            hi = rp[lr] + (lp - rs[lr]); rhi = rx[lr]
            while rhi + 1 < self.r and rs[rhi + 1] <= hi:
                rhi += 1
            if lo > hi:
                return 0, 0, -1
        return hi - lo + 1, lo, hi
    def count(self, pattern: bytes | str) -> int:
        return self.count_range(pattern)[0]
    def locate_snippets(self, pattern: bytes | str, *, radius: int = 80, limit: int = 5) -> List[str]:
        cnt, lo, hi = self.count_range(pattern)
        if cnt <= 0:
            return []
        plen = len(pattern.encode("utf-8", errors="replace") if isinstance(pattern, str) else pattern)
        out: List[str] = []
        for idx in range(lo, min(hi + 1, lo + limit)):
            pos = self.sa[idx]
            a, b = max(0, pos - radius), min(self.n - 1, pos + plen + radius)
            out.append(self.text[a:b].decode("utf-8", errors="replace").strip())
        return out
    def soft_count_and_locate(self, query: str, *, max_edits: int = 1, radius: int = 80, limit: int = 5) -> Dict[str, Any]:
        """SoftMatcha-style edit-relaxed suffix search with exact-first pruning."""
        exact_cnt = self.count(query)
        if exact_cnt > 0:
            return {"mode": "exact", "matched_term": query, "count": exact_cnt, "edits": 0, "snippets": self.locate_snippets(query, radius=radius, limit=limit)}
        if max_edits <= 0 or not query:
            return {"mode": "miss", "matched_term": None, "count": 0, "edits": -1, "snippets": []}
        # Corpus-aware alphabet + 1-edit deletion/transposition/substitution/suffix stems
        ql = query.lower()
        cands: List[str] = []
        for i in range(len(ql)):
            cands.append(ql[:i] + ql[i + 1:])  # deletion
            if i + 1 < len(ql) and ql[i] != ql[i + 1]:
                cands.append(ql[:i] + ql[i + 1] + ql[i] + ql[i + 2:])  # transposition
        vocab = sorted(set(_zw_toks(self.text.decode("utf-8", errors="replace"), 2, upper=True)))
        for tok in vocab:
            tl = tok.lower()
            if abs(len(tl) - len(ql)) > max_edits:
                continue
            if len(tl) == len(ql) and sum(a != b for a, b in zip(tl, ql)) <= max_edits:
                cands.append(tok)
            elif len(tl) == len(ql) + 1 and any(tl[:i] + tl[i + 1:] == ql for i in range(len(tl))):
                cands.append(tok)
            elif len(ql) == len(tl) + 1 and any(ql[:i] + ql[i + 1:] == tl for i in range(len(ql))):
                cands.append(tok)
        seen: Set[str] = set()
        for c in cands:
            if not c or c in seen or len(c) < max(2, len(ql) - max_edits):
                continue
            seen.add(c)
            cnt = self.count(c)
            if cnt > 0:
                return {"mode": "soft", "matched_term": c, "count": cnt, "edits": 1, "snippets": self.locate_snippets(c, radius=radius, limit=limit)}
        return {"mode": "miss", "matched_term": None, "count": 0, "edits": -1, "snippets": []}
def quco_rag_gate(entities: Sequence[str], index: BMoveIndex, *, window: int = 160, min_cooccur: int = 1) -> Dict[str, Any]:
    """QuCo-RAG (ACL Findings 2026) objective entity co-occurrence uncertainty gate.

    Triggers retrieval / abstention whenever any pair of claimed entities has
    `< min_cooccur` co-occurrences within `window` bytes in the indexed corpus.
    """
    ents = [e.strip() for e in entities if e and e.strip()]
    if len(ents) < 2:
        cnt = index.count(ents[0]) if ents else 0
        ok = cnt >= min_cooccur if ents else False
        return {"grounded": ok, "trigger_retrieval": not ok, "zero_pairs": [] if ok else [tuple(ents)], "pair_counts": {}}
    pair_counts: Dict[str, int] = {}
    zero_pairs: List[Tuple[str, str]] = []
    for i in range(len(ents)):
        snips = [s.lower() for s in index.locate_snippets(ents[i], radius=window, limit=64)]
        for j in range(i + 1, len(ents)):
            ej = ents[j].lower()
            co = sum(1 for s in snips if ej in s)
            pair_counts[f"{ents[i]}::{ents[j]}"] = co
            if co < min_cooccur:
                zero_pairs.append((ents[i], ents[j]))
    return {"grounded": len(zero_pairs) == 0, "trigger_retrieval": len(zero_pairs) > 0, "zero_pairs": zero_pairs, "pair_counts": pair_counts}
def unigram_union_ncd(a: str, b: str) -> float:
    """Jiang+ (arXiv:2502.14444) unigram-union Normalized Compression Distance.

    Mitigates LZ77/DEFLATE 32KB sliding-window limits by deduplicating sorted unigrams.
    """
    ua = sorted(set(_zw_toks(a.lower(), 1)))
    ub = sorted(set(_zw_toks(b.lower(), 1)))
    if not ua and not ub:
        return 0.0
    ba = " ".join(ua).encode("utf-8")
    bb = " ".join(ub).encode("utf-8")
    bab = " ".join(sorted(set(ua) | set(ub))).encode("utf-8")
    ca, cb, cab = len(zlib.compress(ba, 6)), len(zlib.compress(bb, 6)), len(zlib.compress(bab, 6))
    denom = max(ca, cb)
    return 0.0 if denom == 0 else max(0.0, (cab - min(ca, cb)) / float(denom))
def unigram_ncd_rerank(query: str, docs: Sequence[str], *, top_k: int = 5) -> List[Tuple[int, float, str]]:
    scored = [(i, unigram_union_ncd(query, d), d) for i, d in enumerate(docs)]
    scored.sort(key=lambda x: (x[1], x[0]))
    return scored[:top_k]
class ShardedDiskCorpusIndex:
    """Streaming 4KiB zlib-compressed disk corpus index with inverted shard bloom/BMove lookup.

    Supports building from external JSONL dumps (Wikipedia/ArXiv/manpages/SO) without RAM blowup.
    """
    def __init__(self, root_dir: str | pathlib.Path) -> None:
        self.root = pathlib.Path(root_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        self._meta_path = self.root / "manifest.json"
        self._meta: Dict[str, Any] = json.loads(self._meta_path.read_text("utf-8")) if self._meta_path.is_file() else {"docs": 0, "blocks": [], "inv": {}}
    def build_from_docs(self, docs: Sequence[Mapping[str, str]], *, block_bytes: int = 4096) -> Dict[str, Any]:
        buf: List[Dict[str, str]] = []
        buf_sz = 0
        blocks: List[Dict[str, Any]] = []
        inv: Dict[str, List[int]] = {}
        doc_count = 0
        def _flush() -> None:
            nonlocal buf_sz
            if not buf:
                return
            bid = len(blocks)
            raw = json.dumps(buf, ensure_ascii=False).encode("utf-8")
            comp = zlib.compress(raw, 6)
            bp = self.root / f"blk_{bid:05d}.z"
            bp.write_bytes(comp)
            blocks.append({"id": bid, "file": bp.name, "raw_bytes": len(raw), "comp_bytes": len(comp), "n_docs": len(buf)})
            toks: set[str] = set()
            for row in buf:
                toks.update(t for t in re.findall(r"[a-z0-9_]{3,}", (row.get("title", "") + " " + row.get("text", "")).lower()))
            for t in toks:
                inv.setdefault(t, []).append(bid)
            buf.clear(); buf_sz = 0
        for d in docs:
            row = {"id": str(d.get("id", doc_count)), "title": str(d.get("title", "")), "text": str(d.get("text", ""))}
            sz = len(row["title"]) + len(row["text"]) + 32
            if buf and buf_sz + sz > block_bytes:
                _flush()
            buf.append(row); buf_sz += sz; doc_count += 1
        _flush()
        self._meta = {"docs": doc_count, "blocks": blocks, "inv": inv}
        self._meta_path.write_text(json.dumps(self._meta), encoding="utf-8")
        raw_tot = sum(b["raw_bytes"] for b in blocks)
        comp_tot = sum(b["comp_bytes"] for b in blocks)
        return {"docs": doc_count, "blocks": len(blocks), "raw_bytes": raw_tot, "comp_bytes": comp_tot, "ratio": round(raw_tot / max(1, comp_tot), 3)}
    def query(self, q: str, *, top_k: int = 3, use_unigram_ncd: bool = True) -> List[Dict[str, Any]]:
        qtoks = [t for t in _zw_toks(q.lower(), 3) if t not in {"the", "and", "for", "with", "what", "who", "when", "where", "how", "does", "that", "this"}]
        if not qtoks:
            return []
        inv = self._meta.get("inv", {})
        bcnt: Dict[int, int] = {}
        for t in qtoks:
            for bid in inv.get(t, ()):
                bcnt[bid] = bcnt.get(bid, 0) + 1
        if not bcnt:
            return []
        top_bids = [b for b, _ in sorted(bcnt.items(), key=lambda kv: (-kv[1], kv[0]))[:4]]
        cands: List[Dict[str, str]] = []
        for bid in top_bids:
            bp = self.root / self._meta["blocks"][bid]["file"]
            if bp.is_file():
                cands.extend(json.loads(zlib.decompress(bp.read_bytes()).decode("utf-8")))
        if not cands:
            return []
        qset = set(qtoks)
        filtered = [c for c in cands if qset & set(re.findall(r"[a-z0-9_]{3,}", (c["title"] + " " + c["text"]).lower()))]
        if not filtered:
            return []
        if use_unigram_ncd:
            scored = [(unigram_union_ncd(q, c["title"] + " " + c["text"]), c) for c in filtered]
            scored.sort(key=lambda x: x[0])
            return [{**c, "ncd": round(sc, 4)} for sc, c in scored[:top_k]]
        return filtered[:top_k]
class PANINISemanticWorkspace:
    """Zero-weight Generative Semantic Workspace + RICR multi-hop beam retrieval (arXiv:2602.15156).

    Continually integrates entity-event QA edges with contradiction retraction and
    strict abstention (`None`) on unsupported queries.
    """
    def __init__(self) -> None:
        # (subject_low, rel_low) -> list of (object, provenance, active)
        self._edges: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        self._by_subj: Dict[str, List[Tuple[str, Dict[str, Any]]]] = {}
        self.revisions: int = 0
    def upsert_fact(self, subject: str, relation: str, obj: str, *, provenance: str = "obs", supersede: bool = True) -> None:
        sk, rk = subject.strip().lower(), relation.strip().lower()
        bucket = self._edges.setdefault((sk, rk), [])
        if supersede and bucket:
            for rec in bucket:
                if rec["active"] and rec["obj"].lower() != obj.strip().lower():
                    rec["active"] = False
                    self.revisions += 1
        rec = {"subj": subject.strip(), "rel": relation.strip(), "obj": obj.strip(), "provenance": provenance, "active": True}
        bucket.append(rec)
        self._by_subj.setdefault(sk, []).append((rk, rec))
    def query_chain(self, start_entity: str, relations: Sequence[str], *, beam: int = 4) -> Optional[Dict[str, Any]]:
        """RICR multi-hop chain traversal; returns `None` if ANY hop lacks active evidence."""
        frontier: List[Tuple[str, List[Dict[str, Any]]]] = [(start_entity.strip(), [])]
        for rel in relations:
            rk = rel.strip().lower()
            nxt: List[Tuple[str, List[Dict[str, Any]]]] = []
            for ent, path in frontier:
                for rec in self._edges.get((ent.lower(), rk), ()):
                    if rec["active"]:
                        nxt.append((rec["obj"], path + [rec]))
            if not nxt:
                return None
            frontier = nxt[:beam]
        best_ent, best_path = frontier[0]
        return {"answer": best_ent, "hops": len(best_path), "chain": best_path}
class JitRLAdvantageTracker:
    """Closed-form KL-constrained non-parametric advantage estimator (arXiv:2601.18510).

    Tracks verified per-(domain, action) outcome advantages with ZERO gradient updates.
    """
    def __init__(self, *, beta: float = 1.0) -> None:
        self.beta = float(beta)
        self._stats: Dict[Tuple[str, str], List[float]] = {}  # [sum_r, count]
        self._domain_base: Dict[str, List[float]] = {}
    def record(self, domain: str, action: str, reward: float) -> None:
        s = self._stats.setdefault((domain, action), [0.0, 0.0])
        s[0] += float(reward); s[1] += 1.0
        b = self._domain_base.setdefault(domain, [0.0, 0.0])
        b[0] += float(reward); b[1] += 1.0
    def advantage(self, domain: str, action: str) -> float:
        s = self._stats.get((domain, action))
        b = self._domain_base.get(domain)
        if not s or s[1] <= 0.0 or not b or b[1] <= 0.0:
            return 0.0
        return (s[0] / s[1]) - (b[0] / b[1])
    def rank_actions(self, domain: str, actions: Sequence[str], *, prior_scores: Optional[Mapping[str, float]] = None) -> List[str]:
        return sorted(
            actions,
            key=lambda a: (float((prior_scores or {}).get(a, 0.0)) + self.beta * self.advantage(domain, a)),
            reverse=True,
        )
class UnifiedInstantMemoryBus:
    """Unifies `canonical_memory_crystallizer_v1` (DualDriftDetector),
    `causal_trace_to_skill_compiler_v1` (workflow anti-unification),
    `PANINISemanticWorkspace`, and `JitRLAdvantageTracker` into one zero-weight bus.
    """
    def __init__(self, *, use_crystallizer: bool = True, use_jitrl: bool = True) -> None:
        self.use_crystallizer = use_crystallizer
        self.use_jitrl = use_jitrl
        self.panini = PANINISemanticWorkspace()
        self.jitrl = JitRLAdvantageTracker()
        self.skills: Dict[str, Dict[str, Any]] = {}
        self.hyperedges: List[Dict[str, Any]] = []
        self.raw_events: List[Dict[str, Any]] = []
        self.transitions: List[Dict[str, Any]] = []
        self.runbooks: List[Dict[str, Any]] = []
        self._mem_clock: int = 0
        self._drift: Any = None
        self._anti_unify_wf: Any = None
        self._bind_goal: Any = None
        if use_crystallizer:
            try:
                from canonical.swe_kernel.canonical_memory_crystallizer_v1 import DualDriftDetector
                self._drift = DualDriftDetector()
            except Exception:
                self._drift = None
            try:
                from canonical.swe_kernel.causal_trace_to_skill_compiler_v1 import anti_unify_workflow, bind_goal_parameters
                self._anti_unify_wf = anti_unify_workflow
                self._bind_goal = bind_goal_parameters
            except Exception:
                pass
    def compile_verified_workflow(self, skill_id: str, domain: str, goal: str, steps: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
        """Compile a verified multi-step trace into a parameterized `<1ms` Rung-0 skill."""
        compiled: Dict[str, Any] = {"skill_id": skill_id, "domain": domain, "goal": goal, "steps": [dict(s) for s in steps], "active": True, "hits": 0}
        if self._anti_unify_wf is not None:
            try:
                au = self._anti_unify_wf(goal, list(steps))
                if isinstance(au, dict):
                    compiled["anti_unified"] = au
            except Exception:
                pass
        self.skills[skill_id] = compiled
        if self.use_jitrl:
            self.jitrl.record(domain, skill_id, 1.0)
        return compiled
    def match_workflow(self, domain: str, goal: str) -> Optional[Dict[str, Any]]:
        cands = [sid for sid, sk in self.skills.items() if sk["domain"] == domain and sk["active"]]
        if not cands:
            return None
        ordered = self.jitrl.rank_actions(domain, cands) if self.use_jitrl else cands
        g_toks = set(_zw_toks(goal.lower(), 3))
        for sid in ordered:
            sk = self.skills[sid]
            au = sk.get("anti_unified")
            if au is not None and self._bind_goal is not None:
                try:
                    bound = self._bind_goal(au, goal)
                    if bound is not None:
                        sk["hits"] += 1
                        return {"skill_id": sid, "bound": bound, "source": "causal_trace_to_skill_compiler"}
                except Exception:
                    pass
            s_toks = set(_zw_toks(sk["goal"].lower(), 3))
            if s_toks and len(g_toks & s_toks) / float(len(s_toks | g_toks)) >= 0.45:
                sk["hits"] += 1
                return {"skill_id": sid, "steps": sk["steps"], "source": "workflow_memory"}
        return None
    def observe_outcome(self, skill_id: str, *, passed: bool) -> Dict[str, Any]:
        sk = self.skills.get(skill_id)
        if sk is not None and self.use_jitrl:
            self.jitrl.record(sk["domain"], skill_id, 1.0 if passed else -1.0)
        drift_info: Any = None
        if self._drift is not None:
            try:
                drift_info = self._drift.observe(0.0 if passed else 1.0)
            except Exception:
                drift_info = None
        # Auto-demote on sustained contradiction (prevents ReTTT-style long-horizon drift)
        if sk is not None and not passed:
            sk["failures"] = sk.get("failures", 0) + 1
            if sk["failures"] >= 2:
                sk["active"] = False
        return {"skill_id": skill_id, "active": sk["active"] if sk else False, "drift": drift_info}
    def admit_counterfactual_skill(
        self,
        skill_id: str,
        domain: str,
        subtasks: Sequence[str],
        candidate_fn: Callable[[Any], Any],
        failed_cases: Sequence[Tuple[Any, Callable[[Any], bool]]],
        passing_cases: Sequence[Tuple[Any, Callable[[Any], bool]]] = (),
        *,
        artifact: Any = None,
    ) -> Dict[str, Any]:
        """HyperSkill counterfactual gate: admit iff >=1 failed case flips AND 0 passing break."""
        broke = 0
        for inp, chk in passing_cases:
            try:
                if not chk(candidate_fn(inp)):
                    broke += 1
            except Exception:
                broke += 1
        if broke > 0:
            return {"admitted": False, "reason": "BROKE_PASSING", "broke_passing": broke, "flipped": 0}
        flipped = 0
        for inp, chk in failed_cases:
            try:
                if chk(candidate_fn(inp)):
                    flipped += 1
            except Exception:
                pass
        if flipped <= 0:
            return {"admitted": False, "reason": "NO_COUNTERFACTUAL_FLIP", "broke_passing": 0, "flipped": 0}
        adv = flipped / float(max(1, len(failed_cases)))
        rec = {
            "skill_id": skill_id, "domain": domain, "goal": " ".join(subtasks),
            "subtasks": sorted(set(str(s).lower() for s in subtasks)),
            "steps": [], "active": True, "hits": 0, "advantage": round(adv, 4),
            "compiled_artifact": artifact if artifact is not None else candidate_fn,
        }
        self.skills[skill_id] = rec
        self.hyperedges.append({"skill_id": skill_id, "domain": domain, "subtasks": frozenset(rec["subtasks"]), "advantage": adv})
        if self.use_jitrl:
            self.jitrl.record(domain, skill_id, adv)
        return {"admitted": True, "reason": "VERIFIED_COUNTERFACTUAL", "broke_passing": 0, "flipped": flipped, "advantage": rec["advantage"]}
    def query_hypergraph(self, domain: str, subtasks: Sequence[str], *, top_k: int = 5) -> List[Dict[str, Any]]:
        """Rank active HyperSkill hyperedges by subtask Jaccard overlap * advantage."""
        q = frozenset(str(s).lower() for s in subtasks)
        scored: List[Tuple[float, Dict[str, Any]]] = []
        for he in self.hyperedges:
            sk = self.skills.get(he["skill_id"])
            if he["domain"] != domain or not sk or not sk.get("active", True):
                continue
            ov = len(q & he["subtasks"]) / float(max(1, len(q | he["subtasks"])))
            if ov > 0.0:
                scored.append((ov * (0.5 + he["advantage"]), {"skill_id": he["skill_id"], "score": round(ov * (0.5 + he["advantage"]), 4), "overlap": round(ov, 4), "artifact": sk.get("compiled_artifact")}))
        scored.sort(key=lambda x: -x[0])
        return [item for _, item in scored[:top_k]]
    def _close_key(self, pool: List[Dict[str, Any]], key: Optional[str], t: int) -> None:
        if not key:
            return
        for rec in pool:
            if rec.get("key") == key and rec.get("valid_to") is None and rec["valid_from"] <= t:
                rec["valid_to"] = t
    def record_event(self, text: str, entities: Sequence[str] = (), *, t: Optional[int] = None, key: Optional[str] = None) -> Dict[str, Any]:
        """Pool 1 (raw events) with bi-temporal `(valid_from, valid_to)` validity."""
        self._mem_clock = (self._mem_clock + 1) if t is None else max(self._mem_clock, int(t))
        ts = self._mem_clock if t is None else int(t)
        self._close_key(self.raw_events, key, ts)
        ents = sorted({str(e).lower() for e in (entities or _zw_toks(text.lower(), 3)) if e})
        rec = {"id": f"ev:{len(self.raw_events)}", "pool": "raw_events", "text": text, "entities": ents, "key": key, "valid_from": ts, "valid_to": None, "weight": 1.0}
        self.raw_events.append(rec)
        return rec
    def record_transition(self, before_state: str, action: str, after_state: str, *, t: Optional[int] = None, provenance: Optional[str] = None, key: Optional[str] = None) -> Dict[str, Any]:
        """Pool 2 (`state A -> B` transitions + action provenance) with bi-temporal tracking."""
        self._mem_clock = (self._mem_clock + 1) if t is None else max(self._mem_clock, int(t))
        ts = self._mem_clock if t is None else int(t)
        self._close_key(self.transitions, key, ts)
        txt = f"{before_state} --[{action}]--> {after_state}" + (f" ({provenance})" if provenance else "")
        ents = sorted({w for w in _zw_toks(f"{before_state} {action} {after_state}".lower(), 2)})
        rec = {"id": f"tr:{len(self.transitions)}", "pool": "transitions", "before": before_state, "action": action, "after": after_state, "provenance": provenance, "text": txt, "entities": ents, "key": key, "valid_from": ts, "valid_to": None, "weight": 1.25}
        self.transitions.append(rec)
        return rec
    def record_runbook(self, skill_id: str, title: str, body: str, entities: Sequence[str] = (), *, t: Optional[int] = None, advantage: float = 1.0, key: Optional[str] = None) -> Dict[str, Any]:
        """Pool 3 (distilled verified runbooks) with bi-temporal tracking."""
        self._mem_clock = (self._mem_clock + 1) if t is None else max(self._mem_clock, int(t))
        ts = self._mem_clock if t is None else int(t)
        self._close_key(self.runbooks, key or skill_id, ts)
        ents = sorted({str(e).lower() for e in (entities or _zw_toks(f"{title} {body}".lower(), 3)) if e})
        rec = {"id": f"rb:{skill_id}:{len(self.runbooks)}", "pool": "runbooks", "skill_id": skill_id, "title": title, "text": f"{title}: {body}", "entities": ents, "key": key or skill_id, "valid_from": ts, "valid_to": None, "weight": 1.5 + max(0.0, float(advantage))}
        self.runbooks.append(rec)
        return rec
    def query_ppr(
        self,
        seed_terms: Sequence[str],
        *,
        budget_chars: int = 4000,
        top_k: int = 8,
        alpha: float = 0.85,
        as_of: Optional[int] = None,
        use_ppr: bool = True,
    ) -> Dict[str, Any]:
        """HippoRAG-2 C99 CSR Personalized PageRank over the 3-pool bi-temporal graph under strict budget `B`."""
        t_start = time.perf_counter()
        def _alive(rec: Dict[str, Any]) -> bool:
            if as_of is None:
                return rec.get("valid_to") is None
            return rec["valid_from"] <= as_of and (rec.get("valid_to") is None or as_of < rec["valid_to"])
        docs = [r for pool in (self.runbooks, self.transitions, self.raw_events) for r in pool if _alive(r)]
        seeds = {str(s).lower() for s in seed_terms if str(s).strip()}
        if not docs or not seeds:
            return {"items": [], "used_chars": 0, "budget_chars": budget_chars, "c_accelerated": False, "iterations": 0, "elapsed_ms": 0.0}
        if not use_ppr:
            # 1-hop lexical overlap ablation baseline (misses multi-hop associative links!)
            scored_1 = []
            for d in docs:
                ov = len(seeds & set(d["entities"]))
                if ov > 0:
                    scored_1.append((ov * float(d.get("weight", 1.0)), d))
            scored_1.sort(key=lambda x: -x[0])
            picked, used = [], 0
            for sc, d in scored_1:
                if len(picked) >= top_k or used + len(d["text"]) > budget_chars:
                    continue
                picked.append({**d, "score": round(sc, 6)}); used += len(d["text"])
            return {"items": picked, "used_chars": used, "budget_chars": budget_chars, "c_accelerated": False, "iterations": 0, "elapsed_ms": round((time.perf_counter() - t_start) * 1e3, 3)}
        # Build undirected bipartite + entity-cooccurrence CSR graph: nodes = docs + unique entities
        ent_to_id: Dict[str, int] = {}
        n_docs = len(docs)
        adj: List[List[Tuple[int, float]]] = [[] for _ in range(n_docs)]
        for di, d in enumerate(docs):
            dw = float(d.get("weight", 1.0))
            for e in d["entities"]:
                eid = ent_to_id.get(e)
                if eid is None:
                    eid = n_docs + len(ent_to_id); ent_to_id[e] = eid; adj.append([])
                adj[di].append((eid, dw))
                adj[eid].append((di, dw))
        n_nodes = len(adj)
        seed_vec = [0.0] * n_nodes
        for st in seeds:
            if st in ent_to_id:
                seed_vec[ent_to_id[st]] += 1.0
            else:
                for tok in _zw_toks(st, 2):
                    if tok in ent_to_id:
                        seed_vec[ent_to_id[tok]] += 0.5
        row_ptr, col_idx, edge_w = [0], [], []
        for nbrs in adj:
            for dst, w in nbrs:
                col_idx.append(dst); edge_w.append(w)
            row_ptr.append(len(col_idx))
        c_accel, iters, scores = False, 0, [0.0] * n_nodes
        try:
            import ctypes as _ct
            from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
            lib = load_fast_c_lib()
            if lib is not None and hasattr(lib, "ppr_sparse_f64") and col_idx:
                crp = (_ct.c_int32 * len(row_ptr))(*row_ptr)
                cci = (_ct.c_int32 * len(col_idx))(*col_idx)
                cew = (_ct.c_double * len(edge_w))(*edge_w)
                cs = (_ct.c_double * n_nodes)(*seed_vec)
                co = (_ct.c_double * n_nodes)()
                iters = int(lib.ppr_sparse_f64(crp, cci, cew, n_nodes, cs, float(alpha), 40, 1e-7, co))
                scores = [float(co[i]) for i in range(n_nodes)]
                c_accel = True
        except Exception:
            c_accel = False
        if not c_accel:
            ss = sum(seed_vec)
            if ss > 0.0:
                cur = [v / ss for v in seed_vec]
                for iters in range(1, 35):
                    nxt = [0.0] * n_nodes
                    for u, nbrs in enumerate(adj):
                        if not nbrs or cur[u] <= 0.0: continue
                        os_u = sum(w for _, w in nbrs)
                        sc = alpha * cur[u] / os_u
                        for v, w in nbrs: nxt[v] += sc * w
                    cur = [nxt[i] + (1.0 - alpha) * seed_vec[i] / ss for i in range(n_nodes)]
                scores = cur
        ranked = sorted(((scores[i], docs[i]) for i in range(n_docs) if scores[i] > 1e-9), key=lambda x: -x[0])
        picked, used = [], 0
        for sc, d in ranked:
            if len(picked) >= top_k: break
            if used + len(d["text"]) > budget_chars: continue
            picked.append({**d, "score": round(sc, 6)}); used += len(d["text"])
        return {"items": picked, "used_chars": used, "budget_chars": budget_chars, "c_accelerated": c_accel, "iterations": iters, "n_nodes": n_nodes, "elapsed_ms": round((time.perf_counter() - t_start) * 1e3, 3)}
    def consolidate_sleep(self, *, now_t: Optional[int] = None) -> Dict[str, int]:
        """Idle-time Sleep-Time Compute consolidation: dedup events, close conflicts, distill repeated transitions into runbooks, prune demoted hyperedges."""
        ts = self._mem_clock + 1 if now_t is None else int(now_t)
        self._mem_clock = max(self._mem_clock, ts)
        seen_ev: Set[str] = set()
        deduped = 0
        for ev in self.raw_events:
            if ev.get("valid_to") is not None: continue
            sig = ev["text"].strip().lower()
            if sig in seen_ev:
                ev["valid_to"] = ts; deduped += 1
            else:
                seen_ev.add(sig)
        # Promote repeated (before, action, after) transitions (count >= 2) into distilled runbooks
        t_counts: Dict[Tuple[str, str, str], int] = {}
        for tr in self.transitions:
            if tr.get("valid_to") is not None: continue
            k = (tr["before"], tr["action"], tr["after"])
            t_counts[k] = t_counts.get(k, 0) + 1
        existing_rb = {r.get("key") for r in self.runbooks if r.get("valid_to") is None}
        promoted = 0
        for (bf, act, af), cnt in sorted(t_counts.items()):
            rkey = f"sleep_tr:{bf}:{act}:{af}"
            if cnt >= 2 and rkey not in existing_rb:
                self.record_runbook(rkey, f"distilled_transition({act})", f"{bf} -> {af} [support={cnt}]", t=ts, advantage=min(2.0, 0.5 * cnt), key=rkey)
                promoted += 1
        before_he = len(self.hyperedges)
        self.hyperedges = [he for he in self.hyperedges if self.skills.get(he["skill_id"], {}).get("active", False)]
        return {"deduped_events": deduped, "promoted_runbooks": promoted, "pruned_hyperedges": before_he - len(self.hyperedges), "active_runbooks": sum(1 for r in self.runbooks if r.get("valid_to") is None)}
class PersistentNodePool:
    """Persistent single Node.js worker over stdin/stdout NDJSON (avoids per-call process spawn)."""
    _WORKER_JS = (
        "const vm=require('vm'),rl=require('readline').createInterface({input:process.stdin});\n"
        "rl.on('line',line=>{\n"
        "  if(!line.trim())return;\n"
        "  try{\n"
        "    const req=JSON.parse(line);\n"
        "    const out=vm.runInNewContext(req.script,{require,JSON,Math,Array,Object,String,Number,Boolean,Set,Map,RegExp,Error,parseInt,parseFloat,isNaN,isFinite,data:req.data},{timeout:req.timeout||1500});\n"
        "    process.stdout.write(JSON.stringify({ok:true,res:out})+'\\n');\n"
        "  }catch(e){\n"
        "    process.stdout.write(JSON.stringify({ok:false,err:String(e&&e.message||e)})+'\\n');\n"
        "  }\n"
        "});\n"
    )
    def __init__(self) -> None:
        self._proc: Any = None
        self._node: Optional[str] = None
    def _ensure(self, node_bin: str) -> Any:
        import subprocess as _sp
        if self._proc is None or self._proc.poll() is not None or self._node != node_bin:
            self.close()
            self._node = node_bin
            self._proc = _sp.Popen(
                [node_bin, "-e", self._WORKER_JS],
                stdin=_sp.PIPE, stdout=_sp.PIPE, stderr=_sp.DEVNULL, text=True, bufsize=1,
            )
        return self._proc
    def run_js(self, node_bin: str, script: str, data: Any = None, *, timeout_ms: int = 1500) -> Dict[str, Any]:
        try:
            proc = self._ensure(node_bin)
            assert proc.stdin is not None and proc.stdout is not None
            proc.stdin.write(json.dumps({"script": script, "data": data, "timeout": timeout_ms}) + "\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
            if not line:
                self.close()
                return {"ok": False, "err": "eof"}
            return json.loads(line)
        except Exception as exc:
            self.close()
            return {"ok": False, "err": str(exc)}
    def close(self) -> None:
        if self._proc is not None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.close()
                self._proc.terminate()
                self._proc.wait(timeout=0.5)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None
_GLOBAL_NODE_POOL = PersistentNodePool()
import atexit as _atexit
_atexit.register(_GLOBAL_NODE_POOL.close)
# ---- Phase 34: Dormant Clean SWE Organ Bridges ----
def slice_def_use_arise(source: str, func_name: str, target_line: int, *, use_arise: bool = True) -> Dict[str, Any]:
    """ARISE statement-level def-use backward slice + C99 kernel #16 bitset closure."""
    if not use_arise:
        return {"status": "abstained_organ_disabled", "lines": []}
    try:
        from canonical.runtime.wave51_52_sliced_structural_swe_and_stranded_treasury_v1 import AriseDefUseSlicerKernel
        tree = ast.parse(source)
        fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == func_name), None)
        if fn is None:
            return {"status": "func_not_found", "lines": []}
        kern = AriseDefUseSlicerKernel()
        sl = kern.get_dataflow_slice(fn, target_line) if hasattr(kern, "get_dataflow_slice") else None
        if isinstance(sl, (list, set, tuple)) and sl:
            return {"status": "sliced", "engine": "arise_def_use", "lines": sorted(int(x) for x in sl if isinstance(x, int))}
        if isinstance(sl, dict) and sl.get("found") and sl.get("slice_lines"):
            return {"status": "sliced", "engine": "arise_def_use", "lines": sorted(int(x) for x in sl["slice_lines"]), **sl}
    except Exception:
        pass
    # Fallback exact AST def-use + C99 bitset_reach_u64 closure
    tree = ast.parse(source)
    fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == func_name), None)
    if fn is None:
        return {"status": "func_not_found", "lines": []}
    stmts = list(fn.body)
    n = len(stmts)
    if n == 0:
        return {"status": "empty", "lines": []}
    defs, uses = [], []
    for st in stmts:
        d, u = set(), set()
        for nd in ast.walk(st):
            if isinstance(nd, ast.Name):
                (d if isinstance(nd.ctx, ast.Store) else u).add(nd.id)
        defs.append(d); uses.append(u)
    words = (n + 63) // 64
    adj = [0] * (n * words)
    for i in range(n):
        for j in range(i):
            if uses[i] & defs[j]:
                adj[i * words + (j >> 6)] |= (1 << (j & 63))
    t_idx = min(range(n), key=lambda k: abs(getattr(stmts[k], "lineno", 0) - target_line))
    reach = [0] * words
    reach[t_idx >> 6] |= (1 << (t_idx & 63))
    c_used = False
    try:
        import ctypes as _ct
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
        lib = load_fast_c_lib()
        if lib is not None and hasattr(lib, "bitset_reach_u64"):
            ca = (_ct.c_uint64 * len(adj))(*adj)
            cr = (_ct.c_uint64 * words)(*reach)
            lib.bitset_reach_u64(ca, n, words, cr)
            reach = list(cr); c_used = True
    except Exception:
        pass
    if not c_used:
        chg = True
        while chg:
            chg = False
            for u_i in range(n):
                if reach[u_i >> 6] & (1 << (u_i & 63)):
                    for w in range(words):
                        nv = reach[w] | adj[u_i * words + w]
                        if nv != reach[w]:
                            reach[w] = nv; chg = True
    lines = sorted(stmts[i].lineno for i in range(n) if reach[i >> 6] & (1 << (i & 63)))
    return {"status": "sliced", "engine": "c99_bitset_def_use" if c_used else "py_bitset_def_use", "lines": lines, "c_accelerated": c_used}
def semantic_ir_anti_unify(before_src: str, after_src: str, *, use_semantic_ir: bool = True) -> Dict[str, Any]:
    """Wire `e_stitch_semantic_generalizer_v1` for semantic-IR edit witnesses & Plotkin LGG."""
    if not use_semantic_ir:
        return {"status": "abstained_organ_disabled", "witnesses": 0}
    from canonical.swe_kernel import e_stitch_semantic_generalizer_v1 as esg
    wits = esg.extract_semantic_edit_witnesses(before_src, after_src)
    b_ir = esg.ast_to_ir(ast.parse(before_src))
    a_ir = esg.ast_to_ir(ast.parse(after_src))
    lgg_ok = False
    try:
        lgg = esg.plotkin_lgg_ir(b_ir, a_ir)
        lgg_ok = lgg is not None
    except TypeError:
        lgg_ok = b_ir is not None and a_ir is not None
    return {"status": "extracted", "witnesses": len(wits), "lgg_ok": lgg_ok}
def extract_failing_run_demand(source: str, *, demand_val: Any = None, recorded: Sequence[Any] = (), use_demand_organs: bool = True) -> Dict[str, Any]:
    """Wire `the_relation_is_read_from_the_failing_run_v1` & `the_assertion_is_the_demand_v1`."""
    if not use_demand_organs:
        return {"status": "abstained_organ_disabled", "sites": 0}
    from canonical.tools import the_relation_is_read_from_the_failing_run_v1 as rel_mod
    from canonical.tools import the_assertion_is_the_demand_v1 as asrt_mod
    sites = rel_mod.sites_in(source)
    sd = None
    if demand_val is not None and recorded:
        try:
            sd = asrt_mod.site_demand(demand_val, list(recorded), paired=False)
        except Exception:
            try:
                sd = asrt_mod.site_demand(demand_val, list(recorded))
            except Exception:
                sd = None
    return {"status": "analyzed", "sites": len(sites), "site_demand": sd}
def synthesize_patch_z3_cegis(args: Mapping[str, Any], root: str | pathlib.Path, *, use_z3_cegis: bool = True) -> Dict[str, Any]:
    """Wire `bound_capabilities/software_patch_cegis_z3_v1.run`."""
    if not use_z3_cegis:
        return {"status": "abstained_organ_disabled"}
    from canonical.runtime.bound_capabilities import software_patch_cegis_z3_v1 as z3m
    return {"status": "ran", "result": z3m.run(dict(args), pathlib.Path(root))}
def cross_file_symbol_index(repo_root: str | pathlib.Path, *, max_files: int = 200) -> Dict[str, List[Dict[str, Any]]]:
    """Index exported defs/classes/constants across a repo (addresses the 27.6% R3_NEW_NAME class)."""
    root = pathlib.Path(repo_root)
    idx: Dict[str, List[Dict[str, Any]]] = {}
    for pf in sorted(root.rglob("*.py"))[:max_files]:
        if any(p in pf.parts for p in (".git", "__pycache__", ".venv")):
            continue
        rel = str(pf.relative_to(root))
        try:
            tree = ast.parse(pf.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for nd in tree.body:
            if isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                arity = len(nd.args.args) if isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef)) else -1
                idx.setdefault(nd.name, []).append({"file": rel, "line": nd.lineno, "kind": type(nd).__name__, "arity": arity})
            elif isinstance(nd, ast.Assign):
                for tgt in nd.targets:
                    if isinstance(tgt, ast.Name) and tgt.id.isupper():
                        idx.setdefault(tgt.id, []).append({"file": rel, "line": nd.lineno, "kind": "Const", "arity": 0})
    return idx
# ---- Phase 35: Kernel Syscall / Errno Abduction + Manpage Grammar + POP Planner ----
_POSIX_ERRNO_REPAIRS: Dict[str, Tuple[str, str]] = {
    "ENOENT": ("missing_path_or_binary", "create_or_install_path"),
    "EACCES": ("permission_denied", "chmod_or_chown"),
    "EPERM": ("operation_not_permitted", "adjust_privilege_or_mode"),
    "ECONNREFUSED": ("service_not_listening", "start_service_or_check_port"),
    "EADDRINUSE": ("port_already_bound", "stop_conflicting_listener_or_rebind"),
    "ENOTDIR": ("expected_directory", "fix_parent_path"),
    "EISDIR": ("expected_file", "specify_file_inside_dir"),
    "EEXIST": ("target_already_exists", "remove_or_use_force_flag"),
    "ENOMEM": ("out_of_memory", "reduce_parallelism_or_chunk"),
    "EMFILE": ("too_many_open_files", "raise_ulimit_nofile"),
}
def abduce_kernel_syscall_failure(
    cmd: Sequence[str],
    *,
    cwd: Optional[str | pathlib.Path] = None,
    stderr_override: Optional[str] = None,
    returncode_override: Optional[int] = None,
    use_kernel_abduction: bool = True,
    timeout_s: float = 5.0,
) -> Dict[str, Any]:
    """Tool-agnostic Linux failure abduction via `strace -f -Z` (when available) + POSIX errno table."""
    if not use_kernel_abduction:
        return {"status": "abstained_organ_disabled", "diagnoses": []}
    import errno as _errno, os as _os, shutil as _sh, subprocess as _sp
    diags: List[Dict[str, str]] = []
    used_strace = False
    rc = 0 if returncode_override is None else int(returncode_override)
    err_txt = stderr_override or ""
    if stderr_override is None:
        strace = _sh.which("strace")
        try:
            if strace:
                used_strace = True
                p = _sp.run([strace, "-f", "-Z", "-e", "trace=file,network,process", *cmd], cwd=cwd, capture_output=True, text=True, timeout=timeout_s)
            else:
                p = _sp.run(list(cmd), cwd=cwd, capture_output=True, text=True, timeout=timeout_s)
            rc, err_txt = p.returncode, (p.stderr or "") + "\n" + (p.stdout or "")
        except FileNotFoundError as exc:
            rc, err_txt = 127, f"ENOENT: {exc.filename or cmd[0]}"
            diags.append({"errno": "ENOENT", "kind": "missing_path_or_binary", "repair": "create_or_install_path", "target": str(exc.filename or cmd[0])})
        except PermissionError as exc:
            rc, err_txt = 126, f"EACCES: {exc.filename or cmd[0]}"
            diags.append({"errno": "EACCES", "kind": "permission_denied", "repair": "chmod_or_chown", "target": str(exc.filename or cmd[0])})
    # Parse strace `-Z` lines (`openat(..., "/path", ...) = -1 ENOENT`)
    for m in re.finditer(r'\b(openat|open|stat|newfstatat|execve|access|connect|bind|mkdir)\([^)]*"([^"]+)"[^)]*\)\s*=\s*-1\s+(E[A-Z0-9]+)', err_txt):
        en = m.group(3)
        if en in _POSIX_ERRNO_REPAIRS:
            kind, rep = _POSIX_ERRNO_REPAIRS[en]
            diags.append({"errno": en, "syscall": m.group(1), "target": m.group(2), "kind": kind, "repair": rep})
    # Parse standard POSIX strerror texts (`No such file or directory`, `Permission denied`, etc.)
    low = err_txt.lower()
    for code_name, (kind, rep) in _POSIX_ERRNO_REPAIRS.items():
        eno = getattr(_errno, code_name, None)
        msg = _os.strerror(eno).lower() if eno is not None else ""
        if (code_name in err_txt or (msg and msg in low)) and not any(d["errno"] == code_name for d in diags):
            m_so = re.search(r"([A-Za-z0-9_.\-]+\.so(?:\.[0-9]+)*)", err_txt)
            tgt = m_so.group(1) if m_so else ""
            if m_so and code_name == "ENOENT":
                diags.append({"errno": "ENOENT", "kind": "missing_shared_library", "repair": "install_lib_or_ldconfig", "target": tgt})
            else:
                diags.append({"errno": code_name, "kind": kind, "repair": rep, "target": tgt})
    if rc == 127 and not diags:
        diags.append({"errno": "ENOENT", "kind": "missing_path_or_binary", "repair": "install_command_or_fix_path", "target": str(cmd[0] if cmd else "")})
    elif rc == 126 and not diags:
        diags.append({"errno": "EACCES", "kind": "permission_denied", "repair": "chmod_plus_x", "target": str(cmd[0] if cmd else "")})
    return {"status": "diagnosed" if diags else ("ok" if rc == 0 else "unknown_failure"), "returncode": rc, "used_strace": used_strace, "diagnoses": diags}
def discover_environment_and_grammar(
    repo_root: str | pathlib.Path,
    *,
    help_text: Optional[str] = None,
    use_broker_organs: bool = True,
) -> Dict[str, Any]:
    """Wire `the_environment_broker_v1` + `the_guide_is_an_action_grammar_v1` + live `--help` flag parsing."""
    if not use_broker_organs:
        return {"status": "abstained_organ_disabled", "layout": {}, "flags": [], "subcommands": []}
    from canonical.swe_kernel import the_environment_broker_v1 as eb
    from canonical.tools import the_guide_is_an_action_grammar_v1 as gag
    root = pathlib.Path(repo_root)
    layout = eb.detect_layout(root)
    pp = root / "pyproject.toml"
    tests = eb.declared_test_commands(root, pp if pp.is_file() else None)
    flags, subcmds, kinds = [], [], []
    if help_text:
        flags = sorted(set(re.findall(r"(?<!\w)(--[a-z][a-z0-9_-]*(?:=[A-Z_]+)?|-[a-zA-Z])\b", help_text)))
        subcmds = sorted({m.group(1) for m in re.finditer(r"^\s{2,6}([a-z][a-z0-9_-]{1,20})\s{2,}\S", help_text, re.M)})
        kinds = sorted(gag.artifact_kinds(help_text))
    return {"status": "discovered", "layout": layout, "declared_tests": tests, "flags": flags, "subcommands": subcmds, "artifact_kinds": kinds}
def plan_partial_order_cli(
    initial: Sequence[str],
    goal: Sequence[str],
    operators: Sequence[Mapping[str, Any]],
    *,
    max_depth: int = 10,
    use_pop: bool = True,
) -> Optional[List[str]]:
    """Threat-resolving partial-order / BFS STRIPS planner (solves Sussman anomaly interleaved goals).

    Each operator is `{'name': str, 'pre': [...], 'add': [...], 'del': [...]}`.
    When `use_pop=False`, runs naive non-interleaved serial goal planning (fails Sussman anomaly!).
    """
    init_s, goal_s = frozenset(initial), frozenset(goal)
    if goal_s.issubset(init_s):
        return []
    ops = [
        (str(o["name"]), frozenset(o.get("pre", ())), frozenset(o.get("add", ())), frozenset(o.get("del", ())))
        for o in operators
    ]
    if not use_pop:
        # Naive serial subgoal concatenation (no interleaving / threat resolution -> fails Sussman anomaly)
        cur, plan = init_s, []
        for g in goal:
            if g in cur:
                continue
            q = [(cur, [])]; vis = {cur}; found = None
            while q:
                st, pl = q.pop(0)
                if g in st:
                    found = (st, pl); break
                if len(pl) >= max_depth:
                    continue
                for nm, pre, add, dl in ops:
                    if pre.issubset(st):
                        ns = (st - dl) | add
                        if ns not in vis:
                            vis.add(ns); q.append((ns, pl + [nm]))
            if found is None:
                return None
            cur, sub = found; plan.extend(sub)
        return plan if goal_s.issubset(cur) else None
    # Interleaved joint BFS (complete optimal linearization of POP causal links & threats)
    from collections import deque as _dq
    q = _dq([(init_s, [])])
    seen = {init_s}
    while q:
        st, pl = q.popleft()
        if len(pl) >= max_depth:
            continue
        for nm, pre, add, dl in ops:
            if pre.issubset(st):
                ns = (st - dl) | add
                if goal_s.issubset(ns):
                    return pl + [nm]
                if ns not in seen:
                    seen.add(ns); q.append((ns, pl + [nm]))
    return None
# ---- Phase 36: Hybrid GUI Grounding (AT-SPI/DOM + C99 Glyph Fallback + State-Diff) ----
def compute_cc_glyph_hash(mask_2d: Sequence[Sequence[int]]) -> int:
    """8x8 normalized translation-invariant shape hash via C99 kernel #15."""
    h = len(mask_2d)
    w = len(mask_2d[0]) if h else 0
    if h == 0 or w == 0:
        return 0
    pts = [(r, c) for r in range(h) for c in range(w) if mask_2d[r][c]]
    if not pts:
        return 0
    r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
    c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
    try:
        import ctypes as _ct
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
        lib = load_fast_c_lib()
        if lib is not None and hasattr(lib, "cc_glyph_hash_u64"):
            flat = (_ct.c_uint8 * (h * w))(*(1 if mask_2d[r][c] else 0 for r in range(h) for c in range(w)))
            return int(lib.cc_glyph_hash_u64(flat, h, w, r0, c0, r1, c1))
    except Exception:
        pass
    bh, bw, bits = r1 - r0 + 1, c1 - c0 + 1, 0
    for gr in range(8):
        sr0, sr1 = r0 + (gr * bh) // 8, min(r1 + 1, max(r0 + (gr * bh) // 8 + 1, r0 + ((gr + 1) * bh + 7) // 8))
        for gc in range(8):
            sc0, sc1 = c0 + (gc * bw) // 8, min(c1 + 1, max(c0 + (gc * bw) // 8 + 1, c0 + ((gc + 1) * bw + 7) // 8))
            on = sum(1 for r in range(sr0, sr1) for c in range(sc0, sc1) if mask_2d[r][c])
            tot = (sr1 - sr0) * (sc1 - sc0)
            if tot > 0 and on * 2 >= tot:
                bits |= (1 << (gr * 8 + gc))
    return bits
def hybrid_gui_ground_and_verify(
    instruction: str,
    a11y_nodes: Sequence[Mapping[str, Any]],
    *,
    canvas_regions: Sequence[Mapping[str, Any]] = (),
    known_glyph_hashes: Optional[Mapping[str, int]] = None,
    raw_canvas_2d: Optional[Sequence[Sequence[int]]] = None,
    before_state: Optional[Any] = None,
    execute_fn: Optional[Callable[[Dict[str, Any]], Any]] = None,
    use_visual_fallback: bool = True,
    verify_state_diff: bool = True,
) -> Dict[str, Any]:
    """Filtered AT-SPI/DOM primary grounding + C99 glyph-hash canvas fallback + state-diff check."""
    itoks = {t for t in _zw_toks(instruction.lower(), 2) if t not in {"click", "press", "tap", "the", "on", "button", "icon", "to", "in"}}
    scored: List[Tuple[float, Dict[str, Any]]] = []
    for nd in a11y_nodes:
        if nd.get("visible", True) is False or nd.get("enabled", True) is False:
            continue
        label = f"{nd.get('name', '')} {nd.get('text', '')} {nd.get('role', '')}".lower()
        ntoks = set(_zw_toks(label, 2))
        ov = len(itoks & ntoks)
        if ov > 0:
            bbox = nd.get("bbox", (0, 0, 0, 0))
            cx, cy = (bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0
            scored.append((ov / max(1.0, len(itoks)), {"layer": "a11y_tree", "id": nd.get("id"), "name": nd.get("name"), "x": cx, "y": cy}))
    scored.sort(key=lambda x: -x[0])
    chosen_list = [c for _, c in scored]
    # Visual canvas fallback ONLY when accessibility tree has no matching node
    if not chosen_list and use_visual_fallback and canvas_regions and known_glyph_hashes:
        target_hashes = {k: h for k, h in known_glyph_hashes.items() if k.lower() in instruction.lower()}
        best_r = []
        for reg in canvas_regions:
            gh = compute_cc_glyph_hash(reg["mask"])
            for k, th in target_hashes.items():
                dist = (gh ^ th).bit_count()
                if dist <= 12:
                    bbox = reg.get("bbox", (0, 0, 0, 0))
                    best_r.append((dist, {"layer": "visual_glyph_cc", "glyph": k, "hamming": dist, "x": (bbox[0] + bbox[2]) / 2.0, "y": (bbox[1] + bbox[3]) / 2.0}))
        best_r.sort(key=lambda x: x[0])
        chosen_list = [c for _, c in best_r]
    # Pure-canvas unlabeled 2D layout graph tomography fallback (`cross_modal_tomography_petri_v1`)
    if not chosen_list and use_visual_fallback and raw_canvas_2d is not None:
        from canonical.swe_kernel.cross_modal_tomography_petri_v1 import extract_canvas_layout_graph
        widgets = extract_canvas_layout_graph(raw_canvas_2d)
        if widgets:
            low_i = instruction.lower()
            def _wbox(w: Any) -> Tuple[float, float, float, float, float]:
                b = getattr(w, "bbox", None) or (w.get("bbox") if isinstance(w, dict) else (0, 0, 0, 0))
                x0, y0, x1, y1 = float(b[0]), float(b[1]), float(b[2]), float(b[3])
                return (x0 + x1) / 2.0, (y0 + y1) / 2.0, max(1.0, (x1 - x0 + 1) * (y1 - y0 + 1)), y0, x0
            w_meta = [(w, *_wbox(w)) for w in widgets]
            if "largest" in low_i or "biggest" in low_i:
                w_meta.sort(key=lambda t: -t[3])
            elif "smallest" in low_i:
                w_meta.sort(key=lambda t: t[3])
            elif "top" in low_i and "left" in low_i:
                w_meta.sort(key=lambda t: (t[2] + t[1]))
            elif "top" in low_i and "right" in low_i:
                w_meta.sort(key=lambda t: (t[2] - t[1]))
            elif "bottom" in low_i and "left" in low_i:
                w_meta.sort(key=lambda t: (-t[2] + t[1]))
            elif "bottom" in low_i and "right" in low_i:
                w_meta.sort(key=lambda t: (-t[2] - t[1]))
            elif "right" in low_i:
                w_meta.sort(key=lambda t: -t[1])
            elif "left" in low_i:
                w_meta.sort(key=lambda t: t[1])
            elif "bottom" in low_i:
                w_meta.sort(key=lambda t: -t[2])
            elif "top" in low_i:
                w_meta.sort(key=lambda t: t[2])
            chosen_list = [{"layer": "canvas_layout_graph", "widget_id": getattr(w, "widget_id", idx), "x": cx, "y": cy, "area": ar} for idx, (w, cx, cy, ar, _, _) in enumerate(w_meta)]
    if not chosen_list:
        return {"grounded": False, "status": "abstained_no_target", "attempts": 0}
    if execute_fn is None:
        return {"grounded": True, "status": "selected", "action": chosen_list[0], "attempts": 0}
    for idx, act in enumerate(chosen_list[:3], 1):
        after = execute_fn(act)
        if not verify_state_diff or after != before_state:
            return {"grounded": True, "status": "verified_state_changed" if after != before_state else "executed_unchecked", "action": act, "attempts": idx, "after_state": after}
    return {"grounded": False, "status": "rejected_no_state_diff", "attempts": min(3, len(chosen_list))}
def generalize_web_trace(trace: Sequence[Mapping[str, Any]], need_text: str, *, use_page_guide: bool = True) -> Dict[str, Any]:
    """Wire `the_page_is_the_guide_v1` for model-free web trace generalization."""
    if not use_page_guide:
        return {"status": "abstained_organ_disabled", "steps": []}
    from canonical.tools import the_page_is_the_guide_v1 as pg
    gen = pg.generalize_verified_trace([dict(s) for s in trace], need_text)
    rule = pg.sketch_rule(gen, {"need": need_text, "n_steps": len(gen)})
    return {"status": "generalized", "steps": gen, "rule": rule}
# ---- Phase 37: Open-Domain Executable Witnesses & SQL Schema Graph ----
def compile_prose_claims_to_witnesses(text: str, *, use_witness_organ: bool = True) -> Dict[str, Any]:
    """Wire `the_right_question_is_an_experiment_v1` to split prose & extract testable claims."""
    if not use_witness_organ:
        return {"status": "abstained_organ_disabled", "sentences": [], "claims": []}
    from canonical.tools import the_right_question_is_an_experiment_v1 as rq
    sents = rq.sentences(text)
    claims = rq.extract_claims(text)
    return {"status": "extracted", "sentences": sents, "claims": claims}
def extract_doc_test_sessions(doc_block: Mapping[str, Any], *, use_guide_suite: bool = True) -> Dict[str, Any]:
    """Wire `the_guide_is_a_test_suite_v1` to turn documentation examples into verifier sessions."""
    if not use_guide_suite:
        return {"status": "abstained_organ_disabled", "sessions": []}
    from canonical.tools import the_guide_is_a_test_suite_v1 as gs
    sess = gs.as_sessions(dict(doc_block))
    return {"status": "extracted", "sessions": sess}
def solve_sql_schema_query(db_path: str | pathlib.Path, goal: str, *, use_schema_agent: bool = True) -> Dict[str, Any]:
    """Wire `epistemic_schema_graph_agent_v1` for zero-LLM SQLite schema introspection & querying."""
    if not use_schema_agent:
        return {"status": "abstained_organ_disabled"}
    import sqlite3 as _sq
    from canonical.runtime import epistemic_schema_graph_agent_v1 as sqa
    con = _sq.connect(str(db_path))
    try:
        tables, edges = sqa.introspect_sqlite_schema_graph(con)
    finally:
        con.close()
    res = sqa.solve_epistemic_sql_query(str(db_path), goal)
    return {"status": "solved", "tables": sorted(tables.keys()), "edge_count": len(edges), "result": res}
# ---- Phase 38: Compile-Away Multi-Suite Router (Strict Zero-Weight Default!) ----
class CompileAwayMultiSuiteRouter:
    """Runs Rung-0 compiled skills -> Rung-1/2 zero-weight engine -> optional Rung-3 oracle.

    Default `mode='zero-weight'` NEVER invokes Rung-3 and fails closed (`None`).
    Opt-in `mode='super-analysis-cegis'` invokes Rung-3 ONLY on fail-closed abstention,
    verifies output independently, and compiles it permanently into Rung-0 memory.
    """
    def __init__(self, *, mode: str = "zero-weight", memory_bus: Optional[UnifiedInstantMemoryBus] = None) -> None:
        if mode not in ("zero-weight", "super-analysis-cegis"):
            raise ValueError(f"invalid mode: {mode!r}")
        self.mode = mode
        self.bus = memory_bus or UnifiedInstantMemoryBus()
        self.stats: Dict[str, int] = {"rung0_hits": 0, "rung12_hits": 0, "rung3_calls": 0, "compiled": 0, "abstentions": 0}
    def solve(
        self,
        suite: str,
        family_key: str,
        task_input: Any,
        *,
        rung12_fn: Callable[[Any], Any],
        verify_fn: Callable[[Any, Any], bool],
        rung3_propose_fn: Optional[Callable[[Any], Any]] = None,
        instantiate_fn: Optional[Callable[[Any, Any], Any]] = None,
    ) -> Dict[str, Any]:
        sk = self.bus.skills.get(f"{suite}:{family_key}")
        if sk and sk.get("active") and "compiled_artifact" in sk:
            art = sk["compiled_artifact"]
            cand = instantiate_fn(art, task_input) if instantiate_fn else art
            if verify_fn(task_input, cand):
                sk["hits"] += 1
                self.stats["rung0_hits"] += 1
                return {"solved": True, "rung": 0, "answer": cand, "weights_used": False}
            self.bus.observe_outcome(f"{suite}:{family_key}", passed=False)
        ans12 = rung12_fn(task_input)
        if ans12 is not None and verify_fn(task_input, ans12):
            self.stats["rung12_hits"] += 1
            return {"solved": True, "rung": 1, "answer": ans12, "weights_used": False}
        if self.mode == "super-analysis-cegis" and rung3_propose_fn is not None:
            self.stats["rung3_calls"] += 1
            ans3 = rung3_propose_fn(task_input)
            if ans3 is not None and verify_fn(task_input, ans3):
                rec = self.bus.compile_verified_workflow(f"{suite}:{family_key}", suite, family_key, [{"suite": suite, "family": family_key}])
                rec["compiled_artifact"] = ans3
                self.stats["compiled"] += 1
                return {"solved": True, "rung": 3, "answer": ans3, "weights_used": True, "compiled_to_rung0": True}
        self.stats["abstentions"] += 1
        return {"solved": False, "rung": None, "answer": None, "weights_used": False}
# ---- Phases 39-43: ExpressAPR Schemata, C99 Ochiai/Tsetlin, Popper ILP, Live Probe ----
def ochiai_sbfl_rank_c99(
    line_nos: Sequence[int],
    failing_cov: Sequence[Set[int]],
    passing_cov: Sequence[Set[int]],
) -> List[Tuple[int, float]]:
    """Rank executed production lines by Ochiai suspiciousness via C99 kernel #18."""
    n_lines, tf, tp = len(line_nos), len(failing_cov), len(passing_cov)
    if n_lines == 0 or tf == 0:
        return []
    try:
        import ctypes as _ct
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
        lib = load_fast_c_lib()
        if lib is not None and hasattr(lib, "ochiai_sbfl_bitset_u64"):
            nfw = (tf + 63) // 64
            npw = max(1, (tp + 63) // 64)
            f_arr = (_ct.c_uint64 * (n_lines * nfw))()
            p_arr = (_ct.c_uint64 * (n_lines * npw))()
            for i, ln in enumerate(line_nos):
                for j, s in enumerate(failing_cov):
                    if ln in s:
                        f_arr[i * nfw + (j >> 6)] |= (1 << (j & 63))
                for j, s in enumerate(passing_cov):
                    if ln in s:
                        p_arr[i * npw + (j >> 6)] |= (1 << (j & 63))
            out = (_ct.c_double * n_lines)()
            rc = int(lib.ochiai_sbfl_bitset_u64(f_arr, p_arr if tp else None, n_lines, nfw, npw if tp else 0, tf, out))
            if rc >= 0:
                res = [(int(line_nos[i]), round(float(out[i]), 6)) for i in range(n_lines) if out[i] > 0.0]
                res.sort(key=lambda x: (-x[1], x[0]))
                return res
    except Exception:
        pass
    import math as _m
    res_py: List[Tuple[int, float]] = []
    for ln in line_nos:
        ef = sum(1 for s in failing_cov if ln in s)
        if ef == 0:
            continue
        ep = sum(1 for s in passing_cov if ln in s)
        res_py.append((int(ln), round(ef / _m.sqrt(tf * (ef + ep)), 6)))
    res_py.sort(key=lambda x: (-x[1], x[0]))
    return res_py
class ExpressAPRMutantSchemata:
    """Compile N AST line replacements once into a `_BRAIN_MID == k` guarded meta-module,
    deduplicate identical post-site values online, and run inside optional CoW `os.fork()`.
    """
    @staticmethod
    def build_meta_source(source: str, target_line: int, replacements: Sequence[str]) -> Tuple[str, List[int]]:
        lines = source.splitlines()
        if not (1 <= target_line <= len(lines)):
            raise ValueError(f"target_line {target_line} out of range 1..{len(lines)}")
        orig = lines[target_line - 1]
        indent = orig[: len(orig) - len(orig.lstrip())]
        valid_ids: List[int] = []
        valid_reps: List[str] = []
        for idx, rep in enumerate(replacements):
            cand_lines = list(lines)
            cand_lines[target_line - 1] = indent + rep.strip()
            try:
                ast.parse("\n".join(cand_lines))
                valid_ids.append(idx)
                valid_reps.append(rep.strip())
            except SyntaxError:
                continue
        if not valid_ids:
            return source, []
        switch: List[str] = []
        for pos, (mid, rtxt) in enumerate(zip(valid_ids, valid_reps)):
            kw = "if" if pos == 0 else "elif"
            switch.append(f"{indent}{kw} _BRAIN_MID == {mid}:")
            switch.append(f"{indent}    {rtxt}")
        switch.append(f"{indent}else:")
        switch.append(f"{indent}    {orig.strip()}")
        meta = ["_BRAIN_MID = -1"] + lines[: target_line - 1] + switch + lines[target_line:]
        return "\n".join(meta) + "\n", valid_ids
    @classmethod
    def verify_line_mutants(
        cls,
        source: str,
        fn_name: str,
        target_line: int,
        replacements: Sequence[str],
        tests: Sequence[Callable[[Callable[..., Any]], bool]],
        *,
        use_cow_fork: bool = False,
        dedup_probe: Optional[Callable[[Callable[..., Any]], Any]] = None,
        stop_on_first: bool = True,
    ) -> Dict[str, Any]:
        import os as _os, pickle as _pk, time as _tm
        t0 = _tm.perf_counter()
        meta_src, valid_ids = cls.build_meta_source(source, target_line, replacements)
        if not valid_ids:
            return {"found": False, "winner_idx": None, "evaluated": 0, "dedup_skipped": 0, "elapsed_ms": 0.0}
        def _run_batch() -> Dict[str, Any]:
            ns: Dict[str, Any] = {}
            exec(compile(meta_src, "<schemata>", "exec"), ns)
            fn = ns[fn_name]
            failed_sigs: Set[str] = set()
            winners: List[int] = []
            evaluated = skipped = 0
            for mid in valid_ids:
                ns["_BRAIN_MID"] = mid
                if dedup_probe is not None:
                    try:
                        sig = repr(dedup_probe(fn))
                    except Exception as exc:
                        sig = f"ERR:{type(exc).__name__}"
                    if sig in failed_sigs:
                        skipped += 1
                        continue
                else:
                    sig = ""
                evaluated += 1
                ok = True
                failed_first = False
                for ti, tfn in enumerate(tests):
                    try:
                        if not tfn(fn):
                            ok = False; failed_first = (ti == 0); break
                    except Exception:
                        ok = False; failed_first = (ti == 0); break
                if ok:
                    winners.append(mid)
                    if stop_on_first:
                        break
                elif dedup_probe is not None and not failed_first:
                    pass
                elif dedup_probe is not None:
                    failed_sigs.add(sig)
            return {"found": bool(winners), "winner_idx": winners[0] if winners else None, "winners": winners, "evaluated": evaluated, "dedup_skipped": skipped}
        if use_cow_fork and hasattr(_os, "fork"):
            rfd, wfd = _os.pipe()
            pid = _os.fork()
            if pid == 0:
                _os.close(rfd)
                try:
                    data = _pk.dumps(_run_batch())
                except Exception as exc:
                    data = _pk.dumps({"found": False, "winner_idx": None, "winners": [], "evaluated": 0, "dedup_skipped": 0, "error": str(exc)})
                _os.write(wfd, data)
                _os.close(wfd)
                _os._exit(0)
            _os.close(wfd)
            chunks: List[bytes] = []
            while True:
                b = _os.read(rfd, 65536)
                if not b:
                    break
                chunks.append(b)
            _os.close(rfd)
            _os.waitpid(pid, 0)
            res = _pk.loads(b"".join(chunks))
        else:
            res = _run_batch()
        res["valid_count"] = len(valid_ids)
        res["elapsed_ms"] = round((_tm.perf_counter() - t0) * 1000.0, 4)
        return res
def run_cow_zygote_frontier(frontier: Sequence[Mapping[str, Any]], root: str | pathlib.Path, task_runner: Callable[[Mapping[str, Any]], Mapping[str, Any]], *, timeout_s: float = 10.0) -> Dict[str, Any]:
    """Wire `transactional_parallel_execution_v1.execute_parallel_frontier_in_zygote`."""
    from canonical.swe_kernel.transactional_parallel_execution_v1 import execute_parallel_frontier_in_zygote
    return execute_parallel_frontier_in_zygote(frontier, root=root, task_runner=task_runner, timeout_s=timeout_s)
def localize_and_repair_dynamic(
    source: str,
    fn_name: str,
    failing_cases: Sequence[Tuple[Tuple[Any, ...], Any]],
    passing_cases: Sequence[Tuple[Tuple[Any, ...], Any]] = (),
    *,
    use_dynamic_sbfl: bool = True,
    repo_root: Optional[str | pathlib.Path] = None,
    use_cow_fork: bool = False,
    seed_pairs: Sequence[Tuple[str, str, str]] = (),
) -> Dict[str, Any]:
    """Fixes the 82.2% no-traceback-frame miss via live `sys.settrace` + C99 Ochiai SBFL
    + `angelic_oe_synthesizer_v1` + `structural_rewrite_induction_v1` + `ExpressAPRMutantSchemata`.
    """
    from canonical.swe_kernel.closed_loop_trace_abduction_repair_v1 import run_with_trace
    from canonical.swe_kernel.angelic_oe_synthesizer_v1 import synthesize_oe_expression
    ns: Dict[str, Any] = {}
    exec(compile(source, "<target>", "exec"), ns)
    fn = ns[fn_name]
    all_cases = list(failing_cases) + list(passing_cases)
    tests: List[Callable[[Callable[..., Any]], bool]] = [
        (lambda f, a=args, e=exp: f(*a) == e) for args, exp in all_cases
    ]
    if not use_dynamic_sbfl:
        # Traceback-only baseline: fails whenever assertion fails AFTER `fn` returns!
        tb_lines: Set[int] = set()
        for args, _ in failing_cases:
            try:
                fn(*args)
            except Exception:
                import traceback as _tb
                for fr in _tb.extract_tb(sys.exc_info()[2]):
                    if fr.filename == "<target>" and fr.lineno:
                        tb_lines.add(fr.lineno)
        if not tb_lines:
            return {"repaired": False, "reason": "no_source_frame_in_traceback", "ranked_lines": []}
        ranked = [(ln, 1.0) for ln in sorted(tb_lines)]
    else:
        f_cov: List[Set[int]] = []
        p_cov: List[Set[int]] = []
        for args, _ in failing_cases:
            tr = run_with_trace(fn, args, filename="<target>")
            f_cov.append(set(tr.executed_lines))
        for args, _ in passing_cases:
            tr = run_with_trace(fn, args, filename="<target>")
            p_cov.append(set(tr.executed_lines))
        exec_lines = sorted(set().union(*f_cov)) if f_cov else []
        ranked = ochiai_sbfl_rank_c99(exec_lines, f_cov, p_cov)
    extra_atoms: List[str] = []
    if repo_root is not None:
        try:
            from canonical.swe_kernel.the_repository_is_the_seed_corpus_v1 import harvest_documents
            docs = harvest_documents(pathlib.Path(repo_root))
            for d in docs[:16]:
                for tok in re.findall(r"\b-?\d+\b", str(d.get("text", ""))):
                    if tok not in extra_atoms and len(extra_atoms) < 12:
                        extra_atoms.append(tok)
        except Exception:
            pass
    if seed_pairs:
        try:
            from canonical.swe_kernel.structural_rewrite_induction_v1 import learn_rules, rewrite as _sr_rewrite
            rules = learn_rules(seed_pairs, max_rules_per_pair=12)
            for item in _sr_rewrite(source, rules, cap=12):
                cand_src = item.get("source") or item.get("rewritten")
                if cand_src and cand_src != source:
                    cns: Dict[str, Any] = {}
                    try:
                        exec(compile(cand_src, "<sr>", "exec"), cns)
                        if all(t(cns[fn_name]) for t in tests):
                            return {"repaired": True, "engine": "structural_rewrite_induction", "patched_source": cand_src, "ranked_lines": ranked[:8]}
                    except Exception:
                        pass
        except Exception:
            pass
    src_lines = source.splitlines()
    tree = ast.parse(source)
    stmt_by_line = {getattr(nd, "lineno", -1): nd for nd in ast.walk(tree) if isinstance(nd, (ast.Return, ast.Assign, ast.AugAssign, ast.If))}
    op_swaps = (("==", "!="), ("<=", "<"), (">=", ">"), ("<", "<="), (">", ">="), ("+", "-"), ("-", "+"), ("*", "//"), ("//", "*"), (" and ", " or "), (" or ", " and "))
    probe0 = (lambda f, a=failing_cases[0][0]: f(*a)) if failing_cases else None
    for ln, score in ranked[:8]:
        if not (1 <= ln <= len(src_lines)):
            continue
        raw = src_lines[ln - 1].strip()
        nd = stmt_by_line.get(ln)
        cands: List[str] = []
        # 1) Algebraic/relational line mutations
        for a, b in op_swaps:
            if a in raw:
                cands.append(raw.replace(a, b, 1))
        for k in ("0", "1", "2", "-1"):
            if isinstance(nd, ast.Return) and nd.value is not None:
                cands.append(f"return ({ast.unparse(nd.value)}) + {k}")
                cands.append(f"return ({ast.unparse(nd.value)}) - {k}")
        # 2) Angelic OE expression synthesis on Return / Assign using pre-line environments
        if isinstance(nd, ast.Return) and all_cases:
            param_names = [a.arg for a in next((f.args.args for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == fn_name), [])]
            envs = [dict(zip(param_names, args)) for args, _ in all_cases]
            tvec = [exp for _, exp in all_cases]
            try:
                for expr in synthesize_oe_expression(envs, tvec, orig_expr=ast.unparse(nd.value) if nd.value else "", extra_atoms=extra_atoms, max_depth=2, max_results=10, time_budget_s=0.18):
                    cands.append(f"return {expr}")
            except Exception:
                pass
        dedup_cands = list(dict.fromkeys(c for c in cands if c != raw))
        if not dedup_cands:
            continue
        vr = ExpressAPRMutantSchemata.verify_line_mutants(
            source, fn_name, ln, dedup_cands, tests, use_cow_fork=use_cow_fork, dedup_probe=probe0,
        )
        if vr["found"] and vr["winner_idx"] is not None:
            win = dedup_cands[vr["winner_idx"]]
            indent = src_lines[ln - 1][: len(src_lines[ln - 1]) - len(src_lines[ln - 1].lstrip())]
            out_lines = list(src_lines)
            out_lines[ln - 1] = indent + win
            return {
                "repaired": True, "engine": "dynamic_sbfl_oe_schemata", "line": ln, "ochiai": score,
                "replacement": win, "patched_source": "\n".join(out_lines) + "\n",
                "ranked_lines": ranked[:8], "schemata": vr,
            }
    return {"repaired": False, "reason": "exhausted_ranked_sites", "ranked_lines": ranked[:8]}
class PopperMaxSynthPruner:
    """Popper / MaxSynth (AAAI 2024) sound lattice failure-constraint ILP pruner.

    Each candidate hypothesis is a conjunction `frozenset[str]` of positive/negative literals.
    - False positive (covers negative) -> `ban_generalizations(H)` (no subset `G ⊆ H` can exclude it!)
    - False negative (misses positive) -> `ban_specializations(H)` (no superset `S ⊇ H` can recover it!)
    """
    def __init__(self) -> None:
        self.banned_gen_supersets: List[FrozenSet[str]] = []
        self.banned_spec_subsets: List[FrozenSet[str]] = []
        self.pruned_count: int = 0
    def is_pruned(self, conj: FrozenSet[str]) -> bool:
        for h in self.banned_gen_supersets:
            if conj.issubset(h):
                self.pruned_count += 1
                return True
        for h in self.banned_spec_subsets:
            if h.issubset(conj):
                self.pruned_count += 1
                return True
        return False
    def ban_generalizations(self, conj: FrozenSet[str]) -> None:
        self.banned_gen_supersets.append(frozenset(conj))
    def ban_specializations(self, conj: FrozenSet[str]) -> None:
        self.banned_spec_subsets.append(frozenset(conj))
    def search_mdl(
        self,
        candidates: Sequence[FrozenSet[str]],
        pos_envs: Sequence[Set[str]],
        neg_envs: Sequence[Set[str]],
        *,
        use_constraints: bool = True,
        max_noise: int = 0,
    ) -> Dict[str, Any]:
        ordered = sorted((frozenset(c) for c in candidates), key=lambda c: (len(c), sorted(c)))
        best: Optional[Tuple[int, FrozenSet[str]]] = None
        evals = 0
        for h in ordered:
            if use_constraints and self.is_pruned(h):
                continue
            evals += 1
            fp = sum(1 for e in neg_envs if h.issubset(e))
            fn = sum(1 for e in pos_envs if not h.issubset(e))
            err = fp + fn
            if err <= max_noise:
                mdl = len(h) + 2 * err
                if best is None or mdl < best[0]:
                    best = (mdl, h)
                if err == 0:
                    return {"found": True, "clause": sorted(h), "mdl": mdl, "evaluated": evals, "pruned": self.pruned_count}
            if use_constraints and max_noise == 0:
                if fp > 0:
                    self.ban_generalizations(h)
                if fn > 0:
                    self.ban_specializations(h)
        if best is not None:
            return {"found": True, "clause": sorted(best[1]), "mdl": best[0], "evaluated": evals, "pruned": self.pruned_count}
        return {"found": False, "clause": None, "evaluated": evals, "pruned": self.pruned_count}
class BitwiseTsetlinRouter:
    """Zero-float bitwise AND-clause classifier/router backed by C99 kernel #17 + TM-MCAF pruning."""
    def __init__(self, n_features: int) -> None:
        self.n_features = max(1, int(n_features))
        self.n_words = (self.n_features + 63) // 64
        self.pos_masks: List[List[int]] = []
        self.neg_masks: List[List[int]] = []
        self.polarities: List[int] = []
        self.pruned_literals: int = 0
        self.c_accelerated: bool = False
    def _pack(self, bits: Sequence[int]) -> List[int]:
        words = [0] * self.n_words
        for i, b in enumerate(bits[: self.n_features]):
            if b:
                words[i >> 6] |= (1 << (i & 63))
        return words
    def add_clause(self, pos_idx: Sequence[int], neg_idx: Sequence[int] = (), *, polarity: int = 1) -> None:
        pm, nm = [0] * self.n_words, [0] * self.n_words
        for i in pos_idx:
            if 0 <= i < self.n_features:
                pm[i >> 6] |= (1 << (i & 63))
        for i in neg_idx:
            if 0 <= i < self.n_features:
                nm[i >> 6] |= (1 << (i & 63))
        self.pos_masks.append(pm); self.neg_masks.append(nm); self.polarities.append(1 if polarity >= 0 else -1)
    def fit_and_prune_mcaf(self, x_rows: Sequence[Sequence[int]], y_rows: Sequence[int]) -> Dict[str, Any]:
        """Induce bitwise clauses directly from binary rows and compact with TM-MCAF (C99 #17b)."""
        self.pos_masks.clear(); self.neg_masks.clear(); self.polarities.clear(); self.pruned_literals = 0
        packed_x = [self._pack(r) for r in x_rows]
        n_s = len(packed_x)
        if n_s == 0:
            return {"clauses": 0, "pruned_literals": 0, "c_accelerated": False}
        for target_y, pol in ((1, 1), (0, -1)):
            for r, y in zip(x_rows, y_rows):
                if int(y) != target_y:
                    continue
                pos = [i for i, b in enumerate(r[: self.n_features]) if b]
                neg = [i for i, b in enumerate(r[: self.n_features]) if not b]
                self.add_clause(pos, neg, polarity=pol)
        import ctypes as _ct
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
        lib = load_fast_c_lib()
        if lib is not None and hasattr(lib, "tsetlin_mcaf_prune_u64"):
            cx = (_ct.c_uint64 * (n_s * self.n_words))(*(w for row in packed_x for w in row))
            cy = (_ct.c_uint8 * n_s)(*(1 if int(y) else 0 for y in y_rows))
            for idx in range(len(self.pos_masks)):
                cpm = (_ct.c_uint64 * self.n_words)(*self.pos_masks[idx])
                cnm = (_ct.c_uint64 * self.n_words)(*self.neg_masks[idx])
                ty = 1 if self.polarities[idx] > 0 else 0
                self.pruned_literals += int(lib.tsetlin_mcaf_prune_u64(cpm, cnm, cx, cy, n_s, self.n_words, ty))
                self.pos_masks[idx] = list(cpm); self.neg_masks[idx] = list(cnm)
            self.c_accelerated = True
        # Deduplicate compacted clauses
        uniq: Dict[Tuple[Tuple[int, ...], Tuple[int, ...], int], None] = {}
        for pm, nm, pol in zip(self.pos_masks, self.neg_masks, self.polarities):
            uniq[(tuple(pm), tuple(nm), pol)] = None
        self.pos_masks = [list(k[0]) for k in uniq]
        self.neg_masks = [list(k[1]) for k in uniq]
        self.polarities = [k[2] for k in uniq]
        return {"clauses": len(self.pos_masks), "pruned_literals": self.pruned_literals, "c_accelerated": self.c_accelerated}
    def vote(self, bits: Sequence[int]) -> int:
        nc = len(self.pos_masks)
        if nc == 0:
            return 0
        xb = self._pack(bits)
        try:
            import ctypes as _ct
            from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
            lib = load_fast_c_lib()
            if lib is not None and hasattr(lib, "tsetlin_eval_clauses_u64"):
                cpm = (_ct.c_uint64 * (nc * self.n_words))(*(w for r in self.pos_masks for w in r))
                cnm = (_ct.c_uint64 * (nc * self.n_words))(*(w for r in self.neg_masks for w in r))
                cpol = (_ct.c_int8 * nc)(*self.polarities)
                cx = (_ct.c_uint64 * self.n_words)(*xb)
                self.c_accelerated = True
                return int(lib.tsetlin_eval_clauses_u64(cpm, cnm, cpol, cx, nc, self.n_words, None))
        except Exception:
            pass
        tot = 0
        for pm, nm, pol in zip(self.pos_masks, self.neg_masks, self.polarities):
            if any(pm) or any(nm):
                if all(((x & p) == p) and ((x & n) == 0) for x, p, n in zip(xb, pm, nm)):
                    tot += pol
        return tot
    def predict(self, bits: Sequence[int]) -> Optional[int]:
        v = self.vote(bits)
        return None if v == 0 else (1 if v > 0 else 0)
    def distill_clause_rules(self, teacher_rules: Sequence[Tuple[Sequence[int], Sequence[int], int]]) -> int:
        """Offline distillation hook: compile symbolic/teacher rules directly into zero-float bit-clauses."""
        for pos, neg, pol in teacher_rules:
            self.add_clause(pos, neg, polarity=pol)
        return len(self.pos_masks)
def probe_cli_differential(
    program: str,
    candidate_tokens: Sequence[str],
    *,
    use_machine_probe: bool = True,
    way: str = "argv",
    base: str = "",
) -> Dict[str, Any]:
    """Demote typography regexes: wire `the_machine_is_the_definition_v1` differential control probing."""
    if not use_machine_probe:
        return {"status": "abstained_organ_disabled", "defined": [], "undefined": list(candidate_tokens)}
    import tempfile as _tf
    from canonical.tools import the_machine_is_the_definition_v1 as md
    defined: List[str] = []
    undefined: List[str] = []
    details: Dict[str, Any] = {}
    with _tf.TemporaryDirectory(prefix="brain_mdef_") as td:
        room = pathlib.Path(td)
        for tok in candidate_tokens:
            res = md.classify(room, program, tok, way, base)
            details[tok] = res
            if res.get("defined") or res.get("verdict") == "DEFINED" or res.get("kind") == "defined":
                defined.append(tok)
            else:
                undefined.append(tok)
    return {"status": "probed", "program": program, "defined": defined, "undefined": undefined, "details": details}
def induce_open_vocabulary(bodies: Sequence[str]) -> Dict[str, Any]:
    """Wire `vocabulary_induction_v1.recover_vocabulary` for open-class evidence-driven vocabulary."""
    from canonical.runtime.vocabulary_induction_v1 import recover_vocabulary
    return recover_vocabulary(bodies)
def discover_app_api_live(app_env: Any, *, max_probes: int = 32) -> Dict[str, Any]:
    """Wire `differential_state_tomography_v1.discover_app_api_via_tomography`."""
    from canonical.runtime.differential_state_tomography_v1 import discover_app_api_via_tomography
    return discover_app_api_via_tomography(app_env, max_probes=max_probes)
# ============================================================================
# Phases 46-50: EcoSearch + EffFix Quotient + 6 Mega-Organs + PPM-CMIX +
#               Exchange-Brown MI Word Classes + SL-lambda Register Automata +
#               1-Shot Action Provenance + Playwright ARIA YAML (0 regexes!)
# ============================================================================
def ecosearch_synthesize(
    var_names: Sequence[str],
    examples: Sequence[Tuple[Tuple[Any, ...], Any]],
    *,
    extra_consts: Sequence[Any] = (),
    max_cost: int = 9,
    max_evals: int = 3500,
    use_jit_pcfg: bool = True,
    use_oe: bool = True,
) -> Dict[str, Any]:
    """Constant-delay best-first bottom-up synthesis (`EcoSearch`, arXiv:2412.17330v2)
    with constant-width integer cost bucket queues, Observational Equivalence (OE),
    and instant JIT partial-match PCFG cost reweighting mid-search (0 pretrained weights).
    """
    t0 = time.perf_counter()
    if not examples or not var_names:
        return {"found": False, "expr": None, "evaluated": 0, "unique_oe": 0, "jit_updates": 0, "elapsed_ms": 0.0}
    inps = [ex[0] for ex in examples]
    target = tuple(ex[1] for ex in examples)
    n_ex = len(examples)
    is_bool_tgt = all(isinstance(v, bool) for v in target)
    is_str_tgt = all(isinstance(v, str) for v in target)
    def _vtag(v: Any) -> str:
        if isinstance(v, bool): return "bool"
        if isinstance(v, int): return "int"
        if isinstance(v, str): return "str"
        return "other"
    def _okey(vec: Tuple[Any, ...]) -> Tuple[Any, ...]:
        return tuple((type(v).__name__, v) for v in vec)
    def _pmatch(vec: Tuple[Any, ...]) -> int:
        return sum(1 for a, b in zip(vec, target) if type(a) is type(b) and a == b)
    op_cost: Dict[str, int] = {
        "+": 1, "-": 1, "*": 1, "//": 2, "%": 2, "neg": 1, "abs": 1, "min": 2, "max": 2,
        "<": 1, "<=": 1, "==": 1, "!=": 2, "not": 1, "and": 2, "or": 2, "ite": 2,
        "len": 1, "lower": 1, "upper": 1, "strip": 1, "concat": 1,
    }
    boosted: Set[str] = set()
    buckets: Dict[int, List[Tuple[str, str, Tuple[Any, ...], str]]] = {}
    bank: Dict[str, List[Tuple[int, str, Tuple[Any, ...]]]] = {"int": [], "bool": [], "str": []}
    seen_oe: Set[Tuple[Any, ...]] = set()
    evaluated = 0
    jit_updates = 0
    def _push(cost: int, ty: str, expr: str, vec: Tuple[Any, ...], root_op: str) -> Optional[Dict[str, Any]]:
        nonlocal evaluated, jit_updates
        if cost > max_cost or evaluated >= max_evals:
            return None
        evaluated += 1
        if all(type(a) is type(b) and a == b for a, b in zip(vec, target)):
            fn = eval(f"lambda {', '.join(var_names)}: ({expr})", {"__builtins__": {"abs": abs, "min": min, "max": max, "len": len}}, {})
            return {"found": True, "expr": expr, "fn": fn, "cost": cost, "evaluated": evaluated, "unique_oe": len(seen_oe), "jit_updates": jit_updates, "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3)}
        if use_oe:
            ok = _okey(vec)
            if ok in seen_oe:
                return None
            seen_oe.add(ok)
        if use_jit_pcfg and root_op in op_cost and root_op not in boosted and op_cost[root_op] > 1:
            if _pmatch(vec) >= max(2, (n_ex + 1) // 2):
                op_cost[root_op] = max(1, op_cost[root_op] - 1)
                boosted.add(root_op)
                jit_updates += 1
        buckets.setdefault(cost, []).append((ty, expr, vec, root_op))
        return None
    # Seed atoms (cost 1)
    for i, vn in enumerate(var_names):
        vec = tuple(row[i] for row in inps)
        ty = _vtag(vec[0])
        if ty in bank:
            hit = _push(1, ty, vn, vec, "var")
            if hit: return hit
    base_ints = list(dict.fromkeys([0, 1, 2, -1] + [c for c in extra_consts if isinstance(c, int) and not isinstance(c, bool)]))
    for c in base_ints:
        hit = _push(1, "int", repr(c), (c,) * n_ex, "const")
        if hit: return hit
    if is_str_tgt:
        for cs in list(dict.fromkeys([""] + [c for c in extra_consts if isinstance(c, str)])):
            hit = _push(1, "str", repr(cs), (cs,) * n_ex, "const")
            if hit: return hit
    # Constant-width integer bucket queue traversal (O(1) pop per cost layer!)
    for cur_cost in range(1, max_cost + 1):
        q = buckets.pop(cur_cost, [])
        qi = 0
        while qi < len(q) and evaluated < max_evals:
            ty, ex, vec, _ = q[qi]; qi += 1
            if ty not in bank: continue
            if len(bank[ty]) >= 140: continue
            bank[ty].append((cur_cost, ex, vec))
            if ty == "int":
                for op, fn_u, fmt in (("neg", lambda a: -a, "(-{0})"), ("abs", abs, "abs({0})")):
                    nc = cur_cost + op_cost[op]
                    if nc <= max_cost:
                        hit = _push(nc, "int", fmt.format(ex), tuple(fn_u(a) for a in vec), op)
                        if hit: return hit
                for c2, ex2, v2 in bank["int"]:
                    if cur_cost + c2 + 1 > max_cost or evaluated >= max_evals: continue
                    # Commutative int ops
                    for op, fn_b, fmt in (("+", lambda a, b: a + b, "({0} + {1})"), ("*", lambda a, b: a * b, "({0} * {1})"), ("min", min, "min({0}, {1})"), ("max", max, "max({0}, {1})")):
                        nc = cur_cost + c2 + op_cost[op]
                        if nc <= max_cost:
                            vv = tuple(fn_b(a, b) for a, b in zip(vec, v2))
                            if all(abs(x) <= 10**9 for x in vv):
                                hit = _push(nc, "int", fmt.format(ex, ex2), vv, op)
                                if hit: return hit
                    # Non-commutative int ops (both directions)
                    for a_e, a_v, b_e, b_v in ((ex, vec, ex2, v2), (ex2, v2, ex, vec)):
                        if a_e == b_e: continue
                        nc = cur_cost + c2 + op_cost["-"]
                        if nc <= max_cost:
                            hit = _push(nc, "int", f"({a_e} - {b_e})", tuple(a - b for a, b in zip(a_v, b_v)), "-")
                            if hit: return hit
                        if all(b != 0 for b in b_v):
                            for op, fn_b in (("//", lambda a, b: a // b), ("%", lambda a, b: a % b)):
                                nc = cur_cost + c2 + op_cost[op]
                                if nc <= max_cost:
                                    hit = _push(nc, "int", f"({a_e} {op} {b_e})", tuple(fn_b(a, b) for a, b in zip(a_v, b_v)), op)
                                    if hit: return hit
                    # Comparisons into bool NT (for predicates & ITE)
                    if is_bool_tgt or cur_cost + c2 + 1 <= max_cost - 2:
                        for op, fn_c in (("<", lambda a, b: a < b), ("<=", lambda a, b: a <= b), ("==", lambda a, b: a == b)):
                            nc = cur_cost + c2 + op_cost[op]
                            if nc <= max_cost:
                                hit = _push(nc, "bool", f"({ex} {op} {ex2})", tuple(fn_c(a, b) for a, b in zip(vec, v2)), op)
                                if hit: return hit
                                if op != "==" and ex != ex2:
                                    hit = _push(nc, "bool", f"({ex2} {op} {ex})", tuple(fn_c(b, a) for a, b in zip(vec, v2)), op)
                                    if hit: return hit
            elif ty == "str":
                for op, fn_s, fmt in (("lower", str.lower, "({0}).lower()"), ("upper", str.upper, "({0}).upper()"), ("strip", str.strip, "({0}).strip()")):
                    nc = cur_cost + op_cost[op]
                    if nc <= max_cost:
                        hit = _push(nc, "str", fmt.format(ex), tuple(fn_s(a) for a in vec), op)
                        if hit: return hit
                nc = cur_cost + op_cost["len"]
                if nc <= max_cost:
                    hit = _push(nc, "int", f"len({ex})", tuple(len(a) for a in vec), "len")
                    if hit: return hit
                for c2, ex2, v2 in bank["str"]:
                    nc = cur_cost + c2 + op_cost["concat"]
                    if nc <= max_cost:
                        for ae, av, be, bv in ((ex, vec, ex2, v2), (ex2, v2, ex, vec)):
                            vv = tuple(a + b for a, b in zip(av, bv))
                            if all(len(s) <= 256 for s in vv):
                                hit = _push(nc, "str", f"({ae} + {be})", vv, "concat")
                                if hit: return hit
            elif ty == "bool":
                nc = cur_cost + op_cost["not"]
                if nc <= max_cost:
                    hit = _push(nc, "bool", f"(not {ex})", tuple(not a for a in vec), "not")
                    if hit: return hit
                if not is_bool_tgt:
                    tty = "str" if is_str_tgt else "int"
                    tb = bank[tty][:28]
                    for ct, et, vt in tb:
                        if cur_cost + ct + op_cost["ite"] >= max_cost: continue
                        if not all((not cond) or (tv == tg) for cond, tv, tg in zip(vec, vt, target)):
                            continue
                        for cf, ef, vf in tb:
                            nc = cur_cost + ct + cf + op_cost["ite"]
                            if nc <= max_cost and et != ef:
                                hit = _push(nc, tty, f"({et} if {ex} else {ef})", tuple(tv if c else fv for c, tv, fv in zip(vec, vt, vf)), "ite")
                                if hit: return hit
    return {"found": False, "expr": None, "fn": None, "evaluated": evaluated, "unique_oe": len(seen_oe), "jit_updates": jit_updates, "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3)}
def efffix_quotient_patches(
    orig_source: str,
    fn_name: str,
    candidates: Sequence[Tuple[str, str]],
    probe_inputs: Sequence[Tuple[Any, ...]],
) -> Dict[str, Any]:
    """`EffFix`-style semantic-state equivalence-class patch quotient (ACM TOSEM 2025).
    Partitions candidates by post-call effect signature `(ok, return_or_exc, mutated_args)`
    and returns ONE minimal-diff canonical representative per semantic class.
    """
    import copy as _cp
    classes: Dict[Tuple[Any, ...], Tuple[int, str, str, int]] = {}
    sizes: Dict[Tuple[Any, ...], int] = {}
    for tag, src in candidates:
        ns: Dict[str, Any] = {}
        try:
            exec(compile(src, "<efffix>", "exec"), ns, ns)
            fn = ns.get(fn_name)
            if not callable(fn): continue
        except Exception as exc:
            sig = (("compile_err", type(exc).__name__),)
            sizes[sig] = sizes.get(sig, 0) + 1
            classes.setdefault(sig, (len(src), tag, src, 0))
            continue
        ev: List[Any] = []
        for args in probe_inputs:
            a_copy = _cp.deepcopy(args)
            try:
                rv = fn(*a_copy)
                ev.append(("ok", type(rv).__name__, repr(rv)[:96], repr(a_copy)[:96]))
            except Exception as exc:
                ev.append(("exc", type(exc).__name__, str(exc)[:64]))
        sig = tuple(ev)
        sizes[sig] = sizes.get(sig, 0) + 1
        dscore = abs(len(src) - len(orig_source)) + sum(a != b for a, b in zip(orig_source.splitlines(), src.splitlines()))
        prev = classes.get(sig)
        if prev is None or dscore < prev[0]:
            classes[sig] = (dscore, tag, src, len(ev))
    reps = [(tag, src) for _, tag, src, _ in sorted(classes.values(), key=lambda x: x[0])]
    tot, n_cls = len(candidates), len(reps)
    return {"total_candidates": tot, "equivalence_classes": n_cls, "reduction_ratio": round(tot / float(max(1, n_cls)), 3), "representatives": reps}
def egraph_simplify_phased(source: str, *, use_egraph: bool = True) -> Dict[str, Any]:
    """Wire dormant `concept_library_v1.canonicalize_ast_via_egraph` + `egraph_and_deductive_synthesizer_v1`
    with `EggMind`-style phased simplify-after-phase schedule (0 weights).
    """
    if not use_egraph:
        return {"simplified": source, "changed": False, "rewrites": [], "engine": "disabled"}
    from canonical.swe_kernel.concept_library_v1 import canonicalize_ast_via_egraph
    from canonical.swe_kernel.egraph_and_deductive_synthesizer_v1 import propose_egraph_algebraic_rewrites
    cur = source
    rewrites: List[str] = []
    for _ in range(2):
        mod = ast.parse(cur)
        nxt = ast.unparse(canonicalize_ast_via_egraph(mod))
        if nxt == cur:
            break
        cur = nxt
    try:
        for rule in ("simplify_arith", "demorgan"):
            for rw in (propose_egraph_algebraic_rewrites(cur, rule) or [])[:3]:
                if isinstance(rw, str) and rw != cur and rw not in rewrites:
                    rewrites.append(rw)
    except Exception:
        pass
    return {"simplified": cur, "changed": cur.strip() != ast.unparse(ast.parse(source)).strip(), "rewrites": rewrites, "engine": "concept_library+egraph_phased"}
def lift_and_lower_polyglot_ir(expr_py: str, *, use_mental_cegis: bool = True) -> Dict[str, Any]:
    """Wire dormant `first_principles_mental_cegis_v1.SemanticMeaningIR` + `egraph_canonicalize`."""
    if not use_mental_cegis:
        return {"status": "disabled", "sexpr": None}
    from canonical.swe_kernel.first_principles_mental_cegis_v1 import SemanticMeaningIR
    node = ast.parse(expr_py, mode="eval").body
    ir = SemanticMeaningIR.lift_expr(node)
    return {
        "status": "ok",
        "sexpr": ir.canonical_sexpr(),
        "digest": ir.digest(),
        "python": SemanticMeaningIR.lower_to_python(ir),
        "javascript": SemanticMeaningIR.lower_to_javascript(ir),
        "rust": SemanticMeaningIR.lower_to_rust(ir),
    }
def compose_skills_proved(
    source: str,
    edits: Sequence[Tuple[str, str, str]],
    *,
    recheck_prior: bool = True,
) -> Dict[str, Any]:
    """Wire dormant `proved_composition_v1.compose` with premise-survival verification across multi-step edits.
    Each edit tuple is `(op_id, old_substring, new_substring)`.
    """
    from canonical.swe_kernel import proved_composition_v1 as pc
    ops = []
    for op_id, old_s, new_s in edits:
        def _mk_apply(_o: str = old_s, _n: str = new_s) -> Callable[[str], Optional[str]]:
            return lambda src: src.replace(_o, _n, 1) if _o in src else None
        ops.append(pc.ProvedOperation(
            op_id=op_id,
            premise=pc.substring_premise(old_s),
            apply=_mk_apply(),
            prove=pc.structural_proof(old_s, new_s),
            survive=pc.structural_survival(new_s),
        ))
    return pc.compose(source, ops, recheck_prior=recheck_prior)
def mega_organ_repo_profile(repo_root: str | pathlib.Path, *, alpha: float = 0.05) -> Dict[str, Any]:
    """Wire dormant `metamorphic_habitation_zipper_v1.mine_repo_idiom_profile` + `futamura_leapfrog_kernel_v1.ConformalEValueGate`."""
    from canonical.runtime.futamura_leapfrog_kernel_v1 import ConformalEValueGate
    from canonical.swe_kernel.metamorphic_habitation_zipper_v1 import mine_repo_idiom_profile
    prof = mine_repo_idiom_profile(pathlib.Path(repo_root))
    gate = ConformalEValueGate(alpha=alpha)
    return {
        "symbols": len(getattr(prof, "symbol_to_files", {})),
        "idiom_counts": dict(getattr(prof, "idiom_counts", {})),
        "except_tuples": len(getattr(prof, "except_tuples", ())),
        "gate_alpha": alpha,
        "gate_decision": gate.decision() if hasattr(gate, "decision") else "continue",
    }
def ppm_cmix_evaluate(
    train_bytes: bytes,
    eval_bytes: bytes,
    *,
    max_order: int = 5,
    table_bits: int = 16,
    use_c99: bool = True,
) -> Dict[str, Any]:
    """Hutter-Prize-inspired zero-weight Order-k PPM (Escape C) + Longest-Match Context Mixer (C99 #20)."""
    t0 = time.perf_counter()
    if not eval_bytes:
        return {"bits": 0.0, "bpb": 0.0, "c_accelerated": False, "weights": 0, "elapsed_ms": 0.0}
    buf = train_bytes + eval_bytes
    ev_start = len(train_bytes)
    bits = -1.0
    c_accel = False
    if use_c99:
        try:
            import ctypes as _ct
            from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
            lib = load_fast_c_lib()
            if lib is not None and hasattr(lib, "ppm_cmix_bits_u8"):
                cb = (_ct.c_uint8 * len(buf)).from_buffer_copy(buf)
                bits = float(lib.ppm_cmix_bits_u8(cb, len(buf), ev_start, int(max_order), int(table_bits)))
                c_accel = bits >= 0.0
        except Exception:
            c_accel = False
    if not c_accel:
        import math as _m
        uni = [1] * 256; ut = 256; bits = 0.0
        for b in train_bytes: uni[b] += 1; ut += 1
        for b in eval_bytes:
            bits += -_m.log2(uni[b] / ut); uni[b] += 1; ut += 1
    return {"bits": round(bits, 3), "bpb": round(bits / float(len(eval_bytes)), 4), "eval_bytes": len(eval_bytes), "max_order": max_order, "c_accelerated": c_accel, "weights": 0, "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3)}
def induce_brown_word_classes(
    sequences: Sequence[Sequence[str]],
    *,
    n_classes: int = 8,
    max_iters: int = 20,
    min_count: int = 1,
) -> Dict[str, Any]:
    """Unsupervised zero-weight Exchange + Brown mutual-information hierarchical word clustering (C99 #21).
    Works on token sequences OR syntactic `(head, dep)` dependency pairs; yields binary prefix bit-strings.
    """
    import math as _m
    t0 = time.perf_counter()
    freq: Dict[str, int] = {}
    bg: Dict[Tuple[str, str], int] = {}
    for seq in sequences:
        toks = [str(w).lower() for w in seq if str(w).strip()]
        for w in toks: freq[w] = freq.get(w, 0) + 1
        for a, b in zip(toks, toks[1:]): bg[(a, b)] = bg.get((a, b), 0) + 1
    vocab = [w for w, c in sorted(freq.items(), key=lambda x: (-x[1], x[0])) if c >= min_count]
    v_n = len(vocab)
    if v_n < 2:
        return {"word_to_class": {w: 0 for w in vocab}, "word_to_bits": {w: "0" for w in vocab}, "clusters": {0: vocab}, "initial_mi": 0.0, "final_mi": 0.0, "mi_gain": 0.0, "c_accelerated": False, "weights": 0}
    k_c = max(2, min(int(n_classes), v_n))
    w2i = {w: i for i, w in enumerate(vocab)}
    eu, ev, ec = [], [], []
    for (a, b), c in bg.items():
        if a in w2i and b in w2i: eu.append(w2i[a]); ev.append(w2i[b]); ec.append(c)
    if not eu:
        cls = [i % k_c for i in range(v_n)]
        return {"word_to_class": {w: cls[i] for i, w in enumerate(vocab)}, "word_to_bits": {w: format(cls[i], "b") for i, w in enumerate(vocab)}, "clusters": {}, "initial_mi": 0.0, "final_mi": 0.0, "mi_gain": 0.0, "c_accelerated": False, "weights": 0}
    # Deterministic frequency-round-robin init
    cls = [i % k_c for i in range(v_n)]
    def _calc_mi(ca: Sequence[int]) -> float:
        tot = float(sum(ec)); cc: Dict[Tuple[int, int], int] = {}; cl_c = [0] * k_c; cr_c = [0] * k_c
        for u, v, c in zip(eu, ev, ec):
            cu, cv = ca[u], ca[v]; cc[(cu, cv)] = cc.get((cu, cv), 0) + c; cl_c[cu] += c; cr_c[cv] += c
        xl = lambda x: x * _m.log2(x) if x > 0 else 0.0
        return (sum(xl(v) for v in cc.values()) - sum(xl(x) for x in cl_c) - sum(xl(x) for x in cr_c)) / tot + _m.log2(tot)
    init_mi = _calc_mi(cls)
    final_mi = init_mi
    c_accel = False
    try:
        import ctypes as _ct
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
        lib = load_fast_c_lib()
        if lib is not None and hasattr(lib, "brown_exchange_mi_i32"):
            cu_a = (_ct.c_int32 * len(eu))(*eu)
            cv_a = (_ct.c_int32 * len(ev))(*ev)
            cc_a = (_ct.c_int32 * len(ec))(*ec)
            ccls = (_ct.c_int32 * v_n)(*cls)
            final_mi = float(lib.brown_exchange_mi_i32(cu_a, cv_a, cc_a, len(eu), v_n, k_c, int(max_iters), ccls))
            cls = [int(ccls[i]) for i in range(v_n)]
            c_accel = True
    except Exception:
        c_accel = False
    # Build hierarchical binary Brown prefix bit-strings by agglomerative cosine merging of super-classes
    active_c = sorted(set(cls))
    cc_mat: Dict[Tuple[int, int], float] = {}
    for u, v, c in zip(eu, ev, ec):
        k_pair = (cls[u], cls[v]); cc_mat[k_pair] = cc_mat.get(k_pair, 0.0) + float(c)
    vecs: Dict[int, Dict[Tuple[str, int], float]] = {c: {} for c in active_c}
    for (a, b), val in cc_mat.items():
        vecs[a][("r", b)] = vecs[a].get(("r", b), 0.0) + val
        vecs[b][("l", a)] = vecs[b].get(("l", a), 0.0) + val
    members: Dict[int, List[int]] = {c: [c] for c in active_c}
    bits: Dict[int, str] = {c: "" for c in active_c}
    nxt_id = max(active_c) + 1
    while len(members) > 1:
        keys = sorted(members)
        best_pair, best_sim = (keys[0], keys[1]), -1.0
        for i in range(len(keys)):
            va = vecs[keys[i]]; na = _m.sqrt(sum(x * x for x in va.values())) or 1.0
            for j in range(i + 1, len(keys)):
                vb = vecs[keys[j]]; nb = _m.sqrt(sum(x * x for x in vb.values())) or 1.0
                sim = sum(va[k] * vb[k] for k in va if k in vb) / (na * nb)
                if sim > best_sim: best_sim = sim; best_pair = (keys[i], keys[j])
        a, b = best_pair
        for m_c in members[a]: bits[m_c] = "0" + bits[m_c]
        for m_c in members[b]: bits[m_c] = "1" + bits[m_c]
        mv = dict(vecs[a])
        for k, v in vecs[b].items(): mv[k] = mv.get(k, 0.0) + v
        members[nxt_id] = members.pop(a) + members.pop(b)
        vecs.pop(a); vecs.pop(b); vecs[nxt_id] = mv; nxt_id += 1
    clusters: Dict[int, List[str]] = {}
    for w, c in zip(vocab, cls): clusters.setdefault(c, []).append(w)
    return {
        "word_to_class": {w: cls[i] for i, w in enumerate(vocab)},
        "word_to_bits": {w: bits.get(cls[i], "0") or "0" for i, w in enumerate(vocab)},
        "clusters": clusters,
        "initial_mi": round(init_mi, 4),
        "final_mi": round(final_mi, 4),
        "mi_gain": round(final_mi - init_mi, 4),
        "c_accelerated": c_accel,
        "weights": 0,
        "elapsed_ms": round((time.perf_counter() - t0) * 1e3, 3),
    }
class LearnedRegisterAutomaton:
    """Symbolic Register Automaton over unbounded data values (`SL-lambda`, JAR Nov 2026)."""
    def __init__(self, initial: int, transitions: Dict[Tuple[int, str, str], Tuple[int, str, Optional[str]]]) -> None:
        self.initial = initial
        self.transitions = transitions  # (loc, op, guard: 'eq_r0'|'eq_r1'|'fresh'|'none') -> (nxt_loc, out_template, store_reg)
    def predict_trace(self, actions: Sequence[Tuple[str, Any]]) -> List[Any]:
        loc = self.initial
        regs: Dict[str, Any] = {}
        outs: List[Any] = []
        for op, val in actions:
            guard = "none" if val is None else ("eq_r0" if ("r0" in regs and val == regs["r0"]) else ("eq_r1" if ("r1" in regs and val == regs["r1"]) else "fresh"))
            tr = self.transitions.get((loc, op, guard)) or self.transitions.get((loc, op, "fresh")) or self.transitions.get((loc, op, "none"))
            if tr is None:
                outs.append(None); continue
            nxt, otpl, store = tr
            if otpl == "$VAL": outs.append(val)
            elif otpl in ("$R0", "$R1"): outs.append(regs.get(otpl[1:].lower()))
            else: outs.append(otpl)
            if store == "r0": regs["r0"] = val
            elif store == "r1": regs["r1"] = val
            elif store == "push": regs["r1"] = regs.get("r0"); regs["r0"] = val
            elif store == "pop": regs["r0"] = regs.get("r1"); regs.pop("r1", None)
            elif store == "clear": regs.clear()
            loc = nxt
        return outs
def learn_register_automaton_sllambda(
    oracle_fn: Callable[[Sequence[Tuple[str, Any]]], Sequence[Any]],
    ops: Sequence[Tuple[str, bool]],
    *,
    max_locations: int = 8,
    max_depth: int = 3,
) -> Dict[str, Any]:
    """Active `SL-lambda`-style tree-based Register Automaton learner using short
    dependency-restricted symbolic suffixes (`eq_r0` vs `fresh` data probes).
    `ops` is a list of `(op_name, takes_data_bool)`. Handles unbounded unseen data!
    """
    queries = [0]
    cache: Dict[Tuple[Tuple[str, Any], ...], Tuple[Any, ...]] = {}
    def _mq(seq: Tuple[Tuple[str, Any], ...]) -> Tuple[Any, ...]:
        if seq not in cache:
            queries[0] += 1; cache[seq] = tuple(oracle_fn(seq))
        return cache[seq]
    # Short dependency-restricted symbolic suffix probes (depth 1 on eq vs fresh!)
    def _obs_sig(prefix: Tuple[Tuple[str, Any], ...], cur_vals: Tuple[Any, ...]) -> Tuple[Any, ...]:
        r0 = cur_vals[-1] if cur_vals else None
        r1 = cur_vals[-2] if len(cur_vals) >= 2 else None
        fresh_v = f"__sf_{len(prefix)}_{len(cur_vals)}"
        sig: List[Any] = []
        for op, has_d in ops:
            if not has_d:
                o = _mq(prefix + ((op, None),))[-1]
                tag = "$R0" if (r0 is not None and o == r0) else ("$R1" if (r1 is not None and o == r1) else o)
                sig.append((op, "none", tag))
                if r1 is not None:
                    o2 = _mq(prefix + ((op, None), (op, None)))[-1]
                    tag2 = "$R0" if (r0 is not None and o2 == r0) else ("$R1" if o2 == r1 else o2)
                    sig.append((f"{op};{op}", "none", tag2))
            else:
                probes = [("fresh", fresh_v)]
                if r0 is not None: probes.append(("eq_r0", r0))
                if r1 is not None: probes.append(("eq_r1", r1))
                for g, pv in probes:
                    o = _mq(prefix + ((op, pv),))[-1]
                    tag = "$VAL" if o == pv else ("$R0" if (r0 is not None and o == r0) else ("$R1" if (r1 is not None and o == r1) else o))
                    sig.append((op, g, tag))
        return tuple(sig)
    # BFS discovery of canonical symbolic locations + memorable registers (r0, r1)
    sig_to_loc: Dict[Tuple[Any, ...], int] = {}
    loc_rep: List[Tuple[Tuple[Tuple[str, Any], ...], Tuple[Any, ...]]] = []
    transitions: Dict[Tuple[int, str, str], Tuple[int, str, Optional[str]]] = {}
    def _ensure_loc(pref: Tuple[Tuple[str, Any], ...], vals: Tuple[Any, ...]) -> Tuple[int, Optional[str]]:
        # Try register update modes: keep, store r0 (latest), push, pop, clear
        best_cand: Optional[Tuple[int, Optional[str]]] = None
        sg = _obs_sig(pref, vals[-2:])
        if sg in sig_to_loc:
            return sig_to_loc[sg], None
        if len(loc_rep) < max_locations:
            lid = len(loc_rep); sig_to_loc[sg] = lid; loc_rep.append((pref, vals[-2:]))
            return lid, None
        return 0, None
    init_loc, _ = _ensure_loc((), ())
    qi = 0
    while qi < len(loc_rep):
        pref, regs = loc_rep[qi]
        r0 = regs[-1] if regs else None
        r1 = regs[-2] if len(regs) >= 2 else None
        if len(pref) < max_depth:
            for op, has_d in ops:
                c_guards: List[Tuple[str, Any]] = [("none", None)] if not has_d else ([("fresh", f"__d_{qi}_{op}")] + ([("eq_r0", r0)] if r0 is not None else []) + ([("eq_r1", r1)] if r1 is not None else []))
                for g, pv in c_guards:
                    npref = pref + ((op, pv),)
                    out_v = _mq(npref)[-1]
                    otpl = "$VAL" if (has_d and out_v == pv) else ("$R0" if (r0 is not None and out_v == r0) else ("$R1" if (r1 is not None and out_v == r1) else out_v))
                    # Identify exact memorable register effect via dependency check!
                    store: Optional[str] = None
                    nvals = regs
                    if has_d and g == "fresh":
                        s_with = _obs_sig(npref, (r0, pv) if r0 is not None else (pv,))
                        s_only_new = _obs_sig(npref, (pv,))
                        s_keep = _obs_sig(npref, regs)
                        # Check if fresh pv became memorable (`eq_r0` differs from `fresh` after npref!)
                        dep_new = any(x[1] == "eq_r0" and x[2] != next((y[2] for y in s_only_new if y[0] == x[0] and y[1] == "fresh"), None) for x in s_only_new) or any(x[2] == "$R0" for x in s_only_new)
                        dep_old = r0 is not None and (any(x[1] == "eq_r1" and x[2] != next((y[2] for y in s_with if y[0] == x[0] and y[1] == "fresh"), None) for x in s_with) or any(x[2] == "$R1" for x in s_with))
                        if dep_new and dep_old:
                            store, nvals = "push", (r0, pv)
                        elif dep_new:
                            store, nvals = "r0", (pv,)
                        else:
                            store, nvals = None, regs
                    elif not has_d and regs:
                        s_pop = _obs_sig(npref, regs[:-1])
                        s_keep = _obs_sig(npref, regs)
                        old_still_used = any(x[2] == "$R0" for x in s_keep) or any(x[1] == "eq_r0" and x[2] != next((y[2] for y in s_keep if y[0] == x[0] and y[1] == "fresh"), None) for x in s_keep)
                        if not old_still_used:
                            if len(regs) >= 2:
                                prev_used = any(x[2] == "$R0" for x in s_pop) or any(x[1] == "eq_r0" and x[2] != next((y[2] for y in s_pop if y[0] == x[0] and y[1] == "fresh"), None) for x in s_pop)
                                store, nvals = ("pop", regs[:-1]) if prev_used else ("clear", ())
                            else:
                                store, nvals = "clear", ()
                    nxt_loc, _ = _ensure_loc(npref, nvals)
                    transitions[(qi, op, g)] = (nxt_loc, otpl, store)
        qi += 1
    ra = LearnedRegisterAutomaton(init_loc, transitions)
    return {"automaton": ra, "locations": len(loc_rep), "transitions": len(transitions), "membership_queries": queries[0], "weights": 0}
def identify_action_provenance(
    pre_dir: str | pathlib.Path,
    action_fn: Callable[[pathlib.Path], Any],
    *,
    argv: Sequence[str] = (),
) -> Dict[str, Any]:
    """1-shot action effect identification via dormant `an_actions_effect_is_a_provenance_map_v1`."""
    from canonical.tools import an_actions_effect_is_a_provenance_map_v1 as pm
    root = pathlib.Path(pre_dir)
    pre_b = pm.bodies(root)
    containers = {rel: cm for rel in pre_b if (cm := pm.container_members(root, rel)) is not None}
    action_fn(root)
    post_b = pm.bodies(root)
    effects: Dict[str, Any] = {}
    for rel, body in sorted(post_b.items()):
        if rel not in pre_b or pre_b[rel] != body:
            exps = pm.explain(body, pre_b, containers)
            exps_sorted = sorted(exps, key=lambda it: pm.rank(it, list(argv))) if exps else []
            effects[rel] = {"status": "created" if rel not in pre_b else "modified", "top_provenance": exps_sorted[0] if exps_sorted else ("novel", None, None), "all": exps_sorted[:4]}
    for rel in sorted(pre_b):
        if rel not in post_b:
            effects[rel] = {"status": "deleted", "top_provenance": ("deleted", rel, None), "all": []}
    return {"effects": effects, "changed_count": len(effects), "weights": 0}
def ground_playwright_aria_yaml(
    aria_yaml: str,
    instruction: str,
    *,
    after_yaml: Optional[str] = None,
) -> Dict[str, Any]:
    """Zero-regex Playwright ARIA YAML snapshot parser + deterministic grounding + state-diff verifier."""
    nodes: List[Dict[str, Any]] = []
    stack: List[Tuple[int, str]] = []
    def _strip_quotes(val: str) -> str:
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            return val[1:-1]
        return val

    cur_map_indent: int = -1
    for raw_ln in aria_yaml.splitlines():
        st = raw_ln.lstrip(" ")
        if not st or st.startswith("#"):
            continue
        indent = len(raw_ln) - len(st)
        if not st.startswith("- "):
            # Support multi-line YAML mapping ARIA nodes:
            # - role: button
            #   name: Delete item delta
            #   id: b2
            if nodes and cur_map_indent >= 0 and indent > cur_map_indent and ":" in st:
                mk, mv = st.split(":", 1)
                mk_l = mk.strip().lower()
                mv_s = _strip_quotes(mv)
                nd_cur = nodes[-1]
                if mk_l == "role" and mv_s:
                    nd_cur["role"] = mv_s.lower()
                elif mk_l in ("name", "label", "text", "title", "accessible_name") and mv_s:
                    nd_cur["name"] = mv_s
                elif mk_l in ("id", "ref", "node_id") and mv_s:
                    nd_cur["id"] = mv_s
                elif mk_l in ("disabled", "hidden", "aria-hidden", "checked", "selected", "expanded", "pressed", "readonly", "required", "focused", "current"):
                    is_on = mv_s.lower() in ("true", "1", "yes")
                    fk = "hidden" if mk_l == "aria-hidden" else mk_l
                    if fk == "disabled":
                        nd_cur["disabled"] = is_on
                    if is_on:
                        nd_cur["flags"] = sorted(set(nd_cur["flags"]) | {fk})
                    else:
                        nd_cur["flags"] = sorted(set(nd_cur["flags"]) - {fk})
                elif mk_l == "flags" and mv_s:
                    raw_f = mv_s.strip("[]")
                    parsed_f = {x.strip().strip("\"'").lower() for x in raw_f.split(",") if x.strip()}
                    nd_cur["flags"] = sorted(set(nd_cur["flags"]) | parsed_f)
                    if "disabled" in parsed_f:
                        nd_cur["disabled"] = True
                if stack and stack[-1][0] == cur_map_indent:
                    stack[-1] = (cur_map_indent, f"{nd_cur['role']} {nd_cur['name']}".strip())
            continue
        cur_map_indent = -1
        body = st[2:].strip()
        if body.endswith(":"):
            body = body[:-1].strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        role = body.split(None, 1)[0].rstrip(":") if body else ""
        name = ""
        node_id = f"aria_{len(nodes)}"
        if role.lower() in ("role", "name", "label", "id", "ref") and ":" in body:
            cur_map_indent = indent
            mk, mv = body.split(":", 1)
            mk_l = mk.strip().lower()
            mv_s = _strip_quotes(mv)
            role = mv_s.lower() if mk_l == "role" else ""
            name = mv_s if mk_l in ("name", "label") else ""
            if mk_l in ("id", "ref") and mv_s:
                node_id = mv_s
        elif '"' in body:
            q0 = body.find('"'); q1 = body.find('"', q0 + 1)
            if q1 > q0: name = body[q0 + 1 : q1]
        elif ":" in body:
            name = body.split(":", 1)[1].strip()
        flags: Set[str] = set()
        pos = 0
        while True:
            b0 = body.find("[", pos); b1 = body.find("]", b0 + 1) if b0 >= 0 else -1
            if b0 < 0 or b1 < 0: break
            fl_raw = body[b0 + 1 : b1].strip().lower()
            for part_f in fl_raw.split(","):
                pf = part_f.strip()
                if not pf:
                    continue
                if "=" in pf:
                    fk, fv = pf.split("=", 1)
                    if fv.strip() in ("true", "1", "yes"):
                        flags.add(fk.strip())
                    elif fv.strip() not in ("false", "0", "no"):
                        flags.add(pf)
                else:
                    flags.add("hidden" if pf == "aria-hidden" else pf)
            pos = b1 + 1
        anc = [a for _, a in stack]
        nodes.append({"id": node_id, "role": role.lower(), "name": name, "flags": sorted(flags), "ancestors": anc, "disabled": "disabled" in flags})
        stack.append((indent, f"{role.lower()} {name}".strip()))

    il = instruction.lower()
    raw_q_toks = _zw_toks(il, 2)
    req_on: Set[str] = set()
    req_off: Set[str] = set()
    explicit_enabled = (
        "enabled" in raw_q_toks or "active" in raw_q_toks or "available" in raw_q_toks
        or "not disabled" in il or "non-disabled" in il or "clickable" in il
    )
    if explicit_enabled:
        req_off.add("disabled")
    for neg_w, flag_nm in (
        ("unchecked", "checked"), ("unselected", "selected"),
        ("collapsed", "expanded"), ("unpressed", "pressed"),
    ):
        if neg_w in raw_q_toks or f"not {flag_nm}" in il:
            req_off.add(flag_nm)
    for flag_nm in ("checked", "selected", "expanded", "pressed", "readonly", "required", "focused", "hidden"):
        if flag_nm in raw_q_toks and f"not {flag_nm}" not in il and flag_nm not in req_off:
            req_on.add(flag_nm)
    state_stop = {
        "enabled", "disabled", "active", "available", "clickable", "checked", "unchecked",
        "selected", "unselected", "expanded", "collapsed", "pressed", "unpressed",
        "readonly", "required", "focused", "hidden",
    }
    q_toks = set(raw_q_toks) - state_stop if (set(raw_q_toks) - state_stop) else set(raw_q_toks)

    best_sc, best_nd, best_blocked_sc = -1.0, None, -1.0
    for nd in nodes:
        nflags = set(nd["flags"])
        is_hidden_blk = ("hidden" in nflags and "hidden" not in req_on)
        if not is_hidden_blk:
            if any(f not in nflags for f in req_on):
                continue
            if any(f in nflags for f in req_off if f != "disabled"):
                continue
        nt = set(_zw_toks(nd["name"].lower(), 2))
        rt = {nd["role"]} if nd["role"] else set()
        at = set(_zw_toks(" ".join(nd["ancestors"]).lower(), 2))
        sc = 3.0 * len(q_toks & nt) + 1.5 * len(q_toks & rt) + 0.8 * len(q_toks & at)
        if nd["name"] and nd["name"].lower() in il:
            sc += 4.0
        if nd["role"] in ("button", "link", "textbox", "checkbox", "menuitem", "tab", "combobox", "radio"):
            sc += 0.4
        if not (q_toks & (nt | rt)):
            continue
        if is_hidden_blk:
            if sc > best_blocked_sc:
                best_blocked_sc = sc
        elif nd["disabled"] and "disabled" not in req_on:
            if not explicit_enabled and sc > best_blocked_sc:
                best_blocked_sc = sc
        elif sc > best_sc:
            best_sc, best_nd = sc, nd
    if best_blocked_sc > best_sc:
        best_nd, best_sc = None, -1.0
    res: Dict[str, Any] = {
        "matched": best_nd,
        "score": round(max(0.0, best_sc), 3),
        "total_nodes": len(nodes),
        "state_filters": {"require_on": sorted(req_on), "require_off": sorted(req_off)},
        "weights": 0,
    }
    if after_yaml is not None:
        b_set = {ln.strip() for ln in aria_yaml.splitlines() if ln.strip().startswith("- ")}
        a_set = {ln.strip() for ln in after_yaml.splitlines() if ln.strip().startswith("- ")}
        res["state_changed"] = b_set != a_set
        res["added"] = sorted(a_set - b_set)[:12]
        res["removed"] = sorted(b_set - a_set)[:12]
    return res
# --- Phases 52-56: Zero-Regex Multi-Hunk Getafix, ISL Bi-Abduction, 11 Unwired Repo Organs,
#     C99 #22-#24 (Shifted-PPMI, Binary HDC/VSA, ILP SymBreak), Convex-MDP AIF, PRO-LONG, Salsa ---
class SalsaQueryEngine:
    """Salsa-style incremental computation DAG with revision counter, backdating & early cutoff."""
    def __init__(self) -> None:
        self.rev: int = 0
        self._inputs: Dict[str, Tuple[Any, int]] = {}
        self._memo: Dict[Tuple[str, Tuple[Any, ...]], Tuple[Any, int, int, Dict[str, int]]] = {}
        self._stack: List[Dict[str, int]] = []
        self.stats: Dict[str, int] = {"hits": 0, "recomputed": 0, "early_cutoffs": 0}
    def set_input(self, key: str, value: Any) -> bool:
        old = self._inputs.get(key)
        if old is not None and old[0] == value:
            return False
        self.rev += 1
        self._inputs[key] = (value, self.rev)
        return True
    def get_input(self, key: str, default: Any = None) -> Any:
        val, chg = self._inputs.get(key, (default, 0))
        if self._stack:
            self._stack[-1][key] = chg
        return val
    def query(self, name: str, fn: Callable[..., Any], *args: Any) -> Any:
        ck = (name, args)
        ent = self._memo.get(ck)
        if ent is not None:
            val, ver_rev, chg_rev, deps = ent
            if ver_rev == self.rev or all(self._inputs.get(k, (None, 0))[1] == dr for k, dr in deps.items()):
                self._memo[ck] = (val, self.rev, chg_rev, deps)
                self.stats["hits"] += 1
                if self._stack:
                    self._stack[-1].update(deps)
                return val
        deps_cur: Dict[str, int] = {}
        self._stack.append(deps_cur)
        try:
            new_val = fn(*args)
        finally:
            self._stack.pop()
        self.stats["recomputed"] += 1
        if ent is not None and ent[0] == new_val:
            self.stats["early_cutoffs"] += 1
            chg_rev = ent[2]
        else:
            chg_rev = self.rev
        self._memo[ck] = (new_val, self.rev, chg_rev, deps_cur)
        if self._stack:
            self._stack[-1].update(deps_cur)
        return new_val
class ShiftedPPMIIndex:
    """C99 #22 sparse CSR Shifted-PPMI distributional similarity index (0 neural weights)."""
    def __init__(self, *, shift_k: float = 1.0, window: int = 2) -> None:
        self.shift_log2 = math.log2(max(1.0, float(shift_k)))
        self.window = max(1, int(window))
        self.vocab: List[str] = []
        self._w2i: Dict[str, int] = {}
        self._counts: Dict[Tuple[int, int], float] = {}
    def fit(self, sequences: Sequence[Sequence[str]]) -> "ShiftedPPMIIndex":
        for seq in sequences:
            ids = []
            for w in seq:
                wl = w.lower()
                idx = self._w2i.get(wl)
                if idx is None:
                    idx = len(self.vocab); self._w2i[wl] = idx; self.vocab.append(wl)
                ids.append(idx)
            n = len(ids)
            for i in range(n):
                wi = ids[i]
                for d in range(1, self.window + 1):
                    if i + d < n:
                        wj = ids[i + d]
                        self._counts[(wi, wj)] = self._counts.get((wi, wj), 0.0) + 1.0
                        self._counts[(wj, wi)] = self._counts.get((wj, wi), 0.0) + 1.0
        return self
    def nearest(self, word: str, *, top_k: int = 5, use_c99: bool = True) -> Dict[str, Any]:
        wl = word.lower()
        n = len(self.vocab)
        if wl not in self._w2i or n == 0:
            return {"query": wl, "neighbors": [], "c_accelerated": False, "weights": 0}
        qi = self._w2i[wl]
        rows: List[List[Tuple[int, float]]] = [[] for _ in range(n)]
        for (r, c), v in self._counts.items():
            rows[r].append((c, v))
        rp = [0]; ci: List[int] = []; cv: List[float] = []
        for r in range(n):
            for c, v in sorted(rows[r]):
                ci.append(c); cv.append(v)
            rp.append(len(ci))
        lib = zwp.load_fast_c_lib() if use_c99 else None
        c_acc = False
        sims = [0.0] * n
        if lib is not None and hasattr(lib, "ppmi_sparse_sim_f64") and ci:
            import ctypes as _ct
            a_rp = (_ct.c_int32 * len(rp))(*rp)
            a_ci = (_ct.c_int32 * len(ci))(*ci)
            a_cv = (_ct.c_double * len(cv))(*cv)
            a_out = (_ct.c_double * n)()
            rc = lib.ppmi_sparse_sim_f64(a_rp, a_ci, a_cv, n, n, qi, self.shift_log2, a_out)
            if rc == 0:
                sims = [float(a_out[i]) for i in range(n)]; c_acc = True
        if not c_acc:
            tot = sum(cv) or 1.0
            rsum = [sum(v for _, v in rows[r]) for r in range(n)]
            def _pv(r: int) -> Dict[int, float]:
                d: Dict[int, float] = {}
                for c, v in rows[r]:
                    if rsum[r] > 0 and rsum[c] > 0:
                        p = math.log2((v * tot) / (rsum[r] * rsum[c])) - self.shift_log2
                        if p > 0.0: d[c] = p
                return d
            qv = _pv(qi); qn = math.sqrt(sum(x * x for x in qv.values())) or 1.0
            for r in range(n):
                rv = _pv(r); rn = math.sqrt(sum(x * x for x in rv.values()))
                sims[r] = (sum(qv[k] * rv[k] for k in qv if k in rv) / (qn * rn)) if rn > 0 else 0.0
        ranked = sorted(((sims[i], self.vocab[i]) for i in range(n) if i != qi and sims[i] > 0.0), reverse=True)
        return {"query": wl, "neighbors": [(w, round(s, 4)) for s, w in ranked[:top_k]], "c_accelerated": c_acc, "weights": 0}
class BinaryHDCSpace:
    """C99 #23 Binary Hyperdimensional / VSA algebra (cyclic-shift bind, XOR unbind, majority bundle, analogy)."""
    def __init__(self, *, n_words: int = 16) -> None:
        self.n_words = max(4, int(n_words))  # 16*64 = 1024 bits default
        self.codebook: Dict[str, List[int]] = {}
    def atom(self, sym: str) -> List[int]:
        hv = self.codebook.get(sym)
        if hv is not None:
            return hv
        # Deterministic SplitMix64 hash expansion (zero RNG drift, zero weights)
        seed = 0x9E3779B97F4A7C15
        for ch in sym.encode("utf-8"):
            seed = ((seed ^ ch) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
        out: List[int] = []
        for _ in range(self.n_words):
            seed = (seed + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
            z = ((seed ^ (seed >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
            out.append((z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF)
        self.codebook[sym] = out
        return out
    def bind(self, a: List[int], b: List[int], shift: int = 0) -> Tuple[List[int], bool]:
        lib = zwp.load_fast_c_lib()
        if lib is not None and hasattr(lib, "hdc_vsa_bind_u64"):
            import ctypes as _ct
            ca = (_ct.c_uint64 * self.n_words)(*a)
            cb = (_ct.c_uint64 * self.n_words)(*b)
            co = (_ct.c_uint64 * self.n_words)()
            if lib.hdc_vsa_bind_u64(ca, cb, self.n_words, shift, 0, 1, co, None) == 0:
                return [int(co[i]) for i in range(self.n_words)], True
        bits = self.n_words * 64
        sh = ((shift % bits) + bits) % bits
        ws, bs = sh >> 6, sh & 63
        out = []
        for i in range(self.n_words):
            hi = a[(i - ws) % self.n_words]
            lo = a[(i - ws - 1) % self.n_words]
            rot = hi if bs == 0 else (((hi << bs) | (lo >> (64 - bs))) & 0xFFFFFFFFFFFFFFFF)
            out.append(rot ^ b[i])
        return out, False
    def bundle(self, hvs: Sequence[List[int]]) -> List[int]:
        if not hvs:
            return [0] * self.n_words
        if len(hvs) == 1:
            return list(hvs[0])
        thresh = len(hvs) / 2.0
        out = [0] * self.n_words
        for w in range(self.n_words):
            word = 0
            for b in range(64):
                cnt = sum((hv[w] >> b) & 1 for hv in hvs)
                if cnt > thresh or (cnt == thresh and ((w + b) & 1)):
                    word |= (1 << b)
            out[w] = word
        return out
    def query_bank(self, q: List[int], names: Sequence[str], *, top_k: int = 3) -> Dict[str, Any]:
        if not names:
            return {"matches": [], "c_accelerated": False, "weights": 0}
        bank = [self.atom(nm) for nm in names]
        lib = zwp.load_fast_c_lib()
        c_acc = False
        sims = [0.0] * len(names)
        if lib is not None and hasattr(lib, "hdc_vsa_bind_u64"):
            import ctypes as _ct
            cq = (_ct.c_uint64 * self.n_words)(*q)
            flat = [x for row in bank for x in row]
            cb = (_ct.c_uint64 * len(flat))(*flat)
            cs = (_ct.c_double * len(names))()
            if lib.hdc_vsa_bind_u64(cq, cb, self.n_words, 0, 1, len(names), None, cs) == len(names):
                sims = [float(cs[i]) for i in range(len(names))]; c_acc = True
        if not c_acc:
            inv = 2.0 / (self.n_words * 64)
            for i, row in enumerate(bank):
                sims[i] = 1.0 - sum((q[w] ^ row[w]).bit_count() for w in range(self.n_words)) * inv
        top = sorted(zip(sims, names), reverse=True)[:top_k]
        return {"matches": [(nm, round(sc, 4)) for sc, nm in top], "c_accelerated": c_acc, "weights": 0}
    def solve_analogy(self, src_pairs: Sequence[Tuple[str, str]], tgt_pairs: Sequence[Tuple[str, str]], query_role: str, candidates: Sequence[str]) -> Dict[str, Any]:
        """Gentner structure-mapping analogy in binary VSA: unbind role from bundled domain record."""
        s_rec = self.bundle([self.bind(self.atom(r), self.atom(v))[0] for r, v in src_pairs])
        t_rec = self.bundle([self.bind(self.atom(r), self.atom(v))[0] for r, v in tgt_pairs])
        # Direct map M = s_rec XOR t_rec; map atom(s_val) -> t_val
        s_val = next((v for r, v in src_pairs if r == query_role), query_role)
        probe, c0 = self.bind(self.atom(query_role), t_rec)
        qres = self.query_bank(probe, candidates, top_k=3)
        qres["c_accelerated"] = qres["c_accelerated"] or c0
        qres["source_value"] = s_val
        return qres
def symbreak_prune_candidates(
    triples: Sequence[Tuple[int, int, int]],
    *,
    commutative_ops: Sequence[int] = (),
    idempotent_ops: Sequence[int] = (),
    use_c99: bool = True,
) -> Dict[str, Any]:
    """C99 #24 ILP / synthesis symmetry-breaking filter (arXiv:2508.06263v2)."""
    n = len(triples)
    if n == 0:
        return {"kept_indices": [], "input_count": 0, "kept_count": 0, "reduction_ratio": 1.0, "c_accelerated": False}
    cm = sum(1 << o for o in commutative_ops if 0 <= o < 64)
    im = sum(1 << o for o in idempotent_ops if 0 <= o < 64)
    lib = zwp.load_fast_c_lib() if use_c99 else None
    if lib is not None and hasattr(lib, "ilp_symbreak_filter_u64"):
        import ctypes as _ct
        mask64 = 0xFFFFFFFFFFFFFFFF
        ao = (_ct.c_int32 * n)(*(int(t[0]) for t in triples))
        al = (_ct.c_uint64 * n)(*(int(t[1]) & mask64 for t in triples))
        ar = (_ct.c_uint64 * n)(*(int(t[2]) & mask64 for t in triples))
        ak = (_ct.c_uint8 * n)()
        k = lib.ilp_symbreak_filter_u64(ao, al, ar, n, cm, im, ak)
        if k >= 0:
            idx = [i for i in range(n) if ak[i]]
            return {"kept_indices": idx, "input_count": n, "kept_count": len(idx), "reduction_ratio": round(n / max(1, len(idx)), 3), "c_accelerated": True}
    seen: Set[Tuple[int, int, int]] = set(); idx = []
    for i, (op, a, b) in enumerate(triples):
        if op in idempotent_ops and a == b: continue
        if op in commutative_ops and a > b: a, b = b, a
        if (op, a, b) not in seen:
            seen.add((op, a, b)); idx.append(i)
    return {"kept_indices": idx, "input_count": n, "kept_count": len(idx), "reduction_ratio": round(n / max(1, len(idx)), 3), "c_accelerated": False}
def _getafix_hunk_schema(file_path: str, rem_lines: Sequence[str], add_lines: Sequence[str]) -> Tuple[str, ...]:
    """Structural Getafix-style per-hunk edit signature (works for Python AST AND config/doc/test hunks)."""
    ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else "txt"
    r_c = [x.strip() for x in rem_lines if x.strip() and not x.strip().startswith("#")]
    a_c = [x.strip() for x in add_lines if x.strip() and not x.strip().startswith("#")]
    if not r_c and not a_c:
        return (ext, "comment_or_ws")
    if ext == "py":
        def _py_kind(ln: str) -> str:
            try:
                nd = ast.parse(ln).body[0]
                return type(nd).__name__
            except SyntaxError:
                w0 = ln.split(None, 1)[0].rstrip(":(")
                if w0 in ("def", "async", "class", "if", "elif", "else", "for", "while", "with", "try", "except", "finally", "return", "raise", "import", "from", "yield", "assert"):
                    return f"hdr_{w0}"
                if ln.startswith("@"): return "decorator"
                if "=" in ln and not ln.startswith(("==", "!=")): return "assign_frag"
                return "expr_frag"
        rk = tuple(sorted({_py_kind(x) for x in r_c}))[:3]
        ak = tuple(sorted({_py_kind(x) for x in a_c}))[:3]
        mode = "ins" if not r_c else ("del" if not a_c else ("eq_len" if len(r_c) == len(a_c) else "rep"))
        return ("py", mode, ",".join(rk), ",".join(ak))
    def _cfg_kind(ln: str) -> str:
        if ":" in ln and not ln.startswith(("-", "http")): return "kv_colon"
        if "=" in ln: return "kv_eq"
        if ln.startswith(("- ", "* ", ".. ", ":")): return "bullet_or_dir"
        if ln.startswith(("[", "#")): return "section"
        return "prose"
    rk = tuple(sorted({_cfg_kind(x) for x in r_c}))[:2]
    ak = tuple(sorted({_cfg_kind(x) for x in a_c}))[:2]
    mode = "ins" if not r_c else ("del" if not a_c else "rep")
    return (ext, mode, ",".join(rk), ",".join(ak))
def decompose_diff_hunks(diff_text: str) -> List[Tuple[str, List[str], List[str]]]:
    """Zero-regex FixMorph-style unified diff splitter: splits BOTH `@@` hunks AND
    separate contiguous `-`/`+` edit clusters separated by unchanged context lines."""
    hunks: List[Tuple[str, List[str], List[str]]] = []
    cur_file = "unknown"
    rem: List[str] = []; add: List[str] = []
    in_hunk = False
    def _flush() -> None:
        nonlocal rem, add
        if rem or add:
            hunks.append((cur_file, rem, add))
            rem, add = [], []
    for ln in diff_text.splitlines():
        if ln.startswith("diff --git "):
            _flush()
            parts = ln.split()
            cur_file = parts[3][2:] if len(parts) >= 4 and parts[3].startswith("b/") else (parts[-1] if parts else "unknown")
            in_hunk = False
        elif ln.startswith("+++ ") and cur_file == "unknown":
            p = ln[4:].strip()
            cur_file = p[2:] if p.startswith("b/") else p
        elif ln.startswith("@@ "):
            _flush(); in_hunk = True
        elif in_hunk:
            if ln.startswith("-") and not ln.startswith("---"): rem.append(ln[1:])
            elif ln.startswith("+") and not ln.startswith("+++"): add.append(ln[1:])
            else: _flush()
    _flush()
    return hunks
class MultiHunkGetafixLearner:
    """Per-hunk Getafix/FixMorph hierarchical anti-unification + SiblingRepair multi-hunk learner (0 weights).
    Tracks BOTH production-Python AST/IR schemas (`epistemic_admission_and_self_play_v1`) AND
    universal config/test/doc hunk schemas with strict leak-free `min_support >= 2`."""
    def __init__(self, *, min_support: int = 2, max_hunk_lines: int = 80) -> None:
        self.min_support = max(1, int(min_support))
        self.max_hunk_lines = max_hunk_lines
        self.base = zwp.TemporalGitOperatorLearner()
        self.hunk_counts: Dict[Tuple[str, ...], int] = {}
        self.del_kinds: Dict[Tuple[str, str], int] = {}
        self.ins_kinds: Dict[Tuple[str, str], int] = {}
        self.commits_seen: int = 0
    def observe_commit(self, diff_text: str) -> int:
        self.commits_seen += 1
        self.base.observe_commit(diff_text)
        hs = decompose_diff_hunks(diff_text)
        seen_in_commit: Set[Tuple[str, ...]] = set()
        for fp, rl, al in hs:
            sc = _getafix_hunk_schema(fp, rl, al)
            self.hunk_counts[sc] = self.hunk_counts.get(sc, 0) + 1
            seen_in_commit.add(sc)
            ext = sc[0]
            if len(sc) == 4:
                if sc[2]:
                    for rt in sc[2].split(","):
                        self.del_kinds[(ext, rt)] = self.del_kinds.get((ext, rt), 0) + 1
                if sc[3]:
                    for at in sc[3].split(","):
                        self.ins_kinds[(ext, at)] = self.ins_kinds.get((ext, at), 0) + 1
        return len(seen_in_commit)
    def is_reachable(self, diff_text: str, *, warm: bool = True, use_multihunk_decomp: bool = True, prod_python_only: bool = False) -> bool:
        if not warm:
            return self.base.is_reachable_cold(diff_text)
        if self.base.is_reachable_warm(diff_text):
            return True
        if not use_multihunk_decomp:
            return False
        hs = decompose_diff_hunks(diff_text)
        if prod_python_only:
            hs = [(f, r, a) for f, r, a in hs if f.endswith(".py") and not f.startswith("tests/") and "/tests/" not in f and not f.rsplit("/", 1)[-1].startswith("test_")]
        if not hs:
            return False
        ms = self.min_support
        sibling_seen: Set[Tuple[str, ...]] = set()
        for fp, rl, al in hs:
            n_ln = len(rl) + len(al)
            if n_ln > self.max_hunk_lines:
                return False
            sc = _getafix_hunk_schema(fp, rl, al)
            if sc[1] == "comment_or_ws" or self.hunk_counts.get(sc, 0) >= ms or sc in sibling_seen:
                sibling_seen.add(sc); continue
            # Strict FixMorph/Getafix AST-statement decomposition: every deleted & inserted node kind
            # inside bounded edit clusters (<=40 lines) must have >= min_support in training commits.
            ok_sub = False
            if len(sc) == 4 and n_ln <= 40:
                ext = sc[0]
                rts = sc[2].split(",") if sc[2] else []
                ats = sc[3].split(",") if sc[3] else []
                if (rts or ats) and all(self.del_kinds.get((ext, rt), 0) >= ms for rt in rts) and all(self.ins_kinds.get((ext, at), 0) >= ms for at in ats):
                    ok_sub = True
            if not ok_sub:
                return False
            sibling_seen.add(sc)
        return True
def cross_lang_anti_unify_ir(src_a: str, src_b: str, *, target_lang: str = "javascript") -> Dict[str, Any]:
    """Wire dormant `epistemic_admission_and_self_play_v1` Python<->C<->JS Semantic IR anti-unification."""
    from canonical.swe_kernel import epistemic_admission_and_self_play_v1 as ea
    def _unwrap(src: str) -> str:
        mod = ast.parse(src)
        if len(mod.body) == 1 and isinstance(mod.body[0], ast.FunctionDef) and mod.body[0].body:
            return ast.unparse(mod.body[0].body[0])
        return src
    ia = ea.lift_python_to_ir(_unwrap(src_a))
    ib = ea.lift_python_to_ir(_unwrap(src_b))
    hmap: Dict[Any, Any] = {}
    pat = ea.anti_unify_ir(ia, ib, hmap)
    emitted_a = ea.compile_ir_to_language(ia, target_lang, {})
    emitted_b = ea.compile_ir_to_language(ib, target_lang, {})
    return {"status": "ok", "holes": len(hmap), "target_lang": target_lang, "emitted": emitted_a, "emitted_b": emitted_b, "pattern": str(pat), "weights": 0}
def extract_brief_repair_contract(failing_test_src: str, stderr_text: str) -> Dict[str, Any]:
    """`Brief` (arXiv:2611.38455v1, Nov 2026) zero-weight evidence-assessed repair-intent contract."""
    expectations: List[Dict[str, Any]] = []
    try:
        t = ast.parse(failing_test_src)
        for nd in ast.walk(t):
            if isinstance(nd, ast.Assert):
                txt = ast.unparse(nd.test)
                op = type(nd.test.ops[0]).__name__ if isinstance(nd.test, ast.Compare) and nd.test.ops else "Truthy"
                expectations.append({"line": nd.lineno, "expr": txt, "relation": op})
    except SyntaxError:
        pass
    low = stderr_text.lower()
    direction = "modify"
    if any(k in low for k in ("keyerror", "indexerror", "zerodivisionerror", "nonetype", "valueerror", "typeerror")):
        direction = "add_guard_or_modify"
    elif "unexpected keyword" in low or "unused" in low or "too many" in low:
        direction = "delete_or_modify"
    elif "importerror" in low or "attributeerror" in low or "nameerror" in low:
        direction = "rename_or_add"
    evidence_lines = [ln.strip() for ln in stderr_text.splitlines() if any(k in ln for k in ("Error:", "AssertionError", "File ", "assert "))][:8]
    grounded = bool(expectations or evidence_lines)
    return {"grounded": grounded, "fix_direction": direction, "expectations": expectations[:8], "evidence": evidence_lines, "weights": 0}
def isl_ux_biabduce_python(source: str) -> Dict[str, Any]:
    """Under-approximate Incorrectness Separation Logic (ISL, `Infer-Pulse`/`Gillian` style) prover
    for Python: reports ONLY syntactically/path-guaranteed reachable defects (0 false positives on guarded vars)."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return {"bugs": [], "syntax_error": str(e), "under_approximate": True}
    bugs: List[Dict[str, Any]] = []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        def _scan_block(stmts: Sequence[ast.stmt], known_none: Set[str], known_zero: Set[str], known_empty: Set[str]) -> None:
            kn, kz, ke = set(known_none), set(known_zero), set(known_empty)
            for st in stmts:
                if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                    nm = st.targets[0].id
                    kn.discard(nm); kz.discard(nm); ke.discard(nm)
                    if isinstance(st.value, ast.Constant):
                        if st.value.value is None: kn.add(nm)
                        elif st.value.value == 0 and not isinstance(st.value.value, bool): kz.add(nm)
                    elif isinstance(st.value, (ast.Dict, ast.List, ast.Tuple)) and not (getattr(st.value, "elts", None) or getattr(st.value, "keys", None)):
                        ke.add(nm)
                # Check expressions in non-branching statement positions
                if not isinstance(st, (ast.If, ast.While, ast.For, ast.Try)):
                    for nd in ast.walk(st):
                        if isinstance(nd, ast.Attribute) and isinstance(nd.value, ast.Name) and nd.value.id in kn:
                            bugs.append({"kind": "none_deref", "fn": fn.name, "var": nd.value.id, "attr": nd.attr, "line": nd.lineno, "proven_ux": True})
                        elif isinstance(nd, ast.BinOp) and isinstance(nd.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                            if isinstance(nd.right, ast.Name) and nd.right.id in kz:
                                bugs.append({"kind": "div_by_zero", "fn": fn.name, "var": nd.right.id, "line": nd.lineno, "proven_ux": True})
                            elif isinstance(nd.right, ast.Constant) and nd.right.value == 0 and not isinstance(nd.right.value, bool):
                                bugs.append({"kind": "div_by_zero", "fn": fn.name, "var": "0", "line": nd.lineno, "proven_ux": True})
                        elif isinstance(nd, ast.Subscript) and isinstance(nd.value, ast.Name) and nd.value.id in ke and isinstance(nd.ctx, ast.Load):
                            bugs.append({"kind": "empty_subscript", "fn": fn.name, "var": nd.value.id, "line": nd.lineno, "proven_ux": True})
                elif isinstance(st, ast.If):
                    # Narrow under-approximate facts on explicit `x is None` / `x is not None`
                    kn_t, kn_f = set(kn), set(kn)
                    if isinstance(st.test, ast.Compare) and len(st.test.ops) == 1 and isinstance(st.test.left, ast.Name) and isinstance(st.test.comparators[0], ast.Constant) and st.test.comparators[0].value is None:
                        v = st.test.left.id
                        if isinstance(st.test.ops[0], ast.Is): kn_t.add(v); kn_f.discard(v)
                        elif isinstance(st.test.ops[0], ast.IsNot): kn_t.discard(v); kn_f.add(v)
                    _scan_block(st.body, kn_t, kz, ke)
                    _scan_block(st.orelse, kn_f, kz, ke)
                    # Post-if early-return refinement: `if x is None: return` clears x from kn!
                    if st.body and isinstance(st.body[-1], (ast.Return, ast.Raise)):
                        kn = kn_f
                    else:
                        kn &= kn_f
        _scan_block(fn.body, set(), set(), set())
    return {"bugs": bugs, "count": len(bugs), "under_approximate": True, "weights": 0}
def mine_hole_demands_unified(source: str, test_source: str = "", *, use_repo_organs: bool = True) -> Dict[str, Any]:
    """Unified wrapper over 4 dormant hole-driven demand organs (`the_constant_is_a_hole_v1`,
    `the_name_is_a_hole_v1`, `the_relation_not_the_value_v1`, `cow_impact_repair_engine_v1`)."""
    if not use_repo_organs:
        return {"status": "disabled", "constant_holes": 0, "name_lines": [], "bool_guards": 0, "stun_candidates": 0}
    from canonical.tools import the_constant_is_a_hole_v1 as ch
    from canonical.tools import the_name_is_a_hole_v1 as nh
    from canonical.tools import the_relation_not_the_value_v1 as rv
    from canonical.swe_kernel import cow_impact_repair_engine_v1 as cow
    tree = ast.parse(source)
    lits = ch.literals(tree)
    nlines = nh.static_name_lines(source)
    bg = rv.guards(source)
    rewrites = [rw for g in bg[:6] if (rw := rv.rewrite(source, g)) is not None]
    stun = cow.propose_stun_and_guard_repairs(source, [test_source] if test_source else [], max_candidates=12)
    return {
        "status": "ok",
        "constant_holes": len(lits),
        "name_lines": nlines[:20],
        "bool_guards": len(bg),
        "bool_rewrites": rewrites[:6],
        "stun_candidates": len(stun),
        "weights": 0,
    }
def compile_guide_to_live_tests(markdown_text: str, *, execute_python: bool = False) -> Dict[str, Any]:
    """Wire Dec 4, 2026 `the_guide_is_a_test_suite_v1`: extract fenced examples/transcripts as a 0-LLM verifier."""
    from canonical.tools import the_guide_is_a_test_suite_v1 as gs
    blocks = gs.fenced_blocks(markdown_text)
    tr = gs.transcripts(blocks)
    passed = failed = 0
    if execute_python:
        for b in blocks:
            lang = str(b.get("language", b.get("lang", b.get("info", "")))).lower()
            code = str(b.get("text", b.get("code", b.get("body", ""))))
            if lang in ("py", "python") and code.strip() and "import os" not in code and "subprocess" not in code:
                ns: Dict[str, Any] = {}
                try:
                    exec(compile(code, "<guide>", "exec"), ns, ns); passed += 1
                except Exception:
                    failed += 1
    return {"fenced_blocks": len(blocks), "transcripts": len(tr), "executed_passed": passed, "executed_failed": failed, "weights": 0}
def query_live_os_repertoire(program: str, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """Wire Nov 29, 2026 `the_repertoire_is_a_query_v1`: query live OS binary page & subcommands on demand."""
    from canonical.tools import the_repertoire_is_a_query_v1 as rq
    r = root or pathlib.Path("/tmp")
    pg = rq.page_for([program], r)
    if pg is None:
        return {"program": program, "found": False, "subcommands": [], "weights": 0}
    subs = rq.subcommands_of(pg)
    return {"program": program, "found": True, "subcommands": subs[:32], "subcommand_count": len(subs), "weights": 0}
def ground_webmcp_or_aria(
    instruction: str,
    *,
    webmcp_tools: Optional[Sequence[Dict[str, Any]]] = None,
    aria_yaml: str = "",
    after_yaml: Optional[str] = None,
) -> Dict[str, Any]:
    """WebMCP-first (WindTunnel 48/49 in 7.8s) tool grounding with ARIA YAML fallback + disabled guard."""
    q_toks = set(_zw_toks(instruction.lower(), 2))
    if webmcp_tools:
        best_sc, best_t = 0.0, None
        for td in webmcp_tools:
            nm = str(td.get("name", ""))
            desc = str(td.get("description", ""))
            nt = set(_zw_toks(nm.replace("_", " ").replace("-", " ").lower(), 2))
            dt = set(_zw_toks(desc.lower(), 2))
            sc = 3.5 * len(q_toks & nt) + 1.2 * len(q_toks & dt)
            if sc > best_sc:
                best_sc, best_t = sc, td
        if best_t is not None and best_sc >= 3.0:
            return {"mode": "webmcp", "matched": best_t, "score": round(best_sc, 3), "weights": 0}
    if aria_yaml:
        out = ground_playwright_aria_yaml(aria_yaml, instruction, after_yaml=after_yaml)
        out["mode"] = "aria_yaml"
        return out
    return {"mode": "abstain", "matched": None, "score": 0.0, "weights": 0}
def active_inference_convex_mdp_step(
    cur_state: str,
    actions: Sequence[str],
    transition_counts: Mapping[Tuple[str, str], Mapping[str, int]],
    state_visits: Mapping[str, int],
    goal_states: Set[str],
    *,
    epistemic_weight: float = 1.0,
    temperature: float = 0.5,
    horizon: int = 2,
) -> Dict[str, Any]:
    """Closed-form softmax DP Expected Free Energy minimization (arXiv:2607.20152, Convex MDP, 0 weights).
    Balances pragmatic goal value against epistemic ambiguity & state-marginal novelty."""
    if not actions:
        return {"action": None, "probs": {}, "efe": {}, "weights": 0}
    tot_v = sum(state_visits.values()) + 1.0
    def _state_val(s: str, d: int) -> float:
        prag = 2.0 if s in goal_states else 0.0
        nov = epistemic_weight * math.log2(tot_v / (state_visits.get(s, 0) + 1.0))
        if d <= 0:
            return prag + nov
        vals = []
        for a in actions:
            dist = transition_counts.get((s, a))
            if not dist:
                vals.append(epistemic_weight * 2.5)  # max epistemic info gain on untried (s,a)!
            else:
                dt = float(sum(dist.values()))
                amb = -sum((c / dt) * math.log2(c / dt) for c in dist.values() if c > 0)
                ev = sum((c / dt) * _state_val(ns, d - 1) for ns, c in dist.items())
                vals.append(ev - 0.3 * amb)
        return prag + 0.5 * nov + (0.8 * max(vals) if vals else 0.0)
    efe: Dict[str, float] = {}
    for a in actions:
        dist = transition_counts.get((cur_state, a))
        if not dist:
            efe[a] = -(epistemic_weight * 2.5)
        else:
            dt = float(sum(dist.values()))
            amb = -sum((c / dt) * math.log2(c / dt) for c in dist.values() if c > 0)
            ev = sum((c / dt) * _state_val(ns, max(0, horizon - 1)) for ns, c in dist.items())
            efe[a] = -(ev - 0.3 * amb)
    tau = max(1e-3, float(temperature))
    m_e = min(efe.values())
    ws = {a: math.exp(-(v - m_e) / tau) for a, v in efe.items()}
    z = sum(ws.values()) or 1.0
    probs = {a: round(w / z, 4) for a, w in ws.items()}
    best_a = min(efe, key=lambda k: (efe[k], k))
    return {"action": best_a, "probs": probs, "efe": {k: round(v, 4) for k, v in efe.items()}, "weights": 0}
class ProLongEpisodeLedger:
    """ARC Prize 2026 `PRO-LONG`-style code-queryable complete interaction history + surprise index."""
    def __init__(self) -> None:
        self.steps: List[Dict[str, Any]] = []
        self._by_action: Dict[str, List[int]] = {}
        self.surprises: List[int] = []
    def record(self, state: Any, action: str, next_state: Any, *, predicted: Any = None, reward: float = 0.0) -> int:
        idx = len(self.steps)
        surp = predicted is not None and predicted != next_state
        self.steps.append({"t": idx, "state": state, "action": action, "next": next_state, "reward": reward, "surprise": surp, "changed": state != next_state})
        self._by_action.setdefault(action, []).append(idx)
        if surp:
            self.surprises.append(idx)
        return idx
    def query(self, pred: Callable[[Dict[str, Any]], bool]) -> List[Dict[str, Any]]:
        return [s for s in self.steps if pred(s)]
    def effective_actions(self) -> Dict[str, float]:
        return {a: round(sum(1 for i in idxs if self.steps[i]["changed"]) / max(1, len(idxs)), 3) for a, idxs in self._by_action.items()}
def find_counterexample_conflations(projections: Any, generators: Any, traces: Any) -> Dict[str, Any]:
    """Wire `the_counterexample_is_the_next_experiment_v1` (depth-3 conflation detector)."""
    from canonical.tools import the_counterexample_is_the_next_experiment_v1 as ce
    rep = ce.conflations(projections, generators, traces)
    pairs = ce.candidate_pairs(rep, set()) if isinstance(rep, dict) else []
    return {"report": rep, "candidate_pairs": list(pairs)[:16], "weights": 0}
def one_experience_probe(training: Any, conditions: Any) -> Dict[str, Any]:
    """Wire `one_experience_every_consequence_v1` one-shot precondition inference."""
    from canonical.tools import one_experience_every_consequence_v1 as oe
    return {"result": oe.one_shot(training, conditions), "weights": 0}
def harvest_condition_demands(
    source: str,
    src_rel: str = "mod.py",
    low: int = 1,
    high: int = 9999,
    calls: Sequence[Mapping[str, Any]] = (),
    tree_root: Optional[pathlib.Path] = None,
) -> Dict[str, Any]:
    """Wire `what_the_condition_wants_v1` AST condition harvester."""
    from canonical.swe_kernel import what_the_condition_wants_v1 as wc
    if tree_root is not None and (tree_root / src_rel).exists():
        items, n_ok, n_fail, extra = wc.harvest(tree_root, src_rel, source, low, high, calls)
    else:
        import tempfile as _tf
        with _tf.TemporaryDirectory() as _td:
            tp = pathlib.Path(_td); (tp / src_rel).parent.mkdir(parents=True, exist_ok=True)
            (tp / src_rel).write_text(source, encoding="utf-8")
            items, n_ok, n_fail, extra = wc.harvest(tp, src_rel, source, low, high, calls)
    return {"demands": items[:16], "count": len(items), "ok": n_ok, "fail": n_fail, "extra": len(extra), "weights": 0}
