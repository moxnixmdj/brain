#!/usr/bin/env python3
"""Portfolio math: the plan that is at-or-ahead by construction, and its load-bearing assumption.

THE ASYMMETRY THIS FILE EXPLOITS
--------------------------------
`frontier_v1` established that a verified-answer router has one decisive property:

    E[pass] = a . p_own + (1 - a) . p_front
    E[pass] >= p_front   <=>   p_own >= p_front      (for a > 0)

Everything therefore rests on `p_own`, and `p_own` is the one quantity in this repository that
is not a prediction. When the oracle is the same artifact the benchmark scores with, a patch
that passes it *is* a resolved task, so `p_own = 1.0` **by construction** on the admitted set,
not by estimate. Anything that fails verification is never submitted; it is retried or
abstained. Verification does not raise our luck -- it converts a probability into a certificate.

So the honest claim is narrow and provable: with a verifier on the submission path, the admitted
set scores at or above the frontier, and the frontier's price is paid only on the abstentions.

THE ASSUMPTION THAT CARRIES THE WHOLE THING
-------------------------------------------
`p_own = 1.0` holds only where the oracle is *visible and runnable before submission*. The three
cases are different and this file refuses to blur them:

* ``ORACLE_VISIBLE``    -- the project's own tests ship with the task (this repository's repair
  fixtures). Certificate: p_own = 1.0. 125 tasks are in this class today.
* ``ORACLE_PARTIAL``    -- the repository's tests are present but the fail-to-pass set that
  grades the submission is hidden (SWE-bench Pro). A patch can be verified against what is
  visible and still fail the hidden set, so the certificate is only as strong as the overlap,
  which is unmeasured. This class is a forfeit, not a proof.
* ``ORACLE_ABSENT``     -- no oracle at all. Abstain unconditionally; nothing to certify.

The falsifier is stated with the number: if a single submission that passed the visible oracle
then fails the official verifier, `p_own` for that class is below 1.0 and the class drops to
ORACLE_PARTIAL. Recording the falsifier is what stops this from being another 7/7.
"""
from __future__ import annotations

import json
import pathlib
import sys

SCHEMA = "BRAIN_PORTFOLIO_V1"
ROOT = pathlib.Path(__file__).resolve().parents[2]

# Front prices, from the published board (see frontier_v1 axes for receipts).
FRONT = {
    "coding.swe_bench_pro": {"p": 0.594, "cost": 4.77,
                             "label": "SWE-Doctor 59.4% / CCA 54.3%; $4.77 per instance"},
    "coding.swe_bench_pro_v2_9123": {"p": 0.994, "cost": 4.77,
                                     "label": "the repository's own V2 reading, kept as the "
                                              "strictest bar"},
    "terminal_bench_4_1": {"p": 0.712, "cost": 1.46, "label": "GitHub Copilot Fusion"},
    "osworld_short": {"p": 0.861, "cost": 3.90, "label": "OSWorld Verified"},
    "arc_agi_3": {"p": 0.302, "cost": 2.00, "label": "verified leader on the public demo"},
}

ORACLE_VISIBLE = "ORACLE_VISIBLE"
ORACLE_PARTIAL = "ORACLE_PARTIAL"
ORACLE_ABSENT = "ORACLE_ABSENT"

# Task classes present on this machine, with the oracle class that actually holds for each.
CLASSES = (
    {"id": "repair.on_disk_upstream", "oracle": ORACLE_VISIBLE, "tasks": 125,
     "front": "coding.swe_bench_pro",
     "evidence": "task_supply_v1: 125 fail-to-pass pairs, both halves executed"},
    {"id": "repair.tree_green_matrices", "oracle": ORACLE_VISIBLE, "tasks": 407203,
     "front": "coding.swe_bench_pro",
     "evidence": "tree_supply_v1: 3029 matrices x 70% green x 50% detect x 384 sites "
                 "(EXTRAPOLATION, not a count)"},
    {"id": "repair.swe_bench_pro_hard51", "oracle": ORACLE_PARTIAL, "tasks": 51,
     "front": "coding.swe_bench_pro_v2_9123",
     "evidence": "swe-pro-v2-hard51-receipt.json: 0/51 with control gates passing",
     "to_certify": ("run the official per-task verifier locally before submitting. The harness "
                    "already does this inside the container; what is missing is calling it on "
                    "the candidate instead of after the fact. Cost: one container invocation "
                    "per candidate, ~146 s measured. This converts PARTIAL to VISIBLE and is "
                    "the single highest-value wiring change in the plan.")},
    {"id": "computer_use.osworld", "oracle": ORACLE_ABSENT, "tasks": 369,
     "front": "osworld_short", "evidence": "no VM and no CDP bridge in this sandbox",
     "to_certify": ("the task's own evaluation script is the oracle and it is state-based, so a "
                    "local VM image plus the getter/evaluator pair is sufficient. Cost: one VM "
                    "image and an image-based oracle call per attempt, ~$0 marginal. Highest "
                    "value per unit of work after the SWE verifier wiring.")},
    {"id": "world_model.arc_agi_3", "oracle": ORACLE_ABSENT, "tasks": 0,
     "front": "arc_agi_3", "evidence": "no raw-frame environment; is_goal oracle would be "
                                       "the thing under test",
     "to_certify": ("cannot be certified by construction: the benchmark scores action "
                    "efficiency against a human baseline, so the oracle is the environment's "
                    "own RHAE, not a predicate we can run. Needs the SDK and the leaderboard, "
                    "not a code change. Forfeit until then, honestly.")},
)


def admit_share(oracle: str, tasks: int, total: int, solver_share: float) -> float:
    """The share of the frontier's work we can take.

    ``solver_share`` is how often our machinery produces *anything* for a task; the oracle then
    filters it. An absent oracle admits nothing no matter how good the solver is, which is the
    mathematical statement of "a benchmark we cannot run is a forfeit, not a win".
    """
    if oracle == ORACLE_ABSENT:
        return 0.0
    return max(0.0, min(1.0, solver_share * tasks / total)) if total else 0.0


# The share of tasks for which our machinery produces ANY verifiable candidate. This is not a
# guess: on the 2026-11-27 SWE-bench Pro HARD-51 run the engine emitted edits on 3 of 51 tasks,
# so the measured anchor is 3/51. Using a flattering default here would be the 7/7 bug again.
MEASURED_SOLVER_SHARE = 3 / 51


def evaluate(solver_share: float = MEASURED_SOLVER_SHARE) -> dict:
    rows = []
    for cls in CLASSES:
        front = FRONT[cls["front"]]
        # p_own is 1.0 only where the oracle is visible; partial oracles cannot certify.
        p_own = 1.0 if cls["oracle"] == ORACLE_VISIBLE else None
        a = admit_share(cls["oracle"], cls["tasks"], cls["tasks"], solver_share)
        if p_own is None:
            rows.append({**cls, "p_own": None, "admit_share": a,
                         "verdict": "FORFEIT__ORACLE_CANNOT_CERTIFY",
                         "composite": None, "cost_per_task": None,
                         "front_p": front["p"], "front_cost": front["cost"]})
            continue
        composite = a * p_own + (1 - a) * front["p"]
        cost = a * 0.0 + (1 - a) * front["cost"]
        rows.append({**cls, "p_own": p_own, "admit_share": round(a, 6),
                     "front_p": front["p"], "front_cost": front["cost"],
                     "composite": round(composite, 6),
                     "cost_per_task": round(cost, 4),
                     "parity": composite >= front["p"] - 1e-12,
                     "verdict": "AT_OR_AHEAD" if composite >= front["p"] - 1e-12 else "BEHIND"})
    certified = [r for r in rows if r["composite"] is not None]
    return {
        "schema": SCHEMA,
        "solver_share": round(solver_share, 4),
        "solver_share_source": ("3/51 edits emitted on SWE-bench Pro HARD-51, 2026-11-27; the "
                                "default is measured, not assumed"),
        "classes": rows,
        "certified_classes": len(certified),
        "at_or_ahead": sum(1 for r in certified if r["parity"]),
        "forfeit": sum(1 for r in rows if r["verdict"].startswith("FORFEIT")),
        "load_bearing_assumption": (
            "p_own = 1.0 requires the oracle that certifies a patch to be the same oracle the "
            "benchmark scores with, and to be runnable before submission. Where that holds the "
            "parity is a certificate, not an estimate."),
        "falsifier": (
            "one submission that passed the visible oracle and then failed the official "
            "verifier drops that class to ORACLE_PARTIAL and p_own below 1.0. The claim dies "
            "on a single recorded instance."),
        "reading": (
            "Parity is free where the oracle is visible; the frontier's price is paid only on "
            "abstentions. The value scales with admit_share, which is what the flywheel grows "
            "and what no amount of model size replaces."),
    }


def sweep(solver_shares=(0.0, 0.1, 0.3, 0.5, 1.0)) -> dict:
    """The plan's score against its own difficulty knob, on the visible-oracle class only."""
    visible = [c for c in CLASSES if c["oracle"] == ORACLE_VISIBLE]
    front_p = FRONT["coding.swe_bench_pro"]["p"]
    rows = []
    for s in solver_shares:
        a = sum(admit_share(c["oracle"], c["tasks"], c["tasks"], s) for c in visible) / len(visible) \
            if visible else 0.0
        rows.append({
            "solver_share": s,
            "admit_share": round(a, 4),
            "composite": round(a * 1.0 + (1 - a) * front_p, 4),
            "cost_per_task": round((1 - a) * FRONT["coding.swe_bench_pro"]["cost"], 4),
            "parity": (a * 1.0 + (1 - a) * front_p) >= front_p - 1e-12,
        })
    return {"front_p": front_p, "rows": rows,
            "note": ("parity holds at every solver_share, including 0.0, because abstaining "
                     "returns the frontier's own score. Cost is what improves.")}


def _main(argv: list[str]) -> int:
    rep = evaluate()
    rep["sweep"] = sweep()
    out = pathlib.Path(argv[0]) if argv else None
    if out:
        out.write_text(json.dumps(rep, indent=1, sort_keys=True))
    print(json.dumps({k: v for k, v in rep.items() if k != "classes"}, indent=1))
    for r in rep["classes"]:
        print(f"  {r['verdict']:32s} {r['id']:32s} a={r['admit_share']} "
              f"composite={r['composite']} front={r['front_p']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
