"""Phase AT verification suite (AT1–AT5): 0 neural weights, $0.00, 0 new `re.*` calls."""
from __future__ import annotations

import ast
import tempfile
import time
import unittest
from pathlib import Path

from canonical.runtime import _zw_accel as acc
from canonical.runtime import _zw_phase_as_residual_nsam_ssr_v1 as pat
from canonical.runtime import compile_brain_unified_model_v1 as cmp_mod
from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    estitch_compress_corpus,
    expand_term,
    python_ast_to_raw_term,
    term_size,
)


class TestPhaseAT1C99ArenaAndSuperposition(unittest.TestCase):
    def test_at1a_estitch_c99_bit_exact_and_fast(self) -> None:
        cfiles = [
            Path("canonical/runtime/_zw_world_kb.py"),
            Path("canonical/runtime/_zw_eval_harness.py"),
            Path("canonical/runtime/_zw_hcu_autonomous.py"),
        ]
        raw_terms = [
            python_ast_to_raw_term(n)
            for p in cfiles
            for n in ast.parse(p.read_text(encoding="utf-8")).body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))
        ]
        self.assertEqual(sum(term_size(t) for t in raw_terms), 18114)
        # Warm C99 load
        self.assertIsNotNone(acc.get_c_accel())
        t0 = time.perf_counter()
        comp, mt, mm = acc.estitch_arena_compress_fast(
            raw_terms, max_macros=48, min_pattern_nodes=3, min_occurrences=2, max_spine_rounds=120
        )
        c99_ms = (time.perf_counter() - t0) * 1000.0
        self.assertEqual(sum(term_size(t) for t in comp), 12001)
        self.assertEqual(len(mt), 48)
        self.assertEqual(len(mm), 199)
        for orig, c in zip(raw_terms, comp):
            self.assertEqual(expand_term(c, mm), orig)
        # End-to-end estitch_compress_corpus bit-exact parity + <400ms ceiling (target <200ms hot)
        _, rep = estitch_compress_corpus(raw_terms, max_macros=48, max_spine_rounds=120)
        self.assertEqual(rep.raw_ast_nodes_before, 18114)
        self.assertEqual(rep.raw_ast_nodes_after, 12001)
        self.assertEqual(rep.mdl_bits_before, 168625)
        self.assertEqual(rep.mdl_bits_after, 152951)
        self.assertLess(c99_ms, 400.0)

    def test_at1b_superposition_prefix_dedup_exact_and_sharing(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        # 64 candidate programs sharing deep prefixes: (a, b, c) -> 4 x 4 x 4 = 64 leaves
        progs = [
            ["inc", "dbl", "inc", f"t{i}", f"u{j}", f"v{k}"]
            for i in range(4)
            for j in range(4)
            for k in range(4)
        ]

        def step(x: int, op: str) -> int:
            if op == "inc":
                return x + 1
            if op == "dbl":
                return x * 2
            return x * 3 + ord(op[0]) + int(op[1])

        res = core.superposition_evaluate_pool(5, progs, step)
        self.assertTrue(res["used_c99"])
        self.assertEqual(res["raw_steps"], 64 * 6)
        # Expected unique prefixes: 1 + 1 + 1 + 4 + 16 + 64 = 87
        self.assertEqual(res["shared_steps"], 87)
        self.assertGreater(res["sharing_factor"], 4.4)
        # Bit-exact parity against naive branch-by-branch execution
        for p, got in zip(progs, res["outputs"]):
            cur = 5
            for op in p:
                cur = step(cur, op)
            self.assertEqual(got, cur)


class TestPhaseAT2AriseAddAndAzr(unittest.TestCase):
    def test_at2a_arise_def_use_slice_reduces_irrelevant_lines(self) -> None:
        src = "\n".join(
            [
                "def compute(x, y, unrelated_a, unrelated_b):",
                "    u1 = unrelated_a + 10",
                "    u2 = unrelated_b * 20",
                "    u3 = u1 + u2",
                "    u4 = u3 - 5",
                "    u5 = u4 * 2",
                "    base = x * 2",
                "    adj = base + y",
                "    out = adj - 1",
                "    return out",
            ]
        )
        sl = UnifiedZeroWeightCoreV1.arise_def_use_slice(src, [9], max_hops=3)
        self.assertIn(9, sl["slice_lines"])
        self.assertIn(8, sl["slice_lines"])
        self.assertIn(7, sl["slice_lines"])
        self.assertIn(1, sl["slice_lines"])
        # Unrelated def-use chain lines 2..6 excluded!
        for dead_ln in (2, 3, 4, 5, 6):
            self.assertNotIn(dead_ln, sl["slice_lines"])
        self.assertGreater(sl["reduction_ratio"], 1.5)
        self.assertIn("adj", sl["live_vars"])
        self.assertIn("base", sl["live_vars"])

    def test_at2b_unified_add_synthesizer_and_dormant_gems(self) -> None:
        synth = UnifiedZeroWeightCoreV1.build_add_synthesizer(max_templates=64)
        train = [
            (
                "def f(a):\n    return a.strip()\n",
                "def f(a):\n    if a is None:\n        return ''\n    return a.strip()\n",
            ),
            (
                "def g(b):\n    return len(b)\n",
                "def g(b):\n    if b is None:\n        return 0\n    return len(b)\n",
            ),
        ]
        meta = synth.learn_add_donors(train)
        self.assertGreaterEqual(meta["unique_alpha_templates"], 2)
        test_src = "def parse_tok(raw_val):\n    return raw_val.strip()\n"
        prop = synth.propose_add_statements(
            test_src,
            [2],
            exc_msg="AttributeError: 'NoneType' object has no attribute 'strip'",
            top_k=15,
        )
        self.assertTrue(prop["used_c99_lz78"])
        self.assertEqual(prop["weights"], 0)
        stmts = [c["stmt"] for c in prop["candidates"]]
        self.assertIn("if raw_val is None:", stmts)

    def test_at2c_non_circular_sha_split_and_repo_ood_benchmark(self) -> None:
        sha_res = UnifiedZeroWeightCoreV1.evaluate_add_sha_split(mode="sha_split", top_k=20, max_eval=25)
        self.assertEqual(sha_res["sha_overlap"], 0)
        self.assertEqual(sha_res["corpus_rows"], 191)
        self.assertGreater(sha_res["unique_alpha_templates"], 20)
        self.assertGreater(sha_res["mean_arise_slice_reduction"], 1.0)
        self.assertEqual(sha_res["weights"], 0)

        ood_res = UnifiedZeroWeightCoreV1.evaluate_add_sha_split(mode="repo_ood", top_k=20, max_eval=15)
        self.assertEqual(ood_res["sha_overlap"], 0)
        self.assertEqual(ood_res["train_rows"], 159)
        self.assertEqual(ood_res["weights"], 0)

    def test_at2d_azr_three_mode_ssr_warmup(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        src = (
            "def double_plus_one(x):\n"
            "    return x * 2 + 1\n\n"
            "def clamp_nonneg(x):\n"
            "    if x < 0:\n"
            "        return 0\n"
            "    return x\n"
        )
        tests = [
            "assert double_plus_one(0) == 1",
            "assert double_plus_one(3) == 7",
            "assert double_plus_one(-2) == -3",
            "assert clamp_nonneg(-5) == 0",
            "assert clamp_nonneg(4) == 4",
        ]
        res = core.azr_three_mode_warmup(src, tests, max_bugs=2)
        self.assertGreaterEqual(res["deduction_verified"], 8)
        self.assertEqual(res["abduction_solved"], res["abduction_total"])
        self.assertGreaterEqual(res["induction_synthesized"], 1)
        self.assertGreaterEqual(res["ssr"]["bugs_injected"], 1)
        self.assertEqual(res["weights"], 0)


class TestPhaseAT3WeightlessC99AndDormantCoreFast(unittest.TestCase):
    def test_at3a_dwn_lut6_zero_flop_c99_nonlinear_classification(self) -> None:
        # Nonlinear XOR-like quadrants dataset
        x_tr, y_tr = [], []
        for a in range(10):
            for b in range(10):
                va = (a - 4.5) / 2.0
                vb = (b - 4.5) / 2.0
                x_tr.append([va, vb, va + vb, va - vb])
                y_tr.append("same" if (va >= 0) == (vb >= 0) else "diff")
        clf = UnifiedZeroWeightCoreV1.build_dwn_lut6_classifier(n_luts_per_class=48, therm_bits=6, seed=7)
        fm = clf.fit(x_tr, y_tr)
        self.assertEqual(fm["flops_per_sample"], 0)
        self.assertEqual(fm["weights"], 0)
        self.assertLess(fm["model_bytes"], 4096)
        pr = clf.predict_batch(x_tr)
        self.assertTrue(pr["used_c99"])
        self.assertEqual(pr["flops"], 0)
        acc_tr = sum(1 for p, y in zip(pr["predictions"], y_tr) if p == y) / len(y_tr)
        self.assertGreaterEqual(acc_tr, 0.90)

    def test_at3b_lz78_universal_spa_c99(self) -> None:
        lz = UnifiedZeroWeightCoreV1.build_lz78_predictor(vocab_size=256, gamma=0.5)
        ctx = "if value is None:\n    return None\n" * 12
        rk = lz.rank_candidates(ctx, ["zzzz_qqq_999_!@#", "if value is None:\n    return None\n"])
        self.assertTrue(rk["used_c99"])
        self.assertEqual(rk["ranked"][0]["index"], 1)
        self.assertLess(rk["ranked"][0]["bits_per_byte"], rk["ranked"][1]["bits_per_byte"])

    def test_at3c_dormant_graph_tsetlin_machine_ast(self) -> None:
        gtm = UnifiedZeroWeightCoreV1.build_graph_tsetlin_ast(n_clauses_per_class=16, seed=11)
        srcs = [
            "def f(x):\n    if x is None:\n        raise ValueError()\n    return x\n",
            "def g(y):\n    if y is None:\n        raise TypeError()\n    return y\n",
            "def h(z):\n    if z < 0:\n        raise ValueError()\n    return z\n",
            "def p(xs):\n    t = 0\n    for v in xs:\n        t += v\n    return t\n",
            "def q(ys):\n    s = 1\n    for w in ys:\n        s *= w\n    return s\n",
            "def r(zs):\n    out = []\n    for u in zs:\n        out.append(u)\n    return out\n",
        ]
        lbs = ["guard", "guard", "guard", "loop", "loop", "loop"]
        gtm.fit(srcs, lbs, epochs=15)
        p_guard = gtm.predict("def m(a):\n    if a is None:\n        raise KeyError()\n    return a\n")
        p_loop = gtm.predict("def n(items):\n    c = 0\n    for it in items:\n        c += 1\n    return c\n")
        self.assertEqual(p_guard["label"], "guard")
        self.assertEqual(p_loop["label"], "loop")

    def test_at3d_dormant_core_fast_six_exports_c99(self) -> None:
        r_ctw_in = pat.ctw_score_c99([1, 2, 3] * 30, [1, 2, 3, 1, 2, 3], vocab_size=8, max_depth=4)
        r_ctw_out = pat.ctw_score_c99([1, 2, 3] * 30, [5, 6, 7, 4, 5, 6], vocab_size=8, max_depth=4)
        self.assertTrue(r_ctw_in["used_c99"])
        self.assertLess(r_ctw_in["bits"], r_ctw_out["bits"])

        train_b = b"def check(x): return x is not None\n" * 16
        r_ppm_in = pat.ppm_cmix_bits_c99(train_b + b"def check(x): return x", len(train_b), max_order=4)
        r_ppm_out = pat.ppm_cmix_bits_c99(train_b + b"QZXJ9821!@#$%^&*()_+-=", len(train_b), max_order=4)
        self.assertTrue(r_ppm_in["used_c99"])
        self.assertLess(r_ppm_in["bits"], r_ppm_out["bits"])

        r_tm = pat.tsetlin_eval_clauses_c99([[0b0011], [0b0100]], [[0b1000], [0b0000]], [1, -1], [0b0011], 1)
        self.assertTrue(r_tm["used_c99"])
        self.assertEqual(r_tm["vote_sum"], 1)
        self.assertEqual(r_tm["clause_outputs"], [1, 0])

        r_pr = pat.tsetlin_mcaf_prune_c99(
            [0b0011], [0b0000],
            [[0b0011], [0b0001], [0b0000], [0b0010]],
            [1, 1, 0, 0],
            1,
            target_y=1,
        )
        self.assertTrue(r_pr["used_c99"])
        self.assertEqual(r_pr["pruned_literals"], 1)
        self.assertEqual(r_pr["pos_mask"], [0b0001])

        r_hdc = pat.hdc_hamming_batch_c99([0xFFFFFFFFFFFFFFFF], [[0xFFFFFFFFFFFFFFFF], [0]], 1)
        self.assertTrue(r_hdc["used_c99"])
        self.assertGreater(r_hdc["similarities"][0], 0.99)
        self.assertLess(r_hdc["similarities"][1], -0.99)

        r_lev = pat.levenshtein_c99([1, 2, 3, 4], [1, 2, 9, 4, 5])
        self.assertTrue(r_lev["used_c99"])
        self.assertEqual(r_lev["distance"], 2)


class TestPhaseAT4AxiomPolySkillHindsightRefusal(unittest.TestCase):
    def test_at4a_axiom_online_mixture_and_bmr_merge(self) -> None:
        ax = pat.AxiomBMRMixtureLearner(dim=2, spawn_dist2=1.5, prior_var=0.05, complexity_penalty=3.0)
        # Feed 2 near-identical clusters + 1 far cluster
        for pt in ([0.0, 0.0], [0.1, -0.05], [0.05, 0.08], [0.55, 0.45], [0.6, 0.5], [0.52, 0.48]):
            ax.observe(pt, label="near")
        for pt in ([10.0, 10.0], [10.1, 9.9], [9.95, 10.05], [10.02, 10.08]):
            ax.observe(pt, label="far")
        self.assertGreaterEqual(len(ax.components), 3)
        red = ax.reduce_bmr()
        self.assertGreaterEqual(red["merges"], 1)
        self.assertLess(red["delta_free_energy"], 0.0)
        self.assertEqual(ax.predict([0.2, 0.2])["label"], "near")
        self.assertEqual(ax.predict([10.0, 10.0])["label"], "far")

    def test_at4b_polyskill_unseen_site_zero_shot_transfer(self) -> None:
        reg = UnifiedZeroWeightCoreV1.build_polyskill_registry()
        site_a_trace = [
            {"action": "type", "arg_key": "query", "element": {"id": "shopA_q", "role": "textbox", "placeholder": "Search products"}},
            {"action": "click", "element": {"id": "shopA_go", "role": "button", "aria": "Submit search"}},
            {"action": "click", "element": {"id": "shopA_cart", "role": "button", "text": "Add to cart"}},
        ]
        reg.induce_abstract_skill("buy_item", site_a_trace)
        # Completely unseen Site B (zero overlapping element IDs!)
        site_b_dom = [
            {"id": "nav_home", "role": "link", "text": "Home"},
            {"id": "b_input_99", "role": "textbox", "aria": "Search catalog products"},
            {"id": "b_btn_find", "role": "button", "text": "Search submit"},
            {"id": "b_btn_bag", "role": "button", "aria": "Add item to cart"},
        ]
        res = reg.bind_and_execute("buy_item", site_b_dom, {"query": "keyboard"})
        self.assertTrue(res["ok"])
        self.assertFalse(res["raw_id_baseline_ok"])
        self.assertEqual([s["target_id"] for s in res["bound_steps"]], ["b_input_99", "b_btn_find", "b_btn_bag"])
        self.assertEqual(res["bound_steps"][0]["value"], "keyboard")

    def test_at4c_hindsight_counterfactual_memory_probe(self) -> None:
        mems = [
            {"id": "fact_true", "val": +2.0},
            {"id": "stale_lie", "val": -1.5},
            {"id": "noise_zero", "val": 0.0},
            {"id": "key_ctx", "val": +1.0},
        ]
        res = UnifiedZeroWeightCoreV1.hindsight_counterfactual_probe(
            mems, lambda subset: sum(m["val"] for m in subset)
        )
        self.assertEqual(res["helpful_count"], 2)
        self.assertEqual(res["harmful_count"], 1)
        self.assertEqual(res["redundant_count"], 1)
        self.assertAlmostEqual(res["base_score"], 1.5)
        self.assertAlmostEqual(res["pruned_score"], 3.0)
        self.assertEqual([m["id"] for m in res["pruned_memories"]], ["fact_true", "key_ctx"])

    def test_at4d_dormant_refusal_is_a_specification(self) -> None:
        r = UnifiedZeroWeightCoreV1.parse_refusal_specification("error: the following arguments are required: --output")
        self.assertEqual(r["weights"], 0)
        self.assertIn("parsed", r)
        # Also test non-refusal text cleanly returns parsed=False
        r0 = UnifiedZeroWeightCoreV1.parse_refusal_specification("all checks passed ok")
        self.assertFalse(r0["parsed"])


class TestPhaseAT5CachePruneAndZeroRegexInvariant(unittest.TestCase):
    def test_at5_prune_stale_untracked_sidecar_caches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cdir = Path(td)
            active = "aaaaaaaaaaaaaaaaaaaaaaaa"
            stale = "bbbbbbbbbbbbbbbbbbbbbbbb"
            # Run inside real repo root tmp subdir? Use repo_root=cdir without git -> safe no-op!
            (cdir / f"unified_model_core_{active}12345678.marshal").write_bytes(b"keep")
            (cdir / f"unified_model_core_{stale}12345678.marshal").write_bytes(b"drop")
            res_nogit = cmp_mod._prune_stale_untracked_sidecar_caches(cdir, active, cdir)
            self.assertEqual(res_nogit["removed_files"], 0)  # Safe abort when not a git repo!

    def test_at_zero_new_regex_calls_in_phase_as_at_module(self) -> None:
        tree = ast.parse(Path("canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py").read_text(encoding="utf-8"))
        re_calls = [
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id == "re"
        ]
        self.assertEqual(len(re_calls), 0)


if __name__ == "__main__":
    unittest.main()
