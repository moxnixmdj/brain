"""Iteration-6 UCB-OSV Unified Closed-Loop Verification Tests (`0` neural weights)."""

from __future__ import annotations

import unittest

from canonical.runtime.jit_domain_compiler_v1 import DatalogProvenanceKB
from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop


class TestUCBOSVIteration6(unittest.TestCase):
    def test_organ_inventory_50_of_50(self) -> None:
        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 50)
        self.assertEqual(inv["weights"], 0)

    def test_swe_graph_dijkstra_synthesis_with_fixture_vars(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "def shortest_path(graph, start, goal):\n    pass\n",
                "tests": (
                    "g = {'a': [('b', 1), ('c', 4)], 'b': [('c', 2), ('d', 5)], 'c': [('d', 1)], 'd': []}\n"
                    "assert shortest_path(g, 'a', 'd') == 4\n"
                    "assert shortest_path(g, 'a', 'c') == 3\n"
                ),
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertIn("graph_algo:dijkstra", str(res.get("repair_mode")))
        self.assertEqual(res["weights"], 0)

    def test_swe_single_file_ast_compare_and_bool_swap(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "def filter_items(items, min_score=0):\n    return [x for x in items if x['score'] < min_score]\n",
                "tests": (
                    "assert filter_items([{'score': 5}, {'score': 1}, {'score': 3}], 3) == [{'score': 5}, {'score': 3}]\n"
                ),
                "issue": "filter_items keeps items below min_score instead of >= min_score",
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertIn("ast_cmp_swap:<->>=", str(res.get("repair_mode")))

    def test_intent_only_posix_cli_synthesis(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "cli",
            {"intent_text": "check disk usage of canonical/tests in human readable format", "argv": []},
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["returncode"], 0)
        self.assertEqual(res["argv"], ["du", "-sh", "canonical/tests"])
        self.assertIn("canonical/tests", str(res.get("stdout")))

    def test_no_dom_gui_screenshot_text_grounding(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "gui",
            {
                "goal": "Click the blue Submit button",
                "a11y_tree": None,
                "screenshot_text": "Username [ ] Password [ ] [Submit]",
            },
        )
        self.assertEqual(res["channel"], "SCREENSHOT_TEXT_AFFORDANCE")
        self.assertEqual(res["actions"][0]["type"], "CLICK")
        self.assertEqual(res["actions"][0]["label"], "Submit")
        self.assertEqual(res["weights"], 0)

    def test_hipporag2_ppr_and_open_science_hle(self) -> None:
        kb = DatalogProvenanceKB()
        kb.index_document_tree("doc_a", "# Alpha\nBeta links to Gamma.\n")
        kb.index_document_tree("doc_b", "# Bridge\nGamma connects directly to Delta_target.\n")
        ppr = kb.retrieve_hipporag_ppr("Alpha Delta_target", top_k=2)
        self.assertTrue(any(r["doc_id"] == "doc_b" for r in ppr))
        self.assertEqual(ppr[0]["retrieval"], "hipporag2_ppr")

        loop = get_ucb_osv_loop()
        hle = loop.run_unified_task(
            "hle",
            {"query": "In CRISPR-Cas9, what specific three-nucleotide PAM sequence on the target DNA is canonically recognized by Streptococcus pyogenes Cas9?"},
        )
        self.assertTrue(any("5'-NGG-3'" in str(s.get("snippet", "")) for s in hle.get("sections") or ()))


if __name__ == "__main__":
    unittest.main()
