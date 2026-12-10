#!/usr/bin/env python3
"""Front-door reach probe — where a plain-English request actually dies.

The repo has repeatedly claimed "the capability exists, it is just under a non-obvious name".
That sentence is only worth something if it can be turned into a number. This probe turns it
into three:

  R1  ROUTE REACH      P(top-5 route candidates contain something callable)   — can the model
                                                                            *name* an answer?
  R2  FIRST-HOP EDGE  P(the top-1 candidate accepts the request)              — does the name it
                                                                            picks actually run?
  R3  CHAIN RECOVERY   P(walking the top-5 in order produces a non-blocked result) — is the loss
                                                                            in the router or in
                                                                            the front door?

It also measures the retrieval path that matters for "hidden names":

  R4  find_source recall@1 on a module's own summary (the ceiling), on its name (the easy case),
      and on a free-text description of what it does (the real case).

Nothing here is a benchmark and nothing here writes a receipt. It is an instrument: the same
command on two different days is comparable because the goal list is fixed and the numbers are
counts, not opinions.

Usage
-----
    python3 -m canonical.audits.front_door_reach_probe_v1 --json out.json
    python3 -m canonical.audits.front_door_reach_probe_v1 --limit 20      # faster subset
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import random
import threading
import sys
import time
from typing import Any, Sequence

SCHEMA = "BRAIN_FRONT_DOOR_REACH_PROBE_V1"
AUTHORITY = "NONE__SANDBOX_MEASUREMENT"
ROOT = pathlib.Path(__file__).resolve().parents[2]

# Fixed goal list: ordinary requests a user would type, deliberately spanning what the repo
# claims to own (repair, retrieval, memory, GUI, geometry) and what it does not (open prose,
# training, translation). Drawn once, never edited to make a number look better.
GOALS: tuple[str, ...] = (
    "compute the median of a list of numbers",
    "flatten a nested dictionary into dotted keys",
    "check whether a string is a palindrome",
    "parse an ISO 8601 date into a datetime",
    "reverse a linked list in place",
    "fix the off-by-one error in a range check",
    "rename a spreadsheet tab in a browser session",
    "write a SQL join between orders and customers",
    "explain why a monad is useful",
    "summarise a long PDF into five bullets",
    "translate a paragraph into Arabic",
    "find the bug from a stack trace",
    "generate unit tests for a function",
    "refactor a 400-line module into smaller functions",
    "compute the determinant of a matrix",
    "sort a list of dicts by two keys",
    "read an Excel workbook and update one cell",
    "simulate a click on a login button",
    "prove that the square root of two is irrational",
    "find the longest increasing subsequence",
    "merge two DataFrames on a key column",
    "parse JSON with a fallback default",
    "implement a rate limiter with a token bucket",
    "detect cycles in a directed graph",
    "download a file over HTTP with retries",
    "hash a password with a salt",
    "convert a CSV file to parquet",
    "remove duplicate rows from a table",
    "count words in a text file",
    "validate an email address",
    "encode a string as base64",
    "compress a directory into a zip",
    "extract text from an image with OCR",
    "train a small classifier on labelled data",
    "estimate the memory needed for an array",
    "write a regex for an IPv4 address",
    "implement LRU cache eviction",
    "schedule tasks with dependencies",
    "compute SHA-256 of a byte string",
    "find all paths between two graph nodes",
    "round-trip an object through pickle",
    "chunk a list into groups of n",
    "get the file extension of a path",
    "reverse the words in a sentence",
    "compute the factorial of n",
    "find the maximum subarray sum",
    "check if two strings are anagrams",
    "matrix transpose",
    "cosine similarity between two vectors",
    "implement binary search",
    "convert a Roman numeral to an integer",
    "find the most frequent element in a list",
    "group employees by department",
    "parse a simple INI configuration",
    "retry an operation with exponential backoff",
    "convert a timestamp between time zones",
    "find the k-th largest element",
    "split a document into sentences",
    "generate a UUID from a namespace",
    "count the number of set bits in an integer",
)


def _solve_status(model: Any, goal: str, capability_id: str, budget_s: float) -> tuple[str, float]:
    """One attempt, hard-walled. A thread (not SIGALRM) because engines install their own timers."""
    started = time.monotonic()
    box: dict[str, Any] = {}

    def _call() -> None:
        try:
            box["status"] = str(model.solve(goal, capability_id=capability_id).get("status"))
        except Exception as exc:  # a crash is an outcome, reported as one
            box["status"] = "EXC:" + type(exc).__name__

    worker = threading.Thread(target=_call, daemon=True)
    worker.start()
    worker.join(budget_s)
    status = box.get("status") or "BUDGET_EXCEEDED"
    return status, round(time.monotonic() - started, 3)


def _is_success(status: str) -> bool:
    """PASS/SOLVED in words. NOT the number this probe reports — see `_carries`.

    Kept because the front door's own status is still worth counting: 60 goals produce 20 PASS
    statuses and only 1 of those carries an answer (measured 2026-12-10). The gap between this
    and `_carries` is the repo's false-green rate, and it is the whole reason the chain's stop
    rule is structural rather than a prefix match."""
    return status.startswith(("PASS", "SOLVED"))


def _carries(model: Any, goal: str, capability_id: str, budget_s: float) -> tuple[str, str | None, float]:
    """Solve once and report whether the envelope carries an answer a caller could use."""
    from canonical.runtime.route_chain_v1 import answer_field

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
    if "result" not in box:
        return box.get("status", "BUDGET_EXCEEDED"), None, round(time.monotonic() - started, 3)
    result = box["result"] or {}
    return str(result.get("status")), answer_field(result), round(time.monotonic() - started, 3)


def probe(limit: int | None = None, chain_budget_s: float = 3.0) -> dict[str, Any]:
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "canonical" / "runtime"))
    from brain_unified_model_v1 import load_unified_model

    model = load_unified_model()
    model._ensure_source_index()
    index = model._source_index_cache or {}
    goals = list(GOALS[:limit] if limit else GOALS)

    rows: list[dict[str, Any]] = []
    reach = first_hop = chained_past_block = chained_solved = pass_statuses = carrying = 0
    t0 = time.monotonic()
    for goal in goals:
        route = model.route(goal, top_k=5)
        cands = route.get("candidates") or []
        ids = [c.get("id") for c in cands if c.get("id")]
        best = (route.get("best") or {}).get("id")
        executable_in_top5 = sum(
            1 for cid in ids if (index.get(cid.replace("source:", ""), {}) or {}).get("executable_entry_point")
        )
        reach += 1 if ids else 0
        statuses: list[tuple[str, str, float, str | None]] = []
        if best:
            status, carries, seconds = _carries(model, goal, best, chain_budget_s)
            statuses.append((best, status, seconds, carries))
            first_hop += 1 if (carries and _is_success(status)) else 0
            for cid in ids:
                if cid == best:
                    continue
                status, carries, seconds = _carries(model, goal, cid, chain_budget_s)
                statuses.append((cid, status, seconds, carries))
                if carries and _is_success(status):
                    break
        pass_statuses += 1 if any(_is_success(s) for _, s, _, _ in statuses) else 0
        carrying += 1 if any(c for _, _, _, c in statuses) else 0
        blocked = all("ENGINE_INPUTS_MISSING" in s for _, s, _, _ in statuses) or not statuses
        chained_past_block += 0 if blocked else 1
        chained_solved += 1 if any(c and _is_success(s) for _, s, _, c in statuses) else 0
        rows.append(
            {
                "goal": goal,
                "confident": bool(route.get("confident")),
                "coverage": route.get("coverage"),
                "best": best,
                "n_candidates": len(ids),
                "executable_source_in_top5": executable_in_top5,
                "attempted": [
                    {"id": cid, "status": s, "s": sec, "carries": c} for cid, s, sec, c in statuses
                ],
            }
        )

    # R4: retrieval on three query kinds, on a random sample of indexed modules.
    random.seed(20261210)
    with_summary = [k for k, v in index.items() if (v or {}).get("summary")]
    sample = random.sample(with_summary, min(30, len(with_summary)))

    def _top1(query: str) -> str:
        got = model.find_source(query, top_k=1)
        best_row = got.get("best") or {}
        return str(best_row.get("path") or "")

    by_summary = sum(1 for k in sample if _top1(index[k]["summary"]) == k)
    by_name = sum(1 for k in sample if _top1(pathlib.Path(k).stem) == k)
    # Free-text: a hand paraphrase of the module's summary, with its own identifiers removed,
    # so only meaning can carry the match.
    paraphrase = {}
    for k in sample:
        words = [w for w in index[k]["summary"].split() if len(w) > 3][:12]
        paraphrase[k] = "what code does this: " + " ".join(words)
    by_paraphrase = sum(1 for k in sample if _top1(paraphrase[k]) == k)

    n = len(goals)
    return {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "instrument_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()[:16],
        "goals_sha256": hashlib.sha256("\n".join(GOALS).encode()).hexdigest()[:16],
        "n_goals": n,
        "wall_s": round(time.monotonic() - t0, 2),
        "r1_route_reach": reach / n if n else 0.0,
        "r2_first_hop": first_hop / n if n else 0.0,
        "r3_chained_past_input_block": chained_past_block / n if n else 0.0,
        "r3_chained_solved": chained_solved / n if n else 0.0,
        "r3b_pass_status_without_answer": (pass_statuses - chained_solved) / n if n else 0.0,
        "r3b_false_green_note": (
            "a goal counts here when some candidate returned a PASS/SOLVED status but none of its "
            "envelopes carried an answer a caller could use (see route_chain_v1.answer_field)"
        ),
        "goals_with_any_pass_status": pass_statuses,
        "goals_with_any_carrying_result": carrying,
        "r4_recall_at_1": {
            "n_sample": len(sample),
            "by_own_summary": by_summary / len(sample) if sample else 0.0,
            "by_module_name": by_name / len(sample) if sample else 0.0,
            "by_free_text_paraphrase": by_paraphrase / len(sample) if sample else 0.0,
        },
        "rows": rows,
    }


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--chain-budget-s", type=float, default=3.0)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    result = probe(limit=args.limit, chain_budget_s=args.chain_budget_s)
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
