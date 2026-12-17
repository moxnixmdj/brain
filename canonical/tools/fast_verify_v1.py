"""Fast parallel zero-weight verification runner + dirty-file incremental dev check (Phase 56).
Note: for release gates, always run `execution_guard/repo_integrity_guard_v1.py --static-only` solo.
"""
from __future__ import annotations

import concurrent.futures
import importlib
import inspect
import os
import pathlib
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

_REPO_ROOT = str(pathlib.Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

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


def _run_test_method_in_worker(spec: tuple[str, str, str]) -> tuple[str, int, int, float, list[str], bool]:
    mod_name, cls_name, meth_name = spec
    t0 = time.perf_counter()
    try:
        mod = importlib.import_module(mod_name)
        cls = getattr(mod, cls_name)
        res = unittest.TestResult()
        cls(meth_name).run(res)
        errs = [f"{t}: {tb.splitlines()[-1] if tb else ''}" for t, tb in list(res.failures) + list(res.errors)]
        ok = res.testsRun - len(errs)
    except Exception as exc:
        return f"{cls_name}.{meth_name}", 0, 1, time.perf_counter() - t0, [f"LOAD: {exc}"], False
    qt = "canonical.swe_kernel.causal_twin_solvers_v1" in sys.modules
    return meth_name, ok, len(errs), time.perf_counter() - t0, errs, qt


ROOT = Path(__file__).resolve().parents[2]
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



def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    in_proc = "--in-process" in args
    all_phase = "--all-phase" in args
    all_waves = "--all-waves" in args
    core_gates = "--core-gates" in args
    wave74_parallel = "--wave74" in args
    smoke = "--smoke" in args
    incremental = "--incremental" in args
    t0 = time.perf_counter()
    chk, issues, d_ms = dirty_syntax_and_quarantine_check()
    print(f"dirty-check: {chk} .py files, {len(issues)} issues ({d_ms}ms)")
    for iss in issues:
        print("  ISSUE:", iss)
    if smoke:
        importlib.import_module("canonical.runtime.unified_zero_weight_core_v1")
        smoke_specs: list[tuple[str, str, str]] = [
            ("canonical.tests.test_unified_zero_weight_core_v1", mn_c, mn_t)
            for mn_c, mn_t in [
                (cname, mname)
                for mod in [importlib.import_module("canonical.tests.test_unified_zero_weight_core_v1")]
                for cname, cobj in vars(mod).items()
                if isinstance(cobj, type) and issubclass(cobj, unittest.TestCase)
                for mname in sorted(unittest.defaultTestLoader.getTestCaseNames(cobj))[:4]
            ]
        ]
        w74 = importlib.import_module("canonical.tests.test_wave74_iter21_iteration_b_v1")
        for cname, cobj in vars(w74).items():
            if isinstance(cobj, type) and issubclass(cobj, unittest.TestCase):
                for mname in sorted(unittest.defaultTestLoader.getTestCaseNames(cobj))[-6:]:
                    smoke_specs.append(("canonical.tests.test_wave74_iter21_iteration_b_v1", cname, mname))
        tot_ok = tot_fail = 0
        qt_any = False
        all_errs: list[str] = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=max(2, min(4, os.cpu_count() or 2))) as ex:
            for nm, ok, fail, dt, errs, qt in ex.map(_run_test_method_in_worker, smoke_specs):
                tot_ok += ok; tot_fail += fail; qt_any = qt_any or qt
                all_errs.extend(f"{nm}.{e}" for e in errs)
        print(f"\nSMOKE ({len(smoke_specs)} tests): {tot_ok}/{tot_ok+tot_fail} PASS, {tot_fail} FAIL ({time.perf_counter()-t0:.2f}s) | QUARANTINE={qt_any}")
        for e in all_errs:
            print("  FAIL:", e[:180])
        return 0 if (tot_fail == 0 and not issues and not qt_any) else 1
    if incremental:
        # Run only test files whose source or imported module stems match current `git diff --name-only HEAD`
        diff_out = subprocess.run(["git", "diff", "--name-only", "HEAD"], cwd=_REPO_ROOT, capture_output=True, text=True)
        changed = {pathlib.Path(ln.strip()).stem for ln in diff_out.stdout.splitlines() if ln.strip().endswith(".py")}
        if not changed:
            print("INCREMENTAL: no modified .py files vs HEAD (0 tests needed)")
            return 0 if not issues else 1
        cand_tests = sorted(
            [
                pathlib.Path(_REPO_ROOT, m.replace(".", "/") + ".py")
                for m in (*TOP_MODS, *UNIT_MODS)
            ]
            + list(pathlib.Path(_REPO_ROOT, "canonical/tests").glob("test_wave*.py"))
        )
        selected = []
        for tp in cand_tests:
            if not tp.exists():
                continue
            txt = tp.read_text(encoding="utf-8", errors="ignore")
            if tp.stem in changed or any(st in txt for st in changed):
                selected.append(f"canonical.tests.{tp.stem}")
        selected = selected or list(TOP_MODS)
        tot_ok = tot_fail = 0
        with concurrent.futures.ProcessPoolExecutor(max_workers=max(2, min(4, os.cpu_count() or 2))) as ex:
            for mn, ok, fail, dt, errs, qt in ex.map(_run_module_in_worker, selected):
                tot_ok += ok; tot_fail += fail
                print(f"  {mn.split('.')[-1]:<40s}: {ok}/{ok+fail} ({dt:.2f}s)")
                for e in errs:
                    print("    FAIL:", e[:180])
        print(f"\nINCREMENTAL-CLOSURE ({len(selected)} modules, {len(changed)} changed): {tot_ok}/{tot_ok+tot_fail} PASS ({time.perf_counter()-t0:.2f}s)")
        return 0 if (tot_fail == 0 and not issues) else 1
    workers = max(2, min(4, os.cpu_count() or 2))
    if wave74_parallel:
        importlib.import_module("canonical.runtime.unified_zero_weight_core_v1")
        specs: list[tuple[str, str, str]] = []
        for mn in (
            "canonical.tests.test_wave74_iter21_iteration_b_v1",
            "canonical.tests.test_wave61_iter8_unification_v1",
        ):
            mod = importlib.import_module(mn)
            for cname, cobj in vars(mod).items():
                if isinstance(cobj, type) and issubclass(cobj, unittest.TestCase):
                    for mname in sorted(unittest.defaultTestLoader.getTestCaseNames(cobj)):
                        specs.append((mn, cname, mname))
        tot_ok = tot_fail = 0
        qt_any = False
        all_errs: list[str] = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
            for nm, ok, fail, dt, errs, qt in ex.map(_run_test_method_in_worker, specs):
                tot_ok += ok; tot_fail += fail; qt_any = qt_any or qt
                all_errs.extend(f"{nm}.{e}" for e in errs)
        print(f"\nWAVE74-PARALLEL-{workers}W TOTAL ({len(specs)} tests): {tot_ok}/{tot_ok+tot_fail} PASS, {tot_fail} FAIL ({time.perf_counter()-t0:.2f}s) | QUARANTINE={qt_any}")
        for e in all_errs:
            print("  FAIL:", e[:180])
        return 0 if (tot_fail == 0 and not issues and not qt_any) else 1
    if all_waves:
        tdir = pathlib.Path("canonical/tests")
        mods = sorted(
            f"canonical.tests.{p.stem}"
            for p in tdir.glob("test_wave*.py")
            if p.is_file()
        )
    elif core_gates:
        all_ok = True
        tot_ran = 0
        for rel in CORE_GATE_TESTS:
            ok, ran, ms, fails = run_test_file(rel)
            tot_ran += ran
            all_ok = all_ok and ok
            tag = "PASS" if ok else "FAIL"
            print(f"  {tag} {rel:58s} ({ran:2d} tests in {ms:6.1f} ms)")
            for f in fails:
                print("    ERR:", f)
        return 0 if (all_ok and not issues) else 1
    elif all_phase:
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
