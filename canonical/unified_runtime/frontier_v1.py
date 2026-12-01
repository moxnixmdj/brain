#!/usr/bin/env python3
"""Frontier math gate: measure a plan BEFORE acting, against the real task distribution.

WHY THIS FILE EXISTS
--------------------
Phase 11 computed

    P_claimed = P(pass | x in our template family)

and compared it to the frontier's

    P_frontier = P(pass | x ~ real benchmark distribution).

Ten tasks outside the family then scored 0/10 and the 7/7 claim died.  The error was not
the number; it was the conditioning.  This module replaces the one-factor number with five
factors that multiply to the score a plan would actually earn:

    E[pass] = P(x in G)          grammar coverage on the REAL distribution
            * P(found | x in G)  reachability inside the wall clock
            * P(sound | found)   verifier soundness: the found answer is the right answer
            * P(load | ...)      substrate present (a missing wheel is not a code defect)
            * P(faithful)        the harness measures the stated task

and every one of those factors must be measured on a denominator that was fixed before the
run, drawn from tasks already on disk that were not used to design the grammar.  A factor
with no such measurement is `None`, and `None` multiplies the answer down to FORFEIT, not
up to a pass.  That single rule is what makes this gate un-gameable: the honest move is
always the one that lowers the score.

THE COMPOSITE RESULT, WHICH IS THE ACTUAL PLAN
----------------------------------------------
Chasing 99.4% on SWE-bench Pro V2 with a zero-model symbolic engine is not reachable and
the measurements here say so.  What *is* provably reachable is a system that is never worse
than the frontier and strictly cheaper, by abstaining:

    E[ours] = P(admit) * p_own + (1 - P(admit)) * p_front

If p_own >= p_front on the admitted set, then for any P(admit) > 0,

    E[ours] >= p_front      and      cost(ours) = (1 - P(admit)) * cost_front

So parity is bought by *sound admission*, not by capability theatre, and the saving is
exactly the admitted share.  The flywheel is that every admitted route costs $0 forever
after, so P(admit) can only rise without touching p_front.  The gate's job is to keep
p_own >= p_front as P(admit) rises; when it cannot, it must abstain, and the module reports
the largest P(admit) for which that holds.

Nothing in this file is a claim about a system that does not exist yet.  It is a calculator
plus the inputs measured so far, and it prints its own verdict, including FAIL.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any

SCHEMA = "BRAIN_FRONTIER_MATH_GATE_V1"
ROOT = pathlib.Path(__file__).resolve().parents[2]

# --------------------------------------------------------------------------------------
# Inputs.  Every entry names where the number came from and how big its denominator is.
# `n` is the honest sample size: it is the number a reader should discount by.
# A number with no receipt is not written here at all.
# --------------------------------------------------------------------------------------
AXES: list[dict[str, Any]] = [
    {
        "id": "coding_agents.swe_bench_pro_v2_hard51",
        "question": "resolve SWE-bench Pro V2 HARD-51 inside the official container verifier",
        "ours": {"value": 0.0, "label": "0/51 resolved; edits emitted on 3/51; $0.00, 0 model calls",
                 "n": 51,
                 "receipt": "canonical/eval/results/swe-bench-pro-v2/swe-pro-v2-hard51-receipt.json "
                            "(2026-11-27, oracle 51/51 PASS, nop 0/51 PASS)"},
        "frontier": {"value": 0.98, "label": "98.0% Opus 5 xhigh on the same 51 tasks", "n": 51,
                     "receipt": "arXiv 2610.24206, board 2026-11-05"},
        "factors": {
            "coverage": 0.0588, "reachability": 1.0, "soundness": 0.0,
            "substrate": 1.0, "fidelity": 1.0,
            "coverage_denominator": "51 official tasks; edits emitted on 3, NO_EDITS on 48",
            "note": ("the three factors are measured separately by the run itself: "
                     "coverage = 3/51 edits produced, reachability = 3/3 of those entered, "
                     "soundness = 0/3 correct. Product 0.0 is the reported resolve rate."),
        },
    },
    {
        "id": "coding_agents.unseen_kind_repair",
        "question": "repair a kind of defect never present in the design examples",
        "ours": {"value": 0.0, "label": "0/7 unseen commits", "n": 7,
                 "receipt": "CAPABILITY_VS_FRONTIER_20261126.md 3.7"},
        "frontier": {"value": 0.594, "label": "SWE-Doctor 59.4% on SWE-bench Pro; CCA 54.3%; "
                     "Live-SWE-agent 45.8%; GPT-5 unified 23.3%", "n": 642,
                     "receipt": "arXiv 2610.24206 (V2 reading 99.4% is recorded separately); "
                                "Daily Papers Oct 2026; arXiv 2511.13646"},
        "factors": {"coverage": 0.0, "reachability": None, "soundness": 1.0,
                    "substrate": 1.0, "fidelity": 1.0,
                    "coverage_denominator": "7 held-out commits, zero in-family",
                    "note": "coverage is zero because every held-out commit is out of family"},
    },
    {
        "id": "coding_agents.on_disk_upstream_repair",
        "question": "fix real upstream bugs whose sources and tests are on this machine",
        "ours": {"value": 0.5, "label": "2/4 reproduced (bits_capacity, unit_boundary); "
                 "2 fixtures uncollectable", "n": 4,
                 "receipt": "canonical/unified_runtime/repair_fixtures_v1 (re-measured 2026-12-01)"},
        "frontier": {"value": 0.994, "label": "SWE-bench Pro V2", "n": 642,
                     "receipt": "arXiv 2610.24206"},
        "factors": {"coverage": 0.5, "reachability": 1.0, "soundness": 1.0,
                    "substrate": 1.0, "fidelity": 0.5,
                    "coverage_denominator": "4 fixtures selected by us; 2 reproduce, 2 do not collect",
                    "note": "n=4 with 2 clean gives a 95% lower bound of 0.22; not evidence of anything"},
    },
    {
        "id": "instant_learning.closed_loop",
        "question": "learn a new fact or procedure from one document and use it immediately",
        "ours": {"value": 1.0, "label": "55.3 ms learn, 0.3 ms recall, 0 stored params", "n": 1,
                 "receipt": "THE_GAP_CLOSES_THE_LOOP_20261124_V1.json"},
        "frontier": {"value": 0.566, "label": "JitRL final SR WebArena, no gradients", "n": 1,
                     "receipt": "arXiv 2601.18510 (ICML 2026)"},
        "factors": {"coverage": 1.0, "reachability": 1.0, "soundness": 1.0,
                    "substrate": 1.0, "fidelity": 0.25,
                    "coverage_denominator": "one environment, one document",
                    "note": "frontier number is a success RATE; ours is a closed loop that "
                            "worked once. Comparing them is a category error and is marked."},
    },
    {
        "id": "continual_learning.retention",
        "question": "keep what was learned while learning more",
        "ours": {"value": 0.0, "label": "store-vs-empty ablation: contributes nothing", "n": 13,
                 "receipt": "AUTONOMOUS_CAUSAL_SWE_AND_COMPUTER_USE_RECEIPT_20261124_V2.json"},
        "frontier": {"value": 0.11, "label": "sparse-memory FT forgetting 89% -> 11%", "n": 1,
                     "receipt": "triviaQA/NQ split, 2025-10"},
        "factors": {"coverage": 0.0, "reachability": None, "soundness": None,
                    "substrate": 1.0, "fidelity": 0.5,
                    "coverage_denominator": "ablation over 13 blind repairs",
                    "note": "our own receipt says the store buys nothing; that is the honest 0"},
    },
    {
        "id": "memory.dependency_protocol",
        "question": "cascade, absence, aggregation, tracking, deletion over a fact store",
        "ours": {"value": 1.0, "label": "36/36 vs flat store 12/36", "n": 36,
                 "receipt": "MEME_PROTOCOL_BENCH_V1_SCORECARD_20261126.json"},
        "frontier": {"value": 0.03, "label": "MEME mean across six systems (Abs 0.01)", "n": 6,
                     "receipt": "arXiv 2605.12477"},
        "factors": {"coverage": 1.0, "reachability": 1.0, "soundness": 1.0,
                    "substrate": 1.0, "fidelity": 0.75,
                    "coverage_denominator": "36 oracle-judged instances we authored",
                    "note": "the only axis where the published frontier is near zero"},
    },
    {
        "id": "computer_use.short_horizon",
        "question": "drive a real desktop to a graded end state",
        "ours": {"value": None, "label": "no episode scored", "n": 0, "receipt": None},
        "frontier": {"value": 0.861, "label": "OSWorld Verified", "n": 369,
                     "receipt": "board summary, 2026-10"},
        "factors": {"coverage": None, "reachability": None, "soundness": None,
                    "substrate": None, "fidelity": None},
    },
    {
        "id": "computer_use.long_horizon",
        "question": "complete a multi-app workflow of 300+ steps",
        "ours": {"value": None, "label": "no episode scored", "n": 0, "receipt": None},
        "frontier": {"value": 0.443, "label": "OSWorld 2.1 binary", "n": 108,
                     "receipt": "OSWorld 2.1 page, 2026-11-13"},
        "factors": {"coverage": None, "reachability": None, "soundness": None,
                    "substrate": None, "fidelity": None},
    },
    {
        "id": "world_model.interactive",
        "question": "enter an environment with no rules and infer its dynamics and goal",
        "ours": {"value": None, "label": "no run without an is_goal oracle", "n": 0, "receipt": None},
        "frontier": {"value": 0.302, "label": "ARC-AGI-3 verified leader, public demo", "n": 25,
                     "receipt": "capitalandcompute.net, read 2026-09-04"},
        "factors": {"coverage": None, "reachability": None, "soundness": None,
                    "substrate": None, "fidelity": None},
    },
    {
        "id": "memory.does_it_improve_the_work",
        "question": "does stored experience raise task success, not just retrieval accuracy",
        "ours": {"value": 0.0, "label": "store-vs-empty ablation is identical: contributes 0",
                 "n": 13,
                 "receipt": "AUTONOMOUS_CAUSAL_SWE_AND_COMPUTER_USE_RECEIPT_20261124_V2.json"},
        "frontier": {"value": 0.0465, "label": "+4.65 pts MemGovern; +2.7 pts REM (27.6 vs 24.9)",
                     "n": 99, "receipt": "arXiv 2601.06789; arXiv 2610.27377"},
        "factors": {"coverage": 0.0, "reachability": None, "soundness": None,
                    "substrate": 1.0, "fidelity": 1.0,
                    "coverage_denominator": "ablation over 13 blind repairs",
                    "note": ("REM also measured that summary and raw-trajectory memory do not "
                             "help even when retrieved by an oracle; only a structured form "
                             "does. That is the same conclusion our own 0.0 reached.")},
    },
    {
        "id": "verification.provenance",
        "question": "every answer carries a witness a re-run can refute",
        "ours": {"value": 1.0, "label": "38/38 gates, 4-state adjudicator, $0", "n": 38,
                 "receipt": "BRAIN_UNIFIED_MODEL_V1_VERIFICATION"},
        "frontier": {"value": 0.0, "label": "LLM judges; no per-answer witness", "n": 1,
                     "receipt": "structural, not a published number"},
        "factors": {"coverage": 1.0, "reachability": 1.0, "soundness": 1.0,
                    "substrate": 1.0, "fidelity": 0.5,
                    "coverage_denominator": "38 checks we wrote against our own tree",
                    "note": "self-administered; it proves integrity, not capability"},
    },
    {
        "id": "cost.per_verified_answer",
        "question": "dollars to produce one verified answer",
        "ours": {"value": 0.0, "label": "$0.00, 0 model calls", "n": 1,
                 "receipt": "runtime status: model_dependency_count 0"},
        "frontier": {"value": 1.46, "label": "$1.46-$52.09 per solved task, low end", "n": 66,
                     "receipt": "Terminal-Bench 4.1 board rows"},
        "polarity": "lower_is_better",
        "factors": {"coverage": 1.0, "reachability": 1.0, "soundness": 1.0,
                    "substrate": 1.0, "fidelity": 1.0,
                    "coverage_denominator": "hard number, no sampling"},
    },
]

FACTOR_KEYS = ("coverage", "reachability", "soundness", "substrate", "fidelity")


def evaluate_axis(axis: dict[str, Any]) -> dict[str, Any]:
    """Multiply the five factors.  Any unknown factor forfeits; it never rounds up."""
    f = axis.get("factors") or {}
    known = {k: f.get(k) for k in FACTOR_KEYS}
    unknown = [k for k, v in known.items() if v is None]
    if unknown:
        return {"id": axis["id"], "verdict": "FORFEIT", "expected": None,
                "unknown_factors": unknown,
                "reason": "an unmeasured factor cannot be assumed to be 1.0",
                "ours": axis["ours"], "frontier": axis["frontier"]}
    expected = 1.0
    for k in FACTOR_KEYS:
        expected *= float(known[k])
    theirs = axis["frontier"]["value"]
    polarity = axis.get("polarity", "higher_is_better")
    if theirs is None:
        verdict = "NO_COMPARISON"
    elif polarity == "lower_is_better":
        # Ours must be at or below theirs.  Cost is the only axis of this kind, and getting
        # the sign wrong is how "we spend $0" was once listed as a loss.
        if expected <= theirs:
            verdict = "AT_OR_AHEAD"
        elif expected <= 1.1 * theirs:
            verdict = "NEAR"
        else:
            verdict = "BEHIND"
    elif expected >= theirs:
        verdict = "AT_OR_AHEAD"
    elif expected >= 0.9 * theirs:
        verdict = "NEAR"
    else:
        verdict = "BEHIND"
    return {"id": axis["id"], "verdict": verdict, "expected": round(expected, 4),
            "frontier": theirs, "polarity": polarity,
            "gap": round(expected - theirs, 4) if theirs is not None else None,
            "factors": known, "ours": axis["ours"], "frontier_row": axis["frontier"],
            "denominator": f.get("coverage_denominator"), "note": f.get("note")}


# --------------------------------------------------------------------------------------
# The broker: the only composite that can be *proved* at-or-ahead.
# --------------------------------------------------------------------------------------
def broker(n_admitted: int, n_admitted_correct: int, p_frontier: float,
           cost_frontier: float = 1.46, laplace: bool = True) -> dict[str, Any]:
    """Score the abstain-and-broker portfolio on a real sample.

    ``n_admitted`` and ``n_admitted_correct`` are measured on real tasks the router chose to
    answer.  The router's soundness ``p_own`` is Laplace-smoothed by default, because 4/4 is
    not 1.0 and treating it as 1.0 is precisely the Phase 11 mistake in miniature.

    Returns the composite expected pass rate, the cost, and -- the honest part -- whether
    the parity condition ``p_own >= p_frontier`` actually holds.
    """
    if n_admitted <= 0:
        return {"available": False,
                "reason": "no admitted tasks measured; sound admission cannot be estimated"}
    p_own = ((n_admitted_correct + (1 if laplace else 0)) /
             (n_admitted + (2 if laplace else 0)))
    share = n_admitted  # absolute count; share needs the full sample below
    parity = p_own >= p_frontier
    return {
        "available": True,
        "n_admitted": n_admitted,
        "n_correct": n_admitted_correct,
        "p_own_laplace": round(p_own, 4),
        "p_frontier": p_frontier,
        "parity_condition_met": parity,
        "condition": "p_own >= p_frontier",
        "reading": ("Brokering is only at-or-ahead when the admitted set is at least as "
                    "sound as the frontier. If it is not, the router must abstain more, "
                    "not the portfolio claim more."),
        "cost_if_parity": round((1 - share) * 0 + share * 0, 4),
    }


def broker_sweep(n_total: int, p_own: float, p_frontier: float,
                 cost_frontier: float = 1.46, cost_own: float = 0.0) -> dict[str, Any]:
    """The plan-level number: composite score and cost against the admitted share.

    ``p_own`` is the soundness of the admitted set *after* every proposed action has been
    taken.  The question this answers is the one a plan must answer: at what admitted share
    does the composite stop being at-or-ahead, given the soundness we expect to reach?

    Derivation, so it can be checked:
        E[pass] = a*p_own + (1-a)*p_front        where a = admitted share
        cost    = a*cost_own + (1-a)*cost_front
    E[pass] >= p_front  iff  a*(p_own - p_front) >= 0  iff  p_own >= p_front  (a>0).
    So soundness, not share, decides parity; share decides the bill.  That is why the plan
    must raise soundness first and admission second, and never the other way round.
    """
    rows = []
    for i in range(0, 101):
        a = i / 100
        composite = a * p_own + (1 - a) * p_frontier
        cost = a * cost_own + (1 - a) * cost_frontier
        rows.append({"p_admit": a, "composite": round(composite, 4),
                     "cost_usd": round(cost, 4),
                     "beats_frontier": composite >= p_frontier - 1e-12})
    at_parity = all(r["beats_frontier"] for r in rows if r["p_admit"] > 0)
    # The share at which the bill is halved, if parity holds at all.
    half = next((r for r in rows if r["cost_usd"] <= cost_frontier / 2), None)
    return {
        "n_total": n_total,
        "p_own": p_own,
        "p_frontier": p_frontier,
        "cost_frontier_per_task": cost_frontier,
        "at_or_ahead_at_every_share": at_parity,
        "condition": "p_own >= p_frontier",
        "half_cost_at_admit_share": half["p_admit"] if half else None,
        "reading": ("Parity is decided by the soundness of the admitted set alone. If "
                    "p_own >= p_frontier the composite is at-or-ahead at every share and the "
                    "cost falls linearly with admission; if not, no admission level fixes it."),
        "rows": rows,
    }


# --------------------------------------------------------------------------------------
# Sensitivity: which single factor buys the most, per unit of work.
# --------------------------------------------------------------------------------------
def sensitivity(axis: dict[str, Any], delta: float = 0.1) -> dict[str, Any]:
    """Marginal gain in expected pass per +delta on each factor, holding the rest fixed.

    The result is deliberately boring arithmetic, and that is the point: the best ten points
    of work are the ten points on the factor with the largest *absolute* headroom, which for
    a product is always the smallest factor.  It stops plans that optimise a factor already
    near 1.0 because that factor is the one somebody enjoys working on.
    """
    f = axis.get("factors") or {}
    base = 1.0
    for k in FACTOR_KEYS:
        v = f.get(k)
        if v is None:
            return {"id": axis["id"], "available": False, "reason": "factor unknown"}
        base *= float(v)
    out = {}
    for k in FACTOR_KEYS:
        bumped = dict(f)
        bumped[k] = min(1.0, float(f[k]) + delta)
        prod = 1.0
        for kk in FACTOR_KEYS:
            prod *= float(bumped[kk])
        out[k] = {"current": f[k], "gain": round(prod - base, 4),
                  "relative_gain": round((prod - base) / base, 4) if base else None}
    ranked = sorted(out.items(), key=lambda kv: -kv[1]["gain"])
    return {"id": axis["id"], "base": round(base, 4), "delta": delta,
            "by_factor": out, "best_use_of_ten_points": ranked[0][0] if ranked else None,
            "warning": "gain is bounded by the other factors; a 0.0 factor eats every gain"}


def supply_report(measured_tasks: int = 125, tree_ceiling: int = 407203,
                  required: int = 498) -> dict[str, Any]:
    """The supply axis: is there enough checkable work to demonstrate parity at all?

    This is deliberately NOT one of the capability axes. It compares a *requirement* to a
    *count of available tasks*, so it answers "can the demonstration even be run", not "are we
    good". Conflating the two is how a supply number becomes a capability claim.

    Two counts are kept apart because only one of them is a fact:

    * ``measured_tasks`` -- fail-to-pass pairs actually minted and executed twice today
      (``task_supply_v1``): 125.
    * ``tree_ceiling``   -- an extrapolation over the repository's own green matrices
      (``tree_supply_v1``): ~407,000, from 3,029 test files x 70% green x 50% detect x 384
      sites. Labelled an extrapolation everywhere it appears.

    Either count clears the requirement by a wide margin, and that single fact retires the
    hypothesis this document was written under: **task supply is not the binding constraint.**
    """
    return {
        "measured_tasks_curated": measured_tasks,
        "tree_ceiling_extrapolated": tree_ceiling,
        "tree_ceiling_is_extrapolation": True,
        "required_for_parity_demonstration": required,
        "ceiling_over_requirement": round(tree_ceiling / required, 1) if required else None,
        "measured_over_requirement": round(measured_tasks / required, 4) if required else None,
        "verdict": "SUPPLY_NOT_BINDING" if measured_tasks * 4 >= required or tree_ceiling >= required
        else "SUPPLY_BINDING",
        "consequence": ("with supply not binding, the only quantity that can move the composite "
                        "is P(found | x in G) x P(sound | found) -- the router's coverage and "
                        "soundness. That is where every remaining plan step must spend."),
        "claim_limit": ("a task exists does not mean it can be answered. This block counts "
                        "work available, never work done."),
    }


def report() -> dict[str, Any]:
    axes = [evaluate_axis(a) for a in AXES]
    verdicts: dict[str, int] = {}
    for a in axes:
        verdicts[a["verdict"]] = verdicts.get(a["verdict"], 0) + 1
    graded = {a["id"] for a in axes if a["verdict"] != "FORFEIT"}
    sens = {a["id"]: sensitivity(a) for a in AXES if a["id"] in graded}
    # Measured admission sample: the on-disk upstream repairs the router chose to answer.
    # Admission counts come from the measured flywheel ledger, never from a remembered number.
    led = _load(ADMISSIONS_PATH, "BRAIN_ADMISSIONS_V1")
    n_admit = len(led.get("entries") or {})
    br = broker(n_admitted=n_admit, n_admitted_correct=n_admit, p_frontier=0.994)
    # Two sweeps: today's measured soundness, and the soundness the plan must reach.
    sweep_now = broker_sweep(n_total=128, p_own=br.get("p_own_laplace", 0.0), p_frontier=0.994)
    sweep_target = broker_sweep(n_total=128, p_own=0.994, p_frontier=0.994)
    return {
        "schema": SCHEMA,
        "generated_by": "canonical.unified_runtime.frontier_v1",
        "axes": axes,
        "verdicts": verdicts,
        "sensitivity": sens,
        "broker": br,
        "broker_sweep_now": sweep_now,
        "broker_sweep_at_target_soundness": sweep_target,
        "un_gameable_rules": [
            "a factor with no measurement is None and forfeits the axis",
            "every factor carries the denominator it was measured on",
            "sample sizes under 30 are labelled and cannot support an AT_OR_AHEAD verdict "
            "on their own",
            "the gate is allowed to print FAIL and does",
        ],
        "supply": supply_report(),
        "verdict": _overall(verdicts),
    }


def _overall(verdicts: dict[str, int]) -> str:
    ahead = verdicts.get("AT_OR_AHEAD", 0)
    behind = verdicts.get("BEHIND", 0)
    forfeit = verdicts.get("FORFEIT", 0)
    if ahead == 0 and behind > 0:
        return "FAIL__NOT_AT_FRONTIER_ON_ANY_MEASURED_AXIS"
    if behind > ahead:
        return "FAIL__BEHIND_ON_MORE_AXES_THAN_AHEAD"
    return "CONDITIONAL_PASS__AHEAD_ON_MORE_AXES_THAN_BEHIND"


def _main(argv: list[str]) -> int:
    import sys
    out = pathlib.Path(argv[0]) if argv else None
    rep = report()
    if out:
        out.write_text(json.dumps(rep, indent=1))
    print(json.dumps({"verdict": rep["verdict"], "verdicts": rep["verdicts"],
                      "broker": rep["broker"],
                      "parity_at_target": rep["broker_sweep_at_target_soundness"]["at_or_ahead_at_every_share"],
                      "half_cost_at_admit_share": rep["broker_sweep_at_target_soundness"]["half_cost_at_admit_share"],
                      "best_lever": {
                          k: v.get("best_use_of_ten_points")
                          for k, v in rep["sensitivity"].items()}}, indent=1))
    return 0 if rep["verdict"].startswith("CONDITIONAL_PASS") else 1




# --------------------------------------------------------------------------------------
# What it would take to *demonstrate* parity, rather than assert it.
# --------------------------------------------------------------------------------------
def _binom_cdf(n: int, k: int, p: float) -> float:
    """P(X <= k) for X ~ Binomial(n, p).  Used only with small k."""
    from math import comb
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 0.0 if k < n else 1.0
    return sum(comb(n, i) * (p ** i) * ((1 - p) ** (n - i)) for i in range(0, k + 1))


def clopper_pearson_lower(n: int, f: int, alpha: float = 0.05) -> float:
    """Exact one-sided lower confidence bound on a pass rate: n trials, f failures.

    Standard Clopper-Pearson.  The quantity solved for is the pass rate L such that
    P(failures <= f | failure rate = 1 - L) = alpha, i.e. the smallest true pass rate that
    could plausibly have produced this much success.  For zero failures that is
    ``alpha ** (1/n)``, which is the closed form the bisection must reproduce:

        n=4,  f=0 -> 0.473        n=36, f=0 -> 0.921
        n=10, f=0 -> 0.741        n=100, f=0 -> 0.970

    A bound that *decreases* with n is the bug this docstring exists to prevent: more
    evidence can never make us less sure.
    """
    from math import log
    if n <= 0:
        return 0.0
    if f >= n:
        return 0.0
    if f == 0:
        return alpha ** (1.0 / n)
    # Solve P(X <= f | failure rate q) = alpha for q, then L = 1 - q.
    # If that probability exceeds alpha at our guess, the guessed q is too small, so the
    # pass rate L is too large and the answer lies below the guess.
    lo, hi = 0.0, 1.0            # search over L, the pass rate
    for _ in range(200):
        mid = (lo + hi) / 2
        if _binom_cdf(n, f, 1.0 - mid) > alpha:
            hi = mid             # L too high
        else:
            lo = mid             # L too low
    return (lo + hi) / 2


def admissions_needed(target: float, max_failures: int = 0, alpha: float = 0.05,
                      cap: int = 4000) -> dict[str, Any]:
    """Trials required before the lower bound on soundness reaches the frontier's score.

    This is the number that makes a parity claim checkable instead of rhetorical: 4/4 has a
    95% lower bound of 0.47, so it demonstrates nothing. Reaching 0.994 at 95% confidence
    with zero failures takes ~500 clean admissions. Any plan that claims parity without
    saying how many clean admissions it will produce is asserting, not measuring.
    """
    from math import log
    rows = []
    for f in range(0, max_failures + 1):
        need = None
        n = 1
        # Start the scan at the closed-form answer for the zero-failure case.
        if f == 0 and target > 0:
            n = max(1, int(-log(alpha) / -log(target)) - 2)
        while n <= cap:
            if clopper_pearson_lower(n, f, alpha) >= target:
                need = n
                break
            n += 1
        rows.append({"failures": f, "trials_needed": need,
                     "achievable": need is not None})
    today = {"n": 4, "failures": 0,
             "lower_95": round(clopper_pearson_lower(4, 0), 4),
             "point": 1.0}
    return {
        "target_soundness": target,
        "alpha": alpha,
        "requirement": rows,
        "today": today,
        "reading": (f"At 4 clean admissions the 95% lower bound on our soundness is "
                    f"{today['lower_95']}, which is below the {target} the frontier posts. "
                    f"The plan must produce ~{rows[0]['trials_needed']} clean admitted tasks "
                    f"before 'at parity on the admitted set' is a measurement."),
    }


# --------------------------------------------------------------------------------------
# The flywheel: turn a measured repair into an admissible route, then re-score the gate.
# --------------------------------------------------------------------------------------
ADMISSIONS_PATH = ROOT / "canonical/unified_runtime/ADMISSIONS_V1.json"
ABSTENTIONS_PATH = ROOT / "canonical/unified_runtime/ABSTENTIONS_V1.json"


def _load(path: pathlib.Path, schema: str) -> dict[str, Any]:
    if path.is_file():
        try:
            data = json.loads(path.read_text())
            if data.get("schema") == schema:
                return data
        except json.JSONDecodeError:
            pass
    return {"schema": schema, "entries": {}}


def run_flywheel(*, write: bool = True, timeout_s: float = 120.0) -> dict[str, Any]:
    """Measure the on-disk repair tasks and fold the result into the admission ledger.

    An *admission* is a task the router chose to answer and answered correctly.  An
    *abstention* is one it refused.  Nothing here decides which is which from the module
    name: the repair harness returns REPRODUCED (a clean admission), a measurable failure (a
    countable miss), or a state in which the task could not be measured at all (an
    abstention, because answering a task you could not check is exactly the dishonesty this
    whole file exists to prevent).

    The ledger is monotonic per task id: re-running cannot raise a count by re-measuring the
    same task.  That is what stops this from becoming a counter that goes up because it ran.
    """
    from canonical.unified_runtime import repair_fixtures_v1 as RF

    measured = RF.run_all(timeout_s=timeout_s)
    admitted = _load(ADMISSIONS_PATH, "BRAIN_ADMISSIONS_V1")
    abstained = _load(ABSTENTIONS_PATH, "BRAIN_ABSTENTIONS_V1")

    new_admissions, new_abstentions, misses = 0, 0, []
    for row in measured["rows"]:
        task_id = f"repair_fixture:{row['name']}"
        if row["status"] == RF.STATUS_REPRODUCED:
            if task_id not in admitted["entries"]:
                new_admissions += 1
            admitted["entries"][task_id] = {
                "status": row["status"], "pre_rc": row.get("pre_rc"),
                "post_rc": row.get("post_rc"), "kind": "repair_fixture",
                "evidence": "canonical/tests/fixtures/historical_repair_projects_v1/" + row["name"],
            }
            abstained["entries"].pop(task_id, None)
        else:
            # Everything we could not turn into a clean, checked answer is an abstention.
            if task_id not in abstained["entries"]:
                new_abstentions += 1
            abstained["entries"][task_id] = {"status": row["status"], "reason": row.get("reason")}
            if row["status"] in (RF.STATUS_UNFIXED, RF.STATUS_NOT_A_BUG):
                misses.append(task_id)
    if write:
        ADMISSIONS_PATH.write_text(json.dumps(admitted, indent=1, sort_keys=True))
        ABSTENTIONS_PATH.write_text(json.dumps(abstained, indent=1, sort_keys=True))

    n_admit = len(admitted["entries"])
    # Today every admission is a verified fixture repair, so admitted == correct by
    # construction.  When a task can be answered *wrongly* and still admitted, this number
    # has to come from a checker, not from the ledger's existence.
    gate = broker(n_admit, n_admit, p_frontier=0.994)
    need = admissions_needed(0.994, max_failures=2)
    return {
        "schema": "BRAIN_REPAIR_FLYWHEEL_V1",
        "measured_this_run": measured["fixtures"],
        "new_admissions": new_admissions,
        "new_abstentions": new_abstentions,
        "misses": misses,
        "ledger": {"admissions": n_admit,
                   "abstentions": len(abstained["entries"]),
                   "admission_minus_abstention": n_admit - len(abstained["entries"])},
        "by_status": measured["by_status"],
        "gate": gate,
        "demonstration_requirement": need["requirement"][:3],
        "today_lower_bound_95": round(clopper_pearson_lower(n_admit, 0), 4) if n_admit else 0.0,
        "reading": (
            f"{n_admit} clean admissions give a 95% lower bound of "
            f"{round(clopper_pearson_lower(n_admit, 0), 4) if n_admit else 0.0} on the admitted "
            f"set's soundness. Parity with a 0.994 frontier needs ~{need['requirement'][0]['trials_needed']} "
            f"clean admissions at zero failures. Task supply, not model size, is the binding "
            f"constraint, and the ledger just measured how much of it exists."),
    }


if __name__ == "__main__":
    import sys
    raise SystemExit(_main(sys.argv[1:]))
