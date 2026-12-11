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


if __name__ == "__main__":
    unittest.main()
