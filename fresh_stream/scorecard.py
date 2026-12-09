"""Scorecard for the fresh stream: unconditional numbers, 3-factor split, learning curve.

No decomposition is allowed to replace the headline.  `p_real` is
passed / N over every admitted task, including the ones the solver refused.
"""
from __future__ import annotations

import argparse
import ast
import difflib
import json
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import harvest as H  # noqa: E402

DATA = H.DATA


def load(arm: str) -> list[dict]:
    p = DATA / "results" / f"{arm}.jsonl"
    if not p.exists():
        return []
    rows = []
    for line in p.read_text().splitlines():
        try:
            rows.append(json.loads(line))
        except Exception:
            pass
    seen, out = set(), []
    for r in rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        out.append(r)
    return out


def shape(before: str, after: str) -> str:
    try:
        ta, tb = ast.parse(before), ast.parse(after)
    except Exception:
        return "unparseable"
    fa = {n.name for n in ast.walk(ta) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    fb = {n.name for n in ast.walk(tb) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    if fb - fa:
        return "new_definition"
    if fa - fb:
        return "deleted_definition"
    d = [l for l in difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=0)
         if l[:1] in "+-" and not l.startswith(("+++", "---"))]
    plus = sum(1 for l in d if l.startswith("+"))
    minus = sum(1 for l in d if l.startswith("-"))
    if plus + minus <= 2:
        return "tiny_<=2_lines"
    if plus > 2 * max(1, minus):
        return "mostly_added"
    return "in_place_rewrite"


def census() -> dict:
    out: dict[str, int] = {}
    n = 0
    for tj in sorted((DATA / "tasks").glob("*/task.json")):
        try:
            m = json.loads(tj.read_text())
        except Exception:
            continue
        if "f2p" not in m:
            continue
        n += 1
        kinds = set()
        for rel in m["src_files"]:
            a = (tj.parent / "files" / (rel + ".before")).read_text()
            b = (tj.parent / "files" / (rel + ".after")).read_text()
            kinds.add(shape(a, b))
        k = "+".join(sorted(kinds)) if len(kinds) == 1 else "mixed"
        out[k] = out.get(k, 0) + 1
    return {"tasks": n, "shapes": out}


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    if not n:
        return {"n": 0, "status": "UNMEASURED"}
    passed = sum(r["passed"] for r in rows)
    found = sum(r["found"] for r in rows)
    in_g_file = sum(bool(r.get("in_G_file")) for r in rows)
    in_g_line = sum(bool(r.get("in_G_line")) for r in rows)
    vis = sum(bool(r.get("grade", {}).get("visible_ok")) for r in rows if r["found"])
    s = {
        "n": n,
        "passed": passed,
        "p_real_unconditional": round(passed / n, 4),
        "found": found,
        "p_found": round(found / n, 4),
        "p_sound_given_found": round(passed / found, 4) if found else None,
        "p_visible_given_found": round(vis / found, 4) if found else None,
        "in_G_file": round(in_g_file / n, 4),
        "in_G_line": round(in_g_line / n, 4),
        "median_seconds": round(statistics.median(r["seconds"] for r in rows), 1),
        "total_seconds": round(sum(r["seconds"] for r in rows), 1),
        "errors": sum(r["status"] == "ENGINE_ERROR" for r in rows),
    }
    # learning curve: thirds of the stream, in commit order
    rows = sorted(rows, key=lambda r: (r.get("stream_index", 0), r["id"]))
    k = max(1, n // 3)
    s["curve_thirds"] = [
        {"n": len(rows[i:i + k]),
         "p_real": round(sum(x["passed"] for x in rows[i:i + k]) / len(rows[i:i + k]), 4),
         "median_seconds": round(statistics.median(x["seconds"] for x in rows[i:i + k]), 1)}
        for i in range(0, n, k)
    ]
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="*", default=["reset", "learning"])
    ap.add_argument("--out", default=str(DATA / "results" / "scorecard.json"))
    a = ap.parse_args()
    rep = {"census": census()}
    for arm in a.arms:
        rows = load(arm)
        rep[arm] = summarize(rows)
        rep[arm]["solved_ids"] = [r["id"] for r in rows if r["passed"]]
        rep[arm]["found_not_passed_ids"] = [r["id"] for r in rows if r["found"] and not r["passed"]]
    if rep.get("reset", {}).get("n") and rep.get("learning", {}).get("n"):
        common = {r["id"] for r in load("reset")} & {r["id"] for r in load("learning")}
        b = sum(1 for r in load("reset") if r["id"] in common and r["passed"])
        c = sum(1 for r in load("learning") if r["id"] in common and r["passed"])
        rep["ablation"] = {"common_n": len(common), "reset_passed": b, "learning_passed": c,
                           "delta_pp": round(100 * (c - b) / len(common), 2)}
    pathlib.Path(a.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
