#!/usr/bin/env python3
"""Real-distribution repair evaluation — v1.

Measures a proposer against an EXTERNAL benchmark (QuixBugs, 40 single-defect
Python programs written by other people) and reports the three factors that
actually decide a score, separately, so that none of them can hide behind
another:

    P(real pass) = P(x in G) * P(found | x in G, budget) * P(sound | found)

* ``P(x in G)``      — grammar coverage, measured against the benchmark's own
  reference fixes.  Exact, per task, and never inferred from a pass rate.
* ``P(found | ...)`` — reachability inside the execution budget.
* ``P(sound | ...)`` — does the patch survive tests the proposer never saw, and
  agree with the reference program on inputs neither of them was shown.

A patch that makes the visible tests pass and fails the held-out ones is
reported as OVERFIT, never as a repair.  A task whose soundness cannot be
measured is reported as unmeasured, never as sound.

Model calls: 0.  Parameters stored: 0.  Network at run time: 0.
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import os
import random
import signal
import sys
import time
import contextlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "canonical" / "tools"))

from obe_repair_proposer_v1 import (  # noqa: E402
    Proposer, grammar_covers, _strip_docstrings, _mutable_statement, _anchor_lines,
)

SCHEMA = "BRAIN_REAL_REPAIR_EVAL_V1"
DEFAULT_BENCH = ROOT / ".benchmarks" / "QuixBugs-master"

GRAPH_TASKS = {
    "breadth_first_search", "depth_first_search", "detect_cycle",
    "minimum_spanning_tree", "reverse_linked_list", "shortest_path_length",
    "shortest_path_lengths", "shortest_paths", "topological_ordering",
}


class _Timeout(Exception):
    pass


def _alarm(_signum: int, _frame: Any) -> None:
    raise _Timeout()


@contextlib.contextmanager
def deadline(seconds: float):
    old = signal.signal(signal.SIGALRM, _alarm)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


# --------------------------------------------------------------------------- tasks


@dataclass
class Task:
    name: str
    source: str
    reference: str
    tests: list[tuple[list[Any], Any]] = field(default_factory=list)
    graph: bool = False
    entry: str = ""


def load_tasks(bench: Path) -> list[Task]:
    tasks: list[Task] = []
    prog_dir = bench / "python_programs"
    corr_dir = bench / "correct_python_programs"
    for path in sorted(prog_dir.glob("*.py")):
        name = path.stem
        if name.endswith("_test") or name in {"node"}:
            continue
        ref = corr_dir / path.name
        if not ref.exists():
            continue
        source = path.read_text(encoding="utf-8")
        reference = ref.read_text(encoding="utf-8")
        if name in GRAPH_TASKS:
            tasks.append(Task(name=name, source=source, reference=reference,
                              graph=True, entry=name))
            continue
        jpath = bench / "json_testcases" / f"{name}.json"
        if not jpath.exists():
            continue
        cases: list[tuple[list[Any], Any]] = []
        for line in jpath.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            args, expected = json.loads(line)
            if not isinstance(args, list):
                args = [args]
            cases.append((args, expected))
        if not cases:
            continue
        tasks.append(Task(name=name, source=source, reference=reference,
                          tests=cases, entry=name))
    return tasks


# --------------------------------------------------------------------------- execution


def _normalise(value: Any) -> Any:
    if hasattr(value, "__next__"):
        return list(value)
    if isinstance(value, list):
        return [_normalise(v) for v in value]
    if isinstance(value, tuple):
        return tuple(_normalise(v) for v in value)
    if isinstance(value, dict):
        return {k: _normalise(v) for k, v in value.items()}
    if isinstance(value, float):
        return round(value, 9)
    return value


def _load(source: str, entry: str) -> Callable[..., Any] | None:
    namespace: dict[str, Any] = {"__name__": "candidate"}
    exec(compile(source, "<candidate>", "exec"), namespace)  # noqa: S102
    fn = namespace.get(entry)
    return fn if callable(fn) else None


def run_cases(source: str, task: Task, cases: Sequence[tuple[list[Any], Any]],
              *, per_case_seconds: float = 1.0,
              fail_fast: bool = False) -> tuple[int, int, list[str]]:
    """How many of ``cases`` does ``source`` satisfy?

    ``fail_fast`` stops at the first failure.  Screening a candidate only needs
    one counterexample, and a defect that loops forever would otherwise spend the
    whole budget proving that every case fails.
    """
    if task.graph:
        return _run_graph(source, task, per_case_seconds=per_case_seconds)
    try:
        fn = _load(source, task.entry)
    except Exception:
        return 0, len(cases), ["load failed"]
    if fn is None:
        return 0, len(cases), ["entry point missing"]
    passed = 0
    errors: list[str] = []
    for args, expected in cases:
        try:
            with deadline(per_case_seconds):
                got = _normalise(fn(*args))
            if got == _normalise(expected):
                passed += 1
            else:
                errors.append(f"got {got!r} want {expected!r}"[:160])
                if fail_fast:
                    break
        except _Timeout:
            errors.append("timeout")
            if fail_fast:
                break
        except Exception as exc:  # noqa: BLE001 - a failing candidate is data
            errors.append(f"{type(exc).__name__}: {exc}"[:160])
            if fail_fast:
                break
    return passed, len(cases), errors[:4]


def _graph_probe_output(source: str, task: Task, *, seconds: float = 2.0) -> str | None:
    """Run the benchmark's own graph driver against a candidate program.

    The driver imports its subject with a relative import.  Rather than
    installing stand-in modules into ``sys.modules`` — which is exactly the
    substitution this repository's integrity guard forbids — the driver's own
    import lines are dropped and the three sources are executed into ONE
    namespace, so the names the driver needs are simply already bound.
    """
    namespace: dict[str, Any] = {"__name__": "quixbugs_graph_probe"}
    node_src = (DEFAULT_BENCH / "python_programs" / "node.py").read_text(encoding="utf-8")
    try:
        exec(compile(node_src, "node.py", "exec"), namespace)  # noqa: S102
    except Exception:
        return None
    try:
        exec(compile(source, f"{task.name}.py", "exec"), namespace)  # noqa: S102
    except Exception:
        return None

    driver_path = DEFAULT_BENCH / "python_programs" / f"{task.name}_test.py"
    driver_src = driver_path.read_text(encoding="utf-8")
    kept = [line for line in driver_src.splitlines()
            if not line.lstrip().startswith(("from .", "import ", "from "))]
    try:
        exec(compile("\n".join(kept), f"{task.name}_test.py", "exec"), namespace)  # noqa: S102
    except Exception:
        return None
    main = namespace.get("main")
    if not callable(main):
        return None
    buf = io.StringIO()
    try:
        with deadline(seconds), contextlib.redirect_stdout(buf):
            main()
    except Exception:
        return buf.getvalue() + "\n<EXC>"
    return buf.getvalue()


def _run_graph(source: str, task: Task, *, per_case_seconds: float = 2.0) -> tuple[int, int, list[str]]:
    out = _graph_probe_output(source, task, seconds=per_case_seconds)
    if out is None:
        return 0, 1, ["driver failed to load"]
    expected = _graph_probe_output(task.reference, task, seconds=per_case_seconds)
    if expected is None:
        return 0, 1, ["reference driver failed"]
    return (1, 1, []) if out == expected else (0, 1, [f"output differs: {out[:120]!r}"])


# --------------------------------------------------------------------------- differential fuzz


def _fuzz_inputs(task: Task, *, n: int, seed: int) -> list[list[Any]]:
    """Generic input perturbation from the shapes the benchmark's own cases use."""
    rng = random.Random(seed)
    if task.graph or not task.tests:
        return []
    shapes = [args for args, _ in task.tests]
    out: list[list[Any]] = []
    for _ in range(n):
        base = list(rng.choice(shapes))
        out.append([_perturb(v, rng) for v in base])
    return out


def _perturb(value: Any, rng: random.Random) -> Any:
    if isinstance(value, bool):
        return rng.choice([True, False])
    if isinstance(value, int):
        return value + rng.choice([-2, -1, 0, 1, 2, 3])
    if isinstance(value, float):
        return value + rng.choice([-1.0, 0.5, 1.0])
    if isinstance(value, str):
        if not value:
            return "a"
        return "".join(rng.choice(value) for _ in range(max(1, len(value) + rng.choice([-1, 0, 1]))))
    if isinstance(value, list):
        if not value:
            return [rng.randint(0, 9)]
        return [_perturb(v, rng) for v in value]
    if isinstance(value, dict):
        return {k: _perturb(v, rng) for k, v in value.items()}
    return value


def differential_agreement(candidate: str, task: Task, *, n: int = 60, seed: int = 7,
                           per_case_seconds: float = 1.0) -> dict[str, Any]:
    """Does the candidate agree with the reference on inputs neither was shown?"""
    inputs = _fuzz_inputs(task, n=n, seed=seed)
    if not inputs:
        return {"measurable": False, "reason": "no generatable inputs"}
    try:
        ref_fn = _load(task.reference, task.entry)
        cand_fn = _load(candidate, task.entry)
    except Exception:
        return {"measurable": False, "reason": "load failed"}
    if ref_fn is None or cand_fn is None:
        return {"measurable": False, "reason": "entry point missing"}
    comparable = agreed = 0
    for args in inputs:
        try:
            with deadline(per_case_seconds):
                want = _normalise(ref_fn(*args))
        except Exception:
            continue
        comparable += 1
        try:
            with deadline(per_case_seconds):
                got = _normalise(cand_fn(*args))
        except Exception:
            continue
        if got == want:
            agreed += 1
    if comparable == 0:
        return {"measurable": False, "reason": "reference never returned on fuzz inputs"}
    return {"measurable": True, "comparable": comparable, "agreed": agreed,
            "rate": round(agreed / comparable, 4)}


# --------------------------------------------------------------------------- one task


def _spectrum(task: Task, cases: Sequence[tuple[list[Any], Any]],
              *, per_case_seconds: float = 1.0) -> list[tuple[int, float]]:
    """Ochiai suspiciousness from the visible tests alone.

    A line executed by a failing case and by no passing case is the classic
    spectrum signal.  Nothing here can see the reference program.
    """
    try:
        fn = _load(task.source, task.entry)
    except Exception:
        return []
    if fn is None or task.graph:
        return []

    fail_cov: dict[int, int] = {}
    pass_cov: dict[int, int] = {}
    exec_count: dict[int, int] = {}
    total_fail = total_pass = 0

    for args, expected in cases:
        covered: set[int] = set()
        counts: dict[int, int] = {}

        def tracer(frame, event, _arg, _covered=covered, _counts=counts):
            if event == "line" and frame.f_code.co_filename == "<candidate>":
                _covered.add(frame.f_lineno)
                _counts[frame.f_lineno] = _counts.get(frame.f_lineno, 0) + 1
            return tracer

        ok = False
        try:
            with deadline(per_case_seconds):
                sys.settrace(tracer)
                try:
                    got = _normalise(fn(*args))
                finally:
                    sys.settrace(None)
            ok = got == _normalise(expected)
        except Exception:
            ok = False
        if ok:
            total_pass += 1
            for line in covered:
                pass_cov[line] = pass_cov.get(line, 0) + 1
        else:
            total_fail += 1
            for line in covered:
                fail_cov[line] = fail_cov.get(line, 0) + 1
            for line, n in counts.items():
                exec_count[line] = exec_count.get(line, 0) + n

    if total_fail == 0:
        return []
    busiest = max(exec_count.values()) if exec_count else 1
    scored: list[tuple[int, float]] = []
    for line, fc in fail_cov.items():
        pc = pass_cov.get(line, 0)
        denom = ((fc + pc) * total_fail) ** 0.5
        score = fc / denom if denom else 0.0
        # A line no passing case reached is strictly more suspicious.
        if pc == 0:
            score += 1.0
        # When every case fails, Ochiai is a constant and says nothing.  Where
        # the failing execution SPENDS its time still does: a defect that loops
        # forever is in the body of the loop it never leaves.
        score += 0.5 * (exec_count.get(line, 0) / busiest)
        scored.append((line, score))
    scored.sort(key=lambda row: (-row[1], row[0]))
    return scored


def evaluate_task(task: Task, *, budget: int, seconds: float,
                  max_depth: int, max_terms: int,
                  include_builtins: bool = True) -> dict[str, Any]:
    started = time.time()
    half = max(1, len(task.tests) // 2) if task.tests else 0
    visible = list(task.tests[:half]) if task.tests else []
    cursor = half

    # A repair task needs a FAILING test in the visible set.  Taking the first
    # half blindly drops every task whose defect the first half does not
    # exercise, and reports them as unmeasurable when they are perfectly
    # measurable.  Grow the visible set until the buggy program fails one.
    while visible and cursor < len(task.tests):
        base_pass, base_total, _ = run_cases(task.source, task, visible)
        if base_pass < base_total:
            break
        visible.append(task.tests[cursor])
        cursor += 1
    held_out = list(task.tests[cursor:]) if task.tests else []

    base_pass, base_total, base_err = run_cases(task.source, task, visible or [([], None)])
    if visible and base_pass == base_total:
        return {"task": task.name, "status": "NOT_A_REPAIR_TASK",
                "reason": "buggy program passes every test in the benchmark",
                "visible": [base_pass, base_total]}

    coverage = grammar_covers(task.source, task.reference,
                              max_depth=max_depth, include_builtins=include_builtins)

    # Localisation uses ONLY what a repair system actually has: the failing
    # tests.  Ranking by the reference's changed lines would be reading the
    # answer key, and the number it produced would be worthless.
    try:
        buggy_tree = _strip_docstrings(ast.parse(task.source))
    except SyntaxError:
        return {"task": task.name, "status": "UNPARSABLE"}
    all_lines = sorted({getattr(s, "lineno", 0) for s in ast.walk(buggy_tree)
                        if isinstance(s, ast.stmt) and _mutable_statement(s)})
    spectrum = _spectrum(task, visible or [([], None)])
    ranked = Proposer.rank_lines([ln for ln, _ in spectrum], all_lines)

    proposer = Proposer(max_depth=max_depth, max_terms=max_terms,
                        include_builtins=include_builtins)
    executed = 0
    found: dict[str, Any] | None = None
    stop_reason = "budget"
    for cand in proposer.candidates(task.source, ranked):
        if executed >= budget:
            stop_reason = "budget"
            break
        if time.time() - started > seconds:
            stop_reason = "time"
            break
        executed += 1
        passed, total, _ = run_cases(cand.source, task, visible or [([], None)],
                                     per_case_seconds=0.35, fail_fast=True)
        if total and passed == total:
            # Confirm on the full timeout before believing it.
            passed, total, _ = run_cases(cand.source, task, visible or [([], None)])
        if total and passed == total:
            found = {"source": cand.source, "line": cand.line, "rule": cand.rule,
                     "visible": [passed, total]}
            break
    else:
        stop_reason = "exhausted"

    row: dict[str, Any] = {
        "task": task.name,
        "status": "MEASURED",
        "coverage_expressible": bool(coverage.get("expressible")),
        "coverage_detail": coverage,
        "executed": executed,
        "stop_reason": stop_reason,
        "seconds": round(time.time() - started, 3),
        "found": found is not None,
    }
    if found is None:
        row["sound"] = None
        return row

    # Soundness: tests the proposer never saw, plus differential agreement.
    held_pass, held_total, held_err = (0, 0, [])
    if held_out:
        held_pass, held_total, held_err = run_cases(found["source"], task, held_out)
    diff = differential_agreement(found["source"], task)
    row["held_out"] = [held_pass, held_total]
    row["held_out_errors"] = held_err
    row["differential"] = diff
    row["patch"] = found
    row["sound"] = bool(
        (held_total == 0 or held_pass == held_total)
        and (not diff.get("measurable") or diff.get("rate", 0) == 1.0)
    )
    row["sound_measured"] = bool(held_total or diff.get("measurable"))
    if not row["sound_measured"]:
        row["sound"] = None
    return row


# --------------------------------------------------------------------------- main


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default=str(DEFAULT_BENCH))
    ap.add_argument("--receipt", default="")
    ap.add_argument("--budget", type=int, default=400)
    ap.add_argument("--seconds", type=float, default=25.0)
    ap.add_argument("--max-depth", type=int, default=2)
    ap.add_argument("--max-terms", type=int, default=2500)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-builtins", action="store_true")
    args = ap.parse_args(argv)

    bench = Path(args.bench)
    tasks = load_tasks(bench)
    if args.limit:
        tasks = tasks[: args.limit]

    rows = []
    t0 = time.time()
    for task in tasks:
        row = evaluate_task(task, budget=args.budget, seconds=args.seconds,
                            max_depth=args.max_depth, max_terms=args.max_terms,
                            include_builtins=not args.no_builtins)
        rows.append(row)
        flag = "SOUND" if row.get("sound") else ("OVERFIT" if row.get("found") else "-")
        print(f"{task.name:34s} cover={row.get('coverage_expressible')!s:5s} "
              f"found={row.get('found')!s:5s} sound={flag:8s} "
              f"exec={row.get('executed', 0):5d} {row.get('stop_reason', '')}", flush=True)

    measured = [r for r in rows if r.get("status") == "MEASURED"]
    covered = [r for r in measured if r.get("coverage_expressible")]
    found = [r for r in measured if r.get("found")]
    sound = [r for r in measured if r.get("sound") is True]
    overfit = [r for r in measured if r.get("found") and r.get("sound") is False]

    n = len(measured)
    summary = {
        "tasks": len(rows),
        "measured": n,
        "coverage": {"expressible": len(covered), "of": n,
                     "rate": round(len(covered) / n, 4) if n else None},
        "reachability": {"found": len(found), "of": len(covered),
                         "rate": round(len(found) / len(covered), 4) if covered else None},
        "soundness": {"sound": len(sound), "of": len(found),
                      "rate": round(len(sound) / len(found), 4) if found else None,
                      "overfit": len(overfit)},
        "real_pass": {"count": len(sound), "of": n,
                      "rate": round(len(sound) / n, 4) if n else None},
        "wall_seconds": round(time.time() - t0, 2),
    }
    payload = {
        "schema": SCHEMA,
        "authority": "NONE__SANDBOX_MEASUREMENT",
        "benchmark": "QuixBugs (jkoppel/QuixBugs, MIT) — external, not authored here",
        "budget": {"candidate_executions": args.budget, "seconds_per_task": args.seconds},
        "grammar": {"max_depth": args.max_depth, "max_terms": args.max_terms},
        "summary": summary,
        "rows": rows,
        "cost": {"model_calls": 0, "parameters_stored": 0, "network_calls_at_run_time": 0},
    }
    print(json.dumps(summary, indent=1))
    if args.receipt:
        Path(args.receipt).parent.mkdir(parents=True, exist_ok=True)
        Path(args.receipt).write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
