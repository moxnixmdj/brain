"""Fresh (non-stale) in-sandbox measurement of the unified zero-weight core
on the four repository-derived upstream bug fixtures in
`canonical/tests/fixtures/historical_repair_projects_v1` (boltons `bits_capacity`
/ `unit_boundary`, more-itertools `chunked_even_zero` / `ichunked_zero`).

This is NOT an external benchmark score (SWE-bench Pro / Terminal-Bench /
OSWorld / ARC-AGI-3 remain UNMEASURED and require external Docker/VM
infrastructure). It exists to give a fresh, repeatable, non-stale read on
out-of-template upstream repair performance, including a hidden-audit check
(generalization beyond the visible repair tests).

Failure taxonomy reported per case:
  repaired + audit_passed == true   -> real out-of-template repair, generalizes
  repaired + audit_passed == false  -> overfit to visible tests (bad sign)
  no_patch_found                    -> beyond current universal primitives
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from canonical.runtime.memory_policy_v1 import memory_policy_scope
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1, repair_snippet_via_cascade

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "historical_repair_projects_v1"
EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "FRESH_LOCAL_REPAIR_MEASUREMENT_20261203_V1.json"

CASES = {
    "bits_capacity": {
        "file": "bits_capacity/before.py",
        "tests": [
            "try:\n    Bits(4, 2)\n    assert False\nexcept ValueError:\n    pass",
            "assert Bits(3, 2).as_bin() == '11'",
        ],
        "audit": [
            "try:\n    Bits(1, 0)\n    assert False\nexcept ValueError:\n    pass",
            "assert Bits(8, 4).as_bin() == '1000'",
        ],
        "bug": "condition boundary (> vs >=)",
    },
    "unit_boundary": {
        "file": "unit_boundary/before.py",
        "tests": [
            "assert bytes2human(1024) == '1K'",
            "assert bytes2human(0, 2) == '0.00B'",
        ],
        "audit": [
            "assert bytes2human(1024 ** 2) == '1M'",
            "assert bytes2human(1024 ** 3) == '1G'",
        ],
        "bug": "condition boundary (<= vs <)",
    },
    "chunked_even_zero": {
        "file": "chunked_even_zero/before.py",
        "tests": [
            "assert list(chunked_even([1, 2, 3, 4, 5, 6, 7], 3)) == [[1, 2, 3], [4, 5], [6, 7]]",
        ],
        "audit": [
            "assert list(chunked_even(list(range(1, 11)), 3)) == [[1, 2, 3], [4, 5, 6], [7, 8], [9, 10]]",
        ],
        "bug": "missing guard clause (insertion)",
    },
    "ichunked_zero": {
        "file": "ichunked_zero/before.py",
        "tests": [
            "assert [list(c) for c in ichunked(iter(range(10)), 3)] == [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9]]",
        ],
        "audit": [
            "assert [list(c) for c in ichunked(iter(range(7)), 4)] == [[0, 1, 2, 3], [4, 5, 6]]",
        ],
        "bug": "missing guard clause (insertion)",
    },
}


def main() -> int:
    t0 = time.perf_counter()
    core = UnifiedZeroWeightCoreV1()
    results = []
    for name, cfg in CASES.items():
        src = (FIXTURES / cfg["file"]).read_text(encoding="utf-8")
        with memory_policy_scope("OFF"):
            rep = repair_snippet_via_cascade(core, src, cfg["tests"], timeout_s=20.0)
        patched = rep.get("patched_source") or src
        audit_passed = False
        if rep.get("verified"):
            ns: dict = {}
            try:
                exec(compile(patched, cfg["file"], "exec"), ns, ns)
                for audit_src in cfg["audit"]:
                    exec(compile(audit_src, "<audit>", "exec"), ns, ns)
                audit_passed = True
            except Exception:
                audit_passed = False
        results.append({
            "case": name,
            "bug_class": cfg["bug"],
            "status": rep.get("status"),
            "verified": bool(rep.get("verified")),
            "mechanism": rep.get("mechanism"),
            "candidates_tried": rep.get("candidates_tried"),
            "elapsed_ms": rep.get("elapsed_ms"),
            "hidden_audit_passed": audit_passed if rep.get("verified") else None,
        })

    n = len(results)
    fixed = sum(1 for r in results if r["status"] == "repaired")
    generalized = sum(1 for r in results if r.get("hidden_audit_passed"))
    out = {
        "what_this_is": "FRESH in-sandbox measurement on repository-derived upstream fixtures (NOT an external benchmark score)",
        "external_benchmarks_status": "UNMEASURED (SWE-bench Pro, Terminal-Bench 4.1, OSWorld 2.0, ARC-AGI-3) — external Docker/VM infrastructure required",
        "fixtures": str(FIXTURES),
        "total_cases": n,
        "repaired": fixed,
        "repaired_and_generalized_to_hidden_audit": generalized,
        "wall_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "results": results,
    }
    import sys
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else EVIDENCE
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
