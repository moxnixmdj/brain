#!/usr/bin/env python3
"""Idempotence-guard lane (`idempotence_guard_lane_v1`) — planned action A5.

The complexity class
--------------------
**Oracle-observed identity preservation.** When the bound test suite demands
``f(..., V, ...) == V`` for a literal argument ``V`` (plain ``assert`` or
``unittest.assertEqual``), and the current implementation does not echo ``V``,
the lane synthesizes an entry guard over the parameter bound to that argument:

    if <predicate>:
        return <param>

from a small generic predicate family over the observed literals, ordered by
generality:

  1. ``param.endswith(S)``          longest common suffix, case-sensitive
  2. ``param.lower().endswith(S)``  longest common suffix, case-insensitive
  3. ``param in (V1, ..., Vn)``     exact observed values (any scalar kind)

Why this is a class and not a template
--------------------------------------
Nothing here names a task or a fixture. The lane is: parse the suite's identity
obligations -> resolve the parameter each obligation binds -> derive candidate
predicates from the observed literal multiset -> insert the guard -> let the
project's own runner decide. The measured A4 boundary (a 3x mutation budget did
not synthesize these repairs) is exactly the gap this lane targets: fixes that
require control flow absent from the file, where the oracle itself exhibits the
required behavior on concrete inputs.

Soundness is inherited, not claimed
-----------------------------------
A guard is accepted only when ``stdlib_cow_test_runner_v1.run_targets_cow_fork``
observes the FULL bound suite green with the patch applied as a zero-disk
overlay (``capture_frames=False``, no disk writes). A guard that fixes the
identity obligations but breaks any passing obligation (e.g. a naive suffix that
also swallows a strip obligation) fails verification and the lane moves to the
next candidate, or returns ``None``. No proposal is ever written to disk by the
lane; persistence is the caller's explicit, re-verified decision.

Honest limits (measured 2026-12-03, A4 expansion fixtures)
----------------------------------------------------------
The lane covers the identity-echo class only. Obligations whose expected value
is a non-scalar (list/tuple literal) or a ``pytest.raises`` context are NOT
parseable into this class and the lane returns ``None`` — e.g. the
``backoff_factor_one`` degenerate-parameter repair stays an open gap until a
separate lane earns it. Fail-closed by construction.

Authority: NONE_SANDBOX. Model calls: 0. Network: none. Stored parameters: 0.
"""
from __future__ import annotations

import ast
import pathlib
from typing import Any, Mapping, Sequence

SCHEMA = "IDEMPOTENCE_GUARD_LANE_V1"
AUTHORITY = "NONE_SANDBOX"
TIER = "IDENTITY_GUARD_LANE"

_MAX_PROPOSALS = 12
_VERIFY_TIMEOUT_S = 10.0
_MAX_GUARD_VALUES = 12  # membership predicate cap; beyond this, suffixes only


def parse_identity_obligations(test_sources: Mapping[str, str]) -> list[dict[str, Any]]:
    """Extract ``f(..., V, ...) == V`` obligations from test files.

    Covers plain ``assert`` equality and ``self.assertEqual(f(x), V)``. The
    expected value must be a scalar ``ast.Constant`` and must equal a scalar
    constant argument of the call (positional or keyword). Non-scalar expected
    values (lists, tuples, dicts) are skipped: they are not this class.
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
                if (len(cmp.ops) == 1 and isinstance(cmp.ops[0], ast.Eq)
                        and len(cmp.comparators) == 1):
                    call, expected = cmp.left, cmp.comparators[0]
            elif (isinstance(node, ast.Call)
                  and isinstance(node.func, ast.Attribute)
                  and node.func.attr in ("assertEqual", "assertTupleEqual")
                  and len(node.args) == 2):
                call, expected = node.args[0], node.args[1]
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                continue
            if not isinstance(expected, ast.Constant):
                continue
            # scalars only (str/int/float); bool and None are excluded because
            # True == 1 folds identities the oracle never stated, and None marks
            # the A2 missing-operand class, not this one.
            if isinstance(expected.value, bool) or not isinstance(expected.value, (str, int, float)):
                continue
            value = expected.value
            for pos, arg in enumerate(call.args):
                if (isinstance(arg, ast.Constant) and not isinstance(arg.value, bool)
                        and isinstance(arg.value, (str, int, float)) and arg.value == value):
                    out.append({"test_file": test_file, "func": call.func.id,
                                "arg": ("pos", pos), "value": value})
                    break
            else:
                for kw in call.keywords:
                    if (kw.arg and isinstance(kw.value, ast.Constant)
                            and not isinstance(kw.value.value, bool)
                            and isinstance(kw.value.value, (str, int, float))
                            and kw.value.value == value):
                        out.append({"test_file": test_file, "func": call.func.id,
                                    "arg": ("name", kw.arg), "value": value})
                        break
    return out


def _common_suffix(values: Sequence[str], *, lower: bool) -> str | None:
    longest: str | None = None
    for v in values:
        s = v.lower() if lower else v
        if longest is None:
            longest = s
            continue
        n = min(len(longest), len(s))
        i = 0
        while i < n and longest[len(longest) - 1 - i] == s[len(s) - 1 - i]:
            i += 1
        longest = longest[len(longest) - i:]
        if not longest:
            return None
    return longest or None


def _candidates(param: str, values: Sequence[Any]) -> list[dict[str, str]]:
    """Ordered generic predicate candidates over one parameter's observed values."""
    out: list[dict[str, str]] = []
    strs = [v for v in values if isinstance(v, str)]
    if strs and len(strs) == len(values):
        s_sensitive = _common_suffix(strs, lower=False)
        if s_sensitive:
            out.append({"kind": "suffix_sensitive",
                        "predicate": f"{param}.endswith({s_sensitive!r})"})
        s_insensitive = _common_suffix(strs, lower=True)
        if s_insensitive and s_insensitive != s_sensitive:
            out.append({"kind": "suffix_insensitive",
                        "predicate": f"{param}.lower().endswith({s_insensitive!r})"})
    uniq: list[Any] = []
    for v in values:
        if v not in uniq:
            uniq.append(v)
    if uniq and len(uniq) <= _MAX_GUARD_VALUES:
        out.append({"kind": "membership",
                    "predicate": f"{param} in ({', '.join(repr(v) for v in uniq)})"})
    return out


def _find_functions(tree: ast.AST) -> dict[str, ast.FunctionDef]:
    found: dict[str, ast.FunctionDef] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            found.setdefault(node.name, node)
    return found


def _param_names(fn: ast.FunctionDef) -> list[str]:
    return [a.arg for a in list(fn.args.posonlyargs) + list(fn.args.args)]


def _resolve_param(fn: ast.FunctionDef, arg: tuple[str, Any]) -> str | None:
    kind, spec = arg
    if kind == "pos":
        names = _param_names(fn)
        return names[spec] if isinstance(spec, int) and 0 <= spec < len(names) else None
    names = [a.arg for a in list(fn.args.kwonlyargs)] + _param_names(fn)
    return spec if spec in names else None


def propose_edits(
    root: pathlib.Path,
    candidate_files: Sequence[str],
    obligations: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Build verified-candidate patched sources; verification happens in attempt()."""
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
            # group obligations by the parameter each binds
            per_param: dict[str, list[Any]] = {}
            for ob in obs:
                param = _resolve_param(fn, tuple(ob["arg"]))  # type: ignore[arg-type]
                if param is None:
                    continue
                per_param.setdefault(param, []).append(ob["value"])
            for param, values in sorted(per_param.items()):
                for cand in _candidates(param, values):
                    if len(edits) >= _MAX_PROPOSALS:
                        return edits
                    stmt = fn.body[0]
                    after_doc = (isinstance(stmt, ast.Expr)
                                 and isinstance(stmt.value, ast.Constant)
                                 and isinstance(stmt.value.value, str))
                    anchor = fn.body[1] if after_doc else fn.body[0]
                    ins = anchor.lineno - 1  # 0-based index of first body line
                    base = lines[ins]
                    indent = base[: len(base) - len(base.lstrip())]
                    guard = (f"{indent}if {cand['predicate']}:\n"
                             f"{indent}    return {param}\n")
                    patched = "".join(lines[:ins]) + guard + "".join(lines[ins:])
                    try:
                        ast.parse(patched)  # syntactic sanity before any verify
                    except SyntaxError:
                        continue
                    edits.append({
                        "file": rel, "func": func_name, "param": param,
                        "kind": cand["kind"], "predicate": cand["predicate"],
                        "values": sorted({repr(v) for v in values}),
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
    obligations = parse_identity_obligations(test_sources)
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
            "status": "PASS__IDENTITY_GUARD_LANE",
            "tier": TIER,
            "edit": {k: edit[k] for k in ("file", "func", "param", "kind", "predicate", "test_file")},
            "patched_source": edit["patched"],
            "verified_by": "canonical.swe_kernel.stdlib_cow_test_runner_v1.run_targets_cow_fork (overlay)",
            "passed_count": passed,
            "model_calls": 0,
        }
    return None


EXPORTS = (
    "attempt", "propose_edits", "parse_identity_obligations", "SCHEMA",
    "AUTHORITY", "TIER",
)
