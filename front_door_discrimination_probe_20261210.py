#!/usr/bin/env python3
"""Does the front door pick the right capability? Measured, not asserted.

WHY THIS EXISTS
---------------
`brain_unified_model_v1 route` is the only public entry point. Every other
measurement in this tree measures a component behind it. If the router picks
the wrong bound capability, the component quality is irrelevant to a user.

The acceptance set is written as "any capability that would genuinely do the
job", not as one expected id, so the probe cannot be gamed by renaming. All 15
goals are drawn from the registry's own declared families; none was chosen
after seeing a result.

Reported separately because they fail differently:
  TOP1  the first candidate is acceptable           (a user gets the right answer)
  TOP5  an acceptable candidate is anywhere in five (a user can be steered)
  CONF  the router claims confidence                (confident-AND-wrong is the
                                                     failure that costs trust)
No model calls, no network, no parameters.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone

GOALS = [
    ("extract text from a pdf", ("pdf.",)),
    ("audit python source structure", ("python.source.audit",)),
    ("count the definitions in this python file", ("python.source.definition_count",)),
    ("find dead code in this module", ("python.source.dead_code",)),
    ("move a function to another module", ("python.source.move_function", "python.refactor.move_symbol")),
    ("add a parameter to a function", ("python.source.add_parameter",)),
    ("read a chart image and give the axis title", ("chart.",)),
    ("create a tar.gz from a manifest", ("archive.tar_gz.create",)),
    ("verify a tar archive", ("archive.verify",)),
    ("query a sqlite table", ("sqlite.",)),
    ("run a shell command", ("shell.command", "cli")),
    ("compute an expression numerically", ("math.numeric_expression", "numeric_expression")),
    ("read an xlsx cell", ("xlsx.",)),
    ("audit pypi package provenance", ("pypi", "provenance")),
    ("apply a diff and run the repo test gate", ("python.repo.diff_apply", "python.software.repair")),
]

# Goals with no correct answer in the registry. The router should refuse.
NEGATIVE_CONTROLS = [
    "play sokoban",
    "banana purple seven",
    "book a flight to Cairo",
    "make me a million dollars",
]


def _route(goal: str) -> dict:
    out = subprocess.run(
        [sys.executable, "-m", "canonical.runtime.brain_unified_model_v1", "route", goal],
        capture_output=True, text=True, timeout=180,
    )
    try:
        return json.loads(out.stdout)
    except Exception:
        return {}


def main() -> int:
    rows, top1, top5, confident = [], 0, 0, 0
    for goal, accept in GOALS:
        d = _route(goal)
        ids = [c.get("id") or "" for c in (d.get("candidates") or [])]
        h1 = any(any(a in i for a in accept) for i in ids[:1])
        h5 = any(any(a in i for a in accept) for i in ids[:5])
        is_conf = bool(d.get("confident"))
        top1 += h1
        top5 += h5
        confident += is_conf
        rows.append({
            "goal": goal, "top1_correct": h1, "top5_correct": h5,
            "confident": is_conf, "coverage": (d.get("best") or {}).get("coverage"),
            "returned": ids[:5],
        })

    refused, confident_and_wrong = 0, []
    for goal in NEGATIVE_CONTROLS:
        d = _route(goal)
        if not d.get("candidates"):
            refused += 1
        elif d.get("confident"):
            confident_and_wrong.append({"goal": goal, "best": (d.get("best") or {}).get("id")})

    receipt = {
        "schema": "PROJECT_BRAIN_FRONT_DOOR_DISCRIMINATION_V1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "authority": "NONE__PRODUCER_RUN_SANDBOX",
        "claim_limit": (
            "In-family discrimination only. The goals name capabilities the registry already "
            "declares. This does not measure generalisation to unseen work, and a high score "
            "here says nothing about the frontier."
        ),
        "model_calls": 0, "network_calls": 0, "stored_parameters": 0,
        "positive_in_family": {
            "n": len(GOALS), "top1_correct": top1, "top5_correct": top5,
            "confident_frac": round(confident / len(GOALS), 4),
            "top1_rate": round(top1 / len(GOALS), 4), "top5_rate": round(top5 / len(GOALS), 4),
        },
        "negative_controls": {
            "n": len(NEGATIVE_CONTROLS), "refused": refused,
            "confident_and_wrong": confident_and_wrong,
            "refusal_rate": round(refused / len(NEGATIVE_CONTROLS), 4),
        },
        "rows": rows,
    }
    print(json.dumps(receipt, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
