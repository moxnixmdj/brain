"""Phase AN Verification Suite — 0 neural weights, $0.00, strictly SHA+line disjoint.

Covers:
  - AN1: `MinimalSubtreeTransferStore` fixes (module-level `propose_source_rewrites`,
    specificity-first `apply_to_expr` ranking, 1-shot introduced-symbol preservation,
    `learn_from_unified_diff`, exact `rfp_87` `117/79` invariance, and
    `build_disjoint_subtree_transfer_store` zero-leakage proof).
  - AN2: Universal `TSSB-3M` (arXiv:2201.12046) Python 3 compositional AST operators
    (ternary collapse, `or -> is None` ternary, `BoolOp`/`BinOp` reorder & drop,
    `ast_call_drop_arg`, `super()` / `object` base cleanup, case-norm string compare,
    unary unwrap, same-line ident swap, scope Damerau-Levenshtein <= 2 typo repair,
    and table-driven exception-tuple widener).
  - AN3: Phase AM3 fragment TCE `nonlocal tce_pruned` fix + live excavation of
    `executable_simulator_mental_model_v1` (re=0) + `semantic_ir_v1` abstract
    interpretation FL prioritization, pre-exec `PROVEN_OOB_UPPER_INCLUSIVE` pruning,
    and `abstract_prune_expr_candidates` (`forward_backward_prunes_candidate`).
"""
from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import (
    _edit_dist_le_2,
    generate_structural_ast_candidates,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.minimal_subtree_transfer_v1 import MinimalSubtreeTransferStore


class TestPhaseANTssbTransferAbstractPruneV1(unittest.TestCase):
    def test_an1_one_shot_introduced_symbol_and_module_level_transfer(self) -> None:
        # Module-level assignment (previously skipped when _collect_functions was empty!)
        st = MinimalSubtreeTransferStore(allow_one_scope_hole=True)
        dm = st.learn_from_unified_diff(
            "-lhs_value = environment[environment_key]\n"
            "+lhs_value = _lookup_environment(environment, environment_key)\n"
        )
        self.assertEqual(dm["pairs_seen"], 1)
        self.assertGreaterEqual(dm["rules_added"], 1)
        props = st.propose_source_rewrites("rhs_value = environment[environment_key]\n")
        rendered = [ast.unparse(ast.parse(p["source"])).strip() for p in props]
        self.assertIn("rhs_value = _lookup_environment(environment, environment_key)", rendered)
        # Ensure both `line` and `lineno` keys are populated
        self.assertTrue(all("line" in p and "lineno" in p for p in props))

        # Function-level Plotkin LGG list-to-helper 1-shot transfer across literal change
        st2 = MinimalSubtreeTransferStore(allow_one_scope_hole=True)
        st2.learn_from_unified_diff(
            '-return self._from_markers([self._markers, "and", other._markers])\n'
            '+return self._from_markers(_join_markers(self._markers, "and", other._markers))\n'
        )
        cands = generate_structural_ast_candidates(
            'def _f():\n    return self._from_markers([self._markers, "or", other._markers])\n',
            (),
            transfer_store=st2,
            max_candidates=160,
        )
        want = ast.unparse(
            ast.parse('def _f():\n    return self._from_markers(_join_markers(self._markers, "or", other._markers))\n')
        ).strip()
        self.assertTrue(any(ast.unparse(ast.parse(cs)).strip() == want for _, _, _, cs in cands))

        # E-Stitch compression preserves introduced symbols side-table
        st.compress_library_estitch()
        props_after = st.propose_source_rewrites("rhs_value = environment[environment_key]\n")
        self.assertIn(
            "rhs_value = _lookup_environment(environment, environment_key)",
            [ast.unparse(ast.parse(p["source"])).strip() for p in props_after],
        )

    def test_an1_disjoint_store_zero_leakage_and_rfp87_contract(self) -> None:
        root = Path(__file__).resolve().parents[2]
        rfp_path = root / "canonical/corpus/real_fix_pairs_20261119_V1.json"
        if rfp_path.exists():
            st87 = MinimalSubtreeTransferStore(allow_one_scope_hole=True)
            rows = json.loads(rfp_path.read_text(encoding="utf-8")).get("tasks", [])
            raw = sum(st87.learn_from_file_pair(tk["before"], tk["after"]) for tk in rows)
            self.assertEqual(raw, 117)
            self.assertEqual(len(st87.rules()), 79)

        core = UnifiedZeroWeightCoreV1()
        dstore, meta = core.build_disjoint_subtree_transfer_store()
        self.assertEqual(meta["blind_sha_overlap"], 0)
        self.assertEqual(meta["blind_line_overlap"], 0)
        self.assertEqual(meta["weights"], 0)
        self.assertGreater(meta["excluded_sha_hits"], 0)
        self.assertGreater(meta["unique_rules"], 100)
        self.assertGreater(meta["zero_hole_rules"], 50)
        self.assertGreater(len(dstore.rules()), 100)

    def test_an2_universal_tssb3m_compositional_operators(self) -> None:
        cases = [
            ("class Foo(object):\n    pass\n", "class Foo:\n    pass", "ast_class_drop_object_base"),
            ("super(Sub, self).run(x)\n", "super().run(x)", "ast_super_zero_arg"),
            ("x = a if a else b\n", "x = a or b", "ast_ifexp_to_or"),
            ("x = a if c else b\n", "x = a", "ast_ifexp_drop_branch"),
            ("x = a or b\n", "x = b if a is None else a", "ast_or_to_none_ifexp"),
            ("f(a, b)\n", "f(a)", "ast_call_drop_arg"),
            ("y = ts - epoch\n", "y = ts", "ast_binop_drop_operand"),
            ("y = a - b\n", "y = b - a", "ast_binop_swap_operands"),
            ("z = a or b or c\n", "z = a or c or b", "ast_bool_swap_operands"),
            ("if charset != 'UTF-8':\n    pass\n", "if charset.lower() != 'utf-8':\n    pass", "ast_case_norm_cmp"),
            ("if x:\n    pass\n", "if x is not None:\n    pass", "ast_none_truthy_toggle"),
            ("v = not flag\n", "v = flag", "ast_unary_unwrap"),
            ("def _f():\n    return d.get(k)\n", "def _f():\n    return d[k]", "ast_call_unwrap_expr"),
            ("items = ['a', 'b']\n", "items = ['a']", "ast_container_edit"),
            ("from m import a, b\n", "from m import a", "ast_import_drop_alias"),
            ("y = fn(left, right)\n", "y = fn(right, left)", "ast_call_arg_swap"),
        ]
        for before, expected, _hint in cases:
            want = ast.unparse(ast.parse(expected)).strip()
            cands = generate_structural_ast_candidates(before, (), max_candidates=160)
            got = {ast.unparse(ast.parse(cs)).strip() for _, _, _, cs in cands}
            self.assertIn(want, got, f"missing expected transform {before.strip()!r} -> {want!r}")

        # Scope-grounded Damerau-Levenshtein <= 2 typo repair
        self.assertTrue(_edit_dist_le_2("couner", "counter"))
        self.assertTrue(_edit_dist_le_2("coutner", "counter"))
        self.assertFalse(_edit_dist_le_2("alpha", "omega"))
        typo_src = "def inc(counter):\n    return coutner + 1\n"
        tcands = generate_structural_ast_candidates(typo_src, (2,), scope_source=typo_src, max_candidates=160)
        self.assertTrue(
            any("return counter + 1" in cs and op == "ast_scope_typo_fix" for op, _, _, cs in tcands)
        )

    def test_an2_table_driven_exception_widener_preserved(self) -> None:
        src1 = "def f():\n    try:\n        pass\n    except (TypeError, ValueError):\n        pass\n"
        c1 = generate_structural_ast_candidates(src1, (4,), max_candidates=160)
        self.assertTrue(any(op == "ast_except_add_overflow" and "OverflowError" in cs for op, _, _, cs in c1))
        src2 = "def f():\n    try:\n        pass\n    except (KeyError,):\n        pass\n"
        c2 = generate_structural_ast_candidates(src2, (4,), max_candidates=160)
        self.assertTrue(any(op == "ast_except_add_attr" and "AttributeError" in cs for op, _, _, cs in c2))

    def test_an3_live_abstract_interpretation_fl_and_pruning(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        # 1. Forward-backward interval abstract pruning (prunes -5 and x-10, keeps x+1, x*2, x+5)
        ap = core.abstract_prune_expr_candidates(
            ["x - 10", "x + 1", "-5", "x * 2", "x + 5"],
            {"x": (1, 5)},
            (6, 20),
        )
        self.assertEqual(set(ap["pruned"]), {"x - 10", "-5"})
        self.assertEqual(ap["pruned_count"], 2)
        self.assertEqual(ap["kept"], ["x + 1", "x * 2", "x + 5"])

        # 2. Live OOB loop-bound repair with static PROVEN_OOB_UPPER_INCLUSIVE finding
        oob_src = (
            "def sum_items(arr):\n"
            "    total = 0\n"
            "    for i in range(0, len(arr) + 1):\n"
            "        total += arr[i]\n"
            "    return total\n"
        )
        res = core.closed_loop_swe_repair_instant(
            oob_src,
            ["assert sum_items([1, 2, 3]) == 6", "assert sum_items([]) == 0"],
        )
        self.assertEqual(res["status"], "repaired")
        self.assertGreaterEqual(int(res.get("abstract_findings", 0)), 1)
        self.assertLessEqual(int(res.get("candidates_tried", 99)), 2)

        # 3. Fresh core (no Stage 0 skill hit from #2): verifies abstract_findings + pruning keys
        oob_prune_src = (
            "def sum_pos(arr, bias):\n"
            "    total = bias\n"
            "    for i in range(0, len(arr) + 1):\n"
            "        total = total + arr[i]\n"
            "    return total\n"
        )
        fresh_core = UnifiedZeroWeightCoreV1()
        res_p = fresh_core.closed_loop_swe_repair_instant(
            oob_prune_src,
            ["assert sum_pos([2, 3], 1) == 6", "assert sum_pos([], 4) == 4"],
        )
        self.assertEqual(res_p["status"], "repaired")
        self.assertGreaterEqual(int(res_p.get("abstract_findings", 0)), 1)
        self.assertIn("abstract_pruned", res_p)
        self.assertIn("tce_pruned", res_p)

        # 4. Verify organ promotion: hot_loop rose from 47 -> 48 (facade 83 -> 82, probe_only 0)
        from canonical.runtime._zw_swe_terminal_ui import audit_organ_call_tiers
        tier = audit_organ_call_tiers()
        self.assertEqual(tier["total"], 130)
        self.assertGreaterEqual(tier["hot_loop"], 48)
        self.assertEqual(tier["probe_only"], 0)

    def test_an3_fragment_tce_nonlocal_fix_no_unbound_local(self) -> None:
        # Verify `_eval_count` declares `tce_pruned` in `nonlocal` via AST inspection
        root = Path(__file__).resolve().parents[2]
        src = (root / "canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        found = False
        for n in ast.walk(tree):
            if isinstance(n, ast.FunctionDef) and n.name == "_eval_count":
                nl_names = {nm for s in n.body if isinstance(s, ast.Nonlocal) for nm in s.names}
                self.assertIn("tce_pruned", nl_names)
                found = True
        self.assertTrue(found)


if __name__ == "__main__":
    unittest.main()
