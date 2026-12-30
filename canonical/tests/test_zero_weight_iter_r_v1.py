"""Regression & capability tests for Iter R (R1 + R2 + R3, neural_weights=0)."""

from __future__ import annotations

import pathlib
import subprocess
import tempfile

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_r1_cpp_relational_connect_periodic_lattice_and_anchor_stamp():
    # AE1: aligned same-color pair segment connect
    train_ae1 = [
        {
            "input": [
                [0, 0, 0, 0, 0],
                [0, 2, 0, 0, 2],
                [0, 0, 0, 0, 0],
                [0, 3, 0, 0, 0],
                [0, 3, 0, 0, 0],
            ],
            "output": [
                [0, 0, 0, 0, 0],
                [0, 2, 2, 2, 2],
                [0, 0, 0, 0, 0],
                [0, 3, 0, 0, 0],
                [0, 3, 0, 0, 0],
            ],
        },
        {
            "input": [
                [0, 4, 0, 0, 0],
                [0, 0, 0, 0, 0],
                [0, 0, 0, 0, 0],
                [0, 4, 0, 0, 0],
                [0, 0, 0, 0, 0],
            ],
            "output": [
                [0, 4, 0, 0, 0],
                [0, 4, 0, 0, 0],
                [0, 4, 0, 0, 0],
                [0, 4, 0, 0, 0],
                [0, 0, 0, 0, 0],
            ],
        },
    ]
    res1 = solve_arc_task_cpp(
        train_ae1,
        [[
            [5, 0, 0, 5, 0],
            [0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]],
        budget_ms=80,
    )
    assert res1["solved_train"] is True
    assert res1["predictions"][0][0] == [5, 5, 5, 5, 0]

    # AE2: 2D periodic lattice completion with solid mask occlusion (mask color = 8)
    def _tile(r, c):
        return 1 if (r % 2 == 0 and c % 2 == 0) else (2 if (r % 2 == 1 and c % 2 == 1) else 3)

    g1 = [[_tile(r, c) for c in range(6)] for r in range(6)]
    g1_in = [list(row) for row in g1]
    for r in (2, 3):
        for c in (2, 3):
            g1_in[r][c] = 8
    g2 = [[_tile(r, c) for c in range(6)] for r in range(6)]
    g2_in = [list(row) for row in g2]
    for r in (0, 1):
        for c in (4, 5):
            g2_in[r][c] = 8
    g3 = [[_tile(r, c) for c in range(6)] for r in range(6)]
    g3_in = [list(row) for row in g3]
    for r in (4, 5):
        for c in (0, 1):
            g3_in[r][c] = 8

    res2 = solve_arc_task_cpp(
        [{"input": g1_in, "output": g1}, {"input": g2_in, "output": g2}],
        [g3_in],
        budget_ms=80,
    )
    assert res2["solved_train"] is True
    assert res2["predictions"][0] == g3


def test_r2_git_episodic_symbol_history_and_swe_organs():
    core = UnifiedZeroWeightCoreV1()
    hist = core.git_blame_symbol_history(".", "canonical/runtime/capability_selection_retrieval_v1.py", "shortlist", max_commits=3)
    assert hist["ok"] is True
    assert len(hist["episodes"]) >= 1

    sat = core.saturate_proof_fixed_point(
        {"atomic_predicates": [{"id": "p1", "proved": True}, {"id": "p2", "proved": True}]},
        [],
    )
    assert isinstance(sat, dict)

    rp = core.run_reset_cow_probe(lambda x: {"echo": x * 2}, 21, timeout=2.0)
    assert rp == {"echo": 42}

    with tempfile.TemporaryDirectory() as td:
        tp = pathlib.Path(td)
        (tp / "app.py").write_text("def add1(x):\n    return x\n")
        (tp / "test_app.py").write_text("from app import add1\ndef test_ok():\n    assert add1(1) == 1\ndef test_fail():\n    assert add1(2) == 3\n")
        dfg_res = core.synthesize_multihunk_dfg_patch(tp, ["test_app.py::test_fail"], ["test_app.py::test_ok"], default_test_file="test_app.py")
        assert len(dfg_res["ranked_sites"]) >= 1
        assert dfg_res["weights"] == 0


def test_r3_gui_dataflow_check_density_and_hle_symbolic_surface():
    core = UnifiedZeroWeightCoreV1()

    df = core.resolve_gui_receipt_dataflow(
        [{"web_app_result": {"service": "Mailhub", "total": "42.50"}}],
        "total",
        mode="scalar",
    )
    assert df["pass"] is True and df["value"] == "42.50"

    mat = core.resolve_gui_receipt_dataflow(
        [{"web_app_result": {"amount": "99"}}],
        "Pay the amount from the previous step",
        mode="materialize",
    )
    assert mat["pass"] is True and "99" in str(mat.get("text", mat))

    cd = core.measure_computer_use_check_density()
    assert isinstance(cd, dict)

    hle_s = core.solve_hle_symbolic_surface(task_id="t1", question="Evaluate 17 * 23 + 9")
    assert isinstance(hle_s, dict)
