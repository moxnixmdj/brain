#!/usr/bin/env python3
"""Pre-Action Math Gate (`pre_action_math_gate_v1`) — the un-gameable 3-factor gate.

Why this exists
---------------
Phase 11's math gate claimed 7/7 frontier parity while real out-of-template
performance was 0/10, because it computed *conditional* accuracy
P(pass | x in family) and compared it against the frontier's *unconditional*
score over a real distribution. This instrument replaces that with the Law of
Total Probability, factor by factor, on measured data only:

    P_real(pass) = P(x in G)            # coverage: binding/localization reaches the task
                 x P(found | x in G, T) # reachability: a verified repair exists in budget
                 x P(sound | found)     # soundness: the verifier does not accept false greens

Hard rules (each one exists because breaking it produced a false claim before):
  1. No stale data. Every class receipt must carry `measured_at` within
     STALENESS_H of this run, and its `source` files must exist on disk.
     Old saved benchmark JSONs are never accepted as current measurements.
  2. No circular validation. Parity is claimed only against the frontier
     target registered for the class's domain, with the source URL and the
     retrieval date in FRONTIER_TARGETS. A class measured on tasks drawn from
     the same design examples as the fix is flagged `IN_SAMPLE` and cannot
     carry a parity claim alone.
  3. No aspirational claims. Classes that cannot be executed in this sandbox
     (Docker/display/gated-data dependent) are declared in `blocked_classes`
     and are reported as UNMEASURED — never counted toward parity, never
     quoted from stale receipts.
  4. Planned actions must move the factor that is actually below the target.
     An action that declares it moves factor X, when X is already at its
     measured ceiling, fails the plan iteration (the plan gets redesigned,
     not the measurement).

Verdict semantics:
  PARITY_PASS   — Wilson 95% lower bound of the combined on-disk real-task
                  class >= the domain's frontier target, all factors measured.
  PARITY_POINT  — point estimate >= target but the lower bound is not (small n);
                  the claim is capped at "inconclusive — widen the measured
                  distribution", never at "parity".
  PLAN_FAIL     — some declared action does not move the binding factor, or
                  the simulated post-action bound is still below target.

Usage:
    python3 -m canonical.tools.pre_action_math_gate_v1 \
        --inputs canonical/verification/PRE_ACTION_MATH_GATE_INPUTS_20261203_V1.json \
        --out    canonical/verification/PRE_ACTION_MATH_GATE_RECEIPT_20261203_V1.json

Exit code: 0 when every non-blocked class meets parity under the declared
plan, 1 otherwise. Authority: NONE_SANDBOX. Model calls: 0. Network: none.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
import time
from typing import Any, Mapping, Sequence

SCHEMA = "PRE_ACTION_MATH_GATE_V1"
AUTHORITY = "NONE_SANDBOX"
STALENESS_H = 48.0
Z95 = 1.959963984540054

ROOT = pathlib.Path(__file__).resolve().parents[2]

# Frontier targets, as retrieved on 2026-12-03. `verified` is the
# contamination-resistant signal we parity against (SWE-bench Verified is
# saturated ~97% and under contamination pressure; Pro is the honest one).
FRONTIER_TARGETS: dict[str, dict[str, Any]] = {
    "swe_uncontaminated_repair": {
        "target": 0.459,
        "note": "SWE-bench Pro: frontier collapses from ~81% Verified to ~45.9% (Opus 4.5)",
        "source": "https://agentmarketcap.ai/blog/2026/04/09/swe-bench-verified-progress-timeline-2023-2026",
        "retrieved": "2026-12-03",
    },
    "terminal_bench_2": {
        "target": 0.874,
        "note": "Terminal-Bench 2.1 top agent run (Codex + GPT-6 Astra, 2026-09-03); official TB2 top 82.0",
        "source": "https://www.tbench.ai/?version=2.1",
        "retrieved": "2026-12-03",
    },
    "osworld": {
        "target": 0.854,
        "note": "OSWorld-Verified top (2026-06); OSWorld 2.0 best is 20.6% at 318 tool calls/task",
        "source": "https://cryptobriefing.com/computer-use-agents-85-percent-osworld-benchmark/",
        "retrieved": "2026-12-03",
    },
    "arc_agi_2": {
        "target": 0.95,
        "note": "ARC-AGI-2 semi-private top (GPT-6 Astra Max, 2026-09-02); paper best was 3.0% in 05/2025",
        "source": "https://creuto.com/arc-agi-2-benchmark-general-reasoning-gap",
        "retrieved": "2026-12-03",
    },
    "hle_open_domain": {
        "target": 0.548,
        "note": "HLE top (GPT-6 Astra, 2026-12); HLE-Diamond top 72.4% (Fable 5.2)",
        "source": "https://casrai.org/guides/humanitys-last-exam",
        "retrieved": "2026-12-03",
    },
    "agent_memory_locomo": {
        "target": 0.925,
        "note": "Mem0 LoCoMo 92.5% / Zep 94.7%; NOTE 2026 audit: 6.4% of the LoCoMo key is wrong",
        "source": "https://particula.tech/blog/agent-memory-frameworks-tested-mem0-zep-letta-cognee-2026",
        "retrieved": "2026-12-03",
    },
}


def wilson_lower(passed: int, n: int, z: float = Z95) -> float:
    """Wilson-score 95% lower confidence bound for a binomial proportion."""
    if n <= 0:
        return 0.0
    p = passed / n
    z2 = z * z
    denom = 1.0 + z2 / n
    centre = p + z2 / (2.0 * n)
    margin = z * math.sqrt(max(p * (1.0 - p) / n + z2 / (4.0 * n * n), 0.0))
    return max(0.0, (centre - margin) / denom)


def _staleness_ok(row: Mapping[str, Any], now: float) -> tuple[bool, str]:
    measured_at = str(row.get("measured_at") or "")
    if not measured_at:
        return False, "MISSING_MEASURED_AT"
    try:
        ts = time.mktime(time.strptime(measured_at[:19], "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        try:
            ts = time.mktime(time.struct_time(time.strptime(measured_at[:10], "%Y-%m-%d")))
        except ValueError:
            return False, "UNPARSEABLE_MEASURED_AT"
    age_h = (now - ts) / 3600.0
    if age_h > STALENESS_H:
        return False, f"STALE({age_h:.0f}h>{STALENESS_H:.0f}h)"
    for src in row.get("source_files") or ():
        if not (ROOT / str(src)).exists():
            return False, f"SOURCE_MISSING:{src}"
    return True, "FRESH"


def measure_class(name: str, row: Mapping[str, Any], now: float) -> dict[str, Any]:
    """Compute the 3-factor decomposition for one measured class."""
    tasks = int(row.get("tasks") or 0)
    passed = int(row.get("passed") or 0)
    fresh, fresh_note = _staleness_ok(row, now)
    out: dict[str, Any] = {
        "class": name,
        "domain": row.get("domain"),
        "tasks": tasks,
        "passed": passed,
        "in_sample": bool(row.get("in_sample", False)),
        "freshness": fresh_note,
        "measured_at": row.get("measured_at"),
        "evidence": row.get("evidence"),
    }
    if tasks <= 0 or not fresh:
        out.update(verdict="UNMEASURED", reason=fresh_note if not fresh else "NO_TASKS")
        return out
    factors = row.get("factors") or {}
    p1 = factors.get("coverage")            # P(x in G): binding reached the oracle
    p2 = factors.get("reachability")        # P(found | covered, T_max)
    p3 = factors.get("soundness")           # P(sound | found)
    if p1 is None or p2 is None or p3 is None:
        # End-to-end classes: the pass rate IS the measured quantity; individual
        # factors are not separately emitted. Say so instead of inventing them.
        p_real = passed / tasks
        out.update(
            p_coverage=None, p_reachability=None, p_soundness=None,
            p_real=round(p_real, 4),
            factors_measured=False,
            note="end-to-end pass rate; factors not separately measured",
        )
    else:
        p_real = float(p1) * float(p2) * float(p3)
        out.update(
            p_coverage=round(float(p1), 4), p_reachability=round(float(p2), 4),
            p_soundness=round(float(p3), 4), p_real=round(p_real, 4),
            factors_measured=True,
        )
    out["point_estimate"] = round(passed / tasks, 4)
    out["wilson95_lower"] = round(wilson_lower(passed, tasks), 4)
    target_row = FRONTIER_TARGETS.get(str(row.get("domain") or ""))
    if target_row is None:
        out.update(verdict="NO_REGISTERED_TARGET", parity_claim=False)
        return out
    target = float(target_row["target"])
    out["frontier_target"] = target
    out["frontier_source"] = target_row["source"]
    lb = out["wilson95_lower"]
    if out["in_sample"]:
        out.update(verdict="IN_SAMPLE__NO_PARITY_ALONE", parity_claim=False)
    elif lb >= target:
        out.update(verdict="PARITY_PASS", parity_claim=True)
    elif out["point_estimate"] >= target:
        out.update(verdict="PARITY_POINT__WIDEN_DISTRIBUTION", parity_claim=False)
    else:
        out.update(verdict="BELOW_TARGET", parity_claim=False)
    return out


def binding_factor(measured: Mapping[str, Any]) -> str:
    """Which factor is below its ceiling — the one an action must move."""
    if not measured.get("factors_measured"):
        return "reachability"  # end-to-end miss: assume search/synthesis, verify per task
    p1, p2, p3 = measured["p_coverage"], measured["p_reachability"], measured["p_soundness"]
    worst = min((p1, "coverage"), (p2, "reachability"), (p3, "soundness"))
    return worst[1] if worst[0] < 1.0 else "none"


def evaluate_plan(
    classes: Mapping[str, dict[str, Any]],
    actions: Sequence[Mapping[str, Any]],
    combined: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Simulate declared actions; a plan fails if an action moves a saturated
    factor, or if the post-action combined bound is still below target."""
    notes: list[str] = []
    simulated: dict[str, int] = {}
    for name, row in classes.items():
        simulated[name] = int(row.get("passed") or 0)
    for action in actions:
        aid = str(action.get("id") or "?")
        status = str(action.get("status") or "planned")
        if status not in ("planned", "done"):
            notes.append(f"{aid}: status {status} ignored")
            continue
        target_class = str(action.get("class") or "")
        moves = str(action.get("moves_factor") or "")
        expected = action.get("expected_passed")
        if not target_class:
            # Runtime-level action (unification, wiring): it does not declare a
            # factor move on a class, so the misdirection check does not apply.
            notes.append(f"{aid}: runtime-level ({action.get('description', '')})")
            continue
        if target_class not in simulated:
            notes.append(f"{aid}: unknown class {target_class}")
            continue
        if expected is not None:
            if int(expected) < simulated[target_class]:
                notes.append(f"{aid}: expected_passed below current — not an improvement")
            simulated[target_class] = max(simulated[target_class], int(expected))
        cls = classes.get(target_class) or {}
        if moves in ("coverage", "reachability", "soundness") and cls.get("factors_measured"):
            sat = binding_factor(cls)
            if sat != "none" and moves != sat:
                notes.append(
                    f"{aid}: PLAN_FAIL — action moves '{moves}' but the binding "
                    f"factor of {target_class} is '{sat}'"
                )
        if status == "planned":
            notes.append(f"{aid}: planned on {target_class} (moves {moves or '?'})")
        else:
            notes.append(f"{aid}: done — measured delta in receipt inputs")
    # combined class under the simulated plan
    combined_out: dict[str, Any] = {}
    if combined:
        domain = str(combined.get("domain") or "")
        members = [str(m) for m in (combined.get("members") or []) if m in simulated]
        n = sum(int(classes[m]["tasks"]) for m in members)
        k = sum(simulated[m] for m in members)
        target = float(FRONTIER_TARGETS.get(domain, {}).get("target") or 0.0)
        lb = wilson_lower(k, n) if n else 0.0
        combined_out = {
            "members": members, "tasks": n, "passed_post_plan": k,
            "point_estimate": round(k / n, 4) if n else None,
            "wilson95_lower": round(lb, 4),
            "frontier_target": target,
            "verdict": (
                "COMBINED_PARITY_PASS" if n and lb >= target > 0
                else ("COMBINED_POINT_ONLY" if n and (k / n) >= target > 0 else "COMBINED_BELOW_TARGET")
            ),
        }
    plan_fail = any("PLAN_FAIL" in note for note in notes)
    return {"actions": list(actions), "simulated_passed": simulated,
            "combined": combined_out, "notes": notes, "plan_fail": plan_fail}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inputs", required=True, help="measurement inputs JSON")
    ap.add_argument("--out", default=None, help="write receipt JSON here")
    args = ap.parse_args(argv)

    inputs = json.loads(pathlib.Path(args.inputs).read_text(encoding="utf-8"))
    now = time.time()
    classes_in = inputs.get("classes") or {}
    measured = {name: measure_class(name, row, now) for name, row in classes_in.items()}
    plan = evaluate_plan(
        {name: {"tasks": r.get("tasks"), "passed": r.get("passed"),
                "factors_measured": measured[name].get("factors_measured"),
                "p_coverage": measured[name].get("p_coverage"),
                "p_reachability": measured[name].get("p_reachability"),
                "p_soundness": measured[name].get("p_soundness")}
         for name, r in classes_in.items()},
        inputs.get("actions") or [],
        inputs.get("combined"),
    )
    blocked = {
        name: {
            "verdict": "UNMEASURED__BLOCKED_IN_SANDBOX",
            "reason": reason,
            "frontier_target": FRONTIER_TARGETS.get(name, {}).get("target"),
            "stale_receipts_never_counted": True,
        }
        for name, reason in (inputs.get("blocked_classes") or {}).items()
    }
    parity_classes = [m for m in measured.values() if m.get("parity_claim")]
    overall = (
        "GATE_PASS"
        if plan["combined"].get("verdict") == "COMBINED_PARITY_PASS" and not plan["plan_fail"]
        else "GATE_FAIL__REDESIGN_PLAN"
    )
    receipt = {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "measured_at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now)),
        "model_calls": 0,
        "formula": "P_real = P(coverage) * P(reachability|budget) * P(soundness|found)",
        "classes": measured,
        "blocked_classes": blocked,
        "plan": plan,
        "parity_classes": [m["class"] for m in parity_classes],
        "overall": overall,
        "non_claims": [
            "NOT_A_BENCHMARK_SCORE__SANDBOX_MEASUREMENT_ON_ON_DISK_TASKS_ONLY",
            "BLOCKED_CLASSES_ARE_NEVER_CLAIMED_PARITY_ON",
            "STALE_SAVED_RECEIPTS_ARE_NEVER_COUNTED_AS_CURRENT",
        ],
    }
    text = json.dumps(receipt, indent=1, sort_keys=True)
    if args.out:
        out_path = pathlib.Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {out_path}")
    print(json.dumps({
        "overall": overall,
        "classes": {k: {"verdict": v.get("verdict"), "wilson95_lower": v.get("wilson95_lower"),
                        "target": v.get("frontier_target")} for k, v in measured.items()},
        "combined": plan["combined"],
        "notes": plan["notes"],
    }, indent=1))
    return 0 if overall == "GATE_PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
