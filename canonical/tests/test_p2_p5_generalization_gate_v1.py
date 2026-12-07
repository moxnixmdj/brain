"""P2–P5 Blind Generalization & Zero-Weight End-to-End Gate (strict Option A, $0 spend).

Covers:
- P2: All 4 real upstream `historical_repair_projects_v1` fixtures (`bits_capacity`,
      `unit_boundary`, `chunked_even_zero` 5,644L package, `ichunked_zero` 5,636L package),
      neighbor-test anti-overfit regression guard, persistent `ASTInfiniGramPrior`
      cross-repo `with_store > empty_store` ablation, angelic residual computation,
      live JS (`node`) & C (`gcc`) multi-language structural repair, and coordinated
      2-file Python repair.
- P3: Persistent `MmapCSRIndex` World KB shard (`build_mmap_index` + `query_mmap`),
      AGM temporal belief revision (`moved from X to Y`), comparative/superlative
      transitive DAG closure + numeric comparisons, and multi-hop KB chain QA.
- P4: HCU 3-channel router (Shell -> AX/CDP -> Quantized Pixel Zoom), shell safety
      gate, live terminal environment probe, live `--help` -> STRIPS compiler,
      and `OPINE-World` autonomous no-oracle RGB grid-world solver.
- P5: Non-circular evaluation harness: separate-denominator suite separation,
      void/duplicate -> UNMEASURED enforcement, unconditional 3-factor P_real,
      paired `with_store > empty_store` ablation, `truth_achieved == False`,
      and CLI `eval-matrix` subcommand.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    main as core_cli_main,
)
from canonical.runtime._zw_accel import ASTInfiniGramPrior
from canonical.runtime._zw_eval_harness import (
    OFFICIAL_SUITES,
    paired_store_ablation,
    summarize_suite_outcomes,
)
from canonical.runtime._zw_hcu_autonomous import (
    HybridComputerUseRouter,
    a11y_tree_digest,
    check_shell_safety,
    compile_live_cli_help,
    probe_terminal_environment,
    solve_grid_world_autonomous,
)
from canonical.runtime._zw_swe_terminal_ui import (
    GEARGuardStore,
    compute_angelic_residual,
    mine_repo_guard_idioms,
)
from canonical.runtime._zw_world_kb import get_default_world_kb

HIST_ROOT = Path("canonical/tests/fixtures/historical_repair_projects_v1")


def test_p2_upstream_boltons_single_file_fixtures() -> None:
    """Real upstream `boltons` fixtures: `bits_capacity` (249L) & `unit_boundary` (1,317L)."""
    core = UnifiedZeroWeightCoreV1()

    bits_src = (HIST_ROOT / "bits_capacity" / "before.py").read_text(encoding="utf-8")
    bits_tests = [
        "assert Bits(val=7, len_=3).val == 7",
        "try:\n    Bits(val=8, len_=3)\n    assert False, 'expected ValueError'\nexcept ValueError:\n    pass",
    ]
    r_bits = core.futamura.closed_loop_swe_repair(bits_src, bits_tests)
    assert r_bits["status"] == "repaired", r_bits

    unit_src = (HIST_ROOT / "unit_boundary" / "before.py").read_text(encoding="utf-8")
    unit_tests = [
        "assert bytes2human(1023) == '1023B'",
        "assert bytes2human(1024) == '1K'",
        "assert bytes2human(1024 ** 2) == '1M'",
        "assert bytes2human(0) == '0B'",
        "assert bytes2human(2048) == '2K'",
    ]
    r_unit = core.futamura.closed_loop_swe_repair(unit_src, unit_tests)
    assert r_unit["status"] == "repaired", r_unit


def test_p2_upstream_more_itertools_5600loc_packages() -> None:
    """Real upstream 5,644L / 5,636L `more_itertools` packages with relative `.recipes` imports."""
    core = UnifiedZeroWeightCoreV1()

    # 1. chunked_even_zero (5,644 LOC): upstream ChunkedEvenTests zero & negative chunk size
    d1 = HIST_ROOT / "chunked_even_zero"
    files1 = {
        "more_itertools/__init__.py": (d1 / "init.py").read_text(encoding="utf-8"),
        "more_itertools/recipes.py": (d1 / "recipes.py").read_text(encoding="utf-8"),
        "more_itertools/more.py": (d1 / "before.py").read_text(encoding="utf-8"),
    }
    tests1 = [
        "import more_itertools as mi\nassert list(mi.chunked_even('ABCD', 3)) == [['A', 'B'], ['C', 'D']]",
        "import more_itertools as mi\nsrc = iter('ABC')\nassert list(mi.chunked_even(src, 0)) == []\nassert list(src) == ['A', 'B', 'C']",
        "import more_itertools as mi\nsrc = iter('ABC')\ntry:\n    list(mi.chunked_even(src, -1))\n    assert False, 'expected ValueError'\nexcept ValueError as exc:\n    assert 'n must be at least 0' in str(exc)\nassert list(src) == ['A', 'B', 'C']",
    ]
    r1 = core.futamura.closed_loop_multifile_swe_repair(files1, tests1, max_candidates_per_file=80)
    assert r1["status"] == "repaired", f"chunked_even_zero: {r1}"

    # 2. ichunked_zero (5,636 LOC): upstream IchunkedTests zero & negative chunk size
    d2 = HIST_ROOT / "ichunked_zero"
    files2 = {
        "more_itertools/__init__.py": (d2 / "init.py").read_text(encoding="utf-8"),
        "more_itertools/recipes.py": (d2 / "recipes.py").read_text(encoding="utf-8"),
        "more_itertools/more.py": (d2 / "before.py").read_text(encoding="utf-8"),
    }
    tests2 = [
        "import more_itertools as mi\nassert [list(c) for c in mi.ichunked(range(4), 2)] == [[0, 1], [2, 3]]",
        "import more_itertools as mi\nsrc = iter([1, 2, 3])\nassert [list(c) for c in mi.ichunked(src, 0)] == []\nassert list(src) == [1, 2, 3]",
        "import more_itertools as mi\nsrc = iter([1, 2, 3])\ntry:\n    list(mi.ichunked(src, -1))\n    assert False, 'expected ValueError'\nexcept ValueError:\n    pass\nassert list(src) == [1, 2, 3]",
    ]
    r2 = core.futamura.closed_loop_multifile_swe_repair(files2, tests2, max_candidates_per_file=80)
    assert r2["status"] == "repaired", f"ichunked_zero: {r2}"


def test_p2_neighbor_test_guard_and_2file_coordination() -> None:
    core = UnifiedZeroWeightCoreV1()
    files = {
        "math_util.py": (
            "def safe_ratio(a, b):\n"
            "    if a == 0:\n"
            "        return 0\n"
            "    return a / b\n"
        )
    }
    target = ["from math_util import safe_ratio\nassert safe_ratio(6, 2) == 3\nassert safe_ratio(5, 0) == 0"]
    neighbor = ["from math_util import safe_ratio\nassert safe_ratio(9, 3) == 3\nassert safe_ratio(-4, 2) == -2"]
    res = core.futamura.closed_loop_multifile_swe_repair(files, target, neighbor_tests=neighbor)
    assert res["status"] == "repaired", res
    assert res["repair_mode"] in ("add_divzero_guard", "add_donor_guard"), res
    assert "if b == 0:" in res["patched_source"], res

    # Strict contradiction: neighbor test contradicts target -> MUST reject & not claim repair
    bad_neighbor = ["from math_util import safe_ratio\nassert safe_ratio(5, 0) == 999"]
    res_rej = core.futamura.closed_loop_multifile_swe_repair(
        files, target, neighbor_tests=bad_neighbor, max_candidates_per_file=40
    )
    assert res_rej["status"] == "no_patch_found", res_rej
    assert res_rej["neighbor_rejected"] >= 1, res_rej

    # Coordinated 2-file bug pair
    pair_files = {
        "alpha.py": "def inc(x):\n    return x - 1\n",
        "beta.py": "from alpha import inc\ndef score(x):\n    return inc(x) - 2\n",
    }
    pair_tests = [
        "from alpha import inc\nassert inc(4) == 5",
        "from beta import score\nassert score(4) == 7",
    ]
    res2 = core.futamura.closed_loop_multifile_swe_repair(pair_files, pair_tests)
    assert res2["status"] == "repaired", res2
    assert res2["repair_mode"].startswith("coordinated_2file:"), res2


def test_p2_persistent_ast_prior_ablation_and_angelic_residual() -> None:
    core = UnifiedZeroWeightCoreV1()
    donor_repo = (
        "def validate_batch(size):\n"
        "    if size <= 0:\n"
        "        raise ValueError('size must be positive')\n"
        "    return size * 2\n"
        "def partition_items(items, k):\n"
        "    if k < 0:\n"
        "        raise KeyError('negative_bucket')\n"
        "    return list(items)\n"
    )
    prior = ASTInfiniGramPrior()
    prior.index_python_sources([donor_repo])
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "prior.json"
        meta = prior.save(p)
        assert meta["donors"] >= 2 and meta["tokens"] > 0, meta
        loaded = ASTInfiniGramPrior.load(p)
        assert loaded.used_c_accel == prior.used_c_accel
        ranked = loaded.rank_donor_guards(["k"], limit=6)
        assert any("KeyError('negative_bucket')" in g for g in ranked), ranked

    idioms = mine_repo_guard_idioms([donor_repo])
    assert isinstance(idioms, dict)

    # Custom exception contract only recoverable via persistent donor prior (`with_store > empty_store`)
    buggy = {
        "bucket.py": (
            "def pick_bucket(items, k):\n"
            "    return items[k]\n"
        )
    }
    tests = [
        "from bucket import pick_bucket\nassert pick_bucket([10, 20], 1) == 20",
        "from bucket import pick_bucket\ntry:\n    pick_bucket([10, 20], -1)\n    assert False\nexcept KeyError as e:\n    assert 'negative_bucket' in str(e)",
    ]
    cold = core.futamura.closed_loop_multifile_swe_repair(buggy, tests, max_candidates_per_file=50)
    warm = core.futamura.closed_loop_multifile_swe_repair(
        buggy, tests, donor_prior=loaded, max_candidates_per_file=50
    )
    assert cold["status"] == "no_patch_found", cold
    assert warm["status"] == "repaired", warm
    assert warm["repair_mode"] in ("add_donor_guard", "ast_donor_guard_insert"), warm

    # Exact angelic residual calculation (actual=5, expected=4, site_actual=5 -> 4)
    assert compute_angelic_residual(5, 4, 5) == 4
    assert compute_angelic_residual(True, False, True) is False


def test_p2_multilang_live_js_and_c_repair() -> None:
    core = UnifiedZeroWeightCoreV1()
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        if shutil.which("node"):
            js_file = root / "clamp.js"
            js_file.write_text(
                "function isPositive(n) {\n"
                "  return n < 0;\n"
                "}\n"
                "module.exports = { isPositive };\n",
                encoding="utf-8",
            )
            r_js = core.futamura.repair_multilang_command(
                js_file,
                "node -e \"const {isPositive}=require('./clamp.js'); if(!isPositive(5)||isPositive(-1)||isPositive(0)) process.exit(1);\"",
                cwd=root,
                fault_lines=[2],
            )
            assert r_js["status"] == "repaired", r_js
            assert r_js.get("lang", r_js.get("language")) == "javascript", r_js

        if shutil.which("gcc"):
            c_file = root / "calc.c"
            c_file.write_text(
                "#include <stdio.h>\n"
                "int add_pair(int a, int b) {\n"
                "    return a - b;\n"
                "}\n"
                "int main(void) {\n"
                "    return (add_pair(7, 5) == 12 && add_pair(3, 4) == 7) ? 0 : 1;\n"
                "}\n",
                encoding="utf-8",
            )
            r_c = core.futamura.repair_multilang_command(
                c_file,
                "gcc -O0 calc.c -o calc_bin && ./calc_bin",
                cwd=root,
                fault_lines=[3],
            )
            assert r_c["status"] == "repaired", r_c
            assert r_c.get("lang", r_c.get("language")) == "c", r_c


def test_p3_mmap_world_kb_and_drs_temporal_comparative_multihop() -> None:
    # 1. Persistent MmapCSRIndex World KB shard
    kb = get_default_world_kb()
    with tempfile.TemporaryDirectory() as td:
        idx = kb.build_mmap_index(td)
        assert idx is not None and len(kb.triples) >= 450
        hits = kb.query_mmap("capital japan tokyo", cache_dir=td, top_k=5)
        assert any("tokyo" in str(h).lower() for h in hits), hits
        hits_cs = kb.query_mmap("https default_port 443", cache_dir=td, top_k=5)
        assert any("443" in str(h) for h in hits_cs), hits_cs

    # 2. AGM temporal functional revision + multi-hop KB chain
    core = UnifiedZeroWeightCoreV1()
    para_loc = "Alice lived in France. Later, Alice moved from France to Japan."
    assert core.reason_english(para_loc, "Where does Alice live?") == "japan"
    assert str(core.reason_english(para_loc, "What is the capital of the country where Alice lives?")).lower() == "tokyo"

    # 3. Comparative transitive DAG + superlative + antonym
    para_cmp = "Alice is taller than Bob. Bob is taller than Carol."
    assert core.reason_english(para_cmp, "Is Alice taller than Carol?") is True
    assert core.reason_english(para_cmp, "Is Carol taller than Alice?") is False
    assert core.reason_english(para_cmp, "Is Carol shorter than Alice?") is True
    assert core.reason_english(para_cmp, "Who is the tallest?") == ["alice"]

    # 4. Numeric attribute superlative
    para_num = "Laptop costs $1200. Tablet costs $450. Phone costs $800."
    assert core.reason_english(para_num, "Which is the cheapest?") == ["tablet"]
    assert core.reason_english(para_num, "Which is the most expensive?") == ["laptop"]


def test_p4_hcu_router_cli_help_compiler_and_opine_rgb_world() -> None:
    # 1. Shell safety gate (None = safe, str = refusal reason)
    assert check_shell_safety("ls -la") is None
    reason = check_shell_safety("rm -rf /")
    assert isinstance(reason, str) and len(reason) > 0

    # 2. HCU 3-channel router (Shell -> AX -> Pixel)
    gear = GEARGuardStore()
    router = HybridComputerUseRouter(gear=gear)
    with tempfile.TemporaryDirectory() as td:
        r_sh = router.route_step("run echo", shell_command="echo hcu_ok", cwd=td)
        assert r_sh["channel"] == "shell" and r_sh.get("status") in ("ok", "passed", "success", None) or r_sh.get("returncode") == 0, r_sh
        assert "hcu_ok" in r_sh.get("stdout", ""), r_sh

    ax_nodes = [
        {"id": "n1", "role": "button", "name": "Cancel", "bbox": [10, 10, 80, 40]},
        {"id": "n2", "role": "button", "name": "Submit Order", "bbox": [120, 10, 240, 40]},
    ]
    d1 = a11y_tree_digest(ax_nodes)
    r_ax = router.route_step("Click Submit Order", a11y_nodes=ax_nodes, expected_tree_digest=d1)
    assert r_ax["channel"] == "ax_cdp" and r_ax.get("node_id") == "n2" or (isinstance(r_ax.get("action"), dict) and r_ax["action"].get("node_id") == "n2"), r_ax

    # Stale tree digest MUST fail closed!
    r_stale = router.route_step("Click Submit Order", a11y_nodes=ax_nodes, expected_tree_digest="deadbeef")
    assert r_stale.get("status") != "ok" or r_stale.get("stale") is True, r_stale

    # Channel 3: 6x6 RGB frame with a bright red 2x2 patch at rows 2..3, cols 4..5
    rgb = [[(20, 20, 20) for _ in range(6)] for _ in range(6)]
    for rr in (2, 3):
        for cc in (4, 5):
            rgb[rr][cc] = (240, 10, 10)
    r_px = router.route_step("click red target", rgb_frame=rgb, target_rgb=(240, 10, 10))
    assert r_px["channel"] == "pixel_zoom", r_px

    # 3. Live terminal probe + live `--help` -> STRIPS compilation
    env_info = probe_terminal_environment()
    assert "python3" in env_info["available"] and "gcc" in env_info["available"], env_info
    op = compile_live_cli_help("ls")
    assert op is not None and op["name"] == "ls" and len(op["flags"]) >= 3, op

    # 4. OPINE-World autonomous no-oracle RGB episode solver (4x4 tile world)
    nav_pos = [0, 0]

    def _render_nav():
        f = [[(0, 0, 0) for _ in range(4)] for _ in range(4)]
        f[nav_pos[0]][nav_pos[1]] = (0, 220, 0)
        return f

    def _step_nav(act: str):
        dr, dc = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[act]
        nr, nc = nav_pos[0] + dr, nav_pos[1] + dc
        if 0 <= nr < 4 and 0 <= nc < 4:
            nav_pos[0], nav_pos[1] = nr, nc
        return _render_nav(), (nav_pos[0] == 2 and nav_pos[1] == 3), {}

    ep = solve_grid_world_autonomous(
        _step_nav, _render_nav(), ["up", "down", "left", "right"], max_steps=40
    )
    assert ep["solved"] is True and ep["steps"] <= 40, ep


def test_p5_non_circular_eval_harness_and_cli() -> None:
    assert "swe_pro_v2" in OFFICIAL_SUITES and "hle_no_tool" in OFFICIAL_SUITES and "tb4" in OFFICIAL_SUITES

    # 1. Clean run -> MEASURED_LOCAL_PROXY (never auto-promoted), 3-factor P_real, truth_achieved=False
    rows = [
        {"task_id": "t1", "in_grammar": True, "found": True, "passed": True, "elapsed_ms": 12.0},
        {"task_id": "t2", "in_grammar": True, "found": True, "passed": True, "elapsed_ms": 18.0},
        {"task_id": "t3", "in_grammar": True, "found": False, "passed": False, "elapsed_ms": 25.0},
        {"task_id": "t4", "in_grammar": True, "found": True, "passed": True, "elapsed_ms": 15.0},
    ]
    s = summarize_suite_outcomes("swe_pro_v2", rows)
    assert s["status"] == "MEASURED_LOCAL_PROXY", s
    assert s["n"] == 4 and s["passed"] == 3 and s["abstained"] == 1 and s["silent_wrong"] == 0
    assert s["p_real_unconditional"] == 0.75
    assert s["factors"]["p_sound_given_found"] == 1.0
    assert s["truth_achieved"] is False

    # 2. Void rows present -> UNMEASURED (refuses to drop broken items from denominator)
    s_void = summarize_suite_outcomes(
        "hle_no_tool",
        [{"task_id": "a", "passed": True}, {"task_id": "b", "passed": False, "void": True}],
    )
    assert s_void["status"] == "UNMEASURED", s_void

    # 3. Duplicate task_id -> UNMEASURED
    s_dup = summarize_suite_outcomes(
        "tb4",
        [{"task_id": "x", "passed": True}, {"task_id": "x", "passed": True}],
    )
    assert s_dup["status"] == "UNMEASURED", s_dup

    # 4. Paired store ablation (`with_store - empty_store`)
    ab = paired_store_ablation(
        "swe_pro_v2",
        [
            {"task_id": "t1", "passed": False, "candidates_tried": 20},
            {"task_id": "t2", "passed": True, "candidates_tried": 10},
        ],
        [
            {"task_id": "t1", "passed": True, "candidates_tried": 5},
            {"task_id": "t2", "passed": True, "candidates_tried": 3},
        ],
    )
    assert ab["store_helped_accuracy"] is True and ab["candidate_reduction_pct"] > 50.0, ab

    # 5. Live CLI `eval-matrix` JSONL run
    with tempfile.TemporaryDirectory() as td:
        jsonl = Path(td) / "tasks.jsonl"
        receipt = Path(td) / "receipt.json"
        tasks = [
            {"task_id": "m1", "question": "What is 17 * 23?", "expected": 391},
            {"task_id": "m2", "question": "What is the derivative of x^3 + 2*x?", "expected": "3*x^2 + 2"},
        ]
        jsonl.write_text("\n".join(json.dumps(t) for t in tasks) + "\n", encoding="utf-8")
        rc = core_cli_main(["eval-matrix", "--suite", "hle_no_tool", "--jsonl", str(jsonl), "--out", str(receipt)])
        assert rc == 0 and receipt.exists()
        rec = json.loads(receipt.read_text(encoding="utf-8"))
        assert rec["status"] == "MEASURED_LOCAL_PROXY" and rec["passed"] >= 1 and rec["n"] == 2
        assert rec["truth_achieved"] is False
