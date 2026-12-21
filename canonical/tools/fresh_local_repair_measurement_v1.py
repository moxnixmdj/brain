"""Fresh (non-stale) in-sandbox measurement of the zero-model repair path.

Runs on the four repository-derived upstream bug fixtures in
`canonical/tests/fixtures/historical_repair_projects_v1` (boltons `bits_capacity`
/ `unit_boundary`, more-itertools `chunked_even_zero` / `ichunked_zero`).

NOT an external benchmark score (SWE-bench Pro / Terminal-Bench / OSWorld /
ARC-AGI-3 remain UNMEASURED and require external Docker/VM infrastructure).

Why this version exists — the defect the previous version had
-------------------------------------------------------------
The previous version of this instrument ran the fixtures through
`UnifiedZeroWeightCoreV1.futamura.closed_loop_swe_repair(source, hand_written_asserts)`,
i.e. it handed the solver **tests the instrument's author wrote**, not the tests
upstream shipped. Two of four fixtures (`chunked_even_zero`, `ichunked_zero`)
begin with a package-relative `from .recipes import ...`, so `exec` of the bare
file raised `ImportError` and the instrument recorded:

    "status": "environment_error"

for cases the real harness repairs in about half a second. Measured: 3 identical
runs of the old instrument reported `repaired: 2/4` (stable, not flaky). The
same fixtures through `zero_weight_swe_v1.repair_historical_project`, which
stages the package layout and executes the **actual upstream test**, went
`4/4` in 1.5 s wall, 0 model calls. The instrument was under-reporting the
repository's own capability by 2x and labelling "our harness cannot import a
relative package" as "the machine cannot do it".

So the hand-written `CASES` table, its inline asserts and its inline "hidden
audit" are DELETED. What replaces them is not new machinery: the non-circular
oracle already in the tree. `repair_historical_project` refuses to count a
repair unless the unmodified `before.py` **fails** the real upstream test first
(else it returns `unexpected_base_pass`), so a pass here cannot be a passing
test being read as a fix.

Per-case fields kept from the upstream harness:
  status                  repaired | no_patch_found | unexpected_base_pass
  rule                    the edit the search applied
  tested                  candidates executed against the real test
  ast_matches_upstream_after
                          whether the found repair is the maintainer's own fix
                          (a second, independent witness; not required to pass)
  elapsed_ms              wall time for that case
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from canonical.runtime.zero_weight_swe_v1 import repair_historical_project

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "historical_repair_projects_v1"
EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "FRESH_LOCAL_REPAIR_MEASUREMENT_20261203_V1.json"

# The oracle is the fixture's own PROVENANCE.json (upstream commit, source path,
# selected test). This table only names the bug class so the report is readable.
BUG_CLASS = {
    "bits_capacity": "condition boundary (> vs >=)",
    "unit_boundary": "condition boundary (<= vs <)",
    "chunked_even_zero": "missing guard clause (insertion)",
    "ichunked_zero": "missing guard clause (insertion)",
}


def main() -> int:
    t0 = time.perf_counter()
    rows = []
    for case_id in sorted(BUG_CLASS):
        t_case = time.perf_counter()
        try:
            r = repair_historical_project(FIXTURES / case_id, timeout_sec=60)
        except Exception as exc:  # a harness fault must be named, never scored as a solver result
            r = {"status": "harness_error", "error": f"{type(exc).__name__}: {exc}"}
        rows.append(
            {
                "case": case_id,
                "bug_class": BUG_CLASS[case_id],
                "status": r.get("status"),
                # the harness only returns "repaired" after before.py failed the real test
                "non_circular": r.get("status") != "unexpected_base_pass",
                "rule": r.get("rule"),
                "tested": r.get("tested"),
                "tests_run": r.get("tests_run"),
                "localization_mode": r.get("localization_mode"),
                "ast_matches_upstream_after": r.get("ast_matches_upstream_after"),
                "error": r.get("error"),
                "elapsed_ms": round((time.perf_counter() - t_case) * 1000.0, 2),
            }
        )

    n = len(rows)
    fixed = sum(1 for r in rows if r["status"] == "repaired")
    matches_upstream = sum(1 for r in rows if r.get("ast_matches_upstream_after"))
    out = {
        "what_this_is": "FRESH in-sandbox measurement on repository-derived upstream fixtures (NOT an external benchmark score)",
        "oracle": "each fixture's own upstream test, executed after the unmodified before.py was confirmed to fail it",
        "external_benchmarks_status": "UNMEASURED (SWE-bench Pro, Terminal-Bench 4.1, OSWorld 2.0, ARC-AGI-3) — external Docker/VM infrastructure required",
        "fixtures": str(FIXTURES),
        "total_cases": n,
        "repaired": fixed,
        "repaired_matching_maintainers_own_fix": matches_upstream,
        "model_calls": 0,
        "wall_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "results": rows,
    }
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
