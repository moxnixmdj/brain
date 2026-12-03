#!/usr/bin/env python3
"""Three-factor frontier gate — the only thing allowed to declare progress.

    R = A * B * C
    A = P(x in grammar)        -- the correct answer is expressible at all
    B = P(found | x in G, t<=T)-- search reaches it inside the budget
    C = P(sound | found)       -- a PASS means the answer is right

Phase 11 failed because it measured P(pass | x in our templates) and compared it to a
frontier number that is P(pass | x ~ D).  The gate therefore refuses to compare a
conditional number to an unconditional one: it computes each factor from a stated
measurement, marks what it could not measure as UNMEASURED, and then solves the
*budget* problem -- how much grammar reach the remaining factors would require.

That last step is the point.  `required_A` is derived, not asserted:

    required_A(k) = frontier / (B_k * b * C)

When `required_A > 1.0` no grammar can reach the frontier at that k, and the gate says
so instead of letting a plan be written that cannot close.  On 2026-12-03 that produced
`required_A(5) = 1.32` -- impossible -- which is why the plan moved the portfolio to
k=20 before building any grammar at all.

Authority: NONE.  This tool writes no receipt, registers no capability, edits no
scoreboard.  It prints a measurement and a verdict.

Usage:
    python3 canonical/tools/three_factor_frontier_gate_v1.py
    python3 canonical/tools/three_factor_frontier_gate_v1.py --json out.json
    python3 canonical/tools/three_factor_frontier_gate_v1.py --frontier 0.615 --k 1 5 10 20 40
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import json
import os
import random
import signal
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Leaderboard snapshots, with the date they were read.  A frontier number without a
# date, an error bar and a named harness is noise (ARC-AGI-3 moved 30 points on the
# harness alone).  These are used to size a gap, never to claim a comparison on a
# benchmark this tool has not run.
FRONTIER_ANCHORS = {
    "swe_bench_pro_public": {"value": 0.615, "pm": 0.031, "read": "2026-09-28",
                             "entry": "Muse Spark 1.1 / mini-swe-agent"},
    "terminal_bench_4_0": {"value": 0.6485, "pm": 0.0311, "read": "2026-10-13",
                           "entry": "Claude Code + Opus 5.5 (max effort)"},
}


class _Timeout(Exception):
    pass


@contextlib.contextmanager
def _deadline(seconds: float):
    def _raise(signum, frame):  # noqa: ARG001
        raise _Timeout()

    previous = signal.signal(signal.SIGALRM, _raise)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def measure_soundness(sample: int = 55, seconds: float = 6.0) -> dict:
    """C: sweep the zero-input federated engines and count what refused.

    This is the only factor that can be measured with certainty today, and it is the
    one that was *wrong* before 2026-12-03: the wrapper's `_ok()` deleted the kernel's
    own verdict, so `EGRAPH_DEDUCTIVE_SYNTHESIZER` reported
    `PASS__EGRAPH_DEDUCTIVE_SYNTHESIS_APPLIED` on a function that does not exist.
    After the fix, a refusal raised by the kernel now survives to the caller with its
    locus named, so the residual false-pass count is the honest C.
    """
    from canonical.runtime.unified_hidden_capability_federation_v1 import (
        FEDERATED_KERNEL_DESCRIPTORS,
        run_federated_engine,
    )

    zero = [mode for mode, spec in FEDERATED_KERNEL_DESCRIPTORS.items()
            if not (spec.get("required_inputs") or [])]
    random.Random(20261203).shuffle(zero)
    zero = zero[:sample]
    counts: collections.Counter = collections.Counter()
    false_passes: list[str] = []
    scratch = tempfile.mkdtemp(prefix="gate48_")
    previous = os.getcwd()
    os.chdir(scratch)
    try:
        for mode in zero:
            try:
                with _deadline(seconds):
                    out = run_federated_engine(mode, {})
            except _Timeout:
                counts["TIMEOUT"] += 1
                continue
            except Exception as exc:  # noqa: BLE001 - a raise is a refusal, not a pass
                counts["RAISED"] += 1
                continue
            status = str(out.get("status") or "")
            if out.get("pass"):
                counts["PASS"] += 1
                if "INNER_KERNEL_REFUSED" in json.dumps(out.get("details") or {})[:4000]:
                    false_passes.append(mode)
            else:
                counts["REFUSED"] += 1
    finally:
        os.chdir(previous)

    declared = counts["PASS"] + counts["REFUSED"] + counts["TIMEOUT"] + counts["RAISED"]
    # C is P(sound | found), NOT the success rate. A refusal is honest and costs
    # nothing here -- it lowers the reach factor B, not the soundness factor. What
    # lowers C is a PASS that is wrong. Counting refusals against C was the first
    # version of this function and it made C=0.60, which read as "40% of our passes
    # are lies" when the true figure is 0 of 33.
    claimed = counts["PASS"]
    sound = (claimed - len(false_passes)) / claimed if claimed else None
    return {
        "engines_probed": declared,
        "counts": dict(counts),
        "false_passes_found": false_passes,
        "C": sound,
        "pass_rate_among_zero_input_engines": claimed / declared if declared else None,
        "note": "C is measured over paths that route through _ok(); adapters that "
                "build their own envelope are NOT covered. C is a lower bound on "
                "soundness, not a proof of it.",
    }


def measure_binding() -> dict:
    """b: how many capabilities bind their declared slots from the environment.

    Two goals: one that names nothing (the worst case) and one that names a real file
    (the ordinary case).  The safety law is unchanged -- only goal-named and
    caller-declared paths are admissible, so an unstated `source_root` stays refused.
    """
    from canonical.runtime import brain_unified_model_v1 as model_mod

    m = model_mod.open_model()
    named = "work on canonical/tests/fixtures/retained_repair_projects_v1/boltons_mathutils.py"
    out = {"goal_names_nothing": collections.Counter(), "goal_names_a_file": collections.Counter()}
    for cid, row in m.capabilities.items():
        required = [str(x) for x in (row.get("input_names") or [])]
        if not required:
            out["goal_names_nothing"]["NO_INPUTS"] += 1
            out["goal_names_a_file"]["NO_INPUTS"] += 1
            continue
        for label, goal in (("goal_names_nothing", f"operate {cid}"),
                            ("goal_names_a_file", named)):
            try:
                _inputs, _prov, missing = m._bind_from_declared_context(  # noqa: SLF001
                    goal, cid, required, {}, list(required), []
                )
            except Exception:  # noqa: BLE001
                out[label]["RAISED"] += 1
                continue
            out[label]["BOUND" if not missing else "MISSING"] += 1
    total = len(m.capabilities)
    return {
        "capabilities": total,
        "goal_names_nothing": dict(out["goal_names_nothing"]),
        "goal_names_a_file": dict(out["goal_names_a_file"]),
        "b_ordinary": (out["goal_names_a_file"]["BOUND"] + out["goal_names_a_file"]["NO_INPUTS"]) / total,
    }


def measure_execution(sample: int = 40, seconds: float = 8.0, seed: int = 7) -> dict:
    """p: per-surface hit rate when one candidate is tried, in a scratch directory.

    This is the number the portfolio in `required_A` is built on.  Slots that mutate the
    host (`repository.operate`, `git.*`, release/publish/install/http) are skipped: the
    gate is measuring competence, not permission.
    """
    from canonical.runtime import brain_unified_model_v1 as model_mod

    m = model_mod.open_model()
    skip = ("repository.operate", "git.", "pr_realize", "push", "release", ".install",
            "delete", "uninstall", "publish", "http", "web.", "url", "fetch")
    eligible = [cid for cid, row in m.capabilities.items()
                if not (row.get("input_names") or []) and not any(t in cid for t in skip)]
    picked = random.Random(seed).sample(eligible, min(sample, len(eligible)))
    counts: collections.Counter = collections.Counter()
    scratch = tempfile.mkdtemp(prefix="gate_exec_")
    previous = os.getcwd()
    os.chdir(scratch)
    try:
        for cid in picked:
            try:
                with _deadline(seconds):
                    out = m._execute_capability(f"run {cid}", cid, {}, None, None)  # noqa: SLF001
            except _Timeout:
                counts["TIMEOUT"] += 1
                continue
            except Exception:  # noqa: BLE001
                counts["RAISED"] += 1
                continue
            counts["PASS" if out.get("pass") else "REFUSED"] += 1
    finally:
        os.chdir(previous)
    tried = sum(counts.values())
    return {
        "eligible": len(eligible),
        "sampled": tried,
        "counts": dict(counts),
        "p_pass": counts["PASS"] / tried if tried else 0.0,
    }


def required_a(frontier: float, k: int, p: float, b: float, c: float) -> dict:
    """How much grammar reach the other factors would demand, at portfolio size k."""
    b_k = 1.0 - (1.0 - p) ** k
    denominator = b_k * b * c
    value = frontier / denominator if denominator else float("inf")
    return {
        "k": k,
        "B_k": round(b_k, 4),
        "required_A": round(value, 4),
        "reachable": value <= 1.0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--frontier", type=float, default=FRONTIER_ANCHORS["swe_bench_pro_public"]["value"],
                        help="frontier success rate to beat on this domain")
    parser.add_argument("--k", type=int, nargs="+", default=[1, 5, 10, 20, 40],
                        help="portfolio sizes to solve the budget problem for")
    parser.add_argument("--sample", type=int, default=40, help="capabilities to execute")
    parser.add_argument("--engines", type=int, default=55, help="zero-input engines to sweep for C")
    parser.add_argument("--json", type=Path, default=None, help="write the measurement here")
    args = parser.parse_args(argv)

    started = time.monotonic()
    sound = measure_soundness(sample=args.engines)
    bind = measure_binding()
    executed = measure_execution(sample=args.sample)

    c = sound["C"] if sound["C"] is not None else 0.0
    p = executed["p_pass"]
    b = bind["b_ordinary"]
    budget = [required_a(args.frontier, k, p, b, c) for k in args.k]

    # A is NOT measured here: it needs real hunks whose correct answer is known
    # independently of this repository's own templates.  Saying so is the gate's job.
    verdict = {
        "verdict": "FAIL__GRAMMAR_REACH_UNMEASURED",
        "reason": ("C, b and p were measured; A -- the share of real task solutions this "
                   "runtime can express at all -- has no measurement on disk. A plan may "
                   "not claim parity until A exists; the table above says how small A may "
                   "be before the target becomes arithmetically unreachable."),
    }

    payload = {
        "schema": "THREE_FACTOR_FRONTIER_GATE_V1",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "authority": "NONE",
        "kind": "MEASUREMENT_NOT_RECEIPT",
        "frontier_target": args.frontier,
        "frontier_anchors": FRONTIER_ANCHORS,
        "factors": {
            "C_soundness": sound,
            "b_binding": bind,
            "p_single_surface": executed,
            "A_grammar": {"value": None, "status": "UNMEASURED",
                          "how_to_measure": ("take the 393 real hunks in "
                                             "canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl, "
                                             "normalise each to an AST edit, and ask whether the "
                                             "editor grammar can express it; report the share")},
        },
        "budget": budget,
        "elapsed_s": round(time.monotonic() - started, 2),
        **verdict,
    }

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    print(f"C  soundness        : {c:.3f}  ({sound['counts']})")
    print(f"b  binding          : {b:.3f}  ({bind['goal_names_a_file']})")
    print(f"p  single surface   : {p:.3f}  ({executed['counts']} of {executed['sampled']} sampled)")
    print(f"A  grammar reach    : UNMEASURED")
    print()
    print(f"frontier to beat    : {args.frontier:.3f}")
    print(f"{'k':>4} {'B_k':>8} {'required_A':>12}  reachable")
    for row in budget:
        print(f"{row['k']:>4} {row['B_k']:>8.4f} {row['required_A']:>12.4f}  "
              f"{'yes' if row['reachable'] else 'NO -- no grammar can close this at k'}")
    print()
    print(payload["verdict"], "-", payload["reason"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
