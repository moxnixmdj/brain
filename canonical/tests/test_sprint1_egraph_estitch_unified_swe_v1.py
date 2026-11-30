#!/usr/bin/env python3
"""Sprint 1 Verification Suite: E-Graph Modulo-Theory E-Stitch (`$S0*` + copy-alias + nested blocks
+ oriented compare), General PL Dataflow/Type-Habitation Laws 22-24 on unseen non-QuixBugs programs,
Observational-Equivalence Stage 3b, Causal Target-Repo Rosetta Stone (`<= HEAD`) + Neighbor-Test
Rejection Gate, and 174-Engine Dark Catalog (165 stdlib)."""
from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest


def test_egraph_estitch_var_arity_copy_alias_nested_and_oriented_compare() -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model

    um = load_unified_model()

    # 1. Variable-arity `$S0*` with 2 intermediate bindings
    w_var = [
        ("def f1(a, b):\n    return a / b\n", "def f1(a, b):\n    if b == 0:\n        return 0\n    return a / b\n"),
        ("def f2(x, y):\n    t = x + 1\n    return t / y\n", "def f2(x, y):\n    if y == 0:\n        return 0\n    t = x + 1\n    return t / y\n"),
    ]
    r1 = um.unified_fast_e_stitch_synthesize_patch(
        w_var,
        "def f3(p, q):\n    u = p * 2\n    v = u + 3\n    return v / q\n",
        "assert f3(5, 2) == 6.5\nassert f3(5, 0) == 0\n",
        target_function="f3",
    )
    assert r1["fixed"] is True and r1["candidates_tested"] >= 1
    assert "u = p * 2" in r1["patched_source"] and "v = u + 3" in r1["patched_source"]

    # 2. E-Graph Copy-Alias E-Class (`y = c; z = y; return z.strip()`)
    w_alias = [
        ("def g1(a):\n    return a.strip()\n", "def g1(a):\n    if a is None:\n        return ''\n    return a.strip()\n"),
        ("def g2(b):\n    x = b\n    return x.strip()\n", "def g2(b):\n    if b is None:\n        return ''\n    x = b\n    return x.strip()\n"),
    ]
    r2 = um.unified_fast_e_stitch_synthesize_patch(
        w_alias,
        "def g3(c):\n    y = c\n    z = y\n    return z.strip()\n",
        "assert g3(' hi ') == 'hi'\nassert g3(None) == ''\n",
        target_function="g3",
    )
    assert r2["fixed"] is True

    # 3. Nested `IfBody` rule application
    w_nested = [
        ("def h1(a):\n    if not (a == None):\n        return a + 1\n    return 0\n",
         "def h1(a):\n    if not (a == None):\n        return a + 2\n    return 0\n"),
        ("def h2(b):\n    if b is not None:\n        return b + 1\n    return 0\n",
         "def h2(b):\n    if b is not None:\n        return b + 2\n    return 0\n"),
    ]
    r3 = um.unified_fast_e_stitch_synthesize_patch(
        w_nested,
        "def h3(c):\n    if c != None:\n        return c + 1\n    return 0\n",
        "assert h3(5) == 7\nassert h3(None) == 0\n",
        target_function="h3",
    )
    assert r3["fixed"] is True

    # 4. E-Graph Oriented Compare `COND_REWRITE` (`n > 0 -> n >= 0` + `0 < m -> 0 <= m` -> `p > 0 -> 0 <= p`)
    w_cmp = [
        ("def k1(a, n):\n    if n > 0:\n        return a\n    return 0\n",
         "def k1(a, n):\n    if n >= 0:\n        return a\n    return 0\n"),
        ("def k2(b, m):\n    if 0 < m:\n        return b\n    return 0\n",
         "def k2(b, m):\n    if 0 <= m:\n        return b\n    return 0\n"),
    ]
    r4 = um.unified_fast_e_stitch_synthesize_patch(
        w_cmp,
        "def k3(c, p):\n    if p > 0:\n        return c\n    return 0\n",
        "assert k3(9, 0) == 9\nassert k3(9, -1) == 0\n",
        target_function="k3",
    )
    assert r4["fixed"] is True


def test_general_pl_dataflow_laws_on_unseen_non_quixbugs_programs() -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model

    spine = load_unified_model().unified_fast_spine()

    # Unseen worklist loop (`while True:` popping from `jobs` -> `while jobs:`)
    src_worklist = (
        "def find_job(jobs, target):\n"
        "    while True:\n"
        "        cur = jobs.pop(0)\n"
        "        if cur == target:\n"
        "            return True\n"
        "    return False\n"
    )
    test_worklist = (
        "assert find_job(['a', 'b'], 'b') is True\n"
        "assert find_job(['a', 'b'], 'z') is False\n"
    )
    r_wl = spine.repair_function_fast(src_worklist, test_worklist, timeout_s=0.15, verify_test_strength=False)
    assert r_wl["fixed"] is True and "law22a_while_worklist" in str(r_wl.get("op_kind"))

    # Unseen cycle-safe walker with read-only `seen = set()`
    src_walker = (
        "def reachable(adj, start, target):\n"
        "    seen = set()\n"
        "    def walk(cur):\n"
        "        if cur in seen:\n"
        "            return False\n"
        "        if cur == target:\n"
        "            return True\n"
        "        return any(walk(nxt) for nxt in adj.get(cur, ()))\n"
        "    return walk(start)\n"
    )
    test_walker = (
        "g = {'a': ['b'], 'b': ['a', 'c'], 'c': []}\n"
        "assert reachable(g, 'a', 'c') is True\n"
        "assert reachable(g, 'a', 'z') is False\n"
    )
    r_wk = spine.repair_function_fast(src_walker, test_walker, timeout_s=0.15, verify_test_strength=False)
    assert r_wk["fixed"] is True and "law22b_readonly_set_add" in str(r_wk.get("op_kind"))

    # Unseen null-dereference guard (`if frame.parent is None:` -> `if frame is None or frame.parent is None:`)
    src_null = (
        "def has_grandparent(frame):\n"
        "    if frame.parent is None:\n"
        "        return False\n"
        "    return frame.parent.parent is not None\n"
    )
    test_null = (
        "class F:\n"
        "    def __init__(self, p=None): self.parent = p\n"
        "assert has_grandparent(None) is False\n"
        "assert has_grandparent(F(None)) is False\n"
        "assert has_grandparent(F(F(F()))) is True\n"
    )
    r_nl = spine.repair_function_fast(src_null, test_null, timeout_s=0.15, verify_test_strength=False)
    assert r_nl["fixed"] is True and "law22d_null_deref_guard" in str(r_nl.get("op_kind"))

    # Unseen double-consumed prefix slice (`buf[:chunk]` + `for x in buf:` -> `for x in buf[chunk:]:`)
    src_slice = (
        "def tail_sum_after_prefix(buf, chunk):\n"
        "    head = sum(buf[:chunk])\n"
        "    rest = 0\n"
        "    for x in buf:\n"
        "        rest += x\n"
        "    return head * 10 + rest\n"
    )
    test_slice = (
        "assert tail_sum_after_prefix([1, 2, 3, 4], 2) == 37\n"
        "assert tail_sum_after_prefix([5, 1, 2], 1) == 53\n"
    )
    r_sl = spine.repair_function_fast(src_slice, test_slice, timeout_s=0.15, verify_test_strength=False)
    assert r_sl["fixed"] is True and "law23b_slice_tail" in str(r_sl.get("op_kind"))


def test_observational_equivalence_stage3b_synthesizes_stub_function() -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model

    spine = load_unified_model().unified_fast_spine()
    src = "def linear_combo(x, y):\n    return 0\n"
    tcode = (
        "assert linear_combo(2, 3) == 7\n"
        "assert linear_combo(5, 1) == 11\n"
        "assert linear_combo(0, 4) == 4\n"
        "assert linear_combo(3, 0) == 6\n"
    )
    res = spine.repair_function_fast(src, tcode, timeout_s=0.25, verify_test_strength=False)
    assert res["fixed"] is True
    assert res["model_calls"] == 0


def test_rosetta_stone_and_neighbor_test_rejection_in_cold_start_git_repo(tmp_path: pathlib.Path) -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model

    repo = tmp_path / "cold_repo"
    repo.mkdir()

    def _git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=str(repo), check=True, capture_output=True, text=True)

    _git("init")
    _git("config", "user.email", "ci@example.com")
    _git("config", "user.name", "CI")

    # Commit 1: buggy f1 & f2
    (repo / "rates.py").write_text(
        "def rate_a(total, n):\n"
        "    return total / n\n\n"
        "def rate_b(total, n):\n"
        "    adj = total + 1\n"
        "    return adj / n\n\n"
        "def keep_positive(x):\n"
        "    return x * 2\n"
    )
    (repo / "test_rates.py").write_text(
        "from rates import rate_a, rate_b\n"
        "def test_ok():\n"
        "    assert rate_a(10, 2) == 5.0\n"
        "    assert rate_b(9, 2) == 5.0\n"
    )
    (repo / "test_neighbor.py").write_text(
        "from rates import keep_positive\n"
        "def test_neighbor_invariant():\n"
        "    assert keep_positive(4) == 8\n"
    )
    _git("add", ".")
    _git("commit", "-m", "initial")

    # Commit 2 & 3 (<= HEAD): historical bug fixes teaching zero-guard idiom
    (repo / "rates.py").write_text(
        "def rate_a(total, n):\n"
        "    if n == 0:\n"
        "        return 0\n"
        "    return total / n\n\n"
        "def rate_b(total, n):\n"
        "    adj = total + 1\n"
        "    return adj / n\n\n"
        "def keep_positive(x):\n"
        "    return x * 2\n"
    )
    _git("add", "rates.py")
    _git("commit", "-m", "fix rate_a zero division")

    (repo / "rates.py").write_text(
        "def rate_a(total, n):\n"
        "    if n == 0:\n"
        "        return 0\n"
        "    return total / n\n\n"
        "def rate_b(total, n):\n"
        "    if n == 0:\n"
        "        return 0\n"
        "    adj = total + 1\n"
        "    return adj / n\n\n"
        "def keep_positive(x):\n"
        "    return x * 2\n"
    )
    _git("add", "rates.py")
    _git("commit", "-m", "fix rate_b zero division")

    # Commit 4 (HEAD): unseen buggy function `rate_c` with 2 intermediate statements!
    (repo / "rates.py").write_text(
        "def rate_a(total, n):\n"
        "    if n == 0:\n"
        "        return 0\n"
        "    return total / n\n\n"
        "def rate_b(total, n):\n"
        "    if n == 0:\n"
        "        return 0\n"
        "    adj = total + 1\n"
        "    return adj / n\n\n"
        "def rate_c(total, n):\n"
        "    scaled = total * 2\n"
        "    shifted = scaled + 4\n"
        "    return shifted / n\n\n"
        "def keep_positive(x):\n"
        "    return x * 2\n"
    )
    (repo / "test_rates.py").write_text(
        "from rates import rate_a, rate_b, rate_c\n"
        "def test_rates_all():\n"
        "    assert rate_a(10, 0) == 0\n"
        "    assert rate_b(9, 0) == 0\n"
        "    assert rate_c(3, 2) == 5.0\n"
        "    assert rate_c(3, 0) == 0\n"
    )
    _git("add", ".")
    _git("commit", "-m", "add rate_c")

    spine = load_unified_model().unified_fast_spine()

    # 1. Prove Neighbor-Test Slicer REJECTS candidate that passes target test but breaks neighbor test!
    raw_rates = (repo / "rates.py").read_text()
    bad_cand = raw_rates.replace("    scaled = total * 2", "    if n == 0:\n        return 0\n    scaled = total * 2").replace("return x * 2", "return x * 999")
    good_cand = raw_rates.replace("    scaled = total * 2", "    if n == 0:\n        return 0\n    scaled = total * 2")
    nb_bad = spine.verify_patch_with_neighbor_tests(
        repo,
        "rates.py",
        [sys.executable, "-m", "pytest", "-q", "test_rates.py"],
        [bad_cand],
        max_neighbor_tests=4,
        timeout_s=10,
    )
    assert nb_bad["selected_index"] is None
    assert nb_bad["candidates_rejected_by_neighbors"] == 1

    nb_both = spine.verify_patch_with_neighbor_tests(
        repo,
        "rates.py",
        [sys.executable, "-m", "pytest", "-q", "test_rates.py"],
        [bad_cand, good_cand],
        max_neighbor_tests=4,
        timeout_s=10,
    )
    assert nb_both["selected_index"] == 1
    assert nb_both["candidates_rejected_by_neighbors"] == 1

    # 2. Prove `repair_repo_fast` repairs `rate_c` end-to-end with neighbor test gate + layout discovery!
    rep = spine.repair_repo_fast(
        repo,
        "ZeroDivisionError in rate_c when n == 0 in rates.py",
        test_target="test_rates.py",
        timeout_s=0.35,
        apply_patch=False,
        verify_neighbor_tests=True,
    )
    assert rep["repaired"] is True
    assert rep["patched_file"] == "rates.py"
    assert rep.get("neighbor_test_gate", {}).get("selected") is True
    assert rep.get("neighbor_test_gate", {}).get("neighbors_checked", 0) >= 1
    assert rep.get("repo_layout") is not None


def test_dark_engine_catalog_174_with_sprint1_awakened_gems() -> None:
    from canonical.runtime.brain_unified_model_v1 import load_unified_model
    from canonical.swe_kernel.unified_fast_spine_v1 import DARK_ENGINE_CATALOG

    assert len(DARK_ENGINE_CATALOG) >= 174
    for slug in (
        "the_assertion_is_the_demand",
        "swe_observational_program_synthesizer",
        "the_environment_broker",
    ):
        assert slug in DARK_ENGINE_CATALOG
    probe = load_unified_model().unified_fast_probe_dark_engines()
    assert probe["stdlib_engines_verified"] == probe["stdlib_engines_total"] >= 165
    assert probe["engines_total"] >= 174
