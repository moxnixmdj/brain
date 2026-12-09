"""Phase BG regression & integration tests (`BG-1`..`BG-4`, zero external deps, zero weights).

Covers:
  - BG-1: Pure-C99 depth-1..6 compositional ARC beam/EA synthesis, residual 2-grid pixel LUT,
    and discrete train-only GraphTM op-bigram prior API (no ARC eval inspection).
  - BG-2: Live runtime execution wiring of 6 zero-dep organs (E-Stitch semantic generalizer,
    NegativeSpaceInvariantStore isolation, DBSP belief update/retract memory, epistemic doc
    compiler, WebMCP/a11y action grammar + bidirectional FST lens, gradient-free law
    consolidation during sleep_consolidate).
  - BG-3: Large-file sibling guard induction (`historical_repair_projects_v1` 4/4 incl. generator
    bare `return`), generalized CRT (coprime, consistent non-coprime, inconsistent abstention),
    compound/depreciation/half-life exact growth, polyglot TS strict-inequality polarity,
    and `time_budget_s` / `RLIMIT_AS` SWE containment.
  - BG-4: `AutumnSynth` latent-state automaton induction and `SL^lambda` register automaton
    learning, plus `0 re.*` invariant on core BG/BE/BD/ARC modules.
"""

from __future__ import annotations

import ast
import difflib
import pathlib
import sys
import types
import unittest

from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import UnifiedCapabilityRouter
from canonical.runtime.unified_zero_weight_core_v1 import eval_formal_term
from canonical.swe_kernel.arc_fairly_symbolic_v1 import (
    fit_arc_bigram_prior_from_programs,
    reset_arc_bigram_prior,
    solve_arc_task_c99,
)
from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import (
    bf_learn_register_automaton,
    bg_autumnsynth_induce_latent_automaton,
    bg_sllambda_learn_register_automaton,
    bg_solve_dialogue_belief_memory,
    bg_swe_estitch_and_sibling_repair,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
HIST_ROOT = REPO_ROOT / "canonical" / "tests" / "fixtures" / "historical_repair_projects_v1"


def _pkg_globals(d: pathlib.Path, pkg_name: str):
    if not (d / "recipes.py").exists():
        return None
    pkg = types.ModuleType(pkg_name)
    pkg.__path__ = [str(d)]
    sys.modules[pkg_name] = pkg
    rec_mod = types.ModuleType(f"{pkg_name}.recipes")
    rec_mod.__package__ = pkg_name
    sys.modules[f"{pkg_name}.recipes"] = rec_mod
    exec(compile((d / "recipes.py").read_text(), str(d / "recipes.py"), "exec"), rec_mod.__dict__)
    return {"__package__": pkg_name, "__name__": f"{pkg_name}.more"}


def _mirror_h_union(g):
    h, w = len(g), len(g[0])
    out = [row[:] for row in g]
    for r in range(h):
        for c in range(w):
            if out[r][c] == 0 and g[r][w - 1 - c] != 0:
                out[r][c] = g[r][w - 1 - c]
    return out


def _hollow_4(g):
    h, w = len(g), len(g[0])
    out = [row[:] for row in g]
    for r in range(1, h - 1):
        for c in range(1, w - 1):
            if g[r][c] and g[r - 1][c] and g[r + 1][c] and g[r][c - 1] and g[r][c + 1]:
                out[r][c] = 0
    return out


def _recolor(g, src, dst):
    return [[dst if v == src else v for v in row] for row in g]


class TestPhaseBG(unittest.TestCase):
    def test_bg1_c99_arc_depth3_composition_and_bigram_prior(self):
        grids = [
            [[0, 2, 2, 0, 0, 0], [0, 2, 2, 0, 0, 0], [0, 2, 2, 0, 0, 0], [0, 0, 0, 0, 0, 0]],
            [[0, 0, 0, 0, 0, 0], [2, 2, 2, 0, 0, 0], [2, 2, 2, 0, 0, 0], [2, 2, 2, 0, 0, 0]],
            [[0, 2, 2, 2, 0, 0], [0, 2, 2, 2, 0, 0], [0, 2, 2, 2, 0, 0], [0, 0, 0, 0, 0, 0]],
        ]
        tr = [{"input": g, "output": _recolor(_hollow_4(_mirror_h_union(g)), 2, 5)} for g in grids[:2]]
        te = [{"input": grids[2]}]
        want = _recolor(_hollow_4(_mirror_h_union(grids[2])), 2, 5)
        try:
            n_pairs = fit_arc_bigram_prior_from_programs(["op81|op41|d0|cm1", "op8|op93|op91"])
            self.assertEqual(n_pairs, 3)
            res = solve_arc_task_c99(tr, te, budget_ms=600)
            self.assertEqual(res["backend"], "c99")
            self.assertEqual(res["weights"], 0)
            self.assertTrue(res["solved_train"])
            self.assertTrue(any(s["predictions"][0] == want for s in res["solutions"][:2]))
        finally:
            self.assertTrue(reset_arc_bigram_prior())

    def test_bg1_c99_arc_residual_pair_lut_generalization(self):
        # Output recolors pixels created by horizontal mirror union (bg in base, 3 in mirror) to 8
        def _rule(g):
            h, w = len(g), len(g[0])
            out = [row[:] for row in g]
            for r in range(h):
                for c in range(w):
                    if g[r][c] == 0 and g[r][w - 1 - c] == 3:
                        out[r][c] = 8
            return out

        gs = [
            [[3, 0, 0, 0], [0, 3, 0, 0], [3, 3, 0, 0]],
            [[0, 3, 0, 0], [3, 0, 0, 0], [0, 0, 0, 0]],
            [[3, 3, 0, 0], [3, 0, 0, 0], [0, 3, 0, 0]],
        ]
        res = solve_arc_task_c99(
            [{"input": g, "output": _rule(g)} for g in gs[:2]],
            [{"input": gs[2]}],
            budget_ms=600,
        )
        self.assertTrue(res["solved_train"])
        self.assertTrue(any(s["predictions"][0] == _rule(gs[2]) for s in res["solutions"][:2]))

    def test_bg2_estitch_sibling_guard_bridge(self):
        src = (
            "def take_first(items, k):\n"
            "    if k < 0:\n"
            "        raise ValueError('k must be >= 0')\n"
            "    if k == 0:\n"
            "        return []\n"
            "    return list(items)[:k]\n\n"
            "def take_last(items, k):\n"
            "    seq = list(items)\n"
            "    return seq[-k:]\n"
        )
        tcs = [
            "assert take_last([1, 2, 3, 4], 2) == [3, 4]",
            "assert take_last([1, 2, 3, 4], 0) == []",
            "try:\n    take_last([1, 2, 3], -1)\n    assert False\nexcept ValueError:\n    pass",
        ]
        out = bg_swe_estitch_and_sibling_repair(src, tcs, context_tag="TEST_BG_SIB")
        self.assertIsInstance(out, dict)
        cands = out.get("candidates") or []
        self.assertGreater(len(cands), 0)
        # At least one candidate should execute cleanly and pass all tests
        passed = False
        for c in cands:
            psrc = c.get("patched_source") or c.get("source") or ""
            ns = {}
            try:
                exec(compile(psrc, "<cand>", "exec"), ns)
                for tc in tcs:
                    exec(compile(tc, "<test>", "exec"), ns)
                passed = True
                break
            except Exception:
                continue
        self.assertTrue(passed)

    def test_bg2_historical_repair_projects_4_of_4_exact(self):
        if not HIST_ROOT.exists():
            self.skipTest("historical_repair_projects_v1 fixture absent")
        r = UnifiedCapabilityRouter()
        cases = {
            "bits_capacity": [
                "assert Bits(0, len_=1).as_int() == 0",
                "assert Bits(1, len_=1).as_int() == 1",
                "assert Bits(3, len_=2).as_int() == 3",
                "try:\n    Bits(2, len_=1)\n    assert False\nexcept ValueError:\n    pass",
            ],
            "unit_boundary": [
                "assert bytes2human(0) == '0B'",
                "assert bytes2human(1023) == '1023B'",
                "assert bytes2human(1024) == '1K'",
            ],
            "chunked_even_zero": [
                "assert list(chunked_even([1,2,3,4,5], 2)) == [[1,2],[3,4],[5]]",
                "assert list(chunked_even([1,2,3], 0)) == []",
                "try:\n    list(chunked_even([1,2,3], -1))\n    assert False\nexcept ValueError:\n    pass",
            ],
            "ichunked_zero": [
                "assert [list(c) for c in ichunked([1,2,3,4,5], 2)] == [[1,2],[3,4],[5]]",
                "assert list(ichunked([1,2,3], 0)) == []",
                "try:\n    list(ichunked([1,2,3], -1))\n    assert False\nexcept ValueError:\n    pass",
            ],
        }
        for name, tcs in cases.items():
            d = HIST_ROOT / name
            src = (d / "before.py").read_text()
            task = {"kind": "swe_repair", "source": src, "test_cases": tcs, "file_path": f"{name}/before.py"}
            pg = _pkg_globals(d, f"_test_bg_hist_{name}")
            if pg is not None:
                task["base_globals"] = pg
            res = r.solve(task, time_budget_s=2.0)
            self.assertTrue(res["solved"], f"{name} failed: {res}")
            self.assertEqual(res["winning_engine"], "swe.estitch_sibling_slice")
            ans = res["answer"]
            patched = ans.get("patched_source", "") if isinstance(ans, dict) else str(ans)
            if name in ("chunked_even_zero", "ichunked_zero"):
                added = [
                    ln[1:].strip()
                    for ln in difflib.unified_diff(src.splitlines(), patched.splitlines(), n=0)
                    if ln.startswith("+") and not ln.startswith("+++")
                ]
                self.assertIn("return", added, f"{name} expected bare return, got {added}")

        # Negative-space store must stay isolated in /tmp (never pollute canonical/astra_runtime/state)
        polluted = REPO_ROOT / "canonical" / "astra_runtime" / "state" / "NEGATIVE_SPACE_INVARIANTS_V1.json"
        self.assertFalse(polluted.exists(), "NegativeSpaceInvariantStore leaked into repo state dir")

        # Gradient-free law consolidation during sleep_consolidate
        sc = r.sleep_consolidate()
        self.assertGreaterEqual(int(sc.get("estitch_witness_count", 0)), 4)
        glc = sc.get("gradient_free_laws") or {}
        self.assertGreater(int(glc.get("raw_laws", 0)), 0)

    def test_bg2_dbsp_dialogue_belief_update_and_retract(self):
        turns_upd = [
            {"role": "user", "text": "region = us-east-1"},
            {"role": "user", "text": "update region = eu-central-1"},
        ]
        upd = bg_solve_dialogue_belief_memory(turns_upd, "What is region?")
        self.assertIsNotNone(upd)
        self.assertEqual(upd.get("answer"), "eu-central-1")
        self.assertTrue(upd.get("superseded"))

        turns_ret = [
            {"role": "user", "text": "region = eu-central-1"},
            {"role": "user", "text": "forget region"},
        ]
        ret = bg_solve_dialogue_belief_memory(turns_ret, "What is region?")
        self.assertIsNotNone(ret)
        self.assertFalse(ret.get("present"))
        self.assertTrue(ret.get("retracted"))

    def test_bg2_epistemic_doc_compiler_cli_and_http(self):
        r = UnifiedCapabilityRouter()
        rc = r.solve({
            "help_text": (
                "Usage: deploy [OPTIONS]\n"
                "  --env TEXT       Target environment\n"
                "  --dry-run        Simulate only\n"
            )
        })
        self.assertTrue(rc["solved"])
        self.assertEqual(rc["winning_engine"], "cli.epistemic_doc_compiler")

        rh = r.solve({
            "http_doc": (
                "GET /v2/orders - List recent orders\n"
                "POST /v2/orders - Create an order\n"
            )
        })
        self.assertTrue(rh["solved"])
        self.assertEqual(rh["winning_engine"], "cli.epistemic_doc_compiler")

    def test_bg2_webmcp_a11y_and_fst_lens(self):
        r = UnifiedCapabilityRouter()
        rw = r.solve({
            "prompt": "submit invoice form",
            "a11y_tree": {"role": "document", "children": [{"role": "button", "name": "Submit Invoice", "id": "b1"}]},
            "webmcp_tools": [{"name": "submit_invoice", "description": "Submit invoice", "inputSchema": {"type": "object"}}],
        })
        self.assertTrue(rw["solved"])
        self.assertEqual(rw["winning_engine"], "ui.webmcp_action_grammar")

        rl = r.solve({
            "lens_pairs": [("host: a.local", "a.local"), ("host: b.local", "b.local"), ("host: c.local", "c.local")]
        })
        self.assertTrue(rl["solved"])
        self.assertEqual(rl["winning_engine"], "synth.bidirectional_fst_lens")
        self.assertIn("forward_source", rl["answer"])

    def test_bg3_generalized_crt_and_inconsistent_abstain(self):
        self.assertEqual(eval_formal_term(("CRT", (2, 3), (3, 5), (2, 7))), 23)
        self.assertEqual(eval_formal_term(("CRT", (1, 4), (3, 6))), 9)
        self.assertIsNone(eval_formal_term(("CRT", (1, 4), (2, 6))))

        r = UnifiedCapabilityRouter()
        r_ok = r.solve({"prompt": "Find the smallest positive integer x such that x ≡ 1 (mod 3), x ≡ 4 (mod 5), and x ≡ 6 (mod 7)."})
        self.assertTrue(r_ok["solved"])
        self.assertEqual(int(round(float(str(r_ok["answer"]).strip().split()[0]))), 34)

        r_nc = r.solve({"prompt": "Find the smallest positive integer x such that x ≡ 1 (mod 4) and x ≡ 3 (mod 6)."})
        self.assertTrue(r_nc["solved"])
        self.assertEqual(int(round(float(str(r_nc["answer"]).strip().split()[0]))), 9)

        r_bad = r.solve({"prompt": "Find the smallest positive integer x such that x ≡ 1 (mod 4) and x ≡ 2 (mod 6)."})
        self.assertFalse(r_bad["solved"])

    def test_bg3_exact_growth_interest_depreciation_halflife(self):
        r = UnifiedCapabilityRouter()
        rc = r.solve({"prompt": "If $2,400 is invested at 6% annual interest compounded monthly for 3 years, what is the final amount?"})
        self.assertTrue(rc["solved"])
        self.assertAlmostEqual(float(str(rc["answer"]).replace("$", "").replace(",", "").split()[0]), 2872.03, places=2)

        rd = r.solve({"prompt": "A server costs $15,000 and depreciates by 20% per year. What is its value after 3 years?"})
        self.assertTrue(rd["solved"])
        self.assertAlmostEqual(float(str(rd["answer"]).replace("$", "").replace(",", "").split()[0]), 7680.0, places=2)

        rh = r.solve({"prompt": "A 200 gram radioactive sample has a half-life of 4 hours. How many grams remain after 12 hours?"})
        self.assertTrue(rh["solved"])
        self.assertAlmostEqual(float(str(rh["answer"]).replace(",", "").split()[0]), 25.0, places=2)

    def test_bg3_polyglot_ts_strict_inequality_polarity(self):
        r = UnifiedCapabilityRouter()
        res = r.solve({
            "language": "typescript",
            "source": "export function canRetry(attempt: number, max: number): boolean {\n  return attempt <= max;\n}\n",
            "instruction": "Retry should only succeed when attempt is strictly less than max.",
        })
        self.assertTrue(res["solved"])
        self.assertIn("attempt < max", str(res["answer"]))

    def test_bg3_swe_infinite_loop_time_budget_containment(self):
        r = UnifiedCapabilityRouter()
        src = "def spin(n):\n    while n > 0:\n        pass\n    return 0\n"
        res = r.solve({"source": src, "test_cases": ["assert spin(3) == 0"]}, time_budget_s=0.5)
        self.assertIn("elapsed_ms", res)
        self.assertLess(float(res["elapsed_ms"]), 4000.0)

    def test_bg4_autumnsynth_latent_latch(self):
        # Latent 2-state latch: `arm` keeps obs='off' but arms latch so `fire` yields 'boom'
        hist = [
            ("off", "fire", "off"),
            ("off", "arm", "off"),
            ("off", "fire", "boom"),
            ("boom", "reset", "off"),
            ("off", "fire", "off"),
            ("off", "arm", "off"),
            ("off", "fire", "boom"),
        ]
        model = bg_autumnsynth_induce_latent_automaton(hist, max_k=3)
        self.assertIsNotNone(model)
        self.assertGreaterEqual(int(model.get("num_latent_states", model.get("k", 0))), 2)

    def test_bg4_sl_lambda_register_automaton(self):
        def _exec(trace):
            reg = None
            outs = []
            for op, val in trace:
                if op == "put":
                    reg = val
                    outs.append("ok")
                else:
                    outs.append("hit" if (reg is not None and val == reg) else "miss")
            return outs

        out = bg_sllambda_learn_register_automaton(["put", "get"], _exec, probe_values=(10, 20, 30))
        self.assertIsInstance(out, dict)
        self.assertTrue(out.get("learned"))
        self.assertEqual(out.get("algorithm"), "SL_lambda_classification_tree")
        self.assertGreater(int(out.get("mq_queries", 0)), 0)
        self.assertEqual(int(out.get("num_locations", 0)), 2)
        out2 = bf_learn_register_automaton(["put", "get"], _exec, use_sl_lambda=True)
        self.assertIsInstance(out2, dict)
        self.assertTrue(out2.get("learned"))

    def test_bg_zero_regex_invariant(self):
        for rel in (
            "canonical/swe_kernel/phase_bd_general_engines_v1.py",
            "canonical/swe_kernel/phase_be_flywheel_and_world_v1.py",
            "canonical/runtime/instant_swe_skill_store_v1.py",
            "canonical/swe_kernel/arc_fairly_symbolic_v1.py",
        ):
            tree = ast.parse((REPO_ROOT / rel).read_text())
            has_re = any(
                (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
                or (isinstance(n, ast.ImportFrom) and n.module == "re")
                for n in ast.walk(tree)
            )
            self.assertFalse(has_re, f"{rel} must not import re")


if __name__ == "__main__":
    unittest.main()
