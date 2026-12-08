"""Compounding benchmark (N1): does solving one instance make the next instance of the same class free?

This is the number the plan is judged on (`FRONTIER_GAP_AND_FASTEST_PATH_20261208_V1.md` §7). It is a
measurement instrument only — no capability is claimed by running it.

Protocol (per task class, i.e. structural edit signature):
  1. Teach on instance #0 of the class: admit a skill from its verified (old → new) fix.
  2. For every other instance: measure solve rate WITHOUT the skill (control = structural mutators)
     and WITH it (treatment = mutators + skill store).
  3. p_gen = (treatment_solved − control_solved) / (n − control_solved)

p_gen = 0 means "solving one instance teaches nothing about its class" — the flywheel is dead.
p_gen = 1 means "the class is free after one exposure" — the flywheel is perfect.

Also reports the ORACLE ceiling: skills induced from every fix in the corpus (perfect library, perfect
retrieval). If oracle ≈ control, the representation — not retrieval — is the ceiling.

Usage:
    PYTHONPATH=. python3 canonical/tools/compounding_benchmark_v1.py
    PYTHONPATH=. python3 canonical/tools/compounding_benchmark_v1.py --corpus commits --json-out /tmp/n1.json
"""
from __future__ import annotations

import argparse
import ast
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from canonical.tools.single_line_corpus_measure_v1 import CORPORA, ROOT, _norm, _task_scaffolds

_OP_NAMES = {
    ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%",
    ast.Pow: "**", ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">",
    ast.GtE: ">=", ast.Is: "is", ast.IsNot: "is not", ast.In: "in", ast.NotIn: "not in",
    ast.And: "and", ast.Or: "or", ast.Not: "not", ast.USub: "-", ast.AugAssign: "aug",
}


def _shape(src: str) -> Tuple[str, ...]:
    """Structural signature of a fragment: node kinds + operators, order-insensitive."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return ("UNPARSEABLE",)
    sig: List[str] = []
    for n in ast.walk(tree):
        kind = type(n).__name__
        op = getattr(n, "op", None)
        if op is not None:
            kind = f"{kind}:{_OP_NAMES.get(type(op), type(op).__name__)}"
        elif isinstance(n, ast.Compare):
            kind = "Compare:" + ",".join(_OP_NAMES.get(type(o), type(o).__name__) for o in n.ops)
        elif isinstance(n, ast.Constant):
            kind = f"Const:{type(n.value).__name__}"
        elif isinstance(n, ast.Attribute):
            kind = f"Attribute:{n.attr}"
        elif isinstance(n, ast.Name):
            kind = f"Name:{n.id}"
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind = f"{kind}:{n.name}"
        elif isinstance(n, ast.arg):
            kind = f"arg:{n.arg}"
        sig.append(kind)
    return tuple(sorted(sig))


def class_key(task: Dict[str, Any]) -> str:
    """A task class = the structural delta between the buggy and the fixed fragment."""
    old = str(task.get("old_line") or "").strip()
    new = str(task.get("new_line") or "").strip()
    sc_old, sc_new = _task_scaffolds(task), _task_scaffolds(task)
    a = _shape(str(task.get("old_line") or ""))
    b = _shape(str(task.get("new_line") or ""))
    added = Counter(b) - Counter(a)
    removed = Counter(a) - Counter(b)
    _ = (old, new, sc_old, sc_new)
    key = "+".join(sorted(f"{k}x{v}" for k, v in removed.items())) + "|" + \
          "+".join(sorted(f"{k}x{v}" for k, v in added.items()))
    return key or "IDENTICAL_SHAPE"


def _store() -> Dict[str, Any]:
    from canonical.runtime import instant_swe_skill_store_v1 as iss

    return iss.new_store()


def _teach(store: Dict[str, Any], src: str, ln: int, fixed: str) -> bool:
    from canonical.runtime import instant_swe_skill_store_v1 as iss

    try:
        rec = iss.induce_skill_from_verified_fix(
            store,
            before_source=src,
            after_source=fixed + "\n",
            failure_context={"fault_line": ln, "exception_type": "AssertionError"},
            provenance={"corpus": "compounding_benchmark_v1"},
        )
        return rec is not None
    except Exception:
        return False


def _mutator_solves(src: str, ln: int, expected: str) -> bool:
    from canonical.runtime._zw_swe_terminal_ui import generate_structural_ast_candidates

    for cand in generate_structural_ast_candidates(src, [ln], max_candidates=80, scope_source=src):
        if _norm(cand[3]) == expected:
            return True
    return False


def _skill_solves(store: Dict[str, Any], src: str, ln: int, expected: str) -> bool:
    from canonical.runtime import instant_swe_skill_store_v1 as iss

    if not store.get("skills"):
        return False
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return False
    targets = [
        n for n in ast.walk(tree)
        if isinstance(n, (ast.stmt, ast.expr)) and getattr(n, "lineno", 0) == ln
    ][:6]
    for tgt in targets:
        pos = "stmt" if isinstance(tgt, ast.stmt) else "expr"
        try:
            props = iss.propose_from_skills(store, tgt, ast_position=pos)
        except Exception:
            continue
        for sp in props:
            rep = sp.get("node")
            if rep is None:
                continue

            class _Sub(ast.NodeTransformer):
                def visit(self, cur: ast.AST) -> Any:
                    if cur is tgt:
                        return rep
                    return self.generic_visit(cur)

            try:
                patched = _Sub().visit(ast.parse(src))
                ast.fix_missing_locations(patched)
                if _norm(ast.unparse(patched)) == expected:
                    return True
            except Exception:
                continue
    return False


def run(corpus_key: str, min_class: int = 2, oracle: bool = True) -> Dict[str, Any]:
    data = json.loads((ROOT / CORPORA[corpus_key]).read_text(encoding="utf-8"))
    cases: List[Dict[str, Any]] = []
    for i, t in enumerate(data["tasks"]):
        sc = _task_scaffolds(t)
        if sc is None:
            continue
        src, ln, expected = sc
        cases.append({"i": i, "class": class_key(t), "src": src, "ln": ln, "expected": expected,
                      "mut": _mutator_solves(src, ln, expected)})
    classes: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for c in cases:
        classes[c["class"]].append(c)

    per_class: List[Dict[str, Any]] = []
    teach_total = control_total = treat_total = 0
    for key, members in classes.items():
        if len(members) < min_class:
            continue
        members = sorted(members, key=lambda c: c["i"])
        teacher, rest = members[0], members[1:]
        store = _store()
        taught = _teach(store, teacher["src"], teacher["ln"], teacher["expected"])
        control = sum(1 for c in rest if c["mut"])
        treat = sum(1 for c in rest if c["mut"] or _skill_solves(store, c["src"], c["ln"], c["expected"]))
        teach_total += 1
        control_total += control
        treat_total += treat
        n = len(rest)
        per_class.append({
            "class": key[:160],
            "instances": n,
            "taught": taught,
            "control_solved": control,
            "treatment_solved": treat,
            "p_gen": round((treat - control) / (n - control), 3) if n > control else 0.0,
        })

    uncovered = control_total
    denom = sum(p["instances"] for p in per_class) - uncovered
    p_gen = round((treat_total - control_total) / denom, 4) if denom > 0 else 0.0

    result: Dict[str, Any] = {
        "schema": "COMPOUNDING_BENCHMARK_V1",
        "corpus": corpus_key,
        "instances": len(cases),
        "classes_with_2plus": len(per_class),
        "taught_classes": teach_total,
        "control_solved": control_total,
        "treatment_solved": treat_total,
        "p_gen_overall": p_gen,
        "p_gen_mean_per_class": round(
            sum(p["p_gen"] for p in per_class) / len(per_class), 4) if per_class else 0.0,
        "per_class": per_class,
    }

    if oracle:
        store = _store()
        for c in cases:
            _teach(store, c["src"], c["ln"], c["expected"])
        skill_hits = sum(1 for c in cases if _skill_solves(store, c["src"], c["ln"], c["expected"]))
        union_hits = sum(
            1 for c in cases
            if c["mut"] or _skill_solves(store, c["src"], c["ln"], c["expected"])
        )
        result["oracle_skill_hits"] = skill_hits
        result["oracle_union_hits"] = union_hits
        result["oracle_union_gain_over_mutators"] = union_hits - sum(1 for c in cases if c["mut"])
        result["oracle_skills_induced"] = len(store.get("skills") or {})
    return result


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=sorted(CORPORA), default="candidates")
    ap.add_argument("--min-class", type=int, default=2)
    ap.add_argument("--no-oracle", action="store_true")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args(argv)
    res = run(args.corpus, min_class=args.min_class, oracle=not args.no_oracle)
    brief = {k: v for k, v in res.items() if k != "per_class"}
    print(json.dumps(brief, indent=2))
    top = sorted(res["per_class"], key=lambda p: -p["p_gen"])[:5]
    if top:
        print("\nbest classes:")
        for p in top:
            print(f"  p_gen={p['p_gen']:>6}  n={p['instances']:3d}  {p['class'][:110]}")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
