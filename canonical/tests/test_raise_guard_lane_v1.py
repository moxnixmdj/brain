"""A6 probes: the oracle-demanded raise-guard lane (`raise_guard_lane_v1`).

The lane targets the class A4/A5 left open: repairs the oracle states as
``assertRaisesRegex(T, msg, ...)`` / ``pytest.raises(T)`` obligations, where the
current implementation does something else. Predicates come from a small generic
family over the observed raise-triggering constants (negative-literal folding
included); the message comes from the obligation, never invented. Compound
obligations (a raise demand conflicting with a value demand on the same
parameter) stay fail-closed — that miss is honest, not hidden.

Fixtures below are module-level triple-quoted constants on purpose: single-line
escaped literals corrupt through writer paths and produce false lane failures.
"""
from __future__ import annotations

import json
import pathlib

from canonical.swe_kernel import raise_guard_lane_v1 as lane

LIB = '''\
def window(items, n):
    if n is None:
        return list(items)
    return list(items)[:n]
'''

TEST_REGEX = '''\
import unittest

from lib import window


class WindowTests(unittest.TestCase):
    def test_negative_raises(self):
        self.assertRaisesRegex(
            ValueError,
            "n must be at least 0",
            lambda: window([1, 2, 3], -1),
        )
'''

TEST_WITH_NONE = '''\
import pytest

from lib import window


def test_negative_raises():
    with pytest.raises(ValueError):
        window([1, 2, 3], -1)


def test_none_returns_all():
    assert window([1, 2, 3], None) == [1, 2, 3]
'''

LIB_RUN = '''\
def run(start, stop, count=None, factor=2.0):
    if count is None:
        count = int((stop - start) / factor) + 1
    return [start + i * factor for i in range(count)]
'''

TEST_COMPOUND = '''\
import pytest

from lib_run import run


def test_values():
    assert run(1, 10, count=5, factor=1.0) == [1.0, 1.0, 1.0, 1.0, 1.0]


def test_degenerate_raises():
    with pytest.raises(ValueError):
        run(1, 10, factor=1.0)
'''

LIB_DOUBLE = '''\
def double(n):
    return n * 2
'''

TEST_LOOP = '''\
import unittest

from lib import double


class LoopTests(unittest.TestCase):
    def test_negative_raises(self):
        for n in (-1, -2):
            with self.assertRaisesRegex(ValueError, "n must be negative"):
                double(n)
'''


def _repo(tmp_path: pathlib.Path, name: str, files: dict[str, str]) -> pathlib.Path:
    root = tmp_path / name
    root.mkdir()
    for rel, content in files.items():
        (root / rel).write_text(content)
    return root


def test_const_number_folds_unary_minus():
    import ast
    neg = ast.parse('f(-1)').body[0].value.args[0]
    pos = ast.parse('f(+2)').body[0].value.args[0]
    bare = ast.parse('f(3)').body[0].value.args[0]
    truth = ast.parse('f(True)').body[0].value.args[0]
    assert lane._const_number(neg) == -1
    assert lane._const_number(pos) == 2
    assert lane._const_number(bare) == 3
    assert lane._const_number(truth) is None  # bools never fold into numbers


def test_loop_variable_obligations_unroll_and_repair(tmp_path):
    """`for n in (-1, -2): assertRaisesRegex(...)` hides the obligation behind a
    loop variable; constant-loop unrolling exposes per-constant obligations and
    the lane repairs the whole class with the oracle's own message. Unrolling is
    fail-closed: else / range / non-constant loops are left as parsed."""
    import ast
    for shape in ("for v in (1, 2):\n    f(v)\nelse:\n    g()",
                  "for v in range(3):\n    f(v)",
                  "for v in xs:\n    f(v)"):
        preserved = [n for n in ast.walk(lane._unroll_constant_loops(ast.parse(shape)))
                     if isinstance(n, ast.For)]
        assert len(preserved) == 1, shape  # not unrolled
    obligations = lane.parse_raise_obligations({"test_lib.py": TEST_LOOP})
    assert len(obligations) == 2  # n=-1 and n=-2
    assert {ob["args"][0][1] for ob in obligations} == {-1, -2}
    root = _repo(tmp_path, "loopvar", {"lib.py": LIB_DOUBLE, "test_lib.py": TEST_LOOP})
    before = {p: p.read_bytes() for p in root.rglob("*.py")}
    out = lane.attempt(root, ["test_lib.py"], ["lib.py"], timeout_s=10.0)
    assert out is not None and out["pass"] is True
    assert out["edit"]["kind"] in ("neg", "neg_nonNone")
    assert out["edit"]["msg"] == "n must be negative"  # the oracle's own message
    assert out["model_calls"] == 0
    assert all(p.read_bytes() == d for p, d in before.items())


def test_lane_repairs_raise_class_and_never_touches_disk(tmp_path):
    root = _repo(tmp_path, "regex_class", {"lib.py": LIB, "test_lib.py": TEST_REGEX})
    before = {p: p.read_bytes() for p in root.rglob("*.py")}
    obligations = lane.parse_raise_obligations({"test_lib.py": TEST_REGEX})
    assert len(obligations) == 1
    ob = obligations[0]
    assert ob["func"] == "window" and ob["exc"] == "ValueError"
    assert ob["msg"] == "n must be at least 0"
    # the -1 literal arrives folded through UnaryOp(USub, Constant(1))
    assert (("pos", 1), -1) in [tuple(a) for a in ob["args"]]
    out = lane.attempt(root, ["test_lib.py"], ["lib.py"], timeout_s=10.0)
    assert out is not None and out["pass"] is True
    assert out["status"] == "PASS__RAISE_GUARD_LANE"
    # the generalized negative predicate wins; the message is the oracle's own
    assert out["edit"]["kind"] in ("neg", "neg_nonNone")
    assert out["edit"]["msg"] == "n must be at least 0"
    assert out["model_calls"] == 0
    assert all(p.read_bytes() == d for p, d in before.items())


def test_none_safe_candidate_wins_when_bounded_suite_exercises_none(tmp_path):
    """`n < 0` crashes the None input the suite exercises; verification rejects
    it and the None-safe variant is accepted instead — the runner decides."""
    root = _repo(tmp_path, "nonenone", {"lib.py": LIB, "test_lib.py": TEST_WITH_NONE})
    out = lane.attempt(root, ["test_lib.py"], ["lib.py"], timeout_s=10.0)
    assert out is not None and out["pass"] is True
    assert out["edit"]["kind"] == "neg_nonNone"
    assert "is not None" in out["edit"]["predicate"]


def test_lane_fail_closed_on_compound_obligations(tmp_path):
    """The measured backoff class: a raise demand conflicting with value
    demands on the same parameters. Every candidate breaks the bound suite;
    the lane returns None instead of claiming a repair."""
    root = _repo(tmp_path, "compound", {"lib_run.py": LIB_RUN, "test_lib.py": TEST_COMPOUND})
    obligations = lane.parse_raise_obligations({"test_lib.py": TEST_COMPOUND})
    assert len(obligations) == 1  # run(1, 10, factor=1.0) inside pytest.raises
    out = lane.attempt(root, ["test_lib.py"], ["lib_run.py"], timeout_s=10.0)
    assert out is None


def test_lane_on_real_expansion_fixtures(tmp_path):
    """The A4 fixtures are the real measurement: the raise-class miss is
    repaired with the oracle's own message; the compound miss stays closed."""
    from canonical.tests.historical_repair_expansion_v1 import (
        build_expansion_case, load_manifest,
    )

    manifest = load_manifest()
    results = {}
    for spec in manifest["cases"]:
        repo = tmp_path / f"real_{spec['id']}"
        case = build_expansion_case(repo, spec, "project")
        proj = case["project"]
        before = {p: p.read_bytes() for p in proj.rglob("*.py")}
        out = lane.attempt(proj, ["test_upstream.py"], [spec["source_path"]], timeout_s=10.0)
        assert all(p.read_bytes() == d for p, d in before.items()), "lane touched disk"
        results[spec["id"]] = None if out is None else {"status": out["status"], "edit": out["edit"]}
    chunk = results["chunked_negative_n"]
    assert chunk is not None and chunk["status"] == "PASS__RAISE_GUARD_LANE"
    assert chunk["edit"]["func"] == "chunked"
    assert chunk["edit"]["msg"] == "n must be at least 0"  # the oracle's own message
    assert results["backoff_factor_one"] is None   # compound class: honest open gap
    assert results["singularize_ss"] is None       # identity class belongs to A5


def test_cold_door_raise_lane_repairs_and_crystallizes(tmp_path):
    """Front-door chain: spine exhausts -> A2/A5 find nothing -> A6 repairs,
    persists the verified patch, and crystallizes it into the JIT index."""
    from canonical.swe_kernel.cold_start_swe_adapter_v1 import solve_from_issue
    from canonical.tests.historical_repair_expansion_v1 import build_expansion_case, load_manifest

    manifest = load_manifest()
    spec = next(c for c in manifest["cases"] if c["id"] == "chunked_negative_n")
    store = tmp_path / "store.json"
    repo = tmp_path / "door"
    case = build_expansion_case(repo, spec, "project")
    res = solve_from_issue(
        spec["commit_subject"], case["project"], timeout_s=60.0,
        keep_patch_applied=True, skill_store_path=str(store),
    )
    assert res["pass"] is True
    assert res["status"] == "PASS__RAISE_GUARD_LANE"
    assert res["model_calls"] == 0
    lane_report = res["identity_lane"]
    assert lane_report is not None and lane_report["status"] == "PASS__RAISE_GUARD_LANE"
    assert res["jit_ingest"]["ingested"] == 1
    patched = (case["project"] / "more_itertools/more.py").read_text()
    assert "raise ValueError('n must be at least 0')" in patched
    repo2 = tmp_path / "door2"
    case2 = build_expansion_case(repo2, spec, "project")
    res2 = solve_from_issue(
        spec["commit_subject"], case2["project"], timeout_s=60.0,
        keep_patch_applied=True, skill_store_path=str(store),
    )
    assert res2["pass"] is True
    assert res2["jit_ingest"]["note"] in ("ALREADY_KNOWN", "JIT_INDEX_UPDATED")
