"""Phase AW verification suite (strict 0-weight, 0 new re.*, $0.00, non-circular).

Covers:
  - AW1: Blue-Pencil / Getafix Bayesian same-file alpha + local sibling donor ranking
         on real held-out GitHub commits (`sha_split`, `repo_ood`, `systematic_edit_corpus_v1`),
         multi-line `BluePencilEditLearner`, and `is_the_fix_a_widening_of_the_site_v1`
         geometry classification & local site widening proposals.
  - AW2: Linear `expand_term` + C99 Stage-1 E-Stitch on `unified_zero_weight_core_p56_v1`,
         stray `"palindrome"` task-name branch deletion at `_zw_swe_terminal_ui.py`,
         and stdlib `pytest.raises` shim achieving `4/4` live upstream `FAIL->PASS`
         on `historical_repair_projects_v1`.
  - AW3: C99 `Move-r` style O(r) run-length BWT (`rlbwt_encode_runs_u8` / `rlbwt_decode_u8`),
         exact pigeonhole `k`-error Hamming search (`fm_approx_search`), C99 binary VSA
         Resonator Network (`hdc_resonator_factorize_u64`), and CRT `ResidueHDCEncoder`
         (exact additive + subtractive + multiplicative integer binding).
  - AW4: `EnumoRuleExplorer` (`candidates_by_diff` + partial-op div/0 rejection),
         `ConditionalSAMLearner` (safe lifted STRIPS + conditional `when` + universal `forall`
         + BFS planner), and `MontyReferenceFrameVoter` (TBP rotation/translation-equivariant
         multi-patch lateral CMP voting + zero-forgetting continual object learning).
  - AW5: `MEMEZSetCascadeMemory` (DBSP `+1/-1` Z-set retraction + topological DAG cascade +
         formal `UNCERTAIN__ABSENCE_WITNESS`) and live bridges to dormant
         `canonical_memory_crystallizer_v1`, `one_shot_reality_closure_v2`, and
         `h100_jit_primitive_acquisition_v1`.
"""
from __future__ import annotations

import ast
import math
import pathlib
import unittest

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

ROOT = pathlib.Path(__file__).resolve().parents[2]


class TestPhaseAWZeroWeight(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_aw1_real_github_add_sha_split_improves_no_leakage(self) -> None:
        r = self.core.evaluate_add_sha_split(top_k=20, mode="sha_split")
        self.assertEqual(r["weights"], 0)
        self.assertEqual(r["sha_overlap"], 0)
        self.assertEqual(r["test_rows_unconditional"], 58)
        # Strictly beats Phase AV baseline (20/58 exact, 32/58 alpha)
        self.assertGreaterEqual(r["exact_stmt_hits"], 21)
        self.assertGreaterEqual(r["alpha_struct_hits"], 32)

    def test_02_aw1_real_github_add_repo_ood_improves_unseen_repos(self) -> None:
        r = self.core.evaluate_add_sha_split(top_k=20, mode="repo_ood")
        self.assertEqual(r["weights"], 0)
        self.assertEqual(r["sha_overlap"], 0)
        self.assertEqual(r["test_rows_unconditional"], 32)
        # Strictly beats Phase AV baseline (5/32 exact, 10/32 alpha) on completely unseen repos
        self.assertGreaterEqual(r["exact_stmt_hits"], 6)
        self.assertGreaterEqual(r["alpha_struct_hits"], 12)

    def test_03_aw1_site_widening_geometry_and_local_wrappers(self) -> None:
        g_wide = self.core.classify_edit_geometry("x + 1", "bool(x + 1)")
        self.assertTrue(g_wide["site_survives"])
        self.assertEqual(g_wide["weights"], 0)
        g_narrow = self.core.classify_edit_geometry("str(item.name)", "item.name")
        self.assertTrue(g_narrow["fix_inside_site"])
        g_repl = self.core.classify_edit_geometry("foo(a)", "bar(b)")
        self.assertFalse(g_repl["site_survives"])
        self.assertFalse(g_repl["fix_inside_site"])

        src = (
            "def sanitize(v):\n    return v\n\n"
            "def f(a, b):\n"
            "    p = sanitize(a)\n"
            "    q = sanitize(b)\n"
            "    return p\n"
        )
        props = self.core.propose_site_widenings(src, [7], top_k=10)
        stmts = [p["statement"] for p in props]
        self.assertIn("return sanitize(p)", stmts)
        self.assertIn("return p is not None", stmts)
        self.assertTrue(all(p["weights"] == 0 for p in props))

    def test_04_aw1_blue_pencil_multiline_ast_edit_script_pinning(self) -> None:
        bp = self.core.build_blue_pencil_learner()
        # 2-shot multi-line refactoring: pin invariant call `log_audit`, generalize vars & message
        ex1 = (
            "val = fetch(user)\nreturn val\n",
            "val = fetch(user)\nlog_audit(val)\nreturn val\n",
        )
        ex2 = (
            "rec = fetch(order)\nreturn rec\n",
            "rec = fetch(order)\nlog_audit(rec)\nreturn rec\n",
        )
        lr = bp.learn_edit_script([ex1, ex2])
        self.assertTrue(lr["learned"])
        self.assertEqual(lr["window_len"], 2)
        self.assertEqual(lr["after_len"], 3)
        self.assertGreaterEqual(lr["n_pinned"], 1)  # `fetch` pinned as invariant across both examples!
        self.assertEqual(lr["verified_examples"], 2)

        target = (
            "def load_item(sku):\n"
            "    item = fetch(sku)\n"
            "    return item\n\n"
            "def other_fn(sku):\n"
            "    item = compute(sku)\n"
            "    return item\n"
        )
        ap = bp.apply_to_source(target)
        self.assertTrue(ap["changed"])
        self.assertEqual(ap["edits_applied"], 1)  # MUST NOT touch `compute(sku)` because `fetch` is pinned!
        self.assertIn("log_audit(item)", ap["patched_source"])
        self.assertEqual(ap["patched_source"].count("log_audit"), 1)

    def test_05_aw2_historical_repair_fixtures_all_4_of_4_upstream_pass(self) -> None:
        rh = self.core.evaluate_historical_repair_fixtures(run_upstream_tests=True)
        self.assertEqual(rh["weights"], 0)
        self.assertEqual(rh["total_cases"], 4)
        self.assertEqual(rh["before_fail_count"], 4)
        self.assertEqual(rh["after_pass_count"], 4)
        self.assertGreaterEqual(rh["proposal_alpha_hit_count"], 2)

    def test_06_aw2_stray_palindrome_branch_deleted_and_p56_expand_lossless(self) -> None:
        ui_src = (ROOT / "canonical/runtime/_zw_swe_terminal_ui.py").read_text(encoding="utf-8")
        self.assertNotIn('if "palindrome" in words:', ui_src)
        from canonical.runtime import unified_zero_weight_core_p56_v1 as p56

        # Nested variadic & fixed macro round-trip under linear expand_term
        mmap = {
            "@M0": ("Add", "$0", ("Const", "1")),
            "@M1": ("Mul", ("@M0", "$0"), ("@M0", "$1")),
            "@V0": ("Seq", "$0", "$*1"),
        }
        term = ("@V0", ("@M1", ("Name", "a"), ("Name", "b")), ("@M0", ("Name", "c")), ("Const", "9"))
        exp = p56.expand_term(term, mmap)
        expected = (
            "Seq",
            ("Mul", ("Add", ("Name", "a"), ("Const", "1")), ("Add", ("Name", "b"), ("Const", "1"))),
            ("Add", ("Name", "c"), ("Const", "1")),
            ("Const", "9"),
        )
        self.assertEqual(exp, expected)

    def test_07_aw3_c99_rlbwt_mover_compression_and_roundtrip(self) -> None:
        # Highly repetitive Python code mirrors git history / multi-version codebase BWT run collapse
        sample = (ROOT / "canonical/runtime/_zw_accel.py").read_bytes()[:32768]
        rep_corpus = sample[:4096] * 8  # 32 KB repetitive 8-version snapshot
        r_single = self.core.rlbwt_compress_text(sample)
        r_rep = self.core.rlbwt_compress_text(rep_corpus)
        self.assertTrue(r_single["roundtrip_ok"])
        self.assertTrue(r_rep["roundtrip_ok"])
        self.assertTrue(r_single["used_c99"])
        self.assertTrue(r_rep["used_c99"])
        self.assertGreater(r_single["run_ratio_n_over_r"], 2.0)
        # Repetitive 8x snapshot keeps O(r) nearly constant -> ratio jumps dramatically!
        self.assertGreater(r_rep["run_ratio_n_over_r"], 12.0)

    def test_08_aw3_fm_approx_k_error_pigeonhole_search(self) -> None:
        idx = self.core.build_infinigram_fm_index(stride=64)
        corpus = b"def calculate_delta(alpha, beta):\n    return calculate_deltx(alpha, beta) + calculatf_delty(1, 2)\n"
        idx.add_shard("code", corpus)
        # 0-error exact match
        r0 = self.core.fm_approx_search(idx, b"calculate_delta", max_errors=0)
        self.assertEqual(r0["total_hits"], 1)
        # 1-error matches `calculate_delta` (0 err) and `calculate_deltx` (1 err)
        r1 = self.core.fm_approx_search(idx, b"calculate_delta", max_errors=1)
        self.assertEqual(r1["total_hits"], 2)
        self.assertEqual([h["hamming_errors"] for h in r1["hits"]], [0, 1])
        # 2-error matches all 3 (0, 1, 2 errors)
        r2 = self.core.fm_approx_search(idx, b"calculate_delta", max_errors=2)
        self.assertEqual(r2["total_hits"], 3)
        self.assertEqual([h["hamming_errors"] for h in r2["hits"]], [0, 1, 2])
        idx.close()

    def test_09_aw3_c99_binary_hdc_resonator_disentangles_clean_and_noisy(self) -> None:
        # 3 factors x 24 items = 13,824 product space, disentangled via bipolar superposition in C99!
        f_colors = [f"c{i}" for i in range(24)]
        f_shapes = [f"s{i}" for i in range(24)]
        f_sizes = [f"z{i}" for i in range(24)]
        res = self.core.build_hdc_resonator([f_colors, f_shapes, f_sizes], n_words=32, seed=2026)
        truth = ["c17", "s5", "z21"]
        hv_clean = res.bind_labels(truth)
        out_clean = res.factorize(hv_clean, max_iters=24, n_restarts=16, seed=11)
        self.assertTrue(out_clean["used_c99"])
        self.assertTrue(out_clean["exact_match"])
        self.assertEqual(out_clean["labels"], truth)
        self.assertEqual(out_clean["search_space_size"], 24 ** 3)

        # Noisy bound vector (15% bit flips = 307 of 2048 bits flipped!)
        hv_noisy = res.bind_labels(truth, noise_flip_bits=307, noise_seed=99)
        out_noisy = res.factorize(hv_noisy, max_iters=24, n_restarts=16, seed=11)
        self.assertTrue(out_noisy["used_c99"])
        self.assertEqual(out_noisy["labels"], truth)
        self.assertGreater(out_noisy["similarity"], 0.65)

    def test_10_aw3_residue_hdc_exact_add_sub_mul_crt(self) -> None:
        rhc = self.core.build_residue_hdc((11, 13, 17, 19, 23))
        self.assertEqual(rhc.range_M, 11 * 13 * 17 * 19 * 23)
        a, b = 12345, 6789
        za, zb = rhc.encode(a), rhc.encode(b)
        self.assertEqual(rhc.decode(za), a)
        self.assertEqual(rhc.decode(rhc.bind_add(za, zb)), (a + b) % rhc.range_M)
        self.assertEqual(rhc.decode(rhc.unbind_sub(za, zb)), (a - b) % rhc.range_M)
        self.assertEqual(rhc.decode(rhc.bind_mul_scalar(za, 17)), (a * 17) % rhc.range_M)
        self.assertEqual(rhc.decode(rhc.bind_mul(za, zb)), (a * b) % rhc.range_M)
        # Associative/distributive algebraic identity in residue space
        c = 421
        zc = rhc.encode(c)
        lhs = rhc.decode(rhc.bind_mul(rhc.bind_add(za, zb), zc))
        rhs = rhc.decode(rhc.bind_add(rhc.bind_mul(za, zc), rhc.bind_mul(zb, zc)))
        self.assertEqual(lhs, rhs)

    def test_11_aw4_enumo_rule_explorer_and_div0_soundness(self) -> None:
        ex_a = self.core.build_enumo_explorer("arith", seed=1337)
        rep_a = ex_a.explore(max_depth=2, max_rules=20, include_div=True)
        self.assertEqual(rep_a["weights"], 0)
        self.assertGreaterEqual(rep_a["rules_discovered"], 8)
        # MUST NOT learn unsound `x // x -> 1` (fails when x == 0!)
        for lhs, rhs in ex_a.rules:
            self.assertFalse(lhs == ("//", "x", "x") and rhs == 1)
        # Simplifies `(x + 0) * 1` -> `x` using automatically discovered rules
        self.assertEqual(ex_a.simplify(("*", ("+", "x", 0), 1)), "x")
        self.assertEqual(ex_a.simplify(("-", ("+", "x", 0), 0)), "x")

        ex_b = self.core.build_enumo_explorer("bitwise", seed=7)
        rep_b = ex_b.explore(max_depth=2, max_rules=16)
        self.assertGreaterEqual(rep_b["rules_discovered"], 6)
        self.assertEqual(ex_b.simplify(("^", "x", "x")), 0)

    def test_12_aw4_conditional_sam_learns_cond_and_forall_in_2_obs(self) -> None:
        sam = self.core.build_conditional_sam()
        # Action `flip_switch(sw)`: always sets `on(sw)`; conditionally sets `alarm(sw)` iff `armed(sw)` held;
        # universally sets `lit(b)` for every bulb `b` that is `wired(b)`!
        types = {"s1": "switch", "s2": "switch", "b1": "bulb", "b2": "bulb"}
        sam.observe(
            {("ready", "s1"), ("armed", "s1"), ("wired", "b1")},
            ("flip", ("s1",)),
            {("ready", "s1"), ("armed", "s1"), ("on", "s1"), ("alarm", "s1"), ("wired", "b1"), ("lit", "b1")},
        )
        sam.observe(
            {("ready", "s2"), ("wired", "b2")},
            ("flip", ("s2",)),
            {("ready", "s2"), ("on", "s2"), ("wired", "b2"), ("lit", "b2")},
        )
        fit = sam.fit(obj_types=types)
        self.assertEqual(fit["actions_learned"], 1)
        fm = fit["models"]["flip"]
        self.assertIn(("ready", "?p0"), fm["preconditions"])
        self.assertIn(("on", "?p0"), fm["add_effects"])
        self.assertTrue(any(c["when"] == ("armed", "?p0") and c["effect"] == ("alarm", "?p0") for c in fm["cond_effects"]))
        self.assertTrue(any(fe["var_type"] == "bulb" and fe["pred"] == "lit" for fe in fm["forall_effects"]))

        # Plan on brand-new unseen switch `s3` and unseen bulb `b3`
        plan_res = sam.plan(
            init={("ready", "s3"), ("armed", "s3"), ("wired", "b3")},
            goal={("on", "s3"), ("alarm", "s3"), ("lit", "b3")},
            objects=["s3", "b3"],
            obj_types={"s3": "switch", "b3": "bulb"},
        )
        self.assertTrue(plan_res["solved"])
        self.assertEqual(plan_res["plan"], [("flip", ("s3",))])

    def test_13_aw4_monty_reference_frame_voter_equivariant_and_continual(self) -> None:
        mv = self.core.build_monty_voter()
        # Learn 2 distinct L- and T-shaped tactile objects (0 backprop)
        mv.learn_object("L_block", {(0, 0): "corner", (1, 0): "edge", (2, 0): "tip", (0, 1): "tip_r"})
        mv.learn_object("T_block", {(0, 0): "edge", (1, 0): "junction", (2, 0): "edge", (1, 1): "tip"})
        # 2 independent sensor patches observing `L_block` rotated 90 deg CCW (`(dx,dy) -> (-dy,dx)`)
        lm1 = [((0, 0), "corner"), ((0, 1), "edge"), ((0, 2), "tip")]
        lm2 = [((0, 0), "corner"), ((-1, 0), "tip_r")]
        pred = mv.vote_recognize([lm1, lm2])
        self.assertEqual(pred["predicted"], "L_block")
        self.assertTrue(pred["consensus_unanimous"])
        self.assertGreater(pred["margin"], 0.25)

        # Continual zero-forgetting addition of 3rd object `plus_block`
        mv.learn_object("plus_block", {(0, 0): "hub", (1, 0): "arm", (-1, 0): "arm", (0, 1): "arm", (0, -1): "arm"})
        pred_old = mv.vote_recognize([lm1, lm2])
        pred_new = mv.vote_recognize([[((0, 0), "hub"), ((1, 0), "arm"), ((0, 1), "arm")]])
        self.assertEqual(pred_old["predicted"], "L_block")
        self.assertEqual(pred_new["predicted"], "plus_block")

    def test_14_aw5_meme_zset_cascade_and_formal_absence_witness(self) -> None:
        mem = self.core.build_meme_zset_memory()
        mem.assert_fact("base_price", 100, tick=1)
        mem.assert_fact("tax_rate", 0.1, tick=1)
        mem.register_derived("total", ["base_price", "tax_rate"], lambda d: round(d["base_price"] * (1.0 + d["tax_rate"]), 2), tick=1)
        mem.assert_fact("invoice_note", "approved", tick=2, deps=["total"])
        self.assertEqual(mem.query("total")["value"], 110.0)

        # Supersede `base_price`: DAG cascades automatic recomputation of `total`
        upd = mem.assert_fact("base_price", 200, tick=3)
        self.assertIn("total", upd["recomputed"])
        self.assertEqual(mem.query("total")["value"], 220.0)
        self.assertEqual(mem.query("total")["z_multiplicity"], 1)

        # Retract `base_price`: Z-set `-1` cascades to `total` AND `invoice_note` with proof chains!
        ret = mem.retract_fact("base_price", tick=4, reason="supplier_cancelled")
        self.assertEqual(set(ret["cascaded_keys"]), {"total", "invoice_note"})
        q_inv = mem.query("invoice_note")
        self.assertEqual(q_inv["status"], "UNCERTAIN__ABSENCE_WITNESS")
        self.assertEqual(q_inv["absence_kind"], "retracted_or_cascaded")
        self.assertEqual(q_inv["z_multiplicity"], 0)
        self.assertEqual(q_inv["witness"]["proof_chain"], ["base_price", "total", "invoice_note"])
        # Distinguishes retracted vs never observed
        q_never = mem.query("nonexistent_fact")
        self.assertEqual(q_never["status"], "UNCERTAIN__ABSENCE_WITNESS")
        self.assertEqual(q_never["absence_kind"], "never_observed")

    def test_15_aw5_dormant_instant_learning_and_jit_organ_bridges(self) -> None:
        # 1. `h100_jit_primitive_acquisition_v1`
        acq = self.core.jit_acquire_primitive("sin")
        self.assertTrue(acq["acquired"])
        self.assertAlmostEqual(acq["sample_probe_1"], math.sin(1.0), places=12)
        self.assertEqual(len(acq["fingerprint_sha256"]), 64)
        # 2. `one_shot_reality_closure_v2` (conservative lower-bound interval ranking, never midpoint!)
        rk = self.core.compile_one_shot_gap_contract(
            {
                "candidates": [
                    {
                        "id": "c_low",
                        "success_probability_interval": [0.2, 0.9],
                        "truth_reach_lower_bound": 2.0,
                        "future_reuse_multiplier_lower_bound": 1.0,
                        "critical_path_seconds": 10.0,
                    },
                    {
                        "id": "c_hi",
                        "success_probability_interval": [0.85, 0.95],
                        "truth_reach_lower_bound": 8.0,
                        "future_reuse_multiplier_lower_bound": 2.0,
                        "critical_path_seconds": 2.0,
                    },
                ]
            },
            mode="rank",
        )
        self.assertEqual(rk["bridge"], "one_shot_reality_closure_v2")
        self.assertEqual(len(rk["ranked"]), 2)
        self.assertEqual(rk["ranked"][0]["id"], "c_hi")
        # 3. `canonical_memory_crystallizer_v1` (5-timescale memory bus)
        mc = self.core.crystallize_memory_op("self_check")
        self.assertEqual(mc["bridge"], "canonical_memory_crystallizer_v1")
        self.assertIsInstance(mc["result"], dict)

    def test_16_aw6_zero_new_regex_and_flat_runtime_file_count(self) -> None:
        for rel in (
            "canonical/runtime/_zw_accel.py",
            "canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py",
            "canonical/runtime/unified_zero_weight_core_v1.py",
        ):
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"), filename=rel)
            re_hits = sum(
                1 for n in ast.walk(tree)
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "re"
            )
            self.assertEqual(re_hits, 0, f"Unexpected re.* in {rel}")
        self.assertEqual(len(list((ROOT / "canonical/runtime").glob("*.py"))), 2335)


if __name__ == "__main__":
    unittest.main()
