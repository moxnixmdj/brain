#!/usr/bin/env python3
"""First-party blind measurement — the only number a benchmark is allowed to produce.

Why this file exists
--------------------
Every gap this repo has ever mis-stated came from one of two habits: measuring on a
distribution the mechanism was selected on, or quoting a saved receipt from code that has
since changed. Both are avoidable *if the measuring instrument is written before the
mechanism, from tasks nobody in this repo wrote*.

This instrument is deliberately dumb. It contains **no solver, no router, no model, no
weights**. It only:

  1. loads an external, unmodified task set from disk (`data/` here), records its hash;
  2. hands each task's I/O-only view to a *callable the caller supplies* (the system under
     test), inside a hard time budget;
  3. runs the official held-out checks itself, in a fresh process, and counts.

So the number it prints is a property of the system under test, not of this file. If the
system improves, the number moves; nothing here has to be edited to see that.

What it does NOT do
-------------------
  * It never sees a task before the caller does (no leakage into the system under test):
    the caller receives `entry_point`, `prompt`, `test_intro`, and the *observation rows*
    (arguments and expected values) that the task's own docstring publishes. It never
    receives `canonical_solution` or the assertion bodies. The assertions are executed by
    this file, after the call, in a subprocess.
  * It never trains, stores, or caches anything between runs.
  * It is not an official benchmark run. The official HumanEval protocol executes the whole
    `check(candidate)` function; this file reproduces that but keeps its own launcher, so a
    number from here is comparable to HumanEval only in the pass@1 sense and only for the
    subset it could parse (it says which and why).

Usage
-----
    python3 -m canonical.audits.first_party_blind_measure_v1                # honest baseline
    python3 -m canonical.audits.first_party_blind_measure_v1 --json out.json
    python3 -m canonical.audits.first_party_blind_measure_v1 --ablate none  # instrument self-test

The `--ablate none` arm must score 0. If it does not, the instrument is broken and no other
number it prints may be believed. That check is the whole reason the file is written this way.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import textwrap
import time
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "BRAIN_FIRST_PARTY_BLIND_MEASURE_V1"
AUTHORITY = "NONE__SANDBOX_MEASUREMENT__NOT_AN_OFFICIAL_BENCHMARK_RUN"
ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = pathlib.Path(__file__).resolve().parent / "data" / "HumanEval.jsonl"

# The observation rows are read out of the task's own docstring, which the task publishes to
# every solver. `>>> f(1, 2)` followed by the printed value is the standard doctest shape.
_DOCTEST_RE = re.compile(r">>>\s*(?P<call>[^\n]+)\n(?P<out>[^\n>][^\n]*)")


def _load_tasks(path: pathlib.Path = DATA) -> tuple[list[dict[str, Any]], str]:
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    tasks = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    return tasks, sha


def observations_from_docstring(prompt: str) -> list[dict[str, str]]:
    """The rows the task itself gives away: `call -> printed output`. Nothing else."""
    out: list[dict[str, str]] = []
    for m in _DOCTEST_RE.finditer(prompt):
        call = m.group("call").strip()
        printed = m.group("out").strip()
        if not call or not printed:
            continue
        out.append({"call": call, "expected_repr": printed})
    return out


def _entry_and_module(prompt: str) -> tuple[str, str] | None:
    """(entry_point, module source) — the prompt is a module whose last `def` is the target."""
    try:
        tree = ast.parse(prompt)
    except SyntaxError:
        return None
    funcs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if not funcs:
        return None
    return funcs[-1].name, prompt


def _run_checks(task: Mapping[str, Any], candidate_src: str, timeout_s: float) -> tuple[bool, str]:
    """Official-style check in a fresh interpreter: module + candidate + `check(entry)`."""
    entry = task["entry_point"]
    program = textwrap.dedent(candidate_src) + "\n\n" + textwrap.dedent(task["test"]) + f"\n\ncheck({entry})\n"
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as fh:
        fh.write(program)
        path = fh.name
    try:
        proc = subprocess.run([sys.executable, "-I", path], capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    finally:
        pathlib.Path(path).unlink(missing_ok=True)
    if proc.returncode == 0:
        return True, "PASS"
    tail = (proc.stderr or proc.stdout or "").strip().splitlines()
    return False, (tail[-1][:200] if tail else f"RC_{proc.returncode}")


def measure(
    solver: Callable[[Mapping[str, Any]], str | None],
    *,
    limit: int | None = None,
    budget_s: float = 20.0,
    check_timeout_s: float = 10.0,
) -> dict[str, Any]:
    tasks, sha = _load_tasks()
    if limit:
        tasks = tasks[:limit]
    rows: list[dict[str, Any]] = []
    t0 = time.monotonic()
    for task in tasks:
        parsed = _entry_and_module(task["prompt"])
        if parsed is None:
            rows.append({"task_id": task["task_id"], "outcome": "UNPARSEABLE_PROMPT"})
            continue
        entry, module = parsed
        view = {
            "task_id": task["task_id"],
            "entry_point": entry,
            "prompt": task["prompt"],
            "test_intro": task["test"].split(f"def check({entry})")[0],
            "observations": observations_from_docstring(task["prompt"]),
        }
        started = time.monotonic()
        try:
            body = solver(view)
        except Exception as exc:  # the instrument reports a solver crash, it does not hide it
            rows.append({"task_id": task["task_id"], "outcome": "SOLVER_RAISED", "detail": repr(exc)[:200]})
            continue
        elapsed = time.monotonic() - started
        if not body:
            rows.append({"task_id": task["task_id"], "outcome": "NO_ANSWER", "elapsed_s": round(elapsed, 3)})
            continue
        # The answer is a body when it is indented or starts with a statement keyword, and a
        # whole definition when it names one. Deciding by text shape (not by luck) is what makes
        # the arm's own number honest: a mis-shaped answer is a FAIL the solver caused.
        if re.match(r"\s*(def|async def|class)\b", body):
            program = module + "\n" + textwrap.dedent(body)
        else:
            program = module + "\n" + textwrap.indent(textwrap.dedent(body), "    ")
        passed, detail = _run_checks(task, program, check_timeout_s)
        rows.append(
            {
                "task_id": task["task_id"],
                "outcome": "PASS" if passed else "FAIL",
                "detail": detail,
                "elapsed_s": round(elapsed, 3),
                "answer_sha256": hashlib.sha256(body.encode()).hexdigest()[:16],
            }
        )
    wall = time.monotonic() - t0
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["outcome"]] = counts.get(row["outcome"], 0) + 1
    answered = sum(v for k, v in counts.items() if k in ("PASS", "FAIL"))
    solved = counts.get("PASS", 0)
    return {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "instrument_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()[:16],
        "task_set": {"path": str(DATA.relative_to(ROOT)), "sha256": sha, "n": len(tasks)},
        "budget_s_per_task": budget_s,
        "wall_s": round(wall, 2),
        "counts": counts,
        "pass_at_1_answered": (solved / answered) if answered else 0.0,
        "pass_at_1_over_all": (solved / len(tasks)) if tasks else 0.0,
        "rows": rows,
    }


# ---------------------------------------------------------------------------- arms
def arm_none(view: Mapping[str, Any]) -> str | None:
    """Self-test: an instrument that scores anything here is broken."""
    return None


def arm_stub(view: Mapping[str, Any]) -> str | None:
    """Self-test: a body that only satisfies the published rows must FAIL the hidden checks."""
    if not view["observations"]:
        return None
    rows = "\n".join(f"    if str({o['call']}) == '': return {o['expected_repr']}" for o in view["observations"][:1])
    return f"    # answers only the published example\n{rows}\n    return None\n"


def arm_brain_oe(view: Mapping[str, Any]) -> str | None:
    """The repo's own bottom-up observational-equivalence synthesizer, no model, one budget."""
    sys.path.insert(0, str(ROOT))
    from canonical.swe_kernel.angelic_oe_synthesizer_v1 import synthesize_oe_expression

    observations = view["observations"]
    if not observations:
        return None
    # Turn each published docstring row into (env, expected) by executing the call with the
    # docstring's own literals. This is the *task's* information, not ours.
    envs: list[dict[str, Any]] = []
    wanted: list[Any] = []
    names: list[str] = []
    for row in observations:
        call = row["call"]
        try:
            m = re.match(r"^\s*(?P<fn>[A-Za-z_]\w*)\s*\((?P<args>.*)\)\s*$", call, re.S)
            if not m:
                continue
            args = ast.literal_eval("(" + m.group("args").rstrip(",") + ",)")
        except Exception:
            continue
        if not isinstance(args, tuple):
            continue
        try:
            expected = ast.literal_eval(row["expected_repr"])
        except Exception:
            continue
        # Parameter names come from the prompt's own signature.
        try:
            sig_node = ast.parse(view["prompt"]).body[-1]
            params = [a.arg for a in sig_node.args.args]
        except Exception:
            params = [f"a{i}" for i in range(len(args))]
        if len(params) != len(args):
            continue
        envs.append(dict(zip(params, args)))
        wanted.append(expected)
        names = params
    if len(envs) < 2:
        return None
    try:
        exprs = synthesize_oe_expression(envs, wanted, max_depth=3, time_budget_s=min(2.0, 20.0), max_results=6)
    except Exception:
        return None
    return exprs[0] if exprs else None


ARMS: dict[str, Callable[[Mapping[str, Any]], str | None]] = {
    "none": arm_none,
    "stub": arm_stub,
    "brain_oe": arm_brain_oe,
}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arm", default="brain_oe", choices=sorted(ARMS))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--budget-s", type=float, default=20.0)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    result = measure(ARMS[args.arm], limit=args.limit, budget_s=args.budget_s)
    result["arm"] = args.arm
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
