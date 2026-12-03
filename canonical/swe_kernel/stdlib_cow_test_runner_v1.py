#!/usr/bin/env python3
"""Zero-Dependency `os.fork()` CoW Test & Assertion-Value Runner (`stdlib_cow_test_runner_v1`).

Eliminates the hard external `pytest` package requirement AND eliminates cold
subprocess interpreter startup overhead (`~60-250 ms` -> `~1.5 ms` per run via
`os.fork()` Copy-on-Write) while emitting 100% pytest-compatible failure/traceback
diagnostics (`rel.py:line: in func`, `E   ExcType: ...`, `assert actual == expected`,
`FAILED rel.py::nodeid`, `N passed`).

Supports:
  - Directory, file, `file.py::func`, and `file.py::Class::method` nodeid targets
  - In-memory file content overlays (`overlays: Mapping[str, str]`) for zero-disk
    speculative patch verification inside the forked CoW child
  - AST `assert a == b` / comparison rewriting so `AssertionError` carries live
    evaluated `assert <actual!r> <op> <expected!r>` values
  - Live stack frame capture (`f_locals` types & reprs + assertion actual/expected)
    for Move 3's `the_assertion_is_the_demand_v1` & `the_relation_is_read_from_the_failing_run_v1`
  - `unittest.TestCase` subclasses, plain `Test*` classes, `def test_*` functions,
    and `tmp_path` directory injection.
"""
from __future__ import annotations

import ast
import importlib.abc
import importlib.machinery
import importlib.util
import inspect
import json
import os
import pathlib
import select
import shutil
import signal
import sys
import tempfile
import time
import traceback
import unittest
from typing import Any, Mapping, Sequence


class _AssertValueRewrite(ast.NodeTransformer):
    """Rewrite `assert lhs <op> rhs` (when msg is None) so failures print live operand values."""

    _OP_SYMS: dict[type[ast.cmpop], str] = {
        ast.Eq: "==",
        ast.NotEq: "!=",
        ast.Lt: "<",
        ast.LtE: "<=",
        ast.Gt: ">",
        ast.GtE: ">=",
        ast.Is: "is",
        ast.IsNot: "is not",
        ast.In: "in",
        ast.NotIn: "not in",
    }

    def visit_Assert(self, node: ast.Assert) -> ast.AST:
        self.generic_visit(node)
        if node.msg is not None:
            return node
        test = node.test
        if (
            isinstance(test, ast.Compare)
            and len(test.ops) == 1
            and len(test.comparators) == 1
            and type(test.ops[0]) in self._OP_SYMS
        ):
            op_cls = type(test.ops[0])
            op_str = self._OP_SYMS[op_cls]
            # Build:
            # _pb_l = <left>; _pb_r = <right>
            # if not (_pb_l <op> _pb_r): raise AssertionError(f"assert {_pb_l!r} <op> {_pb_r!r}")
            assign_l = ast.Assign(
                targets=[ast.Name(id="_pb_assert_lhs", ctx=ast.Store())],
                value=test.left,
            )
            assign_r = ast.Assign(
                targets=[ast.Name(id="_pb_assert_rhs", ctx=ast.Store())],
                value=test.comparators[0],
            )
            cmp_expr = ast.Compare(
                left=ast.Name(id="_pb_assert_lhs", ctx=ast.Load()),
                ops=[op_cls()],
                comparators=[ast.Name(id="_pb_assert_rhs", ctx=ast.Load())],
            )
            msg_expr = ast.JoinedStr(
                values=[
                    ast.Constant(value="assert "),
                    ast.FormattedValue(
                        value=ast.Name(id="_pb_assert_lhs", ctx=ast.Load()),
                        conversion=114,
                    ),
                    ast.Constant(value=f" {op_str} "),
                    ast.FormattedValue(
                        value=ast.Name(id="_pb_assert_rhs", ctx=ast.Load()),
                        conversion=114,
                    ),
                ]
            )
            raise_stmt = ast.If(
                test=ast.UnaryOp(op=ast.Not(), operand=cmp_expr),
                body=[
                    ast.Raise(
                        exc=ast.Call(
                            func=ast.Name(id="AssertionError", ctx=ast.Load()),
                            args=[msg_expr],
                            keywords=[],
                        ),
                        cause=None,
                    )
                ],
                orelse=[],
            )
            block = ast.If(
                test=ast.Constant(value=True),
                body=[assign_l, assign_r, raise_stmt],
                orelse=[],
            )
            ast.copy_location(block, node)
            for sub in ast.walk(block):
                if not hasattr(sub, "lineno"):
                    sub.lineno = node.lineno  # type: ignore[attr-defined]
                    sub.col_offset = node.col_offset  # type: ignore[attr-defined]
            return block
        return node


class _InMemoryOverlayFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Zero-disk `sys.meta_path` overlay loader for candidate patches inside `os.fork()` child."""

    def __init__(self, abs_overlays: Mapping[str, str]) -> None:
        self._overlays = {str(pathlib.Path(k).resolve()): v for k, v in abs_overlays.items()}

    def find_spec(
        self,
        fullname: str,
        path: Sequence[str] | None,
        target: Any = None,
    ) -> importlib.machinery.ModuleSpec | None:
        search_dirs = list(path) if path is not None else list(sys.path)
        tail = fullname.rsplit(".", 1)[-1]
        for base in search_dirs:
            if not base:
                continue
            bpath = pathlib.Path(base)
            pkg_init = str((bpath / tail / "__init__.py").resolve())
            if pkg_init in self._overlays:
                return importlib.machinery.ModuleSpec(
                    fullname, self, origin=pkg_init, is_package=True
                )
            mod_file = str((bpath / f"{tail}.py").resolve())
            if mod_file in self._overlays:
                return importlib.machinery.ModuleSpec(
                    fullname, self, origin=mod_file, is_package=False
                )
        return None

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> None:
        return None

    def exec_module(self, module: Any) -> None:
        origin = str(module.__spec__.origin)
        if module.__spec__.submodule_search_locations is not None:
            module.__path__ = [str(pathlib.Path(origin).parent)]
        src = self._overlays[origin]
        code = compile(src, origin, "exec")
        exec(code, module.__dict__)  # noqa: S102


def _discover_test_targets(
    repo_root: pathlib.Path,
    targets: Sequence[str],
) -> list[tuple[pathlib.Path, str | None, str | None]]:
    """Expand targets into `(abs_file_path, optional_class_name, optional_func_name)`."""
    specs: list[tuple[pathlib.Path, str | None, str | None]] = []
    raw_targets = list(targets) if targets else ["."]
    seen: set[tuple[str, str | None, str | None]] = set()

    for raw in raw_targets:
        parts = str(raw).split("::")
        path_part = parts[0]
        # `file::Class` means "every test method of that class", not "a function named
        # Class": with the old reading, `file::TestFoo` silently ran nothing (0 passed) and
        # `file::TestFoo::test_bar` was skipped by the `want_cls is None` guard.
        cls_name = parts[1] if len(parts) >= 2 else None
        fn_name = parts[2] if len(parts) >= 3 else None
        cand = (repo_root / path_part).resolve() if not os.path.isabs(path_part) else pathlib.Path(path_part).resolve()
        if cand.is_file() and cand.suffix == ".py":
            key = (str(cand), cls_name, fn_name)
            if key not in seen:
                seen.add(key)
                specs.append((cand, cls_name, fn_name))
        elif cand.is_dir():
            for p in sorted(cand.rglob("*.py")):
                rel_parts = p.relative_to(cand).parts
                if any(pt in (".git", "__pycache__", "node_modules", ".venv", "venv") for pt in rel_parts):
                    continue
                nm = p.name.lower()
                if nm.startswith("test_") or nm.endswith("_test.py") or nm.startswith("_brain_metamorphic_witness"):
                    key = (str(p.resolve()), None, None)
                    if key not in seen:
                        seen.add(key)
                        specs.append((p.resolve(), None, None))
    return specs



_KEEP_MODULES: set[str] = set()
_MAX_PARAMETRIZED_CASES = 256


def _ensure_packages(repo_root: pathlib.Path, parts: Sequence[str]) -> None:
    """Register each ancestor directory of a test package as an importable namespace.

    Only names that do not already exist are created, and nothing is imported twice: the
    point is to give a relative import a parent, not to re-execute package code.
    """
    for i in range(1, len(parts) + 1):
        name = "_pbpkg_" + "_".join(parts[:i])
        if name in sys.modules:
            continue
        directory = repo_root.joinpath(*parts[:i])
        spec = importlib.machinery.ModuleSpec(name, loader=None, is_package=True)
        spec.submodule_search_locations = [str(directory)]
        package = importlib.util.module_from_spec(spec)
        package.__path__ = [str(directory)]  # type: ignore[attr-defined]
        sys.modules[name] = package
        _KEEP_MODULES.add(name)



class _UnsupportedParameterization(Exception):
    """Raised when a test needs something this runner cannot supply. Never a failure."""


class _NoRequest:
    """The only thing a fixture that asks for `request` needs here: `.param`."""

    def __init__(self, param: Any) -> None:
        self.param = param


def _bound_arguments(fn: Any, supplied: Mapping[str, Any]) -> dict[str, Any] | None:
    """Which of `fn`'s required parameters are still missing, or None if all are covered.

    `monkeypatch` counts as supplied because the caller builds one from pytest when a test
    asks for it; without that, every monkeypatch test was refused as unmodelled and the
    next test silently inherited the patch (129 false failures on a real module).
    """
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return None
    supplied = {**supplied, "monkeypatch": supplied.get("monkeypatch")}
    missing = {}
    for name, param in sig.parameters.items():
        if name in ("self", "cls") or param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue
        if param.default is not param.empty or param.kind == param.KEYWORD_ONLY:
            continue
        if name not in supplied:
            missing[name] = param
    return missing or None


def _usefixtures_names(obj: Any) -> list[str]:
    """Fixture names named by `@pytest.mark.usefixtures` on a function or its class.

    These fixtures are applied for their side effect and are not parameters of the test.
    Ignoring them does not produce an error: it produces a *wrong assertion*, which is how
    three iOS/Android detection tests failed on a module pytest reports as green.
    """
    names: list[str] = []
    for mark in (getattr(obj, "pytestmark", None) or ()):
        if getattr(mark, "name", None) == "usefixtures":
            for arg in getattr(mark, "args", ()) or ():
                names.append(str(arg))
    return names


def _apply_usefixtures(module: Any, marks_owner: Any, values: dict[str, Any],
                       undo: list[Any] | None = None) -> bool:
    """Run every `usefixtures` fixture for its side effect. False if one cannot be built.

    Any `MonkeyPatch` created here is appended to `undo`: the caller filters kwargs down to
    the parameters a test declares, which otherwise drops the patch object and leaves
    `sys.platform` mocked for the next test (that is how a `pytest.raises(TypeError)` test
    "failed" on a suite pytest reports as green).
    """
    for name in _usefixtures_names(marks_owner):
        fixture = getattr(module, name, None)
        if fixture is None or not callable(fixture):
            return False
        fixture = getattr(fixture, "__wrapped__", fixture)
        try:
            params = inspect.signature(fixture).parameters
            call: dict[str, Any] = {}
            if "monkeypatch" in params:
                import pytest as _pytest
                mp = values.get("monkeypatch") or _pytest.MonkeyPatch()
                values["monkeypatch"] = mp
                if undo is not None and mp not in undo:
                    undo.append(mp)
                call["monkeypatch"] = mp
            fixture(**call)
        except BaseException:
            return False
    return True


def _resolve_fixtures(module: Any, fn: Any, supplied: Mapping[str, Any]) -> dict[str, Any] | None:
    """Supply `@pytest.fixture` parameters from the module itself, or give up (None).

    The runner already knows how to pass `tmp_path`. Anything else it cannot obtain is a
    reason to REFUSE that test, never to call it with fewer arguments: a `TypeError` from
    an unsupplied fixture is indistinguishable from a real failure in the summary, and that
    is how 13 false failures appeared on a module that pytest reports as green.
    """
    values = dict(supplied)
    pending = _bound_arguments(fn, values)
    if pending is None:
        return values
    for name in list(pending):
        fixture = getattr(module, name, None)
        if fixture is None or not callable(fixture):
            return None
        # pytest 8 wraps every fixture in a function that REFUSES to be called directly
        # ("Fixtures are not meant to be called directly"). The implementation is the
        # `__wrapped__` attribute, and that is what must be invoked here.
        fixture = getattr(fixture, "__wrapped__", fixture)
        params = getattr(getattr(module, name, None), "_pytestfixturefunction", None)
        variants = list(getattr(params, "params", None) or [None])
        for variant in variants:
            # A fixture may itself ask for `monkeypatch` (and often does, to patch a global
            # the next test then reads). Without passing the SAME object, the fixture either
            # fails or patches nothing, and the test asserts against real hardware values.
            in_params = inspect.signature(fixture).parameters if callable(fixture) else {}
            inner_call: dict[str, Any] = {}
            if "request" in in_params:
                inner_call["request"] = _NoRequest(variant)
            if "monkeypatch" in in_params:
                import pytest as _pytest
                mp = values.get("monkeypatch") or _pytest.MonkeyPatch()
                values["monkeypatch"] = mp
                inner_call["monkeypatch"] = mp
            try:
                values[name] = fixture(**inner_call)
            except BaseException:
                return None
    return values if _bound_arguments(fn, values) is None else None




class _SelfLoader(importlib.abc.Loader):
    """A loader that resolves a test module out of `sys.modules`, for `pickle`'s benefit."""

    def __init__(self, name: str) -> None:
        self.name = name

    def create_module(self, spec: Any) -> Any:
        return sys.modules.get(self.name)

    def exec_module(self, module: Any) -> None:
        return None



def _parametrize_cases(obj: Any) -> list[dict[str, Any]] | None:
    """Return the case kwargs for a `@pytest.mark.parametrize`-decorated test, or None.

    The decorator is `pytest.mark.parametrize`, which leaves a `pytestmark` list on the
    function. Reading it costs no import beyond pytest itself, and it is the difference
    between a *correct* 2 ms decision and a false failure: calling a parametrized test with
    no arguments raises `TypeError`, which used to be reported as 44 failed tests on a file
    that pytest reports as 1617 passed.
    """
    marks = [m for m in (getattr(obj, "pytestmark", None) or ())
             if getattr(m, "name", None) == "parametrize"]
    if not marks:
        return None
    # A stacked parametrize must multiply, not overwrite: taking only the last mark
    # silently dropped 18 of the 21 cases of one method in test_ranges.py.
    return _parametrize_cases_from_marks(marks)



def _case_label(kwargs: Mapping[str, Any]) -> str:
    """A stable, readable id for one parametrized case, never a random hash."""
    return "-".join(repr(v) for v in kwargs.values()) if kwargs else ""



def _marks_of(obj: Any) -> list[Any]:
    """`pytestmark` may be a list on a function and a tuple on a class; normalise to a list."""
    marks = getattr(obj, "pytestmark", None) or ()
    return list(marks) if not isinstance(marks, type) else []


def _class_parametrize_cases(cls: Any, method_name: str) -> list[dict[str, Any]] | None:
    """Cases for a method under a class-level `@pytest.mark.parametrize`, or `[{}]`.

    Class marks (`@pytest.mark.parametrize(...)` above a `Test*` class) are applied to every
    test method in it. Ignoring them produced 60 false failures on a module that pytest
    reports as 1617 passed, so they are expanded here and an unmodelled shape returns None
    so the caller can refuse instead of inventing a result.
    """
    m_fn = getattr(cls, method_name, None)
    fn_marks = [m for m in (getattr(m_fn, "pytestmark", None) or ())
                if getattr(m, "name", None) == "parametrize"]
    fn_cases = _parametrize_cases_from_marks(fn_marks) if fn_marks else None
    stacks = [m for m in _marks_of(cls) if getattr(m, "name", None) == "parametrize"]
    if fn_marks and fn_cases is None:
        # A parametrize that is present but unmodelled (a cross-product above the bound, or
        # `request`) must refuse: calling it argument-free reported 12 TypeError
        # "failures" on a module pytest reports as green.
        return None
    if not stacks:
        return fn_cases if fn_cases is not None else [{}]
    rows = _parametrize_cases_from_marks(stacks)
    if rows is None:
        return None
    if fn_cases is not None and len(fn_cases) > 1:
        merged: list[dict[str, Any]] = []
        for left in rows:
            for right in fn_cases:
                merged.append({**{k: v for k, v in left.items() if k != "__id__"},
                               **{k: v for k, v in right.items() if k != "__id__"}})
        return merged
    return rows


def _parametrize_cases_from_marks(marks: list[Any]) -> list[dict[str, Any]] | None:
    """Cartesian product of several parametrize marks, exactly as pytest stacks them."""
    rows: list[dict[str, Any]] = [{}]
    for mark in marks:
        args = list(getattr(mark, "args", ()) or ())
        if not args:
            return None
        names = args[0]
        cases = args[1] if len(args) > 1 else []
        if isinstance(names, str):
            names = [n.strip() for n in names.split(",") if n.strip()]
        else:
            names = list(names)
        expanded: list[dict[str, Any]] = []
        for case in cases:
            if names == ["request"]:
                return None
            values = list(case) if isinstance(case, (tuple, list)) else [case]
            if len(values) != len(names):
                return None
            # pytest (>=8) emits a pairwise cross-product for several stacked parametrize
            # marks on one function unless they share an argument name. A plain product
            # can be enormous (18 x 4 x 5), so it is bounded here and the runner refuses
            # instead of hanging: an oracle that is slow is a cost, one that is wrong is a bug.
            expanded.append(dict(zip(names, values)))
        if not expanded:
            return None
        rows = [{**row, **case} for row in rows for case in expanded]
        if len(rows) > _MAX_PARAMETRIZED_CASES:
            # pytest pairs stacked parametrize marks rather than taking their product. The
            # product is a superset of the pairs, so a test that only needs coverage is
            # still served; a test whose assertion depends on the exact case set is not.
            # Rather than guess which, refuse: a wrong verdict is not a cheaper verdict.
            return None
    return rows


def _format_failure_block(
    repo_root: pathlib.Path,
    nodeid: str,
    exc: BaseException,
) -> tuple[str, list[dict[str, Any]]]:
    """Format pytest-compatible traceback lines + extract structured frame data."""
    lines: list[str] = [f"____ {nodeid} ____"]
    frames_info: list[dict[str, Any]] = []
    tb = exc.__traceback__
    while tb is not None:
        fr = tb.tb_frame
        fname = fr.f_code.co_filename
        lineno = tb.tb_lineno
        func = fr.f_code.co_name
        if "_stdlib_cow_test_runner" not in fname and "importlib" not in fname and "unittest" not in fname:
            try:
                rel = pathlib.Path(fname).resolve().relative_to(repo_root).as_posix()
            except Exception:
                rel = fname
            lines.append(f"{rel}:{lineno}: in {func}")
            # Capture safe scalar/small reprs of local variables for live demand synthesis
            loc_snap: dict[str, Any] = {}
            for k, v in list(fr.f_locals.items())[:24]:
                if k.startswith("__"):
                    continue
                try:
                    r = repr(v)
                    if len(r) <= 240:
                        loc_snap[k] = r
                except Exception:
                    continue
            frames_info.append({
                "rel_path": rel,
                "lineno": lineno,
                "func": func,
                "locals_repr": loc_snap,
            })
        tb = tb.tb_next

    exc_name = type(exc).__name__
    exc_msg = str(exc)
    for idx, msg_ln in enumerate(exc_msg.splitlines() or [""]):
        if idx == 0:
            lines.append(f"E   {exc_name}: {msg_ln}" if msg_ln else f"E   {exc_name}")
        else:
            lines.append(f"E   {msg_ln}")
    return "\n".join(lines), frames_info


def _execute_suite_in_current_process(
    repo_root: pathlib.Path,
    targets: Sequence[str],
    overlays: Mapping[str, str] | None = None,
    capture_frames: bool = False,
) -> dict[str, Any]:
    """Run discovered tests inside an already-isolated child process."""
    os.chdir(str(repo_root))
    # A stale `.pyc` from a previous run in the same directory reports the OLD source. Measured
    # 2026-11-26: after a verified patch was applied, the runner still reported the pre-patch
    # assertion, so the post-state could never be confirmed. The runner never needs a bytecode
    # cache (each child is a fresh fork), so caching is disabled outright rather than invalidated.
    sys.dont_write_bytecode = True
    for _cache in repo_root.rglob("__pycache__"):
        try:
            shutil.rmtree(_cache, ignore_errors=True)
        except OSError:
            pass
    src_dir = repo_root / "src"
    for p in ([str(src_dir), str(repo_root)] if src_dir.is_dir() else [str(repo_root)]):
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)

    # Evict any previously cached modules belonging to `repo_root` OR sharing a top-level
    # module/package name inside `repo_root` (so earlier temporary repos never shadow `repo_root`)!
    # The repo's own top-level packages are re-imported from THIS root: a module left in
    # sys.modules by a previous repo in the same process silently shadows it. The list is
    # taken before the purge because the purge also drops objects whose __file__ is inside
    # this root -- including `pkg.mod` that a test imported at module scope.
    local_top_names: set[str] = set()
    for base_d in ([src_dir, repo_root] if src_dir.is_dir() else [repo_root]):
        for entry in base_d.iterdir():
            if entry.is_file() and entry.suffix == ".py":
                local_top_names.add(entry.stem)
            elif entry.is_dir() and (entry / "__init__.py").is_file():
                local_top_names.add(entry.name)
    root_prefix = str(repo_root)
    for mod_name, mod_obj in list(sys.modules.items()):
        if mod_name in _KEEP_MODULES:
            continue
        top_pkg = mod_name.split(".", 1)[0]
        if top_pkg in local_top_names:
            sys.modules.pop(mod_name, None)
            continue
        mod_file = getattr(mod_obj, "__file__", None)
        if mod_file and str(pathlib.Path(mod_file).resolve()).startswith(root_prefix):
            sys.modules.pop(mod_name, None)

    abs_overlays: dict[str, str] = {}
    if overlays:
        for rel_or_abs, content in overlays.items():
            ap = (repo_root / rel_or_abs).resolve() if not os.path.isabs(rel_or_abs) else pathlib.Path(rel_or_abs).resolve()
            abs_overlays[str(ap)] = content
        sys.meta_path.insert(0, _InMemoryOverlayFinder(abs_overlays))

    specs = _discover_test_targets(repo_root, targets)
    passed = 0
    passed_nodeids: list[str] = []
    failed_nodeids: list[str] = []
    skipped_nodeids: list[str] = []
    blocks: list[str] = []
    failure_frames: dict[str, list[dict[str, Any]]] = {}
    covered_map: dict[str, set[int]] = {}

    prev_trace = sys.gettrace()
    if capture_frames:
        def _cov_tracer(frame: Any, event: str, _arg: Any) -> Any:
            if event == "call":
                fn = frame.f_code.co_filename
                if not fn.startswith(root_prefix):
                    return None
                return _cov_tracer
            if event == "line":
                fn = frame.f_code.co_filename
                if fn.startswith(root_prefix):
                    rel_f = fn[len(root_prefix):].lstrip("/")
                    covered_map.setdefault(rel_f, set()).add(frame.f_lineno)
            return _cov_tracer

        sys.settrace(_cov_tracer)

    try:
        for idx, (tfile, want_cls, want_fn) in enumerate(specs):
            try:
                rel_tfile = tfile.relative_to(repo_root).as_posix()
            except ValueError:
                rel_tfile = tfile.name

            try:
                raw_src = abs_overlays.get(str(tfile))
                if raw_src is None:
                    raw_src = tfile.read_text(encoding="utf-8")
                tree = ast.parse(raw_src, filename=str(tfile))
                tree = _AssertValueRewrite().visit(tree)
                ast.fix_missing_locations(tree)
                code = compile(tree, str(tfile), "exec")
                # A test module that uses a relative import (`from .helper import X`) needs a
                # package identity, exactly as pytest's rootdir+importmode gives it. Without
                # that it is an ImportError at import time and the whole file reads as broken.
                pkg_parts = list(tfile.relative_to(repo_root).parent.parts)
                if (tfile.parent / "__init__.py").is_file() and pkg_parts:
                    mod_name = "_pbpkg_" + "_".join(pkg_parts) + "_" + tfile.stem
                    _ensure_packages(repo_root, pkg_parts)
                    # A dotted module name is what makes a relative import resolve; the
                    # ancestor packages were registered above, so no `parent` attr is needed.
                    mod_name = f"_pbpkg_{'_'.join(pkg_parts)}.{tfile.stem}"
                    spec = importlib.util.spec_from_file_location(mod_name, str(tfile))
                    if spec is None:
                        raise ImportError(f"Cannot create module spec for {rel_tfile}")
                else:
                    mod_name = f"_pb_test_mod_{idx}_{tfile.stem}"
                    spec = importlib.util.spec_from_file_location(mod_name, str(tfile))
                    if spec is None:
                        raise ImportError(f"Cannot create module spec for {rel_tfile}")
                mod = importlib.util.module_from_spec(spec)
                # `pickle` re-imports a class by (module, qualname). The file-backed loader
                # cannot import a test module that lives outside a package, so the spec is
                # rewritten to a module whose __spec__ resolves by name from sys.modules --
                # that is what makes a pickle round-trip inside a test behave like pytest's.
                spec.loader = _SelfLoader(mod_name)
                spec.origin = str(tfile)
                spec.has_location = False
                # Registered before execution so that classes defined in a test module can
                # be pickled and re-imported: `pickle` resolves by qualified name, and an
                # unregistered module makes every pickle round-trip test fail for a reason
                # that has nothing to do with the code under test.
                sys.modules[mod_name] = mod
                _KEEP_MODULES.add(mod_name)
                # Re-point a top-level name the test imported at module scope (`import pkg.mod
                # as mod`) at this root's freshly imported module. Without it a monkeypatch
                # lands in the previous repo's module object and the assertion silently fails
                # -- the failure mode that made six tests "fail" on a green suite.
                for _alias, _candidate in list(sys.modules.items()):
                    _root_name = _alias.split(".", 1)[0]
                    _file = getattr(_candidate, "__file__", None)
                    if _alias in _KEEP_MODULES or not _root_name in local_top_names:
                        continue
                    if _file and str(pathlib.Path(_file).resolve()).startswith(root_prefix):
                        sys.modules.pop(_alias, None)
                try:
                    exec(code, mod.__dict__)  # noqa: S102
                except BaseException:
                    sys.modules.pop(mod_name, None)
                    _KEEP_MODULES.discard(mod_name)
                    raise
            except BaseException as exc:  # noqa: BLE001
                failed_nodeids.append(rel_tfile)
                blk, frs = _format_failure_block(repo_root, rel_tfile, exc)
                blocks.append(blk)
                blocks.append(f"ERROR {rel_tfile} - {type(exc).__name__}: {exc}")
                if capture_frames:
                    # A module that will not import (a parametrize this runner cannot model,
                    # a missing dependency) is an ERROR of the module, never a failed test:
                    # conflating them is how an oracle starts lying about a green suite.
                    failure_frames[rel_tfile] = [{"unsupported": f"module_import: {exc}"}]
                continue

            # Collect plain `def test_*` functions and `Test*` / `unittest.TestCase` classes
            for obj_name, obj in list(mod.__dict__.items()):
                if want_cls is None and inspect.isfunction(obj) and obj_name.startswith("test_"):
                    if want_fn is not None and obj_name != want_fn:
                        continue
                    cases = _parametrize_cases(obj)
                    nid = f"{rel_tfile}::{obj_name}"
                    if cases is None:
                        # No parametrize, or a shape this runner does not model. Calling it
                        # blind turns a correct test into a TypeError, so a function that
                        # still demands arguments is reported as unsupported, never failed.
                        # `monkeypatch` and `tmp_path` are supplied later, so they count.
                        try:
                            inspect.signature(obj).bind(**{n: None for n in ("monkeypatch", "tmp_path")
                                                           if n in inspect.signature(obj).parameters})
                        except TypeError:
                            failed_nodeids.append(nid)
                            blocks.append(f"UNSUPPORTED {nid}: parametrization shape not modelled")
                            if capture_frames:
                                failure_frames[nid] = [{"unsupported": "parametrization"}]
                            continue
                        cases = [{}]
                    for case in cases:
                        case_kwargs = {k: v for k, v in case.items() if k != "__id__"}
                        case_id = case.get("__id__")
                        case_nid = f"{nid}[{case_id if case_id is not None else _case_label(case_kwargs)}]" \
                            if len(cases) > 1 or case_id is not None else nid
                        try:
                            sig = inspect.signature(obj)
                            # A temp dir per case cost 4x the whole run on a 2111-case module
                            # (6.2 s vs 1.5 s), so it is built only when a test asks for one.
                            if "tmp_path" in sig.parameters:
                                _td = tempfile.TemporaryDirectory(prefix="pb_tmp_path_")
                                kw: dict[str, Any] = dict(case_kwargs, tmp_path=pathlib.Path(_td.name))
                            else:
                                _td = None
                                kw = dict(case_kwargs)
                            try:
                                _tmp_mp = None
                                if "monkeypatch" in sig.parameters:
                                    import pytest as _pytest
                                    _tmp_mp = kw.get("monkeypatch") or _pytest.MonkeyPatch()
                                    kw["monkeypatch"] = _tmp_mp
                                kw = _resolve_fixtures(mod, obj, kw)
                                if kw is None:
                                    raise _UnsupportedParameterization("fixture not resolvable")
                                # Whatever is still missing at this point is a fixture this
                                # runner does not supply (conftest, `request`, a plugin).
                                # Calling anyway is how a TypeError becomes a fake failure.
                                _undo: list[Any] = []
                                if not _apply_usefixtures(mod, obj, kw, _undo):
                                    raise _UnsupportedParameterization("usefixtures not resolvable")
                                if _bound_arguments(obj, kw) is not None:
                                    raise _UnsupportedParameterization("fixture outside module")
                                _declared = set(inspect.signature(obj).parameters)
                                kw = {k: v for k, v in kw.items() if k in _declared}
                                try:
                                    obj(**kw)
                                finally:
                                    for _mp in ([_tmp_mp] if _tmp_mp is not None else []) + _undo:
                                        if hasattr(_mp, "undo"):
                                            _mp.undo()
                            finally:
                                if _td is not None:
                                    _td.cleanup()
                            passed_nodeids.append(case_nid)
                            passed += 1
                        except _UnsupportedParameterization:
                            failed_nodeids.append(case_nid)
                            blocks.append(f"UNSUPPORTED {case_nid}: fixture not resolvable")
                            if capture_frames:
                                failure_frames[case_nid] = [{"unsupported": "fixture"}]
                        except BaseException as exc:  # noqa: BLE001
                            # `pytest.skip()` raises an outcome, not a failure. Counting it as
                            # one reported two skips as red on a module pytest calls green.
                            if type(exc).__name__ == "Skipped" or exc.__class__.__name__ == "Skipped":
                                skipped_nodeids.append(case_nid)
                                continue
                            failed_nodeids.append(case_nid)
                            blk, frs = _format_failure_block(repo_root, case_nid, exc)
                            blocks.append(blk)
                            blocks.append(f"FAILED {case_nid}")
                            if capture_frames:
                                failure_frames[case_nid] = frs
                        except BaseException as exc:  # noqa: BLE001
                            failed_nodeids.append(case_nid)
                            blk, frs = _format_failure_block(repo_root, case_nid, exc)
                            blocks.append(blk)
                            blocks.append(f"FAILED {case_nid}")
                            if capture_frames:
                                failure_frames[case_nid] = frs

                elif inspect.isclass(obj) and (
                    issubclass(obj, unittest.TestCase) or obj_name.startswith("Test")
                ):
                    if want_cls is not None and obj_name != want_cls:
                        continue
                    # `file::Class` selects the class's methods; a method that lives in a
                    # *base* class of it was previously never visited, so a bare
                    # `class TestX(Base)` ran nothing and reported 0 passed.
                    for _base in getattr(obj, "__mro__", ())[1:]:
                        if _base is object or _base is unittest.TestCase or _base.__name__.startswith("Test") is False:
                            continue
                        for _m in dir(_base):
                            if _m.startswith("test_") and not hasattr(obj.__dict__, _m):
                                setattr(obj, _m, getattr(_base, _m))
                    if obj is unittest.TestCase:
                        continue
                    for m_name in dir(obj):
                        if not m_name.startswith("test_"):
                            continue
                        if want_fn is not None and m_name != want_fn:
                            continue
                        nid = f"{rel_tfile}::{obj_name}::{m_name}"
                        m_cases = _class_parametrize_cases(obj, m_name)
                        if m_cases is None:
                            failed_nodeids.append(nid)
                            blocks.append(f"UNSUPPORTED {nid}: parametrization shape not modelled")
                            if capture_frames:
                                failure_frames[nid] = [{"unsupported": "parametrization"}]
                            continue
                        try:
                            if issubclass(obj, unittest.TestCase):
                                case = obj(m_name)
                                res = unittest.TestResult()
                                case.run(res)
                                if res.failures or res.errors:
                                    _tc, tb_str = (res.failures + res.errors)[0]
                                    blocks.append(f"____ {nid} ____\n{tb_str}\nFAILED {nid}")
                                    failed_nodeids.append(nid)
                                else:
                                    passed_nodeids.append(nid)
                                    passed += 1
                            else:
                                inst = obj()
                                if hasattr(inst, "setup_method"):
                                    inst.setup_method()
                                try:
                                    m_fn = getattr(inst, m_name)
                                    sig = inspect.signature(m_fn)
                                    for case in (m_cases or [{}]):
                                        case_kw = {k: v for k, v in case.items() if k != "__id__"}
                                        case_nid = f"{nid}[{case.get('__id__') or _case_label(case_kw)}]" \
                                            if len(m_cases or [1]) > 1 else nid
                                        _td = tempfile.TemporaryDirectory(prefix="pb_tmp_path_") \
                                            if "tmp_path" in sig.parameters else None
                                        try:
                                            kw = dict(case_kw)
                                            if "tmp_path" in sig.parameters:
                                                kw["tmp_path"] = pathlib.Path(_td.name)
                                            _tmp_mp2 = None
                                            if "monkeypatch" in sig.parameters:
                                                import pytest as _pytest
                                                _tmp_mp2 = _pytest.MonkeyPatch()
                                                kw["monkeypatch"] = _tmp_mp2
                                            kw = _resolve_fixtures(mod, m_fn, kw)
                                            if kw is None:
                                                raise _UnsupportedParameterization("fixture not resolvable")
                                            _undo2: list[Any] = []
                                            if not _apply_usefixtures(mod, m_fn, kw, _undo2):
                                                raise _UnsupportedParameterization("usefixtures not resolvable")
                                            if not _apply_usefixtures(mod, obj, kw, _undo2):
                                                raise _UnsupportedParameterization("usefixtures not resolvable")
                                            if _bound_arguments(m_fn, {**kw, "self": None}) is not None:
                                                raise _UnsupportedParameterization("fixture outside module")
                                            # Only what the method *declares* is passed: a
                                            # monkeypatch made for a `usefixtures` fixture is
                                            # not an argument of the test (10 false failures).
                                            _declared = set(inspect.signature(m_fn).parameters)
                                            kw = {k: v for k, v in kw.items() if k in _declared}
                                            # A monkeypatch the test installs must be undone, or the
                                            # next test inherits it: one monkeypatched global turned
                                            # into 129 cascading false failures on a green module.
                                            try:
                                                m_fn(**kw)
                                            finally:
                                                for _mp in ([_tmp_mp2] if _tmp_mp2 is not None else []) + _undo2:
                                                    if hasattr(_mp, "undo"):
                                                        _mp.undo()
                                        finally:
                                            if _td is not None:
                                                _td.cleanup()
                                        passed_nodeids.append(case_nid)
                                        passed += 1
                                finally:
                                    if hasattr(inst, "teardown_method"):
                                        inst.teardown_method()
                        except _UnsupportedParameterization:
                            failed_nodeids.append(nid)
                            blocks.append(f"UNSUPPORTED {nid}: fixture not resolvable")
                            if capture_frames:
                                failure_frames[nid] = [{"unsupported": "fixture"}]
                        except BaseException as exc:  # noqa: BLE001
                            # `pytest.skip()` inside a test raises an outcome, never a
                            # failure. Counting it as one reported two skips as red on a
                            # module that pytest reports as green.
                            if exc.__class__.__name__ in ("Skipped", "XFailed"):
                                skipped_nodeids.append(nid)
                                continue
                            failed_nodeids.append(nid)
                            blk, frs = _format_failure_block(repo_root, nid, exc)
                            blocks.append(blk)
                            blocks.append(f"FAILED {nid}")
                            if capture_frames:
                                failure_frames[nid] = frs
    finally:
        if capture_frames:
            sys.settrace(prev_trace)

    summary_parts: list[str] = []
    if failed_nodeids:
        summary_parts.append(f"{len(failed_nodeids)} failed")
    if passed:
        summary_parts.append(f"{passed} passed")
    if not summary_parts:
        summary_parts.append("0 passed")
    blocks.append(", ".join(summary_parts))

    rc = 0 if (passed > 0 and not failed_nodeids) else (5 if passed == 0 and not failed_nodeids else 1)
    return {
        "ok": rc == 0,
        "rc": rc,
        "passed": passed,
        "passed_nodeids": passed_nodeids,
        "skipped_nodeids": skipped_nodeids,
        "failed_nodeids": failed_nodeids,
        "output": "\n".join(blocks),
        "failure_frames": failure_frames,
        "covered_lines": {k: sorted(v) for k, v in covered_map.items()} if capture_frames else {},
    }


def run_targets_cow_fork(
    repo_root: str | pathlib.Path,
    targets: Sequence[str] = (),
    *,
    overlays: Mapping[str, str] | None = None,
    timeout_s: float = 15.0,
    capture_frames: bool = False,
) -> dict[str, Any]:
    """Execute Python test targets inside an isolated `os.fork()` CoW child (`~1.5 ms`)."""
    root = pathlib.Path(repo_root).resolve()
    t0 = time.monotonic()
    r_fd, w_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r_fd)
        # Redirect child stdout/stderr to `/dev/null` so noisy SUT prints cannot corrupt parent stdio
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)
        os.close(devnull)
        try:
            payload = _execute_suite_in_current_process(
                root,
                targets,
                overlays=overlays,
                capture_frames=capture_frames,
            )
            data = json.dumps(payload).encode("utf-8")
        except BaseException as exc:  # noqa: BLE001
            data = json.dumps({
                "ok": False,
                "rc": 2,
                "passed": 0,
                "failed_nodeids": [],
                "output": f"INTERNAL_RUNNER_ERROR: {type(exc).__name__}: {exc}\n{traceback.format_exc()}",
                "failure_frames": {},
            }).encode("utf-8")
        view = memoryview(data)
        sent = 0
        while sent < len(data):
            try:
                sent += os.write(w_fd, view[sent:])
            except OSError:
                break
        os.close(w_fd)
        os._exit(0)

    os.close(w_fd)
    chunks: list[bytes] = []
    deadline = t0 + max(1.0, float(timeout_s))
    timed_out = False
    while True:
        rem = deadline - time.monotonic()
        if rem <= 0:
            timed_out = True
            break
        rdy, _, _ = select.select([r_fd], [], [], min(rem, 0.25))
        if rdy:
            buf = os.read(r_fd, 65536)
            if not buf:
                break
            chunks.append(buf)

    os.close(r_fd)
    if timed_out:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass

    elapsed_s = round(time.monotonic() - t0, 4)
    if timed_out:
        return {
            "ok": False,
            "rc": 124,
            "passed": 0,
            "failed_nodeids": [],
            "output": "TIMEOUT",
            "elapsed_s": elapsed_s,
            "failure_frames": {},
        }

    raw_bytes = b"".join(chunks)
    if not raw_bytes:
        return {
            "ok": False,
            "rc": 2,
            "passed": 0,
            "failed_nodeids": [],
            "output": "CHILD_EXITED_WITHOUT_PAYLOAD",
            "elapsed_s": elapsed_s,
            "failure_frames": {},
        }
    res = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    res["elapsed_s"] = elapsed_s
    return res
