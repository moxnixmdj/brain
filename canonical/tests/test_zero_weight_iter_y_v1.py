"""Regression tests for Iter Y (`Y1 + Y2 + Y3`):
- Y1: C++17 Family `AM` (`AM1:map_each_object` per-component combinators + `AM2:spatial_plus_color_morphism`
      decoupled linear-time color morphism) + `export_a_tau_macros`/`import_a_tau_macros` persistence
- Y2: `run_coupled_multi_hunk_swe` (non-monotonic 2-defect `crossed_nonmonotonic_valley` repair) +
      `run_shell_free_8stage_pipeline` + `verify_evidence_oracles` + `probe_live_solver_families`
- Y3: Ebbinghaus recall reinforcement (`strength_tau *= 1.5` on recall) + SHA-locked `>= 2` skill
      graduation + `decompose_broad_objective` + `run_docx_report_and_verify` + `query_chart_x_at_y`
"""

from __future__ import annotations

import pathlib

from canonical.runtime._zw_world_kb import StructuredWorldKB
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import (
    export_a_tau_macros,
    import_a_tau_macros,
    solve_arc_task_cpp,
)


def test_iter_y1_cpp_family_am_object_combinator_color_morphism_and_atau_persist() -> None:
    # AM1: Per-object flip_h inside each component's own bounding box
    def make_per_obj_pair(c1: int, c2: int):
        gi = [[0] * 8 for _ in range(8)]
        go = [[0] * 8 for _ in range(8)]
        # L-shape 1 at (1,1): [[c1, 0], [c1, c1]] -> flip_h -> [[0, c1], [c1, c1]]
        gi[1][1] = c1; gi[2][1] = c1; gi[2][2] = c1
        go[1][2] = c1; go[2][1] = c1; go[2][2] = c1
        # L-shape 2 at (4,4): [[c2, c2], [c2, 0]] -> flip_h -> [[c2, c2], [0, c2]]
        gi[4][4] = c2; gi[4][5] = c2; gi[5][4] = c2
        go[4][4] = c2; go[4][5] = c2; go[5][5] = c2
        return {"input": gi, "output": go}

    r_am1 = solve_arc_task_cpp([make_per_obj_pair(2, 3), make_per_obj_pair(5, 7)], [make_per_obj_pair(4, 9)["input"]], budget_ms=80)
    assert r_am1["solved_train"] is True
    assert r_am1["predictions"][0] == make_per_obj_pair(4, 9)["output"]

    # AM2: Spatial flip_h + decoupled functional color morphism (2->6, 3->8, 0->0)
    def make_morph_pair(in_grid):
        h, w = len(in_grid), len(in_grid[0])
        cmap = {0: 0, 2: 6, 3: 8}
        out = [[cmap[in_grid[r][w - 1 - c]] for c in range(w)] for r in range(h)]
        return {"input": in_grid, "output": out}

    g_tr1 = [[2, 0, 3], [0, 2, 0], [3, 3, 0]]
    g_tr2 = [[0, 3, 2], [2, 3, 0], [0, 0, 2]]
    g_te = [[3, 2, 0], [0, 3, 2], [2, 0, 3]]
    r_am2 = solve_arc_task_cpp([make_morph_pair(g_tr1), make_morph_pair(g_tr2)], [g_te], budget_ms=80)
    assert r_am2["solved_train"] is True
    assert r_am2["program"].startswith("AM2:")
    assert r_am2["predictions"][0] == make_morph_pair(g_te)["output"]

    # Cross-task A_tau export/import persistence
    before_n = len(export_a_tau_macros())
    assert before_n >= 6
    added = import_a_tau_macros([{"op1": 1, "op2": 4, "hits": 3}])
    assert added == 1
    macros = export_a_tau_macros()
    assert any(m["op1"] == 1 and m["op2"] == 4 and m["hits"] >= 3 for m in macros)


def test_iter_y2_coupled_swe_8stage_pipeline_oracles_and_families(tmp_path: pathlib.Path) -> None:
    core = UnifiedZeroWeightCoreV1()

    # 1. Coupled 2-defect non-monotonic repo (both defects must be fixed together!)
    pkg = tmp_path / "app"
    tests = tmp_path / "tests"
    pkg.mkdir()
    tests.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "calc.py").write_text(
        "def inc(x: int) -> int:\n"
        "    return x - 1\n\n"
        "def dbl(x: int) -> int:\n"
        "    return x * 3\n",
        encoding="utf-8",
    )
    (tests / "test_calc.py").write_text(
        "from app.calc import dbl, inc\n\n"
        "def test_coupled():\n"
        "    assert inc(0) == 1\n"
        "    assert dbl(inc(4)) == 10\n"
        "    assert dbl(inc(10)) == 22\n"
        "    assert dbl(2) == 4\n\n"
        "if __name__ == '__main__':\n"
        "    test_coupled()\n",
        encoding="utf-8",
    )

    rep = core.run_coupled_multi_hunk_swe(
        tmp_path,
        ["tests/test_calc.py"],
        issue_text="inc and dbl in app/calc.py fail coupled test_calc.py",
        session_id="sess_y_1",
        apply=False,
    )
    assert rep["status"] == "repaired"
    diff_blob = rep.get("patched_source") or "".join(p.get("unified_diff", "") for p in rep.get("coupled_patches", []))
    assert ("x + 1" in diff_blob or "+    return x + 1" in diff_blob) and ("x * 2" in diff_blob or "+    return x * 2" in diff_blob)
    assert rep["weights"] == 0

    # 2. Shell-free 8-stage pipeline
    pipe_res = core.run_shell_free_8stage_pipeline({"output_path": ".zw_pipe_y.json"}, root=tmp_path)
    assert pipe_res["verified"] is True and pipe_res["returncode"] == 0
    (tmp_path / ".zw_pipe_y.json").unlink(missing_ok=True)

    # 3. Evidence concrete + hypothesis property oracles
    src_ok = "def f(x: int) -> int:\n    '''\n    post: _ >= 0\n    '''\n    return abs(x)\n"
    ev_res = core.verify_evidence_oracles({"source": src_ok, "output_path": ".zw_ev_y.json"}, root=tmp_path)
    assert ev_res["concrete"]["verified"] is True
    assert ev_res["hypothesis"]["verified"] is True
    (tmp_path / ".zw_ev_y.json").unlink(missing_ok=True)
    (tmp_path / ".zw_ev_y.hyp.json").unlink(missing_ok=True)

    # 4. All execution_guard live_solver_families v2..v7 wired cleanly
    fam = core.probe_live_solver_families()
    assert all(fam["loaded"].values()) and fam["weights"] == 0


def test_iter_y3_ebbinghaus_recall_sha_skill_graduation_and_docx(tmp_path: pathlib.Path) -> None:
    core = UnifiedZeroWeightCoreV1()
    kb = StructuredWorldKB()

    # 1. Ebbinghaus recall reinforcement (tau = 7.0 -> 10.5 -> 15.75)
    kb.ingest_document_chunks("eb_doc", "Verify checksum with --verify-sha && --strict-flag.", chunk_chars=200, valid_from=1000.0)
    h1 = kb.search_chunks_rrf("which flag uses --verify-sha?", limit=1, now_ts=1000.0)
    assert len(h1) == 1 and h1[0]["recall_count"] == 1 and abs(h1[0]["strength_tau"] - 10.5) < 1e-6
    h2 = kb.search_chunks_rrf("which flag uses --verify-sha?", limit=1, now_ts=1000.0)
    assert h2[0]["recall_count"] == 2 and abs(h2[0]["strength_tau"] - 15.75) < 1e-6

    # 2. Zero-nag skill_propose + secret lint + SHA optimistic lock + >=2 session graduation
    bad = kb.propose_and_graduate_skill("leak_skill", "curl -H 'Authorization: Bearer secret_token_123456'", session_id="s1")
    assert bad["accepted"] is False and bad["reason"] == "LINT_SECURITY_REJECTED"

    s1 = kb.propose_and_graduate_skill("safe_ast_swap", "replace < with <= on inclusive upper bound", session_id="s1")
    assert s1["accepted"] is True and s1["status"] == "staged"
    conflict = kb.propose_and_graduate_skill(
        "safe_ast_swap", "override", session_id="s2", base_sha256="0" * 64
    )
    assert conflict["accepted"] is False and conflict["reason"] == "SHA_CONFLICT"
    s2 = kb.propose_and_graduate_skill(
        "safe_ast_swap",
        "replace < with <= on inclusive upper bound (verified)",
        session_id="s2",
        base_sha256=s1["sha256"],
    )
    assert s2["accepted"] is True and s2["status"] == "graduated"
    assert any(g["name"] == "safe_ast_swap" for g in kb.get_graduated_skills())

    # 3. Broad objective decomposition + bound capability bridges
    dec = core.decompose_broad_objective("Compare latency between local C++ synthesizer and Python fallback")
    assert dec["status"] == "DECOMPOSED" and dec["weights"] == 0
    for attr in ("run_docx_report_and_verify", "query_chart_x_at_y", "synthesize_decision_evidence"):
        assert hasattr(core, attr)
