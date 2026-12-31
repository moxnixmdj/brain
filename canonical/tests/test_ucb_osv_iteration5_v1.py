"""Iteration-5 UCB-OSV Unified Closed-Loop Verification Tests (`0` neural weights)."""

from __future__ import annotations

import shutil
import unittest

from canonical.runtime.arc_oe_compositional_synthesizer_v1 import synthesize_arc_oe_program
from canonical.runtime.jit_domain_compiler_v1 import DatalogProvenanceKB
from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestUCBOSVIteration5(unittest.TestCase):
    def test_swe_stateful_minstack_and_kv_lru(self) -> None:
        loop = get_ucb_osv_loop()
        r_stack = loop.run_unified_task(
            "swe",
            {
                "source": (
                    "class MinStack:\n"
                    "    def __init__(self):\n        pass\n"
                    "    def push(self, x):\n        pass\n"
                    "    def pop(self):\n        pass\n"
                    "    def get_min(self):\n        pass\n"
                ),
                "tests": (
                    "s = MinStack()\n"
                    "s.push(3); s.push(1); s.push(2)\n"
                    "assert s.get_min() == 1\n"
                    "s.pop()\n"
                    "assert s.get_min() == 1\n"
                    "s.pop()\n"
                    "assert s.get_min() == 3\n"
                ),
            },
        )
        self.assertEqual(r_stack["status"], "REPAIRED")
        self.assertTrue(
            any(k in str(r_stack.get("repair_mode")) for k in ("stateful_class:stack_extrema", "container_algebra:seq")),
            msg=str(r_stack.get("repair_mode")),
        )
        self.assertEqual(r_stack["weights"], 0)

        r_kv = loop.run_unified_task(
            "swe",
            {
                "source": (
                    "class LRUCache:\n"
                    "    def __init__(self, cap):\n        pass\n"
                    "    def get(self, k):\n        pass\n"
                    "    def put(self, k, v):\n        pass\n"
                ),
                "tests": (
                    "c = LRUCache(2)\n"
                    "c.put('a', 1); c.put('b', 2)\n"
                    "assert c.get('a') == 1\n"
                    "c.put('c', 3)\n"
                    "assert c.get('b') == -1\n"
                    "assert c.get('c') == 3\n"
                ),
            },
        )
        self.assertEqual(r_kv["status"], "REPAIRED")
        self.assertTrue(
            any(k in str(r_kv.get("repair_mode")) for k in ("stateful_class:kv_lru", "bd_compositional_oe:adt")),
            msg=str(r_kv.get("repair_mode")),
        )

    def test_swe_simultaneous_2file_joint_zipper(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "from helper import norm\ndef score(xs):\n    return sum(norm(x) for x in xs) + 1\n",
                "repo_files": {"helper.py": "def norm(v):\n    return v\n"},
                "tests": (
                    "from helper import norm\n"
                    "assert norm(3) == 6\n"
                    "assert score([1, 2]) == 6\n"
                    "assert score([2, 3]) == 10\n"
                ),
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertTrue(str(res.get("repair_mode", "")).startswith("multifile_joint:"))
        self.assertIn("helper.py", res.get("patched_repo_files") or {})
        self.assertIn("norm(x)", str(res.get("patched_source")))

    def test_swe_collection_pipe_top_k_words(self) -> None:
        loop = get_ucb_osv_loop()
        res = loop.run_unified_task(
            "swe",
            {
                "source": "def top_k_words(words, k):\n    pass\n",
                "tests": "assert top_k_words(['b', 'a', 'b', 'c', 'a', 'b'], 2) == ['b', 'a']\n",
            },
        )
        self.assertEqual(res["status"], "REPAIRED")
        self.assertTrue(
            any(k in str(res.get("repair_mode")) for k in ("collection_pipe:freq_top_k", "collection_pipe:slice_k")),
            msg=str(res.get("repair_mode")),
        )

    def test_bare_c_gcc_upper_guard_repair(self) -> None:
        if not shutil.which("gcc"):
            self.skipTest("gcc not available")
        core = UnifiedZeroWeightCoreV1()
        res = core.solve_repo_unified(
            {
                "clamp.c": "int clamp(int x, int lo, int hi) {\n    return x < lo ? lo : x;\n}\n",
                "test_clamp.c": (
                    "#include <assert.h>\n"
                    "int clamp(int x, int lo, int hi);\n"
                    "int main(void) {\n"
                    "    assert(clamp(-5, 0, 10) == 0);\n"
                    "    assert(clamp(5, 0, 10) == 5);\n"
                    "    assert(clamp(20, 0, 10) == 10);\n"
                    "    return 0;\n"
                    "}\n"
                ),
            }
        )
        self.assertTrue(res.get("repaired"))
        self.assertEqual(res.get("engine"), "bare_c_gcc")

    def test_math_limit_prose_and_iron_contradiction(self) -> None:
        loop = get_ucb_osv_loop()
        m_res = loop.run_unified_task("math", {"prompt": "Find the limit as x -> 0 of (sin(3*x))/x"})
        self.assertTrue(m_res["solved"])
        self.assertEqual(m_res["value"], 3)

        kb = DatalogProvenanceKB()
        kb.add_fact("version", "svc_a", "1.0")
        kb.add_fact("version", "svc_a", "2.0")
        derived = kb.query("version")
        self.assertEqual(len(derived), 1)
        self.assertEqual(derived[0][0], ("version", "svc_a", "2.0"))
        self.assertIn(("version", "svc_a", "1.0"), kb.retracted_facts)

    def test_arc_rank_recolor_and_lattice_connect(self) -> None:
        # Synthetic rank-recolor check with 4 bars of different areas (local 3x3 CA cannot distinguish)
        g_in = (
            (0, 5, 0, 5, 0, 5, 0, 0),
            (0, 5, 0, 5, 0, 0, 0, 0),
            (0, 5, 0, 0, 0, 0, 0, 0),
            (0, 5, 0, 0, 0, 0, 0, 5),
        )
        g_out = (
            (0, 1, 0, 2, 0, 3, 0, 0),
            (0, 1, 0, 2, 0, 0, 0, 0),
            (0, 1, 0, 0, 0, 0, 0, 0),
            (0, 1, 0, 0, 0, 0, 0, 4),
        )
        g_in2 = (
            (5, 0, 5, 0, 5, 0, 5, 0),
            (0, 0, 5, 0, 5, 0, 5, 0),
            (0, 0, 0, 0, 5, 0, 5, 0),
            (0, 0, 0, 0, 0, 0, 5, 0),
        )
        g_out2 = (
            (4, 0, 3, 0, 2, 0, 1, 0),
            (0, 0, 3, 0, 2, 0, 1, 0),
            (0, 0, 0, 0, 2, 0, 1, 0),
            (0, 0, 0, 0, 0, 0, 1, 0),
        )
        oe = synthesize_arc_oe_program([(g_in, g_out), (g_in2, g_out2)], budget_ms=150.0)
        self.assertIsNotNone(oe)
        self.assertIn("RANK_OBJ_RECOLOR", oe[0])
        self.assertEqual(oe[1](g_in2), g_out2)

        # Synthetic lattice cell same-color connect check
        lat_in = (
            (2, 1, 0, 1, 2),
            (1, 1, 1, 1, 1),
            (0, 1, 0, 1, 0),
        )
        lat_out = (
            (2, 1, 2, 1, 2),
            (1, 1, 1, 1, 1),
            (0, 1, 0, 1, 0),
        )
        oe2 = synthesize_arc_oe_program([(lat_in, lat_out)], budget_ms=150.0)
        self.assertIsNotNone(oe2)
        self.assertIn(oe2[0], ("LATTICE_CELL_SAME_COLOR_CONNECT", "COMPDSL_LATTICE_CORRIDOR"))
        self.assertEqual(oe2[1](lat_in), lat_out)


if __name__ == "__main__":
    unittest.main()
