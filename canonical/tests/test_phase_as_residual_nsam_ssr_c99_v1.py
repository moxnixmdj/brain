"""Phase AS Verification Suite — 0 neural weights, $0.00, 0 `re.*` calls.

Covers:
  - AS1a: Live `closed_loop_swe_repair_instant` hot-loop mutant schemata batching + BART
          filtering on a realistic 300-line Python module (returns `schemata_batches >= 1`).
  - AS1b: Direct bridges to previously unused `_core_fast.c` C99 exports (`ochiai_sbfl_bitset_u64`,
          `ppr_sparse_f64`, `BMoveIndex`, `FlatTermArena`, `ForesightUnionFind`).
  - AS1c: Bit-exact `18,114 -> 12,001` `estitch_3files` parity after plain-`dict` & skip `(i,j)`.
  - AS2a: `ResidualOperatorGuide` (Study 8, 0 training data, C99 `residual_cosine_batch_f64`),
          including immediate zero-shot transfer to a brand-new unseen operator!
  - AS2b: `TinyBoostedTreeScorer` (Study 26, C99 `gbdt_score_batch_f64`, 0 neural weights) +
          `synthesize_guided_chain` beating blind search on multi-step compositions.
  - AS2c: Dormant poetic gem bridges (`the_relation_is_read_from_the_failing_run_v1` &
          `force_the_value_and_see_v1`).
  - AS3a: `SafeNumericActionModelLearner` (`N-SAM*`, arXiv:2312.10705) — 1-shot delta, exact
          Gauss-Jordan linear equation effects, failure-boundary inequality cut, and safe planning.
  - AS3b: `DBSPBiTemporalMemory` (PR #7254 `DBSPDiscourseMemory` + BM25, zero Memory Tax).
  - AS3c: `SkillDroidReplayBank` (arXiv:2604.14872) — 0-LLM parameterized replay + `>50%`
          failure auto-recompilation flagging.
  - AS4:  `run_ssr_self_play_warmup` (arXiv:2512.18552 x `GRASP`/`STAIR`) — zero-label bug
          injection -> repair -> GRASP-gated skill admission with 0 regressions.
"""
from __future__ import annotations

import unittest
from pathlib import Path
from typing import Any, Dict, List

from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import (
    batch_union_find_c99,
    bridge_angelic_force_expressions,
    bridge_failing_run_relation,
    extract_transform_features,
    flat_arena_hash_freq_c99,
    synthesize_guided_chain,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseASResidualNsamSsrC99V1(unittest.TestCase):
    def test_as1a_hot_loop_schemata_batching_on_large_module(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        pad = "".join(f"def _helper_{i}(v):\n    return (v + {i}) ^ {i + 1}\n" for i in range(150))
        src = pad + (
            "def clamp_high(x, limit):\n"
            "    if x < limit:\n"
            "        return limit\n"
            "    return x\n"
        )
        res = core.closed_loop_swe_repair_instant(
            src,
            ["assert clamp_high(3, 10) == 3", "assert clamp_high(15, 10) == 10"],
        )
        self.assertEqual(res["status"], "repaired", res)
        self.assertIn("x > limit", res["patched_source"])

        # Non-header single-line assignment statement triggers single-compile schemata batching!
        src2 = pad + (
            "def compute_score(a, b):\n"
            "    total = a + b\n"
            "    return total\n"
        )
        res2 = core.closed_loop_swe_repair_instant(
            src2,
            ["assert compute_score(6, 4) == 24", "assert compute_score(5, 3) == 15"],
        )
        self.assertEqual(res2["status"], "repaired", res2)
        self.assertGreaterEqual(res2.get("schemata_batches", 0), 1, res2)

    def test_as1b_core_fast_c99_unification_bridges(self) -> None:
        # 1. Ochiai SBFL bitset C99
        oc = UnifiedZeroWeightCoreV1.ochiai_sbfl_c99(
            fail_masks=[0b11, 0b01, 0b11],
            pass_masks=[0b00, 0b111, 0b1111],
            total_fail=2,
        )
        self.assertTrue(oc["used_c99"], oc)
        self.assertAlmostEqual(oc["scores"][0], 1.0, places=5)
        self.assertGreater(oc["scores"][0], oc["scores"][2])

        # 2. Sparse Personalized PageRank C99
        ppr = UnifiedZeroWeightCoreV1.ppr_graph_rank_c99(
            edges=[(0, 1, 1.0), (1, 2, 1.0), (2, 0, 0.5), (0, 3, 0.1)],
            n_nodes=4,
            seed=[1.0, 0.0, 0.0, 0.0],
        )
        self.assertTrue(ppr["used_c99"], ppr)
        self.assertGreater(ppr["scores"][1], ppr["scores"][3])

        # 3. BMove run-length BWT index
        bm = UnifiedZeroWeightCoreV1.bmove_index_query_c99(
            b"def foo(x): return foo(x) + bar(x)\n", [b"foo", b"bar", b"zzz"]
        )
        self.assertEqual(bm["counts"]["foo"], 2)
        self.assertEqual(bm["counts"]["bar"], 1)
        self.assertEqual(bm["counts"]["zzz"], 0)

        # 4. FlatTermArena + ForesightUnionFind
        fa = flat_arena_hash_freq_c99([("Add", ("Var", "x"), ("Num", 1)), ("Add", ("Var", "x"), ("Num", 1))])
        self.assertEqual(fa["n_roots"], 2)
        self.assertGreaterEqual(fa["unique_hashes"], 1)
        uf = batch_union_find_c99(6, [(0, 1), (1, 2), (4, 5)])
        self.assertEqual(uf["roots"][0], uf["roots"][2])
        self.assertNotEqual(uf["roots"][0], uf["roots"][4])

    def test_as1c_estitch_exact_18114_to_12001_parity(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        cfiles = [
            Path("canonical/runtime/_zw_world_kb.py"),
            Path("canonical/runtime/_zw_eval_harness.py"),
            Path("canonical/runtime/_zw_hcu_autonomous.py"),
        ]
        rep = core.compress_python_files(
            cfiles, max_macros=48, index_infini_gram=False, include_cons=False, raw_spine_rounds=120,
        )
        self.assertEqual(rep.raw_ast_nodes_before, 18114)
        self.assertEqual(rep.raw_ast_nodes_after, 12001)

    def test_as2a_residual_operator_guide_zero_shot_and_c99(self) -> None:
        g = UnifiedZeroWeightCoreV1.new_residual_operator_guide()
        ops = {
            "inc": lambda x: x + 1 if isinstance(x, int) and not isinstance(x, bool) else None,
            "dec": lambda x: x - 1 if isinstance(x, int) and not isinstance(x, bool) else None,
            "abs_v": lambda x: abs(x) if isinstance(x, int) and not isinstance(x, bool) else None,
            "strip": lambda s: s.strip() if isinstance(s, str) else None,
            "lower": lambda s: s.lower() if isinstance(s, str) else None,
            "upper": lambda s: s.upper() if isinstance(s, str) else None,
            "rev_s": lambda s: s[::-1] if isinstance(s, str) else None,
            "sort_l": lambda a: sorted(a) if isinstance(a, list) else None,
            "dedup_l": lambda a: list(dict.fromkeys(a)) if isinstance(a, list) else None,
            "sum_l": lambda a: sum(a) if isinstance(a, list) and all(isinstance(v, int) for v in a) else None,
            "len_v": lambda a: len(a) if isinstance(a, (list, str)) else None,
            "split_c": lambda s: s.split(",") if isinstance(s, str) and "," in s else None,
        }
        for nm, fn in ops.items():
            g.register_operator(nm, fn)

        ranked, used_c = g.rank_operators([([4, 2, 3, 1], [1, 2, 3, 4])])
        self.assertTrue(used_c)
        self.assertEqual(ranked[0][0], "sort_l")

        # Zero-shot transfer to a BRAND-NEW unseen operator added on the fly!
        g.register_operator("abs_list", lambda a: [abs(v) for v in a] if isinstance(a, list) and all(isinstance(v, int) for v in a) else None)
        ranked_new, _ = g.rank_operators([([-3, 2, -5], [3, 2, 5])])
        self.assertIn("abs_list", [nm for nm, _ in ranked_new[:2]])

    def test_as2b_tiny_boosted_tree_c99_and_guided_chain_beats_blind(self) -> None:
        g = UnifiedZeroWeightCoreV1.new_residual_operator_guide()
        # Add 16 operators including distractors before the needed ones (worst-case blind ordering)
        distractors = {
            f"d_pad_{k}": (lambda x, _k=k: x + ("_" * (_k + 1)) if isinstance(x, str) else None)
            for k in range(10)
        }
        core_ops = {
            "upper": lambda s: s.upper() if isinstance(s, str) else None,
            "rev_s": lambda s: s[::-1] if isinstance(s, str) else None,
            "len_v": lambda s: len(s) if isinstance(s, (str, list)) else None,
            "strip": lambda s: s.strip() if isinstance(s, str) else None,
            "lower": lambda s: s.lower() if isinstance(s, str) else None,
            "sort_l": lambda a: sorted(a) if isinstance(a, list) else None,
            "dedup_l": lambda a: list(dict.fromkeys(a)) if isinstance(a, list) else None,
        }
        for nm, fn in {**distractors, **core_ops}.items():
            g.register_operator(nm, fn)

        # Guided 2-step chain beats blind BFS sharply in evaluations!
        ex = [("  HeLLo  ", "hello"), ("  WoRLD ", "world")]
        blind = synthesize_guided_chain(g, ex, max_depth=3, max_evals=1500, guided=False)
        guided = synthesize_guided_chain(g, ex, max_depth=3, max_evals=1500, guided=True)
        self.assertTrue(guided["found"], guided)
        self.assertLess(guided["evals"], blind["evals"])

        # Train C99 shallow boosted tree scorer (Study 26, 0 neural weights)
        sc = UnifiedZeroWeightCoreV1.new_tiny_boosted_scorer(max_trees=32, max_depth=2)
        X, y = [], []
        op_desc = {nm: d for nm, _, d in g.ops}
        pos_pairs = [
            (("  ABC ", "abc"), "strip"),
            (("  XYZ ", "xyz"), "strip"),
            (("ABC", "abc"), "lower"),
            (("Hello", "hello"), "lower"),
            (([3, 1, 2], [1, 2, 3]), "sort_l"),
            (([5, 2, 4, 2], [2, 4, 5]), "dedup_l"),
        ]
        for (a, b), good_op in pos_pairs:
            rv = extract_transform_features(a, b)
            for nm, desc in op_desc.items():
                X.append(rv + desc)
                y.append(1.0 if nm == good_op else 0.0)
        fit_info = sc.fit(X, y)
        self.assertGreater(fit_info["n_trees"], 0)
        preds, used_c = sc.score_batch(X[:4])
        self.assertTrue(used_c)
        self.assertEqual(len(preds), 4)

    def test_as2c_dormant_poetic_gem_bridges(self) -> None:
        rel = bridge_failing_run_relation(
            {"expected": "'hello'", "actual": "'world'"},
            message="AssertionError: DID NOT RAISE ValueError",
        )
        self.assertEqual(rel["weights"], 0)
        exprs = bridge_angelic_force_expressions(
            "x", {"x": 3, "y": 5}, "def add(x, y):\n    return x\n", "add"
        )
        self.assertIsInstance(exprs, list)

    def test_as3a_nsam_safe_numeric_action_model_and_planner(self) -> None:
        ns = UnifiedZeroWeightCoreV1.new_nsam_numeric_learner()
        # 1-shot constant-delta resource action: charge (+2 energy), dash (-3 energy, reach mid), unlock (-1 key)
        ns.observe(["at_start"], {"energy": 0, "keys": 1}, "charge", ["at_start"], {"energy": 2, "keys": 1}, succeeded=True)
        # Failure boundary cut: dash fails at energy=2, succeeds at energy=3 -> safe guard energy > 2!
        ns.observe(["at_start"], {"energy": 2, "keys": 1}, "dash", ["at_start"], {"energy": 2, "keys": 1}, succeeded=False)
        ns.observe(["at_start"], {"energy": 3, "keys": 1}, "dash", ["at_door"], {"energy": 0, "keys": 1}, succeeded=True)
        ns.observe(["at_door"], {"energy": 0, "keys": 1}, "unlock", ["at_goal"], {"energy": 0, "keys": 0}, succeeded=True)

        self.assertFalse(ns.is_applicable(frozenset(["at_start"]), {"energy": 2, "keys": 1}, "dash"))
        self.assertTrue(ns.is_applicable(frozenset(["at_start"]), {"energy": 4, "keys": 1}, "dash"))

        plan = ns.plan_to_goal(
            ["at_start"], {"energy": 0, "keys": 1}, lambda b, n: "at_goal" in b
        )
        self.assertEqual(plan, ["charge", "charge", "dash", "unlock"])

        # Exact Gauss-Jordan linear equation effect: x' = 2*x + 1 (non-constant delta!)
        ns.observe([], {"x": 1}, "grow", [], {"x": 3}, succeeded=True)
        ns.observe([], {"x": 4}, "grow", [], {"x": 9}, succeeded=True)
        _, pred = ns.predict(frozenset(), {"x": 10}, "grow")
        self.assertAlmostEqual(pred["x"], 21.0, places=5)

    def test_as3b_dbsp_bitemporal_memory_and_bm25(self) -> None:
        mem = UnifiedZeroWeightCoreV1.new_dbsp_memory()
        mem.assert_fluent("alice", "lives_in", "cairo")
        t1 = mem.current_tick
        mem.assert_fluent("alice", "lives_in", "paris")
        self.assertEqual(mem.query_current("alice", "lives_in"), ["paris"])
        self.assertEqual(mem.query_at_tick("alice", "lives_in", t1), ["cairo"])

        mem.ingest_text("Deploy script checks checksum before uploading release tarball.", doc_id="d1")
        mem.ingest_text("Database migration rotates connection pool credentials.", doc_id="d2")
        hits = mem.bm25_search("release tarball checksum")
        self.assertEqual(hits[0][0], "d1")

    def test_as3c_skilldroid_zero_llm_replay_and_auto_recompile(self) -> None:
        bank = UnifiedZeroWeightCoreV1.new_skilldroid_bank(recompile_threshold=0.5)
        bank.compile_trajectory(
            "sk_save_file",
            app="editor",
            intent_tokens=("save", "file", "as"),
            slot_names=("filename",),
            steps=[
                {"action": "type", "locator": {"role": "textbox", "name": "Filename"}, "value": "{filename}"},
                {"action": "click", "locator": {"role": "button", "name": "Save"}},
            ],
        )
        matched = bank.match_skill("Please save file as report.txt", app="editor")
        self.assertIsNotNone(matched)
        ui: List[Dict[str, Any]] = [
            {"id": "t1", "role": "textbox", "name": "Filename"},
            {"id": "b1", "role": "button", "name": "Save"},
        ]
        log: List[Any] = []
        r1 = bank.replay(
            "sk_save_file",
            {"filename": "report.txt"},
            lambda: ui,
            lambda act, nd, val: (log.append((act, nd["id"], val)), True)[1],
        )
        self.assertTrue(r1["ok"])
        self.assertEqual(r1["llm_calls"], 0)
        self.assertEqual(log, [("type", "t1", "report.txt"), ("click", "b1", None)])

        # Simulate UI drift removing Save button -> 2 consecutive failures -> fail_rate 2/3 > 0.5 -> needs_recompile!
        broken_ui = [{"id": "t1", "role": "textbox", "name": "Filename"}]
        f1 = bank.replay("sk_save_file", {"filename": "a.txt"}, lambda: broken_ui, lambda a, n, v: True)
        self.assertFalse(f1["ok"])
        self.assertFalse(f1["needs_recompile"])  # 1/2 = 0.50 not > 0.50
        f2 = bank.replay("sk_save_file", {"filename": "b.txt"}, lambda: broken_ui, lambda a, n, v: True)
        self.assertFalse(f2["ok"])
        self.assertTrue(f2["needs_recompile"])  # 2/3 > 0.50!
        self.assertIsNone(bank.match_skill("save file as c.txt", app="editor"))

    def test_as4_ssr_zero_label_self_play_repo_warmup(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        clean_mod = (
            "def safe_ratio(a, b):\n"
            "    if b == 0:\n"
            "        return 0\n"
            "    return a // b\n\n"
            "def is_adult(age):\n"
            "    return age >= 18\n\n"
            "def total_with_fee(x):\n"
            "    return x + 5\n"
        )
        tests = [
            "assert safe_ratio(10, 2) == 5",
            "assert safe_ratio(10, 0) == 0",
            "assert is_adult(18) is True",
            "assert is_adult(17) is False",
            "assert total_with_fee(10) == 15",
        ]
        rep = core.run_ssr_self_play_warmup(clean_mod, tests, max_bugs=6)
        self.assertGreaterEqual(rep["bugs_injected"], 3, rep)
        self.assertGreaterEqual(rep["bugs_solved"], 2, rep)
        self.assertGreaterEqual(rep["skills_admitted"], 1, rep)
        self.assertEqual(rep["weights"], 0)


if __name__ == "__main__":
    unittest.main()
