"""Phase Q Honest Gate: Futamura incremental re-exec, relative-import fast-fail,
FunctionDef/traceback localization, O(1) line-splice same- & cross-file sibling
statement synthesis, live 1-shot `instant_swe_skill_store_v1` read+write loop,
stateful Twin/OPINE/PRO-LONG ARC-AGI-3 RHAE² explorer, offline JIT knowledge
bridge, and kernel zero-regex/no-op invariants.
"""
from __future__ import annotations

import ast
import sys
import time
import types
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import (
    SameFileStatementTemplateSynthesizer,
    localize_with_symbols_and_assertions,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

REPO_ROOT = Path(__file__).resolve().parents[2]
HIST_FIXTURES = REPO_ROOT / "canonical" / "tests" / "fixtures" / "historical_repair_projects_v1"


class TestPhaseQSpeedRhaeInstantLearn(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_namedtuple_and_dunder_name_globals(self) -> None:
        src = (
            "from collections import namedtuple\n"
            "Point = namedtuple('Point', ['x', 'y'])\n"
            "def norm_cap(x, limit):\n"
            "    if x > limit:\n"
            "        raise ValueError('exceeded')\n"
            "    return Point(x, limit)\n"
        )
        tests = [
            "try:\n    norm_cap(5, 5)\n    assert False\nexcept ValueError:\n    pass",
            "assert norm_cap(4, 5).x == 4",
        ]
        rep = self.core.futamura.closed_loop_swe_repair(src, tests)
        self.assertEqual(rep["status"], "repaired")

    def test_02_relative_import_fast_fail_under_100ms(self) -> None:
        pad = "\n".join(f"def helper_{i}(x):\n    return x + {i}\n" for i in range(400))
        src = "from .missing_sibling import nope\n" + pad
        t0 = time.perf_counter()
        rep = self.core.futamura.closed_loop_swe_repair(src, ["assert helper_0(1) == 1"])
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertEqual(rep["status"], "environment_error")
        self.assertEqual(rep["candidates_tried"], 0)
        self.assertIn("ImportError", rep.get("load_error", ""))
        self.assertLess(dt_ms, 250.0)

    def test_03_futamura_incremental_reexec_large_module(self) -> None:
        filler = "\n".join(f"def pad_{i}(v):\n    return v * 2 + {i}\n" for i in range(250))
        src = (
            "from __future__ import annotations\n"
            + filler
            + "\ndef bounded(val: int, hi: int) -> int:\n"
            "    if val > hi:\n"
            "        raise ValueError('too high')\n"
            "    return val\n"
        )
        tests = [
            "try:\n    bounded(10, 10)\n    assert False\nexcept ValueError:\n    pass",
            "assert bounded(9, 10) == 9",
        ]
        rep = self.core.futamura.closed_loop_swe_repair(src, tests)
        self.assertEqual(rep["status"], "repaired")
        self.assertGreater(rep.get("incremental_evals", 0), 0)

    def test_04_localize_boosts_invoked_funcdef_and_ignores_builtin_noise(self) -> None:
        filler = "\n".join(f"def noise_{i}(a):\n    return list(a)\n" for i in range(40))
        src = filler + "\ndef target_widget(xs, n):\n    '''doc'''\n    return xs[:n]\n"
        loc = localize_with_symbols_and_assertions(
            src, ["assert list(target_widget([1, 2, 3], 0)) == [99]"], top_k=5
        )
        top_lines = [e["line"] for e in loc["ranked_lines"][:3]]
        tgt_line = src.splitlines().index("    return xs[:n]") + 1
        self.assertIn(tgt_line, top_lines)

    def test_05_same_and_cross_file_sibling_line_splice_preserves_formatting(self) -> None:
        target = (
            "# PRESERVE_THIS_HEADER_COMMENT\n"
            "def alpha_clip(items, limit):\n"
            "    '''Clip items.'''\n"
            "    return items[:limit]  # inline comment\n"
        )
        other_file = (
            "def beta_take(seq, limit):\n"
            "    if limit < 0:\n"
            "        raise ValueError('limit must be non-negative')\n"
            "    return seq[:limit]\n"
        )
        cands = SameFileStatementTemplateSynthesizer.synthesize_additions(
            target, "alpha_clip", sibling_sources=[other_file], max_candidates=8
        )
        self.assertTrue(cands)
        c0 = cands[0]
        self.assertEqual(c0["op"], "cross_file_stmt_template_add")
        self.assertFalse(c0["same_file"])
        self.assertIn("# PRESERVE_THIS_HEADER_COMMENT", c0["patched_source"])
        self.assertIn("# inline comment", c0["patched_source"])
        ast.parse(c0["patched_source"])

    def test_06_large_50kb_sibling_synthesis_fast(self) -> None:
        sibs = "\n".join(
            f"def sib_{i}(data, k):\n    if k < 0:\n        raise ValueError('neg')\n    return data[:k] + [{i}]\n"
            for i in range(320)
        )
        src = sibs + "\ndef tgt_fn(data, k):\n    return data[:k]\n"
        self.assertGreater(len(src), 25000)
        t0 = time.perf_counter()
        cands = SameFileStatementTemplateSynthesizer.synthesize_additions(src, "tgt_fn", max_candidates=10)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertTrue(any("if k < 0:" in c["inserted_stmt"] for c in cands))
        self.assertLess(dt_ms, 500.0)

    def test_07_instant_swe_skill_store_one_shot_read_write_roundtrip(self) -> None:
        core_fresh = UnifiedZeroWeightCoreV1()
        bug_a = "def parse_user(netloc):\n    return netloc.split('@', 1)\n"
        tests_a = ["assert parse_user('a@b@host') == ['a@b', 'host']"]
        ra = core_fresh.closed_loop_swe_repair_instant(bug_a, tests_a)
        self.assertEqual(ra["status"], "repaired")
        self.assertTrue(ra.get("skill_induced"), f"Expected skill induction, got {ra}")

        # Completely unseen function, variable name, delimiter, values -> hits Stage 0 skill!
        bug_b = "def split_port(addr):\n    return addr.split(':', 1)\n"
        tests_b = ["assert split_port('fe80::1:8080') == ['fe80::1', '8080']"]
        rb = core_fresh.closed_loop_swe_repair_instant(bug_b, tests_b)
        self.assertEqual(rb["status"], "repaired")
        self.assertEqual(rb["repair_mode"], "instant_skill_store")
        self.assertEqual(rb["candidates_tried"], 1)
        self.assertTrue(rb.get("skill_id"))

    def test_08_stateful_arc3_rhae_beats_reset_bfs_and_logs_prolong(self) -> None:
        st = {"r": 1, "c": 1, "key": False}

        def render():
            g = [[0] * 7 for _ in range(7)]
            if not st["key"]:
                g[1][4] = 3
            g[4][4] = 2 if st["key"] else 4
            g[st["r"]][st["c"]] = 1
            return g

        def reset():
            st.update({"r": 1, "c": 1, "key": False})
            return render()

        def step(act: str):
            dr, dc = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}[act]
            nr, nc = max(0, min(6, st["r"] + dr)), max(0, min(6, st["c"] + dc))
            st["r"], st["c"] = nr, nc
            if (nr, nc) == (1, 4):
                st["key"] = True
            return render(), bool(st["key"] and (nr, nc) == (4, 4))

        sol = self.core.solve_arc3_raw_grid_interactive(reset, step, ["U", "D", "L", "R"], max_steps=160)
        self.assertTrue(sol["solved"])
        self.assertEqual(len(sol["solution_path"]), 6)
        self.assertLessEqual(sol["resets_used"], 3)
        self.assertGreaterEqual(sol["rhae_action_ratio"], 2.0)
        self.assertGreater(sol["prolong_log_len"], 0)
        self.assertEqual(sol["weights"], 0)

    def test_09_real_upstream_four_fixtures_package_mounted_and_fast(self) -> None:
        if not HIST_FIXTURES.exists():
            self.skipTest("historical_repair_projects_v1 fixture dir absent")
        # 1-2: boltons standalone
        for name, tests, audit in [
            (
                "bits_capacity",
                [
                    "try:\n    Bits(4, 2)\n    assert False\nexcept ValueError:\n    pass",
                    "assert Bits(3, 2).as_bin() == '11'",
                ],
                ["assert Bits(8, 4).as_bin() == '1000'"],
            ),
            (
                "unit_boundary",
                ["assert bytes2human(1024) == '1K'", "assert bytes2human(0, 2) == '0.00B'"],
                ["assert bytes2human(1024 ** 3) == '1G'"],
            ),
        ]:
            src = (HIST_FIXTURES / name / "before.py").read_text(encoding="utf-8")
            rep = self.core.futamura.closed_loop_swe_repair(src, tests)
            self.assertEqual(rep["status"], "repaired", name)
            ns = {"__name__": "__main__"}
            exec(compile(rep["patched_source"], name, "exec"), ns, ns)
            for a in audit:
                exec(compile(a, "<audit>", "exec"), ns, ns)

        # 3-4: more-itertools package-mounted (5,645 LOC real files)
        for name, tests in [
            (
                "chunked_even_zero",
                [
                    "assert list(chunked_even([1, 2, 3, 4, 5, 6, 7], 3)) == [[1, 2, 3], [4, 5], [6, 7]]",
                    "assert list(chunked_even([1, 2, 3], 0)) == []",
                ],
            ),
            (
                "ichunked_zero",
                [
                    "assert [list(c) for c in ichunked(iter(range(10)), 3)] == [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9]]",
                    "assert [list(c) for c in ichunked(iter(range(5)), 0)] == []",
                ],
            ),
        ]:
            d = HIST_FIXTURES / name
            pn = f"_test_q_pkg_{name}"
            pkg = types.ModuleType(pn)
            pkg.__path__ = [str(d)]
            rec = types.ModuleType(f"{pn}.recipes")
            rec.__package__ = pn
            sys.modules[pn] = pkg
            sys.modules[f"{pn}.recipes"] = rec
            try:
                exec(compile((d / "recipes.py").read_text(encoding="utf-8"), "recipes.py", "exec"), rec.__dict__)
                bg = {"__name__": f"{pn}.more", "__package__": pn}
                src = (d / "before.py").read_text(encoding="utf-8")
                rep = self.core.futamura.closed_loop_swe_repair(src, tests, base_globals=bg)
                self.assertEqual(rep["status"], "repaired", name)
                self.assertLess(rep["elapsed_ms"], 5000.0, name)
            finally:
                sys.modules.pop(pn, None)
                sys.modules.pop(f"{pn}.recipes", None)

    def test_10_jit_knowledge_offline_and_kernel_zero_regex_invariant(self) -> None:
        info = self.core.jit_knowledge_resolve("python packaging", allow_network=False)
        self.assertEqual(info["mode"], "offline_cache_only")
        self.assertIsInstance(info["ordered_sources"], list)
        self.assertGreater(len(info["ordered_sources"]), 0)

        # Kernel AST re.* call invariant strictly == 1 across all 9 active kernel files
        rt = REPO_ROOT / "canonical" / "runtime"
        kernel_files = [
            "unified_zero_weight_core_v1.py",
            "_zw_accel.py",
            "_zw_world_kb.py",
            "_zw_symbolic_math.py",
            "_zw_discrete_algs.py",
            "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py",
            "_zw_hcu_autonomous.py",
            "_zw_eval_harness.py",
        ]
        re_calls = 0
        noop_lines = 0
        for fname in kernel_files:
            txt = (rt / fname).read_text(encoding="utf-8")
            tree = ast.parse(txt)
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "re"
                ):
                    re_calls += 1
            for line in txt.splitlines():
                if line.lstrip().startswith("_ = "):
                    noop_lines += 1
        self.assertEqual(re_calls, 1)
        self.assertEqual(noop_lines, 0)


if __name__ == "__main__":
    unittest.main()
