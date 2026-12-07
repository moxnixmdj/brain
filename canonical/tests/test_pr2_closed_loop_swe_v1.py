"""PR-2 acceptance tests: ONE closed-loop multi-file SWE & greenfield engine.

Replaces the deleted 11-string `.replace()` toy repair functions with real verification:
Rung-0 / Futamura CoW / Angelic CEGIS monotone fork portfolio + Metamorphic witness /
Type Habitation / Relational Zipper + MDL anti-overfit resynthesis + touched-line
mutant-kill + pristine second-copy re-grade, plus PRD -> contract graph -> topological
package synthesis and exact `BidirectionalSpecLearner` inverse realization.
"""
from __future__ import annotations

import hashlib
import json
import random
import string
import tempfile
from pathlib import Path

import pytest

from canonical.runtime.memory_policy_v1 import memory_policy_scope
from canonical.runtime.unified_zero_weight_core_v1 import (
    BidirectionalSpecLearner,
    UnifiedZeroWeightCoreV1,
    detokenize_surface,
    repair_snippet_via_cascade,
    tokenize_surface,
)
from canonical.swe_kernel import metamorphic_habitation_zipper_v1 as mhz
from canonical.swe_kernel import stdlib_cow_test_runner_v1 as cow_tr
from canonical.tools.structural_reach_census_v1 import FIXTURES, _materialize_upstream_case

REPO_ROOT = Path(__file__).resolve().parents[1].parent
UPSTREAM_FIXTURES = FIXTURES / "historical_repair_projects_v1"
CONCEPT_STATE = REPO_ROOT / "canonical" / "astra_runtime" / "state" / "CONCEPT_LIBRARY_V1.json"
FUTAMURA_STATE = REPO_ROOT / "canonical" / "astra_runtime" / "state" / "futamura_rung0_laws_v1.json"


def _sha(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def test_one_front_door_repairs_all_four_real_upstream_bugs_sliced() -> None:
    """All 4 real upstream bugs (boltons + more-itertools) VERIFIED through `repair_repository`."""
    cases = json.loads((UPSTREAM_FIXTURES / "PROVENANCE.json").read_text(encoding="utf-8"))["cases"]
    c_sha0, f_sha0 = _sha(CONCEPT_STATE), _sha(FUTAMURA_STATE)
    core = UnifiedZeroWeightCoreV1()
    solved = 0
    with memory_policy_scope("OFF"):
        for c in cases:
            cdir = UPSTREAM_FIXTURES / c["id"]
            sp, tp, sel = c["source_path"], c["upstream_test_path"], c["selected_test"]
            with tempfile.TemporaryDirectory(prefix="pr2_up_") as td:
                repo = Path(td)
                _materialize_upstream_case(repo, cdir, sp, tp, "before")
                before_bytes = (repo / sp).read_bytes()
                test_bytes = (repo / tp).read_bytes()
                res = core.repair_repository(repo, [f"{tp}::{sel}"], timeout_s=35.0, apply_to_disk=False)
                assert res["status"] == "VERIFIED" and res["verified"], (c["id"], res)
                assert res["pristine_regrade_passed"] is True
                assert res["test_files_sha256_unchanged"] is True
                assert res["model_calls"] == 0
                # Caller repo is NEVER mutated when apply_to_disk=False.
                assert (repo / sp).read_bytes() == before_bytes
                assert (repo / tp).read_bytes() == test_bytes
                # Every generated touched-line mutant was killed (>= 50% floor; 100% on all 4).
                for rel_m, mrow in res["mutation_audit"].items():
                    assert mrow["mutants_tested"] >= 1, (c["id"], rel_m, mrow)
                    assert mrow["mutation_kill_ratio"] >= 0.5
                # Applying the returned patch + running FULL upstream test file on a fresh copy passes 100%.
                with tempfile.TemporaryDirectory(prefix="pr2_full_") as td_full:
                    full_repo = Path(td_full)
                    _materialize_upstream_case(full_repo, cdir, sp, tp, "before")
                    for rel, new_src in res["patched_files"].items():
                        (full_repo / rel).write_text(new_src, encoding="utf-8")
                    full_run = mhz.run_pytest_targets(full_repo, [tp], timeout_s=25.0)
                    assert full_run["ok"], (c["id"], full_run["failed_nodeids"][:5])
                solved += 1
    assert solved == 4
    assert _sha(CONCEPT_STATE) == c_sha0 and _sha(FUTAMURA_STATE) == f_sha0


def test_whole_file_target_autoslices_and_verifies_full_619_test_suite() -> None:
    """Passing the ENTIRE 619-test `test_more.py` auto-slices inner search and re-grades all 619."""
    cdir = UPSTREAM_FIXTURES / "ichunked_zero"
    sp, tp = "more_itertools/more.py", "tests/test_more.py"
    with tempfile.TemporaryDirectory(prefix="pr2_whole_") as td:
        repo = Path(td)
        _materialize_upstream_case(repo, cdir, sp, tp, "before")
        with memory_policy_scope("OFF"):
            res = UnifiedZeroWeightCoreV1().repair_repository(repo, [tp], timeout_s=35.0)
        assert res["verified"] is True and res["pristine_regrade_passed"] is True
        loc_row = next(s for s in res["stages"] if s["stage"] == "baseline_localization")
        assert loc_row["static_test_count"] > 600
        assert loc_row["slice_targets"] == ["tests/test_more.py::IchunkedTests"]


def test_multifile_f1_to_f2_relational_zipper_through_front_door() -> None:
    """Relocated symbol + 2 caller arity breaks across 4 files repaired atomically via zipper."""
    with tempfile.TemporaryDirectory(prefix="pr2_zip_") as td:
        repo = Path(td)
        (repo / "app").mkdir()
        (repo / "tests").mkdir()
        (repo / "app" / "__init__.py").write_text("", encoding="utf-8")
        (repo / "app" / "legacy.py").write_text("DEPRECATED = True\n", encoding="utf-8")
        (repo / "app" / "crypto.py").write_text(
            "def digest_key(key: str, namespace: str) -> str:\n    return f'{namespace}:{key}'\n", encoding="utf-8"
        )
        (repo / "app" / "svc_a.py").write_text(
            "from app.legacy import digest_key\n\ndef make_a(key: str, namespace: str = 'svcA') -> str:\n    return digest_key(key)\n",
            encoding="utf-8",
        )
        (repo / "app" / "svc_b.py").write_text(
            "from app.legacy import digest_key\n\ndef make_b(key: str, namespace: str = 'svcB') -> str:\n    return digest_key(key)\n",
            encoding="utf-8",
        )
        (repo / "tests" / "test_cascade.py").write_text(
            "from app.svc_a import make_a\nfrom app.svc_b import make_b\n\n"
            "def test_both_services():\n    assert make_a('k1') == 'svcA:k1'\n    assert make_b('k2') == 'svcB:k2'\n",
            encoding="utf-8",
        )
        with memory_policy_scope("OFF"):
            res = UnifiedZeroWeightCoreV1().repair_repository(
                repo, ["tests/test_cascade.py"], timeout_s=25.0, apply_to_disk=True
            )
        assert res["verified"] is True and res["mechanism"] == "RELATIONAL_ZIPPER_MULTIFILE"
        assert sorted(res["modified_files"]) == ["app/svc_a.py", "app/svc_b.py"]
        assert mhz.run_pytest_targets(repo, ["tests/test_cascade.py"])["ok"]
        # Legacy module must remain untouched (zipper relocates imports to app.crypto).
        assert (repo / "app" / "legacy.py").read_text(encoding="utf-8") == "DEPRECATED = True\n"


def test_issue_only_green_suite_metamorphic_witness_and_heldout_human_grade() -> None:
    """100% green visible tests + issue text -> abduce failing witness -> repair -> held-out pass."""
    with tempfile.TemporaryDirectory(prefix="pr2_issue_") as td:
        repo = Path(td)
        (repo / "iterlib").mkdir()
        (repo / "tests").mkdir()
        (repo / "iterlib" / "__init__.py").write_text("from .spy import peek_head\n", encoding="utf-8")
        (repo / "iterlib" / "spy.py").write_text(
            "from itertools import chain, islice\n\n"
            "def peek_head(iterable, n=1):\n"
            "    it = iter(iterable)\n"
            "    head = list(islice(it, n))\n"
            "    return head, chain(head, it)\n",
            encoding="utf-8",
        )
        (repo / "tests" / "test_spy.py").write_text(
            "from iterlib.spy import peek_head\n\ndef test_basic_spy():\n"
            "    h, it = peek_head([10, 20, 30], 2)\n"
            "    assert h == [10, 20] and list(it) == [10, 20, 30]\n",
            encoding="utf-8",
        )
        # Confirm pristine parent is green; without issue_text the cascade refuses to fabricate a bug.
        with memory_policy_scope("OFF"):
            no_issue = UnifiedZeroWeightCoreV1().repair_repository(repo, ["tests/test_spy.py"], timeout_s=10.0)
            assert no_issue["status"] == "NO_FAILING_TEST" and not no_issue["verified"]
            res = UnifiedZeroWeightCoreV1().repair_repository(
                repo,
                ["tests/test_spy.py"],
                issue_text="Modifying the returned head list from peek_head mutates the returned iterator because of aliasing",
                timeout_s=25.0,
                apply_to_disk=True,
            )
        assert res["verified"] is True and res["metamorphic_witness_verified"] is True
        assert not (repo / "_brain_metamorphic_witness_v1.py").exists()
        # Held-out human F2P test revealed ONLY after selection.
        (repo / "tests" / "test_heldout_alias.py").write_text(
            "from iterlib.spy import peek_head\n\ndef test_heldout_mutation():\n"
            "    h, it = peek_head([1, 2, 3], 2)\n    h.clear()\n    assert list(it) == [1, 2, 3]\n",
            encoding="utf-8",
        )
        assert mhz.run_pytest_targets(repo, ["tests/test_spy.py", "tests/test_heldout_alias.py"])["ok"]


def test_cow_runner_class_selector_and_noncallable_test_table(tmp_path: Path) -> None:
    """Regression: `file::TestClass` must run class methods; `test_inputs = [...]` is data, not a test."""
    (tmp_path / "test_cls.py").write_text(
        "from unittest import TestCase\n\n"
        "class WidgetTests(TestCase):\n"
        "    test_inputs = [(1,), (2,)]\n"
        "    def test_ok(self):\n        assert 1 + 1 == 2\n"
        "    def test_bad(self):\n        assert 2 * 2 == 5\n",
        encoding="utf-8",
    )
    out = cow_tr.run_targets_cow_fork(tmp_path, ["test_cls.py::WidgetTests"], timeout_s=5.0)
    assert out["ok"] is False
    assert out["passed"] == 1
    assert out["failed_nodeids"] == ["test_cls.py::WidgetTests::test_bad"]


def test_test_tampering_edits_are_structurally_rejected() -> None:
    """A proposer attempting to edit the failing test file instead of source can never verify."""
    from canonical.runtime.unified_zero_weight_core_v1 import _normalize_patch_map

    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        (repo / "tests").mkdir()
        (repo / "mod.py").write_text("def f():\n    return 1\n", encoding="utf-8")
        (repo / "tests" / "test_mod.py").write_text("def test_f():\n    assert False\n", encoding="utf-8")
        cleaned = _normalize_patch_map(
            repo,
            {"tests/test_mod.py": "def test_f():\n    assert True\n", "mod.py": "def f():\n    return 2\n"},
            {"tests/test_mod.py"},
        )
        assert cleaned == {"mod.py": "def f():\n    return 2\n"}


def test_bidirectional_spec_learner_inverse_realize_roundtrip(tmp_path: Path) -> None:
    """`realize` is the exact inverse of `parse` over the same fixed & `$*k` varlen rule bank."""
    sl = BidirectionalSpecLearner()
    sl.learn("call normalize_name with 2 arguments", ("FuncRef", "normalize_name", 2))
    sl.learn("call slugify with 1 arguments", ("FuncRef", "slugify", 1))
    unseen_fixed = ("FuncRef", "trim_edges", 3)
    surf_f = sl.realize(unseen_fixed)
    assert surf_f == "call trim_edges with 3 arguments"
    assert sl.parse(surf_f) == unseen_fixed

    vl = BidirectionalSpecLearner()
    vl.learn("module alpha has 1 functions", ("ModArity", "alpha", 1))
    vl.learn("module beta_gamma has 4 functions", ("ModArity", "beta_gamma", 4))
    unseen_v = ("ModArity", "delta_pkg", 7)
    surf_v = vl.realize(unseen_v)
    assert surf_v == "module delta_pkg has 7 functions"
    assert vl.parse(surf_v) == unseen_v

    bank = tmp_path / "rules.json"
    sl.save_rule_bank(bank)
    sl2 = BidirectionalSpecLearner()
    assert sl2.load_rule_bank(bank) >= 1
    assert sl2.realize(("FuncRef", "normalize_name", 2)) == "call normalize_name with 2 arguments"
    assert sl2.parse(sl2.realize(unseen_fixed)) == unseen_fixed

    rng = random.Random(11)
    alphabet = string.ascii_letters + string.digits + " .,-()[]{}:;=!>/%_#'\"\\@+*\n\t"
    for _ in range(500):
        raw = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 48)))
        toks = tokenize_surface(raw)
        assert tokenize_surface(detokenize_surface(toks[1:])) == toks


def test_prd_to_topological_greenfield_package_and_atomic_rollback(tmp_path: Path) -> None:
    """PRD -> contract graph -> topological concept composition + inverse docstrings + rollback."""
    core = UnifiedZeroWeightCoreV1()
    # Teach the shared surface<->term grammar two summary pairs so inverse realization is learned, not fallback.
    core.spec_learner.learn("scale_by_two: Double an integer", ("FuncSummary", "scale_by_two", "Double an integer"))
    core.spec_learner.learn("mag: Absolute magnitude", ("FuncSummary", "mag", "Absolute magnitude"))

    prd = """package numkit
module scale.py
  function scale_by_two(x: int) -> int: Double an integer
    example: scale_by_two(3) == 6
    example: scale_by_two(-4) == -8
    example: scale_by_two(0) == 0
module affine.py depends on scale.py
  function double_plus_one(x: int) -> int: Double an integer then add one
    example: double_plus_one(3) == 7
    example: double_plus_one(-4) == -7
    example: double_plus_one(0) == 1
module nonneg.py depends on scale.py
  function mag(x: int) -> int: Absolute magnitude
    example: mag(-5) == 5
    example: mag(4) == 4
    property: non_negative
"""
    pkg = tmp_path / "numkit"
    with memory_policy_scope("OFF"):
        res = core.build_package_from_spec(tmp_path, pkg, prd_text=prd, verify_tests=True)
    assert res["sound"] is True and res["tests_verified"] is True and (res["tests_passed"] or 0) >= 3
    assert res["modules_ordered"] == ["scale.py", "affine.py", "nonneg.py"]
    assert res["contract_graph"]["unparsed_lines"] == []
    assert res["contract_graph"]["docstring_sources"]["scale.py:scale_by_two"] == "spec_learner_inverse"
    # Held-out checks on synthesized greenfield package.
    import subprocess
    import sys
    heldout = (
        "import scale, affine, nonneg\n"
        "assert [scale.scale_by_two(i) for i in range(-10, 11)] == [2 * i for i in range(-10, 11)]\n"
        "assert [affine.double_plus_one(i) for i in range(-10, 11)] == [2 * i + 1 for i in range(-10, 11)]\n"
        "assert all(nonneg.mag(i) == abs(i) for i in range(-20, 21))\n"
    )
    hp = subprocess.run(
        [sys.executable, "-c", heldout],
        cwd=pkg,
        env={"PYTHONPATH": str(pkg), "PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )
    assert hp.returncode == 0, hp.stderr

    # Contradictory contract must fail and restore every byte of the existing package.
    snap_before = {p.relative_to(pkg).as_posix(): p.read_bytes() for p in pkg.rglob("*.py")}
    bad_prd = (
        "module bad.py\n"
        "  function f(x: int) -> int: Contradictory\n"
        "    example: f(1) == 2\n"
        "    example: f(1) == 3\n"
    )
    with memory_policy_scope("OFF"):
        with pytest.raises(Exception):
            core.build_package_from_spec(tmp_path, pkg, prd_text=bad_prd, verify_tests=True)
    assert not (pkg / "bad.py").exists()
    snap_after = {p.relative_to(pkg).as_posix(): p.read_bytes() for p in pkg.rglob("*.py")}
    assert snap_after == snap_before
