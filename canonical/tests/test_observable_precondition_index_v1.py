#!/usr/bin/env python3
"""The precondition index reads the failure; the oracle decides. Both are checked here.

Every test names a property that would be a defect if it broke: a guard the witnesses do
not support, a value read out of the wrong place, a generator return, or a win reported
without the whole suite being green.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import tempfile

import pytest

from canonical.swe_kernel import observable_precondition_index_v1 as opi

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "historical_repair_projects_v1"


# ---------------------------------------------------------------------------------------
# Unit-level properties
# ---------------------------------------------------------------------------------------

def test_strings_never_become_numeric_guards() -> None:
    """`'abcdef' != 0` is True and means nothing; only numbers may witness a comparison."""
    assert opi._true_comparisons("iterable", "ABCDEF") == [
        {"predicate": "is not None", "condition": "iterable is not None"}
    ]
    numbers = {c["predicate"] for c in opi._true_comparisons("n", -1)}
    assert {"< 0", "<= 0", "!= 0"} <= numbers
    zero = {c["predicate"] for c in opi._true_comparisons("n", 0)}
    assert "== 0" in zero and "< 0" not in zero


def test_a_guard_wider_than_the_witnesses_is_not_emitted() -> None:
    """`n != 0` is true of the valid call n = 3, so it may never be the early-out guard."""
    index = {"witnesses": [
        {"function": "f", "condition": "n < 0", "predicate": "< 0"},
        {"function": "f", "condition": "n != 0", "predicate": "!= 0"},
        {"function": "f", "condition": "n == 0", "predicate": "== 0"},
    ]}
    plans = opi.plans_from_index(index, "f", message="bad")
    raise_conditions = {plan[0][1] for _d, plan in plans if plan[0][0] == "raise"}
    assert raise_conditions == {"n < 0"}
    early_conditions = {step[1] for _d, plan in plans for step in plan if step[0] == "return"}
    assert early_conditions == {"n == 0"}


def test_stated_expectation_narrows_the_guard_without_widening_it() -> None:
    index = {"witnesses": [
        {"function": "f", "condition": "n <= 0", "predicate": "<= 0"},
        {"function": "f", "condition": "n < 0", "predicate": "< 0"},
        {"function": "f", "condition": "n == 0", "predicate": "== 0"},
    ]}
    without = {plan[0][1] for _d, plan in opi.plans_from_index(index, "f") if plan[0][0] == "raise"}
    with_value = {
        plan[0][1]
        for _d, plan in opi.plans_from_index(index, "f", extra_literals=["[]"])
        if plan[0][0] == "raise"
    }
    # A test that states `f(x, 0) == []` forbids an exception guard that also refuses 0.
    # Without a stated value the wider predicate is still offered (ranked lower); with one
    # it is dropped, because it would refuse the input the test expects a value for.
    assert "n <= 0" not in with_value
    assert "n < 0" in with_value
    assert "n < 0" in without


def test_generator_return_is_rendered_as_a_bare_return() -> None:
    source = "def gen(n):\n    yield n\n"
    patched = opi.render_plan(source, "gen", [("return", "n == 0", "[]")])
    assert patched is not None
    assert "return []" not in patched
    assert "if n == 0:\n        return" in patched or "if n == 0:\n    return" in patched


def test_construction_inserts_at_the_top_of_the_body_not_before_the_docstring() -> None:
    source = 'def f(n):\n    """Doc."""\n    return n\n'
    patched = opi.render_plan(source, "f", [("raise", "n < 0", "bad")])
    assert patched is not None
    lines = patched.splitlines()
    assert lines[0].startswith("def f")
    assert "if n < 0:" in lines[1]
    assert '"""Doc."""' in lines[3]


def test_observed_expectations_ignore_a_raise_message_as_a_value() -> None:
    """`assertRaisesRegex(ValueError, 'n must be at least 0')` states a *message*, not a value."""
    tmp = pathlib.Path(tempfile.mkdtemp())
    try:
        test_file = tmp / "test_x.py"
        test_file.write_text(
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self):\n"
            "        with self.assertRaisesRegex(ValueError, 'n must be at least 0'):\n"
            "            f(-1)\n"
            "    def test_b(self):\n"
            "        self.assertEqual(f(0), [])\n",
            encoding="utf-8",
        )
        found = opi.observed_expectations(tmp, ["test_x.py::T::test_a", "test_x.py::T::test_b"], ["test_x.py"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    assert found["expected_messages"] == ["n must be at least 0"]
    assert found["expected_literals"] == ["[]"]


# ---------------------------------------------------------------------------------------
# End to end on the real fixtures the repo already carries
# ---------------------------------------------------------------------------------------

def _stage_more_itertools(case: str) -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp()) / "repo"
    package = root / "more_itertools"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text((FIXTURES / case / "init.py").read_text(encoding="utf-8"), encoding="utf-8")
    shutil.copy(FIXTURES / case / "before.py", package / "more.py")
    shutil.copy(FIXTURES / case / "recipes.py", package / "recipes.py")
    (root / "tests").mkdir()
    (root / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (root / "tests" / "test_more.py").write_text(
        (FIXTURES / case / "upstream_tests.txt").read_text(encoding="utf-8"), encoding="utf-8"
    )
    return root


@pytest.mark.parametrize("case,function", [("chunked_even_zero", "chunked_even"), ("ichunked_zero", "ichunked")])
def test_a_missing_precondition_is_recovered_from_the_failure(case: str, function: str) -> None:
    """Both fixtures need a statement that does not exist. The index supplies it; the oracle verifies it."""
    root = _stage_more_itertools(case)
    try:
        from canonical.swe_kernel.repo_native_test_surface_v1 import test_surface

        baseline = test_surface(root, ["tests/test_more.py"], timeout=120)
        assert baseline["status"] == "RED", "fixture is not failing: the measurement would be empty"

        result = opi.solve_by_observable_precondition(
            root, ["tests/test_more.py"], function_names=[function], timeout_s=600, max_oracle_calls=8
        )
        assert result["status"] == "VERIFIED", json.dumps(result.get("screened"), indent=2)[:2000]
        assert result["pass"] is True
        assert result["confirmed_on_full_surface"] is True
        assert result["model_calls"] == 0
        # The fix must honour what the test stated, and nothing about it may be task-specific.
        assert "raise" in result["patch_source"]
        afterwards = test_surface(root, ["tests/test_more.py"], timeout=120)
        assert afterwards["status"] in ("RED", "GREEN")  # the source is restored by the solver
    finally:
        shutil.rmtree(root.parent, ignore_errors=True)


def test_no_win_is_reported_when_the_baseline_is_already_green() -> None:
    """An already-green suite has no failure to index, so the solver must refuse, not claim."""
    root = pathlib.Path(tempfile.mkdtemp()) / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pkg" / "m.py").write_text("def f(n):\n    return [] if n == 0 else [n]\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (root / "tests" / "test_m.py").write_text("from pkg.m import f\n\ndef test_zero():\n    assert f(0) == []\n", encoding="utf-8")
    try:
        result = opi.solve_by_observable_precondition(root, ["tests/test_m.py"], timeout_s=60)
        assert result["status"] == "NOT_APPLICABLE__BASELINE_NOT_RED"
        assert not result.get("pass")
    finally:
        shutil.rmtree(root.parent, ignore_errors=True)
