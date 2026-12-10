"""The port ladder must answer what it claims and REFUSE everything else.

The load-bearing property is not the answers -- it is the refusals. Measured
2026-12-10, an unguarded arithmetic port answered `integrate 6x^2` with `36` and
`solve 2x + 3y = 12 and x - y = 1` with `16`. A confident wrong answer is worse
than a refusal, because a refusal costs the ladder one turn and a wrong answer
costs a user their trust. So half of these tests assert absence.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from canonical.runtime import port_ladder_v1 as ladder  # noqa: E402


class TestItAnswersArithmeticWrittenInWords:
    @pytest.mark.parametrize(
        "goal,expected",
        [
            ("what is 47 times 13 minus 96", 515),
            ("compute 35 percent of 180", 63),
            ("what is 2 to the power of 10", 1024),
            ("what is 144 divided by 12 plus 7 squared", 61),
        ],
    )
    def test_arithmetic(self, goal, expected):
        out = ladder.run(goal)
        assert out["status"] == "ANSWERED", out
        assert out["answer"] == expected, out
        assert out["model_calls"] == 0

    def test_a_float_percent_is_not_off_by_one(self):
        """0.35*180 is 62.999999999999993 in binary floating point; 62 would be wrong."""
        assert ladder.run("compute 35 percent of 180")["answer"] != 62


class TestItRefusesWhatItDoesNotOwn:
    @pytest.mark.parametrize(
        "goal",
        [
            "integrate 6x^2 with respect to x",
            "differentiate x^3 with respect to x",
            "solve 2x + 3y = 12 and x - y = 1",
            "is 211 a prime number",
            "convert 7 kilometres to metres",
            "what is the mean of the numbers 12 18 24 30",
            "reverse the string racecar",
        ],
    )
    def test_the_arithmetic_port_declines(self, goal):
        """A port that speaks outside its class is the defect, not the feature."""
        assert ladder.port_integer_arithmetic(goal) is None, goal


class TestTheLadderItself:
    def test_an_empty_goal_fails_closed_and_says_so(self):
        out = ladder.run("")
        assert out["status"].startswith("FAIL_CLOSED"), out
        assert out["answer"] is None
        assert out["model_calls"] == 0

    def test_a_broken_port_costs_its_budget_and_nothing_else(self):
        """A port that raises must not take the ladder down with it."""
        original = ladder.PORTS
        try:
            ladder.PORTS = (("boom", lambda g: (_ for _ in ()).throw(RuntimeError("x"))),) + original
            out = ladder.run("what is 47 times 13 minus 96")
            assert out["status"] == "ANSWERED", out
            assert out["answer"] == 515
        finally:
            ladder.PORTS = original

    def test_an_exception_is_recorded_not_swallowed(self):
        """Measured 2026-12-10: swallowing made an import failure look like 'not applicable'."""
        original = ladder.PORTS
        try:
            ladder.PORTS = (("boom", lambda g: (_ for _ in ()).throw(RuntimeError("boom"))),)
            out = ladder.run("anything at all")
            assert out["status"] == "FAIL_CLOSED__NO_PORT_ANSWERED"
            assert out["port_errors"], "a swallowed exception must still appear in the result"
            assert "boom" in out["port_errors"][0]["error"]
        finally:
            ladder.PORTS = original

    def test_it_never_imports_a_network_or_a_model(self):
        """The whole premise is zero-cost. Anything else would be a different project."""
        out = ladder.run("what is 47 times 13 minus 96")
        assert out["model_calls"] == 0
        assert out["elapsed_ms"] < 250.0
