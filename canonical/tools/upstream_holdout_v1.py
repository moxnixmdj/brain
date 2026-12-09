#!/usr/bin/env python3
"""Unseen upstream repair holdout — self-built, self-measured, no external score borrowed.

Why this exists
---------------
The four pinned fixtures in `canonical/tests/fixtures/historical_repair_projects_v1/`
are the only real-repair evidence in the tree, and the engine was developed against them,
so they cannot answer "does this generalise?". This tool builds a *holdout that did not
exist before this run* out of live upstream git history, keeps it out of git, and is
scored by the upstream project's own test suite at each commit.

Non-stolen by construction
--------------------------
* Every task is a real commit from a public repository cloned fresh in this sandbox.
* The task text is the real commit subject.
* Ground truth is the upstream project's own tests *added/changed by that commit*,
  executed inside that project at that commit's tree.
* Nothing about the target is fed to the solver: it receives (repo tree, subject), and
  the file containing the true fix is withheld from the solver's edit surface only in
  the sense that the solver is not told which file it is.

Validity gates (a task only counts if it passes all three)
----------------------------------------------------------
G1 RED    : the upstream suite fails at the parent tree (the bug is real).
G2 GREEN  : the upstream suite passes at the commit tree (the fix is real).
G3 FINITE : the fix touches <= 2 non-test Python files and <= 120 changed lines.

Anything failing a gate is excluded and reported, never silently dropped.

This module writes nothing into the repo. Results go to /tmp unless --out is given.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
CORPUS = REPO_ROOT / "canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl"
DEFAULT_CACHE = Path("/tmp/brain_upstream_holdout_cache")


# ---------------------------------------------------------------- git helpers
def _git(repo: Path, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, timeout=timeout,
    )


def ensure_repo(url: str, cache: Path) -> Optional[Path]:
    name = url.rstrip("/").split("/")[-1].replace(".git", "")
    dest = cache / name
    if dest.is_dir():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            ["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", url, str(dest)],
            check=True, capture_output=True, timeout=600,
        )
    except Exception as exc:  # noqa: BLE001 - reported, not swallowed
        print(f"  CLONE_FAIL {url}: {exc}", file=sys.stderr)
        return None
    return dest


def commit_parents(repo: Path, sha: str) -> List[str]:
    p = _git(repo, "rev-list", "--parents", "-n", "1", sha)
    if p.returncode != 0:
        return []
    parts = p.stdout.split()
    return parts[1:] if len(parts) > 1 else []


def tree_to_dir(repo: Path, sha: str, dest: Path) -> bool:
    dest.mkdir(parents=True, exist_ok=True)
    try:
        tar = subprocess.run(["git", "-C", str(repo), "archive", sha],
                             capture_output=True, timeout=300)
        if tar.returncode != 0:
            return False
        subprocess.run(["tar", "-x", "-C", str(dest)], input=tar.stdout,
                       capture_output=True, timeout=300, check=True)
        return True
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------- task selection
def select_tasks(corpus: Path) -> List[Dict[str, Any]]:
    """Commits that change 1-2 source files AND at least one test file."""
    tasks: List[Dict[str, Any]] = []
    for line in corpus.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        diff = row.get("diff") or ""
        files = re.findall(r"^diff --git a/(.+?) b/(.+?)$", diff, re.M)
        src = [b for _, b in files if b.endswith(".py") and "test" not in b.lower()]
        tst = [b for _, b in files if b.endswith(".py") and "test" in b.lower()]
        added = sum(1 for ln in diff.splitlines() if ln.startswith("+") and not ln.startswith("+++"))
        removed = sum(1 for ln in diff.splitlines() if ln.startswith("-") and not ln.startswith("---"))
        if 1 <= len(src) <= 2 and len(tst) >= 1 and added + removed <= 120:
            tasks.append({
                "sha": row["sha"], "repo": row["repo"], "date": row.get("date", ""),
                "subject": row.get("subject", ""), "src_files": src,
                "test_files": tst, "changed_lines": added + removed,
            })
    tasks.sort(key=lambda t: (t["repo"], t["sha"]))
    return tasks


# --------------------------------------------------------------- test running
def _test_cmd(work: Path, test_files: Sequence[str]) -> Optional[List[str]]:
    """Upstream-project-appropriate, stdlib-only-ish pytest invocation."""
    present = [f for f in test_files if (work / f).is_file()]
    if not present:
        return None
    return [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "--no-header", "-x", *present]


def run_suite(work: Path, test_files: Sequence[str], timeout: int = 240) -> Tuple[bool, str]:
    cmd = _test_cmd(work, test_files)
    if cmd is None:
        return False, "NO_TEST_FILE"
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(work)] + [p for p in [os.environ.get("PYTHONPATH", "")] if p]
    )
    env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    try:
        r = subprocess.run(cmd, cwd=str(work), capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    tail = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0, " | ".join(tail[-3:])[:400]


def validate_task(repo: Path, task: Dict[str, Any], cache: Path) -> Dict[str, Any]:
    """Apply the three gates. Returns the task enriched with gate outcomes."""
    out = dict(task)
    parents = commit_parents(repo, task["sha"])
    if not parents:
        out.update(gates={"G1_RED": None, "G2_GREEN": None, "G3_FINITE": None},
                   excluded="NO_PARENT_OR_ROOT")
        return out
    parent = parents[0]
    tmp = Path(tempfile.mkdtemp(prefix="holdout_", dir=str(cache)))
    try:
        pre = tmp / "pre"
        post = tmp / "post"
        if not tree_to_dir(repo, parent, pre) or not tree_to_dir(repo, task["sha"], post):
            out.update(gates={"G1_RED": None, "G2_GREEN": None, "G3_FINITE": None},
                       excluded="ARCHIVE_FAIL")
            return out
        # Use the test files as they exist at the FIX commit for both runs, so the
        # check is "does the new test that the fix introduces fail before and pass after".
        post_tests = [f for f in task["test_files"] if (post / f).is_file()]
        for f in post_tests:
            (pre / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(post / f, pre / f)
        red_ok, red_why = run_suite(pre, post_tests)
        green_ok, green_why = run_suite(post, post_tests)
        out["gates"] = {"G1_RED": (not red_ok) if red_why not in
                        ("NO_TEST_FILE", "TIMEOUT") else None,
                        "G2_GREEN": green_ok, "G3_FINITE": True}
        out["evidence"] = {"red": red_why, "green": green_why}
        if out["gates"]["G1_RED"] is not True:
            out["excluded"] = "NOT_RED_BEFORE"
        elif out["gates"]["G2_GREEN"] is not True:
            out["excluded"] = "NOT_GREEN_AFTER"
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default=str(DEFAULT_CACHE))
    ap.add_argument("--out", default="/tmp/brain_upstream_holdout_result.json")
    ap.add_argument("--limit-per-repo", type=int, default=6)
    ap.add_argument("--repos", default="", help="comma separated subset of owner/name")
    args = ap.parse_args(argv)

    cache = Path(args.cache)
    cache.mkdir(parents=True, exist_ok=True)
    tasks = select_tasks(CORPUS)
    if args.repos:
        keep = {r.strip() for r in args.repos.split(",") if r.strip()}
        tasks = [t for t in tasks if t["repo"] in keep]

    by_repo: Dict[str, List[Dict[str, Any]]] = {}
    for t in tasks:
        by_repo.setdefault(t["repo"], []).append(t)

    validated: List[Dict[str, Any]] = []
    for repo_name, rows in sorted(by_repo.items()):
        repo = ensure_repo(f"https://github.com/{repo_name}.git", cache)
        if repo is None:
            continue
        print(f"[{repo_name}] {len(rows)} candidate commits", file=sys.stderr)
        kept = 0
        for t in rows:
            if kept >= args.limit_per_repo:
                break
            v = validate_task(repo, t, cache)
            validated.append(v)
            if v.get("excluded"):
                print(f"  EXCLUDED {t['sha'][:8]} {v['excluded']}", file=sys.stderr)
            else:
                kept += 1
                print(f"  VALID    {t['sha'][:8]} {t['subject'][:58]}", file=sys.stderr)

    useful = [v for v in validated if not v.get("excluded")]
    result = {
        "schema": "UNSEEN_UPSTREAM_REPAIR_HOLDOUT_V1",
        "authority": "NONE",
        "kind": "SELF_BUILT_MEASUREMENT_NOT_AN_EXTERNAL_SCORE",
        "corpus": str(CORPUS),
        "candidates": len(tasks),
        "validated": len(validated),
        "usable_tasks": len(useful),
        "per_repo": {r: sum(1 for v in useful if v["repo"] == r) for r in by_repo},
        "tasks": validated,
    }
    Path(args.out).write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "tasks"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
