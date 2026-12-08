"""Reproducible single-line real-OSS-commit measurement harness (0 weights, 0 `re.*`).

Measures how often the zero-weight structural AST mutators (`_zw_swe_terminal_ui.
generate_structural_ast_candidates`) and the alpha-canonical AST skill store
(`instant_swe_skill_store_v1`) can *reach* the exact human commit for a one-line
real-world fix, using normalized-AST equality as the oracle (never string match).

Corpora (in-repo, immutable):
  - `canonical/corpus/single_line_fix_commits_20261123_V1.json`   (45 tasks)
  - `canonical/corpus/single_line_fix_candidates_20261123_V1.json` (181 tasks, superset)

Each task's `old_line` (buggy) / `new_line` (human fix) is embedded in a minimal
synthetic scaffold so the mutators see a real parseable module with one fault line.
A task counts as solved when at least one emitted candidate is AST-identical to the
human fix. Two arms are reported separately plus their union:

  arm  = "mutators" : structural AST candidate generation only
  arm  = "skills"   : skills admitted from an *earlier* solved task of the same corpus
                      (student/teacher split by task order, no leakage within a task)

Usage:
    PYTHONPATH=. python3 canonical/tools/single_line_corpus_measure_v1.py
    PYTHONPATH=. python3 canonical/tools/single_line_corpus_measure_v1.py --corpus candidates
"""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
CORPORA = {
    "commits": "canonical/corpus/single_line_fix_commits_20261123_V1.json",
    "candidates": "canonical/corpus/single_line_fix_candidates_20261123_V1.json",
}


_CONTEXT_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("module", ""),
    ("func", "def _zw_f():\n"),
    ("class", "class _ZW:\n"),
    ("async_func", "async def _zw_af():\n"),
    ("for", "def _zw_f():\n    for _zw_i in range(2):\n"),
    ("if", "def _zw_f():\n    if _zw_c:\n"),
    ("try", "def _zw_f():\n    try:\n"),
    ("with", "def _zw_f():\n    with _zw_ctx():\n"),
)


def _balance(line: str) -> str:
    """Append the closing brackets a truncated one-line hunk still owes (string aware)."""
    stack: List[str] = []
    pairs = {")": "(", "]": "[", "}": "{"}
    quote = ""
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if line.startswith(quote, i):
                i += len(quote)
                quote = ""
                continue
            i += 1
            continue
        if ch in "\"'":
            quote = ch * 3 if line.startswith(ch * 3, i) else ch
            i += len(quote)
            continue
        if ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            if stack and stack[-1] == pairs[ch]:
                stack.pop()
        i += 1
    closers = {"(": ")", "[": "]", "{": "}"}
    return line + "".join(closers[c] for c in reversed(stack))


def _scaffold(line: str) -> Optional[Tuple[str, int, str]]:
    """Embed one source line in the smallest scaffold that parses.

    Truncated hunks (unbalanced brackets, open block headers) are syntactically
    completed so old/new sides are completed identically. Returns
    `(source, fault_line, kind)` with a 1-based fault line, or None.
    """
    raw = line.strip()
    if not raw:
        return None
    body = _balance(raw)
    needs_suite = body.endswith(":")
    ladder: List[Tuple[str, str]] = []
    if raw.startswith("@"):
        ladder.append(("decorator", "@_zw_dec\ndef _zw_g():\n    pass\n"))
        return _embed(ladder[0], raw)
    if raw.startswith("elif ") or raw.startswith("else:") or raw.startswith("elif("):
        ladder.append(("if", "def _zw_f():\n    if _zw_c:\n        pass\n    "))
    if raw.startswith(("except", "finally")):
        ladder.append(("try", "def _zw_f():\n    try:\n        pass\n    "))
    ladder.extend(_CONTEXT_PREFIXES)
    for kind, prefix in ladder:
        got = _embed((kind, prefix), body, needs_suite=needs_suite)
        if got is not None:
            return got
    # Parameter-list / dict-entry fragments
    for kind, tmpl in (
        ("params", "def _zw_f({body}):\n    pass\n"),
        ("dict_item", "def _zw_f():\n    return {{{body}}}\n"),
    ):
        try:
            src = tmpl.format(body=body)
            ast.parse(src)
        except (SyntaxError, KeyError, IndexError, ValueError):
            continue
        idx = src.splitlines().index("    return {" + body + "}") + 1 if kind == "dict_item" else 1
        return (src, idx, kind)
    return None


def _embed(tmpl: Tuple[str, str], body: str, *, needs_suite: bool = False) -> Optional[Tuple[str, int, str]]:
    kind, prefix = tmpl
    indent = " " * (prefix.count("\n") and 4 or 0)
    text = prefix + indent + body
    if needs_suite:
        text += "\n" + indent + "    pass"
    text += "\n"
    try:
        ast.parse(text)
    except SyntaxError:
        return None
    ln = len((prefix + indent + body).splitlines())
    return (text, ln, kind)



def _norm(src: str) -> Optional[str]:
    try:
        return ast.unparse(ast.parse(src))
    except SyntaxError:
        return None


def _task_scaffolds(task: Dict[str, Any]) -> Optional[Tuple[str, int, str]]:
    """Return `(buggy_source, fault_line, normalized_expected)` or None if unparseable."""
    old = str(task.get("old_line") or "").strip()
    new = str(task.get("new_line") or "").strip()
    if not old or not new:
        return None
    sc_old = _scaffold(old)
    sc_new = _scaffold(new)
    if sc_old is None or sc_new is None:
        return None
    # The scaffold shape must agree, otherwise the comparison is not the same site.
    if sc_old[1] != sc_new[1] or sc_old[2] != sc_new[2]:
        return None
    expected = _norm(sc_new[0])
    if expected is None:
        return None
    return (sc_old[0], sc_old[1], expected)


def _mutator_candidates(src: str, ln: int, cap: int) -> List[str]:
    from canonical.runtime._zw_swe_terminal_ui import generate_structural_ast_candidates

    cands = generate_structural_ast_candidates(src, [ln], max_candidates=cap, scope_source=src)
    return [c[3] for c in cands]


def _skill_candidates(store: Dict[str, Any], src: str, ln: int) -> List[str]:
    """Skills-only arm: replay admitted single-node skills on the fault-line nodes."""
    try:
        from canonical.runtime import instant_swe_skill_store_v1 as iss
    except Exception:  # pragma: no cover
        return []
    if not store.get("skills"):
        return []
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    targets: List[ast.AST] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.stmt, ast.expr)) and getattr(node, "lineno", 0) == ln:
            targets.append(node)
        if len(targets) >= 6:
            break
    if not targets:
        return []
    out: List[str] = []
    for target in targets:
        pos = "stmt" if isinstance(target, ast.stmt) else "expr"
        try:
            props = iss.propose_from_skills(store, target, ast_position=pos)
        except Exception:
            continue
        for sp in props[:4]:
            rep = sp.get("node")
            if rep is None:
                continue

            class _Sub(ast.NodeTransformer):
                def visit(self, cur: ast.AST) -> Any:
                    if cur is target:
                        return rep
                    return self.generic_visit(cur)

            try:
                patched = _Sub().visit(ast.parse(src))
                ast.fix_missing_locations(patched)
                out.append(ast.unparse(patched) + "\n")
            except Exception:
                continue
    return out


def _admit_verified(store: Dict[str, Any], task: Dict[str, Any], src: str, ln: int, fixed_src: str) -> bool:
    """Teach the skill store from a *solved* task (only called for mutator solves)."""
    try:
        from canonical.runtime import instant_swe_skill_store_v1 as iss
    except Exception:  # pragma: no cover
        return False
    try:
        rec = iss.induce_skill_from_verified_fix(
            store,
            before_source=src,
            after_source=fixed_src,
            failure_context={"fault_line": ln, "exception_type": "AssertionError"},
            provenance={"corpus_task": task.get("commit") or task.get("task_id") or "unknown"},
        )
        return rec is not None
    except Exception:
        return False


def measure(corpus_key: str, cap: int = 80, teach: bool = True) -> Dict[str, Any]:
    path = ROOT / CORPORA[corpus_key]
    data = json.loads(path.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    store: Dict[str, Any] = {"skills": {}}
    rows: List[Dict[str, Any]] = []
    ncand: List[int] = []
    for idx, task in enumerate(tasks):
        sc = _task_scaffolds(task)
        if sc is None:
            rows.append({"i": idx, "parseable": False, "mut": False, "skill": False})
            continue
        src, ln, expected = sc
        mut_hit = False
        fixed_src = ""
        mut_cands = _mutator_candidates(src, ln, cap)
        ncand.append(len(mut_cands))
        for cand in mut_cands:
            if _norm(cand) == expected:
                mut_hit = True
                fixed_src = cand
                break
        skill_hit = False
        for cand in _skill_candidates(store, src, ln):
            if _norm(cand) == expected:
                skill_hit = True
                break
        if mut_hit and teach:
            _admit_verified(store, task, src, ln, fixed_src)
        rows.append({"i": idx, "parseable": True, "mut": mut_hit, "skill": skill_hit})
    n = len(rows)
    parseable = sum(1 for r in rows if r["parseable"])
    mut = sum(1 for r in rows if r["mut"])
    skill = sum(1 for r in rows if r["skill"])
    union = sum(1 for r in rows if r["mut"] or r["skill"])
    unviewed = [r for r in rows[15:]] if n >= 45 else []
    return {
        "corpus": corpus_key,
        "n": n,
        "parseable": parseable,
        "mutators_solved": mut,
        "skills_solved": skill,
        "union_solved": union,
        "mutators_pct_all": round(100.0 * mut / n, 2) if n else 0.0,
        "union_pct_all": round(100.0 * union / n, 2) if n else 0.0,
        "union_pct_parseable": round(100.0 * union / parseable, 2) if parseable else 0.0,
        "unviewed_n": len(unviewed),
        "unviewed_union": sum(1 for r in unviewed if r["mut"] or r["skill"]),
        "mutator_candidates_mean": round(sum(ncand) / len(ncand), 2) if ncand else 0.0,
        "tasks_with_mutator_candidates": sum(1 for x in ncand if x),
        "skills_admitted": len(store.get("skills") or {}),
        "rows": rows,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", choices=sorted(CORPORA), default="commits")
    ap.add_argument("--cap", type=int, default=80)
    ap.add_argument("--no-teach", action="store_true")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args(argv)
    res = measure(args.corpus, cap=args.cap, teach=not args.no_teach)
    brief = {k: v for k, v in res.items() if k != "rows"}
    print(json.dumps(brief, indent=2))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
