"""Tests for the real-distribution repair evaluation and its proposer.

These tests do not need the benchmark checkout: they exercise the grammar and
the measurement machinery on inline fixtures.  The benchmark-dependent paths are
skipped when `.benchmarks/` is absent, and that skip is stated rather than
hidden.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "canonical" / "tools"))

from obe_repair_proposer_v1 import (  # noqa: E402
    Proposer,
    _anchor_lines,
    _is_leaf_statement,
    _mutable_statement,
    _parses,
    _strip_docstrings,
    depth_bounded_expressions,
    grammar_covers,
    harvest_vocabulary,
)

BUGGY = '''
def count_bits(n):
    count = 0
    while n:
        n ^= n - 1
        count += 1
    return count
'''

REFERENCE = '''
def count_bits(n):
    count = 0
    while n:
        n &= n - 1
        count += 1
    return count
'''


def test_docstrings_are_not_defect_sites():
    """A trailing prose block is documentation, not a second changed statement."""
    buggy = BUGGY + '\n"""\ncount the bits\n"""\n'
    stripped = _strip_docstrings(ast.parse(buggy))
    assert not any(
        isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
        and isinstance(s.value.value, str)
        for s in stripped.body
    )


def test_leaf_and_mutable_statements_disagree_on_definitions():
    tree = ast.parse(BUGGY)
    defs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    assert defs, "fixture must contain a function"
    assert not _mutable_statement(defs[0])
    aug = [n for n in ast.walk(tree) if isinstance(n, ast.AugAssign)]
    assert aug and _is_leaf_statement(aug[0])


def test_grammar_expresses_an_operator_swap():
    result = grammar_covers(BUGGY, REFERENCE, include_builtins=True)
    assert result["expressible"] is True
    assert result["changed_sites"] >= 1


def test_grammar_refuses_what_it_cannot_build():
    """A fix that introduces a name the file never uses is not expressible."""
    reference = REFERENCE.replace("count += 1", "count += unseen_helper()")
    result = grammar_covers(BUGGY, reference, include_builtins=False)
    assert result["expressible"] is False
    assert "not derivable" in result["reason"]


def test_coverage_ignores_the_search_budget():
    """Coverage is a membership test: a tiny pool must not change the verdict."""
    generous = grammar_covers(BUGGY, REFERENCE, include_builtins=True)
    assert generous["expressible"] is True
    # The signature accepts and ignores pool-size arguments on purpose.
    again = grammar_covers(BUGGY, REFERENCE, include_builtins=True,
                           max_terms=5, max_candidates_per_site=5)
    assert again["expressible"] is generous["expressible"]


def test_every_candidate_parses():
    proposer = Proposer(max_depth=1, max_terms=60, include_builtins=True)
    seen = 0
    for cand in proposer.candidates(BUGGY, [4]):
        assert _parses(cand.source)
        seen += 1
        if seen > 200:
            break
    assert seen > 0


def test_a_missing_line_anchors_at_the_preceding_statement():
    assert _anchor_lines([9], [2, 4, 6]) == [6]
    assert _anchor_lines([4], [2, 4, 6]) == [4]
    assert _anchor_lines([1], [2, 4, 6]) == [2]


def test_expression_pool_contains_language_literals():
    vocab = harvest_vocabulary(ast.parse(BUGGY))
    pool = depth_bounded_expressions(vocab, max_depth=1, max_terms=400)
    dumps = {ast.dump(e) for e in pool}
    assert ast.dump(ast.List(elts=[], ctx=ast.Load())) in dumps


def test_structural_mutations_precede_the_vocabulary_pool():
    """Cheap edits first, or the pool exhausts the budget before they are tried."""
    proposer = Proposer(max_depth=1, max_terms=400, include_builtins=True)
    rules = [c.rule for c in proposer.candidates(BUGGY, [4])]
    assert rules, "no candidates produced"
    first_pool = next((i for i, r in enumerate(rules) if r.startswith("pool:")), len(rules))
    first_struct = next((i for i, r in enumerate(rules) if r.startswith("struct:")), len(rules))
    assert first_struct < first_pool


def test_candidates_are_offered_round_robin_across_sites():
    proposer = Proposer(max_depth=1, max_terms=60, include_builtins=True)
    lines = [c.line for c in proposer.candidates(BUGGY, [3, 4, 5, 6])]
    assert len(set(lines)) > 1, "every candidate came from one site"


BENCH = ROOT / ".benchmarks" / "QuixBugs-master"


@pytest.mark.skipif(not BENCH.exists(), reason="benchmark checkout absent (.benchmarks/ is gitignored)")
def test_benchmark_loader_finds_forty_tasks():
    from real_repair_eval_v1 import load_tasks

    tasks = load_tasks(BENCH)
    assert len(tasks) == 40
    assert all(t.reference for t in tasks)
