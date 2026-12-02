#!/usr/bin/env python3
"""Measure real capability on unmodified public distributions, as a chain, never as a template score.

The gate exists because a conditional score is not a score.  For every task it records three
factors and multiplies them:

    P(pass) = C * R * S
      C  contract   the task text alone yields a machine-checkable contract
      R  reach      a candidate that satisfies that contract is found inside the budget
      S  sound      that candidate also satisfies the checks the solver never saw

A solver is handed only the fields a real user would have.  Gold solutions are never loaded into
the solver's namespace; the loader drops them and records the file digest so the claim is auditable.

Arms
  unified   the shipped router (brain_unified_model_v1.UnifiedModel.solve, mode AUTO)
  pbe       the existing observational-equivalence synthesizer, from examples only
  repair    the existing angelic-execution + OE repair engine, with the project's own test

Usage
  python3 canonical/tools/real_distribution_gate_v1.py --arms unified,pbe,repair --receipt OUT.json
"""
from __future__ import annotations

import argparse
import ast
import difflib
import gzip
import hashlib
import json
import math
import os
import pathlib
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any, Callable, Iterable, Sequence

ROOT = pathlib.Path(__file__).resolve().parents[2]
BENCH = ROOT / ".benchmarks"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HUMANEVAL = BENCH / "human-eval-master" / "data" / "HumanEval.jsonl.gz"
MBPP = BENCH / "mbpp.jsonl"
QUIXBUGS = BENCH / "QuixBugs-master"


# ----------------------------------------------------------------------------- statistics
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1.0 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - h) / d), min(1.0, (c + h) / d))


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ----------------------------------------------------------------------------- contracts
def _literal(node: ast.AST) -> tuple[bool, Any]:
    try:
        return True, ast.literal_eval(node)
    except Exception:
        return False, None


def doctest_examples(prompt: str, entry: str) -> list[tuple[tuple[Any, ...], Any]]:
    """`>>> entry(args)` followed by a one-line literal result."""
    out: list[tuple[tuple[Any, ...], Any]] = []
    lines = prompt.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if not (s.startswith(">>>") and entry + "(" in s):
            continue
        call = s[3:].strip()
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j >= len(lines):
            continue
        expected = lines[j].strip()
        if expected.startswith(">>>"):
            continue
        try:
            node = ast.parse(call, mode="eval").body
        except SyntaxError:
            continue
        if not isinstance(node, ast.Call) or any(isinstance(a, ast.Starred) for a in node.args):
            continue
        args: list[Any] = []
        for a in node.args:
            ok, v = _literal(a)
            if not ok:
                break
            args.append(v)
        else:
            try:
                expected_node = ast.parse(expected, mode="eval").body
            except SyntaxError:
                continue  # a multi-line expected value is not a one-line contract
            ok, want = _literal(expected_node)
            if ok:
                out.append((tuple(args), want))
    return out


def assert_examples(asserts: Sequence[str], entry: str) -> list[tuple[tuple[Any, ...], Any]]:
    """`assert entry(args) == expected` -> (args, expected)."""
    out: list[tuple[tuple[Any, ...], Any]] = []
    for src in asserts:
        try:
            node = ast.parse(src.strip(), mode="exec").body[0]
        except Exception:
            continue
        if not isinstance(node, ast.Assert):
            continue
        test = node.test
        if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq)):
            continue
        left, right = test.left, test.comparators[0]
        if not (isinstance(left, ast.Call) and isinstance(left.func, ast.Name) and left.func.id == entry):
            left, right = right, left
        if not (isinstance(left, ast.Call) and isinstance(left.func, ast.Name) and left.func.id == entry):
            continue
        if any(isinstance(a, ast.Starred) for a in left.args):
            continue
        args: list[Any] = []
        for a in left.args:
            ok, v = _literal(a)
            if not ok:
                break
            args.append(v)
        else:
            ok, want = _literal(right)
            if ok:
                out.append((tuple(args), want))
    return out


def params_of(prompt: str, entry: str) -> list[str] | None:
    try:
        tree = ast.parse(prompt + "\n    pass\n")
    except SyntaxError:
        return None
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == entry:
            return [a.arg for a in n.args.args]
    return None


# ----------------------------------------------------------------------------- sandboxed check
def run_python(source: str, timeout_s: float = 10.0) -> tuple[bool, str]:
    """Execute a self-contained snippet in a fresh interpreter; never inherits our imports."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    try:
        p = subprocess.run([sys.executable, "-c", source], capture_output=True, text=True,
                           timeout=timeout_s, env=env, cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    return p.returncode == 0, (p.stdout + p.stderr)[-400:]


def check_examples(code: str, entry: str, examples: Sequence[tuple[tuple[Any, ...], Any]],
                   timeout_s: float = 10.0) -> tuple[bool, str]:
    payload = repr([[list(a), w] for a, w in examples])
    src = (
        code
        + "\nimport ast,sys\n"
        + f"_rows=ast.literal_eval({payload!r})\n"
        + f"_f={entry}\n"
        + "for _a,_w in _rows:\n"
        + "    _g=_f(*_a)\n"
        + "    if _g!=_w or type(_g) is not type(_w):\n"
        + "        print('MISMATCH',repr(_a),repr(_g),repr(_w)); sys.exit(1)\n"
        + "print('OK')\n"
    )
    ok, out = run_python(src, timeout_s)
    return ok and "OK" in out, out


def check_hidden(code: str, entry: str, test_src: str, timeout_s: float = 15.0) -> tuple[bool, str]:
    src = code + "\n" + test_src + f"\ncheck({entry})\nprint('OK')\n"
    ok, out = run_python(src, timeout_s)
    return ok and "OK" in out, out


def check_asserts(code: str, asserts: Sequence[str], setup: str = "",
                  timeout_s: float = 15.0) -> tuple[bool, str]:
    """Score against bare `assert` statements (MBPP's own form), not a check() wrapper."""
    src = code + "\n" + setup + "\n" + "\n".join(asserts) + "\nprint('OK')\n"
    ok, out = run_python(src, timeout_s)
    return ok and "OK" in out, out


# ----------------------------------------------------------------------------- arms
def arm_unified(limit: int = 5) -> dict[str, Any]:
    """The shipped router, exactly as a caller would use it."""
    from canonical.runtime import brain_unified_model_v1 as U

    model = U.UnifiedModel(U.load_model())
    goals = [
        "Create a Python function that adds two numbers",
        "What is 17 multiplied by 23?",
        "Write a python function flatten_dict that flattens a nested dictionary with dotted keys",
        "Fix the failing test in this repository",
        "What is the capital of France?",
    ][:limit]
    rows = []
    for g in goals:
        t0 = time.time()
        r = model.solve(g)
        rows.append({"goal": g, "status": r.get("status"), "reason": str(r.get("reason"))[:160],
                     "pass": bool(r.get("pass")), "seconds": round(time.time() - t0, 4)})
    k = sum(1 for r in rows if r["pass"])
    return {"n": len(rows), "pass": k, "ci95": wilson(k, len(rows)), "rows": rows,
            "note": "the router's own verdict; FAIL_CLOSED means it refused to try"}


def arm_humaneval_pbe(limit: int | None = None) -> dict[str, Any]:
    from canonical.runtime.swe_observational_program_synthesizer_v1 import synthesize_python_function_body

    rows = [json.loads(l) for l in gzip.open(HUMANEVAL, "rt")]
    if limit:
        rows = rows[:limit]
    C = R = S = 0
    times: list[float] = []
    detail = []
    for r in rows:
        entry, prompt = r["entry_point"], r["prompt"]
        ex = doctest_examples(prompt, entry)
        params = params_of(prompt, entry)
        if not ex or not params:
            detail.append({"task": r["task_id"], "stage": "NO_CONTRACT"})
            continue
        C += 1
        t0 = time.time()
        try:
            body = synthesize_python_function_body(params, ex, max_weight=4, max_bank_size=900)
        except Exception as e:  # the engine is allowed to fail; the gate records it
            body = None
            detail.append({"task": r["task_id"], "stage": "ENGINE_ERROR", "error": type(e).__name__})
        dt = time.time() - t0
        times.append(dt)
        if not body:
            detail.append({"task": r["task_id"], "stage": "NO_BODY", "seconds": round(dt, 3)})
            continue
        code = prompt + "\n" + "\n".join(("    " + l if l.strip() else l) for l in body.splitlines()) + "\n"
        ok_ex, _ = check_examples(code, entry, ex)
        if not ok_ex:
            detail.append({"task": r["task_id"], "stage": "BODY_DOES_NOT_MEET_CONTRACT"})
            continue
        R += 1
        ok_hidden, out = check_hidden(code, entry, r["test"])
        if ok_hidden:
            S += 1
        detail.append({"task": r["task_id"], "stage": "PASS" if ok_hidden else "UNSOUND",
                       "examples": len(ex), "seconds": round(dt, 3), "body": body[:160]})
    n = len(rows)
    return {"n": n, "C": C, "R": R, "S": S, "pass": S, "ci95": wilson(S, n),
            "C_rate": C / n, "R_given_C": R / C if C else 0.0, "S_given_R": S / R if R else 0.0,
            "median_s": statistics.median(times) if times else None,
            "total_s": round(sum(times), 2), "detail": detail}


def arm_mbpp_pbe(limit: int | None = None) -> dict[str, Any]:
    """Two asserts are the contract; the third is held out and is the only thing scored."""
    from canonical.runtime.swe_observational_program_synthesizer_v1 import synthesize_python_function_body

    rows = [json.loads(l) for l in MBPP.read_text().splitlines() if l.strip()]
    if limit:
        rows = rows[:limit]
    C = R = S = 0
    times: list[float] = []
    for r in rows:
        asserts = list(r.get("test_list") or [])
        if len(asserts) < 3:
            continue
        try:
            entry = ast.parse(asserts[0]).body[0].test.left.func.id  # type: ignore[attr-defined]
        except Exception:
            continue
        public, held = asserts[:2], asserts[2:]
        ex = assert_examples(public, entry)
        if len(ex) < 2:
            continue
        # signature is the contract's own shape: the parameter names are not in MBPP text, so the
        # gate uses positional names.  A real caller would get them from the task; this is the
        # honest lower bound and it is recorded as such.
        params = [f"a{i}" for i in range(len(ex[0][0]))]
        C += 1
        t0 = time.time()
        try:
            body = synthesize_python_function_body(params, ex, max_weight=4, max_bank_size=900)
        except Exception:
            body = None
        dt = time.time() - t0
        times.append(dt)
        if not body:
            continue
        code = f"def {entry}({', '.join(params)}):\n" + "\n".join(
            "    " + l if l.strip() else l for l in body.splitlines()) + "\n"
        ok_ex, _ = check_examples(code, entry, ex)
        if not ok_ex:
            continue
        R += 1
        setup = r.get("test_setup_code") or ""
        ok_hidden, _ = check_asserts(code, held, setup)
        if ok_hidden:
            S += 1
    n = len(rows)
    return {"n": n, "C": C, "R": R, "S": S, "pass": S, "ci95": wilson(S, n),
            "C_rate": C / n, "R_given_C": R / C if C else 0.0, "S_given_R": S / R if R else 0.0,
            "median_s": statistics.median(times) if times else None,
            "total_s": round(sum(times), 2),
            "note": "scored ONLY on the held-out third assert; positional parameter names"}


def arm_quixbugs_repair(limit: int | None = None, timeout_s: int = 90) -> dict[str, Any]:
    from canonical.swe_kernel.angelic_oe_synthesizer_v1 import repair_file_angelic_oe

    names = [p.stem[5:] for p in sorted((QUIXBUGS / "python_testcases").glob("test_*.py"))]
    if limit:
        names = names[:limit]
    k = indep = 0
    times: list[float] = []
    detail = []
    for n in names:
        root = pathlib.Path(tempfile.mkdtemp(prefix="qb_"))
        try:
            for d in ("python_programs", "python_testcases", "json_testcases"):
                shutil.copytree(QUIXBUGS / d, root / d)
            for f in ("load_testdata.py", "conftest.py", "node.py"):
                if (QUIXBUGS / f).exists():
                    shutil.copy(QUIXBUGS / f, root / f)
            t0 = time.time()
            patched = None
            try:
                res = repair_file_angelic_oe(str(root), f"python_programs/{n}.py",
                                              f"python_testcases/test_{n}.py",
                                              failing_nodeid=None, timeout_s=timeout_s,
                                              verify_with_sentinel=True)
                patched = res.get("patched_source") if res.get("repaired") else None
            except Exception as e:
                detail.append({"name": n, "stage": "ENGINE_ERROR", "error": type(e).__name__})
            dt = time.time() - t0
            times.append(dt)
            ok_indep = None
            diff_lines = None
            if patched:
                k += 1
                orig = (QUIXBUGS / "python_programs" / f"{n}.py").read_text()
                diff_lines = sum(1 for l in difflib.unified_diff(orig.splitlines(), patched.splitlines(),
                                                                lineterm="")
                                 if l.startswith(("+", "-")) and not l.startswith(("+++", "---")))
                (root / "python_programs" / f"{n}.py").write_text(patched)
                env = {kk: v for kk, v in os.environ.items() if kk != "PYTHONPATH"}
                p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x",
                                    f"python_testcases/test_{n}.py"],
                                   cwd=str(root), capture_output=True, text=True, timeout=180, env=env)
                ok_indep = p.returncode == 0
                indep += 1 if ok_indep else 0
            detail.append({"name": n, "repaired": bool(patched), "independent_pytest": ok_indep,
                           "seconds": round(dt, 2), "diff_lines": diff_lines})
        finally:
            shutil.rmtree(root, ignore_errors=True)
    n = len(names)
    return {"n": n, "pass": k, "independent": indep, "ci95": wilson(k, n),
            "median_s": statistics.median(times) if times else None,
            "total_s": round(sum(times), 2), "detail": detail,
            "note": "oracle = the project's own test file; independent = official pytest re-run in a "
                    "clean directory with the repository not importable"}


def arm_loop(limit: int = 5) -> dict[str, Any]:
    """The one loop, on the same trivial goals the router refuses, plus the learned path."""
    from canonical.runtime.one_loop_v1 import solve

    goals = [
        ("What is 17 multiplied by 23?", lambda r: r.get("answer") == 391),
        ("Create a Python function that adds two numbers", lambda r: False),
        ("Write a python function flatten_dict that flattens a nested dictionary with dotted keys",
         lambda r: False),
        ("Fix the failing test in this repository", lambda r: False),
        ("What is the capital of France?", lambda r: False),
    ][:limit]
    rows = []
    for g, ok_fn in goals:
        t0 = time.time()
        r = solve(g)
        rows.append({"goal": g, "family": r.get("family"), "status": r.get("status"),
                     "reason": str(r.get("reason") or r.get("missing_contract"))[:120],
                     "pass": bool(ok_fn(r)), "seconds": round(time.time() - t0, 4)})
    # the learned path: one real repair, asked twice
    n = "bitcount"
    root = pathlib.Path(tempfile.mkdtemp(prefix="qb_loop_"))
    for d in ("python_programs", "python_testcases", "json_testcases"):
        shutil.copytree(QUIXBUGS / d, root / d)
    for f in ("load_testdata.py", "conftest.py", "node.py"):
        if (QUIXBUGS / f).exists():
            shutil.copy(QUIXBUGS / f, root / f)
    t0 = time.time()
    first = solve("repair", repo_root=str(root), target=f"python_programs/{n}.py",
                  test=f"python_testcases/test_{n}.py", timeout_s=90)
    t_first = time.time() - t0
    t0 = time.time()
    second = solve("repair", repo_root=str(root), target=f"python_programs/{n}.py",
                   test=f"python_testcases/test_{n}.py", timeout_s=90)
    t_second = time.time() - t0
    shutil.rmtree(root, ignore_errors=True)
    k = sum(1 for r in rows if r["pass"])
    return {"n": len(rows), "pass": k, "ci95": wilson(k, len(rows)), "rows": rows,
            "learned_path": {"task": f"quixbugs/{n}", "first_seconds": round(t_first, 3),
                             "second_seconds": round(t_second, 5), "second_source": second.get("source"),
                             "speedup_x": round(t_first / max(t_second, 1e-9), 1),
                             "first_status": first.get("status")},
            "note": "a refusal is counted as a failure, not as a pass"}


def arm_soundness_vs_examples() -> dict[str, Any]:
    """Does a bigger contract buy soundness?  k examples are the contract; hidden tests score."""
    from canonical.runtime.swe_observational_program_synthesizer_v1 import synthesize_python_function_body

    rows = [json.loads(l) for l in gzip.open(HUMANEVAL, "rt")]
    curve = {}
    for k in (1, 2, 3):
        n = R = S = 0
        for r in rows:
            ex = doctest_examples(r["prompt"], r["entry_point"])
            params = params_of(r["prompt"], r["entry_point"])
            if len(ex) < k or not params:
                continue
            n += 1
            try:
                body = synthesize_python_function_body(params, ex[:k], max_weight=4, max_bank_size=900)
            except Exception:
                body = None
            if not body:
                continue
            code = r["prompt"] + "\n" + "\n".join(("    " + l if l.strip() else l)
                                                  for l in body.splitlines()) + "\n"
            if not check_examples(code, r["entry_point"], ex[:k])[0]:
                continue
            R += 1
            S += 1 if check_hidden(code, r["entry_point"], r["test"])[0] else 0
        curve[str(k)] = {"tasks": n, "R": R, "S": S, "S_given_R": S / R if R else 0.0,
                         "pass_rate": S / n if n else 0.0, "ci95": wilson(S, n)}
    return {"n": len(rows), "pass": curve["1"]["S"], "ci95": curve["1"]["ci95"], "curve": curve}


# ----------------------------------------------------------------------------- main
def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arms", default="unified,loop,pbe,repair")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--receipt", default="")
    args = ap.parse_args(argv)
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    limit = args.limit or None

    provenance = {
        "humaneval": {"path": str(HUMANEVAL.relative_to(ROOT)), "sha256": sha256_file(HUMANEVAL),
                      "source": "github.com/openai/human-eval", "gold_field_dropped": "canonical_solution"},
        "mbpp": {"path": str(MBPP.relative_to(ROOT)), "sha256": sha256_file(MBPP),
                 "source": "github.com/google-research/google-research/mbpp/mbpp.jsonl",
                 "gold_field_dropped": "code"},
        "quixbugs": {"path": str(QUIXBUGS.relative_to(ROOT)),
                     "source": "github.com/jkoppel/QuixBugs",
                     "gold_excluded": "correct_python_programs is never copied into the task root"},
    }
    out: dict[str, Any] = {
        "schema": "BRAIN_REAL_DISTRIBUTION_GATE_V1",
        "authority": "NONE__PRODUCER_RUN_SANDBOX_MEASUREMENT",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "python": sys.version.split()[0],
        "provenance": provenance,
        "arms": {},
    }
    if "unified" in arms:
        out["arms"]["unified_router_trivial5"] = arm_unified(limit or 5)
    if "loop" in arms:
        out["arms"]["one_loop_trivial5"] = arm_loop(limit or 5)
        out["arms"]["soundness_vs_examples"] = arm_soundness_vs_examples()
    if "pbe" in arms:
        out["arms"]["humaneval_pbe"] = arm_humaneval_pbe(limit)
        out["arms"]["mbpp_pbe_holdout"] = arm_mbpp_pbe(limit)
    if "repair" in arms:
        out["arms"]["quixbugs_repair"] = arm_quixbugs_repair(limit)

    for name, arm in out["arms"].items():
        lo, hi = arm.get("ci95", (0, 0))
        print(f"{name:26s} n={arm['n']:4d} pass={arm['pass']:4d} "
              f"({100*arm['pass']/max(1,arm['n']):5.1f}%) ci95=[{100*lo:4.1f},{100*hi:4.1f}]"
              + (f" C={arm['C']} R={arm['R']} S={arm['S']}" if "C" in arm else "")
              + (f" independent={arm['independent']}" if "independent" in arm else "")
              + (f" median={arm['median_s']:.2f}s" if arm.get("median_s") else ""))
    if args.receipt:
        pathlib.Path(args.receipt).write_text(json.dumps(out, indent=1, sort_keys=True))
        print("receipt:", args.receipt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
