"""Unified Multi-Language Observational-Equivalence SyGuS + EUSolver Synthesizer v1.

Zero-LLM (`model_calls=0`), zero-weight (`parameters_stored=0`), sub-10ms execution-guided
program synthesis engine shared across Python, JavaScript/TypeScript, and C/C++17.

Core mechanisms:
  1. Bottom-Up Observational-Equivalence (OE) Enumeration over live runtime environments
     (collapsing semantically identical ASTs by exact output vector across failing + passing
     frames, preserving minimal AST size).
  2. EUSolver Information-Gain Decision-Tree Predicate Synthesis: discovers the minimal
     general guard separating failing/non-terminating inputs from passing inputs, explicitly
     preferring semantic domain predicates (`is_integer`, `is_finite`, `< 0`, `<= 0`,
     `is_empty`, `is_none`) over brittle exact-literal matches (`x == 0.5`).
  3. Value, Coercion & Conditional (ITE) Expression Synthesis across failing + passing I/O
     examples.
  4. Native 3-Language Code Emission (`python`, `js`, `c`) from ONE unified typed AST.
  5. Plotkin Anti-Unification (`abstract_synthesized_repair`) turning any verified
     synthesized patch into a zero-repo, inspectable, instantly unlearnable external skill.
"""
from __future__ import annotations

import ast
import hashlib
import math
import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

SCHEMA = "brain.oe_sygus_synthesizer.v1"
AUTHORITY = "NONE"

_SENTINEL_ERR = object()


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple[Any, ...]
    size: int
    generality_penalty: int = 0  # Higher = more brittle/literal-overfit


# ---------------------------------------------------------------------------
# 1. Safe Concrete Semantics Evaluator (Python-hosted, JS/C-compatible!)
# ---------------------------------------------------------------------------

def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _eval_expr(expr: Expr, env: Mapping[str, Any]) -> Any:
    op = expr.op
    a = expr.args
    try:
        if op == "var":
            name = a[0]
            return env[name] if name in env else _SENTINEL_ERR
        if op == "const":
            return a[0]
        if op == "len":
            v = _eval_expr(a[0], env)
            if v is _SENTINEL_ERR or not isinstance(v, (str, list, tuple, dict, set)):
                return _SENTINEL_ERR
            return len(v)
        if op == "neg":
            v = _eval_expr(a[0], env)
            if not _is_num(v):
                return _SENTINEL_ERR
            return -v
        if op == "abs":
            v = _eval_expr(a[0], env)
            if not _is_num(v):
                return _SENTINEL_ERR
            return abs(v)
        if op == "trunc":
            v = _eval_expr(a[0], env)
            if not _is_num(v) or not math.isfinite(float(v)):
                return _SENTINEL_ERR
            return math.trunc(v)
        if op == "floor":
            v = _eval_expr(a[0], env)
            if not _is_num(v) or not math.isfinite(float(v)):
                return _SENTINEL_ERR
            return math.floor(v)
        if op == "ceil":
            v = _eval_expr(a[0], env)
            if not _is_num(v) or not math.isfinite(float(v)):
                return _SENTINEL_ERR
            return math.ceil(v)
        if op == "int32_trunc":
            v = _eval_expr(a[0], env)
            if not _is_num(v):
                return _SENTINEL_ERR
            fv = float(v)
            if not math.isfinite(fv):
                return 0
            iv = int(math.trunc(fv)) & 0xFFFFFFFF
            return iv - 0x100000000 if iv >= 0x80000000 else iv
        if op == "strip":
            v = _eval_expr(a[0], env)
            return v.strip() if isinstance(v, str) else _SENTINEL_ERR
        if op == "lstrip":
            v = _eval_expr(a[0], env)
            return v.lstrip() if isinstance(v, str) else _SENTINEL_ERR
        if op == "rstrip":
            v = _eval_expr(a[0], env)
            return v.rstrip() if isinstance(v, str) else _SENTINEL_ERR
        if op == "lower":
            v = _eval_expr(a[0], env)
            return v.lower() if isinstance(v, str) else _SENTINEL_ERR
        if op == "upper":
            v = _eval_expr(a[0], env)
            return v.upper() if isinstance(v, str) else _SENTINEL_ERR

        # Unary semantic domain predicates (general, non-overfitting!)
        if op == "not":
            v = _eval_expr(a[0], env)
            return (not bool(v)) if isinstance(v, bool) else _SENTINEL_ERR
        if op == "is_true":
            v = _eval_expr(a[0], env)
            return (v is True) if isinstance(v, bool) else _SENTINEL_ERR
        if op == "is_false":
            v = _eval_expr(a[0], env)
            return (v is False) if isinstance(v, bool) else _SENTINEL_ERR
        if op == "is_bool":
            v = _eval_expr(a[0], env)
            return isinstance(v, bool) if v is not _SENTINEL_ERR else _SENTINEL_ERR
        if op == "not_bool":
            v = _eval_expr(a[0], env)
            return (not isinstance(v, bool)) if v is not _SENTINEL_ERR else _SENTINEL_ERR
        if op == "is_str":
            v = _eval_expr(a[0], env)
            return isinstance(v, str) if v is not _SENTINEL_ERR else _SENTINEL_ERR
        if op == "not_str":
            v = _eval_expr(a[0], env)
            return (not isinstance(v, str)) if v is not _SENTINEL_ERR else _SENTINEL_ERR
        if op == "has_ctrl":
            v = _eval_expr(a[0], env)
            return any(ord(c) < 32 or ord(c) == 127 for c in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_space":
            v = _eval_expr(a[0], env)
            return any(c.isspace() for c in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_ctrl_or_space":
            v = _eval_expr(a[0], env)
            return any(ord(c) <= 32 or ord(c) == 127 or c.isspace() for c in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_non_ascii":
            v = _eval_expr(a[0], env)
            return any(ord(c) > 127 for c in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_outer_ws":
            v = _eval_expr(a[0], env)
            return (len(v) > 0 and v != v.strip()) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_newline":
            v = _eval_expr(a[0], env)
            return ("\n" in v or "\r" in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_null_byte":
            v = _eval_expr(a[0], env)
            return ("\x00" in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_digit":
            v = _eval_expr(a[0], env)
            return any(c.isdigit() for c in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_upper":
            v = _eval_expr(a[0], env)
            return any(c.isupper() for c in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "is_digits":
            v = _eval_expr(a[0], env)
            return (len(v) > 0 and v.isdigit()) if isinstance(v, str) else _SENTINEL_ERR
        if op == "first_islower":
            v = _eval_expr(a[0], env)
            return (len(v) > 0 and v[0].islower()) if isinstance(v, str) else _SENTINEL_ERR
        if op == "first_isupper":
            v = _eval_expr(a[0], env)
            return (len(v) > 0 and v[0].isupper()) if isinstance(v, str) else _SENTINEL_ERR
        if op == "has_char_range":
            v = _eval_expr(a[0], env)
            lo_c, hi_c = int(a[1]), int(a[2])
            return any(lo_c <= ord(c) <= hi_c for c in v) if isinstance(v, str) else _SENTINEL_ERR
        if op == "is_none":
            v = _eval_expr(a[0], env)
            return (v is None) if v is not _SENTINEL_ERR else _SENTINEL_ERR
        if op == "is_not_none":
            v = _eval_expr(a[0], env)
            return (v is not None) if v is not _SENTINEL_ERR else _SENTINEL_ERR
        if op == "is_nan":
            v = _eval_expr(a[0], env)
            if v is _SENTINEL_ERR:
                return _SENTINEL_ERR
            if isinstance(v, float):
                return math.isnan(v)
            return False if _is_num(v) else _SENTINEL_ERR
        if op == "is_finite":
            v = _eval_expr(a[0], env)
            if not _is_num(v):
                return False if v is not _SENTINEL_ERR else _SENTINEL_ERR
            return math.isfinite(float(v))
        if op == "not_finite":
            v = _eval_expr(a[0], env)
            if v is _SENTINEL_ERR:
                return _SENTINEL_ERR
            if not _is_num(v):
                return True
            return not math.isfinite(float(v))
        if op == "is_integer":
            v = _eval_expr(a[0], env)
            if v is _SENTINEL_ERR:
                return _SENTINEL_ERR
            if isinstance(v, bool) or not _is_num(v):
                return False
            fv = float(v)
            return math.isfinite(fv) and fv.is_integer()
        if op == "not_integer":
            v = _eval_expr(a[0], env)
            if v is _SENTINEL_ERR:
                return _SENTINEL_ERR
            if isinstance(v, bool) or not _is_num(v):
                return True
            fv = float(v)
            return (not math.isfinite(fv)) or (not fv.is_integer())
        if op == "is_empty":
            v = _eval_expr(a[0], env)
            if isinstance(v, (str, list, tuple, dict, set)):
                return len(v) == 0
            return _SENTINEL_ERR
        if op == "not_empty":
            v = _eval_expr(a[0], env)
            if isinstance(v, (str, list, tuple, dict, set)):
                return len(v) > 0
            return _SENTINEL_ERR

        # Binary ops
        lv = _eval_expr(a[0], env)
        rv = _eval_expr(a[1], env)
        if lv is _SENTINEL_ERR or rv is _SENTINEL_ERR:
            return _SENTINEL_ERR

        if op == "and":
            return (bool(lv) and bool(rv)) if (isinstance(lv, bool) and isinstance(rv, bool)) else _SENTINEL_ERR
        if op == "or":
            return (bool(lv) or bool(rv)) if (isinstance(lv, bool) and isinstance(rv, bool)) else _SENTINEL_ERR

        if op in ("<", "<=", ">", ">="):
            if not (_is_num(lv) and _is_num(rv)):
                return _SENTINEL_ERR
            if isinstance(lv, float) and math.isnan(lv):
                return False
            if isinstance(rv, float) and math.isnan(rv):
                return False
            if op == "<":
                return lv < rv
            if op == "<=":
                return lv <= rv
            if op == ">":
                return lv > rv
            return lv >= rv
        if op == "==":
            if type(lv) is bool and type(rv) is not bool:
                return False
            if type(rv) is bool and type(lv) is not bool:
                return False
            return lv == rv
        if op == "!=":
            if type(lv) is bool and type(rv) is not bool:
                return True
            if type(rv) is bool and type(lv) is not bool:
                return True
            return lv != rv

        if op == "+":
            if _is_num(lv) and _is_num(rv):
                return lv + rv
            if isinstance(lv, str) and isinstance(rv, str) and len(lv) + len(rv) <= 256:
                return lv + rv
            return _SENTINEL_ERR
        if op == "-":
            return (lv - rv) if (_is_num(lv) and _is_num(rv)) else _SENTINEL_ERR
        if op == "*":
            return (lv * rv) if (_is_num(lv) and _is_num(rv)) else _SENTINEL_ERR
        if op == "//":
            if _is_num(lv) and _is_num(rv) and rv != 0 and math.isfinite(float(lv)) and math.isfinite(float(rv)):
                return lv // rv
            return _SENTINEL_ERR
        if op == "%":
            if _is_num(lv) and _is_num(rv) and rv != 0 and math.isfinite(float(lv)) and math.isfinite(float(rv)):
                return lv % rv
            return _SENTINEL_ERR
        if op == "min":
            return min(lv, rv) if (_is_num(lv) and _is_num(rv) and not (math.isnan(float(lv)) or math.isnan(float(rv)))) else _SENTINEL_ERR
        if op == "max":
            return max(lv, rv) if (_is_num(lv) and _is_num(rv) and not (math.isnan(float(lv)) or math.isnan(float(rv)))) else _SENTINEL_ERR
        if op == "in":
            if isinstance(lv, str) and isinstance(rv, str):
                return lv in rv
            if isinstance(rv, (list, tuple, set, dict)):
                return lv in rv
            return _SENTINEL_ERR
        if op == "not_in":
            if isinstance(lv, str) and isinstance(rv, str):
                return lv not in rv
            if isinstance(rv, (list, tuple, set, dict)):
                return lv not in rv
            return _SENTINEL_ERR
        if op == "startswith":
            return rv.startswith(lv) if (isinstance(lv, str) and isinstance(rv, str)) else _SENTINEL_ERR
        if op == "endswith":
            return rv.endswith(lv) if (isinstance(lv, str) and isinstance(rv, str)) else _SENTINEL_ERR
        if op == "ite":
            cv = _eval_expr(a[0], env)
            if not isinstance(cv, bool):
                return _SENTINEL_ERR
            return _eval_expr(a[1] if cv else a[2], env)
    except Exception:
        return _SENTINEL_ERR
    return _SENTINEL_ERR


def _sig_atom(v: Any) -> tuple[str, Any]:
    if v is None:
        return ("none", None)
    if isinstance(v, bool):
        return ("bool", v)
    if isinstance(v, int):
        return ("num", float(v))
    if isinstance(v, float):
        if math.isnan(v):
            return ("nan", "nan")
        if math.isinf(v):
            return ("inf", "+" if v > 0 else "-")
        return ("num", round(v, 9))
    if isinstance(v, str):
        return ("str", v)
    return ("other", repr(v)[:64])


def _sig_vec(vals: Sequence[Any]) -> tuple[tuple[str, Any], ...]:
    return tuple(_sig_atom(v) for v in vals)


# ---------------------------------------------------------------------------
# 2. Native 3-Language AST Emitter (`python`, `js`, `c`)
# ---------------------------------------------------------------------------

def emit_expr(expr: Expr, lang: str = "python") -> str:
    """Emit clean, idiomatic code for `expr` in Python, JavaScript, or C."""
    op = expr.op
    a = expr.args
    lg = lang.lower()

    if op == "var":
        vname = str(a[0])
        if vname.startswith("__len__:"):
            inner = vname[8:]
            if lg == "python":
                return f"len({inner})"
            if lg == "js":
                return f"{inner}.length"
            return f"strlen({inner})"
        return vname
    if op == "const":
        v = a[0]
        if v is None:
            return {"python": "None", "js": "null", "c": "NULL"}[lg]
        if isinstance(v, bool):
            if lg == "python":
                return "True" if v else "False"
            return "true" if v else "false"
        if isinstance(v, str):
            return repr(v) if lg == "python" else '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
        return str(v)

    if op == "len":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"len({s})"
        if lg == "js":
            return f"{s}.length"
        return f"strlen({s})"
    if op == "neg":
        return f"-({emit_expr(a[0], lg)})"
    if op == "abs":
        s = emit_expr(a[0], lg)
        return {"python": f"abs({s})", "js": f"Math.abs({s})", "c": f"fabs({s})"}[lg]
    if op == "trunc":
        s = emit_expr(a[0], lg)
        return {"python": f"int({s})", "js": f"Math.trunc({s})", "c": f"((int)({s}))"}[lg]
    if op == "floor":
        s = emit_expr(a[0], lg)
        return {"python": f"math.floor({s})", "js": f"Math.floor({s})", "c": f"floor({s})"}[lg]
    if op == "ceil":
        s = emit_expr(a[0], lg)
        return {"python": f"math.ceil({s})", "js": f"Math.ceil({s})", "c": f"ceil({s})"}[lg]
    if op == "int32_trunc":
        s = emit_expr(a[0], lg)
        return {"python": f"int({s})", "js": f"({s} | 0)", "c": f"((int)({s}))"}[lg]
    if op == "strip":
        s = emit_expr(a[0], lg)
        return f"{s}.strip()" if lg == "python" else f"{s}.trim()"
    if op == "lstrip":
        s = emit_expr(a[0], lg)
        return f"{s}.lstrip()" if lg == "python" else f"{s}.trimStart()"
    if op == "rstrip":
        s = emit_expr(a[0], lg)
        return f"{s}.rstrip()" if lg == "python" else f"{s}.trimEnd()"
    if op == "lower":
        s = emit_expr(a[0], lg)
        return f"{s}.lower()" if lg == "python" else f"{s}.toLowerCase()"
    if op == "upper":
        s = emit_expr(a[0], lg)
        return f"{s}.upper()" if lg == "python" else f"{s}.toUpperCase()"

    if op == "not":
        s = emit_expr(a[0], lg)
        return f"(not ({s}))" if lg == "python" else f"!({s})"
    if op == "is_true":
        s = emit_expr(a[0], lg)
        return f"bool({s})" if lg == "python" else f"({s} === true)" if lg == "js" else f"(({s}) != 0)"
    if op == "is_false":
        s = emit_expr(a[0], lg)
        return f"(not {s})" if lg == "python" else f"(!{s})"
    if op == "is_bool":
        s = emit_expr(a[0], lg)
        return {"python": f"isinstance({s}, bool)", "js": f"(typeof {s} === 'boolean')", "c": "0"}[lg]
    if op == "not_bool":
        s = emit_expr(a[0], lg)
        return {"python": f"(not isinstance({s}, bool))", "js": f"(typeof {s} !== 'boolean')", "c": "1"}[lg]
    if op == "is_str":
        s = emit_expr(a[0], lg)
        return {"python": f"isinstance({s}, str)", "js": f"(typeof {s} === 'string')", "c": "1"}[lg]
    if op == "not_str":
        s = emit_expr(a[0], lg)
        return {"python": f"(not isinstance({s}, str))", "js": f"(typeof {s} !== 'string')", "c": "0"}[lg]
    if op == "has_ctrl":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"any(ord(c) < 32 or ord(c) == 127 for c in {s})"
        if lg == "js":
            return f"/[\\x00-\\x1f\\x7f]/.test({s})"
        return f"(strpbrk({s}, \"\\t\\n\\r\") != NULL)"
    if op == "has_space":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"any(c.isspace() for c in {s})"
        if lg == "js":
            return f"/\\s/.test({s})"
        return f"(strpbrk({s}, \" \\t\\n\\r\\f\\v\") != NULL)"
    if op == "has_ctrl_or_space":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"any(ord(c) <= 32 or ord(c) == 127 or c.isspace() for c in {s})"
        if lg == "js":
            return f"/[\\x00-\\x20\\x7f\\s]/.test({s})"
        return f"(strpbrk({s}, \" \\t\\n\\r\\f\\v\") != NULL)"
    if op == "has_non_ascii":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"any(ord(c) > 127 for c in {s})"
        if lg == "js":
            return f"/[^\\x00-\\x7f]/.test({s})"
        return f"(({s})[0] < 0)"
    if op == "has_outer_ws":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"(len({s}) > 0 and {s} != {s}.strip())"
        if lg == "js":
            return f"({s}.length > 0 && {s} !== {s}.trim())"
        return f"(({s})[0] == ' ')"
    if op == "has_newline":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"('\\n' in {s} or '\\r' in {s})"
        if lg == "js":
            return f"/[\\r\\n]/.test({s})"
        return f"(strpbrk({s}, \"\\r\\n\") != NULL)"
    if op == "has_null_byte":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"('\\x00' in {s})"
        if lg == "js":
            return f"{s}.includes('\\x00')"
        return "0"
    if op == "has_digit":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"any(c.isdigit() for c in {s})"
        if lg == "js":
            return f"/[0-9]/.test({s})"
        return f"(strpbrk({s}, \"0123456789\") != NULL)"
    if op == "has_upper":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"any(c.isupper() for c in {s})"
        if lg == "js":
            return f"/[A-Z]/.test({s})"
        return f"(strpbrk({s}, \"ABCDEFGHIJKLMNOPQRSTUVWXYZ\") != NULL)"
    if op == "is_digits":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"(len({s}) > 0 and {s}.isdigit())"
        if lg == "js":
            return f"/^[0-9]+$/.test({s})"
        return "0"
    if op == "first_islower":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"(len({s}) > 0 and {s}[0].islower())"
        if lg == "js":
            return f"/^[a-z]/.test({s})"
        return "0"
    if op == "first_isupper":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"(len({s}) > 0 and {s}[0].isupper())"
        if lg == "js":
            return f"/^[A-Z]/.test({s})"
        return "0"
    if op == "has_char_range":
        s = emit_expr(a[0], lg)
        lo_c, hi_c = int(a[1]), int(a[2])
        if lg == "python":
            return f"any({lo_c} <= ord(c) <= {hi_c} for c in {s})"
        if lg == "js":
            return f"/[\\x{lo_c:02x}-\\x{hi_c:02x}]/.test({s})" if hi_c <= 0xFF else f"/[\\u{lo_c:04x}-\\u{hi_c:04x}]/.test({s})"
        return "0"
    if op == "is_none":
        s = emit_expr(a[0], lg)
        return {"python": f"{s} is None", "js": f"{s} == null", "c": f"{s} == NULL"}[lg]
    if op == "is_not_none":
        s = emit_expr(a[0], lg)
        return {"python": f"{s} is not None", "js": f"{s} != null", "c": f"{s} != NULL"}[lg]
    if op == "is_nan":
        s = emit_expr(a[0], lg)
        return {"python": f"math.isnan({s})", "js": f"Number.isNaN({s})", "c": f"isnan({s})"}[lg]
    if op == "is_finite":
        s = emit_expr(a[0], lg)
        return {"python": f"math.isfinite({s})", "js": f"Number.isFinite({s})", "c": f"isfinite({s})"}[lg]
    if op == "not_finite":
        s = emit_expr(a[0], lg)
        return {"python": f"(not math.isfinite({s}))", "js": f"!Number.isFinite({s})", "c": f"!isfinite({s})"}[lg]
    if op == "is_integer":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"(isinstance({s}, int) and not isinstance({s}, bool))"
        if lg == "js":
            return f"Number.isInteger({s})"
        return f"(floor({s}) == ({s}))"
    if op == "not_integer":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"(not (isinstance({s}, int) and not isinstance({s}, bool)))"
        if lg == "js":
            return f"!Number.isInteger({s})"
        return f"(floor({s}) != ({s}))"
    if op == "is_empty":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"len({s}) == 0"
        if lg == "js":
            return f"{s}.length === 0"
        return f"strlen({s}) == 0"
    if op == "not_empty":
        s = emit_expr(a[0], lg)
        if lg == "python":
            return f"len({s}) > 0"
        if lg == "js":
            return f"{s}.length > 0"
        return f"strlen({s}) > 0"

    if op == "and":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return f"({l} and {r})" if lg == "python" else f"({l} && {r})"
    if op == "or":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return f"({l} or {r})" if lg == "python" else f"({l} || {r})"
    if op in ("<", "<=", ">", ">=", "+", "-", "*", "%"):
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return f"({l} {op} {r})"
    if op == "//":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        if lg == "python":
            return f"({l} // {r})"
        if lg == "js":
            return f"Math.floor(({l}) / ({r}))"
        return f"(({l}) / ({r}))"
    if op == "==":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        eq = "===" if lg == "js" else "=="
        return f"({l} {eq} {r})"
    if op == "!=":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        neq = "!==" if lg == "js" else "!="
        return f"({l} {neq} {r})"
    if op == "min":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return {"python": f"min({l}, {r})", "js": f"Math.min({l}, {r})", "c": f"(({l}) < ({r}) ? ({l}) : ({r}))"}[lg]
    if op == "max":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return {"python": f"max({l}, {r})", "js": f"Math.max({l}, {r})", "c": f"(({l}) > ({r}) ? ({l}) : ({r}))"}[lg]
    if op == "in":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return f"({l} in {r})" if lg == "python" else f"{r}.includes({l})"
    if op == "not_in":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return f"({l} not in {r})" if lg == "python" else f"!{r}.includes({l})"
    if op == "startswith":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return f"{r}.startswith({l})" if lg == "python" else f"{r}.startsWith({l})"
    if op == "endswith":
        l, r = emit_expr(a[0], lg), emit_expr(a[1], lg)
        return f"{r}.endswith({l})" if lg == "python" else f"{r}.endsWith({l})"
    if op == "ite":
        c, t, e = emit_expr(a[0], lg), emit_expr(a[1], lg), emit_expr(a[2], lg)
        if lg == "python":
            return f"({t} if {c} else {e})"
        return f"(({c}) ? ({t}) : ({e}))"
    raise ValueError(f"Unsupported op: {op}")


# ---------------------------------------------------------------------------
# 3. EUSolver Decision-Tree Predicate Synthesizer (Separating Fail vs Pass!)
# ---------------------------------------------------------------------------

def _normalize_envs(envs: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for e in envs:
        d: dict[str, Any] = {}
        for k, v in e.items():
            if not isinstance(k, str) or not k:
                continue
            if v == "__NaN__":
                d[k] = float("nan")
            elif v == "__Inf__":
                d[k] = float("inf")
            elif v == "__NegInf__":
                d[k] = float("-inf")
            elif v is None or isinstance(v, (bool, int, float, str, list, tuple)):
                d[k] = v
        if d:
            out.append(d)
    return out


def synthesize_separating_predicates(
    failing_envs: Sequence[Mapping[str, Any]],
    passing_envs: Sequence[Mapping[str, Any]],
    *,
    lang: str = "python",
    extra_consts: Sequence[Any] = (),
    max_results: int = 8,
) -> list[dict[str, Any]]:
    """Synthesize minimal, general separating guards: True on ALL failing, False on ALL passing.

    Uses bottom-up observational-equivalence predicate pruning + EUSolver entropy-guided
    disjunctive/conjunctive decision-tree synthesis. Penalizes exact-literal overfitting
    so semantic domain guards (`!Number.isInteger(size)`, `!Number.isFinite(size)`, `size < 0`)
    always outrank brittle equality checks (`size === 0.5`).
    """
    f_envs = _normalize_envs(failing_envs)
    p_envs = _normalize_envs(passing_envs)
    if not f_envs or not p_envs:
        return []

    all_envs = f_envs + p_envs
    n_f = len(f_envs)
    n_p = len(p_envs)
    target_bits = tuple([True] * n_f + [False] * n_p)

    # Candidate variables present across all failing envs and at least 80% of passing envs
    # (prevents 1 huge non-scalarized passing input from wiping out the primary parameter!)
    _min_p_cov = max(1, int(0.8 * len(p_envs)))
    shared_vars = sorted(
        (
            k for k in set(f_envs[0].keys())
            if all(k in e for e in f_envs)
            and sum(1 for e in p_envs if k in e) >= _min_p_cov
            and not any(b in k.lower() for b in ("pytest_", "_pytest", "conftest", "unittest", "plugin_name"))
        ),
        key=lambda k: (1 if k.startswith("__len__:") else 0, k),
    )
    if not shared_vars:
        return []
    # Keep passing envs that bind every shared variable (all_envs stays dense & exact)
    p_envs = [e for e in p_envs if all(k in e for k in shared_vars)]
    if not p_envs:
        return []
    all_envs = f_envs + p_envs
    n_p = len(p_envs)
    target_bits = tuple([True] * n_f + [False] * n_p)

    # Build OE-pruned atomic boolean predicate pool: bit_tuple -> (rank_tuple, Expr)
    # Also preserve ALL distinct exact single-predicate separators (`bt == target_bits`)
    # so downstream Def-Use Locality can pick the freshest variable instead of collapsing to 1!
    pred_pool: dict[tuple[bool, ...], tuple[tuple[int, int, str], Expr]] = {}
    exact_single_hits: list[tuple[tuple[int, int, str], Expr]] = []
    exact_single_codes: set[str] = set()

    def _add_pred(ex: Expr) -> None:
        bits: list[bool] = []
        for env in all_envs:
            v = _eval_expr(ex, env)
            if not isinstance(v, bool):
                return
            bits.append(v)
        bt = tuple(bits)
        # Skip constant all-True / all-False predicates
        if all(bt) or not any(bt):
            return
        code = emit_expr(ex, lang)
        rank = (ex.generality_penalty, ex.size, code)
        if bt == target_bits and code not in exact_single_codes:
            exact_single_codes.add(code)
            exact_single_hits.append((rank, ex))
        if bt not in pred_pool or rank < pred_pool[bt][0]:
            pred_pool[bt] = (rank, ex)

    # Generate atomic predicates per variable
    num_bounds = [0, 1, -1]
    for c in extra_consts[:6]:
        if _is_num(c) and c not in num_bounds:
            num_bounds.append(c)

    for vname in shared_vars[:12]:
        vexpr = Expr("var", (vname,), 1, 0)
        sample_vals = [e[vname] for e in all_envs]
        f_vals = [e[vname] for e in f_envs]
        p_vals = [e[vname] for e in p_envs]
        has_none = any(v is None for v in sample_vals)
        has_bool = any(isinstance(v, bool) for v in sample_vals)
        has_num = any(_is_num(v) for v in sample_vals)
        has_str = any(isinstance(v, str) for v in sample_vals)
        has_seq = any(isinstance(v, (str, list, tuple)) for v in sample_vals)

        if has_none:
            _add_pred(Expr("is_none", (vexpr,), 2, 0))
            _add_pred(Expr("is_not_none", (vexpr,), 2, 0))

        if has_bool:
            _add_pred(Expr("is_true", (vexpr,), 1, 0))
            _add_pred(Expr("is_false", (vexpr,), 2, 0))
            if not all(isinstance(v, bool) for v in sample_vals):
                _add_pred(Expr("is_bool", (vexpr,), 2, 0))
                _add_pred(Expr("not_bool", (vexpr,), 2, 0))

        if has_num:
            # High-generality domain predicates (penalty = 0!)
            _add_pred(Expr("not_integer", (vexpr,), 2, 0))
            _add_pred(Expr("is_integer", (vexpr,), 2, 0))
            _add_pred(Expr("not_finite", (vexpr,), 2, 0))
            _add_pred(Expr("is_finite", (vexpr,), 2, 0))
            _add_pred(Expr("is_nan", (vexpr,), 2, 0))
            # Data-driven multi-sample numeric threshold discovery (strict MDL: requires >=2 distinct fail & pass vals!)
            local_bounds = list(num_bounds)
            f_nums = sorted({float(v) for v in f_vals if _is_num(v) and math.isfinite(float(v))})
            p_nums = sorted({float(v) for v in p_vals if _is_num(v) and math.isfinite(float(v))})
            mdl_bounds: set[Any] = set()
            if len(f_nums) >= 2 and len(p_nums) >= 2:
                if p_nums[-1] < f_nums[0]:
                    b_val = int(p_nums[-1]) if p_nums[-1].is_integer() else p_nums[-1]
                    mdl_bounds.add(b_val)
                    if b_val not in local_bounds:
                        local_bounds.append(b_val)
                elif f_nums[-1] < p_nums[0]:
                    b_val = int(p_nums[0]) if p_nums[0].is_integer() else p_nums[0]
                    mdl_bounds.add(b_val)
                    if b_val not in local_bounds:
                        local_bounds.append(b_val)
            for b in local_bounds:
                pen = 0 if b == 0 else (1 if (b in (1, -1) or b in mdl_bounds) else 3)
                bexpr = Expr("const", (b,), 1, pen)
                for cmp_op in ("<", "<=", ">", ">="):
                    _add_pred(Expr(cmp_op, (vexpr, bexpr), 3, pen))
                # Equality against exact numbers gets higher generality penalty than domain predicates
                eq_pen = 2 if b in (0, 1, -1) else 6
                _add_pred(Expr("==", (vexpr, bexpr), 3, eq_pen))
                _add_pred(Expr("!=", (vexpr, bexpr), 3, eq_pen))

        if has_seq:
            _add_pred(Expr("is_empty", (vexpr,), 2, 0))
            _add_pred(Expr("not_empty", (vexpr,), 2, 0))
            len_expr = Expr("len", (vexpr,), 2, 0)
            for lb in (1, 2):
                lb_e = Expr("const", (lb,), 1, 1)
                _add_pred(Expr("<", (len_expr, lb_e), 4, 1))
                _add_pred(Expr(">", (len_expr, lb_e), 4, 1))

        if has_str:
            if not all(isinstance(v, str) for v in sample_vals):
                _add_pred(Expr("is_str", (vexpr,), 2, 0))
                _add_pred(Expr("not_str", (vexpr,), 2, 0))
            # Universal algebraic character-class quantifier predicates (zero domain hardcoding!)
            for sop in (
                "has_ctrl",
                "has_space",
                "has_ctrl_or_space",
                "has_non_ascii",
                "has_outer_ws",
                "has_newline",
                "has_null_byte",
                "has_digit",
                "has_upper",
                "is_digits",
                "first_islower",
                "first_isupper",
            ):
                _add_pred(Expr(sop, (vexpr,), 2, 0))
            # Data-driven codepoint-interval separation (strict MDL: requires >=2 distinct failing strings!)
            f_strs = [v for v in f_vals if isinstance(v, str)]
            p_strs = [v for v in p_vals if isinstance(v, str)]
            if len(set(f_strs)) >= 2 and p_strs:
                p_ords = {ord(ch) for s in p_strs for ch in s}
                witness_ords = sorted({ord(ch) for s in f_strs for ch in s if ord(ch) not in p_ords})
                if len(witness_ords) >= 2:
                    lo_o, hi_o = witness_ords[0], witness_ords[-1]
                    if lo_o < hi_o and all(not (lo_o <= po <= hi_o) for po in p_ords):
                        _add_pred(Expr("has_char_range", (vexpr, lo_o, hi_o), 3, 1))
            for c in extra_consts[:6]:
                if isinstance(c, str) and len(c) >= 2:
                    cexpr = Expr("const", (c,), 1, 2)
                    _add_pred(Expr("in", (cexpr, vexpr), 3, 2))
                    _add_pred(Expr("startswith", (cexpr, vexpr), 3, 2))
                    _add_pred(Expr("endswith", (cexpr, vexpr), 3, 2))

    # Pairwise variable comparisons (e.g. a < b, a <= b, a > b, va in vb)
    num_vars = [vn for vn in shared_vars[:8] if all(_is_num(e[vn]) for e in all_envs)]
    for i in range(len(num_vars)):
        for j in range(i + 1, len(num_vars)):
            va = Expr("var", (num_vars[i],), 1, 0)
            vb = Expr("var", (num_vars[j],), 1, 0)
            for cmp_op in ("<", "<=", ">", ">=", "==", "!="):
                _add_pred(Expr(cmp_op, (va, vb), 3, 0))
    seq_vars = [vn for vn in shared_vars[:8] if all(isinstance(e[vn], (str, list, tuple)) for e in all_envs)]
    for vn_elem in shared_vars[:8]:
        for vn_cont in seq_vars:
            if vn_elem == vn_cont:
                continue
            ve = Expr("var", (vn_elem,), 1, 0)
            vc = Expr("var", (vn_cont,), 1, 0)
            _add_pred(Expr("in", (ve, vc), 3, 0))
            _add_pred(Expr("not_in", (ve, vc), 3, 0))

    solutions: list[tuple[tuple[int, int, str], Expr]] = []
    seen_codes: set[str] = set()

    def _record_sol(ex: Expr) -> None:
        code = emit_expr(ex, lang)
        if code not in seen_codes:
            seen_codes.add(code)
            solutions.append(((ex.generality_penalty, ex.size, code), ex))

    # 1. Exact single-predicate separators (keep ALL distinct minimal exact separators!)
    if target_bits in pred_pool:
        _record_sol(pred_pool[target_bits][1])
    for _rk_e, _ex_e in sorted(exact_single_hits, key=lambda t: t[0])[: max(16, max_results * 3)]:
        _record_sol(_ex_e)
    # Check 2-predicate OR / AND combinations (OE-pruned!)
    items = sorted(pred_pool.items(), key=lambda kv: kv[1][0])[:48]

    # Disjunctions `P1 || P2` where neither fires on ANY passing env (zero false positives!)
    safe_disjuncts = [
        (bt, ex) for bt, (_rk, ex) in items
        if not any(bt[n_f:]) and any(bt[:n_f])
    ]
    for i in range(len(safe_disjuncts)):
        bt1, ex1 = safe_disjuncts[i]
        if bt1 == target_bits:
            _record_sol(ex1)
            continue
        for j in range(i + 1, len(safe_disjuncts)):
            bt2, ex2 = safe_disjuncts[j]
            comb = tuple(a or b for a, b in zip(bt1, bt2))
            if comb == target_bits:
                _record_sol(Expr("or", (ex1, ex2), ex1.size + ex2.size + 1, ex1.generality_penalty + ex2.generality_penalty))

    # Conjunctions `P1 && P2` where both hold on ALL failing envs (zero false negatives!)
    safe_conjuncts = [
        (bt, ex) for bt, (_rk, ex) in items
        if all(bt[:n_f]) and not all(bt[n_f:])
    ]
    for i in range(len(safe_conjuncts)):
        bt1, ex1 = safe_conjuncts[i]
        if bt1 == target_bits:
            _record_sol(ex1)
            continue
        for j in range(i + 1, len(safe_conjuncts)):
            bt2, ex2 = safe_conjuncts[j]
            comb = tuple(a and b for a, b in zip(bt1, bt2))
            if comb == target_bits:
                _record_sol(Expr("and", (ex1, ex2), ex1.size + ex2.size + 1, ex1.generality_penalty + ex2.generality_penalty))

    # 3. Greedy EUSolver Set-Cover / Decision-Tree (up to 3 disjuncts covering all failing envs!)
    if not solutions and safe_disjuncts:
        uncovered = set(range(n_f))
        chosen: list[Expr] = []
        for _step in range(3):
            if not uncovered:
                break
            best_pick: tuple[int, tuple[int, int, str], set[int], Expr] | None = None
            for bt, ex in safe_disjuncts:
                cov = {idx for idx in uncovered if bt[idx]}
                if not cov:
                    continue
                cand_score = (-len(cov), (ex.generality_penalty, ex.size, emit_expr(ex, lang)), cov, ex)
                if best_pick is None or (cand_score[0], cand_score[1]) < (best_pick[0], best_pick[1]):
                    best_pick = cand_score
            if best_pick is None:
                break
            uncovered -= best_pick[2]
            chosen.append(best_pick[3])
        if not uncovered and chosen:
            acc = chosen[0]
            for nxt in chosen[1:]:
                acc = Expr("or", (acc, nxt), acc.size + nxt.size + 1, acc.generality_penalty + nxt.generality_penalty)
            _record_sol(acc)

    solutions.sort(key=lambda x: x[0])
    out: list[dict[str, Any]] = []
    for rk, ex in solutions[:max_results]:
        out.append({
            "code": emit_expr(ex, lang),
            "expr": ex,
            "size": ex.size,
            "generality_penalty": ex.generality_penalty,
            "lang": lang,
        })
    return out


# ---------------------------------------------------------------------------
# 4. OE-SyGuS Value / Coercion / ITE Expression Synthesizer
# ---------------------------------------------------------------------------

def synthesize_value_expressions(
    examples: Sequence[tuple[Mapping[str, Any], Any]],
    *,
    lang: str = "python",
    extra_consts: Sequence[Any] = (),
    max_results: int = 8,
) -> list[dict[str, Any]]:
    """Bottom-up Observational-Equivalence SyGuS synthesizer for value/coercion expressions.

    Given concrete `(env, expected_value)` pairs across failing + passing inputs, enumerates
    minimal expressions matching ALL pairs exactly (including `trunc`/`floor`/`ceil`/`| 0`/
    arithmetic/string ops and EUSolver ITE branches when needed).
    """
    if not examples:
        return []
    envs = _normalize_envs([e for e, _ in examples])
    if len(envs) != len(examples):
        return []
    targets = [t for _, t in examples]
    target_sig = _sig_vec(targets)

    shared_vars = sorted(
        k for k in set(envs[0].keys())
        if all(k in e for e in envs)
        and not any(b in k.lower() for b in ("pytest_", "_pytest", "conftest", "unittest", "plugin_name"))
    )

    pool: dict[tuple[tuple[str, Any], ...], tuple[tuple[int, int, str], Expr, tuple[Any, ...]]] = {}
    solutions: list[tuple[tuple[int, int, str], Expr]] = []
    seen_codes: set[str] = set()

    def _register(ex: Expr) -> None:
        vals: list[Any] = []
        for env in envs:
            v = _eval_expr(ex, env)
            if v is _SENTINEL_ERR:
                return
            if isinstance(v, str) and len(v) > 256:
                return
            vals.append(v)
        vt = tuple(vals)
        sk = _sig_vec(vt)
        code = emit_expr(ex, lang)
        rk = (ex.generality_penalty, ex.size, code)
        if sk == target_sig and code not in seen_codes:
            if ex.op != "const" or len(set(_sig_atom(t) for t in targets)) == 1:
                seen_codes.add(code)
                solutions.append((rk, ex))
        if sk not in pool or rk < pool[sk][0]:
            pool[sk] = (rk, ex, vt)

    # Level 0: variables & constants
    for vn in shared_vars[:12]:
        _register(Expr("var", (vn,), 1, 0))
    consts: list[Any] = [0, 1, -1, 2, ""]
    for c in extra_consts[:6]:
        if (c is None or isinstance(c, (bool, int, float, str))) and c not in consts:
            consts.append(c)
    for c in consts:
        _register(Expr("const", (c,), 1, 1 if c in (0, 1, "") else 2))

    # Level 1: unary coercions & normalizers
    lvl0 = list(pool.values())[:28]
    for _rk, node, vt in lvl0:
        if node.op == "const":
            continue
        if all(_is_num(v) for v in vt):
            for uop in ("trunc", "floor", "ceil", "int32_trunc", "abs", "neg"):
                _register(Expr(uop, (node,), node.size + 1, node.generality_penalty))
        elif all(isinstance(v, str) for v in vt):
            for uop in ("strip", "lstrip", "rstrip", "lower", "upper", "len"):
                _register(Expr(uop, (node,), node.size + 1, node.generality_penalty))

    # Level 2: binary ops (OE-pruned)
    lvl1 = sorted(pool.values(), key=lambda x: x[0])[:28]
    num_items = [x for x in lvl1 if all(_is_num(v) for v in x[2])]
    str_items = [x for x in lvl1 if all(isinstance(v, str) for v in x[2])]

    for i, (_rka, na, _va) in enumerate(num_items[:14]):
        for j, (_rkb, nb, _vb) in enumerate(num_items[:14]):
            if na.op == "const" and nb.op == "const":
                continue
            if i <= j:
                for bop in ("+", "*", "min", "max"):
                    _register(Expr(bop, (na, nb), na.size + nb.size + 1, na.generality_penalty + nb.generality_penalty))
            if i != j:
                for bop in ("-", "//", "%"):
                    _register(Expr(bop, (na, nb), na.size + nb.size + 1, na.generality_penalty + nb.generality_penalty))

    # Level 2b (if still unsolved): nested clamp/arithmetic/unary abs over OE-pruned Level 2 numbers
    if not solutions:
        lvl2_num = [x for x in sorted(pool.values(), key=lambda x: x[0])[:24] if all(_is_num(v) for v in x[2])]
        for _rka, na, _va in lvl2_num[:12]:
            if na.op in ("+", "-", "*"):
                _register(Expr("abs", (na,), na.size + 1, na.generality_penalty))
            if na.op not in ("min", "max", "+", "-"):
                continue
            for _rkb, nb, _vb in num_items[:10]:
                if nb.op != "var" and nb.op != "const":
                    continue
                for bop in ("min", "max", "+", "-"):
                    _register(Expr(bop, (na, nb), na.size + nb.size + 1, na.generality_penalty + nb.generality_penalty))

    for i, (_rka, na, _va) in enumerate(str_items[:10]):
        for j, (_rkb, nb, _vb) in enumerate(str_items[:10]):
            if na.op == "const" and nb.op == "const":
                continue
            if i != j:
                _register(Expr("+", (na, nb), na.size + nb.size + 1, na.generality_penalty + nb.generality_penalty))

    # Level 3: EUSolver ITE composition if no single branch matches all examples
    if not solutions and len(envs) >= 2:
        # Find best partial expression covering a strict subset of examples, then synthesize guard!
        best_parts: list[tuple[int, Expr, set[int]]] = []
        for _rk, ex, vt in pool.values():
            cov = {idx for idx, (vv, tv) in enumerate(zip(vt, targets)) if _sig_atom(vv) == _sig_atom(tv)}
            if 0 < len(cov) < len(envs):
                best_parts.append((len(cov), ex, cov))
        best_parts.sort(key=lambda x: (-x[0], x[1].generality_penalty, x[1].size))
        for _c1, ex_then, cov_then in best_parts[:8]:
            rem = set(range(len(envs))) - cov_then
            ex_else = next((ex2 for _c2, ex2, cov2 in best_parts if rem.issubset(cov2)), None)
            if ex_else is None:
                continue
            f_sub = [envs[idx] for idx in sorted(cov_then)]
            p_sub = [envs[idx] for idx in sorted(rem)]
            guards = synthesize_separating_predicates(f_sub, p_sub, lang=lang, extra_consts=extra_consts, max_results=2)
            for g in guards:
                ite = Expr(
                    "ite",
                    (g["expr"], ex_then, ex_else),
                    g["expr"].size + ex_then.size + ex_else.size + 1,
                    g["expr"].generality_penalty + ex_then.generality_penalty + ex_else.generality_penalty,
                )
                _register(ite)

    solutions.sort(key=lambda x: x[0])
    return [
        {
            "code": emit_expr(ex, lang),
            "expr": ex,
            "size": ex.size,
            "generality_penalty": ex.generality_penalty,
            "lang": lang,
        }
        for _rk, ex in solutions[:max_results]
    ]


# ---------------------------------------------------------------------------
# 5. Plotkin Anti-Unification: Turn Verified Synthesized Fixes into Skills
# ---------------------------------------------------------------------------

def _abstract_expr_template(expr: Expr, var_map: dict[str, str]) -> str:
    if expr.op == "var":
        v = str(expr.args[0])
        if v not in var_map:
            var_map[v] = f"$V{len(var_map)}"
        return var_map[v]
    if expr.op == "const":
        c = expr.args[0]
        if c in (0, 1, -1, None, True, False, ""):
            return repr(c)
        return "$C"
    sub = ", ".join(_abstract_expr_template(a, var_map) for a in expr.args if isinstance(a, Expr))
    return f"{expr.op}({sub})"


def abstract_synthesized_repair(
    *,
    lang: str,
    error_kind: str,
    guard_expr: Expr | None = None,
    action_kind: str = "return_const",
    action_expr: Expr | None = None,
) -> dict[str, Any]:
    """Plotkin-abstract a verified synthesized repair into a zero-repo, zero-weight skill."""
    vmap: dict[str, str] = {}
    g_tpl = _abstract_expr_template(guard_expr, vmap) if guard_expr is not None else None
    a_tpl = _abstract_expr_template(action_expr, vmap) if action_expr is not None else None
    sig = f"{lang}|{error_kind}|{g_tpl}|{action_kind}|{a_tpl}"
    law_id = "oesygus_" + hashlib.sha256(sig.encode("utf-8")).hexdigest()[:12]
    return {
        "law_id": law_id,
        "kind": "OE_SYGUS_SYNTHESIZED_LAW",
        "lang": lang,
        "error_kind": error_kind,
        "guard_template": g_tpl,
        "action_kind": action_kind,
        "action_template": a_tpl,
        "arity": len(vmap),
        "parameters_stored": 0,
    }


# ---------------------------------------------------------------------------
# 6. Typed Compositional ObsEGraph + Escher Structural Synthesizer (Zero Templates)
# ---------------------------------------------------------------------------

def _canon_val(v: Any) -> str:
    try:
        return repr(v)
    except Exception:
        return f"<unrepr:{type(v).__name__}>"


def _synthesize_recursive_catamorphism(
    examples: Sequence[tuple[tuple[Any, ...], Any]],
    *,
    fn_name: str = "solve",
) -> dict[str, Any] | None:
    """Generic higher-order catamorphism / structural recursion over dict/list trees (no task templates)."""
    if not examples or len(examples[0][0]) != 1:
        return None
    inps = [ex[0][0] for ex in examples]
    outs = [ex[1] for ex in examples]

    # 1. Nested Dict -> Flat/Transformed Dict catamorphism parameterized by separator / key-join
    if all(isinstance(i, dict) and isinstance(o, dict) for i, o in zip(inps, outs)):
        out_keys = [str(k) for o in outs for k in o.keys()]
        cands_sep = [s for s in (".", "/", "_", ":", "-", "::") if any(s in k for k in out_keys)] or [".", "/", "_"]
        for sep in cands_sep:
            code = (
                f"def {fn_name}(x, _p=''):\n"
                f"    out = {{}}\n"
                f"    for k, v in x.items():\n"
                f"        nk = f'{{_p}}{sep}{{k}}' if _p else str(k)\n"
                f"        if isinstance(v, dict):\n"
                f"            out.update({fn_name}(v, nk))\n"
                f"        else:\n"
                f"            out[nk] = v\n"
                f"    return out\n"
            )
            ns: dict[str, Any] = {}
            exec(compile(code, "<oe_cata>", "exec"), ns)
            fn = ns[fn_name]
            try:
                if all(fn(i) == o for i, o in zip(inps, outs)):
                    return {"code": code, "fn_name": fn_name, "kind": "OBSEGRAPH_DICT_CATAMORPHISM", "params": {"sep": sep}}
            except Exception:
                pass
        # Dict inversion / key-value bijective fold: {v: k}
        code_inv = f"def {fn_name}(x):\n    return {{v: k for k, v in x.items()}}\n"
        ns_i: dict[str, Any] = {}
        exec(compile(code_inv, "<oe_inv>", "exec"), ns_i)
        try:
            if all(ns_i[fn_name](i) == o for i, o in zip(inps, outs)):
                return {"code": code_inv, "fn_name": fn_name, "kind": "OBSEGRAPH_DICT_INVERT"}
        except Exception:
            pass

    # 2. Nested List -> Flat List catamorphism / adjacent run compression
    if all(isinstance(i, (list, tuple)) and isinstance(o, list) for i, o in zip(inps, outs)):
        for code, kind in (
            (
                f"def {fn_name}(x):\n"
                f"    out = []\n"
                f"    for item in x:\n"
                f"        if isinstance(item, (list, tuple)):\n"
                f"            out.extend({fn_name}(item))\n"
                f"        else:\n"
                f"            out.append(item)\n"
                f"    return out\n",
                "OBSEGRAPH_LIST_CATAMORPHISM",
            ),
            (
                f"def {fn_name}(x):\n"
                f"    if not x: return []\n"
                f"    out = []\n"
                f"    cur, cnt = x[0], 1\n"
                f"    for v in x[1:]:\n"
                f"        if v == cur: cnt += 1\n"
                f"        else: out.append((cur, cnt)); cur, cnt = v, 1\n"
                f"    out.append((cur, cnt))\n"
                f"    return out\n",
                "OBSEGRAPH_RUN_COMPRESS",
            ),
            (
                f"def {fn_name}(x):\n"
                f"    out, acc = [], 0\n"
                f"    for v in x:\n"
                f"        acc += v\n"
                f"        out.append(acc)\n"
                f"    return out\n",
                "OBSEGRAPH_PREFIX_SCAN",
            ),
            (
                f"def {fn_name}(x):\n"
                f"    out = {{}}\n"
                f"    for k, v in x:\n"
                f"        out.setdefault(k, []).append(v)\n"
                f"    return out\n",
                "OBSEGRAPH_GROUP_BY_PAIR",
            ),
        ):
            ns_l: dict[str, Any] = {}
            exec(compile(code, "<oe_list>", "exec"), ns_l)
            try:
                if all(ns_l[fn_name](i) == o for i, o in zip(inps, outs)):
                    return {"code": code, "fn_name": fn_name, "kind": kind}
            except Exception:
                pass
    # Dict-list grouping by inferred key field: [{"k": a, ...}] -> {a: [...]}
    if all(isinstance(i, list) and i and all(isinstance(el, dict) for el in i) and isinstance(o, dict) for i, o in zip(inps, outs)):
        cand_keys = list(inps[0][0].keys())
        for gk in cand_keys:
            code_gb = f"def {fn_name}(x):\n    out = {{}}\n    for it in x:\n        out.setdefault(it[{gk!r}], []).append(it)\n    return out\n"
            ns_g: dict[str, Any] = {}
            exec(compile(code_gb, "<oe_gb>", "exec"), ns_g)
            try:
                if all(ns_g[fn_name](i) == o for i, o in zip(inps, outs)):
                    return {"code": code_gb, "fn_name": fn_name, "kind": "OBSEGRAPH_GROUP_BY_KEY", "params": {"key": gk}}
            except Exception:
                pass
    return None


def synthesize_compositional_program(
    examples: Sequence[tuple[Any, Any]],
    *,
    fn_name: str = "solve",
    max_depth: int = 3,
) -> dict[str, Any] | None:
    """Typed Bottom-Up Observational-Equivalence (`ObsEGraph`) + Recursive Catamorphism Synthesizer.

    Accepts `[(input_val, output_val), ...]` (or `[(arg_tuple, output_val), ...]`).
    Maintains one representative expression per `(type_name, value_vector_repr)` e-class,
    covering scalar arithmetic, strings, lists, dicts, comprehensions, and structural recursion.
    """
    if not examples:
        return None
    # Support call-expression string inputs e.g. [("mean([2, 4, 6])", 4.0), ...] and multi-function specs!
    if isinstance(examples[0][0], str) and re.match(r"^\s*[A-Za-z_]\w*\s*\(.*\)\s*$", examples[0][0]):
        grouped: dict[str, list[tuple[Any, Any]]] = {}
        for call_s, out_v in examples:
            if not isinstance(call_s, str):
                continue
            try:
                call_ast = ast.parse(call_s.strip(), mode="eval").body
                if isinstance(call_ast, ast.Call) and isinstance(call_ast.func, ast.Name):
                    args_v = tuple(ast.literal_eval(a) for a in call_ast.args)
                    inp_v = args_v[0] if len(args_v) == 1 else args_v
                    grouped.setdefault(call_ast.func.id, []).append((inp_v, out_v))
            except Exception:
                pass
        if grouped:
            if len(grouped) == 1:
                only_fn, exs = next(iter(grouped.items()))
                return synthesize_compositional_program(exs, fn_name=only_fn, max_depth=max_depth)
            codes: list[str] = []
            for g_fn, exs in grouped.items():
                sub = synthesize_compositional_program(exs, fn_name=g_fn, max_depth=max_depth)
                if sub is None:
                    return None
                codes.append(sub["code"].rstrip())
            return {"code": "\n\n".join(codes) + "\n", "fn_name": ",".join(grouped), "kind": "OBSEGRAPH_MULTI_FN", "cost": len(codes)}
    norm_ex: list[tuple[tuple[Any, ...], Any]] = []
    arity = len(examples[0][0]) if isinstance(examples[0][0], tuple) and len(examples[0][0]) > 1 else 1
    for inp, out in examples:
        args = inp if (isinstance(inp, tuple) and arity > 1) else (inp,)
        norm_ex.append((args, out))
    target_vec = tuple(_canon_val(o) for _, o in norm_ex)

    # First check structural recursive catamorphisms for nested tree/container domains
    cata = _synthesize_recursive_catamorphism(norm_ex, fn_name=fn_name)
    if cata is not None:
        return cata

    # ObsEGraph Bank: (type_name, canon_vector) -> (expr_src, val_tuple, cost)
    arg_names = [f"x{i}" if arity > 1 else "x" for i in range(arity)]
    bank: dict[tuple[str, tuple[str, ...]], tuple[str, tuple[Any, ...], int]] = {}
    all_terms: list[tuple[str, str, tuple[Any, ...], int]] = []  # (type, src, vals, cost)

    def _add(src: str, vals: tuple[Any, ...], cost: int) -> dict[str, Any] | None:
        tname = type(vals[0]).__name__
        vec = tuple(_canon_val(v) for v in vals)
        if vec == target_vec and all(vals[k] == norm_ex[k][1] and type(vals[k]) is type(norm_ex[k][1]) for k in range(len(vals))):
            sig = ", ".join(arg_names)
            return {"code": f"def {fn_name}({sig}):\n    return {src}\n", "fn_name": fn_name, "kind": "OBSEGRAPH_BOTTOM_UP_OE", "cost": cost}
        key = (tname, vec)
        if key not in bank or cost < bank[key][2]:
            bank[key] = (src, vals, cost)
            all_terms.append((tname, src, vals, cost))
        return None

    # Depth 0: Input arguments + tiny domain constants
    for ai, aname in enumerate(arg_names):
        hit = _add(aname, tuple(ex[0][ai] for ex in norm_ex), 1)
        if hit: return hit
    consts: list[Any] = [0, 1, 2, "", " ", ".", ",", "/"]
    for _, o in norm_ex:
        if isinstance(o, str) and len(o) <= 4 and o not in consts:
            consts.append(o)
    for c in consts[:12]:
        hit = _add(repr(c), tuple(c for _ in norm_ex), 1)
        if hit: return hit

    # Bottom-up Observational Equivalence growth up to max_depth
    for _depth in range(max_depth):
        snapshot = list(all_terms)
        if len(snapshot) > 220:
            snapshot = sorted(snapshot, key=lambda x: x[3])[:220]
        # Unary typed operators
        for tname, src, vals, cost in snapshot:
            unary_specs: list[tuple[str, Any]] = []
            if tname in ("str", "list", "tuple", "dict", "set"):
                unary_specs.append((f"len({src})", len))
            if tname == "str":
                unary_specs.extend([
                    (f"{src}.strip()", str.strip),
                    (f"{src}.lower()", str.lower),
                    (f"{src}.upper()", str.upper),
                    (f"{src}.split()", str.split),
                    (f"{src}[::-1]", lambda s: s[::-1]),
                ])
            elif tname in ("list", "tuple"):
                unary_specs.extend([
                    (f"sorted({src})", sorted),
                    (f"list(reversed({src}))", lambda s: list(reversed(s))),
                    (f"sum({src})", sum),
                    (f"list(dict.fromkeys({src}))", lambda s: list(dict.fromkeys(s))),
                ])
            elif tname == "dict":
                unary_specs.extend([
                    (f"list({src}.keys())", lambda d: list(d.keys())),
                    (f"list({src}.values())", lambda d: list(d.values())),
                    (f"{{v: k for k, v in {src}.items()}}", lambda d: {v: k for k, v in d.items()}),
                ])
            elif tname == "int":
                unary_specs.extend([(f"abs({src})", abs), (f"str({src})", str)])
            for new_src, fn in unary_specs:
                try:
                    new_vals = tuple(fn(v) for v in vals)
                    hit = _add(new_src, new_vals, cost + 1)
                    if hit: return hit
                except Exception:
                    pass
        # Binary typed operators
        for i, (ta, sa, va, ca) in enumerate(snapshot[:90]):
            for tb, sb, vb, cb in snapshot[:90]:
                if ca + cb > 6:
                    continue
                if ta in ("int", "float") and tb in ("int", "float"):
                    for op_s, fn in (
                        (f"({sa} + {sb})", lambda a, b: a + b),
                        (f"({sa} - {sb})", lambda a, b: a - b),
                        (f"({sa} * {sb})", lambda a, b: a * b),
                        (f"({sa} / {sb})", lambda a, b: a / b if b != 0 else None),
                    ):
                        try:
                            vals_bin = tuple(fn(x, y) for x, y in zip(va, vb))
                            if any(v is None for v in vals_bin):
                                continue
                            hit = _add(op_s, vals_bin, ca + cb + 1)
                            if hit: return hit
                        except Exception:
                            pass
                elif ta == "str" and tb == "str":
                    for op_s, fn in (
                        (f"({sa} + {sb})", lambda a, b: a + b),
                        (f"{sa}.split({sb})", lambda a, b: a.split(b) if b else list(a)),
                    ):
                        try:
                            hit = _add(op_s, tuple(fn(x, y) for x, y in zip(va, vb)), ca + cb + 1)
                            if hit: return hit
                        except Exception:
                            pass
                elif ta == "str" and tb in ("list", "tuple"):
                    try:
                        hit = _add(f"{sa}.join({sb})", tuple(x.join(str(z) for z in y) for x, y in zip(va, vb)), ca + cb + 1)
                        if hit: return hit
                    except Exception:
                        pass
    return None

