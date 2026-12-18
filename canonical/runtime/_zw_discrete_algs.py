"""Exact discrete, graph, number-theory, linear-algebra & combinatorics algorithm catalog.

Extracted verbatim from unified_zero_weight_core_v1.py so the core spine stays
compact while preserving every exact polynomial/exponential solver (CRT, Dijkstra,
Bellman-Ford, Floyd-Warshall, Kruskal, Edmonds-Karp, Tarjan SCC, Hungarian, Pell,
Tonelli-Shanks, BSGS, Bron-Kerbosch, Held-Karp TSP, Kirchhoff, SAT, Gauss-Jordan).
Symbolic calculus and word problems are handled upstream by _zw_symbolic_math.py.
"""

from __future__ import annotations

import ast
import math
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple


def _is_word_ch(ch: str) -> bool:
    return ch.isalnum() or ch == "_"


def _has_word(low_text: str, word: str) -> bool:
    """Zero-regex ASCII/Unicode word-boundary check (`\\bword\\b`)."""
    n, m = len(low_text), len(word)
    pos = 0
    while True:
        idx = low_text.find(word, pos)
        if idx < 0:
            return False
        left_ok = idx == 0 or not _is_word_ch(low_text[idx - 1])
        right_ok = idx + m >= n or not _is_word_ch(low_text[idx + m])
        if left_ok and right_ok:
            return True
        pos = idx + 1


def _find_word(low_text: str, word: str, start: int = 0) -> int:
    n, m = len(low_text), len(word)
    pos = start
    while True:
        idx = low_text.find(word, pos)
        if idx < 0:
            return -1
        if (idx == 0 or not _is_word_ch(low_text[idx - 1])) and (idx + m >= n or not _is_word_ch(low_text[idx + m])):
            return idx
        pos = idx + 1


def _skip_ws(s: str, i: int) -> int:
    n = len(s)
    while i < n and s[i].isspace():
        i += 1
    return i


def _scan_int_at(s: str, i: int, *, signed: bool = True) -> Optional[Tuple[int, int]]:
    n = len(s)
    i = _skip_ws(s, i)
    j = i
    if signed and j < n and s[j] in "+-":
        j += 1
    k = j
    while k < n and s[k].isdigit():
        k += 1
    if k == j:
        return None
    return int(s[i:k]), k


def _scan_num_str_at(s: str, i: int, *, signed: bool = True, allow_slash: bool = False) -> Optional[Tuple[str, int]]:
    n = len(s)
    i = _skip_ws(s, i)
    j = i
    if signed and j < n and s[j] in "+-":
        j += 1
    k = j
    while k < n and s[k].isdigit():
        k += 1
    if k == j:
        return None
    if k < n and s[k] == ".":
        k2 = k + 1
        while k2 < n and s[k2].isdigit():
            k2 += 1
        if k2 > k + 1:
            k = k2
    elif allow_slash and k < n and s[k] == "/":
        k2 = k + 1
        while k2 < n and s[k2].isdigit():
            k2 += 1
        if k2 > k + 1:
            k = k2
    return s[i:k], k


def _scan_ident_at(s: str, i: int) -> Optional[Tuple[str, int]]:
    n = len(s)
    i = _skip_ws(s, i)
    j = i
    while j < n and _is_word_ch(s[j]):
        j += 1
    return (s[i:j], j) if j > i else None


def _match_phrase_at(low: str, i: int, words: Sequence[str]) -> int:
    """Match whitespace-separated phrase starting at `i`; return end index or -1."""
    j = i
    for wi, w in enumerate(words):
        j = _skip_ws(low, j) if wi > 0 else j
        if not low.startswith(w, j):
            return -1
        end = j + len(w)
        if wi == len(words) - 1 and w and _is_word_ch(w[-1]) and end < len(low) and _is_word_ch(low[end]):
            return -1
        j = end
    return j


def _find_phrase_end(text: str, phrases: Sequence[str], start: int = 0) -> int:
    """Case-insensitive whitespace-normalized phrase finder (earliest start, longest match)."""
    low = text.lower()
    best_idx = -1
    best_end = -1
    for ph in phrases:
        ws = ph.lower().split()
        if not ws:
            continue
        p = start
        while True:
            idx = low.find(ws[0], p)
            if idx < 0:
                break
            if ws[0] and _is_word_ch(ws[0][0]) and idx > 0 and _is_word_ch(low[idx - 1]):
                p = idx + 1
                continue
            end = _match_phrase_at(low, idx, ws)
            if end >= 0:
                if best_idx < 0 or idx < best_idx or (idx == best_idx and end > best_end):
                    best_idx = idx
                    best_end = end
                break
            p = idx + 1
    return best_end


def _scan_int_after(text: str, phrases: Sequence[str], *, signed: bool = False) -> Optional[Tuple[int, int]]:
    low = text.lower()
    for ph in phrases:
        ws = ph.lower().split()
        if not ws:
            continue
        p = 0
        while True:
            idx = low.find(ws[0], p)
            if idx < 0:
                break
            if ws[0] and _is_word_ch(ws[0][0]) and idx > 0 and _is_word_ch(low[idx - 1]):
                p = idx + 1
                continue
            end = _match_phrase_at(low, idx, ws)
            if end >= 0:
                res = _scan_int_at(text, end, signed=signed)
                if res is not None:
                    return res
            p = idx + 1
    return None


def _scan_mod_after(text: str, i: int) -> Optional[Tuple[int, int]]:
    low = text.lower()
    j = _skip_ws(low, i)
    if low.startswith("modulo", j):
        j += 6
    elif low.startswith("mod", j):
        j += 3
    else:
        return None
    if j < len(low) and low[j].isalpha():
        return None
    return _scan_int_at(text, j, signed=False)


def _count_mod_tokens(text: str) -> int:
    low = text.lower()
    cnt, i, n = 0, 0, len(low)
    while i < n:
        idx = low.find("mod", i)
        if idx < 0:
            break
        j = idx + (6 if low.startswith("modulo", idx) else 3)
        if j < n and low[j].isalpha():
            i = idx + 3
            continue
        if _scan_int_at(text, j, signed=False) is not None:
            cnt += 1
        i = j
    return cnt


def _scan_from_to(text: str, prefix_phrases: Sequence[str]) -> Optional[Tuple[str, str]]:
    end = _find_phrase_end(text, prefix_phrases)
    if end < 0:
        return None
    low = text.lower()
    a = _scan_ident_at(text, end)
    if a is None:
        return None
    j = _skip_ws(low, a[1])
    if not low.startswith("to", j) or (j + 2 < len(low) and _is_word_ch(low[j + 2])):
        return None
    b = _scan_ident_at(text, j + 2)
    return (a[0], b[0]) if b is not None else None


def _scan_quoted(text: str) -> List[str]:
    out: List[str] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] in ("'", '"'):
            j = i + 1
            while j < n and text[j] not in ("'", '"'):
                j += 1
            if j < n and j > i + 1:
                out.append(text[i + 1 : j])
                i = j + 1
                continue
        i += 1
    return out


def _scan_all_nested_matrices(text: str) -> List[str]:
    out: List[str] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == "[":
            j = _skip_ws(text, i + 1)
            if j < n and text[j] == "[":
                depth = 0
                end = -1
                for k in range(i, n):
                    if text[k] == "[":
                        depth += 1
                    elif text[k] == "]":
                        depth -= 1
                        if depth == 0:
                            end = k
                            break
                if end > i:
                    out.append(text[i : end + 1])
                    i = end + 1
                    continue
        i += 1
    return out


def _scan_braces(text: str) -> List[str]:
    out: List[str] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == "{":
            j = text.find("}", i + 1)
            if j >= 0:
                out.append(text[i + 1 : j])
                i = j + 1
                continue
        i += 1
    return out


def _scan_paren_num_pairs(text: str) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == "(":
            x = _scan_num_str_at(text, i + 1, signed=True)
            if x is not None:
                c = _skip_ws(text, x[1])
                if c < n and text[c] == ",":
                    y = _scan_num_str_at(text, c + 1, signed=True)
                    if y is not None:
                        cl = _skip_ws(text, y[1])
                        if cl < n and text[cl] == ")":
                            out.append((x[0], y[0]))
                            i = cl + 1
                            continue
        i += 1
    return out


def _parse_poly_x_terms(expr_compact: str) -> List[Tuple[str, bool, Optional[str]]]:
    """Zero-regex equivalent of `re.findall(r'([+-]?\\d*)\\*?(x(?:\\^(\\d+))?)?', expr)`."""
    s = expr_compact
    out: List[Tuple[str, bool, Optional[str]]] = []
    i, n = 0, len(s)
    while i < n:
        start = i
        sign = ""
        if s[i] in "+-":
            sign = s[i]
            i += 1
        d0 = i
        while i < n and s[i].isdigit():
            i += 1
        coeff_s = sign + s[d0:i]
        j = i + 1 if (i < n and s[i] == "*") else i
        has_x = False
        exp_s: Optional[str] = None
        if j < n and s[j] == "x":
            has_x = True
            i = j + 1
            if i < n and s[i] == "^":
                e0 = i + 1
                e1 = e0
                while e1 < n and s[e1].isdigit():
                    e1 += 1
                if e1 > e0:
                    exp_s = s[e0:e1]
                    i = e1
        elif i == start:
            i += 1
            continue
        if coeff_s in ("+", "-") and not has_x:
            continue
        if coeff_s or has_x:
            out.append((coeff_s, has_x, exp_s))
    return out


def _scan_flat_brackets(text: str, *, include_delims: bool = False) -> List[str]:
    """Zero-regex scanner for non-nested `[...]` bracket spans."""
    out: List[str] = []
    start = -1
    for i, ch in enumerate(text):
        if ch == "[":
            start = i
        elif ch == "]" and start >= 0:
            inner = text[start + 1 : i]
            if inner:
                out.append(text[start : i + 1] if include_delims else inner)
            start = -1
    return out


def _scan_nested_matrix(text: str) -> Optional[str]:
    """Zero-regex balanced-bracket scanner for the first nested `[[...]]` matrix literal."""
    n = len(text)
    for i in range(n):
        if text[i] == "[":
            j = i + 1
            while j < n and text[j].isspace():
                j += 1
            if j < n and text[j] == "[":
                depth = 0
                for k in range(i, n):
                    if text[k] == "[":
                        depth += 1
                    elif text[k] == "]":
                        depth -= 1
                        if depth == 0:
                            return text[i : k + 1]
    return None


def _scan_graph_edges(
    text: str,
    *,
    directed: bool,
    weighted: bool,
    allow_negative: bool = False,
) -> List[Tuple[str, ...]]:
    """Zero-regex tokenizer for `u -> v [: w]` or `u - v [: w]` edge lists."""
    def _is_id(c: str) -> bool:
        return c.isalnum() or c == "_"

    def _read_num(s: str, pos: int) -> Tuple[Optional[str], int]:
        ln = len(s)
        while pos < ln and s[pos].isspace():
            pos += 1
        st = pos
        if allow_negative and pos < ln and s[pos] == "-":
            pos += 1
        d0 = pos
        while pos < ln and s[pos].isdigit():
            pos += 1
        if pos == d0:
            return None, st
        if pos + 1 < ln and s[pos] == "." and s[pos + 1].isdigit():
            pos += 1
            while pos < ln and s[pos].isdigit():
                pos += 1
        return s[st:pos], pos

    out: List[Tuple[str, ...]] = []
    n = len(text)
    i = 0
    while i < n:
        if _is_id(text[i]):
            u_start = i
            while i < n and _is_id(text[i]):
                i += 1
            u = text[u_start:i]
            j = i
            while j < n and text[j].isspace():
                j += 1
            if directed:
                if j + 1 < n and text[j : j + 2] == "->":
                    j += 2
                else:
                    continue
            else:
                if j < n and text[j] in ("-", "–") and not (j + 1 < n and text[j + 1] == ">"):
                    j += 1
                else:
                    continue
            while j < n and text[j].isspace():
                j += 1
            v_start = j
            while j < n and _is_id(text[j]):
                j += 1
            if j == v_start:
                continue
            v = text[v_start:j]
            if weighted:
                k = j
                while k < n and text[k].isspace():
                    k += 1
                if k < n and text[k] in (":", "="):
                    num_s, k_end = _read_num(text, k + 1)
                    if num_s is not None:
                        out.append((u, v, num_s))
                        i = k_end
                        continue
            else:
                out.append((u, v))
                i = j
        else:
            i += 1
    return out


def solve_discrete_math_algorithms(text: str) -> Any:
    """Zero-shot recursive-descent math/LaTeX parser + exact CAS evaluator.

    Handles arbitrary unseen congruences (CRT), linear equations (`a*x + b = c`),
    and exact arithmetic/symbolic expressions without any prior examples or weights.
    """
    import math
    from fractions import Fraction

    # 0. Exact symbolic differentiation of polynomials/monomials (zero-regex; full-expression check!)
    _diff_end = _find_phrase_end(text, ("derivative of", "differentiate", "d/dx"))
    if _diff_end >= 0 and " at " not in text.lower():
        _dj = _skip_ws(text, _diff_end)
        if _dj < len(text) and text[_dj] == "(":
            _dj += 1
        _dk = _dj
        while _dk < len(text) and text[_dk] in "0123456789xX^*+- \t":
            _dk += 1
        _tail_d = text[_dk:].strip().lower()
        for _wsep in ("with respect to", "wrt"):
            if _tail_d.startswith(_wsep):
                _tail_d = ""
                break
        _tail_ok = _tail_d.rstrip(")?.!, ") == ""
        expr_raw = text[_dj:_dk].replace(" ", "").replace("\t", "").replace("X", "x").replace("**", "^").rstrip(")?.,")
        deriv_terms: List[str] = []
        if _tail_ok and expr_raw:
            for coeff_s, has_x, exp_s in _parse_poly_x_terms(expr_raw):
                if not has_x:
                    continue
                c = 1 if coeff_s in ("", "+") else (-1 if coeff_s == "-" else int(coeff_s))
                e = int(exp_s) if exp_s else 1
                nc, ne = c * e, e - 1
                if nc == 0:
                    continue
                sign = "+" if (nc > 0 and deriv_terms) else ""
                if ne == 0:
                    deriv_terms.append(f"{sign}{nc}")
                elif ne == 1:
                    deriv_terms.append(f"{sign}{nc}x")
                else:
                    deriv_terms.append(f"{sign}{nc}x^{ne}")
        if deriv_terms:
            return "".join(deriv_terms)

    # 0b. Exact symbolic polynomial integration (zero-regex, indefinite & definite over Fraction)
    _t_int = text.strip().rstrip("?.")
    _int_end = _find_phrase_end(_t_int, ("integral of", "integrate"))
    if _int_end >= 0:
        _ir = _t_int[_int_end:].strip()
        if _ir.lower().endswith(" dx"):
            _ir = _ir[:-3].strip()
        lo_i: Optional[int] = None
        hi_i: Optional[int] = None
        _fi_int = _ir.lower().find(" from ")
        if _fi_int > 0:
            _bounds = _ir[_fi_int + 6 :].strip()
            _lo_r = _scan_int_at(_bounds, 0, signed=True)
            if _lo_r is not None:
                _bj = _skip_ws(_bounds.lower(), _lo_r[1])
                if _bounds.lower().startswith("to", _bj) and (_bj + 2 >= len(_bounds) or not _is_word_ch(_bounds[_bj + 2])):
                    _hi_r = _scan_int_at(_bounds, _bj + 2, signed=True)
                    if _hi_r is not None and not _bounds[_hi_r[1] :].strip():
                        lo_i, hi_i = _lo_r[0], _hi_r[0]
                        _ir = _ir[:_fi_int].strip()
        if _ir and all(ch in "0123456789xX^*+- \t" for ch in _ir):
            expr_raw = _ir.replace(" ", "").replace("\t", "").replace("X", "x").replace("**", "^")
            anti: List[Tuple[Fraction, int]] = []
            for coeff_s, has_x, exp_s in _parse_poly_x_terms(expr_raw):
                c = Fraction(1 if coeff_s in ("", "+") else (-1 if coeff_s == "-" else int(coeff_s)))
                e = (int(exp_s) if exp_s else 1) if has_x else 0
                anti.append((c / (e + 1), e + 1))
            if anti:
                if lo_i is not None and hi_i is not None:
                    lo, hi = Fraction(lo_i), Fraction(hi_i)
                    val = sum(c * (hi**e - lo**e) for c, e in anti)
                    return int(val) if val.denominator == 1 else val
                parts: List[str] = []
                for c, e in anti:
                    if c == 0:
                        continue
                    sign = "+" if (c > 0 and parts) else ""
                    c_str = "" if c == 1 else ("-" if c == -1 else str(c))
                    parts.append(f"{sign}{c_str}x" if e == 1 else f"{sign}{c_str}x^{e}")
                return "".join(parts)

    # 0c. Exact zero-weight dimensional / unit conversion over Fraction (zero-regex)
    _unit_scales: Dict[str, Tuple[str, Fraction]] = {
        "m": ("len", Fraction(1)), "meter": ("len", Fraction(1)),
        "km": ("len", Fraction(1000)), "kilometer": ("len", Fraction(1000)),
        "cm": ("len", Fraction(1, 100)), "mm": ("len", Fraction(1, 1000)),
        "mile": ("len", Fraction(1609344, 1000)), "ft": ("len", Fraction(3048, 10000)),
        "s": ("time", Fraction(1)), "sec": ("time", Fraction(1)), "second": ("time", Fraction(1)),
        "min": ("time", Fraction(60)), "minute": ("time", Fraction(60)),
        "h": ("time", Fraction(3600)), "hr": ("time", Fraction(3600)), "hour": ("time", Fraction(3600)),
        "m/s": ("vel", Fraction(1)), "km/h": ("vel", Fraction(1000, 3600)), "kph": ("vel", Fraction(1000, 3600)),
        "g": ("mass", Fraction(1)), "kg": ("mass", Fraction(1000)), "mg": ("mass", Fraction(1, 1000)),
    }
    _ts_u = text.strip()
    for _ui in range(len(_ts_u)):
        if _ts_u[_ui].isdigit() or (_ts_u[_ui] == "-" and _ui + 1 < len(_ts_u) and _ts_u[_ui + 1].isdigit()):
            if _ui > 0 and (_ts_u[_ui - 1].isalnum() or _ts_u[_ui - 1] == "."):
                continue
            _nu = _scan_num_str_at(_ts_u, _ui, signed=True)
            if _nu is None:
                continue
            _uj = _skip_ws(_ts_u, _nu[1])
            _uk = _uj
            while _uk < len(_ts_u) and (_ts_u[_uk].isalpha() or _ts_u[_uk] == "/"):
                _uk += 1
            if _uk == _uj:
                continue
            _uf_raw = _ts_u[_uj:_uk].lower()
            _u_sep = _skip_ws(_ts_u, _uk)
            if _ts_u.lower().startswith(("to ", "in "), _u_sep) and _u_sep > _uk:
                _ut0 = _skip_ws(_ts_u, _u_sep + 2)
                _ut1 = _ut0
                while _ut1 < len(_ts_u) and (_ts_u[_ut1].isalpha() or _ts_u[_ut1] == "/"):
                    _ut1 += 1
                if _ut1 > _ut0:
                    _ut_raw = _ts_u[_ut0:_ut1].lower()
                    u_from = _uf_raw.rstrip("s") if _uf_raw not in ("m/s", "ms", "s") else _uf_raw
                    u_to = _ut_raw.rstrip("s") if _ut_raw not in ("m/s", "ms", "s") else _ut_raw
                    if u_from in _unit_scales and u_to in _unit_scales and _unit_scales[u_from][0] == _unit_scales[u_to][0]:
                        res_u = Fraction(_nu[0]) * _unit_scales[u_from][1] / _unit_scales[u_to][1]
                        return int(res_u) if res_u.denominator == 1 else res_u

    # 0d. Exact zero-weight Boolean SAT solver (zero-regex)
    _sat_t = text.strip()
    _sat_l = _sat_t.lower()
    _sat_end = -1
    for _skw in ("satisfiable", "satisfy", "sat"):
        _si = _find_word(_sat_l, _skw)
        if _si >= 0:
            _sat_end = _si + len(_skw)
            break
    if _sat_end >= 0:
        formula = _sat_t[_sat_end:].lstrip(": \t").rstrip("?.").replace("&&", " and ").replace("||", " or ").replace("!", " not ")
        # Replace single-token implications `A -> B` with `(not A or B)` without regex
        while "->" in formula:
            _ar = formula.find("->")
            _l1 = _ar
            while _l1 > 0 and formula[_l1 - 1].isspace():
                _l1 -= 1
            _l0 = _l1
            while _l0 > 0 and _is_word_ch(formula[_l0 - 1]):
                _l0 -= 1
            _r0 = _skip_ws(formula, _ar + 2)
            _r1 = _r0
            while _r1 < len(formula) and _is_word_ch(formula[_r1]):
                _r1 += 1
            if _l1 > _l0 and _r1 > _r0 and (formula[_l0].isalpha() or formula[_l0] == "_") and (formula[_r0].isalpha() or formula[_r0] == "_"):
                formula = formula[:_l0] + f"(not {formula[_l0:_l1]} or {formula[_r0:_r1]})" + formula[_r1:]
            else:
                break
        kw = {"and", "or", "not", "True", "False", "true", "false"}
        _vars_set: Set[str] = set()
        _vi_s = 0
        while _vi_s < len(formula):
            if formula[_vi_s].isalpha() or formula[_vi_s] == "_":
                _vj_s = _vi_s + 1
                while _vj_s < len(formula) and _is_word_ch(formula[_vj_s]):
                    _vj_s += 1
                tok_s = formula[_vi_s:_vj_s]
                if tok_s not in kw:
                    _vars_set.add(tok_s)
                _vi_s = _vj_s
            else:
                _vi_s += 1
        vars_sat = sorted(_vars_set)
        if 1 <= len(vars_sat) <= 12:
            try:
                tree = ast.parse(formula, mode="eval")
                safe = all(
                    isinstance(n, (ast.Expression, ast.BoolOp, ast.UnaryOp, ast.And, ast.Or, ast.Not, ast.Name, ast.Load, ast.Constant))
                    for n in ast.walk(tree)
                )
            except SyntaxError:
                safe = False
            if safe:
                code_obj = compile(tree, "<sat>", "eval")
                for mask in range(1 << len(vars_sat)):
                    env = {v: bool((mask >> i) & 1) for i, v in enumerate(vars_sat)}
                    if eval(code_obj, {"__builtins__": {}}, env):
                        return env
                return "UNSAT"

    # 0e. Exact zero-weight Dijkstra shortest-path solver (zero-regex)
    _sp_pair = _scan_from_to(text, ("shortest path from",))
    if _sp_pair is not None:
        import heapq

        src, dst = _sp_pair
        edges = _scan_graph_edges(text, directed=True, weighted=True)
        if edges:
            adj: Dict[str, List[Tuple[str, Fraction]]] = {}
            for u, v, w in edges:
                adj.setdefault(u, []).append((v, Fraction(w)))
            pq: List[Tuple[Fraction, str, List[str]]] = [(Fraction(0), src, [src])]
            best: Dict[str, Fraction] = {}
            while pq:
                d, u, path = heapq.heappop(pq)
                if u == dst:
                    return {"distance": int(d) if d.denominator == 1 else d, "path": path}
                if u in best:
                    continue
                best[u] = d
                for v, w in adj.get(u, []):
                    if v not in best:
                        heapq.heappush(pq, (d + w, v, path + [v]))
            return None

    # 0f. Exact zero-weight number-theory engine (zero-regex)
    _inv_r = _scan_int_after(text, ("modular inverse of",), signed=True)
    if _inv_r is not None:
        _inv_m = _scan_mod_after(text, _inv_r[1])
        if _inv_m is not None:
            return pow(_inv_r[0], -1, _inv_m[0])
    # `<int> (^|**) <int> mod[ulo] <int>`
    for _pi_t in range(len(text)):
        if text[_pi_t].isdigit() and (_pi_t == 0 or not text[_pi_t - 1].isdigit()):
            _pa = _scan_int_at(text, _pi_t, signed=False)
            if _pa is not None:
                _op_i = _skip_ws(text, _pa[1])
                _op_len = 2 if text.startswith("**", _op_i) else (1 if text.startswith("^", _op_i) else 0)
                if _op_len:
                    _pb = _scan_int_at(text, _op_i + _op_len, signed=False)
                    if _pb is not None:
                        _pm = _scan_mod_after(text, _pb[1])
                        if _pm is not None:
                            return pow(_pa[0], _pb[0], _pm[0])
    _pf_r = _scan_int_after(text, ("prime factorization of", "prime factors of", "prime factor of"))
    if _pf_r is not None:
        n = _pf_r[0]
        facs: List[int] = []
        d = 2
        while d * d <= n:
            while n % d == 0:
                facs.append(d)
                n //= d
            d += 1 if d == 2 else 2
        if n > 1:
            facs.append(n)
        return facs
    _phi_end = _find_phrase_end(text, ("euler's totient of", "euler totient of", "phi of", "euler's totient", "euler totient", "phi"))
    if _phi_end >= 0:
        _pj = _skip_ws(text, _phi_end)
        if _pj < len(text) and text[_pj] == "(":
            _phi_r = _scan_int_at(text, _pj + 1, signed=False)
        elif text[:_phi_end].lower().endswith("of"):
            _phi_r = _scan_int_at(text, _pj, signed=False)
        else:
            _phi_r = None
        if _phi_r is not None:
            n = _phi_r[0]
            res_phi = n
            d = 2
            tmp = n
            while d * d <= tmp:
                if tmp % d == 0:
                    while tmp % d == 0:
                        tmp //= d
                    res_phi -= res_phi // d
                d += 1 if d == 2 else 2
            if tmp > 1:
                res_phi -= res_phi // tmp
            return res_phi

    # 0g. Exact zero-weight arbitrary N x N matrix algebra (zero-regex)
    if any(k in text.lower() for k in ("determinant", "inverse of [[", "multiply [[")):
        mats_raw = _scan_all_nested_matrices(text)
        if mats_raw:
            def _parse_mat(s: str) -> List[List[Fraction]]:
                raw = ast.literal_eval(s)
                return [[Fraction(x) for x in row] for row in raw]

            def _fmt(v: Fraction) -> Any:
                return int(v) if v.denominator == 1 else v

            if "determinant" in text.lower():
                M = _parse_mat(mats_raw[0])
                n = len(M)
                if n > 0 and all(len(r) == n for r in M):
                    A = [row[:] for row in M]
                    det = Fraction(1)
                    for col in range(n):
                        piv = next((r for r in range(col, n) if A[r][col] != 0), None)
                        if piv is None:
                            return 0
                        if piv != col:
                            A[col], A[piv] = A[piv], A[col]
                            det = -det
                        det *= A[col][col]
                        for r in range(col + 1, n):
                            if A[r][col] != 0:
                                f = A[r][col] / A[col][col]
                                A[r] = [A[r][c] - f * A[col][c] for c in range(n)]
                    return _fmt(det)
            elif "multiply" in text.lower() and len(mats_raw) >= 2:
                A, B = _parse_mat(mats_raw[0]), _parse_mat(mats_raw[1])
                if A and B and len(A[0]) == len(B):
                    m, k, p = len(A), len(B), len(B[0])
                    return [
                        [_fmt(sum(A[i][t] * B[t][j] for t in range(k))) for j in range(p)]
                        for i in range(m)
                    ]
            elif "inverse" in text.lower():
                M = _parse_mat(mats_raw[0])
                n = len(M)
                if n > 0 and all(len(r) == n for r in M):
                    aug = [M[i][:] + [Fraction(1 if i == j else 0) for j in range(n)] for i in range(n)]
                    for col in range(n):
                        piv = next((r for r in range(col, n) if aug[r][col] != 0), None)
                        if piv is None:
                            return None
                        aug[col], aug[piv] = aug[piv], aug[col]
                        pv = aug[col][col]
                        aug[col] = [x / pv for x in aug[col]]
                        for r in range(n):
                            if r != col and aug[r][col] != 0:
                                f = aug[r][col]
                                aug[r] = [aug[r][c] - f * aug[col][c] for c in range(2 * n)]
                    return [[_fmt(aug[i][n + j]) for j in range(n)] for i in range(n)]

    # 0h. Exact zero-weight statistics & probability over Fraction (zero-regex)
    _low_st = text.lower()
    _op_s: Optional[str] = None
    _op_pos = -1
    for _sw in ("mean", "average", "median", "variance"):
        _si_w = _find_word(_low_st, _sw)
        if _si_w >= 0 and (_op_pos < 0 or _si_w < _op_pos):
            _op_pos = _si_w
            _op_s = _sw
    if _op_s is not None:
        _st_br = _scan_flat_brackets(text[_op_pos:], include_delims=False)
        if _st_br:
            nums = [Fraction(x.strip()) for x in _st_br[0].split(",") if x.strip()]
            if nums:
                def _f(v: Fraction) -> Any:
                    return int(v) if v.denominator == 1 else v

                if _op_s in ("mean", "average"):
                    return _f(sum(nums) / len(nums))
                if _op_s == "median":
                    s_nums = sorted(nums)
                    mid = len(s_nums) // 2
                    med = s_nums[mid] if len(s_nums) % 2 == 1 else (s_nums[mid - 1] + s_nums[mid]) / 2
                    return _f(med)
                if _op_s == "variance":
                    mu = sum(nums) / len(nums)
                    return _f(sum((x - mu) ** 2 for x in nums) / len(nums))

    # 0i. Exact zero-weight sequences, series & combinatorics (zero-regex)
    for _fw in ("fibonacci", "fib"):
        _fi_f = _find_word(_low_st, _fw)
        if _fi_f >= 0:
            _fj = _skip_ws(text, _fi_f + len(_fw))
            if _fj < len(text) and text[_fj] == "(":
                _fj += 1
            _fr = _scan_int_at(text, _fj, signed=False)
            if _fr is not None:
                a_f, b_f = 0, 1
                for _ in range(_fr[0]):
                    a_f, b_f = b_f, a_f + b_f
                return a_f
    for _pi_k in range(len(text)):
        if text[_pi_k] == "P" and (_pi_k == 0 or not _is_word_ch(text[_pi_k - 1])) and _pi_k + 1 < len(text) and text[_pi_k + 1] == "(":
            _pn = _scan_int_at(text, _pi_k + 2, signed=False)
            if _pn is not None:
                _pc = _skip_ws(text, _pn[1])
                if _pc < len(text) and text[_pc] == ",":
                    _pk = _scan_int_at(text, _pc + 1, signed=False)
                    if _pk is not None:
                        _pcl = _skip_ws(text, _pk[1])
                        if _pcl < len(text) and text[_pcl] == ")":
                            return math.perm(_pn[0], _pk[0])
    for _ci_k in range(len(text)):
        if text[_ci_k] in ("C", "c") and (_ci_k == 0 or not _is_word_ch(text[_ci_k - 1])) and _ci_k + 1 < len(text) and text[_ci_k + 1] == "(":
            _cn = _scan_int_at(text, _ci_k + 2, signed=False)
            if _cn is not None:
                _cc = _skip_ws(text, _cn[1])
                if _cc < len(text) and text[_cc] == ",":
                    _ck = _scan_int_at(text, _cc + 1, signed=False)
                    if _ck is not None:
                        _ccl = _skip_ws(text, _ck[1])
                        if _ccl < len(text) and text[_ccl] == ")":
                            return math.comb(_cn[0], _ck[0])
    _ch_i = _find_word(_low_st, "choose")
    if _ch_i > 0:
        _cl1 = _ch_i
        while _cl1 > 0 and text[_cl1 - 1].isspace():
            _cl1 -= 1
        _cl0 = _cl1
        while _cl0 > 0 and text[_cl0 - 1].isdigit():
            _cl0 -= 1
        _cr = _scan_int_at(text, _ch_i + 6, signed=False)
        if _cl1 > _cl0 and _cr is not None and (_cl0 == 0 or not _is_word_ch(text[_cl0 - 1])):
            return math.comb(int(text[_cl0:_cl1]), _cr[0])

    def _scan_kv_int(seg: str, key: str, start: int = 0, *, signed: bool = True) -> Optional[Tuple[int, int]]:
        sl = seg.lower()
        p = start
        while True:
            ki = sl.find(key, p)
            if ki < 0:
                return None
            ej = _skip_ws(sl, ki + len(key))
            if ej < len(sl) and sl[ej] == "=":
                r = _scan_int_at(seg, ej + 1, signed=signed)
                if r is not None:
                    return r
            p = ki + 1

    _ar_end = _find_phrase_end(text, ("arithmetic series",))
    if _ar_end >= 0:
        _ra = _scan_kv_int(text, "a", _ar_end, signed=True)
        _rd = _scan_kv_int(text, "d", _ra[1], signed=True) if _ra else None
        _rn = _scan_kv_int(text, "n", _rd[1], signed=False) if _rd else None
        if _ra and _rd and _rn:
            a0, d0, n0 = Fraction(_ra[0]), Fraction(_rd[0]), _rn[0]
            s_a = n0 * (2 * a0 + (n0 - 1) * d0) / 2
            return int(s_a) if s_a.denominator == 1 else s_a
    _ge_end = _find_phrase_end(text, ("geometric series",))
    if _ge_end >= 0:
        _ra = _scan_kv_int(text, "a", _ge_end, signed=True)
        _rr = _scan_kv_int(text, "r", _ra[1], signed=True) if _ra else None
        _rn = _scan_kv_int(text, "n", _rr[1], signed=False) if _rr else None
        if _ra and _rr and _rn:
            a0, r0, n0 = Fraction(_ra[0]), Fraction(_rr[0]), _rn[0]
            s_g = a0 * n0 if r0 == 1 else a0 * (r0**n0 - 1) / (r0 - 1)
            return int(s_g) if s_g.denominator == 1 else s_g

    # 0j. Exact zero-weight arbitrary-radix base conversion (zero-regex)
    _cv_end = _find_phrase_end(text, ("convert",))
    if _cv_end >= 0:
        _raw_tok = _scan_ident_at(text, _cv_end)
        if _raw_tok is not None and _raw_tok[0].isalnum():
            _fb_end = _find_phrase_end(text, ("from base",), _raw_tok[1])
            if _fb_end >= 0:
                _bf_r = _scan_int_at(text, _fb_end, signed=False)
                if _bf_r is not None:
                    _tb_end = _find_phrase_end(text, ("to base",), _bf_r[1])
                    if _tb_end >= 0:
                        _bt_r = _scan_int_at(text, _tb_end, signed=False)
                        if _bt_r is not None:
                            digits = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                            raw_num, b_from, b_to = _raw_tok[0].upper(), _bf_r[0], _bt_r[0]
                            if 2 <= b_from <= 36 and 2 <= b_to <= 36:
                                val_int = int(raw_num, b_from)
                                if b_to == 10:
                                    return val_int
                                if val_int == 0:
                                    return "0"
                                out_d: List[str] = []
                                tmp_v = val_int
                                while tmp_v > 0:
                                    tmp_v, rem = divmod(tmp_v, b_to)
                                    out_d.append(digits[rem])
                                return "".join(reversed(out_d))

    # 0k. Exact zero-weight set theory engine (zero-regex)
    sets_raw = _scan_braces(text)
    if len(sets_raw) >= 2 and any(k in text.lower() for k in ("union", "intersection", "difference", "subset")):
        def _parse_set(s: str) -> set[Any]:
            return {ast.literal_eval(tok.strip()) for tok in s.split(",") if tok.strip()}

        s1, s2 = _parse_set(sets_raw[0]), _parse_set(sets_raw[1])
        low_s = text.lower()
        if "symmetric difference" in low_s:
            return sorted(s1 ^ s2)
        if "difference" in low_s:
            return sorted(s1 - s2)
        if "intersection" in low_s:
            return sorted(s1 & s2)
        if "union" in low_s:
            return sorted(s1 | s2)
        if "subset" in low_s:
            return s1 <= s2

    # 0l. Exact zero-weight vector & geometry engine (dot product, cross product, manhattan/euclidean distance):
    low_v = text.lower()
    if any(k in low_v for k in ("dot product", "cross product", "manhattan distance", "euclidean distance")):
        vecs_raw = _scan_flat_brackets(text, include_delims=False)
        if len(vecs_raw) >= 2:
            v1 = [Fraction(x.strip()) for x in vecs_raw[0].split(",") if x.strip()]
            v2 = [Fraction(x.strip()) for x in vecs_raw[1].split(",") if x.strip()]
            def _fv(v: Fraction) -> Any:
                return int(v) if v.denominator == 1 else v

            if len(v1) == len(v2) and v1:
                if "dot product" in low_v:
                    return _fv(sum(a * b for a, b in zip(v1, v2)))
                if "cross product" in low_v and len(v1) == 3:
                    return [
                        _fv(v1[1] * v2[2] - v1[2] * v2[1]),
                        _fv(v1[2] * v2[0] - v1[0] * v2[2]),
                        _fv(v1[0] * v2[1] - v1[1] * v2[0]),
                    ]
                if "manhattan distance" in low_v:
                    return _fv(sum(abs(a - b) for a, b in zip(v1, v2)))
                if "euclidean distance" in low_v:
                    sq = sum((a - b) ** 2 for a, b in zip(v1, v2))
                    num_r = math.isqrt(sq.numerator)
                    den_r = math.isqrt(sq.denominator)
                    if num_r * num_r == sq.numerator and den_r * den_r == sq.denominator:
                        return _fv(Fraction(num_r, den_r))
                    return math.sqrt(float(sq))

    # 0m. Exact zero-weight arbitrary-degree polynomial rational root solver (Rational Root Theorem + synthetic division):
    # e.g. "Solve x^3 - 6x^2 + 11x - 6 = 0" -> [1, 2, 3]; "Find the sum/product of the roots of x^2 - 7x + 10 = 0" -> 7 / 10
    if "=" in text and ("x^" in text.replace(" ", "").replace("**", "^")):
        from canonical.runtime._zw_accel import is_signed_int

        eq_p = text.strip().rstrip("?.")
        el_p = eq_p.lower()
        agg_mode = None
        for apfx, amode in (
            ("find the sum of the roots of ", "sum"),
            ("sum of the roots of ", "sum"),
            ("find the product of the roots of ", "prod"),
            ("product of the roots of ", "prod"),
        ):
            if el_p.startswith(apfx):
                agg_mode = amode
                eq_p = eq_p[len(apfx) :].strip()
                break
        if agg_mode is None:
            for spfx in ("find roots of ", "find root of ", "roots of ", "root of ", "solve "):
                if el_p.startswith(spfx):
                    eq_p = eq_p[len(spfx) :].strip()
                    break
        if eq_p.count("=") == 1:
            lhs_p, rhs_p = [s.replace(" ", "").replace("**", "^") for s in eq_p.split("=")]
            min_deg = 2 if agg_mode is not None else 3
            if is_signed_int(rhs_p) and any(f"x^{d}" in lhs_p for d in ("23456789" if min_deg == 2 else "3456789")):
                coeffs_map: Dict[int, int] = {}
                for c_s, vp, e_s in _parse_poly_x_terms(lhs_p):
                    c_i = 1 if c_s in ("", "+") else (-1 if c_s == "-" else int(c_s))
                    e_i = (int(e_s) if e_s else 1) if vp else 0
                    coeffs_map[e_i] = coeffs_map.get(e_i, 0) + c_i
                coeffs_map[0] = coeffs_map.get(0, 0) - int(rhs_p)
                deg = max((e for e, v in coeffs_map.items() if v != 0), default=0)
                if deg >= min_deg:
                    a_lead = Fraction(coeffs_map.get(deg, 0))
                    if agg_mode == "sum" and a_lead != 0:
                        vs = -Fraction(coeffs_map.get(deg - 1, 0), a_lead)
                        return int(vs) if vs.denominator == 1 else vs
                    if agg_mode == "prod" and a_lead != 0:
                        vp = ((-1) ** deg) * Fraction(coeffs_map.get(0, 0), a_lead)
                        return int(vp) if vp.denominator == 1 else vp
                    poly = [Fraction(coeffs_map.get(deg - i, 0)) for i in range(deg + 1)]
                    roots_found: List[Any] = []
                    def _divisors(n: int) -> List[int]:
                        n = abs(n)
                        if n == 0:
                            return [1]
                        ds = []
                        for d in range(1, math.isqrt(n) + 1):
                            if n % d == 0:
                                ds.append(d)
                                if d != n // d:
                                    ds.append(n // d)
                        return ds

                    while len(poly) > 1 and poly[-1] == 0:
                        roots_found.append(0)
                        poly.pop()
                    changed = True
                    while changed and len(poly) > 1:
                        changed = False
                        p_divs = _divisors(int(poly[-1].numerator))
                        q_divs = _divisors(int(poly[0].numerator))
                        cands = sorted({Fraction(s * p, q) for p in p_divs for q in q_divs for s in (1, -1)})
                        for r in cands:
                            val = Fraction(0)
                            for c_val in poly:
                                val = val * r + c_val
                            if val == 0:
                                roots_found.append(int(r) if r.denominator == 1 else r)
                                new_poly = [poly[0]]
                                for c_val in poly[1:-1]:
                                    new_poly.append(new_poly[-1] * r + c_val)
                                poly = new_poly
                                changed = True
                                break
                    if roots_found:
                        return sorted(roots_found)

    # 0n. Exact zero-weight 2D Dynamic Programming string engine (Levenshtein edit distance & LCS):
    low_dp = text.lower()
    if any(k in low_dp for k in ("edit distance", "levenshtein", "longest common subsequence")):
        qs = _scan_quoted(text)
        if len(qs) >= 2:
            a_s, b_s = qs[0], qs[1]
            m_dp, n_dp = len(a_s), len(b_s)
            if "longest common subsequence" in low_dp:
                dp = [[""] * (n_dp + 1) for _ in range(m_dp + 1)]
                for i in range(m_dp - 1, -1, -1):
                    for j in range(n_dp - 1, -1, -1):
                        if a_s[i] == b_s[j]:
                            dp[i][j] = a_s[i] + dp[i + 1][j + 1]
                        else:
                            dp[i][j] = dp[i + 1][j] if len(dp[i + 1][j]) >= len(dp[i][j + 1]) else dp[i][j + 1]
                return dp[0][0]
            else:
                dp_i = [[0] * (n_dp + 1) for _ in range(m_dp + 1)]
                for i in range(m_dp + 1):
                    dp_i[i][0] = i
                for j in range(n_dp + 1):
                    dp_i[0][j] = j
                for i in range(1, m_dp + 1):
                    for j in range(1, n_dp + 1):
                        cost = 0 if a_s[i - 1] == b_s[j - 1] else 1
                        dp_i[i][j] = min(dp_i[i - 1][j] + 1, dp_i[i][j - 1] + 1, dp_i[i - 1][j - 1] + cost)
                return dp_i[m_dp][n_dp]

    # 0o. Exact zero-weight combinatorial DP optimizer (0/1 Knapsack & minimum coin change):
    low_opt = text.lower()
    if "knapsack" in low_opt:
        _cap_r = _scan_int_after(low_opt, ("capacity",))
        lists_k = _scan_flat_brackets(text, include_delims=False)
        if _cap_r is not None and len(lists_k) >= 2:
            cap = _cap_r[0]
            wts = [int(x.strip()) for x in lists_k[0].split(",") if x.strip()]
            vals = [int(x.strip()) for x in lists_k[1].split(",") if x.strip()]
            if len(wts) == len(vals):
                dp_k = [0] * (cap + 1)
                for w_i, v_i in zip(wts, vals):
                    for c_i in range(cap, w_i - 1, -1):
                        if dp_k[c_i - w_i] + v_i > dp_k[c_i]:
                            dp_k[c_i] = dp_k[c_i - w_i] + v_i
                return dp_k[cap]
    if "min coins" in low_opt or "minimum coins" in low_opt:
        _tgt_r = _scan_int_after(low_opt, ("for", "amount"))
        lists_c = _scan_flat_brackets(text, include_delims=False)
        if _tgt_r is not None and lists_c:
            amt = _tgt_r[0]
            coins = [int(x.strip()) for x in lists_c[0].split(",") if x.strip() and int(x.strip()) > 0]
            inf = amt + 1
            dp_c = [0] + [inf] * amt
            for a_i in range(1, amt + 1):
                for cn in coins:
                    if cn <= a_i and dp_c[a_i - cn] + 1 < dp_c[a_i]:
                        dp_c[a_i] = dp_c[a_i - cn] + 1
            return -1 if dp_c[amt] == inf else dp_c[amt]

    # 0p. Exact zero-weight DAG topological sort & cycle detection (Kahn's algorithm, lexicographical):
    if "topological sort" in text.lower():
        import heapq

        dag_edges = _scan_graph_edges(text, directed=True, weighted=False)
        if dag_edges:
            nodes_dag: set[str] = set()
            adj_dag: Dict[str, List[str]] = {}
            indeg: Dict[str, int] = {}
            for u, v in dag_edges:
                nodes_dag.add(u)
                nodes_dag.add(v)
                adj_dag.setdefault(u, []).append(v)
                indeg[v] = indeg.get(v, 0) + 1
            for n_d in nodes_dag:
                indeg.setdefault(n_d, 0)
            q_dag = [n_d for n_d in nodes_dag if indeg[n_d] == 0]
            heapq.heapify(q_dag)
            order: List[str] = []
            while q_dag:
                u = heapq.heappop(q_dag)
                order.append(u)
                for v in adj_dag.get(u, []):
                    indeg[v] -= 1
                    if indeg[v] == 0:
                        heapq.heappush(q_dag, v)
            return order if len(order) == len(nodes_dag) else "CYCLE"

    # 0q. Exact zero-weight Minimum Spanning Tree (Kruskal's algorithm + Union-Find) over Fraction weights:
    if "minimum spanning tree" in text.lower() or _has_word(text.lower(), "mst"):
        mst_edges_raw = _scan_graph_edges(text, directed=False, weighted=True)
        if mst_edges_raw:
            parent: Dict[str, str] = {}
            def _find(x: str) -> str:
                while parent.setdefault(x, x) != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x

            weighted = sorted((Fraction(w), u, v) for u, v, w in mst_edges_raw)
            total_w = Fraction(0)
            chosen: List[List[str]] = []
            for w, u, v in weighted:
                ru, rv = _find(u), _find(v)
                if ru != rv:
                    parent[ru] = rv
                    total_w += w
                    chosen.append([u, v])
            return {
                "weight": int(total_w) if total_w.denominator == 1 else total_w,
                "edges": chosen,
            }

    # 0r. Exact zero-weight Maximum Flow solver (zero-regex)
    _mf_pair = _scan_from_to(text, ("maximum flow from", "max flow from"))
    if _mf_pair is not None:
        from collections import deque

        src_f, dst_f = _mf_pair
        f_edges = _scan_graph_edges(text, directed=True, weighted=True)
        if f_edges:
            cap_f: Dict[str, Dict[str, Fraction]] = {}
            for u, v, w in f_edges:
                cap_f.setdefault(u, {})[v] = cap_f.get(u, {}).get(v, Fraction(0)) + Fraction(w)
                cap_f.setdefault(v, {}).setdefault(u, Fraction(0))
            total_flow = Fraction(0)
            while True:
                parent_f: Dict[str, Optional[str]] = {src_f: None}
                q_f = deque([src_f])
                while q_f and dst_f not in parent_f:
                    u = q_f.popleft()
                    for v, c_rem in cap_f.get(u, {}).items():
                        if v not in parent_f and c_rem > 0:
                            parent_f[v] = u
                            q_f.append(v)
                if dst_f not in parent_f:
                    break
                bottleneck = None
                cur = dst_f
                while cur != src_f:
                    prev = parent_f[cur]
                    assert prev is not None
                    rem = cap_f[prev][cur]
                    bottleneck = rem if bottleneck is None else min(bottleneck, rem)
                    cur = prev
                assert bottleneck is not None
                cur = dst_f
                while cur != src_f:
                    prev = parent_f[cur]
                    assert prev is not None
                    cap_f[prev][cur] -= bottleneck
                    cap_f[cur][prev] += bottleneck
                    cur = prev
                total_flow += bottleneck
            return int(total_flow) if total_flow.denominator == 1 else total_flow

    # 0s. Exact zero-weight interval algebra (merge intervals & maximum non-overlapping interval scheduling):
    low_iv = text.lower()
    if "interval" in low_iv and ("merge" in low_iv or "non-overlapping" in low_iv):
        iv_raw = _scan_nested_matrix(text)
        if iv_raw:
            ivs = [list(pair) for pair in ast.literal_eval(iv_raw)]
            if "merge" in low_iv:
                ivs.sort(key=lambda x: (x[0], x[1]))
                merged: List[List[Any]] = []
                for s_i, e_i in ivs:
                    if not merged or s_i > merged[-1][1]:
                        merged.append([s_i, e_i])
                    else:
                        merged[-1][1] = max(merged[-1][1], e_i)
                return merged
            else:
                ivs.sort(key=lambda x: (x[1], x[0]))
                cnt_iv, last_end = 0, None
                for s_i, e_i in ivs:
                    if last_end is None or s_i >= last_end:
                        cnt_iv += 1
                        last_end = e_i
                return cnt_iv

    # 0t. Exact zero-weight sequence optimization (O(N log N) Longest Increasing Subsequence & O(N) Kadane max subarray):
    low_seq = text.lower()
    if "longest increasing subsequence" in low_seq or "maximum subarray" in low_seq or "max subarray" in low_seq:
        arr_spans = _scan_flat_brackets(text, include_delims=False)
        if arr_spans:
            arr = [int(x.strip()) for x in arr_spans[0].split(",") if x.strip()]
            if arr:
                if "longest increasing subsequence" in low_seq:
                    import bisect

                    tails: List[int] = []
                    for x in arr:
                        idx = bisect.bisect_left(tails, x)
                        if idx == len(tails):
                            tails.append(x)
                        else:
                            tails[idx] = x
                    return len(tails)
                else:
                    best_s = cur_s = arr[0]
                    for x in arr[1:]:
                        cur_s = max(x, cur_s + x)
                        best_s = max(best_s, cur_s)
                    return best_s

    # 0u. Exact zero-weight 2D computational geometry (Andrew's Monotone Chain convex hull & Shoelace polygon area):
    low_geo = text.lower()
    if "convex hull" in low_geo or "polygon" in low_geo:
        pts_raw = _scan_paren_num_pairs(text)
        if len(pts_raw) >= 3:
            pts = [(Fraction(x), Fraction(y)) for x, y in pts_raw]
            def _fg(v: Fraction) -> Any:
                return int(v) if v.denominator == 1 else v

            if "convex hull" in low_geo:
                pts_s = sorted(set(pts))
                def _cross(o: Tuple[Fraction, Fraction], a: Tuple[Fraction, Fraction], b: Tuple[Fraction, Fraction]) -> Fraction:
                    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

                lower: List[Tuple[Fraction, Fraction]] = []
                for p in pts_s:
                    while len(lower) >= 2 and _cross(lower[-2], lower[-1], p) <= 0:
                        lower.pop()
                    lower.append(p)
                upper: List[Tuple[Fraction, Fraction]] = []
                for p in reversed(pts_s):
                    while len(upper) >= 2 and _cross(upper[-2], upper[-1], p) <= 0:
                        upper.pop()
                    upper.append(p)
                hull = lower[:-1] + upper[:-1]
                return [[_fg(x), _fg(y)] for x, y in hull]
            elif "area" in low_geo:
                n_p = len(pts)
                area2 = sum(pts[i][0] * pts[(i + 1) % n_p][1] - pts[(i + 1) % n_p][0] * pts[i][1] for i in range(n_p))
                return _fg(abs(area2) / 2)

    # 0v. Exact zero-weight Tarjan Strongly Connected Components (SCC) & Bipartite 2-Coloring:
    low_g2 = text.lower()
    if "strongly connected" in low_g2 or _has_word(low_g2, "scc"):
        scc_edges = _scan_graph_edges(text, directed=True, weighted=False)
        if scc_edges:
            adj_s: Dict[str, List[str]] = {}
            nodes_s: set[str] = set()
            for u, v in scc_edges:
                nodes_s.add(u)
                nodes_s.add(v)
                adj_s.setdefault(u, []).append(v)
            idx_cnt = 0
            indices: Dict[str, int] = {}
            lowlink: Dict[str, int] = {}
            stack_s: List[str] = []
            on_stack: set[str] = set()
            sccs: List[List[str]] = []

            def _strongconnect(v: str) -> None:
                nonlocal idx_cnt
                indices[v] = lowlink[v] = idx_cnt
                idx_cnt += 1
                stack_s.append(v)
                on_stack.add(v)
                for w in adj_s.get(v, []):
                    if w not in indices:
                        _strongconnect(w)
                        lowlink[v] = min(lowlink[v], lowlink[w])
                    elif w in on_stack:
                        lowlink[v] = min(lowlink[v], indices[w])
                if lowlink[v] == indices[v]:
                    comp: List[str] = []
                    while True:
                        w = stack_s.pop()
                        on_stack.remove(w)
                        comp.append(w)
                        if w == v:
                            break
                    sccs.append(sorted(comp))

            for n_s in sorted(nodes_s):
                if n_s not in indices:
                    _strongconnect(n_s)
            return sorted(sccs)
    if "bipartite" in low_g2 and "matching" not in low_g2:
        from collections import deque

        bp_edges = _scan_graph_edges(text, directed=False, weighted=False)
        if bp_edges:
            adj_b: Dict[str, List[str]] = {}
            for u, v in bp_edges:
                adj_b.setdefault(u, []).append(v)
                adj_b.setdefault(v, []).append(u)
            color: Dict[str, int] = {}
            for start_b in adj_b:
                if start_b in color:
                    continue
                color[start_b] = 0
                q_b = deque([start_b])
                while q_b:
                    u = q_b.popleft()
                    for v in adj_b[u]:
                        if v not in color:
                            color[v] = 1 - color[u]
                            q_b.append(v)
                        elif color[v] == color[u]:
                            return False
            return True

    # 0w. Exact zero-weight Bayesian inference over Fraction (zero-regex)
    if "bayes" in text.lower():
        _bc = "".join(text.lower().split())

        def _scan_prob(keys: Sequence[str]) -> Optional[str]:
            for k in keys:
                ki = _bc.find(k)
                if ki >= 0:
                    j = ki + len(k)
                    m = j
                    while m < len(_bc) and _bc[m] in "0123456789./":
                        m += 1
                    if m > j:
                        return _bc[j:m]
            return None

        _s_pa = _scan_prob(("p(a)=",))
        _s_pba = _scan_prob(("p(b|a)=",))
        _s_pbna = _scan_prob(("p(b|~a)=", "p(b|nota)=", "p(b|!a)="))
        if _s_pa and _s_pba and _s_pbna:
            pa = Fraction(_s_pa)
            pba = Fraction(_s_pba)
            pbna = Fraction(_s_pbna)
            denom = pba * pa + pbna * (1 - pa)
            if denom != 0:
                post = (pba * pa) / denom
                return int(post) if post.denominator == 1 else post

    # 0x. Exact zero-weight information theory engine (Shannon entropy & KL divergence in bits):
    low_it = text.lower()
    if "entropy" in low_it or "kl divergence" in low_it:
        lists_it = _scan_flat_brackets(text, include_delims=False)
        if lists_it:
            p_it = [float(Fraction(x.strip())) for x in lists_it[0].split(",") if x.strip()]
            if "kl divergence" in low_it and len(lists_it) >= 2:
                q_it = [float(Fraction(x.strip())) for x in lists_it[1].split(",") if x.strip()]
                if len(p_it) == len(q_it) and all(q > 0 for p, q in zip(p_it, q_it) if p > 0):
                    return round(sum(p * math.log2(p / q) for p, q in zip(p_it, q_it) if p > 0), 12)
            elif "entropy" in low_it and p_it:
                val_h = -sum(p * math.log2(p) for p in p_it if p > 0)
                return round(val_h, 12)

    # 0y. Exact zero-weight Ordinary Least Squares linear regression over Fraction (zero-regex)
    if "linear regression" in text.lower():
        lr_pts = _scan_paren_num_pairs(text)
        if len(lr_pts) >= 2:
            xs = [Fraction(x) for x, _ in lr_pts]
            ys = [Fraction(y) for _, y in lr_pts]
            n_lr = len(xs)
            mx = sum(xs) / n_lr
            my = sum(ys) / n_lr
            denom_lr = sum((x - mx) ** 2 for x in xs)
            if denom_lr != 0:
                slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom_lr
                intercept = my - slope * mx
                return {
                    "slope": int(slope) if slope.denominator == 1 else slope,
                    "intercept": int(intercept) if intercept.denominator == 1 else intercept,
                }

    # 0z. Exact zero-weight Baby-Step Giant-Step discrete logarithm (zero-regex)
    _dl_end = _find_phrase_end(text, ("discrete log",))
    if _dl_end >= 0:
        _dl_a = _scan_int_at(text, _dl_end, signed=False)
        if _dl_a is not None:
            _dj = _skip_ws(text, _dl_a[1])
            if _dj < len(text) and text[_dj] == "^":
                _dk = _skip_ws(text, _dj + 1)
                if _dk < len(text) and text[_dk].isalpha():
                    _deq = _skip_ws(text, _dk + 1)
                    _el = 2 if text.startswith("==", _deq) else (1 if _deq < len(text) and text[_deq] in "=≡" else 0)
                    if _el:
                        _dl_b = _scan_int_at(text, _deq + _el, signed=False)
                        _dl_m = _scan_mod_after(text, _dl_b[1]) if _dl_b else None
                        if _dl_b and _dl_m:
                            m_dl = _dl_m[0]
                            a_dl, b_dl = _dl_a[0] % m_dl, _dl_b[0] % m_dl
                            if m_dl > 1 and math.gcd(a_dl, m_dl) == 1:
                                n_bs = math.isqrt(m_dl) + 1
                                baby: Dict[int, int] = {}
                                cur_b = 1
                                for j in range(n_bs):
                                    baby.setdefault(cur_b, j)
                                    cur_b = (cur_b * a_dl) % m_dl
                                factor = pow(a_dl, -n_bs, m_dl)
                                gamma = b_dl
                                for i in range(n_bs + 1):
                                    if gamma in baby:
                                        return i * n_bs + baby[gamma]
                                    gamma = (gamma * factor) % m_dl
                                return None

    # 0aa. Exact zero-weight Extended Euclidean Algorithm & linear congruence (zero-regex)
    _eg_a = _scan_int_after(text, ("extended gcd of",), signed=True)
    if _eg_a is not None:
        _ej = _skip_ws(text, _eg_a[1])
        if text.lower().startswith("and", _ej) and (_ej + 3 >= len(text) or not _is_word_ch(text[_ej + 3])):
            _eg_b = _scan_int_at(text, _ej + 3, signed=True)
        elif _ej < len(text) and text[_ej] == ",":
            _eg_b = _scan_int_at(text, _ej + 1, signed=True)
        else:
            _eg_b = None
        if _eg_b is not None:
            a0, b0 = _eg_a[0], _eg_b[0]
            old_r, r = a0, b0
            old_s, s = 1, 0
            old_t, t = 0, 1
            while r != 0:
                q = old_r // r
                old_r, r = r, old_r - q * r
                old_s, s = s, old_s - q * s
                old_t, t = t, old_t - q * t
            return {"gcd": old_r, "x": old_s, "y": old_t}
    if _count_mod_tokens(text) == 1:
        for _li_c in range(len(text)):
            if text[_li_c].isdigit() or (text[_li_c] == "-" and _li_c + 1 < len(text) and text[_li_c + 1].isdigit()):
                if _li_c > 0 and text[_li_c - 1].isdigit():
                    continue
                _la = _scan_int_at(text, _li_c, signed=True)
                if _la is None:
                    continue
                _lj = _skip_ws(text, _la[1])
                if _lj < len(text) and text[_lj] == "*":
                    _lj = _skip_ws(text, _lj + 1)
                if _lj < len(text) and text[_lj].isalpha():
                    _leq = _skip_ws(text, _lj + 1)
                    _lel = 2 if text.startswith("==", _leq) else (1 if _leq < len(text) and text[_leq] in "=≡" else 0)
                    if _lel:
                        _lb = _scan_int_at(text, _leq + _lel, signed=True)
                        _lm = _scan_mod_after(text, _lb[1]) if _lb else None
                        if _lb and _lm:
                            a_lc, b_lc, m_lc = _la[0], _lb[0], _lm[0]
                            g_lc = math.gcd(a_lc, m_lc)
                            if b_lc % g_lc != 0:
                                return []
                            a1, b1, m1 = a_lc // g_lc, b_lc // g_lc, m_lc // g_lc
                            x0 = (b1 * pow(a1, -1, m1)) % m1
                            return sorted((x0 + k * m1) % m_lc for k in range(g_lc))

    # 0ab. Exact zero-weight All-Pairs Shortest Paths (Floyd-Warshall with negative edge weights & negative-cycle detection):
    if "all pairs shortest" in text.lower() or "floyd" in text.lower():
        fw_edges = _scan_graph_edges(text, directed=True, weighted=True, allow_negative=True)
        if fw_edges:
            nodes_fw = sorted({u for u, _, _ in fw_edges} | {v for _, v, _ in fw_edges})
            dist_fw: Dict[str, Dict[str, Optional[Fraction]]] = {
                u: {v: (Fraction(0) if u == v else None) for v in nodes_fw} for u in nodes_fw
            }
            for u, v, w in fw_edges:
                wf = Fraction(w)
                if dist_fw[u][v] is None or wf < dist_fw[u][v]:
                    dist_fw[u][v] = wf
            for k in nodes_fw:
                for i in nodes_fw:
                    dik = dist_fw[i][k]
                    if dik is None:
                        continue
                    for j in nodes_fw:
                        dkj = dist_fw[k][j]
                        if dkj is None:
                            continue
                        nd = dik + dkj
                        if dist_fw[i][j] is None or nd < dist_fw[i][j]:
                            dist_fw[i][j] = nd
            if any(dist_fw[u][u] is not None and dist_fw[u][u] < 0 for u in nodes_fw):
                return "NEGATIVE_CYCLE"
            return {
                u: {
                    v: (None if dist_fw[u][v] is None else (int(dist_fw[u][v]) if dist_fw[u][v].denominator == 1 else dist_fw[u][v]))
                    for v in nodes_fw
                }
                for u in nodes_fw
            }

    # 0ac. Exact zero-weight Maximum Bipartite Matching (zero-regex)
    if "bipartite matching" in text.lower():
        _bm_src = text.split("of", 1)[-1] if " of " in text.lower() else text
        bm_edges: List[Tuple[str, str]] = []
        _bi = 0
        while _bi < len(_bm_src):
            if _bm_src[_bi] in "-:":
                _l1 = _bi
                while _l1 > 0 and _bm_src[_l1 - 1].isspace():
                    _l1 -= 1
                _l0 = _l1
                while _l0 > 0 and _is_word_ch(_bm_src[_l0 - 1]):
                    _l0 -= 1
                _r = _scan_ident_at(_bm_src, _bi + 1)
                if _l1 > _l0 and _r is not None:
                    bm_edges.append((_bm_src[_l0:_l1], _r[0]))
                    _bi = _r[1]
                    continue
            _bi += 1
        if bm_edges:
            adj_bm: Dict[str, List[str]] = {}
            for u, v in bm_edges:
                adj_bm.setdefault(u, []).append(v)
            match_r: Dict[str, str] = {}
            def _bm_dfs(u: str, seen: set) -> bool:
                for v in adj_bm.get(u, []):
                    if v in seen:
                        continue
                    seen.add(v)
                    if v not in match_r or _bm_dfs(match_r[v], seen):
                        match_r[v] = u
                        return True
                return False
            for u in sorted(adj_bm):
                _bm_dfs(u, set())
            matching = {u: v for v, u in match_r.items()}
            return {"size": len(matching), "matching": dict(sorted(matching.items()))}

    # 0ad. Exact zero-weight Eulerian Path / Circuit solver (Hierholzer's algorithm, O(V + E)):
    if "eulerian" in text.lower():
        eu_edges = _scan_graph_edges(text, directed=True, weighted=False)
        if eu_edges:
            adj_eu: Dict[str, List[str]] = {}
            indeg_eu: Dict[str, int] = {}
            outdeg_eu: Dict[str, int] = {}
            nodes_eu = set()
            for u, v in eu_edges:
                adj_eu.setdefault(u, []).append(v)
                outdeg_eu[u] = outdeg_eu.get(u, 0) + 1
                indeg_eu[v] = indeg_eu.get(v, 0) + 1
                nodes_eu.add(u)
                nodes_eu.add(v)
            for u in adj_eu:
                adj_eu[u].sort(reverse=True)
            starts = [n for n in sorted(nodes_eu) if outdeg_eu.get(n, 0) - indeg_eu.get(n, 0) == 1]
            ends = [n for n in sorted(nodes_eu) if indeg_eu.get(n, 0) - outdeg_eu.get(n, 0) == 1]
            balanced = all(abs(outdeg_eu.get(n, 0) - indeg_eu.get(n, 0)) <= 1 for n in nodes_eu)
            want_circuit = "circuit" in text.lower() or "cycle" in text.lower()
            if not balanced or len(starts) > 1 or len(ends) > 1 or len(starts) != len(ends) or (want_circuit and len(starts) > 0):
                return "NONE"
            start_node = starts[0] if starts else sorted(u for u in nodes_eu if outdeg_eu.get(u, 0) > 0)[0]
            stack_eu = [start_node]
            path_eu: List[str] = []
            while stack_eu:
                cur = stack_eu[-1]
                if adj_eu.get(cur):
                    stack_eu.append(adj_eu[cur].pop())
                else:
                    path_eu.append(stack_eu.pop())
            path_eu.reverse()
            return path_eu if len(path_eu) == len(eu_edges) + 1 else "NONE"

    # 0ae. Exact zero-weight KMP all-occurrence pattern search & longest palindromic substring (zero-regex)
    _occ_end = _find_phrase_end(text, ("occurrences of",))
    if _occ_end >= 0:
        _occ_qs = _scan_quoted(text[_occ_end:])
        if len(_occ_qs) >= 2 and " in " in text[_occ_end:].lower():
            pat, hay = _occ_qs[0], _occ_qs[1]
            if not pat:
                return []
            lps = [0] * len(pat)
            j_k = 0
            for i_k in range(1, len(pat)):
                while j_k > 0 and pat[i_k] != pat[j_k]:
                    j_k = lps[j_k - 1]
                if pat[i_k] == pat[j_k]:
                    j_k += 1
                    lps[i_k] = j_k
            hits: List[int] = []
            j_k = 0
            for i_k, ch in enumerate(hay):
                while j_k > 0 and ch != pat[j_k]:
                    j_k = lps[j_k - 1]
                if ch == pat[j_k]:
                    j_k += 1
                    if j_k == len(pat):
                        hits.append(i_k - len(pat) + 1)
                        j_k = lps[j_k - 1]
            return hits
    _pal_end = _find_phrase_end(text, ("longest palindromic substring in", "longest palindromic substring of", "longest palindrome in", "longest palindrome of"))
    if _pal_end >= 0:
        _pal_qs = _scan_quoted(text[_pal_end:])
        if _pal_qs:
            s_pal = _pal_qs[0]
            best_l, best_r = 0, 0
            for center in range(len(s_pal)):
                for l_i, r_i in ((center, center), (center, center + 1)):
                    while l_i >= 0 and r_i < len(s_pal) and s_pal[l_i] == s_pal[r_i]:
                        if r_i - l_i > best_r - best_l:
                            best_l, best_r = l_i, r_i
                        l_i -= 1
                        r_i += 1
            return s_pal[best_l : best_r + 1] if s_pal else ""

    # 0af. Exact zero-weight Sieve of Eratosthenes & integer partition count p(n) (zero-regex)
    _pr_r = _scan_int_after(text, ("primes up to", "primes <=", "primes below"))
    if _pr_r is not None:
        lim_p = _pr_r[0]
        if lim_p < 2:
            return []
        sieve = [True] * (lim_p + 1)
        sieve[0] = sieve[1] = False
        for i_p in range(2, int(lim_p ** 0.5) + 1):
            if sieve[i_p]:
                sieve[i_p * i_p : lim_p + 1 : i_p] = [False] * len(range(i_p * i_p, lim_p + 1, i_p))
        return [i_p for i_p, is_p in enumerate(sieve) if is_p]
    _low_kp = text.lower()
    _kp_i = _low_kp.find("prime")
    while _kp_i > 0:
        _k1 = _kp_i
        while _k1 > 0 and _low_kp[_k1 - 1].isspace():
            _k1 -= 1
        if _k1 < _kp_i and _k1 >= 3 and _low_kp[_k1 - 2 : _k1] in ("st", "nd", "rd", "th"):
            _d1 = _k1 - 2
            _d0 = _d1
            while _d0 > 0 and _low_kp[_d0 - 1].isdigit():
                _d0 -= 1
            if _d1 > _d0:
                k_p = int(_low_kp[_d0:_d1])
                if k_p <= 0:
                    return None
                found_p: List[int] = []
                cand = 2
                while len(found_p) < k_p:
                    if all(cand % p != 0 for p in found_p if p * p <= cand):
                        found_p.append(cand)
                    cand += 1
                return found_p[-1]
        _kp_i = _low_kp.find("prime", _kp_i + 5)
    _part_r = _scan_int_after(text, ("integer partitions of", "partitions of"))
    if _part_r is not None:
        n_part = _part_r[0]
        dp_p = [0] * (n_part + 1)
        dp_p[0] = 1
        for k_i in range(1, n_part + 1):
            for s_i in range(k_i, n_part + 1):
                dp_p[s_i] += dp_p[s_i - k_i]
        return dp_p[n_part]

    # 0ag. Exact zero-weight Tarjan Articulation Points (Cut Vertices) & Bridges (O(V + E)):
    if "articulation point" in text.lower() or "cut vert" in text.lower() or "bridges of" in text.lower():
        tb_edges = _scan_graph_edges(text.split("of", 1)[-1] if " of " in text.lower() else text, directed=False, weighted=False)
        if tb_edges:
            adj_tb: Dict[str, List[str]] = {}
            for u, v in tb_edges:
                adj_tb.setdefault(u, []).append(v)
                adj_tb.setdefault(v, []).append(u)
            disc: Dict[str, int] = {}
            low_t: Dict[str, int] = {}
            timer_t = [0]
            arts: set = set()
            bridges: List[List[str]] = []
            def _tb_dfs(u: str, parent: Optional[str]) -> None:
                disc[u] = low_t[u] = timer_t[0]
                timer_t[0] += 1
                children = 0
                for v in sorted(set(adj_tb.get(u, []))):
                    if v == parent:
                        continue
                    if v not in disc:
                        children += 1
                        _tb_dfs(v, u)
                        low_t[u] = min(low_t[u], low_t[v])
                        if parent is not None and low_t[v] >= disc[u]:
                            arts.add(u)
                        if low_t[v] > disc[u]:
                            bridges.append(sorted([u, v]))
                    else:
                        low_t[u] = min(low_t[u], disc[v])
                if parent is None and children > 1:
                    arts.add(u)
            for node in sorted(adj_tb):
                if node not in disc:
                    _tb_dfs(node, None)
            if "bridge" in text.lower():
                return sorted(bridges)
            return sorted(arts)

    # 0ah. Exact zero-weight Matrix Rank & Reduced Row Echelon Form (RREF) over Fraction:
    if ("rank of" in text.lower() or "rref of" in text.lower()) and "[[" in text:
        m_mat_s = _scan_nested_matrix(text)
        if m_mat_s:
            try:
                raw_m = ast.literal_eval(m_mat_s)
                if isinstance(raw_m, list) and raw_m and all(isinstance(r, list) for r in raw_m):
                    M = [[Fraction(x) for x in r] for r in raw_m]
                    rows_m, cols_m = len(M), len(M[0])
                    piv_row = 0
                    for col in range(cols_m):
                        if piv_row >= rows_m:
                            break
                        found = None
                        for r_i in range(piv_row, rows_m):
                            if M[r_i][col] != 0:
                                found = r_i
                                break
                        if found is None:
                            continue
                        M[piv_row], M[found] = M[found], M[piv_row]
                        pv = M[piv_row][col]
                        M[piv_row] = [v / pv for v in M[piv_row]]
                        for r_i in range(rows_m):
                            if r_i != piv_row and M[r_i][col] != 0:
                                fac = M[r_i][col]
                                M[r_i] = [M[r_i][c] - fac * M[piv_row][c] for c in range(cols_m)]
                        piv_row += 1
                    if "rank of" in text.lower():
                        return piv_row
                    return [
                        [int(v) if v.denominator == 1 else v for v in r]
                        for r in M
                    ]
            except Exception:
                pass

    # 0ai. Exact zero-weight Modular Square Root (Tonelli-Shanks, zero-regex)
    _ms_a = _scan_int_after(text, ("modular sqrt of", "modular sqrt", "sqrt of", "sqrt"), signed=True)
    _ms_m = _scan_mod_after(text, _ms_a[1]) if _ms_a is not None else None
    if _ms_a is not None and _ms_m is not None:
        n_ms, p_ms = _ms_a[0] % _ms_m[0], _ms_m[0]
        if p_ms == 2:
            return [n_ms]
        if n_ms == 0:
            return [0]
        if pow(n_ms, (p_ms - 1) // 2, p_ms) != 1:
            return []
        if p_ms % 4 == 3:
            r_ms = pow(n_ms, (p_ms + 1) // 4, p_ms)
            return sorted({r_ms, p_ms - r_ms})
        q_ms, s_ms = p_ms - 1, 0
        while q_ms % 2 == 0:
            q_ms //= 2
            s_ms += 1
        z_ms = 2
        while pow(z_ms, (p_ms - 1) // 2, p_ms) != p_ms - 1:
            z_ms += 1
        m_ts, c_ts, t_ts, r_ts = s_ms, pow(z_ms, q_ms, p_ms), pow(n_ms, q_ms, p_ms), pow(n_ms, (q_ms + 1) // 2, p_ms)
        while t_ts != 1:
            i_ts, tmp_ts = 1, (t_ts * t_ts) % p_ms
            while tmp_ts != 1:
                tmp_ts = (tmp_ts * tmp_ts) % p_ms
                i_ts += 1
            b_ts = pow(c_ts, 1 << (m_ts - i_ts - 1), p_ms)
            m_ts, c_ts = i_ts, (b_ts * b_ts) % p_ms
            t_ts, r_ts = (t_ts * c_ts) % p_ms, (r_ts * b_ts) % p_ms
        return sorted({r_ts, p_ms - r_ts})

    # 0aj. Exact zero-weight Lagrange Polynomial Interpolation over Fraction (zero-regex)
    if "interpolat" in text.lower():
        _pts_span: Optional[str] = None
        for _bi_l in range(len(text)):
            if text[_bi_l] == "[" and _skip_ws(text, _bi_l + 1) < len(text) and text[_skip_ws(text, _bi_l + 1)] == "(":
                _bj_l = text.rfind("]")
                if _bj_l > _bi_l:
                    _pts_span = text[_bi_l : _bj_l + 1]
                    break
        _at_end = _find_phrase_end(text, ("at x =", "at x=", "at"))
        _at_num: Optional[str] = None
        if _at_end >= 0:
            _aj = _skip_ws(text, _at_end)
            if text.lower().startswith("x", _aj):
                _ak = _skip_ws(text, _aj + 1)
                if _ak < len(text) and text[_ak] == "=":
                    _aj = _ak + 1
            _ar_l = _scan_num_str_at(text, _aj, signed=True, allow_slash=True)
            _at_num = _ar_l[0] if _ar_l else None
        if _pts_span and _at_num:
            try:
                pts_in = ast.literal_eval(_pts_span)
                x_eval = Fraction(_at_num)
                if isinstance(pts_in, list) and len(pts_in) >= 1:
                    pts_f = [(Fraction(str(p[0])), Fraction(str(p[1]))) for p in pts_in]
                    total_y = Fraction(0)
                    for i_p, (xi, yi) in enumerate(pts_f):
                        term = yi
                        for j_p, (xj, _) in enumerate(pts_f):
                            if i_p != j_p:
                                term *= (x_eval - xj) / (xi - xj)
                        total_y += term
                    return int(total_y) if total_y.denominator == 1 else total_y
            except Exception:
                pass

    # 0ak. Exact zero-weight Rational Continued Fraction expansion (zero-regex)
    _cf_end = _find_phrase_end(text, ("continued fraction of",))
    _cf_r = _scan_num_str_at(text, _cf_end, signed=True, allow_slash=True) if _cf_end >= 0 else None
    if _cf_r is not None:
        val_cf = Fraction(_cf_r[0])
        terms_cf: List[int] = []
        num_cf, den_cf = val_cf.numerator, val_cf.denominator
        while den_cf != 0:
            q_cf, r_cf = divmod(num_cf, den_cf)
            terms_cf.append(q_cf)
            num_cf, den_cf = den_cf, r_cf
        return terms_cf

    # 0al. Exact zero-weight Graph Chromatic Number solver (exact backtracking with DSATUR ordering):
    if "chromatic number" in text.lower():
        ch_edges = _scan_graph_edges(text.split("of", 1)[-1] if " of " in text.lower() else text, directed=False, weighted=False)
        if ch_edges:
            adj_ch: Dict[str, set] = {}
            for u, v in ch_edges:
                adj_ch.setdefault(u, set()).add(v)
                adj_ch.setdefault(v, set()).add(u)
            nodes_ch = sorted(adj_ch, key=lambda n: -len(adj_ch[n]))
            def _can_color(k_col: int) -> bool:
                col_map: Dict[str, int] = {}
                def _bt(idx: int) -> bool:
                    if idx == len(nodes_ch):
                        return True
                    u = nodes_ch[idx]
                    used = {col_map[v] for v in adj_ch[u] if v in col_map}
                    for c_i in range(k_col):
                        if c_i not in used:
                            col_map[u] = c_i
                            if _bt(idx + 1):
                                return True
                            del col_map[u]
                    return False
                return _bt(0)
            for k_try in range(1, len(nodes_ch) + 1):
                if _can_color(k_try):
                    return k_try

    # 0am. Exact zero-weight Maximum Clique & Maximum Independent Set (Bron-Kerbosch with pivoting):
    if "maximum clique" in text.lower() or "max clique" in text.lower() or "independent set" in text.lower():
        bk_edges = _scan_graph_edges(text.split("of", 1)[-1] if " of " in text.lower() else text, directed=False, weighted=False)
        if bk_edges:
            adj_bk: Dict[str, set] = {}
            for u, v in bk_edges:
                adj_bk.setdefault(u, set()).add(v)
                adj_bk.setdefault(v, set()).add(u)
            nodes_bk = set(adj_bk)
            if "independent set" in text.lower():
                adj_work = {u: (nodes_bk - {u} - adj_bk[u]) for u in nodes_bk}
            else:
                adj_work = adj_bk
            best_clq: List[str] = []
            def _bk(r_s: set, p_s: set, x_s: set) -> None:
                nonlocal best_clq
                if not p_s and not x_s:
                    cand = sorted(r_s)
                    if len(cand) > len(best_clq) or (len(cand) == len(best_clq) and cand < best_clq):
                        best_clq = cand
                    return
                if len(r_s) + len(p_s) < len(best_clq):
                    return
                pivot = max(p_s | x_s, key=lambda n: len(adj_work[n] & p_s))
                for v in sorted(p_s - adj_work[pivot]):
                    _bk(r_s | {v}, p_s & adj_work[v], x_s & adj_work[v])
                    p_s = p_s - {v}
                    x_s = x_s | {v}
            _bk(set(), set(nodes_bk), set())
            return best_clq

    # 0an. Exact zero-weight Traveling Salesman Problem (Held-Karp exact bitmask DP, O(n^2 2^n)):
    if "tsp" in text.lower() or "traveling salesman" in text.lower():
        tsp_edges = _scan_graph_edges(text, directed=False, weighted=True)
        if tsp_edges:
            nodes_t = sorted({u for u, _, _ in tsp_edges} | {v for _, v, _ in tsp_edges})
            n_t = len(nodes_t)
            idx_t = {u: i for i, u in enumerate(nodes_t)}
            inf_t = Fraction(10**18)
            w_t = [[inf_t] * n_t for _ in range(n_t)]
            for u, v, c_s in tsp_edges:
                cf = Fraction(c_s)
                iu, iv = idx_t[u], idx_t[v]
                if cf < w_t[iu][iv]:
                    w_t[iu][iv] = cf
                    w_t[iv][iu] = cf
            full_mask = (1 << n_t) - 1
            dp_t = [[inf_t] * n_t for _ in range(1 << n_t)]
            dp_t[1][0] = Fraction(0)
            for mask in range(1, 1 << n_t):
                if not (mask & 1):
                    continue
                for u_i in range(n_t):
                    if not (mask & (1 << u_i)) or dp_t[mask][u_i] == inf_t:
                        continue
                    for v_i in range(n_t):
                        if not (mask & (1 << v_i)) and w_t[u_i][v_i] < inf_t:
                            nmask = mask | (1 << v_i)
                            cand = dp_t[mask][u_i] + w_t[u_i][v_i]
                            if cand < dp_t[nmask][v_i]:
                                dp_t[nmask][v_i] = cand
            best_tsp = min((dp_t[full_mask][u_i] + w_t[u_i][0] for u_i in range(1, n_t) if dp_t[full_mask][u_i] < inf_t and w_t[u_i][0] < inf_t), default=None)
            if best_tsp is not None:
                return int(best_tsp) if best_tsp.denominator == 1 else best_tsp

    # 0ao. Exact zero-weight Matrix Trace & 2x2 Rational Eigenvalues:
    if ("trace of" in text.lower() or "eigenvalues of" in text.lower()) and "[[" in text:
        m_mat2_s = _scan_nested_matrix(text)
        if m_mat2_s:
            try:
                raw_m2 = ast.literal_eval(m_mat2_s)
                if isinstance(raw_m2, list) and raw_m2 and all(isinstance(r, list) and len(r) == len(raw_m2) for r in raw_m2):
                    M2 = [[Fraction(x) for x in r] for r in raw_m2]
                    tr = sum((M2[i][i] for i in range(len(M2))), Fraction(0))
                    if "trace of" in text.lower():
                        return int(tr) if tr.denominator == 1 else tr
                    if len(M2) == 2:
                        det2 = M2[0][0] * M2[1][1] - M2[0][1] * M2[1][0]
                        disc = tr * tr - 4 * det2
                        if disc >= 0:
                            num_sq = math.isqrt(disc.numerator)
                            den_sq = math.isqrt(disc.denominator)
                            if num_sq * num_sq == disc.numerator and den_sq * den_sq == disc.denominator:
                                s_d = Fraction(num_sq, den_sq)
                                e1, e2 = sorted([(tr - s_d) / 2, (tr + s_d) / 2])
                                return [int(e) if e.denominator == 1 else e for e in (e1, e2)]
                            s_f = math.sqrt(float(disc))
                            return sorted([round((float(tr) - s_f) / 2, 6), round((float(tr) + s_f) / 2, 6)])
            except Exception:
                pass

    # 0ap. Exact zero-weight Multiplicative Order ord_m(a) & smallest Primitive Root mod p (zero-regex)
    _ord_a = _scan_int_after(text, ("multiplicative order of",))
    _ord_m = _scan_mod_after(text, _ord_a[1]) if _ord_a is not None else None
    if _ord_a is not None and _ord_m is not None:
        a_o, m_o = _ord_a[0], _ord_m[0]
        if math.gcd(a_o, m_o) != 1:
            return None
        cur_o, k_o = a_o % m_o, 1
        while cur_o != 1:
            cur_o = (cur_o * a_o) % m_o
            k_o += 1
        return k_o
    _pr_rt = _scan_int_after(text, ("primitive root of", "primitive root modulo", "primitive root mod"))
    if _pr_rt is not None:
        p_pr = _pr_rt[0]
        if p_pr == 2:
            return 1
        phi_pr = p_pr - 1
        pf_pr: set = set()
        tmp_pr = phi_pr
        d_pr = 2
        while d_pr * d_pr <= tmp_pr:
            while tmp_pr % d_pr == 0:
                pf_pr.add(d_pr)
                tmp_pr //= d_pr
            d_pr += 1
        if tmp_pr > 1:
            pf_pr.add(tmp_pr)
        for g_pr in range(2, p_pr):
            if all(pow(g_pr, phi_pr // q_pr, p_pr) != 1 for q_pr in pf_pr):
                return g_pr

    # 0aq. Exact zero-weight Enumerative Combinatorics (zero-regex)
    _cat_r = _scan_int_after(text, ("catalan number", "catalan"))
    if _cat_r is not None:
        n_c = _cat_r[0]
        return math.comb(2 * n_c, n_c) // (n_c + 1)
    _st_end = _find_phrase_end(text, ("stirling",))
    if _st_end >= 0:
        _sj = _skip_ws(text, _st_end)
        if _sj < len(text) and text[_sj] == "(":
            _sj += 1
        _sn = _scan_int_at(text, _sj, signed=False)
        if _sn is not None:
            _sc = _skip_ws(text, _sn[1])
            if _sc < len(text) and text[_sc] == ",":
                _sc += 1
            _sk = _scan_int_at(text, _sc, signed=False)
            if _sk is not None:
                n_s, k_s = _sn[0], _sk[0]
                if k_s > n_s or k_s < 0:
                    return 0
                dp_s = [[0] * (k_s + 1) for _ in range(n_s + 1)]
                dp_s[0][0] = 1
                for i_s in range(1, n_s + 1):
                    for j_s in range(1, min(i_s, k_s) + 1):
                        dp_s[i_s][j_s] = j_s * dp_s[i_s - 1][j_s] + dp_s[i_s - 1][j_s - 1]
                return dp_s[n_s][k_s]
    _der_r = _scan_int_after(text, ("derangements of", "derangement of", "derangements", "derangement"))
    if _der_r is not None:
        n_d = _der_r[0]
        if n_d == 0:
            return 1
        if n_d == 1:
            return 0
        a_d, b_d = 1, 0
        for i_d in range(2, n_d + 1):
            a_d, b_d = b_d, (i_d - 1) * (a_d + b_d)
        return b_d

    # 0ar. Exact zero-weight Bellman-Ford Single-Source Shortest Path (zero-regex)
    if "bellman" in text.lower():
        _bf_pair = _scan_from_to(text, ("from",))
        bf_edges = _scan_graph_edges(text, directed=True, weighted=True, allow_negative=True)
        if _bf_pair is not None and bf_edges:
            src_bf, dst_bf = _bf_pair
            nodes_bf = sorted({u for u, _, _ in bf_edges} | {v for _, v, _ in bf_edges} | {src_bf, dst_bf})
            dist_bf: Dict[str, Optional[Fraction]] = {n: None for n in nodes_bf}
            prev_bf: Dict[str, Optional[str]] = {n: None for n in nodes_bf}
            dist_bf[src_bf] = Fraction(0)
            parsed_bf = [(u, v, Fraction(w)) for u, v, w in bf_edges]
            for _ in range(len(nodes_bf) - 1):
                changed = False
                for u, v, w in parsed_bf:
                    if dist_bf[u] is not None and (dist_bf[v] is None or dist_bf[u] + w < dist_bf[v]):
                        dist_bf[v] = dist_bf[u] + w
                        prev_bf[v] = u
                        changed = True
                if not changed:
                    break
            for u, v, w in parsed_bf:
                if dist_bf[u] is not None and (dist_bf[v] is None or dist_bf[u] + w < dist_bf[v]):
                    return "NEGATIVE_CYCLE"
            if dist_bf[dst_bf] is None:
                return None
            path_bf: List[str] = []
            cur_bf: Optional[str] = dst_bf
            while cur_bf is not None:
                path_bf.append(cur_bf)
                cur_bf = prev_bf[cur_bf]
            path_bf.reverse()
            d_val = dist_bf[dst_bf]
            return {"distance": int(d_val) if d_val.denominator == 1 else d_val, "path": path_bf}

    # 0as. Exact zero-weight Polynomial Euclidean Division over Fraction (high-to-low coeff lists):
    if "divide polynomial" in text.lower():
        p_lists = _scan_flat_brackets(text, include_delims=True)
        if len(p_lists) >= 2:
            try:
                num_p = [Fraction(str(x)) for x in ast.literal_eval(p_lists[0])]
                den_p = [Fraction(str(x)) for x in ast.literal_eval(p_lists[1])]
                while len(den_p) > 1 and den_p[0] == 0:
                    den_p.pop(0)
                if den_p and den_p[0] != 0:
                    rem_p = list(num_p)
                    quot_p: List[Fraction] = []
                    deg_d = len(den_p) - 1
                    while len(rem_p) >= len(den_p):
                        if rem_p[0] == 0:
                            quot_p.append(Fraction(0))
                            rem_p.pop(0)
                            continue
                        coef = rem_p[0] / den_p[0]
                        quot_p.append(coef)
                        for i_d in range(len(den_p)):
                            rem_p[i_d] -= coef * den_p[i_d]
                        rem_p.pop(0)
                    while len(rem_p) > 1 and rem_p[0] == 0:
                        rem_p.pop(0)
                    if not quot_p:
                        quot_p = [Fraction(0)]
                    if not rem_p:
                        rem_p = [Fraction(0)]
                    return {
                        "quotient": [int(c) if c.denominator == 1 else c for c in quot_p],
                        "remainder": [int(c) if c.denominator == 1 else c for c in rem_p],
                    }
            except Exception:
                pass

    # 0at. Exact zero-weight Game Theory (Nim-Sum / Sprague-Grundy XOR & 2x2 Zero-Sum Nash Equilibrium over Fraction):
    if "nim sum" in text.lower() or "nim-sum" in text.lower():
        nim_s = _scan_flat_brackets(text, include_delims=True)
        if nim_s:
            try:
                piles = [int(x) for x in ast.literal_eval(nim_s[0])]
                res_nim = 0
                for p_n in piles:
                    res_nim ^= p_n
                return res_nim
            except Exception:
                pass
    if "nash equilibrium" in text.lower() and "[[" in text:
        m_ne_s = _scan_nested_matrix(text)
        if m_ne_s:
            try:
                M_ne = [[Fraction(str(x)) for x in r] for r in ast.literal_eval(m_ne_s)]
                if len(M_ne) == 2 and len(M_ne[0]) == 2 and len(M_ne[1]) == 2:
                    a_n, b_n = M_ne[0]
                    c_n, d_n = M_ne[1]
                    denom_n = (a_n - b_n - c_n + d_n)
                    if denom_n != 0:
                        p_row = (d_n - c_n) / denom_n
                        q_col = (d_n - b_n) / denom_n
                        if 0 <= p_row <= 1 and 0 <= q_col <= 1:
                            val_n = (a_n * d_n - b_n * c_n) / denom_n
                            return {
                                "row": [p_row, 1 - p_row],
                                "col": [q_col, 1 - q_col],
                                "value": int(val_n) if val_n.denominator == 1 else val_n,
                            }
            except Exception:
                pass

    # 0au. Exact zero-weight Markov Chain Stationary Distribution (pi * P = pi, sum(pi) = 1 over Fraction):
    if "stationary distribution" in text.lower() and "[[" in text:
        m_mc_s = _scan_nested_matrix(text)
        if m_mc_s:
            try:
                P_mc = [[Fraction(str(x)) for x in r] for r in ast.literal_eval(m_mc_s)]
                n_mc = len(P_mc)
                if n_mc >= 1 and all(len(r) == n_mc for r in P_mc):
                    # Solve (P^T - I) * pi = 0 with last row replaced by sum(pi) = 1
                    aug = []
                    for i_r in range(n_mc - 1):
                        row = [P_mc[j_c][i_r] - (Fraction(1) if i_r == j_c else Fraction(0)) for j_c in range(n_mc)]
                        row.append(Fraction(0))
                        aug.append(row)
                    aug.append([Fraction(1)] * n_mc + [Fraction(1)])
                    for col in range(n_mc):
                        piv = next((r for r in range(col, n_mc) if aug[r][col] != 0), None)
                        if piv is None:
                            break
                        aug[col], aug[piv] = aug[piv], aug[col]
                        pv = aug[col][col]
                        aug[col] = [v / pv for v in aug[col]]
                        for r in range(n_mc):
                            if r != col and aug[r][col] != 0:
                                fac = aug[r][col]
                                aug[r] = [aug[r][c] - fac * aug[col][c] for c in range(n_mc + 1)]
                    return [int(aug[i][n_mc]) if aug[i][n_mc].denominator == 1 else aug[i][n_mc] for i in range(n_mc)]
            except Exception:
                pass

    # 0av. Exact zero-weight Arithmetic Functions (zero-regex)
    _sd_r = _scan_int_after(text, ("sum of divisors of",))
    if _sd_r is not None:
        n_sd = _sd_r[0]
        total_sd = 0
        for d_i in range(1, int(n_sd ** 0.5) + 1):
            if n_sd % d_i == 0:
                total_sd += d_i
                if d_i * d_i != n_sd:
                    total_sd += n_sd // d_i
        return total_sd
    _nd_r = _scan_int_after(text, ("number of divisors of", "count of divisors of"))
    if _nd_r is not None:
        n_nd = _nd_r[0]
        cnt_nd = 0
        for d_i in range(1, int(n_nd ** 0.5) + 1):
            if n_nd % d_i == 0:
                cnt_nd += 1 if d_i * d_i == n_nd else 2
        return cnt_nd
    _mb_r = _scan_int_after(text, ("mobius of", "möbius of", "mobius", "möbius"))
    if _mb_r is not None:
        n_mb = _mb_r[0]
        if n_mb == 1:
            return 1
        p_cnt = 0
        d_m = 2
        tmp_m = n_mb
        while d_m * d_m <= tmp_m:
            if tmp_m % d_m == 0:
                p_cnt += 1
                tmp_m //= d_m
                if tmp_m % d_m == 0:
                    return 0
            d_m += 1
        if tmp_m > 1:
            p_cnt += 1
        return -1 if p_cnt % 2 == 1 else 1

    # 0aw. Exact zero-weight Kirchhoff's Matrix-Tree Theorem (exact number of spanning trees via Laplacian cofactor det):
    if "spanning trees" in text.lower():
        st_edges = _scan_graph_edges(text.split("of", 1)[-1] if " of " in text.lower() else text, directed=False, weighted=False)
        if st_edges:
            nodes_st = sorted({u for u, _ in st_edges} | {v for _, v in st_edges})
            n_st = len(nodes_st)
            if n_st <= 1:
                return 1
            idx_st = {u: i for i, u in enumerate(nodes_st)}
            L_st = [[Fraction(0)] * n_st for _ in range(n_st)]
            for u, v in st_edges:
                iu, iv = idx_st[u], idx_st[v]
                if iu != iv:
                    L_st[iu][iu] += 1
                    L_st[iv][iv] += 1
                    L_st[iu][iv] -= 1
                    L_st[iv][iu] -= 1
            # Cofactor (n-1)x(n-1) determinant via exact Gaussian elimination
            sub = [row[:-1] for row in L_st[:-1]]
            m_sub = len(sub)
            det_st = Fraction(1)
            for col in range(m_sub):
                piv = next((r for r in range(col, m_sub) if sub[r][col] != 0), None)
                if piv is None:
                    return 0
                if piv != col:
                    sub[col], sub[piv] = sub[piv], sub[col]
                    det_st = -det_st
                pv = sub[col][col]
                det_st *= pv
                for r in range(col + 1, m_sub):
                    if sub[r][col] != 0:
                        fac = sub[r][col] / pv
                        for c in range(col, m_sub):
                            sub[r][c] -= fac * sub[col][c]
            return int(det_st)

    # 0ax. Exact zero-weight Minimum-Weight Assignment (Hungarian algorithm, O(n^3) over Fraction):
    if ("minimum assignment" in text.lower() or "min assignment" in text.lower() or "hungarian" in text.lower()) and "[[" in text:
        m_as_s = _scan_nested_matrix(text)
        if m_as_s:
            try:
                C_as = [[Fraction(str(x)) for x in r] for r in ast.literal_eval(m_as_s)]
                n_as = len(C_as)
                if n_as >= 1 and all(len(r) == n_as for r in C_as):
                    u_h = [Fraction(0)] * (n_as + 1)
                    v_h = [Fraction(0)] * (n_as + 1)
                    p_h = [0] * (n_as + 1)
                    way_h = [0] * (n_as + 1)
                    inf_h = Fraction(10**18)
                    for i_h in range(1, n_as + 1):
                        p_h[0] = i_h
                        j0 = 0
                        minv = [inf_h] * (n_as + 1)
                        used = [False] * (n_as + 1)
                        while True:
                            used[j0] = True
                            i0 = p_h[j0]
                            delta = inf_h
                            j1 = 0
                            for j_h in range(1, n_as + 1):
                                if not used[j_h]:
                                    cur = C_as[i0 - 1][j_h - 1] - u_h[i0] - v_h[j_h]
                                    if cur < minv[j_h]:
                                        minv[j_h] = cur
                                        way_h[j_h] = j0
                                    if minv[j_h] < delta:
                                        delta = minv[j_h]
                                        j1 = j_h
                            for j_h in range(n_as + 1):
                                if used[j_h]:
                                    u_h[p_h[j_h]] += delta
                                    v_h[j_h] -= delta
                                else:
                                    minv[j_h] -= delta
                            j0 = j1
                            if p_h[j0] == 0:
                                break
                        while True:
                            j1 = way_h[j0]
                            p_h[j0] = p_h[j1]
                            j0 = j1
                            if j0 == 0:
                                break
                    assign = [0] * n_as
                    for j_h in range(1, n_as + 1):
                        if p_h[j_h] > 0:
                            assign[p_h[j_h] - 1] = j_h - 1
                    total_c = sum((C_as[i][assign[i]] for i in range(n_as)), Fraction(0))
                    return {
                        "cost": int(total_c) if total_c.denominator == 1 else total_c,
                        "assignment": assign,
                    }
            except Exception:
                pass

    # 0ay. Exact zero-weight Matrix Chain Multiplication (O(n^3) DP) & Rod Cutting (O(n^2) DP):
    if "matrix chain" in text.lower():
        mc_ds = _scan_flat_brackets(text, include_delims=True)
        if mc_ds:
            try:
                dims = [int(x) for x in ast.literal_eval(mc_ds[0])]
                n_m = len(dims) - 1
                if n_m >= 1:
                    dp_m = [[0] * n_m for _ in range(n_m)]
                    for length in range(2, n_m + 1):
                        for i_m in range(n_m - length + 1):
                            j_m = i_m + length - 1
                            dp_m[i_m][j_m] = min(
                                dp_m[i_m][k_m] + dp_m[k_m + 1][j_m] + dims[i_m] * dims[k_m + 1] * dims[j_m + 1]
                                for k_m in range(i_m, j_m)
                            )
                    return dp_m[0][n_m - 1]
            except Exception:
                pass
    if "rod cutting" in text.lower():
        _rc_r = _scan_int_after(text, ("length",))
        rc_ps = _scan_flat_brackets(text, include_delims=True)
        if _rc_r is not None and rc_ps:
            try:
                L_rc = _rc_r[0]
                prices = [int(x) for x in ast.literal_eval(rc_ps[0])]
                dp_rc = [0] * (L_rc + 1)
                for l_i in range(1, L_rc + 1):
                    dp_rc[l_i] = max(prices[k_i - 1] + dp_rc[l_i - k_i] for k_i in range(1, min(l_i, len(prices)) + 1))
                return dp_rc[L_rc]
            except Exception:
                pass

    # 0az. Exact zero-weight Discrete Linear Convolution / Polynomial Multiplication over Fraction:
    if "convolve" in text.lower() or "convolution" in text.lower():
        c_lists = _scan_flat_brackets(text, include_delims=True)
        if len(c_lists) >= 2:
            try:
                a_cv = [Fraction(str(x)) for x in ast.literal_eval(c_lists[0])]
                b_cv = [Fraction(str(x)) for x in ast.literal_eval(c_lists[1])]
                if a_cv and b_cv:
                    out_cv = [Fraction(0)] * (len(a_cv) + len(b_cv) - 1)
                    for i_c, va in enumerate(a_cv):
                        for j_c, vb in enumerate(b_cv):
                            out_cv[i_c + j_c] += va * vb
                    return [int(v) if v.denominator == 1 else v for v in out_cv]
            except Exception:
                pass

    # 0ba. Exact zero-weight Pell's Equation fundamental solution (zero-regex)
    _pell_end = _find_phrase_end(text, ("pell's equation for", "pell equation for", "pell's equation", "pell equation"))
    _pell_r: Optional[Tuple[int, int]] = None
    if _pell_end >= 0:
        _pj_p = _skip_ws(text, _pell_end)
        if _pj_p < len(text) and text[_pj_p] in "dD":
            _pk_p = _skip_ws(text, _pj_p + 1)
            if _pk_p < len(text) and text[_pk_p] == "=":
                _pj_p = _pk_p + 1
        _pell_r = _scan_int_at(text, _pj_p, signed=False)
    if _pell_r is not None:
        D_p = _pell_r[0]
        a0 = math.isqrt(D_p)
        if a0 * a0 == D_p:
            return None
        m_k, d_k, a_k = 0, 1, a0
        num_m2, num_m1 = 0, 1
        den_m2, den_m1 = 1, 0
        num_cur = a_k * num_m1 + num_m2
        den_cur = a_k * den_m1 + den_m2
        while num_cur * num_cur - D_p * den_cur * den_cur != 1:
            m_k = d_k * a_k - m_k
            d_k = (D_p - m_k * m_k) // d_k
            a_k = (a0 + m_k) // d_k
            num_m2, num_m1 = num_m1, num_cur
            den_m2, den_m1 = den_m1, den_cur
            num_cur = a_k * num_m1 + num_m2
            den_cur = a_k * den_m1 + den_m2
        return {"x": num_cur, "y": den_cur}

    # 0bb. Exact zero-weight Sum of Two Squares & Lagrange Four-Square Decomposition (zero-regex)
    _sq2_r = _scan_int_after(text, ("sum of two squares for", "sum of two squares of"))
    if _sq2_r is not None:
        n_s2 = _sq2_r[0]
        for a_s in range(0, math.isqrt(n_s2 // 2) + 1):
            rem_s = n_s2 - a_s * a_s
            b_s = math.isqrt(rem_s)
            if b_s * b_s == rem_s:
                return [a_s, b_s]
        return None
    _sq4_r = _scan_int_after(text, ("four squares for", "four squares of"))
    if _sq4_r is not None:
        n_s4 = _sq4_r[0]
        lim4 = math.isqrt(n_s4)
        for a_s in range(0, lim4 + 1):
            for b_s in range(a_s, math.isqrt(n_s4 - a_s * a_s) + 1):
                for c_s in range(b_s, math.isqrt(n_s4 - a_s * a_s - b_s * b_s) + 1):
                    rem4 = n_s4 - a_s * a_s - b_s * b_s - c_s * c_s
                    d_s = math.isqrt(rem4)
                    if d_s >= c_s and d_s * d_s == rem4:
                        return [a_s, b_s, c_s, d_s]
        return None

    # 0bc. Exact zero-weight Subset Sum with exact subset reconstruction (zero-regex)
    if "subset sum" in text.lower():
        _ss_r = _scan_int_after(text, ("target",), signed=True)
        ss_ls = _scan_flat_brackets(text, include_delims=True)
        if _ss_r is not None and ss_ls:
            try:
                tgt = _ss_r[0]
                nums_ss = [int(x) for x in ast.literal_eval(ss_ls[0])]
                dp_ss: Dict[int, List[int]] = {0: []}
                for v_s in nums_ss:
                    for s_cur, path_s in list(dp_ss.items()):
                        ns = s_cur + v_s
                        if ns not in dp_ss:
                            dp_ss[ns] = path_s + [v_s]
                    if tgt in dp_ss:
                        return dp_ss[tgt]
                return dp_ss.get(tgt, None)
            except Exception:
                pass

    # 1. System of modular congruences (zero-regex)
    congs: List[Tuple[int, int]] = []
    _cg_i, _cg_n = 0, len(text)
    while _cg_i < _cg_n:
        if text[_cg_i].isalpha():
            _cj = _skip_ws(text, _cg_i + 1)
            _cel = (
                6 if text.startswith("\\equiv", _cj) else (
                    2 if text.startswith("==", _cj) else (
                        1 if _cj < _cg_n and text[_cj] in "≡=" else 0
                    )
                )
            )
            if _cel:
                _cr = _scan_int_at(text, _cj + _cel, signed=True)
                if _cr is not None:
                    _cmj = _skip_ws(text, _cr[1])
                    if _cmj < _cg_n and text[_cmj] == "(":
                        _cmj = _skip_ws(text, _cmj + 1)
                    _ml = 5 if text.startswith(("\\bmod", "\\pmod"), _cmj) else (3 if text.startswith("mod", _cmj) else 0)
                    if _ml:
                        _cm = _scan_int_at(text, _cmj + _ml, signed=False)
                        if _cm is not None:
                            congs.append((_cr[0], _cm[0]))
                            _cg_i = _cm[1]
                            continue
        _cg_i += 1
    if len(congs) >= 2:
        from canonical.runtime.unified_zero_weight_core_v1 import eval_formal_term

        return eval_formal_term(("CRT", *tuple(congs)))

    # 2. Quadratic equation: a*x^2 + b*x + c = d (zero-regex)
    _tc_eq = text.replace(" ", "").replace("**", "^")
    if "x^2" in _tc_eq and "=" in _tc_eq:
        _qi = _tc_eq.find("x^2")
        _eq_i = _tc_eq.find("=", _qi + 3)
        if _eq_i > _qi + 3:
            _a1 = _qi - 1 if (_qi > 0 and _tc_eq[_qi - 1] == "*") else _qi
            _a0 = _a1
            while _a0 > 0 and _tc_eq[_a0 - 1].isdigit():
                _a0 -= 1
            if _a0 > 0 and _tc_eq[_a0 - 1] in "+-":
                _a0 -= 1
            _a_str = _tc_eq[_a0:_a1]
            _mid_q = _tc_eq[_qi + 3 : _eq_i]
            _d_r = _scan_int_at(_tc_eq, _eq_i + 1, signed=True)
            if _d_r is not None and "x" in _mid_q:
                _xi_q = _mid_q.find("x")
                _b_str = _mid_q[:_xi_q].rstrip("*")
                _c_str = _mid_q[_xi_q + 1 :]
                _b_ok = _b_str in ("+", "-") or (len(_b_str) >= 2 and _b_str[0] in "+-" and _b_str[1:].isdigit())
                _c_ok = (_c_str == "") or (len(_c_str) >= 2 and _c_str[0] in "+-" and _c_str[1:].isdigit())
                if _b_ok and _c_ok:
                    def _coef(s: str) -> int:
                        if not s or s == "+":
                            return 1
                        if s == "-":
                            return -1
                        return int(s)

                    a = _coef(_a_str)
                    b = _coef(_b_str)
                    c = (int(_c_str) if _c_str else 0) - _d_r[0]
                    disc = b * b - 4 * a * c
                    if a != 0 and disc >= 0:
                        root = math.isqrt(disc)
                        if root * root == disc:
                            r1 = Fraction(-b - root, 2 * a)
                            r2 = Fraction(-b + root, 2 * a)
                            vals = sorted({int(r) if r.denominator == 1 else r for r in (r1, r2)})
                            return vals[0] if len(vals) == 1 else vals

    # 3. General N x N exact linear system over Fraction (zero-regex)
    _eq_chunks: List[str] = []
    for _line_eq in text.replace("\n", ";").split(";"):
        _cur_s = _line_eq
        while True:
            _ai_e = _find_word(_cur_s.lower(), "and")
            if _ai_e < 0:
                if _cur_s.strip():
                    _eq_chunks.append(_cur_s.strip())
                break
            _eq_chunks.append(_cur_s[:_ai_e].strip())
            _cur_s = _cur_s[_ai_e + 3 :]
    eq_parts = [p for p in _eq_chunks if "=" in p]
    if len(eq_parts) >= 2:
        from canonical.runtime._zw_accel import is_signed_int

        parsed_eqs: List[Tuple[Dict[str, Fraction], Fraction]] = []
        all_vars: set[str] = set()
        for eq in eq_parts:
            if eq.count("=") != 1:
                continue
            lhs_raw, rhs_raw = eq.split("=")
            # Strip multi-letter English words (`solve`, `given`, etc.) without regex
            _lhs_out: List[str] = []
            _wi_l = 0
            while _wi_l < len(lhs_raw):
                if lhs_raw[_wi_l].isalpha():
                    _wj_l = _wi_l + 1
                    while _wj_l < len(lhs_raw) and lhs_raw[_wj_l].isalpha():
                        _wj_l += 1
                    if _wj_l - _wi_l == 1:
                        _lhs_out.append(lhs_raw[_wi_l])
                    _wi_l = _wj_l
                elif not lhs_raw[_wi_l].isspace():
                    _lhs_out.append(lhs_raw[_wi_l])
                    _wi_l += 1
                else:
                    _wi_l += 1
            lhs_s = "".join(_lhs_out)
            rhs_s = "".join(rhs_raw.split())
            if not is_signed_int(rhs_s):
                continue
            if "^" in lhs_s or "**" in lhs_s:
                continue
            terms_lin: List[Tuple[str, str]] = []
            _ti_l = 0
            while _ti_l < len(lhs_s):
                _sgn = ""
                if lhs_s[_ti_l] in "+-":
                    _sgn = lhs_s[_ti_l]
                    _ti_l += 1
                _d0 = _ti_l
                while _ti_l < len(lhs_s) and lhs_s[_ti_l].isdigit():
                    _ti_l += 1
                _cs = _sgn + lhs_s[_d0:_ti_l]
                if _ti_l < len(lhs_s) and lhs_s[_ti_l] == "*":
                    _ti_l += 1
                if _ti_l < len(lhs_s) and lhs_s[_ti_l].isalpha():
                    terms_lin.append((_cs, lhs_s[_ti_l]))
                    _ti_l += 1
                elif not _cs:
                    _ti_l += 1
            if not terms_lin:
                continue
            row: Dict[str, Fraction] = {}
            for c_s, var in terms_lin:
                val = Fraction(1 if c_s in ("", "+") else (-1 if c_s == "-" else int(c_s)))
                row[var] = row.get(var, Fraction(0)) + val
                all_vars.add(var)
            parsed_eqs.append((row, Fraction(int(rhs_s))))
        var_list = sorted(all_vars)
        n = len(var_list)
        if n >= 2 and len(parsed_eqs) == n:
            mat = [[row.get(v, Fraction(0)) for v in var_list] + [rhs] for row, rhs in parsed_eqs]
            ok = True
            for col in range(n):
                piv = next((r for r in range(col, n) if mat[r][col] != 0), None)
                if piv is None:
                    ok = False
                    break
                mat[col], mat[piv] = mat[piv], mat[col]
                pv = mat[col][col]
                mat[col] = [x / pv for x in mat[col]]
                for r in range(n):
                    if r != col and mat[r][col] != 0:
                        f = mat[r][col]
                        mat[r] = [mat[r][c] - f * mat[col][c] for c in range(n + 1)]
            if ok:
                return {
                    var_list[i]: (int(mat[i][n]) if mat[i][n].denominator == 1 else mat[i][n])
                    for i in range(n)
                }

    # 4. Single-variable linear equation: e.g. "3*x + 7 = 22" (zero-regex; never misparse ODEs/dx!)
    _tl_low = text.lower()
    if not any(k in _tl_low for k in ("dy/dx", "dy/dt", "d/dx", "y'", "y''", "ode", "differential")):
        _tl_eq = text.replace(" ", "")
        for _xi_l in range(len(_tl_eq)):
            if _tl_eq[_xi_l] == "x" and (_xi_l == 0 or not _tl_eq[_xi_l - 1].isalpha()):
                _eq_l = _tl_eq.find("=", _xi_l + 1)
                if _eq_l > _xi_l:
                    _a1 = _xi_l - 1 if (_xi_l > 0 and _tl_eq[_xi_l - 1] == "*") else _xi_l
                    _a0 = _a1
                    while _a0 > 0 and (_tl_eq[_a0 - 1].isdigit() or _tl_eq[_a0 - 1] == "."):
                        _a0 -= 1
                    if _a0 > 0 and _tl_eq[_a0 - 1] in "+-":
                        _a0 -= 1
                    if _a0 > 0 and _tl_eq[_a0 - 1] in "*/(":
                        continue
                    a_str = _tl_eq[_a0:_a1]
                    b_str = _tl_eq[_xi_l + 1 : _eq_l]
                    _c_r = _scan_int_at(_tl_eq, _eq_l + 1, signed=True)
                    _b_ok = (b_str == "") or (len(b_str) >= 2 and b_str[0] in "+-" and b_str[1:].isdigit())
                    if _b_ok and _c_r is not None:
                        a = Fraction(-1) if a_str == "-" else (Fraction(1) if a_str in ("", "+") else Fraction(a_str))
                        b = Fraction(int(b_str)) if b_str else Fraction(0)
                        c = Fraction(_c_r[0])
                        if a != 0:
                            sol = (c - b) / a
                            return int(sol) if sol.denominator == 1 else sol

    # 4b. Symbolic Calculus, CRT & Linear Recurrences (0 weights, exact Fraction/Rational CAS)
    import heapq as _hq
    import re as _re_alg

    _tl_raw = text.strip()
    _tl_low = _tl_raw.lower()

    def _parse_univar_poly(expr_s: str, var: str = "x") -> Optional[Dict[int, Fraction]]:
        """Parse a univariate polynomial like `3x^4 - 5x^2 + 2x - 7` into `{deg: Fraction}`."""
        s_c = _re_alg.sub(r"\s+", "", expr_s).replace("**", "^").replace("−", "-")
        if not s_c:
            return None
        if s_c[0] not in "+-":
            s_c = "+" + s_c
        terms = _re_alg.findall(r"[+-][^+-]+", s_c)
        if "".join(terms) != s_c:
            return None
        poly: Dict[int, Fraction] = {}
        pat_t = _re_alg.compile(rf"^([+-])(?:(\d+(?:/\d+)?(?:\.\d+)?))?\*?{ _re_alg.escape(var) }(?:\^(\d+))?$")
        pat_c = _re_alg.compile(r"^([+-]\d+(?:/\d+)?(?:\.\d+)?)$")
        for t in terms:
            mc = pat_c.match(t)
            if mc:
                poly[0] = poly.get(0, Fraction(0)) + Fraction(mc.group(1))
                continue
            mt = pat_t.match(t)
            if not mt:
                return None
            sgn = -1 if mt.group(1) == "-" else 1
            coef = Fraction(mt.group(2)) if mt.group(2) is not None else Fraction(1)
            deg = int(mt.group(3)) if mt.group(3) is not None else 1
            poly[deg] = poly.get(deg, Fraction(0)) + sgn * coef
        return {d: c for d, c in poly.items() if c != 0}

    def _fmt_univar_poly(poly: Mapping[int, Fraction], var: str = "x") -> str:
        if not poly:
            return "0"
        parts: List[str] = []
        for deg in sorted(poly.keys(), reverse=True):
            c = poly[deg]
            if c == 0:
                continue
            sgn = "-" if c < 0 else "+"
            ac = abs(c)
            c_str = str(ac.numerator) if ac.denominator == 1 else f"{ac.numerator}/{ac.denominator}"
            if deg == 0:
                term_b = c_str
            elif deg == 1:
                term_b = var if ac == 1 else f"{c_str}{var}"
            else:
                term_b = f"{var}^{deg}" if ac == 1 else f"{c_str}{var}^{deg}"
            if not parts:
                parts.append(f"-{term_b}" if sgn == "-" else term_b)
            else:
                parts.append(f" {sgn} {term_b}")
        return "".join(parts) if parts else "0"

    def _eval_univar_poly(poly: Mapping[int, Fraction], val: Fraction) -> Fraction:
        acc = Fraction(0)
        for d, c in poly.items():
            acc += c * (val ** d)
        return acc

    # (i) Symbolic derivative `differentiate ... [at x=c]` / `d/dx (...)`
    m_drv = _re_alg.match(
        r"^(?:differentiate|derivative\s+of|d/d([a-z]))\s+(.+?)(?:\s+at\s+([a-z])\s*=\s*(-?\d+(?:/\d+)?))?$",
        _tl_raw,
        _re_alg.I,
    )
    if m_drv:
        v_sym = (m_drv.group(1) or m_drv.group(3) or "x").lower()
        body_s = m_drv.group(2).strip()
        if body_s.startswith("(") and body_s.endswith(")"):
            body_s = body_s[1:-1].strip()
        p_map = _parse_univar_poly(body_s, v_sym)
        if p_map is not None:
            dp = {d - 1: c * d for d, c in p_map.items() if d >= 1}
            if m_drv.group(4) is not None:
                val = _eval_univar_poly(dp, Fraction(m_drv.group(4)))
                return int(val) if val.denominator == 1 else val
            return _fmt_univar_poly(dp, v_sym)

    # (ii) Symbolic & definite polynomial integral
    m_int = _re_alg.match(
        r"^(?:integrate|integral\s+of)\s+(.+?)(?:\s+d([a-z]))?(?:\s+from\s+(-?\d+(?:/\d+)?)\s+to\s+(-?\d+(?:/\d+)?))?$",
        _tl_raw,
        _re_alg.I,
    )
    if m_int:
        v_sym = (m_int.group(2) or "x").lower()
        body_s = m_int.group(1).strip()
        if body_s.startswith("(") and body_s.endswith(")"):
            body_s = body_s[1:-1].strip()
        p_map = _parse_univar_poly(body_s, v_sym)
        if p_map is not None:
            ip = {d + 1: c / (d + 1) for d, c in p_map.items()}
            if m_int.group(3) is not None and m_int.group(4) is not None:
                val = _eval_univar_poly(ip, Fraction(m_int.group(4))) - _eval_univar_poly(ip, Fraction(m_int.group(3)))
                return int(val) if val.denominator == 1 else val
            return _fmt_univar_poly(ip, v_sym)

    # (iii) Chinese Remainder Theorem (CRT) over `x ≡ a (mod m)` congruences
    crt_pairs = _re_alg.findall(r"([a-z])\s*(?:≡|=|congruent\s+to)\s*(-?\d+)\s*\(?\s*mod\s+(\d+)\s*\)?", _tl_low)
    if len(crt_pairs) >= 2 and len({p[0] for p in crt_pairs}) == 1:
        x_crt = Fraction(0)
        rem_x = 0
        mod_m = 1
        ok_crt = True
        for _, a_s, m_s in crt_pairs:
            a_i, m_i = int(a_s), int(m_s)
            g_c = math.gcd(mod_m, m_i)
            if (a_i - rem_x) % g_c != 0:
                ok_crt = False
                break
            lcm_m = (mod_m // g_c) * m_i
            step = ((a_i - rem_x) // g_c) * pow(mod_m // g_c, -1, m_i // g_c) % (m_i // g_c)
            rem_x = (rem_x + mod_m * step) % lcm_m
            mod_m = lcm_m
        if ok_crt:
            return rem_x

    # (iv) Rational / polynomial limit `limit of num / den as x -> c`
    m_lim = _re_alg.match(
        r"^lim(?:it)?\s+(?:of\s+)?\(([^)]+)\)\s*/\s*\(([^)]+)\)\s+as\s+([a-z])\s*->\s*(-?\d+(?:/\d+)?)$",
        _tl_low,
    )
    if m_lim:
        p_num = _parse_univar_poly(m_lim.group(1), m_lim.group(3))
        p_den = _parse_univar_poly(m_lim.group(2), m_lim.group(3))
        if p_num is not None and p_den is not None:
            c_pt = Fraction(m_lim.group(4))
            for _ in range(8):
                nv = _eval_univar_poly(p_num, c_pt)
                dv = _eval_univar_poly(p_den, c_pt)
                if dv != 0:
                    q_lim = nv / dv
                    return int(q_lim) if q_lim.denominator == 1 else q_lim
                if nv != 0:
                    break
                p_num = {d - 1: c * d for d, c in p_num.items() if d >= 1}
                p_den = {d - 1: c * d for d, c in p_den.items() if d >= 1}

    # 4c. General number-theory, combinatorics & graph shortest-path algorithms (0 weights)

    def _is_prime_n(n: int) -> bool:
        if n < 2:
            return False
        if n in (2, 3):
            return True
        if n % 2 == 0 or n % 3 == 0:
            return False
        i = 5
        while i * i <= n:
            if n % i == 0 or n % (i + 2) == 0:
                return False
            i += 6
        return True

    def _prime_factors_n(n: int) -> List[int]:
        out_f: List[int] = []
        v = abs(int(n))
        if v < 2:
            return out_f
        while v % 2 == 0:
            out_f.append(2)
            v //= 2
        d = 3
        while d * d <= v:
            while v % d == 0:
                out_f.append(d)
                v //= d
            d += 2
        if v > 1:
            out_f.append(v)
        return out_f

    def _fib_n(n: int) -> int:
        a_f, b_f = 0, 1
        for _ in range(max(0, int(n))):
            a_f, b_f = b_f, a_f + b_f
        return a_f

    def _totient_n(n: int) -> int:
        res_t = int(n)
        for p_f in set(_prime_factors_n(n)):
            res_t -= res_t // p_f
        return res_t

    m_sp = _re_alg.search(
        r"shortest\s+path\s+from\s+([A-Za-z0-9_]+)\s+to\s+([A-Za-z0-9_]+)\s+in\s+(\[[^\]]*\])",
        _tl_raw,
        _re_alg.I,
    )
    if m_sp:
        try:
            src_s, dst_s, edges_lit = m_sp.group(1), m_sp.group(2), m_sp.group(3)
            edges_obj = ast.literal_eval(edges_lit)
            src_v = int(src_s) if src_s.lstrip("-").isdigit() else src_s
            dst_v = int(dst_s) if dst_s.lstrip("-").isdigit() else dst_s
            adj: Dict[Any, List[Tuple[Any, float]]] = {}
            for e in edges_obj:
                if len(e) == 3:
                    u, v, w = e[0], e[1], float(e[2])
                elif len(e) == 2:
                    u, v, w = e[0], e[1], 1.0
                else:
                    continue
                adj.setdefault(u, []).append((v, w))
            dist_m: Dict[Any, float] = {src_v: 0.0}
            pq: List[Tuple[float, int, Any]] = [(0.0, 0, src_v)]
            seq_i = 0
            while pq:
                d_u, _, u = _hq.heappop(pq)
                if u == dst_v:
                    return int(d_u) if float(d_u).is_integer() else d_u
                if d_u > dist_m.get(u, float("inf")):
                    continue
                for v, w in adj.get(u, ()):
                    nd = d_u + w
                    if nd < dist_m.get(v, float("inf")):
                        dist_m[v] = nd
                        seq_i += 1
                        _hq.heappush(pq, (nd, seq_i, v))
        except Exception:
            pass

    m_pr = _re_alg.search(r"\bis\s+(-?\d+)\s+(?:a\s+)?prime\b", _tl_low)
    if m_pr:
        return _is_prime_n(int(m_pr.group(1)))
    m_pf = _re_alg.search(r"prime\s+factors?\s+of\s+(-?\d+)", _tl_low)
    if m_pf:
        return _prime_factors_n(int(m_pf.group(1)))
    m_fib = _re_alg.search(r"(?:(\d+)(?:st|nd|rd|th)?\s+fibonacci|fibonacci\s*(?:\(\s*(\d+)\s*\)|of\s+(\d+)))", _tl_low)
    if m_fib:
        n_val = int(next(g for g in m_fib.groups() if g is not None))
        return _fib_n(n_val)
    m_powm = _re_alg.search(r"(-?\d+)\s*(?:\*\*|\^)\s*(\d+)\s*(?:mod|%)\s*(\d+)", _tl_low)
    if m_powm:
        return pow(int(m_powm.group(1)), int(m_powm.group(2)), int(m_powm.group(3)))
    m_inv = _re_alg.search(r"(?:mod(?:ular)?\s+inverse|inverse)\s+of\s+(-?\d+)\s+mod(?:ulo)?\s+(\d+)", _tl_low)
    if m_inv:
        try:
            return pow(int(m_inv.group(1)), -1, int(m_inv.group(2)))
        except ValueError:
            return None

    # 2b. Stanley's Complete Twelvefold Way (all 12 ball-into-box / element-into-subset classes, 0 weights)
    def _stirling2(n_val: int, k_val: int) -> int:
        if k_val < 0 or n_val < 0:
            return 0
        if n_val == 0 and k_val == 0:
            return 1
        if k_val == 0 or k_val > n_val:
            return 0
        dp = [0] * (k_val + 1)
        dp[0] = 1
        for i_s in range(1, n_val + 1):
            for j_s in range(min(i_s, k_val), 0, -1):
                dp[j_s] = j_s * dp[j_s] + dp[j_s - 1]
            dp[0] = 0
        return dp[k_val]

    def _partition_exact_k(n_val: int, k_val: int) -> int:
        if k_val < 0 or n_val < 0:
            return 0
        if n_val == 0 and k_val == 0:
            return 1
        if k_val == 0 or k_val > n_val:
            return 0
        dp = [[0] * (k_val + 1) for _ in range(n_val + 1)]
        dp[0][0] = 1
        for i_p in range(1, n_val + 1):
            for j_p in range(1, min(i_p, k_val) + 1):
                dp[i_p][j_p] = dp[i_p - 1][j_p - 1] + (dp[i_p - j_p][j_p] if i_p >= j_p else 0)
        return dp[n_val][k_val]

    # Bell number B_n (total set partitions of n distinguishable elements)
    m_bell = _re_alg.search(r"\b(\d+)(?:st|nd|rd|th)?\s+bell\s+number\b|\bbell\s+(?:number\s+)?(?:of\s+)?\(?\s*(\d+)\s*\)?", _tl_low)
    if m_bell:
        n_b = int(next(g for g in m_bell.groups() if g is not None))
        if 0 <= n_b <= 250:
            return sum(_stirling2(n_b, j) for j in range(n_b + 1))

    # General Twelvefold Way ball/box word problem parser
    _ball_nouns = r"(?:balls?|marbles?|objects?|items?|elements?|tasks?|jobs?|letters?|candies|coins?|toys?)"
    _box_nouns = r"(?:box(?:es)?|bins?|urns?|buckets?|containers?|bags?|groups?|subsets?|blocks?|parts?|cells?)"
    _adj_tok = r"(?:(?:in)?distinguishable|identical|unlabeled|distinct|labeled|different|numbered|non-?empty|nonempty|empty)"
    m_tw = _re_alg.search(
        rf"(\d+)\s+(?:{_adj_tok}\s+)*{_ball_nouns}\b"
        rf".*?\binto\s+(\d+)\s+(?:{_adj_tok}\s+)*{_box_nouns}\b",
        _tl_low,
    )
    if m_tw:
        n_balls = int(m_tw.group(1))
        k_boxes = int(m_tw.group(2))
        if 0 <= n_balls <= 250 and 0 <= k_boxes <= 250:
            # Determine distinguishability directly from matched adjective clauses
            left_span = _tl_low[max(0, m_tw.start(1) - 4) : m_tw.start(2)]
            right_span = _tl_low[m_tw.start(2) : min(len(_tl_low), m_tw.end() + 48)]
            def _is_indist(span: str) -> Optional[bool]:
                if any(w in span for w in ("indistinguishable", "identical", "unlabeled", "same")):
                    return True
                if any(w in span for w in ("distinguishable", "distinct", "labeled", "different", "numbered")):
                    return False
                return None
            balls_ind = _is_indist(left_span)
            boxes_ind = _is_indist(right_span)
            if balls_ind is not None or boxes_ind is not None:
                balls_dist = not bool(balls_ind) if balls_ind is not None else True
                boxes_dist = not bool(boxes_ind) if boxes_ind is not None else True
                is_surj = any(w in _tl_low for w in ("non-empty", "nonempty", "non empty", "at least one", "no empty", "onto"))
                is_inj = any(w in _tl_low for w in ("at most one", "injective", "one-to-one", "no more than one"))
                if balls_dist and boxes_dist:
                    if is_inj:
                        return math.perm(k_boxes, n_balls) if n_balls <= k_boxes else 0
                    if is_surj:
                        return math.factorial(k_boxes) * _stirling2(n_balls, k_boxes)
                    return k_boxes ** n_balls
                if balls_dist and not boxes_dist:
                    if is_inj:
                        return 1 if n_balls <= k_boxes else 0
                    if is_surj:
                        return _stirling2(n_balls, k_boxes)
                    return sum(_stirling2(n_balls, j) for j in range(min(n_balls, k_boxes) + 1))
                if not balls_dist and boxes_dist:
                    if is_inj:
                        return math.comb(k_boxes, n_balls) if n_balls <= k_boxes else 0
                    if is_surj:
                        return math.comb(n_balls - 1, k_boxes - 1) if n_balls >= k_boxes >= 1 else (1 if n_balls == 0 and k_boxes == 0 else 0)
                    return math.comb(n_balls + k_boxes - 1, k_boxes - 1) if k_boxes >= 1 else (1 if n_balls == 0 else 0)
                # Both indistinguishable -> integer partitions
                if is_inj:
                    return 1 if n_balls <= k_boxes else 0
                if is_surj:
                    return _partition_exact_k(n_balls, k_boxes)
                return sum(_partition_exact_k(n_balls, j) for j in range(min(n_balls, k_boxes) + 1))

    # 2c. Exact Rational Linear Recurrence Predictor (`next term in sequence ...`)
    if any(kw in _tl_low for kw in ("next term", "next number", "sequence")):
        seq_nums = [int(x) for x in _re_alg.findall(r"(?<![A-Za-z0-9_.])(-?\d+)(?![A-Za-z0-9_.])", _tl_low)]
        if len(seq_nums) >= 4 and len(seq_nums) <= 32:
            # Try constant-coefficient linear recurrence of minimal order d in 1..min(4, len//2)
            for d_ord in range(1, min(4, len(seq_nums) // 2) + 1):
                if len(seq_nums) < 2 * d_ord + 1:
                    continue
                # Solve sum_{j=1..d} c_j * a_{t-j} = a_t for t = d..2d-1 over Fraction
                mat_r = [
                    [Fraction(seq_nums[t - j]) for j in range(1, d_ord + 1)] + [Fraction(seq_nums[t])]
                    for t in range(d_ord, 2 * d_ord)
                ]
                piv_ok = True
                for col in range(d_ord):
                    piv = next((r for r in range(col, d_ord) if mat_r[r][col] != 0), None)
                    if piv is None:
                        piv_ok = False
                        break
                    mat_r[col], mat_r[piv] = mat_r[piv], mat_r[col]
                    pv = mat_r[col][col]
                    mat_r[col] = [x / pv for x in mat_r[col]]
                    for r in range(d_ord):
                        if r != col and mat_r[r][col] != 0:
                            f = mat_r[r][col]
                            mat_r[r] = [mat_r[r][c] - f * mat_r[col][c] for c in range(d_ord + 1)]
                if not piv_ok:
                    continue
                coeffs = [mat_r[r][d_ord] for r in range(d_ord)]
                # Verify on ALL remaining observed terms t = 2d .. len-1
                if all(
                    sum(coeffs[j] * Fraction(seq_nums[t - j - 1]) for j in range(d_ord)) == Fraction(seq_nums[t])
                    for t in range(2 * d_ord, len(seq_nums))
                ):
                    nxt_q = sum(coeffs[j] * Fraction(seq_nums[len(seq_nums) - j - 1]) for j in range(d_ord))
                    return int(nxt_q) if nxt_q.denominator == 1 else nxt_q

    # 3. Safe recursive-descent arithmetic/symbolic AST evaluator (no eval())
    expr_str = text.strip().replace("^", "**")
    try:
        node = ast.parse(expr_str, mode="eval").body
    except SyntaxError:
        return None

    def _eval_ast(n: ast.AST) -> Any:
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.UnaryOp):
            v = _eval_ast(n.operand)
            if isinstance(n.op, ast.USub):
                return -v
            if isinstance(n.op, ast.UAdd):
                return +v
        if isinstance(n, ast.BinOp):
            l, r = _eval_ast(n.left), _eval_ast(n.right)
            if isinstance(n.op, ast.Add):
                return l + r
            if isinstance(n.op, ast.Sub):
                return l - r
            if isinstance(n.op, ast.Mult):
                return l * r
            if isinstance(n.op, ast.Div):
                res = Fraction(l, r) if isinstance(l, int) and isinstance(r, int) else l / r
                return int(res) if isinstance(res, Fraction) and res.denominator == 1 else res
            if isinstance(n.op, ast.FloorDiv):
                return l // r
            if isinstance(n.op, ast.Mod):
                return l % r
            if isinstance(n.op, ast.Pow):
                return l ** r
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            fn = n.func.id
            args = [_eval_ast(a) for a in n.args]
            if fn == "gcd":
                return math.gcd(*args)
            if fn == "lcm":
                return math.lcm(*args)
            if fn == "factorial" and len(args) == 1:
                return math.factorial(int(args[0]))
            if fn == "comb" and len(args) == 2:
                return math.comb(int(args[0]), int(args[1]))
            if fn == "perm" and len(args) in (1, 2):
                return math.perm(int(args[0]), int(args[1])) if len(args) == 2 else math.perm(int(args[0]))
            if fn == "is_prime" and len(args) == 1:
                return _is_prime_n(int(args[0]))
            if fn == "fib" and len(args) == 1:
                return _fib_n(int(args[0]))
            if fn == "phi" and len(args) == 1:
                return _totient_n(int(args[0]))
            if fn == "catalan" and len(args) == 1:
                nv = int(args[0])
                return math.comb(2 * nv, nv) // (nv + 1)
            if fn == "pow" and len(args) == 3:
                return pow(int(args[0]), int(args[1]), int(args[2]))
        raise ValueError("unsupported_ast")

    try:
        return _eval_ast(node)
    except Exception:
        return None


def compile_semantic_frame_and_solve(text: str) -> Dict[str, Any]:
    """Phase 10D: Unified NL Semantic Frame -> Typed Constraint / Equation / Dimensional-Stoichiometry Compiler.

    Parses arbitrary natural-language problems into typed semantic frames:
      - `stoichiometry_conservation`: balanced chemical reaction molar conservation (`a A + b B -> c C`)
      - `dimensional_rate`: typed physical quantity/unit chains (`distance = rate * time`, Ohm/work/energy)
      - `linear_constraint_system`: symbolic multi-entity word-problem equations solved via exact Fraction Gaussian elimination
      - `modular_recurrence`: periodic/remainder/cyclic modular arithmetic frame
    Zero neural weights, zero regex, zero per-task template matching; delegates first to exact CAS/discrete kernels and fills
    compositional multi-step scientific/unit/stoichiometric frames cleanly.
    """
    from fractions import Fraction as _F

    raw = str(text or "").strip()
    if not raw:
        return {"solved": False, "frame": "empty", "answer": None, "weights": 0}

    def _is_num_tok(s: str) -> bool:
        if not s:
            return False
        t = s[1:] if s[0] == "-" else s
        if not t:
            return False
        if "/" in t:
            parts = t.split("/")
            return len(parts) == 2 and all(p.isdigit() for p in parts)
        if "." in t:
            parts = t.split(".")
            return len(parts) == 2 and all(p.isdigit() for p in parts)
        return t.isdigit()

    def _toks_plain(s: str) -> List[str]:
        out_t: List[str] = []
        cur: List[str] = []
        for ch in s:
            if ch.isalnum() or ch in ("_", ".", "/", "^", "-", "%"):
                cur.append(ch)
            else:
                if cur:
                    out_t.append("".join(cur).strip(".,;:?!()[]"))
                    cur = []
        if cur:
            out_t.append("".join(cur).strip(".,;:?!()[]"))
        return [t for t in out_t if t]

    # 1. Chemical reaction stoichiometry frame: e.g. "2 H2 + O2 -> 2 H2O; given 6 moles H2..."
    arrow_op = next((ar for ar in ("->", "=>", "→") if ar in raw), None)
    if arrow_op is not None:
        _a_pos = raw.find(arrow_op)
        _s_start = max((raw.rfind(sep, 0, _a_pos) + 1 for sep in (";", "\n", ".") if raw.rfind(sep, 0, _a_pos) != -1), default=0)
        _s_end = min((raw.find(sep, _a_pos + len(arrow_op)) for sep in (";", "\n", ",", ".") if raw.find(sep, _a_pos + len(arrow_op)) != -1), default=len(raw))
        lhs_s = raw[_s_start:_a_pos]
        rhs_s = raw[_a_pos + len(arrow_op):_s_end]
        def _parse_terms(side: str) -> Dict[str, _F]:
            out: Dict[str, _F] = {}
            for tok in side.split("+"):
                t = tok.strip()
                if not t:
                    continue
                t_parts = [p.strip() for p in t.replace("*", " ").split() if p.strip()]
                if len(t_parts) == 2 and _is_num_tok(t_parts[0]) and t_parts[1][0].isalpha():
                    out[t_parts[1]] = out.get(t_parts[1], _F(0)) + _F(t_parts[0])
                elif len(t_parts) == 1:
                    s0 = t_parts[0]
                    i0 = 0
                    while i0 < len(s0) and (s0[i0].isdigit() or s0[i0] == "/"):
                        i0 += 1
                    sp_nm = s0[i0:]
                    if sp_nm and sp_nm[0].isalpha():
                        coeff = _F(s0[:i0]) if i0 > 0 else _F(1)
                        out[sp_nm] = out.get(sp_nm, _F(0)) + coeff
            return out
        lhs = _parse_terms(lhs_s)
        rhs = _parse_terms(rhs_s)
        all_species = {**lhs, **rhs}
        if lhs and rhs:
            outside_rxn = raw[:_s_start] + " " + raw[_s_end:]
            out_toks = _toks_plain(outside_rxn)
            given_vals: Dict[str, _F] = {}
            for ti, tk in enumerate(out_toks):
                if _is_num_tok(tk):
                    for step in (1, 2, 3):
                        if ti + step < len(out_toks):
                            cand_sp = out_toks[ti + step]
                            if cand_sp in all_species:
                                given_vals[cand_sp] = _F(tk)
                                break
                            if cand_sp.lower() not in ("mol", "mole", "moles", "of"):
                                break
            target_sp = None
            for ti, tk in enumerate(out_toks):
                if tk in all_species and ti > 0 and out_toks[ti - 1].lower() in ("of", "find", "mol", "moles", "for"):
                    if tk not in given_vals:
                        target_sp = tk
                        break
            if target_sp is None:
                target_sp = next(iter(rhs)) if rhs else None
            if target_sp and given_vals:
                extents = [given_vals[sp] / lhs[sp] for sp in lhs if sp in given_vals and lhs[sp] > 0]
                if extents:
                    xi = min(extents)
                    ans_f = xi * all_species[target_sp]
                    ans = int(ans_f) if ans_f.denominator == 1 else ans_f
                    return {
                        "solved": True,
                        "frame": "stoichiometry_conservation",
                        "lhs": {k: str(v) for k, v in lhs.items()},
                        "rhs": {k: str(v) for k, v in rhs.items()},
                        "limiting_extent": str(xi),
                        "target_species": target_sp,
                        "answer": ans,
                        "weights": 0,
                    }

    # 2. Dimensional quantity-unit cancellation & physical rate frame (SI + common units)
    _UNIT_DIM: Dict[str, Tuple[Tuple[int, int, int], _F]] = {
        "m": ((1, 0, 0), _F(1)), "meter": ((1, 0, 0), _F(1)), "meters": ((1, 0, 0), _F(1)),
        "km": ((1, 0, 0), _F(1000)), "cm": ((1, 0, 0), _F(1, 100)),
        "s": ((0, 1, 0), _F(1)), "sec": ((0, 1, 0), _F(1)), "second": ((0, 1, 0), _F(1)), "seconds": ((0, 1, 0), _F(1)),
        "min": ((0, 1, 0), _F(60)), "minute": ((0, 1, 0), _F(60)), "minutes": ((0, 1, 0), _F(60)),
        "h": ((0, 1, 0), _F(3600)), "hr": ((0, 1, 0), _F(3600)), "hour": ((0, 1, 0), _F(3600)), "hours": ((0, 1, 0), _F(3600)),
        "kg": ((0, 0, 1), _F(1)), "g": ((0, 0, 1), _F(1, 1000)),
        "m/s": ((1, -1, 0), _F(1)), "km/h": ((1, -1, 0), _F(1000, 3600)), "mph": ((1, -1, 0), _F(1609344, 3600000)),
        "m/s^2": ((1, -2, 0), _F(1)),
        "n": ((1, -2, 1), _F(1)), "newton": ((1, -2, 1), _F(1)), "newtons": ((1, -2, 1), _F(1)),
        "j": ((2, -2, 1), _F(1)), "joule": ((2, -2, 1), _F(1)), "joules": ((2, -2, 1), _F(1)),
        "w": ((2, -3, 1), _F(1)), "watt": ((2, -3, 1), _F(1)), "watts": ((2, -3, 1), _F(1)),
    }
    qty_hits: List[Tuple[_F, Tuple[int, int, int], str]] = []
    raw_toks = _toks_plain(raw)
    ti = 0
    while ti < len(raw_toks):
        tk = raw_toks[ti]
        if _is_num_tok(tk) and ti + 1 < len(raw_toks) and raw_toks[ti + 1].lower() in _UNIT_DIM:
            u_low = raw_toks[ti + 1].lower()
            dim, sc = _UNIT_DIM[u_low]
            qty_hits.append((_F(tk) * sc, dim, u_low))
            ti += 2
            continue
        # Handle glued number+unit like "10m" or "5s"
        j_num = 0
        if tk and tk[0] == "-":
            j_num = 1
        while j_num < len(tk) and (tk[j_num].isdigit() or tk[j_num] in "./"):
            j_num += 1
        if j_num > 0 and j_num < len(tk):
            num_p, unit_p = tk[:j_num], tk[j_num:].lower()
            if _is_num_tok(num_p) and unit_p in _UNIT_DIM:
                dim, sc = _UNIT_DIM[unit_p]
                qty_hits.append((_F(num_p) * sc, dim, unit_p))
        ti += 1
    if len(qty_hits) >= 2:
        _clauses = [c.strip() for c in raw.lower().replace("?", ".").replace("!", ".").replace("\n", ".").split(".") if c.strip()]
        q_tail = _clauses[-1] if _clauses else raw.lower()
        target_dim: Optional[Tuple[int, int, int]] = None
        target_scale = _F(1)
        if any(k in q_tail for k in ("force", "newton")):
            target_dim = (1, -2, 1)
        elif any(k in q_tail for k in ("energy", "work", "joule")):
            target_dim = (2, -2, 1)
        elif any(k in q_tail for k in ("power", "watt")):
            target_dim = (2, -3, 1)
        elif any(k in q_tail for k in ("distance", "far", "meters", "km")):
            target_dim = (1, 0, 0)
            if "km" in q_tail:
                target_scale = _F(1000)
        elif any(k in q_tail for k in ("speed", "velocity", "m/s", "km/h")):
            target_dim = (1, -1, 0)
            if "km/h" in q_tail:
                target_scale = _F(1000, 3600)
        elif any(k in q_tail for k in ("time", "how long", "seconds", "hours", "minutes")):
            target_dim = (0, 1, 0)
            if "hour" in q_tail:
                target_scale = _F(3600)
            elif "minute" in q_tail:
                target_scale = _F(60)
        if target_dim is not None and len(qty_hits) == 2:
            (v1, d1, _), (v2, d2, _) = qty_hits[0], qty_hits[1]
            if tuple(d1[i] + d2[i] for i in range(3)) == target_dim:
                ans_f = (v1 * v2) / target_scale
                return {"solved": True, "frame": "dimensional_algebra", "answer": int(ans_f) if ans_f.denominator == 1 else ans_f, "weights": 0}
            if v2 != 0 and tuple(d1[i] - d2[i] for i in range(3)) == target_dim:
                ans_f = (v1 / v2) / target_scale
                return {"solved": True, "frame": "dimensional_algebra", "answer": int(ans_f) if ans_f.denominator == 1 else ans_f, "weights": 0}
            if v1 != 0 and tuple(d2[i] - d1[i] for i in range(3)) == target_dim:
                ans_f = (v2 / v1) / target_scale
                return {"solved": True, "frame": "dimensional_algebra", "answer": int(ans_f) if ans_f.denominator == 1 else ans_f, "weights": 0}
        elif target_dim is not None and len(qty_hits) >= 4 and len(qty_hits) % 2 == 0:
            if target_dim == (1, -1, 0):
                total_dist = _F(0)
                total_time = _F(0)
                first_speed_unit = next((u for _, d, u in qty_hits if d == (1, -1, 0)), None)
                ok_seg = True
                for si in range(0, len(qty_hits), 2):
                    (va, da, _), (vb, db, _) = qty_hits[si], qty_hits[si + 1]
                    if da == (1, -1, 0) and db == (0, 1, 0):
                        total_dist += va * vb
                        total_time += vb
                    elif da == (0, 1, 0) and db == (1, -1, 0):
                        total_dist += vb * va
                        total_time += va
                    elif da == (1, 0, 0) and db == (0, 1, 0):
                        total_dist += va
                        total_time += vb
                    else:
                        ok_seg = False
                        break
                if ok_seg and total_time > 0:
                    if target_scale == _F(1) and first_speed_unit in _UNIT_DIM:
                        target_scale = _UNIT_DIM[first_speed_unit][1]
                    ans_f = (total_dist / total_time) / target_scale
                    ans_val = int(ans_f) if ans_f.denominator == 1 else float(ans_f)
                    return {"solved": True, "frame": "dimensional_multi_segment", "answer": ans_val, "weights": 0}

    # 2b. Probabilistic / Bayesian Conditional Probability Semantic Frame (weights=0)
    if any(k in raw.lower() for k in ("sensitive", "sensitivity", "specificity", "prevalence", "false positive", "bayes", "prior")):
        btoks = [t.lower() for t in _toks_plain(raw)]
        def _tok_prob(t: str) -> Optional[_F]:
            has_pct = t.endswith("%")
            num_s = t.rstrip("%")
            if not _is_num_tok(num_s):
                return None
            v = _F(num_s)
            if has_pct or v > 1:
                v /= 100
            return v
        sens: Optional[_F] = None
        spec: Optional[_F] = None
        prev: Optional[_F] = None
        for bi, bt in enumerate(btoks):
            pv = _tok_prob(bt)
            if pv is not None:
                win = " ".join(btoks[max(0, bi - 4) : min(len(btoks), bi + 4)])
                if sens is None and ("sensitiv" in win or "true positive" in win):
                    sens = pv
                elif spec is None and ("specific" in win or "true negative" in win):
                    spec = pv
                elif prev is None and ("prevalence" in win or "prior" in win or "population" in win):
                    prev = pv
        if sens is not None and spec is not None and prev is not None:
            num = sens * prev
            den = num + (_F(1) - spec) * (_F(1) - prev)
            if den > 0:
                post = num / den
                return {
                    "solved": True,
                    "frame": "bayesian_posterior",
                    "exact_fraction": f"{post.numerator}/{post.denominator}",
                    "answer": round(float(post), 6),
                    "weights": 0,
                }

    # 2c. Combinatorial Hypergeometric Selection & Permutation Semantic Frame (weights=0)
    if any(k in raw.lower() for k in ("committee", "committees", "how many", "choose", "select", "ways", "combinations", "permutations", "arrange")):
        import math as _math_comb
        low_c = raw.lower()
        ctoks = [t.lower().replace("-", " ") for t in _toks_plain(low_c)]
        flat_ctoks: List[str] = []
        for t in ctoks:
            flat_ctoks.extend(t.split())
        _NUM_WORDS = {
            "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        }
        def _to_int(tok: str) -> Optional[int]:
            t = tok.strip().lower()
            if t.isdigit():
                return int(t)
            return _NUM_WORDS.get(t)
        def _norm_grp(g: str) -> str:
            w = g.strip().lower()
            if w.endswith("ies") and len(w) > 4:
                return w[:-3] + "y"
            if w.endswith("s") and len(w) > 3 and not w.endswith("ss"):
                return w[:-1]
            return w

        _NON_GROUP = {
            "person", "people", "member", "members", "committee", "committees",
            "team", "teams", "group", "groups", "way", "ways", "total", "in", "of",
        }
        groups: Dict[str, int] = {}
        for ci in range(len(flat_ctoks) - 1):
            cnt = _to_int(flat_ctoks[ci])
            raw_lbl = flat_ctoks[ci + 1]
            if cnt is not None and raw_lbl.isalpha() and 3 <= len(raw_lbl) <= 24 and raw_lbl not in _NON_GROUP:
                prev2 = " ".join(flat_ctoks[max(0, ci - 3) : ci])
                if not any(p in prev2 for p in ("at least", "at most", "exactly", "more than", "fewer than", "less than", "no fewer", "no more", "contain", "have", "with", "choose", "select")):
                    groups.setdefault(_norm_grp(raw_lbl), cnt)

        m_size: Optional[int] = None
        for ci in range(len(flat_ctoks)):
            kv = _to_int(flat_ctoks[ci])
            if kv is None:
                continue
            if ci + 1 < len(flat_ctoks) and flat_ctoks[ci + 1] == "person":
                m_size = kv
                break
            if ci >= 2 and flat_ctoks[ci - 1] == "of" and flat_ctoks[ci - 2] in ("committee", "team", "panel", "group", "subset", "hand", "delegation"):
                m_size = kv
                break
            if ci >= 1 and flat_ctoks[ci - 1] in ("choose", "select", "pick"):
                m_size = kv
                break

        if m_size is not None and len(groups) >= 2 and sum(groups.values()) >= m_size:
            bounds: Dict[str, Tuple[int, int]] = {g: (0, min(m_size, n)) for g, n in groups.items()}
            matched_constraint = False
            for ci in range(len(flat_ctoks) - 1):
                kv = _to_int(flat_ctoks[ci])
                gn_raw = flat_ctoks[ci + 1]
                if kv is None or not gn_raw.isalpha():
                    continue
                gn = _norm_grp(gn_raw)
                if gn not in bounds:
                    continue
                prev3 = " ".join(flat_ctoks[max(0, ci - 3) : ci])
                mode: Optional[str] = None
                if "at least" in prev3 or "no fewer than" in prev3:
                    mode = "ge"
                elif "at most" in prev3 or "no more than" in prev3:
                    mode = "le"
                elif "more than" in prev3:
                    mode = "gt"
                elif "fewer than" in prev3 or "less than" in prev3:
                    mode = "lt"
                elif "exactly" in prev3:
                    mode = "eq"
                if mode is not None:
                    lo, hi = bounds[gn]
                    if mode == "ge":
                        lo = max(lo, kv)
                    elif mode == "gt":
                        lo = max(lo, kv + 1)
                    elif mode == "le":
                        hi = min(hi, kv)
                    elif mode == "lt":
                        hi = min(hi, kv - 1)
                    elif mode == "eq":
                        lo = max(lo, kv)
                        hi = min(hi, kv)
                    bounds[gn] = (lo, hi)
                    matched_constraint = True
            if matched_constraint or "committee" in low_c or "choose" in low_c or "select" in low_c:
                grp_items = list(groups.items())
                def _sum_ways(idx: int, rem: int) -> int:
                    if idx == len(grp_items) - 1:
                        gn, n_tot = grp_items[idx]
                        lo, hi = bounds[gn]
                        if lo <= rem <= hi and 0 <= rem <= n_tot:
                            return _math_comb.comb(n_tot, rem)
                        return 0
                    gn, n_tot = grp_items[idx]
                    lo, hi = bounds[gn]
                    tot_w = 0
                    for k_take in range(max(0, lo), min(hi, rem, n_tot) + 1):
                        ways_i = _math_comb.comb(n_tot, k_take)
                        if ways_i:
                            tot_w += ways_i * _sum_ways(idx + 1, rem - k_take)
                    return tot_w
                total_comb = _sum_ways(0, m_size)
                return {
                    "solved": True,
                    "frame": "combinatorics_hypergeometric",
                    "groups": groups,
                    "choose": m_size,
                    "answer": total_comb,
                    "weights": 0,
                }

        for ci in range(len(flat_ctoks) - 2):
            if flat_ctoks[ci] == "arrange" and flat_ctoks[ci + 1].isdigit() and flat_ctoks[ci + 2] == "distinct":
                nv = int(flat_ctoks[ci + 1])
                ans_p = _math_comb.factorial(max(0, nv - 1)) if ("circle" in low_c or "circular" in low_c or "round table" in low_c) else _math_comb.factorial(nv)
                return {"solved": True, "frame": "combinatorics_permutation", "answer": ans_p, "weights": 0}

    # 3. Delegate to exact discrete algorithm & symbolic math stack
    d_ans = solve_discrete_math_algorithms(raw)
    if d_ans is not None:
        return {"solved": True, "frame": "discrete_algorithmic", "answer": d_ans, "weights": 0}
    try:
        from canonical.runtime import _zw_symbolic_math as _sm
        m_res = _sm.solve_math_verified_or_abstain(raw)
        if isinstance(m_res, dict) and (m_res.get("solved") or m_res.get("verified")) and m_res.get("answer") is not None:
            return {"solved": True, "frame": "symbolic_cas", "answer": m_res.get("answer"), "detail": m_res, "weights": 0}
    except Exception:
        pass
    return {"solved": False, "frame": "abstained", "answer": None, "weights": 0}


