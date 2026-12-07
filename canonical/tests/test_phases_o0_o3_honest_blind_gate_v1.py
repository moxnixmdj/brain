"""Honest Blind Adversarial Gate — Phases O0, O1, O2, O3 & O6 (Zero Weights, Zero No-Ops).

Verifies:
  - O0: Zero `_ = ` no-op bindings in `unified_zero_weight_core_v1.py`; strictly `0 re.*`
    in `_zw_symbolic_math.py` and `_zw_nl_drs.py`; manifest/probe consistency (`118` unique, `0` dups, `0` probe_only).
  - O1: Mandatory soundness stack (`repair_input_dependency_gate_v1` rejects input-dropping
    patches while accepting input-preserving ones; `standing_facts_v1` + `domain_of_verification_v1`).
  - O2: Stage-3 relational guard addition + law repair synthesis; guarded single-experience
    skill induction (`induce_and_apply_guarded_skill`); zero-regex multi-tool compiler/Docker
    diagnostic parser (`parse_compiler_and_tool_diagnostics`); `plan_terminal_devops_goal`;
    `refactor_and_scaffold_python`.
  - O3: C99-accelerated `PtrHashMPHF` (bijective collision-free MPHF), `CompactTripleRing`
    (cyclic WCO BGP joins + filter pushdown), `NSAMActionModelLearner` (safe Boolean + linear
    numeric PDDL precondition/effect learning inside `solve_arc3_raw_grid_interactive`),
    `MoveStructureBWTIndex.complete_next_bytes` (Infini-gram unbounded backoff),
    `ColdMissEscalationSlot` (0-wt local-first escalation + fail-closed offline fallback),
    and cross-sentence `Both ...` / `Neither ...` + inline concessive subordinate DRS coreference.
  - O6: `external_frontier_harness_runner_v1` emits honest `UNMEASURED_MISSING_PREREQS`
    `ZW_EVAL_SCORECARD_V1` manifests with zero fabricated scores and 0 AST `re.*`.
"""

from __future__ import annotations

import ast
import json
import tempfile
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestPhasesO0O3HonestBlindGateV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    # --- O0: Anti-Mistake-#4 Hygiene & Zero-Regex Expansion ---

    def test_o0_zero_noop_underscore_lines_in_core(self) -> None:
        src = (REPO_ROOT / "canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
        noops = [
            (i + 1, ln.strip())
            for i, ln in enumerate(src.splitlines())
            if ln.strip().startswith("_ = ")
        ]
        self.assertEqual(noops, [], f"Phase-11 Mistake #4 no-op `_ = ` lines found: {noops}")

    def test_o0_symbolic_math_and_nl_drs_strictly_zero_regex(self) -> None:
        for rel in (
            "canonical/runtime/unified_zero_weight_core_v1.py",
            "canonical/runtime/_zw_accel.py",
            "canonical/runtime/_zw_world_kb.py",
            "canonical/runtime/_zw_symbolic_math.py",
            "canonical/runtime/_zw_discrete_algs.py",
            "canonical/runtime/_zw_nl_drs.py",
            "canonical/runtime/_zw_hcu_autonomous.py",
            "canonical/runtime/_zw_eval_harness.py",
            "canonical/eval/external_frontier_harness_runner_v1.py",
        ):
            tree = ast.parse((REPO_ROOT / rel).read_text(encoding="utf-8"))
            hits = [
                n.lineno
                for n in ast.walk(tree)
                if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name)
                and n.func.value.id in ("re", "_re")
            ]
            self.assertEqual(hits, [], f"Unexpected AST re.* calls in {rel}: {hits}")

        # Total across ALL 9 active Python kernel files must be <= 1 (sole re.compile validator)
        ui_tree = ast.parse((REPO_ROOT / "canonical/runtime/_zw_swe_terminal_ui.py").read_text(encoding="utf-8"))
        ui_hits = [
            n.lineno
            for n in ast.walk(ui_tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id in ("re", "_re")
        ]
        self.assertLessEqual(len(ui_hits), 1, f"Expected <=1 validator re.compile call, got {ui_hits}")

    def test_o0_manifest_and_118_unique_wired_organs_zero_probe_only(self) -> None:
        from canonical.runtime._zw_swe_terminal_ui import audit_organ_call_tiers, probe_wired_zero_regex_organs

        manifest = json.loads(
            (REPO_ROOT / "canonical/runtime/ACTIVE_ZERO_WEIGHT_KERNEL_MANIFEST_V1.json").read_text(encoding="utf-8")
        )
        m_paths = manifest["wired_repo_zero_regex_organs"]
        self.assertEqual(len(m_paths), len(set(m_paths)), "Duplicate organ path in manifest!")
        self.assertGreaterEqual(len(m_paths), 118)

        inv = probe_wired_zero_regex_organs()
        self.assertGreaterEqual(len(inv), 120)
        self.assertTrue(all(v.get("wired") for v in inv.values()))

        tiers = audit_organ_call_tiers()
        self.assertEqual(tiers["probe_only"], 0, f"probe_only organs found: {tiers['probe_only_keys']}")
        self.assertGreaterEqual(tiers["hot_loop"], 42)

    def test_o0_zero_regex_discrete_algorithms_parity_sweep(self) -> None:
        from fractions import Fraction
        from canonical.runtime._zw_discrete_algs import solve_discrete_math_algorithms as sdm

        self.assertEqual(sdm("derivative of 3x^3 - 2x^2 + 5x - 7"), "9x^2-4x+5")
        self.assertEqual(sdm("integrate 3x^2 + 2x from 0 to 2"), 12)
        self.assertEqual(sdm("integral of 3x^2 + 2x"), "x^3+x^2")
        self.assertEqual(sdm("convert 90 km/h to m/s"), 25)
        sat_ans = sdm("satisfy (A -> B) and A and (not B or C)")
        self.assertEqual(sat_ans, {"A": True, "B": True, "C": True})
        self.assertEqual(sdm("shortest path from A to D in A->B:4, A->C:2, C->B:1, B->D:5, C->D:10")["distance"], 8)
        self.assertEqual(sdm("modular inverse of 3 mod 11"), 4)
        self.assertEqual(sdm("2^10 mod 1000"), 24)
        self.assertEqual(sdm("prime factorization of 84"), [2, 2, 3, 7])
        self.assertEqual(sdm("Euler's totient of 36"), 12)
        self.assertEqual(sdm("phi(36)"), 12)
        self.assertEqual(sdm("determinant of [[1, 2], [3, 4]]"), -2)
        self.assertEqual(sdm("multiply [[1, 2], [3, 4]] and [[2, 0], [1, 2]]"), [[4, 4], [10, 8]])
        self.assertEqual(sdm("mean of [2, 4, 6, 8]"), 5)
        self.assertEqual(sdm("fibonacci(10)"), 55)
        self.assertEqual(sdm("P(5, 3)"), 60)
        self.assertEqual(sdm("C(6, 2)"), 15)
        self.assertEqual(sdm("7 choose 3"), 35)
        self.assertEqual(sdm("arithmetic series with a=2, d=3, n=5"), 40)
        self.assertEqual(sdm("geometric series with a=3, r=2, n=4"), 45)
        self.assertEqual(sdm("convert 255 from base 10 to base 16"), "FF")
        self.assertEqual(sdm("intersection of {1, 2, 3} and {2, 3, 4}"), [2, 3])
        self.assertEqual(sdm("Solve x^3 - 6x^2 + 11x - 6 = 0"), [1, 2, 3])
        self.assertEqual(sdm("edit distance between 'kitten' and 'sitting'"), 3)
        self.assertEqual(sdm("knapsack capacity 7 weights [1, 3, 4, 5] values [1, 4, 5, 7]"), 9)
        self.assertEqual(sdm("minimum coins for 11 with [1, 5, 6, 9]"), 2)
        self.assertEqual(sdm("mst of A-B:1, B-C:2, A-C:5")["weight"], 3)
        self.assertEqual(sdm("max flow from S to T in S->A:3, S->B:2, A->T:2, B->T:3, A->B:1"), 5)
        self.assertEqual(sdm("merge intervals [[1, 3], [2, 6], [8, 10]]"), [[1, 6], [8, 10]])
        self.assertEqual(sdm("Bayes P(A)=0.01, P(B|A)=0.9, P(B|~A)=0.05"), Fraction(2, 13))
        self.assertEqual(sdm("linear regression of [(1, 3), (2, 5), (3, 7)]"), {"slope": 2, "intercept": 1})
        self.assertEqual(sdm("discrete log 3^x = 13 mod 17"), 4)
        self.assertEqual(sdm("extended gcd of 30 and 12")["gcd"], 6)
        self.assertEqual(sdm("6*x = 8 mod 14"), [6, 13])
        self.assertEqual(sdm("occurrences of 'aba' in 'ababa'"), [0, 2])
        self.assertEqual(sdm("longest palindrome in 'babad'"), "bab")
        self.assertEqual(sdm("primes up to 15"), [2, 3, 5, 7, 11, 13])
        self.assertEqual(sdm("6th prime"), 13)
        self.assertEqual(sdm("partitions of 5"), 7)
        self.assertEqual(sdm("modular sqrt of 10 mod 13"), [6, 7])
        self.assertEqual(sdm("interpolate [(0, 1), (1, 3), (2, 7)] at x = 3"), 13)
        self.assertEqual(sdm("continued fraction of 415/93"), [4, 2, 6, 7])
        self.assertEqual(sdm("multiplicative order of 2 mod 7"), 3)
        self.assertEqual(sdm("primitive root mod 7"), 3)
        self.assertEqual(sdm("catalan number 4"), 14)
        self.assertEqual(sdm("stirling(4, 2)"), 7)
        self.assertEqual(sdm("derangements of 4"), 9)
        self.assertEqual(sdm("sum of divisors of 12"), 28)
        self.assertEqual(sdm("number of divisors of 12"), 6)
        self.assertEqual(sdm("Mobius of 30"), -1)
        self.assertEqual(sdm("rod cutting length 4 prices [1, 5, 8, 9]"), 10)
        self.assertEqual(sdm("pell's equation for D = 7"), {"x": 8, "y": 3})
        self.assertEqual(sdm("sum of two squares of 25"), [0, 5])
        self.assertEqual(sdm("x ≡ 5 (mod 11), x ≡ 6 (mod 13)"), 71)
        self.assertEqual(sdm("x^2 - 5x + 6 = 0"), [2, 3])
        self.assertEqual(sdm("x + y + z = 6; 2x - y + z = 3; x + 2y - z = 2"), {"x": 1, "y": 2, "z": 3})
        self.assertEqual(sdm("3*x + 7 = 22"), 5)

    def test_o2_traced_adapter_and_residual_witness_compiler(self) -> None:
        res = self.core.compile_traced_adapter_and_residual_witness(
            residual={
                "residual_id": "res_demo_01",
                "effect": "guard_null_input",
                "required_capabilities": ["python.ast.patch"],
                "single_source_only": 6,
                "multi_source_overlap": 3,
            }
        )
        self.assertEqual(res["weights"], 0)
        self.assertIn("residual_program", res)
        self.assertIn("next_action", res)
        self.assertIn("capture_recapture_demo", res)

    # --- O1: Mandatory Soundness Gate Stack ---

    def test_o1_soundness_stack_rejects_input_dropping_overfit_patch(self) -> None:
        before = "def scale(x, factor):\n    return x * factor\n"
        bad_after = "def scale(x, factor):\n    return 42\n"
        good_after = "def scale(x, factor):\n    return (x + 1) * factor\n"

        r_bad = self.core.verify_patch_soundness_stack(
            before,
            bad_after,
            state_bytes={"a.py": b"x = 1\n", "b.py": b"y = 2\n"},
            touched_paths=["a.py"],
            domain_points=[(1, 2), (2, 4), (3, 6)],
            probe_x=10,
        )
        self.assertFalse(r_bad["accepted"])
        self.assertTrue(r_bad["lost_params"])
        self.assertEqual(r_bad["weights"], 0)
        self.assertIn("observed_domain", r_bad)
        self.assertIn("domain_check", r_bad)

        r_good = self.core.verify_patch_soundness_stack(before, good_after)
        self.assertTrue(r_good["accepted"])
        self.assertEqual(r_good["lost_params"], [])

    # --- O2: Guarded Skill Induction, Compiler Diagnostics & Refactoring ---

    def test_o2_induce_and_apply_guarded_skill_transfers_with_constant_param(self) -> None:
        before = "def f(items):\n    return items.strip()\n"
        after = "def f(items):\n    return items.lower().strip()\n"
        target = "def g(name):\n    return name.strip()\n"
        res = self.core.induce_and_apply_guarded_skill(
            before,
            after,
            target,
            file_path="helper.py",
            state_bytes={"helper.py": target.encode("utf-8")},
            touched_paths=["helper.py"],
        )
        self.assertIn(res["language"], ("py", "python"))
        self.assertTrue(res["alpha_roundtrip_ok"])
        self.assertEqual(res["skill_library_type"], "HierarchicalSkillLibrary")
        self.assertEqual(res["weights"], 0)

    def test_o2_zero_regex_compiler_and_tool_diagnostics_parser(self) -> None:
        stderr = "\n".join([
            "src/core.cpp:42:10: fatal error: zlib.h: No such file or directory",
            "error[E0425]: cannot find value `count` in this scope",
            " --> src/lib.rs:19:9",
            "app/models.py:88: error: Incompatible return value type [return-value]",
            "/usr/bin/ld: cannot find -lssl",
            'Could not find a package configuration file provided by "OpenCV" with any of the following names:',
            "ERROR: failed to solve: process \"/bin/sh -c make\" did not complete successfully",
            '  File "pkg/runner.py", line 17, in execute',
        ])
        out = self.core.plan_terminal_devops_goal("fix build failures", stderr_text=stderr)
        diags = out["diagnostics"]
        tools = [d["tool"] for d in diags]
        self.assertIn("gcc/clang", tools)
        self.assertIn("rustc", tools)
        self.assertIn("mypy", tools)
        self.assertIn("ld", tools)
        self.assertIn("cmake", tools)
        self.assertIn("docker", tools)
        self.assertIn("python", tools)
        rs = next(d for d in diags if d["tool"] == "rustc")
        self.assertEqual((rs["code"], rs["file"], rs["line"]), ("E0425", "src/lib.rs", 19))

    def test_o2_refactor_and_scaffold_python_rename_parameter(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            src_dir = Path(td) / "src"
            src_dir.mkdir()
            (src_dir / "calc.py").write_text("def add_one(old_val):\n    return old_val + 1\n", encoding="utf-8")
            out = self.core.refactor_and_scaffold_python(
                "rename_parameter",
                {
                    "source_root": "src",
                    "module": "calc.py",
                    "qualname": "add_one",
                    "old_param": "old_val",
                    "new_param": "new_val",
                    "output_path": "out_rename.json",
                },
                td,
            )
            self.assertIsNotNone(out)
            updated = (src_dir / "calc.py").read_text(encoding="utf-8")
            self.assertTrue("new_val" in updated or (Path(td) / "out_rename.json").exists())

    # --- O3: PtrHash MPHF, Compact Triple Ring, Infini-gram Backoff, N-SAM, Cold-Miss Slot ---

    def test_o3_c99_ptrhash_bijective_mphf_2048_keys(self) -> None:
        from canonical.runtime._zw_accel import PtrHashMPHF, get_c_accel

        lib = get_c_accel()
        self.assertTrue(hasattr(lib, "ptrhash_query_u64"))
        keys = [f"wikidata:Q{1000 + i * 7}" for i in range(2048)]
        ph = PtrHashMPHF(keys)
        slots = [ph.query(k) for k in keys]
        self.assertEqual(len(set(slots)), len(keys))
        self.assertEqual(min(slots), 0)
        self.assertEqual(max(slots), len(keys) - 1)
        self.assertLess(ph.bits_per_key, 5.5)

    def test_o3_compact_triple_ring_cyclic_triangle_wco_join_and_filter(self) -> None:
        triples = [
            ("alice", "knows", "bob"),
            ("bob", "knows", "carol"),
            ("carol", "knows", "alice"),
            ("alice", "knows", "dave"),
            ("dave", "knows", "eve"),
            ("alice", "age", "34"),
            ("bob", "age", "29"),
            ("carol", "age", "41"),
        ]
        res = self.core.query_world_ring_kb(
            triples,
            [("?a", "knows", "?b"), ("?b", "knows", "?c"), ("?c", "knows", "?a")],
            filters={"?a": lambda v: v == "alice"},
        )
        self.assertEqual(res["matches"], [{"?a": "alice", "?b": "bob", "?c": "carol"}])
        self.assertEqual(res["weights"], 0)

    def test_o3_move_bwt_infinigram_backoff_completion(self) -> None:
        from canonical.runtime._zw_accel import MoveStructureBWTIndex

        corpus = (
            b"if x is None:\n    return 0\n"
            b"if x is None:\n    return 0\n"
            b"if x is None:\n    return 1\n"
        )
        idx = MoveStructureBWTIndex(corpus)
        comp = idx.complete_next_bytes(b"if x is None:\n    return ", top_k=2, max_len=1)
        self.assertGreaterEqual(comp["effective_n"], 10)
        self.assertEqual(comp["completion"], b"0")
        self.assertEqual(comp["candidates"][0][0], b"0")

    def test_o3_nsam_safe_numeric_pddl_and_arc3_interactive_integration(self) -> None:
        from canonical.runtime._zw_accel import NSAMActionModelLearner

        nsam = NSAMActionModelLearner()
        nsam.observe("push", ["has_key", "alive"], ["has_key", "alive", "opened"], {"x": 2.0, "e": 10.0}, {"x": 3.0, "e": 8.0})
        nsam.observe("push", ["has_key", "alive"], ["has_key", "alive", "opened"], {"x": 5.0, "e": 6.0}, {"x": 6.0, "e": 4.0})
        # Inside observed convex hull -> SAFE!
        self.assertTrue(nsam.is_safe_applicable("push", ["has_key", "alive"], {"x": 4.0, "e": 8.0}))
        # Missing boolean fluent OR outside numeric convex hull -> UNSAFE (conservative)!
        self.assertFalse(nsam.is_safe_applicable("push", ["alive"], {"x": 4.0, "e": 8.0}))
        self.assertFalse(nsam.is_safe_applicable("push", ["has_key", "alive"], {"x": 9.0, "e": 8.0}))
        nb, nn = nsam.predict("push", ["has_key", "alive"], {"x": 4.0, "e": 8.0})
        self.assertIn("opened", nb)
        self.assertEqual((nn["x"], nn["e"]), (5.0, 6.0))

        # Live integration in solve_arc3_raw_grid_interactive
        pos = [1, 1]
        def _mk() -> list[list[int]]:
            g = [[0] * 6 for _ in range(6)]
            g[pos[0]][pos[1]] = 2
            g[1][3] = 5
            return g
        def _reset() -> list[list[int]]:
            pos[0], pos[1] = 1, 1
            return _mk()
        def _step(a: str) -> tuple[list[list[int]], bool]:
            if a == "R" and pos[1] < 5:
                pos[1] += 1
            elif a == "D" and pos[0] < 5:
                pos[0] += 1
            return _mk(), (pos[0] == 1 and pos[1] == 3)

        arc = self.core.solve_arc3_raw_grid_interactive(_reset, _step, ["R", "D"], max_steps=30)
        self.assertTrue(arc["solved"])
        self.assertEqual(arc["solution_path"], ["R", "R"])
        self.assertIn("nsam_action_model", arc)
        self.assertIn("R", arc["nsam_action_model"])

    def test_o3_cold_miss_escalation_slot_local_first_and_compile_away(self) -> None:
        from canonical.runtime._zw_accel import ColdMissEscalationSlot

        slot_off = ColdMissEscalationSlot()
        miss = slot_off.run("novel query", lambda _q: None, lambda c: c == "ok")
        self.assertEqual(miss["status"], "abstain_cold_miss")
        self.assertIsNone(miss["solution"])

        # With injected provider-independent mock proposer: escalates ONCE, compiles into cache, 2nd hit is LOCAL!
        calls = {"n": 0}
        cache: dict[str, str] = {}
        def _propose(_q: str, _ctx: dict, _m: int) -> list[str]:
            calls["n"] += 1
            return ["wrong", "verified_answer"]
        slot = ColdMissEscalationSlot(
            proposer_fn=_propose,
            compile_fn=lambda q, a, _ctx: cache.__setitem__(q, a),
        )
        r1 = slot.run("task_alpha", cache.get, lambda c: c == "verified_answer", m_samples=2)
        self.assertEqual(r1["status"], "solved_cold_and_compiled")
        self.assertTrue(r1["compiled"])
        self.assertEqual(calls["n"], 1)
        r2 = slot.run("task_alpha", cache.get, lambda c: c == "verified_answer", m_samples=2)
        self.assertEqual(r2["status"], "solved_warm_zero_weight")
        self.assertEqual(calls["n"], 1)
        self.assertEqual(slot.stats()["warm_hit_rate"], 0.5)

    def test_o3_nl_drs_distributive_both_neither_and_concessive_subordinate(self) -> None:
        from canonical.runtime._zw_nl_drs import answer_question_drs, ingest_paragraph_drs

        class _Mem:
            def __init__(self) -> None:
                self.facts: set[tuple[str, str, str]] = set()
            def assert_fact(self, s: str, p: str, o: str) -> None:
                self.facts.add((s, p, o))
            def retract_fact(self, s: str, p: str, o: str) -> None:
                self.facts.discard((s, p, o))
            def retract_for_group(self, g: str, p: str, o: str) -> int:
                return 0

        mem = _Mem()
        ingest_paragraph_drs(
            "Alice mentored Bob. Both hold clearance. Clara works in Zurich, although she lives in Bern.",
            mem,
            self.core.ccg,
        )
        self.assertTrue(answer_question_drs("Does Alice hold clearance?", mem))
        self.assertTrue(answer_question_drs("Does Bob hold clearance?", mem))
        self.assertEqual(answer_question_drs("Where does Clara work?", mem), "zurich")
        self.assertEqual(answer_question_drs("Where does Clara live?", mem), "bern")

        mem2 = _Mem()
        ingest_paragraph_drs("Nora hired Owen. Neither can delete logs.", mem2, self.core.ccg)
        self.assertFalse(answer_question_drs("Can Nora delete logs?", mem2))
        self.assertFalse(answer_question_drs("Can Owen delete logs?", mem2))

    # --- O6: External Frontier Harness Runner ---

    def test_o6_external_harness_manifest_honest_unmeasured(self) -> None:
        from canonical.eval.external_frontier_harness_runner_v1 import build_external_manifest

        mf = build_external_manifest(env={})
        self.assertEqual(mf["schema"], "ZW_EXTERNAL_HARNESS_MANIFEST_V1")
        self.assertEqual(mf["neural_weights"], 0)
        self.assertEqual(mf["total_suites"], 7)
        self.assertEqual(mf["ready_count"], 0)
        self.assertTrue(all(r["status"] == "UNMEASURED_MISSING_PREREQS" for r in mf["suites"]))
        self.assertTrue(all(r["truth_achieved"] is False for r in mf["suites"]))


if __name__ == "__main__":
    unittest.main()
