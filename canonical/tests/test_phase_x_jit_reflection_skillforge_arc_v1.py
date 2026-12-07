#!/usr/bin/env python3
"""Phase X deterministic verification suite (0 weights, 0 new regex, 0 task templates):
  X1: Live runtime `dir(obj)` custom attribute & pure 0-arg method JIT discovery (no hardcoded names)
  X2: Universal live-traceback `except` tuple widening for arbitrary built-in + custom exceptions
  X3a: Interior angelic string synthesis via excavated `backward_witness_synthesizer_v1` (FlashMeta)
  X3b: Interior angelic sequence transform synthesis (`sorted(...)` before dict return)
  X3c: Universal missing `f`-string prefix on `{in_scope_var}` literals (zero regex, skips `.format()`)
  X4: Persistent excavated `ArcGestaltEStitchSolver` (`1,829L, re=0`) continual E-Stitch macro learning
  X5a: AST forward+reverse import-graph context expander (`arXiv:2604.05481`, `0` regex)
  X5b: `EntityJITSkillForge` two-stage success + pitfall JIT memory (`arXiv:2608.18933` + `2611.01701`)
  X6: 0 new AST `re.*` calls across active kernel & excavated organs
"""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseXJitReflectionSkillForgeArc(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_x1_live_runtime_dir_obj_method_discovery(self) -> None:
        src = (
            "class Record:\n"
            "    def __init__(self, raw, slug):\n"
            "        self.raw = raw\n"
            "        self.slug = slug\n"
            "    def canonical_key(self):\n"
            "        return self.slug.lower()\n"
            "def get_key(rec):\n"
            "    key = rec.raw\n"
            "    return f'k:{key}'\n"
        )
        tests = [
            "assert get_key(Record('NOISE', 'User_A')) == 'k:user_a'",
            "assert get_key(Record('OTHER', 'Item_9')) == 'k:item_9'",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_live_obj_reflection")
        self.assertEqual(res["synthesized_expr"], "rec.canonical_key()")
        ns: dict = {}
        exec(compile(res["patched_source"], "<x1>", "exec"), ns, ns)
        # Held-out unseen instance
        self.assertEqual(ns["get_key"](ns["Record"]("XYZ", "Admin_Pro")), "k:admin_pro")

    def test_x2_universal_traceback_except_widening_custom_and_builtin(self) -> None:
        src = (
            "class QuotaError(Exception):\n"
            "    pass\n"
            "def call_guarded(fn, x):\n"
            "    try:\n"
            "        return fn(x)\n"
            "    except ValueError:\n"
            "        return None\n"
        )
        tests = [
            "assert call_guarded(int, '42') == 42",
            "assert call_guarded(int, 'bad') is None",
            "def _q(v): raise QuotaError(v)\nassert call_guarded(_q, 1) is None",
            "def _k(v): raise KeyError(v)\nassert call_guarded(_k, 'a') is None",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "traceback_except_widen")
        ns: dict = {}
        exec(compile(res["patched_source"], "<x2>", "exec"), ns, ns)
        QE = ns["QuotaError"]
        # Held-out unseen callers raising QuotaError / KeyError, while RuntimeError STILL escapes!
        self.assertIsNone(ns["call_guarded"](lambda _: (_ for _ in ()).throw(QE("unseen")), 99))
        self.assertIsNone(ns["call_guarded"](lambda _: {}["missing"], 0))
        with self.assertRaises(RuntimeError):
            ns["call_guarded"](lambda _: (_ for _ in ()).throw(RuntimeError("boom")), 0)

    def test_x3a_interior_string_flashmeta_backward_witness(self) -> None:
        src = (
            "def build_record(raw, uid):\n"
            "    tag = raw\n"
            "    return {'id': uid, 'tag': tag, 'ok': True}\n"
        )
        tests = [
            "assert build_record('  Admin ', 1) == {'id': 1, 'tag': 'admin', 'ok': True}",
            "assert build_record(' GUEST\\n', 2) == {'id': 2, 'tag': 'guest', 'ok': True}",
            "assert build_record('Mod', 3) == {'id': 3, 'tag': 'mod', 'ok': True}",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_interior_backward_witness")
        ns: dict = {}
        exec(compile(res["patched_source"], "<x3a>", "exec"), ns, ns)
        self.assertEqual(ns["build_record"]("\tRoot_User  ", 7), {"id": 7, "tag": "root_user", "ok": True})

    def test_x3b_interior_sequence_transform(self) -> None:
        src = (
            "def summarize(vals):\n"
            "    ordered = vals\n"
            "    return {'n': len(ordered), 'items': ordered}\n"
        )
        tests = [
            "assert summarize([3, 1, 2]) == {'n': 3, 'items': [1, 2, 3]}",
            "assert summarize([9, 4]) == {'n': 2, 'items': [4, 9]}",
            "assert summarize([5]) == {'n': 1, 'items': [5]}",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "angelic_interior_seq_transform")
        ns: dict = {}
        exec(compile(res["patched_source"], "<x3b>", "exec"), ns, ns)
        self.assertEqual(ns["summarize"]([8, -1, 4, 2]), {"n": 4, "items": [-1, 2, 4, 8]})

    def test_x3c_universal_missing_fstring_prefix(self) -> None:
        src = (
            "def format_err(name, code):\n"
            "    msg = 'ERR {code}: {name}'\n"
            "    return msg\n"
        )
        tests = [
            "assert format_err('io', 404) == 'ERR 404: io'",
            "assert format_err('auth', 403) == 'ERR 403: auth'",
        ]
        res = self.core.closed_loop_swe_repair_instant(src, tests)
        self.assertEqual(res["status"], "repaired", res)
        self.assertEqual(res["repair_mode"], "ast_missing_fstring_prefix")
        ns: dict = {}
        exec(compile(res["patched_source"], "<x3c>", "exec"), ns, ns)
        self.assertEqual(ns["format_err"]("disk", 507), "ERR 507: disk")

    def test_x4_persistent_arc_gestalt_estitch_solver(self) -> None:
        c = UnifiedZeroWeightCoreV1()
        train = [
            {"input": [[0, 0, 0, 0], [0, 2, 2, 0], [0, 2, 0, 0], [0, 0, 0, 0]], "output": [[2, 2], [0, 2]]},
            {"input": [[0, 0, 0], [3, 0, 0], [3, 3, 0]], "output": [[3, 3], [3, 0]]},
        ]
        test = [{"input": [[0, 0, 0, 0], [0, 0, 5, 0], [0, 5, 5, 0], [0, 0, 0, 0]]}]
        r1 = c.solve_arc_gestalt_continual(train, test, learn_macros=True)
        self.assertEqual(r1["weights"], 0)
        self.assertEqual(r1["predictions"], [[[5, 0], [5, 5]]])
        self.assertGreaterEqual(r1["learned_macro_count"], 1)
        # Second unseen task verifies macro persists: rot90_cw([[7,7],[0,7]]) == [[0,7],[7,7]]
        test2 = [{"input": [[0, 0, 0], [0, 7, 7], [0, 0, 7]]}]
        r2 = c.solve_arc_gestalt_continual(train, test2, learn_macros=True)
        self.assertEqual(r2["predictions"], [[[0, 7], [7, 7]]])
        self.assertGreaterEqual(r2["learned_macro_count"], 1)

    def test_x5_import_graph_and_entity_skillforge(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("")
            (root / "pkg" / "core.py").write_text("from .util import helper\n")
            (root / "pkg" / "util.py").write_text("def helper(): return 1\n")
            (root / "pkg" / "api.py").write_text("from pkg.core import helper\n")
            (root / "pkg" / "unrelated.py").write_text("X = 99\n")
            exp = self.core.expand_repo_context_by_imports(root, ["pkg/core.py"], max_files=6)
            self.assertEqual(exp["files"][0], "pkg/core.py")
            self.assertIn("pkg/util.py", exp["files"])
            self.assertIn("pkg/api.py", exp["files"])
            self.assertNotIn("pkg/unrelated.py", exp["files"])
            self.assertEqual(exp["weights"], 0)

        c = UnifiedZeroWeightCoreV1()
        c.record_entity_intervention(
            "pkg/auth.py",
            outcome="success",
            summary="widen except tuple for QuotaError on token fetch",
            patch_expr="except (ValueError, QuotaError):",
            stmt_source="return fn(x)",
        )
        c.record_entity_intervention(
            "pkg/auth.py",
            outcome="pitfall",
            summary="do not catch broad Exception here, breaks cancellation",
            failure_reason="masks KeyboardInterrupt/RuntimeError test",
        )
        jit = c.retrieve_entity_jit_skills("pkg/auth.py", query_state="QuotaError token fetch", stmt_source="return fn(y)")
        self.assertEqual(len(jit["successes"]), 1)
        self.assertEqual(len(jit["pitfalls"]), 1)
        glob_hits = c.retrieve_global_diagnostic_skills("QuotaError token")
        self.assertGreaterEqual(len(glob_hits), 1)

    def test_x6_zero_new_regex_in_active_kernel(self) -> None:
        for rel, allowed in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_swe_terminal_ui.py", 1),
            ("canonical/runtime/backward_witness_synthesizer_v1.py", 0),
            ("canonical/runtime/arc_gestalt_estitch_organ_v1.py", 0),
            ("canonical/swe_kernel/metamorphic_cli_compiler_v1.py", 0),
        ]:
            tree = ast.parse(Path(rel).read_text(encoding="utf-8"))
            re_hits = sum(
                1
                for nd in ast.walk(tree)
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
            self.assertLessEqual(re_hits, allowed, f"{rel} has {re_hits} re.* calls")


if __name__ == "__main__":
    unittest.main()
