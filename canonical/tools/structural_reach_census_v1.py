"""PR-0 Read-Only Structural Reach Census (evaluator-only; zero solver training).

Measures UNCONDITIONAL structural reach and fresh verified outcomes on real,
unmodified distributions already on disk, under `memory_policy_scope(OFF)`:

  1. SWE: 393 upstream commits (`systematic_edit_corpus_v1.jsonl`) -- algebraic edit-class
     expressibility upper bound across non-test Python hunks + FRESH live end-to-end
     repair on the 4 upstream boltons/more-itertools fixtures (harness toy swapper vs
     Futamura vs Angelic whole-file vs Angelic neighbor-sliced + cascade), independently
     re-graded on a second pristine copy with test-hash tamper checks.
  2. GUI: 24 real MiniWoB DOM/multi-frame recordings -- current name+role grounding vs
     full observable-attribute DOM grounding, ambiguity refusals, subgoal horizon.
  3. NL/Math: summary-only vs AST-grounded doctest induction + leave-one-function-out
     unseen-function parsing + LaTeX/formal surface grounding gap on CAS classes.
  4. E-Stitch: real swe_kernel AST wall-time scaling + held-out macro reuse rate.

Gold diffs/patches from `systematic_edit_corpus_v1.jsonl` and `after.py` are read ONLY
by the evaluator's classifier/re-grader and are NEVER passed to any solver or learner.
External benchmarks (SWE-bench Pro V2, TB-4.1, OSWorld, ARC-AGI-3, HLE) remain UNMEASURED.
"""
from __future__ import annotations

import ast
import glob
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "canonical" / "tests" / "fixtures"
DEFAULT_OUT = ROOT / "canonical" / "evidence" / "PR0_STRUCTURAL_REACH_CENSUS_20261206_V1.json"

# Exact Clopper-Pearson lower bound via regularized incomplete beta (Lentz continued fraction).
def _betacf(a: float, b: float, x: float) -> float:
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-300:
        d = 1e-300
    d = 1.0 / d
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-300:
            d = 1e-300
        c = 1.0 + aa / c
        if abs(c) < 1e-300:
            c = 1e-300
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-300:
            d = 1e-300
        c = 1.0 + aa / c
        if abs(c) < 1e-300:
            c = 1e-300
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def _betai(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def cp_lower_bound(k: int, n: int, alpha: float = 0.05) -> float:
    """Exact one-sided (1 - alpha) Clopper-Pearson lower bound for k successes in n trials."""
    if n <= 0 or k <= 0:
        return 0.0
    if k == n:
        return round(alpha ** (1.0 / n), 6)
    lo, hi = 0.0, k / n
    for _ in range(60):
        mid = (lo + hi) / 2.0
        # P(X >= k | p = mid) = 1 - I_mid(k, n - k + 1) ... identity: P(X >= k) = I_mid(k, n-k+1)
        if _betai(k, n - k + 1, mid) < alpha:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2.0, 6)


# --------------------------------------------------------------------------- SWE diff classifier

#: Algebraic edit classes present in the actual operator vocabularies of on-disk engines:
#: - Futamura byte-span / Ochiai swaps: relop_boundary, arithmetic_binop
#: - causal_angelic_swe_engine_v1 + first_principles_mental_cegis_v1: boolean_logic,
#:   guard_insertion, exception_lattice, iterator_or_type_coercion, none_or_falsey_guard,
#:   attribute_or_subscript_access, literal_constant, single-site expression_resynthesis
#: - metamorphic_habitation_zipper_v1: regex_or_string_anchor, signature_or_callsite_contract,
#:   import_or_rename_propagation (multi-file relational hops)
LOCAL_SINGLE_SITE_CLASSES = frozenset({
    "relop_boundary",
    "arithmetic_binop",
    "boolean_logic",
    "guard_insertion",
    "exception_lattice",
    "iterator_or_type_coercion",
    "none_or_falsey_guard",
    "attribute_or_subscript_access",
    "literal_constant",
    "regex_or_string_anchor",
    "signature_or_callsite_contract",
    "import_or_rename_propagation",
    "expression_resynthesis",
})

_COERCION_NAMES = frozenset({"list", "tuple", "set", "frozenset", "dict", "str", "int", "float", "bool", "iter", "next", "copy"})
_STRING_METHODS = frozenset({"match", "fullmatch", "search", "sub", "strip", "lstrip", "rstrip", "split", "rsplit", "splitlines", "join", "replace", "format", "encode", "decode"})


def _parse_fragment(lines: Sequence[str]) -> list[ast.stmt] | None:
    if not lines:
        return []
    src = textwrap.dedent("\n".join(lines))
    try:
        return ast.parse(src).body
    except SyntaxError:
        # Diff hunks frequently slice an indented block header/continuation; try eval expression.
        if len(lines) == 1:
            try:
                expr = ast.parse(src.strip(), mode="eval")
                return [ast.Expr(value=expr.body)]
            except SyntaxError:
                return None
        return None


def _ast_skeleton(node: ast.AST) -> str:
    class _Strip(ast.NodeTransformer):
        def visit_Constant(self, n: ast.Constant) -> ast.AST:  # noqa: N802
            return ast.copy_location(ast.Constant(value=type(n.value).__name__), n)

        def visit_Name(self, n: ast.Name) -> ast.AST:  # noqa: N802
            return ast.copy_location(ast.Name(id="_", ctx=n.ctx), n)

        def visit_arg(self, n: ast.arg) -> ast.AST:  # noqa: N802
            return ast.copy_location(ast.arg(arg="_", annotation=None), n)

    import copy

    return ast.dump(_Strip().visit(copy.deepcopy(node)), include_attributes=False)


def classify_hunk(removed: Sequence[str], added: Sequence[str]) -> set[str]:
    """Classify a diff hunk into algebraic edit classes (conservative: multi-label allowed)."""
    rem_code = [l for l in removed if l.strip() and not l.lstrip().startswith("#")]
    add_code = [l for l in added if l.strip() and not l.lstrip().startswith("#")]
    if not rem_code and not add_code:
        return {"comment_or_whitespace_only"}
    labels: set[str] = set()
    r_stmts = _parse_fragment(rem_code)
    a_stmts = _parse_fragment(add_code)
    raw = "\n".join(rem_code) + "\n" + "\n".join(add_code)

    if any(isinstance(s, (ast.Import, ast.ImportFrom)) for s in (r_stmts or []) + (a_stmts or [])) or re.search(
        r"^\s*(?:from\s+\S+\s+import\b|import\s+\S+)", raw, re.M
    ):
        labels.add("import_or_rename_propagation")

    if r_stmts is not None and a_stmts is not None and len(r_stmts) == len(a_stmts) == 1:
        r_nodes = list(ast.walk(r_stmts[0]))
        a_nodes = list(ast.walk(a_stmts[0]))

        def _ops(nodes: Iterable[ast.AST], tp: type) -> list[str]:
            return sorted(type(n.op).__name__ if hasattr(n, "op") else type(n).__name__ for n in nodes if isinstance(n, tp))

        r_cmp = sorted(type(op).__name__ for n in r_nodes if isinstance(n, ast.Compare) for op in n.ops)
        a_cmp = sorted(type(op).__name__ for n in a_nodes if isinstance(n, ast.Compare) for op in n.ops)
        r_consts = [n.value for n in r_nodes if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))]
        a_consts = [n.value for n in a_nodes if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))]
        if r_cmp != a_cmp and (r_cmp or a_cmp):
            labels.add("relop_boundary")
        elif r_cmp and r_cmp == a_cmp and len(r_consts) == len(a_consts) == 1 and abs(r_consts[0] - a_consts[0]) == 1:
            labels.add("relop_boundary")

        if _ops(r_nodes, ast.BinOp) != _ops(a_nodes, ast.BinOp):
            labels.add("arithmetic_binop")
        if _ops(r_nodes, ast.BoolOp) != _ops(a_nodes, ast.BoolOp) or sum(isinstance(n, ast.Not) for n in r_nodes) != sum(
            isinstance(n, ast.Not) for n in a_nodes
        ):
            labels.add("boolean_logic")

        if any(isinstance(n, ast.ExceptHandler) or isinstance(n, ast.Raise) for n in r_nodes + a_nodes):
            labels.add("exception_lattice")
        if any(
            isinstance(n, ast.Call)
            and ((isinstance(n.func, ast.Name) and n.func.id in _COERCION_NAMES) or (isinstance(n.func, ast.Attribute) and n.func.attr == "copy"))
            for n in r_nodes + a_nodes
        ):
            labels.add("iterator_or_type_coercion")
        if any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _STRING_METHODS for n in r_nodes + a_nodes
        ) or re.search(r"(?:re\.|\\Z|\^\[|\$\")", raw):
            labels.add("regex_or_string_anchor")
        if ("None" in raw) and (r_cmp != a_cmp or len(r_nodes) != len(a_nodes)):
            labels.add("none_or_falsey_guard")
        if isinstance(r_stmts[0], ast.FunctionDef) or isinstance(a_stmts[0], ast.FunctionDef):
            labels.add("signature_or_callsite_contract")
        else:
            r_calls = [ast.dump(n) for n in r_nodes if isinstance(n, (ast.arguments, ast.keyword))]
            a_calls = [ast.dump(n) for n in a_nodes if isinstance(n, (ast.arguments, ast.keyword))]
            if r_calls != a_calls and (r_calls or a_calls):
                labels.add("signature_or_callsite_contract")
        if any(isinstance(n, (ast.Attribute, ast.Subscript)) for n in r_nodes + a_nodes) and (
            sum(isinstance(n, (ast.Attribute, ast.Subscript)) for n in r_nodes)
            != sum(isinstance(n, (ast.Attribute, ast.Subscript)) for n in a_nodes)
        ):
            labels.add("attribute_or_subscript_access")
        if not labels:
            if _ast_skeleton(r_stmts[0]) == _ast_skeleton(a_stmts[0]):
                labels.add("literal_constant")
            else:
                labels.add("expression_resynthesis")
    else:
        stmts = (r_stmts or []) + (a_stmts or [])
        if any(isinstance(s, ast.ExceptHandler) or isinstance(s, (ast.Raise, ast.Try)) for s in stmts) or re.search(
            r"^\s*(?:except\b|raise\b|try:)", raw, re.M
        ):
            labels.add("exception_lattice")
        a_guards = sum(isinstance(s, ast.If) for s in (a_stmts or []))
        r_guards = sum(isinstance(s, ast.If) for s in (r_stmts or []))
        if a_guards > r_guards or re.search(r"^\s*if\b.*:\s*(?:return\b|raise\b|continue\b|break\b)", "\n".join(add_code), re.M):
            labels.add("guard_insertion")
        if any(isinstance(s, (ast.FunctionDef, ast.ClassDef)) for s in stmts) and len(add_code) > len(rem_code) + 1:
            labels.add("multi_statement_algorithm_or_new_helper")
        if re.search(r"^\s*(?:async\s+def|class)\s+\w+", "\n".join(add_code), re.M):
            labels.add("multi_statement_algorithm_or_new_helper")
        if len(add_code) + len(rem_code) >= 4 and not labels:
            labels.add("multi_statement_algorithm_or_new_helper")
        if re.search(r"\bdef\s+\w+\s*\(", raw):
            labels.add("signature_or_callsite_contract")
        if re.search(r"(?:re\.|\.r?strip\(|\.r?split\(|\\.match\(|\\.fullmatch\()", raw):
            labels.add("regex_or_string_anchor")
        if re.search(r"is(?:\s+not)?\s+None", raw):
            labels.add("none_or_falsey_guard")
        if not labels:
            if r_stmts is None or a_stmts is None:
                labels.add("unparsed_multiline_structural_edit")
            else:
                labels.add("expression_resynthesis")

    if labels - {"comment_or_whitespace_only"}:
        labels.discard("comment_or_whitespace_only")
    # Multi-statement additions alongside local token edits still require statement-level synthesis
    # unless the sole structure is a single guard/except/def-signature line.
    structural_heavy = {"multi_statement_algorithm_or_new_helper", "unparsed_multiline_structural_edit"}
    if labels & structural_heavy:
        labels = (labels & structural_heavy) | {"import_or_rename_propagation"} if "import_or_rename_propagation" in labels else (labels & structural_heavy)
    return labels


def _parse_unified_diff(diff: str) -> tuple[list[str], list[tuple[str, list[str], list[str]]]]:
    files: list[str] = []
    hunks: list[tuple[str, list[str], list[str]]] = []
    cur_file = ""
    rem: list[str] = []
    add: list[str] = []
    in_hunk = False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            if in_hunk and (rem or add):
                hunks.append((cur_file, rem, add))
            rem, add, in_hunk = [], [], False
            m = re.match(r"diff --git a/(\S+) b/(\S+)", line)
            cur_file = m.group(2) if m else ""
            files.append(cur_file)
        elif line.startswith("@@ "):
            if in_hunk and (rem or add):
                hunks.append((cur_file, rem, add))
            rem, add, in_hunk = [], [], True
        elif in_hunk:
            if line.startswith("-") and not line.startswith("---"):
                rem.append(line[1:])
            elif line.startswith("+") and not line.startswith("+++"):
                add.append(line[1:])
    if in_hunk and (rem or add):
        hunks.append((cur_file, rem, add))
    return files, hunks


def swe_commit_census() -> dict[str, Any]:
    rows = [json.loads(l) for l in (FIXTURES / "systematic_edit_corpus_v1.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    def _is_test_path(p: str) -> bool:
        parts = Path(p).parts
        name = Path(p).name
        return "tests" in parts or "test" in parts or name.startswith("test_") or name.endswith("_test.py") or name in ("test.py", "tests.py", "conftest.py")

    all_files_changed = 0
    non_test_py_commits = 0
    multifile_non_test_py_commits = 0
    commit_kinds: Counter[str] = Counter()
    class_counts: Counter[str] = Counter()
    covered_hunks = 0
    total_hunks = 0
    comment_only_hunks = 0
    uncovered_examples: Counter[str] = Counter()
    per_repo: dict[str, dict[str, int]] = {}

    for row in rows:
        repo = str(row.get("repo", "?"))
        per_repo.setdefault(repo, {"commits": 0, "non_test_py_hunks": 0, "covered_hunks": 0})
        per_repo[repo]["commits"] += 1
        files, hunks = _parse_unified_diff(str(row.get("diff", "")))
        all_files_changed += len(files)
        code_files = [f for f in files if f.endswith(".py") and not _is_test_path(f)]
        if not code_files:
            commit_kinds["no_non_test_python_changes"] += 1
            continue
        non_test_py_commits += 1
        if len(code_files) > 1:
            multifile_non_test_py_commits += 1
        touched_hunk = False
        for f, rem, add in hunks:
            if f not in code_files:
                continue
            touched_hunk = True
            labels = classify_hunk(rem, add)
            for lb in labels:
                class_counts[lb] += 1
            if labels == {"comment_or_whitespace_only"}:
                comment_only_hunks += 1
                continue
            total_hunks += 1
            per_repo[repo]["non_test_py_hunks"] += 1
            ok = bool(labels) and labels <= LOCAL_SINGLE_SITE_CLASSES
            if ok:
                covered_hunks += 1
                per_repo[repo]["covered_hunks"] += 1
            else:
                for lb in sorted(labels - LOCAL_SINGLE_SITE_CLASSES):
                    uncovered_examples[f"{repo}:{lb}"] += 1
        if touched_hunk:
            commit_kinds["non_test_python_commit"] += 1

    p_expr = covered_hunks / total_hunks if total_hunks else 0.0
    return {
        "source": "canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl",
        "total_upstream_commits": len(rows),
        "total_changed_files_across_all_commits": all_files_changed,
        "non_test_python_commits": non_test_py_commits,
        "multifile_non_test_python_commits": multifile_non_test_py_commits,
        "non_test_python_hunks_all": total_hunks + comment_only_hunks,
        "comment_or_whitespace_only_hunks_excluded": comment_only_hunks,
        "non_test_python_executable_hunks": total_hunks,
        "hunks_inside_current_local_single_site_vocabulary": covered_hunks,
        "structural_expressibility_upper_bound": round(p_expr, 6),
        "cp95_lower_bound": cp_lower_bound(covered_hunks, total_hunks),
        "required_floor": 0.995,
        "floor_met": p_expr >= 0.995,
        "hunk_edit_class_counts": dict(class_counts.most_common()),
        "uncovered_by_repo_and_class": dict(uncovered_examples.most_common(15)),
        "per_repo": per_repo,
        "note": (
            "Expressibility upper bound ONLY: a hunk counts as inside vocabulary iff every algebraic edit class "
            "it needs is a single-site/local relational operator in on-disk engines. It is NOT a verified repair rate."
        ),
    }


# --------------------------------------------------------------------------- Fresh live upstream re-grade

_LIVE_WORKER = r'''
import json, sys, time, hashlib, subprocess
from pathlib import Path
from canonical.runtime.memory_policy_v1 import memory_policy_scope

root = Path(sys.argv[1]).resolve()
engine = sys.argv[2]
target = sys.argv[3]
target_rel = target.split("::", 1)[0]
test_file = root / target_rel
test_hash_before = hashlib.sha256(test_file.read_bytes()).hexdigest()
t0 = time.perf_counter()
patched_files = {}
status = None
with memory_policy_scope("OFF"):
    if engine == "futamura":
        from canonical.runtime.futamura_leapfrog_kernel_v1 import MultifileFutamuraRepoSolver
        res = MultifileFutamuraRepoSolver().solve(root, [target], apply_to_disk=True, timeout_s=25.0)
        status = "VERIFIED" if res.get("pass") else str(res.get("rung") or "UNSOLVED")
        if res.get("pass"):
            for rel in res.get("modified_files", []):
                patched_files[rel] = (root / rel).read_text(encoding="utf-8")
    elif engine in ("angelic_full", "angelic_sliced"):
        from canonical.runtime.causal_angelic_swe_engine_v1 import solve_repository
        res = solve_repository(repo_root=root, test_targets=[target], skill_store={}, learn_into_store=False, timeout_s=40)
        status = res.get("status")
        w = res.get("winner") or {}
        raw_patches = dict(w.get("patched_files") or {})
        if not raw_patches and w.get("file") and w.get("patched_source"):
            raw_patches = {str(w["file"]): str(w["patched_source"])}
        for k, v in raw_patches.items():
            kp = Path(k)
            if kp.is_absolute():
                try:
                    kp = kp.relative_to(root)
                except ValueError:
                    continue
            elif not (root / kp).exists():
                parts = kp.parts
                rel_found = None
                for i in range(1, len(parts)):
                    cand_rel = Path(*parts[i:])
                    if (root / cand_rel).exists():
                        rel_found = cand_rel
                        break
                if rel_found is None:
                    continue
                kp = rel_found
            patched_files[str(kp).replace("\\", "/")] = v
    else:
        raise ValueError(engine)
wall_s = round(time.perf_counter() - t0, 3)
test_hash_after = hashlib.sha256(test_file.read_bytes()).hexdigest()
print(json.dumps({
    "status": status,
    "wall_s": wall_s,
    "patched_files": patched_files,
    "test_file_untouched": test_hash_before == test_hash_after,
}))
'''


def _materialize_upstream_case(root: Path, case_dir: Path, source_path: str, test_path: str, stage: str = "before") -> None:
    pkg = root / source_path
    pkg.parent.mkdir(parents=True, exist_ok=True)
    pkg.write_bytes((case_dir / f"{stage}.py").read_bytes())
    if (case_dir / "recipes.py").exists():
        (case_dir / "recipes.py").read_bytes()
        (root / "more_itertools" / "recipes.py").write_bytes((case_dir / "recipes.py").read_bytes())
        (root / "more_itertools" / "__init__.py").write_bytes((case_dir / "init.py").read_bytes())
    else:
        (root / "boltons" / "__init__.py").write_text("", encoding="utf-8")
    tf = root / test_path
    tf.parent.mkdir(parents=True, exist_ok=True)
    tf.write_bytes((case_dir / "upstream_tests.txt").read_bytes())


def _pytest_selected(root: Path, test_path: str, selected: str) -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", test_path, "-k", selected],
        cwd=root,
        capture_output=True,
        timeout=45,
        env={**dict(__import__("os").environ), "PYTHONDONTWRITEBYTECODE": "1"},
    )
    return proc.returncode


def live_upstream_repair_census() -> dict[str, Any]:
    from canonical.runtime.memory_policy_v1 import memory_policy_scope
    from canonical.runtime.unified_zero_weight_core_v1 import run_harness_task, UnifiedZeroWeightCoreV1

    fix_root = FIXTURES / "historical_repair_projects_v1"
    cases = json.loads((fix_root / "PROVENANCE.json").read_text(encoding="utf-8"))["cases"]
    results: list[dict[str, Any]] = []
    totals: dict[str, dict[str, Any]] = {}

    for c in cases:
        cid = c["id"]
        cdir = fix_root / cid
        sp, tp, sel = c["source_path"], c["upstream_test_path"], c["selected_test"]
        row: dict[str, Any] = {"case": cid, "engines": {}}
        with tempfile.TemporaryDirectory(prefix="pr0_pre_") as td_pre:
            pre_root = Path(td_pre)
            _materialize_upstream_case(pre_root, cdir, sp, tp, "before")
            pre_rc = _pytest_selected(pre_root, tp, sel)
            _materialize_upstream_case(pre_root, cdir, sp, tp, "after")
            gold_rc = _pytest_selected(pre_root, tp, sel)
        row["fixture_pre_rc"] = pre_rc
        row["fixture_gold_after_rc"] = gold_rc
        if pre_rc == 0 or gold_rc != 0:
            row["fixture_valid"] = False
            results.append(row)
            continue
        row["fixture_valid"] = True

        # 1. Harness toy path (in-process, fast, clean-room OFF)
        before_src = (cdir / "before.py").read_text(encoding="utf-8")
        up_text = (cdir / "upstream_tests.txt").read_text(encoding="utf-8")
        # Extract the selected upstream test body verbatim (no hand-authored tests!)
        up_tree = ast.parse(up_text)
        selected_srcs: list[str] = []
        for node in up_tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == sel:
                selected_srcs.append(ast.get_source_segment(up_text, node) or "")
            elif isinstance(node, ast.ClassDef) and node.name == sel:
                for sub in node.body:
                    if isinstance(sub, ast.FunctionDef) and sub.name.startswith("test"):
                        seg = ast.get_source_segment(up_text, sub) or ""
                        seg = re.sub(r"\bself\.", "", seg)
                        selected_srcs.append(seg)
        toy_entry: dict[str, Any]
        if sel.startswith("test_") and selected_srcs:
            body_lines = textwrap.dedent(selected_srcs[0]).splitlines()[1:]
            test_body = textwrap.dedent("\n".join(body_lines))
            with memory_policy_scope("OFF"):
                out = run_harness_task(UnifiedZeroWeightCoreV1(), "swe", {"source": before_src, "test_cases": [test_body]})
            toy_entry = {"status": out.get("status"), "verified": out["verified"], "wall_s": round(out.get("elapsed_ms", 0) / 1000.0, 4)}
        else:
            toy_entry = {"status": "NOT_RUN_CLASS_SUITE_REQUIRES_PACKAGE", "verified": False, "wall_s": 0.0}
        row["engines"]["harness_toy_swapper"] = toy_entry

        # 2-4. Hidden engines in isolated subprocesses + pristine second-copy re-grade
        for eng, target in (
            ("futamura", tp),
            ("angelic_full", tp),
            ("angelic_sliced", f"{tp}::{sel}"),
        ):
            with tempfile.TemporaryDirectory(prefix="pr0_run_") as td_a, tempfile.TemporaryDirectory(prefix="pr0_regrade_") as td_b:
                ra, rb = Path(td_a), Path(td_b)
                _materialize_upstream_case(ra, cdir, sp, tp, "before")
                t0 = time.perf_counter()
                try:
                    proc = subprocess.run(
                        [sys.executable, "-c", _LIVE_WORKER, str(ra), eng, target],
                        cwd=ROOT,
                        capture_output=True,
                        text=True,
                        timeout=50,
                        env={**dict(__import__("os").environ), "PYTHONDONTWRITEBYTECODE": "1"},
                    )
                    timed_out = False
                except subprocess.TimeoutExpired:
                    proc = None
                    timed_out = True
                wall_cap = round(time.perf_counter() - t0, 3)
                if timed_out or proc is None:
                    row["engines"][eng] = {"status": "TIMEOUT_50S", "verified": False, "wall_s": wall_cap}
                    continue
                if proc.returncode != 0 or not proc.stdout.strip():
                    row["engines"][eng] = {
                        "status": "WORKER_ERROR",
                        "verified": False,
                        "wall_s": wall_cap,
                        "stderr_tail": proc.stderr[-300:],
                    }
                    continue
                data = json.loads(proc.stdout.strip().splitlines()[-1])
                # Pristine re-grade: fresh copy B gets ONLY non-test patched source files
                _materialize_upstream_case(rb, cdir, sp, tp, "before")
                test_written = False
                for rel, content in data["patched_files"].items():
                    if rel.replace("\\", "/") == tp.replace("\\", "/") or Path(rel).name.startswith("test_"):
                        test_written = True
                        continue
                    dst = rb / rel
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_text(content, encoding="utf-8")
                post_rc = _pytest_selected(rb, tp, sel) if data["patched_files"] and not test_written else None
                verified = bool(post_rc == 0 and data["test_file_untouched"] and not test_written)
                row["engines"][eng] = {
                    "status": data["status"],
                    "pristine_post_rc": post_rc,
                    "test_file_untouched": data["test_file_untouched"] and not test_written,
                    "verified": verified,
                    "wall_s": data["wall_s"],
                }

        # Cascade: Futamura first; fall back to neighbor-sliced Angelic only if Futamura did not verify.
        f_res = row["engines"]["futamura"]
        s_res = row["engines"]["angelic_sliced"]
        cascade_verified = bool(f_res["verified"] or s_res["verified"])
        cascade_wall = round(
            f_res["wall_s"] + (0.0 if f_res["verified"] else s_res["wall_s"]),
            3,
        )
        row["engines"]["cascade_futamura_then_sliced_angelic"] = {
            "verified": cascade_verified,
            "wall_s": cascade_wall,
        }
        results.append(row)

    for eng in ("harness_toy_swapper", "futamura", "angelic_full", "angelic_sliced", "cascade_futamura_then_sliced_angelic"):
        vals = [r["engines"][eng] for r in results if r.get("fixture_valid")]
        wins = sum(1 for v in vals if v["verified"])
        totals[eng] = {
            "verified": wins,
            "total": len(vals),
            "wall_s_sum": round(sum(v["wall_s"] for v in vals), 3),
            "cp95_lower_bound": cp_lower_bound(wins, len(vals)) if vals else 0.0,
        }
    return {
        "external_benchmarks_status": "UNMEASURED (requires locked external Docker/VM harnesses)",
        "cases": results,
        "totals": totals,
    }


# --------------------------------------------------------------------------- GUI grounding census


def _dom_to_a11y(elements: Sequence[dict[str, Any]], full_attributes: bool) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    for e in elements:
        if not e.get("can_click") and not e.get("can_type"):
            continue
        x, y, w, h = e.get("box", [0, 0, 0, 0])
        name_parts = [str(e.get("text") or "")]
        if full_attributes:
            name_parts.extend(
                str(e.get(k))
                for k in ("id", "classes", "colour", "value", "type", "full_text")
                if e.get(k) not in (None, "")
            )
        nodes.append({
            "id": str(e.get("id") or f"idx_{e.get('index')}"),
            "role": str(e.get("tag") or ""),
            "name": " ".join(name_parts),
            "bbox": [x, y, x + w, y + h],
        })
    return nodes


def _frames_of(rec: dict[str, Any]) -> list[dict[str, Any]]:
    if "elements" in rec:
        return [rec]
    return [rec[k] for k in ("observation", "after_opening_the_record", "after_choosing_the_control") if k in rec]


def gui_grounding_census() -> dict[str, Any]:
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedFutamuraAccelerationBridge as B

    d1 = json.loads((FIXTURES / "real_observations_20261116_v1.json").read_text(encoding="utf-8"))
    d2 = json.loads((FIXTURES / "real_observations_20261116_frames_v1.json").read_text(encoding="utf-8"))
    tasks = {**d1, **d2}
    cur_ok = 0
    attr_ok = 0
    per_task: dict[str, Any] = {}
    subgoal_counts: list[int] = []
    interactive_total = 0

    for name, rec in sorted(tasks.items()):
        utt = str(rec["utterance"])
        frames = _frames_of(rec)
        clauses = [c for c in re.split(r"\s+(?:and then|then|and)\s+|,", utt) if c.strip()]
        min_subgoals = max(len(frames), len(clauses))
        subgoal_counts.append(min_subgoals)
        interactive_total += sum(len(_dom_to_a11y(f["elements"], False)) for f in frames)

        g_cur = B.ground_ui_action(utt, _dom_to_a11y(frames[0]["elements"], False))
        g_attr = B.ground_ui_action(utt, _dom_to_a11y(frames[0]["elements"], True))
        cur_ok += g_cur is not None
        attr_ok += g_attr is not None
        per_task[name] = {
            "utterance": utt,
            "observed_frames": len(frames),
            "min_subgoals": min_subgoals,
            "current_name_role_grounded": g_cur is not None,
            "full_dom_attribute_grounded": g_attr is not None,
            "current_target": g_cur.get("node_id") if g_cur else None,
            "full_attr_target": g_attr.get("node_id") if g_attr else None,
        }

    n = len(tasks)
    return {
        "tasks": n,
        "total_interactive_elements_across_frames": interactive_total,
        "current_name_role_unambiguous_first_step": cur_ok,
        "full_dom_attribute_unambiguous_first_step": attr_ok,
        "current_grounding_reach": round(cur_ok / n, 6),
        "full_dom_attribute_grounding_reach": round(attr_ok / n, 6),
        "full_dom_cp95_lower_bound": cp_lower_bound(attr_ok, n),
        "max_min_subgoals": max(subgoal_counts),
        "subgoal_horizon_floor_le_20": max(subgoal_counts) <= 20,
        "required_grounding_floor": 0.995,
        "floor_met_first_step_grounding": (attr_ok / n) >= 0.995,
        "per_task": per_task,
        "note": "First-step unambiguous grounding on observable DOM attributes; full multi-step end-state verification requires live DOM execution.",
    }


# --------------------------------------------------------------------------- NL / Math grounding census


def nl_math_grounding_census() -> dict[str, Any]:
    from canonical.runtime.memory_policy_v1 import memory_policy_scope
    from canonical.runtime.unified_zero_weight_core_v1 import (
        BidirectionalSpecLearner,
        UnifiedZeroWeightCoreV1,
        extract_grounded_doctest_calls,
    )

    paths = sorted(glob.glob(str(FIXTURES / "retained_repair_projects_v1" / "*.py")))
    summaries_only = BidirectionalSpecLearner()
    by_fn: dict[str, tuple[int, list[str]]] = {}
    summary_count = 0
    for p in paths:
        tree = ast.parse(Path(p).read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            doc = ast.get_docstring(node) or ""
            if not doc.strip():
                continue
            fl = doc.strip().splitlines()[0].strip()
            if len(fl.split()) >= 3:
                summaries_only.learn(fl, ("FuncRef", node.name, len(node.args.args)))
                summary_count += 1
            calls = extract_grounded_doctest_calls(doc, node.name)
            if calls:
                by_fn[node.name] = (len(node.args.args), calls)

    summary_rules = len(summaries_only.rules) + len(summaries_only.varlen_rules)

    with memory_policy_scope("OFF"):
        core = UnifiedZeroWeightCoreV1()
        t0 = time.perf_counter()
        stats = core.bootstrap_from_python_docstrings(paths)
        boot_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # Leave-one-function-out: hold out ALL examples of function f; train on all other functions;
    # parse f's doctest call with a fresh unseen numeric argument when one exists.
    loo_hits = 0
    loo_total = 0
    for fn, (arity, calls) in sorted(by_fn.items()):
        learner = BidirectionalSpecLearner()
        for other, (o_arity, o_calls) in by_fn.items():
            if other != fn:
                for c in o_calls:
                    learner.learn(c, ("FuncRef", other, o_arity))
        for call in calls[:1]:
            m = re.search(r"\b(\d+)\b", call)
            probe = call[: m.start(1)] + str(int(m.group(1)) + 1000) + call[m.end(1):] if m else call
            loo_total += 1
            if learner.parse(probe) == ("FuncRef", fn, arity):
                loo_hits += 1

    # Math surface grounding: same underlying formal objects in regex-matched English vs standard LaTeX
    math_surface_probes = [
        ("English-matched", r"Find the derivative of 3x^3 - 2x^2 + 5x - 7"),
        ("LaTeX", r"Find $\frac{d}{dx}\left(3x^{3} - 2x^{2} + 5x - 7\right)$"),
        ("English-matched", r"integrate 3x^2 + 2x from 0 to 2"),
        ("LaTeX", r"Evaluate $\int_{0}^{2} (3x^{2} + 2x)\,dx$"),
        ("English-matched", r"Find x such that x ≡ 5 (mod 11) and x ≡ 6 (mod 13)"),
        ("LaTeX", r"Solve $x \equiv 5 \pmod{11},\ x \equiv 6 \pmod{13}$"),
        ("English-matched", r"determinant of [[2, 1], [3, 4]]"),
        ("LaTeX", r"Compute $\det \begin{pmatrix} 2 & 1 \\ 3 & 4 \end{pmatrix}$"),
    ]
    by_style: dict[str, dict[str, int]] = {}
    with memory_policy_scope("OFF"):
        mcore = UnifiedZeroWeightCoreV1()
        for style, probe in math_surface_probes:
            by_style.setdefault(style, {"answered": 0, "total": 0})
            by_style[style]["total"] += 1
            if mcore.solve_math(probe) is not None:
                by_style[style]["answered"] += 1

    return {
        "retained_functions": sum(
            1
            for p in paths
            for n in ast.parse(Path(p).read_text(encoding="utf-8")).body
            if isinstance(n, ast.FunctionDef)
        ),
        "summary_pairs": summary_count,
        "summary_only_rules_induced": summary_rules,
        "bootstrap_with_grounded_doctests": {**stats, "wall_ms": boot_ms},
        "leave_one_function_out_unseen_name_parse": {
            "hits": loo_hits,
            "total": loo_total,
            "reach": round(loo_hits / loo_total, 6) if loo_total else 0.0,
            "cp95_lower_bound": cp_lower_bound(loo_hits, loo_total),
        },
        "math_formal_surface_grounding": by_style,
        "required_grounding_floor": 0.98,
        "latex_grounding_floor_met": (by_style["LaTeX"]["answered"] / by_style["LaTeX"]["total"]) >= 0.98,
    }


# --------------------------------------------------------------------------- E-Stitch baseline census


def estitch_baseline_census() -> dict[str, Any]:
    from canonical.runtime.memory_policy_v1 import memory_policy_scope
    from canonical.runtime.unified_zero_weight_core_v1 import (
        estitch_compress_corpus,
        iter_subterms,
        match_pattern,
        python_ast_to_term,
    )

    funcs: list[Any] = []
    for fp in sorted(glob.glob(str(ROOT / "canonical" / "swe_kernel" / "*.py"))):
        for node in ast.walk(ast.parse(Path(fp).read_text(encoding="utf-8"))):
            if isinstance(node, ast.FunctionDef):
                funcs.append(python_ast_to_term(node))

    scaling: list[dict[str, Any]] = []
    with memory_policy_scope("OFF"):
        for k in (5, 15, 40):
            t0 = time.perf_counter()
            _, rep = estitch_compress_corpus(funcs[:k])
            wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            scaling.append({
                "functions": k,
                "wall_ms": wall_ms,
                "train_depth_collapse_k": rep.depth_collapse_k,
                "node_compression_ratio": rep.node_compression_ratio,
                "macros_learned": len(rep.macros_learned),
            })

        train = funcs[:20]
        heldout = funcs[20:40]
        _, rep20 = estitch_compress_corpus(train, max_macros=16)
        heldout_subterms = {sub for root in heldout for sub in iter_subterms(root, min_size=3)}
        reused_macros = 0
        for m in rep20.macros_learned:
            if any(match_pattern(m.pattern, sub) is not None for sub in heldout_subterms):
                reused_macros += 1

    # Bounded subprocess probe at N=100 so census never hangs on the O(N^2) blowup.
    probe_code = (
        "import ast, glob, time\n"
        "from pathlib import Path\n"
        "from canonical.runtime.unified_zero_weight_core_v1 import python_ast_to_term, estitch_compress_corpus\n"
        "funcs = [python_ast_to_term(n) for fp in sorted(glob.glob('canonical/swe_kernel/*.py')) "
        "for n in ast.walk(ast.parse(Path(fp).read_text())) if isinstance(n, ast.FunctionDef)]\n"
        "t0 = time.perf_counter()\n"
        "_, rep = estitch_compress_corpus(funcs[:100])\n"
        "print(round((time.perf_counter() - t0) * 1000.0, 2))\n"
    )
    try:
        p100 = subprocess.run(
            [sys.executable, "-c", probe_code],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=15,
            env={**dict(__import__("os").environ), "PYTHONDONTWRITEBYTECODE": "1"},
        )
        n100: dict[str, Any] = {"functions": 100, "completed_within_15s": p100.returncode == 0, "wall_ms": float(p100.stdout.strip()) if p100.returncode == 0 and p100.stdout.strip() else None}
    except subprocess.TimeoutExpired:
        n100 = {"functions": 100, "completed_within_15s": False, "wall_ms_lower_bound": 15000}

    macros_n = len(rep20.macros_learned)
    return {
        "total_swe_kernel_functions": len(funcs),
        "scaling": scaling + [n100],
        "heldout_macro_reuse": {
            "trained_on": 20,
            "evaluated_on_unseen": 20,
            "macros_learned": macros_n,
            "macros_matching_any_heldout_subterm": reused_macros,
            "heldout_macro_reuse_rate": round(reused_macros / macros_n, 6) if macros_n else 0.0,
        },
        "required_speed_floor": "1000 real functions in < 1000 ms AND >= 10x held-out search-eval reduction",
        "floor_met": False,
    }


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="PR-0 read-only structural reach census (OFF memory policy)")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--skip-live-swe", action="store_true", help="Skip subprocess live upstream repairs (fast structural-only run)")
    args = ap.parse_args(argv)

    t0 = time.perf_counter()
    # Verify zero tracked-file drift across the entire census.
    dirty_before = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    tracked_state = [
        ROOT / "canonical" / "astra_runtime" / "state" / "futamura_rung0_laws_v1.json",
        ROOT / "canonical" / "astra_runtime" / "state" / "CONCEPT_LIBRARY_V1.json",
    ]
    hashes_before = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in tracked_state if p.exists()}

    report: dict[str, Any] = {
        "schema": "BRAIN_PR0_STRUCTURAL_REACH_CENSUS_V1",
        "authority": "NONE__PRODUCER_READ_ONLY_SANDBOX_MEASUREMENT",
        "memory_policy": "OFF (cold zero-memory)",
        "head_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip(),
        "external_benchmarks_status": "UNMEASURED (SWE-bench Pro V2, Terminal-Bench 4.1, OSWorld 2.0/Verified, ARC-AGI-3, HLE)",
    }
    print("[census] SWE 393-commit structural edit-class census...", flush=True)
    report["swe_structural"] = swe_commit_census()
    if not args.skip_live_swe:
        print("[census] Fresh live upstream repair + pristine re-grade (4 fixtures x 3 engines)...", flush=True)
        report["swe_live_upstream"] = live_upstream_repair_census()
    print("[census] GUI 24 real DOM/frame recordings...", flush=True)
    report["gui_grounding"] = gui_grounding_census()
    print("[census] NL / grounded doctest LOO / math LaTeX surface...", flush=True)
    report["nl_math_grounding"] = nl_math_grounding_census()
    print("[census] E-Stitch scaling + held-out macro reuse...", flush=True)
    report["estitch_baseline"] = estitch_baseline_census()

    hashes_after = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in tracked_state if p.exists()}
    dirty_after = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    report["clean_room_audit"] = {
        "tracked_state_hashes_unchanged": hashes_before == hashes_after,
        "git_porcelain_unchanged": dirty_before == dirty_after,
        "tracked_state_sha256": hashes_after,
    }
    report["wall_s"] = round(time.perf_counter() - t0, 3)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = {
        "wall_s": report["wall_s"],
        "clean_room_audit": report["clean_room_audit"],
        "swe_structural_upper_bound": report["swe_structural"]["structural_expressibility_upper_bound"],
        "swe_live_totals": report.get("swe_live_upstream", {}).get("totals"),
        "gui_current_vs_full_dom": [
            report["gui_grounding"]["current_grounding_reach"],
            report["gui_grounding"]["full_dom_attribute_grounding_reach"],
        ],
        "nl_loo_unseen_fn": report["nl_math_grounding"]["leave_one_function_out_unseen_name_parse"],
        "math_surface": report["nl_math_grounding"]["math_formal_surface_grounding"],
        "estitch_scaling": report["estitch_baseline"]["scaling"],
        "heldout_macro_reuse": report["estitch_baseline"]["heldout_macro_reuse"],
        "out": str(out_path),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
