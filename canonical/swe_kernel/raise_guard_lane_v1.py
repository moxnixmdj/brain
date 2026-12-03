#!/usr/bin/env python3
"""Raise-guard lane (`raise_guard_lane_v1`) — planned action A6.

The complexity class
--------------------
**Oracle-demanded validation.** When the bound suite states that a call
``f(..., V, ...)`` must raise a named builtin exception (``pytest.raises(T)``
blocks, ``self.assertRaises(T)`` / ``assertRaisesRegex(T, msg, ...)`` with a
callable), and the current implementation does something else for that input,
the lane synthesizes an entry guard:

    if <predicate>:
        raise T(<message>)

with predicates from a small generic family over the observed raise-triggering
constant arguments, ordered by generality (each accepted only when the FULL
bound suite stays green under zero-disk overlay verification):

  1. ``param < 0``                  all observed values negative
  2. ``param is not None and param < 0``   None-safe variant of 1
  3. ``param == V``                 all observed values equal

The message comes from the obligation itself (``assertRaisesRegex`` pattern or
literal); never invented. Non-Name exception types, non-constant arguments, and
parameters whose observed values disagree are skipped (fail-closed).

Why this is a class and not a template
--------------------------------------
Nothing here names a task or a fixture. A4 measured that the cold repair can
compose a fix when the guard vocabulary already exists in the file
(``chunked_negative_n``: the apply engine borrowed the in-file "n must be at
least 0" guard) but not when it must synthesize new branches; the A6 lane is
the front-door counterpart: the oracle itself exhibits the demanded behavior
on concrete inputs, and the lane derives only the predicate shape and the
message the oracle states.

Soundness is inherited, not claimed
-----------------------------------
A guard is accepted only when ``stdlib_cow_test_runner_v1.run_targets_cow_fork``
observes the full bound suite green with the patch applied as a zero-disk
overlay. A guard that over-generalizes (e.g. ``n < 0`` crashing a ``None``
input the suite exercises) fails verification and the lane falls through to the
next candidate or returns ``None``. The lane never writes to disk.

Honest limits (measured 2026-12-03, A4 expansion fixtures)
----------------------------------------------------------
Compound obligations are out of class: when a raise obligation conflicts with
a value obligation on the same parameter (the ``backoff_factor_one``
degenerate-parameter case: ``factor == 1.0`` must raise for start != stop but
yield ``[5.0]`` for start == stop), every candidate fails verification and the
lane returns ``None``. That miss stays open until a later lane earns it.

Authority: NONE_SANDBOX. Model calls: 0. Network: none. Stored parameters: 0.
"""
from __future__ import annotations

import ast
import copy
import pathlib
from typing import Any, Mapping, Sequence

SCHEMA = "RAISE_GUARD_LANE_V1"
AUTHORITY = "NONE_SANDBOX"
TIER = "RAISE_GUARD_LANE"

_MAX_PROPOSALS = 12
_VERIFY_TIMEOUT_S = 10.0
_RAISE_METHODS = ("assertRaises", "assertRaisesRegex", "raises")


def _call_target(node: ast.Call) -> str | None:
    f = node.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


def _const_number(node: ast.AST) -> float | int | None:
    """A constant numeric literal, folding simple unary minus/plus.

    ``-1`` parses as ``UnaryOp(USub, Constant(1))``, not ``Constant(-1)``; the
    raise-guard class is dominated by negative-literal arguments, so both shapes
    must resolve. Booleans are excluded (True == 1 would fold an identity the
    oracle never stated).
    """
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        inner = _const_number(node.operand)
        if inner is None or isinstance(inner, bool):
            return None
        return -inner if isinstance(node.op, ast.USub) else inner
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
            and not isinstance(node.value, bool):
        return node.value
    return None


def _const_tuple_values(iter_node: ast.AST) -> list[float | int] | None:
    """Numeric constants of a tuple/list literal iterator, else ``None``."""
    if isinstance(iter_node, (ast.Tuple, ast.List)):
        vals: list[float | int] = []
        for elt in iter_node.elts:
            v = _const_number(elt)
            if v is None:
                return None
            vals.append(v)
        return vals or None
    return None


def _unroll_constant_loops(tree: ast.AST) -> ast.AST:
    """Unroll ``for X in (c1, c2, ...):`` loops into per-constant body copies.

    Oracle suites routinely state a raise obligation over a loop of invalid
    values::

        for v in (-1, -2):
            with self.assertRaisesRegex(ValueError, "must be negative"):
                f(v)

    The obligation parser only records CONSTANT arguments, so without unrolling
    such a loop yields zero obligations and an entire raise class hides behind
    the loop variable. Unrolling rewrites the loop into the body duplicated once
    per constant with ``X`` substituted by that constant, so the existing parser
    sees ``f(-1)`` / ``f(-2)`` directly.

    Purely additive and fail-closed: a tree with no such loop is returned
    unchanged; a loop is unrolled only when the target is a plain ``Name``, the
    iterable is a tuple/list of numeric constants, and there is no ``else``
    clause. Anything else (range() calls, reassigned targets, ``else``, async)
    is left exactly as parsed. Soundness is still inherited from overlay
    verification: an unrolled obligation can only ever propose a guard that the
    FULL bound suite must then accept.
    """

    class _Sub(ast.NodeTransformer):
        def __init__(self, name: str, value: float | int) -> None:
            self._name = name
            self._value = value

        def visit_Name(self, node: ast.Name) -> ast.AST:
            self.generic_visit(node)
            if node.id == self._name and isinstance(node.ctx, ast.Load):
                return ast.copy_location(ast.Constant(value=self._value), node)
            return node

    class _Unroller(ast.NodeTransformer):
        def visit_For(self, node: ast.For) -> ast.AST:
            self.generic_visit(node)  # unroll nested loops first
            if node.orelse or not isinstance(node.target, ast.Name):
                return node
            vals = _const_tuple_values(node.iter)
            if vals is None:
                return node
            out: list[ast.AST] = []
            for v in vals:
                body = copy.deepcopy(node.body)
                for stmt in body:
                    new = _Sub(node.target.id, v).visit(stmt)
                    out.extend(new if isinstance(new, list) else [new])
            return out

    return _Unroller().visit(tree)


def parse_raise_obligations(test_sources: Mapping[str, str]) -> list[dict[str, Any]]:
    """Extract ``f(args...) must raise T[msg]`` obligations from test files.

    Covers ``with pytest.raises(T)`` / ``with self.assertRaises(T)`` blocks and
    ``self.assertRaises(T, callable)`` / ``assertRaisesRegex(T, msg, callable)``
    calls. Only calls whose callee resolves to a bare name/attribute leaf are
    recorded; only constant arguments carry predicate value.
    """
    out: list[dict[str, Any]] = []

    def record(call: ast.Call, exc: ast.AST, msg: Any, test_file: str) -> None:
        if not isinstance(exc, ast.Name):
            return  # builtin names only; module-qualified exceptions are skipped
        name = _call_target(call)
        if name is None:
            return
        const_args: list[tuple[str, Any]] = []
        for pos, arg in enumerate(call.args):
            value = _const_number(arg)
            if value is not None:
                const_args.append((("pos", pos), value))
        for kw in call.keywords:
            value = _const_number(kw.value) if kw.arg else None
            if value is not None:
                const_args.append((("name", kw.arg), value))
        if not const_args:
            return
        out.append({"test_file": test_file, "func": name, "exc": exc.id,
                    "msg": msg if isinstance(msg, str) else None,
                    "args": const_args})

    def find_calls(body: Sequence[ast.AST]) -> list[ast.Call]:
        calls: list[ast.Call] = []
        for node in ast.walk(ast.Module(body=list(body), type_ignores=[])):
            if isinstance(node, ast.Call) and _call_target(node) is not None:
                calls.append(node)
        return calls

    for test_file, src in sorted(test_sources.items()):
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        tree = _unroll_constant_loops(tree)  # expose loop-variable obligations
        for node in ast.walk(tree):
            # with pytest.raises(T) / with self.assertRaises(T) [as ...]:
            if isinstance(node, ast.With):
                for item in node.items:
                    cm = item.context_expr
                    if (isinstance(cm, ast.Call) and isinstance(cm.func, ast.Attribute)
                            and cm.func.attr in _RAISE_METHODS and cm.args):
                        exc = cm.args[0]
                        msg = cm.args[1].value if (len(cm.args) > 1
                                                   and isinstance(cm.args[1], ast.Constant)) else None
                        if msg is None:
                            for kw in cm.keywords:  # pytest.raises(T, match="...")
                                if kw.arg == "match" and isinstance(kw.value, ast.Constant):
                                    msg = kw.value.value
                        for call in find_calls(node.body):
                            record(call, exc, msg, test_file)
            # self.assertRaises(T, callable) / assertRaisesRegex(T, msg, callable)
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in _RAISE_METHODS and node.func.attr != "raises"):
                if len(node.args) >= 2:
                    exc = node.args[0]
                    idx = 1
                    msg: Any = None
                    if node.func.attr == "assertRaisesRegex" and len(node.args) >= 3:
                        msg = node.args[1].value if isinstance(node.args[1], ast.Constant) else None
                        idx = 2
                    for arg in node.args[idx:]:
                        for sub in ast.walk(arg):
                            if isinstance(sub, ast.Call):
                                record(sub, exc, msg, test_file)
    # dedupe identical obligations
    seen: set[tuple] = set()
    uniq: list[dict[str, Any]] = []
    for ob in out:
        key = (ob["test_file"], ob["func"], ob["exc"], ob["msg"],
               tuple(sorted((k[0], k[1], repr(v)) for k, v in ob["args"])))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(ob)
    return uniq


def _find_functions(tree: ast.AST) -> dict[str, ast.FunctionDef]:
    found: dict[str, ast.FunctionDef] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            found.setdefault(node.name, node)
    return found


def _param_names(fn: ast.FunctionDef) -> list[str]:
    return [a.arg for a in list(fn.args.posonlyargs) + list(fn.args.args)]


def _candidates(param: str, values: Sequence[float]) -> list[dict[str, str]]:
    """Ordered generic predicate candidates over one parameter's raise-triggering values."""
    out: list[dict[str, str]] = []
    if all(isinstance(v, (int, float)) for v in values):
        if all(v < 0 for v in values):
            out.append({"kind": "neg", "predicate": f"{param} < 0"})
            out.append({"kind": "neg_nonNone",
                        "predicate": f"{param} is not None and {param} < 0"})
        uniq: list[float] = []
        for v in values:
            if v not in uniq:
                uniq.append(v)
        if len(uniq) == 1:
            out.append({"kind": "eq", "predicate": f"{param} == {uniq[0]!r}"})
    return out


def propose_edits(
    root: pathlib.Path,
    candidate_files: Sequence[str],
    obligations: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    by_func: dict[str, list[dict[str, Any]]] = {}
    for ob in obligations:
        by_func.setdefault(str(ob["func"]), []).append(dict(ob))
    edits: list[dict[str, Any]] = []
    for rel in candidate_files:
        fp = root / rel
        if not fp.is_file():
            continue
        try:
            src = fp.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(src)
        except (OSError, SyntaxError):
            continue
        funcs = _find_functions(tree)
        lines = src.splitlines(keepends=True)
        for func_name, obs in sorted(by_func.items()):
            fn = funcs.get(func_name)
            if fn is None or not fn.body:
                continue
            names = _param_names(fn)
            # group by parameter: values that must raise, and the demanded exception/message
            per_param: dict[str, dict[str, Any]] = {}
            for ob in obs:
                for (kind, spec), value in ob["args"]:
                    if kind == "pos":
                        param = names[spec] if 0 <= spec < len(names) else None
                    else:
                        param = spec if spec in names else None
                    if param is None:
                        continue
                    slot = per_param.setdefault(
                        param, {"values": [], "exc": ob["exc"], "msg": ob["msg"], "conflict": False})
                    if slot["conflict"]:
                        continue
                    if slot["exc"] != ob["exc"]:
                        slot["conflict"] = True  # contradictory demands: fail closed
                        slot["values"] = []
                        continue
                    if value not in slot["values"]:
                        slot["values"].append(value)
            for param, slot in sorted(per_param.items()):
                if slot["conflict"] or not slot["values"]:
                    continue
                msg_src = f", {slot['msg']!r}" if slot["msg"] else ""
                for cand in _candidates(param, slot["values"]):
                    if len(edits) >= _MAX_PROPOSALS:
                        return edits
                    stmt = fn.body[0]
                    after_doc = (isinstance(stmt, ast.Expr)
                                 and isinstance(stmt.value, ast.Constant)
                                 and isinstance(stmt.value.value, str))
                    anchor = fn.body[1] if after_doc else fn.body[0]
                    ins = anchor.lineno - 1
                    base = lines[ins]
                    indent = base[: len(base) - len(base.lstrip())]
                    guard = (f"{indent}if {cand['predicate']}:\n"
                             f"{indent}    raise {slot['exc']}({slot['msg']!r})\n"
                             if slot["msg"] else
                             f"{indent}if {cand['predicate']}:\n"
                             f"{indent}    raise {slot['exc']}()\n")
                    patched = "".join(lines[:ins]) + guard + "".join(lines[ins:])
                    try:
                        ast.parse(patched)
                    except SyntaxError:
                        continue
                    edits.append({
                        "file": rel, "func": func_name, "param": param,
                        "kind": cand["kind"], "predicate": cand["predicate"],
                        "exc": slot["exc"], "msg": slot["msg"],
                        "values": sorted(slot["values"]),
                        "test_file": obs[0]["test_file"],
                        "patched": patched,
                    })
    return edits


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
    obligations = parse_raise_obligations(test_sources)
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
            "status": "PASS__RAISE_GUARD_LANE",
            "tier": TIER,
            "edit": {k: edit[k] for k in ("file", "func", "param", "kind", "predicate", "exc", "msg", "test_file")},
            "patched_source": edit["patched"],
            "verified_by": "canonical.swe_kernel.stdlib_cow_test_runner_v1.run_targets_cow_fork (overlay)",
            "passed_count": passed,
            "model_calls": 0,
        }
    return None


EXPORTS = (
    "attempt", "propose_edits", "parse_raise_obligations", "SCHEMA",
    "AUTHORITY", "TIER",
)
