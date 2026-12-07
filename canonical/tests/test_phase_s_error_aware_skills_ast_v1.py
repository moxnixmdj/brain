"""Phase S verification:
  S1. `instant_swe_skill_store_v1._changed_region` Compare/BinOp/BoolOp/UnaryOp fix
      unlocking 1-shot continual skill transfer for boundary & operator repairs.
  S2. 3-corpus SHA-disjoint C99 `ASTDiffFMIndex` (`571` commits, `0` blind overlap) +
      `bootstrap_swe_skill_store_from_disjoint_corpora` (`39` real verified AST skills).
  S3. Error-Aware L# no-op pruning (Kruger et al., arXiv:2602.21674) in
      `solve_arc3_raw_grid_interactive` — online action deltas & blocked-color learning,
      refutable on pushable objects, zero hardcoded colors/action names.
  S4. 5 general algebraic Python AST rewrite classes (zero task names, zero regex).
  S5. `verified_skill_crystallizer_v1` parameterized rule anti-unification & transfer.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import generate_structural_ast_candidates
from canonical.runtime.instant_swe_skill_store_v1 import _changed_region
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestPhaseSErrorAwareSkillsAstV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_changed_region_and_one_shot_compare_skill_transfer(self) -> None:
        reg_cmp = _changed_region("def f(x):\n    return x > 5\n", "def f(x):\n    return x >= 5\n")
        self.assertIsNotNone(reg_cmp)
        assert reg_cmp is not None
        self.assertEqual(reg_cmp[2], "expr")
        self.assertIsInstance(reg_cmp[0], ast.Compare)

        reg_bin = _changed_region("def f(a, b):\n    return a + b\n", "def f(a, b):\n    return a - b\n")
        self.assertIsNotNone(reg_bin)
        assert reg_bin is not None
        self.assertIsInstance(reg_bin[0], ast.BinOp)

        fresh = UnifiedZeroWeightCoreV1()
        ra = fresh.closed_loop_swe_repair_instant(
            "def ok_age(a):\n    return a > 18\n",
            ["assert ok_age(18) is True", "assert ok_age(17) is False"],
        )
        self.assertEqual(ra["status"], "repaired")
        self.assertTrue(ra["skill_induced"])

        rb = fresh.closed_loop_swe_repair_instant(
            "def ok_qty(q):\n    return q > 18\n",
            ["assert ok_qty(18) is True", "assert ok_qty(17) is False"],
        )
        self.assertEqual(rb["status"], "repaired")
        self.assertEqual(rb["repair_mode"], "instant_skill_store")
        self.assertEqual(rb["candidates_tried"], 1)

    def test_02_three_corpus_disjoint_fm_index_includes_rfc_grammar(self) -> None:
        idx, meta = self.core.build_disjoint_repo_ast_diff_fm_index()
        self.assertEqual(meta["blind_overlap"], 0)
        self.assertGreaterEqual(meta["records"], 550)
        self.assertGreaterEqual(meta["grammar_added"], 90)
        self.assertGreaterEqual(meta["overlap_excluded"], 10)
        self.assertEqual(meta["backend"], "c99_fm")
        self.assertGreater(meta["bytes"], 150000)
        self.assertIsNotNone(idx.query_shape("if x is None:"))

    def test_03_bootstrap_real_disjoint_swe_skills(self) -> None:
        fresh = UnifiedZeroWeightCoreV1()
        bs = fresh.bootstrap_swe_skill_store_from_disjoint_corpora()
        self.assertEqual(bs["blind_overlap"], 0)
        self.assertEqual(bs["weights"], 0)
        self.assertGreaterEqual(bs["scanned_disjoint_pairs"], 180)
        self.assertGreaterEqual(bs["skills_admitted"], 30)
        self.assertGreaterEqual(bs["overlap_excluded"], 10)

    def test_04_arc3_error_aware_lsharp_learns_deltas_and_prunes_walls(self) -> None:
        h, w = 7, 7
        walls = (
            {(0, c) for c in range(w)}
            | {(h - 1, c) for c in range(w)}
            | {(r, 0) for r in range(h)}
            | {(r, w - 1) for r in range(h)}
            | {(2, 2), (2, 3), (2, 4), (4, 2), (4, 3)}
        )
        st = {"r": 1, "c": 1, "key": False}

        def _render() -> list[list[int]]:
            g = [[0] * w for _ in range(h)]
            for wr, wc in walls:
                g[wr][wc] = 5
            if not st["key"]:
                g[1][4] = 3
            g[3][5] = 2 if st["key"] else 4
            g[st["r"]][st["c"]] = 1
            return g

        def _reset() -> list[list[int]]:
            st.update({"r": 1, "c": 1, "key": False})
            return _render()

        # Deliberately opaque action names to prove zero action-name hardcoding
        delta_map = {"act_n": (-1, 0), "act_s": (1, 0), "act_w": (0, -1), "act_e": (0, 1)}

        def _step(a: str) -> tuple[list[list[int]], bool]:
            dr, dc = delta_map[a]
            nr, nc = st["r"] + dr, st["c"] + dc
            if (nr, nc) not in walls and not ((nr, nc) == (3, 5) and not st["key"]):
                st["r"], st["c"] = nr, nc
            if (st["r"], st["c"]) == (1, 4):
                st["key"] = True
            return _render(), (st["key"] and (st["r"], st["c"]) == (3, 5))

        res = self.core.solve_arc3_raw_grid_interactive(
            _reset, _step, ["act_n", "act_s", "act_w", "act_e"], max_steps=160
        )
        self.assertTrue(res["solved"])
        self.assertEqual(len(res["solution_path"]), 6)
        self.assertGreater(res["error_aware_pruned"], 20)
        self.assertIn(5, res["blocked_neighbor_colors"])
        self.assertGreater(res["rhae_action_ratio"], 3.0)
        self.assertEqual(res["learned_act_deltas"]["act_e"], [0, 1])

    def test_05_arc3_error_aware_refutes_pushable_box_color(self) -> None:
        # 1-row 5-cell pushable box: actor=1 pushes box=6 right to goal=2 at col 4
        # Initially pushing left against wall=5 is noop; pushing right onto box=6 MOVES!
        st = {"a": 1, "b": 2}

        def _render() -> list[list[int]]:
            row = [5, 0, 0, 0, 2, 5]
            row[st["b"]] = 6
            row[st["a"]] = 1
            return [row]

        def _reset() -> list[list[int]]:
            st.update({"a": 1, "b": 2})
            return _render()

        def _step(act: str) -> tuple[list[list[int]], bool]:
            dc = -1 if act == "l" else 1
            na = st["a"] + dc
            if na in (0, 5):
                return _render(), False
            if na == st["b"]:
                nb = st["b"] + dc
                if nb in (0, 5):
                    return _render(), False
                st["a"], st["b"] = na, nb
            else:
                st["a"] = na
            return _render(), (st["b"] == 4)

        res = self.core.solve_arc3_raw_grid_interactive(_reset, _step, ["l", "r"], max_steps=40)
        self.assertTrue(res["solved"])
        self.assertNotIn(6, res["blocked_neighbor_colors"])

    def test_06_general_algebraic_ast_operators(self) -> None:
        def _ops(src: str) -> dict[str, list[str]]:
            out: dict[str, list[str]] = {}
            for op, _, _, ps in generate_structural_ast_candidates(src, (), max_candidates=120):
                out.setdefault(op, []).append(ast.unparse(ast.parse(ps)).strip())
            return out

        o1 = _ops("if val == '':\n    pass\n")
        self.assertTrue(
            any("isinstance(val, str) and val == ''" in s for s in o1.get("ast_type_guard_eq", ())),
            o1.keys(),
        )
        o2 = _ops("res = [item]\n")
        self.assertIn("res = [item] if item else []", o2.get("ast_cond_empty_container", ()))
        o3 = _ops("s = \"bad '{path}'\".format(path=p)\n")
        self.assertTrue(
            any("{path!r}" in s for s in o3.get("ast_format_repr_conv", ())),
            o3.get("ast_format_repr_conv"),
        )
        o4 = _ops("return node_label, node\n")
        self.assertIn("return (node.label, node)", o4.get("ast_underscore_to_attr", ()))
        o5 = _ops("return env.runner.invoke(fn, arg)\n")
        self.assertIn("return env.runner.invoke(fn, arg, env)", o5.get("ast_pass_root_receiver", ()))

    def test_07_crystallize_verified_code_rule_and_zero_added_regex(self) -> None:
        cr = self.core.crystallize_verified_code_rule(
            "def f(a):\n    return a.split('@', 1)\n",
            "def f(a):\n    return a.rsplit('@', 1)\n",
            target_source="def g(host):\n    return host.split(':', 1)\n",
        )
        self.assertTrue(cr["crystallized"])
        self.assertEqual(cr["weights"], 0)
        self.assertTrue(any("rsplit(':', 1)" in c for c in cr["candidates"]))

        # Verify active 9-file kernel invariants still hold
        re_calls = 0
        for fn in (
            "unified_zero_weight_core_v1.py",
            "_zw_accel.py",
            "_zw_symbolic_math.py",
            "_zw_world_kb.py",
            "_zw_discrete_algs.py",
            "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py",
            "_zw_hcu_autonomous.py",
            "_zw_eval_harness.py",
        ):
            tree = ast.parse((REPO_ROOT / "canonical" / "runtime" / fn).read_text(encoding="utf-8"))
            for n in ast.walk(tree):
                if (
                    isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute)
                    and isinstance(n.func.value, ast.Name)
                    and n.func.value.id == "re"
                ):
                    re_calls += 1
        self.assertEqual(re_calls, 1)


if __name__ == "__main__":
    unittest.main()
