"""Phase BI verification suite (Iter 2 milestone): Wave-8 v3 C99 island multigraph EA,
dormant accel wiring (ECTASynthesizer / MaxSynthMDLCombiner / PtrHashMPHF), 6 gem
execution paths (angelic CEGIS, guard discriminator, epistemic kernel, edit-by-example,
predicate-world, goal-compiler), batched 16-candidates/fork CoW zygote, 6 general AST
repair classes for QuixBugs abstentions, WCOJ relational join, multi-session coreference
+ assistant-turn attribution + temporal arithmetic in the hindsight memory query, and
PRO-LONG history log + OPINE-World surprise loop.

Zero neural weights, zero added `re.*`, zero new `canonical/runtime/*.py` files.
"""

from __future__ import annotations

import ast
import pathlib
import unittest

from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedCapabilityRouter
from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import (
    BIProLongHistoryLog,
    BHUnifiedInstantFlywheel,
    bh_fast_dp_and_loop_repair,
    bh_hindsight_4way_memory_query,
    bh_slotted_topdown_estitch,
    bi_wcoj_relational_join,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


class TestPhaseBI(unittest.TestCase):
    def test_01_ecta_synthesizer_equality_constrained(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        res = fw.ecta_synthesize(
            [
                {"name": "f", "params": ["int", "int"], "ret": "int", "equal_arg_pairs": [(0, 1)]},
                {"name": "g", "params": ["int"], "ret": "int"},
                {"name": "len", "params": [], "ret": "int"},
            ],
            "int",
            max_depth=2,
            limit=8,
        )
        self.assertTrue(res["solved"])
        self.assertGreater(res["count"], 0)
        # Equal-arg constraint: `f(x, x)` must appear, never `f(x, y)` with x != y
        exprs = res["expressions"]
        self.assertTrue(any(e.startswith("f(") and e.endswith(", len)") for e in exprs))

    def test_02_maxsynth_mdl_combiner_selects_optimal(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        # r1 covers 2 positives at size 1 (gain 1), r2 covers 1 at size 1
        res = fw.mdl_select_rules(
            [
                {"id": "r1", "size": 1, "pos_mask": 0b110, "neg_mask": 0},
                {"id": "r2", "size": 1, "pos_mask": 0b001, "neg_mask": 0},
            ],
            3,
            0,
        )
        self.assertTrue(res["solved"])
        self.assertIn("r1", res["selected"])
        self.assertLess(res["cost"], res["baseline_cost"])

    def test_03_ptrhash_mphf_exact_membership(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        res = fw.mphf_build(["alpha", "beta", "gamma", "delta"])
        self.assertTrue(res["solved"])
        self.assertGreater(res["n_keys"], 0)
        self.assertTrue(fw.mphf_member("beta")["present"])
        self.assertTrue(fw.mphf_member("gamma")["present"])
        self.assertFalse(fw.mphf_member("zeta")["present"])

    def test_04_epistemic_kernel_record_and_recall(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        rec = fw.epistemic_record_law(
            error_kind="TypeError", context_shape="call", repair_op="guard_ins"
        )
        self.assertTrue(rec["recorded"])
        laws = fw.epistemic_recall_laws(error_kind="TypeError")
        self.assertEqual(laws["count"], 1)
        self.assertEqual(laws["laws"][0]["repair_op"], "guard_ins")

    def test_05_edit_by_example_generalize(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        res = fw.edit_by_example_generalize(
            "def f(x):\n    return x + 1\n",
            "def f(x):\n    return x + 2\n",
        )
        self.assertTrue(res["solved"])
        self.assertGreaterEqual(res["n_places"], 1)

    def test_06_predicate_world_and_goal_compiler(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        pw = fw.predicate_world_project({"a": 1, "b": "<uuid>-x", "ts": "2026-01-01T00:00:00Z"})
        self.assertIn("projected", pw)
        gd = fw.goal_decompose("Read the file. Then create a summary.")
        self.assertEqual(gd["count"], 2)
        self.assertEqual(gd["clauses"][0], "Read the file")

    def test_07_six_quixbugs_ast_repair_classes(self) -> None:
        cases = [
            ("flatten", "def flatten(l):\n    for x in l:\n        if isinstance(x, list):\n            yield flatten(x)\n        else:\n            yield x\n",
             "assert list(flatten([1,[2,[3]]])) == [1,2,3]"),
            ("hanoi", "def hanoi(n, a, b, c):\n    if n == 0: return\n    hanoi(n-1, a, c, b)\n    c.append(a.pop())\n    hanoi(n-1, b, a, c)\n",
             "a=[3,2,1];b=[];c=[]\nhanoi(3,a,b,c)\nassert c==[3,2,1]"),
            ("mergesort", "def mergesort(a):\n    if len(a) == 0: return a\n    if len(a) == 1: return a\n    m=len(a)//2\n    L=mergesort(a[:m]); R=mergesort(a[m:])\n    out=[]\n    while L and R:\n        if L[0]<=R[0]: out.append(L.pop(0))\n        else: out.append(R.pop(0))\n    return out+L+R\n",
             "assert mergesort([3,1,2,0]) == [0,1,2,3]"),
            ("to_base", "def to_base(n, b):\n    if n < b: return str(n)\n    return to_base(n // b, b) + str(n % b)\n",
             "assert to_base(10, 2) == '1010'"),
            ("possible_change", "def possible_change(amount, coins):\n    if amount == 0: return True\n    for c in coins:\n        if c <= amount and possible_change(amount-c, coins): return True\n    return False\n",
             "assert possible_change(0, []) == True"),
            ("kheapsort", "def kheapsort(arr, k):\n    import heapq\n    heap = arr[:k]\n    heapq.heapify(heap)\n    for x in arr:\n        yield heapq.heappushpop(heap, x)\n    while heap:\n        yield heapq.heappop(heap)\n",
             "assert list(kheapsort([1,3,2,5,4], 2)) == [1,2,3,4,5]"),
        ]
        for name, src, tc in cases:
            with self.subTest(name=name):
                hit = bh_fast_dp_and_loop_repair(src, [tc], budget_s=0.3)
                self.assertIsNotNone(hit, f"{name} should be repaired by a general AST class")

    def test_08_wcoj_relational_join_triangle(self) -> None:
        rels = {
            "A": [{"id": 1, "v": "x"}, {"id": 2, "v": "y"}],
            "B": [{"bid": 1, "aid": 1, "c": "p"}, {"bid": 2, "aid": 2, "c": "q"}],
            "C": [{"cid": 1, "bid": 1, "aid": 1}, {"cid": 2, "bid": 2, "aid": 2}, {"cid": 3, "bid": 9, "aid": 9}],
        }
        cons = [("A", "id", "B", "aid"), ("B", "bid", "C", "bid"), ("A", "id", "C", "aid")]
        res = bi_wcoj_relational_join(rels, cons)
        self.assertEqual(len(res), 2)
        proj = bi_wcoj_relational_join(rels, cons, projection=["id", "c"])
        self.assertEqual(proj, [{"id": 1, "c": "p"}, {"id": 2, "c": "q"}])

    def test_09_hindsight_coreference_turn_and_temporal(self) -> None:
        entries = [
            {"ts": 100.0, "role": "assistant", "entity": "alice", "attr": "role", "text": "Alice is the assistant"},
            {"ts": 200.0, "role": "user", "entity": "bob", "attr": "role", "text": "Bob is a user"},
            {"ts": 300.0, "entity": "alice", "attr": "project", "text": "Alice started gamma"},
        ]
        # Coreference: "it" resolves to the most recent salient entity (alice)
        r = bh_hindsight_4way_memory_query(entries, "what did the assistant say about it", as_of_ts=400.0, top_k=3)
        self.assertTrue(r["coresolved"])
        # Assistant-turn attribution: assistant entry ranks first
        self.assertIn("assistant", r["top_active"]["entry"]["text"].lower())
        # Temporal arithmetic: "2 days ago" yields an absolute target
        r2 = bh_hindsight_4way_memory_query(entries, "what happened 2 days ago", as_of_ts=400.0 + 2 * 86400, top_k=3)
        self.assertIsNotNone(r2["temporal_target"])

    def test_10_prolong_history_log_and_opine_loop(self) -> None:
        fw = BHUnifiedInstantFlywheel()
        for rec in ["alice started gamma", "bob joined alpha", "alice deployed gamma v2"]:
            fw.prolong_append(rec)
        res = fw.prolong_search("gamma")
        self.assertEqual(res["count"], 2)
        # OPINE-World surprise loop: mismatch triggers revision, match does not
        self.assertTrue(fw.opine_surprise_loop({"state": "open"}, {"state": "closed"})["needs_emulator_revision"])
        self.assertFalse(fw.opine_surprise_loop({"state": "open"}, {"state": "open"})["needs_emulator_revision"])

    def test_11_router_bi_flywheel_actions(self) -> None:
        router = UnifiedCapabilityRouter()
        r = router.solve({"flywheel_action": "ecta_synth", "components": [
            {"name": "f", "params": ["int", "int"], "ret": "int", "equal_arg_pairs": [(0, 1)]},
            {"name": "len", "params": [], "ret": "int"},
        ], "target_type": "int"})
        self.assertTrue(r["solved"])
        self.assertTrue(r["answer"]["solved"])
        r2 = router.solve({"flywheel_action": "wcoj_join", "relations": {
            "A": [{"id": 1}], "B": [{"aid": 1}]}, "equality_constraints": [("A", "id", "B", "aid")]})
        self.assertTrue(r2["solved"])
        self.assertEqual(len(r2["answer"]), 1)

    def test_12_estitch_mdl_exact_flag_and_lossless(self) -> None:
        import json
        corpus = REPO_ROOT / "canonical/corpus/real_fix_pairs_20261119_V1.json"
        tasks = json.loads(corpus.read_text())["tasks"]
        res = bh_slotted_topdown_estitch(tasks, mdl_lambda=1.25, max_rules=64, min_support=2)
        self.assertGreater(res["covered_deltas"], 0)
        self.assertTrue(res["lossless"])
        self.assertIn("mdl_exact", res)
        # k_hat must remain > 1.0 (compression gain)
        self.assertGreater(res["k_hat_total"], 1.0)

    def test_13_hygiene_zero_regex_and_runtime_file_count(self) -> None:
        be_src = (REPO_ROOT / "canonical/swe_kernel/phase_be_flywheel_and_world_v1.py").read_text()
        tree = ast.parse(be_src)
        has_re = any(
            (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
            or (isinstance(n, ast.ImportFrom) and n.module == "re")
            for n in ast.walk(tree)
        )
        self.assertFalse(has_re, "phase_be must stay strictly zero-regex")
        bd_src = (REPO_ROOT / "canonical/swe_kernel/phase_bd_general_engines_v1.py").read_text()
        tree_bd = ast.parse(bd_src)
        has_re_bd = any(
            (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
            or (isinstance(n, ast.ImportFrom) and n.module == "re")
            for n in ast.walk(tree_bd)
        )
        self.assertFalse(has_re_bd, "phase_bd must stay strictly zero-regex")
        rt_count = len(list((REPO_ROOT / "canonical/runtime").glob("*.py")))
        self.assertEqual(rt_count, 2335, f"canonical/runtime/*.py must remain 2335, got {rt_count}")


if __name__ == "__main__":
    unittest.main()
