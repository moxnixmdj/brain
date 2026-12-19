"""Iteration-7 (Plan B) UCB-OSV Unified Closed-Loop Verification Tests (`0` neural weights)."""

from __future__ import annotations

import unittest

from canonical.runtime.osworld_v21_zero_model_policy_v1 import encode_rgb_to_png
from canonical.runtime.ucb_osv_unified_loop_v1 import OnlineWorldEmulator, get_ucb_osv_loop


class TestUCBOSVIteration7(unittest.TestCase):
    def test_organ_inventory_60_of_60(self) -> None:
        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 60)
        self.assertEqual(inv["weights"], 0)

    def test_multifile_repo_operand_mining_swe_repair(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": 'def compute_total(items):\n    return sum(x["price"] for x in items)\n',
                "repo_files": {
                    "pricing.py": 'def compute_total(items):\n    return sum(x["price"] for x in items)\n',
                    "discount.py": "def apply_discount(total, pct):\n    return total * (1 - pct)\n",
                },
                "tests": (
                    "from pricing import compute_total\n"
                    "from discount import apply_discount\n"
                    'assert apply_discount(compute_total([{"price": 100, "tax": 0.1}]), 0.2) == 88.0\n'
                ),
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertIn("repo_operand_mine", str(res.get("repair_mode")))
        self.assertEqual(res["weights"], 0)

    def test_bare_c_conditional_clamp_synthesis(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "int clamp_pos(int x) { return x; }",
                "tests": "assert(clamp_pos(-5) == 0); assert(clamp_pos(4) == 4);",
                "language": "c",
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertEqual(res.get("language"), "c")
        self.assertEqual(res["weights"], 0)

    def test_prose_to_kb_formula_cas_and_open_science_hle(self) -> None:
        loop = get_ucb_osv_loop()
        m_res = loop.run_unified_task(
            "math",
            {"prompt": "If a heat engine operates between 600 K and 300 K, what is its Carnot efficiency?"},
        )
        self.assertTrue(m_res["solved"])
        self.assertEqual(m_res["value"], 0.5)
        self.assertEqual(m_res["weights"], 0)

        h_res = loop.run_unified_task(
            "hle",
            {"query": "What is the pKa of acetic acid at 25 degrees Celsius?"},
        )
        self.assertIsNotNone(h_res.get("math_solution"))
        self.assertEqual(h_res["math_solution"]["value"], 4.76)

    def test_composable_multistage_posix_pipeline_cli(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "cli",
            {
                "intent_text": "find all .py files in canonical/tests/fixtures/retained_repair_projects_v1 and count them",
                "argv": [],
            },
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["returncode"], 0)
        self.assertEqual(res["argv"][0], "sh")
        self.assertEqual(res["stdout"].strip(), "4")

    def test_pil_free_raw_png_visual_region_grounding(self) -> None:
        img = [[(240, 240, 240) for _ in range(120)] for _ in range(80)]
        for y in range(25, 45):
            for x in range(30, 90):
                img[y][x] = (30, 100, 220)
        png_bytes = encode_rgb_to_png(img)
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "gui",
            {"goal": "Click the blue button", "a11y_tree": None, "screenshot_png": png_bytes},
        )
        self.assertEqual(res["channel"], "VISUAL_REGION_GROUNDING")
        self.assertEqual(res["actions"][0]["type"], "CLICK")
        self.assertEqual(res["actions"][0]["x"], 60)
        self.assertEqual(res["actions"][0]["y"], 34)
        self.assertEqual(res["weights"], 0)

    def test_arc3_key_door_state_gated_emulator(self) -> None:
        emu = OnlineWorldEmulator()
        emu.observe([[0, 2, 5]], "right", [[0, 2, 5]])
        emu.observe([[0, 2, 4, 5]], "right", [[0, 0, 2, 5]])
        emu.observe([[0, 0, 2, 5]], "right", [[0, 0, 0, 2]])
        self.assertEqual(emu.gated_unlocks, {5: {4}})
        self.assertEqual(emu.collectible_colors, {4})

        fresh = OnlineWorldEmulator()
        fresh.avatar_color = emu.avatar_color
        fresh.action_deltas = dict(emu.action_deltas)
        fresh.solid_colors = set(emu.solid_colors)
        fresh.collectible_colors = set(emu.collectible_colors)
        fresh.gated_unlocks = {k: set(v) for k, v in emu.gated_unlocks.items()}
        self.assertFalse(fresh.plan_rollout([[0, 2, 5]], target_color=5)["planned"])
        plan = fresh.plan_rollout([[0, 2, 4, 5]], target_color=5)
        self.assertTrue(plan["planned"])
        self.assertEqual(plan["actions"], ["right", "right"])

    def test_iteration23_7_goldmine_organs_and_rattle_cache(self) -> None:
        import tempfile
        from pathlib import Path

        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 301)

        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "app.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
            r_au = loop.run_unified_task("autonomous_goal", {"goal": "how many functions are in app.py", "root": td})
            self.assertEqual(r_au["route"], "inspect")
            self.assertIn("functions", r_au["goal_tokens"])

        r_as = loop.run_unified_task(
            "answer_shape",
            {
                "goal": "list the functions in app.py",
                "result": {"execution": [{"capability_id": "ast", "result": {"functions": ["f1", "f2"]}}]},
            },
        )
        self.assertEqual(r_as["shape"]["noun"], "function")
        self.assertEqual(r_as["result"]["answer"]["value"], ["f1", "f2"])

        r_ek = loop.run_unified_task(
            "edit_kind",
            {
                "before": "def f(x):\n    return x\n",
                "after": "def f(x):\n    if x is None:\n        return 0\n    return x\n",
                "target": "def g(y):\n    return y\n",
            },
        )
        self.assertGreater(r_ek["learned_operators"], 0)
        self.assertTrue(r_ek["proposals"])

        r_fc = loop.run_unified_task("fast_cascade", {})
        self.assertEqual(r_fc["rung_name"], "FAIL_CLOSED_ABSTAIN")

        r_vg = loop.run_unified_task("vocabulary_growth", {"record": {}, "states": {}})
        self.assertEqual(r_vg["diagnosis"]["outcome"], "BEYOND_THIS_OBSERVABLE")

        r_cv = loop.run_unified_task("compose_verify", {"steps": [], "intended_goal": []})
        self.assertEqual(r_cv["sense"]["status"], "REFUSED__COMPOSITION_FAILED")

        r_dc = loop.run_unified_task("domain_cert", {"source_text": "hello", "predicate_id": "p"})
        self.assertEqual(r_dc["status"], "FAIL_CLOSED")

        r_se = loop.run_unified_task(
            "skill_evolve",
            {
                "name": "rattle_test_skill",
                "code": "def f(): return 1",
                "solver_options": "z3:timeout=5",
                "lemma_digest": "lem123",
                "rlimit": 50000,
            },
        )
        self.assertIn(":50000:", r_se["skill"]["multi_key"])

    def test_iteration24_slotted_egraph_swerl_arc2_and_rattle_invalidation(self) -> None:
        from canonical.runtime._zw_arc_relational_v1 import induce_object_conditional_and_band_generator
        from canonical.swe_kernel.slotted_versioned_egraph_v1 import SlottedVersionedEGraph, SWERLSelfPlayMiner

        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 309)

        # 1. Slotted + Versioned E-Graph: alpha + commutative equivalence & multi-hunk morphism
        eg = SlottedVersionedEGraph()
        id_ab, _, _ = eg.intern_ast(__import__("ast").parse("x + y", mode="eval").body)
        id_cd, _, _ = eg.intern_ast(__import__("ast").parse("b + a", mode="eval").body)
        self.assertEqual(id_ab, id_cd)
        v1 = eg.branch_version(0)
        eg.union(v1, id_ab, 999)
        self.assertEqual(eg.find(v1, id_ab), eg.find(v1, 999))
        self.assertNotEqual(eg.find(0, id_ab), eg.find(0, 999))

        learned = eg.learn_pair(
            "def f(a, b):\n    return a <= b\n",
            "def f(a, b):\n    return a < b\n",
        )
        self.assertGreater(learned, 0)
        props = eg.propose_multi_hunk_rewrites(
            "def g(p, q, r):\n    x = p <= q\n    y = q <= r\n    return x and y\n"
        )
        self.assertTrue(any("slotted_multi:" in desc and "p < q" in src and "q < r" in src for src, desc, _ in props))

        # 2. SWE-RL zero-weight self-play bug-injector/solver
        _, sp_pairs = SWERLSelfPlayMiner.inject_and_mine(
            ["def safe_get(d, k):\n    v = d.get(k, 0)\n    if v is not None:\n        return v\n    return 0\n"]
        )
        self.assertGreater(len(sp_pairs), 0)

        # 3. ARC-AGI-2 Object-Conditional Local Edit + 2D Periodic Band Completion
        # Task A: recolor only the largest component to color 7
        t_in1 = ((1, 1, 0, 2), (1, 1, 0, 0), (0, 0, 0, 3))
        t_out1 = ((7, 7, 0, 2), (7, 7, 0, 0), (0, 0, 0, 3))
        t_in2 = ((4, 0, 5, 5), (0, 0, 5, 5), (0, 0, 5, 0))
        t_out2 = ((4, 0, 7, 7), (0, 0, 7, 7), (0, 0, 7, 0))
        fn_obj = induce_object_conditional_and_band_generator([(t_in1, t_out1), (t_in2, t_out2)])
        self.assertIsNotNone(fn_obj)
        self.assertEqual(
            fn_obj(((6, 6, 0, 0), (6, 0, 0, 8), (0, 0, 0, 0))),
            ((7, 7, 0, 0), (7, 0, 0, 8), (0, 0, 0, 0)),
        )

        # Task B: complete 2D periodic tile from partial seed observations
        p_in = ((1, 2, 0, 0), (3, 4, 0, 0), (0, 0, 1, 2), (0, 0, 3, 4))
        p_out = ((1, 2, 1, 2), (3, 4, 3, 4), (1, 2, 1, 2), (3, 4, 3, 4))
        fn_band = induce_object_conditional_and_band_generator([(p_in, p_out)])
        self.assertIsNotNone(fn_band)
        self.assertEqual(fn_band(((5, 0, 0, 6), (0, 7, 8, 0), (0, 0, 0, 0), (0, 0, 0, 0))), ((5, 6, 5, 6), (8, 7, 8, 7), (5, 6, 5, 6), (8, 7, 8, 7)))

        # 4. Rattle-strict transitive dependency invalidation
        loop.run_unified_task("skill_evolve", {"name": "base_lemma", "code": "def l(): return 1"})
        loop.run_unified_task(
            "skill_evolve",
            {"name": "derived_skill", "code": "def d(): return 2", "dependencies": ["base_lemma"]},
        )
        inv_res = loop.run_unified_task("skill_evolve", {"action": "invalidate_dependency", "dependency": "base_lemma"})
        self.assertIn("derived_skill", inv_res["invalidated"])
        lk = loop.run_unified_task("skill_evolve", {"action": "lookup", "name": "derived_skill"})
        self.assertTrue(lk["stale_invalidated"])

    def test_iteration25_projectmem_openviking_instant_knowledge_and_315_organs(self) -> None:
        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 315)

        # 1. projectmem per-scope failed/worked attempts surfaced in lookup
        rec_f = loop.run_unified_task(
            "skill_evolve",
            {
                "action": "record_attempt",
                "repo_signature": "repo_x",
                "scope": "pkg/mod.py",
                "attempt": "op:<-><=@L10",
                "code": "x <= 1",
                "worked": False,
                "reason": "still fails test_edge",
            },
        )
        self.assertEqual(rec_f["failed_count"], 1)

        # 2. OpenViking L0/L1/L2 tiered directory-scoped recall + prior_failed surfacing
        loop.run_unified_task(
            "skill_evolve",
            {
                "name": "edge_fix",
                "repo_signature": "repo_x",
                "context_key": "pkg/mod.py",
                "input_spec": "x",
                "contract": "edge >= 1",
                "code": "def f(x): return x >= 1",
            },
        )
        l0 = loop.run_unified_task(
            "skill_evolve",
            {"action": "lookup", "name": "edge_fix", "repo_signature": "repo_x", "context_key": "pkg/mod.py", "tier": "L0"},
        )
        self.assertTrue(l0["hit"])
        self.assertEqual(l0["skill"]["viking_uri"], "viking://repo_x/pkg/mod.py/edge_fix")
        self.assertNotIn("code", l0["skill"])
        self.assertEqual(len(l0["prior_failed"]), 1)

        # 3. Instant knowledge + causal intervention route
        ik = loop.run_unified_task(
            "instant_knowledge",
            {"facts": {"speed": 10}, "links": [("speed", "latency", -1)]},
        )
        self.assertEqual(ik["weights"], 0)
        self.assertIn("instant_knowledge", ik)

    def test_iteration26_dominance_egraph_blast_radius_bidirectional_arc_non_vacuity(self) -> None:
        from canonical.swe_kernel.arc_fairly_symbolic_v1 import induce_bidirectional_arc_program

        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 321)

        # 1. DominanceTreeEGraph + ASTBlastRadiusGraph via unified loop
        br_res = loop.run_unified_task(
            "blast_radius",
            {
                "files": {
                    "a.py": "def helper(x):\n    return x + 1\n",
                    "b.py": "def caller(y):\n    return helper(y)\n",
                },
                "target": "helper",
                "source": (
                    "def check(x):\n"
                    "    if x is None:\n"
                    "        if x is None:\n"
                    "            return 0\n"
                    "    return 1\n"
                ),
            },
        )
        self.assertIn("a.py", br_res["blast_radius"]["impacted_files"])
        self.assertIn("b.py", br_res["blast_radius"]["impacted_files"])
        self.assertEqual(len(br_res["dominance_egraph"]["redundant_checks"]), 1)
        self.assertEqual(br_res["dominance_egraph"]["redundant_checks"][0]["kind"], "always_true")

        # 2. Bidirectional Meet-in-the-Middle ARC-AGI-2 Composition (crop_non_bg -> recolor largest)
        t_in = (
            (0, 0, 0, 0, 0),
            (0, 1, 1, 2, 0),
            (0, 1, 1, 0, 0),
            (0, 0, 0, 0, 0),
        )
        t_out = (
            (7, 7, 2),
            (7, 7, 0),
        )
        t2_in = (
            (0, 0, 0, 0, 0),
            (0, 3, 0, 4, 0),
            (0, 0, 4, 4, 0),
            (0, 0, 0, 0, 0),
        )
        t2_out = (
            (3, 0, 7),
            (0, 7, 7),
        )
        fn_bi = induce_bidirectional_arc_program([(t_in, t_out), (t2_in, t2_out)])
        self.assertIsNotNone(fn_bi)
        self.assertEqual(
            fn_bi(((0, 0, 0, 0), (0, 5, 5, 6), (0, 5, 0, 0), (0, 0, 0, 0))),
            ((7, 7, 6), (7, 0, 0)),
        )

        # 3. Rattle / coax#21 Commit-Path Non-Vacuity Gate
        vac = loop.run_unified_task(
            "skill_evolve",
            {"name": "abort_only_skill", "code": "def f(x):\n    raise RuntimeError('always abort')\n"},
        )
        self.assertEqual(vac["skill"]["mode"], "VACUOUS_REJECTED")
        self.assertFalse(vac["skill"]["verified"])

    def test_iteration27_dominance_swe_cosmolang_ui_macro_foresight_stem(self) -> None:
        from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop
        from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner
        from canonical.swe_kernel.slotted_versioned_egraph_v1 import (
            ASTBlastRadiusGraph,
            DominanceTreeEGraph,
            SlottedVersionedEGraph,
        )

        loop = get_ucb_osv_loop()

        # 1. Statement-level SlottedVersionedEGraph + DominanceTreeEGraph + ASTBlastRadiusGraph in GetafixASTMiner
        seg = SlottedVersionedEGraph()
        bef_stmt = "def chk(a):\n    assert isinstance(a, str), 'bad'\n    return a\n"
        aft_stmt = "def chk(a):\n    if not isinstance(a, str):\n        raise ValueError('bad')\n    return a\n"
        self.assertGreaterEqual(seg.learn_pair(bef_stmt, aft_stmt), 1)
        miner = GetafixASTMiner()
        miner.fit([(bef_stmt, aft_stmt)])
        target_assert = "class CustomErr(Exception):\n    pass\n\ndef parse_val(val):\n    assert isinstance(val, int), 'need int'\n    return val + 1\n"
        cands = miner.generate_candidates(target_assert, target_lines=[5], max_candidates=80)
        self.assertTrue(any("if not" in c and "raise" in c for c, _, _ in cands))

        dom_cands = DominanceTreeEGraph().propose_dominance_rewrites(
            "def f(x):\n    if x is None:\n        if x is None:\n            return 0\n    return 1\n",
            focus_lines={3},
        )
        self.assertTrue(any("dom_elim:always_true" in d for _, d, _ in dom_cands))

        sig_cands = ASTBlastRadiusGraph.propose_callsite_signature_sync(
            "def step(x, seen):\n    return len(seen)\n\ndef entry(x):\n    return step(x)\n",
            focus_lines={5},
        )
        self.assertTrue(any("step(x, set())" in c for c, _, _ in sig_cands))

        # 2. CosmoLang O(1) active transition-bijection probing on ARC-3
        g0 = [
            [0, 0, 0, 0],
            [0, 5, 0, 0],
            [0, 0, 0, 0],
        ]
        g_right = [
            [0, 0, 0, 0],
            [0, 0, 5, 0],
            [0, 0, 0, 0],
        ]
        g_down = [
            [0, 0, 0, 0],
            [0, 0, 0, 0],
            [0, 0, 5, 0],
        ]
        a3_1 = loop.run_unified_task(
            "arc3",
            {
                "world_id": "cosmo_biject_test",
                "grid": g_right,
                "transitions": [(g0, "right", g_right)],
                "candidate_actions": ("up", "down", "left", "right"),
            },
        )
        self.assertEqual(a3_1["next_probe"]["action"], "left")
        self.assertEqual(a3_1["next_probe"]["reason"], "cosmolang_o1_inverse_bijection")
        a3_2 = loop.run_unified_task(
            "arc3",
            {
                "world_id": "cosmo_biject_test",
                "grid": g0,
                "transitions": [(g_right, "left", g0), (g_right, "down", g_down)],
                "candidate_actions": ("up", "down", "left", "right"),
            },
        )
        self.assertEqual(a3_2["inverse_actions"].get("right"), "left")
        self.assertEqual(a3_2["inverse_actions"].get("left"), "right")
        self.assertIn("0,1", a3_2["bijection_o1_table"])

        # 3. Agent S4 UI macro synthesis with Petri cut-vertex tagging
        form_html = """
        <html><body>
          <label for="email">Email</label>
          <input id="email" type="text" placeholder="you@site.org"/>
          <button id="submit_btn">Submit Order</button>
        </body></html>
        """
        gui_out = loop.run_unified_task(
            "gui",
            {
                "instruction": "type 'a@b.org' into 'Email' then click 'Submit Order'",
                "dom": form_html,
                "synthesize_macro": True,
                "promote_macro": True,
            },
        )
        self.assertIn("ui_macro", gui_out)
        self.assertTrue(gui_out["ui_macro"]["all_clauses_grounded"])
        self.assertEqual(gui_out["ui_macro"]["step_count"], 2)
        self.assertTrue(gui_out["ui_macro"]["has_cut_vertex"])
        self.assertEqual(gui_out["ui_macro"]["steps"][0]["target_id"], "email")
        self.assertEqual(gui_out["ui_macro"]["steps"][1]["target_id"], "submit_btn")

        # 4. Foresight background memory prefetch + bigram prediction
        fs1 = loop.run_unified_task("foresight", {"goal": "Michaelis-Menten enzyme kinetics"})
        self.assertGreaterEqual(fs1["prefetched_count"], 1)
        fs2 = loop.run_unified_task("foresight", {"goal": "Henderson-Hasselbalch pKa buffer"})
        fs3 = loop.run_unified_task("foresight", {"goal": "Michaelis-Menten enzyme kinetics"})
        self.assertTrue(fs3["cache_hit"])
        self.assertGreaterEqual(fs2["cache_size"], 1)

        # 5. JIT STEM schema indexing + CAS verification
        stem_out = loop.run_unified_task(
            "stem",
            {
                "stem_domain": "physics",
                "schemas": {
                    "lorentz_gamma": {
                        "formula": "gamma = 1 / sqrt(1 - v^2 / c^2)",
                        "description": "Special relativity Lorentz factor",
                    }
                },
                "query": "What is the remainder when 5^2027 is divided by 11?",
            },
        )
        self.assertEqual(stem_out["indexed"], 1)
        self.assertEqual(stem_out["math_answer"], pow(5, 2027, 11))
        stem_rec = loop.run_unified_task("stem", {"query": "Lorentz factor special relativity"})
        self.assertTrue(
            any(
                "lorentz" in f"{h.get('doc_id', '')} {h.get('snippet', '')} {h.get('l0_abstract', '')}".lower()
                for h in stem_rec["hits"]
            )
        )

    def test_iteration28_nary_rqgm_arc2_hjepa_evermem_ahe_10organs(self) -> None:
        import tempfile
        from pathlib import Path
        from canonical.runtime.ucb_osv_unified_loop_v1 import OnlineWorldEmulator, UnifiedComputedBasisClosedLoop
        from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner
        from canonical.swe_kernel.arc_fairly_symbolic_v1 import induce_object_conditional_and_band_generator
        from canonical.swe_kernel.slotted_versioned_egraph_v1 import RQGMEvaluatorEpoch

        loop = UnifiedComputedBasisClosedLoop()
        inv = loop.unified_organ_inventory()
        self.assertGreaterEqual(inv["ready_count"], 331)
        self.assertEqual(inv["ready_count"], inv["total_organs"])

        # 1. Cross-file Nary E-Stitch multi-statement (2->3) block rewrite + RQGM epoch selective erasure
        dev_before = (
            "def parse_port(raw):\n"
            "    cleaned = raw.strip()\n"
            "    val = int(cleaned)\n"
            "    return val\n"
        )
        dev_after = (
            "def parse_port(raw):\n"
            "    if raw is None:\n"
            "        return 0\n"
            "    cleaned = raw.strip().lower()\n"
            "    val = int(cleaned, 10)\n"
            "    return val\n"
        )
        target_src = (
            "def parse_port(text):\n"
            "    tok = text.strip()\n"
            "    num = int(tok)\n"
            "    return num\n"
        )
        miner = GetafixASTMiner()
        miner.fit([(dev_before, dev_after)])
        self.assertIsNotNone(miner.nary_estitch)
        self.assertGreaterEqual(len(miner.nary_estitch.macros), 1)
        cands = miner.generate_candidates(target_src, target_lines=[2, 3], max_candidates=24)
        self.assertTrue(
            any("nary_estitch:" in desc and "if text is None:" in src and "int(tok, 10)" in src for src, desc, _ in cands),
            f"Expected nary_estitch macro candidate, got {[d for _, d, _ in cands[:8]]}",
        )
        rqgm = RQGMEvaluatorEpoch(epoch_id=0)
        vac = rqgm.score_patch_non_vacuous(target_src, "def parse_port(text):\n    raise RuntimeError('x')\n", test_passed=True)
        self.assertFalse(vac["admitted"])
        ok_r = rqgm.score_patch_non_vacuous(target_src, cands[0][0], test_passed=True)
        self.assertTrue(ok_r["admitted"])
        self.assertEqual(len(rqgm.utility_records), 1)
        new_ep = rqgm.advance_epoch_and_selectively_erase()
        self.assertEqual(new_ep, 1)
        self.assertEqual(len(rqgm.utility_records), 0)

        # 2. 3-cell Sokoban bijection registration + H-JEPA subgoal chaining
        emu = OnlineWorldEmulator()
        g_left = [
            [0, 0, 0, 0],
            [0, 2, 0, 0],
            [0, 0, 0, 0],
        ]
        g_right = [
            [0, 0, 0, 0],
            [0, 0, 2, 0],
            [0, 0, 0, 0],
        ]
        emu.observe(g_left, "right", g_right)
        soko0 = [
            [0, 0, 0, 0, 0],
            [0, 0, 5, 2, 0],
            [0, 0, 0, 0, 0],
        ]
        soko1 = [
            [0, 0, 0, 0, 0],
            [0, 5, 2, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        emu.observe(soko0, "left", soko1)
        self.assertIn((0, -1), emu._delta_to_action)
        self.assertEqual(emu._inverse_actions.get("left"), "right")

        emu_key = OnlineWorldEmulator()
        emu_key.avatar_color = 2
        emu_key.bg_color = 0
        emu_key.action_deltas = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}
        emu_key.collectible_colors.add(4)
        emu_key.gated_unlocks[7] = {4}
        key_grid = [
            [2, 0, 4, 0],
            [0, 0, 0, 7],
        ]
        plan = emu_key.plan_rollout(key_grid, target_color=7, max_depth=16)
        self.assertTrue(plan["planned"])
        self.assertEqual(plan.get("subgoals"), [4, 7])

        # 3. ARC-AGI-2 new FairlySymbolic primitives: divider XOR, gravity slide, object outline
        xor_pairs = [
            (
                ((1, 0, 5, 1, 1), (0, 1, 5, 1, 0)),
                ((0, 3), (3, 3)),
            ),
            (
                ((2, 2, 5, 2, 0), (0, 0, 5, 2, 2)),
                ((0, 3), (3, 3)),
            ),
        ]
        xor_fn = induce_object_conditional_and_band_generator(xor_pairs)
        self.assertIsNotNone(xor_fn)
        self.assertEqual(xor_fn(((1, 1, 5, 0, 1), (0, 1, 5, 0, 0))), ((3, 0), (0, 3)))

        grav_pairs = [
            (((0, 4, 0), (0, 0, 0), (0, 0, 0)), ((0, 0, 0), (0, 0, 0), (0, 4, 0))),
            (((2, 0, 3), (0, 0, 0), (0, 0, 0)), ((0, 0, 0), (0, 0, 0), (2, 0, 3))),
        ]
        grav_fn = induce_object_conditional_and_band_generator(grav_pairs)
        self.assertIsNotNone(grav_fn)
        self.assertEqual(grav_fn(((7, 0, 0), (0, 7, 0), (0, 0, 0))), ((0, 0, 0), (0, 0, 0), (7, 7, 0)))

        # 4. Rattle NAME.verdict.axioms sidecar + axiom-hash cache invalidation
        with tempfile.TemporaryDirectory() as td:
            res_sk = loop.run_unified_task(
                "skill_evolve",
                {
                    "action": "promote",
                    "name": "safe_div",
                    "code": "def safe_div(a, b):\n    return a / b if b else 0\n",
                    "verdict_axioms": ["nonzero_guard", "type_int"],
                    "sidecar_dir": td,
                },
            )
            self.assertEqual(res_sk["status"], "CAPTURED")
            sc_path = Path(res_sk["skill"]["verdict_axioms_sidecar"])
            self.assertTrue(sc_path.is_file())
            self.assertIn("axiom=nonzero_guard", sc_path.read_text(encoding="utf-8"))
            lk_ok = loop.run_unified_task(
                "skill_evolve",
                {"action": "lookup", "name": "safe_div", "expected_axioms": ["type_int", "nonzero_guard"]},
            )
            self.assertTrue(lk_ok["hit"])
            lk_stale = loop.run_unified_task(
                "skill_evolve",
                {"action": "lookup", "name": "safe_div", "expected_axioms": ["nonzero_guard", "overflow_free"]},
            )
            self.assertFalse(lk_stale["hit"])
            self.assertTrue(lk_stale["stale_invalidated"])

        # 5. EverMemOS MemCell temporal validity + AHE observability + 10-organ routes
        loop.run_unified_task(
            "memcell",
            {
                "action": "add",
                "scene": "osworld_checkout",
                "episode": "User opened invoice tab and entered discount coupon SAVE20",
                "facts": ["coupon=SAVE20", "currency=USD"],
                "foresight": ["discount_active_today"],
                "t_start": 10.0,
                "t_end": 20.0,
            },
        )
        mc_valid = loop.run_unified_task("memcell", {"query": "coupon SAVE20", "t_now": 15.0})
        self.assertTrue(mc_valid["sufficient"])
        self.assertEqual(mc_valid["hits"][0]["valid_foresight"], ["discount_active_today"])
        mc_exp = loop.run_unified_task("memcell", {"query": "coupon SAVE20", "t_now": 25.0})
        self.assertEqual(mc_exp["hits"][0]["valid_foresight"], [])
        self.assertEqual(mc_exp["hits"][0]["expired_filtered"], 1)

        ahe_out = loop.run_unified_task(
            "ahe_trace",
            {"component": "swe_solver", "prediction": "nary_estitch_pass", "outcome_ok": True},
        )
        self.assertTrue(ahe_out["recorded"])
        ui_dec = loop.run_unified_task(
            "ui_declare",
            {"instruction": "click Checkout", "controls": [{"name": "Checkout", "role": "button"}]},
        )
        self.assertIn("goal", ui_dec)
        wd_out = loop.run_unified_task("witness_distance", {"text": "AssertionError: assert 3 == 5"})
        self.assertIn("failing", wd_out)
        self.assertIn("distance_total", wd_out)
        ob_out = loop.run_unified_task("obligations", {"done": {"passed": True, "changed": False}})
        self.assertGreaterEqual(len(ob_out["cheat_worlds"]), 1)

    def test_iteration29_plan_c_wave1_to_3_gates(self) -> None:
        import tempfile
        from pathlib import Path
        from canonical.runtime.ucb_osv_unified_loop_v1 import UnifiedComputedBasisClosedLoop
        from canonical.swe_kernel.slotted_versioned_egraph_v1 import DominanceFlowEqSat, non_vacuity_mutation_check

        loop = UnifiedComputedBasisClosedLoop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["weights"], 0)
        self.assertGreaterEqual(inv["total_organs"], 345)
        self.assertEqual(inv["ready_count"], inv["total_organs"])

        # 1. DominanceFlowEqSat + non-vacuity mutation gate
        df = DominanceFlowEqSat().analyze_and_simplify(
            "def f(x):\n    if x == 0:\n        y = x\n        return y\n    return 1\n"
        )
        self.assertTrue(df["ok"])
        self.assertTrue(any("return 0" in c[0] for c in df["candidates"]))

        # 2. ARC-2 diagonal ray toward marker color
        arc_r = loop.run_unified_task(
            "arc",
            {
                "train": [
                    {
                        "input": [[0, 0, 0, 0, 0], [0, 2, 0, 0, 0], [0, 0, 0, 5, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
                        "output": [[0, 0, 0, 0, 0], [0, 2, 0, 0, 0], [0, 0, 2, 5, 0], [0, 0, 0, 2, 0], [0, 0, 0, 0, 2]],
                    },
                    {
                        "input": [[0, 0, 0, 0, 0], [0, 0, 3, 0, 0], [0, 0, 0, 0, 0], [0, 5, 0, 0, 0], [0, 0, 0, 0, 0]],
                        "output": [[0, 0, 0, 0, 0], [0, 0, 3, 0, 0], [0, 3, 0, 0, 0], [3, 5, 0, 0, 0], [0, 0, 0, 0, 0]],
                    },
                ],
                "test": [{"input": [[0, 0, 0, 0, 0], [0, 4, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 5, 0], [0, 0, 0, 0, 0]]}],
            },
        )
        self.assertTrue(arc_r["solved_train"])
        self.assertEqual(arc_r["predictions"][0][2][2], 4)

        # 3. 1st-order linear ODE IVP + weak acid Ka -> pH CAS via knowledge route
        ode_r = loop.run_unified_task("knowledge", {"query": "dy/dx + 2*y = e^(-x) with y(0) = 3, evaluate y(1)"})
        self.assertTrue(ode_r["math_solution"]["solved"])
        self.assertAlmostEqual(float(ode_r["math_solution"]["value"]), 0.63855001, places=5)

        chem_r = loop.run_unified_task("knowledge", {"query": "Find the pH of 0.1 M acetic acid with Ka=1.8e-5"})
        self.assertTrue(chem_r["math_solution"]["solved"])
        self.assertAlmostEqual(float(chem_r["math_solution"]["value"]), 2.8753, places=3)

        # 4. CLI multi-step NL -> shell DAG
        cli_r = loop.run_unified_task(
            "cli",
            {
                "prompt": "Script ./run.sh fails with Permission denied and missing DATA_DIR=/tmp/data; make it executable, set DATA_DIR=/tmp/data, and run",
                "stderr": "./run.sh: Permission denied",
            },
        )
        self.assertTrue(cli_r["ok"])
        self.assertEqual(cli_r["plan_steps"], ["chmod +x ./run.sh", "export DATA_DIR=/tmp/data", "./run.sh"])

        # 5. SWE repo_dir auto-discovery + typed_seq_oe + Coax non-vacuity mutation gate
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / "intervals.py").write_text("def merge_intervals(spans):\n    return spans\n", encoding="utf-8")
            (p / "test_intervals.py").write_text(
                "from intervals import merge_intervals\n"
                "def test_merge():\n"
                "    assert merge_intervals([[1,3],[2,6],[8,10]]) == [[1,6],[8,10]]\n"
                "    assert merge_intervals([[1,4],[4,5]]) == [[1,5]]\n"
                "    assert merge_intervals([]) == []\n",
                encoding="utf-8",
            )
            swe_r = loop.run_unified_task("swe", {"repo_dir": str(p)})
            self.assertEqual(swe_r["status"], "REPAIRED")
            self.assertTrue(swe_r["verdict_axioms"]["non_vacuity_mutation"]["non_vacuous"])

    def test_iteration30_plan_d_counterexample_ode2_cli_cu_hypergraph(self) -> None:
        import tempfile
        from pathlib import Path
        from canonical.runtime.ucb_osv_unified_loop_v1 import UnifiedComputedBasisClosedLoop
        from canonical.runtime._zw_arc_relational_v1 import induce_hypergraph_relational_rules

        loop = UnifiedComputedBasisClosedLoop()

        # 1. SWE 3-file clamp repair avoids `hi % v` overfitting
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / "helper.py").write_text("def clamp(v, lo, hi):\n    return lo if v < lo else v\n", encoding="utf-8")
            (p / "main.py").write_text("from helper import clamp\ndef norm_pct(x):\n    return clamp(x, 0, 100)\n", encoding="utf-8")
            (p / "test_all.py").write_text(
                "from helper import clamp\nfrom main import norm_pct\n"
                "def test_both():\n"
                "    assert clamp(15, 0, 10) == 10\n"
                "    assert norm_pct(-5) == 0\n"
                "    assert norm_pct(150) == 100\n",
                encoding="utf-8",
            )
            r_swe = loop.run_unified_task("swe", {"repo_dir": str(p)})
            self.assertEqual(r_swe["status"], "REPAIRED")
            self.assertNotIn("%", r_swe["patched_source"])
            self.assertIn("hi if v > hi else v", r_swe["patched_source"])

        # 2. 2nd-order ODE IVP point evaluation
        r_ode2 = loop.run_unified_task("math", {"prompt": "Find y(1) for y'' - 5*y' + 6*y = 0 with y(0)=2, y'(0)=5"})
        self.assertTrue(r_ode2["solved"])
        self.assertAlmostEqual(float(r_ode2["value"]), 27.47459302, places=5)

        # 3. Diagnostic CLI refusal-to-DAG + OSWorld hybrid bypass + MLA hypergraph INSIDE/CAVITY
        r_cli = loop.run_unified_task("cli", {"prompt": "sqlite3 database is locked when running analytics.py; diagnose pids"})
        self.assertTrue(r_cli["ok"])
        self.assertTrue(any("PRAGMA" in s for s in r_cli["plan_steps"]))

        r_cu = loop.run_unified_task("cu", {"instruction": "Open LibreOffice Calc, sort column B descending, and export as PDF"})
        self.assertEqual(r_cu.get("hybrid_mode"), "cli+shortcut+gui")
        self.assertNotEqual(r_cu["actions"], [{"type": "WAIT"}])

        fn_hg = induce_hypergraph_relational_rules([
            (((0,0,0,0,0),(0,1,1,1,0),(0,1,0,1,0),(0,1,1,1,0),(0,0,0,0,0)),
             ((0,0,0,0,0),(0,1,1,1,0),(0,1,3,1,0),(0,1,1,1,0),(0,0,0,0,0))),
        ])
        self.assertIsNotNone(fn_hg)
        self.assertEqual(
            fn_hg(((0,0,0,0,0),(0,4,4,4,0),(0,4,0,4,0),(0,4,4,4,0),(0,0,0,0,0)))[2][2],
            3,
        )

    def test_iteration31_wave1_to_3_greenfield_coax_hle_mem_cli_cu_fox(self) -> None:
        from canonical.runtime.ucb_osv_unified_loop_v1 import UnifiedComputedBasisClosedLoop
        from canonical.swe_kernel.slotted_versioned_egraph_v1 import CoaxBoundedBitvectorProver

        loop = UnifiedComputedBasisClosedLoop()

        # 1. Compositional stateful class (MinStack) & 2D DP (edit_distance) greenfield synthesis
        r_ms = loop.run_unified_task(
            "swe",
            {
                "task": "Synthesize MinStack class with O(1) push, pop, top, getMin",
                "tests": [
                    "s=MinStack(); s.push(-2); s.push(0); s.push(-3); assert s.getMin()==-3; s.pop(); assert s.top()==0; assert s.getMin()==-2",
                ],
            },
        )
        self.assertEqual(r_ms["status"], "SYNTHESIZED")
        self.assertTrue(r_ms["non_vacuity_mutation"]["non_vacuous"])

        r_ed = loop.run_unified_task(
            "swe",
            {
                "task": "Implement edit_distance(a, b)",
                "tests": [
                    "assert edit_distance('kitten', 'sitting') == 3",
                    "assert edit_distance('intention', 'execution') == 5",
                ],
            },
        )
        self.assertEqual(r_ed["status"], "SYNTHESIZED")
        self.assertEqual(r_ed["kind"], "2d_dp_recurrence_oe")

        # 2. Coax QF_UFBV + Omega + CC prover: proves valid clamp & finds counterexample on buggy clamp
        prover = CoaxBoundedBitvectorProver(bitwidth=16)
        good_clamp = "def clamp(v, lo, hi):\n    return lo if v < lo else (hi if v > hi else v)\n"
        bad_clamp = "def clamp(v, lo, hi):\n    return lo if v < lo else v\n"
        post = lambda args, out: (args[1] > args[2]) or (args[1] <= out <= args[2])
        self.assertEqual(prover.prove_or_counterexample(good_clamp, "clamp", ("v", "lo", "hi"), post)["status"], "PROVED")
        ce_res = prover.prove_or_counterexample(bad_clamp, "clamp", ("v", "lo", "hi"), post)
        self.assertEqual(ce_res["status"], "COUNTEREXAMPLE")
        self.assertIsNotNone(ce_res["counterexample"])

        # 3. HLE symbolic quantum formula + Memory universal quantifier + CLI goal+missing env + CU pixels_only + ARC3 Fox history
        r_hle = loop.run_unified_task(
            "hle",
            {"prompt": "In a 1D infinite square well of width L, what is the ground state energy E_1 in terms of hbar, m, and L?"},
        )
        self.assertTrue(r_hle["math_solution"]["solved"])
        self.assertIn("hbar**2", r_hle["math_solution"]["formula"])

        r_mem = loop.run_unified_task(
            "memory",
            {"turns": ["Nobody on the Berlin team works on Fridays.", "Lukas is on the Berlin team.", "Does Lukas work on Fridays?"]},
        )
        self.assertFalse(r_mem["answer"])

        r_cli = loop.run_unified_task(
            "cli",
            {"goal": "Fix permission denied and missing API_KEY when running ./deploy.sh", "stderr": "bash: ./deploy.sh: Permission denied"},
        )
        self.assertTrue(any("chmod +x" in s for s in r_cli["plan_steps"]))
        self.assertIn("API_KEY", r_cli["missing_env_vars"])

        r_cu = loop.run_unified_task(
            "cu",
            {"goal": "Crop image in GIMP canvas to 400x300 without a11y tree", "obs": {"pixels_only": True, "width": 1280, "height": 800}},
        )
        self.assertEqual(r_cu["hybrid_mode"], "pixel+shortcut+cli")
        self.assertNotEqual(r_cu["actions"], [{"type": "WAIT"}])

        r_a3 = loop.run_unified_task(
            "arc3",
            {
                "world_id": "fox_hist_test",
                "transitions": [
                    ([[0, 0, 0], [0, 5, 0], [0, 0, 0]], "right", [[0, 0, 0], [0, 0, 5], [0, 0, 0]]),
                ],
                "fox_predicate": lambda rec: rec["action"] == "right" and rec["diff_count"] >= 2,
            },
        )
        self.assertEqual(len(r_a3["fox_history_hits"]), 1)

    def test_iteration32_iter_b_flatten_lru_retract_commutator_locagent_deferred_egraph(self) -> None:
        from canonical.runtime.ucb_osv_unified_loop_v1 import UnifiedComputedBasisClosedLoop
        from canonical.swe_kernel.slotted_versioned_egraph_v1 import (
            DeferredRebuildObsEGraph,
            analyze_c_stack_bounds,
        )

        loop = UnifiedComputedBasisClosedLoop()

        # 1. Greenfield structural container recursion (flatten_dict) & keyed-capacity ADT (LRUCache)
        r_fl = loop.run_unified_task(
            "swe",
            {
                "task": "Implement flatten_dict(d)",
                "tests": ["assert flatten_dict({'a': {'b': 1, 'c': {'d': 2}}, 'e': 3}) == {'a.b': 1, 'a.c.d': 2, 'e': 3}"],
            },
        )
        self.assertEqual(r_fl["status"], "SYNTHESIZED")

        r_lru = loop.run_unified_task(
            "swe",
            {
                "task": "Synthesize LRUCache(capacity)",
                "tests": ["c=LRUCache(2); c.put(1,1); c.put(2,2); assert c.get(1)==1; c.put(3,3); assert c.get(2)==-1; c.put(4,4); assert c.get(1)==-1; assert c.get(3)==3; assert c.get(4)==4"],
            },
        )
        self.assertEqual(r_lru["status"], "SYNTHESIZED")

        # 2. Non-monotonic temporal AGM retraction ("Everyone ..." superseded by "Nobody ... anymore")
        r_mem = loop.run_unified_task(
            "memory",
            {
                "turns": [
                    "Alice works in Berlin.",
                    "Everyone in Berlin has a keycard.",
                    "Nobody in Berlin has a keycard anymore.",
                    "Does Alice have a keycard?",
                ]
            },
        )
        self.assertFalse(r_mem["answer"])

        # 3. Symbolic quantum commutator / 3D oscillator KB derivation + OpenGCUA code_loop
        r_hle = loop.run_unified_task(
            "hle",
            {"prompt": "What is the commutator [x, p_x] in canonical quantum mechanics?"},
        )
        self.assertTrue(r_hle["math_solution"]["solved"])
        self.assertIn("hbar", r_hle["math_solution"]["formula"])

        r_cu = loop.run_unified_task(
            "cu",
            {"goal": "Crop image in GIMP canvas to 400x300 without a11y tree", "obs": {"pixels_only": True, "width": 1280, "height": 800}},
        )
        self.assertIn("def execute_cua_task", r_cu.get("code_loop", ""))

        # 4. DeferredRebuildObsEGraph + Coax #23 gcc -fstack-usage check
        eg = DeferredRebuildObsEGraph()
        a = eg.add("const", obs_values=[1, 2, 3])
        b = eg.add("const2", obs_values=[1, 2, 3])
        self.assertEqual(eg.find(a), eg.find(b))
        eg.rebuild()

        sb = analyze_c_stack_bounds("int add1(int x) { return x + 1; }\n", max_bytes=4096)
        self.assertTrue(sb["ok"])
        self.assertLessEqual(sb["max_frame_bytes"], 4096)

        # 5. LocAgent 3-stage File -> Symbol -> Line C99 PPR + Ochiai SBFL localization
        r_loc = loop.run_unified_task(
            "swe",
            {
                "source": "def clamp_val(x, lo, hi):\n    if x < lo:\n        return hi\n    return x\n",
                "repo_files": {
                    "clamp.py": "def clamp_val(x, lo, hi):\n    if x < lo:\n        return hi\n    return x\n",
                    "helper.py": "import clamp\ndef wrap(v):\n    return clamp.clamp_val(v, 0, 10)\n",
                },
                "tests": ["assert clamp_val(-5, 0, 10) == 0"],
            },
        )
        _rns = r_loc.get("relation_neighbors") or ()
        self.assertTrue(any(str(x).startswith("locagent_file:") for x in _rns))
        self.assertTrue(any(str(x).startswith("locagent_sym:") for x in _rns))
        self.assertEqual(r_loc.get("status"), "REPAIRED")


if __name__ == "__main__":
    unittest.main()
