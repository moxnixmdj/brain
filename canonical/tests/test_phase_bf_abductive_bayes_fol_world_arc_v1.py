"""Phase BF verification suite: Hang-kill ITIMER_REAL, dormant SWE/world/UI organ wiring,
cross-repo `insert_guard_if` instantiation, JS batched greenfield OE, Go comparator fix,
sort->scan->coalesce catamorphism, C99 ARC Wave 5 + Bayesian MDL, rational Bayes,
paraphrase-invariant FOL, and zero-regex local JIT fact extraction.
"""
from __future__ import annotations

import ast
import shutil
import time
import unittest
from pathlib import Path

from canonical.runtime import instant_swe_skill_store_v1 as _iss
from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedCapabilityRouter
from canonical.runtime.futamura_leapfrog_kernel_v1 import _exec_test_case
from canonical.swe_kernel.arc_fairly_symbolic_v1 import solve_arc_task_c99
from canonical.swe_kernel.phase_bd_general_engines_v1 import (
    bd_jit_resolve_abstained,
    bd_reason_fol_universal,
)
from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import (
    be_repair_polyglot_snippet,
    be_solve_dimensional_word_problem,
    be_tycho_world_model_agent,
    bf_synthesize_abductive_repairs,
)


class TestPhaseBF(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.router = UnifiedCapabilityRouter()

    # --- BF-1: ITIMER_REAL infinite-loop hang kill ---
    def test_bf1_futamura_exec_times_out_infinite_loop(self) -> None:
        ns: dict = {}
        t0 = time.perf_counter()
        with self.assertRaises(TimeoutError):
            _exec_test_case(ns, "while True:\n    pass\n", timeout_s=0.06)
        self.assertLess(time.perf_counter() - t0, 1.0)

    def test_bf1_router_raw_bitcount_does_not_hang_and_repairs(self) -> None:
        buggy = (
            "def bitcount(n):\n"
            "    count = 0\n"
            "    while n:\n"
            "        n ^= n - 1\n"
            "        count += 1\n"
            "    return count\n"
        )
        t0 = time.perf_counter()
        res = self.router.solve(
            {
                "source": buggy,
                "test_cases": [
                    "assert bitcount(127) == 7",
                    "assert bitcount(128) == 1",
                    "assert bitcount(0) == 0",
                ],
                "time_budget_s": 3.0,
            }
        )
        dt = time.perf_counter() - t0
        self.assertLess(dt, 4.5)
        self.assertEqual(res["status"], "REPAIRED")
        self.assertIn("&=", res["answer"]["patched_source"])

    # --- BF-2: Dormant SWE organs, guard-op, catamorphism, polyglot ---
    def test_bf2_abductive_spec_contract_guard_synthesis(self) -> None:
        src = "def parse_port(val):\n    return int(val)\n"
        tcs = [
            "assert parse_port('80') == 80",
            "with pytest.raises(ValueError, match='empty'):\n    parse_port('')\n",
        ]
        cands = bf_synthesize_abductive_repairs(src, tcs)
        modes = [c["repair_mode"] for c in cands]
        self.assertTrue(any(m.startswith("spec_contract_guard:ValueError") for m in modes), modes)
        self.assertTrue(any("raise ValueError('empty')" in c["patched_source"] for c in cands))

    def test_bf2_abductive_operand_invention_pathlib(self) -> None:
        src = (
            "import pathlib\n"
            "def is_abs_like(p):\n"
            "    if p.startswith('/'):\n"
            "        return True\n"
            "    return False\n"
        )
        tcs = [
            "assert is_abs_like('/usr/bin') == True",
            "assert is_abs_like('rel/path') == False",
            "assert is_abs_like('C:\\\\Windows\\\\System32') == True",
            "assert is_abs_like('D:\\\\a') == True",
        ]
        cands = bf_synthesize_abductive_repairs(src, tcs)
        oi = [c for c in cands if c["repair_mode"].startswith("operand_invention:")]
        self.assertTrue(oi, "Expected operand_invention_v1 to synthesize a separating term")
        self.assertTrue(any("PureWindowsPath" in c["patched_source"] for c in oi))

    def test_bf2_router_causal_nexus_transducer_lens(self) -> None:
        res = self.router.solve(
            {
                "source": "def norm_id(s):\n    return s\n",
                "test_cases": [
                    "assert norm_id('foo-bar.baz') == 'foo_bar_baz'",
                    "assert norm_id('x-y.z') == 'x_y_z'",
                ],
                "time_budget_s": 3.0,
            }
        )
        self.assertEqual(res["status"], "REPAIRED")
        ns: dict = {}
        exec(res["answer"]["patched_source"], ns, ns)
        self.assertEqual(ns["norm_id"]("a-b.c"), "a_b_c")

    def test_bf2_insert_guard_if_cross_repo_vocab_isolation(self) -> None:
        donor_before = "def donor_fn(secret_donor_arg):\n    return secret_donor_arg.strip()\n"
        donor_after = (
            "def donor_fn(secret_donor_arg):\n"
            "    if secret_donor_arg is None:\n"
            "        return None\n"
            "    return secret_donor_arg.strip()\n"
        )
        bank: dict = {}
        _iss.record_delta_micro_ops(bank, donor_before, donor_after, reward=1.0, repo="donor/repo")
        target_before = (
            "class TargetErr(Exception):\n"
            "    pass\n"
            "def clean_item(raw_val):\n"
            "    txt = raw_val.lower()\n"
            "    return txt\n"
        )
        props = _iss.propose_from_delta_micro_ops(bank, target_before, fault_lines=[4], max_candidates=24)
        guards = [p for p in props if p.get("kind") == "insert_guard_if"]
        self.assertTrue(guards, "Expected unlocked insert_guard_if proposals")
        for g in guards:
            self.assertNotIn("secret_donor_arg", g["patched_source"])
        self.assertTrue(any("if raw_val is None:" in g["patched_source"] and "return None" in g["patched_source"] for g in guards))

    def test_bf2_name_blind_sort_coalesce_catamorphism(self) -> None:
        res = self.router.solve(
            {
                "source": "def zzz_op(xs):\n    pass\n",
                "test_cases": [
                    "assert zzz_op([[1, 3], [2, 6], [8, 10], [15, 18]]) == [[1, 6], [8, 10], [15, 18]]",
                    "assert zzz_op([[1, 4], [4, 5]]) == [[1, 5]]",
                    "assert zzz_op([]) == []",
                ],
                "time_budget_s": 2.0,
            }
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertEqual(res["winning_engine"], "swe.compositional_oe_adt")

    def test_bf2_polyglot_go_strict_bound_and_js_greenfield_batched(self) -> None:
        go_res = self.router.solve(
            {
                "language": "go",
                "source": "func ok(i int, n int) bool {\n    if i <= n {\n        return true\n    }\n    return false\n}\n",
                "instruction": "index i must be strictly less than n",
                "time_budget_s": 2.0,
            }
        )
        self.assertEqual(go_res["status"], "REPAIRED")
        self.assertIn("i < n", go_res["answer"]["patched_source"])

        if shutil.which("node"):
            js_res = be_repair_polyglot_snippet(
                "function grp(arr, key) {\n  // TODO\n}\n",
                language="js",
                test_code=(
                    "const assert=require('assert');"
                    "assert.deepStrictEqual(grp([1.1,1.9,2.4], Math.floor), {1:[1.1,1.9], 2:[2.4]});"
                    "assert.deepStrictEqual(grp([{t:'a',v:1},{t:'a',v:2}], 't'), {a:[{t:'a',v:1},{t:'a',v:2}]});"
                ),
                timeout_s=3.0,
            )
            self.assertIsNotNone(js_res)
            self.assertTrue(js_res["verified_runtime"])

        # Unsolvable non-Python must fail closed (never leak Python AST SyntaxError proposal)
        bad_go = self.router.solve(
            {
                "language": "go",
                "source": "func noop() {}\n",
                "instruction": "do something unrelated",
                "time_budget_s": 1.0,
            }
        )
        self.assertEqual(bad_go["status"], "ABSTAINED")

    # --- BF-3: C99 ARC Wave 5 in-context legend binding + unique anomaly tile ---
    def test_bf3_arc_wave5_incontext_hole_legend_shifting_colors(self) -> None:
        if not shutil.which("gcc"):
            self.skipTest("gcc unavailable")
        # Each example assigns DIFFERENT colors to 0-hole vs 1-hole legend shapes!
        # Neutral target color = 5.
        def _make_grid(c0: int, c1: int, recolor: bool) -> list[list[int]]:
            g = [[0] * 10 for _ in range(8)]
            # Legend 0-hole 2x2 solid at (0,0)
            for r in (0, 1):
                for c in (0, 1):
                    g[r][c] = c0
            # Legend 1-hole 3x3 ring at (0,4)
            for r in range(3):
                for c in range(4, 7):
                    if not (r == 1 and c == 5):
                        g[r][c] = c1
            t0 = c0 if recolor else 5
            t1 = c1 if recolor else 5
            # Target 1-hole 3x3 ring at (4,0)
            for r in range(4, 7):
                for c in range(3):
                    if not (r == 5 and c == 1):
                        g[r][c] = t1
            # Target 0-hole 2x3 solid at (5,5) (different area from legend, same hole count=0!)
            for r in (5, 6):
                for c in (5, 6, 7):
                    g[r][c] = t0
            return g

        tr = [
            {"input": _make_grid(2, 3, False), "output": _make_grid(2, 3, True)},
            {"input": _make_grid(4, 8, False), "output": _make_grid(4, 8, True)},
        ]
        te_in = _make_grid(6, 1, False)
        te_exp = _make_grid(6, 1, True)
        res = solve_arc_task_c99(tr, [{"input": te_in}], budget_ms=600)
        self.assertEqual(res["backend"], "c99")
        self.assertTrue(res["solved_train"], res)
        self.assertTrue(any(s["predictions"][0] == te_exp for s in res["solutions"]))

    # --- BF-4: Tycho PRO-LONG + OPINE-World, RegisterAutomatonLearner, Work2Skill ---
    def test_bf4_tycho_pro_long_and_opine_telemetry(self) -> None:
        base_g = [
            [1, 1, 1, 1, 1],
            [1, 2, 0, 3, 1],
            [1, 0, 0, 0, 1],
            [1, 1, 1, 1, 1],
        ]
        state = {"r": 1, "c": 1}

        def reset():
            state["r"], state["c"] = 1, 1
            return [row[:] for row in base_g]

        def step(a):
            dr, dc = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}[a]
            nr, nc = state["r"] + dr, state["c"] + dc
            if base_g[nr][nc] != 1:
                state["r"], state["c"] = nr, nc
            g = [row[:] for row in base_g]
            g[1][1] = 0
            g[state["r"]][state["c"]] = 2
            done = (state["r"], state["c"]) == (1, 3)
            return g, done

        out = be_tycho_world_model_agent(reset, step, ["U", "D", "L", "R"], goal_color=3, max_steps=30)
        self.assertTrue(out["solved"])
        self.assertGreater(out["pro_long_entries"], 0)
        self.assertIn("tested_colors", out)

    def test_bf4_router_register_automaton_and_work2skill(self) -> None:
        def exec_lock(trace):
            reg = None
            res = []
            for op, v in trace:
                if op == "set":
                    reg = v
                    res.append("ok")
                else:
                    res.append("hit" if (reg is not None and v == reg) else "miss")
            return res

        ra = self.router.solve({"register_ops": ["set", "check"], "execute_trace": exec_lock, "time_budget_s": 2.0})
        self.assertEqual(ra["status"], "SOLVED")

        wf = self.router.solve(
            {
                "domain": "ui",
                "goal": "open settings and rename project to alpha",
                "demo_trace": [
                    {"layer": "ui", "action": "click", "target": "settings"},
                    {"layer": "ui", "action": "type", "target": "name_input", "value": "alpha"},
                    {"layer": "ui", "action": "click", "target": "save"},
                ],
                "target_goal": "open settings and rename project to beta",
                "time_budget_s": 2.0,
            }
        )
        self.assertEqual(wf["status"], "COMPILED")
        self.assertTrue(wf["answer"]["compiled"])

    # --- BF-5: Exact Bayes, Paraphrase-Invariant FOL, Local Fact Compiler ---
    def test_bf5_bayes_exact_rational_pos_and_neg(self) -> None:
        q_pos = (
            "A disease affects 1% of the population. A test is 99% sensitive and has a "
            "5% false positive rate. What is the probability a person has the disease if they test positive?"
        )
        ans = be_solve_dimensional_word_problem(q_pos)
        self.assertIsNotNone(ans)
        self.assertAlmostEqual(float(ans), 1.0 / 6.0, places=5)

        q_spec = (
            "Spam prevalence is 20%. A filter has 90% sensitivity and 95% specificity. "
            "What is the probability in percent an email is spam given it tests positive?"
        )
        ans_s = be_solve_dimensional_word_problem(q_spec)
        # (0.2*0.9) / (0.2*0.9 + 0.8*0.05) = 0.18 / 0.22 = 81.81818...%
        self.assertAlmostEqual(float(ans_s), 1800.0 / 22.0, places=3)

        # Through router free-text classification
        r_res = self.router.solve({"question": q_pos, "time_budget_s": 2.0})
        self.assertEqual(r_res["status"], "SOLVED")
        self.assertAlmostEqual(float(r_res["answer"]), 1.0 / 6.0, places=5)

    def test_bf5_fol_paraphrase_contrapositive_chain(self) -> None:
        ctx = (
            "All senior engineers have prod access. "
            "Anyone with prod access must use a hardware key. "
            "Alice does not use a hardware key."
        )
        self.assertIs(bd_reason_fol_universal(ctx, "Is Alice a senior engineer?"), False)

        ctx2 = (
            "Every auditor has vault clearance. "
            "Nobody with vault clearance may leave unattended. "
            "Bob has to leave unattended."
        )
        self.assertIs(bd_reason_fol_universal(ctx2, "Is Bob an auditor?"), False)

    def test_bf5_jit_structured_fact_docs_and_abstain(self) -> None:
        ok = bd_jit_resolve_abstained(
            "What is the fundamental group of RP^2?",
            knowledge_docs=["In algebraic topology, the fundamental group of RP^2 is Z/2Z."],
        )
        self.assertTrue(ok["resolved"])
        self.assertEqual(ok["answer"], "Z/2Z")

        ab = self.router.solve({"question": "What is the fundamental group of RP^2?", "time_budget_s": 2.0})
        self.assertEqual(ab["status"], "ABSTAINED")

    # --- Structural invariants ---
    def test_bf_zero_regex_and_runtime_file_count_invariant(self) -> None:
        for p in (
            "canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py",
            "canonical/runtime/instant_swe_skill_store_v1.py",
            "canonical/swe_kernel/phase_bd_general_engines_v1.py",
            "canonical/swe_kernel/phase_be_flywheel_and_world_v1.py",
        ):
            tree = ast.parse(Path(p).read_text(encoding="utf-8"))
            re_hits = sum(
                1
                for n in ast.walk(tree)
                if (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
                or (isinstance(n, ast.ImportFrom) and n.module == "re")
            )
            self.assertEqual(re_hits, 0, f"Unexpected `re` import in {p}")
        self.assertEqual(len(list(Path("canonical/runtime").glob("*.py"))), 2335)


if __name__ == "__main__":
    unittest.main()
