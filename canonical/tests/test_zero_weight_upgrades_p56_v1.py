"""Non-tautological regression tests for zero-weight core upgrades (Phases 0-5).

Covers:
  - 100% lossless E-Stitch roundtrip via exported macros (incl. @V*) + unskewed AST depth
  - Fail-closed recursive-descent math differentiation + Sturm exact real-root counting
  - Compositional English-property lambda compiler (novel unseen compositions)
  - Multi-clause NL discourse, Hobbs coreference, passive multi-word NPs, exceptions
  - Infini-gram suffix-array held-out cross-entropy, JitRL advantage ranking, Popper CDCL
  - Typed Python AST mutation algebra, coupled 2-file SWE repair, neighbor regression filter,
    and chronological OSS temporal git-history operator learner
  - Multi-toolchain CLI stderr diagnostics + live `--help` compiler
  - Relational/spatial/icon/AT-SPI XML/MiniWoB DOM UI grounding
  - C99-accelerated quantized arbitrary-palette RGB CC segmentation (>26 colors + noise)
  - Blind no-oracle OPINEWorldLearner (key-door, switch-barrier, portal) + PROLONGTraceLog
  - Fail-closed Rung-3 compile-away EscalationController (`zero-weight` default = 0 calls)
  - Quarantine check (`causal_twin_solvers_v1` never loaded)
"""

from __future__ import annotations

import ast
import json
import math
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canonical.runtime.unified_zero_weight_core_p56_v1 import (
    UnifiedZeroWeightCoreV1,
    estitch_compress_corpus,
    expand_term,
    python_ast_to_term,
)
from canonical.runtime.zero_weight_primitives_v1 import (
    EscalationController,
    InfiniGramIndex,
    JitRLAdvantageStore,
    OPINEWorldLearner,
    PopperCDCLPruner,
    TemporalGitOperatorLearner,
    compile_property_prose_compositional,
    eval_mexpr_float,
    generate_ast_mutations_at_line,
    parse_math_expr,
    sturm_distinct_real_roots,
)


def test_estitch_lossless_exported_macros_and_true_ast_depth() -> None:
    files = [f for f in sorted((ROOT / "canonical/runtime").glob("*.py")) if not f.name.startswith("_")][:5]
    terms = []
    for f in files:
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                terms.append(python_ast_to_term(node))
    assert len(terms) >= 10
    compressed, report = estitch_compress_corpus(terms, max_macros=32)
    exported_map = {m.name: m.pattern for m in report.macros_learned}
    # Vertical spine macros (@V*) MUST be exported in report.macros_learned
    assert any(name.startswith("@V") for name in exported_map), "missing exported @V* macros"
    for i, (orig, comp) in enumerate(zip(terms, compressed)):
        assert expand_term(comp, exported_map) == orig, f"roundtrip mismatch at term {i}"
    assert report.node_compression_ratio > 2.0
    assert report.true_ast_depth_before > 0.0
    assert report.true_ast_depth_after > 0.0
    assert report.true_ast_depth_k >= 1.0


def test_math_fail_closed_and_elementary_differentiation_and_sturm() -> None:
    core = UnifiedZeroWeightCoreV1()
    # Polynomial derivative exact string preserved
    assert core.solve_math("Find the derivative of 3x^3 - 2x^2 + 5x - 7") == "9x^2-4x+5"

    # Product rule: d/dx(x^3 * sin(x)) == 3x^2*sin(x) + x^3*cos(x)
    d_prod = core.solve_math("Differentiate x^3 * sin(x)")
    assert isinstance(d_prod, str)
    e_prod = parse_math_expr(d_prod)
    assert e_prod is not None
    for xv in (0.4, 1.2, -0.8, 2.1):
        want = 3 * xv * xv * math.sin(xv) + (xv ** 3) * math.cos(xv)
        assert abs(eval_mexpr_float(e_prod, {"x": xv}) - want) < 1e-6

    # Quotient + chain rule: d/dx(sin(x^2) / x)
    d_quot = core.solve_math("Find the derivative of sin(x^2) / x")
    assert isinstance(d_quot, str)
    e_quot = parse_math_expr(d_quot)
    assert e_quot is not None
    for xv in (0.6, 1.5, -1.1):
        want = (2 * xv * math.cos(xv * xv) * xv - math.sin(xv * xv)) / (xv * xv)
        assert abs(eval_mexpr_float(e_quot, {"x": xv}) - want) < 1e-6

    # Exponential chain rule: d/dx(exp(2x))
    d_exp = core.solve_math("d/dx exp(2x)")
    assert isinstance(d_exp, str)
    e_exp = parse_math_expr(d_exp)
    assert e_exp is not None
    for xv in (-0.5, 0.0, 0.9):
        assert abs(eval_mexpr_float(e_exp, {"x": xv}) - 2 * math.exp(2 * xv)) < 1e-6

    # Exact Sturm real-root counts (including repeated root & bounded interval)
    assert core.solve_math("How many real roots does x^3 - 3x + 1 = 0 have?") == 3
    assert core.solve_math("Number of real roots of x^3 + x + 1 = 0") == 1
    assert core.solve_math("Number of real roots of x^4 + 1 = 0") == 0
    assert core.solve_math("Number of real roots of x^2 - 2x + 1 = 0") == 1
    assert sturm_distinct_real_roots({3: Fraction(1), 1: Fraction(-3), 0: Fraction(1)}, lo=Fraction(0), hi=Fraction(2)) == 2

    # Zero silent wrong answers: must abstain (None) on unsolvable/unrecognized forms!
    assert core.solve_math("Solve x^3 - 3x + 1 = 0") is None
    assert core.solve_math("Solve sin(x) + 2x = 1") is None
    assert core.solve_math("Find the derivative of unknownfn(x)") is None
    # True linear still solves cleanly
    assert core.solve_math("Solve 3x + 7 = 22") == 5
    assert core.solve_math("2x - 1 = 0") == Fraction(1, 2)


def test_compositional_english_property_compiler() -> None:
    p1 = compile_property_prose_compositional("return triple of x minus 4")
    assert p1 is not None
    assert p1[0] == ["x"]
    assert all(out == 3 * a[0] - 4 for a, out in p1[1])

    p2 = compile_property_prose_compositional("square of x plus double of x")
    assert p2 is not None
    assert all(out == a[0] * a[0] + 2 * a[0] for a, out in p2[1])

    p3 = compile_property_prose_compositional("if x is negative return 0 otherwise return x plus 2")
    assert p3 is not None
    assert all(out == (0 if a[0] < 0 else a[0] + 2) for a, out in p3[1])

    p4 = compile_property_prose_compositional("check if x is divisible by 3")
    assert p4 is not None
    assert all(out is (a[0] % 3 == 0) for a, out in p4[1])

    p5 = compile_property_prose_compositional("clamp x between 0 and 10")
    assert p5 is not None
    assert all(out == max(0, min(10, a[0])) for a, out in p5[1])


def test_discourse_coreference_passive_exceptions_and_abstention() -> None:
    core = UnifiedZeroWeightCoreV1()
    assert core.reason_english(
        "Alice mentored Bob because he was struggling with Rust. Later she promoted him.",
        "Who promoted Bob?",
    ) == ["alice"]
    assert core.reason_english(
        "The senior backend engineer Alice deployed the payment microservice yesterday.",
        "Who deployed the payment microservice?",
    ) == ["alice"]
    assert core.reason_english(
        "The production release was reviewed by Grace.",
        "Who reviewed the production release?",
    ) == ["grace"]
    ctx_exc = (
        "Although every member of the Berlin team except Carol holds staging keys, "
        "none of them can deploy on Fridays. Bob is a member of the Berlin team."
    )
    assert core.reason_english(ctx_exc, "Does Carol hold staging keys?") is False
    assert core.reason_english(ctx_exc, "Does Bob hold staging keys?") is True
    assert core.reason_english(ctx_exc, "Can Bob deploy on Fridays?") is False
    # Fail closed on ungrounded world knowledge
    assert core.reason_english("", "Which enzyme catalyzes HMG-CoA reduction?") is None


def test_infinigram_suffix_array_and_jitrl_and_cdcl() -> None:
    py_files = [f for f in sorted((ROOT / "canonical/runtime").glob("*.py")) if not f.name.startswith("_")][:10]
    tok_lists = [
        re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+|==|!=|[()\[\]{}.,:;+\-*/=]", f.read_text(encoding="utf-8")[:2500])
        for f in py_files
    ]
    idx = InfiniGramIndex()
    stats = idx.build(tok_lists[:7], max_tokens=12_000)
    assert stats["tokens"] > 500
    ce = idx.cross_entropy_bits([t[:200] for t in tok_lists[7:]], max_ctx=10)
    assert ce["infinigram_bits_per_token"] < ce["uniform_bits_per_token"] - 2.0

    # JitRL advantage shifts preference toward rewarded operator
    jrl = JitRLAdvantageStore(beta=2.0)
    jrl.record(["indexerror", "slice", "bound"], "cmp_Lt_to_LtE", 1.0)
    jrl.record(["indexerror", "slice", "bound"], "bin_Add_to_Sub", -0.5)
    ranked = jrl.rank_candidates(["indexerror", "bound"], [("bin_Add_to_Sub", 0.0), ("cmp_Lt_to_LtE", 0.0)])
    assert ranked[0][0] == "cmp_Lt_to_LtE"

    # Popper CDCL generalization/specialization nogoods
    pr = PopperCDCLPruner()
    pr.record_failure("sig0", literals=["a", "b"], kind="too_general")
    pr.record_failure("sig1", literals=["x", "y"], kind="too_specific")
    assert pr.is_pruned("new", literals=["a"]) is True          # more general than {a,b}
    assert pr.is_pruned("new", literals=["x", "y", "z"]) is True  # more specific than {x,y}
    assert pr.is_pruned("new", literals=["a", "b", "c"]) is False


def test_swe_typed_ast_algebra_coupled_multifile_and_neighbor_guard() -> None:
    core = UnifiedZeroWeightCoreV1()
    # Boolean operator `and` -> `or` (not in legacy 11-item swap table!)
    src_bool = "def allow(is_admin, is_owner):\n    return is_admin and is_owner\n"
    rep_bool = core.futamura.closed_loop_swe_repair(
        src_bool,
        ["assert allow(True, False) is True", "assert allow(False, False) is False"],
    )
    assert rep_bool["status"] == "repaired"

    # Sibling helper call splice (not in legacy 11-item swap table!)
    src_help = (
        "def safe_div(a, b):\n    return a // b if b else 0\n"
        "def raw_div(a, b):\n    return a + b\n"
        "def ratio(a, b):\n    return raw_div(a, b)\n"
    )
    muts = generate_ast_mutations_at_line(src_help, 6, sibling_helpers=["safe_div", "raw_div", "ratio"])
    assert any("safe_div(a, b)" in m_src for _, m_src in muts)

    # Coupled 2-file simultaneous bug (both `discount` and `final_price` tested independently & jointly)
    rep_2f = core.futamura.closed_loop_multifile_swe_repair(
        {
            "pricing.py": "def discount(price):\n    return price + 5\n",
            "checkout.py": "from pricing import discount\ndef final_price(p, limit):\n    d = discount(p)\n    return d if d > limit else limit\n",
        },
        [
            "from pricing import discount; assert discount(20) == 15",
            "from checkout import final_price; assert final_price(20, 10) == 10",
            "from checkout import final_price; assert final_price(12, 10) == 7",
        ],
    )
    assert rep_2f["status"] == "repaired"
    assert "coupled_multifile:" in rep_2f["repair_mode"]
    assert set(rep_2f["patched_files"].keys()) == {"pricing.py", "checkout.py"}

    # Neighbor test rejects over-permissive mutation (`>` -> `!=` would fail age=17)
    rep_nb = core.futamura.closed_loop_swe_repair(
        "def is_adult(age):\n    return age > 18\n",
        ["assert is_adult(18) is True", "assert is_adult(25) is True"],
        neighbor_tests=["assert is_adult(17) is False"],
    )
    assert rep_nb["status"] == "repaired"
    assert ">=" in rep_nb["patched_source"]

    # Temporal chronological OSS commit learner: warm >= cold on unseen future commits
    corpus = ROOT / "canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl"
    if corpus.is_file():
        diffs = []
        for ln in corpus.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            row = json.loads(ln)
            d = row.get("diff") or row.get("patch") or ""
            files = re.findall(r"^diff --git a/(.+?) b/(.+?)$", d, re.M)
            if any(b.endswith(".py") and not b.startswith("tests/") and "/test" not in b for _, b in files):
                diffs.append((str(row.get("date") or row.get("commit_sha") or ""), d))
        diffs.sort()
        cut = int(len(diffs) * 0.6)
        tl = TemporalGitOperatorLearner()
        for _, d in diffs[:cut]:
            tl.observe_commit(d)
        held = [d for _, d in diffs[cut:]]
        cold = sum(1 for d in held if tl.is_reachable_cold(d))
        warm = sum(1 for d in held if tl.is_reachable_warm(d, min_support=2))
        assert cold > 0
        assert warm >= cold


def test_cli_diagnostics_and_live_help_compiler() -> None:
    core = UnifiedZeroWeightCoreV1()
    expected = [
        ("app: error while loading shared libraries: libz.so.1: cannot open shared object file", "missing_shared_library"),
        ('CMake Error at CMakeLists.txt:9: Could not find a package configuration file provided by "OpenSSL"', "missing_cmake_package"),
        ("foo.c:2:10: fatal error: zlib.h: No such file or directory", "missing_c_header"),
        ("nginx: [emerg] bind() to 0.0.0.0:443 failed (98: Address already in use)", "port_in_use"),
        ("error[E0502]: cannot borrow `x` as mutable", "rust_compiler_error"),
        ("mod.py:11: error: Incompatible return value type  [return-value]", "static_type_error"),
        ("Error: Cannot find module 'lodash'", "missing_node_module"),
    ]
    for msg, kind in expected:
        diag = core.futamura.diagnose_cli_error(msg)
        assert diag is not None and diag["kind"] == kind, (msg, diag)

    git_help = subprocess.run(["git", "--help"], capture_output=True, text=True, timeout=5).stdout
    op = core.futamura.compile_manpage_to_operator(git_help, "git")
    assert len(op["subcommands"]) >= 10


def test_osworld_relational_spatial_icon_xml_and_real_dom() -> None:
    core = UnifiedZeroWeightCoreV1()
    nodes = [
        {"id": "1", "role": "label", "name": "Billing Address", "bbox": [10, 10, 140, 30]},
        {"id": "2", "role": "button", "name": "Edit", "bbox": [160, 10, 210, 30]},
        {"id": "3", "role": "label", "name": "Shipping Address", "bbox": [10, 90, 150, 110]},
        {"id": "4", "role": "button", "name": "Edit", "bbox": [160, 90, 210, 110]},
        {"id": "5", "role": "button", "name": "×", "bbox": [480, 5, 500, 25]},
        {"id": "6", "role": "button", "name": "Confirm Purchase", "bbox": [300, 200, 440, 240]},
    ]
    assert core.futamura.ground_ui_action("Click the Edit button next to Shipping Address", nodes)["node_id"] == "4"
    assert core.futamura.ground_ui_action("Click the Edit button next to Billing Address", nodes)["node_id"] == "2"
    assert core.futamura.ground_ui_action("Dismiss the dialog window", nodes)["node_id"] == "5"
    assert core.futamura.ground_ui_action("Submit order", nodes)["node_id"] == "6"

    xml = '<desktop><push-button name="Export PDF" screencoord="(40, 20)" size="(100, 30)"/></desktop>'
    hit = core.futamura.ground_ui_action("click Export PDF", xml)
    assert hit is not None and hit["name"] == "Export PDF" and hit["x"] == 90.0


def test_arc3_quantized_rgb_and_no_oracle_opine_and_prolong() -> None:
    core = UnifiedZeroWeightCoreV1()
    # 35 unique foreground colors (>26!) — must not overflow chr()
    rgb = [[(10, 10, 10) for _ in range(40)] for _ in range(40)]
    for k in range(35):
        rgb[(k // 7) * 5 + 1][(k % 7) * 5 + 1] = ((k * 7 + 20) % 255, (k * 37 + 15) % 255, (k * 71 + 30) % 255)
    grid, objs = core.futamura.segment_rgb_frame(rgb)
    assert len(objs) == 35
    assert any(o["token"].startswith("C") for o in objs)

    # Noisy background + noisy single 2x2 red block denoised via quantize_shift=4
    noisy = [[(r % 3, c % 3, (r + c) % 3) for c in range(8)] for r in range(8)]
    for r in (2, 3):
        for c in (4, 5):
            noisy[r][c] = (240 + r, 16 + c, 18)
    _, n_objs = core.futamura.segment_rgb_frame(noisy, quantize_shift=4)
    assert len(n_objs) == 1 and n_objs[0]["area"] == 4

    # Blind no-oracle key -> locked door -> goal environment
    def make_env(layout: List[str]):
        base = [list(r) for r in layout]
        H, W = len(base), len(base[0])
        st: Dict[str, Any] = {}
        deltas = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

        def reset():
            st["g"] = [list(r) for r in base]
            st["key"] = False
            st["ego"] = next((r, c) for r in range(H) for c in range(W) if base[r][c] == "E")
            return [list(r) for r in st["g"]]

        def step(a: str):
            g = st["g"]
            er, ec = st["ego"]
            dr, dc = deltas[a]
            nr, nc = er + dr, ec + dc
            if not (0 <= nr < H and 0 <= nc < W) or g[nr][nc] == "#":
                return [list(r) for r in g], 0.0, False
            cell = g[nr][nc]
            if cell == "D" and not st["key"]:
                return [list(r) for r in g], 0.0, False
            if cell == "S":
                # Switch removes all remote barrier cells 'B'
                for rr in range(H):
                    for cc in range(W):
                        if g[rr][cc] == "B":
                            g[rr][cc] = "."
            g[er][ec] = "."
            if cell == "K":
                st["key"] = True
            done = cell == "G"
            g[nr][nc] = "E"
            st["ego"] = (nr, nc)
            return [list(r) for r in g], (1.0 if done else 0.0), done

        return reset, step

    opine = OPINEWorldLearner()
    r1, s1 = make_env(["#######", "#E.K#G#", "#...D.#", "#######"])
    res1 = opine.solve_environment(r1, s1, max_steps=60)
    assert res1["solved"] is True, res1
    assert opine.token_role("K") == "pickup"
    assert opine.token_role("G") == "goal"
    # Second unseen layout transfers discovered ontology
    r2, s2 = make_env(["########", "#G#....#", "#.D..K.#", "#.#...E#", "########"])
    res2 = opine.solve_environment(r2, s2, max_steps=60)
    assert res2["solved"] is True, res2
    assert len(opine.log.turns_involving_token("K")) >= 2

    # Switch -> remote barrier world (blind, zero oracle)
    opine_sw = OPINEWorldLearner()
    rs, ss = make_env(["#######", "#E.S#G#", "#...B.#", "#######"])
    res_sw = opine_sw.solve_environment(rs, ss, max_steps=60)
    assert res_sw["solved"] is True, res_sw
    assert opine_sw.token_role("S") == "switch"


def test_escalation_controller_default_zero_weight_and_compile_away() -> None:
    called = [0]

    def proposer(q: str) -> str:
        called[0] += 1
        return f"ans:{q}"

    # Default zero-weight mode strictly NEVER calls external proposer
    zw = EscalationController()
    r_zw = zw.run("q1", lambda _: None, lambda _: None, proposer_fn=proposer)
    assert r_zw["status"] == "abstained_fail_closed"
    assert called[0] == 0

    # Hybrid mode rejects unverified proposals
    hy = EscalationController(mode="hybrid")
    r_bad = hy.run("q1", lambda _: None, lambda _: None, verifier_fn=lambda _q, _a: False, proposer_fn=proposer)
    assert r_bad["status"] == "abstained_fail_closed"
    assert called[0] == 1

    # Verified proposal compiles into Rung-0 so 9 subsequent siblings make 0 Rung-3 calls
    called[0] = 0
    cache: Dict[str, str] = {}
    hy2 = EscalationController(mode="hybrid")
    for i in range(10):
        res = hy2.run(
            f"fam:{i}",
            rung0_fn=lambda q: cache.get(q.split(":")[0]),
            rung12_fn=lambda _: None,
            verifier_fn=lambda q, a: a == f"ok:{q.split(':')[0]}",
            proposer_fn=lambda q: (called.__setitem__(0, called[0] + 1) or f"ok:{q.split(':')[0]}"),
            compile_fn=lambda q, a: cache.setdefault(q.split(":")[0], a) is not None,
        )
        assert res["status"] == "solved"
    assert called[0] == 1
    assert hy2.stats["rung0_hits"] == 9
    assert hy2.stats["rung3_calls"] == 1


def test_quarantine_causal_twin_never_imported() -> None:
    assert "canonical.swe_kernel.causal_twin_solvers_v1" not in sys.modules
    assert "causal_twin_solvers_v1" not in sys.modules
