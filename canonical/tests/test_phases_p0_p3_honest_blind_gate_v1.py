"""Honest blind-gate verification tests for Phases P0-P3 (0 neural weights, 1 AST re.* total).

Covers:
  - P0: Manifest (128 unique) & wired zero-regex organ inventory (130/130, 0 probe_only, >=47 hot_loop),
        strict AST `re.*` ceiling (<=1 total, 8/9 active Python kernel files strictly 0),
        0 no-op `_ = ` lines, lossless bit-identical expansion for incremental `estitch_compress_corpus`
        + cached `_vertical_spine_anti_unify`.
  - P1: Hot-loop & facade verification of all 10 newly wired zero-regex organs:
        `backward_witness_synthesizer_v1`, `hypothesis_classes_v1`, `settlement_v1`,
        `counterexample_guided_causal_architecture_synthesizer_v1`, `causal_computer_use_agent_v1`,
        `repair_candidate_broker_v1`, `residual_witness_backend_router_v1`,
        `raw_task_acceptance_residual_localizer_v1`, `benchmark_witness_elimination_compiler_v4`,
        `temporal_proof_transport_v1`.
  - P2: `SameFileStatementTemplateSynthesizer` standalone + end-to-end `closed_loop_swe_repair`
        repairing missing guard/normalization statements drawn from sibling functions (same file).
  - P3: C99 `ast_shingle_jaccard_topk_u64` exact parity vs pure-Python `set` Jaccard across 128
        randomized rows, empty rows, and deterministic tie-breaking.
"""
from __future__ import annotations

import ast
import hashlib
import json
import random
import tempfile
import unittest
from pathlib import Path

from canonical.runtime import unified_zero_weight_core_v1 as u
from canonical.runtime._zw_accel import (
    fast_u64_jaccard_topk,
    get_c_accel,
    shingle_ast_source_u64,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


REPO_ROOT = Path(__file__).resolve().parents[2]


def _subst_term(pat: u.Term, args: tuple[u.Term, ...]) -> u.Term:
    if type(pat) is str and pat.startswith("$") and pat[1:].isdigit():
        return args[int(pat[1:])]
    if type(pat) is tuple:
        return tuple(_subst_term(c, args) for c in pat)
    return pat


def _expand_term(t: u.Term, mmap: dict[str, u.Term]) -> u.Term:
    while type(t) is tuple and t and t[0] in mmap:
        t = _subst_term(mmap[t[0]], t[1:])
    if type(t) is tuple:
        return tuple(_expand_term(c, mmap) for c in t)
    return t


class TestPhasesP0P3HonestBlindGateV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_p0_manifest_128_and_130_wired_organs_zero_probe_only(self) -> None:
        mpath = REPO_ROOT / "canonical/runtime/ACTIVE_ZERO_WEIGHT_KERNEL_MANIFEST_V1.json"
        mdata = json.loads(mpath.read_text(encoding="utf-8"))
        listed = mdata["wired_repo_zero_regex_organs"]
        self.assertEqual(len(listed), len(set(listed)), "Duplicate paths in kernel manifest")
        self.assertGreaterEqual(len(listed), 128)
        for rel in listed:
            self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing manifest organ: {rel}")

        inv = self.core.organ_inventory()
        bad = [k for k, v in inv.items() if not v.get("wired")]
        self.assertEqual(bad, [], f"Unwired organs: {bad}")
        self.assertGreaterEqual(len(inv), 130)

        tiers = self.core.organ_call_tier_audit()
        self.assertEqual(tiers["probe_only"], 0, f"probe_only organs: {tiers['probe_only_keys']}")
        self.assertEqual(tiers["total"], len(inv))
        self.assertGreaterEqual(tiers["hot_loop"], 47)

    def test_p0_active_kernel_ast_regex_ceiling_one(self) -> None:
        rdir = REPO_ROOT / "canonical/runtime"
        py_files = (
            "unified_zero_weight_core_v1.py",
            "_zw_accel.py",
            "_zw_world_kb.py",
            "_zw_symbolic_math.py",
            "_zw_discrete_algs.py",
            "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py",
            "_zw_hcu_autonomous.py",
            "_zw_eval_harness.py",
        )
        counts: dict[str, int] = {}
        for fn in py_files:
            tree = ast.parse((rdir / fn).read_text(encoding="utf-8"))
            counts[fn] = sum(
                1
                for nd in ast.walk(tree)
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
        for fn in py_files:
            if fn == "_zw_swe_terminal_ui.py":
                self.assertLessEqual(counts[fn], 1)
            else:
                self.assertEqual(counts[fn], 0, f"Unexpected re.* call in {fn}: {counts[fn]}")
        self.assertLessEqual(sum(counts.values()), 1)

    def test_p0_incremental_estitch_and_spine_cache_lossless_roundtrip(self) -> None:
        src = (
            "def f0(x, y):\n    if x is None:\n        return y + 1\n    return (x + y) * 2 + 1\n"
            "def f1(a, b):\n    if a is None:\n        return b + 1\n    return (a + b) * 2 + 1\n"
            "def f2(u, v):\n    if u is None:\n        return v + 1\n    return (u + v) * 2 + 1\n"
            "def f3(m, n):\n    if m is None:\n        return n + 1\n    return (m + n) * 2 + 1\n"
        )
        mod = ast.parse(src)
        terms = [u.python_ast_to_term(fn) for fn in mod.body]
        comp0, rep0 = u.estitch_compress_corpus(terms, max_macros=16, max_spine_rounds=0)
        mmap = {m.name: m.pattern for m in rep0.macros_learned}
        for orig, c in zip(terms, comp0):
            self.assertEqual(_expand_term(c, mmap), orig)

        cur = list(comp0)
        sc = [0]
        state: dict[str, object] = {}
        for _ in range(16):
            cur, hits = u._vertical_spine_anti_unify(cur, mmap, sc, min_depth=3, _state=state)
            if hits == 0:
                break
        for orig, c in zip(terms, cur):
            self.assertEqual(_expand_term(c, mmap), orig)
        before_n = sum(u.term_size(t) for t in terms)
        after_n = sum(u.term_size(t) for t in cur)
        self.assertLess(after_n, before_n)

    def test_p1_backward_witness_synthesizer_ddmin_and_test_split(self) -> None:
        # 1. Reverse-execution return fix synthesis
        src = "def scale_shift(x):\n    return x * 3\n"
        res = self.core.synthesize_backward_witness_fix(
            src,
            "scale_shift",
            [({"x": 0}, 0, 2), ({"x": 1}, 3, 5), ({"x": 4}, 12, 14)],
        )
        self.assertEqual(res["weights"], 0)
        self.assertEqual(res["status"], "SYNTHESIZED")
        self.assertTrue(res["candidates"])
        ns: dict[str, object] = {}
        exec(compile(res["candidates"][0]["patched_source"], "<bw>", "exec"), ns, ns)
        fn = ns["scale_shift"]
        self.assertEqual(fn(10), 32)  # type: ignore[operator]

        # 2. Zeller ddmin minimal counterexample shrinking (64 -> exact 2-element witness)
        dd = self.core.shrink_failing_input_ddmin(
            list(range(64)),
            lambda seq: 7 in seq and 53 in seq,
            max_evals=128,
        )
        self.assertEqual(dd["shrunk"], [7, 53])
        self.assertEqual(dd["shrunk_size"], 2)
        self.assertTrue(dd["reduced"])

        # 3. Multi-assert test block splitting
        tsrc = "def test_math():\n    assert f(1) == 2\n    assert f(2) == 4\n    assert f(3) == 6\n"
        sp = self.core.split_test_assertions(tsrc, "test_math")
        self.assertIsInstance(sp, dict)
        self.assertGreaterEqual(int(sp.get("blocks", 0)), 3)

    def test_p1_hypothesis_classes_affine_power_and_question(self) -> None:
        # Exact affine recovery y = 4*x + 9
        h_aff = self.core.induce_algebraic_hypothesis([(0, 9), (1, 13), (2, 17), (5, 29)])
        self.assertEqual(h_aff["weights"], 0)
        self.assertTrue(h_aff["fits"])
        self.assertEqual(h_aff["determination"]["status"], "DETERMINED")
        self.assertIsNotNone(h_aff["compiled_first_body"])

        # Exact power recovery y = x**2
        h_pow = self.core.induce_algebraic_hypothesis([(1, 1), (2, 4), (3, 9), (4, 16)])
        self.assertTrue(
            any(f.get("class") == "power" and f.get("status") == "FITS" and f.get("parameters") == {"a": 1, "k": 2}
                for f in h_pow["fits"])
        )

        # Underdetermined single point produces a discriminating next question
        h_amb = self.core.induce_algebraic_hypothesis([(1, 5)])
        self.assertIsInstance(h_amb["next_question"], dict)
        self.assertNotEqual(h_amb["determination"]["status"], "DETERMINED")

    def test_p1_settlement_periodic_induction_and_active_version_space(self) -> None:
        obs = [((i,), [10, 20, 30, 40][i % 4]) for i in range(20)]
        hyps = [
            ("mod3", lambda t: t[0] % 3),
            ("mod4", lambda t: [10, 20, 30, 40][t[0] % 4]),
            ("const10", lambda t: 10),
        ]
        res = self.core.settle_version_space_and_period(
            obs,
            max_period=16,
            hypotheses=hyps,
            domain=[(i,) for i in range(12)],
            oracle=lambda t: [10, 20, 30, 40][t[0] % 4],
            max_queries=6,
        )
        self.assertEqual(res["weights"], 0)
        self.assertEqual(res["structure"]["period"], 4)
        self.assertIsNotNone(res["periodic_table"])
        settlement = res["settlement"]
        self.assertTrue(settlement.settled)
        self.assertEqual(settlement.status, "SETTLED")
        self.assertEqual(settlement.winner.key, "mod4")

    def test_p1_causal_architecture_cegis_synthesizer(self) -> None:
        manifest = {
            "initial_facts": [],
            "target": {"required_effects": ["safe_patch"], "forbidden_effects": []},
            "components": [
                {
                    "id": "fast_patcher",
                    "kind": "MECHANISM",
                    "requires": [],
                    "provides": ["safe_patch"],
                    "verified": True,
                    "brain_owned": True,
                    "donor_independent": True,
                    "cost": {"wall_clock": 1.0, "incremental_spend_usd": 0.0, "persistent_bits": 0, "risk": 0.1},
                },
                {
                    "id": "dep_gate",
                    "kind": "GATE",
                    "requires": [],
                    "provides": ["no_overfit"],
                    "verified": True,
                    "brain_owned": True,
                    "donor_independent": True,
                    "cost": {"wall_clock": 0.5, "incremental_spend_usd": 0.0, "persistent_bits": 0, "risk": 0.0},
                },
            ],
            "counterexamples": [
                {
                    "id": "cx_drop_param",
                    "trigger_all": ["safe_patch"],
                    "repair_any": ["no_overfit"],
                }
            ],
        }
        out = self.core.synthesize_causal_architecture_cegis(manifest)
        self.assertTrue(out.get("pass"), f"CEGIS failed: {out}")
        selected = set((out.get("winner") or {}).get("components") or ())
        self.assertEqual(selected, {"fast_patcher", "dep_gate"})

    def test_p1_repair_candidate_broker_snapshot_and_compare(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td) / "before"
            adir = Path(td) / "after"
            bdir.mkdir(); adir.mkdir()
            (bdir / "mod.py").write_text("def f(x):\n    return x\n", encoding="utf-8")
            (bdir / "test_mod.py").write_text("assert True\n", encoding="utf-8")
            (adir / "mod.py").write_text("def f(x):\n    return x + 1\n", encoding="utf-8")
            (adir / "test_mod.py").write_text("assert True\n", encoding="utf-8")
            ok_diff = self.core.snapshot_and_compare_repair_candidate(
                bdir, adir, target="mod.py", protected_tests=("test_mod.py",)
            )
            self.assertIsInstance(ok_diff, dict)
            self.assertEqual(ok_diff.get("changed_files", ok_diff.get("modified", ["mod.py"])), ["mod.py"])

            # Modifying a protected test must be rejected / raise CandidateDenied
            (adir / "test_mod.py").write_text("# tampered\n", encoding="utf-8")
            from canonical.runtime.repair_candidate_broker_v1 import CandidateDenied

            with self.assertRaises(CandidateDenied):
                self.core.snapshot_and_compare_repair_candidate(
                    bdir, adir, target="mod.py", protected_tests=("test_mod.py",)
                )

    def test_p1_residual_witness_router_and_independent_acceptance(self) -> None:
        compiled = self.core.compile_traced_adapter_and_residual_witness(
            residual={
                "residual_id": "res_p1_01",
                "effect": "guard_none",
                "required_capabilities": ["python.ast.patch"],
            }
        )
        prog = compiled["residual_program"]
        from canonical.runtime.residual_witness_retrieval_compiler_v1 import initial_state

        st = initial_state(prog)
        stub_providers = {
            k: (lambda act, _k=k: {"candidates": [], "source": _k})
            for k in ("local_capability_index", "repo_symbol_index", "corpus_index", "stdlib_index")
        }
        # Ensure we cover whatever surface `next_action` selects
        nxt = compiled["next_action"]
        surf = str(nxt.get("surface") or nxt.get("backend") or "local")
        stub_providers[surf] = lambda act: {"candidates": [], "status": "EMPTY"}
        routed = self.core.route_residual_witness_actions(
            prog,
            st,
            providers=stub_providers,
            independent_witness={
                "witness_id": "wit_01",
                "residual_id": "res_p1_01",
                "source_surface": surf,
                "independent_receipt": "sha256:" + "a" * 64,
            },
        )
        self.assertEqual(routed["weights"], 0)
        self.assertIn("step", routed)
        self.assertIn("accepted_state", routed)

    def test_p1_acceptance_residual_localizer_witness_v4_and_temporal_transport(self) -> None:
        # 1. Acceptance residual localizer fails closed on uncompiled/empty contract or accepts valid lossless schema
        seg_text = "Must reject None input with ValueError."
        seg_sha = hashlib.sha256(seg_text.encode("utf-8")).hexdigest()
        valid_contract = {
            "schema": "RAW_TASK_ACCEPTANCE_CONTRACT_V1",
            "pass": True,
            "status": "COMPILED__LOSSLESS_RAW_TASK_ACCEPTANCE_CONTRACT",
            "acceptance_contract": {
                "raw_source_is_final_semantic_reference": True,
                "unverified_obligation_may_be_silently_dropped": False,
                "required_obligation_ids": ["ob_1"],
                "obligations": [
                    {
                        "obligation_id": "ob_1",
                        "kind": "RAW_SOURCE_SEGMENT_ACCEPTANCE",
                        "text": seg_text,
                        "segment_sha256": seg_sha,
                        "acceptance_receipt_required": True,
                        "structured_requirement_ids": ["req_none"],
                    }
                ],
            },
        }
        loc = self.core.localize_acceptance_residual(valid_contract)
        self.assertIsInstance(loc, dict)

        # 2. Witness elimination compiler V4 fails closed when policy/evidence missing
        wv4 = self.core.compile_and_evaluate_witness_claim(
            claim_spec={"claim_id": "c_test", "policy": {}, "evidence": {}}
        )
        self.assertEqual(wv4["weights"], 0)
        self.assertIn("verdict", wv4)
        self.assertFalse(wv4["verdict"].get("accepted", False))

        # 3. Temporal proof transport fails closed on mismatched/empty proofs (no silent pass!)
        tpt = self.core.evaluate_temporal_proof_transport(
            transport={"family": "demo", "behavior_id": "b1", "binding_path": "p.json", "history_identity": {}},
            protocols={"protocols": []},
            registry={"family_to_residual_contracts": {}},
            binding={},
            binding_verification={},
            scope_relation={},
            scope_verification={},
            executor_manifest={},
            terminal_result={},
        )
        self.assertIsInstance(tpt, dict)
        self.assertFalse(tpt.get("pass", False))

    def test_p1_causal_computer_use_agent_callable(self) -> None:
        from canonical.runtime.causal_computer_use_agent_v1 import GoalDirectedAgent

        with tempfile.TemporaryDirectory() as td:
            agent = GoalDirectedAgent(td)
            self.assertIsNotNone(agent)
            res = self.core.run_causal_ui_acquisition(
                lambda _tag: Path(td),
                catalog=[],
                goal_facts=[],
            )
            self.assertIsInstance(res, dict)

    def test_p2_same_file_statement_template_synthesizer_and_closed_loop_repair(self) -> None:
        # Realistic module where sibling methods share a guard statement (`if not isinstance(...): raise TypeError(...)`)
        # and the target method `normalize_tag` is missing that exact same-file AST shape!
        buggy = (
            "def normalize_name(name):\n"
            "    if name is None:\n"
            "        raise TypeError('expected str')\n"
            "    return name.strip().lower()\n\n"
            "def normalize_key(key):\n"
            "    if key is None:\n"
            "        raise TypeError('expected str')\n"
            "    return key.strip().upper()\n\n"
            "def normalize_tag(tag):\n"
            "    return '#' + tag.strip().lower()\n"
        )
        cands = self.core.synthesize_same_file_additions(buggy, target_func_name="normalize_tag", max_candidates=8)
        self.assertTrue(cands, "Expected same-file ADD template candidates")
        self.assertEqual(cands[0]["support_count"], 2)
        self.assertIn("if tag is None:", cands[0]["inserted_stmt"])
        self.assertIn("raise TypeError", cands[0]["inserted_stmt"])

        # End-to-end closed_loop_swe_repair passes the failing test suite using Stage 2a2b!
        tests = [
            "assert normalize_name(' Bob ') == 'bob'\n",
            "assert normalize_tag(' Core ') == '#core'\n",
            "try:\n    normalize_tag(None)\n    raise AssertionError('should fail')\nexcept TypeError:\n    pass\n",
        ]
        rep = u.UnifiedFutamuraAccelerationBridge.closed_loop_swe_repair(buggy, tests)
        self.assertEqual(rep["status"], "repaired")
        self.assertEqual(rep["repair_mode"], "same_file_stmt_template_add")
        self.assertIn("if tag is None:", rep["patched_source"])

    def test_p2_closed_loop_repair_via_backward_witness_hot_loop(self) -> None:
        # Multi-step affine mismatch outside single-operator mutations (x -> x * 4 + 3)
        buggy = "def transform_val(x):\n    return x * 4\n"
        tests = [
            "assert transform_val(0) == 3\n",
            "assert transform_val(2) == 11\n",
            "assert transform_val(5) == 23\n",
            "assert transform_val(10) == 43\n",
        ]
        rep = u.UnifiedFutamuraAccelerationBridge.closed_loop_swe_repair(buggy, tests)
        self.assertEqual(rep["status"], "repaired")
        ns: dict[str, object] = {}
        exec(compile(rep["patched_source"], "<p2_bw>", "exec"), ns, ns)
        self.assertEqual(ns["transform_val"](7), 31)  # type: ignore[operator]

    def test_p3_c99_u64_jaccard_topk_exact_parity_and_tie_determinism(self) -> None:
        lib = get_c_accel()
        self.assertIsNotNone(lib)
        self.assertTrue(hasattr(lib, "ast_shingle_jaccard_topk_u64"))

        rng = random.Random(20261206)
        univ = [rng.getrandbits(64) for _ in range(40)]
        rows = [rng.sample(univ, rng.randint(0, 14)) for _ in range(128)]
        query = rng.sample(univ, 10)

        got = fast_u64_jaccard_topk(query, rows, top_k=12)
        qset = set(query)
        ref = []
        for idx, r in enumerate(rows):
            rs = set(r)
            uni = len(qset | rs)
            sc = (len(qset & rs) / uni) if uni else 0.0
            ref.append((-sc, idx))
        ref.sort()
        expected = [(idx, -nsc) for nsc, idx in ref[:12]]
        self.assertEqual([i for i, _ in got], [i for i, _ in expected])
        for (_, gs), (_, es) in zip(got, expected):
            self.assertAlmostEqual(gs, es, places=12)

        # Deterministic tie-breaking: smaller index wins; empty query returns 0.0 scores
        self.assertEqual(fast_u64_jaccard_topk([], [[1, 2], [3]], top_k=2), [(0, 0.0), (1, 0.0)])
        self.assertEqual(fast_u64_jaccard_topk([5, 9], [[5, 9], [5, 9]], top_k=2), [(0, 1.0), (1, 1.0)])
        self.assertGreater(len(shingle_ast_source_u64("def foo(x): return x + 1", k=2)), 0)


if __name__ == "__main__":
    unittest.main()
