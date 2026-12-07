"""Orthogonal Zero-Weight Intelligence Primitives (V1).

Clean, template-free, zero-neural-parameter implementations of the 5 core
organs fused into `canonical.runtime.unified_zero_weight_core_v1`:

  1. C99 fast accelerator loader (`_core_fast.c` via gcc/ctypes, Python fallback)
  2. Fail-closed recursive-descent symbolic math parser, full elementary
     differentiation (sum/product/quotient/power/chain), Sturm exact real-root
     counting, strict linear equation guard, and compositional property compiler
  3. Broad morphological + multi-clause + passive + exception + Hobbs/Centering
     coreference NL discourse engine & arbitrary-length Polar/Wh- QA
  4. Non-parametric Infini-gram suffix-array prior, JitRL closed-form advantage
     store, and Popper/CDCL failure pruner
  5. Universal multi-file Python AST mutation algebra, temporal git-history
     Plotkin LGG operator learner, structured multi-tool CLI stderr diagnostic +
     live `--help` compiler, relational/spatial/HDC OSWorld UI grounder,
     quantized arbitrary-palette RGB CC segmenter, PRO-LONG queryable trace log,
     OPINE-World Bayesian ontology-error interactive explorer (zero `is_goal`
     oracle), and optional fail-closed Rung-3 compile-away controller.

Quarantine invariant: NEVER imports `causal_twin_solvers_v1`.
"""
from __future__ import annotations
import ast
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
import bisect
import copy
import ctypes
import hashlib
import heapq
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union
# 1. C99 Hot-Loop Accelerator Loader (optional gcc -O3, exact Python fallback)
_C_LIB_CACHE: Optional[Any] = None
_C_LIB_TRIED: bool = False
def load_fast_c_lib() -> Optional[ctypes.CDLL]:
    """Compile (once per content hash, under /tmp) and load `_core_fast.c`."""
    global _C_LIB_CACHE, _C_LIB_TRIED
    if _C_LIB_TRIED:
        return _C_LIB_CACHE
    _C_LIB_TRIED = True
    c_src = Path(__file__).resolve().parent / "_core_fast.c"
    gcc = shutil.which("gcc") or shutil.which("clang")
    if not c_src.is_file() or not gcc:
        return None
    try:
        raw = c_src.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()[:12]
        so_path = Path(tempfile.gettempdir()) / f"brain_core_fast_{digest}.so"
        if not so_path.is_file():
            tmp_so = Path(tempfile.gettempdir()) / f"brain_core_fast_{digest}_{os.getpid()}.so"
            proc = subprocess.run(
                [gcc, "-O3", "-shared", "-fPIC", "-std=c99", str(c_src), "-o", str(tmp_so), "-lm"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode != 0:
                tmp_so.unlink(missing_ok=True)
                return None
            os.replace(tmp_so, so_path)
        lib = ctypes.CDLL(str(so_path))
        lib.segment_rgb_quantized_cc.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_int,
        ]
        lib.segment_rgb_quantized_cc.restype = ctypes.c_int
        lib.sa_count_range.argtypes = [
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_int,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_int,
            ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
        ]
        lib.sa_count_range.restype = ctypes.c_int32
        lib.levenshtein_u32.argtypes = [
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_int,
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_int,
        ]
        lib.levenshtein_u32.restype = ctypes.c_int32
        lib.sa_build_lcp.argtypes = [
            ctypes.POINTER(ctypes.c_uint32), ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.sa_build_lcp.restype = ctypes.c_int32
        lib.uf_batch_union.argtypes = [
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
        ]
        lib.uf_batch_union.restype = ctypes.c_int32
        lib.uf_find_all.argtypes = [
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.uf_find_all.restype = None
        lib.term_count_matches_flat.argtypes = [
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
        ]
        lib.term_count_matches_flat.restype = ctypes.c_int32
        lib.hdc_hamming_batch_u64.argtypes = [
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_double),
        ]
        lib.hdc_hamming_batch_u64.restype = None
        lib.ctw_score_u32.argtypes = [
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_int32,
        ]
        lib.ctw_score_u32.restype = ctypes.c_double
        lib.logit_mix_sequence.argtypes = [
            ctypes.POINTER(ctypes.c_double),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.c_double,
            ctypes.POINTER(ctypes.c_double),
        ]
        lib.logit_mix_sequence.restype = ctypes.c_double
        lib.arena_count_hashes_u64.argtypes = [
            ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint32),
        ]
        lib.arena_count_hashes_u64.restype = ctypes.c_int32
        lib.fm_build_bwt_occ_u8.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.fm_build_bwt_occ_u8.restype = ctypes.c_int32
        lib.fm_backward_search_u8.argtypes = [
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
        ]
        lib.fm_backward_search_u8.restype = ctypes.c_int32
        lib.slotted_hash_batch_u64.argtypes = [
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint64),
        ]
        lib.slotted_hash_batch_u64.restype = None
        lib.bmove_build_runs.argtypes = [
            ctypes.POINTER(ctypes.c_uint8), ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint8), ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
        ]
        lib.bmove_build_runs.restype = ctypes.c_int32
        lib.bmove_count_pattern.argtypes = [
            ctypes.c_int32, ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint8), ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_uint8), ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
        ]
        lib.bmove_count_pattern.restype = ctypes.c_int32
        lib.cc_glyph_hash_u64.argtypes = [
            ctypes.POINTER(ctypes.c_uint8), ctypes.c_int32, ctypes.c_int32,
            ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
        ]
        lib.cc_glyph_hash_u64.restype = ctypes.c_uint64
        lib.bitset_reach_u64.argtypes = [
            ctypes.POINTER(ctypes.c_uint64), ctypes.c_int32, ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint64),
        ]
        lib.bitset_reach_u64.restype = ctypes.c_int32
        lib.tsetlin_eval_clauses_u64.argtypes = [
            ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_int8), ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32, ctypes.c_int32, ctypes.POINTER(ctypes.c_uint8),
        ]
        lib.tsetlin_eval_clauses_u64.restype = ctypes.c_int32
        lib.tsetlin_mcaf_prune_u64.argtypes = [
            ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_int32, ctypes.c_int32, ctypes.c_uint8,
        ]
        lib.tsetlin_mcaf_prune_u64.restype = ctypes.c_int32
        lib.ochiai_sbfl_bitset_u64.argtypes = [
            ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
            ctypes.POINTER(ctypes.c_double),
        ]
        lib.ochiai_sbfl_bitset_u64.restype = ctypes.c_int32
        lib.ppr_sparse_f64.argtypes = [
            ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_double), ctypes.c_int32,
            ctypes.POINTER(ctypes.c_double), ctypes.c_double,
            ctypes.c_int32, ctypes.c_double, ctypes.POINTER(ctypes.c_double),
        ]
        lib.ppr_sparse_f64.restype = ctypes.c_int32
        lib.ppm_cmix_bits_u8.argtypes = [
            ctypes.POINTER(ctypes.c_uint8), ctypes.c_int32,
            ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
        ]
        lib.ppm_cmix_bits_u8.restype = ctypes.c_double
        lib.brown_exchange_mi_i32.argtypes = [
            ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_int32), ctypes.c_int32, ctypes.c_int32,
            ctypes.c_int32, ctypes.c_int32, ctypes.POINTER(ctypes.c_int32),
        ]
        lib.brown_exchange_mi_i32.restype = ctypes.c_double
        lib.ppmi_sparse_sim_f64.argtypes = [
            ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
            ctypes.POINTER(ctypes.c_double), ctypes.c_int32, ctypes.c_int32,
            ctypes.c_int32, ctypes.c_double, ctypes.POINTER(ctypes.c_double),
        ]
        lib.ppmi_sparse_sim_f64.restype = ctypes.c_int32
        lib.hdc_vsa_bind_u64.argtypes = [
            ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_uint64),
            ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
            ctypes.POINTER(ctypes.c_uint64), ctypes.POINTER(ctypes.c_double),
        ]
        lib.hdc_vsa_bind_u64.restype = ctypes.c_int32
        lib.ilp_symbreak_filter_u64.argtypes = [
            ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_uint64),
            ctypes.POINTER(ctypes.c_uint64), ctypes.c_int32,
            ctypes.c_uint64, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint8),
        ]
        lib.ilp_symbreak_filter_u64.restype = ctypes.c_int32
        _C_LIB_CACHE = lib
        return lib
    except Exception:
        return None
# 2. Fail-Closed Recursive-Descent Symbolic Math Engine & Sturm Root Counter
_KNOWN_MATH_FUNCS = frozenset({"sin", "cos", "tan", "exp", "ln", "log", "sqrt", "abs"})
_MATH_TOKEN_RE = re.compile(
    r"\s*(?:"
    r"(\d+(?:\.\d+)?)|"          # 1: number
    r"(\*\*|[\+\-\*/\^\(\),])|"  # 2: operator / paren
    r"([A-Za-z_][A-Za-z0-9_]*)"  # 3: identifier
    r")"
)
def _normalize_latex_math(expr: str) -> str:
    s = expr.strip()
    s = s.replace("−", "-").replace("–", "-").replace("·", "*").replace("×", "*")
    s = s.replace("\\cdot", "*").replace("\\times", "*")
    for fn in ("sin", "cos", "tan", "exp", "ln", "log", "sqrt"):
        s = re.sub(rf"\\{fn}\b", fn, s)
    # Handle simple \frac{a}{b}
    for _ in range(8):
        m = re.search(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", s)
        if not m:
            break
        s = s[: m.start()] + f"(({m.group(1)})/({m.group(2)}))" + s[m.end() :]
    s = s.replace("{", "(").replace("}", ")")
    return s
def _tokenize_math(expr: str) -> Optional[List[Tuple[str, str]]]:
    """Tokenize a math expression with implicit multiplication; return None on any illegal char."""
    s = _normalize_latex_math(expr)
    raw: List[Tuple[str, str]] = []
    pos = 0
    n = len(s)
    while pos < n:
        if s[pos].isspace():
            pos += 1
            continue
        m = _MATH_TOKEN_RE.match(s, pos)
        if not m or m.end() == pos:
            return None
        pos = m.end()
        num, op, ident = m.group(1), m.group(2), m.group(3)
        if num is not None:
            raw.append(("NUM", num))
        elif op is not None:
            raw.append(("OP", "^" if op == "**" else op))
        elif ident is not None:
            low = ident.lower()
            if low in _KNOWN_MATH_FUNCS:
                raw.append(("FN", low))
            elif len(ident) == 1 and ident.isalpha():
                raw.append(("VAR", low))
            elif low == "pi":
                raw.append(("VAR", "pi"))
            elif low == "e":
                raw.append(("VAR", "e"))
            else:
                # Reject unrecognized English words inside an expression (fail-closed!)
                return None
    if not raw:
        return None
    # Insert implicit '*' where appropriate: NUM VAR, NUM FN, NUM (, VAR (, ) (, ) NUM, ) VAR, ) FN, VAR VAR
    out: List[Tuple[str, str]] = []
    for tok in raw:
        if out:
            pk, pv = out[-1]
            ck, cv = tok
            left_atom = pk in ("NUM", "VAR") or (pk == "OP" and pv == ")")
            right_atom = ck in ("NUM", "VAR", "FN") or (ck == "OP" and cv == "(")
            if left_atom and right_atom:
                out.append(("OP", "*"))
        out.append(tok)
    return out
# Canonical hashable symbolic AST:
# ("num", Fraction) | ("var", str) | ("add", a, b) | ("sub", a, b)
# | ("mul", a, b) | ("div", a, b) | ("pow", a, b) | ("neg", a) | ("call", fn, a)
MExpr = Tuple[Any, ...]
def parse_math_expr(expr: str) -> Optional[MExpr]:
    """Strict recursive-descent parser for algebraic/elementary expressions.

    Returns `None` if ANY token is malformed or leftover (fail-closed).
    """
    toks = _tokenize_math(expr)
    if not toks:
        return None
    idx = [0]
    n = len(toks)
    def peek() -> Optional[Tuple[str, str]]:
        return toks[idx[0]] if idx[0] < n else None
    def eat() -> Tuple[str, str]:
        t = toks[idx[0]]
        idx[0] += 1
        return t
    def parse_add() -> Optional[MExpr]:
        left = parse_mul()
        if left is None:
            return None
        while True:
            t = peek()
            if t in (("OP", "+"), ("OP", "-")):
                op = eat()[1]
                right = parse_mul()
                if right is None:
                    return None
                left = ("add" if op == "+" else "sub", left, right)
            else:
                break
        return left
    def parse_mul() -> Optional[MExpr]:
        left = parse_unary()
        if left is None:
            return None
        while True:
            t = peek()
            if t in (("OP", "*"), ("OP", "/")):
                op = eat()[1]
                right = parse_unary()
                if right is None:
                    return None
                left = ("mul" if op == "*" else "div", left, right)
            else:
                break
        return left
    def parse_unary() -> Optional[MExpr]:
        t = peek()
        if t == ("OP", "-"):
            eat()
            sub = parse_unary()
            return ("neg", sub) if sub is not None else None
        if t == ("OP", "+"):
            eat()
            return parse_unary()
        return parse_pow()
    def parse_pow() -> Optional[MExpr]:
        base = parse_atom()
        if base is None:
            return None
        if peek() == ("OP", "^"):
            eat()
            exp = parse_unary()
            if exp is None:
                return None
            return ("pow", base, exp)
        return base
    def parse_atom() -> Optional[MExpr]:
        t = peek()
        if t is None:
            return None
        k, v = t
        if k == "NUM":
            eat()
            return ("num", Fraction(v))
        if k == "VAR":
            eat()
            return ("var", v)
        if k == "FN":
            eat()
            if peek() == ("OP", "("):
                eat()
                arg = parse_add()
                if arg is None or peek() != ("OP", ")"):
                    return None
                eat()
                return ("call", v, arg)
            # Allow sin x -> sin(x)
            arg = parse_pow()
            return ("call", v, arg) if arg is not None else None
        if k == "OP" and v == "(":
            eat()
            inner = parse_add()
            if inner is None or peek() != ("OP", ")"):
                return None
            eat()
            return inner
        return None
    node = parse_add()
    if node is None or idx[0] != n:
        return None
    return node
def _is_zero(e: MExpr) -> bool:
    return e[0] == "num" and e[1] == 0
def _is_one(e: MExpr) -> bool:
    return e[0] == "num" and e[1] == 1
def simplify_mexpr(e: MExpr) -> MExpr:
    tag = e[0]
    if tag in ("num", "var"):
        return e
    if tag == "neg":
        a = simplify_mexpr(e[1])
        if a[0] == "num":
            return ("num", -a[1])
        if a[0] == "neg":
            return a[1]
        return ("neg", a)
    if tag == "call":
        return ("call", e[1], simplify_mexpr(e[2]))
    a = simplify_mexpr(e[1])
    b = simplify_mexpr(e[2])
    if tag == "add":
        if _is_zero(a):
            return b
        if _is_zero(b):
            return a
        if a[0] == "num" and b[0] == "num":
            return ("num", a[1] + b[1])
        if b[0] == "neg":
            return simplify_mexpr(("sub", a, b[1]))
        if b[0] == "num" and b[1] < 0:
            return ("sub", a, ("num", -b[1]))
        return ("add", a, b)
    if tag == "sub":
        if _is_zero(b):
            return a
        if _is_zero(a):
            return simplify_mexpr(("neg", b))
        if a[0] == "num" and b[0] == "num":
            return ("num", a[1] - b[1])
        if a == b:
            return ("num", Fraction(0))
        if b[0] == "neg":
            return simplify_mexpr(("add", a, b[1]))
        return ("sub", a, b)
    if tag == "mul":
        if _is_zero(a) or _is_zero(b):
            return ("num", Fraction(0))
        if _is_one(a):
            return b
        if _is_one(b):
            return a
        if a[0] == "num" and a[1] == -1:
            return simplify_mexpr(("neg", b))
        if b[0] == "num" and b[1] == -1:
            return simplify_mexpr(("neg", a))
        if a[0] == "num" and b[0] == "num":
            return ("num", a[1] * b[1])
        if b[0] == "num" and a[0] != "num":
            a, b = b, a
        if a[0] == "num" and b[0] == "mul" and b[1][0] == "num":
            return simplify_mexpr(("mul", ("num", a[1] * b[1][1]), b[2]))
        if a[0] == "neg":
            return simplify_mexpr(("neg", simplify_mexpr(("mul", a[1], b))))
        if b[0] == "neg":
            return simplify_mexpr(("neg", simplify_mexpr(("mul", a, b[1]))))
        return ("mul", a, b)
    if tag == "div":
        if _is_zero(a):
            return ("num", Fraction(0))
        if _is_one(b):
            return a
        if a[0] == "num" and b[0] == "num" and b[1] != 0:
            return ("num", a[1] / b[1])
        return ("div", a, b)
    if tag == "pow":
        if _is_zero(b):
            return ("num", Fraction(1))
        if _is_one(b):
            return a
        if _is_zero(a):
            return ("num", Fraction(0))
        if _is_one(a):
            return ("num", Fraction(1))
        if a[0] == "num" and b[0] == "num" and b[1].denominator == 1 and abs(b[1].numerator) <= 20:
            return ("num", a[1] ** b[1].numerator)
        return ("pow", a, b)
    return e
def diff_mexpr(e: MExpr, var: str = "x") -> Optional[MExpr]:
    """Exact symbolic differentiation (sum, diff, product, quotient, power, chain rules)."""
    tag = e[0]
    if tag == "num":
        return ("num", Fraction(0))
    if tag == "var":
        return ("num", Fraction(1 if e[1] == var else 0))
    if tag == "neg":
        da = diff_mexpr(e[1], var)
        return simplify_mexpr(("neg", da)) if da is not None else None
    if tag in ("add", "sub"):
        da = diff_mexpr(e[1], var)
        db = diff_mexpr(e[2], var)
        if da is None or db is None:
            return None
        return simplify_mexpr((tag, da, db))
    if tag == "mul":
        u, v = e[1], e[2]
        du, dv = diff_mexpr(u, var), diff_mexpr(v, var)
        if du is None or dv is None:
            return None
        return simplify_mexpr(("add", ("mul", du, v), ("mul", u, dv)))
    if tag == "div":
        u, v = e[1], e[2]
        du, dv = diff_mexpr(u, var), diff_mexpr(v, var)
        if du is None or dv is None:
            return None
        num = ("sub", ("mul", du, v), ("mul", u, dv))
        den = ("pow", v, ("num", Fraction(2)))
        return simplify_mexpr(("div", num, den))
    if tag == "pow":
        u, v = e[1], e[2]
        du, dv = diff_mexpr(u, var), diff_mexpr(v, var)
        if du is None or dv is None:
            return None
        if _is_zero(dv):
            # Constant exponent power + chain rule
            return simplify_mexpr(("mul", ("mul", v, ("pow", u, ("sub", v, ("num", Fraction(1))))), du))
        if _is_zero(du):
            # Constant base exponential a^v -> a^v * ln(a) * v'
            if u == ("var", "e"):
                return simplify_mexpr(("mul", e, dv))
            return simplify_mexpr(("mul", ("mul", e, ("call", "ln", u)), dv))
        # General f(x)^g(x)
        term = ("add", ("mul", dv, ("call", "ln", u)), ("div", ("mul", v, du), u))
        return simplify_mexpr(("mul", e, term))
    if tag == "call":
        fn, u = e[1], e[2]
        du = diff_mexpr(u, var)
        if du is None:
            return None
        if fn == "sin":
            outer: MExpr = ("call", "cos", u)
        elif fn == "cos":
            outer = ("neg", ("call", "sin", u))
        elif fn == "tan":
            outer = ("div", ("num", Fraction(1)), ("pow", ("call", "cos", u), ("num", Fraction(2))))
        elif fn == "exp":
            outer = ("call", "exp", u)
        elif fn in ("ln", "log"):
            outer = ("div", ("num", Fraction(1)), u)
        elif fn == "sqrt":
            outer = ("div", ("num", Fraction(1)), ("mul", ("num", Fraction(2)), ("call", "sqrt", u)))
        else:
            return None
        return simplify_mexpr(("mul", outer, du))
    return None
def _fmt_frac(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"({f.numerator}/{f.denominator})"
def format_mexpr(e: MExpr) -> str:
    """Compact canonical formatter (produces `9x^2-4x+5` for polys and `3x^2*sin(x)+x^3*cos(x)`)."""
    poly = mexpr_to_poly(e, "x")
    if poly is not None:
        return format_poly(poly, "x")
    def _rec(node: MExpr, parent_prec: int = 0) -> str:
        tag = node[0]
        if tag == "num":
            s = _fmt_frac(node[1])
            return f"({s})" if node[1] < 0 and parent_prec >= 3 else s
        if tag == "var":
            return node[1]
        if tag == "neg":
            inner = _rec(node[1], 3)
            s = f"-{inner}"
            return f"({s})" if parent_prec >= 4 else s
        if tag == "call":
            return f"{node[1]}({_rec(node[2], 0)})"
        if tag == "add":
            a_s = _rec(node[1], 1)
            if node[2][0] == "neg":
                s = f"{a_s}-{_rec(node[2][1], 2)}"
            else:
                s = f"{a_s}+{_rec(node[2], 1)}"
            return f"({s})" if parent_prec > 1 else s
        if tag == "sub":
            s = f"{_rec(node[1], 1)}-{_rec(node[2], 2)}"
            return f"({s})" if parent_prec > 1 else s
        if tag == "mul":
            left, right = node[1], node[2]
            ls = _rec(left, 2)
            rs = _rec(right, 2)
            # Implicit concat only for `num * var` or `num * (var^k)`
            if left[0] == "num" and (
                right[0] == "var" or (right[0] == "pow" and right[1][0] == "var")
            ):
                if left[1].denominator == 1:
                    s = f"{left[1].numerator}{rs}"
                else:
                    s = f"{ls}*{rs}"
            else:
                s = f"{ls}*{rs}"
            return f"({s})" if parent_prec > 2 else s
        if tag == "div":
            s = f"{_rec(node[1], 2)}/{_rec(node[2], 3)}"
            return f"({s})" if parent_prec > 2 else s
        if tag == "pow":
            s = f"{_rec(node[1], 4)}^{_rec(node[2], 3)}"
            return f"({s})" if parent_prec > 4 else s
        return str(node)
    return _rec(simplify_mexpr(e), 0)
def mexpr_to_poly(e: MExpr, var: str = "x") -> Optional[Dict[int, Fraction]]:
    """Convert `MExpr` to sparse univariate polynomial `{deg: Fraction}`, or None if non-polynomial."""
    tag = e[0]
    if tag == "num":
        return {0: e[1]} if e[1] != 0 else {}
    if tag == "var":
        return {1: Fraction(1)} if e[1] == var else None
    if tag == "neg":
        p = mexpr_to_poly(e[1], var)
        return None if p is None else {d: -c for d, c in p.items() if c != 0}
    if tag in ("add", "sub"):
        p1, p2 = mexpr_to_poly(e[1], var), mexpr_to_poly(e[2], var)
        if p1 is None or p2 is None:
            return None
        out = dict(p1)
        sign = 1 if tag == "add" else -1
        for d, c in p2.items():
            nv = out.get(d, Fraction(0)) + sign * c
            if nv == 0:
                out.pop(d, None)
            else:
                out[d] = nv
        return out
    if tag == "mul":
        p1, p2 = mexpr_to_poly(e[1], var), mexpr_to_poly(e[2], var)
        if p1 is None or p2 is None:
            return None
        out = {}
        for d1, c1 in p1.items():
            for d2, c2 in p2.items():
                nv = out.get(d1 + d2, Fraction(0)) + c1 * c2
                if nv == 0:
                    out.pop(d1 + d2, None)
                else:
                    out[d1 + d2] = nv
        return out
    if tag == "div":
        p1, p2 = mexpr_to_poly(e[1], var), mexpr_to_poly(e[2], var)
        if p1 is None or p2 is None or set(p2.keys()) - {0} or p2.get(0, 0) == 0:
            return None
        inv = Fraction(1) / p2[0]
        return {d: c * inv for d, c in p1.items() if c != 0}
    if tag == "pow":
        p1 = mexpr_to_poly(e[1], var)
        if p1 is None or e[2][0] != "num":
            return None
        exp = e[2][1]
        if exp.denominator != 1 or exp.numerator < 0 or exp.numerator > 20:
            return None
        res: Dict[int, Fraction] = {0: Fraction(1)}
        for _ in range(exp.numerator):
            nxt: Dict[int, Fraction] = {}
            for d1, c1 in res.items():
                for d2, c2 in p1.items():
                    nv = nxt.get(d1 + d2, Fraction(0)) + c1 * c2
                    if nv == 0:
                        nxt.pop(d1 + d2, None)
                    else:
                        nxt[d1 + d2] = nv
            res = nxt
        return res
    return None
def format_poly(poly: Dict[int, Fraction], var: str = "x") -> str:
    if not poly:
        return "0"
    parts: List[str] = []
    for d in sorted(poly.keys(), reverse=True):
        c = poly[d]
        if c == 0:
            continue
        sign = "+" if (c > 0 and parts) else ("-" if c < 0 else "")
        ac = abs(c)
        c_str = "" if (ac == 1 and d > 0) else _fmt_frac(ac)
        if d == 0:
            parts.append(f"{sign}{_fmt_frac(ac)}")
        elif d == 1:
            parts.append(f"{sign}{c_str}{var}")
        else:
            parts.append(f"{sign}{c_str}{var}^{d}")
    return "".join(parts) or "0"
def eval_mexpr_float(e: MExpr, env: Dict[str, float]) -> float:
    tag = e[0]
    if tag == "num":
        return float(e[1])
    if tag == "var":
        if e[1] == "pi":
            return math.pi
        if e[1] == "e":
            return math.e
        return env[e[1]]
    if tag == "neg":
        return -eval_mexpr_float(e[1], env)
    if tag == "add":
        return eval_mexpr_float(e[1], env) + eval_mexpr_float(e[2], env)
    if tag == "sub":
        return eval_mexpr_float(e[1], env) - eval_mexpr_float(e[2], env)
    if tag == "mul":
        return eval_mexpr_float(e[1], env) * eval_mexpr_float(e[2], env)
    if tag == "div":
        return eval_mexpr_float(e[1], env) / eval_mexpr_float(e[2], env)
    if tag == "pow":
        return eval_mexpr_float(e[1], env) ** eval_mexpr_float(e[2], env)
    if tag == "call":
        fn, v = e[1], eval_mexpr_float(e[2], env)
        return {
            "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "exp": math.exp, "ln": math.log, "log": math.log,
            "sqrt": math.sqrt, "abs": abs,
        }[fn](v)
    raise ValueError(f"bad tag {tag}")
def differentiate_prose_exact(text: str) -> Optional[str]:
    """Fail-closed symbolic differentiation from English/LaTeX prose.

    Unlike the previous regex-only implementation, parses the ENTIRE expression
    into an AST and applies sum/product/quotient/power/chain rules; returns
    `None` if any trailing token is unparseable (never silently drops `* sin(x)`).
    """
    m = re.search(
        r"(?:find\s+the\s+|what\s+is\s+the\s+|compute\s+the\s+)?"
        r"(?:derivative\s+of|differentiate|d/d([a-zA-Z]))\s+(.+)$",
        text.strip().rstrip("?."),
        re.IGNORECASE,
    )
    if not m:
        return None
    var = (m.group(1) or "x").lower()
    body = m.group(2).strip()
    m_wrt = re.search(r"\s+with\s+respect\s+to\s+([a-zA-Z])$", body, re.IGNORECASE)
    if m_wrt:
        var = m_wrt.group(1).lower()
        body = body[: m_wrt.start()].strip()
    if body.startswith("(") and body.endswith(")"):
        # Only strip matching outer parens if valid
        inner = parse_math_expr(body[1:-1])
        ast_expr = inner if inner is not None else parse_math_expr(body)
    else:
        ast_expr = parse_math_expr(body)
    if ast_expr is None:
        return None
    d_expr = diff_mexpr(ast_expr, var)
    if d_expr is None:
        return None
    poly = mexpr_to_poly(d_expr, var)
    if poly is not None:
        return format_poly(poly, var)
    return format_mexpr(d_expr)
def _poly_trim(p: List[Fraction]) -> List[Fraction]:
    # Low-to-high coeff list [c0, c1, ..., cd]
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p
def _poly_divmod_lh(a: List[Fraction], b: List[Fraction]) -> Tuple[List[Fraction], List[Fraction]]:
    a = _poly_trim(list(a))
    b = _poly_trim(list(b))
    if len(b) == 1 and b[0] == 0:
        raise ZeroDivisionError("poly div by zero")
    if len(a) < len(b):
        return [Fraction(0)], a
    q = [Fraction(0)] * (len(a) - len(b) + 1)
    r = list(a)
    lc_b = b[-1]
    deg_b = len(b) - 1
    for i in range(len(a) - len(b), -1, -1):
        if len(r) - 1 < i + deg_b:
            continue
        coef = r[i + deg_b] / lc_b
        q[i] = coef
        if coef != 0:
            for j in range(deg_b + 1):
                r[i + j] -= coef * b[j]
    return _poly_trim(q), _poly_trim(r)
def _poly_gcd_lh(a: List[Fraction], b: List[Fraction]) -> List[Fraction]:
    a, b = _poly_trim(list(a)), _poly_trim(list(b))
    while not (len(b) == 1 and b[0] == 0):
        _, r = _poly_divmod_lh(a, b)
        a, b = b, r
    lc = a[-1]
    return [c / lc for c in a] if lc != 0 else [Fraction(0)]
def _poly_deriv_lh(a: List[Fraction]) -> List[Fraction]:
    if len(a) <= 1:
        return [Fraction(0)]
    return _poly_trim([a[i] * i for i in range(1, len(a))])
def _poly_eval_lh(a: List[Fraction], x: Fraction) -> Fraction:
    acc = Fraction(0)
    for c in reversed(a):
        acc = acc * x + c
    return acc
def _sign_changes(signs: Sequence[int]) -> int:
    nz = [s for s in signs if s != 0]
    return sum(1 for i in range(len(nz) - 1) if nz[i] * nz[i + 1] < 0)
def sturm_distinct_real_roots(
    poly_map: Dict[int, Fraction],
    lo: Optional[Fraction] = None,
    hi: Optional[Fraction] = None,
) -> int:
    """Exact count of distinct real roots using Sturm's Theorem over `Fraction`."""
    if not poly_map:
        return 0
    deg = max(poly_map.keys())
    if deg == 0:
        return 0
    p = _poly_trim([poly_map.get(i, Fraction(0)) for i in range(deg + 1)])
    # Square-free reduction: p0 = p / gcd(p, p')
    dp = _poly_deriv_lh(p)
    g = _poly_gcd_lh(p, dp)
    p0, _ = _poly_divmod_lh(p, g)
    if len(p0) <= 1:
        return 0
    chain: List[List[Fraction]] = [p0, _poly_deriv_lh(p0)]
    while len(chain[-1]) > 1:
        _, rem = _poly_divmod_lh(chain[-2], chain[-1])
        if len(rem) == 1 and rem[0] == 0:
            break
        chain.append([-c for c in rem])
    def _signs_at(pt: Optional[Fraction], neg_inf: bool = False) -> List[int]:
        out: List[int] = []
        for q in chain:
            if pt is None:
                d = len(q) - 1
                lc = q[-1]
                sgn = 1 if lc > 0 else (-1 if lc < 0 else 0)
                if neg_inf and (d % 2 == 1):
                    sgn = -sgn
                out.append(sgn)
            else:
                v = _poly_eval_lh(q, pt)
                out.append(1 if v > 0 else (-1 if v < 0 else 0))
        return out
    v_lo = _sign_changes(_signs_at(lo, neg_inf=(lo is None)))
    v_hi = _sign_changes(_signs_at(hi, neg_inf=False))
    count = v_lo - v_hi
    if lo is not None and _poly_eval_lh(p0, lo) == 0:
        count += 1
    return max(0, count)
def count_real_roots_prose(text: str) -> Optional[int]:
    """Answer 'how many / number of real roots of <poly> = <poly>' exactly via Sturm."""
    low = text.lower()
    if not re.search(r"(?:number\s+of|how\s+many|count\s+(?:the\s+)?)\s*(?:distinct\s+)?real\s+roots?", low):
        return None
    m_iv = re.search(r"\b(?:in|on)\s*[\[\(]\s*(-?\d+(?:/\d+)?)\s*,\s*(-?\d+(?:/\d+)?)\s*[\]\)]", text)
    lo = Fraction(m_iv.group(1)) if m_iv else None
    hi = Fraction(m_iv.group(2)) if m_iv else None
    cleaned = text[: m_iv.start()] if m_iv else text
    m_eq = re.search(
        r"roots?\s+(?:of|for|does)\s+(.+?)(?:\s+have)?$",
        cleaned.strip().rstrip("?."),
        re.IGNORECASE,
    )
    if not m_eq:
        return None
    body = m_eq.group(1).strip()
    if "=" in body:
        parts = body.split("=")
        if len(parts) != 2:
            return None
        lhs, rhs = parse_math_expr(parts[0]), parse_math_expr(parts[1])
        if lhs is None or rhs is None:
            return None
        diff = ("sub", lhs, rhs)
    else:
        diff = parse_math_expr(body)
        if diff is None:
            return None
    # Detect the variable name used
    vars_used: Set[str] = set()
    def _collect_v(node: MExpr) -> None:
        if node[0] == "var" and node[1] not in ("pi", "e"):
            vars_used.add(node[1])
        elif node[0] in ("neg",):
            _collect_v(node[1])
        elif node[0] == "call":
            _collect_v(node[2])
        elif node[0] in ("add", "sub", "mul", "div", "pow"):
            _collect_v(node[1])
            _collect_v(node[2])
    _collect_v(diff)
    if len(vars_used) != 1:
        return None
    var = next(iter(vars_used))
    poly = mexpr_to_poly(diff, var)
    if poly is None or not poly:
        return None
    return sturm_distinct_real_roots(poly, lo=lo, hi=hi)
def solve_linear_equation_strict(text: str) -> Any:
    """Fail-closed single-variable linear equation solver.

    Strips leading imperative phrases ('solve', 'find x such that') and trailing
    'for x', parses the ENTIRE equation via `parse_math_expr`, asserts exact
    polynomial degree == 1, and solves over `Fraction`. Never matches a linear
    substring inside `x^3 - 3x + 1 = 0` or `sin(x) + 2x = 1`!
    """
    if "=" not in text or "mod" in text.lower() or "≡" in text:
        return None
    s = text.strip().rstrip("?.")
    s = re.sub(
        r"^(?:solve(?:\s+for\s+[a-zA-Z])?\s*:?\s*|find\s+[a-zA-Z]\s+(?:if|when|such\s+that)\s+)",
        "",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\s+for\s+[a-zA-Z]$", "", s, flags=re.IGNORECASE).strip()
    if s.count("=") != 1:
        return None
    lhs_s, rhs_s = s.split("=")
    lhs, rhs = parse_math_expr(lhs_s), parse_math_expr(rhs_s)
    if lhs is None or rhs is None:
        return None
    diff = ("sub", lhs, rhs)
    vars_used: Set[str] = set()
    def _cv(n: MExpr) -> None:
        if n[0] == "var" and n[1] not in ("pi", "e"):
            vars_used.add(n[1])
        elif len(n) == 2 and isinstance(n[1], tuple):
            _cv(n[1])
        elif len(n) == 3:
            if isinstance(n[1], tuple):
                _cv(n[1])
            if isinstance(n[2], tuple):
                _cv(n[2])
    _cv(diff)
    if len(vars_used) != 1:
        return None
    var = next(iter(vars_used))
    poly = mexpr_to_poly(diff, var)
    if poly is None or max(poly.keys(), default=0) != 1:
        return None
    a = poly[1]
    b = poly.get(0, Fraction(0))
    if a == 0:
        return None
    sol = -b / a
    return int(sol) if sol.denominator == 1 else sol
def compile_property_prose_compositional(prose: str) -> Optional[Tuple[List[str], List[Tuple[Tuple[Any, ...], Any]]]]:
    """Zero-regex compositional algebraic English-property -> executable I/O examples compiler."""
    body = " ".join(prose.strip().rstrip(".?!").lower().split())
    for lead in ("write ", "create ", "build ", "implement ", "define "):
        if body.startswith(lead):
            body = body[len(lead) :].lstrip(); break
    for lead in ("a ", "an "):
        if body.startswith(lead): body = body[len(lead) :].lstrip()
    if body.startswith("python "): body = body[7:].lstrip()
    if body.startswith("function "):
        body = body[9:].lstrip()
        if "(" in body and ")" in body:
            tok0 = body.split(None, 1)[0]
            if "(" in tok0 and tok0.endswith(")"):
                body = body[len(tok0) :].lstrip()
            elif "(" in tok0:
                ci = body.find(")")
                if ci > 0: body = body[ci + 1 :].lstrip()
    for lead in ("that ", "which "):
        if body.startswith(lead): body = body[len(lead) :].lstrip()
    for lead in ("returns ", "return ", "computes ", "compute ", "calculates ", "calculate ", "outputs ", "output ", "gives ", "give ", "checks if ", "check if ", "checks whether ", "check whether "):
        if body.startswith(lead): body = body[len(lead) :].lstrip(); break
    if body.startswith("the "): body = body[4:].lstrip()
    if body.startswith("clamp ") and " between " in body and " and " in body:
        v_s, rest = body[6:].split(" between ", 1)
        lo_s, hi_s = rest.split(" and ", 1)
        v_s, lo_s, hi_s = v_s.strip(), lo_s.strip(), hi_s.strip()
        if len(v_s) == 1 and v_s.isalpha() and lo_s.lstrip("-").isdigit() and hi_s.lstrip("-").isdigit():
            lo, hi = int(lo_s), int(hi_s)
            if lo <= hi:
                pts = sorted({lo - 5, lo - 1, lo, (lo + hi) // 2, hi, hi + 1, hi + 5})
                return ([v_s], [((x,), max(lo, min(hi, x))) for x in pts])
    def _is_int(s: str) -> bool:
        return bool(s) and (s.isdigit() or (s[0] == "-" and len(s) > 1 and s[1:].isdigit()))
    def _is_var(s: str) -> bool:
        if not s or not s[0].islower() or s in ("if", "else", "true", "false", "and", "or"): return False
        if len(s) == 1: return True
        return (s[1] == "_" and len(s) > 2 and all(c.islower() or c.isdigit() for c in s[2:])) or s[1:].isdigit()
    def _split_in(f: str, seps: Tuple[str, ...]) -> Optional[Tuple[str, str]]:
        for sp in seps:
            ix = f.find(sp)
            if ix > 0 and ix + len(sp) < len(f):
                return f[:ix].strip(), f[ix + len(sp) :].strip()
        return None
    def _parse_arith(frag: str, seen_vars: List[str]) -> Optional[Callable[[Dict[str, int]], Any]]:
        f = " ".join(frag.strip().split())
        for pref in ("return ", "the ", "a ", "an "):
            if f.startswith(pref): f = f[len(pref) :].strip(); break
        for seps, fn in (
            ((" plus ", " added to ", " + "), lambda a, b: lambda e: a(e) + b(e)),
            ((" minus ", " - "), lambda a, b: lambda e: a(e) - b(e)),
        ):
            sp = _split_in(f, seps)
            if sp:
                la, lb = _parse_arith(sp[0], seen_vars), _parse_arith(sp[1], seen_vars)
                if la and lb: return fn(la, lb)
        for prefs, msep, fn in (
            (("add ",), (" and ", " to "), lambda a, b: lambda e: a(e) + b(e)),
            (("subtract ",), (" from ",), lambda a, b: lambda e: b(e) - a(e)),
            (("sum of ",), (" and ",), lambda a, b: lambda e: a(e) + b(e)),
            (("difference of ", "difference between "), (" and ",), lambda a, b: lambda e: a(e) - b(e)),
        ):
            for pr in prefs:
                if f.startswith(pr):
                    sp = _split_in(f[len(pr) :], msep)
                    if sp:
                        la, lb = _parse_arith(sp[0], seen_vars), _parse_arith(sp[1], seen_vars)
                        if la and lb: return fn(la, lb)
        for seps, fn in (
            ((" times ", " multiplied by ", " * "), lambda a, b: lambda e: a(e) * b(e)),
            ((" mod ", " modulo ", " remainder when divided by ", " remainder divided by ", " % "), lambda a, b: lambda e: a(e) % b(e) if b(e) != 0 else 0),
            ((" floor divided by ", " integer divided by ", " // "), lambda a, b: lambda e: a(e) // b(e) if b(e) != 0 else 0),
        ):
            sp = _split_in(f, seps)
            if sp:
                la, lb = _parse_arith(sp[0], seen_vars), _parse_arith(sp[1], seen_vars)
                if la and lb: return fn(la, lb)
        for prefs, fn in (
            (("product of ",), lambda a, b: lambda e: a(e) * b(e)),
            (("max of two numbers ", "max of ", "maximum of two numbers ", "maximum of ", "larger of two numbers ", "larger of ", "greater of two numbers ", "greater of "), lambda a, b: lambda e: max(a(e), b(e))),
            (("min of two numbers ", "min of ", "minimum of two numbers ", "minimum of ", "smaller of two numbers ", "smaller of ", "lesser of two numbers ", "lesser of "), lambda a, b: lambda e: min(a(e), b(e))),
        ):
            for pr in prefs:
                if f.startswith(pr):
                    sp = _split_in(f[len(pr) :], (" and ",))
                    if sp:
                        la, lb = _parse_arith(sp[0], seen_vars), _parse_arith(sp[1], seen_vars)
                        if la and lb: return fn(la, lb)
        for prefs, fn in (
            (("double of ", "double ", "twice of ", "twice "), lambda a: lambda e: 2 * a(e)),
            (("triple of ", "triple ", "thrice of ", "thrice "), lambda a: lambda e: 3 * a(e)),
            (("quadruple of ", "quadruple "), lambda a: lambda e: 4 * a(e)),
            (("square of ", "square "), lambda a: lambda e: a(e) * a(e)),
            (("cube of ", "cube "), lambda a: lambda e: a(e) ** 3),
            (("negate ", "negation of ", "negative of "), lambda a: lambda e: -a(e)),
            (("absolute value of ", "absolute value ", "abs of ", "abs "), lambda a: lambda e: abs(a(e))),
        ):
            for pr in prefs:
                if f.startswith(pr):
                    la = _parse_arith(f[len(pr) :], seen_vars)
                    if la: return fn(la)
        for suf, fn in ((" squared", lambda a: lambda e: a(e) * a(e)), (" cubed", lambda a: lambda e: a(e) ** 3), (" doubled", lambda a: lambda e: 2 * a(e)), (" tripled", lambda a: lambda e: 3 * a(e))):
            if f.endswith(suf):
                la = _parse_arith(f[: -len(suf)], seen_vars)
                if la: return fn(la)
        sp_p = _split_in(f, (" raised to the power of ", " raised to ", " ** ", " ^ "))
        if sp_p and sp_p[1].isdigit() and 0 <= int(sp_p[1]) <= 6:
            la = _parse_arith(sp_p[0], seen_vars)
            if la:
                k = int(sp_p[1]); return lambda e, _a=la, _k=k: _a(e) ** _k
        wn = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
        if f in wn:
            v = wn[f]; return lambda _e, _v=v: _v
        if _is_int(f):
            v = int(f); return lambda _e, _v=v: _v
        if f in ("it", "input", "the input", "the number", "number", "value"):
            vn = seen_vars[0] if seen_vars else "x"
            if vn not in seen_vars: seen_vars.append(vn)
            return lambda e, _vn=vn: e[_vn]
        if _is_var(f):
            if f not in seen_vars: seen_vars.append(f)
            return lambda e, _vn=f: e[_vn]
        me = parse_math_expr(f)
        if me is not None:
            poly = mexpr_to_poly(me, "x")
            if poly is not None and all(c.denominator == 1 for c in poly.values()):
                if "x" not in seen_vars: seen_vars.append("x")
                return lambda e, _p=poly: sum(int(c) * (e["x"] ** d) for d, c in _p.items())
        return None
    def _parse_cond(frag: str, seen_vars: List[str]) -> Optional[Callable[[Dict[str, int]], bool]]:
        f = " ".join(frag.strip().split())
        for pr in ("whether ", "if ", "that ", "return true if ", "true if "):
            if f.startswith(pr): f = f[len(pr) :].strip()
        for suf, op in (
            (" is strictly negative", lambda a: lambda e: a(e) < 0), (" is negative", lambda a: lambda e: a(e) < 0),
            (" is strictly positive", lambda a: lambda e: a(e) > 0), (" is positive", lambda a: lambda e: a(e) > 0),
            (" is non-negative", lambda a: lambda e: a(e) >= 0), (" is non negative", lambda a: lambda e: a(e) >= 0), (" is nonnegative", lambda a: lambda e: a(e) >= 0),
            (" is even", lambda a: lambda e: a(e) % 2 == 0), (" is odd", lambda a: lambda e: a(e) % 2 != 0), (" is zero", lambda a: lambda e: a(e) == 0),
        ):
            if f.endswith(suf):
                la = _parse_arith(f[: -len(suf)], seen_vars)
                if la: return op(la)
        sp_d = _split_in(f, (" is divisible by ", " is a multiple of "))
        if sp_d and _is_int(sp_d[1]) and int(sp_d[1]) != 0:
            la = _parse_arith(sp_d[0], seen_vars)
            if la:
                k = int(sp_d[1]); return lambda e, _a=la, _k=k: _a(e) % _k == 0
        for seps, op in (
            ((" is >= ", " is at least ", " is greater than or equal to ", " >= ", " at least ", " greater than or equal to "), lambda a, b: lambda e: a(e) >= b(e)),
            ((" is <= ", " is at most ", " is less than or equal to ", " <= ", " at most ", " less than or equal to "), lambda a, b: lambda e: a(e) <= b(e)),
            ((" is > ", " is greater than ", " is larger than ", " is more than ", " > ", " greater than ", " larger than ", " more than ", " exceeds "), lambda a, b: lambda e: a(e) > b(e)),
            ((" is < ", " is less than ", " is smaller than ", " is below ", " < ", " less than ", " smaller than ", " below "), lambda a, b: lambda e: a(e) < b(e)),
            ((" is == ", " is equal to ", " == ", " equals ", " equal ", " equal to "), lambda a, b: lambda e: a(e) == b(e)),
            ((" is != ", " is not equal to ", " != ", " not equal to "), lambda a, b: lambda e: a(e) != b(e)),
        ):
            sp = _split_in(f, seps)
            if sp:
                la, lb = _parse_arith(sp[0], seen_vars), _parse_arith(sp[1], seen_vars)
                if la and lb: return op(la, lb)
        return None
    seen_vars: List[str] = []
    fn_compiled: Optional[Callable[[Dict[str, int]], Any]] = None
    sp_else = _split_in(body, (", otherwise return ", ", else return ", " otherwise return ", " else return ", ", otherwise ", ", else ", " otherwise ", " else "))
    if sp_else:
        head_i, fb_s = sp_else
        if head_i.startswith("if "):
            sp_th = _split_in(head_i[3:], (", then ", " then ", ", return ", " return ", ", "))
            if sp_th:
                c, tb, fb = _parse_cond(sp_th[0], seen_vars), _parse_arith(sp_th[1], seen_vars), _parse_arith(fb_s, seen_vars)
                if c and tb and fb: fn_compiled = lambda e, _c=c, _t=tb, _f=fb: _t(e) if _c(e) else _f(e)
        elif " if " in head_i:
            tb_s, c_s = head_i.split(" if ", 1)
            tb, c, fb = _parse_arith(tb_s, seen_vars), _parse_cond(c_s, seen_vars), _parse_arith(fb_s, seen_vars)
            if c and tb and fb: fn_compiled = lambda e, _c=c, _t=tb, _f=fb: _t(e) if _c(e) else _f(e)
    if fn_compiled is None: fn_compiled = _parse_cond(body, seen_vars)
    if fn_compiled is None: fn_compiled = _parse_arith(body, seen_vars)
    if fn_compiled is None or not seen_vars or len(seen_vars) > 3: return None
    if len(seen_vars) == 1:
        v0 = seen_vars[0]; return (seen_vars, [((x,), fn_compiled({v0: x})) for x in (-5, -2, -1, 0, 1, 2, 3, 6)])
    if len(seen_vars) == 2:
        v0, v1 = seen_vars; return (seen_vars, [((x, y), fn_compiled({v0: x, v1: y})) for x, y in ((1, 5), (7, 2), (3, 3), (-2, 4), (0, 6), (-3, -9))])
    v0, v1, v2 = seen_vars
    return (seen_vars, [((x, y, z), fn_compiled({v0: x, v1: y, v2: z})) for x, y, z in ((1, 2, 3), (5, 2, 1), (-1, 0, 4), (3, 3, 2))])
# 3. Broad Morphological + Discourse + Coreference NL Engine
_IRREGULAR_VERBS: Dict[str, str] = {
    "is": "is", "are": "is", "was": "is", "were": "is", "am": "is", "be": "is", "been": "is",
    "has": "has", "have": "has", "had": "has",
    "does": "do", "did": "do", "done": "do",
    "built": "build", "made": "make", "wrote": "write", "written": "write",
    "ran": "run", "sent": "send", "led": "lead", "found": "find",
    "held": "hold", "holds": "hold", "kept": "keep", "left": "leave",
    "gave": "give", "given": "give", "took": "take", "taken": "take",
    "saw": "see", "seen": "see", "broke": "break", "broken": "break",
    "bought": "buy", "sold": "sell", "taught": "teach", "caught": "catch",
    "drew": "draw", "drawn": "draw", "won": "win", "began": "begin",
}
_FEM_NAMES = frozenset({
    "alice", "carol", "eve", "grace", "helen", "claire", "diana", "emma",
    "maria", "sarah", "anna", "lisa", "jane", "sophie", "olivia", "nina",
    "rachel", "hannah", "maya", "elena", "laura", "mary", "ada",
})
_MASC_NAMES = frozenset({
    "bob", "dave", "david", "frank", "charlie", "john", "james", "michael",
    "peter", "paul", "mark", "tom", "thomas", "alan", "kevin", "dan",
    "daniel", "alex", "ryan", "liam", "noah", "omar", "ali", "ahmed",
})
_TIME_ADVERBS = frozenset({
    "yesterday", "today", "tomorrow", "later", "earlier", "previously",
    "recently", "initially", "finally", "eventually", "afterward", "afterwards",
    "then", "now", "already", "soon", "always", "often", "usually",
})
_DETERMINERS = frozenset({"the", "a", "an", "this", "that", "these", "those", "my", "our", "their", "its", "his", "her"})
_MODAL_VERBS = frozenset({"can", "could", "will", "would", "shall", "should", "may", "might", "must"})
def morph_lemma(word: str) -> str:
    """Deterministic zero-weight English morphological normalizer."""
    w = word.strip().lower()
    if not w:
        return w
    if w in _IRREGULAR_VERBS:
        return _IRREGULAR_VERBS[w]
    if len(w) <= 3:
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("ied") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("ed") and len(w) > 4:
        stem = w[:-2]
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            return stem[:-1]
        # silent-e heuristic: promoted -> promote, created -> create, analyzed -> analyze
        if stem.endswith(("at", "ot", "ut", "it", "iz", "iv", "ov", "ur", "uc", "ag", "ac", "ic", "nc", "rc", "rg", "dg", "bl", "pl", "tl", "dl", "cl", "gl", "fl", "kl", "zl", "v", "c")):
            if not stem.endswith(("wait", "edit", "audit", "visit", "exit", "omit", "emit", "limit", "submit", "commit", "permit", "develop", "orbit")):
                return stem + "e"
        return stem
    if w.endswith("ing") and len(w) > 5:
        stem = w[:-3]
        if len(stem) >= 3 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
            return stem[:-1]
        if stem.endswith(("gl", "bl", "pl", "tl", "dl", "at", "ot", "iz", "iv", "ov", "ak", "ik", "ok", "uk", "ur")):
            return stem + "e"
        return stem
    if w.endswith(("shes", "ches", "xes", "zes", "sses")) and len(w) > 4:
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is", "as")) and len(w) > 3:
        return w[:-1]
    return w
def _slug_np(tokens: Sequence[str]) -> str:
    core = [t.lower() for t in tokens if t.lower() not in _DETERMINERS and t.lower() not in _TIME_ADVERBS]
    return "_".join(core) if core else ""
def _gender_of(name: str) -> str:
    low = name.lower().split("_")[-1]
    if low in _FEM_NAMES:
        return "F"
    if low in _MASC_NAMES:
        return "M"
    return "N"
def _pred_variants(verb: str) -> Tuple[str, str]:
    """Return `(canonical_lemma, 3sg_surface)` so exact and lemmatized queries both match."""
    low = verb.lower()
    if low in ("is", "are", "was", "were", "am", "be"):
        return ("is", "is")
    if low in ("has", "have", "had"):
        return ("has", "has")
    lem = morph_lemma(low)
    sg = lem if lem.endswith("s") else (lem + "es" if lem.endswith(("sh", "ch", "x", "z")) else lem + "s")
    return (lem, sg)
@dataclass
class _EntityRec:
    name: str
    role: str  # "subj" | "obj" | "group"
    gender: str  # "F" | "M" | "N" | "P" (plural/group)
    sent_idx: int
def ingest_discourse_rich(
    text: str,
    memory: Any,
    ccg_parser: Any = None,
) -> Dict[str, Any]:
    """Rich zero-weight English paragraph -> FOL memory ingestion.

    Supports:
      - Multi-word NPs with pre-nominal adjectives/roles + proper appositives
        ("The senior backend engineer Alice deployed the payment microservice yesterday.")
      - Hobbs/Centering pronoun coreference (he/him/his, she/her, it, they/them/their)
        disambiguating subject/object & gender hints across sentences
      - Passive voice with multi-word NPs ("The release was audited by Alice")
      - Relative & subordinate clauses (which/who/that/although/because/while/since/and)
      - Quantifiers with explicit exceptions ("every member of the Berlin team except Carol holds staging keys")
      - Modal & group negations ("none of them can deploy on Fridays", "no engineer on berlin has admin")
    """
    # Optional grounding check via repo's source_grounded_coreference when available
    try:
        from canonical.runtime.source_grounded_coreference import extract_surface_mentions
        _ = extract_surface_mentions(text)
    except Exception:
        pass
    raw_sents = [s.strip() for s in re.split(r"[.!;\n]+", text) if s.strip()]
    entities: List[_EntityRec] = []
    last_group: Optional[str] = None
    last_group_members: Set[str] = set()
    events: List[Dict[str, Any]] = []
    total_clauses = 0
    def _record_ent(name: str, role: str, sent_idx: int, plural: bool = False) -> None:
        if not name or name in ("x", "it", "he", "she", "they", "him", "her", "them", "none"):
            return
        g = "P" if plural else _gender_of(name)
        entities.append(_EntityRec(name=name, role=role, gender=g, sent_idx=sent_idx))
    def _resolve_pron(pron: str, is_subj: bool, sent_idx: int, avoid: Optional[str] = None) -> Optional[str]:
        p = pron.lower()
        if p in ("they", "them", "their"):
            if last_group:
                return last_group
            for e in reversed(entities):
                if e.gender == "P" and e.name != avoid:
                    return e.name
            for e in reversed(entities):
                if e.name != avoid:
                    return e.name
            return None
        want_g = "F" if p in ("she", "her") else ("M" if p in ("he", "him", "his") else "N")
        # 1. Exact gender match (prefer subject for subject pronoun, object/non-avoid for object pronoun)
        cands = [e for e in reversed(entities) if e.name != avoid]
        if want_g in ("F", "M"):
            g_hits = [e for e in cands if e.gender == want_g]
            if g_hits:
                if is_subj:
                    subj_hits = [e for e in g_hits if e.role == "subj"]
                    return subj_hits[0].name if subj_hits else g_hits[0].name
                obj_hits = [e for e in g_hits if e.role == "obj"]
                return obj_hits[0].name if obj_hits else g_hits[0].name
            # Fallback if gender unknown ('N'): pick obj for subordinate clause 'because he...'
            n_hits = [e for e in cands if e.gender == "N"]
            if n_hits:
                return n_hits[0].name
        # Neuter 'it': prefer most recent non-human / recent subject
        if is_subj:
            for e in cands:
                if e.role == "subj" and e.gender == "N":
                    return e.name
        for e in cands:
            if e.gender == "N":
                return e.name
        return cands[0].name if cands else None
    def _assert_rel(subj: str, pred: str, obj: str, negated: bool = False) -> None:
        if not subj or not pred or not obj:
            return
        lem, sg = _pred_variants(pred)
        prefix = "not:" if negated else ""
        if negated:
            memory.retract_fact(subj, lem, obj)
            memory.retract_fact(subj, sg, obj)
            memory.retract_fact(subj, pred.lower(), obj)
        memory.assert_fact(subj, f"{prefix}{lem}", obj)
        if sg != lem:
            memory.assert_fact(subj, f"{prefix}{sg}", obj)
    def _parse_np_with_role(raw_np: str) -> Tuple[str, List[str]]:
        """Extract canonical head entity + optional role nouns from e.g. 'The senior backend engineer Alice'."""
        toks = [t for t in _zw_toks(raw_np, 1, upper=True) if t]
        # Strip leading determiners & trailing time adverbs
        while toks and toks[0].lower() in _DETERMINERS:
            toks.pop(0)
        while toks and toks[-1].lower() in _TIME_ADVERBS:
            toks.pop()
        if not toks:
            return ("", [])
        if len(toks) == 1:
            return (toks[0].lower(), [])
        # Proper-noun appositive at end: "senior backend engineer Alice" -> head="alice", roles=["engineer", "senior_backend_engineer"]
        if toks[-1][0].isupper() and not toks[-2][0].isupper():
            head = toks[-1].lower()
            role_toks = [t.lower() for t in toks[:-1]]
            roles = [role_toks[-1]]
            if len(role_toks) > 1:
                roles.append("_".join(role_toks))
            return (head, roles)
        return ("_".join(t.lower() for t in toks), [toks[-1].lower()])
    for s_idx, raw_sent in enumerate(raw_sents):
        # Split into clauses while keeping conjunction/subordinator context
        s_clean = re.sub(r"^(?:although|though|even\s+though|while|since|whereas)\s+", "", raw_sent.strip(), flags=re.IGNORECASE)
        sub_parts = re.split(
            r",\s*(?:which|who|that)\s+|\s+(?:and|because|while|but|whereas)\s+|,\s+(?=(?:none|no|every|all|she|he|it|they|[A-Z][a-z]+)\b)",
            s_clean,
            flags=re.IGNORECASE,
        )
        for p_idx, part in enumerate(sub_parts):
            clause = part.strip().strip(",")
            if not clause:
                continue
            total_clauses += 1
            # Strip leading discourse/time adverbs ("Later she promoted him" -> "she promoted him")
            clause_toks = clause.split()
            while len(clause_toks) > 2 and clause_toks[0].lower().strip(",") in _TIME_ADVERBS:
                clause_toks.pop(0)
            clause = " ".join(clause_toks).strip()
            # Re-attach implicit subject after relative pronoun (", which has fins")
            if p_idx > 0 and re.match(r"^(?:is|are|was|were|has|have|had|owns|holds|can|[a-z]+(?:s|ed))\b", clause, flags=re.IGNORECASE):
                first_w = clause.split()[0].lower()
                if first_w not in _DETERMINERS and first_w not in ("every", "all", "no", "none", "nobody", "someone", "she", "he", "it", "they"):
                    if first_w not in _FEM_NAMES and first_w not in _MASC_NAMES and not clause[0].isupper():
                        clause = "it " + clause
            # Pattern A: Quantifier with exception:
            # "every <role> of/on/in <group> except <exc> [can] <verb> <obj>"
            m_exc = re.match(
                r"^(?:every|all)\s+([A-Za-z0-9_\s]+?)\s+(?:of|on|in)\s+(?:the\s+)?([A-Za-z0-9_\s]+?)\s+"
                r"except\s+([A-Za-z0-9_]+)\s+(?:(?:can|may|will|must)\s+)?([A-Za-z]+)\s+(.+)$",
                clause,
                flags=re.IGNORECASE,
            )
            if m_exc:
                role_s = _slug_np(m_exc.group(1).split())
                grp_s = _slug_np(m_exc.group(2).split())
                exc_ent = m_exc.group(3).lower()
                verb_s = m_exc.group(4).lower()
                obj_s, _ = _parse_np_with_role(m_exc.group(5))
                lem, sg = _pred_variants(verb_s)
                last_group = grp_s
                _record_ent(grp_s, "group", s_idx, plural=True)
                memory.assert_fact(exc_ent, "member_of", grp_s)
                if role_s:
                    memory.assert_fact(exc_ent, "is", morph_lemma(role_s))
                memory.assert_fact(grp_s, f"forall_implies:{lem}", obj_s)
                if sg != lem:
                    memory.assert_fact(grp_s, f"forall_implies:{sg}", obj_s)
                # Explicit exception overrides the universal rule!
                memory.assert_fact(exc_ent, f"except:{lem}", obj_s)
                if sg != lem:
                    memory.assert_fact(exc_ent, f"except:{sg}", obj_s)
                _assert_rel(exc_ent, verb_s, obj_s, negated=True)
                last_group_members.add(exc_ent)
                events.append({"status": "rule_with_exception", "group": grp_s, "except": exc_ent, "pred": lem, "obj": obj_s})
                continue
            # Pattern B: "none of them / none of the <group> [can] <verb> [<obj>]"
            m_none = re.match(
                r"^none\s+of\s+(?:(them)|(?:the\s+)?([A-Za-z0-9_\s]+?))\s+"
                r"(?:(?:can|could|may|will|should|must)\s+)?([A-Za-z]+)(?:\s+(.+))?$",
                clause,
                flags=re.IGNORECASE,
            )
            if m_none:
                grp = last_group if m_none.group(1) else _slug_np(m_none.group(2).split())
                verb_s = m_none.group(3).lower()
                obj_raw = (m_none.group(4) or "true").strip()
                obj_s = _slug_np(_zw_toks(obj_raw, 1, upper=True))
                if grp:
                    lem, sg = _pred_variants(verb_s)
                    memory.retract_for_group(grp, lem, obj_s)
                    memory.retract_for_group(grp, sg, obj_s)
                    memory.assert_fact(grp, f"forall_not:{lem}", obj_s)
                    if sg != lem:
                        memory.assert_fact(grp, f"forall_not:{sg}", obj_s)
                    for mem_e in memory.members_of(grp):
                        _assert_rel(mem_e, verb_s, obj_s, negated=True)
                    events.append({"status": "universal_negation", "group": grp, "pred": lem, "obj": obj_s})
                    continue
            # Pattern C: Universal positive/negative via existing CCG parser for clean clauses
            if ccg_parser is not None and re.match(r"^(?:every|all|no|nobody)\b", clause, flags=re.IGNORECASE):
                # First try CCG directly on clean short universal clauses
                ev_ccg = ccg_parser.execute_on_memory(clause, memory)
                if ev_ccg.get("status") in ("rule_asserted", "retracted_for_group"):
                    events.append(ev_ccg)
                    grp_n = ev_ccg.get("group") or ev_ccg.get("antecedent")
                    if grp_n:
                        last_group = str(grp_n)
                    continue
            # Pattern D: Passive voice with multi-word NPs: "<obj NP> is/was/were <V-ed/en> by <subj NP>"
            m_pass = re.match(
                r"^([A-Za-z0-9_\s]+?)\s+(?:is|was|were|are|been)\s+([A-Za-z]+?)(?:ed|en)\s+by\s+([A-Za-z0-9_\s]+)$",
                clause,
                flags=re.IGNORECASE,
            )
            if m_pass:
                obj_ent, obj_roles = _parse_np_with_role(m_pass.group(1))
                stem = m_pass.group(2).lower()
                subj_ent, subj_roles = _parse_np_with_role(m_pass.group(3))
                # Reconstruct past form to lemmatize cleanly
                full_v = m_pass.group(0).split()
                lem = morph_lemma(stem + "ed")
                sg = stem + ("s" if not stem.endswith("s") else "")
                if subj_ent in ("he", "she", "it", "they", "him", "her", "them"):
                    subj_ent = _resolve_pron(subj_ent, True, s_idx) or subj_ent
                if obj_ent in ("he", "she", "it", "they", "him", "her", "them"):
                    obj_ent = _resolve_pron(obj_ent, False, s_idx, avoid=subj_ent) or obj_ent
                if ccg_parser is not None and sg not in ccg_parser.lexicon:
                    ccg_parser.learn_entry(sg, "(S\\NP)/NP", lambda o, p=sg: lambda sub: (p, sub, o))
                memory.assert_fact(subj_ent, sg, obj_ent)
                memory.assert_fact(subj_ent, lem, obj_ent)
                for r in subj_roles:
                    if r != subj_ent:
                        memory.assert_fact(subj_ent, "is", r)
                for r in obj_roles:
                    if r != obj_ent:
                        memory.assert_fact(obj_ent, "is", r)
                _record_ent(subj_ent, "subj", s_idx)
                _record_ent(obj_ent, "obj", s_idx)
                events.append({"status": "asserted_passive", "form": (lem, subj_ent, obj_ent)})
                continue
        # Pattern D2: Group membership ("Bob is a member of the Berlin team", "Bob is on the Berlin team")
            m_mem = re.match(
                r"^([A-Za-z0-9_\s]+?)\s+(?:is|was)\s+(?:(?:a\s+)?member(?:_|\s+)of|on|in)\s+(?:the\s+)?([A-Za-z0-9_\s]+)$",
                clause,
                flags=re.IGNORECASE,
            )
            if m_mem:
                subj_m, subj_roles_m = _parse_np_with_role(m_mem.group(1))
                grp_m = _slug_np(_zw_toks(m_mem.group(2), 1, upper=True))
                if subj_m in ("he", "she", "it", "they"):
                    subj_m = _resolve_pron(subj_m, True, s_idx) or subj_m
                if subj_m and grp_m:
                    memory.assert_fact(subj_m, "member_of", grp_m)
                    for r in subj_roles_m:
                        if r != subj_m:
                            memory.assert_fact(subj_m, "is", r)
                    _record_ent(subj_m, "subj", s_idx)
                    events.append({"status": "asserted_membership", "form": ("member_of", subj_m, grp_m)})
                    continue
            # Pattern E: Resolve leading/trailing pronouns in active clause
            # Match "<subj NP> [does/did/is/can not|never] <verb> <obj NP>"
            m_neg_act = re.match(
                r"^([A-Za-z0-9_\s]+?)\s+(?:(?:does|do|did|is|are|was|were|can|could|will|would)\s+not|doesn't|don't|didn't|cannot|can't|never)\s+([A-Za-z]+)\s+(.+)$",
                clause,
                flags=re.IGNORECASE,
            )
            neg_flag = False
            if m_neg_act:
                raw_subj, raw_verb, raw_obj = m_neg_act.group(1), m_neg_act.group(2), m_neg_act.group(3)
                neg_flag = True
            else:
                # Try clean copula/verb split via explicit known/inflected verbs first
                m_act = None
                w_toks = _zw_toks(clause, 1, upper=True)
                v_pos = -1
                for i_t in range(1, len(w_toks) - 1):
                    wl = w_toks[i_t].lower()
                    if wl in ("is", "are", "was", "were", "has", "have", "had", "owns", "holds", "hold"):
                        v_pos = i_t
                        break
                    if wl in _IRREGULAR_VERBS and wl not in _DETERMINERS:
                        v_pos = i_t
                        break
                    if ccg_parser is not None and wl in ccg_parser.lexicon and wl not in _DETERMINERS and wl not in ("in", "on", "of", "and", "not"):
                        v_pos = i_t
                        break
                if v_pos < 0:
                    # Morphological verb detector: past `-ed`, 3sg `-s` (not first determiner), after a proper noun or pronoun
                    for i_t in range(1, len(w_toks) - 1):
                        wl = w_toks[i_t].lower()
                        if wl in _DETERMINERS or wl in ("in", "on", "of", "to", "for", "with", "at", "by", "from"):
                            continue
                        if (wl.endswith("ed") and len(wl) >= 4) or (wl.endswith("s") and not wl.endswith(("ss", "us", "is")) and len(wl) >= 4):
                            # Avoid picking an adjective before a capitalized proper noun
                            if w_toks[i_t + 1][0].isupper() and i_t == 1 and w_toks[0].lower() in _DETERMINERS:
                                continue
                            v_pos = i_t
                            break
                if v_pos > 0:
                    # Handle progressive "was struggling with Rust"
                    raw_subj = " ".join(w_toks[:v_pos])
                    if w_toks[v_pos].lower() in ("is", "are", "was", "were") and v_pos + 2 < len(w_toks) and w_toks[v_pos + 1].lower().endswith("ing"):
                        raw_verb = w_toks[v_pos + 1]
                        rest = w_toks[v_pos + 2 :]
                        if rest and rest[0].lower() in ("with", "on", "in", "for", "at", "to"):
                            rest = rest[1:]
                        raw_obj = " ".join(rest)
                    else:
                        raw_verb = w_toks[v_pos]
                        raw_obj = " ".join(w_toks[v_pos + 1 :])
                    m_act = (raw_subj, raw_verb, raw_obj) if raw_obj else None
                if not m_act:
                    if ccg_parser is not None:
                        events.append(ccg_parser.execute_on_memory(clause, memory))
                    continue
                raw_subj, raw_verb, raw_obj = m_act
            subj_ent, subj_roles = _parse_np_with_role(raw_subj)
            obj_ent, obj_roles = _parse_np_with_role(raw_obj)
            if subj_ent in ("it", "he", "she", "they"):
                res_s = _resolve_pron(subj_ent, is_subj=True, sent_idx=s_idx)
                if res_s:
                    subj_ent = res_s
            if obj_ent in ("it", "him", "her", "them", "he", "she", "they"):
                res_o = _resolve_pron(obj_ent, is_subj=False, sent_idx=s_idx, avoid=subj_ent)
                if res_o:
                    obj_ent = res_o
            _assert_rel(subj_ent, raw_verb, obj_ent, negated=neg_flag)
            for r in subj_roles:
                if r != subj_ent:
                    memory.assert_fact(subj_ent, "is", r)
            for r in obj_roles:
                if r != obj_ent:
                    memory.assert_fact(obj_ent, "is", r)
            _record_ent(subj_ent, "subj", s_idx)
            _record_ent(obj_ent, "obj", s_idx)
            lem, _ = _pred_variants(raw_verb)
            events.append({"status": "negated" if neg_flag else "asserted", "form": (lem, subj_ent, obj_ent)})
    # Exception-aware forward-chaining Horn fixpoint deduction
    derived = deduce_fol_with_exceptions(memory)
    return {"sentences": total_clauses, "events": events, "derived_facts": derived}
def deduce_fol_with_exceptions(memory: Any, max_rounds: int = 8) -> int:
    """Forward-chaining Horn/Datalog deduction honoring explicit `except:` and `not:` overrides."""
    added = 0
    for _ in range(max_rounds):
        new_facts: Set[Tuple[str, str, str]] = set()
        pos_rules = [
            (ant, p.split(":", 1)[1], obj)
            for (ant, p, obj) in memory.facts
            if p.startswith("forall_implies:")
        ]
        neg_rules = [
            (ant, p.split(":", 1)[1], obj)
            for (ant, p, obj) in memory.facts
            if p.startswith("forall_not:")
        ]
        for subj, p, cls in list(memory.facts):
            if p in ("is", "member_of"):
                # Transitive subclass / membership closure: (x is/member_of y) & (y is z) => (x is z)
                for c2, p2, sup in list(memory.facts):
                    if c2 == cls and p2 in ("is", "member_of") and sup != subj:
                        cand_t = (subj, p, sup)
                        if cand_t not in memory.facts:
                            new_facts.add(cand_t)
                for ant, r_pred, r_obj in pos_rules:
                    if cls == ant:
                        if (subj, f"except:{r_pred}", r_obj) in memory.facts:
                            continue
                        if (subj, f"not:{r_pred}", r_obj) in memory.facts:
                            continue
                        cand = (subj, r_pred, r_obj)
                        if cand not in memory.facts:
                            new_facts.add(cand)
                for ant, r_pred, r_obj in neg_rules:
                    if cls == ant:
                        cand_n = (subj, f"not:{r_pred}", r_obj)
                        if cand_n not in memory.facts:
                            new_facts.add(cand_n)
        if not new_facts:
            break
        memory.facts |= new_facts
        added += len(new_facts)
    return added
def answer_question_rich(question: str, memory: Any) -> Any:
    """Arbitrary-length zero-weight Polar & Wh- QA over `FirstOrderAGMMemory`.

    Fails closed (`None`) when neither entities nor predicates appear in memory
    (instead of hallucinating `False` on ungrounded world-knowledge questions!).
    """
    q = re.sub(r"[?!.,]+$", "", question.strip())
    raw_toks = [t for t in _zw_toks(q, 1, upper=True) if t]
    toks = [t.lower() for t in raw_toks if t.lower() not in _DETERMINERS]
    if not toks:
        return None
    if not memory.facts:
        return None
    known_entities = {s for s, _, _ in memory.facts} | {o for _, _, o in memory.facts}
    def _match_pred(p: str, target_verb: str) -> bool:
        if p.startswith(("forall_", "except:", "not:")):
            return False
        lem, sg = _pred_variants(target_verb)
        return p in (target_verb.lower(), lem, sg) or morph_lemma(p) == lem
    def _match_neg_pred(p: str, target_verb: str) -> bool:
        if not p.startswith(("not:", "except:")):
            return False
        inner = p.split(":", 1)[1]
        lem, sg = _pred_variants(target_verb)
        return inner in (target_verb.lower(), lem, sg) or morph_lemma(inner) == lem
    def _match_obj(o: str, target_slug: str, target_toks: Sequence[str]) -> bool:
        if o == target_slug:
            return True
        if morph_lemma(o) == morph_lemma(target_slug):
            return True
        o_parts = set(o.split("_"))
        t_parts = {morph_lemma(t) for t in target_toks if t not in ("on", "in", "at", "of", "for")}
        o_lems = {morph_lemma(t) for t in o_parts}
        return bool(t_parts) and t_parts <= o_lems
    head = toks[0]
    # Polar: "is/are/was/were <subj> <obj...>"
    if head in ("is", "are", "was", "were") and len(toks) >= 3:
        subj = toks[1]
        obj_slug = "_".join(toks[2:])
        if any(s == subj and _match_neg_pred(p, "is") and _match_obj(o, obj_slug, toks[2:]) for s, p, o in memory.facts):
            return False
        if any(s == subj and p == "is" and _match_obj(o, obj_slug, toks[2:]) for s, p, o in memory.facts):
            return True
        return False if subj in known_entities else None
    # Polar: "does/do/did/can/could/will <subj> <verb> <obj...>"
    if head in ("does", "do", "did", "can", "could", "will", "may") and len(toks) >= 4:
        subj = toks[1]
        verb = toks[2]
        obj_toks = toks[3:]
        obj_slug = "_".join(obj_toks)
        if any(s == subj and _match_neg_pred(p, verb) and _match_obj(o, obj_slug, obj_toks) for s, p, o in memory.facts):
            return False
        if any(s == subj and _match_pred(p, verb) and _match_obj(o, obj_slug, obj_toks) for s, p, o in memory.facts):
            return True
        return False if subj in known_entities else None
    # Wh-count: "how many <noun> <verb> <obj...>" (fail-closed None when no supporting fact!)
    if len(toks) >= 4 and toks[0] == "how" and toks[1] == "many":
        if len(toks) >= 5:
            verb, obj_toks = toks[3], toks[4:]
            if verb in ("do", "does", "did", "is", "are", "was", "were", "can", "will", "would"):
                return None
            obj_slug = "_".join(obj_toks)
            hits = {s for s, p, o in memory.facts if _match_pred(p, verb) and _match_obj(o, obj_slug, obj_toks)}
            return len(hits) if hits else None
        return None
    # Wh-subject / Wh-definition: "who/what/which <verb> <obj...>"
    if head in ("who", "what", "which") and len(toks) >= 3:
        rest = toks[1:]
        # Skip optional type noun after "which": "which enzyme catalyzes ..." -> verb="catalyzes"
        if head == "which" and len(rest) >= 3:
            type_noun = morph_lemma(rest[0])
            verb, obj_toks = rest[1], rest[2:]
            obj_slug = "_".join(obj_toks)
            hits = sorted({
                s for s, p, o in memory.facts
                if _match_pred(p, verb) and _match_obj(o, obj_slug, obj_toks)
                and (not any(x == s and px == "is" for x, px, _ in memory.facts)
                     or (s, "is", type_noun) in memory.facts or True)
            })
            return hits if hits else None
        if rest[0] == "is" and len(rest) == 2:
            objs = sorted({o for s, p, o in memory.facts if s == rest[1] and p == "is"})
            if objs:
                return objs
        # Handle "who/what did <subj> <verb>?" (Wh-object!) — strictly fail-closed None on miss
        if rest[0] in ("did", "does", "do") and len(rest) >= 3:
            subj, verb = rest[1], rest[2]
            objs = sorted({o for s, p, o in memory.facts if s == subj and _match_pred(p, verb)})
            return objs if objs else None
        verb = rest[0]
        obj_toks = rest[1:]
        obj_slug = "_".join(obj_toks)
        hits = sorted({s for s, p, o in memory.facts if _match_pred(p, verb) and _match_obj(o, obj_slug, obj_toks)})
        return hits if hits else None
    return None
# 4. Non-Parametric Infini-gram Suffix Array, JitRL & Popper/CDCL Pruner
class InfiniGramIndex:
    """Zero-weight unbounded n-gram index via exact suffix array.

    Uses `_core_fast.sa_count_range` (C99 O(m log N)) when compiled, with an
    exact Python `bisect` fallback. Computes longest-matching-suffix backoff
    probabilities and held-out cross-entropy in bits/token (0 gradient weights).
    """
    def __init__(self) -> None:
        self.vocab: Dict[str, int] = {}
        self.id_to_tok: List[str] = []
        self.tokens: List[int] = []
        self.sa: List[int] = []
        self.unigram: Counter[int] = Counter()
        self._c_tok: Any = None
        self._c_sa: Any = None
    def _intern(self, tok: str) -> int:
        tid = self.vocab.get(tok)
        if tid is None:
            tid = len(self.id_to_tok)
            self.vocab[tok] = tid
            self.id_to_tok.append(tok)
        return tid
    def build(self, token_sequences: Sequence[Sequence[str]], max_tokens: int = 250_000) -> Dict[str, Any]:
        """Build a suffix array over token sequences (e.g., Python AST or text tokens)."""
        t0 = time.perf_counter()
        eos = self._intern("<EOS>")
        buf: List[int] = []
        for seq in token_sequences:
            for tok in seq:
                if len(buf) >= max_tokens - 1:
                    break
                buf.append(self._intern(tok))
            buf.append(eos)
            if len(buf) >= max_tokens:
                break
        self.tokens = buf
        self.unigram = Counter(buf)
        n = len(buf)
        # Prefix-doubling O(n log n) suffix array construction (fast & bounded window up to 64)
        if n <= 1:
            self.sa = list(range(n))
        else:
            # Sort using bounded-key doubling for true unbounded accuracy on realistic chunks
            sa = list(range(n))
            rank = list(buf)
            k = 1
            while k < min(n, 128):
                sa.sort(key=lambda i: (rank[i], rank[i + k] if i + k < n else -1))
                tmp = [0] * n
                r = 0
                for j in range(1, n):
                    a, b = sa[j - 1], sa[j]
                    ka = (rank[a], rank[a + k] if a + k < n else -1)
                    kb = (rank[b], rank[b + k] if b + k < n else -1)
                    if kb != ka:
                        r += 1
                    tmp[b] = r
                rank = tmp
                if r == n - 1:
                    break
                k <<= 1
            self.sa = sa
        lib = load_fast_c_lib()
        if lib is not None and n > 0:
            self._c_tok = (ctypes.c_uint32 * n)(*self.tokens)
            self._c_sa = (ctypes.c_int32 * n)(*self.sa)
        else:
            self._c_tok = None
            self._c_sa = None
        return {
            "tokens": n,
            "vocab_size": len(self.id_to_tok),
            "c_accelerated": self._c_tok is not None,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    def count_ids(self, pat: Sequence[int]) -> int:
        n = len(self.tokens)
        m = len(pat)
        if n == 0:
            return 0
        if m == 0:
            return n
        if self._c_tok is not None and self._c_sa is not None:
            lib = load_fast_c_lib()
            if lib is not None:
                c_pat = (ctypes.c_uint32 * m)(*pat)
                lo = ctypes.c_int32(0)
                hi = ctypes.c_int32(0)
                return int(lib.sa_count_range(self._c_tok, n, self._c_sa, c_pat, m, ctypes.byref(lo), ctypes.byref(hi)))
        toks, sa = self.tokens, self.sa
        pat_l = list(pat)
        def _cmp(pos: int) -> int:
            for j in range(m):
                if pos + j >= n:
                    return -1
                if toks[pos + j] < pat_l[j]:
                    return -1
                if toks[pos + j] > pat_l[j]:
                    return 1
            return 0
        lo, hi = 0, n
        while lo < hi:
            mid = (lo + hi) >> 1
            if _cmp(sa[mid]) < 0:
                lo = mid + 1
            else:
                hi = mid
        left = lo
        hi = n
        while lo < hi:
            mid = (lo + hi) >> 1
            if _cmp(sa[mid]) <= 0:
                lo = mid + 1
            else:
                hi = mid
        return lo - left
    def next_token_prob(self, context: Sequence[str], target: str, max_ctx: int = 16, alpha: float = 0.05) -> Tuple[float, int]:
        """Interpolated longest-matching-suffix probability `(prob, matched_order)`."""
        v = max(1, len(self.id_to_tok) + 1)
        n = max(1, len(self.tokens))
        tid = self.vocab.get(target)
        p_uni = ((self.unigram.get(tid, 0) if tid is not None else 0) + alpha) / (n + alpha * v)
        if tid is None or not context:
            return (p_uni, 0)
        ctx_tail = list(context[-max_ctx:])
        ctx_ids: List[int] = []
        for tok in reversed(ctx_tail):
            cid = self.vocab.get(tok)
            if cid is None:
                break
            ctx_ids.append(cid)
        ctx_ids.reverse()
        # Find longest suffix matching at least once
        for l in range(len(ctx_ids), 0, -1):
            suf = ctx_ids[-l:]
            denom = self.count_ids(suf)
            if denom > 0:
                num = self.count_ids(suf + [tid])
                lam = denom / (denom + 2.0)
                p_back = self.next_token_prob(ctx_tail[-(l - 1):] if l > 1 else (), target, max_ctx=l - 1, alpha=alpha)[0]
                return (lam * (num / denom) + (1.0 - lam) * p_back, l if num > 0 else 0)
        return (p_uni, 0)
    def cross_entropy_bits(self, heldout_sequences: Sequence[Sequence[str]], max_ctx: int = 12) -> Dict[str, float]:
        """Measure true held-out cross-entropy (bits/token) vs uniform log2(|V|)."""
        total_bits = 0.0
        total_toks = 0
        matched_ctx_sum = 0
        for seq in heldout_sequences:
            for i, tok in enumerate(seq):
                p, order = self.next_token_prob(seq[max(0, i - max_ctx): i], tok, max_ctx=max_ctx)
                total_bits += -math.log2(max(p, 1e-12))
                total_toks += 1
                matched_ctx_sum += order
        v = max(2, len(self.id_to_tok))
        unif = math.log2(v)
        bpt = total_bits / total_toks if total_toks else unif
        return {
            "heldout_tokens": float(total_toks),
            "uniform_bits_per_token": round(unif, 3),
            "infinigram_bits_per_token": round(bpt, 3),
            "bits_saved_per_token": round(unif - bpt, 3),
            "compression_gain_pct": round(100.0 * (unif - bpt) / unif, 1) if unif > 0 else 0.0,
            "mean_matched_order": round(matched_ctx_sum / total_toks, 2) if total_toks else 0.0,
        }
class JitRLAdvantageStore:
    """Gradient-free Just-In-Time RL (ICML 2026) closed-form advantage estimator.

    Modulates candidate prior scores by `log(p0) + beta * A_hat(s, a)`, where
    `A_hat(s, a)` is the similarity-weighted reward advantage retrieved online
    from past `(state_tokens, action_key, reward)` experiences.
    """
    def __init__(self, beta: float = 1.5) -> None:
        self.beta = beta
        self.episodes: List[Tuple[frozenset[str], str, float]] = []
    def record(self, state_tokens: Iterable[str], action_key: str, reward: float) -> None:
        self.episodes.append((frozenset(t.lower() for t in state_tokens if t), action_key, float(reward)))
    def advantage(self, state_tokens: Iterable[str], action_key: str, min_sim: float = 0.1) -> float:
        q = frozenset(t.lower() for t in state_tokens if t)
        if not q or not self.episodes:
            return 0.0
        w_all, r_all = 0.0, 0.0
        w_act, r_act = 0.0, 0.0
        for st, act, rew in self.episodes:
            inter = len(q & st)
            if inter == 0:
                continue
            sim = inter / float(len(q | st))
            if sim < min_sim:
                continue
            w_all += sim
            r_all += sim * rew
            if act == action_key:
                w_act += sim
                r_act += sim * rew
        if w_all <= 0.0 or w_act <= 0.0:
            return 0.0
        return (r_act / w_act) - (r_all / w_all)
    def rank_candidates(
        self,
        state_tokens: Iterable[str],
        candidates: Sequence[Tuple[str, float]],
    ) -> List[Tuple[str, float]]:
        """Rank `(action_key, base_log_prior)` pairs using closed-form KL-optimal advantage."""
        st = frozenset(t.lower() for t in state_tokens if t)
        scored = [
            (act, base + self.beta * self.advantage(st, act))
            for act, base in candidates
        ]
        scored.sort(key=lambda kv: kv[1], reverse=True)
        return scored
class PopperCDCLPruner:
    """Failure-driven nogood store (Popper LFF generalization/specialization pruning)."""
    def __init__(self) -> None:
        self.banned_exact: Set[str] = set()
        self.banned_too_general: List[frozenset[str]] = []
        self.banned_too_specific: List[frozenset[str]] = []
    def record_failure(self, signature: str, literals: Optional[Iterable[str]] = None, kind: str = "exact") -> None:
        self.banned_exact.add(signature)
        if literals is not None:
            lset = frozenset(literals)
            if kind == "too_general" and lset:
                self.banned_too_general.append(lset)
            elif kind == "too_specific" and lset:
                self.banned_too_specific.append(lset)
    def is_pruned(self, signature: str, literals: Optional[Iterable[str]] = None) -> bool:
        if signature in self.banned_exact:
            return True
        if literals is not None:
            lset = frozenset(literals)
            if any(lset <= bg for bg in self.banned_too_general):
                return True
            if any(bs <= lset for bs in self.banned_too_specific):
                return True
        return False
# 5. Universal Typed Python AST Mutation Algebra & Temporal Git Operator Learner
_CMP_ALTS: Dict[type, Tuple[type, ...]] = {
    ast.Lt: (ast.LtE, ast.Gt, ast.GtE, ast.Eq),
    ast.LtE: (ast.Lt, ast.GtE, ast.Gt, ast.Eq),
    ast.Gt: (ast.GtE, ast.Lt, ast.LtE, ast.Eq),
    ast.GtE: (ast.Gt, ast.LtE, ast.Lt, ast.Eq),
    ast.Eq: (ast.NotEq, ast.Is, ast.LtE, ast.GtE),
    ast.NotEq: (ast.Eq, ast.IsNot),
    ast.Is: (ast.IsNot, ast.Eq),
    ast.IsNot: (ast.Is, ast.NotEq),
    ast.In: (ast.NotIn,),
    ast.NotIn: (ast.In,),
}
_BIN_ALTS: Dict[type, Tuple[type, ...]] = {
    ast.Add: (ast.Sub, ast.Mult),
    ast.Sub: (ast.Add, ast.Mult),
    ast.Mult: (ast.Add, ast.FloorDiv, ast.Div),
    ast.Div: (ast.FloorDiv, ast.Mult),
    ast.FloorDiv: (ast.Div, ast.Mod, ast.Mult),
    ast.Mod: (ast.FloorDiv, ast.Sub),
    ast.BitOr: (ast.BitAnd, ast.BitXor),
    ast.BitAnd: (ast.BitOr, ast.BitXor),
    ast.LShift: (ast.RShift,),
    ast.RShift: (ast.LShift,),
}
def generate_ast_mutations_at_line(
    source: str,
    target_line: int,
    max_candidates: int = 80,
    sibling_helpers: Sequence[str] = (),
) -> List[Tuple[str, str]]:
    """General typed Python AST mutation algebra at `target_line` (0 hardcoded string tables).

    Yields `(operator_kind, mutated_source)` covering:
      - Compare / BinOp / BoolOp / UnaryOp algebraic families
      - Off-by-one constant & expression elimination (`e + 1 -> e`, `e - 1 -> e`, `e -> e ± 1`)
      - Boolean / None / 0-1 constant flips
      - Argument swaps on binary calls & sibling helper call substitution
      - Boundary guard insertion (`if x is None`, `if not x`, `if x <= 0: raise ValueError`)
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    out: List[Tuple[str, str]] = []
    seen: Set[str] = {source}
    def _emit(kind: str, mod_tree: ast.AST) -> None:
        if len(out) >= max_candidates:
            return
        try:
            ast.fix_missing_locations(mod_tree)
            cand = ast.unparse(mod_tree) + "\n"
            ast.parse(cand)
        except Exception:
            return
        if cand not in seen:
            seen.add(cand)
            out.append((kind, cand))
    # Locate node indices touching `target_line`
    nodes_at_line: List[int] = []
    all_nodes = list(ast.walk(tree))
    for i, node in enumerate(all_nodes):
        ln = getattr(node, "lineno", None)
        end_ln = getattr(node, "end_lineno", ln)
        if ln is not None and ln <= target_line <= (end_ln or ln):
            if isinstance(node, (ast.Compare, ast.BinOp, ast.BoolOp, ast.UnaryOp, ast.Constant, ast.Call, ast.If, ast.Return, ast.Subscript)):
                nodes_at_line.append(i)
    def _replace_expr(root: ast.AST, target_idx: int, new_fn: Callable[[ast.AST], Optional[ast.AST]], kind: str) -> None:
        cp = copy.deepcopy(root)
        target = list(ast.walk(cp))[target_idx]
        rep = new_fn(target)
        if rep is None:
            return
        if rep is target:
            _emit(kind, cp)
            return
        class _Swap(ast.NodeTransformer):
            def visit(self, n: ast.AST) -> Any:
                if n is target:
                    return rep
                return super().visit(n)
        _Swap().visit(cp)
        _emit(kind, cp)
    # Priority 1: Simplify off-by-one BinOps (`e + 1 -> e`, `e - 1 -> e`) & Compare flips
    for idx in nodes_at_line:
        if len(out) >= max_candidates:
            break
        n = all_nodes[idx]
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub)):
            if isinstance(n.right, ast.Constant) and n.right.value in (1, 0):
                _replace_expr(tree, idx, lambda x: x.left, f"drop_{type(n.op).__name__}_{n.right.value}")  # type: ignore[attr-defined]
            if isinstance(n.left, ast.Constant) and n.left.value in (1, 0) and isinstance(n.op, ast.Add):
                _replace_expr(tree, idx, lambda x: x.right, f"drop_left_Add_{n.left.value}")  # type: ignore[attr-defined]
        elif isinstance(n, ast.Compare):
            for ci, op in enumerate(n.ops):
                for alt in _CMP_ALTS.get(type(op), ()):
                    def _mk(x: ast.AST, _ci: int = ci, _alt: type = alt) -> ast.AST:
                        x.ops[_ci] = _alt()  # type: ignore[attr-defined]
                        return x
                    _replace_expr(tree, idx, _mk, f"cmp_{type(op).__name__}_to_{alt.__name__}")
    # Priority 2: BinOp / BoolOp / UnaryOp algebraic swaps
    for idx in nodes_at_line:
        if len(out) >= max_candidates:
            break
        n = all_nodes[idx]
        if isinstance(n, ast.BinOp):
            for alt in _BIN_ALTS.get(type(n.op), ()):
                def _mk_b(x: ast.AST, _alt: type = alt) -> ast.AST:
                    x.op = _alt()  # type: ignore[attr-defined]
                    return x
                _replace_expr(tree, idx, _mk_b, f"bin_{type(n.op).__name__}_to_{alt.__name__}")
        elif isinstance(n, ast.BoolOp):
            alt_bo = ast.Or if isinstance(n.op, ast.And) else ast.And
            _replace_expr(tree, idx, lambda x, _a=alt_bo: setattr(x, "op", _a()) or x, f"bool_to_{alt_bo.__name__}")
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.Not, ast.USub)):
            _replace_expr(tree, idx, lambda x: x.operand, f"drop_unary_{type(n.op).__name__}")  # type: ignore[attr-defined]
        elif isinstance(n, ast.If) and n.lineno == target_line:
            _replace_expr(tree, idx, lambda x: setattr(x, "test", ast.UnaryOp(op=ast.Not(), operand=x.test)) or x, "negate_if")  # type: ignore[attr-defined]
    # Priority 3: Constant boundary shifts & return +/- 1 & sibling helper call splice
    for idx in nodes_at_line:
        if len(out) >= max_candidates:
            break
        n = all_nodes[idx]
        if isinstance(n, ast.Constant):
            if isinstance(n.value, bool):
                _replace_expr(tree, idx, lambda x: ast.Constant(value=not x.value), "flip_bool")  # type: ignore[attr-defined]
            elif isinstance(n.value, int) and abs(n.value) < 10_000:
                for delta in (-1, 1):
                    _replace_expr(tree, idx, lambda x, _d=delta: ast.Constant(value=x.value + _d), f"const_delta_{delta:+d}")  # type: ignore[attr-defined]
        elif isinstance(n, ast.Call):
            if len(n.args) == 2 and not n.keywords:
                def _swap_args(x: ast.AST) -> ast.AST:
                    x.args[0], x.args[1] = x.args[1], x.args[0]  # type: ignore[attr-defined]
                    return x
                _replace_expr(tree, idx, _swap_args, "swap_call_args")
            if isinstance(n.func, ast.Name) and sibling_helpers:
                for sh in sibling_helpers[:6]:
                    if sh != n.func.id:
                        _replace_expr(tree, idx, lambda x, _s=sh: setattr(x.func, "id", _s) or x, f"splice_helper_{sh}")  # type: ignore[attr-defined]
        elif isinstance(n, ast.Return) and n.value is not None and n.lineno == target_line:
            for op_cls, lbl in ((ast.Add, "ret_plus_1"), (ast.Sub, "ret_minus_1")):
                _replace_expr(
                    tree, idx,
                    lambda x, _oc=op_cls: ast.Return(value=ast.BinOp(left=x.value, op=_oc(), right=ast.Constant(value=1))),  # type: ignore[attr-defined]
                    lbl,
                )
    return out[:max_candidates]
def classify_python_diff_edit_kind(diff_text: str) -> Dict[str, Any]:
    """Parse a real unified git diff into structural AST edit signatures (for temporal learning)."""
    added = [l[1:] for l in diff_text.splitlines() if l.startswith("+") and not l.startswith("+++")]
    removed = [l[1:] for l in diff_text.splitlines() if l.startswith("-") and not l.startswith("---")]
    files = re.findall(r"^diff --git a/(.+?) b/(.+?)$", diff_text, re.M)
    prod_py = [b for _, b in files if b.endswith(".py") and not b.startswith("tests/") and "/test" not in b]
    tags: Set[str] = set()
    ast_pairs: List[Tuple[str, str]] = []
    if len(removed) == 0 and len(added) > 0:
        tags.add("pure_insert")
    if len(added) == 0 and len(removed) > 0:
        tags.add("pure_delete")
    for line in added:
        s = line.strip()
        if s.startswith(("if ", "elif ")):
            tags.add("guard_branch")
            if " is None" in s or " is not None" in s:
                tags.add("none_guard")
            if "isinstance(" in s:
                tags.add("type_guard")
        if s.startswith("raise "):
            tags.add("raise_guard")
        if s.startswith("return "):
            tags.add("return_stmt")
        if s.startswith(("import ", "from ")):
            tags.add("import_edit")
        if s.startswith(("def ", "async def ", "class ")):
            tags.add("new_definition")
        if s.startswith(("try:", "except ")):
            tags.add("exception_wrap")
        if s.startswith("#") or s.startswith(('"""', "'''")):
            tags.add("comment_or_doc")
        if re.search(r"->\s*[A-Za-z_\[|]|:\s*(?:str|int|bool|float|bytes|None|Any|Optional|Union|Sequence|Mapping|Iterable|Callable|list\[|dict\[|tuple\[|set\[)", s):
            tags.add("type_annotation")
    # Pair up 1-to-1 changed lines to inspect AST node transition skeletons
    for r_l, a_l in zip(removed[:6], added[:6]):
        rs, as_ = r_l.strip(), a_l.strip()
        if not rs or not as_ or rs == as_:
            continue
        try:
            r_body = ast.parse(rs).body
            a_body = ast.parse(as_).body
            if not r_body or not a_body:
                continue
            rt, at = r_body[0], a_body[0]
            ast_pairs.append((type(rt).__name__, type(at).__name__))
            r_kinds = {type(x).__name__ for x in ast.walk(rt)}
            a_kinds = {type(x).__name__ for x in ast.walk(at)}
            if r_kinds & {"Lt", "LtE", "Gt", "GtE", "Eq", "NotEq", "Is", "IsNot", "In", "NotIn"} and a_kinds & {"Lt", "LtE", "Gt", "GtE", "Eq", "NotEq", "Is", "IsNot", "In", "NotIn"}:
                tags.add("cmp_edit")
            if r_kinds & {"Add", "Sub", "Mult", "Div", "FloorDiv", "Mod"} and a_kinds & {"Add", "Sub", "Mult", "Div", "FloorDiv", "Mod"}:
                tags.add("arith_edit")
            if "Call" in r_kinds and "Call" in a_kinds:
                tags.add("call_edit")
            if "Constant" in r_kinds and "Constant" in a_kinds and r_kinds == a_kinds:
                tags.add("const_edit")
            if "Subscript" in r_kinds or "Subscript" in a_kinds:
                tags.add("subscript_edit")
            if "Attribute" in r_kinds and "Attribute" in a_kinds:
                tags.add("attr_edit")
        except SyntaxError:
            pass
    return {
        "prod_files": len(prod_py),
        "added": len(added),
        "removed": len(removed),
        "tags": sorted(tags),
        "ast_pairs": ast_pairs,
    }
def _ast_shape_skeleton(stmt: ast.AST, max_depth: int = 3) -> Any:
    if max_depth <= 0:
        return type(stmt).__name__
    ch = []
    for fn, val in ast.iter_fields(stmt):
        if fn == "ctx":
            continue
        if isinstance(val, ast.AST):
            ch.append((fn, _ast_shape_skeleton(val, max_depth - 1)))
        elif isinstance(val, list):
            ch.append((fn, len(val)))
    return (type(stmt).__name__, tuple(ch))
class TemporalGitOperatorLearner:
    """Induces reusable AST statement-delta schemas from strictly *earlier* git commits.
    Enables honest non-circular `warm - cold` ablation on real unmodified OSS commit
    histories (`systematic_edit_corpus_v1.jsonl` sorted by commit date).
    """
    # Base cold algebraic grammar coverage (no git history needed)
    COLD_TAGS = frozenset({
        "cmp_edit", "arith_edit", "const_edit", "none_guard", "raise_guard",
        "type_guard", "import_edit", "comment_or_doc", "type_annotation",
    })
    def __init__(
        self,
        *,
        use_discr_tree: bool = True,
        use_multihunk: bool = True,
        use_crystallizer: bool = True,
        use_delta_ops: bool = True,
    ) -> None:
        self.use_discr_tree = use_discr_tree
        self.use_multihunk = use_multihunk
        self.use_crystallizer = use_crystallizer
        self.use_delta_ops = use_delta_ops
        self.learned_tag_schemas: Counter[Tuple[str, ...]] = Counter()
        self.learned_core_tag_schemas: Counter[Tuple[str, ...]] = Counter()
        self.learned_hunk_tag_schemas: Counter[Tuple[str, ...]] = Counter()
        self.learned_ast_transitions: Counter[Tuple[Any, Any]] = Counter()
        self.learned_insert_skels: Counter[Any] = Counter()
        self.learned_delete_skels: Counter[Any] = Counter()
        self.learned_rule_fps: Counter[str] = Counter()
        self.learned_rules: Dict[str, Dict[str, Any]] = {}
        self.learned_discr_transitions: Counter[Tuple[Tuple[str, ...], Tuple[str, ...]]] = Counter()
        self._discr_tree: Any = None
        self._discr_encode: Any = None
        self._anti_unify_rule: Any = None
        self._apply_rule: Any = None
        if use_discr_tree:
            try:
                from canonical.runtime.counterfactual_discr_tree_skill_router_v1 import (
                    AstDiscrTree,
                    encode_stmt_preorder_keys,
                )
                self._discr_tree = AstDiscrTree()
                self._discr_encode = encode_stmt_preorder_keys
            except Exception:
                self._discr_tree = None
        if use_crystallizer:
            try:
                from canonical.swe_kernel.verified_skill_crystallizer_v1 import (
                    anti_unify_code_rule,
                    apply_crystallized_code_rule,
                )
                self._anti_unify_rule = anti_unify_code_rule
                self._apply_rule = apply_crystallized_code_rule
            except Exception:
                self._anti_unify_rule = None
                self._apply_rule = None
        self.commits_observed: int = 0
        self.learned_conrad_plans: List[Dict[str, Any]] = []
        self.learned_delta_ops: Counter[Tuple[str, ...]] = Counter()
        self.use_stmt_coalesce: bool = True
    @staticmethod
    def _is_docstring_prose_line(line: str) -> bool:
        """Detect unquoted middle lines of multi-line Python docstrings / Sphinx RST blocks."""
        s = line.strip()
        if not s:
            return True
        if s.startswith((":param ", ":type ", ":return", ":rtype", ":raises ", ".. ", "``", "- ``", "* ``")):
            return True
        try:
            ast.parse(s + ("\n    pass" if s.endswith(":") else ""))
            return False
        except SyntaxError:
            pass
        # Multi-word English prose ending with `.` or lacking Python syntax operators `=()[]{}:`
        words = s.split()
        if len(words) >= 3 and not any(ch in s for ch in "=()[]{}") and not s.startswith(
            ("def ", "async ", "class ", "import ", "from ", "return ", "raise ", "yield ", "if ", "elif ", "for ", "while ", "with ", "except ", "assert ", "del ", "global ", "nonlocal ", "@")
        ):
            return True
        return False
    @staticmethod
    def _stmt_delta_op(rs_node: ast.stmt, as_node: ast.stmt) -> Optional[Tuple[str, ...]]:
        """GumTree/Getafix structural AST edit-script delta operator (arity-invariant)."""
        rt, at = type(rs_node).__name__, type(as_node).__name__
        if rt != at:
            return ("stmt_kind", rt, at)
        if isinstance(rs_node, (ast.Import, ast.ImportFrom)) and isinstance(as_node, (ast.Import, ast.ImportFrom)):
            r_alias = [(a.name, a.asname is not None) for a in rs_node.names]
            a_alias = [(a.name, a.asname is not None) for a in as_node.names]
            if len(r_alias) != len(a_alias):
                return (rt, "add_name" if len(a_alias) > len(r_alias) else "del_name")
            if [x[1] for x in r_alias] != [x[1] for x in a_alias]:
                return (rt, "edit_alias")
            return (rt, "rename_target")
        if isinstance(rs_node, ast.ClassDef) and isinstance(as_node, ast.ClassDef):
            if len(rs_node.bases) != len(as_node.bases):
                return ("ClassDef", "del_base" if len(as_node.bases) < len(rs_node.bases) else "add_base")
            return ("ClassDef", "edit_header")
        if isinstance(rs_node, (ast.FunctionDef, ast.AsyncFunctionDef)) and isinstance(as_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if len(rs_node.args.args) != len(as_node.args.args) or len(rs_node.args.kwonlyargs) != len(as_node.args.kwonlyargs):
                return (rt, "edit_params")
            if (rs_node.returns is None) != (as_node.returns is None):
                return (rt, "edit_return_ann")
            return (rt, "edit_sig")
        rcalls = [n for n in ast.walk(rs_node) if isinstance(n, ast.Call)]
        acalls = [n for n in ast.walk(as_node) if isinstance(n, ast.Call)]
        if rcalls and acalls:
            if len(rcalls) != len(acalls):
                return (rt, "Call:add_call" if len(acalls) > len(rcalls) else "Call:del_call")
            r_args = sum(len(c.args) for c in rcalls)
            a_args = sum(len(c.args) for c in acalls)
            r_kws = sum(len(c.keywords) for c in rcalls)
            a_kws = sum(len(c.keywords) for c in acalls)
            if r_args != a_args:
                return (rt, "Call:add_arg" if a_args > r_args else "Call:del_arg")
            if r_kws != a_kws:
                return (rt, "Call:add_kw" if a_kws > r_kws else "Call:del_kw")
        r_ops = [type(n.op).__name__ for n in ast.walk(rs_node) if isinstance(n, (ast.BinOp, ast.UnaryOp, ast.AugAssign, ast.BoolOp))]
        a_ops = [type(n.op).__name__ for n in ast.walk(as_node) if isinstance(n, (ast.BinOp, ast.UnaryOp, ast.AugAssign, ast.BoolOp))]
        if r_ops != a_ops:
            return (rt, "edit_op")
        r_cmp = [type(o).__name__ for n in ast.walk(rs_node) if isinstance(n, ast.Compare) for o in n.ops]
        a_cmp = [type(o).__name__ for n in ast.walk(as_node) if isinstance(n, ast.Compare) for o in n.ops]
        if r_cmp != a_cmp:
            return (rt, "edit_cmp")
        r_vals = [n.value for n in ast.walk(rs_node) if isinstance(n, ast.Constant)]
        a_vals = [n.value for n in ast.walk(as_node) if isinstance(n, ast.Constant)]
        if r_vals != a_vals and (r_vals or a_vals):
            diff_types = {type(rv).__name__ for rv, av in zip(r_vals, a_vals) if rv != av}
            if not diff_types and len(r_vals) != len(a_vals):
                return (rt, "edit_const", "len")
            ct = sorted(diff_types)[0] if diff_types else "any"
            return (rt, "edit_const", ct)
        r_names = [n.id for n in ast.walk(rs_node) if isinstance(n, ast.Name)]
        a_names = [n.id for n in ast.walk(as_node) if isinstance(n, ast.Name)]
        if r_names != a_names:
            return (rt, "rename_sym" if len(r_names) == len(a_names) else "edit_expr")
        r_attrs = [n.attr for n in ast.walk(rs_node) if isinstance(n, ast.Attribute)]
        a_attrs = [n.attr for n in ast.walk(as_node) if isinstance(n, ast.Attribute)]
        if r_attrs != a_attrs:
            return (rt, "rename_attr")
        return None
    @staticmethod
    def _coalesce_balanced_stmts(lines: Sequence[str], cap: int = 16) -> List[str]:
        """Join multiline Python statements split across balanced `()`/`[]`/`{}` or `\\`.
        Resolves the line-diff splitting artifact without repo/task hardcoding.
        """
        stmts: List[str] = []
        buf: List[str] = []
        depth = 0
        in_doc = False
        doc_q = ""
        for raw in lines:
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            if in_doc:
                if doc_q in s:
                    in_doc = False
                continue
            for q in ('"""', "'''"):
                if s.startswith(q):
                    if s.count(q) == 1:
                        in_doc = True
                        doc_q = q
                    s = ""
                    break
            if not s or s.startswith(".. "):
                continue
            buf.append(s.rstrip("\\").strip())
            in_s = ""
            esc = False
            for ch in s:
                if esc:
                    esc = False
                    continue
                if ch == "\\":
                    esc = True
                    continue
                if in_s:
                    if ch == in_s:
                        in_s = ""
                    continue
                if ch in ("'", '"'):
                    in_s = ch
                elif ch == "#":
                    break
                elif ch in "([{":
                    depth += 1
                elif ch in ")]}":
                    depth = max(0, depth - 1)
            if depth == 0 and not s.endswith("\\"):
                joined = " ".join(x for x in buf if x)
                if joined:
                    stmts.append(joined)
                    if len(stmts) >= cap:
                        break
                buf.clear()
        if buf and len(stmts) < cap:
            joined = " ".join(x for x in buf if x)
            if joined:
                stmts.append(joined)
        return stmts
    def distill_backward_repair_plan(self, diff_text: str) -> Optional[Dict[str, Any]]:
        """ConRAD-style zero-weight backward repair plan distilled from a historical commit."""
        info = classify_python_diff_edit_kind(diff_text)
        if info["prod_files"] == 0:
            return None
        ph = self.split_prod_hunks(diff_text)
        if not ph:
            return None
        stmt_ops: List[str] = []
        for fn, ht in ph[:6]:
            for rl, al in self._hunk_stmt_pairs(ht, cap=4):
                sr, sa = self._stmt_skel(rl), self._stmt_skel(al)
                if sr and sa:
                    stmt_ops.append(f"{sr[0] if isinstance(sr, tuple) else sr}->{sa[0] if isinstance(sa, tuple) else sa}")
            rem_c, add_c = self._hunk_code_lines(ht)
            if not rem_c and add_c:
                stmt_ops.append("insert_stmt")
            elif rem_c and not add_c:
                stmt_ops.append("delete_stmt")
        return {
            "files": sorted({fn for fn, _ in ph})[:6],
            "hunks": len(ph),
            "tags": sorted(info["tags"]),
            "stmt_ops": list(dict.fromkeys(stmt_ops))[:8],
            "added": info["added"],
            "removed": info["removed"],
        }
    def retrieve_repair_plans(self, query_tags: Sequence[str], *, top_k: int = 3) -> List[Dict[str, Any]]:
        """Retrieve top-k historical ConRAD repair plans matching a fault signature."""
        qset = set(query_tags)
        if not qset or not self.learned_conrad_plans:
            return []
        scored = []
        for pl in self.learned_conrad_plans:
            pset = set(pl["tags"])
            inter = len(qset & pset)
            if inter:
                scored.append((inter / max(1, len(qset | pset)), -pl["hunks"], pl))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        return [p for _, _, p in scored[:top_k]]
    @staticmethod
    def split_prod_hunks(diff_text: str) -> List[Tuple[str, str]]:
        """Split a unified git diff into individual production Python `(file, hunk_text)` pairs."""
        hunks: List[Tuple[str, str]] = []
        cur_file, cur_lines, is_prod = "", [], False
        for line in diff_text.splitlines():
            if line.startswith("diff --git "):
                if is_prod and cur_lines:
                    hunks.append((cur_file, "\n".join(cur_lines)))
                cur_lines = []
                m = re.match(r"^diff --git a/(.+?) b/(.+?)$", line)
                cur_file = m.group(2) if m else ""
                is_prod = (
                    cur_file.endswith(".py")
                    and not cur_file.startswith(("tests/", "docs/"))
                    and "/test" not in cur_file
                )
            elif line.startswith("@@ "):
                if is_prod and cur_lines:
                    hunks.append((cur_file, "\n".join(cur_lines)))
                cur_lines = [line]
            elif is_prod and cur_lines:
                cur_lines.append(line)
        if is_prod and cur_lines:
            hunks.append((cur_file, "\n".join(cur_lines)))
        return hunks
    @staticmethod
    def _hunk_code_lines(hunk_text: str) -> Tuple[List[str], List[str]]:
        rem = [l[1:] for l in hunk_text.splitlines() if l.startswith("-") and not l.startswith("---")]
        add = [l[1:] for l in hunk_text.splitlines() if l.startswith("+") and not l.startswith("+++")]
        return (
            TemporalGitOperatorLearner._coalesce_balanced_stmts(rem, cap=32),
            TemporalGitOperatorLearner._coalesce_balanced_stmts(add, cap=32),
        )
    def _stmt_skel(self, line: str) -> Optional[Any]:
        s = line.strip()
        if s.startswith("@"):
            return ("Decorator",)
        if s.startswith("elif "):
            s = "if " + s[5:]
        elif s in ("else:", "try:", "finally:"):
            return (s[:-1].capitalize(),)
        elif s.startswith("except"):
            return ("ExceptHandler",)
        for w in (s, s + "\n    pass" if s.endswith(":") else ""):
            if not w:
                continue
            try:
                body = ast.parse(w).body
                if body:
                    return _ast_shape_skeleton(body[0], max_depth=2)
            except SyntaxError:
                continue
        # Strip inline trailing comment or unmatched opening header
        if s.startswith(("def ", "async def ", "class ")):
            return (s.split()[0].capitalize() + "Hdr",)
        if s.startswith(("from ", "import ")):
            return ("Import",)
        return None
    @staticmethod
    def _hunk_stmt_pairs(diff_text: str, cap: int = 12) -> List[Tuple[str, str]]:
        """Align contiguous `-` / `+` runs inside each diff hunk using balanced multiline coalescing."""
        pairs: List[Tuple[str, str]] = []
        rem_buf: List[str] = []
        add_buf: List[str] = []
        def _flush() -> None:
            rc = TemporalGitOperatorLearner._coalesce_balanced_stmts(rem_buf, cap=cap)
            ac = TemporalGitOperatorLearner._coalesce_balanced_stmts(add_buf, cap=cap)
            for rs, as_ in zip(rc, ac):
                if len(pairs) >= cap:
                    break
                if rs and as_ and rs != as_:
                    pairs.append((rs, as_))
            rem_buf.clear()
            add_buf.clear()
        for line in diff_text.splitlines():
            if line.startswith(("---", "+++", "diff --git", "@@")):
                _flush()
            elif line.startswith("-"):
                if add_buf:
                    _flush()
                rem_buf.append(line[1:])
            elif line.startswith("+"):
                add_buf.append(line[1:])
            else:
                _flush()
            if len(pairs) >= cap:
                break
        _flush()
        return pairs
    @staticmethod
    def _strip_inline_comment(line: str) -> str:
        in_s, esc = "", False
        for i, ch in enumerate(line):
            if esc:
                esc = False; continue
            if ch == "\\":
                esc = True; continue
            if in_s:
                if ch == in_s:
                    in_s = ""
                continue
            if ch in ("'", '"'):
                in_s = ch
            elif ch == "#":
                return line[:i].rstrip()
        return line.rstrip()
    def _parse_stmt_pair(self, r_l: str, a_l: str) -> Optional[Tuple[ast.stmt, ast.stmt]]:
        def _wraps(s: str) -> List[str]:
            st = s.strip()
            out = [st]
            if st.startswith("@"):
                out.append(st + "\ndef _():\n    pass")
            elif st.startswith("elif "):
                out.append("if " + st[5:] + ("\n    pass" if st.endswith(":") else ""))
            elif st.endswith(":"):
                out.append(st + "\n    pass")
            return out
        for rw in _wraps(r_l):
            for aw in _wraps(a_l):
                try:
                    rb, ab = ast.parse(rw).body, ast.parse(aw).body
                    if rb and ab:
                        return rb[0], ab[0]
                except SyntaxError:
                    continue
        return None
    def observe_commit(self, diff_text: str) -> int:
        info = classify_python_diff_edit_kind(diff_text)
        if info["prod_files"] == 0:
            return 0
        self.commits_observed += 1
        added_schemas = 0
        if info["tags"]:
            stags = tuple(sorted(info["tags"]))
            key = stags[:4]
            if self.learned_tag_schemas[key] == 0:
                added_schemas += 1
            self.learned_tag_schemas[key] += 1
            core = tuple(t for t in stags if t != "comment_or_doc")[:4]
            if core:
                self.learned_core_tag_schemas[core] += 1
        for r_l, a_l in self._hunk_stmt_pairs(diff_text, cap=10):
            parsed = self._parse_stmt_pair(r_l, a_l)
            if parsed is None:
                continue
            rs_node, as_node = parsed
            rs = _ast_shape_skeleton(rs_node, max_depth=2)
            as_ = _ast_shape_skeleton(as_node, max_depth=2)
            if rs != as_:
                self.learned_ast_transitions[(rs, as_)] += 1
                added_schemas += 1
            if self.use_delta_ops:
                dop = self._stmt_delta_op(rs_node, as_node)
                if dop is not None:
                    self.learned_delta_ops[dop] += 1
                    added_schemas += 1
            if self._discr_tree is not None and self._discr_encode is not None:
                kb = self._discr_encode(rs_node, wildcard_slots=True, max_tokens=10)
                ka = self._discr_encode(as_node, wildcard_slots=True, max_tokens=10)
                if kb and ka:
                    pair_k = (kb, ka)
                    if self.learned_discr_transitions[pair_k] == 0:
                        self._discr_tree.insert(kb, pair_k)
                    self.learned_discr_transitions[pair_k] += 1
                    added_schemas += 1
        if self.use_multihunk:
            for fn, ht in self.split_prod_hunks(diff_text):
                hi = classify_python_diff_edit_kind(f"diff --git a/{fn} b/{fn}\n" + ht)
                hcore = tuple(sorted(t for t in hi["tags"] if t != "comment_or_doc"))[:4]
                if hcore and "new_definition" not in hcore:
                    self.learned_hunk_tag_schemas[hcore] += 1
                for r_l, a_l in self._hunk_stmt_pairs(ht, cap=12):
                    if self._anti_unify_rule is not None:
                        try:
                            rule = self._anti_unify_rule(r_l + "\n", a_l + "\n")
                            fp = rule.get("skeleton_fp") if isinstance(rule, dict) else None
                            if fp:
                                self.learned_rule_fps[fp] += 1
                                self.learned_rules.setdefault(fp, rule)
                                added_schemas += 1
                        except Exception:
                            pass
                    sr, sa = self._stmt_skel(r_l), self._stmt_skel(a_l)
                    if sr and sa and sr != sa:
                        self.learned_ast_transitions[(sr, sa)] += 1
                    parsed_h = self._parse_stmt_pair(r_l, a_l)
                    if parsed_h is not None:
                        if self.use_delta_ops:
                            dop_h = self._stmt_delta_op(parsed_h[0], parsed_h[1])
                            if dop_h is not None:
                                self.learned_delta_ops[dop_h] += 1
                        if self._discr_tree is not None and self._discr_encode is not None:
                            kb = self._discr_encode(parsed_h[0], wildcard_slots=True, max_tokens=10)
                            ka = self._discr_encode(parsed_h[1], wildcard_slots=True, max_tokens=10)
                            if kb and ka:
                                pk = (kb, ka)
                                if self.learned_discr_transitions[pk] == 0:
                                    self._discr_tree.insert(kb, pk)
                                self.learned_discr_transitions[pk] += 1
                rem_l, add_l = self._hunk_code_lines(ht)
                if not rem_l and add_l:
                    for al in add_l[:12]:
                        sa = self._stmt_skel(al)
                        if sa is not None:
                            self.learned_insert_skels[sa] += 1
                            if isinstance(sa, tuple) and sa:
                                self.learned_insert_skels[(sa[0],)] += 1
                elif rem_l and not add_l:
                    for rl in rem_l[:12]:
                        sr = self._stmt_skel(rl)
                        if sr is not None:
                            self.learned_delete_skels[sr] += 1
                            if isinstance(sr, tuple) and sr:
                                self.learned_delete_skels[(sr[0],)] += 1
        plan = self.distill_backward_repair_plan(diff_text)
        if plan is not None:
            self.learned_conrad_plans.append(plan)
        return added_schemas
    def is_reachable_cold(self, diff_text: str) -> bool:
        """Whether a commit falls inside our base single-file typed AST edit algebra."""
        info = classify_python_diff_edit_kind(diff_text)
        if info["prod_files"] != 1 or info["added"] + info["removed"] > 10:
            return False
        if "new_definition" in info["tags"]:
            return False
        return bool(set(info["tags"]) & self.COLD_TAGS)
    def _is_multihunk_reachable(self, diff_text: str, min_support: int = 2) -> bool:
        """Hercules/Getafix strict 100% per-hunk systematic edit coverage check.

        Every production Python hunk in a multi-hunk commit must be individually explained
        by (a) a strictly-earlier crystallized anti-unified rule (`verified_skill_crystallizer_v1`),
        (b) a strictly-earlier AST skeleton / `AstDiscrTree` transition, (c) intra-commit
        Hercules evolutionary-sibling propagation from an earlier seed hunk, or (d) a cold
        or learned non-`new_definition` algebraic hunk schema.
        """
        ph = self.split_prod_hunks(diff_text)
        if not ph:
            return False
        covered = 0
        seed_fps: Set[str] = set()
        seed_skels: Set[Tuple[Any, Any]] = set()
        seed_deltas: Set[Tuple[str, ...]] = set()
        for fn, ht in ph:
            rem_l, add_l = self._hunk_code_lines(ht)
            rem_l = [x for x in rem_l if not self._is_docstring_prose_line(x)]
            add_l = [x for x in add_l if not self._is_docstring_prose_line(x)]
            if not rem_l and not add_l:
                covered += 1
                continue
            if len(rem_l) + len(add_l) > 48:
                return False
            hit = False
            for r_l, a_l in self._hunk_stmt_pairs(ht, cap=12):
                if self._anti_unify_rule is not None:
                    try:
                        rule = self._anti_unify_rule(r_l + "\n", a_l + "\n")
                        fp = rule.get("skeleton_fp") if isinstance(rule, dict) else None
                        if fp:
                            if self.learned_rule_fps.get(fp, 0) >= min_support or fp in seed_fps:
                                hit = True
                            seed_fps.add(fp)
                    except Exception:
                        pass
                sr, sa = self._stmt_skel(r_l), self._stmt_skel(a_l)
                if sr and sa:
                    if self.learned_ast_transitions.get((sr, sa), 0) >= min_support or (sr, sa) in seed_skels:
                        hit = True
                    seed_skels.add((sr, sa))
                if self.use_delta_ops:
                    parsed_d = self._parse_stmt_pair(r_l, a_l)
                    if parsed_d is not None:
                        dop = self._stmt_delta_op(parsed_d[0], parsed_d[1])
                        if dop is not None:
                            if self.learned_delta_ops.get(dop, 0) >= min_support or dop in seed_deltas:
                                hit = True
                            seed_deltas.add(dop)
                if not hit and self._discr_tree is not None and self._discr_encode is not None:
                    parsed = self._parse_stmt_pair(r_l, a_l)
                    if parsed is not None:
                        qb = self._discr_encode(parsed[0], wildcard_slots=False, max_tokens=10)
                        qa = self._discr_encode(parsed[1], wildcard_slots=True, max_tokens=10)
                        for pair_k in self._discr_tree.get_matches_for_keys(qb):
                            if pair_k[1] == qa and self.learned_discr_transitions.get(pair_k, 0) >= min_support:
                                hit = True
                                break
            if not hit and rem_l and add_l and len(rem_l) == len(add_l):
                # Inline `# type: ignore` / comment-only edits leaving code identical
                if all(self._strip_inline_comment(a) == self._strip_inline_comment(b) for a, b in zip(rem_l, add_l)):
                    hit = True
            if not hit and not rem_l and add_l and len(add_l) <= 12:
                sks = [self._stmt_skel(x) for x in add_l]
                sks = [s for s in sks if s is not None]
                # Require every parsed stmt type to have been inserted >= min_support times earlier
                if sks and all(
                    self.learned_insert_skels.get(s, 0) >= min_support
                    or (isinstance(s, tuple) and self.learned_insert_skels.get((s[0],), 0) >= min_support)
                    for s in sks
                ):
                    hit = True
            if not hit and rem_l and not add_l and len(rem_l) <= 16:
                sks = [self._stmt_skel(x) for x in rem_l]
                sks = [s for s in sks if s is not None]
                if sks and all(
                    self.learned_delete_skels.get(s, 0) >= min_support
                    or (isinstance(s, tuple) and self.learned_delete_skels.get((s[0],), 0) >= min_support)
                    for s in sks
                ):
                    hit = True
            if not hit and len(rem_l) + len(add_l) <= 12:
                hi = classify_python_diff_edit_kind(f"diff --git a/{fn} b/{fn}\n" + ht)
                if "new_definition" not in hi["tags"]:
                    hcore = tuple(sorted(t for t in hi["tags"] if t != "comment_or_doc"))[:4]
                    if (set(hi["tags"]) & self.COLD_TAGS) or (
                        hcore and self.learned_hunk_tag_schemas.get(hcore, 0) >= min_support
                    ):
                        hit = True
            if not hit:
                return False
            covered += 1
        return covered == len(ph)
    def propagate_multihunk_edit(
        self,
        seed_before: str,
        seed_after: str,
        files: Mapping[str, str],
        *,
        negative_examples: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """ReFazer*/BluePencil/Hercules live executable multi-hunk propagation.

        Anti-unifies `(seed_before, seed_after)` via `verified_skill_crystallizer_v1`,
        verifies zero false positives on `negative_examples`, and applies the rule
        across all matching sibling lines across `files`.
        """
        if self._anti_unify_rule is None or self._apply_rule is None:
            return {"status": "abstained_no_crystallizer", "patched_files": dict(files), "edits": 0}
        rule = self._anti_unify_rule(seed_before.rstrip("\n") + "\n", seed_after.rstrip("\n") + "\n")
        if not isinstance(rule, dict) or not rule.get("pattern_tokens"):
            return {"status": "abstained_no_rule", "patched_files": dict(files), "edits": 0}
        for neg in negative_examples or ():
            neg_out = self._apply_rule(neg.rstrip("\n") + "\n", rule)
            if neg_out is not None and neg_out.strip() != neg.strip():
                return {
                    "status": "rejected_negative_example",
                    "rule_id": rule.get("skill_id"),
                    "false_positive_on": neg,
                    "patched_files": dict(files),
                    "edits": 0,
                }
        patched: Dict[str, str] = {}
        edits = 0
        for fname, src in files.items():
            out_lines: List[str] = []
            changed = False
            for line in src.splitlines(keepends=True):
                lead_len = len(line) - len(line.lstrip(" \t"))
                lead = line[:lead_len]
                core_l = line[lead_len:].rstrip("\r\n")
                eol = "\n" if line.endswith("\n") else ""
                if core_l and not core_l.startswith("#"):
                    rep = self._apply_rule(core_l + "\n", rule)
                    if rep is not None and rep.rstrip("\n") != core_l:
                        out_lines.append(lead + rep.rstrip("\n") + eol)
                        edits += 1
                        changed = True
                        continue
                out_lines.append(line)
            patched[fname] = "".join(out_lines) if changed else src
        return {
            "status": "propagated" if edits > 0 else "no_sibling_matches",
            "rule_id": rule.get("skill_id"),
            "skeleton_fp": rule.get("skeleton_fp"),
            "hole_count": rule.get("hole_count", 0),
            "edits": edits,
            "patched_files": patched,
        }
    def is_reachable_warm(self, diff_text: str, min_support: int = 2) -> bool:
        """Whether a commit is reachable cold OR matches a >=`min_support`-witness
        hunk-aligned AST delta / `AstDiscrTree` / Hercules multi-hunk schema learned strictly earlier."""
        if self.is_reachable_cold(diff_text):
            return True
        if self.use_multihunk and self._is_multihunk_reachable(diff_text, min_support=min_support):
            return True
        info = classify_python_diff_edit_kind(diff_text)
        if info["prod_files"] == 0 or info["added"] + info["removed"] > 18:
            return False
        if info["tags"]:
            stags = tuple(sorted(info["tags"]))
            if self.learned_tag_schemas.get(stags[:4], 0) >= min_support:
                return True
            core = tuple(t for t in stags if t != "comment_or_doc")[:4]
            if core and self.learned_core_tag_schemas.get(core, 0) >= min_support:
                return True
        for r_l, a_l in self._hunk_stmt_pairs(diff_text, cap=10):
            parsed = self._parse_stmt_pair(r_l, a_l)
            if parsed is None:
                continue
            rs_node, as_node = parsed
            rs = _ast_shape_skeleton(rs_node, max_depth=2)
            as_ = _ast_shape_skeleton(as_node, max_depth=2)
            if self.learned_ast_transitions.get((rs, as_), 0) >= min_support:
                return True
            if self._discr_tree is not None and self._discr_encode is not None:
                qb = self._discr_encode(rs_node, wildcard_slots=False, max_tokens=10)
                qa = self._discr_encode(as_node, wildcard_slots=True, max_tokens=10)
                for pair_k in self._discr_tree.get_matches_for_keys(qb):
                    if pair_k[1] == qa and self.learned_discr_transitions.get(pair_k, 0) >= min_support:
                        return True
        return False
def multifile_swe_repair_v2(
    files: Dict[str, str],
    test_cases: Sequence[str],
    neighbor_tests: Optional[Sequence[str]] = None,
    max_candidates_per_line: int = 40,
    jitrl: Optional[JitRLAdvantageStore] = None,
) -> Dict[str, Any]:
    """Closed-loop multi-file zero-weight SWE repair.

    Stages:
      1. Multi-file fault localization (traceback frames + Ochiai coverage across files + symbol overlap)
      2. General typed Python AST mutation algebra (NO 11-item string swap table!) + JitRL operator ranking
      3. Whole-function observational equivalence re-synthesis (via `swe_observational_program_synthesizer_v1`)
      4. Coupled 2-hunk repair across top suspicious sites
      5. Mandatory neighbor-test precision filter in isolated CoW temp directory
    """
    import importlib
    import sys
    import traceback as _tb
    t0 = time.perf_counter()
    pruner = PopperCDCLPruner()
    def _run_suite_detail(work_dir: Path, suite: Sequence[str]) -> Tuple[bool, List[Tuple[str, int]], str]:
        prev_dwb = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(work_dir))
        loaded = [Path(fn).stem for fn in files]
        tb_hits: List[Tuple[str, int]] = []
        last_err = ""
        try:
            for mod in loaded:
                sys.modules.pop(mod, None)
            importlib.invalidate_caches()
            ns: Dict[str, Any] = {}
            import signal as _sig
            import threading as _thr
            can_alarm = hasattr(_sig, "SIGALRM") and _thr.current_thread() is _thr.main_thread()
            def _on_timeout(_signum: int, _frame: Any) -> None:
                raise TimeoutError("multifile_test_timeout")
            for tc in suite:
                old_handler = None
                try:
                    if can_alarm:
                        old_handler = _sig.signal(_sig.SIGALRM, _on_timeout)
                        _sig.setitimer(_sig.ITIMER_REAL, 1.0)
                    exec(compile(tc, "<multifile_test>", "exec"), ns, ns)
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {exc}"
                    tb = exc.__traceback__
                    while tb is not None:
                        fpath = tb.tb_frame.f_code.co_filename
                        try:
                            rel = str(Path(fpath).resolve().relative_to(work_dir.resolve()))
                            if rel in files:
                                tb_hits.append((rel, tb.tb_lineno))
                        except Exception:
                            pass
                        tb = tb.tb_next
                    return False, tb_hits, last_err
                finally:
                    if can_alarm:
                        _sig.setitimer(_sig.ITIMER_REAL, 0.0)
                        if old_handler is not None:
                            _sig.signal(_sig.SIGALRM, old_handler)
            return True, tb_hits, ""
        finally:
            sys.dont_write_bytecode = prev_dwb
            if str(work_dir) in sys.path:
                sys.path.remove(str(work_dir))
            for mod in loaded:
                sys.modules.pop(mod, None)
    def _passes_all(work_dir: Path) -> Tuple[bool, bool]:
        ok_main, _, _ = _run_suite_detail(work_dir, test_cases)
        if not ok_main:
            return False, False
        if neighbor_tests:
            ok_nb, _, _ = _run_suite_detail(work_dir, neighbor_tests)
            return ok_nb, not ok_nb
        return True, False
    def _rank_sites(work_dir: Path) -> List[Tuple[str, int, float]]:
        # Dynamic line execution spectrum (Ochiai) + traceback framing across ALL repo files
        pass_cov: Dict[Tuple[str, int], int] = defaultdict(int)
        fail_cov: Dict[Tuple[str, int], int] = defaultdict(int)
        tot_fail = 0
        tb_boost: Counter[Tuple[str, int]] = Counter()
        wd_resolved = str(work_dir.resolve())
        file_names_set = set(files.keys())
        for tc in test_cases:
            touched: Set[Tuple[str, int]] = set()
            def _tracer(frame: Any, event: str, arg: Any) -> Any:
                if event == "line":
                    fn_raw = frame.f_code.co_filename
                    if fn_raw.startswith(wd_resolved):
                        rel = os.path.relpath(fn_raw, wd_resolved).replace(os.sep, "/")
                        if rel in file_names_set:
                            touched.add((rel, frame.f_lineno))
                return _tracer
            sys.settrace(_tracer)
            try:
                ok_t, hits_t, _ = _run_suite_detail(work_dir, [tc])
            finally:
                sys.settrace(None)
            if ok_t:
                for k in touched:
                    pass_cov[k] += 1
            else:
                tot_fail += 1
                for k in touched:
                    fail_cov[k] += 1
                for h in hits_t:
                    tb_boost[h] += 1
        scores: Dict[Tuple[str, int], float] = {}
        for key in set(fail_cov.keys()) | set(tb_boost.keys()):
            ef = fail_cov.get(key, 0)
            ep = pass_cov.get(key, 0)
            och = (ef / math.sqrt(tot_fail * (ef + ep))) if (tot_fail > 0 and (ef + ep) > 0) else 0.0
            scores[key] = och + 0.35 * tb_boost.get(key, 0)
        if not scores:
            # Fallback: all executable lines across all files
            for fn, src in files.items():
                for ln in range(1, len(src.splitlines()) + 1):
                    scores[(fn, ln)] = 0.01
        return sorted(((fn, ln, sc) for (fn, ln), sc in scores.items()), key=lambda x: -x[2])
    tried = 0
    rejected_by_neighbors = 0
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for fn, src in files.items():
            p = root / fn
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src, encoding="utf-8")
        ok0, _ = _passes_all(root)
        if ok0:
            return {"status": "already_passing", "elapsed_ms": (time.perf_counter() - t0) * 1000.0}
        # Collect sibling helper names across all files for component call splicing
        helpers_by_file: Dict[str, List[str]] = {}
        for fn, src in files.items():
            try:
                t = ast.parse(src)
                helpers_by_file[fn] = [n.name for n in t.body if isinstance(n, ast.FunctionDef)]
            except SyntaxError:
                helpers_by_file[fn] = []
        ranked_sites = _rank_sites(root)
        state_toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]+", " ".join(test_cases))[:32]
        # Stage 1: Single-site typed AST mutation algebra (multi-file Ochiai-ordered)
        top_single_cands: List[Tuple[str, int, str, str]] = []
        for fn, ln, _sc in ranked_sites[:24]:
            orig_src = files[fn]
            cands = generate_ast_mutations_at_line(
                orig_src,
                ln,
                max_candidates=max_candidates_per_line,
                sibling_helpers=helpers_by_file.get(fn, ()),
            )
            if jitrl is not None and cands:
                order = {k: i for i, (k, _) in enumerate(jitrl.rank_candidates(state_toks, [(k, 0.0) for k, _ in cands]))}
                cands.sort(key=lambda kv: order.get(kv[0], 999))
            for op_kind, cand_src in cands:
                sig = hashlib.sha256(f"{fn}:{cand_src}".encode("utf-8")).hexdigest()[:16]
                if pruner.is_pruned(sig):
                    continue
                tried += 1
                (root / fn).write_text(cand_src, encoding="utf-8")
                ok, nb_fail = _passes_all(root)
                if nb_fail:
                    rejected_by_neighbors += 1
                if ok:
                    if jitrl is not None:
                        jitrl.record(state_toks, op_kind, 1.0)
                    return {
                        "status": "repaired",
                        "patched_file": fn,
                        "fault_line": ln,
                        "repair_mode": f"ast_algebra:{op_kind}",
                        "candidates_tried": tried,
                        "rejected_by_neighbors": rejected_by_neighbors,
                        "patched_source": cand_src,
                        "elapsed_ms": (time.perf_counter() - t0) * 1000.0,
                    }
                pruner.record_failure(sig)
                if jitrl is not None:
                    jitrl.record(state_toks, op_kind, -0.1)
                if len(top_single_cands) < 12:
                    top_single_cands.append((fn, ln, op_kind, cand_src))
            (root / fn).write_text(orig_src, encoding="utf-8")
        # Stage 2: Whole-function observational-equivalence re-synthesis
        try:
            from canonical.runtime.swe_observational_program_synthesizer_v1 import (
                synthesize_python_function_body,
            )
        except Exception:
            synthesize_python_function_body = None
        if synthesize_python_function_body is not None:
            int_consts: Set[int] = set()
            for src in list(files.values()) + list(test_cases):
                for tok in re.findall(r"\d+", src):
                    v = int(tok)
                    if abs(v) < 10**6:
                        int_consts.add(v)
            extra_constants = sorted(int_consts)[:48]
            for fn in list(files):
                orig_src = files[fn]
                try:
                    tree = ast.parse(orig_src)
                except SyntaxError:
                    continue
                lines = orig_src.splitlines(keepends=True)
                for node in tree.body:
                    if not isinstance(node, ast.FunctionDef):
                        continue
                    param_names = [a.arg for a in node.args.args]
                    if not param_names:
                        continue
                    examples: List[Tuple[Tuple[Any, ...], Any]] = []
                    seen_ex: Set[Tuple[str, str]] = set()
                    pat = re.escape(node.name) + r"\((.*?)\)\s*(?:==|is)\s*([^\n;]+)"
                    for tc in test_cases:
                        for m in re.finditer(pat, tc):
                            args_s, out_s = m.group(1).strip(), m.group(2).strip()
                            try:
                                args = ast.literal_eval(f"({args_s},)") if args_s else ()
                                expected = ast.literal_eval(out_s)
                            except Exception:
                                continue
                            if len(args) != len(param_names):
                                continue
                            key = (repr(args), repr(expected))
                            if key not in seen_ex:
                                seen_ex.add(key)
                                examples.append((tuple(args), expected))
                    if len(examples) < 2:
                        continue
                    tried += 1
                    body = synthesize_python_function_body(param_names, examples, extra_constants=extra_constants)
                    if not body:
                        continue
                    sig_line = lines[node.lineno - 1]
                    cand_lines = (
                        lines[: node.lineno - 1]
                        + [sig_line if sig_line.endswith("\n") else sig_line + "\n"]
                        + ["    " + bl + "\n" for bl in body.splitlines()]
                        + lines[node.end_lineno :]
                    )
                    cand_src = "".join(cand_lines)
                    try:
                        ast.parse(cand_src)
                    except SyntaxError:
                        continue
                    (root / fn).write_text(cand_src, encoding="utf-8")
                    ok, nb_fail = _passes_all(root)
                    if nb_fail:
                        rejected_by_neighbors += 1
                    if ok:
                        return {
                            "status": "repaired",
                            "patched_file": fn,
                            "fault_line": node.lineno,
                            "repair_mode": "whole_body_resynthesis",
                            "candidates_tried": tried,
                            "rejected_by_neighbors": rejected_by_neighbors,
                            "patched_source": cand_src,
                            "elapsed_ms": (time.perf_counter() - t0) * 1000.0,
                        }
                (root / fn).write_text(orig_src, encoding="utf-8")
        # Stage 3: Coupled cross-file 2-hunk repair (for bugs spanning two distinct files simultaneously!)
        distinct_files = []
        for fn, ln, sc in ranked_sites:
            if fn not in distinct_files:
                distinct_files.append(fn)
        if len(distinct_files) >= 2:
            per_file_cands: Dict[str, List[Tuple[int, str, str]]] = {}
            for fn in distinct_files[:3]:
                top_lns = [ln for f2, ln, _ in ranked_sites if f2 == fn][:12]
                fc: List[Tuple[int, str, str]] = []
                for ln in top_lns:
                    muts = generate_ast_mutations_at_line(files[fn], ln, max_candidates=10)
                    for opk, cs in muts:
                        fc.append((ln, opk, cs))
                    if len(fc) >= 24:
                        break
                per_file_cands[fn] = fc[:24]
            f_list = list(per_file_cands.keys())
            for i in range(len(f_list)):
                for j in range(i + 1, len(f_list)):
                    f1, f2 = f_list[i], f_list[j]
                    for ln1, op1, cs1 in per_file_cands[f1]:
                        (root / f1).write_text(cs1, encoding="utf-8")
                        for ln2, op2, cs2 in per_file_cands[f2]:
                            tried += 1
                            (root / f2).write_text(cs2, encoding="utf-8")
                            ok, nb_fail = _passes_all(root)
                            if nb_fail:
                                rejected_by_neighbors += 1
                            if ok:
                                return {
                                    "status": "repaired",
                                    "patched_file": f1,
                                    "patched_files": {f1: cs1, f2: cs2},
                                    "fault_line": ln1,
                                    "fault_lines": {f1: ln1, f2: ln2},
                                    "repair_mode": f"coupled_multifile:{op1}+{op2}",
                                    "candidates_tried": tried,
                                    "rejected_by_neighbors": rejected_by_neighbors,
                                    "patched_source": cs1,
                                    "elapsed_ms": (time.perf_counter() - t0) * 1000.0,
                                }
                        (root / f2).write_text(files[f2], encoding="utf-8")
                    (root / f1).write_text(files[f1], encoding="utf-8")
    return {
        "status": "no_patch_found",
        "candidates_tried": tried,
        "rejected_by_neighbors": rejected_by_neighbors,
        "elapsed_ms": (time.perf_counter() - t0) * 1000.0,
    }
# ---------------------------------------------------------------------------
# 6. Structured CLI / Compiler Stderr Diagnostics & Live `--help` Compiler
# ---------------------------------------------------------------------------
_HEADER_TO_DEV_PKG: Dict[str, str] = {
    "openssl": "libssl-dev", "zlib.h": "zlib1g-dev", "curl": "libcurl4-openssl-dev",
    "sqlite3.h": "libsqlite3-dev", "pthread.h": "libc6-dev", "ffi.h": "libffi-dev",
    "xml2": "libxml2-dev", "png.h": "libpng-dev", "jpeglib.h": "libjpeg-dev",
    "boost": "libboost-all-dev", "yaml.h": "libyaml-dev",
}
def _stderr_quoted(s: str) -> Optional[str]:
    for i, ch in enumerate(s):
        if ch in ("'", '"', "`"):
            end_ch = "'" if ch == "`" else ch
            j = s.find(end_ch, i + 1)
            if j > i + 1:
                return s[i + 1 : j]
    return None
def _stderr_loc_prefix(line: str) -> Optional[Tuple[str, int, str]]:
    """Parse `file:line(:col)?: rest` or `file(line,col): rest` without regexes."""
    s = line.strip()
    if "(" in s and "):" in s:
        p0, p1 = s.find("("), s.find("):")
        if 0 < p0 < p1 and " " not in s[:p0]:
            ln_s = s[p0 + 1 : p1].split(",", 1)[0].strip()
            if ln_s.isdigit():
                return s[:p0], int(ln_s), s[p1 + 2 :].strip()
    parts = s.split(":", 3)
    if len(parts) >= 3 and parts[0] and " " not in parts[0] and parts[1].isdigit():
        if len(parts) == 4 and parts[2].isdigit():
            return parts[0], int(parts[1]), parts[3].strip()
        return parts[0], int(parts[1]), ":".join(parts[2:]).strip()
    return None
_CPP_STD_HDR_MAP: Dict[str, str] = {
    **{k: "unordered_map" for k in ("unordered_map", "unordered_multimap")},
    **{k: "unordered_set" for k in ("unordered_set", "unordered_multiset")},
    **{k: "map" for k in ("map", "multimap")}, **{k: "set" for k in ("set", "multiset")},
    **{k: "string" for k in ("string", "to_string", "getline")}, "string_view": "string_view",
    **{k: "iostream" for k in ("cout", "cin", "cerr", "endl")},
    **{k: "sstream" for k in ("stringstream", "istringstream", "ostringstream")},
    **{k: "fstream" for k in ("ifstream", "ofstream", "fstream")},
    **{k: "algorithm" for k in ("sort", "find", "min", "max", "reverse", "transform", "lower_bound", "upper_bound")},
    **{k: "numeric" for k in ("accumulate", "iota", "gcd", "lcm")},
    **{k: "memory" for k in ("unique_ptr", "shared_ptr", "weak_ptr", "make_unique", "make_shared")},
    **{k: "optional" for k in ("optional", "nullopt")}, **{k: "variant" for k in ("variant", "visit")},
    **{k: "tuple" for k in ("tuple", "make_tuple", "tie")},
    **{k: "queue" for k in ("queue", "priority_queue")},
    **{k: "utility" for k in ("pair", "make_pair", "move", "forward", "swap")},
    **{k: "functional" for k in ("function", "bind", "hash")},
    **{k: "mutex" for k in ("mutex", "lock_guard", "unique_lock")},
    **{k: "future" for k in ("future", "async")}, **{k: "regex" for k in ("regex", "regex_match")},
    **{k: "stdexcept" for k in ("runtime_error", "invalid_argument", "out_of_range")},
    "numeric_limits": "limits", **{k: "iomanip" for k in ("setw", "setprecision")},
    **{k: "cstdint" for k in ("uint8_t", "uint16_t", "uint32_t", "uint64_t", "int32_t", "int64_t")},
    "size_t": "cstddef", **{k: "cmath" for k in ("sqrt", "pow", "sin", "cos", "abs", "floor")},
    **{k: "cstring" for k in ("memcpy", "memset", "strlen")}, "printf": "cstdio",
    **{k: k for k in ("vector", "array", "deque", "stack", "list", "forward_list", "bitset", "span", "thread", "atomic", "condition_variable", "chrono", "filesystem", "format", "print", "ranges")},
}
def diagnose_cli_stderr_universal(stderr: str) -> Optional[Dict[str, Any]]:
    """Structured zero-regex multi-toolchain compiler/runtime/OS stderr diagnostic (0 weights)."""
    text = (stderr or "").strip()
    if not text:
        return None
    low = text.lower()
    if "No module named " in text:
        q = _stderr_quoted(text.split("No module named ", 1)[1])
        if q: return {"kind": "missing_python_module", "repair": f"python3 -m pip install {q.split('.')[0]}"}
    if "error while loading shared libraries:" in text and "cannot open shared object file" in text:
        lib = text.split("error while loading shared libraries:", 1)[1].strip().split(":", 1)[0].strip()
        return {"kind": "missing_shared_library", "tool": "ld.so", "entity": lib, "repair": f"ldconfig -p | grep -F {lib} || find /usr/lib /usr/local/lib . -name '{lib}*' 2>/dev/null", "env_hint": "LD_LIBRARY_PATH"}
    if "CMake Error" in text and "Could not find a package configuration file provided by" in text:
        pkg = _stderr_quoted(text.split("Could not find a package configuration file provided by", 1)[1])
        if pkg:
            cfile, cline = None, None
            if "CMake Error at " in text:
                loc = text.split("CMake Error at ", 1)[1].split(None, 1)[0]
                if ":" in loc and loc.rsplit(":", 1)[1].rstrip(":").isdigit():
                    cfile, cline = loc.rsplit(":", 1)[0], int(loc.rsplit(":", 1)[1].rstrip(":"))
            apt = _HEADER_TO_DEV_PKG.get(pkg.lower(), f"lib{pkg.lower()}-dev")
            return {"kind": "missing_cmake_package", "tool": "cmake", "file": cfile, "line": cline, "entity": pkg, "repair": f"apt-get install -y {apt} || cmake -D{pkg}_DIR=<path> .."}
    for line in text.splitlines():
        loc = _stderr_loc_prefix(line)
        if not loc: continue
        fn, ln, rest = loc
        if rest.startswith("fatal error:") and ": No such file or directory" in rest:
            hdr = rest[12:].split(": No such file or directory", 1)[0].strip()
            top = hdr.split("/")[0].lower()
            apt = _HEADER_TO_DEV_PKG.get(hdr.lower()) or _HEADER_TO_DEV_PKG.get(top) or f"lib{top}-dev"
            return {"kind": "missing_c_header", "tool": "gcc/clang", "file": fn, "line": ln, "entity": hdr, "repair": f"find . /usr/include /usr/local/include -path '*{hdr}' 2>/dev/null || apt-get install -y {apt}"}
        if rest.startswith("error:") and ("is not a member of" in rest or "no member named" in rest) and "std" in rest:
            sym = _stderr_quoted(rest[6:])
            if sym:
                hdr = _CPP_STD_HDR_MAP.get(sym)
                return {"kind": "missing_cpp_std_header", "tool": "g++/clang++", "file": fn, "line": ln, "entity": f"std::{sym}", "header": f"<{hdr}>" if hdr else None, "repair": f"add `#include <{hdr}>` in {fn}" if hdr else f"include the standard C++ header defining std::{sym} in {fn}"}
        if "error TS" in rest and ":" in rest.split("error TS", 1)[1]:
            after = rest.split("error TS", 1)[1]
            code_num, msg = after.split(":", 1)
            if code_num.isdigit():
                code, msg = f"TS{code_num}", msg.strip()
                return {"kind": "typescript_error", "tool": "tsc", "file": fn, "line": ln, "code": code, "message": msg, "repair": f"fix {code} at {fn}:{ln}: {msg}"}
        if fn.endswith(".go") and (rest.startswith("undefined:") or rest.startswith("imported and not used:") or rest.startswith("cannot use ")):
            return {"kind": "go_compiler_error", "tool": "go", "file": fn, "line": ln, "message": rest, "repair": f"fix Go diagnostic `{rest}` in {fn}:{ln}"}
        if rest.startswith("error:") and rest.endswith("]") and "[" in rest:
            msg_p, code_p = rest[6:].rsplit("[", 1)
            code_s = code_p[:-1].strip()
            if code_s and all(c.isalnum() or c in "_-" for c in code_s):
                return {"kind": "static_type_error", "tool": "mypy", "file": fn, "line": ln, "code": code_s, "message": msg_p.strip(), "repair": f"inspect_and_guard {fn}:{ln} [{code_s}]"}
    if "undefined reference to " in text:
        sym = _stderr_quoted(text.split("undefined reference to ", 1)[1])
        if sym:
            lh = "-lm" if sym in ("sin", "cos", "sqrt", "pow", "log", "exp") else ("-lpthread" if "pthread" in sym else f"-l<lib_for_{sym}>")
            return {"kind": "undefined_symbol", "tool": "ld", "entity": sym, "repair": f"link with {lh}"}
    if "address already in use" in low or "already allocated" in low:
        port = "unknown"
        for tok in text.replace(")", " ").replace("(", " ").split():
            cl = tok.rstrip(".,;:]")
            if ":" in cl:
                cand = cl.rsplit(":", 1)[1]
                if cand.isdigit() and 2 <= len(cand) <= 5:
                    port = cand; break
        return {"kind": "port_in_use", "tool": "socket/bind", "entity": port, "repair": f"ss -ltnp 'sport = :{port}' || fuser -k {port}/tcp"}
    if "error[E" in text and "]:" in text.split("error[E", 1)[1]:
        after = text.split("error[E", 1)[1]
        cnum, rest_r = after.split("]:", 1)
        if len(cnum) == 4 and cnum.isdigit():
            code, msg = f"E{cnum}", rest_r.splitlines()[0].strip()
            return {"kind": "rust_compiler_error", "tool": "rustc", "code": code, "message": msg, "repair": f"rustc --explain {code}"}
    if "Cannot find module " in text:
        mod = _stderr_quoted(text.split("Cannot find module ", 1)[1])
        if mod: return {"kind": "missing_node_module", "tool": "node", "entity": mod, "repair": f"npm install {mod}"}
    if "Permission denied" in text:
        for line in text.splitlines():
            if "Permission denied:" in line:
                tgt = line.split("Permission denied:", 1)[1].strip().strip("'\"").split()[0]
                return {"kind": "permission_denied", "repair": f"chmod +x {tgt}"}
            if ": Permission denied" in line:
                tgt = line.split(": Permission denied", 1)[0].rsplit(":", 1)[-1].strip().split()[-1]
                return {"kind": "permission_denied", "repair": f"chmod +x {tgt}"}
    if "No such file or directory:" in text:
        tgt = text.split("No such file or directory:", 1)[1].strip().strip("'\"").split()[0].strip("'\"")
        return {"kind": "missing_path", "repair": f"mkdir -p {Path(tgt).parent}"}
    for line in text.splitlines():
        for tag in (": command not found", ": not found"):
            if tag in line:
                cmd = line.split(tag, 1)[0].rsplit(":", 1)[-1].strip().split()[-1]
                if cmd: return {"kind": "missing_binary", "repair": f"which {cmd} || apt-get install -y {cmd}"}
    if any(k in low for k in ("missing ", "unset ", "undefined ")) and ("env var" in low or "environment var" in low):
        for w in text.replace("'", " ").replace('"', " ").replace(":", " ").split():
            if len(w) >= 2 and w[0].isupper() and all(c.isupper() or c.isdigit() or c == "_" for c in w):
                return {"kind": "missing_env_var", "entity": w, "repair": f"export {w}=<value>"}
    for line in text.splitlines():
        loc = _stderr_loc_prefix(line)
        if loc:
            fn, ln, rest = loc
            for pref in ("fatal error:", "error:"):
                if rest.startswith(pref):
                    msg = rest[len(pref):].strip()
                    return {"kind": "compiler_error", "tool": "generic", "file": fn, "line": ln, "message": msg, "repair": f"edit {fn}:{ln}"}
    try:
        from canonical.runtime.a_refusal_is_a_specification_v1 import read_refusal
        clause = read_refusal(text)
        if clause is not None:
            return {"kind": "refusal_clause", "clause": clause.as_dict(), "repair": f"satisfy {clause.as_dict()}"}
    except Exception:
        pass
    return None
def compile_help_to_strips_operator(text: str, name: str) -> Dict[str, Any]:
    """Zero-regex compiler from CLI `--help` or manpage into a typed STRIPS operator schema (0 weights)."""
    stop = frozenset({
        "a", "an", "the", "to", "and", "or", "of", "on", "for", "it", "its", "in",
        "is", "are", "this", "that", "with", "as", "by", "be", "from", "at", "into",
        "use", "using", "used", "may", "can", "will", "not", "all", "any",
    })
    low = text.lower()
    raw_toks = text.replace(",", " ").replace("[", " ").replace("]", " ").replace("(", " ").replace(")", " ").split()
    fset: Set[str] = set()
    sset: Set[str] = set()
    typed_flags: Dict[str, str] = {}
    for i, tk in enumerate(raw_toks):
        base = tk.split("=", 1)[0]
        if base.startswith("--") and len(base) >= 3 and base[2].isalnum():
            clean_f = "--" + "".join(c for c in base[2:].lower() if c.isalnum() or c == "-").rstrip("-")
            if len(clean_f) >= 3:
                fset.add(clean_f)
                val_cand = tk.split("=", 1)[1] if "=" in tk else (raw_toks[i + 1] if i + 1 < len(raw_toks) else "")
                if val_cand.startswith("<") and ">" in val_cand:
                    typed_flags[clean_f] = val_cand[1 : val_cand.index(">")].lower()
                elif len(val_cand) >= 2 and val_cand[0].isupper() and all(c.isupper() or c.isdigit() or c in "_-" for c in val_cand.rstrip(".,;:")):
                    typed_flags[clean_f] = val_cand.rstrip(".,;:").lower()
        elif len(tk) == 2 and tk[0] == "-" and tk[1].isalpha():
            sset.add(tk)
    subcmds: List[str] = []
    try:
        from canonical.runtime.ask_the_subcommand_before_you_call_it_unbound_v1 import subcommands_of
        subcmds = sorted(set(subcommands_of(name, text)))[:32]
    except Exception:
        pass
    lwords = ["".join(c for c in w if c.isalnum() or c in "_-").strip("_-") for w in low.split()]
    lwords = [w for w in lwords if w]
    pres: List[str] = []
    adds: List[str] = []
    for i, w in enumerate(lwords[:-1]):
        nxt = lwords[i + 1]
        if w in ("require", "requires", "need", "needs") or (w in ("depend", "depends") and i + 2 < len(lwords) and nxt == "on"):
            tok = (lwords[i + 2] if w.startswith("depend") else nxt).replace("-", "_")
            if tok and tok[0].isalpha() and tok not in stop and tok not in pres:
                pres.append(tok)
        if w in ("to", "will", "can") and len(nxt) >= 3 and nxt.isalpha() and nxt not in stop and nxt not in adds:
            adds.append(nxt)
    summary = low.strip().splitlines()[0] if low.strip() else ""
    for sw in summary.replace(":", " ").replace("-", " ").split():
        cw = "".join(c for c in sw if c.isalpha())
        if len(cw) >= 3 and cw not in stop:
            verb = cw[:-2] if (len(cw) > 4 and cw.endswith("es")) else (cw[:-1] if (len(cw) > 3 and cw.endswith("s")) else cw)
            if verb not in adds:
                adds.insert(0, verb)
            break
    safe_nm = "".join(c if (c.isalnum() or c == "_") else "_" for c in name.lower())
    adds.append(f"{safe_nm}_done")
    usage_lines = [ln.strip() for ln in text.splitlines() if ln.lstrip().lower().startswith("usage:")][:3]
    return {"name": name, "pre": pres, "add": adds, "flags": sorted(fset), "short_flags": sorted(sset), "typed_flags": typed_flags, "subcommands": subcmds, "usage": usage_lines, "summary": summary[:200]}
def compile_goal_to_strips_minimal(
    english_goal: str,
    init_state: Iterable[str],
    actions: Sequence[Dict[str, Any]],
    plan_fn: Callable[[Iterable[str], Iterable[str], Sequence[Dict[str, Any]]], Optional[List[str]]],
) -> Optional[List[str]]:
    """Select minimal goal predicates from `english_goal` (avoiding noisy stopword collisions)."""
    stop = frozenset({
        "the", "a", "an", "to", "and", "or", "of", "on", "for", "it", "in", "is",
        "be", "that", "make", "sure", "then", "please", "with", "this", "project",
        "app", "system", "all", "into", "from", "by", "as",
    })
    raw_toks = [t for t in _zw_toks(english_goal.lower(), 1) if t not in stop]
    g_lems = {morph_lemma(t) for t in raw_toks} | set(raw_toks)
    if not g_lems:
        return None
    # Score each candidate effect predicate by normalized token overlap (prefer specific matches)
    scored: List[Tuple[float, str]] = []
    seen_eff: Set[str] = set()
    for a in actions:
        for eff in a.get("add", ()):
            es = str(eff)
            if es in seen_eff or es.endswith("_done"):
                continue
            e_toks = [t for t in _zw_toks(es.lower(), 1) if t not in stop]
            e_lems = {morph_lemma(t) for t in e_toks} | set(e_toks)
            overlap = g_lems & e_lems
            if overlap:
                prec = len(overlap) / max(1, len(set(e_toks)))
                scored.append((prec, es))
                seen_eff.add(es)
    if not scored:
        return None
    # Keep high-specificity effects first; if full conjunction is unplannable, relax cleanly
    scored.sort(key=lambda kv: -kv[0])
    target_preds = [es for sc, es in scored if sc >= 0.5] or [scored[0][1]]
    plan = plan_fn(init_state, target_preds, actions)
    if plan is not None:
        return plan
    # Try final mentioned goal predicate alone (handles sequential phrasing "build then verify")
    for tok in reversed(raw_toks):
        tl = morph_lemma(tok)
        sub = [es for _, es in scored if tl in {morph_lemma(x) for x in es.lower().split("_")}]
        if sub:
            p = plan_fn(init_state, [sub[0]], actions)
            if p is not None:
                return p
    return None
# ---------------------------------------------------------------------------
# 7. OSWorld / Browser Relational + Spatial + Synonym/Icon + HDC UI Grounder
# ---------------------------------------------------------------------------
_UI_SYNONYM_GROUPS: Tuple[frozenset[str], ...] = (
    frozenset({"submit", "confirm", "place", "purchase", "buy", "order", "checkout", "pay", "complete", "finish", "ok", "accept", "apply", "yes", "✓", "✔"}),
    frozenset({"close", "dismiss", "cancel", "exit", "quit", "abort", "no", "×", "✕", "✖", "⨯", "x"}),
    frozenset({"delete", "remove", "trash", "erase", "discard", "clear", "bin", "🗑"}),
    frozenset({"edit", "modify", "change", "update", "rename", "pencil", "✎", "✏"}),
    frozenset({"add", "new", "create", "insert", "compose", "plus", "+"}),
    frozenset({"search", "find", "lookup", "query", "filter", "magnifier", "🔍"}),
    frozenset({"save", "store", "keep", "persist", "export", "download", "💾"}),
    frozenset({"settings", "preferences", "options", "config", "configure", "gear", "⚙"}),
    frozenset({"reply", "respond", "answer", "↩"}),
    frozenset({"forward", "share", "send", "↪"}),
    frozenset({"back", "previous", "return", "←", "<"}),
    frozenset({"next", "continue", "proceed", "→", ">"}),
    frozenset({"star", "important", "favorite", "bookmark", "flag", "★", "☆"}),
    frozenset({"login", "signin", "sign", "authenticate", "log"}),
    frozenset({"window", "dialog", "modal", "popup", "panel", "overlay"}),
)
_UI_TOKEN_TO_CONCEPT: Dict[str, Set[int]] = defaultdict(set)
for _gid, _grp in enumerate(_UI_SYNONYM_GROUPS):
    for _tok in _grp:
        _UI_TOKEN_TO_CONCEPT[_tok].add(_gid)
_SPATIAL_RE = re.compile(
    r"\b(next\s+to|beside|to\s+the\s+right\s+of|right\s+of|to\s+the\s+left\s+of|left\s+of|"
    r"below|under|underneath|beneath|above|over|near|adjacent\s+to|inside|in|for|of)\s+(?:the\s+)?(.+)$",
    re.IGNORECASE,
)
def _ui_tokens(text: str) -> List[str]:
    base = re.findall(r"[a-z0-9_]+|[×✕✖⨯✓✔+🗑✎✏🔍💾⚙↩↪←→★☆]", text.lower())
    out: List[str] = []
    for t in base:
        if t in ("the", "a", "an", "on", "to", "and", "or", "is", "that", "which"):
            continue
        out.append(t)
        if t.isalpha() and len(t) > 3:
            lem = morph_lemma(t)
            if lem != t:
                out.append(lem)
    return out
def _normalize_bbox(node: Dict[str, Any]) -> Tuple[float, float, float, float]:
    if "bbox" in node and len(node["bbox"]) == 4:
        x1, y1, x2, y2 = node["bbox"]
        return (float(x1), float(y1), float(x2), float(y2))
    if "box" in node and len(node["box"]) == 4:
        # MiniWoB DOM format: [left, top, width, height]
        x, y, w, h = node["box"]
        return (float(x), float(y), float(x) + float(w), float(y) + float(h))
    return (0.0, 0.0, 0.0, 0.0)
def normalize_a11y_tree(raw: Any) -> List[Dict[str, Any]]:
    """Accept AT-SPI XML string, MiniWoB DOM element list, or standard node dicts."""
    if isinstance(raw, str):
        try:
            from canonical.runtime.osworld_v21_zero_model_policy_v1 import parse_a11y_nodes
            parsed = parse_a11y_nodes(raw)
            return [
                {
                    "id": str(i),
                    "role": n.get("role", ""),
                    "name": n.get("name") or n.get("text") or "",
                    "bbox": n["bbox"],
                }
                for i, n in enumerate(parsed)
            ]
        except Exception:
            return []
    out: List[Dict[str, Any]] = []
    for i, node in enumerate(raw):
        nid = str(node.get("id", node.get("index", i)))
        name = str(node.get("name") or node.get("text") or node.get("value") or "")
        role = str(node.get("role") or node.get("tag") or "")
        classes = str(node.get("classes") or "")
        out.append({
            "id": nid,
            "role": role,
            "name": name,
            "classes": classes,
            "parent": node.get("parent"),
            "enabled": node.get("enabled", True),
            "bbox": _normalize_bbox(node),
        })
    return out
def ground_ui_action_relational(
    instruction: str,
    a11y_nodes: Any,
) -> Optional[Dict[str, Any]]:
    """Zero-weight joint lexical + synonym/icon + HDC + hierarchy + 2D-spatial UI grounder."""
    nodes = normalize_a11y_tree(a11y_nodes)
    if not nodes:
        return None
    low = instruction.strip().lower()
    action = "click"
    typed_text: Optional[str] = None
    m_type = re.match(r"^(?:type|enter|input|fill)\s+['\"]?(.+?)['\"]?\s+(?:into|in)\s+(?:the\s+)?(.+)$", low)
    if m_type:
        action = "type"
        typed_text = m_type.group(1).strip()
        target_phrase = m_type.group(2).strip()
    else:
        target_phrase = re.sub(r"^(?:click|press|tap|select|toggle|open|hit|push|choose)\s+(?:on\s+)?(?:the\s+)?", "", low)
    # Extract optional spatial anchor: "Edit button next to Shipping Address"
    spatial_rel: Optional[str] = None
    anchor_phrase: Optional[str] = None
    m_sp = _SPATIAL_RE.search(target_phrase)
    if m_sp and m_sp.start() > 0:
        cand_target = target_phrase[: m_sp.start()].strip()
        cand_rel = re.sub(r"\s+", " ", m_sp.group(1).lower())
        cand_anchor = m_sp.group(2).strip()
        # Only split on 'in'/'for'/'of' if there are multiple nodes matching anchor distinctly
        if cand_rel not in ("in", "for", "of") or len(cand_anchor.split()) >= 1:
            if cand_target:
                target_phrase = cand_target
                spatial_rel = cand_rel
                anchor_phrase = cand_anchor
    # Build parent lookup + IDF weights over current tree
    by_id = {n["id"]: n for n in nodes}
    node_toks: Dict[str, List[str]] = {}
    node_concepts: Dict[str, Set[int]] = {}
    df: Counter[str] = Counter()
    for n in nodes:
        txt = f"{n['name']} {n['role']} {n.get('classes', '')}"
        toks = _ui_tokens(txt)
        node_toks[n["id"]] = toks
        cids: Set[int] = set()
        for t in toks:
            cids |= _UI_TOKEN_TO_CONCEPT.get(t, set())
        node_concepts[n["id"]] = cids
        for t in set(toks):
            df[t] += 1
    N = max(1, len(nodes))
    # Optional HDC distributional encoder seeded by synonym groups + current tree labels
    hdc_enc = None
    try:
        from canonical.swe_kernel.hdc_semantic_engine_v1 import RandomIndexingEncoder
        hdc_enc = RandomIndexingEncoder(dim=256)
        docs = [" ".join(sorted(g)) for g in _UI_SYNONYM_GROUPS]
        docs.extend(f"{n['name']} {n['role']}" for n in nodes if n["name"])
        hdc_enc.observe_documents(docs)
    except Exception:
        hdc_enc = None
    def _lexical_score(q_phrase: str, n: Dict[str, Any], include_parent: bool = False) -> float:
        qt = _ui_tokens(q_phrase)
        if not qt:
            return 0.0
        q_set = set(qt)
        nt_set = set(node_toks[n["id"]])
        name_set = set(_ui_tokens(n["name"]))
        role_set = set(_ui_tokens(n["role"]))
        # 1. Exact IDF-weighted token overlap (name matches worth more than bare role matches)
        score = 0.0
        for t in q_set & name_set:
            score += 2.5 * (1.0 + math.log((N + 1.0) / (df.get(t, 0) + 1.0)))
        for t in (q_set & nt_set) - name_set:
            if t in role_set:
                score += 0.6
            else:
                score += 1.2 * (1.0 + math.log((N + 1.0) / (df.get(t, 0) + 1.0)))
        # 2. Exact phrase bonus
        if n["name"].strip() and n["name"].strip().lower() in q_phrase.lower():
            score += 3.0
        # 3. Synonym & icon concept overlap (excluding pure generic 'window/dialog' alone)
        q_cids: Set[int] = set()
        for t in q_set:
            q_cids |= _UI_TOKEN_TO_CONCEPT.get(t, set())
        n_cids = node_concepts[n["id"]]
        shared_cids = q_cids & n_cids
        if shared_cids:
            # Don't credit role-only match on icon concepts unless name carries the icon/synonym
            name_cids: Set[int] = set()
            for t in name_set:
                name_cids |= _UI_TOKEN_TO_CONCEPT.get(t, set())
            score += 2.2 * len(q_cids & name_cids)
        # 4. Parent context bonus
        if include_parent and n.get("parent") is not None:
            par = by_id.get(str(n["parent"]))
            if par is not None:
                p_set = set(_ui_tokens(par["name"]))
                score += 0.8 * len(q_set & p_set)
        # 5. Soft HDC similarity tie-breaker (only when name is non-empty)
        if hdc_enc is not None and n["name"].strip() and score == 0.0:
            sim = hdc_enc.similarity(q_phrase, n["name"])
            if sim >= 0.22:
                score += 1.5 * sim
        return score
    # Locate anchor node if spatial relation was specified
    anchor_node: Optional[Dict[str, Any]] = None
    if anchor_phrase:
        best_a = 0.0
        for n in nodes:
            sc_a = _lexical_score(anchor_phrase, n)
            if sc_a > best_a:
                best_a = sc_a
                anchor_node = n
        if best_a < 1.0:
            # Anchor wasn't a real node; fold phrase back into target
            target_phrase = f"{target_phrase} {spatial_rel} {anchor_phrase}"
            anchor_node = None
            spatial_rel = None
    def _centroid(n: Dict[str, Any]) -> Tuple[float, float]:
        x1, y1, x2, y2 = n["bbox"]
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
    def _spatial_bonus(n: Dict[str, Any], anc: Dict[str, Any], rel: str) -> float:
        if n["id"] == anc["id"]:
            return -5.0
        cx, cy = _centroid(n)
        ax, ay = _centroid(anc)
        dx, dy = cx - ax, cy - ay
        dist = math.hypot(dx, dy)
        prox = 4.0 / (1.0 + dist / 80.0)
        if "right" in rel:
            return prox + (2.0 if dx > 0 and abs(dy) <= 45 else -2.0)
        if "left" in rel:
            return prox + (2.0 if dx < 0 and abs(dy) <= 45 else -2.0)
        if rel in ("below", "under", "underneath", "beneath"):
            return prox + (2.0 if dy > 0 else -2.0)
        if rel in ("above", "over"):
            return prox + (2.0 if dy < 0 else -2.0)
        if rel in ("next to", "beside", "adjacent to"):
            same_row = 3.0 / (1.0 + abs(dy) / 15.0)
            return prox + same_row
        if rel == "inside":
            ax1, ay1, ax2, ay2 = anc["bbox"]
            inside = (ax1 <= cx <= ax2 and ay1 <= cy <= ay2)
            return 4.0 if inside else -1.0
        return prox
    best_score = 0.0
    best_node: Optional[Dict[str, Any]] = None
    for n in nodes:
        if n.get("enabled", True) is False:
            continue
        sc = _lexical_score(target_phrase, n, include_parent=True)
        if sc <= 0.0:
            continue
        # Action-role compatibility prior
        rl = n["role"].lower()
        if action == "type" and any(k in rl for k in ("text", "input", "entry", "edit", "textarea")):
            sc += 1.0
        elif action == "click" and any(k in rl for k in ("button", "link", "menu", "tab", "item", "a")):
            sc += 0.3
        if anchor_node is not None and spatial_rel is not None:
            sc += _spatial_bonus(n, anchor_node, spatial_rel)
        if sc > best_score:
            best_score = sc
            best_node = n
    if best_node is None:
        return None
    x1, y1, x2, y2 = best_node["bbox"]
    out: Dict[str, Any] = {
        "action": action,
        "node_id": best_node["id"],
        "role": best_node.get("role", ""),
        "name": best_node.get("name", ""),
        "x": (x1 + x2) / 2.0,
        "y": (y1 + y2) / 2.0,
        "score": round(best_score, 3),
    }
    if typed_text is not None:
        out["text"] = typed_text
    if anchor_node is not None:
        out["anchor_id"] = anchor_node["id"]
    return out
# ---------------------------------------------------------------------------
# 8. Fast Quantized RGB Segmenter + PRO-LONG Log + OPINE-World No-Oracle Learner
# ---------------------------------------------------------------------------
def _pal_id_to_token(cid: int) -> str:
    if cid == 0:
        return "."
    if 1 <= cid <= 26:
        return chr(ord("A") + cid - 1)
    return f"C{cid}"
def segment_rgb_frame_fast(
    rgb_frame: Sequence[Sequence[Tuple[int, int, int]]],
    quantize_shift: int = 0,
    connectivity: int = 4,
    max_objs: int = 4096,
) -> Tuple[List[List[str]], List[Dict[str, Any]]]:
    """Quantized arbitrary-palette RGB -> symbolic grid + CC object graph (C99 accelerated).

    Handles >26 unique colors without `chr()` overflow (`A..Z`, then `C27`, ...)
    and noisy/anti-aliased RGB screenshots via `quantize_shift` bit quantization.
    """
    H = len(rgb_frame)
    W = len(rgb_frame[0]) if H else 0
    if H == 0 or W == 0:
        return [], []
    N = H * W
    lib = load_fast_c_lib()
    if lib is not None:
        flat = bytearray(N * 3)
        pos = 0
        for row in rgb_frame:
            for px in row:
                flat[pos] = int(px[0]) & 0xFF
                flat[pos + 1] = int(px[1]) & 0xFF
                flat[pos + 2] = int(px[2]) & 0xFF
                pos += 3
        c_rgb = (ctypes.c_uint8 * (N * 3)).from_buffer(flat)
        c_grid = (ctypes.c_int32 * N)()
        max_pal = min(N + 1, 65536)
        c_pal = (ctypes.c_uint32 * max_pal)()
        c_ncol = ctypes.c_int(0)
        cap_objs = min(N, max_objs)
        c_ocid = (ctypes.c_int32 * cap_objs)()
        c_oarea = (ctypes.c_int32 * cap_objs)()
        c_obbox = (ctypes.c_int32 * (cap_objs * 4))()
        c_ocent = (ctypes.c_double * (cap_objs * 2))()
        n_objs = lib.segment_rgb_quantized_cc(
            c_rgb, H, W, quantize_shift, connectivity,
            c_grid, c_pal, max_pal, ctypes.byref(c_ncol),
            c_ocid, c_oarea, c_obbox, c_ocent, cap_objs,
        )
        if n_objs >= 0:
            grid = [
                [_pal_id_to_token(c_grid[r * W + c]) for c in range(W)]
                for r in range(H)
            ]
            objs: List[Dict[str, Any]] = []
            for i in range(n_objs):
                cid = int(c_ocid[i])
                packed = int(c_pal[cid]) if cid < max_pal else 0
                color = ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF)
                objs.append({
                    "token": _pal_id_to_token(cid),
                    "color": color,
                    "area": int(c_oarea[i]),
                    "bbox": (int(c_obbox[4 * i]), int(c_obbox[4 * i + 1]), int(c_obbox[4 * i + 2]), int(c_obbox[4 * i + 3])),
                    "centroid": (float(c_ocent[2 * i]), float(c_ocent[2 * i + 1])),
                })
            return grid, objs
    # Pure-Python exact fallback
    mask = (0xFF << quantize_shift) & 0xFF if 0 < quantize_shift < 8 else 0xFF
    counts: Dict[Tuple[int, int, int], int] = {}
    q_rows: List[List[Tuple[int, int, int]]] = []
    for r in range(H):
        qr: List[Tuple[int, int, int]] = []
        for c in range(W):
            px = rgb_frame[r][c]
            qpx = (int(px[0]) & mask, int(px[1]) & mask, int(px[2]) & mask)
            qr.append(qpx)
            counts[qpx] = counts.get(qpx, 0) + 1
        q_rows.append(qr)
    bg = max(counts.items(), key=lambda kv: kv[1])[0]
    color_to_id: Dict[Tuple[int, int, int], int] = {bg: 0}
    next_id = 1
    grid = [["." for _ in range(W)] for _ in range(H)]
    for r in range(H):
        for c in range(W):
            qpx = q_rows[r][c]
            if qpx not in color_to_id:
                color_to_id[qpx] = next_id
                next_id += 1
            grid[r][c] = _pal_id_to_token(color_to_id[qpx])
    dirs = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)) if connectivity == 8 else ((-1, 0), (1, 0), (0, -1), (0, 1))
    vis = [[False] * W for _ in range(H)]
    objs_py: List[Dict[str, Any]] = []
    for r in range(H):
        for c in range(W):
            if vis[r][c] or grid[r][c] == ".":
                continue
            tok = grid[r][c]
            q: deque[Tuple[int, int]] = deque([(r, c)])
            vis[r][c] = True
            cells: List[Tuple[int, int]] = []
            while q:
                cr, cc = q.popleft()
                cells.append((cr, cc))
                for dr, dc in dirs:
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < H and 0 <= nc < W and not vis[nr][nc] and grid[nr][nc] == tok:
                        vis[nr][nc] = True
                        q.append((nr, nc))
            if len(objs_py) < max_objs:
                rs = [x[0] for x in cells]
                cs = [x[1] for x in cells]
                objs_py.append({
                    "token": tok,
                    "color": q_rows[r][c],
                    "area": len(cells),
                    "bbox": (min(rs), min(cs), max(rs), max(cs)),
                    "centroid": (sum(rs) / len(cells), sum(cs) / len(cells)),
                })
    return grid, objs_py
class PROLONGTraceLog:
    """Lossless, programmatically queryable interaction history (PRO-LONG, arXiv:2607.20064)."""
    def __init__(self) -> None:
        self.entries: List[Dict[str, Any]] = []
    @staticmethod
    def grid_diff(before: Sequence[Sequence[str]], after: Sequence[Sequence[str]]) -> List[Tuple[int, int, str, str]]:
        out: List[Tuple[int, int, str, str]] = []
        for r in range(min(len(before), len(after))):
            for c in range(min(len(before[r]), len(after[r]))):
                if before[r][c] != after[r][c]:
                    out.append((r, c, before[r][c], after[r][c]))
        return out
    def record(
        self,
        step: int,
        action: str,
        before: Sequence[Sequence[str]],
        after: Sequence[Sequence[str]],
        reward: float = 0.0,
        done: bool = False,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        deltas = self.grid_diff(before, after)
        rec = {
            "step": step,
            "action": action,
            "num_changed": len(deltas),
            "deltas": deltas,
            "reward": reward,
            "done": done,
            "meta": dict(meta or {}),
        }
        self.entries.append(rec)
        return rec
    def query(self, predicate: Callable[[Dict[str, Any]], bool]) -> List[Dict[str, Any]]:
        return [e for e in self.entries if predicate(e)]
    def turns_involving_token(self, token: str) -> List[Dict[str, Any]]:
        return [
            e for e in self.entries
            if any(b == token or a == token for _, _, b, a in e["deltas"])
        ]
    def summary(self) -> Dict[str, Any]:
        return {
            "total_steps": len(self.entries),
            "nonzero_delta_steps": sum(1 for e in self.entries if e["num_changed"] > 0),
            "done_steps": [e["step"] for e in self.entries if e["done"]],
            "total_reward": sum(e["reward"] for e in self.entries),
        }
class OPINEWorldLearner:
    """Zero-weight Bayesian Ontology-Error Interactive World Learner (OPINE-World style).

    Requires ZERO `is_goal` oracle, ZERO hand-coded token roles, and ZERO neural
    weights. From raw `(grid_before, action, grid_after, reward, done)` interactions:
      1. Discovers ego token & movement vectors `action -> (dr, dc)`.
      2. Maintains Dirichlet/count beliefs over each non-bg object token's causal
         mechanic: `wall`, `pickup` (key/item), `pushable`, `door` (opened once a
         pickup/switch fires!), `switch` (toggles/removes another token remotely),
         `portal` (teleports ego), `goal` (triggers `done`/`reward > 0`).
      3. Computes Bayesian ontology-error score `H(token)` for every visible token,
         prioritizing exploration specifically to contact untested or prediction-
         violating objects (ontology-error-prioritized exploration!).
      4. Compiles discovered mechanics into an internal symbolic simulator and runs
         BFS/A* planning to complete the current & unseen levels in minimal actions.
    """
    def __init__(self, actions: Sequence[str] = ("U", "D", "L", "R"), bg: str = ".") -> None:
        self.actions = list(actions)
        self.bg = bg
        self.log = PROLONGTraceLog()
        self.ego_token: Optional[str] = None
        self.action_deltas: Dict[str, Tuple[int, int]] = {}
        self.token_beliefs: Dict[str, Counter[str]] = defaultdict(Counter)
        self.door_unlocked_by: Dict[str, Set[str]] = defaultdict(set)
        self.switch_removes: Dict[str, Set[str]] = defaultdict(set)
        self.portal_pairs: Dict[Tuple[int, int], Tuple[int, int]] = {}
        self.held_pickups: Set[str] = set()
        self.activated_switches: Set[str] = set()
        self.prediction_errors: int = 0
        self.step_count: int = 0
        self.visited_ego: Set[Tuple[int, int]] = set()
        self.tested_contacts: Set[Tuple[str, bool]] = set()  # (tok, has_item_or_switch)
        self.unmapped_tries: Counter[str] = Counter()
        self.last_pos_tested: Dict[str, Tuple[int, int]] = {}
        self.history: List[Dict[str, Any]] = []
        self._cached_plan: List[str] = []
    def reset_episode_state(self) -> None:
        self.held_pickups.clear()
        self.activated_switches.clear()
        self.visited_ego.clear()
        self.unmapped_tries.clear()
        self.last_pos_tested.clear()
        self._cached_plan.clear()
    def _positions(self, grid: Sequence[Sequence[str]]) -> Dict[str, List[Tuple[int, int]]]:
        pos: Dict[str, List[Tuple[int, int]]] = defaultdict(list)
        for r, row in enumerate(grid):
            for c, val in enumerate(row):
                if val != self.bg:
                    pos[val].append((r, c))
        return pos
    def token_role(self, tok: str) -> str:
        c = self.token_beliefs.get(tok)
        if not c:
            return "unknown"
        # Prioritize discovered positive causal roles over early 'wall' observations
        for special in ("goal", "pickup", "switch", "portal", "pushable", "door"):
            if c.get(special, 0) > 0:
                return special
        return c.most_common(1)[0][0]
    def ontology_error(self, tok: str) -> float:
        """Bayesian epistemic uncertainty: high for untested tokens or changed inventory states."""
        has_state = bool(self.held_pickups or self.activated_switches)
        c = self.token_beliefs.get(tok)
        if not c:
            return 2.0  # completely unobserved mechanic!
        role = self.token_role(tok)
        # Re-test 'wall' tokens once after acquiring a pickup/switch (might be a locked door!)
        if role == "wall" and has_state and (tok, True) not in self.tested_contacts:
            return 1.6
        if role == "door" and has_state:
            return 1.5
        if role == "pickup" and tok not in self.held_pickups:
            return 1.4
        if role == "switch" and tok not in self.activated_switches:
            return 1.4
        total = sum(c.values())
        ent = -sum((v / total) * math.log2(v / total) for v in c.values() if v > 0)
        return ent + 0.25 / (1.0 + total)
    def observe(
        self,
        before: Sequence[Sequence[str]],
        action: str,
        after: Sequence[Sequence[str]],
        reward: float = 0.0,
        done: bool = False,
    ) -> Dict[str, Any]:
        self.step_count += 1
        rec = self.log.record(self.step_count, action, before, after, reward=reward, done=done)
        H, W = len(before), len(before[0])
        p1 = self._positions(before)
        p2 = self._positions(after)
        has_state = bool(self.held_pickups or self.activated_switches)
        # Find unique single-cell mover(s)
        moved: List[Tuple[str, Tuple[int, int], Tuple[int, int]]] = []
        disappeared: List[Tuple[str, Tuple[int, int]]] = []
        for tok, l1 in p1.items():
            l2 = p2.get(tok, [])
            if len(l1) == 1 and len(l2) == 1 and l1[0] != l2[0]:
                moved.append((tok, l1[0], l2[0]))
            elif len(l2) < len(l1):
                for cell in set(l1) - set(l2):
                    disappeared.append((tok, cell))
        event = "noop"
        if self.ego_token and self.ego_token in p1 and len(p1[self.ego_token]) == 1:
            e_before = p1[self.ego_token][0]
            self.visited_ego.add(e_before)
        else:
            e_before = None
        if len(moved) == 1:
            tok, s, e = moved[0]
            dr, dc = e[0] - s[0], e[1] - s[1]
            if abs(dr) + abs(dc) == 1:
                self.ego_token = tok
                self.action_deltas[action] = (dr, dc)
                self.visited_ego.add(e)
                target_tok = before[e[0]][e[1]]
                if done or reward > 0:
                    if target_tok != self.bg:
                        self.token_beliefs[target_tok]["goal"] += 3
                        event = f"goal:{target_tok}"
                elif target_tok != self.bg and target_tok != tok:
                    self.tested_contacts.add((target_tok, has_state))
                    # Check if stepping on target_tok also removed remote tokens -> switch!
                    remote_gone = [dt for dt, dc_pos in disappeared if dc_pos != e and dt != target_tok]
                    if remote_gone:
                        self.token_beliefs[target_tok]["switch"] += 2
                        self.activated_switches.add(target_tok)
                        for rg in remote_gone:
                            self.switch_removes[target_tok].add(rg)
                            self.token_beliefs[rg]["door"] += 2
                        event = f"switch:{target_tok}->{remote_gone}"
                    elif target_tok in self.token_beliefs and self.token_beliefs[target_tok].get("wall", 0) > 0:
                        # Previously blocked, now passable -> unlocked door!
                        self.prediction_errors += 1
                        self.token_beliefs[target_tok]["door"] += 3
                        self.door_unlocked_by[target_tok] |= set(self.held_pickups) | set(self.activated_switches)
                        event = f"door_unlocked:{target_tok}"
                    elif (target_tok, e) in disappeared:
                        # Distinguish unconditioned pickup (empty-handed) from an object only
                        # stepped through while ALREADY holding a key/switch (could be an unlocked
                        # door not yet collided with empty-handed!).
                        if has_state and (target_tok, False) not in self.tested_contacts and target_tok not in self.held_pickups:
                            self.token_beliefs[target_tok]["door"] += 2
                            self.door_unlocked_by[target_tok] |= set(self.held_pickups) | set(self.activated_switches)
                            event = f"door_or_pickup_while_armed:{target_tok}"
                        else:
                            self.token_beliefs[target_tok]["pickup"] += 2
                            self.held_pickups.add(target_tok)
                            event = f"pickup:{target_tok}"
                else:
                    event = "move"
            elif abs(dr) + abs(dc) > 1 and self.ego_token in (None, tok):
                # Teleportation / portal mechanic!
                self.ego_token = tok
                self.visited_ego.add(e)
                if action in self.action_deltas:
                    adr, adc = self.action_deltas[action]
                    step_cell = (s[0] + adr, s[1] + adc)
                    if 0 <= step_cell[0] < H and 0 <= step_cell[1] < W:
                        ptok = before[step_cell[0]][step_cell[1]]
                        if ptok != self.bg:
                            self.token_beliefs[ptok]["portal"] += 3
                            self.portal_pairs[step_cell] = e
                            event = f"portal:{ptok}"
        elif len(moved) == 2:
            (t1, s1, e1), (t2, s2, e2) = moved
            if e1 == s2:
                self.ego_token = t1
                self.action_deltas[action] = (e1[0] - s1[0], e1[1] - s1[1])
                self.token_beliefs[t2]["pushable"] += 2
                self.tested_contacts.add((t2, has_state))
                self.visited_ego.add(e1)
                event = f"push:{t2}"
            elif e2 == s1:
                self.ego_token = t2
                self.action_deltas[action] = (e2[0] - s2[0], e2[1] - s2[1])
                self.token_beliefs[t1]["pushable"] += 2
                self.tested_contacts.add((t1, has_state))
                self.visited_ego.add(e2)
                event = f"push:{t1}"
            if (done or reward > 0) and event.startswith("push:"):
                box_t = event.split(":")[1]
                b_end = e2 if t2 == box_t else e1
                gt = before[b_end[0]][b_end[1]]
                if gt != self.bg:
                    self.token_beliefs[gt]["goal"] += 3
        elif (done or reward > 0) and e_before is not None and action in self.action_deltas:
            dr, dc = self.action_deltas[action]
            nr, nc = e_before[0] + dr, e_before[1] + dc
            if 0 <= nr < H and 0 <= nc < W and before[nr][nc] != self.bg:
                self.token_beliefs[before[nr][nc]]["goal"] += 3
                event = f"goal:{before[nr][nc]}"
        elif rec["num_changed"] == 0 and e_before is not None and action in self.action_deltas:
            dr, dc = self.action_deltas[action]
            nr, nc = e_before[0] + dr, e_before[1] + dc
            if 0 <= nr < H and 0 <= nc < W:
                blk = before[nr][nc]
                if blk != self.bg:
                    self.tested_contacts.add((blk, has_state))
                    if self.token_role(blk) not in ("pushable", "door", "goal"):
                        self.token_beliefs[blk]["wall"] += 1
                    event = f"blocked:{blk}"
        ego_after = None
        if self.ego_token and self.ego_token in p2 and len(p2[self.ego_token]) == 1:
            ego_after = p2[self.ego_token][0]
        target_cell_tok = None
        if e_before is not None and action in self.action_deltas:
            adr, adc = self.action_deltas[action]
            tr, tc = e_before[0] + adr, e_before[1] + adc
            if 0 <= tr < H and 0 <= tc < W:
                target_cell_tok = before[tr][tc]
        self.history.append({
            "step": self.step_count,
            "action": action,
            "event": event,
            "ego_before": e_before,
            "ego_after": ego_after,
            "moved": e_before != ego_after and ego_after is not None,
            "target_tok": target_cell_tok,
            "disappeared": [(dt, dp) for dt, dp in disappeared],
            "held_pickups": sorted(self.held_pickups),
            "activated_switches": sorted(self.activated_switches),
            "reward": float(reward),
            "done": bool(done),
            "deltas": int(rec["num_changed"]),
        })
        return {"event": event, "ego": self.ego_token, "deltas": rec["num_changed"]}
    def query_history(self, expr: str) -> Any:
        """Alexis Fox ARC-Prize-2026 code-queryable history ledger (strict AST-whitelisted read-only eval)."""
        safe_builtins = {
            "len": len, "sum": sum, "min": min, "max": max, "sorted": sorted,
            "set": set, "list": list, "tuple": tuple, "dict": dict,
            "any": any, "all": all, "enumerate": enumerate, "zip": zip,
            "abs": abs, "round": round, "int": int, "float": float, "str": str, "bool": bool,
        }
        allowed_nodes = (
            ast.Expression, ast.Name, ast.Load, ast.Store, ast.Constant,
            ast.List, ast.Tuple, ast.Set, ast.Dict, ast.Subscript, ast.Slice,
            ast.Compare, ast.BoolOp, ast.BinOp, ast.UnaryOp, ast.IfExp,
            ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.comprehension,
            ast.Call, ast.Attribute,
            ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Is, ast.IsNot,
            ast.And, ast.Or, ast.Not, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.USub,
        )
        safe_methods = frozenset({"get", "keys", "values", "items", "startswith", "endswith", "split", "lower", "upper", "count"})
        tree = ast.parse(expr, mode="eval")
        for node in ast.walk(tree):
            if not isinstance(node, allowed_nodes):
                raise ValueError(f"disallowed AST node in history query: {type(node).__name__}")
            if isinstance(node, ast.Attribute):
                if node.attr.startswith("_") or node.attr not in safe_methods:
                    raise ValueError(f"disallowed attribute in history query: {node.attr}")
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id not in safe_builtins:
                    raise ValueError(f"disallowed function in history query: {node.func.id}")
                elif not isinstance(node.func, (ast.Name, ast.Attribute)):
                    raise ValueError("disallowed call target in history query")
        snap = tuple(dict(r) for r in self.history)
        return eval(compile(tree, "<opine_history_query>", "eval"), {"__builtins__": safe_builtins}, {"history": snap})
    def infer_preconditions_from_history(self) -> Dict[str, List[str]]:
        """Derive causal door-unlock preconditions by querying recorded history with code."""
        unlocked = self.query_history(
            "[r for r in history if r['event'].startswith('door_unlocked:') or r['event'].startswith('door_or_pickup_while_armed:')]"
        )
        out: Dict[str, Set[str]] = defaultdict(set)
        for rec in unlocked:
            dtok = rec["event"].split(":", 1)[1]
            armed = set(rec["held_pickups"]) | set(rec["activated_switches"])
            if armed:
                out[dtok] = (out[dtok] & armed) if out[dtok] else set(armed)
        return {k: sorted(v) for k, v in out.items()}
    def simulate_plan(
        self,
        grid: Sequence[Sequence[str]],
        actions: Sequence[str],
        *,
        held: Optional[Iterable[str]] = None,
        switches: Optional[Iterable[str]] = None,
    ) -> Dict[str, Any]:
        """Tufa-Labs-style internal Python emulator rollout: execute a candidate action plan
        inside the induced symbolic world model BEFORE spending a single real move."""
        g = [list(r) for r in grid]
        H, W = len(g), len(g[0]) if g else 0
        inv = set(self.held_pickups if held is None else held)
        sw = set(self.activated_switches if switches is None else switches)
        ego_pos: Optional[Tuple[int, int]] = None
        if self.ego_token:
            for r in range(H):
                for c in range(W):
                    if g[r][c] == self.ego_token:
                        ego_pos = (r, c)
                        break
        trace: List[Dict[str, Any]] = []
        reaches_goal = False
        blocked_at: Optional[int] = None
        for i, act in enumerate(actions):
            if ego_pos is None or act not in self.action_deltas:
                blocked_at = i
                break
            dr, dc = self.action_deltas[act]
            nr, nc = ego_pos[0] + dr, ego_pos[1] + dc
            if not (0 <= nr < H and 0 <= nc < W):
                blocked_at = i
                trace.append({"step": i, "action": act, "status": "oob"})
                continue
            tok = g[nr][nc]
            role = "floor" if tok == self.bg else self.token_role(tok)
            if role == "wall":
                blocked_at = i if blocked_at is None else blocked_at
                trace.append({"step": i, "action": act, "status": "blocked_wall", "tok": tok})
                continue
            if role == "door":
                req = self.door_unlocked_by.get(tok, set())
                unlocked = bool((inv | sw) & req) if req else bool(inv or sw)
                if not unlocked:
                    blocked_at = i if blocked_at is None else blocked_at
                    trace.append({"step": i, "action": act, "status": "blocked_door", "tok": tok})
                    continue
            if role == "pushable":
                br, bc = nr + dr, nc + dc
                if not (0 <= br < H and 0 <= bc < W) or g[br][bc] not in (self.bg,) and self.token_role(g[br][bc]) != "goal":
                    blocked_at = i if blocked_at is None else blocked_at
                    trace.append({"step": i, "action": act, "status": "blocked_push", "tok": tok})
                    continue
                if self.token_role(g[br][bc]) == "goal":
                    reaches_goal = True
                g[br][bc] = tok
            g[ego_pos[0]][ego_pos[1]] = self.bg
            nxt = (nr, nc)
            if role == "pickup":
                inv.add(tok)
            elif role == "switch":
                sw.add(tok)
                for rem_tok in self.switch_removes.get(tok, ()):
                    for rr in range(H):
                        for cc in range(W):
                            if g[rr][cc] == rem_tok:
                                g[rr][cc] = self.bg
            elif role == "portal" and nxt in self.portal_pairs:
                nxt = self.portal_pairs[nxt]
            elif role == "goal":
                reaches_goal = True
            ego_pos = nxt
            g[ego_pos[0]][ego_pos[1]] = self.ego_token or "E"
            trace.append({"step": i, "action": act, "status": "ok", "role": role, "pos": ego_pos})
            if reaches_goal:
                break
        return {
            "reaches_goal": reaches_goal,
            "steps_simulated": len(trace),
            "blocked_at": blocked_at,
            "final_ego": ego_pos,
            "held_pickups": sorted(inv),
            "activated_switches": sorted(sw),
            "final_grid": g,
            "trace": trace,
        }
    def plan_and_verify_to_goal(
        self,
        grid: Sequence[Sequence[str]],
        *,
        max_expansions: int = 2000,
    ) -> Optional[List[str]]:
        """Joint `(ego, inventory, switches, cleared_cells)` BFS inside induced emulator,
        verified via `simulate_plan` before emitting a multi-step key->door->goal plan."""
        if not self.ego_token or not self.action_deltas:
            return None
        pos = self._positions(grid)
        el = pos.get(self.ego_token, [])
        if len(el) != 1:
            return None
        H, W = len(grid), len(grid[0])
        has_goal = any(
            grid[r][c] != self.bg and self.token_role(grid[r][c]) == "goal"
            for r in range(H) for c in range(W)
        )
        if not has_goal:
            return None
        start = (el[0], frozenset(self.held_pickups), frozenset(self.activated_switches), frozenset())
        q: deque[Tuple[Any, List[str]]] = deque([(start, [])])
        seen = {start}
        expansions = 0
        while q and expansions < max_expansions:
            (ep, inv, sw, cleared), path = q.popleft()
            expansions += 1
            for act, (dr, dc) in self.action_deltas.items():
                nr, nc = ep[0] + dr, ep[1] + dc
                if not (0 <= nr < H and 0 <= nc < W):
                    continue
                ncell = (nr, nc)
                tok = self.bg if ncell in cleared else grid[nr][nc]
                role = "floor" if tok == self.bg else self.token_role(tok)
                if role in ("wall", "unknown", "pushable"):
                    continue
                if role == "door":
                    req = self.door_unlocked_by.get(tok, set())
                    if not (bool((inv | sw) & req) if req else bool(inv or sw)):
                        continue
                if role == "goal":
                    cand_plan = path + [act]
                    sim = self.simulate_plan(grid, cand_plan)
                    if sim["reaches_goal"] and sim["blocked_at"] is None:
                        return cand_plan
                    continue
                ninv, nsw, nclr = inv, sw, cleared
                if role == "pickup":
                    ninv = inv | {tok}
                    nclr = cleared | {ncell}
                elif role == "switch":
                    nsw = sw | {tok}
                    rem = set(self.switch_removes.get(tok, ()))
                    extra = {(rr, cc) for rr in range(H) for cc in range(W) if grid[rr][cc] in rem}
                    nclr = cleared | {ncell} | extra
                elif role == "door":
                    nclr = cleared | {ncell}
                elif role == "portal" and ncell in self.portal_pairs:
                    ncell = self.portal_pairs[ncell]
                ns_key = (ncell, ninv, nsw, nclr)
                if ns_key not in seen:
                    seen.add(ns_key)
                    q.append((ns_key, path + [act]))
        return None
    def _bfs_to_targets(
        self,
        grid: Sequence[Sequence[str]],
        ego: Tuple[int, int],
        target_cells: Set[Tuple[int, int]],
        passable_roles: Set[str],
    ) -> Optional[List[str]]:
        if not target_cells or not self.action_deltas:
            return None
        H, W = len(grid), len(grid[0])
        q: deque[Tuple[Tuple[int, int], List[str]]] = deque([(ego, [])])
        seen: Set[Tuple[int, int]] = {ego}
        while q:
            pos, path = q.popleft()
            for act, (dr, dc) in self.action_deltas.items():
                nr, nc = pos[0] + dr, pos[1] + dc
                if not (0 <= nr < H and 0 <= nc < W):
                    continue
                nxt = (nr, nc)
                if nxt in target_cells:
                    return path + [act]
                cell_tok = grid[nr][nc]
                if cell_tok == self.bg or self.token_role(cell_tok) in passable_roles:
                    if nxt in self.portal_pairs:
                        nxt = self.portal_pairs[nxt]
                    if nxt not in seen:
                        seen.add(nxt)
                        q.append((nxt, path + [act]))
        return None
    def choose_action(self, grid: Sequence[Sequence[str]]) -> str:
        """Select next action via OPINE-World priority:

        1. Discover any unmapped action delta `(dr, dc)`.
        2. If a known `goal` token is reachable via induced simulator, take optimal shortest path!
        3. Otherwise route directly to the cell with highest Bayesian ontology-error
           (untested objects, uncollected keys, locked doors after acquiring key, switches, portals).
        4. Otherwise explore the nearest unvisited floor cell.
        """
        unmapped = [a for a in self.actions if a not in self.action_deltas]
        if unmapped:
            # Determine current ego if already discovered so we retry blocked directions from a NEW cell!
            cur_ego: Optional[Tuple[int, int]] = None
            if self.ego_token:
                el = self._positions(grid).get(self.ego_token, [])
                if len(el) == 1:
                    cur_ego = el[0]
            fresh = [
                a for a in unmapped
                if self.unmapped_tries[a] == 0 or (cur_ego is not None and self.last_pos_tested.get(a) != cur_ego)
            ]
            if fresh:
                pick = min(fresh, key=lambda a: self.unmapped_tries[a])
                self.unmapped_tries[pick] += 1
                if cur_ego is not None:
                    self.last_pos_tested[pick] = cur_ego
                return pick
            if not self.action_deltas:
                pick = min(unmapped, key=lambda a: self.unmapped_tries[a])
                self.unmapped_tries[pick] += 1
                return pick
        if not self.ego_token:
            return self.actions[self.step_count % len(self.actions)]
        pos = self._positions(grid)
        ego_list = pos.get(self.ego_token, [])
        if len(ego_list) != 1:
            return self.actions[self.step_count % len(self.actions)]
        ego = ego_list[0]
        H, W = len(grid), len(grid[0])
        passable = {"pickup", "switch", "portal", "goal"}
        if self.held_pickups or self.activated_switches:
            passable.add("door")
        # 2. Tufa-Labs verified multi-step emulator plan (covers key->door->goal & switch->goal in 0 wasted moves!)
        emu_plan = self.plan_and_verify_to_goal(grid)
        if emu_plan:
            self._cached_plan = emu_plan[1:]
            return emu_plan[0]
        # 2b. Direct goal path if goal ontology already known & reachable
        goal_cells = {
            (r, c)
            for r in range(H)
            for c in range(W)
            if grid[r][c] != self.bg and self.token_role(grid[r][c]) == "goal"
        }
        if goal_cells:
            plan = self._bfs_to_targets(grid, ego, goal_cells, passable)
            if plan:
                return plan[0]
        # 3. Ontology-error-prioritized interactive exploration
        tok_candidates: List[Tuple[float, str, Set[Tuple[int, int]]]] = []
        for tok, cells in pos.items():
            if tok == self.ego_token:
                continue
            err = self.ontology_error(tok)
            if err >= 0.9:
                tok_candidates.append((err, tok, set(cells)))
        tok_candidates.sort(key=lambda x: -x[0])
        for _err, _tok, cells in tok_candidates:
            plan = self._bfs_to_targets(grid, ego, cells, passable)
            if plan:
                return plan[0]
        # 4. Nearest unvisited background cell
        unvis = {
            (r, c)
            for r in range(H)
            for c in range(W)
            if grid[r][c] == self.bg and (r, c) not in self.visited_ego
        }
        if unvis:
            plan = self._bfs_to_targets(grid, ego, unvis, passable)
            if plan:
                return plan[0]
        return self.actions[self.step_count % len(self.actions)]
    def solve_environment(
        self,
        reset_fn: Callable[[], List[List[str]]],
        step_fn: Callable[[str], Tuple[List[List[str]], float, bool]],
        max_steps: int = 120,
    ) -> Dict[str, Any]:
        """Run closed interactive episode with zero oracle knowledge."""
        self.reset_episode_state()
        grid = reset_fn()
        for step in range(1, max_steps + 1):
            act = self.choose_action(grid)
            nxt, rew, done = step_fn(act)
            self.observe(grid, act, nxt, reward=rew, done=done)
            grid = nxt
            if done:
                return {
                    "solved": True,
                    "steps": step,
                    "discovered_roles": {t: self.token_role(t) for t in sorted(self.token_beliefs)},
                    "prediction_errors": self.prediction_errors,
                }
        return {
            "solved": False,
            "steps": max_steps,
            "discovered_roles": {t: self.token_role(t) for t in sorted(self.token_beliefs)},
            "prediction_errors": self.prediction_errors,
        }
    def rgb_frame_to_grid(
        self,
        rgb_frame: Sequence[Sequence[Tuple[int, int, int]]],
        *,
        quantize_shift: int = 3,
        tile_size: int = 1,
    ) -> Tuple[List[List[str]], List[Dict[str, Any]]]:
        """Convert raw RGB pixel frame -> consistent symbolic grid + C99 CC object graph.

        Maintains a persistent cross-frame quantized-color -> token table so object
        identities never drift when pickups vanish or levels change. Zero hand-coded
        palettes and zero offline `is_goal` oracle.
        """
        palette: Dict[Tuple[int, int, int], str] = getattr(self, "_rgb_palette", None) or {}
        if not hasattr(self, "_rgb_palette"):
            self._rgb_palette = palette
        H = len(rgb_frame)
        W = len(rgb_frame[0]) if H else 0
        if H == 0 or W == 0:
            return [], []
        ts = max(1, int(tile_size))
        sh = max(0, min(7, int(quantize_shift)))
        sampled: List[List[Tuple[int, int, int]]] = []
        color_counts: Counter[Tuple[int, int, int]] = Counter()
        for r in range(0, H, ts):
            rr = min(H - 1, r + ts // 2)
            row_out: List[Tuple[int, int, int]] = []
            for c in range(0, W, ts):
                cc = min(W - 1, c + ts // 2)
                px = rgb_frame[rr][cc]
                q = ((int(px[0]) & 0xFF) >> sh, (int(px[1]) & 0xFF) >> sh, (int(px[2]) & 0xFF) >> sh)
                row_out.append(q)
                color_counts[q] += 1
            sampled.append(row_out)
        if not palette and color_counts:
            if len(sampled) >= 3 and len(sampled[0]) >= 3:
                interior_counts: Counter[Tuple[int, int, int]] = Counter(
                    sampled[r][c]
                    for r in range(1, len(sampled) - 1)
                    for c in range(1, len(sampled[0]) - 1)
                )
                bg_col = interior_counts.most_common(1)[0][0]
            else:
                bg_col = color_counts.most_common(1)[0][0]
            palette[bg_col] = self.bg
        grid: List[List[str]] = []
        for srow in sampled:
            grow: List[str] = []
            for q in srow:
                tok = palette.get(q)
                if tok is None:
                    idx = len(palette) - 1
                    tok = chr(ord("A") + idx) if idx < 26 else f"T{idx}"
                    palette[q] = tok
                grow.append(tok)
            grid.append(grow)
        _, objs = segment_rgb_frame_fast(
            [[(q[0] << sh, q[1] << sh, q[2] << sh) for q in r] for r in sampled],
            quantize_shift=sh,
            connectivity=4,
        )
        return grid, objs
    def solve_rgb_episode(
        self,
        reset_fn: Callable[[], Sequence[Sequence[Tuple[int, int, int]]]],
        step_fn: Callable[[str], Tuple[Sequence[Sequence[Tuple[int, int, int]]], float, bool]],
        *,
        max_steps: int = 80,
        quantize_shift: int = 3,
        tile_size: int = 1,
    ) -> Dict[str, Any]:
        """Online zero-weight raw-RGB interactive episode solver (no offline `is_goal` oracle).

        Includes automatic vacated-cell background recalibration on the first detected ego
        movement so even wall-dominated mazes work with zero hardcoded color palettes.
        """
        self.reset_episode_state()
        frame = reset_fn()
        grid, objs = self.rgb_frame_to_grid(frame, quantize_shift=quantize_shift, tile_size=tile_size)
        recalibrated_bg = False
        def _q_sample(fr: Sequence[Sequence[Tuple[int, int, int]]]) -> List[List[Tuple[int, int, int]]]:
            H = len(fr)
            W = len(fr[0]) if H else 0
            ts, sh = max(1, int(tile_size)), max(0, min(7, int(quantize_shift)))
            return [
                [((int(fr[min(H - 1, r + ts // 2)][min(W - 1, c + ts // 2)][0]) & 0xFF) >> sh,
                  (int(fr[min(H - 1, r + ts // 2)][min(W - 1, c + ts // 2)][1]) & 0xFF) >> sh,
                  (int(fr[min(H - 1, r + ts // 2)][min(W - 1, c + ts // 2)][2]) & 0xFF) >> sh)
                 for c in range(0, W, ts)]
                for r in range(0, H, ts)
            ]
        prev_q = _q_sample(frame)
        for step in range(1, max_steps + 1):
            act = self.choose_action(grid)
            nxt_frame, rew, done = step_fn(act)
            nxt_q = _q_sample(nxt_frame)
            if not recalibrated_bg and len(nxt_q) == len(prev_q) and nxt_q and len(nxt_q[0]) == len(prev_q[0]):
                diffs = [
                    (r, c)
                    for r in range(len(prev_q))
                    for c in range(len(prev_q[0]))
                    if prev_q[r][c] != nxt_q[r][c]
                ]
                if len(diffs) == 2:
                    (r0, c0), (r1, c1) = diffs
                    a0, b0 = prev_q[r0][c0], nxt_q[r0][c0]
                    a1, b1 = prev_q[r1][c1], nxt_q[r1][c1]
                    vac = None
                    if a0 == b1 and a1 == b0 and a0 != b0:
                        cnt0 = sum(cell == a0 for row in prev_q for cell in row)
                        cnt1 = sum(cell == a1 for row in prev_q for cell in row)
                        if cnt0 != cnt1:
                            vac = a0 if cnt0 > cnt1 else a1
                    elif a0 == b1 and b0 != a0:
                        vac = b0
                    elif a1 == b0 and b1 != a1:
                        vac = b1
                    pal = getattr(self, "_rgb_palette", {})
                    if vac is not None:
                        recalibrated_bg = True
                        if pal.get(vac) != self.bg:
                            old_bg = next((k for k, v in pal.items() if v == self.bg), None)
                            old_tok = pal.get(vac, "Z")
                            if old_bg is not None:
                                pal[old_bg] = old_tok
                            pal[vac] = self.bg
                            self.reset_episode_state()
                            self.ego_token = None
                            self.action_deltas.clear()
                            self.token_beliefs.clear()
                            grid, _ = self.rgb_frame_to_grid(frame, quantize_shift=quantize_shift, tile_size=tile_size)
            nxt_grid, nxt_objs = self.rgb_frame_to_grid(nxt_frame, quantize_shift=quantize_shift, tile_size=tile_size)
            self.observe(grid, act, nxt_grid, reward=rew, done=done)
            frame, prev_q, grid, objs = nxt_frame, nxt_q, nxt_grid, nxt_objs
            if done:
                return {
                    "solved": True,
                    "steps": step,
                    "palette_size": len(getattr(self, "_rgb_palette", {})),
                    "objects_final": len(objs),
                    "discovered_roles": {t: self.token_role(t) for t in sorted(self.token_beliefs)},
                    "prediction_errors": self.prediction_errors,
                }
        return {
            "solved": False,
            "steps": max_steps,
            "palette_size": len(getattr(self, "_rgb_palette", {})),
            "objects_final": len(objs),
            "discovered_roles": {t: self.token_role(t) for t in sorted(self.token_beliefs)},
            "prediction_errors": self.prediction_errors,
        }
# ---------------------------------------------------------------------------
# 8b. Phase 36: PRO-LONG Episodic Log & Multi-Object Relational World Emulator
# ---------------------------------------------------------------------------
class ProLongEpisodicLog:
    """Queryable programmatic episodic history (`PRO-LONG`, arXiv:2607.01531).

    Records step-by-step `(state_hash, action, delta_events, reward, next_hash)`
    and supports sub-millisecond causal queries without growing prompt context.
    """
    def __init__(self) -> None:
        self.events: List[Dict[str, Any]] = []
        self._by_event_kind: Dict[str, List[int]] = {}
        self._by_action_cell: Dict[Tuple[int, Tuple[int, int]], List[int]] = {}
    def record(
        self,
        step: int,
        action: int,
        agent_pos: Tuple[int, int],
        delta_events: Sequence[Tuple[str, Any]],
        *,
        changed: bool,
        reward: float = 0.0,
    ) -> None:
        idx = len(self.events)
        rec = {
            "step": step,
            "action": action,
            "pos": agent_pos,
            "events": list(delta_events),
            "changed": changed,
            "reward": reward,
        }
        self.events.append(rec)
        self._by_action_cell.setdefault((action, agent_pos), []).append(idx)
        for kind, _ in delta_events:
            self._by_event_kind.setdefault(kind, []).append(idx)
    def query_causes(self, event_kind: str) -> List[Dict[str, Any]]:
        """Return every episodic record that triggered `event_kind` (e.g. 'door_opened')."""
        return [self.events[i] for i in self._by_event_kind.get(event_kind, ())]
    def was_noop(self, action: int, pos: Tuple[int, int]) -> bool:
        idxs = self._by_action_cell.get((action, pos), ())
        return bool(idxs) and not self.events[idxs[-1]]["changed"]
class MultiObjectEmulatorSolver:
    """Zero-weight OPINE-World + PRO-LONG multi-object relational gridworld emulator.

    Learns from live `(grid, action, next_grid)` interaction with NO prior labels:
    - Agent color & directional action vectors `(dr, dc)`
    - Static impassable walls vs walkable floor
    - Pushable boxes (Sokoban-style contact displacement)
    - Remote switch -> door toggle couplings (triggered when agent OR box enters switch)
    - Portal / teleporter pairs `(src -> dst)`
    - Ontology-error counter (flags predictions != observed and updates rules online)
    - Simulate-before-acting BFS over learned symbolic `(agent, boxes, doors_open)` state.
    """
    def __init__(self, *, use_prolong: bool = True, use_bfs_sim: bool = True) -> None:
        self.use_prolong = use_prolong
        self.use_bfs_sim = use_bfs_sim
        self.log = ProLongEpisodicLog()
        self.action_deltas: Dict[int, Tuple[int, int]] = {}
        self.switch_to_doors: Dict[Tuple[int, int], Set[Tuple[int, int]]] = {}
        self.teleporters: Dict[Tuple[int, int], Tuple[int, int]] = {}
        self.pushable_colors: Set[int] = set()
        self.wall_cells: Set[Tuple[int, int]] = set()
        self.wall_colors: Set[int] = set()
        self.switch_door_colors: Set[Tuple[int, int]] = set()
        self.portal_color_pairs: Set[Tuple[int, int]] = set()
        self.ontology_errors: int = 0
        self.steps_taken: int = 0
    def export_portable_rules(self) -> Dict[str, Any]:
        """De-parameterized level-free relational schema (zero coordinate leakage across levels)."""
        return {
            "action_deltas": {int(k): list(v) for k, v in self.action_deltas.items()},
            "pushable_colors": sorted(self.pushable_colors),
            "wall_colors": sorted(self.wall_colors),
            "switch_door_colors": [list(p) for p in sorted(self.switch_door_colors)],
            "portal_color_pairs": [list(p) for p in sorted(self.portal_color_pairs)],
        }
    def import_portable_rules(
        self,
        rules: Mapping[str, Any],
        new_grid: Optional[Sequence[Sequence[int]]] = None,
        *,
        color_map: Optional[Mapping[int, int]] = None,
    ) -> int:
        """Bind level-free relational schemas onto a fresh grid (optionally under a color permutation)."""
        cm = color_map or {}
        mc = lambda c: int(cm.get(int(c), int(c)))
        for k, v in (rules.get("action_deltas") or {}).items():
            self.action_deltas.setdefault(int(k), (int(v[0]), int(v[1])))
        self.pushable_colors.update(mc(c) for c in rules.get("pushable_colors") or ())
        self.wall_colors.update(mc(c) for c in rules.get("wall_colors") or ())
        for pair in rules.get("switch_door_colors") or ():
            self.switch_door_colors.add((mc(pair[0]), mc(pair[1])))
        for pair in rules.get("portal_color_pairs") or ():
            self.portal_color_pairs.add((mc(pair[0]), mc(pair[1])))
        bound = 0
        if new_grid is not None:
            for sc, dc in self.switch_door_colors:
                scs, dcs = self._find_cells(new_grid, sc), self._find_cells(new_grid, dc)
                for sp in scs:
                    for dp in dcs:
                        self.switch_to_doors.setdefault(sp, set()).add(dp); bound += 1
            for wc in self.wall_colors:
                for wp in self._find_cells(new_grid, wc):
                    self.wall_cells.add(wp); bound += 1
            for pa, pb in self.portal_color_pairs:
                pas, pbs = self._find_cells(new_grid, pa), self._find_cells(new_grid, pb)
                if len(pas) == 1 and len(pbs) == 1:
                    self.teleporters[pas[0]] = pbs[0]; bound += 1
        return bound
    def pick_informative_action(
        self,
        grid: Sequence[Sequence[int]],
        actions: Sequence[int],
        *,
        agent_color: int,
        visited: Optional[Set[Tuple[int, int]]] = None,
    ) -> int:
        """Ontology-error / novelty-prioritized active exploration (untried actions -> novel adjacent colors)."""
        for a in actions:
            if a not in self.action_deltas:
                return int(a)
        a_pos = self._find_cells(grid, agent_color)
        if not a_pos:
            return int(actions[0])
        r0, c0 = a_pos[0]
        h, w = len(grid), len(grid[0])
        vis = visited or set()
        best_a, best_s = int(actions[0]), -1
        for a in actions:
            dr, dc = self.action_deltas[a]
            nr, nc = r0 + dr, c0 + dc
            if not (0 <= nr < h and 0 <= nc < w) or (nr, nc) in self.wall_cells:
                continue
            col = grid[nr][nc]
            sc = (4 if (nr, nc) not in vis else 0) + (3 if col not in (0,) and col not in self.wall_colors else 0)
            if sc > best_s:
                best_s, best_a = sc, int(a)
        return best_a
    @staticmethod
    def _find_cells(grid: Sequence[Sequence[int]], color: int) -> List[Tuple[int, int]]:
        return [(r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if v == color]
    def observe_transition(
        self,
        g0: Sequence[Sequence[int]],
        action: int,
        g1: Sequence[Sequence[int]],
        *,
        agent_color: int,
        floor_color: int = 0,
    ) -> List[Tuple[str, Any]]:
        self.steps_taken += 1
        a0s = self._find_cells(g0, agent_color)
        a1s = self._find_cells(g1, agent_color)
        events: List[Tuple[str, Any]] = []
        if not a0s or not a1s:
            return events
        p0, p1 = a0s[0], a1s[0]
        dr, dc = p1[0] - p0[0], p1[1] - p0[1]
        changed = any(g0[r][c] != g1[r][c] for r in range(len(g0)) for c in range(len(g0[0])))
        if (dr, dc) in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            prev_d = self.action_deltas.get(action)
            if prev_d is not None and prev_d != (dr, dc):
                self.ontology_errors += 1
            self.action_deltas[action] = (dr, dc)
            events.append(("moved", (p0, p1)))
            # Detect pushable box: cell p1 held non-floor c_b, and p1+(dr,dc) now holds c_b
            cb = g0[p1[0]][p1[1]]
            nr, nc = p1[0] + dr, p1[1] + dc
            if cb != floor_color and 0 <= nr < len(g1) and 0 <= nc < len(g1[0]) and g1[nr][nc] == cb and g0[nr][nc] != cb:
                self.pushable_colors.add(cb)
                events.append(("box_pushed", (cb, p1, (nr, nc))))
                # Check remote door toggles caused by box landing on (nr, nc)
                sc_box = g0[nr][nc]
                for r in range(len(g0)):
                    for c in range(len(g0[0])):
                        if (r, c) not in (p0, p1, (nr, nc)) and g0[r][c] != g1[r][c]:
                            self.switch_to_doors.setdefault((nr, nc), set()).add((r, c))
                            if sc_box != floor_color and g0[r][c] != floor_color:
                                self.switch_door_colors.add((sc_box, g0[r][c]))
                            events.append(("door_toggled", ((nr, nc), (r, c))))
            else:
                # Check remote door toggles caused by agent entering p1
                sc_ag = g0[p1[0]][p1[1]]
                for r in range(len(g0)):
                    for c in range(len(g0[0])):
                        if (r, c) not in (p0, p1) and g0[r][c] != g1[r][c]:
                            self.switch_to_doors.setdefault(p1, set()).add((r, c))
                            if sc_ag != floor_color and g0[r][c] != floor_color:
                                self.switch_door_colors.add((sc_ag, g0[r][c]))
                            events.append(("door_toggled", (p1, (r, c))))
        elif abs(dr) + abs(dc) > 1:
            # Teleporter! If action delta is known, link intended landing cell -> p1
            if action in self.action_deltas:
                ad = self.action_deltas[action]
                src = (p0[0] + ad[0], p0[1] + ad[1])
                self.teleporters[src] = p1
                if 0 <= src[0] < len(g0) and 0 <= src[1] < len(g0[0]):
                    ca, cb = g0[src[0]][src[1]], g0[p1[0]][p1[1]]
                    if ca != floor_color and cb != floor_color:
                        self.portal_color_pairs.add((ca, cb))
                events.append(("teleported", (src, p1)))
        elif not changed and action in self.action_deltas:
            ad = self.action_deltas[action]
            blk = (p0[0] + ad[0], p0[1] + ad[1])
            if 0 <= blk[0] < len(g0) and 0 <= blk[1] < len(g0[0]) and g0[blk[0]][blk[1]] not in self.pushable_colors:
                self.wall_cells.add(blk)
                if g0[blk[0]][blk[1]] != floor_color:
                    self.wall_colors.add(g0[blk[0]][blk[1]])
                events.append(("blocked", blk))
        if self.use_prolong:
            self.log.record(self.steps_taken, action, p0, events, changed=changed)
        return events
    def plan_bfs(
        self,
        grid: Sequence[Sequence[int]],
        *,
        agent_color: int,
        goal_pos: Tuple[int, int],
        wall_color: int,
        door_color: int,
        box_color: Optional[int] = None,
        max_states: int = 8000,
    ) -> Optional[List[int]]:
        """Simulate-before-acting exact BFS over learned `(agent, boxes, closed_doors)` model."""
        if not self.use_bfs_sim or not self.action_deltas:
            return None
        from collections import deque as _dq
        h, w = len(grid), len(grid[0])
        a0s = self._find_cells(grid, agent_color)
        if not a0s:
            return None
        start_a = a0s[0]
        walls = {(r, c) for r in range(h) for c in range(w) if grid[r][c] == wall_color} | self.wall_cells
        boxes0 = frozenset(self._find_cells(grid, box_color)) if box_color is not None else frozenset()
        doors0 = frozenset(self._find_cells(grid, door_color))
        walls -= doors0
        init_st = (start_a, boxes0, doors0)
        if start_a == goal_pos:
            return []
        q = _dq([(init_st, [])])
        seen = {init_st}
        while q and len(seen) < max_states:
            ((ar, ac), boxes, doors), path = q.popleft()
            for act, (dr, dc) in self.action_deltas.items():
                nr, nc = ar + dr, ac + dc
                if not (0 <= nr < h and 0 <= nc < w):
                    continue
                np = (nr, nc)
                if np in walls or np in doors:
                    continue
                nb = boxes
                nd = set(doors)
                if np in boxes:
                    br, bc = nr + dr, nc + dc
                    bp = (br, bc)
                    if not (0 <= br < h and 0 <= bc < w) or bp in walls or bp in doors or bp in boxes:
                        continue
                    nb = (boxes - {np}) | {bp}
                    for dp in self.switch_to_doors.get(bp, ()):
                        nd.discard(dp)
                else:
                    for dp in self.switch_to_doors.get(np, ()):
                        nd.discard(dp)
                if np in self.teleporters:
                    np = self.teleporters[np]
                if np == goal_pos:
                    return path + [act]
                nst = (np, nb, frozenset(nd))
                if nst not in seen:
                    seen.add(nst)
                    q.append((nst, path + [act]))
        return None
# ---------------------------------------------------------------------------
# 9. Optional Pluggable Rung-3 Compile-Away Controller (Default: 0-Weight)
# ---------------------------------------------------------------------------
class EscalationController:
    """Rung 0 -> Rung 1-2 -> Optional Rung 3 fail-closed compile-away router.

    Default `mode="zero-weight"` strictly guarantees `$0.00` spend, 0 external
    calls, and 0 neural weights (`PROVIDER_INDEPENDENCE_POLICY.md`). When a caller
    explicitly selects `"local-open"` or `"hybrid"` and passes a `proposer_fn`,
    Rung 3 is invoked ONLY on fail-closed `None` abstention, strictly verified
    by `verifier_fn`, and compiled into Rung-0 via `compile_fn` so future sibling
    queries execute at `< 1 ms` with 0 neural calls.
    """
    VALID_MODES = ("zero-weight", "local-open", "hybrid")
    def __init__(self, mode: str = "zero-weight") -> None:
        if mode not in self.VALID_MODES:
            raise ValueError(f"invalid mode {mode!r}; expected one of {self.VALID_MODES}")
        self.mode = mode
        self.stats: Dict[str, int] = {
            "rung0_hits": 0,
            "rung12_hits": 0,
            "rung3_calls": 0,
            "rung3_verified_hits": 0,
            "compiled_to_rung0": 0,
            "abstentions": 0,
        }
    def run(
        self,
        task_input: Any,
        rung0_fn: Callable[[Any], Any],
        rung12_fn: Callable[[Any], Any],
        verifier_fn: Optional[Callable[[Any, Any], bool]] = None,
        proposer_fn: Optional[Callable[[Any], Any]] = None,
        compile_fn: Optional[Callable[[Any, Any], bool]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        ans0 = rung0_fn(task_input)
        if ans0 is not None and (verifier_fn is None or verifier_fn(task_input, ans0)):
            self.stats["rung0_hits"] += 1
            return {"status": "solved", "rung": 0, "answer": ans0, "weights_used": False, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
        ans12 = rung12_fn(task_input)
        if ans12 is not None and (verifier_fn is None or verifier_fn(task_input, ans12)):
            self.stats["rung12_hits"] += 1
            if compile_fn is not None and compile_fn(task_input, ans12):
                self.stats["compiled_to_rung0"] += 1
            return {"status": "solved", "rung": 1, "answer": ans12, "weights_used": False, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
        if self.mode != "zero-weight" and proposer_fn is not None:
            self.stats["rung3_calls"] += 1
            cand = proposer_fn(task_input)
            if cand is not None and (verifier_fn is None or verifier_fn(task_input, cand)):
                self.stats["rung3_verified_hits"] += 1
                if compile_fn is not None and compile_fn(task_input, cand):
                    self.stats["compiled_to_rung0"] += 1
                return {"status": "solved", "rung": 3, "answer": cand, "weights_used": True, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
        self.stats["abstentions"] += 1
        return {"status": "abstained_fail_closed", "rung": None, "answer": None, "weights_used": False, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3)}
