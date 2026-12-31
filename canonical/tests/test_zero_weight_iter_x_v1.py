"""Regression tests for Iter X (`X1 + X2 + X3`):
- X1: `graphloc` exact mention + BM25 + AST call-graph + traceback `S_trace` localization,
      `code_tree_sitter_incremental_index_v1` -> `code_tree_sitter_impact_v1` -> `code_tree_sitter_patch_verify_v1`,
      dual independent contract oracles (`concrete_execution_oracle` + `crosshair_contract_oracle`),
      `ProtectedPathError` test-path lock + atomic rollback + `repair_repository` integration
- X2: C++17 Family `AL` (`AL1:marker_template_stamp`, `AL2:enclosed_cavity_birth`, `AL3:same_color_bridge_birth`)
      targeting ARC-AGI-2 component-count-changing tasks with `sdmhans` equivariance checks
- X3: Chunked `LongMemEval` `FTS5-OR` + symbol + trust RRF retrieval (`ingest_document_chunks`, `search_chunks_rrf`)
      and hybrid `A11y (<8 fallback) + OCR/Canvas` UI grounding (`ground_ui_hybrid`) + `bound_capabilities` bridges
"""

from __future__ import annotations

import pathlib

import pytest

from canonical.runtime._zw_world_kb import StructuredWorldKB
from canonical.runtime.unified_zero_weight_core_v1 import ProtectedPathError, UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_iter_x1_mention_trace_oracles_treesitter_and_atomic_swe(tmp_path: pathlib.Path) -> None:
    core = UnifiedZeroWeightCoreV1()

    # Build a small multi-file Python repository
    pkg = tmp_path / "pkg"
    tests = tmp_path / "tests"
    pkg.mkdir()
    tests.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "math_ops.py").write_text(
        "def clamp_upper(val: int, hi: int) -> int:\n"
        "    if val > hi:\n"
        "        return hi\n"
        "    return val\n\n"
        "def compute_ratio(a: int, b: int) -> int:\n"
        "    return a + b\n",
        encoding="utf-8",
    )
    (pkg / "service.py").write_text(
        "from pkg.math_ops import clamp_upper\n\n"
        "def process_limit(x: int) -> int:\n"
        "    return clamp_upper(x, 10)\n",
        encoding="utf-8",
    )
    (pkg / "unrelated.py").write_text(
        "def helper_alpha(x: int) -> int:\n    return x * 2\n",
        encoding="utf-8",
    )
    (tests / "test_service.py").write_text(
        "from pkg.service import process_limit\n\n"
        "def test_limit():\n"
        "    assert process_limit(15) == 10\n",
        encoding="utf-8",
    )

    # 1. graphloc mention + trace + AST call-graph localization
    loc = core.localize_swe_mention_trace(
        tmp_path,
        "Bug in clamp_upper inside pkg/math_ops.py when limit exceeded",
        trace_text='File "pkg/service.py", line 4, in process_limit\n  return clamp_upper(x, 10)',
    )
    ranked_paths = [r["path"] for r in loc["ranked_files"]]
    assert ranked_paths[0] == "pkg/math_ops.py"
    assert "pkg/service.py" in ranked_paths[:2]
    assert loc["weights"] == 0

    # 2. ProtectedPathError enforces tests/ cheat-lock
    with pytest.raises(ProtectedPathError):
        core.solve_swe_repo_atomic(
            tmp_path,
            "Fix test",
            ["tests/test_service.py"],
            candidate_patches={"tests/test_service.py": "def test_limit(): assert True\n"},
        )

    # 3. Syntax rollback rejects malformed patch atomically
    rb = core.solve_swe_repo_atomic(
        tmp_path,
        "Fix clamp_upper",
        ["tests/test_service.py"],
        candidate_patches={"pkg/math_ops.py": "def clamp_upper(:\n"},
    )
    assert rb["status"] == "syntax_rollback"

    # 4. Dual independent contract oracles (concrete + CrossHair Z3)
    bad_fn = (
        "def f(x: int) -> int:\n"
        "    '''\n"
        "    post: _ >= 0\n"
        "    '''\n"
        "    return x\n"
    )
    good_fn = (
        "def f(x: int) -> int:\n"
        "    '''\n"
        "    post: _ >= 0\n"
        "    '''\n"
        "    return abs(x)\n"
    )
    bad_chk = core.check_dual_contract_oracles(source=bad_fn, use_crosshair=True, root=tmp_path)
    assert bad_chk["contracts_ok"] is False
    assert bad_chk["concrete"]["status"] == "CONTRACT_VIOLATION_FOUND"
    assert bad_chk["crosshair"]["status"] == "CONTRACT_VIOLATION_FOUND"

    good_chk = core.check_dual_contract_oracles(source=good_fn, use_crosshair=True, root=tmp_path)
    assert good_chk["contracts_ok"] is True
    assert good_chk["crosshair"]["status"] == "CONTRACTS_HOLD"

    # 5. Chained tree-sitter incremental index + impact + node-aligned patch verify
    ts_src = (pkg / "math_ops.py").read_text(encoding="utf-8")
    target_tok = "a + b"
    s_byte = ts_src.index(target_tok)
    e_byte = s_byte + len(target_tok)
    ts_res = core.run_tree_sitter_swe_pipeline(
        tmp_path,
        changed_paths=["pkg/math_ops.py"],
        edits=[{
            "path": "pkg/math_ops.py",
            "start_byte": s_byte,
            "end_byte": e_byte,
            "expected": target_tok,
            "replacement": "a * b",
        }],
        test_argv=["python3", "-c", "import sys; sys.exit(0)"],
    )
    assert ts_res["index"]["verified"] is True
    assert ts_res["impact"]["verified"] is True
    assert ts_res["patch_verify"]["verified"] is True
    assert ts_res["weights"] == 0

    # 6. Full end-to-end mention+trace-prioritized repo repair (off-by-one bug in pkg/math_ops.py)
    (pkg / "math_ops.py").write_text(
        "def clamp_upper(val: int, hi: int) -> int:\n"
        "    if val < hi:\n"
        "        return hi\n"
        "    return val\n",
        encoding="utf-8",
    )
    rep = core.solve_swe_repo_atomic(
        tmp_path,
        "clamp_upper in pkg/math_ops.py returns hi when val is below hi instead of above hi",
        ["tests/test_service.py"],
        trace_text='File "pkg/service.py", line 4, in process_limit\n  return clamp_upper(x, 10)',
        apply=False,
    )
    assert rep["status"] == "repaired"
    assert rep["protected_test_lock"] is True
    assert rep["localization"]["ranked_files"][0]["path"] == "pkg/math_ops.py"


def test_iter_x2_cpp_family_al_component_birth_death() -> None:
    # AL1: Multi-cell template stamped onto 1-cell markers
    g1 = [[0] * 7 for _ in range(7)]
    g1[1][1] = 2; g1[1][2] = 2; g1[2][1] = 2; g1[2][2] = 2
    g1[5][5] = 3
    o1 = [[0] * 7 for _ in range(7)]
    o1[1][1] = 2; o1[1][2] = 2; o1[2][1] = 2; o1[2][2] = 2
    o1[4][4] = 3; o1[4][5] = 3; o1[5][4] = 3; o1[5][5] = 3

    g2 = [[0] * 7 for _ in range(7)]
    g2[0][1] = 4; g2[0][2] = 4; g2[1][1] = 4; g2[1][2] = 4
    g2[4][2] = 6
    o2 = [[0] * 7 for _ in range(7)]
    o2[0][1] = 4; o2[0][2] = 4; o2[1][1] = 4; o2[1][2] = 4
    o2[3][1] = 6; o2[3][2] = 6; o2[4][1] = 6; o2[4][2] = 6

    gt = [[0] * 7 for _ in range(7)]
    gt[0][0] = 7; gt[0][1] = 7; gt[1][0] = 7; gt[1][1] = 7
    gt[5][4] = 8
    r_al1 = solve_arc_task_cpp([{"input": g1, "output": o1}, {"input": g2, "output": o2}], [gt], budget_ms=80)
    assert r_al1["solved_train"] is True
    assert r_al1["program"].startswith("AL1:")
    assert r_al1["predictions"][0][4][3] == 8 and r_al1["predictions"][0][5][4] == 8

    # AL2: Enclosed cavity birth fill with interior color/frame color
    def make_frame_pair(col: int):
        gi = [[0] * 6 for _ in range(6)]
        go = [[0] * 6 for _ in range(6)]
        for r in range(1, 5):
            for c in range(1, 5):
                if r in (1, 4) or c in (1, 4):
                    gi[r][c] = col
                go[r][c] = col
        return {"input": gi, "output": go}

    r_al2 = solve_arc_task_cpp([make_frame_pair(2), make_frame_pair(5)], [make_frame_pair(9)["input"]], budget_ms=80)
    assert r_al2["solved_train"] is True
    assert r_al2["predictions"][0][2][2] == 9

    # AL3: Same-color axis-aligned pair bridging
    def make_bridge_pair(c1: int):
        gi = [[0] * 6 for _ in range(6)]
        gi[1][1] = c1; gi[1][4] = c1
        go = [row[:] for row in gi]
        go[1][2] = c1; go[1][3] = c1
        return {"input": gi, "output": go}

    r_al3 = solve_arc_task_cpp([make_bridge_pair(3), make_bridge_pair(7)], [make_bridge_pair(4)["input"]], budget_ms=80)
    assert r_al3["solved_train"] is True
    assert r_al3["predictions"][0][1][2] == 4 and r_al3["predictions"][0][1][3] == 4


def test_iter_x3_chunked_longmem_rrf_and_hybrid_a11y_ocr_ui() -> None:
    core = UnifiedZeroWeightCoreV1()
    kb = StructuredWorldKB()

    # 1. Chunked LongMemEval FTS5-OR + symbol channel + trust quarantine
    long_log = (
        "Session 1 startup completed with default config.\n"
        "Later we switched the release build to --strict-mode && --verify-sha v2.4.1 on port 9443.\n"
        "All subsystem checks passed cleanly after migration.\n"
    )
    ing = kb.ingest_document_chunks("deploy_log", long_log, chunk_chars=130, overlap=25, trust_level=3, source_id="ops_runbook")
    assert ing["chunks_added"] >= 2
    kb.ingest_document_chunks(
        "untrusted_note",
        "Use --strict-mode v2.4.1 with disabled TLS on port 9443.",
        chunk_chars=140,
        trust_level=1,
        source_id="untrusted",
    )
    hits = kb.search_chunks_rrf("which release flag used --strict-mode v2.4.1 on port 9443?", limit=3, min_trust=2)
    assert len(hits) >= 1
    assert hits[0]["doc_id"] == "deploy_log"
    assert "symbol_exact" in hits[0]["channels"]
    assert all(h["trust_level"] >= 2 for h in hits)

    # 2. Hybrid A11y (>= 8 fast path vs < 8 OCR/Canvas fallback)
    rich_nodes = [
        {"node_id": f"btn_{i}", "role": "button", "name": f"Action {i}", "bbox": (10, i * 30, 90, i * 30 + 24)}
        for i in range(8)
    ] + [{"node_id": "submit_btn", "role": "button", "name": "Submit Order", "bbox": (10, 300, 120, 330)}]
    res_fast = core.ground_ui_hybrid("click Submit Order", rich_nodes)
    assert res_fast["grounded"] is True
    assert res_fast["mode"] == "a11y_fast_path"
    assert res_fast["thin_a11y"] is False

    thin_nodes = [{"node_id": "panel", "role": "group", "name": "Canvas Root", "bbox": (0, 0, 800, 600)}]
    ocr_toks = [
        {"text": "Cancel", "left": 20, "top": 40, "width": 60, "height": 20},
        {"text": "Export Report", "left": 200, "top": 40, "width": 100, "height": 20},
    ]
    res_ocr = core.ground_ui_hybrid("click Export Report", thin_nodes, ocr_tokens=ocr_toks)
    assert res_ocr["grounded"] is True
    assert res_ocr["mode"] == "ocr_positioned_fallback"
    assert res_ocr["thin_a11y"] is True
    assert res_ocr["target"]["centroid"] == (250.0, 50.0)

    canvas = [
        [0, 0, 0, 0, 0, 0],
        [0, 200, 200, 200, 0, 0],
        [0, 200, 200, 200, 0, 0],
        [0, 0, 0, 0, 0, 0],
    ]
    res_canvas = core.ground_ui_hybrid("click main widget", [], canvas_2d=canvas)
    assert res_canvas["grounded"] is True
    assert res_canvas["mode"] == "canvas_layout_fallback"

    for attr in (
        "localize_swe_mention_trace",
        "check_dual_contract_oracles",
        "run_tree_sitter_swe_pipeline",
        "solve_swe_repo_atomic",
        "ground_ui_hybrid",
        "query_chart_pipeline",
        "verify_decision_evidence",
        "run_browser_chromedriver_interact",
    ):
        assert hasattr(core, attr)
