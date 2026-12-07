"""Phase 51-56 tests with explicit ON/OFF causal ablations (strictly 0 neural weights)."""
from __future__ import annotations

import pathlib
import sys
import unittest

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime import zero_weight_primitives_v1 as zwp
from canonical.runtime import zero_weight_synthesis_v3 as zws


class TestPhase51To56(unittest.TestCase):
    def test_01_c99_kernels_22_24_loaded(self) -> None:
        lib = zwp.load_fast_c_lib()
        self.assertIsNotNone(lib)
        for sym in ("ppmi_sparse_sim_f64", "hdc_vsa_bind_u64", "ilp_symbreak_filter_u64"):
            self.assertTrue(hasattr(lib, sym), f"Missing C99 kernel: {sym}")

    def test_02_shifted_ppmi_c99_matches_python_and_groups_synonyms(self) -> None:
        corpus = [
            ["client", "sent", "http", "request", "to", "server", "port"],
            ["client", "sent", "http", "packet", "to", "server", "port"],
            ["browser", "dispatched", "http", "request", "to", "host", "port"],
            ["browser", "dispatched", "http", "packet", "to", "host", "port"],
            ["orchard", "grew", "sweet", "apple", "on", "tree", "branch"],
            ["orchard", "grew", "sweet", "pear", "on", "tree", "branch"],
        ] * 4
        idx = zws.ShiftedPPMIIndex(shift_k=1.0, window=2).fit(corpus)
        r_c = idx.nearest("request", top_k=3, use_c99=True)
        r_py = idx.nearest("request", top_k=3, use_c99=False)
        self.assertTrue(r_c["c_accelerated"])
        self.assertFalse(r_py["c_accelerated"])
        self.assertEqual(r_c["neighbors"][0][0], "packet")
        self.assertEqual(r_py["neighbors"][0][0], "packet")
        self.assertAlmostEqual(r_c["neighbors"][0][1], r_py["neighbors"][0][1], places=3)
        self.assertEqual(r_c["weights"], 0)

    def test_03_binary_hdc_vsa_bind_unbind_and_analogy(self) -> None:
        sp = zws.BinaryHDCSpace(n_words=16)
        a, b = sp.atom("role_host"), sp.atom("nginx")
        bound, c_ok = sp.bind(a, b, shift=0)
        self.assertTrue(c_ok)
        unbound, _ = sp.bind(a, bound, shift=0)
        self.assertEqual(unbound, b)  # exact XOR involution
        ans = sp.solve_analogy(
            [("planet", "earth"), ("star", "sun"), ("orbit", "gravity")],
            [("planet", "electron"), ("star", "nucleus"), ("orbit", "coulomb")],
            "star",
            ["electron", "nucleus", "coulomb", "photon", "quark"],
        )
        self.assertTrue(ans["c_accelerated"])
        self.assertEqual(ans["matches"][0][0], "nucleus")

    def test_04_ilp_symbreak_c99_causal_pruning(self) -> None:
        # Commutative op 1 (a+b == b+a) and idempotent op 2 (a&a pruned)
        triples = [
            (1, 10, 20), (1, 20, 10), (1, 10, 20),
            (1, 5, 9), (1, 9, 5),
            (2, 7, 7), (2, 7, 8), (2, 8, 7),
            (3, 1, 2), (3, 2, 1),  # non-commutative: both kept!
        ]
        rc = zws.symbreak_prune_candidates(triples, commutative_ops=(1, 2), idempotent_ops=(2,), use_c99=True)
        rp = zws.symbreak_prune_candidates(triples, commutative_ops=(1, 2), idempotent_ops=(2,), use_c99=False)
        self.assertTrue(rc["c_accelerated"])
        self.assertEqual(rc["kept_indices"], rp["kept_indices"])
        self.assertEqual(rc["kept_count"], 5)  # (1,10,20), (1,5,9), (2,7,8), (3,1,2), (3,2,1)
        self.assertGreaterEqual(rc["reduction_ratio"], 2.0)

    def test_05_multihunk_getafix_learner_ablation_on_real_diff_shapes(self) -> None:
        train = [
            "diff --git a/a.py b/a.py\n@@ -1,2 +1,2 @@\n-x = 1\n+x = 2\n@@ -9,1 +9,2 @@\n+y = 3\n",
            "diff --git a/b.py b/b.py\n@@ -1,2 +1,2 @@\n-m = 4\n+m = 5\n@@ -8,1 +8,2 @@\n+n = 6\n",
            "diff --git a/pyproject.toml b/pyproject.toml\n@@ -1,2 +1,2 @@\n-version = '1.0'\n+version = '1.1'\n",
            "diff --git a/pyproject.toml b/pyproject.toml\n@@ -1,2 +1,2 @@\n-version = '1.1'\n+version = '1.2'\n",
        ]
        lr = zws.MultiHunkGetafixLearner(min_support=2)
        for d in train:
            lr.observe_commit(d)
        test_coupled = (
            "diff --git a/c.py b/c.py\n@@ -2,2 +2,2 @@\n-k = 10\n+k = 20\n"
            "diff --git a/pyproject.toml b/pyproject.toml\n@@ -1,2 +1,2 @@\n-version = '1.2'\n+version = '1.3'\n"
        )
        self.assertTrue(lr.is_reachable(test_coupled, warm=True, use_multihunk_decomp=True))
        unseen_kind = "diff --git a/d.rs b/d.rs\n@@ -1,1 +1,1 @@\n-fn a(){}\n+fn b(){}\n"
        self.assertFalse(lr.is_reachable(unseen_kind, warm=True, use_multihunk_decomp=True))

    def test_06_cross_lang_anti_unify_ir_wires_epistemic_organ(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        out = core.cross_lang_anti_unify("def f(x):\n    return x + 1\n", "def g(y):\n    return y + 2\n", target_lang="javascript")
        self.assertEqual(out["status"], "ok")
        self.assertGreaterEqual(out["holes"], 1)
        self.assertIn("return", out["emitted"])
        self.assertIn("?H0", out["pattern"])
        self.assertIn("epistemic_admission_and_self_play_v1", " ".join(sys.modules))

    def test_07_brief_repair_contract_grounded(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        b = core.extract_repair_brief(
            "def test_div():\n    assert safe_div(4, 0) == 0\n",
            "File 'm.py', line 2\nZeroDivisionError: division by zero\n",
        )
        self.assertTrue(b["grounded"])
        self.assertEqual(b["fix_direction"], "add_guard_or_modify")
        self.assertEqual(len(b["expectations"]), 1)

    def test_08_isl_ux_biabduce_zero_fp_on_guarded_code(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        buggy = "def bad():\n    u = None\n    return u.name\ndef bad2():\n    d = 0\n    return 10 / d\n"
        safe = "def ok(u):\n    if u is None:\n        return ''\n    return u.name\n"
        rb = core.prove_bugs_isl(buggy)
        rs = core.prove_bugs_isl(safe)
        self.assertTrue(rb["under_approximate"])
        self.assertEqual({b["kind"] for b in rb["bugs"]}, {"none_deref", "div_by_zero"})
        self.assertEqual(rs["count"], 0)

    def test_09_hole_demand_organs_causal_on_off_ablation(self) -> None:
        src = "def clip(x, flag, strict):\n    if flag and not strict:\n        return 10\n    return x\n"
        off = zws.mine_hole_demands_unified(src, use_repo_organs=False)
        on = zws.mine_hole_demands_unified(src, "assert clip(5, True, False) == 10\n", use_repo_organs=True)
        self.assertEqual(off["constant_holes"], 0)
        self.assertGreater(on["constant_holes"], 0)
        self.assertGreater(on["bool_guards"], 0)

    def test_10_guide_is_test_suite_and_repertoire_query(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        md = "# Demo\n```python\nx = 2 + 3\nassert x == 5\n```\n"
        g = core.compile_guide_tests(md, execute_python=True)
        self.assertEqual(g["fenced_blocks"], 1)
        self.assertEqual(g["executed_passed"], 1)
        self.assertEqual(g["executed_failed"], 0)
        rq = core.query_os_repertoire("git")
        self.assertTrue(rq["found"])
        self.assertGreater(rq["subcommand_count"], 5)

    def test_11_webmcp_first_with_aria_fallback_and_disabled_guard(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        tools = [
            {"name": "create_invoice", "description": "Create a billing invoice"},
            {"name": "export_report", "description": "Export financial report"},
        ]
        r_mcp = core.ground_ui_unified("Create a new invoice", webmcp_tools=tools)
        self.assertEqual(r_mcp["mode"], "webmcp")
        self.assertEqual(r_mcp["matched"]["name"], "create_invoice")
        aria = '- button "Export PDF" [disabled]\n- button "Export CSV"\n'
        r_aria = core.ground_ui_unified("Click Export PDF", aria_yaml=aria)
        self.assertEqual(r_aria["mode"], "aria_yaml")
        self.assertIsNone(r_aria["matched"])  # disabled dominance guard preserved!

    def test_12_convex_mdp_active_inference_explores_untried_then_goal(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        trans = {("s0", "a"): {"s0": 5}}
        r1 = core.active_inference_step("s0", ["a", "b"], trans, {"s0": 5}, {"goal"})
        self.assertEqual(r1["action"], "b")  # epistemic novelty on untried (s0, b)
        trans2 = {("s0", "a"): {"s0": 5}, ("s0", "b"): {"goal": 5}}
        r2 = core.active_inference_step("s0", ["a", "b"], trans2, {"s0": 5, "goal": 5}, {"goal"}, epistemic_weight=0.1)
        self.assertEqual(r2["action"], "b")  # pragmatic goal pursuit

    def test_13_prolong_ledger_and_salsa_early_cutoff(self) -> None:
        led = zws.ProLongEpisodeLedger()
        led.record((0, 0), "UP", (0, 0), predicted=(0, 1))
        led.record((0, 0), "RIGHT", (1, 0), predicted=(1, 0), reward=1.0)
        self.assertEqual(led.surprises, [0])
        self.assertEqual(led.effective_actions(), {"UP": 0.0, "RIGHT": 1.0})
        eng = zws.SalsaQueryEngine()
        eng.set_input("raw", "  hello  ")
        norm = lambda: eng.get_input("raw").strip()
        self.assertEqual(eng.query("norm", norm), "hello")
        self.assertEqual(eng.query("norm", norm), "hello")
        self.assertEqual(eng.stats["hits"], 1)
        eng.set_input("raw", "hello")  # value changes, normalized output identical -> early cutoff!
        self.assertEqual(eng.query("norm", norm), "hello")
        self.assertEqual(eng.stats["early_cutoffs"], 1)

    def test_14_zero_quarantine_and_zero_weights(self) -> None:
        self.assertFalse(any("causal_twin_solvers_v1" in k for k in sys.modules))
        self.assertEqual(zws.harvest_condition_demands("def f(x):\n    if x < 0:\n        return 0\n    return x\n")["weights"], 0)
        self.assertIsNotNone(UnifiedZeroWeightCoreV1())


if __name__ == "__main__":
    unittest.main()
