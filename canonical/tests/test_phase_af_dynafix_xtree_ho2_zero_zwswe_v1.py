#!/usr/bin/env python3
"""Phase AF deterministic verification suite (0 weights, 0 new regex, 0 `_ = `):
  AF1: Monotone 2-hunk recovery from `Stage 0b` `type_coerce_wrap` + recursive repair
       (`ho2:type_coerce_wrap:<w>+<mode2>`) — closes compound `TypeError` + semantic bugs.
  AF2: `DynaFix` (`arXiv:2512.24635v3`) / `DAIRA` (`arXiv:2603.22048v2`) live execution-frame
       same-type local identifier swaps, object attribute swaps, typo fixes, & `self.attr -> local`.
  AF3: `X-Tree` (`arXiv:2609.32993`, Oct 2026) zero-LLM bottom-up hierarchical experience-tree
       tokenizer for multi-domain trajectories (SWE / TB / OSWorld / ARC), 100% lossless.
  AF4: 100% elimination of `zero_weight_swe_v1` imports from `unified_zero_weight_core_v1.py`
       (`#7249` legacy imports `5 -> 4`, `71.4%` removed from `14`) via zero-regex
       `RepoSymbolGraphNative` + `localize_zero_line_native`, preserving kernel invariants.
"""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

from canonical.runtime._zw_swe_terminal_ui import expand_xtree_sequence
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


class TestPhaseAFDynaFixXTreeHo2ZeroZWSwe(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_af1_monotone_compound_type_coerce_and_semantic_repair(self) -> None:
        src = (
            "from itertools import cycle, islice\n"
            "def tail_len_diff(s, k):\n"
            "    n = s\n"
            "    return max(0, n - k)\n"
            "def spin(items, m):\n"
            "    it = iter(items)\n"
            "    return list(islice(it, m))\n"
        )
        tests = [
            "assert tail_len_diff('abcdef', 2) == 4",
            "assert tail_len_diff('hi', 5) == 0",
            "assert spin(['X', 'Y'], 5) == ['X', 'Y', 'X', 'Y', 'X']",
        ]
        r = self.core.futamura.closed_loop_swe_repair(src, tests)
        self.assertEqual(r["status"], "repaired", r)
        self.assertEqual(r["repair_mode"], "ho2:type_coerce_wrap:len+scope_unary_wrap:cycle", r)

    def test_af2_dynafix_live_frame_ident_and_attr_substitution(self) -> None:
        # 1. Wrong same-type local variable (`TSSB-3M` #1: Change Identifier Used)
        src_id = (
            "def net_total(subtotal, tax, discount):\n"
            "    gross = subtotal + tax\n"
            "    return gross - tax\n"
        )
        r1 = self.core.futamura.closed_loop_swe_repair(
            src_id,
            [
                "assert net_total(100, 10, 25) == 85",
                "assert net_total(50, 5, 12) == 43",
                "assert net_total(200, 30, 7) == 223",
            ],
        )
        self.assertEqual(r1["status"], "repaired", r1)
        self.assertEqual(r1["repair_mode"], "dynafix_ident_swap", r1)

        # 2. Wrong same-type object attribute (`TSSB-3M` #6: Change Attribute Used)
        src_attr = (
            "class Box:\n"
            "    def __init__(self, width, height):\n"
            "        self.width = width\n"
            "        self.height = height\n"
            "    def perimeter(self):\n"
            "        return 2 * (self.width + self.width)\n"
        )
        r2 = self.core.futamura.closed_loop_swe_repair(
            src_attr,
            ["assert Box(3, 7).perimeter() == 20", "assert Box(5, 2).perimeter() == 14"],
        )
        self.assertEqual(r2["status"], "repaired", r2)
        self.assertEqual(r2["repair_mode"], "dynafix_attr_swap", r2)

        # 3. AttributeError typo repair from live instance `__dict__`
        src_typo = (
            "class User:\n"
            "    def __init__(self, username):\n"
            "        self.username = username\n"
            "    def greet(self):\n"
            "        return 'hi ' + self.usernam\n"
        )
        r3 = self.core.futamura.closed_loop_swe_repair(
            src_typo,
            ["assert User('ada').greet() == 'hi ada'", "assert User('lin').greet() == 'hi lin'"],
        )
        self.assertEqual(r3["status"], "repaired", r3)
        self.assertEqual(r3["repair_mode"], "dynafix_attr_typo", r3)

        # 4. `self.attr` -> same-type local variable, pruning wrong-type distractors via live frame
        from canonical.runtime._zw_swe_terminal_ui import generate_live_frame_ident_attr_patches

        src_a2l = (
            "class Formatter:\n"
            "    def __init__(self, prefix):\n"
            "        self.prefix = prefix\n"
            "    def fmt(self, tag_prefix, body, count, items, flags, ratio):\n"
            "        extra = count + len(items) + len(flags) + int(ratio)\n"
            "        return self.prefix + ':' + body + '#' + str(extra)\n"
        )
        t_a2l = [
            "assert Formatter('OLD').fmt('NEW', 'ok', 1, [0], {'a': 1}, 2.0) == 'NEW:ok#5'",
            "assert Formatter('X').fmt('Y', 'go', 0, [], {}, 0.0) == 'Y:go#0'",
        ]
        cands_a2l = generate_live_frame_ident_attr_patches(src_a2l, t_a2l, [6])
        a2l_modes = [(m, p) for m, p, _ in cands_a2l if m == "dynafix_attr_to_local"]
        self.assertTrue(any("tag_prefix + ':'" in p for _, p in a2l_modes), a2l_modes)
        # Wrong-type locals (`count`, `items`, `flags`, `ratio`, `extra`) must be pruned!
        for bad_var in ("count", "items", "flags", "ratio", "extra"):
            self.assertFalse(any(f"return {bad_var} +" in p for _, p in a2l_modes), bad_var)
        r4 = self.core.futamura.closed_loop_swe_repair(src_a2l, t_a2l)
        self.assertEqual(r4["status"], "repaired", r4)
        self.assertIn("tag_prefix + ':'", r4["patched_source"], r4)

    def test_af3_xtree_hierarchical_experience_tokenizer_lossless(self) -> None:
        trajs = [
            ["open_settings", "click_network", "toggle_proxy", "click_save", "close_modal"],
            ["open_settings", "click_network", "toggle_proxy", "click_save", "verify_ip"],
            ["open_settings", "click_network", "toggle_proxy", "click_save", "restart_app"],
            ["open_settings", "click_network", "edit_dns", "click_save"],
        ]
        xt = self.core.induce_xtree_skills(trajs, max_merges=16, min_freq=2)
        self.assertTrue(xt["lossless"])
        self.assertEqual(xt["weights"], 0)
        self.assertEqual(xt["spend_usd"], 0.0)
        self.assertGreater(xt["compression_ratio"], 1.8, xt)
        self.assertGreaterEqual(xt["max_hierarchy_depth"], 2, xt)
        for enc, orig in zip(xt["encoded"], trajs):
            self.assertEqual(expand_xtree_sequence(enc, xt["macros"]), orig)

    def test_af4_native_repo_symbol_graph_and_zero_zw_swe_import(self) -> None:
        files = {
            "pkg/auth.py": (
                "class TokenValidator:\n"
                "    def verify_signature(self, token, secret):\n"
                "        '''Verify HMAC signature.'''\n"
                "        return compute_digest(token, secret)\n"
            ),
            "pkg/crypto.py": (
                "def compute_digest(payload, key):\n"
                "    return str(payload) + str(key)\n"
            ),
            "pkg/unrelated.py": "def render_banner():\n    return 'hello'\n",
        }
        hits = self.core.localize_issue(
            "Bug in `TokenValidator.verify_signature` when verifying HMAC signatures",
            files,
            traceback_text='File "pkg/auth.py", line 4, in verify_signature',
            top_k=5,
        )
        self.assertTrue(hits)
        self.assertEqual(hits[0]["file"], "pkg/auth.py")
        self.assertEqual(hits[0]["symbol"], "TokenValidator.verify_signature")
        # Call-graph diffusion pulls in callee `compute_digest` ahead of unrelated code
        syms = [h["symbol"] for h in hits]
        self.assertIn("compute_digest", syms)
        self.assertLess(syms.index("compute_digest"), syms.index("render_banner") if "render_banner" in syms else 99)

        core_txt = Path("canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
        self.assertNotIn("from canonical.runtime.fast_substrate_v1", core_txt)
        self.assertNotIn("from canonical.runtime.zero_weight_swe_v1", core_txt)
        legacy_hits = sum(
            1
            for ln in core_txt.splitlines()
            if ln.strip().startswith("from canonical.runtime.")
            and any(
                m in ln
                for m in ("fast_substrate_v1", "zero_weight_swe_v1", "zero_weight_env_v1", "zero_weight_nl_cas_v1")
            )
        )
        self.assertLessEqual(legacy_hits, 4, f"expected <=4 #7249 imports, found {legacy_hits}")

        for rel, allowed_re in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_symbolic_math.py", 0),
            ("canonical/runtime/_zw_swe_terminal_ui.py", 1),
        ]:
            txt = Path(rel).read_text(encoding="utf-8")
            self.assertEqual(sum(1 for l in txt.splitlines() if l.strip().startswith("_ = ")), 0, rel)
            re_hits = sum(
                1
                for nd in ast.walk(ast.parse(txt))
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
            self.assertLessEqual(re_hits, allowed_re, f"{rel}: {re_hits} re.*")


if __name__ == "__main__":
    unittest.main()
