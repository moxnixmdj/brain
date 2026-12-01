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


def _provenance(fixture_root: pathlib.Path) -> dict[str, dict]:
    """Case id -> provenance row. The provenance is the authority; the directory is not."""
    pj = fixture_root / "PROVENANCE.json"
    if not pj.is_file():
        return {}
    try:
        data = json.loads(pj.read_text())
    except json.JSONDecodeError:
        return {}
    return {row["id"]: row for row in (data.get("cases") or []) if row.get("id")}


# Which fixture file belongs at which path inside the package. The directory names the
# fixture author chose ("recipes.py", "init.py") describe the ROLE, not the destination.
def _auxiliary_destination(rel_path: str, package_root: str) -> str | None:
    name = pathlib.Path(rel_path).name
    if name == "init.py":
        return f"{package_root}/__init__.py"
    if name.endswith(".py") and name not in ("before.py", "after.py"):
        return f"{package_root}/{name}"
    return None


def _resolve_case_path(fixture: dict, fixture_root: pathlib.Path | None = None) -> dict:
    """Resolve a fixture to the exact paths it must occupy, using PROVENANCE.json.

    Guessing from the test file's imports is wrong twice over: it cannot see the real source
    path (``more_itertools/more.py``, not ``recipes.py``) and it cannot see the auxiliary
    package files the fixture ships. Reading the provenance is the part-free answer: no
    per-case table, and every case in any future fixture set resolves the same way.

    Returns ``{"source_path": str, "aux": {dest: src}, "selected_test": str|None}`` or an
    empty dict when the fixture is not described (and therefore not measurable).
    """
    froot = fixture_root or pathlib.Path(fixture["dir"]).parent
    row = _provenance(froot).get(fixture["name"])
    if not row or not row.get("source_path"):
        return {}
    package_root = row["source_path"].split("/")[0]
    aux: dict[str, str] = {}
    for rel in row.get("files") or []:
        src = froot / rel
        if not src.is_file():
            continue
        dest = _auxiliary_destination(rel, package_root)
        if dest and not dest.endswith(row["source_path"].split("/")[-1]):
            aux[dest] = str(src)
    return {"source_path": row["source_path"], "aux": aux,
            "selected_test": row.get("selected_test"),
            "upstream_test_path": row.get("upstream_test_path")}


def _test_source(fixture: dict, selected_test: str | None) -> str:
    """The upstream test source, narrowed to the selected definition when one is named.

    The fixture's ``upstream_tests.txt`` is usually the upstream project's whole test module,
    which imports names that only exist in the whole package. Slicing it line-by-line is a
    trap: dropping a ``def`` while keeping its body yields a file that does not parse. So the
    preamble (every module-level statement before the first definition, kept whole) is
    followed by the selected node taken with ``ast.get_source_segment`` -- byte for byte, the
    same way the project's own curriculum extracts an upstream test.
    """
    import ast as _ast
    text = (pathlib.Path(fixture["dir"]) / "upstream_tests.txt").read_text(encoding="utf-8")
    if not selected_test:
        return text
    try:
        tree = _ast.parse(text)
    except SyntaxError:
        return text
    defs = [n for n in tree.body
            if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef))]
    selected = [n for n in defs if n.name == selected_test]
    if not selected:
        return text
    preamble = ""
    if defs:
        # lineno is a LINE number: slice the line list, never the string.
        lines = text.splitlines(keepends=True)
        preamble = "".join(lines[:defs[0].lineno - 1]).rstrip() + "\n\n"
    bodies = []
    for node in selected:
        seg = _ast.get_source_segment(text, node)
        if seg is None:
            return text          # cannot narrow safely, so run the file as it is
        bodies.append(seg)
    return preamble + "\n\n".join(bodies) + "\n"


def _self_imports(output: str, module_path: str) -> bool:
    """True when a fixture file imports itself (a cut taken mid-module).

    A file whose body contains ``from .recipes import (...)`` because the snapshot boundary
    fell inside a re-export block becomes a circular import at its real path, so pytest
    cannot collect in EITHER phase. That is a defect in the fixture, not a passing repair,
    and shipping it as one would be a claim about a test that never ran.
    """
    if not module_path:
        return False
    leaf = pathlib.Path(module_path).stem
    return ("partially initialized module" in output and leaf in output) or \
           ("most likely due to a circular import" in output and leaf in output)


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


def _run_phase(fixture: dict, phase: str, case: dict, timeout_s: float) -> dict:
    """Materialise one state of the fixture in a temp dir and run the upstream tests."""
    src = pathlib.Path(fixture["dir"]) / f"{phase}.py"
    if not src.is_file():
        return {"status": STATUS_MISSING, "rc": None}
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="brain_fix_"))
    try:
        placed = _overlay_packages(tmp)
        # The fixture's own auxiliary files go at their real package paths first.
        for dest_rel, src_path in (case.get("aux") or {}).items():
            d = tmp / dest_rel
            d.parent.mkdir(parents=True, exist_ok=True)
            d.write_text(pathlib.Path(src_path).read_text(encoding="utf-8"))
        dest = tmp / case["source_path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        # The fixture file is written AFTER the package so it shadows the released copy.
        dest.write_text(src.read_text(encoding="utf-8"))
        # Make every directory from the temp root down to the module a package, so the
        # fixture's own ``from boltons.mathutils import ...`` resolves against these files
        # and never against an installed copy of the real project.  Never overwrite a package
        # ``__init__.py`` the fixture deliberately ships: more-itertools' own init performs the
        # ``from .more import *`` dance, and blanking it silently installed the fixture's
        # ``more`` module WITHOUT the code path the run() method monkeypatches -- which made a
        # documented pre_rc=1 -> post_rc=0 repair measure as "same failures both phases".
        cur = dest.parent
        while cur != tmp:
            init = cur / "__init__.py"
            if not init.exists():
                init.write_text("")
            cur = cur.parent
        (tmp / "test_upstream.py").write_text(_test_source(fixture, case.get("selected_test")))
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
            "self_import": _self_imports(proc.stdout or proc.stderr or "", case["source_path"]),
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
    case = _resolve_case_path(fixture)
    if not case:
        return {**fixture, "module_path": "", "status": STATUS_NO_MODULE_PATH,
                "reproduced": False, "pre_rc": None, "post_rc": None,
                "reason": ("the fixture has no PROVENANCE case describing its real source "
                           "path, so the upstream tests would run against the released wheel; "
                           "refusing to report a number that measures the baseline instead")}
    module_path = case["source_path"]
    before = _run_phase(fixture, "before", case, timeout_s)
    after = _run_phase(fixture, "after", case, timeout_s)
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
