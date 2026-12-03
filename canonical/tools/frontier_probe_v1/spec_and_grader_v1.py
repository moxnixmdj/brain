"""The cold-start probe: python-frontier.md, grade it with the repo's own oracle. No model.

The spec is written to be the *shape* a benchmark issue takes: symptoms, expected behaviour,
an inline example. Nothing in the spec names a function to edit or says where.
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, types
REPO = pathlib.Path("/home/user/brain"); sys.path.insert(0, str(REPO))
from canonical.swe_kernel.repo_native_test_surface_v1 import test_surface

SPEC = """# python-frontier.md : 12 behaviours the frontier is trusted with

Each item is a bug report against a fresh package. Symptoms, expected behaviour and, where the
symptom is ambiguous, one inline example. Implement each so the stated behaviour holds for every
input, not just the example.

1. `flatten_dict` collapses a nested mapping into flat dotted keys.
2. `deep_merge` merges two mappings without mutating either argument.
3. `moving_average` returns the trailing mean as a generator; it must not be shorter than its input.
4. `LRUCache` evicts the least recently used key beyond capacity; `get` counts as a use.
5. `roman` converts an int in 1..3999 to Roman numerals and rejects anything else.
6. `levenshtein` returns the edit distance between two strings.
7. `chunked` splits an iterable into consecutive lists of size n and rejects n < 1.
8. `balanced` reports whether brackets are correctly nested and ignores other characters.
9. `group_by` groups items by a key function, preserving first-seen order.
10. `tokenize_words` lowercases and splits on non-letters, dropping empties.
11. `stable_unique` removes duplicates preserving first-seen order.
12. `look_and_say` returns the n-th term of the look-and-say sequence starting from "1".
"""

# One plausible, generically-constructed test per behaviour. Written once, for all solvers,
# by someone reading the same spec: this is the *grader*, not the solution.
GRADER = '''import pytest

def test_flatten_dict():
    from pkg.core import flatten_dict
    assert flatten_dict({"a": {"b": 1}, "c": 2}) == {"a.b": 1, "c": 2}

def test_deep_merge():
    from pkg.core import deep_merge
    a = {"x": {"y": 1}}
    b = {"x": {"z": 2}}
    out = deep_merge(a, b)
    assert out == {"x": {"y": 1, "z": 2}} and a == {"x": {"y": 1}} and b == {"x": {"z": 2}}

def test_moving_average():
    from pkg.core import moving_average
    assert list(moving_average([1, 2, 3], 2)) == [1.0, 1.5, 2.5]

def test_lru():
    from pkg.core import LRUCache
    c = LRUCache(2); c.put("a", 1); c.put("b", 2); assert c.get("a") == 1
    c.put("c", 3); assert c.get("b") is None and c.get("a") == 1 and c.get("c") == 3

def test_roman():
    from pkg.core import roman
    assert roman(1) == "I" and roman(4) == "IV" and roman(1994) == "MCMXCIV"
    with pytest.raises(ValueError):
        roman(0)

def test_levenshtein():
    from pkg.core import levenshtein
    assert levenshtein("kitten", "sitting") == 3 and levenshtein("", "abc") == 3

def test_chunked():
    from pkg.core import chunked
    assert list(chunked("abcdef", 4)) == [["a", "b", "c", "d"], ["e", "f"]]
    with pytest.raises(ValueError):
        list(chunked("ab", 0))

def test_balanced():
    from pkg.core import balanced
    assert balanced("([]{})") and balanced("no brackets") and not balanced("(]")

def test_group_by():
    from pkg.core import group_by
    assert group_by(["apple", "avocado", "banana"], key=lambda w: w[0]) == {"a": ["apple", "avocado"], "b": ["banana"]}

def test_tokenize_words():
    from pkg.core import tokenize_words
    assert tokenize_words("Hello, World! 2") == ["hello", "world"]

def test_stable_unique():
    from pkg.core import stable_unique
    assert stable_unique([3, 1, 3, 2, 1]) == [3, 1, 2]

def test_look_and_say():
    from pkg.core import look_and_say
    assert [look_and_say(i) for i in range(1, 5)] == ["1", "11", "21", "1211"]
'''

def make_repo():
    root = pathlib.Path(tempfile.mkdtemp()) / "python-frontier"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "__init__.py").write_text("")
    (root / "pkg" / "core.py").write_text("# implement the behaviours in python-frontier.md\n")
    (root / "tests").mkdir()
    (root / "tests" / "__init__.py").write_text("")
    (root / "tests" / "test_spec.py").write_text(GRADER)
    (root / "SPEC.md").write_text(SPEC)
    return root

def baseline(root):
    return test_surface(root, ["tests/test_spec.py"], timeout=60)

def oracle_repair(root):
    """What the repo's own machinery can do with NO model: bind, generate, verify."""
    from canonical.swe_kernel.observable_precondition_index_v1 import solve_by_observable_precondition
    from canonical.swe_kernel import canonical_swe_spine_v1 as spine
    out = {}
    try:
        out["spine"] = spine.solve_swe_repo_native_multifile(
            root, test_targets=["tests/test_spec.py"], candidate_files=["pkg/core.py"], timeout_s=120
        ).get("status")
    except Exception as exc:
        out["spine"] = f"ERROR {type(exc).__name__}"
    try:
        out["precondition_organ"] = solve_by_observable_precondition(
            root, ["tests/test_spec.py"], timeout_s=120, max_oracle_calls=6
        ).get("status")
    except Exception as exc:
        out["precondition_organ"] = f"ERROR {type(exc).__name__}"
    return out

if __name__ == "__main__":
    root = make_repo()
    base = baseline(root)
    print("baseline:", base["status"], "failed:", len(base.get("failed") or ()))
    print("oracle-only repair:", json.dumps(oracle_repair(root)))
    print("repo at", root)
