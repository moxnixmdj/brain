#!/usr/bin/env python3
"""Mine real bug-fix pairs from allowed-source GitHub repos -> real task distributions.

WHY
---
The Pre-Action Math Gate V2 forfeits the SWE axis because the SWE-bench Pro V2
task data is not on this machine.  But github.com IS reachable, and for
pure-Python repos a real task distribution can be mined with no Docker at all:

    task      = repo @ parent(fix_commit)  +  issue text (the fix commit message)
    gold      = the fix commit diff (source files only)
    grader    = the repo's own test suite at the fix commit, unedited
    resolved  = tests failing pre-patch that pass post-patch

This is the same construction as `historical_repair_curriculum_v1` (4 real
upstream commits), automated over any repo.  Distributions mined this way have
provenance `mined_github` -- admissible for factor1 under the gate, because
the tasks are real bugs written by real maintainers, not templates authored
next to the solver.

NON-CIRCULARITY RULE
--------------------
Repos already used as fixtures elsewhere in this repo are flagged `touched`
and their mined tasks are reported separately, never merged into
untouched-repo numbers.

USAGE
-----
    python3 canonical/tools/mine_real_bug_pairs_v1.py                 # starter set
    python3 canonical/tools/mine_real_bug_pairs_v1.py --repo jmespath/jmespath --max 50
    python3 canonical/tools/mine_real_bug_pairs_v1.py --manifest-only

Output: canonical/verification/MINED_REAL_BUG_TASKS_V1.json

SANDBOX MEASUREMENT.  Authority: NONE.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "canonical/verification/MINED_REAL_BUG_TASKS_V1.json"
WORK = Path(tempfile.gettempdir()) / "brain_miner"

# Repos already used as fixtures elsewhere in this repo -> report separately.
TOUCHED = {"boltons/boltons", "more-itertools/more-itertools",
           "jamescarr/itsdangerous", "pallets/itsdangerous"}

FIX_RE = re.compile(r"\b(fix(es|ed)?|bug|crash|incorrect|wrong|error|regression|handle)\b", re.I)
TEST_PATH_RE = re.compile(r"(^|/)(tests?|testing)(/|$)")

# Small, pure-Python, real bug-fix history, untouched by fixtures in this repo.
STARTER_REPOS = ["jmespath/jmespath", "jsvine/tabulate", "dateutil/dateutil",
                 "kjd/idna", "alecthomas/units"]


def sh(cmd: list[str], cwd: Path | None = None, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True,
                          text=True, timeout=timeout)


def clone(slug: str, dest: Path) -> bool:
    if (dest / ".git").exists():
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = sh(["git", "clone", "--quiet", "--filter=blob:none",
            f"https://github.com/{slug}.git", str(dest)], timeout=600)
    return r.returncode == 0


def mine(slug: str, max_tasks: int, dest: Path | None = None) -> dict:
    dest = dest or (WORK / slug.replace("/", "__"))
    out = {"repo": slug, "touched": slug in TOUCHED,
           "mined_tasks": [],
           "counts": {"commits_scanned": 0, "candidates": 0, "kept": 0}}
    if not clone(slug, dest):
        out["error"] = "clone_failed"
        return out
    test_dirs = [d for d in ("tests", "test") if (dest / d).is_dir()]
    if not test_dirs:
        r = sh(["bash", "-c", "ls -d test_*.py tests test 2>/dev/null | head -3"], cwd=dest)
        if not r.stdout.strip():
            out["error"] = "no_test_suite"
            return out
        test_dirs = [r.stdout.splitlines()[0]]
    log = sh(["git", "log", "--pretty=%H%x1f%s", "--name-only", "-n", "400"], cwd=dest).stdout
    commits: list[tuple[str, str, list[str]]] = []
    cur: tuple[str, str, list[str]] | None = None
    for line in log.splitlines():
        if "\x1f" in line:
            if cur:
                commits.append(cur)
            h, s = line.split("\x1f", 1)
            cur = (h, s, [])
        elif cur is not None and line.strip():
            cur[2].append(line.strip())
    if cur:
        commits.append(cur)
    out["counts"]["commits_scanned"] = len(commits)
    for h, subj, files in commits:
        if out["counts"]["kept"] >= max_tasks:
            break
        if not FIX_RE.search(subj):
            continue
        src = [f for f in files if f.endswith(".py") and not TEST_PATH_RE.search(f)]
        if not src:
            continue  # docs-only / test-only commits are not tasks
        r = sh(["git", "show", "--format=", h, "--"] + src, cwd=dest)
        if r.returncode != 0 or not r.stdout.strip():
            continue
        parent = sh(["git", "rev-parse", h + "^"], cwd=dest).stdout.strip()
        if not parent:
            continue
        out["counts"]["kept"] += 1
        out["mined_tasks"].append({
            "commit": h[:12], "parent": parent[:12], "subject": subj[:160],
            "source_files": src[:8],
            "grader": f"python -m pytest {test_dirs[0]} -q  (at fix commit, unedited)",
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", action="append", default=None, help="owner/name slug (repeatable)")
    ap.add_argument("--max", type=int, default=50)
    ap.add_argument("--manifest-only", action="store_true")
    args = ap.parse_args()

    repos = args.repo or STARTER_REPOS
    manifest = {"schema": "MINED_REAL_BUG_TASKS_V1",
                "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "construction": "task = repo@parent(fix); issue = commit subject; "
                                "gold = source-only diff; grader = repo's own tests at fix commit",
                "provenance": "mined_github",
                "repos": []}
    if not args.manifest_only:
        WORK.mkdir(parents=True, exist_ok=True)
        for slug in repos:
            print(f"mining {slug} ...", file=sys.stderr)
            try:
                m = mine(slug, args.max)
            except subprocess.TimeoutExpired:
                m = {"repo": slug, "error": "timeout"}
            manifest["repos"].append(m)
            print(f"  kept {m['counts'].get('kept', 0)} / scanned "
                  f"{m['counts'].get('commits_scanned', 0)}"
                  + (f"  ({m['error']})" if m.get("error") else ""), file=sys.stderr)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=1))
    total = sum(r["counts"].get("kept", 0) for r in manifest["repos"])
    untouched = sum(r["counts"].get("kept", 0) for r in manifest["repos"] if not r.get("touched"))
    print(json.dumps({"manifest": str(MANIFEST.relative_to(ROOT)),
                      "total_mined_tasks": total, "untouched_repo_tasks": untouched,
                      "per_repo": {r["repo"]: r["counts"].get("kept", 0)
                                   for r in manifest["repos"]}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
