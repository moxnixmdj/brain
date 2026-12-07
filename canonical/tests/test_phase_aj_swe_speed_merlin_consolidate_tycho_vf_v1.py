#!/usr/bin/env python3
"""Phase AJ deterministic verification suite (0 weights, 0 new regex, 0 `_ = `, 0 #7249 imports):
  AJ1: Real SWE hot-loop speedups:
       - `SuffixArrayIndex.next_token_dist` single O(len) vocab lookup + bounded `_ntd_cache` (bit-exact).
       - `generate_structural_ast_candidates` slicing threshold 100->40 + `_lp_cache` + skipped `fix_missing_locations`.
       - `_collect_subterms_single_pass` fused `head_arities` (deleted duplicate `_collect_ha` walk; exact `18,114->12,001`).
  AJ2: `MERLIN` incremental top-k partner maintenance + inline int oriented distance (`5/5` solved, faster wall time).
  AJ3: `ContinualSkillBench` (arXiv:2608.03874v1, Aug 2026) `VerifiedSkillGraph.consolidate_skills()` subsumption
       pruning under RELAI-VCL rollback + live `run_terminal_repair_loop(..., skill_graph=...)` auto-admission.
  AJ4: Live `solve_grid_world_with_tycho` replay-verified episode wrapper + excavated `verifier_falsification_v1`
       + active 9-file kernel invariant check (`0` #7249 imports, `re.* <= 1`, `0` `_ = `).
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import run_terminal_repair_loop
from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    estitch_compress_corpus,
    python_ast_to_raw_term,
)
from canonical.tests import retained_repair_curriculum_v1 as rrc


class TestPhaseAJSweSpeedMerlinConsolidateTychoVF(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_aj1_bit_exact_sa_cache_repo_repair_and_fused_estitch(self) -> None:
        # 1. ASTInfiniGramPrior memoized next_token_dist matches repeat calls bit-exact
        from canonical.runtime._zw_accel import ASTInfiniGramPrior
        sa = ASTInfiniGramPrior()
        sa.add_token_sequence(["def", "f", "(", "x", ")", ":", "return", "x", "+", "1"] * 4)
        sa.build()
        d1 = sa.next_token_dist(["__OOV__", "def", "f", "("], top_k=4)
        d2 = sa.next_token_dist(["__OOV__", "def", "f", "("], top_k=4)
        self.assertEqual(d1, d2)
        self.assertEqual(d1[0], 3)
        self.assertEqual(d1[1][0][0], "x")

        # 2. Live repo repair on retained fixture still repairs accurately with lowered slice threshold
        with tempfile.TemporaryDirectory() as td:
            case = rrc.build_case(Path(td) / "ie_t", "integer_encoding", "teaching")
            rr = self.core.repair_repository(Path(case["project"]), ["test_behavior.py"], engine="zero_weight", apply=True)
            self.assertEqual(rr.get("status"), "repaired", rr)
            self.assertEqual(rrc.audit(case)["returncode"], 0)

        # 3. Fused `_collect_subterms_single_pass` (deleted `_collect_ha`) stays bit-exact 18,114 -> 12,001
        files = [
            "canonical/runtime/_zw_world_kb.py",
            "canonical/runtime/_zw_eval_harness.py",
            "canonical/runtime/_zw_hcu_autonomous.py",
        ]
        terms = [
            python_ast_to_raw_term(n)
            for fp in files
            for n in ast.parse(Path(fp).read_text(encoding="utf-8")).body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))
        ]
        _, rep = estitch_compress_corpus(terms, max_macros=48, max_spine_rounds=120)
        self.assertEqual(rep.total_nodes_before, 18114)
        self.assertEqual(rep.total_nodes_after, 12001)

    def test_aj2_merlin_incremental_partners_5_of_5(self) -> None:
        cases = [
            (["s"], [(("  Hello World ",), "hello-world"), (("  FOO Bar  ",), "foo-bar"), (("Py 3",), "py-3")]),
            (["s"], [(("  alice_smith  ",), "Alice Smith"), ((" bob_jones ",), "Bob Jones")]),
            (["x", "y"], [((0x1234, 0x00FF), 0xCB), ((0xABCD, 0x000F), 0xC2), ((0x0101, 0x0001), 0x00)]),
            (["xs"], [((["c", "a", "b"],), "a,b,c"), ((["z", "m"],), "m,z")]),
            (["x", "y"], [((3, 1), 7), ((5, 4), 14), ((0, 9), 9)]),
        ]
        for params, ex in cases:
            r = self.core.synthesize_merlin_oriented(params, ex, max_depth=3, max_programs=6000, use_oriented_metric=True)
            self.assertTrue(r["found"], f"failed on {params}: {r}")
            self.assertEqual(r["weights"], 0)

    def test_aj3_skill_consolidation_and_terminal_repair_auto_admission(self) -> None:
        g = self.core.create_verified_skill_graph()
        g.admit_skill("general_build", preconditions=["src"], add_effects=["built", "tested"], command="make check")
        # Strictly subsumed fragmented skill (stricter pre, subset add_effects)
        g.admit_skill("frag_build_only", preconditions=["src", "venv"], add_effects=["built"], command="make build")
        # Distinct non-subsumed skill
        g.admit_skill("deploy", preconditions=["built", "tested"], add_effects=["live"], command="make deploy")
        g.add_regression_scenario("full_pipe", ["src"], ["live"])

        cons = g.consolidate_skills()
        self.assertEqual(cons["before"], 3)
        self.assertEqual(cons["after"], 2)
        self.assertEqual(cons["pruned_count"], 1)
        self.assertEqual(cons["pruned"][0], ("frag_build_only", "general_build"))
        self.assertTrue(g.plan_workflow(["src"], ["live"])["found"])

        # Live hot-loop wiring: run_terminal_repair_loop auto-admits verified repair into skill_graph
        with tempfile.TemporaryDirectory() as td:
            sc = Path(td) / "go.sh"
            sc.write_text("#!/bin/sh\necho ok\n", encoding="utf-8")
            sc.chmod(0o644)
            sg_live = self.core.create_verified_skill_graph()
            res = run_terminal_repair_loop(["./go.sh"], cwd=td, allow_fs_repairs=True, skill_graph=sg_live)
            self.assertEqual(res["status"], "succeeded", res)
            self.assertGreaterEqual(res.get("skills_admitted", 0), 1, res)
            self.assertGreaterEqual(len(sg_live.skills), 1)

    def test_aj4_solve_grid_world_with_tycho_vf_excavation_and_invariants(self) -> None:
        pos = [0]
        def _render(px: int):
            row = ["." for _ in range(4)]
            row[px] = "A"
            return [row]

        def _step(act: str):
            if act == "RIGHT" and pos[0] < 3:
                pos[0] += 1
            elif act == "LEFT" and pos[0] > 0:
                pos[0] -= 1
            done = pos[0] == 3
            return _render(pos[0]), done, {"won": done}

        out = self.core.solve_grid_world_with_tycho(
            _step, _render(0), ["LEFT", "RIGHT"], goals={"A": (0, 3)}, max_steps=16, level_idx=0
        )
        self.assertIn("tycho_verification", out)
        tv = out["tycho_verification"]
        self.assertEqual(tv["mismatches"], 0, tv)
        self.assertGreaterEqual(out["tycho_transitions"], 1)

        # Excavated `verifier_falsification_v1.run` callable & exposed (import check without slow full scan)
        import inspect
        self.assertTrue(callable(self.core.run_verifier_falsification))
        from canonical.runtime import verifier_falsification_v1 as vf_mod
        self.assertTrue(callable(vf_mod.run))
        self.assertEqual(len(inspect.signature(vf_mod.run).parameters), 0)

        # Active 9-file kernel invariants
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
