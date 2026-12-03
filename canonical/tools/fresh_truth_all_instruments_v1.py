#!/usr/bin/env python3
"""FRESH TRUTH IN ONE COMMAND — runs every honest instrument in this repo, in order, and prints the numbers.

Why this exists
---------------
On 2026-12-03 the repo's own held-out bench (`canonical/evaluation/frontier_bench_v1.py`)
reported 0/21 with `ModuleNotFoundError: No module named 'canonical'` — not because the
engine failed, but because the *documented invocation* put the wrong directory on
`sys.path`. The instrument was sound (self-check: honest=1.0, liar=0.0, stub=0.0); the
call was broken; and nobody had run it. Meanwhile stale receipts from weeks earlier were
still being quoted as current status. Measurement latency, not capability, was the
bottleneck: the right instruments take ~45 seconds and cost $0.

This tool is a *measuring part*, not a capability. It registers nothing, promotes
nothing, edits no governance record, and touches the tree only through the sanctioned
compile step (the unified-model artifact is a deterministic projection of the tree and
must equal it — AGENTS.md rule 2). Every step is fail-closed: an erroring step is
reported as an error and makes the whole run exit non-zero.

Steps (fast set, ~45 s, $0, no network)
---------------------------------------
  1. compile      recompile BRAIN_UNIFIED_MODEL_V1 so artifact == tree      (skip: --no-compile)
  2. verify       38 fresh-case checks of the unified model, independent oracles
  3. bench        frontier_bench_v1 held-out instances + instrument self-check
  4. meme         MEME protocol memory bench vs from-scratch oracle and flat baseline
  5. instant      instant learning in 4 new real environments (fs/git/tar/sqlite)
  6. route        route + recall wall-time on plain-language goals (JIT knowledge path)
  7. repair       (--with-slow) retained real-repository repair qualification (~75 s)

Usage
-----
    python3 canonical/tools/fresh_truth_all_instruments_v1.py [--seed N] [--with-slow]
                                                              [--no-compile] [--json PATH]

Exit codes: 0 all steps passed; 1 any step failed or errored.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "BRAIN_FRESH_TRUTH_ALL_INSTRUMENTS_V1"
BUILD = ROOT / "build"


def _run(name: str, argv: list[str], *, timeout: float, parse: "callable | None" = None) -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            argv, cwd=str(ROOT), env=env, timeout=timeout,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        out, code = proc.stdout, proc.returncode
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or b"").decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        out += f"\n[timeout after {timeout}s]"
        code = 124
    ms = int((time.monotonic() - t0) * 1000)
    key_lines = [ln for ln in out.splitlines() if parse(ln)] if parse else []
    return {"step": name, "argv": argv, "exit": code, "ms": ms, "key_lines": key_lines[-12:], "ok": code == 0}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=int(time.strftime("%Y%m%d")),
                    help="fresh seed for instance-generating instruments (default: today)")
    ap.add_argument("--with-slow", action="store_true", help="also run the retained-repair pytest qualification (~75 s)")
    ap.add_argument("--no-compile", action="store_true", help="skip the artifact recompile step")
    ap.add_argument("--json", default="", help="optional path to write the full report")
    args = ap.parse_args(argv)

    seed = args.seed
    BUILD.mkdir(exist_ok=True)
    steps: list[dict] = []

    if not args.no_compile:
        steps.append(_run(
            "compile", [sys.executable, "-m", "canonical.runtime.compile_brain_unified_model_v1"],
            timeout=600, parse=lambda ln: ln.startswith(("DIGEST", "BYTES"))))

    steps.append(_run(
        "verify_unified_model",
        [sys.executable, "-m", "canonical.runtime.verify_brain_unified_model_v1",
         "--seed", str(seed), "--output", f"build/fresh_truth_verify_{seed}.json"],
        timeout=900, parse=lambda ln: ln.startswith(("TOTAL", "MODEL", "FAILED")) or " FAILED " in ln))

    steps.append(_run(
        "frontier_bench",
        [sys.executable, str(ROOT / "canonical/evaluation/frontier_bench_v1.py"),
         "--seed", str(seed), "--per-category", "8", "--self-check", "--json",
         f"build/fresh_truth_bench_{seed}.json"],
        timeout=900, parse=lambda ln: ln.startswith(("TOTAL", "verdict", "self-check", "false success"))
        or re.match(r"^[A-Z_]{6,}\s+\d+\s+\d+\s+\d+\s+\d+", ln) is not None))

    steps.append(_run(
        "meme_memory_bench",
        [sys.executable, "-m", "canonical.evaluation.meme_protocol_bench_v1",
         "--per-op", "10", "--seed", str(seed), "--json", f"build/fresh_truth_meme_{seed}.json"],
        timeout=600, parse=lambda ln: ("dependency_memory:" in ln or "flat_retrieval:" in ln
                                       or ln.startswith("verdict"))))

    steps.append(_run(
        "instant_learning_new_environment",
        [sys.executable, str(ROOT / "canonical/tools/instant_learning_in_a_new_environment_v1.py"),
         "--out", f"build/fresh_truth_il_{seed}.json"],
        timeout=600, parse=lambda ln: ln.startswith(("FILESYSTEM", "GIT", "TARBALL", "SQLITE"))
        or '"requests' in ln or '"ours_' in ln or '"learn_each' in ln))

    for label, argv in (
        ("route_timing", [sys.executable, "-m", "canonical.runtime.brain_unified_model_v1", "route",
                          "repair a failing python package test in a cloned repository and prove the fix with its own tests"]),
        ("recall_timing", [sys.executable, "-m", "canonical.runtime.brain_unified_model_v1",
                           "recall", "capability acquisition route order"]),
    ):
        t0 = time.monotonic()
        r = _run(label, argv, timeout=300)
        r["ms"] = int((time.monotonic() - t0) * 1000)
        steps.append(r)

    if args.with_slow:
        steps.append(_run(
            "retained_repair_qualification",
            [sys.executable, "-m", "pytest",
             "canonical/tests/test_retained_repair_production_qualification_v1.py",
             "canonical/tests/test_retained_repair_boundary_v1.py", "-q"],
            timeout=1200, parse=lambda ln: "passed" in ln or "failed" in ln))

    passed = sum(1 for s in steps if s["ok"])
    total_ms = sum(s["ms"] for s in steps)
    report = {
        "schema": SCHEMA, "seed": seed,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "authority": "NONE -- SANDBOX MEASUREMENT, NOT INDEPENDENT VERIFICATION",
        "network_calls": 0, "model_calls": 0, "spend_usd": 0.0,
        "steps_passed": f"{passed}/{len(steps)}", "total_ms": total_ms, "steps": steps,
    }
    print(f"FRESH_TRUTH seed={seed}  steps={passed}/{len(steps)}  wall={total_ms/1000:.1f}s  $0.00  0 model calls")
    for s in steps:
        mark = "PASS" if s["ok"] else "FAIL"
        print(f"  [{mark}] {s['step']:<32} {s['ms']:>7} ms  exit={s['exit']}")
        for ln in s["key_lines"][-4:]:
            print(f"         | {ln[:150]}")
    if args.json:
        target = Path(args.json)
        if not target.is_absolute():
            target = ROOT / target
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print(f"report: {target}")
    return 0 if passed == len(steps) else 1


if __name__ == "__main__":
    raise SystemExit(main())
