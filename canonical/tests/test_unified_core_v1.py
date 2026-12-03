"""Regression tests for unified_core_v1: 5 organs, one loop, zero weights.

Measures the REAL baseline on complete fixtures (bits_capacity, unit_boundary).
The ichunked/chunked fixtures are incomplete in-sandbox (missing more.py) and
are asserted UNMEASURABLE, not passed — never cite them as wins.
"""
import pathlib
import subprocess
import sys
import tempfile

import pytest

from canonical.swe_kernel.unified_core_v1 import gate_verdict, self_check, solve

FIXTURES = pathlib.Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "historical_repair_projects_v1"

LAYOUTS = {
    "bits_capacity": ("boltons/mathutils.py", "boltons/__init__.py"),
    "unit_boundary": ("boltons/strutils.py", "boltons/__init__.py"),
}


def test_all_five_organs_wired():
    sc = self_check()
    assert sc["all_wired"] is True
    assert sc["organs_wired"] == 5
    assert sc["organs_total"] == 5


def test_gate_commit_and_probe():
    assert gate_verdict(evidence=[100.0])["verdict"] == "COMMIT"
    assert gate_verdict(evidence=[1.0])["verdict"] == "PROBE"


def test_out_of_domain_fails_closed():
    r = solve("/tmp", "nonexistent_test.py")
    assert r["solved"] is False
    assert r["reason"] == "GOAL_NOT_REPRESENTED_IN_MODEL__FAIL_CLOSED"
    assert r["model_calls"] == 0


@pytest.mark.parametrize("name", ["bits_capacity", "unit_boundary"])
def test_real_fixture_repair_zero_model(name):
    modpath, initpath = LAYOUTS[name]
    src = FIXTURES / name
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        (td / initpath).parent.mkdir(parents=True, exist_ok=True)
        (td / modpath).write_text((src / "before.py").read_text())
        (td / initpath).write_text("")
        (td / "test_upstream.py").write_text((src / "upstream_tests.txt").read_text())
        pre = subprocess.run(
            [sys.executable, "-m", "pytest", "test_upstream.py", "-x", "-q"],
            cwd=td, capture_output=True, text=True, timeout=60,
        )
        assert pre.returncode == 1, f"{name} fixture must start failing (pre_rc=1)"
        r = solve(td, "test_upstream.py", issue_text="Fix boundary bug", timeout_s=45.0)
        assert r["solved"] is True, f"{name} must be repaired"
        assert r["gate"]["verdict"] == "COMMIT"
        assert r["model_calls"] == 0
        assert r["spend_usd"] == 0.0
        post = subprocess.run(
            [sys.executable, "-m", "pytest", "test_upstream.py", "-x", "-q"],
            cwd=td, capture_output=True, text=True, timeout=60,
        )
        assert post.returncode == 0, f"{name} must pass after repair (post_rc=0)"


def test_incomplete_fixtures_are_unmeasurable_not_passed():
    """ichunked/chunked fixtures lack more.py in-sandbox: assert, don't claim."""
    for name in ("ichunked_zero", "chunked_even_zero"):
        src = FIXTURES / name
        assert (src / "before.py").exists()
        # init.py imports .more which is absent -> collection error by construction
        assert "from .more import" in (src / "init.py").read_text()
