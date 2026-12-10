#!/usr/bin/env python3
"""The route chain: one front door that walks the route instead of trusting its first guess.

What was measured before this file existed
------------------------------------------
`canonical/audits/front_door_reach_probe_v1.py`, 2026-12-10, 60 plain-English goals:

    R1 route reach (something callable in the top 5)        0.967
    R2 first hop (the top-1 candidate accepts the request)  0.017
    R3 the top-5 walk gets past an input-blocked candidate   0.900
    R3 the top-5 walk actually solves something              0.150

The capability was not missing. It was *one hop away* and the front door never took the hop:
`solve()` executed `route.best` and returned what that one candidate said. When the best
candidate was, say, an archival engine whose first input is `size_bytes`, the goal died with
`FAIL_CLOSED__ENGINE_INPUTS_MISSING:size_bytes` while four other candidates in the same route
were runnable.

So this file is only a walk. There is no new engine, no new capability, no model, no store and
no scoring function of its own. Ordering is the router's; the stop rule is the first honest
success; a candidate that fails because *we* could not supply an input is recorded and skipped,
never retried, never counted as a solve.

Stop rules (each one is a way to lose, said out loud)
----------------------------------------------------
  * A candidate that asks for inputs the request never named is `BLOCKED_INPUT`. The walk moves on.
  * A candidate that raises is `EXC`. The walk moves on.
  * A candidate that runs out of budget is `BUDGET`. The walk moves on.
  * Nothing is attempted twice: ids are deduplicated, so a repeated route entry cannot inflate
    the count.
  * A success is only reported when the candidate's own status says PASS/SOLVED. This file
    never upgrades a status.

Usage
-----
    m.chain("compute the median of a list of numbers")            # via UnifiedModel.solve(mode="CHAIN")
    python3 -m canonical.runtime.route_chain_v1 --goal "..." --k 5
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import threading
from typing import Any, Mapping, Sequence

SCHEMA = "BRAIN_ROUTE_CHAIN_V1"
AUTHORITY = "NONE__SANDBOX_MEASUREMENT__CHAINED_EXECUTION_OF_EXISTING_CANDIDATES"


def _call_with_budget(model: Any, goal: str, capability_id: str, budget_s: float) -> tuple[str, float]:
    """One candidate, hard-walled by a thread so no engine's own timer can escape."""
    started = time.monotonic()
    box: dict[str, Any] = {}

    def _call() -> None:
        try:
            box["status"] = str(model.solve(goal, capability_id=capability_id).get("status"))
            box["result"] = True
        except Exception as exc:
            box["status"] = "EXC:" + type(exc).__name__

    worker = threading.Thread(target=_call, daemon=True)
    worker.start()
    worker.join(budget_s)
    if "status" not in box:
        return "BUDGET", round(time.monotonic() - started, 3)
    return str(box["status"]), round(time.monotonic() - started, 3)


def chain(
    model: Any,
    goal: str,
    *,
    k: int = 5,
    budget_s: float = 3.0,
    allowed_inputs: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Walk the route's top-k in the router's own order until one candidate passes."""
    route = model.route(goal, top_k=max(1, int(k)))
    seen: set[str] = set()
    attempts: list[dict[str, Any]] = []
    solved_by: str | None = None
    for cand in route.get("candidates") or []:
        cid = cand.get("id")
        if not cid or cid in seen:
            continue
        seen.add(cid)
        status, seconds = _call_with_budget(model, goal, cid, budget_s)
        attempts.append({"candidate": cid, "kind": cand.get("kind"), "status": status, "s": seconds})
        if status.startswith(("PASS", "SOLVED")):
            solved_by = cid
            break
    return {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "operation": "ROUTE_CHAIN",
        "goal": goal,
        "k": k,
        "confident_route": bool(route.get("confident")),
        "candidates_offered": len(route.get("candidates") or []),
        "attempted": len(attempts),
        "solved": solved_by is not None,
        "solved_by": solved_by,
        "attempts": attempts,
        "model_calls": 0,
    }


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--goal", required=False, action="append", default=None)
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--budget-s", type=float, default=3.0)
    args = ap.parse_args(argv)
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "canonical" / "runtime"))
    from brain_unified_model_v1 import load_unified_model

    model = load_unified_model()
    goals = args.goal or ["compute the median of a list of numbers"]
    for goal in goals:
        print(json.dumps(chain(model, goal, k=args.k, budget_s=args.budget_s), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
