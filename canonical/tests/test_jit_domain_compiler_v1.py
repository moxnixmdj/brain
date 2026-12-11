"""Live unit tests for Capability Index V1 and JIT Domain Compiler V1."""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

from canonical.runtime.jit_domain_compiler_v1 import (
    compile_cli_help_jit,
    compile_repo_jit,
)
from canonical.tools.capability_index_v1 import (
    build_capability_index,
    query_capabilities,
)


class TestJITDomainCompilerAndCapabilityIndexV1(unittest.TestCase):
    def test_capability_index_builds_and_finds_estitch(self) -> None:
        entries, elapsed_ms = build_capability_index()
        self.assertGreater(len(entries), 500)
        self.assertLess(elapsed_ms, 15000.0)
        hits = query_capabilities(entries, "estitch arena compress", top_k=5)
        self.assertTrue(any("estitch" in e.symbol.lower() for _, e in hits))

    def test_repo_jit_compiler_on_real_fixtures(self) -> None:
        fixture_dir = Path("canonical/tests/fixtures/historical_repair_projects_v1")
        if not fixture_dir.exists():
            self.skipTest("historical_repair_projects_v1 fixture not present")
        dom = compile_repo_jit(fixture_dir)
        self.assertGreater(dom.files_parsed, 0)
        self.assertGreater(dom.ast_nodes_indexed, 1000)
        self.assertGreater(len(dom.symbols), 50)
        hits = dom.resolve_symbols("ichunked", top_k=3)
        self.assertTrue(hits and hits[0][1].qualname == "ichunked")

    def test_cli_help_jit_compiler_on_live_grep(self) -> None:
        proc = subprocess.run(["grep", "--help"], capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not proc.stdout:
            self.skipTest("grep --help unavailable")
        dom = compile_cli_help_jit("grep", proc.stdout)
        self.assertGreater(len(dom.cli_options), 10)
        hits = dom.resolve_cli_flags("ignore case", top_k=3)
        self.assertTrue(any("-i" in opt.flags or "--ignore-case" in opt.flags for _, opt in hits))

    def test_unified_core_wiring_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        hits = core.capability_index_query("estitch", top_k=5)
        self.assertTrue(any("estitch" in e.symbol.lower() for _, e in hits))
        cli_dom = core.jit_compile_cli_help("demo", "  -v, --verbose  Enable verbose output\n")
        self.assertEqual(len(cli_dom.cli_options), 1)
        self.assertIn("--verbose", cli_dom.cli_options[0].flags)

    def test_jit_repair_cli_from_live_refusal_and_execute(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        # 1. Run intentionally broken flag against real Linux `grep`
        bad = subprocess.run(
            ["grep", "--ignorecase", "hello"],
            input="Hello World\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(bad.returncode, 0)
        # 2. JIT-compile `grep --help` from the live refusal and repair argv
        rep = core.jit_repair_cli_from_refusal(
            "grep", ["--ignorecase", "hello"], bad.stderr, intent_text="ignore case distinctions"
        )
        self.assertEqual(rep["bad_flag"], "--ignorecase")
        self.assertEqual(rep["replacement_flag"], "--ignore-case")
        # 3. Execute repaired command live and verify it passes
        fixed = subprocess.run(
            rep["repaired_argv"],
            input="Hello World\n",
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(fixed.returncode, 0)
        self.assertIn("Hello World", fixed.stdout)

    def test_jit_expand_repair_context_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        fixture_dir = Path("canonical/tests/fixtures/historical_repair_projects_v1")
        if not fixture_dir.exists():
            self.skipTest("historical_repair_projects_v1 fixture not present")
        core = UnifiedZeroWeightCoreV1()
        ctx = core.jit_expand_repair_context(
            fixture_dir,
            "AssertionError: chunked_even failed when n == 0",
            top_k=3,
        )
        self.assertGreater(ctx["symbols_compiled"], 50)
        self.assertTrue(any(m["qualname"] == "chunked_even" for m in ctx["matched_symbols"]))

    def test_jit_closed_loop_terminal_execute_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        res = core.jit_closed_loop_terminal_execute(
            ["grep", "--ignorecase", "hello"],
            intent_text="ignore case distinctions",
            stdin_text="Hello World\n",
        )
        self.assertTrue(res["ok"])
        self.assertTrue(res["repaired"])
        self.assertEqual(res["attempts"], 2)
        self.assertIn("Hello World", res["stdout"])

    def test_jit_a11y_tree_compile_and_ground_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        a11y = {
            "role": "window",
            "name": "Settings",
            "children": [
                {"id": "email_in", "role": "textbox", "name": "Email Address", "bounds": [10, 20, 200, 30]},
                {"id": "save_btn", "role": "button", "name": "Save Changes", "bounds": [10, 60, 120, 40]},
                {"id": "dark_chk", "role": "checkbox", "name": "Dark Mode", "bounds": [10, 110, 20, 20]},
            ],
        }
        ui = core.jit_compile_a11y_tree(a11y)
        self.assertEqual(ui["count"], 3)
        hits = core.jit_resolve_ui_action(ui, "click save changes button")
        self.assertEqual(hits[0]["node_id"], "save_btn")
        self.assertEqual(hits[0]["action_kind"], "click")
        self.assertEqual(hits[0]["center"], (70, 80))

    def test_jit_relational_world_model_sokoban_push_no_oracle(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        wm = core.new_jit_relational_world_model(bg=0)
        # Observe 2 raw transitions (ego=1, box=2): free move right + push box right
        g0 = [
            [1, 0, 2, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        g1 = [
            [0, 1, 2, 0, 0],
            [0, 0, 0, 0, 0],
        ]
        g2 = [
            [0, 0, 1, 2, 0],
            [0, 0, 0, 0, 0],
        ]
        wm.observe(g0, "RIGHT", g1)
        wm.observe(g1, "RIGHT", g2)
        # Plan from g0 to push box (2) all the way to (0, 4) with zero oracle!
        plan = wm.plan_to_target(g0, {2: (0, 4)}, max_steps=10)
        self.assertEqual(plan, ["RIGHT", "RIGHT", "RIGHT"])

    def test_jit_multistep_stateful_terminal_repair_live(self) -> None:
        import tempfile
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        with tempfile.TemporaryDirectory() as td:
            script = Path(td) / "run_check.sh"
            script.write_text(
                "#!/bin/sh\n"
                "if [ -z \"$MY_TOKEN\" ]; then echo 'MY_TOKEN is not set' >&2; exit 2; fi\n"
                "echo \"OK:$MY_TOKEN\"\n",
                encoding="utf-8",
            )
            script.chmod(0o644)  # intentionally not executable!
            res = core.jit_closed_loop_terminal_execute(
                [str(script)],
                env_overrides={"MY_TOKEN": "secret42"},
                max_repairs=3,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["attempts"], 3)
            self.assertIn("OK:secret42", res["stdout"])
            self.assertEqual(len(res["repairs_applied"]), 2)

    def test_jit_compile_and_solve_math_prose_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        r1 = core.jit_compile_and_solve_math_prose("x ≡ 2 (mod 3), x ≡ 3 (mod 5), x ≡ 2 (mod 7)")
        self.assertTrue(r1.get("solved"))
        self.assertEqual(r1.get("weights"), 0)

    def test_jit_relational_world_model_raw_rgb_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        wm = core.new_jit_relational_world_model(bg=0)
        bg, ego = (10, 10, 10), (240, 20, 20)
        f0 = [[bg, bg, bg], [ego, bg, bg]]
        f1 = [[bg, bg, bg], [bg, ego, bg]]
        res = wm.observe_rgb(f0, "RIGHT", f1)
        self.assertTrue(res["induced"])
        self.assertEqual(res["palette_colors"], 2)

    def test_jit_compile_and_compress_repo_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        fixture_dir = Path("canonical/tests/fixtures/historical_repair_projects_v1")
        if not fixture_dir.exists():
            self.skipTest("historical_repair_projects_v1 fixture not present")
        core = UnifiedZeroWeightCoreV1()
        out = core.jit_compile_and_compress_repo(fixture_dir, max_functions=40)
        self.assertTrue(out["roundtrip_verified"])
        self.assertGreater(out["raw_ast_depth_collapse_k"], 2.0)
        self.assertGreater(out["mdl_compression_ratio"], 1.3)
        self.assertEqual(out["weights"], 0)

    def test_jit_first_order_agm_universal_quantifier_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        mem = core.new_jit_first_order_agm_memory()
        mem.ingest_english("Alice is on the Berlin team.")
        mem.ingest_english("Bob is on the Berlin team.")
        mem.ingest_english("Alice uses Redis.")
        mem.ingest_english("Bob uses Redis.")
        mem.ingest_english("Alice uses Postgres.")
        # Universal quantifier retraction: must retract Redis for BOTH Alice and Bob, keep Postgres!
        r = mem.ingest_english("Nobody on the Berlin team uses Redis.")
        self.assertEqual(r["retracted"], 2)
        self.assertEqual(mem.query("Alice", "uses", "Redis"), [])
        self.assertEqual(mem.query("Bob", "uses", "Redis"), [])
        self.assertEqual(mem.query("Alice", "uses", "Postgres"), ["Postgres"])
        # Universal entailment propagates to new members too
        mem.ingest_english("Everyone on the Tokyo team uses Go.")
        mem.ingest_english("Ken is on the Tokyo team.")
        self.assertEqual(mem.query("Ken", "uses", "Go"), ["Go"])

    def test_jit_wake_sleep_compound_repos_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        d1 = Path("canonical/tests/fixtures/historical_repair_projects_v1")
        d2 = Path("canonical/tests/fixtures/retained_repair_projects_v1")
        if not (d1.exists() and d2.exists()):
            self.skipTest("fixture repos not present")
        core = UnifiedZeroWeightCoreV1()
        out = core.jit_wake_sleep_compound_repos([d1, d2], max_functions_per_repo=25)
        self.assertTrue(out["roundtrip_verified"])
        self.assertGreater(out["raw_ast_depth_collapse_k"], 2.0)
        self.assertGreater(out["mdl_compression_ratio"], 1.3)
        self.assertEqual(out["weights"], 0)

    def test_jit_synthesize_from_examples_obsequiv_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        r1 = core.jit_synthesize_from_examples([("  HeLLo ", "hello"), (" WORLD\t", "world")], max_depth=2)
        self.assertTrue(r1["solved"])
        self.assertEqual(r1["weights"], 0)
        r2 = core.jit_synthesize_from_examples([(0, 1), (3, 7), (5, 11)], max_depth=2)
        self.assertTrue(r2["solved"])
        r3 = core.jit_synthesize_from_examples([([3, 1, 2], [3, 2, 1]), ([5, 4], [5, 4])], max_depth=2)
        self.assertTrue(r3["solved"])

    def test_jit_verify_candidates_cow_live(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        res = core.jit_verify_candidates_cow([1, 2, 3, 4], lambda v: v % 2 == 0)
        self.assertEqual(res["passing_indices"], [1, 3])
        self.assertTrue(res["cow_forked"])
        self.assertEqual(res["weights"], 0)


if __name__ == "__main__":
    unittest.main()
