"""Phase 27-31 zero-weight synthesis, C99 kernels, NL grammar, multi-hunk SWE,
raw-RGB OPINE perception, disk KB, opt-in Super-Analysis CEGIS, RewardKit recipe,
and mandatory causal ON-vs-OFF ablation tests for every newly wired dormant organ.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canonical.runtime import unified_zero_weight_core_p56_v1 as ucore
from canonical.runtime import zero_weight_engines_v2 as eng
from canonical.runtime import zero_weight_primitives_v1 as zwp
from canonical.runtime import zero_weight_synthesis_v3 as v3


class TestPhase27To31ZeroWeight(unittest.TestCase):
    """End-to-end verification and causal ablations for Phases 27-31."""

    def test_01_c99_kernels_12_fm_index_and_13_slotted_hash(self) -> None:
        # C99 kernel #12: FM-index BWT + Occ + backward search
        text = b"the quick brown fox jumps over the lazy brown dog near brown oaks"
        fmi = v3.FMIndex(text)
        self.assertIsNotNone(fmi._lib)
        self.assertEqual(fmi.count(b"brown"), 3)
        self.assertEqual(sorted(fmi.locate(b"brown")), [10, 40, 55])
        self.assertEqual(fmi.count(b"nonexistent"), 0)

        # C99 kernel #13: Typed flexible-arity slotted e-graph alpha/Bag/Set hashing
        eg = v3.TypedSlottedEGraph()
        self.assertIsNotNone(eg._c_lib)
        e_bag1 = eg.add("Add", [-1, -2], port_kind=v3.PORT_BAG)
        e_bag2 = eg.add("Add", [-2, -1], port_kind=v3.PORT_BAG)
        self.assertEqual(e_bag1, e_bag2)
        e_set1 = eg.add("Union", [e_bag1, e_bag1], port_kind=v3.PORT_SET)
        e_set2 = eg.add("Union", [e_bag1], port_kind=v3.PORT_SET)
        self.assertEqual(e_set1, e_set2)
        # First-class variable slots: Sub($0, $1) ==alpha Sub($1, $0),
        # while distinct concrete e-classes in PORT_SEQ are NOT commutative!
        e_alpha1 = eg.add("Sub", [-1, -2], port_kind=v3.PORT_SEQ)
        e_alpha2 = eg.add("Sub", [-2, -1], port_kind=v3.PORT_SEQ)
        self.assertEqual(e_alpha1, e_alpha2)
        c1 = eg.add("One", ())
        c2 = eg.add("Two", ())
        self.assertNotEqual(
            eg.add("Sub", [c1, c2], port_kind=v3.PORT_SEQ),
            eg.add("Sub", [c2, c1], port_kind=v3.PORT_SEQ),
        )
        self.assertEqual(
            eg.add("Add", [c1, c2], port_kind=v3.PORT_BAG),
            eg.add("Add", [c2, c1], port_kind=v3.PORT_BAG),
        )
        hashes = eg.batch_c99_hashes([
            ("Add", v3.PORT_BAG, [c1, c2]),
            ("Add", v3.PORT_BAG, [c2, c1]),
            ("Sub", v3.PORT_SEQ, [c1, c2]),
            ("Sub", v3.PORT_SEQ, [c2, c1]),
        ])
        self.assertEqual(hashes[0], hashes[1])
        self.assertNotEqual(hashes[2], hashes[3])

    def test_02_elon_deletion_proofs_and_line_budget(self) -> None:
        # Finite catalogs & dead parser deleted; line budget <= 6400L (down from 7475L)
        self.assertFalse(hasattr(eng, "parse_english_with_ace_erg"))
        self.assertFalse(hasattr(eng, "_POLY_HO_OPS"))
        self.assertFalse(hasattr(eng, "emit_poly_ast"))
        self.assertFalse(hasattr(eng, "_STORE_CARRIERS"))
        v2_lines = len((ROOT / "canonical/runtime/zero_weight_engines_v2.py").read_text(encoding="utf-8").splitlines())
        self.assertLessEqual(v2_lines, 6400, f"zero_weight_engines_v2.py grew to {v2_lines}L (>6400L)")

    def test_03_flex_arity_slotted_estitch_heterogeneous_collapse(self) -> None:
        # 5-file 40-def heterogeneous AST corpus: causal ablation enable_flex_slots ON vs OFF
        files = [
            ROOT / "canonical/runtime/unified_zero_weight_core_p56_v1.py",
            ROOT / "canonical/runtime/zero_weight_primitives_v1.py",
            ROOT / "canonical/runtime/zero_weight_engines_v2.py",
            ROOT / "canonical/runtime/futamura_leapfrog_kernel_v1.py",
            ROOT / "canonical/tools/local_thermometer_v1.py",
        ]
        import ast
        terms = []
        for fp in files:
            if not fp.is_file():
                continue
            tree = ast.parse(fp.read_text(encoding="utf-8"))
            picked = 0
            for node in tree.body:
                if isinstance(node, ast.FunctionDef) and len(ast.dump(node)) >= 200:
                    terms.append(ucore.python_ast_to_term(node))
                    picked += 1
                    if picked >= 8:
                        break
        self.assertGreaterEqual(len(terms), 32)
        _, rep_off = ucore.estitch_compress_corpus(terms, max_macros=220, enable_flex_slots=False)
        comp_on, rep_on = ucore.estitch_compress_corpus(terms, max_macros=220, enable_flex_slots=True)
        # Strict lossless roundtrip on every single term
        macro_map = {m.name: m.pattern for m in rep_on.macros_learned}
        for orig, comp in zip(terms, comp_on):
            self.assertEqual(ucore.expand_term(comp, macro_map), orig)
        self.assertGreater(rep_on.true_ast_depth_k, rep_off.true_ast_depth_k + 0.35)
        self.assertGreaterEqual(rep_on.true_ast_depth_k, 3.0)

    def test_04_temporal_git_multihunk_and_crystallizer_ablation(self) -> None:
        corpus_p = ROOT / "canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl"
        rows = [json.loads(l) for l in corpus_p.read_text(encoding="utf-8").splitlines() if l.strip()]
        prod = sorted(
            [
                (str(r.get("date") or r.get("commit_date") or ""), r.get("diff") or r.get("patch") or "")
                for r in rows
                if (r.get("diff") or r.get("patch"))
                and zwp.classify_python_diff_edit_kind(r.get("diff") or r.get("patch") or "")["prod_files"] > 0
            ],
            key=lambda x: x[0],
        )
        split = int(len(prod) * 0.6)
        train = [d for _, d in prod[:split]]
        held = [d for _, d in prod[split:]]

        lrn_no_mh = zwp.TemporalGitOperatorLearner(use_discr_tree=True, use_multihunk=False, use_crystallizer=False)
        lrn_mh_nodt = zwp.TemporalGitOperatorLearner(use_discr_tree=False, use_multihunk=True, use_crystallizer=True, use_delta_ops=False)
        lrn_full = zwp.TemporalGitOperatorLearner(use_discr_tree=True, use_multihunk=True, use_crystallizer=True)
        for d in train:
            lrn_no_mh.observe_commit(d)
            lrn_mh_nodt.observe_commit(d)
            lrn_full.observe_commit(d)

        cold = sum(1 for d in held if lrn_full.is_reachable_cold(d))
        warm_no_mh = sum(1 for d in held if lrn_no_mh.is_reachable_warm(d, min_support=2))
        warm_nodt = sum(1 for d in held if lrn_mh_nodt.is_reachable_warm(d, min_support=2))
        warm_full = sum(1 for d in held if lrn_full.is_reachable_warm(d, min_support=2))

        self.assertGreater(warm_full, warm_no_mh + 10)
        self.assertGreater(warm_full, warm_nodt)
        self.assertGreater(warm_full, cold)
        self.assertGreaterEqual(warm_full / len(held), 0.55)

        # Causal ablation on `verified_skill_crystallizer_v1` sibling propagation
        target_files = {"mod_b.py": "cfg_b = os.environ['KEY_B']\n"}
        prop_on = lrn_full.propagate_multihunk_edit(
            "cfg_a = os.environ['KEY_A']\n",
            "cfg_a = os.environ.get('KEY_A', '')\n",
            target_files,
        )
        lrn_nocryst = zwp.TemporalGitOperatorLearner(use_multihunk=True, use_crystallizer=False)
        prop_off = lrn_nocryst.propagate_multihunk_edit(
            "cfg_a = os.environ['KEY_A']\n",
            "cfg_a = os.environ.get('KEY_A', '')\n",
            target_files,
        )
        self.assertEqual(prop_on.get("status"), "propagated")
        self.assertIn("mod_b.py", prop_on.get("patched_files", {}))
        self.assertIn("KEY_B", prop_on["patched_files"]["mod_b.py"])
        self.assertIn("os.environ.get", prop_on["patched_files"]["mod_b.py"])
        self.assertEqual(prop_off.get("edits", 0), 0)
        self.assertEqual(prop_off["patched_files"]["mod_b.py"], target_files["mod_b.py"])

    def test_05_core_ir_smyth_burst_and_multiway_vsa(self) -> None:
        # 12-op CORE_OPS dual Python / JS emission parity
        py_cands = v3.enumerate_core_ho_programs("op_fn", lang="py")
        js_cands = v3.enumerate_core_ho_programs("op_fn", lang="js")
        self.assertGreaterEqual(len(py_cands), 12)
        self.assertEqual(len(py_cands), len(js_cands))

        # Burst angelic recursive synthesis in BOTH Python and JavaScript
        r_fact = v3.synthesize_bidirectional_holes(
            "fact", "n", [(0, 1), (1, 1), (2, 2), (3, 6), (4, 24)], lang="py"
        )
        self.assertIsNotNone(r_fact)
        ns: dict = {}
        exec(compile(r_fact["code"], "<fact>", "exec"), ns, ns)
        self.assertEqual(ns["fact"](6), 720)

        r_dbl_js = v3.synthesize_bidirectional_holes(
            "dbl", "xs", [([], []), ([3], [6]), ([2, 3], [4, 6]), ([1, 2, 3], [2, 4, 6])], lang="js"
        )
        self.assertIsNotNone(r_dbl_js)
        self.assertIn("function dbl", r_dbl_js["code"])

        # OOPSLA'25 simultaneous multi-way VSA intersection matches pairwise with fewer calls
        def _mk(vals):
            return v3.VSAJoin(
                "pair",
                (
                    v3.VSAUnion(tuple(v3.VSALeaf(frozenset((str(x),))) for x in vals)),
                    v3.VSAUnion(tuple(v3.VSALeaf(frozenset((str(x * 10),))) for x in vals)),
                ),
            )

        vsas = [_mk(range(i, i + 12)) for i in range(6)]
        sm, sp = {}, {}
        im = v3.intersect_vsa_multiway(vsas, stats=sm)
        ip = v3.intersect_vsa_pairwise(vsas, stats=sp)
        self.assertEqual(v3.vsa_size(im), v3.vsa_size(ip))
        self.assertEqual(v3.vsa_size(im), 49)
        self.assertLess(sm["calls"], sp["calls"])

    def test_06_weak_spec_dead_dict_value_soundness_guard(self) -> None:
        # 1-example DAG adjacency list must NOT return degenerate Object.keys / dict.keys!
        r_js = eng.synthesize_js_higher_order(
            "topoOrder",
            ["JSON.stringify(topoOrder({a:['b','c'], b:['d'], c:['d'], d:[]})) === JSON.stringify(['a','b','c','d'])"],
        )
        self.assertIsNone(r_js)

        r_py = eng.synthesize_recursive_catamorphism(
            "topo_order",
            ["graph"],
            [(({"a": ["b", "c"], "b": ["d"], "c": ["d"], "d": []},), ["a", "b", "c", "d"])],
        )
        self.assertIsNone(r_py)

        # Genuine key-extraction function with explicit name still works cleanly
        r_keys = eng.synthesize_recursive_catamorphism(
            "all_keys",
            ["d"],
            [(({"a": [1, 2], "b": [3]},), ["a", "b"])],
        )
        self.assertIsNotNone(r_keys)

    def test_07_nl_clause_splitting_passive_temporal_anaphora(self) -> None:
        # Comma-coordinated VP clause splitting
        q1 = eng.track_quantity_transfers(
            "Nora had 14 stamps, bought 9 more, gave 5 to Omar.",
            "How many stamps does Nora have now?",
        )
        self.assertEqual(q1, 18)

        # Passive voice transfer + pronominal salience anaphora
        q2 = eng.track_quantity_transfers(
            "Elena had 20 coins. 7 coins were given to Marco by Elena. She bought 4 more.",
            "How many coins does Elena have?",
        )
        self.assertEqual(q2, 17)

        # Passive-by-agent normalization in DRT concessive discourse
        d1 = eng.drt_reason_concessive_prose(
            "The deployment was approved by Sam. Later, the deployment was rejected by Priya.",
            "Was the deployment approved?",
        )
        d2 = eng.drt_reason_concessive_prose(
            "The deployment was approved by Sam. Later, the deployment was rejected by Priya.",
            "Did Priya approve the deployment?",
        )
        self.assertEqual(d1, "no")
        self.assertEqual(d2, "no")

    def test_08_disk_kb_hdt_ncd_jit_and_hle_ablations(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            hp = pathlib.Path(td) / "facts.hdt"
            shard = v3.HDTTripleShard([
                ("Noether", "proved", "symmetry_conservation_theorem"),
                ("Noether", "worked_at", "Gottingen"),
                ("Gottingen", "in_country", "Germany"),
            ])
            shard.save(hp)
            loaded = v3.HDTTripleShard.load(hp)
            self.assertEqual(loaded.two_hop("Noether", "worked_at", "in_country"), [("Noether", "Gottingen", "Germany")])

            docs = [
                "Emmy Noether proved the symmetry conservation theorem connecting symmetries to laws.",
                "Sourdough bread fermentation requires flour, water, salt, and wild yeast.",
            ]
            # Causal ablation: ON returns hits; all-OFF returns 0 hits
            kr_on = v3.UnifiedDiskKnowledgeResolver(
                corpus_docs=docs,
                hdt_shard=loaded,
                hle_fetch_text=lambda url, **kw: "Noether theorem holds for differentiable actions.",
            )
            kr_off = v3.UnifiedDiskKnowledgeResolver(
                corpus_docs=docs,
                hdt_shard=loaded,
                use_fm_index=False,
                use_hdt=False,
                use_ncd=False,
                use_jit_credit=False,
                use_hle_research=False,
            )
            res_on = kr_on.resolve("Noether")
            res_off = kr_off.resolve("Noether")
            self.assertGreater(len(res_on["hits"]), 0)
            self.assertEqual(len(res_off["hits"]), 0)

            # NCD reranker ranks semantically overlapping document first
            ranked = v3.ncd_rerank(
                "symmetry conservation theorem differentiable action",
                [docs[1], docs[0]],
            )
            self.assertEqual(ranked[0][0], 1)

    def test_09_attt_novelty_gate_and_terminal_organs_ablation(self) -> None:
        gate = v3.aTTTNoveltyGate(n=3, alpha=1.0, min_novelty=0.4)
        w1 = gate.score_and_update("grep -rn ERROR /var/log/app")
        w2 = gate.score_and_update("grep -rn ERROR /var/log/app")
        w3 = gate.score_and_update("grep -rn ERROR /var/log/app")
        w_new = gate.score_and_update("sqlite3 metrics.db select count")
        self.assertGreater(w1["weight"], w2["weight"])
        self.assertGreater(w2["weight"], w3["weight"])
        self.assertFalse(w3["admit"])
        self.assertTrue(w_new["admit"])

        # Dormant organ: instant_learning_in_a_new_environment_v1 ON vs OFF
        with tempfile.TemporaryDirectory() as td:
            r_on = v3.instant_adapt_environment("filesystem", pathlib.Path(td), use_instant_env=True)
            r_off = v3.instant_adapt_environment("filesystem", pathlib.Path(td), use_instant_env=False)
            self.assertTrue(r_on["adapted"])
            self.assertGreater(r_on["solved"], r_off["solved"])
            self.assertFalse(r_off["adapted"])

        # Dormant organ: differential_state_tomography_v1 ON vs OFF
        specs = [
            {"skill_id": "fetch", "input_type": "url", "output_type": "html", "preconditions": ("net",), "adds_facts": ("got_html",)},
            {"skill_id": "parse", "input_type": "html", "output_type": "json", "preconditions": ("got_html",), "adds_facts": ("parsed",)},
        ]
        t_on = v3.discover_and_compose_app_skills(
            specs, start_type="url", goal_type="json", initial_facts=["net"], required_goal_facts=["parsed"], use_tomography=True
        )
        t_off = v3.discover_and_compose_app_skills(
            specs, start_type="url", goal_type="json", initial_facts=["net"], required_goal_facts=["parsed"], use_tomography=False
        )
        self.assertTrue(t_on["found"])
        self.assertFalse(t_off["found"])

    def test_10_cua_vision_and_raw_rgb_opine_without_is_goal_oracle(self) -> None:
        # Dormant organ: unified_computer_use_agent_v1 ON vs OFF
        dom = [
            {"id": "btn_save", "role": "button", "name": "Export PDF", "bbox": [10, 20, 90, 40]},
            {"id": "btn_cancel", "role": "button", "name": "Cancel", "bbox": [110, 20, 180, 40]},
        ]
        c_on = v3.ground_desktop_with_cua(dom, "click Export PDF", use_cua_organ=True)
        c_off = v3.ground_desktop_with_cua(dom, "click Export PDF", use_cua_organ=False)
        self.assertEqual(c_on["status"], "grounded")
        self.assertEqual(c_on["result"]["action"]["selector"], "btn_save")
        self.assertEqual(c_off["status"], "abstained_organ_disabled")

        # Raw RGB OPINEWorldLearner (NO offline is_goal oracle; discovers goal strictly from pixel/reward feedback)
        pal = {".": (0, 0, 0), "#": (96, 96, 96), "P": (0, 200, 248), "G": (0, 248, 0)}
        maze = [list("#####"), list("#P..#"), list("#.#.#"), list("#..G#"), list("#####")]
        pos = [1, 1]

        def _render():
            g = [r[:] for r in maze]
            g[1][1] = "."
            g[pos[0]][pos[1]] = "P"
            return [[pal[c] for c in r] for r in g]

        def _reset():
            pos[0], pos[1] = 1, 1
            return _render()

        def _step(act: str):
            dr, dc = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}[act]
            nr, nc = pos[0] + dr, pos[1] + dc
            if maze[nr][nc] != "#":
                pos[0], pos[1] = nr, nc
            done = pos[0] == 3 and pos[1] == 3
            return _render(), (1.0 if done else 0.0), done

        op = zwp.OPINEWorldLearner()
        ep = op.solve_rgb_episode(_reset, _step, max_steps=40, quantize_shift=3)
        self.assertTrue(ep.get("solved"))
        self.assertLessEqual(ep.get("steps", 999), 40)

    def test_11_swe_dormant_organs_causal_ablations(self) -> None:
        # 1. first_principles_mental_cegis_v1
        m_on = v3.analyze_causal_dataflow_ir("a + b", "b + a", use_mental_cegis=True)
        m_off = v3.analyze_causal_dataflow_ir("a + b", "b + a", use_mental_cegis=False)
        self.assertTrue(m_on.get("equivalent"))
        self.assertEqual(m_off["status"], "abstained_organ_disabled")

        # 2. closed_loop_trace_abduction_repair_v1
        a_on = v3.abduce_and_falsify_repair("def inc(x):\n    return x - 1\n", "inc", "assert inc(2) == 3\n", use_trace_abduction=True)
        a_off = v3.abduce_and_falsify_repair("def inc(x):\n    return x - 1\n", "inc", "assert inc(2) == 3\n", use_trace_abduction=False)
        self.assertEqual(a_on["status"], "abduced")
        self.assertEqual(a_off["proposals"], [])

        # 3. code_multilanguage_tree_sitter_v1
        target = ROOT / "canonical/runtime/zero_weight_synthesis_v3.py"
        ts_on = v3.parse_multilang_structure(target, root=ROOT, use_tree_sitter=True)
        ts_off = v3.parse_multilang_structure(target, root=ROOT, use_tree_sitter=False)
        self.assertEqual(ts_on["status"], "parsed")
        self.assertEqual(ts_off["status"], "abstained_organ_disabled")

        # 4. multilang_causal_swe_engine_v1
        with tempfile.TemporaryDirectory() as td:
            jp = pathlib.Path(td)
            (jp / "package.json").write_text('{"name":"t","scripts":{"test":"node test.js"}}', encoding="utf-8")
            (jp / "math.js").write_text("function add(a, b) { return a - b; }\nmodule.exports = { add };\n", encoding="utf-8")
            (jp / "test.js").write_text(
                "const assert = require('assert'); const { add } = require('./math'); assert.strictEqual(add(2, 3), 5);\n",
                encoding="utf-8",
            )
            ml_on = v3.solve_multilang_repo_organ(jp, use_multilang_organ=True)
            ml_off = v3.solve_multilang_repo_organ(jp, use_multilang_organ=False)
            self.assertEqual(ml_on.get("language"), "js_ts")
            self.assertEqual(ml_off["status"], "abstained_organ_disabled")

    def test_12_opt_in_super_analysis_cegis_and_cli_dispatch(self) -> None:
        # Strict default mode='zero-weight' NEVER calls propose_fn
        cg_zw = v3.SuperAnalysisCEGIS(mode="zero-weight", propose_fn=lambda _m, k=4: ["def f(x):\n    return x + 1\n"])
        r_zw = cg_zw.solve("def f(x):\n    return x - 1\n", lambda s: "x + 1" in s, soundness_fns=[lambda _s: True, lambda _s: True])
        self.assertFalse(r_zw.get("resolved", False))
        self.assertEqual(cg_zw.external_queries, 0)

        # Opt-in mode='super-analysis-cegis' verifies & crystallizes to Rung-0 (0 queries on sibling!)
        cg_opt = v3.SuperAnalysisCEGIS(mode="super-analysis-cegis", propose_fn=lambda _m, k=4: ["def f(x):\n    return x + 1\n"])
        r1 = cg_opt.solve(
            "def f(x):\n    return x - 1\n",
            lambda s: "x + 1" in s,
            soundness_fns=[lambda s: "def " in s, lambda s: "return" in s],
        )
        self.assertTrue(r1["resolved"])
        self.assertEqual(cg_opt.external_queries, 1)
        r2 = cg_opt.solve(
            "def g(y):\n    return y - 1\n",
            lambda s: "y + 1" in s,
            soundness_fns=[lambda s: "def " in s, lambda s: "return" in s],
        )
        self.assertTrue(r2["resolved"])
        self.assertEqual(r2["source"], "rung0_crystallized_zero_weight")
        self.assertEqual(cg_opt.external_queries, 1)
        self.assertEqual(cg_opt.rung0_hits, 1)

        # CLI harness dispatch keeps zero-weight default and supports --mode super-analysis-cegis
        with tempfile.TemporaryDirectory() as td:
            tj = pathlib.Path(td) / "task.json"
            tj.write_text(json.dumps({
                "source": "def compute(x):\n    return x * 999\n",
                "test_cases": ["assert compute(3) == 13"],
                "cegis_candidates": ["def compute(x):\n    return x * 4 + 1\n"],
            }), encoding="utf-8")
            p_zw = subprocess.run(
                [sys.executable, "-B", "-m", "canonical.runtime.unified_zero_weight_core_p56_v1", "harness", "--suite", "swe", "--task-json", str(tj)],
                cwd=str(ROOT), capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_zw.returncode, 0)
            out_zw = json.loads(p_zw.stdout)
            self.assertEqual(out_zw["mode"], "zero-weight")
            self.assertNotEqual(out_zw["status"], "repaired")

            p_cg = subprocess.run(
                [sys.executable, "-B", "-m", "canonical.runtime.unified_zero_weight_core_p56_v1", "harness", "--suite", "swe", "--task-json", str(tj), "--mode", "super-analysis-cegis"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(p_cg.returncode, 0)
            out_cg = json.loads(p_cg.stdout)
            self.assertEqual(out_cg["mode"], "super-analysis-cegis")
            self.assertIn("cegis", out_cg)

    def test_13_rewardkit_external_recipe_honest_dry_run(self) -> None:
        for suite in ("swebench_pro", "terminal_bench_4_1", "osworld_2_0", "arc_agi_3", "hle"):
            p = subprocess.run(
                [
                    sys.executable, "-B",
                    "canonical/eval/harbor/rewardkit_external_recipe_v1.py",
                    "--suite", suite,
                    "--task-json", "/tmp/example_task.json",
                    "--dry-run",
                ],
                cwd=str(ROOT), capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            spec = json.loads(p.stdout)
            self.assertEqual(spec["mode"], "zero-weight")
            self.assertEqual(spec["default_weights"], 0)
            self.assertFalse(spec["measured"])
            self.assertFalse(spec["truth"]["achieved"])

    def test_14_quarantine_module_never_loaded(self) -> None:
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)

    def test_15_nl_temporal_reordering_outflow_and_centering_continue(self) -> None:
        # Leading Before-gerund + recipient-less outflow ('selling') + passive recipient CONTINUE
        self.assertEqual(
            eng.track_quantity_transfers(
                "Before selling 6 tickets, Mei had 25 tickets. 8 tickets were given to Mei by Ken. She lost 3.",
                "How many tickets does Mei have?",
            ),
            24,
        )
        # Trailing before-gerund + recipient-less 'donating'
        self.assertEqual(
            eng.track_quantity_transfers(
                "Leo owned 19 coins before donating 5 coins. He found 2 more.",
                "How many coins does Leo have?",
            ),
            16,
        )
        # Leading finite Before-clause with cataphoric pronoun resolution
        self.assertEqual(
            eng.track_quantity_transfers(
                "Before Omar spent 4 tokens, he started with 18 tokens.",
                "How many tokens does Omar have?",
            ),
            14,
        )
        # Reversed passive 'by X to Y' + passive recipient CONTINUE
        self.assertEqual(
            eng.track_quantity_transfers(
                "Priya had 10 apples. 6 apples were given by Sam to Priya. She ate 2.",
                "How many apples does Priya have?",
            ),
            14,
        )
        # Leading After-gerund + recipient-less 'returning'
        self.assertEqual(
            eng.track_quantity_transfers(
                "After buying 7 markers, Sara returned 2 markers. Before that, wait: no.",
                "How many markers does Sara have?",
            ),
            5,
        )

    def test_16_js_version_space_ambiguity_and_arity_ablation(self) -> None:
        if not shutil.which("node"):
            self.skipTest("node binary unavailable")
        # Underspecified 1-arg array identity: uniq/compact/flatten/deep_clone diverge on probes -> None when ON
        amb_on = eng.synthesize_js_higher_order(
            "mysteryArr",
            ["JSON.stringify(mysteryArr([1, 2, 3])) === JSON.stringify([1, 2, 3])"],
            reject_ambiguous_vs=True,
        )
        amb_off = eng.synthesize_js_higher_order(
            "mysteryArr",
            ["JSON.stringify(mysteryArr([1, 2, 3])) === JSON.stringify([1, 2, 3])"],
            reject_ambiguous_vs=False,
        )
        self.assertIsNone(amb_on)
        self.assertIsNotNone(amb_off)
        # Arity check prevents 2-arg slice:take_r from matching 1-arg mysteryArr([1,2,3])
        self.assertNotIn("slice:", amb_off["engine"])

        # Disjoint-key object merge: left vs right vs add all agree on {a:1},{b:2} -> None when ON
        mrg_on = eng.synthesize_js_higher_order(
            "mrg",
            ["JSON.stringify(mrg({a:1}, {b:2})) === JSON.stringify({a:1, b:2})"],
            reject_ambiguous_vs=True,
        )
        mrg_off = eng.synthesize_js_higher_order(
            "mrg",
            ["JSON.stringify(mrg({a:1}, {b:2})) === JSON.stringify({a:1, b:2})"],
            reject_ambiguous_vs=False,
        )
        self.assertIsNone(mrg_on)
        self.assertIsNotNone(mrg_off)

        # Uniquely determined single-assertion specs STILL synthesize cleanly with guard ON
        for nm, expr in (
            ("bucketBy", "JSON.stringify(bucketBy([1.1,1.9,2.3], Math.floor)) === JSON.stringify({1:[1.1,1.9],2:[2.3]})"),
            ("tallyBy", "JSON.stringify(tallyBy(['a','bb','c'], s => s.length)) === JSON.stringify({1:2,2:1})"),
            ("splitBy", "JSON.stringify(splitBy([1,2,3,4], x => x % 2 === 0)) === JSON.stringify([[2,4],[1,3]])"),
            ("mergeConcat", "JSON.stringify(mergeConcat({a:[1], b:{k:1}}, {a:[2,3], b:{m:2}})) === JSON.stringify({a:[1,2,3], b:{k:1, m:2}})"),
            ("mapLeaves", "JSON.stringify(mapLeaves({a:1, b:[2, {c:3}]}, x => x * 10)) === JSON.stringify({a:10, b:[20, {c:30}]})"),
        ):
            hit = eng.synthesize_js_higher_order(nm, [expr], reject_ambiguous_vs=True)
            self.assertIsNotNone(hit, f"expected unique JS synthesis hit for {nm}")

    def test_17_smyth_live_bidirectional_map_filter_fold_dual_py_js(self) -> None:
        node = shutil.which("node")
        cases = (
            ("scaleAdd", [([1, 2, 3], [3, 5, 7]), ([0, 4], [1, 9])], [5, -1], [11, -1]),
            ("onlyEven", [([1, 2, 3, 4, 5, 6], [2, 4, 6]), ([7, 8, 9], [8])], [10, 11, 12], [10, 12]),
            ("keepGt3", [([1, 4, 2, 5, 3], [4, 5]), ([6, 0], [6])], [3, 4, 9, -2], [4, 9]),
            ("sumPos", [([-1, 2, -3, 4], 6), ([5, -2, 1], 6), ([], 0)], [-5, 7, 3, -1], 10),
            ("sumSq", [([1, 2, 3], 14), ([2, 4], 20)], [3, 4], 25),
            ("countOdd", [([1, 2, 3, 4, 5], 3), ([2, 4, 6], 0)], [1, 3, 8, 9], 3),
        )
        for nm, exs, held_in, held_out in cases:
            rp = v3.synthesize_bidirectional_holes(nm, "xs", exs, lang="py")
            self.assertIsNotNone(rp, nm)
            ns: dict = {}
            exec(rp["code"], ns)
            self.assertEqual(ns[nm](list(held_in)), held_out, f"py held-out mismatch on {nm}")
            if node:
                rj = v3.synthesize_bidirectional_holes(nm, "xs", exs, lang="js")
                self.assertIsNotNone(rj, nm)
                proc = subprocess.run(
                    [node, "-e", f"{rj['code']}\nconst assert=require('assert'); assert.deepStrictEqual({nm}({json.dumps(held_in)}), {json.dumps(held_out)});"],
                    capture_output=True, text=True, timeout=10,
                )
                self.assertEqual(proc.returncode, 0, f"js held-out failed on {nm}: {proc.stderr}")

    def test_18_emit_core_expr_js_arithmetic_ops(self) -> None:
        ir_div = ("Bin", "//", ("Const", 7), ("Const", 2))
        ir_max = ("Bin", "max", ("Const", 4), ("Const", 9))
        ir_min = ("Bin", "min", ("Const", 4), ("Const", 9))
        ir_pow = ("Bin", "**", ("Const", 2), ("Const", 5))
        js_div = v3.emit_core_expr(ir_div, lang="js")
        self.assertNotIn("//", js_div)
        self.assertIn("Math.trunc", js_div)
        self.assertIn("Math.max", v3.emit_core_expr(ir_max, lang="js"))
        self.assertIn("Math.min", v3.emit_core_expr(ir_min, lang="js"))
        self.assertIn("Math.pow", v3.emit_core_expr(ir_pow, lang="js"))
        node = shutil.which("node")
        if node:
            js_prog = (
                f"const a = require('assert');"
                f"a.strictEqual({js_div}, 3);"
                f"a.strictEqual({v3.emit_core_expr(ir_max, lang='js')}, 9);"
                f"a.strictEqual({v3.emit_core_expr(ir_min, lang='js')}, 4);"
                f"a.strictEqual({v3.emit_core_expr(ir_pow, lang='js')}, 32);"
            )
            p = subprocess.run([node, "-e", js_prog], capture_output=True, text=True, timeout=10)
            self.assertEqual(p.returncode, 0, p.stderr)

    def test_19_dense_wall_dominated_raw_rgb_opine_recalibration(self) -> None:
        pal = {".": (12, 12, 12), "#": (200, 120, 40), "P": (0, 220, 255), "G": (40, 255, 80)}
        # 15 interior walls '#' vs 6 interior floor '.' (>70% interior walls -> naive mode selects wall!)
        dense = [
            list("#######"),
            list("#P..###"),
            list("###.###"),
            list("###.###"),
            list("###..G#"),
            list("#######"),
        ]
        # Test starting both from top-left (first move R/D) and bottom-right (first move L/U swap symmetry)
        for start, goal in (((1, 1), (4, 5)), ((4, 4), (1, 1))):
            pos = [start[0], start[1]]

            def _ren(_s=start, _g=goal, _p=pos):
                g = [r[:] for r in dense]
                g[1][1] = "."
                g[4][5] = "."
                g[_g[0]][_g[1]] = "G"
                g[_p[0]][_p[1]] = "P"
                return [[pal[c] for c in r] for r in g]

            def _rst(_s=start, _p=pos):
                _p[0], _p[1] = _s[0], _s[1]
                return _ren()

            def _stp(a: str, _g=goal, _p=pos):
                dr, dc = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}[a]
                nr, nc = _p[0] + dr, _p[1] + dc
                if dense[nr][nc] != "#":
                    _p[0], _p[1] = nr, nc
                done = (_p[0] == _g[0] and _p[1] == _g[1])
                return _ren(), (1.0 if done else 0.0), done

            op = zwp.OPINEWorldLearner()
            ep = op.solve_rgb_episode(_rst, _stp, max_steps=60, quantize_shift=3)
            self.assertTrue(ep.get("solved"), f"failed wall-dominated RGB maze start={start} goal={goal}: {ep}")
            self.assertEqual(ep.get("prediction_errors"), 0)

    def test_20_recursive_catamorphism_wires_smyth_fallback(self) -> None:
        # Non-inductive sum-of-squares list problem falls through to Smyth live bidirectional fold
        res = eng.synthesize_recursive_catamorphism(
            "sum_sq_p32",
            ["xs"],
            [(([1, 2, 3],), 14), (([2, 4],), 20), (([0, 5],), 25)],
        )
        self.assertIsNotNone(res)
        ns: dict = {}
        exec(res["code"], ns)
        self.assertEqual(ns["sum_sq_p32"]([3, 4]), 25)
        self.assertEqual(ns["sum_sq_p32"]([]), 0)


if __name__ == "__main__":
    unittest.main()
