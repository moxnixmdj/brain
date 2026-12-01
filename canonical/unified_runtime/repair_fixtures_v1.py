#!/usr/bin/env python3
"""Repair fixtures: run a real bug-fix task end to end and report pre_rc / post_rc.

This is the smallest honest unit of the flywheel.  A "repair task" is a repository file in
two states -- broken (``before.py``), fixed (``after.py``) -- plus the upstream project's own
test file (``upstream_tests.txt``).  The task is only *reproduced* when the upstream tests
fail on ``before`` and pass on ``after``.  Nothing else counts:

* a test that fails on both is a broken harness, not a repair;
* a test that passes on both is not measuring the bug;
* a collection error is neither, and is never counted as either -- it is
  ``BLOCKED_SUBSTRATE``, because the fixture needs the surrounding package and the package
  is not on disk.

WHY THIS EXISTS AS A MODULE
---------------------------
The repository's own honest comparison document records "4/4 pre_rc=1 -> post_rc=0" on the
on-disk upstream fixtures.  Re-running them here gives **1 reproducible task**: the
``boltons`` ``Bits`` capacity bound.  The other three fixtures ship the *entire* upstream test
file for ``more_itertools/recipes.py`` and ``boltons/mathutils.py``, which imports
``peekable`` and a dozen other names from the package that the fixture does not contain, so
pytest dies at collection in both phases.  That is a substrate gap, and calling four of them
reproduced was the same mistake as the 7/7 gate: a number whose denominator quietly
included cases that never ran.

A harness that separates those three outcomes is worth more than four passing fixtures,
because it is the thing that keeps the next claim honest.

The receipt it writes is a pure function of the fixture tree and the interpreter: same
inputs, same bytes.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

SCHEMA = "BRAIN_REPAIR_FIXTURE_RESULT_V1"
ROOT = pathlib.Path(__file__).resolve().parents[2]

SUBSTRATE_DIR = pathlib.Path(__file__).resolve().parent / "substrate_v1"

DEFAULT_FIXTURE_ROOTS = (
    "canonical/tests/fixtures/historical_repair_projects_v1",
    "canonical/tests/fixtures/retained_repair_projects_v1",
)

STATUS_REPRODUCED = "REPRODUCED"
STATUS_NO_TESTS = "NO_UPSTREAM_TESTS"
STATUS_MISSING = "MISSING_STATE"
STATUS_BLOCKED = "BLOCKED_SUBSTRATE"
STATUS_NOT_A_BUG = "PASSES_BEFORE__NOT_A_BUG"
STATUS_UNFIXED = "FAILS_AFTER__REPAIR_INCOMPLETE"
STATUS_NOT_MEASURING = "SAME_FAILURES_BOTH_PHASES__NOT_MEASURING_THE_DEFECT"
STATUS_FIXTURE_DEFECT = "FIXTURE_DEFECT"
STATUS_NO_MODULE_PATH = "HOST_MODULE_UNRESOLVED__CANNOT_MEASURE"


def _discover(fixture_root: pathlib.Path) -> list[dict]:
    """A fixture is a directory holding before.py, after.py and upstream_tests.txt."""
    out = []
    for d in sorted(p for p in fixture_root.iterdir() if p.is_dir()):
        tests = d / "upstream_tests.txt"
        out.append({
            "name": d.name,
            "dir": str(d),
            "before": (d / "before.py").is_file(),
            "after": (d / "after.py").is_file(),
            "tests": tests.is_file(),
            "tests_sha256": hashlib.sha256(tests.read_bytes()).hexdigest() if tests.is_file() else None,
        })
    return out


def _imported_packages(tests_text: str) -> list[str]:
    """Third-party package roots the upstream tests import (stdlib excluded)."""
    skip = set(sys.stdlib_module_names) | {"__future__", "pytest", "unittest", "typing"}
    roots: list[str] = []
    for line in tests_text.splitlines():
        line = line.strip()
        mod = ""
        if line.startswith("from ") and " import " in line:
            mod = line[5:].split(" import ")[0].strip()
        elif line.startswith("import "):
            mod = line[7:].split()[0].split(" as ")[0].strip(" ,;")
        if not mod or mod.startswith("."):
            continue
        root = mod.split(".")[0]
        if root in skip:
            continue
        if root not in roots:
            roots.append(root)
    return roots


def _top_level_names(source: str) -> set[str]:
    """The names a file defines at module level.  Used to find the file's host module."""
    import ast as _ast
    try:
        tree = _ast.parse(source)
    except SyntaxError:
        return set()
    names: set[str] = set()
    for n in tree.body:
        if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, _ast.Assign):
            for t in n.targets:
                if isinstance(t, _ast.Name):
                    names.add(t.id)
        elif isinstance(n, _ast.AnnAssign) and isinstance(n.target, _ast.Name):
            names.add(n.target.id)
    return {x for x in names if not x.startswith("_")}


def _guess_module_path(fixture: dict, substrate_dir: pathlib.Path | None = None) -> str:
    """Where the fixture's source belongs inside the package its tests import.

    Two situations, and conflating them silently is what makes a harness lie:

    * the tests name the exact submodule (``from boltons.mathutils import Bits``) -- use it;
    * they only name the package (``import more_itertools as mi``) -- then find the submodule
      that defines the same names the fixture file defines.  If no such submodule exists the
      answer is ``""`` and the caller must refuse to measure, because dropping the file at the
      temp root leaves the tests running against the released wheel and any "failure" it
      reports belongs to the baseline, not to the fixture.
    """
    tests = pathlib.Path(fixture["dir"]) / "upstream_tests.txt"
    try:
        text = tests.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    substrate_dir = substrate_dir or SUBSTRATE_DIR
    # 1. exact submodule named by the tests
    for pkg in _imported_packages(text):
        for line in text.splitlines():
            line = line.strip()
            if not (line.startswith("from ") or line.startswith("import ")):
                continue
            mod = (line[5:].split(" import ")[0] if line.startswith("from ")
                   else line[7:].split()[0].split(" as ")[0]).strip(" ,;")
            if mod.startswith(pkg + "."):
                leaf = mod.split(".")[1]
                if _has_submodule(substrate_dir, pkg, leaf):
                    return f"{pkg}/{leaf}.py"
    # 2. package only: match the fixture's own defined names against the package's modules
    src = pathlib.Path(fixture["dir"]) / "before.py"
    names = _top_level_names(src.read_text(encoding="utf-8", errors="replace")) if src.is_file() else set()
    if names:
        for pkg in _imported_packages(text):
            for leaf in _submodules(substrate_dir, pkg):
                mod_names = _top_level_names(_submodule_source(substrate_dir, pkg, leaf) or "")
                if mod_names & names:
                    return f"{pkg}/{leaf}.py"
    return ""


def _wheel_modules(substrate_dir: pathlib.Path) -> dict[str, list[str]]:
    """package -> submodule stems present in the unpacked substrate wheels."""
    out: dict[str, list[str]] = {}
    if not substrate_dir.is_dir():
        return out
    for whl in sorted(substrate_dir.glob("*.whl")):
        try:
            with zipfile.ZipFile(whl) as z:
                for m in z.namelist():
                    if not m.endswith(".py") or ".dist-info/" in m or "/tests/" in m:
                        continue
                    parts = m[:-3].split("/")
                    if len(parts) != 2:
                        continue
                    out.setdefault(parts[0], []).append(parts[1])
        except (zipfile.BadZipFile, OSError):
            continue
    return out


def _has_submodule(substrate_dir: pathlib.Path, pkg: str, leaf: str) -> bool:
    return leaf in _wheel_modules(substrate_dir).get(pkg, [])


def _submodules(substrate_dir: pathlib.Path, pkg: str) -> list[str]:
    mods = _wheel_modules(substrate_dir).get(pkg, [])
    return [m for m in mods if m != "__init__"]


def _submodule_source(substrate_dir: pathlib.Path, pkg: str, leaf: str) -> str | None:
    target = f"{pkg}/{leaf}.py"
    for whl in sorted(substrate_dir.glob("*.whl")):
        try:
            with zipfile.ZipFile(whl) as z:
                if target in z.namelist():
                    return z.read(target).decode("utf-8", "replace")
        except (zipfile.BadZipFile, OSError):
            continue
    return None


def _self_imports(output: str, module_path: str) -> bool:
    """True when the fixture file imports itself (an upstream file cut at a bad boundary).

    ``more_itertools/recipes.py`` in the fixture set contains ``from .recipes import (...)``
    because the snaphot kept a re-export block from a different module.  Placed at its real
    path it is a circular import, so pytest cannot collect in EITHER phase.  That is a defect
    in the fixture, and shipping it as a passing repair would be a claim about a test that
    never ran.
    """
    if not module_path:
        return False
    leaf = pathlib.Path(module_path).stem
    return (f"partially initialized module" in output and leaf in output) or \
           (f"most likely due to a circular import" in output and leaf in output)


def _overlay_packages(tmp: pathlib.Path) -> list[str]:
    """Unpack the pinned substrate wheels over the temp tree, first.

    The fixtures hold one file from a project whose upstream tests import the whole package.
    Stubbing those imports would let the tests pass for the wrong reason, so the real pinned
    wheel is unpacked underneath the fixture file.  That makes the test suite genuinely
    collectable -- and it is the difference between "we cannot run it" and "we ran it".
    """
    placed = []
    if not SUBSTRATE_DIR.is_dir():
        return placed
    for whl in sorted(SUBSTRATE_DIR.glob("*.whl")):
        try:
            with zipfile.ZipFile(whl) as z:
                for member in z.namelist():
                    if ".dist-info/" in member or member.endswith("/"):
                        continue
                    target = tmp / member
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(member))
                    placed.append(member)
        except (zipfile.BadZipFile, OSError):
            continue
    return placed


def _run_phase(fixture: dict, phase: str, module_path: str, timeout_s: float) -> dict:
    """Materialise one state of the fixture in a temp dir and run the upstream tests."""
    src = pathlib.Path(fixture["dir"]) / f"{phase}.py"
    if not src.is_file():
        return {"status": STATUS_MISSING, "rc": None}
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="brain_fix_"))
    try:
        placed = _overlay_packages(tmp)
        dest = tmp / (module_path or src.name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        # The fixture file is written AFTER the package so it shadows the released copy.
        dest.write_text(src.read_text(encoding="utf-8"))
        # Make every directory from the temp root down to the module a package, so the
        # fixture's own ``from boltons.mathutils import ...`` resolves against these files
        # and never against an installed copy of the real project.
        cur = dest.parent
        while cur != tmp:
            (cur / "__init__.py").write_text("")
            cur = cur.parent
        (tmp / "test_upstream.py").write_text(
            (pathlib.Path(fixture["dir"]) / "upstream_tests.txt").read_text(encoding="utf-8"))
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "test_upstream.py", "--no-header",
             "--tb=no", "-p", "no:cacheprovider"],
            cwd=tmp, capture_output=True, text=True, timeout=timeout_s,
            env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        text = proc.stdout or ""
        tail = [ln for ln in text.splitlines() if ln.strip()][-1:] or [""]
        collection_error = "error" in tail[0] or "ERROR" in text
        failing = sorted({ln.split("::")[-1].split(" ")[0].strip()
                          for ln in text.splitlines() if ln.startswith("FAILED ")})
        return {
            "status": (STATUS_BLOCKED if collection_error and proc.returncode != 0
                       else ("PASS" if proc.returncode == 0 else "FAIL")),
            "rc": proc.returncode,
            "tail": tail[0][:200],
            "collected": not collection_error,
            "substrate_files": len(placed),
            "failing": failing,
            "self_import": _self_imports(proc.stdout or proc.stderr or "", module_path),
        }
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT", "rc": None, "tail": f"{timeout_s}s"}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run_fixture(fixture: dict, *, timeout_s: float = 120.0) -> dict:
    """Run one fixture through both states and decide which of the five outcomes it is."""
    if not (fixture["before"] and fixture["after"] and fixture["tests"]):
        return {**fixture, "status": STATUS_MISSING, "reproduced": False,
                "reason": "fixture needs before.py, after.py and upstream_tests.txt"}
    module_path = _guess_module_path(fixture)
    if not module_path:
        return {**fixture, "module_path": "", "status": STATUS_NO_MODULE_PATH,
                "reproduced": False, "pre_rc": None, "post_rc": None,
                "reason": ("the fixture file could not be placed at its host module, so the "
                           "upstream tests would run against the released wheel; refusing to "
                           "report a number that measures the baseline instead of the fixture")}
    before = _run_phase(fixture, "before", module_path, timeout_s)
    after = _run_phase(fixture, "after", module_path, timeout_s)
    pre_rc, post_rc = before.get("rc"), after.get("rc")

    if before.get("self_import") or after.get("self_import"):
        status, reason = STATUS_FIXTURE_DEFECT, (
            "the fixture file imports itself at its real path (a cut taken mid-module), so "
            "pytest cannot collect in either phase; the fault is in the fixture, not the fix")
    elif before.get("status") == STATUS_BLOCKED or after.get("status") == STATUS_BLOCKED:
        status, reason = STATUS_BLOCKED, (
            "pytest could not collect the upstream tests even with the pinned substrate "
            "unpacked; the fixture needs a dependency this tree does not carry")
    elif pre_rc is None or post_rc is None:
        status, reason = STATUS_MISSING, "a phase did not run"
    elif pre_rc != 0 and post_rc == 0:
        status, reason = STATUS_REPRODUCED, "fails before, passes after"
    elif pre_rc == 0 and post_rc == 0:
        status, reason = STATUS_NOT_A_BUG, "passes before the fix; the tests do not see the defect"
    elif (before.get("failing") or []) and before.get("failing") == after.get("failing"):
        # Identical failure sets in both phases: the diff touches nothing the suite can see,
        # so this fixture measures baseline drift, not a repair.
        status, reason = STATUS_NOT_MEASURING, (
            "identical failures before and after: " + ", ".join(before.get("failing") or []))
    else:
        status, reason = STATUS_UNFIXED, "does not pass after the fix"

    return {**fixture, "module_path": module_path, "pre_rc": pre_rc, "post_rc": post_rc,
            "before": before, "after": after, "status": status, "reason": reason,
            "reproduced": status == STATUS_REPRODUCED}


def run_all(fixture_roots=DEFAULT_FIXTURE_ROOTS, *, timeout_s: float = 120.0) -> dict:
    rows: list[dict] = []
    for rel in fixture_roots:
        base = pathlib.Path(rel)
        if not base.is_absolute():
            base = ROOT / rel
        if not base.is_dir():
            continue
        for fixture in _discover(base):
            rows.append(run_fixture(fixture, timeout_s=timeout_s))
    by_status: dict[str, int] = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    reproduced = [r["name"] for r in rows if r["reproduced"]]
    return {
        "schema": SCHEMA,
        "fixtures": len(rows),
        "by_status": by_status,
        "reproduced": reproduced,
        "reproduced_count": len(reproduced),
        "denominator": len(rows),
        "claim_limit": ("REPRODUCED means the upstream project's own tests fail on the "
                        "broken file and pass on the fixed one, in a temp copy, with the "
                        "real package shadowed. It is not a score on a benchmark: these "
                        "fixtures were selected by us and n is the count shown."),
        "rows": rows,
    }


def _main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="canonical.unified_runtime.repair_fixtures_v1")
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args(argv)
    rep = run_all(timeout_s=a.timeout)
    if a.out:
        out = pathlib.Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rep, indent=1, sort_keys=True))
    slim = {k: v for k, v in rep.items() if k != "rows"}
    print(json.dumps(slim, indent=1))
    if a.verbose:
        for r in rep["rows"]:
            print(f"  {r['status']:32s} {r['name']:22s} pre={r.get('pre_rc')} post={r.get('post_rc')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
