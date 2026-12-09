#!/usr/bin/env python3
"""Compare the two repair stacks on the same unseen upstream holdout.

STACK A  canonical/runtime/zero_weight_swe_v1.repair_historical_project
STACK B  canonical/swe_kernel/canonical_swe_spine_v1.solve_swe_repo_native_multifile

The holdout is the one built by `upstream_holdout_v1.py`: real public commits whose
own added tests are red before and green after. Task text is the real commit subject,
failing test node ids are given (a real bug report names the failing test), and the
patch is accepted only if the upstream suite goes green.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

CACHE = Path("/tmp/brain_upstream_holdout_cache")
HOLDOUT = Path("/tmp/brain_upstream_holdout_result.json")


def _git(repo: Path, *a: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, timeout=300)


def materialise(repo_name: str, sha: str, dest: Path) -> bool:
    repo = CACHE / repo_name.split("/")[-1]
    if not repo.is_dir():
        return False
    dest.mkdir(parents=True, exist_ok=True)
    tar = subprocess.run(["git", "-C", str(repo), "archive", sha], capture_output=True, timeout=300)
    if tar.returncode != 0:
        return False
    subprocess.run(["tar", "-x", "-C", str(dest)], input=tar.stdout, capture_output=True, check=True)
    return True


def parent_of(repo_name: str, sha: str) -> Optional[str]:
    r = _git(CACHE / repo_name.split("/")[-1], "rev-list", "--parents", "-n", "1", sha)
    parts = r.stdout.split()
    return parts[1] if len(parts) > 1 else None


def run_pytest(work: Path, targets: Sequence[str], timeout: int = 300):
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(work)] + [p for p in [os.environ.get("PYTHONPATH", "")] if p])
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                            "--no-header", *targets], cwd=str(work), capture_output=True,
                           text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    tail = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0, " | ".join(tail[-2:])[:300]


def score_stack_b(task: Dict[str, Any], timeout_s: float = 90.0) -> Dict[str, Any]:
    from canonical.swe_kernel.canonical_swe_spine_v1 import solve_swe_repo_native_multifile

    name, sha, subject = task["repo"], task["sha"], task["subject"]
    out: Dict[str, Any] = {"repo": name, "sha": sha, "subject": subject, "stack": "B:canonical_swe_spine"}
    parent = parent_of(name, sha)
    tmp = Path(tempfile.mkdtemp(prefix="stackb_"))
    try:
        pre = tmp / "pre"
        if not materialise(name, parent, pre):
            out["status"] = "MATERIALISE_FAIL"
            return out
        # fix-commit tests in place, so the failing tests are the real ones
        post = tmp / "post"
        materialise(name, sha, post)
        for f in task["test_files"]:
            if (post / f).is_file():
                (pre / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(post / f, pre / f)
        # failing node ids at the parent tree
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join([str(pre)] + [p for p in [os.environ.get("PYTHONPATH", "")] if p])
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                            "--no-header", "--tb=no", "-rf", *task["test_files"]],
                           cwd=str(pre), capture_output=True, text=True, timeout=300, env=env)
        ids = [ln.strip().split()[1] for ln in (r.stdout + r.stderr).splitlines()
               if ln.strip().startswith("FAILED ")]
        out["failing_nodeids"] = ids[:10]
        if not ids:
            out["status"] = "SKIP__NOT_RED"
            return out
        out["baseline_red"] = True
        t0 = time.perf_counter()
        try:
            res = solve_swe_repo_native_multifile(
                pre, test_targets=tuple(ids[:8]), candidate_files=tuple(task["src_files"]),
                learn_verified=True, mine_git_history=False, timeout_s=timeout_s,
            )
        except Exception as exc:  # noqa: BLE001
            out["status"] = f"EXCEPTION:{type(exc).__name__}:{exc}"[:220]
            return out
        out["elapsed_s"] = round(time.perf_counter() - t0, 2)
        for k in ("status", "verdict", "resolved", "patch", "learned_skill_id",
                  "mechanism", "reason", "changed_files", "stage", "selected_suite_pass"):
            if isinstance(res, dict) and k in res:
                v = res[k]
                out[k] = (str(v)[:400] if not isinstance(v, (int, float, bool, type(None))) else v)
        # independent oracle: apply whatever it left behind, then run the real suite
        ok, why = run_pytest(pre, task["test_files"], timeout=300)
        out["independent_suite_green"] = ok
        out["independent_evidence"] = why
        out["status"] = "REPAIRED" if ok else out.get("status", "NOT_REPAIRED")
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout", default=str(HOLDOUT))
    ap.add_argument("--out", default="/tmp/brain_stack_b_score.json")
    ap.add_argument("--timeout", type=float, default=90.0)
    ap.add_argument("--only", default="", help="substring filter on repo or sha")
    args = ap.parse_args(argv)
    data = json.loads(Path(args.holdout).read_text(encoding="utf-8"))
    tasks = [t for t in data["tasks"] if not t.get("excluded")]
    if args.only:
        tasks = [t for t in tasks if args.only in t["repo"] or args.only in t["sha"]]
    rows = []
    for i, t in enumerate(tasks, 1):
        print(f"[{i}/{len(tasks)}] {t['repo']} {t['sha'][:8]}", file=sys.stderr, flush=True)
        try:
            r = score_stack_b(t, timeout_s=args.timeout)
        except Exception as exc:  # noqa: BLE001
            r = {"repo": t["repo"], "sha": t["sha"][:8], "status": f"OUTER_EXCEPTION:{exc}"[:200]}
        rows.append(r)
        Path(args.out).write_text(json.dumps(rows, indent=1), encoding="utf-8")
        print(f"    -> {r.get('status')}  green={r.get('independent_suite_green')} "
              f"t={r.get('elapsed_s')}", file=sys.stderr, flush=True)
    print(json.dumps({
        "tasks": len(rows),
        "repaired": sum(1 for r in rows if r.get("status") == "REPAIRED"),
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
