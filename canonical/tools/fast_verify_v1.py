#!/usr/bin/env python3
"""Fast zero-pytest incremental test verifier & AST import-graph slicer (Phase A2).

Eliminates `pytest` dependency and full-suite blind waiting in the inner loop:
- Maps modified `.py` modules to impacted test modules via exact zero-regex `ast` import edges.
- Runs both `unittest.TestCase` classes AND standalone `def test_*` functions (injecting
  `tmp_path` and a lightweight `monkeypatch` shim when requested).
- Supports `--changed` (auto-detect via `git status`), `--files ...`, or `--gates` (all core gates).
"""
from __future__ import annotations

import argparse
import ast
import inspect
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CORE_GATE_TESTS: Tuple[str, ...] = (
    "canonical/tests/test_p2_p5_generalization_gate_v1.py",
    "canonical/tests/test_zero_weight_phase6_10_v1.py",
    "canonical/tests/test_jit_domain_compiler_v1.py",
    "canonical/tests/test_phases_o0_o3_honest_blind_gate_v1.py",
    "canonical/tests/test_unified_zero_weight_core_v1.py",
    "canonical/tests/test_zero_weight_upgrades_p56_v1.py",
    "canonical/tests/test_p0_p1_honest_blind_gate_v1.py",
    "canonical/tests/test_frontier_unified_engine_v1.py",
)


class _MonkeyPatchShim:
    def __init__(self) -> None:
        self._undo: List[Tuple[str, Any]] = []

    def setenv(self, name: str, value: Any) -> None:
        old = os.environ.get(name)
        os.environ[name] = str(value)
        self._undo.append(("env", (name, old)))

    def delenv(self, name: str, raising: bool = True) -> None:
        old = os.environ.get(name)
        if old is None and raising:
            raise KeyError(name)
        os.environ.pop(name, None)
        self._undo.append(("env", (name, old)))

    def setattr(self, target: Any, name: str, value: Any) -> None:
        had = hasattr(target, name)
        old = getattr(target, name, None)
        setattr(target, name, value)
        self._undo.append(("attr", (target, name, had, old)))

    def undo(self) -> None:
        for kind, payload in reversed(self._undo):
            if kind == "env":
                k, old = payload
                if old is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = old
            elif kind == "attr":
                target, name, had, old = payload
                if had:
                    setattr(target, name, old)
                else:
                    delattr(target, name)
        self._undo.clear()


def _extract_imported_stems(path: Path) -> Set[str]:
    stems: Set[str] = set()
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError):
        return stems
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                for part in alias.name.split("."):
                    if part:
                        stems.add(part)
        elif isinstance(node, ast.ImportFrom) and node.module:
            for part in node.module.split("."):
                if part:
                    stems.add(part)
    return stems


def select_impacted_tests(changed_paths: Sequence[str], *, limit: int = 24) -> List[str]:
    """Select core + impacted test files from modified module paths using AST import edges."""
    stems = {Path(p).stem for p in changed_paths if p.endswith(".py")}
    if not stems:
        return list(CORE_GATE_TESTS)

    selected: List[str] = []
    seen: Set[str] = set()
    tests_dir = ROOT / "canonical" / "tests"

    # Prioritize core gates and matching test names first
    for gate in CORE_GATE_TESTS:
        gp = ROOT / gate
        if gp.is_file():
            imp = _extract_imported_stems(gp)
            if imp & stems or gp.stem.replace("test_", "") in stems:
                selected.append(gate)
                seen.add(gate)

    for tp in sorted(tests_dir.glob("test_*.py")):
        rel = tp.relative_to(ROOT).as_posix()
        if rel in seen:
            continue
        imp = _extract_imported_stems(tp)
        if imp & stems:
            # Skip files that hard-import pytest at top level when pytest is absent
            if "pytest" in imp:
                try:
                    import pytest  # noqa: F401
                except ImportError:
                    continue
            selected.append(rel)
            seen.add(rel)
            if len(selected) >= limit:
                break
    return selected or list(CORE_GATE_TESTS)


def run_test_file(rel_path: str, *, verbose: bool = False) -> Tuple[bool, int, float, List[str]]:
    """Run all `unittest.TestCase` and standalone `test_*` functions in `rel_path`."""
    import importlib

    t0 = time.perf_counter()
    mod_name = rel_path[:-3].replace("/", ".")
    mod = importlib.import_module(mod_name)
    failures: List[str] = []
    ran = 0

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(mod)
    if suite.countTestCases() > 0:
        stream = sys.stderr if verbose else open(os.devnull, "w")
        try:
            runner = unittest.TextTestRunner(stream=stream, verbosity=2 if verbose else 0)
            res = runner.run(suite)
        finally:
            if not verbose:
                stream.close()
        ran += res.testsRun
        for tc, tb in res.failures + res.errors:
            failures.append(f"{tc}: {tb.splitlines()[-1] if tb else 'FAILED'}")

    # Also run standalone pytest-style `def test_*()` functions not bound to a TestCase
    fn_names = [
        k for k in sorted(dir(mod))
        if k.startswith("test_") and callable(getattr(mod, k))
    ]
    for fn_name in fn_names:
        fn = getattr(mod, fn_name)
        sig = inspect.signature(fn)
        kw: Dict[str, Any] = {}
        mp = _MonkeyPatchShim()
        with tempfile.TemporaryDirectory(prefix="fast_verify_") as td:
            if "tmp_path" in sig.parameters:
                kw["tmp_path"] = Path(td)
            if "monkeypatch" in sig.parameters:
                kw["monkeypatch"] = mp
            try:
                fn(**kw)
                ran += 1
            except Exception as exc:
                ran += 1
                failures.append(f"{mod_name}.{fn_name}: {type(exc).__name__}: {exc}")
            finally:
                mp.undo()

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return (len(failures) == 0), ran, elapsed_ms, failures


def _git_changed_files() -> List[str]:
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    out: List[str] = []
    for line in proc.stdout.splitlines():
        if len(line) >= 4:
            p = line[3:].strip().split(" -> ")[-1]
            if p.endswith(".py"):
                out.append(p)
    return out


def _run_worker(rel_and_verbose: Tuple[str, bool]) -> Tuple[str, bool, int, float, List[str]]:
    rel, verbose = rel_and_verbose
    ok, ran, ms, fails = run_test_file(rel, verbose=verbose)
    return rel, ok, ran, ms, fails


def main(argv: Optional[Sequence[str]] = None) -> int:
    from concurrent.futures import ProcessPoolExecutor

    ap = argparse.ArgumentParser(prog="fast_verify_v1")
    ap.add_argument("--gates", action="store_true", help="Run all 8 core zero-weight gate suites")
    ap.add_argument("--changed", action="store_true", help="Auto-select tests impacted by git status")
    ap.add_argument("--files", nargs="*", default=(), help="Explicit test file paths")
    ap.add_argument("--limit", type=int, default=16)
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 4))
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    if args.files:
        targets = list(args.files)
    elif args.gates:
        targets = list(CORE_GATE_TESTS)
    else:
        targets = select_impacted_tests(_git_changed_files(), limit=args.limit)

    t0 = time.perf_counter()
    total_ran = 0
    all_failures: List[str] = []
    if args.workers > 1 and len(targets) > 1 and not args.verbose:
        max_w = min(args.workers, len(targets))
        with ProcessPoolExecutor(max_workers=max_w) as pool:
            results = list(pool.map(_run_worker, [(rel, False) for rel in targets]))
    else:
        results = [_run_worker((rel, args.verbose)) for rel in targets]

    for rel, ok, ran, ms, fails in results:
        total_ran += ran
        tag = "PASS" if ok else "FAIL"
        print(f"  {tag} {rel:58s} ({ran:2d} tests in {ms:6.1f} ms)")
        all_failures.extend(fails)

    wall_ms = (time.perf_counter() - t0) * 1000.0
    print(f"SUMMARY: files={len(targets)} tests={total_ran} failures={len(all_failures)} wall_ms={wall_ms:.1f}")
    for f in all_failures:
        print("  ERR:", f)
    return 0 if not all_failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
