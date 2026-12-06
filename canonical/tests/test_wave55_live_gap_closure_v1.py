"""Wave 55 regression: the five behaviours that were live-failing and are now live-passing.

Each test is written from the *behaviour* a user asked for, not from the mechanism that
happens to satisfy it, so a mechanism swap that keeps the behaviour keeps the test green and
a mechanism that stops generalising breaks it:

  1. multi-paragraph pronoun/passive coreference across an entity chain;
  2. greenfield synthesis of several functions from call-expression examples;
  3. cross-file dict-key schema alignment (producer and consumer disagree on a key);
  4. cross-file attribute-name schema alignment;
  5. compound multi-clause English DevOps goal -> shell plan -> executed result.

No model calls, no network, no stored parameters.
"""
from __future__ import annotations

import pathlib
import shutil
import tempfile
import unittest

from canonical.runtime.brain_unified_model_v1 import open_model
from canonical.runtime.oe_sygus_synthesizer_v1 import synthesize_compositional_program
from canonical.swe_kernel.unified_epistemic_portfolio_v1 import run_unified_epistemic_portfolio


class MultiParagraphCoreferenceTest(unittest.TestCase):
    def test_coordinated_passive_agent_of_a_pronoun_is_the_answer(self):
        """`It was written in Rust and maintained by Tariq Hassan` -> the agent, not the theme."""
        model = open_model()
        out = model.solve(
            "Who maintained the telemetry service?",
            inputs={
                "passage": (
                    "Dr. Maya Lin founded AstroCore in 2021. She later built a telemetry service "
                    "for CubeSats. It was written in Rust and maintained by Tariq Hassan."
                )
            },
        )
        self.assertTrue(out.get("pass"), out)
        self.assertEqual(str(out.get("answer", "")).strip().lower(), "tariq hassan")

    def test_the_answer_is_not_the_first_entity_of_the_passage(self):
        """A coreference resolver that always returns the first named entity must fail here."""
        model = open_model()
        out = model.solve(
            "Who maintained the telemetry service?",
            inputs={
                "passage": (
                    "Dr. Maya Lin founded AstroCore in 2021. She later built a telemetry service "
                    "for CubeSats. It was written in Rust and maintained by Tariq Hassan."
                )
            },
        )
        self.assertNotIn("maya", str(out.get("answer", "")).lower())


class GreenfieldSynthesisTest(unittest.TestCase):
    def test_two_functions_from_call_expressions(self):
        """`mean([2, 4, 6]) -> 4.0` and `total([1, 2, 3]) -> 6` must both be invented."""
        spec = synthesize_compositional_program(
            [
                ("mean([2, 4, 6])", 4.0),
                ("mean([10, 20])", 15.0),
                ("total([1, 2, 3])", 6),
                ("total([5, 5])", 10),
            ]
        )
        self.assertIsNotNone(spec, "no program synthesised for a two-function spec")
        code = spec["code"]
        scope: dict[str, object] = {}
        exec(compile(code, "<greenfield>", "exec"), scope)  # noqa: S102 - synthesised source
        self.assertAlmostEqual(scope["mean"]([2, 4, 6]), 4.0)
        self.assertAlmostEqual(scope["mean"]([10, 20]), 15.0)
        self.assertEqual(scope["total"]([1, 2, 3]), 6)
        self.assertEqual(scope["total"]([5, 5]), 10)

    def test_a_single_call_expression_spec_still_works(self):
        spec = synthesize_compositional_program([("mean([2, 4, 6])", 4.0), ("mean([10, 20])", 15.0)])
        self.assertIsNotNone(spec)
        scope: dict[str, object] = {}
        exec(compile(spec["code"], "<greenfield-one>", "exec"), scope)  # noqa: S102
        self.assertAlmostEqual(scope["mean"]([2, 4, 6]), 4.0)


class CrossFileSchemaAlignmentTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = pathlib.Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _write_repo(self, view_body: str) -> None:
        (self.ws / "store.py").write_text(
            "def fetch_user(uid):\n    return {\"id\": uid, \"name\": \"Ada\"}\n", encoding="utf-8"
        )
        (self.ws / "view.py").write_text(
            "from store import fetch_user\n\n\ndef greet(uid):\n" + view_body, encoding="utf-8"
        )
        (self.ws / "test_view.py").write_text(
            "import unittest\n\nfrom view import greet\n\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_g(self):\n        self.assertEqual(greet(7), \"Hello Ada\")\n",
            encoding="utf-8",
        )

    def test_dict_key_mismatch_across_files_is_repaired(self):
        self._write_repo("    u = fetch_user(uid)\n    return \"Hello \" + u[\"username\"]\n")
        result = run_unified_epistemic_portfolio(
            workspace_dir=self.ws,
            goal_text="Fix KeyError in view.py: the key is not in the dict the store returns",
            timeout_s=20.0,
        )
        self.assertTrue(result.get("pass"), result.get("status"))
        # the consumer now reads the key the producer actually stores
        self.assertNotIn("username", (self.ws / "view.py").read_text())

    def test_dict_read_with_attribute_syntax_is_repaired(self):
        (self.ws / "store.py").write_text(
            "def fetch_user(uid):\n    return {\"id\": uid, \"name\": \"Ada\"}\n", encoding="utf-8"
        )
        (self.ws / "view.py").write_text(
            "from store import fetch_user\n\n\n"
            "def greet(uid):\n    u = fetch_user(uid)\n    return \"Hello \" + u.nama\n",
            encoding="utf-8",
        )
        (self.ws / "test_view.py").write_text(
            "import unittest\n\nfrom view import greet\n\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_g(self):\n        self.assertEqual(greet(7), \"Hello Ada\")\n",
            encoding="utf-8",
        )
        result = run_unified_epistemic_portfolio(
            workspace_dir=self.ws,
            goal_text="Fix the greeting in view.py",
            timeout_s=20.0,
        )
        self.assertTrue(result.get("pass"), result.get("status"))


@unittest.skipUnless(shutil.which("gcc") or shutil.which("cc"), "no C compiler in this sandbox")
class CompoundEnglishDevopsTest(unittest.TestCase):
    def test_create_compile_and_run_from_one_sentence(self):
        """One English sentence with three clauses must become three ordered actions."""
        with tempfile.TemporaryDirectory() as where:
            ws = pathlib.Path(where)
            (ws / "app.c").write_text(
                "#include <stdio.h>\nint main(){ printf(\"BUILT_OK\\n\"); return 0; }\n",
                encoding="utf-8",
            )
            out = open_model().solve(
                "Create build directory, compile app.c with gcc to build/app, and run build/app",
                mode="TERMINAL",
                cwd=ws,
            )
            self.assertTrue(out.get("pass"), out)
            self.assertEqual(out.get("status"), "SOLVED")
            self.assertIn("BUILT_OK", str(out.get("answer", "")))
            self.assertTrue((ws / "build" / "app").exists())

    def test_a_goal_that_cannot_be_satisfied_still_refuses(self):
        with tempfile.TemporaryDirectory() as where:
            out = open_model().solve(
                "Print the contents of nonexistent_999.txt", mode="TERMINAL", cwd=pathlib.Path(where)
            )
            self.assertFalse(out.get("pass"), out)


if __name__ == "__main__":
    unittest.main()
