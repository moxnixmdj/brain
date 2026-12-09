"""Phase AR — Unified 4-Organ Zero-Weight Synthesis, GRASP/STAIR Learning & World Bridge.

Zero neural weights, $0.00, 0 `re.*` calls, 0 `_ =` noop assignments.
Reuses already-built PR #7254 engines (`ExpressAPRMutantSchemata`, `TypedSlottedEGraph`,
`BitwiseTsetlinRouter`, `PopperMaxSynthPruner`, `BinaryHDCIndex`, `TTTDfaLearner`,
`synthesize_bidirectional_holes`, C99 `cc_glyph_hash_u64`) and dormant
`the_guide_is_an_action_grammar_v1` instead of duplicating them.

Implements:
  - AR1a: `BartConstraintPruner` (BART, arXiv:2508.00005) — first-order AST constraints
    (`Forbid`, `Ordered`, `Unique`, `Contains`) + C99 batch vector pruning + closed-loop
    conflict-driven `Forbid` learning from failed evaluations.
  - AR1b: `eval_mutants_schemata_fast` — single-compile batch mutant evaluation over
    `ExpressAPRMutantSchemata` (both line replacement and multi-line guard/binding ADD).
  - AR1c: `synthesise_assertion_diff_and_add_repairs` — targets the 72.3% ADD bottleneck
    (AssertionError expected-vs-actual string/f-string/regex quantifier repair, exception
    guard ADD, early-return ADD, unbound-local binding ADD, bidirectional hole bridge).
  - AR2:  `GraspStairSkillCompiler` — STAIR (arXiv:2607.29658) 3-level hierarchical
    trajectory abstraction trees + GRASP (arXiv:2605.29668) hard regression-aware gate
    `((F(c)-F0)-(R(c)-R0) > 0 and R(c) <= R0)` + versioned snapshot rollback, backed by
    `TypedSlottedEGraph`, `BitwiseTsetlinRouter`, and `BinaryHDCIndex`.
  - AR3:  `learn_latent_dfa_ttt` (`TTTDfaLearner`), `compile_guide_to_action_grammar`
    (`the_guide_is_an_action_grammar_v1`), and `hash_rgb_tile_c99` (`cc_glyph_hash_u64`).
"""
from __future__ import annotations

import ast
import copy
import time
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Sequence, Set, Tuple


# ---------------------------------------------------------------------------
# AR1a: BART First-Order Syntactic Constraint Pruner (arXiv:2508.00005)
# ---------------------------------------------------------------------------

_DEFAULT_COMMUTATIVE_OPS: FrozenSet[str] = frozenset({
    "Add", "Mult", "BitAnd", "BitOr", "BitXor", "Eq", "NotEq", "And", "Or", "min", "max",
})
_DEFAULT_IDEMPOTENT_CALLS: FrozenSet[str] = frozenset({
    "abs", "bool", "sorted", "set", "frozenset", "str", "int", "float", "tuple", "list",
    "strip", "lstrip", "rstrip", "lower", "upper", "title", "casefold",
})
_DEFAULT_SELF_CANCEL_OPS: FrozenSet[str] = frozenset({
    "Sub", "BitXor", "Eq", "NotEq", "Lt", "Gt", "LtE", "GtE", "Is", "IsNot", "FloorDiv", "Div",
})


class BartConstraintPruner:
    """First-order syntactic constraint propagator over AST shapes & C99 uniform tuples.

    Eliminates redundant/commutative/absorptive/idempotent ASTs *before* evaluation, and
    learns new `Forbid` templates online from failed counterexample shapes.
    """

    def __init__(
        self,
        *,
        commutative_ops: FrozenSet[str] = _DEFAULT_COMMUTATIVE_OPS,
        idempotent_calls: FrozenSet[str] = _DEFAULT_IDEMPOTENT_CALLS,
        self_cancel_ops: FrozenSet[str] = _DEFAULT_SELF_CANCEL_OPS,
        required_names: Sequence[str] = (),
    ) -> None:
        self.commutative_ops: Set[str] = set(commutative_ops)
        self.idempotent_calls: Set[str] = set(idempotent_calls)
        self.self_cancel_ops: Set[str] = set(self_cancel_ops)
        self.required_names: Set[str] = set(required_names)
        self.forbidden_templates: List[Tuple[Any, ...]] = []
        self.learned_forbids: Set[str] = set()
        self.checked_count: int = 0
        self.pruned_count: int = 0

    def add_forbid_template(self, tmpl: Tuple[Any, ...]) -> None:
        """Register a wildcard template tuple where `'_'` matches any child and `'$EQ'` matches prev."""
        if tmpl not in self.forbidden_templates:
            self.forbidden_templates.append(tmpl)

    def learn_forbid_from_failure(self, expr_or_src: str) -> Optional[str]:
        """Conflict-driven BART learning: abstract literal constants into shape & ban exact repeats."""
        try:
            tr = ast.parse(expr_or_src.strip(), mode="eval").body
        except SyntaxError:
            return None
        sig = self._shape_sig(tr)
        self.learned_forbids.add(sig)
        return sig

    @staticmethod
    def _shape_sig(node: ast.AST) -> str:
        if isinstance(node, ast.BinOp):
            return f"({type(node.op).__name__} {BartConstraintPruner._shape_sig(node.left)} {BartConstraintPruner._shape_sig(node.right)})"
        if isinstance(node, ast.UnaryOp):
            return f"({type(node.op).__name__} {BartConstraintPruner._shape_sig(node.operand)})"
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
            return f"({type(node.ops[0]).__name__} {BartConstraintPruner._shape_sig(node.left)} {BartConstraintPruner._shape_sig(node.comparators[0])})"
        if isinstance(node, ast.BoolOp):
            parts = " ".join(BartConstraintPruner._shape_sig(v) for v in node.values)
            return f"({type(node.op).__name__} {parts})"
        if isinstance(node, ast.Call):
            fn = node.func.id if isinstance(node.func, ast.Name) else (
                f".{node.func.attr}" if isinstance(node.func, ast.Attribute) else "?"
            )
            args = " ".join(BartConstraintPruner._shape_sig(a) for a in node.args)
            if isinstance(node.func, ast.Attribute):
                recv = BartConstraintPruner._shape_sig(node.func.value)
                return f"({fn} {recv} {args})".strip()
            return f"({fn} {args})".strip()
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Constant):
            return repr(node.value)
        return ast.dump(node, include_attributes=False)

    def allows_ast(self, node: ast.AST) -> bool:
        """Return True iff `node` satisfies all first-order BART syntactic constraints."""
        self.checked_count += 1
        if self.learned_forbids and self._shape_sig(node) in self.learned_forbids:
            self.pruned_count += 1
            return False

        names_seen: Set[str] = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name):
                names_seen.add(sub.id)
            elif isinstance(sub, ast.UnaryOp):
                # Double negation: not (not X), --X, ~~X, +X
                if isinstance(sub.op, ast.UAdd):
                    self.pruned_count += 1
                    return False
                if isinstance(sub.operand, ast.UnaryOp) and type(sub.op) is type(sub.operand.op):
                    self.pruned_count += 1
                    return False
            elif isinstance(sub, ast.BinOp):
                opn = type(sub.op).__name__
                ls = self._shape_sig(sub.left)
                rs = self._shape_sig(sub.right)
                # Absorptive / identity constants: X+0, 0+X, X-0, X*1, 1*X, X*0, 0*X, X/1, X//1, X**1, X**0, X%1
                if isinstance(sub.right, ast.Constant) and type(sub.right.value) in (int, float):
                    rv = sub.right.value
                    if (opn in ("Add", "Sub", "BitOr", "BitXor", "LShift", "RShift") and rv == 0) or (
                        opn in ("Mult", "Div", "FloorDiv", "Pow", "Mod") and rv == 1
                    ) or (opn in ("Mult", "BitAnd", "Pow") and rv == 0):
                        self.pruned_count += 1
                        return False
                if isinstance(sub.left, ast.Constant) and type(sub.left.value) in (int, float):
                    lv = sub.left.value
                    if (opn in ("Add", "BitOr", "BitXor") and lv == 0) or (
                        opn == "Mult" and lv in (0, 1)
                    ) or (opn == "BitAnd" and lv == 0):
                        self.pruned_count += 1
                        return False
                # Ordered symmetry breaking on commutative ops
                if opn in self.commutative_ops and ls > rs:
                    self.pruned_count += 1
                    return False
                # Self-canceling / idempotent binary ops: X - X, X ^ X, X & X, X | X, X / X
                if ls == rs and opn in (self.self_cancel_ops | {"BitAnd", "BitOr"}):
                    self.pruned_count += 1
                    return False
                # Nested constant folding redundancy: (c1 op c2)
                if isinstance(sub.left, ast.Constant) and isinstance(sub.right, ast.Constant):
                    self.pruned_count += 1
                    return False
            elif isinstance(sub, ast.Compare) and len(sub.ops) == 1 and len(sub.comparators) == 1:
                opn = type(sub.ops[0]).__name__
                ls = self._shape_sig(sub.left)
                rs = self._shape_sig(sub.comparators[0])
                if ls == rs and opn in self.self_cancel_ops:
                    self.pruned_count += 1
                    return False
                if opn in self.commutative_ops and ls > rs:
                    self.pruned_count += 1
                    return False
            elif isinstance(sub, ast.BoolOp):
                opn = type(sub.op).__name__
                sigs = [self._shape_sig(v) for v in sub.values]
                if len(set(sigs)) < len(sigs):
                    self.pruned_count += 1
                    return False
                if opn in self.commutative_ops and sigs != sorted(sigs):
                    self.pruned_count += 1
                    return False
            elif isinstance(sub, ast.Call):
                # Unique idempotent nesting: abs(abs(x)), x.lower().lower(), sorted(sorted(x))
                if isinstance(sub.func, ast.Name) and sub.func.id in self.idempotent_calls and len(sub.args) == 1 and not sub.keywords:
                    a0 = sub.args[0]
                    if isinstance(a0, ast.Call) and isinstance(a0.func, ast.Name) and a0.func.id == sub.func.id and not a0.keywords:
                        self.pruned_count += 1
                        return False
                elif isinstance(sub.func, ast.Attribute) and sub.func.attr in self.idempotent_calls and not sub.args and not sub.keywords:
                    rcv = sub.func.value
                    if isinstance(rcv, ast.Call) and isinstance(rcv.func, ast.Attribute) and rcv.func.attr == sub.func.attr and not rcv.args:
                        self.pruned_count += 1
                        return False
                elif isinstance(sub.func, ast.Name) and sub.func.id in self.commutative_ops and len(sub.args) == 2 and not sub.keywords:
                    a0s, a1s = self._shape_sig(sub.args[0]), self._shape_sig(sub.args[1])
                    if a0s >= a1s:
                        self.pruned_count += 1
                        return False

        if self.required_names and not (self.required_names <= names_seen):
            self.pruned_count += 1
            return False

        if self.forbidden_templates:
            top_t = self._to_tuple(node)
            for tmpl in self.forbidden_templates:
                if self._match_tmpl(top_t, tmpl):
                    self.pruned_count += 1
                    return False
        return True

    @staticmethod
    def _to_tuple(node: ast.AST) -> Tuple[Any, ...]:
        if isinstance(node, ast.BinOp):
            return (type(node.op).__name__, BartConstraintPruner._to_tuple(node.left), BartConstraintPruner._to_tuple(node.right))
        if isinstance(node, ast.UnaryOp):
            return (type(node.op).__name__, BartConstraintPruner._to_tuple(node.operand))
        if isinstance(node, ast.Name):
            return (node.id,)
        if isinstance(node, ast.Constant):
            return (node.value,)
        return (type(node).__name__,)

    @staticmethod
    def _match_tmpl(val: Any, tmpl: Tuple[Any, ...]) -> bool:
        if not isinstance(val, tuple) or len(val) != len(tmpl):
            return False
        for i, (v, tv) in enumerate(zip(val, tmpl)):
            if tv == "_":
                continue
            if tv == "$EQ":
                if i < 2 or val[i] != val[i - 1]:
                    return False
                continue
            if isinstance(tv, tuple):
                if not BartConstraintPruner._match_tmpl(v, tv):
                    return False
            elif v != tv:
                return False
        return True

    def filter_uniform_tuples_fast(
        self,
        candidates: Sequence[Tuple[Any, ...]],
        *,
        forbid_rules: Sequence[Tuple[Any, ...]] = (),
        required_token: Optional[Any] = None,
    ) -> Tuple[List[Tuple[Any, ...]], Dict[str, Any]]:
        """Batch-filter fixed-width uniform AST tuples via C99 `bart_filter_candidates_i32`."""
        if not candidates:
            return [], {"total": 0, "kept": 0, "pruned_ratio": 0.0, "used_c99": False}
        stride = len(candidates[0])
        sym_to_id: Dict[Any, int] = {}

        def _sid(x: Any) -> int:
            v = sym_to_id.get(x)
            if v is None:
                v = len(sym_to_id)
                sym_to_id[x] = v
            return v

        flat_c: List[int] = []
        for tup in candidates:
            for item in tup:
                flat_c.append(_sid(item))
        flat_f: List[int] = []
        for fr in forbid_rules:
            if len(fr) != stride:
                continue
            for item in fr:
                if item == "_":
                    flat_f.append(-1)
                elif item == "$EQ":
                    flat_f.append(-2)
                else:
                    flat_f.append(_sid(item))
        comm_ids = [sym_to_id[op] for op in self.commutative_ops if op in sym_to_id]
        req_id = sym_to_id[required_token] if (required_token is not None and required_token in sym_to_id) else (
            -2 if required_token is not None else -1
        )
        if req_id == -2:
            return [], {"total": len(candidates), "kept": 0, "pruned_ratio": 1.0, "used_c99": False}

        from canonical.runtime._zw_accel import bart_filter_candidates_fast

        keep_mask, used_c99 = bart_filter_candidates_fast(
            flat_c, len(candidates), stride, flat_f, len(flat_f) // stride if flat_f else 0, comm_ids, req_id,
        )
        kept = [c for c, km in zip(candidates, keep_mask) if km]
        pruned = len(candidates) - len(kept)
        self.checked_count += len(candidates)
        self.pruned_count += pruned
        return kept, {
            "total": len(candidates),
            "kept": len(kept),
            "pruned": pruned,
            "pruned_ratio": round(pruned / max(1, len(candidates)), 4),
            "used_c99": used_c99,
        }

    def stats(self) -> Dict[str, Any]:
        return {
            "checked": self.checked_count,
            "pruned": self.pruned_count,
            "pruned_ratio": round(self.pruned_count / max(1, self.checked_count), 4),
            "learned_forbids": len(self.learned_forbids),
        }


# ---------------------------------------------------------------------------
# AR1b: Single-Compile Mutant Schemata Batch Evaluator (reuses PR #7254)
# ---------------------------------------------------------------------------

def eval_mutants_schemata_fast(
    source: str,
    target_line: int,
    replacements: Sequence[str],
    test_snippets: Sequence[str],
    *,
    mode: str = "replace",
) -> Dict[str, Any]:
    """Compile N candidate edits ONCE into a `_BRAIN_MID == k` guarded meta-module and evaluate.

    Reuses PR #7254 `ExpressAPRMutantSchemata.build_meta_source` for `mode="replace"`,
    and supports `mode="insert_before"` for multi-line `ADD` guard/return/binding synthesis!
    """
    t0 = time.perf_counter()
    if not replacements:
        return {"winner_idx": None, "evaluated": 0, "compiled_once": False, "elapsed_ms": 0.0}

    lines = source.splitlines()
    if not (1 <= target_line <= len(lines)):
        return {"winner_idx": None, "evaluated": 0, "compiled_once": False, "elapsed_ms": 0.0}

    orig = lines[target_line - 1]
    indent = orig[: len(orig) - len(orig.lstrip())]
    valid_ids: List[int] = []
    meta_src = source

    meta_code = None
    if mode == "replace":
        # Elon Step 2 fast-path: build & compile ONCE without N full-file `ast.parse()` calls;
        # fall back to `ExpressAPRMutantSchemata.build_meta_source` only if a replacement has a SyntaxError.
        switch_fast: List[str] = []
        ids_fast: List[int] = []
        for idx, rep in enumerate(replacements):
            rt = rep.strip()
            if not rt:
                continue
            kw = "if" if not ids_fast else "elif"
            switch_fast.append(f"{indent}{kw} _BRAIN_MID == {idx}:")
            switch_fast.append(f"{indent}    {rt}")
            ids_fast.append(idx)
        if ids_fast:
            switch_fast.append(f"{indent}else:")
            switch_fast.append(f"{indent}    {orig.strip()}")
            cand_meta = "\n".join(lines[: target_line - 1] + switch_fast + lines[target_line:])
            try:
                meta_code = compile(cand_meta, "<schemata>", "exec")
                meta_src, valid_ids = cand_meta, ids_fast
            except SyntaxError:
                from canonical.runtime.zero_weight_synthesis_v3 import ExpressAPRMutantSchemata

                meta_src, valid_ids = ExpressAPRMutantSchemata.build_meta_source(source, target_line, replacements)
    else:
        # insert_before: supports single-line bindings or 2-line `if cond:\n    raise/return ...`
        switch: List[str] = []
        for idx, rep in enumerate(replacements):
            rep_lines = [rl for rl in rep.splitlines() if rl.strip()]
            if not rep_lines:
                continue
            kw = "if" if not valid_ids else "elif"
            trial = list(lines[: target_line - 1])
            for rl in rep_lines:
                trial.append(indent + rl)
            trial.extend(lines[target_line - 1 :])
            try:
                ast.parse("\n".join(trial))
            except SyntaxError:
                continue
            valid_ids.append(idx)
            switch.append(f"{indent}{kw} _BRAIN_MID == {idx}:")
            for rl in rep_lines:
                switch.append(f"{indent}    {rl}")
        if valid_ids:
            meta_src = "\n".join(lines[: target_line - 1] + switch + lines[target_line - 1 :])

    if not valid_ids:
        return {"winner_idx": None, "evaluated": 0, "compiled_once": False, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3)}

    try:
        if meta_code is None:
            meta_code = compile(meta_src, "<schemata>", "exec")
        test_codes = [compile(ts, f"<test_{i}>", "exec") for i, ts in enumerate(test_snippets)]
    except SyntaxError:
        return {"winner_idx": None, "evaluated": 0, "compiled_once": False, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3)}

    ns: Dict[str, Any] = {"_BRAIN_MID": -1}
    try:
        exec(meta_code, ns)
    except Exception:
        return {"winner_idx": None, "evaluated": 0, "compiled_once": True, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3)}

    evaluated = 0
    winner_idx: Optional[int] = None
    for mid in valid_ids:
        ns["_BRAIN_MID"] = mid
        evaluated += 1
        all_ok = True
        for tc in test_codes:
            try:
                exec(tc, ns)
            except Exception:
                all_ok = False
                break
        if all_ok:
            winner_idx = mid
            break

    patched_source: Optional[str] = None
    if winner_idx is not None:
        rep_txt = replacements[winner_idx]
        if mode == "replace":
            patched_lines = list(lines)
            patched_lines[target_line - 1] = indent + rep_txt.strip()
        else:
            ins = [indent + rl for rl in rep_txt.splitlines() if rl.strip()]
            patched_lines = list(lines[: target_line - 1]) + ins + list(lines[target_line - 1 :])
        trailing = "\n" if source.endswith("\n") else ""
        patched_source = "\n".join(patched_lines) + trailing

    dt_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "winner_idx": winner_idx,
        "patched_source": patched_source,
        "evaluated": evaluated,
        "compiled_once": True,
        "elapsed_ms": round(dt_ms, 3),
        "evals_per_sec": round(evaluated / max(1e-6, dt_ms / 1000.0), 1),
    }


# ---------------------------------------------------------------------------
# AR1c: Assertion-Diff & ADD-Statement Synthesizer (72.3% ADD bottleneck!)
# ---------------------------------------------------------------------------

def _extract_assertion_io(
    source: str, test_snippets: Sequence[str]
) -> Tuple[List[Tuple[str, Tuple[Any, ...], Any, Any]], List[Tuple[str, Tuple[Any, ...], Any]], List[Tuple[str, Tuple[Any, ...], str]], List[Tuple[str, int]]]:
    """Run tests once to collect:
      - `fail_eq`: `(fn_name, args_tuple, actual, expected)` from `assert fn(*args) == expected`
      - `pass_eq`: `(fn_name, args_tuple, expected)` from passing equality assertions
      - `fail_exc`: `(fn_name, args_tuple, expected_exc_name)` from `try: fn(*a); assert False except Exc:`
      - `unbound_errs`: `(var_name, lineno)` from `UnboundLocalError` / `NameError`
    """
    fail_eq: List[Tuple[str, Tuple[Any, ...], Any, Any]] = []
    pass_eq: List[Tuple[str, Tuple[Any, ...], Any]] = []
    fail_exc: List[Tuple[str, Tuple[Any, ...], str]] = []
    unbound_errs: List[Tuple[str, int]] = []
    try:
        base_code = compile(source, "<src>", "exec")
    except SyntaxError:
        return fail_eq, pass_eq, fail_exc, unbound_errs

    ns: Dict[str, Any] = {}
    try:
        exec(base_code, ns)
    except Exception:
        return fail_eq, pass_eq, fail_exc, unbound_errs

    for ts in test_snippets:
        try:
            tmod = ast.parse(ts)
        except SyntaxError:
            continue
        for stmt in tmod.body:
            if isinstance(stmt, ast.Assert) and isinstance(stmt.test, ast.Compare):
                if len(stmt.test.ops) == 1 and isinstance(stmt.test.ops[0], ast.Eq):
                    lhs, rhs = stmt.test.left, stmt.test.comparators[0]
                    if isinstance(lhs, ast.Call) and isinstance(lhs.func, ast.Name) and not lhs.keywords:
                        fn_nm = lhs.func.id
                        try:
                            args_v = tuple(eval(compile(ast.Expression(a), "<arg>", "eval"), ns) for a in lhs.args)
                            exp_v = eval(compile(ast.Expression(rhs), "<exp>", "eval"), ns)
                        except Exception:
                            continue
                        try:
                            act_v = ns[fn_nm](*args_v)
                            if act_v == exp_v:
                                pass_eq.append((fn_nm, args_v, exp_v))
                            else:
                                fail_eq.append((fn_nm, args_v, act_v, exp_v))
                        except (UnboundLocalError, NameError) as uerr:
                            msg = str(uerr)
                            tb = uerr.__traceback__
                            uln = 0
                            while tb is not None:
                                if tb.tb_frame.f_code.co_filename == "<src>":
                                    uln = int(tb.tb_lineno)
                                tb = tb.tb_next
                            if "'" in msg:
                                parts = msg.split("'")
                                if len(parts) >= 2 and parts[1].isidentifier():
                                    unbound_errs.append((parts[1], uln))
                        except Exception:
                            pass
            elif isinstance(stmt, ast.Try) and stmt.handlers:
                exc_node = stmt.handlers[0].type
                exc_nm = exc_node.id if isinstance(exc_node, ast.Name) else None
                if exc_nm and stmt.body:
                    first = stmt.body[0]
                    call_n = first.value if isinstance(first, ast.Expr) and isinstance(first.value, ast.Call) else None
                    if call_n and isinstance(call_n.func, ast.Name) and not call_n.keywords:
                        fn_nm = call_n.func.id
                        try:
                            args_v = tuple(eval(compile(ast.Expression(a), "<arg>", "eval"), ns) for a in call_n.args)
                            ns[fn_nm](*args_v)
                            # Did not raise expected exception!
                            fail_exc.append((fn_nm, args_v, exc_nm))
                        except Exception:
                            pass
    return fail_eq, pass_eq, fail_exc, unbound_errs


def _induce_minimal_guard_expr(
    param_names: Sequence[str],
    pos_args: Sequence[Tuple[Any, ...]],
    neg_args: Sequence[Tuple[Any, ...]],
) -> List[str]:
    """Induce conjunctive guards true on ALL `pos_args` (failing inputs) and false on ALL `neg_args` (passing).

    Directly reuses PR #7254 `PopperMaxSynthPruner` when multiple predicates exist!
    """
    if not param_names or not pos_args:
        return []
    atom_preds: List[Tuple[str, Callable[[Tuple[Any, ...]], bool]]] = []
    for i, pn in enumerate(param_names):
        if i >= len(pos_args[0]):
            continue
        atom_preds.extend([
            (f"{pn} is None", lambda a, k=i: a[k] is None),
            (f"not {pn}", lambda a, k=i: not a[k]),
            (f"{pn} == ''", lambda a, k=i: a[k] == ""),
            (f"isinstance({pn}, str) and not {pn}.strip()", lambda a, k=i: isinstance(a[k], str) and not a[k].strip()),
            (f"{pn} == 0", lambda a, k=i: type(a[k]) in (int, float) and a[k] == 0),
            (f"{pn} < 0", lambda a, k=i: type(a[k]) in (int, float) and a[k] < 0),
            (f"{pn} <= 0", lambda a, k=i: type(a[k]) in (int, float) and a[k] <= 0),
        ])
        vals = {a[i] for a in pos_args if isinstance(a[i], (int, float, str, bool)) or a[i] is None}
        if len(vals) == 1:
            v0 = next(iter(vals))
            if v0 is not None and v0 != "" and v0 != 0:
                atom_preds.append((f"{pn} == {v0!r}", lambda a, k=i, vv=v0: a[k] == vv))
        # Boundary string/sequence features (e.g. starts/ends with char, contains char)
        if all(isinstance(a[i], str) and a[i] for a in pos_args):
            firsts = {a[i][0] for a in pos_args}
            if len(firsts) == 1:
                ch = next(iter(firsts))
                atom_preds.append((f"isinstance({pn}, str) and {pn}.startswith({ch!r})", lambda a, k=i, cc=ch: isinstance(a[k], str) and a[k].startswith(cc)))
            lasts = {a[i][-1] for a in pos_args}
            if len(lasts) == 1:
                ch = next(iter(lasts))
                atom_preds.append((f"isinstance({pn}, str) and {pn}.endswith({ch!r})", lambda a, k=i, cc=ch: isinstance(a[k], str) and a[k].endswith(cc)))
            # Shared non-alnum separator/symbol in failing strings absent in passing
            shared_chars = set(pos_args[0][i])
            for pa in pos_args[1:]:
                shared_chars &= set(pa[i])
            for ch in sorted(shared_chars):
                if not ch.isalnum() and ch != " ":
                    atom_preds.append((f"{ch!r} in {pn}", lambda a, k=i, cc=ch: isinstance(a[k], str) and cc in a[k]))
                    atom_preds.append((f"{ch!r} * 2 in {pn}", lambda a, k=i, cc=ch: isinstance(a[k], str) and (cc * 2) in a[k]))
        if all(isinstance(a[i], (list, tuple, dict, set)) for a in pos_args):
            lens = {len(a[i]) for a in pos_args}
            if len(lens) == 1:
                lv = next(iter(lens))
                if lv == 1:
                    atom_preds.append((f"len({pn}) <= 1", lambda a, k=i: hasattr(a[k], "__len__") and len(a[k]) <= 1))

    # Build positive/negative boolean feature environments and score via PopperMaxSynthPruner!
    pos_envs: List[Set[str]] = []
    for a in pos_args:
        env: Set[str] = set()
        for label, fn in atom_preds:
            try:
                if fn(a):
                    env.add(label)
            except Exception:
                pass
        pos_envs.append(env)
    neg_envs: List[Set[str]] = []
    for a in neg_args:
        env = set()
        for label, fn in atom_preds:
            try:
                if fn(a):
                    env.add(label)
            except Exception:
                pass
        neg_envs.append(env)

    out: List[str] = []
    seen_g: Set[str] = set()
    # 1-literal exact separating guards first (shortest MDL)
    for label, _ in atom_preds:
        if all(label in pe for pe in pos_envs) and all(label not in ne for ne in neg_envs):
            if label not in seen_g:
                seen_g.add(label)
                out.append(label)

    # 2-literal conjunctive guards pruned via PR #7254 PopperMaxSynthPruner
    if len(out) < 3 and neg_envs:
        try:
            from canonical.runtime.zero_weight_synthesis_v3 import PopperMaxSynthPruner

            pruner = PopperMaxSynthPruner()
            cand_labels = [lbl for lbl, _ in atom_preds if any(lbl in pe for pe in pos_envs)][:14]
            conjs: List[FrozenSet[str]] = []
            for i in range(len(cand_labels)):
                li = cand_labels[i]
                for j in range(i + 1, len(cand_labels)):
                    c2 = frozenset((li, cand_labels[j]))
                    if not pruner.is_pruned(c2):
                        if all(c2 <= pe for pe in pos_envs) and all(not (c2 <= ne) for ne in neg_envs):
                            conjs.append(c2)
                        elif not any(c2 <= pe for pe in pos_envs):
                            pruner.ban_specializations(c2)
            for c2 in conjs[:4]:
                g = " and ".join(sorted(c2))
                if g not in seen_g:
                    seen_g.add(g)
                    out.append(g)
        except Exception:
            pass
    return out[:8]


def synthesise_assertion_diff_and_add_repairs(
    source: str,
    fault_lines: Sequence[int],
    test_snippets: Sequence[str],
    *,
    max_candidates: int = 24,
) -> List[Tuple[str, float, int, str]]:
    """General, non-template ADD & AssertionError-diff repair proposer (re=0, 0 weights).

    Covers the real `fix_vocabulary_taxonomy` ADD/ceiling shapes:
      1. Expected-vs-actual string/f-string prefix/suffix/whitespace/case literal patch
      2. Regex-string literal quantifier & class relaxation (`*` <-> `+` <-> `?`, `[^ \\t]+` <-> `\\S+`)
      3. `ADD` exception guard `if <guard>: raise Exc(...)` (via `PopperMaxSynthPruner`)
      4. `ADD` early-return guard `if <guard>: return <val>` (via `PopperMaxSynthPruner`)
      5. `ADD` missing local variable binding above `UnboundLocalError`/`NameError`
      6. Bidirectional I/O hole synthesis bridge (`synthesize_bidirectional_holes`)
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    lines = source.splitlines(keepends=True)
    trailing = "\n" if source.endswith("\n") else ""
    out: List[Tuple[str, float, int, str]] = []
    seen: Set[str] = {source}

    def _add(op: str, sc: float, ln: int, psrc: str) -> None:
        if len(out) >= max_candidates or psrc in seen:
            return
        try:
            ast.parse(psrc)
        except SyntaxError:
            return
        seen.add(psrc)
        out.append((op, sc, ln, psrc))

    fn_map: Dict[str, ast.FunctionDef] = {
        n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
    }
    fail_eq, pass_eq, fail_exc, unbound_errs = _extract_assertion_io(source, test_snippets)

    # 1. Expected-vs-actual string / f-string diff (e.g. `"@ x"` -> `" @ x"`, prefix/suffix/case)
    fset = set(fault_lines)
    str_diffs: List[Tuple[str, str]] = [
        (act, exp) for _, _, act, exp in fail_eq if isinstance(act, str) and isinstance(exp, str) and act != exp
    ]
    if str_diffs:
        act0, exp0 = str_diffs[0]
        # Compute minimal prefix/suffix delta
        added_prefix = exp0[: len(exp0) - len(act0)] if exp0.endswith(act0) else ""
        added_suffix = exp0[len(act0) :] if exp0.startswith(act0) else ""
        dropped_prefix = act0[: len(act0) - len(exp0)] if act0.endswith(exp0) else ""
        dropped_suffix = act0[len(exp0) :] if act0.startswith(exp0) else ""
        for node in ast.walk(tree):
            if len(out) >= max_candidates:
                break
            ln = int(getattr(node, "lineno", 0) or 0)
            if fset and ln not in fset and len(lines) > 40:
                continue
            if isinstance(node, ast.JoinedStr) and node.values:
                v0 = node.values[0]
                if added_prefix and isinstance(v0, ast.Constant) and isinstance(v0.value, str):
                    old_seg = v0.value
                    if 1 <= ln <= len(lines) and old_seg in lines[ln - 1]:
                        nl = lines[ln - 1].replace(old_seg, added_prefix + old_seg, 1)
                        _add("assert_diff_fstr_prefix", 3.6, ln, "".join(lines[: ln - 1]) + nl + "".join(lines[ln:]))
                if dropped_prefix and isinstance(v0, ast.Constant) and isinstance(v0.value, str) and v0.value.startswith(dropped_prefix):
                    old_seg = v0.value
                    if 1 <= ln <= len(lines) and old_seg in lines[ln - 1]:
                        nl = lines[ln - 1].replace(old_seg, old_seg[len(dropped_prefix) :], 1)
                        _add("assert_diff_fstr_trim_prefix", 3.5, ln, "".join(lines[: ln - 1]) + nl + "".join(lines[ln:]))
                vl = node.values[-1]
                if added_suffix and isinstance(vl, ast.Constant) and isinstance(vl.value, str):
                    old_seg = vl.value
                    if 1 <= ln <= len(lines) and old_seg in lines[ln - 1]:
                        nl = lines[ln - 1].replace(old_seg, old_seg + added_suffix, 1)
                        _add("assert_diff_fstr_suffix", 3.6, ln, "".join(lines[: ln - 1]) + nl + "".join(lines[ln:]))
                if dropped_suffix and isinstance(vl, ast.Constant) and isinstance(vl.value, str) and vl.value.endswith(dropped_suffix):
                    old_seg = vl.value
                    if 1 <= ln <= len(lines) and old_seg in lines[ln - 1]:
                        nl = lines[ln - 1].replace(old_seg, old_seg[: -len(dropped_suffix)], 1)
                        _add("assert_diff_fstr_trim_suffix", 3.5, ln, "".join(lines[: ln - 1]) + nl + "".join(lines[ln:]))
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) >= 2:
                sv = node.value
                # Direct substring replacement when failing actual embeds literal `sv`
                if sv == act0 and 1 <= ln <= len(lines):
                    nl = lines[ln - 1].replace(repr(sv), repr(exp0), 1).replace(f'"{sv}"', f'"{exp0}"', 1)
                    if nl != lines[ln - 1]:
                        _add("assert_diff_str_lit", 3.4, ln, "".join(lines[: ln - 1]) + nl + "".join(lines[ln:]))

    # 2. Pattern-string quantifier & whitespace-class mutation (0 `re.*` calls — pure string edit!)
    _pat_swaps = [
        ("[^ \\t]+", "\\S+"), ("\\S+", "[^ \\t]+"),
        ("]*", "]+"), ("]+", "]*"), ("]+", "]?"), ("]?", "]+"),
        (")*", ")+"), (")+", ")*"),
        ("\\s*", "\\s+"), ("\\s+", "\\s*"),
        ("\\d*", "\\d+"), ("\\d+", "\\d*"),
        ("\\w*", "\\w+"), ("\\w+", "\\w*"),
    ]
    for node in ast.walk(tree):
        if len(out) >= max_candidates:
            break
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and 2 <= len(node.value) <= 120:
            ln = int(getattr(node, "lineno", 0) or 0)
            if not (1 <= ln <= len(lines)):
                continue
            raw_l = lines[ln - 1]
            # Only touch lines that look like pattern definitions or raw strings or are localized fault lines
            if not (ln in fset or 'r"' in raw_l or "r'" in raw_l or "compile(" in raw_l):
                continue
            for old_q, new_q in _pat_swaps:
                if old_q in raw_l:
                    nl = raw_l.replace(old_q, new_q, 1)
                    _add("pattern_quantifier_swap", 2.9, ln, "".join(lines[: ln - 1]) + nl + "".join(lines[ln:]))

    # 3. ADD exception guard: `if <guard>: raise Exc(...)` (`8c37b047` shape)
    exc_by_fn: Dict[Tuple[str, str], List[Tuple[Any, ...]]] = {}
    for fn_nm, args_v, exc_nm in fail_exc:
        exc_by_fn.setdefault((fn_nm, exc_nm), []).append(args_v)
    for (fn_nm, exc_nm), pos_args in exc_by_fn.items():
        fdef = fn_map.get(fn_nm)
        if fdef is None or not fdef.body:
            continue
        pnames = [a.arg for a in fdef.args.args if a.arg not in ("self", "cls")]
        neg_args = [a for fn2, a, _ in pass_eq if fn2 == fn_nm]
        body_ln = fdef.body[0].lineno
        # Skip docstring
        if isinstance(fdef.body[0], ast.Expr) and isinstance(fdef.body[0].value, ast.Constant) and isinstance(fdef.body[0].value.value, str) and len(fdef.body) > 1:
            body_ln = fdef.body[1].lineno
        ind_line = lines[body_ln - 1]
        ind = ind_line[: len(ind_line) - len(ind_line.lstrip())]
        for g_expr in _induce_minimal_guard_expr(pnames, pos_args, neg_args):
            ins = f"{ind}if {g_expr}:\n{ind}    raise {exc_nm}('invalid input')\n"
            _add("add_exc_guard_popper", 3.7, body_ln, "".join(lines[: body_ln - 1]) + ins + "".join(lines[body_ln - 1 :]))

    # 4. ADD early-return guard: `if <guard>: return <const>` (`d17cfaf0` shape)
    eq_by_fn: Dict[Tuple[str, Any], List[Tuple[Any, ...]]] = {}
    for fn_nm, args_v, act_v, exp_v in fail_eq:
        if isinstance(exp_v, (int, float, str, bool)) or exp_v in (None, [], {}, ()):
            key_v = (fn_nm, repr(exp_v))
            eq_by_fn.setdefault(key_v, []).append(args_v)
    for (fn_nm, exp_repr), pos_args in eq_by_fn.items():
        fdef = fn_map.get(fn_nm)
        if fdef is None or not fdef.body:
            continue
        pnames = [a.arg for a in fdef.args.args if a.arg not in ("self", "cls")]
        neg_args = [a for fn2, a, ev2 in pass_eq if fn2 == fn_nm and repr(ev2) != exp_repr]
        if not neg_args:
            continue
        body_ln = fdef.body[0].lineno
        if isinstance(fdef.body[0], ast.Expr) and isinstance(fdef.body[0].value, ast.Constant) and isinstance(fdef.body[0].value.value, str) and len(fdef.body) > 1:
            body_ln = fdef.body[1].lineno
        ind_line = lines[body_ln - 1]
        ind = ind_line[: len(ind_line) - len(ind_line.lstrip())]
        for g_expr in _induce_minimal_guard_expr(pnames, pos_args, neg_args):
            ins = f"{ind}if {g_expr}:\n{ind}    return {exp_repr}\n"
            _add("add_early_return_popper", 3.5, body_ln, "".join(lines[: body_ln - 1]) + ins + "".join(lines[body_ln - 1 :]))

    # 5. ADD missing local variable binding above UnboundLocalError / NameError (`8efde605` shape)
    for vname, uln in unbound_errs:
        if not (1 <= uln <= len(lines)):
            continue
        # Find enclosing function and existing assignments/params
        enclosing: Optional[ast.FunctionDef] = None
        for fd in fn_map.values():
            if fd.lineno <= uln <= (fd.end_lineno or uln):
                enclosing = fd
        if enclosing is None:
            continue
        pnames = [a.arg for a in enclosing.args.args if a.arg not in ("self", "cls")]
        ind_line = lines[uln - 1]
        ind = ind_line[: len(ind_line) - len(ind_line.lstrip())]
        rhs_cands: List[str] = ["None", "''", "[]", "{}", "0", "False"]
        for pn in pnames:
            if vname != pn:
                rhs_cands.insert(0, f"{pn}.get({vname!r})" )
                rhs_cands.insert(0, f"getattr({pn}, {vname!r}, None)")
                if vname in pn or pn in vname:
                    rhs_cands.insert(0, pn)
        # Also mine sibling assignments to `vname` in same file!
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == vname:
                if getattr(n, "lineno", 0) != uln:
                    try:
                        rhs_cands.insert(0, ast.unparse(n.value))
                    except Exception:
                        pass
        for rhs in dict.fromkeys(rhs_cands):
            ins = f"{ind}{vname} = {rhs}\n"
            _add("add_missing_binding", 3.8, uln, "".join(lines[: uln - 1]) + ins + "".join(lines[uln - 1 :]))

    # 6. Bidirectional I/O hole synthesis bridge (reuses PR #7254 `synthesize_bidirectional_holes`)
    if fail_eq and len(out) < max_candidates:
        by_fn_io: Dict[str, List[Tuple[Any, Any]]] = {}
        for fn_nm, args_v, _, exp_v in fail_eq:
            if len(args_v) == 1:
                by_fn_io.setdefault(fn_nm, []).append((args_v[0], exp_v))
        for fn_nm, args_v, exp_v in pass_eq:
            if len(args_v) == 1 and fn_nm in by_fn_io:
                by_fn_io[fn_nm].append((args_v[0], exp_v))
        for fn_nm, io_pairs in by_fn_io.items():
            fdef = fn_map.get(fn_nm)
            if fdef is None or len(fdef.args.args) != 1 or len(io_pairs) < 2:
                continue
            try:
                from canonical.runtime.zero_weight_synthesis_v3 import synthesize_bidirectional_holes

                sres = synthesize_bidirectional_holes(fn_nm, fdef.args.args[0].arg, io_pairs[:8])
                if isinstance(sres, dict) and isinstance(sres.get("code"), str):
                    sl0, sl1 = fdef.lineno - 1, (fdef.end_lineno or fdef.lineno)
                    new_fn = sres["code"].rstrip() + "\n"
                    _add("bidirectional_hole_synth", 3.3, fdef.lineno, "".join(lines[:sl0]) + new_fn + "".join(lines[sl1:]) + ("" if trailing else ""))
            except Exception:
                pass

    out.sort(key=lambda x: -x[1])
    return out[:max_candidates]


# ---------------------------------------------------------------------------
# AR2: GRASP-Gated STAIR Hierarchical Continual Skill Compiler
#   STAIR (arXiv:2607.29658) + GRASP (arXiv:2605.29668) + OSWorld snapshots
#   Reuses TypedSlottedEGraph, BitwiseTsetlinRouter, BinaryHDCIndex!
# ---------------------------------------------------------------------------

class GraspStairSkillCompiler:
    """Bounded, versioned, regression-gated 3-level hierarchical skill library.

    Every skill is a 3-level STAIR trajectory tree:
      - `L0` (coarse strategy): `(error_kind, stmt_role)`
      - `L1` (mid localization/op plan): `(loc_mode, op_family, slotted_egraph_canon_key)`
      - `L2` (concrete executable rewrite): `(before_pat, after_pat, apply_fn_or_rule)`

    Every mutation (`ADD` / `REPLACE` / `REMOVE`) MUST pass the exact GRASP acceptance gate
    on a stratified held-out probe `(probe_fail, probe_pass)`:
        `(F(c) - F0) - (R(c) - R0) > 0  AND  R(c) <= R0`
    Eliminating revision churn via read-only versioned snapshots & rollback.
    """

    def __init__(self, *, max_skills: int = 128) -> None:
        from canonical.runtime.zero_weight_engines_v2 import BinaryHDCIndex
        from canonical.runtime.zero_weight_synthesis_v3 import BitwiseTsetlinRouter, TypedSlottedEGraph

        self.max_skills = max(4, int(max_skills))
        self.egraph = TypedSlottedEGraph()
        self.hdc = BinaryHDCIndex(n_words=8)
        self.router = BitwiseTsetlinRouter(n_features=16)
        self.skills: List[Dict[str, Any]] = []
        self.snapshots: List[List[Dict[str, Any]]] = []
        self.version: int = 0
        self.admitted_count: int = 0
        self.rejected_count: int = 0
        self.rollbacks_count: int = 0
        self._l0_index: Dict[str, List[str]] = {}
        self._l1_index: Dict[str, List[str]] = {}
        self._canon_cache: Dict[str, int] = {}

    def canonicalize_expr_slotted(self, code_snippet: str) -> str:
        """Normalize alpha-equivalent variable names via `TypedSlottedEGraph` slots (`$s0`, `$s1`, ...)."""
        try:
            node = ast.parse(code_snippet.strip(), mode="eval").body
        except SyntaxError:
            try:
                mod = ast.parse(code_snippet.strip())
                node = mod.body[0] if mod.body else mod
            except SyntaxError:
                return f"raw:{code_snippet.strip()[:48]}"
        slot_map: Dict[str, str] = {}

        def _intern(n: ast.AST) -> Tuple[int, str]:
            if isinstance(n, ast.Name):
                sl = slot_map.get(n.id)
                if sl is None:
                    sl = f"$s{len(slot_map)}"
                    slot_map[n.id] = sl
                return self.egraph.add(sl, ()), sl
            if isinstance(n, ast.Constant):
                lbl = f"K:{type(n.value).__name__}:{n.value!r}"
                return self.egraph.add(lbl, ()), lbl
            ch_ids: List[int] = []
            ch_txt: List[str] = []
            for ch in ast.iter_child_nodes(n):
                if isinstance(ch, ast.expr_context):
                    continue
                cid, ct = _intern(ch)
                ch_ids.append(cid)
                ch_txt.append(ct)
            head = type(n).__name__
            if isinstance(n, ast.Attribute):
                head = f"Attr.{n.attr}"
            eid = self.egraph.add(head, tuple(ch_ids))
            return eid, f"({head} {' '.join(ch_txt)})" if ch_txt else head

        eid, rep = _intern(node)
        root = self.egraph.find(eid)
        self._canon_cache[rep] = root
        return f"eg#{root}:{rep}"

    @staticmethod
    def _feature_bits(text: str) -> List[int]:
        low = text.lower()
        keys = (
            "assert", "type", "attr", "key", "index", "value", "none", "return",
            "raise", "if ", "for ", "lower", "strip", "get(", "isinstance", "len(",
        )
        return [1 if k in low else 0 for k in keys]

    def build_stair_skill(
        self,
        skill_id: str,
        *,
        error_kind: str,
        stmt_role: str,
        loc_mode: str,
        op_family: str,
        before_code: str,
        after_code: str,
        apply_fn: Optional[Callable[[str], Optional[str]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        l0 = f"{error_kind}:{stmt_role}"
        canon_b = self.canonicalize_expr_slotted(before_code)
        canon_a = self.canonicalize_expr_slotted(after_code)
        l1 = f"{loc_mode}:{op_family}:{canon_b}->{canon_a}"
        return {
            "id": skill_id,
            "l0_strategy": l0,
            "l1_plan": l1,
            "l2_concrete": {
                "before": before_code,
                "after": after_code,
                "op_family": op_family,
                "apply_fn": apply_fn,
            },
            "canon_before": canon_b,
            "canon_after": canon_a,
            "metadata": dict(metadata or {}),
            "hits": 0,
            "regressions": 0,
            "version_added": self.version + 1,
        }

    def snapshot(self) -> int:
        """Save read-only versioned snapshot for deterministic rollback."""
        self.snapshots.append(copy.copy(self.skills))
        return self.version

    def rollback(self) -> bool:
        if not self.snapshots:
            return False
        self.skills = self.snapshots.pop()
        self.rollbacks_count += 1
        self._rebuild_indices()
        return True

    def _rebuild_indices(self) -> None:
        self._l0_index.clear()
        self._l1_index.clear()
        for sk in self.skills:
            self._l0_index.setdefault(sk["l0_strategy"], []).append(sk["id"])
            self._l1_index.setdefault(sk["l1_plan"], []).append(sk["id"])

    def admit_with_grasp_gate(
        self,
        candidate: Dict[str, Any],
        probe_fail: Sequence[Any],
        probe_pass: Sequence[Any],
        eval_fn: Callable[[Sequence[Dict[str, Any]], Any], bool],
        *,
        regression_budget_slack: int = 0,
    ) -> Dict[str, Any]:
        """Exact GRASP acceptance gate (`arXiv:2605.29668`):
        Admit iff `(F(c) - F0) - (R(c) - R0) > 0` AND `R(c) <= R0 + regression_budget_slack`.
        """
        f0 = sum(1 for x in probe_fail if eval_fn(self.skills, x))
        r0 = sum(1 for x in probe_pass if not eval_fn(self.skills, x))

        # Bounded capacity: pair ADD with lowest-utility eviction if full
        trial = list(self.skills)
        evicted_id: Optional[str] = None
        if len(trial) >= self.max_skills:
            worst_i = min(range(len(trial)), key=lambda i: (trial[i]["hits"] - 2 * trial[i]["regressions"], i))
            evicted_id = trial.pop(worst_i)["id"]
        trial.append(candidate)

        fc = sum(1 for x in probe_fail if eval_fn(trial, x))
        rc = sum(1 for x in probe_pass if not eval_fn(trial, x))
        net_gain = (fc - f0) - (rc - r0)
        accepted = (net_gain > 0) and (rc <= r0 + regression_budget_slack)

        if accepted:
            self.snapshot()
            self.skills = trial
            self.version += 1
            self.admitted_count += 1
            self._rebuild_indices()
            desc = f"{candidate['l0_strategy']} {candidate['l1_plan']} {candidate['l2_concrete']['before']}"
            self.hdc.add(candidate["id"], desc, candidate)
            bits = self._feature_bits(desc)
            pos_i = [i for i, b in enumerate(bits) if b == 1][:4]
            if pos_i:
                self.router.add_clause(pos_i, (), polarity=1)
        else:
            self.rejected_count += 1

        return {
            "accepted": accepted,
            "skill_id": candidate["id"],
            "f0": f0,
            "fc": fc,
            "r0": r0,
            "rc": rc,
            "net_gain": net_gain,
            "evicted_id": evicted_id,
            "version": self.version,
            "library_size": len(self.skills),
        }

    def retrieve_hierarchical(
        self,
        *,
        query_code: str,
        error_kind: str = "",
        stmt_role: str = "",
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Retrieve across all 3 STAIR abstraction levels (exact L2 slotted -> L0 -> HDC)."""
        if not self.skills:
            return []
        q_canon = self.canonicalize_expr_slotted(query_code)
        q_l0 = f"{error_kind}:{stmt_role}" if (error_kind and stmt_role) else ""
        q_vote = self.router.vote(self._feature_bits(f"{q_l0} {query_code}"))
        hdc_scores: Dict[str, float] = {
            sid: float(sc) for sc, sid, _ in self.hdc.search(f"{q_l0} {query_code}", top_k=max(top_k * 2, 8))
        }
        scored: List[Tuple[float, Dict[str, Any]]] = []
        for sk in self.skills:
            sc = hdc_scores.get(sk["id"], 0.0)
            if sk["canon_before"] == q_canon:
                sc += 5.0
            if q_l0 and sk["l0_strategy"] == q_l0:
                sc += 2.0
            sc += 0.1 * min(sk["hits"], 20) + (0.05 if q_vote > 0 else 0.0)
            scored.append((sc, sk))
        scored.sort(key=lambda x: -x[0])
        return [sk for _, sk in scored[:top_k]]

    def stats(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "library_size": len(self.skills),
            "admitted": self.admitted_count,
            "rejected": self.rejected_count,
            "rollbacks": self.rollbacks_count,
            "l0_buckets": len(self._l0_index),
            "l1_plans": len(self._l1_index),
            "slotted_canon_entries": len(self._canon_cache),
            "weights": 0,
        }


# ---------------------------------------------------------------------------
# AR3: Unified World Bridges (C99 glyph hash, TTTDfaLearner, Doc Action Grammar)
# ---------------------------------------------------------------------------

def hash_rgb_tile_c99(
    flat_u32: Any, h: int, w: int, r0: int, c0: int, r1: int, c1: int, lib: Any = None
) -> Optional[int]:
    """Hash a textured RGB sprite sub-tile via PR #7254 C99 `cc_glyph_hash_u64`."""
    try:
        if lib is None:
            from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib

            lib = load_fast_c_lib()
        if lib is not None and hasattr(lib, "cc_glyph_hash_u64"):
            return int(lib.cc_glyph_hash_u64(flat_u32, h, w, r0, c0, r1, c1))
    except Exception:
        return None
    return None


def detect_textured_tile_grid(
    rgb_frame: Sequence[Sequence[Sequence[int]]],
    *,
    quantize_shift: int = 4,
    candidate_sizes: Sequence[int] = (8, 6, 5, 4, 3, 2),
    palette: Optional[Dict[Any, str]] = None,
) -> Optional[Tuple[Tuple[Tuple[str, ...], ...], int]]:
    """Lift textured (multi-color) k x k sprite RGB frames into a low-entropy discrete grid.

    Uses PR #7254 C99 `cc_glyph_hash_u64` (`_core_fast.c`) when available; picks the largest
    clean divisor k where total unique sprite hashes is much smaller than tile count (`<= 35%`).
    """
    import ctypes

    h = len(rgb_frame)
    w = len(rgb_frame[0]) if h else 0
    if h < 8 or w < 8:
        return None
    shift = max(0, min(6, int(quantize_shift)))
    pal = palette if palette is not None else {}

    lib = None
    try:
        from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib

        lib = load_fast_c_lib()
    except Exception:
        lib = None

    use_c99 = lib is not None and hasattr(lib, "cc_glyph_hash_u64")
    flat_arr = None
    if use_c99:
        vals: List[int] = []
        for r in range(h):
            rrow = rgb_frame[r]
            for c in range(w):
                px = rrow[c]
                vals.append(((int(px[0]) >> shift) << 16) | ((int(px[1]) >> shift) << 8) | (int(px[2]) >> shift))
        flat_arr = (ctypes.c_uint32 * len(vals))(*vals)

    best: Optional[Tuple[float, int, List[List[Any]]]] = None
    for k in candidate_sizes:
        if h % k != 0 or w % k != 0:
            continue
        gh, gw = h // k, w // k
        if gh < 3 or gw < 3:
            continue
        n_tiles = gh * gw
        raw_grid: List[List[Any]] = []
        uniq: Set[Any] = set()
        for tr in range(gh):
            r0, r1 = tr * k, (tr + 1) * k - 1
            row_h: List[Any] = []
            for tc in range(gw):
                c0, c1 = tc * k, (tc + 1) * k - 1
                # Build exact position-preserving tile signature (paired with C99 glyph hash)
                sig_bytes = tuple(
                    (
                        int(rgb_frame[r][c][0]) >> shift,
                        int(rgb_frame[r][c][1]) >> shift,
                        int(rgb_frame[r][c][2]) >> shift,
                    )
                    for r in range(r0, r1 + 1)
                    for c in range(c0, c1 + 1)
                )
                ghash = hash_rgb_tile_c99(flat_arr, h, w, r0, c0, r1, c1, lib=lib) if use_c99 else None
                key = ("T", k, ghash, hash(sig_bytes), sig_bytes[0], sig_bytes[-1])
                uniq.add(key)
                row_h.append(key)
            raw_grid.append(row_h)
        ratio = len(uniq) / float(n_tiles)
        # Textured tiled worlds reuse far fewer distinct sprites than total tiles
        if len(uniq) <= min(24, max(6, int(n_tiles * 0.40))):
            if best is None or ratio < best[0] - 0.05:
                best = (ratio, k, raw_grid)

    if best is None:
        return None
    _, chosen_k, raw_grid = best
    # Map stable cross-frame keys to tokens deterministically
    for r in raw_grid:
        for key in r:
            if key not in pal:
                pal[key] = f"S{len(pal)}"
    out_g = tuple(tuple(pal[key] for key in r) for r in raw_grid)
    return out_g, chosen_k


def learn_latent_dfa_ttt(
    alphabet: Sequence[str],
    membership_oracle: Callable[[Tuple[str, ...]], bool],
    test_words: Sequence[Tuple[str, ...]] = (),
    *,
    max_len: int = 4,
) -> Dict[str, Any]:
    """Induce minimal latent-state DFA via PR #7254 `TTTDfaLearner` (0 weights, $0.00)."""
    from canonical.runtime.zero_weight_engines_v2 import TTTDfaLearner

    alpha = list(alphabet)
    probe_words: List[Tuple[str, ...]] = list(test_words)
    if not probe_words:
        from itertools import product

        for ln in range(max_len + 1):
            for w in product(alpha, repeat=ln):
                probe_words.append(w)
                if len(probe_words) >= 512:
                    break
            if len(probe_words) >= 512:
                break

    def _eq(dfa: Any) -> Optional[Tuple[str, ...]]:
        for w in probe_words:
            if bool(dfa.accepts(w)) != bool(membership_oracle(w)):
                return w
        return None

    learner = TTTDfaLearner(alpha)
    dfa = learner.learn(membership_oracle, _eq)
    trans = getattr(dfa, "transitions", {}) or {}
    if trans and isinstance(next(iter(trans.keys())), tuple):
        states_set = {k[0] for k in trans.keys()} | set(trans.values())
        n_states = len(states_set)
    else:
        n_states = len(getattr(dfa, "states", ()) or trans)
    return {
        "n_states": n_states,
        "n_transitions": len(trans),
        "accepting_states": len(getattr(dfa, "accepting", ()) or ()),
        "dfa": dfa,
        "probe_words_checked": len(probe_words),
        "weights": 0,
    }


def compile_guide_to_action_grammar(page_text: str, *, page_name: str = "cmd") -> Dict[str, Any]:
    """Compile a CLI `--help`/manpage/API guide JIT into a typed action grammar.

    Directly activates dormant `canonical/tools/the_guide_is_an_action_grammar_v1.py` (2,534L).
    """
    from canonical.tools import the_guide_is_an_action_grammar_v1 as guide_mod

    synopsis = guide_mod.parse_synopsis(page_text)
    options = guide_mod.parse_declared_options(page_text)
    syn_dict = synopsis if isinstance(synopsis, dict) else {"description": str(synopsis)}
    declared_dict = options if isinstance(options, dict) else {}
    page_obj = {
        "name": page_name,
        "synopsis": syn_dict,
        "declared": declared_dict,
        "text": page_text,
    }
    verbs = guide_mod.verbs_of_page(page_obj)
    return {
        "page": page_name,
        "synopsis": synopsis,
        "options": list(declared_dict.keys()) if declared_dict else (list(options) if isinstance(options, (list, tuple, set)) else options),
        "verbs": sorted(verbs) if isinstance(verbs, (set, frozenset)) else list(verbs),
        "option_count": len(options) if hasattr(options, "__len__") else 0,
        "weights": 0,
    }
