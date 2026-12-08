"""Phase AX verification suite — zero neural weights, $0.00, zero new `re.*`.

Covers AX1 (causal prequential online systematic edits, unified 4-stage repair
pipeline bridging dormant `swe_kernel` engines, aggregate-only 23/5 fail-to-pass
split), AX2 (deleted literal prose-to-IO branches + `p56` lossless compiled matcher
and memoized flex-slot detection), AX3 (multi-hop incremental DBSP/Z-set/NARS fact
consolidation & selective forgetting), AX4 (general Python Incorrectness Logic rules
lifting `historical_repair_projects_v1` `isl_near_fault` 0/4 -> 4/4 and `alpha_hit`
2/4 -> 4/4), and AX5 (`UnifiedInteractiveWorldLoop`).
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import ISLBiAbductionEngine
from canonical.runtime.unified_zero_weight_core_p56_v1 import (
    _rewrite_with_macros_batch,
    expand_term,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1 as Core


class TestPhaseAXUnification(unittest.TestCase):
    # --- AX1: Unified Repair & Strictly Causal Online Learning ---

    def test_01_systematic_edit_corpus_causal_online_beats_static(self) -> None:
        s_off = Core.evaluate_systematic_edit_corpus(causal_online=False, use_blue_pencil=False)
        s_on = Core.evaluate_systematic_edit_corpus(causal_online=True, use_blue_pencil=True)
        self.assertEqual(s_off["test_hunks"], s_on["test_hunks"])
        self.assertEqual(s_on["test_hunks"], 97)
        self.assertTrue(s_on["chronological_split"])
        self.assertTrue(s_on["causal_online"])
        # Online causal updates must strictly grow template bank AFTER predictions
        self.assertGreater(s_on["unique_alpha_templates"], s_on["initial_train_templates"])
        self.assertGreater(s_on["exact_hits"], s_off["exact_hits"])
        self.assertGreaterEqual(s_on["alpha_hits"], s_off["alpha_hits"])
        self.assertGreater(s_on["blue_pencil_rules"], 0)
        self.assertEqual(s_on["weights"], 0)

    def test_02_unified_repair_pipeline_wires_all_stages_and_dormant_engines(self) -> None:
        src = (
            "from itertools import islice\n"
            "def take_rest(seq, count):\n"
            "    val = legacy_norm(count)\n"
            "    return list(islice(seq, count - 1))\n"
        )
        res = Core.run_unified_repair_pipeline(
            src,
            target_lines=[4],
            edit_examples=[("val = legacy_norm(count)", "val = modern_norm(count)")],
            top_k=12,
            use_cmix_rerank=True,
        )
        self.assertEqual(res["weights"], 0)
        self.assertGreaterEqual(res["isl_triples"], 1)
        self.assertGreater(res["ast_sites_extracted"], 0)
        self.assertGreater(res["repo_idiom_entries"], 0)
        self.assertTrue(res["egraph_canon_available"])
        self.assertEqual(res["blue_pencil_edits_applied"], 1)
        self.assertTrue(res["used_cmix_c99"])
        self.assertTrue(res["drift_gate_ready"])
        for req in (
            "ISLBiAbductionEngine",
            "angelic_lens_cow_repair_v1",
            "metamorphic_habitation_zipper_v1",
            "first_principles_mental_cegis_v1",
            "UnifiedAddSynthesizer",
            "BluePencilEditLearner",
            "cmix_adaptive_bits_c99",
            "canonical_memory_crystallizer_v1.DualDriftDetector",
        ):
            self.assertIn(req, res["organs_invoked"])
        # Confirm real cmix bpb values (not hardcoded fallback 4.0)
        bpbs = {c["cmix_bpb"] for c in res["candidates"]}
        self.assertGreater(len(bpbs), 1)
        stmts = [c["stmt"] for c in res["candidates"]]
        self.assertIn("val = modern_norm(count)", stmts[:3])
        self.assertTrue(any("count < 1" in s for s in stmts[:4]))

    def test_03_fail_to_pass_28_split_aggregate_only_no_blind_disclosure(self) -> None:
        res = Core.evaluate_fail_to_pass_28_split()
        self.assertTrue(res["exists"])
        self.assertEqual(res["total"], 28)
        self.assertEqual(res["dev_aggregate"]["total"], 23)
        self.assertEqual(res["blind_aggregate"]["total"], 5)
        self.assertFalse(res["blind_rows_disclosed"])
        self.assertEqual(res["weights"], 0)
        # Ensure no individual SHA, repo name, or file path leaks into output
        txt = repr(res)
        self.assertNotIn("sha", txt.lower())
        self.assertNotIn(".py", txt.lower())

    # --- AX2: Dead Prose Deletion & Compiled Lossless p56 Rewriter ---

    def test_04_dead_prose_literal_branches_deleted(self) -> None:
        src = Path("canonical/runtime/_zw_swe_terminal_ui.py").read_text(encoding="utf-8")
        # Deleted literal single-word lookup checks must stay gone
        for dead in (
            '"is negative" in low',
            '"absolute value" in low',
            '"is even" in low',
            '"is odd" in low',
        ):
            self.assertNotIn(dead, src)

    def test_05_p56_compiled_linear_matcher_collision_proof_and_lossless(self) -> None:
        # Include literal "=" tuple atoms to verify `_LIT_TAG_P56 = object()` never collides
        t_eq = ("BinOp", ("=",), ("Name", "x"), ("Const", "1"))
        t_add = ("BinOp", ("+",), ("Name", "a"), ("Name", "b"))
        pat = ("BinOp", "$0", "$1", "$2")
        macros = {"@M0": pat}
        rewritten, counts = _rewrite_with_macros_batch([t_eq, t_add], [(pat, "@M0", 3)])
        self.assertEqual(counts["@M0"], 2)
        self.assertEqual(expand_term(rewritten[0], macros), t_eq)
        self.assertEqual(expand_term(rewritten[1], macros), t_add)

    # --- AX3: Multi-Hop Memory Conflict Resolution & Selective Forgetting ---

    def test_06_multihop_conflict_universal_retract_and_migration(self) -> None:
        res = Core.consolidate_incremental_facts(
            [
                "alice is on core team",
                "bob is on core team",
                "carol is on infra team",
                "alice has token prod_a",
                "bob has token prod_b",
                "carol has token prod_c",
                "core is in nyc",
                "nyc.tz = EST",
                "infra is in berlin",
                "berlin.tz = CET",
                "nobody on core has token",
                "core moved from nyc to tokyo",
                "tokyo.tz = JST",
            ],
            [
                "alice.token",
                "bob.token",
                "carol.token",
                {"start": "alice", "hops": ["team", "city", "tz"]},
                {"start": "carol", "hops": ["team", "city", "tz"]},
            ],
        )
        ans = res["answers"]
        self.assertEqual(ans[0]["status"], "UNCERTAIN__ABSENCE_WITNESS")
        self.assertEqual(ans[1]["status"], "UNCERTAIN__ABSENCE_WITNESS")
        self.assertEqual(ans[2]["status"], "PRESENT")
        self.assertEqual(ans[2]["value"], "prod_c")
        self.assertEqual(ans[3]["status"], "PRESENT")
        self.assertEqual(ans[3]["value"], "JST")
        self.assertEqual(ans[4]["status"], "PRESENT")
        self.assertEqual(ans[4]["value"], "CET")
        self.assertGreaterEqual(res["universal_cascades"], 2)
        self.assertGreaterEqual(res["conflicts_resolved"], 1)
        self.assertGreater(res["bitemporal_current_count"], 0)
        self.assertEqual(res["weights"], 0)

    def test_07_out_of_order_serial_supersession_and_derived_cascade(self) -> None:
        res = Core.consolidate_incremental_facts(
            [
                {"serial": 5, "key": "svc.host", "value": "h_new"},
                {"serial": 1, "key": "svc.host", "value": "h_old"},
                {"serial": 3, "key": "svc.port", "value": 8443},
                {"serial": 2, "key": "svc.host", "value": "h_mid"},
                {"serial": 6, "op": "retract", "key": "svc.port"},
            ],
            ["svc.host", "svc.port", "svc.endpoint"],
            derived_rules=[
                ("svc.endpoint", ("svc.host", "svc.port"), lambda d: f"{d['svc.host']}:{d['svc.port']}"),
            ],
        )
        self.assertEqual(res["answers"][0]["value"], "h_new")
        self.assertEqual(res["answers"][1]["status"], "UNCERTAIN__ABSENCE_WITNESS")
        # Derived endpoint MUST cascade-retract automatically when svc.port is retracted!
        self.assertEqual(res["answers"][2]["status"], "UNCERTAIN__ABSENCE_WITNESS")

    def test_08_scaled_50_entity_multihop_conflict_exact_100pct(self) -> None:
        chunks = []
        queries = []
        expected = []
        for i in range(50):
            grp = f"g{i % 5}"
            chunks.append({"serial": i + 1, "op": "member", "entity": f"u{i}", "group": grp})
            chunks.append({"serial": 100 + i, "key": f"u{i}.badge", "value": f"b{i}"})
        for g in range(5):
            chunks.append({"serial": 200 + g, "key": f"g{g}.region", "value": f"old_r{g}"})
            chunks.append({"serial": 300 + g, "key": f"g{g}.region", "value": f"new_r{g}"})
            chunks.append({"serial": 400 + g, "key": f"new_r{g}.sla", "value": f"tier{g}"})
        # Universal revoke badges on group g2 + retract g4.region
        chunks.append({"serial": 500, "op": "universal_retract", "group": "g2", "attr": "badge"})
        chunks.append({"serial": 501, "op": "retract", "key": "g4.region"})
        for i in range(50):
            g = i % 5
            queries.append(f"u{i}.badge")
            expected.append(None if g == 2 else f"b{i}")
            queries.append({"start": f"u{i}", "hops": ["team", "region", "sla"]})
            expected.append(None if g == 4 else f"tier{g}")
        res = Core.consolidate_incremental_facts(chunks, queries)
        got = [a["value"] if a["status"] == "PRESENT" else None for a in res["answers"]]
        self.assertEqual(got, expected)

    # --- AX4: General Python Incorrectness Logic Rules ---

    def test_09_isl_general_islice_unsigned_capacity_and_range_table_no_fp(self) -> None:
        isl = ISLBiAbductionEngine()
        bad_islice = "from itertools import islice\ndef f(it, k):\n    return list(islice(it, k - 1))\n"
        ok_islice = "from itertools import islice\ndef f(it, k):\n    if k < 1:\n        raise ValueError('k')\n    return list(islice(it, k - 1))\n"
        r_bad = isl.analyze_source(bad_islice, verify_witnesses=False)
        r_ok = isl.analyze_source(ok_islice, verify_witnesses=False)
        self.assertTrue(any("islice" in t["reason"] for t in r_bad["triples"]))
        self.assertFalse(any("islice" in t["reason"] for t in r_ok["triples"]))

        bad_cap = "def chk(v, bits):\n    if v < 0:\n        raise ValueError\n    if v > 2 ** bits:\n        raise ValueError\n"
        ok_cap = "def chk(v, bits):\n    if v < 0:\n        raise ValueError\n    if v >= 2 ** bits:\n        raise ValueError\n"
        self.assertTrue(any("pow2" in t["reason"] for t in isl.analyze_source(bad_cap, verify_witnesses=False)["triples"]))
        self.assertFalse(any("pow2" in t["reason"] for t in isl.analyze_source(ok_cap, verify_witnesses=False)["triples"]))

        bad_tbl = "def fmt(x, tbl):\n    for (lo, s0), (hi, s1) in tbl:\n        if x <= hi:\n            break\n    return s0\n"
        ok_tbl = "def fmt(x, tbl):\n    for (lo, s0), (hi, s1) in tbl:\n        if x < hi:\n            break\n    return s0\n"
        self.assertTrue(any("range_table" in t["reason"] for t in isl.analyze_source(bad_tbl, verify_witnesses=False)["triples"]))
        self.assertFalse(any("range_table" in t["reason"] for t in isl.analyze_source(ok_tbl, verify_witnesses=False)["triples"]))

    def test_10_historical_repair_projects_isl_4_of_4_and_alpha_4_of_4(self) -> None:
        hr = Core.evaluate_historical_repair_fixtures(run_upstream_tests=True)
        self.assertEqual(hr["total_cases"], 4)
        self.assertEqual(hr["before_fail_count"], 4)
        self.assertEqual(hr["after_pass_count"], 4)
        self.assertEqual(hr["isl_near_fault_count"], 4)
        self.assertEqual(hr["proposal_alpha_hit_count"], 4)
        self.assertEqual(hr["weights"], 0)

    # --- AX5: Persistent Unified Interactive World Loop ---

    def test_11_interactive_world_loop_perceive_learn_plan_history_webmcp_lsharp(self) -> None:
        wl = Core.build_interactive_world_loop()
        wl.register_object_model("L_tile", {(0, 0): "A", (1, 0): "B", (0, 1): "C"})
        wl.register_object_model("I_tile", {(0, 0): "A", (1, 0): "B", (2, 0): "C"})
        # 90-degree rotated query patch
        perc = wl.perceive_patches([[((0, 0), "A"), ((0, 1), "B"), ((-1, 0), "C")]])
        self.assertEqual(perc["predicted"], "L_tile")

        s0 = {("at", "r1", "a"), ("locked", "d1"), ("has_key", "r1")}
        s1 = {("at", "r1", "a"), ("open", "d1"), ("has_key", "r1")}
        s2 = {("at", "r1", "b"), ("open", "d1"), ("has_key", "r1")}
        wl.observe_transition(s0, ("unlock", ("r1", "d1")), s1, obj_types={"r1": "agent", "d1": "door", "a": "room", "b": "room"})
        wl.observe_transition(s1, ("move", ("r1", "d1", "a", "b")), s2, reward=1.0)
        plan = wl.plan_to_goal(s0, {("at", "r1", "b")}, ["r1", "d1", "a", "b"])
        self.assertTrue(plan.get("found") or plan.get("solved"))
        self.assertEqual(len(plan["plan"]), 2)
        self.assertEqual(len(wl.query_history(added_pred="open")), 1)
        self.assertEqual(len(wl.query_history(action_name="move")), 1)

        # WebMCP tool compile + validate
        html = '<form toolname="search_docs" tooldescription="Search"><input name="q" type="text" required></form>'
        comp = wl.compile_web_tools(html_source=html)
        self.assertGreaterEqual(len(comp["tools"]), 1)
        tname = comp["tools"][0]["name"]
        self.assertTrue(wl.validate_tool_call(tname, {"q": "dbsp"})["valid"])
        self.assertFalse(wl.validate_tool_call(tname, {})["valid"])

        # L# apartness black-box reactive parity Mealy machine inside same loop
        def _parity_mealy(w):
            st = 0
            out = []
            for x in w:
                if x == "a":
                    st ^= 1
                out.append(st)
            return out

        auto = wl.learn_reactive_automaton(["a", "b"], _parity_mealy)
        n_st = auto.get("n_states", auto.get("num_states", len(auto.get("states", ()))))
        self.assertEqual(n_st, 2)

    # --- AX6: Zero-regex & Zero-weight governance on unified kernel ---

    def test_12_zero_regex_imports_in_core_and_phase_as(self) -> None:
        for rel in (
            "canonical/runtime/unified_zero_weight_core_v1.py",
            "canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py",
        ):
            tree = ast.parse(Path(rel).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    self.assertFalse(any(a.name == "re" for a in node.names), rel)
                elif isinstance(node, ast.ImportFrom):
                    self.assertNotEqual(node.module, "re", rel)


if __name__ == "__main__":
    unittest.main()
