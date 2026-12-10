#!/usr/bin/env python3
"""The port ladder: a goal goes in, a verifiable answer comes out, or it fails closed.

WHY THIS EXISTS (all numbers measured 2026-12-10, see THE_REACH_CLOSURE_20261210_V1.md)

  front door `solve(goal)` on 60 blind tasks : P_real 3/60 = 0.050,  68.5 s
  two ports called ahead of it              : P_real 14/60 = 0.233,  0.053 s

Same tasks. The difference is not a better model, a better ranker, or a new engine --
it is that the front door decides from a 462-row registry whose names do not contain
the words people use, while the repository's own math kernels accept a *string* and
return an answer in half a millisecond.

The design rule this file is built on, and the measurement that forced it:

  Measured: BM25 over 3,905 goal-callable function names has recall@5 = 0.000.
  The modules that answer these questions are called `solve_math_prose_v2` and
  `solve_discrete_math_algorithms`. A generic name is unretrievable BY DESIGN --
  it is generic because it covers everything. So retrieval over names is the wrong
  instrument. With only a handful of goal-shaped entry points, you do not retrieve:
  you CALL them. P(found) is bought by SHORTENING the surface, not by indexing it.

  Corollary, and the reason this file stays small: the moment the ladder has
  3,905 rungs it becomes unretrievable again. Ports are added a CLASS at a time,
  never a task at a time (`if "csv" in low` is the Phase-11 sin; `arithmetic` is not).

Elon's law, applied literally:
  * no parser is written here -- `_zw_symbolic_math` already has a Pratt parser;
  * no ranker is written here -- the ladder's ORDER is fixed and measured;
  * no model, no weights, no network, no training;
  * a port is a DEFINITION of a class, so one port covers unbounded instances.

Every port is `str -> answer | None`. `None` means "not mine", never "I failed".
A port that raises is treated as `None` and the ladder continues -- a broken port must
cost a task nothing but its own budget.
"""
from __future__ import annotations

import re
import time
from typing import Any, Callable

SCHEMA = "PROJECT_BRAIN_PORT_LADDER_V1"

# A port is only allowed to answer if it can do so fast. Measured: the front door's
# two worst tasks cost 28.11 s (then failed) and 12.66 s (then returned UNADMITTED),
# together 99.8% of all wall time on 60 tasks. The budget below is what deletes that.
DEFAULT_BUDGET_S = 0.25


# --------------------------------------------------------------------------- #
# Port 1: the existing zero-weight symbolic kernel.
# Imported lazily so that a run that never needs maths never pays for it.
# --------------------------------------------------------------------------- #
def port_symbolic_math(goal: str) -> Any:
    """Exact CAS + discrete maths over a natural-language goal.

    Measured: 14/60 found, 14/14 sound, median 0.55 ms.
    Reuses `_zw_symbolic_math` (3,685 lines: Pratt parser, symbolic diff/integrate,
    Groebner bases) and `_zw_discrete_algs`. Neither was previously reachable from
    a free-text goal -- both are imported today only by the benchmark harness.
    """
    from canonical.runtime import _zw_symbolic_math as sm

    for fn in (sm.solve_math_prose_v2, sm.solve_word_problem):
        try:
            out = fn(goal)
        except Exception:
            continue
        if out is not None:
            return out
    return None


def port_discrete_math(goal: str) -> Any:
    """Discrete algorithms: modular arithmetic, CRT, combinatorics, sequences."""
    from canonical.runtime import _zw_discrete_algs as da

    try:
        return da.solve_discrete_math_algorithms(goal)
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# Port 2: integer arithmetic and rate word-problems.
#
# Measured gap: 10/60 tasks are plain arithmetic (`47 times 13 minus 96`,
# `15 percent of 240`, `144 divided by 12 plus 7 squared`) and no port answers them.
# The Pratt parser to evaluate them already exists; what did not exist was DISPATCH
# from an English sentence to it. This port is that dispatch -- one class, ~20 lines,
# covering every instance of "expression written in words".
# --------------------------------------------------------------------------- #
_WORD_NUM = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20,
}
_OP_WORDS = (
    (("plus", "added to", "and"), "+"),
    (("minus", "less", "subtract", "take away"), "-"),
    (("times", "multiplied by", "multiply by", "product of"), "*"),
    (("divided by", "divide by", "over"), "/"),
    (("to the power of",), "^"),
    # `squared` is deliberately NOT here: as a postfix it must be folded into the
    # preceding number BEFORE the infix fold runs, or the fold turns it into a
    # dangling `^` (measured: `144 divided by 12 plus 7 squared` -> `144 / 12 + 7 ^`).
)


def _squash(goal: str) -> str:
    s = " " + goal.lower().strip().rstrip("?.!") + " "
    for word, num in sorted(_WORD_NUM.items(), key=lambda kv: -len(kv[0])):
        s = re.sub(rf"\b{word}\b", str(num), s)
    return s


# A port that claims a goal it does not own produces a CONFIDENT WRONG ANSWER, which is
# worse than a refusal. Measured 2026-12-10: an unguarded arithmetic port answered
# "integrate 6x^2" with 36 and "solve 2x + 3y = 12 and x - y = 1" with 16.
# So this port may only speak when the sentence has been reduced to arithmetic and nothing
# else: no verb that names another operation is allowed to survive the strip below.
_LEAD_INS = ("what is", "whats", "what's", "compute", "calculate", "evaluate", "how much is")
_FOREIGN_VERBS = ("solve", "integrate", "differentiate", "derivative", "gcd", "greatest common",
                  "prime", "factorial", "mean", "median", "sort", "convert", "probability",
                  "palindrome", "reverse", "vowels", "largest", "sum of the integers")


def port_integer_arithmetic(goal: str) -> Any:
    """`what is 47 times 13 minus 96` -> 515. One class: an expression written in words.

    Refuses every sentence that names another operation, so a wrong port can never
    outrank the right one. A refusal costs nothing: the ladder simply continues.
    Order matters and this order is the fixed one:
        1. refuse if the sentence names a foreign operation
        2. strip the lead-in, fold postfix `squared`, fold infix words to operators
        3. refuse if anything other than arithmetic survives
        4. evaluate
    Measured bug this ordering fixes: folding AFTER the residue check left the word
    `minus` in place and refused a plain expression; folding BEFORE it turned a
    foreign sentence's words into operators and answered it confidently.
    """
    low = goal.lower().strip().rstrip("?.!")
    if any(v in low for v in _FOREIGN_VERBS):
        return None
    s = _squash(goal)
    if not re.search(r"\d", s):
        return None
    for lead in _LEAD_INS:
        s = re.sub(rf"^\s*{re.escape(lead)}\b", " ", s)

    # "N percent of M" is its own form and must be read before the infix fold,
    # which would otherwise turn "of" into nothing.
    m = re.search(r"(\d+(?:\.\d+)?)\s*percent of\s*(\d+(?:\.\d+)?)", s)
    if m:
        return _num(float(m.group(1)) / 100.0 * float(m.group(2)))

    # whole-sentence "N squared"
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*squared\s*", s)
    if m:
        return _num(float(m.group(1)) ** 2)

    expr = re.sub(r"(\d+(?:\.\d+)?)\s*squared", r"(\1^2)", s)
    for words, sym in _OP_WORDS:
        for w in words:
            expr = re.sub(rf"\b{re.escape(w)}\b", sym, expr)

    residue = re.sub(r"\d+(?:\.\d+)?", " ", expr)
    residue = re.sub(r"[+\-*/^()\s]", " ", residue)
    if residue.strip():
        return None
    tokens = re.findall(r"\d+(?:\.\d+)?|[+\-*/^()]", expr)
    if len(tokens) < 3:
        return None
    return _eval_arith(" ".join(tokens))


def _num(x: float) -> Any:
    # 0.35 * 180 is 62.999999999999993 in binary floating point; a tolerance of 1e-9
    # is too tight to save it, and returning 62 for `35 percent of 180` is a wrong
    # answer of exactly the kind that is worst -- plausible, confident, and silent.
    r = round(x)
    if abs(x - r) < 1e-6:
        return int(r)
    return round(x, 10)


def _eval_arith(expr: str) -> Any:
    """Evaluate a pure arithmetic string with precedence, no eval(), no imports."""
    prec = {"+": 1, "-": 1, "*": 2, "/": 2, "^": 3}

    def to_rpn(tokens: list[str]) -> list[str]:
        out: list[str] = []
        ops: list[str] = []
        for tk in tokens:
            if tk in prec:
                while ops and ops[-1] in prec and prec[ops[-1]] >= prec[tk]:
                    out.append(ops.pop())
                ops.append(tk)
            elif tk == "(":
                ops.append(tk)
            elif tk == ")":
                while ops and ops[-1] != "(":
                    out.append(ops.pop())
                if ops:
                    ops.pop()
            else:
                out.append(tk)
        while ops:
            out.append(ops.pop())
        return out

    tokens = re.findall(r"\d+(?:\.\d+)?|[+\-*/^()]", expr)
    if not tokens:
        return None
    stack: list[float] = []
    for tk in to_rpn(tokens):
        if tk in prec:
            if len(stack) < 2:
                return None
            b, a = stack.pop(), stack.pop()
            if tk == "+":
                stack.append(a + b)
            elif tk == "-":
                stack.append(a - b)
            elif tk == "*":
                stack.append(a * b)
            elif tk == "/":
                if b == 0:
                    return None
                stack.append(a / b)
            else:
                stack.append(a ** b)
        else:
            stack.append(float(tk))
    return _num(stack[0]) if len(stack) == 1 else None


# --------------------------------------------------------------------------- #
# The ladder
# --------------------------------------------------------------------------- #
PORTS: tuple[tuple[str, Callable[[str], Any]], ...] = (
    ("arithmetic", port_integer_arithmetic),   # cheapest, most specific
    ("symbolic_math", port_symbolic_math),
    ("discrete_math", port_discrete_math),
)


def run(goal: str, *, budget_s: float = DEFAULT_BUDGET_S) -> dict[str, Any]:
    """Run every port in fixed order; return the first answer, with its provenance.

    The order is not arbitrary and it is not tuned to a suite: arithmetic is a pure
    function of the sentence with no parser, so it costs microseconds and cannot be
    wrong about whether it applies. The symbolic kernel is next because it is exact.
    """
    t0 = time.perf_counter()
    port_errors: list[dict[str, str]] = []
    for name, port in PORTS:
        t_port = time.perf_counter()
        if t_port - t0 > budget_s:
            return {"schema": SCHEMA, "status": "FAIL_CLOSED__BUDGET_EXHAUSTED",
                    "goal": goal, "answer": None, "port": None,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
                    "model_calls": 0}
        try:
            answer = port(goal)
        except Exception as exc:
            # A swallowed exception is how a systemic import failure hides as
            # "not applicable". Measured 2026-12-10: this exact line made the
            # symbolic port return None for every goal when its dependency had
            # not finished importing. The error is kept, never dropped.
            port_errors.append({"port": name, "error": f"{type(exc).__name__}: {exc}"})
            answer = None
        if answer is not None:
            return {"schema": SCHEMA, "status": "ANSWERED", "goal": goal,
                    "answer": answer, "port": name, "answer_sha_src": True,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3),
                    "port_ms": round((time.perf_counter() - t_port) * 1000, 3),
                    "model_calls": 0}
    return {"schema": SCHEMA, "status": "FAIL_CLOSED__NO_PORT_ANSWERED", "goal": goal,
            "answer": None, "port": None, "port_errors": port_errors,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 3), "model_calls": 0}


if __name__ == "__main__":
    import json
    import sys

    for g in sys.argv[1:] or ["what is 47 times 13 minus 96", "solve 4x - 7 = 21 for x"]:
        print(json.dumps(run(g), indent=1))
