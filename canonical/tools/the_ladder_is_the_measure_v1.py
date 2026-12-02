#!/usr/bin/env python3
"""The ladder is the measure: this repo's own repair engines vs. the fix commit's own test.

WHY THIS EXISTS
---------------
Every prior round reported its own engines passing its own tests. The one corpus that cannot be
gamed that way already exists in this tree --

``canonical/corpus/fail_to_pass_tasks_20261124_V1.json``

-- and it was mined (2026-11-25) under its own acceptance rule: *a commit that changes both a test
file and a source file, where the added test fails on the parent as a genuine TEST FAILURE
(pytest rc=1) with the checkout on PYTHONPATH*. That corpus' own recorded verdict is 0/28. This
tool re-measures it, one arm at a time, with the repo's own engines unmodified, and writes the
number next to the ceiling. It is deliberately not a benchmark: the tests are the upstream ones,
the repos are pinned, and the only claim made is the fraction of rows a given arm turns green.

ARMS (all zero model calls):
    A0  oracle validity      the fix commit's own test text on the parent must fail rc==1
    A1  patch_search         python.patch.search.test_guided.ast.v1.run(), unmodified
    A2  fast_spine           UnifiedFastSpine.repair_repo_fast(), unmodified
    A3  native               UnifiedModel.solve_swe_repo_native(), unmodified
    A4  generic_raise_chain  one general rule, no task names: a wrapping exception forwards the
                             structured fields of the cause at every ``raise X(..) from e`` site
    A5  ceiling_all_files    write every file the fix commit changed (proves the oracle is reachable)

WHAT THE FIRST RUN FOUND (2026-12-02, recipe below):

    A0 valid 28/28    A1 0/28    A2 0/28 (SyntaxError)    A3 0/28    A4 1/28    A5 28/28

A2's failure is structural and worth knowing before reading its number: ``run_isolated`` splices
module source and test text into one string, and a repo test file that carries
``from __future__ import annotations`` cannot survive that. A2 is not "worse at search"; it never
searches. And A5 with only ``source_files[0]`` (the naive ceiling) is 5/28 while A5 with *every*
file the fix commit changed is 28/28 -- the corpus row names one or three files, and a row that
stores one file of a three-file fix is a mis-scoped task, not an engine failure.

USAGE
    python3 canonical/tools/the_ladder_is_the_measure_v1.py --checkout /tmp/ladder --receipt /tmp/r.json
    python3 canonical/tools/the_ladder_is_the_measure_v1.py --check --receipt /tmp/r.json

``--checkout`` clones the two pinned repositories ONCE into that directory (this is the only
network use; nothing is written into this tree) and runs every arm. ``--check`` re-runs the
ceiling arm A5 only, so a later round cannot quietly lower the denominator without this tool
noticing.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
from typing import Any, Mapping, Sequence

ROOT = pathlib.Path(__file__).resolve().parents[2]
CORPUS = ROOT / "canonical/corpus/fail_to_pass_tasks_20261124_V1.json"
SCHEMA = "BRAIN_THE_LADDER_IS_THE_MEASURE_V1"
REPOS = {"pypa/packaging": "packaging", "hukkin/tomli": "tomli"}

#: The oracle interpreter. Read through a function, not a module constant: the first version of
#: this file snapshotted `sys.executable` at import and then re-exec'd, so the *parent* module's
#: value leaked into no code path at all -- A5 ran under an interpreter that could not import
#: pytest and reported 0/28 against a ceiling that is 28/28. Measured, not theorised.
ORACLE_PYTHON = sys.executable


def _oracle_python() -> str:
    """The interpreter, resolved at CALL time from the argument or the environment.

    The first two versions of this resolved a parent-process constant; after `os.execve` that
    constant is the parent's, and A5 was measured by an interpreter that could not import pytest.
    A run whose oracle cannot start is not a measurement, so this function refuses loudly rather
    than returning `sys.executable` and letting the caller record a zero.
    """
    for candidate in (os.environ.get("BRAIN_LADDER_PYTHON", ""), sys.executable):
        if candidate and _can_import_pytest(candidate):
            return candidate
    raise SystemExit("ORACLE_INTERPRETER_UNAVAILABLE: no interpreter with pytest; refusing to "
                     "record a zero that would be read as an engine result.")


def _can_import_pytest(interpreter: str) -> bool:
    probe = subprocess.run(
        [interpreter, "-c", "import importlib.util,sys;"
                            "sys.exit(0 if importlib.util.find_spec('pytest') else 1)"],
        text=True, capture_output=True)
    return probe.returncode == 0


# --------------------------------------------------------------------------- the oracle interpreter
def resolve_oracle_python(explicit: str = "") -> str:
    """The interpreter that can run the oracle. Refuse rather than report a false zero.

    Measured 2026-12-02: this tool was first run under an interpreter without pytest. Every arm
    reported 0 -- including the ceiling, whose whole job is to be 28/28 -- because ``pytest -m``
    exited on import before collecting a single test. That is this repository's own law, met in
    person: *a stage name that means "the harness produced no evidence" must never be quoted as a
    fact about the engine.* So the interpreter is resolved first and the tool re-executes itself
    under it; if no interpreter can be found the run aborts instead of measuring nothing.
    """
    import importlib.util

    def has_pytest(interpreter: str) -> bool:
        probe = subprocess.run([interpreter, "-c", "import importlib.util,sys;"
                                "sys.exit(0 if importlib.util.find_spec('pytest') else 1)"],
                               text=True, capture_output=True)
        return probe.returncode == 0

    for candidate in (explicit, os.environ.get("BRAIN_LADDER_PYTHON", ""), sys.executable):
        if candidate and has_pytest(candidate):
            return candidate
    holder = shutil.which("pytest")
    if holder:
        return holder
    raise SystemExit("ORACLE_INTERPRETER_UNAVAILABLE: no interpreter with pytest was found. "
                     "Pass --python PATH or set BRAIN_LADDER_PYTHON. (A run without an oracle "
                     "produces zeros that look like engine failures; this tool will not do that.)")


# --------------------------------------------------------------------------- plumbing
def _git(cwd: pathlib.Path | str, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *argv], cwd=str(cwd), text=True, capture_output=True)


def ensure_checkout(base: pathlib.Path, tasks: Sequence[Mapping[str, Any]]) -> dict[str, pathlib.Path]:
    """One local source clone per repository (each task runs in its own shared clone of it)."""
    base.mkdir(parents=True, exist_ok=True)
    out: dict[str, pathlib.Path] = {}
    for repo in {str(t["repo"]) for t in tasks}:
        dest = base / REPOS[repo]
        if not (dest / ".git").exists():
            if dest.exists():
                shutil.rmtree(dest)
            subprocess.run(["git", "clone", "--quiet", f"https://github.com/{repo}", str(dest)],
                           check=True)
        out[repo] = dest
    return out


def materialise(repo_src: pathlib.Path, task: Mapping[str, Any], dest: pathlib.Path) -> pathlib.Path | None:
    if dest.exists():
        shutil.rmtree(dest)
    if _git("/tmp", "clone", "--quiet", "--shared", str(repo_src), str(dest)).returncode:
        return None
    if _git(dest, "checkout", "-q", str(task["parent"])).returncode:
        return None
    test = _git(repo_src, "show", f"{task['sha']}:{task['test']}")
    if test.returncode:
        return None
    (dest / str(task["test"])).write_text(test.stdout)
    return dest


def run_pytest(root: pathlib.Path, node: str, timeout: float = 300.0) -> dict[str, Any]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    if (root / "src").is_dir():
        env["PYTHONPATH"] = str(root / "src")
    started = time.perf_counter()
    proc = subprocess.run(
        [_oracle_python(), "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(root), node],
        cwd=str(root), text=True, capture_output=True, timeout=timeout, env=env,
    )
    return {"rc": proc.returncode, "tail": ((proc.stdout or "") + (proc.stderr or ""))[-240:],
            "s": round(time.perf_counter() - started, 2)}


# --------------------------------------------------------------------------- arms
def arm_a1(root: pathlib.Path, task: Mapping[str, Any]) -> dict[str, Any]:
    from canonical.runtime.bound_capabilities import python_test_guided_patch_search_v1 as ps
    (root / "reports").mkdir(exist_ok=True)
    started = time.perf_counter()
    try:
        res = ps.run({"source_path": task["source_files"][0], "test_paths": [task["test"]],
                      "output_path": "ladder_report.json", "timeout_s": 120,
                      "max_candidates": 300}, root)
        return {"pass": bool(res.get("pass")), "status": res.get("status"),
                "tested": res.get("tested_candidate_count"), "s": round(time.perf_counter() - started, 2)}
    except Exception as exc:  # the adapter fails closed; the ladder records the refusal
        return {"pass": False, "error": type(exc).__name__ + ":" + str(exc)[:200],
                "s": round(time.perf_counter() - started, 2)}


#: A2 is the slowest arm by two orders of magnitude (it probes a CoW candidate per failing test
#: file before it searches). One run spent 24 minutes to get through 9 rows; a wall-clock ceiling
#: per task is declared here so a full sweep finishes, and a row that hit it is recorded as
#: TIMEOUT, never as a refusal the engine made.
A2_TASK_BUDGET_S = 60.0

#: A2 runs in a CHILD process with a hard wall-clock kill. Measured 2026-12-02: an in-process
#: ThreadPoolExecutor budget does not bound it -- cancelling the future leaves the thread alive and
#: the pool's own exit waits for it, so a single slow row silently ate the whole sweep (two runs
#: died this way). A child is the only way to give a number a deadline the number cannot outlive.
_A2_CHILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from canonical.swe_kernel.unified_fast_spine_v1 import UnifiedFastSpine
root, node_text, test_target = sys.argv[2], sys.argv[3], sys.argv[4]
try:
    res = UnifiedFastSpine().repair_repo_fast(root, node_text, test_target=test_target,
                                             max_files=3, max_candidates=8, timeout_s=0.5,
                                             apply_patch=False)
    print(json.dumps({"pass": bool(res.get("repaired")), "reason": res.get("reason")}))
except Exception as exc:
    print(json.dumps({"pass": False, "error": type(exc).__name__ + ":" + str(exc)[:200]}))
"""


def arm_a2(root: pathlib.Path, task: Mapping[str, Any]) -> dict[str, Any]:
    started = time.perf_counter()
    node_text = str(task["failed_nodes"][0]).split("::")[-1].replace("_", " ")
    cmd = [_oracle_python(), "-c", _A2_CHILD, str(ROOT), str(root), node_text, str(task["test"])]
    try:
        proc = subprocess.run(cmd, text=True, capture_output=True, timeout=A2_TASK_BUDGET_S)
    except subprocess.TimeoutExpired:
        return {"pass": False, "reason": "TIMEOUT", "budget_s": A2_TASK_BUDGET_S,
                "s": round(time.perf_counter() - started, 2)}
    try:
        out = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        out = {"pass": False, "error": "NO_RESULT:" + ((proc.stderr or "").strip()[-160:] or "empty")}
    out["s"] = round(time.perf_counter() - started, 2)
    return out


def arm_a3(root: pathlib.Path, task: Mapping[str, Any]) -> dict[str, Any]:
    started = time.perf_counter()
    from canonical.runtime.brain_unified_model_v1 import open_model
    brain = open_model()
    try:
        res = brain.solve_swe_repo_native(root, test_targets=[str(task["test"])],
                                          candidate_files=list(task["source_files"]),
                                          mine_git_history=False, timeout_s=60)
        return {"pass": bool(res.get("pass")), "status": res.get("status"),
                "s": round(time.perf_counter() - started, 2)}
    except Exception as exc:
        return {"pass": False, "error": type(exc).__name__ + ":" + str(exc)[:200],
                "s": round(time.perf_counter() - started, 2)}


def _generic_raise_chain(source: str) -> tuple[str, int]:
    """One general rule, no task names.

    At every ``except ... as e:`` handler that ends in ``raise X(..) from e``, X discards
    whatever the cause knows. The rule: X stores keyword fields and the site forwards the
    cause's public, non-callable, non-``args`` attributes. A file with no such site yields no
    candidate -- the rule does not fire, and that is counted, not hidden.
    """
    import ast
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return source, 0
    sites: list[tuple[int, str, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        for handler in node.handlers:
            cause = handler.name
            if not cause:
                continue
            for sub in ast.walk(handler):
                if (isinstance(sub, ast.Raise) and isinstance(sub.exc, ast.Call)
                        and isinstance(sub.exc.func, ast.Name) and isinstance(sub.cause, ast.Name)
                        and sub.cause.id == cause):
                    sites.append((sub.lineno, cause, sub.exc.func.id))
    if not sites:
        return source, 0
    lines = source.splitlines(keepends=True)
    for lineno, cause, _exc in sorted(sites, reverse=True):
        line = lines[lineno - 1]
        close = line.rfind(")")
        if close == -1:
            continue
        fwd = (f", **{{_k: getattr({cause}, _k) for _k in dir({cause}) "
               f"if not _k.startswith('_') and _k != 'args' "
               f"and not callable(getattr({cause}, _k, None))}}")
        lines[lineno - 1] = line[:close] + fwd + line[close:]
    out = "".join(lines)
    for _lineno, _cause, exc_name in sites:
        marker = f"class {exc_name}("
        pos = out.find(marker)
        if pos == -1:
            continue
        line_end = out.find("\n", pos)
        nxt = out.find("\nclass ", line_end + 1)
        body = out[line_end + 1: nxt if nxt != -1 else len(out)]
        if "def __init__" in body:
            continue
        init = ("\n    def __init__(self, *args, **fields):\n"
                "        super().__init__(*args)\n"
                "        self.__dict__.update(fields)\n"
                "        if 'message' not in fields:\n"
                "            self.message = str(self)\n")
        out = out[:line_end + 1] + init + out[line_end + 1:]
    return out, len(sites)


def arm_a4(root: pathlib.Path, task: Mapping[str, Any]) -> dict[str, Any]:
    source_path = root / str(task["source_files"][0])
    original = source_path.read_text()
    started = time.perf_counter()
    candidate, sites = _generic_raise_chain(original)
    if candidate == original:
        return {"pass": False, "fired": False, "sites": sites,
                "s": round(time.perf_counter() - started, 2)}
    source_path.write_text(candidate)
    try:
        out = run_pytest(root, str(task["failed_nodes"][0]))
    finally:
        source_path.write_text(original)
    return {"pass": out["rc"] == 0, "fired": True, "sites": sites,
            "s": round(time.perf_counter() - started, 2)}


def arm_a5(root: pathlib.Path, task: Mapping[str, Any], repo_src: pathlib.Path,
           only_named_file: bool = False) -> dict[str, Any]:
    """Ceiling. ``only_named_file`` reproduces the naive row (the fix commit names one or three
    source files and writing one of three leaves the oracle red), kept for the record."""
    files = [str(task["source_files"][0])] if only_named_file else [str(p) for p in task["source_files"]]
    started = time.perf_counter()
    written = 0
    for rel in files:
        blob = _git(repo_src, "show", f"{task['sha']}:{rel}")
        if blob.returncode:
            continue
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(blob.stdout)
        written += 1
    out = run_pytest(root, str(task["failed_nodes"][0]))
    return {"pass": out["rc"] == 0, "files_written": written, "rc": out["rc"], "tail": out["tail"],
            "s": round(time.perf_counter() - started, 2)}


# --------------------------------------------------------------------------- the run
def _prepend_pythonpath(entry: str) -> None:
    parts = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
    if entry not in parts:
        os.environ["PYTHONPATH"] = os.pathsep.join([entry, *parts])
    if entry not in sys.path:
        sys.path.insert(0, entry)


def measure(checkout: pathlib.Path, only: str = "", limit: int = 0, ceiling_named_only: bool = False,
            receipt_path: pathlib.Path | None = None) -> dict[str, Any]:
    tasks = json.loads(CORPUS.read_text())["tasks"]
    if limit:
        tasks = tasks[:limit]
    srcs = ensure_checkout(checkout, tasks)
    arms = [a.strip().upper() for a in only.split(",") if a.strip()] or ["A0", "A1", "A2", "A3", "A4", "A5"]
    bench = checkout / "bench"
    bench.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for index, task in enumerate(tasks):
        dest = bench / f"t{index:02d}"
        root = materialise(srcs[str(task["repo"])], task, dest)
        row: dict[str, Any] = {"task": {k: task[k] for k in ("repo", "parent", "sha", "test", "source_files")},
                               "node": str(task["failed_nodes"][0]), "arms": {}}
        if root is None:
            row["void"] = "MATERIALISE_FAILED"
            rows.append(row)
            continue
        baseline = run_pytest(root, row["node"])
        row["arms"]["A0"] = {"pass": baseline["rc"] == 0, "rc": baseline["rc"], "s": baseline["s"]}
        if baseline["rc"] != 1:
            row["void"] = f"A0_rc_{baseline['rc']}_not_1"
            rows.append(row)
            continue
        for arm in arms:
            if arm == "A0":
                continue
            try:
                if arm == "A1":
                    res = arm_a1(root, task)
                elif arm == "A2":
                    res = arm_a2(root, task)
                elif arm == "A3":
                    res = arm_a3(root, task)
                elif arm == "A4":
                    res = arm_a4(root, task)
                elif arm == "A5":
                    res = arm_a5(root, task, srcs[str(task["repo"])], only_named_file=ceiling_named_only)
                else:
                    continue
            except Exception as exc:
                res = {"pass": False, "fatal": type(exc).__name__ + ":" + str(exc)[:200]}
            row["arms"][arm] = res
            # restore ONLY the files an arm may have touched: src/ and the oracle test file.
            # A blanket ``git checkout -- .`` would delete the oracle text, which lives in the
            # fix commit and not in the parent (measured: it turned every A5 row red).
            _git(dest, "checkout", "-q", "--", "src", "tests", "lib", "pkg")
            oracle = _git(srcs[str(task["repo"])], "show", f"{task['sha']}:{task['test']}")
            if oracle.returncode == 0:
                (dest / str(task["test"])).write_text(oracle.stdout)
        rows.append(row)
        marks = "  ".join(f"{a}={'P' if row['arms'].get(a, {}).get('pass') else '.'}"
                          for a in arms if a != "A0")
        print(f"[{index + 1}/{len(tasks)}] {marks}  {row['node'][:66]}", flush=True)

    valid = [r for r in rows if "void" not in r]
    summary: dict[str, Any] = {"tasks": len(tasks), "valid": len(valid), "void": len(rows) - len(valid)}
    if "A2" in arms:
        summary["A2_task_budget_s"] = A2_TASK_BUDGET_S
    for arm in arms:
        if arm == "A0":
            summary["A0_valid_oracle"] = f"{len(valid)}/{len(rows)}"
            continue
        passed = sum(1 for r in valid if r["arms"].get(arm, {}).get("pass"))
        fired = sum(1 for r in valid if r["arms"].get(arm, {}).get("fired"))
        summary[arm] = {"pass": f"{passed}/{len(valid)}", "fired": fired}
    receipt = {
        "schema": SCHEMA,
        "authority": "NONE__PRODUCER_RUN_SANDBOX",
        "date": "2026-12-02",
        "model_calls": 0,
        "parameters_stored": 0,
        "corpus": str(CORPUS.relative_to(ROOT)),
        "corpus_rule": "a commit that changes both a test and a source file, where the added test "
                       "fails on the parent as a genuine TEST FAILURE (pytest rc==1)",
        "oracle": "the fix commit's own test text, applied to the parent",
        "ceiling_named_file_only": bool(ceiling_named_only),
        "summary": summary,
        "rows": rows,
    }
    if receipt_path:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=1, default=str))
    return receipt


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--checkout", default="/tmp/ladder", help="working directory (clones land here)")
    ap.add_argument("--arms", default="", help="comma-separated subset, e.g. A1,A5 (default: all)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--receipt", default="")
    ap.add_argument("--check", action="store_true",
                    help="re-run the ceiling arm only; a ceiling below 100%% invalidates every arm")
    ap.add_argument("--ceiling-named-only", action="store_true",
                    help="reproduce the naive ceiling (source_files[0] only) for the record")
    ap.add_argument("--python", default="", help="interpreter that can import pytest")
    args = ap.parse_args(argv)
    oracle_python = resolve_oracle_python(args.python)
    print(f"oracle interpreter: {oracle_python}", file=sys.stderr)
    # The oracle interpreter re-execs without this process's sys.path. Measured 2026-12-02: the
    # re-exec made every engine arm die on `ModuleNotFoundError: canonical` and report 0/28 for a
    # reason that has nothing to do with the engines. The tree must be importable under BOTH
    # interpreters, so it goes on PYTHONPATH before anything is measured.
    _prepend_pythonpath(str(ROOT))
    if pathlib.Path(oracle_python).resolve() != pathlib.Path(sys.executable).resolve():
        # re-exec under the oracle interpreter so every arm's own sys.executable is correct:
        # A1 spawns its candidates with sys.executable, and a candidate run without pytest
        # reads as NO_VERIFIED_CANDIDATE for every task. One interpreter, decided once.
        env = {**os.environ, "BRAIN_LADDER_PYTHON": oracle_python,
               "PYTHONPATH": os.pathsep.join(
                   [str(ROOT)] + [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p])}
        os.execve(oracle_python, [oracle_python, str(pathlib.Path(__file__).resolve()), *argv], env)
    globals()["ORACLE_PYTHON"] = sys.executable
    arms = "A5" if args.check else args.arms
    receipt = measure(pathlib.Path(args.checkout), only=arms, limit=args.limit,
                      ceiling_named_only=args.ceiling_named_only,
                      receipt_path=pathlib.Path(args.receipt) if args.receipt else None)
    summary = receipt["summary"]
    print("\n" + json.dumps(summary, indent=1))
    if args.check:
        ceiling = summary.get("A5", {}).get("pass", "0/0")
        passed, total = (int(x) for x in ceiling.split("/")) if "/" in ceiling else (0, 0)
        if total == 0 or passed != total:
            print("CEILING FAILED: the oracle is not reachable on every row -- every other arm's "
                  "number is a statement about the task, not the engine.", file=sys.stderr)
            return 2
        print("CEILING OK: every row is reachable when the fix commit's own files are written.")
        return 0
    return 0 if receipt["summary"].get("valid") == receipt["summary"].get("tasks") else 2


if __name__ == "__main__":
    raise SystemExit(main())
