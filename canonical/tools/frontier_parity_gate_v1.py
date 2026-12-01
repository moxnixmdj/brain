#!/usr/bin/env python3
"""Frontier parity gate v1: price a plan BEFORE building it, on unconditional factors.

Why this file exists
--------------------
The Phase-11 gate that reported ``7/7 frontier parity`` was wrong for one
reason: it computed ``P(pass | x in our templates)`` and compared it with the
frontier's ``P(pass | x ~ D)``.  Two different quantities.  The honest object
is a product over *unconditional* factors, because a task has to survive every
stage of the pipeline, not one:

    P(task) = C * R * S

    C  coverage   P(the world attached to the task contains what the fix needs,
                    and the ask is parsed against that world)
    R  reach      P(a candidate that satisfies the target obligation is produced
                    inside the time budget | C)
    S  soundness  P(that candidate survives admission and is the one submitted |
                    R)

Each factor is a file on disk with a pointer into it.  A factor with no
receipt is ``UNMEASURED`` -- never a default, never a guess, and any plan that
depends on one is REJECTED with the name of the experiment that would measure
it.  That is the anti-circularity rule made mechanical rather than promised.

The gate does three things and nothing else:

1. **Reproduces the end-to-end number from the factors.**  If the product does
   not land near the measured end-to-end rate, the factorization is wrong and
   the gate says so instead of blessing a plan.  (This is the check Phase 11
   did not have.)
2. **Solves for the minimal plan.**  Given the frontier target and a declared
   ceiling per factor, it enumerates every subset of factors, asks what
   multiplier that subset needs to reach the target with the rest at ceiling,
   and returns the smallest subset that is reachable.  Fewer parts wins, in the
   only sense that can be checked: fewer factors moved.
3. **Ranks the binding constraint.**  In a product every factor has elasticity
   one, so the factor furthest below what it must be is the only one worth
   spending on.  Improving any other factor while that one is the smallest is
   provably wasted effort.

Usage::

    python3 canonical/tools/frontier_parity_gate_v1.py
    python3 canonical/tools/frontier_parity_gate_v1.py --json out.json

Reads receipts; runs nothing it prices; writes nothing unless ``--json``.
Authority NONE: this is arithmetic over numbers other rounds measured.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from itertools import combinations
from pathlib import Path
from typing import Any, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[2]
VERIFICATION = "canonical/verification"

SCHEMA = "BRAIN_FRONTIER_PARITY_GATE_V1"

# ---------------------------------------------------------------------------
# Factors.  Every one is a pointer into a receipt on disk.  The value is not
# stored here: it is read, so a receipt that changes changes the gate.
# ---------------------------------------------------------------------------
FACTOR_SOURCES: dict[str, dict[str, Any]] = {
    "C_task_has_a_candidate": {
        "source": f"{VERIFICATION}/WHERE_THE_SWE_BENCH_LOSS_IS_20261124_V1.json",
        "pointer": "the_decomposition_measured_here/share_with_a_candidate",
        "kind": "direct",
        "meaning": "share of real tasks for which at least one candidate patch exists",
    },
    "C_ask_is_parsed": {
        "source": f"{VERIFICATION}/IS_THE_GATE_MEASURING_THE_TASK_20261124_V1.json",
        "pointer": "summary/A_shipped_gate/mean_coverage",
        "kind": "direct",
        "meaning": "mean coverage of a real issue's ask by the shipped gate",
    },
    "R_candidate_satisfies_target": {
        "source": f"{VERIFICATION}/WHERE_THE_SWE_BENCH_LOSS_IS_20261124_V1.json",
        "pointer": (
            "the_second_failure_mode_measured_here/"
            "tasks_with_a_candidate_that_makes_the_target_test_pass"
        ),
        "kind": "ratio_over",
        "denominator_pointer": "the_decomposition_measured_here/tasks_with_a_candidate",
        "meaning": "of tasks with a candidate, share where some candidate passes the target test",
    },
    "S_admission_keeps_the_fix": {
        "source": f"{VERIFICATION}/WHERE_THE_SWE_BENCH_LOSS_IS_20261124_V1.json",
        "pointer": (
            "the_second_failure_mode_measured_here/"
            "tasks_with_a_candidate_that_makes_the_target_test_pass"
        ),
        "kind": "minus_then_over_same",
        "subtract_pointer": "the_second_failure_mode_measured_here/of_those_unresolved",
        "meaning": "of tasks whose candidate passed the target test, share that resolved",
    },
    "P_end_to_end_measured": {
        "source": f"{VERIFICATION}/WHERE_THE_SWE_BENCH_LOSS_IS_20261124_V1.json",
        "pointer": "the_decomposition_measured_here/candidates_that_resolve",
        "kind": "ratio_over",
        "denominator_pointer": "the_decomposition_measured_here/tasks_in_the_run",
        "meaning": "measured end-to-end task resolve rate (the gate must reproduce this)",
    },
    "p_one_action_correct": {
        "source": f"{VERIFICATION}/CAPABILITY_LAW_20261116_V1.json",
        "pointer": "operating_point/p_correct",
        "kind": "direct",
        "meaning": "measured P(correct | one shell action) = determined x seen",
    },
    "store_exact_recall": {
        "source": f"{VERIFICATION}/SKILL_RECURRENCE_20261116_V1.json",
        "pointer": "by_rung/context_both/recurrence_share",
        "kind": "times_other",
        "other_source": f"{VERIFICATION}/SKILL_RECURRENCE_20261116_V1.json",
        "other_pointer": "by_rung/context_both/replay/all/exact_share",
        "meaning": "P(a lesson is recalled exactly) = recurrence x exact replay",
    },
}

# Frontier targets, each with the board and the date it was read.  These are
# the *only* external numbers in the gate and none of them was run by us.
FRONTIER_TARGETS: dict[str, dict[str, Any]] = {
    "swe_bench_pro_public": {
        "value": 0.615,
        "source": "personalagentbench.com, public leader, read 2026-11-25",
    },
    "swe_bench_verified_bash_only": {
        "value": 0.768,
        "source": "benchleader.com, Claude Opus 4.5 official harness, read 2026-11-25",
    },
    "terminal_bench_4_1": {
        "value": 0.712,
        "source": "morphllm / tbench.ai 4.1, Copilot Fusion, read 2026-11-25",
    },
    "osworld_2_0_binary_completion": {
        "value": 0.206,
        "source": "XLANG Lab, 108 workflows, best agent, read 2026-12-01",
    },
}

# A ceiling is what a factor can reach *if a stated experiment succeeds*.  It is
# a claim, not a measurement, and it is the one place optimism is allowed --
# because the solver is asked to prove a plan needs less than the ceiling.
CEILINGS: dict[str, dict[str, Any]] = {
    "C": {
        "value": 0.95,
        "experiment": "corpus query: is the fix's edit shape + every introduced name present in "
        "the task's own repository at parent? (upper bound on a non-parametric generator)",
    },
    "R": {
        "value": 0.85,
        "experiment": "candidate sweep over the store + corpus: does at least one candidate pass "
        "the target test on the retained real-commit sets?",
    },
    "S": {
        "value": 0.98,
        "experiment": "admission: run the whole module (neighbour tests), not the target only",
    },
}

# Candidate plans, in the order the loop would try them.  A plan names the
# factor values it claims and how each claim is established.  ``MEASURED``
# values come from receipts; ``PROJECTED`` values name the experiment that
# would measure them; anything else is UNMEASURED and the plan fails closed.
CANDIDATE_PLANS: list[dict[str, Any]] = [
    {
        "id": "P0_current_wiring",
        "claims": {
            "C": {"status": "MEASURED"},
            "R": {"status": "MEASURED"},
            "S": {"status": "MEASURED"},
        },
    },
    {
        "id": "P1_run_the_whole_module_on_every_candidate",
        "claims": {
            "C": {"status": "MEASURED"},
            "R": {"status": "MEASURED"},
            "S": {
                "status": "PROJECTED",
                "value": 0.90,
                "experiment": "S_admission_keeps_the_fix on the 25 tasks whose candidate passed "
                "the target test, with the whole module run (16 of 18 unresolved never ran it)",
            },
        },
    },
    {
        "id": "P2_P1_plus_corpus_query_for_the_ask",
        "claims": {
            "C": {
                "status": "PROJECTED",
                "value": 0.80,
                "experiment": "C_ask_is_parsed re-measured with the repository attached to the ask",
            },
            "R": {"status": "MEASURED"},
            "S": {
                "status": "PROJECTED",
                "value": 0.90,
                "experiment": "as P1",
            },
        },
    },
    {
        "id": "P3_P2_plus_store_recall_raised",
        "claims": {
            "C": {"status": "PROJECTED", "value": 0.80, "experiment": "as P2"},
            "R": {
                "status": "PROJECTED",
                "value": 0.85,
                "experiment": "R_candidate_satisfies_target on a store whose key is the edit site, "
                "not the edit program",
            },
            "S": {"status": "PROJECTED", "value": 0.90, "experiment": "as P1"},
        },
    },
    {
        # This plan exists because the solver in this file rejected P3: P3 spends
        # its effort on R (0.85) when R only needs ~0.67, and under-spends on C,
        # which is capped at 0.95 and is the binding constraint.  The allocation
        # below is the solver's, not an author's preference.
        "id": "P5_P3_reallocated_by_the_solver",
        "claims": {
            "C": {
                "status": "PROJECTED",
                "value": 0.95,
                "experiment": "C_task_has_a_candidate re-measured with the repository attached: "
                "every name the fix introduces resolves inside the task's own tree at parent",
            },
            "R": {
                "status": "PROJECTED",
                "value": 0.67,
                "experiment": "R_candidate_satisfies_target with the store keyed on the edit SITE "
                "(not the edit program) plus the corpus query",
            },
            "S": {
                "status": "PROJECTED",
                "value": 0.97,
                "experiment": "S_admission_keeps_the_fix with the whole module run on every "
                "candidate that passes the target test",
            },
        },
    },
    {
        "id": "P4_add_a_trained_model",
        "claims": {
            "C": {"status": "UNMEASURED", "note": "no local receipt; the only arm that could "
                  "measure it is an external benchmark this sandbox cannot run"},
            "R": {"status": "UNMEASURED", "note": "same"},
            "S": {"status": "MEASURED"},
        },
    },
]


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------
def _read_pointer(payload: Any, pointer: str) -> Any:
    node = payload
    for part in pointer.split("/"):
        if isinstance(node, list):
            node = node[int(part)]
        else:
            if part not in node:
                raise KeyError(pointer)
            node = node[part]
    return node


def _load(root: Path, rel: str) -> dict[str, Any]:
    path = root / rel
    if not path.is_file():
        raise FileNotFoundError(rel)
    return json.loads(path.read_text(encoding="utf-8"))


def measure(root: Path = ROOT) -> dict[str, Any]:
    """Read every factor.  Returns value + provenance + sha256 of the receipt."""
    out: dict[str, Any] = {}
    for name, spec in FACTOR_SOURCES.items():
        try:
            payload = _load(root, spec["source"])
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            out[name] = {"value": None, "status": "UNMEASURED", "why": f"receipt unreadable: {exc}"}
            continue
        try:
            kind = spec["kind"]
            if kind == "direct":
                value = float(_read_pointer(payload, spec["pointer"]))
            elif kind == "ratio_over":
                value = float(_read_pointer(payload, spec["pointer"])) / float(
                    _read_pointer(payload, spec["denominator_pointer"])
                )
            elif kind == "minus_then_over_same":
                total = float(_read_pointer(payload, spec["pointer"]))
                bad = float(_read_pointer(payload, spec["subtract_pointer"]))
                value = (total - bad) / total
            elif kind == "times_other":
                a = float(_read_pointer(payload, spec["pointer"]))
                b = float(_read_pointer(_load(root, spec["other_source"]), spec["other_pointer"]))
                value = a * b
            else:  # pragma: no cover - defensive
                raise ValueError(kind)
        except (KeyError, IndexError, ValueError) as exc:
            out[name] = {"value": None, "status": "UNMEASURED", "why": f"pointer missing: {exc}"}
            continue
        sha = hashlib.sha256((root / spec["source"]).read_bytes()).hexdigest()
        out[name] = {
            "value": round(value, 6),
            "status": "MEASURED",
            "source": spec["source"],
            "source_sha256": sha,
            "pointer": spec["pointer"],
            "meaning": spec["meaning"],
        }
    return out


# ---------------------------------------------------------------------------
# Arithmetic
# ---------------------------------------------------------------------------
def reproduce(factors: Mapping[str, Any]) -> dict[str, Any]:
    """Factor the measured end-to-end rate and check the product lands on it.

    This is the check Phase 11 lacked: if ``C*R*S`` cannot reproduce a rate we
    actually measured, the factorization is not the thing that produces the
    rate, and no plan built on it means anything.
    """
    need = ("C_task_has_a_candidate", "R_candidate_satisfies_target",
            "S_admission_keeps_the_fix", "P_end_to_end_measured")
    missing = [k for k in need if (factors.get(k) or {}).get("status") != "MEASURED"]
    if missing:
        return {"status": "UNMEASURED", "missing": missing}
    product = 1.0
    for key in need[:3]:
        product *= factors[key]["value"]
    measured = factors["P_end_to_end_measured"]["value"]
    ratio = product / measured if measured else float("inf")
    return {
        "status": "REPRODUCED" if 0.5 <= ratio <= 2.0 else "DOES_NOT_REPRODUCE",
        "factors_in_product": {k: factors[k]["value"] for k in need[:3]},
        "product": round(product, 6),
        "measured_end_to_end": measured,
        "ratio_product_over_measured": round(ratio, 4),
        "tolerance": "0.5x .. 2.0x, declared before the run",
    }


def minimal_plan(target: float, current: Mapping[str, float],
                 ceilings: Mapping[str, float]) -> dict[str, Any]:
    """Smallest set of factors that must MOVE, and to what values.

    For a subset ``M`` the members may rise to their ceiling and every factor
    outside ``M`` stays exactly where it is measured.  That is the only counting
    rule that does not flatter the plan: a factor held at its ceiling while the
    plan claims to move something else is still a part that changed.

        prod(current[n] for n not in M) * prod(ceiling[n] for n in M) >= target

    Among subsets that pass, the smallest ``|M|`` wins.  Its required values are
    solved by equal log-steps, then any member that would exceed its ceiling is
    clamped and the overflow is redistributed over the remaining members.
    """
    names = sorted(current)
    feasible: list[tuple[str, ...]] = []
    for size in range(1, len(names) + 1):
        for subset in combinations(names, size):
            rest = [n for n in names if n not in subset]
            at_ceiling = math.prod(ceilings[n] for n in subset)
            at_current = math.prod(current[n] for n in rest) if rest else 1.0
            if at_ceiling * at_current >= target:
                feasible.append(subset)
    if not feasible:
        return {
            "status": "UNREACHABLE_EVEN_WITH_EVERY_FACTOR_AT_CEILING",
            "target": target,
            "ceiling_product": round(math.prod(ceilings.values()), 4),
        }
    feasible.sort(key=lambda m: (len(m), sum(math.log(ceilings[n] / current[n]) for n in m)))
    moved = feasible[0]
    required = {n: current[n] for n in names}
    # equal log-step over the members, then clamp + redistribute
    for _ in range(8):
        free = [n for n in moved if required[n] < ceilings[n] - 1e-12]
        if not free:
            break
        need = target / math.prod(required[n] for n in names if n not in moved) / math.prod(
            required[n] for n in moved if n not in free)
        have = math.prod(required[n] for n in free)
        if have >= need:
            break
        step = (need / have) ** (1.0 / len(free))
        for n in free:
            required[n] = min(required[n] * step, ceilings[n])
    achieved = math.prod(required.values())
    return {
        "status": "REACHABLE" if achieved >= target else "SHORT_AFTER_CLAMPING",
        "target": target,
        "factors_moved": list(moved),
        "parts": len(moved),
        "required": {n: round(v, 4) for n, v in required.items() if n in moved},
        "multiplier_required": {n: round(required[n] / current[n], 3) for n in moved},
        "achieved_at_required": round(achieved, 4),
        "unused_headroom": {
            n: round(ceilings[n] / current[n], 3) for n in names if n not in moved
        },
        "subsets_that_could_reach_the_target": len(feasible),
    }


def binding_constraint(current: Mapping[str, float],
                       target: float) -> dict[str, Any]:
    """The factor furthest below where it must be is the only one worth spending on.

    In ``C*R*S`` every elasticity is one, so for fixed target the deficit of a
    factor is ``log(required/current)`` and the largest deficit dominates.
    """
    ceiling = math.prod(CEILINGS[n]["value"] for n in current)
    if ceiling < target:
        return {"status": "CEILINGS_BELOW_TARGET", "ceiling_product": round(ceiling, 4)}
    # Required values if every factor rose by the same factor of improvement.
    scale = (target / math.prod(current.values())) ** (1 / len(current))
    rows = []
    for name, value in current.items():
        rows.append({
            "factor": name,
            "current": round(value, 4),
            "equal_scale_required": round(min(value * scale, CEILINGS[name]["value"]), 4),
            "log_deficit": round(math.log(value * scale / value), 4),
            "ceiling": CEILINGS[name]["value"],
            "headroom_multiplier": round(CEILINGS[name]["value"] / value, 3),
        })
    # The binding constraint is the factor with the least headroom: the one that
    # runs out first when all three are asked to improve.
    rows.sort(key=lambda r: r["headroom_multiplier"])
    return {"status": "OK", "equal_scale": round(scale, 4), "rows": rows,
            "binding": rows[0]["factor"]}


def evaluate_plan(plan: Mapping[str, Any], measured: Mapping[str, float],
                  target: float) -> dict[str, Any]:
    """A plan is never reported as parity on a projection.

    Verdicts are ordered by how much of the claim is on disk:

    ``REJECTED_UNMEASURED``            a factor has no receipt and no named experiment
    ``REJECTED_BELOW_FRONTIER``        every factor priced, product short
    ``ON_CREDIT_ABOVE_FRONTIER``       clears the bar, but at least one factor is a projection
                                       with a named experiment -- it may be BUILT, it may not be
                                       REPORTED as parity until that experiment lands
    ``PASS_MEASURED_ABOVE_FRONTIER``   every factor measured, bar cleared
    """
    resolved: dict[str, float] = {}
    unresolved: list[str] = []
    projected: list[str] = []
    for name in ("C", "R", "S"):
        claim = plan["claims"][name]
        if claim["status"] == "MEASURED":
            resolved[name] = measured[name]
        elif claim["status"] == "PROJECTED":
            resolved[name] = float(claim["value"])
            projected.append(f"{name}={claim['value']} <- {claim.get('experiment', 'no experiment')}")
        else:
            unresolved.append(f"{name}: {claim.get('note', 'no experiment named')}")
    product = math.prod(resolved.values()) if len(resolved) == 3 else 0.0
    if unresolved:
        verdict = "REJECTED_UNMEASURED"
    elif product < target:
        verdict = "REJECTED_BELOW_FRONTIER"
    elif projected:
        verdict = "ON_CREDIT_ABOVE_FRONTIER"
    else:
        verdict = "PASS_MEASURED_ABOVE_FRONTIER"
    return {
        "plan": plan["id"],
        "verdict": verdict,
        "predicted": {k: round(v, 4) for k, v in resolved.items()},
        "product": round(product, 4),
        "target": target,
        "margin": round(product - target, 4),
        "shortfall_multiplier": round(target / product, 3) if product else None,
        "on_credit": projected,
        "unresolved": unresolved,
    }


def run(root: Path = ROOT) -> dict[str, Any]:
    factors = measure(root)
    absent = [k for k, v in factors.items() if v.get("status") != "MEASURED"]
    if absent:
        # Fail closed.  A gate that silently defaults a missing receipt is the
        # defect this file exists to prevent, so it stops and names the file.
        return {
            "schema": SCHEMA,
            "authority": "NONE__ARITHMETIC_OVER_RECEIPTS_THIS_GATE_DID_NOT_PRODUCE",
            "status": "FAIL_CLOSED__FACTOR_UNMEASURED",
            "unmeasured": {k: factors[k] for k in absent},
            "factors": factors,
            "reproduction_check": {"status": "UNMEASURED", "missing": absent},
        }
    measured = {
        "C": factors["C_task_has_a_candidate"]["value"],
        "R": factors["R_candidate_satisfies_target"]["value"],
        "S": factors["S_admission_keeps_the_fix"]["value"],
    }
    targets = {k: v["value"] for k, v in FRONTIER_TARGETS.items()}
    ceilings = {k: v["value"] for k, v in CEILINGS.items()}
    results = {}
    for name, target in targets.items():
        results[name] = {
            "target": target,
            "source": FRONTIER_TARGETS[name]["source"],
            "minimal_plan": minimal_plan(target, measured, ceilings),
            "plans": [evaluate_plan(p, measured, target) for p in CANDIDATE_PLANS],
        }
    return {
        "schema": SCHEMA,
        "authority": "NONE__ARITHMETIC_OVER_RECEIPTS_THIS_GATE_DID_NOT_PRODUCE",
        "claim_limit": (
            "The gate prices a plan; it does not show the plan works. A PROJECTED factor is a "
            "claim with a named experiment, and until that experiment lands the plan is on "
            "credit. C, R and S below are task-level and were measured on 231 real tasks by "
            "another round; they are not a forecast for any benchmark this sandbox cannot run."
        ),
        "factors": factors,
        "reproduction_check": reproduce(factors),
        "current": {k: round(v, 4) for k, v in measured.items()},
        "binding_constraint": binding_constraint(measured, targets["swe_bench_pro_public"]),
        "frontier_targets": results,
    }


def _print(payload: Mapping[str, Any]) -> None:
    print("FRONTIER PARITY GATE v1")
    print("  authority: NONE (arithmetic over receipts)")
    if payload.get("status", "").startswith("FAIL_CLOSED"):
        print(f"  {payload['status']}")
        for name, row in payload["unmeasured"].items():
            print(f"   {name}: {row.get('why')}")
        return
    print("\n  -- factors, as read --")
    for name, row in payload["factors"].items():
        if row["status"] == "MEASURED":
            print(f"   {row['value']:>10.4f}  {name}   <- {row['source']}")
        else:
            print(f"   {'UNMEASURED':>10}  {name}   ({row.get('why')})")
    rep = payload["reproduction_check"]
    print(f"\n  -- reproduction: {rep['status']} --")
    if rep["status"] in ("REPRODUCED", "DOES_NOT_REPRODUCE"):
        print(f"   C*R*S = {rep['product']:.4f}   measured end-to-end = "
              f"{rep['measured_end_to_end']:.4f}   ratio = {rep['ratio_product_over_measured']}")
    cur = payload["current"]
    print(f"\n  -- current product: C={cur['C']} R={cur['R']} S={cur['S']} -> "
          f"{cur['C'] * cur['R'] * cur['S']:.4f} --")
    bound = payload["binding_constraint"]
    if bound["status"] == "OK":
        print(f"   binding constraint (least headroom): {bound['binding']}")
        for row in bound["rows"]:
            print(f"     {row['factor']}: current {row['current']}  ceiling "
                  f"{row['ceiling']}  headroom x{row['headroom_multiplier']}")
    for domain, block in payload["frontier_targets"].items():
        print(f"\n  -- {domain}: target {block['target']} ({block['source']}) --")
        mp = block["minimal_plan"]
        if mp["status"] == "REACHABLE":
            print(f"   minimal plan: move {mp['factors_moved']} "
                  f"(x{max(mp['multiplier_required'].values())} worst case)")
            for fname, val in mp["required"].items():
                print(f"     {fname} {cur[fname]} -> {val} (x{mp['multiplier_required'][fname]})")
        else:
            print(f"   {mp['status']}")
        for plan in block["plans"]:
            print(f"     {plan['verdict']:<28} {plan['product']:.4f}  {plan['plan']}"
                  + (f"   ! {plan['unresolved'][0]}" if plan["unresolved"] else ""))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, default=None,
                        help="write the full payload here (never writes by default)")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    payload = run(args.root)
    _print(payload)
    if args.json:
        args.json.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
        print(f"\nwrote {args.json}")
    if payload.get("status", "").startswith("FAIL_CLOSED"):
        return 2
    return 0 if payload["reproduction_check"].get("status") == "REPRODUCED" else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
