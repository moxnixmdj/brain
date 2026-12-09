"""Phase AZ (AZ1-AZ6): Bipartite Getafix minimal-edit synthesis, dormant execution-demand engines,
IW(k) novelty + OPINE-World ontology-error explorer, LongMemOS SHA-256 supersedes ledger +
Memanto 13 typed memory categories, and automated 3-factor P(x in G) error anatomy.

Zero neural weights (pure 0-wt default), zero new `canonical/runtime/*.py` files, zero `re.*`.
"""

from __future__ import annotations

import ast
from pathlib import Path
import tempfile
import unittest

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1 as UnifiedZeroWeightCore
from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import (
    BipartiteGetafixEditBank,
    MEMANTO_MEMORY_CATEGORIES,
    _az_minimal_span_edit,
    _az_pair_deleted_added_lines,
)


class TestPhaseAZGetafixDemandIWLedger(unittest.TestCase):
    def test_01_az1_bipartite_pairing_and_minimal_span(self) -> None:
        dels = [
            "    def compute(self, x):",
            "        if x is None or x < 0:",
            "            raise ValueError(msg)",
        ]
        adds = [
            "    def compute(self, x, *, strict=False):",
            "        if x is None or x <= 0:",
            "            raise ValueError(msg)",
        ]
        pairs = _az_pair_deleted_added_lines(dels, adds, min_jaccard=0.45)
        self.assertEqual(len(pairs), 2)
        os_, ns_ = _az_minimal_span_edit("if x is None or x < 0:", "if x is None or x <= 0:")
        self.assertEqual((os_, ns_), ("", "="))
        os2, ns2 = _az_minimal_span_edit("raise RuntimeError(msg)", "raise ValueError(msg)")
        # Both end in "eError(msg)", so exact character-minimal span strips the shared "e"
        self.assertEqual((os2, ns2), ("Runtim", "Valu"))

    def test_02_az1_getafix_bank_cross_repo_vs_same_repo(self) -> None:
        bank = BipartiteGetafixEditBank()
        bank.observe_pair("x = self.old_api(a, b)", "x = self.new_api(a, b)", repo="repoA")
        bank.observe_pair("y = self.old_api(c, d)", "y = self.new_api(c, d)", repo="repoA")
        # Cross-repo query from repoB MUST see repoA's rule
        from_b = bank.propose(["z = self.old_api(e, f)"], repo="repoB", cross_repo_only=True, top_k=3)
        self.assertTrue(from_b)
        self.assertEqual(from_b[0]["stmt"], "z = self.new_api(e, f)")
        # Cross-repo query from repoA MUST exclude rules seen only inside repoA
        from_a_x = bank.propose(["z = self.old_api(e, f)"], repo="repoA", cross_repo_only=True, top_k=3)
        self.assertEqual(from_a_x, [])
        # Same-repo query from repoA MUST rank repoA's rule #1
        from_a_same = bank.propose(["z = self.old_api(e, f)"], repo="repoA", cross_repo_only=False, top_k=3)
        self.assertEqual(from_a_same[0]["stmt"], "z = self.new_api(e, f)")

    def test_03_az1_live_real_upstream_systematic_edit_corpus_all_3_modes(self) -> None:
        # Strict non-circular chronological split (train 224 hunks precede test 97 hunks) at k=20
        r_base = UnifiedZeroWeightCore.evaluate_systematic_edit_corpus(
            causal_online=True, use_bipartite_getafix=False, top_k=20
        )
        r_static = UnifiedZeroWeightCore.evaluate_systematic_edit_corpus(
            causal_online=False, use_bipartite_getafix=True, edit_slots=4, top_k=20
        )
        r_xrepo = UnifiedZeroWeightCore.evaluate_systematic_edit_corpus(
            causal_online=True, use_bipartite_getafix=True, edit_slots=4, cross_repo_only=True, top_k=20
        )
        r_full = UnifiedZeroWeightCore.evaluate_systematic_edit_corpus(
            causal_online=True, use_bipartite_getafix=True, edit_slots=4, cross_repo_only=False, top_k=20
        )
        self.assertEqual(r_full["test_hunks"], 97)
        self.assertEqual(r_full["weights"], 0)
        # Bipartite pairing beats old 1-to-1 baseline strictly in static, cross-repo, AND full causal modes!
        self.assertGreaterEqual(r_static["exact_hits"], 14)
        self.assertGreaterEqual(r_xrepo["exact_hits"], 14)
        self.assertGreater(r_full["exact_hits"], r_base["exact_hits"])
        self.assertGreaterEqual(r_full["exact_hits"], 20)
        self.assertGreaterEqual(r_full["alpha_hits"], 31)
        self.assertGreaterEqual(r_full["getafix_pairs_observed"], 250)

    def test_04_az2_repair_pipeline_dormant_execution_demand_engines(self) -> None:
        src = (
            "def scale_bias(x, y):\n"
            "    if x > 0:\n"
            "        return x - y\n"
            "    return 0\n"
        )
        res = UnifiedZeroWeightCore.run_unified_repair_pipeline(
            src,
            [3],
            edit_examples=[("return a.legacy_fn(z)", "return a.modern_fn(z)")],
            oe_envs=[{"x": 2, "y": 5}, {"x": 3, "y": 4}, {"x": 10, "y": 1}],
            oe_targets=[7, 7, 11],
            demand={"expected": 7},
            evidence_checks=[("unit_1", True, 0.2), ("unit_2", True, 0.2), ("unit_3", True, 0.2)],
            top_k=20,
        )
        self.assertEqual(res["weights"], 0)
        self.assertFalse(res["residual_prior_used"])
        self.assertTrue(res["structural_fp64"])
        self.assertGreaterEqual(res["relation_sites_count"], 1)
        self.assertGreater(res["angelic_oe_proposed"], 0)
        self.assertGreater(res["demand_proposed"], 0)
        inv = set(res["organs_invoked"])
        for req in (
            "the_relation_is_read_from_the_failing_run_v1",
            "petri_cow_splicing_engine_v1",
            "angelic_oe_synthesizer_v1",
            "the_assertion_is_the_demand_v1",
            "futamura_leapfrog_kernel_v1.ConformalEValueGate",
        ):
            self.assertIn(req, inv)
        stmts = [c["stmt"] for c in res["candidates"]]
        self.assertTrue(any(s in ("return (x + y)", "return x + y", "return (y + x)", "return y + x") for s in stmts), stmts[:8])
        self.assertIsNotNone(res["conformal_gate"])
        self.assertTrue(res["conformal_gate"].get("admit") or res["conformal_gate"].get("e_value", 0.0) > 1.0)

    def test_05_az2_cdcl_nogood_prunes_failed_patches(self) -> None:
        src = "def f(a):\n    return a.old_name()\n"
        r1 = UnifiedZeroWeightCore.run_unified_repair_pipeline(
            src, [2], edit_examples=[("return x.old_name()", "return x.new_name()")], top_k=10
        )
        self.assertIn("return a.new_name()", [c["stmt"] for c in r1["candidates"]])
        r2 = UnifiedZeroWeightCore.run_unified_repair_pipeline(
            src,
            [2],
            edit_examples=[("return x.old_name()", "return x.new_name()")],
            failed_patches=["return a.new_name()"],
            top_k=10,
        )
        self.assertNotIn("return a.new_name()", [c["stmt"] for c in r2["candidates"]])
        self.assertGreaterEqual(r2["nogoods_pruned"], 1)
        self.assertIn("inverted_flywheel_core_v1.CDCLNogoodMemory", r2["organs_invoked"])

    def test_06_az2_opt_in_residual_prior_hook_and_js_detection(self) -> None:
        src = "def g(v):\n    return v\n"
        res_off = UnifiedZeroWeightCore.run_unified_repair_pipeline(src, [2], top_k=5)
        self.assertFalse(res_off["residual_prior_used"])

        res_on = UnifiedZeroWeightCore.run_unified_repair_pipeline(
            src, [2], residual_prior_fn=lambda _s, _l, _i: ["return abs(v)"], top_k=10
        )
        self.assertTrue(res_on["residual_prior_used"])
        self.assertIn("return abs(v)", [c["stmt"] for c in res_on["candidates"]])

        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "package.json").write_text('{"name":"demo","version":"1.0.0"}\n', encoding="utf-8")
            (Path(td) / "index.js").write_text("module.exports = (x) => x + 1;\n", encoding="utf-8")
            r_js = UnifiedZeroWeightCore.run_unified_repair_pipeline(src, [2], workspace_dir=td, top_k=5)
            self.assertTrue(r_js["is_js_ts_workspace"])
            self.assertIn("multilang_causal_swe_engine_v1", r_js["organs_invoked"])

    def test_07_az3_iterated_width_search_prunes_exponential_distractors(self) -> None:
        # 12 irrelevant toggle switches (2^12 = 4096 combinations!) + 1 real 3-step goal chain
        init = {("pos", 0)} | {("sw", i, 0) for i in range(12)}

        def succ(st: frozenset):
            out = []
            for p in range(3):
                if ("pos", p) in st:
                    ns = (st - {("pos", p)}) | {("pos", p + 1)}
                    out.append((f"step_{p+1}", ns))
            for i in range(12):
                if ("sw", i, 0) in st:
                    out.append((f"flip_{i}", (st - {("sw", i, 0)}) | {("sw", i, 1)}))
            return out

        res = UnifiedZeroWeightCore.iterated_width_search(
            init, lambda s: ("pos", 3) in s, succ, max_width=2, max_expansions=500
        )
        self.assertTrue(res["found"])
        self.assertEqual(res["width_solved"], 1)
        self.assertEqual(len(res["plan"]), 3)
        self.assertLess(res["expansions"], 40)
        self.assertGreater(res["pruned_non_novel"], 50)
        self.assertEqual(res["weights"], 0)

    def test_08_az3_world_loop_iw_planner_and_opine_ontology_probe(self) -> None:
        loop = UnifiedZeroWeightCore.build_interactive_world_loop()
        ot = {"k1": "key", "d1": "door"}
        # Consistent deterministic action `grab`
        loop.observe_transition(
            {("free",), ("here", "k1")}, ("grab", ("k1",)), {("hold", "k1")}, obj_types=ot
        )
        loop.observe_transition(
            {("free",), ("here", "k1")}, ("grab", ("k1",)), {("hold", "k1")}, obj_types=ot
        )
        # Surpriseful action `unlock` (first trial observed, second trial reveals unexpected extra effect!)
        loop.observe_transition(
            {("hold", "k1"), ("shut", "d1")}, ("unlock", ("k1", "d1")), {("hold", "k1"), ("open", "d1")}, obj_types=ot
        )
        loop.observe_transition(
            {("hold", "k1"), ("shut", "d1")},
            ("unlock", ("k1", "d1")),
            {("hold", "k1"), ("open", "d1"), ("alarm", "d1")},
            obj_types=ot,
        )
        stats = loop.ontology_error_stats()
        self.assertEqual(stats["total_trials"], 4)
        self.assertGreater(stats["per_action"]["unlock"]["bayesian_error"], stats["per_action"]["grab"]["bayesian_error"])

        probe = loop.select_epistemic_probe(
            {("free",), ("here", "k1"), ("shut", "d1")},
            ["k1", "d1"],
            candidate_actions=[("grab", ("k1",)), ("unlock", ("k1", "d1")), ("inspect", ("d1",))],
            obj_types=ot,
        )
        # Unseen schema `inspect` must rank #1, and surprising `unlock` ahead of already-mastered `grab`!
        order = [p["action"][0] for p in probe["probes"]]
        self.assertEqual(order[0], "inspect")
        self.assertLess(order.index("unlock"), order.index("grab"))

        plan_iw = loop.plan_to_goal(
            {("free",), ("here", "k1"), ("shut", "d1")},
            {("open", "d1")},
            ["k1", "d1"],
            obj_types=ot,
            planner="iw",
        )
        self.assertTrue(plan_iw["found"])
        self.assertEqual(plan_iw["planner"], "iw")
        self.assertIn("iterated_width_search", plan_iw["organs_unified"])

    def test_09_az4_longmemos_sha256_supersedes_chain_and_memanto_13_categories(self) -> None:
        self.assertEqual(len(MEMANTO_MEMORY_CATEGORIES), 13)
        chunks = [
            {"op": "assert", "key": "alice.city", "value": "NYC", "category": "fact"},
            {"op": "assert", "key": "alice.theme", "value": "dark", "category": "preference"},
            {"op": "assert", "key": "deploy.policy", "value": "never_force_push", "category": "instruction"},
            {"op": "assert", "key": "alice.city", "value": "Cairo", "category": "fact"},
            {"op": "assert", "key": "build.error", "value": "OOM", "category": "error"},
            {"op": "retract", "key": "build.error", "reason": "fixed"},
        ]
        res = UnifiedZeroWeightCore.consolidate_incremental_facts(
            chunks,
            [
                {"op": "supersedes_chain", "key": "alice.city"},
                {"op": "by_category", "category": "preference"},
                {"op": "by_category", "category": "error"},
                "alice.city",
            ],
        )
        self.assertTrue(res["ledger_verified"])
        self.assertEqual(res["ledger_entries"], 6)
        self.assertEqual(len(res["memory_categories_schema"]), 13)
        chain = res["answers"][0]["value"]
        self.assertEqual(len(chain), 2)
        self.assertIsNone(chain[0]["supersedes_seq"])
        self.assertEqual(chain[1]["supersedes_seq"], chain[0]["seq"])
        self.assertEqual(chain[1]["supersedes_hash"], chain[0]["entry_hash"])
        self.assertEqual(res["answers"][1]["value"][0]["key"], "alice.theme")
        self.assertEqual(res["answers"][2]["status"], "UNCERTAIN__ABSENCE_WITNESS")
        self.assertEqual(res["answers"][3]["value"], "Cairo")
        self.assertIn("LongMemOS_SupersedesLedger", res["organs_unified"])
        self.assertIn("Memanto_13CategoryRouter", res["organs_unified"])

    def test_10_az5_compile_world_jit_wires_environment_broker(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "pyproject.toml").write_text("[project]\nname='mini'\n", encoding="utf-8")
            (Path(td) / "README.md").write_text("Run pytest tests/ to verify.\n", encoding="utf-8")
            jit = UnifiedZeroWeightCore.compile_world_jit(workspace_dir=td, allow_network=False)
            self.assertEqual(jit["weights"], 0)
            self.assertIn("the_environment_broker_v1", jit["organs_unified"])
            self.assertTrue(jit["fm_index_ready"])

    def test_11_az5_automated_3factor_error_anatomy(self) -> None:
        ana = UnifiedZeroWeightCore.audit_3factor_error_anatomy()
        self.assertEqual(ana["weights"], 0)
        self.assertEqual(ana["test_hunks"], 97)
        self.assertGreater(ana["train_bipartite_pairs"], 300)
        self.assertGreater(ana["test_hunks_with_bipartite_pair"], 50)
        self.assertEqual(sum(ana["buckets"].values()), 97)
        self.assertIn("4_novel_alpha_modify_deleted_line", ana["buckets"])

    def test_12_az6_zero_regex_and_zero_new_runtime_files_invariant(self) -> None:
        rt_dir = Path("canonical/runtime")
        self.assertEqual(len(list(rt_dir.glob("*.py"))), 2335)
        for rel in (
            "canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py",
            "canonical/runtime/unified_zero_weight_core_v1.py",
        ):
            tree = ast.parse(Path(rel).read_text(encoding="utf-8"))
            re_imports = [
                n for n in ast.walk(tree)
                if isinstance(n, ast.Import) and any(a.name == "re" for a in n.names)
            ] + [
                n for n in ast.walk(tree)
                if isinstance(n, ast.ImportFrom) and n.module == "re"
            ]
            self.assertEqual(re_imports, [], f"Forbidden `re` import in {rel}")


if __name__ == "__main__":
    unittest.main()
