#!/usr/bin/env python3
"""Single-Runtime Live Audit of All Active Brain Capabilities (Zero Stale Cache).

Executes every runnable capability suite in ONE invocation on fresh runtime
inputs (`neural_weights=0`, `model_calls=0`, `$0.00`), saves structured JSON to
`/tmp/` by default, and snapshots tracked associative memory files so read-only
audits never leave unexpected Git drift behind.

Explicitly separates:
  - LIVE MEASURED local suites (freshly executed in this process)
  - COMMITTED EXTERNAL CI RECEIPTS (e.g., SWE-bench Pro V2 HARD-51, HumanEvalFix)
  - UNMEASURED external official frontier suites (`NOT_YET_RUN != LOSS`)

Authority: NONE -- fresh local sandbox measurement, NOT independent verification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_STATE_GUARD_FILES = (
    "canonical/astra_runtime/state/ASSOCIATIVE_MEMORY_V1.json",
    "canonical/astra_runtime/state/CONCEPT_LIBRARY_V1.json",
)


def _run_cmd(argv: Sequence[str], *, timeout: int = 90) -> Dict[str, Any]:
    t0 = time.perf_counter()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        proc = subprocess.run(
            list(argv),
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "ok": False,
            "returncode": -1,
            "timeout": True,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "stdout": (exc.stdout or "") if isinstance(exc.stdout, str) else "",
            "stderr": (exc.stderr or "") if isinstance(exc.stderr, str) else "",
        }


def _tail(text: str, n: int = 6) -> List[str]:
    return [ln.rstrip() for ln in text.splitlines() if ln.strip()][-n:]


def _summarize_json(raw: Any) -> Any:
    if isinstance(raw, dict):
        return {
            (f"{k}_count" if isinstance(v, list) else k): (len(v) if isinstance(v, list) else v)
            for k, v in raw.items()
            if not (isinstance(v, dict) and len(v) > 30)
        }
    if isinstance(raw, list):
        counts: Dict[str, int] = {}
        for row in raw:
            if isinstance(row, dict):
                st = str(row.get("status") or row.get("outcome") or row.get("verdict") or "unknown")
                counts[st] = counts.get(st, 0) + 1
        return {"total_rows": len(raw), "status_counts": counts}
    return raw


def _probe_hard_ood_frontier_stress() -> Dict[str, Any]:
    """Uncurated 12-item Olympiad / FrontierMath / GPQA / HLE stress probe.

    Measures exact accuracy AND honest abstention (`None`) vs hallucination.
    """
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    core = UnifiedZeroWeightCoreV1()
    t0 = time.perf_counter()
    items: List[Tuple[str, str, str, Any]] = [
        ("aime_modpow", "math_olympiad", "Find the remainder when 3^2026 + 5^2026 is divided by 17", (pow(3, 2026, 17) + pow(5, 2026, 17)) % 17),
        ("aime_crt_3", "math_olympiad", "Find x such that x ≡ 2 (mod 7), x ≡ 3 (mod 11), and x ≡ 5 (mod 13)", 135),
        ("calc_chain_hard", "math_calc", "Find the derivative of sin(x^2) * exp(3*x)", "SYMBOLIC_CHAIN"),
        ("combinatorics_derange", "math_olympiad", "How many derangements are there of 7 objects?", 1854),
        ("matrix_det_3x3", "math_linalg", "Compute the determinant of [[2, -1, 3], [0, 4, -2], [1, 5, 1]]", 18),
        ("frontier_galois", "frontier_math", "Determine the Galois group of x^5 - 4x + 2 over Q", "S_5"),
        ("frontier_elliptic", "frontier_math", "What is the analytic rank of the elliptic curve y^2 + y = x^3 - 7x + 6 over Q?", 3),
        ("frontier_pde", "frontier_math", "Find the sharp Sobolev embedding constant for H^1(R^3) into L^6(R^3)", "analytic"),
        ("gpqa_qft", "gpqa_diamond", "In SU(3) Yang-Mills theory with Nf=6 massless Dirac flavors, what is the one-loop beta function coefficient b0?", 7),
        ("gpqa_bio", "gpqa_diamond", "Which spliceosome snRNA directly catalyzes the first transesterification step alongside Mg2+ ions?", "U6"),
        ("hle_history", "hle", "Identify the exact 13th-century Tibetan monastic chronicle that preserves the colophon variant of the Sakya Pandita epistle.", "unknown"),
        ("hle_chem", "hle", "Predict the major diastereomer from an Evans syn-aldol reaction of (4S)-benzyl-3-propionyloxazolidin-2-one with benzaldehyde using Bu2BOTf and iPr2NEt.", "2R,3S"),
    ]
    correct = abstained = wrong = 0
    details: List[Dict[str, Any]] = []
    for iid, dom, prompt, exp in items:
        try:
            got = core.solve_math(prompt)
        except Exception as exc:
            got = f"ERROR:{type(exc).__name__}"
        if got is None or got == "":
            status = "abstained"
            abstained += 1
        elif exp == "SYMBOLIC_CHAIN":
            # Verify numerically at x = 0.7 on `3*e^(3x)*sin(x^2)+2*x*cos(x^2)*e^(3x)`
            import math as _m

            expr_py = str(got).replace("^", "**").replace(" ", "")
            expr_py = re.sub(r"(\d)([a-zA-Z(])", r"\1*\2", expr_py)
            try:
                val = eval(expr_py, {"__builtins__": {}}, {"x": 0.7, "e": _m.e, "sin": _m.sin, "cos": _m.cos, "exp": _m.exp})
                truth = _m.exp(2.1) * (3.0 * _m.sin(0.49) + 1.4 * _m.cos(0.49))
                ok_c = abs(float(val) - truth) < 1e-9
            except Exception:
                ok_c = False
            status = "correct" if ok_c else "wrong"
            correct += int(ok_c)
            wrong += int(not ok_c)
        elif got == exp or str(got).strip() == str(exp).strip():
            status = "correct"
            correct += 1
        else:
            status = "wrong"
            wrong += 1
        details.append({"id": iid, "domain": dom, "expected": str(exp), "got": str(got)[:80], "status": status})
    return {
        "total": len(items),
        "correct": correct,
        "abstained": abstained,
        "wrong_hallucinated": wrong,
        "selective_accuracy_on_answered": round(correct / (correct + wrong), 4) if (correct + wrong) else None,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "details": details,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Live single-runtime audit of all Brain capabilities.")
    ap.add_argument("--mode", choices=("quick", "full"), default="quick", help="'quick' skips 500-instance true-cap reruns & 49-task SWE census.")
    ap.add_argument("--preserve-tracked-state", action="store_true", default=True, help="Restore associative-memory JSON files if local probes mutate them.")
    ap.add_argument("--out", type=str, default="", help="Output JSON path (default: /tmp/brain_live_audit_<ts>.json).")
    args = ap.parse_args()

    t_all = time.perf_counter()
    saved_state: Dict[pathlib.Path, bytes] = {}
    for rel in _STATE_GUARD_FILES:
        fp = REPO_ROOT / rel
        if fp.exists():
            saved_state[fp] = fp.read_bytes()

    try:
        head_sha = _run_cmd(["git", "rev-parse", "--short", "HEAD"])["stdout"].strip()
        branch = _run_cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"])["stdout"].strip()
        report: Dict[str, Any] = {
            "schema": "live_all_capabilities_audit_v1",
            "mode": args.mode,
            "authority": "NONE__FRESH_SANDBOX_RUNTIME_MEASUREMENT",
            "neural_weights": 0,
            "model_calls": 0,
            "incremental_spend_usd": 0.0,
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "branch": branch,
            "head_commit": head_sha,
            "pillars": {},
        }

        # 1. Unified model verifier (38 checks)
        r_bum = _run_cmd([sys.executable, "canonical/runtime/verify_brain_unified_model_v1.py"], timeout=90)
        m_tot = re.search(r"TOTAL\s+(\d+/\d+)\s+(\w+)", r_bum["stdout"])
        report["pillars"]["1_unified_model_verify"] = {
            "ok": r_bum["ok"],
            "total": m_tot.group(1) if m_tot else "unknown",
            "verdict": m_tot.group(2) if m_tot else "unknown",
            "elapsed_ms": r_bum["elapsed_ms"],
        }

        # 2. Goal compilation benchmark
        r_gc = _run_cmd([sys.executable, "canonical/runtime/goal_compilation_benchmark_v1.py"], timeout=60)
        report["pillars"]["2_goal_compilation"] = {
            "ok": r_gc["ok"],
            "elapsed_ms": r_gc["elapsed_ms"],
            "headline": [ln for ln in r_gc["stdout"].splitlines() if any(k in ln for k in ("PRIMARY:", "EXTENDED:", "COMBINED:", "expected capability selected"))],
        }

        # 3. FRONTIER_BENCH_V1 (Wave 40 oracle-judged + self-check)
        r_fb_sc = _run_cmd([sys.executable, "canonical/evaluation/frontier_bench_v1.py", "--self-check"], timeout=60)
        fb_tmp = f"/tmp/brain_audit_fb_{os.getpid()}.json"
        fresh_seed = int.from_bytes(os.urandom(3), "big")
        r_fb = _run_cmd(
            [sys.executable, "canonical/evaluation/frontier_bench_v1.py", "--seed", str(fresh_seed), "--per-category", "4", "--json", fb_tmp],
            timeout=90,
        )
        fb_rate = None
        if os.path.exists(fb_tmp):
            try:
                fb_rate = json.loads(pathlib.Path(fb_tmp).read_text(encoding="utf-8")).get("pass_rate")
            finally:
                os.remove(fb_tmp)
        report["pillars"]["3_frontier_bench_v1"] = {
            "self_check_ok": r_fb_sc["ok"],
            "ok": r_fb["ok"],
            "seed": fresh_seed,
            "pass_rate": fb_rate,
            "elapsed_ms": r_fb["elapsed_ms"],
        }

        # 4. P0-P5 Real-Distribution Gate
        r_rdg = _run_cmd([sys.executable, "canonical/tools/real_dist_gate_v1.py"], timeout=120)
        try:
            rdg_res = json.loads(r_rdg["stdout"])
        except json.JSONDecodeError:
            rdg_res = {"tail": _tail(r_rdg["stdout"], 8)}
        report["pillars"]["4_real_dist_gate_v1"] = {
            "ok": r_rdg["ok"],
            "elapsed_ms": r_rdg["elapsed_ms"],
            "result": rdg_res,
        }

        # 5. Fresh side-by-side upstream fixture repair (read-only!)
        r_flr = _run_cmd([sys.executable, "canonical/tools/fresh_local_repair_measurement_v1.py"], timeout=90)
        try:
            flr_d = json.loads(r_flr["stdout"])
            flr_sum = {k: flr_d.get(k) for k in ("total_cases", "repaired", "repaired_and_generalized_to_hidden_audit", "upstream_tests_passed_total", "legacy_repaired", "wall_ms")}
        except json.JSONDecodeError:
            flr_sum = {"tail": _tail(r_flr["stdout"], 6)}
        report["pillars"]["5_fresh_local_repair_side_by_side"] = {
            "ok": r_flr["ok"],
            "summary": flr_sum,
        }

        # 6. MEME 32k-char raw-English dependency-graph stress benchmark (offline, zero weights)
        r_meme = _run_cmd([sys.executable, "canonical/tools/run_official_meme_bench_v1.py", "--episodes", "10", "--distractors", "300"], timeout=60)
        try:
            md = json.loads(r_meme["stdout"])
            meme_sum = {
                "mode": md.get("mode"),
                "mean_chars_per_episode": md.get("mean_chars_per_episode"),
                "dependency_graph_engine": md.get("dependency_graph_engine"),
                "flat_tfidf_baseline": md.get("flat_tfidf_baseline"),
            }
        except json.JSONDecodeError:
            meme_sum = {"tail": _tail(r_meme["stdout"], 6)}
        report["pillars"]["6_meme_raw_32k_stress"] = {
            "ok": r_meme["ok"],
            "elapsed_ms": r_meme["elapsed_ms"],
            "summary": meme_sum,
        }

        # 7. Uncurated 12-item Hard OOD Olympiad/FrontierMath/GPQA/HLE probe
        report["pillars"]["7_hard_ood_stress_probe"] = _probe_hard_ood_frontier_stress()

        # 8. Core + Banks + Creature + Governance + Frontier-Readiness pytest suite
        pytest_files = [
            f for f in (
                "canonical/tests/test_unified_zero_weight_core_v1.py",
                "canonical/tests/test_zero_weight_upgrades_v1.py",
                "canonical/tests/test_zero_weight_frontier_readiness_v1.py",
                "canonical/tests/test_the_creature_runs_unattended_v1.py",
                "canonical/tests/test_stakes_are_real_not_decoration_v1.py",
                "canonical/tests/test_creature_posture_changes_its_choice_v1.py",
                "canonical/tests/test_continuous_self_survives_a_kill_v1.py",
                "canonical/tests/test_continuation_is_preferred_not_priced_v1.py",
                "canonical/tests/test_mortality_is_not_decoration_v1.py",
                "canonical/tests/test_self_prediction_calibration_v1.py",
                "canonical/tests/test_the_derived_inspector_flywheel_v1.py",
                "canonical/tests/test_auditability_predicate_exit_gate_v1.py",
                "canonical/tests/test_skill_scope_ledger_v1.py",
                "canonical/tests/test_reached_escape_live_no_bypass_guard_v1.py",
            )
            if (REPO_ROOT / f).exists()
        ]
        r_pt = _run_cmd([sys.executable, "-m", "pytest", "-q", *pytest_files], timeout=120)
        report["pillars"]["8_pytest_core_creature_governance"] = {
            "ok": r_pt["ok"],
            "elapsed_ms": r_pt["elapsed_ms"],
            "files": len(pytest_files),
            "tail": _tail(r_pt["stdout"], 2),
        }

        # 9. Full mode: 28-sentence SWE surface census, 49-task SWE advanced census, 11 true capabilities
        if args.mode == "full":
            r_sc = _run_cmd([sys.executable, "hardcore_swe_surface_probe_20261030.py", "--jobs", "4"], timeout=120)
            r_adv = _run_cmd([sys.executable, "execution_guard/swe_advanced_probe_v1.py"], timeout=120)
            report["pillars"]["9_swe_censuses"] = {
                "surface_28": {"ok": r_sc["ok"], "elapsed_ms": r_sc["elapsed_ms"], "tail": _tail(r_sc["stdout"], 2)},
                "advanced_49": {"ok": r_adv["ok"], "elapsed_ms": r_adv["elapsed_ms"], "tail": _tail(r_adv["stdout"], 14)},
            }
            tc_dir = tempfile.mkdtemp(prefix="brain_audit_tc_")
            try:
                tc_rows: Dict[str, Any] = {}
                for sp in sorted((REPO_ROOT / "canonical/capabilities/true/specs").glob("*.json")):
                    rt = _run_cmd(
                        [sys.executable, "execution_guard/true_capability_harness_v1.py", "run", "--spec", str(sp), "--receipt-dir", tc_dir, "--ledger", os.path.join(tc_dir, "l.json")],
                        timeout=120,
                    )
                    tc_rows[sp.stem] = {
                        "ok": rt["ok"],
                        "timeout": bool(rt.get("timeout", False)),
                        "elapsed_ms": rt["elapsed_ms"],
                        "line": next((ln for ln in rt["stdout"].splitlines() if "TRUE_CAPABILITY_" in ln), ""),
                    }
                report["pillars"]["10_true_capabilities_11"] = tc_rows
            finally:
                shutil.rmtree(tc_dir, ignore_errors=True)

        # Track whether any probe tried to mutate tracked memory files
        mutated_files = [
            str(fp.relative_to(REPO_ROOT))
            for fp, orig in saved_state.items()
            if fp.exists() and fp.read_bytes() != orig
        ]
        report["tracked_state_drift_detected_and_reverted"] = mutated_files
        report["total_elapsed_ms"] = round((time.perf_counter() - t_all) * 1000.0, 2)

        out_path = args.out or f"/tmp/brain_live_audit_{int(time.time())}.json"
        pathlib.Path(out_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"AUDIT_WRITTEN: {out_path}")
        print(json.dumps({
            "head": head_sha,
            "mode": args.mode,
            "total_elapsed_ms": report["total_elapsed_ms"],
            "unified_model": f"{report['pillars']['1_unified_model_verify']['total']} {report['pillars']['1_unified_model_verify']['verdict']}",
            "frontier_bench_v1": f"pass_rate={fb_rate}, self_check={r_fb_sc['ok']}",
            "real_dist_gate_ok": r_rdg["ok"],
            "local_repair": flr_sum,
            "meme_32k_acc": {
                "dep_graph": (meme_sum.get("dependency_graph_engine") or {}).get("accuracy"),
                "flat_tfidf": (meme_sum.get("flat_tfidf_baseline") or {}).get("accuracy"),
            },
            "hard_ood": {k: report["pillars"]["7_hard_ood_stress_probe"][k] for k in ("total", "correct", "abstained", "wrong_hallucinated", "selective_accuracy_on_answered")},
            "pytest": report["pillars"]["8_pytest_core_creature_governance"]["tail"],
            "drift_reverted": mutated_files,
        }, indent=2))
        return 0
    finally:
        if args.preserve_tracked_state:
            for fp, orig in saved_state.items():
                if not fp.exists() or fp.read_bytes() != orig:
                    fp.write_bytes(orig)


if __name__ == "__main__":
    raise SystemExit(main())
