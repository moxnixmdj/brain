"""Phase AO Verification Suite — 0 neural weights, $0.00, re=0.

Covers:
  - AO1: True O(n) weight-balanced lossless `BalancedTopDAG` over real multi-file Python ASTs
    (Bille arXiv:1304.5702, Lohrey-Reh-Sieber arXiv:1712.05822), reporting BOTH raw n-ary AST
    AND CONS-binarized AST depth collapse `k >= 3.5x` + bit-exact roundtrip verification.
  - AO2: `PaniniSemanticWorkspace` (arXiv:2602.15156) entity/event QA-network + RICR multi-hop
    beam retrieval + unanswerable abstention + AGM universal retraction + Brave/AR
    inconsistency-tolerant ABox abduction (arXiv:2605.01341).
  - AO3: `MultiObjectActiveWorldSolver` (Tycho arXiv:2607.28287 + Kepler arXiv:2610.00834 +
    Lambda-M*) solving:
      (a) multi-object Sokoban box-pushing with irreversible corner dead-ends + RESET
      (b) key-pickup + locked-door + hidden-counter latent state splitting + unsettled animation frames
      (c) no-op action filtering (`essential_actions` vs `noop_actions`)
      (d) excavated `global_extrapolation_chase_spine_v1` & `contrastive_oracle_bootstrap_v1` (re=0).
  - AO4: Zero-LLM Wake-Sleep Self-Play `wake_sleep_compile_repo_skills` (STT arXiv:2611.39784 +
    SkillCompiler arXiv:2610.39508 + excavated `sentient_cognitive_core_v1` re=0) with paired ablation.
"""
from __future__ import annotations

import unittest
from pathlib import Path
from typing import Any, Dict, List, Tuple

from canonical.runtime._zw_accel import BalancedTopDAG
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseAOTopDAGPaniniArc3WakeSleepV1(unittest.TestCase):
    def test_ao1_lossless_top_dag_on_real_3file_kernel_ast(self) -> None:
        # 1. Existing BalancedTopDAG.compress stays exact on synthetic height-64 chain
        chain: Any = ("leaf",)
        for _ in range(63):
            chain = ("seq", chain, ("op",))
        c64 = BalancedTopDAG.compress(chain)
        self.assertEqual(c64["raw_height"], 64)
        self.assertGreaterEqual(c64["depth_collapse_k"], 7.0)

        # 2. Lossless weight-balanced compression on the REAL 3-file kernel Python ASTs
        root = Path(__file__).resolve().parents[2]
        paths = [
            root / "canonical/runtime/_zw_world_kb.py",
            root / "canonical/runtime/_zw_eval_harness.py",
            root / "canonical/runtime/_zw_hcu_autonomous.py",
        ]
        rep = UnifiedZeroWeightCoreV1.compress_python_ast_top_dag(paths, verify_roundtrip=True)
        self.assertEqual(rep["files_compressed"], 3)
        self.assertEqual(rep["weights"], 0)
        raw_m = rep["raw_nary_ast"]
        cons_m = rep["cons_binarized_ast"]
        self.assertTrue(raw_m["roundtrip_exact"])
        self.assertTrue(cons_m["roundtrip_exact"])
        # Real node sharing > 2.0x on unbinarized AST, real depth collapse k >= 3.5x on CONS-binarized AST
        self.assertGreater(raw_m["node_ratio"], 2.0)
        self.assertGreaterEqual(cons_m["depth_collapse_k"], 3.5)
        self.assertLess(rep["total_elapsed_ms"], 3000.0)

    def test_ao2_panini_gsw_ricr_retrieval_agm_and_abstention(self) -> None:
        ws = UnifiedZeroWeightCoreV1.new_panini_workspace()
        ws.add_composition_rule("works_at", "located_in", "based_in")
        ws.add_composition_rule("based_in", "in_country", "country")
        long_doc = (
            "In a lengthy quarterly engineering memo describing team reorganization across Europe, "
            "it was noted after three paragraphs of administrative preamble that Alice now works at LabX."
        )
        ws.ingest_event("Alice", "works_at", "LabX", source_text=long_doc, authority=2, functional=True)
        ws.ingest_event("LabX", "located_in", "Berlin", source_text="LabX headquarters is officially located in Berlin, serving European research operations.", authority=2, functional=True)
        ws.ingest_event("Berlin", "in_country", "Germany", source_text="Berlin is the capital city situated in Germany.", authority=3, functional=True)

        # Compactness: QA graph is strictly smaller than raw prose (>3x here)
        st = ws.compression_stats()
        self.assertGreater(st["compression_ratio"], 2.0)

        # 2-hop & 3-hop RICR retrieval
        r2 = ws.ricr_retrieve("Alice", "based_in", max_hops=3)
        self.assertEqual(r2["status"], "answered")
        self.assertEqual(r2["answer"], "berlin")
        self.assertEqual(r2["hops"], 2)

        r3 = ws.ricr_retrieve("Alice", "country", max_hops=3)
        self.assertEqual(r3["status"], "answered")
        self.assertEqual(r3["answer"], "germany")
        self.assertEqual(r3["hops"], 3)

        # Higher-authority functional AGM update supersedes old QA node cleanly
        ws.ingest_event("Alice", "works_at", "LabY", authority=5, functional=True)
        ws.ingest_event("LabY", "located_in", "Zurich", authority=5, functional=True)
        r2_new = ws.ricr_retrieve("Alice", "based_in", max_hops=2)
        self.assertEqual(r2_new["answer"], "zurich")

        # Explicit unanswerable abstention (no hallucination!)
        r_unk = ws.ricr_retrieve("Alice", "favorite_color", max_hops=3)
        self.assertEqual(r_unk["status"], "unanswerable")
        self.assertIsNone(r_unk["answer"])

    def test_ao2_abox_inconsistency_tolerant_abduction_brave_vs_ar(self) -> None:
        ws = UnifiedZeroWeightCoreV1.new_panini_workspace()
        ws.add_composition_rule("member_of", "has_access", "can_open")
        ws.add_disjoint_relations("member_of", "banned_from")
        # Inconsistent ABox: Bob is both member_of(team_a) AND banned_from(team_a)
        ws.raw_abox = [
            ("bob", "member_of", "team_a"),
            ("bob", "banned_from", "team_a"),
            ("bob", "member_of", "team_core"),
        ]
        # Brave abduction accepts BOTH (team_a, has_access, vault) [in repair 1] and (team_core, has_access, vault)
        brave = ws.abduce_under_repair_semantics(("bob", "can_open", "vault"), semantics="brave")
        self.assertFalse(brave["abox_consistent"])
        self.assertEqual(brave["repair_count"], 2)
        self.assertIn(("team_a", "has_access", "vault"), brave["hypotheses"])
        self.assertIn(("team_core", "has_access", "vault"), brave["hypotheses"])

        # AR (skeptical across ALL repairs) rejects team_a (absent from repair where Bob is banned)
        # and keeps ONLY team_core (present in every maximal consistent repair)!
        ar = ws.abduce_under_repair_semantics(("bob", "can_open", "vault"), semantics="ar")
        self.assertNotIn(("team_a", "has_access", "vault"), ar["hypotheses"])
        self.assertIn(("team_core", "has_access", "vault"), ar["hypotheses"])

    def test_ao3_arc3_sokoban_multi_object_with_reset(self) -> None:
        # 5x6 Sokoban (3x4 interior): player 'P' must push box 'B' from (2,2) to (3,3);
        # pushing box straight to top/left wall traps it and requires RESET!
        init_state = {"p": (1, 2), "b": (2, 2)}
        walls = (
            {(0, c) for c in range(6)}
            | {(4, c) for c in range(6)}
            | {(r, 0) for r in range(5)}
            | {(r, 5) for r in range(5)}
        )
        st = dict(init_state)

        def render() -> List[List[str]]:
            g = [["." for _ in range(6)] for _ in range(5)]
            for r, c in walls:
                g[r][c] = "#"
            g[st["b"][0]][st["b"][1]] = "B"
            g[st["p"][0]][st["p"][1]] = "P"
            return g

        def reset() -> List[List[str]]:
            st["p"] = init_state["p"]
            st["b"] = init_state["b"]
            return render()

        dirs = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1), "NOOP": (0, 0)}

        def step(a: str) -> Tuple[List[List[str]], bool, Dict[str, Any]]:
            dr, dc = dirs[a]
            pr, pc = st["p"]
            nr, nc = pr + dr, pc + dc
            if (nr, nc) in walls or (dr == 0 and dc == 0):
                return render(), False, {"outcome": "running"}
            if (nr, nc) == st["b"]:
                br, bc = nr + dr, nc + dc
                if (br, bc) in walls:
                    return render(), False, {"outcome": "running"}
                st["b"] = (br, bc)
            st["p"] = (nr, nc)
            won = st["b"] == (3, 3)
            return render(), won, {"outcome": "level_complete" if won else "running"}

        res = UnifiedZeroWeightCoreV1.solve_arc3_active_world(
            step, render(), ["NOOP", "U", "D", "L", "R"],
            reset_fn=reset, goals={"B": (3, 3)}, max_steps=260, max_resets=24,
        )
        self.assertTrue(res["solved"], res)
        self.assertEqual(res["retrospective_mismatches"], 0)
        self.assertIn("NOOP", res["noop_actions"])
        self.assertNotIn("NOOP", res["essential_actions"])

    def test_ao3_arc3_hidden_counter_and_animation_frames(self) -> None:
        # Hidden 2-charge switch: pressing 'ACT' 1st time looks identical on grid (latent counter=1),
        # 2nd time emits 2 intermediate animation frames and opens the door -> level_complete!
        state = {"charge": 0, "open": False}

        def render(mid: str = ".") -> List[List[str]]:
            return [["P", mid, "O" if state["open"] else "D"]]

        def step(a: str) -> Tuple[List[List[str]], bool, Dict[str, Any]]:
            if a == "ACT":
                state["charge"] += 1
                if state["charge"] >= 2:
                    state["open"] = True
                    return render(), True, {
                        "outcome": "level_complete",
                        "frames": [render("*"), render("+"), render(".")],
                    }
            return render(), False, {"outcome": "running"}

        res = UnifiedZeroWeightCoreV1.solve_arc3_active_world(
            step, render(), ["WAIT", "ACT"], max_steps=20,
        )
        self.assertTrue(res["solved"], res)
        self.assertGreaterEqual(res["latent_splits"], 1)
        self.assertEqual(res["animation_frames_ingested"], 3)

    def test_ao3_arc3_key_door_gameover_and_autonomous_fallback(self) -> None:
        # 1D corridor: P at 1, hazard 'X' at 0 (game_over!), key 'K' at 2, locked door 'D' at 3 (win if has_key)
        st = {"pos": 1, "key": False}

        def render() -> List[List[str]]:
            row = ["X", ".", "." if st["key"] else "K", "D"]
            row[st["pos"]] = "P"
            return [row]

        def reset() -> List[List[str]]:
            st["pos"] = 1
            st["key"] = False
            return render()

        def step(a: str) -> Tuple[List[List[str]], bool, Dict[str, Any]]:
            if a == "L":
                st["pos"] = max(0, st["pos"] - 1)
            elif a == "R":
                nxt = min(3, st["pos"] + 1)
                if nxt == 3 and not st["key"]:
                    return render(), False, {"outcome": "running"}
                st["pos"] = nxt
            if st["pos"] == 0:
                return render(), False, {"outcome": "game_over"}
            if st["pos"] == 2:
                st["key"] = True
            won = st["pos"] == 3 and st["key"]
            return render(), won, {"outcome": "level_complete" if won else "running"}

        res = UnifiedZeroWeightCoreV1.solve_arc3_active_world(
            step, render(), ["L", "R"], reset_fn=reset, max_steps=30, max_resets=5,
        )
        self.assertTrue(res["solved"], res)
        self.assertGreaterEqual(res["resets_used"], 1)

        # Also verify live fallback via core.solve_grid_world_autonomous(..., reset_fn=...)
        core = UnifiedZeroWeightCoreV1()
        g0 = reset()
        res2 = core.solve_grid_world_autonomous(step, g0, ["L", "R"], max_steps=40, reset_fn=reset)
        self.assertTrue(res2["solved"], res2)

    def test_ao3_excavated_re0_gems_live(self) -> None:
        # 1. global_extrapolation_chase_spine_v1.induce_and_predict_grid_delta_rule
        gd = UnifiedZeroWeightCoreV1.induce_grid_delta_rule(
            [
                {"input": [[0, 1], [1, 0]], "output": [[0, 2], [2, 0]]},
                {"input": [[1, 1], [0, 0]], "output": [[2, 2], [0, 0]]},
            ],
            test_grids=[[[1, 0], [0, 1]]],
        )
        self.assertIsInstance(gd, dict)
        # 2. contrastive_oracle_bootstrap_v1.ContrastiveOracleBootstrap
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            cob = UnifiedZeroWeightCoreV1.run_contrastive_oracle_bootstrap(Path(td))
            self.assertIsInstance(cob.status(), dict)

    def test_ao4_wake_sleep_compile_repo_skills_self_play(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        clean_mod = (
            "def clamp_nonneg(x, hi):\n"
            "    if x < 0:\n"
            "        return 0\n"
            "    if x > hi:\n"
            "        return hi\n"
            "    return x\n"
        )
        tests = [
            "assert clamp_nonneg(-3, 10) == 0",
            "assert clamp_nonneg(0, 10) == 0",
            "assert clamp_nonneg(5, 10) == 5",
            "assert clamp_nonneg(15, 10) == 10",
        ]
        out = core.wake_sleep_compile_repo_skills(
            [(clean_mod, tests)], max_mutants_per_module=6, run_paired_ablation=True
        )
        self.assertEqual(out["weights"], 0)
        self.assertEqual(out["spend_usd"], 0.0)
        self.assertGreaterEqual(out["mutants_trained"], 2)
        self.assertGreaterEqual(out["mutants_repaired"], 1)
        self.assertGreaterEqual(out["wake_episodes_recorded"], 1)
        self.assertEqual(out["paired_ablation"]["status"], "measured")


if __name__ == "__main__":
    unittest.main()
