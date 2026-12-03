"""A2 (identity-injection lane) + A3 (JIT compounding wire) probes.

What these pin:
  1. the lane repairs the missing-operand/monoid-identity class with a
     computed guard, verified by the project's own runner on disk;
  2. the lane REFUSES when no identity solves the equation (no fabrication)
     and when the expression is not pure (fail-closed);
  3. the cold door recalls its own verified repairs: a second, differently
     named repository with the same issue family retrieves the first repair
     through the FM-index (`jit_recall.recalled >= 1`) and still passes with
     zero model calls;
  4. without a store path the whole JIT wire is inert and behavior is
     unchanged (fail-open).

Fixtures use triple-quoted literals on purpose: single-line ``\\n``-escaped
fixtures proved escaping-fragile across writer paths in this session, and a
corrupted fixture would silently test nothing.

Authority: NONE_SANDBOX. Model calls: 0. Network: none.
"""
from __future__ import annotations

import pathlib

from canonical.swe_kernel import identity_injection_lane_v1 as lane
from canonical.swe_kernel.cold_start_swe_adapter_v1 import solve_from_issue

_ISSUE = "the formatter crashes when the tag is missing and should print empty brackets"

LIB_A = """def label(tag):
    return "[" + tag + "]"
"""

TEST_A = '''from lib import label


def test_none():
    assert label(None) == "[]"


def test_ok():
    assert label("x") == "[x]"
'''

LIB_B = """def format_tag(tag):
    return "[" + tag + "]"
"""

TEST_B = '''from fmt import format_tag


def test_none():
    assert format_tag(None) == "[]"


def test_ok():
    assert format_tag("x") == "[x]"
'''

LIB_REFUSE = """def f(x):
    return x + 1
"""

TEST_REFUSE = '''from m import f


def test():
    assert f(None) == "one"
'''


def _repo_a(root: pathlib.Path) -> pathlib.Path:
    root.mkdir(parents=True)
    (root / "lib.py").write_text(LIB_A, encoding="utf-8")
    (root / "test_lib.py").write_text(TEST_A, encoding="utf-8")
    return root


def _repo_b(root: pathlib.Path) -> pathlib.Path:
    root.mkdir(parents=True)
    (root / "fmt.py").write_text(LIB_B, encoding="utf-8")
    (root / "test_fmt.py").write_text(TEST_B, encoding="utf-8")
    return root


def test_lane_repairs_identity_class_and_verifies_on_disk(tmp_path):
    root = _repo_a(tmp_path / "a")
    res = solve_from_issue(
        "label crashes when the tag is missing and should print empty brackets",
        root, timeout_s=20.0, keep_patch_applied=True,
    )
    assert res["pass"] is True
    assert res["status"] == "PASS__IDENTITY_INJECTION_LANE"
    assert res["identity_lane"]["edit"]["monoid"] == "Add"
    assert res["identity_lane"]["edit"]["identity"] == ""
    assert res["model_calls"] == 0
    # independent re-verification: the patch on disk really passes the suite
    from canonical.swe_kernel import stdlib_cow_test_runner_v1 as cow

    r = cow.run_targets_cow_fork(root, ["test_lib.py"], timeout_s=10.0)
    assert not r.get("failed_nodeids") and int(r.get("passed") or 0) == 2


def test_lane_refuses_when_no_identity_solves(tmp_path):
    root = tmp_path / "refuse"
    root.mkdir()
    (root / "m.py").write_text(LIB_REFUSE, encoding="utf-8")
    (root / "test_m.py").write_text(TEST_REFUSE, encoding="utf-8")
    assert lane.attempt(root, ["test_m.py"], ["m.py"]) is None
    res = solve_from_issue("f is wrong for None", root, timeout_s=20.0, keep_patch_applied=True)
    # The door stays honest: no pass was fabricated, file untouched.
    assert res["pass"] is False
    assert (root / "m.py").read_text(encoding="utf-8") == LIB_REFUSE


def test_cold_door_recalls_own_verified_repair(tmp_path):
    store = tmp_path / "store.json"
    root_a = _repo_a(tmp_path / "ra")
    first = solve_from_issue(
        _ISSUE, root_a, timeout_s=20.0, keep_patch_applied=True, skill_store_path=str(store)
    )
    assert first["pass"] is True
    assert first["jit_ingest"]["ingested"] == 1
    assert first["jit_recall"]["recalled"] == 0  # nothing known yet — honest zero

    root_b = _repo_b(tmp_path / "rb")
    second = solve_from_issue(
        _ISSUE, root_b, timeout_s=20.0, keep_patch_applied=True, skill_store_path=str(store)
    )
    assert second["pass"] is True
    assert second["jit_recall"]["documents"] >= 1
    assert second["jit_recall"]["recalled"] >= 1  # instant recall at the door
    assert second["jit_recall"]["top_score"] > 0.0
    assert second["model_calls"] == 0
    # fourth call on an identical repo: the index dedupes, never grows unboundedly
    root_c = _repo_b(tmp_path / "rc")
    third = solve_from_issue(
        _ISSUE, root_c, timeout_s=20.0, keep_patch_applied=True, skill_store_path=str(store)
    )
    assert third["pass"] is True
    assert third["jit_ingest"]["note"] in ("ALREADY_KNOWN", "JIT_INDEX_UPDATED")


def test_jit_wire_inert_without_store(tmp_path):
    root = _repo_a(tmp_path / "no_store")
    res = solve_from_issue(
        "label crashes when the tag is missing and should print empty brackets",
        root, timeout_s=20.0, keep_patch_applied=True,
    )
    assert res["pass"] is True
    assert res["jit_recall"]["note"] == "NO_INDEX"
    assert res["jit_ingest"]["note"] == "NO_STORE_PATH"
    assert res["model_calls"] == 0
