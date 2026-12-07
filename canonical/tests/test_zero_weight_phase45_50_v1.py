"""Phases 45-50 verification suite: Elon deletion, EcoSearch + JIT PCFG, EffFix quotient,
6 dormant mega-organs, C99 #19 PPR + 3-pool bi-temporal memory + sleep consolidation,
C99 #20 PPM-CMIX, C99 #21 Exchange-Brown MI word clustering, SL-lambda Register Automata,
1-shot action provenance maps, and Playwright ARIA YAML grounding.
"""
from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
from canonical.runtime.zero_weight_synthesis_v3 import (
    UnifiedInstantMemoryBus,
    compose_skills_proved,
    ecosearch_synthesize,
    efffix_quotient_patches,
    egraph_simplify_phased,
    ground_playwright_aria_yaml,
    identify_action_provenance,
    induce_brown_word_classes,
    learn_register_automaton_sllambda,
    lift_and_lower_polyglot_ir,
    mega_organ_repo_profile,
    ppm_cmix_evaluate,
)


class TestZeroWeightPhase45To50(unittest.TestCase):
    def test_01_c99_kernels_19_20_21_compiled_and_quarantine_clean(self) -> None:
        lib = load_fast_c_lib()
        self.assertIsNotNone(lib)
        for sym in ("ppr_sparse_f64", "ppm_cmix_bits_u8", "brown_exchange_mi_i32"):
            self.assertTrue(hasattr(lib, sym), f"missing {sym}")
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)
        self.assertNotIn("causal_twin_solvers_v1", sys.modules)

    def test_02_ecosearch_oe_ablation_and_jit_pcfg(self) -> None:
        # Synthesize piecewise ITE and arithmetic functions with OE + JIT PCFG
        ex_abs_shift = [((-3,), 4), ((-1,), 2), ((0,), 1), ((2,), 3), ((5,), 6)]
        r_oe = ecosearch_synthesize(["x"], ex_abs_shift, max_cost=6, use_oe=True)
        r_no_oe = ecosearch_synthesize(["x"], ex_abs_shift, max_cost=6, use_oe=False)
        self.assertTrue(r_oe["found"])
        self.assertEqual(r_oe["fn"](-10), 11)
        self.assertEqual(r_oe["fn"](7), 8)
        self.assertLessEqual(r_oe["evaluated"], r_no_oe["evaluated"])
        # String normalization synthesis
        r_str = ecosearch_synthesize(["s"], [(("  Hi ",), "hi"), ((" BOB",), "bob")], max_cost=5)
        self.assertTrue(r_str["found"])
        self.assertEqual(r_str["fn"]("  AlIcE  "), "alice")
        # Piecewise ITE with clamp-like condition
        ex_relu2 = [((-4,), 0), ((-1,), 0), ((0,), 0), ((2,), 4), ((5,), 10)]
        r_ite = ecosearch_synthesize(["x"], ex_relu2, max_cost=8, use_jit_pcfg=True)
        self.assertTrue(r_ite["found"])
        self.assertEqual(r_ite["fn"](-9), 0)
        self.assertEqual(r_ite["fn"](6), 12)

    def test_03_efffix_semantic_patch_quotient(self) -> None:
        orig = "def f(x):\n    return x - 1\n"
        cands = [
            ("c1", "def f(x):\n    return x + 1\n"),
            ("c2", "def f(x):\n    return 1 + x\n"),
            ("c3", "def f(x):\n    return x + (2 - 1)\n"),
            ("c4", "def f(x):\n    return (x + 0) + 1\n"),
            ("c5", "def f(x):\n    return x * 2\n"),
            ("c6", "def f(x):\n    return x + x\n"),
            ("c7", "def f(x):\n    return 1 // 0\n"),
        ]
        q = efffix_quotient_patches(orig, "f", cands, [(0,), (1,), (3,), (-2,)])
        self.assertEqual(q["total_candidates"], 7)
        self.assertEqual(q["equivalence_classes"], 3)
        self.assertGreater(q["reduction_ratio"], 2.0)

    def test_04_mega_organs_egraph_phased_and_ablation(self) -> None:
        src = "def f(x):\n    return (x + 0) * 1\n"
        off = egraph_simplify_phased(src, use_egraph=False)
        on = egraph_simplify_phased(src, use_egraph=True)
        self.assertFalse(off["changed"])
        self.assertTrue(on["changed"])
        self.assertIn("return x", on["simplified"])

    def test_05_mega_organ_polyglot_semantic_ir(self) -> None:
        off = lift_and_lower_polyglot_ir("(x + 0) * 1", use_mental_cegis=False)
        on = lift_and_lower_polyglot_ir("(x + 0) * 1", use_mental_cegis=True)
        self.assertEqual(off["status"], "disabled")
        self.assertEqual(on["status"], "ok")
        self.assertEqual(on["sexpr"], "(VAR 'x')")
        self.assertIn("return x", on["python"])
        self.assertIn("return x", on["javascript"])

    def test_06_mega_organ_proved_composition_and_repo_profile(self) -> None:
        src = "def f(x):\n    a = x + 1\n    b = a * 2\n    return b\n"
        ok = compose_skills_proved(src, [("e1", "x + 1", "x + 2"), ("e2", "a * 2", "a * 3")])
        self.assertTrue(ok.get("ok") or ok.get("all_passed") or "x + 2" in str(ok))
        # Conflicting edit destroys prior result -> detected when recheck_prior=True
        bad = compose_skills_proved(src, [("e1", "x + 1", "x + 2"), ("e2", "x + 2", "x - 9")], recheck_prior=True)
        self.assertFalse(bool(bad.get("ok")))
        with tempfile.TemporaryDirectory() as td:
            tp = pathlib.Path(td)
            (tp / "mod.py").write_text("def helper(v):\n    if v is None:\n        return 0\n    return v + 1\n", encoding="utf-8")
            prof = mega_organ_repo_profile(tp)
            self.assertGreaterEqual(prof["symbols"], 1)

    def test_07_hipporag2_c99_ppr_multihop_bitemporal_and_budget(self) -> None:
        bus = UnifiedInstantMemoryBus()
        # 2-hop chain: query='alpha' -> ev0('alpha','bridge') -> ev1('bridge','omega_secret')
        bus.record_event("alpha connects directly to bridge", ["alpha", "bridge"], t=1)
        bus.record_event("bridge unlocks omega_secret vault", ["bridge", "omega_secret"], t=2)
        # Bi-temporal revision of same key: Paris (t=1..4) -> Tokyo (t=5..)
        bus.record_event("alice lives in paris", ["alice", "paris"], t=1, key="alice_city")
        bus.record_event("alice moved to tokyo", ["alice", "tokyo"], t=5, key="alice_city")
        # 1-hop baseline MISSES omega_secret; C99 PPR FINDS it via bridge!
        r_1hop = bus.query_ppr(["alpha"], use_ppr=False, budget_chars=500)
        r_ppr = bus.query_ppr(["alpha"], use_ppr=True, budget_chars=500)
        self.assertTrue(r_ppr["c_accelerated"])
        self.assertFalse(any("omega_secret" in it["text"] for it in r_1hop["items"]))
        self.assertTrue(any("omega_secret" in it["text"] for it in r_ppr["items"]))
        # Strict fixed budget B never exceeded
        r_tight = bus.query_ppr(["alpha"], use_ppr=True, budget_chars=40)
        self.assertLessEqual(r_tight["used_chars"], 40)
        # Bi-temporal time-travel `as_of=3` sees Paris; current sees Tokyo (not Paris)
        past = bus.query_ppr(["alice"], as_of=3)
        now = bus.query_ppr(["alice"])
        self.assertTrue(any("paris" in it["text"] for it in past["items"]))
        self.assertFalse(any("tokyo" in it["text"] for it in past["items"]))
        self.assertTrue(any("tokyo" in it["text"] for it in now["items"]))
        self.assertFalse(any("paris" in it["text"] for it in now["items"]))

    def test_08_sleep_time_consolidation_3_pools(self) -> None:
        bus = UnifiedInstantMemoryBus()
        bus.record_event("retry timeout on redis", ["retry", "redis"], t=1)
        bus.record_event("retry timeout on redis", ["retry", "redis"], t=2)
        bus.record_transition("port_busy", "kill_stale_pid", "port_free", t=3)
        bus.record_transition("port_busy", "kill_stale_pid", "port_free", t=4)
        st = bus.consolidate_sleep(now_t=5)
        self.assertEqual(st["deduped_events"], 1)
        self.assertEqual(st["promoted_runbooks"], 1)
        self.assertEqual(st["active_runbooks"], 1)

    def test_09_c99_ppm_cmix_beats_unigram_zero_weights(self) -> None:
        sample = pathlib.Path("canonical/tools/local_thermometer_v1.py").read_bytes()
        split = int(len(sample) * 0.7)
        train_b, eval_b = sample[:split], sample[split:]
        r_mix = ppm_cmix_evaluate(train_b, eval_b, max_order=5, use_c99=True)
        r_uni = ppm_cmix_evaluate(train_b, eval_b, max_order=1, use_c99=False)
        self.assertTrue(r_mix["c_accelerated"])
        self.assertEqual(r_mix["weights"], 0)
        self.assertLess(r_mix["bpb"], 2.2)
        self.assertLess(r_mix["bpb"], r_uni["bpb"] * 0.5)

    def test_10_c99_exchange_brown_mi_word_clustering(self) -> None:
        # Unsupervised distributional synonym corpus: {cat,dog,fox} share context; {ran,jumped,sprinted} share context
        seqs = []
        for _ in range(12):
            for subj in ("cat", "dog", "fox"):
                for verb in ("ran", "jumped", "sprinted"):
                    seqs.append(["the", subj, verb, "fast"])
        res = induce_brown_word_classes(seqs, n_classes=4, max_iters=25)
        self.assertTrue(res["c_accelerated"])
        self.assertEqual(res["weights"], 0)
        self.assertGreater(res["mi_gain"], 0.2)
        w2c = res["word_to_class"]
        self.assertEqual(w2c["cat"], w2c["dog"])
        self.assertEqual(w2c["dog"], w2c["fox"])
        self.assertEqual(w2c["ran"], w2c["jumped"])
        self.assertNotEqual(w2c["cat"], w2c["ran"])

    def test_11_sllambda_register_automaton_unbounded_unseen_data(self) -> None:
        # Stateful auth token session: login(tok) stores tok; access(x) grants ONLY if x == tok; logout() clears
        def _auth_oracle(seq):
            tok = None
            outs = []
            for op, val in seq:
                if op == "login":
                    tok = val; outs.append("OK")
                elif op == "access":
                    outs.append("GRANT" if (tok is not None and val == tok) else "DENY")
                elif op == "logout":
                    tok = None; outs.append("BYE")
            return outs
        learned = learn_register_automaton_sllambda(
            _auth_oracle, [("login", True), ("access", True), ("logout", False)], max_locations=6, max_depth=3
        )
        ra = learned["automaton"]
        # Test on NEVER-SEEN fresh tokens!
        trace = [
            ("access", "never_seen_1"),
            ("login", "secret_xyz_999"),
            ("access", "wrong_abc"),
            ("access", "secret_xyz_999"),
            ("logout", None),
            ("access", "secret_xyz_999"),
        ]
        self.assertEqual(ra.predict_trace(trace), ["DENY", "OK", "DENY", "GRANT", "BYE", "DENY"])
        # Also test 2-slot LIFO stack with unbounded unseen data!
        def _stack_oracle(seq):
            st = []
            outs = []
            for op, val in seq:
                if op == "push":
                    st.append(val); outs.append("PUSHED")
                elif op == "pop":
                    outs.append(st.pop() if st else "EMPTY")
            return outs
        st_l = learn_register_automaton_sllambda(_stack_oracle, [("push", True), ("pop", False)], max_locations=6, max_depth=3)
        self.assertEqual(
            st_l["automaton"].predict_trace([("pop", None), ("push", "alpha_77"), ("push", "beta_88"), ("pop", None), ("pop", None), ("pop", None)]),
            ["EMPTY", "PUSHED", "PUSHED", "beta_88", "alpha_77", "EMPTY"],
        )

    def test_12_action_provenance_aria_yaml_and_core_facades(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        with tempfile.TemporaryDirectory() as td:
            tp = pathlib.Path(td)
            (tp / "raw.txt").write_bytes(b"zebra\napple\nmango\n")
            res_p = core.identify_action_effect(
                tp,
                lambda r: (r / "sorted.txt").write_bytes(b"apple\nmango\nzebra\n"),
                argv=["sort", "raw.txt"],
            )
            self.assertEqual(res_p["changed_count"], 1)
            self.assertIn("sorted.txt", res_p["effects"])
            self.assertEqual(res_p["effects"]["sorted.txt"]["top_provenance"][1], "raw.txt")
        before = (
            '- dialog "Account Settings":\n'
            '  - heading "Profile" [level=2]\n'
            '  - textbox "Display Name"\n'
            '  - button "Save Changes" [disabled]\n'
            '  - button "Publish Profile"\n'
        )
        after = before + '  - status "Saved"\n'
        g = core.ground_aria_yaml(before, "click Publish Profile button", after_yaml=after)
        self.assertIsNotNone(g["matched"])
        self.assertEqual(g["matched"]["name"], "Publish Profile")
        self.assertTrue(g["state_changed"])
        # Disabled button skipped even when named directly
        g_dis = core.ground_aria_yaml(before, "click Save Changes")
        self.assertIsNone(g_dis["matched"])
        # Verify core facades wired end-to-end
        self.assertTrue(core.ecosearch(["x"], [((1,), 2), ((3,), 6)])["found"])
        self.assertEqual(core.lift_polyglot_ir("x + 0")["sexpr"], "(VAR 'x')")


if __name__ == "__main__":
    unittest.main()
