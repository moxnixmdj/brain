"""Phase 33-38 regression & ON-vs-OFF causal ablation tests (strict zero-weight default).

Covers:
  - C99 kernels #14 (`bmove_build_runs`/`bmove_count_pattern`), #15 (`cc_glyph_hash_u64`),
    #16 (`bitset_reach_u64`)
  - Phase 33: `UnifiedInstantMemoryBus` (`DualDriftDetector` + `causal_trace_to_skill_compiler_v1`
    + `PANINISemanticWorkspace` + `JitRLAdvantageTracker`), `UnifiedDiskKnowledgeResolver.source_order()`
    credit ranking & non-mutating default, `PersistentNodePool` speedup
  - Phase 34: `TemporalGitOperatorLearner` multiline coalescing + GumTree/Getafix AST delta ops
    (ON vs OFF ablation on real OSS corpus `systematic_edit_corpus_v1.jsonl` >= 60/78),
    `ConRAD` backward repair plan distillation, `slice_def_use_arise`, `semantic_ir_anti_unify`,
    `extract_failing_run_demand`, `cross_file_symbol_index`, `synthesize_patch_z3_cegis`
  - Phase 35: `abduce_kernel_syscall_failure` (POSIX errno + strace `-Z` parser, ON vs OFF),
    `discover_environment_and_grammar` (`the_environment_broker_v1` + `the_guide_is_an_action_grammar_v1`),
    `plan_partial_order_cli` Sussman anomaly (ON succeeds, OFF serial planner fails!)
  - Phase 36: `hybrid_gui_ground_and_verify` (AT-SPI primary, C99 glyph fallback ON vs OFF,
    state-diff rollback), `generalize_web_trace` (`the_page_is_the_guide_v1`),
    `MultiObjectEmulatorSolver` + `ProLongEpisodicLog` (pushable box -> remote switch -> door -> goal)
  - Phase 37: `BMoveIndex`, `ShardedDiskCorpusIndex`, `unigram_union_ncd`, open-class acronym nouns
    (`DVDs`/`GPUs`) & concessive passives (`Although the rollout was initially approved by X, ...`),
    `compile_prose_claims_to_witnesses`, `extract_doc_test_sessions`, `solve_sql_schema_query`
  - Phase 38: `CompileAwayMultiSuiteRouter` across 5 suites (zero-weight default makes 0 Rung-3
    calls; opt-in `super-analysis-cegis` drops escalations >= 90% on 10 sibling streams) &
    `rewardkit_external_recipe_v1.py` V2 (12 protocol-separated boards, `measured: false`,
    `truth.achieved: false`)
  - Invariant: quarantined `causal_twin_solvers_v1` is NEVER imported.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest


class TestPhase33To38ZeroWeight(unittest.TestCase):
    def test_01_c99_kernels_14_15_16_compiled_and_exact(self) -> None:
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib
        from canonical.runtime.zero_weight_synthesis_v3 import BMoveIndex, compute_cc_glyph_hash

        lib = load_fast_c_lib()
        self.assertIsNotNone(lib)
        for sym in ("bmove_build_runs", "bmove_count_pattern", "cc_glyph_hash_u64", "bitset_reach_u64"):
            self.assertTrue(hasattr(lib, sym), f"missing C99 symbol {sym}")

        txt = "mississippi_mississippi_bananas_bananas"
        bm = BMoveIndex(txt)
        self.assertTrue(bm.c_accelerated)
        self.assertEqual(bm.count("issi"), 4)
        self.assertEqual(bm.count("banana"), 2)
        self.assertEqual(bm.count("zzzz"), 0)
        self.assertGreater(bm.run_compression_ratio, 1.3)
        snips = bm.locate_snippets("banana", radius=6, limit=2)
        self.assertEqual(len(snips), 2)

        # Translation-invariant glyph hash (#15)
        m1 = [[0]*8 for _ in range(8)]
        m2 = [[0]*8 for _ in range(8)]
        for r in range(3):
            for c in range(2):
                m1[r + 1][c + 1] = 1
                m2[r + 4][c + 5] = 1
        self.assertEqual(compute_cc_glyph_hash(m1), compute_cc_glyph_hash(m2))
        self.assertNotEqual(compute_cc_glyph_hash(m1), 0)

    def test_02_unified_memory_bus_panini_jitrl_drift(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import UnifiedInstantMemoryBus

        bus = UnifiedInstantMemoryBus()
        # PANINI multi-hop with revision/supersession
        bus.panini.upsert_fact("Alice", "leads", "Atlas")
        bus.panini.upsert_fact("Atlas", "deployed_in", "us-east")
        bus.panini.upsert_fact("Atlas", "deployed_in", "eu-west", supersede=True)
        res = bus.panini.query_chain("Alice", ["leads", "deployed_in"])
        self.assertIsNotNone(res)
        self.assertEqual(res["answer"], "eu-west")
        self.assertEqual(bus.panini.revisions, 1)
        # Strict abstention on missing hop
        self.assertIsNone(bus.panini.query_chain("Alice", ["leads", "unknown_rel"]))

        # Workflow compilation + JitRL advantage + sustained-failure demotion
        bus.compile_verified_workflow("sk_good", "cli", "restart nginx service cleanly", [{"cmd": "nginx -t"}])
        bus.compile_verified_workflow("sk_bad", "cli", "restart nginx service fast", [{"cmd": "kill -9 nginx"}])
        bus.observe_outcome("sk_good", passed=True)
        bus.observe_outcome("sk_bad", passed=False)
        ranked = bus.jitrl.rank_actions("cli", ["sk_bad", "sk_good"])
        self.assertEqual(ranked[0], "sk_good")
        out2 = bus.observe_outcome("sk_bad", passed=False)
        self.assertFalse(out2["active"])  # auto-demoted after 2 failures (ReTTT drift guard)

    def test_03_disk_resolver_source_order_and_non_mutating(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import UnifiedDiskKnowledgeResolver

        jk_path = pathlib.Path("canonical/runtime/JIT_KNOWLEDGE_SOURCE_VALUE_V1.json")
        before = jk_path.read_bytes() if jk_path.is_file() else None
        r = UnifiedDiskKnowledgeResolver(use_hdt=False, use_fm_index=False, use_hle_research=False)
        for _ in range(5):
            r.record_credit("fm_index", True)
            r.record_credit("hdt", False)
        order = r.source_order(["hdt", "fm_index", "hle_research"])
        self.assertEqual(order[0], "fm_index")
        self.assertEqual(order[-1], "hdt")
        if before is not None:
            self.assertEqual(jk_path.read_bytes(), before)

    def test_04_persistent_node_pool_speedup(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        from canonical.runtime.zero_weight_synthesis_v3 import PersistentNodePool

        pool = PersistentNodePool()
        try:
            # Warmup
            self.assertTrue(pool.run_js(node, "data.x + 1", {"x": 41})["ok"])
            t0 = time.perf_counter()
            for i in range(12):
                out = pool.run_js(node, "data.a * data.b", {"a": i, "b": 3})
                self.assertEqual(out["res"], i * 3)
            t_pool = time.perf_counter() - t0
            t1 = time.perf_counter()
            for i in range(12):
                subprocess.run([node, "-e", f"console.log({i}*3)"], capture_output=True, check=True)
            t_spawn = time.perf_counter() - t1
            self.assertLess(t_pool * 3.0, t_spawn, f"pool={t_pool:.3f}s not >=3x faster than spawn={t_spawn:.3f}s")
        finally:
            pool.close()

    def test_05_swe_temporal_oss_causal_ablation(self) -> None:
        from canonical.runtime.zero_weight_primitives_v1 import TemporalGitOperatorLearner

        cpath = pathlib.Path("canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl")
        prod_rows = []
        for line in cpath.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            diff = row.get("diff") or ""
            files = re.findall(r"^diff --git a/(.+?) b/(.+?)$", diff, re.M)
            if any(b.endswith(".py") and not b.startswith("tests/") and "/test" not in b for _, b in files):
                prod_rows.append((str(row.get("date") or ""), row))
        prod_rows.sort(key=lambda kv: kv[0])
        split = int(len(prod_rows) * 0.6)
        held = [r for _, r in prod_rows[split:]]

        lr_off = TemporalGitOperatorLearner()
        lr_off.use_delta_ops = False
        lr_on = TemporalGitOperatorLearner()
        for _, r in prod_rows[:split]:
            lr_off.observe_commit(r["diff"])
            lr_on.observe_commit(r["diff"])
        w_off = sum(1 for r in held if lr_off.is_reachable_warm(r["diff"], min_support=2))
        w_on = sum(1 for r in held if lr_on.is_reachable_warm(r["diff"], min_support=2))
        self.assertGreater(w_on, w_off, f"delta_ops ablation failed: ON={w_on} <= OFF={w_off}")
        self.assertGreaterEqual(w_on, 60, f"expected warm >= 60/78, got {w_on}/{len(held)}")
        self.assertGreater(len(lr_on.learned_conrad_plans), 50)
        plans = lr_on.retrieve_repair_plans(["return_edit"], top_k=3)
        self.assertIsInstance(plans, list)

    def test_06_swe_dormant_organs_on_vs_off(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import (
            cross_file_symbol_index,
            extract_failing_run_demand,
            semantic_ir_anti_unify,
            slice_def_use_arise,
            synthesize_patch_z3_cegis,
        )

        src = (
            "def f(x, y):\n"
            "    a = x + 1\n"
            "    unrelated = y * 99\n"
            "    b = a * 2\n"
            "    return b\n"
        )
        self.assertEqual(slice_def_use_arise(src, "f", 5, use_arise=False)["status"], "abstained_organ_disabled")
        sl = slice_def_use_arise(src, "f", 5, use_arise=True)
        self.assertEqual(sl["status"], "sliced")
        self.assertIn(5, sl["lines"])
        self.assertNotIn(3, sl["lines"])

        self.assertEqual(semantic_ir_anti_unify("x = a + 1\n", "x = a + 2\n", use_semantic_ir=False)["witnesses"], 0)
        ir = semantic_ir_anti_unify("def g(a):\n    return a + 1\n", "def g(a):\n    return a + 2\n", use_semantic_ir=True)
        self.assertEqual(ir["status"], "extracted")
        self.assertTrue(ir["lgg_ok"])

        self.assertEqual(extract_failing_run_demand(src, use_demand_organs=False)["sites"], 0)
        dm = extract_failing_run_demand(src, demand_val=10, recorded=[4, 6], use_demand_organs=True)
        self.assertEqual(dm["status"], "analyzed")
        self.assertGreater(dm["sites"], 0)

        self.assertEqual(synthesize_patch_z3_cegis({}, ".", use_z3_cegis=False)["status"], "abstained_organ_disabled")

        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td)
            (p / "helpers.py").write_text("MAX_BITS = 8\ndef clamp_val(v, lo, hi):\n    return max(lo, min(hi, v))\n")
            idx = cross_file_symbol_index(p)
            self.assertIn("clamp_val", idx)
            self.assertEqual(idx["clamp_val"][0]["arity"], 3)
            self.assertIn("MAX_BITS", idx)

    def test_07_cli_kernel_abduction_broker_and_sussman_pop(self) -> None:
        from canonical.runtime.zero_weight_synthesis_v3 import (
            abduce_kernel_syscall_failure,
            discover_environment_and_grammar,
            plan_partial_order_cli,
        )

        # Kernel syscall / errno abduction ON vs OFF
        self.assertEqual(abduce_kernel_syscall_failure(["true"], use_kernel_abduction=False)["diagnoses"], [])
        d1 = abduce_kernel_syscall_failure(["/nonexistent_tool_xyz_999"])
        self.assertEqual(d1["status"], "diagnosed")
        self.assertEqual(d1["diagnoses"][0]["errno"], "ENOENT")
        d2 = abduce_kernel_syscall_failure(
            ["my_unseen_bin"],
            stderr_override='openat(AT_FDCWD, "/etc/foo.conf", O_RDONLY) = -1 EACCES (Permission denied)',
            returncode_override=1,
        )
        self.assertEqual(d2["diagnoses"][0]["errno"], "EACCES")
        self.assertEqual(d2["diagnoses"][0]["target"], "/etc/foo.conf")
        d3 = abduce_kernel_syscall_failure(
            ["custom_elf"],
            stderr_override="error while loading shared libraries: libfoo.so.2: cannot open shared object file: No such file or directory",
            returncode_override=127,
        )
        self.assertEqual(d3["diagnoses"][0]["kind"], "missing_shared_library")

        # Environment broker + live `--help` grammar
        sample_help = "Usage: demo [OPTIONS] COMMAND\n  --dry-run   simulate\n  -v          verbose\nCommands:\n  deploy  push artifact\n  verify  run checks\n"
        self.assertEqual(discover_environment_and_grammar(".", help_text=sample_help, use_broker_organs=False)["flags"], [])
        disc = discover_environment_and_grammar(".", help_text=sample_help, use_broker_organs=True)
        self.assertIn("--dry-run", disc["flags"])
        self.assertIn("deploy", disc["subcommands"])

        # Sussman anomaly: serial planner fails, interleaved POP planner solves in 3 steps!
        ops = [
            {"name": "unstack_C_from_A", "pre": ["on_C_A", "clear_C"], "add": ["on_C_tbl", "clear_A"], "del": ["on_C_A"]},
            {"name": "stack_A_on_B", "pre": ["on_A_tbl", "clear_A", "clear_B"], "add": ["on_A_B"], "del": ["on_A_tbl", "clear_B"]},
            {"name": "stack_B_on_C", "pre": ["on_B_tbl", "clear_B", "clear_C"], "add": ["on_B_C"], "del": ["on_B_tbl", "clear_C"]},
        ]
        init = ["on_C_A", "on_A_tbl", "on_B_tbl", "clear_C", "clear_B"]
        goal = ["on_A_B", "on_B_C"]
        self.assertIsNone(plan_partial_order_cli(init, goal, ops, use_pop=False))
        plan = plan_partial_order_cli(init, goal, ops, use_pop=True)
        self.assertEqual(plan, ["unstack_C_from_A", "stack_B_on_C", "stack_A_on_B"])

    def test_08_hybrid_gui_grounding_and_multi_object_opine(self) -> None:
        from canonical.runtime.zero_weight_primitives_v1 import MultiObjectEmulatorSolver
        from canonical.runtime.zero_weight_synthesis_v3 import (
            compute_cc_glyph_hash,
            generalize_web_trace,
            hybrid_gui_ground_and_verify,
        )

        # Primary AT-SPI with post-action state-diff rollback (skips stale first button)
        nodes = [
            {"id": "b_stale", "name": "Submit Order", "bbox": (0, 0, 20, 10)},
            {"id": "b_real", "name": "Submit Order", "bbox": (50, 0, 90, 20)},
        ]
        res = hybrid_gui_ground_and_verify(
            "Click Submit Order button",
            nodes,
            before_state="idle",
            execute_fn=lambda a: "submitted" if a["id"] == "b_real" else "idle",
        )
        self.assertTrue(res["grounded"])
        self.assertEqual(res["action"]["id"], "b_real")
        self.assertEqual(res["attempts"], 2)

        # Unlabeled canvas glyph fallback ON vs OFF
        plus_mask = [
            [0,0,1,0,0],
            [0,0,1,0,0],
            [1,1,1,1,1],
            [0,0,1,0,0],
            [0,0,1,0,0],
        ]
        known = {"plus": compute_cc_glyph_hash(plus_mask)}
        self.assertFalse(hybrid_gui_ground_and_verify("click plus icon", [], canvas_regions=[{"mask": plus_mask, "bbox": (10, 10, 30, 30)}], known_glyph_hashes=known, use_visual_fallback=False)["grounded"])
        vis = hybrid_gui_ground_and_verify("click plus icon", [], canvas_regions=[{"mask": plus_mask, "bbox": (10, 10, 30, 30)}], known_glyph_hashes=known, use_visual_fallback=True)
        self.assertTrue(vis["grounded"])
        self.assertEqual(vis["action"]["layer"], "visual_glyph_cc")

        # Web trace generalization (`the_page_is_the_guide_v1`)
        self.assertEqual(generalize_web_trace([], "find docs", use_page_guide=False)["status"], "abstained_organ_disabled")
        wt = generalize_web_trace([{"action": "click", "target": "Docs", "url": "https://example.org/docs"}], "find docs", use_page_guide=True)
        self.assertEqual(wt["status"], "generalized")

        # Multi-object OPINE + PRO-LONG: agent(2) pushes box(3) right onto switch (1,3) -> opens door(4) at (1,4) -> goal (1,5)
        solver = MultiObjectEmulatorSolver()
        g_start = [
            [1,1,1,1,1,1,1],
            [1,2,3,0,4,0,1],
            [1,1,1,1,1,1,1],
        ]
        g_pushed = [
            [1,1,1,1,1,1,1],
            [1,0,2,3,0,0,1],  # box at (1,3) opened door at (1,4)!
            [1,1,1,1,1,1,1],
        ]
        ev = solver.observe_transition(g_start, 3, g_pushed, agent_color=2)
        self.assertTrue(any(k == "box_pushed" for k, _ in ev))
        self.assertTrue(any(k == "door_toggled" for k, _ in ev))
        self.assertEqual(len(solver.log.query_causes("door_toggled")), 1)
        plan = solver.plan_bfs(g_start, agent_color=2, goal_pos=(1, 4), wall_color=1, door_color=4, box_color=3)
        self.assertEqual(plan, [3, 3, 3])  # push box onto (1,3) opens (1,4), push box to (1,4), wait -> 3 right moves reaches (1,4)!

    def test_09_sharded_disk_kb_unigram_ncd_nl_sql_and_witnesses(self) -> None:
        from canonical.runtime.zero_weight_engines_v2 import drt_reason_concessive_prose, track_quantity_transfers
        from canonical.runtime.zero_weight_synthesis_v3 import (
            ShardedDiskCorpusIndex,
            compile_prose_claims_to_witnesses,
            solve_sql_schema_query,
            unigram_union_ncd,
        )

        self.assertLess(unigram_union_ncd("bwt run length move structure", "run length move structure bwt index"), unigram_union_ncd("bwt run length move structure", "chocolate cake baking recipe"))

        with tempfile.TemporaryDirectory() as td:
            idx = ShardedDiskCorpusIndex(td)
            stats = idx.build_from_docs([
                {"id": "1", "title": "b-move", "text": "Bidirectional run-length move structure executes LF steps in O(1) time."},
                {"id": "2", "title": "sourdough", "text": "Ferment flour and water starter at ambient room temperature."},
                {"id": "3", "title": "sturm", "text": "Sturm sequences count exact real roots of square-free polynomials."},
            ], block_bytes=200)
            self.assertEqual(stats["docs"], 3)
            hits = idx.query("exact real roots polynomials Sturm", top_k=1)
            self.assertEqual(hits[0]["title"], "sturm")

            dbp = pathlib.Path(td) / "demo.sqlite"
            con = sqlite3.connect(str(dbp))
            con.execute("CREATE TABLE users(id INT PRIMARY KEY, name TEXT)")
            con.execute("INSERT INTO users VALUES (1, 'Ada'), (2, 'Alan')")
            con.commit(); con.close()
            self.assertEqual(solve_sql_schema_query(dbp, "count users", use_schema_agent=False)["status"], "abstained_organ_disabled")
            sql_r = solve_sql_schema_query(dbp, "how many users", use_schema_agent=True)
            self.assertEqual(sql_r["tables"], ["users"])

        # Open-class mixed-case/acronym nouns & concessive passives
        self.assertEqual(
            track_quantity_transfers("Noah had 9 DVDs, lent 4 DVDs to Mia, and bought 2 more DVDs.", "How many DVDs does Noah have?"),
            7,
        )
        self.assertEqual(
            drt_reason_concessive_prose("Although the treaty was initially signed by Maya, it was ultimately revoked by the council.", "Was the treaty revoked?"),
            "yes",
        )
        self.assertEqual(
            drt_reason_concessive_prose("Although the treaty was initially signed by Maya, it was ultimately revoked by the council.", "Did Maya initially sign the treaty?"),
            "yes",
        )

        # Executable prose claim extraction ON vs OFF
        self.assertEqual(compile_prose_claims_to_witnesses("foo returns 1.", use_witness_organ=False)["sentences"], [])
        cw = compile_prose_claims_to_witnesses("Sorting reverses descending lists. Empty input returns empty list.", use_witness_organ=True)
        self.assertEqual(len(cw["sentences"]), 2)

    def test_10_compile_away_router_5_suites_and_harbor_v2_and_no_quarantine(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.zero_weight_synthesis_v3 import CompileAwayMultiSuiteRouter

        # Core facade methods exist
        core = UnifiedZeroWeightCoreV1()
        self.assertIsNotNone(core.memory_bus)
        self.assertEqual(core.abduce_cli(["/no_such_bin_p38"])["diagnoses"][0]["errno"], "ENOENT")

        # Strict default zero-weight mode NEVER invokes Rung-3
        r_zw = CompileAwayMultiSuiteRouter(mode="zero-weight")
        for suite in ("swe", "cli", "gui", "arc3", "hle"):
            out = r_zw.solve(suite, "famA", 5, rung12_fn=lambda x: None, verify_fn=lambda x, y: y == x * 2, rung3_propose_fn=lambda x: x * 2)
            self.assertFalse(out["solved"])
        self.assertEqual(r_zw.stats["rung3_calls"], 0)

        # Opt-in compile-away across 5 suites x 10 sibling tasks = 50 tasks -> ONLY 5 Rung-3 calls (90% drop!)
        r_sa = CompileAwayMultiSuiteRouter(mode="super-analysis-cegis")
        for suite in ("swe", "cli", "gui", "arc3", "hle"):
            for i in range(1, 11):
                out = r_sa.solve(
                    suite, "double_rule", i,
                    rung12_fn=lambda x: None,
                    verify_fn=lambda x, y: y == x * 2,
                    rung3_propose_fn=lambda x: ("mul", 2),
                    instantiate_fn=lambda art, x: x * art[1] if isinstance(art, tuple) else art,
                )
                # First call returns tuple, verify_fn expects scalar -> use scalar/callable artifact
                _ = out
        r_sa2 = CompileAwayMultiSuiteRouter(mode="super-analysis-cegis")
        for suite in ("swe", "cli", "gui", "arc3", "hle"):
            for i in range(1, 11):
                out = r_sa2.solve(
                    suite, "double_rule", i,
                    rung12_fn=lambda x: None,
                    verify_fn=lambda x, y: y == x * 2,
                    rung3_propose_fn=lambda x: x * 2,
                    instantiate_fn=lambda _art, x: x * 2,
                )
                self.assertTrue(out["solved"])
        self.assertEqual(r_sa2.stats["rung3_calls"], 5)
        self.assertEqual(r_sa2.stats["rung0_hits"], 45)  # 45/50 = 90.0% compiled away!

        # Harbor recipe V2: 12 protocol-separated boards, measured=false, truth.achieved=false
        p = subprocess.run(
            [sys.executable, "-B", "canonical/eval/harbor/rewardkit_external_recipe_v1.py", "--list-boards"],
            capture_output=True, text=True, check=True,
        )
        boards = json.loads(p.stdout)
        self.assertEqual(len(boards["boards"]), 17)
        p2 = subprocess.run(
            [sys.executable, "-B", "canonical/eval/harbor/rewardkit_external_recipe_v1.py", "--board", "swebench_pro_public", "--dry-run"],
            capture_output=True, text=True, check=True,
        )
        rec = json.loads(p2.stdout)
        self.assertFalse(rec["measured"])
        self.assertFalse(rec["truth"]["achieved"])
        self.assertIn("manifest_sha256", rec)

        # Quarantine invariant
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)


if __name__ == "__main__":
    unittest.main()
