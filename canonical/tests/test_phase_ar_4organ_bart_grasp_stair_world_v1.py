"""Phase AR Verification Suite — 0 neural weights, $0.00, 0 `re.*` calls.

Covers:
  - AR1a: `BartConstraintPruner` AST constraints (`Forbid`, `Ordered`, `Unique`, `Contains`),
    conflict-driven `learn_forbid_from_failure`, and C99 `bart_filter_candidates_i32` batch pruning.
  - AR1b: `eval_mutants_schemata_fast` single-compile batch evaluation reusing PR #7254
    `ExpressAPRMutantSchemata` for BOTH `replace` and multi-line `insert_before` (`ADD`) modes.
  - AR1c: Live Stage `2a2a4` `synthesise_assertion_diff_and_add_repairs` on all real
    `ceiling_measurement` / `fix_vocabulary_taxonomy` shapes (f-string prefix/whitespace diff,
    pattern quantifier swap, `PopperMaxSynthPruner` exception guard `ADD`, early-return `ADD`,
    and missing local binding `ADD`).
  - AR2:  `GraspStairSkillCompiler` — STAIR 3-level hierarchical trajectory trees + `TypedSlottedEGraph`
    alpha-equivalence + `BitwiseTsetlinRouter` + `BinaryHDCIndex` + exact GRASP hard regression gate
    (rejects overgeneral regressing skill with zero churn, admits net-gain skill, snapshot rollback).
  - AR3a: Textured (multi-color checkered) `32x32x3` RGB `4x4` sprite lifting via PR #7254 C99
    `cc_glyph_hash_u64` + end-to-end `goals=None` ARC-3 solve through `solve_grid_world_autonomous`.
  - AR3b: Autonomous moving NPC obstacle (`dynamic_tokens`) & reusable toggle switch open/close tracking.
  - AR3c: `learn_latent_dfa_ttt` (`TTTDfaLearner`) + `compile_guide_to_action_grammar`
    (`the_guide_is_an_action_grammar_v1`).
  - AR4:  Bit-exact `18,114 -> 12,001` `estitch` parity after `arity == 0` / 1st-child fast-paths.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path
from typing import Any, Dict, List, Tuple

from canonical.runtime._zw_phase_ar_4organ_v1 import BartConstraintPruner
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseAR4OrganBartGraspStairWorldV1(unittest.TestCase):
    def test_ar1a_bart_ast_and_c99_batch_constraint_pruning(self) -> None:
        pr = BartConstraintPruner(required_names=("x",))
        # Redundant/commutative/absorptive/idempotent expressions pruned before evaluation
        redundant = [
            "x + 0", "0 + x", "x * 1", "1 * x", "x * 0", "x - x", "x == x",
            "not (not x)", "abs(abs(x))", "x.lower().lower()", "y + x", "1 + 2", "y + 1",
        ]
        for expr in redundant:
            self.assertFalse(pr.allows_ast(ast.parse(expr, mode="eval").body), f"should prune: {expr}")
        valid = ["x + y", "2 * x", "x - 1", "abs(x)", "x.lower()"]
        for expr in valid:
            self.assertTrue(pr.allows_ast(ast.parse(expr, mode="eval").body), f"should allow: {expr}")

        # Conflict-driven Forbid learning
        sig = pr.learn_forbid_from_failure("2 * x")
        self.assertIsNotNone(sig)
        self.assertFalse(pr.allows_ast(ast.parse("2 * x", mode="eval").body))

        # C99 vectorized batch pruning on uniform binary AST tuples (op, lhs, rhs)
        ops = ("Add", "Mult", "Sub", "Eq", "Div")
        atoms = ("x", "y", "z", "0", "1", "2")
        cands = [(op, a, b) for op in ops for a in atoms for b in atoms]
        forbids = [
            ("Add", "_", "0"), ("Add", "0", "_"),
            ("Mult", "_", "0"), ("Mult", "0", "_"),
            ("Mult", "_", "1"), ("Mult", "1", "_"),
            ("Sub", "_", "0"), ("Sub", "_", "$EQ"),
            ("Eq", "_", "$EQ"), ("Div", "_", "1"), ("Div", "_", "0"), ("Div", "_", "$EQ"),
        ]
        res = UnifiedZeroWeightCoreV1.bart_prune_candidates(
            cands, forbid_rules=forbids, required_token="x",
        )
        self.assertTrue(res["used_c99"], res)
        self.assertGreater(res["pruned_ratio"], 0.78)
        self.assertIn(("Add", "x", "y"), res["kept"])
        self.assertNotIn(("Add", "y", "x"), res["kept"])
        self.assertNotIn(("Sub", "x", "x"), res["kept"])
        self.assertNotIn(("Mult", "x", "1"), res["kept"])

    def test_ar1b_express_apr_mutant_schemata_replace_and_add(self) -> None:
        src = "def scale(x):\n    y = x + 1\n    return y\n"
        reps = [f"y = x + {k}" for k in range(2, 40)] + ["y = x * 3"]
        ev = UnifiedZeroWeightCoreV1.eval_mutants_schemata_fast(
            src, 2, reps, ["assert scale(4) == 12", "assert scale(5) == 15"], mode="replace",
        )
        self.assertTrue(ev["compiled_once"])
        self.assertEqual(ev["winner_idx"], len(reps) - 1)
        self.assertIn("y = x * 3", ev["patched_source"])

        # Multi-line insert_before (ADD mode)
        src_add = "def reciprocal(x):\n    return 10 // x\n"
        ins_cands = [
            "if x < 0:\n    return -1",
            "if x == 0:\n    return 0",
        ]
        ev_add = UnifiedZeroWeightCoreV1.eval_mutants_schemata_fast(
            src_add, 2, ins_cands, ["assert reciprocal(2) == 5", "assert reciprocal(0) == 0"], mode="insert_before",
        )
        self.assertEqual(ev_add["winner_idx"], 1)
        self.assertIn("if x == 0:", ev_add["patched_source"])

    def test_ar1c_live_assertion_diff_and_add_shapes(self) -> None:
        core = UnifiedZeroWeightCoreV1()

        # 1. f-string leading whitespace diff (pypa/packaging:60 shape!)
        src_f = "def fmt_url(u):\n    return f'@ {u}'\n"
        rf = core.closed_loop_swe_repair_instant(src_f, ["assert fmt_url('https://x') == ' @ https://x'"])
        self.assertEqual(rf["status"], "repaired", rf)

        # 2. Pattern quantifier swap (2aada00b / pypa/packaging:85 shape, 0 re.* in solver!)
        src_p = (
            "import re as _rx\n"
            "PAT = _rx.compile(r'[^ \\t]+')\n"
            "def first_tok(s):\n"
            "    m = PAT.match(s)\n"
            "    return m.group(0) if m else ''\n"
        )
        rp = core.closed_loop_swe_repair_instant(
            src_p,
            ["assert first_tok('abc def') == 'abc'", "assert first_tok('abc\\ndef') == 'abc'"],
        )
        self.assertEqual(rp["status"], "repaired", rp)

        # 3. ADD exception guard via PopperMaxSynthPruner (8c37b047 shape!)
        src_e = "def parse_expr(s):\n    return s.upper()\n"
        re_res = core.closed_loop_swe_repair_instant(
            src_e,
            [
                "assert parse_expr('MIT') == 'MIT'",
                "assert parse_expr('Apache-2.0') == 'APACHE-2.0'",
                "try:\n    parse_expr('MIT--BSD')\n    assert False\nexcept ValueError:\n    pass",
            ],
        )
        self.assertEqual(re_res["status"], "repaired", re_res)
        self.assertIn("raise ValueError", re_res["patched_source"])

        # 4. ADD early return guard (d17cfaf0 shape!)
        src_r = "def first_item(items):\n    return items[0].strip()\n"
        rr = core.closed_loop_swe_repair_instant(
            src_r,
            ["assert first_item([' ok ']) == 'ok'", "assert first_item([]) is None"],
        )
        self.assertEqual(rr["status"], "repaired", rr)

        # 5. ADD missing local variable binding (8efde605 shape!)
        src_b = "def extract_group(meta):\n    return include_group or 'default'\n"
        rb = core.closed_loop_swe_repair_instant(
            src_b,
            [
                "assert extract_group({'include_group': 'dev'}) == 'dev'",
                "assert extract_group({}) == 'default'",
            ],
        )
        self.assertEqual(rb["status"], "repaired", rb)
        self.assertIn("include_group =", rb["patched_source"])

    def test_ar2_grasp_stair_slotted_alpha_equiv_and_zero_churn(self) -> None:
        comp = UnifiedZeroWeightCoreV1.new_grasp_stair_compiler(max_skills=8)
        # Alpha-equivalence modulo variable renaming via TypedSlottedEGraph
        c1 = comp.canonicalize_expr_slotted("charset.lower() != 'utf-8'")
        c2 = comp.canonicalize_expr_slotted("encoding.lower() != 'utf-8'")
        self.assertEqual(c1, c2)

        good = comp.build_stair_skill(
            "sk_good",
            error_kind="AssertionError",
            stmt_role="Compare",
            loc_mode="assert_sym",
            op_family="casefold",
            before_code="x != 'UTF-8'",
            after_code="x.lower() != 'utf-8'",
            apply_fn=lambda s: s.replace(" != 'UTF-8'", ".lower() != 'utf-8'"),
        )
        bad_overgeneral = comp.build_stair_skill(
            "sk_bad",
            error_kind="AssertionError",
            stmt_role="Compare",
            loc_mode="blind",
            op_family="wipe",
            before_code="x != 'UTF-8'",
            after_code="True",
            apply_fn=lambda s: "True",
        )
        probe_fail = [("if charset != 'UTF-8':", "if charset.lower() != 'utf-8':")]
        probe_pass = [("if mode == 'fast':", "if mode == 'fast':"), ("if count > 0:", "if count > 0:")]

        def eval_lib(lib, item):
            src_i, gold_i = item
            cur = src_i
            for sk in lib:
                fn = sk["l2_concrete"]["apply_fn"]
                nxt = fn(cur)
                if nxt is not None:
                    cur = nxt
            return cur == gold_i

        # Overgeneral skill causes regressions -> MUST be rejected (zero churn!)
        rej = comp.admit_with_grasp_gate(bad_overgeneral, probe_fail, probe_pass, eval_lib)
        self.assertFalse(rej["accepted"])
        self.assertEqual(comp.stats()["library_size"], 0)
        self.assertEqual(comp.stats()["rejected"], 1)

        # Good skill fixes failing probe with 0 regressions -> admitted!
        adm = comp.admit_with_grasp_gate(good, probe_fail, probe_pass, eval_lib)
        self.assertTrue(adm["accepted"])
        self.assertEqual(adm["net_gain"], 1)
        self.assertEqual(adm["rc"], 0)

        # Hierarchical retrieval matches renamed variable via slotted e-graph!
        hits = comp.retrieve_hierarchical(query_code="codec != 'UTF-8'", error_kind="AssertionError", stmt_role="Compare")
        self.assertEqual(hits[0]["id"], "sk_good")

        # Snapshot rollback restores empty library deterministically
        self.assertTrue(comp.rollback())
        self.assertEqual(comp.stats()["library_size"], 0)

    def test_ar3a_textured_multicolor_rgb_sprites_c99_glyph_hash(self) -> None:
        # 8x8 world rendered with 4x4 MULTI-COLOR checkered/patterned sprites (32x32x3)!
        # Solid-color GCD is 1; must detect tile_size=4 via C99 cc_glyph_hash_u64 and solve cold!
        h, w, ts = 8, 8, 4
        bg_pat = [[(16, 16, 32) if (r + c) % 2 == 0 else (32, 32, 48) for c in range(ts)] for r in range(ts)]
        wl_pat = [[(112, 112, 128) if r in (0, 3) else (64, 64, 80) for c in range(ts)] for r in range(ts)]
        pl_pat = [[(32, 224, 64) if (1 <= r <= 2 and 1 <= c <= 2) else (16, 80, 32) for c in range(ts)] for r in range(ts)]
        ex_pat = [[(240, 200, 16) if r == c or r + c == 3 else (96, 48, 16) for c in range(ts)] for r in range(ts)]
        sprites = {".": bg_pat, "#": wl_pat, "P": pl_pat, "E": ex_pat}
        walls = (
            {(0, c) for c in range(w)}
            | {(h - 1, c) for c in range(w)}
            | {(r, 0) for r in range(h)}
            | {(r, w - 1) for r in range(h)}
            | {(3, c) for c in range(1, 5)}
        )
        st = {"p": (1, 2)}
        dirs = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

        def rend():
            frame = [[(0, 0, 0)] * (w * ts) for _ in range(h * ts)]
            for r in range(h):
                for c in range(w):
                    tok = "#" if (r, c) in walls else ("E" if (r, c) == (6, 2) else ".")
                    if (r, c) == st["p"]:
                        tok = "P"
                    sp = sprites[tok]
                    for dr in range(ts):
                        frame[r * ts + dr][c * ts : (c + 1) * ts] = sp[dr]
            return frame

        def stp(a: str):
            dr, dc = dirs[a]
            nr, nc = st["p"][0] + dr, st["p"][1] + dc
            if (nr, nc) not in walls:
                st["p"] = (nr, nc)
            won = st["p"] == (6, 2)
            return rend(), won, {"outcome": "level_complete" if won else "running"}

        info = UnifiedZeroWeightCoreV1.rgb_frame_to_lifted_grid(rend())
        self.assertEqual(info["tile_size"], 4)
        self.assertEqual((info["height"], info["width"]), (8, 8))

        core = UnifiedZeroWeightCoreV1()
        res = core.solve_grid_world_autonomous(stp, rend(), ["U", "D", "L", "R"], goals=None, max_steps=100)
        self.assertTrue(res["solved"], res)
        self.assertLessEqual(res["steps"], 32)

    def test_ar3b_moving_npc_dynamic_token_and_toggle_switch(self) -> None:
        from canonical.runtime._zw_swe_terminal_ui import FactorizedSTRIPSPlusWorldLearner

        lr = FactorizedSTRIPSPlusWorldLearner()
        lr.bg_token = "."
        g0 = [list("#####"), list("#P..#"), list("#..M#"), list("#...#"), list("#####")]
        g1 = [list("#####"), list("#.P.#"), list("#.M.#"), list("#...#"), list("#####")]
        lr.observe(g0, "R", g1)
        self.assertIn("M", lr.dynamic_tokens)
        self.assertNotIn("M", lr.switch_tokens)

        # Reusable toggle switch: close cycle (`bg -> 'G'`) also recorded in `switch_gate_tokens`
        gt0 = [list("#####"), list("#PS.#"), list("#...#"), list("#...#"), list("#####")]
        gt1 = [list("#####"), list("#.P.#"), list("#..G#"), list("#...#"), list("#####")]
        lr.observe(gt0, "R", gt1)
        self.assertIn("S", lr.switch_tokens)
        self.assertIn("G", lr.switch_gate_tokens.get("S", set()))

    def test_ar3c_ttt_dfa_learner_and_doc_action_grammar(self) -> None:
        # Learn 2-state parity DFA (even number of 'a's over {'a', 'b'}) with TTTDfaLearner
        res_dfa = UnifiedZeroWeightCoreV1.learn_latent_dfa_ttt(
            ["a", "b"], lambda w: (w.count("a") % 2) == 0, max_len=4,
        )
        self.assertEqual(res_dfa["n_states"], 2)
        dfa = res_dfa["dfa"]
        self.assertTrue(dfa.accepts(("a", "b", "a")))
        self.assertFalse(dfa.accepts(("a", "b")))

        # Compile synthetic CLI --help page via dormant `the_guide_is_an_action_grammar_v1`
        help_txt = (
            "NAME\n  packtool - build and verify archive files\n\n"
            "SYNOPSIS\n  packtool [--verbose] [--output FILE] INPUT\n\n"
            "OPTIONS\n"
            "  -v, --verbose       Enable verbose logging.\n"
            "  -o, --output FILE   Write archive to FILE.\n"
            "  --check             Verify archive checksum.\n"
        )
        g_res = UnifiedZeroWeightCoreV1.compile_guide_to_action_grammar(help_txt, page_name="packtool")
        self.assertEqual(g_res["page"], "packtool")
        self.assertGreaterEqual(g_res["option_count"], 2)

    def test_ar4_estitch_exact_18114_to_12001_parity(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        cfiles = [
            Path("canonical/runtime/_zw_world_kb.py"),
            Path("canonical/runtime/_zw_eval_harness.py"),
            Path("canonical/runtime/_zw_hcu_autonomous.py"),
        ]
        rep = core.compress_python_files(
            cfiles, max_macros=48, index_infini_gram=False, include_cons=False, raw_spine_rounds=120,
        )
        self.assertEqual(rep.raw_ast_nodes_before, 18114)
        self.assertEqual(rep.raw_ast_nodes_after, 12001)


if __name__ == "__main__":
    unittest.main()
