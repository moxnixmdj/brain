"""The benchmark-is-a-query instrument: its arithmetic, checked on trees whose answer is known.

These tests run no network and mine no repository. They check the instrument, not any capability:
a number this tool prints is only worth reading if the tool reads an edit script correctly, and the
first version of it did not (a shadowed loop variable made every subtree size 1, which silently
turned every structural rewrite into a detail substitution).
"""
from __future__ import annotations

import ast
import sys
import unittest

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canonical.tools import the_benchmark_is_a_query_v1 as Q  # noqa: E402


class FlatTest(unittest.TestCase):
    def test_subtree_size_is_the_size_of_the_requested_node(self) -> None:
        flat = Q.Flat(ast.parse("def f(a, b):\n    if a > b:\n        return a - b\n    return b\n"))
        self.assertEqual(flat.subtree_size(0), len(flat.nodes))
        for i, node in enumerate(flat.nodes):
            size = flat.subtree_size(i)
            self.assertLessEqual(i + size, len(flat.nodes))
            for t in range(i + 1, i + size):
                self.assertGreater(flat.depth[t], flat.depth[i])

    def test_children_are_ordered_and_direct(self) -> None:
        flat = Q.Flat(ast.parse("a + b * c"))
        binop = next(i for i, n in enumerate(flat.nodes) if isinstance(n, ast.BinOp))
        children = flat.children_of(binop)
        self.assertEqual([Q.shape(flat.nodes[c]) for c in children], ["Name", "operator", "BinOp"])
        self.assertEqual([type(flat.nodes[c]).__name__ for c in children], ["Name", "Add", "BinOp"])


class EditScriptTest(unittest.TestCase):
    def kinds(self, before: str, after: str) -> list[tuple[str, str]]:
        return [(e["kind"], e["class"]) for e in Q.edit_script(before, after)["edits"]]

    def test_operator_swap_is_one_cheap_edit(self) -> None:
        self.assertEqual(self.kinds("def f(a, b):\n    return a + b\n", "def f(a, b):\n    return a - b\n"),
                         [("operator-swap", "OP")])

    def test_comparison_operator_swap_is_one_cheap_edit(self) -> None:
        self.assertEqual(self.kinds("def f(a, b):\n    return a < b\n", "def f(a, b):\n    return a <= b\n"),
                         [("operator-swap", "OP")])

    def test_literal_change_is_one_cheap_edit(self) -> None:
        self.assertEqual(self.kinds("def f(a):\n    return a + 1\n", "def f(a):\n    return a + 2\n"),
                         [("literal-substitution", "SUB")])

    def test_two_sites_are_two_edits(self) -> None:
        self.assertEqual(sorted(self.kinds("def f(a, b):\n    return a + b\n", "def f(a, b):\n    return a - c\n")),
                         [("identifier-substitution", "SUB"), ("operator-swap", "OP")])

    def test_guard_is_one_expressive_edit(self) -> None:
        self.assertEqual(self.kinds("def f(a):\n    return a\n",
                                    "def f(a):\n    if a is None:\n        return None\n    return a\n"),
                         [("guard-insertion", "GUARD")])

    def test_new_statement_is_one_expressive_edit(self) -> None:
        self.assertEqual(self.kinds("def f(a):\n    return a\n", "def f(a):\n    a = a + 1\n    return a\n"),
                         [("insert-statement", "INSERT")])

    def test_docstring_change_is_not_an_edit(self) -> None:
        self.assertEqual(self.kinds('def f(a):\n    """old"""\n    return a\n',
                                    'def f(a):\n    """new"""\n    return a\n'), [])

    def test_operand_swap_costs_two_cheap_edits_and_no_token_is_counted(self) -> None:
        edits = Q.edit_script("def f(a, b):\n    return a + b\n", "def f(a, b):\n    return b + a\n")["edits"]
        self.assertEqual(len(edits), 2)
        for e in edits:
            self.assertIn(e["class"], Q.CHEAP_CLASSES)
            self.assertNotIn(e["site_shape"], {"Load", "Store", "Del", "operator", "cmpop"})


class GrammarTest(unittest.TestCase):
    def test_cheap_operators_are_linear_and_expressive_are_quadratic(self) -> None:
        node = ast.parse("a + b", mode="eval").body
        cheap, expressive = Q.site_count(node, 300)
        self.assertLess(cheap, 10 * 300)
        self.assertGreater(expressive, 300 * 300)

    def test_statement_site_offers_deletion_and_insertion(self) -> None:
        node = ast.parse("x = 1").body[0]
        cheap, expressive = Q.site_count(node, 50)
        self.assertEqual(cheap, 1)
        self.assertGreater(expressive, 50 * 50)

    def test_an_invention_is_detected_and_a_supplied_atom_is_not(self) -> None:
        available = frozenset({"a", "b", "f"})

        def novel_atoms(before: str, after: str) -> set[str]:
            script = Q.edit_script(before, after)
            return {atom for e in script["edits"] for atom in e["after_atoms"]
                    if not Q.is_atom_available(atom, available)}

        self.assertIn("frobnicate", novel_atoms("def f(a):\n    return a\n", "def f(a):\n    return frobnicate(a)\n"))
        self.assertNotIn("b", novel_atoms("def f(a, b):\n    return a\n", "def f(a, b):\n    return b\n"))

    def test_the_grammar_names_no_task(self) -> None:
        """The grammar must be task-independent: no repository, identifier or benchmark name in the
        code that decides what an edit is or how many candidates a site offers. The repository list is
        an input and is deliberately not part of this check."""
        import inspect

        analysis = (Q.shape, Q.detail, Q.full, Q.atoms_of, Q.kind_of_substitution,
                    Q.operator_class_of_insertion, Q.operator_class_of_edit, Q.aligned_edits,
                    Q.edit_script, Q.site_count, Q.file_candidates, Q.is_atom_available)
        for fn in analysis:
            source = inspect.getsource(fn)
            for forbidden in ("boltons", "more_itertools", "click", "packaging", "SWE", "quixbugs", "LRUCache"):
                self.assertNotIn(forbidden, source, f"{fn.__name__} names a task")


class SelfCheckTest(unittest.TestCase):
    def test_the_instrument_passes_its_own_declared_invariants(self) -> None:
        result = Q.instrument_selfcheck()
        self.assertTrue(result["all_passed"])
        self.assertGreaterEqual(len(result["checks"]), 12)


if __name__ == "__main__":
    unittest.main()
