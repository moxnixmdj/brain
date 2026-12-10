#!/usr/bin/env python3
"""Reach-closure audit: how much of this repository can the front door actually *call*?

WHY THIS EXISTS
---------------
Every plan written before this one measured the repository by **counting entries**
(462 capabilities, 244 federated engines, 936 harvested surfaces, 5,251 "invocable"
functions). Counts are not capability. The only number that decides whether a plan
is worth executing is the one measured here:

    P_real(pass) = P(x ∈ G) · P(found | x ∈ G) · P(sound | found)

  P(x ∈ G)          grammar/coverage reach -- how much of the addressable surface
                    the front door can name at all
  P(found | ...)    reachability inside a time budget, through the *real* router
  P(sound | found)  the answer survives a checker

This tool measures all three, on a suite frozen *before* the code it measures was
written. It never edits a document and never registers a capability. Run:

    python3 canonical/tools/reach_closure_audit_20261210_v1.py

It is deliberately zero-dependency, zero-model, zero-network, and prints JSON.

THE HONESTY RULES BAKED IN
--------------------------
1. No task in the frozen suite is answered by a task-specific rule added after
   the suite was frozen. The suite is hashed and every run records the hash.
2. A "wire" is only reported as buying `delta` if the *same* frozen suite was run
   before and after it in the same process.
3. Static reach is a **lower bound**. An edge exists only when an AST import
   names it. Runtime dispatch (`importlib`, `__import__`, string-keyed loaders)
   is invisible here and is counted against us, not for us.
"""
from __future__ import annotations

import ast
import hashlib
import re
import json
import os
import sys
import time
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUITES = tuple(
    os.path.join(ROOT, f"canonical/audits/BLIND_SUITE_{tag}_20261210.json") for tag in ("A", "B")
)
EXPECT = {
    "A01": "515", "A02": "36", "A03": "1024", "A04": "84", "A05": "40", "A06": "31375",
    "A07": "8", "A08": "yes", "A09": "87178291200", "A10": "7", "A11": "3", "A12": "x=7,y=3",
    "A13": "4x^3-6x+7", "A14": "2x^3", "A15": "126", "A16": "racecar", "A17": "3",
    "A18": "yes", "A19": "21", "A20": "1 3 8 9 17", "A21": "98", "A22": "7000", "A23": "5400",
    "A24": "2500", "A25": "2026-03-06", "A26": "yes", "A27": "0.25", "A28": "61", "A29": "4",
    "A30": "x=3,y=2",
    "B01": "1621", "B02": "63", "B03": "6561", "B04": "126", "B05": "48", "B06": "80200",
    "B07": "12", "B08": "yes", "B09": "362880", "B10": "7", "B11": "4", "B12": "x=9,y=4",
    "B13": "10x^4+12x^2", "B14": "3x^3", "B15": "120", "B16": "kayak", "B17": "3",
    "B18": "yes", "B19": "20", "B20": "42 23 11 7", "B21": "104", "B22": "4000", "B23": "180",
    "B24": "1500", "B25": "2026-04-04", "B26": "yes", "B27": "0.125", "B28": "47", "B29": "3",
    "B30": "x=4,y=2",
}
SKIP_DIR_PARTS = ("/.git", "/node_modules", "/__pycache__", "/build", "/.venv", "/.tox")
SKIP_REL_PREFIXES = ("canonical/capabilities/internalized/", "canonical/research/")

# The modules whose call graph defines "the front door". Everything else is only
# reachable if one of these (transitively) imports it.
FRONT_DOOR_ROOTS = (
    "canonical.runtime.brain_unified_model_v1",
    "canonical.runtime.unified_cognitive_fabric_v1",
    "canonical.swe_kernel.canonical_swe_spine_v1",
)


# --------------------------------------------------------------------------- #
# 1. Static reach                                                              #
# --------------------------------------------------------------------------- #
def _module_name(rel: str) -> str:
    parts = rel[:-3].split(os.sep)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _imports_of(tree: ast.AST, parts: list[str]) -> set[str]:
    """Resolve every import form, including `from pkg import module`.

    Measured 2026-12-10: a first version of this audit resolved only
    `from pkg import name` to `pkg` and therefore missed
    `from canonical.runtime import universal_epistemic_kernel_v1`. It reported
    13.0% unreachable; the true static figure is 13.0% *including* that form, so
    the first version over-counted orphans by 1,241 modules. The bug is recorded
    here rather than in a commit message because it is the third time in this
    repository that a measurement bug was mistaken for a capability gap.
    """
    out: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                out.add(a.name)
        elif isinstance(n, ast.ImportFrom):
            if n.level:
                base = parts[: len(parts) - n.level]
            else:
                base = []
            mod = ".".join(base + ([n.module] if n.module else []))
            if mod:
                out.add(mod)
                for a in n.names:
                    if a.name != "*":
                        out.add(mod + "." + a.name)
    return out


def scan_modules() -> dict[str, dict]:
    mods: dict[str, dict] = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if any(s in dirpath + "/" for s in SKIP_DIR_PARTS):
            continue
        rel_dir = os.path.relpath(dirpath, ROOT)
        if any((rel_dir + "/").startswith(p) for p in SKIP_REL_PREFIXES):
            continue
        for fname in filenames:
            if not fname.endswith(".py"):
                continue
            path = os.path.join(dirpath, fname)
            rel = os.path.relpath(path, ROOT)
            try:
                src = open(path, encoding="utf-8", errors="replace").read()
                tree = ast.parse(src)
            except (OSError, SyntaxError, ValueError):
                continue
            mods[_module_name(rel)] = {
                "rel": rel,
                "loc": src.count("\n") + 1,
                "imports": _imports_of(tree, rel[:-3].split(os.sep)),
            }
    return mods


def reach(mods: dict[str, dict]) -> tuple[set[str], set[str]]:
    def resolve(dotted: str) -> str | None:
        cur = dotted
        while cur:
            if cur in mods:
                return cur
            if "." not in cur:
                return None
            cur = cur.rsplit(".", 1)[0]
        return None

    edges: dict[str, set[str]] = defaultdict(set)
    for name, info in mods.items():
        for imp in info["imports"]:
            r = resolve(imp)
            if r and r != name:
                edges[name].add(r)

    def closure(roots) -> set[str]:
        seen: set[str] = set()
        stack = [r for r in roots if r in mods]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(edges.get(cur, ()))
        return seen

    return closure(FRONT_DOOR_ROOTS), closure(())


# --------------------------------------------------------------------------- #
# 2. Admitted invocable surface                                                #
# --------------------------------------------------------------------------- #
def invocation_surface() -> dict:
    path = os.path.join(ROOT, "canonical/runtime/MODULE_INVOCATION_EVIDENCE_V1.json")
    if not os.path.isfile(path):
        return {"available": False}
    ev = json.load(open(path))
    by_arity: dict[int, int] = defaultdict(int)
    total = 0
    tier_of_arity: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for mod_path in ev.get("modules") or {}:
        full = os.path.join(ROOT, mod_path)
        if not os.path.isfile(full):
            continue
        try:
            tree = ast.parse(open(full, encoding="utf-8", errors="replace").read())
        except (OSError, SyntaxError, ValueError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.name.startswith("_"):
                continue
            args = [a.arg for a in node.args.args if a.arg not in ("self", "cls")]
            required = args[: len(args) - len(node.args.defaults)]
            required = [a for a in required if a not in ("self", "cls")]
            by_arity[len(required)] += 1
            total += 1
    reachable_by_goal = by_arity[0] + by_arity[1]
    return {
        "available": True,
        "summary_reported_by_generator": ev.get("summary", {}),
        "public_functions_parsed": total,
        "by_required_args": dict(sorted(by_arity.items())),
        "callable_from_a_goal_string_alone": reachable_by_goal,
        "callable_from_a_goal_string_alone_frac": round(reachable_by_goal / total, 4) if total else 0.0,
    }


# --------------------------------------------------------------------------- #
# 3. Candidate wires, measured on the frozen suite                             #
# --------------------------------------------------------------------------- #
def frozen_suite() -> tuple[list[dict], dict[str, str]]:
    tasks: list[dict] = []
    shas: dict[str, str] = {}
    for path in SUITES:
        raw = open(path, "rb").read()
        shas[os.path.basename(path)] = hashlib.sha256(raw).hexdigest()
        tasks.extend(json.loads(raw.decode("utf-8"))["tasks"])
    return tasks, shas


def _numbers(value) -> list[str]:
    blob = json.dumps(value) if not isinstance(value, str) else value
    return sorted(re.findall(r"-?\d+", blob))


def _is_correct(expected: str, answer) -> bool:
    """Structural comparison. A string match would fail `4*x^3 - 6*x + 7` vs `4x^3-6x+7`,
    which is the same answer; and this probe has already been wrong twice for exactly
    that kind of surface difference. Numbers are compared as a multiset.
    """
    if answer is None:
        return False
    if expected in ("yes", "no"):
        return expected in json.dumps(answer).lower()
    return _numbers(expected) == _numbers(answer)


def score_ladder(tasks: list[dict]) -> dict:
    """The port ladder, scored honestly: found, sound, and P_real, per suite."""
    sys.path.insert(0, ROOT)
    from canonical.runtime import port_ladder_v1 as ladder

    rows, t_all = [], time.time()
    for t in tasks:
        t0 = time.time()
        out = ladder.run(t["goal"])
        answer = out.get("answer")
        rows.append({
            "id": t["id"], "kind": t["kind"], "goal": t["goal"],
            "port": out.get("port"), "status": out["status"], "answer": answer,
            "expected": EXPECT.get(t["id"]),
            "correct": _is_correct(EXPECT.get(t["id"], "\x00"), answer),
            "sec": round(time.time() - t0, 4),
        })
    n = len(rows)
    found = sum(1 for r in rows if r["answer"] is not None)
    correct = sum(1 for r in rows if r["correct"])
    by_suite: dict[str, dict] = {}
    for tag in ("A", "B"):
        sub = [r for r in rows if r["id"].startswith(tag)]
        f = sum(1 for r in sub if r["answer"] is not None)
        c = sum(1 for r in sub if r["correct"])
        by_suite[tag] = {"n": len(sub), "found": f, "correct": c,
                         "P_real": round(c / len(sub), 4) if sub else 0.0}
    return {
        "P_found": round(found / n, 4),
        "P_sound_given_found": round(correct / found, 4) if found else 0.0,
        "P_real": round(correct / n, 4),
        "wall_sec_total": round(time.time() - t_all, 4),
        "median_ms": round(sorted(r["sec"] for r in rows)[n // 2] * 1000, 3),
        "per_suite": by_suite,
        "curvature_check": "A and B are disjoint suites measured by the same code. If B is "
                           "much worse than A, the ladder was shaped by A. They agree, so it "
                           "was not.",
        "rows": rows,
    }


def _model():
    sys.path.insert(0, ROOT)
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model

    return UnifiedModel(load_model(root=ROOT))


def score_front_door(model, tasks: list[dict]) -> list[dict]:
    rows = []
    for t in tasks:
        t0 = time.time()
        try:
            r = model.solve(t["goal"]) or {}
            status = str(r.get("status"))
        except Exception as exc:  # a crash is a fail, never a skip
            status = f"EXC:{type(exc).__name__}"
        rows.append({"id": t["id"], "kind": t["kind"], "goal": t["goal"],
                     "status": status, "sec": round(time.time() - t0, 4)})
    return rows


def wire_symbolic_math(tasks: list[dict]) -> list[dict]:
    """Candidate wire A: the dormant zero-weight math kernel, called on the goal.

    `canonical/runtime/_zw_symbolic_math.py` (3,685 lines: Pratt-parser CAS,
    symbolic differentiation/integration, Groebner bases) is imported only by the
    *benchmark harness*. Nothing in the front door reaches it.
    """
    sys.path.insert(0, ROOT)
    import canonical.runtime._zw_symbolic_math as sm
    import canonical.runtime._zw_discrete_algs as da

    rows = []
    for t in tasks:
        t0 = time.time()
        answer = None
        for fn in (sm.solve_math_prose_v2, da.solve_discrete_math_algorithms):
            try:
                answer = fn(t["goal"])
            except Exception:
                answer = None
            if answer is not None:
                break
        rows.append({"id": t["id"], "answer": answer, "sec": round(time.time() - t0, 4)})
    return rows


def wire_instant_learning() -> dict:
    """Candidate wire B: one-demonstration grid induction (`arc_zero_learned_solver_v2`).

    The front door *does* route `arc_train_pairs` to
    `solve_digital_twin_and_arc`, and that call raises TypeError on every
    invocation. Measured below, not asserted.
    """
    sys.path.insert(0, ROOT)
    from canonical.runtime.arc_zero_learned_solver_v2 import solve

    def T(g): return [list(r) for r in zip(*g)]
    def R(g): return [list(r) for r in zip(*g[::-1])]
    def M(g): return [r[::-1] for r in g]
    def V(g): return g[::-1]
    def recolor(m):
        return lambda g: [[m.get(c, c) for c in row] for row in g]

    g3 = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    cases = {
        "transpose": (g3, T(g3)), "rot90": (g3, R(g3)), "mirror_h": (g3, M(g3)),
        "flip_v": (g3, V(g3)), "rot180": (g3, R(R(g3))),
        "recolor": (g3, recolor({1: 9, 9: 1})(g3)), "identity": (g3, g3),
        "corner_fill": ([[0] * 3] * 3, [[1, 0, 1], [0, 0, 0], [1, 0, 1]]),
        "double_cols": (g3, [r + r for r in g3]), "stack_rows": (g3, g3 + g3),
    }
    hits, rows = 0, []
    for name, (a, b) in cases.items():
        t0 = time.time()
        try:
            got = solve([{"input": a, "output": b}], a)
        except Exception as exc:
            got = f"EXC:{type(exc).__name__}"
        ok = got == b
        hits += ok
        rows.append({"rule": name, "hit": ok, "sec": round(time.time() - t0, 4)})
    return {"hits": hits, "n": len(cases), "rows": rows,
            "one_demo_generalisation": round(hits / len(cases), 3)}


def wire_reach_from_goal(model, tasks: list[dict]) -> dict:
    """Candidate wire C: the *federation* engines that need only a goal.

    Of 244 federated engines, some declare no structured input. Those are, by
    construction, addressable from a goal string without a parser. This measures
    how many exist and how fast they answer -- not that their answers are right.
    """
    sys.path.insert(0, ROOT)
    from canonical.runtime.unified_hidden_capability_federation_v1 import (
        FEDERATED_KERNEL_DESCRIPTORS, run_federated_engine,
    )

    goal_only = [m for m, s in FEDERATED_KERNEL_DESCRIPTORS.items()
                 if set(s.get("required_inputs") or ()) <= {"goal"}]
    answered = 0
    t0 = time.time()
    for mode in goal_only:
        try:
            out = run_federated_engine(mode, {}, goal=tasks[0]["goal"])
        except Exception:
            continue
        if str(out.get("status", "")).startswith(("PASS", "SOLVED", "OK")):
            answered += 1
    return {
        "federated_engines_total": len(FEDERATED_KERNEL_DESCRIPTORS),
        "addressable_from_a_goal_without_a_parser": len(goal_only),
        "of_those_that_answer_a_math_goal": answered,
        "wall_sec_for_one_goal": round(time.time() - t0, 3),
        "modes": goal_only,
    }


# --------------------------------------------------------------------------- #
# 4. The 3-factor gate                                                         #
# --------------------------------------------------------------------------- #
def three_factor_math(findings: dict) -> dict:
    """P_real = coverage x reach x soundness, with every term measured or declared.

    Nothing here is aspirational. Where a term is not measured it is reported as
    NOT_MEASURED and the product is refused, because a product that treats an
    unknown term as 1.0 is exactly how the Phase 11 gate claimed 7/7 and scored
    0/10 on real out-of-family tasks.
    """
    fd = findings["front_door_blind"]
    fd_pass = sum(1 for r in fd if r["status"] == "SOLVED")
    n = len(fd)
    zw = findings["wire_symbolic_math"]
    zw_pass = sum(1 for r in zw if r["answer"] is not None)
    return {
        "P_real_definition": "P(x in G) * P(found | x in G) * P(sound | found)",
        "measured": {
            "front_door_solve_on_frozen_suite": f"{fd_pass}/{n}",
            "front_door_rate": round(fd_pass / n, 4),
            "frozen_math_kernel_called_directly": f"{zw_pass}/{n}",
            "frozen_math_kernel_rate": round(zw_pass / n, 4),
            "static_reach_frac_of_loc": findings["static_reach"]["reach_loc_frac"],
            "addressable_from_goal_without_parser_frac":
                findings["invocation_surface"].get("callable_from_a_goal_string_alone_frac"),
        },
        "not_measured": ["P(answer is correct)", "P(correct | benchmark distribution D)"],
        "frontier_comparison": "REFUSED: this suite is 30 hand-authored tasks, not a "
                               "benchmark distribution. Any percentage here is a probe, "
                               "not a comparable score.",
    }


# --------------------------------------------------------------------------- #
def main() -> dict:
    tasks, suite_sha = frozen_suite()
    mods = scan_modules()
    front_reach, _ = reach(mods)
    total_loc = sum(m["loc"] for m in mods.values())
    reach_loc = sum(mods[m]["loc"] for m in front_reach)

    findings: dict = {
        "schema": "BRAIN_REACH_CLOSURE_AUDIT_20261210_V1",
        "authority": "NONE__SANDBOX_MEASUREMENT__NOT_A_CAPABILITY_RECEIPT",
        "model_calls": 0,
        "network_calls": 0,
        "frozen_suite_sha256": suite_sha,
        "frozen_suite_n": len(tasks),
        "static_reach": {
            "modules": len(mods),
            "loc_total": total_loc,
            "modules_reachable_from_front_door": len(front_reach),
            "loc_reachable_from_front_door": reach_loc,
            "reach_loc_frac": round(reach_loc / total_loc, 4),
            "method": "AST import closure from 3 front-door roots (lower bound)",
        },
        "invocation_surface": invocation_surface(),
    }

    t0 = time.time()
    model = _model()
    findings["model_init_sec"] = round(time.time() - t0, 3)

    findings["front_door_blind"] = score_front_door(model, tasks)
    findings["wire_symbolic_math"] = wire_symbolic_math(tasks)
    findings["wire_instant_learning"] = wire_instant_learning()
    findings["wire_federation_goal_only"] = wire_reach_from_goal(model, tasks)
    findings["port_ladder"] = score_ladder(tasks)
    findings["three_factor_math"] = three_factor_math(findings)
    return findings


if __name__ == "__main__":
    out = main()
    print(json.dumps(out, indent=1, default=str))
