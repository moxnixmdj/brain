#!/usr/bin/env python3
"""The repair ceiling census measures something that could be wrong.

Each test can fail for a reason a person would call a defect (a stale fixture, a
broken oracle, an operator family that no longer matches its name), never because
the numbers moved.
"""
from __future__ import annotations

import json
import pathlib

from canonical.tools import repair_ceiling_census_20261203_v1 as census


def test_one_line_census_counts_are_internally_consistent() -> None:
    report = census.one_line_census()
    assert report["tasks"] > 50, "corpus shrank: the census would be measuring nothing"
    assert report["hunks"] > 0
    # every counted hunk is either a single-line replacement or a multi-line replacement
    assert report["single_line_replace_hunks"] <= report["hunks"]
    assert report["expression_covered"] <= report["single_line_replace_hunks"]
    covered = report["expression_covered"]
    single = report["single_line_replace_hunks"]
    assert abs(report["expression_coverage"] - covered / single) < 1e-3
    # a family that fires zero times is a rule with no evidence behind it
    assert all(v > 0 for v in report["family_hits"].values())


def test_operator_families_are_classes_not_task_names() -> None:
    """A family must fire on a *shape*, so the same family fires on a fresh instance."""
    flip = dict(census._OPERATOR_FAMILIES)["comparison_operator_flip"]
    assert flip("if val > 2 ** len_:", "if val >= 2 ** len_:")
    assert flip("if abs_bytes <= next_size:", "if abs_bytes < next_size:")
    assert flip("if a < b:", "if a >= b:")
    assert not flip("if a > b:", "if a > b:")
    anchor = dict(census._OPERATOR_FAMILIES)["regex_anchor_to_end_of_string"]
    assert anchor('re.compile(r"(\\d+)(.*)$")', 're.compile(r"(\\d+)(.*)\\Z")')
    assert not anchor('re.compile(r"(\\d+)(.*)$")', 're.compile(r"(\\d+)(.*)$")')


def test_ground_truth_edit_is_read_from_the_real_diff_not_from_a_label() -> None:
    before = "def f(x):\n    return x > 2\n"
    after = "def f(x):\n    return x >= 2\n"
    edit = census._ground_truth_edit(before, after)
    assert edit is not None
    assert edit["kind"] == "replace"
    assert edit["before_line"] == 2
    assert census._ground_truth_edit(before, before) is None


def test_staged_fixture_is_importable_and_runnable_by_the_oracle() -> None:
    import tempfile

    prov = json.loads((census.FIXTURES / "PROVENANCE.json").read_text(encoding="utf-8"))
    meta = [c for c in prov["cases"] if c["id"] == "bits_capacity"][0]
    with tempfile.TemporaryDirectory() as td:
        staged = census._stage("bits_capacity", meta, pathlib.Path(td))
        result = census._oracle(staged["repo"], [staged["test_target"]], timeout_s=30.0)
    # The fixture is a real bug: if this is GREEN the fixture or the oracle is wrong.
    assert result["status"] == "RED"
    assert result["failed"]


def test_latency_is_measured_and_positive() -> None:
    report = census.latency(repeats=2)
    assert report["cases"], "no case measured"
    assert all(row["median_ms"] > 0 for row in report["cases"])
    assert report["median_of_medians_ms"] > 0
