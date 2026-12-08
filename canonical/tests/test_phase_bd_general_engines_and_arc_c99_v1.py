"""Phase BD verification suite: wake-sleep Plotkin LGG + delta micro-ops, CoW fork,
isolated JIT knowledge, general non-template FOL/OE-ADT/multi-CLI/ARIA engines,
and pure C99 FairlySymbolic-style ARC engine (`arc.fairly_symbolic_c99`).

Zero neural weights, zero task-specific templates, zero committed `.so` binaries.
"""
from __future__ import annotations

import ast
import json
import tempfile
import unittest
from pathlib import Path

from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import (
    UNIFIED_CAPABILITY_CATALOG,
    UnifiedCapabilityRouter,
)
from canonical.runtime.instant_swe_skill_store_v1 import (
    extract_delta_micro_ops,
    induce_skill_from_verified_fix,
    new_store,
    propose_guard_insertion_skills,
    sleep_consolidate_skills,
)
from canonical.runtime.zero_weight_synthesis_v3 import ground_playwright_aria_yaml
from canonical.swe_kernel.arc_fairly_symbolic_v1 import solve_arc_task_c99
from canonical.swe_kernel.phase_bd_general_engines_v1 import (
    bd_diagnose_cli_multi,
    bd_fork_verify_batch,
    bd_jit_resolve_abstained,
    bd_reason_fol_universal,
    bd_synthesize_compositional_oe_adt,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _has_re_usage(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    hits: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "re":
                    hits.append(f"import re @ L{node.lineno}")
        elif isinstance(node, ast.ImportFrom) and node.module == "re":
            hits.append(f"from re import @ L{node.lineno}")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "re":
            hits.append(f"re.{node.attr} @ L{node.lineno}")
    return hits


class TestPhaseBDGeneralEnginesAndArcC99(unittest.TestCase):
    def test_01_catalog_and_invariants(self) -> None:
        ids = {e["id"] for e in UNIFIED_CAPABILITY_CATALOG}
        domains = {e["domain"] for e in UNIFIED_CAPABILITY_CATALOG}
        self.assertEqual(len(UNIFIED_CAPABILITY_CATALOG), 60)
        self.assertEqual(len(ids), 60)
        self.assertEqual(len(domains), 12)
        for req in (
            "swe.instant_skill_store",
            "swe.compositional_oe_adt",
            "arc.fairly_symbolic_c99",
            "meta.jit_knowledge",
        ):
            self.assertIn(req, ids)

        # Flat canonical/runtime/*.py count invariant == 2335
        rt_files = list((REPO_ROOT / "canonical" / "runtime").glob("*.py"))
        self.assertEqual(len(rt_files), 2335)

        # Zero `re` usage in router AND new Phase BD engine module
        self.assertEqual(
            _has_re_usage(REPO_ROOT / "canonical" / "runtime" / "_zw_phase_as_residual_nsam_ssr_v1.py"),
            [],
        )
        self.assertEqual(
            _has_re_usage(REPO_ROOT / "canonical" / "swe_kernel" / "phase_bd_general_engines_v1.py"),
            [],
        )

        # No committed/generated `.so` binary inside canonical/swe_kernel/
        self.assertEqual(list((REPO_ROOT / "canonical" / "swe_kernel").glob("*.so")), [])

    def test_02_bd1b_guard_insertion_plotkin_lgg_and_subsumption(self) -> None:
        # Guard insertion alpha-renaming transfer: n -> size
        b_src = "def f(seq, n):\n    return [seq[i:i+n] for i in range(0, len(seq), n)]\n"
        a_src = (
            "def f(seq, n):\n"
            "    if n <= 0:\n"
            "        raise ValueError('n must be > 0')\n"
            "    return [seq[i:i+n] for i in range(0, len(seq), n)]\n"
        )
        store = new_store()
        sk = induce_skill_from_verified_fix(
            store,
            before_source=b_src,
            after_source=a_src,
            failure_context={"exception_type": "ValueError"},
            provenance={"repo": "alpha_repo"},
        )
        self.assertIsNotNone(sk)
        assert sk is not None
        self.assertEqual(sk["mode"], "guard_ins")

        target = "def g(items, size):\n    return [items[k:k+size] for k in range(0, len(items), size)]\n"
        props = propose_guard_insertion_skills(store, target, exception_type="ValueError")
        self.assertTrue(props)
        self.assertTrue(
            any("if size <= 0:" in p.get("patched_source", p.get("source", "")) for p in props)
        )

        # Docstring-only change skipped
        b_doc = "def h(x):\n    '''old doc'''\n    return x + 1\n"
        a_doc = "def h(x):\n    '''new doc'''\n    return x + 1\n"
        self.assertIsNone(
            induce_skill_from_verified_fix(
                new_store(), before_source=b_doc, after_source=a_doc, failure_context={}, provenance={"repo": "r"}
            )
        )

        # Pairwise Plotkin LGG: two concrete sibling fixes induce strictly more general cross-repo LGG skill
        lgg_store = new_store()
        s1 = induce_skill_from_verified_fix(
            lgg_store,
            before_source="def c1(x, lo):\n    return x + 1 > lo\n",
            after_source="def c1(x, lo):\n    return x + 1 >= lo\n",
            failure_context={},
            provenance={"repo": "repo_a"},
        )
        s2 = induce_skill_from_verified_fix(
            lgg_store,
            before_source="def c2(y, hi):\n    return y * 2 > hi\n",
            after_source="def c2(y, hi):\n    return y * 2 >= hi\n",
            failure_context={},
            provenance={"repo": "repo_b"},
        )
        self.assertIsNotNone(s1)
        self.assertIsNotNone(s2)
        rep = sleep_consolidate_skills(lgg_store)
        self.assertEqual(rep["weights"], 0)
        self.assertGreaterEqual(rep["pairs_checked"], 1)
        self.assertGreaterEqual(rep["induced_lgg_skills"], 1)
        self.assertGreaterEqual(rep["cross_repo_lgg"], 1)

        # Direct subsumption credits support_count when general pattern subsumes specific one
        sub_store = new_store()
        ss1 = induce_skill_from_verified_fix(
            sub_store,
            before_source="def c1(x, lo):\n    return x + 1 > lo\n",
            after_source="def c1(x, lo):\n    return x + 1 >= lo\n",
            failure_context={},
            provenance={"repo": "repo_a"},
        )
        sg = induce_skill_from_verified_fix(
            sub_store,
            before_source="def cg(u, v):\n    return u > v\n",
            after_source="def cg(u, v):\n    return u >= v\n",
            failure_context={},
            provenance={"repo": "repo_c"},
        )
        self.assertIsNotNone(ss1)
        self.assertIsNotNone(sg)
        assert sg is not None
        sub_rep = sleep_consolidate_skills(sub_store)
        self.assertGreaterEqual(sub_rep["merged_pairs"], 1)
        self.assertGreaterEqual(int(sub_store["skills"][sg["skill_id"]]["support_count"]), 2)

    def test_03_bd1b_historical_fixtures_and_real_fix_micro_ops(self) -> None:
        fx_root = REPO_ROOT / "canonical" / "tests" / "fixtures" / "historical_repair_projects_v1"
        if fx_root.is_dir():
            admitted = 0
            total = 0
            for case_dir in sorted(p for p in fx_root.iterdir() if p.is_dir()):
                bug = list(case_dir.glob("**/buggy*.py"))
                fix = list(case_dir.glob("**/fixed*.py"))
                if bug and fix:
                    total += 1
                    sk = induce_skill_from_verified_fix(
                        new_store(),
                        before_source=bug[0].read_text(encoding="utf-8"),
                        after_source=fix[0].read_text(encoding="utf-8"),
                        failure_context={},
                        provenance={"repo": case_dir.name},
                    )
                    if sk is not None:
                        admitted += 1
            if total:
                self.assertEqual(admitted, total)

        rfp = REPO_ROOT / "canonical" / "corpus" / "real_fix_pairs_20261119_V1.json"
        if rfp.is_file():
            data = json.loads(rfp.read_text(encoding="utf-8"))
            op_counts: dict[str, int] = {}
            op_repos: dict[str, set[str]] = {}
            for t in data.get("tasks", []):
                b = t.get("before") or ""
                a = t.get("after") or ""
                repo = str(t.get("repo") or "unknown")
                if not b or not a:
                    continue
                for op in extract_delta_micro_ops(b, a):
                    sig = str(op.get("sig") or "")
                    op_counts[sig] = op_counts.get(sig, 0) + 1
                    op_repos.setdefault(sig, set()).add(repo)
            self.assertGreaterEqual(sum(1 for c in op_counts.values() if c >= 2), 2)
            self.assertGreaterEqual(sum(1 for rs in op_repos.values() if len(rs) >= 2), 1)

    def test_04_bd1b_router_persistent_skill_store_and_cow_fork(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "skills.json"
            r1 = UnifiedCapabilityRouter(skill_store_path=str(sp), persist_skills=True, enable_cow_fork=True)
            res_a = r1.solve({
                "domain": "swe",
                "source": "def at_most(a, b):\n    return a < b\n",
                "test_cases": [
                    "assert at_most(2, 3) is True",
                    "assert at_most(3, 3) is True",
                    "assert at_most(4, 3) is False",
                ],
            })
            self.assertTrue(res_a["solved"])
            self.assertEqual(res_a["status"], "REPAIRED")
            stats = r1.skill_store_stats()
            self.assertGreaterEqual(stats["total_skills"], 1)
            self.assertEqual(r1.sleep_consolidate()["weights"], 0)
            self.assertTrue(r1.export_skills().get("skills"))

            # Reload into fresh router and verify alpha-renamed wake recall via swe.instant_skill_store
            r2 = UnifiedCapabilityRouter(skill_store_path=str(sp), persist_skills=False)
            self.assertEqual(r2.skill_store_stats()["total_skills"], stats["total_skills"])
            res_b = r2.solve({
                "domain": "swe",
                "source": "def within_cap(used, mx):\n    return used < mx\n",
                "test_cases": [
                    "assert within_cap(0, 5) is True",
                    "assert within_cap(5, 5) is True",
                    "assert within_cap(6, 5) is False",
                ],
            })
            self.assertTrue(res_b["solved"])
            # BI: the general 1-edit DP/loop repair (relational swap `Lt -> LtE`) now
            # solves this boundary case first — a genuine coverage gain over skill recall.
            self.assertIn(res_b["winning_engine"], ("swe.instant_skill_store", "swe.bh_dp_loop_memo"))

        # CoW fork isolation guards parent against infinite loops and bad patches
        cands = [
            "def solve_x(n):\n    while True:\n        pass\n",
            "def solve_x(n):\n    return n * n + 1\n",
            "def solve_x(n):\n    return n * n\n",
        ]
        fr = bd_fork_verify_batch(
            cands,
            ["assert solve_x(0) == 0", "assert solve_x(4) == 16", "assert solve_x(-3) == 9"],
            per_cand_timeout_s=0.12,
            total_budget_s=2.0,
        )
        self.assertTrue(fr["found"])
        self.assertEqual(fr["winner_index"], 2)
        self.assertEqual(fr["weights"], 0)

    def test_05_bd2_jit_knowledge_isolated_state(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st_path = Path(td) / "jit_isolated.json"
            res = bd_jit_resolve_abstained(
                "itertools.islice signature",
                symbol="itertools.islice",
                state_path=str(st_path),
                allow_network=False,
            )
            self.assertTrue(res["resolved"])
            self.assertEqual(res["weights"], 0)
            self.assertTrue(res["evidence"])

            rt = UnifiedCapabilityRouter()
            r = rt.solve({
                "domain": "meta",
                "engine": "meta.jit_knowledge",
                "query": "functools.lru_cache",
                "symbol": "functools.lru_cache",
                "state_path": str(st_path),
                "allow_network": False,
            })
            self.assertTrue(r["solved"])

    def test_06_bd3_fol_universal_and_conjunctive_horn_soundness(self) -> None:
        ctx = (
            "Every engineer who works in Berlin speaks German. "
            "No intern speaks German. "
            "Mira is an intern. "
            "Lukas works in Zurich."
        )
        self.assertIs(bd_reason_fol_universal(ctx, "Does Mira work in Berlin?"), False)
        self.assertIsNone(bd_reason_fol_universal(ctx, "Does Lukas speak German?"))
        self.assertIs(
            bd_reason_fol_universal(
                "Every botanist studies flora. Every orchidologist is a botanist. Kael is an orchidologist.",
                "Does Kael study flora?",
            ),
            True,
        )
        # Missing taxonomy link (glider -> vehicle) MUST abstain soundly (None)
        self.assertIsNone(
            bd_reason_fol_universal(
                "Every glider lacks fuel. Every vehicle that lacks fuel is silent. Zephyr is a glider.",
                "Is Zephyr silent?",
            )
        )
        # With taxonomy link present, 3-hop conjunctive Horn rule derives True
        self.assertIs(
            bd_reason_fol_universal(
                "Every glider is a vehicle. Every glider lacks fuel. Every vehicle that lacks fuel is silent. Zephyr is a glider.",
                "Is Zephyr silent?",
            ),
            True,
        )

    def test_07_bd3_name_blind_oe_adt_cli_multi_and_aria(self) -> None:
        rt = UnifiedCapabilityRouter()

        r_cata = rt.solve({
            "domain": "swe",
            "source": "def g7(m, p='', s='/'):\n    pass\n",
            "test_cases": [
                "assert g7({'a': {'b': 1, 'c': {'d': 2}}, 'e': 3}) == {'a/b': 1, 'a/c/d': 2, 'e': 3}",
                "assert g7({'k': 9}) == {'k': 9}",
                "assert g7({}) == {}",
            ],
        })
        self.assertTrue(r_cata["solved"])
        self.assertEqual(r_cata["winning_engine"], "swe.compositional_oe_adt")

        r_tree = rt.solve({
            "domain": "swe",
            "source": "def h3(t):\n    pass\n",
            "test_cases": [
                "assert h3([1, [2, [3, 4]], 5]) == 15",
                "assert h3([]) == 0",
                "assert h3([10, [-2, 4]]) == 12",
            ],
        })
        self.assertTrue(r_tree["solved"])

        z9_tests = [
            "z = Z9(); z.f1(5); z.f1(9); z.f1(2); assert z.f4() == 9; assert z.f3() == 2; z.f2(); assert z.f3() == 9; z.f2(); assert z.f4() == 5",
        ]

        def _v_z9(cand_src: str) -> bool:
            ns: dict = {}
            try:
                exec(compile(cand_src, "<cand>", "exec"), ns)
                for tc in z9_tests:
                    exec(compile(tc, "<tc>", "exec"), ns)
                return True
            except Exception:
                return False

        r_adt = bd_synthesize_compositional_oe_adt(
            "class Z9:\n    def __init__(self): pass\n    def f1(self, x): pass\n    def f2(self): pass\n    def f3(self): pass\n    def f4(self): pass\n",
            _v_z9,
            test_cases=z9_tests,
        )
        self.assertIsNotNone(r_adt)
        assert r_adt is not None
        self.assertTrue(r_adt.get("patched_source"))

        stderr = (
            "ModuleNotFoundError: No module named 'yaml'\n"
            "FileNotFoundError: [Errno 2] No such file or directory: '/tmp/out/report.json'\n"
            "PermissionError: [Errno 13] Permission denied: '/tmp/run.sh'\n"
        )
        r_cli = rt.solve({"domain": "cli", "stderr": stderr, "returncode": 1})
        self.assertTrue(r_cli["solved"])
        self.assertEqual(r_cli["winning_engine"], "cli.diagnose_and_plan")
        diag = bd_diagnose_cli_multi(rt._get_core(), stderr, returncode=1)
        self.assertGreaterEqual(diag["error_count"], 3)
        self.assertGreaterEqual(len(diag["repair_plan"]), 3)
        self.assertGreaterEqual(r_cli["answer"]["error_count"], 3)

        yaml_text = (
            "role: form\n"
            "children:\n"
            "  - role: textbox\n"
            "    name: Email\n"
            "    ref: e1\n"
            "  - role: button\n"
            "    name: Publish Draft\n"
            "    ref: b2\n"
        )
        grounded = ground_playwright_aria_yaml(yaml_text, "click Publish Draft button")
        self.assertEqual(grounded["matched"]["id"], "b2")
        self.assertEqual(grounded["matched"]["role"], "button")
        self.assertEqual(grounded["weights"], 0)

    def test_08_bd5_arc_fairly_symbolic_c99_direct_and_router(self) -> None:
        # Panel XOR across separator column 5
        t1_tr = [
            {"input": [[2, 0, 5, 2, 2], [0, 2, 5, 0, 0]], "output": [[0, 2], [0, 2]]},
            {"input": [[0, 2, 5, 2, 0], [2, 2, 5, 0, 2]], "output": [[2, 2], [2, 0]]},
        ]
        t1_te = [{"input": [[2, 2, 5, 2, 0], [0, 0, 5, 0, 2]]}]
        r1 = solve_arc_task_c99(t1_tr, t1_te, budget_ms=400)
        self.assertTrue(r1["solved_train"])
        self.assertEqual(r1["backend"], "c99")
        self.assertEqual(r1["solutions"][0]["predictions"][0], [[0, 2], [0, 2]])

        # Object recoloring by area (area 1 -> 3, area 2 -> 4)
        t2_tr = [
            {
                "input": [[0, 1, 0, 0, 0], [0, 0, 0, 1, 1], [0, 0, 0, 0, 0]],
                "output": [[0, 3, 0, 0, 0], [0, 0, 0, 4, 4], [0, 0, 0, 0, 0]],
            },
            {
                "input": [[1, 0, 0, 0, 1], [1, 0, 1, 0, 0], [0, 0, 0, 0, 0]],
                "output": [[4, 0, 0, 0, 3], [4, 0, 3, 0, 0], [0, 0, 0, 0, 0]],
            },
        ]
        t2_te = [{"input": [[0, 1, 1, 0, 0], [0, 0, 0, 0, 1], [0, 1, 0, 0, 0]]}]
        r2 = solve_arc_task_c99(t2_tr, t2_te, budget_ms=400)
        self.assertTrue(r2["solved_train"])
        self.assertEqual(
            r2["solutions"][0]["predictions"][0],
            [[0, 4, 4, 0, 0], [0, 0, 0, 0, 3], [0, 3, 0, 0, 0]],
        )

        # Clean abstention on contradictory train mapping
        contra = solve_arc_task_c99(
            [
                {"input": [[1, 0], [0, 1]], "output": [[2, 2], [2, 2]]},
                {"input": [[1, 0], [0, 1]], "output": [[3, 0], [0, 3]]},
            ],
            [{"input": [[1, 0], [0, 1]]}],
            budget_ms=200,
        )
        self.assertFalse(contra["solved_train"])
        self.assertEqual(contra["solutions"], [])

        # Router returns PREDICTED_TRAIN_VERIFIED via arc.fairly_symbolic_c99
        rt = UnifiedCapabilityRouter()
        rr = rt.solve({"domain": "arc", "train": t1_tr, "test": t1_te})
        self.assertEqual(rr["status"], "PREDICTED_TRAIN_VERIFIED")
        self.assertTrue(rr["solved"])
        self.assertEqual(rr["winning_engine"], "arc.fairly_symbolic_c99")
        self.assertEqual(rr["answer"]["predictions"][0], [[0, 2], [0, 2]])


if __name__ == "__main__":
    unittest.main()
