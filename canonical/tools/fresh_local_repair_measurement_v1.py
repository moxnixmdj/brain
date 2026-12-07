"""Fresh (non-stale) in-sandbox measurement on the four repository-derived
upstream bug fixtures in `canonical/tests/fixtures/historical_repair_projects_v1`
(boltons `bits_capacity` / `unit_boundary`, more-itertools `chunked_even_zero` /
`ichunked_zero`).

Reports BOTH arms transparently side by side (zero history erasure):
  1. `legacy_closed_loop_swe_repair` — PR #7248 single-file snippet baseline.
  2. `zero_weight_historical_project_repair` — PR #7249+ `repair_historical_project`
     (`auto_zero_line` localization, Getafix AST + sibling-guard plastic surgery,
     AST anti-test-constant-overfitting gate, unmodified upstream tests in `CoW`
     fork, plus independent hidden generalization audit).

Read-only by default so running this tool never mutates tracked Git files; pass
`--write` explicitly to persist JSON to `canonical/evidence/`.

This is NOT an external benchmark score (SWE-bench Pro / Terminal-Bench 4.1 /
OSWorld / ARC-AGI-3 remain UNMEASURED and require external Docker/VM runners).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_swe_v1 import repair_historical_project

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "historical_repair_projects_v1"
EVIDENCE = Path(__file__).resolve().parents[1] / "evidence" / "FRESH_LOCAL_REPAIR_MEASUREMENT_20261203_V1.json"

CASES: Dict[str, Dict[str, Any]] = {
    "bits_capacity": {
        "file": "bits_capacity/before.py",
        "source_path": "boltons/typeutils.py",
        "module": "boltons.typeutils",
        "tests": [
            "try:\n    Bits(4, 2)\n    assert False\nexcept ValueError:\n    pass",
            "assert Bits(3, 2).as_bin() == '11'",
        ],
        "audit": [
            "try:\n    Bits(1, 0)\n    assert False\nexcept ValueError:\n    pass",
            "try:\n    Bits(16, 4)\n    assert False\nexcept ValueError:\n    pass",
            "assert Bits(8, 4).as_bin() == '1000'",
            "assert Bits(15, 4).as_bin() == '1111'",
        ],
        "bug": "condition boundary (> vs >=)",
    },
    "unit_boundary": {
        "file": "unit_boundary/before.py",
        "source_path": "boltons/strutils.py",
        "module": "boltons.strutils",
        "tests": [
            "assert bytes2human(1024) == '1K'",
            "assert bytes2human(0, 2) == '0.00B'",
        ],
        "audit": [
            "assert bytes2human(1024 ** 2) == '1M'",
            "assert bytes2human(1024 ** 3) == '1G'",
            "assert bytes2human(1023) == '1023B'",
        ],
        "bug": "condition boundary (<= vs <)",
    },
    "chunked_even_zero": {
        "file": "chunked_even_zero/before.py",
        "source_path": "more_itertools/more.py",
        "module": "more_itertools.more",
        "tests": [
            "assert list(chunked_even([1, 2, 3, 4, 5, 6, 7], 3)) == [[1, 2, 3], [4, 5], [6, 7]]",
        ],
        "audit": [
            "assert list(chunked_even(list(range(1, 11)), 3)) == [[1, 2, 3], [4, 5, 6], [7, 8], [9, 10]]",
            "assert list(chunked_even([1, 2, 3], 0)) == []",
            "try:\n    list(chunked_even([1, 2, 3], -2))\n    assert False\nexcept ValueError:\n    pass",
        ],
        "bug": "missing guard clause (insertion)",
    },
    "ichunked_zero": {
        "file": "ichunked_zero/before.py",
        "source_path": "more_itertools/more.py",
        "module": "more_itertools.more",
        "tests": [
            "assert [list(c) for c in ichunked(iter(range(10)), 3)] == [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9]]",
        ],
        "audit": [
            "assert [list(c) for c in ichunked(iter(range(7)), 4)] == [[0, 1, 2, 3], [4, 5, 6]]",
            "assert list(ichunked(iter([1, 2, 3]), 0)) == []",
            "try:\n    list(ichunked(iter([1, 2, 3]), -3))\n    assert False\nexcept ValueError:\n    pass",
        ],
        "bug": "missing guard clause (insertion)",
    },
}


def _run_hidden_audit_in_package(
    case_dir: Path,
    source_path: str,
    module_name: str,
    patched_src: str,
    audit_stmts: List[str],
) -> bool:
    """Execute unseen hidden generalization assertions in an isolated staged package."""
    td = tempfile.mkdtemp(prefix=f"brain_audit_{case_dir.name}_")
    try:
        src_rel = Path(source_path)
        pkg_dir = Path(td) / src_rel.parent
        pkg_dir.mkdir(parents=True, exist_ok=True)
        init_p = case_dir / "init.py"
        (pkg_dir / "__init__.py").write_text(
            init_p.read_text(encoding="utf-8") if init_p.exists() else "",
            encoding="utf-8",
        )
        rec_p = case_dir / "recipes.py"
        if rec_p.exists():
            (pkg_dir / "recipes.py").write_text(rec_p.read_text(encoding="utf-8"), encoding="utf-8")
        (Path(td) / src_rel).write_text(patched_src, encoding="utf-8")
        driver = (
            f"import importlib; m = importlib.import_module({module_name!r})\n"
            "ns = dict(vars(m))\n"
            + "".join(f"exec(compile({stmt!r}, '<hidden_audit>', 'exec'), ns, ns)\n" for stmt in audit_stmts)
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = td
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            [sys.executable, "-c", driver],
            cwd=td,
            env=env,
            capture_output=True,
            text=True,
            timeout=5.0,
        )
        return proc.returncode == 0
    except Exception:
        return False
    finally:
        shutil.rmtree(td, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Fresh local upstream-fixture repair measurement (read-only by default).")
    ap.add_argument("--write", action="store_true", help="Write JSON output to canonical/evidence/.")
    ap.add_argument("--out", type=str, default="", help="Optional custom output path (e.g. /tmp/repair.json).")
    args = ap.parse_args()

    t0 = time.perf_counter()
    core = UnifiedZeroWeightCoreV1()

    # Read PROVENANCE.json source_path when available so package staging matches upstream
    prov_map: Dict[str, Dict[str, Any]] = {}
    prov_p = FIXTURES / "PROVENANCE.json"
    if prov_p.exists():
        for entry in json.loads(prov_p.read_text(encoding="utf-8")).get("cases", []):
            if entry.get("id"):
                prov_map[entry["id"]] = entry

    legacy_results: List[Dict[str, Any]] = []
    zw_results: List[Dict[str, Any]] = []

    for name, cfg in CASES.items():
        case_dir = FIXTURES / name
        src = (FIXTURES / cfg["file"]).read_text(encoding="utf-8")
        src_path = str(prov_map.get(name, {}).get("source_path") or cfg["source_path"])
        mod_name = src_path[:-3].replace("/", ".")

        # Arm 1: Legacy PR #7248 snippet runner (preserved for transparent before/after comparison)
        rep = core.futamura.closed_loop_swe_repair(src, cfg["tests"])
        patched_leg = rep.get("patched_source") or src
        leg_audit = (
            _run_hidden_audit_in_package(case_dir, src_path, mod_name, patched_leg, cfg["audit"])
            if rep.get("status") in ("repaired", "already_passing")
            else None
        )
        legacy_results.append({
            "case": name,
            "bug_class": cfg["bug"],
            "status": rep.get("status"),
            "fault_line": rep.get("fault_line"),
            "repair_mode": rep.get("repair_mode"),
            "candidates_tried": rep.get("candidates_tried"),
            "elapsed_ms": rep.get("elapsed_ms"),
            "hidden_audit_passed": leg_audit,
        })

        # Arm 2: PR #7249+ full zero-line upstream project repair + AST anti-overfit gate
        zrep = repair_historical_project(case_dir)
        z_patched = zrep.get("patched_source")
        z_audit = (
            _run_hidden_audit_in_package(case_dir, src_path, mod_name, z_patched, cfg["audit"])
            if zrep.get("repaired") and isinstance(z_patched, str)
            else None
        )
        zw_results.append({
            "case": name,
            "bug_class": cfg["bug"],
            "status": zrep.get("status"),
            "repaired": bool(zrep.get("repaired")),
            "localization_mode": zrep.get("localization_mode"),
            "selected_test": zrep.get("selected_test"),
            "upstream_tests_passed": zrep.get("tests_run"),
            "rule": zrep.get("rule"),
            "candidates_tested": zrep.get("tested"),
            "anti_overfit_ok": zrep.get("anti_overfit_ok"),
            "anti_overfit_rejected": zrep.get("anti_overfit_rejected"),
            "ast_matches_upstream_after": zrep.get("ast_matches_upstream_after"),
            "elapsed_ms": zrep.get("elapsed_ms"),
            "hidden_audit_passed": z_audit,
        })

    n = len(CASES)
    out = {
        "what_this_is": "FRESH in-sandbox side-by-side measurement on repository-derived upstream fixtures (NOT an external benchmark score)",
        "authority": "NONE__PRODUCER_SANDBOX_MEASUREMENT",
        "external_benchmarks_status": "UNMEASURED (SWE-bench Pro post-PR#7249, Terminal-Bench 4.1, OSWorld 2.0, ARC-AGI-3) — external Docker/VM infrastructure required",
        "neural_weights": 0,
        "model_calls": 0,
        "incremental_spend_usd": 0.0,
        "fixtures": str(FIXTURES),
        "total_cases": n,
        "repaired": sum(1 for r in zw_results if r["repaired"]),
        "repaired_and_generalized_to_hidden_audit": sum(1 for r in zw_results if r.get("hidden_audit_passed")),
        "upstream_tests_passed_total": sum(int(r.get("upstream_tests_passed") or 0) for r in zw_results if r["repaired"]),
        "legacy_repaired": sum(1 for r in legacy_results if r["status"] == "repaired"),
        "legacy_repaired_and_generalized": sum(1 for r in legacy_results if r.get("hidden_audit_passed")),
        "wall_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "zero_weight_historical_project_repair": zw_results,
        "legacy_closed_loop_swe_repair": legacy_results,
    }
    payload = json.dumps(out, indent=2)
    if args.out:
        op = Path(args.out)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(payload, encoding="utf-8")
    elif args.write:
        EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
        EVIDENCE.write_text(payload, encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
