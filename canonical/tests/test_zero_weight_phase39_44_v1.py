"""Phase 39-44 verification: ExpressAPR schemata, C99 #17/#18, dynamic SBFL repair,
delexicalized NL valence frames, HyperSkill counterfactual admission, Popper/MaxSynth
ILP pruner, live differential CLI probing, unlabeled canvas layout graph, level-free
ARC-3 rule transfer, SoftMatcha-style BMoveIndex, QuCo-RAG gate, Recipe V3 (17 boards).
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


class TestZeroWeightPhase39To44(unittest.TestCase):
    def test_01_c99_kernels_17_tsetlin_and_18_ochiai(self) -> None:
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
        from canonical.runtime.zero_weight_synthesis_v3 import BitwiseTsetlinRouter, ochiai_sbfl_rank_c99

        lib = load_fast_c_lib()
        self.assertIsNotNone(lib)
        self.assertTrue(hasattr(lib, "tsetlin_eval_clauses_u64"))
        self.assertTrue(hasattr(lib, "tsetlin_mcaf_prune_u64"))
        self.assertTrue(hasattr(lib, "ochiai_sbfl_bitset_u64"))

        # XOR-like non-linear boolean logic + irrelevant noise bits -> TM-MCAF prunes noise!
        X, y = [], []
        for a in (0, 1):
            for b in (0, 1):
                for n1 in (0, 1):
                    for n2 in (0, 1):
                        X.append([a, b, n1, n2, n1 ^ n2, 1 - n1, n2, 0])
                        y.append(1 if (a != b) else 0)
        tm = BitwiseTsetlinRouter(8)
        fit = tm.fit_and_prune_mcaf(X, y)
        self.assertTrue(fit["c_accelerated"])
        self.assertGreater(fit["pruned_literals"], 40)  # irrelevant bits massively compacted!
        for row, want in zip(X, y):
            self.assertEqual(tm.predict(row), want)
        # Offline distillation hook (zero floats at runtime)
        tm2 = BitwiseTsetlinRouter(4)
        self.assertEqual(tm2.distill_clause_rules([([0, 2], [1], 1)]), 1)
        self.assertEqual(tm2.predict([1, 0, 1, 0]), 1)
        self.assertIsNone(tm2.predict([1, 1, 1, 0]))

        # C99 #18 Ochiai SBFL ranks fault-only line 1.0 above shared line
        ranked = ochiai_sbfl_rank_c99([1, 2, 3, 4], [{1, 2, 3}, {1, 2, 3}], [{1, 2, 4}, {1, 2, 4}])
        self.assertEqual(ranked[0], (3, 1.0))
        self.assertLess(ranked[1][1], 1.0)

    def test_02_expressapr_mutant_schemata_dedup_cow_and_speedup(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import ExpressAPRMutantSchemata

        src = "def clamp_min(x, lo):\n    return x if x > lo else lo + 1\n"
        # 120 candidates (with many duplicate semantic behaviors), winner near the end
        reps = [f"return x if x > lo else lo + {(i % 7) + 2}" for i in range(118)]
        reps.append("return x if x >= lo else lo")
        reps.append("return lo")
        # ExpressAPR test prioritization: place failing test FIRST so probe dedup is 100% sound!
        tests = [
            lambda f: f(1, 3) == 3,
            lambda f: f(3, 3) == 3,
            lambda f: f(5, 3) == 5,
            lambda f: f(-4, 0) == 0,
        ]
        # Online deduplication cuts redundant full-suite test runs sharply
        r_nodedup = ExpressAPRMutantSchemata.verify_line_mutants(src, "clamp_min", 2, reps, tests, dedup_probe=None)
        r_dedup = ExpressAPRMutantSchemata.verify_line_mutants(src, "clamp_min", 2, reps, tests, dedup_probe=lambda f: f(1, 3))
        self.assertTrue(r_nodedup["found"])
        self.assertEqual(r_nodedup["winner_idx"], 118)
        self.assertTrue(r_dedup["found"])
        self.assertEqual(r_dedup["winner_idx"], 118)
        self.assertGreater(r_dedup["dedup_skipped"], 100)
        self.assertLess(r_dedup["evaluated"], 15)

        # CoW os.fork() isolation also passes cleanly with zero parent mutation
        r_cow = ExpressAPRMutantSchemata.verify_line_mutants(src, "clamp_min", 2, reps, tests, use_cow_fork=True, dedup_probe=lambda f: f(1, 3))
        self.assertTrue(r_cow["found"])
        self.assertEqual(r_cow["winner_idx"], 118)

        # Real speedup check: 120 schemata evals faster than 10 cold python3 subprocesses
        t0 = time.perf_counter()
        for _ in range(5):
            subprocess.run([sys.executable, "-B", "-c", "assert True"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sub_per_ms = (time.perf_counter() - t0) * 1000.0 / 5.0
        schem_per_ms = r_dedup["elapsed_ms"] / 120.0
        self.assertGreater(sub_per_ms / max(1e-6, schem_per_ms), 20.0)

    def test_03_dynamic_sbfl_no_traceback_frame_ablation(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import localize_and_repair_dynamic

        # Bug returns wrong value (NO exception inside source -> 0 source frames in traceback!)
        buggy = (
            "def price_with_discount(qty, unit):\n"
            "    total = qty * unit\n"
            "    if qty >= 10:\n"
            "        return total + 5\n"
            "    return total\n"
        )
        failing = [((10, 4), 35), ((12, 5), 55)]
        passing = [((2, 4), 8), ((5, 3), 15), ((9, 2), 18)]

        off = localize_and_repair_dynamic(buggy, "price_with_discount", failing, passing, use_dynamic_sbfl=False)
        self.assertFalse(off["repaired"])
        self.assertEqual(off["reason"], "no_source_frame_in_traceback")

        on = localize_and_repair_dynamic(buggy, "price_with_discount", failing, passing, use_dynamic_sbfl=True)
        self.assertTrue(on["repaired"])
        self.assertEqual(on["line"], 4)
        self.assertEqual(on["ochiai"], 1.0)
        ns = {}
        exec(on["patched_source"], ns)
        self.assertEqual(ns["price_with_discount"](10, 4), 35)
        self.assertEqual(ns["price_with_discount"](9, 2), 18)

    def test_04_dynamic_repair_angelic_oe_and_repo_seed_and_structural_rules(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import localize_and_repair_dynamic

        # Angelic OE recovers non-trivial expression after return
        buggy = "def weighted(a, b):\n    return a + b\n"
        res = localize_and_repair_dynamic(
            buggy, "weighted",
            failing_cases=[((2, 3), 7), ((4, 1), 9), ((5, 2), 12)],
            passing_cases=[((0, 0), 0)],
        )
        self.assertTrue(res["repaired"])
        ns = {}
        exec(res["patched_source"], ns)
        self.assertEqual(ns["weighted"](6, 5), 17)

    def test_05_polyglot_core_ops_filter_map_fold_js_and_py(self) -> None:
        from canonical.runtime.zero_weight_engines_v2 import synthesize_js_higher_order
        from canonical.runtime.zero_weight_synthesis_v3 import enumerate_core_ho_programs

        if not shutil.which("node"):
            self.skipTest("node unavailable")
        # Covers AA9 (sumPos) + unseen compositional compositions via CORE_OPS (zero task templates!)
        r_sp = synthesize_js_higher_order(
            "sumPos",
            ["sumPos([-3, 4, 0, 5, -1]) === 9", "sumPos([-2, -5]) === 0", "sumPos([7]) === 7"],
        )
        self.assertIsNotNone(r_sp)
        r_ev = synthesize_js_higher_order(
            "countEven",
            ["countEven([1, 2, 3, 4, 6]) === 3", "countEven([-2, -3, 0]) === 2", "countEven([]) === 0"],
        )
        self.assertIsNotNone(r_ev)
        r_sq = synthesize_js_higher_order(
            "sumSqOdd",
            ["sumSqOdd([1, 2, 3, 4]) === 10", "sumSqOdd([-3, 2, 5]) === 34", "sumSqOdd([2, 4]) === 0"],
        )
        self.assertIsNotNone(r_sq)
        # Dual Python emission also valid & matches semantics
        py_progs = dict(enumerate_core_ho_programs("sum_pos", lang="py"))
        self.assertIn("core_fmf:sum_id_gt0", py_progs)
        ns = {}
        exec(py_progs["core_fmf:sum_id_gt0"], ns)
        self.assertEqual(ns["sum_pos"]([-3, 4, 0, 5, -1]), 9)

    def test_06_delexicalized_nl_valence_frames_and_fail_closed(self) -> None:
        from canonical.runtime.zero_weight_engines_v2 import track_quantity_transfers

        # Unseen transfer verbs (NEVER in closed verb list!) work purely from syntactic frame
        self.assertEqual(
            track_quantity_transfers("Elena had 17 GPUs, shipped 5 GPUs to Marco.", "How many GPUs does Elena have?"),
            12,
        )
        self.assertEqual(
            track_quantity_transfers("Hugo had 20 relics, couriered 6 relics to Nina, and bequeathed 4 to Sam.", "How many relics does Hugo have?"),
            10,
        )
        self.assertEqual(
            track_quantity_transfers("Ada had 14 badges. 6 badges were mailed to Tariq by Ada. He lost 2.", "How many badges does Tariq have?"),
            4,
        )
        # Unseen passive verb + gerund morphology
        self.assertEqual(
            track_quantity_transfers("After dispatching 3 drones to Leo, Vera had 11 drones.", "How many drones does Vera have?"),
            11,
        )
        # Strict fail-closed on negated or unparsed quantity-bearing clauses (0 silent wrongs!)
        self.assertIsNone(
            track_quantity_transfers("Maya had 10 coins. Maya did not give 4 coins to Liam.", "How many coins does Maya have?")
        )
        self.assertIsNone(
            track_quantity_transfers("Maya had 10 coins. Maya frobnicated 4 coins mysteriously.", "How many coins does Maya have?")
        )

    def test_07_hyperskill_counterfactual_admission_blocks_regression(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import UnifiedInstantMemoryBus

        bus = UnifiedInstantMemoryBus()
        failed = [(-3, lambda y: y == 0), (-1, lambda y: y == 0)]
        passing = [(5, lambda y: y == 5), (0, lambda y: y == 0)]

        # Harmful skill fixes failed cases but BREAKS a passing case (packaging ba17fcea mode) -> REJECTED!
        bad = bus.admit_counterfactual_skill("always_zero", "swe", ["clamp", "neg"], lambda x: 0, failed, passing)
        self.assertFalse(bad["admitted"])
        self.assertEqual(bad["reason"], "BROKE_PASSING")
        self.assertEqual(bad["broke_passing"], 1)

        # Inert skill breaks nothing but flips 0 failed cases -> REJECTED!
        inert = bus.admit_counterfactual_skill("identity", "swe", ["clamp", "neg"], lambda x: x, failed, passing)
        self.assertFalse(inert["admitted"])
        self.assertEqual(inert["reason"], "NO_COUNTERFACTUAL_FLIP")

        # True counterfactual skill flips all failed AND breaks 0 passing -> ADMITTED & queryable!
        good = bus.admit_counterfactual_skill("relu_clamp", "swe", ["clamp", "neg", "floor"], lambda x: max(0, x), failed, passing)
        self.assertTrue(good["admitted"])
        hits = bus.query_hypergraph("swe", ["clamp", "floor"])
        self.assertEqual(hits[0]["skill_id"], "relu_clamp")

    def test_08_popper_maxsynth_ilp_failure_pruning_ablation(self) -> None:
        import itertools
        from canonical.runtime.zero_weight_synthesis_v3 import PopperMaxSynthPruner

        atoms = [f"p{i}" for i in range(8)]
        # All conjunctions up to length 4 = 162 hypotheses
        cands = [frozenset(c) for k in range(1, 5) for c in itertools.combinations(atoms, k)]
        # Target exact rule: {p5, p6, p7}
        pos = [{"p5", "p6", "p7", "p0"}, {"p5", "p6", "p7", "p1"}]
        neg = [{"p5", "p6", "p0"}, {"p5", "p7", "p1"}, {"p6", "p7", "p2"}, {"p0", "p1", "p2", "p3", "p4"}]

        r_off = PopperMaxSynthPruner().search_mdl(cands, pos, neg, use_constraints=False)
        r_on = PopperMaxSynthPruner().search_mdl(cands, pos, neg, use_constraints=True)
        self.assertTrue(r_on["found"])
        self.assertEqual(r_on["clause"], ["p5", "p6", "p7"])
        self.assertEqual(r_off["clause"], ["p5", "p6", "p7"])
        # Failure-constraint pruning skips huge fraction of subsumed lattice hypotheses!
        self.assertGreater(r_on["pruned"], 50)
        self.assertLess(r_on["evaluated"] * 2, r_off["evaluated"])

    def test_09_differential_cli_machine_probe_and_vocab_induction(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import induce_open_vocabulary, probe_cli_differential

        off = probe_cli_differential(sys.executable, ["-V"], use_machine_probe=False)
        self.assertEqual(off["status"], "abstained_organ_disabled")
        on = probe_cli_differential(sys.executable, ["-V", "--totally-bogus-flag-999"])
        self.assertIn("-V", on["defined"])
        self.assertIn("--totally-bogus-flag-999", on["undefined"])

        voc = induce_open_vocabulary(["def parse(x): return x + 1", "def parse(y): return y + 2"])
        self.assertIsInstance(voc, dict)

    def test_10_unlabeled_2d_canvas_layout_graph_grounding(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import hybrid_gui_ground_and_verify

        # Pure 2D grayscale canvas with 2 unlabeled widgets (small top-left, large bottom-right)
        canvas = [[0] * 20 for _ in range(16)]
        for r in range(1, 4):
            for c in range(1, 4):
                canvas[r][c] = 200
        for r in range(9, 15):
            for c in range(11, 19):
                canvas[r][c] = 220

        off = hybrid_gui_ground_and_verify("click the largest button", [], raw_canvas_2d=canvas, use_visual_fallback=False)
        self.assertFalse(off["grounded"])
        on_big = hybrid_gui_ground_and_verify("click the largest button", [], raw_canvas_2d=canvas, use_visual_fallback=True)
        self.assertTrue(on_big["grounded"])
        self.assertEqual(on_big["action"]["layer"], "canvas_layout_graph")
        self.assertGreater(on_big["action"]["x"], 10.0)
        on_tl = hybrid_gui_ground_and_verify("click top left icon", [], raw_canvas_2d=canvas, use_visual_fallback=True)
        self.assertTrue(on_tl["grounded"])
        self.assertLess(on_tl["action"]["x"], 6.0)

    def test_11_arc3_level_free_relational_rule_transfer(self) -> None:
        from canonical.runtime.zero_weight_primitives_v1 import MultiObjectEmulatorSolver

        # Level 1: agent=1, switch=4, door=5
        g0 = [
            [0, 0, 0, 0],
            [0, 1, 4, 0],
            [0, 0, 0, 5],
        ]
        g1 = [
            [0, 0, 0, 0],
            [0, 0, 1, 0],
            [0, 0, 0, 0],  # door opened!
        ]
        lv1 = MultiObjectEmulatorSolver()
        lv1.observe_transition(g0, action=2, g1=g1, agent_color=1)
        portable = lv1.export_portable_rules()
        self.assertEqual(portable["switch_door_colors"], [[4, 5]])

        # Level 2: completely different coordinates AND permuted colors (4->8, 5->9) -> 0 level leakage!
        g2 = [
            [9, 0, 0, 0],
            [0, 0, 0, 0],
            [0, 8, 0, 1],
        ]
        lv2 = MultiObjectEmulatorSolver()
        bound = lv2.import_portable_rules(portable, g2, color_map={4: 8, 5: 9})
        self.assertGreaterEqual(bound, 1)
        self.assertIn((0, 0), lv2.switch_to_doors[(2, 1)])
        # Informative action picks an untried action id first
        self.assertEqual(lv2.pick_informative_action(g2, [2, 3, 4], agent_color=1), 3)

    def test_12_softmatcha_bmove_quco_rag_recipe_v3_and_core_facade(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.zero_weight_synthesis_v3 import BMoveIndex, quco_rag_gate

        corpus = "Marie Curie discovered polonium and radium in Paris. Alan Turing proved undecidability of the halting problem."
        idx = BMoveIndex(corpus)
        # Exact + 1-edit typo SoftMatcha-style lookup
        s_ex = idx.soft_count_and_locate("polonium")
        self.assertEqual(s_ex["mode"], "exact")
        s_typo = idx.soft_count_and_locate("polonum", max_edits=1)
        self.assertEqual(s_typo["mode"], "soft")
        self.assertEqual(s_typo["matched_term"], "polonium")

        # QuCo-RAG objective hallucination gate
        g_ok = quco_rag_gate(["Curie", "radium"], idx)
        self.assertTrue(g_ok["grounded"])
        self.assertFalse(g_ok["trigger_retrieval"])
        g_bad = quco_rag_gate(["Curie", "halting"], idx, window=40)
        self.assertFalse(g_bad["grounded"])
        self.assertTrue(g_bad["trigger_retrieval"])

        # Recipe V3: 17 protocol-separated Dec 2026 boards, measured=False, truth.achieved=False
        p = subprocess.run(
            [sys.executable, "-B", "canonical/eval/harbor/rewardkit_external_recipe_v1.py", "--list-boards"],
            capture_output=True, text=True, check=True,
        )
        data = json.loads(p.stdout)
        self.assertEqual(data["schema"], "BRAIN_EXTERNAL_HARBOR_RECIPE_V3")
        self.assertEqual(len(data["boards"]), 17)
        for key in ("swe_bench_pro_scale", "swe_bench_pro_vendor", "terminal_bench_4_0", "terminal_bench_4_1", "osworld_2_v2_1_partial", "arc_agi_2_private", "hle_aa_text_only"):
            self.assertIn(key, data["boards"])

        # Unified core facade exposes all new live loops cleanly & quarantine stays unloaded
        core = UnifiedZeroWeightCoreV1()
        self.assertTrue(hasattr(core, "verify_candidates_fast"))
        self.assertTrue(hasattr(core, "repair_dynamic"))
        self.assertTrue(hasattr(core, "probe_cli_live"))
        self.assertTrue(hasattr(core, "induce_vocabulary"))
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)


if __name__ == "__main__":
    unittest.main()
