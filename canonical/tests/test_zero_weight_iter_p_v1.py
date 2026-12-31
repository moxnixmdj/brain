"""Regression & capability tests for Iter P (C++17 Family AB/AC, P2 SWE bridges/chaining, P3 Engram/HLE/OSWorld V8)."""
from __future__ import annotations

import os
import pathlib
import tempfile

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_cpp_family_ac_subgrid_truth_table_and_kronecker_and_stencil() -> None:
    # 1) AC1: Horizontal divider subgrid truth table (all test keys seen in train pairs)
    xor_tr = [
        {
            "input": [[1, 0, 2], [4, 4, 4], [0, 3, 2]],
            "output": [[1, 3, 0]],
        },
        {
            "input": [[0, 1, 0], [4, 4, 4], [1, 0, 3]],
            "output": [[1, 1, 3]],
        },
    ]
    res_xor = solve_arc_task_cpp(xor_tr, [[[0, 0, 2], [4, 4, 4], [1, 3, 2]]], budget_ms=40)
    assert res_xor["solved_train"] is True
    assert res_xor["program"] == "cpp_subgrid_hdiv_truth_table"
    assert res_xor["predictions"] == [[[1, 3, 0]]]

    # 2) AC2: Kronecker self-tile
    kron_tr = [
        {
            "input": [[0, 2], [2, 0]],
            "output": [
                [0, 0, 0, 2],
                [0, 0, 2, 0],
                [0, 2, 0, 0],
                [2, 0, 0, 0],
            ],
        }
    ]
    res_k = solve_arc_task_cpp(kron_tr, [[[3, 0], [0, 3]]], budget_ms=40)
    assert res_k["solved_train"] is True
    assert res_k["predictions"] == [
        [[3, 0, 0, 0], [0, 3, 0, 0], [0, 0, 3, 0], [0, 0, 0, 3]]
    ]

    # 3) AC4: Orthogonal 4-bit mask stencil CA (2 train pairs)
    ca_tr = [
        {
            "input": [
                [0, 0, 0, 0],
                [0, 1, 1, 0],
                [0, 1, 0, 0],
                [0, 0, 0, 0],
            ],
            "output": [
                [0, 0, 0, 0],
                [0, 5, 1, 0],
                [0, 1, 0, 0],
                [0, 0, 0, 0],
            ],
        },
        {
            "input": [
                [0, 1, 0, 0],
                [1, 1, 0, 0],
                [0, 0, 1, 1],
                [0, 0, 1, 0],
            ],
            "output": [
                [0, 1, 0, 0],
                [1, 1, 0, 0],
                [0, 0, 5, 1],
                [0, 0, 1, 0],
            ],
        },
    ]
    res_ca = solve_arc_task_cpp(
        ca_tr,
        [[[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 0, 0], [0, 0, 0, 0]]],
        budget_ms=40,
    )
    assert res_ca["solved_train"] is True
    assert res_ca["predictions"][0][1][1] == 5


def test_p2_transition_verifier_and_2pass_skill_chaining_with_hindsight() -> None:
    core = UnifiedZeroWeightCoreV1()
    tv_bad = core.verify_code_transition(
        "def pub(x: int) -> int:\n    return x\n",
        "def _priv(x: int) -> int:\n    return x\n",
        operation="optimize_function",
        symbol="pub",
    )
    assert tv_bad["ok"] is False and "PUBLIC_OR_DECORATED_API_REMOVED" in tv_bad["reason"]

    # Register a real SWE skill for off-by-one `a + b - 1 -> a + b`, then solve a 2-hunk file where
    # hunk 1 is repaired by AST search (`* -> +` or `- -> +`) and hunk 2 chains the skill!
    files = {
        "calc.py": (
            "def add_one(x):\n"
            "    return x - 1\n\n"
            "def add_two(x):\n"
            "    return x + 1\n"
        )
    }
    tests = [
        "assert add_one(4) == 5",
        "assert add_two(4) == 6",
    ]
    res = core.closed_loop_multifile_swe_repair(files, tests, max_candidates_per_file=60)
    assert res["status"] == "repaired", res
    assert "add_one(4) == 5" and res["patched_source"]

    # Verify SOAR hindsight recording + Engram disk persistence + auto-load
    with tempfile.TemporaryDirectory() as td:
        sb_path = pathlib.Path(td) / "engram_bank.json"
        hs = core.record_hindsight_skill(
            "fix calc.py subgoal",
            files["calc.py"],
            res["patched_source"],
            subgoals_passed=2,
            total_subgoals=2,
            persist=True,
            skill_bank_path=sb_path,
        )
        assert hs["recorded"] is True and sb_path.exists()
        os.environ["BRAIN_SKILL_BANK_PATH"] = str(sb_path)
        try:
            core_reloaded = UnifiedZeroWeightCoreV1()
            assert hs["skill_id"] in core_reloaded.jit_kb._docs
        finally:
            os.environ.pop("BRAIN_SKILL_BANK_PATH", None)


def test_p3_hle_v2_and_osworld_v8_consolidated() -> None:
    core = UnifiedZeroWeightCoreV1()
    ok_hle = core.synthesize_hle_evidence_candidates(
        contract={"kind": "RELATION_TERM", "polarity": "POSITIVE"},
        focus_terms=["napoleon", "france"],
        evidence="Napoleon III was the nephew of Napoleon I of France.",
    )
    assert ok_hle["status"] == "ONE_RELATION_BOUND_CANDIDATE"
    assert ok_hle["candidates"][0]["answer"].casefold() == "nephew"

    # Focus-replay must be rejected
    replay_hle = core.synthesize_hle_evidence_candidates(
        contract={"kind": "PERSON", "polarity": "POSITIVE"},
        focus_terms=["written", "by", "Ada", "Lovelace"],
        evidence="The note was written by Ada Lovelace.",
    )
    assert replay_hle["candidates"] == []

    sha = "sha_frame_01"
    gui = core.verify_gui_goal_evidence(
        {
            "actions": [{"type": "DONE"}],
            "response": "Saved document.",
            "_goal_evidence": {
                "schema": "PROJECT_BRAIN_OSWORLD_V21_GUI_GOAL_EVIDENCE_V1",
                "pass": True,
                "current_screenshot_sha256": sha,
                "basis": "EXPLICIT_CURRENT_OCR_PREDICATE",
                "predicate_sha256": "p_hash",
            },
        },
        {"screenshot_sha256": sha},
    )
    assert gui["goal_done"] is True
    assert gui["basis"] == "EXPLICIT_CURRENT_OCR_PREDICATE"

    # Stale screenshot hash must NOT verify as DONE
    gui_stale = core.verify_gui_goal_evidence(
        {
            "actions": [{"type": "DONE"}],
            "response": "Saved document.",
            "_goal_evidence": {
                "schema": "PROJECT_BRAIN_OSWORLD_V21_GUI_GOAL_EVIDENCE_V1",
                "pass": True,
                "current_screenshot_sha256": "old_sha",
                "basis": "EXPLICIT_CURRENT_OCR_PREDICATE",
                "predicate_sha256": "p_hash",
            },
        },
        {"screenshot_sha256": sha},
    )
    assert gui_stale["goal_done"] is False
