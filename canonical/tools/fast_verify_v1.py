"""Fast parallel zero-weight verification runner + dirty-file incremental dev check (Phase 56).
Note: for release gates, always run `execution_guard/repo_integrity_guard_v1.py --static-only` solo.
"""
from __future__ import annotations

import concurrent.futures
import importlib
import inspect
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

TOP_MODS = (
    "canonical.tests.test_unified_zero_weight_core_v1",
    "canonical.tests.test_zero_weight_upgrades_p56_v1",
)
UNIT_MODS = (
    "canonical.tests.test_zero_weight_phase6_10_v1",
    "canonical.tests.test_zero_weight_phase11_15_v1",
    "canonical.tests.test_zero_weight_phase17_21_v1",
    "canonical.tests.test_zero_weight_phase22_26_v1",
    "canonical.tests.test_zero_weight_phase27_31_v1",
    "canonical.tests.test_zero_weight_phase33_38_v1",
    "canonical.tests.test_zero_weight_phase39_44_v1",
    "canonical.tests.test_zero_weight_phase45_50_v1",
    "canonical.tests.test_zero_weight_phase51_56_v1",
)


def _run_module_proc(mod_name: str) -> tuple[str, int, int, float, list[str], bool]:
    code = (
        "import importlib, inspect, json, pathlib, sys, tempfile, time, unittest\n"
        f"mn = {mod_name!r}\n"
        "t0 = time.perf_counter(); ok = fail = 0; errs = []\n"
        "if mn in ("
        + ",".join(repr(m) for m in TOP_MODS)
        + "):\n"
        "  mod = importlib.import_module(mn)\n"
        "  for nm, fn in sorted(vars(mod).items()):\n"
        "    if nm.startswith('test_') and callable(fn):\n"
        "      with tempfile.TemporaryDirectory() as td:\n"
        "        try:\n"
        "          fn(pathlib.Path(td)) if 'tmp_path' in inspect.signature(fn).parameters else fn()\n"
        "          ok += 1\n"
        "        except Exception as e:\n"
        "          fail += 1; errs.append(f'{nm}: {type(e).__name__}: {e}')\n"
        "else:\n"
        "  res = unittest.TestResult()\n"
        "  unittest.TestLoader().loadTestsFromName(mn).run(res)\n"
        "  fail = len(res.failures) + len(res.errors); ok = res.testsRun - fail\n"
        "  for t, tb in res.failures + res.errors:\n"
        "    errs.append(f'{t.id()}: {tb.strip().splitlines()[-1]}')\n"
        "qt = any('causal_twin_solvers_v1' in k for k in sys.modules)\n"
        "print('__FV__' + json.dumps([ok, fail, round(time.perf_counter()-t0, 3), errs, qt]))\n"
    )
    proc = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, timeout=120)
    import json
    for ln in reversed(proc.stdout.splitlines()):
        if ln.startswith("__FV__"):
            ok, fail, dt, errs, qt = json.loads(ln[6:])
            return mod_name.split(".")[-1], ok, fail, dt, errs, qt
    return mod_name.split(".")[-1], 0, 1, 0.0, [f"CRASH rc={proc.returncode}: {proc.stderr[-200:]}"], False


def dirty_syntax_and_quarantine_check() -> tuple[int, list[str], float]:
    import ast
    t0 = time.perf_counter()
    st = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
    issues: list[str] = []
    checked = 0
    for ln in st.stdout.splitlines():
        p = pathlib.Path(ln[3:].strip())
        if p.suffix == ".py" and p.exists():
            checked += 1
            txt = p.read_text("utf-8", errors="ignore")
            try:
                tree = ast.parse(txt)
            except SyntaxError as e:
                issues.append(f"SYNTAX {p}: {e}")
                continue
            for nd in ast.walk(tree):
                if isinstance(nd, ast.Import) and any("causal_twin_solvers_v1" in a.name for a in nd.names):
                    issues.append(f"QUARANTINE_IMPORT {p}:L{nd.lineno}")
                elif isinstance(nd, ast.ImportFrom) and (
                    "causal_twin_solvers_v1" in (nd.module or "")
                    or any("causal_twin_solvers_v1" in a.name for a in nd.names)
                ):
                    issues.append(f"QUARANTINE_IMPORT {p}:L{nd.lineno}")
    return checked, issues, round((time.perf_counter() - t0) * 1e3, 2)


def _run_module_in_worker(mod_name: str) -> tuple[str, int, int, float, list[str], bool]:
    """Phase AU5: Run a unittest or function-based test module inside a forked worker."""
    t0 = time.perf_counter()
    try:
        mod = importlib.import_module(mod_name)
        suite = unittest.defaultTestLoader.loadTestsFromModule(mod)
    except Exception as exc:
        return mod_name, 0, 1, time.perf_counter() - t0, [f"LOAD: {exc}"], False
    errs: list[str] = []
    ok = 0
    if suite.countTestCases() > 0:
        res = unittest.TestResult()
        suite.run(res)
        errs.extend(f"{t}: {tb.splitlines()[-1] if tb else ''}" for t, tb in list(res.failures) + list(res.errors))
        ok += res.testsRun - len(errs)
    else:
        for fn_name, fn in sorted(inspect.getmembers(mod, inspect.isfunction)):
            if not fn_name.startswith("test_") or fn.__module__ != mod_name:
                continue
            try:
                params = inspect.signature(fn).parameters
                if "tmp_path" in params:
                    with tempfile.TemporaryDirectory() as td:
                        fn(pathlib.Path(td))
                else:
                    fn()
                ok += 1
            except Exception as exc:
                errs.append(f"{fn_name}: {type(exc).__name__}: {exc}")
    qt = "canonical.swe_kernel.causal_twin_solvers_v1" in sys.modules
    return mod_name, ok, len(errs), time.perf_counter() - t0, errs, qt


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    in_proc = "--in-process" in args
    all_phase = "--all-phase" in args
    t0 = time.perf_counter()
    chk, issues, d_ms = dirty_syntax_and_quarantine_check()
    print(f"dirty-check: {chk} .py files, {len(issues)} issues ({d_ms}ms)")
    for iss in issues:
        print("  ISSUE:", iss)
    workers = max(2, min(4, os.cpu_count() or 2))
    if all_phase:
        tdir = pathlib.Path("canonical/tests")
        mods = sorted(
            f"canonical.tests.{p.stem}"
            for p in list(tdir.glob("test_phase_*.py")) + list(tdir.glob("test_zero_weight_*.py"))
            if p.is_file()
        )
        if "canonical.tests.test_unified_zero_weight_core_v1" not in mods:
            mods.insert(0, "canonical.tests.test_unified_zero_weight_core_v1")
    else:
        mods = [m for m in TOP_MODS + UNIT_MODS if pathlib.Path(*m.split(".")).with_suffix(".py").exists()]
    tot_ok = tot_fail = 0
    qt_any = False
    all_errs: list[str] = []
    if in_proc:
        # Pre-import kernel once before fork so CoW workers share parsed bytecode (<15s for 44 files!)
        importlib.import_module("canonical.runtime.unified_zero_weight_core_v1")
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
            for nm, ok, fail, dt, errs, qt in ex.map(_run_module_in_worker, mods):
                tot_ok += ok; tot_fail += fail; qt_any = qt_any or qt
                all_errs.extend(f"{nm}.{e}" for e in errs)
                print(f"  {nm:56s}: {ok:2d}/{ok+fail:2d} ({dt:.2f}s)")
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            for nm, ok, fail, dt, errs, qt in ex.map(_run_module_proc, mods):
                tot_ok += ok; tot_fail += fail; qt_any = qt_any or qt
                all_errs.extend(f"{nm}.{e}" for e in errs)
                print(f"  {nm:36s}: {ok:2d}/{ok+fail:2d} ({dt:.2f}s)")
    mode_lbl = f"COW-INPROC-{workers}W" if in_proc else f"PARALLEL-{workers}W"
    print(f"\n{mode_lbl} TOTAL ({len(mods)} files): {tot_ok}/{tot_ok+tot_fail} PASS, {tot_fail} FAIL ({time.perf_counter()-t0:.2f}s) | QUARANTINE={qt_any}")
    for e in all_errs:
        print("  FAIL:", e[:180])
    return 0 if (tot_fail == 0 and not issues and not qt_any) else 1


if __name__ == "__main__":
    raise SystemExit(main())
