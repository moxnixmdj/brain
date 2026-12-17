"""Wave 60 / Iteration 7 Unification Verification Suite (0 weights, 0 quarantine).

Tests:
  1. GetafixASTMiner generalized AST schemas (`try_wrap`, `casefold`, `elif` boolop_extend,
     `import_add`, `receiver_swap`) + `SkillZip` `zip_on_write_prune`.
  2. ARC-AGI-2 relational/spatial synthesizers (`FLOOD_FILL_ENCLOSED`, `RAYCAST_PROJECTION`,
     `SYMMETRY_MASK_REPAIR`) on unseen held-out test grids.
  3. ARC-AGI-3 `TransitionDiffWorldEmulator` with `PRO-LONG` log query, `Twin` pre-reward
     goal discovery, and `OPINE` informative action prioritization via `solve_arc3_with_twin_prolong`.
  4. Unified `solve_repo_angelic_uir`, `solve_discrete_math`, `compile_instruction_contract`,
     and `zip_on_write_skill_compress` on `UnifiedZeroWeightCoreV1`.
  5. All 13 newly unified `90-220 KB` runtime/`swe_kernel` engines reachable, `causal_twin_solvers_v1`
     strictly absent from `sys.modules`, and `brain_unified_model_v1.py < 7,534` lines.
"""

from __future__ import annotations

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner


class TestIter7ZeroWeightUnificationV1(unittest.TestCase):
    def test_01_getafix_generalized_ast_classes_and_skillzip_prune(self) -> None:
        miner = GetafixASTMiner()
        dev_pairs = [
            (
                'from .mod import A\ndef f(x):\n    return int(x)\n',
                'from .mod import A, Err\ndef f(x):\n    try:\n        return int(x)\n    except ValueError as e:\n        raise RuntimeError(str(e)) from e\n',
            ),
            (
                'def g(cs):\n    if cs != "UTF-8":\n        return False\n    return True\n',
                'def g(cs):\n    if cs.lower() != "utf-8":\n        return False\n    return True\n',
            ),
            (
                'def h(s):\n    if isinstance(s, dict):\n        return 1\n    elif isinstance(s, list):\n        return 2\n    return 0\n',
                'def h(s):\n    if isinstance(s, dict):\n        return 1\n    elif isinstance(s, list) and len(s) > 0:\n        return 2\n    return 0\n',
            ),
            (
                'def k(cls, key):\n    return cls.__dict__[key]\n',
                'def k(cls, key):\n    return Base.__dict__[key]\n',
            ),
        ]
        fit = miner.fit(dev_pairs)
        self.assertGreater(fit["edit_events"], 0)

        blind_try = miner.explain_edit_class(
            'def p(val):\n    return float(val)\n',
            'def p(val):\n    try:\n        return float(val)\n    except TypeError:\n        return 0.0\n',
        )
        self.assertTrue(blind_try["covered"], msg=str(blind_try))
        self.assertIn("try_wrap", blind_try["matched_kinds"])

        blind_cf = miner.explain_edit_class(
            'def q(enc):\n    return enc == "ASCII"\n',
            'def q(enc):\n    return enc.lower() == "ascii"\n',
        )
        self.assertTrue(blind_cf["covered"], msg=str(blind_cf))
        self.assertIn("casefold", blind_cf["matched_kinds"])

        blind_elif = miner.explain_edit_class(
            'def r(d):\n    if d is None:\n        return 0\n    elif isinstance(d, dict):\n        return 1\n',
            'def r(d):\n    if d is None:\n        return 0\n    elif isinstance(d, dict) and d.keys():\n        return 1\n',
        )
        self.assertTrue(blind_elif["covered"], msg=str(blind_elif))

        # Zip-on-write compression keeps rules compact without error
        pruned = miner.zip_on_write_prune(max_templates=64)
        self.assertGreaterEqual(pruned, 0)

    def test_02_arc_flood_fill_raycast_and_symmetry_mask_repair(self) -> None:
        solver = ArcGestaltEStitchSolver()

        # 1. Enclosed background cavity flood-fill
        r_ff = solver.solve_task(
            [
                {
                    "input": [
                        [0, 0, 0, 0, 0],
                        [0, 2, 2, 2, 0],
                        [0, 2, 0, 2, 0],
                        [0, 2, 2, 2, 0],
                        [0, 0, 0, 0, 0],
                    ],
                    "output": [
                        [0, 0, 0, 0, 0],
                        [0, 2, 2, 2, 0],
                        [0, 2, 4, 2, 0],
                        [0, 2, 2, 2, 0],
                        [0, 0, 0, 0, 0],
                    ],
                },
            ],
            [
                {
                    "input": [
                        [0, 0, 0, 0, 0, 0],
                        [0, 3, 3, 3, 3, 0],
                        [0, 3, 0, 0, 3, 0],
                        [0, 3, 3, 3, 3, 0],
                    ]
                }
            ],
        )
        self.assertTrue(r_ff["solved_train"], msg=str(r_ff))
        self.assertEqual(r_ff["predictions"][0][2][2], 4)
        self.assertEqual(r_ff["predictions"][0][2][3], 4)
        self.assertEqual(r_ff["predictions"][0][0][0], 0)

        # 2. Directional raycast projection until barrier
        r_ray = solver.solve_task(
            [
                {
                    "input": [
                        [0, 0, 0, 0, 0],
                        [0, 5, 0, 0, 2],
                        [0, 0, 0, 0, 0],
                    ],
                    "output": [
                        [0, 0, 0, 0, 0],
                        [0, 5, 5, 5, 2],
                        [0, 0, 0, 0, 0],
                    ],
                },
                {
                    "input": [
                        [0, 0, 0, 0, 0],
                        [0, 0, 0, 0, 0],
                        [3, 0, 0, 8, 0],
                    ],
                    "output": [
                        [0, 0, 0, 0, 0],
                        [0, 0, 0, 0, 0],
                        [3, 3, 3, 8, 0],
                    ],
                },
            ],
            [
                {
                    "input": [
                        [0, 4, 0, 0, 0, 7],
                        [0, 0, 0, 0, 0, 0],
                    ]
                }
            ],
        )
        self.assertTrue(r_ray["solved_train"], msg=str(r_ray))
        self.assertEqual(r_ray["predictions"][0][0], [0, 4, 4, 4, 4, 7])

        # 3. Masked occlusion repair via symmetry (2 pairs so color_map 9->const cannot overfit!)
        r_sym = solver.solve_task(
            [
                {
                    "input": [
                        [1, 2, 2, 1],
                        [3, 9, 7, 3],
                        [4, 5, 5, 4],
                    ],
                    "output": [
                        [1, 2, 2, 1],
                        [3, 7, 7, 3],
                        [4, 5, 5, 4],
                    ],
                },
                {
                    "input": [
                        [8, 1, 1, 8],
                        [6, 5, 9, 6],
                        [2, 4, 4, 2],
                    ],
                    "output": [
                        [8, 1, 1, 8],
                        [6, 5, 5, 6],
                        [2, 4, 4, 2],
                    ],
                },
            ],
            [
                {
                    "input": [
                        [6, 1, 1, 6],
                        [2, 3, 9, 2],
                        [4, 8, 8, 4],
                    ]
                }
            ],
        )
        self.assertTrue(r_sym["solved_train"], msg=str(r_sym))
        self.assertEqual(r_sym["predictions"][0][1], [2, 3, 3, 2])

    def test_03_arc3_twin_prolong_opine_and_core_dispatch(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        g0 = [
            [0, 0, 0, 0],
            [0, 1, 0, 9],
            [0, 0, 0, 0],
        ]
        g1 = [
            [0, 0, 0, 0],
            [0, 0, 1, 9],
            [0, 0, 0, 0],
        ]
        g2 = [
            [0, 0, 0, 0],
            [0, 0, 1, 9],
            [0, 0, 0, 0],
        ]  # Wait/blocked on wall if moving into wall; also observe down:
        g3 = [
            [0, 0, 0, 0],
            [0, 0, 0, 9],
            [0, 0, 1, 0],
        ]
        observations = [
            (g0, "RIGHT", g1),
            (g1, "NOOP", g2),
            (g1, "DOWN", g3),
        ]
        res = core.solve_arc3_with_twin_prolong(
            observations,
            start_grid=g0,
            actions=("RIGHT", "DOWN", "LEFT"),
        )
        self.assertEqual(res["weights"], 0)
        self.assertGreaterEqual(res["inferred_goal_count"], 1)
        self.assertGreaterEqual(res["prolong_changed_events"], 2)
        self.assertEqual(res["next_informative_action"], "LEFT")
        self.assertTrue(res["solved"], msg=str(res))
        self.assertEqual(res["plan"], ["RIGHT", "RIGHT"])

    def test_04_angelic_uir_discrete_math_contract_and_skillzip(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        files = {
            "app/svc.py": (
                "def compute(x):\n"
                "    if x == None:\n"
                "        return 0\n"
                "    return x + 1\n"
            ),
            "app/helper.py": (
                "def aux(y):\n"
                "    if y != None:\n"
                "        return y\n"
                "    return 0\n"
            ),
        }
        uir_res = core.solve_repo_angelic_uir(files, error_file="app/svc.py", error_line=2)
        self.assertEqual(uir_res["weights"], 0)
        self.assertGreaterEqual(uir_res["uir_functions"], 1)
        self.assertTrue(uir_res["graph_broadcast"]["repaired"])
        self.assertIn("x is None", uir_res["graph_broadcast"]["patched_files"]["app/svc.py"])
        self.assertIn("y is not None", uir_res["graph_broadcast"]["patched_files"]["app/helper.py"])

        dm1 = core.solve_discrete_math("gcd(84, 30)")
        self.assertTrue(dm1["answered"])
        self.assertEqual(dm1["answer"], 6)
        dm2 = core.solve_discrete_math("10 choose 4")
        self.assertTrue(dm2["answered"])
        self.assertEqual(dm2["answer"], 210)

        contract = core.compile_instruction_contract("Click the Submit button.", {"elements": ["Submit"]})
        self.assertIsInstance(contract, dict)

        zipped = core.zip_on_write_skill_compress(
            [
                {"kind": "ast", "pattern": "is None", "future_ig": 0.4},
                {"kind": "ast", "pattern": "is None", "future_ig": 0.9},
                {"kind": "arc", "pattern": "flood_fill", "future_ig": 0.8},
            ],
            max_keep=2,
        )
        self.assertEqual(zipped["before_count"], 3)
        self.assertEqual(zipped["after_count"], 2)
        self.assertEqual(zipped["skills"][0]["future_ig"], 0.9)

    def test_05_iter7_dark_engines_wired_and_quarantine_clean(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        for attr in (
            "solve_discrete_math",
            "compile_instruction_contract",
            "check_instruction_contract",
            "zip_on_write_skill_compress",
            "solve_arc3_with_twin_prolong",
            "solve_repo_angelic_uir",
            "angelic_localize_nexus",
            "angelic_mine_morphisms",
            "angelic_backprop_residual",
            "semantic_causal_uir_term",
            "meta_circular_verify_organ",
            "meta_circular_induce_periodic",
            "universal_cu_compile_goal",
            "universal_cu_anti_unify",
            "polyglot_cpp_verify",
            "polyglot_rust_repair",
            "polyglot_go_repair",
            "polyglot_ts_repair",
            "multistep_repo_solve",
            "lower_source_to_uir",
            "FileAtomicJournalStore",
            "AwakeAgencyDaemon",
            "r3_queue_advance",
            "Wave49To50UnifiedModelMixin",
            "Wave51To52UnifiedModelMixin",
        ):
            self.assertTrue(hasattr(core, attr), msg=f"Missing unified attr: {attr}")
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)
        bum_lines = len((ROOT / "canonical/runtime/brain_unified_model_v1.py").read_text(encoding="utf-8").splitlines())
        self.assertLess(bum_lines, 7534)


if __name__ == "__main__":
    unittest.main(verbosity=2)
