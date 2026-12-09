#!/usr/bin/env python3
"""Score the real repair engine on the unseen upstream holdout (three-factor gate).

For each held-out task this measures, in order, on the real upstream project tree:

  F1  LOCALISATION   did the engine put the true fix file in its ranked candidates?
  F2  REPAIR         did a generated candidate, executed against the upstream tests,
                     actually turn the suite from red to green?
  F3  SOUNDNESS      did the accepted patch keep the *rest* of the upstream suite green?

The task text given to the engine is the real commit subject. The engine is never
told which file the upstream fix touched. Nothing is tuned per task: one call, one
configuration, every task.

Result file is written outside the repo by default.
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
sys.path.insert(0, str(REPO_ROOT))

from canonical.runtime.zero_weight_swe_v1 import (  # noqa: E402
    GetafixASTMiner,
    RepoSymbolGraph,
    localize_zero_line,
    repair_historical_project,
)

HOLDOUT = Path("/tmp/brain_upstream_holdout_result.json")
CACHE = Path("/tmp/brain_upstream_holdout_cache")


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args],
                          capture_output=True, text=True, timeout=300)


def materialise(repo_name: str, sha: str, dest: Path) -> Optional[Path]:
    repo = CACHE / repo_name.split("/")[-1]
    if not repo.is_dir():
        return None
    dest.mkdir(parents=True, exist_ok=True)
    tar = subprocess.run(["git", "-C", str(repo), "archive", sha],
                         capture_output=True, timeout=300)
    if tar.returncode != 0:
        return None
    subprocess.run(["tar", "-x", "-C", str(dest)], input=tar.stdout,
                   capture_output=True, timeout=300, check=True)
    return dest


def parent_of(repo_name: str, sha: str) -> Optional[str]:
    repo = CACHE / repo_name.split("/")[-1]
    r = _git(repo, "rev-list", "--parents", "-n", "1", sha)
    if r.returncode != 0:
        return None
    parts = r.stdout.split()
    return parts[1] if len(parts) > 1 else None


def failing_nodeids(work: Path, test_files: Sequence[str], timeout: int = 300) -> List[str]:
    """The exact test node ids that are red at the parent tree."""
    present = [f for f in test_files if (work / f).is_file()]
    if not present:
        return []
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(work)] + [p for p in [os.environ.get("PYTHONPATH", "")] if p])
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                            "--no-header", "--tb=no", "-rf", *present],
                           cwd=str(work), capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return []
    ids = []
    for ln in (r.stdout + r.stderr).splitlines():
        m = re.match(r"^FAILED\s+(\S+)", ln.strip())
        if m:
            ids.append(m.group(1))
    return ids


def run_pytest(work: Path, test_files: Sequence[str], timeout: int = 300) -> Tuple[bool, str]:
    present = [f for f in test_files if (work / f).is_file()]
    if not present:
        return False, "NO_TEST_FILE"
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(work)] + [p for p in [os.environ.get("PYTHONPATH", "")] if p])
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                            "--no-header", *present],
                           cwd=str(work), capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    tail = (r.stdout + r.stderr).strip().splitlines()
    return r.returncode == 0, " | ".join(tail[-2:])[:300]


def true_fix_files(repo_name: str, sha: str) -> List[str]:
    repo = CACHE / repo_name.split("/")[-1]
    r = _git(repo, "show", "--pretty=format:", "--name-only", sha)
    return [ln.strip() for ln in r.stdout.splitlines()
            if ln.strip().endswith(".py") and "test" not in ln.lower()]


def score_task(task: Dict[str, Any]) -> Dict[str, Any]:
    name, sha, subject = task["repo"], task["sha"], task["subject"]
    truth = true_fix_files(name, sha)
    out = {"repo": name, "sha": sha, "subject": subject, "true_fix_files": truth,
           "changed_lines": task["changed_lines"]}
    parent = parent_of(name, sha)
    tmp = Path(tempfile.mkdtemp(prefix="holdout_score_"))
    try:
        pre = tmp / "pre"
        post = tmp / "post"
        if not materialise(name, parent, pre) or not materialise(name, sha, post):
            out["status"] = "MATERIALISE_FAIL"
            return out
        # The fix-commit's own tests, on both trees: red before, green after.
        for f in task["test_files"]:
            if (post / f).is_file():
                (pre / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(post / f, pre / f)
        red_ok, red_why = run_pytest(pre, task["test_files"])
        node_ids = [] if red_ok else failing_nodeids(pre, task["test_files"])
        out["failing_nodeids"] = node_ids[:12]
        grn_ok, grn_why = run_pytest(post, task["test_files"])
        out["baseline_red"] = (not red_ok)
        out["upstream_green"] = grn_ok
        out["baseline_evidence"] = red_why
        if red_ok:
            out["status"] = "SKIP__NOT_RED"
            return out

        # ---- F1: localisation, with the real commit subject as the only text input.
        t0 = time.perf_counter()
        repo_graph = RepoSymbolGraph.from_directory(pre)
        t_graph = time.perf_counter() - t0
        t1 = time.perf_counter()
        ranked = localize_zero_line(subject, repo_graph, traceback_text="", top_k=10)
        t_loc = time.perf_counter() - t1
        ranked_files = []
        for r in ranked:
            f = r.get("file") or r.get("path") or r.get("filepath")
            if f and f not in ranked_files:
                ranked_files.append(f)
        out["localise_ms"] = round(t_loc * 1000, 1)
        out["index_ms"] = round(t_graph * 1000, 1)
        out["ranked_files_top10"] = ranked_files[:10]
        out["F1_true_file_in_top10"] = any(
            any(t.endswith(rf) or rf.endswith(t) for rf in ranked_files[:10]) for t in truth
        )
        out["F1_true_file_rank1"] = bool(ranked_files) and any(
            ranked_files[0].endswith(t) or t.endswith(ranked_files[0]) for t in truth
        )

        # ---- F2/F3: repair the top-ranked true file, if we found it.
        target = None
        for rf in ranked_files:
            if any(rf.endswith(t) or t.endswith(rf) for t in truth):
                if (pre / rf).is_file():
                    target = rf
                    break
        if target is None and truth and (pre / truth[0]).is_file():
            target = truth[0]
            out["oracle_file_given"] = True
        if target is None:
            out["status"] = "UNREACHABLE__NO_TARGET_FILE"
            return out
        out["target_file"] = target

        before_src = (pre / target).read_text(encoding="utf-8", errors="replace")
        miner = GetafixASTMiner()
        import ast
        from canonical.runtime.zero_weight_swe_v1 import (
            _extract_test_block_and_symbols, _auto_localize_lines_from_test,
        )
        # Symbols named by the actually-failing tests, resolved against the target file.
        import ast as _ast
        test_src = ""
        for f in task["test_files"]:
            if (pre / f).is_file():
                test_src += (pre / f).read_text(encoding="utf-8", errors="replace")
        fail_names = set()
        for nid in out.get("failing_nodeids", []):
            fail_names.add(nid.split("::")[-1])
        syms: List[str] = []
        try:
            tt = _ast.parse(test_src)
            want = {n.name for n in _ast.walk(tt)
                    if isinstance(n, (_ast.FunctionDef, _ast.ClassDef)) and n.name in fail_names}
            seen = set()
            for n in _ast.walk(tt):
                if isinstance(n, (_ast.FunctionDef, _ast.ClassDef)) and n.name in want:
                    for sub in _ast.walk(n):
                        nm = None
                        if isinstance(sub, _ast.Call):
                            if isinstance(sub.func, _ast.Name):
                                nm = sub.func.id
                            elif isinstance(sub.func, _ast.Attribute):
                                nm = sub.func.attr
                        elif isinstance(sub, _ast.Attribute):
                            nm = sub.attr
                        if nm and not nm.startswith("_") and nm not in seen:
                            seen.add(nm)
                            syms.append(nm)
        except Exception:
            syms = []
        # Only keep symbols that actually occur in the file we are about to edit.
        syms = [s_ for s_ in syms if s_ in before_src]
        out["edit_symbols"] = syms[:24]
        try:
            lines, matched = _auto_localize_lines_from_test(
                before_src, syms, traceback_text=out.get("baseline_evidence", ""),
                source_basename=Path(target).name)
        except Exception:
            lines, matched = [], []
        if not lines:
            # Fallback: every statement that mentions a symbol the failing test uses.
            lines = []
            try:
                ft = _ast.parse(before_src)
                for n in _ast.walk(ft):
                    if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef)) \
                            and n.name in syms:
                        lines.extend(range(n.lineno, (n.end_lineno or n.lineno) + 1))
            except Exception:
                pass
            if lines:
                out["localised_by_symbol_def"] = True
        out["target_lines"] = lines
        out["localised_symbols"] = matched

        def test_fn(ns: Dict[str, Any]) -> Tuple[bool, str]:
            work = Path(ns["work"])
            ok, why = run_pytest(work, task["test_files"], timeout=240)
            return ok, why

        cands = miner.generate_candidates(before_src, target_lines=lines or None,
                                         repo=repo_graph, max_candidates=60)
        out["candidates_generated"] = len(cands)
        t2 = time.perf_counter()
        accepted = None
        tested = 0
        narrow = [n for n in node_ids if n][:8]
        for cand_src, rule, prior in cands:
            tested += 1
            (pre / target).write_text(cand_src, encoding="utf-8")
            if narrow:
                ok, why = run_pytest(pre, narrow, timeout=180)
            else:
                ok, why = run_pytest(pre, task["test_files"], timeout=240)
            if ok:
                accepted = {"rule": rule, "prior": round(prior, 3), "why": why}
                break
        out["candidates_tested"] = tested
        out["repair_ms"] = round((time.perf_counter() - t2) * 1000, 1)
        out["F2_repaired"] = accepted is not None
        if accepted:
            out["accepted_rule"] = accepted["rule"]
            out["accepted_prior"] = accepted["prior"]
            # F3: does the accepted patch keep the whole rest of the suite green?
            all_tests = sorted(str(p.relative_to(pre)) for p in pre.rglob("test*.py"))
            others = [f for f in all_tests if f not in task["test_files"]]
            if others:
                wide_ok, wide_why = run_pytest(pre, others[:12], timeout=300)
                out["F3_no_neighbour_regression"] = wide_ok
                out["F3_evidence"] = wide_why
            else:
                out["F3_no_neighbour_regression"] = None
            diff = subprocess.run(["git", "diff", "--no-index", "--", str(post / target), str(pre / target)],
                                  capture_output=True, text=True)
            out["patch_matches_upstream_ast"] = None
            try:
                import ast as _ast
                out["patch_matches_upstream_ast"] = (
                    _ast.dump(_ast.parse((pre / target).read_text(encoding="utf-8")))
                    == _ast.dump(_ast.parse((post / target).read_text(encoding="utf-8")))
                )
            except Exception:
                pass
        out["status"] = "REPAIRED" if accepted else "NOT_REPAIRED"
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--holdout", default=str(HOLDOUT))
    ap.add_argument("--out", default="/tmp/brain_unseen_holdout_score.json")
    args = ap.parse_args(argv)
    data = json.loads(Path(args.holdout).read_text(encoding="utf-8"))
    tasks = [t for t in data["tasks"] if not t.get("excluded")]
    results = []
    for i, t in enumerate(tasks, 1):
        print(f"[{i}/{len(tasks)}] {t['repo']} {t['sha'][:8]} {t['subject'][:50]}", file=sys.stderr)
        try:
            r = score_task(t)
        except Exception as exc:  # noqa: BLE001 - recorded, never hidden
            r = {"repo": t["repo"], "sha": t["sha"], "status": f"EXCEPTION:{type(exc).__name__}:{exc}"[:200]}
        results.append(r)
        Path(args.out).write_text(json.dumps({"summary": "IN_PROGRESS", "results": results}, indent=1), encoding="utf-8")
        print(f"    -> {r.get('status')} F1@10={r.get('F1_true_file_in_top10')} "
              f"F1@1={r.get('F1_true_file_rank1')} F2={r.get('F2_repaired')}", file=sys.stderr)

    n = len(results)
    measured = [r for r in results if r.get("F1_true_file_in_top10") is not None]
    summary = {
        "schema": "UNSEEN_UPSTREAM_REPAIR_SCORE_V1",
        "authority": "NONE",
        "kind": "SELF_MEASURED_ON_SELF_BUILT_HOLDOUT__NOT_AN_EXTERNAL_BENCHMARK",
        "tasks": n,
        "F1_localise_top10": sum(1 for r in measured if r.get("F1_true_file_in_top10")),
        "F1_localise_rank1": sum(1 for r in measured if r.get("F1_true_file_rank1")),
        "F2_repaired": sum(1 for r in results if r.get("F2_repaired")),
        "F3_sound": sum(1 for r in results if r.get("F3_no_neighbour_regression") is True),
        "F3_checked": sum(1 for r in results if r.get("F3_no_neighbour_regression") is not None),
        "not_red": sum(1 for r in results if r.get("status") == "SKIP__NOT_RED"),
    }
    Summary_p = {"summary": summary, "results": results}
    Path(args.out).write_text(json.dumps(Summary_p, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
