#!/usr/bin/env python3
"""Repair ceiling census: where the pass rate actually dies, measured on disk, re-runnable.

WHY THIS EXISTS
---------------
Every plan in this repository quoted one number and argued from it: "the spine solves
4/4 on the historical fixtures". On 2026-12-03 that number did not reproduce. This tool
exists so that the three factors of a pass rate are measured separately, on real
fixtures, offline, in under two minutes, and can never again be reported as one blurred
number.

THE DECOMPOSITION (the only honest way to state a pass rate)
------------------------------------------------------------
    P(pass) = P(bind)  x  P(right edit generated | right locus)  x  P(surface accepts it)

  * P(bind)      -- given an issue, can the system name the file and the failing test?
  * P(generate)  -- given the *ground-truth* locus (from the fixed commit), does the
                    candidate generator contain a fix that turns the suite green?
  * P(surface)   -- does the oracle decide that correctly, and how fast?

Fixing P(bind) with a better generator is impossible; fixing P(generate) with a better
binder is impossible. Reporting their product as one percentage hides which one is zero.

WHAT IS MEASURED
----------------
  missed-fixes  For every real before/after pair on disk under
                `canonical/tests/fixtures/historical_repair_projects_v1/`, build a real
                temporary repo, verify the baseline is RED with the CoW oracle, take the
                ground-truth edit line out of `after.py`, and ask the in-tree candidate
                generator (`container_swe_patch_solver_v1._generate_python_candidates_at_site`)
                for candidates *at that line*. Then decide with the real oracle, not by
                string comparison. Reports: baseline status, candidate count at the true
                line, oracle calls to first GREEN, and GREEN reachable within budget.

  one-line-census  Over `canonical/corpus/real_fix_pairs_20261119_V1.json`, count the
                single-line replacement hunks (the class every "operator" in this repo
                claims to cover) and what share an explicit, closed operator family can
                express. An operator that fires on one named task is not a family.

  latency       Cost of one oracle decision (`stdlib_cow_test_runner_v1.run_targets_cow_fork`
                with an overlay). This is the multiplier on every search budget.

WHAT IS NOT CLAIMED
-------------------
No benchmark is run. SWE-bench Pro V2, Terminal-Bench 4.1 and OSWorld still need Docker
and a display, which this sandbox does not have; the tool prints that as a refusal rather
than a score. The corpus is 87 commits from three repositories chosen by us, so every
share here is a share of that corpus and nothing wider.

    python3 -m canonical.tools.repair_ceiling_census_20261203_v1 missed-fixes
    python3 -m canonical.tools.repair_ceiling_census_20261203_v1 one-line-census
    python3 -m canonical.tools.repair_ceiling_census_20261203_v1 latency
    python3 -m canonical.tools.repair_ceiling_census_20261203_v1 all --json out.json
"""
from __future__ import annotations

import argparse
import ast
import difflib
import hashlib
import json
import pathlib
import re
import shutil
import sys
import tempfile
import time
from typing import Any, Mapping, Sequence

REPO = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = "BRAIN_REPAIR_CEILING_CENSUS_20261203_V1"
AUTHORITY = "NONE_SANDBOX_MEASUREMENT"
FIXTURES = REPO / "canonical" / "tests" / "fixtures" / "historical_repair_projects_v1"
CORPUS = REPO / "canonical" / "corpus" / "real_fix_pairs_20261119_V1.json"
NOT_RUN = [
    "SWE_BENCH_PRO_V2_NOT_RUN__NO_DOCKER_IN_SANDBOX",
    "TERMINAL_BENCH_41_NOT_RUN__NO_DOCKER_IN_SANDBOX",
    "OSWORLD_21_NOT_RUN__NO_DISPLAY_NO_DOCKER",
]


# ---------------------------------------------------------------------------------------
# Oracle and repo construction
# ---------------------------------------------------------------------------------------

def _oracle(repo: pathlib.Path, targets: Sequence[str], *, timeout_s: float = 30.0) -> dict[str, Any]:
    """One real test-surface decision, no pytest requirement, fail-closed."""
    from canonical.swe_kernel.repo_native_test_surface_v1 import test_surface

    return test_surface(repo, list(targets), timeout=timeout_s)


def _stage(case: str, meta: Mapping[str, Any], root: pathlib.Path) -> dict[str, Any]:
    """Materialise the real fixture as an importable package plus its upstream test file."""
    src_dir = FIXTURES / case
    source_path = str(meta["source_path"])
    dst = root / case
    (dst / pathlib.Path(source_path).parent).mkdir(parents=True, exist_ok=True)
    (dst / pathlib.Path(source_path).parent / "__init__.py").write_text("", encoding="utf-8")
    shutil.copy(src_dir / "before.py", dst / source_path)
    test_name = pathlib.PurePosixPath(str(meta["upstream_test_path"])).name
    shutil.copy(src_dir / "upstream_tests.txt", dst / test_name)
    # Some fixtures need the sibling module and the package __init__ to import at all.
    pkg_dir = src_dir
    if (pkg_dir / "recipes.py").is_file():
        shutil.copy(pkg_dir / "recipes.py", dst / pathlib.Path(source_path).parent / "recipes.py")
    if (pkg_dir / "init.py").is_file():
        (dst / pathlib.Path(source_path).parent / "__init__.py").write_text(
            (pkg_dir / "init.py").read_text(encoding="utf-8"), encoding="utf-8"
        )
    return {"repo": dst, "source_path": source_path, "test_target": test_name}


def _ground_truth_edit(before: str, after: str) -> dict[str, Any] | None:
    """First non-equal opcode of the real fix, expressed in before-line coordinates."""
    a, b = before.splitlines(), after.splitlines()
    ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != "equal"]
    if not ops:
        return None
    tag, i1, i2, j1, j2 = ops[0]
    return {
        "kind": tag,
        "before_line": i1 + 1,
        "before_span": (i1 + 1, max(i2, i1 + 1)),
        "after_text": "\n".join(b[j1:j2]),
        "hunks": len(ops),
    }


def _enclosing_span(src: str, line: int) -> tuple[int, int]:
    """The function/method body the true edit lives in: the only fair search budget."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return (max(1, line - 5), line + 5)
    best = (max(1, line - 5), line + 5)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.lineno <= line <= (
            getattr(node, "end_lineno", None) or node.lineno
        ):
            span = (node.lineno, getattr(node, "end_lineno", None) or node.lineno)
            if span[1] - span[0] < best[1] - best[0]:
                best = span
    return best


# ---------------------------------------------------------------------------------------
# Measurement 1: separately, the generate factor and the select factor
# ---------------------------------------------------------------------------------------

def missed_fixes(*, max_oracle_calls: int = 320, budget_s: float = 90.0) -> dict[str, Any]:
    from canonical.swe_kernel import container_swe_patch_solver_v1 as gen

    prov = json.loads((FIXTURES / "PROVENANCE.json").read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    for meta in prov["cases"]:
        case = str(meta["id"])
        t_case = time.perf_counter()
        tmp = pathlib.Path(tempfile.mkdtemp(prefix=f"ceiling_{case}_"))
        try:
            staged = _stage(case, meta, tmp)
            repo = staged["repo"]
            before = (repo / staged["source_path"]).read_text(encoding="utf-8", errors="replace")
            after = (FIXTURES / case / "after.py").read_text(encoding="utf-8", errors="replace")
            base = _oracle(repo, [staged["test_target"]])
            gt = _ground_truth_edit(before, after)
            row: dict[str, Any] = {
                "case": case,
                "baseline_status": base["status"],
                "baseline_failing": len(base.get("failed") or ()),
                "true_edit": {k: v for k, v in (gt or {}).items() if k != "after_text"},
            }
            if base["status"] != "RED" or gt is None:
                row["verdict"] = "UNMEASURABLE__BASELINE_NOT_RED_OR_NO_EDIT"
                rows.append(row)
                continue
            line = int(gt["before_line"])
            lo, hi = _enclosing_span(before, line)
            row["search_span"] = [lo, hi]
            # (a) GENERATE at the true line only: does the candidate set contain a fix?
            cands_at_line = gen._generate_python_candidates_at_site(
                before, line, "AssertionError", base.get("output") or ""
            )
            row["candidates_at_true_line"] = len(cands_at_line)
            row["exact_bytes_at_true_line"] = any(p == after for _d, p in cands_at_line)
            # (b) SELECT: bounded scan over the true function body, oracle decides.
            tried = 0
            first_green_at: int | None = None
            green_desc = ""
            stop = False
            for ln in range(lo, hi + 1):
                if stop:
                    break
                for desc, patched in gen._generate_python_candidates_at_site(
                    before, ln, "AssertionError", base.get("output") or ""
                ):
                    if patched == before:
                        continue
                    if tried >= max_oracle_calls or time.perf_counter() - t_case > budget_s:
                        stop = True
                        break
                    tried += 1
                    (repo / staged["source_path"]).write_text(patched, encoding="utf-8")
                    post = _oracle(repo, [staged["test_target"]])
                    (repo / staged["source_path"]).write_text(before, encoding="utf-8")
                    if post["status"] == "GREEN":
                        first_green_at, green_desc = tried, desc
                        stop = True
                        break
            row["oracle_calls"] = tried
            row["oracle_calls_to_first_green"] = first_green_at
            row["winning_operator"] = green_desc
            row["green_reachable_in_budget"] = first_green_at is not None
            row["verdict"] = (
                "GENERATE_AND_SELECT_OK" if first_green_at else
                "SELECT_FAILED__NO_GREEN_IN_BUDGET"
            )
            rows.append(row)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    measurable = [r for r in rows if r.get("verdict", "").startswith(("GENERATE", "SELECT"))]
    green = [r for r in measurable if r.get("green_reachable_in_budget")]
    return {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "factor": "P(generate | true locus) x P(select | candidate set)",
        "cases": rows,
        "summary": {
            "fixtures": len(rows),
            "measurable": len(measurable),
            "green_reachable_given_true_locus": len(green),
            "generate_factor": round(len(green) / len(measurable), 4) if measurable else None,
            "reading": (
                "This is an UPPER BOUND on the pass rate: it hands the generator the "
                "ground-truth edit line from the fixed commit. A real run must also bind "
                "that line from an issue, which is the factor this measurement removes."
            ),
            "not_run": NOT_RUN,
        },
    }


# ---------------------------------------------------------------------------------------
# Measurement 2: is a closed operator family enough for the edits that actually occur?
# ---------------------------------------------------------------------------------------

# Each entry is a CLASS of edit with a name, not a task. If a rule fires on one named
# task only it is listed here wrongly, and the census will show it.
_OPERATOR_FAMILIES: tuple[tuple[str, Any], ...] = (
    ("regex_anchor_to_end_of_string", lambda a, b: "$" in a and "\\Z" in b and a.replace("$", "\\Z") == b),
    ("regex_end_to_line_anchor", lambda a, b: "\\Z" in a and "$" in b and a.replace("\\Z", "$") == b),
    ("split_to_rightmost_split", lambda a, b: ".split(" in a and ".rsplit(" in b and a.replace(".split(", ".rsplit(") == b),
    ("rightmost_split_to_split", lambda a, b: ".rsplit(" in a and ".split(" in b and a.replace(".rsplit(", ".split(") == b),
    ("truthiness_to_explicit_none_test", lambda a, b: bool(re.search(r"if\s+[A-Za-z_][\w.]*\s*:", a)) and "is not None" in b),
    ("explicit_none_test_to_truthiness", lambda a, b: "is not None" in a and bool(re.search(r"if\s+[A-Za-z_][\w.]*\s*:", b))),
    ("equality_to_casefolded_equality", lambda a, b: ".lower()" in b and ".lower()" not in a and a.replace('"UTF-8"', '"utf-8"') == b),
    ("value_to_repr_in_message", lambda a, b: "!r" in b and "!r" not in a and a.replace("}", "!r}") == b),
    ("charclass_to_negated_shorthand", lambda a, b: "[^ \\t]+" in a and "\\S+" in b),
    ("membership_widened_by_literal", lambda a, b: "==" in a and " in {" in b),
    ("comparison_operator_flip", lambda a, b: re.sub(r"(<=|>=|==|!=|<|>)", "\x00", a) == re.sub(r"(<=|>=|==|!=|<|>)", "\x00", b) and a != b),
    ("whitespace_only_in_string_literal", lambda a, b: a.strip() != b.strip() and re.sub(r"\s+", "", a) == re.sub(r"\s+", "", b)),
    ("negation_removed", lambda a, b: " not " in a and " not " not in b and a.replace(" not ", " ") == b),
    ("call_reargumented_from_module_constant", lambda a, b: False),  # requires repo context: counted separately
)


def one_line_census() -> dict[str, Any]:
    data = json.loads(CORPUS.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    hunks: list[dict[str, Any]] = []
    families: dict[str, int] = {}
    for task in tasks:
        a = str(task["before"]).splitlines()
        b = str(task["after"]).splitlines()
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag == "equal":
                continue
            single = (i2 - i1) == 1 and (j2 - j1) == 1
            hits = []
            if single:
                old, new = a[i1].strip(), b[j1].strip()
                hits = [name for name, test in _OPERATOR_FAMILIES if _safe(test, old, new)]
                families.update({h: families.get(h, 0) + 1 for h in hits})
            hunks.append({
                "repo": task["repo"], "source": task["source"], "sha": str(task["sha"])[:12],
                "kind": tag, "single_line_replace": single, "families": hits,
            })
    single_hunks = [h for h in hunks if h["single_line_replace"]]
    covered = [h for h in single_hunks if h["families"]]
    multi = [h for h in hunks if h["kind"] == "replace" and not h["single_line_replace"]]
    return {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "factor": "share of real edits a closed operator family can express",
        "corpus": str(CORPUS.relative_to(REPO)),
        "corpus_digest": hashlib.sha256(CORPUS.read_bytes()).hexdigest()[:16],
        "tasks": len(tasks),
        "hunks": len(hunks),
        "single_line_replace_hunks": len(single_hunks),
        "expression_covered": len(covered),
        "expression_coverage": round(len(covered) / len(single_hunks), 4) if single_hunks else None,
        "multi_line_replace_hunks": len(multi),
        "family_hits": dict(sorted(families.items(), key=lambda kv: -kv[1])),
        "uncovered_examples": [
            {"repo": h["repo"], "source": h["source"], "sha": h["sha"]} for h in single_hunks if not h["families"]
        ][:20],
        "reading": (
            "Coverage is over single-line replacements, the easiest edit class. The corpus "
            "is 87 commits we chose from three repositories; these are shares of that corpus."
        ),
        "not_run": NOT_RUN,
    }


def _safe(test: Any, old: str, new: str) -> bool:
    try:
        return bool(test(old, new))
    except Exception:
        return False


# ---------------------------------------------------------------------------------------
# Measurement 3: what one oracle decision costs
# ---------------------------------------------------------------------------------------

def latency(*, repeats: int = 5) -> dict[str, Any]:
    from canonical.swe_kernel import stdlib_cow_test_runner_v1 as cow

    prov = json.loads((FIXTURES / "PROVENANCE.json").read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    for meta in prov["cases"]:
        case = str(meta["id"])
        if case not in ("bits_capacity", "unit_boundary"):
            continue  # the two more-itertools fixtures run an 11k-subtest suite: minutes, not ms
        tmp = pathlib.Path(tempfile.mkdtemp(prefix=f"lat_{case}_"))
        try:
            staged = _stage(case, meta, tmp)
            src = (staged["repo"] / staged["source_path"]).read_text(encoding="utf-8", errors="replace")
            samples = []
            for _ in range(repeats):
                t0 = time.perf_counter()
                cow.run_targets_cow_fork(staged["repo"], [staged["test_target"]], timeout_s=30)
                samples.append((time.perf_counter() - t0) * 1000.0)
            samples.sort()
            rows.append({
                "case": case,
                "median_ms": round(samples[len(samples) // 2], 2),
                "min_ms": round(samples[0], 2),
                "repeats": repeats,
            })
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    med = sorted(r["median_ms"] for r in rows)
    return {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "factor": "cost of one verified decision (overlay overlay verified by real tests)",
        "cases": rows,
        "median_of_medians_ms": round(med[len(med) // 2], 2) if med else None,
        "reading": (
            "These are 12-test suites. A 600-test suite costs ~8.5 s; an 11,000-subtest suite "
            "costs ~8 s to ~minutes. Any search whose width is not sized by this number is "
            "spending oracle calls it cannot afford."
        ),
    }


# ---------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------

def run(command: str, *, json_out: str | None = None) -> dict[str, Any]:
    if command == "missed-fixes":
        report = missed_fixes()
    elif command == "one-line-census":
        report = one_line_census()
    elif command == "latency":
        report = latency()
    elif command == "all":
        report = {
            "schema": SCHEMA, "authority": AUTHORITY,
            "missed_fixes": missed_fixes(),
            "one_line_census": one_line_census(),
            "latency": latency(),
            "not_run": NOT_RUN,
        }
    else:
        raise SystemExit(f"unknown command {command!r}")
    report["measured_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if json_out:
        pathlib.Path(json_out).write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("missed-fixes", "one-line-census", "latency", "all"))
    ap.add_argument("--json", dest="json_out", default=None)
    args = ap.parse_args(argv)
    report = run(args.command, json_out=args.json_out)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
