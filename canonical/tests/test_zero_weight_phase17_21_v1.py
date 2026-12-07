"""Phases 17-21 verification, anti-template AST hygiene & true organ-ablation suite (0 weights)."""
from __future__ import annotations

import ast
import collections
import inspect
import json
import pathlib
import random
import shutil
import sys
import tempfile
import time
import unittest

import canonical.runtime.unified_zero_weight_core_p56_v1 as core_mod
from canonical.runtime import zero_weight_engines_v2 as eng

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _bfs_dfa_equivalence(
    target_alpha: tuple[str, ...],
    target_init: int,
    target_acc: set[int],
    target_trans: dict[tuple[int, str], int],
    hyp: eng.LearnedDFA,
) -> tuple[str, ...] | None:
    """Exact product-automaton BFS equivalence oracle (returns shortest counterexample or None)."""
    q: collections.deque[tuple[int, int, tuple[str, ...]]] = collections.deque(
        [(target_init, hyp.initial, ())]
    )
    seen = {(target_init, hyp.initial)}
    while q:
        ts, hs, word = q.popleft()
        if (ts in target_acc) != (hs in hyp.accepting):
            return word
        for sym in target_alpha:
            nt = target_trans[(ts, sym)]
            nh = hyp.transitions[(hs, sym)]
            if (nt, nh) not in seen:
                seen.add((nt, nh))
                q.append((nt, nh, word + (sym,)))
    return None


class TestPhase17To21ZeroWeight(unittest.TestCase):
    def setUp(self) -> None:
        self.core = core_mod.UnifiedZeroWeightCoreV1()

    def test_01_anti_template_ast_hygiene(self) -> None:
        """Ensure compositional synthesizers contain zero task-name string dispatch."""
        forbidden = {
            "Trie", "MinStack", "StatQueue", "TinyLRU", "HitCounter",
            "double_leaves", "slash_paths", "bucketBy", "tallyBy", "splitBy",
        }
        for fn in (
            eng.synthesize_recursive_catamorphism,
            eng.synthesize_stateful_class,
            eng.synthesize_js_higher_order,
        ):
            src = inspect.getsource(fn)
            tree = ast.parse(src)
            literals = {
                n.value for n in ast.walk(tree)
                if isinstance(n, ast.Constant) and isinstance(n.value, str)
            }
            self.assertEqual(literals & forbidden, set(), f"Task literal leak in {fn.__name__}")

    def test_02_compositional_catamorphism_and_version_space_ambiguity(self) -> None:
        # Unseen affine leaf transform `3 * v + 1` inferred algebraically from nested dict I/O!
        r_aff = self.core.synthesize_from_prose_spec(
            "aff_map({'a': 2, 'b': {'c': 5}}) == {'a': 7, 'b': {'c': 16}}"
        )
        self.assertIsNotNone(r_aff)
        ns: dict = {}
        exec(r_aff["code"], ns)
        self.assertEqual(ns["aff_map"]({"x": {"y": 10}, "z": 0}), {"x": {"y": 31}, "z": 1})

        # Unseen recursive None-pruning filter
        r_flt = self.core.synthesize_from_prose_spec(
            "prune_nones({'a': 1, 'b': None, 'c': {'d': None, 'e': 2}}) == {'a': 1, 'c': {'e': 2}}"
        )
        self.assertIsNotNone(r_flt)
        exec(r_flt["code"], ns)
        self.assertEqual(ns["prune_nones"]({"k": {"m": None}, "n": 9}), {"n": 9})

        # Unseen path-unfolding inverse (`'a.b': 1 -> {'a': {'b': 1}}`)
        r_unf = self.core.synthesize_from_prose_spec(
            "nest_keys({'db.host': 'localhost', 'db.port': 5432}) == {'db': {'host': 'localhost', 'port': 5432}}"
        )
        self.assertIsNotNone(r_unf)
        exec(r_unf["code"], ns)
        self.assertEqual(ns["nest_keys"]({"a.b.c": 3}), {"a": {"b": {"c": 3}}})

        # 2-arg Python sequence synthesis (chunk & dot)
        r_chk = self.core.synthesize_from_prose_spec(
            "slice_groups([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]"
        )
        self.assertIsNotNone(r_chk)
        exec(r_chk["code"], ns)
        self.assertEqual(ns["slice_groups"]([10, 20, 30, 40], 3), [[10, 20, 30], [40]])

        # V4 Version-space ambiguity: 1 example where dict_depth == dict_leaf_sum == 2!
        r_amb = self.core.synthesize_from_prose_spec("tree_depth({'a': {'b': 2}}) == 2")
        self.assertIsNotNone(r_amb)
        self.assertTrue(r_amb["ambiguous"])
        self.assertGreaterEqual(r_amb["version_space_size"], 2)
        self.assertEqual(r_amb["scheme"], "dict_depth")
        probe = r_amb.get("differentiating_probe")
        self.assertIsNotNone(probe)
        self.assertNotEqual(probe["cand_0"], probe["cand_1"])

    def test_03_compositional_stateful_adt_trie_dsu_and_unseen_method_names(self) -> None:
        # F1: Prefix tree (Trie) with quoted strings & camelCase or snake_case
        r_trie = self.core.synthesize_from_prose_spec(
            "class LexTree: t.insert('apple'); t.search('apple') == True; "
            "t.search('app') == False; t.starts_with('app') == True; t.insert('app'); t.search('app') == True"
        )
        self.assertIsNotNone(r_trie)
        self.assertEqual(r_trie["discipline"], "prefix_tree")
        ns: dict = {}
        exec(r_trie["code"], ns)
        obj = ns["LexTree"]()
        obj.insert("delta")
        self.assertTrue(obj.starts_with("del"))
        self.assertFalse(obj.search("del"))
        self.assertTrue(obj.search("delta"))

        # Unseen Disjoint-Set (Union-Find)
        r_dsu = self.core.synthesize_from_prose_spec(
            "class Components: d.union(1, 2); d.union(2, 3); d.connected(1, 3) == True; d.connected(1, 4) == False"
        )
        self.assertIsNotNone(r_dsu)
        self.assertEqual(r_dsu["discipline"], "disjoint_set")

        # Unseen OrderedSet with kth selection
        r_os = self.core.synthesize_from_prose_spec(
            "class RankBag: b.add(9); b.add(3); b.add(6); b.kth(1) == 6; b.contains(3) == True"
        )
        self.assertIsNotNone(r_os)
        self.assertEqual(r_os["discipline"], "ordered_set")

        # Arity-directed permutation role binding on COMPLETELY UNSEEN method names!
        r_obf = self.core.synthesize_from_prose_spec(
            "class MysteryBox: m.zor('cat'); m.qux('ca') == True; m.vex('ca') == False; m.vex('cat') == True"
        )
        self.assertIsNotNone(r_obf)
        self.assertTrue(r_obf.get("inferred_unseen_names"))
        exec(r_obf["code"], ns)
        mb = ns["MysteryBox"]()
        mb.zor("hello")
        self.assertTrue(mb.qux("hel"))
        self.assertFalse(mb.vex("hel"))
        self.assertTrue(mb.vex("hello"))

    def test_04_batched_js_compositional_synthesizer_speed_and_coverage(self) -> None:
        if not shutil.which("node"):
            self.skipTest("node binary unavailable")
        t0 = time.perf_counter()
        cases = [
            ("pack", ["JSON.stringify(pack([1,2,3,4,5], 2)) === JSON.stringify([[1,2],[3,4],[5]])"]),
            ("slide", ["JSON.stringify(slide([1,2,3,4], 3)) === JSON.stringify([[1,2,3],[2,3,4]])"]),
            ("pairUp", ["JSON.stringify(pairUp([1,2], ['a','b'])) === JSON.stringify([[1,'a'],[2,'b']])"]),
            ("dropKeys", ["JSON.stringify(dropKeys({a:1,b:2,c:3}, ['b'])) === JSON.stringify({a:1,c:3})"]),
            ("flipMat", ["JSON.stringify(flipMat([[1,2],[3,4]])) === JSON.stringify([[1,3],[2,4]])"]),
            ("bestOf", ["bestOf(['a','hello','hi'], s => s.length) === 'hello'"]),
        ]
        for fname, asserts in cases:
            res = eng.synthesize_js_higher_order(fname, asserts)
            self.assertIsNotNone(res, f"JS failed on {fname}")
        self.assertLess(time.perf_counter() - t0, 2.5)

    def test_05_cross_file_symbol_rename_ablation_and_negation_flip(self) -> None:
        # F10: 2-file rename (both caller update & mandatory OFF/ON ablation)
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td)
            (p / "api.py").write_text("def fetch_user(uid):\n    return {'id': uid, 'ok': True}\n")
            (p / "service.py").write_text("from api import get_user\ndef check(uid):\n    return get_user(uid)['ok']\n")
            (p / "test_svc.py").write_text("from service import check\nassert check(42) is True\n")
            cmd = [sys.executable, "-B", "test_svc.py"]

            off = self.core.repair_repository_unified(p, "Fix broken call", test_command=cmd, use_symbol_resolver=False)
            self.assertFalse(off["repaired"])
            on = self.core.repair_repository_unified(p, "Fix broken call", test_command=cmd, use_symbol_resolver=True)
            self.assertTrue(on["repaired"])
            self.assertIn("service.py", on["patched_files"])
            self.assertNotIn("test_svc.py", on["patched_files"])

        # V11: UnaryOp(Not) flip with target_line=None inside multi-line function
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td)
            (p / "gate.py").write_text(
                "def allow(user_active, role):\n"
                "    role = role.strip()\n"
                "    if not user_active:\n"
                "        return role == 'admin'\n"
                "    return False\n"
            )
            (p / "test_gate.py").write_text(
                "from gate import allow\n"
                "assert allow(True, 'admin') is True\n"
                "assert allow(False, 'admin') is False\n"
            )
            rep = self.core.repair_repository_unified(
                p, "Fix `allow`", test_command=[sys.executable, "-B", "test_gate.py"]
            )
            self.assertTrue(rep["repaired"])
            self.assertIn("drop_not", str(rep["operator"]))

    def test_06_dormant_swe_kernel_organs_real_ablations(self) -> None:
        # 1. `cow_angelic_zygote_v1.extract_inline_issue_reproducer` OFF vs ON (no test_command!)
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td)
            (p / "calc.py").write_text("def is_adult(age):\n    return age > 18\n")
            issue = (
                "Bug in `is_adult`: 18 should count as adult.\n"
                "```python\n"
                "from calc import is_adult\n"
                "assert is_adult(18) is True\n"
                "assert is_adult(17) is False\n"
                "```\n"
            )
            r_off = self.core.repair_repository_unified(p, issue, use_issue_reproducer=False)
            self.assertFalse(r_off["repaired"])
            r_on = self.core.repair_repository_unified(p, issue, use_issue_reproducer=True)
            self.assertTrue(r_on["repaired"])
            self.assertTrue(r_on.get("reproducer_extracted"))
            self.assertIn("age >= 18", r_on["patched_files"]["calc.py"])

        # 2. `angelic_oe_synthesizer_v1.synthesize_oe_expression` live expression synthesis
        exprs = eng.repair_expr_angelic_oe(
            [{"x": 1, "y": 2}, {"x": 3, "y": 4}, {"x": 5, "y": 1}],
            [4, 10, 11],  # 2*x + y
            extra_atoms=("2",),
        )
        self.assertTrue(exprs, "angelic OE returned empty")
        self.assertTrue(
            all(eval(exprs[0], {"x": e["x"], "y": e["y"]}) == t for e, t in zip(
                [{"x": 1, "y": 2}, {"x": 3, "y": 4}, {"x": 5, "y": 1}], [4, 10, 11]
            ))
        )

        # 3. `history_induced_edit_grammar_v1` learns structural diff template from prior commits
        prior = [
            ("c1", "def f(a):\n    return a.strip()\n", "def f(a):\n    return a.strip().lower()\n"),
            ("c2", "def g(b):\n    return b.strip()\n", "def g(b):\n    return b.strip().lower()\n"),
        ]
        n_tpl, hcands = eng.mine_and_apply_history_edit_grammar(
            prior, "def norm(name):\n    return name.strip()\n"
        )
        self.assertGreaterEqual(n_tpl, 1)
        self.assertIsInstance(hcands, list)

        # 4. `concept_library_v1` e-graph canonicalization & higher-order Plotkin LGG (discovers fold!)
        canon = eng.canonicalize_python_egraph("def f(x):\n    return x + 0\n")
        self.assertIn("def f(x):", canon)
        lgg = eng.anti_unify_functions_lgg(
            "def sum_xs(xs):\n    acc = 0\n    for x in xs:\n        acc = acc + x\n    return acc\n",
            "def prod_xs(ys):\n    acc = 1\n    for y in ys:\n        acc = acc * y\n    return acc\n",
        )
        self.assertIsNotNone(lgg)
        self.assertEqual(lgg["callable_params"], (("_fn0", 2),))
        self.assertEqual(lgg["value_hole_count"], 1)

        # 5. `metamorphic_cli_compiler_v1` behavioral signature verification (`lines` vs `uniquelines`!)
        if shutil.which("sort") and shutil.which("wc"):
            sample = b"beta one\nalpha two\nbeta one\ngamma three\nalpha two\n"
            sig_lines = eng.verify_cli_pipeline_metamorphic([["wc", "-l"]], sample)
            sig_uniq = eng.verify_cli_pipeline_metamorphic([["sort", "-u"], ["wc", "-l"]], sample)
            self.assertEqual(sig_lines["classified_kind"], "lines")
            self.assertEqual(sig_uniq["classified_kind"], "uniquelines")
            self.assertEqual(sig_uniq["answer_on_raw"], 3)

    def test_07_nl_mrs_passive_idiom_vp_coord_and_fail_closed(self) -> None:
        # Authentic DELPH-IN ERG-2025 Simple-MRS parse -> FOL triples with negated handle!
        mrs_sample = (
            "[ LTOP: h0 INDEX: e2\n"
            "  RELS: < [ proper_q<0:5> LBL: h4 ARG0: x3 RSTR: h5 BODY: h6 ]\n"
            "          [ named<0:5> LBL: h7 CARG: \"Elena\" ARG0: x3 ]\n"
            "          [ neg<6:13> LBL: h1 ARG0: e8 ARG1: h9 ]\n"
            "          [ _approve_v_1<14:21> LBL: h10 ARG0: e2 ARG1: x3 ARG2: x11 ]\n"
            "          [ _the_q<22:25> LBL: h12 ARG0: x11 RSTR: h13 BODY: h14 ]\n"
            "          [ _rollout_n_1<26:33> LBL: h15 ARG0: x11 ] >\n"
            "  HCONS: < h0 qeq h1 h5 qeq h7 h9 qeq h10 h13 qeq h15 > ]\n"
        )
        parsed = eng.mrs_text_to_fol_triples(mrs_sample)
        self.assertEqual(parsed["triples"], [("elena", "not:approve", "rollout")])
        self.assertIn("h10", parsed["negated_handles"])

        # F4: passive + temporal override + idiom + neither/nor
        ctx = (
            "The rollout had been greenlit by Ops until latency spikes forced Elena to pull the plug. "
            "Neither Ravi nor Ken objected."
        )
        self.assertEqual(self.core.reason_english(ctx, "Did Ops initially approve the rollout?"), "yes")
        self.assertEqual(self.core.reason_english(ctx, "Did Elena halt the rollout?"), "yes")
        self.assertEqual(self.core.reason_english(ctx, "Did Elena approve the rollout?"), "no")
        self.assertEqual(self.core.reason_english(ctx, "Was the rollout canceled?"), "yes")
        self.assertEqual(self.core.reason_english(ctx, "Did Ravi object?"), "no")
        self.assertEqual(self.core.reason_english(ctx, "Did Ken object?"), "no")

        # V1 / F7: implicit-subject VP coordination + exact half transfer
        story = "Maya had 10 apples. She bought four more, then gave 3 to Ben and ate 2."
        self.assertEqual(self.core.reason_english(story, "How many apples does Maya currently have?"), 9)
        self.assertEqual(self.core.reason_english(story, "How many apples does Ben currently have?"), 3)
        story_half = "Liam had 8 coins and gave half of them to Noah."
        self.assertEqual(self.core.reason_english(story_half, "How many coins does Liam have?"), 4)
        self.assertEqual(self.core.reason_english(story_half, "How many coins does Noah have?"), 4)

        # V12 / F8: Winograd coreference returns strict fail-closed None (never silent wrong [])!
        wino = "The trophy would not fit in the brown suitcase because it was too big."
        self.assertIsNone(self.core.reason_english(wino, "What does 'it' refer to?"))

    def test_08_nonhomogeneous_linear_ode_and_multicompiler_cli(self) -> None:
        # F6: polynomial forcing + IVP
        self.assertEqual(
            self.core.solve_math("Solve y'' + y = x with y(0) = 0, y'(0) = 2"),
            "y(x) = sin(x) + x",
        )
        # Resonant exponential: y'' - y = exp(x) -> yp = (1/2)*x*exp(x)
        r_exp = self.core.solve_math("y'' - y = exp(x)")
        self.assertIsNotNone(r_exp)
        self.assertIn("(1/2)*x*exp(x)", r_exp)
        # Resonant cosine: y'' + 4*y = cos(2*x) -> yp = (1/4)*x*sin(2*x)
        r_cos = self.core.solve_math("y'' + 4*y = cos(2*x)")
        self.assertIsNotNone(r_cos)
        self.assertIn("(1/4)*x*sin(2*x)", r_cos)
        # Superposition: y'' + y = 2*x + 2*exp(x) -> yp = 2*x + exp(x)
        r_sup = self.core.solve_math("y'' + y = 2*x + 2*exp(x)")
        self.assertIsNotNone(r_sup)
        self.assertIn("2*x", r_sup)
        self.assertIn("exp(x)", r_sup)
        # Polynomial double resonance: y'' = 6*x -> yp = x^3
        r_dres = self.core.solve_math("y'' = 6*x")
        self.assertIsNotNone(r_dres)
        self.assertIn("x^3", r_dres)
        # Fail-closed on unsupported forcing / variable coeff
        self.assertIsNone(self.core.solve_math("y'' + y = ln(x)"))
        self.assertIsNone(self.core.solve_math("y'' + y = tan(x)"))

        # F9: direct UnifiedZeroWeightCoreV1.diagnose_cli_error across toolchains
        d_cpp = self.core.diagnose_cli_error("main.cpp:14:9: error: 'unordered_map' is not a member of 'std'")
        self.assertEqual(d_cpp["kind"], "missing_cpp_std_header")
        self.assertEqual(d_cpp["header"], "<unordered_map>")
        d_clang = self.core.diagnose_cli_error("app.cc:3:1: error: no member named 'optional' in namespace 'std'")
        self.assertEqual(d_clang["header"], "<optional>")
        d_ts = self.core.diagnose_cli_error("src/index.ts(12,5): error TS2322: Type 'string' is not assignable to type 'number'.")
        self.assertEqual(d_ts["kind"], "typescript_error")
        self.assertEqual(d_ts["code"], "TS2322")
        d_go = self.core.diagnose_cli_error("cmd/main.go:22:9: undefined: parseConfig")
        self.assertEqual(d_go["kind"], "go_compiler_error")

    def test_09_ttt_100pct_on_9state_dfas_and_ordered_register_automata(self) -> None:
        # 10 random 9-state DFAs (arXiv:2606.16576: frontier LLMs <25%, TTT = 100%!)
        alpha = ("a", "b", "c")
        rng = random.Random(2026)
        solved = 0
        for _ in range(10):
            n = 9
            trans = {(s, sym): rng.randrange(n) for s in range(n) for sym in alpha}
            acc = {s for s in range(n) if rng.random() < 0.45}
            if not acc:
                acc.add(rng.randrange(n))

            def _mq(w: tuple[str, ...], _tr=trans, _ac=acc) -> bool:
                s = 0
                for c in w:
                    s = _tr[(s, c)]
                return s in _ac

            hyp = eng.TTTDfaLearner(alpha).learn(
                _mq,
                lambda h, _tr=trans, _ac=acc: _bfs_dfa_equivalence(alpha, 0, _ac, _tr, h),
            )
            self.assertIsNone(_bfs_dfa_equivalence(alpha, 0, acc, trans, hyp))
            self.assertLessEqual(hyp.n_states, n)
            solved += 1
        self.assertEqual(solved, 10)

        # Ordered Register Automaton over INFINITE integer alphabet Z:
        # (A) Strictly increasing stream of length >= 2 (`last` sliding register policy)
        ra_inc = eng.OrderedRegisterAutomatonLearner()
        info_inc = ra_inc.learn(lambda xs: len(xs) >= 2 and all(xs[i] < xs[i + 1] for i in range(len(xs) - 1)))
        self.assertTrue(info_inc["learned"])
        self.assertEqual(info_inc["policy"], "last")
        self.assertTrue(ra_inc.accepts((-10**9, 0, 42, 10**9)))
        self.assertFalse(ra_inc.accepts((-10**9, 0, 0, 10**9)))
        self.assertFalse(ra_inc.accepts((100, 99)))

        # (B) Unbounded PIN lock: last integer equals first stored integer (`first` register policy)
        ra_pin = eng.OrderedRegisterAutomatonLearner()
        info_pin = ra_pin.learn(lambda xs: len(xs) >= 2 and xs[-1] == xs[0])
        self.assertTrue(info_pin["learned"])
        self.assertEqual(info_pin["policy"], "first")
        self.assertTrue(ra_pin.accepts((777777, 1, -999, 777777)))
        self.assertFalse(ra_pin.accepts((777777, 1, -999, 777778)))

    def test_10_levin_kt_scheduler_wake_sleep_and_two_stage_estitch(self) -> None:
        # Levin Kt scheduler uses C99 CTW prior to put corpus-idiomatic candidate FIRST!
        prior = "if x is None : return default ".split() * 30
        hit_order: list[str] = []
        cands = [
            ("weird", "zzz @@@ qqq ### 999888", lambda: (hit_order.append("weird"), False)[1]),
            ("idiom", "if x is None : return default", lambda: (hit_order.append("idiom"), True)[1]),
            ("other", "while k > 77 : yield m", lambda: (hit_order.append("other"), False)[1]),
        ]
        res = eng.levin_schedule_candidates(cands, prior)
        self.assertTrue(res["solved"])
        self.assertEqual(res["winner"], "idiom")
        self.assertEqual(res["tested"], 1)  # Ranked #1 before unidiomatic candidates!

        # Offline Wake-Sleep zero-weight repo precompiler
        with tempfile.TemporaryDirectory() as td:
            out_b = pathlib.Path(td) / "bundle.json"
            ws = eng.wake_sleep_precompile_repo(
                REPO_ROOT / "canonical" / "tests" / "fixtures" / "retained_repair_projects_v1",
                out_b,
                max_files=4,
                max_funcs=20,
                prior_edit_pairs=[
                    ("p1", "def f(x):\n    return x > 0\n", "def f(x):\n    return x >= 0\n"),
                ],
            )
            self.assertEqual(ws["weights"], 0)
            self.assertTrue(out_b.is_file())
            loaded = json.loads(out_b.read_text(encoding="utf-8"))
            self.assertGreaterEqual(loaded["functions_compiled"], 10)
            self.assertGreaterEqual(loaded["macros_learned"], 5)

        # Two-stage MDL Slotted E-Stitch >= 3.0x on BOTH 40-def and 74-def (B12) real Python ASTs!
        src = (REPO_ROOT / "canonical" / "runtime" / "unified_zero_weight_core_p56_v1.py").read_text(encoding="utf-8")
        t74 = [
            core_mod.python_ast_to_term(n)
            for n in ast.walk(ast.parse(src))
            if isinstance(n, ast.FunctionDef)
        ][:74]
        comp, rep = core_mod.estitch_compress_corpus(t74, max_macros=32)
        mmap = {m.name: m.pattern for m in rep.macros_learned}
        for orig, c in zip(t74, comp):
            self.assertEqual(core_mod.expand_term(c, mmap), orig)
        self.assertGreaterEqual(rep.true_ast_depth_k, 3.0)

        # Strict quarantine enforcement
        self.assertNotIn("canonical.swe_kernel.causal_twin_solvers_v1", sys.modules)


if __name__ == "__main__":
    unittest.main()
