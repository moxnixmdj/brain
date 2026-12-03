#!/usr/bin/env python3
"""Identity-injection lane (`identity_injection_lane_v1`) — planned action A2.

The complexity class
--------------------
**Missing operand -> monoid identity default.** When a test calls a function
with a literal ``None`` argument and asserts the call equals a constant, and
the function's returned expression is a pure ``BinOp``/``UnaryOp`` chain over
constants and parameters, the lane *solves the equation*

    fold(return_expr, param := identity) == expected_literal

for each identity element of the monoid(s) appearing in the chain
(``Add -> {0, ""}``, ``Mult -> {1}``). When a solution exists, the proposal is
a single-operand guard that preserves every other behavior:

    return "[" + tag + "]"  ->  return "[" + (tag if tag is not None else "") + "]"

Why this is a class and not a template
--------------------------------------
Nothing here names a task. The lane is: parse the assertion obligation ->
walk pure expression chains -> bind the identity into an evaluation
environment -> fold with real Python semantics -> compare to the constant the
test demands -> emit guarded source. Adding ``Sub``/``BitOr``/container
identities to ``MONOID_IDENTITIES`` extends the class; adding an ``if`` that
mentions a task name is banned by the pre-action math gate (rule: a primitive
must expand a complexity class, never one named task).

Soundness is inherited, not claimed
-----------------------------------
Proposals are *verified* by the project's own honest runner
(``stdlib_cow_test_runner_v1.run_targets_cow_fork`` with zero-disk overlays).
The lane returns a pass only when the full bound test suite passes with the
patch applied; otherwise it returns ``None`` and the caller stays
``FAIL_CLOSED``. No identity that does not make the real tests green is ever
reported.

Authority: NONE_SANDBOX. Model calls: 0. Network: none. Stored parameters: 0.
"""
from __future__ import annotations

import ast
import copy
import pathlib
from typing import Any, Mapping, Sequence

SCHEMA = "IDENTITY_INJECTION_LANE_V1"
AUTHORITY = "NONE_SANDBOX"

# The monoid identities the lane can inject. Extend this map to widen the
# class; never widen it by naming a task.
MONOID_IDENTITIES: Mapping[type, tuple[Any, ...]] = {
    ast.Add: (0, ""),
    ast.Mult: (1,),
}

# Pure-expression evaluation: only these node kinds may appear in a foldable
# chain. Anything else (Call, Attribute, Subscript, comprehension, ...) makes
# the expression non-foldable and the lane moves on (fail-closed).
_FOLDABLE = (ast.Constant, ast.Name, ast.BinOp, ast.UnaryOp)

_MAX_PROPOSALS = 12
_VERIFY_TIMEOUT_S = 10.0
_FOLD_SIZE_CAP = 1024  # guard against "a" * 10**9 style blowups


def _is_pure(node: ast.AST) -> bool:
    return isinstance(node, _FOLDABLE)


def _fold(node: ast.AST, env: Mapping[str, Any]) -> Any:
    """Evaluate a pure constant expression with ``env``-bound names.

    Raises on any impurity, unknown name, unsafe size, or evaluation error —
    the caller treats every exception as "no solution here".
    """
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise KeyError(node.id)
        return env[node.id]
    if isinstance(node, ast.UnaryOp):
        value = _fold(node.operand, env)
        if isinstance(node.op, ast.USub):
            return -value
        if isinstance(node.op, ast.UAdd):
            return +value
        if isinstance(node.op, ast.Not):
            return not value
        raise ValueError(type(node.op).__name__)
    if isinstance(node, ast.BinOp):
        left = _fold(node.left, env)
        right = _fold(node.right, env)
        for v in (left, right):
            if isinstance(v, (int, str, list, tuple)) and abs_len(v) > _FOLD_SIZE_CAP:
                raise ValueError("SIZE_CAP")
        ops: Mapping[type, Any] = {
            ast.Add: lambda a, b: a + b,
            ast.Sub: lambda a, b: a - b,
            ast.Mult: lambda a, b: a * b,
            ast.FloorDiv: lambda a, b: a // b,
            ast.Mod: lambda a, b: a % b,
        }
        fn = ops.get(type(node.op))
        if fn is None:
            raise ValueError(type(node.op).__name__)
        return fn(left, right)
    raise ValueError(type(node).__name__)


def abs_len(v: Any) -> int:
    try:
        return len(v)
    except TypeError:
        return 0 if isinstance(v, (int, float)) else _FOLD_SIZE_CAP + 1


def parse_obligations(test_sources: Mapping[str, str]) -> list[dict[str, Any]]:
    """Extract ``f(..., None, ...) == CONSTANT`` obligations from test files.

    Covers plain ``assert`` equality and ``self.assertEqual(f(x), CONST)``.
    A None-valued positional or keyword argument marks the missing operand.
    """
    out: list[dict[str, Any]] = []
    for test_file, src in sorted(test_sources.items()):
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            call: ast.AST | None = None
            expected: ast.AST | None = None
            if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
                cmp = node.test
                if (
                    len(cmp.ops) == 1
                    and isinstance(cmp.ops[0], ast.Eq)
                    and len(cmp.comparators) == 1
                ):
                    call, expected = cmp.left, cmp.comparators[0]
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("assertEqual", "assertTupleEqual")
                and len(node.args) == 2
            ):
                call, expected = node.args[0], node.args[1]
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                continue
            if not isinstance(expected, ast.Constant):
                continue
            none_params: list[tuple[str, Any]] = []
            for pos, arg in enumerate(call.args):
                if isinstance(arg, ast.Constant) and arg.value is None:
                    none_params.append(("pos", pos))
            for kw in call.keywords:
                if kw.arg and isinstance(kw.value, ast.Constant) and kw.value.value is None:
                    none_params.append(("name", kw.arg))
            if none_params:
                out.append({
                    "test_file": test_file,
                    "func": call.func.id,
                    "none_params": none_params,
                    "expected": expected.value,
                })
    return out


def _returns_of(fn: ast.AST) -> list[ast.Return]:
    out: list[ast.Return] = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Return) and node.value is not None:
            out.append(node)
    return out


def _param_names(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    a = fn.args
    return [x.arg for x in (*a.posonlyargs, *a.args)]


def propose_edits(
    root: pathlib.Path,
    candidate_files: Sequence[str],
    obligations: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Solve the identity equation per (function, return, missing param).

    Returns bounded, deduplicated edit proposals; verification decides truth.
    """
    edits: list[dict[str, Any]] = []
    seen_sources: set[tuple[str, str]] = set()
    for rel in candidate_files:
        path = root / rel
        try:
            src = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for fn in funcs:
            params = _param_names(fn)
            for ob in obligations:
                if ob["func"] != fn.name:
                    continue
                bad_names: list[str] = []
                for kind, val in ob["none_params"]:
                    if kind == "pos" and isinstance(val, int) and val < len(params):
                        bad_names.append(params[val])
                    elif kind == "name" and val in params:
                        bad_names.append(val)
                if not bad_names:
                    continue
                for ret in _returns_of(fn):
                    if not _is_pure(ret.value):
                        continue
                    expr_names = {n.id for n in ast.walk(ret.value) if isinstance(n, ast.Name)}
                    chain_ops = sorted(
                        (type(n.op) for n in ast.walk(ret.value) if isinstance(n, ast.BinOp)),
                        key=lambda t: getattr(t, "__name__", ""),
                    )
                    for bad in bad_names:
                        if bad not in expr_names:
                            continue
                        for op in chain_ops:
                            for ident in MONOID_IDENTITIES.get(op, ()):
                                try:
                                    folded = _fold(copy.deepcopy(ret.value), {bad: ident})
                                except Exception:
                                    continue
                                if folded != ob["expected"] or type(folded) is not type(ob["expected"]):
                                    continue
                                patched = _guard_source(src, ret, bad, ident)
                                if patched is None or (rel, patched) in seen_sources:
                                    continue
                                seen_sources.add((rel, patched))
                                edits.append({
                                    "file": rel,
                                    "original": src,
                                    "patched": patched,
                                    "func": fn.name,
                                    "param": bad,
                                    "identity": ident,
                                    "monoid": getattr(op, "__name__", "?"),
                                    "expected": ob["expected"],
                                    "test_file": ob["test_file"],
                                })
                                if len(edits) >= _MAX_PROPOSALS:
                                    return edits
    return edits


def _guard_source(src: str, ret: ast.Return, bad: str, ident: Any) -> str | None:
    """Replace every occurrence of ``bad`` inside the return statement with a
    None-guard that yields the solved identity. Text surgery, positions from
    the AST; reverse document order keeps offsets valid."""
    occurrences: list[tuple[int, int, int]] = []
    for node in ast.walk(ret):
        if isinstance(node, ast.Name) and node.id == bad:
            if node.lineno is None or node.end_lineno is None:
                return None
            occurrences.append((node.lineno, node.col_offset, node.end_col_offset or node.col_offset))
    if not occurrences:
        return None
    guarded = f"({bad} if {bad} is not None else {ident!r})"
    lines = src.splitlines(keepends=True)
    for lineno, col, end_col in sorted(occurrences, key=lambda t: (-t[0], -t[1])):
        line = lines[lineno - 1]
        lines[lineno - 1] = line[:col] + guarded + line[end_col:]
    return "".join(lines)


def attempt(
    root: str | pathlib.Path,
    test_targets: Sequence[str],
    candidate_files: Sequence[str],
    *,
    timeout_s: float = _VERIFY_TIMEOUT_S,
) -> dict[str, Any] | None:
    """Propose + verify with the project's own runner. Accepted edit or None.

    Fail-closed by construction: the only ``pass: True`` this lane can return
    is one where ``run_targets_cow_fork`` observed the full target suite green
    with the patch applied as a zero-disk overlay.
    """
    root = pathlib.Path(root).resolve()
    if not root.is_dir():
        return None
    test_sources: dict[str, str] = {}
    for target in test_targets:
        rel = str(target).split("::")[0]
        fp = root / rel
        if fp.is_file():
            try:
                test_sources[rel] = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
    obligations = parse_obligations(test_sources)
    if not obligations:
        return None
    edits = propose_edits(root, candidate_files, obligations)
    if not edits:
        return None
    from canonical.swe_kernel import stdlib_cow_test_runner_v1 as cow_runner

    for edit in edits:
        try:
            res = cow_runner.run_targets_cow_fork(
                root,
                list(test_targets),
                overlays={edit["file"]: edit["patched"]},
                timeout_s=timeout_s,
                capture_frames=False,
            )
        except Exception:
            continue
        failed = list(res.get("failed_nodeids") or ())
        passed = int(res.get("passed") or 0)
        rc = res.get("rc")
        if failed or rc not in (0, None) or passed <= 0:
            continue
        return {
            "schema": SCHEMA,
            "authority": AUTHORITY,
            "pass": True,
            "status": "PASS__IDENTITY_INJECTION_LANE",
            "edit": {k: edit[k] for k in ("file", "func", "param", "identity", "monoid", "expected", "test_file")},
            "patched_source": edit["patched"],
            "verified_by": "canonical.swe_kernel.stdlib_cow_test_runner_v1.run_targets_cow_fork (overlay)",
            "passed_count": passed,
            "model_calls": 0,
        }
    return None


EXPORTS = (
    "attempt", "propose_edits", "parse_obligations", "MONOID_IDENTITIES",
    "SCHEMA", "AUTHORITY",
)
