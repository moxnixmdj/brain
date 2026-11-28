#!/usr/bin/env python3
"""Focused live tests for Minimal Epistemic Core v1 (Jobs 1+2+3+4a+5a), ARC-AGI-3 agent, Micro-Models, and UnifiedModel/Harbor wiring."""
from __future__ import annotations

import pathlib
import tarfile
import tempfile

from canonical.swe_kernel.minimal_epistemic_core_v1 import (
    DominoMemory,
    FastCoWVerifier,
    GitASTPrior,
    LiveIntrospector,
    LocalMicroModelBackend,
    PriorRepairEngine,
    SpecExtractor,
)


def test_local_micro_model_backend_fail_closed_loopback_only(monkeypatch):
    # Unset -> strictly disabled, 0 calls
    monkeypatch.delenv("BRAIN_LOCAL_LLM_ENDPOINT", raising=False)
    b0 = LocalMicroModelBackend()
    assert b0.enabled is False
    assert b0.propose_python_patches("def f(x): return x\n", "bug") == []
    assert b0.calls == 0
    # Remote non-loopback URL MUST be rejected (prevents accidental cloud calls)
    b_remote = LocalMicroModelBackend(endpoint="https://api.openai.com/v1/chat/completions")
    assert b_remote.enabled is False
    # Loopback URL accepted as opt-in endpoint
    b_local = LocalMicroModelBackend(endpoint="http://127.0.0.1:8080/v1/chat/completions")
    assert b_local.enabled is True


def test_unified_model_and_harbor_kernel_wiring():
    import io
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model
    from canonical.runtime.harbor_swe_zero_model_agent_v1 import _build_kernel_tar_gz

    um = UnifiedModel(load_model())
    st = um.minimal_core_status()
    assert st["ok"] is True and st["k3_model_calls"] == 0

    # Repair wired through UnifiedModel (0 LLM calls)
    buggy = "def is_pos(x):\n    return x < 0\n"
    tst = "assert is_pos(3) is True\nassert is_pos(-1) is False\n"
    rep = um.minimal_core_repair(buggy, tst)
    assert rep["fixed"] is True and rep["k3_model_calls"] == 0

    # Lie detector wired through UnifiedModel
    lie = um.minimal_core_check_test_strength(buggy, "assert True\n")
    assert lie["is_lie"] is True and lie["k3_model_calls"] == 0

    # DominoMemory + SubspaceMemoryEncoder wired through UnifiedModel
    conv = {
        "session_1_date_time": "1:00 pm on 10 May, 2023",
        "session_1": [
            {"speaker": "Alice", "dia_id": "D1:1", "text": "Yesterday I visited Tokyo for work."},
            {"speaker": "Bob", "dia_id": "D1:2", "text": "Sounds great, I cooked ramen at home."},
        ],
    }
    mem_r = um.minimal_domino_memory("retrieve", conversation=conv, query="When did Alice visit Tokyo?", top_k=2, subspace_fusion=True)
    assert mem_r["ok"] is True and mem_r["turn_ids"][0] == "D1:1" and mem_r["k3_model_calls"] == 0

    # ARC-AGI-3 factory wired through UnifiedModel
    agent = um.minimal_arc3_create_agent()
    assert hasattr(agent, "play_level")

    # Harbor container kernel bundle includes minimal_epistemic_core_v1.py
    tgz = _build_kernel_tar_gz()
    with tarfile.open(fileobj=io.BytesIO(tgz), mode="r:gz") as tf:
        names = set(tf.getnames())
    assert "canonical/swe_kernel/minimal_epistemic_core_v1.py" in names


def test_job1_live_introspector_scope_and_siblings():
    import ast
    src = "from math import floor\ndef f(text, prefix):\n    val = text.endswith(prefix)\n    return floor(1.5)\n"
    syms = LiveIntrospector.scope_symbols(ast.parse(src))
    assert "text" in syms["params"] and "prefix" in syms["params"]
    assert "val" in syms["locals"]
    assert "floor" in syms["imports"]
    assert "startswith" in LiveIntrospector.sibling_methods("endswith")
    assert "ceil" in LiveIntrospector.sibling_functions("floor")


def test_job2_domino_memory_cascade_supersession_and_temporal():
    dm = DominoMemory()
    dm.assert_fact("f1", "city=Paris", entity_key=("alice", "city"))
    dm.assert_fact("d1", "tz=CET", deps=("f1",))
    dm.assert_fact("d2", "greeting=Bonjour", deps=("d1",))
    assert dm.has_fact("d2")
    # Superseding alice's city must automatically cascade-retract f1 -> d1 -> d2!
    retracted = dm.assert_fact("f2", "city=Tokyo", entity_key=("alice", "city"))
    assert set(retracted) == {"f1", "d1", "d2"}
    assert dm.has_fact("f2") and not dm.has_fact("d2")

    sdate = DominoMemory.resolve_session_date("1:56 pm on 8 May, 2023")
    assert sdate is not None
    assert "7 May 2023" in DominoMemory.resolve_relative_dates("I went yesterday.", sdate)

    conv = {
        "session_1_date_time": "1:56 pm on 8 May, 2023",
        "session_1": [
            {"dia_id": "D1:1", "speaker": "Caroline", "text": "I went to a support group yesterday."},
            {"dia_id": "D1:2", "speaker": "Melanie", "text": "I ran a charity marathon for health."},
        ],
    }
    idx = DominoMemory.index_conversation(conv)
    r_ok = DominoMemory.retrieve_turns(idx, "When did Caroline go to the support group?", top_k=2)
    assert r_ok["dia_ids"][0] == "D1:1" and not r_ok["speaker_conflict"]
    r_adv = DominoMemory.retrieve_turns(idx, "What did Caroline run in the charity marathon?", top_k=2)
    assert r_adv["speaker_conflict"] is True


def test_job3_fast_cow_verifier_and_five_mutant_lie_detector():
    good_code = "def clamp(x):\n    if x < 0:\n        return 0\n    return x + 1\n"
    good_test = "assert clamp(-3) == 0\nassert clamp(4) == 5\n"
    bad_test = "assert True\n"
    out = FastCoWVerifier.run_isolated(good_code, good_test, timeout_s=0.1)
    assert out.passed
    # Infinite loop must be terminated cleanly within timeout
    loop_code = "def hang():\n    while True:\n        pass\n"
    out_loop = FastCoWVerifier.run_isolated(loop_code, "hang()", timeout_s=0.04)
    assert not out_loop.passed

    real_chk = FastCoWVerifier.check_test_strength(good_code, good_test)
    lie_chk = FastCoWVerifier.check_test_strength(good_code, bad_test)
    assert real_chk["is_lie"] is False and real_chk["killed"] >= 3
    assert lie_chk["is_lie"] is True and lie_chk["killed"] == 0


def test_job4a_and_job5a_end_to_end_cold_start_repair():
    # Bug 1: function/method misuse (endswith -> startswith)
    buggy_fn = "def has_pre(words, p):\n    return [w for w in words if w.endswith(p)]\n"
    test_fn = "assert has_pre(['abc', 'xyz', 'ab'], 'ab') == ['abc', 'ab']\n"
    doc_fn = "Filter strings starting with prefix.\n>>> has_pre(['abc', 'bca'], 'a')\n['abc']\n"
    spec = SpecExtractor.doctest_assertions(buggy_fn, "has_pre", docstring=doc_fn)
    assert "has_pre(['abc', 'bca'], 'a')" in spec

    eng = PriorRepairEngine(prior=GitASTPrior())
    res = eng.repair(buggy_fn, test_fn, entry_point="has_pre", docstring=doc_fn, use_doctests=True, timeout_s=0.1)
    assert res["fixed"] is True
    assert res["op_kind"] == "method_sibling"
    assert "startswith" in res["source"]

    # Bug 2: operator + off-by-one bug
    buggy_cmp = "def count_pos(nums):\n    return sum(1 for x in nums if x < 0)\n"
    test_cmp = "assert count_pos([-1, 0, 2, 5]) == 2\n"
    res2 = eng.repair(buggy_cmp, test_cmp, timeout_s=0.1)
    assert res2["fixed"] is True
    assert FastCoWVerifier.run_isolated(res2["source"], "assert count_pos([-5, 0, 1, 9, 10]) == 3", 0.1).passed


def test_step3_minimal_arc3_agent_hud_border_bar_and_affordance_pruning():
    import numpy as np
    from canonical.swe_kernel.minimal_arc3_agent_v1 import GamePrior, MinimalArc3Agent

    # Synthetic 16x16 world with a 1px bottom-row timer HUD that ticks on EVERY step (even walls!)
    prior = GamePrior(shape=(16, 16))
    f0 = np.zeros((16, 16), dtype=np.int16)
    f0[15, :] = 7  # energy bar along row 15
    for step_i in range(4):
        f_next = f0.copy()
        f_next[15, 15 - step_i] = 0
        raw_px, world_px, _ = prior.observe_diff(f0, f_next)
        assert raw_px == 1 and world_px == 0
        f0 = f_next
    # After >=3 distinct ticks on row 15, entire row 15 must be masked as HUD!
    assert bool(np.all(prior.hud_mask[15, :]))
    # Two frames differing ONLY in the HUD bar must now share the exact same world_key!
    fa = np.zeros((16, 16), dtype=np.int16); fa[5, 5] = 3; fa[15, 2] = 7
    fb = np.zeros((16, 16), dtype=np.int16); fb[5, 5] = 3; fb[15, 9] = 0
    assert prior.world_key(fa) == prior.world_key(fb)

    # End-to-end synthetic 1-level click game where ONLY color 9 advances to win in 2 clicks
    state = {"clicks": 0, "tick": 0}
    def make_frame():
        fr = np.zeros((16, 16), dtype=np.int16)
        fr[15, max(0, 15 - state["tick"]):] = 4  # ticking HUD bar
        fr[2:5, 2:5] = 2  # dead color 2
        fr[2:5, 10:13] = 5  # dead color 5
        fr[8:11, 8:11] = 9  # interactive color 9!
        if state["clicks"] >= 1:
            fr[11:14, 11:14] = 9  # real 3x3 world object change (9 px, not 1px HUD tick!)
        return fr

    def get_obs():
        lvl = 1 if state["clicks"] >= 2 else 0
        return make_frame(), [6], ("WIN" if lvl else "NOT_FINISHED"), lvl

    def step_fn(spec):
        state["tick"] += 1
        if spec["is_click"] and make_frame()[spec["y"], spec["x"]] == 9:
            state["clicks"] += 1
        return get_obs()

    def reset_fn():
        state["clicks"] = 0
        state["tick"] = 0
        return get_obs()

    agent = MinimalArc3Agent()
    res = agent.play_level(get_obs, step_fn, reset_fn, budget=12, start_level=0)
    assert res["solved"] is True and res["actions_used"] <= 8


def test_step4_micro_models_reranker_subspace_and_ast_lm():
    import numpy as np
    from canonical.swe_kernel.minimal_micro_models_v1 import (
        AstOpcodeMicroLM,
        OverfitRerankerMicroModel,
        SubspaceMemoryEncoder,
        extract_rerank_features,
    )

    # Micro-Model A: OverfitRerankerMicroModel
    buggy = "def f(x):\n    return x > 0\n"
    c_good = {"source": "def f(x):\n    return x < 0\n", "op_kind": "cmp_swap", "score": 4.0, "delta": 1}
    c_bad = {"source": "def f(x):\n    return x != 0\n", "op_kind": "cmp_swap", "score": 3.0, "delta": 1}
    f_g = extract_rerank_features(buggy, c_good, "Return True if x is below zero.", n_ex_passers=2, buggy_passed_ex=False)
    f_b = extract_rerank_features(buggy, c_bad, "Return True if x is below zero.", n_ex_passers=2, buggy_passed_ex=False)
    clf = OverfitRerankerMicroModel(dim=len(f_g))
    clf.fit(np.vstack([f_g, f_b]), np.array([1.0, 0.0]))
    probs = clf.predict_proba(np.vstack([f_g, f_b]))
    assert probs[0] > probs[1] and clf.size_bytes < 1024

    # Micro-Model B: SubspaceMemoryEncoder
    texts = [
        "Alice adopted a golden retriever puppy at the shelter.",
        "The puppy loves running in the park every morning.",
        "Bob cooked spicy pasta for dinner last night.",
        "We watched a documentary about deep sea volcanoes.",
    ]
    enc = SubspaceMemoryEncoder(n_components=3)
    st = enc.fit_conversation(texts, [1, 1, 2, 3])
    scores = enc.query_scores("puppy shelter")
    assert st["size_bytes"] > 0 and int(np.argmax(scores)) == 0

    # Micro-Model C: AstOpcodeMicroLM
    srcs = [
        "def add(a, b):\n    if a < 0:\n        return b\n    return a + b\n",
        "def mul(a, b):\n    if a == 0:\n        return 0\n    return a * b\n",
    ]
    lm1 = AstOpcodeMicroLM(max_order=1); lm1.fit_sources(srcs)
    lm3 = AstOpcodeMicroLM(max_order=3); lm3.fit_sources(srcs)
    e1 = lm1.eval_cross_entropy(srcs)
    e3 = lm3.eval_cross_entropy(srcs)
    assert e3["bits_per_node"] < e1["bits_per_node"]


def test_arc3_v3_undo_detection_and_cross_level_win_transfer():
    """Verify MinimalArc3Agent v3 detects A7 undo, prioritizes post-mechanic keystones, and transfers winning classes."""
    import numpy as np
    from canonical.swe_kernel.minimal_arc3_agent_v1 import MinimalArc3Agent

    # Toy 16x16 grid: A4 moves player right; hitting switch at x=4 fires mechanic (+6px color change),
    # then A5 submits & wins; A7 undoes the last move!
    hist: list[tuple[int, bool]] = [(2, False)]

    def make_frame():
        x, sw = hist[-1]
        fr = np.zeros((16, 16), dtype=np.int16)
        fr[7:9, x:x + 2] = 3  # 2x2 avatar
        if not sw:
            fr[7:9, 5:7] = 8  # switch ahead
        else:
            fr[2:5, 2:5] = 11  # 9-pixel distant door opened (mechanic fired!)
        return fr

    def get_obs():
        x, sw = hist[-1]
        win = (x == -1)
        return make_frame(), [1, 2, 3, 4, 5, 7], ("WIN" if win else "NOT_FINISHED"), (1 if win else 0)

    def step_fn(spec):
        aid = int(spec["aid"])
        x, sw = hist[-1]
        if aid == 7:
            if len(hist) > 1:
                hist.pop()
        elif aid == 4 and x < 10:
            nx = x + 1
            nsw = sw or (nx >= 4)
            hist.append((nx, nsw))
        elif aid == 3 and x > 1:
            hist.append((x - 1, sw))
        elif aid == 5 and sw:
            hist.append((-1, True))
        return get_obs()

    def reset_fn():
        hist[:] = [(2, False)]
        return get_obs()

    agent = MinimalArc3Agent()
    res = agent.play_level(get_obs, step_fn, reset_fn, budget=30, start_level=0)
    assert res["solved"] is True
    assert res["novel_mechanics_seen"] >= 1
    assert agent.prior.win_cls_hits.get("A5", 0) >= 1


def test_unified_fast_spine_dark_organs_and_multifile_repo_repair(tmp_path):
    """Verify UnifiedFastSpine wires BM25, ProducerLineage, InducedEditBasis, DBSP-PPR, and Harbor bundle."""
    import tarfile, io
    from canonical.swe_kernel.unified_fast_spine_v1 import UnifiedFastSpine, self_check as spine_self_check
    from canonical.runtime.wave53_54_unified_capability_bus_and_leapfrog_v1 import Wave53To54UnifiedCapabilityBusMixin
    from canonical.runtime.harbor_swe_zero_model_agent_v1 import _build_kernel_tar_gz

    sc = spine_self_check()
    assert sc["pass"] is True
    assert sc["core_organs_loaded"] is True
    assert sc["repair_method"] in ("MINIMAL_SUBTREE_TRANSFER_COW_V1", "INDUCED_EDIT_BASIS_COW_V1")
    assert sc["splice_method"] in ("DUAL_PROGRAM_SPLICING_COW_V1", "BEAM2_SPLICING_COW_V1", "BEAM2_COUPLED_EDIT_COW_V1")

    # Multi-file repo (>5 files, proving the old <=3-file ceiling is lifted!)
    for i in range(6):
        (tmp_path / f"helper_{i}.py").write_text(f"def helper_{i}(x):\n    return x + {i}\n", encoding="utf-8")
    (tmp_path / "quota_guard.py").write_text(
        "def allows_quota(used, limit):\n    return used <= limit\n",
        encoding="utf-8",
    )
    (tmp_path / "test_quota_guard.py").write_text(
        "from quota_guard import allows_quota\n"
        "assert allows_quota(1, 5) is True\n"
        "assert allows_quota(5, 5) is False\n"
        "assert allows_quota(6, 5) is False\n",
        encoding="utf-8",
    )

    bus = Wave53To54UnifiedCapabilityBusMixin()
    loc = bus.unified_fast_localize_repo(tmp_path, "allows_quota off-by-one when used equals limit")
    assert loc["source_files"][0]["path"] == "quota_guard.py"

    rep = bus.unified_fast_repair_repo(tmp_path, "allows_quota off-by-one when used equals limit")
    assert rep["repaired"] is True
    assert rep["patched_file"] == "quota_guard.py"
    assert "used < limit" in rep["patched_files"]["quota_guard.py"]

    # Negative control: weak test must be refused by FastCoWVerifier lie detector
    bad_dir = tmp_path / "weak_repo"
    bad_dir.mkdir()
    (bad_dir / "mod.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    (bad_dir / "test_mod.py").write_text("from mod import add\nassert True\n", encoding="utf-8")
    weak_rep = UnifiedFastSpine().repair_repo_fast(bad_dir, "add returns wrong sum")
    assert weak_rep["repaired"] is False

    # Hybrid DominoMemory + DBSPBiTemporalPPRMemory via bus
    hyb = bus.unified_fast_hybrid_memory(
        [
            {"dia_id": "D1:1", "speaker": "Maya", "text": "Maya visited Cobalt Harbor yesterday."},
            {"dia_id": "D1:2", "speaker": "Liam", "text": "Cobalt Harbor hosts the Silver Beacon."},
            {"dia_id": "D1:3", "speaker": "Maya", "text": "Rainy afternoon tea."},
        ],
        "Which beacon is linked to Maya?",
        top_k=3,
    )
    assert "D1:2" in hyb["dia_ids"]

    # Harbor container tarball must bundle UnifiedFastSpine + its pure-stdlib dark jewels
    tar_bytes = _build_kernel_tar_gz()
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
        names = set(tf.getnames())
    for req in (
        "canonical/swe_kernel/unified_fast_spine_v1.py",
        "canonical/swe_kernel/bm25_code_localizer_v1.py",
        "canonical/swe_kernel/producer_lineage_graph_v1.py",
        "canonical/swe_kernel/guarded_meaning_ir_v1.py",
        "canonical/swe_kernel/induced_edit_basis_v1.py",
        "canonical/swe_kernel/minimal_subtree_transfer_v1.py",
    ):
        assert req in names


def test_strike1_plotkin_lgg_subtree_transfer_self_play_and_dual_splicing():
    """Verify Plotkin LGG minimal-subtree origination, zero-LLM self-play, and multi-bug dual splicing."""
    from canonical.swe_kernel.minimal_subtree_transfer_v1 import MinimalSubtreeTransferStore
    from canonical.swe_kernel.unified_fast_spine_v1 import UnifiedFastSpine

    # 1. Plotkin LGG shared-subexpr lifting transfers `t.cast(T, expr) -> expr` across completely unseen names!
    store = MinimalSubtreeTransferStore(allow_one_scope_hole=True)
    donor_b = "def wrap(env):\n    return t.cast('WSGIResponse', self.get_response(env))\n"
    donor_a = "def wrap(env):\n    return self.get_response(env)\n"
    assert store.learn_from_file_pair(donor_b, donor_a) >= 1

    unseen_src = "def make_fn(f):\n    return t.cast(F, new_func)\n"
    proposals = store.propose_source_rewrites(unseen_src, max_candidates=20)
    assert any("return new_func" in p["source"] for p in proposals)

    # 2. Zero-LLM self-play warm start learns inverse rules directly from green code
    spine = UnifiedFastSpine()
    green = "def clip_hi(x, hi):\n    return x < hi\n"
    green_test = "assert clip_hi(1, 2) is True\nassert clip_hi(2, 2) is False\n"
    sp = spine.self_play_warm_start(green, green_test, max_mutants=4)
    assert sp["mutants_learned"] >= 1 and sp["model_calls"] == 0

    # 3. Assertion-Granular Dual-Program Splicing solves a 2-bug function no single edit passes!
    two_bug = (
        "def shift_pair(x, y):\n"
        "    a = x - 1\n"
        "    b = y - 1\n"
        "    return (a, b)\n"
    )
    two_test = (
        "assert shift_pair(5, 10)[0] == 6\n"
        "assert shift_pair(5, 10)[1] == 11\n"
        "assert shift_pair(0, 0) == (1, 1)\n"
    )
    res = spine.repair_function_fast(two_bug, two_test, max_candidates=60)
    assert res["fixed"] is True
    assert res["method"] in ("DUAL_PROGRAM_SPLICING_COW_V1", "BEAM2_SPLICING_COW_V1", "BEAM2_COUPLED_EDIT_COW_V1")


def test_strike2_arc3_v4_border_only_hud_never_masks_interior_objects():
    """Verify ARC-AGI-3 V4 restricts step-counter HUD masking strictly to outer border strips."""
    import numpy as np
    from canonical.swe_kernel.minimal_arc3_agent_v1 import GamePrior

    gp = GamePrior((16, 16))
    f0 = np.zeros((16, 16), dtype=np.int32)
    f1 = f0.copy()
    f1[8, 8] = 5  # 1-pixel interior switch toggle — MUST NOT be masked as HUD!
    f1[8, 9] = 5
    raw_px, world_px, grew = gp.observe_diff(f0, f1)
    assert raw_px == 2 and world_px == 2 and grew is False
    assert bool(gp.hud_mask[8, 8]) is False

    # Outer border 1-px step-counter tick SHOULD be detected as HUD!
    f2 = f0.copy()
    f2[0, 5] = 7
    raw_px2, world_px2, grew2 = gp.observe_diff(f0, f2)
    assert raw_px2 == 1 and world_px2 == 0 and grew2 is True
    assert bool(gp.hud_mask[0, 5]) is True


def test_strike3_and_4_continual_memory_drift_retraction_and_unified_model_wiring():
    """Verify InstantContinualMemory (0% stale leakage, 1-counterexample narrowing, CU transfer) on UnifiedModel."""
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model

    um = UnifiedModel(load_model())
    cm = um.unified_fast_continual_memory()

    # 1. Bi-temporal schema migration: 0% stale leakage on current, 100% exact t=1 time-travel
    cm.assert_fact("auth_svc", "port", "8080", t_valid=1, supersede=True)
    cm.assert_fact("auth_svc", "port", "9090", t_valid=2, supersede=True)
    assert cm.current_slot_values("auth_svc", "port") == ["9090"]
    assert cm.current_slot_values("auth_svc", "port", t_valid=1) == ["8080"]

    # 2. Single-counterexample condition narrowing + clean deletion
    cmd = ["vacuum_tool", "db.sqlite"]
    r_pos = cm.observe_action_outcome(cmd, ["has_tool", "db_present", "writable"], succeeded=True)
    assert r_pos["condition_status"] == "OPEN__ONE_SUCCESS_BUYS_NO_CONDITION"
    cm.observe_action_outcome(cmd, ["has_tool", "db_present"], succeeded=False)
    assert cm.check_action_condition(cmd, ["has_tool", "db_present", "writable"])["applies"] is True
    assert cm.check_action_condition(cmd, ["has_tool", "db_present"])["applies"] is False
    assert cm.delete_action_condition(cmd) is True
    assert cm.check_action_condition(cmd, ["has_tool", "db_present", "writable"])["applies"] is False

    # 3. Cross-environment hole-abstracted CU procedure transfer + single-counterexample refutation
    proc = cm.induce_cu_procedure(
        domain="cli",
        goal_kind="diff_export",
        concrete_steps=[{"cmd": ["git", "-C", "/tmp/ws1/repo", "diff"], "out": "/tmp/ws1/p.diff"}],
        hole_bindings={"__REPO_DIR__": "/tmp/ws1/repo", "__OUTPUT_PATH__": "/tmp/ws1/p.diff"},
        env_observables=["domain:cli", "has_git", "clean_tree"],
    )
    assert proc is not None
    recalled = cm.recall_cu_procedures(
        domain="cli",
        goal_kind="diff_export",
        env_observables=["domain:cli", "has_git", "clean_tree"],
        hole_bindings={"__REPO_DIR__": "/opt/unseen/repo", "__OUTPUT_PATH__": "/opt/unseen/p.diff"},
    )
    assert len(recalled) == 1 and recalled[0]["steps"][0]["cmd"][2] == "/opt/unseen/repo"
    cm.refute_cu_procedure(proc["procedure_id"], failed_env_observables=["domain:cli", "has_git"])
    assert cm.recall_cu_procedures(
        domain="cli",
        goal_kind="diff_export",
        env_observables=["domain:cli", "has_git"],
        hole_bindings={"__REPO_DIR__": "/opt/unseen/repo", "__OUTPUT_PATH__": "/opt/unseen/p.diff"},
    ) == []

    # 4. Awakened DARK organs directly reachable from UnifiedModel front door (0 LLM calls)
    fl = um.unified_fast_four_levers(64, sym_group_size=4, demo_bits=2.0)
    assert fl["quotient_prior_bits"] == 4.0 and fl["remaining_bits"] == 2.0 and fl["k3_model_calls"] == 0
    st = um.minimal_core_status()
    assert st["ok"] is True and st["unified_fast_spine"]["wired_organ_count"] >= 40


def test_master_plan_strikes_a_through_e_end_to_end():
    """Verify Strikes A (Dark Registry), B (ARC-3 V5 ObjectWorldModel), C (E-Stitch + Polyglot CST),
    D (2048-bit HDC + PathHD KG + Temporal Resolution + Speaker-Swap Abstention), and
    E (CompiledWorkflowGraph + Tsetlin Guards + Failure-Node Recovery Grafting)."""
    import numpy as np
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model
    from canonical.swe_kernel.hdc_semantic_engine_v1 import (
        MaxSATTsetlinClassifier,
        PathHDKnowledgeGraph,
        RandomIndexingEncoder,
    )
    from canonical.swe_kernel.minimal_arc3_agent_v1 import ObjectWorldModel, _extract_diff_components
    from canonical.swe_kernel.minimal_subtree_transfer_v1 import MinimalSubtreeTransferStore

    um = UnifiedModel(load_model())

    # --- Strike A: DarkCapabilityRegistry (59/59 stdlib dark engines verified + live invoke) ---
    probe = um.unified_fast_probe_dark_engines()
    assert probe["stdlib_engines_verified"] == probe["stdlib_engines_total"] >= 59
    assert probe["k3_model_calls"] == 0
    ans_shape = um.unified_fast_invoke_dark_engine("answer_shape", "When did Alice move to Austin?")
    assert ans_shape["engine"] == "answer_shape" and ans_shape["model_calls"] == 0

    # --- Strike B: ARC-AGI-3 V5 ObjectWorldModel (connected-component diff + avatar/wall learning) ---
    f0 = np.zeros((20, 20), dtype=np.int32)
    f0[8:10, 6:8] = 3      # avatar color 3
    f0[8:10, 10:12] = 9    # wall color 9 two pixels right of f1
    f1 = np.zeros((20, 20), dtype=np.int32)
    f1[8:10, 8:10] = 3     # avatar stepped +2 right
    f1[8:10, 10:12] = 9
    hud = np.zeros((20, 20), dtype=bool)
    diff = f0 != f1
    comps = _extract_diff_components(f0, diff, 8, 9, 6, 9)
    assert len(comps) >= 1 and any(c["color"] == 3 for c in comps)
    owm = ObjectWorldModel()
    owm.observe_move("ACTION4", "s0", "s1", f0, f1, hud, moved=True)
    assert owm.avatar_color == 3 and owm.move_step.get("ACTION4") == (2, 0)
    # Two bumps into color-9 barrier teach solid-wall physics -> predicts blocked on ACTION4!
    owm.observe_move("ACTION4", "s1", "s1", f1, f1, hud, moved=False)
    owm.observe_move("ACTION4", "s1", "s1", f1, f1, hud, moved=False)
    assert 9 in owm.wall_colors(thresh=2)
    assert owm.is_predicted_wall("ACTION4", f1, thresh=2) is True

    # --- Strike C: E-Stitch Algebraic Equivalence Transfer + Polyglot CST 1-Shot Transfer ---
    store = MinimalSubtreeTransferStore(allow_one_scope_hole=True)
    assert store.learn_from_file_pair("def f(a, b):\n    return a < b\n", "def f(a, b):\n    return a <= b\n") >= 1
    store.compress_library_estitch()
    # Cross-syntax De Morgan transfer: `not (x >= y)` is algebraically equivalent to `x < y` -> rewrites to `x <= y`!
    e_props = store.propose_source_rewrites("def g(x, y):\n    return not (x >= y)\n", max_candidates=12)
    assert any("x <= y" in p["source"] for p in e_props)

    sk_js = um.unified_fast_learn_polyglot_skill(
        "m.js",
        "function maxVal(a, b) { if (a < b) { return a; } return b; }",
        "function maxVal(a, b) { if (a > b) { return a; } return b; }",
    )
    assert sk_js["learned"] is True and sk_js["language"] == "js"
    js_cands = um.unified_fast_spine().apply_polyglot_skills(
        "pick.js", "function pick(x, y) { if (x < y) { return x; } return y; }"
    )
    assert any("x > y" in c["source"] for c in js_cands)

    # --- Strike D: Zero-weight 2048-bit HDC + PathHD KG + Temporal Resolution + Adversarial Abstention ---
    enc = RandomIndexingEncoder()
    enc.observe_documents([
        "database timeout error occurred in postgres connection pool",
        "postgres connection pool hit database timeout limit",
    ])
    assert enc.similarity("parse_url_query", "parsing_urls_queries") > 0.30
    assert enc.similarity("database timeout error", "postgres connection pool") > enc.similarity(
        "database timeout error", "orchard apple harvest basket"
    ) + 0.08

    kg = PathHDKnowledgeGraph(enc)
    kg.ingest_turn("I live in Seattle.", speaker="Alice", turn_idx=1, source_id="D1:1")
    kg.ingest_turn("I moved to Austin last month.", speaker="Alice", turn_idx=2, source_id="D1:2")
    now_hits = kg.query_facts("Where does Alice currently live?", top_k=3)
    assert now_hits and "austin" in now_hits[0][1].obj.lower()

    conv = {
        "session_1_date_time": "1:56 pm on 8 May, 2023",
        "session_1": [
            {"dia_id": "D1:1", "speaker": "Caroline", "text": "I went to the LGBTQ support group yesterday!"},
            {"dia_id": "D1:2", "speaker": "Melanie", "text": "Awesome! I ran a charity marathon and realized self-care is vital."},
        ],
    }
    qa_time = um.unified_fast_answer_hybrid_memory(conv, "When did Caroline go to the LGBTQ support group?")
    assert qa_time["abstained"] is False and "7 May 2023" in qa_time["answer"]
    # Adversarial speaker-swap question MUST abstain cleanly!
    qa_adv = um.unified_fast_answer_hybrid_memory(conv, "What did Caroline realize after her charity marathon?")
    assert qa_adv["abstained"] is True

    # MaxSAT Tsetlin Classifier: learn + 1-counterexample refutation
    tc = MaxSATTsetlinClassifier(["has_tb", "is_go", "writable"])
    tc.fit([tc.encode_features(["has_tb", "writable"])], [tc.encode_features(["is_go"])])
    assert tc.predict(tc.encode_features(["has_tb", "writable"])) is True
    assert tc.predict(tc.encode_features(["is_go"])) is False

    # --- Strike E: CompiledWorkflowGraph (hole abstraction + Tsetlin guard + recovery grafting) ---
    execs = {
        "load": lambda st, p: st.update({"vals": list(st["db"][p["tbl"]])}) or True,
        "clean": lambda st, p: (
            False if (st.get("fault") and not st.get("fixed"))
            else (st.update({"vals": [v for v in st["vals"] if v > 0]}) or True)
        ),
        "heal": lambda st, p: st.update({"vals": [abs(v) for v in st["vals"] if v != 0], "fixed": True}) or True,
        "verify": lambda st, p: (len(st["vals"]) > 0 and (st.update({"sum": sum(st["vals"])}) or True)),
    }
    um.unified_fast_compile_workflow_graph(
        "wf_test_v1",
        [
            {"kind": "DataOp", "op": "load", "params": {"tbl": "jan"}},
            {"kind": "DataOp", "op": "clean", "params": {}},
            {"kind": "CheckOp", "op": "verify", "params": {}},
        ],
        hole_bindings={"tbl": "jan"},
        positive_env_features=[["rw_mode"]],
        negative_env_features=[["ro_mode"]],
    )
    st_ok = {"db": {"dec": [3, -1, 7]}}
    r_ok = um.unified_fast_execute_workflow_graph("wf_test_v1", st_ok, execs, bindings={"tbl": "dec"}, env_features=["rw_mode"])
    assert r_ok["succeeded"] is True and st_ok["sum"] == 10
    r_blk = um.unified_fast_execute_workflow_graph("wf_test_v1", {"db": {"dec": [1]}}, execs, bindings={"tbl": "dec"}, env_features=["ro_mode"])
    assert r_blk["succeeded"] is False and r_blk["reason"] == "GUARD_REJECTED"
    st_f = {"db": {"dec": [3, -2, 5]}, "fault": True}
    r_f = um.unified_fast_execute_workflow_graph("wf_test_v1", st_f, execs, bindings={"tbl": "dec"}, env_features=["rw_mode"])
    assert r_f["succeeded"] is False and r_f["failed_node_idx"] == 1
    um.unified_fast_graft_workflow_recovery("wf_test_v1", 1, [{"kind": "DataOp", "op": "heal", "params": {}}])
    st_h = {"db": {"dec": [3, -2, 5]}, "fault": True}
    r_h = um.unified_fast_execute_workflow_graph("wf_test_v1", st_h, execs, bindings={"tbl": "dec"}, env_features=["rw_mode"])
    assert r_h["succeeded"] is True and st_h["sum"] == 10


def test_four_strike_leapfrog_unification_and_instant_learning(tmp_path: pathlib.Path):
    """Verify Strikes 1–4 end-to-end: 61-engine dark registry, universal AST transforms,
    ARC-3 V6 shape-prototype memory, Popper relation composition + Ladderpath NCD + AgentRunbook
    + global conjunctive speaker-swap verification, and Strike 4 solve_or_instant_learn compile-away."""
    import numpy as np
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model
    from canonical.swe_kernel.hdc_semantic_engine_v1 import (
        PathHDKnowledgeGraph,
        RandomIndexingEncoder,
        ladderpath_ncd,
    )
    from canonical.swe_kernel.minimal_arc3_agent_v1 import MinimalArc3Agent
    from canonical.swe_kernel.unified_fast_spine_v1 import DARK_ENGINE_CATALOG, UnifiedFastSpine

    um = UnifiedModel(load_model())
    spine = um.unified_fast_spine()

    # --- Strike 1a & 1b: 61-engine dark registry + universal AST repair + domain front doors ---
    assert len(DARK_ENGINE_CATALOG) >= 60
    probe = um.unified_fast_probe_dark_engines()
    assert probe["stdlib_engines_verified"] == probe["stdlib_engines_total"] >= 59 and probe["k3_model_calls"] == 0

    # Universal tail_flush_append transform repairs loop-tail missing flush bug (0 LLM calls)
    buggy_flush = (
        "def wrap_chunks(text, cols):\n"
        "    lines = []\n"
        "    while len(text) > cols:\n"
        "        lines.append(text[:cols])\n"
        "        text = text[cols:]\n"
        "    return lines\n"
    )
    rep = spine.repair_function_fast(
        buggy_flush,
        "assert wrap_chunks('abcdefg', 3) == ['abc', 'def', 'g']\nassert wrap_chunks('hi', 4) == ['hi']\n",
        max_candidates=160,
        timeout_s=0.22,
        verify_test_strength=False,
    )
    assert rep["fixed"] is True and rep["model_calls"] == 0

    # Domain front doors via UnifiedModel (0 LLM calls)
    fin = um.unified_fast_finance_xbrl("What was Apple's revenue in FY2025?")
    assert fin["k3_model_calls"] == 0 and isinstance(fin["xbrl_metric_aliases"], list) and len(fin["xbrl_metric_aliases"]) >= 1
    art = tmp_path / "report.txt"
    art.write_text("Executive Summary\nTotal revenue: $100M\n", encoding="utf-8")
    gdp = um.unified_fast_gdpval_criteria(["File contains Executive Summary"], tmp_path)
    assert gdp["k3_model_calls"] == 0 and gdp["criteria_total"] == 1
    osw = um.unified_fast_osworld_overlay({"app": "calc"}, instruction="save spreadsheet")
    assert osw["k3_model_calls"] == 0 and "decision" in osw
    ab = um.unified_fast_automationbench_policy("List active workflows and save report")
    assert ab["k3_model_calls"] == 0 and "action" in ab

    # --- Strike 2: ARC-AGI-3 V6 Shape-Prototype Affordance Memory ---
    agent = MinimalArc3Agent()
    agent.prior.record_affordance("C:10:10:4", "C:4:S", "C:4", 12, shape_cls="SH:3x3:9", proto_cls="P:4:3x3:9")
    assert (agent.prior.shape_eff_rate("SH:3x3:9", "P:4:3x3:9") or 0.0) > 0.70
    assert (agent.prior.shape_eff_rate("SH:2x2:4", None)) is None

    # --- Strike 3: Popper Relation Composition + Ladderpath NCD + AgentRunbook + Global Premise Verification ---
    enc = RandomIndexingEncoder()
    kg = PathHDKnowledgeGraph(enc)
    kg.add_fact("alice", "works_at", "acme", turn_idx=1, speaker="alice", source_id="D1")
    kg.add_fact("acme", "located_in", "tokyo", turn_idx=2, speaker="alice", source_id="D2")
    kg.add_fact("bob", "works_at", "globex", turn_idx=3, speaker="bob", source_id="D3")
    kg.add_fact("globex", "located_in", "paris", turn_idx=4, speaker="bob", source_id="D4")
    kg.add_fact("bob", "lives_in_city", "paris", turn_idx=4, speaker="bob", source_id="D4")
    induced = kg.induce_composition_rules_from_graph()
    assert ("works_at", "located_in", "lives_in_city") in induced
    derived = kg.deduce_composed_facts(max_hops=2)
    assert any(f.subject == "alice" and f.relation == "lives_in_city" and f.obj.lower() == "tokyo" for f in derived)

    assert ladderpath_ncd("reset postgres connection pool timeout", "postgres connection pool timeout fix") < ladderpath_ncd(
        "reset postgres connection pool timeout", "bake sourdough bread in oven"
    )

    # File-backed AgentRunbook round-trip with Ladderpath NCD matching
    mem = um.unified_fast_continual_memory()
    mem.record_runbook_rule(
        "swe_db",
        "postgres connection pool timeout retry",
        ["close_idle_conns", "bump_pool_size", "run_pytest"],
        failure_guards=["never_drop_table"],
    )
    rb_file = tmp_path / "agent_runbook.json"
    saved = mem.save_runbook(rb_file)
    assert saved["saved"] is True and saved["rules_count"] == 1
    mem2 = um.unified_fast_continual_memory()
    loaded = mem2.load_runbook(rb_file)
    assert loaded["loaded"] is True and loaded["rules_count"] == 1
    hits = mem2.match_runbook_rules("postgres pool timeout error", domain="swe_db")
    assert hits and hits[0]["procedure"][0] == "close_idle_conns"

    # Global conjunctive speaker-swap & disjoint kinship contradiction
    conv_v6 = {
        "session_1_date_time": "2:00 pm on 10 June, 2023",
        "session_1": [
            {"dia_id": "D1:1", "speaker": "Caroline", "text": "This necklace is super special to me - a gift from my grandma in my home country, Sweden."},
            {"dia_id": "D1:2", "speaker": "Melanie", "text": "That sounds awesome! My family went camping in the mountains last weekend."},
            {"dia_id": "D1:3", "speaker": "Caroline", "text": "Family support is huge for everyone."},
        ],
    }
    qa_kin = um.unified_fast_answer_hybrid_memory(conv_v6, "What was grandpa's gift to Caroline?")
    assert qa_kin["abstained"] is True and qa_kin["answer_type"] == "abstain_premise_contradiction"
    qa_country = um.unified_fast_answer_hybrid_memory(conv_v6, "What country is Caroline's grandma from?")
    assert qa_country["abstained"] is False and "sweden" in qa_country["answer"].lower()
    qa_swap = um.unified_fast_answer_hybrid_memory(conv_v6, "What did Caroline and her family do while camping?")
    assert qa_swap["abstained"] is True

    # --- Strike 4: Dual-Polarity Popper Failure Exclusion + Universal Compile-Away Loop ---
    executors_s4 = {
        "bad_prefix": lambda st, p: st.update({"ok": False}) or False,
        "fetch": lambda st, p: st.update({"val": f"item_{p['item']}"}) or True,
        "commit": lambda st, p: st.update({"done": True, "out": st["val"].upper()}) or True,
    }
    plans_s4 = [
        {"steps": [{"kind": "DataOp", "op": "bad_prefix", "params": {}}]},
        {"steps": [{"kind": "DataOp", "op": "bad_prefix", "params": {}}, {"kind": "CheckOp", "op": "commit", "params": {}}]},
        {"steps": [{"kind": "DataOp", "op": "fetch", "params": {"item": "A"}}, {"kind": "CheckOp", "op": "commit", "params": {}}]},
    ]
    st1: dict = {}
    r1 = um.unified_fast_solve_or_instant_learn(
        "pipeline_ut",
        domain="s4_ut",
        state=st1,
        executors=executors_s4,
        bindings={"item": "A"},
        candidate_plans=plans_s4,
        verify_fn=lambda s: s.get("done") is True and s.get("out") == "ITEM_A",
    )
    assert r1["solved"] is True and r1["plans_pruned"] == 1 and r1["tier"] == "INSTANT_LEARNED_AND_COMPILED_TO_RUNG0"
    # Second call with new binding & NO candidate_plans runs directly on Rung-0 compiled workflow!
    st2: dict = {}
    r2 = um.unified_fast_solve_or_instant_learn(
        "pipeline_ut",
        domain="s4_ut",
        state=st2,
        executors=executors_s4,
        bindings={"item": "B"},
        candidate_plans=[],
        verify_fn=lambda s: s.get("done") is True and s.get("out") == "ITEM_B",
    )
    assert r2["solved"] is True and r2["tier"] == "RUNG0_COMPILED_WORKFLOW" and st2["out"] == "ITEM_B"


def test_strike1_118_dark_engines_and_front_doors():
    """Strike I: verify all 118 DARK_ENGINE_CATALOG entries (112 stdlib verified in bare Python)
    and UnifiedModel front doors across awakened pillars ($0.00, 0 LLM calls)."""
    from canonical.swe_kernel.unified_fast_spine_v1 import DARK_ENGINE_CATALOG, DarkCapabilityRegistry
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model

    assert len(DARK_ENGINE_CATALOG) >= 118
    probe = DarkCapabilityRegistry().probe_all()
    assert probe["engines_total"] >= 118
    assert probe["stdlib_engines_verified"] == probe["stdlib_engines_total"]
    assert probe["stdlib_engines_total"] >= 112
    assert probe["model_calls"] == 0

    um = UnifiedModel(load_model())
    disc = um.unified_fast_discourse_coreference(
        [
            {"dia_id": "T1", "speaker": "Alice", "text": "Alice visited Rome."},
            {"dia_id": "T2", "speaker": "Bob", "text": "She loved the espresso."},
        ],
        ordered_pair=["Alpha", "Beta"],
        reference="latter",
        paraphrase_text="Alice gave Bob the report.",
    )
    assert disc["k3_model_calls"] == 0
    assert disc["discourse_resolution"].get("status") == "RESOLVED"

    fin = um.unified_fast_finance_modeling("percent_change", {"new_value": 125, "old_value": 100})
    assert fin["k3_model_calls"] == 0
    assert float(fin["result"]) == 25.0


def test_strike2_arc3_v7_object_world_model_and_ram_bfs():
    """Strike II: verify MinimalArc3Agent V7 GamePrior, ObjectWorldModel & RAM BFS planner ($0.00)."""
    import numpy as np
    from canonical.swe_kernel.minimal_arc3_agent_v1 import GamePrior, MinimalArc3Agent, ObjectWorldModel

    # Synthetic 64x64 grid with a 3x3 avatar (color 5) moving by 3px right toward a stationary goal (color 9)
    f0 = np.zeros((64, 64), dtype=np.int32)
    f0[10:13, 10:13] = 5
    f0[10:13, 19:22] = 9

    f1 = np.zeros((64, 64), dtype=np.int32)
    f1[10:13, 13:16] = 5
    f1[10:13, 19:22] = 9

    f2 = np.zeros((64, 64), dtype=np.int32)
    f2[13:16, 13:16] = 5
    f2[10:13, 19:22] = 9

    hud_mask = np.zeros((64, 64), dtype=bool)
    wm = ObjectWorldModel()
    wm.observe_move("A4", "k0", "k1", f0, f1, hud_mask, True)
    wm.observe_move("A2", "k1", "k2", f1, f2, hud_mask, True)
    wm.observe_move("A1", "k2", "k1", f2, f1, hud_mask, True)
    assert wm.get_step("A4") == (3, 0) and wm.get_step("A2") == (0, 3)
    plan = wm.plan_ram_bfs(f1, ["A1", "A2", "A4"], landmarks=[(20.0, 11.0, 9, 9)], priority_colors={9})
    assert plan and plan[0] == "A4"

    gp = GamePrior()
    n_changed, _, _ = gp.observe_diff(f0, f1)
    assert n_changed == 18
    agent = MinimalArc3Agent()
    assert hasattr(agent, "world_model") and hasattr(agent, "prior")


def test_strike3_routed_cl_and_coref_paraphrase_rulemem():
    """Strike III: verify RoutedContinualMemory (zero cross-domain interference),
    HDC RuleMemIndex, static semantic frames, and tightened cross-turn coreference."""
    from canonical.swe_kernel.hdc_semantic_engine_v1 import (
        RuleMemIndex,
        STATIC_SEMANTIC_FRAMES,
        resolve_cross_turn_coreference,
    )
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model

    assert len(STATIC_SEMANTIC_FRAMES) >= 10
    rm = RuleMemIndex()
    rm.ingest_turn("D1:1", "Alice", "Alice relocated to Tokyo in May.")
    rm.ingest_turn("D1:2", "Bob", "Bob plays chess every Sunday.")
    hits = rm.query_frames("Where did Alice move?", top_k=2)
    assert any(h[1] == "D1:1" for h in hits)

    resolved = resolve_cross_turn_coreference(
        [
            {"dia_id": "D1:1", "session": "s1", "speaker": "Bob", "text": "My kids visited the science museum yesterday."},
            {"dia_id": "D1:2", "session": "s1", "speaker": "Bob", "text": "They were stoked about the dinosaur fossils!"},
        ]
    )
    assert any("kid" in tok for tok in resolved.get("D1:2", ()))

    um = UnifiedModel(load_model())
    rcm = um.unified_fast_create_routed_continual_memory()
    # Two distinct domains sharing the exact same fact key ("target_host") — zero cross-domain interference!
    rcm.observe("infra_db", {"subject": "db_prod", "predicate": "target_host", "obj": "10.0.1.5"})
    rcm.observe("infra_cache", {"subject": "db_prod", "predicate": "target_host", "obj": "10.0.9.9"})
    q_db = rcm.query("infra_db", {"subject": "db_prod", "predicate": "target_host"})
    q_cache = rcm.query("infra_cache", {"subject": "db_prod", "predicate": "target_host"})
    assert q_db["values"] == ["10.0.1.5"]
    assert q_cache["values"] == ["10.0.9.9"]
    assert rcm.summary()["domains_isolated"] == 2
    assert rcm.summary()["model_calls"] == 0


def test_strike4_universal_structural_repair_and_instant_learning():
    """Strike IV: verify Universal Structural Repair Basis (QuixBugs kth/lis patterns + HumanEvalFix abs/swap)
    and solve_unseen_by_instant_learning (PROBE -> INDUCE -> SPLIT -> INVERT -> COMPILE-AWAY -> Rung-0)."""
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model

    um = UnifiedModel(load_model())
    # 1. Universal Structural Repair: CallArgVarDelta (`kth`-class) & MonotonicAccumGuard (`lis`-class)
    kth_buggy = (
        "def kth(arr, k):\n"
        "    pivot = arr[0]\n"
        "    below = [x for x in arr if x < pivot]\n"
        "    above = [x for x in arr if x > pivot]\n"
        "    num_less = len(below)\n"
        "    num_lessoreq = len(arr) - len(above)\n"
        "    if k < num_less:\n"
        "        return kth(below, k)\n"
        "    elif k >= num_lessoreq:\n"
        "        return kth(above, k)\n"
        "    else:\n"
        "        return pivot\n"
    )
    kth_test = (
        "assert kth([1, 2, 3, 4, 5, 6, 7], 4) == 5\n"
        "assert kth([3, 6, 7, 1, 6, 3, 8, 9], 5) == 7\n"
    )
    r_code = um.unified_fast_solve_unseen_by_instant_learning(
        mode="code_repair",
        task_key="ut_kth",
        payload={"source": kth_buggy, "test_code": kth_test, "timeout_s": 0.25},
    )
    assert r_code["solved"] is True
    assert r_code["k3_model_calls"] == 0

    # 2. Unseen Black-Box Mechanism Discovery -> Rung-0 Compile-Away (0 oracle calls on Task #2!)
    oracle = lambda pt: 3.0 * pt["x"] * pt["z"] + 2.0
    r1 = um.unified_fast_solve_unseen_by_instant_learning(
        mode="blackbox_mechanism",
        task_key="ut_unseen_law",
        payload={
            "bounds": {"x": (1.0, 4.0), "z": (1.0, 4.0)},
            "target": "y",
            "holdout_points": [{"x": 5.0, "z": 2.0}],
            "query_point": {"x": 6.0, "z": 3.0},
        },
        oracle=oracle,
    )
    assert r1["solved"] is True and abs(r1["prediction"] - 56.0) < 1e-6 and r1["k3_model_calls"] == 0

    r2 = um.unified_fast_solve_unseen_by_instant_learning(
        mode="blackbox_mechanism",
        task_key="ut_unseen_law",
        payload={"query_point": {"x": 4.0, "z": 5.0}},
        oracle=None,
    )
    assert r2["solved"] is True and r2["tier"] == "RUNG0_COMPILED_MECHANISM"
    assert r2["probes_used"] == 0 and abs(r2["prediction"] - 62.0) < 1e-6

    # 3. Prose Guide & Demonstration modes
    rg = um.unified_fast_solve_unseen_by_instant_learning(
        mode="prose_guide",
        task_key="ut_guide",
        payload={"markdown": "# CLI\n```bash\n$ tool --flag 1\nok\n```\n", "program": "tool"},
    )
    assert rg["solved"] is True and rg["k3_model_calls"] == 0

    rd = um.unified_fast_solve_unseen_by_instant_learning(
        mode="demonstration",
        task_key="ut_demo",
        payload={"instruction": "Archive budget_2026.xlsx to finance/", "value": "budget_2026.xlsx"},
    )
    assert rd["solved"] is True and rd["extracted"] == "budget_2026.xlsx"


def test_strike_a_138_dark_engines_and_federation():
    """Strike A: verify 138 DARK_ENGINE_CATALOG entries (131 stdlib verified on bare Python)
    plus Hidden Capability Federation and 96-Organ Epistemic Portfolio ($0.00, 0 LLM calls)."""
    from canonical.swe_kernel.unified_fast_spine_v1 import DARK_ENGINE_CATALOG, DarkCapabilityRegistry
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model

    assert len(DARK_ENGINE_CATALOG) >= 138
    probe = DarkCapabilityRegistry().probe_all()
    assert probe["engines_total"] >= 138
    assert probe["stdlib_engines_total"] >= 131
    assert probe["stdlib_engines_verified"] == probe["stdlib_engines_total"]
    assert probe["model_calls"] == 0

    um = UnifiedModel(load_model())
    fed = um.unified_fast_federate_capabilities(query="causal dataflow repair")
    assert fed["k3_model_calls"] == 0
    assert fed["federated_engine_count"] >= 1
    assert fed["epistemic_organs_total"] >= 96
    assert fed["epistemic_organs_ready"] == fed["epistemic_organs_total"]


def test_strike_b_arc3_v8_d4_linear_mod_p_and_tiled_cue_csp():
    """Strike B: verify ARC-3 V8 exact D4 3x3 symmetries, GF(p) linear stencil solver,
    and per-panel tiled-cue CSP helper ($0.00, 0 LLM calls)."""
    from canonical.swe_kernel.minimal_arc3_agent_v1 import (
        GamePrior,
        MinimalArc3Agent,
        _analyze_tiled_cue_puzzle,
        _d4_transform_3x3,
        _solve_linear_mod_p,
    )

    import numpy as np
    pat = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 0]], dtype=np.int16)
    assert np.array_equal(_d4_transform_3x3(pat, 0), pat)
    assert len({tuple(_d4_transform_3x3(pat, k).ravel().tolist()) for k in range(8)}) >= 4

    # Exact linear system over GF(2): x0 ^ x1 = 1, x1 = 1 => x0 = 0, x1 = 1
    sol2 = _solve_linear_mod_p([[1, 1], [0, 1]], [1, 1], 2)
    assert sol2 == [0, 1]
    # Exact linear system over GF(3): x0 + x1 = 2, x0 + 2*x1 = 0 => x0 = 1, x1 = 1 (mod 3)
    sol3 = _solve_linear_mod_p([[1, 1], [1, 2]], [2, 0], 3)
    assert sol3 == [1, 1]

    gp = GamePrior()
    assert hasattr(gp, "cue_active_subcolor") and hasattr(gp, "cue_symmetry_idx")
    ag = MinimalArc3Agent()
    assert hasattr(ag, "_try_tiled_cue_solve") and callable(_analyze_tiled_cue_puzzle)


def test_strike_c_bm25f_relative_dates_and_prose_continual_memory():
    """Strike C: verify ZeroWeightBM25FIndex, relative date anchoring, and UnifiedModel
    Prose CL-Bench continual memory front door ($0.00, 0 LLM calls)."""
    from canonical.swe_kernel.hdc_semantic_engine_v1 import (
        ZeroWeightBM25FIndex,
        _resolve_relative_date,
    )
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model

    idx = ZeroWeightBM25FIndex([
        {"dia_id": "D1", "session": 1, "text": "Caroline attended the LGBTQ support group on Tuesday.", "speaker": "Caroline"},
        {"dia_id": "D2", "session": 1, "text": "Melanie painted a sunrise over the lake.", "speaker": "Melanie"},
    ])
    hits = idx.retrieve("support group Caroline", top_k=2)
    assert hits.get("dia_ids") and hits["dia_ids"][0] == "D1"

    anchored = _resolve_relative_date("yesterday", base_ts="1:56 pm on 8 May, 2023")
    assert anchored is not None and "7 May 2023" in anchored

    um = UnifiedModel(load_model())
    res = um.unified_fast_prose_continual_memory(
        [
            {"domain": "finance", "text": "If invoice amount exceeds 5000, then use code FIN-404. The invoice routing code is FIN-404."},
            {"domain": "devops", "text": "If deploy fails, then run ops-revert. The rollback command is ops-revert."},
        ],
        query="What is the invoice routing code?",
        domain="finance",
    )
    assert res["k3_model_calls"] == 0
    assert (res["compiled_facts"] + res["compiled_rules"]) >= 1
    assert "FIN-404" in str(res["query_result"])


def test_strike_d_v2_laws_beam2_js_causal_cegis_and_harbor(tmp_path):
    """Strike D: verify zero-LLM Python repair (Laws 8-14 / Beam-2), JS Causal CEGIS repair,
    and Harbor SWE subprocess agent via UnifiedModel ($0.00, 0 LLM calls)."""
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model
    from canonical.runtime import harbor_swe_zero_model_agent_v1 as hswe

    um = UnifiedModel(load_model())
    spine = um.unified_fast_spine()

    # Python zero-LLM repair (2-bug Beam-2 coupled edit)
    buggy_py = (
        "def total_positive(nums):\n"
        "    s = 1\n"
        "    for x in nums:\n"
        "        if x < 0:\n"
        "            s += x\n"
        "    return s\n"
    )
    test_py = (
        "assert total_positive([1, -2, 3, 4]) == 8\n"
        "assert total_positive([-5, -1]) == 0\n"
        "assert total_positive([]) == 0\n"
    )
    rep_py = spine.repair_function_fast(buggy_py, test_py, timeout_s=0.18)
    assert rep_py["fixed"] is True and rep_py["model_calls"] == 0

    # Live Node.js Causal CEGIS repair
    (tmp_path / "bound.js").write_text("function isBelow(x, hi) { return x <= hi; }\nmodule.exports = { isBelow };\n")
    (tmp_path / "bound.test.js").write_text(
        "const assert = require('assert');\n"
        "const { isBelow } = require('./bound');\n"
        "assert.strictEqual(isBelow(1, 2), true);\n"
        "assert.strictEqual(isBelow(2, 2), false);\n"
    )
    rep_js = um.unified_fast_repair_js_repo(tmp_path, "bound.test.js", editable_files=["bound.js"])
    assert rep_js["repaired"] is True and rep_js["k3_model_calls"] == 0

    # Harbor SWE self-check
    assert hswe.self_check()["verdict"] == "SELF_CHECK_PASS"


def test_strike_e_osworld_science_federation_and_closed_loop_front_doors():
    """Strike E: verify OSWorld 2.1 Zero-Model + UCA goal compiler, General Scientific Controller,
    and Closed-Loop Skill Crystallizer through UnifiedModel ($0.00, 0 LLM calls)."""
    from canonical.runtime.brain_unified_model_v1 import UnifiedModel, load_model

    um = UnifiedModel(load_model())
    osw = um.unified_fast_osworld_zero_model(
        "Write summary to report.json with status ok",
        domain="filesystem",
    )
    assert osw["k3_model_calls"] == 0
    assert osw["policy_ready"] is True
    assert "report.json" in osw["target_files"]

    sci = um.unified_fast_general_science({"prompt": "unknown unstructured query"})
    assert sci["k3_model_calls"] == 0
    assert sci["solution"]["model_dependency_count"] == 0

    cl = um.unified_fast_closed_loop_solve(
        before_snippet="if x <= hi:",
        after_snippet="if x < hi:",
        request={"goal": "check rule", "domain": "arithmetic"},
        learn=False,
    )
    assert cl["k3_model_calls"] == 0
    assert cl["crystallized_rule"]["hole_count"] == 2







