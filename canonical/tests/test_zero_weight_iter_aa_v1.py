"""Iter AA (`AA1 + AA2 + AA3`) zero-weight regression suite."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))


def test_aa1_arc_family_ao_and_wake_sleep() -> None:
    from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_corpus_wake_sleep, solve_arc_task_cpp

    # Synthetic genuine object-slide-to-anchor task (same-color block slides until 4-adjacent to minority anchor)
    t1_in = [
        [0, 0, 0, 0, 0, 0],
        [0, 1, 1, 0, 0, 0],
        [0, 1, 1, 0, 2, 0],
        [0, 0, 0, 0, 0, 0],
    ]
    t1_out = [
        [0, 0, 0, 0, 0, 0],
        [0, 0, 1, 1, 0, 0],
        [0, 0, 1, 1, 2, 0],
        [0, 0, 0, 0, 0, 0],
    ]
    t2_in = [
        [0, 0, 0, 0, 0, 0],
        [0, 0, 3, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 4, 4, 0, 0],
        [0, 0, 0, 0, 0, 0],
    ]
    t2_out = [
        [0, 0, 0, 0, 0, 0],
        [0, 0, 3, 0, 0, 0],
        [0, 0, 4, 4, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
    ]
    te_in = [
        [0, 0, 0, 0, 0, 0],
        [0, 5, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 6, 6, 0, 0, 0],
    ]
    te_exp = [
        [0, 0, 0, 0, 0, 0],
        [0, 5, 0, 0, 0, 0],
        [0, 6, 6, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
    ]
    res = solve_arc_task_cpp(
        [{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}],
        [te_in],
        budget_ms=60,
    )
    assert res["weights"] == 0
    assert res["solved_train"] is True
    assert res["predictions"][0] == te_exp
    assert str(res["program"]).startswith("AO:")

    ws = solve_arc_corpus_wake_sleep(
        [{"train": [{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}], "test": [{"input": te_in}]}],
        budget_ms=40,
    )
    assert ws["weights"] == 0
    assert ws["solved_train_count"] == 1


def test_aa2_negative_memory_exception_rewrite_and_bridges() -> None:
    from canonical.runtime._zw_world_kb import StructuredWorldKB
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

    kb = StructuredWorldKB()
    rec = kb.record_negative_attempt("sig_mod_x", "guard_none", "FAILED_REGRESSION")
    assert rec["weights"] == 0
    assert kb.is_negative_attempt("sig_mod_x", "guard_none") is True
    assert kb.is_negative_attempt("sig_mod_x", "exc_base_swap") is False

    src = "class MissingItemError(ValueError):\n    pass\n"
    cands = GetafixASTMiner().generate_candidates(src, [1])
    assert any("class MissingItemError(KeyError):" in c[0] for c in cands)

    core = UnifiedZeroWeightCoreV1()
    assert core.run_os_isolated()["weights"] == 0
    cap = core.manage_composition_capsule(action_ref="inspect", provides=["summary"], values={"summary": "ok"})
    assert cap["weights"] == 0 and cap["verified"]["status"] == "PASS"
    eo = core.verify_effect_oracle(".", "out", "print('ok')", goal="check file")
    assert eo["weights"] == 0
    rep = core.diagnose_and_repair_command("pytest -q", "ModuleNotFoundError: No module named 'foo'", 1)
    assert rep["weights"] == 0 and "diagnosis" in rep
    epi = core.prepare_swebench_epistemic({"instance_id": "django__django-11001", "problem_statement": "bug"})
    assert epi["weights"] == 0 and epi["repo_key"] == "django__django" and "bug" in epi["goal"]
    uvas = core.solve_universal_adaptive({"kind": "arithmetic", "expr": "2 + 2"})
    assert uvas["weights"] == 0


def test_aa3_raw_event_fts_cjk_skill_passk_and_ui_staleness() -> None:
    from canonical.runtime._zw_world_kb import StructuredWorldKB
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    kb = StructuredWorldKB()
    kb.append_raw_event_log("s1", "user", "Run pytest --strict && check pipeline -> output")
    kb.append_raw_event_log("s1", "assistant", "湖仓架构使用 SQLite FTS5 进行低延迟检索")

    hits_cjk = kb.search_event_log_fts("湖仓检索", session_id="s1")
    assert len(hits_cjk) >= 1 and "湖仓" in hits_cjk[0]["text"]

    hits_sym = kb.search_event_log_fts("--strict &&", session_id="s1")
    assert len(hits_sym) >= 1 and "--strict &&" in hits_sym[0]["text"]

    st0 = kb.propose_and_graduate_skill("verify_sql", "Run EXPLAIN QUERY PLAN before writing.", session_id="s1")
    assert st0["accepted"] is True
    st1 = kb.validate_and_activate_skill("verify_sql", passed=True, postcondition_ok=True, min_pass_k=2)
    assert st1["status"] == "validation"
    st2 = kb.validate_and_activate_skill("verify_sql", passed=True, postcondition_ok=True, min_pass_k=2)
    assert st2["status"] == "active"

    core = UnifiedZeroWeightCoreV1()
    nodes = [
        {"role": "button", "name": "Save", "bbox": [10, 120, 90, 150]},
        {"role": "button", "name": "Delete", "bbox": [10, 10, 90, 40]},
    ]
    stale = core.ground_ui_hybrid(
        "Click Save",
        nodes,
        ocr_tokens=[{"text": "Save", "left": 10, "top": 120, "width": 80, "height": 30}],
        expected_bbox=(10, 10, 90, 40),
        max_layout_shift_px=24.0,
    )
    assert stale["grounded"] is False and stale["mode"] == "stale_layout_rejected"

    rb = core.verify_ui_readback(["Saved"], a11y_nodes=[{"role": "status", "name": "Saved successfully"}])
    assert rb["verified"] is True and rb["weights"] == 0

    hs = core.run_harbor_science_agent()
    assert hs["weights"] == 0 and (hs.get("agent_class") == "HarborScienceAgent" or hs.get("agent"))
    lat = core.verify_cross_doc_effect_lattice({"goal": "consistency"}, {"status": "ok"})
    assert lat["weights"] == 0
