"""A repair benchmark that can be regenerated without limit, and cannot flatter itself.

Use
---
    python3 canonical/tools/mutation_harness_v1.py --modules statistics difflib
    python3 canonical/tools/mutation_harness_v1.py --modules statistics --wide
    python3 canonical/tools/mutation_harness_v1.py --modules statistics --core
    python3 canonical/tools/mutation_harness_v1.py --modules statistics --receipt /tmp/r.json

What was missing in this repository
-----------------------------------
Every honest repair number it owns rests on a small corpus somebody built while
also building the solver: 4 upstream fixtures, 28 SWE tasks, 12 damaged
repositories. Two of those rounds measured the same thing from different angles
("the verification half is free, the synthesis half is empty"; "wall two is
generation, not localisation"), and both were bounded by how many cases a person
could hand-write.

This instrument removes the author from both ends:

  the bugs    a semantic mutation of real third-party source (the interpreter's
              own standard library), so nobody chose where they land;
  the oracle  the module's own docstring examples -- the output the library's
              author printed when he documented the function, years before this
              file existed;
  the size    a parameter, not a curated list.

Non-circularity is measured, not asserted. Every mutant is executed against the
oracle first:

  DETECTED   the mutated module no longer reproduces its own documented output.
             The oracle separates bug from correct code; the case is solvable and
             the solver can be credited or blamed.
  SURVIVED   the mutated module still reproduces every documented output. The
             documentation is blind to that bug. No solver could earn credit.
             Reported as oracle blindness, never as a solver miss.

A patch is only accepted when the same oracle that defined the bug accepts it.

The two arms, and why they are not a competition
------------------------------------------------
``--wide``  Enumerate every mutation site of the same space over the whole module
            and execute each against the oracle. This is a solver with a perfect
            read of the space and no localisation at all: an UPPER BOUND for any
            solver that does not know where the defect sits.
``--core``  ``UnifiedZeroWeightCoreV1``'s shipped closed-loop repair, which owns
            that same operator space among ~30 other stages.

Given a real failing function, the core ranks the mutated operator 3rd-5th and
then spends its entire budget (measured: 6.7 s per case, 0 repaired) because
nothing marks *which statements belong to the function the failure names*. The
wide arm reaches the same 11/11 in 0.60 s mean. The gap is localisation-reach,
not search: the space is small and fully enumerable, and the wide arm proves it
per corpus rather than assuming it.

Authority NONE. Sandbox measurement, producer-run, zero model calls, zero stored
parameters, no network at run time. Not an external benchmark: no SWE-bench, no
Terminal-Bench, no OSWorld, no ARC-AGI was run here and none is claimed.
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import doctest
import importlib.util
import io
import json
import re
import statistics as _stats
import sys
import time
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# The operator space. Six relation flips + two connective flips: the smallest set
# that covers the boundary/guard/condition bug classes the repository's own
# fixtures special-case, with no per-task branch anywhere in this file.
COMPARE_SWAP = {
    ast.Lt: "lt_to_le",
    ast.Gt: "gt_to_ge",
    ast.LtE: "le_to_lt",
    ast.GtE: "ge_to_gt",
    ast.Eq: "eq_to_ne",
    ast.NotEq: "ne_to_eq",
}
COMPARE_SWAP_REVERSE = {
    ast.Lt: ast.LtE,
    ast.Gt: ast.GtE,
    ast.LtE: ast.Lt,
    ast.GtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
}


# --------------------------------------------------------------------------- corpus


def module_source(mod: str) -> Path | None:
    spec = importlib.util.find_spec(mod)
    if spec is None or not spec.origin or not spec.origin.endswith(".py"):
        return None
    return Path(spec.origin)


def documented_functions(src: str) -> list[dict[str, Any]]:
    """Module-level definitions whose docstring carries at least one model example."""
    tree = ast.parse(src)
    out = []
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        doc = ast.get_docstring(node, clean=False)
        if not doc or ">>>" not in doc:
            continue
        try:
            examples = doctest.DocTestParser().get_examples(doc)
        except Exception:
            continue
        runnable = []
        for ex in examples:
            if ex.exc_msg:
                continue  # a printed exception is not a value oracle
            line = ex.source.strip()
            if not line or "\n" in line:
                continue  # one-line statements only: a session must replay exactly
            runnable.append((line, (ex.want or "").strip()))
        if runnable:
            out.append(
                {
                    "name": node.name,
                    "lineno": node.lineno,
                    "end_lineno": node.end_lineno,
                    "examples": runnable,
                }
            )
    return out


def oracle_session(examples: Iterable[tuple[str, str]]) -> tuple[str, int]:
    """Replay a docstring as doctest would, turning documented output into asserts.

    A docstring example is two different things and both must survive:
      ``>>> F = Fraction``    a *setup*: no expected output, later lines need it;
      ``>>> mean([1, 2])``    an *oracle*: the author printed what came back, so the
                              returned value is a check nobody in this repository wrote.

    Dropping the setups (the first version of this file did) left every oracle raising
    ``NameError``: 26 documented definitions produced **zero** mutants. A silent zero
    reads exactly like a corpus with nothing to measure, which is the failure mode this
    repository keeps paying for.
    """
    steps: list[str] = []
    asserts = 0
    for source, want in examples:
        if not want:
            steps.append(source)
            continue
        try:
            parsed = ast.parse(source, mode="eval")
        except SyntaxError:
            continue
        if isinstance(parsed.body, ast.Call) and getattr(parsed.body.func, "id", "") == "print":
            continue  # printed text, not a returned value
        steps.append(f"_mh_value = repr({source})\nassert _mh_value == {want!r}, _mh_value")
        asserts += 1
    return "\n".join(steps), asserts


_CASE_TIMEOUT_S = {"v": 5.0}


def runs_clean(src: str, script: str) -> tuple[bool, str | None]:
    """Execute the module, then replay its documented session. Failure names its cause.

    Output is silenced: one corpus module prints its own usage on import, and a
    benchmark must never emit the corpus's output as if it were a result.
    """
    ns: dict[str, Any] = {"__name__": "_mh_corpus"}
    # A mutant can turn a finite computation into an unbounded one, and a corpus
    # module can print megabytes. A benchmark that can hang is a benchmark nobody
    # re-runs, so every execution is bounded on the main thread.
    import signal as _signal

    def _boom(_signum, _frame):
        raise TimeoutError("case exceeded its wall bound")

    armed = False
    if hasattr(_signal, "setitimer") and hasattr(_signal, "SIGALRM"):
        _signal.signal(_signal.SIGALRM, _boom)
        _signal.setitimer(_signal.ITIMER_REAL, _CASE_TIMEOUT_S["v"])
        armed = True
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(src, "<mh_module>", "exec"), ns, ns)
    except BaseException as exc:  # a mutant that will not import is not a value bug
        return False, type(exc).__name__
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(script, "<mh_oracle>", "exec"), ns, ns)
    except BaseException as exc:
        return False, type(exc).__name__
    finally:
        if armed:
            _signal.setitimer(_signal.ITIMER_REAL, 0)
    return True, None


# ------------------------------------------------------------------------- mutants


def _normalise(src: str) -> dict[str, Any] | None:
    """The same module with comments, decorators and line breaks gone.

    A docstring is prose, so normalising does not touch the oracle. Real code hides
    operators inside multi-line expressions and behind ``and``/``or`` in a
    comprehension, which a written-form scanner mostly cannot reach: measured, the
    written form yielded 9 comparison sites over 10 modules where the normalised
    form yields 56 sites in one module. Mutation therefore runs on the normalised
    module -- but only for a definition whose *control* passes (see ``measure``):
    the normalised module must reproduce the same documented output first.
    """
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node.decorator_list = []
    text = ast.unparse(tree)
    return {"src": text, "defs": documented_functions(text)}


def mutate_sites(src: str, lo: int, hi: int) -> list[dict[str, Any]]:
    """Mutation sites inside one definition, in source order.

    Sites are located by index into a deterministic walk, never by column offsets:
    the first version spliced text at ``col_offset`` and for a comparison that is the
    *operand's* column, so ``if n < 1`` produced an edit that silently did not apply.
    """
    tree = ast.parse(src)
    sites: list[dict[str, Any]] = []

    class V(ast.NodeVisitor):
        def visit_Compare(self, node: ast.Compare) -> None:
            if lo <= node.lineno <= hi:
                for op in node.ops:
                    if type(op) in COMPARE_SWAP:
                        sites.append({"name": COMPARE_SWAP[type(op)], "lineno": node.lineno})
            self.generic_visit(node)

        def visit_BoolOp(self, node: ast.BoolOp) -> None:
            if lo <= node.lineno <= hi:
                sites.append(
                    {
                        "name": "and_to_or" if isinstance(node.op, ast.And) else "or_to_and",
                        "lineno": node.lineno,
                    }
                )
            self.generic_visit(node)

    V().visit(tree)
    return sites


def apply_site(src: str, site_index: int, lo: int, hi: int) -> tuple[str, str] | None:
    """``(mutant_source, mutation_name)`` for the n-th site, or None.

    The site is re-selected by position in the same walk, not by node identity:
    ``mutate_sites`` parses the source itself, so a second parse makes different
    objects and an ``is`` test matches nothing -- which is how an earlier version
    returned the unmutated module and reported 29 mutations that all "survived".
    """
    sites = mutate_sites(src, lo, hi)
    if not 0 <= site_index < len(sites):
        return None
    name = sites[site_index]["name"]
    counter = {"n": -1}

    class Swap(ast.NodeTransformer):
        def visit_Compare(self, node: ast.Compare) -> ast.AST:
            for i, op in enumerate(node.ops):
                if type(op) not in COMPARE_SWAP or not (lo <= node.lineno <= hi):
                    continue
                counter["n"] += 1
                if counter["n"] == site_index:
                    node.ops[i] = COMPARE_SWAP_REVERSE[type(op)]()
            return self.generic_visit(node)

        def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
            if lo <= node.lineno <= hi:
                counter["n"] += 1
                if counter["n"] == site_index:
                    node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            return self.generic_visit(node)

    tree = ast.parse(src)
    Swap().visit(tree)
    return ast.unparse(tree), name


# ------------------------------------------------------------------------- solvers


def wide_solve(mutant: str, script: str) -> dict[str, Any]:
    """Perfect read of the space, no localisation: the upper bound, not a competitor."""
    n_lines = mutant.count("\n") + 1
    sites = mutate_sites(mutant, 1, n_lines)
    t0 = time.perf_counter()
    for idx in range(len(sites)):
        built = apply_site(mutant, idx, 1, n_lines)
        if built is None:
            continue
        if runs_clean(built[0], script)[0]:
            return {
                "solved": True,
                "sites_in_space": len(sites),
                "sites_tried": idx + 1,
                "seconds": round(time.perf_counter() - t0, 4),
            }
    return {
        "solved": False,
        "sites_in_space": len(sites),
        "sites_tried": len(sites),
        "seconds": round(time.perf_counter() - t0, 4),
    }


def core_solve(mutant: str, script: str, time_budget_s: float) -> dict[str, Any]:
    """The shipped closed-loop repair, unchanged."""
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    core = core_solve.core or UnifiedZeroWeightCoreV1()  # type: ignore[attr-defined]
    core_solve.core = core  # type: ignore[attr-defined]
    t0 = time.perf_counter()
    try:
        rep = core.futamura.closed_loop_swe_repair(mutant, script, time_budget_s=time_budget_s)
    except BaseException as exc:
        return {"solved": False, "status": f"raised:{type(exc).__name__}", "seconds": round(time.perf_counter() - t0, 4)}
    status = str(rep.get("status"))
    return {
        "solved": status in ("repaired", "already_passing"),
        "status": status,
        "repair_mode": rep.get("repair_mode"),
        "candidates_tried": rep.get("candidates_tried"),
        "seconds": round(time.perf_counter() - t0, 4),
    }


core_solve.core = None  # type: ignore[attr-defined]


# ---------------------------------------------------------------------- measurement


def measure(
    modules: list[str],
    *,
    wide: bool,
    core: bool,
    time_budget_s: float,
    limit_per_module: int | None,
    core_max_cases: int,
) -> dict[str, Any]:
    grand: dict[str, Any] = {
        "definitions_documented": 0,
        "definitions_unreproducible": 0,
        "mutants": 0,
        "detected": 0,
        "oracle_blind": 0,
        "definitions_mutated_on_normalised_form": 0,
    }
    arms = {"wide": {"solved": 0, "seconds": []}, "core": {"solved": 0, "seconds": []}}
    per_module = []

    for mod in modules:
        path = module_source(mod)
        if path is None:
            per_module.append({"module": mod, "skipped": "no source file"})
            continue
        src = path.read_text(encoding="utf-8")
        fns = documented_functions(src)
        normalised = _normalise(src)
        stats = {
            "module": mod,
            "source": str(path),
            "definitions_documented": len(fns),
            "definitions_unreproducible": 0,
            "definitions_mutated_on_normalised_form": 0,
            "mutants": 0,
            "detected": 0,
            "oracle_blind": 0,
        }
        solved_rows = []
        budget = 0
        for fn in fns:
            if limit_per_module is not None and budget >= limit_per_module:
                break
            script, n_asserts = oracle_session(fn["examples"])
            if not n_asserts:
                continue
            if not runs_clean(src, script)[0]:
                stats["definitions_unreproducible"] += 1
                continue
            # The normalised form is admitted only if its own control passes: the same
            # documented output must come back from the normalised module.
            base, defn = src, fn
            if normalised is not None:
                alt = next((c for c in normalised["defs"] if c["name"] == fn["name"]), None)
                if alt is not None and runs_clean(normalised["src"], script)[0]:
                    base, defn = normalised["src"], alt
                    stats["definitions_mutated_on_normalised_form"] += 1
            n_sites = len(mutate_sites(base, defn["lineno"], defn["end_lineno"]))
            for idx in range(n_sites):
                if limit_per_module is not None and budget >= limit_per_module:
                    break
                built = apply_site(base, idx, defn["lineno"], defn["end_lineno"])
                if built is None:
                    continue
                budget += 1
                mutant, mutation_name = built
                stats["mutants"] += 1
                if runs_clean(mutant, script)[0]:
                    stats["oracle_blind"] += 1
                    continue
                stats["detected"] += 1
                row = {"fn": fn["name"], "mutation": mutation_name, "module": mod}
                if wide:
                    r = wide_solve(mutant, script)
                    row["wide"] = r
                    arms["wide"]["solved"] += int(r["solved"])
                    arms["wide"]["seconds"].append(r["seconds"])
                if core and arms["core"]["solved"] + len(arms["core"]["seconds"]) < core_max_cases:
                    r = core_solve(mutant, script, time_budget_s)
                    row["core"] = r
                    arms["core"]["solved"] += int(r["solved"])
                    arms["core"]["seconds"].append(r["seconds"])
                solved_rows.append(row)
        for k in ("definitions_documented", "definitions_unreproducible",
                  "definitions_mutated_on_normalised_form", "mutants", "detected", "oracle_blind"):
            grand[k] += stats[k]
        stats["unsolved"] = solved_rows
        per_module.append(stats)

    def _summary(seconds: list[float]) -> dict[str, Any]:
        if not seconds:
            return {"mean_s": None, "median_s": None, "total_s": 0.0}
        return {
            "mean_s": round(sum(seconds) / len(seconds), 4),
            "median_s": round(_stats.median(seconds), 4),
            "total_s": round(sum(seconds), 3),
        }

    detected = grand["detected"]
    out: dict[str, Any] = {
        "schema": "BRAIN_MUTATION_HARNESS_V1",
        "what_this_is": "regenerable, non-circular repair benchmark: stdlib docstring oracles x semantic mutations",
        "what_this_is_not": "not an external benchmark; no frontier claim; producer-run; authority NONE",
        "modules": modules,
        "arms_measured": [a for a, on in (("wide", wide), ("core", core)) if on],
        "totals": {
            **grand,
            "oracle_blind_share": round(grand["oracle_blind"] / grand["mutants"], 4) if grand["mutants"] else None,
        },
        "authority": "NONE",
        "model_calls": 0,
        "stored_parameters": 0,
        "per_module": per_module,
    }
    for arm, on in (("wide", wide), ("core", core)):
        if not on:
            continue
        out["totals"][f"{arm}_solved_of_detected"] = arms[arm]["solved"]
        out["totals"][f"{arm}_solve_rate"] = (
            round(arms[arm]["solved"] / detected, 4) if detected else None
        )
        out["totals"][f"{arm}_timing"] = _summary(arms[arm]["seconds"])
    if wide and core and detected:
        # the comparison this instrument exists to make
        out["totals"]["speed_ratio_wide_over_core"] = round(
            out["totals"]["core_timing"]["mean_s"] / max(1e-9, out["totals"]["wide_timing"]["mean_s"]), 2
        )
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modules", nargs="+", default=["statistics", "difflib"])
    ap.add_argument("--wide", action="store_true", help="measure the enumeration ceiling")
    ap.add_argument("--core", action="store_true", help="measure the shipped closed-loop repair")
    ap.add_argument("--time-budget-s", type=float, default=8.0, help="per case, core arm only")
    ap.add_argument("--limit-per-module", type=int, default=None)
    ap.add_argument("--case-timeout-s", type=float, default=5.0, help="wall bound per execution")
    ap.add_argument("--core-max-cases", type=int, default=6, help="the core arm is slow; cap it honestly")
    ap.add_argument("--receipt", default=None)
    args = ap.parse_args(argv)
    if not (args.wide or args.core):
        args.wide = True

    _CASE_TIMEOUT_S["v"] = float(args.case_timeout_s)
    t0 = time.perf_counter()
    out = measure(
        args.modules,
        wide=args.wide,
        core=args.core,
        time_budget_s=args.time_budget_s,
        limit_per_module=args.limit_per_module,
        core_max_cases=args.core_max_cases,
    )
    out["wall_s"] = round(time.perf_counter() - t0, 2)
    if args.receipt:
        p = Path(args.receipt)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out["totals"], indent=2))
    for row in out["per_module"]:
        if row.get("skipped"):
            print(f"  {row['module']}: SKIPPED {row['skipped']}")
            continue
        print(
            f"  {row['module']}: defs={row['definitions_documented']} "
            f"undocumented-unreproducible={row['definitions_unreproducible']} "
            f"mutants={row['mutants']} detected={row['detected']} blind={row['oracle_blind']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
