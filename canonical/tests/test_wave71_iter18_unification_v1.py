from __future__ import annotations

import unittest

from canonical.runtime.live_brain_route_admission_v1 import solve


class Wave71Iter18UnificationTests(unittest.TestCase):
    def test_01_cross_file_arity_plus_operator_and_js_2module_progress(self) -> None:
        r3 = solve({
            "task_id": "w71_3f",
            "domain": "repair",
            "goal": "fix arity and operator",
            "files": {
                "core.py": "def calc(x, y): return x - y\n",
                "app.py": "from core import calc\ndef run_calc(x, y): return calc(x, y, 99)\n",
                "test_app.py": "from app import run_calc\nassert run_calc(3, 4) == 7\n",
            },
        })
        self.assertTrue(r3.get("pass"))
        self.assertEqual(r3.get("weights"), 0)

        rjs = solve({
            "task_id": "w71_js2m",
            "domain": "repair",
            "goal": "fix both js modules",
            "files": {
                "a.js": "exports.inc = (x) => x - 1;\n",
                "b.js": "exports.dbl = (x) => x + 2;\n",
                "test.js": "const assert = require('assert');\nconst { inc } = require('./a.js');\nconst { dbl } = require('./b.js');\nassert.strictEqual(inc(5), 6);\nassert.strictEqual(dbl(5), 10);\n",
            },
        })
        self.assertTrue(rjs.get("pass"))
        self.assertEqual(rjs.get("weights"), 0)

    def test_02_missing_import_synthesis_on_name_error(self) -> None:
        r = solve({
            "task_id": "w71_imp",
            "domain": "repair",
            "goal": "fix missing math import",
            "files": {
                "geom.py": "def hyp(a, b):\n    return sqrt(a*a + b*b)\n",
                "test_geom.py": "from geom import hyp\nassert abs(hyp(3, 4) - 5.0) < 1e-9\n",
            },
        })
        self.assertTrue(r.get("pass"))
        patched = (r.get("result") or {}).get("patched_files") or {}
        self.assertIn("from math import sqrt", str(patched.get("geom.py", "")))

    def test_03_pixel_hollow_circle_vs_solid_square_corner_topology(self) -> None:
        grid = [
            [(0, 0, 0)] * 14,
            [(0, 0, 0), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 0), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 0), (0, 0, 0), (0, 0, 0)],
            [(0, 0, 0)] * 14,
        ]
        u = solve({"task_id": "w71_circ", "domain": "osworld", "goal": "click the blue circle", "pixel_grid": grid})
        self.assertTrue(u.get("pass"))
        res = u.get("result") or {}
        self.assertEqual(res.get("x"), 9.5)
        self.assertIn("circle", str(res.get("name", "")))


if __name__ == "__main__":
    unittest.main()
