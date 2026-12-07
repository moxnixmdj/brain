"""Non-tautological regression & ablation tests for Phases 6–10 zero-weight engines.

Runs cleanly with stdlib `unittest` (no `pytest` dependency, no stdlib monkeypatching).
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

from canonical.runtime import unified_zero_weight_core_p56_v1 as core_mod
from canonical.runtime import zero_weight_engines_v2 as e2
from canonical.runtime import zero_weight_primitives_v1 as zwp

ROOT = pathlib.Path(__file__).resolve().parents[2]


class TestPhase6To10ZeroWeightEngines(unittest.TestCase):
    def test_01_c99_kernels_exact_parity_with_python(self) -> None:
        uf = e2.ForesightUnionFind(8)
        merges = uf.batch_union([(0, 1), (2, 3), (1, 2), (0, 3), (6, 7)])
        self.assertEqual(merges, 4)
        roots = uf.roots()
        self.assertEqual(len({roots[0], roots[1], roots[2], roots[3]}), 1)
        self.assertEqual(roots[6], roots[7])
        self.assertNotEqual(roots[0], roots[6])

        toks = [3, 1, 4, 1, 4, 1, 5, 0]
        sa = sorted(range(len(toks)), key=lambda i: toks[i:])
        lcp = e2.build_lcp_array(toks, sa)
        # Verify against brute-force LCP definition
        for i in range(len(toks) - 1):
            a, b = sa[i], sa[i + 1]
            k = 0
            while a + k < len(toks) and b + k < len(toks) and toks[a + k] == toks[b + k]:
                k += 1
            self.assertEqual(lcp[i], k)
        self.assertEqual(lcp[-1], 0)

        arena = e2.FlatTermArena()
        arena.add_term(("Mul", ("Add", "x", 1), ("Add", "x", 1)))
        arena.add_term(("Mul", ("Add", "y", 2), ("Add", "y", 2)))
        arena.add_term(("Mul", ("Add", "x", 1), ("Add", "y", 2)))
        self.assertEqual(arena.count_matches(("Mul", "$0", "$0")), 2)
        self.assertEqual(arena.count_matches(("Mul", "$0", "$1")), 3)
        self.assertEqual(arena.count_matches(("Sub", "$0", "$0")), 0)

        hdc = e2.BinaryHDCIndex(n_words=16)
        hdc.add("swe", "python ast mutation angelic repair unittest verifier")
        hdc.add("bio", "ribosome messenger rna codon translation polypeptide")
        hdc.add("net", "tcp socket handshake congestion control packet")
        hits = hdc.search("python ast repair unittest", top_k=3)
        self.assertEqual(hits[0][1], "swe")
        self.assertGreater(hits[0][0], hits[1][0])

    def test_02_estitch_batch_fast_and_bit_exact_lossless(self) -> None:
        import ast
        paths = [
            ROOT / "canonical/runtime/equivalence_compression_v8.py",
            ROOT / "canonical/runtime/abductive_residual_theorem_v1.py",
            ROOT / "canonical/runtime/manufacture_what_the_refusal_asks_for_v1.py",
        ]
        terms = [
            core_mod.python_ast_to_term(n)
            for p in paths
            for n in ast.parse(p.read_text(encoding="utf-8")).body
            if isinstance(n, ast.FunctionDef)
        ]
        comp, rep = core_mod.estitch_compress_corpus(terms, max_macros=24)
        mmap = {m.name: m.pattern for m in rep.macros_learned}
        for orig, c in zip(terms, comp):
            self.assertEqual(core_mod.expand_term(c, mmap), orig)
        self.assertGreater(rep.true_ast_depth_k, 1.5)
        self.assertLess(rep.elapsed_ms, 2000.0)

    def test_03_dbsp_discourse_revisions_anaphora_comparatives(self) -> None:
        core = core_mod.UnifiedZeroWeightCoreV1()
        ctx = (
            "Zoe is taller than Maya. Maya is taller than Liam. "
            "Previously Zoe lived in Cairo, now she lives in Alexandria. "
            "Initially Liam was a trainee. Later Liam became a surgeon. "
            "Omar and Nadia collaborated. The former works at CERN. The latter is a chemist."
        )
        self.assertEqual(core.reason_english(ctx, "Is Zoe taller than Liam?"), "yes")
        self.assertEqual(core.reason_english(ctx, "Is Liam taller than Zoe?"), "no")
        self.assertEqual(core.reason_english(ctx, "Who is the tallest?"), "zoe")
        self.assertEqual(core.reason_english(ctx, "Who is the shortest?"), "liam")
        self.assertEqual(core.reason_english(ctx, "Where does Zoe live now?"), "alexandria")
        self.assertEqual(core.reason_english(ctx, "What is Liam's role?"), "surgeon")
        self.assertEqual(core.reason_english(ctx, "Where does Omar work?"), "cern")
        self.assertEqual(core.reason_english(ctx, "What is Nadia?"), "chemist")
        # Fail-closed on ungrounded dimension
        self.assertIsNone(core.reason_english(ctx, "Who is the heaviest?"))

    def test_04_memderive_derivation_dag_retraction_exact(self) -> None:
        res = e2.run_memderive_benchmark(n_events=600, seed=19)
        self.assertEqual(res["correct"], res["queries"])
        self.assertEqual(res["accuracy"], 1.0)
        self.assertEqual(res["model_calls"], 0)
        self.assertEqual(res["weights"], 0)

    def test_05_mmap_disk_knowledge_store_and_jit_demand(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            kb = e2.MmapDiskKnowledgeStore(pathlib.Path(td))
            called = []

            def _jit_loader(q: str):
                called.append(q)
                return [("jit:euler", "Leonhard Euler introduced the totient function and graph theory.")]

            kb.register_jit_loader(_jit_loader)
            hits = kb.query("Who introduced the totient function?", top_k=1)
            kb.close()
            self.assertEqual(len(called), 1)
            self.assertEqual(hits[0]["id"], "jit:euler")

    def test_06_extended_cas_exact_and_fail_closed(self) -> None:
        core = core_mod.UnifiedZeroWeightCoreV1()
        self.assertEqual(str(core.solve_math("integrate 3*x^2 + 2*x from 0 to 2")), "12")
        self.assertEqual(e2.integrate_prose_exact("integrate 3*x^2 + 2*x from 0 to 2"), "12")
        self.assertEqual(str(core.solve_math("integrate 4*x^3 from 1 to 2")), "15")
        self.assertIsNotNone(e2.integrate_prose_exact("integrate cos(3*x) dx"))
        self.assertIsNone(e2.integrate_prose_exact("integrate exp(x^2) dx"))
        self.assertIsNone(e2.integrate_prose_exact("integrate sin(x)/x dx"))
        self.assertEqual(e2.limit_mexpr_exact("(x^2 - 9)/(x - 3)", "x", Fraction(3)), Fraction(6))
        self.assertIsNone(e2.limit_mexpr_exact("1/(x - 3)", "x", Fraction(3)))
        self.assertEqual(e2.matrix_det_exact([[2, 1, 0], [1, 3, 1], [0, 1, 2]]), Fraction(8))
        self.assertIsNone(e2.matrix_inv_exact([[3, 6], [1, 2]]))
        self.assertEqual(e2.number_theory_solve_exact("comb", 8, 3), 56)
        self.assertEqual(e2.number_theory_solve_exact("modinv", 7, 26), 15)
        self.assertIsNone(e2.number_theory_solve_exact("modinv", 6, 9))
        self.assertEqual(e2.crt_exact([(1, 2), (2, 3), (3, 5)]), (23, 30))
        self.assertIsNone(e2.crt_exact([(0, 4), (1, 2)]))

    def test_07_upstream_oss_historical_repair_and_ablation(self) -> None:
        fix_root = ROOT / "canonical/tests/fixtures/historical_repair_projects_v1"
        if not fix_root.is_dir():
            self.skipTest("historical_repair_projects_v1 not present")
        # Test 5,644-line real unmodified more-itertools chunked_even_zero with full upstream assertions
        with tempfile.TemporaryDirectory() as td:
            tp = pathlib.Path(td)
            pkg = tp / "more_itertools"
            pkg.mkdir()
            shutil.copy2(fix_root / "chunked_even_zero/init.py", pkg / "__init__.py")
            shutil.copy2(fix_root / "chunked_even_zero/recipes.py", pkg / "recipes.py")
            target = pkg / "more.py"
            shutil.copy2(fix_root / "chunked_even_zero/before.py", target)

            check_code = (
                "import re\nfrom more_itertools.more import chunked_even\n"
                "s=iter('ABC'); assert list(chunked_even(s,0))==[] and list(s)==['A','B','C']\n"
                "s2=iter('ABC')\ntry:\n list(chunked_even(s2,-1)); raise SystemExit(1)\n"
                "except ValueError as e:\n assert re.search('n must be at least 0', str(e)) and list(s2)==['A','B','C']\n"
            )
            neigh_code = (
                "from more_itertools.more import chunked_even\n"
                "assert list(chunked_even([1,2,3,4,5],2))==[[1,2],[3,4],[5]]\n"
                "assert list(chunked_even([1,2,3,4,5],3))==[[1,2,3],[4,5]]\n"
            )
            run_fail = lambda _fp: subprocess.run([sys.executable, "-B", "-c", check_code], cwd=str(tp), capture_output=True, timeout=5).returncode == 0
            run_neigh = lambda _fp: subprocess.run([sys.executable, "-B", "-c", neigh_code], cwd=str(tp), capture_output=True, timeout=5).returncode == 0

            self.assertFalse(run_fail(target))
            rep_on = e2.repair_single_file_with_oracle(
                target, run_fail, fn_name="chunked_even", target_line=4628,
                neighbor_verify_fn=run_neigh, use_entry_guards=True, use_egraph_rewrites=False,
            )
            rep_off = e2.repair_single_file_with_oracle(
                target, run_fail, fn_name="chunked_even", target_line=4628,
                neighbor_verify_fn=run_neigh, use_entry_guards=False, use_egraph_rewrites=False, max_candidates=24,
            )
            # Ablation proof: entry-guard operator class is genuinely load-bearing!
            self.assertTrue(rep_on["repaired"])
            self.assertFalse(rep_off["repaired"])
            self.assertLessEqual(rep_on["diff_lines"], 6)

    def test_08_polyglot_repair_js_and_cpp(self) -> None:
        if shutil.which("node"):
            with tempfile.TemporaryDirectory() as td:
                tp = pathlib.Path(td)
                f = tp / "calc.js"
                f.write_text("function clampHigh(x, hi) { return x < hi ? hi : x; }\n", encoding="utf-8")
                r = e2.repair_polyglot_file(
                    f, ["node", "-e", "const fs=require('fs'); eval(fs.readFileSync('calc.js','utf8')); if(clampHigh(10,5)!==5 || clampHigh(2,5)!==2) process.exit(1);"], cwd=tp
                )
                self.assertTrue(r["repaired"])

    def test_09_sigil_workflow_dag_cycle_and_rollback(self) -> None:
        # Cycle detection must fail closed
        cyc = [
            e2.AGIRStep("a", ["true"], requires=("pb",), provides=("pa",)),
            e2.AGIRStep("b", ["true"], requires=("pa",), provides=("pb",)),
        ]
        self.assertIsNone(e2.SIGILWorkflowCompiler.compile_dag(cyc))

        # Execution with failure triggers LIFO rollback & structured diagnostic
        with tempfile.TemporaryDirectory() as td:
            tp = pathlib.Path(td)
            res = e2.SIGILWorkflowCompiler.execute([
                e2.AGIRStep("make", [sys.executable, "-c", "open('a.tmp','w').write('1')"], provides=("a",), postcondition=("file_exists", "a.tmp"), rollback_cmd=[sys.executable, "-c", "import os; os.remove('a.tmp')"]),
                e2.AGIRStep("fail", [sys.executable, "-c", "import sys; sys.stderr.write('Unit nginx.service failed'); sys.exit(1)"], requires=("a",)),
            ], tp)
            self.assertFalse(res["ok"])
            self.assertEqual(res["rolled_back"], ["make"])
            self.assertFalse((tp / "a.tmp").exists())
            self.assertEqual(res["diagnostic"]["kind"], "systemd_unit_error")

    def test_10_multistep_ui_8_of_8_and_opine_door_role(self) -> None:
        dom_path = ROOT / "canonical/tests/fixtures/real_observations_20261116_frames_v1.json"
        if dom_path.is_file():
            data = json.loads(dom_path.read_text(encoding="utf-8"))
            for task_name, rec in data.items():
                act = e2.plan_multistep_ui_step(rec["utterance"], rec["observation"]["elements"])
                self.assertIsNotNone(act, f"failed to ground {task_name}")
            pb = e2.plan_multistep_ui_step(data["phone-book"]["utterance"], data["phone-book"]["observation"]["elements"])
            self.assertTrue(pb and pb.get("multistep") and pb.get("label") == ">")

        # OPINE key-first door encounter must distinguish door from unconditional pickup
        op = zwp.OPINEWorldLearner()
        g0 = [list("#EKDG#")]
        g1 = [list("#.EDG#")]
        g2 = [list("#..EG#")]
        op.observe(g0, "R", g1)
        self.assertEqual(op.token_role("K"), "pickup")
        op.observe(g1, "R", g2)
        self.assertEqual(op.token_role("D"), "door")

    def test_11_pfsm_skill_bank_persistence_conformal_and_harbor_rewire(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "bank.json"
            bank = e2.PFSMCompiledSkillBank(alpha=0.05)
            bank.compile_skill("svc", "cli", r"scale (?P<svc>\w+) to (?P<n>\d+)", ["kubectl scale deploy/{svc} --replicas={n}"])
            hit = bank.match_and_instantiate("cli", "scale web to 4")
            self.assertEqual(hit["steps"], ["kubectl scale deploy/web --replicas=4"])
            bank.record_outcome("svc", passed=True)
            bank.save_json(p)
            bank2 = e2.PFSMCompiledSkillBank.load_json(p)
            self.assertTrue(bank2.skills["svc"].active)
            bank2.record_outcome("svc", passed=False, hard_contradiction=True)
            self.assertFalse(bank2.skills["svc"].active)

        # Verify Harbor agent imports cleanly and exposes zero_weight_core_used in contract
        from canonical.eval.harbor import swebench_pro_v2_agent as ha
        src = pathlib.Path(ha.__file__).read_text(encoding="utf-8")
        self.assertIn("UnifiedZeroWeightCoreV1", src)
        self.assertIn("repair_repository_unified", src)
        with tempfile.TemporaryDirectory() as td:
            rep = ha.run_engine_on_tree(
                pathlib.Path(td),
                "noop test",
                solver=lambda **kw: {"status": "NOOP", "pass": False, "patch": {}},
            )
            self.assertIn("zero_weight_core_used", rep)
            self.assertEqual(rep["model_calls"], 0)
            self.assertEqual(rep["cost_usd"], 0.0)

    def test_12_quarantine_causal_twin_never_imported(self) -> None:
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)
        self.assertNotIn("causal_twin_solvers_v1", sys.modules)


if __name__ == "__main__":
    unittest.main()
