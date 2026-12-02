#!/usr/bin/env python3
"""Does a fired skill actually FIX the next bug? Test-graded cross-commit transfer.

`one_or_two_witness_generalization_probe_v1.py` measures SHAPE: whether a morphism
lifted from one verified fix fires on another commit's source. That tool's own
docstring warns: "a rewrite that applies is not a rewrite that is correct". The
2026-12-02 re-run of that probe measured 3 of 6 cross-commit applications firing
on real click/werkzeug commits -- and nobody has ever measured whether any fired
application is CORRECT against the target's own tests.

This tool supplies exactly that number, with the least machinery that can be
fooled:

  1. lift the witness morphism from the witness commit's parent tree,
  2. create a worktree of the TARGET at its parent commit (the bug state),
  3. take the target commit's own test files (its FAIL_TO_PASS surface) and run
     them unpatched -- they must fail, or the target does not exercise a bug,
  4. apply the morphism to the target's changed source file,
  5. run the same tests patched:
       TRANSFER_VERIFIED  every previously-failing test now passes, no new failure
       TRANSFER_PARTIAL   failures strictly decreased but some remain
       NO_EFFECT          identical results with and without the patch
       REGRESSION         the patch introduced a new failing test
       REFREE_BLOCKED     the test run could not start (missing import/dep), named

Nothing here reads the target's fixed source: the patched file the morphism
produces is graded only by tests that already existed in the target commit.
Zero model calls, zero parameters, zero network at grade time (the corpus clone
is the only egress and it is the corpus, not an answer).

Usage:
  python3 canonical/tools/transfer_correctness_probe_v1.py \
      --repos-dir /tmp/corpus \
      --witness click@05f6fd0df --witness click@c53d3732b --witness werkzeug@051fd6635 \
      --target werkzeug@884437aef --target click@fc518e412 \
      --pytest /tmp/measure_venv/bin/python \
      --json-out canonical/Immediate_Results/transfer_correctness_probe_20261202_v1.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Mapping, Sequence

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SCHEMA = "BRAIN_TRANSFER_CORRECTNESS_PROBE_V1"
AUTHORITY = "NONE__PRODUCER_RUN_SANDBOX"


def _git(repo: pathlib.Path, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], text=True,
                          capture_output=True, timeout=timeout)


def changed_source(repo: pathlib.Path, sha: str) -> tuple[str, str, str]:
    """(path, parent_source, commit_source) for the first non-test .py file touched."""
    files = [f for f in _git(repo, "diff", "--name-only", f"{sha}^", sha).stdout.split("\n")
             if f and not f.startswith("tests/") and f.endswith(".py")]
    if not files:
        return "", "", ""
    path = files[0]
    before = _git(repo, "show", f"{sha}^:{path}")
    after = _git(repo, "show", f"{sha}:{path}")
    return path, (before.stdout or ""), (after.stdout or "")


def target_test_files(repo: pathlib.Path, sha: str) -> list[str]:
    out = _git(repo, "diff", "--name-only", f"{sha}^", sha).stdout.split("\n")
    return [f for f in out if f and f.startswith("tests/") and f.endswith(".py")]


def _run_pytest(pytest_py: str, worktree: pathlib.Path, src_dir: str,
                test_files: Sequence[str]) -> dict[str, Any]:
    env = dict(__import__("os").environ)
    env["PYTHONPATH"] = str(worktree / src_dir) if src_dir else str(worktree)
    try:
        proc = subprocess.run(
            [pytest_py, "-m", "pytest", "-q", "--no-header", "--tb=no", *test_files],
            cwd=str(worktree), env=env, text=True, capture_output=True, timeout=300,
        )
    except subprocess.TimeoutExpired:
        return {"status": "REFREE_BLOCKED__TIMEOUT", "failed": None, "passed": None,
                "detail": "pytest timeout"}
    tail = (proc.stdout or "").strip().splitlines()
    summary = tail[-1] if tail else ""
    if proc.returncode not in (0, 1):
        return {"status": "REFREE_BLOCKED", "failed": None, "passed": None,
                "detail": summary or f"rc={proc.returncode}"}
    failed = summary.count(" failed") if " failed" in summary else 0
    # parse "N failed, M passed" style summary honestly
    import re
    m_fail = re.search(r"(\d+) failed", summary)
    m_pass = re.search(r"(\d+) passed", summary)
    m_err = re.search(r"(\d+) error", summary)
    if m_err:
        return {"status": "REFREE_BLOCKED", "failed": None, "passed": None,
                "detail": summary}
    return {
        "status": "RAN",
        "failed": int(m_fail.group(1)) if m_fail else 0,
        "passed": int(m_pass.group(1)) if m_pass else 0,
        "detail": summary,
    }


def grade_pair(pytest_py: str, repos_dir: pathlib.Path, witness: Mapping[str, str],
               target: Mapping[str, str]) -> dict[str, Any]:
    from canonical.swe_kernel import epistemic_admission_and_self_play_v1 as EASP

    wrepo = repos_dir / witness["repo"]
    trepo = repos_dir / target["repo"]
    rec: dict[str, Any] = {
        "witness": f"{witness['repo']}@{witness['sha'][:9]}",
        "target": f"{target['repo']}@{target['sha'][:9]}",
    }

    # 1. lift
    wpath, wbefore, wafter = changed_source(wrepo, witness["sha"])
    if not wbefore or not wafter:
        rec["outcome"] = "WITNESS_UNREADABLE"
        return rec
    morph = EASP.lift_python_subtree_morphism(wbefore, wafter)
    if morph is None:
        rec["outcome"] = "WITNESS_LIFT_NONE"
        return rec
    rec["witness_file"] = wpath
    rec["morph_before"] = list(morph.before_stmts_pattern)
    rec["morph_after"] = list(morph.after_stmts_template)

    # 2. target worktree at parent (the bug state)
    tpath, tbefore, _tafter = changed_source(trepo, target["sha"])
    if not tbefore:
        rec["outcome"] = "TARGET_SOURCE_UNREADABLE"
        return rec
    rec["target_file"] = tpath
    test_files = target_test_files(trepo, target["sha"])
    if not test_files:
        rec["outcome"] = "TARGET_HAS_NO_TEST_FILES"
        return rec
    rec["target_test_files"] = test_files

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="xfer_"))
    wt = tmp / "wt"
    try:
        add = _git(trepo, "worktree", "add", "--detach", str(wt), f"{target['sha']}^")
        if add.returncode != 0:
            rec["outcome"] = "WORKTREE_FAILED"
            rec["detail"] = add.stderr.strip()[:200]
            return rec
        src_dir = "src" if (wt / "src").is_dir() else ""

        # 2b. bring in the target commit's OWN test files (test patch, SWE-bench
        # style): the worktree sits at sha^, the tests come from sha. The source
        # under test stays at the parent -- that is the bug state being graded.
        co = _git(wt, "checkout", target["sha"], "--", *test_files)
        if co.returncode != 0:
            rec["outcome"] = "TEST_CHECKOUT_FAILED"
            rec["detail"] = co.stderr.strip()[:200]
            return rec

        # 3. unpatched F2P confirmation
        unpatched = _run_pytest(pytest_py, wt, src_dir, test_files)
        rec["unpatched"] = unpatched
        if unpatched["status"] != "RAN":
            rec["outcome"] = "REFREE_BLOCKED_UNPATCHED"
            return rec
        if (unpatched["failed"] or 0) == 0:
            rec["outcome"] = "TARGET_TESTS_DO_NOT_EXERCISE_BUG"
            return rec

        # 4. apply the morphism to the target's parent source
        patched = EASP.apply_subtree_morphism_to_python(morph, tbefore, apply_all=True)
        if not patched or patched == tbefore:
            rec["outcome"] = "NOT_FIRED_ON_TARGET"
            return rec
        target_path = wt / tpath
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(patched, encoding="utf-8")
        rec["patch_applied_to"] = tpath
        rec["patch_bytes_delta"] = len(patched) - len(tbefore)

        # 5. graded re-run
        patched_run = _run_pytest(pytest_py, wt, src_dir, test_files)
        rec["patched"] = patched_run
        if patched_run["status"] != "RAN":
            rec["outcome"] = "REFREE_BLOCKED_PATCHED"
            return rec
        uf, pf = unpatched["failed"] or 0, patched_run["failed"] or 0
        up, pp = unpatched["passed"] or 0, patched_run["passed"] or 0
        if pf == 0 and up <= pp:
            rec["outcome"] = "TRANSFER_VERIFIED"
        elif pf < uf:
            rec["outcome"] = "TRANSFER_PARTIAL"
        elif pf == uf and pp == up:
            rec["outcome"] = "NO_EFFECT"
        else:
            rec["outcome"] = "REGRESSION"
        return rec
    finally:
        _git(trepo, "worktree", "remove", "--force", str(wt))
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos-dir", default="/tmp/corpus")
    ap.add_argument("--witness", action="append", default=[], required=True)
    ap.add_argument("--target", action="append", default=[], required=True)
    ap.add_argument("--pytest", default=sys.executable,
                    help="python interpreter that has pytest installed (run as -m pytest)")
    ap.add_argument("--json-out", default=None)
    ns = ap.parse_args(argv)

    def parse(spec: str) -> dict[str, str]:
        repo, _, sha = spec.partition("@")
        return {"repo": repo, "sha": sha}

    witnesses = [parse(w) for w in ns.witness]
    targets = [parse(t) for t in ns.target]

    results = []
    for w in witnesses:
        for t in targets:
            results.append(grade_pair(ns.pytest, pathlib.Path(ns.repos_dir), w, t))

    tally: dict[str, int] = {}
    for r in results:
        tally[r["outcome"]] = tally.get(r["outcome"], 0) + 1
    verified = tally.get("TRANSFER_VERIFIED", 0)
    payload = {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "date_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc
                                                        ).isoformat(timespec="seconds"),
        "question": "does a skill lifted from one verified fix, applied to a DIFFERENT "
                    "commit's bug state, pass that commit's own tests?",
        "pairs": results,
        "tally": tally,
        "headline": (
            f"{verified} of {len(results)} cross-commit applications are test-verified "
            f"transfers" if results else "no pairs"
        ),
        "cost": {"model_calls": 0, "parameters_written_to_weights": 0, "cost_usd": 0.0},
        "honest_limits": [
            "A verified transfer on a small sample is existence, not a rate.",
            "Producer-run sandbox; no independent identity has re-run this.",
            "Firing without verification (NOT_FIRED / NO_EFFECT rows) is recorded, not hidden.",
        ],
    }
    text = json.dumps(payload, indent=1, sort_keys=True) + "\n"
    if ns.json_out:
        p = pathlib.Path(ns.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    else:
        print(text)
    print("TALLY:", json.dumps(tally, sort_keys=True))
    for r in results:
        print(f"  {r['witness']} -> {r['target']}: {r['outcome']}"
              + (f"  unpatched_failed={r.get('unpatched', {}).get('failed')}"
                 f" patched_failed={r.get('patched', {}).get('failed')}"
                 if "unpatched" in r else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())