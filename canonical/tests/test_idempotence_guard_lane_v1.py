"""A5 probes: the oracle-driven idempotence-guard lane (`idempotence_guard_lane_v1`).

The lane targets the complexity class A4 measured as the cold-repair synthesis
gap: repairs whose fix requires control flow absent from the file, where the
oracle itself exhibits the required behavior on concrete inputs (``f(V) == V``).

Fixtures below are module-level triple-quoted constants on purpose: single-line
escaped literals corrupt through writer paths (see session history) and produce
false lane failures that look like capability gaps.
"""
from __future__ import annotations

import hashlib
import json
import pathlib

from canonical.swe_kernel import idempotence_guard_lane_v1 as lane

LIB = '''\
def plural(word):
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith("es") and word[-3] == "s":
        return word[:-2]
    if word.endswith("s"):
        return word[:-1]
    return word
'''

TEST = '''\
from lib import plural


def test_ss_echoes():
    assert plural("glass") == "glass"
    assert plural("boss") == "boss"


def test_es_strips():
    assert plural("glasses") == "glass"
    assert plural("bosses") == "boss"
'''

TEST_REDLINE = '''\
from lib import plural


def test_ss_echoes():
    assert plural("glass") == "glass"
    assert plural("boss") == "boss"


def test_es_strips():
    assert plural("glasses") == "glass"
    assert plural("bosses") == "boss"


def test_unrelated_red():
    assert 1 + 1 == 3
'''

LIB_LIST = '''\
def scale(x):
    return [x, x * 2]
'''

TEST_LIST = '''\
from lib_list import scale


def test_scaled():
    assert scale(2) == [2.0, 4.0]
'''


def _repo(tmp_path: pathlib.Path, name: str, lib: str, test_src: str, *, lib_name: str = "lib.py") -> pathlib.Path:
    root = tmp_path / name
    root.mkdir()
    (root / lib_name).write_text(lib)
    (root / "test_lib.py").write_text(test_src)
    return root


def test_common_suffix_helper():
    assert lane._common_suffix(["glass", "boss", "Glass", "BOSS"], lower=True) == "ss"
    assert lane._common_suffix(["glass", "boss", "Glass", "BOSS"], lower=False) is None
    assert lane._common_suffix(["kiss", "miss"], lower=False) == "iss"
    assert lane._common_suffix(["ab", "ba"], lower=False) is None


def test_lane_repairs_identity_echo_class_and_never_touches_disk(tmp_path):
    root = _repo(tmp_path, "echo", LIB, TEST)
    before = {p: p.read_bytes() for p in root.rglob("*.py")}
    obligations = lane.parse_identity_obligations({"test_lib.py": TEST})
    assert len(obligations) == 2
    out = lane.attempt(root, ["test_lib.py"], ["lib.py"], timeout_s=10.0)
    assert out is not None and out["pass"] is True
    assert out["status"] == "PASS__IDENTITY_GUARD_LANE"
    # the accepted guard is the GENERAL suffix predicate, not literal enumeration
    assert out["edit"]["kind"] in ("suffix_sensitive", "suffix_insensitive")
    assert "endswith" in out["edit"]["predicate"]
    assert out["model_calls"] == 0
    # the lane verifies through the zero-disk overlay only
    assert all(p.read_bytes() == d for p, d in before.items())


def test_lane_fail_closed_when_suite_cannot_go_green(tmp_path):
    """An unrelated red assertion in the bound suite blocks verification: the
    lane may not claim a repair the runner cannot confirm green."""
    root = _repo(tmp_path, "redline", LIB, TEST_REDLINE)
    before = {p: p.read_bytes() for p in root.rglob("*.py")}
    out = lane.attempt(root, ["test_lib.py"], ["lib.py"], timeout_s=10.0)
    assert out is None
    assert all(p.read_bytes() == d for p, d in before.items())


def test_lane_fail_closed_on_nonscalar_obligations(tmp_path):
    """List/tuple expected values are NOT this class (the measured backoff gap):
    zero identity obligations -> None, never a speculative edit."""
    root = _repo(tmp_path, "listclass", LIB_LIST, TEST_LIST, lib_name="lib_list.py")
    obligations = lane.parse_identity_obligations({"test_lib.py": TEST_LIST})
    assert obligations == []
    out = lane.attempt(root, ["test_lib.py"], ["lib_list.py"], timeout_s=10.0)
    assert out is None


def test_lane_on_real_expansion_fixtures(tmp_path):
    """The A4 expansion fixtures are the real measurement: the identity-echo
    miss is repaired with a generalized guard; the two out-of-class misses stay
    fail-closed (honest gap, not a silent pass)."""
    from canonical.tests.historical_repair_expansion_v1 import (
        build_expansion_case, load_manifest,
    )

    manifest = load_manifest()
    results = {}
    for spec in manifest["cases"]:
        repo = tmp_path / spec["id"]
        case = build_expansion_case(repo, spec, "project")
        proj = case["project"]
        before = {p: p.read_bytes() for p in proj.rglob("*.py")}
        out = lane.attempt(proj, ["test_upstream.py"], [spec["source_path"]], timeout_s=10.0)
        assert all(p.read_bytes() == d for p, d in before.items()), "lane touched disk"
        results[spec["id"]] = None if out is None else {"status": out["status"], "edit": out["edit"]}
    sing = results["singularize_ss"]
    assert sing is not None and sing["status"] == "PASS__IDENTITY_GUARD_LANE"
    assert sing["edit"]["func"] == "singularize"
    assert "endswith" in sing["edit"]["predicate"]  # generalized, not enumerated
    assert results["backoff_factor_one"] is None   # degenerate-parameter class: open gap
    assert results["chunked_negative_n"] is None   # raise-guard class: not this lane


def test_cold_door_guard_lane_repairs_and_crystallizes(tmp_path):
    """Front-door chain: spine exhausts -> A2 finds nothing -> A5 repairs,
    persists the verified patch, and crystallizes it into the JIT index."""
    from canonical.swe_kernel.cold_start_swe_adapter_v1 import solve_from_issue
    from canonical.tests.historical_repair_expansion_v1 import build_expansion_case, load_manifest

    manifest = load_manifest()
    spec = next(c for c in manifest["cases"] if c["id"] == "singularize_ss")
    store = tmp_path / "store.json"
    repo = tmp_path / "door"
    case = build_expansion_case(repo, spec, "project")
    res = solve_from_issue(
        spec["commit_subject"], case["project"], timeout_s=30.0,
        keep_patch_applied=True, skill_store_path=str(store),
    )
    assert res["pass"] is True
    assert res["status"] == "PASS__IDENTITY_GUARD_LANE"
    assert res["model_calls"] == 0
    lane_report = res["identity_lane"]
    assert lane_report is not None and lane_report["status"] == "PASS__IDENTITY_GUARD_LANE"
    assert res["jit_ingest"]["ingested"] == 1  # the repair crystallized, not just applied
    patched = (case["project"] / "boltons/strutils.py").read_text()
    assert "endswith" in patched
    # a second identical call: the index dedupes, never grows unboundedly
    repo2 = tmp_path / "door2"
    case2 = build_expansion_case(repo2, spec, "project")
    res2 = solve_from_issue(
        spec["commit_subject"], case2["project"], timeout_s=30.0,
        keep_patch_applied=True, skill_store_path=str(store),
    )
    assert res2["pass"] is True
    assert res2["jit_ingest"]["note"] in ("ALREADY_KNOWN", "JIT_INDEX_UPDATED")
