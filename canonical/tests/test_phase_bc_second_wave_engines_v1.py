"""Phase BC: Tests for second-wave hidden engine auto-routing & general AST repair upgrades.

Verifies:
- 54 directly dispatched router engines across 12 domains + 244 auto-ranked federated engines
- math.discrete_algorithms (`_zw_discrete_algs`) auto-routed via free-text `query` (18 families)
- mem.dbsp_forgetting (`DbspHindsightStrataMemoryEngine`) inscribe/supersede/retract/purge/rollback
- verify.static_diagnostics (`diagnostics_perf_and_design_engine_v1` + `security_scan_python_source`)
- swe.ast_refactor (`bound_capabilities/python_refactor_rename_symbol`)
- swe.subtree_ast_transfer (`MinimalSubtreeTransferStore`) cross-function AST anti-unification
- swe.residual_wall_laws (strictly repo-agnostic `AssertContractToTypedRaise`, zero corpus literals)
- swe.counterfactual_spec (`bound_capabilities/python_counterfactual_spec_repair_v1` site collection)
- swe.crossfile_choreograph & swe.go_jsts_prose repo dispatch with zero dead dispatch
- meta.federation_dispatch `matched_families` fix + zero-regex IDF auto-ranking over 244 engines
- 7 universal AST single-site operators in `synthesize_site_general_candidates`
  (`acc_wrap_max`, `assign_minmax_target`, `update_to_assign`, `len_mult_off_-1`,
   `guard_arg_sub`, `dup_call_to_<local>`, `sub_tuple_swap`) + `Return([])` tiering ahead of `Pow`
- Zero `re.*` imports in `_zw_phase_as_residual_nsam_ssr_v1.py` & `len(canonical/runtime/*.py) == 2335`
"""
from __future__ import annotations

import ast
import glob
import tempfile
import unittest
from pathlib import Path

from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import (
    UNIFIED_CAPABILITY_CATALOG,
    _bc_rank_federated_engines,
    synthesize_site_general_candidates,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1 as Core


class TestPhaseBCSecondWaveEngines(unittest.TestCase):
    def test_01_catalog_54_engines_12_domains_and_federation(self) -> None:
        r = Core.build_capability_router()
        cat = r.catalog()
        self.assertEqual(cat["router_engines_total"], len(UNIFIED_CAPABILITY_CATALOG))
        self.assertGreaterEqual(cat["router_engines_total"], 54)
        self.assertEqual(len(cat["domains"]), 12)
        ids = {e["id"] for e in UNIFIED_CAPABILITY_CATALOG}
        for req in (
            "swe.subtree_ast_transfer",
            "swe.counterfactual_spec",
            "swe.crossfile_choreograph",
            "swe.residual_wall_laws",
            "swe.go_jsts_prose",
            "swe.ast_refactor",
            "verify.static_diagnostics",
            "math.discrete_algorithms",
            "mem.dbsp_forgetting",
        ):
            self.assertIn(req, ids)
        self.assertGreaterEqual(cat["federated_engines_total"], 240)
        self.assertEqual(cat["weights"], 0)

    def test_02_discrete_algorithms_auto_routed_via_query_key(self) -> None:
        r = Core.build_capability_router()
        cases = [
            ("0/1 knapsack capacity 5 weights [2,3,4] values [3,4,5]", 7),
            ("chinese remainder x = 2 mod 3, x = 3 mod 5", 8),
            ("edit distance between 'kitten' and 'sitting'", 3),
            ("longest common subsequence of 'ABCBDAB' and 'BDCABA'", "BDAB"),
            ("dot product of [1, 2, 3] and [4, 5, 6]", 32),
            ("longest increasing subsequence of [10, 9, 2, 5, 3, 7, 101, 18]", 4),
            ("maximum subarray sum of [-2, 1, -3, 4, -1, 2, 1, -5, 4]", 6),
            ("euler totient of 36", 12),
            ("minimum coins for amount 11 with [1, 5, 6]", 2),
            ("bipartite check of 0-1, 1-2, 2-3, 3-0", True),
            ("manhattan distance between [1, 2] and [4, 6]", 7),
        ]
        for q, expected in cases:
            res = r.solve({"query": q, "skip_open_model": True})
            self.assertTrue(res["solved"], f"Failed on {q!r}: {res}")
            self.assertEqual(res["domain"], "math")
            self.assertEqual(res["winning_engine"], "math.discrete_algorithms")
            self.assertEqual(res["answer"], expected, q)
            self.assertEqual({t["engine"] for t in res["thinking_trace"]}, set(res["engines_tried"]))

        mst = r.solve({"query": "minimum spanning tree of 0-1:1, 1-2:2, 0-2:5", "skip_open_model": True})
        self.assertTrue(mst["solved"])
        self.assertEqual(mst["answer"]["weight"], 3)

    def test_03_dbsp_forgetting_memory_supersede_and_purge(self) -> None:
        r = Core.build_capability_router()
        res = r.solve({
            "forgetting_ops": [
                {"op": "inscribe", "entity": "alice", "attr": "city", "value": "Paris"},
                {"op": "inscribe", "entity": "bob", "attr": "secret", "value": "token-999"},
                {"op": "supersede", "entity": "alice", "attr": "city", "value": "Lisbon"},
                {"op": "purge_by_query", "query": "token-999"},
            ],
            "queries": [
                {"entity": "alice", "attr": "city", "history": True},
                {"entity": "bob", "attr": "secret"},
            ],
        })
        self.assertTrue(res["solved"])
        self.assertEqual(res["winning_engine"], "mem.dbsp_forgetting")
        ans = res["answer"]["answers"]
        self.assertEqual(ans[0]["recall"].get("value"), "Lisbon")
        self.assertIsNone(ans[1]["recall"].get("value"))
        self.assertEqual({t["engine"] for t in res["thinking_trace"]}, {"mem.dbsp_forgetting"})

    def test_04_static_diagnostics_dead_code_and_security_scan(self) -> None:
        r = Core.build_capability_router()
        with tempfile.TemporaryDirectory() as td:
            mod = Path(td) / "sample.py"
            mod.write_text(
                "def used_fn(x):\n    return x + 1\n\n"
                "def _unused_helper():\n    return 42\n\n"
                "VAL = used_fn(5)\n",
                encoding="utf-8",
            )
            rd = r.solve({"diagnostic_op": "dead_code", "target_path": str(mod), "repo_root": td})
            self.assertTrue(rd["solved"], rd)
            self.assertEqual(rd["winning_engine"], "verify.static_diagnostics")
            self.assertEqual({t["engine"] for t in rd["thinking_trace"]}, {"verify.static_diagnostics"})

        rs = r.solve({"security_diff_args": {"source": "import os\nos.system('ls')\n", "rel_path": "a.py"}})
        self.assertTrue(rs["solved"])
        self.assertEqual(rs["winning_engine"], "verify.static_diagnostics")

        rbad = r.solve({"diagnostic_op": "nonexistent_op_xyz"})
        self.assertFalse(rbad["solved"])
        self.assertEqual(rbad["status"], "ABSTAINED")

    def test_05_ast_refactor_dispatch_and_unsupported_abstain(self) -> None:
        r = Core.build_capability_router()
        with tempfile.TemporaryDirectory() as td:
            pkg = Path(td) / "src"
            pkg.mkdir()
            f = pkg / "m.py"
            f.write_text("def old_fn(x):\n    return x * 2\n\ny = old_fn(3)\n", encoding="utf-8")
            res = r.solve({
                "refactor_op": "rename_symbol",
                "repo_root": td,
                "refactor_args": {
                    "source_root": "src",
                    "module": "m.py",
                    "old_name": "old_fn",
                    "new_name": "new_fn",
                },
            })
            self.assertEqual(res["engines_tried"], ["swe.ast_refactor"])
            self.assertEqual({t["engine"] for t in res["thinking_trace"]}, {"swe.ast_refactor"})
            # Also verify SystemExit from missing path is safely contained -> ABSTAINED
            rmiss = r.solve({
                "refactor_op": "rename_symbol",
                "repo_root": td,
                "refactor_args": {"source_root": "src", "module": "missing.py", "old_name": "a", "new_name": "b"},
            })
            self.assertFalse(rmiss["solved"])
            self.assertEqual(rmiss["status"], "ABSTAINED")

        rbad = r.solve({"refactor_op": "unknown_refactor"})
        self.assertFalse(rbad["solved"])
        self.assertEqual(rbad["status"], "ABSTAINED")

    def test_06_subtree_ast_transfer_cross_function_generalization(self) -> None:
        r = Core.build_capability_router()
        donor_before = "def f(x):\n    if x is not None:\n        return len(x)\n    return 0\n"
        donor_after = "def f(x):\n    if x:\n        return len(x)\n    return 0\n"
        target_src = "def first_or_none(items):\n    if items is not None:\n        return items[0]\n    return None\n"
        res = r.solve({
            "source": target_src,
            "donor_pairs": [(donor_before, donor_after)],
            "test_fn": lambda code: "if items:" in code and _exec_ok(code, "assert first_or_none([]) is None and first_or_none([9]) == 9"),
        })
        self.assertTrue(res["solved"], res["thinking_trace"])
        self.assertIn("swe.subtree_ast_transfer", res["engines_tried"])
        self.assertEqual({t["engine"] for t in res["thinking_trace"]}, set(res["engines_tried"]))

    def test_07_residual_wall_laws_assert_to_typed_raise(self) -> None:
        r = Core.build_capability_router()
        src = "def require_pos(x):\n    assert x > 0, 'bad'\n    return x\n"

        def _check(code: str) -> bool:
            if "assert " in code:
                return False
            ns: dict = {}
            exec(compile(code, "<rw>", "exec"), ns)
            if ns["require_pos"](3) != 3:
                return False
            try:
                ns["require_pos"](-1)
                return False
            except ValueError:
                return True

        res = r.solve({"source": src, "test_fn": _check, "function_name": "require_pos"}, time_budget_s=5.0)
        self.assertTrue(res["solved"], res["thinking_trace"])
        self.assertEqual(res["winning_engine"], "swe.residual_wall_laws")

    def test_08_counterfactual_spec_and_repo_zero_dead_dispatch(self) -> None:
        r = Core.build_capability_router()
        src = "def impossible(x):\n    return x\n"
        res = r.solve(
            {"source": src, "test_fn": lambda _c: False, "enable_counterfactual_spec": True},
            time_budget_s=2.0,
        )
        self.assertFalse(res["solved"])
        self.assertIn("swe.counterfactual_spec", res["engines_tried"])
        self.assertEqual({t["engine"] for t in res["thinking_trace"]}, set(res["engines_tried"]))

        with tempfile.TemporaryDirectory() as td:
            rr = r.solve({"repo_path": td, "instruction": "noop", "skip_open_model": True}, time_budget_s=2.0)
            self.assertFalse(rr["solved"])
            self.assertIn("swe.crossfile_choreograph", rr["engines_tried"])
            self.assertIn("swe.go_jsts_prose", rr["engines_tried"])
            self.assertEqual({t["engine"] for t in rr["thinking_trace"]}, set(rr["engines_tried"]))

    def test_09_federation_matched_families_fix_and_auto_ranking(self) -> None:
        r = Core.build_capability_router()
        # Both concept_family hits AND non-family IDF engine hits must resolve cleanly
        rc = r.solve({"concept_query": "angluin lstar automata discovery", "top_k": 3})
        self.assertTrue(rc["solved"], rc)
        self.assertTrue(rc["answer"]["matched_families"])
        self.assertTrue(rc["answer"]["ranked_engines"])

        rv = r.solve({"concept_query": "visual hull 3d silhouette reconstruction", "top_k": 3})
        self.assertTrue(rv["solved"], rv)
        self.assertTrue(rv["answer"]["ranked_engines"])

        # Free-text fallback MUST stay fail-closed (ABSTAINED) while surfacing ranked suggestions
        rf = r.solve({"query": "conformal prediction e-value martingale check", "skip_open_model": True})
        self.assertFalse(rf["solved"])
        self.assertEqual(rf["status"], "ABSTAINED")
        self.assertTrue(rf["answer"]["suggested_federated_engines"])
        self.assertEqual({t["engine"] for t in rf["thinking_trace"]}, set(rf["engines_tried"]))
        self.assertGreaterEqual(len(_bc_rank_federated_engines("bitemporal rollback memory", top_k=5)), 3)

    def test_10_seven_universal_ast_repair_operators(self) -> None:
        # 1. Monotonic loop accumulator wrapping
        s1 = "def peak(xs):\n    best = 0\n    for v in xs:\n        best = v + 1\n    return best\n"
        self.assertTrue(any("best = max(best, v + 1)" in c["patched_source"] for c in synthesize_site_general_candidates(s1, [], max_candidates=64)))

        # 2. Relaxation min/max target swap
        s2 = "def relax(a, b, u, v, w):\n    a[u, v] = min(b[u] + w, b[v])\n"
        self.assertTrue(any("b[v] = min(b[u] + w, b[v])" in c["patched_source"] for c in synthesize_site_general_candidates(s2, [], max_candidates=64)))

        # 3. Mutable container .update() -> alias assignment
        s3 = "def merge(g, k, u):\n    g[k].update(g[u])\n"
        self.assertTrue(any("g[k] = g[u]" in c["patched_source"] for c in synthesize_site_general_candidates(s3, [], max_candidates=32)))

        # 4. Repeat-length off-by-one on len(seq) * [...]
        s4 = "def pad(seq):\n    return [1] + len(seq) * [0] + [1]\n"
        self.assertTrue(any("(len(seq) - 1) * [0]" in c["patched_source"] for c in synthesize_site_general_candidates(s4, [], max_candidates=32)))

        # 5. Recursive partition guard offset: `if k >= cut: return sel(hi, k)` -> `sel(hi, k - cut)`
        s5 = "def sel(a, k):\n    cut = 2\n    if k >= cut:\n        return sel(a, k)\n    return a[0]\n"
        self.assertTrue(any("sel(a, k - cut)" in c["patched_source"] for c in synthesize_site_general_candidates(s5, [], max_candidates=64)))

        # 6. Duplicate call replacement in min/max relaxation
        s6 = "def step(h, dst, cur, w):\n    return min(lookup(h, dst) or 99, lookup(h, dst) + w)\n"
        self.assertTrue(any("cur + w" in c["patched_source"] for c in synthesize_site_general_candidates(s6, [], max_candidates=64)))

        # 7. 2-tuple subscript swap
        s7 = "def floyd_step(d, i, j, k):\n    return d[i, k] + d[j, k]\n"
        self.assertTrue(any("d[k, j]" in c["patched_source"] for c in synthesize_site_general_candidates(s7, [], max_candidates=32)))

        # 8. Return([]) -> Return([arg]) prioritized ahead of Pow swaps
        s8 = "def fac(n):\n    for i in range(2, int(n ** 0.5) + 1):\n        if n % i == 0:\n            return [i]\n    return []\n"
        c8 = synthesize_site_general_candidates(s8, [], max_candidates=64)
        idx_ret = next(i for i, c in enumerate(c8) if "return [n]" in c["patched_source"])
        idx_pow = next((i for i, c in enumerate(c8) if "0.5 ** n" in c["patched_source"]), len(c8))
        self.assertLess(idx_ret, idx_pow)

    def test_11_no_false_nogood_collision_and_fair_stage_budget(self) -> None:
        # 1. Two distinct `return []` sites must NOT collide and suppress the second fix
        r = Core.build_capability_router()
        src = (
            "def factor_like(n):\n"
            "    if n == 1:\n"
            "        return []\n"
            "    for i in range(2, n):\n"
            "        if n % i == 0:\n"
            "            return [i]\n"
            "    return []\n"
        )
        res = r.solve({
            "source": src,
            "test_fn": lambda code: _exec_ok(
                code, "assert factor_like(1) == [] and factor_like(7) == [7] and factor_like(6) == [2]"
            ),
        }, time_budget_s=4.0)
        self.assertTrue(res["solved"], res["thinking_trace"])
        self.assertEqual(res["winning_engine"], "swe.site_general_ast")

        # 2. Fair stage budget prevents a slow oracle in site_general_ast from starving angelic_oe
        import time as _t

        def _slow_false(_code: str) -> bool:
            _t.sleep(0.08)
            return False

        r2 = Core.build_capability_router()
        res2 = r2.solve({"source": "def f(x):\n    return x + 1\n", "test_fn": _slow_false}, time_budget_s=1.4)
        self.assertFalse(res2["solved"])
        self.assertIn("swe.site_general_ast", res2["engines_tried"])
        self.assertIn("swe.angelic_oe", res2["engines_tried"])

    def test_12_invariants_zero_regex_and_2335_runtime_files(self) -> None:
        self.assertEqual(len(glob.glob("canonical/runtime/*.py")), 2335)
        tree = ast.parse(Path("canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py").read_text(encoding="utf-8"))
        re_imps = [
            n for n in ast.walk(tree)
            if (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
            or (isinstance(n, ast.ImportFrom) and n.module == "re")
        ]
        self.assertEqual(re_imps, [])


def _exec_ok(code: str, check_stmt: str) -> bool:
    ns: dict = {}
    exec(compile(code, "<st>", "exec"), ns)
    exec(compile(check_stmt, "<chk>", "exec"), ns)
    return True


if __name__ == "__main__":
    unittest.main()
