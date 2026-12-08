"""Phase BA tests: UnifiedCapabilityRouter (thinking dynamic selection across all 36 engines /
12 domains), true magic-byte artifact effect oracle (PR #7071), witness guard insertion
(PR #7166), site-general AST repair basis (PR #6933), LongMemOS Stage-A verbatim dialogue
recall, Harbor agent wiring, zero `re.*`, and `len(canonical/runtime/*.py) == 2335`.
"""

from __future__ import annotations

import ast
import gzip
import lzma
from pathlib import Path
import tempfile
import unittest

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1 as Core
from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import (
    UNIFIED_CAPABILITY_CATALOG,
    synthesize_site_general_candidates,
)


class TestPhaseBAUnifiedCapabilityRouter(unittest.TestCase):
    def test_01_artifact_effect_oracle_catches_fake_extension(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            # PR #7071 exact failure mode: xz payload disguised as `out.gz` MUST be refused!
            fake_gz = Path(td) / "out.gz"
            fake_gz.write_bytes(lzma.compress(b"hello world"))
            r_fake = Core.verify_artifact_effect(fake_gz, "gzip")
            self.assertFalse(r_fake["verified"])
            self.assertEqual(r_fake["detected_kind"], "xz")

            real_gz = Path(td) / "real.gz"
            real_gz.write_bytes(gzip.compress(b"hello world"))
            r_real = Core.verify_artifact_effect(real_gz, "gzip")
            self.assertTrue(r_real["verified"])
            self.assertEqual(r_real["detected_kind"], "gzip")

            self.assertTrue(Core.verify_artifact_effect(b'{"a": 1}', "json")["verified"])
            self.assertFalse(Core.verify_artifact_effect(b'{bad', "json")["verified"])
            self.assertTrue(Core.verify_artifact_effect(b"def f(x):\n    return x + 1\n", "python_ast")["verified"])

    def test_02_witness_guard_insertion_synthesizes_missing_statement(self) -> None:
        src = (
            "def chunk_n(seq, n):\n"
            "    \"\"\"Split into chunks of size n.\"\"\"\n"
            "    return [seq[i:i+n] for i in range(0, len(seq), n)]\n"
        )
        guards = Core.synthesize_witness_guard_insertions(
            src,
            "chunk_n",
            failing_arg_samples=[{"seq": "ABC", "n": 0}, {"seq": "ABC", "n": -2}],
            passing_arg_samples=[{"seq": "ABC", "n": 2}],
            expected_exception="ValueError",
        )
        self.assertTrue(any(g["condition"] == "n <= 0" for g in guards), guards)
        g_hit = next(g for g in guards if g["condition"] == "n <= 0")
        ns: dict = {}
        exec(compile(g_hit["patched_source"], "<guard>", "exec"), ns)
        self.assertEqual(ns["chunk_n"]("ABCD", 2), ["AB", "CD"])
        with self.assertRaises(ValueError):
            ns["chunk_n"]("ABC", 0)

    def test_03_site_general_ast_basis_repairs_off_by_one_and_dual_builtin(self) -> None:
        src1 = "def total_up_to(n):\n    s = 0\n    for i in range(1, n):\n        s += i\n    return s\n"
        c1 = synthesize_site_general_candidates(src1, [3])
        passed = False
        for c in c1:
            ns: dict = {}
            exec(compile(c["patched_source"], "<sg>", "exec"), ns)
            if ns["total_up_to"](5) == 15:
                passed = True
                break
        self.assertTrue(passed)

        src2 = "def biggest(xs):\n    return min(xs)\n"
        c2 = synthesize_site_general_candidates(src2, [2])
        self.assertTrue(any("max(xs)" in c["patched_source"] for c in c2))

    def test_04_verbatim_dialogue_evidence_retrieval_zero_llm(self) -> None:
        turns = [
            {"dia_id": "D1:1", "speaker": "Alice", "timestamp": "2023-05-01", "text": "I adopted a golden retriever named Max yesterday."},
            {"dia_id": "D1:2", "speaker": "Bob", "timestamp": "2023-05-01", "text": "Nice! I spent the afternoon painting my garage."},
            {"dia_id": "D2:1", "speaker": "Alice", "timestamp": "2023-06-12", "text": "We went hiking at Mount Rainier with Elena."},
            {"dia_id": "D2:2", "speaker": "Bob", "timestamp": "2023-06-12", "text": "My sister moved to Lisbon to study architecture."},
        ]
        res = Core.retrieve_verbatim_dialogue_evidence(turns, "Where did Bob's sister move to study architecture?", top_k=2)
        self.assertEqual(res["weights"], 0)
        self.assertEqual(res["hits"][0]["dia_id"], "D2:2")

    def test_05_router_catalog_and_selective_thinking(self) -> None:
        router = Core.build_capability_router()
        cat = router.catalog()
        self.assertEqual(cat["router_engines_total"], len(UNIFIED_CAPABILITY_CATALOG))
        self.assertGreaterEqual(cat["router_engines_total"], 36)
        self.assertGreaterEqual(len(cat["domains"]), 10)

        plan_math = router.analyze_and_select({"math": "solve x^2 - 5*x + 6 = 0"})
        self.assertEqual(plan_math["domain"], "math")
        self.assertGreater(plan_math["skipped_count"], 30)  # selects ONLY math engines, skips rest!

        plan_arc = router.analyze_and_select({
            "train": [{"input": [[0, 1]], "output": [[1, 0]]}],
            "test": [{"input": [[1, 0]]}],
        })
        self.assertEqual(plan_arc["domain"], "arc")
        sel_ids = [s["engine"] for s in plan_arc["selected"]]
        self.assertEqual(sel_ids[0], "arc.fairly_symbolic_c99")
        self.assertIn("arc.gestalt_estitch", sel_ids)

    def test_06_router_solves_swe_with_escalation_and_jitrl_update(self) -> None:
        router = Core.build_capability_router()
        # Task requiring site-general off-by-one range fix (escalates past closed_loop_instant!)
        src = "def tri(n):\n    s = 0\n    for i in range(1, n):\n        s += i\n    return s\n"
        r = router.solve({
            "source": src,
            "target_lines": [3],
            "test_cases": ["assert tri(4) == 10", "assert tri(1) == 1"],
        })
        self.assertTrue(r["solved"], r["thinking_trace"])
        self.assertEqual(r["status"], "REPAIRED")
        self.assertEqual(r["cost_usd"], 0.0)
        self.assertGreater(router.catalog()["jitrl_total_wins"], 0)

    def test_07_router_solves_missing_guard_via_witness_samples(self) -> None:
        src = "def inv_step(n):\n    return 100 // n\n"

        def _test(cand: str) -> bool:
            ns: dict = {}
            exec(compile(cand, "<c>", "exec"), ns)
            if ns["inv_step"](4) != 25:
                return False
            try:
                ns["inv_step"](0)
                return False
            except ValueError:
                return True

        r = Core.solve_task_unified({
            "source": src,
            "function_name": "inv_step",
            "failing_arg_samples": [{"n": 0}, {"n": -3}],
            "passing_arg_samples": [{"n": 4}],
            "expected_exception": "ValueError",
            "test_fn": _test,
        })
        self.assertTrue(r["solved"], r["thinking_trace"])
        self.assertEqual(r["winning_engine"], "swe.witness_guard_insert")

    def test_08_router_solves_math_groebner_and_abstains_on_open_problem(self) -> None:
        r1 = Core.solve_task_unified({"math": "solve x^2 - 5*x + 6 = 0"})
        self.assertTrue(r1["solved"])
        self.assertEqual(r1["answer"], [2, 3])

        r2 = Core.solve_task_unified({"polys": ["x**2 - y", "y - 4"], "vars": ["x", "y"]})
        self.assertTrue(r2["solved"])
        self.assertTrue(r2["answer"]["basis"])

        r3 = Core.solve_task_unified({"math": "Prove the Hodge Conjecture for smooth projective varieties."})
        self.assertFalse(r3["solved"])
        self.assertEqual(r3["status"], "ABSTAINED")

    def test_09_router_solves_memory_cli_nl_synth_and_world(self) -> None:
        rm = Core.solve_task_unified({
            "chunks": [{"op": "assert", "key": "a.team", "value": "red"}, {"op": "assert", "key": "red.city", "value": "cairo"}],
            "queries": [{"start": "a", "hops": ["team", "city"]}],
        })
        self.assertTrue(rm["solved"])
        self.assertEqual(rm["answer"]["answers"][0]["value"], "cairo")

        rc = Core.solve_task_unified({"stderr": "ModuleNotFoundError: No module named 'yaml'"})
        self.assertTrue(rc["solved"])

        rn = Core.solve_task_unified({"context": "Alice is in Cairo.", "question": "Is Bob in Tokyo?"})
        self.assertFalse(rn["solved"])  # abstains honestly on unknown premise!

        rs = Core.solve_task_unified({"points": [(1, 1), (2, 4), (3, 9), (4, 16)]})
        self.assertTrue(rs["solved"])

        rw = Core.solve_task_unified({
            "init_state": {("p", 0), ("d", 0)},
            "is_goal": lambda s: ("p", 2) in s,
            "successors_fn": lambda s: [("go", (s - {("p", k)}) | {("p", k + 1)}) for k in (0, 1) if ("p", k) in s],
        })
        self.assertTrue(rw["solved"])
        self.assertEqual(rw["winning_engine"], "world.iw_search")

    def test_10_router_solves_arc_reflection_and_artifact_gate(self) -> None:
        ra = Core.solve_task_unified({
            "train": [
                {"input": [[1, 0, 0], [2, 0, 0]], "output": [[0, 0, 1], [0, 0, 2]]},
                {"input": [[3, 4, 0], [0, 0, 0]], "output": [[0, 4, 3], [0, 0, 0]]},
            ],
            "test": [{"input": [[5, 0, 0], [0, 6, 0]]}],
        })
        self.assertTrue(ra["solved"], ra["thinking_trace"])
        self.assertEqual(ra["answer"]["predictions"][0], [[0, 0, 5], [0, 6, 0]])

        rv = Core.solve_task_unified({"artifact_bytes": b"\xfd7zXZ\x00abc", "expected_kind": "gzip"})
        self.assertFalse(rv["solved"])
        self.assertEqual(rv["status"], "REFUSED_ARTIFACT_MISMATCH")

    def test_11_harbor_agent_wires_unified_capability_router(self) -> None:
        src = Path("canonical/eval/harbor/swebench_pro_v2_agent.py").read_text(encoding="utf-8")
        self.assertIn("solve_task_unified", src)
        ast.parse(src)

    def test_12_zero_regex_and_zero_new_runtime_files_invariant(self) -> None:
        self.assertEqual(len(list(Path("canonical/runtime").glob("*.py"))), 2335)
        for rel in (
            "canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py",
            "canonical/runtime/unified_zero_weight_core_v1.py",
        ):
            tree = ast.parse(Path(rel).read_text(encoding="utf-8"))
            re_imps = [
                n for n in ast.walk(tree)
                if (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
                or (isinstance(n, ast.ImportFrom) and n.module == "re")
            ]
            self.assertEqual(re_imps, [], f"Forbidden re import in {rel}")

    def test_13_every_tried_engine_executes_zero_dead_dispatch(self) -> None:
        r = Core.build_capability_router()
        res_swe = r.solve(
            {
                "domain": "swe",
                "source": "def f(x):\n    y = x + 1\n    return y\n",
                "target_lines": [2],
                "edit_examples": [("y = x + 1", "y = x + 2")],
                "failing_output": "AssertionError: assert 2 == 99",
                "demand": {"expected": 99, "frames": []},
                "test_fn": lambda _s: False,
                "max_site_candidates": 4,
            },
            time_budget_s=6.0,
        )
        traced_ids = {t["engine"] for t in res_swe["thinking_trace"]}
        for eid in res_swe["engines_tried"]:
            self.assertIn(eid, traced_ids, f"Silent dead fall-through for {eid}")
        for must_run in (
            "swe.bipartite_getafix",
            "swe.blue_pencil_add",
            "swe.assertion_demand",
            "swe.petri_cow_splicer",
            "swe.relation_from_run",
            "swe.site_widening",
            "swe.unified_repair_pipeline",
        ):
            self.assertIn(must_run, traced_ids, f"Expected direct trace for {must_run}")
        res_c = r.solve({"compress_text": "alpha beta alpha gamma alpha"})
        self.assertEqual(res_c["status"], "COMPRESSED")
        self.assertEqual({t["engine"] for t in res_c["thinking_trace"]}, set(res_c["engines_tried"]))
        res_m = r.solve({"instruction": "unsolvable mystery glyph zzz999", "skip_open_model": True})
        self.assertEqual(res_m["status"], "ABSTAINED")
        self.assertEqual({t["engine"] for t in res_m["thinking_trace"]}, set(res_m["engines_tried"]))


if __name__ == "__main__":
    unittest.main()
