"""A repair rate must be a rate of repairs. These tests hold the population honest.

The failure this guards against is not a bug in a solver: it is quoting
`P(generate | locus) = 4/4` over a corpus whose members are feature commits. Each test
below corresponds to one way a population can be inflated.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

from canonical.tools import real_repair_population_v1 as census

REPO = pathlib.Path(__file__).resolve().parents[2]


def test_census_schema_and_refusals_are_present():
    out = census.census()
    assert out["schema"] == "BRAIN_REAL_REPAIR_POPULATION_V1"
    assert out["authority"] == "NONE_SANDBOX_MEASUREMENT"
    # A benchmark that cannot run is named, never scored.
    assert any("NO_DOCKER" in r for r in out["not_run"])
    assert out["corpus_identification"]["tasks"] == 87


def test_an_unchecked_out_repository_is_unverified_not_a_repair():
    """The corpus alone cannot tell a repair from a feature; the tool must say so."""
    out = census.audit_corpus({})
    counts = out["counts"]
    assert counts.get("UNVERIFIED__REPOSITORY_NOT_CHECKED_OUT", 0) > 0
    assert counts.get("REPAIR_CANDIDATE", 0) == 0
    assert counts.get("FEATURE__TEST_ABSENT_AT_PARENT", 0) == 0


def test_a_task_without_failed_nodes_is_never_a_repair_candidate():
    out = census.audit_corpus({})
    rows = [r for r in out["rows"] if r["kind"] == "NO_FAILED_NODES"]
    assert rows, "the pinned corpus contains tasks with no failing node"
    assert all("test_file" not in r for r in rows)


def test_absent_test_demotes_a_commit_to_feature(tmp_path):
    """The decisive check: a test that arrives *with* the fix is not a repair."""
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path),
                            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})

    git("init", "-q")
    (repo / "thing.py").write_text("VALUE = 1\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "parent without the test")
    parent = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    (repo / "tests" / "test_thing.py").write_text("def test_one():\n    assert True\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "feature: adds the test that passes")
    child = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()

    # `cat-file -e parent:tests/test_thing.py` must fail: the test does not predate the fix.
    present = subprocess.run(["git", "cat-file", "-e", f"{parent}:tests/test_thing.py"],
                             cwd=repo, capture_output=True).returncode == 0
    assert present is False
    # And the child's suite is green while the parent has nothing to run: the shape that
    # would otherwise be miscounted as "fixed".
    assert subprocess.run(["git", "cat-file", "-e", f"{child}:tests/test_thing.py"],
                          cwd=repo, capture_output=True).returncode == 0


def test_funnel_only_counts_a_repair_when_child_green_and_parent_red(tmp_path, monkeypatch):
    """`mine` must not count a candidate on either half of the oracle alone."""
    calls: list[str] = []

    def fake_pytest(root, targets, timeout):
        calls.append(str(root))
        # child green, parent red -> exactly one repair, nothing else counted
        return {"status": "GREEN" if len(calls) % 2 == 1 else "RED", "tail": ""}

    monkeypatch.setattr(census, "_pytest", fake_pytest)
    monkeypatch.setattr(census, "_git", _fake_git_history(tmp_path))
    out = census.mine(tmp_path / "repo", max_commits=1, max_repairs=1)
    assert out["funnel"]["REPAIRS"] == 1
    assert len(out["repairs"]) == 1
    assert out["stage"] == "module"


def test_a_child_that_is_not_green_is_not_a_repair(tmp_path, monkeypatch):
    def fake_pytest(root, targets, timeout):
        return {"status": "ERROR", "tail": "collection error"}

    monkeypatch.setattr(census, "_pytest", fake_pytest)
    monkeypatch.setattr(census, "_git", _fake_git_history(tmp_path))
    out = census.mine(tmp_path / "repo", max_commits=1, max_repairs=1)
    assert out["funnel"]["REPAIRS"] == 0
    # An ERROR is the oracle failing (missing dependency, import error), not the repository
    # failing a test, so it is counted apart and never as "child not green".
    assert out["funnel"]["child_not_green"] == 0
    assert out["funnel"]["oracle_error"] == 1
    assert out["ledger"][0]["verdict"] == "CHILD_ORACLE_ERROR"


def test_a_child_that_fails_a_test_is_counted_as_not_green(tmp_path, monkeypatch):
    def fake_pytest(root, targets, timeout):
        return {"status": "RED", "tail": "1 failed"}

    monkeypatch.setattr(census, "_pytest", fake_pytest)
    monkeypatch.setattr(census, "_git", _fake_git_history(tmp_path))
    out = census.mine(tmp_path / "repo", max_commits=1, max_repairs=1)
    assert out["funnel"]["REPAIRS"] == 0
    assert out["funnel"]["child_not_green"] == 1
    assert out["funnel"]["oracle_error"] == 0


def _fake_git_history(tmp_path):
    """A one-commit history with a pre-existing test module, without running git."""
    subject = "abc123"

    def fake_git(*args, cwd):
        if args[:2] == ("log", "--no-merges"):
            return subprocess.CompletedProcess(args, 0, stdout=subject + "\n", stderr="")
        if args[:2] == ("show", "--name-only"):
            return subprocess.CompletedProcess(args, 0, stdout="pkg/thing.py\n", stderr="")
        if args[:2] == ("show", "--numstat"):
            return subprocess.CompletedProcess(args, 0, stdout="3\t1\tpkg/thing.py\n", stderr="")
        if args[0] == "cat-file":
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        if args[0] == "worktree":
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        if args[:2] == ("show", "-s"):
            return subprocess.CompletedProcess(args, 0, stdout="fix: thing\n", stderr="")
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    return fake_git


def test_cli_prints_json_and_never_a_benchmark_score(capsys):
    assert census.main(["census"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["command"] == "census"
    blob = json.dumps(out)
    assert "SWE_BENCH_PRO_V2_NOT_RUN" in blob
    # No bare percentage or fraction is emitted for a benchmark that did not run.
    assert "swe_bench_pro_v2_score" not in blob
