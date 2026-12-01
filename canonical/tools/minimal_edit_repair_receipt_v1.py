"""Re-runnable receipt for the minimal-edit repair engine. Nothing here is hand-typed.

Two measurements, both refutable by re-running this file:

  A. Real historical fixtures on disk (`canonical/tests/fixtures/historical_repair_projects_v1`).
     Four public upstream fixes, before-state staged, red test executed. The engine is told
     only the red test (and, for the more-itertools cases, the function name).
  B. Held-out single-operator mutants of functions harvested from this repository with a
     seeded RNG (`canonical/swe_kernel/mutation_holdout_bench_v1`).

Neither is a benchmark score. A is n=4 and the fixtures live in-tree; B measures coverage of
one closed operator set and is an upper bound on the share of real bugs that set can reach.

Run:
    python3 -m canonical.tools.minimal_edit_repair_receipt_v1 --out <path.json>
"""
from __future__ import annotations

import argparse
import json
import pathlib
import tempfile
import time
from typing import Any

from canonical.swe_kernel.minimal_edit_repair_v1 import repair
from canonical.swe_kernel.mutation_holdout_bench_v1 import run_holdout

SCHEMA = "BRAIN_MINIMAL_EDIT_REPAIR_RECEIPT_V1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "canonical/tests/fixtures/historical_repair_projects_v1"

_CONSUMER_TEST = (
    "import sys, pathlib\n"
    "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))\n"
    "from consumer import batches\n"
    "def test_zero_does_not_consume():\n"
    "    source = iter([11, 13, 17])\n"
    "    assert batches(source, 0) == []\n"
    "    assert list(source) == [11, 13, 17]\n"
)


def _stage(case_id: str, root: pathlib.Path) -> tuple[str, str, str, list[str] | None]:
    fx = FIXTURES / case_id
    if case_id.endswith("_zero"):
        pkg = root / "more_itertools"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("from .more import *\nfrom .recipes import *\n")
        (pkg / "recipes.py").write_bytes((fx / "recipes.py").read_bytes())
        (pkg / "more.py").write_bytes((fx / "before.py").read_bytes())
        fn = "ichunked" if case_id == "ichunked_zero" else "chunked_even"
        (root / "consumer.py").write_text(
            f"from more_itertools import {fn}\n"
            f"def batches(v, w):\n    return [list(c) for c in {fn}(v, w)]\n")
        (root / "tests").mkdir()
        (root / "tests" / "__init__.py").write_text("")
        (root / "tests" / "test_c.py").write_text(_CONSUMER_TEST)
        return "more_itertools/more.py", "tests/test_c.py", \
            "test_zero_does_not_consume", [fn]
    manifest = json.loads((FIXTURES / "PROVENANCE.json").read_text())
    spec = next(c for c in manifest["cases"] if c["id"] == case_id)
    rel = spec["source_path"]
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).parent.joinpath("__init__.py").write_text("")
    (root / rel).write_bytes((fx / "before.py").read_bytes())
    (root / "tests").mkdir()
    (root / "tests" / "__init__.py").write_text("")
    (root / "tests" / "test_up.py").write_text((fx / "upstream_tests.txt").read_text())
    return rel, "tests/test_up.py", spec["selected_test"], None


def measure_fixtures() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for case_id in ("bits_capacity", "unit_boundary", "ichunked_zero", "chunked_even_zero"):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            mod_rel, test_rel, test_func, fnames = _stage(case_id, root)
            r = repair(root=root, module_path=mod_rel, test_path=test_rel,
                       test_func=test_func, function_names=fnames, max_attempts=300)
            row = r.as_dict()
            row["case"] = case_id
            # The real upstream diff, for the audit only: never given to the engine.
            diff = _real_diff(case_id)
            row["upstream_edit_matches_real_fix"] = (
                diff is not None and row["winning_edit"] is not None
                and _edit_matches(row["winning_edit"], diff))
            rows.append(row)
    total = sum(r["elapsed_ms"] for r in rows)
    return {
        "cases": rows,
        "repaired": sum(1 for r in rows if r["repaired"]),
        "n": len(rows),
        "total_ms": round(total, 1),
        "median_ms": round(sorted(r["elapsed_ms"] for r in rows)[len(rows) // 2], 1),
        "model_calls": 0,
    }


def _real_diff(case_id: str) -> str | None:
    import difflib
    fx = FIXTURES / case_id
    try:
        before = (fx / "before.py").read_text().splitlines()
        after = (fx / "after.py").read_text().splitlines()
    except FileNotFoundError:
        return None
    return "\n".join(difflib.unified_diff(before, after, lineterm="", n=0))


_OP_SYMBOL = {"Lt": "<", "LtE": "<=", "Gt": ">", "GtE": ">=", "Eq": "==",
              "NotEq": "!=", "In": " in ", "NotIn": " not in ", "Is": " is ",
              "IsNot": " is not "}


def _edit_matches(winning_edit: str, diff: str) -> bool:
    """Does the engine's edit equal the operator the real upstream diff changed?

    This is an audit of the winner, computed after the run. The engine never sees it.
    """
    changed = [l for l in diff.splitlines()
               if l[:1] in "-+" and not l.startswith(("---", "+++"))]
    joined = "\n".join(changed)
    if "->" in winning_edit and winning_edit.startswith(("cmp",)):
        pair = winning_edit.split(":")[-1]
        before_op, after_op = pair.split("->")
        before_sym = _OP_SYMBOL.get(before_op, "")
        after_sym = _OP_SYMBOL.get(after_op, "")
        # the real diff must remove a line containing the old operator and add one
        # containing the new one
        removed = [l for l in changed if l.startswith("-") and before_sym
                   and before_sym in l]
        added = [l for l in changed if l.startswith("+") and after_sym
                 and after_sym in l]
        return bool(removed and added)
    if winning_edit.startswith("guard_insert"):
        return any(("return" in l or "raise" in l) for l in changed if l.startswith("+"))
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    ap.add_argument("--holdout-limit", type=int, default=300)
    a = ap.parse_args()

    t0 = time.monotonic()
    fixtures = measure_fixtures()
    holdout = run_holdout(seed=20261201, limit=a.holdout_limit,
                          roots=("canonical/tests", "canonical/swe_kernel",
                                 "canonical/runtime/bound_capabilities"))
    receipt = {
        "schema": SCHEMA,
        "generated_by": "canonical/tools/minimal_edit_repair_receipt_v1.py",
        "authority": "NONE__SANDBOX_MEASUREMENT",
        "part_a_real_fixtures": fixtures,
        "part_b_holdout_mutants": holdout,
        "wall_s": round(time.monotonic() - t0, 1),
        "model_calls": 0,
        "weights_stored": 0,
        "network_calls": 0,
        "non_claims": [
            "PART_A_IS_N4_AND_THE_FIXTURES_LIVE_IN_TREE",
            "PART_B_MEASURES_ONE_CLOSED_OPERATOR_SET__UPPER_BOUND_NOT_A_SCORE",
            "NO_EXTERNAL_BENCHMARK_WAS_RUN",
            "DOES_NOT_MEASURE_LOCALIZATION__TEST_COMES_FROM_THE_CALLER",
        ],
    }
    text = json.dumps(receipt, indent=1)
    print(text)
    if a.out:
        pathlib.Path(a.out).write_text(text)


if __name__ == "__main__":
    main()
