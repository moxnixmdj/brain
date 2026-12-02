"""The ladder is the measure: what it must keep doing, and the three ways it lied first.

Every test here is a failure this instrument made in the session that built it, in the order it
happened. Each one is cheap; each one, uncorrected, produced a number that looked like an engine
result and was not:

  1. **The oracle could not start.** The tool ran under an interpreter without pytest, so every arm
     -- including the ceiling, whose only job is to be 28/28 -- reported zero. A run without an
     oracle is not a measurement, and the tool now refuses instead. The test asserts the refusal
     names the reason, so a later round cannot "fix" it by returning `sys.executable`.

  2. **The re-exec dropped the tree.** The oracle interpreter was re-exec'd without this process's
     `sys.path`, so every engine arm died on `ModuleNotFoundError: canonical` and recorded 0/28 for
     a reason that has nothing to do with the engines. The test asserts the tree is importable
     under the interpreter the arms actually spawn.

  3. **The ceiling was measured on one third of the fix.** The corpus row names one or three source
     files; writing `source_files[0]` only leaves the oracle red, and the naive ceiling is 5/28.
     The test asserts that the naive and full ceilings are different functions, so the 5/28 number
     stays reproducible and the 28/28 number stays the denominator.

  4. **A budget that a number can outlive is not a budget.** A2's in-process thread budget did not
     bound it (a cancelled future keeps its thread and the pool waits), and two sweeps died on one
     slow row. The test asserts A2 runs in a child process with a hard kill.

  5. **A rule that fires everywhere is a claim; a rule that fires somewhere is a measurement.**
     A4 reports `fired` separately from `pass`, and a file with no `raise ... from e` site must
     yield no candidate rather than a no-op write.
"""
from __future__ import annotations

import ast
import importlib.util
import inspect
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
TOOLS = REPO / "canonical" / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import the_ladder_is_the_measure_v1 as subject  # noqa: E402

RECEIPT = REPO / "canonical/verification/BENCH_RECEIPT_LADDER_20261202_V1.json"
CEILING = REPO / "canonical/verification/BENCH_RECEIPT_LADDER_CEILING_20261202_V1.json"


def test_no_oracle_interpreter_is_refused_with_a_sentence_not_a_zero(monkeypatch):
    monkeypatch.setattr(subject, "_can_import_pytest", lambda interpreter: False)
    monkeypatch.setenv("BRAIN_LADDER_PYTHON", "")
    with pytest.raises(SystemExit) as exc:
        subject._oracle_python()
    message = str(exc.value)
    assert "ORACLE_INTERPRETER_UNAVAILABLE" in message
    assert "refusing" in message


def test_the_tree_is_importable_under_the_interpreter_the_arms_spawn(monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "")
    monkeypatch.setattr(sys, "path", [p for p in sys.path if p != str(REPO)])
    subject._prepend_pythonpath(str(REPO))
    import os
    assert str(REPO) in os.environ["PYTHONPATH"].split(os.pathsep)
    assert str(REPO) in sys.path


def test_the_naive_ceiling_and_the_full_ceiling_are_different_functions():
    """5/28 vs 28/28 is a statement about the corpus row, not the engine. Keep them apart."""
    assert "only_named_file" in inspect.signature(subject.arm_a5).parameters
    source = inspect.getsource(subject.arm_a5)
    assert "only_named_file" in source and "source_files" in source
    tree = ast.parse(source)
    branch = [node for node in ast.walk(tree) if isinstance(node, ast.IfExp)]
    assert branch, "the named-file ceiling must be an explicit branch, not a default"


def test_a2_is_bounded_by_a_child_process_not_by_a_thread():
    source = inspect.getsource(subject.arm_a2)
    assert "subprocess.run" in source and "timeout=A2_TASK_BUDGET_S" in source
    assert "ThreadPool" not in source
    assert subject._A2_CHILD.strip().startswith("import json, sys")


def test_a_rule_that_fires_nowhere_yields_no_candidate():
    source = "def f(x):\n    return x + 1\n"
    candidate, sites = subject._generic_raise_chain(source)
    assert (candidate, sites) == (source, 0)
    with_site = (
        "class Boom(ValueError):\n"
        "    pass\n"
        "\n"
        "def f(x):\n"
        "    try:\n"
        "        return int(x)\n"
        "    except ValueError as e:\n"
        "        raise Boom(str(e)) from e\n"
    )
    candidate, sites = subject._generic_raise_chain(with_site)
    assert sites == 1
    assert candidate != with_site
    compile(candidate, "<candidate>", "exec")  # a candidate that does not parse is not a candidate


def test_the_committed_receipts_agree_with_the_document():
    """The prose numbers are read off these files; a hand edit must not move the headline."""
    import json

    full = json.loads(RECEIPT.read_text())
    ceiling = json.loads(CEILING.read_text())
    summary = full["summary"]
    assert summary["tasks"] == 28 and summary["valid_oracle"] == 28
    assert summary["A1_patch_search"] == "0/28"
    assert summary["A2_fast_spine"] == "0/28"
    assert summary["A3_repo_native"] == "0/28"
    assert summary["A4_generic_raise_chain"].startswith("1/28")
    assert summary["A5_ceiling_all_fix_files"] == "28/28"
    assert len(full["rows"]) == 28
    for row in full["rows"]:
        assert row["arms"]["A0"]["rc"] == 1, row["node"]
    assert ceiling["summary"]["A5"]["pass"] == "28/28"
    assert full["model_calls"] == 0 and full["parameters_stored"] == 0
    # the ceiling is the denominator: if it ever drops, every other arm's number is void
    assert ceiling["summary"]["valid"] == ceiling["summary"]["tasks"] == 28


def test_the_tool_declares_its_network_boundary():
    source = pathlib.Path(subject.__file__).read_text()
    assert "git" in source and "github.com" in source
    assert "the only\nnetwork use" in source or "only network" in source or "network use" in source
    assert "authority" in source and "NONE" in source


def test_the_ladder_runs_without_pytest_in_the_tool_itself():
    """The tool must not import pytest: it drives pytest through the oracle interpreter."""
    source = pathlib.Path(subject.__file__).read_text()
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert "pytest" not in imported
