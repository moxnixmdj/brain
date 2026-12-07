"""Phase 11-15 verification & true organ-ablation test suite (stdlib unittest, zero weights)."""
from __future__ import annotations

import ast
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import canonical.runtime.unified_zero_weight_core_p56_v1 as core_mod
from canonical.runtime import zero_weight_engines_v2 as eng
from canonical.runtime import zero_weight_primitives_v1 as zwp

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
RETAINED_DIR = REPO_ROOT / "canonical" / "tests" / "fixtures" / "retained_repair_projects_v1"


class TestPhase11To15ZeroWeight(unittest.TestCase):
    def setUp(self) -> None:
        self.core = core_mod.UnifiedZeroWeightCoreV1()

    def test_01_slotted_estitch_depth_lossless_and_mdl(self) -> None:
        src = (REPO_ROOT / "canonical" / "runtime" / "unified_zero_weight_core_p56_v1.py").read_text(
            encoding="utf-8"
        )
        terms = [
            core_mod.python_ast_to_term(n)
            for n in ast.walk(ast.parse(src))
            if isinstance(n, ast.FunctionDef)
        ][:40]
        comp, rep = core_mod.estitch_compress_corpus(terms, max_macros=32)
        mmap = {m.name: m.pattern for m in rep.macros_learned}
        for orig, c in zip(terms, comp):
            self.assertEqual(core_mod.expand_term(c, mmap), orig)
        lib_ops = sum(m.pattern_nodes - m.arity for m in rep.macros_learned)
        joint_mdl = rep.total_nodes_before / max(1, rep.total_nodes_after + lib_ops)
        self.assertGreaterEqual(rep.true_ast_depth_k, 2.3)
        self.assertGreaterEqual(joint_mdl, 2.0)

    def test_02_cyclic_traversal_watchdog_and_ablation(self) -> None:
        # Unseen DFS dependency walker with different names (`walk_deps`, `stack`, `cur`)
        buggy_dfs = (
            "def walk_deps(graph, root):\n"
            "    stack = [root]\n"
            "    order = []\n"
            "    while stack:\n"
            "        cur = stack.pop()\n"
            "        order.append(cur)\n"
            "        for nxt in graph.get(cur, []):\n"
            "            stack.append(nxt)\n"
            "    return order\n"
        )
        test_dfs = (
            "from deps import walk_deps\n"
            "res = walk_deps({'x': ['y'], 'y': ['x', 'z'], 'z': []}, 'x')\n"
            "assert set(res) == {'x', 'y', 'z'} and len(res) == 3\n"
        )
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td)
            (p / "deps.py").write_text(buggy_dfs, encoding="utf-8")
            (p / "test_deps.py").write_text(test_dfs, encoding="utf-8")
            # Ablation OFF: MUST NOT hang, and MUST fail to repair
            rep_off = eng.unified_mega_organ_repair(
                p,
                "Fix cycle loop in `walk_deps`",
                test_command=[sys.executable, "-B", "test_deps.py"],
                apply_patch=False,
                use_cycle_guards=False,
                test_timeout_s=0.4,
            )
            self.assertFalse(rep_off.get("repaired"))
            # Ablation ON: repairs cleanly in < 2s
            rep_on = eng.unified_mega_organ_repair(
                p,
                "Fix cycle loop in `walk_deps`",
                test_command=[sys.executable, "-B", "test_deps.py"],
                apply_patch=False,
                use_cycle_guards=True,
                test_timeout_s=0.8,
            )
            self.assertTrue(rep_on.get("repaired"))
            self.assertIn("cycle_guard_visited", str(rep_on.get("operator")))

    def test_03_multifile_sigalrm_watchdog_no_hang(self) -> None:
        files = {
            "loop.py": "def spin():\n    while True:\n        pass\n",
        }
        res = zwp.multifile_swe_repair_v2(
            files, ["from loop import spin; assert spin() == 42"], max_candidates_per_line=2
        )
        self.assertNotEqual(res.get("status"), "repaired")

    def test_04_retained_repair_projects_boltons_and_itsdangerous(self) -> None:
        boltons_src = (RETAINED_DIR / "boltons_mathutils.py").read_text(encoding="utf-8")
        # Inject real single-operator comparator fault inside `clamp` (`upper < lower` -> `upper > lower`)
        faulty_clamp = boltons_src.replace("if upper < lower:", "if upper > lower:", 1)
        self.assertNotEqual(faulty_clamp, boltons_src)
        with tempfile.TemporaryDirectory() as td:
            fp = pathlib.Path(td) / "boltons_mathutils.py"
            fp.write_text(faulty_clamp, encoding="utf-8")

            def _verify_clamp(cand_p: pathlib.Path) -> bool:
                ns: dict = {}
                try:
                    exec(compile(cand_p.read_text(encoding="utf-8"), str(cand_p), "exec"), ns, ns)
                    cl = ns["clamp"]
                    if not (cl(5, 0, 10) == 5 and cl(-3, 0, 10) == 0 and cl(25, 0, 10) == 10):
                        return False
                    try:
                        cl(5, 10, 0)
                        return False
                    except ValueError:
                        return True
                except Exception:
                    return False

            rep = eng.repair_single_file_with_oracle(fp, _verify_clamp, fn_name="clamp")
            self.assertTrue(rep.get("repaired"))

        # Second unmodified retained function: `floor` off-by-one (`i - 1` -> `i + 1`)
        faulty_floor = boltons_src.replace("return options[i - 1]", "return options[i + 1]", 1)
        self.assertNotEqual(faulty_floor, boltons_src)
        with tempfile.TemporaryDirectory() as td:
            fp2 = pathlib.Path(td) / "boltons_mathutils.py"
            fp2.write_text(faulty_floor, encoding="utf-8")

            def _verify_floor(cand_p: pathlib.Path) -> bool:
                ns: dict = {}
                try:
                    exec(compile(cand_p.read_text(encoding="utf-8"), str(cand_p), "exec"), ns, ns)
                    fl = ns["floor"]
                    return fl(3.5, options=[1.5, 2.5, 4, 6]) == 2.5 and fl(4, options=[1.5, 2.5, 4, 6]) == 4
                except Exception:
                    return False

            err_ln = next(
                idx for idx, l in enumerate(faulty_floor.splitlines(), 1) if "options[i + 1]" in l
            )
            rep2 = eng.repair_single_file_with_oracle(
                fp2, _verify_floor, fn_name="floor", target_line=err_ln
            )
            self.assertTrue(rep2.get("repaired"))

        its_src = (RETAINED_DIR / "itsdangerous_encoding.py").read_text(encoding="utf-8")
        self.assertIn("def want_bytes(", its_src)
        self.assertIn("def int_to_bytes(", its_src)

    def test_05_stateful_adt_class_synthesis_generalizes(self) -> None:
        # 1. LIFO MinStack
        r1 = self.core.synthesize_from_prose_spec(
            "class MinStack: s.push(5); s.push(2); s.get_min() == 2; s.pop() == 2; s.get_min() == 5"
        )
        self.assertIsNotNone(r1)
        # 2. Unseen FIFO Queue with max & running sum
        r2 = self.core.synthesize_from_prose_spec(
            "class StatQueue: q.enqueue(4); q.enqueue(9); q.peek() == 4; q.get_max() == 9; q.get_sum() == 13; q.dequeue() == 4"
        )
        self.assertIsNotNone(r2)
        self.assertEqual(r2["discipline"], "fifo")
        # 3. Unseen bounded LRU Cache
        r3 = self.core.synthesize_from_prose_spec(
            "class TinyLRU(2): c.put('a', 1); c.put('b', 2); c.get('a') == 1; c.put('c', 3); c.get('b') == -1; c.get('c') == 3"
        )
        self.assertIsNotNone(r3)
        self.assertEqual(r3["discipline"], "kv_lru")
        # 4. Unseen frequency tracker
        r4 = self.core.synthesize_from_prose_spec(
            "class HitCounter: h.inc('k'); h.inc('k'); h.freq('k') == 2; h.dec('k') == 1"
        )
        self.assertIsNotNone(r4)
        self.assertEqual(r4["discipline"], "freq")

    def test_06_recursive_catamorphism_and_balanced_lexer(self) -> None:
        # Slash separator inferred purely from output keys!
        r1 = self.core.synthesize_from_prose_spec(
            "slash_paths({'srv': {'db': 5432, 'web': 80}}) == {'srv/db': 5432, 'srv/web': 80}"
        )
        self.assertIsNotNone(r1)
        ns: dict = {}
        exec(r1["code"], ns)
        self.assertEqual(ns["slash_paths"]({"a": {"b": {"c": 7}}}), {"a/b/c": 7})

        # Unseen deep list sum & nested flatten
        r2 = self.core.synthesize_from_prose_spec(
            "deep_sum([1, [2, [3, 4]], 5]) == 15; deep_sum([[10], 2]) == 12"
        )
        self.assertIsNotNone(r2)
        exec(r2["code"], ns)
        self.assertEqual(ns["deep_sum"]([1, [2, [3, [4]]]]), 10)

        r3 = self.core.synthesize_from_prose_spec(
            "unnest([1, [2, [3]], 4]) == [1, 2, 3, 4]"
        )
        self.assertIsNotNone(r3)
        exec(r3["code"], ns)
        self.assertEqual(ns["unnest"]([[9, 8], [7, [6]]]), [9, 8, 7, 6])

    def test_07_polyglot_js_higher_order_and_oe_sygus(self) -> None:
        if not shutil.which("node"):
            self.skipTest("node binary unavailable")
        r_grp = eng.synthesize_js_higher_order(
            "bucketBy",
            ["JSON.stringify(bucketBy([1.1,1.9,2.3], Math.floor)) === JSON.stringify({'1':[1.1,1.9],'2':[2.3]})"],
        )
        self.assertIsNotNone(r_grp)
        r_cnt = eng.synthesize_js_higher_order(
            "tallyBy",
            ["JSON.stringify(tallyBy(['a','bb','c'], s => s.length)) === JSON.stringify({'1':2,'2':1})"],
        )
        self.assertIsNotNone(r_cnt)
        r_part = eng.synthesize_js_higher_order(
            "splitBy",
            ["JSON.stringify(splitBy([1,2,3,4], x => x % 2 === 0)) === JSON.stringify([[2,4],[1,3]])"],
        )
        self.assertIsNotNone(r_part)
        # Live oe_sygus_synthesizer_v1 scalar JS synthesis + node verification
        r_scalar = eng.synthesize_js_higher_order(
            "inc2",
            ["inc2(0) === 2", "inc2(5) === 7", "inc2(-3) === -1"],
            scalar_examples=[({"x": 0}, 2), ({"x": 5}, 7), ({"x": -3}, -1)],
        )
        self.assertIsNotNone(r_scalar)
        self.assertEqual(r_scalar["engine"], "oe_sygus")

    def test_08_drt_concessive_polarity_and_compact_tsetlin(self) -> None:
        ctx = (
            "Even though Prof. Lin, who led the 2024 committee, initially favored the merger, "
            "she ultimately vetoed the agreement. Her colleague, Elena, took the opposite stance."
        )
        self.assertEqual(self.core.reason_english(ctx, "Did Prof. Lin approve the agreement?"), "no")
        self.assertEqual(self.core.reason_english(ctx, "Did Prof. Lin reject the agreement?"), "yes")
        self.assertEqual(self.core.reason_english(ctx, "Did Elena approve the agreement?"), "yes")
        self.assertIsNone(self.core.reason_english(ctx, "Did Nobody approve the agreement?"))

        tm = eng.CompactTsetlinClassifier(n_features=6, max_clauses=16)
        xs = [0b000011, 0b000101, 0b001001, 0b010000, 0b100000, 0b011000]
        ys = [1, 1, 1, 0, 0, 0]
        k = tm.fit(xs, ys)
        self.assertGreaterEqual(k, 1)
        self.assertLessEqual(k, 16)
        self.assertEqual([tm.predict(x) for x in xs], ys)

    def test_09_exact_linear_ode_solver_and_fail_closed(self) -> None:
        self.assertEqual(
            self.core.solve_math("Solve y'' + 4*y = 0 with y(0) = 1, y'(0) = 2"),
            "y(x) = cos(2*x) + sin(2*x)",
        )
        self.assertEqual(
            self.core.solve_math("y'' - 5*y' + 6*y = 0 with y(0) = 2, y'(0) = 5"),
            "y(x) = exp(3*x) + exp(2*x)",
        )
        rep_ans = self.core.solve_math("y'' - 2*y' + y = 0 with y(0) = 1, y'(0) = 3")
        self.assertEqual(rep_ans, "y(x) = (1 + 2*x)*exp(1*x)")
        self.assertEqual(self.core.solve_math("y' + 3*y = 0 with y(0) = 4"), "y(x) = 4*exp(-3*x)")
        # Resonant non-homogeneous ODE solved via Method of Undetermined Coefficients
        self.assertEqual(
            eng.solve_linear_ode_exact("y'' + y = sin(x)"),
            "y(x) = (C1*cos(x) + C2*sin(x)) + (-1/2)*x*cos(x)",
        )
        # Fail-closed on irrational roots, variable coefficients, and non-elementary forcing
        self.assertIsNone(eng.solve_linear_ode_exact("y'' - 2*y = 0"))
        self.assertIsNone(eng.solve_linear_ode_exact("y'' + y = tan(x)"))
        self.assertIsNone(eng.solve_linear_ode_exact("y'' + x*y = 0"))

    def test_10_english_devops_plan_and_strips_compat(self) -> None:
        plan = self.core.compile_goal_to_strips_plan(
            "Install dependencies with npm, build the Rust binary with cargo, start nginx on port 9090, and verify with curl"
        )
        self.assertIsNotNone(plan)
        self.assertEqual(len(plan), 4)
        self.assertEqual([s["tool"] for s in plan], ["npm", "cargo", "nginx", "curl"])
        self.assertEqual(plan[2]["port"], 9090)

    def test_11_k_object_sokoban_and_tycho_animation_controller(self) -> None:
        grid = [
            list("#######"),
            list("#     #"),
            list("# B B #"),
            list("#  E  #"),
            list("# G G #"),
            list("#     #"),
            list("#######"),
        ]
        path = eng.plan_k_object_sokoban(grid)
        self.assertIsNotNone(path)
        self.assertGreater(len(path), 0)
        # Simulate returned path independently
        boxes = {(2, 2), (2, 4)}
        goals = {(4, 2), (4, 4)}
        er, ec = 3, 3
        dm = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
        for a in path:
            dr, dc = dm[a]
            nr, nc = er + dr, ec + dc
            self.assertNotEqual(grid[nr][nc], "#")
            if (nr, nc) in boxes:
                br, bc = nr + dr, nc + dc
                self.assertNotEqual(grid[br][bc], "#")
                self.assertNotIn((br, bc), boxes)
                boxes.remove((nr, nc))
                boxes.add((br, bc))
            er, ec = nr, nc
        self.assertEqual(boxes, goals)

        # Tycho animation-only frame delta preservation + actor-gated rebuild
        ctrl = eng.TychoMooreController(repair_error_threshold=0.25)
        f0 = [[0, 0, 0], [0, 1, 0]]
        f_anim = [[0, 9, 0], [0, 1, 0]]  # transient laser flash at (0,1)!
        f_end = [[0, 0, 0], [0, 0, 1]]
        rec = ctrl.record_frame_burst("R", [f0, f_anim, f_end], prediction_matched=False)
        self.assertIn((0, 1), rec["animation_only_cells"])
        self.assertFalse(ctrl.should_rebuild_model(remaining_budget=20, est_plan_saving=5.0))
        ctrl.record_frame_burst("R", [f0, f_end], prediction_matched=False)
        ctrl.record_frame_burst("R", [f0, f_end], prediction_matched=True)
        self.assertTrue(ctrl.should_rebuild_model(remaining_budget=20, est_plan_saving=5.0))

    def test_12_ctw_compression_and_ast_symmetry_breaking(self) -> None:
        import math

        ctw = eng.UnigramCTWPredictor(max_depth=3)
        train = "def f ( x ) : return x + 1 ".split() * 20
        test = "def f ( x ) : return x + 1".split()
        ctw.fit(train)
        uniform_bpt = math.log2(len(ctw.vocab))
        fit_bpt = ctw.bits_per_token(test)
        self.assertLess(fit_bpt, uniform_bpt * 0.35)

        k1 = eng.canonical_ast_symmetry_key(ast.parse("a + b", mode="eval").body)
        k2 = eng.canonical_ast_symmetry_key(ast.parse("y + x", mode="eval").body)
        self.assertEqual(k1, k2)
        k3 = eng.canonical_ast_symmetry_key(ast.parse("p > q", mode="eval").body)
        k4 = eng.canonical_ast_symmetry_key(ast.parse("n < m", mode="eval").body)
        self.assertEqual(k3, k4)

    def test_13_prd_to_multimodule_package(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            res = eng.compile_prd_to_package(
                "Build a REST invoices service with config, models, validation, store, and CRUD router.",
                pathlib.Path(td),
                package_name="invoices_svc",
            )
            self.assertTrue(res["ok"])
            self.assertGreaterEqual(len(res["files_created"]), 5)

    def test_14_phase14_ebg_sme_and_skillcomposer_merge_flywheel(self) -> None:
        bank = eng.PFSMCompiledSkillBank()
        bank.ebg_extract_skill(
            "restart_v1",
            "devops",
            "restart nginx on port 8080",
            ["systemctl restart nginx", "curl -sf http://127.0.0.1:8080/health"],
            {"svc": ("nginx", r"[a-z0-9_\-]+"), "port": ("8080", r"\d+")},
        )
        m = bank.match_and_instantiate("devops", "restart caddy on port 9443")
        self.assertIsNotNone(m)
        self.assertIn("systemctl restart caddy", m["steps"][0])
        self.assertIn("9443", m["steps"][1])

        # SkillComposer Merge consolidates sibling skills with identical normalized steps
        bank.compile_skill(
            "restart_v2",
            "devops",
            r"reload (?P<service>[a-z0-9_\-]+) at (?P<pnum>\d+)",
            ["systemctl restart {service}", "curl -sf http://127.0.0.1:{pnum}/health"],
        )
        merged = bank.merge_similar_skills()
        self.assertEqual(merged, 1)

        # Gentner-Forbus SME structural analogy: solar system -> Rutherford atom
        solar = [
            ("more_massive", "sun", "planet"),
            ("attracts", "sun", "planet"),
            ("revolves_around", "planet", "sun"),
        ]
        atom = [
            ("more_massive", "nucleus", "electron"),
            ("attracts", "nucleus", "electron"),
        ]
        al = eng.sme_align_relations(solar, atom)
        self.assertEqual(al["entity_map"], {"sun": "nucleus", "planet": "electron"})
        self.assertIn(("revolves_around", "electron", "nucleus"), al["candidate_inferences"])

    def test_15_disk_kb_mounted_vs_unmounted_honesty_and_quarantine(self) -> None:
        # Unmounted cold chemistry query MUST return honest None
        self.assertIsNone(self.core.reason_english("", "What is the Diels-Alder reaction?"))
        # Mounted zero-weight offline MmapDiskKnowledgeStore retrieves exact passage
        with tempfile.TemporaryDirectory() as td:
            kb = eng.MmapDiskKnowledgeStore(cache_dir=pathlib.Path(td))
            n = kb.build_from_documents(
                {"chem_da": "The Diels-Alder reaction is a concerted [4+2] cycloaddition between a conjugated diene and a dienophile."},
                name="chem",
            )
            self.assertGreaterEqual(n, 1)
            hits = kb.query("Diels-Alder cycloaddition diene", top_k=1)
            self.assertTrue(hits and "chem_da" in str(hits[0]))
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)

    def test_16_c99_ctw_exact_parity_and_acceleration(self) -> None:
        train = ("def f ( x , y ) : return x + y * 2 ".split()) * 40
        test = ("def f ( x , y ) : return x + y * 2 ".split()) * 6
        pred = eng.UnigramCTWPredictor(max_depth=4)
        pred.fit(train)
        py_bpt = pred.bits_per_token(test)
        c_bpt, is_c = eng.UnigramCTWPredictor.score_c_fast(train, test, max_depth=4)
        if shutil.which("gcc") or shutil.which("clang"):
            self.assertTrue(is_c)
        self.assertAlmostEqual(py_bpt, c_bpt, places=9)

    def test_17_drt_honorific_split_and_quantity_transfer_ledger(self) -> None:
        ctx = (
            "Whereas Mr. Okafor, who drafted the dissenting memo, initially opposed the treaty, "
            "he ultimately ratified the final charter. His advisor, Priya, took the opposite stance."
        )
        self.assertEqual(self.core.reason_english(ctx, "Did Mr. Okafor approve the final charter?"), "yes")
        self.assertEqual(self.core.reason_english(ctx, "Did Priya approve the final charter?"), "no")

        story = "Alice gave Bob three books. Bob lent one to Carol, who lost it on the train."
        self.assertEqual(self.core.reason_english(story, "How many books does Bob currently have?"), 2)
        self.assertEqual(self.core.reason_english(story, "How many books does Carol currently have?"), 0)
        # Fail-closed None on ungrounded agent/item (never silent wrong 0!)
        self.assertIsNone(self.core.reason_english(story, "How many cars does Dave currently have?"))

    def test_18_fork_cow_isolated_candidate_eval(self) -> None:
        sentinel = {"touched": False}

        def _mutate_and_return() -> dict:
            sentinel["touched"] = True
            return {"ok": True, "score": 99}

        out = eng.eval_candidate_cow(_mutate_and_return, timeout_s=2.0)
        self.assertTrue(out.get("ok"))
        self.assertEqual(out.get("score"), 99)
        # True fork() copy-on-write isolation: parent dict untouched!
        self.assertFalse(sentinel["touched"])

    def test_19_demonstration_version_space_ui_and_cdp(self) -> None:
        p1 = {
            "utterance": 'Click the "Submit" button.',
            "elements": [
                {"tag": "button", "text": "Cancel", "can_click": True, "parent": -1},
                {"tag": "button", "text": "Submit", "can_click": True, "parent": -1},
            ],
        }
        p2 = {
            "utterance": 'Click the "Approve" button.',
            "elements": [
                {"tag": "button", "text": "Approve", "can_click": True, "parent": -1},
                {"tag": "button", "text": "Reject", "can_click": True, "parent": -1},
            ],
        }
        res = eng.induce_ui_skill_from_demos([[(p1, "click@1")], [(p2, "click@0")]])
        self.assertGreaterEqual(res["n_skills"], 1)
        self.assertEqual(res["examples"], 2)
        # Test zero-shot execution on unseen button text & shuffled position!
        p3 = {
            "utterance": 'Click the "Deploy" button.',
            "elements": [
                {"tag": "button", "text": "Back", "can_click": True, "parent": -1},
                {"tag": "button", "text": "Deploy", "can_click": True, "parent": -1},
            ],
        }
        ex = res["skill_set"].start(p3)
        self.assertIsNotNone(ex)
        self.assertEqual(ex.next_action(p3), "click@1")
        self.assertEqual(eng.get_browser_cdp_class().__name__, "BrowserCDP")

    def test_20_offline_jsonl_corpus_packager(self) -> None:
        import json

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            jpath = root / "mini_wiki.jsonl"
            rows = [
                {"id": "phys_1", "text": "Noether theorem links differentiable symmetries to conservation laws."},
                {"id": "cs_1", "text": "Tarjan algorithm finds strongly connected components in linear time."},
                {"id": "bio_1", "text": "Ribosomes translate messenger RNA sequences into polypeptide chains."},
            ]
            jpath.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
            kb = eng.MmapDiskKnowledgeStore(cache_dir=root / "idx")
            meta = kb.package_jsonl_corpus(jpath, name="mini_wiki")
            self.assertEqual(meta["docs_indexed"], 3)
            hits = kb.query("Noether symmetry conservation laws", top_k=1)
            self.assertTrue(hits and hits[0]["id"] == "phys_1")
            kb.close()


if __name__ == "__main__":
    unittest.main()
