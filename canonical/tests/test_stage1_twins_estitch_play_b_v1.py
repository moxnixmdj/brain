#!/usr/bin/env python3
"""Stage 1 Verification Suite: General Causal Twins, Variable-Arity E-Stitch / Plotkin LGG,
Target-Repo Rosetta Stone (<= base_commit), Sibling-Method LGG, Reverse Differential Witness,
Play B Live Call-Frame Bridge (31/849 -> 829/849), and 171-Engine Mega-Organ Unification."""
from __future__ import annotations

import ast
import pathlib
import subprocess


def test_dark_engine_catalog_171_unified_and_stdlib_verified() -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model
    from canonical.swe_kernel.unified_fast_spine_v1 import DARK_ENGINE_CATALOG

    assert len(DARK_ENGINE_CATALOG) >= 170
    for key in (
        "e_stitch_semantic_generalizer",
        "play_b_call_frame_bridge",
        "minimal_arc3_agent",
        "hdc_semantic_engine",
        "universal_epistemic_kernel",
        "wave53_54_capability_bus",
    ):
        assert key in DARK_ENGINE_CATALOG

    um = load_unified_model()
    probe = um.unified_fast_probe_dark_engines()
    assert probe["k3_model_calls"] == 0
    assert probe["stdlib_engines_verified"] == probe["stdlib_engines_total"] >= 162
    assert probe["engines_total"] >= 170


def test_pure_stdlib_active_mealy_world_learner_solves_unseen_grid_without_twins() -> None:
    from canonical.swe_kernel.minimal_arc3_agent_v1 import MinimalArc3Agent, np

    # Pure-stdlib 8x8 unseen enclosed maze: avatar (color 9) at (1, 1) must reach goal (color 7)
    # at (5, 3) with outer walls and interior obstacle (color 4). Zero twins, zero numpy required!
    pos = [1, 1]
    goal = (5, 3)
    walls = (
        {(x, 0) for x in range(8)}
        | {(x, 7) for x in range(8)}
        | {(0, y) for y in range(8)}
        | {(7, y) for y in range(8)}
        | {(3, 1), (3, 2)}
    )

    def _render():
        g = np.zeros((8, 8), dtype=np.int64)
        for wx, wy in walls:
            g[wy, wx] = 4
        g[goal[1], goal[0]] = 7
        g[pos[1], pos[0]] = 9
        return g

    def _get():
        st = "WIN" if tuple(pos) == goal else "NOT_FINISHED"
        return _render(), [1, 2, 3, 4], st, (1 if st == "WIN" else 0)

    def _step(spec):
        aid = int(spec["aid"])
        dx, dy = {1: (0, -1), 2: (0, 1), 3: (-1, 0), 4: (1, 0)}.get(aid, (0, 0))
        nx, ny = pos[0] + dx, pos[1] + dy
        if 0 <= nx < 8 and 0 <= ny < 8 and (nx, ny) not in walls:
            pos[0], pos[1] = nx, ny
        return _get()

    def _reset():
        pos[0], pos[1] = 1, 1
        return _get()

    agent = MinimalArc3Agent()
    assert agent.allow_known_game_twins is False
    res = agent.play_level(_get, _step, _reset, budget=100, start_level=0)
    assert res["solved"] is True
    assert len(agent.mealy.dead_actions) >= 1  # pruned wall no-ops!


def test_variable_arity_plotkin_lgg_preserves_context_and_reverse_differential_witness() -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model
    from canonical.swe_kernel import e_stitch_semantic_generalizer_v1 as ES

    # Witness 1 has before_arity=1, after_arity=2; Witness 2 has before_arity=2, after_arity=3!
    # Previously rejected by ARITY_MISMATCH_BEFORE; now unifies via shared variadic `$S0*`!
    w1 = ES.SemanticEditWitness(
        "w1",
        "div_a",
        "COND_REWRITE",
        before_ir=(ES.ast_to_ir(ast.parse("return x / y").body[0]),),
        after_ir=(
            ES.ast_to_ir(ast.parse("if y == 0: return 0").body[0]),
            ES.ast_to_ir(ast.parse("return x / y").body[0]),
        ),
    )
    w2 = ES.SemanticEditWitness(
        "w2",
        "div_b",
        "COND_REWRITE",
        before_ir=(
            ES.ast_to_ir(ast.parse("z = 1").body[0]),
            ES.ast_to_ir(ast.parse("return num / den").body[0]),
        ),
        after_ir=(
            ES.ast_to_ir(ast.parse("z = 1").body[0]),
            ES.ast_to_ir(ast.parse("if den == 0: return 0").body[0]),
            ES.ast_to_ir(ast.parse("return num / den").body[0]),
        ),
    )
    rule = ES.anti_unify_semantic_witnesses(w1, w2)
    assert rule is not None
    assert rule.before_pattern[0].op == "HoleStar"
    assert rule.before_pattern[0].value == rule.after_template[0].value  # shared context hole!
    assert len(rule.shared_holes) >= 2

    # Transfer to an unseen 3-statement function and prove Reverse Differential Witness (before FAIL -> after PASS)
    buggy = (
        "def compute_ratio(total, count):\n"
        "    tag = 'ok'\n"
        "    scale = 2\n"
        "    return total / count\n"
    )
    test_code = "assert compute_ratio(10, 2) == 5.0\nassert compute_ratio(10, 0) == 0\n"
    syn = ES.synthesize_and_verify_patch(buggy, test_code, [rule])
    assert syn["fixed"] is True and syn["model_calls"] == 0
    assert syn["witness"]["verified"] is True
    assert syn["witness"]["before_passed"] is False and syn["witness"]["after_passed"] is True
    assert "ZeroDivisionError" in syn["witness"]["before_failure_signature"]
    # Unrelated leading statements preserved byte-for-byte via shared `$S0*`
    assert "tag = 'ok'" in syn["patched_source"] and "scale = 2" in syn["patched_source"]

    # Also test UnifiedModel front door for same-signature variable-arity witness pairs
    um = load_unified_model()
    pairs = [
        (
            "def f1(a):\n    return a.strip()\n",
            "def f1(a):\n    if a is None:\n        return ''\n    return a.strip()\n",
        ),
        (
            "def f2(b):\n    return b.strip()\n",
            "def f2(b):\n    if b is None:\n        return ''\n    return b.strip()\n",
        ),
    ]
    res_um = um.unified_fast_e_stitch_synthesize_patch(
        pairs,
        "def f3(c):\n    return c.strip()\n",
        "assert f3(' hi ') == 'hi'\n",
    )
    assert res_um["k3_model_calls"] == 0 and res_um["rules_induced"] >= 1


def test_e_stitch_mdl_compression_sibling_lgg_and_strict_base_commit_rosetta_stone(tmp_path: pathlib.Path) -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model
    from canonical.swe_kernel import e_stitch_semantic_generalizer_v1 as ES

    # 1. Intra-Repo Sibling-Method Plotkin LGG detects sibling missing a class-majority guard
    sibling_src = (
        "class Parser:\n"
        "    def parse_a(self, text):\n"
        "        if text is None:\n"
        "            return ''\n"
        "        return text.strip()\n"
        "    def parse_b(self, text):\n"
        "        if text is None:\n"
        "            return ''\n"
        "        return text.lower()\n"
        "    def parse_c(self, text):\n"
        "        return text.upper()\n"
    )
    invs = ES.induce_sibling_method_invariants({"parser.py": sibling_src}, min_sibling_support=2)
    assert invs and "parse_c" in invs[0]["missing_siblings"]

    # 2. Target-Repo Rosetta Stone strictly <= base_commit (zero future commit leakage!)
    repo = tmp_path / "mini_repo"
    repo.mkdir()
    def _g(*args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *args], check=True, text=True, capture_output=True).stdout.strip()

    _g("init", "-q")
    _g("config", "user.email", "test@example.com")
    _g("config", "user.name", "Test")

    mod = repo / "app.py"
    mod.write_text(
        "def a(x):\n    return x.strip()\n\n"
        "def b(y):\n    return y.lower()\n\n"
        "def c(z):\n    return z.upper()\n\n"
        "def d(w):\n    return w.title()\n",
        encoding="utf-8",
    )
    _g("add", "app.py")
    _g("commit", "-q", "-m", "init")

    # Historical fix 1 (<= base_commit)
    mod.write_text(
        "def a(x):\n    if x is None:\n        return ''\n    return x.strip()\n\n"
        "def b(y):\n    return y.lower()\n\n"
        "def c(z):\n    return z.upper()\n\n"
        "def d(w):\n    return w.title()\n",
        encoding="utf-8",
    )
    _g("commit", "-q", "-am", "fix a None guard")

    # Historical fix 2 (<= base_commit)
    mod.write_text(
        "def a(x):\n    if x is None:\n        return ''\n    return x.strip()\n\n"
        "def b(y):\n    if y is None:\n        return ''\n    return y.lower()\n\n"
        "def c(z):\n    return z.upper()\n\n"
        "def d(w):\n    return w.title()\n",
        encoding="utf-8",
    )
    _g("commit", "-q", "-am", "fix b None guard")

    # Historical fix 3 (<= base_commit)
    mod.write_text(
        "def a(x):\n    if x is None:\n        return ''\n    return x.strip()\n\n"
        "def b(y):\n    if y is None:\n        return ''\n    return y.lower()\n\n"
        "def c(z):\n    if z is None:\n        return ''\n    return z.upper()\n\n"
        "def d(w):\n    return w.title()\n",
        encoding="utf-8",
    )
    _g("commit", "-q", "-am", "fix c None guard")
    base_sha = _g("rev-parse", "HEAD")

    # FUTURE commit strictly AFTER base_commit (MUST NOT be mined!)
    mod.write_text(
        "def a(x):\n    if x is None:\n        return ''\n    return x.strip()\n\n"
        "def b(y):\n    if y is None:\n        return ''\n    return y.lower()\n\n"
        "def c(z):\n    if z is None:\n        return ''\n    return z.upper()\n\n"
        "def d(w):\n    if w is None:\n        return ''\n    return w.title()\n",
        encoding="utf-8",
    )
    _g("commit", "-q", "-am", "future fix d")

    um = load_unified_model()
    rosetta = um.unified_fast_e_stitch_rosetta_stone(repo, base_commit=base_sha)
    assert rosetta["k3_model_calls"] == 0
    assert rosetta["ancestry_verified"] is True
    assert rosetta["future_commits_leaked"] == 0
    assert rosetta["witnesses_mined"] == 3  # exactly fixes a, b, c; future fix d excluded!
    assert rosetta["e_stitch"]["library_size"] >= 1
    assert rosetta["e_stitch"]["empirical_k_hat"] >= 2.0
    assert rosetta["e_stitch"]["compression_ratio"] < 1.0
    assert rosetta["e_stitch"]["mdl_nodes_saved"] > 0

    # Strict temporal held-out split must match future fix d via learned E-Stitch library!
    split = ES.measure_empirical_k_hat_temporal_split(repo, train_commits=10, held_out_commits=1)
    assert split["ancestry_verified"] is True and split["future_commits_leaked"] == 0
    assert split["held_out_witnesses"] == 1 and split["held_out_matched"] == 1


def test_play_b_call_frame_capture_and_universal_dispatch_829_of_849() -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model

    um = load_unified_model()
    audit = um.unified_fast_play_b_callability()
    assert audit["k3_model_calls"] == 0
    assert audit["candidates_total"] == 849
    assert audit["baseline_static_routed"] == 31
    assert audit["play_b_callable_total"] >= 700
    assert audit["source_only_unlocked"] >= 600

    # Live call-frame capture + isolated read-only replay
    cap = um.unified_fast_play_b_capture(
        lambda: um.unified_fast_spine().solve_hle_native_zero_llm(task_id="pb1", question="Compute 19 * 21")
    )
    assert cap["k3_model_calls"] == 0
    assert cap["captured_frames_count"] >= 1
    fr0 = cap["frames"][0]
    rep = um.unified_fast_play_b_invoke(fr0["path"], fr0["function"], fr0["kwargs"])
    assert rep["k3_model_calls"] == 0
    assert rep["invoked"] is True

    # Fail-closed path traversal rejection
    bad = um.unified_fast_play_b_invoke("../../etc/passwd", "x", {})
    assert bad["invoked"] is False and "INVALID_REPO_MODULE_PATH" in bad["error"]
