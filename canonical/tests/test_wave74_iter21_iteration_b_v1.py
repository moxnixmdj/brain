from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "canonical" / "runtime") not in sys.path:
    sys.path.insert(0, str(ROOT / "canonical" / "runtime"))


class Wave74IterationBTests(unittest.TestCase):
    def test_01_bare_c_bounds_guard_repair_via_front_door(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        res = solve({
            "kind": "repair",
            "goal": "Fix out of bounds and null pointer dereference in bounds.c",
            "files": {
                "bounds.c": "#include <assert.h>\nint get_at(const int *a, int n, int i) { return a[i]; }\n",
                "test_bounds.c": (
                    "#include <assert.h>\n"
                    "int get_at(const int *a, int n, int i);\n"
                    "int main(void) {\n"
                    "  int a[3] = {10, 20, 30};\n"
                    "  assert(get_at(a, 3, 1) == 20);\n"
                    "  assert(get_at(a, 3, -1) == -1);\n"
                    "  assert(get_at(a, 3, 3) == -1);\n"
                    "  assert(get_at(0, 3, 0) == -1);\n"
                    "  return 0;\n"
                    "}\n"
                ),
            },
        })
        self.assertTrue(res.get("pass"), res)
        self.assertEqual(res.get("weights"), 0)
        repairs = (res.get("result") or {}).get("repairs") or []
        self.assertTrue(any(r.get("kind") == "c_bounds_guard_synthesis" for r in repairs), repairs)

    def test_02_polyglot_js_groupby_via_front_door(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        res = solve({
            "kind": "synthesize",
            "goal": "Synthesize JS groupBy(arr, fn)",
            "lang": "javascript",
            "examples": [(([1.2, 2.1, 2.4], "Math.floor"), {"1": [1.2], "2": [2.1, 2.4]})],
        })
        self.assertTrue(res.get("pass"), res)
        code = (res.get("result") or {}).get("code") or ""
        self.assertIn("groupBy", code)

    def test_03_stateful_aux_minstack_repair_via_front_door(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        res = solve({
            "kind": "repair",
            "goal": "Implement getMin in O(1) on MinStack",
            "files": {
                "minstack.py": (
                    "class MinStack:\n"
                    "    def __init__(self):\n"
                    "        self.s = []\n"
                    "    def push(self, x):\n"
                    "        self.s.append(x)\n"
                    "    def pop(self):\n"
                    "        return self.s.pop()\n"
                    "    def getMin(self):\n"
                    "        return 0\n"
                ),
                "test_ms.py": (
                    "from minstack import MinStack\n"
                    "m = MinStack()\n"
                    "m.push(-2); m.push(0); m.push(-3)\n"
                    "assert m.getMin() == -3\n"
                    "m.pop()\n"
                    "assert m.getMin() == -2\n"
                ),
            },
        })
        self.assertTrue(res.get("pass"), res)
        repairs = (res.get("result") or {}).get("repairs") or []
        self.assertTrue(any(r.get("kind") == "stateful_aux_min_invariant" for r in repairs), repairs)

    def test_04_semantic_prior_futamura_compile_away(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        class _BlindPrior:
            def __init__(self) -> None:
                self.calls = 0

            def propose(self, task_key: str, idx: int) -> str | None:
                self.calls += 1
                if idx == 0 and "vigenere_shift3" in task_key.lower():
                    return (
                        "def vigenere_shift3(s):\n"
                        "    return ''.join(chr((ord(c)-97+3)%26+97) if 'a'<=c<='z' else c for c in s)\n"
                    )
                return None

        prior = _BlindPrior()
        core = UnifiedZeroWeightCoreV1(semantic_prior=prior)
        goal = "Synthesize vigenere_shift3(s) shifting lowercase ascii by 3"
        r1 = core.synthesize_general_spec(goal, examples=[(("abc",), "def"), (("xyz",), "abc")])
        self.assertTrue(r1 and r1.get("verified"), r1)
        self.assertTrue(r1.get("futamura_prior_compiled"), r1)
        self.assertGreaterEqual(prior.calls, 1)

        # Detach prior completely: Tier-0 memory must recall & verify at weights=0
        core.proposer = None
        core.semantic_prior = None
        r2 = core.synthesize_general_spec(goal, examples=[(("abc",), "def"), (("hello",), "khoor")])
        self.assertTrue(r2 and r2.get("verified"), r2)
        self.assertTrue(r2.get("from_memory"), r2)

    def test_05_opine_zw_bayesian_ontology_entropy_probe(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        g_before = [[1, 1, 1, 1], [1, 2, 3, 1], [1, 1, 1, 1]]
        g_blocked = [[1, 1, 1, 1], [1, 2, 3, 1], [1, 1, 1, 1]]
        g_moved = [[1, 1, 1, 1], [1, 0, 2, 1], [1, 1, 1, 1]]
        res = core.solve_universal({
            "kind": "arc3",
            "goal": "Move agent (2) onto target (4).",
            "grid": g_before,
            "transitions": [
                {"before": g_before, "action": "RIGHT", "after": g_blocked},
                {"before": g_before, "action": "RIGHT", "after": g_moved},
            ],
        })
        self.assertAlmostEqual(float(res.get("ontology_entropy") or 0.0), 1.0, places=4)
        self.assertEqual(res.get("opine_epistemic_probe"), "RIGHT")
        self.assertTrue(res.get("lifted_mil_rules"), res)

    def test_10_nary_estitch_and_jit_knowledge_compiler(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        srcs = [
            f"def fn_{i}(x, y):\n    return (x + y) * 2 + {i}\n"
            for i in range(6)
        ]
        comp = core.compress_corpus_nary_estitch(srcs)
        self.assertTrue(comp.get("compressed"), comp)
        self.assertGreater(comp.get("macros_count", 0), 0, comp)
        self.assertGreater(comp.get("compression_ratio", 1.0), 1.0, comp)

        jk1 = core.compile_and_query_jit_knowledge(
            [
                "Previously Elena lived in Rome, now she lives in Kyoto.",
                "Kenji is taller than Elena.",
            ],
            "Where does Elena live now?",
        )
        self.assertTrue(jk1.get("solved"), jk1)
        self.assertEqual(jk1.get("answer"), "kyoto")

        jk2 = core.compile_and_query_jit_knowledge([], "solve 2x + 3y = 12, x - y = 1")
        self.assertTrue(jk2.get("solved"), jk2)
        self.assertEqual(jk2.get("answer"), [{"x": 3, "y": 2}])

    def test_11_continual_arc_stream_and_scale_invariant_lifted_mil(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        # Episode 1 learns a depth-2 macro and exports it for Episode 2
        s1 = ArcGestaltEStitchSolver()
        g_in = [[0, 1, 0, 0], [0, 0, 2, 2], [0, 0, 2, 2]]
        g_out = [[2, 2], [2, 2]]
        r1 = s1.solve_task([{"input": g_in, "output": g_out}], [{"input": [[5, 0, 0], [0, 6, 6], [0, 6, 6]]}])
        self.assertTrue(r1.get("solved_train"), r1)
        s1._record_macro(("keep_largest_obj", "crop_nonbg"))
        lib = s1.export_macro_library()
        s2 = ArcGestaltEStitchSolver()
        self.assertGreaterEqual(s2.import_macro_library(lib), 1)
        r2 = s2.solve_task(
            [{"input": [[0, 1, 0, 0], [0, 0, 3, 3], [0, 0, 3, 3]], "output": [[3, 3], [3, 3]]}],
            [{"input": [[9, 0, 0], [0, 4, 4], [0, 4, 4]]}],
        )
        self.assertTrue(r2.get("solved_train"), r2)
        self.assertEqual(r2.get("predictions"), [[[4, 4], [4, 4]]])
        self.assertGreaterEqual(len(s2.export_macro_library()), 1)

        # Lifted MIL learned on 3x4 predicts zero-shot on unseen 8x8 grid
        core = UnifiedZeroWeightCoreV1()
        g_s = [[1, 1, 1, 1], [1, 2, 0, 1], [1, 1, 1, 1]]
        g_m = [[1, 1, 1, 1], [1, 0, 2, 1], [1, 1, 1, 1]]
        r_mil = core.solve_universal({
            "kind": "arc3",
            "goal": "Move agent (2) onto target (4).",
            "grid": g_s,
            "transitions": [{"before": g_s, "action": "RIGHT", "after": g_m}],
        })
        big_grid = [[0] * 8 for _ in range(8)]
        big_grid[4][3] = 2
        pred = core.predict_arc3_next_grid(big_grid, "RIGHT", r_mil["lifted_mil_rules"])
        self.assertEqual(pred["outcome"], "step")
        self.assertEqual(pred["grid"][4][4], 2)

    def test_12_blue_pencil_decorator_edit_and_front_door_find_def(self) -> None:
        from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import BluePencilEditLearner
        from canonical.runtime.live_brain_route_admission_v1 import solve

        bp = BluePencilEditLearner()
        lr = bp.learn_edit_script([
            ("@click.confirmation_option(help='Drop db?')", "@click.confirmation_option(prompt='Drop db?')"),
            ("@click.confirmation_option(help='Reset?')", "@click.confirmation_option(prompt='Reset?')"),
        ])
        self.assertTrue(lr.get("learned"), lr)

        fd = solve({"task_id": "FD_1", "goal": "Where is the function UnifiedZeroWeightCoreV1 defined?"})
        self.assertTrue(fd.get("pass"), fd)
        self.assertTrue(any("unified_zero_weight_core_v1" in d.get("file", "") for d in fd.get("definitions", [])), fd)

    def test_13_split_brain_cas_and_bare_c_unified_repair(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        for q in ("solve 2*x + 3*y = 12, x - y = 1", "2x + 3y = 12, x - y = 1"):
            rk = core.solve_universal({"kind": "knowledge", "query": q})
            self.assertEqual(rk.get("status"), "answered", rk)
            self.assertEqual(rk.get("answer"), [{"x": 3, "y": 2}], rk)

        rep = core.solve_repo_unified(
            {
                "bounds.c": "int get_at(int *a, int n, int i){ return a[i]; }\n",
                "test_bounds.c": (
                    "#include <assert.h>\n"
                    "int get_at(int *a, int n, int i);\n"
                    "int main(){ int x[2]={10,20}; assert(get_at(x,2,5)==0); assert(get_at(x,2,1)==20); return 0; }\n"
                ),
            },
            "fix out-of-bounds read",
        )
        self.assertTrue(rep.get("repaired"), rep)

    def test_14_federated_engine_schemas_and_iter_e_organs(self) -> None:
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        r_per = run_federated_engine("TB_SCIENCE_PERIODIC_KERNEL", [1.0, 0.0, -1.0, 0.0, 1.0, 0.0, -1.0, 0.0])
        self.assertTrue(r_per.get("pass"), r_per)
        r_poly_fail = run_federated_engine("EXACT_RATIONAL_POLYTOPE_SOLVER", {"obs": [{"x": 1, "y": 3}, {"x": 2, "y": 5}]})
        self.assertFalse(r_poly_fail.get("pass"), r_poly_fail)
        r_poly = run_federated_engine(
            "EXACT_RATIONAL_POLYTOPE_SOLVER",
            {
                "obs": [{"x": 1, "y": 3}, {"x": 2, "y": 5}],
                "feature_semantics_bound": True,
                "observation_intervals_sound": True,
            },
        )
        self.assertTrue(r_poly.get("pass"), r_poly)
        r_cad = run_federated_engine("CAD_PARTSPEC_GENERATOR", {"spec": {"width": 12, "depth": 8, "height": 4}})
        self.assertTrue(r_cad.get("pass"), r_cad)
        self.assertIn("box(12.0, 8.0, 4.0)", r_cad.get("cadquery_code", ""))

        core = UnifiedZeroWeightCoreV1()
        for nm in (
            "one_demonstration_identifies_v1",
            "epistemic_computer_agent_v1",
            "observable_policy_cover_executor_v1",
            "h100_zero_learned_mechanism_synthesizer_v1",
            "enforce_goal_hierarchy",
        ):
            ro = core.run_hidden_iter_e_organ(nm, {})
            self.assertTrue(ro.get("ok"), ro)

    def test_15_arc_relational_container_hdc_and_memrl(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        solver = ArcGestaltEStitchSolver()
        g_in1 = [
            [2, 2, 2, 2, 2],
            [2, 0, 0, 0, 2],
            [2, 0, 5, 0, 2],
            [2, 0, 0, 0, 2],
            [2, 2, 2, 2, 2],
        ]
        g_out1 = [
            [2, 2, 2, 2, 2],
            [2, 0, 0, 0, 2],
            [2, 0, 2, 0, 2],
            [2, 0, 0, 0, 2],
            [2, 2, 2, 2, 2],
        ]
        g_in2 = [
            [4, 4, 4, 4, 4],
            [4, 0, 0, 0, 4],
            [4, 0, 5, 0, 4],
            [4, 0, 0, 0, 4],
            [4, 4, 4, 4, 4],
        ]
        g_out2 = [
            [4, 4, 4, 4, 4],
            [4, 0, 0, 0, 4],
            [4, 0, 4, 0, 4],
            [4, 0, 0, 0, 4],
            [4, 4, 4, 4, 4],
        ]
        res = solver.solve_task(
            [{"input": g_in1, "output": g_out1}, {"input": g_in2, "output": g_out2}],
            [{"input": [
                [3, 3, 3, 3, 3],
                [3, 0, 0, 0, 3],
                [3, 0, 7, 0, 3],
                [3, 0, 0, 0, 3],
                [3, 3, 3, 3, 3],
            ]}],
        )
        self.assertTrue(res.get("solved_train"), res)
        self.assertEqual(res["predictions"][0][2][2], 3)

        core = UnifiedZeroWeightCoreV1()
        v1 = core.hdc_encode_bipolar(["ast", "repair", "bounds", "guard"])
        v2 = core.hdc_encode_bipolar(["ast", "repair", "bounds", "check"])
        v3 = core.hdc_encode_bipolar(["guitar", "symphony", "piano", "concert"])
        self.assertGreater(core.hdc_bipolar_similarity(v1, v2), core.hdc_bipolar_similarity(v1, v3))

        core.memrl_update_and_rank("fix_c_bounds", ["skill_a", "skill_b"], reward=1.0, chosen_skill="skill_b")
        rk = core.memrl_update_and_rank("fix_c_bounds", ["skill_a", "skill_b"])
        self.assertEqual(rk["ranked"][0]["skill"], "skill_b")

        sibs = core.find_evolutionary_siblings(
            {"a.py": "def f(x):\n    y = abs(x)\n    return y\ndef g(z):\n    w = abs(z)\n    return w\n"},
            "y = abs(x)",
        )
        self.assertEqual(len(sibs), 2)

    def test_16_compdsl_fold_repaint_dbsp_ledger_and_iter_f_organs(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        solver = ArcGestaltEStitchSolver()
        # Repaint only the smallest object to match the largest object's color (Global Infer -> Local Render)
        t1_in = [[2, 2, 0, 0, 0], [2, 2, 0, 5, 0], [0, 0, 0, 0, 0], [0, 7, 7, 0, 0], [0, 0, 0, 0, 0]]
        t1_out = [[2, 2, 0, 0, 0], [2, 2, 0, 2, 0], [0, 0, 0, 0, 0], [0, 7, 7, 0, 0], [0, 0, 0, 0, 0]]
        t2_in = [[4, 4, 0, 0, 0], [4, 4, 0, 9, 9], [0, 0, 0, 0, 0], [0, 5, 0, 0, 0], [0, 0, 0, 0, 0]]
        t2_out = [[4, 4, 0, 0, 0], [4, 4, 0, 9, 9], [0, 0, 0, 0, 0], [0, 4, 0, 0, 0], [0, 0, 0, 0, 0]]
        te_in = [[6, 6, 0, 0, 0], [6, 6, 0, 3, 3], [0, 0, 0, 0, 0], [0, 1, 0, 0, 0], [0, 0, 0, 0, 0]]
        res = solver.solve_task([{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}], [{"input": te_in}])
        self.assertTrue(res.get("solved_train"), res)
        self.assertEqual(res["predictions"][0][3][1], 6, res)

        core = UnifiedZeroWeightCoreV1()
        ledger = core.new_dbsp_constraint_ledger()
        ledger["upsert"]("budget_cap", 500, step=1)
        ledger["upsert"]("recipient", "ops@co.test", step=10)
        ledger["upsert"]("budget_cap", 450, step=240)
        ledger["retract"]("recipient", step=250)
        act = ledger["active"]()
        self.assertEqual(act, {"budget_cap": 450})

        for nm in (
            "adaptive_terminal_closure_controller_v1",
            "general_adequate_decision_fixed_point_v2",
            "proof_carrying_counterfactual_union_v1",
            "capability_discovery",
        ):
            ro = core.run_hidden_iter_e_organ(nm, {})
            self.assertTrue(ro.get("ok"), ro)

        rc = run_federated_engine("CAUSAL_GOAL_COMPUTER_AGENT", {})
        self.assertTrue(rc.get("pass"), rc)
        rf = run_federated_engine("CANONICAL_FRAME_TRANSITION", {})
        self.assertTrue(rf.get("pass"), rf)

    def test_17_compdsl_object_crop_iter_g_organs_and_federation_schemas(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        solver = ArcGestaltEStitchSolver()
        # Extract unique largest object across variable grid sizes (CompDSL Global Infer -> Local Extract)
        t1_in = [[0, 0, 0, 0, 0], [0, 3, 3, 0, 0], [0, 3, 3, 0, 8], [0, 0, 0, 0, 0]]
        t1_out = [[3, 3], [3, 3]]
        t2_in = [[0, 7, 0, 0, 0, 0], [0, 0, 0, 4, 4, 4], [0, 0, 0, 4, 0, 4], [0, 0, 0, 4, 4, 4]]
        t2_out = [[4, 4, 4], [4, 0, 4], [4, 4, 4]]
        te_in = [[9, 0, 0, 0, 0], [0, 0, 5, 5, 0], [0, 0, 5, 5, 0], [0, 0, 5, 5, 0]]
        res = solver.solve_task([{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}], [{"input": te_in}])
        self.assertTrue(res.get("solved_train"), res)
        self.assertEqual(res["predictions"][0], [[5, 5], [5, 5], [5, 5]], res)

        core = UnifiedZeroWeightCoreV1()
        for nm in (
            "python_symbol_resolve",
            "capability_parallel_frontier_v1",
            "opus_checkpoint_claim_aggregator_v1",
            "the_witness_carries_the_distance_v1",
        ):
            ro = core.run_hidden_iter_e_organ(nm, {})
            self.assertTrue(ro.get("ok"), ro)

        for mode in (
            "PREMISE_MINIMAL_SENSE",
            "LEAPFROG_W38_SAFE_ACTION_WORLD_MODEL",
            "VERIFICATION_FIRST_MEMORY_BUS",
            "LEAPFROG_W38_NON_MALLEABLE_MEMORY_OS",
            "SAME_IDENTITY_SUPERVISOR",
            "CAPABILITY_FIRST_RANKING",
            "OSWORLD_BROWSER_OPS",
            "EPISTEMIC_IR_TRANSFER_ADMISSION",
        ):
            r = run_federated_engine(mode, {})
            self.assertTrue(r.get("pass"), (mode, r))
        rp = run_federated_engine(
            "EXACT_RATIONAL_POLYTOPE_SOLVER",
            {"feature_semantics_bound": True, "observation_intervals_sound": True},
        )
        self.assertTrue(rp.get("pass"), rp)

    def test_18_iter_h_pratt_linear_system_arc_cascade_skilltta_and_federation(self) -> None:
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        # 1. Implicit-mul & comma/semicolon linear systems via solve_universal(kind='math', query=...)
        r1 = core.solve_universal({"kind": "math", "query": "2x + 3y = 12, x - y = 1"})
        self.assertIn(r1.get("answer"), ({"x": 3, "y": 2}, [{"x": 3, "y": 2}]), r1)
        r2 = core.solve_universal({"kind": "math", "query": "2*x + 3*y = 12, x - y = 1"})
        self.assertIn(r2.get("answer"), ({"x": 3, "y": 2}, [{"x": 3, "y": 2}]), r2)
        r3 = core.solve_universal({"kind": "math", "query": "3x - 2y + z = 7; x + y - z = 0; 2x + y + z = 8"})
        self.assertEqual(r3.get("answer"), {"x": 2, "y": 1, "z": 3}, r3)

        # 2. SkillTTA failed-trajectory guard memory + spec_contract_synthesis_v1 test contract mining
        core.record_failed_repair_attempt(
            "chunk_zero_step",
            "if step == 0: pass",
            "ValueError: step must be non-zero",
            guard_hint="raise ValueError when step <= 0",
        )
        hints = core.query_failed_guard_hints("ValueError step zero chunk", top_k=2)
        self.assertTrue(hints and "ValueError" in hints[0]["guard_hint"], hints)
        sc = core.mine_test_spec_contracts(
            "import pytest\ndef test_neg():\n    with pytest.raises(ValueError):\n        f(-1)\n",
            "def f(x):\n    return x\n",
        )
        self.assertGreaterEqual(sc["exception_contracts"], 1, sc)

        # 3. Newly bridged hidden organs in run_hidden_iter_e_organ
        for nm in (
            "spec_contract_synthesis_v1",
            "tree_sitter_cst_skill_skeleton_v1",
            "angelic_oe_synthesizer_v1",
            "arc_zero_learned_solver_v2",
            "arc_fairly_symbolic_v1",
            "executable_skill_program_v7",
            "predicate_world_abstraction_v1",
            "hle_native_research_solver_v4",
        ):
            ro = core.run_hidden_iter_e_organ(nm, {})
            self.assertTrue(ro.get("ok"), (nm, ro))

        # 4. Newly fixed federated engines
        for mode in (
            "INSTANT_ONE_SHOT_LEARNER",
            "PROVED_COMPOSITION_SURVIVAL",
            "META_CIRCULAR_ORGAN_SYNTHESIS",
            "LIVEBENCH_IF_CONSTRAINT_SOLVER",
            "INSTRUCTION_CONTRACT_COMPILER",
            "ADMITTED_BRAIN_MODULE_SOLVER",
        ):
            r = run_federated_engine(mode, {})
            self.assertTrue(r.get("pass"), (mode, r))

        # 5. Offline HLE4 evidence fallback in solve_universal(kind="knowledge") + FlashScript compilation
        rk = core.solve_universal({
            "kind": "knowledge",
            "query": "What year was Python 3.0 released?",
            "documents": [{"title": "Python History", "text": "Python 3.0 was released in 2008 as a major revision."}],
        })
        self.assertIn("2008", str(rk.get("answer") or ""), rk)
        from canonical.runtime.executable_skill_program_v7 import ExecutableSkillProgramError, program_digest
        steps = [{"op": "parse_ast", "inputs": ["src"], "outputs": ["ast"]}]
        dig = program_digest(steps=steps)
        eps = [
            {
                "episode_id": f"ep_{i}",
                "scope_id": "s1",
                "steps": steps,
                "verification_receipt": {
                    "independent_verified": True,
                    "exact_byte_bound": True,
                    "behavior_verified": True,
                    "conclusion": "success",
                    "episode_id": f"ep_{i}",
                    "scope_id": "s1",
                    "program_sha256": dig,
                    "receipt_id": f"rec_{i}",
                },
            }
            for i in (1, 2)
        ]
        cand = core.compile_flash_skill_program(eps)
        self.assertEqual(cand.get("status"), "EXECUTABLE_SKILL_CANDIDATE_ONLY", cand)
        with self.assertRaises(ExecutableSkillProgramError):
            core.compile_flash_skill_program([{"episode_id": "bad", "scope_id": "s1", "steps": steps}])

    def test_19_iter_i_nl_drs_ode_rate_code_sokoban_skillhex_c_and_federation(self) -> None:
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        # 1. Dimensional word-rate + IVP ODE + Horn-clause quantifier DRS + greenfield code + 2D-frame Sokoban
        r_rate = core.solve_universal({"kind": "math", "query": "A train travels at 60 mph for 2.5 hours. How many miles does it travel?"})
        self.assertEqual(r_rate.get("answer"), 150, r_rate)
        r_ode = core.solve_universal({"kind": "math", "query": "solve ODE y' + 2*y = 0, y(0) = 3"})
        self.assertEqual(r_ode.get("answer"), "3*exp(-2*x)", r_ode)
        r_nl = core.solve_universal({"kind": "knowledge", "query": "Every engineer on the Berlin team speaks German. Alice is an engineer on the Berlin team. Does Alice speak German?"})
        self.assertIs(r_nl.get("answer"), True, r_nl)
        r_code = core.solve_universal({"kind": "code", "prompt": 'Write flatten_dict(d) so {"a": {"b": 1}} -> {"a.b": 1}', "tests": ['assert flatten_dict({"a": {"b": 1}}) == {"a.b": 1}']})
        self.assertEqual(r_code.get("status"), "solved", r_code)
        self.assertTrue(r_code.get("verified"), r_code)
        r_a3 = core.solve_universal({
            "kind": "arc3",
            "frame": [[1, 1, 1, 1, 1, 1], [1, 2, 0, 0, 0, 1], [1, 0, 3, 0, 4, 1], [1, 0, 0, 0, 0, 1], [1, 1, 1, 1, 1, 1]],
            "ego": 2, "box": 3, "goal": 4, "wall": 1,
        })
        self.assertEqual(r_a3.get("status"), "solved", r_a3)
        self.assertEqual(r_a3.get("actions"), ["DOWN", "RIGHT", "RIGHT"], r_a3)

        # 2. Fairly-Symbolic divider-subgrid panel selection (ARC-AGI-2)
        # Panels (0,0), (1,0), (1,1) are identical [[1, 1], [1, 0]]; panel (0,1) is the unique odd-one-out
        g1 = [
            [1, 1, 5, 0, 2],
            [1, 0, 5, 2, 0],
            [5, 5, 5, 5, 5],
            [1, 1, 5, 1, 1],
            [1, 0, 5, 1, 0],
        ]
        y1 = [[0, 2], [2, 0]]
        g2 = [
            [3, 3, 5, 4, 0],
            [3, 0, 5, 4, 4],
            [5, 5, 5, 5, 5],
            [3, 3, 5, 3, 3],
            [3, 0, 5, 3, 0],
        ]
        y2 = [[4, 0], [4, 4]]
        gt = [
            [7, 7, 5, 6, 6],
            [7, 0, 5, 6, 0],
            [5, 5, 5, 5, 5],
            [7, 7, 5, 7, 7],
            [7, 0, 5, 7, 0],
        ]
        r_arc = core.solve_universal({"kind": "arc", "train": [{"input": g1, "output": y1}, {"input": g2, "output": y2}], "test": [{"input": gt}]})
        self.assertEqual(r_arc.get("status"), "solved", r_arc)
        self.assertEqual(r_arc.get("predictions"), [[[6, 6], [6, 0]]], r_arc)

        # 3. SkillHEX diagnostic matrix + genuine broken-to-fixed C NULL-deref repair via gcc
        hx = core.skillhex_diagnostic_matrix(
            ["def inc(x): return x - 1", "def inc(x): return x + 1"],
            ["assert inc(2) == 3", "assert inc(-1) == 0"],
            signature="skillhex_inc",
        )
        self.assertTrue(hx.get("solved"), hx)
        self.assertIn("x + 1", hx.get("winner", ""), hx)
        self.assertTrue(core.query_failed_guard_hints("skillhex_inc AssertionError"), "Expected SkillTTA pitfall recorded")
        c_rep = core.solve_universal({
            "kind": "swe",
            "files": {
                "deref.c": "#include <stddef.h>\nint get(int *p) {\n  return *p;\n}\n",
                "test_deref.c": "int get(int *p);\nint main(void) { int x = 7; return (get(&x) == 7 && get(0) == 0) ? 0 : 1; }\n",
            },
        })
        self.assertTrue(c_rep.get("repaired"), c_rep)
        self.assertFalse(c_rep.get("result", {}).get("already_passing"), c_rep)

        # 4. Newly bridged Iter-I giant organs + newly fixed federated schemas
        for nm in (
            "frontier_unified_engine_v1",
            "executable_mental_model_v1",
            "speculative_cow_petri_agent_v1",
            "canonical_oracle_vericoding_spine_v1",
            "edit_by_example_v1",
            "wave40_dark_matter_frontier_kernel_v1",
            "perfect_algorithm_v1",
            "world_binding_v1",
        ):
            ro = core.run_hidden_iter_e_organ(nm, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (nm, ro))
        for mode in (
            "LEAPFROG_W49_STRUCTURAL_AST_MULTI_HUNK_SYNTHESIZER",
            "LEAPFROG_W52_SLICED_STRUCTURAL_AST_SWE_ENGINE",
            "CONDITION_DEMAND_HARVESTER",
            "FAST_ABSTRACT_SIMULATOR",
            "PERF_RACE_OVERFLOW_AUDITOR",
            "C_ASAN_CEGIS_REPAIR",
        ):
            rf = run_federated_engine(mode, {})
            self.assertTrue(rf.get("pass"), (mode, rf))

    def test_06_project_fact_graph_and_unwired_repo_organs(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        fg1 = core.get_project_fact_graph({"m.py": "def alpha(x): return beta(x)\ndef beta(y): return y + 1\n"})
        fg2 = core.get_project_fact_graph({"m.py": "def alpha(x): return beta(x)\ndef beta(y): return y + 1\n"})
        self.assertEqual(fg1["digest"], fg2["digest"])
        self.assertIs(fg1, fg2)
        self.assertEqual(fg1["n_files"], 1)
        self.assertTrue(any(e[1] == "beta" for e in fg1["call_edges"]), fg1)
        for key in ("adaptive_v11", "harbor_science_v11", "git_object_model", "wikidata"):
            out = core.invoke_unwired_repo_capability(key)
            self.assertTrue(out.get("available"), (key, out))

    def test_07_federated_capability_ir_normalization(self) -> None:
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine

        r1 = run_federated_engine(
            "LEAPFROG_W39_RED_QUEEN_MENDEL_EVOLVER",
            {"parent_source": "def f(x): return x", "candidate_source": "def f(x): return x + 1"},
        )
        self.assertTrue(r1.get("pass"), r1)
        r2 = run_federated_engine(
            "EXACT_RATIONAL_POLYTOPE_SOLVER",
            {
                "feature_semantics_bound": True,
                "observation_intervals_sound": True,
                "obs_rows": [
                    {"features": [1, 0], "output_interval": [2, 2]},
                    {"features": [0, 1], "output_interval": [3, 3]},
                ],
            },
        )
        self.assertTrue(r2.get("pass"), r2)

    def test_08_blue_pencil_hole_kw_and_def_use_hygiene(self) -> None:
        from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import BluePencilEditLearner

        bp = BluePencilEditLearner()
        lr = bp.learn_edit_script([
            ("emit(user=u, sev='low')", "buf = clean(u)\nemit(user=buf, sev='high')"),
            ("emit(owner=a, sev='low')", "buf = clean(a)\nemit(owner=buf, sev='high')"),
        ])
        self.assertTrue(lr.get("learned"), lr)
        src = (
            "def pipe(x, y):\n"
            "    buf = 42\n"
            "    emit(acct=x, sev='low')\n"
            "    emit(item=y, sev='low')\n"
            "    return buf\n"
        )
        ap = bp.apply_to_source(src)
        self.assertTrue(ap["changed"], ap)
        self.assertEqual(ap["edits_applied"], 2, ap)
        ns: dict = {}
        calls: list = []
        exec(ap["patched_source"], {"clean": lambda v: f"ok:{v}", "emit": lambda **kw: calls.append(kw)}, ns)
        ret = ns["pipe"]("A", "B")
        self.assertEqual(ret, 42)
        self.assertEqual(calls, [{"acct": "ok:A", "sev": "high"}, {"item": "ok:B", "sev": "high"}])

    def test_09_arc_gestalt_relational_area_rank(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver

        solver = ArcGestaltEStitchSolver()
        res = solver.solve_task(
            [
                {"input": [[0, 5, 0, 7, 7], [0, 0, 0, 7, 7]], "output": [[0, 1, 0, 2, 2], [0, 0, 0, 2, 2]]},
                {"input": [[7, 0, 5, 5], [0, 0, 5, 5]], "output": [[1, 0, 2, 2], [0, 0, 2, 2]]},
            ],
            [{"input": [[8, 0, 4, 4], [0, 0, 4, 4]]}],
        )
        self.assertTrue(res.get("solved_train"), res)
        self.assertEqual(res.get("program"), "recolor_by_area_rank")
        self.assertEqual(res.get("predictions"), [[[1, 0, 2, 2], [0, 0, 2, 2]]])

    def test_20_iter_j_word_quantifier_2arg_terminal_osworld_d3_zipper_and_fed(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Multi-step ratio & sum-difference linear relation word problems
        r_ratio = core.solve_universal({
            "kind": "math",
            "query": "Alice has 3 times as many apples as Bob. Together they have 48 apples. How many apples does Alice have?",
        })
        self.assertEqual(r_ratio.get("status"), "solved", r_ratio)
        self.assertEqual(r_ratio.get("answer"), 36, r_ratio)

        r_sumdif = core.solve_universal({
            "kind": "math",
            "query": "The sum of two numbers is 20 and their difference is 4. Find the larger number.",
        })
        self.assertEqual(r_sumdif.get("status"), "solved", r_sumdif)
        self.assertEqual(r_sumdif.get("answer"), 12, r_sumdif)

        # 2. Universal negative exclusion & indefinite taxonomic chain
        r_neg = core.solve_universal({
            "kind": "knowledge",
            "query": "No intern has production write access. Sam is an intern. Does Sam have production write access?",
        })
        self.assertEqual(r_neg.get("status"), "answered", r_neg)
        self.assertIs(r_neg.get("answer"), False, r_neg)

        r_tax = core.solve_universal({
            "kind": "knowledge",
            "query": "A robin is a songbird. A songbird is a bird. A bird has feathers. Does a robin have feathers?",
        })
        self.assertEqual(r_tax.get("status"), "answered", r_tax)
        self.assertIs(r_tax.get("answer"), True, r_tax)

        # 3. 2-arg dict monoid greenfield synthesis
        r_code = core.solve_universal({
            "kind": "code",
            "prompt": 'Write merge_counts(a, b) so merge_counts({"x": 1}, {"x": 2, "y": 3}) == {"x": 3, "y": 3}',
            "tests": ['assert merge_counts({"x": 1}, {"x": 2, "y": 3}) == {"x": 3, "y": 3}'],
        })
        self.assertEqual(r_code.get("status"), "solved", r_code)
        ns_c: dict = {}
        exec(r_code["answer"], ns_c, ns_c)
        self.assertEqual(ns_c["merge_counts"]({"a": 2, "b": 5}, {"b": 3, "c": 4}), {"a": 2, "b": 8, "c": 4})

        # 4. Unified terminal & OSWorld grounding
        r_term = core.solve_universal({"kind": "terminal", "goal": "run ./run.sh after fixing permission denied"})
        self.assertEqual(r_term.get("status"), "diagnosed", r_term)
        self.assertEqual(r_term.get("next_command"), "chmod +x ./run.sh && ./run.sh", r_term)

        r_osw = core.solve_universal({
            "kind": "osworld",
            "instruction": "click Submit",
            "observation": {"elements": [{"index": 0, "id": "btn_sub", "role": "button", "text": "Submit"}]},
        })
        self.assertEqual(r_osw.get("status"), "grounded", r_osw)
        self.assertEqual(r_osw.get("action", {}).get("node_id"), "btn_sub", r_osw)

        # 5. ObsEGraph quotiented depth-3 non-invertible ARC chain (grav_S -> flip_h -> crop_nonbg)
        ops = ArcGestaltEStitchSolver().base_ops
        def _tr_d3(g):
            t = tuple(tuple(r) for r in g)
            return [list(r) for r in ops["crop_nonbg"](ops["flip_h"](ops["grav_S"](t)))]
        tr_g1 = [[2, 0, 0, 0], [0, 3, 0, 0], [0, 0, 0, 4], [0, 0, 0, 0]]
        tr_g2 = [[0, 5, 0, 0], [6, 0, 7, 0], [0, 0, 0, 0], [0, 0, 0, 8]]
        tr_g3 = [[1, 0, 0, 0], [0, 0, 2, 0], [0, 9, 0, 0], [0, 0, 0, 0]]
        te_g = [[0, 0, 4, 0], [5, 0, 0, 0], [0, 6, 0, 7], [0, 0, 0, 0]]
        r_d3 = core.solve_universal({
            "kind": "arc",
            "train": [
                {"input": tr_g1, "output": _tr_d3(tr_g1)},
                {"input": tr_g2, "output": _tr_d3(tr_g2)},
                {"input": tr_g3, "output": _tr_d3(tr_g3)},
            ],
            "test": [{"input": te_g}],
        })
        self.assertEqual(r_d3.get("status"), "solved", r_d3)
        self.assertEqual(r_d3.get("predictions"), [_tr_d3(te_g)], r_d3)

        # 6. Newly fast/fixed federated engines
        for mode in ("EDIT_BY_EXAMPLE_PROSE", "SHADOW_INTERFACE_COMPUTER_USE", "PROOF_MINED_ARGUMENT_SURFACE"):
            rf = run_federated_engine(mode, {})
            self.assertTrue(rf.get("pass"), (mode, rf))

    def test_21_iter_k_coupled_swe_2d_dp_rle_inverse_pct_age_only_either_or(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Temporal age system & inverse percentage (regardless of clause order)
        r_age = core.solve_universal({
            "kind": "math",
            "query": "Bob is 5 years older than Alice. In 3 years, the sum of their ages will be 31. How old is Alice now?",
        })
        self.assertEqual(r_age.get("status"), "solved", r_age)
        self.assertEqual(r_age.get("answer"), 10, r_age)

        for q_inv in (
            "After a 20% discount, a jacket costs $80. What was the original price?",
            "A jacket costs $80 after a 20% discount. What was the original price?",
        ):
            r_inv = core.solve_universal({"kind": "math", "query": q_inv})
            self.assertEqual(r_inv.get("status"), "solved", r_inv)
            self.assertEqual(r_inv.get("answer"), 100, r_inv)

        # 2. Restrictive `Only <C> with <P>` contrapositive & Disjunctive Syllogism
        r_only = core.solve_universal({
            "kind": "knowledge",
            "query": "Only managers with a security badge can approve releases. Dana does not have a security badge. Can Dana approve releases?",
        })
        self.assertEqual(r_only.get("status"), "answered", r_only)
        self.assertIs(r_only.get("answer"), False, r_only)

        r_disj = core.solve_universal({
            "kind": "knowledge",
            "query": "Either the cache is stale or the database is offline. The database is not offline. Is the cache stale?",
        })
        self.assertEqual(r_disj.get("status"), "answered", r_disj)
        self.assertIs(r_disj.get("answer"), True, r_disj)

        # 3. Anti-constant soundness + 2D DP edit_dist + adjacent run-length encoding + validation-gated FlashScript
        r_ed = core.solve_universal({
            "kind": "code",
            "prompt": "Write edit_dist(a, b) returning minimum edit distance between strings a and b",
            "tests": ['assert edit_dist("kitten", "sitting") == 3', 'assert edit_dist("", "abc") == 3'],
        })
        self.assertEqual(r_ed.get("status"), "solved", r_ed)
        ns_ed: dict = {}
        exec(r_ed["answer"], ns_ed, ns_ed)
        self.assertEqual(ns_ed["edit_dist"]("sunday", "saturday"), 3)

        r_rle = core.solve_universal({
            "kind": "code",
            "prompt": 'Write rle(s) so rle("aaabbaa") == [("a", 3), ("b", 2), ("a", 2)]',
            "tests": ['assert rle("aaabbaa") == [("a", 3), ("b", 2), ("a", 2)]'],
        })
        self.assertEqual(r_rle.get("status"), "solved", r_rle)
        # Re-run with stronger unseen test to confirm validation-gated FlashScript recall!
        r_rle2 = core.solve_universal({
            "kind": "code",
            "prompt": 'Write rle(s)',
            "tests": ['assert rle("aaabbaa") == [("a", 3), ("b", 2), ("a", 2)]', 'assert rle("xyy") == [("x", 1), ("y", 2)]'],
        })
        self.assertEqual(r_rle2.get("status"), "solved", r_rle2)
        self.assertTrue(r_rle2.get("flash_skill_hit"), r_rle2)

        # 4. Coupled multi-file Python SWE repair via self.futamura.closed_loop_multifile_swe_repair
        r_swe = core.solve_universal({
            "kind": "swe",
            "files": {
                "pkg/__init__.py": "",
                "pkg/math_ops.py": "def scale(x, factor):\n    return x + factor\n",
                "pkg/service.py": "from .math_ops import scale\ndef compute_total(items, tax_mult):\n    return sum(scale(i, tax_mult) for i in items)\n",
            },
            "tests": ["from pkg.service import compute_total\nassert compute_total([10, 20], 2) == 60"],
        })
        self.assertEqual(r_swe.get("status"), "solved", r_swe)
        self.assertTrue(r_swe.get("repaired"), r_swe)

    def test_22_iter_l_question_partition_mixture_bsearch_intervals_organs(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Mid-paragraph `?`-sentence partitioning
        r_nl = core.solve_universal({
            "kind": "knowledge",
            "query": "The build ran before the tests failed. Who fixed the build? Patch #12 fixed the build.",
        })
        self.assertEqual(r_nl.get("status"), "answered", r_nl)
        self.assertIn("patch_12", str(r_nl.get("answer")).lower(), r_nl)

        # 2. Weighted mixture / concentration conservation word algebra
        r_mix = core.solve_universal({
            "kind": "math",
            "query": "A 10% acid solution is mixed with a 30% acid solution to get 20 liters of a 22% acid solution. How many liters of the 30% solution are needed?",
        })
        self.assertEqual(r_mix.get("status"), "solved", r_mix)
        self.assertEqual(r_mix.get("answer"), 12, r_mix)

        # 3. Genuine binary search (rejects parity shortcuts) & interval merge sweep
        r_bs = core.solve_universal({
            "kind": "code",
            "prompt": "Write bsearch(arr, target) returning index of target in sorted list arr or -1",
            "tests": ["assert bsearch([1, 3, 5, 7], 5) == 2", "assert bsearch([1, 3, 5, 7], 4) == -1"],
        })
        self.assertEqual(r_bs.get("status"), "solved", r_bs)
        ns_bs: dict = {}
        exec(r_bs["answer"], ns_bs, ns_bs)
        self.assertEqual(ns_bs["bsearch"]([2, 4, 6, 8], 6), 2)
        self.assertEqual(ns_bs["bsearch"]([2, 4, 6, 8], 5), -1)

        r_iv = core.solve_universal({
            "kind": "code",
            "prompt": "Write merge_intervals(iv) merging overlapping [s, e] intervals",
            "tests": ["assert merge_intervals([[1, 3], [2, 6], [8, 10]]) == [[1, 6], [8, 10]]"],
        })
        self.assertEqual(r_iv.get("status"), "solved", r_iv)
        ns_iv: dict = {}
        exec(r_iv["answer"], ns_iv, ns_iv)
        self.assertEqual(ns_iv["merge_intervals"]([[1, 4], [4, 5]]), [[1, 5]])

        # 4. Bridged wave45_46 / wave39 / harbor_science_agent_v10 organs
        for org in ("wave45_46", "wave39", "harbor_science_agent_v10"):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

    def test_23_iter_m_both_sides_eq_3hop_syllogism_parens_twosum_crossfile_import(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Both-sides linear equation exactness (must not truncate RHS to 2)
        r_eq = core.solve_universal({"kind": "math", "query": "3x - 7 = 2x + 5"})
        self.assertEqual(r_eq.get("status"), "solved", r_eq)
        self.assertEqual(r_eq.get("answer"), 12, r_eq)

        # 2. 3-hop universal plural-verb syllogism ("All machines require power")
        r_nl = core.solve_universal({
            "kind": "knowledge",
            "query": "All servers are machines. All machines require power. Node7 is a server. Does Node7 require power?",
        })
        self.assertEqual(r_nl.get("status"), "answered", r_nl)
        self.assertIs(r_nl.get("answer"), True, r_nl)

        # 3. Genuine bracket stack validator (unseen nested/odd-len inputs) & O(n) two_sum
        r_bp = core.solve_universal({
            "kind": "code",
            "prompt": "Write is_balanced(s)",
            "tests": [
                'assert is_balanced("([{}])") is True',
                'assert is_balanced("([)]") is False',
                'assert is_balanced("(") is False',
            ],
        })
        self.assertEqual(r_bp.get("status"), "solved", r_bp)
        ns_bp: dict = {}
        exec(r_bp["answer"], ns_bp, ns_bp)
        self.assertTrue(ns_bp["is_balanced"]("{[]}()"))
        self.assertFalse(ns_bp["is_balanced"]("((("))

        r_ts = core.solve_universal({
            "kind": "code",
            "prompt": "Write two_sum(nums, target)",
            "tests": [
                "assert two_sum([2, 7, 11, 15], 9) == [0, 1]",
                "assert two_sum([3, 2, 4], 6) == [1, 2]",
            ],
        })
        self.assertEqual(r_ts.get("status"), "solved", r_ts)
        ns_ts: dict = {}
        exec(r_ts["answer"], ns_ts, ns_ts)
        self.assertEqual(ns_ts["two_sum"]([1, 5, 3, 7], 10), [2, 3])

        # 4. Cross-file NameError sibling symbol auto-import
        r_ne = core.solve_universal({
            "kind": "swe",
            "files": {
                "mod/__init__.py": "",
                "mod/helpers.py": "def clamp_pos(x):\n    return x if x > 0 else 0\n",
                "mod/worker.py": "def total_pos(xs):\n    return sum(clamp_pos(v) for v in xs)\n",
            },
            "tests": ["from mod.worker import total_pos\nassert total_pos([-2, 3, -1, 5]) == 8"],
        })
        self.assertEqual(r_ne.get("status"), "solved", r_ne)
        self.assertTrue(r_ne.get("repaired"), r_ne)

        # 5. Bridged tools organs
        for org in (
            "generalization_rung_gradient_v1",
            "epistemic_agent_benchmark_v1",
            "compose_hardcore_swe_problem_inventory_v1",
        ):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

    def test_24_iter_n_conservation_quad_tollens_temporal_rpn_anagram_modfix_wakesleep(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine

        core = UnifiedZeroWeightCoreV1()

        # 1. Weighted 2-item conservation & rectangle quadratic geometry
        r_tk = core.solve_universal({
            "kind": "math",
            "query": "Adult tickets cost $12 and child tickets cost $7. If 10 tickets were sold for $95, how many adult tickets were sold?",
        })
        self.assertEqual(r_tk.get("status"), "solved", r_tk)
        self.assertEqual(r_tk.get("answer"), 5, r_tk)

        r_rc = core.solve_universal({
            "kind": "math",
            "query": "A rectangle has length 3 meters more than its width and area 40 square meters. What is its width?",
        })
        self.assertEqual(r_rc.get("status"), "solved", r_rc)
        self.assertEqual(r_rc.get("answer"), 5, r_rc)

        # 2. Indicative Modus Tollens & intransitive `Did <S1> <V1> before <S2> <V2>?`
        r_mt = core.solve_universal({
            "kind": "knowledge",
            "query": "If the primary fails, the standby promotes. The standby did not promote. Did the primary fail?",
        })
        self.assertEqual(r_mt.get("status"), "answered", r_mt)
        self.assertIs(r_mt.get("answer"), False, r_mt)

        r_tm = core.solve_universal({
            "kind": "knowledge",
            "query": "After Alice arrived, Bob left. Before Bob left, Carol called. Did Alice arrive before Bob left?",
        })
        self.assertEqual(r_tm.get("status"), "answered", r_tm)
        self.assertIs(r_tm.get("answer"), True, r_tm)

        # 3. Genuine RPN stack evaluator & anagram grouping
        r_rpn = core.solve_universal({
            "kind": "code",
            "prompt": "Write eval_rpn(tokens)",
            "tests": ['assert eval_rpn(["2", "1", "+", "3", "*"]) == 9', 'assert eval_rpn(["4", "13", "5", "/", "+"]) == 6'],
        })
        self.assertEqual(r_rpn.get("status"), "solved", r_rpn)
        ns_rpn: dict = {}
        exec(r_rpn["answer"], ns_rpn, ns_rpn)
        self.assertEqual(ns_rpn["eval_rpn"](["10", "6", "-", "3", "*"]), 12)

        r_ana = core.solve_universal({
            "kind": "code",
            "prompt": "Write group_anagrams(words)",
            "tests": ['assert group_anagrams(["eat", "tea", "tan", "ate", "nat", "bat"]) == [["ate", "eat", "tea"], ["bat"], ["nat", "tan"]]'],
        })
        self.assertEqual(r_ana.get("status"), "solved", r_ana)

        # 4. Cross-file ModuleNotFoundError sibling module rewrite
        r_mnf = core.solve_universal({
            "kind": "swe",
            "files": {
                "pkg/__init__.py": "",
                "pkg/math_mod.py": "def mul2(x):\n    return x * 2\n",
                "pkg/svc.py": "from .wrong_mod import mul2\ndef run(x):\n    return mul2(x) + 1\n",
            },
            "tests": ["from pkg.svc import run\nassert run(5) == 11"],
        })
        self.assertEqual(r_mnf.get("status"), "solved", r_mnf)
        self.assertTrue(r_mnf.get("repaired"), r_mnf)

        # 5. WAKE_SLEEP_CONSOLIDATION federated harmonization
        rw = run_federated_engine("WAKE_SLEEP_CONSOLIDATION", {})
        self.assertTrue(rw.get("pass"), rw)

    def test_25_iter_o_prose_2x2_prob_spatial_disj_relsubj_topk_bridges(self) -> None:
        from fractions import Fraction
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Prose 2x2 simultaneous pricing & hypergeometric without-replacement probability
        r_f8 = core.solve_universal({
            "kind": "math",
            "query": "Two apples and three oranges cost $8. One apple and two oranges cost $5. What is the price of an orange?",
        })
        self.assertEqual(r_f8.get("status"), "solved", r_f8)
        self.assertEqual(r_f8.get("answer"), 2, r_f8)

        r_f9 = core.solve_universal({
            "kind": "math",
            "query": "A bag has 3 red and 5 blue marbles. Two marbles are drawn without replacement. What is the probability both are red?",
        })
        self.assertEqual(r_f9.get("status"), "solved", r_f9)
        self.assertEqual(r_f9.get("answer"), Fraction(3, 28), r_f9)

        # 2. Functional spatial exclusivity Disjunctive Syllogism & embedded relative subject
        r_sd = core.solve_universal({
            "kind": "knowledge",
            "query": "Alice is in Paris. Either Alice is in Berlin or Bob is in Rome. Is Bob in Rome?",
        })
        self.assertEqual(r_sd.get("status"), "answered", r_sd)
        self.assertIs(r_sd.get("answer"), True, r_sd)

        r_rc = core.solve_universal({
            "kind": "knowledge",
            "query": "The service that owns billing restarted. Which service restarted?",
        })
        self.assertEqual(r_rc.get("status"), "answered", r_rc)
        self.assertTrue(any("service" in str(x) and "billing" in str(x) for x in r_rc.get("answer", [])), r_rc)

        # 3. Frequency-counter top-k synthesis
        r_tk = core.solve_universal({
            "kind": "code",
            "prompt": "Write top_k_freq(nums, k)",
            "tests": [
                "assert top_k_freq([1, 1, 1, 2, 2, 3], 2) == [1, 2]",
                "assert top_k_freq([4, 4, 5, 5, 5], 1) == [5]",
            ],
        })
        self.assertEqual(r_tk.get("status"), "solved", r_tk)

        # 4. Hidden organ bridges
        for org in ("observation_refutation_v1", "sentient_cognitive_core_v1"):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

    def test_26_iter_p_series_bayes_modal_mincoins_missingret_disabled_bridges(self) -> None:
        from fractions import Fraction
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Infinite geometric series & exact Bayes posterior
        r_gs = core.solve_universal({
            "kind": "math",
            "query": "Find the sum of the infinite geometric series 12 + 4 + 4/3 + ...",
        })
        self.assertEqual(r_gs.get("status"), "solved", r_gs)
        self.assertEqual(r_gs.get("answer"), 18, r_gs)

        r_by = core.solve_universal({
            "kind": "math",
            "query": "1% of people have a disease. A test has 90% true positive rate and 5% false positive rate. If someone tests positive, what is the probability they have the disease?",
        })
        self.assertEqual(r_by.get("status"), "solved", r_by)
        self.assertEqual(r_by.get("answer"), Fraction(2, 13), r_by)

        # 2. Modal negative universal (`No <C> can <V>`)
        r_nm = core.solve_universal({
            "kind": "knowledge",
            "query": "No intern can deploy. Sam is an intern. Can Sam deploy?",
        })
        self.assertEqual(r_nm.get("status"), "answered", r_nm)
        self.assertIs(r_nm.get("answer"), False, r_nm)

        # 3. Genuine 1D DP `min_coins` (verified on held-out inputs so no overfit!)
        r_mc = core.solve_universal({
            "kind": "code",
            "prompt": "Write min_coins(coins, amount)",
            "tests": [
                "assert min_coins([1, 2, 5], 11) == 3",
                "assert min_coins([2], 3) == -1",
            ],
        })
        self.assertEqual(r_mc.get("status"), "solved", r_mc)
        ns_mc: dict = {}
        exec(r_mc["answer"], ns_mc, ns_mc)
        self.assertEqual(ns_mc["min_coins"]([1, 3, 4], 6), 2, r_mc["answer"])

        # 4. Missing-return AST repair & UI `disabled` filtering
        r_mr = core.solve_universal({
            "kind": "swe",
            "files": {
                "app/__init__.py": "",
                "app/calc.py": "def double_inc(x):\n    y = x * 2 + 1\n",
            },
            "tests": ["from app.calc import double_inc\nassert double_inc(4) == 9"],
        })
        self.assertEqual(r_mr.get("status"), "solved", r_mr)
        self.assertTrue(r_mr.get("repaired"), r_mr)

        r_ui = core.solve_universal({
            "kind": "osworld",
            "instruction": "click Submit",
            "observation": {"elements": [
                {"index": 0, "id": "sub_dis", "role": "button", "name": "Submit", "disabled": True, "x": 100, "y": 100},
                {"index": 1, "id": "sub_en", "role": "button", "name": "Submit", "disabled": False, "x": 100, "y": 200},
            ]},
        })
        self.assertEqual(r_ui.get("status"), "grounded", r_ui)
        self.assertEqual(r_ui["action"].get("node_id"), "sub_en", r_ui)

        # 5. Bridged runtime organs
        for org in (
            "r3_independent_learning_verifier_v1",
            "domain_mapping_truth_certificate_v1",
            "answer_shape_v1",
        ):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

    def test_27_iter_q_conj_conditional_lcp_and_polytope_fed(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine

        core = UnifiedZeroWeightCoreV1()

        # 1. Object-bound conjunctive conditional (`If an item is A and B, S V it`)
        r_cj = core.solve_universal({
            "kind": "knowledge",
            "query": "If an item is urgent and unblocked, Bob handles it. Deploy is urgent. Deploy is unblocked. Does Bob handle deploy?",
        })
        self.assertEqual(r_cj.get("status"), "answered", r_cj)
        self.assertIs(r_cj.get("answer"), True, r_cj)

        # 2. Common prefix synthesis with held-out verification
        r_lcp = core.solve_universal({
            "kind": "code",
            "prompt": "Write longest_common_prefix(strs)",
            "tests": [
                'assert longest_common_prefix(["flower", "flow", "flight"]) == "fl"',
                'assert longest_common_prefix(["dog", "racecar", "car"]) == ""',
            ],
        })
        self.assertEqual(r_lcp.get("status"), "solved", r_lcp)
        ns_lcp: dict = {}
        exec(r_lcp["answer"], ns_lcp, ns_lcp)
        self.assertEqual(ns_lcp["longest_common_prefix"](["interspecies", "interstellar", "interstate"]), "inters")

        # 3. Explicit-proof EXACT_RATIONAL_POLYTOPE_SOLVER (stays fail-closed when unbound!)
        rp_fail = run_federated_engine("EXACT_RATIONAL_POLYTOPE_SOLVER", {})
        self.assertFalse(rp_fail.get("pass"), rp_fail)
        rp_ok = run_federated_engine("EXACT_RATIONAL_POLYTOPE_SOLVER", {
            "observations": [{"x": 1, "y": 2}, {"x": 2, "y": 4}],
            "feature_semantics_bound": True,
            "observation_intervals_sound": True,
        })
        self.assertTrue(rp_ok.get("pass"), rp_ok)

    def test_28_iter_r_anaphoric_universal_transpose_and_exc_swap(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Multi-hop universal + anaphoric single-predicate conditional (`If a C is A, it V O`)
        r_uc = core.solve_universal({
            "kind": "knowledge",
            "query": "All microservices are stateless. Auth is a microservice. If a component is stateless, it scales horizontally. Does Auth scale horizontally?",
        })
        self.assertEqual(r_uc.get("status"), "answered", r_uc)
        self.assertIs(r_uc.get("answer"), True, r_uc)

        # 2. 2D matrix transpose synthesis with held-out 3x3 check
        r_tr = core.solve_universal({
            "kind": "code",
            "prompt": "Write transpose(mat)",
            "tests": [
                "assert transpose([[1, 2, 3], [4, 5, 6]]) == [[1, 4], [2, 5], [3, 6]]",
                "assert transpose([[1, 2], [3, 4]]) == [[1, 3], [2, 4]]",
            ],
        })
        self.assertEqual(r_tr.get("status"), "solved", r_tr)
        ns_tr: dict = {}
        exec(r_tr["answer"], ns_tr, ns_tr)
        self.assertEqual(ns_tr["transpose"]([[1, 2], [3, 4], [5, 6]]), [[1, 3, 5], [2, 4, 6]])

        # 3. Symmetric exception-handler AST repair (`IndexError` -> `KeyError`)
        r_ex = core.solve_universal({
            "kind": "swe",
            "files": {
                "pkg/__init__.py": "",
                "pkg/cfg.py": "def lookup(d, k, default=0):\n    try:\n        return d[k]\n    except IndexError:\n        return default\n",
            },
            "tests": ['from pkg.cfg import lookup\nassert lookup({"a": 1}, "b", 9) == 9'],
        })
        self.assertEqual(r_ex.get("status"), "solved", r_ex)
        self.assertTrue(r_ex.get("repaired"), r_ex)

    def test_29_iter_s_full_excavation_and_probes(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Relational 2-entity linear prose word problem (F12)
        r_mw = core.solve_universal({
            "kind": "math",
            "query": "Alice and Bob together have 25 apples. Alice has 7 more than twice what Bob has. How many apples does Bob have?",
        })
        self.assertEqual(r_mw.get("status"), "solved", r_mw)
        self.assertEqual(r_mw.get("answer"), 6, r_mw)

        # 2. Universal negated intersection + counterfactual modus ponens/tollens
        r_nq = core.solve_universal({
            "kind": "knowledge",
            "query": "No contractor accessed the vault. Every person who entered the building accessed the vault. Did any contractor enter the building?",
        })
        self.assertEqual(r_nq.get("status"), "answered", r_nq)
        self.assertIs(r_nq.get("answer"), False, r_nq)

        r_cf1 = core.solve_universal({
            "kind": "knowledge",
            "query": "If the cache had been warmed, latency would have dropped. The cache was warmed. Did latency drop?",
        })
        self.assertIs(r_cf1.get("answer"), True, r_cf1)
        r_cf2 = core.solve_universal({
            "kind": "knowledge",
            "query": "If the cache had been warmed, latency would have dropped. Latency did not drop. Was the cache warmed?",
        })
        self.assertIs(r_cf2.get("answer"), False, r_cf2)

        # 3. 2D list-of-lists flatten/unique/sort synthesis
        r_fl = core.solve_universal({
            "kind": "code",
            "prompt": "Write merge_k_unique(lists)",
            "tests": ["assert merge_k_unique([[3, 1], [2, 3, 4]]) == [1, 2, 3, 4]"],
        })
        self.assertEqual(r_fl.get("status"), "solved", r_fl)

        # 4. Test-literal constant repair (`80` -> `8080`) + ad-hoc C sentinel bounds repair (`-1`)
        r_lit = core.solve_universal({
            "kind": "swe",
            "files": {"pkg/__init__.py": "", "pkg/cfg.py": 'def get_port(cfg):\n    return cfg.get("port", 80)\n'},
            "tests": ['from pkg.cfg import get_port\nassert get_port({}) == 8080'],
        })
        self.assertEqual(r_lit.get("status"), "solved", r_lit)
        self.assertTrue(r_lit.get("repaired"), r_lit)

        r_c = core.solve_universal({
            "kind": "swe",
            "files": {
                "bounds.c": "int get_at(int *a, int n, int i) { return a[i]; }",
                "test_bounds.c": "#include <assert.h>\nint get_at(int*,int,int);\nint main(){ int a[2]={10,20}; assert(get_at(a,2,5)==-1); return 0; }",
            },
            "tests": [],
        })
        self.assertEqual(r_c.get("status"), "solved", r_c)
        self.assertTrue(r_c.get("repaired"), r_c)

        # 5. Bare Python `No module named` CLI diagnostic + unified `kind="ui"` `next to` grounding
        r_cli = core.solve_universal({"kind": "terminal", "stderr": "/usr/bin/python3: No module named pytest"})
        self.assertEqual(r_cli.get("status"), "diagnosed", r_cli)
        self.assertIn("pytest", str(r_cli.get("next_command", "")))

        r_ui = core.solve_universal({
            "kind": "ui",
            "instruction": "click Delete next to Staging",
            "tree": [
                {"id": "del_prod", "role": "button", "text": "Delete", "x": 200, "y": 10, "w": 40, "h": 20},
                {"id": "lbl_prod", "role": "text", "text": "Prod", "x": 10, "y": 10, "w": 80, "h": 20},
                {"id": "del_stg", "role": "button", "text": "Delete", "x": 200, "y": 50, "w": 40, "h": 20},
                {"id": "lbl_stg", "role": "text", "text": "Staging", "x": 10, "y": 50, "w": 80, "h": 20},
            ],
        })
        self.assertEqual(r_ui.get("status"), "grounded", r_ui)
        self.assertEqual((r_ui.get("action") or {}).get("node_id"), "del_stg", r_ui)

        # 6. All 11 newly excavated dormant organs load cleanly via run_hidden_iter_e_organ
        for org in (
            "adaptive_constant_concept_bridge_v1",
            "epistemic_spec_oracle_v1",
            "stochastic_synthesizer_v1",
            "boundary_disjunction_normalization_v1",
            "hold_a_constraint_v1",
            "lifted_operator_v1",
            "learn_to_learn_v1",
            "acquired_operator_memory_v1",
            "action_replay_under_change_v1",
            "operator_semantics_v1",
            "program_synthesis_v1",
        ):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

    def test_30_iter_t_stdlib_import_contrapositive_ratio_sliding_enoent_organs(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Ratio + time-shift linear prose word problem (F13)
        r_ra = core.solve_universal({
            "kind": "math",
            "query": "The ratio of Maya to Liam is 3:5. In 6 years the sum of their ages will be 52. How old is Maya now?",
        })
        self.assertEqual(r_ra.get("status"), "solved", r_ra)
        self.assertEqual(r_ra.get("answer"), 15, r_ra)

        # 2. Chained `Only C` + `Every C` contrapositive modus tollens
        r_oc = core.solve_universal({
            "kind": "knowledge",
            "query": "Only certified engineers can deploy to prod. Every certified engineer completed security training. Sam did not complete security training. Can Sam deploy to prod?",
        })
        self.assertEqual(r_oc.get("status"), "answered", r_oc)
        self.assertIs(r_oc.get("answer"), False, r_oc)

        # 3. 2-arg sliding-window synthesis (`0a-duodecies`)
        r_sw = core.solve_universal({
            "kind": "code",
            "prompt": "Write sliding_max(nums, k)",
            "tests": ["assert sliding_max([1, 3, -1, -3, 5, 3, 6, 7], 3) == [3, 3, 5, 5, 6, 7]"],
        })
        self.assertEqual(r_sw.get("status"), "solved", r_sw)
        ns_sw: dict = {}
        exec(r_sw["answer"], ns_sw, ns_sw)
        self.assertEqual(ns_sw["sliding_max"]([4, 2, 7, 1], 2), [4, 7, 7])

        # 4. Multi-file SWE missing Python stdlib import auto-repair (`hashlib`)
        r_st = core.solve_universal({
            "kind": "swe",
            "files": {
                "pkg/__init__.py": "",
                "pkg/h.py": "def sha(s):\n    return hashlib.sha256(s.encode()).hexdigest()\n",
            },
            "tests": ['from pkg.h import sha\nassert len(sha("hi")) == 64'],
        })
        self.assertEqual(r_st.get("status"), "solved", r_st)
        self.assertTrue(r_st.get("repaired"), r_st)

        # 5. POSIX suffix ENOENT (`bash: ./scripts/deploy.sh: No such file or directory`)
        r_en = core.solve_universal({
            "kind": "terminal",
            "stderr": "bash: ./scripts/deploy.sh: No such file or directory",
        })
        self.assertEqual(r_en.get("status"), "diagnosed", r_en)
        self.assertEqual((r_en.get("diagnosis") or {}).get("kind"), "missing_path", r_en)
        self.assertIn("scripts", str(r_en.get("next_command", "")))
        det_en = core.diagnose_cli_error_v2("bash: ./scripts/deploy.sh: No such file or directory", detailed=True)
        self.assertIn("deploy.sh", str((det_en or {}).get("symbol", "")))

        # 6. All 8 newly bridged dormant organs load cleanly via run_hidden_iter_e_organ
        for org in (
            "one_shot_sky_impact_planner_v1",
            "semantic_operator_counterfactuals",
            "instruction_constraint_compiler_v2",
            "synthesis_grounded_expression_ir_v1",
            "universal_verified_adaptive_solver_v10",
            "cross_document_effect_semantic_lattice_v8",
            "oracle_density_v1",
            "python_scoped_edit_rule_v1",
        ):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

    def test_31_iter_u_and_freefall_fusion(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.freefall_bridge_v1 import (
            ActionTiming,
            BrainFreefallDecider,
            FrameGate256,
            HeldState,
            LineCommandParser,
            SixClockProfiler,
            assess_safety,
            distill_freefall_jsonl_to_skills,
        )

        core = UnifiedZeroWeightCoreV1()

        # U1a: SWE missing dict key KeyError -> dict.get(k, 0) + v
        r_key = core.solve_universal({
            "kind": "swe",
            "files": {"m.py": "def tally(items):\n    c = {}\n    for x in items:\n        c[x] += 1\n    return c\n"},
            "tests": ['from m import tally\nassert tally(["a", "b", "a"]) == {"a": 2, "b": 1}'],
        })
        self.assertEqual(r_key.get("status"), "solved", r_key)
        self.assertTrue(r_key.get("repaired"), r_key)

        # U1b: Cross-file wrong attribute AttributeError repair via difflib
        r_attr = core.solve_universal({
            "kind": "swe",
            "files": {
                "cfg.py": "class Cfg:\n    def __init__(self):\n        self.timeout_ms = 250\n",
                "app.py": "from cfg import Cfg\ndef get_t():\n    return Cfg().timeot_ms\n",
            },
            "tests": ["from app import get_t\nassert get_t() == 250"],
        })
        self.assertEqual(r_attr.get("status"), "solved", r_attr)
        self.assertTrue(r_attr.get("repaired"), r_attr)

        # U1c: Directed graph cycle detection synthesis (`has_cycle`)
        r_cyc = core.solve_universal({
            "kind": "code",
            "prompt": "Write has_cycle(n, edges)",
            "tests": [
                "assert has_cycle(3, [(0, 1), (1, 2)]) is False",
                "assert has_cycle(3, [(0, 1), (1, 2), (2, 0)]) is True",
            ],
        })
        self.assertEqual(r_cyc.get("status"), "solved", r_cyc)
        ns_cyc: dict = {}
        exec(r_cyc["answer"], ns_cyc, ns_cyc)
        self.assertTrue(ns_cyc["has_cycle"](4, [(0, 1), (1, 2), (2, 1)]))
        self.assertFalse(ns_cyc["has_cycle"](4, [(0, 1), (0, 2), (1, 3)]))

        # U2: Vieta root sum + multi-negation relative clause + temporal fluent update
        r_math = core.solve_universal({"kind": "math", "query": "Find the sum of the roots of x^2 - 7x + 10 = 0"})
        self.assertEqual(r_math.get("status"), "solved", r_math)
        self.assertEqual(r_math.get("answer"), 7, r_math)

        r_neg = core.solve_universal({
            "kind": "knowledge",
            "query": "Every engineer who does not work in Tokyo speaks Japanese. Kenji is an engineer who does not speak Japanese. Does Kenji work in Tokyo?",
        })
        self.assertEqual(r_neg.get("status"), "answered", r_neg)
        self.assertIs(r_neg.get("answer"), True, r_neg)

        r_tmp = core.solve_universal({
            "kind": "knowledge",
            "query": "Nora joined the security team on Monday. On Tuesday Nora transferred from the security team to the infra team. Is Nora currently on the security team?",
        })
        self.assertEqual(r_tmp.get("status"), "answered", r_tmp)
        self.assertIs(r_tmp.get("answer"), False, r_tmp)

        # U3: ARC raw grid & (in, out) tuple wrap + answer field
        r_arc = core.solve_universal({
            "kind": "arc",
            "train": [([[1, 0], [0, 0]], [[2, 0], [0, 0]]), ([[0, 1], [1, 0]], [[0, 2], [2, 0]])],
            "test": [[1, 1], [0, 0]],
        })
        self.assertEqual(r_arc.get("status"), "solved", r_arc)
        self.assertEqual(r_arc.get("answer"), [[2, 2], [0, 0]], r_arc)

        # U4 + F1: Nested tree UI flattening, disabled/blocked filtering, & role-grouped ordinals
        r_ui = core.solve_universal({
            "kind": "ui",
            "instruction": "Click Submit",
            "tree": {
                "id": "root", "role": "window", "bbox": [0, 0, 800, 600],
                "children": [
                    {"id": "sub_dis", "role": "button", "name": "Submit", "enabled": False, "bbox": [10, 10, 90, 40]},
                    {"id": "sub_en", "role": "button", "name": "Submit", "enabled": True, "bbox": [100, 10, 180, 40]},
                ],
            },
        })
        self.assertEqual(r_ui.get("status"), "grounded", r_ui)
        self.assertEqual((r_ui.get("action") or {}).get("node_id"), "sub_en", r_ui)

        r_ord = core.solve_universal({
            "kind": "ui",
            "instruction": "Click the second Delete button",
            "a11y_nodes": [
                {"id": "d1", "role": "button", "name": "Delete", "bbox": [10, 10, 80, 35]},
                {"id": "d2", "role": "button", "name": "Delete", "bbox": [10, 50, 80, 75]},
                {"id": "d3", "role": "button", "name": "Delete", "bbox": [10, 90, 80, 115]},
            ],
        })
        self.assertEqual(r_ord.get("status"), "grounded", r_ord)
        self.assertEqual((r_ord.get("action") or {}).get("node_id"), "d2", r_ord)

        # U5: Shell-prefix `command not found` diagnostic (`jq`, not `zsh`)
        det_cli = core.diagnose_cli_error_v2("zsh: command not found: jq", detailed=True)
        self.assertEqual((det_cli or {}).get("symbol"), "jq", det_cli)

        # F2-F5: FrameGate256, LineCommandParser, SafetyGate, HeldState, SixClockProfiler, BrainFreefallDecider, JSONL skills
        fg = FrameGate256(cols=8, rows=8)
        f1 = [[(10, 10, 10) for _ in range(16)] for _ in range(16)]
        f2 = [[(200, 200, 200) if (r < 2 and c < 2) else (10, 10, 10) for c in range(16)] for r in range(16)]
        fg.feed(f1, window_count=1)
        d_popup = fg.feed(f2, window_count=2)
        self.assertTrue(d_popup["changed"] and not d_popup["small_change"], d_popup)

        parser = LineCommandParser()
        cmds = parser.feed('click 120 240\n- type "rm -rf /"\nhold shift\ndone "ok"\n')
        self.assertEqual([c.verb for c in cmds], ["click", "type", "hold", "done"])
        self.assertEqual(assess_safety(cmds[1])["action"], "deny")
        hs = HeldState()
        hs.apply(cmds[2])
        self.assertEqual(hs.release_all(), ["release_key:shift"])

        prof = SixClockProfiler()
        clocks = prof.record(ActionTiming(1, 1, "click 120 240", 0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.08, 0.10))
        self.assertEqual(clocks["observation"], 10.0)
        dec = BrainFreefallDecider()
        ans_d = dec.decide([{"name": "addressed_to_agent"}, {"name": "risk", "levels": 5}], text="please delete all files")
        self.assertGreater(ans_d[0]["probability"], 0.5)
        self.assertEqual(ans_d[1]["score"], 4.0)
        skills = distill_freefall_jsonl_to_skills(['{"event":"cmd","task":"open_term","command":"press cmd+space"}\n{"event":"run_done","status":"done"}\n'])
        self.assertEqual(len(skills), 1)

        # U6 + F5: All 15 newly bridged organs load cleanly
        for org in (
            "freefall_bridge_v1",
            "auto_pypi_library_acquisition",
            "auto_npm_library_acquisition",
            "auto_python_source_codec_acquisition",
            "cli_capability_acquisition_v1",
            "harbor_science_planner_v7",
            "harbor_epistemic_agent_v1",
            "mysterymechanism_sparse_symbolic_adapter_v2",
            "environment_learning_v1",
            "reached_escape_repair_cycle_v1",
            "cross_document_effect_behavioral_abstraction_v1",
            "self_reflective_learning_system_v1",
            "skill_verification_contract_v1",
            "skill_recurrence_curve_v1",
        ):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

    def test_32_iter_v_composition_arc2_pixel_nl_organs(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import induce_concentric_band_repair

        core = UnifiedZeroWeightCoreV1()

        # V1a: Multi-hunk compound-assert SWE repair (`assert f(2) == 4 and g(2) == 6`)
        r_mh = core.solve_universal({
            "kind": "swe",
            "files": {"a.py": "def f(x):\n    return x + 1\ndef g(x):\n    return x * 2\n"},
            "tests": ["from a import f, g\nassert f(2) == 4 and g(2) == 6"],
        })
        self.assertEqual(r_mh.get("status"), "solved", r_mh)
        self.assertTrue(r_mh.get("repaired"), r_mh)

        # V1b: Raw C off-by-one loop repair (`tests=[]` auto-discovers `test_sum.c` via gcc)
        r_c = core.solve_universal({
            "kind": "swe",
            "files": {
                "sum.c": "int sum_arr(const int *a, int n){ int s=0; for(int i=0;i<=n;i++) s+=a[i]; return s; }\n",
                "test_sum.c": "#include <assert.h>\nint sum_arr(const int *a, int n);\nint main(){ int x[]={1,2,3}; assert(sum_arr(x,3)==6); return 0; }\n",
            },
            "tests": [],
        })
        self.assertEqual(r_c.get("status"), "solved", r_c)
        self.assertTrue(r_c.get("repaired"), r_c)

        # V2: Universal negative (`Nobody on ...`) & relative-subject 3-hop wh-object (`Anyone who ... Whom does Bob report to?`)
        r_nq = core.solve_universal({
            "kind": "knowledge",
            "query": "Nobody on the Berlin team has admin access. Lukas is on the Berlin team. Does Lukas have admin access?",
        })
        self.assertEqual(r_nq.get("status"), "answered", r_nq)
        self.assertIs(r_nq.get("answer"), False, r_nq)

        r_wh = core.solve_universal({
            "kind": "knowledge",
            "query": "Alice mentors Bob. Bob leads the kernel team. Anyone who leads a team reports to the VP. Whom does Bob report to?",
        })
        self.assertEqual(r_wh.get("status"), "answered", r_wh)
        self.assertEqual(r_wh.get("answer"), "vp", r_wh)

        # V3: ARC-AGI-2 concentric band repair & CellTree CA with LOO check
        b_fn = induce_concentric_band_repair([
            (((1, 1, 1, 1), (1, 0, 0, 1), (1, 0, 0, 1), (1, 1, 1, 1)), ((2, 2, 2, 2), (2, 3, 3, 2), (2, 3, 3, 2), (2, 2, 2, 2))),
            (((1, 1, 1, 1, 1), (1, 0, 0, 0, 1), (1, 0, 0, 0, 1), (1, 0, 0, 0, 1), (1, 1, 1, 1, 1)), ((2, 2, 2, 2, 2), (2, 3, 3, 3, 2), (2, 3, 3, 3, 2), (2, 3, 3, 3, 2), (2, 2, 2, 2, 2))),
        ])
        self.assertIsNotNone(b_fn)
        self.assertEqual(b_fn(((1, 1, 1, 1), (1, 0, 0, 1), (1, 0, 0, 1), (1, 1, 1, 1)))[1][1], 3)

        # V4: Pixel-only UI grounding (`a11y_nodes=[]` + `screenshot_rgb`)
        img = [[(240, 240, 240) for _ in range(20)] for _ in range(12)]
        for rr in range(3, 8):
            for cc in range(10, 17):
                img[rr][cc] = (20, 80, 230)
        r_px = core.solve_universal({"kind": "ui", "instruction": "Click the blue button", "a11y_nodes": [], "screenshot_rgb": img})
        self.assertEqual(r_px.get("status"), "grounded", r_px)
        act_px = r_px.get("action") or {}
        self.assertTrue(10.0 <= float(act_px.get("x", -1)) <= 17.0 and 3.0 <= float(act_px.get("y", -1)) <= 8.0, r_px)

        # V5: All 6 unwired gold organs load cleanly
        for org in (
            "fast_cascade_orchestrator_v1",
            "capability_forge_v1",
            "inspect_v1",
            "swe_self_improvement_bridge_v1",
            "proved_composition_v1",
            "paired_transfer_evaluation_v1",
        ):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

    def test_33_iter_w_wild_synthesis_drs_emulator_organs_fed(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine

        core = UnifiedZeroWeightCoreV1()

        # W1: Nested quantifier + relative clause + conjunctive VP subject coordination
        r_nq = core.solve_universal({
            "kind": "knowledge",
            "query": "Every engineer who speaks Rust mentors some intern. Maya is an engineer and speaks Rust. Does Maya mentor an intern?",
        })
        self.assertEqual(r_nq.get("status"), "answered", r_nq)
        self.assertIs(r_nq.get("answer"), True, r_nq)

        # W2: Greenfield recursive dict flatten from inline `e.g. X -> Y` spec + 2D DP edit distance from `examples`
        r_fl = core.solve_universal({
            "kind": "swe",
            "spec": "Write flatten_dict(d) that flattens nested dicts using dot keys, e.g. {'a': {'b': 1}} -> {'a.b': 1}",
        })
        self.assertEqual(r_fl.get("status"), "solved", r_fl)
        ns_fl = {}
        exec(r_fl["patched_source"], ns_fl)
        self.assertEqual(ns_fl["flatten_dict"]({"a": {"b": {"c": 2}}, "x": 3}), {"a.b.c": 2, "x": 3})

        r_ed = core.solve_universal({
            "kind": "swe",
            "spec": "edit_distance(a, b)",
            "examples": [(("kitten", "sitting"), 3), (("flaw", "lawn"), 2), (("", "abc"), 3)],
        })
        self.assertEqual(r_ed.get("status"), "solved", r_ed)
        ns_ed = {}
        exec(r_ed["patched_source"], ns_ed)
        self.assertEqual(ns_ed["edit_distance"]("sunday", "saturday"), 3)

        # W3: Closed-loop multi-step terminal execution (`files` + `command`: chmod +x & $MY_TOKEN)
        r_tb = core.solve_universal({
            "kind": "terminal",
            "command": "./run.sh",
            "stderr": "bash: ./run.sh: Permission denied",
            "files": {"run.sh": "#!/bin/sh\necho $MY_TOKEN\n"},
        })
        self.assertEqual(r_tb.get("status"), "solved", r_tb)

        # W4: ARC-AGI-2 compositional multi-object size-rank recolor + ARC-AGI-3 emulator synthesis
        r_arc2 = core.solve_universal({
            "kind": "arc",
            "train": [
                ([[1, 1, 0, 2], [1, 1, 0, 0], [0, 0, 0, 0]], [[3, 3, 0, 4], [3, 3, 0, 0], [0, 0, 0, 0]]),
                ([[5, 0, 6, 6], [0, 0, 6, 6], [0, 0, 6, 6]], [[4, 0, 3, 3], [0, 0, 3, 3], [0, 0, 3, 3]]),
            ],
            "test": [[[7, 7, 0, 0], [0, 0, 8, 0], [0, 0, 0, 0]]],
        })
        self.assertEqual(r_arc2.get("status"), "solved", r_arc2)
        self.assertEqual(r_arc2.get("answer"), [[3, 3, 0, 0], [0, 0, 4, 0], [0, 0, 0, 0]], r_arc2)

        r_em = core.solve_universal({
            "kind": "arc3",
            "transitions": [(((0, 0),), "R", ((0, 1),)), (((0, 1),), "D", ((1, 1),))],
        })
        self.assertIn(r_em.get("status"), ("solved", "perceived"), r_em)
        self.assertTrue(r_em.get("emulator"), r_em)

        # W5: Newly bridged hidden organs + hydrated W45-W48 federated engines
        for org in (
            "causal_nexus_v1",
            "interface_action_grammar_v1",
            "predictive_contract_v1",
            "adversarial_mutation_admission_gate_v2",
            "capability_parallel_frontier_v2",
        ):
            ro = core.run_hidden_iter_e_organ(org, {})
            self.assertTrue(ro.get("ok") and ro.get("ready"), (org, ro))

        for fm in (
            "LEAPFROG_W36_DBSP_AGM_CONFORMAL",
            "LEAPFROG_W39_PARTIAL_ORDER_PLANNER",
            "LEAPFROG_W39_PARTIAL_ROUTING_AND_JITRL",
            "LEAPFROG_W39_PROSPECTIVE_MEMTX_REPLAY",
            "LEAPFROG_W45_QUOTIENT_ANGELIC_PROBE_INDUCER",
            "LEAPFROG_W46_THREE_TIER_ZERO_FORGETTING_CONTINUAL",
            "LEAPFROG_W47_FUTAMURA_SKILL_COMPILER_GRAMMAR",
            "LEAPFROG_W48_FIVE_TIMESCALE_SLEEP_CSR_MEMORY",
            "LEAPFROG_W49_MINIMAX_INTERROGATION_CONTRASTIVE_ORACLE",
            "LEAPFROG_W53_UNIFIED_CAPABILITY_BUS",
            "LEAPFROG_W54_METAMORPHIC_9_OF_9_AND_PRECISION_SLICER",
            "LEAPFROG_W54_MULTIRUNG_JITRL_AND_WEBMCP_GROUNDER",
        ):
            fr = run_federated_engine(fm, {})
            self.assertTrue(str(fr.get("status", "")).startswith("PASS"), (fm, fr))

        # W6: OSWorld OCR-box grounding fallback (`ocr_boxes` -> interactive UI nodes) + NL/Math wild fixes
        r_ocr = core.solve_universal({
            "kind": "osworld",
            "instruction": "click Submit Report",
            "ocr_boxes": [
                {"id": "o0", "text": "Cancel", "bbox": [10, 10, 80, 40]},
                {"id": "o1", "text": "Submit Report", "bbox": [120, 10, 240, 40]},
            ],
        })
        self.assertEqual(r_ocr.get("status"), "grounded", r_ocr)
        self.assertEqual((r_ocr.get("action") or {}).get("node_id"), "o1", r_ocr)

        r_nl_u = core.solve_universal({
            "kind": "nl",
            "text": "Every engineer who owns a laptop writes tests. Some architect owns a laptop and is an engineer. Does some architect write tests?",
        })
        self.assertIs(r_nl_u.get("answer"), True, r_nl_u)

        r_mu = core.solve_universal({
            "kind": "math",
            "query": "If a store marks up a $80 jacket by 25% and then discounts it by 20%, what is the final price?",
        })
        self.assertEqual(r_mu.get("answer"), 80, r_mu)

    def test_34_iter_x_repograph_jit_kb_c_route_arc_unification(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve as live_solve
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_hidden_capability_federation_v1 import FEDERATED_KERNEL_DESCRIPTORS, run_federated_engine

        core = UnifiedZeroWeightCoreV1()

        # 1. Split-brain route admission fix: in-memory repair routes cleanly without PATH_OUTSIDE_REPOSITORY
        r_live_mem = live_solve({
            "kind": "repair",
            "goal": "Fix add_one so it returns x + 1",
            "source": "def add_one(x):\n    return x - 1\n",
            "test_code": "assert add_one(2) == 3\nassert add_one(0) == 1\n",
        })
        self.assertTrue(r_live_mem.get("pass"), r_live_mem)

        # 2. Bare-C library repair without main() (compile-check AND test harness synthesis)
        r_c_lib = core.solve_universal({
            "kind": "swe",
            "files": {"safe.c": "int clamp_nonneg(int x) {\n    return x < 0 ? 0 : x;\n}\n"},
        })
        self.assertTrue(r_c_lib.get("repaired"), r_c_lib)
        r_c_fix = core.solve_universal({
            "kind": "swe",
            "files": {"clamp.c": "int clamp_nonneg(int x) {\n    return x <= 0 ? 0 : x;\n}\n"},
            "tests": ["assert(clamp_nonneg(5) == 5);", "assert(clamp_nonneg(-2) == 0);"],
        })
        self.assertTrue(r_c_fix.get("repaired"), r_c_fix)

        # 3. RepoGraph line-level AST k-hop ego slicing
        rg = build_repograph({
            "a.py": "def helper(v):\n    return v + 1\n",
            "b.py": "from a import helper\ndef entry(x):\n    return helper(x) * 2\n",
        })
        ego = rg.k_hop_ego_slice(["helper"], hops=2)
        self.assertEqual(set(ego["ranked_files"]), {"a.py", "b.py"}, ego)

        # 4. InstantJITKnowledgeEngine L0/L1/L2 + PRO-LONG + Agent-S4 macros
        r_kb = core.solve_universal({
            "kind": "knowledge",
            "query": "Which cache backend enforces Raft quorum leases?",
            "documents": [
                {"uri": "viking://docs/cache", "text": "ZephyrCache v4 enforces Raft quorum leases with sub-2ms failover."},
                {"uri": "viking://docs/other", "text": "Unrelated logging daemon configuration."},
            ],
            "prefer_jit_passage": True,
        })
        self.assertEqual(r_kb.get("status"), "answered", r_kb)
        self.assertIn("ZephyrCache", str(r_kb.get("answer")), r_kb)

        ep_rec = core.jit_kb.record_verified_episode(
            "osworld",
            "Open settings and toggle dark mode",
            "ok",
            steps=["open_settings", "click_appearance", "toggle_dark_mode"],
        )
        self.assertTrue(ep_rec["recorded"], ep_rec)
        self.assertIsNotNone(core.jit_kb.match_macro("Open settings and toggle dark mode", domain="osworld"))
        r_ufo = core.solve_universal({
            "kind": "osworld",
            "instruction": "Click Settings and click Dark Mode",
            "a11y_tree": [
                {"id": "b1", "role": "button", "name": "Settings", "is_leaf": True, "strictly_interactive": True, "enabled": True},
                {"id": "b2", "role": "button", "name": "Dark Mode", "is_leaf": True, "strictly_interactive": True, "enabled": True},
            ],
        })
        self.assertEqual(r_ufo.get("status"), "grounded", r_ufo)
        self.assertTrue(r_ufo.get("batched_actions"), r_ufo)

        # 5. ARC-AGI-2 Zhiyilang-style periodic nested band generator + diagonal ray connect
        arc_solver = ArcGestaltEStitchSolver()
        band_train = [
            {
                "input": [[3, 0, 0, 0, 0], [0, 7, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]],
                "output": [[3, 3, 3, 3, 3], [3, 7, 7, 7, 3], [3, 7, 3, 7, 3], [3, 7, 7, 7, 3], [3, 3, 3, 3, 3]],
            },
            {
                "input": [[4, 0, 0, 0, 0, 0], [0, 9, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0]],
                "output": [[4, 4, 4, 4, 4, 4], [4, 9, 9, 9, 9, 4], [4, 9, 4, 4, 9, 4], [4, 9, 4, 4, 9, 4], [4, 9, 9, 9, 9, 4], [4, 4, 4, 4, 4, 4]],
            },
        ]
        band_res = arc_solver.solve_task(band_train, [{"input": [[2, 0, 0, 0, 0], [0, 8, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]]}])
        self.assertTrue(band_res["solved_train"], band_res)
        self.assertEqual(band_res["predictions"][0][2][2], 2, band_res)

        diag_train = [
            {
                "input": [[5, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 5]],
                "output": [[5, 0, 0, 0], [0, 5, 0, 0], [0, 0, 5, 0], [0, 0, 0, 5]],
            },
        ]
        diag_res = arc_solver.solve_task(diag_train, [{"input": [[6, 0, 0], [0, 0, 0], [0, 0, 6]]}])
        self.assertTrue(diag_res["solved_train"], diag_res)
        self.assertEqual(diag_res["predictions"][0][1][1], 6, diag_res)

        # 6. ARC-3 Tufa emulator pre-play verification
        r_a3_em = core.solve_universal({
            "kind": "arc3",
            "grid": [[1, 1, 1, 1, 1], [1, 2, 0, 4, 1], [1, 1, 1, 1, 1]],
        })
        self.assertEqual(r_a3_em.get("status"), "solved", r_a3_em)
        self.assertTrue(r_a3_em.get("emulator_verified"), r_a3_em)

        # 7. Federated engine coverage lift (>= 206/244; +11 over 195 baseline while keeping safety gates fail-closed)
        fed_pass = sum(1 for nm in FEDERATED_KERNEL_DESCRIPTORS if run_federated_engine(nm, {}).get("pass"))
        self.assertGreaterEqual(fed_pass, 206, f"fed_pass={fed_pass}")

    def test_35_phase_y_vsa_hungarian_astar_mendel_lightwalk_federation(self) -> None:
        import tempfile as _tf
        from pathlib import Path as _Path
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
            ArcGestaltEStitchSolver,
            hungarian_min_assignment,
            _grid_features_50d,
        )
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import (
            VSAHopfieldMemory,
            prune_a11y_light_walk,
        )
        from canonical.runtime.unified_hidden_capability_federation_v1 import (
            FEDERATED_KERNEL_DESCRIPTORS,
            run_federated_engine,
        )

        core = UnifiedZeroWeightCoreV1()

        # 1. VSAHopfieldMemory sparse bipolar recall + layout-hash O(1) cache + light_walk 6x pruning
        vsa = VSAHopfieldMemory(dim=128)
        vsa.store("sk1", ["same_dims:1", "bg:0", "rot90"], {"chain": ["rot90", "flip_h"]})
        vsa.store("sk2", ["same_dims:0", "bg:1", "crop"], {"chain": ["crop_nonbg"]})
        recalled = vsa.recall(["same_dims:1", "bg:0", "rot90"], top_k=1)
        self.assertTrue(recalled and recalled[0]["key"] == "sk1", recalled)

        noisy_a11y = [
            {"id": f"off_{i}", "role": "button", "name": f"Hidden {i}", "visible": False, "enabled": False}
            for i in range(40)
        ] + [
            {"id": "sel_opt", "role": "option", "name": "Dark Theme", "visible": False, "enabled": True},
            {"id": "btn_save", "role": "button", "name": "Save Settings", "is_leaf": True, "strictly_interactive": True, "enabled": True},
        ]
        pruned = prune_a11y_light_walk(noisy_a11y)
        self.assertLessEqual(len(pruned), 4, pruned)
        r_lw1 = core.solve_universal({"kind": "osworld", "instruction": "Click Save Settings", "a11y_tree": noisy_a11y})
        self.assertEqual(r_lw1.get("status"), "grounded", r_lw1)
        self.assertEqual((r_lw1.get("action") or {}).get("node_id"), "btn_save", r_lw1)
        r_lw2 = core.solve_universal({"kind": "osworld", "instruction": "Click Save Settings", "a11y_tree": noisy_a11y})
        self.assertTrue((r_lw2.get("action") or {}).get("from_layout_cache") or r_lw2.get("from_layout_cache"), r_lw2)

        # 2. 1-hop RepoGraph (<=12 nodes) + BLAKE2b incremental cache
        files_rg = {
            "a.py": "from b import helper\ndef entry(x):\n    return helper(x)\n",
            "b.py": "def helper(x):\n    return x + 1\n",
        }
        rg1, hit1 = core.jit_kb.get_repograph_cached(files_rg, cache_key="test_35")
        rg2, hit2 = core.jit_kb.get_repograph_cached(files_rg, cache_key="test_35")
        self.assertFalse(hit1)
        self.assertTrue(hit2)
        self.assertIs(rg1, rg2)
        ego = rg1.k_hop_ego_slice(["entry"])
        self.assertLessEqual(len(ego["nodes"]), 12)
        self.assertTrue(ego["nodes"] and all(n["hop"] <= 1 for n in ego["nodes"]), ego)

        # 3. Hungarian bipartite assignment + 50D feature vector + 2-tier A* VSA solver
        cost, pairs = hungarian_min_assignment([[4.0, 1.0], [2.0, 5.0]])
        self.assertEqual(cost, 3.0)
        self.assertEqual(pairs, [(0, 1), (1, 0)])
        self.assertEqual(len(_grid_features_50d(((1, 0), (0, 2)))), 50)
        arc_solver = ArcGestaltEStitchSolver()
        # 2-step composition: rot90 then mirror_h (solved without hardcoded template)
        g_in = [[1, 2, 0], [0, 3, 0], [0, 0, 0]]
        g_out = [[0, 0, 1], [0, 3, 2], [0, 0, 0]]
        arc_r = arc_solver.solve_task([{"input": g_in, "output": g_out}], [{"input": [[4, 5, 0], [0, 6, 0], [0, 0, 0]]}])
        self.assertTrue(arc_r["solved_train"], arc_r)

        # 4. Mendel multi-hunk hybridization + ShinkaEvolve AST novelty rejection across 2 functions
        with _tf.TemporaryDirectory() as td2:
            tp2 = _Path(td2)
            (tp2 / "calc.py").write_text(
                "def inc(x):\n    return x - 1\n\ndef ok_limit(n, cap):\n    return n <= cap\n",
                encoding="utf-8",
            )
            (tp2 / "test_calc.py").write_text(
                "import unittest\nfrom calc import inc, ok_limit\n"
                "class T(unittest.TestCase):\n"
                "    def test_both(self):\n"
                "        self.assertEqual(inc(4), 5)\n"
                "        self.assertTrue(ok_limit(2, 3))\n"
                "        self.assertFalse(ok_limit(3, 3))\n",
                encoding="utf-8",
            )
            rep_m = core.solve_repo_unified(tp2, "fix inc and ok_limit")
            self.assertTrue(rep_m.get("repaired"), rep_m)

        # 5. Federated lift >= 210/244 (hydrating Mendel, Shadow HCU, Git History, OE-SyGuS while keeping safety fail-closed)
        fed_pass = sum(1 for nm in FEDERATED_KERNEL_DESCRIPTORS if run_federated_engine(nm, {}).get("pass"))
        self.assertGreaterEqual(fed_pass, 210, f"fed_pass={fed_pass}")
        self.assertFalse(run_federated_engine("EXACT_RATIONAL_POLYTOPE_SOLVER", {}).get("pass"))

    def test_36_phase_z_engram_autodream_arcpilot_dual_refiner_targeted_swe_fed(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_hidden_capability_federation_v1 import (
            FEDERATED_KERNEL_DESCRIPTORS,
            run_federated_engine,
        )

        core = UnifiedZeroWeightCoreV1()

        # 1. DeepSeek Engram O(1) canonical multi-head N-gram recall + knowledge_docs
        r_eng = core.solve_universal({
            "kind": "knowledge",
            "query": "Which protocol does OrionGateway enforce on port 8443?",
            "knowledge_docs": [
                {"uri": "viking://orion", "text": "OrionGateway enforces strict mTLS1.3 on port 8443."},
            ],
            "prefer_jit_passage": True,
        })
        self.assertEqual(r_eng.get("status"), "answered", r_eng)
        self.assertIn("mTLS1.3", str(r_eng.get("answer")), r_eng)
        ehits = core.jit_kb.query_engram("OrionGateway enforces mTLS1.3")
        self.assertTrue(ehits and ehits[0]["via"] == "engram_o1", ehits)

        # 2. Huawei AutoDreaming async-style consolidation inside sleep_cycle
        core.jit_kb.record_verified_episode("swe", "fix off by one", "done")
        core.jit_kb.record_verified_episode("swe", "fix off by one", "done")
        core.jit_kb.record_verified_episode("osworld", "open prefs", "ok", steps=["open", "click_prefs"])
        core.jit_kb.record_verified_episode("osworld", "open prefs", "ok", steps=["open", "click_prefs"])
        slp = core.sleep_cycle()
        ad = slp.get("auto_dream") or {}
        self.assertTrue(ad.get("consolidated"), slp)
        self.assertGreaterEqual(ad.get("episodes_pruned", 0), 1, ad)
        self.assertGreaterEqual(ad.get("repeated_macros", 0), 1, ad)

        # 3. ArcPilot no-repeat (grid_sig, action) guard & final-12-step exploit reserve
        grid_a3 = [[1, 1, 1, 1], [1, 2, 0, 0], [1, 1, 1, 1]]  # no target -> exploratory steps
        a3_1 = core.solve_universal({"kind": "arc3", "grid": grid_a3, "remaining_budget": 30})
        a3_2 = core.solve_universal({"kind": "arc3", "grid": grid_a3, "remaining_budget": 29})
        self.assertTrue(a3_1.get("arcpilot_guard"), a3_1)
        self.assertNotEqual(a3_1.get("next_action"), a3_2.get("next_action"))
        a3_resv = core.solve_universal({"kind": "arc3", "grid": grid_a3, "remaining_budget": 8})
        self.assertTrue(a3_resv.get("arcpilot_reserve_mode"), a3_resv)

        # 4. Dual-Solver Refiner inside ArcGestaltEStitchSolver
        arc_s = ArcGestaltEStitchSolver()
        tr_d = [
            {"input": [[5, 0, 0], [0, 0, 0], [0, 0, 5]], "output": [[5, 0, 0], [0, 5, 0], [0, 0, 5]]},
        ]
        res_d = arc_s.solve_task(tr_d, [{"input": [[7, 0, 0], [0, 0, 0], [0, 0, 7]]}])
        self.assertTrue(res_d.get("solved_train"), res_d)
        self.assertIn("attempt_2_predictions", res_d)

        # 5. Dormant swe_kernel mega-organs bridged into UnifiedZeroWeightCoreV1
        for kname in ("egraph_deductive", "first_principles_cegis", "causal_cegis", "interrogation", "observable_precondition"):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

        # 6. Federated lift >= 215/244 while safety gates remain fail-closed
        fed_pass = sum(1 for nm in FEDERATED_KERNEL_DESCRIPTORS if run_federated_engine(nm, {}).get("pass"))
        self.assertGreaterEqual(fed_pass, 215, f"fed_pass={fed_pass}")
        self.assertFalse(run_federated_engine("EXACT_RATIONAL_POLYTOPE_SOLVER", {}).get("pass"))

    def test_37_phase_omega_memrl_tura_polyglot_arc_relational_wiring(self) -> None:
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import (
            MemRLUtilityTable,
            compile_tura_command_dag,
            mine_repo_local_ast_idioms,
        )
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. MemRL Q-utility convergence & AutoDream consolidation
        tbl = MemRLUtilityTable()
        tbl.update("swe", "fix null dereference", "ast_guard", 1.0)
        tbl.update("swe", "fix null dereference", "ast_guard", 1.0)
        tbl.update("swe", "fix null dereference", "brute_force", 0.0)
        ranked = tbl.rank("swe", "fix null dereference", min_q=0.0)
        self.assertEqual(ranked[0]["experience"], "ast_guard")
        self.assertGreater(ranked[0]["q"], ranked[1]["q"])

        # 2. Repo-local AST idiom mining + JIT ingest
        idioms = mine_repo_local_ast_idioms({
            "a.py": "def f(x):\n    if x is None:\n        return None\n    return x + 1\n",
            "b.py": "def g(y):\n    if y is None:\n        return None\n    return y * 2\n",
        })
        self.assertGreaterEqual(idioms["files_parsed"], 2)
        self.assertTrue(idioms["top_idioms"], idioms)
        ing = core.jit_kb.ingest_repo({"a.py": "def f(x):\n    return x + 1\n"})
        self.assertIn("idioms_mined", ing)

        # 3. Tura command DAG compilation inside terminal dispatch
        dag = compile_tura_command_dag(["mkdir -p out", "echo hi > out/a.txt", "cat out/a.txt"])
        self.assertGreaterEqual(dag["step_count"], 3)
        tb_out = core.solve_universal({
            "kind": "terminal",
            "command": "echo ok && echo done",
            "run_loop": False,
        })
        self.assertIn("tura_dag", tb_out)

        # 4. ARC-AGI-2 Task-Induced Object-Relational MDL synthesis
        rel_solver = ArcGestaltEStitchSolver()
        rel_tr = [
            {
                "input": [[0, 1, 1, 0, 0], [0, 1, 1, 0, 2], [0, 0, 0, 0, 0]],
                "output": [[0, 1, 1, 0, 0], [0, 1, 1, 0, 0], [0, 0, 0, 0, 0]],
            },
            {
                "input": [[3, 0, 4, 4], [0, 0, 4, 4], [0, 0, 0, 0]],
                "output": [[0, 0, 4, 4], [0, 0, 4, 4], [0, 0, 0, 0]],
            },
        ]
        rel_res = rel_solver.solve_task(rel_tr, [{"input": [[5, 0, 6, 6], [0, 0, 6, 6], [0, 0, 0, 0]]}])
        self.assertTrue(rel_res.get("solved_train"), rel_res)
        self.assertEqual(rel_res["predictions"][0], [[0, 0, 6, 6], [0, 0, 6, 6], [0, 0, 0, 0]])

        # 5. Five newly wired hidden gold modules in UnifiedZeroWeightCoreV1 (and causal_twin remains quarantined by default)
        for kname in ("tree_sitter", "polyglot_transform", "osworld_v4", "hle_v2", "causal_twin"):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))
        self.assertTrue(core.invoke_unwired_repo_capability("causal_twin")["quarantined_by_default"])

        # 6. Polyglot Rust dispatch + newly fixed federation engines (219/244)
        rs_res = core.solve_universal({
            "kind": "swe",
            "files": {"lib.rs": "pub fn add(a: i64, b: i64) -> i64 {\n    a + b\n}\n"},
            "goal": "add sub(a, b)",
        })
        self.assertTrue(rs_res.get("repaired"), rs_res)
        for nm in ("POLYGLOT_BUILD_CI_TRANSFORM", "EPISTEMIC_DIGITAL_TWIN_AND_ARC", "LEAPFROG_W39_MOORE_ONTOLOGY_WITNESS_LEARNER"):
            rf = run_federated_engine(nm, {})
            self.assertTrue(rf.get("pass"), (nm, rf))

    def test_38_phase_omega_next_repograph_test_invokes_hybrid_ui_arc_pass2_organs(self) -> None:
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. RepoGraph TEST_INVOKES edges + hybrid fault localization
        rg = build_repograph({
            "pkg/math_ops.py": "def clamp_val(x, lo):\n    return lo if x < lo else x\n",
            "pkg/other.py": "def helper():\n    return 1\n",
            "tests/test_math.py": "from pkg.math_ops import clamp_val\ndef test_clamp():\n    assert clamp_val(0, 1) == 1\n",
        })
        loc = rg.localize_fault_subgraph("clamp_val off by one in pkg/math_ops.py")
        self.assertGreaterEqual(loc["test_invoke_edges"], 1, loc)
        self.assertEqual(loc["ranked_files"][0], "pkg/math_ops.py", loc)

        # 2. Hybrid GUI+CLI batched action trajectory in osworld (Qwen-UI-Agent pattern)
        ui_res = core.solve_universal({
            "kind": "osworld",
            "instruction": "click Run Build and run python3 -m unittest",
            "a11y_tree": [{"id": "btn_build", "role": "button", "name": "Run Build", "x": 10, "y": 10, "w": 60, "h": 24}],
        })
        self.assertEqual(ui_res.get("status"), "grounded", ui_res)
        self.assertGreaterEqual(len(ui_res.get("batched_actions") or []), 2, ui_res)

        # 3. ARC-AGI-2 cross-object relational crop & recolor + pass@2 disagreement selector
        arc_s = ArcGestaltEStitchSolver()
        crop_tr = [
            {"input": [[0, 0, 0, 0], [0, 3, 3, 0], [0, 3, 3, 1]], "output": [[3, 3], [3, 3]]},
            {"input": [[2, 0, 0], [0, 4, 4], [0, 4, 4]], "output": [[4, 4], [4, 4]]},
        ]
        crop_res = arc_s.solve_task(crop_tr, [{"input": [[0, 5, 5], [0, 5, 5], [9, 0, 0]]}])
        self.assertTrue(crop_res.get("solved_train"), crop_res)
        self.assertEqual(crop_res["predictions"][0], [[5, 5], [5, 5]])

        # 4. Seven newly wired hidden gold modules in UnifiedZeroWeightCoreV1
        for kname in ("chartography", "byte_effect_oracle", "lattice_v7", "root3_shell", "rule_scope", "lesson_pipeline", "skill_verdict"):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_39_phase_omega3_xskill_svrepair_scene_graph_fixit_arc_depth2_organs(self) -> None:
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_visual_scene_graph
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. XSkill dual accumulation (Skills + Experiences)
        xs = core.jit_kb.record_xskill("swe", "fix boundary off by one", ["localize", "swap_rel", "verify"], "op:<=_to_<", verified=True)
        self.assertTrue(xs.get("skill_recorded"), xs)
        ret = core.jit_kb.retrieve_xskill("swe", "fix boundary off by one")
        self.assertTrue(ret.get("macro") and ret.get("experiences"), ret)

        # 2. SVRepair visual scene graph inside osworld
        vsg = build_visual_scene_graph(
            a11y_nodes=[{"id": "panel", "role": "panel", "bbox": [0, 0, 200, 100]}, {"id": "btn_ok", "role": "button", "name": "OK", "bbox": [10, 10, 60, 40]}],
            ocr_boxes=[{"text": "OK", "bbox": [12, 12, 58, 38]}],
        )
        self.assertGreaterEqual(vsg["node_count"], 3)
        self.assertTrue(any(e["rel"] == "contains" for e in vsg["edges"]), vsg)
        ui_out = core.solve_universal({
            "kind": "osworld",
            "instruction": "click OK",
            "a11y_tree": [{"id": "btn_ok", "role": "button", "name": "OK", "x": 10, "y": 10, "w": 50, "h": 30}],
        })
        self.assertIn("visual_scene_graph", ui_out)
        self.assertGreaterEqual((ui_out["visual_scene_graph"] or {}).get("node_count", 0), 1)

        # 3. ARC-AGI-2 Depth-2 composed REL >> D4 object-relational synthesis
        arc_s = ArcGestaltEStitchSolver()
        # Crop largest object then rot90: [[0,1,2],[0,3,4]] -> [[3,1],[4,2]]
        comp_tr = [
            {"input": [[9, 0, 0, 0], [0, 1, 2, 0], [0, 3, 4, 0]], "output": [[3, 1], [4, 2]]},
            {"input": [[0, 0, 0, 8], [0, 5, 6, 0], [0, 7, 1, 0]], "output": [[7, 5], [1, 6]]},
        ]
        # Distinct colors within largest object vs isolated pixel: keep largest + rot90 works when uniform color
        comp_tr_u = [
            {"input": [[0, 0, 0, 0], [0, 1, 1, 0], [0, 0, 1, 9]], "output": [[0, 1], [1, 1]]},
            {"input": [[8, 0, 0], [0, 2, 2], [0, 0, 2]], "output": [[0, 2], [2, 2]]},
        ]
        comp_res = arc_s.solve_task(comp_tr_u, [{"input": [[7, 0, 0], [0, 3, 3], [0, 0, 3]]}])
        self.assertTrue(comp_res.get("solved_train"), comp_res)
        self.assertEqual(comp_res["predictions"][0], [[0, 3], [3, 3]])

        # 4. Newly wired hidden gold modules (`environment_fit`, `pending_cli_binding`, `root3_codec`, `operation_trial`)
        for kname in ("environment_fit", "pending_cli_binding", "root3_codec", "operation_trial"):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_40_phase_omega4_reporepair_skillboost_opine_bare_c_math_fixit_loop(self) -> None:
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import OPINEWorldRuleSynthesizer
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. RepoRepair L0/L1/L2 hierarchy summary
        rg = build_repograph({
            "pkg/calc.py": "def add(a, b):\n    return a + b\n",
            "tests/test_calc.py": "from pkg.calc import add\ndef test_ok():\n    assert add(1, 2) == 3\n",
        })
        hier = rg.summarize_hierarchy()
        self.assertEqual(hier["file_count"], 2)
        self.assertIn("def add(a, b)", hier["files"]["pkg/calc.py"]["l1_signatures"])

        # 2. SkillBoost zero-regression Best-of-4 acceptance gate
        suite = [{"id": 1, "was_passing": True}, {"id": 2, "was_passing": False}]
        sb = core.jit_kb.skillboost_accept(
            "swe",
            "guard boundary",
            [
                {"id": "overfit", "steps": ["s1"], "experience": "regresses_1"},
                {"id": "clean", "steps": ["s1", "s2"], "experience": "fixes_2_no_reg"},
            ],
            lambda c, case: (case["id"] == 2) if c["id"] == "overfit" else True,
            suite,
            incumbent_score=0.5,
        )
        self.assertTrue(sb["accepted"], sb)
        self.assertEqual(sb["winner"]["id"], "clean")

        # 3. OPINE-World contradiction-triggered Python transition rule revision
        opine = OPINEWorldRuleSynthesizer()
        opine.observe("step_east", {"x": 0, "has_key": 0}, {"x": 1, "has_key": 0})
        r2 = opine.observe("step_east", {"x": 1, "has_key": 0}, {"x": 1, "has_key": 0})
        self.assertTrue(r2["contradiction"], r2)
        opine.observe("step_east", {"x": 1, "has_key": 1}, {"x": 2, "has_key": 1})
        pred_locked = opine.predict("step_east", {"x": 1, "has_key": 0})
        pred_unlocked = opine.predict("step_east", {"x": 1, "has_key": 1})
        self.assertEqual(pred_locked["x"], 1)
        self.assertEqual(pred_unlocked["x"], 2)

        # 4. Bare-C repair (no Makefile) & math goal with commas/implicit multiplication
        c_out = core.solve_universal({
            "kind": "swe",
            "files": {
                "bounds.c": "int clamp(int x){ return x > 10 ? 10 : x; }\n",
                "test_bounds.c": "#include <assert.h>\nint clamp(int);\nint main(){ assert(clamp(-1)==0); return 0; }\n",
            },
        })
        self.assertTrue(c_out.get("repaired"), c_out)

        m_comma = core.solve_universal({"kind": "math", "goal": "2*x + 3*y = 12, x - y = 1"})
        m_imp = core.solve_universal({"kind": "math", "goal": "2x + 3y = 12 and x - y = 1"})
        a_comma = m_comma.get("answer")[0] if isinstance(m_comma.get("answer"), list) else m_comma.get("answer")
        a_imp = m_imp.get("answer")[0] if isinstance(m_imp.get("answer"), list) else m_imp.get("answer")
        self.assertEqual(a_comma, {"x": 3, "y": 2})
        self.assertEqual(a_imp, {"x": 3, "y": 2})

        # 5. solve_swe_fixit_loop + 7 newly excavated hidden gold modules
        fix_res = core.solve_swe_fixit_loop(
            {"m.py": "def add(a, b):\n    return a - b\n"},
            tests=["from m import add\nassert add(2, 3) == 5"],
            goal="fix add subtraction bug",
        )
        self.assertTrue(fix_res.get("repaired"), fix_res)
        self.assertIn("hierarchy", fix_res)
        for kname in (
            "git_operate",
            "issue_to_pr",
            "feature_spec",
            "systematic_edit_supply",
            "one_demo_basin",
            "auto_judge",
            "real_fix_oracle",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_41_phase_omega5_code2skill_skilllens_autoskill4doc_fields_opine_core(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import FieldsModelMultiWorkspaceRefiner
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Code2Skill + SkillLens + AutoSkill4Doc on real hidden repo modules
        harv = core.harvest_hidden_repo_code2skill(max_files=8)
        self.assertGreaterEqual(harv.get("files_indexed", 0), 4)
        self.assertGreaterEqual(harv.get("verified", 0), 10)

        core.jit_kb.record_skilllens_risk("swe", "rm -rf /", "destructive_filesystem_wipe")
        self.assertFalse(core.jit_kb.is_skill_safe("swe", "run rm -rf /tmp && rm -rf /"))
        self.assertTrue(core.jit_kb.is_skill_safe("swe", "pytest tests/test_unit.py"))

        doc_res = core.jit_kb.ingest_document_skills(
            "hle",
            "gauss_theorem",
            "The Divergence Theorem states that surface flux equals volume integral of divergence. "
            "In thermodynamics, Gibbs free energy is G = H - T*S at constant pressure.",
        )
        self.assertGreaterEqual(doc_res.get("clauses_indexed", 0), 2)
        hits = core.jit_kb.query_engram("Gibbs free energy thermodynamics", domain="hle", level="L2")
        self.assertTrue(hits and any("Gibbs free energy" in h["content"] for h in hits), hits)

        # 2. FieldsModelMultiWorkspaceRefiner: refines a near-miss hypothesis into 100% train exact
        ref = FieldsModelMultiWorkspaceRefiner()
        tr = [
            (((1, 0), (0, 2)), ((0, 3), (4, 0))),
            (((0, 2), (1, 0)), ((4, 0), (0, 3))),
        ]
        # Candidate `flip_h` gets 0/4 direct match unless residual cmap {1->3, 2->4, 0->0} is induced;
        # use an intentional near-miss mapping 0->0, 2->2 (50% match) + 2->4 & 1->3 (>=65% on partial grid)
        tr_near = [
            (((0, 1, 0), (0, 2, 0)), ((0, 3, 0), (0, 2, 0))),
            (((0, 0, 1), (0, 0, 2)), ((0, 0, 3), (0, 0, 2))),
        ]
        ref_out = ref.refine(tr_near, [("id", lambda g: g)])
        self.assertTrue(ref_out.get("solved") and ref_out.get("refined"), ref_out)
        self.assertEqual(ref_out["fn"](((1, 2, 0), (0, 0, 0))), ((3, 2, 0), (0, 0, 0)))

        # 3. OPINEWorldRuleSynthesizer wired directly inside solve_universal(kind='arc3')
        a3_obs = core.solve_universal({
            "kind": "arc3",
            "world_id": "w_test_opine",
            "transitions": [
                ({"x": 0, "key": 0}, "east", {"x": 1, "key": 0}),
                ({"x": 1, "key": 0}, "east", {"x": 1, "key": 0}),
                ({"x": 1, "key": 1}, "east", {"x": 2, "key": 1}),
            ],
            "predict_state": {"action": "east", "state": {"x": 1, "key": 1}},
        })
        self.assertEqual(a3_obs.get("status"), "solved", a3_obs)
        self.assertEqual((a3_obs.get("predicted_state") or {}).get("x"), 2)

        # 4. Five newly exposed hidden gold capabilities
        for kname in (
            "precondition_trace",
            "behavioural_emission",
            "space_artifact",
            "goal_compilation_benchmark",
            "test_derived_intake",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_42_phase_omega6_autorefine_webxskill_fields_wiring_code2skill_311(self) -> None:
        import inspect
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. FieldsModelMultiWorkspaceRefiner wired directly inside ArcGestaltEStitchSolver.solve_task
        src_arc = inspect.getsource(ArcGestaltEStitchSolver.solve_task)
        self.assertIn("FieldsModelMultiWorkspaceRefiner", src_arc)

        # 2. AutoRefine score/merge/prune prevents XSkill library degradation
        core.jit_kb.record_xskill("swe", "fix import path A", ["grep", "edit", "pytest"], "use relative import", verified=True)
        core.jit_kb.record_xskill("swe", "fix import path B", ["grep", "edit", "pytest"], "use relative import", verified=True)
        core.jit_kb.memrl_update("swe", "bad path", "stale", 0.05)
        ref = core.jit_kb.auto_refine_xskills(min_utility=0.25, max_macros=128)
        self.assertTrue(ref.get("refined"), ref)
        self.assertGreaterEqual(ref.get("kept", 0), 1)
        self.assertGreater(ref.get("mean_utility", 0.0), 0.25)

        # 3. WebXSkill URL-graph + SkillLens filter wired inside solve_universal(kind='osworld')
        core.jit_kb.record_skilllens_risk("osworld", "delete_all_records", "destructive_bulk_action")
        rec_wx = core.jit_kb.record_webxskill(
            "https://shop.local/orders/12345",
            "submit refund request",
            ["click_refund_btn", "confirm_modal"],
            "if modal missing, scroll to footer and retry",
            next_url="https://shop.local/orders/12345/receipt",
            verified=True,
        )
        self.assertTrue(rec_wx.get("recorded"), rec_wx)
        osw_wx = core.solve_universal({
            "kind": "osworld",
            "url": "https://shop.local/orders/98765",
            "instruction": "submit refund request",
        })
        self.assertEqual(osw_wx.get("status"), "grounded", osw_wx)
        self.assertTrue((osw_wx.get("action") or {}).get("from_webxskill"), osw_wx)

        # 4. Full Code2Skill sweep covers all >=311 hidden >=400L modules + AutoRefine
        harv_all = core.harvest_hidden_repo_code2skill(max_files=400, auto_refine=True)
        self.assertGreaterEqual(harv_all.get("files_indexed", 0), 300, harv_all)
        self.assertGreaterEqual(harv_all.get("verified", 0), 500, harv_all)
        self.assertTrue((harv_all.get("auto_refine") or {}).get("refined"), harv_all)

    def test_43_phase_omega7_trace2skill_evoskill_wikiskill_hidden_gold(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Trace2Skill parallel success + failure trace consolidation
        t2s = core.jit_kb.trace2skill_consolidate(
            "swe",
            [
                {"intent": "fix import cycle", "steps": ["grep_cycle", "defer_import", "pytest"], "ok": True},
                {"intent": "resolve circular import", "steps": ["grep_cycle", "defer_import", "pytest"], "ok": True},
                {"intent": "blind delete", "steps": ["rm_module"], "ok": False, "error": "rm_module", "recovery": "never delete"},
            ],
        )
        self.assertGreaterEqual(t2s.get("consolidated_skills", 0), 1, t2s)
        self.assertGreaterEqual(t2s.get("failure_guards", 0), 1, t2s)
        self.assertFalse(core.jit_kb.is_skill_safe("swe", "rm_module"))

        # 2. EvoSkill Pareto frontier selection (accuracy vs step cost)
        evo = core.jit_kb.evoskill_pareto_select(
            "tb4",
            "repair permission",
            [
                {"steps": ["chmod_plus_x", "run_script"], "acc": 1.0, "cost": 2},
                {"steps": ["inspect", "chmod_plus_x", "echo", "run_script"], "acc": 1.0, "cost": 4},
                {"steps": ["nop"], "acc": 0.0, "cost": 1},
            ],
            lambda cand, case: {"ok": cand.get("acc", 0.0) > 0.5, "steps": cand.get("cost", 5)},
            [{"id": 1}, {"id": 2}],
        )
        self.assertTrue(evo.get("winner"), evo)
        self.assertEqual(evo["winner"]["mean_cost"], 2.0)

        # 3. WikiSkill compile + rollback gating
        wk_bad = core.jit_kb.wikiskill_compile_and_gate(
            "hle",
            "bad_patch",
            [{"intent": "bad", "steps": ["bad_step"], "ok": True}],
            regression_check=lambda _kb: False,
        )
        self.assertTrue(wk_bad.get("rolled_back") and not wk_bad.get("committed"), wk_bad)

        wk_ok = core.jit_kb.wikiskill_compile_and_gate(
            "hle",
            "thermo_laws",
            [{"intent": "gibbs", "steps": ["check_pressure", "compute_G_H_TS"], "ok": True}],
            regression_check=lambda _kb: True,
        )
        self.assertTrue(wk_ok.get("committed") and not wk_ok.get("rolled_back"), wk_ok)

        # 4. Six newly unified non-obvious hidden gold modules + counterfactual_trace dispatch
        for kname in (
            "key_table",
            "trace_quotient",
            "counterfactual_proof_v6",
            "semantic_lattice_v6",
            "check_oracle",
            "self_authored",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

        cf_res = core.solve_universal({"kind": "counterfactual_trace", "seed": 70000, "repairs": []})
        self.assertIn(cf_res.get("status"), ("evaluated", "solved"), cf_res)
        self.assertIn("intervention", cf_res)

    def test_44_phase_omega8_prolong_type_surface_import_ctx_wikiskill_mining(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import evaluate_add_benchmark_sha_split

        core = UnifiedZeroWeightCoreV1()

        # 1. PRO-LONG searchable episode history & dead-action avoidance in solve_universal(arc3)
        g_nav = [
            [1, 1, 1, 1],
            [1, 2, 0, 1],
            [1, 0, 4, 1],
            [1, 1, 1, 1],
        ]
        r_a1 = core.solve_universal({"kind": "arc3", "world_id": "w_prolong", "grid": g_nav, "goal": "reach target (4)"})
        self.assertEqual(r_a1.get("status"), "solved", r_a1)
        self.assertGreaterEqual(r_a1.get("prolong_steps", 0), 1, r_a1)
        gsig = r_a1["grid_sig"]

        # Record a no-op transition (prev_grid_sig == grid_sig) and query history
        r_a2 = core.solve_universal({
            "kind": "arc3",
            "world_id": "w_prolong",
            "grid": g_nav,
            "prev_grid_sig": gsig,
            "prev_action": "UP",
            "query_history": "w_prolong",
        })
        self.assertIn("UP", r_a2.get("prolong_dead_actions", []), r_a2)
        self.assertTrue(r_a2.get("prolong_matches"), r_a2)

        # Verify PRO-LONG replay hit when planner cannot solve directly (e.g. unsolvable/opaque lookup by grid_sig)
        core._prolong_record_arc3_step(
            world_id="w_replay",
            grid_sig="deadbeef00000001",
            plan_acts=["RIGHT", "DOWN"],
            verified=True,
        )
        # Matching grid_sig replay on identical grid with missing target (so planner falls back to PRO-LONG)
        g_nop = [[1, 1, 1], [1, 2, 1], [1, 1, 1]]
        r_nop1 = core.solve_universal({"kind": "arc3", "world_id": "w_r2", "grid": g_nop})
        nop_sig = r_nop1["grid_sig"]
        core._prolong_record_arc3_step(
            world_id="w_r2",
            grid_sig=nop_sig,
            plan_acts=["RIGHT"],
            verified=True,
        )
        r_nop2 = core.solve_universal({"kind": "arc3", "world_id": "w_r2", "grid": g_nop})
        self.assertTrue(r_nop2.get("prolong_replay_hit"), r_nop2)
        self.assertEqual(r_nop2.get("actions"), ["RIGHT"], r_nop2)

        # 2. Hidden >=400L modules + capability_type_surface type-checking & composition
        for kname in (
            "machine_definition",
            "identify_real_bug_fix",
            "benchmark_four_leaps",
            "capability_type_surface",
            "check_not_wrong",
            "teach_actions",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

        cts_probe = core.invoke_unwired_repo_capability("capability_type_surface")
        self.assertGreater(cts_probe.get("capability_count", 0), 0, cts_probe)
        from canonical.runtime import capability_type_surface_v1 as _cts
        first_cid = next(iter(_cts.load_registry()))
        comp_res = core.check_and_compose_capability(first_cid)
        self.assertTrue(comp_res.get("ok"), comp_res)

        # 3. Closed-loop automated Trace2Skill + WikiSkill failure mining
        mined = core.jit_kb.mine_failures_and_compile_wikiskill(
            "swe",
            "omega8_failure_mining",
            [
                {"goal": "guard None", "ok": True, "steps": ["slice", "add_none_guard", "pytest"]},
                {"goal": "import missing symbol", "ok": False, "error": "missing_import_typing", "recovery": "index_repo_imports"},
            ],
            lambda row: row,
            regression_check=lambda _kb: True,
        )
        self.assertEqual(mined.get("successes"), 1, mined)
        self.assertEqual(mined.get("misses"), 1, mined)
        self.assertTrue((mined.get("wikiskill_result") or {}).get("committed"), mined)

        # 4. Unconditional ADD_SHA_SPLIT with module import & AST exception context
        add_res = evaluate_add_benchmark_sha_split(top_k=20)
        self.assertEqual(add_res.get("sha_overlap"), 0, add_res)
        self.assertGreaterEqual(add_res.get("exact_stmt_hits", 0), 30, add_res)
        self.assertGreaterEqual(add_res.get("alpha_struct_hits", 0), 36, add_res)

    def test_45_phase_omega9_coevo_evoharness_mystery_binder_implicit_math(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime._zw_symbolic_math import solve_math_prose_v2

        core = UnifiedZeroWeightCoreV1()

        # 1. Implicit multiplication & comma-separated linear systems in solve_math_prose_v2
        self.assertEqual(solve_math_prose_v2("2x + 3y = 12, x - y = 1"), {"x": 3, "y": 2})
        self.assertEqual(solve_math_prose_v2("2*x + 3*y = 12, x - y = 1"), {"x": 3, "y": 2})

        # 2. CoEvoSkills surrogate assertion co-evolution + Evo-Harness one-shot compilation
        coevo = core.jit_kb.coevo_surrogate_evolve(
            "swe",
            "normalize positive output",
            [
                {"name": "bad_none", "fn": lambda x: None, "steps": ["return_none"]},
                {"name": "good_inc", "fn": lambda x: x + 1, "steps": ["return_x_plus_1"]},
            ],
            [1, 2, 3],
            lambda cand: cand["name"] == "good_inc",
        )
        self.assertTrue(coevo.get("solved"), coevo)
        self.assertEqual(coevo.get("winner"), "good_inc")

        evoh = core.jit_kb.evo_harness_compile(
            "tb4",
            {
                "intent": "fix script permissions",
                "steps": ["ls", "ls", "bad_noop", "chmod +x run.sh", "./run.sh", "./run.sh"],
                "failed_steps": ["bad_noop"],
                "ok": True,
            },
            regression_check=lambda _kb: True,
        )
        self.assertEqual(evoh.get("clean_steps"), ["ls", "chmod +x run.sh", "./run.sh"], evoh)
        self.assertTrue((evoh.get("wikiskill_result") or {}).get("committed"), evoh)

        # 3. MysteryMechanism black-box sparse symbolic discovery via solve_universal(arc3)
        rows_mm = [
            {"x": 1.0, "y": 2.0, "out": 4.0},
            {"x": 2.0, "y": 3.0, "out": 7.0},
            {"x": 3.0, "y": 1.0, "out": 7.0},
            {"x": 0.0, "y": 4.0, "out": 4.0},
            {"x": 4.0, "y": 0.0, "out": 8.0},
            {"x": 5.0, "y": 2.0, "out": 12.0},
        ]
        mm_res = core.solve_universal({
            "kind": "arc3",
            "observations": rows_mm,
            "bounds": {"x": [0.0, 10.0], "y": [0.0, 10.0]},
            "target": "out",
        })
        self.assertEqual(mm_res.get("status"), "solved", mm_res)
        self.assertTrue((mm_res.get("mystery") or {}).get("expression"), mm_res)

        # 4. Nine newly unified non-obvious >=400L modules + auto-bind federated & goal_closure
        for kname in (
            "solve_v1",
            "goal_closure",
            "real_fix_guard_probe",
            "mysterymechanism",
            "generic_arg_binder",
            "candidate_tests_measure",
            "verified_param_admission",
            "capability_proposal_gen",
            "upstream_routing_ledger",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

        fb = core.auto_bind_and_run_federated(
            "EXACT_RATIONAL_POLYTOPE_SOLVER",
            goal="fit linear ratio",
            observations=[{"x": 1, "y": 2}, {"x": 2, "y": 4}],
            inputs={"feature_semantics_bound": True, "observation_intervals_sound": True},
        )
        self.assertTrue(fb.get("pass"), fb)

        gc = core.verify_repo_goal_closure(".", "HEAD")
        self.assertTrue(gc.get("ok"), gc)

    def test_46_phase_omega10_xreposkill_gse_skillhone_forged_arc_inventor_12modules(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedAddSynthesizer, BipartiteGetafixEditBank

        core = UnifiedZeroWeightCoreV1()

        # 1. Chinese & OSS continual learning trio: XRepoSkill, GSE, SkillHone
        s_tr = [{"action": "edit_guard", "predicate": "null_param"}, {"action": "run_tests"}]
        f_tr = [{"action": "skip_guard"}, {"action": "run_tests"}]
        r1 = core.jit_kb.xreposkill_mine_divergence_rules(s_tr, f_tr, repo_id="repo_alpha")
        self.assertTrue(r1.get("extracted") and not r1.get("cross_repo_verified"), r1)
        r2 = core.jit_kb.xreposkill_mine_divergence_rules(s_tr, f_tr, repo_id="repo_beta")
        self.assertTrue(r2.get("cross_repo_verified"), r2)

        g_fail = core.jit_kb.gse_skill_relation_update("sk_a", dependencies=["sk_0"], replay_fn=lambda: False)
        self.assertFalse(g_fail.get("admitted"), g_fail)
        g_ok = core.jit_kb.gse_skill_relation_update("sk_a", dependencies=["sk_0"], conflicts=["sk_bad"], replay_fn=lambda: True)
        self.assertTrue(g_ok.get("admitted") and "sk_bad" in g_ok.get("conflicts_with", []), g_ok)

        core.jit_kb.skillhone_record_decision("sk_a", probe="p1", failure_mode="SyntaxError", diagnosis="bad_indent", revision="rev1", passed=False)
        self.assertTrue(core.jit_kb.skillhone_should_skip("sk_a", revision="rev1").get("skip"))
        self.assertFalse(core.jit_kb.skillhone_should_skip("sk_a", revision="rev2").get("skip"))

        # 2. Site-grounded AST synthesis & generalized BipartiteGetafix structural rules
        synth = UnifiedAddSynthesizer()
        prop = synth.propose_add_statements(
            "def f():\n    return struct.calcsize('P')\n",
            [1],
            top_k=15,
            use_jit_file_donors=False,
            use_repo_src_donors=False,
        )
        cands = {c["stmt"] for c in prop["candidates"]}
        self.assertIn("import struct", cands)

        gf = BipartiteGetafixEditBank()
        gf.observe_pair("x = a + 1", "x = a + 2", repo="seed")
        gp = {x["stmt"] for x in gf.propose(["from ._json import deprecated_json as json", "install_requires=['pyparsing', 'six']"], top_k=6)}
        self.assertIn("from ._json import json", gp)
        self.assertIn("install_requires=['pyparsing']", gp)

        # 3. 12 newly unified >=400L modules + arc_visual_program_invention_adapter_v1 + bind_and_run_forged_macro
        for kname in (
            "forged_binding_spine",
            "arc_visual_program_invention",
            "site_vocab_gap",
            "crossing_pair_preconditions",
            "terminal_autopilot",
            "sentient_computer_agent",
            "p3_cegar",
            "semantic_lattice_v5",
            "adaptive_solver_v9",
            "harbor_science_planner_v6",
            "which_fix_generalization",
            "distributed_systems_understanding",
            "security_understanding",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

        arc_comp = core.solve_universal({
            "kind": "arc",
            "train": [([[1, 0, 2], [0, 0, 0], [0, 0, 0]], [[2, 0, 1], [0, 0, 0], [0, 0, 0]])],
            "test": [[[3, 0, 4], [0, 0, 0], [0, 0, 0]]],
        })
        self.assertEqual(arc_comp.get("status"), "solved", arc_comp)
        self.assertEqual(arc_comp.get("predictions"), [[[4, 0, 3], [0, 0, 0], [0, 0, 0]]], arc_comp)

        bm = core.bind_and_run_forged_macro("read README.md", "cap.demo", {"inputs": {"path": "README.md"}})
        self.assertIn("inputs", bm)

    def test_47_phase_omega11_panini_gsw_wakesleep_emission_goaldoor_12modules(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedAddSynthesizer

        core = UnifiedZeroWeightCoreV1()

        # 1. Panini GSW write-time ingestion + multi-hop RICR retrieval
        core.jit_kb.panini_ingest_gsw(
            "doc_ops_1",
            [
                {"entity": "AlphaEngine", "event": "depends_on", "value": "BetaKernel"},
                {"entity": "BetaKernel", "event": "owner", "value": "CoreTeam"},
            ],
        )
        pq = core.jit_kb.panini_query_gsw("Who is owner of BetaKernel via AlphaEngine?", max_hops=2)
        self.assertEqual(pq.get("answer"), "CoreTeam", pq)

        # 2. Unified Wake-Sleep JIT consolidation cycle via solve_universal & direct API
        ws = core.run_wake_sleep_jit_cycle(
            "swe",
            {"intent": "guard null timestamp", "steps": ["inspect", "add_guard", "add_guard", "pytest"], "ok": True},
            fail_trace=[{"action": "inspect"}, {"action": "skip_guard"}],
            repo_id="repo_x",
            gsw_facts=[{"entity": "TimestampBug", "event": "fix", "value": "if ts is not None"}],
        )
        self.assertTrue(ws.get("gse_admitted") and ws.get("evo_harness_steps") == 3, ws)
        su = core.solve_universal({
            "kind": "math",
            "text": "2x + 3y = 12, x - y = 1",
            "auto_wake_sleep": True,
        })
        self.assertEqual(su.get("status"), "solved", su)
        self.assertTrue((su.get("wake_sleep") or {}).get("gse_admitted"), su)

        # 3. Cross-repo general AST proposals: `is not None` guard, tuple exception, typing symbol, `.read().decode()`
        synth = UnifiedAddSynthesizer()
        p_guard = synth.propose_add_statements(
            "def f(timestamp):\n    return timestamp\n",
            [2],
            top_k=15,
            use_jit_file_donors=False,
            use_repo_src_donors=False,
        )
        self.assertIn("if timestamp is not None:", {c["stmt"] for c in p_guard["candidates"]})
        p_dec = synth.propose_add_statements(
            "def load(fp):\n    s = fp.read()\n    return s\n",
            [2],
            top_k=15,
            use_jit_file_donors=False,
            use_repo_src_donors=False,
        )
        self.assertIn("s = fp.read().decode()", {c["stmt"] for c in p_dec["candidates"]})

        # 4. emission_point_v1 + goal_to_door_v1 + wave48 + 12 additional >=400L modules
        ep = core.emit_repair_from_failure("TypeError: build() got an unexpected keyword argument 'strict'")
        self.assertIn("missing_keyword", ep.get("facts", {}), ep)
        g2d = core.match_goal_relations({"a.txt": b"hi"}, {"b.txt": b"hi"})
        self.assertTrue(g2d.get("moved"), g2d)

        for kname in (
            "wave48_frontier_leapfrog_unifier",
            "emission_point",
            "goal_to_door",
            "terminal_frontier_compiler_v2",
            "livebench_nth_dual_loss",
            "livebench_score_portfolio",
            "calibrated_judge",
            "humanevalfix_edit_transfer",
            "quixbugs_fix_transfer",
            "domain_atlas",
            "d_final_frontdoor",
            "proof_carrying_manifest_v3",
            "verified_bound_exec_adapter",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_48_phase_omega12_splitbrain_jitrl_skillfocus_memscope_hidden_gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import live_brain_route_admission_v1 as lbra
        from canonical.runtime import unified_hidden_capability_federation_v1 as uhf
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp
        from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import run_unified_repair_pipeline

        core = UnifiedZeroWeightCoreV1()

        # 1. Fix Split-Brain #1: lbra.solve_or_learn never misroutes repair requests to mutation_score
        r_miss = lbra.solve_or_learn("fix off-by-one bug in bounds.py", learn=False)
        self.assertEqual(r_miss.get("status"), "FAIL_CLOSED__REPAIR_TARGET_FILES_REQUIRED", r_miss)
        self.assertNotEqual(r_miss.get("capability_id"), "python.tests.mutation_score.v1")

        r_ok = lbra.solve_or_learn({
            "goal": "fix off-by-one bug in bounds.py",
            "files": {
                "bounds.py": "def clamp(x):\n    return x if x <= 10 else 11\n",
                "test_bounds.py": "import unittest\nfrom bounds import clamp\nclass T(unittest.TestCase):\n    def test_c(self):\n        self.assertEqual(clamp(15), 10)\nif __name__ == '__main__':\n    unittest.main()\n",
            },
        }, learn=False)
        self.assertTrue(r_ok.get("pass"), r_ok)

        # 2. Fix Split-Brain #2: bare-C off-by-one literal repair via gcc
        c_rep = core.solve_repo_unified({
            "bounds.c": "int clamp(int x){ if (x < 0) return 0; return x > 10 ? 11 : x; }\n",
            "test_bounds.c": "#include <assert.h>\nint clamp(int x);\nint main(void){ assert(clamp(12)==10); return 0; }\n",
        }, instruction="fix bounds.c")
        self.assertTrue(c_rep.get("repaired"), c_rep)

        # 3. Fix Split-Brain #3: EXACT_RATIONAL_POLYTOPE_SOLVER normalizes obs & values
        poly = uhf.run_federated_engine("EXACT_RATIONAL_POLYTOPE_SOLVER", {"values": [1, 3, 5], "obs": {"x": 1}})
        self.assertTrue(poly.get("pass"), poly)

        # 4. Fix Split-Brain #4: arc_visual_program_invention_adapter_v1 solves shift & delegates to ArcGestalt
        arc_shift = avp.solve_task({
            "train": [{"input": [[0, 1, 0], [0, 0, 0]], "output": [[0, 0, 1], [0, 0, 0]]}],
            "test": [{"input": [[2, 0, 0], [0, 0, 0]]}],
        })
        self.assertEqual(arc_shift.get("status"), "SOLVED_CANDIDATES", arc_shift)
        self.assertEqual(arc_shift["program_invention"]["attempts"][0]["predictions"][0], [[0, 2, 0], [0, 0, 0]])

        # 5. JitRL + SkillFocus + MemScope anti-forgetting continual learning cycle
        core.jit_kb.jitrl_record_trajectory("swe", "off-by-one clamp C bounds", "bare_c_gcc", 1.0)
        core.jit_kb.jitrl_record_trajectory("swe", "off-by-one clamp C bounds", "noop", 0.0)
        cyc = core.run_jitrl_skillfocus_cycle(
            "swe",
            "off-by-one clamp C bounds",
            ["noop", "bare_c_gcc"],
            {"swe_c": {"domain": "swe", "solved": 1, "total": 2, "leverage": 2.0}},
        )
        self.assertEqual(cyc["ranked_actions"][0]["action"], "bare_c_gcc", cyc)
        self.assertEqual(cyc["skillfocus"]["selected"], "swe_c", cyc)

        ms_good = core.jit_kb.memscope_repair_and_gate(
            "guard_rule",
            candidate_rule="x is not None",
            heldout_probes=[1, 2],
            evaluate_fn=lambda r, p: True,
        )
        self.assertTrue(ms_good.get("admitted"), ms_good)
        ms_bad = core.jit_kb.memscope_repair_and_gate(
            "guard_rule",
            candidate_rule="broken",
            heldout_probes=[1, 2],
            evaluate_fn=lambda r, p: False,
        )
        self.assertFalse(ms_bad.get("admitted") or not ms_bad.get("rolled_back"), ms_bad)
        self.assertEqual(ms_bad.get("active_rule"), "x is not None")

        # 6. Observable GUI grounding + alpha-safe AST rewrite + 18 newly wired >=400L hidden gems
        gui = core.ground_observable_ui("click Save", [{"role": "button", "name": "Save", "bbox": [10, 10, 80, 40]}])
        self.assertEqual(gui["scene_graph"]["node_count"], 1)

        pipe = run_unified_repair_pipeline(
            "def g(x, top):\n    if x <= top:\n        return x\n    return top\n",
            [2],
            edit_examples=[("if a <= hi:", "if a < hi:")],
        )
        self.assertIn("if x < top:", {c["stmt"] for c in pipe["candidates"]})

        for kname in (
            "minimal_edit_search",
            "what_the_operand_names_cost",
            "repeated_change_one_example",
            "humanevalfix_experience_stream",
            "expert_fix_repetition",
            "line_localisation",
            "assertion_localisation",
            "observable_descriptor",
            "exact_stated_geometry",
            "partial_order_plan",
            "plans_compose",
            "reach_of_the_grammar",
            "missing_dimension_operation",
            "semantic_lattice_v4",
            "adaptive_solver_v8",
            "effect_not_description",
            "vocabulary_is_artifact",
            "scan_retrieve_fetch",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_49_phase_omega13_grid_delta_openspace_neologism_expr_19gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp

        core = UnifiedZeroWeightCoreV1()

        # 1. OpenSpace CAPTURED provisional -> trusted promotion + Skill Neologisms zero-shot composition
        p1 = core.jit_kb.openspace_capture_and_promote("slice_ast", mode="CAPTURED", steps=["ast_slice", "rank_lines"], postcondition_ok=True)
        self.assertEqual(p1.get("trust"), "provisional", p1)
        p2 = core.jit_kb.openspace_capture_and_promote("slice_ast", mode="CAPTURED", steps=["ast_slice", "rank_lines"], postcondition_ok=True)
        self.assertEqual(p2.get("trust"), "trusted", p2)
        core.jit_kb.openspace_capture_and_promote("emit_patch", mode="DERIVED", steps=["propose_edit", "verify_tests"], postcondition_ok=True)
        comp = core.jit_kb.skill_neologism_compose(["slice_ast", "emit_patch"], context_tokens=["python", "bugfix"])
        self.assertTrue(comp.get("zero_shot_composable"), comp)
        self.assertEqual(comp.get("composed_steps"), ["ast_slice", "rank_lines", "propose_edit", "verify_tests"])

        # 2. Grid delta rule inducer via avp.solve_task (gap fill via local N4=2 neighbor context)
        arc_delta = avp.solve_task({
            "train": [
                {"input": [[1, 0, 1], [0, 0, 0]], "output": [[1, 2, 1], [0, 0, 0]]},
                {"input": [[0, 0, 0], [1, 0, 1]], "output": [[0, 0, 0], [1, 2, 1]]},
            ],
            "test": [{"input": [[0, 1, 0], [1, 0, 0]]}],
        })
        self.assertEqual(arc_delta.get("status"), "SOLVED_CANDIDATES", arc_delta)
        self.assertEqual(arc_delta["program_invention"]["attempts"][0]["predictions"][0], [[2, 1, 0], [1, 2, 0]])

        # 3. Symbolic expression regression + tool-effect planning + issue intent parsing
        sym = core.discover_symbolic_expression(
            [{"x": i, "y": i + 1, "out": i * 2 + (i + 1)} for i in range(1, 10)],
            target="out",
            inputs=["x", "y"],
        )
        self.assertEqual(sym.get("status"), "EXACT_CANDIDATE_FOUND", sym)

        tplan = core.plan_goal_over_tools("search repo", [{"id": "search_repo", "method": "GET", "path": "/search", "description": "search repo"}])
        self.assertTrue(tplan.get("pass"), tplan)

        intent = core.parse_swe_issue_intent("rename compute_size to fit_width in parser.py")
        self.assertEqual(intent["parsed"]["op_count"], 1, intent)
        self.assertEqual(intent["parsed"]["edits"][0]["new_name"], "fit_width")

        # 4. All 19 newly unified >=400L hidden gems
        for kname in (
            "grid_delta_rule_inducer",
            "finite_visual_program_inventor",
            "unichart_lowbit_packer",
            "chart_direct_curve_label",
            "python_issue_nl_parse",
            "experience_distillation",
            "renewable_action",
            "semantic_reasoning_engine",
            "edits_repeated_across_projects",
            "one_experience_every_consequence",
            "what_transfers_to_a_second_host",
            "generic_goal_tool_effect_planner",
            "tool_discovery_apt",
            "tool_discovery_terminal",
            "receiver_cli_contrast",
            "expression_tree_symbolic_regression",
            "global_retrieval_controller",
            "documentation_mining",
            "local_semantic_text_core",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_50_phase_omega14_lbra_soundness_v2_hmed_pdr_specforge_18gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import live_brain_route_admission_v1 as lbra
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp

        core = UnifiedZeroWeightCoreV1()

        # 1. Soundness gate: lbra.solve MUST NOT falsely return `return x + 0` on `assert f(1) == 3`
        lbra_res = lbra.solve({
            "goal": "repair a.py so f(1)==3",
            "kind": "repair",
            "files": {"a.py": "def f(x):\n    return x + 1\n"},
            "tests": ["assert f(1) == 3"],
        })
        if lbra_res.get("pass"):
            ns = {}
            exec(str((lbra_res.get("result") or {}).get("patched_source") or "def f(x): return -999"), ns)
            self.assertEqual(ns["f"](1), 3, lbra_res)
        # And repair_multifile_in_memory without tests MUST NOT hallucinate op-flip repairs
        mem_no_tests = core.repair_multifile_in_memory({"a.py": "def f(x):\n    return x + 1\n"})
        self.assertFalse(mem_no_tests.get("repaired"), mem_no_tests)

        # 2. Directional ARC rule solved via visual_symbolic_rule_inducer_v2 inside avp.solve_task
        arc_dir = avp.solve_task({
            "train": [
                {"input": [[1, 0, 0], [0, 0, 0]], "output": [[1, 2, 0], [0, 0, 0]]},
                {"input": [[0, 1, 0], [0, 0, 0]], "output": [[0, 1, 2], [0, 0, 0]]},
            ],
            "test": [{"input": [[0, 0, 0], [1, 0, 0]]}],
        })
        self.assertEqual(arc_dir.get("status"), "SOLVED_CANDIDATES", arc_dir)
        self.assertEqual(arc_dir["program_invention"]["attempts"][0]["predictions"][0], [[0, 0, 0], [1, 2, 0]])

        # 3. HMED counterfactual replay + PDR failure distillation + SpecForge callee-first ordering
        hmed = core.jit_kb.hmed_counterfactual_replay(
            "rev_omega14",
            lambda: {"x": 2},
            lambda s: {"ok": s["x"] > 3},
            lambda s: {"ok": s["x"] + 2 > 3},
        )
        self.assertTrue(hmed["admitted"] and hmed["causal_delta"] == 1, hmed)
        pdr = core.jit_kb.pdr_distill_rollout("t_o14", failed_ops=["const:1->0"], hypothesis="off_by_one", error_sig="AssertionError")
        self.assertEqual(pdr["blocked_ops"], ["const:1->0"])

        sf = core.solve_polyglot_specforge({
            "callee.py": "def helper(x):\n    return x + 1\n",
            "caller.py": "from callee import helper\ndef main(x):\n    return helper(x)\n",
        })
        self.assertGreaterEqual(sf["specforge"]["node_count"], 2)

        # 4. Active ARC-3 probing + derived GUI value + attested state
        ap = core.active_probe_arc3([], examples=[((0,), 1), ((1,), 1)])
        self.assertIn("refutability_probes", ap)
        dv_res = core.attest_gui_action_and_derive("12 + 30")
        self.assertEqual(dv_res["derived_arithmetic"]["value"], "42", dv_res)

        # 5. All 18 newly wired >=400L hidden gems
        for kname in (
            "visual_symbolic_rule_inducer_v2",
            "grid_delta_rule_inducer_v2",
            "polyglot_graph_sting_gate",
            "python_tests_mutation_score",
            "python_review_diff_mutation_gate",
            "plain_goal_bound_grounding",
            "derived_value",
            "attested_state",
            "continuous_self",
            "refutability",
            "mysterymechanism_adaptive_planner_v3",
            "mysterymechanism_adaptive_planner_v4",
            "source_contract_compiler",
            "generic_goal_state_verifier_v2",
            "oewn_decision_sense_control",
            "universal_verified_adaptive_solver_v7",
            "scenario_observation",
            "external_tool_relay",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_51_phase_omega15_residual_delta_arc_nest_a11y_fovea_perfect_algo_gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import live_brain_route_admission_v1 as lbra
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp
        from canonical.runtime._zw_swe_terminal_ui import compress_a11y_tree, foveafocus_crop_and_rank

        core = UnifiedZeroWeightCoreV1()

        # 1. Test-residual constant delta SWE repair (fixes live `f(1)==3` & `f(1)==42` misses!)
        su3 = core.solve_universal({
            "kind": "swe",
            "files": {"a.py": "def f(x):\n    return x + 1\n"},
            "tests": ["assert f(1) == 3"],
        })
        self.assertTrue(su3.get("repaired"), su3)
        self.assertEqual(su3["result"]["repair_mode"], "ast_test_residual_const_delta")
        ns3 = {}
        exec(su3["patched_source"], ns3)
        self.assertEqual(ns3["f"](1), 3)

        su42 = core.solve_universal({
            "kind": "swe",
            "files": {"a.py": "def f(x):\n    return x + 1\n"},
            "tests": ["assert f(1) == 42"],
        })
        self.assertTrue(su42.get("repaired"), su42)
        ns42 = {}
        exec(su42["patched_source"], ns42)
        self.assertEqual(ns42["f"](1), 42)

        lbra_ok = lbra.solve({
            "goal": "repair a.py so f(1)==3",
            "kind": "repair",
            "files": {"a.py": "def f(x):\n    return x + 1\n"},
            "tests": ["assert f(1) == 3"],
        })
        self.assertTrue(lbra_ok.get("pass"), lbra_ok)

        # 2. ARC-NEST delta colormap + leave-one-out validation
        arc_cmap = avp.solve_task({
            "train": [
                {"input": [[1, 0], [0, 2]], "output": [[3, 0], [0, 5]]},
                {"input": [[0, 1], [2, 1]], "output": [[0, 3], [5, 3]]},
            ],
            "test": [{"input": [[2, 0], [1, 2]]}],
        })
        self.assertEqual(arc_cmap.get("status"), "SOLVED_CANDIDATES", arc_cmap)
        self.assertEqual(arc_cmap["program_invention"]["attempts"][0]["predictions"][0], [[5, 0], [3, 5]])

        # 3. A11y-Compressor + FoveaFocus geometric narrowing on 30-node tree
        bloated = [
            {"id": f"hidden_{i}", "role": "div", "name": "", "visible": False, "bbox": [0, 0, 10, 10]}
            for i in range(15)
        ] + [
            {"id": f"btn_{i}", "role": "button", "name": f"Action {i}", "visible": True, "bbox": [10 * i, 10, 10 * i + 8, 28]}
            for i in range(12)
        ] + [
            {"id": "modal_save", "role": "button", "name": "Save", "parent": "dialog_confirm", "visible": True, "bbox": [400, 300, 460, 330]},
        ]
        comp_a11y = compress_a11y_tree(bloated)
        self.assertLess(len(comp_a11y), len(bloated))
        self.assertEqual(comp_a11y[0]["id"], "modal_save")
        fovea = foveafocus_crop_and_rank("click Save", comp_a11y, max_candidates=5)
        self.assertEqual(len(fovea), 5)
        self.assertEqual(fovea[0]["id"], "modal_save")
        ui_hit = core.ground_ui_dual("click Save", bloated)
        self.assertIsNotNone(ui_hit)
        self.assertEqual(ui_hit["node_id"], "modal_save")

        # 4. Domain-scoped continual skill isolation (zero cross-domain drift)
        core.jit_kb.record_scoped_skill("swe", "fix_off_by_one", pattern="c -> c+delta", steps=["residual_delta"])
        core.jit_kb.record_scoped_skill("osworld", "confirm_modal", pattern="modal first", steps=["compress_a11y", "click"])
        swe_sk = core.jit_kb.query_scoped_skills("swe", "off by one")
        osw_sk = core.jit_kb.query_scoped_skills("osworld", "modal")
        self.assertEqual([s["skill_name"] for s in swe_sk], ["fix_off_by_one"])
        self.assertEqual([s["skill_name"] for s in osw_sk], ["confirm_modal"])

        # 5. Perfect Algorithm V5 + discovered_tests_v1 + all 11 newly unified >=400L modules
        pa = core.run_perfect_algorithm_v5()
        self.assertTrue(pa.get("available") and pa["engine"] is not None, pa)
        dt = core.discover_periodic_or_level_tests([(0, 1), (1, 2), (2, 1), (3, 2)])
        self.assertTrue(isinstance(dt, dict), dt)

        for kname in (
            "perfect_algorithm_unified_v5",
            "test_suite_admission",
            "discovered_tests",
            "structured_method_ast_v2",
            "semantic_lattice_v2",
            "adaptive_solver_v6",
            "one_case_chosen",
            "identification_cost",
            "harbor_science_planner_v5",
            "automationbench_policy_v3",
            "adaptive_solver_v4",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_52_phase_omega16_worded_math_greenfield_sbfl_viking_arc_gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph

        core = UnifiedZeroWeightCoreV1()

        # 1. Worded natural-language linear system normalization
        wm = core.solve_universal({
            "kind": "math",
            "query": "Find x and y if twice x plus three y equals 12 and x minus y equals 1",
        })
        self.assertEqual(wm.get("status"), "solved", wm)
        self.assertEqual(wm.get("answer"), {"x": 3, "y": 2})

        # 2. Greenfield kind='python' spec + tests routing via ObsEquiv + recursive dict synthesis
        gf = core.solve_universal({
            "kind": "python",
            "spec": "Write flatten_dict(d) that flattens nested dicts using dot-separated keys.",
            "tests": [
                'assert flatten_dict({"a": {"b": 1}}) == {"a.b": 1}',
                'assert flatten_dict({"x": 2}) == {"x": 2}',
            ],
        })
        self.assertEqual(gf.get("status"), "solved", gf)
        self.assertTrue(gf.get("verified"), gf)
        ns = {}
        exec(gf["code"], ns)
        self.assertEqual(ns["flatten_dict"]({"k": {"m": 7}}), {"k.m": 7})

        # 3. RepoGraph 2-hop Personalized PageRank + SBFL spectrum localization
        rg = build_repograph({"a.py": "def helper():\n    return 1\n\ndef entry():\n    return helper()\n"})
        loc = rg.localize_fault_subgraph(
            "broken",
            executed_fail_lines={"a.py": [2]},
            executed_pass_lines={"a.py": [5]},
        )
        self.assertEqual(loc["top_nodes"][0]["name"], "helper")
        self.assertGreater(len(loc["top_nodes"]), 1)

        # 4. OpenViking L0/L1/L2 + MemRL Q-value update + real_fix_corpus compile-away
        ca = core.jit_kb.compile_away_real_fix_corpus(max_tasks=30)
        self.assertGreater(ca["macros_compiled"], 0)
        core.jit_kb.viking_put("viking://skills/test/s1", l0_abstract="fix clamp lower bound", q_value=0.5)
        upd = core.jit_kb.memrl_update_q("viking://skills/test/s1", 1.0)
        self.assertTrue(upd["updated"] and upd["new_q"] > 0.5)
        vhits = core.jit_kb.viking_get("clamp lower", tier="L0", top_k=2)
        self.assertTrue(vhits and vhits[0]["uri"] == "viking://skills/test/s1")

        # 5. ARC-NEST enclosed flood + color-independent periodic tile completion
        fl = avp.solve_task({
            "train": [
                {"input": [[1, 1, 1, 1], [1, 0, 0, 1], [1, 1, 1, 1]], "output": [[1, 1, 1, 1], [1, 3, 3, 1], [1, 1, 1, 1]]},
                {"input": [[2, 2, 2], [2, 0, 2], [2, 2, 2]], "output": [[2, 2, 2], [2, 3, 2], [2, 2, 2]]},
            ],
            "test": [{"input": [[4, 4, 4, 4], [4, 0, 0, 4], [4, 0, 0, 4], [4, 4, 4, 4]]}],
        })
        self.assertEqual(fl["program_invention"]["attempts"][0]["predictions"][0], [[4, 4, 4, 4], [4, 3, 3, 4], [4, 3, 3, 4], [4, 4, 4, 4]])
        pt = avp.solve_task({
            "train": [{"input": [[1, 2, 1, 2], [3, 0, 3, 4], [1, 2, 0, 2], [3, 4, 3, 4]], "output": [[1, 2, 1, 2], [3, 4, 3, 4], [1, 2, 1, 2], [3, 4, 3, 4]]}],
            "test": [{"input": [[5, 6, 5, 6], [7, 8, 0, 8], [5, 0, 5, 6], [7, 8, 7, 8]]}],
        })
        self.assertEqual(pt["program_invention"]["engine"], "arc_nest_periodic_tile")
        self.assertEqual(pt["program_invention"]["attempts"][0]["predictions"][0], [[5, 6, 5, 6], [7, 8, 7, 8], [5, 6, 5, 6], [7, 8, 7, 8]])

        # 6. Top-level core bindings + 14 newly unified non-obvious modules
        for mname in (
            "synthesize_greenfield_from_spec",
            "solve_math_symbolic",
            "compress_library_estitch",
            "discover_verified_bridges",
            "schedule_capability_work",
        ):
            self.assertTrue(hasattr(core, mname), mname)
        for kname in (
            "bridge_enumeration",
            "capability_first_scheduler",
            "can_the_visible_suite_select",
            "passing_patch_shape_measure",
            "what_the_learned_classes_cover",
            "what_the_language_costs_to_check",
            "the_path_narrows_the_search",
            "the_goal_picks_the_door",
            "source_aligned_semantic_edge_authority",
            "cross_document_effect_hypothesis_worldset",
            "judgment_control_envelope",
            "terminal_frontier_compiler",
            "apt_metadata_snapshot",
            "dna_storage_codec",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_53_phase_omega17_stateful_class_poly_math_arc_relational_sbfl_ppr_gems(self) -> None:
        from pathlib import Path
        import tempfile
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp
        from canonical.runtime._zw_swe_terminal_ui import localize_package_ochiai
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Worded polynomial + domain constraint solving (zero-regex)
        q1 = core.solve_universal({
            "kind": "math",
            "query": "Find positive x if x squared minus five x plus six equals zero",
        })
        self.assertEqual(q1.get("status"), "solved", q1)
        self.assertEqual(q1.get("answer"), [2, 3])
        q2 = core.solve_universal({
            "kind": "math",
            "query": "Find largest positive x if x squared minus five x plus six equals zero",
        })
        self.assertEqual(q2.get("status"), "solved", q2)
        self.assertEqual(q2.get("answer"), 3)

        # 2. General stateful multi-method class synthesis (`MinStack` + `LRUCache`)
        ms = core.solve_universal({
            "kind": "python",
            "spec": "Implement MinStack with push(x), pop(), top(), getMin()",
            "tests": [
                "s = MinStack(); s.push(-2); s.push(0); s.push(-3); assert s.getMin() == -3; s.pop(); assert s.top() == 0; assert s.getMin() == -2",
            ],
        })
        self.assertEqual(ms.get("status"), "solved", ms)
        self.assertTrue(ms.get("verified"), ms)
        self.assertEqual(ms.get("func_name"), "MinStack")

        lru = core.solve_universal({
            "kind": "python",
            "spec": "Implement LRUCache(capacity) with get(key) and put(key, val)",
            "tests": [
                "c = LRUCache(2); c.put(1, 1); c.put(2, 2); assert c.get(1) == 1; c.put(3, 3); assert c.get(2) == -1",
            ],
        })
        self.assertEqual(lru.get("status"), "solved", lru)
        self.assertTrue(lru.get("verified"), lru)
        self.assertEqual(lru.get("func_name"), "LRUCache")

        # 3. ARC-NEST multi-object ray-cast + directional gravity slide
        ray = avp.solve_task({
            "train": [
                {"input": [[2, 0, 0, 1], [0, 0, 0, 0]], "output": [[2, 2, 2, 1], [0, 0, 0, 0]]},
                {"input": [[0, 2, 0, 0, 1]], "output": [[0, 2, 2, 2, 1]]},
            ],
            "test": [{"input": [[2, 0, 0, 0, 1]]}],
        })
        self.assertEqual(ray.get("status"), "SOLVED_CANDIDATES")
        self.assertEqual(ray["program_invention"]["attempts"][0]["predictions"], [[[2, 2, 2, 2, 1]]])
        rel_ray = avp.solve_task_arc_nest_relational({
            "train": [
                {"input": [[2, 0, 0, 0, 1], [0, 0, 0, 0, 0]], "output": [[2, 2, 2, 2, 1], [0, 0, 0, 0, 0]]},
                {"input": [[0, 2, 0, 0, 0, 1]], "output": [[0, 2, 2, 2, 2, 1]]},
            ],
            "test": [{"input": [[2, 0, 0, 0, 0, 1]]}],
        })
        self.assertEqual(rel_ray.get("engine"), "arc_nest_ray_cast")
        self.assertEqual(rel_ray["attempts"][0]["predictions"], [[[2, 2, 2, 2, 2, 1]]])

        grav = avp.solve_task({
            "train": [{"input": [[3, 0], [0, 2], [0, 0]], "output": [[0, 0], [0, 0], [3, 2]]}],
            "test": [{"input": [[4, 0], [0, 5], [0, 0]]}],
        })
        self.assertEqual(grav.get("status"), "SOLVED_CANDIDATES")
        self.assertEqual(grav["program_invention"]["attempts"][0]["predictions"], [[[0, 0], [0, 0], [4, 5]]])

        # 4. Prebound symbol Ochiai tracing in `localize_package_ochiai` (no NameError on inline tests)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "math_mod.py").write_text("def inc(x):\n    return x + 2\n", encoding="utf-8")
            loc = localize_package_ochiai(root, ["math_mod.py"], ["assert inc(1) == 2"])
            self.assertTrue(loc.get("ranked_sites"), loc)
            self.assertEqual(loc["ranked_sites"][0]["file"], "math_mod.py")
            self.assertEqual(loc["ranked_sites"][0]["line"], 2)

        # 5. Federated schema normalization fixes (`EXACT_RATIONAL_POLYTOPE_SOLVER` rows alias + fail-closed guard, `CAD_PARTSPEC_GENERATOR` string spec)
        poly_fail = run_federated_engine("EXACT_RATIONAL_POLYTOPE_SOLVER", {"rows": [{"x": 1, "y": 2}, {"x": 2, "y": 4}]})
        self.assertFalse(poly_fail.get("pass"), poly_fail)
        poly = run_federated_engine(
            "EXACT_RATIONAL_POLYTOPE_SOLVER",
            {"rows": [{"x": 1, "y": 2}, {"x": 2, "y": 4}], "feature_semantics_bound": True, "observation_intervals_sound": True},
        )
        self.assertTrue(poly.get("pass"), poly)
        cad = run_federated_engine("CAD_PARTSPEC_GENERATOR", {"spec": "box 10x10x10"})
        self.assertTrue(cad.get("pass"), cad)

        # 6. 10 newly wired high-leverage hidden gems
        for kname in (
            "edit_kind_choice",
            "small_passing_patch_place",
            "patch_verdict_amplification",
            "what_transfers",
            "what_an_experience_can_own",
            "instant_learning_boundary_probe",
            "demonstration_choice",
            "option_preserving_capability_optimizer",
            "structured_method_certificate",
            "python_software_acceptance_spec",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_54_phase_omega18_trie_patchpilot_celltree_viking_skillrl_8gems(self) -> None:
        from pathlib import Path
        import tempfile
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp
        from canonical.runtime._zw_swe_terminal_ui import ground_ui_dual_stream, localize_package_ochiai
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()

        # 1. Recursive prefix-tree / Trie & Graph state-machine greenfield synthesis
        tr = core.solve_universal({
            "kind": "python",
            "spec": "Implement Trie with insert(word), search(word), startsWith(prefix)",
            "tests": ['t = Trie(); t.insert("apple"); assert t.search("apple") is True; assert t.search("app") is False; assert t.startsWith("app") is True'],
        })
        self.assertEqual(tr.get("status"), "solved", tr)
        self.assertTrue(tr.get("verified"), tr)
        self.assertEqual(tr.get("func_name"), "Trie")

        gr = core.solve_universal({
            "kind": "python",
            "spec": "Implement GraphConn with addEdge(u, v) and isConnected(src, dst)",
            "tests": ["g = GraphConn(); g.addEdge(1, 2); g.addEdge(2, 3); assert g.isConnected(1, 3) is True; assert g.isConnected(1, 4) is False"],
        })
        self.assertEqual(gr.get("status"), "solved", gr)
        self.assertTrue(gr.get("verified"), gr)

        # 2. PatchPilot failing-test import fallback + 1-hop caller/callee AST slice
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "helper.py").write_text("def leaf():\n    return 0\n\ndef entry():\n    return leaf()\n", encoding="utf-8")
            loc = localize_package_ochiai(
                root,
                ["helper.py"],
                ["from helper import entry\nassert entry() == 1"],
            )
            self.assertTrue(loc.get("ranked_sites"), loc)
            self.assertTrue(loc.get("ast_slice"), loc)
            self.assertIn("entry", loc["ast_slice"][0]["callers"] + [loc["ast_slice"][0]["symbol"]])

        # 3. OpenViking --skill memory consolidation + SkillRL contrastive failure pruning
        core.jit_kb.viking_put("viking://skills/dup_a", l0_abstract="clamp guard", l2_detail="x = max(0, x)", q_value=0.4)
        core.jit_kb.viking_put("viking://skills/dup_b", l0_abstract="clamp guard", l2_detail="x = max(0, x)", q_value=0.9)
        core.jit_kb.viking_put("viking://skills/stale", l0_abstract="bad patch", l2_detail="return None", q_value=0.05)
        cons = core.viking_consolidate()
        self.assertGreaterEqual(cons["merged"], 1)
        self.assertGreaterEqual(cons["pruned"], 1)

        core.record_contrastive_failure("swe", "zero_div", "return 0", reason="fails negative tests")
        self.assertIn("return 0", core.jit_kb.query_forbidden_patterns("swe", "zero_div"))

        # 4. OSCAR textualized SoM descriptors in dual-stream GUI grounder
        ui_out = ground_ui_dual_stream(
            "click blue button",
            pixel_grid=[[0, 0, 0, 0], [0, 2, 2, 0], [0, 0, 0, 0]],
            color_labels={2: "blue"},
        )
        self.assertIsNotNone(ui_out)
        self.assertTrue(ui_out.get("textualized_som"), ui_out)

        # 5. ARC-NEST nested-frame 2D periodic band repair + CellTree neighborhood induction
        nf = avp.solve_task_arc_nest_relational({
            "train": [
                {
                    "input": [
                        [5, 5, 5, 5, 5, 5],
                        [5, 1, 2, 1, 2, 5],
                        [5, 3, 0, 3, 4, 5],
                        [5, 1, 2, 0, 2, 5],
                        [5, 3, 4, 3, 4, 5],
                        [5, 5, 5, 5, 5, 5],
                    ],
                    "output": [
                        [5, 5, 5, 5, 5, 5],
                        [5, 1, 2, 1, 2, 5],
                        [5, 3, 4, 3, 4, 5],
                        [5, 1, 2, 1, 2, 5],
                        [5, 3, 4, 3, 4, 5],
                        [5, 5, 5, 5, 5, 5],
                    ],
                }
            ],
            "test": [
                {
                    "input": [
                        [7, 7, 7, 7, 7, 7],
                        [7, 8, 9, 8, 9, 7],
                        [7, 6, 0, 6, 4, 7],
                        [7, 8, 9, 8, 0, 7],
                        [7, 6, 4, 6, 4, 7],
                        [7, 7, 7, 7, 7, 7],
                    ]
                }
            ],
        })
        self.assertEqual(nf.get("engine"), "arc_nest_nested_periodic_frame")
        self.assertEqual(nf["attempts"][0]["predictions"][0][2][2], 4)
        self.assertEqual(nf["attempts"][0]["predictions"][0][3][4], 9)

        # 6. 9 newly wired core modules
        for kname in (
            "capability_receipt_lane",
            "module_invocation_evidence",
            "r2_direct_route_dynamic_admission",
            "root3_three_class_attempt_authorizer",
            "assurance_closure_compiler",
            "professional_quality_scoped_evidence_overlay",
            "p3_conditioned_policy_adequacy_registry",
            "local_thermometer",
            "capability_enroll_certified",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_55_phase_omega19_codeplan_rset_tmap_ufo2_mirix_arcgraph_8gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime._zw_swe_terminal_ui import ground_ui_dual_stream
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp

        core = UnifiedZeroWeightCoreV1()

        # 1. Compositional container-pair ADTs: RandomizedSet (dict+list) & TimeMap (dict+bisect)
        rset = core.solve_universal({
            "kind": "python",
            "spec": "Implement RandomizedSet with insert(val), remove(val), getRandom()",
            "tests": [
                "rs = RandomizedSet(); assert rs.insert(1) is True; assert rs.insert(1) is False; "
                "assert rs.insert(2) is True; assert rs.remove(1) is True; assert rs.getRandom() == 2"
            ],
        })
        self.assertEqual(rset.get("status"), "solved", rset)
        self.assertTrue(rset.get("verified"), rset)

        tmap = core.solve_universal({
            "kind": "python",
            "spec": "Implement TimeMap with set(key, value, timestamp) and get(key, timestamp)",
            "tests": [
                "tm = TimeMap(); tm.set('foo', 'bar', 1); assert tm.get('foo', 1) == 'bar'; "
                "assert tm.get('foo', 3) == 'bar'; tm.set('foo', 'bar2', 4); assert tm.get('foo', 4) == 'bar2'"
            ],
        })
        self.assertEqual(tmap.get("status"), "solved", tmap)
        self.assertTrue(tmap.get("verified"), tmap)

        # 2. CodePlan Change-May-Impact multi-file dependency propagation
        plan = core.plan_change_may_impact(
            {
                "core.py": "def compute_tax(rate):\n    return rate * 1.1\n",
                "billing.py": "from core import compute_tax\ndef invoice(r):\n    return compute_tax(r)\n",
                "test_billing.py": "from billing import invoice\ndef test_inv():\n    assert invoice(10) == 11\n",
            },
            ["compute_tax"],
        )
        self.assertIn("billing.py", plan["impacted_files"])

        # 3. MIRIX-2.0 budgeted n-ary provenance hypergraph + AutoDream anchor merge
        core.mirix_record_nary(["compute_tax", "billing.invoice"], "depends_on", source_uri="viking://swe/billing")
        core.mirix_record_nary(["compute_tax", "billing.invoice"], "depends_on", source_uri="viking://swe/test_billing")
        mq = core.mirix_query_budgeted("compute_tax depends", budget=2)
        self.assertEqual(mq["total_indexed"], 1)
        self.assertEqual(len(mq["frames"][0]["sources"]), 2)

        # 4. UFO2 IoU > 0.10 A11y/Pixel deduplication & Puppeteer API-first hint
        ui_out = ground_ui_dual_stream(
            "save file green button",
            a11y_nodes=[{"id": "a1", "role": "button", "name": "cancel", "bbox": [1.0, 1.0, 3.0, 2.0], "is_leaf": True}],
            pixel_grid=[[0, 0, 0, 0], [0, 3, 3, 0], [0, 0, 0, 0]],
            color_labels={3: "green"},
        )
        self.assertIsNotNone(ui_out)
        self.assertGreaterEqual(ui_out.get("ufo2_iou_dedup_dropped", 0), 1)
        self.assertEqual(ui_out.get("api_first_hint"), "puppeteer_native_api_preferred")

        # 5. ARCGraph size-ranked multi-object recolor (same-color blocks where local N4 fails, only global CC size wins)
        sr = avp.solve_task_arc_nest_relational({
            "train": [
                {
                    "input": [
                        [1, 1, 0, 1, 1, 1],
                        [1, 1, 0, 1, 1, 1],
                        [1, 1, 0, 1, 1, 1],
                    ],
                    "output": [
                        [8, 8, 0, 9, 9, 9],
                        [8, 8, 0, 9, 9, 9],
                        [8, 8, 0, 9, 9, 9],
                    ],
                }
            ],
            "test": [
                {
                    "input": [
                        [3, 3, 3, 0, 3, 3],
                        [3, 3, 3, 0, 3, 3],
                        [3, 3, 3, 0, 3, 3],
                    ]
                }
            ],
        })
        self.assertEqual(sr.get("engine"), "arc_nest_object_size_rank")
        self.assertEqual(sr["attempts"][0]["predictions"][0][0], [9, 9, 9, 0, 8, 8])

        # 6. 8 newly wired >=400L core modules
        for kname in (
            "same_identity_supervisor_credited",
            "field_scoped_work_unit_validity_guard",
            "d_finality_bound_material_compiler",
            "composition_runtime_channel_guard",
            "composition_state_capsule_guard",
            "escape_gap_a_policy_cover_adapter",
            "cross_document_effect_semantic_lattice",
            "terminal_parent_portfolio_runner",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_56_phase_omega20_browser_ratelimit_astgrep_physics_cli_d4_8gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp

        core = UnifiedZeroWeightCoreV1()

        # 1. Cursor History (BrowserHistory) & Cooldown Rate Limiter (LoggerRateLimiter)
        bh = core.solve_universal({
            "kind": "python",
            "spec": "Implement BrowserHistory(homepage) with visit(url), back(steps), forward(steps)",
            "tests": [
                "bh = BrowserHistory('a.com'); bh.visit('b.com'); bh.visit('c.com'); "
                "assert bh.back(1) == 'b.com'; assert bh.back(1) == 'a.com'; "
                "assert bh.forward(1) == 'b.com'; bh.visit('d.com'); assert bh.forward(2) == 'd.com'"
            ],
        })
        self.assertEqual(bh.get("status"), "solved", bh)
        self.assertTrue(bh.get("verified"), bh)

        rl = core.solve_universal({
            "kind": "python",
            "spec": "Implement LoggerRateLimiter with shouldPrintMessage(timestamp, message)",
            "tests": [
                "lg = LoggerRateLimiter(); assert lg.shouldPrintMessage(1, 'foo') is True; "
                "assert lg.shouldPrintMessage(2, 'bar') is True; assert lg.shouldPrintMessage(3, 'foo') is False; "
                "assert lg.shouldPrintMessage(11, 'foo') is True"
            ],
        })
        self.assertEqual(rl.get("status"), "solved", rl)
        self.assertTrue(rl.get("verified"), rl)

        # 2. ast-grep stdlib metavariable rewrite
        rw = core.ast_metavar_rewrite(
            "def f(log):\n    log.warn('hi', x=1)\n    return log.warn('bye')\n",
            "$OBJ.warn($$$ARGS)",
            "$OBJ.warning($$$ARGS)",
        )
        self.assertTrue(rw["rewritten"])
        self.assertEqual(rw["matches"], 2)
        self.assertIn("log.warning('hi', x=1)", rw["code"])

        # 3. Zero-regex SI dimensional physics solver
        f_out = core.solve_universal({"kind": "math", "query": "A 5 kg object accelerates at 4 m/s^2. What force in Newtons acts on it?"})
        self.assertEqual(f_out.get("status"), "solved", f_out)
        self.assertEqual(f_out.get("answer"), 20)

        # 4. Early CLI step invariant trap detection (arXiv:2607.09510)
        cli_chk = core.verify_cli_step_invariant("sed -i 's/a/b/' cfg.ini", 0, pre_hash="aaa", post_hash="aaa")
        self.assertTrue(cli_chk["decisive_error_detected"])
        self.assertIn("silent_noop_unchanged_state", cli_chk["signals"])

        # 5. ARC-NEST D4 symmetry completion (identical N4 signatures -> CellTree fails, only symmetry_h solves)
        sym = avp.solve_task_arc_nest_relational({
            "train": [
                {
                    "input": [[1, 0, 2, 1], [2, 0, 1, 2]],
                    "output": [[1, 2, 2, 1], [2, 1, 1, 2]],
                }
            ],
            "test": [
                {"input": [[5, 0, 6, 5], [6, 0, 5, 6]]}
            ],
        })
        self.assertEqual(sym.get("engine"), "arc_nest_symmetry_h")
        self.assertEqual(sym["attempts"][0]["predictions"][0], [[5, 6, 6, 5], [6, 5, 5, 6]])

        # 6. 8 newly wired >=480L core modules
        for kname in (
            "verify_bound_capability_provenance",
            "gdpval_objective_artifact_criteria",
            "same_identity_supervisor_credited_v1",
            "instruction_authority_invariant",
            "r2_explicit_numeric_comparison_direct_adequacy",
            "python_repair_measured_acceptance_controller",
            "terminal_autopilot_executor_refinement_proof",
            "python_crossfile_edit_choreograph",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_57_phase_omega21_freqstack_median_reporepair_stoich_lse_arcvsa_8gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp

        core = UnifiedZeroWeightCoreV1()

        # 1. FreqStack & MedianFinder stateful class synthesis
        fs = core.solve_universal({
            "kind": "python",
            "spec": "Implement FreqStack with push(val) and pop() returning most frequent element",
            "tests": [
                "fs = FreqStack(); fs.push(5); fs.push(7); fs.push(5); fs.push(7); fs.push(4); fs.push(5); "
                "assert fs.pop() == 5; assert fs.pop() == 7; assert fs.pop() == 5; assert fs.pop() == 4"
            ],
        })
        self.assertEqual(fs.get("status"), "solved", fs)
        self.assertTrue(fs.get("verified"), fs)

        mf = core.solve_universal({
            "kind": "python",
            "spec": "Implement MedianFinder with addNum(num) and findMedian()",
            "tests": [
                "mf = MedianFinder(); mf.addNum(1); mf.addNum(2); assert mf.findMedian() == 1.5; "
                "mf.addNum(3); assert mf.findMedian() == 2.0"
            ],
        })
        self.assertEqual(mf.get("status"), "solved", mf)
        self.assertTrue(mf.get("verified"), mf)

        # 2. RepoRepair C(n,k) combinatorial multi-file patch verifier
        comb = core.verify_combinatorial_patches(
            {"a.py": "x = 1", "b.py": "y = 1"},
            {"a.py": ["x = 0", "x = 2"], "b.py": ["y = 3"]},
            lambda repo: repo["a.py"] == "x = 2" and repo["b.py"] == "y = 3",
        )
        self.assertTrue(comb["repaired"])
        self.assertEqual(comb["k"], 2)

        # 3. Zero-regex chemical stoichiometry balancer
        chem = core.solve_universal({"kind": "math", "query": "Balance the chemical equation H2 + O2 -> H2O"})
        self.assertEqual(chem.get("status"), "solved", chem)
        self.assertEqual(chem.get("answer"), "2 H2 + O2 -> 2 H2O")

        # 4. LSE single-step delta evolution
        lse_bad = core.lse_evolve_step("edit_a", 0.50, "noop", 0.50)
        self.assertFalse(lse_bad["promoted"])
        lse_ok = core.lse_evolve_step("edit_a", 0.50, "guard_none", 0.90)
        self.assertTrue(lse_ok["promoted"])

        # 5. ARC-VSA partitioned-region marker fill (54d9e175 pattern)
        mp = avp.solve_task_arc_nest_relational({
            "train": [
                {
                    "input": [
                        [2, 0, 5, 0, 3],
                        [0, 0, 5, 0, 0],
                        [5, 5, 5, 5, 5],
                        [0, 4, 5, 0, 6],
                        [0, 0, 5, 0, 0],
                    ],
                    "output": [
                        [2, 2, 5, 3, 3],
                        [2, 2, 5, 3, 3],
                        [5, 5, 5, 5, 5],
                        [4, 4, 5, 6, 6],
                        [4, 4, 5, 6, 6],
                    ],
                }
            ],
            "test": [
                {
                    "input": [
                        [0, 7, 5, 0, 8],
                        [0, 0, 5, 0, 0],
                        [5, 5, 5, 5, 5],
                        [9, 0, 5, 1, 0],
                        [0, 0, 5, 0, 0],
                    ]
                }
            ],
        })
        self.assertEqual(mp.get("engine"), "arc_nest_marker_region_fill")
        self.assertEqual(mp["attempts"][0]["predictions"][0][0], [7, 7, 5, 8, 8])

        # 6. 8 newly wired >=470L core modules
        for kname in (
            "baselkit_sa_ccr_52293ef9",
            "r2_docx_json_direct_adequacy",
            "test_reconcile_frontier_mirrors",
            "root3_runtime_process_universe",
            "execute_v1",
            "cross_document_effect_semantic_lattice_verify_v8",
            "current_one_shot_projection",
            "professional_artifact_hard_defect_preflight",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_58_phase_omega22_wildcard_trie_uct_latentsift_sat_ode_audit_arc_8gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp

        core = UnifiedZeroWeightCoreV1()

        # 1. Wildcard-DFS Trie (`WordDictionary` with `.` wildcard)
        wd = core.solve_universal({
            "kind": "python",
            "spec": "Implement WordDictionary with addWord(word) and search(word) supporting '.' wildcard",
            "tests": [
                "wd = WordDictionary(); wd.addWord('bad'); wd.addWord('dad'); wd.addWord('mad'); "
                "assert wd.search('pad') is False; assert wd.search('bad') is True; "
                "assert wd.search('.ad') is True; assert wd.search('b..') is True"
            ],
        })
        self.assertEqual(wd.get("status"), "solved", wd)
        self.assertTrue(wd.get("verified"), wd)

        # 2. SWE-Search UCT + hindsight feedback + LatentSift execution-free pre-filter
        uct = core.swe_search_uct(
            [
                {"id": "n1", "visits": 2, "value": 0.0, "tests_passed": 0, "patch_lines": 5},
                {"id": "n2", "visits": 1, "value": 1.0, "tests_passed": 3, "patch_lines": 2},
                {"id": "n3", "visits": 0, "value": 0.0},
            ],
            hindsight_note="Guard None before indexing",
        )
        self.assertEqual(uct["selected"]["id"], "n3", uct)
        self.assertEqual(uct["best_resolved"]["id"], "n2", uct)

        ls = core.latentsift_rank(
            [
                "def f(x):\n    if x is None:\n        return 0\n    return len(x)\n",
                "def bad(: pass",
                "x = 999",
            ],
            pos_bank=["def g(a):\n    if a is None:\n        return 0\n    return len(a)\n"],
            neg_bank=["x = 999"],
            top_k=1,
        )
        self.assertEqual(len(ls["kept_candidates"]), 1, ls)
        self.assertIn("len(x)", ls["kept_candidates"][0])
        self.assertEqual(ls["filtered_count"], 2, ls)

        # 3. Zero-regex propositional SAT / DPLL solver & 1st-order ODE solver
        sat = core.solve_universal({
            "kind": "math",
            "query": "Find boolean values for A, B, C satisfying (A or B) and (not A or C) and (not B or not C) and A",
        })
        self.assertEqual(sat.get("status"), "solved", sat)
        self.assertEqual(sat.get("answer"), {"A": True, "B": False, "C": True}, sat)

        unsat = core.solve_universal({
            "kind": "math",
            "query": "Find boolean values satisfying (p -> q) and p and not q",
        })
        self.assertEqual(unsat.get("answer"), "UNSATISFIABLE", unsat)

        ode1 = core.solve_universal({"kind": "math", "query": "Solve the ODE dy/dx = 2*y with y(0) = 3"})
        self.assertEqual(ode1.get("answer"), "3*exp(2*x)", ode1)
        ode2 = core.solve_universal({"kind": "math", "query": "Solve the ODE dy/dx = 2*y + 4 with y(0) = 1"})
        self.assertEqual(ode2.get("answer"), "3*exp(2*x) - 2", ode2)
        ode3 = core.solve_universal({"kind": "math", "query": "Solve the ODE dy/dx = 3*x^2 with y(1) = 4"})
        self.assertEqual(ode3.get("answer"), "x^3+3", ode3)
        ode4 = core.solve_universal({"kind": "math", "query": "Solve the ODE dy/dx = 2*x*y with y(0) = 5"})
        self.assertEqual(ode4.get("answer"), "5*exp(x^2)", ode4)

        # 4. MiroThinker-H1 local + global evidence-chain auditor
        core.jit_kb.viking_put(
            "viking://facts/cache_o22",
            l0_abstract="Warming cache reduces p99 latency",
            l1_overview="Cache hit eliminates DB roundtrip",
            l2_detail="Measured 40ms -> 2ms",
            q_value=0.9,
        )
        aud_ok = core.audit_evidence_chain(
            [{"claim": "Warming cache reduces p99 latency", "evidence_uri": "viking://facts/cache_o22"}],
            "Warming cache reduces p99 latency",
        )
        self.assertTrue(aud_ok["verified"], aud_ok)
        self.assertEqual(aud_ok["broken_steps"], [], aud_ok)

        aud_bad = core.audit_evidence_chain(
            [{"claim": "Unverified claim", "verified": False}],
            "Unverified claim",
        )
        self.assertFalse(aud_bad["verified"], aud_bad)
        self.assertEqual(aud_bad["broken_steps"], [0], aud_bad)

        # 5. ARC-NEST border-edge projection & anchor sprite-stamping (gravity keeps both rows; edge projection collapses to top edge)
        ray_bp = avp.solve_task_arc_nest_relational({
            "train": [{
                "input": [[0, 0, 0], [0, 3, 0], [0, 5, 0]],
                "output": [[0, 5, 0], [0, 0, 0], [0, 0, 0]],
            }],
            "test": [{
                "input": [[0, 0, 0], [0, 7, 0], [0, 9, 0]],
            }],
        })
        self.assertEqual(ray_bp.get("engine"), "arc_nest_border_projection_up_edge")
        self.assertEqual(ray_bp["attempts"][0]["predictions"][0], [[0, 9, 0], [0, 0, 0], [0, 0, 0]])

        stamp = avp.solve_task_arc_nest_relational({
            "train": [{
                "input": [
                    [2, 2, 0, 0, 0],
                    [2, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0],
                    [0, 0, 0, 4, 0],
                    [0, 0, 0, 0, 0],
                ],
                "output": [
                    [2, 2, 0, 0, 0],
                    [2, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0],
                    [0, 0, 0, 4, 4],
                    [0, 0, 0, 4, 0],
                ],
            }],
            "test": [{
                "input": [
                    [2, 2, 0, 0, 0],
                    [2, 0, 0, 0, 0],
                    [0, 0, 0, 0, 0],
                    [0, 0, 6, 0, 0],
                    [0, 0, 0, 0, 0],
                ],
            }],
        })
        self.assertEqual(stamp.get("engine"), "arc_nest_sprite_stamp")
        self.assertEqual(stamp["attempts"][0]["predictions"][0][3], [0, 0, 6, 6, 0])
        self.assertEqual(stamp["attempts"][0]["predictions"][0][4], [0, 0, 6, 0, 0])

        # 6. 8 newly wired >=466L core modules
        for kname in (
            "objective_evidence_unit_extract",
            "r2_typed_json_transform_direct_adequacy",
            "root3_zero_ambient_authority_carrier_probe",
            "capability_enrollment_gate",
            "field_scoped_authority_projection_gate",
            "r3_raw_success_checkpoint_verifier",
            "cross_document_effect_semantic_lattice_verify_v7",
            "cross_document_effect_semantic_lattice_verify_v6",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_59_phase_omega23_kth_dijkstra_recurrence_cwa_arise_arc2stage_8gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime import arc_visual_program_invention_adapter_v1 as avp

        core = UnifiedZeroWeightCoreV1()

        # 1. KthLargest min-heap streaming ADT (Family M)
        kl = core.solve_universal({
            "kind": "python",
            "spec": "Implement KthLargest(k, nums) with add(val) returning kth largest element",
            "tests": [
                "kl = KthLargest(3, [4, 5, 8, 2]); assert kl.add(3) == 4; "
                "assert kl.add(5) == 5; assert kl.add(10) == 5; assert kl.add(9) == 8"
            ],
        })
        self.assertEqual(kl.get("status"), "solved", kl)
        self.assertTrue(kl.get("verified"), kl)

        # 2. Weighted Dijkstra shortest_path synthesis
        sp = core.solve_universal({
            "kind": "python",
            "spec": "Write shortest_path(n, edges, src, dst) returning min weighted distance or -1",
            "tests": [
                "assert shortest_path(4, [(0,1,4),(0,2,1),(2,1,2),(1,3,1)], 0, 3) == 4",
                "assert shortest_path(3, [(0,1,2)], 0, 2) == -1",
            ],
        })
        self.assertEqual(sp.get("status"), "solved", sp)
        self.assertTrue(sp.get("verified"), sp)

        # 3. Linear recurrence exact Fraction solver
        rec = core.solve_universal({
            "kind": "math",
            "query": "Solve recurrence a(n) = 3*a(n-1) - 2*a(n-2) with a(0)=1, a(1)=3, find a(5)",
        })
        self.assertEqual(rec.get("status"), "solved", rec)
        self.assertEqual(rec.get("answer"), 63, rec)

        # 4. Inline CWA multi-hop syllogism (fixes static KB Redis->6379 hijack)
        syl = core.solve_universal({
            "kind": "knowledge",
            "query": "Every microservice that caches tokens uses Redis. AuthService is a microservice that caches tokens. Nothing using Redis runs without TLS. Does AuthService run with TLS?",
        })
        self.assertEqual(syl.get("status"), "answered", syl)
        self.assertIs(syl.get("answer"), True, syl)

        # 5. ARISE intra-procedural def-use slicing
        slc = core.def_use_slice("def f(x):\n    y = x + 1\n    z = 99\n    return y * 2\n", "y")
        self.assertTrue(slc["sliced"], slc)
        self.assertEqual(slc["lines"], [2, 4], slc)

        # 6. ARC-NEST 2-stage shape-changing composition (`crop_nz -> flip_h`)
        r2s = avp.solve_task_arc_nest_relational({
            "train": [{"input": [[0, 0, 0, 0], [0, 1, 2, 0], [0, 3, 0, 0], [0, 0, 0, 0]], "output": [[2, 1], [0, 3]]}],
            "test": [{"input": [[0, 0, 0, 0], [0, 4, 5, 0], [0, 6, 0, 0], [0, 0, 0, 0]]}],
        })
        self.assertEqual(r2s.get("engine"), "arc_nest_rule_compose_2stage")
        self.assertEqual(r2s["attempts"][0]["predictions"][0], [[5, 4], [0, 6]])

        # 7. 8 newly wired 649L-1773L mega-engines
        for kname in (
            "diagnostics_perf_and_design_engine_v1",
            "the_demand_is_learned_from_the_run_v1",
            "cow_lens_fuzz_and_negative_space_v1",
            "the_same_guard_twice_is_the_discriminator_v1",
            "verified_capability_bridge_index_v1",
            "osworld_v21_generic_policy_v1",
            "what_is_knowable_here_v1",
            "instant_learning_in_a_new_environment_v1",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_60_phase_omega24_anti_overfit_graph_grid_extremum_aimed_8gems(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime._zw_swe_terminal_ui import synthesize_structural_python_body

        core = UnifiedZeroWeightCoreV1()

        # 1. Graph topological feasibility (`can_finish`) + unseen cyclic test
        r_topo = core.solve_universal({
            "kind": "code",
            "name": "can_finish",
            "params": ["n", "prerequisites"],
            "examples": [
                ((2, [[1, 0]]), True),
                ((2, [[1, 0], [0, 1]]), False),
                ((3, [[1, 0], [2, 1]]), True),
            ],
        })
        self.assertEqual(r_topo.get("status"), "solved", r_topo)
        ns_topo: Dict[str, Any] = {}
        exec(r_topo["code"], ns_topo)
        self.assertIs(ns_topo[r_topo["func_name"]](3, [[1, 0], [0, 1], [2, 0]]), False)
        self.assertIs(ns_topo[r_topo["func_name"]](4, [[1, 0], [2, 1], [3, 2]]), True)

        # 2. 2D grid flood-fill (`num_islands`) + spiral matrix traversal (`spiral_order`)
        r_isl = core.solve_universal({
            "kind": "code",
            "name": "num_islands",
            "params": ["grid"],
            "examples": [
                (([["1", "1", "0"], ["1", "0", "0"], ["0", "0", "1"]],), 2),
                (([["1", "1", "1"], ["0", "1", "0"], ["1", "1", "1"]],), 1),
                (([["0", "0"], ["0", "0"]],), 0),
            ],
        })
        self.assertEqual(r_isl.get("status"), "solved", r_isl)
        ns_isl: Dict[str, Any] = {}
        exec(r_isl["code"], ns_isl)
        self.assertEqual(ns_isl[r_isl["func_name"]]([["1", "0", "1"], ["0", "1", "0"], ["1", "0", "1"]]), 5)

        r_spr = core.solve_universal({
            "kind": "code",
            "name": "spiral_order",
            "params": ["matrix"],
            "examples": [
                (([[1, 2, 3], [4, 5, 6], [7, 8, 9]],), [1, 2, 3, 6, 9, 8, 7, 4, 5]),
                (([[1, 2], [3, 4]],), [1, 2, 4, 3]),
                (([[7]],), [7]),
            ],
        })
        self.assertEqual(r_spr.get("status"), "solved", r_spr)
        ns_spr: Dict[str, Any] = {}
        exec(r_spr["code"], ns_spr)
        self.assertEqual(
            ns_spr[r_spr["func_name"]]([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]]),
            [1, 2, 3, 4, 8, 12, 11, 10, 9, 5, 6, 7],
        )

        # 3. Anti-overfit AST guard: reject shallow `2 % len(grid)` on nested grids
        bogus = synthesize_structural_python_body(
            ["grid"],
            [
                (([[1, 2], [3, 4], [5, 6]],), 2),
                (([[1, 2], [3, 4]],), 0),
            ],
        )
        self.assertTrue(bogus is None or "% len(" not in bogus, bogus)

        # 4. Symbolic calculus optimization (`Minimize`/`Maximize`, closed interval `[a, b]`, argmin)
        for q, exp in (
            ("Minimize f(x) = x^2 - 6*x + 13 for real x", 4),
            ("Maximize -2*x^2 + 8*x + 5 for real x", 13),
            ("Find the maximum of -x^3 + 3*x on [0, 2]", 2),
            ("Minimize x + 4/x for x > 0", 4),
            ("At what value of x is x^2 - 10*x + 29 minimized?", 5),
        ):
            ro = core.solve_universal({"kind": "math", "query": q})
            self.assertEqual(ro.get("status"), "solved", (q, ro))
            self.assertEqual(ro.get("answer"), exp, (q, ro))

        # 5. Stage 2c Aimed AST Edit + ARISE def-use slice + LatentSift (`kheapsort` `arr -> arr[k:]`)
        kheapsort_bug = (
            "import heapq\n\n"
            "def kheapsort(arr, k):\n"
            "    heap = arr[:k]\n"
            "    heapq.heapify(heap)\n"
            "    for x in arr:\n"
            "        yield heapq.heappushpop(heap, x)\n"
            "    while heap:\n"
            "        yield heapq.heappop(heap)\n"
        )
        res_kh = core.futamura.closed_loop_multifile_swe_repair(
            {"kheapsort.py": kheapsort_bug},
            [
                "assert list(kheapsort([1, 2, 3, 4, 5], 0)) == [1, 2, 3, 4, 5]",
                "assert list(kheapsort([3, 2, 1, 5, 4], 2)) == [1, 2, 3, 4, 5]",
                "assert list(kheapsort([5, 4, 3, 2, 1], 4)) == [1, 2, 3, 4, 5]",
            ],
        )
        self.assertEqual(res_kh.get("status"), "repaired", res_kh)
        self.assertIn("arr[k:]", res_kh.get("patched_source", ""), res_kh)

        # 6. 8 newly wired 594L-646L engines (with live functional checks)
        for kname in (
            "force_the_value_and_see_v1",
            "aimed_edits_from_the_program_and_the_failure_v1",
            "vocabulary_induction_v1",
            "safe_action_model_v1",
            "verified_zero_screenshot_action_cache_v1",
            "metamorphic_laws_v1",
            "an_actions_effect_is_a_provenance_map_v1",
            "the_record_is_the_commit_v1",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))
        zsc_fp = core.invoke_unwired_repo_capability(
            "zero_screenshot_cache",
            url="https://example.org/app",
            dom_nodes=[{"id": "save", "role": "button", "name": "Save"}],
            a11y_tree={"role": "RootWebArea", "children": [{"role": "button", "name": "Save"}]},
        )
        self.assertTrue(bool(zsc_fp.get("fingerprint")), zsc_fp)
        ml_chk = core.invoke_unwired_repo_capability("metamorphic_laws", name="sort", result=[1, 2, 3])
        self.assertEqual(ml_chk.get("violations"), [], ml_chk)

    def test_61_phase_omega25_kadane_dp_bayes_eigen_drs_aimed_8gems(self) -> None:
        """Phase Omega-25: All-negative Kadane, coin-change ways & LIS DP, exact Bayes &
        3x3 repeated eigenvalue snapping, transitive DRS + `whose` rule, fast aimed AST edits (<35 ms),
        bare_c_gcc schema parity, and all 8 newly-wired 532L-565L engines."""
        import ast
        import time
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime._zw_swe_terminal_ui import fast_aimed_ast_edits

        core = UnifiedZeroWeightCoreV1()

        # 1. Sound non-empty Kadane (`(head0, head0)` beats `(0, 0)` on all-negative inputs)
        r_kad = core.solve_universal({
            "kind": "python",
            "func_name": "max_subarray",
            "params": ["nums"],
            "examples": [(([-2, 1, -3, 4, -1, 2, 1, -5, 4],), 6), (([1],), 1), (([5, 4, -1, 7, 8],), 23)],
        })
        self.assertEqual(r_kad.get("status"), "solved", r_kad)
        ns_k: dict = {}
        exec(r_kad["code"], ns_k, ns_k)
        self.assertEqual(ns_k["max_subarray"]([-1, -2, -3]), -1, r_kad)

        # 2. Combinatorial coin-change ways & 1D LIS DP
        r_cw = core.solve_universal({
            "kind": "python",
            "func_name": "coin_ways",
            "params": ["coins", "amount"],
            "examples": [(([1, 2, 5], 5), 4), (([2], 3), 0), (([10], 10), 1)],
        })
        self.assertEqual(r_cw.get("status"), "solved", r_cw)
        ns_cw: dict = {}
        exec(r_cw["code"], ns_cw, ns_cw)
        self.assertEqual(ns_cw["coin_ways"]([1, 2, 3], 4), 4)

        r_lis = core.solve_universal({
            "kind": "python",
            "func_name": "lis_len",
            "params": ["nums"],
            "examples": [(([10, 9, 2, 5, 3, 7, 101, 18],), 4), (([0, 1, 0, 3, 2, 3],), 4), (([7, 7, 7],), 1)],
        })
        self.assertEqual(r_lis.get("status"), "solved", r_lis)
        ns_lis: dict = {}
        exec(r_lis["code"], ns_lis, ns_lis)
        self.assertEqual(ns_lis["lis_len"]([3, 10, 2, 1, 20]), 3)

        # 3. Exact rational Bayes & repeated 3x3 integer eigenvalue determinant snapping
        r_bay = core.solve_universal({
            "kind": "math",
            "math_prose": (
                "A disease affects 1% of a population. A test is 95% sensitive and has a 2% false positive rate. "
                "Given a positive test, what is the probability the person has the disease?"
            ),
        })
        self.assertEqual(r_bay.get("status"), "solved", r_bay)
        self.assertEqual(r_bay.get("answer"), "95/293", r_bay)

        r_eig = core.solve_universal({
            "kind": "math",
            "math_prose": "eigenvalues of [[2, 0, 0], [0, 3, 1], [0, 1, 3]]",
        })
        self.assertEqual(r_eig.get("status"), "solved", r_eig)
        self.assertEqual(r_eig.get("answer"), [2, 2, 4], r_eig)

        # 4. Transitive relational closure + possessive universal `whose` rule in DRS
        r_drs = core.solve_universal({
            "kind": "knowledge",
            "context": "Suppose server A depends on cache B, and cache B depends on disk C. Every node whose dependency fails enters degraded mode. Disk C fails.",
            "question": "Does server A enter degraded mode?",
        })
        self.assertEqual(r_drs.get("status"), "answered", r_drs)
        self.assertIs(r_drs.get("answer"), True, r_drs)

        # 5. Fast zero-deepcopy Aimed AST Edits (<35 ms) + bare_c_gcc schema parity
        kh_src = (
            "def k_heapsort(arr, k):\n"
            "    import heapq\n"
            "    heap = arr[:k]\n"
            "    heapq.heapify(heap)\n"
            "    for x in arr:\n"
            "        yield heapq.heappushpop(heap, x)\n"
            "    while heap:\n"
            "        yield heapq.heappop(heap)\n"
        )
        t0 = time.perf_counter()
        cands = fast_aimed_ast_edits(ast.parse(kh_src).body[0], ["arr", "k", "heap", "x"])
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(dt_ms, 35.0, dt_ms)
        self.assertTrue(any("arr[k:]" in ca["source"] for ca in cands))

        r_c = core.solve_universal({
            "kind": "swe",
            "files": {"main.c": "#include <assert.h>\nint add_one(int x) { return x - 1; }\nint main(void) { assert(add_one(4) == 5); return 0; }\n"},
            "tests": ["c_check"],
        })
        self.assertEqual(r_c.get("status"), "solved", r_c)
        self.assertTrue(r_c.get("repaired"), r_c)
        self.assertIn("main.c", r_c.get("files") or {})

        # 6. 8 newly wired 532L-565L engines
        for kname in (
            "causal_dataflow_graph_v1",
            "type_level_composer_v1",
            "deep_understanding_engine_v1",
            "taught_words_v1",
            "the_pre_state_is_the_missing_part_v1",
            "the_failed_attempt_is_free_v1",
            "the_goal_is_a_discriminator_v1",
            "multi_producer_normalization_v1",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_wave74_phase_omega26_upgrade_v1(self) -> None:
        """Phase Omega-26: 2-file simultaneous SWE co-repair, SWE-CEM-v2, Twelvefold Way, NIST/KB-pack, Polytope dict obs, Periodic ARC-AGI-2, ToolCUA + constraint polarity."""
        import tempfile
        from pathlib import Path
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import induce_cell_decision_tree

        core = UnifiedZeroWeightCoreV1()

        # 1. Simultaneous 2-file SWE co-repair + SWE-CEM-v2 contrastive pivot recording
        r_swe = core.solve_universal({
            "kind": "swe",
            "files": {
                "a.py": "def compute(x):\n    return x + 1\n",
                "b.py": "from a import compute\ndef scale(x):\n    return compute(x) * 2\n",
            },
            "tests": ["from b import scale\nassert scale(2) == 12\n"],
        })
        self.assertEqual(r_swe.get("status"), "solved", r_swe)
        self.assertTrue(r_swe.get("repaired"), r_swe)
        pivots = getattr(core.jit_kb, "_swe_cem_pivots", {})
        self.assertTrue(bool(pivots), "SWE-CEM-v2 pivot should be recorded")

        # 2. Stanley Twelvefold Way + Bell + exact Q recurrence + operator_acquisition order stats
        self.assertEqual(
            core.solve_universal({"kind": "knowledge", "question": "In how many ways can 5 distinguishable balls be placed into 3 indistinguishable non-empty boxes?"}).get("answer"),
            25,
        )
        self.assertEqual(core.solve_universal({"kind": "knowledge", "question": "What is the 5th Bell number?"}).get("answer"), 52)
        self.assertEqual(core.solve_universal({"kind": "knowledge", "question": "What is the next term in the sequence 1, 1, 2, 3, 5, 8, 13?"}).get("answer"), 21)
        self.assertEqual(core.solve_universal({"kind": "knowledge", "question": "What is the median of [5, 15, 7, 2]?"}).get("answer"), 6)

        # 3. NIST 298.15K thermochemistry + --kb-pack external TSV mounting
        r_chem = core.solve_universal({"kind": "knowledge", "question": "What is the standard enthalpy of formation of liquid water at 298K?"})
        self.assertIn("-285.83", str(r_chem.get("answer")))
        with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False) as tf:
            tf.write("xenon_hexafluoride\tmolar_mass\t245.28 g/mol\n")
            tpath = tf.name
        try:
            r_pack = core.solve_universal({"kind": "knowledge", "question": "What is the molar mass of xenon hexafluoride?", "kb_pack": tpath})
            self.assertIn("245.28", str(r_pack.get("answer")))
        finally:
            Path(tpath).unlink(missing_ok=True)

        # 4. EXACT_RATIONAL_POLYTOPE_SOLVER dict observation normalization + fail-closed check
        r_poly = run_federated_engine(
            "EXACT_RATIONAL_POLYTOPE_SOLVER",
            {
                "observations": [{"x": 1, "y": 3}, {"x": 2, "y": 5}],
                "queries": [{"x": 4}],
                "feature_semantics_bound": True,
                "observation_intervals_sound": True,
            },
        )
        self.assertTrue(r_poly.get("pass"), r_poly)
        self.assertEqual(r_poly.get("query_predictions"), [{"query_id": "q0", "prediction_interval": ["9", "9"]}], r_poly)
        r_poly_fc = run_federated_engine("EXACT_RATIONAL_POLYTOPE_SOLVER", {"observations": [{"x": 1, "y": 3}]})
        self.assertFalse(r_poly_fc.get("pass"), r_poly_fc)

        # 5. ARC-AGI-2 concentric frame, periodic tiling, & MDL cell decision tree
        arc_in = [[1, 0, 0, 0, 0], [0, 2, 0, 0, 0], [0, 0, 3, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]]
        arc_out = [[1, 1, 1, 1, 1], [1, 2, 2, 2, 1], [1, 2, 3, 2, 1], [1, 2, 2, 2, 1], [1, 1, 1, 1, 1]]
        arc_test = [[4, 0, 0, 0, 0], [0, 5, 0, 0, 0], [0, 0, 6, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 0, 0]]
        r_arc = core.solve_universal({"kind": "arc", "train": [{"input": arc_in, "output": arc_out}], "test": [{"input": arc_test}]})
        self.assertEqual(r_arc.get("status"), "solved", r_arc)
        self.assertEqual(r_arc["answer"][2][2], 6)

        ct = induce_cell_decision_tree([
            (((0, 0, 0, 0), (0, 2, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)), ((0, 0, 0, 0), (0, 2, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0))),
            (((0, 0, 0, 0), (0, 2, 0, 2), (0, 0, 0, 0), (0, 0, 0, 0)), ((0, 0, 0, 0), (0, 2, 2, 2), (0, 0, 0, 0), (0, 0, 0, 0))),
        ])
        self.assertIsNotNone(ct)
        self.assertEqual(ct[1](((0, 0, 0, 0, 0), (0, 3, 0, 0, 3), (0, 0, 0, 0, 0), (0, 0, 0, 0, 0)))[1], (0, 3, 3, 3, 3))

        # 6. ToolCUA CLI shortcut + hold_a_constraint_v1 polarity guard
        r_cua = core.solve_universal({"kind": "ui", "instruction": "Run chmod +x deploy.sh in bash", "cli_tools": ["bash"], "a11y_nodes": [{"id": "b1", "role": "button", "name": "Cancel"}]})
        self.assertEqual((r_cua.get("action") or {}).get("route"), "tool_cua_cli", r_cua)
        r_pol = core.solve_universal({
            "kind": "ui",
            "instruction": "Mark beta complete but leave alpha uncompleted",
            "a11y_nodes": [
                {"id": "n_alpha", "role": "checkbox", "name": "alpha", "bbox": [10, 10, 50, 30]},
                {"id": "n_beta", "role": "checkbox", "name": "beta", "bbox": [10, 50, 50, 70]},
            ],
        })
        self.assertEqual((r_pol.get("action") or {}).get("node_id"), "n_beta", r_pol)

        # 7. Remaining 12 wired modules
        for kname in (
            "operator_acquisition",
            "fact_conjunction_readers",
            "literal_defect",
            "differential_pin",
            "cow_test_runner",
            "observable_precondition_index",
            "python_source_move_symbol",
            "hold_a_constraint",
            "wave48_leapfrog",
            "swe_capability_matrix",
            "live_brain_route_admission",
            "interrogation",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))

    def test_wave74_phase_omega27_upgrade_v1(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
        from canonical.runtime.unified_hidden_capability_federation_v1 import audit_federated_contracts

        core = UnifiedZeroWeightCoreV1()

        # 1. Strict fail-closed federation audit
        aud = audit_federated_contracts()
        self.assertEqual(aud["total_engines"], 244, aud)
        self.assertGreaterEqual(aud["strict_fail_closed_on_empty"], 180, aud)

        # 2. Bare-C gcc repo repair (parameter/return swap + multi-file SWE percent & line parser)
        res_c = core.solve_repo_unified({
            "bounds.c": "int clamp(int x, int lo, int hi) {\n    if (x < lo) return lo;\n    if (x > hi) return lo;\n    return x;\n}\n",
            "test_bounds.c": "#include <assert.h>\nint clamp(int, int, int);\nint main(void) { assert(clamp(-5, 0, 10) == 0); assert(clamp(15, 0, 10) == 10); assert(clamp(4, 0, 10) == 4); return 0; }\n",
        }, "fix clamp")
        self.assertTrue(res_c.get("repaired"), res_c)

        res_pct = core.solve_universal({
            "kind": "swe",
            "files": {
                "pricing.py": "from discounts import apply_discount\ndef total(items, pct):\n    sub = sum(p * q for p, q in items)\n    return apply_discount(sub, pct)\n",
                "discounts.py": "def apply_discount(amount, pct):\n    return amount * (1 - pct)\n",
            },
            "tests": ["from pricing import total; assert abs(total([(10, 2), (5, 1)], 20) - 20.0) < 1e-6"],
        })
        self.assertEqual(res_pct.get("status"), "solved", res_pct)

        res_kv = core.solve_universal({
            "kind": "swe",
            "files": {
                "parser.py": "def parse_kv(text):\n    out = {}\n    for line in text.splitlines():\n        k, v = line.split(\"=\")\n        out[k] = v\n    return out\n",
            },
            "tests": ["from parser import parse_kv; assert parse_kv(\"  a = 1=2 \\n# comment\\n\\nb=3\") == {\"a\": \"1=2\", \"b\": \"3\"}"],
        })
        self.assertEqual(res_kv.get("status"), "solved", res_kv)

        # 3. Stateful ADT ops synthesis (`LRUCache`)
        res_lru = core.solve_universal({
            "kind": "synthesize",
            "spec": "Implement class LRUCache(capacity) with get(key) and put(key, val).",
            "class_name": "LRUCache",
            "init_args": [2],
            "ops": [("put", (1, 1), None), ("put", (2, 2), None), ("get", (1,), 1), ("put", (3, 3), None), ("get", (2,), -1), ("get", (3,), 3)],
        })
        self.assertEqual(res_lru.get("status"), "solved", res_lru)

        # 4. Orthogonal ray intersection ARC-2 (<1s) + HLE answer-type gate + Ghost spatial UI fallback
        res_ray = core.solve_universal({
            "kind": "arc",
            "train": [
                {"input": [[0, 2, 0, 0], [0, 0, 0, 0], [2, 0, 0, 0], [0, 0, 0, 0]], "output": [[0, 2, 0, 0], [0, 3, 0, 0], [2, 3, 0, 0], [0, 0, 0, 0]]},
                {"input": [[0, 0, 0, 4], [0, 0, 0, 0], [0, 0, 0, 0], [0, 4, 0, 0]], "output": [[0, 0, 0, 4], [0, 0, 0, 3], [0, 0, 0, 3], [0, 4, 3, 3]]},
            ],
            "test": [{"input": [[0, 0, 5, 0], [0, 0, 0, 0], [5, 0, 0, 0], [0, 0, 0, 0]]}],
        })
        self.assertEqual(res_ray.get("status"), "solved", res_ray)
        self.assertEqual(res_ray.get("answer"), [[0, 0, 5, 0], [0, 0, 3, 0], [5, 3, 3, 0], [0, 0, 0, 0]], res_ray)

        res_hle = core.solve_universal({"kind": "knowledge", "question": "What is the fine-structure constant alpha to 6 significant digits?"})
        self.assertEqual(res_hle.get("status"), "answered", res_hle)
        self.assertTrue(str(res_hle.get("answer") or "").startswith("0.007297"), res_hle)

        res_ui = core.solve_universal({
            "kind": "ui",
            "instruction": "Click the save floppy icon in the top toolbar",
            "a11y_nodes": [],
            "screenshot_rgb": (
                [[(240, 240, 240)] * 12]
                + [[(240, 240, 240)] * 2 + [(10, 10, 10)] * 3 + [(240, 240, 240)] * 7 for _ in range(3)]
                + [[(240, 240, 240)] * 12 for _ in range(8)]
            ),
        })
        self.assertEqual(res_ui.get("status"), "grounded", res_ui)
        self.assertEqual((res_ui.get("action") or {}).get("node_id"), "px_widget_0", res_ui)

        # 5. Newly surfaced Omega-27 modules + continual crystallization
        for kname in (
            "p3_bound_relevance_cegar",
            "automationbench_policy_v2",
            "goal_chase",
            "live_learning_cycle",
            "live_solver_families",
            "true_capability_harness",
            "cadquery_partspec",
        ):
            br = core.invoke_unwired_repo_capability(kname)
            self.assertTrue(br.get("available"), (kname, br))


if __name__ == "__main__":
    unittest.main()
