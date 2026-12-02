#!/usr/bin/env python3
"""One loop: goal -> contract -> propose -> verify -> learn -> answer.

This module adds no algorithm.  Every engine it calls already existed in this tree under a name
that did not say what it was for.  What was missing is the loop that decides which one the goal
needs, proves the result, and keeps it.

The routing key is the only thing that has ever mattered: **what kind of contract the goal carries.**

    repair      a program and a test that fails on it      -> angelic execution + OE synthesis
    synthesize  a signature and input/output examples      -> bottom-up observational equivalence
    compute     an arithmetic expression                   -> exact evaluation
    recall      a goal whose verified artifact is known    -> the store, in microseconds
    refuse      anything else, naming the contract missing

A result is returned only if it was verified by execution.  A verified result is stored, so the
second time the same contract is asked the answer is a lookup: that is the whole of "instant
learning" here, and it is measured rather than asserted.
"""
from __future__ import annotations

import ast
import hashlib
import json
import operator
import pathlib
import re
import time
from typing import Any, Mapping, Sequence

ROOT = pathlib.Path(__file__).resolve().parents[2]
STORE = ROOT / "canonical" / "state" / "ONE_LOOP_VERIFIED_V1.json"

_ARITH = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos,
}
_NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                 "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
                 "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
                 "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
                 "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
                 "hundred": 100, "thousand": 1000}
_OP_WORDS = {"plus": "+", "add": "+", "added": "+", "minus": "-", "subtract": "-", "subtracted": "-",
             "times": "*", "multiplied": "*", "multiply": "*", "divided": "/", "divide": "/",
             "over": "/", "modulo": "%", "mod": "%", "power": "**", "to the power of": "**"}


# ----------------------------------------------------------------------------- the store
def _load_store() -> dict[str, Any]:
    if STORE.is_file():
        try:
            return json.loads(STORE.read_text())
        except Exception:
            return {}
    return {}


def _save_store(store: Mapping[str, Any]) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(store, indent=1, sort_keys=True))


def _key(family: str, contract: str) -> str:
    return family + ":" + hashlib.sha256(contract.encode()).hexdigest()[:24]


# ----------------------------------------------------------------------------- compute
def _eval_arith(node: ast.AST) -> Any:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _ARITH:
        return _ARITH[type(node.op)](_eval_arith(node.left), _eval_arith(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ARITH:
        return _ARITH[type(node.op)](_eval_arith(node.operand))
    raise ValueError("not an arithmetic expression")


def extract_expression(goal: str) -> str | None:
    """The arithmetic a sentence states, or None.  This is a class, not a template: any expression
    over + - * / // % ** and literals is one contract."""
    text = goal.lower().replace("?", " ").replace(",", " ")
    for word, sym in _OP_WORDS.items():
        text = re.sub(rf"\b{re.escape(word)}\b", f" {sym} ", text)
    for word, value in _NUMBER_WORDS.items():
        text = re.sub(rf"\b{word}\b", str(value), text)
    text = re.sub(r"\bwhat\b|\bis\b|\bthe\b|\bof\b|\bby\b", " ", text)
    m = re.search(r"[-+*/%().\d\s**]+", text)
    if not m:
        return None
    expr = " ".join(m.group(0).split())
    if not re.search(r"\d", expr) or not re.search(r"[-+*/%]", expr):
        return None
    try:
        ast.parse(expr, mode="eval")
    except SyntaxError:
        return None
    return expr


# ----------------------------------------------------------------------------- contracts
def _doctest_examples(text: str, entry: str) -> list[tuple[tuple[Any, ...], Any]]:
    from canonical.tools.real_distribution_gate_v1 import doctest_examples, assert_examples

    ex = doctest_examples(text, entry)
    if not ex:
        ex = assert_examples([l for l in text.splitlines() if l.strip().startswith("assert")], entry)
    return ex


def _params_of(text: str, entry: str) -> list[str] | None:
    from canonical.tools.real_distribution_gate_v1 import params_of

    return params_of(text, entry)


# ----------------------------------------------------------------------------- the loop
def solve(
    goal: str,
    *,
    repo_root: str | pathlib.Path | None = None,
    target: str | None = None,
    test: str | None = None,
    timeout_s: int = 90,
    learn: bool = True,
) -> dict[str, Any]:
    """Turn a goal into a verified answer, or refuse and say which contract is missing."""
    t0 = time.time()
    goal = str(goal or "")

    # ---- family: repair -------------------------------------------------------------
    if repo_root and target and test:
        contract = f"{pathlib.Path(repo_root).resolve()}::{target}::{test}"
        k = _key("repair", contract)
        store = _load_store()
        if k in store:
            return {"family": "repair", "status": "PASS", "source": "LEARNED", "seconds": round(time.time() - t0, 6),
                    "patched_source": store[k]["artifact"], "verified": True}
        from canonical.swe_kernel.angelic_oe_synthesizer_v1 import repair_file_angelic_oe

        res = repair_file_angelic_oe(str(repo_root), target, test, failing_nodeid=None,
                                     timeout_s=timeout_s, verify_with_sentinel=True)
        patched = res.get("patched_source") if res.get("repaired") else None
        out = {"family": "repair", "status": "PASS" if patched else "FAIL", "source": "SEARCH",
               "seconds": round(time.time() - t0, 3), "patched_source": patched,
               "verified": bool(patched), "reason": res.get("reason")}
        if patched and learn:
            store[k] = {"artifact": patched, "contract": contract, "at": time.time()}
            _save_store(store)
        return out

    # ---- family: synthesize ----------------------------------------------------------
    m = re.search(r"def\s+([A-Za-z_]\w*)\s*\(", goal)
    if m:
        entry = m.group(1)
        params = _params_of(goal, entry)
        examples = _doctest_examples(goal, entry)
        if params and examples:
            contract = json.dumps([entry, params, [[list(a), w] for a, w in examples]], default=repr)
            k = _key("synthesize", contract)
            store = _load_store()
            if k in store:
                return {"family": "synthesize", "status": "PASS", "source": "LEARNED",
                        "seconds": round(time.time() - t0, 6), "code": store[k]["artifact"], "verified": True}
            from canonical.runtime.swe_observational_program_synthesizer_v1 import (
                synthesize_python_function_body)
            from canonical.tools.real_distribution_gate_v1 import check_examples

            body = synthesize_python_function_body(params, examples, max_weight=4, max_bank_size=900)
            if not body:
                return {"family": "synthesize", "status": "FAIL", "reason": "NO_CANDIDATE_IN_BUDGET",
                        "examples": len(examples), "seconds": round(time.time() - t0, 3)}
            code = goal.split("\n>>>")[0].rstrip() + "\n" + "\n".join(
                "    " + l if l.strip() else l for l in body.splitlines()) + "\n"
            ok, detail = check_examples(code, entry, examples)
            out = {"family": "synthesize", "status": "PASS" if ok else "FAIL", "source": "SEARCH",
                   "code": code, "verified": ok, "verified_against": "the examples in the goal only",
                   "seconds": round(time.time() - t0, 3), "detail": None if ok else detail[-200:]}
            if ok and learn:
                store[k] = {"artifact": code, "contract": contract, "at": time.time()}
                _save_store(store)
            return out
        return {"family": "synthesize", "status": "REFUSED",
                "reason": "NO_EXAMPLES_IN_GOAL" if params else "NO_SIGNATURE_IN_GOAL",
                "missing_contract": "at least one input/output example for " + entry,
                "seconds": round(time.time() - t0, 4)}

    # ---- family: compute -------------------------------------------------------------
    expr = extract_expression(goal)
    if expr:
        contract = expr
        k = _key("compute", contract)
        store = _load_store()
        if k in store:
            return {"family": "compute", "status": "PASS", "source": "LEARNED",
                    "seconds": round(time.time() - t0, 6), "answer": store[k]["artifact"], "verified": True}
        try:
            value = _eval_arith(ast.parse(expr, mode="eval").body)
        except Exception as e:
            return {"family": "compute", "status": "FAIL", "reason": type(e).__name__, "expression": expr}
        out = {"family": "compute", "status": "PASS", "source": "SEARCH", "expression": expr,
               "answer": value, "verified": True, "seconds": round(time.time() - t0, 4)}
        if learn:
            store[k] = {"artifact": value, "contract": contract, "at": time.time()}
            _save_store(store)
        return out

    # ---- family: refuse --------------------------------------------------------------
    return {"family": "refuse", "status": "REFUSED", "seconds": round(time.time() - t0, 4),
            "reason": "NO_CONTRACT_IN_GOAL",
            "missing_contract": ("a failing test and the file it fails on (repair), or a signature "
                                 "with input/output examples (synthesize), or an arithmetic "
                                 "expression (compute)"),
            "goal": goal[:200]}


if __name__ == "__main__":
    import sys

    for g in sys.argv[1:] or ["What is 17 multiplied by 23?"]:
        print(json.dumps(solve(g), default=str))
