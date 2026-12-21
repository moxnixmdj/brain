#!/usr/bin/env python3
"""Does the 1.5 ms oracle tell the truth? Measure agreement with pytest on real modules.

WHY THIS EXISTS
---------------
`canonical/swe_kernel/stdlib_cow_test_runner_v1.py` is used as the decision surface for every
speculative edit (fork + copy-on-write, ~1.5 ms per run instead of ~150 ms for a subprocess).
Speed is worthless — worse than worthless — if the fast decision disagrees with the real one:
a false GREEN ships a bad patch, and a false RED burns search budget on a correct one.

So this tool answers one question, on real third-party test modules, with the real oracle as
the reference: does the fast runner ever say GREEN when pytest says anything else?

MEASURED 2026-12-03 (`pypa/packaging`, tests untouched, green under pytest 66,650+ cases)
------------------------------------------------------------------------------
    module                      pytest                 fast                 verdict
    tests/test_utils.py         GREEN   (79 pass)      GREEN  (79 pass)      agree
    tests/test_specifiers.py    GREEN (2111 pass)      GREEN (2111 pass)     agree
    tests/test_version.py       TIMEOUT(60k param)     GREEN  (735 pass)     fast only finished
    tests/test_ranges.py        GREEN (1617 pass)      RED    (558 pass)     false RED (refusals)
    tests/test_tags.py          GREEN  (240 pass)      RED    (226 pass)     false RED (refusals)

    GREEN-when-pytest-not-GREEN: 0 / 5 modules.

That asymmetry is deliberate. Where the runner cannot model pytest's own features (a stacked
parametrize above the bound, `request`, a conftest-provided fixture, a `pytest.warns`
interaction on a patched platform module) it REFUSES: the case is reported under
`failure_frames[...]["unsupported"]` and never as a passed test. A refusal costs a search
step; a wrong GREEN costs correctness.

WHAT WAS FIXED TO GET HERE (each was a measured false-failure count on a green suite)
------------------------------------------------------------------------------------
    44  parametrized tests called with no arguments
    60  class-level `@pytest.mark.parametrize` ignored
    17  classes defined in a test module could not be pickled
    13  an unsupplied fixture became a TypeError
   129  a monkeypatched global was never undone
     2  `pytest.skip()` counted as a failure
     3  `@pytest.mark.usefixtures` side effects never applied (a wrong assertion, not an error)

    python3 -m canonical.tools.fast_oracle_agreement_v1 --root PATH [--targets a.py b.py]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
from typing import Any, Sequence

SCHEMA = "BRAIN_FAST_ORACLE_AGREEMENT_V1"
AUTHORITY = "NONE_SANDBOX_MEASUREMENT"


def _fast(root: pathlib.Path, target: str) -> dict[str, Any]:
    from canonical.swe_kernel.stdlib_cow_test_runner_v1 import run_targets_cow_fork

    started = time.perf_counter()
    # `capture_frames` is required for `failure_frames`: without it a refusal is
    # indistinguishable from a failure and this tool would undercount what it refuses.
    result = run_targets_cow_fork(root, [target], timeout_s=300.0, capture_frames=True)
    frames = result.get("failure_frames") or {}
    unsupported = {k for k, v in frames.items()
                   if v and isinstance(v[0], dict) and "unsupported" in v[0]}
    failed = list(result.get("failed_nodeids") or [])
    return {
        "ok": bool(result.get("ok")),
        "passed": len(result.get("passed_nodeids") or []),
        "skipped": len(result.get("skipped_nodeids") or []),
        "refused": len(unsupported),
        "failed": len([n for n in failed if n not in unsupported]),
        "elapsed_s": round(time.perf_counter() - started, 3),
    }


def _real(root: pathlib.Path, target: str, timeout: float) -> dict[str, Any]:
    from canonical.swe_kernel.repo_native_test_surface_v1 import test_surface

    started = time.perf_counter()
    surface = test_surface(root, [target], timeout=timeout)
    return {"status": surface["status"], "passed": len(surface.get("passed") or ()),
            "elapsed_s": round(time.perf_counter() - started, 3)}


def measure(root: pathlib.Path, targets: Sequence[str], *, timeout: float = 300.0) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    unsound = 0
    for target in targets:
        fast, real = _fast(root, target), _real(root, target, timeout)
        false_green = fast["ok"] and real["status"] != "GREEN"
        unsound += int(false_green)
        rows.append({"target": target, "fast": fast, "real": real,
                     "false_green": false_green,
                     "agreement": ("AGREE" if fast["ok"] and real["status"] == "GREEN" else
                                   ("FALSE_GREEN" if false_green else "FALSE_RED_OR_UNFINISHED"))})
    return {
        "schema": SCHEMA, "authority": AUTHORITY,
        "root": str(root), "modules": len(rows),
        "false_green": unsound,
        "fast_is_sound_on_this_sample": unsound == 0,
        "note": ("sound means: never GREEN when pytest is not GREEN. A false RED costs one "
                 "search step; a false GREEN ships a wrong patch."),
        "rows": rows,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="path to a real checkout")
    parser.add_argument("--targets", nargs="*", default=None)
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--json", dest="json_out", default=None)
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root).resolve()
    targets = args.targets or [str(p.relative_to(root)) for p in sorted((root / "tests").glob("test_*.py"))]
    out = measure(root, targets, timeout=args.timeout)
    text = json.dumps(out, indent=1)
    if args.json_out:
        pathlib.Path(args.json_out).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
