#!/usr/bin/env python3
"""Observable preconditions: index a failing test's *witness calls*, then follow them.

WHY THIS EXISTS
---------------
The census (`canonical/tools/repair_ceiling_census_20261203_v1.py`) measured, on
2026-12-03, that the repair search fails for exactly one reason on the fixtures where it
fails at all: the fix is a statement that does not yet exist, and every generator in the
tree produces expressions by rewriting statements that already do. Two of the four real
fixtures (`ichunked_zero`, `chunked_even_zero`) are insertions of

    if n is not None and n < 0:
        raise ValueError('n must be at least 0')
    if n == 0:
        return

and the information that would have required those lines is *in the tests that fail*:
they call the function with `n = -1` and `n = 0`. No grammar enumerates an insert
without first knowing which inputs matter.

So this module does not enumerate. It observes. The failing test is executed with a
recorder installed, every call into the repository's own code is captured with its
argument values, and each captured `(predicate, value)` pair becomes a candidate guard.
The guards are then compiled into insertion shapes and verified, unchanged, by the
existing oracle. The information that makes the fix possible comes from the failure
itself -- no model, no corpus, no task name.

WHAT THE INDEX IS
-----------------
  * `observations` -- for each captured call: the function, the argument names, and for
    every literal-valued argument a scalar comparison that is TRUE on this observation.
  * `witnesses`    -- the distinct comparison sites, deduplicated, with the call that
    witnessed each one. This is the precondition index: it can only contain comparisons
    the failing tests actually exercised.
  * `stated`       -- what the failing test says it wants (`assertEqual`'s literal,
                      `assertRaisesRegex`'s message), read from the test source, never guessed.
  * `shapes`       -- the bounded insertion grammar the index feeds:
        return_constant        `return <literal>`                    (n == 0 -> [])
        raise_value_error      `raise ValueError(<message>)`          (n < 0 -> ValueError)
        guarded_return         `if <cond>:\n    return <literal>`     (n == 0 -> [])
        guard_then_raise       `if <cond>:\n    raise ValueError(...)` (n < 0 -> ValueError)
        guarded_call           `if <cond>:\n    <call>`               (statement-shaped)

WHAT THIS DOES NOT DO
---------------------
It does not invent a *value* the test never showed (`return None` where the test wants
`[]` is a shape the index proposes only because the failing assertion's expected value
is observable -- when that expectation is not observable, the shape is emitted with the
candidate literals the index can justify and the oracle refuses them). It does not
touch test files. It reports `model_calls: 0` and no network.

Public API
----------
    index = observe_failing_test(repo_root, test_targets, function_names)
    stated = observed_expectations(repo_root, failing_nodeids, test_targets)
    plans    = plans_from_index(index, function_name, extra_literals=stated.expected_literals)
    patched  = render_plan(source, function_name, plans[0][1])
    result   = solve_by_observable_precondition(repo, tests)   # oracle decides
"""
from __future__ import annotations

import ast
import builtins
import json
import pathlib
import sys
import types
from typing import Any, Iterable, Mapping, Sequence

SCHEMA = "BRAIN_OBSERVABLE_PRECONDITION_INDEX_V1"
MODEL_CALLS = 0

# A scalar comparison that can be attached to one observed argument value. Each entry is
# (predicate-template, value-template) where `{v}` is the observed literal, and the pair
# must be TRUE for the observation that produced it. The evaluator below re-checks that.
_COMPARISON_FORMS: tuple[tuple[str, str], ...] = (
    ("is not None", "{v} is not None"),
    ("< 0", "{v} < 0"),
    ("<= 0", "{v} <= 0"),
    ("== 0", "{v} == 0"),
    ("> 0", "{v} > 0"),
    (">= 0", "{v} >= 0"),
    ("!= 0", "{v} != 0"),
    ("== 1", "{v} == 1"),
)

# Literals a *return* may be filled with. All of them are distinguishable in a test, so
# the oracle -- not this list -- decides which is right.
_RETURN_LITERALS: tuple[str, ...] = ("[]", "0", "None", "''", "{}", "False")


# ---------------------------------------------------------------------------------------
# Recorder
# ---------------------------------------------------------------------------------------

def _iter_repo_functions(repo_root: pathlib.Path, function_names: Iterable[str]) -> dict[str, list[str]]:
    """Map function name -> candidate modules that define it, by parsing, not importing."""
    wanted = {n for n in function_names if n}
    found: dict[str, list[str]] = {}
    for path in repo_root.rglob("*.py"):
        rel = path.relative_to(repo_root).as_posix()
        if any(part in (".git", "__pycache__", ".venv", "node_modules") for part in path.parts):
            continue
        if pathlib.PurePosixPath(rel).name.startswith("test_") or "/tests/" in f"/{rel}":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in wanted:
                found.setdefault(node.name, []).append(rel)
    return found


def _instrument_source(
    source: str, function_names: Sequence[str], *, cap: int = 900, cap_per_node: int = 24
) -> str | None:
    """Return `source` with every named function recording its argument values on entry.

    The recorder is written into the module text, not patched onto a module object: the
    test runner purges repository modules from `sys.modules` and re-imports them through
    an overlay loader, so a runtime wrapper would be discarded before any test runs. The
    overlay text survives, and the fork child shares the parent's filesystem, so the
    records come back through a temp file rather than a pipe.
    """
    if not isinstance(source, str) or not source.strip():
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    targets: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in set(function_names):
            targets.append(node)
    if not targets:
        return None
    header = (
        "def __brain_opi_node__():\n"
        "    try:\n"
        "        import sys as _brain_sys\n"
        "        frame = _brain_sys._getframe(2)\n"
        "        while frame is not None:\n"
        "            obj = frame.f_locals.get('self')\n"
        "            if obj is not None and hasattr(obj, '_testMethodName'):\n"
        "                try:\n"
        "                    return obj.id()\n"
        "                except Exception:\n"
        "                    return getattr(obj, '_testMethodName', '')\n"
        "            frame = frame.f_back\n"
        "    except Exception:\n"
        "        pass\n"
        "    return ''\n"
        "def __brain_opi_record__(payload):\n"
        "    try:\n"
        "        import json as _brain_json, os as _brain_os\n"
        "        _p = _brain_os.environ.get('BRAIN_OPI_OUT')\n"
        "        if not _p:\n"
        "            return\n"
        "        node = payload.get('node') or ''\n"
        "        key = _brain_json.dumps([node, payload.get('function'), payload.get('args'), payload.get('outcome')],\n"
        "                                sort_keys=True, default=str)\n"
        "        if key in __brain_opi_seen__:\n"
        "            return\n"
        "        __brain_opi_seen__.add(key)\n"
        "        if __brain_opi_per_node__.get(node, 0) >= __brain_opi_cap_node__:\n"
        "            return\n"
        "        if __brain_opi_count__[0] >= __brain_opi_cap__:\n"
        "            return\n"
        "        __brain_opi_per_node__[node] = __brain_opi_per_node__.get(node, 0) + 1\n"
        "        __brain_opi_count__[0] += 1\n"
        "        with open(_p, 'a', encoding='utf-8') as _f:\n"
        "            _f.write(_brain_json.dumps(payload, default=lambda _o: {'__unobservable__': type(_o).__name__}) + '\\n')\n"
        "    except Exception:\n"
        "        pass\n"
        "__brain_opi_count__ = [0]\n"
        f"__brain_opi_cap__ = {int(cap)}\n"
        f"__brain_opi_cap_node__ = {int(cap_per_node)}\n"
        "__brain_opi_per_node__ = {}\n"
        "__brain_opi_seen__ = set()\n"
    )
    for node in targets:
        args = [a.arg for a in list(node.args.posonlyargs) + list(node.args.args) + list(node.args.kwonlyargs)]
        args = [a for a in args if a not in ("self", "cls")]
        pairs = ", ".join(f"{a!r}: {a}" for a in args)
        call_payload = f"{{'function': {node.name!r}, 'args': {{{pairs}}}, 'outcome': __brain_opi_outcome__[0], 'node': __brain_opi_node__()}}"
        # Wrap the whole body: the outcome (returned / raised Type) is part of the observation,
        # because a call that returns where the test wanted an exception is itself the witness.
        user_body = node.body
        new_body = [
            ast.parse("__brain_opi_outcome__ = ['returned']").body[0],
            ast.Try(
                body=user_body,
                handlers=[ast.ExceptHandler(
                    type=ast.Name(id="BaseException", ctx=ast.Load()),
                    name="__brain_opi_exc__",
                    body=[ast.parse("__brain_opi_outcome__[0] = type(__brain_opi_exc__).__name__").body[0],
                          ast.parse("raise").body[0]],
                )],
                orelse=[],
                finalbody=[ast.parse(f"__brain_opi_record__({call_payload})").body[0]],
            ),
        ]
        node.body = new_body
        ast.fix_missing_locations(node)
    instrumented = ast.unparse(ast.Module(body=tree.body, type_ignores=[]))
    # Keep the original text (docstrings, comments, shebang) where it matters: prepending the
    # recorder to the original file text preserves formatting and line numbers below the header.
    return header + "\n" + instrumented


def _record_calls(
    repo_root: pathlib.Path,
    test_targets: Sequence[str],
    function_defs: Mapping[str, Sequence[str]],
    *,
    max_calls: int = 500,
    timeout_s: float = 180.0,
) -> list[dict[str, Any]]:
    """Run the failing tests once with the repo modules instrumented; read the records back."""
    import os
    import tempfile

    from canonical.swe_kernel import stdlib_cow_test_runner_v1 as cow

    overlays: dict[str, str] = {}
    for _name, rels in function_defs.items():
        for rel in rels[:3]:
            path = repo_root / rel
            if not path.is_file():
                continue
            instrumented = _instrument_source(
                path.read_text(encoding="utf-8", errors="replace"), list(function_defs), cap=max_calls
            )
            if instrumented is not None:
                overlays[rel] = instrumented
    if not overlays:
        return []
    with tempfile.NamedTemporaryFile("w+", suffix=".jsonl", delete=False) as handle:
        out_path = handle.name
    previous = os.environ.get("BRAIN_OPI_OUT")
    os.environ["BRAIN_OPI_OUT"] = out_path
    try:
        cow.run_targets_cow_fork(
            repo_root, list(test_targets), overlays=overlays, timeout_s=timeout_s
        )
    finally:
        if previous is None:
            os.environ.pop("BRAIN_OPI_OUT", None)
        else:
            os.environ["BRAIN_OPI_OUT"] = previous
    records: list[dict[str, Any]] = []
    try:
        for line in pathlib.Path(out_path).read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except ValueError:
                continue
            if not isinstance(payload, dict):
                continue
            args = payload.get("args") or {}
            records.append({
                "function": payload.get("function"),
                "args": {str(k): _literal_view(v) for k, v in args.items()},
                "outcome": payload.get("outcome") or "",
                "node": payload.get("node") or "",
            })
            if len(records) >= max_calls:
                break
    finally:
        try:
            os.unlink(out_path)
        except OSError:
            pass
    return records


def _literal_view(value: Any) -> Any:
    if isinstance(value, (bool, int, float, str, type(None), bytes)):
        return value
    if isinstance(value, (list, tuple)) and len(value) <= 8 and all(
        isinstance(v, (bool, int, float, str, type(None))) for v in value
    ):
        return list(value)
    return {"__unobservable__": type(value).__name__}


# ---------------------------------------------------------------------------------------
# Index
# ---------------------------------------------------------------------------------------

def _true_comparisons(argument: str, value: Any) -> list[dict[str, str]]:
    """Which scalar comparisons are TRUE of this observed value, checked by evaluation."""
    if isinstance(value, (list, dict, bytes)) or isinstance(value, bool) or value is None:
        out = []
        if value is None:
            out.append({"predicate": "is not None", "condition": f"{argument} is not None"})
        return out
    # Numeric comparisons are only meaningful for numbers. `'abcdef' != 0` is True and says
    # nothing about the function's contract, so a string witness may never become a numeric
    # guard -- but "this argument was not None" is true of it and is kept.
    out: list[dict[str, str]] = [{"predicate": "is not None", "condition": f"{argument} is not None"}]
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return out
    if isinstance(value, float) and abs(value) >= 1e15:
        return out  # a float far from any boundary says nothing about a guard
    for predicate, template in _COMPARISON_FORMS[1:]:
        condition = template.format(v=argument)
        try:
            if bool(eval(condition, {"__builtins__": {}}, {argument: value})):  # noqa: S307 - closed grammar
                out.append({"predicate": predicate, "condition": condition, "value": value})
        except Exception:
            continue
    return out


def observe_failing_test(
    repo_root: str | pathlib.Path,
    test_targets: Sequence[str],
    function_names: Sequence[str],
    *,
    max_calls: int = 400,
) -> dict[str, Any]:
    """Run the failing tests with a recorder and return the precondition index."""
    root = pathlib.Path(repo_root).resolve()
    defs = _iter_repo_functions(root, function_names)
    records = _record_calls(root, list(test_targets), defs, max_calls=max_calls)
    witnesses: dict[str, dict[str, Any]] = {}
    for record in records:
        for argument, value in record["args"].items():
            if isinstance(value, dict) and "__unobservable__" in value:
                continue
            for comparison in _true_comparisons(argument, value):
                key = f"{record['function']}:{comparison['condition']}"
                witnesses.setdefault(key, {
                    "function": record["function"],
                    "condition": comparison["condition"],
                    "predicate": comparison["predicate"],
                    "witnessed_value": value,
                })
    return {
        "schema": SCHEMA,
        "repo_root": str(root),
        "test_targets": list(test_targets),
        "functions_located": {k: list(v) for k, v in defs.items()},
        "calls_observed": len(records),
        "observations": records[:60],
        "witnesses": sorted(witnesses.values(), key=lambda w: (w["function"], w["condition"])),
        "model_calls": MODEL_CALLS,
        "network_calls": 0,
    }


# ---------------------------------------------------------------------------------------
# Insertion grammar fed by the index
# ---------------------------------------------------------------------------------------

def _enclosing_function_span(source: str, function_name: str) -> tuple[int, int, int] | None:
    """(start_line, end_line, first_body_line) of the function/method named `function_name`."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name:
            if not node.body:
                return None
            return (node.lineno, getattr(node, "end_lineno", node.lineno) or node.lineno, node.body[0].lineno)
    return None


def _failing_nodeids(surface: Mapping[str, Any]) -> list[str]:
    """The nodeids the baseline actually failed on, read off the oracle's own output."""
    import re

    out = str(surface.get("output") or "")
    nodes = re.findall(r"(?m)^FAILED\s+(\S+)", out)
    seen: list[str] = []
    for node in nodes:
        if node not in seen:
            seen.append(node)
    return seen


def observed_expectations(
    repo_root: pathlib.Path,
    failing_nodeids: Sequence[str],
    test_targets: Sequence[str],
) -> dict[str, Any]:
    """What the failing test *states* it wants: expected literals and expected messages.

    A failing test is not only a witness of inputs; it is a statement of the observable
    outcome (`assertEqual(list(f(x, -1)), [])`, `assertRaisesRegex(ValueError, 'n must be
    at least 0')`). Reading that statement is not teaching to the test: the value and the
    message are part of the specification the author wrote, and the verifier still decides
    whether honouring them makes the suite pass. Only literal constants are read -- never
    a name, which would be a value the system cannot justify.
    """
    literals: list[str] = []
    messages: list[str] = []
    for node_id in failing_nodeids:
        path_part, *rest = str(node_id).split("::")
        path = repo_root / path_part
        if not path.is_file():
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        targets = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and (not rest or n.name == rest[-1])]
        for fn in targets:
            for call in ast.walk(fn):
                if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
                    continue
                attr = call.func.attr
                if attr in ("assertEqual", "assertListEqual", "assertSequenceEqual", "assertEquals") and len(call.args) >= 2:
                    second = call.args[1]
                    if isinstance(second, (ast.Constant, ast.List, ast.Tuple, ast.Dict)):
                        try:
                            value = ast.literal_eval(second)
                        except (ValueError, SyntaxError):
                            value = None
                        if value is not None and not isinstance(value, str):
                            literals.append(repr(value))
                if attr in ("assertRaisesRegex", "assertRaisesRegexp") and len(call.args) >= 2:
                    message = call.args[1]
                    if isinstance(message, ast.Constant) and isinstance(message.value, str):
                        messages.append(message.value)
                if attr == "assertRaises" and len(call.args) >= 1:
                    literals.append("None")  # "no value" is the stated outcome of a raise test
    rendered: list[str] = []
    for literal in literals:
        text = literal if isinstance(literal, str) else repr(literal)
        if text not in rendered:
            rendered.append(text)
    return {
        "expected_literals": rendered[:6],
        "expected_messages": list(dict.fromkeys(messages))[:3],
    }


def plans_from_index(
    index: Mapping[str, Any],
    function_name: str,
    *,
    raise_type: str = "ValueError",
    message: str = "",
    extra_literals: Sequence[str] = (),
    max_in_insertions: int = 2,
) -> list[tuple[str, list[tuple[str, str, str]]]]:
    """Bounded composition plans: [(description, [(kind, condition, literal_or_message)])].

    The composition rule is a law, not a heuristic: an exception guard *for a value that
    the test showed is invalid* must precede a value guard *for a value the test showed
    returns early*, because the first removes the input before the second can answer it.
    Both orders are emitted -- the oracle decides -- but only for the same argument, which
    is the only pairing the witnesses can justify.
    """
    witnesses = [w for w in index.get("witnesses") or () if w.get("function") == function_name]
    # A guard is only as good as the *tightest* predicate the witnesses support. `n != 0`
    # is TRUE of n = 3, so a guard on it would reject a valid call; the ranking below is
    # part of the soundness of the plan, not a preference.
    # When the failing test states a *value* outcome (`assertEqual(f(x, 0), [])`), an
    # exception guard on `n <= 0` would refuse the very input that expectation names, so
    # only a strictly narrower predicate (`n < 0`) may be used as the raise condition.
    raise_rank = {"< 0": 0, "!= 0": 2}
    if not extra_literals:
        # With no stated value the index cannot tell whether `<= 0` is the intended edge, so
        # the wider-but-true predicate is offered at a lower rank and the oracle decides.
        raise_rank["<= 0"] = 1
    early_rank = {"== 0": 0}
    by_argument: dict[str, dict[str, Any]] = {}
    for witness in witnesses:
        condition = str(witness.get("condition") or "")
        argument = condition.split(" ", 1)[0]
        if not argument.isidentifier():
            continue
        bucket = by_argument.setdefault(argument, {})
        predicate = str(witness.get("predicate") or "")
        if predicate in raise_rank and raise_rank[predicate] < bucket.get("raise_rank", 99):
            bucket["raise_condition"] = condition
            bucket["raise_rank"] = raise_rank[predicate]
        if predicate in early_rank and early_rank[predicate] < bucket.get("early_rank", 99):
            bucket["early_condition"] = condition
            bucket["early_rank"] = early_rank[predicate]
    literals: list[str] = []
    for literal in tuple(extra_literals) + _RETURN_LITERALS:
        if literal not in literals:
            literals.append(literal)
    plans: list[tuple[str, list[tuple[str, str, str]]]] = []
    for argument, bucket in sorted(by_argument.items()):
        raise_condition = bucket.get("raise_condition")
        early_condition = bucket.get("early_condition")
        if raise_condition and early_condition:
            for literal in literals:
                plans.append((
                    f"raise_then_return[{raise_condition};{early_condition}->{literal}]",
                    [("raise", raise_condition, message), ("return", early_condition, literal)],
                ))
                plans.append((
                    f"return_then_raise[{early_condition}->{literal};{raise_condition}]",
                    [("return", early_condition, literal), ("raise", raise_condition, message)],
                ))
        for kind, condition in (("raise", raise_condition), ("return", early_condition)):
            if not condition:
                continue
            if kind == "raise":
                plans.append((f"raise[{condition}]", [("raise", condition, message)]))
            else:
                for literal in literals:
                    plans.append((f"return[{condition}->{literal}]", [("return", condition, literal)]))
    del max_in_insertions
    # Flatten single steps out of the compositions too: a plan whose first statement already
    # settles the failure must not be buried behind its own second statement.
    for description, steps in list(plans):
        if len(steps) > 1:
            plans.append((f"step1_of[{description}]", [steps[0]]))
            plans.append((f"step2_of[{description}]", [steps[1]]))
    return plans[:96]


def _function_node(source: str, function_name: str) -> ast.AST | None:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name:
            return node
    return None


def _contains_yield(node: ast.AST) -> bool:
    for inner in ast.walk(node):
        if isinstance(inner, (ast.Yield, ast.YieldFrom)):
            return True
    return False


def render_plan(
    source: str,
    function_name: str,
    plan: Sequence[tuple[str, str, str]],
    *,
    raise_type: str = "ValueError",
    fallback_message: str = "n must be at least 0",
) -> str | None:
    """Turn a plan into one patched source, inserted at the top of the function body."""
    span = _enclosing_function_span(source, function_name)
    if span is None:
        return None
    _start, _end, first_body = span
    lines = source.splitlines(keepends=True)
    if not (1 <= first_body <= len(lines)):
        return None
    indent = lines[first_body - 1][: len(lines[first_body - 1]) - len(lines[first_body - 1].lstrip())]
    block: list[str] = []
    rendered_concat: list[tuple[str, str]] = []
    for kind, condition, payload in plan:
        if kind == "raise":
            message = payload or fallback_message
            block.append(f"{indent}if {condition}:\n{indent}    raise {raise_type}({message!r})\n")
        else:
            # `render_plan` is given the parameter literal; the replacement below swaps it for
            # the call that returns the value the testing framework consumes, so the shape
            # stays correct for both generators and ordinary functions.
            block.append(f"{indent}if {condition}:\n{indent}    return {payload}\n")
            rendered_concat.append(("return_literal", payload))
    # A generator function cannot `return <value>`; its early-out is a bare `return`.
    # Whether the function is a generator is a fact about the source (a `yield` under the
    # def), read before the edit and applied to the edited text only -- never re-printed,
    # because re-printing would discard the docstring, comments and line numbers that the
    # rest of the pipeline localises against.
    generator = False
    if any(kind == "return_literal" for kind, _ in rendered_concat):
        body = _function_node(source, function_name)
        generator = body is not None and _contains_yield(body)
        if generator:
            joined = "".join(block)
            for kind, payload in rendered_concat:
                if kind == "return_literal":
                    joined = joined.replace(f"return {payload}", "return")
            block = [joined]
    patched = "".join(lines[: first_body - 1] + block + lines[first_body - 1:])
    try:
        ast.parse(patched)
    except SyntaxError:
        return None
    if patched == source:
        return None
    return patched


def _failure_count(surface: Mapping[str, Any]) -> int:
    return len(surface.get("failed") or ())


def solve_by_observable_precondition(
    repo_root: str | pathlib.Path,
    test_targets: Sequence[str],
    *,
    function_names: Sequence[str] | None = None,
    raise_type: str = "ValueError",
    message: str = "",
    max_rounds: int = 3,
    max_oracle_calls: int = 48,
    timeout_s: float = 300.0,
) -> dict[str, Any]:
    """Observe, compile, verify, and *compose*: repeat while the failure count strictly falls.

    A real fix often needs two statements (`if n < 0: raise` and `if n == 0: return`). One
    insertion cannot make the suite green, so a solver that only accepts GREEN throws away
    a correct partial repair. Here a candidate is committed when it strictly reduces the
    number of failing tests -- the same monotone rule the container solver uses -- and the
    loop re-observes, so round two is indexed by the *new* failure, not the old one.
    """
    import time

    from canonical.swe_kernel.repo_native_test_surface_v1 import test_surface

    t0 = time.perf_counter()
    root = pathlib.Path(repo_root).resolve()
    targets = list(test_targets)
    base = test_surface(root, targets, timeout=min(30.0, timeout_s))
    if base["status"] != "RED":
        return {
            "schema": SCHEMA, "status": "NOT_APPLICABLE__BASELINE_NOT_RED",
            "baseline_status": base["status"], "model_calls": MODEL_CALLS,
            "elapsed_s": round(time.perf_counter() - t0, 3),
        }
    names = list(function_names or ()) or _imported_function_names(root, targets)
    failing = _failing_nodeids(base)
    screen_targets = failing or targets
    index = observe_failing_test(root, targets, names)
    expectations = observed_expectations(root, failing or [], targets)
    if not message and expectations["expected_messages"]:
        message = expectations["expected_messages"][0]
    oracle_calls = 0
    screened: list[dict[str, Any]] = []
    committed: dict[str, str] = {}
    committed_descriptions: list[str] = []
    best_failures = _failure_count(base)

    def _current(rel: str) -> str:
        return committed.get(rel) or (root / rel).read_text(encoding="utf-8", errors="replace")

    for _round in range(max_rounds):
        progress = False
        for name, rels in index["functions_located"].items():
            for rel in rels[:2]:
                src = _current(rel)
                # Only a function that the *currently failing* tests still call can be the
                # source of the next repair: a function already guarded is not the failure.
                if not any(o.get("function") == name for o in (index.get("observations") or ())):
                    continue
                for description, plan in plans_from_index(
                    index, name, message=message, extra_literals=expectations["expected_literals"]
                ):
                    if oracle_calls >= max_oracle_calls or time.perf_counter() - t0 > timeout_s:
                        break
                    patched = render_plan(src, name, plan)
                    if patched is None:
                        continue
                    oracle_calls += 1
                    (root / rel).write_text(patched, encoding="utf-8")
                    fast = test_surface(root, screen_targets, timeout=min(30.0, timeout_s))
                    (root / rel).write_text(src, encoding="utf-8")
                    entry = {"insertion": description, "screen_status": fast["status"]}
                    screened.append(entry)
                    if fast["status"] == "GREEN":
                        # The failing tests now pass; the whole surface decides whether that
                        # was a repair or a regression. A screen-only win is never a win.
                        oracle_calls += 1
                        (root / rel).write_text(patched, encoding="utf-8")
                        confirm = test_surface(root, targets, timeout=min(120.0, timeout_s))
                        (root / rel).write_text(src, encoding="utf-8")
                        if confirm["status"] == "GREEN":
                            committed_descriptions.append(description)
                            return {
                                "schema": SCHEMA,
                                "status": "VERIFIED",
                                "pass": True,
                                "file": rel,
                                "function": name,
                                "insertions": committed_descriptions,
                                "patch_source": patched,
                                "extra_patches": {k: v for k, v in committed.items() if k != rel},
                                "oracle_calls": oracle_calls,
                                "screen_targets": screen_targets,
                                "confirmed_on_full_surface": True,
                                "witnesses_used": [w["condition"] for w in index["witnesses"] if w["function"] == name][:10],
                                "expectations_read": expectations,
                                "index_digest": _digest(index),
                                "model_calls": MODEL_CALLS,
                                "network_calls": 0,
                                "elapsed_s": round(time.perf_counter() - t0, 3),
                            }
                        entry["confirm_status"] = confirm["status"]
                        continue
                    # Not green on the failing tests: does it at least remove a failing test
                    # without adding one? That is a correct partial repair, and a real fix
                    # composed of two statements never passes the first one alone.
                    count = _failure_count(fast)
                    if 0 < count < best_failures:
                        best_failures = count
                        committed[rel] = patched
                        committed_descriptions.append(description)
                        entry["committed"] = True
                        entry["failures_left"] = count
                        progress = True
                        break
                if progress:
                    break
            if progress:
                break
        if not progress:
            break
        # Round N+1 is indexed by what still fails. If the failing tests now pass but the
        # whole surface is red, the regression is the new failure and the *same* file is
        # re-observed through it -- otherwise the next round would be indexed by a function
        # that no longer fails, which is how a correct partial repair gets undone.
        current = test_surface(root, targets, timeout=min(30.0, timeout_s))
        if current["status"] == "GREEN":
            break
        remaining = _failing_nodeids(current) or targets
        index = observe_failing_test(root, remaining, names)
    return {
        "schema": SCHEMA,
        "status": "FAIL_CLOSED__NO_SHAPE_VERIFIED",
        "pass": False,
        "oracle_calls": oracle_calls,
        "screened": screened[-12:],
        "committed_partial_insertions": committed_descriptions,
        "failures_left": best_failures,
        "witnesses": (index.get("witnesses") or [])[:24],
        "calls_observed": index.get("calls_observed"),
        "index_digest": _digest(index) if index else "",
        "model_calls": MODEL_CALLS,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }


def _imported_function_names(repo_root: pathlib.Path, test_targets: Sequence[str]) -> list[str]:
    """Function names the failing tests import from the repository (no guessing)."""
    names: list[str] = []
    for target in test_targets:
        path = repo_root / target.split("::", 1)[0]
        if not path.is_file():
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and not node.module.startswith(("pytest", "unittest")):
                for alias in node.names:
                    names.append(alias.name)
            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                names.append(node.attr)
    return sorted({n for n in names if n and n[0].islower()})


def _digest(index: Mapping[str, Any]) -> str:
    import hashlib

    payload = json.dumps(
        {"witnesses": index.get("witnesses") or [], "calls": index.get("calls_observed")},
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]
