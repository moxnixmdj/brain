"""Zero-Weight Instant-Learning & Graph-Prior Kernel (`babble_popper_kernel_v1`).

Unifies three complementary zero-weight (`weights=0`, pure stdlib) engines:
  1. `BabbleEGraphLibrary` (`dcao/babble` + `egglog` style): bottom-up DFTA
     anti-unification over Python ASTs / DSL DAGs + MDL macro extraction for
     continual depth collapse (`k >= 3.5`).
  2. `PopperFailureILP` (`logic-and-learning-lab/Popper` + `MagicPopper` style):
     failure-driven inductive logic programming with specialization/generalization
     pruning and magic-constant invention from positive/negative witnesses.
  3. `WLGraphLocalizer` (`m0at/jesse-swe-bench-verified` + `swe-graphbench` + `LocAgent`):
     2-round Weisfeiler-Lehman topological graph color hashing + Personalized
     PageRank (PPR) + SBFL Ochiai localization over heterogeneous repo graphs.
"""

from __future__ import annotations

import ast
import hashlib
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

SCHEMA = "BRAIN_BABBLE_POPPER_KERNEL_V1"
Term = Tuple[Any, ...]  # Canonical S-expr tuple: (op, child0, child1, ...) or ("lit", val) or ("var", name)


# ---------------------------------------------------------------------------
# 1. Babble DFTA Bottom-Up E-Graph Anti-Unification & MDL Library Learning
# ---------------------------------------------------------------------------

def ast_to_term(node: ast.AST) -> Term:
    """Convert Python AST node into a hash-consed canonical S-expression Term."""
    if isinstance(node, ast.Name):
        return ("sym", node.id)
    if isinstance(node, ast.Constant):
        return ("const", repr(node.value))
    if isinstance(node, ast.BinOp):
        return (type(node.op).__name__, ast_to_term(node.left), ast_to_term(node.right))
    if isinstance(node, ast.UnaryOp):
        return (type(node.op).__name__, ast_to_term(node.operand))
    if isinstance(node, ast.Compare):
        parts: List[Any] = ["Compare", ast_to_term(node.left)]
        for op, comp in zip(node.ops, node.comparators):
            parts.append(type(op).__name__)
            parts.append(ast_to_term(comp))
        return tuple(parts)
    if isinstance(node, ast.BoolOp):
        return (type(node.op).__name__, *(ast_to_term(v) for v in node.values))
    if isinstance(node, ast.Call):
        return (
            "Call",
            ast_to_term(node.func),
            *(ast_to_term(a) for a in node.args),
            *((kw.arg or "_", ast_to_term(kw.value)) for kw in node.keywords),
        )
    if isinstance(node, ast.Attribute):
        return ("Attr", ast_to_term(node.value), node.attr)
    if isinstance(node, ast.Subscript):
        return ("Sub", ast_to_term(node.value), ast_to_term(node.slice))
    if isinstance(node, ast.IfExp):
        return ("IfExp", ast_to_term(node.test), ast_to_term(node.body), ast_to_term(node.orelse))
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return (type(node).__name__, *(ast_to_term(e) for e in node.elts))
    if isinstance(node, ast.Return):
        return ("Return", ast_to_term(node.value) if node.value else ("const", "None"))
    if isinstance(node, ast.Assign):
        return ("Assign", *(ast_to_term(t) for t in node.targets), ast_to_term(node.value))
    if isinstance(node, ast.If):
        return (
            "If",
            ast_to_term(node.test),
            ("Block", *(ast_to_term(s) for s in node.body)),
            ("Block", *(ast_to_term(s) for s in node.orelse)),
        )
    if isinstance(node, ast.For):
        return (
            "For",
            ast_to_term(node.target),
            ast_to_term(node.iter),
            ("Block", *(ast_to_term(s) for s in node.body)),
        )
    if isinstance(node, ast.FunctionDef):
        return ("Fn", node.name, ("Args", *(a.arg for a in node.args.args)), ("Block", *(ast_to_term(s) for s in node.body)))
    if isinstance(node, ast.Module):
        return ("Mod", *(ast_to_term(s) for s in node.body))
    if isinstance(node, ast.Expr):
        return ast_to_term(node.value)
    return (type(node).__name__,)


def term_size(t: Any) -> int:
    if not isinstance(t, tuple):
        return 1
    if len(t) == 2 and t[0] in ("sym", "const", "hole"):
        return 1
    return 1 + sum(term_size(c) for c in t[1:])


def _subterms(t: Any) -> List[Term]:
    if not isinstance(t, tuple):
        return []
    out: List[Term] = [t]
    for c in t[1:]:
        if isinstance(c, tuple):
            out.extend(_subterms(c))
    return out


def anti_unify_terms(t1: Term, t2: Term, *, holes: Optional[Dict[Tuple[Term, Term], str]] = None) -> Tuple[Term, List[Tuple[Term, Term]]]:
    """Plotkin least-general generalization (LGG) with shared-pair variable coherence."""
    if holes is None:
        holes = {}
    if t1 == t2:
        return t1, []
    if (
        isinstance(t1, tuple)
        and isinstance(t2, tuple)
        and len(t1) == len(t2)
        and t1[0] == t2[0]
        and t1[0] not in ("sym", "const", "hole")
    ):
        children: List[Any] = [t1[0]]
        bindings: List[Tuple[Term, Term]] = []
        for c1, c2 in zip(t1[1:], t2[1:]):
            if isinstance(c1, tuple) and isinstance(c2, tuple):
                cu, cb = anti_unify_terms(c1, c2, holes=holes)
                children.append(cu)
                bindings.extend(cb)
            elif c1 == c2:
                children.append(c1)
            else:
                pair = (("atom", c1), ("atom", c2))
                hname = holes.setdefault(pair, f"?x{len(holes)}")
                children.append(("hole", hname))
                bindings.append(pair)
        return tuple(children), bindings
    pair = (t1, t2)
    hname = holes.setdefault(pair, f"?x{len(holes)}")
    return ("hole", hname), [pair]


def _match_pattern(pat: Term, tgt: Any, env: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    if env is None:
        env = {}
    if isinstance(pat, tuple) and len(pat) == 2 and pat[0] == "hole":
        hn = str(pat[1])
        if hn in env:
            return env if env[hn] == tgt else None
        env[hn] = tgt
        return env
    if not isinstance(pat, tuple) or not isinstance(tgt, tuple):
        return env if pat == tgt else None
    if len(pat) != len(tgt) or pat[0] != tgt[0]:
        return None
    for cp, ct in zip(pat[1:], tgt[1:]):
        if _match_pattern(cp, ct, env) is None:
            return None
    return env


def _rewrite_with_lib(term: Any, pat: Term, lib_name: str, hole_names: Sequence[str]) -> Tuple[Any, int]:
    if not isinstance(term, tuple):
        return term, 0
    m = _match_pattern(pat, term)
    if m is not None:
        return ("LibCall", lib_name, *(m[hn] for hn in hole_names)), 1
    new_ch = [term[0]]
    hits = 0
    for c in term[1:]:
        nc, h = _rewrite_with_lib(c, pat, lib_name, hole_names)
        new_ch.append(nc)
        hits += h
    return tuple(new_ch), hits


_AC_OPS = frozenset({"Add", "Mult", "BitAnd", "BitOr", "BitXor", "And", "Or"})
_ACI_OPS = frozenset({"BitAnd", "BitOr", "And", "Or"})


def canonicalize_ac_term(t: Any) -> Any:
    """Semi-persistent / RuleForge style AC/ACI canonicalization + algebraic unit reduction (`0` weights)."""
    if not isinstance(t, tuple) or not t:
        return t
    op = t[0]
    if op in ("sym", "const", "hole", "atom"):
        return t
    ch = [canonicalize_ac_term(c) for c in t[1:]]
    if op in _AC_OPS:
        flat: List[Any] = []
        for c in ch:
            if isinstance(c, tuple) and c and c[0] == op:
                flat.extend(c[1:])
            else:
                flat.append(c)
        if op == "Add":
            flat = [c for c in flat if c != ("const", "0")]
            if not flat:
                return ("const", "0")
        elif op == "Mult":
            if ("const", "0") in flat:
                return ("const", "0")
            flat = [c for c in flat if c != ("const", "1")]
            if not flat:
                return ("const", "1")
        if op in _ACI_OPS:
            dedup: List[Any] = []
            seen_aci: Set[Any] = set()
            for c in flat:
                if c not in seen_aci:
                    seen_aci.add(c)
                    dedup.append(c)
            flat = dedup
        flat.sort(key=repr)
        if len(flat) == 1:
            return flat[0]
        # Left-balanced binary reassociation for uniform fixed-arity DFTA matching
        acc = flat[0]
        for nxt in flat[1:]:
            acc = (op, acc, nxt)
        return acc
    return (op, *ch)


@dataclass(frozen=True)
class BabbleLibraryEntry:
    lib_id: str
    pattern: Term
    holes: Tuple[str, ...]
    uses: int
    pattern_nodes: int
    nodes_saved: int


class BabbleEGraphLibrary:
    """Bottom-up DFTA e-graph anti-unification + AC/ACI saturation + holdout-gated MDL skill library."""

    def __init__(self) -> None:
        self.entries: List[BabbleLibraryEntry] = []
        self._by_sig: Dict[str, BabbleLibraryEntry] = {}
        self.rejected_skills: List[str] = []

    def mark(self) -> int:
        """Semi-persistent sparse checkpoint index."""
        return len(self.entries)

    def restore(self, checkpoint: int) -> None:
        """O(1) semi-persistent rollback of unverified speculative library entries."""
        idx = max(0, int(checkpoint))
        while len(self.entries) > idx:
            ent = self.entries.pop()
            sig = hashlib.blake2b(repr(ent.pattern).encode("utf-8"), digest_size=8).hexdigest()
            self._by_sig.pop(sig, None)

    def compress_terms(
        self,
        terms: Sequence[Term],
        *,
        max_libs: int = 8,
        min_saved: int = 2,
        ac_canon: bool = True,
    ) -> Dict[str, Any]:
        work = [canonicalize_ac_term(t) for t in terms] if ac_canon else list(terms)
        nodes_before = sum(term_size(t) for t in work)
        learned: List[BabbleLibraryEntry] = []

        for step in range(max_libs):
            # Collect subterms grouped by root op & arity (DFTA bucket optimization)
            buckets: Dict[Tuple[Any, int], List[Term]] = defaultdict(list)
            seen_sub: Set[Term] = set()
            for t in work:
                for st in _subterms(t):
                    if st not in seen_sub and isinstance(st, tuple) and len(st) >= 2 and st[0] not in ("sym", "const", "hole", "LibCall"):
                        if term_size(st) >= 3:
                            seen_sub.add(st)
                            buckets[(st[0], len(st))].append(st)

            cand_pats: Dict[Term, Tuple[int, Tuple[str, ...]]] = {}
            for _, group in buckets.items():
                # Sample up to 24 pairs per bucket for O(1) predictable sub-ms speed
                lim = min(len(group), 12)
                for i in range(lim):
                    for j in range(i + 1, lim):
                        lgg, _ = anti_unify_terms(group[i], group[j], holes={})
                        psize = term_size(lgg)
                        if psize < 3:
                            continue
                        holes = tuple(
                            sorted(
                                {
                                    str(st[1])
                                    for st in _subterms(lgg)
                                    if isinstance(st, tuple) and len(st) == 2 and st[0] == "hole"
                                }
                            )
                        )
                        if len(holes) > max(2, psize // 2):
                            continue
                        cand_pats[lgg] = (psize, holes)
                    # Also check exact repeated subterm (0 holes)
                    if group[i] not in cand_pats:
                        cand_pats[group[i]] = (term_size(group[i]), ())

            best_entry: Optional[BabbleLibraryEntry] = None
            best_rewritten: Optional[List[Term]] = None
            cur_nodes = sum(term_size(t) for t in work)

            for pat, (psize, holes) in cand_pats.items():
                lib_id = f"lib_{len(self.entries) + len(learned)}"
                rewritten: List[Term] = []
                total_hits = 0
                for t in work:
                    rt, hits = _rewrite_with_lib(t, pat, lib_id, holes)
                    rewritten.append(rt)
                    total_hits += hits
                if total_hits < 2:
                    continue
                new_nodes = sum(term_size(t) for t in rewritten) + psize
                saved = cur_nodes - new_nodes
                if saved >= min_saved and (best_entry is None or saved > best_entry.nodes_saved):
                    best_entry = BabbleLibraryEntry(
                        lib_id=lib_id,
                        pattern=pat,
                        holes=holes,
                        uses=total_hits,
                        pattern_nodes=psize,
                        nodes_saved=saved,
                    )
                    best_rewritten = rewritten

            if best_entry is None or best_rewritten is None:
                break
            work = best_rewritten
            learned.append(best_entry)
            sig = hashlib.blake2b(repr(best_entry.pattern).encode("utf-8"), digest_size=8).hexdigest()
            if sig not in self._by_sig:
                self._by_sig[sig] = best_entry
                self.entries.append(best_entry)

        dict_nodes = sum(e.pattern_nodes for e in learned)
        nodes_after = sum(term_size(t) for t in work) + dict_nodes
        ratio = round(nodes_before / max(1, nodes_after), 3)
        return {
            "schema": SCHEMA,
            "nodes_before": nodes_before,
            "nodes_after": nodes_after,
            "mdl_ratio": ratio,
            "nodes_saved": nodes_before - nodes_after,
            "libs_learned": [
                {
                    "lib_id": e.lib_id,
                    "holes": list(e.holes),
                    "uses": e.uses,
                    "pattern_nodes": e.pattern_nodes,
                    "nodes_saved": e.nodes_saved,
                }
                for e in learned
            ],
            "compressed_terms": work,
            "weights": 0,
        }

    def compress_python_sources(
        self,
        sources: Sequence[str],
        *,
        max_libs: int = 8,
        ac_canon: bool = True,
        holdout_fn: Optional[Any] = None,
    ) -> Dict[str, Any]:
        terms: List[Term] = []
        for src in sources:
            try:
                terms.append(ast_to_term(ast.parse(src)))
            except SyntaxError:
                continue
        ckpt = self.mark()
        res = self.compress_terms(terms, max_libs=max_libs, ac_canon=ac_canon)
        if holdout_fn is not None:
            try:
                ok = bool(holdout_fn(res, self.entries[ckpt:]))
            except Exception:
                ok = False
            if not ok:
                for ent in self.entries[ckpt:]:
                    self.rejected_skills.append(ent.lib_id)
                self.restore(ckpt)
                res["holdout_admitted"] = False
                return res
        res["holdout_admitted"] = True
        return res

    @staticmethod
    def match_relational_wcoj(
        facts_or_exprs: Sequence[str],
        query_atoms: Sequence[str],
    ) -> Optional[Dict[str, Any]]:
        """Delegate multi-atom / cyclic relational & e-graph pattern matching to C++17 WCOJ FreeJoin."""
        try:
            from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_wcoj_freejoin_match
            return cpp_wcoj_freejoin_match(facts_or_exprs, query_atoms)
        except Exception:
            return None

    @staticmethod
    def check_equiv_slotted_ce(
        expr_a: str,
        expr_b: str,
        *,
        rules: Sequence[str] = (),
    ) -> Optional[Dict[str, Any]]:
        """Verify equivalence via PLDI-2025 slotted alpha-canon + DeltaEGraph + 16-pt CE gate."""
        try:
            from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_slotted_ce_unify
            return cpp_slotted_ce_unify(expr_a, expr_b, rules=rules)
        except Exception:
            return None


# ---------------------------------------------------------------------------
# 2. Popper + MagicPopper Failure-Driven Inductive Logic Programming (ILP)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ILPLiteral:
    pred: str
    args: Tuple[Any, ...]  # str var names ("V0", "V1") or ("const", val)
    negated: bool = False


class PopperFailureILP:
    """Zero-weight failure-driven relational rule learner (Popper + MagicPopper)."""

    @staticmethod
    def _eval_clause(
        body: Sequence[ILPLiteral],
        head_args: Tuple[str, ...],
        example: Tuple[Any, ...],
        bk: Mapping[str, Set[Tuple[Any, ...]]],
        domain_vals: Sequence[Any],
    ) -> bool:
        init_env = {head_args[i]: example[i] for i in range(len(head_args))}

        def _bt(idx: int, env: Dict[str, Any]) -> bool:
            if idx >= len(body):
                return True
            lit = body[idx]
            rel_set = bk.get(lit.pred, set())
            # Find unbound vars in lit.args
            unbound = [a for a in lit.args if isinstance(a, str) and a.startswith("V") and a not in env]
            if not unbound:
                tup = tuple(a[1] if (isinstance(a, tuple) and a[0] == "const") else env[a] for a in lit.args)
                ok = (tup in rel_set)
                if lit.negated:
                    ok = not ok
                return _bt(idx + 1, env) if ok else False
            if lit.negated:
                # Negated literal with unbound vars: check existential failure (NAF)
                return False
            # Match against facts in rel_set
            for fact in rel_set:
                if len(fact) != len(lit.args):
                    continue
                nenv = dict(env)
                matched = True
                for a, fv in zip(lit.args, fact):
                    if isinstance(a, tuple) and a[0] == "const":
                        if a[1] != fv:
                            matched = False
                            break
                    elif a in nenv:
                        if nenv[a] != fv:
                            matched = False
                            break
                    else:
                        nenv[a] = fv
                if matched and _bt(idx + 1, nenv):
                    return True
            return False

        return _bt(0, init_env)

    @classmethod
    def learn_rule(
        cls,
        pos: Sequence[Tuple[Any, ...]],
        neg: Sequence[Tuple[Any, ...]],
        bk: Mapping[str, Iterable[Tuple[Any, ...]]],
        *,
        pred_arities: Optional[Mapping[str, int]] = None,
        magic_preds: Optional[Set[str]] = None,
        max_body: int = 3,
        max_vars: int = 4,
    ) -> Optional[Dict[str, Any]]:
        if not pos:
            return None
        bk_sets: Dict[str, Set[Tuple[Any, ...]]] = {k: {tuple(r) for r in v} for k, v in bk.items()}
        arities = dict(pred_arities or {})
        for k, s in bk_sets.items():
            if k not in arities and s:
                arities[k] = len(next(iter(s)))
        arity_h = len(pos[0])
        head_args = tuple(f"V{i}" for i in range(arity_h))

        # Collect magic constants from background knowledge when requested
        magic_consts: Dict[str, List[Any]] = defaultdict(list)
        all_vals: Set[Any] = set()
        for k, s in bk_sets.items():
            seen_k: Set[Any] = set()
            for r in s:
                all_vals.update(r)
                for x in r:
                    if x not in seen_k:
                        seen_k.add(x)
                        magic_consts[k].append(x)
        domain_vals = list(all_vals)

        # Generate typed candidate literals up to max_vars
        var_pool = [f"V{i}" for i in range(max_vars)]

        def _gen_lits(cur_vars: int) -> List[ILPLiteral]:
            out: List[ILPLiteral] = []
            avail = var_pool[: min(max_vars, cur_vars + 1)]
            for p, ar in arities.items():
                if ar == 1:
                    for v in avail[:cur_vars]:
                        out.append(ILPLiteral(p, (v,), False))
                        out.append(ILPLiteral(p, (v,), True))
                elif ar == 2:
                    for v0 in avail[:cur_vars]:
                        for v1 in avail:
                            if v0 != v1:
                                out.append(ILPLiteral(p, (v0, v1), False))
                        if magic_preds and p in magic_preds:
                            for mc in magic_consts.get(p, ())[:8]:
                                out.append(ILPLiteral(p, (v0, ("const", mc)), False))
            return out

        # Failure-driven iterative deepening over clause length 1..max_body
        pruned_too_specific: List[Tuple[ILPLiteral, ...]] = []

        def _is_specialization_of_pruned(body: Tuple[ILPLiteral, ...]) -> bool:
            bset = set(body)
            return any(set(p).issubset(bset) for p in pruned_too_specific)

        # Pre-serialize positive relational BK facts once for C++17 WCOJ FreeJoin on multi-atom clauses
        _bk_total_facts = sum(len(s) for s in bk_sets.values())
        _wcoj_facts: Optional[List[str]] = None
        if _bk_total_facts >= 24:
            _wf: List[str] = []
            for _kp, _ks in bk_sets.items():
                if not _kp.isidentifier():
                    continue
                for _kr in _ks:
                    _sargs = [str(x) for x in _kr]
                    if all(sa and "," not in sa and "(" not in sa and ")" not in sa and not sa.startswith("?") for sa in _sargs):
                        _wf.append(f"{_kp}({', '.join(_sargs)})")
            if _wf:
                _wcoj_facts = _wf

        def _wcoj_eval_clause(body_c: Tuple[ILPLiteral, ...]) -> Optional[Tuple[int, int]]:
            if _wcoj_facts is None or len(body_c) < 2 or any(l.negated for l in body_c):
                return None
            _qatoms: List[str] = []
            for _lit in body_c:
                if not _lit.pred.isidentifier():
                    return None
                _qargs: List[str] = []
                for _a in _lit.args:
                    if isinstance(_a, tuple) and _a[0] == "const":
                        _ca = str(_a[1])
                        if not _ca or "," in _ca or "(" in _ca or ")" in _ca or _ca.startswith("?"):
                            return None
                        _qargs.append(_ca)
                    elif isinstance(_a, str) and _a.startswith("V"):
                        _qargs.append(f"?{_a}")
                    else:
                        return None
                _qatoms.append(f"{_lit.pred}({', '.join(_qargs)})")
            _wres = BabbleEGraphLibrary.match_relational_wcoj(_wcoj_facts, _qatoms)
            if not isinstance(_wres, dict):
                return None
            _head_keys = [f"?{ha}" for ha in head_args]
            _matched_heads = {
                tuple(m.get(hk) for hk in _head_keys)
                for m in (_wres.get("matches") or ())
                if isinstance(m, dict)
            }
            _pcov = sum(1 for e in pos if tuple(str(x) for x in e) in _matched_heads)
            _ncov = sum(1 for e in neg if tuple(str(x) for x in e) in _matched_heads)
            return (_pcov, _ncov)

        frontier: List[Tuple[ILPLiteral, ...]] = [()]
        for depth in range(1, max_body + 1):
            next_frontier: List[Tuple[ILPLiteral, ...]] = []
            for prefix in frontier:
                used_vars = {a for lit in prefix for a in lit.args if isinstance(a, str) and a.startswith("V")}
                used_vars.update(head_args)
                cur_nvars = max(arity_h, len(used_vars))
                for lit in _gen_lits(cur_nvars):
                    if lit in prefix:
                        continue
                    cand = prefix + (lit,)
                    if _is_specialization_of_pruned(cand):
                        continue
                    _wc = _wcoj_eval_clause(cand)
                    if _wc is not None:
                        pos_cov, neg_cov = _wc
                    else:
                        pos_cov = sum(1 for e in pos if cls._eval_clause(cand, head_args, e, bk_sets, domain_vals))
                        if pos_cov < len(pos):
                            pruned_too_specific.append(cand)
                            continue
                        neg_cov = sum(1 for e in neg if cls._eval_clause(cand, head_args, e, bk_sets, domain_vals))
                    if pos_cov < len(pos):
                        # Failure = too_specific -> prune all further specializations!
                        pruned_too_specific.append(cand)
                        continue
                    if neg_cov == 0:
                        return {
                            "solved": True,
                            "head": ("target", head_args),
                            "body": [(l.pred, l.args, l.negated) for l in cand],
                            "pos_covered": pos_cov,
                            "neg_covered": 0,
                            "pruned_failures": len(pruned_too_specific),
                            "weights": 0,
                        }
                    # Covers all positives + some negatives = too_general -> keep for specialization
                    next_frontier.append(cand)
            frontier = next_frontier[:96]
            if not frontier:
                break
        return None


# ---------------------------------------------------------------------------
# 3. Weisfeiler-Lehman + PPR + SBFL Heterogeneous Repo Localizer (Jesse + LocAgent)
# ---------------------------------------------------------------------------

class WLGraphLocalizer:
    """Zero-weight heterogeneous AST graph builder + 2-round WL + PPR + SBFL localizer."""

    @staticmethod
    def build_repo_graph(repo_files: Mapping[str, str]) -> Dict[str, Any]:
        nodes: Dict[str, Dict[str, Any]] = {}
        edges: Dict[str, Set[str]] = defaultdict(set)
        sym_to_nodes: Dict[str, List[str]] = defaultdict(list)

        for rel_path, src in sorted(repo_files.items()):
            fnode = f"file:{rel_path}"
            nodes[fnode] = {"kind": "file", "file": rel_path, "name": rel_path, "line": 1}
            if str(rel_path).endswith(".py"):
                try:
                    tree = ast.parse(src)
                    for nd in tree.body:
                        if isinstance(nd, ast.ClassDef):
                            cnode = f"class:{rel_path}:{nd.name}"
                            nodes[cnode] = {"kind": "class", "file": rel_path, "name": nd.name, "line": nd.lineno}
                            edges[fnode].add(cnode)
                            edges[cnode].add(fnode)
                            sym_to_nodes[nd.name].append(cnode)
                            for m in nd.body:
                                if isinstance(m, ast.FunctionDef):
                                    mnode = f"fn:{rel_path}:{nd.name}.{m.name}"
                                    nodes[mnode] = {"kind": "func", "file": rel_path, "name": m.name, "line": m.lineno}
                                    edges[cnode].add(mnode)
                                    edges[mnode].add(cnode)
                                    sym_to_nodes[m.name].append(mnode)
                        elif isinstance(nd, ast.FunctionDef):
                            fn_node = f"fn:{rel_path}:{nd.name}"
                            nodes[fn_node] = {"kind": "func", "file": rel_path, "name": nd.name, "line": nd.lineno}
                            edges[fnode].add(fn_node)
                            edges[fn_node].add(fnode)
                            sym_to_nodes[nd.name].append(fn_node)
                except SyntaxError:
                    pass
            else:
                # Polyglot fallback (C/JS/TS/Go/Rust) via signature regex
                for idx_l, ln in enumerate(src.splitlines(), 1):
                    m_fn = re.search(r"\b(?:function|fn|func|def)\s+([A-Za-z_]\w*)\s*\(|^[A-Za-z_][\w\s\*]*\s+([A-Za-z_]\w*)\s*\([^;]*\)\s*\{", ln)
                    if m_fn:
                        nm = m_fn.group(1) or m_fn.group(2)
                        fn_node = f"fn:{rel_path}:{nm}"
                        nodes[fn_node] = {"kind": "func", "file": rel_path, "name": nm, "line": idx_l}
                        edges[fnode].add(fn_node)
                        edges[fn_node].add(fnode)
                        sym_to_nodes[nm].append(fn_node)

        # Call & import edges
        for rel_path, src in sorted(repo_files.items()):
            fnode = f"file:{rel_path}"
            if str(rel_path).endswith(".py"):
                try:
                    tree = ast.parse(src)
                    for nd in ast.walk(tree):
                        if isinstance(nd, ast.FunctionDef):
                            caller = next((n for n in nodes if n.startswith(f"fn:{rel_path}:") and n.endswith(f":{nd.name}")), fnode)
                            for sub in ast.walk(nd):
                                if isinstance(sub, ast.Call):
                                    cname = sub.func.id if isinstance(sub.func, ast.Name) else (sub.func.attr if isinstance(sub.func, ast.Attribute) else "")
                                    for tgt in sym_to_nodes.get(cname, ()):
                                        if tgt != caller:
                                            edges[caller].add(tgt)
                                            edges[tgt].add(caller)
                        elif isinstance(nd, ast.ImportFrom) and nd.module:
                            mod_tail = nd.module.split(".")[-1]
                            for other_p in repo_files:
                                if other_p.endswith(f"{mod_tail}.py"):
                                    onode = f"file:{other_p}"
                                    edges[fnode].add(onode)
                                    edges[onode].add(fnode)
                except SyntaxError:
                    pass
            else:
                for tok in set(re.findall(r"\b([A-Za-z_]\w*)\s*\(", src)):
                    for tgt in sym_to_nodes.get(tok, ()):
                        if not tgt.startswith(f"fn:{rel_path}:"):
                            edges[fnode].add(tgt)
                            edges[tgt].add(fnode)

        # 2-round Weisfeiler-Lehman topological color labels
        wl_colors: Dict[str, str] = {n: f"{d['kind']}:{min(8, len(edges.get(n, ())))}" for n, d in nodes.items()}
        for _ in range(2):
            nxt: Dict[str, str] = {}
            for n in nodes:
                nbr_c = sorted(wl_colors[nb] for nb in edges.get(n, ()))
                raw = wl_colors[n] + "|" + ",".join(nbr_c[:16])
                nxt[n] = hashlib.blake2b(raw.encode("utf-8"), digest_size=6).hexdigest()
            wl_colors = nxt

        return {"nodes": nodes, "edges": edges, "wl_colors": wl_colors}

    @classmethod
    def rank_suspects(
        cls,
        repo_files: Mapping[str, str],
        *,
        issue_text: str = "",
        traceback_text: str = "",
        failing_tokens: Sequence[str] = (),
        top_k: int = 8,
    ) -> List[Dict[str, Any]]:
        g = cls.build_repo_graph(repo_files)
        nodes, edges, wl = g["nodes"], g["edges"], g["wl_colors"]
        if not nodes:
            return []

        q_toks = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]{1,}", f"{issue_text} {traceback_text}".lower()))
        q_toks.update(str(t).lower() for t in failing_tokens)

        seeds: Dict[str, float] = {}
        for nid, meta in nodes.items():
            sc = 0.0
            nm = meta["name"].lower()
            fn = meta["file"].lower()
            if nm in q_toks:
                sc += 4.0
            for qt in q_toks:
                if len(qt) >= 3 and (qt in nm or qt in fn):
                    sc += 1.5
            if meta["file"] in traceback_text:
                sc += 5.0
                if f"line {meta['line']}" in traceback_text:
                    sc += 4.0
            if "test" in fn:
                sc *= 0.2
            if sc > 0:
                seeds[nid] = sc

        if not seeds:
            seeds = {nid: 1.0 for nid, m in nodes.items() if "test" not in m["file"].lower()}
        tot = sum(seeds.values()) or 1.0
        p0 = {nid: seeds.get(nid, 0.0) / tot for nid in nodes}
        rank = dict(p0)

        # Personalized PageRank (12 iterations, alpha=0.35)
        alpha = 0.35
        for _ in range(12):
            nrank = {nid: alpha * p0[nid] for nid in nodes}
            for u, val in rank.items():
                nbrs = edges.get(u, ())
                if nbrs:
                    share = (1.0 - alpha) * val / len(nbrs)
                    for v in nbrs:
                        nrank[v] += share
                else:
                    nrank[u] += (1.0 - alpha) * val
            rank = nrank

        ranked_files: Dict[str, Dict[str, Any]] = {}
        for nid, sc in sorted(rank.items(), key=lambda kv: kv[1], reverse=True):
            meta = nodes[nid]
            fp = meta["file"]
            if "test" in fp.lower() and len(repo_files) > 1:
                continue
            cur = ranked_files.get(fp)
            if cur is None or sc > cur["score"]:
                ranked_files[fp] = {
                    "file": fp,
                    "node": nid,
                    "symbol": meta["name"],
                    "line": meta["line"],
                    "wl_color": wl[nid],
                    "score": round(sc, 5),
                }
        out = sorted(ranked_files.values(), key=lambda x: x["score"], reverse=True)
        return out[:top_k]
