"""Iter AB (`AB1 + AB2 + AB3`) zero-weight regression suite."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))


def test_ab1_arc_bitgrid_ap_template_stamp_and_ruler() -> None:
    from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp

    # Genuine AP1 multi-color template stamped onto matching-bbox monochrome targets
    t1_in = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 1, 2, 0, 0, 0, 0],
        [0, 3, 1, 0, 4, 4, 0],
        [0, 0, 0, 0, 4, 4, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    t1_out = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 1, 2, 0, 0, 0, 0],
        [0, 3, 1, 0, 1, 2, 0],
        [0, 0, 0, 0, 3, 1, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    t2_in = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 5, 5, 0, 6, 7, 0],
        [0, 5, 5, 0, 8, 6, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    t2_out = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 6, 7, 0, 6, 7, 0],
        [0, 8, 6, 0, 8, 6, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    te_in = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 9, 2, 0, 3, 3, 0],
        [0, 4, 9, 0, 3, 3, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    te_exp = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 9, 2, 0, 9, 2, 0],
        [0, 4, 9, 0, 4, 9, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    r = solve_arc_task_cpp(
        [{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}],
        [te_in],
        budget_ms=60,
    )
    assert r["weights"] == 0 and r["solved_train"] is True
    assert r["predictions"][0] == te_exp
    assert str(r["program"]).startswith("AP1:")


def test_ab2_hidden_engines_and_tier2_deopt() -> None:
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    core = UnifiedZeroWeightCoreV1()
    petri = core.plan_petri_articulation_subgoals([("s0", "s1"), ("s1", "s2")], "s0", "s2")
    assert petri["weights"] == 0 and "s1" in petri["subgoals"] and petri["petri_ready"] is True

    attr = core.attribute_trajectory_causally([(0, 0.2, 0.1), (1, 0.3, 0.6)])
    assert attr["weights"] == 0 and attr["steps"] == 2

    sch = core.verify_scheduler_oracles()
    assert sch["weights"] == 0 and sch["ranking"] >= 1

    sem = core.compile_semantic_acceptance_request("Add a parameter strict to total in pkg/util.py.")
    assert sem["weights"] == 0

    plan = core.compile_tier2_plan(
        "p_demo",
        [
            {"op": "bump", "args": {"delta": 2}, "preconditions": {"ready": True}},
            {"op": "mark", "args": {}, "preconditions": {"count": 2}},
        ],
    )
    handlers = {
        "bump": lambda st, delta=1: {"count": int(st.get("count", 0)) + int(delta)},
        "mark": lambda st: {"done": True},
    }
    ok_run = core.execute_tier2_with_deopt(plan, {"ready": True, "count": 0}, handlers)
    assert ok_run["ok"] is True and ok_run["deoptimized"] is False and ok_run["state"]["done"] is True

    deopt_run = core.execute_tier2_with_deopt(plan, {"ready": False, "count": 0}, handlers)
    assert deopt_run["ok"] is False and deopt_run["deoptimized"] is True and deopt_run["tripped_step"] == 0


def test_ab3_ast_donor_corpus_and_science_kb_pack() -> None:
    from canonical.runtime._zw_world_kb import StructuredWorldKB

    kb = StructuredWorldKB()
    idx = kb.index_ast_donor_corpus(["canonical/swe_kernel/egraph_and_deductive_synthesizer_v1.py"], max_files=5)
    assert idx["weights"] == 0 and idx["donors_indexed"] >= 1
    hits = kb.query_ast_donor_fts("memoize function target", limit=3)
    assert len(hits) >= 1 and hits[0]["weights"] == 0

    pk = kb.build_stdlib_and_science_kb_pack([{"domain": "math", "title": "CRT Chinese Remainder", "body": "x = a_i mod m_i pairwise coprime"}])
    assert pk["weights"] == 0 and pk["docs_indexed"] >= 5
    khits = kb.query_kb_pack_fts("Gibbs free energy CODATA")
    assert len(khits) >= 1 and "Gibbs" in khits[0]["title"] or "CODATA" in khits[0]["title"]
