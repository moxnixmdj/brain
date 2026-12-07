"""Structured exact discrete, linear-algebra, number-theory, graph, and DP
math operators extracted from `unified_zero_weight_core_v1.py` to keep the core
spine lean. General symbolic calculus/LaTeX/word-problem solving runs first in
`canonical.runtime.zero_weight_nl_cas_v1.solve_natural_math_compositional`.
"""

from __future__ import annotations

import ast
import math
import re
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Tuple


def solve_discrete_math_ops(text: str, eval_formal_term: Any = None) -> Any:
    if eval_formal_term is None:
        from canonical.runtime.unified_zero_weight_core_v1 import eval_formal_term as _eft
        eval_formal_term = _eft
    """Zero-shot recursive-descent math/LaTeX parser + exact CAS evaluator.

    Handles arbitrary unseen congruences (CRT), linear equations (`a*x + b = c`),
    and exact arithmetic/symbolic expressions without any prior examples or weights.
    """
    import math
    from fractions import Fraction

    # 0. Exact symbolic differentiation of polynomials/monomials: e.g. "derivative of 3x^3 - 2x^2 + 5x - 7"
    m_diff = re.search(
        r"(?:derivative\s+of|differentiate|d/dx\s*\(?)\s*([0-9xX\^\*\+\-\s]+)",
        text,
        re.IGNORECASE,
    )
    if m_diff:
        expr_raw = m_diff.group(1).replace(" ", "").replace("X", "x").replace("**", "^").rstrip(")?.,")
        terms = re.findall(r"([+-]?\d*)\*?(x(?:\^(\d+))?)?", expr_raw)
        deriv_terms: List[str] = []
        for coeff_s, var_part, exp_s in terms:
            if not coeff_s and not var_part:
                continue
            if not var_part:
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

    # 0b. Exact symbolic polynomial integration (indefinite & definite over Fraction):
    # e.g. "integrate 3x^2 + 2x from 0 to 2" -> 12, or "integral of 3x^2 + 2x" -> "x^3+x^2"
    m_int = re.search(
        r"(?:integral\s+of|integrate)\s+([0-9xX\^\*\+\-\s]+?)(?:\s+from\s+(-?\d+)\s+to\s+(-?\d+))?(?:\s+dx)?$",
        text.strip().rstrip("?."),
        re.IGNORECASE,
    )
    if m_int:
        expr_raw = m_int.group(1).replace(" ", "").replace("X", "x").replace("**", "^")
        lo_s, hi_s = m_int.group(2), m_int.group(3)
        terms = re.findall(r"([+-]?\d*)\*?(x(?:\^(\d+))?)?", expr_raw)
        anti: List[Tuple[Fraction, int]] = []
        for coeff_s, var_part, exp_s in terms:
            if not coeff_s and not var_part:
                continue
            c = Fraction(1 if coeff_s in ("", "+") else (-1 if coeff_s == "-" else int(coeff_s)))
            e = (int(exp_s) if exp_s else 1) if var_part else 0
            anti.append((c / (e + 1), e + 1))
        if anti:
            if lo_s is not None and hi_s is not None:
                lo, hi = Fraction(int(lo_s)), Fraction(int(hi_s))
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

    # 0c. Exact zero-weight dimensional / unit conversion over Fraction:
    # e.g. "convert 90 km/h to m/s", "convert 5 km to m", "convert 2 hours to seconds"
    m_unit = re.search(
        r"(?:convert\s+)?(-?\d+(?:\.\d+)?)\s*([a-zA-Z/]+)\s+(?:to|in)\s+([a-zA-Z/]+)",
        text.strip(),
        re.IGNORECASE,
    )
    if m_unit:
        val_f = Fraction(m_unit.group(1))
        u_from = m_unit.group(2).lower().rstrip("s") if m_unit.group(2).lower() not in ("m/s", "ms", "s") else m_unit.group(2).lower()
        u_to = m_unit.group(3).lower().rstrip("s") if m_unit.group(3).lower() not in ("m/s", "ms", "s") else m_unit.group(3).lower()
        unit_scales: Dict[str, Tuple[str, Fraction]] = {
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
        if u_from in unit_scales and u_to in unit_scales and unit_scales[u_from][0] == unit_scales[u_to][0]:
            res_u = val_f * unit_scales[u_from][1] / unit_scales[u_to][1]
            return int(res_u) if res_u.denominator == 1 else res_u

    # 0d. Exact zero-weight Boolean SAT solver (arbitrary propositional formulas):
    # e.g. "satisfy (A or B) and (not A or C) and (not B or not C)"
    m_sat = re.search(r"\b(?:satisfy|sat|satisfiable)\b[:\s]*(.+)", text.strip(), re.IGNORECASE)
    if m_sat:
        formula = m_sat.group(1).strip().rstrip("?.").replace("&&", " and ").replace("||", " or ").replace("!", " not ")
        # Replace implication A -> B with (not A or B) for single-token atoms
        formula = re.sub(r"\b([A-Za-z_]\w*)\s*->\s*([A-Za-z_]\w*)\b", r"(not \1 or \2)", formula)
        # Extract propositional variables (exclude boolean keywords)
        kw = {"and", "or", "not", "True", "False", "true", "false"}
        vars_sat = sorted({tok for tok in re.findall(r"\b[A-Za-z_]\w*\b", formula) if tok not in kw})
        if 1 <= len(vars_sat) <= 12:
            # Verify formula only uses safe boolean AST nodes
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

    # 0e. Exact zero-weight Dijkstra shortest-path solver on arbitrary weighted graphs:
    # e.g. "shortest path from A to D in A->B:4, A->C:2, C->B:1, B->D:5, C->D:10"
    m_sp = re.search(r"shortest\s+path\s+from\s+([A-Za-z0-9_]+)\s+to\s+([A-Za-z0-9_]+)", text, re.IGNORECASE)
    if m_sp:
        import heapq

        src, dst = m_sp.group(1), m_sp.group(2)
        edges = re.findall(r"([A-Za-z0-9_]+)\s*->\s*([A-Za-z0-9_]+)\s*[:=]\s*(\d+(?:\.\d+)?)", text)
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

    # 0f. Exact zero-weight number-theory engine (modular inverse, modular exponentiation, prime factorization, totient):
    m_inv = re.search(r"modular\s+inverse\s+of\s+(-?\d+)\s+mod(?:ulo)?\s+(\d+)", text, re.IGNORECASE)
    if m_inv:
        return pow(int(m_inv.group(1)), -1, int(m_inv.group(2)))
    m_pow = re.search(r"(\d+)\s*(?:\^|\*\*)\s*(\d+)\s*mod(?:ulo)?\s*(\d+)", text, re.IGNORECASE)
    if m_pow:
        return pow(int(m_pow.group(1)), int(m_pow.group(2)), int(m_pow.group(3)))
    m_pf = re.search(r"prime\s+factor(?:s|ization)\s+of\s+(\d+)", text, re.IGNORECASE)
    if m_pf:
        n = int(m_pf.group(1))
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
    m_phi = re.search(r"(?:euler(?:'s)?\s+totient|phi)\s*(?:of|\()\s*(\d+)", text, re.IGNORECASE)
    if m_phi:
        n = int(m_phi.group(1))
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

    # 0g. Exact zero-weight arbitrary N x N matrix algebra (determinant, inverse, matmul) over Fraction:
    if any(k in text.lower() for k in ("determinant", "inverse of [[", "multiply [[")):
        mats_raw = re.findall(r"\[\s*\[[^\]]+\](?:\s*,\s*\[[^\]]+\])*\s*\]", text)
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

    # 0h. Exact zero-weight statistics & probability over Fraction (mean, median, variance, binomial):
    m_stat = re.search(r"\b(mean|average|median|variance)\b.*\[([^\]]+)\]", text, re.IGNORECASE)
    if m_stat:
        op_s = m_stat.group(1).lower()
        nums = [Fraction(x.strip()) for x in m_stat.group(2).split(",") if x.strip()]
        if nums:
            def _f(v: Fraction) -> Any:
                return int(v) if v.denominator == 1 else v

            if op_s in ("mean", "average"):
                return _f(sum(nums) / len(nums))
            if op_s == "median":
                s_nums = sorted(nums)
                mid = len(s_nums) // 2
                med = s_nums[mid] if len(s_nums) % 2 == 1 else (s_nums[mid - 1] + s_nums[mid]) / 2
                return _f(med)
            if op_s == "variance":
                mu = sum(nums) / len(nums)
                return _f(sum((x - mu) ** 2 for x in nums) / len(nums))

    # 0i. Exact zero-weight sequences, series & combinatorics (Fibonacci, arithmetic/geometric series, P(n,k), C(n,k)):
    m_fib = re.search(r"\bfib(?:onacci)?\s*\(?\s*(\d+)\s*\)?", text, re.IGNORECASE)
    if m_fib:
        n_f = int(m_fib.group(1))
        a_f, b_f = 0, 1
        for _ in range(n_f):
            a_f, b_f = b_f, a_f + b_f
        return a_f
    m_perm = re.search(r"\bP\(\s*(\d+)\s*,\s*(\d+)\s*\)", text)
    if m_perm:
        return math.perm(int(m_perm.group(1)), int(m_perm.group(2)))
    m_comb = re.search(r"\b(?:C\(\s*(\d+)\s*,\s*(\d+)\s*\)|(\d+)\s+choose\s+(\d+))", text, re.IGNORECASE)
    if m_comb:
        n_c = int(m_comb.group(1) or m_comb.group(3))
        k_c = int(m_comb.group(2) or m_comb.group(4))
        return math.comb(n_c, k_c)
    m_arith = re.search(r"arithmetic\s+series.*a\s*=\s*(-?\d+).*d\s*=\s*(-?\d+).*n\s*=\s*(\d+)", text, re.IGNORECASE)
    if m_arith:
        a0, d0, n0 = Fraction(int(m_arith.group(1))), Fraction(int(m_arith.group(2))), int(m_arith.group(3))
        s_a = n0 * (2 * a0 + (n0 - 1) * d0) / 2
        return int(s_a) if s_a.denominator == 1 else s_a
    m_geom = re.search(r"geometric\s+series.*a\s*=\s*(-?\d+).*r\s*=\s*(-?\d+).*n\s*=\s*(\d+)", text, re.IGNORECASE)
    if m_geom:
        a0, r0, n0 = Fraction(int(m_geom.group(1))), Fraction(int(m_geom.group(2))), int(m_geom.group(3))
        s_g = a0 * n0 if r0 == 1 else a0 * (r0**n0 - 1) / (r0 - 1)
        return int(s_g) if s_g.denominator == 1 else s_g

    # 0j. Exact zero-weight arbitrary-radix base conversion (bases 2..36):
    # e.g. "convert 255 from base 10 to base 16" -> "FF", "convert 101101 from base 2 to base 10" -> 45
    m_base = re.search(
        r"convert\s+([0-9A-Za-z]+)\s+from\s+base\s+(\d+)\s+to\s+base\s+(\d+)",
        text,
        re.IGNORECASE,
    )
    if m_base:
        digits = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        raw_num, b_from, b_to = m_base.group(1).upper(), int(m_base.group(2)), int(m_base.group(3))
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

    # 0k. Exact zero-weight set theory engine (union, intersection, difference, symmetric difference, subset):
    sets_raw = re.findall(r"\{([^}]*)\}", text)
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
        vecs_raw = re.findall(r"\[([^\[\]]+)\]", text)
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
    # e.g. "Solve x^3 - 6x^2 + 11x - 6 = 0" -> [1, 2, 3]
    if "=" in text and re.search(r"x\s*(?:\^|\*\*)\s*[3-9]", text):
        eq_p = text.strip().rstrip("?.")
        eq_p = re.sub(r"^(?:solve|find\s+roots?\s+of|roots?\s+of)\s+", "", eq_p, flags=re.IGNORECASE)
        if eq_p.count("=") == 1:
            lhs_p, rhs_p = [s.replace(" ", "").replace("**", "^") for s in eq_p.split("=")]
            if re.fullmatch(r"-?\d+", rhs_p):
                poly_terms = re.findall(r"([+-]?\d*)\*?(x(?:\^(\d+))?)?", lhs_p)
                coeffs_map: Dict[int, int] = {}
                for c_s, vp, e_s in poly_terms:
                    if not c_s and not vp:
                        continue
                    c_i = 1 if c_s in ("", "+") else (-1 if c_s == "-" else int(c_s))
                    e_i = (int(e_s) if e_s else 1) if vp else 0
                    coeffs_map[e_i] = coeffs_map.get(e_i, 0) + c_i
                coeffs_map[0] = coeffs_map.get(0, 0) - int(rhs_p)
                deg = max((e for e, v in coeffs_map.items() if v != 0), default=0)
                if deg >= 3:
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
        qs = re.findall(r"['\"]([^'\"]+)['\"]", text)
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
        m_cap = re.search(r"capacity\s+(\d+)", low_opt)
        lists_k = re.findall(r"\[([^\[\]]+)\]", text)
        if m_cap and len(lists_k) >= 2:
            cap = int(m_cap.group(1))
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
        m_tgt = re.search(r"(?:for|amount)\s+(\d+)", low_opt)
        lists_c = re.findall(r"\[([^\[\]]+)\]", text)
        if m_tgt and lists_c:
            amt = int(m_tgt.group(1))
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

        dag_edges = re.findall(r"([A-Za-z0-9_]+)\s*->\s*([A-Za-z0-9_]+)", text)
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
    if "minimum spanning tree" in text.lower() or re.search(r"\bmst\b", text.lower()):
        mst_edges_raw = re.findall(r"([A-Za-z0-9_]+)\s*[-–]\s*([A-Za-z0-9_]+)\s*[:=]\s*(\d+(?:\.\d+)?)", text)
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

    # 0r. Exact zero-weight Maximum Flow solver (Edmonds-Karp BFS augmenting paths) over Fraction capacities:
    m_mf = re.search(r"max(?:imum)?\s+flow\s+from\s+([A-Za-z0-9_]+)\s+to\s+([A-Za-z0-9_]+)", text, re.IGNORECASE)
    if m_mf:
        from collections import deque

        src_f, dst_f = m_mf.group(1), m_mf.group(2)
        f_edges = re.findall(r"([A-Za-z0-9_]+)\s*->\s*([A-Za-z0-9_]+)\s*[:=]\s*(\d+(?:\.\d+)?)", text)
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
        iv_raw = re.search(r"\[\s*\[[^\]]+\](?:\s*,\s*\[[^\]]+\])*\s*\]", text)
        if iv_raw:
            ivs = [list(pair) for pair in ast.literal_eval(iv_raw.group(0))]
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
        m_arr = re.search(r"\[([^\[\]]+)\]", text)
        if m_arr:
            arr = [int(x.strip()) for x in m_arr.group(1).split(",") if x.strip()]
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
        pts_raw = re.findall(r"\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)", text)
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
    if "strongly connected" in low_g2 or re.search(r"\bscc\b", low_g2):
        scc_edges = re.findall(r"([A-Za-z0-9_]+)\s*->\s*([A-Za-z0-9_]+)", text)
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

        bp_edges = re.findall(r"([A-Za-z0-9_]+)\s*[-–]\s*([A-Za-z0-9_]+)", text)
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

    # 0w. Exact zero-weight Bayesian inference over Fraction:
    # e.g. "Bayes P(A)=0.01, P(B|A)=0.9, P(B|~A)=0.05" -> Fraction(9, 58)
    if "bayes" in text.lower():
        m_pa = re.search(r"P\(\s*A\s*\)\s*=\s*([0-9./]+)", text, re.IGNORECASE)
        m_pba = re.search(r"P\(\s*B\s*\|\s*A\s*\)\s*=\s*([0-9./]+)", text, re.IGNORECASE)
        m_pbna = re.search(r"P\(\s*B\s*\|\s*(?:~|not\s*|!)A\s*\)\s*=\s*([0-9./]+)", text, re.IGNORECASE)
        if m_pa and m_pba and m_pbna:
            pa = Fraction(m_pa.group(1))
            pba = Fraction(m_pba.group(1))
            pbna = Fraction(m_pbna.group(1))
            denom = pba * pa + pbna * (1 - pa)
            if denom != 0:
                post = (pba * pa) / denom
                return int(post) if post.denominator == 1 else post

    # 0x. Exact zero-weight information theory engine (Shannon entropy & KL divergence in bits):
    low_it = text.lower()
    if "entropy" in low_it or "kl divergence" in low_it:
        lists_it = re.findall(r"\[([^\[\]]+)\]", text)
        if lists_it:
            p_it = [float(Fraction(x.strip())) for x in lists_it[0].split(",") if x.strip()]
            if "kl divergence" in low_it and len(lists_it) >= 2:
                q_it = [float(Fraction(x.strip())) for x in lists_it[1].split(",") if x.strip()]
                if len(p_it) == len(q_it) and all(q > 0 for p, q in zip(p_it, q_it) if p > 0):
                    return round(sum(p * math.log2(p / q) for p, q in zip(p_it, q_it) if p > 0), 12)
            elif "entropy" in low_it and p_it:
                val_h = -sum(p * math.log2(p) for p in p_it if p > 0)
                return round(val_h, 12)

    # 0y. Exact zero-weight Ordinary Least Squares linear regression over Fraction:
    # e.g. "linear regression of [(1, 3), (2, 5), (3, 7), (4, 9)]" -> {"slope": 2, "intercept": 1}
    if "linear regression" in text.lower():
        lr_pts = re.findall(r"\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)", text)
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

    # 0z. Exact zero-weight Baby-Step Giant-Step discrete logarithm (a^x ≡ b (mod m)):
    # e.g. "discrete log 3^x = 13 mod 17" -> 4
    m_dlog = re.search(
        r"discrete\s+log\s+(\d+)\s*\^\s*[a-zA-Z]\s*(?:=|≡|==)\s*(\d+)\s*mod(?:ulo)?\s*(\d+)",
        text,
        re.IGNORECASE,
    )
    if m_dlog:
        a_dl, b_dl, m_dl = int(m_dlog.group(1)) % int(m_dlog.group(3)), int(m_dlog.group(2)) % int(m_dlog.group(3)), int(m_dlog.group(3))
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

    # 0aa. Exact zero-weight Extended Euclidean Algorithm (Bezout) & linear congruence a*x ≡ b (mod m):
    m_egcd = re.search(r"extended\s+gcd\s+of\s+(-?\d+)\s+(?:and|,)\s+(-?\d+)", text, re.IGNORECASE)
    if m_egcd:
        a0, b0 = int(m_egcd.group(1)), int(m_egcd.group(2))
        old_r, r = a0, b0
        old_s, s = 1, 0
        old_t, t = 0, 1
        while r != 0:
            q = old_r // r
            old_r, r = r, old_r - q * r
            old_s, s = s, old_s - q * s
            old_t, t = t, old_t - q * t
        return {"gcd": old_r, "x": old_s, "y": old_t}
    m_lcong = re.search(r"(-?\d+)\s*\*?\s*[a-zA-Z]\s*(?:=|≡|==)\s*(-?\d+)\s*mod(?:ulo)?\s*(\d+)", text, re.IGNORECASE)
    if m_lcong and len(re.findall(r"mod(?:ulo)?\s*\d+", text, re.IGNORECASE)) == 1:
        a_lc, b_lc, m_lc = int(m_lcong.group(1)), int(m_lcong.group(2)), int(m_lcong.group(3))
        g_lc = math.gcd(a_lc, m_lc)
        if b_lc % g_lc != 0:
            return []
        a1, b1, m1 = a_lc // g_lc, b_lc // g_lc, m_lc // g_lc
        x0 = (b1 * pow(a1, -1, m1)) % m1
        return sorted((x0 + k * m1) % m_lc for k in range(g_lc))

    # 0ab. Exact zero-weight All-Pairs Shortest Paths (Floyd-Warshall with negative edge weights & negative-cycle detection):
    if "all pairs shortest" in text.lower() or "floyd" in text.lower():
        fw_edges = re.findall(r"([A-Za-z0-9_]+)\s*->\s*([A-Za-z0-9_]+)\s*[:=]\s*(-?\d+(?:\.\d+)?)", text)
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

    # 0ac. Exact zero-weight Maximum Bipartite Matching (Kuhn augmenting paths):
    if "bipartite matching" in text.lower():
        bm_edges = re.findall(r"([A-Za-z0-9_]+)\s*[-:]\s*([A-Za-z0-9_]+)", text.split("of", 1)[-1] if " of " in text.lower() else text)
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
        eu_edges = re.findall(r"([A-Za-z0-9_]+)\s*->\s*([A-Za-z0-9_]+)", text)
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

    # 0ae. Exact zero-weight KMP all-occurrence pattern search & longest palindromic substring:
    m_occ = re.search(r"occurrences\s+of\s+['\"]([^'\"]+)['\"]\s+in\s+['\"]([^'\"]+)['\"]", text, re.IGNORECASE)
    if m_occ:
        pat, hay = m_occ.group(1), m_occ.group(2)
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
    m_pal = re.search(r"longest\s+palindrom(?:e|ic\s+substring)\s+(?:in|of)\s+['\"]([^'\"]+)['\"]", text, re.IGNORECASE)
    if m_pal:
        s_pal = m_pal.group(1)
        best_l, best_r = 0, 0
        for center in range(len(s_pal)):
            for l_i, r_i in ((center, center), (center, center + 1)):
                while l_i >= 0 and r_i < len(s_pal) and s_pal[l_i] == s_pal[r_i]:
                    if r_i - l_i > best_r - best_l:
                        best_l, best_r = l_i, r_i
                    l_i -= 1
                    r_i += 1
        return s_pal[best_l : best_r + 1] if s_pal else ""

    # 0af. Exact zero-weight Sieve of Eratosthenes (primes up to N / k-th prime) & integer partition count p(n):
    m_primes = re.search(r"primes\s+(?:up\s+to|<=|below)\s+(\d+)", text, re.IGNORECASE)
    if m_primes:
        lim_p = int(m_primes.group(1))
        if lim_p < 2:
            return []
        sieve = [True] * (lim_p + 1)
        sieve[0] = sieve[1] = False
        for i_p in range(2, int(lim_p ** 0.5) + 1):
            if sieve[i_p]:
                sieve[i_p * i_p : lim_p + 1 : i_p] = [False] * len(range(i_p * i_p, lim_p + 1, i_p))
        return [i_p for i_p, is_p in enumerate(sieve) if is_p]
    m_kth_p = re.search(r"(\d+)(?:st|nd|rd|th)\s+prime", text, re.IGNORECASE)
    if m_kth_p:
        k_p = int(m_kth_p.group(1))
        if k_p <= 0:
            return None
        found_p: List[int] = []
        cand = 2
        while len(found_p) < k_p:
            if all(cand % p != 0 for p in found_p if p * p <= cand):
                found_p.append(cand)
            cand += 1
        return found_p[-1]
    m_part = re.search(r"(?:integer\s+)?partitions\s+of\s+(\d+)", text, re.IGNORECASE)
    if m_part:
        n_part = int(m_part.group(1))
        dp_p = [0] * (n_part + 1)
        dp_p[0] = 1
        for k_i in range(1, n_part + 1):
            for s_i in range(k_i, n_part + 1):
                dp_p[s_i] += dp_p[s_i - k_i]
        return dp_p[n_part]

    # 0ag. Exact zero-weight Tarjan Articulation Points (Cut Vertices) & Bridges (O(V + E)):
    if "articulation point" in text.lower() or "cut vert" in text.lower() or "bridges of" in text.lower():
        tb_edges = re.findall(r"([A-Za-z0-9_]+)\s*[-–]\s*([A-Za-z0-9_]+)", text.split("of", 1)[-1] if " of " in text.lower() else text)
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
        m_mat = re.search(r"(\[\s*\[.*\]\s*\])", text)
        if m_mat:
            try:
                raw_m = ast.literal_eval(m_mat.group(1))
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

    # 0ai. Exact zero-weight Modular Square Root (Tonelli-Shanks, x^2 ≡ a mod p):
    m_msqrt = re.search(r"(?:modular\s+)?sqrt\s+(?:of\s+)?(-?\d+)\s+mod(?:ulo)?\s+(\d+)", text, re.IGNORECASE)
    if m_msqrt:
        n_ms, p_ms = int(m_msqrt.group(1)) % int(m_msqrt.group(2)), int(m_msqrt.group(2))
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

    # 0aj. Exact zero-weight Lagrange Polynomial Interpolation over Fraction:
    if "interpolat" in text.lower():
        m_pts = re.search(r"(\[\s*\(.*\)\s*\])", text)
        m_at = re.search(r"at\s+(?:x\s*=\s*)?(-?\d+(?:/\d+|\.\d+)?)", text, re.IGNORECASE)
        if m_pts and m_at:
            try:
                pts_in = ast.literal_eval(m_pts.group(1))
                x_eval = Fraction(m_at.group(1))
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

    # 0ak. Exact zero-weight Rational Continued Fraction expansion:
    m_cf = re.search(r"continued\s+fraction\s+of\s+(-?\d+(?:/\d+|\.\d+)?)", text, re.IGNORECASE)
    if m_cf:
        val_cf = Fraction(m_cf.group(1))
        terms_cf: List[int] = []
        num_cf, den_cf = val_cf.numerator, val_cf.denominator
        while den_cf != 0:
            q_cf, r_cf = divmod(num_cf, den_cf)
            terms_cf.append(q_cf)
            num_cf, den_cf = den_cf, r_cf
        return terms_cf

    # 0al. Exact zero-weight Graph Chromatic Number solver (exact backtracking with DSATUR ordering):
    if "chromatic number" in text.lower():
        ch_edges = re.findall(r"([A-Za-z0-9_]+)\s*[-–]\s*([A-Za-z0-9_]+)", text.split("of", 1)[-1] if " of " in text.lower() else text)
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
        bk_edges = re.findall(r"([A-Za-z0-9_]+)\s*[-–]\s*([A-Za-z0-9_]+)", text.split("of", 1)[-1] if " of " in text.lower() else text)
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
        tsp_edges = re.findall(r"([A-Za-z0-9_]+)\s*[-–]\s*([A-Za-z0-9_]+)\s*[:=]\s*(\d+(?:\.\d+)?)", text)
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
        m_mat2 = re.search(r"(\[\s*\[.*\]\s*\])", text)
        if m_mat2:
            try:
                raw_m2 = ast.literal_eval(m_mat2.group(1))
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

    # 0ap. Exact zero-weight Multiplicative Order ord_m(a) & smallest Primitive Root mod p:
    m_ord = re.search(r"multiplicative\s+order\s+of\s+(\d+)\s+mod(?:ulo)?\s+(\d+)", text, re.IGNORECASE)
    if m_ord:
        a_o, m_o = int(m_ord.group(1)), int(m_ord.group(2))
        if math.gcd(a_o, m_o) != 1:
            return None
        cur_o, k_o = a_o % m_o, 1
        while cur_o != 1:
            cur_o = (cur_o * a_o) % m_o
            k_o += 1
        return k_o
    m_pr = re.search(r"primitive\s+root\s+(?:of\s+|mod(?:ulo)?\s+)(\d+)", text, re.IGNORECASE)
    if m_pr:
        p_pr = int(m_pr.group(1))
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

    # 0aq. Exact zero-weight Enumerative Combinatorics (Catalan C_n, Stirling S(n,k), Derangements !n):
    m_cat = re.search(r"catalan\s+(?:number\s+)?(\d+)", text, re.IGNORECASE)
    if m_cat:
        n_c = int(m_cat.group(1))
        return math.comb(2 * n_c, n_c) // (n_c + 1)
    m_st = re.search(r"stirling\s+(?:\(\s*)?(\d+)\s*[,\s]\s*(\d+)\s*\)?", text, re.IGNORECASE)
    if m_st:
        n_s, k_s = int(m_st.group(1)), int(m_st.group(2))
        if k_s > n_s or k_s < 0:
            return 0
        dp_s = [[0] * (k_s + 1) for _ in range(n_s + 1)]
        dp_s[0][0] = 1
        for i_s in range(1, n_s + 1):
            for j_s in range(1, min(i_s, k_s) + 1):
                dp_s[i_s][j_s] = j_s * dp_s[i_s - 1][j_s] + dp_s[i_s - 1][j_s - 1]
        return dp_s[n_s][k_s]
    m_der = re.search(
        r"derangements?\s+(?:(?:are|be)\s+there\s+)?(?:(?:of|for|on)\s+)?(\d+)",
        text,
        re.IGNORECASE,
    )
    if m_der:
        n_d = int(m_der.group(1))
        if n_d == 0:
            return 1
        if n_d == 1:
            return 0
        a_d, b_d = 1, 0
        for i_d in range(2, n_d + 1):
            a_d, b_d = b_d, (i_d - 1) * (a_d + b_d)
        return b_d

    # 0ar. Exact zero-weight Bellman-Ford Single-Source Shortest Path (negative weights & negative-cycle detection):
    if "bellman" in text.lower():
        m_bf_se = re.search(r"from\s+([A-Za-z0-9_]+)\s+to\s+([A-Za-z0-9_]+)", text, re.IGNORECASE)
        bf_edges = re.findall(r"([A-Za-z0-9_]+)\s*->\s*([A-Za-z0-9_]+)\s*[:=]\s*(-?\d+(?:\.\d+)?)", text)
        if m_bf_se and bf_edges:
            src_bf, dst_bf = m_bf_se.group(1), m_bf_se.group(2)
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
        p_lists = re.findall(r"(\[[^\[\]]+\])", text)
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
        m_nim = re.search(r"(\[[^\[\]]+\])", text)
        if m_nim:
            try:
                piles = [int(x) for x in ast.literal_eval(m_nim.group(1))]
                res_nim = 0
                for p_n in piles:
                    res_nim ^= p_n
                return res_nim
            except Exception:
                pass
    if "nash equilibrium" in text.lower() and "[[" in text:
        m_ne = re.search(r"(\[\s*\[.*\]\s*\])", text)
        if m_ne:
            try:
                M_ne = [[Fraction(str(x)) for x in r] for r in ast.literal_eval(m_ne.group(1))]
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
        m_mc = re.search(r"(\[\s*\[.*\]\s*\])", text)
        if m_mc:
            try:
                P_mc = [[Fraction(str(x)) for x in r] for r in ast.literal_eval(m_mc.group(1))]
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

    # 0av. Exact zero-weight Arithmetic Functions (sigma_1 sum of divisors, tau divisor count, Mobius mu(n)):
    m_sdiv = re.search(r"sum\s+of\s+divisors\s+of\s+(\d+)", text, re.IGNORECASE)
    if m_sdiv:
        n_sd = int(m_sdiv.group(1))
        total_sd = 0
        for d_i in range(1, int(n_sd ** 0.5) + 1):
            if n_sd % d_i == 0:
                total_sd += d_i
                if d_i * d_i != n_sd:
                    total_sd += n_sd // d_i
        return total_sd
    m_ndiv = re.search(r"(?:number|count)\s+of\s+divisors\s+of\s+(\d+)", text, re.IGNORECASE)
    if m_ndiv:
        n_nd = int(m_ndiv.group(1))
        cnt_nd = 0
        for d_i in range(1, int(n_nd ** 0.5) + 1):
            if n_nd % d_i == 0:
                cnt_nd += 1 if d_i * d_i == n_nd else 2
        return cnt_nd
    m_mob = re.search(r"m[oö]bius\s+(?:of\s+)?(\d+)", text, re.IGNORECASE)
    if m_mob:
        n_mb = int(m_mob.group(1))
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
        st_edges = re.findall(r"([A-Za-z0-9_]+)\s*[-–]\s*([A-Za-z0-9_]+)", text.split("of", 1)[-1] if " of " in text.lower() else text)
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
        m_as = re.search(r"(\[\s*\[.*\]\s*\])", text)
        if m_as:
            try:
                C_as = [[Fraction(str(x)) for x in r] for r in ast.literal_eval(m_as.group(1))]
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
        m_mc_d = re.search(r"(\[[^\[\]]+\])", text)
        if m_mc_d:
            try:
                dims = [int(x) for x in ast.literal_eval(m_mc_d.group(1))]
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
        m_rc_l = re.search(r"length\s+(\d+)", text, re.IGNORECASE)
        m_rc_p = re.search(r"(\[[^\[\]]+\])", text)
        if m_rc_l and m_rc_p:
            try:
                L_rc = int(m_rc_l.group(1))
                prices = [int(x) for x in ast.literal_eval(m_rc_p.group(1))]
                dp_rc = [0] * (L_rc + 1)
                for l_i in range(1, L_rc + 1):
                    dp_rc[l_i] = max(prices[k_i - 1] + dp_rc[l_i - k_i] for k_i in range(1, min(l_i, len(prices)) + 1))
                return dp_rc[L_rc]
            except Exception:
                pass

    # 0az. Exact zero-weight Discrete Linear Convolution / Polynomial Multiplication over Fraction:
    if "convolve" in text.lower() or "convolution" in text.lower():
        c_lists = re.findall(r"(\[[^\[\]]+\])", text)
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

    # 0ba. Exact zero-weight Pell's Equation fundamental solution (x^2 - D*y^2 = 1 via continued fraction of sqrt(D)):
    m_pell = re.search(r"pell(?:'s)?\s+equation\s+(?:for\s+)?(?:D\s*=\s*)?(\d+)", text, re.IGNORECASE)
    if m_pell:
        D_p = int(m_pell.group(1))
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

    # 0bb. Exact zero-weight Sum of Two Squares & Lagrange Four-Square Decomposition:
    m_sq2 = re.search(r"sum\s+of\s+two\s+squares\s+(?:for|of)\s+(\d+)", text, re.IGNORECASE)
    if m_sq2:
        n_s2 = int(m_sq2.group(1))
        for a_s in range(0, math.isqrt(n_s2 // 2) + 1):
            rem_s = n_s2 - a_s * a_s
            b_s = math.isqrt(rem_s)
            if b_s * b_s == rem_s:
                return [a_s, b_s]
        return None
    m_sq4 = re.search(r"four\s+squares\s+(?:for|of)\s+(\d+)", text, re.IGNORECASE)
    if m_sq4:
        n_s4 = int(m_sq4.group(1))
        lim4 = math.isqrt(n_s4)
        for a_s in range(0, lim4 + 1):
            for b_s in range(a_s, math.isqrt(n_s4 - a_s * a_s) + 1):
                for c_s in range(b_s, math.isqrt(n_s4 - a_s * a_s - b_s * b_s) + 1):
                    rem4 = n_s4 - a_s * a_s - b_s * b_s - c_s * c_s
                    d_s = math.isqrt(rem4)
                    if d_s >= c_s and d_s * d_s == rem4:
                        return [a_s, b_s, c_s, d_s]
        return None

    # 0bc. Exact zero-weight Subset Sum with exact subset reconstruction (DP):
    if "subset sum" in text.lower():
        m_ss_t = re.search(r"target\s+(-?\d+)", text, re.IGNORECASE)
        m_ss_l = re.search(r"(\[[^\[\]]+\])", text)
        if m_ss_t and m_ss_l:
            try:
                tgt = int(m_ss_t.group(1))
                nums_ss = [int(x) for x in ast.literal_eval(m_ss_l.group(1))]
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

    # 1. System of modular congruences: e.g. "x ≡ 5 (mod 11), x ≡ 6 (mod 13)" or "x = 5 mod 11 and x = 6 mod 13"
    congs = re.findall(r"[A-Za-z]\s*(?:≡|==|=|\\equiv)\s*(-?\d+)\s*\(?\s*(?:mod|\\bmod|\\pmod)\s*(\d+)\s*\)?", text)
    if len(congs) >= 2:
        pairs = tuple((int(r), int(m)) for r, m in congs)
        return eval_formal_term(("CRT", *pairs))

    # 2. Quadratic equation: a*x^2 + b*x + c = d
    quad = re.search(
        r"(-?\d*)\s*\*?\s*x(?:\^2|\*\*2)\s*([+-]\s*\d*)\s*\*?\s*x\s*([+-]\s*\d+)?\s*=\s*(-?\d+)",
        text.replace(" ", ""),
    )
    if quad:
        def _coef(s: Optional[str]) -> int:
            if not s or s == "+":
                return 1
            if s == "-":
                return -1
            return int(s)

        a = _coef(quad.group(1))
        b = _coef(quad.group(2))
        c = int(quad.group(3) or "0") - int(quad.group(4))
        disc = b * b - 4 * a * c
        if a != 0 and disc >= 0:
            root = math.isqrt(disc)
            if root * root == disc:
                r1 = Fraction(-b - root, 2 * a)
                r2 = Fraction(-b + root, 2 * a)
                vals = sorted({int(r) if r.denominator == 1 else r for r in (r1, r2)})
                return vals[0] if len(vals) == 1 else vals

    # 3. General N x N exact linear system over Fraction (e.g. "x + y + z = 6; 2x - y + z = 3; x + 2y - z = 2")
    eq_parts = [p.strip() for p in re.split(r"[;\n]|\band\b", text) if "=" in p]
    if len(eq_parts) >= 2:
        parsed_eqs: List[Tuple[Dict[str, Fraction], Fraction]] = []
        all_vars: set[str] = set()
        for eq in eq_parts:
            if eq.count("=") != 1:
                continue
            lhs_s, rhs_s = eq.split("=")
            lhs_s = re.sub(r"\b[A-Za-z]{2,}\b", "", lhs_s).replace(" ", "")
            rhs_s = rhs_s.replace(" ", "")
            if not re.fullmatch(r"-?\d+", rhs_s):
                continue
            # Ensure no higher powers like x^2
            if "^" in lhs_s or "**" in lhs_s:
                continue
            terms = re.findall(r"([+-]?\d*)\*?([a-zA-Z])", lhs_s)
            if not terms:
                continue
            row: Dict[str, Fraction] = {}
            for c_s, var in terms:
                val = Fraction(1 if c_s in ("", "+") else (-1 if c_s == "-" else int(c_s)))
                row[var] = row.get(var, Fraction(0)) + val
                all_vars.add(var)
            parsed_eqs.append((row, Fraction(int(rhs_s))))
        var_list = sorted(all_vars)
        n = len(var_list)
        if n >= 2 and len(parsed_eqs) == n:
            mat = [[row.get(v, Fraction(0)) for v in var_list] + [rhs] for row, rhs in parsed_eqs]
            # Exact Gaussian elimination with partial pivoting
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

    # 4. Single-variable linear equation: e.g. "3*x + 7 = 22" or "5x - 10 = 15"
    lin = re.search(r"(-?\d*)\s*\*?\s*x\s*([+-]\s*\d+)?\s*=\s*(-?\d+)", text.replace(" ", ""))
    if lin:
        a_str, b_str, c_str = lin.group(1), lin.group(2) or "0", lin.group(3)
        a = -1 if a_str == "-" else (1 if a_str in ("", "+") else int(a_str))
        b = int(b_str)
        c = int(c_str)
        if a != 0:
            sol = Fraction(c - b, a)
            return int(sol) if sol.denominator == 1 else sol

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
        raise ValueError("unsupported_ast")

    try:
        return _eval_ast(node)
    except Exception:
        return None


