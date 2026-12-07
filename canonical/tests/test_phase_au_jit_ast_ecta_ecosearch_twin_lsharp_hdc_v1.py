"""Phase AU verification suite: JIT full-AST ADD, non-traceback localizer, ECTA, EcoSearch,
TWIN replay gate, L# apartness, guide-as-test-suite, byte-safety guard, PRO-LONG memory,
binary HDC episodic bridge, TsetlinWiSARD C99 LUT classifier, and lazy init speedup.

Strict invariants: 0 neural weights, $0.00 spend, 0 new `re.*` calls, `sha_overlap == 0`.
"""
from __future__ import annotations

import ast
import pathlib
import tempfile
import time
import unittest


class TestPhaseAUZeroWeightLeapfrog(unittest.TestCase):
    def test_01_c99_hdc_binary_topk_exact_parity(self) -> None:
        from canonical.runtime._zw_accel import hdc_binary_topk_fast

        q = [0x0F0F0F0F0F0F0F0F, 0xAAAAAAAAAAAAAAAA]
        rows = [
            [0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF],  # far
            [0x0F0F0F0F0F0F0F0E, 0xAAAAAAAAAAAAAAAA],  # dist 1
            [0x0F0F0F0F0F0F0F0F, 0xAAAAAAAAAAAAAAAA],  # dist 0
            [0x0F0F0F0F0F0F0F00, 0xAAAAAAAAAAAAAAA0],  # dist 6
        ]
        flat = [w for r in rows for w in r]
        hits, used_c99 = hdc_binary_topk_fast(q, flat, len(rows), 2, top_k=3)
        self.assertTrue(used_c99)
        self.assertEqual(hits, [(2, 0), (1, 1), (3, 6)])
        # Respect max_dist
        hits_f, _ = hdc_binary_topk_fast(q, flat, len(rows), 2, top_k=3, max_dist=1)
        self.assertEqual(hits_f, [(2, 0), (1, 1)])

    def test_02_c99_ecosearch_min_cost_partition(self) -> None:
        from canonical.runtime._zw_accel import ecosearch_min_cost_partition_fast

        sigs = [101, 202, 101, 303, 202, 101]
        costs = [5, 4, 2, 1, 7, 3]
        keep, used_c99 = ecosearch_min_cost_partition_fast(sigs, costs)
        self.assertTrue(used_c99)
        self.assertEqual(keep, [2, 1, 3])

    def test_03_c99_tsetlin_wisard_online_learning(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        clf = UnifiedZeroWeightCoreV1.build_tsetlin_wisard_classifier(
            n_classes=2, n_rams=32, addr_bits=5, n_states=6, seed=7
        )
        X_tr = [[0.0, 0.1, 0.0, 0.2], [0.1, 0.0, 0.2, 0.1], [0.9, 0.8, 1.0, 0.9], [1.0, 0.9, 0.8, 1.0]] * 8
        y_tr = [0, 0, 1, 1] * 8
        meta = clf.fit_online(X_tr, y_tr, epochs=6)
        self.assertTrue(meta["used_c99"])
        self.assertEqual(meta["weights"], 0)
        self.assertEqual(meta["flops"], 0)
        pred = clf.predict([[0.05, 0.05, 0.1, 0.1], [0.95, 0.9, 0.9, 0.95]])
        self.assertTrue(pred["used_c99"])
        self.assertEqual(pred["preds"], [0, 1])

    def test_04_jit_same_file_and_repo_add_synthesizer(self) -> None:
        from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedAddSynthesizer

        src = (
            "def parse_a(val):\n"
            "    if val is None:\n"
            "        raise ValueError('missing')\n"
            "    return val.strip()\n\n"
            "def parse_b(item):\n"
            "    return item.strip()\n"
        )
        synth = UnifiedAddSynthesizer()
        synth.learn_repo_source_donors([src])
        out = synth.propose_add_statements(src, [7], top_k=12)
        self.assertGreater(out["same_file_candidates"], 0)
        stmts = [c["stmt"] for c in out["candidates"]]
        # Target line itself must NEVER be echoed verbatim
        self.assertNotIn("return item.strip()", stmts)
        # Sibling guard instantiated on `item` or verbatim raise must appear
        self.assertTrue(
            any("raise ValueError('missing')" in s or "if item is None:" in s or "if val is None:" in s for s in stmts),
            f"Missing sibling guard in {stmts}",
        )

    def test_05_non_circular_add_sha_split_smoke(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        res = UnifiedZeroWeightCoreV1.evaluate_add_sha_split(mode="sha_split", top_k=20, max_eval=24)
        self.assertEqual(res["sha_overlap"], 0)
        self.assertEqual(res["weights"], 0)
        self.assertGreater(res["unique_repo_templates"], 0)
        self.assertGreater(res["exact_stmt_hits"], 0)
        self.assertGreater(res["alpha_struct_recall_unconditional"], 0.30)

    def test_06_localize_without_traceback_and_hygiene_filter(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        repo = {
            "pkg/norm.py": "def _helper_clean(x):\n    return x.lower()\n\ndef normalize(s):\n    return _helper_clean(s)\n",
            "pkg/unrelated.py": "def unrelated_math(a, b):\n    return a + b\n",
        }
        test_src = (
            "from pkg.norm import normalize\n"
            "def test_norm():\n"
            "    assert normalize('ABC') == 'abc'\n"
        )
        loc = UnifiedZeroWeightCoreV1.localize_without_traceback(
            repo, test_src, failing_name="test_norm", exc_msg="AssertionError: bad normalize"
        )
        syms = [r["symbol"] for r in loc["ranked_sites"]]
        self.assertIn("normalize", syms[:2])
        self.assertIn("_helper_clean", syms)
        self.assertEqual(loc["weights"], 0)

        hyg = UnifiedZeroWeightCoreV1.filter_genuine_fail_to_pass(
            [{"id": 1, "status": "PASS"}, {"id": 2, "status": "FAIL"}, {"id": 3, "status": "COLLECTION"}]
        )
        self.assertEqual(hyg["genuine_fail_rows"], 1)
        self.assertEqual(hyg["kept"][0]["id"], 2)

    def test_07_ecta_type_automaton_dependent_join(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        ecta = UnifiedZeroWeightCoreV1.build_ecta_automaton()
        ecta.add_transition("T", "int", cost=1)
        ecta.add_transition("T", "str", cost=2)
        # Pair(a, b) constrained so a == b (eliminates mixed (int, str) / (str, int)!)
        ecta.add_transition("Pair", "eq_pair", ["T", "T"], eq_constraints=[([0], [1])], cost=1)
        terms = ecta.enumerate_min_cost("Pair", max_cost=8, max_terms=10)
        self.assertEqual(terms, [(3, ("eq_pair", ("int",), ("int",))), (5, ("eq_pair", ("str",), ("str",)))])

    def test_08_ecosearch_bottom_up_constant_delay(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        eco = UnifiedZeroWeightCoreV1.build_ecosearch_synthesizer(max_cost=7, max_programs=512)
        eco.add_operator("add", ["int", "int"], "int", 1, lambda a, b: a + b)
        eco.add_operator("mul", ["int", "int"], "int", 1, lambda a, b: a * b)
        res = eco.synthesize(
            inputs=[{"x": 1}, {"x": 2}, {"x": 5}],
            expected=[3, 5, 11],
            var_types={"x": "int"},
            target_type="int",
            constants=[("1", "int", 1), ("2", "int", 2)],
        )
        self.assertTrue(res["found"])
        self.assertEqual(res["cost"], 5)
        self.assertTrue(res["used_c99"])

    def test_09_behavioral_type_quotient_aliasing(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        objs = [0, 2, 4, 6, 1, 3, 5, "abc", "xyz"]
        checks = [
            ("is_str", lambda o: isinstance(o, str)),
            ("parity", lambda o: o % 2),
        ]
        q = UnifiedZeroWeightCoreV1.behavioral_type_quotient(objs, checks)
        self.assertEqual(q["distinctions"], 3)
        self.assertEqual(q["runs_saved"], 6)
        self.assertEqual(q["aliasing"], [4, 3, 2])
        self.assertTrue(q["used_c99"])

    def test_10_twin_world_model_replay_gate_and_breadth(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        twin = UnifiedZeroWeightCoreV1.build_twin_world_model_gate()
        true_env = lambda s, a: (s + (1 if a == "R" else -1), (s + (1 if a == "R" else -1)) == 3)
        bad_model = lambda s, a: s
        good_model = lambda s, a: s + (1 if a == "R" else -1)

        # First step with empty log executes & catches mismatch
        r1 = twin.submit_checked_action(bad_model, 0, "R", true_env)
        self.assertTrue(r1["executed"])
        self.assertFalse(r1["matched"])
        # Second step with stale bad_model MUST BE REFUSED by hard replay gate!
        r2 = twin.submit_checked_action(bad_model, 1, "R", true_env)
        self.assertFalse(r2["executed"])
        self.assertEqual(r2["reason"], "REPLAY_GATE_FAILED")
        # Repaired good_model passes replay gate and plans shortest path (1 -> 2 -> 3)
        plan = twin.plan_bfs(good_model, 1, ["L", "R"], lambda s: s == 3)
        self.assertTrue(plan["found"])
        self.assertEqual(plan["plan"], ["R", "R"])
        # Cross-machine invariant intersection
        narrow = twin.intersect_cross_machine_goals([["g1", "g2", "g3"], ["g2", "g3", "g4"], ["g3", "g5"]])
        self.assertEqual(narrow, ["g3"])

    def test_11_lsharp_apartness_mealy_learner(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        # 3-state mod-3 counter Mealy machine (inputs: 'inc', 'rst')
        def oracle(word):
            st = 0
            outs = []
            for a in word:
                if a == "inc":
                    st = (st + 1) % 3
                else:
                    st = 0
                outs.append(st)
            return tuple(outs)

        def equiv(hyp):
            tests = [
                ("inc", "inc", "inc", "inc"),
                ("inc", "rst", "inc", "inc"),
                ("inc", "inc", "rst", "inc"),
                ("rst", "inc", "inc", "inc"),
            ]
            for w in tests:
                if hyp["run"](w) != oracle(w):
                    return w
            return None

        learner = UnifiedZeroWeightCoreV1.build_lsharp_apartness_learner(["inc", "rst"])
        res = learner.learn(oracle, equiv, max_states=8)
        self.assertTrue(res["converged"])
        self.assertEqual(res["n_states"], 3)
        self.assertEqual(res["hypothesis"]["run"](("inc", "inc", "inc", "rst", "inc")), (1, 2, 0, 0, 1))

    def test_12_guide_oracle_byte_safety_and_refusal_axioms(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        doc = (
            "Example:\n"
            "$ echo hi\n"
            "hi\n\n"
            ">>> x = 6 * 7\n"
            ">>> x\n"
            "42\n"
        )
        g = UnifiedZeroWeightCoreV1.harvest_guide_test_oracle(doc, execute_doctests=True)
        self.assertEqual(len(g["shell_examples"]), 1)
        self.assertEqual(g["doctest_passed"], 2)
        self.assertEqual(g["doctest_failed"], 0)

        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "a.txt"
            p.write_text("hello", encoding="utf-8")
            safe = UnifiedZeroWeightCoreV1.check_action_byte_safety(lambda d: (d / "a.txt").read_text(), td)
            self.assertTrue(safe["read_only"])
            dirty = UnifiedZeroWeightCoreV1.check_action_byte_safety(lambda d: (d / "a.txt").write_text("oops"), td)
            self.assertFalse(dirty["read_only"])
            self.assertEqual(dirty["modified"], ["a.txt"])

        ax = UnifiedZeroWeightCoreV1.mine_refusal_curriculum_axioms(
            "MOVING:\n  j  Forward one line\n  k  Backward one line\nCOMMANDS:\n  q  Exit viewer\n",
            family="pager",
        )
        self.assertEqual(ax["axiom_count"], 3)
        self.assertEqual(ax["axioms"][0]["axis"], "MOVING")

    def test_13_prolong_observational_memory_and_hdc_bridge(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        mem = UnifiedZeroWeightCoreV1.build_prolong_observational_memory()
        mem.append("User moved to Cairo in January", timestamp=10, facts=[("user", "city", "Cairo")])
        mem.append("User bought a bicycle", timestamp=20, facts=[("user", "vehicle", "bicycle")])
        mem.append("User relocated to Alexandria", timestamp=30, facts=[("user", "city", "Alexandria")])
        self.assertEqual(mem.get_fact("user", "city")["value"], "Alexandria")
        self.assertEqual(mem.get_fact("user", "city", as_of=15)["value"], "Cairo")
        hits = mem.search_log("bicycle")
        self.assertEqual(hits[0]["id"], 1)

        hdc = UnifiedZeroWeightCoreV1.build_hdc_episodic_bridge(n_words=16, hot_sim=0.68, cold_sim=0.52)
        hdc.record("how to reset git head softly to previous commit", "git reset --soft HEAD~1", quality=1.0)
        hdc.record("install python wheel without network cache", "pip install --no-index", quality=0.1)
        r_hit = hdc.route("how to reset git head softly to previous commit")
        self.assertTrue(r_hit["used_c99"])
        self.assertEqual(r_hit["decision"], "hot_memory_hit")
        self.assertEqual(r_hit["response"], "git reset --soft HEAD~1")
        r_miss = hdc.route("quantum chromodynamics lattice renormalization group")
        self.assertNotEqual(r_miss["decision"], "hot_memory_hit")
        pr = hdc.consolidate_prune(min_quality=0.5)
        self.assertEqual(pr["pruned"], 1)

    def test_14_lazy_init_fast_and_preserves_all_organs_and_setters(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        # Prime one-time `.pyc` import cost, then verify subsequent core init is <15ms (was ~203ms)
        _warm = UnifiedZeroWeightCoreV1()
        self.assertNotIn("jtms", _warm.__dict__)
        t0 = time.perf_counter()
        core = UnifiedZeroWeightCoreV1()
        init_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(init_ms, 15.0, f"Warm init too slow: {init_ms:.2f}ms")
        # Not eagerly materialized until accessed
        self.assertNotIn("jtms", core.__dict__)
        self.assertNotIn("discr_tree", core.__dict__)
        # Accessing materializes cleanly
        self.assertIsNotNone(core.concept_library)
        self.assertIn("concept_library", core.__dict__)
        # Setter preserved
        core.discr_tree = "custom_stub"
        self.assertEqual(core.discr_tree, "custom_stub")

    def test_15_zero_regex_in_phase_as_au_module_and_audit_tracker(self) -> None:
        from canonical.runtime._zw_swe_terminal_ui import audit_dormant_swe_hot_calls

        tr = ast.parse(pathlib.Path("canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py").read_text("utf-8"))
        re_calls = [
            n.lineno
            for n in ast.walk(tr)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id == "re"
        ]
        self.assertEqual(re_calls, [], f"Forbidden re.* calls at lines {re_calls}")
        aud = audit_dormant_swe_hot_calls()
        self.assertIn("invoked", aud)
        self.assertIn("registry_only_ghosts", aud)


if __name__ == "__main__":
    unittest.main()
