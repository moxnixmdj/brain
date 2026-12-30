"""Regression tests for Iter V (`V1 + V2 + V3`):
- V1: C++17 Family AJ (`ARC-TSL` depth-2 A_tau composition, Object-Graph conditional rewrite + sdmhans check, D4 masked symmetry restore)
- V2: 100% `canonical/swe_kernel` wiring (`localize_swe_lesson`, `check_transform_contracts`, `audit_rule_scope_and_basis`,
      `analyze_caller_pins_and_premises`, `get_retained_repair_tools`), Rattle-style `verify_with_reference_twin`,
      multi-statement `E-Stitch` collapse, and `self_compile_swe_episode`
- V3: `dsh-companion-memory` stale-fact tombstone invalidation, `dsh-agent-memory` error-fingerprint auto-lessonizer (`>= 2`),
      and `graph-memory` quarantine guard inside `compile_experience_and_verify`
"""

from __future__ import annotations

import pathlib

from canonical.runtime._zw_world_kb import StructuredWorldKB, get_default_world_kb
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_iter_v1_cpp_family_aj_masked_symmetry_and_obj_cond() -> None:
    # 1. AJ4: General D4 masked horizontal symmetry restoration + crop (mask color 8)
    def make_sym_task(h: int, w: int, mask_box: tuple[int, int, int, int], seed: int):
        g = [[0] * w for _ in range(h)]
        for r in range(h):
            for c in range(w // 2):
                v = ((r * 3 + c * 5 + seed) % 4) + 1
                g[r][c] = v
                g[r][w - 1 - c] = v
        r0, r1, c0, c1 = mask_box
        crop = [row[c0 : c1 + 1] for row in g[r0 : r1 + 1]]
        masked = [row[:] for row in g]
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                masked[r][c] = 8
        return masked, crop

    tr1_in, tr1_out = make_sym_task(8, 8, (1, 3, 1, 2), seed=1)
    tr2_in, tr2_out = make_sym_task(8, 8, (2, 4, 5, 6), seed=2)
    te_in, te_out = make_sym_task(8, 8, (3, 5, 1, 2), seed=3)

    res = solve_arc_task_cpp(
        [{"input": tr1_in, "output": tr1_out}, {"input": tr2_in, "output": tr2_out}],
        [te_in],
        budget_ms=120,
    )
    assert res["solved_train"] is True
    assert res["predictions"][0] == te_out

    # 2. AJ2+AJ3: Object-graph conditional rewrite (isolated singleton dot -> erase to bg 0) + color equivariance
    def make_dot_task(fg_rect: int, dot_c: int):
        g = [[0] * 7 for _ in range(7)]
        for r in range(1, 3):
            for c in range(1, 4):
                g[r][c] = fg_rect
        out = [row[:] for row in g]
        g[5][5] = dot_c
        return g, out

    d1_in, d1_out = make_dot_task(2, 4)
    d2_in, d2_out = make_dot_task(3, 5)
    dt_in, dt_out = make_dot_task(6, 7)
    res2 = solve_arc_task_cpp(
        [{"input": d1_in, "output": d1_out}, {"input": d2_in, "output": d2_out}],
        [dt_in],
        budget_ms=120,
    )
    assert res2["solved_train"] is True
    assert res2["predictions"][0] == dt_out


def test_iter_v2_swe_kernel_full_wiring_twin_verifier_and_self_compile() -> None:
    core_txt = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted(pathlib.Path("canonical/runtime").glob("_zw_*.py")) + [pathlib.Path("canonical/runtime/unified_zero_weight_core_v1.py")]
    )
    swe_files = sorted(pathlib.Path("canonical/swe_kernel").rglob("*.py"))
    unwired = [p.stem for p in swe_files if p.stem != "__init__" and not p.stem.startswith("_") and p.stem not in core_txt]
    assert unwired == [], f"Unwired swe_kernel modules remain: {unwired}"

    core = UnifiedZeroWeightCoreV1()

    before = "def in_bounds(x, hi):\n    if x <= hi:\n        return True\n    return False\n"
    after = "def in_bounds(x, hi):\n    if x < hi:\n        return True\n    return False\n"
    twin_ok = "def in_bounds(x, hi):\n    return x < hi\n"
    twin_bad = "def in_bounds(x, hi):\n    return x <= hi\n"

    eq_pass = core.verify_with_reference_twin(after, twin_ok, [(3, 5), (5, 5), (7, 5)], entry_fn="in_bounds")
    assert eq_pass["equivalent"] is True and eq_pass["checked"] == 3 and eq_pass["weights"] == 0

    eq_fail = core.verify_with_reference_twin(after, twin_bad, [(5, 5)], entry_fn="in_bounds")
    assert eq_fail["equivalent"] is False and len(eq_fail["mismatches"]) == 1

    # Multi-statement E-Stitch collapse check
    s1 = "def f1(a):\n    if a is None or a < 0:\n        raise ValueError('bad')\n    return a + 1\n"
    s2 = "def f2(a):\n    if a is None or a < 0:\n        raise ValueError('bad')\n    return a + 2\n"
    s3 = "def f3(a):\n    if a is None or a < 0:\n        raise ValueError('bad')\n    return a + 3\n"
    col = core.compress_and_collapse_ast_library([s1, s2, s3])
    assert col["collapse_ratio"] > 1.3 and len(col["macros"]) >= 1

    # Full closed self-compiling episode
    ep = core.self_compile_swe_episode(
        before,
        after,
        task_id="iter_v_bounds_fix",
        probes=[(3, 5), (5, 5), (8, 5)],
        twin_code=twin_ok,
        entry_fn="in_bounds",
        error_msg="AssertionError at /tmp/run_12/test_mod.py line 42: in_bounds(5, 5) is True",
        fix_hint="use strict < boundary instead of <=",
        extra_snippets=[s1, s2],
    )
    assert ep["localization"]["localized"] is True
    assert ep["behavioral_pin"] is True
    assert ep["twin_verification"]["equivalent"] is True
    assert ep["gsw_admission"]["verified_admission"] is True
    assert ep["autolessonizer"]["count"] == 1
    assert ep["autolessonizer"]["lessonized"] is False

    # Exercise remaining swe_kernel bridges
    assert core.check_transform_contracts(after, "in_bounds")["weights"] == 0
    assert core.audit_rule_scope_and_basis({"pattern": "x <= hi", "replacement": "x < hi"}, before_src=before, after_src=after)["weights"] == 0
    assert "defined_names" in core.analyze_caller_pins_and_premises(after, test_source="assert not in_bounds(5, 5)", statement="fix boundary <= to <")
    assert core.get_retained_repair_tools()["weights"] == 0


def test_iter_v3_tombstone_invalidation_autolessonizer_and_quarantine() -> None:
    kb = StructuredWorldKB()

    # 1. Stale-fact tombstone invalidation updates FTS5 & HDT cleanly
    r1 = kb.upsert_triple_with_invalidation("iter_v_service_port", "port", "8080", source_id="v1")
    assert r1["invalidated"] == 0
    assert kb.lookup("iter_v_service_port", "port") == 8080

    r2 = kb.upsert_triple_with_invalidation("iter_v_service_port", "port", "9090", source_id="v2")
    assert r2["invalidated"] == 1
    assert kb.lookup("iter_v_service_port", "port") == 9090
    fts_hits = kb.search_fts5("iter_v_service_port port", limit=5)
    assert any(h["obj"] == "9090" for h in fts_hits)
    assert all(h["obj"] != "8080" for h in fts_hits)
    assert kb.query_hdt("what is iter_v_service_port port") == "9090"

    # 2. Error-fingerprint auto-lessonizer triggers at count >= 2 across noisy paths/line numbers
    e1 = kb.record_error_and_autolessonize(
        "KeyError at /tmp/ws_1/mod.py:17: 'new' at 0x7f11a0",
        fix_hint="convert hunk to hunks(old, new) before is_behavioural",
    )
    assert e1["count"] == 1 and e1["lessonized"] is False

    e2 = kb.record_error_and_autolessonize(
        "KeyError at /tmp/ws_99/mod.py:88: 'new' at 0x7f99b4",
        fix_hint="convert hunk to hunks(old, new) before is_behavioural",
    )
    assert e2["count"] == 2 and e2["lessonized"] is True
    assert e1["fingerprint"] == e2["fingerprint"]
    lesson_hits = kb.search_fts5("KeyError hunks is_behavioural", limit=5)
    assert any("convert hunk" in h["obj"] for h in lesson_hits)

    # 3. Graph-memory quarantine guard inside compile_experience_and_verify
    core = UnifiedZeroWeightCoreV1()
    bad_gsw = core.compile_experience_and_verify({
        "task_id": "bad_gsw_ep",
        "triples": [("valid_subj", "rel", ""), ("", "rel", "val")],
    })
    assert bad_gsw["quarantined"] == 2
    assert bad_gsw["verified_admission"] is False
    assert len(get_default_world_kb().quarantined) >= 2
