"""Iteration-4 UCB-OSV Unified Closed-Loop Verification Tests (`0` neural weights)."""

from __future__ import annotations

import json
import pathlib
import sys
import unittest

from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop


class TestUCBOSVIteration4(unittest.TestCase):
    def test_multifile_callee_swe_repair_live(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "from helper import scale\ndef total(xs):\n    return sum(scale(x) for x in xs)\n",
                "repo_files": {"helper.py": "def scale(v):\n    return v\n"},
                "tests": "from helper import scale\nassert scale(3) == 6\nassert total([1, 2]) == 6\n",
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertEqual(res.get("repaired_file"), "helper.py")
        self.assertIn("helper.py", res.get("patched_repo_files") or {})
        self.assertEqual(res["weights"], 0)

    def test_structural_catamorphism_synthesis_live(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "def flatten_dict(d, prefix=''):\n    pass\n",
                "tests": "assert flatten_dict({'a': {'b': 1, 'c': {'d': 2}}, 'e': 3}) == {'a.b': 1, 'a.c.d': 2, 'e': 3}\n",
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertIn("catamorphism_dict", str(res.get("repair_mode")))

    def test_2d_dp_sequence_synthesis_live(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "def edit_distance(a, b):\n    return 0\n",
                "tests": (
                    "assert edit_distance('kitten', 'sitting') == 3\n"
                    "assert edit_distance('', 'abc') == 3\n"
                    "assert edit_distance('flaw', 'lawn') == 2\n"
                ),
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertIn("dp_2d:levenshtein", str(res.get("repair_mode")))

    def test_symbolic_calculus_and_quantum_aufbau_live(self) -> None:
        loop = get_ucb_osv_loop()
        c_res = loop.run_unified_task("math", {"prompt": "Integrate x^2 * exp(x) dx"})
        self.assertTrue(c_res["solved"])
        self.assertEqual(c_res["kind"], "symbolic_derivative_roundtrip")
        self.assertEqual(c_res["weights"], 0)

        h_res = loop.run_unified_task(
            "hle",
            {"query": "What is the exact ground-state electron configuration of Chromium (Cr, Z=24)?"},
        )
        self.assertIsNotNone(h_res.get("math_solution"))
        self.assertEqual(h_res["math_solution"]["value"], "1s2 2s2 2p6 3s2 3p6 3d5 4s1")

    def test_universal_agm_and_minirag_live(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "knowledge",
            {
                "documents": {
                    "arch": "# Core Engine\nMiniRAG connects entity nodes to chunk hubs.\n\n# Verifier\nCoW fork isolates patches.",
                },
                "facts": [
                    ("in_team", "alice", "berlin"),
                    ("in_team", "bob", "berlin"),
                    ("has_badge", "alice"),
                    ("has_badge", "bob"),
                ],
                "query": "Nobody on the berlin team has_badge anymore",
                "query_rel": "has_badge",
            },
        )
        self.assertEqual(res["derived"], [])
        self.assertGreaterEqual(res["agm_updates"][0]["retracted"], 2)

        mr_res = loop.run_unified_task(
            "knowledge",
            {
                "documents": {
                    "note": "# Protocol\nEntity hubs link chunks via bipartite MiniRAG edges.",
                },
                "query": "MiniRAG bipartite edges",
            },
        )
        self.assertTrue(mr_res["sections"])

    def test_cli_closed_loop_and_arc_bidir_divider(self) -> None:
        loop = get_ucb_osv_loop()
        cli_res = loop.run_unified_task(
            "cli",
            {"argv": [sys.executable, "--help"]},
        )
        self.assertTrue(cli_res["ok"])
        self.assertEqual(cli_res["weights"], 0)

        arc2_path = pathlib.Path("/tmp/arc-agi-2/data/evaluation/1ae2feb7.json")
        if arc2_path.is_file():
            d = json.loads(arc2_path.read_text(encoding="utf-8"))
            ar = loop.run_unified_task("arc", {"train": d["train"], "test": d["test"], "budget_ms": 200})
            self.assertTrue(ar["solved_train"])
            self.assertEqual(ar["predictions"], [t["output"] for t in d["test"]])


if __name__ == "__main__":
    unittest.main()
