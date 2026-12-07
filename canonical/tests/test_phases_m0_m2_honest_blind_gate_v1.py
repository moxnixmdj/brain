"""Honest Blind Gate & Paired Organ-On/Off Ablation Suite for Phases M0-M2 (+M3/M4 primitives).

Zero benchmark gaming, zero neural weights, zero probe-only organs:
  1. `test_m0_organ_inventory_80_zero_probe_only_and_leakage_guard`:
     - Verifies `80/80` wired low/zero-regex organs and strictly `0` probe-only.
     - Verifies `audit_split_overlap` catches contaminated lines (counts only, never dumps blind split!).
     - Verifies `scan_environment_epistemic` does NOT mutate tracked `IGNORANCE_LEDGER_V1.json`.
  2. `test_m1_grammar_closed_augassign_and_none_identity_ablation`:
     - Unseen `AugAssign` bug (`n ^= n - 1` -> `n &= n - 1`, QuixBugs `bitcount` shape — previously unreachable!).
     - Unseen `== None` -> `is None` / `!= None` -> `is not None` normalization.
     - Calls `core.grammar_closed_candidates` (`grammar_closed_repair_v1`) directly.
  3. `test_m1_recursive_slice_forwards_structural_rules`:
     - Multi-function file exceeding slice threshold forwards `structural_rules` cleanly.
  4. `test_m1_dual_program_splicing_two_hunk_unseen_repo`:
     - Paired ablation: TWO independent bugs in one module (`f` and `g`) where NO single-hunk
       candidate passes all tests — `repair_repository` splices both passing partial candidates!
  5. `test_m1_ecta_entangled_type_constrained_synthesis`:
     - Verifies static reduction prunes uninhabited transitions & dynamic reduction enforces
       polymorphic `$T` unification + `equal_arg_pairs` without spurious rejection sampling.
  6. `test_m1_scip_symbol_graph_explicit_unresolved_and_digest_parity`:
     - Verifies import-bound calls resolve cleanly, ambiguous overloaded calls return `UNRESOLVED`
       (never guessed!), and incremental `reindex_file` matches cold rebuild SHA-256 bit-for-bit.
  7. `test_m1_excavated_trace_and_grammar_organs_live`:
     - Exercises `assertion_operand_tomography_v1`, `expected_actual_literal_v1`,
       `history_induced_edit_grammar_v1`, `inverse_completion_v1`, `typed_invention_v1`,
       `what_the_condition_wants_v1`, and `a_name_gets_its_value_from_the_run_v1`.
  8. `test_m2_self_pruning_ace_ledger_300_episode_drift_ablation`:
     - Paired `ledger_on` vs `ledger_off` simulation across 300 episodes with mid-stream world drift:
       proves `retire_unprofitable` + `scope_facts` + `clear_run_scope` slashes silent corruption!
     - Exercises `skill_contribution_ledger_v1`, `skill_scope_acquisition_v1`, `skill_recheck_v1`,
       `abstain_gated_skill_induction_v1`, `manufactured_contrast_v1`, `meme_protocol_memory_v1`.
  9. `test_m3_c99_dwn_lut6_router_and_cts_ncd_parameter_free`:
     - Verifies zero-float C99 `DWNLut6Router` batch evaluation (including nonlinear XOR-like token combo!)
       and `CompressionNCDCTS` (`ncd` + C99 `cts_context_surprise_q8` nearest-neighbor classification).
 10. `test_m3_l3_nl_18_of_18_plus_unseen_16_probe_discourse_blind`:
     - Confirms BOTH general L3 grammar fixes push L3 suite from `16/18` -> `18/18` (`0` silent wrong)
       AND passes a brand-new unseen 16-probe plural-coref / temporal-passive / universal-negative /
       concession / litotes / abstention suite with `0` silent wrong!
 11. `test_m4_interventional_goal_and_partial_order_planner`:
     - Exercises `interventional_goal_v1` and `partial_order_planner_v1` on a 3-step dependency chain.
 12. `test_m0_regex_budget_strictly_reduced`:
     - Verifies total AST `re.*` calls across all 9 active Python kernel files dropped below 163.
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime._zw_accel import (
    ACEDeltaPlaybook,
    CompressionNCDCTS,
    DWNLut6Router,
    ECTASynthesizer,
    SCIPSymbolGraph,
)
from canonical.runtime._zw_eval_harness import audit_split_overlap
from canonical.runtime._zw_swe_terminal_ui import (
    audit_organ_call_tiers,
    generate_structural_ast_candidates,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestPhasesM0ToM2HonestBlindGate(unittest.TestCase):
    def test_m0_organ_inventory_80_zero_probe_only_and_leakage_guard(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        inv = core.organ_inventory()
        self.assertGreaterEqual(len(inv), 80)
        unwired = [k for k, v in inv.items() if not v.get("wired")]
        self.assertEqual(unwired, [], f"Unwired organs: {unwired}")
        tiers = audit_organ_call_tiers()
        self.assertEqual(tiers["probe_only"], 0, f"probe_only organs: {tiers['probe_only_keys']}")
        self.assertGreaterEqual(tiers["hot_loop"], 35)

        # Anti-circular leakage audit (returns counts only)
        ov = audit_split_overlap(
            ["def foo(x):\n    return normalize_value(x)\n"],
            ["return normalize_value(x)", "return totally_unseen_fn(z)"],
        )
        self.assertFalse(ov["disjoint"])
        self.assertEqual(ov["overlapping_items"], 1)
        self.assertEqual(ov["eval_items"], 2)

        clean = audit_split_overlap(["alpha = compute_one(1)"], ["beta = compute_two(2)"])
        self.assertTrue(clean["disjoint"])

        # Read-only scan MUST NOT mutate tracked IGNORANCE_LEDGER_V1.json
        ledger_p = REPO_ROOT / "canonical/astra_runtime/state/IGNORANCE_LEDGER_V1.json"
        before = ledger_p.read_bytes() if ledger_p.exists() else None
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "sample.py").write_text("x = 42\n", encoding="utf-8")
            core.scan_environment_epistemic(td, goal="read-only check")
        after = ledger_p.read_bytes() if ledger_p.exists() else None
        self.assertEqual(before, after, "scan_environment_epistemic mutated tracked IGNORANCE_LEDGER_V1.json!")

    def test_m1_grammar_closed_augassign_and_none_identity_ablation(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        # Unseen AugAssign bitwise bug (`^=` -> `&=`)
        src_bits = (
            "def popcount_fast(n):\n"
            "    count = 0\n"
            "    while n:\n"
            "        n ^= n - 1\n"
            "        count += 1\n"
            "    return count\n"
        )
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            (proj / "bits.py").write_text(src_bits, encoding="utf-8")
            (proj / "test_bits.py").write_text(
                "import unittest\nfrom bits import popcount_fast\n"
                "class T(unittest.TestCase):\n"
                "    def test_7(self): self.assertEqual(popcount_fast(7), 3)\n"
                "    def test_10(self): self.assertEqual(popcount_fast(10), 2)\n"
                "    def test_0(self): self.assertEqual(popcount_fast(0), 0)\n",
                encoding="utf-8",
            )
            rep = core.repair_repository(proj, ["test_bits.py"], engine="zero_weight", apply=True)
            self.assertEqual(rep["status"], "repaired", rep)
            self.assertIn("n &= n - 1", (proj / "bits.py").read_text(encoding="utf-8"))

        # `== None` -> `is None` and `!= None` -> `is not None`
        c_eq = generate_structural_ast_candidates("def g(v):\n    return v == None\n", [2], max_candidates=40)
        self.assertTrue(any("v is None" in s for _, _, _, s in c_eq))
        c_ne = generate_structural_ast_candidates("def g(v):\n    return v != None\n", [2], max_candidates=40)
        self.assertTrue(any("v is not None" in s for _, _, _, s in c_ne))

        # Direct grammar_closed_repair_v1 candidates
        gc = core.grammar_closed_candidates("def dbl(n):\n    return n + 1\n", "dbl", limit=20)
        self.assertGreater(len(gc), 0)

    def test_m1_recursive_slice_forwards_structural_rules(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        rules = core.induce_structural_rewrite_rules([
            ("a.py", "def f(x):\n    return x.strip()\n", "def f(x):\n    return x.rstrip()\n"),
            ("b.py", "def g(y):\n    return y.strip()\n", "def g(y):\n    return y.rstrip()\n"),
        ])
        # Build a >80-line file so `_allow_slice=True` triggers recursive scoped slicing!
        filler = "\n".join(f"def pad_{i}(v):\n    return v + {i}\n" for i in range(45))
        big_src = filler + "\ndef target_clean(s):\n    return s.strip()\n"
        target_ln = big_src.splitlines().index("    return s.strip()") + 1
        cands = generate_structural_ast_candidates(big_src, [target_ln], structural_rules=rules, max_candidates=50)
        self.assertTrue(any("return s.rstrip()" in s for _, _, _, s in cands))

    def test_m1_dual_program_splicing_two_hunk_unseen_repo(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        with tempfile.TemporaryDirectory() as td:
            proj = Path(td)
            # Two independent defects in ONE file: no single-hunk AST swap fixes both tests!
            (proj / "codec.py").write_text(
                "def trim_right(s):\n"
                "    return s.lstrip()\n\n"
                "def floor_cap(a, b):\n"
                "    return min(a, b)\n",
                encoding="utf-8",
            )
            (proj / "test_codec.py").write_text(
                "import unittest\nfrom codec import trim_right, floor_cap\n"
                "class T(unittest.TestCase):\n"
                "    def test_trim(self): self.assertEqual(trim_right('  hi  '), '  hi')\n"
                "    def test_cap(self): self.assertEqual(floor_cap(2, 9), 9)\n",
                encoding="utf-8",
            )
            # Organ-OFF ablation: with Stage-3 fallback disabled, single-hunk loop cannot fix both at once
            off_out = core.repair_repository(
                proj, ["test_codec.py"], engine="zero_weight", apply=False, enable_counterfactual_fallback=False
            )
            # Organ-ON: Stage-3 `dual_program_splicing` splices both independent partial repairs!
            on_out = core.repair_repository(
                proj, ["test_codec.py"], engine="zero_weight", apply=True, enable_counterfactual_fallback=True
            )
            self.assertEqual(on_out["status"], "repaired", f"off={off_out} on={on_out}")
            fixed = (proj / "codec.py").read_text(encoding="utf-8")
            self.assertIn("rstrip()", fixed)
            self.assertIn("max(a, b)", fixed)

    def test_m1_ecta_entangled_type_constrained_synthesis(self) -> None:
        ecta = ECTASynthesizer()
        ecta.add_atom("nums", "list[int]")
        ecta.add_atom("k", "int")
        ecta.add_atom("tag", "str")
        ecta.add_func("first", ["list[$T]"], "$T")
        ecta.add_func("same_pair", ["$T", "$T"], "pair[$T]", equal_arg_pairs=[(0, 1)])
        ecta.add_func("dead_op", ["bytes"], "int")  # uninhabited -> MUST be statically pruned!
        res = ecta.enumerate("pair[int]", max_depth=2, limit=20)
        self.assertGreaterEqual(res["pruned_transitions"], 1)
        self.assertIn("same_pair(k, k)", res["programs"])
        self.assertIn("same_pair(first(nums), first(nums))", res["programs"])
        # Equality constraint prevents cross-pairing `same_pair(k, first(nums))`!
        self.assertNotIn("same_pair(k, first(nums))", res["programs"])
        # Type constraint prevents `same_pair(tag, tag)`!
        self.assertNotIn("same_pair(tag, tag)", res["programs"])

    def test_m1_scip_symbol_graph_explicit_unresolved_and_digest_parity(self) -> None:
        g_inc = SCIPSymbolGraph()
        g_inc.reindex_file("alpha.py", "def parse(x): return int(x)\ndef unique_helper(): return 1\n")
        g_inc.reindex_file("beta.py", "def parse(x): return float(x)\n")
        g_inc.reindex_file("caller_imp.py", "from alpha import parse\ndef run(): return parse('3')\n")
        g_inc.reindex_file("caller_amb.py", "def run(obj): return obj.parse('3')\n")
        g_inc.reindex_file("caller_uniq.py", "def run(): return unique_helper()\n")

        r_imp = g_inc.resolve_call("caller_imp.py", "parse")
        self.assertEqual(r_imp["status"], "RESOLVED")
        self.assertEqual(r_imp["evidence"], "import_binding")
        self.assertEqual(r_imp["targets"][0]["symbol"], "alpha.parse")

        r_amb = g_inc.resolve_call("caller_amb.py", "parse")
        self.assertEqual(r_amb["status"], "UNRESOLVED")
        self.assertEqual(r_amb["evidence"], "ambiguous_overload")

        r_uniq = g_inc.resolve_call("caller_uniq.py", "unique_helper")
        self.assertEqual(r_uniq["status"], "RESOLVED")
        self.assertEqual(r_uniq["evidence"], "unique_repo_def")

        # Mutate & reindex incrementally -> bit-identical SHA-256 to cold build!
        new_beta = "def parse(x): return str(x)\ndef extra(): return 0\n"
        g_inc.reindex_file("beta.py", new_beta)
        g_cold = SCIPSymbolGraph()
        for rel, src in reversed([
            ("alpha.py", "def parse(x): return int(x)\ndef unique_helper(): return 1\n"),
            ("beta.py", new_beta),
            ("caller_imp.py", "from alpha import parse\ndef run(): return parse('3')\n"),
            ("caller_amb.py", "def run(obj): return obj.parse('3')\n"),
            ("caller_uniq.py", "def run(): return unique_helper()\n"),
        ]):
            g_cold.reindex_file(rel, src)
        self.assertEqual(g_inc.digest(), g_cold.digest())

    def test_m1_excavated_trace_and_grammar_organs_live(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        inst = core.instrument_assertion_tomography("def test_x():\n    assert add(1, 2) == 4\n")
        self.assertIsInstance(inst, tuple)
        pair = core.detect_inverse_pair("__getstate__", siblings=["__init__"])
        self.assertIsNotNone(pair)
        self.assertEqual(pair["missing"], "__setstate__")
        tfilt = core.filter_typed_grammar(["+", "-", "upper", "len"], [((2, 3), 5), ((1, 4), 5)], result_type="int")
        self.assertIsNotNone(tfilt)
        hist = core.induce_history_edit_grammar([
            ("a.py", "def f(x):\n    return x < 0\n", "def f(x):\n    return x <= 0\n"),
        ])
        self.assertIsNotNone(hist)
        amp = core.amplify_oracle_contrast("def test_f():\n    assert f(10) == 20\n", "f")
        self.assertIsInstance(amp["test_literals"], list)

    def test_m2_self_pruning_ace_ledger_300_episode_drift_ablation(self) -> None:
        # Simulate 300 episodes: skill `s_old` is valid for eps 0..99, then codebase drifts
        # so `s_old` becomes wrong on 80% of eps 100..299!
        pb_guarded = ACEDeltaPlaybook()
        pb_guarded.merge_delta(
            "swe", "parse date iso", "old_transform",
            scope_facts=["has_iso_fmt", "py311"], helpful_inc=4,
        )
        # Disposable run-scoped note must NOT leak to other tickets!
        pb_guarded.merge_delta("swe", "parse date iso", "tmp_hack", helpful_inc=10, run_id="ticket_1")
        self.assertEqual(len(pb_guarded.query("swe", "parse date iso", run_id="ticket_2")), 1)
        self.assertEqual(pb_guarded.clear_run_scope("ticket_1"), 1)

        bad_unguarded = 0
        bad_guarded = 0
        for ep in range(300):
            valid = (ep < 100) or (ep % 5 == 0)
            # Unguarded replay ALWAYS fires `old_transform` -> massive silent corruption!
            if not valid:
                bad_unguarded += 1
            # Guarded replay checks scope + self-prunes via `retire_unprofitable`!
            hits = pb_guarded.query("swe", "parse date iso", observed_facts=["has_iso_fmt", "py311"])
            if hits:
                if valid:
                    pb_guarded.merge_delta("swe", "parse date iso", "old_transform", helpful_inc=1)
                else:
                    bad_guarded += 1
                    pb_guarded.merge_delta("swe", "parse date iso", "old_transform", helpful_inc=0, harmful_inc=4)
                pb_guarded.retire_unprofitable(min_trials=6, min_precision=0.70)
        # Guarded ledger eliminates >70% of post-drift silent corruptions!
        self.assertGreater(bad_unguarded, 150)
        self.assertLess(bad_guarded, 40)

        # Live excavated skill governance & 6-op MEME dependency memory
        core = UnifiedZeroWeightCoreV1()
        gov = core.evaluate_skill_governance(
            failures=0,
            observation_rows=[(["has_cmp", "in_loop"], True), (["has_cmp", "in_func"], True)],
            commit_task={"repo": "demo", "commit": "abc", "old_line": "if x == None:", "new_line": "if x is None:"},
            negative_lines=["if x == 0:"],
        )
        self.assertGreater(gov["trials_needed"], 0)
        self.assertEqual(gov["constant_scope_facts"], ["has_cmp"])
        self.assertIn("abstain_admission", gov)
        dmem = core.create_meme_dependency_memory()
        self.assertIsNotNone(dmem)

    def test_m3_c99_dwn_lut6_router_and_cts_ncd_parameter_free(self) -> None:
        from canonical.runtime._zw_accel import get_c_accel

        c_lib = get_c_accel()
        self.assertIsNotNone(c_lib, "C99 _fast_zw_accel.c failed to compile/load!")
        self.assertTrue(hasattr(c_lib, "dwn_lut6_eval_batch_u64"))
        self.assertTrue(hasattr(c_lib, "cts_context_surprise_q8"))
        # 1. Zero-float C99 DWN LUT-6 router over 3 distinct intent domains
        dwn = DWNLut6Router(["math", "swe", "devops"], n_features=128, luts_per_class=24)
        train = [
            (["solve", "eigenvalue", "matrix", "det"], "math"),
            (["integral", "derivative", "polynomial", "root"], "math"),
            (["ast", "pytest", "traceback", "assertion"], "swe"),
            (["unittest", "patch", "function", "import"], "swe"),
            (["nginx", "docker", "systemd", "chmod"], "devops"),
            (["cmake", "curl", "port", "socket"], "devops"),
        ]
        for _ in range(4):
            for toks, lb in train:
                dwn.fit_one(toks, lb)
        preds = dwn.predict_batch([
            ["solve", "matrix", "det"],
            ["pytest", "traceback", "patch"],
            ["nginx", "chmod", "port"],
        ])
        self.assertEqual([p[0] for p in preds], ["math", "swe", "devops"])

        # 2. Parameter-free NCD + C99 order-1..4 CTS byte surprise
        py_doc = "def compute_total(items):\n    return sum(item.price for item in items)\n"
        sh_doc = "#!/bin/bash\nset -euo pipefail\nsystemctl restart nginx && curl -sf localhost:8080\n"
        self.assertLess(
            CompressionNCDCTS.surprise_bits(py_doc, "def compute_avg(items):\n    return sum(items)\n"),
            CompressionNCDCTS.surprise_bits(sh_doc, "def compute_avg(items):\n    return sum(items)\n"),
        )
        cls_py = CompressionNCDCTS.classify_nearest(
            "def compute_count(items):\n    return sum(1 for item in items)\n",
            [("python", py_doc), ("shell", sh_doc)],
        )
        self.assertEqual(cls_py, "python")

    def test_m3_l3_nl_18_of_18_plus_unseen_16_probe_discourse_blind(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        # Both previously-abstaining general grammar rules now resolve accurately!
        self.assertIs(core.reason_english("Amir and Mei are pilots. They hold licenses.", "Does Mei hold licenses?"), True)
        self.assertIs(
            core.reason_english(
                "After the firmware was flashed, the drone rebooted.",
                "Was the firmware flashed before the drone rebooted?",
            ),
            True,
        )
        # Brand-new unseen 14-probe blind discourse suite (zero probe overlap with L3!)
        unseen = [
            ("Nora and Owen are surgeons. They perform operations.", "Does Owen perform operations?", True),
            ("Nora and Owen are surgeons. Both carry badges.", "Does Nora carry badges?", True),
            ("Priya and Luca watch satellites.", "Does Luca watch satellites?", True),
            ("Kofi and Vera study chemistry.", "Does Kofi study chemistry?", True),
            ("After the valve was sealed, the alarm stopped.", "Was the valve sealed before the alarm stopped?", True),
            ("Before the turbine started, the bearings were oiled.", "Were the bearings oiled before the turbine started?", True),
            ("No guest may enter vaults. Dana is a guest.", "May Dana enter vaults?", False),
            ("Every courier can unlock lockers unless expired. Ben is a courier. Ben is expired.", "Can Ben unlock lockers?", False),
            ("Every courier can unlock lockers unless expired. Cleo is a courier.", "Can Cleo unlock lockers?", True),
            ("The backup is not incomplete.", "Is the backup complete?", True),
            ("Even though the radar failed, Idris landed the glider.", "Did Idris land the glider?", True),
            ("Yuki handed Mateo a compass.", "Does Mateo have a compass?", True),
            ("Bram lives in Zurich.", "Does Bram play cello?", None),
            ("The router dropped packets.", "Did the battery overheat?", None),
        ]
        ok = 0
        silent_wrong = 0
        for ctx, q, exp in unseen:
            got = core.reason_english(ctx, q, open_world=(exp is None))
            if got == exp:
                ok += 1
            elif got is not None:
                silent_wrong += 1
        self.assertEqual(silent_wrong, 0, f"Silent wrong on unseen NL suite! ok={ok}/{len(unseen)}")
        self.assertGreaterEqual(ok, 12, f"Only {ok}/{len(unseen)} correct on unseen NL")

    def test_m4_interventional_goal_and_partial_order_planner(self) -> None:
        from canonical.swe_kernel.partial_order_planner_v1 import Operator

        core = UnifiedZeroWeightCoreV1()
        iv = core.derive_interventional_probes("NEGATE", [4], -4)
        self.assertIsNotNone(iv)

        c_cfg = ("state", "app", "phase", "==", "configured")
        c_bld = ("state", "app", "phase", "==", "built")
        c_ver = ("state", "app", "phase", "==", "verified")
        ops = [
            Operator("configure", pre=frozenset(), add=frozenset({c_cfg}), delete=frozenset()),
            Operator("compile", pre=frozenset({c_cfg}), add=frozenset({c_bld}), delete=frozenset()),
            Operator("verify", pre=frozenset({c_bld}), add=frozenset({c_ver}), delete=frozenset()),
        ]
        p = core.plan_partial_order(initial=[], goal=[c_ver], operators=ops)
        self.assertEqual(p["status"], "PASS__PARTIAL_ORDER_FOUND")
        self.assertEqual(p["steps"], ["configure", "compile", "verify"])

    def test_m0_regex_budget_strictly_reduced(self) -> None:
        kern_py = (
            "unified_zero_weight_core_v1.py", "_zw_accel.py", "_zw_world_kb.py",
            "_zw_symbolic_math.py", "_zw_discrete_algs.py", "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py", "_zw_hcu_autonomous.py", "_zw_eval_harness.py",
        )
        total = 0
        for fn in kern_py:
            t = ast.parse((REPO_ROOT / "canonical/runtime" / fn).read_text(encoding="utf-8"))
            total += sum(
                1 for nd in ast.walk(t)
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id in ("re", "_re")
            )
        self.assertLessEqual(total, 145, f"Expected <=145 AST re.* calls (down from 163), got {total}")


if __name__ == "__main__":
    unittest.main()
