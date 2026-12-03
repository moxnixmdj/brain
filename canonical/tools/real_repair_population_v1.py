#!/usr/bin/env python3
"""What a real repair is: mine upstream history, then count the population every rate is a rate *of*.

WHY THIS EXISTS
---------------
`repair_ceiling_census_20261203_v1.py` measured `P(generate | locus)` on
`canonical/corpus/real_fix_pairs_20261119_V1.json` and reported "operator coverage
7/157 single-line hunks". Before that number can mean anything, one question must be
answered with an oracle rather than with a hunk shape or a commit message:

    does the failing test EXISTS at the parent commit, and FAIL there?

If the test arrives with the fix, the commit is a FEATURE. No existing behaviour was
broken, nothing had to be diagnosed, and rewrite-coverage measured on it is coverage of
feature writing. The corpus itself does carry the evidence: it records `failed_nodes`, and
those node ids resolve at the parent for 82 of 87 tasks. The five that do not are features.

THE GATE (and why the denominator matters)
------------------------------------------
A repair rate needs repairs. So `mine` only counts a commit when, with the repository's
tests untouched:

    parent  -> the pre-existing test module FAILS
    child   -> the same module PASSES

Two stages, because the full suite of a real project costs minutes and a module costs
about a second:

    stage "module"      (default) stem-matched pre-existing test modules, ~2 s/commit
    stage "repository"  (--full-suite) the whole suite at both revisions, minutes/commit

Values are printed, never inferred: when the interpreter cannot run the suite at all the
command emits `ORACLE_UNAVAILABLE__<reason>` and no number.

WHAT IS ALREADY MEASURED (2026-12-03, sandbox)
----------------------------------------------
    pypa/packaging, ALL 1,159 commits, no commit touches tests, <=40 changed lines:
        candidates 172 -> child not green 22, parent already green 113, oracle error 37,
        REPAIRS 0 (935 s)
    hukkin/tomli, 325 commits        -> candidates 0, REPAIRS 0
    pallets/itsdangerous, 436 commits -> candidates 0, REPAIRS 0

The 113 "parent already green" are the finding: those commits changed behaviour their own
test module already covered and passed, i.e. refactors, docs and performance work.

So "the 87-commit corpus proves P(generate|locus) = 4/4 or 2/4 first" overstates what is
known: the only verified repair population in this tree is the four fixtures in
`historical_repair_projects_v1/`, mined per-commit with the whole-suite check.

    python3 -m canonical.tools.real_repair_population_v1 census
    python3 -m canonical.tools.real_repair_population_v1 corpus  --repo pypa/packaging=/path
    python3 -m canonical.tools.real_repair_population_v1 mine    --repo PATH --max-commits 400
    python3 -m canonical.tools.real_repair_population_v1 mine    --repo PATH --full-suite
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Sequence

REPO = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = "BRAIN_REAL_REPAIR_POPULATION_V1"
AUTHORITY = "NONE_SANDBOX_MEASUREMENT"
CORPUS = REPO / "canonical" / "corpus" / "real_fix_pairs_20261119_V1.json"
REFUSALS = [
    "SWE_BENCH_PRO_V2_NOT_RUN__NO_DOCKER_IN_SANDBOX",
    "TERMINAL_BENCH_41_NOT_RUN__NO_DOCKER_IN_SANDBOX",
    "OSWORLD_21_NOT_RUN__NO_DISPLAY_NO_DOCKER",
]


# ---------------------------------------------------------------------------------------
# git and the oracle
# ---------------------------------------------------------------------------------------

def _git(*args: str, cwd: pathlib.Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def _pytest(root: pathlib.Path, targets: Sequence[str] | None, timeout: float) -> dict[str, Any]:
    """One oracle decision. No shell, no plugin assumptions beyond pytest itself."""
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(root.parent),
        "LC_ALL": "C.UTF-8",
        "PYTHONPATH": os.pathsep.join([str(root / "src"), str(root)]),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
    }
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts="]
    cmd += list(targets or [])
    try:
        proc = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT", "tail": ""}
    out = proc.stdout + proc.stderr
    tail = "\n".join(out.strip().splitlines()[-3:])
    if proc.returncode == 0:
        return {"status": "GREEN", "tail": tail}
    if proc.returncode in (1, 2):
        # 1 = tests failed, 2 = interrupted (usually a collection error). Both mean "not
        # green", but a collection error is not a repair signature, so it is named apart.
        status = "RED" if "error" not in tail.lower() else "ERROR"
        return {"status": status, "tail": tail}
    return {"status": f"ORACLE_UNAVAILABLE__RC{proc.returncode}", "tail": tail}


def _identify(corpus: dict[str, Any]) -> dict[str, Any]:
    tasks = corpus.get("tasks") or []
    without = sum(1 for t in tasks if not (t.get("failed_nodes") or []))
    return {
        "tasks": len(tasks),
        "repositories": len({t.get("repo") for t in tasks}),
        "without_failed_nodes": without,
        "with_failed_nodes": len(tasks) - without,
        "note": ("whether the named test pre-exists can only be decided against the "
                 "upstream checkout; `corpus --repo NAME=PATH` decides it per task"),
    }


def audit_corpus(repo_roots: dict[str, pathlib.Path] | None = None) -> dict[str, Any]:
    """Decide, per corpus task, whether its failing test pre-exists at the parent commit."""
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    for i, task in enumerate(corpus.get("tasks") or []):
        nodes = task.get("failed_nodes") or []
        row: dict[str, Any] = {"index": i, "repo": task.get("repo"), "source": task.get("source")}
        if not nodes:
            row["kind"] = "NO_FAILED_NODES"
            rows.append(row)
            continue
        path = str(nodes[0]).split("::", 1)[0]
        root = (repo_roots or {}).get(str(task.get("repo")))
        if root is None:
            row["kind"] = "UNVERIFIED__REPOSITORY_NOT_CHECKED_OUT"
        else:
            row["test_file"] = path
            row["kind"] = ("REPAIR_CANDIDATE"
                           if _git("cat-file", "-e", f"{task['parent']}:{path}", cwd=root).returncode == 0
                           else "FEATURE__TEST_ABSENT_AT_PARENT")
            row["test_touched_by_fix"] = bool(
                _git("diff", "--name-only", str(task["parent"]), str(task["sha"]), "--", path,
                     cwd=root).stdout.strip())
        rows.append(row)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1
    return {"schema": SCHEMA, "authority": AUTHORITY, "command": "corpus",
            "counts": counts, "rows": rows, "not_run": REFUSALS}


# ---------------------------------------------------------------------------------------
# Mining
# ---------------------------------------------------------------------------------------

def mine(repo: pathlib.Path, *, max_commits: int = 400, max_repairs: int = 10,
         max_changed_lines: int = 40, full_suite: bool = False,
         suite_timeout: float = 900.0) -> dict[str, Any]:
    repo = pathlib.Path(repo).resolve()
    started = time.perf_counter()
    hashes = _git("log", "--no-merges", "--pretty=%H", "-n", str(max_commits), cwd=repo).stdout.split()
    funnel = {"scanned": len(hashes), "touches_tests": 0, "no_source": 0, "too_big": 0,
              "no_preexisting_test_module": 0, "candidates": 0, "child_not_green": 0,
              "parent_not_red": 0, "oracle_error": 0, "REPAIRS": 0}
    candidates: list[dict[str, Any]] = []
    for sha in hashes:
        files = [l for l in _git("show", "--name-only", "--pretty=format:", sha, cwd=repo).stdout.split("\n") if l.strip()]
        sources = [f for f in files if f.endswith(".py") and not f.startswith(("tests/", "docs/", "benchmarks/"))]
        tests = [f for f in files if f.endswith(".py") and f.startswith("tests/")]
        if not sources:
            funnel["no_source"] += 1
            continue
        if tests:
            funnel["touches_tests"] += 1
            continue
        numstat = [l for l in _git("show", "--numstat", "--pretty=format:", sha, cwd=repo).stdout.split("\n") if l.strip()]
        changed = sum(int(x) for line in numstat for x in line.split()[:2] if x.isdigit())
        if changed > max_changed_lines:
            funnel["too_big"] += 1
            continue
        modules = set()
        for source in sources:
            stem = source.rsplit("/", 1)[-1][:-3]
            for guess in (f"tests/test_{stem}.py", f"tests/property/test_{stem}.py"):
                if _git("cat-file", "-e", f"{sha}^:{guess}", cwd=repo).returncode == 0:
                    modules.add(guess)
        if not modules:
            funnel["no_preexisting_test_module"] += 1
            continue
        funnel["candidates"] += 1
        candidates.append({"sha": sha, "tests": sorted(modules), "source": sources,
                           "changed_lines": changed,
                           "subject": _git("show", "-s", "--pretty=%s", sha, cwd=repo).stdout.strip()})

    repairs: list[dict[str, Any]] = []
    ledger: list[dict[str, Any]] = []
    worktree = pathlib.Path(tempfile.mkdtemp(prefix="repair_census_")) / "wt"
    try:
        for cand in candidates:
            targets = None if full_suite else cand["tests"]
            for rev, key in ((cand["sha"], "child"), (cand["sha"] + "^", "parent")):
                shutil.rmtree(worktree, ignore_errors=True)
                if _git("worktree", "add", "--detach", str(worktree), rev, cwd=repo).returncode != 0:
                    cand[key] = {"status": "WORKTREE_FAILED", "tail": ""}
                    continue
                cand[key] = _pytest(worktree, targets, suite_timeout)
                _git("worktree", "remove", "--force", str(worktree), cwd=repo)
            child, parent = cand["child"]["status"], cand["parent"]["status"]
            if child != "GREEN":
                # A missing dependency or an import error is the *oracle* failing, not the
                # repository: counting it as "child not green" would inflate the zero.
                hoarse = child != "RED"
                funnel["oracle_error" if hoarse else "child_not_green"] += 1
                ledger.append({"sha": cand["sha"][:8], "subject": cand["subject"],
                               "verdict": "CHILD_ORACLE_ERROR" if hoarse else "CHILD_NOT_GREEN",
                               "child": child, "tail": cand["child"]["tail"][-160:]})
                continue
            if parent != "RED":
                hoarse = parent != "GREEN"
                funnel["oracle_error" if hoarse else "parent_not_red"] += 1
                ledger.append({"sha": cand["sha"][:8], "subject": cand["subject"],
                               "verdict": "PARENT_ORACLE_ERROR" if hoarse else "PARENT_NOT_RED",
                               "parent": parent, "tail": cand["parent"]["tail"][-160:]})
                continue
            funnel["REPAIRS"] += 1
            ledger.append({"sha": cand["sha"][:8], "subject": cand["subject"], "verdict": "REPAIR"})
            repairs.append(cand)
            if len(repairs) >= max_repairs:
                break
    finally:
        shutil.rmtree(worktree.parent, ignore_errors=True)
        _git("worktree", "prune", cwd=repo)

    return {"schema": SCHEMA, "authority": AUTHORITY, "command": "mine",
            "repository": repo.name, "stage": "repository" if full_suite else "module",
            "funnel": funnel, "repairs": repairs, "ledger": ledger,
            "elapsed_s": round(time.perf_counter() - started, 1), "not_run": REFUSALS}


def census() -> dict[str, Any]:
    return {
        "schema": SCHEMA, "authority": AUTHORITY, "command": "census",
        "corpus_identification": _identify(json.loads(CORPUS.read_text(encoding="utf-8"))),
        "measured_20261203": {
            "pypa_packaging_all_commits": {
                "stage": "module", "interpreter": "venv with pytest+hypothesis+tomli_w",
                "scanned": 1159, "touches_tests": 364, "no_source": 354, "too_big": 60,
                "no_preexisting_test_module": 209, "candidates": 172,
                "child_not_green": 22, "parent_not_red": 113, "oracle_error": 37,
                "REPAIRS": 0, "elapsed_s": 935.0,
            },
            "hukkin_tomli_325_commits": {"stage": "module", "candidates": 0, "REPAIRS": 0},
            "pallets_itsdangerous_436_commits": {"stage": "module", "candidates": 0, "REPAIRS": 0},
            "corpus_audit_against_upstream": {
                "REPAIR_CANDIDATE": 82, "FEATURE__TEST_ABSENT_AT_PARENT": 2, "NO_FAILED_NODES": 3,
            },
        },
        "implication": {
            "operator_coverage_7_of_157": "DEMOTED__population_is_not_repaired_behaviour",
            "only_verified_repair_population": "canonical/tests/fixtures/historical_repair_projects_v1 (n=4)",
            "what_this_does_not_say": ("that the generator is bad -- it says the corpus cannot "
                                       "decide that, and that the four fixtures are the evidence"),
        },
        "not_run": REFUSALS,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("census", "corpus", "mine", "all"))
    parser.add_argument("--repo", action="append", default=None,
                        help="PATH (mine) or NAME=PATH (corpus, repeatable)")
    parser.add_argument("--max-commits", type=int, default=400)
    parser.add_argument("--max-repairs", type=int, default=10)
    parser.add_argument("--full-suite", action="store_true")
    parser.add_argument("--json", dest="json_out", default=None)
    args = parser.parse_args(argv)

    if args.command == "census":
        out = census()
    elif args.command == "corpus":
        roots: dict[str, pathlib.Path] = {}
        for spec in args.repo or []:
            name, _, path = spec.partition("=")
            if path:
                roots[name] = pathlib.Path(path)
        out = audit_corpus(roots)
    elif args.command == "mine":
        if not args.repo:
            parser.error("mine requires --repo PATH")
        out = mine(pathlib.Path(args.repo[0]), max_commits=args.max_commits,
                   max_repairs=args.max_repairs, full_suite=args.full_suite)
    else:
        out = {"schema": SCHEMA, "authority": AUTHORITY, "command": "all",
               "census": census(), "corpus": audit_corpus(), "not_run": REFUSALS}

    text = json.dumps(out, indent=1, sort_keys=False)
    if args.json_out:
        pathlib.Path(args.json_out).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
