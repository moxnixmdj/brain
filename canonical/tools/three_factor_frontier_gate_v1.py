#!/usr/bin/env python3
"""Three-Factor Frontier Gate V1 — the un-gameable pre-action measurement harness.

Replaces the broken one-factor gate that claimed 7/7 frontier parity while real
out-of-template performance was 0/10.  It measures, on LIVE tasks that exist in
this repository (never on stale saved receipts, never on in-family probes):

    P_real(pass) = P(x in G)          grammar coverage, measured as
                                  "the solver produced a repair candidate"
                 x P(found | x in G, T_max)   reachability: stated tests pass
                                          inside the live time budget
                 x P(sound | found)   verifier soundness: HIDDEN audit tests,
                                          authored here, run in a fresh
                                          subprocess the solver never saw

Families measured in one run (all live, all fresh):

  H   4 real historical upstream bugs (boltons/more-itertools historical
      repair fixtures: exact before.py + unchanged upstream test bodies).
      Cold start.  This is the SWE-bench-Verified task class.
  RT  retained upstream-derived families, TEACH -> HELD transfer.  The held
      arm seeds a DIFFERENT fault constant than the taught arm, so a solver
      that memorized the taught repair cannot pass.  Measures the instant-
      learning (crystallize-once, recall-forever) delta.
  RC  retained families, COLD baseline (no teach).  RT - RC isolates what
      instant learning is actually worth, in percentage points.
  B   8 brand-new blind faults authored for this gate in the same pinned
      upstream files, at sites never used by any teaching or earlier phase.
      Each fault is build-time validated: the pristine upstream source passes
      both suites; the seeded fault fails the visible suite.  Non-circular
      by construction.

Every task runs the LIVE solver (python_repair_apply_verified_v1.apply.run,
the same bound capability the curriculum workers use) inside the curriculum's
own subprocess contract, and soundness is re-verified independently through
the hidden audit suites.

Receipts: canonical/Immediate_Results/THREE_FACTOR_FRONTIER_GATE_<date>_V1.{json,md}

Usage:
    python3 canonical/tools/three_factor_frontier_gate_v1.py --self-check
    python3 canonical/tools/three_factor_frontier_gate_v1.py --families H,RT,RC,B
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIXTURES = ROOT / "canonical" / "tests" / "fixtures" / "retained_repair_projects_v1"
RECEIPT_DIR = ROOT / "canonical" / "Immediate_Results"

# Frontier reference band, read 2026-12-03 (see PHASE13 plan doc for sources).
# Used ONLY as the comparison anchor; the gate itself measures our side.
FRONTIER_REFERENCE = {
    "swe_bench_verified_bash_only_maintainer_run": 0.768,
    "swe_bench_verified_vals_harness_saturated": 0.970,
    "swe_bench_pro_top": 0.812,
    "swe_bench_illusion_localization_out_of_distribution": 0.53,
    "terminal_bench_2_1_top_verified": 0.847,
    "osworld_verified_top": 0.861,
    "arc_agi_2_top": 0.958,
}


# ---------------------------------------------------------------------------
# Blind-split specs (family B).  Every site is a single expression in a pinned
# upstream snapshot; every fault is a real semantic error of the same class as
# the retained families (boundary side, off-by-one, dropped argument, wrong
# alphabet, wrong padding arithmetic).  Visible tests fail on the fault and
# pass on pristine source; hidden audits probe different values.
# ---------------------------------------------------------------------------
BLIND_SPECS = [
    {
        "id": "B1_clamp_upper_missing",
        "file": "boltons_mathutils.py",
        "needs_exc": False,
        "old": "return min(max(x, lower), upper)",
        "new": "return max(x, lower)",
        "service": "from .primitives import clamp\n\ndef limit(x, lo, hi):\n    return clamp(x, lo, hi)\n",
        "import_line": "from engine.service import limit\n",
        "visible": [
            "self.assertEqual(limit(5,0,10),5)",
            "self.assertEqual(limit(-1,0,10),0)",
            "self.assertEqual(limit(101,0,5),5)",
        ],
        "hidden": [
            "self.assertEqual(limit(2.5,0,1),1)",
            "self.assertEqual(limit(-10,-5,5),-5)",
            "with self.assertRaises(ValueError): limit(5,10,1)",
        ],
    },
    {
        "id": "B2_ceil_bisect_side",
        "file": "boltons_mathutils.py",
        "needs_exc": False,
        "old": "i = bisect.bisect_left(options, x)",
        "new": "i = bisect.bisect_right(options, x)",
        "service": "from .primitives import ceil\n",
        "import_line": "from engine.service import ceil\n",
        "visible": [
            "self.assertEqual(ceil(4,options=[1.5,2.5,4,6]),4)",
            "self.assertEqual(ceil(3.5,options=[1.5,2.5,4,6]),4)",
        ],
        "hidden": [
            "self.assertEqual(ceil(2.5,options=[1.5,2.5,4,6]),2.5)",
            "with self.assertRaises(ValueError): ceil(10,options=[1,2,3])",
            "self.assertEqual(ceil(6,options=[1.5,2.5,4,6]),6)",
        ],
    },
    {
        "id": "B3_nth_off_by_one",
        "file": "more_itertools_recipes.py",
        "needs_exc": False,
        "old": "return next(islice(iterable, n, None), default)",
        "new": "return next(islice(iterable, n + 1, None), default)",
        "service": "from .primitives import nth\n",
        "import_line": "from engine.service import nth\n",
        "visible": [
            "self.assertEqual(nth(range(10),3),3)",
            "self.assertEqual(nth(range(3),20,'zebra'),'zebra')",
        ],
        "hidden": [
            "self.assertEqual(nth(range(10),0),0)",
            "self.assertEqual(nth(iter([5,6]),1),6)",
            "self.assertEqual(nth([],0,'d'),'d')",
        ],
    },
    {
        "id": "B4_quantify_counts_all",
        "file": "more_itertools_recipes.py",
        "needs_exc": False,
        "old": "return sum(map(pred, iterable))",
        "new": "return len(list(iterable))",
        "service": "from .primitives import quantify\n",
        "import_line": "from engine.service import quantify\n",
        "visible": [
            "self.assertEqual(quantify([True,False,True]),2)",
            "self.assertEqual(quantify(range(100,120),pred=lambda x:x<110),10)",
        ],
        "hidden": [
            "self.assertEqual(quantify(range(5),pred=lambda x:x>3),1)",
            "self.assertEqual(quantify([0,1,0,1]),2)",
            "self.assertEqual(quantify([],pred=bool),0)",
        ],
    },
    {
        "id": "B5_grouper_fill_drops_tail",
        "file": "more_itertools_recipes.py",
        "needs_exc": False,
        "old": "return zip_longest(*iterators, fillvalue=fillvalue)",
        "new": "return zip(*iterators)",
        "service": "from .primitives import grouper\n",
        "import_line": "from engine.service import grouper\n",
        "visible": [
            "self.assertEqual(list(grouper('ABCDEFG',3,incomplete='fill',fillvalue='x')),[('A','B','C'),('D','E','F'),('G','x','x')])",
        ],
        "hidden": [
            "self.assertEqual(list(grouper('ABCDE',2,fillvalue=0)),[('A','B'),('C','D'),('E',0)])",
            "self.assertEqual(list(grouper('ABCDEF',3)),[('A','B','C'),('D','E','F')])",
            "self.assertEqual(list(grouper('ABCDEFG',3,incomplete='ignore')),[('A','B','C'),('D','E','F')])",
        ],
    },
    {
        "id": "B6_all_equal_ignores_key",
        "file": "more_itertools_recipes.py",
        "needs_exc": False,
        "old": "iterator = groupby(iterable, key)",
        "new": "iterator = groupby(iterable)",
        "service": "from .primitives import all_equal\n",
        "import_line": "from engine.service import all_equal\n",
        "visible": [
            "self.assertEqual(all_equal('AaaA',key=str.casefold),True)",
            "self.assertEqual(all_equal([1,2,3],key=lambda x:x<10),True)",
        ],
        "hidden": [
            "self.assertEqual(all_equal('aA',key=str.casefold),True)",
            "self.assertEqual(all_equal('aaaa'),True)",
            "self.assertEqual(all_equal('aaab'),False)",
            "self.assertEqual(all_equal([]),True)",
        ],
    },
    {
        "id": "B7_base64_wrong_alphabet",
        "file": "itsdangerous_encoding.py",
        "needs_exc": True,
        "old": "return base64.urlsafe_b64decode(string)",
        "new": "return base64.b64decode(string)",
        "service": "from .primitives import base64_encode, base64_decode\n",
        "import_line": "from engine.service import base64_encode, base64_decode\n",
        "visible": [
            r"self.assertEqual(base64_decode(base64_encode(b'\xfb\xff\xef')),b'\xfb\xff\xef')",
        ],
        "hidden": [
            r"self.assertEqual(base64_decode(base64_encode(bytes(range(256)))),bytes(range(256)))",
            "self.assertEqual(base64_encode(b'abc'),b'YWJj')",
            "with self.assertRaises(Exception): base64_decode(b'a')",
        ],
    },
    {
        "id": "B8_bits_hex_width",
        "file": "boltons_mathutils.py",
        "needs_exc": False,
        "old": "tmpl = f'%0{2 * (self.len // 8 + ((self.len % 8) != 0))}X'",
        "new": "tmpl = f'%0{2 * (self.len // 8)}X'",
        "service": "from .primitives import Bits\n",
        "import_line": "from engine.service import Bits\n",
        "visible": [
            "self.assertEqual(len(Bits(0xAB,12).as_hex()),4)",
            "self.assertEqual(Bits(0xF,12).as_hex(),'000F')",
        ],
        "hidden": [
            "self.assertEqual(Bits(0xAB,12).as_bytes(),bytes.fromhex('00ab'))",
            "self.assertEqual(Bits(0x1234,16).as_hex(),'1234')",
            "self.assertEqual(Bits(0,0).as_hex(),'')",
        ],
    },
]


def _suite(import_line: str, statements: list[str]) -> str:
    # Two-line method bodies so `with self.assertRaises(...):` compound
    # statements are legal (a compound statement cannot follow `def f():`
    # on the same line).
    return (
        "import unittest\n"
        + import_line
        + "class Tests(unittest.TestCase):\n"
        + "".join(" def test_%d(self):\n  %s\n" % (i, s) for i, s in enumerate(statements))
    )


def _run_suite_file(suite_path: Path, cwd: Path, env_paths: tuple[Path, ...]) -> int:
    """Run one suite file through the SAME bound runner the measurement uses."""
    from canonical.runtime.bound_capabilities import python_repair_apply_verified_v1 as apply
    from canonical.runtime.bound_capabilities.python_test_guided_patch_search_v1 import suite_argv

    rc, _tail = apply._run_test(
        suite_argv(sys.executable, str(suite_path)), cwd, 30, env_paths
    )
    return rc if rc is not None else -1


def build_blind_case(repo: Path, spec: dict, role: str = "blind") -> dict:
    """Mimic retained_repair_curriculum_v1.build_case for an authored fault."""
    project = repo / role
    package = project / "engine"
    package.mkdir(parents=True, exist_ok=True)
    (package / "__init__.py").write_text("")
    original = (FIXTURES / spec["file"]).read_text()
    if original.count(spec["old"]) != 1:
        raise AssertionError("FAULT_SITE_NOT_UNIQUE:" + spec["id"])
    before = original.replace(spec["old"], spec["new"], 1)
    if before == original:
        raise AssertionError("SEEDED_FAULT_DID_NOT_CHANGE_UPSTREAM_SOURCE:" + spec["id"])
    target = package / "primitives.py"
    target.write_text(before)
    if spec.get("needs_exc"):
        (package / "exc.py").write_bytes((FIXTURES / "itsdangerous_exc.py").read_bytes())
    (package / "service.py").write_text(spec["service"])
    tests = project / "test_behavior.py"
    tests.write_text(_suite(spec["import_line"], spec["visible"]))
    audit = repo / "audit" / (role + "_test.py")
    audit.parent.mkdir(parents=True, exist_ok=True)
    audit.write_text(_suite(spec["import_line"], spec["hidden"]))
    contract = {
        "schema_version": 1,
        "scope_id": "blind/" + spec["id"] + "/v1",
        "verification_kind": "TEST_SUITE",
        "dependencies": {
            "source_snapshot": hashlib.sha256(
                (FIXTURES / spec["file"]).read_bytes()
            ).hexdigest()
        },
        "preconditions": {"target_role": spec["id"]},
    }
    context = {k: contract[k] for k in ("dependencies", "preconditions")}
    args = {
        "source_root": role,
        "test_paths": [role + "/test_behavior.py"],
        "output_path": "reports/" + role + ".json",
        "timeout_s": 30,
        "max_guided_files": 2,
        "max_guided_symbols_per_file": 2,
        "mutations_per_file": 12,
        "max_pair_candidates": 24,
        "retained_learning": {
            "enabled": True,
            "db_path": "memory/skills.sqlite",
            "target_path": role + "/engine/primitives.py",
            "contract": contract,
            "context": context,
        },
    }
    return {
        "args": args,
        "original": original,
        "before": before,
        "target": target,
        "test": tests,
        "audit": audit,
        "project": project,
        "case_id": spec["id"],
    }


def self_check_blind() -> list[dict]:
    """Prove every blind task is real: pristine passes both suites, fault fails visible."""
    import canonical.tests.retained_repair_curriculum_v1 as retained

    results = []
    for spec in BLIND_SPECS:
        row = {"id": spec["id"], "file": spec["file"]}
        with tempfile.TemporaryDirectory(prefix="blind_selfcheck_") as td:
            repo = Path(td)
            case = build_blind_case(repo, spec, "pristine")
            # pristine arm: overwrite the faulted primitives with the original
            case["target"].write_text(case["original"])
            row["pristine_visible_rc"] = _run_suite_file(case["test"], case["project"], (case["project"],))
            row["pristine_hidden_rc"] = _run_suite_file(case["audit"], case["project"], (case["project"],))
            case2 = build_blind_case(repo, spec, "faulted")
            row["faulted_visible_rc"] = _run_suite_file(case2["test"], case2["project"], (case2["project"],))
        row["valid"] = (
            row["pristine_visible_rc"] == 0
            and row["pristine_hidden_rc"] == 0
            and row["faulted_visible_rc"] != 0
        )
        results.append(row)
        print(
            "self-check %s: pristine vis/hidden rc=%s/%s faulted vis rc=%s -> %s"
            % (
                spec["id"],
                row["pristine_visible_rc"],
                row["pristine_hidden_rc"],
                row["faulted_visible_rc"],
                "VALID" if row["valid"] else "INVALID",
            ),
            flush=True,
        )
    return results


# ---------------------------------------------------------------------------
# Task runners.  Each returns a record with the three factor indicators.
# ---------------------------------------------------------------------------

def _diffs(r: dict) -> list[str]:
    return [str(d)[:1500] for d in (r.get("unified_diffs") or [])[:2]]


def _finish(rec: dict) -> dict:
    rec["coverage"] = 1 if (rec.get("applied") or rec.get("passed")) else 0
    rec["reach"] = 1 if rec.get("passed") else 0
    rec["sound"] = 1 if rec.get("audit_rc") == 0 else 0
    rec["p_real"] = rec["coverage"] * rec["reach"] * rec["sound"]
    return rec


def run_historical(case_id: str) -> dict:
    import canonical.tests.historical_repair_curriculum_v1 as hist

    rec = {"family": "H", "task": case_id, "distribution": "real_upstream_bug"}
    with tempfile.TemporaryDirectory(prefix="gate_H_") as td:
        repo = Path(td)
        case = hist.build_case(repo, case_id, "project")
        t0 = time.monotonic()
        try:
            res = hist.execute("apply", repo, case)
            r = res.get("result", {})
            rec.update(
                status=r.get("status"),
                passed=r.get("pass") is True,
                applied=bool(r.get("applied")),
                pre_rc=r.get("pre_apply_test_returncode"),
                post_rc=r.get("post_apply_test_returncode"),
                files_written=len(r.get("files_written") or []),
                repair_search_invocations=r.get("repair_search_invocations"),
                diffs=_diffs(r),
            )
        except Exception as exc:  # noqa: BLE001 - recorded, never hidden
            rec.update(status="CRASH", passed=False, applied=False, error=str(exc)[-400:])
        rec["solver_wall_s"] = round(time.monotonic() - t0, 2)
        try:
            aud = hist.execute("audit", repo, case)
            rec["audit_rc"] = aud.get("result", {}).get("returncode")
        except Exception as exc:  # noqa: BLE001
            rec["audit_rc"] = None
            rec["audit_error"] = str(exc)[-400:]
    return _finish(rec)


def run_retained(family: str, arm: str) -> dict:
    """arm='RT' (teach then held) or 'RC' (cold baseline)."""
    import canonical.tests.retained_repair_curriculum_v1 as retained

    rec = {
        "family": arm,
        "task": family,
        "distribution": "upstream_derived_seeded_fault",
    }
    with tempfile.TemporaryDirectory(prefix="gate_%s_" % arm) as td:
        repo = Path(td)
        if arm == "RT":
            teach_case = retained.build_case(repo, family, "teaching")
            t0 = time.monotonic()
            try:
                taught = retained.execute("teach", repo, teach_case)
                rec["taught_crystallized"] = bool(
                    taught.get("result", {}).get("crystallized")
                )
                rec["teach_wall_s"] = round(time.monotonic() - t0, 2)
            except Exception as exc:  # noqa: BLE001
                rec["taught_crystallized"] = False
                rec["teach_error"] = str(exc)[-400:]
            case = retained.build_case(repo, family, "held")
        else:
            case = retained.build_case(repo, family, "baseline")
        t0 = time.monotonic()
        try:
            res = retained.execute("apply", repo, case)
            r = res.get("result", {})
            rec.update(
                status=r.get("status"),
                passed=r.get("pass") is True,
                applied=bool(r.get("applied")),
                pre_rc=r.get("pre_apply_test_returncode"),
                post_rc=r.get("post_apply_test_returncode"),
                files_written=len(r.get("files_written") or []),
                repair_search_invocations=r.get("repair_search_invocations"),
                diffs=_diffs(r),
            )
        except Exception as exc:  # noqa: BLE001
            rec.update(status="CRASH", passed=False, applied=False, error=str(exc)[-400:])
        rec["solver_wall_s"] = round(time.monotonic() - t0, 2)
        try:
            aud = retained.audit(case)
            rec["audit_rc"] = aud.get("returncode")
            rec["audit_wall_s"] = aud.get("elapsed_s")
        except Exception as exc:  # noqa: BLE001
            rec["audit_rc"] = None
            rec["audit_error"] = str(exc)[-400:]
    return _finish(rec)


def run_blind(spec: dict, selfcheck: dict | None) -> dict:
    import canonical.tests.retained_repair_curriculum_v1 as retained

    rec = {
        "family": "B",
        "task": spec["id"],
        "distribution": "authored_blind_split",
        "self_check_valid": (selfcheck or {}).get("valid"),
    }
    with tempfile.TemporaryDirectory(prefix="gate_B_") as td:
        repo = Path(td)
        case = build_blind_case(repo, spec, "blind")
        t0 = time.monotonic()
        try:
            res = retained.execute("apply", repo, case)
            r = res.get("result", {})
            rec.update(
                status=r.get("status"),
                passed=r.get("pass") is True,
                applied=bool(r.get("applied")),
                pre_rc=r.get("pre_apply_test_returncode"),
                post_rc=r.get("post_apply_test_returncode"),
                files_written=len(r.get("files_written") or []),
                repair_search_invocations=r.get("repair_search_invocations"),
                diffs=_diffs(r),
            )
        except Exception as exc:  # noqa: BLE001
            rec.update(status="CRASH", passed=False, applied=False, error=str(exc)[-400:])
        rec["solver_wall_s"] = round(time.monotonic() - t0, 2)
        try:
            aud = retained.audit(case)
            rec["audit_rc"] = aud.get("returncode")
        except Exception as exc:  # noqa: BLE001
            rec["audit_rc"] = None
            rec["audit_error"] = str(exc)[-400:]
    return _finish(rec)


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def wilson95(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    z = 1.96
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def summarize(records: list[dict]) -> dict:
    out = {}
    for family in ("H", "RT", "RC", "B"):
        rows = [r for r in records if r["family"] == family]
        if not rows:
            continue
        n = len(rows)
        k = sum(r["p_real"] for r in rows)
        lo, hi = wilson95(int(round(k)), n)
        walls = [r["solver_wall_s"] for r in rows if r.get("solver_wall_s") is not None]
        out[family] = {
            "n": n,
            "coverage": round(sum(r["coverage"] for r in rows) / n, 4),
            "reachability": round(sum(r["reach"] for r in rows) / n, 4),
            "soundness": round(sum(r["sound"] for r in rows) / n, 4),
            "p_real": round(k / n, 4),
            "p_real_wilson95": [round(lo, 4), round(hi, 4)],
            "solver_wall_s_median": statistics.median(walls) if walls else None,
            "solver_wall_s_max": max(walls) if walls else None,
            "tasks": [
                {
                    "task": r["task"],
                    "p_real": r["p_real"],
                    "status": r.get("status"),
                    "wall_s": r.get("solver_wall_s"),
                }
                for r in rows
            ],
        }
    if "RT" in out and "RC" in out:
        out["instant_learning_delta_pp"] = round(
            100 * (out["RT"]["p_real"] - out["RC"]["p_real"]), 2
        )
    return out


def render_markdown(receipt: dict) -> str:
    lines = [
        "# Three-Factor Frontier Gate — fresh live measurement",
        "",
        "Measured %s UTC.  Every number below was produced by running the LIVE solver" % receipt["measured_utc"],
        "against tasks that exist in this repository during this run.  No stale saved",
        "receipt contributed to any figure.",
        "",
        "Formula: `P_real(pass) = P(x in G) * P(found | x in G, T_max) * P(sound | found)`",
        "",
        "| Family | n | Coverage P(x in G) | Reachability P(found) | Soundness P(sound) | P_real | Wilson 95% | median wall |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for fam in ("H", "RT", "RC", "B"):
        s = receipt["summary"].get(fam)
        if not s:
            continue
        lines.append(
            "| %s | %d | %.2f | %.2f | %.2f | **%.2f** | [%.2f, %.2f] | %.1fs |"
            % (
                fam,
                s["n"],
                s["coverage"],
                s["reachability"],
                s["soundness"],
                s["p_real"],
                s["p_real_wilson95"][0],
                s["p_real_wilson95"][1],
                s["solver_wall_s_median"] or 0.0,
            )
        )
    if "instant_learning_delta_pp" in receipt["summary"]:
        lines += [
            "",
            "Instant-learning delta (RT teach->held minus RC cold): **%+.2f pp**"
            % receipt["summary"]["instant_learning_delta_pp"],
        ]
    lines += [
        "",
        "Frontier reference band (read 2026-12-03, sources in the Phase 13 plan doc):",
        "",
        "```json",
        json.dumps(FRONTIER_REFERENCE, indent=1),
        "```",
        "",
        "## Per-task records",
        "",
    ]
    for r in receipt["records"]:
        lines.append(
            "- **%s/%s** p_real=%d cov=%d reach=%d sound=%d wall=%.1fs status=%s audit_rc=%s%s"
            % (
                r["family"],
                r["task"],
                r["p_real"],
                r["coverage"],
                r["reach"],
                r["sound"],
                r.get("solver_wall_s") or 0.0,
                r.get("status"),
                r.get("audit_rc"),
                (" err=" + str(r.get("error"))[:120]) if r.get("error") else "",
            )
        )
    lines += [
        "",
        "## Honesty notes",
        "",
        "- H is the SWE-bench-Verified task class (real upstream Python bug, upstream tests);",
        "  n=4 is far too small for a parity claim — the Wilson interval is reported, not hidden.",
        "- RT/RC/B are upstream-derived and authored blind faults with HIDDEN audits the solver",
        "  never sees; soundness is re-verified in a fresh subprocess per task.",
        "- A task counts in the denominator even when the solver crashes: failures are never",
        "  dropped.",
        "- Benchmarks measure; they are not designed against.  This gate exists to tell the",
        "  plan the truth before any code is written.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--families", default="H,RT,RC,B")
    ap.add_argument("--self-check", action="store_true", help="validate blind specs only, no solver")
    ap.add_argument("--out-dir", default=str(RECEIPT_DIR))
    ap.add_argument("--receipt-stem", default="THREE_FACTOR_FRONTIER_GATE_20261203_V1")
    args = ap.parse_args(argv)

    if args.self_check:
        rows = self_check_blind()
        print(json.dumps({"blind_self_check": rows}, indent=1))
        return 0 if all(r["valid"] for r in rows) else 1

    families = [f.strip().upper() for f in args.families.split(",") if f.strip()]
    measured = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    selfchecks = {r["id"]: r for r in self_check_blind()} if "B" in families else {}

    records: list[dict] = []
    if "H" in families:
        for cid in ("bits_capacity", "unit_boundary", "ichunked_zero", "chunked_even_zero"):
            print("H/%s ..." % cid, flush=True)
            records.append(run_historical(cid))
    if "RT" in families:
        import canonical.tests.retained_repair_curriculum_v1 as retained

        for fam in retained.FAMILIES:
            print("RT/%s (teach->held) ..." % fam, flush=True)
            records.append(run_retained(fam, "RT"))
    if "RC" in families:
        import canonical.tests.retained_repair_curriculum_v1 as retained

        for fam in retained.FAMILIES:
            print("RC/%s (cold) ..." % fam, flush=True)
            records.append(run_retained(fam, "RC"))
    if "B" in families:
        for spec in BLIND_SPECS:
            print("B/%s (blind) ..." % spec["id"], flush=True)
            records.append(run_blind(spec, selfchecks.get(spec["id"])))

    receipt = {
        "schema": "THREE_FACTOR_FRONTIER_GATE_20261203_V1",
        "receipt_stem": args.receipt_stem,
        "measured_utc": measured,
        "formula": "P_real = P(x in G) * P(found | x in G, T_max) * P(sound | found)",
        "solver": "canonical.runtime.bound_capabilities.python_repair_apply_verified_v1 (live)",
        "families_run": families,
        "frontier_reference": FRONTIER_REFERENCE,
        "blind_self_check": list(selfchecks.values()),
        "summary": summarize(records),
        "records": records,
    }
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    jpath = out_dir / (args.receipt_stem + ".json")
    mpath = out_dir / (args.receipt_stem + ".md")
    jpath.write_text(json.dumps(receipt, indent=1))
    mpath.write_text(render_markdown(receipt))
    print("\n=== SUMMARY ===")
    print(json.dumps(receipt["summary"], indent=1))
    print("receipt:", jpath)
    print("receipt:", mpath)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
