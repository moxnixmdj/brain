#!/usr/bin/env python3
"""Parallel Fast Benchmark & Test Runner (`weights = 0`).

Solves the "running the test or benchmark" bottleneck by:
1. Executing independent local capability & integrity benchmarks concurrently
   across worker processes (cut-down wall clock vs serial execution).
2. Explicitly reporting unmounted containerized external suites (`SWE-bench Pro V2`,
   `Terminal-Bench 4.1`, `OSWorld-Verified`, `OSWorld 2.1`, `ARC-AGI-3`, `HLE`)
   with their exact GitHub Actions / Docker / Harbor dispatch commands.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]


def _run_cmd(name: str, cmd: List[str], timeout_s: int = 180) -> Dict[str, Any]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT)
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        dt = round(time.perf_counter() - t0, 2)
        tail = "\n".join((proc.stdout or proc.stderr or "").strip().splitlines()[-8:])
        return {
            "name": name,
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "elapsed_s": dt,
            "tail": tail,
        }
    except subprocess.TimeoutExpired:
        return {
            "name": name,
            "ok": False,
            "returncode": -1,
            "elapsed_s": round(time.perf_counter() - t0, 2),
            "tail": f"TIMEOUT after {timeout_s}s",
        }


def main() -> int:
    t_all = time.perf_counter()
    jobs: List[Tuple[str, List[str], int]] = [
        ("verify_brain_unified_model_v1", [sys.executable, "canonical/runtime/verify_brain_unified_model_v1.py"], 90),
        ("real_dist_gate_v1", [sys.executable, "canonical/tools/real_dist_gate_v1.py"], 150),
        ("frontier_scorecard_v1", [sys.executable, "canonical/eval/frontier_scorecard_v1.py"], 120),
        ("fresh_local_repair_measurement_v1", [sys.executable, "canonical/tools/fresh_local_repair_measurement_v1.py"], 60),
        ("mutation_harness_v1", [sys.executable, "canonical/tools/mutation_harness_v1.py"], 90),
        ("swe_capability_matrix_v1", [sys.executable, "execution_guard/swe_capability_matrix_v1.py"], 120),
        ("swe_advanced_probe_v1", [sys.executable, "execution_guard/swe_advanced_probe_v1.py"], 120),
        ("hardcore_swe_surface_probe", [sys.executable, "hardcore_swe_surface_probe_20261030.py"], 120),
        ("repo_integrity_guard_v1", [sys.executable, "execution_guard/repo_integrity_guard_v1.py", "--base", "origin/main"], 120),
        ("external_harness_preflight", [sys.executable, "canonical/eval/external_frontier_harness_runner_v1.py"], 45),
    ]
    results: List[Dict[str, Any]] = []
    max_workers = min(4, max(1, (os.cpu_count() or 2)))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = [pool.submit(_run_cmd, n, c, t) for n, c, t in jobs]
        for fut in concurrent.futures.as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda r: r["name"])
    passed = sum(1 for r in results if r["ok"])
    summary = {
        "schema": "ZW_FAST_BENCHMARK_MATRIX_V1",
        "neural_weights": 0,
        "total_wall_s": round(time.perf_counter() - t_all, 2),
        "serial_sum_s": round(sum(r["elapsed_s"] for r in results), 2),
        "passed": passed,
        "total": len(results),
        "results": results,
    }
    print(json.dumps(summary, indent=2))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
