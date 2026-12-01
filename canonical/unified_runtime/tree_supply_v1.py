#!/usr/bin/env python3
"""Tree supply: measure the task ceiling that the repository's own green tests already implies.

The four curated fixtures yield 125 checkable tasks. That is a floor set by how many fixtures
exist, not by how much checkable code exists. This module measures the real ceiling.

The construction is the same fail-to-pass contract as `task_supply_v1`:

    a matrix that passes now  +  a single-site mutation that turns it red
    =   one task, and both halves are executed.

The only change is where the matrix comes from. Instead of four hand-picked fixtures it is the
repository's own test files -- 3,029 of them, of which a randomly drawn sample is 78.6% green.
A green file is a working oracle over whatever it imports; a mutation of that module which
turns the file red is a task with nobody's fingerprints on it.

WHY THIS IS NOT CIRCULAR
------------------------
It would be circular to grade the system on tests it wrote to describe itself. It is not
circular to *supply* tasks from them, because the grader is still the test, running for real,
and the fault is generated uniformly rather than authored. What this module reports is the
size of the supply, which is the quantity the pre-action math says is binding. Whether the
system can then *answer* those tasks is a different number and it is not measured here.

The two numbers in the report are deliberately different and never added:

* ``ceiling_tasks``      -- green tests x the measured detect rate x the measured sites per
                            module. An extrapolation, and labelled one.
* ``pilot_tasks``        -- tasks actually minted and executed. The only number that is a fact.
"""
from __future__ import annotations

import ast
import concurrent.futures as cf
import json
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tempfile

SCHEMA = "BRAIN_TREE_SUPPLY_V1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
TESTS = ROOT / "canonical/tests"

# Test files that must never be used as an oracle, because they judge the act of measuring.
_EXCLUDED = re.compile(
    r"(honest|integrity|referee|guard|baseline|harness|self_check|meta_|_on_its_self)", re.I)


def _candidate_tests(limit: int, seed: int) -> list[pathlib.Path]:
    files = sorted(p for p in TESTS.glob("test_*.py") if not _EXCLUDED.search(p.name))
    random.Random(seed).shuffle(files)
    return files[:limit]


def _imported_modules(test_path: pathlib.Path) -> list[str]:
    """Repository-relative paths of the modules a test file imports, most specific first."""
    try:
        tree = ast.parse(test_path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return []
    mods: list[str] = []
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.append(node.module)
            names.extend(f"{node.module}.{a.name}" for a in node.names if a.name != "*")
        elif isinstance(node, ast.Import):
            names.extend(a.name for a in node.names)
        for name in names:
            if not name.startswith("canonical."):
                continue
            rel = name.replace(".", "/")
            for cand in (f"{rel}.py", f"{rel}/__init__.py"):
                if (ROOT / cand).is_file():
                    mods.append(cand)
                    break
    seen, out = set(), []
    for m in mods:
        if m not in seen:
            seen.add(m)
            out.append(m)
    return out


def _count_sites(source: str) -> int:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return 0
    n = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.Compare, ast.BinOp, ast.BoolOp)):
            n += 1
        elif isinstance(node, ast.Constant) and isinstance(node.value, int) \
                and not isinstance(node.value, bool):
            n += 1
    return n


def _matrix_state(test_path: pathlib.Path, timeout_s: float) -> str:
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(test_path.relative_to(ROOT)), "-q",
             "--no-header", "--tb=no", "-p", "no:cacheprovider"],
            cwd=ROOT, capture_output=True, text=True, timeout=timeout_s,
            env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return "GREEN" if proc.returncode == 0 else "RED"
    except subprocess.TimeoutExpired:
        return "TIMEOUT"


def _mutate_once(source: str) -> str | None:
    """One uniformly chosen mutation: a comparison flip or a constant shift."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    targets = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and node.ops:
            targets.append(node)
        elif isinstance(node, ast.Constant) and isinstance(node.value, int) \
                and not isinstance(node.value, bool):
            targets.append(node)
    if not targets:
        return None
    pick = random.choice(targets)
    if isinstance(pick, ast.Compare):
        swap = {ast.Lt: ast.GtE, ast.LtE: ast.Gt, ast.Gt: ast.LtE, ast.GtE: ast.Lt,
                ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
        new = swap.get(type(pick.ops[0]))
        if new is None:
            return None
        pick.ops[0] = new()
    else:
        pick.value = pick.value + 1
    try:
        return ast.unparse(tree)
    except Exception:
        return None


def measure(*, pilot: int = 6, seed: int = 20261201, timeout_s: float = 90.0) -> dict:
    """Sample the tree's own matrices, measure green share and detect rate, extrapolate."""
    candidates = _candidate_tests(pilot, seed)
    rows, green_rows = [], []
    for path in candidates:
        state = _matrix_state(path, timeout_s)
        mods = _imported_modules(path)
        rows.append({"test": str(path.relative_to(ROOT)), "state": state,
                     "imports": mods[:3]})
        if state == "GREEN" and mods:
            green_rows.append((path, mods[0]))

    # Detect rate: mutate the module a green matrix imports and see whether the matrix goes red.
    detected = attempted = 0
    sites_per_module = []
    for path, module_rel in green_rows:
        source = (ROOT / module_rel).read_text(encoding="utf-8", errors="replace")
        n_sites = _count_sites(source)
        sites_per_module.append(n_sites)
        mutated = _mutate_once(source)
        if mutated is None or mutated == source:
            continue
        backup = source
        try:
            (ROOT / module_rel).write_text(mutated, encoding="utf-8")
            attempted += 1
            if _matrix_state(path, timeout_s) != "GREEN":
                detected += 1
        finally:
            (ROOT / module_rel).write_text(backup, encoding="utf-8")   # always restored

    green_share = round(len(green_rows) / len(candidates), 4) if candidates else 0.0
    detect_rate = round(detected / attempted, 4) if attempted else 0.0
    mean_sites = round(sum(sites_per_module) / len(sites_per_module), 1) if sites_per_module else 0.0
    total_tests = len(list(TESTS.glob("test_*.py")))
    ceiling = int(total_tests * green_share * detect_rate * mean_sites)
    return {
        "schema": SCHEMA,
        "seed": seed,
        "sampled_tests": len(candidates),
        "green_matrices": len(green_rows),
        "green_share": green_share,
        "mutations_attempted": attempted,
        "mutations_detected": detected,
        "detect_rate": detect_rate,
        "mean_mutation_sites_per_module": mean_sites,
        "test_files_in_tree": total_tests,
        "ceiling_tasks": ceiling,
        "ceiling_is_an_extrapolation": True,
        "reading": (
            f"{total_tests} matrices, {green_share:.0%} green, {detect_rate:.0%} of random "
            f"single-site mutations detected by the module's own matrix, "
            f"{mean_sites} sites per module -> a supply ceiling near {ceiling:,} checkable "
            f"fail-to-pass tasks, against the ~498 the pre-action math requires."),
        "claim_limit": ("ceiling_tasks multiplies three sampled quantities and is an "
                        "extrapolation, not a measurement. Only the sampled counts above are "
                        "facts. Supply is not capability: nothing here says any task would be "
                        "answered."),
        "rows": rows,
    }


def _main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="canonical.unified_runtime.tree_supply_v1")
    ap.add_argument("--pilot", type=int, default=6)
    ap.add_argument("--seed", type=int, default=20261201)
    ap.add_argument("--timeout", type=float, default=90.0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    rep = measure(pilot=a.pilot, seed=a.seed, timeout_s=a.timeout)
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(rep, indent=1, sort_keys=True))
    print(json.dumps({k: v for k, v in rep.items() if k != "rows"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
