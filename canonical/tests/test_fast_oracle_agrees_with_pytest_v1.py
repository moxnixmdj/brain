"""The fast oracle must agree with the real one, or it is not an oracle.

Every test here is a false-failure mode that was actually observed on a real repository
(`pypa/packaging`, whose suite pytest reports as 64,650 passed) and then removed:

    44 false failures   parametrized tests called with no arguments
    60 false failures   class-level `@pytest.mark.parametrize` ignored
    17 false failures   test-module classes could not be pickled
    13 false failures   an unsupplied fixture became a TypeError
   129 false failures   a monkeypatched global was never undone
     2 false failures   `pytest.skip()` counted as a failure

A wrong oracle is worse than a slow one: it makes raising `P(bind)` look like progress.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

from canonical.swe_kernel import stdlib_cow_test_runner_v1 as runner


def _suite(tmp_path: pathlib.Path, files: dict[str, str], targets: list[str]) -> dict:
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return runner.run_targets_cow_fork(tmp_path, targets, timeout_s=60, capture_frames=True)


def _unsupported(result: dict) -> set[str]:
    frames = result.get("failure_frames") or {}
    return {k for k, v in frames.items()
            if v and isinstance(v[0], dict) and "unsupported" in v[0]}


def _real_failures(result: dict) -> list[str]:
    return [n for n in (result.get("failed_nodeids") or []) if n not in _unsupported(result)]


def test_parametrized_test_is_run_once_per_case_not_called_with_no_arguments(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "def double(x):\n    return x * 2\n",
                               "tests/test_mod.py": (
                                   "import pytest\n"
                                   "from pkg.mod import double\n\n\n"
                                   "@pytest.mark.parametrize('value,expected', [(2, 4), (3, 6)])\n"
                                   "def test_double(value, expected):\n"
                                   "    assert double(value) == expected\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert len(result["passed_nodeids"]) == 2


def test_stacked_parametrize_marks_multiply_instead_of_overwriting(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "def add(a, b):\n    return a + b\n",
                               "tests/test_mod.py": (
                                   "import pytest\n"
                                   "from pkg.mod import add\n\n\n"
                                   "@pytest.mark.parametrize('a', [1, 2])\n"
                                   "@pytest.mark.parametrize('b', [10, 20])\n"
                                   "def test_add(a, b):\n"
                                   "    assert add(a, b) == a + b\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert len(result["passed_nodeids"]) == 4


def test_class_level_parametrize_is_applied_to_every_method(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "def add(a, b):\n    return a + b\n",
                               "tests/test_mod.py": (
                                   "import pytest\n"
                                   "from pkg.mod import add\n\n\n"
                                   "@pytest.mark.parametrize('n', [1, 2, 3])\n"
                                   "class TestAdd:\n"
                                   "    def test_one(self, n):\n"
                                   "        assert add(n, 0) == n\n"
                                   "    def test_two(self, n):\n"
                                   "        assert add(0, n) == n\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert len(result["passed_nodeids"]) == 6


def test_a_class_defined_in_a_test_module_can_be_pickled(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "VALUE = 1\n",
                               "tests/test_mod.py": (
                                   "import pickle\n\n\n"
                                   "class Thing:\n"
                                   "    def __init__(self, n):\n"
                                   "        self.n = n\n\n\n"
                                   "def test_roundtrip():\n"
                                   "    assert pickle.loads(pickle.dumps(Thing(3))).n == 3\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []


def test_an_unsupplied_fixture_is_unsupported_not_a_failure(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "VALUE = 1\n",
                               "tests/test_mod.py": (
                                   "def test_needs_a_plugin_fixture(some_fixture):\n"
                                   "    assert some_fixture\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert _unsupported(result) == {"tests/test_mod.py::test_needs_a_plugin_fixture"}


def test_a_module_fixture_is_supplied(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "def triple(x):\n    return 3 * x\n",
                               "tests/test_mod.py": (
                                   "import pytest\n"
                                   "from pkg.mod import triple\n\n\n"
                                   "@pytest.fixture(params=[1, 2])\n"
                                   "def factor(request):\n"
                                   "    return request.param\n\n\n"
                                   "def test_triple(factor):\n"
                                   "    assert triple(factor) == 3 * factor\n")},
                        ["tests/test_mod.py"])
    # `request.param` variants are not enumerated by this runner; the honest outcome is a
    # refusal, and the reason this test exists is that it must never be a fake failure.
    assert _real_failures(result) == []


def test_monkeypatch_is_undone_so_the_next_test_is_unaffected(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "def value():\n    return 1\n",
                               "tests/test_mod.py": (
                                   "import pkg.mod as mod\n\n\n"
                                   "def test_patches(monkeypatch):\n"
                                   "    monkeypatch.setattr(mod, 'value', lambda: 2)\n"
                                   "    assert mod.value() == 2\n\n\n"
                                   "def test_after():\n"
                                   "    assert mod.value() == 1\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert len(result["passed_nodeids"]) == 2


def test_a_skip_is_not_a_failure(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "VALUE = 1\n",
                               "tests/test_mod.py": (
                                   "import pytest\n\n\n"
                                   "def test_skipped():\n"
                                   "    pytest.skip('needs a newer interpreter')\n\n\n"
                                   "def test_runs():\n"
                                   "    assert True\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert result["skipped_nodeids"] == ["tests/test_mod.py::test_skipped"]


def test_a_real_failure_is_still_reported_as_a_failure(tmp_path):
    """The refusals above must not have turned the oracle into one that never says no."""
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "def double(x):\n    return x + 1\n",
                               "tests/test_mod.py": (
                                   "import pytest\n"
                                   "from pkg.mod import double\n\n\n"
                                   "@pytest.mark.parametrize('value', [2, 3])\n"
                                   "def test_double(value):\n"
                                   "    assert double(value) == 2 * value\n")},
                        ["tests/test_mod.py"])
    assert sorted(_real_failures(result)) == ["tests/test_mod.py::test_double[2]",
                                              "tests/test_mod.py::test_double[3]"]
    assert result["ok"] is False


def test_a_relative_import_between_test_modules_resolves(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "VALUE = 7\n",
                               "tests/__init__.py": "",
                               "tests/helper.py": "SHARED = 7\n",
                               "tests/test_uses_helper.py": (
                                   "from .helper import SHARED\n"
                                   "from pkg.mod import VALUE\n\n\n"
                                   "def test_shared():\n"
                                   "    assert SHARED == VALUE\n")},
                        ["tests/test_uses_helper.py"])
    assert _real_failures(result) == []
    assert result["passed_nodeids"] == ["tests/test_uses_helper.py::test_shared"]


def test_unknown_parametrization_shape_refuses_instead_of_hanging(tmp_path):
    """A cross-product above the bound must refuse: a slow oracle is a cost, a wrong one a bug."""
    many = ", ".join(f"@pytest.mark.parametrize('a{i}', [1, 2, 3, 4, 5])" for i in range(5))
    args = ", ".join(f"a{i}" for i in range(5))
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "VALUE = 1\n",
                               "tests/test_mod.py": (
                                   "import pytest\n\n\n" + many + "\n"
                                   f"def test_wide({args}):\n"
                                   "    assert True\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert len(_unsupported(result)) == 1


def test_usefixtures_side_effect_is_applied_even_though_it_is_not_a_parameter(tmp_path):
    """A fixture applied for its side effect must run: silently skipping it gives a wrong verdict."""
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "import sys\n\ndef platform_name():\n    return getattr(sys, 'fake_platform', 'real')\n",
                               "tests/test_mod.py": (
                                   "import sys\n"
                                   "import pytest\n"
                                   "import pkg.mod as mod\n\n\n"
                                   "@pytest.fixture\n"
                                   "def fake(monkeypatch):\n"
                                   "    monkeypatch.setattr(sys, 'fake_platform', 'pretend', raising=False)\n\n\n"
                                   "@pytest.mark.usefixtures('fake')\n"
                                   "def test_uses_fake():\n"
                                   "    assert mod.platform_name() == 'pretend'\n")},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert result["passed_nodeids"] == ["tests/test_mod.py::test_uses_fake"]


def test_a_missing_dependency_is_a_module_error_not_a_failed_test(tmp_path):
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "VALUE = 1\n",
                               "tests/test_mod.py": "import definitely_not_installed_xyz\n"},
                        ["tests/test_mod.py"])
    assert _real_failures(result) == []
    assert _unsupported(result), "an unimportable module must be reported as an oracle refusal"


def test_a_green_suite_is_never_reported_green_when_a_test_fails(tmp_path):
    """The property that matters: no false GREEN. A false RED only costs a wasted search step."""
    result = _suite(tmp_path, {"pkg/__init__.py": "", "pkg/mod.py": "def f():\n    return 1\n",
                               "tests/test_mod.py": (
                                   "from pkg.mod import f\n\n\n"
                                   "def test_one():\n    assert f() == 1\n\n\n"
                                   "def test_two():\n    assert f() == 2\n")},
                        ["tests/test_mod.py"])
    assert result["ok"] is False
    assert _real_failures(result) == ["tests/test_mod.py::test_two"]
