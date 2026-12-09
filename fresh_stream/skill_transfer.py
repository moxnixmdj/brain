"""Leave-one-out ceiling of 'instant learning' on real fixes.

The claim under test: one verified fix becomes a reusable skill that solves a
*different* real fix.  Measured without circularity:

  for each task i, build a skill store from the gold fixes of every OTHER task
  (never from task i), then ask the repository's own skill proposer
  (`instant_swe_skill_store_v1`) for candidates at task i's changed region and
  compare them with task i's gold region.

Two numbers come out:
  admission  share of real fixes the store can abstract into a skill at all
  transfer   share of tasks whose gold edit is produced by a skill learned
             from other tasks (oracle localisation, so this is a ceiling)
"""
from __future__ import annotations

import ast
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import harvest as H  # noqa: E402
from canonical.runtime.instant_swe_skill_store_v1 import (  # noqa: E402
    _changed_region, induce_skill_from_verified_fix, new_store, propose_from_skills,
)


def main() -> int:
    tasks = []
    for tj in sorted((H.DATA / "tasks").glob("*/task.json")):
        try:
            m = json.loads(tj.read_text())
        except Exception:
            continue
        if "f2p" not in m:
            continue
        files = []
        for rel in m["src_files"]:
            b = (tj.parent / "files" / (rel + ".before")).read_text()
            a = (tj.parent / "files" / (rel + ".after")).read_text()
            files.append((rel, b, a))
        tasks.append((m["id"], files))
    n_fixes = sum(len(f) for _, f in tasks)
    admitted = 0
    region_found = 0
    transfer_hits = 0
    proposals_total = 0
    rows = []
    for i, (tid, files) in enumerate(tasks):
        store = new_store()
        n_adm = 0
        for j, (other, ofiles) in enumerate(tasks):
            if j == i:
                continue
            for rel, b, a in ofiles:
                try:
                    s = induce_skill_from_verified_fix(
                        store, before_source=b, after_source=a,
                        failure_context={"exception_type": "AssertionError"},
                        provenance={"task": other})
                except Exception:
                    s = None
                if s is not None:
                    n_adm += 1
        admitted += n_adm
        hit = False
        n_props = 0
        regions = 0
        for rel, b, a in files:
            try:
                region = _changed_region(b, a)
            except Exception:
                region = None
            if region is None:
                continue
            regions += 1
            b_node, a_node, mode = region
            try:
                gold = ast.unparse(a_node)
            except Exception:
                continue
            try:
                props = propose_from_skills(store, b_node, ast_position=mode)
            except Exception:
                props = []
            n_props += len(props)
            if any(p.get("code") == gold for p in props):
                hit = True
        region_found += 1 if regions else 0
        proposals_total += n_props
        transfer_hits += 1 if hit else 0
        rows.append({"id": tid, "skills_from_others": n_adm, "regions": regions,
                     "proposals_at_gold_site": n_props, "transfer_hit": hit})
    out = {
        "schema": "FRESH_STREAM_SKILL_TRANSFER_CEILING_V1",
        "tasks": len(tasks), "fixes": n_fixes,
        "skill_admissions_total_over_folds": admitted,
        "mean_skills_per_fold": round(admitted / max(1, len(tasks)), 2),
        "admission_rate_per_fix": round(admitted / max(1, len(tasks) * (n_fixes - 1)), 4),
        "tasks_with_any_proposal_at_gold_site": sum(1 for r in rows if r["proposals_at_gold_site"] > 0),
        "tasks_with_a_resolvable_changed_region": region_found,
        "transfer_hits_leave_one_out": transfer_hits,
        "transfer_rate": round(transfer_hits / max(1, len(tasks)), 4),
        "mean_proposals_at_gold_site": round(proposals_total / max(1, len(tasks)), 2),
        "rows": rows,
    }
    p = H.DATA / "results" / "skill_transfer.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
