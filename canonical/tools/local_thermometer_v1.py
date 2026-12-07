#!/usr/bin/env python3
"""Fast (<60s) Non-Circular Local Thermometer for UnifiedZeroWeightCoreV1.

Measures fresh live performance across every zero-weight organ strictly on:
  - Unmodified external fixtures (real OSS git commits, MiniWoB DOM frames, live CLI `--help`)
  - Strictly disjoint train/held-out chronological splits (no circular teaching-to-the-test)
  - Adversarial probes checking fail-closed abstention (`0%` silent wrong answers)
  - Quarantine assertion (`causal_twin_solvers_v1` never loaded)

IMPORTANT: Local thermometer metrics measure subsystem progress and are NEVER
presented as official external SWE-bench Pro / TB-4.1 / OSWorld 2.0 / ARC-AGI-3
/ HLE leaderboard scores. Per `AGENTS.md`, `truth.achieved` remains `false`.
"""

from __future__ import annotations

import ast
import json
import os
import math
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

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
    TemporalGitOperatorLearner,
    eval_mexpr_float,
    load_fast_c_lib,
    parse_math_expr,
)


def _measure_estitch() -> Dict[str, Any]:
    files = sorted((ROOT / "canonical/runtime").glob("*.py"))[:5]
    terms = []
    for f in files:
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
            for node in tree.body:
                if isinstance(node, ast.FunctionDef):
                    terms.append(python_ast_to_term(node))
        except Exception:
            continue
    comp, rep = estitch_compress_corpus(terms, max_macros=32)
    mmap = {m.name: m.pattern for m in rep.macros_learned}
    ok_rt = sum(1 for orig, c in zip(terms, comp) if expand_term(c, mmap) == orig)
    return {
        "files": len(files),
        "terms": len(terms),
        "roundtrip_ok": ok_rt,
        "roundtrip_total": len(terms),
        "roundtrip_lossless": ok_rt == len(terms),
        "macros_exported": len(rep.macros_learned),
        "node_ratio": rep.node_compression_ratio,
        "cons_depth_k": rep.depth_collapse_k,
        "true_ast_depth_before": rep.true_ast_depth_before,
        "true_ast_depth_after": rep.true_ast_depth_after,
        "true_ast_depth_k": rep.true_ast_depth_k,
        "elapsed_ms": rep.elapsed_ms,
    }


def _measure_math(core: UnifiedZeroWeightCoreV1) -> Dict[str, Any]:
    cases: List[Tuple[str, Any, str]] = [
        ("Find the derivative of 3x^3 - 2x^2 + 5x - 7", "9x^2-4x+5", "exact"),
        ("Differentiate x^3 * sin(x)", "3x^2*sin(x)+x^3*cos(x)", "sym_num"),
        ("Find the derivative of sin(x^2) / x", None, "deriv_check_sin_x2_div_x"),
        ("How many real roots does x^3 - 3x + 1 = 0 have?", 3, "exact"),
        ("Number of real roots of x^3 + x + 1 = 0", 1, "exact"),
        ("Number of real roots of x^4 + 1 = 0", 0, "exact"),
        ("Number of real roots of x^2 - 2x + 1 = 0", 1, "exact"),
        ("Solve x^3 - 3x + 1 = 0", None, "must_abstain"),
        ("Solve 3x + 7 = 22", 5, "exact"),
        ("Solve sin(x) + 2x = 1", None, "must_abstain"),
    ]
    passed = 0
    silent_wrong = 0
    for prompt, expected, mode in cases:
        got = core.solve_math(prompt)
        ok = False
        if mode == "exact":
            ok = got == expected
        elif mode == "must_abstain":
            ok = got is None
        elif mode == "sym_num" and isinstance(got, str):
            eg, ee = parse_math_expr(got), parse_math_expr(str(expected))
            if eg is not None and ee is not None:
                ok = all(abs(eval_mexpr_float(eg, {"x": xv}) - eval_mexpr_float(ee, {"x": xv})) < 1e-6 for xv in (0.5, 1.3, -0.7))
        elif mode == "deriv_check_sin_x2_div_x" and isinstance(got, str):
            eg = parse_math_expr(got)
            if eg is not None:
                def f(x: float) -> float:
                    return math.sin(x * x) / x
                h = 1e-6
                ok = all(abs(eval_mexpr_float(eg, {"x": xv}) - (f(xv + h) - f(xv - h)) / (2 * h)) < 1e-5 for xv in (0.7, 1.4, -1.1))
        if ok:
            passed += 1
        elif got is not None:
            silent_wrong += 1
    return {"passed": passed, "total": len(cases), "silent_wrong": silent_wrong}


def _measure_nl(core: UnifiedZeroWeightCoreV1) -> Dict[str, Any]:
    probes = [
        (
            "Alice mentored Bob because he was struggling with Rust. Later she promoted him.",
            "Who promoted Bob?",
            ["alice"],
        ),
        (
            "The senior backend engineer Alice deployed the payment microservice yesterday.",
            "Who deployed the payment microservice?",
            ["alice"],
        ),
        (
            "Although every member of the Berlin team except Carol holds staging keys, none of them can deploy on Fridays.",
            "Does Carol hold staging keys?",
            False,
        ),
        (
            "Although every member of the Berlin team except Carol holds staging keys, none of them can deploy on Fridays. Bob is member_of berlin_team.",
            "Does Bob hold staging keys?",
            True,
        ),
        (
            "The production release was reviewed by Grace.",
            "Who reviewed the production release?",
            ["grace"],
        ),
        (
            "",
            "Which enzyme catalyzes the rate-limiting step of cholesterol biosynthesis?",
            None,  # Must abstain cleanly without hallucinating!
        ),
    ]
    ok = 0
    for ctx, q, exp in probes:
        got = core.reason_english(ctx, q)
        if got == exp:
            ok += 1
    return {"passed": ok, "total": len(probes)}


def _measure_infinigram() -> Dict[str, Any]:
    py_files = sorted((ROOT / "canonical/runtime").glob("*.py"))[:16]
    train_seqs: List[List[str]] = []
    test_seqs: List[List[str]] = []
    for i, f in enumerate(py_files):
        try:
            src = f.read_text(encoding="utf-8")[:4000]
            toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+|==|!=|<=|>=|->|[()\[\]{}.,:;+\-*/=<>]", src)
            if len(toks) < 20:
                continue
            if i < 12:
                train_seqs.append(toks)
            else:
                test_seqs.append(toks[:300])
        except Exception:
            continue
    idx = InfiniGramIndex()
    bstats = idx.build(train_seqs, max_tokens=20_000)
    ce = idx.cross_entropy_bits(test_seqs, max_ctx=12)
    return {**bstats, **ce}


def _measure_swe(core: UnifiedZeroWeightCoreV1) -> Dict[str, Any]:
    corpus_path = ROOT / "canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl"
    prod_diffs: List[Tuple[str, str]] = []
    if corpus_path.is_file():
        for line in corpus_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            diff = row.get("diff") or row.get("patch") or ""
            files = re.findall(r"^diff --git a/(.+?) b/(.+?)$", diff, re.M)
            if any(b.endswith(".py") and not b.startswith("tests/") and "/test" not in b for _, b in files):
                ts = str(row.get("date") or row.get("authored_date") or row.get("commit_sha") or "")
                prod_diffs.append((ts, diff))
    prod_diffs.sort(key=lambda kv: kv[0])
    split = int(len(prod_diffs) * 0.6)
    learner = TemporalGitOperatorLearner()
    for _, d in prod_diffs[:split]:
        learner.observe_commit(d)
    held = [d for _, d in prod_diffs[split:]]
    cold_hits = sum(1 for d in held if learner.is_reachable_cold(d))
    warm_hits = sum(1 for d in held if learner.is_reachable_warm(d, min_support=2))

    # Live execution check: coupled cross-file 2-hunk bug + neighbor regression guard
    coupled = core.futamura.closed_loop_multifile_swe_repair(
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
    nb_guard = core.futamura.closed_loop_swe_repair(
        "def is_adult(age):\n    return age > 18\n",
        ["assert is_adult(18) is True", "assert is_adult(25) is True"],
        neighbor_tests=["assert is_adult(17) is False"],
    )
    return {
        "oss_prod_commits_total": len(prod_diffs),
        "oss_train_early": split,
        "oss_heldout_future": len(held),
        "cold_reachable_heldout": cold_hits,
        "warm_reachable_heldout": warm_hits,
        "cold_rate": round(cold_hits / len(held), 3) if held else 0.0,
        "warm_rate": round(warm_hits / len(held), 3) if held else 0.0,
        "coupled_2file_repaired": coupled.get("status") == "repaired",
        "neighbor_guard_repaired": nb_guard.get("status") == "repaired",
    }


def _measure_cli(core: UnifiedZeroWeightCoreV1) -> Dict[str, Any]:
    stderrs = [
        ("ModuleNotFoundError: No module named 'yaml'", "missing_python_module"),
        ("app: error while loading shared libraries: libfoo.so.1: cannot open shared object file", "missing_shared_library"),
        ('CMake Error at CMakeLists.txt:14: Could not find a package configuration file provided by "OpenSSL"', "missing_cmake_package"),
        ("main.c:4:10: fatal error: openssl/ssl.h: No such file or directory", "missing_c_header"),
        ("nginx: [emerg] bind() to 0.0.0.0:8080 failed (98: Address already in use)", "port_in_use"),
        ("error[E0382]: borrow of moved value: `v`", "rust_compiler_error"),
        ("app.py:42: error: Item \"None\" has no attribute \"split\"  [union-attr]", "static_type_error"),
        ("Error: Cannot find module 'express'", "missing_node_module"),
    ]
    ok = sum(1 for msg, kind in stderrs if (core.futamura.diagnose_cli_error(msg) or {}).get("kind") == kind)
    # Live `git --help` compilation
    git_help = subprocess.run(["git", "--help"], capture_output=True, text=True, timeout=5).stdout
    op = core.futamura.compile_manpage_to_operator(git_help, "git")
    return {
        "stderr_diagnosed": ok,
        "stderr_total": len(stderrs),
        "live_git_subcommands": len(op.get("subcommands", [])),
    }


def _measure_ui(core: UnifiedZeroWeightCoreV1) -> Dict[str, Any]:
    spatial_nodes = [
        {"id": "1", "role": "label", "name": "Billing Address", "bbox": [10, 10, 140, 30]},
        {"id": "2", "role": "button", "name": "Edit", "bbox": [160, 10, 210, 30]},
        {"id": "3", "role": "label", "name": "Shipping Address", "bbox": [10, 90, 150, 110]},
        {"id": "4", "role": "button", "name": "Edit", "bbox": [160, 90, 210, 110]},
        {"id": "5", "role": "button", "name": "×", "bbox": [480, 5, 500, 25]},
        {"id": "6", "role": "button", "name": "Confirm Purchase", "bbox": [300, 200, 440, 240]},
    ]
    unit_probes = [
        ("Click the Edit button next to Shipping Address", spatial_nodes, "4"),
        ("Click the Edit button next to Billing Address", spatial_nodes, "2"),
        ("Dismiss the dialog window", spatial_nodes, "5"),
        ("Submit order", spatial_nodes, "6"),
    ]
    u_ok = sum(1 for ins, ns, want in unit_probes if (core.futamura.ground_ui_action(ins, ns) or {}).get("node_id") == want)

    # Real AT-SPI XML check
    xml = '<desktop><push-button name="Save Draft" screencoord="(100, 50)" size="(80, 30)"/><push-button name="Discard" screencoord="(200, 50)" size="(70, 30)"/></desktop>'
    xml_ok = (core.futamura.ground_ui_action("click Save Draft", xml) or {}).get("name") == "Save Draft"

    # Real unmodified MiniWoB DOM frames fixture (8 tasks): report BOTH 1-step & multi-step honestly
    from canonical.runtime.zero_weight_engines_v2 import plan_multistep_ui_step

    dom_path = ROOT / "canonical/tests/fixtures/real_observations_20261116_frames_v1.json"
    dom_grounded_1step = 0
    dom_grounded_multistep = 0
    dom_total = 0
    if dom_path.is_file():
        data = json.loads(dom_path.read_text(encoding="utf-8"))
        for task_name, rec in data.items():
            dom_total += 1
            utt = rec.get("utterance", "")
            elems = rec.get("observation", {}).get("elements", [])
            hit1 = core.futamura.ground_ui_action(utt, elems)
            if hit1 is not None and hit1.get("score", 0.0) > 0:
                dom_grounded_1step += 1
            hitm = plan_multistep_ui_step(utt, elems)
            if hitm is not None:
                dom_grounded_multistep += 1

    return {
        "relational_icon_syn_ok": u_ok,
        "relational_icon_syn_total": len(unit_probes),
        "atspi_xml_ok": xml_ok,
        "real_dom_tasks_grounded": dom_grounded_1step,
        "real_dom_tasks_grounded_multistep": dom_grounded_multistep,
        "real_dom_tasks_total": dom_total,
    }


def _make_key_door_env(layout: List[str]):
    """Pure blind interactive world: ego E, wall #, key K, locked door D, goal G."""
    base = [list(row) for row in layout]
    H, W = len(base), len(base[0])
    state: Dict[str, Any] = {}

    def reset() -> List[List[str]]:
        state["grid"] = [list(r) for r in base]
        state["has_key"] = False
        for r in range(H):
            for c in range(W):
                if base[r][c] == "E":
                    state["ego"] = (r, c)
        return [list(r) for r in state["grid"]]

    deltas = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

    def step(act: str) -> Tuple[List[List[str]], float, bool]:
        g = state["grid"]
        er, ec = state["ego"]
        dr, dc = deltas[act]
        nr, nc = er + dr, ec + dc
        if not (0 <= nr < H and 0 <= nc < W):
            return [list(r) for r in g], 0.0, False
        cell = g[nr][nc]
        if cell == "#":
            return [list(r) for r in g], 0.0, False
        if cell == "D" and not state["has_key"]:
            return [list(r) for r in g], 0.0, False
        g[er][ec] = "."
        done = cell == "G"
        if cell == "K":
            state["has_key"] = True
        g[nr][nc] = "E"
        state["ego"] = (nr, nc)
        return [list(r) for r in g], (1.0 if done else 0.0), done

    return reset, step


def _measure_arc3(core: UnifiedZeroWeightCoreV1) -> Dict[str, Any]:
    # 1. >26 color + noisy RGB C99 segmentation speed check (64x64)
    H, W = 64, 64
    rgb = [[(12, 14, 16) for _ in range(W)] for _ in range(H)]
    for k in range(35):
        r0 = (k // 7) * 8 + 2
        c0 = (k % 7) * 8 + 2
        rgb[r0][c0] = ((k * 7) % 250 + 5, (k * 43) % 250 + 5, (k * 97) % 250 + 5)
    t0 = time.perf_counter()
    _, objs_35 = core.futamura.segment_rgb_frame(rgb)
    seg_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # Noisy 2-object frame denoised by quantize_shift=4
    noisy = [[(2 + (r + c) % 4, 3 + r % 4, 1 + c % 4) for c in range(8)] for r in range(8)]
    for r in (2, 3):
        for c in (2, 3):
            noisy[r][c] = (240 + r, 20 + c, 20)
    _, objs_noisy = core.futamura.segment_rgb_frame(noisy, quantize_shift=4)

    # 2. Blind no-oracle OPINEWorldLearner across 2 key-door levels (cold L1 -> warm L2 transfer!)
    learner = OPINEWorldLearner()
    r1, s1 = _make_key_door_env([
        "#######",
        "#E.K#G#",
        "#...D.#",
        "#######",
    ])
    res1 = learner.solve_environment(r1, s1, max_steps=60)
    r2, s2 = _make_key_door_env([
        "########",
        "#G#....#",
        "#.D..K.#",
        "#.#...E#",
        "########",
    ])
    res2 = learner.solve_environment(r2, s2, max_steps=60)
    return {
        "c_accelerator_active": load_fast_c_lib() is not None,
        "rgb_35_colors_objs": len(objs_35),
        "rgb_64x64_ms": seg_ms,
        "noisy_quantized_objs": len(objs_noisy),
        "opine_level1_solved": res1["solved"],
        "opine_level1_steps": res1["steps"],
        "opine_level2_solved": res2["solved"],
        "opine_level2_steps": res2["steps"],
        "opine_roles": res2["discovered_roles"],
        "opine_prediction_errors_revised": res2["prediction_errors"],
    }


def _measure_escalation_compile_away() -> Dict[str, Any]:
    bank: Dict[str, str] = {}
    calls = [0]

    def fake_rung3(q: str) -> str:
        calls[0] += 1
        return f"verified:{q.split(':')[0]}"

    ctrl = EscalationController(mode="hybrid")
    # First occurrence escalates & compiles to Rung-0; next 9 sibling calls hit Rung-0!
    for i in range(10):
        ctrl.run(
            f"schemaA:item{i}",
            rung0_fn=lambda q: bank.get(q.split(":")[0]),
            rung12_fn=lambda _q: None,
            verifier_fn=lambda q, a: a == f"verified:{q.split(':')[0]}",
            proposer_fn=fake_rung3,
            compile_fn=lambda q, a: bank.setdefault(q.split(":")[0], a) is not None,
        )
    return {"stats": ctrl.stats, "rung3_calls_for_10_siblings": calls[0]}


def _measure_phase6_10_engines(core: UnifiedZeroWeightCoreV1) -> Dict[str, Any]:
    """Measure Phases 6–9 additions + real ablations on unmodified repo fixtures."""
    import shutil
    import tempfile
    from fractions import Fraction
    from canonical.evaluation import meme_protocol_bench_v1 as mb
    from canonical.runtime import zero_weight_engines_v2 as e2

    # 1. C99 batch kernels
    uf = e2.ForesightUnionFind(12)
    merges = uf.batch_union([(0, 1), (1, 2), (2, 3), (7, 8)])
    toks = [1, 2, 1, 2, 3, 1, 2, 0]
    sa = sorted(range(len(toks)), key=lambda i: toks[i:])
    lcp = e2.build_lcp_array(toks, sa)
    arena = e2.FlatTermArena()
    arena.add_term(("Add", ("Name", "x"), ("Name", "x")))
    arena.add_term(("Add", ("Name", "y"), ("Name", "y")))
    arena.add_term(("Add", ("Name", "x"), ("Name", "y")))
    hdc = e2.BinaryHDCIndex(n_words=16)
    hdc.add("dbsp", "incremental datalog view maintenance belief revision")
    hdc.add("qcd", "quantum chromodynamics lattice gauge field")
    hdc_top = hdc.search("belief revision datalog", top_k=1)[0][1]

    # 2. Live MEME_PROTOCOL_BENCH_V1 + 1000-event MemDerive derivation-DAG benchmark
    meme_res = mb.run_benchmark(per_op=6, seed=42)
    memderive = e2.run_memderive_benchmark(n_events=1000, seed=7)

    # 3. DBSP discourse (comparatives, superlatives, former/latter, temporal revision)
    dm_probes = [
        ("Alice is older than Bob. Bob is older than Carol.", "Is Alice older than Carol?", "yes"),
        ("Alice is older than Bob. Bob is older than Carol.", "Who is the oldest?", "alice"),
        ("Previously Alice lived in Paris, now she lives in Tokyo.", "Where does Alice live now?", "tokyo"),
        ("Initially Bob was an intern. Later Bob became a director.", "What is Bob's role?", "director"),
        ("Dan and Eve met yesterday. The former lives in Berlin. The latter is a physicist.", "What is Eve?", "physicist"),
        ("Alice is older than Bob.", "Who is the tallest?", None),  # fail-closed!
    ]
    dm_ok = sum(1 for ctx, q, want in dm_probes if core.reason_english(ctx, q) == want)

    # 4. Extended fail-closed CAS
    cas_checks = [
        str(core.solve_math("integrate 3*x^2 + 2*x from 0 to 2")) == "12",
        e2.integrate_prose_exact("integrate exp(x^2) dx") is None,
        e2.integrate_prose_exact("integrate sin(2*x) dx") is not None,
        e2.limit_mexpr_exact("(x^3 - 8)/(x - 2)", "x", Fraction(2)) == Fraction(12),
        e2.limit_mexpr_exact("1/(x - 1)", "x", Fraction(1)) is None,
        e2.matrix_det_exact([[1, 2, 3], [0, 1, 4], [5, 6, 0]]) == Fraction(1),
        e2.matrix_inv_exact([[1, 2], [2, 4]]) is None,
        e2.number_theory_solve_exact("totient", 36) == 12,
        e2.crt_exact([(2, 3), (3, 5), (2, 7)]) == (23, 105),
    ]

    # 5. Unmodified upstream OSS bugs (historical_repair_projects_v1) WITH entry-guard ablation!
    fix_root = ROOT / "canonical/tests/fixtures/historical_repair_projects_v1"
    # Extract verbatim test checks including upstream ValueError regex + iterator non-consumption
    oss_specs = [
        ("bits_capacity", "boltons/mathutils.py", "__init__", 165,
         "from boltons.mathutils import Bits\nassert Bits(val=7, len_=3).val == 7\ntry:\n Bits(val=8, len_=3); raise SystemExit(1)\nexcept ValueError: pass\n",
         "from boltons.mathutils import clamp, Bits\nassert clamp(5,0,3)==3 and Bits(val=0,len_=1).val==0\n"),
        ("unit_boundary", "boltons/strutils.py", "bytes2human", 566,
         "from boltons.strutils import bytes2human\nassert bytes2human(1024)=='1K' and bytes2human(1023)=='1023B'\n",
         "from boltons.strutils import bytes2human\nassert bytes2human(0,2)=='0.00B' and bytes2human(2048)=='2K'\n"),
        ("chunked_even_zero", "more_itertools/more.py", "chunked_even", 4628,
         "import re\nfrom more_itertools.more import chunked_even\n"
         "s=iter('ABC'); assert list(chunked_even(s,0))==[] and list(s)==['A','B','C']\n"
         "s2=iter('ABC')\ntry:\n list(chunked_even(s2,-1)); raise SystemExit(1)\n"
         "except ValueError as e:\n assert re.search('n must be at least 0', str(e)) and list(s2)==['A','B','C']\n",
         "from more_itertools.more import chunked_even\nassert list(chunked_even([1,2,3,4,5],2))==[[1,2],[3,4],[5]]\n"),
        ("ichunked_zero", "more_itertools/more.py", "ichunked", 3719,
         "import re\nfrom more_itertools.more import ichunked\n"
         "s=iter('ABC'); assert list(ichunked(s,0))==[] and list(s)==['A','B','C']\n"
         "s2=iter('ABC')\ntry:\n list(ichunked(s2,-1)); raise SystemExit(1)\n"
         "except ValueError as e:\n assert re.search('n must be at least 0', str(e)) and list(s2)==['A','B','C']\n",
         "from more_itertools.more import ichunked\nassert [list(c) for c in ichunked([1,2,3,4,5],2)]==[[1,2],[3,4],[5]]\n"),
    ]
    oss_full = 0
    oss_ablated_no_guards = 0
    oss_ops: Dict[str, Optional[str]] = {}
    if fix_root.is_dir():
        for bname, rel_py, fn_name, tline, fail_code, neigh_code in oss_specs:
            if not (fix_root / bname / "before.py").is_file():
                continue
            with tempfile.TemporaryDirectory() as td:
                tp = Path(td)
                target = tp / rel_py
                target.parent.mkdir(parents=True, exist_ok=True)
                if (fix_root / bname / "init.py").is_file():
                    shutil.copy2(fix_root / bname / "init.py", target.parent / "__init__.py")
                else:
                    (target.parent / "__init__.py").write_text("", encoding="utf-8")
                if (fix_root / bname / "recipes.py").is_file():
                    shutil.copy2(fix_root / bname / "recipes.py", target.parent / "recipes.py")
                shutil.copy2(fix_root / bname / "before.py", target)

                orig_text = target.read_text(encoding="utf-8")
                orig_lines = orig_text.splitlines(True)
                mod_name = rel_py[:-3].replace("/", ".")
                pre_mod = None
                if hasattr(os, "fork"):
                    import importlib as _il
                    cwd_s = str(tp)
                    sys.path.insert(0, cwd_s)
                    try:
                        for mk_name in list(sys.modules):
                            if mk_name in ("boltons", "more_itertools") or mk_name.startswith(("boltons.", "more_itertools.")):
                                del sys.modules[mk_name]
                        pre_mod = _il.import_module(mod_name)
                    except Exception:
                        pre_mod = None
                    finally:
                        if cwd_s in sys.path:
                            sys.path.remove(cwd_s)

                def _mk(code: str, cwd: Path, _orig=orig_lines, _pm=pre_mod, _mn=mod_name, _tgt=target):
                    compiled = compile(code, "<oss_oracle>", "exec")
                    cwd_s = str(cwd)
                    if hasattr(os, "fork") and _pm is not None:
                        def _check_fork(_fp: Any) -> bool:
                            cur_src = _tgt.read_text(encoding="utf-8")
                            cur_lines = cur_src.splitlines(True)
                            # FuzzRepair-style selective exec: compile ONLY the changed top-level def/class!
                            n_min = min(len(_orig), len(cur_lines))
                            lo = 0
                            while lo < n_min and _orig[lo] == cur_lines[lo]:
                                lo += 1
                            hi_o, hi_c = len(_orig), len(cur_lines)
                            while hi_o > lo and hi_c > lo and _orig[hi_o - 1] == cur_lines[hi_c - 1]:
                                hi_o -= 1
                                hi_c -= 1
                            patch_chunk = None
                            if lo < hi_c or lo < hi_o:
                                st_i = min(lo, max(0, len(cur_lines) - 1))
                                while st_i > 0 and not cur_lines[st_i].startswith(("def ", "class ", "async def ")):
                                    st_i -= 1
                                while st_i > 0 and cur_lines[st_i - 1].startswith("@"):
                                    st_i -= 1
                                en_i = max(hi_c, st_i + 1)
                                while en_i < len(cur_lines) and (not cur_lines[en_i].strip() or cur_lines[en_i][0] in (" ", "\t", "#", ")", "]", "}")):
                                    en_i += 1
                                if cur_lines[st_i].startswith(("def ", "class ", "async def ", "@")):
                                    patch_chunk = "".join(cur_lines[st_i:en_i])
                            # ExpressAPR-style in-memory snapshot-restore fast screen; verify ANY hit in isolated os.fork()!
                            if patch_chunk is not None:
                                _snap = dict(_pm.__dict__)
                                _ok_fast = False
                                try:
                                    exec(compile(patch_chunk, str(_tgt), "exec"), _pm.__dict__, _pm.__dict__)
                                    ns_f: Dict[str, Any] = {"__name__": "__main__"}
                                    exec(compiled, ns_f, ns_f)
                                    _ok_fast = True
                                except BaseException:
                                    _ok_fast = False
                                finally:
                                    _pm.__dict__.clear()
                                    _pm.__dict__.update(_snap)
                                if not _ok_fast:
                                    return False
                            pid = os.fork()
                            if pid == 0:
                                status = 1
                                try:
                                    os.chdir(cwd_s)
                                    sys.path.insert(0, cwd_s)
                                    if patch_chunk is not None:
                                        exec(compile(patch_chunk, str(_tgt), "exec"), _pm.__dict__, _pm.__dict__)
                                    elif lo < hi_c or lo < hi_o:
                                        exec(compile(cur_src, str(_tgt), "exec"), _pm.__dict__, _pm.__dict__)
                                    ns: Dict[str, Any] = {"__name__": "__main__"}
                                    exec(compiled, ns, ns)
                                    status = 0
                                except BaseException:
                                    status = 1
                                finally:
                                    os._exit(status)
                            _, st = os.waitpid(pid, 0)
                            return os.WIFEXITED(st) and os.WEXITSTATUS(st) == 0
                        return _check_fork
                    return lambda _fp: subprocess.run(
                        [sys.executable, "-B", "-c", code],
                        cwd=cwd_s, capture_output=True, text=True, timeout=5,
                    ).returncode == 0

                r_full = e2.repair_single_file_with_oracle(
                    target, _mk(fail_code, tp), fn_name=fn_name, target_line=tline,
                    neighbor_verify_fn=_mk(neigh_code, tp),
                    use_entry_guards=True, use_egraph_rewrites=False,
                )
                r_abl = e2.repair_single_file_with_oracle(
                    target, _mk(fail_code, tp), fn_name=fn_name, target_line=tline,
                    neighbor_verify_fn=_mk(neigh_code, tp),
                    use_entry_guards=False, use_egraph_rewrites=False, max_candidates=24,
                )
                if r_full["repaired"]:
                    oss_full += 1
                if r_abl["repaired"]:
                    oss_ablated_no_guards += 1
                oss_ops[bname] = r_full.get("operator")

    # 6. Polyglot JS (node) & C++ (g++) repair on tree_sitter_swe
    poly_ok: Dict[str, bool] = {}
    ts_root = ROOT / "canonical/tests/fixtures/tree_sitter_swe"
    if shutil.which("node") and (ts_root / "javascript/math.js").is_file():
        with tempfile.TemporaryDirectory() as td:
            tp = Path(td)
            js_p = tp / "math.js"
            js_p.write_text((ts_root / "javascript/math.js").read_text().replace(" + ", " - ", 1), encoding="utf-8")
            rjs = e2.repair_polyglot_file(
                js_p, ["node", "-e", "const fs=require('fs'); eval(fs.readFileSync('math.js','utf8')); if(add(2,3)!==5) process.exit(1);"], cwd=tp
            )
            poly_ok["js"] = bool(rjs["repaired"])
    if shutil.which("g++") and (ts_root / "cpp/math.cpp").is_file():
        with tempfile.TemporaryDirectory() as td:
            tp = Path(td)
            cpp_p = tp / "math.cpp"
            cpp_p.write_text((ts_root / "cpp/math.cpp").read_text().replace(" + ", " - ", 1), encoding="utf-8")
            (tp / "main.cpp").write_text('#include "math.cpp"\nint main(){ return add(2,3)==5 ? 0 : 1; }\n', encoding="utf-8")
            rcpp = e2.repair_polyglot_file(cpp_p, ["sh", "-c", "g++ -O0 main.cpp -o t && ./t"], cwd=tp)
            poly_ok["cpp"] = bool(rcpp["repaired"])

    # 7. SIGIL DAG + rollback + PFSM skill bank + ConformalEValueGate + ARC Gestalt
    with tempfile.TemporaryDirectory() as td:
        tp = Path(td)
        sigil_rb = e2.SIGILWorkflowCompiler.execute([
            e2.AGIRStep("s1", [sys.executable, "-c", "open('f.txt','w').write('x')"], provides=("p",), postcondition=("file_exists", "f.txt"), rollback_cmd=[sys.executable, "-c", "import os; os.remove('f.txt')"]),
            e2.AGIRStep("s2", [sys.executable, "-c", "import sys; sys.stderr.write('HTTP/1.1 503'); sys.exit(1)"], requires=("p",)),
        ], tp)
        sigil_ok = (not sigil_rb["ok"]) and sigil_rb["rolled_back"] == ["s1"] and not (tp / "f.txt").exists() and (sigil_rb.get("diagnostic") or {}).get("kind") == "http_503"

    bank = e2.PFSMCompiledSkillBank(alpha=0.05)
    bank.compile_skill("k1", "devops", r"check (?P<host>[a-z0-9.]+)", ["curl -sf http://{host}/health"])
    inst = bank.match_and_instantiate("devops", "check api.local")
    bank.record_outcome("k1", passed=False)
    bank.record_outcome("k1", passed=False)
    pfsm_ok = bool(inst and inst["rung"] == 0 and not bank.skills["k1"].active)

    # Active Mealy learning check (2-state locked door automaton)
    def _door_env(seq):
        unlocked = False
        outs = []
        for a in seq:
            if a == "key":
                unlocked = True
                outs.append("CLICK")
            elif a == "open":
                outs.append("OPEN" if unlocked else "LOCKED")
        return outs

    mealy = e2.learn_symbolic_mealy_world(_door_env, ["key", "open"], max_states=8)
    mealy_ok = mealy.predict_trace(["open", "key", "open"]) == ["LOCKED", "CLICK", "OPEN"]

    gestalt = e2.extract_arc_gestalt_features([
        [1, 1, 1],
        [1, 0, 1],
        [1, 1, 1],
    ])
    gestalt_ok = gestalt["cavity_count"] == 1 and gestalt["symmetries"]["rot90"]

    return {
        "c99_kernels_ok": merges == 4 and max(lcp) == 2 and arena.count_matches(("Add", "$0", "$0")) == 2 and hdc_top == "dbsp",
        "meme_protocol_honest_rate": meme_res["self_check"]["honest_rate"],
        "meme_protocol_discrimination": meme_res["self_check"]["discrimination"],
        "memderive_1000": memderive,
        "dbsp_discourse_ok": dm_ok,
        "dbsp_discourse_total": len(dm_probes),
        "extended_cas_ok": sum(cas_checks),
        "extended_cas_total": len(cas_checks),
        "upstream_oss_historical_repaired": oss_full,
        "upstream_oss_historical_total": len(oss_specs),
        "upstream_oss_ablation_no_entry_guards": oss_ablated_no_guards,
        "upstream_oss_operators": oss_ops,
        "polyglot_repair": poly_ok,
        "sigil_dag_rollback_ok": sigil_ok,
        "pfsm_conformal_demotion_ok": pfsm_ok,
        "symbolic_mealy_learner_ok": mealy_ok,
        "arc_gestalt_ok": gestalt_ok,
    }


HARBOR_EXTERNAL_RECIPES = {
    "note": "Pinned external container evaluation recipes (run on Docker/VM host outside sandbox; zero leaked/stale data).",
    "modes": ["--mode zero-weight (default, $0.00)", "--mode local-open (opt-in local 27B FP8)", "--mode hybrid (opt-in frontier Rung-3 compile-away)"],
    "swe_bench_pro_v2": "harbor run --dataset scaleapi/SWE-bench_Pro-os@v2.0.0 --agent-import-path canonical.eval.harbor.swebench_pro_v2_agent:CausalEngineAgent --network none",
    "swe_bench_pro_hard51": "harbor run --dataset scaleapi/SWE-bench_Pro-os@v2.0.0 --task-ids-file canonical/eval/harbor/hard51_ids.txt --agent-import-path canonical.eval.harbor.swebench_pro_v2_agent:CausalEngineAgent --network none",
    "terminal_bench_4_1": "harbor run --dataset terminal-bench@4.1 --agent-import-path canonical.eval.harbor.swebench_pro_v2_agent:CausalEngineAgent --timeout-sec 28800",
    "osworld_v2_1_offline82": "python3 -m osworld.run --test-all-meta test_v2_offline_no_internet.json --tag 3d778a3c --bridge canonical.runtime.osworld_v21_browser_cdp_v1:BrowserCDP",
    "arc_agi_3_raw_rgb": "python3 -m arc_agi_3.eval --agent canonical.runtime.zero_weight_primitives_v1:OPINEWorldLearner --raw-rgb --no-oracle",
    "hle_2split": "python3 -m canonical.runtime.unified_zero_weight_core_v1 --suite math --mode zero-weight  # report 38% verifiable vs 62% open-ended separately",
}


def main() -> int:
    if "--print-harbor-recipes" in sys.argv[1:]:
        print(json.dumps(HARBOR_EXTERNAL_RECIPES, indent=2))
        return 0
    t_all = time.perf_counter()
    core = UnifiedZeroWeightCoreV1()
    # Balance across 2 CPU cores via CoW os.fork(): child runs _measure_phase6_10_engines (~1.86s)
    # while parent runs the other 9 probes (~1.97s) concurrently; zero probe skipped!
    p6_10: Dict[str, Any]
    if hasattr(os, "fork") and (os.cpu_count() or 1) >= 2:
        r_fd, w_fd = os.pipe()
        pid = os.fork()
        if pid == 0:
            os.close(r_fd)
            try:
                payload = json.dumps(_measure_phase6_10_engines(core)).encode("utf-8")
            except BaseException as exc:
                payload = json.dumps({"error": f"{type(exc).__name__}: {exc}"}).encode("utf-8")
            with os.fdopen(w_fd, "wb") as wf:
                wf.write(payload)
            os._exit(0)
        os.close(w_fd)
        est = _measure_estitch()
        mc = _measure_math(core)
        nl = _measure_nl(core)
        inf = _measure_infinigram()
        swe = _measure_swe(core)
        cli = _measure_cli(core)
        ui = _measure_ui(core)
        arc = _measure_arc3(core)
        r3 = _measure_escalation_compile_away()
        with os.fdopen(r_fd, "rb") as rf:
            raw_p = rf.read()
        os.waitpid(pid, 0)
        p6_10 = json.loads(raw_p.decode("utf-8")) if raw_p else _measure_phase6_10_engines(core)
    else:
        est = _measure_estitch()
        mc = _measure_math(core)
        nl = _measure_nl(core)
        inf = _measure_infinigram()
        swe = _measure_swe(core)
        cli = _measure_cli(core)
        ui = _measure_ui(core)
        arc = _measure_arc3(core)
        p6_10 = _measure_phase6_10_engines(core)
        r3 = _measure_escalation_compile_away()
    report = {
        "truth": {"achieved": False, "note": "Local non-circular thermometer; NOT an external leaderboard claim."},
        "default_weights": 0,
        "estitch": est,
        "math_cas": mc,
        "nl_discourse": nl,
        "infinigram": inf,
        "swe_temporal": swe,
        "cli_tb4": cli,
        "ui_osworld": ui,
        "arc3_opine": arc,
        "phase6_10_engines": p6_10,
        "rung3_compile_away_sim": r3,
        "quarantine_clean": "canonical.swe_kernel.causal_twin_solvers_v1" not in sys.modules
        and "causal_twin_solvers_v1" not in sys.modules,
        "total_elapsed_s": round(time.perf_counter() - t_all, 3),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
