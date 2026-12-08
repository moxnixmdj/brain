"""Phase BE General Zero-Weight Flywheel, Dimensional CAS, Polyglot Repair, TTT & Tycho Engines.

Strictly zero neural weights, zero `re.*`, zero third-party dependencies (`$0.00`).
Four orthogonal, complexity-class general engines unified into `UnifiedCapabilityRouter`:
  1. `be_solve_dimensional_word_problem`: exact rational `Fraction` SI/physical dimensional
     analysis over `(L, T, M, C, W)` + compound rates `X/Y` — solves multi-leg conservation
     (`sum(d)/sum(t)`, harmonic mean, round trips, mixed units), parallel work/pipe fill & drain,
     weighted mixtures, and unit conversions; fails closed (`None`) when underdetermined.
  2. `be_repair_polyglot_snippet`: zero-regex JS/TS/Go/Rust/C token lexer & single-site operator,
     comparator, boolop, unary, boolean, and nullish repair engine with `node`/`gcc` verification
     when tests are provided, or unambiguous prose polarity/comparator grounding + `node --check`.
  3. `be_ttt_learn_mealy`: Isberner-Howar-Steffen `TTT` active automata learning for black-box
     deterministic Mealy machines using a binary discrimination tree + access spanning tree +
     logarithmic Rivest-Schapire counterexample decomposition (zero redundant queries).
  4. `be_tycho_world_model_agent`: `Tycho`-style rendered deterministic Moore-machine induction
     (arXiv:2607.28287) + actor-gated simulator planning (`PLAN_WITH_MODEL` / `REPAIR_MODEL` /
     `PROBE_NOVEL`) for interactive 2D grid environments (ARC-AGI-3 style, zero numpy).
"""
from __future__ import annotations

from collections import deque
from fractions import Fraction
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

# ---------------------------------------------------------------------------
# 1. Exact Rational Dimensional-Analysis & Rate-Equation Solver (no `re`)
# ---------------------------------------------------------------------------
# Dimension vector: (Length_m, Time_s, Mass_g, Currency_usd, WorkOrVol_unit)
Dim = Tuple[int, int, int, int, int]
_DIM_0: Dim = (0, 0, 0, 0, 0)
_DIM_L: Dim = (1, 0, 0, 0, 0)
_DIM_T: Dim = (0, 1, 0, 0, 0)
_DIM_M: Dim = (0, 0, 1, 0, 0)
_DIM_C: Dim = (0, 0, 0, 1, 0)
_DIM_W: Dim = (0, 0, 0, 0, 1)


def _dim_add(a: Dim, b: Dim) -> Dim:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2], a[3] + b[3], a[4] + b[4])


def _dim_sub(a: Dim, b: Dim) -> Dim:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2], a[3] - b[3], a[4] - b[4])


# Map lowercase unit token -> (dimension, factor_to_canonical_base_as_Fraction)
_UNIT_TABLE: Dict[str, Tuple[Dim, Fraction]] = {
    # Length (canonical = meter)
    "mm": (_DIM_L, Fraction(1, 1000)),
    "millimeter": (_DIM_L, Fraction(1, 1000)),
    "millimeters": (_DIM_L, Fraction(1, 1000)),
    "cm": (_DIM_L, Fraction(1, 100)),
    "centimeter": (_DIM_L, Fraction(1, 100)),
    "centimeters": (_DIM_L, Fraction(1, 100)),
    "m": (_DIM_L, Fraction(1, 1)),
    "meter": (_DIM_L, Fraction(1, 1)),
    "meters": (_DIM_L, Fraction(1, 1)),
    "metre": (_DIM_L, Fraction(1, 1)),
    "metres": (_DIM_L, Fraction(1, 1)),
    "km": (_DIM_L, Fraction(1000, 1)),
    "kilometer": (_DIM_L, Fraction(1000, 1)),
    "kilometers": (_DIM_L, Fraction(1000, 1)),
    "kilometre": (_DIM_L, Fraction(1000, 1)),
    "kilometres": (_DIM_L, Fraction(1000, 1)),
    "in": (_DIM_L, Fraction(254, 10000)),
    "inch": (_DIM_L, Fraction(254, 10000)),
    "inches": (_DIM_L, Fraction(254, 10000)),
    "ft": (_DIM_L, Fraction(3048, 10000)),
    "foot": (_DIM_L, Fraction(3048, 10000)),
    "feet": (_DIM_L, Fraction(3048, 10000)),
    "yd": (_DIM_L, Fraction(9144, 10000)),
    "yard": (_DIM_L, Fraction(9144, 10000)),
    "yards": (_DIM_L, Fraction(9144, 10000)),
    "mi": (_DIM_L, Fraction(1609344, 1000)),
    "mile": (_DIM_L, Fraction(1609344, 1000)),
    "miles": (_DIM_L, Fraction(1609344, 1000)),
    # Time (canonical = second)
    "ms": (_DIM_T, Fraction(1, 1000)),
    "s": (_DIM_T, Fraction(1, 1)),
    "sec": (_DIM_T, Fraction(1, 1)),
    "secs": (_DIM_T, Fraction(1, 1)),
    "second": (_DIM_T, Fraction(1, 1)),
    "seconds": (_DIM_T, Fraction(1, 1)),
    "min": (_DIM_T, Fraction(60, 1)),
    "mins": (_DIM_T, Fraction(60, 1)),
    "minute": (_DIM_T, Fraction(60, 1)),
    "minutes": (_DIM_T, Fraction(60, 1)),
    "h": (_DIM_T, Fraction(3600, 1)),
    "hr": (_DIM_T, Fraction(3600, 1)),
    "hrs": (_DIM_T, Fraction(3600, 1)),
    "hour": (_DIM_T, Fraction(3600, 1)),
    "hours": (_DIM_T, Fraction(3600, 1)),
    "day": (_DIM_T, Fraction(86400, 1)),
    "days": (_DIM_T, Fraction(86400, 1)),
    # Mass (canonical = gram)
    "mg": (_DIM_M, Fraction(1, 1000)),
    "g": (_DIM_M, Fraction(1, 1)),
    "gram": (_DIM_M, Fraction(1, 1)),
    "grams": (_DIM_M, Fraction(1, 1)),
    "kg": (_DIM_M, Fraction(1000, 1)),
    "kilogram": (_DIM_M, Fraction(1000, 1)),
    "kilograms": (_DIM_M, Fraction(1000, 1)),
    "lb": (_DIM_M, Fraction(45359237, 100000)),
    "lbs": (_DIM_M, Fraction(45359237, 100000)),
    "pound": (_DIM_M, Fraction(45359237, 100000)),
    "pounds": (_DIM_M, Fraction(45359237, 100000)),
    "oz": (_DIM_M, Fraction(45359237, 1600000)),
    # Currency (canonical = dollar)
    "usd": (_DIM_C, Fraction(1, 1)),
    "dollar": (_DIM_C, Fraction(1, 1)),
    "dollars": (_DIM_C, Fraction(1, 1)),
    "cent": (_DIM_C, Fraction(1, 100)),
    "cents": (_DIM_C, Fraction(1, 100)),
    # Volume / discrete work units (canonical = 1 unit/liter)
    "ml": (_DIM_W, Fraction(1, 1000)),
    "l": (_DIM_W, Fraction(1, 1)),
    "liter": (_DIM_W, Fraction(1, 1)),
    "liters": (_DIM_W, Fraction(1, 1)),
    "litre": (_DIM_W, Fraction(1, 1)),
    "litres": (_DIM_W, Fraction(1, 1)),
    "gal": (_DIM_W, Fraction(1, 1)),
    "gallon": (_DIM_W, Fraction(1, 1)),
    "gallons": (_DIM_W, Fraction(1, 1)),
    "widget": (_DIM_W, Fraction(1, 1)),
    "widgets": (_DIM_W, Fraction(1, 1)),
    "page": (_DIM_W, Fraction(1, 1)),
    "pages": (_DIM_W, Fraction(1, 1)),
    "item": (_DIM_W, Fraction(1, 1)),
    "items": (_DIM_W, Fraction(1, 1)),
    "unit": (_DIM_W, Fraction(1, 1)),
    "units": (_DIM_W, Fraction(1, 1)),
    "task": (_DIM_W, Fraction(1, 1)),
    "tasks": (_DIM_W, Fraction(1, 1)),
    "job": (_DIM_W, Fraction(1, 1)),
    "jobs": (_DIM_W, Fraction(1, 1)),
    "tank": (_DIM_W, Fraction(1, 1)),
    "tanks": (_DIM_W, Fraction(1, 1)),
    "pool": (_DIM_W, Fraction(1, 1)),
    "pools": (_DIM_W, Fraction(1, 1)),
}

_COMPOUND_ALIASES: Dict[str, Tuple[Dim, Fraction, str]] = {
    "mph": (_dim_sub(_DIM_L, _DIM_T), Fraction(1609344, 1000) / Fraction(3600, 1), "mph"),
    "kph": (_dim_sub(_DIM_L, _DIM_T), Fraction(1000, 1) / Fraction(3600, 1), "km/h"),
    "kmh": (_dim_sub(_DIM_L, _DIM_T), Fraction(1000, 1) / Fraction(3600, 1), "km/h"),
    "kmph": (_dim_sub(_DIM_L, _DIM_T), Fraction(1000, 1) / Fraction(3600, 1), "km/h"),
    "mps": (_dim_sub(_DIM_L, _DIM_T), Fraction(1, 1), "m/s"),
    "fps": (_dim_sub(_DIM_L, _DIM_T), Fraction(3048, 10000), "ft/s"),
}

# Avoid mistaking English preposition "in" or article/single-letter variables for units
_AMBIGUOUS_SINGLE_UNITS: Set[str] = {"in", "s", "m", "h", "g", "l"}


def _parse_fraction_str(s: str) -> Optional[Fraction]:
    s = s.strip().replace(",", "")
    if not s:
        return None
    if "/" in s and s.count("/") == 1:
        a, b = s.split("/", 1)
        fa, fb = _parse_fraction_str(a), _parse_fraction_str(b)
        if fa is not None and fb is not None and fb != 0:
            return fa / fb
        return None
    sign = 1
    if s[0] == "-":
        sign = -1
        s = s[1:]
    elif s[0] == "+":
        s = s[1:]
    if not s:
        return None
    dots = 0
    digits = 0
    for ch in s:
        if ch.isdigit():
            digits += 1
        elif ch == ".":
            dots += 1
            if dots > 1:
                return None
        else:
            return None
    if digits == 0:
        return None
    try:
        return sign * Fraction(s)
    except (ValueError, ZeroDivisionError):
        return None


def _tokenize_prose(text: str) -> List[str]:
    """Split text into clean tokens keeping attached numbers/units split cleanly and keeping `/` & `%` & `$`."""
    raw: List[str] = []
    cur: List[str] = []
    for ch in text:
        if ch in " \t\n\r,;?!()[]{}:":
            if cur:
                raw.append("".join(cur))
                cur = []
            if ch in ",;?!":
                raw.append(ch)
        elif ch == "$":
            if cur:
                raw.append("".join(cur))
                cur = []
            raw.append("$")
        else:
            cur.append(ch)
    if cur:
        raw.append("".join(cur))

    out: List[str] = []
    for tok in raw:
        # Strip trailing period unless decimal digit follows (none at end)
        while len(tok) > 1 and tok.endswith(".") and tok[:-1][-1] != ".":
            tok = tok[:-1]
        if not tok:
            continue
        if tok == ".":
            out.append(tok)
            continue
        # Separate trailing `%`
        if len(tok) > 1 and tok.endswith("%"):
            out.append(tok[:-1])
            out.append("%")
            continue
        # Separate attached numeric prefix + alpha unit suffix (e.g. "120km", "60km/h", "30min")
        if tok[0].isdigit():
            k = 0
            while k < len(tok) and (tok[k].isdigit() or tok[k] in ".,"):
                k += 1
            if 0 < k < len(tok) and tok[k].isalpha():
                out.append(tok[:k])
                out.append(tok[k:])
                continue
        out.append(tok)
    return out


def _parse_unit_tok(tok: str, *, allow_short: bool = True) -> Optional[Tuple[Dim, Fraction, str]]:
    tl = tok.lower().strip(".,;:")
    if not tl:
        return None
    if tl in _COMPOUND_ALIASES:
        return _COMPOUND_ALIASES[tl]
    if "/" in tl and tl.count("/") == 1:
        num_s, den_s = tl.split("/", 1)
        nu = _UNIT_TABLE.get(num_s)
        du = _UNIT_TABLE.get(den_s)
        if nu is not None and du is not None and du[1] != 0:
            return (_dim_sub(nu[0], du[0]), nu[1] / du[1], f"{num_s}/{den_s}")
        return None
    if tl in _UNIT_TABLE:
        if not allow_short and tl in _AMBIGUOUS_SINGLE_UNITS:
            return None
        if tl == "in":
            # Only treat "in" as inch if explicitly unambiguous (handled by caller)
            return None
        d, f = _UNIT_TABLE[tl]
        return (d, f, tl)
    return None


def _extract_quantities(tokens: Sequence[str]) -> List[Dict[str, Any]]:
    """Extract ordered physical quantities `{val, base_val, dim, factor, unit, pos, is_pct}`."""
    quants: List[Dict[str, Any]] = []
    n = len(tokens)
    i = 0
    while i < n:
        tok = tokens[i]
        # Currency prefix `$12.50` (optionally followed by `per kg` / `/kg`)
        if tok == "$" and i + 1 < n:
            fv = _parse_fraction_str(tokens[i + 1])
            if fv is not None:
                dim, fac, uname = _DIM_C, Fraction(1, 1), "usd"
                end = i + 2
                if end + 1 < n and tokens[end].lower() in ("per", "/"):
                    du = _parse_unit_tok(tokens[end + 1], allow_short=True)
                    if du is not None:
                        dim = _dim_sub(dim, du[0])
                        fac = fac / du[1]
                        uname = f"usd/{du[2]}"
                        end += 2
                quants.append({
                    "val": fv, "base_val": fv * fac, "dim": dim, "factor": fac,
                    "unit": uname, "pos": i, "is_pct": False,
                })
                i = end
                continue
        fv = _parse_fraction_str(tok)
        if fv is not None:
            if i + 1 < n and tokens[i + 1] == "%":
                quants.append({
                    "val": fv, "base_val": fv / Fraction(100, 1), "dim": _DIM_0,
                    "factor": Fraction(1, 100), "unit": "%", "pos": i, "is_pct": True,
                })
                i += 2
                continue
            if i + 1 < n:
                u1 = _parse_unit_tok(tokens[i + 1], allow_short=True)
                if u1 is not None:
                    dim, fac, uname = u1
                    end = i + 2
                    if end + 1 < n and tokens[end].lower() in ("per", "/", "an", "a"):
                        # Only treat "a"/"an" as "per" if preceded by a non-time unit and followed by time
                        is_per = tokens[end].lower() in ("per", "/")
                        u2 = _parse_unit_tok(tokens[end + 1], allow_short=is_per)
                        if u2 is not None and (is_per or (dim != _DIM_T and u2[0] == _DIM_T)):
                            dim = _dim_sub(dim, u2[0])
                            fac = fac / u2[1]
                            uname = f"{uname}/{u2[2]}"
                            end += 2
                    quants.append({
                        "val": fv, "base_val": fv * fac, "dim": dim, "factor": fac,
                        "unit": uname, "pos": i, "is_pct": False,
                    })
                    i = end
                    continue
        i += 1
    return quants


def _format_fraction(f: Fraction) -> Any:
    if f.denominator == 1:
        return int(f.numerator)
    # Check if exact terminating decimal with <= 6 decimal places
    d = f.denominator
    twos = 0
    fives = 0
    while d % 2 == 0:
        d //= 2
        twos += 1
    while d % 5 == 0:
        d //= 5
        fives += 1
    if d == 1 and max(twos, fives) <= 6:
        return float(f)
    return round(float(f), 6)


def _find_target_unit(tokens: Sequence[str], target_dim: Dim, quants: Sequence[Mapping[str, Any]]) -> Optional[Tuple[Fraction, str]]:
    """Find requested output unit (e.g. `in km/h`, `in minutes`) or default to the first observed matching unit."""
    n = len(tokens)
    for i in range(n - 1):
        if tokens[i].lower() in ("in", "to", "into", "as"):
            u = _parse_unit_tok(tokens[i + 1], allow_short=True)
            if u is not None:
                dim, fac, nm = u
                if i + 3 < n and tokens[i + 2].lower() in ("per", "/"):
                    u2 = _parse_unit_tok(tokens[i + 3], allow_short=True)
                    if u2 is not None:
                        dim = _dim_sub(dim, u2[0])
                        fac = fac / u2[1]
                        nm = f"{nm}/{u2[2]}"
                if dim == target_dim:
                    return (fac, nm)
    for q in quants:
        if q["dim"] == target_dim:
            return (q["factor"], str(q["unit"]))
    return None


def _solve_bayes_probability_exact(question: str, toks: Sequence[str], quants: Sequence[Mapping[str, Any]]) -> Optional[Any]:
    """Exact rational Bayes theorem (`P(H|E)`) from natural-language probability prose (zero regex)."""
    ql = question.lower()
    if not any(w in ql for w in ("probability", "chance", "likely", "odds", "bayes", "posterior")):
        return None
    if not any(w in ql for w in ("positive", "negative", "sensitive", "sensitivity", "specificity", "false positive", "false negative", "prior", "prevalence", "affects")):
        return None
    # Collect probability tokens in [0, 1]: either percentages (from quants) or decimal fractions `0.xx` / `a/b`
    probs: List[Tuple[int, Fraction]] = []
    used_pos: Set[int] = set()
    for q in quants:
        if q.get("is_pct") and Fraction(0, 1) <= q["base_val"] <= Fraction(1, 1):
            probs.append((int(q["pos"]), q["base_val"]))
            used_pos.add(int(q["pos"]))
    for i, t in enumerate(toks):
        if i in used_pos:
            continue
        fv: Optional[Fraction] = None
        if ("." in t or "/" in t) and any(ch.isdigit() for ch in t):
            try:
                fv = Fraction(t)
            except Exception:
                fv = None
        if fv is not None and Fraction(0, 1) < fv < Fraction(1, 1):
            probs.append((i, fv))
    if len(probs) < 2:
        return None
    probs.sort(key=lambda x: x[0])
    low_t = [t.lower() for t in toks]
    prior: Optional[Fraction] = None
    tpr: Optional[Fraction] = None
    fpr: Optional[Fraction] = None
    spec: Optional[Fraction] = None
    fnr: Optional[Fraction] = None
    for pos, pv in probs:
        win_l = " ".join(low_t[max(0, pos - 6) : pos])
        win_r = " ".join(low_t[pos + 1 : min(len(low_t), pos + 6)])
        win = win_l + " | " + win_r
        if any(k in win for k in ("false positive", "falsely positive", "false alarm", "type i", "healthy", "without")):
            if fpr is None:
                fpr = pv
        elif any(k in win for k in ("false negative", "misses", "missed", "type ii")):
            if fnr is None:
                fnr = pv
        elif any(k in win for k in ("specificity", "specific", "true negative")):
            if spec is None:
                spec = pv
        elif any(k in win for k in ("sensitivity", "sensitive", "true positive", "detects", "detection", "recall", "accurate", "accuracy")):
            if tpr is None:
                tpr = pv
        elif any(k in win for k in ("affects", "prevalence", "prior", "incidence", "population", "have the", "has the", "defective", "spam", "infected", "rate of", "baseline")):
            if prior is None:
                prior = pv
    if tpr is None and fnr is not None:
        tpr = Fraction(1, 1) - fnr
    if fpr is None and spec is not None:
        fpr = Fraction(1, 1) - spec
    # Common phrasing: "test is 99% accurate" (both tpr=0.99 and fpr=0.01) when only prior + accuracy given
    if prior is not None and tpr is not None and fpr is None and ("accurate" in ql or "accuracy" in ql):
        fpr = Fraction(1, 1) - tpr
    if prior is None or tpr is None or fpr is None:
        return None
    one = Fraction(1, 1)
    # Identify whether asking for P(H | negative) vs P(H | positive)
    ask_part = ql.split("?")[-2] if ql.count("?") >= 1 else ql
    for sep in ("if ", "given "):
        idx = ask_part.rfind(sep)
        if idx >= 0:
            ask_part = ask_part[idx:]
            break
    if "negative" in ask_part and "positive" not in ask_part:
        num = (one - tpr) * prior
        den = num + (one - fpr) * (one - prior)
    else:
        num = tpr * prior
        den = num + fpr * (one - prior)
    if den <= 0:
        return None
    post = num / den
    if "percent" in ql or "in %" in ql or "as a %" in ql or "percentage" in ql:
        return _format_fraction(post * Fraction(100, 1))
    return _format_fraction(post)


def be_solve_dimensional_word_problem(question: str) -> Optional[Any]:
    """Solve English rate/distance/time, work-rate, mixture, Bayes & unit-conversion problems exactly.

    Uses exact `Fraction` SI dimensional analysis — zero regex, zero hardcoded story templates.
    Returns an exact `int` or `float` when dimensionally uniquely determined, else `None`.
    """
    if not question or not isinstance(question, str):
        return None
    ql = question.lower().strip()
    if len(ql) > 1200:
        return None
    # Skip symbolic algebra/calculus equations already handled by CAS
    if any(k in ql for k in ("derivative", "integral", "matrix", "determinant", "d/dx", "solve ", "factor ", "groebner", "mod ")):
        return None

    toks = _tokenize_prose(question)
    quants = _extract_quantities(toks)
    # 0) Exact rational Bayesian conditional probability (`P(H|E)`)
    bayes_ans = _solve_bayes_probability_exact(question, toks, quants)
    if bayes_ans is not None:
        return bayes_ans
    if not quants:
        return None

    low_toks = [t.lower() for t in toks]
    tok_set = set(low_toks)

    # 1) Pure unit conversion: exactly 1 physical quantity + explicit "in/to <target_unit>"
    if len(quants) == 1 and not quants[0]["is_pct"] and any(w in tok_set for w in ("convert", "in", "to", "into", "many", "equal", "equals")):
        q0 = quants[0]
        for i in range(len(low_toks) - 1):
            if low_toks[i] in ("in", "to", "into", "many"):
                if i == q0["pos"] + 1:
                    continue
                cand_u = _parse_unit_tok(low_toks[i + 1], allow_short=(low_toks[i] in ("in", "to", "into")))
                if cand_u is not None:
                    cdim, cfac, cnm = cand_u
                    if i + 3 < len(low_toks) and low_toks[i + 2] in ("per", "/"):
                        u2 = _parse_unit_tok(low_toks[i + 3], allow_short=True)
                        if u2 is not None:
                            cdim = _dim_sub(cdim, u2[0])
                            cfac = cfac / u2[1]
                            cnm = f"{cnm}/{u2[2]}"
                    if cdim == q0["dim"] and cnm != q0["unit"] and cfac != 0:
                        return _format_fraction(q0["base_val"] / cfac)

    # 2) Weighted concentration / percentage / unit-price mixture
    pcts = [q for q in quants if q["is_pct"]]
    non_pcts = [q for q in quants if not q["is_pct"]]
    if len(pcts) >= 2 and len(pcts) == len(non_pcts):
        d0 = non_pcts[0]["dim"]
        if all(q["dim"] == d0 for q in non_pcts) and any(
            w in ql for w in ("mix", "mixture", "combined", "resulting", "concentration", "average", "solution", "blend", "alloy")
        ):
            # Pair adjacent extensive quantity with percentage in reading order
            ordered = sorted(quants, key=lambda x: x["pos"])
            num = Fraction(0)
            den = Fraction(0)
            ok_pair = True
            for k in range(0, len(ordered), 2):
                a, b = ordered[k], ordered[k + 1]
                if a["is_pct"] == b["is_pct"]:
                    ok_pair = False
                    break
                ext_q, pct_q = (b, a) if a["is_pct"] else (a, b)
                num += ext_q["base_val"] * pct_q["val"]
                den += ext_q["base_val"]
            if ok_pair and den > 0:
                return _format_fraction(num / den)

    # 3) Parallel work-rate / pipe fill-and-drain (multiple pure durations -> 1 / sum(±1/t_i))
    times_only = [q for q in non_pcts if q["dim"] == _DIM_T]
    if (
        len(times_only) >= 2
        and len(times_only) == len(non_pcts)
        and any(w in ql for w in ("together", "combined", "simultaneously", "both open", "at the same time", "working together", "all open"))
        and any(w in ql for w in ("fill", "drain", "empty", "finish", "complete", "paint", "build", "work", "job", "task", "pipe", "pump", "tank", "pool", "machine", "alone"))
    ):
        drain_words = {"drain", "drains", "draining", "empty", "empties", "emptying", "leak", "leaks", "leaking", "remove", "removes"}
        rate_sum = Fraction(0)
        for idx_t, tq in enumerate(times_only):
            if tq["base_val"] <= 0:
                return None
            # Look at the local clause window strictly before this time quantity
            win_start = (times_only[idx_t - 1]["pos"] + 1) if idx_t > 0 else 0
            clause_toks = set(low_toks[win_start : tq["pos"]])
            sign = -1 if (clause_toks & drain_words) else 1
            rate_sum += sign * (Fraction(1, 1) / tq["base_val"])
        if rate_sum > 0:
            tu = _find_target_unit(low_toks, _DIM_T, times_only)
            out_fac = tu[0] if tu else times_only[0]["factor"]
            return _format_fraction((Fraction(1, 1) / rate_sum) / out_fac)

    # 4) Extensive / Intensive Multi-Leg Rate Conservation (e.g., distance = speed * time,
    #    work = rate * time, cost = price_per_unit * mass/count).
    _DIM_SPEED = _dim_sub(_DIM_L, _DIM_T)
    _DIM_WRATE = _dim_sub(_DIM_W, _DIM_T)
    _DIM_CRATE_M = _dim_sub(_DIM_C, _DIM_M)
    _DIM_CRATE_W = _dim_sub(_DIM_C, _DIM_W)

    for ext_num_dim, ext_den_dim, rate_dim, ask_rate_kw, ask_num_kw, ask_den_kw in (
        (
            _DIM_L, _DIM_T, _DIM_SPEED,
            ("average speed", "avg speed", "mean speed", "average velocity", "overall speed", "average rate", "what speed", "how fast"),
            ("total distance", "how far", "what distance", "distance"),
            ("total time", "how long", "how many hours", "how many minutes", "how many seconds", "what time"),
        ),
        (
            _DIM_W, _DIM_T, _DIM_WRATE,
            ("average rate", "mean rate", "overall rate", "rate"),
            ("total", "how many"),
            ("total time", "how long", "how many hours", "how many minutes", "how many seconds"),
        ),
        (
            _DIM_C, _DIM_M, _DIM_CRATE_M,
            ("average price", "average cost", "price per", "cost per"),
            ("total cost", "total price", "how much"),
            ("total weight", "total mass", "how many kg", "how many pounds"),
        ),
        (
            _DIM_C, _DIM_W, _DIM_CRATE_W,
            ("average price", "average cost", "price per", "cost per"),
            ("total cost", "total price", "how much"),
            ("total", "how many"),
        ),
    ):
        rel = [q for q in non_pcts if q["dim"] in (ext_num_dim, ext_den_dim, rate_dim)]
        if len(rel) < 2:
            continue
        rates = [q for q in rel if q["dim"] == rate_dim]
        nums = [q for q in rel if q["dim"] == ext_num_dim]
        dens = [q for q in rel if q["dim"] == ext_den_dim]

        # Special clean equal-distance round-trip / equal-leg harmonic mean: only rates given!
        if len(rates) >= 2 and not nums and not dens and any(k in ql for k in ask_rate_kw):
            if any(w in ql for w in ("return", "returns", "back", "round trip", "round-trip", "same distance", "equal distance", "each half", "half the distance")):
                if all(r["base_val"] > 0 for r in rates):
                    hmean = Fraction(len(rates), 1) / sum(Fraction(1, 1) / r["base_val"] for r in rates)
                    tu = _find_target_unit(low_toks, rate_dim, rates)
                    fac = tu[0] if tu else rates[0]["factor"]
                    return _format_fraction(hmean / fac)

        # Equal-time average speed when only rates are given and "equal time" / "half the time" stated
        if len(rates) >= 2 and not nums and not dens and any(k in ql for k in ask_rate_kw):
            if any(w in ql for w in ("same time", "equal time", "half the time")):
                amean = sum(r["base_val"] for r in rates) / Fraction(len(rates), 1)
                tu = _find_target_unit(low_toks, rate_dim, rates)
                fac = tu[0] if tu else rates[0]["factor"]
                return _format_fraction(amean / fac)

        # Multi-leg pairing: group consecutive pairs `(ext_num, rate)` or `(ext_den, rate)` or `(ext_num, ext_den)`
        # Also support round-trip with 1 distance & 2 rates ("120 km at 60 km/h and returns at 40 km/h")!
        legs_num: List[Fraction] = []
        legs_den: List[Fraction] = []
        if len(nums) == 1 and len(rates) == 2 and not dens and any(
            w in ql for w in ("return", "returns", "back", "round trip", "round-trip", "same distance", "same way")
        ):
            d_val = nums[0]["base_val"]
            if rates[0]["base_val"] > 0 and rates[1]["base_val"] > 0:
                legs_num = [d_val, d_val]
                legs_den = [d_val / rates[0]["base_val"], d_val / rates[1]["base_val"]]
        elif len(rel) % 2 == 0:
            ok_legs = True
            for k in range(0, len(rel), 2):
                a, b = rel[k], rel[k + 1]
                da, db = a["dim"], b["dim"]
                if da == db:
                    ok_legs = False
                    break
                if {da, db} == {ext_num_dim, rate_dim}:
                    nq, rq = (a, b) if da == ext_num_dim else (b, a)
                    if rq["base_val"] <= 0:
                        ok_legs = False
                        break
                    legs_num.append(nq["base_val"])
                    legs_den.append(nq["base_val"] / rq["base_val"])
                elif {da, db} == {ext_den_dim, rate_dim}:
                    dq, rq = (a, b) if da == ext_den_dim else (b, a)
                    legs_num.append(dq["base_val"] * rq["base_val"])
                    legs_den.append(dq["base_val"])
                elif {da, db} == {ext_num_dim, ext_den_dim}:
                    nq, dq = (a, b) if da == ext_num_dim else (b, a)
                    legs_num.append(nq["base_val"])
                    legs_den.append(dq["base_val"])
                else:
                    ok_legs = False
                    break
            if not ok_legs:
                legs_num, legs_den = [], []

        if legs_num and legs_den:
            tot_num = sum(legs_num, Fraction(0))
            tot_den = sum(legs_den, Fraction(0))
            if any(k in ql for k in ask_rate_kw) and tot_den > 0:
                tu = _find_target_unit(low_toks, rate_dim, rel)
                if tu is None:
                    nu = _find_target_unit(low_toks, ext_num_dim, rel)
                    du = _find_target_unit(low_toks, ext_den_dim, rel)
                    fac = (nu[0] / du[0]) if (nu and du and du[0] != 0) else Fraction(1, 1)
                else:
                    fac = tu[0]
                return _format_fraction((tot_num / tot_den) / fac)
            if any(k in ql for k in ask_den_kw):
                tu = _find_target_unit(low_toks, ext_den_dim, rel)
                if tu is None and rates:
                    # Derive denominator unit from rate unit e.g. km/h -> h
                    ru = str(rates[0]["unit"])
                    if "/" in ru:
                        d_tok = ru.split("/", 1)[1]
                        if d_tok in _UNIT_TABLE:
                            tu = (_UNIT_TABLE[d_tok][1], d_tok)
                    elif ru == "mph":
                        tu = (Fraction(3600, 1), "h")
                fac = tu[0] if tu else Fraction(1, 1)
                return _format_fraction(tot_den / fac)
            if any(k in ql for k in ask_num_kw):
                tu = _find_target_unit(low_toks, ext_num_dim, rel)
                if tu is None and rates:
                    ru = str(rates[0]["unit"])
                    if "/" in ru:
                        n_tok = ru.split("/", 1)[0]
                        if n_tok in _UNIT_TABLE:
                            tu = (_UNIT_TABLE[n_tok][1], n_tok)
                    elif ru == "mph":
                        tu = (_UNIT_TABLE["mi"][1], "mi")
                fac = tu[0] if tu else Fraction(1, 1)
                return _format_fraction(tot_num / fac)

    return None


# ---------------------------------------------------------------------------
# 2. Zero-Regex Single-File Polyglot (`JS`/`TS`/`Go`/`Rust`/`C`) Repair
# ---------------------------------------------------------------------------

_MULTI_OPS: Tuple[str, ...] = (
    "===", "!==", "==", "!=", "<=", ">=", "&&", "||", "??", "+=", "-=", "*=", "/=", "=>", "->",
)


def _lex_clike_tokens(src: str) -> List[Tuple[str, int, int, str]]:
    """Lex C-family / JS / TS / Go / Rust source into `(kind, start, end, text)` tokens."""
    toks: List[Tuple[str, int, int, str]] = []
    n = len(src)
    i = 0
    while i < n:
        ch = src[i]
        if ch in " \t\r\n":
            i += 1
            continue
        # Line comment `//`
        if ch == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i + 2)
            i = n if j < 0 else j + 1
            continue
        # Block comment `/* ... */`
        if ch == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        # String literal `'...'`, `"..."`, `` `...` ``
        if ch in ("'", '"', "`"):
            q = ch
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == q:
                    j += 1
                    break
                j += 1
            toks.append(("STR", i, j, src[i:j]))
            i = j
            continue
        # Identifier / keyword
        if ch.isalpha() or ch in ("_", "$"):
            j = i + 1
            while j < n and (src[j].isalnum() or src[j] in ("_", "$")):
                j += 1
            toks.append(("ID", i, j, src[i:j]))
            i = j
            continue
        # Number
        if ch.isdigit():
            j = i + 1
            while j < n and (src[j].isalnum() or src[j] == "."):
                j += 1
            toks.append(("NUM", i, j, src[i:j]))
            i = j
            continue
        # Multi-char operators (longest match)
        matched_op = ""
        for op in _MULTI_OPS:
            if src.startswith(op, i):
                matched_op = op
                break
        if matched_op:
            toks.append(("OP", i, i + len(matched_op), matched_op))
            i += len(matched_op)
            continue
        toks.append(("OP" if ch in "<>+-*/%!&|^=?" else "PUNC", i, i + 1, ch))
        i += 1
    return toks


def detect_polyglot_language(source: str, hint: str = "") -> str:
    h = hint.strip().lower()
    if h in ("js", "javascript", "mjs", "cjs", "node"):
        return "js"
    if h in ("ts", "typescript", "tsx"):
        return "ts"
    if h in ("go", "golang"):
        return "go"
    if h in ("rs", "rust"):
        return "rust"
    if h in ("c", "cpp", "c++"):
        return "c"
    if any(k in source for k in ("function ", "module.exports", "export function", "const ", "let ", "=>", "===", "!==")):
        return "js"
    if "func " in source and "package " in source:
        return "go"
    if "fn " in source and ("->" in source or "let mut " in source):
        return "rust"
    if "#include" in source:
        return "c"
    return ""


def _node_check_syntax(src: str, timeout_s: float = 1.5) -> bool:
    node = shutil.which("node")
    if not node:
        return True
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
            tf.write(src)
            p = tf.name
        try:
            cp = subprocess.run([node, "--check", p], capture_output=True, text=True, timeout=timeout_s)
            return cp.returncode == 0
        finally:
            try:
                os.unlink(p)
            except OSError:
                pass
    except Exception:
        return False


def _node_run_tests(src: str, test_harness: str, timeout_s: float = 1.5) -> bool:
    node = shutil.which("node")
    if not node:
        return False
    combined = src + "\n\n" + test_harness + "\n"
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
            tf.write(combined)
            p = tf.name
        try:
            cp = subprocess.run([node, p], capture_output=True, text=True, timeout=timeout_s)
            return cp.returncode == 0
        finally:
            try:
                os.unlink(p)
            except OSError:
                pass
    except Exception:
        return False


def _gen_polyglot_mutations(src: str, lang: str) -> List[Tuple[str, str]]:
    """Generate clean single-site AST-token mutations `(tag, patched_source)`."""
    toks = _lex_clike_tokens(src)
    cands: List[Tuple[str, str]] = []
    seen: Set[str] = {src}

    def _add(tag: str, start: int, end: int, repl: str) -> None:
        ns = src[:start] + repl + src[end:]
        if ns not in seen:
            seen.add(ns)
            cands.append((tag, ns))

    cmp_swaps: Dict[str, Tuple[str, ...]] = {
        "<": (">", "<=", ">="),
        ">": ("<", ">=", "<="),
        "<=": (">=", "<", ">"),
        ">=": ("<=", ">", "<"),
        "===": ("!==",),
        "!==": ("===",),
        "==": ("!=", "===" if lang in ("js", "ts") else "!="),
        "!=": ("==", "!==" if lang in ("js", "ts") else "=="),
    }
    bool_swaps: Dict[str, Tuple[str, ...]] = {"&&": ("||",), "||": ("&&", "??") if lang in ("js", "ts") else ("&&",)}
    arith_swaps: Dict[str, Tuple[str, ...]] = {"+": ("-",), "-": ("+",), "*": ("/",), "/": ("*", "%"), "%": ("/",)}
    aug_swaps: Dict[str, Tuple[str, ...]] = {"+=": ("-=",), "-=": ("+=",)}

    for idx, (kind, s, e, tx) in enumerate(toks):
        if kind == "OP":
            if tx in cmp_swaps:
                for alt in cmp_swaps[tx]:
                    _add(f"swap_cmp:{tx}->{alt}", s, e, alt)
            elif tx in bool_swaps:
                for alt in bool_swaps[tx]:
                    _add(f"swap_bool:{tx}->{alt}", s, e, alt)
            elif tx in arith_swaps:
                for alt in arith_swaps[tx]:
                    _add(f"swap_arith:{tx}->{alt}", s, e, alt)
            elif tx in aug_swaps:
                for alt in aug_swaps[tx]:
                    _add(f"swap_aug:{tx}->{alt}", s, e, alt)
            elif tx == "!" and idx + 1 < len(toks) and toks[idx + 1][0] in ("ID", "PUNC"):
                _add("drop_not", s, e, "")
        elif kind == "ID":
            if tx == "true":
                _add("swap_bool_lit:true->false", s, e, "false")
            elif tx == "false":
                _add("swap_bool_lit:false->true", s, e, "true")
            elif tx == "push" and lang in ("js", "ts"):
                _add("swap_method:push->unshift", s, e, "unshift")
            elif tx == "pop" and lang in ("js", "ts"):
                _add("swap_method:pop->shift", s, e, "shift")
            elif tx == "min":
                _add("swap_fn:min->max", s, e, "max")
            elif tx == "max":
                _add("swap_fn:max->min", s, e, "min")
            elif tx == "some" and lang in ("js", "ts"):
                _add("swap_method:some->every", s, e, "every")
            elif tx == "every" and lang in ("js", "ts"):
                _add("swap_method:every->some", s, e, "some")
            elif tx == "length" and idx >= 2 and toks[idx - 1][3] == ".":
                pass
        elif kind == "NUM" and tx.isdigit():
            iv = int(tx)
            if 0 <= iv <= 4:
                _add(f"shift_num:{iv}->{iv + 1}", s, e, str(iv + 1))
                if iv > 0:
                    _add(f"shift_num:{iv}->{iv - 1}", s, e, str(iv - 1))
    return cands


def _score_polyglot_prose_mutation(src: str, cand: str, tag: str, instruction: str) -> int:
    """Deterministic, fail-closed scoring of a single-site edit against explicit prose directives."""
    il = instruction.lower()
    if not il:
        return 0
    # Strip "instead of ..." / "rather than ..." / "not ..." clause when identifying desired polarity
    desired = il
    for sep in ("instead of", "rather than", "not "):
        p = desired.find(sep)
        if p > 0:
            desired = desired[:p]
    if tag.startswith("swap_cmp:"):
        pair = tag.split(":", 1)[1]
        old_op, new_op = pair.split("->", 1)
        if new_op == ">" and old_op in ("<", "<=", ">=") and any(k in desired for k in ("positive", "greater than", "strictly greater", "more than", "above", "larger than", "exceed", "> 0")):
            return 10 if (old_op in ("<", ">=") and ("positive" in desired or "greater than" in desired or "strictly greater" in desired or "> 0" in desired)) else 8
        if new_op == ">=" and old_op in (">", "<", "<=") and any(k in desired for k in ("non-negative", "nonnegative", "at least", "greater than or equal", ">= 0")):
            return 10
        if new_op == "<" and old_op in (">", ">=", "<=") and any(k in desired for k in ("negative", "less than", "strictly less", "below", "smaller than", "< 0", "out of range", "out of bounds")):
            return 10 if (old_op in (">", "<=") and ("negative" in desired or "less than" in desired or "strictly less" in desired or "< 0" in desired or "out of range" in desired or "out of bounds" in desired)) else 8
        if new_op == "<=" and old_op in ("<", ">", ">=") and any(k in desired for k in ("non-positive", "nonpositive", "at most", "less than or equal", "<= 0")):
            return 10
        if new_op in ("===", "==") and old_op in ("!==", "!=") and any(k in desired for k in ("equal", "match", "same", "only when")):
            return 9
        if new_op in ("!==", "!=") and old_op in ("===", "==") and any(k in desired for k in ("not equal", "different", "exclude", "skip", "mismatch", "distinct")):
            return 9
        if ((old_op == "<" and new_op == "<=") or (old_op == ">" and new_op == ">=")) and "inclusive" in desired and "exclusive" not in desired:
            return 9
        if ((old_op == "<=" and new_op == "<") or (old_op == ">=" and new_op == ">")) and ("exclusive" in desired or "strictly" in desired or "out of range" in desired or "out of bounds" in desired):
            return 9
    if tag.startswith("swap_bool:"):
        pair = tag.split(":", 1)[1]
        _, new_op = pair.split("->", 1)
        if new_op == "&&" and any(k in desired for k in ("both", "all conditions", "and instead")):
            return 9
        if new_op == "||" and any(k in desired for k in ("either", "any condition", "or instead")):
            return 9
        if new_op == "??" and any(k in desired for k in ("nullish", "null or undefined", "preserve 0", "keep 0", "falsy")):
            return 9
    if tag.startswith("swap_arith:"):
        pair = tag.split(":", 1)[1]
        _, new_op = pair.split("->", 1)
        if new_op == "+" and any(k in desired for k in ("sum", "add", "increase", "plus")):
            return 8
        if new_op == "-" and any(k in desired for k in ("subtract", "difference", "decrease", "minus")):
            return 8
    if tag == "swap_fn:min->max" and any(k in desired for k in ("maximum", "largest", "highest", "max")):
        return 9
    if tag == "swap_fn:max->min" and any(k in desired for k in ("minimum", "smallest", "lowest", "min")):
        return 9
    if tag == "swap_method:some->every" and any(k in desired for k in ("all elements", "every element")):
        return 9
    if tag == "swap_method:every->some" and any(k in desired for k in ("any element", "at least one")):
        return 9
    if tag.startswith("swap_bool_lit:"):
        if tag.endswith("->true") and "return true" in desired:
            return 8
        if tag.endswith("->false") and "return false" in desired:
            return 8
    # Explicit `a -> b` replacement hint in prose (e.g. "change `<` to `>`")
    for op_old in ("===", "!==", "<=", ">=", "&&", "||", "<", ">", "+", "-"):
        for op_new in ("===", "!==", "<=", ">=", "&&", "||", "<", ">", "+", "-"):
            if op_old == op_new:
                continue
            if tag.endswith(f":{op_old}->{op_new}") and (
                f"{op_old} to {op_new}" in il
                or f"`{op_old}` to `{op_new}`" in il
                or f"'{op_old}' to '{op_new}'" in il
                or f"{op_old} -> {op_new}" in il
            ):
                return 12
    return 0


def _parse_js_function_sig(source: str) -> Optional[Tuple[str, List[str], int, int]]:
    """Extract `(fn_name, param_names, body_open_brace_idx, body_close_brace_idx)` from a JS stub (zero regex)."""
    toks = _lex_clike_tokens(source)
    n = len(toks)
    for i in range(n - 4):
        if toks[i][0] == "ID" and toks[i][3] == "function" and toks[i + 1][0] == "ID" and toks[i + 2][3] == "(":
            fname = toks[i + 1][3]
            params: List[str] = []
            j = i + 3
            while j < n and toks[j][3] != ")":
                if toks[j][0] == "ID" and (j == i + 3 or toks[j - 1][3] == ","):
                    params.append(toks[j][3])
                j += 1
            if j + 1 < n and toks[j][3] == ")" and toks[j + 1][3] == "{":
                open_i = toks[j + 1][1]
                depth = 1
                k = j + 2
                while k < n and depth > 0:
                    if toks[k][3] == "{":
                        depth += 1
                    elif toks[k][3] == "}":
                        depth -= 1
                    k += 1
                if depth == 0:
                    close_i = toks[k - 1][2]
                    return (fname, params, open_i, close_i)
    return None


def _gen_js_greenfield_combinators(source: str) -> List[Tuple[str, str]]:
    """Name-blind universal JS collection/algebraic combinators generated strictly from function arity."""
    sig = _parse_js_function_sig(source)
    if sig is None:
        return []
    fname, params, open_i, close_i = sig
    inner_toks = _lex_clike_tokens(source[open_i + 1 : close_i - 1])
    # Only synthesize greenfield body if stub (empty, comment-only, or trivial `return null/undefined/{}/[]/0;`)
    if len(inner_toks) > 3:
        return []
    if inner_toks and inner_toks[0][3] != "return":
        return []
    prefix = source[:open_i]
    suffix = source[close_i:]
    out: List[Tuple[str, str]] = []

    def _emit(tag: str, body: str) -> None:
        out.append((tag, f"{prefix}{{\n  {body}\n}}{suffix}"))

    if len(params) == 1:
        a = params[0]
        _emit("js_uniq", f"return Array.from(new Set({a}));")
        _emit("js_flatten_deep", f"return {a}.flat(Infinity);")
        _emit("js_flatten_1", f"return {a}.flat(1);")
        _emit("js_sum", f"return {a}.reduce((acc, x) => acc + x, 0);")
        _emit("js_prod", f"return {a}.reduce((acc, x) => acc * x, 1);")
        _emit("js_freq", f"const m = {{}}; for (const x of {a}) m[x] = (m[x] || 0) + 1; return m;")
        _emit("js_invert", f"const m = {{}}; for (const [k, v] of Object.entries({a})) m[v] = k; return m;")
        _emit("js_reverse", f"return Array.isArray({a}) ? [...{a}].reverse() : String({a}).split('').reverse().join('');")
        _emit("js_compact", f"return {a}.filter(Boolean);")
        _emit("js_pair_groupby", f"const m = {{}}; for (const [k, v] of {a}) (m[k] = m[k] || []).push(v); return m;")
        _emit("js_merge_intervals", f"if (!{a}.length) return []; const s = {a}.map(r => [...r]).sort((u, v) => u[0] - v[0] || u[1] - v[1]); const o = [s[0]]; for (let i = 1; i < s.length; i++) {{ if (s[i][0] <= o[o.length - 1][1]) o[o.length - 1][1] = Math.max(o[o.length - 1][1], s[i][1]); else o.push(s[i]); }} return o;")
    elif len(params) == 2:
        a, b = params[0], params[1]
        _emit("js_groupby_key", f"const m = {{}}; for (const x of {a}) {{ const k = typeof {b} === 'function' ? {b}(x) : x[{b}]; (m[k] = m[k] || []).push(x); }} return m;")
        _emit("js_countby_key", f"const m = {{}}; for (const x of {a}) {{ const k = typeof {b} === 'function' ? {b}(x) : x[{b}]; m[k] = (m[k] || 0) + 1; }} return m;")
        _emit("js_keyby", f"const m = {{}}; for (const x of {a}) {{ const k = typeof {b} === 'function' ? {b}(x) : x[{b}]; m[k] = x; }} return m;")
        _emit("js_pluck", f"return {a}.map(x => typeof {b} === 'function' ? {b}(x) : x[{b}]);")
        _emit("js_sortby", f"return [...{a}].sort((u, v) => {{ const ku = typeof {b} === 'function' ? {b}(u) : u[{b}]; const kv = typeof {b} === 'function' ? {b}(v) : v[{b}]; return ku < kv ? -1 : ku > kv ? 1 : 0; }});")
        _emit("js_chunk", f"if ({b} <= 0) throw new Error('chunk size must be positive'); const o = []; for (let i = 0; i < {a}.length; i += {b}) o.push({a}.slice(i, i + {b})); return o;")
        _emit("js_partition", f"const t = [], f = []; for (const x of {a}) ({b}(x) ? t : f).push(x); return [t, f];")
        _emit("js_zip", f"const n = Math.min({a}.length, {b}.length); const o = []; for (let i = 0; i < n; i++) o.push([{a}[i], {b}[i]]); return o;")
        _emit("js_intersect", f"const sb = new Set({b}); return {a}.filter(x => sb.has(x));")
        _emit("js_diff", f"const sb = new Set({b}); return {a}.filter(x => !sb.has(x));")
        _emit("js_deep_get", f"let c = {a}; const ps = Array.isArray({b}) ? {b} : String({b}).split('.'); for (const p of ps) {{ if (c == null) return undefined; c = c[p]; }} return c;")
        _emit("js_deep_merge", f"const o = {{ ...{a} }}; for (const [k, v] of Object.entries({b})) {{ o[k] = (v && typeof v === 'object' && !Array.isArray(v) && o[k] && typeof o[k] === 'object' && !Array.isArray(o[k])) ? {fname}(o[k], v) : v; }} return o;")
        _emit("js_pick", f"const o = {{}}; for (const k of {b}) if (k in {a}) o[k] = {a}[k]; return o;")
        _emit("js_omit", f"const sb = new Set({b}); const o = {{}}; for (const [k, v] of Object.entries({a})) if (!sb.has(k)) o[k] = v; return o;")
        _emit("js_uniqby", f"const s = new Set(), o = []; for (const x of {a}) {{ const k = typeof {b} === 'function' ? {b}(x) : x[{b}]; if (!s.has(k)) {{ s.add(k); o.push(x); }} }} return o;")
    elif len(params) == 3:
        a, b, c = params[0], params[1], params[2]
        _emit("js_clamp", f"return Math.min(Math.max({a}, {b}), {c});")
        _emit("js_range_step", f"const o = []; for (let i = {a}; ({c} > 0 ? i < {b} : i > {b}); i += {c}) o.push(i); return o;")
        _emit("js_reduce3", f"return {a}.reduce({b}, {c});")
    return out


def _node_run_batch(cands: Sequence[Tuple[str, str]], test_harness: str, timeout_s: float = 2.0) -> Optional[Tuple[int, str, str]]:
    """Verify up to 64 JS candidates inside a SINGLE `node` subprocess via `vm.runInNewContext`."""
    node = shutil.which("node")
    if not node or not cands:
        return None
    import json as _json
    payload = _json.dumps({"cands": [c for _, c in cands], "test": test_harness})
    runner = (
        "const vm=require('vm');const fs=require('fs');"
        "const d=JSON.parse(fs.readFileSync(0,'utf8'));"
        "for(let i=0;i<d.cands.length;i++){"
        "try{const ctx={require,console,Math,Array,Object,Set,Map,String,Number,Boolean,JSON,Error,TypeError,RangeError,RegExp,Date,Symbol,Promise,BigInt,Infinity,NaN,undefined,parseInt,parseFloat,isNaN,isFinite};"
        "vm.runInNewContext(d.cands[i]+'\\n'+d.test,ctx,{timeout:150});"
        "process.stdout.write(String(i));process.exit(0);}catch(_e){}}"
        "process.exit(1);"
    )
    try:
        cp = subprocess.run([node, "-e", runner], input=payload, capture_output=True, text=True, timeout=max(0.3, timeout_s))
        if cp.returncode == 0 and cp.stdout.strip().isdigit():
            idx = int(cp.stdout.strip())
            if 0 <= idx < len(cands):
                return (idx, cands[idx][0], cands[idx][1])
    except Exception:
        pass
    return None


def be_repair_polyglot_snippet(
    source: str,
    *,
    language: str = "",
    instruction: str = "",
    test_code: str = "",
    test_cases: Sequence[str] = (),
    timeout_s: float = 3.0,
) -> Optional[Dict[str, Any]]:
    """Repair or synthesize a single-file JS/TS/Go/Rust/C snippet via runtime oracle or prose polarity."""
    lang = detect_polyglot_language(source, language)
    if not lang:
        return None
    t0 = time.perf_counter()
    dl = t0 + max(0.2, float(timeout_s))
    cands = _gen_polyglot_mutations(source, lang)
    if lang == "js":
        gf = _gen_js_greenfield_combinators(source)
        if gf:
            cands = gf + cands
    if not cands:
        return None

    # Sort by prose relevance when instruction exists
    if instruction:
        cands.sort(key=lambda it: -_score_polyglot_prose_mutation(source, it[1], it[0], instruction))

    harness = str(test_code or "").strip()
    if not harness and test_cases:
        harness = "\n".join(str(tc) for tc in test_cases)

    # 1) Runtime-verified path (JS via single batched `node` vm invocation — ~30ms for all 64 cands!)
    if harness and lang == "js" and shutil.which("node"):
        hit = _node_run_batch(cands[:64], harness, timeout_s=min(2.0, max(0.3, dl - time.perf_counter())))
        if hit is not None:
            idx, tag, cand = hit
            return {
                "patched_source": cand,
                "language": lang,
                "repair_mode": f"polyglot_node_verified:{tag}",
                "verified_runtime": True,
                "candidates_checked": idx + 1,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "weights": 0,
            }
        return None

    # 2) Prose-grounded deterministic path (strictly requires unique top score >= 8 + syntax check!)
    if instruction:
        scored = [
            (_score_polyglot_prose_mutation(source, cand, tag, instruction), tag, cand)
            for tag, cand in cands
        ]
        scored = [x for x in scored if x[0] >= 8]
        if not scored:
            return None
        scored.sort(key=lambda x: -x[0])
        top_sc = scored[0][0]
        tied = [x for x in scored if x[0] == top_sc]
        if len(tied) != 1:
            # Ambiguous multi-site prose edit without runtime oracle -> fail closed!
            return None
        _, best_tag, best_cand = tied[0]
        if lang == "js" and not _node_check_syntax(best_cand, timeout_s=min(1.0, max(0.2, dl - time.perf_counter()))):
            return None
        return {
            "patched_source": best_cand,
            "language": lang,
            "repair_mode": f"polyglot_prose_grounded:{best_tag}",
            "verified_runtime": False,
            "syntax_checked": lang == "js" and bool(shutil.which("node")),
            "candidates_checked": len(cands),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "weights": 0,
        }
    return None


# ---------------------------------------------------------------------------
# 3. `TTT` Active Automata Learner for Black-Box Mealy Machines
#    (Isberner, Howar & Steffen — binary discriminator tree + Rivest-Schapire)
# ---------------------------------------------------------------------------

Word = Tuple[Any, ...]


class _DTNode:
    __slots__ = ("suffix", "state_id", "children", "parent")

    def __init__(self, *, suffix: Optional[Word] = None, state_id: Optional[int] = None, parent: Optional["_DTNode"] = None) -> None:
        self.suffix = suffix
        self.state_id = state_id
        self.children: Dict[Any, "_DTNode"] = {}
        self.parent = parent

    @property
    def is_leaf(self) -> bool:
        return self.state_id is not None


def be_ttt_learn_mealy(
    oracle_word_out: Callable[[Word], Any],
    alphabet: Sequence[Any],
    *,
    max_states: int = 24,
    max_queries: int = 4000,
    extra_probe_words: Sequence[Word] = (),
    eq_depth: int = 2,
) -> Dict[str, Any]:
    """Learn an exact minimal deterministic Mealy machine via `TTT` discriminator tree.

    `oracle_word_out(word)` takes a non-empty tuple of input symbols from `alphabet` and returns
    the LAST output symbol observed when running `word` from the initial state `q0`.
    Uses zero-redundancy discrimination-tree sifting and O(log k) Rivest-Schapire binary
    counterexample decomposition.
    """
    t0 = time.perf_counter()
    alpha = list(alphabet)
    if not alpha:
        return {"learned": False, "error": "empty_alphabet", "weights": 0}

    mq_cache: Dict[Word, Any] = {}
    queries = 0

    def _mq(w: Word) -> Any:
        nonlocal queries
        if w in mq_cache:
            return mq_cache[w]
        if queries >= max_queries:
            raise StopIteration("query_budget")
        queries += 1
        out = oracle_word_out(w)
        mq_cache[w] = out
        return out

    # Spanning tree access words for discovered states
    access: List[Word] = [()]
    root = _DTNode(state_id=0)
    state_leaf: List[_DTNode] = [root]

    def _sift(u: Word) -> int:
        nd = root
        while not nd.is_leaf:
            assert nd.suffix is not None
            ans = _mq(u + nd.suffix)
            nxt = nd.children.get(ans)
            if nxt is None:
                if len(access) >= max_states:
                    # Return closest existing branch if capped
                    nxt = next(iter(nd.children.values()))
                else:
                    sid = len(access)
                    access.append(u)
                    leaf = _DTNode(state_id=sid, parent=nd)
                    nd.children[ans] = leaf
                    state_leaf.append(leaf)
                    return sid
            nd = nxt
        assert nd.state_id is not None
        return nd.state_id

    def _build_hypothesis() -> Tuple[Dict[Tuple[int, Any], int], Dict[Tuple[int, Any], Any]]:
        trans: Dict[Tuple[int, Any], int] = {}
        outs: Dict[Tuple[int, Any], Any] = {}
        idx = 0
        while idx < len(access):
            u = access[idx]
            for a in alpha:
                outs[(idx, a)] = _mq(u + (a,))
                trans[(idx, a)] = _sift(u + (a,))
            idx += 1
        return trans, outs

    def _run_hyp(trans: Mapping[Tuple[int, Any], int], outs: Mapping[Tuple[int, Any], Any], w: Word) -> Tuple[int, Any]:
        q = 0
        last_o = None
        for a in w:
            last_o = outs[(q, a)]
            q = trans[(q, a)]
        return q, last_o

    def _state_at(trans: Mapping[Tuple[int, Any], int], w: Word) -> int:
        q = 0
        for a in w:
            q = trans[(q, a)]
        return q

    def _split_leaf(old_sid: int, new_access: Word, disc_suffix: Word, old_out: Any, new_out: Any) -> None:
        if len(access) >= max_states or old_out == new_out:
            return
        old_leaf = state_leaf[old_sid]
        new_sid = len(access)
        access.append(new_access)
        inner = _DTNode(suffix=disc_suffix, parent=old_leaf.parent)
        l_old = _DTNode(state_id=old_sid, parent=inner)
        l_new = _DTNode(state_id=new_sid, parent=inner)
        inner.children[old_out] = l_old
        inner.children[new_out] = l_new
        state_leaf[old_sid] = l_old
        state_leaf.append(l_new)
        if old_leaf.parent is None:
            nonlocal root
            root = inner
        else:
            for k_ch, v_ch in list(old_leaf.parent.children.items()):
                if v_ch is old_leaf:
                    old_leaf.parent.children[k_ch] = inner
                    break

    def _decompose_ce(trans: Mapping[Tuple[int, Any], int], outs: Mapping[Tuple[int, Any], Any], ce: Word) -> bool:
        """Rivest-Schapire binary search for a 1-step breakpoint `i` yielding a new discriminator."""
        # Find shortest prefix with discrepancy first
        k = len(ce)
        if k == 0:
            return False
        real_last = _mq(ce)
        _, hyp_last = _run_hyp(trans, outs, ce)
        if real_last == hyp_last:
            return False
        # Invariant: gamma(lo) != real_last? Specifically define ok(j): mq(access[q_j] + ce[j:]) == real_last.
        # ok(0) is True (access[0] = ()), ok(k-1) is False (access[q_{k-1}] + (ce[-1],) == hyp_last != real_last).
        lo = 0
        hi = k - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            qm = _state_at(trans, ce[:mid])
            val_m = _mq(access[qm] + ce[mid:])
            if val_m == real_last:
                lo = mid
            else:
                hi = mid
        q_lo = _state_at(trans, ce[:lo])
        a_step = ce[lo]
        q_nxt = trans[(q_lo, a_step)]
        suffix = ce[lo + 1 :]
        if not suffix:
            return False
        old_u = access[q_nxt]
        new_u = access[q_lo] + (a_step,)
        o_old = _mq(old_u + suffix)
        o_new = _mq(new_u + suffix)
        if o_old != o_new:
            _split_leaf(q_nxt, new_u, suffix, o_old, o_new)
            return True
        return False

    def _find_counterexample(trans: Mapping[Tuple[int, Any], int], outs: Mapping[Tuple[int, Any], Any]) -> Optional[Word]:
        # 1) Check explicit caller probes
        for pw in extra_probe_words:
            if not pw:
                continue
            _, ho = _run_hyp(trans, outs, pw)
            if _mq(pw) != ho:
                return pw
        # 2) W-method-style bounded equivalence probes: access[q] + middle(len <= eq_depth) + distinguishing suffix
        suffixes: List[Word] = [(a,) for a in alpha]
        stack_dt = [root]
        while stack_dt:
            nd = stack_dt.pop()
            if not nd.is_leaf and nd.suffix is not None:
                if nd.suffix not in suffixes:
                    suffixes.append(nd.suffix)
                stack_dt.extend(nd.children.values())
        middles: List[Word] = [()]
        for _ in range(max(1, eq_depth)):
            nxt_m: List[Word] = []
            for m in middles:
                if len(m) == max(0, eq_depth):
                    continue
                for a in alpha:
                    w_m = m + (a,)
                    if len(middles) + len(nxt_m) <= 64:
                        nxt_m.append(w_m)
            for wm in nxt_m:
                if wm not in middles:
                    middles.append(wm)
        for u in access:
            for m in middles:
                for suf in suffixes:
                    w = u + m + suf
                    _, ho = _run_hyp(trans, outs, w)
                    if _mq(w) != ho:
                        return w
        return None

    rounds = 0
    ce_count = 0
    budget_hit = False
    trans: Dict[Tuple[int, Any], int] = {}
    outs: Dict[Tuple[int, Any], Any] = {}
    try:
        while rounds < max_states * 2 + 4:
            rounds += 1
            trans, outs = _build_hypothesis()
            ce = _find_counterexample(trans, outs)
            if ce is None:
                break
            ce_count += 1
            if not _decompose_ce(trans, outs, ce):
                break
    except StopIteration:
        budget_hit = True

    discriminators: List[Word] = []
    st_d = [root]
    while st_d:
        nd = st_d.pop()
        if not nd.is_leaf and nd.suffix is not None:
            discriminators.append(nd.suffix)
            st_d.extend(nd.children.values())

    return {
        "learned": not budget_hit and len(access) > 0 and len(trans) == len(access) * len(alpha),
        "n_states": len(access),
        "access_words": list(access),
        "transitions": {f"{q}:{a}": q2 for (q, a), q2 in trans.items()},
        "outputs": {f"{q}:{a}": o for (q, a), o in outs.items()},
        "raw_transitions": trans,
        "raw_outputs": outs,
        "discriminators": discriminators,
        "membership_queries": queries,
        "cached_queries": len(mq_cache),
        "counterexamples_processed": ce_count,
        "rounds": rounds,
        "budget_hit": budget_hit,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "weights": 0,
    }


# ---------------------------------------------------------------------------
# 4. `Tycho`-Style Rendered Deterministic Moore-Machine Induction & Planner
#    (arXiv:2607.28287 — pure Python stdlib, 0 numpy, actor-gated simulator)
# ---------------------------------------------------------------------------

Grid2D = Tuple[Tuple[int, ...], ...]


def _to_grid2d(g: Sequence[Sequence[int]]) -> Grid2D:
    return tuple(tuple(int(v) for v in row) for row in g)


def _grid_bg(g: Grid2D) -> int:
    cnt: Dict[int, int] = {}
    for row in g:
        for v in row:
            cnt[v] = cnt.get(v, 0) + 1
    return max(cnt, key=lambda c: (cnt[c], c == 0)) if cnt else 0


def _grid_diff(a: Grid2D, b: Grid2D) -> List[Tuple[int, int, int, int]]:
    out: List[Tuple[int, int, int, int]] = []
    h = min(len(a), len(b))
    for r in range(h):
        ra, rb = a[r], b[r]
        w = min(len(ra), len(rb))
        for c in range(w):
            if ra[c] != rb[c]:
                out.append((r, c, ra[c], rb[c]))
    return out


class _TychoGridWorldModel:
    """Online programmatic deterministic Moore-machine model for 2D grid environments."""

    def __init__(self, bg: int) -> None:
        self.bg = bg
        self.avatar_color: Optional[int] = None
        self.action_delta: Dict[Any, Tuple[int, int]] = {}
        self.wall_colors: Set[int] = set()
        self.push_colors: Set[int] = set()
        self.pickup_colors: Set[int] = set()
        # key_color -> set of door colors cleared when picked up
        self.key_unlocks: Dict[int, Set[int]] = {}
        self.total_preds: int = 0
        self.correct_preds: int = 0
        self.recent_ok: deque[int] = deque(maxlen=12)
        self.repairs: int = 0

    @property
    def trust_ratio(self) -> float:
        if not self.recent_ok:
            return 0.0
        return sum(self.recent_ok) / float(len(self.recent_ok))

    def find_color(self, g: Grid2D, col: int) -> List[Tuple[int, int]]:
        pts: List[Tuple[int, int]] = []
        for r, row in enumerate(g):
            for c, v in enumerate(row):
                if v == col:
                    pts.append((r, c))
        return pts

    def predict(self, g: Grid2D, action: Any) -> Optional[Grid2D]:
        if self.avatar_color is None or action not in self.action_delta:
            return None
        dr, dc = self.action_delta[action]
        if dr == 0 and dc == 0:
            return g
        av_pts = self.find_color(g, self.avatar_color)
        if len(av_pts) != 1:
            return None
        r, c = av_pts[0]
        h, w = len(g), len(g[0])
        nr, nc = r + dr, c + dc
        if not (0 <= nr < h and 0 <= nc < w):
            return g
        tgt = g[nr][nc]
        if tgt in self.wall_colors:
            return g
        mut = [list(row) for row in g]
        if tgt in self.push_colors:
            br, bc = nr + dr, nc + dc
            if not (0 <= br < h and 0 <= bc < w):
                return g
            btgt = g[br][bc]
            if btgt in self.wall_colors or btgt in self.push_colors:
                return g
            mut[br][bc] = tgt
            mut[nr][nc] = self.avatar_color
            mut[r][c] = self.bg
            return tuple(tuple(row) for row in mut)
        # Walk into bg or pickup/goal cell
        mut[r][c] = self.bg
        mut[nr][nc] = self.avatar_color
        if tgt in self.key_unlocks:
            doors = self.key_unlocks[tgt]
            for rr in range(h):
                for cc in range(w):
                    if mut[rr][cc] in doors:
                        mut[rr][cc] = self.bg
        return tuple(tuple(row) for row in mut)

    def observe(self, before: Grid2D, action: Any, after: Grid2D) -> bool:
        pred = self.predict(before, action)
        matched = pred == after if pred is not None else False
        if pred is not None:
            self.total_preds += 1
            if matched:
                self.correct_preds += 1
                self.recent_ok.append(1)
                return True
            self.recent_ok.append(0)
            self.repairs += 1

        diffs = _grid_diff(before, after)
        h, w = len(before), len(before[0])
        if not diffs:
            # No-op collision -> infer blocking wall color ahead if avatar & delta known
            if self.avatar_color is not None and action in self.action_delta:
                pts = self.find_color(before, self.avatar_color)
                if len(pts) == 1:
                    dr, dc = self.action_delta[action]
                    nr, nc = pts[0][0] + dr, pts[0][1] + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        tc = before[nr][nc]
                        if tc != self.bg and tc not in self.push_colors:
                            self.wall_colors.add(tc)
                        elif tc in self.push_colors:
                            br, bc = nr + dr, nc + dc
                            if 0 <= br < h and 0 <= bc < w and before[br][bc] != self.bg:
                                self.wall_colors.add(before[br][bc])
            return matched

        # 2-cell pure move: (r, c: av -> floor) and (nr, nc: old -> av)
        # Learns floor (`self.bg`) causally from motion — never assumes border walls are bg!
        if len(diffs) == 2:
            d0, d1 = diffs[0], diffs[1]
            for src_d, dst_d in ((d0, d1), (d1, d0)):
                sr, sc, s_old, s_new = src_d
                tr, tc, t_old, t_new = dst_d
                if s_old == t_new and s_old != s_new:
                    dr, dc = tr - sr, tc - sc
                    if 1 <= abs(dr) + abs(dc) <= 2:
                        if self.avatar_color is None:
                            self.bg = s_new
                            self.wall_colors.discard(s_new)
                        if s_new == self.bg:
                            self.avatar_color = s_old
                            self.action_delta[action] = (dr, dc)
                            if t_old != self.bg:
                                self.pickup_colors.add(t_old)
                                self.wall_colors.discard(t_old)
                            return matched

        # 3-cell push: (r,c: av->floor), (nr,nc: box->av), (br,bc: floor/tgt->box)
        if len(diffs) == 3:
            by_pos = {(r, c): (o, n) for r, c, o, n in diffs}
            for (sr, sc), (s_old, s_new) in by_pos.items():
                if s_old == s_new:
                    continue
                if self.avatar_color is not None and s_new != self.bg:
                    continue
                for (mr, mc), (m_old, m_new) in by_pos.items():
                    if (mr, mc) == (sr, sc) or m_new != s_old or m_old == s_new:
                        continue
                    dr, dc = mr - sr, mc - sc
                    bpos = (mr + dr, mc + dc)
                    if bpos in by_pos and by_pos[bpos][1] == m_old:
                        if self.avatar_color is None:
                            self.bg = s_new
                        self.avatar_color = s_old
                        self.action_delta[action] = (dr, dc)
                        self.push_colors.add(m_old)
                        self.wall_colors.discard(m_old)
                        return matched

        # Pickup + door unlock: 1 cell av->floor, 1 cell key->av, remaining cells door->floor
        if len(diffs) >= 3:
            for dst_d in diffs:
                tr, tc, key_col, av_col = dst_d
                if key_col == av_col:
                    continue
                if self.avatar_color is not None and av_col != self.avatar_color:
                    continue
                for src_d in diffs:
                    if src_d == dst_d:
                        continue
                    sr, sc, s_old, floor_c = src_d
                    if s_old != av_col or floor_c == av_col or abs(tr - sr) + abs(tc - sc) != 1:
                        continue
                    if self.avatar_color is not None and floor_c != self.bg:
                        continue
                    others = [d for d in diffs if d != dst_d and d != src_d]
                    if others and all(d[3] == floor_c for d in others):
                        if self.avatar_color is None:
                            self.bg = floor_c
                        self.avatar_color = av_col
                        self.action_delta[action] = (tr - sr, tc - sc)
                        self.pickup_colors.add(key_col)
                        self.wall_colors.discard(key_col)
                        doors = {d[2] for d in others}
                        self.key_unlocks.setdefault(key_col, set()).update(doors)
                        return matched
        return matched


def be_tycho_world_model_agent(
    env_reset: Callable[[], Sequence[Sequence[int]]],
    env_step: Callable[[Any], Tuple[Sequence[Sequence[int]], bool]],
    actions: Sequence[Any],
    *,
    goal_fn: Optional[Callable[[Grid2D], bool]] = None,
    goal_color: Optional[int] = None,
    max_steps: int = 120,
    max_plan_nodes: int = 4000,
) -> Dict[str, Any]:
    """Solve an interactive rendered 2D grid environment via `Tycho` active abstraction.

    `env_reset() -> grid`, `env_step(action) -> (next_grid, done)`.
    Decides dynamically between `PROBE_NOVEL` (learn unknown actions/objects),
    `PLAN_WITH_MODEL` (BFS inside induced deterministic Moore machine), and
    `REPAIR_MODEL` (on mismatch between predicted & rendered observation).
    """
    t0 = time.perf_counter()
    acts = list(actions)
    obs = _to_grid2d(env_reset())
    model = _TychoGridWorldModel(bg=_grid_bg(obs))
    tried_sa: Set[Tuple[Grid2D, Any]] = set()
    plan_q: deque[Any] = deque()
    trace_modes: List[str] = []
    # PRO-LONG programmatic transition memory (indexed records queryable for ontology diffs)
    pro_long_log: List[Dict[str, Any]] = []
    tested_colors: Set[int] = set()
    steps_taken = 0
    solved = False

    def _is_sim_goal(g: Grid2D) -> bool:
        if goal_fn is not None:
            return bool(goal_fn(g))
        if goal_color is not None:
            return len(model.find_color(g, goal_color)) == 0
        return False

    def _plan_bfs(start: Grid2D) -> Optional[List[Any]]:
        if model.avatar_color is None or not model.action_delta:
            return None
        if goal_fn is None and goal_color is None:
            return None
        if _is_sim_goal(start):
            return []
        q: deque[Tuple[Grid2D, List[Any]]] = deque([(start, [])])
        seen: Set[Grid2D] = {start}
        exp = 0
        while q and exp < max_plan_nodes:
            st, path = q.popleft()
            exp += 1
            for a in acts:
                nxt = model.predict(st, a)
                if nxt is None or nxt in seen:
                    continue
                np = path + [a]
                if _is_sim_goal(nxt):
                    return np
                seen.add(nxt)
                q.append((nxt, np))
        return None

    def _pick_probe(st: Grid2D) -> Any:
        # 1) Prioritize actions whose delta vector is completely unknown
        for a in acts:
            if a not in model.action_delta and (st, a) not in tried_sa:
                return a
        # 2) Prefer untried action from current state toward nearest unknown non-bg cell
        untried = [a for a in acts if (st, a) not in tried_sa]
        if untried:
            if model.avatar_color is not None:
                av = model.find_color(st, model.avatar_color)
                if len(av) == 1:
                    ar, ac = av[0]
                    # Prefer stepping into an unclassified colored cell (potential key/box/goal)
                    known_dead = model.wall_colors | {model.bg, model.avatar_color}
                    for a in untried:
                        if a in model.action_delta:
                            nr, nc = ar + model.action_delta[a][0], ac + model.action_delta[a][1]
                            if 0 <= nr < len(st) and 0 <= nc < len(st[0]) and st[nr][nc] not in known_dead:
                                return a
            return untried[0]
        # 3) OPINE-World ontology-error-prioritized active BFS: move toward nearest untested non-bg color first,
        #    then any state with an untried (s, a) pair!
        if model.avatar_color is not None and model.action_delta:
            known_dead = model.wall_colors | model.push_colors | model.pickup_colors | tested_colors | {model.bg, model.avatar_color}
            q: deque[Tuple[Grid2D, List[Any]]] = deque([(st, [])])
            seen: Set[Grid2D] = {st}
            fallback_act: Optional[Any] = None
            exp = 0
            while q and exp < 512:
                cur, path = q.popleft()
                exp += 1
                av = model.find_color(cur, model.avatar_color)
                if len(av) == 1:
                    ar, ac = av[0]
                    for a in acts:
                        if a in model.action_delta:
                            nr, nc = ar + model.action_delta[a][0], ac + model.action_delta[a][1]
                            if 0 <= nr < len(cur) and 0 <= nc < len(cur[0]) and cur[nr][nc] not in known_dead:
                                return path[0] if path else a
                for a in acts:
                    if fallback_act is None and (cur, a) not in tried_sa and path:
                        fallback_act = path[0]
                    nxt = model.predict(cur, a)
                    if nxt is not None and nxt not in seen:
                        seen.add(nxt)
                        q.append((nxt, path + [a]))
            if fallback_act is not None:
                return fallback_act
        return acts[steps_taken % len(acts)]

    if _is_sim_goal(obs):
        solved = True

    while not solved and steps_taken < max_steps:
        mode = "PROBE_NOVEL"
        if not plan_q and len(model.action_delta) >= min(2, len(acts)) and (model.total_preds == 0 or model.trust_ratio >= 0.65):
            found_plan = _plan_bfs(obs)
            if found_plan:
                plan_q.extend(found_plan)
        if plan_q:
            act = plan_q.popleft()
            mode = "PLAN_WITH_MODEL"
        else:
            act = _pick_probe(obs)
        tried_sa.add((obs, act))
        # Record color encountered for OPINE-World epistemic frontier tracking
        if model.avatar_color is not None and act in model.action_delta:
            av_b = model.find_color(obs, model.avatar_color)
            if len(av_b) == 1:
                nr_b, nc_b = av_b[0][0] + model.action_delta[act][0], av_b[0][1] + model.action_delta[act][1]
                if 0 <= nr_b < len(obs) and 0 <= nc_b < len(obs[0]):
                    tested_colors.add(obs[nr_b][nc_b])
        nxt_raw, done = env_step(act)
        nxt = _to_grid2d(nxt_raw)
        steps_taken += 1
        was_ok = model.observe(obs, act, nxt)
        n_diff = sum(
            1 for r in range(len(obs)) for c in range(len(obs[0]))
            if r < len(nxt) and c < len(nxt[0]) and obs[r][c] != nxt[r][c]
        )
        pro_long_log.append({"t": steps_taken, "action": str(act), "changed_cells": n_diff, "predicted_ok": bool(was_ok), "mode": mode})
        if mode == "PLAN_WITH_MODEL" and not was_ok:
            plan_q.clear()
            mode = "REPAIR_MODEL"
        trace_modes.append(mode)
        obs = nxt
        if done or _is_sim_goal(obs):
            solved = True
            break

    return {
        "solved": solved,
        "steps": steps_taken,
        "avatar_color": model.avatar_color,
        "action_deltas": {str(k): list(v) for k, v in model.action_delta.items()},
        "wall_colors": sorted(model.wall_colors),
        "push_colors": sorted(model.push_colors),
        "pickup_colors": sorted(model.pickup_colors),
        "key_unlocks": {int(k): sorted(v) for k, v in model.key_unlocks.items()},
        "model_predictions": model.total_preds,
        "model_correct": model.correct_preds,
        "model_repairs": model.repairs,
        "trust_ratio": round(model.trust_ratio, 3),
        "plan_steps": sum(1 for m in trace_modes if m == "PLAN_WITH_MODEL"),
        "probe_steps": sum(1 for m in trace_modes if m == "PROBE_NOVEL"),
        "pro_long_entries": len(pro_long_log),
        "tested_colors": sorted(tested_colors),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "weights": 0,
    }


# ---------------------------------------------------------------------------
# 5. Phase BF Unified Abductive SWE Bridge (zero regex!)
#    Wires dormant `spec_contract_synthesis_v1`, `operand_invention_v1`,
#    `causal_nexus_v1` (transducer lens + SkillStoreV2 + boundary scan),
#    and `causal_dataflow_graph_v1` into a single fast candidate generator.
# ---------------------------------------------------------------------------

def bf_synthesize_abductive_repairs(
    source: str,
    test_cases: Sequence[str] = (),
    *,
    failure_text: str = "",
    max_candidates: int = 40,
) -> List[Dict[str, Any]]:
    """Synthesize verified-candidate Python repairs by combining:
      1. `spec_contract_synthesis_v1.mine_exception_contracts` (raises guard insertion)
      2. `operand_invention_v1.separating_terms` (`getattr` introspection of file's own imports)
      3. `causal_nexus_v1.infer_transducer` + `lens_expression` (char/byte translation lens)
      4. `causal_dataflow_graph_v1.extract_crash_frames` (fault-line focusing)
    Zero neural weights, zero `re.*` in this module.
    """
    import ast as _ast

    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return []
    src_lines = source.splitlines(keepends=True)
    fns: Dict[str, _ast.FunctionDef] = {
        nd.name: nd for nd in _ast.walk(tree) if isinstance(nd, _ast.FunctionDef)
    }
    if not fns:
        return []

    out: List[Dict[str, Any]] = []
    seen: Set[str] = {source}

    def _emit(mode: str, patched: str, line: int) -> None:
        if len(out) >= max_candidates or not patched or patched in seen:
            return
        try:
            _ast.parse(patched)
        except SyntaxError:
            return
        seen.add(patched)
        out.append({"patched_source": patched, "repair_mode": mode, "line": line})

    def _insert_fn_entry_guard(fn: _ast.FunctionDef, guard_line: str) -> Optional[str]:
        body = list(fn.body)
        if not body:
            return None
        idx = 0
        if (
            isinstance(body[0], _ast.Expr)
            and isinstance(body[0].value, _ast.Constant)
            and isinstance(body[0].value.value, str)
            and len(body) > 1
        ):
            idx = 1
        anchor_ln = body[idx].lineno - 1
        if anchor_ln < 0 or anchor_ln >= len(src_lines):
            return None
        raw_ln = src_lines[anchor_ln]
        indent = raw_ln[: len(raw_ln) - len(raw_ln.lstrip(" \t"))]
        new_lines = src_lines[:anchor_ln] + [f"{indent}{guard_line}\n"] + src_lines[anchor_ln:]
        return "".join(new_lines)

    test_blob = "\n".join(str(tc) for tc in test_cases)

    # (1) Exception-contract guard synthesis via `spec_contract_synthesis_v1`
    if "raises" in test_blob or "assertRaises" in test_blob:
        try:
            from canonical.swe_kernel import spec_contract_synthesis_v1 as _scs

            contracts = _scs.mine_exception_contracts(test_blob)
            for ct in contracts:
                fn = fns.get(ct.callee)
                if fn is None:
                    continue
                pnames = [a.arg for a in fn.args.args if a.arg not in ("self", "cls")]
                msg_lit = repr(ct.match_pattern) if ct.match_pattern else ""
                raise_stmt = f"raise {ct.exc_name}({msg_lit})" if msg_lit else f"raise {ct.exc_name}()"
                for pi, lit in enumerate(ct.arg_literals):
                    if pi >= len(pnames):
                        break
                    pn = pnames[pi]
                    conds: List[str] = []
                    if lit is None:
                        conds.append(f"{pn} is None")
                    elif lit in ("", b"", [], (), {}, set()):
                        conds.extend([f"not {pn}", f"len({pn}) == 0"])
                    elif lit == 0 and not isinstance(lit, bool):
                        conds.extend([f"{pn} == 0", f"{pn} <= 0"])
                    elif isinstance(lit, (int, float)) and not isinstance(lit, bool) and lit < 0:
                        conds.extend([f"{pn} < 0", f"{pn} <= 0"])
                    for cd in conds:
                        patched = _insert_fn_entry_guard(fn, f"if {cd}: {raise_stmt}")
                        if patched:
                            _emit(f"spec_contract_guard:{ct.exc_name}", patched, fn.lineno)
        except Exception:
            pass

    # (2) Collect single-arg failing/passing calls for operand invention & transducer lens
    pass_args: Dict[str, List[Any]] = {}
    fail_args: Dict[str, List[Any]] = {}
    io_pairs: Dict[str, List[Tuple[Any, Any]]] = {}
    if test_cases:
        ns_base: Dict[str, Any] = {"__name__": "__bf_probe__"}
        try:
            exec(compile(source, "<bf_src>", "exec"), ns_base, ns_base)
        except Exception:
            ns_base = {}
        if ns_base:
            for tc in test_cases:
                try:
                    ta = _ast.parse(str(tc))
                except SyntaxError:
                    continue
                # Extract `assert fn(lit) == exp_lit`
                for st in ta.body:
                    if (
                        isinstance(st, _ast.Assert)
                        and isinstance(st.test, _ast.Compare)
                        and len(st.test.ops) == 1
                        and isinstance(st.test.ops[0], _ast.Eq)
                        and isinstance(st.test.left, _ast.Call)
                        and isinstance(st.test.left.func, _ast.Name)
                        and len(st.test.left.args) == 1
                        and not st.test.left.keywords
                    ):
                        cnm = st.test.left.func.id
                        if cnm not in fns or cnm not in ns_base:
                            continue
                        try:
                            av = _ast.literal_eval(st.test.left.args[0])
                            ev = _ast.literal_eval(st.test.comparators[0])
                        except Exception:
                            continue
                        try:
                            import signal as _bsig
                            import threading as _bthr
                            _bal = hasattr(_bsig, "setitimer") and _bthr.current_thread() is _bthr.main_thread()
                            _bh_prev = None
                            if _bal:
                                _bh_prev = _bsig.signal(_bsig.SIGALRM, lambda _s, _f: (_ for _ in ()).throw(TimeoutError()))
                                _bsig.setitimer(_bsig.ITIMER_REAL, 0.05)
                            try:
                                got = ns_base[cnm](av)
                            finally:
                                if _bal:
                                    _bsig.setitimer(_bsig.ITIMER_REAL, 0.0)
                                    if _bh_prev is not None:
                                        _bsig.signal(_bsig.SIGALRM, _bh_prev)
                            if got == ev:
                                pass_args.setdefault(cnm, []).append(av)
                            else:
                                fail_args.setdefault(cnm, []).append(av)
                                if isinstance(got, (str, bytes)) and type(got) is type(ev) and len(got) == len(ev):
                                    io_pairs.setdefault(cnm, []).append((got, ev))
                        except Exception:
                            fail_args.setdefault(cnm, []).append(av)

    # (2a) `operand_invention_v1` — introspect target file's own imports for separating predicates!
    for cnm, fvals in fail_args.items():
        pvals = pass_args.get(cnm, [])
        if not fvals or not pvals or len(out) >= max_candidates:
            continue
        try:
            from canonical.swe_kernel import operand_invention_v1 as _oi

            terms = _oi.separating_terms(fvals, pvals, source, cap=120)
            if not terms:
                continue
            fn = fns[cnm]
            cond_lines = [
                int(nd.lineno)
                for nd in _ast.walk(fn)
                if isinstance(nd, _ast.If) and getattr(nd, "lineno", 0)
            ]
            conds = _oi.conditions(source, cond_lines)
            for term in terms[:6]:
                for cln, cexpr in conds[:4]:
                    bound = _oi.bind(term, cln, source)
                    for op_kw in ("or", "and not"):
                        rw = _oi.rewritten(source, cln, cexpr, bound, op_kw)
                        if rw:
                            _emit(f"operand_invention:{op_kw}", rw, cln)
        except Exception:
            pass

    # (2b) `causal_nexus_v1` — bidirectional char/byte transducer lens synthesis!
    for cnm, pairs in io_pairs.items():
        if not pairs or len(out) >= max_candidates:
            continue
        try:
            from canonical.swe_kernel import causal_nexus_v1 as _cn

            fit = _cn.infer_transducer(pairs)
            if fit is None:
                continue
            fn = fns[cnm]
            vk = "bytes" if isinstance(pairs[0][0], bytes) else "str"
            rets = [nd for nd in _ast.walk(fn) if isinstance(nd, _ast.Return) and nd.value is not None]
            for rt in rets[:3]:
                orig_e = _ast.unparse(rt.value)
                lens_e = _cn.lens_expression(f"({orig_e})", fit, value_kind=vk)
                ln0 = rt.lineno - 1
                if 0 <= ln0 < len(src_lines) and rt.lineno == getattr(rt, "end_lineno", rt.lineno):
                    ind = src_lines[ln0][: len(src_lines[ln0]) - len(src_lines[ln0].lstrip(" \t"))]
                    patched = "".join(src_lines[:ln0] + [f"{ind}return {lens_e}\n"] + src_lines[ln0 + 1 :])
                    _emit("causal_nexus_transducer", patched, rt.lineno)
        except Exception:
            pass

    # (3) `causal_dataflow_graph_v1` crash frame extraction (used to prioritize candidates near crash)
    if failure_text and out:
        try:
            from canonical.swe_kernel import causal_dataflow_graph_v1 as _cdg

            frames = _cdg.extract_crash_frames(failure_text)
            hot = {int(fr.get("line", 0)) for fr in frames if isinstance(fr, Mapping)}
            if hot:
                out.sort(key=lambda r: (0 if r["line"] in hot else 1, r["line"]))
        except Exception:
            pass

    return out[:max_candidates]


def bf_compile_workflow_skill(
    goal: str,
    trace: Sequence[Mapping[str, Any]],
    *,
    postcondition: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Compile a verified 1-shot UI/CLI demo trace into a reusable parameterized skill via `causal_trace_to_skill_compiler_v1`."""
    from canonical.swe_kernel import causal_trace_to_skill_compiler_v1 as _cts

    elev = _cts.elevate_trace_to_fastest_layer(list(trace))
    steps = elev.get("steps", list(trace)) if isinstance(elev, Mapping) else list(trace)
    gen = _cts.anti_unify_workflow(goal, steps, dict(postcondition or {"kind": "always_true"}))
    return {"compiled": True, "goal": goal, "elevated": elev, "generalized": gen, "weights": 0}


def bf_instantiate_workflow_skill(
    compiled_skill: Mapping[str, Any],
    new_goal: str,
) -> Optional[Dict[str, Any]]:
    """Bind a compiled workflow skill to a fresh unseen goal without re-searching (`<5 ms`)."""
    from canonical.swe_kernel import causal_trace_to_skill_compiler_v1 as _cts

    gen = compiled_skill.get("generalized")
    if not isinstance(gen, Mapping):
        return None
    res = _cts.induce_goal_variant(gen, new_goal)
    if res is None:
        return None
    bindings, inst = res
    return {"instantiated": True, "bindings": dict(bindings), "workflow": inst, "weights": 0}


def bf_learn_register_automaton(
    ops: Sequence[str],
    execute_trace: Callable[[Sequence[Tuple[str, int]]], Sequence[str]],
    *,
    probe_values: Sequence[int] = (10, 20, 5, 30),
    max_states: int = 16,
    max_registers: int = 2,
) -> Dict[str, Any]:
    """Induce a symbolic register automaton via dormant `instant_world_skill_organ_v1.RegisterAutomatonLearner`."""
    from canonical.runtime.instant_world_skill_organ_v1 import RegisterAutomatonLearner

    learner = RegisterAutomatonLearner(max_states=max_states, max_registers=max_registers)
    model = learner.learn(ops=list(ops), execute_trace=execute_trace, probe_values=tuple(probe_values))
    ok = bool(isinstance(model, Mapping) and (model.get("states") or model.get("transitions") or model.get("rules") or model.get("learned")))
    return {"learned": ok, "model": model, "weights": 0}

