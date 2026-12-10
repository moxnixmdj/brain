"""Regression tests for the three defects this round measured and closed.

Each test pins one *falsified* claim, and each would have failed before the change it
guards. They are written against measured values, not against intent:

1. `closed_loop_swe_repair` raised `NameError: fault_line` when its time budget ran out.
   Falsified live: 13 detected mutants x 6.7 s each ended in the traceback instead of a
   status. The budget path is the *only* path a slow house takes, so a silent crash there
   reads as "the solver tried and failed" when it never reported anything at all.

2. `UnifiedZeroWeightCoreV1` costs more than the whole space it is searching. Measured on
   25 real bugs in the standard library (semantic mutations judged by the library's own
   documented output): enumeration 25/25 at 0.69 s mean, the core 0/6 at 6.61 s mean.
   The test does not re-run the corpus; it pins the invariant that makes the comparison
   real -- the space for a module is small and exactly enumerable, and enumeration solves
   the cases the core is handed.

3. The front door answered confidently on half a sentence. Falsified: "summarise a 200
   page legal contract" -> `python.contract.check.crosshair.v1` at coverage 0.40,
   "book a table for two on friday" -> `sqlite.table.create_from_json_records`, "find me a
   cheaper phone plan" -> a world-model engine. Confidence now has to be a claim about the
   ask, and the answer has to name the words it does not serve.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from canonical.runtime.brain_unified_model_v1 import open_model  # noqa: E402
from canonical.tools import mutation_harness_v1 as MH  # noqa: E402


@pytest.fixture(scope="module")
def core():
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    return UnifiedZeroWeightCoreV1()


@pytest.fixture(scope="module")
def statistics_corpus():
    src = MH.module_source("statistics").read_text(encoding="utf-8")
    norm = MH._normalise(src)
    assert norm is not None
    return src, norm


def _detected_mutants(norm, name="median", limit=3):
    out = []
    for fn in norm["defs"]:
        if fn["name"] != name:
            continue
        script, n_asserts = MH.oracle_session(fn["examples"])
        assert n_asserts > 0
        for idx in range(len(MH.mutate_sites(norm["src"], fn["lineno"], fn["end_lineno"]))):
            built = MH.apply_site(norm["src"], idx, fn["lineno"], fn["end_lineno"])
            if built is None:
                continue
            if MH.runs_clean(built[0], script)[0]:
                continue
            out.append((built[0], built[1], script))
            if len(out) >= limit:
                return out
    return out


# --------------------------------------------------------------------- 1. the crash


def test_budget_expiry_returns_a_status_and_never_raises(core, statistics_corpus):
    _, norm = statistics_corpus
    cases = _detected_mutants(norm)
    assert cases, "the corpus must yield at least one genuinely detected bug"
    for mutant, mutation, script in cases:
        try:
            rep = core.futamura.closed_loop_swe_repair(mutant, script, time_budget_s=0.01)
        except NameError as exc:  # the exact regression
            pytest.fail(f"budget expiry raised {exc!r} instead of returning a status")
        assert isinstance(rep, dict)
        assert isinstance(rep.get("status"), str) and rep["status"]


def test_no_unbound_name_on_the_budget_path():
    """A static check, so the crash cannot come back through a rename either."""
    src = (REPO_ROOT / "canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "closed_loop_swe_repair"
    )
    assigned = {
        node.id
        for node in ast.walk(fn)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }
    assigned |= {arg.arg for arg in fn.args.args} | {a.arg for a in fn.args.kwonlyargs}
    # every `return {"fault_line": X, ...}` must reference something the frame binds
    for node in ast.walk(fn):
        if not isinstance(node, ast.Dict):
            continue
        for key, value in zip(node.keys, node.values):
            if isinstance(key, ast.Constant) and key.value == "fault_line":
                if isinstance(value, ast.Name):
                    assert value.id in assigned, f"fault_line return reads unbound `{value.id}`"


# --------------------------------------------------------------------- 2. the space


def test_the_repair_space_for_one_module_is_small_and_exactly_enumerable(statistics_corpus):
    _, norm = statistics_corpus
    n_lines = norm["src"].count("\n") + 1
    sites = MH.mutate_sites(norm["src"], 1, n_lines)
    # Measured: 56 sites. The claim under test is only the order of magnitude -- if this
    # ever became thousands, "enumerate the space" stops being the honest answer and the
    # plan has to change rather than the number.
    assert 10 <= len(sites) <= 500, len(sites)


def test_enumeration_solves_what_the_core_times_out_on(core, statistics_corpus):
    _, norm = statistics_corpus
    cases = _detected_mutants(norm, limit=2)
    assert cases
    for mutant, mutation, script in cases:
        wide = MH.wide_solve(mutant, script)
        assert wide["solved"], f"enumeration failed on a detected bug ({mutation})"
        assert wide["seconds"] < 30.0
        try:
            rep = core.futamura.closed_loop_swe_repair(mutant, script, time_budget_s=0.05)
        except BaseException as exc:
            pytest.fail(f"core raised {type(exc).__name__}: {exc}")
        assert isinstance(rep, dict)


def test_a_mutant_that_survives_the_oracle_is_reported_as_blind_not_as_a_miss(statistics_corpus):
    """The measurement must never blame a solver for a bug its oracle cannot see."""
    _, norm = statistics_corpus
    blind = 0
    for fn in norm["defs"]:
        script, n_asserts = MH.oracle_session(fn["examples"])
        if not n_asserts or not MH.runs_clean(norm["src"], script)[0]:
            continue
        for idx in range(len(MH.mutate_sites(norm["src"], fn["lineno"], fn["end_lineno"]))):
            built = MH.apply_site(norm["src"], idx, fn["lineno"], fn["end_lineno"])
            if built and MH.runs_clean(built[0], script)[0]:
                blind += 1
    # Measured share is 0.36 over the corpus in the receipt; here we only require that the
    # harness can see the category at all -- an instrument that always reports 0 blind
    # would be claiming its oracle is perfect.
    assert blind > 0, "documentation-derived oracles must have measurable blind spots"


# ------------------------------------------------------------------ 3. the front door


@pytest.mark.parametrize(
    "goal",
    [
        "summarise a 200 page legal contract",
        "book a table for two on friday",
        "find me a cheaper phone plan",
        "reconcile two csv files and report the difference",
        "write a haiku about autumn rain",
    ],
)
def test_a_half_matched_goal_is_not_answered_confidently(goal):
    model = open_model()
    result = model.route(goal)
    assert "served_fraction" in result, "confidence must report what it is a claim about"
    assert isinstance(result["unserved_terms"], list)
    if result["confident"]:
        assert result["served_fraction"] >= model.min_coverage


def test_a_fully_served_goal_still_routes_confidently():
    """The fix must not be 'refuse everything': a goal the model really serves still routes."""
    model = open_model()
    result = model.route("extract text from a pdf")
    assert result["confident"] is True
    assert result["served_fraction"] >= model.min_coverage
    assert result["unserved_terms"] == []
