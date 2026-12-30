"""Regression & capability tests for Iter Q (Q1 + Q2 + Q3, neural_weights=0)."""

from __future__ import annotations

import pathlib
import sqlite3
import tempfile
import time

from canonical.runtime.instant_swe_skill_store_v1 import (
    propose_from_delta_micro_ops,
    record_delta_micro_ops,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_q1_cpp_spatial_color_factored_and_kpanel_divider():
    # Spatial-color factored D1: crop_fg + learned color morphism (0->0, 1->4, 2->8)
    train_factored = [
        {
            "input": [
                [0, 0, 0, 0, 0],
                [0, 1, 2, 0, 0],
                [0, 2, 1, 0, 0],
                [0, 0, 0, 0, 0],
            ],
            "output": [
                [4, 8],
                [8, 4],
            ],
        },
        {
            "input": [
                [0, 0, 0, 0, 0],
                [0, 0, 1, 1, 0],
                [0, 0, 2, 1, 0],
                [0, 0, 0, 0, 0],
            ],
            "output": [
                [4, 4],
                [8, 4],
            ],
        },
    ]
    test_factored = [
        [
            [0, 0, 0, 0],
            [0, 2, 2, 0],
            [0, 1, 2, 0],
            [0, 0, 0, 0],
        ]
    ]
    res1 = solve_arc_task_cpp(train_factored, test_factored, budget_ms=80)
    assert res1["solved_train"] is True
    assert res1["predictions"][0] == [[8, 8], [4, 8]]

    # AC6: 3-panel uniform vertical divider OR-reduction (W_in = 3*2 + 2 = 8 -> W_out = 2)
    train_kpanel = [
        {
            "input": [
                [0, 3, 5, 0, 0, 5, 0, 0],
                [0, 0, 5, 3, 0, 5, 0, 3],
            ],
            "output": [
                [0, 3],
                [3, 3],
            ],
        },
        {
            "input": [
                [4, 0, 5, 0, 0, 5, 0, 4],
                [0, 0, 5, 4, 0, 5, 0, 0],
            ],
            "output": [
                [4, 4],
                [4, 0],
            ],
        },
    ]
    test_kpanel = [
        [
            [0, 7, 5, 7, 0, 5, 0, 0],
            [0, 0, 5, 0, 0, 5, 0, 7],
        ]
    ]
    res2 = solve_arc_task_cpp(train_kpanel, test_kpanel, budget_ms=80)
    assert res2["solved_train"] is True
    assert res2["predictions"][0] == [[7, 7], [0, 7]]


def test_q2_fast_micro_op_propose_and_organ_bridges():
    src = pathlib.Path("canonical/runtime/instant_swe_skill_store_v1.py").read_text()
    store: dict = {}
    record_delta_micro_ops(store, "def f(x):\n    return x < 10\n", "def f(x):\n    return x <= 10\n", repo="r")
    record_delta_micro_ops(store, "def g(a):\n    return a.strip()\n", "def g(a):\n    return str(a).strip()\n", repo="r")

    t0 = time.perf_counter()
    props = propose_from_delta_micro_ops(store, src, fault_lines=[2390, 2400], max_candidates=25)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    assert len(props) > 0
    assert dt_ms < 250.0  # fast cold parse + local compile check

    core = UnifiedZeroWeightCoreV1()
    with tempfile.TemporaryDirectory() as td:
        tmp_py = pathlib.Path(td) / "mod.py"
        tmp_py.write_text("def slow_fib(n: int) -> int:\n    if n <= 1:\n        return n\n    return slow_fib(n - 1) + slow_fib(n - 2)\n")
        mem_res = core.egraph_optimize_file(tmp_py, "slow_fib", mode="memoize")
        assert mem_res.get("ok") is True or "lru_cache" in tmp_py.read_text()

        j = core.open_repair_journal(pathlib.Path(td) / "journal.sqlite")
        assert hasattr(j, "enqueue") and hasattr(j, "recall")

    probe = core.probe_goal_native_tests("canonical/tests", "Memoize `slow_fib` in mod.py")
    assert "slow_fib" in probe["symbols"]
    assert "selected" in probe

    loc = core.futamura_localize_and_verify(
        "def bad(x):\n    return x + 1\n",
        ["assert bad(1) == 3"],
    )
    assert loc.get("weights", 0) == 0


def test_q3_synthesis_container_remefs_skillgraph_and_external_fts5():
    core = UnifiedZeroWeightCoreV1()

    # Bounded semantic graph synthesis + finite typed rule synthesis
    from canonical.runtime.g0_finite_typed_rule_synthesis import PredicateSpec, RuleExample

    rule = core.synthesize_finite_typed_rule(
        predicates=[
            PredicateSpec("has_key", "bool", {"observation_id": "p1"}),
            PredicateSpec("is_admin", "bool", {"observation_id": "p2"}),
        ],
        examples=[
            RuleExample("e1", frozenset({"has_key", "is_admin"}), True, {"observation_id": "e1"}),
            RuleExample("e2", frozenset({"has_key"}), False, {"observation_id": "e2"}),
        ],
        emit={"allow": True},
    )
    assert rule.get("status") == "SYNTHESIZED_UNIQUE"

    # Container exec bridge probe via mock exec_fn
    bridge = core.probe_and_activate_container_bridge(
        "/workspace",
        ".",
        lambda cmd, timeout: (0, "/usr/bin/python3\npytest 8.0\n", ""),
    )
    assert bridge.toolchain.workdir == "/workspace"

    # ReMeFS L0/L1/L2 progressive Markdown index + SkillGraph 5-pass resolver + external SQLite FTS5 pack
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        (td_p / "notes.md").write_text("# ARC Solver\nSpatial-color factorization decouples geometry from color maps.\nExtra L2 detail line.\n")
        cnt = core.mount_remefs_dir(td_p)
        assert cnt >= 1
        hits = core.query_remefs("factorization color", level="l1", limit=3)
        assert hits and "Spatial-color factorization" in hits[0]["content"]

        core.register_skill_graph(
            "memoize_python_fn",
            summary="Wrap pure recursive function with functools.lru_cache",
            aliases=["cache recursion", "lru_cache"],
            attrs={"domain": "swe"},
            edges=[("uses", "egraph_and_deductive_synthesizer_v1")],
        )
        sg_res = core.resolve_skill_graph("cache recursion")
        assert sg_res["hits"] and sg_res["hits"][0]["name"] == "memoize_python_fn"
        assert core.resolve_skill_graph("unseen xyzzy query").get("miss_logged") is True

        pack_db = td_p / "ext_pack.sqlite"
        conn = sqlite3.connect(pack_db)
        conn.execute("CREATE VIRTUAL TABLE kb_fts USING fts5(subj, pred, obj, tokenize='porter unicode61')")
        conn.execute("INSERT INTO kb_fts(subj, pred, obj) VALUES ('iter_q_fact', 'status', 'verified_zero_weight_pack')")
        conn.commit()
        conn.close()

        from canonical.runtime._zw_world_kb import StructuredWorldKB, mount_kb_pack

        kb = StructuredWorldKB()
        mounted = mount_kb_pack(pack_db, kb=kb)
        assert mounted == 1
        fts_hits = kb.search_fts5("iter_q_fact verified_zero_weight_pack", limit=3)
        assert any(h.get("obj") == "verified_zero_weight_pack" and h.get("external_pack") for h in fts_hits)
