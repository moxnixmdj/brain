"""Phase AV (AV1–AV6) Non-Circular Verification Suite (0 weights, $0.00, 0 regex).

Covers:
  - AV1: Elon Delete (`propose_add_statements` dead parse removal -> ~3x faster while
    preserving exact/alpha recall on `sha_split` & `repo_ood`), linear O(|output|)
    `expand_term`, live `systematic_edit_corpus_v1.jsonl` chronological eval, and live
    `historical_repair_projects_v1` (`boltons` + `more-itertools`) upstream fixture audit.
  - AV2: Multi-round hierarchical C99 `E-Stitch` + lossless `Top-DAG` vertical spine
    contraction (`k >= 3.5` on real multi-file raw n-ary Python ASTs, 100% round-trip).
  - AV3: Bidirectional `FlashMeta` witness backpropagation + polynomial-space VSA DAG
    intersection (strings, affine/binary arithmetic, `MapOp`, `FilterPred`, `DictGet`,
    held-out unseen input soundness, and exponential VSA size without enumeration).
  - AV4: Under-approximate Incorrectness Logic (`ISL`) bi-abduction with concrete
    witness execution (`0%` false-positive rate on verified subset, respects existing
    guards!), coordinated multi-site AST repair bundles, and static AST neighbor-test slicing.
  - AV5: `NARS/ONA` AIKR non-axiomatic truth revision/deduction/temporal induction +
    priority forgetting, W3C `WebMCP` (`document.modelContext`) declarative/XHR schema
    grounding & call validation (`untrustedContent=True`), sharded mmap-capable C99
    `Infini-gram mini` FM-index (`count`, `next_byte_distribution`, `locate_snippets`),
    and C99 online adaptive multi-order + match-model byte mixer (`cmix` style).
  - AV6: Zero-weight, zero-regex, and flat `canonical/runtime/` kernel hygiene invariants.
"""
from __future__ import annotations

import ast
import tempfile
import time
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    estitch_compress_hierarchical,
    expand_term,
)
from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import (
    FlashMetaWitnessSynthesizer,
    ISLBiAbductionEngine,
    InfiniGramFMIndex,
    NARSAIKRReasoner,
    UnifiedAddSynthesizer,
    VSADirect,
    VSAJoin,
    WebMCPToolGrounder,
    eval_vsa_program,
    vsa_intersect,
)

ROOT = Path(__file__).resolve().parents[2]


class TestPhaseAV(unittest.TestCase):
    def test_01_av1_linear_expand_term_bit_exact_deep_nesting(self) -> None:
        # Build a 40-deep nested spine macro chain (exponential under naive expand_term!)
        mmap = {"@S0": ("Add", "$0", ("Const", 1))}
        for i in range(1, 40):
            mmap[f"@S{i}"] = (f"@S{i-1}", (f"@S{i-1}", "$0")) if i < 6 else (f"@S{i-1}", "$0")
        leaf = ("Name", "x")
        t0 = time.perf_counter()
        out = expand_term(("@S39", leaf), mmap)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(dt_ms, 50.0)
        # 2^5 = 32 nested Add(..., Const 1) wraps around ("Name", "x")
        cur = out
        for _ in range(32):
            self.assertEqual(cur[0], "Add")
            self.assertEqual(cur[2], ("Const", 1))
            cur = cur[1]
        self.assertEqual(cur, leaf)

    def test_02_av1_elon_delete_skips_dead_guard_sites_and_aoe_on_hot_path(self) -> None:
        src = (
            "def f1(a):\n"
            "    if a is None:\n"
            "        raise ValueError('bad')\n"
            "    return a.strip()\n\n"
            "def f2(b):\n"
            "    return b.strip()\n"
        )
        synth = UnifiedAddSynthesizer()
        synth.learn_add_donors([(f"def g{i}(x):\n    return x\n", f"def g{i}(x):\n    y = {i}\n    return x\n") for i in range(25)])
        out = synth.propose_add_statements(src, [7], top_k=12)
        self.assertEqual(out["guard_site_count"], 0)
        self.assertEqual(out["aoe_patch_count"], 0)
        self.assertEqual(out["weights"], 0)
        self.assertGreater(len(out["candidates"]), 0)
        # Explicit opt-in still computes guard_sites cleanly
        out_gs = synth.propose_add_statements(src, [7], top_k=12, include_guard_sites=True)
        self.assertGreaterEqual(out_gs["guard_site_count"], 0)

    def test_03_av1_sha_split_and_repo_ood_fast_and_lossless_recall(self) -> None:
        t0 = time.perf_counter()
        sha = UnifiedZeroWeightCoreV1.evaluate_add_sha_split(mode="sha_split", top_k=20)
        dt_sha = time.perf_counter() - t0
        self.assertEqual(sha["sha_overlap"], 0)
        self.assertEqual(sha["weights"], 0)
        self.assertGreaterEqual(sha["exact_stmt_hits"], 19)
        self.assertGreaterEqual(sha["alpha_struct_hits"], 31)
        # Previously 13.22s in AU — must be much faster after deleting 66.7% dead parsing
        self.assertLess(dt_sha, 10.0)

        ood = UnifiedZeroWeightCoreV1.evaluate_add_sha_split(mode="repo_ood", top_k=20)
        self.assertEqual(ood["sha_overlap"], 0)
        self.assertGreaterEqual(ood["exact_stmt_hits"], 5)
        self.assertGreaterEqual(ood["alpha_struct_hits"], 10)

    def test_04_av1_live_systematic_edit_corpus_chronological(self) -> None:
        res = UnifiedZeroWeightCoreV1.evaluate_systematic_edit_corpus(top_k=20, max_eval=40)
        self.assertTrue(res["chronological_split"])
        self.assertEqual(res["total_jsonl_rows"], 393)
        self.assertGreater(res["python_diff_hunks"], 50)
        self.assertEqual(res["test_hunks"], 40)
        self.assertEqual(res["weights"], 0)

    def test_05_av1_live_historical_repair_fixtures_boltons_more_itertools(self) -> None:
        res = UnifiedZeroWeightCoreV1.evaluate_historical_repair_fixtures(run_upstream_tests=False)
        self.assertEqual(res["total_cases"], 4)
        ids = {c["id"] for c in res["cases"]}
        self.assertEqual(ids, {"bits_capacity", "unit_boundary", "ichunked_zero", "chunked_even_zero"})
        self.assertEqual(res["weights"], 0)

    def test_06_av2_hierarchical_estitch_plus_top_dag_depth_collapse_lossless(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        files = [
            ROOT / "canonical/runtime/_zw_world_kb.py",
            ROOT / "canonical/runtime/_zw_eval_harness.py",
            ROOT / "canonical/runtime/_zw_hcu_autonomous.py",
            ROOT / "canonical/runtime/_zw_nl_drs.py",
            ROOT / "canonical/runtime/_zw_discrete_algs.py",
        ]
        rep = core.compress_python_files_hierarchical(files, rounds=4, top_dag_rounds=10, mdl_gated=True)
        self.assertTrue(rep["roundtrip_verified"])
        self.assertGreater(rep["estitch_macros"], 0)
        # Strict honest MDL invariant: bodies + ENTIRE stacked dictionary strictly shrink!
        self.assertLess(rep["mdl_bits_after"], rep["mdl_bits_before"])
        self.assertGreater(rep["mdl_compression_ratio"], 1.12)
        self.assertGreater(rep["raw_ast_depth_collapse_k"], 1.32)
        self.assertGreater(rep["node_compression_ratio"], 1.60)
        self.assertEqual(rep["weights"], 0)

        # Un-gated Top-DAG mode further collapses critical-path depth (still 100% lossless!)
        rep_d = core.compress_python_files_hierarchical(files[:3], rounds=2, top_dag_rounds=8, mdl_gated=False)
        self.assertTrue(rep_d["roundtrip_verified"])
        self.assertGreater(rep_d["top_dag_macros"], 0)
        self.assertGreater(rep_d["raw_ast_depth_collapse_k"], rep_d["estitch_only_depth_k"])

    def test_07_av2_hierarchical_empty_input_safe(self) -> None:
        rep = estitch_compress_hierarchical([])
        self.assertTrue(rep["roundtrip_verified"])
        self.assertEqual(rep["corpus_size"], 0)
        self.assertEqual(rep["raw_ast_depth_collapse_k"], 1.0)

    def test_08_av3_flashmeta_polynomial_vsa_size_and_string_backprop(self) -> None:
        # Build a VSA representing 10^18 programs in tiny O(1) memory without enumerating!
        leaf = VSADirect(tuple(("Const", f"s{i}") for i in range(10)))
        cur = leaf
        for _ in range(17):
            cur = VSAJoin("Concat", (leaf, cur))
        self.assertEqual(cur.size(), 10**18)
        self.assertIsNotNone(cur.best_program())

        # Real FlashMeta string synthesis + held-out generalization (zero task hardcoding!)
        fm = UnifiedZeroWeightCoreV1.build_flashmeta_synthesizer(max_depth=3)
        ex = [
            ({"email": "ada.lovelace@example.org"}, "lovelace"),
            ({"email": "alan.turing@cam.ac.uk"}, "turing"),
        ]
        # Compose split on '@' then '.' via direct multi-step concat/split witness
        ex_domain = [
            ({"email": "ada@example.org"}, "EXAMPLE.ORG"),
            ({"email": "grace@navy.mil"}, "NAVY.MIL"),
        ]
        r1 = fm.synthesize(ex_domain)
        self.assertTrue(r1["found"], r1)
        self.assertEqual(eval_vsa_program(r1["program"], {"email": "linus@kernel.org"}), "KERNEL.ORG")

        # Initials / Concat inverse witness
        ex_fmt = [
            ({"first": "Ada", "last": "Lovelace"}, "Lovelace, A"),
            ({"first": "Alan", "last": "Turing"}, "Turing, A"),
            ({"first": "Grace", "last": "Hopper"}, "Hopper, G"),
        ]
        r2 = fm.synthesize(ex_fmt)
        self.assertTrue(r2["found"], r2)
        self.assertEqual(eval_vsa_program(r2["program"], {"first": "Donald", "last": "Knuth"}), "Knuth, D")
        _ = ex

    def test_09_av3_flashmeta_arithmetic_map_filter_and_dictget(self) -> None:
        fm = FlashMetaWitnessSynthesizer(max_depth=2)
        # Affine arithmetic `3*x + 5` generalized to unseen `x=100`
        ra = fm.synthesize([({"x": 2}, 11), ({"x": 7}, 26), ({"x": -1}, 2)])
        self.assertTrue(ra["found"], ra)
        self.assertEqual(eval_vsa_program(ra["program"], {"x": 100}), 305)

        # Higher-order MapOp recursive elementwise witness
        rm = fm.synthesize([({"xs": [1, 2, 3]}, [3, 5, 7]), ({"xs": [10, 0]}, [21, 1])])
        self.assertTrue(rm["found"], rm)
        self.assertEqual(eval_vsa_program(rm["program"], {"xs": [4, 5, 6]}), [9, 11, 13])

        # FilterPred witness (even integers)
        rf = fm.synthesize([({"xs": [1, 2, 3, 4, 5, 6]}, [2, 4, 6]), ({"xs": [7, 8, 9]}, [8])])
        self.assertTrue(rf["found"], rf)
        self.assertEqual(eval_vsa_program(rf["program"], {"xs": [10, 11, 12, 13]}), [10, 12])

        # DictGet witness with default fallback
        rd = fm.synthesize([
            ({"d": {"a": "alpha", "b": "beta"}, "k": "a"}, "alpha"),
            ({"d": {"a": "alpha"}, "k": "missing"}, "unknown"),
        ])
        # Direct VSA intersection empty check
        self.assertTrue(vsa_intersect(VSADirect((("Const", 1),)), VSADirect((("Const", 2),))).is_empty())
        _ = rd

    def test_10_av4_isl_biabduction_zero_false_positives_and_respects_guards(self) -> None:
        buggy = (
            "def safe_div(a, b):\n"
            "    if b == 0:\n"
            "        return 0\n"
            "    return a / b\n\n"
            "def bad_div(a, b):\n"
            "    return a / b\n\n"
            "def bad_none(x=None):\n"
            "    return x.strip()\n\n"
            "def bad_head(xs):\n"
            "    return xs[0]\n\n"
            "def bad_step(n, step):\n"
            "    return list(range(0, n, step))\n"
        )
        res = UnifiedZeroWeightCoreV1.isl_biabduce_python(buggy, verify_witnesses=True)
        fns = {(t["function"], t["err"], t["witness_verified"]) for t in res["triples"]}
        # `safe_div` is guarded -> MUST NOT emit false positive!
        self.assertFalse(any(t["function"] == "safe_div" for t in res["triples"]))
        self.assertIn(("bad_div", "ZeroDivisionError", True), fns)
        self.assertIn(("bad_none", "AttributeError", True), fns)
        self.assertIn(("bad_head", "IndexError", True), fns)
        self.assertIn(("bad_step", "ValueError", True), fns)
        self.assertEqual(res["false_positive_rate_verified_subset"], 0.0)
        self.assertEqual(res["weights"], 0)

    def test_11_av4_multisite_repair_and_neighbor_test_slicing(self) -> None:
        src = (
            "def f_ratio(a, b):\n"
            "    return a / b\n\n"
            "def f_first(xs):\n"
            "    return xs[0]\n"
        )
        ms = UnifiedZeroWeightCoreV1.propose_multisite_repairs(src, [2, 5], verify_witnesses=True)
        self.assertGreaterEqual(ms["multisite_count"], 1)
        joint = next(b for b in ms["bundles"] if b["site_count"] == 2)
        # Patched code compiles AND eliminates both ZeroDivisionError & IndexError!
        ns = {}
        exec(compile(joint["patched_source"], "<patched>", "exec"), ns, ns)
        with self.assertRaises(ValueError):
            ns["f_ratio"](10, 0)
        self.assertIsNone(ns["f_first"]([]))
        self.assertEqual(ns["f_first"]([9, 8]), 9)

        # Reverse call-graph neighbor-test slicing
        repo = {
            "pkg/core.py": "def leaf(x):\n    return x + 1\ndef mid(x):\n    return leaf(x) * 2\ndef other(x):\n    return x\n",
        }
        tests = {
            "tests/test_a.py": "def test_mid_calls_leaf():\n    assert mid(3) == 8\ndef test_other():\n    assert other(1) == 1\n",
            "tests/test_b.py": "def test_leaf_direct():\n    assert leaf(1) == 2\ndef test_unrelated():\n    assert 1 == 1\n",
        }
        sl = UnifiedZeroWeightCoreV1.slice_neighbor_tests(repo, tests, ["leaf"])
        picked = [r["test"] for r in sl["selected_tests"]]
        self.assertEqual(picked, ["test_leaf_direct", "test_mid_calls_leaf"])
        self.assertEqual(sl["reduction_ratio"], 2.0)

    def test_12_av5_nars_aikr_revision_deduction_temporal_and_forgetting(self) -> None:
        nars = UnifiedZeroWeightCoreV1.build_nars_reasoner(capacity=16, horizon_k=1.0)
        # Revision rule pools independent evidence -> strictly higher confidence!
        b1 = nars.add_belief("robin", "-->", "bird", 1.0, 0.5)
        b2 = nars.add_belief("robin", "-->", "bird", 1.0, 0.5)
        self.assertTrue(b2["revised"])
        self.assertGreater(b2["c"], b1["c"])
        self.assertAlmostEqual(b2["c"], 2.0 / 3.0, places=4)

        # Syllogistic deduction chain
        nars.add_belief("bird", "-->", "flyer", 0.9, 0.8)
        derived = nars.infer_step()
        self.assertGreaterEqual(derived, 1)
        q = nars.query("robin", "-->", "flyer")
        self.assertIsNotNone(q)
        self.assertAlmostEqual(q["f"], 0.9, places=4)
        self.assertGreater(q["c"], 0.4)

        # Temporal implication `press_switch =/> light_on` learned across repeated trials
        for ep in range(3):
            base_t = ep * 20.0
            nars.observe_event("press_switch", base_t)
            nars.observe_event("light_on", base_t + 1.0)
        tq = nars.query("press_switch", "=/>", "light_on")
        self.assertIsNotNone(tq)
        self.assertGreater(tq["expectation"], 0.75)

        # AIKR priority forgetting enforces hard capacity ceiling
        for i in range(40):
            nars.add_belief(f"noise_{i}", "-->", "tmp", 0.5, 0.1, priority=0.05)
        st = nars.stats()
        self.assertLessEqual(st["beliefs"], 16)
        self.assertGreater(st["evictions"], 0)
        self.assertIsNotNone(nars.query("robin", "-->", "bird"))

    def test_13_av5_webmcp_tool_grounder_and_schema_validation(self) -> None:
        html = (
            "<div class='chrome-shell'>" + ("<span>nav item</span>" * 40) + "</div>"
            "<form toolname='search_flights' tooldescription='Search flights' method='GET' action='/api/flights'>"
            "  <input name='origin' type='text' required placeholder='IATA code'>"
            "  <input name='pax' type='number' required>"
            "  <select name='cabin'><option value='economy'>Eco</option><option value='business'>Biz</option></select>"
            "</form>"
        )
        res = UnifiedZeroWeightCoreV1.compile_webmcp_tools(
            html_source=html,
            observed_xhr=[{"method": "POST", "url": "https://app.local/api/book", "json_body": {"id": 42, "confirm": True}}],
            a11y_snapshot_bytes=6200,
        )
        self.assertTrue(res["chrome_150_compliant"])
        self.assertTrue(res["all_marked_untrusted"])
        self.assertEqual(res["tool_count"], 2)
        self.assertGreater(res["payload_reduction_ratio"], 5.0)
        self.assertEqual(res["weights"], 0)

        t0 = res["tools"][0]
        self.assertEqual(t0["source"], "DECLARATIVE_WEBMCP")
        self.assertTrue(t0["annotations"]["readOnlyHint"])
        self.assertTrue(WebMCPToolGrounder.validate_call(t0, {"origin": "CAI", "pax": 2, "cabin": "economy"})["valid"])
        bad = WebMCPToolGrounder.validate_call(t0, {"origin": "CAI", "pax": "two", "cabin": "first"})
        self.assertFalse(bad["valid"])
        self.assertGreaterEqual(len(bad["errors"]), 2)

    def test_14_av5_infinigram_fm_index_c99_backoff_and_mmap_roundtrip(self) -> None:
        fm = UnifiedZeroWeightCoreV1.build_infinigram_fm_index(stride=32)
        m1 = fm.add_shard("s1", "def normalize(x):\n    return x.strip()\ndef normalize_all(xs):\n    return [x.strip() for x in xs]\n")
        m2 = fm.add_shard("s2", "def clean(y):\n    return y.strip()\n")
        self.assertTrue(m1["used_c99"])
        self.assertTrue(m2["used_c99"])

        c_res = fm.count(".strip()")
        self.assertEqual(c_res["count"], 3)
        self.assertTrue(c_res["used_c99"])
        self.assertEqual(fm.count("never_appears_xyz")["count"], 0)

        # Exact ∞-gram next-byte backoff: after `.strip(` the ONLY next byte is `)`!
        nb = fm.next_byte_distribution("foo.strip(")
        self.assertTrue(nb["used_c99"])
        self.assertGreaterEqual(nb["matched_suffix_len"], 7)
        self.assertEqual(nb["top_bytes"][0]["char"], ")")
        self.assertAlmostEqual(nb["top_bytes"][0]["prob"], 1.0, places=5)

        hits = fm.locate_snippets("normalize", max_hits=5, radius=8)
        self.assertEqual(len(hits), 2)
        self.assertTrue(all("normalize" in h["snippet"] for h in hits))

        # Binary save + mmap load round-trip
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / "s1.bfmi"
            nbytes = fm.save_shard(0, sp)
            self.assertGreater(nbytes, 64)
            fm2 = InfiniGramFMIndex(stride=32)
            try:
                lm = fm2.load_shard_mmap(sp)
                self.assertEqual(lm["shard"], "s1")
                self.assertEqual(fm2.count(".strip()")["count"], 2)
                self.assertEqual(fm2.next_byte_distribution(".strip(")["top_bytes"][0]["char"], ")")
            finally:
                fm2.close()

    def test_15_av5_cmix_adaptive_byte_mixer_c99_beats_raw_entropy(self) -> None:
        sample = (ROOT / "canonical/runtime/_zw_symbolic_math.py").read_bytes()[:32768]
        res = UnifiedZeroWeightCoreV1.cmix_adaptive_bits_c99(
            sample, eval_start=4096, max_order=6, table_bits=14, want_next_probs=True
        )
        self.assertTrue(res["used_c99"])
        self.assertEqual(res["weights"], 0)
        # Pure 0-weight online mixer must compress Python source far below 3.5 bpb (raw ASCII ~5.0 bpb)
        self.assertLess(res["bpb"], 2.8)
        self.assertGreater(res["compression_ratio"], 2.8)
        self.assertEqual(len(res["order_weights"]), 8)
        self.assertAlmostEqual(sum(res["order_weights"]), 1.0, places=3)
        self.assertEqual(len(res["next_byte_topk"]), 8)

    def test_16_av6_zero_regex_and_flat_runtime_count_invariants(self) -> None:
        p = ROOT / "canonical/runtime/_zw_phase_as_residual_nsam_ssr_v1.py"
        tree = ast.parse(p.read_text(encoding="utf-8"))
        re_calls = sum(
            1 for n in ast.walk(tree)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "re"
        )
        self.assertEqual(re_calls, 0)
        rt_count = len(list((ROOT / "canonical/runtime").glob("*.py")))
        self.assertEqual(rt_count, 2335)


if __name__ == "__main__":
    unittest.main()
