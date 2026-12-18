"""Non-circular Iteration-3 verification suite (`0` weights, `0` task templates)."""
from __future__ import annotations

import unittest

from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestIter3ZeroWeightUnificationV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_comma_and_implicit_math_systems(self) -> None:
        r1 = self.core.solve_math("2*x + 3*y = 12, x - y = 1")
        self.assertIsInstance(r1, list)
        self.assertEqual(r1[0], {"x": 3, "y": 2})

        r2 = self.core.solve_math("2x + 3y = 12; x - y = 1")
        self.assertEqual(r2, {"x": 3, "y": 2})

        r3 = self.core.solve_math("x^2 + y^2 = 25, x + y = 7")
        self.assertIsInstance(r3, list)
        sol_set = {(s["x"], s["y"]) for s in r3}
        self.assertEqual(sol_set, {(3, 4), (4, 3)})

    def test_02_soar_nary_estitch_and_skill_tta(self) -> None:
        traces = [
            {
                "meta": "normalize string strip lower",
                "code": "def f1(x):\n    return (x.strip().lower(), len(x.strip()))\n",
            },
            {
                "meta": "parse text strip lower count",
                "code": "def f2(y):\n    return (y.strip().lower(), len(y.strip()))\n",
            },
            {
                "meta": "math matrix multiply",
                "code": "def f3(a, b):\n    return a * b + 1\n",
            },
        ]
        res = self.core.skill_tta_compress("normalize string strip lower", traces, top_k=2)
        self.assertEqual(res["weights"], 0)
        self.assertEqual(res["retrieved_count"], 2)
        comp = res["compression"]
        self.assertTrue(comp["lossless_verified"])
        self.assertGreaterEqual(comp["total_nodes_before"], comp["total_nodes_after"])
        self.assertGreaterEqual(len(comp["macros"]), 1)

    def test_03_arc_relational_raycast_tiling_cavity(self) -> None:
        # 1. Raycast connect between aligned same-color endpoints
        rc_res = self.core.solve_arc_gestalt(
            [
                {
                    "input": [
                        [0, 2, 0, 0, 2],
                        [0, 0, 0, 0, 0],
                        [3, 0, 0, 0, 0],
                        [3, 0, 0, 0, 0],
                    ],
                    "output": [
                        [0, 2, 2, 2, 2],
                        [0, 0, 0, 0, 0],
                        [3, 0, 0, 0, 0],
                        [3, 0, 0, 0, 0],
                    ],
                },
                {
                    "input": [
                        [0, 0, 4, 0, 0],
                        [0, 0, 0, 0, 0],
                        [0, 0, 0, 0, 0],
                        [0, 0, 4, 0, 0],
                    ],
                    "output": [
                        [0, 0, 4, 0, 0],
                        [0, 0, 4, 0, 0],
                        [0, 0, 4, 0, 0],
                        [0, 0, 4, 0, 0],
                    ],
                },
            ],
            [
                {
                    "input": [
                        [5, 0, 0, 5, 0],
                        [0, 0, 0, 0, 0],
                        [0, 1, 0, 0, 0],
                        [0, 1, 0, 0, 0],
                    ]
                }
            ],
        )
        self.assertTrue(rc_res["solved_train"])
        self.assertEqual(rc_res["predictions"][0][0], [5, 5, 5, 5, 0])

        # 2. Periodic tiling completion from masked 2x2 tile
        tile_res = self.core.solve_arc_gestalt(
            [
                {
                    "input": [
                        [1, 2, 0, 2],
                        [3, 4, 3, 0],
                        [0, 2, 1, 2],
                        [3, 4, 0, 4],
                    ],
                    "output": [
                        [1, 2, 1, 2],
                        [3, 4, 3, 4],
                        [1, 2, 1, 2],
                        [3, 4, 3, 4],
                    ],
                }
            ],
            [
                {
                    "input": [
                        [7, 0, 7, 8],
                        [0, 6, 5, 6],
                        [7, 8, 0, 8],
                        [5, 0, 5, 6],
                    ]
                }
            ],
        )
        self.assertTrue(tile_res["solved_train"])
        self.assertEqual(tile_res["predictions"][0], [[7, 8, 7, 8], [5, 6, 5, 6], [7, 8, 7, 8], [5, 6, 5, 6]])

        # 3. Topological interior cavity fill
        cav_res = self.core.solve_arc_gestalt(
            [
                {
                    "input": [
                        [0, 0, 0, 0, 0],
                        [0, 4, 4, 4, 0],
                        [0, 4, 0, 4, 0],
                        [0, 4, 4, 4, 0],
                        [0, 0, 0, 0, 0],
                    ],
                    "output": [
                        [0, 0, 0, 0, 0],
                        [0, 4, 4, 4, 0],
                        [0, 4, 4, 4, 0],
                        [0, 4, 4, 4, 0],
                        [0, 0, 0, 0, 0],
                    ],
                }
            ],
            [
                {
                    "input": [
                        [0, 0, 0, 0, 0],
                        [0, 6, 6, 6, 0],
                        [0, 6, 0, 6, 0],
                        [0, 6, 6, 6, 0],
                        [0, 0, 0, 0, 0],
                    ]
                }
            ],
        )
        self.assertTrue(cav_res["solved_train"])
        self.assertEqual(cav_res["predictions"][0][2][2], 6)

    def test_04_dual_stream_pixel_ui_grounding(self) -> None:
        # Empty A11y tree -> deterministic connected-component pixel widget grounder
        pixel_grid = [
            [0, 0, 0, 0, 0, 0, 0, 0],
            [0, 2, 2, 0, 0, 5, 5, 0],
            [0, 2, 2, 0, 0, 5, 5, 0],
            [0, 0, 0, 0, 0, 0, 0, 0],
        ]
        hit = self.core.ground_ui_dual(
            "click submit button",
            a11y_nodes=[],
            pixel_grid=pixel_grid,
            color_labels={2: "cancel button", 5: "submit button"},
            return_diagnostics=True,
        )
        self.assertIsNotNone(hit)
        self.assertEqual(hit["stream"], "pixel_fallback")
        self.assertAlmostEqual(hit["x"], 6.0)
        self.assertAlmostEqual(hit["y"], 2.0)

    def test_05_active_world_partial_apartness_and_fol(self) -> None:
        def _oracle(seq: tuple[str, ...]) -> list[str | None]:
            st = 0
            outs: list[str | None] = []
            for act in seq:
                if act == "a":
                    outs.append("0" if st == 0 else None)
                    st = 1 - st
                else:
                    outs.append("1" if st == 1 else "0")
            return outs

        aw = self.core.solve_active_world(alphabet=("a", "b"), execute_trace=_oracle, max_states=8)
        self.assertEqual(aw["weights"], 0)
        self.assertGreaterEqual(aw["state_count"], 2)

        fol_pos = self.core.bd_reason_fol_universal(
            "Everyone in Cairo speaks Arabic. Nadia is in Cairo.",
            "Does Nadia speak Arabic?",
        )
        self.assertTrue(fol_pos)
        fol_neg = self.core.bd_reason_fol_universal(
            "Nobody in Cairo skips verification. Omar skips verification.",
            "Is Omar in Cairo?",
        )
        self.assertIs(fol_neg, False)

    def test_06_admit_and_dispatch_jit_and_crypto_fail_closed(self) -> None:
        dispatched = self.core.admit_and_dispatch(
            "repair failing bounds check",
            repo_or_files={
                "pkg.py": "def clamp_min(x, lo):\n    if x > lo:\n        return lo\n    return x\n",
                "test_pkg.py": "from pkg import clamp_min\n\ndef test_c():\n    assert clamp_min(1, 5) == 5\n    assert clamp_min(7, 5) == 7\n",
            },
        )
        self.assertTrue(dispatched["admitted"])
        self.assertTrue(dispatched["result"]["repaired"])

        jit_res = self.core.jit_compile_corpus([("Water", "boils_at", "100C"), "All metals conduct electricity."])
        self.assertEqual(jit_res["ingested"], 2)

        # Crypto / receipt modes remain strictly fail-closed
        for mode in ("AUTHENTICATED_PARETO_SCHEDULE", "DOCX_EXACT_TEXT_EDIT"):
            r = run_federated_engine(mode, {"goal": "verify"}, goal="verify")
            self.assertFalse(r.get("pass"))


if __name__ == "__main__":
    unittest.main()
