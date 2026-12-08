"""Phase BB: Tests for wiring proven general hidden engines into UnifiedCapabilityRouter.

Verifies:
- 45 directly dispatched router engines across 12 domains + 244 federated engines bridged
- mem.hybrid_hdc_qa (UnifiedFastSpine + hdc_semantic_engine_v1) w/ per-conversation cache
- fast_bm25_only fallback to mem.verbatim_dialogue
- synthesize_site_general_candidates priority tier ordering (operators before return/int tweaks)
- general Python non-commutative Add swap, len(x)==0 -> len(x)<=1, yield f(x) -> yield x,
  balanced counter return True -> return ctr == 0, return [] -> return [arg]
- swe.cegis_semantic, swe.reverse_tomography, swe.zero_line_arise_localize direct execution
- math gcd/lcm zero-regex evaluation + math.hle_exact_cas fallback + open-problem abstention
- ui.osworld_zero_model a11y parsing dispatch
- nl.ccg_3val sound Barbara/Celarent/Darii syllogism + yes/no question inversion + abstention
- meta.federation_dispatch across 244 engines / 53 domains
- zero dead dispatch (every engine in engines_tried has a thinking_trace entry)
- zero re.* imports in _zw_phase_as_residual_nsam_ssr_v1.py and canonical/runtime/*.py == 2335
"""
from __future__ import annotations

import ast
import glob
import unittest
from pathlib import Path

from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import (
    UNIFIED_CAPABILITY_CATALOG,
    synthesize_site_general_candidates,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1 as Core


class TestPhaseBBHiddenEngineWiring(unittest.TestCase):
    def test_01_catalog_45_engines_and_federation_244(self) -> None:
        r = Core.build_capability_router()
        cat = r.catalog()
        self.assertEqual(cat["router_engines_total"], len(UNIFIED_CAPABILITY_CATALOG))
        self.assertGreaterEqual(cat["router_engines_total"], 45)
        self.assertEqual(len(cat["domains"]), 12)
        self.assertGreaterEqual(cat["federated_engines_total"], 200)
        self.assertGreaterEqual(cat["federated_domains_total"], 40)
        self.assertEqual(cat["weights"], 0)

    def test_02_operator_tier_ordering_prevents_loop_starvation(self) -> None:
        src = (
            "def popcnt(n):\n"
            "    c = 0\n"
            "    while n:\n"
            "        n ^= n - 1\n"
            "        c += 1\n"
            "    return c\n"
        )
        cands = synthesize_site_general_candidates(src, [], max_candidates=24)
        self.assertTrue(cands)
        # AugAssign BitXor -> BitAnd MUST come before unrelated return/int-offset mutations!
        hit_idx = next(i for i, c in enumerate(cands) if "n &= n - 1" in c["patched_source"])
        self.assertLessEqual(hit_idx, 2, f"Expected early AugAssign fix, got idx={hit_idx}: {[c['origin'] for c in cands[:6]]}")

    def test_03_general_python_ast_operators_add_swap_len_yield_counter(self) -> None:
        # 1. Non-commutative string concatenation Add swap
        s_add = "def rev_cat(a, b):\n    return a + b\n"
        c_add = synthesize_site_general_candidates(s_add, [2], max_candidates=16)
        self.assertTrue(any("return b + a" in c["patched_source"] for c in c_add))

        # 2. Sequence base-case len(xs) == 0 -> len(xs) <= 1
        s_len = "def base(xs):\n    if len(xs) == 0:\n        return xs\n    return xs[1:]\n"
        c_len = synthesize_site_general_candidates(s_len, [2], max_candidates=16)
        self.assertTrue(any("len(xs) <= 1" in c["patched_source"] for c in c_len))

        # 3. 1-arg self-recursive yield unwrap
        s_yld = "def flat(x):\n    yield flat(x)\n"
        c_yld = synthesize_site_general_candidates(s_yld, [2], max_candidates=16)
        self.assertTrue(any("yield x" in c["patched_source"] for c in c_yld))

        # 4. Balanced counter termination return True -> return depth == 0
        s_ctr = "def bal(s):\n    depth = 0\n    for ch in s:\n        depth += 1 if ch == '(' else -1\n    return True\n"
        c_ctr = synthesize_site_general_candidates(s_ctr, [5], max_candidates=16)
        self.assertTrue(any("return depth == 0" in c["patched_source"] for c in c_ctr))

        # 5. Singleton list base case return [] -> return [n]
        s_lst = "def wrap_one(n):\n    return []\n"
        c_lst = synthesize_site_general_candidates(s_lst, [2], max_candidates=16)
        self.assertTrue(any("return [n]" in c["patched_source"] for c in c_lst))

    def test_04_router_solves_hybrid_hdc_memory_and_caches_index(self) -> None:
        r = Core.build_capability_router()
        turns = [
            {"dia_id": "D1:1", "session": "session_1", "timestamp": "1:56 pm on 8 May, 2023", "speaker": "Caroline", "text": "I went to a LGBTQ support group yesterday and it was super inspiring."},
            {"dia_id": "D1:2", "session": "session_1", "timestamp": "1:56 pm on 8 May, 2023", "speaker": "Melanie", "text": "That sounds wonderful! I painted a sunrise over the lake last week."},
            {"dia_id": "D2:1", "session": "session_2", "timestamp": "4:10 pm on 15 May, 2023", "speaker": "Caroline", "text": "I want to pursue a career in counseling to help with mental health."},
        ]
        res1 = r.solve({"domain": "memory", "turns": turns, "question": "When did Caroline go to the LGBTQ support group?", "top_k": 3})
        self.assertEqual(res1["engines_tried"], ["mem.hybrid_hdc_qa"])
        self.assertEqual(res1["weights"], 0)
        self.assertIn("D1:1", res1["answer"]["dia_ids"])
        self.assertIn("7", str(res1["answer"]["answer"]))  # 8 May - 1 day = 7 May 2023!
        cache_len = len(r._hybrid_mem_cache)
        self.assertEqual(cache_len, 1)

        # Second query reuses cached index!
        res2 = r.solve({"domain": "memory", "turns": turns, "question": "What career does Caroline want to pursue?", "top_k": 3})
        self.assertEqual(len(r._hybrid_mem_cache), 1)
        self.assertIn("D2:1", res2["answer"]["dia_ids"])

    def test_05_memory_fast_bm25_only_routes_to_verbatim_dialogue(self) -> None:
        r = Core.build_capability_router()
        turns = [
            {"dia_id": "D1:1", "speaker": "Alice", "timestamp": "2024-01-01", "text": "We moved our server to Frankfurt."},
            {"dia_id": "D1:2", "speaker": "Bob", "timestamp": "2024-01-02", "text": "Latency dropped to 12ms."},
        ]
        res = r.solve({"turns": turns, "question": "Where did Alice move the server?", "fast_bm25_only": True, "top_k": 2})
        self.assertEqual(res["engines_tried"], ["mem.verbatim_dialogue"])
        self.assertEqual(res["answer"]["hits"][0]["dia_id"], "D1:1")

    def test_06_swe_cegis_semantic_reverse_tomography_arise_zero_dead_dispatch(self) -> None:
        r = Core.build_capability_router()
        res = r.solve(
            {
                "domain": "swe",
                "source": "def compute(a, b):\n    total = a + b\n    return total\n",
                "target_lines": [2],
                "failing_output": "AssertionError: assert 3 == 999",
                "demand": {"actual": 3, "expected": 999, "frames": []},
                "test_fn": lambda _s: False,
                "max_site_candidates": 4,
                "max_cegis_candidates": 8,
            },
            time_budget_s=8.0,
        )
        traced = {t["engine"] for t in res["thinking_trace"]}
        for eid in res["engines_tried"]:
            self.assertIn(eid, traced, f"Dead fall-through for {eid}")
        for expected in ("swe.cegis_semantic", "swe.zero_line_arise_localize", "swe.reverse_tomography"):
            self.assertIn(expected, traced, f"Missing trace for {expected}")

    def test_07_router_repairs_popcnt_and_string_concat_live(self) -> None:
        r = Core.build_capability_router()
        # Non-commutative string concat swap
        src_cat = "def to_rev(chars):\n    out = ''\n    for ch in chars:\n        out = out + ch\n    return out\n"
        rc = r.solve({
            "source": src_cat,
            "test_cases": ["assert to_rev('abc') == 'cba'", "assert to_rev('12') == '21'"],
        })
        self.assertTrue(rc["solved"], rc["thinking_trace"])

        # Bitwise AugAssign repair without getting stuck on loop-preserving mutations
        src_bit = "def popcnt(n):\n    c = 0\n    while n:\n        n ^= n - 1\n        c += 1\n    return c\n"
        def _safe_bit(cand: str) -> bool:
            if "n ^= n - 1" in cand:
                return False
            ns: dict = {}
            exec(compile(cand, "<bit>", "exec"), ns)
            return ns["popcnt"](127) == 7 and ns["popcnt"](128) == 1 and ns["popcnt"](0) == 0
        rb = r.solve({"source": src_bit, "test_fn": _safe_bit}, time_budget_s=4.0)
        self.assertTrue(rb["solved"], rb["thinking_trace"])
        self.assertEqual(rb["winning_engine"], "swe.site_general_ast")

    def test_08_math_gcd_lcm_hle_cas_and_open_abstain(self) -> None:
        r = Core.build_capability_router()
        rg = r.solve({"math": "What is gcd(84, 36)?"})
        self.assertTrue(rg["solved"])
        self.assertEqual(rg["answer"], 12)

        rl = r.solve({"instruction": "Compute lcm(12, 18)"})
        self.assertTrue(rl["solved"])
        self.assertEqual(rl["answer"], 36)

        ro = r.solve({"math": "Prove the Birch and Swinnerton-Dyer conjecture."})
        self.assertFalse(ro["solved"])
        self.assertEqual(ro["status"], "ABSTAINED")
        self.assertIn("math.hle_exact_cas", ro["engines_tried"])
        self.assertEqual({t["engine"] for t in ro["thinking_trace"]}, set(ro["engines_tried"]))

    def test_09_nl_syllogism_barbara_celarent_darii_questions_and_abstain(self) -> None:
        r = Core.build_capability_router()
        ctx = "Every bird is an animal. Every sparrow is a bird. No reptile is a mammal. Every snake is a reptile. Socrates is a sparrow."
        # Barbara (declarative + plural + question!)
        for q in ("Every sparrow is an animal.", "All sparrows are animals.", "Is every sparrow an animal?", "Are all sparrows animals?"):
            res = r.solve({"context": ctx, "question": q})
            self.assertTrue(res["solved"], q)
            self.assertIs(res["answer"], True, q)
        # Celarent (negative universal)
        r_neg = r.solve({"context": ctx, "question": "Every snake is a mammal."})
        self.assertTrue(r_neg["solved"])
        self.assertIs(r_neg["answer"], False)
        # Darii / individual transitive
        r_ind = r.solve({"context": ctx, "question": "Is Socrates an animal?"})
        self.assertTrue(r_ind["solved"])
        self.assertIs(r_ind["answer"], True)
        # Strictly abstains on unproved claims!
        r_unk = r.solve({"context": ctx, "question": "Is every sparrow blue?"})
        self.assertFalse(r_unk["solved"])
        self.assertEqual(r_unk["status"], "ABSTAINED")

    def test_10_ui_osworld_zero_model_dispatch(self) -> None:
        r = Core.build_capability_router()
        res = r.solve({"a11y_tree": [{"role": "push-button", "name": "Save", "bbox": [10, 20, 80, 40]}]})
        self.assertEqual(res["engines_tried"], ["ui.osworld_zero_model"])
        self.assertEqual({t["engine"] for t in res["thinking_trace"]}, {"ui.osworld_zero_model"})

    def test_11_meta_federation_dispatch_concept_lookup(self) -> None:
        r = Core.build_capability_router()
        res = r.solve({"concept_query": "bitemporal memory egraph repair", "top_k": 5})
        self.assertEqual(res["engines_tried"], ["meta.federation_dispatch"])
        self.assertEqual({t["engine"] for t in res["thinking_trace"]}, {"meta.federation_dispatch"})

    def test_12_invariants_zero_regex_and_2335_runtime_files(self) -> None:
        self.assertEqual(len(glob.glob("canonical/runtime/*.py")), 2335)
        tree = ast.parse(Path("canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py").read_text(encoding="utf-8"))
        re_imps = [
            n for n in ast.walk(tree)
            if (isinstance(n, ast.Import) and any(a.name == "re" for a in n.names))
            or (isinstance(n, ast.ImportFrom) and n.module == "re")
        ]
        self.assertEqual(re_imps, [])


if __name__ == "__main__":
    unittest.main()
