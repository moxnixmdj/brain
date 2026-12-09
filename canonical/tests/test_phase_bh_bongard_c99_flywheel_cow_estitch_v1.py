"""Phase BH verification suite: Wave-7 C99 Bongard object physics, unified 4-way
instant-learning flywheel with 7 C99 kernels, CoW impacted-test verification,
pure-recursion memoized DP repair, lossless top-down slotted E-Stitch (`lambda >= 1.25`),
HOPE `{Bot, MayTop, MustTop}`, Popper LFF theta-subsumption ILP, Hindsight 4-way
parallel memory fusion + AGM universal propagation, and TS/JS Node harness.

Zero neural weights, zero added `re.*`, zero new `canonical/runtime/*.py` files.
"""

from __future__ import annotations

import ast
import json
import pathlib
import shutil
import unittest

from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedCapabilityRouter
from canonical.swe_kernel.arc_fairly_symbolic_v1 import solve_arc_task_c99
from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import (
    BHUnifiedInstantFlywheel,
    be_repair_polyglot_snippet,
    be_solve_dimensional_word_problem,
    bh_compile_instruction_contract,
    bh_eval_python_candidate_safe,
    bh_fast_dp_and_loop_repair,
    bh_hindsight_4way_memory_query,
    bh_hope_order_and_prune,
    bh_popper_lff_induce,
    bh_slotted_topdown_estitch,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


class TestPhaseBH(unittest.TestCase):
    def test_01_wave7_c99_bongard_keep_hollow_and_iray(self) -> None:
        # Bongard keep only objects with an enclosed hole (padded so 0 is clearly bg)
        tr_h = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 1, 1, 1, 0, 1, 1, 0],
                    [0, 1, 0, 1, 0, 1, 1, 0],
                    [0, 1, 1, 1, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0, 0, 0, 0],
                ],
                "output": [
                    [0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 1, 1, 1, 0, 0, 0, 0],
                    [0, 1, 0, 1, 0, 0, 0, 0],
                    [0, 1, 1, 1, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0, 0, 0, 0],
                ],
            },
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 2, 2, 0, 2, 2, 2, 0],
                    [0, 2, 2, 0, 2, 0, 2, 0],
                    [0, 0, 0, 0, 2, 2, 2, 0],
                    [0, 0, 0, 0, 0, 0, 0, 0],
                ],
                "output": [
                    [0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 0, 0, 0, 2, 2, 2, 0],
                    [0, 0, 0, 0, 2, 0, 2, 0],
                    [0, 0, 0, 0, 2, 2, 2, 0],
                    [0, 0, 0, 0, 0, 0, 0, 0],
                ],
            },
        ]
        te_h = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0, 0, 0, 0],
                    [0, 3, 3, 3, 0, 3, 3, 3, 0],
                    [0, 3, 0, 3, 0, 3, 3, 3, 0],
                    [0, 3, 3, 3, 0, 3, 3, 3, 0],
                    [0, 0, 0, 0, 0, 0, 0, 0, 0],
                ]
            }
        ]
        exp_h = [
            [0, 0, 0, 0, 0, 0, 0, 0, 0],
            [0, 3, 3, 3, 0, 0, 0, 0, 0],
            [0, 3, 0, 3, 0, 0, 0, 0, 0],
            [0, 3, 3, 3, 0, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0, 0, 0],
        ]
        res_h = solve_arc_task_c99(tr_h, te_h, budget_ms=400)
        self.assertTrue(res_h["solved_train"])
        self.assertIn(exp_h, [s["predictions"][0] for s in res_h["solutions"][:2]])

        # Indicator dot at host corner emits diagonal ray away from host block (strict 8-conn corner)
        tr_r = [
            {
                "input": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 1, 1, 0, 0, 0],
                    [0, 1, 1, 0, 0, 0],
                    [0, 0, 0, 2, 0, 0],
                    [0, 0, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0, 0],
                ],
                "output": [
                    [0, 0, 0, 0, 0, 0],
                    [0, 1, 1, 0, 0, 0],
                    [0, 1, 1, 0, 0, 0],
                    [0, 0, 0, 2, 0, 0],
                    [0, 0, 0, 0, 2, 0],
                    [0, 0, 0, 0, 0, 2],
                ],
            },
            {
                "input": [
                    [0, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0],
                    [0, 0, 3, 0, 0],
                    [0, 0, 0, 1, 1],
                    [0, 0, 0, 1, 1],
                ],
                "output": [
                    [3, 0, 0, 0, 0],
                    [0, 3, 0, 0, 0],
                    [0, 0, 3, 0, 0],
                    [0, 0, 0, 1, 1],
                    [0, 0, 0, 1, 1],
                ],
            },
        ]
        te_r = [
            {
                "input": [
                    [0, 0, 0, 0, 0],
                    [0, 1, 1, 0, 0],
                    [0, 1, 1, 0, 0],
                    [0, 0, 0, 4, 0],
                    [0, 0, 0, 0, 0],
                ]
            }
        ]
        exp_r = [
            [0, 0, 0, 0, 0],
            [0, 1, 1, 0, 0],
            [0, 1, 1, 0, 0],
            [0, 0, 0, 4, 0],
            [0, 0, 0, 0, 4],
        ]
        res_r = solve_arc_task_c99(tr_r, te_r, budget_ms=400)
        self.assertTrue(res_r["solved_train"])
        self.assertIn(exp_r, [s["predictions"][0] for s in res_r["solutions"][:2]])

    def test_02_wave7_c99_rigid_magnet_and_repcrop(self) -> None:
        tr_m = [
            {
                "input": [[0, 0, 0, 0, 0], [2, 0, 0, 0, 1], [0, 0, 0, 0, 1], [0, 2, 0, 0, 1], [0, 0, 0, 0, 0]],
                "output": [[0, 0, 0, 0, 0], [0, 0, 0, 2, 1], [0, 0, 0, 0, 1], [0, 0, 0, 2, 1], [0, 0, 0, 0, 0]],
            },
            {
                "input": [[0, 0, 1, 0, 0], [0, 0, 1, 0, 2], [2, 0, 1, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
                "output": [[0, 0, 1, 0, 0], [0, 0, 1, 2, 0], [0, 2, 1, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
            },
        ]
        te_m = [{"input": [[2, 0, 0, 1, 0], [0, 0, 0, 1, 0], [0, 0, 0, 1, 2]]}]
        exp_m = [[0, 0, 2, 1, 0], [0, 0, 0, 1, 0], [0, 0, 0, 1, 2]]
        res_m = solve_arc_task_c99(tr_m, te_m, budget_ms=400)
        self.assertTrue(res_m["solved_train"])
        self.assertIn(exp_m, [s["predictions"][0] for s in res_m["solutions"][:2]])

        # Diff-dim masked hole repair crop via horizontal reflection
        tr_c = [
            {
                "input": [[1, 2, 2, 1], [3, 9, 4, 3], [5, 6, 6, 5]],
                "output": [[4]],
            },
            {
                "input": [[2, 7, 7, 2], [1, 8, 9, 1], [4, 5, 5, 4]],
                "output": [[8]],
            },
        ]
        te_c = [{"input": [[6, 1, 1, 6], [2, 9, 7, 2], [3, 4, 4, 3]]}]
        res_c = solve_arc_task_c99(tr_c, te_c, budget_ms=400)
        self.assertTrue(res_c["solved_train"])
        self.assertIn([[7]], [s["predictions"][0] for s in res_c["solutions"][:2]])

    def test_03_all_seven_c99_kernels_active_in_flywheel(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        dwn = fw.route_dwn_lut6("binary search off by one python patch", fit_label="swe")
        self.assertEqual(dwn["prediction"][0], "swe")
        gtm = fw.score_graph_tm([[1, 0, 1], [0, 1, 0], [1, 1, 0]], [(0, 1), (1, 2)], train_labels={0: 1, 1: 0})
        self.assertEqual(len(gtm), 3)
        oeh = fw.oe_hash_rows_c99([[1, 2, 3], [1, 2, 3], [9, 8, 7]])
        self.assertEqual(oeh[0], oeh[1])
        self.assertNotEqual(oeh[0], oeh[2])
        sid = fw.slotted_intern_c99("Cmp", ["$v0", "$v1"], (1, 2))
        self.assertIsInstance(sid, int)
        fm_meta = fw.build_fm_index_c99("def alpha_fn(): pass\ndef beta_fn(): pass\n")
        self.assertGreater(fm_meta["indexed_bytes"], 20)
        hits = fw.query_fm_index_c99("_fn")
        self.assertEqual(hits["count"], 2)
        low_s = fw.cts_surprise_bits_c99("hello world hello", context="hello world hello world hello world")
        hi_s = fw.cts_surprise_bits_c99("zxq991!@#$$%qwe", context="hello world hello world hello world")
        self.assertGreater(hi_s, low_s)
        rgb = bytes([255, 0, 0] * 4 + [0, 0, 255] * 4 + [255, 0, 0] * 4 + [0, 0, 255] * 4)
        seg = fw.segment_rgb_c99(rgb, 4, 4)
        self.assertEqual(seg["symbol_grid_shape"], (4, 4))
        self.assertGreaterEqual(seg["object_count"], 2)
        counts = fw.status()["c99_calls"]
        for k, v in counts.items():
            self.assertGreaterEqual(v, 1, f"C99 kernel {k} was not invoked")

    def test_04_four_way_flywheel_write_recall_and_muse_quarantine(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        wr = fw.write_verified_solve(
            domain="ui",
            summary="export table csv",
            before_source="def f(n):\n    return n < 1\n",
            after_source="def f(n):\n    return n <= 1\n",
            cu_goal_kind="export_csv",
            cu_steps=[{"op": "click", "target": "Export"}, {"op": "type", "text": "data.csv"}],
            hole_bindings={"filename": "data.csv"},
            env_observables=["table_loaded", "toolbar_ready"],
            frame_invariants=["window_open"],
            argv=["sqlite3", "db.sqlite", ".tables"],
            skill_id="sk_export",
        )
        self.assertIn("cu_procedure", wr["written"])
        self.assertIn("action_condition", wr["written"])
        rc = fw.recall_all(
            domain="ui",
            query="export csv",
            cu_goal_kind="export_csv",
            env_observables=["table_loaded", "toolbar_ready"],
            hole_bindings={"filename": "q4.csv"},
            argv=["sqlite3", "db.sqlite", ".tables"],
        )
        self.assertEqual(len(rc["cu_procedures"]), 1)
        # MUSE-Autoskill ledger quarantines consistently failing skills after 3 failures
        pid = str(rc["cu_procedures"][0]["procedure_id"])
        for i in range(3):
            fw.record_skill_outcome(pid, False, note=f"timeout_{i}")
        self.assertTrue(fw.is_quarantined(pid))
        rc2 = fw.recall_all(
            domain="ui",
            cu_goal_kind="export_csv",
            env_observables=["table_loaded", "toolbar_ready"],
            hole_bindings={"filename": "q4.csv"},
        )
        self.assertEqual(len(rc2["cu_procedures"]), 0)

    def test_05_cow_impacted_verifier_and_oracle_audit(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        cow = fw.verify_patch_cow_impacted(
            "def add(a, b):\n    return a - b\ndef mul(a, b):\n    return a * b\n",
            "def add(a, b):\n    return a + b\ndef mul(a, b):\n    return a * b\n",
            "def test_add():\n    assert add(2, 3) == 5\ndef test_mul():\n    assert mul(2, 3) == 6\n",
        )
        self.assertEqual(cow["changed_symbols"], ["add"])
        self.assertEqual(cow["impacted"]["selected_tests"], ["test_add"])
        self.assertTrue(cow["verification"]["passed"])

        oa = fw.audit_oracle(
            "assert f(1) == 2\nassert f(3) == 6\n",
            predicate=lambda x: x > 0,
            positive_examples=[1, 2],
            negative_mutants=[-1, 0],
        )
        self.assertEqual(oa["demand_count"], 2)
        self.assertTrue(oa["can_say_no"])

    def test_06_instruction_contract_compiler(self) -> None:
        ct = bh_compile_instruction_contract("Open report.txt and delete empty lines")
        self.assertEqual(ct["weights"], 0)
        self.assertIn("clauses", ct)
        router = UnifiedCapabilityRouter()
        rr = router.solve({"compile_contract": True, "utterance": "Sort names.csv by column 2"})
        self.assertTrue(rr["solved"])
        self.assertEqual(rr["winning_engine"], "meta.bh_instruction_contract")

    def test_07_lossless_slotted_topdown_estitch_on_real_commits(self) -> None:
        corpus = REPO_ROOT / "canonical/corpus/real_fix_pairs_20261119_V1.json"
        if corpus.exists():
            tasks = json.loads(corpus.read_text())["tasks"]
            res = bh_slotted_topdown_estitch(tasks, mdl_lambda=1.25, max_rules=64, min_support=2)
            self.assertTrue(res["lossless"])
            self.assertGreaterEqual(res["mdl_lambda"], 1.25)
            self.assertGreater(res["k_hat_total"], 1.15)
            self.assertGreater(res["mean_reuse_per_rule"], 3.0)
            self.assertGreater(res["coverage_pct"], 50.0)
            self.assertGreaterEqual(res["cross_repo_rules"], 5)
        else:
            synth = [
                {"repo": f"r{i}", "before": f"def f(a{i}):\n    if a{i} < 0:\n        return -1\n    return a{i}\n",
                 "after": f"def f(a{i}):\n    if a{i} <= 0:\n        return -1\n    return a{i}\n"}
                for i in range(6)
            ]
            res = bh_slotted_topdown_estitch(synth, mdl_lambda=1.25)
            self.assertGreater(res["k_hat_total"], 1.5)

    def test_08_hope_interval_pruner_and_popper_lff(self) -> None:
        hp = bh_hope_order_and_prune(
            ["x - 20", "x + 1", "x * 2", "mystery(x)", "x * 0 - 5"],
            [({"x": (1, 3)}, (2, 6)), ({"x": (4, 5)}, (5, 10))],
        )
        self.assertIn("x - 20", hp["pruned_bot"])
        self.assertIn("x * 0 - 5", hp["pruned_bot"])
        self.assertIn("x + 1", hp["may_top"])
        self.assertEqual(hp["must_top"], ["mystery(x)"])

        pp = bh_popper_lff_induce(
            [{"a": True, "b": True, "c": False, "d": True}, {"a": True, "b": True, "c": True, "d": False}],
            [{"a": True, "b": False, "c": True, "d": True}, {"a": False, "b": True, "c": False, "d": False}],
            ["a", "b", "c", "d"],
            max_len=3,
        )
        self.assertTrue(pp["solved"])
        self.assertEqual(set(pp["clause"]), {"a", "b"})
        self.assertGreater(pp["constraints_learned"], 0)

    def test_09_hindsight_4way_memory_and_agm_universal_propagation(self) -> None:
        entries = [
            {"ts": 1, "entity": "alice", "attr": "prod_access", "text": "Alice has prod access."},
            {"ts": 2, "entity": "bob", "attr": "prod_access", "text": "Bob has prod access."},
            {"ts": 3, "entity": "team alpha", "attr": "policy", "text": "Nobody on team alpha has prod access anymore."},
        ]
        hm = bh_hindsight_4way_memory_query(
            entries,
            "Does Alice have prod access?",
            team_members={"team alpha": ["alice", "carol"]},
        )
        self.assertEqual(len(hm["retracted_by_universal"]), 1)
        self.assertIn("team alpha", hm["top_active"]["entry"]["text"].lower())
        # Temporal travel before retraction (as_of_ts=2) restores Alice's active belief
        hm_past = bh_hindsight_4way_memory_query(
            entries,
            "Does Alice have prod access?",
            as_of_ts=2,
            team_members={"team alpha": ["alice", "carol"]},
        )
        self.assertEqual(len(hm_past["retracted_by_universal"]), 0)
        self.assertIn("alice has prod access", hm_past["top_active"]["entry"]["text"].lower())

        # Also via UnifiedCapabilityRouter
        router = UnifiedCapabilityRouter()
        rr = router.solve({
            "turns": entries,
            "question": "Does Alice have prod access?",
            "team_members": {"team alpha": ["alice", "carol"]},
        })
        self.assertTrue(rr["solved"])
        self.assertEqual(rr["winning_engine"], "mem.bh_hindsight_4way")

    def test_10_ts_and_js_node_test_code_repair(self) -> None:
        if not shutil.which("node"):
            self.skipTest("node not installed")
        ts_src = (
            "export function clamp(x: number, lo: number, hi: number): number {\n"
            "  if (x > lo) return lo;\n"
            "  if (x > hi) return hi;\n"
            "  return x;\n"
            "}\n"
        )
        ts_test = (
            "assert.strictEqual(clamp(5, 0, 10), 5);"
            "assert.strictEqual(clamp(-2, 0, 10), 0);"
            "assert.strictEqual(clamp(15, 0, 10), 10);"
        )
        hit = be_repair_polyglot_snippet(ts_src, language="ts", test_code=ts_test)
        self.assertIsNotNone(hit)
        assert hit is not None
        self.assertTrue(hit["verified_runtime"])
        self.assertIn(": number", hit["patched_source"])
        self.assertIn("x < lo", hit["patched_source"])

    def test_11_simple_interest_and_dbsp_forgetting_aliases(self) -> None:
        self.assertEqual(
            be_solve_dimensional_word_problem("What is the simple interest on $2000 at 5% per year for 3 years?"),
            300,
        )
        self.assertEqual(
            be_solve_dimensional_word_problem("What is the final amount on $2000 at 5% simple interest per year for 3 years?"),
            2300,
        )
        router = UnifiedCapabilityRouter()
        rr = router.solve({
            "forgetting_ops": [
                {"op": "assert", "entity": "user_1", "attr": "role", "value": "admin"},
                {"op": "update", "entity": "user_1", "attr": "role", "value": "editor"},
                {"op": "retract", "entity": "user_1", "attr": "role"},
            ],
            "queries": [{"entity": "user_1", "attr": "role"}],
        })
        self.assertTrue(rr["solved"])
        self.assertEqual(rr["answer"]["ops_applied"], 3)

    def test_12_pure_recursion_memoized_dp_repair_and_itimer(self) -> None:
        # Un-memoized exponential edit distance with classic `1 +` off-by-one bug
        buggy = (
            "def edit_d(s, t):\n"
            "    if not s or not t:\n"
            "        return len(s) or len(t)\n"
            "    if s[0] == t[0]:\n"
            "        return 1 + edit_d(s[1:], t[1:])\n"
            "    return 1 + min(edit_d(s, t[1:]), edit_d(s[1:], t[1:]), edit_d(s[1:], t))\n"
        )
        tcs = [
            "assert edit_d('kitten', 'sitting') == 3",
            "assert edit_d('electron', 'neutron') == 3",
            "assert edit_d('abcdefghij', 'a1c2e3g4i5') == 5",
        ]
        hit = bh_fast_dp_and_loop_repair(buggy, tcs, budget_s=0.5)
        self.assertIsNotNone(hit)
        assert hit is not None
        self.assertIn("return edit_d(s[1:], t[1:])", hit["patched_source"])
        # Infinite loop containment returns False cleanly without hanging
        self.assertFalse(bh_eval_python_candidate_safe("def spin():\n    while True:\n        pass\n", ["spin()"], per_test_timeout_s=0.04))

    def test_13_router_flywheel_cow_and_rgb_dispatch(self) -> None:
        router = UnifiedCapabilityRouter()
        r_st = router.solve({"flywheel_action": "status"})
        self.assertTrue(r_st["solved"])
        self.assertIn("c99_calls", r_st["answer"])
        r_cv = router.solve({
            "cow_verify": True,
            "source": "def f(x):\n    return x - 1\n",
            "candidate_source": "def f(x):\n    return x + 1\n",
            "test_suite_source": "def test_f():\n    assert f(2) == 3\n",
        })
        self.assertTrue(r_cv["solved"])
        r_rgb = router.solve(
            {"rgb_bytes": bytes([0, 0, 0] * 6 + [10, 200, 10] * 3), "width": 3, "height": 3}
        )
        self.assertTrue(r_rgb["solved"])
        self.assertEqual(r_rgb["answer"]["object_count"], 1)

    def test_14_hygiene_zero_regex_and_runtime_file_count(self) -> None:
        be_src = (REPO_ROOT / "canonical/swe_kernel/phase_be_flywheel_and_world_v1.py").read_text()
        tree = ast.parse(be_src)
        has_re = any(
            (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
            or (isinstance(n, ast.ImportFrom) and n.module == "re")
            for n in ast.walk(tree)
        )
        self.assertFalse(has_re, "phase_be_flywheel_and_world_v1.py must stay strictly zero-regex")
        rt_count = len(list((REPO_ROOT / "canonical/runtime").glob("*.py")))
        self.assertEqual(rt_count, 2335, f"canonical/runtime/*.py must remain 2335, got {rt_count}")


if __name__ == "__main__":
    unittest.main()
