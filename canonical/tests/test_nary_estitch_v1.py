"""Falsifiable tests for PR-1 n-ary hash-consed E-Stitch + live grammar-macro synthesis.

Zero trained weights, zero task-specific templates baked into the learner: expression
productions are induced from disjoint production code and graded on UNSEEN input rows.
"""
from __future__ import annotations

import ast
import hashlib
import textwrap
from pathlib import Path
from typing import Any, Callable, Sequence

from canonical.runtime.memory_policy_v1 import memory_policy_scope
from canonical.runtime.nary_estitch_v1 import (
    compress_terms,
    expand_nary_term,
    expression_macro_to_template,
    python_ast_from_nary_term,
    python_ast_to_nary_term,
)
from canonical.runtime.swe_observational_program_synthesizer_v1 import (
    last_search_stats,
    synthesize_python_function_body,
)
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

ROOT = Path(__file__).resolve().parent.parent.parent
TRACKED_STATE = (
    ROOT / "canonical/astra_runtime/state/futamura_rung0_laws_v1.json",
    ROOT / "canonical/swe_kernel/CONCEPT_LIBRARY_V1.json",
)


def _state_hashes() -> dict[str, str]:
    return {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in TRACKED_STATE
        if p.exists()
    }


def _generalizes(
    body: str | None,
    params: Sequence[str],
    rows: Sequence[tuple[tuple[Any, ...], Any]],
) -> bool:
    if body is None:
        return False
    ns: dict[str, Any] = {}
    try:
        exec(f"def _f({', '.join(params)}):\n{textwrap.indent(body, '    ')}\n", ns)
        return all(ns["_f"](*args) == expected for args, expected in rows)
    except Exception:
        return False


def test_bijective_nary_ast_codec_all_swe_kernel_modules() -> None:
    paths = sorted((ROOT / "canonical/swe_kernel").glob("*.py"))
    assert len(paths) >= 20
    n_funcs = 0
    for p in paths:
        tree = ast.parse(p.read_text(encoding="utf-8"))
        term = python_ast_to_nary_term(tree)
        rebuilt = python_ast_from_nary_term(term)
        assert ast.dump(tree) == ast.dump(rebuilt), f"codec round-trip drift in {p.name}"
        n_funcs += sum(isinstance(n, ast.FunctionDef) for n in ast.walk(tree))
    assert n_funcs >= 1000


def test_nary_estitch_100_functions_lossless_and_sub_2s() -> None:
    funcs: list[Any] = []
    for p in sorted((ROOT / "canonical/swe_kernel").glob("*.py")):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.FunctionDef):
                funcs.append(python_ast_to_nary_term(n))
    terms = funcs[:100]
    res = compress_terms(terms, max_macros=24)
    assert res.lossless_verified is True
    assert res.total_nodes_after < res.total_nodes_before
    assert res.node_compression_ratio >= 1.10
    assert res.depth_collapse_k > 1.0
    assert len(res.macros) >= 20
    # PR-0 census baseline timed out at >15,000 ms on 100 functions with binary-Cons E-Stitch.
    assert res.elapsed_ms < 2000.0
    for orig, comp in zip(terms, res.compressed_terms):
        assert expand_nary_term(comp, res.macro_defs) == orig


def test_repeated_hole_equality_discovery_and_impurity_rejections(tmp_path: Path) -> None:
    direct = expression_macro_to_template(
        (("BinOp", "op:Mult"), ("$var", 0), ("$var", 0))
    )
    assert direct == ("{0} * {0}", 2, [(0, 1)])

    # Side-effecting / arbitrary method calls and bound-method values must never become
    # speculative synthesis productions (they would mutate live caller objects during search).
    for bad_src in ("xs.append(x)", "p.resolve()", "d.get", "list[int]", "str | int"):
        bad_term = python_ast_to_nary_term(ast.parse(bad_src, mode="eval").body)
        # Replace first leaf with a hole so arity > 0 where structurally applicable.
        if bad_src == "xs.append(x)":
            bad_term = python_ast_to_nary_term(ast.parse("xs.append(__hole_0)", mode="eval").body)
            bad_term = (
                bad_term[0],
                bad_term[1],
                ("Seq", ("$var", 0)),
            )
        elif bad_src == "d.get":
            bad_term = (("Attribute", "ctx:Load"), ("$var", 0), ("Str", "get"))
        else:
            continue
        assert expression_macro_to_template(bad_term) is None

    # End-to-end: learn `{0} * {0}` from 3 disjoint geometry/physics functions, then solve
    # `f(x) = x*x + 1` (base binary enumerator explicitly skips `e1 == e2`, so cannot express x*x).
    train_file = tmp_path / "train_geometry.py"
    train_file.write_text(
        "def square_area(w):\n    return w * w\n\n"
        "def kinetic_energy(m, v):\n    return m * (v * v)\n\n"
        "def sum_sq_same(a, b):\n    return (a * a) + b\n",
        encoding="utf-8",
    )
    with memory_policy_scope("OFF"):
        core = UnifiedZeroWeightCoreV1()
        core.compress_python_files([train_file], max_macros=16)
        assert ("{0} * {0}", 2, [(0, 1)]) in core.learned_expression_templates
        exs = [((0,), 1), ((1,), 2), ((2,), 5), ((3,), 10), ((-2,), 5)]
        base = core.synthesize_function(["x"], exs, max_weight=4)
        assert not _generalizes(base, ["x"], exs)
        body = core.synthesize_with_memory(["x"], exs, max_weight=4)
        heldout = [((x,), x * x + 1) for x in (-7, -1, 4, 5, 11)]
        assert _generalizes(body, ["x"], exs + heldout)


def test_swe_kernel_learned_macros_heldout_generalization_and_10x_eval_reduction() -> None:
    before_hashes = _state_hashes()
    train_paths = sorted(str(p) for p in (ROOT / "canonical/swe_kernel").glob("*.py"))[:12]
    obj_type = type("SampleRecord", (), {"v": 7})

    # (name, params, train_examples, ground_truth, unseen_input_tuples, uses_new_symbol_or_idiom)
    tasks: list[tuple[str, list[str], list[Any], Callable[..., Any], list[tuple[Any, ...]], bool]] = [
        ("or_default", ["a", "b"], [((0, 5), 5), ((3, 5), 3), (("", "z"), "z")],
         lambda a, b: a or b, [(None, 9), ([], 4), (7, 8)], False),
        ("tuple_pair", ["x", "y"], [((1, 2), (1, 2)), ((5, -1), (5, -1)), ((0, 0), (0, 0))],
         lambda x, y: (x, y), [(9, 4), (-3, 8)], True),
        ("str_of_len", ["s"], [(("abc",), "3"), (("",), "0"), (("hello",), "5")],
         lambda s: str(len(s)), [("ab",), ("abcdefgh",)], True),
        ("isinstance_int", ["x"], [((3,), True), (("a",), False), ((2.5,), False), ((0,), True)],
         lambda x: isinstance(x, int), [(5,), (-1,), ("hello",), ([],)], True),
        ("getattr_def", ["obj", "name"], [((obj_type(), "v"), 7), ((object(), "missing"), None)],
         lambda o, n: getattr(o, n, None), [(obj_type(), "other"), (obj_type(), "v")], True),
        ("strip_lower", ["s"], [(("  AbC ",), "abc"), ((" XyZ\n",), "xyz"), (("  Q",), "q")],
         lambda s: s.strip().lower(), [("  HeLLo World  ",), ("Z\n",)], False),
        ("dict_get_zero", ["d", "k"], [(({"a": 3}, "a"), 3), (({"a": 3}, "b"), 0), (({}, "z"), 0)],
         lambda d, k: d.get(k, 0) or 0, [({"q": 9}, "q"), ({"q": 9}, "r")], False),
        ("len_of_str", ["x"], [((12,), 2), ((7,), 1), ((100,), 3), ((-5,), 2)],
         lambda x: len(str(x)), [(9999,), (0,), (-42,)], True),
    ]

    with memory_policy_scope("OFF"):
        # Warm up module-level constants so timing is steady-state.
        synthesize_python_function_body(["x"], [((1,), 1)], max_weight=2)
        core = UnifiedZeroWeightCoreV1()
        core.compress_python_files(train_paths, max_macros=96)
        tpls = core.learned_expression_templates
        assert any(t[0] == "isinstance({0}, {1})" for t in tpls)
        assert any(t[0] == "({0}, {1})" for t in tpls)

        base_gen = macro_gen = 0
        base_ev_macro_scope = macro_ev_macro_scope = 0
        base_ev_all = macro_ev_all = 0
        for _name, params, exs, fn, unseen_args, in_scope in tasks:
            held = [(args, fn(*args)) for args in unseen_args]
            all_rows = list(exs) + held
            b_body = synthesize_python_function_body(params, exs, max_weight=4)
            b_stats = last_search_stats()
            m_body = core.synthesize_with_memory(params, exs, max_weight=4)
            m_stats = last_search_stats()

            b_ok = _generalizes(b_body, params, all_rows)
            m_ok = _generalizes(m_body, params, all_rows)
            base_gen += int(b_ok)
            macro_gen += int(m_ok)
            base_ev_all += b_stats["evals"]
            macro_ev_all += m_stats["evals"]
            if in_scope:
                base_ev_macro_scope += b_stats["evals"]
                macro_ev_macro_scope += m_stats["evals"]

        assert macro_gen == len(tasks), f"macro generalization {macro_gen}/{len(tasks)}"
        assert base_gen < macro_gen, f"base generalization {base_gen}/{len(tasks)}"
        # PR-1 pre-action gate: >=10x held-out search-eval reduction on macro-governed tasks.
        assert macro_ev_macro_scope * 10 <= base_ev_macro_scope, (
            f"macro-scope eval ratio {base_ev_macro_scope / max(1, macro_ev_macro_scope):.2f}x < 10x"
        )
        assert macro_ev_all < base_ev_all

    assert _state_hashes() == before_hashes


def test_default_synthesis_path_has_zero_macro_evals_and_clean_state() -> None:
    before_hashes = _state_hashes()
    with memory_policy_scope("OFF"):
        body = synthesize_python_function_body(
            ["x"], [((-5,), 0), ((0,), 0), ((7,), 7)], max_weight=4
        )
        stats = last_search_stats()
        assert body is not None
        assert stats["macro_evals"] == 0
        assert stats["macro_hit"] is False
        assert stats["evals"] > 0
        assert _generalizes(body, ["x"], [((-3,), 0), ((2,), 2), ((9,), 9)])
    assert _state_hashes() == before_hashes
