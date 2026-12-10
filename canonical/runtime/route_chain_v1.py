#!/usr/bin/env python3
"""The route chain: one front door that walks the route instead of trusting its first guess.

What was measured before this file existed
------------------------------------------
`canonical/audits/front_door_reach_probe_v1.py`, 2026-12-10, 60 plain-English goals:

    R1 route reach (something callable in the top 5)        0.967
    R2 first hop (the top-1 candidate accepts the request)  0.017
    R3 the top-5 walk gets past an input-blocked candidate   0.900

The capability was not missing. It was *one hop away* and the front door never took the hop:
`solve()` executed `route.best` and returned what that one candidate said. When the best
candidate was, say, an archival engine whose first input is `size_bytes`, the goal died with
`FAIL_CLOSED__ENGINE_INPUTS_MISSING:size_bytes` while four other candidates in the same route
were runnable.

The trap this file was first written into, and the fix
-----------------------------------------------------
The first version of this walk stopped on the first candidate whose *own* status started with
PASS. Measured, that "solved" 9/60 goals — and every one of the 9 was an engine reporting PASS
about its **own** audit: `PASS__BENCH_COMPLETE__ALL_INSTANCES_PASS` (the frontier bench harness
ran the harness' own instances), `PASS__WORLD_FINGERPRINT_COMPUTED` (a rule-expiry engine
fingerprinted a world), `PASS__RECEIPT_BACKED_BOUND_CAPABILITY_EXECUTED` (a proof-instantiation
search). Not one carried an answer to the goal that was asked. That is the repo's own
"false-green oracle" failure mode and it was reintroduced here by a status-prefix rule.

So the stop rule is now **carrying**, not status:

    a candidate counts only if its result carries an answer the caller could use —
    `answer`, `output`, `code`, `solution`, `program`, `edited_source` or `patch`,
    non-empty, anywhere in the returned envelope (depth-limited) — AND its status says PASS/SOLVED.

An engine that reports PASS about its own measurement carries none of those, so it is skipped
and recorded as `PASS_WITHOUT_ANSWER` in the attempt log. That is a structural rule, not a
blocklist of engine names: any future engine that returns an answer passes it, and any engine
that answers about itself fails it.

What this file is not
--------------------
No new engine, capability, model, store, scoring function or retrieval. Ordering is the router's.
A candidate that asks for inputs the request never named is `BLOCKED_INPUT`; it is recorded and
skipped, never retried, never counted. Ids are deduplicated. Nothing is upgraded.

Usage
-----
    m.solve(goal, mode="CHAIN")                 # via the front door
    python3 -m canonical.runtime.route_chain_v1 --goal "..." --k 5
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from typing import Any, Mapping, Sequence

SCHEMA = "BRAIN_ROUTE_CHAIN_V1"
AUTHORITY = "NONE__SANDBOX_MEASUREMENT__CHAINED_EXECUTION_OF_EXISTING_CANDIDATES"

# Fields a caller can use. An envelope that carries none of them is not an answer to the goal,
# whatever its status says.
_ANSWER_FIELDS = ("answer", "output", "code", "solution", "program", "edited_source", "patch")
_ANSWER_SEARCH_DEPTH = 3


def answer_field(payload: Any, depth: int = _ANSWER_SEARCH_DEPTH) -> str | None:
    """Path of the first non-empty answer-carrying field, or None. Structural, name-agnostic."""
    if depth <= 0 or not isinstance(payload, Mapping):
        return None
    for field in _ANSWER_FIELDS:
        value = payload.get(field)
        if isinstance(value, str) and value.strip():
            return field
        if isinstance(value, (list, tuple)) and value:
            return field
        if isinstance(value, Mapping) and value:
            return field
    for key, value in payload.items():
        found = answer_field(value, depth - 1)
        if found:
            return f"{key}.{found}"
    return None


def _call_with_budget(model: Any, goal: str, capability_id: str, budget_s: float) -> dict[str, Any]:
    """One candidate, hard-walled by a thread so no engine's own timer can escape."""
    started = time.monotonic()
    box: dict[str, Any] = {}

    def _call() -> None:
        try:
            box["result"] = model.solve(goal, capability_id=capability_id)
        except Exception as exc:
            box["status"] = "EXC:" + type(exc).__name__

    worker = threading.Thread(target=_call, daemon=True)
    worker.start()
    worker.join(budget_s)
    seconds = round(time.monotonic() - started, 3)
    if "result" not in box:
        return {"status": box.get("status", "BUDGET"), "s": seconds, "carries": None}
    result = box["result"] or {}
    status = str(result.get("status"))
    carries = answer_field(result)
    return {"status": status, "s": seconds, "carries": carries}


def chain(
    model: Any,
    goal: str,
    *,
    k: int = 5,
    budget_s: float = 3.0,
) -> dict[str, Any]:
    """Walk the route's top-k in the router's own order until one candidate *answers*."""
    route = model.route(goal, top_k=max(1, int(k)))
    seen: set[str] = set()
    attempts: list[dict[str, Any]] = []
    solved_by: str | None = None
    for cand in route.get("candidates") or []:
        cid = cand.get("id")
        if not cid or cid in seen:
            continue
        seen.add(cid)
        outcome = _call_with_budget(model, goal, cid, budget_s)
        status = outcome["status"]
        carries = outcome["carries"]
        if status.startswith(("PASS", "SOLVED")) and not carries:
            status = "PASS_WITHOUT_ANSWER"
        attempts.append(
            {"candidate": cid, "kind": cand.get("kind"), "status": status, "carries": carries, "s": outcome["s"]}
        )
        if status.startswith(("PASS", "SOLVED")) and carries:
            solved_by = cid
            break
    return {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "operation": "ROUTE_CHAIN",
        "goal": goal,
        "k": k,
        "stop_rule": "first candidate whose result carries an answer AND whose status says PASS/SOLVED",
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
    for goal in args.goal or ["compute the median of a list of numbers"]:
        print(json.dumps(chain(model, goal, k=args.k, budget_s=args.budget_s), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
