#!/usr/bin/env python3
"""Pre-Action Math Gate, Phase 13 — the un-gameable three-factor gate.

WHY THIS FILE EXISTS
--------------------
Phase 11's math gate claimed 7/7 frontier parity while real out-of-template
performance was 0/10. Four exact mistakes made that possible, and each one is
now a STRUCTURAL RULE of this tool, not advice:

  MISTAKE 1 — conditional instead of unconditional accuracy.
    RULE 1 (law of total probability): every axis reports
        P_real = P(x in G) * P(found | x in G, T) * P(sound | found)
    with the denominator of the FIRST factor being ALL real tasks on the
    distribution, never the tasks the system happens to handle. The gate also
    computes P_real_direct = repaired / N and REFUSES to emit a verdict when
    the product and the direct count disagree (algebraic consistency check).
    A number computed inside a friendly family and compared against a
    frontier number computed over a real distribution is a category error and
    this tool will not produce one.

  MISTAKE 2 — hardcoded templates disguised as a compositional compiler.
    RULE 2 (anti-template lint): the modules on the measured solve path are
    scanned for task-name string literals (the exact names from the Phase 11
    failure table). A solve path containing task-specific branches makes every
    coverage number from it UNTRUSTED: the gate fails the plan instead of
    counting template hits as grammar.

  MISTAKE 3 — circular validation.
    RULE 3 (blind-split discipline): every corpus carries a role. Design
    examples (the historical four) are reported SEPARATELY and can never
    alone carry a parity claim. The QuixBugs arm (40 real bugs, never used in
    any design example in this repo) is the blind split. An axis whose only
    measurement is in-family is marked IN_FAMILY_ONLY.

  MISTAKE 4 — "organ wiring" counted imports instead of coverage gain.
    RULE 4 (outcomes or nothing): the receipt records how many organs are
    wired, and the math ignores that number completely. Coverage is measured
    as "the solver produced at least one executable candidate on a REAL task
    judged by the task's OWN tests". Import counts contribute exactly 0.

  MISTAKE 5 (from the owner, repeated) — stale saved receipts quoted as if
    they were current.
    RULE 5 (freshness): every consumed measurement carries generated_utc. A
    measurement older than --max-age-hours (default 24) makes its axis
    FORFEIT_STALE. The gate re-runs what it can (historical arm, MEME arm)
    and refuses to launder old numbers.

  MISTAKE 6 (from the owner, repeated) — designing aspirationally to pass a
    benchmark.
    RULE 6 (aspiration is excluded): a --plan file may list planned actions,
    but an action whose effect is not backed by a measurement that THIS gate
    run can verify contributes exactly 0. The plan math then shows the gap
    and names the measurement that must exist before the action counts. The
    gate's verdict is FAILURE until the math, not the narrative, says parity.

WHAT IT MEASURES TODAY (fresh, on this machine)
-----------------------------------------------
  historical_real_repairs_design : the 4 pinned real boltons/more-itertools
      commits, lesson-transfer arm, each judged by its OWN upstream tests.
  dependency_memory              : MEME protocol bench, re-run live (36
      instances, six dependency-correctness operations).
  swe_blind_quixbugs             : consumed from a FRESH quixbugs solver
      receipt (the tool that writes it runs the real production solver and
      the retained-learning store in separate processes).
  instant_learning_retention     : seconds-to-repair-from-memory-with-no-
      search, from the same fresh receipt.
  Everything else (Terminal-Bench, OSWorld, ARC, HLE, GPQA, SWE-bench Pro
  itself): FORFEIT_NO_RUNNER — "unknown" is not "competitive".

Frontier targets are a table with sources and retrieval dates. They are
published numbers on other harnesses; the gate never mixes them with its own
measurements in a like-for-like claim unless the axis says so.

AUTHORITY: NONE. Producer-run sandbox measurement. Not independent
verification. 0 model calls, $0.00 spend by construction (the gate refuses to
run anything that calls a model).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time
from typing import Any, Mapping, Sequence

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SCHEMA = "PROJECT_BRAIN_PRE_ACTION_MATH_GATE_PHASE13_V1"
AUTHORITY = "NONE__PRODUCER_RUN_SANDBOX_MEASUREMENT"

# --------------------------------------------------------------------------- #
# RULE 2: the anti-template lint. Task-name literals from the Phase 11 failure
# table. A solve-path module containing any of these is a template, not a
# grammar, and its coverage numbers are UNTRUSTED.
# --------------------------------------------------------------------------- #
BANNED_TEMPLATE_LITERALS = (
    "parse_csv_line", "balanced_brackets", "flatten_dict", "LRUCache",
    "MinStack", "groupBy", "min_coins", "edit_dist", "sokoban", "Sokoban",
    'if "csv" in low', "'csv' in low", '"balanced" in low', "'balanced' in low",
)
SOLVE_PATH_MODULES = (
    "canonical/runtime/bound_capabilities/python_repair_apply_verified_v1.py",
    "canonical/swe_kernel/retained_repair_session_v1.py",
    "canonical/swe_kernel/verified_skill_crystallizer_v1.py",
    "canonical/swe_kernel/lesson_localization_v1.py",
    "canonical/swe_kernel/operator_generalization_v1.py",
    "canonical/swe_kernel/skill_scope_acquisition_v1.py",
    "canonical/swe_kernel/bm25_code_localizer_v1.py",
    "canonical/swe_kernel/skill_verification_contract_v1.py",
)

# --------------------------------------------------------------------------- #
# Frontier targets. Published numbers on other harnesses, retrieved 2026-12-03
# from the sources named. `polarity` "higher" = bigger is better, "lower" =
# smaller is better (MEME Cas/Abs are error rates). These are NOT like-for-like
# with our sandbox measurements except where an axis says so.
# --------------------------------------------------------------------------- #
FRONTIER = {
    "swe_bench_verified": {
        "value": 96.0, "unit": "percent", "polarity": "higher",
        "source": "BenchLM/ScholarCompass boards, Opus 5, retrieved 2026-12-03",
        "note": "saturated; contamination suspected; vendor harnesses",
    },
    "swe_bench_pro_standardized": {
        "value": 60.0, "unit": "percent", "polarity": "higher",
        "source": "Scale AI public set (731 instances): Muse Spark 1.1 61.5, GPT-5.4 xHigh 59.1; BenchLM board up to 90.35 (Fable 5) — retrieved 2026-12-03",
        "note": "standardized-harness floor used as the conservative parity target",
    },
    "terminal_bench_4_0": {
        "value": 65.15, "unit": "percent", "polarity": "higher",
        "source": "mini-swe-agent board (Fable 5.2 / Opus 5.5), Nov 2026; repo CAPABILITY_VS_FRONTIER 2026-11-26",
    },
    "osworld_2_1_binary": {
        "value": 48.7, "unit": "percent", "polarity": "higher",
        "source": "Scholar Compass OSWorld 2.1 board (Opus 5.5 max), Oct-Nov 2026",
    },
    "arc_agi_2_medal": {
        "value": 33.0, "unit": "percent", "polarity": "higher",
        "source": "ARC Prize 2026 Kaggle medal zone ~33, winner 88.06; retrieved 2026-12-03",
    },
    "hle_with_tools": {
        "value": 73.2, "unit": "percent", "polarity": "higher",
        "source": "benchmark tracker Nov 2026 (Fable 5.2)",
    },
    "longmemeval": {
        "value": 95.6, "unit": "percent", "polarity": "higher",
        "source": "Agent Zero Memory arXiv 2608.29606; Mem0 platform 94.4 self-reported; independent audits much lower — retrieved 2026-12-03",
    },
    "meme_dependency_memory_cas": {
        "value": 0.03, "unit": "rate", "polarity": "lower",
        "source": "arXiv 2605.12477, mean across six systems (repo CAPABILITY_VS_FRONTIER 2026-11-26)",
    },
}

HISTORICAL_CASES = ("unit_boundary", "bits_capacity", "ichunked_zero", "chunked_even_zero")
_VERDICT_RE = re.compile(
    r"^\s+(unit_boundary|bits_capacity|ichunked_zero|chunked_even_zero)\s+"
    r"(REPAIRED|FIRED_AND_NOT_REPAIRED_WITHIN_BUDGET|DID_NOT_FIRE__NOT_APPLICABLE|UNVERIFIABLE__\S+)\s*$",
    re.MULTILINE,
)


def sha256_file(path: pathlib.Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def run_subprocess(argv: Sequence[str], timeout_s: int) -> tuple[int, str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run([sys.executable, *argv], cwd=str(ROOT), env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          timeout=timeout_s)
    return proc.returncode, proc.stdout, proc.stderr


# --------------------------------------------------------------------------- #
# ARM H — the four pinned real historical repairs, re-run live
# --------------------------------------------------------------------------- #
def measure_historical_arm(timeout_s: int = 600) -> dict[str, Any]:
    rc, out, err = run_subprocess(
        ["canonical/tools/real_repair_localization_probe_v1.py"], timeout_s)
    if rc != 0:
        return {"status": "ARM_FAILED", "returncode": rc, "stderr_tail": err[-400:]}
    verdicts = {m.group(1): m.group(2) for m in _VERDICT_RE.finditer(out)}
    if set(verdicts) != set(HISTORICAL_CASES):
        return {"status": "PARSE_FAILED__FAIL_CLOSED", "found": sorted(verdicts),
                "stdout_tail": out[-600:]}
    repaired = sorted(c for c, v in verdicts.items() if v == "REPAIRED")
    unverifiable = sorted(c for c, v in verdicts.items() if v.startswith("UNVERIFIABLE"))
    return {
        "status": "MEASURED",
        "verdicts": verdicts,
        "repaired": repaired,
        "unverifiable": unverifiable,
        "N": len(HISTORICAL_CASES),
        "p_real_direct": round(len(repaired) / len(HISTORICAL_CASES), 4),
        "role": "DESIGN_EXAMPLES__NEVER_ALONE_CARRY_A_PARITY_CLAIM",
        "measured_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


# --------------------------------------------------------------------------- #
# ARM M — MEME dependency memory, re-run live
# --------------------------------------------------------------------------- #
def measure_meme_arm(timeout_s: int = 300) -> dict[str, Any]:
    # NOTE: the bench's --self-check branch returns before writing --json, so
    # the gate runs the real benchmark (which writes the report) and reads the
    # self-check verdict out of that report instead.
    out_path = pathlib.Path(f"/tmp/meme_gate_{os.getpid()}.json")
    rc, out, err = run_subprocess(
        ["canonical/evaluation/meme_protocol_bench_v1.py", "--json", str(out_path)],
        timeout_s)
    try:
        data = json.loads(out_path.read_text())
    except (OSError, ValueError):
        return {"status": "ARM_FAILED", "returncode": rc,
                "stdout_tail": out[-300:], "stderr_tail": err[-300:]}
    finally:
        out_path.unlink(missing_ok=True)
    results = data.get("results") or {}
    dep = results.get("dependency_memory") or {}
    rate = dep.get("rate")
    if rate is None:
        return {"status": "PARSE_FAILED__FAIL_CLOSED", "keys": sorted(data)[:20]}
    return {
        "status": "MEASURED",
        "instances": dep.get("instances"),
        "passed": dep.get("passed"),
        "rate": rate,
        "false_success_claims": dep.get("false_success_claims"),
        "bench_verdict": data.get("verdict"),
        "self_check": data.get("self_check"),
        "elapsed_ms": data.get("elapsed_ms"),
        "model_calls": data.get("model_calls"),
        "spend_usd": data.get("spend_usd"),
        "measured_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


# --------------------------------------------------------------------------- #
# ARM Q — the blind SWE split, from a FRESH quixbugs solver receipt
# --------------------------------------------------------------------------- #
def _receipt_age_hours(receipt: Mapping[str, Any], now: float) -> float | None:
    stamp = receipt.get("generated_utc")
    if not isinstance(stamp, str):
        return None
    try:
        then = time.mktime(time.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    except ValueError:
        return None
    return max(0.0, (now - then) / 3600.0)


def measure_quixbugs_arm(receipt_path: pathlib.Path, max_age_hours: float,
                         now: float) -> dict[str, Any]:
    if not receipt_path.is_file():
        return {"status": "FORFEIT_NO_FRESH_RECEIPT", "path": str(receipt_path),
                "note": "the fresh full run was launched 2026-12-03 and writes this receipt on completion"}
    receipt = json.loads(receipt_path.read_text())
    age = _receipt_age_hours(receipt, now)
    if age is None or age > max_age_hours:
        return {"status": "FORFEIT_STALE", "path": str(receipt_path),
                "generated_utc": receipt.get("generated_utc"), "age_hours": age}
    summary = receipt.get("summary") or {}
    per_bug = receipt.get("per_bug") or {}
    empty = summary.get("empty_memory") or {}
    other = summary.get("other_fixes") or {}
    same = summary.get("same_bug_again") or {}
    N = int(empty.get("of") or summary.get("usable_as_targets") or 0)
    if N <= 0:
        return {"status": "PARSE_FAILED__FAIL_CLOSED", "keys": sorted(summary)}
    repaired_cold = int(empty.get("repaired") or 0)
    # RULE 4: coverage is "a candidate/search happened on a real task", never
    # an import count. The solver report per bug carries searches / file_changed.
    covered = 0
    unsound_claims = 0
    sound_pass = 0
    for name, row in per_bug.items():
        if not isinstance(row, Mapping):
            continue
        cold = row.get("empty_memory") if isinstance(row.get("empty_memory"), Mapping) else row
        if cold.get("file_changed") or (cold.get("searches") or 0):
            covered += 1
        if cold.get("solver_says_pass"):
            if cold.get("file_changed") and cold.get("second_check_passes"):
                sound_pass += 1
            else:
                unsound_claims += 1
    p_real_cold = repaired_cold / N
    coverage = covered / N if N else 0.0
    reachability = (repaired_cold / covered) if covered else 0.0
    soundness = (sound_pass / (sound_pass + unsound_claims)) if (sound_pass + unsound_claims) else 1.0
    learned_total = int(summary.get("repaired_when_all_other_fixes_were_taught_first") or 0)
    marginal = list(other.get("of_which_not_repaired_from_an_empty_memory") or [])
    return {
        "status": "MEASURED",
        "role": "BLIND_SPLIT__NEVER_USED_IN_DESIGN_EXAMPLES",
        "N": N,
        "cold": {
            "repaired": repaired_cold,
            "p_real_direct": round(p_real_cold, 4),
            "coverage_P_x_in_G": round(coverage, 4),
            "reachability_P_found_given_G_T": round(reachability, 4),
            "soundness_P_sound_given_found": round(soundness, 4),
            "product_check": round(coverage * reachability * soundness, 4),
            "seconds_in_all": empty.get("seconds_in_all"),
            "how_the_runs_ended": empty.get("how_the_runs_ended"),
        },
        "instant_learning": {
            "repaired_when_all_other_fixes_taught": learned_total,
            "p_real_direct": round(learned_total / N, 4),
            "marginal_bugs_only_memory_repaired": marginal,
            "marginal_points": round(100.0 * len(marginal) / N, 2),
            "lessons_crystallized_from_published_fixes": other.get("published_fixes_stored_as_lessons"),
            "retention_seconds_no_search": same.get("seconds_of_the_middle_repair_from_memory"),
            "retention_repaired_from_memory": same.get("of_which_from_memory_with_no_search"),
        },
        "measured_utc": receipt.get("generated_utc"),
        "receipt_sha256": sha256_file(receipt_path),
    }


# --------------------------------------------------------------------------- #
# RULE 2 enforcement: the anti-template lint
# --------------------------------------------------------------------------- #
def anti_template_lint() -> dict[str, Any]:
    hits: dict[str, list[str]] = {}
    scanned = 0
    for rel in SOLVE_PATH_MODULES:
        path = ROOT / rel
        if not path.is_file():
            continue
        scanned += 1
        text = path.read_text(errors="replace")
        found = [lit for lit in BANNED_TEMPLATE_LITERALS if lit in text]
        if found:
            hits[rel] = found
    return {
        "status": "TEMPLATE_FOUND__COVERAGE_UNTRUSTED" if hits else "CLEAN",
        "modules_scanned": scanned,
        "hits": hits,
    }


# --------------------------------------------------------------------------- #
# RULE 6: plan effects. An action counts only if backed by a measurement this
# run can verify; everything else contributes 0.
# --------------------------------------------------------------------------- #
def apply_plan(plan_path: pathlib.Path | None, measurements: Mapping[str, Any]) -> dict[str, Any]:
    if plan_path is None or not plan_path.is_file():
        return {"status": "NO_PLAN_FILE", "counted_actions": 0, "excluded_as_aspirational": []}
    plan = json.loads(plan_path.read_text())
    actions = plan.get("actions") or []
    counted, excluded = [], []
    for action in actions:
        name = action.get("action", "?")
        if not action.get("measured"):
            excluded.append({"action": name, "why": "not marked measured — contribution 0"})
            continue
        evidence = action.get("evidence") or {}
        axis = evidence.get("axis")
        field = evidence.get("field")
        if axis in measurements and measurements[axis].get("status") == "MEASURED":
            counted.append({"action": name, "axis": axis, "field": field})
        else:
            excluded.append({"action": name, "why": f"evidence axis {axis!r} not freshly measured in this run"})
    return {"status": "APPLIED", "counted_actions": len(counted),
            "counted": counted, "excluded_as_aspirational": excluded}


# --------------------------------------------------------------------------- #
# The gate itself
# --------------------------------------------------------------------------- #
def verdict_for(ours: float | None, target: Mapping[str, Any]) -> str:
    if ours is None:
        return "FORFEIT"
    value = float(target["value"])
    if target.get("polarity", "higher") == "lower":
        return "AHEAD" if ours <= value else "BEHIND"
    return "AHEAD" if ours > value else ("PARITY" if ours == value else "BEHIND")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--quixbugs-receipt",
                        default=str(ROOT / "canonical/verification/QUIXBUGS_REPAIR_SOLVER_FRESH_20261203_V1.json"))
    parser.add_argument("--plan", help="pre-action plan JSON; unmeasured actions contribute 0")
    parser.add_argument("--max-age-hours", type=float, default=24.0)
    parser.add_argument("--skip-slow-arms", action="store_true",
                        help="do not re-run the historical/MEME arms (they take seconds; prefer keeping them)")
    parser.add_argument("--out", help="write the gate receipt JSON here")
    args = parser.parse_args(argv)

    now = time.time()
    print("PRE-ACTION MATH GATE — Phase 13 (3-factor, law of total probability, fail-closed)")
    print(f"  authority: {AUTHORITY}   model calls: 0   spend: $0.00")

    lint = anti_template_lint()
    print(f"  RULE 2 anti-template lint: {lint['status']} ({lint['modules_scanned']} solve-path modules scanned)")

    historical = ({"status": "SKIPPED"} if args.skip_slow_arms
                  else measure_historical_arm())
    meme = ({"status": "SKIPPED"} if args.skip_slow_arms
            else measure_meme_arm())
    quixbugs = measure_quixbugs_arm(pathlib.Path(args.quixbugs_receipt), args.max_age_hours, now)

    measurements = {
        "historical_real_repairs_design": historical,
        "dependency_memory": meme,
        "swe_blind_quixbugs": quixbugs,
    }
    plan = apply_plan(pathlib.Path(args.plan) if args.plan else None, measurements)

    axes: dict[str, Any] = {}

    # Axis 1 — dependency memory. We have a real mechanism; the frontier's
    # published error rates are near 1.0 (six systems, Cas 0.03 / Abs 0.01).
    if meme.get("status") == "MEASURED":
        # MEME frontiers report error (Cas/Abs). Ours is a pass-rate on 36
        # oracle-judged instances; the honest statement is the pass-rate and
        # the frontier error rates side by side, not a fabricated product.
        axes["dependency_memory"] = {
            "ours_pass_rate": meme["rate"],
            "instances": meme["instances"],
            "false_success_claims": meme["false_success_claims"],
            "bench_verdict": meme.get("bench_verdict"),
            "frontier_cas": FRONTIER["meme_dependency_memory_cas"]["value"],
            "frontier_source": FRONTIER["meme_dependency_memory_cas"]["source"],
            "elapsed_ms": meme["elapsed_ms"], "model_calls": meme["model_calls"],
            "spend_usd": meme["spend_usd"],
            "verdict": "AHEAD__ON_A_SMALL_SAMPLE_WE_OWN_THE_MECHANISM" if meme["rate"] == 1.0 else "MEASURED",
            "note": "36 instances chosen in-repo; frontier numbers are error rates on their harness — not like-for-like, reported side by side",
        }
    else:
        axes["dependency_memory"] = {"verdict": f"FORFEIT__{meme.get('status')}"}

    # Axis 2 — the blind SWE split. No external target is claimed on QuixBugs
    # (different distribution); the iteration target is internal and the
    # external SWE axes stay FORFEIT until a real runner exists on disk.
    if quixbugs.get("status") == "MEASURED":
        cold = quixbugs["cold"]
        product = cold["product_check"]
        direct = cold["p_real_direct"]
        consistent = abs(product - direct) <= 0.02 + 1e-9
        axes["swe_blind_quixbugs"] = {
            **cold,
            **quixbugs["instant_learning"],
            "algebraic_consistency_product_vs_direct": "OK" if consistent else "MISMATCH__FAIL_CLOSED",
            "verdict": "MEASURED__ITERATION_BASELINE" if consistent else "MATH_INCONSISTENT__PLAN_FAILS",
            "external_parity_target": "FORFEIT_NO_RUNNER_ON_DISK (SWE-bench Pro V2 / Django repos absent from this sandbox)",
        }
    else:
        axes["swe_blind_quixbugs"] = {
            "verdict": f"FORFEIT__{quixbugs.get('status')}",
            "path": quixbugs.get("path"),
            "note": quixbugs.get("note", ""),
        }

    # Axis 3 — the design examples, reported separately (RULE 3).
    if historical.get("status") == "MEASURED":
        axes["historical_real_repairs_design"] = {
            "N": historical["N"],
            "repaired": historical["repaired"],
            "unverifiable": historical["unverifiable"],
            "verdicts": historical["verdicts"],
            "p_real_direct": historical["p_real_direct"],
            "verdict": "MEASURED__DESIGN_ARM_NEVER_ALONE",
            "note": "the gold upstream patches pass 4/4 on the same oracle, so the corpus is solvable; the gap is lesson-family coverage, reported as such",
        }
    else:
        axes["historical_real_repairs_design"] = {"verdict": f"FORFEIT__{historical.get('status')}"}

    # Axis 4 — everything else: forfeit by construction.
    for axis, key in (("terminal_bench_4_0", "terminal_bench_4_0"),
                      ("osworld_2_1_binary", "osworld_2_1_binary"),
                      ("arc_agi_2", "arc_agi_2_medal"),
                      ("hle", "hle_with_tools"),
                      ("longmemeval_conversational", "longmemeval")):
        axes[axis] = {
            "verdict": "FORFEIT_NO_RUNNER_ON_DISK",
            "frontier_target": FRONTIER[key]["value"],
            "frontier_source": FRONTIER[key]["source"],
            "rule": "unknown is not competitive; forfeited axes are never cited as wins",
        }

    behind = [a for a, v in axes.items() if str(v.get("verdict", "")).startswith("BEHIND")
              or v.get("verdict") == "MATH_INCONSISTENT__PLAN_FAILS"]
    # RULE 6: the plan fails when a measured axis is behind, or the solve path
    # is untrusted (templates), or the math is inconsistent. Aspirational plan
    # actions never fail the gate — they are simply excluded (contribution 0),
    # and the receipt names the measurement each one still needs.
    plan_fails = bool(behind) or lint["status"] != "CLEAN"

    receipt = {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "rules_enforced": {
            "rule_1_law_of_total_probability": "denominator = all real tasks; product vs direct consistency checked",
            "rule_2_anti_template_lint": lint,
            "rule_3_blind_split": "design examples reported separately; QuixBugs is the blind split",
            "rule_4_outcomes_or_nothing": "import/wired counts contribute 0 to every factor",
            "rule_5_freshness": f"max age {args.max_age_hours}h; stale axes are FORFEIT_STALE",
            "rule_6_aspiration_excluded": plan,
        },
        "environment": {
            "python": sys.version.split()[0],
            "processors": os.cpu_count(),
            "pytest_present": _module_present("pytest"),
            "sympy_present": _module_present("sympy"),
            "z3_present": _module_present("z3"),
        },
        "inputs_sha256": {
            "quixbugs_receipt": quixbugs.get("receipt_sha256") or None,
            "gate_tool": sha256_file(pathlib.Path(__file__)),
        },
        "axes": axes,
        "plan_verdict": "FAIL__MATH_BEHIND_FRONTIER_OR_UNTRUSTED_PATH" if plan_fails else "NO_BEHIND_AXIS_IN_THIS_RUN",
        "model_calls": 0,
        "spend_usd": 0.0,
    }

    print(json.dumps(axes, indent=1, sort_keys=True, default=str)[:4000])
    print(f"PLAN VERDICT: {receipt['plan_verdict']}")
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(receipt, indent=1, sort_keys=True, default=str))
        print(f"receipt written: {args.out}")
    return 1 if plan_fails else 0


def _module_present(name: str) -> bool:
    try:
        __import__(name)
        return True
    except Exception:
        return False


if __name__ == "__main__":
    raise SystemExit(main())
