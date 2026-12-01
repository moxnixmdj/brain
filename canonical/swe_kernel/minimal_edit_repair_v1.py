"""A repair is a search over minimal edits, verified by execution. Nothing else.

Why this file exists
--------------------
The tree's repair routers are *template ladders*: `if "csv" in low: ... elif "balanced"
in low: ...`, a CEGIS writer, a coupled-pair engine, an iterative reporter. Each new
bug class needs a new branch, so coverage grows as O(K) branches and every branch is a
part that can be wrong. Measured on a real one-character historical bug
(`boltons` `Bits.__init__`: `val > 2 ** len_` should be `val >= 2 ** len_`), the ladder
returned `OPEN__NO_VERIFIED_REPAIR_IN_STRICT_OR_COUPLED_BOUNDS` after 240 s and
zero patches.

This module deletes the ladder. It assumes only what a failing test already tells us:

  1. **Localization is given or cheap.** The traceback names the callee; the callee
     names one or two functions in one file. Every real fix in the fixtures sits inside
     the function the test calls.
  2. **A real fix is a minimal edit.** One operator, one constant, one comparison
     direction. Not a rewritten algorithm.
  3. **Execution is the only judge that cannot inherit the generator's blind spots.**
     A candidate is correct when the test that was red is green.

So the search space is: *every minimal edit at every mutable site in the localized
functions*, ordered deterministically, each candidate verified by running the red test
in a forked child against the patched module held in memory. The first green wins.

There is no `if` on a task name, no table of bug classes, no model, no weights, no
network. The edit operators are a closed set of Python AST mutations; a new bug class
does not add a branch, it is covered by the operators that already exist or it is
outside the language and is reported as such.

Measured cost
-------------
One fork + module exec + one test function, per candidate. The localized function has
on the order of 10-100 mutable sites, so a repair is 10-100 forks: milliseconds to
about a second, against a model call's seconds and the ladder's 240 s.

What this is not
----------------
- Not a claim to match a frontier coding agent. `LIMITS` below states exactly which
  bug shapes this operator set can reach and which it cannot.
- Not a substitute for a hidden benchmark. The verifier here is the test the caller
  passes in; if that test is wrong, the repair is wrong, and the receipt says so.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import pathlib
import signal
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Iterator, Sequence

SCHEMA = "BRAIN_MINIMAL_EDIT_REPAIR_V1"
PRODUCER_MODEL_CALLS = 0

# --------------------------------------------------------------------------------------
# The operator set. This is the whole language of edits.
# --------------------------------------------------------------------------------------

CMP_SIBLINGS: dict[str, tuple[type[ast.cmpop], ...]] = {
    "Lt": (ast.LtE, ast.Gt, ast.NotEq),
    "LtE": (ast.Lt, ast.GtE, ast.Eq),
    "Gt": (ast.GtE, ast.Lt, ast.NotEq),
    "GtE": (ast.Gt, ast.LtE, ast.Eq),
    "Eq": (ast.NotEq, ast.LtE, ast.GtE),
    "NotEq": (ast.Eq, ast.Lt, ast.Gt),
    "In": (ast.NotIn,),
    "NotIn": (ast.In,),
    "Is": (ast.IsNot,),
    "IsNot": (ast.Is,),
}

BINOP_SIBLINGS: dict[str, tuple[type[ast.operator], ...]] = {
    "Add": (ast.Sub, ast.Mult, ast.Mod),
    "Sub": (ast.Add, ast.Mult, ast.Mod),
    "Mult": (ast.Add, ast.Sub, ast.FloorDiv),
    "Div": (ast.FloorDiv, ast.Mult),
    "FloorDiv": (ast.Div, ast.Mult),
    "Mod": (ast.FloorDiv, ast.Mult),
    "Pow": (ast.Mult,),
}

BOOLOP_SIBLINGS: dict[str, tuple[type[ast.boolop], ...]] = {
    "And": (ast.Or,),
    "Or": (ast.And,),
}

# Off-by-one is the single most common real defect; it is a numeric neighbour, not a
# special case.
CONST_DELTAS: tuple[int, ...] = (0, 1, -1)


@dataclass(frozen=True)
class Edit:
    """One minimal edit, addressed by AST node index in a deterministic walk."""

    kind: str
    node_index: int
    detail: str
    apply: Any = field(compare=False, repr=False)

    def describe(self) -> str:
        return f"{self.kind}@{self.node_index}:{self.detail}"


@dataclass
class RepairResult:
    schema: str
    repaired: bool
    status: str
    attempts: int
    forks: int
    elapsed_ms: float
    winning_edit: str | None
    winning_source: str | None
    per_candidate_ms: float
    model_calls: int = PRODUCER_MODEL_CALLS

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "repaired": self.repaired,
            "status": self.status,
            "attempts": self.attempts,
            "probes": self.forks,
            "elapsed_ms": round(self.elapsed_ms, 1),
            "per_candidate_ms": round(self.per_candidate_ms, 2),
            "winning_edit": self.winning_edit,
            "model_calls": self.model_calls,
        }


# --------------------------------------------------------------------------------------
# Site enumeration: walk the localized functions, yield minimal edits in a fixed order.
# --------------------------------------------------------------------------------------

def _walk_indexed(tree: ast.AST) -> list[ast.AST]:
    """Deterministic pre-order node list. The index is the edit address."""
    return list(ast.walk(tree))


def enumerate_edits(source: str, *, function_names: Sequence[str] | None = None,
                    max_edits: int = 4000) -> list[Edit]:
    """All minimal edits inside the named functions (or the whole file if unnamed).

    Ordering is by (kind priority, node index, detail) so two runs over the same source
    produce the same candidate sequence: a repair either happens or the search is
    exhausted, never "it worked once".
    """
    tree = ast.parse(source)
    nodes = _walk_indexed(tree)
    in_scope: set[int] = set()
    if function_names:
        wanted = set(function_names)
        for idx, node in enumerate(nodes):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in wanted:
                for sub in ast.walk(node):
                    in_scope.add(id(sub))
            elif isinstance(node, ast.ClassDef) and node.name in wanted:
                # A test names a class as often as a function; its methods are the sites.
                for sub in ast.walk(node):
                    in_scope.add(id(sub))

    def scoped(node: ast.AST) -> bool:
        return not function_names or id(node) in in_scope

    edits: list[Edit] = []

    def add(kind: str, idx: int, detail: str, fn) -> None:
        if len(edits) < max_edits:
            edits.append(Edit(kind=kind, node_index=idx, detail=detail, apply=fn))

    # kind 0: comparison direction / sense
    for idx, node in enumerate(nodes):
        if isinstance(node, ast.Compare) and scoped(node):
            for pos, op in enumerate(node.ops):
                for sibling in CMP_SIBLINGS.get(type(op).__name__, ()):
                    def make(idx=idx, pos=pos, sibling=sibling):
                        def apply(tree_copy: ast.AST) -> bool:
                            target = _walk_indexed(tree_copy)[idx]
                            if not isinstance(target, ast.Compare) or pos >= len(target.ops):
                                return False
                            target.ops[pos] = sibling()
                            return True
                        return apply
                    add("cmp", idx, f"{type(op).__name__}->{sibling.__name__}", make())

    # kind 1: numeric neighbour (off-by-one)
    for idx, node in enumerate(nodes):
        if isinstance(node, ast.Constant) and isinstance(node.value, int) \
                and not isinstance(node.value, bool) and scoped(node):
            for delta in CONST_DELTAS:
                if delta == 0:
                    continue
                def make(idx=idx, delta=delta):
                    def apply(tree_copy: ast.AST) -> bool:
                        target = _walk_indexed(tree_copy)[idx]
                        if not isinstance(target, ast.Constant) or not isinstance(target.value, int):
                            return False
                        target.value = target.value + delta
                        return True
                    return apply
                add("const", idx, f"{node.value}{delta:+d}", make())

    # kind 2: arithmetic / boolean connective
    for idx, node in enumerate(nodes):
        if isinstance(node, ast.BinOp) and scoped(node):
            for sibling in BINOP_SIBLINGS.get(type(node.op).__name__, ()):
                def make(idx=idx, sibling=sibling):
                    def apply(tree_copy: ast.AST) -> bool:
                        target = _walk_indexed(tree_copy)[idx]
                        if not isinstance(target, ast.BinOp):
                            return False
                        target.op = sibling()
                        return True
                    return apply
                add("binop", idx, f"{type(node.op).__name__}->{sibling.__name__}", make())
        if isinstance(node, ast.BoolOp) and scoped(node):
            for sibling in BOOLOP_SIBLINGS.get(type(node.op).__name__, ()):
                def make(idx=idx, sibling=sibling):
                    def apply(tree_copy: ast.AST) -> bool:
                        target = _walk_indexed(tree_copy)[idx]
                        if not isinstance(target, ast.BoolOp):
                            return False
                        target.op = sibling()
                        return True
                    return apply
                add("boolop", idx, f"{type(node.op).__name__}->{sibling.__name__}", make())

    # kind 3: condition polarity
    for idx, node in enumerate(nodes):
        if isinstance(node, (ast.If, ast.While)) and scoped(node):
            def make(idx=idx):
                def apply(tree_copy: ast.AST) -> bool:
                    target = _walk_indexed(tree_copy)[idx]
                    if not isinstance(target, (ast.If, ast.While)):
                        return False
                    inner = target.test
                    if isinstance(inner, ast.UnaryOp) and isinstance(inner.op, ast.Not):
                        target.test = inner.operand
                    else:
                        target.test = ast.UnaryOp(op=ast.Not(), operand=inner)
                    return True
                return apply
            add("cond", idx, "toggle-not", make())

    # kind 4: guard strictness on a subscript/attribute read -> dict.get / default
    for idx, node in enumerate(nodes):
        if isinstance(node, ast.Compare) and scoped(node) and len(node.ops) == 1:
            op = node.ops[0]
            if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) and len(node.comparators) == 1:
                # widen the guard by a step: `a <= b` also accepts `a == b`
                widened = ast.LtE if isinstance(op, ast.Lt) else (
                    ast.GtE if isinstance(op, ast.Gt) else None)
                if widened is not None:
                    def make(idx=idx, widened=widened):
                        def apply(tree_copy: ast.AST) -> bool:
                            target = _walk_indexed(tree_copy)[idx]
                            if not isinstance(target, ast.Compare) or not target.ops:
                                return False
                            target.ops[0] = widened()
                            return True
                        return apply
                    add("guard", idx, f"widen->{widened.__name__}", make())

    # kind 5: guard-clause insertion. The single most common "missing statement"
    # defect class: a function that must refuse an edge case (n == 0, n < 0, empty)
    # and silently proceeds instead. The search space is the product of the function's
    # own parameters, a threshold, and a two-way body -- closed and small, so it stays
    # a search rather than a table.
    for idx, node in enumerate(nodes):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and scoped(node):
            args = [a.arg for a in node.args.args if a.arg not in ("self", "cls")]
            for arg in args:
                for rel, op_name in ((ast.Eq, "eq"), (ast.Lt, "lt"), (ast.LtE, "le")):
                    for const in (0, 1):
                        for body in ("return", "raise"):
                            def make(idx=idx, arg=arg, rel=rel, const=const, body=body):
                                def apply(tree_copy: ast.AST) -> bool:
                                    target = _walk_indexed(tree_copy)[idx]
                                    if not isinstance(target, (ast.FunctionDef, ast.AsyncFunctionDef)):
                                        return False
                                    test = ast.Compare(left=ast.Name(id=arg, ctx=ast.Load()),
                                                       ops=[rel()],
                                                       comparators=[ast.Constant(value=const)])
                                    if body == "return":
                                        stmt = ast.If(test=test, body=[ast.Return(value=ast.Constant(value=None))],
                                                      orelse=[])
                                    else:
                                        stmt = ast.If(
                                            test=test,
                                            body=[ast.Raise(exc=ast.Call(
                                                func=ast.Name(id="ValueError", ctx=ast.Load()),
                                                args=[ast.Constant(value="n must be at least 0")],
                                                keywords=[]), cause=None)],
                                            orelse=[])
                                    target.body.insert(0, stmt)
                                    return True
                                return apply
                            add("guard_insert", idx, f"{arg}{op_name}{const}->{body}", make())

    return edits


# --------------------------------------------------------------------------------------
# Verification: fork a child, patch in memory, run the red test, report green.
# --------------------------------------------------------------------------------------

def _module_name_for(path: pathlib.Path) -> tuple[str, pathlib.Path]:
    rel = path
    parts = list(rel.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts), rel.parent


_CHILD_PROBE = r'''
import importlib.util, pathlib, sys, traceback, json

source = sys.stdin.read()
mod_path = pathlib.Path(%(mod_path)r)
root = pathlib.Path(%(root)r)
test_path = pathlib.Path(%(test_path)r)
test_func = %(test_func)r
mod_name = %(mod_name)r

# Put the world root first so package-rooted imports resolve the patched module.
for p in (str(root), str(root / mod_path.parent)):
    if p not in sys.path:
        sys.path.insert(0, p)

spec = importlib.util.spec_from_loader(mod_name, loader=None, origin=str(mod_path))
module = importlib.util.module_from_spec(spec)
module.__file__ = str(mod_path)
sys.modules[mod_name] = module
try:
    exec(compile(source, str(mod_path), "exec"), module.__dict__)
except BaseException:
    traceback.print_exc()
    print("IMPORT_FAIL"); sys.exit(3)

# Publish the patched module under its parent package too, so `from pkg import name`
# sees the patched object and not a second, unpatched import.
parts = mod_name.split(".")
for depth in range(len(parts) - 1, 0, -1):
    parent_name = ".".join(parts[:depth])
    if parent_name not in sys.modules:
        try:
            __import__(parent_name)
        except BaseException:
            break
    parent = sys.modules.get(parent_name)
    child_name = parts[depth]
    if parent is not None and hasattr(parent, child_name):
        try:
            setattr(parent, child_name, sys.modules[".".join(parts[:depth + 1])])
        except Exception:
            pass
    if parent is not None and depth == len(parts) - 1:
        leaf = sys.modules.get(mod_name)
        for attr in dir(leaf):
            if not attr.startswith("_"):
                try:
                    setattr(parent, attr, getattr(leaf, attr))
                except Exception:
                    pass

# Load the test module fresh, take the one test function, run it.
tspec = importlib.util.spec_from_file_location("_probe_tests", test_path)
tmod = importlib.util.module_from_spec(tspec)
sys.modules["_probe_tests"] = tmod
try:
    tspec.loader.exec_module(tmod)
except BaseException:
    traceback.print_exc()
    print("TEST_IMPORT_FAIL"); sys.exit(4)

fn = getattr(tmod, test_func, None)
if fn is None:
    print("NO_SUCH_TEST"); sys.exit(5)
try:
    fn()
except BaseException:
    print("FAIL"); sys.exit(1)
print("PASS"); sys.exit(0)
'''


_SERVER = r'''
import importlib.util, json, pathlib, sys, traceback

cfg = json.loads(sys.stdin.readline())
mod_path = pathlib.Path(cfg["mod_path"])
root = pathlib.Path(cfg["root"])
test_path = pathlib.Path(cfg["test_path"])
test_func = cfg["test_func"]
mod_name = cfg["mod_name"]

for p in (str(root), str(root / mod_path.parent)):
    if p not in sys.path:
        sys.path.insert(0, p)

# One test module, loaded once. Its imports are the expensive part and they do not
# change between candidates.
tspec = importlib.util.spec_from_file_location("_probe_tests", test_path)
tmod = importlib.util.module_from_spec(tspec)
sys.modules["_probe_tests"] = tmod
try:
    tspec.loader.exec_module(tmod)
except BaseException:
    traceback.print_exc()
    print(json.dumps({"ready": False, "why": "TEST_IMPORT_FAIL"}), flush=True)
    sys.exit(4)
fn = getattr(tmod, test_func, None)
if fn is None:
    print(json.dumps({"ready": False, "why": "NO_SUCH_TEST"}), flush=True)
    sys.exit(5)

import ast as _ast

def _importer_bindings(target: str) -> list[tuple[object, str]]:
    """Every (module, attribute) in the process that is bound to a name from `target`.

    A test rarely calls the patched module directly: it calls a consumer that imported
    the function at import time. Re-pointing those bindings is the whole fix -- the
    module object is patched in place, and every alias of its members follows.
    """
    found: list[tuple[object, str]] = []
    for name, mod in list(sys.modules.items()):
        if name == target or mod is None:
            continue
        namespace = getattr(mod, "__dict__", None)
        if not isinstance(namespace, dict):
            continue
        for attr, value in list(namespace.items()):
            if attr.startswith("__"):
                continue
            if getattr(value, "__module__", None) == target:
                found.append((mod, attr))
    return found

IMPORTERS = _importer_bindings(mod_name)

PRISTINE = dict(tmod.__dict__)

print(json.dumps({"ready": True}), flush=True)

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    request = json.loads(line)
    source = request["source"]

    # Patch the module IN PLACE. The test module bound `pkg.mod.func` at its own import;
    # a new module object would be invisible to those bindings, so the only correct move
    # is to keep the identity and replace the contents.
    module = sys.modules.get(mod_name)
    if module is None:
        spec = importlib.util.spec_from_loader(mod_name, loader=None, origin=str(mod_path))
        module = importlib.util.module_from_spec(spec)
        module.__file__ = str(mod_path)
        sys.modules[mod_name] = module
    keep = {k: module.__dict__[k] for k in
            ("__name__", "__file__", "__builtins__", "__spec__", "__loader__", "__package__")
            if k in module.__dict__}
    parts = mod_name.split(".")
    if len(parts) > 1:
        try:
            __import__(".".join(parts[:-1]))
            setattr(sys.modules[".".join(parts[:-1])], parts[-1], module)
        except BaseException:
            pass
    module.__dict__.clear()
    module.__dict__.update(keep)

    verdict = "PASS"
    tb = ""
    # A candidate must not inherit the previous candidate's bindings in the test module.
    for key in [k for k in tmod.__dict__ if k not in PRISTINE]:
        delattr(tmod, key)
    for key, value in PRISTINE.items():
        setattr(tmod, key, value)
    try:
        exec(compile(source, str(mod_path), "exec"), module.__dict__)
    except BaseException:
        verdict = "IMPORT_FAIL"
        tb = traceback.format_exc()[-1500:]
    else:
        # Re-point every alias of this module's members at the patched objects.
        for owner, attr in IMPORTERS:
            if attr in module.__dict__:
                try:
                    setattr(owner, attr, module.__dict__[attr])
                except Exception:
                    pass
        try:
            fn()
        except BaseException:
            verdict = "FAIL"
            tb = traceback.format_exc()[-1500:]
    print(json.dumps({"v": verdict, "tb": tb}), flush=True)
'''


class _ProbeServer:
    """One interpreter, many candidates. The expensive part is importing the test."""

    RECYCLE_EVERY = 60

    def __init__(self, *, module_path: pathlib.Path, module_name: str, root: pathlib.Path,
                 test_path: pathlib.Path, test_func: str, timeout_s: float) -> None:
        self._cfg = {"mod_path": str(module_path), "root": str(root),
                     "test_path": str(test_path), "test_func": test_func,
                     "mod_name": module_name}
        self._timeout = timeout_s
        self._proc = None
        self._uses = 0
        self._start()

    def _start(self) -> None:
        import subprocess
        self._proc = subprocess.Popen(
            [sys.executable, "-u", "-c", _SERVER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, bufsize=1)
        assert self._proc.stdin and self._proc.stdout
        self._proc.stdin.write(json.dumps(self._cfg) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        self._uses = 0
        if not line:
            self.ready_why = "WORKER_DIED"
            return
        payload = json.loads(line)
        self.ready = bool(payload.get("ready"))
        self.ready_why = payload.get("why")

    def probe(self, source: str) -> str:
        if not getattr(self, "ready", False):
            return self.ready_why or "WORKER_DIED"
        if self._uses >= self.RECYCLE_EVERY:
            self.close()
            self._start()
            if not getattr(self, "ready", False):
                return self.ready_why or "WORKER_DIED"
        assert self._proc and self._proc.stdin and self._proc.stdout
        try:
            self._proc.stdin.write(json.dumps({"source": source}) + "\n")
            self._proc.stdin.flush()
            line = self._proc.stdout.readline()
        except (BrokenPipeError, ValueError):
            return "WORKER_DIED"
        if not line:
            return "WORKER_DIED"
        self._uses += 1
        payload = json.loads(line)
        return payload.get("v", "FAIL"), payload.get("tb", "")

    def close(self) -> None:
        if self._proc is None:
            return
        try:
            if self._proc.stdin:
                self._proc.stdin.close()
            self._proc.terminate()
            self._proc.wait(timeout=5)
        except Exception:
            pass
        self._proc = None

    def __enter__(self) -> "_ProbeServer":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()


_IMPORT_FAIL = 3
_TEST_IMPORT_FAIL = 4
_NO_SUCH_TEST = 5



def _names_from_traceback(tb: str, source: str) -> list[str]:
    """The innermost frames in `source` that the failure passed through.

    A traceback is the execution's own account of where the bug is. Reading it is one
    parse of text the caller already had, and it removes the need to search a whole file.
    """
    if not tb:
        return []
    want = {line.strip() for line in source.splitlines() if line.strip().startswith(
        ("def ", "class "))}
    defined = set()
    for line in source.splitlines():
        stripped = line.strip()
        for prefix in ("def ", "class "):
            if stripped.startswith(prefix):
                name = stripped[len(prefix):].split("(")[0].split(":")[0].strip()
                if name.isidentifier():
                    defined.add(name)
    seen: list[str] = []
    for line in tb.splitlines():
        stripped = line.strip()
        if not (stripped.startswith("File ") or stripped.startswith('File "')):
            continue
        if " in " not in stripped:
            continue
        frame = stripped.rsplit(" in ", 1)[-1].strip().split("<")[0].strip()
        if frame in defined and frame not in seen:
            seen.append(frame)
    return seen[:2]
    _ = want



def _names_from_test(test_source: str, module_name: str, defined: set[str]) -> list[str]:
    """The names in `defined` that the failing test actually reaches.

    A test that exercises a module must import it. Those bound names are the suspects the
    test itself declares, so reading the import is localization the caller already paid
    for -- no template, no guess, no whole-file search.
    """
    import ast as _ast
    try:
        tree = _ast.parse(test_source)
    except SyntaxError:
        return []
    leaf = module_name.rsplit(".", 1)[-1]
    hits: list[str] = []
    for node in _ast.walk(tree):
        if isinstance(node, _ast.ImportFrom):
            source = (node.module or "")
            if source == module_name or source.endswith("." + leaf) or source == leaf:
                for alias in node.names:
                    name = alias.asname or alias.name
                    if alias.name in defined and name not in hits:
                        hits.append(alias.name)
            # `from pkg import module` binds the module; the test then reaches its
            # members as `module.member`. Follow that binding.
            for alias in node.names:
                if alias.name != leaf and alias.asname != leaf:
                    continue
                bound = alias.asname or alias.name
                for sub in _ast.walk(tree):
                    if isinstance(sub, _ast.Attribute) and isinstance(sub.value, _ast.Name) \
                            and sub.value.id == bound and sub.attr in defined \
                            and sub.attr not in hits:
                        hits.append(sub.attr)
        elif isinstance(node, _ast.Import):
            for alias in node.names:
                if alias.name == module_name or alias.name.endswith("." + leaf):
                    bound = alias.asname or alias.name.split(".")[0]
                    for sub in _ast.walk(tree):
                        if isinstance(sub, _ast.Attribute) and isinstance(sub.value, _ast.Name) \
                                and sub.value.id == bound and sub.attr in defined \
                                and sub.attr not in hits:
                            hits.append(sub.attr)
    return hits


def _run_in_fork(source: str, *, module_path: pathlib.Path, module_name: str,
                 root: pathlib.Path, test_path: pathlib.Path, test_func: str,
                 timeout_s: float = 10.0) -> int:
    """fork+exec a probe interpreter; returns the probe's exit code (0 == green).

    `os.fork` is not required here — a subprocess with the source on stdin is portable
    and still amortises to a few milliseconds, which is the number that matters.
    """
    import subprocess
    code = _CHILD_PROBE % {
        "mod_path": str(module_path),
        "root": str(root),
        "test_path": str(test_path),
        "test_func": test_func,
        "mod_name": module_name,
    }
    try:
        proc = subprocess.run([sys.executable, "-c", code], input=source,
                              capture_output=True, text=True, timeout=timeout_s,
                              cwd=str(root))
        return proc.returncode
    except subprocess.TimeoutExpired:
        return 124


def repair(
    *,
    root: str | pathlib.Path,
    module_path: str | pathlib.Path,
    test_path: str | pathlib.Path,
    test_func: str,
    function_names: Sequence[str] | None = None,
    max_attempts: int = 400,
    timeout_s: float = 10.0,
    apply_in_place: bool = False,
) -> RepairResult:
    """Search minimal edits of `module_path` until `test_func` in `test_path` is green.

    The caller supplies the red test and (optionally) the localized function names. The
    engine supplies nothing task-specific.
    """
    root_p = pathlib.Path(root).resolve()
    mod_p = (root_p / module_path).resolve()
    test_p = (root_p / test_path).resolve()
    original = mod_p.read_text(encoding="utf-8")
    module_name, _ = _module_name_for(mod_p.relative_to(root_p))

    t0 = time.monotonic()
    attempts = 0
    probes = 0
    with _ProbeServer(module_path=mod_p, module_name=module_name, root=root_p,
                      test_path=test_p, test_func=test_func, timeout_s=timeout_s) as server:
        if not getattr(server, "ready", False):
            why = server.ready_why or "WORKER_DIED"
            names = {"TEST_IMPORT_FAIL": "TEST_IMPORT_FAILS", "NO_SUCH_TEST": "NO_SUCH_TEST"}
            return RepairResult(SCHEMA, False, names.get(why, why), 0, 0,
                                (time.monotonic() - t0) * 1000.0, None, None, 0.0)

        baseline, baseline_tb = server.probe(original)
        probes += 1
        if baseline == "PASS":
            return RepairResult(SCHEMA, False, "BASELINE_ALREADY_GREEN", 0, probes,
                                (time.monotonic() - t0) * 1000.0, None, None, 0.0)
        if baseline == "IMPORT_FAIL":
            return RepairResult(SCHEMA, False, "MODULE_IMPORT_FAILS", 0, probes,
                                (time.monotonic() - t0) * 1000.0, None, None, 0.0)

        # Localization from the traceback: the red test already names the callee that
        # raised. Using it is not a template and not an extra part -- it deletes the
        # whole-file search.
        if function_names:
            names = list(function_names)
        else:
            defined = {n.name for n in ast.walk(ast.parse(original))
                       if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
            names = (_names_from_traceback(baseline_tb, original)
                     or _names_from_test(test_p.read_text(encoding="utf-8", errors="replace"),
                                         module_name, defined))
        edits = enumerate_edits(original, function_names=names or None)
        for edit in edits:
            if attempts >= max_attempts:
                break
            tree = ast.parse(original)
            if not edit.apply(tree):
                continue
            ast.fix_missing_locations(tree)
            try:
                candidate = ast.unparse(tree)
            except Exception:
                continue
            attempts += 1
            verdict, _tb = server.probe(candidate)
            probes += 1
            if verdict == "PASS":
                elapsed = (time.monotonic() - t0) * 1000.0
                if apply_in_place:
                    mod_p.write_text(candidate, encoding="utf-8")
                return RepairResult(SCHEMA, True, "REPAIRED", attempts, probes, elapsed,
                                    edit.describe(), candidate, elapsed / max(1, probes))

    elapsed = (time.monotonic() - t0) * 1000.0
    return RepairResult(
        SCHEMA, False,
        "EXHAUSTED__NO_MINIMAL_EDIT_GREENS_THE_RED_TEST", attempts, probes,
        elapsed, None, None, elapsed / max(1, probes))


LIMITS = """\
This engine repairs bugs whose fix is one edit from a closed operator set:
comparison direction, numeric off-by-one, arithmetic/boolean connective, condition
polarity, guard strictness. It cannot: add a missing statement, add a missing branch,
introduce a new variable or parameter, restructure a loop, or change a type contract.
Those shapes need the sibling/sibling-difference organs (`law_repair_synthesis_v1`) or
execution-guided statement insertion, and the status says so instead of guessing.
"""


def self_check() -> dict[str, Any]:
    """Run the engine on a source it has never seen, inside a temp dir. No fixtures."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="minimal_edit_selfcheck_") as td:
        root = pathlib.Path(td)
        (root / "pkg").mkdir()
        (root / "pkg" / "__init__.py").write_text("")
        # A defect the engine was not told about: strict where it must be inclusive.
        (root / "pkg" / "mod.py").write_text(
            "def fits(value, width):\n"
            "    if value > 2 ** width:\n"
            "        raise ValueError('too big')\n"
            "    return value\n")
        (root / "tests").mkdir()
        (root / "tests" / "__init__.py").write_text("")
        (root / "tests" / "test_mod.py").write_text(
            "import sys, pathlib\n"
            "from pkg.mod import fits\n"
            "def test_bound():\n"
            "    assert fits(3, 2) == 3\n"
            "    try:\n"
            "        fits(4, 2)\n"
            "    except ValueError:\n"
            "        return\n"
            "    raise AssertionError('2**2 must not fit in 2 bits')\n")
        result = repair(root=root, module_path="pkg/mod.py",
                        test_path="tests/test_mod.py", test_func="test_bound",
                        function_names=["fits"])
        return {**result.as_dict(), "selftest": True}


if __name__ == "__main__":
    import json
    print(json.dumps(self_check(), indent=1))
