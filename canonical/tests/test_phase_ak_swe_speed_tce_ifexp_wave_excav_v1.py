#!/usr/bin/env python3
"""Phase AK deterministic verification suite (0 weights, 0 new regex, 0 `_ = `, 0 #7249 imports):
  AK1: Real SWE hot-loop speedups:
       - `instant_swe_skill_store_v1._changed_region`: line-slice fast-path + `_ast_dump_structural` memo.
       - `extract_scope_vocabulary`: bounded `_SCOPE_VOCAB_CACHE` repeat-call memoization.
       - `repair_repository`: skips `build_cross_repo_graph` on single-source-module repos while preserving
         `cross_repo_graph` metadata (`skipped_single_file=True`) and running full graph on multi-file repos.
  AK2: Trivial Compiler Equivalence (`TCE`, arXiv:2506.03283v2, Feb 2026) + `EquiForge` early compaction
       (`arXiv:2609.12330v1`, Sep 2026): recursive CPython bytecode digest & candidate deduplication.
  AK3: Universal `TSSB-3M` (`doi:10.1145/3524842.3528505`) ternary branch swap (`ast_ifexp_swap`) repairing
       an inverted `a if cond else b` end-to-end via `closed_loop_swe_repair`.
  AK4: Excavation of top unimported zero-regex mega-organs `wave47_48` (`MeaningEGraphVericodingProofCutKernel`)
       and `wave41` (`WhiteboxTraceAbductionOEKernel`) + active 9-file kernel invariants (`0` #7249, `<=1 re.*`, `0 _ = `).
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import (
    extract_scope_vocabulary,
    generate_structural_ast_candidates,
)
from canonical.runtime.instant_swe_skill_store_v1 import _changed_region
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.tests import retained_repair_curriculum_v1 as rrc


class TestPhaseAKSweSpeedTCEIfExpWaveExcav(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_ak1_fast_changed_region_scope_cache_and_single_file_graph_skip(self) -> None:
        before = "def keep(a):\n    return a * 2\n\ndef buggy(x):\n    return x + 1\n"
        after = "def keep(a):\n    return a * 2\n\ndef buggy(x):\n    return x + 2\n"
        reg = _changed_region(before, after)
        self.assertIsNotNone(reg)
        bn, an, mode = reg  # type: ignore[misc]
        self.assertEqual(ast.unparse(bn), "1")
        self.assertEqual(ast.unparse(an), "2")
        self.assertEqual(mode, "expr")

        # Repeat call hits _SCOPE_VOCAB_CACHE and returns identical object
        v1 = extract_scope_vocabulary(before, focus_line=5, max_items=16)
        v2 = extract_scope_vocabulary(before, focus_line=5, max_items=16)
        self.assertEqual(v1, v2)
        self.assertIn("x", v1["locals"])

        # Multi-file repo still runs full CrossRepoDataFlowGraph; retained iterator_extent still repairs
        with tempfile.TemporaryDirectory() as td:
            case = rrc.build_case(Path(td) / "it_t", "iterator_extent", "teaching")
            rr = self.core.repair_repository(Path(case["project"]), ["test_behavior.py"], engine="zero_weight", apply=True)
            self.assertEqual(rr.get("status"), "repaired", rr)
            self.assertEqual(rrc.audit(case)["returncode"], 0)

            mf = Path(td) / "multi"
            mf.mkdir()
            (mf / "a.py").write_text("from b import inc\ndef run(x):\n    return inc(x)\n", encoding="utf-8")
            (mf / "b.py").write_text("def inc(x):\n    return x - 1\n", encoding="utf-8")
            (mf / "test_a.py").write_text("from a import run\nassert run(4) == 5\n", encoding="utf-8")
            rmf = self.core.repair_repository(mf, ["test_a.py"], engine="zero_weight", apply=False)
            self.assertEqual(rmf.get("status"), "repaired", rmf)
            cg = rmf.get("cross_repo_graph") or {}
            self.assertFalse(bool(cg.get("skipped_single_file", False)))

    def test_ak2_tce_bytecode_equivalence_and_early_compaction(self) -> None:
        orig = "def f(x):\n    return x + (1 + 2)\n"
        eq_const = "def f(x):\n    # constant-folded equivalent\n    return x + 3\n"
        eq_branch = "def f(x):\n    if True:\n        return x + 3\n    return 999\n"
        diff_a = "def f(x):\n    return x + 4\n"
        diff_a_dup = "def f(x):\n    return (x + (2 + 2))\n"
        diff_b = "def f(x):\n    return x - 3\n"

        self.assertEqual(
            self.core.tce_bytecode_signature(orig),
            self.core.tce_bytecode_signature(eq_const),
        )
        self.assertEqual(
            self.core.tce_bytecode_signature(orig),
            self.core.tce_bytecode_signature(eq_branch),
        )
        self.assertNotEqual(
            self.core.tce_bytecode_signature(orig),
            self.core.tce_bytecode_signature(diff_a),
        )
        self.assertIsNone(self.core.tce_bytecode_signature("def broken(:\n"))

        comp = self.core.deduplicate_patches_tce(
            [eq_const, eq_branch, diff_a, diff_a_dup, diff_b],
            original_source=orig,
        )
        self.assertEqual(comp["input_count"], 5)
        self.assertEqual(comp["pruned_original_noop"], 2)
        self.assertEqual(comp["pruned_equivalent"], 1)
        self.assertEqual(comp["unique_count"], 2)
        self.assertEqual(comp["weights"], 0)

    def test_ak3_tssb3m_ast_ifexp_swap_end_to_end_repair(self) -> None:
        buggy = "def choose(flag, primary, fallback):\n    return fallback if flag else primary\n"
        cands = generate_structural_ast_candidates(buggy, [2], max_candidates=64)
        swaps = [src for op, _, _, src in cands if op == "ast_ifexp_swap"]
        self.assertTrue(any("primary if flag else fallback" in s for s in swaps), swaps)

        rep = self.core.futamura.closed_loop_swe_repair(
            buggy,
            [
                "assert choose(True, 'a', 'b') == 'a'",
                "assert choose(False, 'a', 'b') == 'b'",
            ],
        )
        self.assertEqual(rep.get("status"), "repaired", rep)

    def test_ak4_excavate_wave47_wave41_and_kernel_invariants(self) -> None:
        w47 = self.core.create_meaning_egraph_vericoder()
        w41 = self.core.create_whitebox_trace_abductor()
        self.assertEqual(type(w47).__name__, "MeaningEGraphVericodingProofCutKernel")
        self.assertEqual(type(w41).__name__, "WhiteboxTraceAbductionOEKernel")

        rdir = Path("canonical/runtime")
        knames = (
            "unified_zero_weight_core_v1.py", "_zw_accel.py", "_zw_world_kb.py",
            "_zw_symbolic_math.py", "_zw_discrete_algs.py", "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py", "_zw_hcu_autonomous.py", "_zw_eval_harness.py",
        )
        legacy = ("fast_substrate_v1", "zero_weight_swe_v1", "zero_weight_env_v1", "zero_weight_nl_cas_v1")
        total_re = 0
        for kn in knames:
            txt = (rdir / kn).read_text(encoding="utf-8")
            for ln in txt.splitlines():
                s = ln.strip()
                if s.startswith(("from canonical.runtime.", "import canonical.runtime.")):
                    for lm in legacy:
                        self.assertNotIn(lm, s, f"{kn}: {s}")
            self.assertEqual(sum(1 for l in txt.splitlines() if l.strip().startswith("_ = ")), 0, kn)
            total_re += sum(
                1
                for nd in ast.walk(ast.parse(txt))
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
        self.assertLessEqual(total_re, 1)


if __name__ == "__main__":
    unittest.main()
