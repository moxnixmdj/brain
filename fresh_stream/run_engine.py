"""Run a solver over the fresh stream and grade it with an independent verifier.

The solver is the repository's own zero-weight engine
(`canonical.runtime.causal_angelic_swe_engine_v1.solve_repository`).  The grade
is external: the solver's patch is applied to a *fresh* worktree and the task's
fail->pass tests plus the full pass->pass sample must all pass, using the repo's
own venv.  The solver never sees the grade.

Reported per task (the 3-factor decomposition, measured, not assumed):
  in_G_file  the engine's localization named a file the gold patch changes
  in_G_line  ... and a line within +-3 of a gold-changed line
  found      the engine's own verification accepted a patch
  passed     the external verifier accepted that patch
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import pathlib
import sys
import time
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import harvest as H  # noqa: E402

DATA = H.DATA


def gold_lines(task_dir: pathlib.Path, meta: dict) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    for rel in meta["src_files"]:
        before = (task_dir / "files" / (rel + ".before")).read_text().splitlines()
        after = (task_dir / "files" / (rel + ".after")).read_text().splitlines()
        sm = difflib.SequenceMatcher(a=before, b=after, autojunk=False)
        lines: set[int] = set()
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            for i in range(i1, max(i2, i1 + 1)):
                lines.add(i + 1)  # 1-based; an insertion marks its anchor line
        out[rel] = lines
    return out


def grade(task_dir: pathlib.Path, meta: dict, patched: dict[str, str], work: pathlib.Path) -> dict:
    """Apply `patched` to a fresh worktree and run the official gate."""
    H.materialize(task_dir, work, with_gold=False)
    for rel, text in patched.items():
        (work / rel).write_text(text, encoding="utf-8")
    targets = list(meta["f2p"]) + list(meta["p2p"])
    v, out = H.run_pytest(meta["python"], work, targets, timeout_s=600)
    f2p_ok = all(v.get(n) == "PASSED" for n in meta["f2p"])
    p2p_bad = [n for n in meta["p2p"] if v.get(n) != "PASSED"]
    return {"passed": bool(f2p_ok and not p2p_bad), "f2p_ok": f2p_ok,
            "p2p_regressions": len(p2p_bad), "graded": len(v), "targets": len(targets)}


def run_one(task_dir: pathlib.Path, store: dict | None, max_candidates: int, timeout_s: float) -> dict:
    meta = json.loads((task_dir / "task.json").read_text())
    from canonical.runtime.causal_angelic_swe_engine_v1 import solve_repository
    work = DATA / "run" / meta["id"]
    H.materialize(task_dir, work, with_gold=False)
    # The solver sees only half of the fail->pass tests; the grade uses all of
    # them.  A patch that merely fits the visible tests fails the grade, so
    # P(sound | found) is measured instead of assumed.
    f2p = list(meta["f2p"])
    visible = f2p[: (len(f2p) + 1) // 2]
    targets = visible + list(meta.get("p2p_fast") or meta["p2p"][:25])
    t0 = time.time()
    row = {"id": meta["id"], "repo": meta["repo"], "date": meta["date"],
           "src_lines": meta["src_lines_changed"], "n_f2p": len(meta["f2p"]),
           "n_f2p_error": len(meta.get("f2p_error") or []), "n_p2p": len(meta["p2p"]),
           "max_candidates": max_candidates, "n_f2p_visible": len(visible)}
    try:
        res = solve_repository(work, targets, skill_store=store, learn_into_store=store is not None,
                               python_exe=meta["python"], max_candidates=max_candidates,
                               timeout_s=timeout_s, provenance={"task": meta["id"]})
    except Exception as e:
        row.update({"status": "ENGINE_ERROR", "error": f"{type(e).__name__}: {e}",
                    "trace": traceback.format_exc()[-1500:], "seconds": round(time.time() - t0, 1),
                    "found": False, "passed": False})
        return row
    row["status"] = res.get("status")
    row["seconds"] = round(time.time() - t0, 1)
    row["attempts"] = res.get("attempts")
    row["candidates_generated"] = res.get("candidates_generated")
    row["full_verifications"] = res.get("full_verifications")
    sites = res.get("localized_sites_top5") or []
    row["localized"] = [{"file": s["file"], "lineno": s["lineno"]} for s in sites]
    gl = gold_lines(task_dir, meta)
    row["in_G_file"] = any(s["file"] in gl for s in sites)
    row["in_G_line"] = any(s["lineno"] in {l + d for l in gl.get(s["file"], ()) for d in (-3, -2, -1, 0, 1, 2, 3)}
                           for s in sites)
    winner = res.get("winner")
    row["found"] = bool(res.get("verified") and winner)
    if row["found"]:
        patched = winner.get("patched_files") or {winner["file"]: winner["patched_source"]}
        row["patched_files"] = sorted(patched)
        row["touched_tests"] = sorted(set(patched) & set(meta["test_files"]))
        row["repair_desc"] = (winner.get("description") or "")[:200]
        if row["touched_tests"]:
            row.update({"passed": False, "grade": {"reason": "patched a test file"}})
        else:
            g = grade(task_dir, meta, patched, DATA / "run" / (meta["id"] + "__grade"))
            g["visible_ok"] = all(x == "PASSED" for x in
                                  (H.run_pytest(meta["python"], DATA / "run" / (meta["id"] + "__grade"),
                                                visible, timeout_s=300)[0].get(n) for n in visible))
            row["grade"] = g
            row["passed"] = g["passed"]
    else:
        row["passed"] = False
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="learning", choices=["learning", "reset"])
    ap.add_argument("--max-candidates", type=int, default=40)
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    tasks = sorted((DATA / "tasks").glob("*/task.json"))
    metas = []
    for p in tasks:
        try:
            m = json.loads(p.read_text())
        except Exception:
            continue  # a task dir can vanish while the harvester is still gating it
        if "f2p" in m:
            metas.append(m)
    metas.sort(key=lambda m: (m["date"], m["id"]))  # stream order = commit time
    if a.only:
        metas = [m for m in metas if any(o in m["id"] for o in a.only)]
    if a.limit:
        metas = metas[: a.limit]
    out = pathlib.Path(a.out or (DATA / "results" / f"{a.arm}.jsonl"))
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            try:
                done.add(json.loads(line)["id"])
            except Exception:
                pass
    store: dict | None = {} if a.arm == "learning" else None
    store_path = DATA / "results" / f"store_{a.arm}.json"
    if a.arm == "learning" and store_path.exists():
        store = json.loads(store_path.read_text())  # resume the stream where it stopped
    with open(out, "a", buffering=1) as f:
        for i, meta in enumerate(metas):
            if meta["id"] in done:
                # keep the store's stream position consistent when resuming
                continue
            tdir = DATA / "tasks" / meta["id"]
            if not (tdir / "task.json").exists():
                continue
            if a.arm == "reset":
                store = None
            row = run_one(tdir, store, a.max_candidates, a.timeout)
            row["arm"] = a.arm
            row["stream_index"] = i
            row["store_skills"] = len((store or {}).get("skills", {})) if store is not None else 0
            f.write(json.dumps(row) + "\n")
            if store is not None:
                store_path.write_text(json.dumps(store))
            print(f"[{i+1}/{len(metas)}] {meta['id'][:44]:44s} {row['status']:12s} "
                  f"found={int(row['found'])} passed={int(row['passed'])} "
                  f"inG(file/line)={int(row.get('in_G_file',0))}/{int(row.get('in_G_line',0))} "
                  f"{row['seconds']}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
