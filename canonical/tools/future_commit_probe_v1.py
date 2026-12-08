#!/usr/bin/env python3
"""Chronological-firewall probe: score the runtime on commits that did not exist when it was frozen.

Why this exists
---------------
Every existing receipt in this repository is vulnerable to three failures at once:
contamination (the lines were read during design), staleness (the number was computed
months ago), and design-to-the-test (the corpus was chosen because we pass it).

A commit authored *after* a freeze timestamp cannot be any of those. It cannot be
memorised, it cannot be stale, and nobody chose it. Re-run this probe an hour later and
the denominator has grown on its own.

What it measures (and does not)
-------------------------------
It measures one honest, narrow quantity: **exact-normalised-AST candidate recall** of a
real, unseen, single-line human fix. That is a *lower bound* on repair capability, not a
repair rate: a real repair may be functionally equivalent without being textually equal,
and the runtime has an execution oracle that this probe deliberately does not use.

Do not report this number as a benchmark score. Report it as `future_commit_recall`,
with the freeze date, the SHAs, and the probe time attached.

Usage
-----
    python3 canonical/tools/future_commit_probe_v1.py --repo /tmp/mi --since 2026-11-01
    python3 canonical/tools/future_commit_probe_v1.py --repo /tmp/mi --since 2026-11-01 \
        --out canonical/corpus/future_commit_probe_20261208_V1.json
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

_HUNK = re.compile(r"^@@")
_MINUS = re.compile(r"^-(?!-)(.*)$")
_PLUS = re.compile(r"^\+(?!\+)(.*)$")
_SKIP_DIRS = ("test", "tests/", "testing/", "docs/", "doc/", "examples/", "benchmarks/")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, check=False,
    ).stdout


def _is_code(line: str) -> bool:
    s = line.strip()
    if not s or s.startswith("#"):
        return False
    # A bare docstring fragment or a continuation line is not a standalone edit.
    return s not in {"```", '"""', "'''"}


def single_line_hunks(repo: Path, sha: str) -> List[Tuple[str, str, str]]:
    """Return (path, old_line, new_line) for hunks that are exactly one line -> one line."""
    diff = _git(repo, "show", "--unified=0", "--format=", "--no-color", sha, "--", "*.py")
    out: List[Tuple[str, str, str]] = []
    path = ""
    minus: List[str] = []
    plus: List[str] = []
    in_hunk = False

    def flush() -> None:
        nonlocal minus, plus
        if len(minus) == 1 and len(plus) == 1:
            o, n = minus[0], plus[0]
            if _is_code(o) and _is_code(n) and o.strip() != n.strip():
                out.append((path, o.strip(), n.strip()))
        minus, plus = [], []

    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            p = raw[4:].strip()
            path = p[2:] if p.startswith("b/") else p
            continue
        if _HUNK.match(raw):
            flush()
            in_hunk = True
            continue
        if not in_hunk:
            continue
        m = _MINUS.match(raw)
        if m:
            minus.append(m.group(1))
            continue
        p2 = _PLUS.match(raw)
        if p2:
            plus.append(p2.group(1))
            continue
        if raw.startswith(" "):
            flush()
    flush()
    return out


def probe(repo: Path, since: str, limit: int, max_candidates: int) -> Dict[str, Any]:
    from canonical.runtime._zw_eval_harness import _wrap_single_line_for_ast
    from canonical.runtime._zw_swe_terminal_ui import generate_structural_ast_candidates

    log = _git(repo, "log", f"--since={since}", "--format=%H\t%ci\t%s", "-n", str(limit), "--", "*.py")
    commits = [ln.split("\t", 2) for ln in log.splitlines() if ln.strip()]
    tasks: List[Dict[str, Any]] = []
    seen: set[Tuple[str, str]] = set()
    for sha, when, subject in commits:
        for path, old, new in single_line_hunks(repo, sha):
            if any(d in path for d in _SKIP_DIRS):
                continue
            key = (old, new)
            if key in seen:
                continue
            seen.add(key)
            tasks.append({"sha": sha, "date": when, "subject": subject, "path": path,
                          "old": old, "new": new})

    t0 = time.perf_counter()
    parseable = hits = 0
    matched: List[Dict[str, str]] = []
    for t in tasks:
        wo = _wrap_single_line_for_ast(t["old"])
        wn = _wrap_single_line_for_ast(t["new"])
        try:
            target = ast.unparse(ast.parse(wn)).strip()
            ast.parse(wo)
            parseable += 1
        except SyntaxError:
            continue
        if ast.unparse(ast.parse(wo)).strip() == target:
            continue
        for op_k, _kind, _score, csrc in generate_structural_ast_candidates(
            wo, (), max_candidates=max_candidates
        ):
            try:
                if ast.unparse(ast.parse(csrc)).strip() == target:
                    hits += 1
                    matched.append({"sha": t["sha"][:12], "repo": repo.name, "op": op_k,
                                    "old": t["old"][:90], "new": t["new"][:90]})
                    break
            except SyntaxError:
                continue
    n = len(tasks)
    return {
        "repo": repo.name,
        "head": _git(repo, "rev-parse", "HEAD").strip()[:12],
        "since": since,
        "commits_scanned": len(commits),
        "total": n,
        "parseable": parseable,
        "exact_ast_hits": hits,
        "rate_all": round(hits / n, 4) if n else None,
        "rate_parseable": round(hits / parseable, 4) if parseable else None,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "matched": matched,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", action="append", required=True, help="local clone(s) to probe")
    ap.add_argument("--since", required=True, help="ISO date; must be after the runtime freeze")
    ap.add_argument("--limit", type=int, default=80, help="commits per repo")
    ap.add_argument("--max-candidates", type=int, default=400)
    ap.add_argument("--out", default=None)
    ap.add_argument("--gate", action="store_true",
                    help="compare the lower bound with the December-2026 frontier and print the "
                         "multiplier the plan must supply; refuses to certify anything else")
    args = ap.parse_args(argv)

    repos = [Path(p) for p in args.repo]
    rows = [probe(r, args.since, args.limit, args.max_candidates) for r in repos]
    tot = sum(r["total"] for r in rows)
    hit = sum(r["exact_ast_hits"] for r in rows)
    summary = {
        "schema": "FUTURE_COMMIT_PROBE_V1",
        "measured_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "since": args.since,
        "max_candidates": args.max_candidates,
        "metric": "exact_normalised_ast_candidate_recall (lower bound on repair, NOT a benchmark score)",
        "external_official": False,
        "neural_weights": 0,
        "spend_usd": 0.0,
        "repos": rows,
        "aggregate": {
            "tasks": tot,
            "exact_ast_hits": hit,
            "rate_all": round(hit / tot, 4) if tot else None,
        },
    }
    text = json.dumps(summary, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    if args.gate:
        rate = summary["aggregate"]["rate_all"]
        # Frontier constants are the *verified / bash-only* figures, not vendor self-reports.
        frontier = {
            "swe_bench_verified_mini_bash_agent": (0.768, "swebench.com mini-SWE-agent, Opus 4.5, 2026-02"),
            "swe_bench_verified_official_best": (0.792, "swebench.com data file, 2026-02-26"),
        }
        print("\n=== GATE (refuses to certify) ===")
        if not rate:
            print("REFUSED: no tasks measured; nothing to compare.")
        else:
            for name, (target, src) in frontier.items():
                print(f"{name}: measured lower bound {rate:.4f} vs {target:.3f} "
                      f"({src}) -> plan must supply >= {target / max(rate, 1e-9):.1f}x")
            print("NOT CERTIFIED: exact-AST recall is a lower bound and uses no execution oracle.")
            print("Certify only with a red-test -> green-test rate on the same future commits.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
