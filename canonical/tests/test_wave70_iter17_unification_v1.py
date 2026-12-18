from __future__ import annotations

import unittest

from canonical.runtime.live_brain_route_admission_v1 import solve


class Wave70Iter17UnificationTests(unittest.TestCase):
    def test_01_in_memory_multihunk_python_and_c_progress_repair(self) -> None:
        r_py = solve({
            "task_id": "w70_py2",
            "domain": "repair",
            "goal": "fix both sub and mul",
            "files": {
                "m2.py": "def sub(a, b): return a + b\ndef mul(a, b): return a / b\n",
                "test_m2.py": "from m2 import sub, mul\nassert sub(10, 3) == 7\nassert mul(3, 4) == 12\n",
            },
        })
        self.assertTrue(r_py.get("pass"))
        self.assertEqual(r_py.get("weights"), 0)

        r_c = solve({
            "task_id": "w70_c2",
            "domain": "repair",
            "goal": "fix both c functions",
            "files": {
                "u.c": "int sub(int a, int b) { return a + b; }\nint max2(int a, int b) { return a < b ? a : b; }\n",
                "test_u.c": "#include <assert.h>\nint sub(int a, int b); int max2(int a, int b);\nint main(){ assert(sub(9,4)==5); assert(max2(3,7)==7); return 0; }\n",
            },
        })
        self.assertTrue(r_c.get("pass"))
        self.assertEqual(r_c.get("weights"), 0)

    def test_02_color_gated_pixel_gap_bridge_and_spatial_button_grounding(self) -> None:
        g_neg = [
            [(0, 0, 0)] * 8,
            [(0, 0, 0), (255, 0, 0), (255, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 255), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (255, 0, 0), (255, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 255), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0)] * 8,
        ]
        u_neg = solve({
            "task_id": "w70_neg",
            "domain": "osworld",
            "goal": "click the blue square, not the red one",
            "pixel_grid": g_neg,
        })
        self.assertTrue(u_neg.get("pass"))
        res_neg = u_neg.get("result") or {}
        self.assertEqual((res_neg.get("x"), res_neg.get("y")), (5.0, 2.0))
        self.assertIn("blue", str(res_neg.get("name", "")))

        g_sp = [
            [(0, 0, 0)] * 10,
            [(0, 0, 0), (180, 180, 180), (180, 180, 180), (0, 0, 0), (0, 0, 0), (0, 0, 0), (180, 180, 180), (180, 180, 180), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (180, 180, 180), (180, 180, 180), (0, 0, 0), (0, 0, 0), (0, 0, 0), (180, 180, 180), (180, 180, 180), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0)] * 10,
            [(0, 0, 0), (180, 180, 180), (180, 180, 180), (0, 0, 0), (0, 0, 0), (0, 0, 0), (180, 180, 180), (180, 180, 180), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (180, 180, 180), (180, 180, 180), (0, 0, 0), (0, 0, 0), (0, 0, 0), (180, 180, 180), (180, 180, 180), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0)] * 10,
        ]
        u_sp = solve({
            "task_id": "w70_sp",
            "domain": "osworld",
            "goal": "click the top right button",
            "pixel_grid": g_sp,
        })
        self.assertTrue(u_sp.get("pass"))
        res_sp = u_sp.get("result") or {}
        self.assertEqual((res_sp.get("x"), res_sp.get("y")), (7.0, 2.0))
        self.assertEqual(res_sp.get("role"), "button")

    def test_03_stateful_container_trace_normalization(self) -> None:
        r_ms = solve({
            "task_id": "w70_ms",
            "domain": "synthesize",
            "goal": "Synthesize class MinStack with push, pop, top, get_min",
            "method_specs": [
                ("push", [3], None),
                ("push", [1], None),
                ("push", [2], None),
                ("get_min", [], 1),
                ("pop", [], None),
                ("top", [], 1),
                ("get_min", [], 1),
            ],
        })
        self.assertTrue(r_ms.get("pass"))
        self.assertIn("class MinStack:", str((r_ms.get("result") or {}).get("code", "")))


if __name__ == "__main__":
    unittest.main()
