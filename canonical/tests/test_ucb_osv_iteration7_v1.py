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


if __name__ == "__main__":
    unittest.main()
