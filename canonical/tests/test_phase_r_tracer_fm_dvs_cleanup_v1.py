"""Phase R verification: dynamic state-transition tracer, expanded disjoint ASTDiffFMIndex +
Nacrith entropy gate, Mitchell version-space 1-shot GUI transfer, algebraic dual-span repair,
cross-file sibling guard repair, agent-desktop skeleton compression, and dead #7249 removal.
"""
from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestPhaseRTracerFmDvsCleanupV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_dynamic_tracer_localizes_zero_traceback_assertion_bug(self) -> None:
        src = (
            "def route_cost(weight, express):\n"
            "    base = 10\n"
            "    if weight <= 0:\n"
            "        return 0\n"
            "    if express:\n"
            "        fee = weight * 5\n"
            "        return base + fee\n"
            "    fee = weight * 2\n"
            "    if weight >= 100:\n"
            "        fee = fee - 500\n"  # L10: wrong huge discount, no exception raised!
            "    return base + fee\n"
        )
        tests = [
            "assert route_cost(0, False) == 0",
            "assert route_cost(10, False) == 30",
            "assert route_cost(10, True) == 60",
            "assert route_cost(120, False) == 200",  # AssertionError in <trace_tc>, zero src traceback
        ]
        res = self.core.trace_state_transitions(src, tests, top_k=6)
        self.assertFalse(res["has_source_traceback"])
        self.assertEqual(res["total_pass"], 3)
        self.assertEqual(res["total_fail"], 1)
        self.assertGreater(res["events_recorded"], 0)
        top_lines = [r["line"] for r in res["ranked_lines"][:3]]
        self.assertIn(10, top_lines, f"Expected buggy line 10 in top 3, got {res['ranked_lines']}")
        self.assertTrue(len(res["state_transitions"]) > 0)
        self.assertTrue(
            any(st["line"] in (10, 11) for st in res["fail_only_var_states"]),
            f"Expected fail-only var state near L10/11, got {res['fail_only_var_states']}",
        )

    def test_02_expanded_disjoint_fm_index_and_nacrith_entropy_gate(self) -> None:
        idx, meta = self.core.build_disjoint_repo_ast_diff_fm_index()
        self.assertEqual(meta["blind_overlap"], 0)
        self.assertGreaterEqual(meta["records"], 450)
        self.assertGreaterEqual(meta["pairs_added"], 70)
        self.assertGreaterEqual(meta["overlap_excluded"], 1)
        self.assertGreaterEqual(len(meta["repos"]), 5)
        self.assertEqual(meta["backend"], "c99_fm")

        # Continual live updates + Nacrith entropy gate (H < 1.5 bits => warm_fm_index)
        for k in range(3):
            ok = idx.add_verified_edit(
                f"def f{k}(s):\n    return s.split('@')[1]\n",
                f"def f{k}(s):\n    return s.rsplit('@', 1)[-1]\n",
                repo="live_test",
                commit=f"live_low_h_{k}",
                rebuild=(k == 2),
            )
            self.assertTrue(ok)
        g_warm = idx.predict_next_shape_gated("return host.split(':')[1]", entropy_threshold=1.5)
        self.assertTrue(g_warm["confident"], f"Expected confident low-entropy match: {g_warm}")
        self.assertEqual(g_warm["route"], "warm_fm_index")
        self.assertLess(g_warm["entropy_bits"], 1.5)
        self.assertIn("NUM", g_warm["candidates"][0]["added_shape"])

        g_cold = idx.predict_next_shape_gated("yield from (a ** b ** c ^ d)", entropy_threshold=1.5)
        self.assertFalse(g_cold["confident"])
        self.assertEqual(g_cold["route"], "cold_miss")

    def test_03_mitchell_version_space_one_shot_gui_skill_transfer(self) -> None:
        obs_train = {
            "instruction": 'Click "alpha"',
            "elements": [
                {"tag": "button", "text": "beta", "id": "b1", "classes": [], "parent": -1},
                {"tag": "button", "text": "alpha", "id": "b2", "classes": [], "parent": -1},
                {"tag": "button", "text": "omega", "id": "b3", "classes": [], "parent": -1},
            ],
        }
        ind = self.core.induce_ui_version_space_skill([(obs_train, "click@1")])
        self.assertEqual(ind["weights"], 0)
        self.assertEqual(ind["steps"], 1)

        # Unseen page: shuffled positions, different ids, brand-new target word "delta"
        obs_unseen = {
            "instruction": 'Click "delta"',
            "elements": [
                {"tag": "button", "text": "gamma", "id": "x9", "classes": [], "parent": -1},
                {"tag": "button", "text": "kappa", "id": "x8", "classes": [], "parent": -1},
                {"tag": "button", "text": "delta", "id": "x7", "classes": [], "parent": -1},
            ],
        }
        out = self.core.apply_ui_version_space_skill(obs_unseen, step=0)
        self.assertTrue(out["matched"])
        self.assertEqual(out["action"], "click@2")

    def test_04_algebraic_dual_span_method_repair_and_skill_induction(self) -> None:
        buggy = (
            "def trim_trailing(s):\n"
            "    return s.lstrip('/')\n"
        )
        tests = [
            "assert trim_trailing('/a/b/') == '/a/b'",
            "assert trim_trailing('plain///') == 'plain'",
        ]
        res = self.core.closed_loop_swe_repair_instant(buggy, tests)
        self.assertEqual(res.get("status"), "repaired")
        self.assertIn("rstrip", res.get("patched_source", ""))

    def test_05_cross_file_sibling_guard_repair_in_repository(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
            (root / "pkg" / "donor.py").write_text(
                "def safe_norm(items):\n"
                "    if len(items) == 1:\n"
                "        return [1.0]\n"
                "    if not items:\n"
                "        return []\n"
                "    m = max(items) - min(items)\n"
                "    return [(x - min(items)) / m for x in items]\n",
                encoding="utf-8",
            )
            (root / "pkg" / "target.py").write_text(
                "def scale_vals(items):\n"
                "    if not items:\n"
                "        return []\n"
                "    m = max(items) - min(items)\n"
                "    return [(x - min(items)) / m for x in items]\n",
                encoding="utf-8",
            )
            (root / "test_pkg.py").write_text(
                "import unittest\n"
                "from pkg.target import scale_vals\n\n"
                "class TestScale(unittest.TestCase):\n"
                "    def test_scale_two(self):\n"
                "        self.assertEqual(scale_vals([2, 6]), [0.0, 1.0])\n"
                "    def test_scale_single(self):\n"
                "        self.assertEqual(scale_vals([5]), [1.0])\n",
                encoding="utf-8",
            )
            res = self.core.repair_repository(root, ["test_pkg.py"], engine="zero_weight")
            self.assertEqual(res.get("status"), "repaired", f"Got {res}")
            self.assertTrue(str(res.get("patched_file", "")).endswith("target.py"))
            self.assertIn("1.0", res.get("patched_source", ""))

    def test_06_agent_desktop_skeleton_compression_and_refs(self) -> None:
        # Build a 41-node depth-5 accessibility tree
        nodes = [{"id": "root", "role": "window", "name": "App", "parent": None}]
        for i in range(4):
            pid = f"p{i}"
            nodes.append({"id": pid, "role": "panel", "name": f"Panel {i}", "parent": "root"})
            for j in range(3):
                gid = f"g{i}_{j}"
                nodes.append({"id": gid, "role": "group", "name": f"Group {j}", "parent": pid})
                for k in range(2):
                    lid = f"l{i}_{j}_{k}"
                    nodes.append({"id": lid, "role": "button", "name": f"Btn {k}", "parent": gid})
        skel = self.core.compress_a11y_skeleton(nodes, max_depth=2)
        self.assertEqual(skel["total_input_nodes"], 41)
        self.assertEqual(skel["emitted_nodes"], 17)
        self.assertEqual(skel["pruned_nodes"], 24)
        self.assertGreater(skel["reduction_ratio"], 0.55)
        self.assertTrue(all(r.startswith(f"@{skel['snapshot_id']}:") for r in skel["valid_refs"]))
        truncated = [n for n in skel["nodes"] if n.get("truncated")]
        self.assertEqual(len(truncated), 12)
        self.assertTrue(all(n["children_count"] == 2 for n in truncated))

        # Drill down into one truncated group yields its subtree
        drill = self.core.compress_a11y_skeleton(nodes, max_depth=2, root_id="g0_0")
        self.assertEqual(drill["emitted_nodes"], 3)

    def test_07_dead_7249_discrete_math_ops_deleted_and_kernel_invariants_hold(self) -> None:
        self.assertFalse((REPO_ROOT / "canonical" / "runtime" / "_discrete_math_ops_v1.py").exists())
        kernel_files = [
            "unified_zero_weight_core_v1.py",
            "_zw_accel.py",
            "_zw_symbolic_math.py",
            "_zw_world_kb.py",
            "_zw_discrete_algs.py",
            "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py",
            "_zw_hcu_autonomous.py",
            "_zw_eval_harness.py",
        ]
        re_calls = 0
        discard_lines = 0
        for fn in kernel_files:
            txt = (REPO_ROOT / "canonical" / "runtime" / fn).read_text(encoding="utf-8")
            for ln in txt.splitlines():
                if ln.lstrip().startswith("_ = "):
                    discard_lines += 1
            tree = ast.parse(txt)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    if isinstance(node.func.value, ast.Name) and node.func.value.id == "re":
                        re_calls += 1
        self.assertEqual(re_calls, 1, f"Expected active kernel AST re.* == 1, got {re_calls}")
        self.assertEqual(discard_lines, 0, f"Expected 0 `_ = ` lines, got {discard_lines}")

    def test_08_localize_integrates_dynamic_tracer_when_no_src_traceback(self) -> None:
        from canonical.runtime._zw_swe_terminal_ui import localize_with_symbols_and_assertions

        src = (
            "def classify(v):\n"
            "    if v < 0:\n"
            "        return 'neg'\n"
            "    if v == 0:\n"
            "        return 'zero'\n"
            "    if v > 50:\n"
            "        return 'tiny'\n"  # L7: silent wrong value
            "    return 'ok'\n"
        )
        tests = [
            "assert classify(-2) == 'neg'",
            "assert classify(0) == 'zero'",
            "assert classify(10) == 'ok'",
            "assert classify(99) == 'big'",
        ]
        loc = localize_with_symbols_and_assertions(src, tests, top_k=5)
        self.assertEqual(loc["source_traceback_lines"], [])
        top_lines = [r["line"] for r in loc["ranked_lines"][:3]]
        self.assertIn(7, top_lines, f"Expected L7 in top 3, got {loc['ranked_lines']}")


if __name__ == "__main__":
    unittest.main()
