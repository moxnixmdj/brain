"""Phase AY verification suite: search algorithms, memory/retrieval, world JIT, causal JitRL, 0-wt & 0-re."""
from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1 as Core


class TestPhaseAYUnificationV1(unittest.TestCase):
    """End-to-end deterministic tests for Phase AY1–AY5 (strictly zero neural weights, zero new re.*)."""

    def test_01_zero_new_regex_and_zero_weights_contract(self) -> None:
        """Edited kernel spine modules remain strictly free of `re` module imports/calls."""
        for rel in (
            "canonical/runtime/unified_zero_weight_core_v1.py",
            "canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py",
        ):
            src = Path(rel).read_text(encoding="utf-8")
            tree = ast.parse(src)
            re_imports = [
                n
                for n in ast.walk(tree)
                if (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
                or (isinstance(n, ast.ImportFrom) and n.module == "re")
            ]
            self.assertEqual(re_imports, [], f"unexpected `re` import in {rel}")
        p56_src = Path("canonical/runtime/unified_zero_weight_core_p56_v1.py").read_text(encoding="utf-8")
        p56_tree = ast.parse(p56_src)
        re_calls = [
            n
            for n in ast.walk(p56_tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id == "re"
        ]
        self.assertLessEqual(len(re_calls), 4, "p56.py must not add new re.* calls")

    def test_02_ay1_p56_slotted_estitch_exact_compression_preserved(self) -> None:
        """AY1 p56 micro-optimizations preserve lossless macro compression (3.667x node ratio)."""
        from canonical.runtime import unified_zero_weight_core_p56_v1 as p56

        terms = [
            ("add", ("mul", ("var", f"x{i}"), ("const", "3")), ("sub", ("var", f"y{i}"), ("const", "1")))
            for i in range(18)
        ]
        compressed, report = p56.estitch_compress_corpus(terms, max_macros=8, enable_flex_slots=True)
        self.assertEqual(len(compressed), len(terms))
        self.assertGreater(report.node_compression_ratio, 3.0)
        self.assertGreaterEqual(len(report.macros_learned), 2)
        # Also directly exercise _slotted_estitch_depth_pass and _flexible_arity_slotted_pass
        mm: dict = {}
        learned: list = []
        rew, added = p56._slotted_estitch_depth_pass(list(terms), mm, [0], learned, shell_depth=3)
        self.assertEqual(len(rew), len(terms))
        self.assertGreaterEqual(added, 0)
        rew2 = p56._flexible_arity_slotted_pass(rew, mm, learned, max_macros=16)
        self.assertEqual(len(rew2), len(terms))

    def test_03_ay2a_unified_repair_pipeline_invokes_dormant_mega_engines(self) -> None:
        """run_unified_repair_pipeline genuinely exercises dormant SWE engines + GraphTM + LZ78."""
        src = (
            "from itertools import islice\n"
            "def take_rest(seq, count):\n"
            "    val = legacy_norm(count)\n"
            "    return list(islice(seq, count - 1))\n"
        )
        rp = Core.run_unified_repair_pipeline(
            src,
            [4],
            edit_examples=[("val = legacy_norm(count)", "val = modern_norm(count)")],
            instruction="return normalized slice",
            top_k=10,
        )
        self.assertEqual(rp["weights"], 0)
        organs = set(rp["organs_invoked"])
        for expected in (
            "semantic_causal_engine_v1",
            "egraph_and_deductive_synthesizer_v1",
            "cow_angelic_zygote_v1",
            "GraphTsetlinASTClassifier",
            "LZ78UniversalPredictor",
            "UnifiedAddSynthesizer",
            "BluePencilEditLearner",
        ):
            self.assertIn(expected, organs)
        self.assertGreater(rp["uir_nodes_lowered"], 0)
        self.assertTrue(rp["egraph_deductive_ready"])
        self.assertEqual(rp["boundary_vectors_count"], 64)
        self.assertGreater(rp["ast_graph_nodes"], 0)
        self.assertGreater(len(rp["candidates"]), 0)
        # C99 LZ78 produces distinct bits_per_symbol scores alongside cmix_bpb
        self.assertIn("lz78_bpb", rp["candidates"][0])
        self.assertGreater(rp["candidates"][0]["lz78_bpb"], 0.0)

    def test_04_ay2b_causal_jitrl_systematic_edit_non_regression(self) -> None:
        """Strictly causal JitRL additive advantage does not regress chronological real-diff recall."""
        r_static = Core.evaluate_systematic_edit_corpus(causal_online=False)
        r_causal = Core.evaluate_systematic_edit_corpus(causal_online=True, use_jitrl=True)
        self.assertEqual(r_causal["weights"], 0)
        self.assertTrue(r_causal["chronological_split"])
        self.assertTrue(r_causal["use_jitrl"])
        self.assertGreater(r_causal["jitrl_updates"], 0)
        self.assertGreaterEqual(r_causal["exact_hits"], r_static["exact_hits"])
        self.assertGreaterEqual(r_causal["alpha_hits"], r_static["alpha_hits"])
        self.assertGreaterEqual(r_causal["exact_hits"], 11)
        self.assertGreaterEqual(r_causal["alpha_hits"], 22)

    def test_05_ay3_root_levin_tree_search_reroot_and_cm_speedup(self) -> None:
        """√LTS bottleneck rerooting and LTS+CM demo prior mixing both cut expansions sharply."""
        def succ(st):
            kind, d, tag = st
            if kind == "main" and d < 6:
                out = [(f"m{d}", ("main", d + 1, 0), 0.10)]
                for k in range(1, 4):
                    out.append((f"d{k}", ("decoy", 1, tag * 100 + d * 10 + k), 0.30))
                return out
            if kind == "decoy" and d < 4:
                return [(f"x{k}", ("decoy", d + 1, tag * 10 + k), 0.333) for k in range(3)]
            return []

        goal = lambda s: s == ("main", 6, 0)
        r_plain = Core.root_levin_tree_search(("main", 0, 0), goal, succ, max_expansions=4000)
        r_rr = Core.root_levin_tree_search(
            ("main", 0, 0),
            goal,
            succ,
            reroot_fn=lambda s, d: 1.0 if s[0] == "main" and s[1] in (2, 4) else 0.01,
            max_expansions=4000,
        )
        r_cm = Core.root_levin_tree_search(
            ("main", 0, 0),
            goal,
            succ,
            demo_trajectories=[[((("main", i, 0)), f"m{i}") for i in range(6)]],
            max_expansions=4000,
        )
        self.assertTrue(r_plain["found"])
        self.assertTrue(r_rr["found"])
        self.assertTrue(r_cm["found"])
        self.assertEqual(r_rr["plan"], [f"m{i}" for i in range(6)])
        self.assertLess(r_rr["expansions"], r_plain["expansions"])
        self.assertGreater(r_rr["rerooted_expansions"], 0)
        self.assertLess(r_cm["expansions"], r_plain["expansions"])
        self.assertEqual(r_rr["weights"], 0)

    def test_06_ay3_world_loop_root_lts_planner(self) -> None:
        """UnifiedInteractiveWorldLoop.plan_to_goal supports planner='root_lts' cleanly."""
        wl = Core.build_interactive_world_loop()
        s0 = {("at", "r1", "a"), ("locked", "d1"), ("has_key", "r1")}
        s1 = {("at", "r1", "a"), ("open", "d1"), ("has_key", "r1")}
        s2 = {("at", "r1", "b"), ("open", "d1"), ("has_key", "r1")}
        wl.observe_transition(
            s0,
            ("unlock", ("r1", "d1")),
            s1,
            obj_types={"r1": "agent", "d1": "door", "a": "room", "b": "room"},
        )
        wl.observe_transition(s1, ("move", ("r1", "d1", "a", "b")), s2)
        plan = wl.plan_to_goal(s0, {("at", "r1", "b")}, ["r1", "d1", "a", "b"], planner="root_lts")
        self.assertTrue(plan["solved"])
        self.assertEqual(plan["planner"], "root_lts")
        self.assertEqual(plan["plan"], [("unlock", ("r1", "d1")), ("move", ("r1", "d1", "a", "b"))])
        self.assertIn("root_levin_tree_search", plan["organs_unified"])

    def test_07_ay3_bee_search_cost_optimal_oe_synthesis(self) -> None:
        """Bee Search finds minimum-cost affine expression with observational equivalence pruning."""
        examples = [((1,), 4), ((2,), 7), ((3,), 10), ((5,), 16)]
        res = Core.bee_search_synthesize(
            examples,
            terminals=[
                ("x", lambda a: a[0], 1),
                ("1", lambda a: 1, 1),
                ("2", lambda a: 2, 2),
                ("3", lambda a: 3, 2),
            ],
            operators=[
                ("add", 2, lambda a, b: a + b, 1),
                ("mul", 2, lambda a, b: a * b, 1),
                ("sub", 2, lambda a, b: a - b, 2),
                ("sq", 1, lambda a: a * a, 3),
            ],
            max_cost=10,
        )
        self.assertTrue(res["found"])
        self.assertEqual(res["cost"], 6)
        self.assertEqual(res["max_allocated_cost"], 6)
        self.assertLess(res["unique_oe"], res["allocated"])
        self.assertEqual(res["weights"], 0)

    def test_08_ay3_popper_maxsynth_exact_and_noisy_ilp(self) -> None:
        """Popper/MaxSynth recovers exact Horn clause under both clean and noisy labels with pruning."""
        items = [
            {
                "even": i % 2 == 0,
                "gt10": i > 10,
                "mod3": i % 3 == 0,
                "d1": (i * 7) % 5 == 0,
                "d2": i % 4 == 0,
                "d3": i > 25,
            }
            for i in range(40)
        ]
        pos = [it for it in items if it["even"] and it["gt10"]]
        neg = [it for it in items if not (it["even"] and it["gt10"])]
        preds = {k: (lambda x, kk=k: x[kk]) for k in ("even", "gt10", "mod3", "d1", "d2", "d3")}

        clean = Core.popper_maxsynth_learn(pos, neg, preds, allow_noise=False)
        self.assertEqual(clean["accuracy"], 1.0)
        self.assertEqual(clean["fp"], 0)
        self.assertEqual(clean["fn"], 0)
        self.assertEqual([sorted(c) for c in clean["clauses"]], [["even", "gt10"]])
        self.assertGreater(clean["pruned"], 0)

        noisy = Core.popper_maxsynth_learn(pos + neg[:2], neg[2:], preds, allow_noise=True)
        self.assertEqual([sorted(c) for c in noisy["clauses"]], [["even", "gt10"]])
        self.assertGreaterEqual(noisy["accuracy"], 0.95)
        self.assertGreater(noisy["pruned"], 0)
        self.assertEqual(noisy["weights"], 0)

    def test_09_ay4_egtj_retrieve_ranks_ood_technical_docs(self) -> None:
        """EGTJ zero-weight hybrid retriever (BM25 + zlib NCD + Jaccard + RandomIndexing) ranks top-1."""
        docs = [
            ("d1", "postgres database connection pool timeout configuration retry"),
            ("d2", "kubernetes pod crashloopbackoff memory oom killed container"),
            ("d3", "python asyncio event loop socket timeout handling retry"),
            ("d4", "oauth2 bearer jwt token signature verification expired"),
        ]
        res = Core.egtj_retrieve("database pool connection timeout postgres", docs, top_k=2)
        self.assertEqual(res["weights"], 0)
        self.assertTrue(res["used_random_indexing"])
        self.assertEqual(res["results"][0]["doc_id"], "d1")
        self.assertGreater(res["results"][0]["score"], res["results"][1]["score"])

    def test_10_ay4_consolidate_incremental_facts_question_type_router(self) -> None:
        """All 6 question-type operators (current/previous/history/yesno/count/members/fuzzy) succeed."""
        res = Core.consolidate_incremental_facts(
            [
                {"serial": 1, "op": "member", "entity": "alice", "group": "core"},
                {"serial": 2, "op": "member", "entity": "bob", "group": "core"},
                {"serial": 3, "key": "core.city", "value": "nyc"},
                {"serial": 4, "key": "core.city", "value": "london"},
                {"serial": 5, "key": "core.city", "value": "tokyo"},
                {"serial": 6, "key": "tokyo.tz", "value": "JST"},
                {"serial": 7, "key": "alice.badge", "value": "b_gold"},
                {"serial": 8, "op": "retract", "key": "alice.badge"},
                {"serial": 9, "op": "member", "entity": "bob", "group": "infra"},
            ],
            [
                {"op": "current", "key": "core.city"},
                {"op": "previous", "key": "core.city"},
                {"op": "previous", "key": "alice.badge"},
                {"op": "history", "key": "core.city"},
                {"op": "yesno", "start": "alice", "hops": ["team", "city", "tz"], "value": "JST"},
                {"op": "yesno", "start": "alice", "hops": ["team", "city", "tz"], "value": "EST"},
                {"op": "count", "group": "core"},
                {"op": "members", "group": "core"},
                {"op": "fuzzy", "text": "what city is core located in", "top_k": 2},
            ],
        )
        self.assertEqual(res["weights"], 0)
        ans = res["answers"]
        self.assertEqual(ans[0]["value"], "tokyo")
        self.assertEqual(ans[1]["value"], "london")
        self.assertEqual(ans[2]["value"], "b_gold")
        self.assertEqual(len(ans[3]["value"]), 3)
        self.assertIs(ans[4]["value"], True)
        self.assertIs(ans[5]["value"], False)
        self.assertEqual(ans[6]["value"], 1)
        self.assertEqual(ans[7]["value"], ["alice"])
        self.assertEqual(ans[8]["value"], "tokyo")
        self.assertEqual(ans[8]["matched_key"], "core.city")
        self.assertGreaterEqual(len(res["organs_unified"]), 7)

    def test_11_ay5_compile_world_jit_futamura_tier2_guarded(self) -> None:
        """compile_world_jit unifies seed corpus, FM-index, refusal/guide parsers, NSAM, SkillDroid, PolySkill, jit_knowledge."""
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "app.py").write_text("def compute(x):\n    return x * 2\n", encoding="utf-8")
            out = Core.compile_world_jit(
                workspace_dir=td,
                refusal_texts=["error: the following arguments are required: --config"],
                guide_texts=["Produce a JSON report from CSV input using --config path.json"],
                numeric_transitions=[
                    (
                        {"bools": {"ready"}, "nums": {"fuel": 10.0}},
                        ("drive", ()),
                        {"bools": {"ready", "moved"}, "nums": {"fuel": 7.0}},
                    ),
                    (
                        {"bools": {"ready"}, "nums": {"fuel": 20.0}},
                        ("drive", ()),
                        {"bools": {"ready", "moved"}, "nums": {"fuel": 17.0}},
                    ),
                ],
                ui_trajectories=[
                    {
                        "skill_id": "open_settings",
                        "app": "browser",
                        "intent_tokens": ["open", "settings"],
                        "steps": [{"action": "click", "role": "button", "name": "Settings"}],
                    }
                ],
                allow_network=False,
            )
        self.assertEqual(out["weights"], 0)
        self.assertEqual(out["projection"], "futamura_1_tier2_guarded")
        self.assertTrue(out["fm_index_ready"])
        self.assertGreater(out["fm_index_bytes"], 0)
        self.assertEqual(out["nsam_actions_compiled"], ["drive"])
        self.assertEqual(out["tier2_skills_compiled"], 1)
        self.assertTrue(out["compiled_skills"][0]["deopt_on_guard_fail"])
        self.assertEqual(out["compiled_skills"][0]["polymorphic_spec"][0]["role"], "button")
        self.assertIn("settings", out["compiled_skills"][0]["polymorphic_spec"][0]["intent_tokens"])
        self.assertFalse(out["jit_knowledge"]["network_allowed"])
        self.assertGreaterEqual(len(out["organs_unified"]), 9)

    def test_12_ay_no_new_runtime_files_and_reduced_standalone_classes(self) -> None:
        """Zero new runtime .py files added beyond 2,335; connected classes in _zw_phase_as_* >= 26/37."""
        rt_count = len(list(Path("canonical/runtime").glob("*.py")))
        self.assertEqual(rt_count, 2335)
        pas_txt = Path("canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py").read_text(encoding="utf-8")
        swe_txt = Path("canonical/runtime/_zw_swe_terminal_ui.py").read_text(encoding="utf-8")
        tp = ast.parse(pas_txt)
        all_cls = [n.name for n in tp.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]
        conn = [cn for cn in all_cls if (pas_txt.count(cn) - 1) >= 2 or swe_txt.count(cn) >= 1]
        self.assertGreaterEqual(len(conn), 26)


if __name__ == "__main__":
    unittest.main()
