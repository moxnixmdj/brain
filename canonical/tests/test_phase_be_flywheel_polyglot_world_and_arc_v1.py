"""Phase BE Verification Tests: Executable MemRL ΔAST Flywheel, Batched CoW Fork,
Dimensional CAS, Single-File Polyglot Repair, ARIA State Predicates, Bounded ADT OE,
Sound Disjunctive Syllogism, TTT Active Mealy Learner, Tycho Moore World Agent & C99 ARC Wave 4.

Zero neural weights, zero `re.*` in router/BE/BD kernels, zero mock/cheat tests.
"""
from __future__ import annotations

import ast
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from canonical.runtime import instant_swe_skill_store_v1 as iss
from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedCapabilityRouter
from canonical.runtime.zero_weight_synthesis_v3 import ground_playwright_aria_yaml
from canonical.swe_kernel.arc_fairly_symbolic_v1 import solve_arc_task_c99
from canonical.swe_kernel.phase_bd_general_engines_v1 import (
    bd_fork_verify_batch_fast,
    bd_reason_fol_universal,
)
from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import (
    be_repair_polyglot_snippet,
    be_solve_dimensional_word_problem,
    be_ttt_learn_mealy,
    be_tycho_world_model_agent,
)


class TestPhaseBEGeneralEnginesAndFlywheelV1(unittest.TestCase):
    def test_01_zero_regex_in_be_and_bd_kernels(self) -> None:
        for rel in (
            "canonical/swe_kernel/phase_be_flywheel_and_world_v1.py",
            "canonical/swe_kernel/phase_bd_general_engines_v1.py",
            "canonical/runtime/instant_swe_skill_store_v1.py",
        ):
            tree = ast.parse(Path(rel).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    self.assertNotIn("re", [a.name for a in node.names], rel)
                elif isinstance(node, ast.ImportFrom):
                    self.assertNotEqual(node.module, "re", rel)

    def test_02_memrl_delta_micro_op_cross_repo_engrambench_transfer(self) -> None:
        """Train portable ΔAST micro-ops on repo A, freeze bank, solve disjoint repo B."""
        st: dict = {"skills": {}}
        # Repo A: fix `d[k]` -> `d.get(k, 0)` and `x or d` -> `x if x is not None else d`
        iss.record_delta_micro_ops(
            st,
            "def score_a(tbl, key):\n    return tbl[key] + 1\n",
            "def score_a(tbl, key):\n    return tbl.get(key, 0) + 1\n",
            exception_type="KeyError",
            repo="repo_alpha",
        )
        iss.record_delta_micro_ops(
            st,
            "def pick_a(val, fallback):\n    return val or fallback\n",
            "def pick_a(val, fallback):\n    return val if val is not None else fallback\n",
            repo="repo_alpha",
        )
        iss.record_delta_micro_ops(
            st,
            "def count_b(counts, item):\n    return counts[item] * 2\n",
            "def count_b(counts, item):\n    return counts.get(item, 0) * 2\n",
            exception_type="KeyError",
            repo="repo_gamma",
        )
        dist = iss.distill_micro_op_bank(st, max_ops=32)
        self.assertGreaterEqual(dist["kept"], 2)
        self.assertGreaterEqual(dist["cross_repo_ops"], 1)
        self.assertEqual(len(dist["digest"]), 16)

        # Disjoint Repo B with totally different identifiers & function structure
        router = UnifiedCapabilityRouter()
        router._skill_store = st  # inject frozen distilled bank
        buggy_b = "def lookup_weight(weights, tok):\n    return weights[tok]\n"
        res = router.solve(
            {
                "source": buggy_b,
                "test_cases": [
                    'assert lookup_weight({"x": 4}, "x") == 4',
                    'assert lookup_weight({"x": 4}, "missing") == 0',
                ],
                "exception_type": "KeyError",
                "use_skill_store": True,
                "learn_skill": False,
                "repo": "repo_beta_unseen",
            },
            time_budget_s=2.0,
        )
        self.assertTrue(res["solved"], res["thinking_trace"])
        self.assertEqual(res["winning_engine"], "swe.instant_skill_store")
        self.assertEqual(res["answer"]["repair_mode"], "instant_delta_micro_op")

        # Verify online MemRL Q-update moves Q monotonically
        sig = res["answer"]["op_sig"]
        q0 = st["micro_ops"][sig]["q_value"]
        q1 = iss.update_delta_micro_op_q(st, sig, 0.0, alpha=0.5)
        self.assertLess(q1, q0)
        q2 = iss.update_delta_micro_op_q(st, sig, 1.0, alpha=0.5)
        self.assertGreater(q2, q1)

    def test_03_jit_git_log_miner_extracts_ops_from_local_repo(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            env = {
                **os.environ,
                "GIT_AUTHOR_NAME": "t",
                "GIT_AUTHOR_EMAIL": "t@e.com",
                "GIT_COMMITTER_NAME": "t",
                "GIT_COMMITTER_EMAIL": "t@e.com",
            }
            subprocess.run(["git", "init", "-q"], cwd=td, env=env, check=True)
            f = Path(td) / "util.py"
            f.write_text("def check(x, lim):\n    return x < lim\n", encoding="utf-8")
            subprocess.run(["git", "add", "util.py"], cwd=td, env=env, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=td, env=env, check=True)
            f.write_text("def check(x, lim):\n    return x <= lim\n", encoding="utf-8")
            subprocess.run(["git", "commit", "-q", "-am", "inclusive bound"], cwd=td, env=env, check=True)

            st: dict = {"skills": {}}
            info = iss.mine_git_log_delta_micro_ops(st, td, max_commits=10, timeout_s=2.0)
            self.assertTrue(info["mined"])
            self.assertGreaterEqual(info["ops_recorded"], 1)
            self.assertIn("swap_cmp:Lt=>LtE", st.get("micro_ops", {}))

    def test_04_batched_cow_fork_isolates_timeout_and_finds_winner(self) -> None:
        cands = [
            "def g(n): return n + 1",
            "def g(n):\n    while True:\n        pass\n",  # infinite loop caught by per-cand ITIMER_REAL!
            "def g(n): return n + 2",
            "def g(n): return n * 3",
        ]
        res = bd_fork_verify_batch_fast(
            cands,
            ["assert g(4) == 12", "assert g(0) == 0"],
            per_cand_timeout_s=0.06,
            total_budget_s=2.0,
            batch_size=32,
        )
        self.assertTrue(res["found"], res)
        self.assertEqual(res["winner_index"], 3)
        self.assertEqual(res["candidates_checked"], 4)
        if os.name == "posix":
            self.assertLessEqual(res["forks_spawned"], 2)

    def test_05_dimensional_analysis_exact_rational_word_problems(self) -> None:
        cases = [
            ("A car drives 120 km at 60 km/h and then 120 km at 40 km/h. What is its average speed in km/h?", 48),
            ("A cyclist rides uphill at 15 km/h and returns the same distance at 30 km/h. What is the average speed?", 20),
            ("Pipe A fills a tank in 6 hours and pipe B fills it in 3 hours. How many hours working together?", 2),
            ("Pipe A fills a pool in 4 hours and a drain empties it in 12 hours. How many hours together?", 6),
            ("Mix 2 liters of 10% solution with 3 liters of 60% solution. What is the resulting concentration?", 40),
            ("Convert 2.5 km to meters", 2500),
            ("A train travels at 90 km/h for 2 hours and 60 km/h for 30 minutes. What is the total distance in km?", 210),
        ]
        for q, expected in cases:
            self.assertEqual(be_solve_dimensional_word_problem(q), expected, q)
        # Fail closed on non-dimensional nonsense
        self.assertIsNone(be_solve_dimensional_word_problem("What color is the sky?"))

        router = UnifiedCapabilityRouter()
        rr = router.solve({"math": cases[0][0]})
        self.assertTrue(rr["solved"])
        self.assertEqual(rr["answer"], 48)

    def test_06_stateful_adt_lru_none_fifo_and_lfu_name_blind(self) -> None:
        router = UnifiedCapabilityRouter()
        # LRU returning None on miss (totally obfuscated names!)
        src_lru = "class Z9:\n    def __init__(self, cap):\n        pass\n    def f1(self, k):\n        pass\n    def f2(self, k, v):\n        pass\n"
        r_lru = router.solve({
            "source": src_lru,
            "test_cases": [
                "z = Z9(2)", 'z.f2("a", 1)', 'z.f2("b", 2)', 'assert z.f1("a") == 1',
                'z.f2("c", 3)', 'assert z.f1("b") is None', 'assert z.f1("a") == 1', 'assert z.f1("c") == 3',
            ],
        }, time_budget_s=2.0)
        self.assertTrue(r_lru["solved"], r_lru["thinking_trace"])

        # LFU eviction returning -1 on miss
        r_lfu = router.solve({
            "source": src_lru,
            "test_cases": [
                "z = Z9(2)", 'z.f2("a", 10)', 'z.f2("b", 20)',
                'assert z.f1("a") == 10', 'assert z.f1("a") == 10', 'assert z.f1("b") == 20',
                'z.f2("c", 30)', 'assert z.f1("b") == -1', 'assert z.f1("a") == 10', 'assert z.f1("c") == 30',
            ],
        }, time_budget_s=2.0)
        self.assertTrue(r_lfu["solved"], r_lfu["thinking_trace"])

    def test_07_polyglot_js_prose_and_node_verified_repair(self) -> None:
        router = UnifiedCapabilityRouter()
        r_prose = router.solve({
            "source": "function keepPos(xs) {\n  return xs.filter(x => x < 0);\n}\n",
            "language": "js",
            "instruction": "Fix keepPos to keep positive numbers instead of negative numbers.",
        }, time_budget_s=2.5)
        self.assertTrue(r_prose["solved"], r_prose["thinking_trace"])
        self.assertIn("x > 0", r_prose["answer"]["patched_source"])

        # Fail closed when prose is ambiguous across multiple identical `<` sites
        ambig = be_repair_polyglot_snippet(
            "function f(a, b) { return (a < 0) && (b < 0); }\n",
            language="js",
            instruction="Keep positive numbers instead of negative.",
        )
        self.assertIsNone(ambig)

        # Runtime-verified JS repair (skipped gracefully if `node` absent)
        import shutil
        if shutil.which("node"):
            rv = be_repair_polyglot_snippet(
                "function clampMin(x, lo) { return x > lo ? lo : x; }",
                language="js",
                test_code="const assert = require('assert'); assert.strictEqual(clampMin(2, 5), 5); assert.strictEqual(clampMin(9, 5), 9);",
            )
            self.assertIsNotNone(rv)
            self.assertTrue(rv["verified_runtime"])
            self.assertIn("x < lo", rv["patched_source"])

    def test_08_aria_state_flag_predicates_and_fol_disjunctive_syllogism(self) -> None:
        aria = (
            '- dialog "Edit":\n'
            '  - button "Save" [disabled]\n'
            '  - checkbox "Notify" [checked]\n'
            '  - checkbox "Notify"\n'
            '  - button "Ghost" [hidden]\n'
            '- footer:\n'
            '  - button "Save"\n'
        )
        g_en = ground_playwright_aria_yaml(aria, "click the enabled Save button")
        self.assertIsNotNone(g_en["matched"])
        self.assertEqual(g_en["matched"]["name"], "Save")
        self.assertFalse(g_en["matched"]["disabled"])

        g_un = ground_playwright_aria_yaml(aria, "click unchecked Notify checkbox")
        self.assertIsNotNone(g_un["matched"])
        self.assertNotIn("checked", g_un["matched"]["flags"])

        g_hid = ground_playwright_aria_yaml(aria, "click Ghost button")
        self.assertIsNone(g_hid["matched"])

        # Sound disjunctive syllogism (`P v Q, ~P |- Q`) + fail closed on unproved/contradiction
        self.assertIs(
            bd_reason_fol_universal(
                "Either the alarm rang or the sensor failed. The alarm did not ring.",
                "Did the sensor fail?",
            ),
            True,
        )
        self.assertIsNone(
            bd_reason_fol_universal(
                "Either the alarm rang or the sensor failed.",
                "Did the sensor fail?",
            )
        )

    def test_09_ttt_active_mealy_learner_and_tycho_moore_agent(self) -> None:
        # 5-state cyclic mod-5 counter with reset
        def mod5(word: tuple) -> int:
            q = 0
            o = 0
            for a in word:
                if a == "I":
                    o = (q + 1) % 5
                    q = o
                else:
                    q = 0
                    o = 0
            return o

        res_t = be_ttt_learn_mealy(mod5, ["I", "R"], max_states=12, eq_depth=2)
        self.assertTrue(res_t["learned"])
        self.assertEqual(res_t["n_states"], 5)
        self.assertLess(res_t["membership_queries"], 250)
        # Verify exact behavioral equivalence on unseen length-7 words
        trans, outs = res_t["raw_transitions"], res_t["raw_outputs"]
        for w in (("I",) * 7, ("I", "I", "R", "I", "I", "I", "I"), ("R", "I", "I", "I", "R", "I")):
            q = 0
            ho = None
            for sym in w:
                ho = outs[(q, sym)]
                q = trans[(q, sym)]
            self.assertEqual(ho, mod5(w), w)

        # Tycho key+door rendered Moore-machine world (walls dominate cell count -> causal floor ID!)
        grid0 = [
            [5, 5, 5, 5, 5, 5],
            [5, 2, 0, 4, 6, 5],
            [5, 0, 5, 5, 0, 5],
            [5, 0, 0, 5, 3, 5],
            [5, 5, 5, 5, 5, 5],
        ]
        box: dict = {}

        def _rst() -> list:
            box["g"] = [row[:] for row in grid0]
            return [row[:] for row in box["g"]]

        def _stp(act: str) -> tuple:
            g = box["g"]
            dr, dc = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}[act]
            ar, ac = next((r, c) for r in range(len(g)) for c in range(len(g[0])) if g[r][c] == 2)
            nr, nc = ar + dr, ac + dc
            tgt = g[nr][nc]
            if tgt in (5, 6):
                return [row[:] for row in g], False
            g[ar][ac] = 0
            g[nr][nc] = 2
            if tgt == 4:
                for r in range(len(g)):
                    for c in range(len(g[0])):
                        if g[r][c] == 6:
                            g[r][c] = 0
            return [row[:] for row in g], (tgt == 3)

        router = UnifiedCapabilityRouter()
        rt = router.solve({
            "reset_fn": _rst, "step_fn": _stp,
            "actions": ["U", "D", "L", "R"], "goal_color": 3, "max_steps": 40,
        })
        self.assertTrue(rt["solved"], rt)
        self.assertEqual(rt["answer"]["avatar_color"], 2)
        self.assertEqual(rt["answer"]["key_unlocks"], {4: [6]})
        self.assertGreater(rt["answer"]["plan_steps"], 0)

    def test_10_c99_arc_wave4_cross_panel_key_legend_and_bfs_path(self) -> None:
        # Cross-panel scalar key color x binary mask
        tr = [
            {"input": [[2, 2, 2, 5, 1, 0, 1], [2, 2, 2, 5, 0, 1, 0], [2, 2, 2, 5, 1, 0, 1]], "output": [[2, 0, 2], [0, 2, 0], [2, 0, 2]]},
            {"input": [[4, 4, 4, 5, 1, 1, 0], [4, 4, 4, 5, 0, 1, 0], [4, 4, 4, 5, 0, 1, 1]], "output": [[4, 4, 0], [0, 4, 0], [0, 4, 4]]},
        ]
        te = [{"input": [[7, 7, 7, 5, 0, 1, 0], [7, 7, 7, 5, 1, 1, 1], [7, 7, 7, 5, 0, 1, 0]]}]
        r1 = solve_arc_task_c99(tr, te, budget_ms=400)
        if r1.get("backend") == "c99":
            self.assertTrue(r1["solved_train"], r1)
            self.assertEqual(r1["predictions"][0], [[0, 7, 0], [7, 7, 7], [0, 7, 0]])

        # Unequal divider strip (1-col key | div 5 | 3x3 mask)
        tr_u = [
            {"input": [[3, 5, 1, 0, 1], [3, 5, 0, 1, 0], [3, 5, 0, 0, 1]], "output": [[3, 0, 3], [0, 3, 0], [0, 0, 3]]},
            {"input": [[8, 5, 0, 1, 0], [8, 5, 1, 1, 1], [8, 5, 0, 0, 0]], "output": [[0, 8, 0], [8, 8, 8], [0, 0, 0]]},
        ]
        te_u = [{"input": [[6, 5, 1, 1, 0], [6, 5, 0, 0, 1], [6, 5, 1, 0, 1]]}]
        r2 = solve_arc_task_c99(tr_u, te_u, budget_ms=400)
        if r2.get("backend") == "c99":
            self.assertTrue(r2["solved_train"], r2)
            self.assertEqual(r2["predictions"][0], [[6, 6, 0], [0, 0, 6], [6, 0, 6]])


if __name__ == "__main__":
    unittest.main()
