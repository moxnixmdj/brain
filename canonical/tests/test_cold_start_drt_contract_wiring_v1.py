"""The cold-start path must consume the instant-learning DRT contract organ.

Before this wiring, `cold_start_swe_adapter_v1` rebound from raw stopword overlap
alone while `semantic_fm_jit_organ_v1.CompositionalDRTCompiler.compile_issue_to_contract`
-- the organ the five-organ kernel already exposes at the front door as
`compile_issue` -- was never called from the repair path. These probes pin the
wiring, not a repair outcome:

  1. explicit file/symbol names in an issue seed the binding (contract evidence);
  2. fail-open: structural nonsense degrades to the legacy lexical binding;
  3. the JIT spec-fetch flag surfaces when an issue cites an external spec;
  4. the wiring adds zero model calls and never changes legacy binding for
     structure-free issues.

Authority: NONE_SANDBOX. Model calls: 0. Network: none.
"""
from __future__ import annotations

import pathlib

import pytest

from canonical.swe_kernel.cold_start_swe_adapter_v1 import (
    _issue_contract,
    bind_inputs,
    scan_repository,
    solve_from_issue,
)

_REPO_FILES = {
    "lib.py": 'def label(tag):\n    return "[" + tag + "]\n',
    "test_lib.py": (
        "from lib import label\n\n\n"
        "def test_none():\n    assert label(None) == \"[]\"\n\n\n"
        "def test_ok():\n    assert label(\"x\") == \"[x]\"\n"
    ),
}


def _repo(tmp_path: pathlib.Path) -> pathlib.Path:
    root = tmp_path / "repo"
    root.mkdir()
    for rel, content in _REPO_FILES.items():
        (root / rel).write_text(content, encoding="utf-8")
    return root


def test_contract_names_seed_targets(tmp_path):
    root = _repo(tmp_path)
    scan = scan_repository(root)
    issue = "fix `label` in lib.py -- it crashes with KeyError when the tag is missing"
    contract = _issue_contract(issue)
    # The organ captures backticked symbols and exception names natively; its
    # file regex is path-qualified, so bare basenames are adapter-level evidence.
    assert "label" in (contract.get("target_symbols") or ())
    assert "KeyError" in (contract.get("exceptions") or ())
    bound = bind_inputs(issue, root, scan, contract=contract)
    steps = bound["evidence"]["steps"]
    assert "TARGETS_BY_DRT_CONTRACT" in steps
    assert bound["test_targets"][0] == "test_lib.py"


def test_contract_path_names_seed_targets(tmp_path):
    root = tmp_path / "repo_path"
    (root / "src").mkdir(parents=True)
    (root / "src" / "lib.py").write_text('def label(tag):\n    return "[" + tag + "]\n', encoding="utf-8")
    (root / "test_lib.py").write_text(
        "from src.lib import label\n\n\ndef test_none():\n    assert label(None) == \"[]\"\n",
        encoding="utf-8",
    )
    scan = scan_repository(root)
    issue = "fix `label` in src/lib.py -- it crashes when the tag is missing"
    contract = _issue_contract(issue)
    assert "src/lib.py" in (contract.get("target_files") or ())
    bound = bind_inputs(issue, root, scan, contract=contract)
    assert "TARGETS_BY_DRT_CONTRACT" in bound["evidence"]["steps"]
    assert bound["test_targets"][0] == "test_lib.py"


def test_fail_open_on_structural_nonsense(tmp_path):
    root = _repo(tmp_path)
    scan = scan_repository(root)
    issue = "!!! ??? $$ ^^^ \u00e9\u0301\u4e2d\u6587 " * 3
    contract = _issue_contract(issue)  # must not raise
    bound = bind_inputs(issue, root, scan, contract=contract)
    assert bound["test_targets"], "legacy fallback must still bind a target"
    assert "TARGETS_BY_DRT_CONTRACT" not in bound["evidence"]["steps"]


def test_jit_spec_fetch_flag_surfaces(tmp_path):
    root = _repo(tmp_path)
    res = solve_from_issue(
        "the metadata loader violates PEP 621 and RFC 9110 semantics; see `label` in lib.py",
        root,
        timeout_s=2.0,
    )
    assert res["model_calls"] == 0
    assert res["issue_contract"]["needs_jit_spec_fetch"] is True
    assert res["issue_contract"]["model_calls"] == 0


def test_legacy_parity_and_zero_model_calls(tmp_path):
    root = _repo(tmp_path)
    issue = "f is wrong"
    contract = _issue_contract(issue)
    assert not (contract.get("target_files") or ())
    assert not (contract.get("target_symbols") or ())
    scan = scan_repository(root)
    bound = bind_inputs(issue, root, scan, contract=contract)
    assert bound["evidence"]["steps"]  # legacy lexical evidence still reported
    res = solve_from_issue(issue, root, timeout_s=2.0)
    assert res["model_calls"] == 0
    assert res["issue_contract"]["constraint_count"] == 0


@pytest.mark.parametrize("issue", ["", "a", "```", "```\n>>> ", "\x00\x01", "x" * 5000])
def test_contract_compiler_never_raises(issue):
    contract = _issue_contract(issue)
    assert isinstance(contract, dict)
