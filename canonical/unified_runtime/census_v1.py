#!/usr/bin/env python3
"""Execution census: how many of the tree's entrypoints actually run, and how do they fail.

The static census (:func:`canonical.unified_runtime.spine_v1.census`) answers "what has an
entrypoint whose imports resolve".  It cannot answer "does the call work", and the
difference between those two questions is exactly where this repository has repeatedly
fooled itself: 462 registered capabilities, 31 "callable", and no number anywhere for how
many entrypoints return a mapping when called with empty arguments.

This module produces that number.  It calls every entrypoint through the one convention
with empty arguments and classes the outcome into seven statuses.  Empty arguments are the
point: they are the weakest possible demand, so anything that fails here cannot be argued
to matter, and anything that succeeds here is only *importable and invocable*, not *good*.

Two rules keep the number honest:

1.  **A timeout is a finding, not an omission.**  A module killed at the wall clock is
    reported with its own status.  It is never silently dropped from a denominator, because
    a denominator that shrinks when the code is bad is how a `0/10` was once reported as a
    `7/7`.
2.  **The denominator is fixed before the run.**  It is the set of files carrying an
    entrypoint in the AST at the moment the census starts, recorded in ``denominator``.

The result is a measurement of *invocability*.  It is not a capability score, and the
``claim_limit`` field says so in every report.
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import pathlib
import time
from collections import Counter
from typing import Any, Iterable

from canonical.unified_runtime.spine_v1 import (
    ROOT_DEFAULT,
    census,
    invoke,
    STATUS_BLOCKED,
    STATUS_CRASHED,
    STATUS_FAIL_CLOSED,
    STATUS_FAILED_IN_TRUTH,
    STATUS_NO_ENTRYPOINT,
    STATUS_OK,
    STATUS_TIMEOUT,
)

SCHEMA = "BRAIN_UNIFIED_RUNTIME_EXECUTION_CENSUS_V1"
STATUSES = (STATUS_OK, STATUS_FAILED_IN_TRUTH, STATUS_FAIL_CLOSED, STATUS_BLOCKED,
            STATUS_CRASHED, STATUS_TIMEOUT, STATUS_NO_ENTRYPOINT)


def execute_census(root: pathlib.Path | str | None = None, *,
                   globs: Iterable[str] = ("canonical/**/*.py",),
                   workers: int = 16, timeout_s: float = 8.0,
                   limit: int | None = None, only_callable: bool = True,
                   progress: bool = False) -> dict[str, Any]:
    """Call every entrypoint with empty arguments and classify the outcome."""
    root = pathlib.Path(root or ROOT_DEFAULT).resolve()
    t0 = time.time()
    static = census(root, globs=globs)
    pool = [r for r in static["rows"] if r["entrypoint"]]
    if only_callable:
        pool = [r for r in pool if r["callable_now"]]
    denominator = len(pool)
    if limit:
        pool = pool[:limit]

    results: list[dict[str, Any]] = []

    def one(row: dict[str, Any]) -> dict[str, Any]:
        env = invoke(row["path"], {}, root=root, timeout_s=timeout_s)
        return {"path": row["path"], "entrypoint": env["entrypoint"], "status": env["status"],
                "error": (env["error"] or "")[:160], "ms": env["ms"]}

    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for i, res in enumerate(ex.map(one, pool), 1):
            results.append(res)
            if progress and i % 100 == 0:
                print(f"  {i}/{len(pool)} {round(time.time()-t0,1)}s", flush=True)

    counts = Counter(r["status"] for r in results)
    # Errors grouped by their leading token: "MISSING_DEPENDENCY:numpy", "TypeError", ...
    err = Counter()
    for r in results:
        if r["status"] in (STATUS_CRASHED, STATUS_FAIL_CLOSED, STATUS_BLOCKED) and r["error"]:
            err[r["error"].split(":")[0].strip()[:60]] += 1

    return {
        "schema": SCHEMA,
        "root": str(root),
        "denominator": denominator,
        "attempted": len(results),
        "counts": {s: counts.get(s, 0) for s in STATUSES},
        "invocable_share": round(counts.get(STATUS_OK, 0) / denominator, 4) if denominator else 0.0,
        "top_blockers": dict(err.most_common(25)),
        "elapsed_s": round(time.time() - t0, 1),
        "status_semantics": {
            STATUS_OK: "entrypoint returned a mapping with empty args",
            STATUS_FAILED_IN_TRUTH: "ran and returned a verdict of no",
            STATUS_FAIL_CLOSED: "refused with a named reason (the tree's own convention)",
            STATUS_BLOCKED: "a declared import does not resolve in this sandbox",
            STATUS_CRASHED: "raised an unnamed exception",
            STATUS_TIMEOUT: "did not finish inside the wall clock",
        },
        "claim_limit": ("invocable, not capable. Empty-argument invocation proves only that the "
                        "module imports and its entrypoint accepts the call. It says nothing "
                        "about whether the work is correct, useful, or better than anything."),
        "results": results,
    }


def ablation_by_cause(root: pathlib.Path | str | None = None, *,
                      workers: int = 16, timeout_s: float = 8.0) -> dict[str, Any]:
    """The counterfactual: how much of the failure is *substrate*, and how much is *code*.

    A blocked import is a missing wheel.  A crash is a defect.  Those two want opposite
    responses, and the tree has been treating them as one number.  This separates them, and
    reports what the invocable count would be if every missing wheel were installed -- the
    upper bound that installing packages buys, and therefore the ceiling on that whole class
    of "we just need more dependencies" work.
    """
    base = execute_census(root, workers=workers, timeout_s=timeout_s, only_callable=False)
    c = base["counts"]
    failed = base["denominator"] - c.get(STATUS_OK, 0)
    substr = c.get(STATUS_BLOCKED, 0)
    return {
        "schema": SCHEMA,
        "denominator": base["denominator"],
        "ok": c.get(STATUS_OK, 0),
        "failed": failed,
        "failure_by_cause": {
            "substrate_missing_import": substr,
            "code_crash_or_refusal": failed - substr,
        },
        "ceiling_if_all_wheels_installed": round((c.get(STATUS_OK, 0) + substr) / base["denominator"], 4)
        if base["denominator"] else 0.0,
        "reading": ("Installing every missing package buys at most the ceiling above and fixes "
                    "exactly zero of the code failures. The code failures are the real backlog."),
        "base": {k: v for k, v in base.items() if k != "results"},
    }


def _main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="canonical.unified_runtime.census_v1")
    ap.add_argument("mode", choices=["run", "ablate"])
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--timeout", type=float, default=8.0)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    if a.mode == "ablate":
        rep = ablation_by_cause(workers=a.workers, timeout_s=a.timeout)
    else:
        rep = execute_census(workers=a.workers, timeout_s=a.timeout, limit=a.limit,
                             only_callable=False, progress=not a.quiet)
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(rep, indent=1))
    slim = {k: v for k, v in rep.items() if k not in ("results", "base")}
    print(json.dumps(slim, indent=1))
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(_main(sys.argv[1:]))
