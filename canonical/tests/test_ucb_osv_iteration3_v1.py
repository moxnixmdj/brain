"""Tests for Iteration-3 UCB-OSV unified zero-weight closed loop, OE ARC, and Syren/AST SWE."""

from __future__ import annotations

import unittest

from canonical.runtime._zw_obs_swe_synthesizer_v1 import (
    synthesize_trace_oe_expressions,
    thread_missing_imports,
)
from canonical.runtime.arc_oe_compositional_synthesizer_v1 import (
    _to_grid,
    _to_list,
    synthesize_arc_oe_program,
)
from canonical.runtime.ucb_osv_unified_loop_v1 import (
    expand_observation_basis,
    get_ucb_osv_loop,
)
from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner


class TestUCBOSVIteration3V1(unittest.TestCase):
    def test_arc_oe_tiling_and_predicate_object_synthesis(self) -> None:
        # 1. Alternating-row-flip tiling (2x2 -> 4x4)
        g1 = [[1, 2], [3, 4]]
        y1 = [[1, 2, 1, 2], [3, 4, 3, 4], [2, 1, 2, 1], [4, 3, 4, 3]]
        g2 = [[5, 6], [7, 8]]
        y2 = [[5, 6, 5, 6], [7, 8, 7, 8], [6, 5, 6, 5], [8, 7, 8, 7]]
        res = synthesize_arc_oe_program([(g1, y1)], budget_ms=150.0)
        self.assertIsNotNone(res)
        _, fn, _ = res
        self.assertEqual(_to_list(fn(_to_grid(g2))), y2)

        # 2. Predicate-gated object algebra: recolor objects with area > 1 to 8
        in_p = [
            [0, 1, 0, 0, 0],
            [0, 0, 0, 2, 2],
            [0, 0, 0, 2, 0],
            [0, 3, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        out_p = [
            [0, 1, 0, 0, 0],
            [0, 0, 0, 8, 8],
            [0, 0, 0, 8, 0],
            [0, 3, 0, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        res_obj = synthesize_arc_oe_program([(in_p, out_p)], budget_ms=150.0)
        self.assertIsNotNone(res_obj)
        nm_obj, fn_obj, _ = res_obj
        self.assertIn("PRED_OBJ", nm_obj)
        self.assertEqual(_to_list(fn_obj(_to_grid(in_p))), out_p)

    def test_syren_trace_oe_and_import_threading(self) -> None:
        snaps = [{"x": 3, "y": 4}, {"x": 5, "y": 2}, {"x": 0, "y": 7}]
        expected = [10, 12, 14]  # (x + y) * 2 or 2*(x+y)
        exprs = synthesize_trace_oe_expressions(snaps, expected)
        self.assertTrue(any(eval(ex, {}, s) == ev for ex in exprs for s, ev in zip(snaps, expected)))

        src_missing = "def make_p(s: str):\n    return Path(s).name\n"
        threaded = thread_missing_imports(src_missing)
        self.assertIn("from pathlib import Path", threaded)

    def test_getafix_boolop_extend_mining_and_egraph_rewrite(self) -> None:
        b = "def ok(p):\n    if (\n        p.is_absolute()\n    ):\n        return True\n    return False\n"
        a = "def ok(p):\n    if (\n        p.is_absolute()\n        or p.drive\n    ):\n        return True\n    return False\n"
        miner = GetafixASTMiner()
        miner.fit([(b, a)])
        cov = miner.explain_edit_class(b, a)
        self.assertTrue(cov["covered"])
        self.assertIn("boolop_extend", cov["matched_kinds"])

    def test_expand_observation_basis_resolves_unexpressible_precondition(self) -> None:
        transitions = [
            {"obs": {"has_doc": True}, "has_sidecar": True, "outcome": "OK"},
            {"obs": {"has_doc": True}, "has_sidecar": False, "outcome": "SIDECAR_MISSING"},
        ]
        res = expand_observation_basis(
            transitions,
            [
                ("irrelevant", lambda tr: 1),
                ("has_sidecar", lambda tr: bool(tr.get("has_sidecar"))),
            ],
        )
        self.assertEqual(res["status"], "BASIS_EXPANDED")
        self.assertEqual(res["collisions_before"], 1)
        self.assertEqual(res["collisions_after"], 0)
        self.assertEqual(res["discovered_features"], ["has_sidecar"])

    def test_unified_organ_inventory_core_and_federation(self) -> None:
        loop = get_ucb_osv_loop()
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["weights"], 0)
        self.assertEqual(inv["ready_count"], inv["total_organs"])
        self.assertGreaterEqual(inv["total_organs"], 17)

        core = UnifiedZeroWeightCoreV1()
        swe_res = core.run_ucb_osv_loop(
            "swe",
            {
                "source": "def dbl_sum(x, y):\n    return x + y\n",
                "test_cases": ["assert dbl_sum(3, 4) == 14", "assert dbl_sum(1, 2) == 6"],
                "env_snapshots": [{"x": 3, "y": 4}, {"x": 1, "y": 2}],
                "expected_values": [14, 6],
                "target_lines": [2],
            },
        )
        self.assertEqual(swe_res["status"], "REPAIRED")
        self.assertEqual(swe_res["weights"], 0)

        fed = run_federated_engine("UCB_OSV_UNIFIED_LOOP_V1", {}, strict_contract=True)
        self.assertTrue(fed["pass"])
        self.assertEqual(fed["weights"], 0)

    def test_p1_holes_split_and_mitm_arc_oe(self) -> None:
        # Hollow (holes > 0) vs solid (holes == 0) 2-column packing even when solid sits left of hollow in input
        # Input: solid 1 (r=1..2, c=1..2) is LEFT of hollow 4 (r=1..3, c=4..6); hollow 3 (r=4..6, c=1..3), solid 2 (r=4, c=5..6)
        g = [
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 1, 1, 0, 4, 4, 4, 0],
            [0, 1, 1, 0, 4, 0, 4, 0],
            [0, 0, 0, 0, 4, 4, 4, 0],
            [0, 3, 3, 3, 0, 2, 2, 0],
            [0, 3, 0, 3, 0, 0, 0, 0],
            [0, 3, 3, 3, 0, 0, 0, 0],
        ]
        # Expected: Hollow (4, 3) on left col, Solid (1, 2) on right col
        expected = [
            [4, 4, 4, 1, 1, 0],
            [4, 0, 4, 1, 1, 0],
            [4, 4, 4, 0, 0, 0],
            [3, 3, 3, 2, 2, 0],
            [3, 0, 3, 0, 0, 0],
            [3, 3, 3, 0, 0, 0],
        ]
        res = synthesize_arc_oe_program([(g, expected)], budget_ms=150.0)
        self.assertIsNotNone(res)
        nm, fn, _ = res
        self.assertEqual(nm, "OBJECT_SPLIT_BY_HOLES_PACK")
        self.assertEqual(_to_list(fn(_to_grid(g))), expected)

    def test_p2_online_world_emulator_learn_revise_and_rollout(self) -> None:
        loop = get_ucb_osv_loop()
        g0 = [
            [0, 0, 0, 0],
            [0, 2, 0, 4],
            [0, 0, 1, 0],
        ]
        g1 = [
            [0, 0, 0, 0],
            [0, 0, 2, 4],
            [0, 0, 1, 0],
        ]
        g2_blocked = [
            [0, 0, 0, 0],
            [0, 0, 2, 4],
            [0, 0, 1, 0],
        ]
        # First learn RIGHT=(0,1), then DOWN=(1,0) initially, then observe wall (1) blocks DOWN!
        g_down = [
            [0, 0, 0, 0],
            [0, 0, 0, 4],
            [0, 2, 1, 0],
        ]
        res = loop.run_unified_task(
            "arc3",
            {
                "world_id": "test_p2_world",
                "transitions": [
                    (g0, "RIGHT", g1),
                    ([
                        [0, 2, 0, 0],
                        [0, 0, 0, 4],
                        [0, 0, 1, 0],
                    ], "DOWN", [
                        [0, 0, 0, 0],
                        [0, 2, 0, 4],
                        [0, 0, 1, 0],
                    ]),
                    (g1, "DOWN", g2_blocked),
                ],
                "grid": g0,
                "target_color": 4,
            },
        )
        self.assertEqual(res["weights"], 0)
        self.assertEqual(res["avatar_color"], 2)
        self.assertEqual(res["action_deltas"]["RIGHT"], (0, 1))
        self.assertIn(1, res["solid_colors"])
        self.assertGreaterEqual(res["contradictions"], 1)
        self.assertTrue(res["plan"]["planned"])
        self.assertEqual(res["plan"]["actions"], ["RIGHT", "RIGHT"])

    def test_p3_arise_def_use_and_synfix_relation_swe(self) -> None:
        loop = get_ucb_osv_loop()
        src = "def compute_total(a, b):\n    base = a + b\n    return base\n"
        res = loop.run_unified_task(
            "swe",
            {
                "source": src,
                "test_cases": ["assert compute_total(2, 3) == 10", "assert compute_total(4, 1) == 10"],
                "env_snapshots": [{"a": 2, "b": 3, "base": 5}, {"a": 4, "b": 1, "base": 5}],
                "expected_values": [10, 10],
                "repo_files": {"caller.py": "from __target__ import compute_total\nx = compute_total(2, 3)\n"},
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertEqual(res["weights"], 0)
        self.assertTrue(res["def_use_lines"])
        self.assertIn("evolib", res)

    def test_p4_hybrid_computer_use_channels_and_staleness_guard(self) -> None:
        loop = get_ucb_osv_loop()
        # Channel 1: Programmatic CLI shortcut
        c1 = loop.run_unified_task("gui", {"instruction": "run command `ls -la /tmp && echo OK`"})
        self.assertEqual(c1["channel"], "PROGRAMMATIC_CLI")
        self.assertEqual(c1["actions"][0]["type"], "SHELL")
        self.assertEqual(c1["weights"], 0)

        # Channel 2: Batched Semantic AX-Diff + Staleness Guard
        a11y = (
            '<desktop><frame name="App">'
            '<text name="Username" editable="true" x="10" y="20" w="100" h="20"/>'
            '<push-button name="Login" x="10" y="60" w="80" h="24"/>'
            "</frame></desktop>"
        )
        c2 = loop.run_unified_task(
            "gui",
            {
                "instruction": "fill 'alice' into Username and click Login",
                "accessibility_tree": a11y,
            },
        )
        self.assertEqual(c2["channel"], "BATCHED_AX_DIFF")
        self.assertEqual([a["type"] for a in c2["actions"]], ["CLICK", "TYPE", "CLICK"])
        c2_stale = loop.run_unified_task(
            "gui",
            {
                "instruction": "fill 'alice' into Username and click Login",
                "accessibility_tree": a11y,
                "expected_a11y_digest": "0000000000000000",
            },
        )
        self.assertTrue(c2_stale["stale"])
        self.assertEqual(c2_stale["channel"], "STALENESS_GUARD_REOBSERVE")

    def test_p5_datalog_pageindex_csp_evolib_and_harvested(self) -> None:
        from canonical.runtime.jit_domain_compiler_v1 import EvoLibConsolidator

        loop = get_ucb_osv_loop()
        kb_res = loop.run_unified_task(
            "knowledge",
            {
                "documents": {"arch.md": "# Spine\n## EGraph\nEquality saturation unifies Datalog and congruence.\n"},
                "facts": [("calls", "core", "c99"), ("calls", "c99", "zbdd")],
                "rules": [(("reach", "?X", "?Z"), [("calls", "?X", "?Y"), ("calls", "?Y", "?Z")]), (("reach", "?X", "?Y"), [("calls", "?X", "?Y")])],
                "query": "Datalog congruence",
                "query_rel": "reach",
                "query_pattern": ["core", None],
            },
        )
        self.assertEqual(kb_res["weights"], 0)
        self.assertGreaterEqual(kb_res["derived_added"], 3)
        self.assertTrue(kb_res["sections"])
        derived_targets = {row[0][2] for row in kb_res["derived"]}
        self.assertEqual(derived_targets, {"c99", "zbdd"})

        lin_res = loop.run_unified_task(
            "csp",
            {"equations": [({"x": 2, "y": 3}, 12), ({"x": 1, "y": -1}, 1)]},
        )
        self.assertTrue(lin_res["solved"])
        self.assertEqual(lin_res["solution"], {"x": 3, "y": 2})

        csp_res = loop.run_unified_task(
            "csp",
            {
                "domains": {"a": [1, 2, 3], "b": [1, 2, 3]},
                "predicates": [(["a", "b"], lambda a, b: a < b and a + b == 5)],
            },
        )
        self.assertTrue(csp_res["solved"])
        self.assertEqual(csp_res["solution"], {"a": 2, "b": 3})

        au = EvoLibConsolidator.anti_unify_ast_pair("return x + 1", "return y + 1")
        self.assertIsNotNone(au)
        self.assertIn("__HOLE_0__", au)

        harv = loop.run_unified_task("harvested", {"list": True})
        self.assertGreater(harv["count"], 500)
        self.assertEqual(harv["weights"], 0)

    def test_iter2_full_organ_unification_c_nl_arc_and_hcu(self) -> None:
        loop = get_ucb_osv_loop()
        # 1. All 32 unified zero-weight organs ready (including 10 awakened dormant organs)
        inv = loop.unified_organ_inventory()
        self.assertEqual(inv["ready_count"], 43)
        self.assertEqual(inv["total_organs"], 43)

        # 2. Native C repair without Makefile + NO_TESTS_PROVIDED guard
        no_test = loop.run_unified_task("swe", {"source": "def f(x): return x\n"})
        self.assertEqual(no_test["status"], "NO_TESTS_PROVIDED")

        r_c = loop.run_unified_task(
            "swe",
            {
                "source": "int clamp(int x, int lo, int hi) { return x < lo ? lo : x; }",
                "tests": "assert(clamp(15, 0, 10) == 10); assert(clamp(-3, 0, 10) == 0); assert(clamp(5, 0, 10) == 5);",
                "language": "c",
            },
        )
        self.assertEqual(r_c["status"], "REPAIRED")
        self.assertEqual(r_c["repair_mode"], "c_ternary_upper_clamp")

        # 3. Dict-list accumulator + NaryDag registration + NL issue-to-test repair
        r_gb = loop.run_unified_task(
            "swe",
            {
                "source": "def group_by(items, key_fn):\n    out = {}\n    for x in items:\n        out[key_fn(x)] = x\n    return out\n",
                "tests": "assert group_by(['aa', 'ab', 'bc'], lambda s: s[0]) == {'a': ['aa', 'ab'], 'b': ['bc']}\n",
            },
        )
        self.assertEqual(r_gb["status"], "REPAIRED")
        self.assertTrue(r_gb.get("nary_estitch_saved"))

        r_nl = loop.run_unified_task(
            "swe",
            {
                "source": "def parse_port(s):\n    return int(s)\n",
                "issue": "parse_port crashes on empty string or whitespace; return None when invalid or out of 1..65535 range",
            },
        )
        self.assertEqual(r_nl["status"], "REPAIRED")

        # 4. Datalog dict rule + tuple query + InfiniGramFMIndex hits
        kb_res = loop.run_unified_task(
            "knowledge",
            {
                "documents": {"kb.md": "Datalog stratification and congruence closure eliminate redundant search."},
                "facts": [("in_team", "alice", "berlin")],
                "rules": [{"head": ("has_badge", "?X"), "body": [("in_team", "?X", "berlin")]}],
                "query": ("has_badge", "alice"),
            },
        )
        self.assertTrue(kb_res["derived"])
        self.assertEqual(kb_res["derived"][0][0], ("has_badge", "alice"))

        # 5. Single-click HCU AX targeting + Petri guard
        gui = loop.run_unified_task(
            "gui",
            {
                "instruction": "Click the Export CSV button",
                "accessibility_tree": '<desktop><button name="Save Draft" x="10" y="10" w="80" h="24"/><button name="Export CSV" x="120" y="10" w="90" h="24"/></desktop>',
            },
        )
        self.assertEqual(gui["channel"], "BATCHED_AX_DIFF")
        self.assertTrue(gui["petri_guarded"])
        self.assertEqual(gui["actions"][0]["type"], "CLICK")
        self.assertEqual((gui["actions"][0]["x"], gui["actions"][0]["y"]), (165, 22))

        # 6. ARC OE arithmetic progression ray with stop-marker recolor
        g_ar = [
            [1, 0, 0, 1, 0, 0, 0],
            [0, 0, 0, 0, 0, 0, 0],
            [9, 0, 9, 0, 0, 0, 6],
            [8, 8, 0, 0, 0, 3, 0],
        ]
        y_ar = [
            [1, 0, 0, 1, 0, 0, 1],
            [0, 0, 0, 0, 0, 0, 0],
            [6, 0, 6, 0, 6, 0, 6],
            [3, 3, 3, 3, 3, 3, 0],
        ]
        ar_res = synthesize_arc_oe_program([(g_ar, y_ar)], budget_ms=150.0)
        self.assertIsNotNone(ar_res)
        self.assertEqual(ar_res[0], "ARITHMETIC_LATTICE_RAY_FILL")

    def test_iter3_43_organs_math_hle_sokoban_canvas_and_arc(self) -> None:
        loop = get_ucb_osv_loop()
        # 1. Implicit math prose, CRT, quadratic, combinatorics
        m1 = loop.run_unified_task("math", {"prompt": "2x + 3y = 12, x - y = 1"})
        self.assertTrue(m1["solved"])
        self.assertEqual(m1["solution"], {"x": 3, "y": 2})

        m_crt = loop.run_unified_task("math", {"prompt": "Find x where x ≡ 2 (mod 3), x ≡ 3 (mod 5), x ≡ 2 (mod 7)"})
        self.assertTrue(m_crt["solved"])
        self.assertEqual(m_crt["value"], 23)

        m_q = loop.run_unified_task("math", {"prompt": "x^2 - 5x + 6 = 0"})
        self.assertTrue(m_q["solved"])
        self.assertEqual(m_q["roots"], [2, 3])

        m_c = loop.run_unified_task("math", {"prompt": "C(10, 3) + 5!"})
        self.assertTrue(m_c["solved"])
        self.assertEqual(m_c["value"], 240)

        # 2. HLE / OpenViking L0/L1/L2 + Graphify AST-KG
        kb_r = loop.run_unified_task(
            "hle",
            {
                "documents": {"spine.md": "# Spine\n## Supercompiler\nReaComp compiles reasoning traces into reusable symbolic solvers.\n"},
                "repo_files": {"a.py": "def helper(x): return x + 1\ndef main(x): return helper(x)\n"},
                "query": "ReaComp symbolic solvers",
                "query_rel": "calls",
                "query_pattern": ["a.py:main", None],
            },
        )
        self.assertTrue(kb_r["sections"])
        self.assertIn("l0_abstract", kb_r["sections"][0])
        self.assertEqual(kb_r["derived"][0][0], ("calls", "a.py:main", "helper"))
        self.assertGreaterEqual(kb_r["ast_kg"]["edges"], 1)

        # 3. ARC-3 multi-object Sokoban push + prediction
        a3 = loop.run_unified_task(
            "arc3",
            {
                "world_id": "iter3_sokoban",
                "grid": [[0, 2, 3, 0, 4]],
                "action": "right",
                "next_grid": [[0, 0, 2, 3, 4]],
                "predict_action": "right",
            },
        )
        self.assertEqual(a3["pushable_colors"], [3])
        self.assertEqual(a3["predicted_grid"], [[0, 0, 2, 3, 4]])

        # 4. Pure-Canvas RGB blob grounding + BrowserCDP channel
        rgb = [[[255, 255, 255] for _ in range(20)] for _ in range(20)]
        for r in range(5, 9):
            for c in range(12, 16):
                rgb[r][c] = [230, 30, 30]
        g_blob = loop.run_unified_task(
            "gui",
            {
                "instruction": "Click the red stop icon on the canvas",
                "accessibility_tree": "<desktop><canvas x='0' y='0' w='20' h='20'/></desktop>",
                "rgb_grid": rgb,
            },
        )
        self.assertEqual(g_blob["channel"], "CANVAS_VISUAL_BLOB")
        self.assertEqual((g_blob["actions"][0]["x"], g_blob["actions"][0]["y"]), (14, 6))

        g_cdp = loop.run_unified_task(
            "gui",
            {
                "instruction": "Click Export PDF",
                "cdp_endpoint": "http://127.0.0.1:9222",
                "cdp_targets": [{"label": "Export PDF", "x": 310, "y": 42, "selector": "#export-pdf"}],
            },
        )
        self.assertEqual(g_cdp["channel"], "BROWSER_CDP")
        self.assertEqual((g_cdp["actions"][0]["x"], g_cdp["actions"][0]["y"]), (310, 42))

        # 5. ARC OE N-ary majority panel fold & block unscale
        g_np = [
            [1, 0, 5, 1, 0, 5, 0, 1],
            [0, 1, 5, 0, 0, 5, 0, 0],
        ]
        y_np = [
            [9, 0],
            [0, 0],
        ]
        np_res = synthesize_arc_oe_program([(g_np, y_np)], budget_ms=150.0)
        self.assertIsNotNone(np_res)
        self.assertEqual(np_res[0], "PANEL_BOOL(majority,c=9)")


if __name__ == "__main__":
    unittest.main()
