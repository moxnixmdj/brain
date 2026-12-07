#!/usr/bin/env python3
"""Phase AE deterministic verification suite (0 weights, 0 new regex, 0 `_ = `):
  AE1: `BugProbe` (SCAM '26, arXiv:2609.17844) `ast_call_arg_swap` + `TSSB-3M` (arXiv:2201.12046)
       `ast_kwarg_bool_flip` & `ast_call_drop_kwarg` general AST repair operators (0 templates).
  AE2: Expanded SSR self-play fault injector (`swap_call_args`, `flip_kwarg_bool`, `flip_in_is`)
       verifying harder real-world bug generation + closed-loop zero-LLM repair.
  AE3: Lossless `TreeRePair` vertical parent-child digram folding inside `estitch_compress_corpus`
       with full `@V*` dictionary billing (`true_mdl_nodes` & `mdl_bits`) and strict round-trip check.
  AE4: 100% elimination of `fast_substrate_v1` imports from `unified_zero_weight_core_v1.py`
       (`#7249` legacy imports `7 -> 5`) via native zero-regex `SuffixArrayIndexNative` &
       `SQLiteKnowledgeStoreNative`, preserving kernel `re.*` & `_ = ` invariants.
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import generate_ssr_fault_mutants
from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    estitch_compress_corpus,
    python_ast_to_raw_term,
)


class TestPhaseAEBugProbeTreeRepairZeroFastSub(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_ae1_bugprobe_arg_swap_and_kwarg_bool_flip_and_drop(self) -> None:
        # 1. Positional argument swap (`divmod(b, a)` -> `divmod(a, b)`)
        src_swap = "def quotient_rem(num, den):\n    return divmod(den, num)\n"
        r1 = self.core.futamura.closed_loop_swe_repair(
            src_swap, ["assert quotient_rem(17, 5) == (3, 2)", "assert quotient_rem(20, 6) == (3, 2)"]
        )
        self.assertEqual(r1["status"], "repaired", r1)
        self.assertEqual(r1["repair_mode"], "ast_call_arg_swap")

        # 2. Boolean keyword flip (`reverse=False` -> `reverse=True`)
        src_kw = "def top_desc(xs):\n    return sorted(xs, reverse=False)\n"
        r2 = self.core.futamura.closed_loop_swe_repair(
            src_kw, ["assert top_desc([3, 1, 4, 2]) == [4, 3, 2, 1]", "assert top_desc([9, 0]) == [9, 0]"]
        )
        self.assertEqual(r2["status"], "repaired", r2)
        self.assertEqual(r2["repair_mode"], "ast_kwarg_bool_flip")

        # 3. Spurious keyword drop (`sorted(xs, reverse=True)` where ascending wanted — custom fn kwarg)
        src_dk = (
            "def fmt(x, *, wrap=False):\n"
            "    return f'[{x}]' if wrap else str(x)\n"
            "def show(v):\n"
            "    return fmt(v, wrap=True)\n"
        )
        r3 = self.core.futamura.closed_loop_swe_repair(
            src_dk, ["assert show(7) == '7'", "assert show('ok') == 'ok'"]
        )
        self.assertEqual(r3["status"], "repaired", r3)
        self.assertIn(r3["repair_mode"], ("ast_kwarg_bool_flip", "ast_call_drop_kwarg"))

    def test_ae2_harder_ssr_fault_classes_injected_and_repaired(self) -> None:
        src = (
            "def rank_ratio(a, b, allowed):\n"
            "    if a not in allowed:\n"
            "        return None\n"
            "    q, _ = divmod(a, b)\n"
            "    return sorted([q, b], reverse=True)\n"
        )
        tests = [
            "assert rank_ratio(17, 5, {17, 20}) == [5, 3]",
            "assert rank_ratio(99, 5, {17, 20}) is None",
            "assert rank_ratio(20, 3, {17, 20}) == [6, 3]",
        ]
        muts = generate_ssr_fault_mutants(src, tests, max_mutants=10)
        kinds = {m["fault_kind"] for m in muts}
        self.assertTrue({"flip_in_is", "swap_call_args", "flip_kwarg_bool"}.issubset(kinds), kinds)

        c = UnifiedZeroWeightCoreV1()
        fly = c.run_continual_self_play_flywheel(
            [{"entity": "hard_ssr.py", "source": src, "test_cases": tests}],
            max_mutants_per_program=6,
        )
        self.assertGreaterEqual(fly["mutants_injected"], 3, fly)
        self.assertEqual(fly["mutants_solved"], fly["mutants_injected"], fly)

    def test_ae3_lossless_treerepair_improves_raw_ast_compression_and_true_mdl(self) -> None:
        files = [
            Path("canonical/runtime/_zw_world_kb.py"),
            Path("canonical/runtime/_zw_eval_harness.py"),
            Path("canonical/runtime/_zw_hcu_autonomous.py"),
        ]
        raw_terms = [
            python_ast_to_raw_term(nd)
            for p in files
            for nd in ast.parse(p.read_text(encoding="utf-8")).body
            if isinstance(nd, (ast.FunctionDef, ast.ClassDef))
        ]
        _, rep = estitch_compress_corpus(raw_terms, max_macros=48, max_spine_rounds=120)
        # Previously 18114 -> 12522 (1.447x), true_mdl_compression_ratio=1.299x
        self.assertLess(rep.total_nodes_after, 12200, rep)
        self.assertGreater(rep.node_compression_ratio, 1.48, rep)
        self.assertGreater(rep.true_mdl_compression_ratio, 1.32, rep)
        self.assertGreater(rep.mdl_compression_ratio, 1.10, rep)

    def test_ae4_native_suffix_array_and_sqlite_kb_zero_fast_substrate_imports(self) -> None:
        # SuffixArrayIndexNative count + next_token + save/load roundtrip
        toks = ["def", "foo", "(", "x", ")", ":", "return", "x", "+", "1", "def", "foo", "(", "y", ")", ":", "return", "y", "+", "1"]
        sa = self.core.build_suffix_index(toks)
        self.assertEqual(sa.count(["def", "foo"]), 2)
        eff_n, dist = sa.next_token_distribution(["def", "foo", "("])
        self.assertGreaterEqual(eff_n, 4)
        self.assertTrue(any(t in ("x", "y") for t, _ in dist), dist)
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "sa.json"
            sa.save(sp)
            sa2 = type(sa).load(sp)
            self.assertEqual(sa2.count(["return"]), 2)

        # SQLiteKnowledgeStoreNative FTS5 BM25 + SPO multihop BFS (0 regex!)
        kb = self.core.get_knowledge_store(":memory:")
        try:
            kb.add_documents_bulk([
                ("d1", "TreeRePair Compression", "Lossless straight-line tree grammar digram folding", "paper"),
                ("d2", "Suffix Arrays", "Sub-millisecond unbounded n-gram indexing", "paper"),
            ])
            hits = kb.search_docs("digram grammar compression!", limit=3)
            self.assertEqual(hits[0]["doc_id"], "d1")
            kb.add_triples([("earth", "orbits", "sun", "astro"), ("sun", "inside", "milky_way", "astro")])
            path = kb.multihop_path("earth", "milky_way", max_hops=3)
            self.assertEqual(path, [("earth", "orbits", "sun"), ("sun", "inside", "milky_way")])
        finally:
            kb.close()

        # Verify ZERO `fast_substrate_v1` imports & <= 5 total `#7249` legacy imports
        core_txt = Path("canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
        self.assertNotIn("from canonical.runtime.fast_substrate_v1", core_txt)
        legacy_hits = sum(
            1
            for ln in core_txt.splitlines()
            if ln.strip().startswith("from canonical.runtime.")
            and any(
                m in ln
                for m in ("fast_substrate_v1", "zero_weight_swe_v1", "zero_weight_env_v1", "zero_weight_nl_cas_v1")
            )
        )
        self.assertLessEqual(legacy_hits, 5, f"expected <=5 #7249 imports, found {legacy_hits}")

        for rel, allowed_re in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_symbolic_math.py", 0),
            ("canonical/runtime/_zw_swe_terminal_ui.py", 1),
        ]:
            txt = Path(rel).read_text(encoding="utf-8")
            self.assertEqual(sum(1 for l in txt.splitlines() if l.strip().startswith("_ = ")), 0, rel)
            re_hits = sum(
                1
                for nd in ast.walk(ast.parse(txt))
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
            self.assertLessEqual(re_hits, allowed_re, f"{rel}: {re_hits} re.*")


if __name__ == "__main__":
    unittest.main()
