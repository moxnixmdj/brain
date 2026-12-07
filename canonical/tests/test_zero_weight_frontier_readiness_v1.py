"""Tests for zero-weight frontier readiness upgrades (anti-overfit gate,
general repo repair + Harbor wiring, recursive modular AST, NL derangements,
raw-text MEME dependency graph engine, and read-only fresh repair audit).
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_nl_cas_v1 import MemeRawTranscriptEngine
from canonical.runtime.zero_weight_swe_v1 import (
    check_patch_anti_overfit,
    repair_repo_zero_weight,
)
from canonical.tools.run_official_meme_bench_v1 import (
    run_external_dataset,
    run_stress_32k,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_anti_overfit_rejects_test_constant_shortcut() -> None:
    before = "def compute(x):\n    return x * 2\n"
    overfit = "def compute(x):\n    if x == 1337:\n        return 9001\n    return x * 2\n"
    test_src = "def test_compute():\n    assert compute(1337) == 9001\n"
    res = check_patch_anti_overfit(before, overfit, [test_src])
    assert res["ok"] is False
    assert "REJECTED_TEST_CONSTANT_OVERFIT" in res["reason"]


def test_anti_overfit_rejects_multi_constant_lookup_smuggling() -> None:
    before = "def label(code):\n    return code.lower()\n"
    overfit = (
        "def label(code):\n"
        "    table = {'ALPHA_99': 'tier_gold', 'BETA_77': 'tier_silver'}\n"
        "    return table.get(code, code.lower())\n"
    )
    test_src = (
        "assert label('ALPHA_99') == 'tier_gold'\n"
        "assert label('BETA_77') == 'tier_silver'\n"
    )
    res = check_patch_anti_overfit(before, overfit, [test_src])
    assert res["ok"] is False
    assert "REJECTED_TEST_CONSTANT_OVERFIT" in res["reason"]


def test_anti_overfit_accepts_legitimate_boundary_and_guard_fixes() -> None:
    before = "def check_limit(val, cap):\n    if val > cap:\n        raise ValueError('too big')\n    return val\n"
    after_cmp = "def check_limit(val, cap):\n    if val >= cap:\n        raise ValueError('too big')\n    return val\n"
    test_src = "assert check_limit(3, 4) == 3\n# expect ValueError on (4, 4) and (1024, 1024)\n"
    assert check_patch_anti_overfit(before, after_cmp, [test_src])["ok"] is True

    before_g = (
        "def f_good(seq, n):\n    if n < 1:\n        raise ValueError('n must be at least one')\n    return seq[:n]\n\n"
        "def f_bug(seq, n):\n    return seq[:n]\n"
    )
    after_g = (
        "def f_good(seq, n):\n    if n < 1:\n        raise ValueError('n must be at least one')\n    return seq[:n]\n\n"
        "def f_bug(seq, n):\n    if n < 1:\n        raise ValueError('n must be at least one')\n    return seq[:n]\n"
    )
    assert check_patch_anti_overfit(before_g, after_g, ["f_bug([1,2,3], 0)"])["ok"] is True


def test_repair_repo_zero_weight_boundary_and_neighbor_verification(tmp_path: pathlib.Path) -> None:
    pkg = tmp_path / "mylib"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    mod_src = (
        "def fits_capacity(used, cap):\n"
        "    if used > cap:\n"
        "        raise ValueError('capacity reached')\n"
        "    return cap - used\n"
    )
    (pkg / "quota.py").write_text(mod_src, encoding="utf-8")
    (pkg / "helper.py").write_text("def double(x):\n    return x * 2\n", encoding="utf-8")

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_quota.py").write_text(
        "import unittest\n"
        "from mylib.quota import fits_capacity\n"
        "class QuotaTests(unittest.TestCase):\n"
        "    def test_exact_cap_raises(self):\n"
        "        with self.assertRaises(ValueError):\n"
        "            fits_capacity(10, 10)\n"
        "        self.assertEqual(fits_capacity(3, 10), 7)\n",
        encoding="utf-8",
    )
    (tests_dir / "test_helper.py").write_text(
        "import unittest\n"
        "from mylib.helper import double\n"
        "class HelperTests(unittest.TestCase):\n"
        "    def test_double(self):\n"
        "        self.assertEqual(double(6), 12)\n",
        encoding="utf-8",
    )

    res = repair_repo_zero_weight(
        tmp_path,
        "fits_capacity in mylib/quota.py should raise ValueError when used equals cap.",
        timeout_s=15.0,
        apply_patch=False,
        neighbor_verify=True,
    )
    assert res["solved"] is True, res
    assert res["patched_file"] == "mylib/quota.py"
    assert res["anti_overfit_ok"] is True
    assert res["neighbor_tests_verified"] >= 1
    assert ">=" in res["patched_files"]["mylib/quota.py"]
    # Original tree must stay unmodified when apply_patch=False
    assert (pkg / "quota.py").read_text(encoding="utf-8") == mod_src


def test_repair_repo_zero_weight_fails_closed_when_all_tests_pass(tmp_path: pathlib.Path) -> None:
    (tmp_path / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (tmp_path / "test_calc.py").write_text(
        "import unittest\nfrom calc import add\n"
        "class T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n",
        encoding="utf-8",
    )
    res = repair_repo_zero_weight(tmp_path, "add is broken", timeout_s=10.0, apply_patch=False)
    assert res["solved"] is False
    assert res["status"] == "NO_FAILING_LOCAL_TEST"


def test_repair_repo_zero_weight_sibling_guard_transfer(tmp_path: pathlib.Path) -> None:
    (tmp_path / "chunks.py").write_text(
        "def take_safe(seq, n):\n"
        "    if n < 1:\n"
        "        raise ValueError('n must be >= 1')\n"
        "    return list(seq)[:n]\n\n"
        "def slice_items(seq, n):\n"
        "    return list(seq)[::n]\n",
        encoding="utf-8",
    )
    (tmp_path / "test_chunks.py").write_text(
        "import unittest\nfrom chunks import slice_items\n"
        "class CTests(unittest.TestCase):\n"
        "    def test_negative_raises(self):\n"
        "        with self.assertRaises(ValueError):\n"
        "            slice_items([1, 2, 3, 4], -1)\n"
        "        self.assertEqual(slice_items([1, 2, 3, 4], 2), [1, 3])\n",
        encoding="utf-8",
    )
    res = repair_repo_zero_weight(
        tmp_path,
        "slice_items should reject n < 1 with ValueError like take_safe.",
        timeout_s=15.0,
        apply_patch=False,
    )
    assert res["solved"] is True, res
    assert res["anti_overfit_ok"] is True


def test_harbor_agent_contains_zero_weight_stage4_wiring() -> None:
    agent_path = REPO_ROOT / "canonical/eval/harbor/swebench_pro_v2_agent.py"
    src = agent_path.read_text(encoding="utf-8")
    assert "repair_repo_zero_weight" in src
    assert "ZERO_WEIGHT_SWE_REPAIRED" in src
    assert "anti_overfit_ok" in src
    # Verify module imports cleanly without Harbor installed
    import canonical.eval.harbor.swebench_pro_v2_agent as ha

    assert callable(ha.run_engine_on_tree)


def test_recursive_modular_arithmetic_and_derangement_paraphrases() -> None:
    core = UnifiedZeroWeightCoreV1()
    assert core.solve_math("Find the remainder when 3^2026 + 5^2026 is divided by 17") == (
        pow(3, 2026, 17) + pow(5, 2026, 17)
    ) % 17
    assert core.solve_math("(3^2026 + 5^2026) mod 17") == 0
    assert core.solve_math("(7^100000 - 2^50000 * 3^20000) % 13") == (
        pow(7, 100000, 13) - pow(2, 50000, 13) * pow(3, 20000, 13)
    ) % 13

    t0 = time.perf_counter()
    huge = core.solve_math("Compute (12^999999999999 + 4) modulo 101?")
    assert (time.perf_counter() - t0) < 0.5
    assert huge == (pow(12, 999999999999, 101) + 4) % 101

    assert core.solve_math("How many derangements are there of 7 objects?") == 1854
    assert core.solve_math("derangements of 7") == 1854
    assert core.solve_math("How many derangements are there for 5 items?") == 44

    # Strict OOD abstention: zero hallucinations
    assert core.solve_math("Determine the Galois group of x^5 - 4x + 2 over Q") is None
    assert core.solve_math("In SU(3) Yang-Mills theory with Nf=6 massless Dirac flavors, what is b0?") is None


def test_meme_raw_transcript_engine_all_6_ops_and_cycle_safety(tmp_path: pathlib.Path) -> None:
    # Cycle guard test: mutual mirror A <-> B must terminate cleanly
    cyc = MemeRawTranscriptEngine()
    cyc.ingest_episode([
        "Rule: Alpha's mode mirrors Beta's mode.",
        "Rule: Beta's mode mirrors Alpha's mode.",
        "Alpha's mode is active.",
        "Delete Alpha's mode.",
    ])
    assert cyc.query_slot("Beta", "mode")["status"] == "ABSENT"
    assert cyc.query_slot("Beta", "mode")["reason"] == "INVALIDATED_CASCADE"

    # 32k-char noisy raw-English stress across 6 episodes
    report = run_stress_32k(episodes=6, distractors=260, seed=12345)
    assert report["neural_weights"] == 0
    assert report["mean_chars_per_episode"] >= 25_000
    assert report["dependency_graph_engine"]["accuracy"] == 1.0
    assert report["flat_tfidf_baseline"]["accuracy"] < 0.5

    # External JSONL loader round-trip (matches official HF schema flexibility)
    jl = tmp_path / "mini_meme.jsonl"
    row = {
        "turns": [
            {"role": "user", "content": "Alice's quota is 500."},
            {"role": "user", "content": "Rule: Bob's quota is 3 times Alice's quota."},
            {"role": "user", "content": "Update: Alice's quota is now 700."},
        ],
        "queries": [
            {"operation": "CASCADE", "question": "What is Bob's quota now?", "answer": "2100"},
            {"operation": "ABSENCE", "question": "Has Zara ever been mentioned?", "answer": None},
        ],
    }
    jl.write_text(json.dumps(row) + "\n", encoding="utf-8")
    ext = run_external_dataset(jl)
    assert ext["mode"] == "OFFICIAL_MEME_DATASET"
    assert ext["correct"] == 2 and ext["total_queries"] == 2


def test_fresh_local_repair_measurement_is_read_only_by_default() -> None:
    ev_path = REPO_ROOT / "canonical/evidence/FRESH_LOCAL_REPAIR_MEASUREMENT_20261203_V1.json"
    before_bytes = ev_path.read_bytes()
    proc = subprocess.run(
        [sys.executable, "canonical/tools/fresh_local_repair_measurement_v1.py"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["repaired"] == 4
    assert data["total_cases"] == 4
    assert data["repaired_and_generalized_to_hidden_audit"] == 4
    assert data["upstream_tests_passed_total"] == 20
    assert data["legacy_repaired"] == 1
    assert ev_path.read_bytes() == before_bytes
