"""Tests for the three JIT-library instruments.

These tests check the instruments compute what they claim (a hand-checkable case where
the answer is obvious), not that the mission is achieved.  Two of the three instruments
currently return results that *falsify* the architecture they were built to test; a test
that made them look successful would be the defect this project keeps paying for.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


jit = load("jit_tok", "canonical/tools/jit_token_library_probe_v1.py")
dep = load("lib_depth", "canonical/tools/library_buys_depth_probe_v1.py")
cmp_ = load("lib_compress", "canonical/tools/jit_library_compression_probe_v1.py")


def _t(kind, ntok, *kids):
    return (kind, ntok, tuple(kids))


def test_first_order_token_compression_is_hand_checkable():
    """Four identical 5-token shapes in one corpus.
    before = 20, after = 4 calls x 2 + 5 library = 13, so k = 20/13 = 1.538."""
    shape = _t("Call", 5, _t("Name", 1), _t("Name", 1))
    corpus = [_t("Module", 5, shape) for _ in range(4)]
    curve, names, cur = jit.learn_library(corpus, iters=3)
    assert len(curve) == 1, curve
    assert curve[0]["tokens"] == 5
    assert curve[0]["uses"] == 4
    after = sum(x[1] for x in cur)
    assert after == 4 * jit.CALL_COST
    assert curve[0]["net_gain"] == 4 * (5 - jit.CALL_COST) - 5 == 7


def test_a_shape_used_once_is_never_learned():
    """MDL, not greed: an abstraction used once only makes the corpus bigger."""
    shape = _t("Call", 6, _t("Name", 1), _t("Name", 1))
    corpus = [_t("Module", 6, shape)]
    curve, names, cur = jit.learn_library(corpus, iters=3)
    assert curve == []


def test_holes_bind_program_local_repeats_not_names():
    """`f(x)` and `f(y)` must share one shape; the hole is the repeated subterm."""
    # one 5-token subterm, written twice: that is what a hole may bind
    sub = _t("Call", 5, _t("Name", 1), _t("Name", 1))
    prog = _t("Module", 10, sub, sub)
    bound, order = jit.bind_holes(prog)
    assert len(order) == 1, order
    keys = [jit.subtree_key(u) for u in jit._preorder(bound)]
    assert ("HOLE", ()) in keys
    # a bound subterm is ONE token, not its five: that is the whole compression
    hole = [u for u in jit._preorder(bound) if u[0] == "HOLE"][0]
    assert hole[1] == jit.HOLE_COST == 1


def test_depth_solver_finds_a_named_program_and_reports_its_budget():
    """The solver's minimum budget must equal the program's own node count when the
    program is the only thing that fits."""
    t = {"id": "rev", "inputs": [[3, 1, 2]],
         "target": (tuple(reversed((3, 1, 2))),)}
    dep.ALLOW_LIB = False
    dep.LIBRARY.clear()
    b, sol = dep.min_budget(t, cap=5)
    assert sol is not None
    assert b == 2
    assert dep.render(sol) == "rev(input)"


def test_collapse_charges_every_use_one_call():
    """A collapse must charge CALL_COST at every site, not at the first site only."""
    shape = _t("Call", 5, _t("Name", 1), _t("Name", 1))
    corpus = _t("Module", 10, shape, shape)
    key = jit.subtree_key(shape)
    collapsed = jit._collapse(corpus, key, 0)
    calls = [u for u in jit._preorder(collapsed) if u[0] == "CALL0"]
    assert len(calls) == 2
    assert all(c[1] == jit.CALL_COST for c in calls)


def test_compression_probe_counts_a_library_its_own_size():
    """The first-order probe must charge the library, or it can always 'win'."""
    shape = ("Call", (("Name", ()), ("Name", ())))
    assert cmp_.size_of(shape) == 3
    # a learned abstraction is one node, never re-counted at its full size
    assert cmp_.size_of(("LIB", 0)) == 1
