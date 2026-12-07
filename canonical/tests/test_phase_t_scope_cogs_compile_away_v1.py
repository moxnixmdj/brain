"""Phase T verification:
  T1. Scope-aware general AST candidate synthesis (`ast_scope_guard_strengthen`,
      `ast_scope_var_subst`, `ast_scope_in_tuple_expand`) + end-to-end class repair.
  T2. C99 `COGSObsEGraph` counterexample-guided bottom-up program synthesizer
      (`int`/`str`/`list`/`dict` + conditional `if/else` + CEGIS counterexample splits).
  T3. `Iter 5` compile-away cold-miss protocol (`solve_swe_compile_away`):
      - default `cold_miss_proposer=None` -> strict $0 fail-closed abstention + KernelPath trace;
      - bad proposed patches rejected by exact verifier;
      - verified cold-miss patch compiled instantly into `swe_skill_store` + `ASTDiffFMIndex`;
      - next unseen equivalent bug solves at `layer1_warm_skill` with `proposer_calls == 0`.
"""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestPhaseTScopeCogsCompileAwayV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_01_scope_aware_guard_var_and_dunder_tuple_synthesis(self) -> None:
        # (a) Scope-aware guard strengthening: `if self.show_envvar:` -> `and self.envvar is not None`
        src_a = (
            "class Opt:\n"
            "    def __init__(self, show_envvar, envvar):\n"
            "        self.show_envvar = show_envvar\n"
            "        self.envvar = envvar\n"
            "    def hint(self):\n"
            "        if self.show_envvar:\n"
            "            return 'ENV=' + self.envvar\n"
            "        return ''\n"
        )
        ra = self.core.closed_loop_swe_repair_instant(
            src_a,
            [
                "assert Opt(True, 'HOME').hint() == 'ENV=HOME'",
                "assert Opt(True, None).hint() == ''",
                "assert Opt(False, 'HOME').hint() == ''",
            ],
        )
        self.assertEqual(ra["status"], "repaired", f"Got {ra}")
        self.assertIn("self.envvar is not None", ra["patched_source"])

        # (b) Same-stem `self.<attr>` -> in-scope local variable substitution
        src_b = (
            "class Flag:\n"
            "    def __init__(self, default):\n"
            "        self.default = default\n"
            "    def pick(self, override):\n"
            "        default_value = override if override is not None else self.default\n"
            "        return 'yes' if self.default else 'no'\n"
        )
        rb = self.core.closed_loop_swe_repair_instant(
            src_b,
            [
                "assert Flag(False).pick(True) == 'yes'",
                "assert Flag(True).pick(False) == 'no'",
                "assert Flag(True).pick(None) == 'yes'",
            ],
        )
        self.assertEqual(rb["status"], "repaired", f"Got {rb}")
        self.assertIn("default_value", rb["patched_source"].splitlines()[-1])

        # (c) Same-prefix/dunder string literal -> tuple membership expansion
        src_c = (
            "SKIP_MARK = '__version__'\n"
            "def is_public(name):\n"
            "    if name != '__version_info__':\n"
            "        return True\n"
            "    return False\n"
        )
        cands_c = self.core.propose_scope_aware_repairs(src_c, [3], max_candidates=120)
        self.assertTrue(
            any(
                c["op"] == "ast_scope_in_tuple_expand"
                and "'__version__'" in c["patched_source"]
                and "'__version_info__'" in c["patched_source"]
                for c in cands_c
            ),
            f"Ops: {sorted({c['op'] for c in cands_c})}",
        )

    def test_02_cogs_obsegraph_synthesizes_arithmetic_and_conditional(self) -> None:
        # 2 * (a + b) via C99 COGSObsEGraph
        res_arith = self.core.synthesize_cogs_obsegraph(
            [((2, 3), 10), ((4, 5), 18), ((0, 7), 14), ((1, 1), 4)],
            param_names=["a", "b"],
            max_depth=2,
        )
        self.assertTrue(res_arith["found"], f"Got {res_arith}")
        self.assertEqual(res_arith["weights"], 0)
        ns: dict[str, object] = {}
        exec(res_arith["source"], ns, ns)
        fn = ns["synthesized"]
        self.assertTrue(callable(fn))
        self.assertEqual(fn(10, 20), 60)  # 2 * (a + b)

        # Piecewise conditional: max(0, x) or x if x > 0 else 0
        res_cond = self.core.synthesize_cogs_obsegraph(
            [((-5,), 0), ((-1,), 0), ((0,), 0), ((3,), 3), ((9,), 9)],
            param_names=["x"],
            max_depth=2,
        )
        self.assertTrue(res_cond["found"], f"Got {res_cond}")
        ns2: dict[str, object] = {}
        exec(res_cond["source"], ns2, ns2)
        self.assertEqual(ns2["synthesized"](-42), 0)
        self.assertEqual(ns2["synthesized"](42), 42)

    def test_03_cogs_obsegraph_cegis_counterexample_refinement(self) -> None:
        # Start with ambiguous examples where BOTH `x + x` and `x * x` fit: (0->0, 2->4)
        # Oracle provides counterexample (3 -> 9), forcing C99 `cogs_split_eclasses_u64`!
        def _oracle(fn):
            for x in (0, 1, 2, 3, 5, -4):
                if fn(x) != x * x:
                    return ((x,), x * x)
            return None

        res = self.core.synthesize_cogs_obsegraph(
            [((0,), 0), ((2,), 4)],
            param_names=["x"],
            max_depth=1,
            oracle_fn=_oracle,
            max_cegis_rounds=6,
        )
        self.assertTrue(res["found"], f"Got {res}")
        self.assertGreaterEqual(res["cegis_rounds"], 2)
        self.assertGreaterEqual(res["cogs_splits"], 1)
        ns: dict[str, object] = {}
        exec(res["source"], ns, ns)
        self.assertEqual(ns["synthesized"](7), 49)

    def test_04_cogs_obsegraph_string_and_list_synthesis(self) -> None:
        # Normalize whitespace-separated words joined by hyphen
        res_str = self.core.synthesize_cogs_obsegraph(
            [(("  hello   world ",), "hello-world"), (("a  b c",), "a-b-c")],
            param_names=["s"],
            max_depth=2,
        )
        self.assertTrue(res_str["found"], f"Got {res_str}")
        ns: dict[str, object] = {}
        exec(res_str["source"], ns, ns)
        self.assertEqual(ns["synthesized"]("  foo   bar  baz "), "foo-bar-baz")

        # Unique sorted list
        res_lst = self.core.synthesize_cogs_obsegraph(
            [(([3, 1, 2, 1],), [1, 2, 3]), (([5, 5, 4],), [4, 5])],
            param_names=["xs"],
            max_depth=1,
        )
        self.assertTrue(res_lst["found"], f"Got {res_lst}")
        ns2: dict[str, object] = {}
        exec(res_lst["source"], ns2, ns2)
        self.assertEqual(ns2["synthesized"]([9, 2, 9, 1]), [1, 2, 9])

    def test_05_compile_away_default_zero_cost_abstains_with_trace_packet(self) -> None:
        fresh = UnifiedZeroWeightCoreV1()
        # Novel transform outside built-in AST single-op library
        buggy = (
            "def encode_tag(raw):\n"
            "    return raw.strip()\n"
        )
        tests = [
            "assert encode_tag('  AbC  ') == 'TAG:abc:3'",
            "assert encode_tag('xy') == 'TAG:xy:2'",
        ]
        out = fresh.solve_swe_compile_away(buggy, tests)
        self.assertEqual(out["layer"], "layer3_cold_miss_abstained")
        self.assertEqual(out["proposer_calls"], 0)
        self.assertEqual(out["spend_usd"], 0.0)
        self.assertIn(2, out["trace_summary"]["fault_lines"])
        self.assertFalse(out["trace_summary"]["has_source_traceback"])

    def test_06_compile_away_rejects_bad_patch_then_compiles_good_patch_to_warm_skill(self) -> None:
        from canonical.runtime._zw_accel import ASTDiffFMIndex

        fresh = UnifiedZeroWeightCoreV1()
        fm = ASTDiffFMIndex()

        bug_a = "def norm_slug(text):\n    return text.strip()\n"
        tests_a = [
            "assert norm_slug('  Hello  ') == 'v2|hello|35'",
            "assert norm_slug('WORLD') == 'v2|world|35'",
            "assert norm_slug('ab') == 'v2|ab|14'",
        ]
        # 1) Bad proposer patch is rejected by exact verifier
        bad = fresh.solve_swe_compile_away(
            bug_a,
            tests_a,
            fm_index=fm,
            cold_miss_proposer=lambda pkt: "def norm_slug(text):\n    return 'wrong'\n",
        )
        self.assertEqual(bad["layer"], "layer4_cold_miss_rejected")
        self.assertEqual(bad["proposer_calls"], 1)

        # 2) Valid proposer patch receives concrete KernelPath packet, verifies, AND compiles!
        seen_packets: list[dict[str, object]] = []

        def _stub_proposer(pkt: dict[str, object]) -> str:
            seen_packets.append(pkt)
            return "def norm_slug(text):\n    return f'v2|{text.strip().lower()}|{len(text.strip()) * 7}'\n"

        good = fresh.solve_swe_compile_away(
            bug_a, tests_a, fm_index=fm, cold_miss_proposer=_stub_proposer
        )
        self.assertEqual(good["status"], "repaired")
        self.assertEqual(good["layer"], "layer4_cold_miss_compiled")
        self.assertTrue(good["skill_induced"])
        self.assertEqual(good["proposer_calls"], 1)
        self.assertEqual(len(seen_packets), 1)
        self.assertIn("state_transitions", seen_packets[0])
        self.assertEqual(len(fm.records), 1)

        # 3) Unseen Bug B (different function + variable name) compiles away to Layer 1
        #    with ZERO proposer calls!
        bug_b = "def clean_key(raw_key):\n    return raw_key.strip()\n"
        tests_b = [
            "assert clean_key('  Alpha  ') == 'v2|alpha|35'",
            "assert clean_key('BETA') == 'v2|beta|28'",
        ]

        def _must_not_be_called(_pkt: dict[str, object]) -> str:
            raise AssertionError("Cold-miss proposer should NOT be called after skill compilation!")

        warm = fresh.solve_swe_compile_away(
            bug_b, tests_b, fm_index=fm, cold_miss_proposer=_must_not_be_called
        )
        self.assertEqual(warm["status"], "repaired")
        self.assertEqual(warm["layer"], "layer1_warm_skill")
        self.assertEqual(warm["repair_mode"], "instant_skill_store")
        self.assertEqual(warm["proposer_calls"], 0)
        self.assertEqual(warm["candidates_tried"], 1)
        self.assertEqual(warm["compile_away_stats"]["warm_skill_hits"], 1)
        self.assertGreaterEqual(warm["compile_away_stats"]["skills_compiled"], 1)

    def test_07_active_kernel_invariants_preserved(self) -> None:
        re_calls = 0
        discard_lines = 0
        for fn in (
            "unified_zero_weight_core_v1.py",
            "_zw_accel.py",
            "_zw_symbolic_math.py",
            "_zw_world_kb.py",
            "_zw_discrete_algs.py",
            "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py",
            "_zw_hcu_autonomous.py",
            "_zw_eval_harness.py",
        ):
            txt = (REPO_ROOT / "canonical" / "runtime" / fn).read_text(encoding="utf-8")
            for ln in txt.splitlines():
                if ln.lstrip().startswith("_ = "):
                    discard_lines += 1
            tree = ast.parse(txt)
            for n in ast.walk(tree):
                if (
                    isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute)
                    and isinstance(n.func.value, ast.Name)
                    and n.func.value.id == "re"
                ):
                    re_calls += 1
        self.assertEqual(re_calls, 1)
        self.assertEqual(discard_lines, 0)


if __name__ == "__main__":
    unittest.main()
