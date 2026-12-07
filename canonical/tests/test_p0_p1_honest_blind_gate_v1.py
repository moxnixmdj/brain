"""Non-circular P0 + P1 Blind Generalization, Ablation & Honest Telemetry Gate.

Tests:
  1. All 12 previously-failing natural unseen probes (were 0/12 on ba5eaa5d).
  2. Fresh unseen generalization holdout across NL/DRS/WorldKB, Pratt symbolic
     calculus & word problems, ADD-first & 2-file SWE repairs, multi-toolchain
     compiler diagnostics, MetaAct GEAR guards, fail-closed spatial/negation UI
     grounding, 50-color & noisy RGB C99 segmentation, and OPINE-World + PRO-LONG.
  3. Honest raw n-ary AST & MDL telemetry (including library definition bits).
  4. Mandatory `with_store > empty_store` ablations (JitRL & GEAR guards).
  5. Alpha-normalized Slotted AST `infini-gram` C99 suffix array.
  6. POSIX `os.fork()` CoW Zygote speculative verification + latency check.
  7. Live wiring of all 9 dormant zero-regex repo engines + pluggable Option-B hook.
"""

from __future__ import annotations

import math
import os
import stat
import time
from pathlib import Path

from canonical.runtime._zw_accel import (
    ASTInfiniGramPrior,
    alpha_normalize_ast_tokens,
    get_c_accel,
)
from canonical.runtime._zw_swe_terminal_ui import JitRLAdvantageRanker
from canonical.runtime._zw_symbolic_math import sym_eval_float, sym_parse
from canonical.runtime.unified_zero_weight_core_v1 import (
    RefusalLoop,
    RelationalWorldLearner,
    UnifiedZeroWeightCoreV1,
)


def test_prior_12_unseen_probes_all_pass() -> None:
    core = UnifiedZeroWeightCoreV1()

    # 1. Multi-sentence DRS coreference ("the former" + "she" + alias + conjunctive modal rule)
    assert core.reason_english(
        "Dr. Elena Vance leads the Orion team. Although the former stepped down last week, "
        "she still holds root access. Every leader with root access can deploy services.",
        "Can Elena deploy services?",
    ) is True

    # 2. Multi-word passive voice
    assert core.reason_english(
        "The primary database cluster was migrated by the security team.",
        "Who migrated the primary database cluster?",
    ) == ["security_team"]

    # 3. Built-in lossless structured world KB (IUPAC periodic table)
    assert core.reason_english("", "What is the atomic number of gold?") == 79

    # 4. Chain-rule symbolic differentiation
    d_sin = core.solve_math("Differentiate sin(x^2) with respect to x")
    assert isinstance(d_sin, str)
    # Numerically verify equivalence across 5 unseen points!
    parsed_d = sym_parse(d_sin)
    for xv in (-1.3, -0.4, 0.2, 0.9, 1.7):
        assert math.isclose(sym_eval_float(parsed_d, {"x": xv}), 2 * xv * math.cos(xv * xv), rel_tol=1e-9)

    # 5. Two-train catch-up word problem (exact Fraction algebra)
    assert core.solve_math(
        "A train leaves at 60 km/h. Another leaves 2 hours later at 90 km/h on the same track. "
        "How many hours until it catches up?"
    ) == 4

    # 6-9. Real compiler/linker/build/type-checker diagnostics
    d_gcc = core.futamura.diagnose_cli_error("foo.c:12:10: fatal error: zlib.h: No such file or directory")
    assert d_gcc is not None and d_gcc["kind"] == "missing_c_header" and "zlib1g-dev" in d_gcc["repair"]

    d_ld = core.futamura.diagnose_cli_error(
        "error while loading shared libraries: libfoo.so.2: cannot open shared object file"
    )
    assert d_ld is not None and d_ld["kind"] == "missing_shared_library"

    d_cm = core.futamura.diagnose_cli_error(
        'CMake Error: Could not find a package configuration file provided by "OpenSSL"'
    )
    assert d_cm is not None and "libssl-dev" in d_cm["repair"]

    d_mypy = core.futamura.diagnose_cli_error(
        'app.py:42: error: Incompatible return value type (got "str", expected "int")  [return-value]'
    )
    assert d_mypy is not None and d_mypy["kind"] == "type_error:return-value"

    # 10. Nested dict literal extraction + recursive dict flattening synthesis
    flat_res = core.synthesize_from_prose_spec(
        'Write flatten_dict where flatten_dict({"a": {"b": 1}}) == {"a.b": 1} and flatten_dict({"x": 2}) == {"x": 2}'
    )
    assert flat_res is not None
    ns: dict = {}
    exec(flat_res["code"], ns)
    # Test on UNSEEN 3-level nested dict!
    assert ns["flatten_dict"]({"a": {"b": {"c": 42}}, "k": 7}) == {"a.b.c": 42, "k": 7}

    # 11. Compositional prose property synthesis for 3-arg clamp
    clamp_res = core.jit_hypothesis_probe("Write a function that clamps x between lo and hi")
    assert clamp_res["mode"] == "property_prose_synthesis"
    cns: dict = {}
    params = clamp_res["param_names"]
    indented = "\n".join("    " + ln for ln in clamp_res["result"].splitlines())
    exec(f"def clamp({', '.join(params)}):\n{indented}\n", cns)
    assert cns["clamp"](-100, -5, 5) == -5
    assert cns["clamp"](3, -5, 5) == 3
    assert cns["clamp"](99, -5, 5) == 5

    # 12. Hierarchical + negated UI action grounding
    ui = core.futamura.ground_ui_action(
        "Click Save inside Export dialog, not the toolbar button",
        [
            {"id": "b1", "role": "button", "name": "Save", "parent": "Toolbar", "bbox": (0, 0, 40, 20)},
            {"id": "b2", "role": "button", "name": "Save", "parent": "Export dialog", "bbox": (200, 300, 260, 330)},
        ],
    )
    assert ui is not None and ui["node_id"] == "b2"


def test_fresh_unseen_nl_drs_and_world_kb_holdout() -> None:
    core = UnifiedZeroWeightCoreV1()

    # Appositive relative clause + short alias
    ctx1 = "Prof. Marcus Chen, who manages the billing service, approved the invoice."
    assert core.reason_english(ctx1, "Who approved the invoice?") == ["prof_marcus_chen"]
    assert core.reason_english(ctx1, "Is Marcus a manager?") is True

    # "the latter" anaphor
    ctx2 = "Alice hired Bob. The latter designed the cache."
    assert core.reason_english(ctx2, "Who designed the cache?") == ["bob"]

    # Explicit non-monotonic negation overrides universal modal rule
    ctx3 = "Every member in ops can restart servers. Bob is in ops. Bob can not restart servers. Carol is in ops."
    assert core.reason_english(ctx3, "Can Carol restart servers?") is True
    assert core.reason_english(ctx3, "Can Bob restart servers?") is False

    # Unseen World KB facts (exact zero-hallucination periodic table & science)
    assert core.reason_english("", "What element has atomic number 26?") == "iron"
    assert core.reason_english("", "What is the chemical symbol of tungsten?") == "W"
    assert core.reason_english("", "What is the chemical formula of sulfuric acid?") == "H2SO4"
    assert core.reason_english("", "What is the speed of light?") == "299792458 m/s"
    assert core.reason_english("", "What is the capital of Egypt?") == "cairo"


def test_fresh_unseen_symbolic_calculus_and_word_problems_holdout() -> None:
    core = UnifiedZeroWeightCoreV1()

    # Product rule: d/dx (x^2 * sin(x)) = 2*x*sin(x) + x^2*cos(x)
    d_prod = sym_parse(core.solve_math("d/dx (x^2 * sin(x))"))
    for xv in (-1.1, 0.5, 2.3):
        expected = 2 * xv * math.sin(xv) + xv * xv * math.cos(xv)
        assert math.isclose(sym_eval_float(d_prod, {"x": xv}), expected, rel_tol=1e-9)

    # Quotient rule + LaTeX \frac: d/dx \frac{x}{x + 1} = 1/(x+1)^2
    d_quot = sym_parse(core.solve_math(r"Differentiate \frac{x}{x + 1} with respect to x"))
    for xv in (0.0, 1.0, 2.5):
        assert math.isclose(sym_eval_float(d_quot, {"x": xv}), 1.0 / (xv + 1.0) ** 2, rel_tol=1e-9)

    # Log chain rule: d/dx ln(3x^2 + 1) = 6x / (3x^2 + 1)
    d_log = sym_parse(core.solve_math("derivative of ln(3x^2 + 1)"))
    for xv in (-2.0, 0.3, 1.5):
        assert math.isclose(sym_eval_float(d_log, {"x": xv}), 6 * xv / (3 * xv * xv + 1), rel_tol=1e-9)

    # 2nd order derivative: d^2/dx^2 exp(2x) = 4*exp(2x)
    d2 = sym_parse(core.solve_math("second derivative of exp(2x)"))
    for xv in (-0.5, 0.0, 1.2):
        assert math.isclose(sym_eval_float(d2, {"x": xv}), 4.0 * math.exp(2.0 * xv), rel_tol=1e-9)

    # Point evaluation
    assert core.solve_math("Differentiate x^3 + 2*x at x = 4") == 50

    # Symbolic integration with linear u-substitution: integral of cos(3x) = sin(3x)/3
    anti = sym_parse(core.solve_math("integrate cos(3x)"))
    for xv in (0.1, 0.7, 1.4):
        assert math.isclose(sym_eval_float(anti, {"x": xv}), math.sin(3 * xv) / 3.0, rel_tol=1e-9)

    # Taylor expansion of exp(x) order 3
    tay = sym_parse(core.solve_math("taylor series of exp(x) order 3"))
    assert math.isclose(sym_eval_float(tay, {"x": 1.0}), 1 + 1 + 0.5 + 1 / 6, rel_tol=1e-9)

    # Word problems: opposite-direction meeting, combined work-rate, compound interest, % change
    assert core.solve_math(
        "Two cyclists start 150 km apart and ride toward each other at 20 km/h and 30 km/h. How many hours until they meet?"
    ) == 3
    assert core.solve_math(
        "Alice completes a report in 6 hours and Bob completes it in 3 hours. Working together, how long does it take?"
    ) == 2
    assert core.solve_math("Calculate compound interest amount on $1000 at 10% for 2 years") == 1210
    assert core.solve_math("What is 250 increased by 20%?") == 300


def test_swe_add_guards_2file_coordination_proposer_and_jitrl_ablation() -> None:
    core = UnifiedZeroWeightCoreV1()

    # 1. Missing ADD guard: division by zero (72.3% ADD taxonomy!)
    src_div = "def safe_ratio(a, b):\n    return a / b\n"
    tests_div = ["assert safe_ratio(10, 2) == 5.0", "assert safe_ratio(7, 0) == 0"]
    r_div = core.futamura.closed_loop_swe_repair(src_div, tests_div)
    assert r_div["status"] == "repaired" and r_div["repair_mode"] == "add_divzero_guard"

    # 2. Missing ADD guard: negative value must raise ValueError
    src_neg = "def half_nonneg(n):\n    return n // 2\n"
    tests_neg = [
        "assert half_nonneg(8) == 4",
        "try:\n    half_nonneg(-1)\n    assert False\nexcept ValueError:\n    pass",
    ]
    r_neg = core.futamura.closed_loop_swe_repair(src_neg, tests_neg)
    assert r_neg["status"] == "repaired" and r_neg["repair_mode"] in ("add_neg_guard_raise", "add_nonpos_guard_raise")

    # 3. Simultaneous 2-file coordinated bug fix across cross-importing modules!
    files = {
        "mod_a.py": "def inc_bound(x, hi):\n    return x if x < hi else hi\n",
        "mod_b.py": "from mod_a import inc_bound\ndef score(a, b):\n    return inc_bound(a, 10) - b\n",
    }
    tests_2f = [
        "from mod_a import inc_bound\nassert inc_bound(5, 10) == 5",
        "from mod_b import score\nassert score(5, 3) == 8",
    ]
    r_2f = core.futamura.closed_loop_multifile_swe_repair(files, tests_2f)
    assert r_2f["status"] == "repaired"

    # True simultaneous 2-file failure where BOTH files must be edited together
    files_both = {
        "m_left.py": "def left_val(x):\n    return x - 1\n",
        "m_right.py": "def right_val(y):\n    return y * 10\n",
    }
    tests_both = [
        "from m_left import left_val\nassert left_val(5) == 5",
        "from m_right import right_val\nassert right_val(4) == 14",
    ]
    r_both = core.futamura.closed_loop_multifile_swe_repair(files_both, tests_both)
    assert r_both["status"] == "repaired" and r_both["repair_mode"].startswith("coordinated_2file:")
    assert set(r_both["patched_files"].keys()) == {"m_left.py", "m_right.py"}

    # 4. Option A default proposer is strictly None ($0 spend); Option B pluggable hook verified
    assert core.proposer is None
    tricky = "def magic(x):\n    return 0\n"
    tricky_tests = ["assert magic(3) == 314159"]
    assert core.futamura.closed_loop_swe_repair(tricky, tricky_tests)["status"] == "no_patch_found"
    res_optb = core.futamura.closed_loop_swe_repair(
        tricky,
        tricky_tests,
        proposer=lambda _ctx: [
            "def magic(x):\n    return 999\n",          # bogus -> MUST be rejected!
            "def magic(x):\n    return 314159\n",       # valid -> accepted!
        ],
    )
    assert res_optb["status"] == "repaired" and res_optb["repair_mode"] == "pluggable_proposer"

    # 5. Mandatory JitRL ablation: `with_store` beats `empty_store` strictly on candidate trials!
    src_ab = "def ratio2(x, y):\n    return x / y\n"
    t_ab = ["assert ratio2(8, 2) == 4.0", "assert ratio2(5, 0) == 0"]
    cold = core.futamura.closed_loop_swe_repair(src_ab, t_ab, jitrl=None)
    ranker = JitRLAdvantageRanker(beta=4.0)
    for _ in range(5):
        ranker.record_outcome("swe_single", "add_divzero_guard", True)
        ranker.record_outcome("swe_single", "ast_binop_swap", False)
    warm = core.futamura.closed_loop_swe_repair(src_ab, t_ab, jitrl=ranker)
    assert warm["status"] == "repaired" and cold["status"] == "repaired"
    assert warm["candidates_tried"] < cold["candidates_tried"]
    assert ranker.admit_subtask_skill("guard_div0", "if $0 == 0:\n    return 0", arity=1, verified_uses=3) is True


def test_c99_accel_slotted_ast_infini_gram_and_rgb_segmentation() -> None:
    # Alpha-normalized Slotted AST renaming invariance
    import ast as _ast

    t1, _ = alpha_normalize_ast_tokens(_ast.parse("def f(alpha, beta):\n    if beta == 0:\n        return 0\n    return alpha / beta"))
    t2, _ = alpha_normalize_ast_tokens(_ast.parse("def g(x, y):\n    if y == 0:\n        return 0\n    return x / y"))
    assert t1 == t2

    prior = ASTInfiniGramPrior()
    n_stmts = prior.index_python_sources([
        "def f(a, b):\n    if b == 0:\n        return 0\n    return a / b\n",
        "def g(p, q):\n    if q == 0:\n        return 0\n    return p / q\n",
        "def h(u):\n    if u is None:\n        return None\n    return u + 1\n",
    ])
    assert n_stmts >= 6
    if get_c_accel() is not None:
        assert prior.used_c_accel is True
    eff_n, dist = prior.next_token_dist(t1[:10], top_k=4)
    assert eff_n >= 4 and len(dist) >= 1 and dist[0][1] > 0.5
    donors = prior.rank_donor_guards(["denom"])
    assert any("denom" in d for d in donors)

    # 50-color RGB frame: ZERO punctuation overflow!
    core = UnifiedZeroWeightCoreV1()
    row = [(0, 0, 0)] * 20 + [(i * 5, (i * 37) % 255, (i * 91) % 255) for i in range(1, 51)]
    grid50, objs50, meta50 = core.futamura.segment_rgb_frame([row], return_meta=True)
    assert len(objs50) == 50
    toks50 = {o["token"] for o in objs50}
    assert "A" in toks50 and "Z" in toks50 and "C26" in toks50 and "C49" in toks50
    assert all(o["token"].isalnum() for o in objs50)  # NO punctuation like '[', '\\', ']'!
    assert meta50["palette_size"] == 51

    # Noisy hollow 6x6 square (2x2 upscaled check + hole counting + quantization tolerance!)
    bg = (10, 10, 10)
    frame = [[bg for _ in range(7)] for _ in range(7)]
    for r in range(1, 6):
        for c in range(1, 6):
            if r in (1, 5) or c in (1, 5):
                # Inject slight JPEG/AA jitter (+/- 3 per channel)
                jitter = (r + c) % 4
                frame[r][c] = (200 + jitter, 50 - jitter, 50 + jitter)
    _, objs_q, _ = core.futamura.segment_rgb_frame(frame, color_tolerance=16, return_meta=True)
    assert len(objs_q) == 1
    assert objs_q[0]["area"] == 16
    assert objs_q[0]["holes"] == 1  # detects enclosed interior cavity!

    # Uniform 2x2 pixel tile-size autocorrelation detection
    tile_frame = [
        [(0, 0, 0), (0, 0, 0), (255, 0, 0), (255, 0, 0)],
        [(0, 0, 0), (0, 0, 0), (255, 0, 0), (255, 0, 0)],
        [(0, 255, 0), (0, 255, 0), (0, 0, 0), (0, 0, 0)],
        [(0, 255, 0), (0, 255, 0), (0, 0, 0), (0, 0, 0)],
    ]
    _, _, tmeta = core.futamura.segment_rgb_frame(tile_frame, return_meta=True)
    assert tmeta["tile_size"] == (2, 2)


def test_fail_closed_ui_grounding_and_spatial_relations() -> None:
    core = UnifiedZeroWeightCoreV1()
    dup_nodes = [
        {"id": "s1", "role": "button", "name": "Save", "bbox": (10, 10, 60, 40)},
        {"id": "s2", "role": "button", "name": "Save", "bbox": (10, 200, 60, 230)},
    ]
    # Ambiguous tie -> MUST abstain fail-closed (no silent wrong click!)
    assert core.futamura.ground_ui_action("Click Save", dup_nodes) is None
    diag = core.futamura.ground_ui_action("Click Save", dup_nodes, return_diagnostics=True)
    assert diag is not None and diag["status"] == "abstained" and diag["reason"] == "ambiguous_tie"
    # Ordinal spatial disambiguation works cleanly
    assert core.futamura.ground_ui_action("Click the top Save button", dup_nodes)["node_id"] == "s1"
    assert core.futamura.ground_ui_action("Click the bottom Save button", dup_nodes)["node_id"] == "s2"

    # Relative spatial constraint ("right of Username")
    form = [
        {"id": "lbl", "role": "label", "name": "Username", "bbox": (10, 50, 90, 80)},
        {"id": "inp_l", "role": "textbox", "name": "Input", "bbox": (0, 50, 8, 80)},
        {"id": "inp_r", "role": "textbox", "name": "Input", "bbox": (120, 50, 260, 80)},
    ]
    hit = core.futamura.ground_ui_action("Type alice into Input right of Username", form)
    assert hit is not None and hit["node_id"] == "inp_r" and hit["text"] == "alice"


def test_multi_toolchain_diagnostics_and_gear_guard_ablation(tmp_path: Path) -> None:
    core = UnifiedZeroWeightCoreV1()
    assert core.futamura.diagnose_cli_error("error[E0433]: failed to resolve: use of undeclared crate `serde`")["kind"] == "rust_compile_error"
    assert "-lpthread" in core.futamura.diagnose_cli_error("main.o: undefined reference to `pthread_create'")["repair"]
    assert "go get" in core.futamura.diagnose_cli_error('main.go:3:8: cannot find package "github.com/pkg/errors"')["repair"]
    assert "npm install" in core.futamura.diagnose_cli_error("Error: Cannot find module 'express'")["repair"]
    assert core.futamura.diagnose_cli_error("src/index.ts(10,5): error TS2304: Cannot find name 'foo'")["kind"] == "ts_type_error"
    assert "8080" in core.futamura.diagnose_cli_error("OSError: [Errno 98] Address already in use on port 8080")["repair"]

    # Typed --help operator extraction
    op = core.futamura.compile_manpage_to_operator(
        "Deploy build artifact.\n  --env=<stage|prod>  --port <int>  --timeout=SECONDS\nRequires docker to deploy.",
        "deployctl",
    )
    assert op["typed_flags"].get("--port") == "int"
    assert op["typed_flags"].get("--env") == "stage|prod"

    # MetaAct GEAR guard ablation: zero manual learn_refusal_law needed!
    script = tmp_path / "run_job.sh"
    script.write_text("#!/bin/sh\necho GEAR_OK\n", encoding="utf-8")
    os.chmod(script, 0o644)  # NOT executable!

    loop = RefusalLoop()
    r1 = loop.run_shell("./run_job.sh", tmp_path)
    assert r1["pass"] is True and r1["stdout"] == "GEAR_OK"
    assert r1["steps"] == 2  # step 1 refused -> auto-diagnosed -> chmod +x + GEAR guard recorded -> step 2 passed

    # Strip +x again and re-run: GEAR pre-guard prevents the violation BEFORE execution (steps == 1!)
    os.chmod(script, stat.S_IRUSR | stat.S_IWUSR)
    r2 = loop.run_shell("./run_job.sh", tmp_path)
    assert r2["pass"] is True and r2["stdout"] == "GEAR_OK"
    assert r2["steps"] == 1 and len(r2["guards_applied"]) >= 1


def test_opine_world_prolong_and_multi_object_astar() -> None:
    w = RelationalWorldLearner()
    # Observe free move right, free move down, wall hit, switch toggle, and 2 pushables!
    w.observe(
        [["P", ".", "."], [".", ".", "."]],
        "R",
        [[".", "P", "."], [".", ".", "."]],
    )
    w.observe(
        [[".", "P", "."], [".", ".", "."]],
        "L",
        [["P", ".", "."], [".", ".", "."]],
    )
    w.observe(
        [["P", "."], [".", "."]],
        "D",
        [[".", "."], ["P", "."]],
    )
    w.observe(
        [[".", "."], ["P", "."]],
        "U",
        [["P", "."], [".", "."]],
    )
    w.observe([["P", "#"]], "R", [["P", "#"]])
    # Observe pushing box A and box B
    w.observe([["P", "A", "."]], "R", [[".", "P", "A"]])
    w.observe([["P", "B", "."]], "R", [[".", "P", "B"]])
    # Observe toggle switch S opening door D -> .
    w.observe([["P", "S", "D"]], "R", [[".", "P", "O"]])
    assert "S" in w.toggle_rules and w.toggle_rules["S"] == ("D", "O")

    # PRO-LONG queryable episode log
    toggle_events = w.query_history(lambda e: e["toggled"] is not None)
    assert len(toggle_events) == 1
    assert w.predict([["P", "S", "D"]], "R") == [[".", "P", "O"]]

    # OPINE-World epistemic exploration chooses novel object 'X' over known wall '#'
    chosen = w.ontology_error_action([["#", "P", "X"]], ["L", "R"])
    assert chosen == "R"

    # Multi-object A* simultaneous 2-box push plan
    grid = [
        [".", ".", ".", "."],
        ["P", "A", ".", "."],
        [".", "B", ".", "."],
        [".", ".", ".", "."],
    ]
    plan = w.plan_push_multi(grid, {"A": (1, 2), "B": (2, 2)})
    assert plan is not None
    cur = [list(r) for r in grid]
    for act in plan:
        cur = w.predict(cur, act)
    assert cur[1][2] == "A" and cur[2][2] == "B"


def test_honest_estitch_raw_ast_mdl_cow_zygote_and_9_organs() -> None:
    core = UnifiedZeroWeightCoreV1()

    # 1. All >=9 (now 15 with Phase A additions) dormant zero-regex organs wired & live
    inv = core.organ_inventory()
    assert len(inv) >= 9 and all(v["wired"] for v in inv.values()), inv

    # Exercise e-graph canonicalizer + guarded meaning IR lowering directly
    canon = core.canonicalize_python_egraph("def f(x):\n    return x + 0\n")
    assert "def f" in canon
    mir = core.lower_python_mir("def g(a, b):\n    return a if a > b else b\n")
    assert mir is not None

    # 2. Honest raw-AST & MDL telemetry on retained_repair_projects_v1
    paths = sorted(Path("canonical/tests/fixtures/retained_repair_projects_v1").glob("*.py"))[:2]
    rep = core.compress_python_files(paths, max_macros=24)
    assert rep.raw_ast_nodes_before > 0
    assert rep.raw_ast_nodes_before < rep.total_nodes_before  # exposes cons-tree binarization explicitly!
    assert rep.raw_ast_node_compression_ratio > 1.3
    assert rep.raw_ast_depth_collapse_k >= 1.0
    assert rep.library_definition_nodes > 0
    assert rep.mdl_compression_ratio > 1.0

    # 3. POSIX os.fork() CoW Zygote speculative verifier latency & correctness
    mod_ok = "def add_one(x):\n    return x + 1\n\ndef unrelated(y):\n    return y * 2\n"
    mod_bad = "def add_one(x):\n    return x + 2\n\ndef unrelated(y):\n    return y * 2\n"
    test_src = (
        "def test_add():\n    assert add_one(4) == 5\n\n"
        "def test_other():\n    assert unrelated(3) == 6\n"
    )
    t0 = time.perf_counter()
    v_ok = core.futamura.verify_candidate_cow(mod_ok, test_src, changed_symbols=["add_one"])
    v_bad = core.futamura.verify_candidate_cow(mod_bad, test_src, changed_symbols=["add_one"])
    dt_ms = (time.perf_counter() - t0) * 1000.0
    assert v_ok.get("ok") is True or v_ok.get("passed") is True
    assert not (v_bad.get("ok") is True and v_bad.get("passed", True) is True)
    assert "test_add" in v_ok["selected_tests"]
    assert dt_ms < 500.0
