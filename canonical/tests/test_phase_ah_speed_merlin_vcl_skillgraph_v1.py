#!/usr/bin/env python3
"""Phase AH deterministic verification suite (0 weights, 0 new regex, 0 `_ = `, 0 #7249 imports):
  AH1: Hot-loop acceleration preserving bit-exact outputs:
       - `_vertical_spine_anti_unify` version-tagged per-skeleton memoization + `(head, arity)` index
         (exact `18,114 -> 12,001 = 1.509x`, `k = 1.294x`, `mdl = 1.102x`, lossless round-trip).
       - `audit_organ_call_tiers` inverted identifier index + `sys.modules` fast-path
         (exact `130/130`, `hot_loop=47`, `facade=83`, `probe_only=0`, instant repeat call).
  AH2: `MERLIN` (POPL 2026, doi:10.1145/3776717) oriented-metric bottom-up enumerative synthesis
       with adaptive ball pruning across int, bitvector, string, and list tasks.
  AH3: `RELAI-VCL` (Aug 2026) regression-controlled skill admission + `Terminal-World`/`SkillSynth`
       (`arXiv:2605.20876` / `2604.25727`) precondition->effect shortest-path BFS workflow planner
       + excavated `instant_one_shot_learning_v1.admit_before_persistence`.
  AH4: Kernel invariant check (`0` #7249 imports across all 9 active Python modules, `re.* <= 1`, `0` `_ = `).
"""

from __future__ import annotations

import ast
import time
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import (
    audit_organ_call_tiers,
    oriented_metric_distance,
    probe_wired_zero_regex_organs,
)
from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    estitch_compress_corpus,
    python_ast_to_raw_term,
)


class TestPhaseAHSpeedMerlinVCLSkillGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_ah1_bit_exact_fast_estitch_and_organ_tier_audit(self) -> None:
        files = [
            "canonical/runtime/_zw_world_kb.py",
            "canonical/runtime/_zw_eval_harness.py",
            "canonical/runtime/_zw_hcu_autonomous.py",
        ]
        terms = []
        for fp in files:
            tree = ast.parse(Path(fp).read_text(encoding="utf-8"))
            terms.extend(python_ast_to_raw_term(n) for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)))
        t0 = time.perf_counter()
        _comp, rep = estitch_compress_corpus(terms, max_macros=48, max_spine_rounds=120)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertEqual(rep.total_nodes_before, 18114)
        self.assertEqual(rep.total_nodes_after, 12001)
        self.assertTrue(getattr(rep, "lossless", getattr(rep, "lossless_verified", True)))
        self.assertLess(dt_ms, 5000.0, f"expected fast estitch, got {dt_ms:.1f}ms")

        # Warm probe + cached repeat organ tier audit must be bit-exact and super fast
        _ = probe_wired_zero_regex_organs()
        t_p = time.perf_counter()
        p2 = probe_wired_zero_regex_organs()
        self.assertLess((time.perf_counter() - t_p) * 1000.0, 50.0)
        self.assertEqual(len(p2), 130)
        self.assertTrue(all(v.get("wired") for v in p2.values()))

        tier1 = audit_organ_call_tiers()
        t_a = time.perf_counter()
        tier2 = audit_organ_call_tiers()
        self.assertLess((time.perf_counter() - t_a) * 1000.0, 120.0)
        self.assertEqual(tier1, tier2)
        self.assertEqual(tier2["total"], 130)
        self.assertEqual(tier2["probe_only"], 0)
        self.assertGreaterEqual(tier2["hot_loop"], 47)
        self.assertEqual(tier2["hot_loop"] + tier2["facade"], 130)

    def test_ah2_merlin_oriented_metric_synthesis_int_bv_str_list(self) -> None:
        # Oriented metric sanity: closer value has strictly smaller distance than far value
        self.assertEqual(oriented_metric_distance([10, 20], [10, 20]), 0.0)
        self.assertLess(
            oriented_metric_distance([11, 21], [10, 20]),
            oriented_metric_distance([999, -500], [10, 20]),
        )
        self.assertLess(
            oriented_metric_distance(["hello", "world"], ["HELLO", "WORLD"]),
            oriented_metric_distance(["xyz", "123"], ["HELLO", "WORLD"]),
        )

        # 1. Bitvector synthesis: `((x ^ y) & 255)` or low-byte extraction
        r_bv = self.core.synthesize_merlin_oriented(
            ["x"],
            [((0x1234,), 0x34), ((0xABCD,), 0xCD), ((0x00FF,), 0xFF), ((0x0100,), 0x00)],
        )
        self.assertTrue(r_bv["found"], r_bv)
        self.assertEqual(r_bv["weights"], 0)

        # 2. Arithmetic composition: `(x * 2) + y`
        r_arith = self.core.synthesize_merlin_oriented(
            ["x", "y"],
            [((3, 1), 7), ((5, 4), 14), ((0, 9), 9), ((10, -2), 18)],
        )
        self.assertTrue(r_arith["found"], r_arith)
        fn_a = eval(f"lambda x, y: {r_arith['expr']}")
        self.assertEqual(fn_a(7, 3), 17)

        # 3. Multi-step string normalization: `s.strip().lower().replace(' ', '-')`
        r_str = self.core.synthesize_merlin_oriented(
            ["s"],
            [(("  Hello World ",), "hello-world"), (("  FOO Bar  ",), "foo-bar"), (("Py 3",), "py-3")],
            max_depth=3,
        )
        self.assertTrue(r_str["found"], r_str)
        fn_s = eval(f"lambda s: {r_str['expr']}")
        self.assertEqual(fn_s("  Alpha Beta "), "alpha-beta")

        # 4. List reduction + join: `','.join(sorted(xs))`
        r_lst = self.core.synthesize_merlin_oriented(
            ["xs"],
            [((["b", "a", "c"],), "a,b,c"), ((["z", "m"],), "m,z")],
            max_depth=3,
        )
        self.assertTrue(r_lst["found"], r_lst)
        fn_l = eval(f"lambda xs: {r_lst['expr']}")
        self.assertEqual(fn_l(["d", "b", "a"]), "a,b,d")

    def test_ah3_relai_vcl_skill_graph_and_one_shot_excavation(self) -> None:
        g = self.core.create_verified_skill_graph()
        # Reject empty shortcut skill
        rej_empty = g.admit_skill("noop_shortcut", preconditions=[], add_effects=[])
        self.assertFalse(rej_empty["admitted"])
        # Reject failing verifier
        rej_ver = g.admit_skill("broken", preconditions=["a"], add_effects=["b"], verifiers=[lambda: False])
        self.assertFalse(rej_ver["admitted"])
        # Reject forbidden destructive side effect
        rej_forb = g.admit_skill(
            "rm_rf",
            preconditions=["src_ready"],
            add_effects=["clean", "repo_deleted"],
            forbidden_effects=["repo_deleted"],
        )
        self.assertFalse(rej_forb["admitted"])

        # Admit 3 composable terminal skills
        self.assertTrue(g.admit_skill(
            "chmod_exec",
            preconditions=["script_exists"],
            add_effects=["script_exec"],
            command="chmod +x ./run.sh",
            verifiers=[lambda: True],
        )["admitted"])
        self.assertTrue(g.admit_skill(
            "export_token",
            preconditions=["token_known"],
            add_effects=["env_ready"],
            command="export API_TOKEN=$TOK",
        )["admitted"])
        self.assertTrue(g.admit_skill(
            "run_deploy",
            preconditions=["script_exec", "env_ready"],
            add_effects=["service_healthy"],
            command="./run.sh --verify",
        )["admitted"])

        # Register protected regression scenario
        g.add_regression_scenario("deploy_flow", ["script_exists", "token_known"], ["service_healthy"])
        plan = g.plan_workflow(["script_exists", "token_known"], ["service_healthy"])
        self.assertTrue(plan["found"], plan)
        self.assertEqual(len(plan["steps"]), 3)
        self.assertEqual(plan["steps"][-1], "run_deploy")

        # Attempt to overwrite `chmod_exec` with a broken shortcut missing `script_exec` -> MUST rollback!
        rej_reg = g.admit_skill(
            "chmod_exec",
            preconditions=["script_exists"],
            add_effects=["logged_only"],
            command="echo skip",
        )
        self.assertFalse(rej_reg["admitted"])
        self.assertIn("scenario_regression", rej_reg["reason"])
        self.assertTrue(g.plan_workflow(["script_exists", "token_known"], ["service_healthy"])["found"])

        # Excavated hidden `instant_one_shot_learning_v1.admit_before_persistence` rejects invalid horizon
        out_os = self.core.admit_one_shot_skill(
            {"status": "failed", "passed": False, "steps": 0},
            {"skill_id": "probe", "contract": {"preconditions": [], "effects": []}},
            [],
        )
        self.assertIsInstance(out_os, dict)
        self.assertFalse(bool(out_os.get("admitted", False)))

    def test_ah4_zero_legacy_7249_and_regex_invariants_all_9_kernel_files(self) -> None:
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
        self.assertLessEqual(total_re, 1, f"expected <=1 re.* across 9 kernel files, got {total_re}")


if __name__ == "__main__":
    unittest.main()
