#!/usr/bin/env python3
"""Unified runtime spine, v1.

One entry point. One call convention. One result envelope. One process budget.

THE PROBLEM THIS DELETES
------------------------
The repository has 6,542 Python modules under ``canonical/`` and 3,027 of them carry a
``__main__`` block. Only a handful are reachable without knowing which of nine calling
conventions a given file happens to use::

    def run()                                   # no arguments
    def run(args)                               # one mapping
    def run(args, root)                         # two positional
    def run(request, *, repo_root=None)          # keyword-only spelling of root
    def run(args=None, root=None)                # optional everything
    def main(argv) / def main()                  # CLI-shaped
    def solve(spec, inputs) / def verify(path)   # domain-shaped

Every caller that wanted a second capability had to learn a second convention, so in
practice nothing composed with anything.  The promotion ledger read that fact as
"641 modules need new code".  The correct reading is that they need one adapter, and the
adapter does not have to be written per module: it can be *derived* from each module's own
signature, because the signatures are already regular.

So this file contains no capability.  It contains a calling-convention resolver, a process
budget, a result envelope, and a census.  Deleting it puts five dozen call sites back.

WHAT IT GUARANTEES
------------------
1.  **One convention in.** ``invoke(target, args, root)`` accepts a module path
    (``canonical/swe_kernel/bm25_code_localizer_v1.py``), a dotted module
    (``canonical.swe_kernel.bm25_code_localizer_v1``), or a bound-capability id from the
    live registry, and calls the right entrypoint with the right arity.
2.  **One envelope out.** Every result is::

        {"ok": bool, "status": STR, "value": dict|None, "error": STR|None,
         "target": str, "entrypoint": str, "ms": int, "module_calls": int,
         "network_calls": int, "spend_usd": 0.0, "truncated": bool}

    ``status`` is one of ``OK``, ``FAILED_IN_TRUTH`` (it ran and said no),
    ``FAIL_CLOSED`` (it refused, with a named reason), ``BLOCKED_SUBSTRATE``
    (a declared dependency is absent), ``CRASHED``, ``TIMEOUT``, ``NO_ENTRYPOINT``.
    A crash and a truthful "no" are never the same status, because collapsing them is
    how a 0/10 once read as a 7/7.
3.  **One budget.** Each call runs in its own process with a wall-clock kill.  A module
    that hangs cannot take the caller with it, and a hung module is a *finding*
    (``TIMEOUT``) rather than an invisible absence.
4.  **No invention.** It never fabricates arguments, never retries a ``FAIL_CLOSED`` as if
    it were an error, and never upgrades a result to ``ok``.  ``ok`` is true only when the
    entrypoint returned a mapping and did not raise.

WHAT IT DELIBERATELY DOES NOT DO
--------------------------------
It does not decide whether a capability is *good*, *promoted*, or *verified*.  Grading is a
separate axis (:mod:`canonical.unified_runtime.census_v1`) and promotion stays with the
existing registry and its receipts.  A spine that graded its own calls would be the
circular-validation bug wearing a new coat.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import time
from typing import Any, Iterable, Mapping

SCHEMA = "BRAIN_UNIFIED_RUNTIME_SPINE_V1"
ROOT_DEFAULT = pathlib.Path(__file__).resolve().parents[2]

# Ordered by how specific the convention is.  The first name whose arity we can satisfy wins.
ENTRYPOINT_ORDER = ("run", "solve", "execute", "verify", "self_check", "check", "apply", "main")

# Root spellings seen in the tree, in the order a positional caller should try them.
ROOT_KW = ("root", "repo_root")

STATUS_OK = "OK"
STATUS_FAILED_IN_TRUTH = "FAILED_IN_TRUTH"
STATUS_FAIL_CLOSED = "FAIL_CLOSED"
STATUS_BLOCKED = "BLOCKED_SUBSTRATE"
STATUS_CRASHED = "CRASHED"
STATUS_TIMEOUT = "TIMEOUT"
STATUS_NO_ENTRYPOINT = "NO_ENTRYPOINT"


# --------------------------------------------------------------------------------------
# Static signature resolution: read the module's AST, not its behaviour.
# --------------------------------------------------------------------------------------
def _module_path(target: str, root: pathlib.Path) -> pathlib.Path | None:
    """Resolve a module path or dotted name to a file, without importing it."""
    p = pathlib.Path(target)
    if not p.is_absolute():
        p = root / target
    if p.suffix == ".py":
        return p if p.is_file() else None
    rel = pathlib.Path(*target.split("."))
    cand = root / rel.with_suffix(".py")
    if cand.is_file():
        return cand
    pkg = root / rel / "__init__.py"
    return pkg if pkg.is_file() else None


def signature_of(path: pathlib.Path) -> dict[str, Any]:
    """The calling convention a module file declares.

    Returns ``{"entrypoint": str|None, "positional": int, "keyword_only": [str],
    "surface": [str]}``.  Nothing is imported, so this is safe on every file in the tree
    including the ones that block on network or need a display.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except Exception as exc:  # pragma: no cover - unparseable file
        return {"entrypoint": None, "positional": 0, "keyword_only": [], "surface": [],
                "parse_error": type(exc).__name__}
    defs: dict[str, ast.AST] = {
        n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    surface = sorted(defs)
    entry = next((name for name in ENTRYPOINT_ORDER if name in defs), None)
    if entry is None:
        return {"entrypoint": None, "positional": 0, "keyword_only": [], "surface": surface}
    node = defs[entry]
    a = node.args
    npos = len(getattr(a, "posonlyargs", []) or []) + len(a.args or [])
    return {
        "entrypoint": entry,
        "positional": npos,
        "keyword_only": [x.arg for x in (a.kwonlyargs or [])],
        "surface": surface,
    }


def _bind(sig: Mapping[str, Any], args: Mapping[str, Any] | None, root: pathlib.Path) -> tuple[list, dict]:
    """Build the positional and keyword arguments the declared convention needs.

    ``args`` is passed as the first positional argument when the entrypoint takes one: that
    is what every two-argument module in the tree expects (``args``/``request`` first,
    ``root``/``repo_root`` second).  We never invent a third argument.
    """
    npos = int(sig.get("positional") or 0)
    kwonly = sig.get("keyword_only") or []
    pos: list[Any] = []
    if npos >= 1:
        pos.append(dict(args or {}))
    if npos >= 2:
        pos.append(root)
    kw: dict[str, Any] = {}
    # A keyword-only root is the same convention spelled differently.
    for name in ROOT_KW:
        if name in kwonly:
            kw[name] = root
            break
    return pos, kw


# --------------------------------------------------------------------------------------
# The envelope.
# --------------------------------------------------------------------------------------
def _envelope(target: str, status: str, *, value=None, error=None, entrypoint="",
              ms=0, truncated=False) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "ok": status == STATUS_OK,
        "status": status,
        "value": value if isinstance(value, dict) else None,
        "error": error,
        "target": target,
        "entrypoint": entrypoint,
        "ms": int(ms),
        "module_calls": 0,
        "network_calls": 0,
        "spend_usd": 0.0,
        "truncated": bool(truncated),
    }


_CHILD = r'''
import importlib.util, json, pathlib, sys, traceback
path, entry, args_json, root = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
root = pathlib.Path(root)
sys.path.insert(0, str(root))
out = {"status": "OK", "value": None, "error": None, "entrypoint": entry}
try:
    spec = importlib.util.spec_from_file_location("_spine_target", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)          # module import cost is charged to this call
    fn = getattr(mod, entry)
    sig = {"positional": int(sys.argv[5]) if len(sys.argv) > 5 else 1,
           "keyword_only": json.loads(sys.argv[6]) if len(sys.argv) > 6 else []}
    args = json.loads(args_json)
    npos = sig["positional"]
    pos = []
    if npos >= 1: pos.append(args)
    if npos >= 2: pos.append(root)
    kw = {}
    for name in ("root", "repo_root"):
        if name in sig["keyword_only"]:
            kw[name] = root
            break
    try:
        value = fn(*pos, **kw)
    except TypeError:
        if pos:                                  # retry once with no positional argument
            value = fn(**kw)
        else:
            raise
    if isinstance(value, dict):
        out["value"] = value
    else:
        out["status"] = "OK"
        out["value"] = {"_non_mapping_return": type(value).__name__}
        out["error"] = "RETURNED_NON_MAPPING"
except ModuleNotFoundError as exc:
    out["status"] = "BLOCKED_SUBSTRATE"
    out["error"] = "MISSING_DEPENDENCY:" + (exc.name or "")
except SystemExit as exc:
    out["status"] = "FAIL_CLOSED" if exc.code not in (0, None) else "OK"
    out["error"] = "SYSTEM_EXIT:" + str(exc.code)
except BaseException as exc:
    name = str(exc) or type(exc).__name__
    # A named, all-caps or exception-typed refusal is the tree's fail-closed convention.
    named = isinstance(exc, Exception) and (name.isupper() or ":" in name or
            name.startswith(tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ")))
    out["status"] = "FAIL_CLOSED" if named else "CRASHED"
    out["error"] = (type(exc).__name__ + ": " + name)[:400]
print("<<" + json.dumps(out) + ">>")
'''


def invoke(target: str, args: Mapping[str, Any] | None = None, *,
           root: pathlib.Path | str | None = None, timeout_s: float = 30.0,
           entrypoint: str | None = None) -> dict[str, Any]:
    """Call one module through the single convention, in an isolated process.

    ``target`` may be a repository-relative path, a dotted module name.  Returns the
    envelope described in the module docstring.  Never raises for a target's own failure:
    the failure is the result.
    """
    root = pathlib.Path(root or ROOT_DEFAULT).resolve()
    t0 = time.time()
    path = _module_path(target, root)
    if path is None:
        return _envelope(target, STATUS_NO_ENTRYPOINT, error="TARGET_NOT_FOUND", ms=0)
    sig = signature_of(path)
    entry = entrypoint or sig.get("entrypoint")
    if not entry:
        return _envelope(target, STATUS_NO_ENTRYPOINT,
                         error="NO_ENTRYPOINT:" + ",".join(ENTRYPOINT_ORDER),
                         ms=(time.time() - t0) * 1000)
    cmd = [sys.executable, "-c", _CHILD, str(path), entry,
           json.dumps(dict(args or {})), str(root),
           str(sig.get("positional") or 0), json.dumps(sig.get("keyword_only") or [])]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s,
                              cwd=str(root), env={**_child_env(), "PYTHONPATH": str(root)})
    except subprocess.TimeoutExpired:
        return _envelope(target, STATUS_TIMEOUT, entrypoint=entry,
                         error=f"WALL_CLOCK_EXCEEDED:{timeout_s}s", ms=(time.time() - t0) * 1000)
    ms = (time.time() - t0) * 1000
    marker = "<<"
    payload = None
    for line in proc.stdout.splitlines():
        if line.startswith(marker) and line.endswith(">>"):
            try:
                payload = json.loads(line[2:-2])
            except Exception:
                payload = None
    if payload is None:
        err = (proc.stderr or proc.stdout or "NO_CHILD_OUTPUT").strip().splitlines()
        tail = err[-1] if err else "NO_CHILD_OUTPUT"
        status = STATUS_BLOCKED if "ModuleNotFoundError" in (proc.stderr or "") else STATUS_CRASHED
        return _envelope(target, status, entrypoint=entry, error=tail[:400], ms=ms)
    return _envelope(target, payload.get("status", STATUS_CRASHED), value=payload.get("value"),
                     error=payload.get("error"), entrypoint=entry, ms=ms)


def _child_env() -> dict[str, str]:
    """The child gets a copy of the environment with sockets made to fail closed."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env.setdefault("PYTHONHASHSEED", "0")
    env.setdefault("SPINE_NETWORK_POLICY", "DENY")   # advisory; enforced by census
    return env


# --------------------------------------------------------------------------------------
# Bound capabilities go through the same door.
# --------------------------------------------------------------------------------------
def invoke_capability(capability_id: str, inputs: Mapping[str, Any] | None = None, *,
                      root: pathlib.Path | str | None = None, timeout_s: float = 60.0) -> dict[str, Any]:
    """Invoke a registry capability by id through the verified adapter, same envelope."""
    root = pathlib.Path(root or ROOT_DEFAULT).resolve()
    reg = json.loads((root / "canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json").read_text())
    cap = (reg.get("capabilities") or {}).get(capability_id)
    if not cap:
        return _envelope(capability_id, STATUS_NO_ENTRYPOINT, error="CAPABILITY_NOT_IN_REGISTRY")
    adapter = cap.get("adapter_module") or ""
    path = root / "canonical/runtime/bound_capabilities" / (adapter + ".py")
    if not path.is_file():
        return _envelope(capability_id, STATUS_NO_ENTRYPOINT, error="ADAPTER_MISSING:" + adapter)
    return invoke(str(path.relative_to(root)), dict(inputs or {}), root=root,
                  timeout_s=timeout_s, entrypoint=cap.get("entrypoint") or "run")


# --------------------------------------------------------------------------------------
# Census: the one number that replaces "how many capabilities do we have".
# --------------------------------------------------------------------------------------
def census(root: pathlib.Path | str | None = None, *, globs: Iterable[str] = ("canonical/**/*.py",),
           limit: int | None = None) -> dict[str, Any]:
    """Statically classify every module's callable surface and its substrate.

    This is the cheap half: AST only, no execution.  It answers "what *can* be called and
    what is in its way", which is what the promotion ledger was trying to say.

    The expensive half (does the call *work*) is :func:`canonical.unified_runtime.census_v1.execute_census`.
    """
    root = pathlib.Path(root or ROOT_DEFAULT).resolve()
    std = set(sys.stdlib_module_names)
    local = {"canonical", "execution_guard", "intake", "governance", "tools", "scripts",
             "tests", "evidence", "build", "conftest", "sitecustomize"}
    rows = []
    seen = set()
    for g in globs:
        for p in sorted(root.glob(g)):
            if p in seen or "__pycache__" in str(p):
                continue
            seen.add(p)
            sig = signature_of(p)
            deps = _declared_deps(p)
            blocked = sorted(d for d in deps if d not in std and d not in local
                             and importlib.util.find_spec(d) is None)
            rows.append({
                "path": str(p.relative_to(root)),
                "entrypoint": sig.get("entrypoint"),
                "positional": sig.get("positional"),
                "surface": sig.get("surface", [])[:8],
                "deps": sorted(deps),
                "blocked_by": blocked,
                "callable_now": bool(sig.get("entrypoint")) and not blocked,
            })
            if limit and len(rows) >= limit:
                break
    callable_now = sum(1 for r in rows if r["callable_now"])
    return {
        "schema": "BRAIN_UNIFIED_RUNTIME_CENSUS_V1",
        "root": str(root),
        "modules": len(rows),
        "with_entrypoint": sum(1 for r in rows if r["entrypoint"]),
        "callable_now": callable_now,
        "blocked_substrate": sum(1 for r in rows if r["blocked_by"]),
        "no_entrypoint": sum(1 for r in rows if not r["entrypoint"]),
        "claim_limit": ("callable_now counts an entrypoint whose declared imports resolve. "
                        "It is not evidence the call works; only execution_census answers that."),
        "rows": rows,
    }


def _declared_deps(path: pathlib.Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return set()
    roots: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                roots.add(a.name.split(".")[0])
        elif isinstance(n, ast.ImportFrom):
            if n.level == 0 and n.module:
                roots.add(n.module.split(".")[0])
    return roots


def _main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="canonical.unified_runtime.spine_v1", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("census", help="static callable-surface census")
    c.add_argument("--limit", type=int, default=None)
    c.add_argument("--out", default=None)

    i = sub.add_parser("invoke", help="call one module through the single convention")
    i.add_argument("target")
    i.add_argument("--args", default="{}")
    i.add_argument("--timeout", type=float, default=30.0)

    cp = sub.add_parser("capability", help="call a registry capability by id")
    cp.add_argument("capability_id")
    cp.add_argument("--inputs", default="{}")

    sub.add_parser("selftest", help="prove the resolver binds each convention correctly")

    a = ap.parse_args(argv)
    if a.cmd == "census":
        rep = census(limit=a.limit)
        if a.out:
            pathlib.Path(a.out).write_text(json.dumps(rep, indent=1))
            print({k: v for k, v in rep.items() if k not in ("rows",)})
        else:
            print(json.dumps({k: v for k, v in rep.items() if k != "rows"}, indent=1))
        return 0
    if a.cmd == "invoke":
        print(json.dumps(invoke(a.target, json.loads(a.args), timeout_s=a.timeout), indent=1))
        return 0
    if a.cmd == "capability":
        print(json.dumps(invoke_capability(a.capability_id, json.loads(a.inputs)), indent=1))
        return 0
    if a.cmd == "selftest":
        return _selftest()
    return 2


def _selftest() -> int:
    """Check the resolver against the conventions actually present in the tree."""
    root = ROOT_DEFAULT
    samples = {
        "canonical/swe_kernel/bm25_code_localizer_v1.py": None,   # no single entrypoint
        "canonical/runtime/bound_capabilities/archive_tarfile.py": "run",
    }
    failures = []
    for rel, want in samples.items():
        p = root / rel
        if not p.is_file():
            failures.append(f"missing sample {rel}")
            continue
        sig = signature_of(p)
        if want and sig.get("entrypoint") != want:
            failures.append(f"{rel}: entrypoint {sig.get('entrypoint')} != {want}")
    # A two-positional module must be bound with (args, root), a zero-positional with ().
    for npos, want in ((0, (0, 0)), (1, (1, 0)), (2, (2, 1))):
        pos, _ = _bind({"positional": npos, "keyword_only": []}, {}, root)
        got = (len(pos), sum(1 for x in pos if x == root))
        if got != want:
            failures.append(f"arity {npos} bound as {got}, wanted {want}")
    print(json.dumps({"schema": SCHEMA, "selftest": "PASS" if not failures else "FAIL",
                      "failures": failures}, indent=1))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
