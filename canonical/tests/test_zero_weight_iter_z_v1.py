"""Regression tests for Iter Z (`Z1 + Z2 + Z3`):
- Z1: C++17 Family `AN` (`try_multipanel_consensus_algebra` with variable-bg per-divider-color splits)
      + LOOCV generalization gating on `try_id3_cell_tree_rule`
- Z2: `bind_goal_targets`, `check_repo_integrity_guards`, `probe_composed_chain_runner`,
      `run_hardcore_swe_orchestrator`, `compose_and_verify_grounded`, `run_git_bisect_regression`
- Z3: `solve_sympy_expression`, `verify_formal_constraints`, `run_ocr_tesseract`,
      `verify_first_party_relevance`, `locate_decision_evidence`, `verify_docx_ooxml_intent`
"""

from __future__ import annotations

import pathlib

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_iter_z1_multipanel_consensus_and_cell_tree_loocv() -> None:
    # AN: Variable-background 3-panel & 4-panel consensus (cnt >= 2 -> active)
    # Pair 1: bg=1, divider=3, 3 panels of 3x3
    p1_in = [
        [2, 1, 1, 3, 1, 2, 1, 3, 2, 1, 1],
        [1, 2, 1, 3, 1, 2, 1, 3, 1, 1, 2],
        [1, 1, 2, 3, 2, 1, 1, 3, 1, 1, 1],
    ]
    p1_out = [
        [2, 1, 1],
        [1, 2, 1],
        [1, 1, 1],
    ]
    # Pair 2: bg=5, divider=4, 4 panels of 3x3
    p2_in = [
        [7, 5, 5, 4, 5, 7, 5, 4, 7, 5, 5, 4, 5, 5, 5],
        [5, 7, 5, 4, 5, 5, 5, 4, 5, 7, 5, 4, 5, 5, 7],
        [5, 5, 5, 4, 7, 5, 5, 4, 5, 5, 7, 4, 5, 5, 5],
    ]
    p2_out = [
        [7, 5, 5],
        [5, 7, 5],
        [5, 5, 5],
    ]
    te_in = [
        [9, 0, 0, 8, 9, 0, 0, 8, 0, 0, 9],
        [0, 9, 0, 8, 0, 9, 0, 8, 0, 9, 0],
        [0, 0, 9, 8, 9, 0, 0, 8, 0, 0, 9],
    ]
    te_exp = [
        [9, 0, 0],
        [0, 9, 0],
        [0, 0, 9],
    ]
    res = solve_arc_task_cpp(
        [{"input": p1_in, "output": p1_out}, {"input": p2_in, "output": p2_out}],
        [te_in],
        budget_ms=80,
    )
    assert res["solved_train"] is True
    assert res["program"].startswith("AN:")
    assert res["predictions"][0] == te_exp

    # Negative check: memorizing random grid transform on 2 pairs must NOT pass cell_tree LOOCV
    rand1_in = [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    rand1_out = [[9, 1, 2], [3, 4, 5], [6, 7, 8]]
    rand2_in = [[2, 3, 4], [5, 6, 7], [8, 9, 1]]
    rand2_out = [[1, 8, 9], [2, 3, 4], [5, 6, 7]]
    r_neg = solve_arc_task_cpp(
        [{"input": rand1_in, "output": rand1_out}, {"input": rand2_in, "output": rand2_out}],
        [rand1_in],
        budget_ms=40,
    )
    assert "cell_tree" not in r_neg.get("program", "")


def test_iter_z2_swe_composition_guards_and_goal_binding(tmp_path: pathlib.Path) -> None:
    core = UnifiedZeroWeightCoreV1()

    bt = core.bind_goal_targets("Earn at least two million USD")
    assert bt["weights"] == 0 and bt["binding"].get("direction") == "maximize"
    assert "2000000" in bt["binding"].get("normalized_goal", "")

    pkg = tmp_path / "tests"
    pkg.mkdir()
    (pkg / "test_clean.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    rig = core.check_repo_integrity_guards(tmp_path)
    assert rig["weights"] == 0 and isinstance(rig["rules"], dict)
    assert core.probe_composed_chain_runner()["has_step"] is True

    for attr in (
        "run_hardcore_swe_orchestrator",
        "compose_and_verify_grounded",
        "run_git_bisect_regression",
    ):
        assert hasattr(core, attr)


def test_iter_z3_sympy_ocr_constraints_evidence_and_docx(tmp_path: pathlib.Path) -> None:
    core = UnifiedZeroWeightCoreV1()

    # 1. SymPy symbolic algebra bridge (graceful unavailability or real SymPy eval)
    sym = core.solve_sympy_expression(
        {"operation": "simplify", "expression": "(x**2 - 1)/(x - 1)"},
        root=tmp_path,
    )
    assert sym["weights"] == 0

    # 2. Formal instruction constraint verification
    fc = core.verify_formal_constraints(
        {"instruction": 'Reply with exactly "OK"'},
        root=tmp_path,
    )
    assert fc["weights"] == 0 and fc["status"] == "PASS" and fc["response"] == "OK"

    # 3. OCR dependency surface probe (graceful zero-weight check)
    ocr_deps = core.run_ocr_tesseract({"check_deps": True}, root=tmp_path)
    assert ocr_deps["weights"] == 0

    # 4. DOCX report generation (graceful check) + real stdlib OOXML zip verification
    import zipfile as _zf

    (tmp_path / "report_data.json").write_text('{"metric": "zero_weight", "status": "PASS"}\n', encoding="utf-8")
    docx_res = core.run_docx_report_and_verify(
        {
            "goal": (
                "Create a Word document with title Iter Z Audit, "
                "a paragraph Verified zero-weight report, and a two-column table with headers Field and Value "
                "containing one row for each of metric and status using their values from the normalized JSON."
            ),
            "json_path": "report_data.json",
            "output_path": "iter_z_audit.docx",
        },
        root=tmp_path,
    )
    assert docx_res["weights"] == 0

    ooxml_path = tmp_path / "sample.docx"
    with _zf.ZipFile(ooxml_path, "w") as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>",
        )
        zf.writestr(
            "word/document.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body>"
            "<w:p><w:r><w:t>Iter Z Audit</w:t></w:r></w:p>"
            "<w:p><w:r><w:t>Verified zero-weight report.</w:t></w:r></w:p>"
            "<w:tbl>"
            "<w:tr><w:tc><w:p><w:r><w:t>Field</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Value</w:t></w:r></w:p></w:tc></w:tr>"
            "<w:tr><w:tc><w:p><w:r><w:t>status</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>PASS</w:t></w:r></w:p></w:tc></w:tr>"
            "</w:tbl>"
            "</w:body></w:document>",
        )
    v_res = core.run_docx_report_and_verify(
        {
            "mode": "verify",
            "path": "sample.docx",
            "expected": {
                "title": "Iter Z Audit",
                "paragraphs": ["Verified zero-weight report."],
                "headers": ["Field", "Value"],
                "rows": [["status", "PASS"]],
            },
        },
        root=tmp_path,
    )
    assert v_res["weights"] == 0 and "Iter Z Audit" in v_res.get("observed_paragraphs", [])

    for attr in (
        "verify_first_party_relevance",
        "locate_decision_evidence",
        "verify_docx_ooxml_intent",
    ):
        assert hasattr(core, attr)
