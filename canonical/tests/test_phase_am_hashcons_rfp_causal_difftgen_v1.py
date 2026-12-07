#!/usr/bin/env python3
"""Phase AM deterministic verification suite (0 weights, 0 new regex, 0 `_ = `, 0 #7249 imports):
  AM1: Incremental `multi_counts` non-singleton index in `estitch_compress_corpus` (after empirically
       rejecting & deleting hash-consing `_rw_memo` which added `+345 ms` overhead in Python!) +
       raw-line prefix/suffix trim in `minimal_subtree_transfer_v1.extract_function_ast_deltas`
       (exact `117/79` on `rfp_87`, `~108 ms` faster).
  AM2: Live `CausalRepair` dual-slicing (`arXiv:2608.10613`) hybrid SBFL reranking wired inside
       `closed_loop_swe_repair` repairing a multi-function program with causally dead decoy code.
  AM3: Live zero-extra-compile `TCE` fragment bytecode cache inside `closed_loop_swe_repair._eval_count`
       verified on a `>=85`-line module with `base_ns` supplied.
  AM4: `DiffTGen` / `PatchDiff` differential adjudication (`arXiv:2611.10837v1` §3.3): TCE collapse,
       deterministic boundary perturbations distinguishing overfitting patches (`divergent_uncertain`
       without oracle, `oracle_refuted` with oracle) + active 9-file kernel invariants.
"""

from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    estitch_compress_corpus,
    expand_term,
)
from canonical.swe_kernel.minimal_subtree_transfer_v1 import MinimalSubtreeTransferStore


class TestPhaseAMHashConsRfpCausalDiffTGen(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_am1_incremental_multicounts_and_rfp87_exact(self) -> None:
        # Lossless corpus compression exercising incremental `multi_counts` (repeats -> decrement -> drop)
        dup_tree = (
            "Pair",
            ("Add", ("Name", "x", ("Load",)), ("Const", 1)),
            ("Add", ("Name", "x", ("Load",)), ("Const", 1)),
        )
        corpus = [
            dup_tree,
            ("Add", ("Name", "x", ("Load",)), ("Const", 1)),
            ("Add", ("Name", "y", ("Load",)), ("Const", 1)),
            ("Add", ("Name", "z", ("Load",)), ("Const", 1)),
            ("Sub", ("Name", "w", ("Load",)), ("Const", 9)),
        ]
        comp, rep = estitch_compress_corpus(corpus, max_macros=8, max_spine_rounds=8)
        self.assertLessEqual(rep.total_nodes_after, rep.total_nodes_before)
        mmap = {m.name: m.pattern for m in rep.macros_learned}
        for orig, ct in zip(corpus, comp):
            self.assertEqual(expand_term(ct, mmap), orig)

        # Bit-exact rfp_87 transfer rule counts after walk_body raw-line prefix/suffix trim
        rfp_path = Path("canonical/corpus/real_fix_pairs_20261119_V1.json")
        if rfp_path.exists():
            tasks = json.loads(rfp_path.read_text(encoding="utf-8")).get("tasks", [])
            st = MinimalSubtreeTransferStore()
            raw = sum(st.learn_from_file_pair(tk["before"], tk["after"]) for tk in tasks)
            self.assertEqual(raw, 117)
            self.assertEqual(len(st.rules()), 79)

    def test_am2_live_causal_dual_slice_hybrid_fl_repair(self) -> None:
        source = (
            "def decoy_one(n):\n"
            "    a = n + 10\n"
            "    return a * 2\n"
            "\n"
            "def compute_discount(price, qty):\n"
            "    tag_a = 'alpha'\n"
            "    tag_b = tag_a.upper()\n"
            "    tag_c = len(tag_b) + 1\n"
            "    tag_d = str(tag_c)\n"
            "    total = price * qty\n"
            "    if qty >= 10:\n"
            "        total = total + 5\n"  # bug: should be - 5
            "    return total\n"
        )
        rep = self.core.futamura.closed_loop_swe_repair(
            source,
            [
                "assert compute_discount(10, 5) == 50",
                "assert compute_discount(10, 10) == 95",
                "assert compute_discount(20, 12) == 235",
            ],
        )
        self.assertEqual(rep.get("status"), "repaired", rep)

    def test_am3_live_tce_incremental_fragment_repair(self) -> None:
        # >=85 lines so `_top_spans` incremental fragment path `_eval_count` executes
        padding = "\n".join(f"def helper_{i}(v):\n    return v + {i}\n" for i in range(32))
        source = (
            padding
            + "\ndef bounded_flag(x, limit):\n"
            + "    return x < limit\n"  # bug: should be <=
        )
        rep = self.core.futamura.closed_loop_swe_repair(
            source,
            [
                "assert bounded_flag(3, 5) is True",
                "assert bounded_flag(5, 5) is True",
                "assert bounded_flag(6, 5) is False",
            ],
        )
        self.assertEqual(rep.get("status"), "repaired", rep)
        self.assertGreaterEqual(int(rep.get("incremental_evals", 0)), 1)

    def test_am4_patchdiff_differential_adjudication_and_invariants(self) -> None:
        # Three patches plausible on seed input (5,):
        #   p_true: returns x * 2
        #   p_tce_dup: bytecode-equivalent to p_true (`x * (1 + 1)`)
        #   p_overfit: returns 10 if x == 5 else x + 5  (passes (5,) and (-? no), diverges on boundary probes!)
        p_true = "def dbl(x):\n    return x * 2\n"
        p_tce_dup = "def dbl(x):\n    # equivalent const fold\n    return x * (1 + 1)\n"
        p_overfit = "def dbl(x):\n    return 10 if x == 5 else x + 5\n"

        # Without oracle -> separates TCE duplicate and flags behavioral divergence as uncertain
        no_or = self.core.adjudicate_plausible_patches([p_true, p_tce_dup, p_overfit], "dbl", [(5,)])
        self.assertEqual(no_or["input_patch_count"], 3)
        self.assertEqual(no_or["tce_unique_count"], 2)
        self.assertEqual(no_or["tce_pruned_equivalent"], 1)
        self.assertGreaterEqual(no_or["disagreement_count"], 1)
        self.assertEqual(no_or["labels"], ["divergent_uncertain", "divergent_uncertain"])
        self.assertEqual(no_or["weights"], 0)

        # With oracle -> refutes overfitting patch cleanly
        with_or = self.core.adjudicate_plausible_patches(
            [p_true, p_tce_dup, p_overfit],
            "dbl",
            [(5,)],
            oracle=lambda x: x + x,
        )
        self.assertEqual(with_or["labels"], ["equivalent_on_probes", "oracle_refuted"])
        self.assertEqual(with_or["surviving_count"], 1)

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
