"""External, inspectable, editable, deletable structural SWE repair-skill store.

Zero weights, zero model calls, zero memorized world facts inside parameters.
Knowledge lives strictly outside parameters in plain JSON and can be inspected,
edited, or deleted without retraining.

How one verified experience becomes a portable cross-repo skill:
  1. Given ONE verified (before_source, after_source, failure_context) repair,
     locate the smallest changed AST region: a single changed expression/
     statement (modes "expr"/"stmt") OR the minimal connected slice of
     sibling statement lists whose length changed (mode "blk", e.g. an
     `if X is None: return None` guard deleted while the adjacent `return`
     was rewritten). Statement-block slices are anti-unified via
     prefix/suffix structural alignment + largest-shared-subexpression hole
     lifting (Refazer-style), so inter-statement dataflow becomes typed
     holes rather than forcing single-statement matches.
  2. Alpha-canonicalize all local/bound names and shared subtrees into typed
     holes ($H0, $H1, ...) while preserving Python operators, structural AST
     forms, and built-in/constant tokens. Any foreign repo-specific identifier
     that does not appear in the before pattern is refused at admission time
     (preventing the foreign-name grafting defect measured in real_commit_repair_v1).
  2b. Holes are annotated with computed dataflow tags (compared_none,
      coalesced_default, returned, subscripted) inferred from pattern
      structure -- a computed mechanism, not memorized knowledge.
  3. Attach the observed runtime/failure precondition traits (e.g. exception
     type, hole value traits such as falsey/not_none/not_bool, AST position).
  4. Admit the skill ONLY if it round-trips and reproduces the verified after
     AST on its own before AST.
  5. When a recalled skill proposes a patch that FAILS tests in a new repo,
     narrow its runtime precondition from the counterexample's observed traits
     while preserving positive support (online refutation, zero weight updates).

Authority: NONE. Computed mechanism only; zero parameters, zero model calls.
"""
from __future__ import annotations

import ast
import builtins
import copy
import hashlib
import json
import time
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

SCHEMA = "BRAIN_INSTANT_SWE_SKILL_STORE_V1"
STATUS_PROVISIONAL = "PROVISIONAL__ADMITTED_FROM_VERIFIED_FIX"
STATUS_NARROWED = "NARROWED__COUNTEREXAMPLE_REFINED"
STATUS_QUARANTINED = "QUARANTINED__UNSEPARABLE_COUNTEREXAMPLE"

DEFAULT_STORE_PATH = (
    Path(__file__).resolve().parent.parent
    / "state"
    / "INSTANT_SWE_SKILL_STORE_V1.json"
)

_BUILTIN_NAMES = frozenset(dir(builtins)) | frozenset({"None", "True", "False"})
_HOLE_PREFIX = "__BRAIN_HOLE_"


class SkillStoreError(ValueError):
    """Raised on malformed store or skill schema."""


def new_store() -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "version": 1,
        "skills": {},
        "updated_at": None,
        "external_model_dependency": False,
        "parameters_stored": 0,
    }


def load_store(path: str | Path | None = None) -> dict[str, Any]:
    target = Path(path) if path is not None else DEFAULT_STORE_PATH
    if not target.exists():
        return new_store()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SkillStoreError(f"STORE_UNREADABLE:{exc}") from exc
    if not isinstance(raw, Mapping) or raw.get("schema") != SCHEMA:
        raise SkillStoreError("STORE_SCHEMA_MISMATCH")
    skills = raw.get("skills")
    if not isinstance(skills, Mapping):
        raise SkillStoreError("STORE_SKILLS_NOT_OBJECT")
    out = new_store()
    out["version"] = int(raw.get("version", 1))
    out["skills"] = {
        str(k): dict(v) for k, v in skills.items() if isinstance(v, Mapping)
    }
    if isinstance(raw.get("micro_ops"), Mapping):
        out["micro_ops"] = {
            str(k): dict(v) for k, v in raw["micro_ops"].items() if isinstance(v, Mapping)
        }
    out["updated_at"] = raw.get("updated_at")
    return out


def save_store(store: Mapping[str, Any], path: str | Path | None = None) -> dict[str, Any]:
    if store.get("schema") != SCHEMA:
        raise SkillStoreError("STORE_SCHEMA_MISMATCH")
    target = Path(path) if path is not None else DEFAULT_STORE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(store)
    payload["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    payload["external_model_dependency"] = False
    payload["parameters_stored"] = 0
    target.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return payload


def delete_skill(store: dict[str, Any], skill_id: str) -> bool:
    """Deleting a skill from JSON immediately removes it without retraining."""
    return store["skills"].pop(str(skill_id), None) is not None


# ---------------------------------------------------------------------------
# AST serialization & alpha-canonical hole abstraction
# ---------------------------------------------------------------------------

def _ast_dump_structural(node: ast.AST) -> str:
    return ast.dump(node, annotate_fields=True, include_attributes=False)


def _node_fingerprint(node: ast.AST) -> str:
    return hashlib.sha256(_ast_dump_structural(node).encode("utf-8")).hexdigest()[:16]


def _collect_subexprs_by_dump(node: ast.AST) -> dict[str, ast.AST]:
    """Map structural dump -> representative AST expression node."""
    found: dict[str, ast.AST] = {}
    for sub in ast.walk(node):
        if isinstance(sub, (ast.Name, ast.Attribute, ast.Subscript, ast.Call)):
            # Only abstract expression subtrees in Load context (or standalone exprs)
            if isinstance(sub, (ast.Name, ast.Attribute, ast.Subscript)):
                if isinstance(getattr(sub, "ctx", None), (ast.Store, ast.Del)):
                    continue
            if isinstance(sub, ast.Name) and sub.id in _BUILTIN_NAMES:
                continue
            key = _ast_dump_structural(sub)
            if key not in found:
                found[key] = sub
    return found


def _node_size(node: ast.AST) -> int:
    return sum(1 for _ in ast.walk(node))


def _abstract_pair(
    before_node: ast.AST,
    after_node: ast.AST,
) -> tuple[ast.AST, ast.AST, dict[str, str], dict[str, str]] | None:
    """Alpha-canonicalize shared subexpressions in (before_node, after_node).

    Largest shared non-builtin subexpressions (Attribute/Subscript/Call/Name)
    are replaced consistently by canonical placeholder Names `__BRAIN_HOLE_0__`,
    `__BRAIN_HOLE_1__`, ...
    Returns (before_pat, after_pat, hole_to_original_unparsed, hole_kind)
    or None if `after_pat` contains any foreign non-builtin identifier that is
    neither a hole nor present in Python builtins/keywords.
    """
    b_map = _collect_subexprs_by_dump(before_node)
    a_map = _collect_subexprs_by_dump(after_node)

    # Shared subexpressions sorted largest-first so `a.converter` becomes ONE
    # hole rather than abstracting `a` and keeping `.converter` literal.
    shared_keys = [k for k in b_map if k in a_map]
    shared_keys.sort(key=lambda k: (-_node_size(b_map[k]), k))

    # Also include any non-builtin leaf Names occurring in before_node (even if
    # dropped in after_node) so preconditions remain repo-independent.
    before_names = [
        k
        for k, n in b_map.items()
        if isinstance(n, ast.Name) and k not in shared_keys
    ]
    before_names.sort()

    candidate_keys = shared_keys + before_names
    key_to_hole: dict[str, str] = {}
    hole_to_orig: dict[str, str] = {}
    hole_to_kind: dict[str, str] = {}

    class _Abstractor(ast.NodeTransformer):
        def _maybe_replace(self, node: ast.AST) -> ast.AST | None:
            if isinstance(node, (ast.Name, ast.Attribute, ast.Subscript)):
                if isinstance(getattr(node, "ctx", None), (ast.Store, ast.Del)):
                    return None
            if isinstance(node, ast.Name) and node.id in _BUILTIN_NAMES:
                return None
            dump = _ast_dump_structural(node)
            if dump in key_to_hole:
                return ast.Name(id=key_to_hole[dump], ctx=ast.Load())
            if dump in candidate_keys:
                # Assign hole ID deterministically in traversal order
                idx = len(key_to_hole)
                hid = f"{_HOLE_PREFIX}{idx}__"
                key_to_hole[dump] = hid
                hole_to_orig[hid] = ast.unparse(node)
                hole_to_kind[hid] = type(node).__name__
                return ast.Name(id=hid, ctx=ast.Load())
            return None

        def generic_visit(self, node: ast.AST) -> ast.AST:
            rep = self._maybe_replace(node)
            if rep is not None:
                return rep
            return super().generic_visit(node)

    abs_before = _Abstractor().visit(copy.deepcopy(before_node))
    abs_after = _Abstractor().visit(copy.deepcopy(after_node))
    ast.fix_missing_locations(abs_before)
    ast.fix_missing_locations(abs_after)

    # Admission safety check: forbid any foreign non-builtin Name in abs_after
    # that was NOT abstracted into a hole or bound locally inside abs_after.
    bound_in_after: set[str] = set()
    for n in ast.walk(abs_after):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            bound_in_after.add(n.id)
        elif isinstance(n, ast.arg):
            bound_in_after.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            bound_in_after.add(n.name)

    for n in ast.walk(abs_after):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            if (
                not n.id.startswith(_HOLE_PREFIX)
                and n.id not in _BUILTIN_NAMES
                and n.id not in bound_in_after
            ):
                return None

    # Require at least one hole so we never store zero-generality literal hacks
    if not hole_to_orig:
        return None
    return abs_before, abs_after, hole_to_orig, hole_to_kind


def _is_hole_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name) and node.id.startswith(_HOLE_PREFIX):
        return node.id
    return None


def _candidate_local_names(window: ast.AST) -> dict[str, tuple[int, int]]:
    """Name ids BOUND inside `window`, keyed by name -> first-binding position.

    Only plain-name bindings count (Assign/AugAssign/AnnAssign name targets,
    for/comprehension targets, walrus, `with ... as x`). Attribute/subscript
    targets bind their base name elsewhere and are intentionally ignored.
    """
    out: dict[str, tuple[int, int]] = {}

    def _add(nid: str, node: ast.AST) -> None:
        pos = (int(getattr(node, "lineno", 0) or 0), int(getattr(node, "col_offset", 0) or 0))
        cur = out.get(nid)
        if cur is None or pos < cur:
            out[nid] = pos

    for node in ast.walk(window):
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            for tgt in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(tgt, ast.Name):
                    _add(tgt.id, tgt)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            for sub in ast.walk(node.target):
                if isinstance(sub, ast.Name):
                    _add(sub.id, sub)
        elif isinstance(node, ast.NamedExpr):
            if isinstance(node.target, ast.Name):
                _add(node.target.id, node.target)
        elif isinstance(node, ast.comprehension):
            for sub in ast.walk(node.target):
                if isinstance(sub, ast.Name):
                    _add(sub.id, sub)
        elif isinstance(node, ast.withitem) and node.optional_vars is not None:
            for sub in ast.walk(node.optional_vars):
                if isinstance(sub, ast.Name):
                    _add(sub.id, sub)
        elif isinstance(node, ast.arg):
            # Params/comprehension-iteration args bind names not owned by the
            # window: they must never be renamed. Mark as blocked.
            _add(_PARAM_PREFIX + node.arg, node)
    return out


def _private_local_names(
    window: ast.AST,
    full_tree: ast.AST,
    *,
    file_occ: Mapping[str, int] | None = None,
) -> list[str]:
    """Window-private names: bound inside `window`, referenced ONLY inside it.

    Such names can be alpha-renamed (locally) without changing program meaning,
    which is what lets a multi-statement skill learned with one local variable
    spelling replay on a repo that spells it differently. Privacy is measured by
    Name-occurrence counts (window count == whole-file count), so it is exact for
    copies and shared trees alike. Param/`arg` bindings, `except E as e` names and
    global/nonlocal declarations are excluded (fail closed).
    """
    cand = _candidate_local_names(window)
    blocked: set[str] = set()
    win_occ: dict[str, int] = {}
    for node in ast.walk(window):
        if isinstance(node, (ast.Global, ast.Nonlocal)):
            blocked |= set(node.names)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            blocked.add(node.name)
        elif isinstance(node, ast.Name):
            win_occ[node.id] = win_occ.get(node.id, 0) + 1
    if file_occ is None:
        _focc: dict[str, int] = {}
        for node in ast.walk(full_tree):
            if isinstance(node, ast.Name):
                _focc[node.id] = _focc.get(node.id, 0) + 1
        file_occ = _focc
    scored: list[tuple[tuple[int, int], str]] = []
    for nid, pos in cand.items():
        if nid.startswith(_PARAM_PREFIX) or nid in blocked:
            continue
        wins = win_occ.get(nid, 0)
        # Private iff the file never references the name outside the window
        if wins and wins == file_occ.get(nid, 0):
            scored.append((pos, nid))
    scored.sort()
    return [nid for _, nid in scored]


_ALPHA_SEP = "__BRAIN_ALPHA_"
_PARAM_PREFIX = "__BRAIN_PARAM__:"


def _alpha_rename(node: ast.AST, mapping: Mapping[str, str]) -> ast.AST:
    """Rename Name ids per `mapping`, capture-free via a placeholder pass."""
    if not mapping:
        return node
    placeholders = {
        value: f"{_ALPHA_SEP}{i}__" for i, value in enumerate(sorted(set(mapping.values())))
    }
    from_placeholder = {p: v for v, p in placeholders.items()}
    clone = copy.deepcopy(node)
    for n in ast.walk(clone):
        if isinstance(n, ast.Name) and n.id in mapping:
            n.id = placeholders[mapping[n.id]]
    for n in ast.walk(clone):
        if isinstance(n, ast.Name) and n.id in from_placeholder:
            n.id = from_placeholder[n.id]
    ast.fix_missing_locations(clone)
    return clone


def _holes_of(node: ast.AST) -> set[str]:
    return {n.id for n in ast.walk(node) if _is_hole_name(n)}


def _project_missing_holes(
    env: dict[str, ast.AST],
    hole_to_orig: Mapping[str, str] | None,
    *roots: ast.AST | None,
) -> None:
    """Project de novo (after-only) holes from already-bound subtrees.

    A hole that occurs ONLY in the after-pattern has no unification source;
    it denotes a subtree that was already present elsewhere in the before
    code (or inside a bound hole, e.g. the receiver inside a bound Call).
    When exactly one DISTINCT structural form satisfies the origin string we
    bind it; otherwise the hole stays unbound and the caller fails closed
    (admission refuses the skill; replay skips the proposal).
    """
    for hid, orig_str in (hole_to_orig or {}).items():
        if hid in env or not orig_str:
            continue
        seen: dict[str, ast.AST] = {}
        for root in (*roots, *env.values()):
            if root is None:
                continue
            for sub in ast.walk(root):
                if isinstance(sub, (ast.Store,)):
                    continue
                try:
                    s = ast.unparse(sub)
                except Exception:
                    continue
                if s != orig_str:
                    continue
                ctx = getattr(sub, "ctx", None)
                if ctx is not None and not isinstance(ctx, ast.Load):
                    continue
                key = _ast_dump_structural(sub)
                if key not in seen:
                    seen[key] = sub
        if len(seen) == 1:
            env[hid] = copy.deepcopy(next(iter(seen.values())))


def _unify_ast(pattern: ast.AST, target: ast.AST, env: dict[str, ast.AST]) -> bool:
    """Structural AST unification with consistent hole bindings."""
    hid = _is_hole_name(pattern)
    if hid is not None:
        if not isinstance(target, ast.expr):
            return False
        if hid in env:
            return _ast_dump_structural(env[hid]) == _ast_dump_structural(target)
        env[hid] = copy.deepcopy(target)
        return True

    if type(pattern) is not type(target):
        return False

    for field_name, pat_val in ast.iter_fields(pattern):
        if field_name == "ctx":
            continue
        tgt_val = getattr(target, field_name)
        if isinstance(pat_val, ast.AST):
            if not isinstance(tgt_val, ast.AST):
                return False
            if not _unify_ast(pat_val, tgt_val, env):
                return False
        elif isinstance(pat_val, list):
            if not isinstance(tgt_val, list) or len(pat_val) != len(tgt_val):
                return False
            for p_item, t_item in zip(pat_val, tgt_val):
                if isinstance(p_item, ast.AST):
                    if not isinstance(t_item, ast.AST):
                        return False
                    if not _unify_ast(p_item, t_item, env):
                        return False
                elif p_item != t_item:
                    return False
        else:
            if pat_val != tgt_val:
                return False
    return True


def _instantiate_ast(pattern: ast.AST, env: Mapping[str, ast.AST]) -> ast.AST:
    class _Inst(ast.NodeTransformer):
        def visit_Name(self, node: ast.Name) -> ast.AST:
            if node.id in env:
                bound = copy.deepcopy(env[node.id])
                if hasattr(bound, "ctx") and hasattr(node, "ctx"):
                    bound.ctx = copy.deepcopy(node.ctx)
                return bound
            return node

    out = _Inst().visit(copy.deepcopy(pattern))
    ast.fix_missing_locations(out)
    return out


def _parse_fragment(code: str, mode: str) -> ast.AST:
    if mode == "expr":
        return ast.parse(code, mode="eval").body
    if mode == "blk":
        return ast.parse(code, mode="exec")
    mod = ast.parse(code, mode="exec")
    if len(mod.body) != 1:
        raise SkillStoreError("FRAGMENT_MUST_BE_SINGLE_NODE")
    return mod.body[0]


def _hole_dataflow_tags(
    before_root: ast.AST,
    after_root: ast.AST,
) -> dict[str, list[str]]:
    """Compute dataflow tags for canonical holes from pattern structure.

    Purely structural inference (no memorized facts):
      * compared_none     -- hole appears as the left side of an ``is None`` test;
      * isnull_compare    -- hole appears in any Compare against a None constant;
      * coalesced_default -- hole appears in a BoolOp ``or`` with a constant default;
      * returned          -- hole reaches a Return value;
      * subscripted       -- hole is subscripted somewhere.
    """
    tags: dict[str, set[str]] = {}

    def _tag(hole_id: str, label: str) -> None:
        tags.setdefault(hole_id, set()).add(label)

    def _holes_in(node: ast.AST) -> list[str]:
        out: list[str] = []
        for n in ast.walk(node):
            hid = _is_hole_name(n)
            if hid:
                out.append(hid)
        return out

    for root in (before_root, after_root):
        for n in ast.walk(root):
            if isinstance(n, ast.Compare) and len(n.ops) == 1:
                cmp0 = n.comparators[0]
                if isinstance(cmp0, ast.Constant) and cmp0.value is None:
                    for hid in _holes_in(n.left):
                        _tag(hid, "compared_none")
                        _tag(hid, "isnull_compare")
            if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.Or):
                const_side = [v for v in n.values if isinstance(v, ast.Constant)]
                if const_side:
                    for v in n.values:
                        if isinstance(v, ast.Constant):
                            continue
                        for hid in _holes_in(v):
                            _tag(hid, "coalesced_default")
            if isinstance(n, ast.Return) and n.value is not None:
                for hid in _holes_in(n.value):
                    _tag(hid, "returned")
            if isinstance(n, ast.Subscript):
                for hid in _holes_in(n.value):
                    _tag(hid, "subscripted")

    return {hid: sorted(v) for hid, v in tags.items()}


_STATEMENT_LIST_FIELDS = frozenset({"body", "orelse", "finalbody"})


def _find_stmt_list_length_mismatch(
    b_root: ast.AST,
    a_root: ast.AST,
) -> list[tuple[str, ast.AST, ast.AST, list[ast.stmt], list[ast.stmt]]]:
    """Collect statement-list fields whose LENGTH changed anywhere in the trees.

    Walks the parallel trees node-by-node. Only same-typed positions are
    traversed (a type change means the whole subtree is the diff, handled by
    the single-node path). Returns at most a few hits; the caller fails closed
    unless there is exactly one hit (unambiguous multi-statement edit).
    """
    hits: list[tuple[str, ast.AST, ast.AST, list[ast.stmt], list[ast.stmt]]] = []

    def _walk(b_node: ast.AST, a_node: ast.AST) -> None:
        if type(b_node) is not type(a_node):
            return
        for field_name, b_val in ast.iter_fields(b_node):
            if field_name == "ctx":
                continue
            a_val = getattr(a_node, field_name, None)
            if not (isinstance(b_val, list) and isinstance(a_val, list)):
                continue
            b_is_stmt_list = all(isinstance(x, ast.stmt) for x in b_val)
            a_is_stmt_list = all(isinstance(x, ast.stmt) for x in a_val)
            if (
                field_name in _STATEMENT_LIST_FIELDS
                and b_is_stmt_list
                and a_is_stmt_list
                and len(b_val) != len(a_val)
            ):
                hits.append((field_name, b_node, a_node, list(b_val), list(a_val)))
                continue
            if len(b_val) == len(a_val):
                for bi, ai in zip(b_val, a_val):
                    if isinstance(bi, ast.AST) and isinstance(ai, ast.AST):
                        _walk(bi, ai)

    _walk(b_root, a_root)
    return hits


def _trim_changed_slice(
    b_list: list[ast.stmt],
    a_list: list[ast.stmt],
) -> tuple[list[ast.stmt], list[ast.stmt]]:
    """Prefix/suffix-trim structurally identical statements."""
    dumps_b = [_ast_dump_structural(s) for s in b_list]
    dumps_a = [_ast_dump_structural(s) for s in a_list]
    i = 0
    while i < len(b_list) and i < len(a_list) and dumps_b[i] == dumps_a[i]:
        i += 1
    j = 0
    while (
        j < len(b_list) - i
        and j < len(a_list) - i
        and dumps_b[len(b_list) - 1 - j] == dumps_a[len(a_list) - 1 - j]
    ):
        j += 1
    b_end = len(b_list) - j if j else len(b_list)
    a_end = len(a_list) - j if j else len(a_list)
    return b_list[i:b_end], a_list[i:a_end]


def _as_module(stmts: list[ast.stmt]) -> ast.Module:
    mod = ast.Module(body=[copy.deepcopy(s) for s in stmts], type_ignores=[])
    ast.fix_missing_locations(mod)
    return mod


def _is_docstring_stmt(stmt: ast.AST) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def _ignore_docstring_only_diff(b_node: ast.AST, a_node: ast.AST) -> bool:
    """True when both nodes are leading string-literal docstrings."""
    return _is_docstring_stmt(b_node) and _is_docstring_stmt(a_node)


def _extract_param_names(fn: ast.AST) -> list[str]:
    if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return []
    args = fn.args
    names = [a.arg for a in getattr(args, "posonlyargs", ())]
    names.extend(a.arg for a in args.args)
    names.extend(a.arg for a in args.kwonlyargs)
    if args.vararg is not None:
        names.append(args.vararg.arg)
    if args.kwarg is not None:
        names.append(args.kwarg.arg)
    return names


def _extract_guard_insertion(
    before_source: str,
    after_source: str,
) -> dict[str, Any] | None:
    """Detect a pure parameter-bound guard insertion (1..4 `if` stmts) inside ONE function.

    Refuses any insertion referencing non-builtin identifiers absent from the enclosing
    function's parameter list (zero foreign-identifier grafting).
    """
    try:
        b_tree = ast.parse(before_source)
        a_tree = ast.parse(after_source)
    except SyntaxError:
        return None
    hits = _find_stmt_list_length_mismatch(b_tree, a_tree)
    if len(hits) != 1:
        return None
    field_name, b_parent, a_parent, b_list, a_list = hits[0]
    if field_name != "body" or not isinstance(b_parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    if not isinstance(a_parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    # Align ignoring leading docstring-only text edits
    b_start = 1 if (b_list and _is_docstring_stmt(b_list[0])) else 0
    a_start = 1 if (a_list and _is_docstring_stmt(a_list[0])) else 0
    b_slice, a_slice = _trim_changed_slice(b_list[b_start:], a_list[a_start:])
    if b_slice or not (1 <= len(a_slice) <= 4):
        return None
    if not all(isinstance(s, ast.If) for s in a_slice):
        return None
    params = _extract_param_names(b_parent)
    param_set = set(params)
    if not param_set:
        return None
    # Collect free names in a_slice; every non-builtin Load name must be a parameter (or locally bound)
    stored: set[str] = set()
    used_params: list[str] = []
    for st in a_slice:
        for nd in ast.walk(st):
            if isinstance(nd, ast.Name):
                if isinstance(nd.ctx, (ast.Store, ast.Del)):
                    stored.add(nd.id)
                elif isinstance(nd.ctx, ast.Load):
                    if nd.id in _BUILTIN_NAMES or nd.id in stored:
                        continue
                    if nd.id not in param_set:
                        return None
                    if nd.id not in used_params:
                        used_params.append(nd.id)
    if not used_params:
        return None
    # Check whether insertion sits right at function entry (after optional docstring)
    ins_offset = 0
    b_body = b_list[b_start:]
    a_body = a_list[a_start:]
    while ins_offset < len(b_body) and _ast_dump_structural(b_body[ins_offset]) == _ast_dump_structural(a_body[ins_offset]):
        ins_offset += 1
    at_entry = ins_offset == 0
    # Alpha-canonicalize used parameters to __BRAIN_HOLE_i__
    p_to_hole = {p: f"{_HOLE_PREFIX}{i}__" for i, p in enumerate(used_params)}
    hole_to_orig = {h: p for p, h in p_to_hole.items()}
    hole_kinds = {h: "param" for h in hole_to_orig}
    ins_mod = _as_module(a_slice)
    pat_mod = _alpha_rename(ins_mod, p_to_hole)
    # Round-trip verify exact reconstruction
    inv_map = {h: p for p, h in p_to_hole.items()}
    rebuilt = _alpha_rename(pat_mod, inv_map)
    if _ast_dump_structural(rebuilt) != _ast_dump_structural(ins_mod):
        return None
    # Record parameter index hints & anchor stmt head if present
    param_indices = [params.index(p) for p in used_params]
    anchor_head = type(b_body[ins_offset]).__name__ if ins_offset < len(b_body) else ""
    return {
        "after_pattern": ast.unparse(pat_mod),
        "before_pattern": "# <entry_guard_slot>" if at_entry else f"# <before:{anchor_head}>",
        "hole_to_orig": hole_to_orig,
        "hole_kinds": hole_kinds,
        "param_indices": param_indices,
        "param_names": used_params,
        "at_entry": at_entry,
        "anchor_head": anchor_head,
        "guard_count": len(a_slice),
    }


def _changed_region(
    before_source: str,
    after_source: str,
) -> tuple[ast.AST, ast.AST, str] | None:
    """Locate the minimal connected changed AST region.

    Returns (before_node, after_node, mode) with mode in {"expr", "stmt", "blk"}:
      * "expr"/"stmt" -- a single smallest changed subtree (original behavior);
      * "blk" -- ast.Module wrappers around the minimal connected slice of a
        statement list whose length changed (e.g. guard-clause deletion with an
        adjacent `return` rewrite).
    Fails closed (None) when the trees disagree in more than one
    length-mismatched statement list (ambiguous multi-hunk fix).
    """
    try:
        b_tree = ast.parse(before_source)
        a_tree = ast.parse(after_source)
    except SyntaxError:
        return None

    block_hits = _find_stmt_list_length_mismatch(b_tree, a_tree)
    if len(block_hits) > 1:
        return None
    if len(block_hits) == 1:
        _, _b_parent, _a_parent, b_list, a_list = block_hits[0]
        b_slice, a_slice = _trim_changed_slice(b_list, a_list)
        # Strip leading/trailing pure-docstring edits so real block fixes don't wrap docstrings
        while b_slice and a_slice and _ignore_docstring_only_diff(b_slice[0], a_slice[0]):
            b_slice, a_slice = b_slice[1:], a_slice[1:]
        while b_slice and a_slice and _ignore_docstring_only_diff(b_slice[-1], a_slice[-1]):
            b_slice, a_slice = b_slice[:-1], a_slice[:-1]
        if not b_slice or not a_slice:
            # Pure deletion/insertion blocks carry no cross-side dataflow holes;
            # they fail the >=1 hole admission gate anyway, so refuse early.
            return None
        if len(b_slice) > 6 or len(a_slice) > 6:
            return None
        # Never admit whole class/function definition rewrites as portable block skills
        if any(isinstance(s, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) for s in b_slice + a_slice):
            return None
        return _as_module(b_slice), _as_module(a_slice), "blk"

    b_lines = before_source.splitlines()
    a_lines = after_source.splitlines()
    _dump_memo: dict[int, str] = {}

    def _dump_cached(nd: ast.AST) -> str:
        k = id(nd)
        v = _dump_memo.get(k)
        if v is None:
            v = _ast_dump_structural(nd)
            _dump_memo[k] = v
        return v

    def _same_node(bn: ast.AST, an: ast.AST) -> bool:
        if type(bn) is not type(an):
            return False
        bl0 = getattr(bn, "lineno", None)
        bl1 = getattr(bn, "end_lineno", None)
        al0 = getattr(an, "lineno", None)
        al1 = getattr(an, "end_lineno", None)
        if (
            bl0 is not None and bl1 is not None and al0 is not None and al1 is not None
            and (bl1 - bl0) == (al1 - al0)
            and getattr(bn, "col_offset", None) == getattr(an, "col_offset", None)
            and getattr(bn, "end_col_offset", None) == getattr(an, "end_col_offset", None)
            and b_lines[bl0 - 1 : bl1] == a_lines[al0 - 1 : al1]
        ):
            return True
        return _dump_cached(bn) == _dump_cached(an)

    def _descend(b_node: ast.AST, a_node: ast.AST) -> tuple[ast.AST, ast.AST] | None:
        if _same_node(b_node, a_node):
            return None
        if type(b_node) is not type(a_node):
            return (b_node, a_node)
        diff_children: list[tuple[ast.AST, ast.AST]] = []
        scalar_diff = False
        for field_name, b_val in ast.iter_fields(b_node):
            if field_name == "ctx":
                continue
            a_val = getattr(a_node, field_name)
            if isinstance(b_val, ast.AST) and isinstance(a_val, ast.AST):
                if not _same_node(b_val, a_val):
                    diff_children.append((b_val, a_val))
            elif isinstance(b_val, list) and isinstance(a_val, list):
                if len(b_val) != len(a_val):
                    scalar_diff = True
                else:
                    is_body_list = (
                        field_name == "body"
                        and isinstance(b_node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                    )
                    for idx_c, (bi, ai) in enumerate(zip(b_val, a_val)):
                        if is_body_list and idx_c == 0 and _ignore_docstring_only_diff(bi, ai):
                            continue
                        if isinstance(bi, ast.AST) and isinstance(ai, ast.AST):
                            if not _same_node(bi, ai):
                                diff_children.append((bi, ai))
                        elif bi != ai:
                            scalar_diff = True
            elif b_val != a_val:
                scalar_diff = True
        if not scalar_diff and len(diff_children) == 1:
            cb, ca = diff_children[0]
            if isinstance(cb, (ast.expr, ast.stmt)) and isinstance(ca, (ast.expr, ast.stmt)):
                deeper = _descend(cb, ca)
                if deeper is not None:
                    return deeper
        return (b_node, a_node)

    pair = _descend(b_tree, a_tree)
    if pair is None:
        return None
    b_node, a_node = pair
    # Keep expressions and single statements; refuse whole-module/class/func diffs
    if isinstance(b_node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    if isinstance(b_node, ast.expr) and isinstance(a_node, ast.expr):
        return b_node, a_node, "expr"
    if isinstance(b_node, ast.stmt) and isinstance(a_node, ast.stmt):
        return b_node, a_node, "stmt"
    return None


# ---------------------------------------------------------------------------
# Single-experience skill induction, recall & online refutation
# ---------------------------------------------------------------------------

def induce_skill_from_verified_fix(
    store: dict[str, Any],
    *,
    before_source: str,
    after_source: str,
    failure_context: Mapping[str, Any],
    hole_traits: Mapping[str, Sequence[str]] | None = None,
    provenance: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Compile ONE verified fix into an alpha-canonical, admission-gated skill.

    Returns the admitted skill record, or None if the fix cannot be abstracted
    safely without foreign names or fails round-trip admission.
    """
    found = _changed_region(before_source, after_source)
    if found is None:
        gins = _extract_guard_insertion(before_source, after_source)
        if gins is None:
            return None
        ast_position = str(failure_context.get("ast_position") or "guard_ins")
        exception_type = str(failure_context.get("exception_type") or "")
        sig_payload = json.dumps(
            {
                "mode": "guard_ins",
                "before": gins["before_pattern"],
                "after": gins["after_pattern"],
                "pos": ast_position,
            },
            sort_keys=True,
        )
        skill_id = "skill_" + hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:12]
        existing = store["skills"].get(skill_id)
        if existing is not None:
            existing["support_count"] = int(existing.get("support_count", 1)) + 1
            if provenance:
                provs = list(existing.get("provenance_examples") or [])
                provs.append(dict(provenance))
                existing["provenance_examples"] = provs[-10:]
            return existing
        record_g: dict[str, Any] = {
            "skill_id": skill_id,
            "status": STATUS_PROVISIONAL,
            "mode": "guard_ins",
            "ast_position": ast_position,
            "before_pattern": gins["before_pattern"],
            "after_pattern": gins["after_pattern"],
            "hole_kinds": dict(gins["hole_kinds"]),
            "hole_to_orig": dict(gins["hole_to_orig"]),
            "param_indices": list(gins["param_indices"]),
            "at_entry": bool(gins["at_entry"]),
            "anchor_head": str(gins["anchor_head"]),
            "alpha_locals": [],
            "hole_dataflow": {h: ["param_guard"] for h in gins["hole_kinds"]},
            "required_hole_traits": {},
            "support_hole_traits": {},
            "exception_type_hint": exception_type,
            "angelic_kind_hint": str(failure_context.get("angelic_kind") or ""),
            "support_count": 1,
            "refutations": [],
            "provenance_examples": [dict(provenance)] if provenance else [],
            "external_model_dependency": False,
            "parameters_stored": 0,
        }
        store["skills"][skill_id] = record_g
        return record_g
    b_node, a_node, mode = found
    if mode == "blk":
        # Refuse rewrites that delete nothing/keep nothing
        if not getattr(b_node, "body", None) or not getattr(a_node, "body", None):
            return None
    abstracted = _abstract_pair(b_node, a_node)
    if abstracted is None:
        return None
    b_pat, a_pat, hole_to_orig, hole_to_kind = abstracted

    # Round-trip admission check: pattern MUST unify with b_node (plus
    # project de novo holes) and instantiate a_node EXACTLY.
    env: dict[str, ast.AST] = {}
    if not _unify_ast(b_pat, b_node, env):
        return None
    _project_missing_holes(env, hole_to_orig, b_node)
    if _holes_of(a_pat) - env.keys():
        return None
    reconstructed = _instantiate_ast(a_pat, env)
    if _ast_dump_structural(reconstructed) != _ast_dump_structural(a_node):
        return None

    b_code = ast.unparse(b_pat)
    a_code = ast.unparse(a_pat)
    if b_code == a_code:
        return None
    # Anti-overfit admission gate: never admit unconditional `pass` deletion of assignments
    if a_code == "pass" and isinstance(b_node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
        return None

    hole_dataflow = _hole_dataflow_tags(b_pat, a_pat)

    # Window-private local names (blk mode): replay may alpha-rename these so a
    # skill learned with one variable spelling transfers to repos that spell
    # the same dataflow differently. Computed conservatively over the FULL
    # before/after sources; empty list = exact-name matching only.
    alpha_locals: list[str] = []
    if mode == "blk":
        try:
            _b_full = ast.parse(before_source)
            _a_full = ast.parse(after_source)
            _lb = _private_local_names(b_node, _b_full)
            _la = _private_local_names(a_node, _a_full)
            if _lb and _lb == _la:
                alpha_locals = _lb
        except (SyntaxError, RecursionError):
            alpha_locals = []

    # Map hole traits from original expression strings onto canonical hole IDs
    required_traits: dict[str, list[str]] = {}
    support_traits: dict[str, list[str]] = {}
    if hole_traits:
        for hid, orig_str in hole_to_orig.items():
            if orig_str in hole_traits:
                traits = sorted(set(str(t) for t in hole_traits[orig_str]))
                support_traits[hid] = traits
                # Only promote high-signal semantic traits immediately;
                # broad traits stay in support_traits for counterexample narrowing.
                high_signal = [
                    t for t in traits
                    if t in {"falsey_non_none_non_bool", "is_none", "type_mismatch"}
                ]
                if high_signal:
                    required_traits[hid] = high_signal

    ast_position = str(failure_context.get("ast_position") or mode)
    exception_type = str(failure_context.get("exception_type") or "")
    angelic_kind = str(failure_context.get("angelic_kind") or "")

    sig_payload = json.dumps(
        {"mode": mode, "before": b_code, "after": a_code, "pos": ast_position},
        sort_keys=True,
    )
    skill_id = "skill_" + hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:12]



    existing = store["skills"].get(skill_id)
    if existing is not None:
        existing["support_count"] = int(existing.get("support_count", 1)) + 1
        if provenance:
            provs = list(existing.get("provenance_examples") or [])
            provs.append(dict(provenance))
            existing["provenance_examples"] = provs[-10:]
        return existing

    record: dict[str, Any] = {
        "skill_id": skill_id,
        "status": STATUS_PROVISIONAL,
        "mode": mode,
        "ast_position": ast_position,
        "before_pattern": b_code,
        "after_pattern": a_code,
        "hole_kinds": hole_to_kind,
        "hole_to_orig": dict(hole_to_orig),
        "alpha_locals": alpha_locals,
        "hole_dataflow": hole_dataflow,
        "required_hole_traits": required_traits,
        "support_hole_traits": support_traits,
        "exception_type_hint": exception_type,
        "angelic_kind_hint": angelic_kind,
        "support_count": 1,
        "refutations": [],
        "provenance_examples": [dict(provenance)] if provenance else [],
        "external_model_dependency": False,
        "parameters_stored": 0,
    }
    store["skills"][skill_id] = record
    return record


_AST_PATTERN_CACHE: dict[tuple[str, str], ast.AST] = {}


def _cached_parse_fragment(src: str, mode: str) -> ast.AST:
    key = (mode, src)
    cached = _AST_PATTERN_CACHE.get(key)
    if cached is not None:
        return cached
    node = _parse_fragment(src, mode)
    if len(_AST_PATTERN_CACHE) < 8192:
        _AST_PATTERN_CACHE[key] = node
    return node


def _skill_root_tag(pattern: str, mode: str) -> str:
    try:
        node = _cached_parse_fragment(pattern, mode)
    except (SyntaxError, SkillStoreError):
        return "*"
    if isinstance(node, ast.Name) and node.id.startswith("_H"):
        return "*"
    return type(node).__name__


def propose_from_skills(
    store: Mapping[str, Any],
    target_node: ast.AST,
    *,
    ast_position: str,
    expr_traits: Mapping[str, Sequence[str]] | None = None,
    exception_type: str = "",
) -> list[dict[str, Any]]:
    """Match stored skills against a target AST node and live runtime traits.

    Uses an L0/L1 root-AST-type + cached AST fragment index for O(1) bucket
    filtering before L2 AST unification and trait verification.
    """
    skills = store.get("skills") or {}
    if not skills:
        return []

    target_mode = "expr" if isinstance(target_node, ast.expr) else "stmt"
    target_root = type(target_node).__name__
    proposals: list[dict[str, Any]] = []
    seen_code: set[str] = set()

    ordered_skills = sorted(
        skills.values(),
        key=lambda s: (
            s.get("status") == STATUS_NARROWED,
            float(int(s.get("support_count", 0))) / (1.0 + float(int(s.get("refutation_count", 0)))),
            len(s.get("required_hole_traits") or {}),
        ),
        reverse=True,
    )

    for skill in ordered_skills:
        if skill.get("status") == STATUS_QUARANTINED:
            continue
        if skill.get("mode") != target_mode:
            continue
        skill_pos = str(skill.get("ast_position") or target_mode)
        if skill_pos not in {target_mode, ast_position}:
            continue
        exc_hint = str(skill.get("exception_type_hint") or "")
        if exc_hint and exception_type and exc_hint != exception_type:
            # Allow AssertionError-learned skills on AssertionError; keep crash
            # skills scoped to matching exception class.
            if exc_hint != "AssertionError":
                continue

        # L0/L1 root-AST-type trigger prefilter before full AST unification
        root_tag = _skill_root_tag(skill["before_pattern"], target_mode)
        if root_tag != "*" and root_tag != target_root:
            continue

        try:
            b_pat = _cached_parse_fragment(skill["before_pattern"], target_mode)
            a_pat = _cached_parse_fragment(skill["after_pattern"], target_mode)
        except (SyntaxError, SkillStoreError):
            continue

        env: dict[str, ast.AST] = {}
        if not _unify_ast(b_pat, target_node, env):
            continue
        _project_missing_holes(env, skill.get("hole_to_orig") or {}, target_node)
        if _holes_of(a_pat) - env.keys():
            continue  # de novo holes unprojectable: fail closed

        # Check runtime preconditions on bound holes
        req_traits = skill.get("required_hole_traits") or {}
        precondition_ok = True
        bound_traits: dict[str, list[str]] = {}
        for hid, bound_ast in env.items():
            unparsed = ast.unparse(bound_ast)
            observed = set(str(t) for t in (expr_traits or {}).get(unparsed, ()))
            bound_traits[hid] = sorted(observed)
            needed = set(str(t) for t in req_traits.get(hid, ()))
            if needed and not needed.issubset(observed):
                precondition_ok = False
                break
        if not precondition_ok:
            continue

        inst = _instantiate_ast(a_pat, env)
        inst_code = ast.unparse(inst)
        if inst_code == ast.unparse(target_node) or inst_code in seen_code:
            continue
        seen_code.add(inst_code)
        proposals.append({
            "skill_id": skill["skill_id"],
            "node": inst,
            "code": inst_code,
            "bound_holes": {k: ast.unparse(v) for k, v in env.items()},
            "bound_traits": bound_traits,
        })
    return proposals


def refute_skill(
    store: dict[str, Any],
    skill_id: str,
    *,
    counterexample_traits: Mapping[str, Sequence[str]],
    reason: str = "TESTS_FAILED",
) -> dict[str, Any]:
    """Narrow a PROVISIONAL skill from ONE falsifying counterexample.

    Preserves every previously required trait and adds ONE separating trait
    present in the skill's positive support state and absent in the
    counterexample. If no observable separates them, quarantines the skill
    (fail-closed, never widens).
    """
    skill = store["skills"].get(skill_id)
    if skill is None:
        return {"status": "UNKNOWN_SKILL", "skill_id": skill_id}

    support = skill.get("support_hole_traits") or {}
    required = {
        k: list(v) for k, v in (skill.get("required_hole_traits") or {}).items()
    }

    added: tuple[str, str] | None = None
    for hid in sorted(support):
        pos_traits = set(str(t) for t in support.get(hid, ()))
        neg_traits = set(str(t) for t in counterexample_traits.get(hid, ()))
        already = set(required.get(hid, ()))
        separators = sorted(pos_traits - neg_traits - already)
        if separators:
            chosen = separators[0]
            required.setdefault(hid, []).append(chosen)
            required[hid] = sorted(set(required[hid]))
            added = (hid, chosen)
            break

    refutations = list(skill.get("refutations") or [])
    if added is not None:
        skill["required_hole_traits"] = required
        skill["status"] = STATUS_NARROWED
        refutations.append({
            "reason": reason,
            "counterexample_traits": {
                k: sorted(set(str(x) for x in v))
                for k, v in counterexample_traits.items()
            },
            "repair": "NARROWED__ADDED_SEPARATING_TRAIT",
            "added_hole": added[0],
            "added_trait": added[1],
        })
        skill["refutations"] = refutations[-20:]
        return {
            "status": "NARROWED",
            "skill_id": skill_id,
            "added_hole": added[0],
            "added_trait": added[1],
            "required_hole_traits": required,
        }

    # No observable separates the positive support from the counterexample -> fail closed
    skill["status"] = STATUS_QUARANTINED
    refutations.append({
        "reason": reason,
        "counterexample_traits": {
            k: sorted(set(str(x) for x in v))
            for k, v in counterexample_traits.items()
        },
        "repair": "QUARANTINED__NO_SEPARATING_OBSERVABLE",
    })
    skill["refutations"] = refutations[-20:]
    return {"status": "QUARANTINED", "skill_id": skill_id}


# ---------------------------------------------------------------------------
# Multi-statement block skills (mode "blk") — tree-rewrite morphisms
# ---------------------------------------------------------------------------

def _iter_stmt_lists(root: ast.AST) -> Iterable[list[ast.stmt]]:
    """Yield every statement list appearing as a body/orelse/finalbody field."""
    for node in ast.walk(root):
        for field_name in ("body", "orelse", "finalbody"):
            sub = getattr(node, field_name, None)
            if (
                isinstance(sub, list)
                and sub
                and all(isinstance(x, ast.stmt) for x in sub)
            ):
                yield sub


_BLK_FRAGMENT_CACHE: dict[tuple[str, str], tuple[ast.AST, ast.AST]] = {}


def propose_block_skills(
    store: Mapping[str, Any],
    target_tree: ast.AST,
    *,
    site_lineno: int,
    expr_traits: Mapping[str, Sequence[str]] | None = None,
    exception_type: str = "",
) -> list[dict[str, Any]]:
    """Propose multi-statement block rewrites anchored at ``site_lineno``.

    Slides a contiguous window of statements over every statement list in
    ``target_tree``. Any window whose structural skeleton unifies with an
    admitted block skill's before-pattern yields an instantiated after-block
    splice. The window must CONTAIN ``site_lineno`` (fail-closed anchoring:
    no site, no proposal).

    Returns dicts with ``node`` (list of new stmts, deepcopied and located),
    ``code`` (unparsed after-block), ``span`` = (start_lineno, end_lineno,
    window_code, window_len) for the engine-side splice, ``bound_holes`` and
    ``bound_traits``.
    """
    skills = [
        s
        for s in (store.get("skills") or {}).values()
        if s.get("mode") == "blk" and s.get("status") != STATUS_QUARANTINED
    ]
    if not skills:
        return []

    target_ln = int(site_lineno)
    proposals: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    ordered_skills = sorted(
        skills,
        key=lambda s: (
            s.get("status") == STATUS_NARROWED,
            int(s.get("support_count", 0)),
            len(s.get("required_hole_traits") or {}),
        ),
        reverse=True,
    )

    # Pre-parse block patterns once (cached) and collect only window lengths actually needed
    parsed_skills: list[tuple[dict[str, Any], ast.AST, ast.AST, int, tuple[type, ...]]] = []
    needed_lens: set[int] = set()
    for skill in ordered_skills:
        exc_hint = str(skill.get("exception_type_hint") or "")
        if exc_hint and exception_type and exc_hint != exception_type:
            if exc_hint != "AssertionError":
                continue
        bp_s = str(skill.get("before_pattern") or "")
        ap_s = str(skill.get("after_pattern") or "")
        ck = (bp_s, ap_s)
        cached = _BLK_FRAGMENT_CACHE.get(ck)
        if cached is None:
            try:
                cached = (_parse_fragment(bp_s, "blk"), _parse_fragment(ap_s, "blk"))
            except (SyntaxError, SkillStoreError):
                continue
            if len(_BLK_FRAGMENT_CACHE) < 1024:
                _BLK_FRAGMENT_CACHE[ck] = cached
        b_pat, a_pat = cached
        wlen = len(b_pat.body)
        if wlen <= 0:
            continue
        needed_lens.add(wlen)
        parsed_skills.append((skill, b_pat, a_pat, wlen, tuple(type(st) for st in b_pat.body)))

    if not parsed_skills:
        return []

    # Pre-index ONLY statement windows that actually contain `site_lineno` ONCE per call!
    windows_by_sig: dict[tuple[int, tuple[type, ...]], list[tuple[int, int, list[ast.stmt]]]] = {}
    for stmt_list in _iter_stmt_lists(target_tree):
        n_st = len(stmt_list)
        first_ln = int(getattr(stmt_list[0], "lineno", 0) or 0)
        last_ln = int(getattr(stmt_list[-1], "end_lineno", getattr(stmt_list[-1], "lineno", 0)) or 0)
        if not (first_ln <= target_ln <= last_ln):
            continue
        for wlen in needed_lens:
            if n_st < wlen:
                continue
            for i in range(n_st - wlen + 1):
                window = stmt_list[i : i + wlen]
                start_ln = int(getattr(window[0], "lineno", 0) or 0)
                if start_ln > target_ln:
                    break
                end_ln = int(getattr(window[-1], "end_lineno", getattr(window[-1], "lineno", 0)) or 0)
                if end_ln < target_ln:
                    continue
                sig_k = (wlen, tuple(type(st) for st in window))
                windows_by_sig.setdefault(sig_k, []).append((start_ln, end_ln, window))

    if not windows_by_sig:
        return []

    file_occ: dict[str, int] | None = None
    has_alpha = any(skill.get("alpha_locals") for skill, *_ in parsed_skills)
    if has_alpha:
        file_occ = {}
        for node in ast.walk(target_tree):
            if isinstance(node, ast.Name):
                file_occ[node.id] = file_occ.get(node.id, 0) + 1

    for skill, b_pat, a_pat, window_len, pat_sig in parsed_skills:
        cand_windows = windows_by_sig.get((window_len, pat_sig))
        if not cand_windows:
            continue
        req_traits = skill.get("required_hole_traits") or {}
        pat_locals = [str(x) for x in (skill.get("alpha_locals") or [])]

        for start_ln, end_ln, window in cand_windows:
            # Fast structural unification on non-mutated window first when no alpha_locals!
            if not pat_locals:
                env0: dict[str, ast.AST] = {}
                b_shallow = ast.Module(body=window, type_ignores=[])
                if not _unify_ast(b_pat, b_shallow, env0):
                    continue
            b_mod = ast.Module(
                body=[copy.deepcopy(s) for s in window], type_ignores=[]
            )
            ast.fix_missing_locations(b_mod)
            alpha_map: dict[str, str] = {}
            if pat_locals:
                tgt_locals = _private_local_names(b_mod, target_tree, file_occ=file_occ)
                if len(tgt_locals) == len(pat_locals):
                    alpha_map = dict(zip(tgt_locals, pat_locals))
                    free_ids = {
                        n.id
                        for n in ast.walk(b_mod)
                        if isinstance(n, ast.Name)
                        and n.id not in tgt_locals
                    }
                    if free_ids & set(pat_locals):
                        alpha_map = {}
            unify_src = (
                _alpha_rename(b_mod, alpha_map) if alpha_map else b_mod
            )
            env: dict[str, ast.AST] = {}
            if not _unify_ast(b_pat, unify_src, env):
                continue
            _project_missing_holes(env, skill.get("hole_to_orig") or {}, b_mod)
            if _holes_of(a_pat) - env.keys():
                continue
            _inv_alpha = {v: k for k, v in alpha_map.items()}
            precondition_ok = True
            bound_traits: dict[str, list[str]] = {}
            for hid, bound_ast in env.items():
                if _inv_alpha:
                    bound_ast = _alpha_rename(bound_ast, _inv_alpha)
                unparsed = ast.unparse(bound_ast)
                observed = set(str(t) for t in (expr_traits or {}).get(unparsed, ()))
                bound_traits[hid] = sorted(observed)
                needed = set(str(t) for t in req_traits.get(hid, ()))
                if needed and not needed.issubset(observed):
                    precondition_ok = False
                    break
            if not precondition_ok:
                continue
            inst = _instantiate_ast(a_pat, env)
            if alpha_map:
                inst = _alpha_rename(inst, {v: k for k, v in alpha_map.items()})
            new_stmts = list(inst.body)
            inst_code = ast.unparse(inst)
            window_code = ast.unparse(b_mod)
            if inst_code == window_code:
                continue
            sig = hashlib.sha256(inst_code.encode("utf-8")).hexdigest()[:16]
            key = f"{skill['skill_id']}:{start_ln}:{sig}"
            if key in seen_keys:
                continue
            seen_keys.add(key)
            proposals.append({
                "skill_id": skill["skill_id"],
                "node": new_stmts,
                "code": inst_code,
                "span": (start_ln, end_ln, window_code, window_len),
                "bound_holes": {
                    k: ast.unparse(_alpha_rename(v, _inv_alpha) if _inv_alpha else v)
                    for k, v in env.items()
                },
                "bound_traits": bound_traits,
            })
    return proposals


def propose_guard_insertion_skills(
    store: Mapping[str, Any],
    target_source: str,
    *,
    func_name: str | None = None,
    exception_type: str = "",
    max_proposals: int = 24,
) -> list[dict[str, Any]]:
    """Propose parameter-bound entry-guard insertions learned via `mode='guard_ins'`.

    Binds alpha-canonical parameter holes `__BRAIN_HOLE_i__` to parameters of target
    functions (skipping `self`/`cls` unless matched explicitly), preserving zero
    foreign-identifier grafting and exact syntactic validity via `ast.unparse`.
    """
    skills = [
        s
        for s in (store.get("skills") or {}).values()
        if s.get("mode") == "guard_ins" and s.get("status") != STATUS_QUARANTINED
    ]
    if not skills:
        return []
    try:
        base_tree = ast.parse(target_source)
    except SyntaxError:
        return []
    ordered_skills = sorted(
        skills,
        key=lambda s: (
            s.get("status") == STATUS_NARROWED,
            int(s.get("support_count", 0)),
        ),
        reverse=True,
    )
    proposals: list[dict[str, Any]] = []
    seen: set[str] = set()
    for skill in ordered_skills:
        if len(proposals) >= max_proposals:
            break
        exc_hint = str(skill.get("exception_type_hint") or "")
        if exc_hint and exception_type and exc_hint != exception_type:
            if exc_hint != "AssertionError":
                continue
        try:
            a_pat = ast.parse(str(skill["after_pattern"]))
        except SyntaxError:
            continue
        hole_to_orig = dict(skill.get("hole_to_orig") or {})
        holes = sorted(hole_to_orig.keys())
        if not holes or len(holes) > 2:
            continue
        p_indices = list(skill.get("param_indices") or ())
        for fn_idx, fn_nd in enumerate(ast.walk(base_tree)):
            if not isinstance(fn_nd, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if func_name and fn_nd.name != func_name:
                continue
            raw_params = _extract_param_names(fn_nd)
            cand_params = [p for p in raw_params if p not in ("self", "cls")]
            if len(cand_params) < len(holes):
                continue
            bindings: list[dict[str, str]] = []
            # Priority 1: matching parameter names
            orig_names = [hole_to_orig[h] for h in holes]
            if all(on in raw_params for on in orig_names):
                bindings.append(dict(zip(holes, orig_names)))
            # Priority 2: matching parameter position
            if len(p_indices) == len(holes) and all(0 <= pi < len(raw_params) for pi in p_indices):
                pos_names = [raw_params[pi] for pi in p_indices]
                if len(set(pos_names)) == len(holes) and pos_names[0] not in ("self", "cls"):
                    bm = dict(zip(holes, pos_names))
                    if bm not in bindings:
                        bindings.append(bm)
            # Priority 3: remaining alpha-renamed parameters (bounded for arity 1..2)
            if len(holes) == 1:
                for p in cand_params[:4]:
                    bm = {holes[0]: p}
                    if bm not in bindings:
                        bindings.append(bm)
            for bm in bindings:
                if len(proposals) >= max_proposals:
                    break
                inst_mod = _alpha_rename(copy.deepcopy(a_pat), bm)
                # Skip if exact guard already exists at top of function
                ins_at = 1 if (fn_nd.body and _is_docstring_stmt(fn_nd.body[0])) else 0
                if len(fn_nd.body) >= ins_at + len(inst_mod.body):
                    head_dump = [_ast_dump_structural(s) for s in fn_nd.body[ins_at : ins_at + len(inst_mod.body)]]
                    pat_dump = [_ast_dump_structural(s) for s in inst_mod.body]
                    if head_dump == pat_dump:
                        continue
                # Splice cleanly into source lines preserving original formatting around function
                src_lines = target_source.splitlines(keepends=True)
                anchor_stmt = fn_nd.body[ins_at] if ins_at < len(fn_nd.body) else fn_nd.body[-1]
                alno = int(getattr(anchor_stmt, "lineno", fn_nd.lineno + 1))
                acol = int(getattr(anchor_stmt, "col_offset", fn_nd.col_offset + 4))
                indent_str = " " * acol
                guard_code = ast.unparse(inst_mod)
                guard_lines = [
                    (indent_str + gl + "\n") if gl.strip() else "\n"
                    for gl in guard_code.splitlines()
                ]
                patched_lines = src_lines[: alno - 1] + guard_lines + src_lines[alno - 1 :]
                patched_src = "".join(patched_lines)
                try:
                    ast.parse(patched_src)
                except SyntaxError:
                    continue
                key = f"{skill['skill_id']}:{fn_nd.name}:{hashlib.sha256(patched_src.encode('utf-8')).hexdigest()[:12]}"
                if key in seen:
                    continue
                seen.add(key)
                proposals.append({
                    "skill_id": skill["skill_id"],
                    "function": fn_nd.name,
                    "lineno": alno,
                    "code": guard_code,
                    "patched_source": patched_src,
                    "bound_holes": dict(bm),
                    "bound_traits": {h: ["param_guard"] for h in holes},
                })
    return proposals


def _plotkin_lgg_ast(
    n1: ast.AST,
    n2: ast.AST,
    pair_to_hole: dict[tuple[str, str], str],
    hole_to_kind: dict[str, str],
) -> ast.AST | None:
    """Simultaneous Plotkin anti-unification (least general generalization) of two ASTs.

    Never collapses operator constructors (Add/Sub, Lt/Gt, And/Or) or statements into bare
    wildcards; only abstracts mismatched `ast.expr` subtrees into shared canonical holes
    `__BRAIN_HOLE_k__` so repeated pairs `(x, y)` across before/after stay linked.
    """
    if type(n1) is not type(n2):
        if isinstance(n1, ast.expr) and isinstance(n2, ast.expr):
            key = (_ast_dump_structural(n1), _ast_dump_structural(n2))
            hid = pair_to_hole.get(key)
            if hid is None:
                hid = f"{_HOLE_PREFIX}{len(pair_to_hole)}__"
                pair_to_hole[key] = hid
                hole_to_kind[hid] = "expr"
            return ast.Name(id=hid, ctx=ast.Load())
        return None

    # Exact structural equality (unless already a hole placeholder whose numbering differs)
    if isinstance(n1, ast.Name) and isinstance(n2, ast.Name):
        if n1.id == n2.id and not n1.id.startswith(_HOLE_PREFIX):
            return ast.Name(id=n1.id, ctx=copy.deepcopy(n1.ctx))
        if isinstance(n1.ctx, ast.Load) and isinstance(n2.ctx, ast.Load):
            key = (_ast_dump_structural(n1), _ast_dump_structural(n2))
            hid = pair_to_hole.get(key)
            if hid is None:
                hid = f"{_HOLE_PREFIX}{len(pair_to_hole)}__"
                pair_to_hole[key] = hid
                hole_to_kind[hid] = "name"
            return ast.Name(id=hid, ctx=ast.Load())
        return None

    if isinstance(n1, ast.Constant) and isinstance(n2, ast.Constant):
        if type(n1.value) is type(n2.value) and n1.value == n2.value:
            return ast.Constant(value=n1.value)
        key = (_ast_dump_structural(n1), _ast_dump_structural(n2))
        hid = pair_to_hole.get(key)
        if hid is None:
            hid = f"{_HOLE_PREFIX}{len(pair_to_hole)}__"
            pair_to_hole[key] = hid
            hole_to_kind[hid] = "const"
        return ast.Name(id=hid, ctx=ast.Load())

    # Preserve exact operator / cmpop / boolop / unaryop constructors
    if isinstance(n1, (ast.operator, ast.cmpop, ast.boolop, ast.unaryop, ast.expr_context)):
        return copy.deepcopy(n1)

    kwargs: dict[str, Any] = {}
    for fname, v1 in ast.iter_fields(n1):
        v2 = getattr(n2, fname)
        if fname == "ctx":
            kwargs[fname] = copy.deepcopy(v1)
        elif isinstance(v1, ast.AST) and isinstance(v2, ast.AST):
            sub = _plotkin_lgg_ast(v1, v2, pair_to_hole, hole_to_kind)
            if sub is None:
                if isinstance(n1, ast.expr):
                    key = (_ast_dump_structural(n1), _ast_dump_structural(n2))
                    hid = pair_to_hole.get(key)
                    if hid is None:
                        hid = f"{_HOLE_PREFIX}{len(pair_to_hole)}__"
                        pair_to_hole[key] = hid
                        hole_to_kind[hid] = "expr"
                    return ast.Name(id=hid, ctx=ast.Load())
                return None
            kwargs[fname] = sub
        elif isinstance(v1, list) and isinstance(v2, list):
            if len(v1) != len(v2):
                if isinstance(n1, ast.expr):
                    key = (_ast_dump_structural(n1), _ast_dump_structural(n2))
                    hid = pair_to_hole.get(key)
                    if hid is None:
                        hid = f"{_HOLE_PREFIX}{len(pair_to_hole)}__"
                        pair_to_hole[key] = hid
                        hole_to_kind[hid] = "expr"
                    return ast.Name(id=hid, ctx=ast.Load())
                return None
            out_lst = []
            for i1, i2 in zip(v1, v2):
                if isinstance(i1, ast.AST) and isinstance(i2, ast.AST):
                    sub = _plotkin_lgg_ast(i1, i2, pair_to_hole, hole_to_kind)
                    if sub is None:
                        if isinstance(n1, ast.expr):
                            key = (_ast_dump_structural(n1), _ast_dump_structural(n2))
                            hid = pair_to_hole.get(key)
                            if hid is None:
                                hid = f"{_HOLE_PREFIX}{len(pair_to_hole)}__"
                                pair_to_hole[key] = hid
                                hole_to_kind[hid] = "expr"
                            return ast.Name(id=hid, ctx=ast.Load())
                        return None
                    out_lst.append(sub)
                elif i1 == i2:
                    out_lst.append(copy.deepcopy(i1))
                else:
                    return None
            kwargs[fname] = out_lst
        elif v1 == v2:
            kwargs[fname] = copy.deepcopy(v1)
        else:
            if isinstance(n1, ast.expr):
                key = (_ast_dump_structural(n1), _ast_dump_structural(n2))
                hid = pair_to_hole.get(key)
                if hid is None:
                    hid = f"{_HOLE_PREFIX}{len(pair_to_hole)}__"
                    pair_to_hole[key] = hid
                    hole_to_kind[hid] = "expr"
                return ast.Name(id=hid, ctx=ast.Load())
            return None
    node = type(n1)(**kwargs)
    ast.fix_missing_locations(node)
    return node


def _is_bare_hole(node: ast.AST) -> bool:
    return isinstance(node, ast.Name) and node.id.startswith(_HOLE_PREFIX)


def _non_hole_ast_nodes(node: ast.AST) -> int:
    cnt = 0
    for nd in ast.walk(node):
        if isinstance(nd, ast.expr_context):
            continue
        if isinstance(nd, ast.Name) and nd.id.startswith(_HOLE_PREFIX):
            continue
        cnt += 1
    return cnt


def sleep_consolidate_skills(
    store: dict[str, Any],
    *,
    prune_quarantined: bool = False,
    max_pairs: int = 2000,
) -> dict[str, Any]:
    """2nd-order Wake-Sleep Plotkin anti-unification + drift-aware consolidation.

    Pairs admitted `expr`/`stmt`/`blk` skills, synthesizes their least general
    generalization (LGG) when non-trivial (`>=1` shared structural constructor,
    `0` unbound after-holes, exact bidirectional round-trip verification against
    both parent skills, strict description-length reduction), and optionally prunes
    quarantined skills (`SKILL-KD`-style drift control).
    """
    skills_dict = store.setdefault("skills", {})
    quarantined_pruned = 0
    if prune_quarantined:
        qids = [sid for sid, s in list(skills_dict.items()) if s.get("status") == STATUS_QUARANTINED]
        for qid in qids:
            del skills_dict[qid]
            quarantined_pruned += 1

    active = [
        s for s in skills_dict.values()
        if s.get("status") != STATUS_QUARANTINED
        and s.get("mode") in ("expr", "stmt", "blk")
    ]
    parsed: list[tuple[dict[str, Any], ast.AST, ast.AST]] = []
    for s in active:
        mode = str(s.get("mode"))
        try:
            bp = _parse_fragment(str(s["before_pattern"]), mode)
            ap = _parse_fragment(str(s["after_pattern"]), mode)
            parsed.append((s, bp, ap))
        except Exception:
            continue

    induced_ids: list[str] = []
    merged_pairs = 0
    mdl_chars_saved = 0
    cross_repo_lgg = 0
    checked = 0

    for i in range(len(parsed)):
        s1, b1, a1 = parsed[i]
        m1 = str(s1["mode"])
        for j in range(i + 1, len(parsed)):
            if checked >= max_pairs:
                break
            s2, b2, a2 = parsed[j]
            if str(s2["mode"]) != m1:
                continue
            if type(b1) is not type(b2) or type(a1) is not type(a2):
                continue
            checked += 1
            pair_to_hole: dict[tuple[str, str], str] = {}
            hole_to_kind: dict[str, str] = {}
            b_lgg = _plotkin_lgg_ast(b1, b2, pair_to_hole, hole_to_kind)
            if b_lgg is None or _is_bare_hole(b_lgg):
                continue
            a_lgg = _plotkin_lgg_ast(a1, a2, pair_to_hole, hole_to_kind)
            if a_lgg is None or _is_bare_hole(a_lgg):
                continue
            # Anti-overfit guards: require shared operator/structure & zero unbound after-holes
            if _non_hole_ast_nodes(b_lgg) < 2 or _non_hole_ast_nodes(a_lgg) < 1:
                continue
            b_holes = _holes_of(b_lgg)
            a_holes = _holes_of(a_lgg)
            if not b_holes or (a_holes - b_holes):
                continue
            if _ast_dump_structural(b_lgg) == _ast_dump_structural(a_lgg):
                continue
            # Must generalize cleanly back to BOTH parents!
            e1: dict[str, ast.AST] = {}
            e2: dict[str, ast.AST] = {}
            if not (_unify_ast(b_lgg, b1, e1) and _unify_ast(b_lgg, b2, e2)):
                continue
            if _ast_dump_structural(_instantiate_ast(a_lgg, e1)) != _ast_dump_structural(a1):
                continue
            if _ast_dump_structural(_instantiate_ast(a_lgg, e2)) != _ast_dump_structural(a2):
                continue
            b_code = ast.unparse(b_lgg)
            a_code = ast.unparse(a_lgg)
            if b_code == a_code:
                continue
            if b_code == s1["before_pattern"] and a_code == s1["after_pattern"]:
                sub_seen = set(s1.get("subsumed_skills") or ())
                if s2["skill_id"] not in sub_seen:
                    s1["subsumed_skills"] = sorted(sub_seen | {s2["skill_id"]})
                    s1["support_count"] = max(
                        int(s1.get("support_count", 1)) + 1,
                        1 + len(s1["subsumed_skills"]),
                    )
                    merged_pairs += 1
                continue
            if b_code == s2["before_pattern"] and a_code == s2["after_pattern"]:
                sub_seen = set(s2.get("subsumed_skills") or ())
                if s1["skill_id"] not in sub_seen:
                    s2["subsumed_skills"] = sorted(sub_seen | {s1["skill_id"]})
                    s2["support_count"] = max(
                        int(s2.get("support_count", 1)) + 1,
                        1 + len(s2["subsumed_skills"]),
                    )
                    merged_pairs += 1
                continue
            # Strict MDL char check
            parent_len = (
                len(str(s1["before_pattern"])) + len(str(s1["after_pattern"]))
                + len(str(s2["before_pattern"])) + len(str(s2["after_pattern"]))
            )
            lgg_len = len(b_code) + len(a_code)
            if lgg_len >= parent_len:
                continue
            sig_payload = json.dumps(
                {"mode": m1, "before": b_code, "after": a_code, "pos": m1},
                sort_keys=True,
            )
            sid = "skill_" + hashlib.sha256(sig_payload.encode("utf-8")).hexdigest()[:12]
            repos: set[str] = set()
            for ps in (s1, s2):
                for pv in (ps.get("provenance_examples") or ()):
                    if isinstance(pv, Mapping) and pv.get("repo"):
                        repos.add(str(pv["repo"]))
            existing = skills_dict.get(sid)
            if existing is not None:
                parents_seen = set(existing.get("lgg_parents") or ())
                new_p = {s1["skill_id"], s2["skill_id"]} - parents_seen
                if new_p:
                    existing["lgg_parents"] = sorted(parents_seen | new_p)
                    existing["support_count"] = max(
                        int(existing.get("support_count", 1)),
                        len(existing["lgg_parents"]),
                    )
                    merged_pairs += 1
                continue
            rec: dict[str, Any] = {
                "skill_id": sid,
                "status": STATUS_PROVISIONAL,
                "mode": m1,
                "ast_position": m1,
                "before_pattern": b_code,
                "after_pattern": a_code,
                "hole_kinds": dict(hole_to_kind),
                "hole_to_orig": {h: h for h in hole_to_kind},
                "alpha_locals": [],
                "hole_dataflow": _hole_dataflow_tags(b_lgg, a_lgg),
                "required_hole_traits": {},
                "support_hole_traits": {},
                "exception_type_hint": (
                    s1.get("exception_type_hint", "")
                    if s1.get("exception_type_hint") == s2.get("exception_type_hint")
                    else ""
                ),
                "angelic_kind_hint": "",
                "support_count": int(s1.get("support_count", 1)) + int(s2.get("support_count", 1)),
                "lgg_parents": sorted([s1["skill_id"], s2["skill_id"]]),
                "refutations": [],
                "provenance_examples": (
                    list(s1.get("provenance_examples") or ())[:3]
                    + list(s2.get("provenance_examples") or ())[:3]
                ),
                "external_model_dependency": False,
                "parameters_stored": 0,
            }
            skills_dict[sid] = rec
            induced_ids.append(sid)
            merged_pairs += 1
            mdl_chars_saved += parent_len - lgg_len
            if len(repos) >= 2:
                cross_repo_lgg += 1

    return {
        "pairs_checked": checked,
        "merged_pairs": merged_pairs,
        "induced_lgg_skills": len(induced_ids),
        "induced_skill_ids": induced_ids,
        "cross_repo_lgg": cross_repo_lgg,
        "mdl_chars_saved": mdl_chars_saved,
        "quarantined_pruned": quarantined_pruned,
        "total_skills": len(skills_dict),
        "weights": 0,
    }


def govern_skill_library_drift(
    store: dict[str, Any],
    *,
    max_active_skills: int = 240,
    max_refutations_per_skill: int = 8,
) -> dict[str, Any]:
    """Enforce Library-Drift governance (arXiv:2605.19576) over the active skill bank.

    Prevents unbounded retrieval degradation by:
      1. Retiring `QUARANTINED` skills or skills exceeding `max_refutations_per_skill`;
      2. Scoring remaining skills by `(support_count, lgg_bonus, -refutations, -ast_len)`
         and enforcing a bounded active-cap `max_active_skills`.
    """
    skills_dict = store.setdefault("skills", {})
    before_count = len(skills_dict)
    retired_quarantined = 0
    retired_high_fp = 0
    for sid in list(skills_dict.keys()):
        rec = skills_dict[sid]
        if rec.get("status") == STATUS_QUARANTINED:
            del skills_dict[sid]
            retired_quarantined += 1
        elif len(rec.get("refutations") or ()) >= max_refutations_per_skill:
            del skills_dict[sid]
            retired_high_fp += 1

    retired_cap = 0
    if len(skills_dict) > max_active_skills:
        ranked = sorted(
            skills_dict.items(),
            key=lambda kv: (
                int(kv[1].get("support_count", 1)),
                1 if kv[1].get("lgg_parents") else 0,
                1 if kv[1].get("status") == STATUS_NARROWED else 0,
                -len(kv[1].get("refutations") or ()),
                -len(str(kv[1].get("before_pattern") or "")),
            ),
            reverse=True,
        )
        keep_ids = {sid for sid, _ in ranked[:max_active_skills]}
        for sid in list(skills_dict.keys()):
            if sid not in keep_ids:
                del skills_dict[sid]
                retired_cap += 1

    return {
        "schema": "BRAIN_LIBRARY_DRIFT_GOVERNANCE_V1",
        "before_count": before_count,
        "after_count": len(skills_dict),
        "retired_quarantined": retired_quarantined,
        "retired_high_fp": retired_high_fp,
        "retired_cap": retired_cap,
        "max_active_skills": max_active_skills,
        "weights": 0,
    }


def extract_delta_micro_ops(
    before_source: str,
    after_source: str,
    *,
    max_ops: int = 16,
) -> list[dict[str, str]]:
    """Extract portable sub-expression ΔAST micro-operators from ANY verified diff.

    Captures exact algebraic local edits inside arbitrary outer contexts (`swap_cmp`,
    `swap_binop`, `swap_boolop`, `swap_augassign`, `swap_unaryop`, `swap_bool_const`,
    `shift_int_const`, `ifexp_none_default`, `wrap_none_check`, `negate_expr`,
    `unnegate_expr`, `wrap_method`, `swap_method`, `wrap_call`, `swap_call_name`,
    `dict_sub_to_get`, `extend_boolop`, `insert_guard_if`, `slice_bound_shift`,
    `add_kwarg_const`) together with parent statement context for `MemRL` retrieval.
    """
    try:
        bt = ast.parse(before_source)
        at = ast.parse(after_source)
    except SyntaxError:
        return []
    ops: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def _emit(kind: str, before_pat: str, after_pat: str, ctx: str = "Any") -> None:
        if len(ops) >= max_ops or before_pat == after_pat:
            return
        k = (kind, f"{before_pat}=>{after_pat}")
        if k in seen:
            return
        seen.add(k)
        ops.append({
            "kind": kind,
            "before": before_pat,
            "after": after_pat,
            "ctx": ctx,
            "sig": f"{kind}:{before_pat}=>{after_pat}",
        })

    def _walk_pair(bn: ast.AST, an: ast.AST, ctx: str = "Module") -> None:
        if len(ops) >= max_ops:
            return
        cur_ctx = type(bn).__name__ if isinstance(bn, ast.stmt) else ctx
        bd, ad = _ast_dump_structural(bn), _ast_dump_structural(an)
        if bd == ad:
            return
        if isinstance(bn, ast.Compare) and isinstance(an, ast.Compare):
            if len(bn.ops) == 1 and len(an.ops) == 1 and type(bn.ops[0]) is not type(an.ops[0]):
                if _ast_dump_structural(bn.left) == _ast_dump_structural(an.left) and _ast_dump_structural(bn.comparators[0]) == _ast_dump_structural(an.comparators[0]):
                    _emit("swap_cmp", type(bn.ops[0]).__name__, type(an.ops[0]).__name__, cur_ctx)
                    return
        if isinstance(bn, ast.BinOp) and isinstance(an, ast.BinOp) and type(bn.op) is not type(an.op):
            if _ast_dump_structural(bn.left) == _ast_dump_structural(an.left) and _ast_dump_structural(bn.right) == _ast_dump_structural(an.right):
                _emit("swap_binop", type(bn.op).__name__, type(an.op).__name__, cur_ctx)
                return
        if isinstance(bn, ast.AugAssign) and isinstance(an, ast.AugAssign) and type(bn.op) is not type(an.op):
            if _ast_dump_structural(bn.target) == _ast_dump_structural(an.target) and _ast_dump_structural(bn.value) == _ast_dump_structural(an.value):
                _emit("swap_augassign", type(bn.op).__name__, type(an.op).__name__, cur_ctx)
                return
        if isinstance(bn, ast.UnaryOp) and isinstance(an, ast.UnaryOp) and type(bn.op) is not type(an.op):
            if _ast_dump_structural(bn.operand) == _ast_dump_structural(an.operand):
                _emit("swap_unaryop", type(bn.op).__name__, type(an.op).__name__, cur_ctx)
                return
        if isinstance(bn, ast.Constant) and isinstance(an, ast.Constant):
            if isinstance(bn.value, bool) and isinstance(an.value, bool) and bn.value != an.value:
                _emit("swap_bool_const", str(bn.value), str(an.value), cur_ctx)
                return
            if (
                isinstance(bn.value, int) and not isinstance(bn.value, bool)
                and isinstance(an.value, int) and not isinstance(an.value, bool)
                and abs(an.value - bn.value) == 1 and abs(bn.value) <= 16
            ):
                delta = "+1" if an.value > bn.value else "-1"
                _emit("shift_int_const", str(bn.value), f"{bn.value}{delta}", cur_ctx)
                return
        # `x` -> `x + 1` or `x - 1` (e.g. `range(n)` -> `range(n + 1)`)
        if isinstance(bn, ast.expr) and isinstance(an, ast.BinOp) and isinstance(an.op, (ast.Add, ast.Sub)):
            if isinstance(an.right, ast.Constant) and an.right.value == 1 and not isinstance(an.right.value, bool):
                if _ast_dump_structural(an.left) == bd:
                    sym = "+" if isinstance(an.op, ast.Add) else "-"
                    _emit("shift_expr_one", "$0", f"$0 {sym} 1", cur_ctx)
                    return
        if isinstance(bn, ast.BinOp) and isinstance(bn.op, (ast.Add, ast.Sub)) and isinstance(an, ast.expr):
            if isinstance(bn.right, ast.Constant) and bn.right.value == 1 and not isinstance(bn.right.value, bool):
                if _ast_dump_structural(bn.left) == ad:
                    sym = "+" if isinstance(bn.op, ast.Add) else "-"
                    _emit("unshift_expr_one", f"$0 {sym} 1", "$0", cur_ctx)
                    return
        if isinstance(bn, ast.BoolOp) and isinstance(an, ast.BoolOp) and type(bn.op) is not type(an.op):
            _emit("swap_boolop", type(bn.op).__name__, type(an.op).__name__, cur_ctx)
        if isinstance(bn, ast.BoolOp) and isinstance(bn.op, ast.Or) and len(bn.values) == 2 and isinstance(an, ast.IfExp):
            if isinstance(an.test, ast.Compare) and len(an.test.ops) == 1 and isinstance(an.test.ops[0], (ast.IsNot, ast.Is)):
                if isinstance(an.test.comparators[0], ast.Constant) and an.test.comparators[0].value is None:
                    _emit("ifexp_none_default", "$0 or $1", "$0 if $0 is not None else $1", cur_ctx)
                    return
        if isinstance(bn, ast.expr) and isinstance(an, ast.Compare) and len(an.ops) == 1:
            if isinstance(an.ops[0], (ast.IsNot, ast.Is)) and isinstance(an.comparators[0], ast.Constant) and an.comparators[0].value is None:
                if _ast_dump_structural(an.left) == bd:
                    op_s = "is not None" if isinstance(an.ops[0], ast.IsNot) else "is None"
                    _emit("wrap_none_check", "$0", f"$0 {op_s}", cur_ctx)
                    return
        if isinstance(bn, ast.expr) and isinstance(an, ast.UnaryOp) and isinstance(an.op, ast.Not):
            if _ast_dump_structural(an.operand) == bd:
                _emit("negate_expr", "$0", "not $0", cur_ctx)
                return
        if isinstance(an, ast.expr) and isinstance(bn, ast.UnaryOp) and isinstance(bn.op, ast.Not):
            if _ast_dump_structural(bn.operand) == ad:
                _emit("unnegate_expr", "not $0", "$0", cur_ctx)
                return
        # `d[k]` -> `d.get(k)` or `d.get(k, const)`
        if isinstance(bn, ast.Subscript) and isinstance(an, ast.Call):
            if isinstance(an.func, ast.Attribute) and an.func.attr == "get" and 1 <= len(an.args) <= 2 and not an.keywords:
                if _ast_dump_structural(bn.value) == _ast_dump_structural(an.func.value) and _ast_dump_structural(bn.slice) == _ast_dump_structural(an.args[0]):
                    if len(an.args) == 1:
                        _emit("dict_sub_to_get", "$0[$1]", "$0.get($1)", cur_ctx)
                        return
                    if isinstance(an.args[1], ast.Constant) and an.args[1].value in (None, 0, False, ""):
                        _emit("dict_sub_to_get", "$0[$1]", f"$0.get($1, {an.args[1].value!r})", cur_ctx)
                        return
        # `x.m1(a)` -> `x.m2(a)` or `f(a)` -> `g(a)` or adding 1 constant kwarg
        if isinstance(bn, ast.Call) and isinstance(an, ast.Call):
            if (
                isinstance(bn.func, ast.Attribute) and isinstance(an.func, ast.Attribute)
                and bn.func.attr != an.func.attr
                and _ast_dump_structural(bn.func.value) == _ast_dump_structural(an.func.value)
                and len(bn.args) == len(an.args)
                and all(_ast_dump_structural(x) == _ast_dump_structural(y) for x, y in zip(bn.args, an.args))
            ):
                _emit("swap_method", f".{bn.func.attr}", f".{an.func.attr}", cur_ctx)
                return
            if (
                isinstance(bn.func, ast.Name) and isinstance(an.func, ast.Name)
                and bn.func.id != an.func.id
                and len(bn.args) == len(an.args)
                and all(_ast_dump_structural(x) == _ast_dump_structural(y) for x, y in zip(bn.args, an.args))
            ):
                _emit("swap_call_name", bn.func.id, an.func.id, cur_ctx)
                return
            if (
                _ast_dump_structural(bn.func) == _ast_dump_structural(an.func)
                and len(bn.args) == len(an.args)
                and len(an.keywords) == len(bn.keywords) + 1
                and all(_ast_dump_structural(x) == _ast_dump_structural(y) for x, y in zip(bn.args, an.args))
            ):
                b_kws = {kw.arg for kw in bn.keywords}
                added = [kw for kw in an.keywords if kw.arg and kw.arg not in b_kws]
                if len(added) == 1 and isinstance(added[0].value, ast.Constant) and added[0].value.value in (True, False, None, 0, 1, ""):
                    fn_lbl = bn.func.attr if isinstance(bn.func, ast.Attribute) else (bn.func.id if isinstance(bn.func, ast.Name) else "")
                    if fn_lbl:
                        _emit("add_kwarg_const", fn_lbl, f"{fn_lbl}(..., {added[0].arg}={added[0].value.value!r})", cur_ctx)
                        return
        if isinstance(bn, ast.expr) and isinstance(an, ast.Call):
            if isinstance(an.func, ast.Attribute) and _ast_dump_structural(an.func.value) == bd and not an.args and not an.keywords:
                _emit("wrap_method", "$0", f"$0.{an.func.attr}()", cur_ctx)
                return
            if isinstance(an.func, ast.Name) and len(an.args) == 1 and not an.keywords and _ast_dump_structural(an.args[0]) == bd:
                _emit("wrap_call", "$0", f"{an.func.id}($0)", cur_ctx)
                return
        if isinstance(bn, ast.BoolOp) and isinstance(an, ast.BoolOp) and type(bn.op) is type(an.op) and len(an.values) == len(bn.values) + 1:
            _emit("extend_boolop", type(bn.op).__name__, f"{type(an.op).__name__}+1", cur_ctx)
        if type(bn) is type(an):
            for fname, bv in ast.iter_fields(bn):
                if fname == "ctx":
                    continue
                av = getattr(an, fname)
                if isinstance(bv, ast.AST) and isinstance(av, ast.AST):
                    _walk_pair(bv, av, cur_ctx)
                elif isinstance(bv, list) and isinstance(av, list):
                    if len(bv) == len(av):
                        for bi, ai in zip(bv, av):
                            if isinstance(bi, ast.AST) and isinstance(ai, ast.AST):
                                _walk_pair(bi, ai, cur_ctx)
                    elif fname == "body" and all(isinstance(x, ast.stmt) for x in bv + av):
                        bs, as_ = _trim_changed_slice(bv, av)
                        if not bs and 1 <= len(as_) <= 4 and all(isinstance(s, ast.If) for s in as_):
                            first_if = as_[0]
                            has_raise = any(isinstance(x, ast.Raise) for x in ast.walk(first_if))
                            has_ret = any(isinstance(x, ast.Return) for x in ast.walk(first_if))
                            eff = "raise" if has_raise else ("return" if has_ret else "body")
                            _emit("insert_guard_if", "<slot>", f"if <cond>: {eff}", cur_ctx)
                        elif len(bs) == len(as_):
                            for bi, ai in zip(bs, as_):
                                _walk_pair(bi, ai, cur_ctx)
                        else:
                            # Align functions/classes by name so multi-hunk files still yield exact ΔAST ops
                            b_map = {n.name: n for n in bs if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
                            for an_i in as_:
                                nm = getattr(an_i, "name", None)
                                if nm and nm in b_map:
                                    _walk_pair(b_map[nm], an_i, cur_ctx)

    _walk_pair(bt, at)
    return ops


# ---------------------------------------------------------------------------
# Phase BE: Executable `MemRL` Q-Value ΔAST Micro-Op Bank + JIT `git log` Miner
# ---------------------------------------------------------------------------

_CMP_CLS_MAP: dict[str, type[ast.cmpop]] = {
    "Lt": ast.Lt, "LtE": ast.LtE, "Gt": ast.Gt, "GtE": ast.GtE,
    "Eq": ast.Eq, "NotEq": ast.NotEq, "Is": ast.Is, "IsNot": ast.IsNot,
    "In": ast.In, "NotIn": ast.NotIn,
}
_BIN_CLS_MAP: dict[str, type[ast.operator]] = {
    "Add": ast.Add, "Sub": ast.Sub, "Mult": ast.Mult, "Div": ast.Div,
    "FloorDiv": ast.FloorDiv, "Mod": ast.Mod, "Pow": ast.Pow,
    "BitAnd": ast.BitAnd, "BitOr": ast.BitOr, "BitXor": ast.BitXor,
    "LShift": ast.LShift, "RShift": ast.RShift,
}
_BOOL_CLS_MAP: dict[str, type[ast.boolop]] = {"And": ast.And, "Or": ast.Or}
_UNARY_CLS_MAP: dict[str, type[ast.unaryop]] = {
    "UAdd": ast.UAdd, "USub": ast.USub, "Invert": ast.Invert, "Not": ast.Not,
}


def record_delta_micro_ops(
    store: dict[str, Any],
    before_source: str,
    after_source: str,
    *,
    exception_type: str = "",
    repo: str = "",
    reward: float = 1.0,
    alpha: float = 0.35,
) -> list[str]:
    """Record portable ΔAST micro-ops from a verified diff with `MemRL` Q-values."""
    ops = extract_delta_micro_ops(before_source, after_source)
    if not ops:
        return []
    bank = store.setdefault("micro_ops", {})
    sigs: list[str] = []
    exc_k = str(exception_type or "").strip()
    repo_k = str(repo or "").strip()
    for op in ops:
        sig = op["sig"]
        sigs.append(sig)
        rec = bank.get(sig)
        if rec is None:
            rec = {
                "kind": op["kind"],
                "before": op["before"],
                "after": op["after"],
                "sig": sig,
                "count": 0,
                "q_value": max(0.1, min(1.0, 0.55 + 0.25 * float(reward))),
                "wins": 0,
                "tries": 0,
                "repos": [],
                "ctxs": {},
                "exc_counts": {},
            }
            bank[sig] = rec
        else:
            q_old = float(rec.get("q_value", 0.5))
            rec["q_value"] = round(max(0.01, min(1.0, q_old + float(alpha) * (float(reward) - q_old))), 4)
        rec["count"] = int(rec.get("count", 0)) + 1
        if repo_k and repo_k not in rec["repos"] and len(rec["repos"]) < 64:
            rec["repos"].append(repo_k)
        ctx_k = str(op.get("ctx") or "Any")
        ctxs = rec.setdefault("ctxs", {})
        ctxs[ctx_k] = int(ctxs.get(ctx_k, 0)) + 1
        if exc_k:
            ec = rec.setdefault("exc_counts", {})
            ec[exc_k] = int(ec.get(exc_k, 0)) + 1
    return sigs


def update_delta_micro_op_q(
    store: dict[str, Any],
    sig: str,
    reward: float,
    *,
    exception_type: str = "",
    alpha: float = 0.30,
) -> float:
    """Online Monte-Carlo `MemRL` Q-value update `Q <- Q + alpha * (r - Q)`."""
    bank = store.get("micro_ops")
    if not isinstance(bank, dict) or sig not in bank:
        return 0.0
    rec = bank[sig]
    q_old = float(rec.get("q_value", 0.5))
    q_new = round(max(0.01, min(1.0, q_old + float(alpha) * (float(reward) - q_old))), 4)
    rec["q_value"] = q_new
    rec["tries"] = int(rec.get("tries", 0)) + 1
    if reward > 0.5:
        rec["wins"] = int(rec.get("wins", 0)) + 1
        exc_k = str(exception_type or "").strip()
        if exc_k:
            ec = rec.setdefault("exc_counts", {})
            ec[exc_k] = int(ec.get(exc_k, 0)) + 1
    return q_new


def _splice_ast_node(src: str, s_lines: list[str], nd: ast.AST, new_code: str) -> str:
    lno = int(getattr(nd, "lineno", 0) or 0)
    elno = int(getattr(nd, "end_lineno", lno) or lno)
    c0 = int(getattr(nd, "col_offset", 0) or 0)
    ec0 = int(getattr(nd, "end_col_offset", 0) or 0)
    if 1 <= lno <= len(s_lines) and lno == elno and 0 <= c0 <= ec0 <= len(s_lines[lno - 1]):
        orig_ln = s_lines[lno - 1]
        return "".join(s_lines[: lno - 1]) + orig_ln[:c0] + new_code + orig_ln[ec0:] + "".join(s_lines[lno:])
    if 1 <= lno <= elno <= len(s_lines):
        head = s_lines[lno - 1][:c0]
        tail = s_lines[elno - 1][ec0:]
        return "".join(s_lines[: lno - 1]) + head + new_code + tail + "".join(s_lines[elno:])
    seg = ast.get_source_segment(src, nd)
    return src.replace(seg, new_code, 1) if seg else ""


_OP_TARGET_AST_TYPES: dict[str, tuple[type, ...]] = {
    "swap_cmp": (ast.Compare,),
    "swap_binop": (ast.BinOp,),
    "swap_augassign": (ast.AugAssign,),
    "swap_boolop": (ast.BoolOp,),
    "swap_unaryop": (ast.UnaryOp,),
    "swap_bool_const": (ast.Constant,),
    "shift_int_const": (ast.Constant,),
    "shift_expr_one": (ast.Name, ast.Attribute, ast.Call),
    "unshift_expr_one": (ast.BinOp,),
    "ifexp_none_default": (ast.BoolOp,),
    "wrap_none_check": (ast.Name, ast.Attribute, ast.Subscript),
    "negate_expr": (ast.Compare, ast.Name, ast.Call, ast.Attribute),
    "unnegate_expr": (ast.UnaryOp,),
    "dict_sub_to_get": (ast.Subscript,),
    "swap_method": (ast.Call,),
    "swap_call_name": (ast.Call,),
    "wrap_method": (ast.Name, ast.Attribute, ast.Subscript),
    "wrap_call": (ast.Name, ast.Attribute, ast.Subscript),
}


def _apply_one_micro_op_to_node(
    op: dict[str, Any],
    nd: ast.AST,
    *,
    _unparse_cache: dict[int, str] | None = None,
) -> Optional[str]:
    """Execute one portable ΔAST micro-op on an AST node; returns new Python expr/stmt string."""
    def _up(node: ast.AST) -> str:
        if _unparse_cache is not None:
            k = id(node)
            s = _unparse_cache.get(k)
            if s is None:
                s = ast.unparse(node)
                _unparse_cache[k] = s
            return s
        return ast.unparse(node)

    kind = str(op.get("kind") or "")
    bp = str(op.get("before") or "")
    ap = str(op.get("after") or "")
    if kind == "swap_cmp" and isinstance(nd, ast.Compare) and len(nd.ops) == 1:
        if type(nd.ops[0]).__name__ == bp and ap in _CMP_CLS_MAP:
            orig = nd.ops
            try:
                nd.ops = [_CMP_CLS_MAP[ap]()]
                return ast.unparse(nd)
            finally:
                nd.ops = orig
    elif kind == "swap_binop" and isinstance(nd, ast.BinOp):
        if type(nd.op).__name__ == bp and ap in _BIN_CLS_MAP:
            orig = nd.op
            try:
                nd.op = _BIN_CLS_MAP[ap]()
                return ast.unparse(nd)
            finally:
                nd.op = orig
    elif kind == "swap_augassign" and isinstance(nd, ast.AugAssign):
        if type(nd.op).__name__ == bp and ap in _BIN_CLS_MAP:
            orig = nd.op
            try:
                nd.op = _BIN_CLS_MAP[ap]()
                return ast.unparse(nd)
            finally:
                nd.op = orig
    elif kind == "swap_boolop" and isinstance(nd, ast.BoolOp):
        if type(nd.op).__name__ == bp and ap in _BOOL_CLS_MAP:
            orig = nd.op
            try:
                nd.op = _BOOL_CLS_MAP[ap]()
                return ast.unparse(nd)
            finally:
                nd.op = orig
    elif kind == "swap_unaryop" and isinstance(nd, ast.UnaryOp):
        if type(nd.op).__name__ == bp and ap in _UNARY_CLS_MAP:
            orig = nd.op
            try:
                nd.op = _UNARY_CLS_MAP[ap]()
                return ast.unparse(nd)
            finally:
                nd.op = orig
    elif kind == "swap_bool_const" and isinstance(nd, ast.Constant) and isinstance(nd.value, bool):
        if str(nd.value) == bp and ap in ("True", "False"):
            return ap
    elif kind == "shift_int_const" and isinstance(nd, ast.Constant) and isinstance(nd.value, int) and not isinstance(nd.value, bool):
        if str(nd.value) == bp:
            if ap.endswith("+1"):
                return str(nd.value + 1)
            if ap.endswith("-1"):
                return str(nd.value - 1)
    elif kind == "shift_expr_one" and isinstance(nd, (ast.Name, ast.Attribute, ast.Call)):
        base_s = _up(nd)
        if ap == "$0 + 1":
            return f"({base_s} + 1)"
        if ap == "$0 - 1":
            return f"({base_s} - 1)"
    elif kind == "unshift_expr_one" and isinstance(nd, ast.BinOp) and isinstance(nd.right, ast.Constant) and nd.right.value == 1:
        if (bp == "$0 + 1" and isinstance(nd.op, ast.Add)) or (bp == "$0 - 1" and isinstance(nd.op, ast.Sub)):
            return _up(nd.left)
    elif kind == "ifexp_none_default" and isinstance(nd, ast.BoolOp) and isinstance(nd.op, ast.Or) and len(nd.values) == 2:
        a_s = _up(nd.values[0])
        b_s = _up(nd.values[1])
        return f"({a_s} if {a_s} is not None else {b_s})"
    elif kind == "wrap_none_check" and isinstance(nd, (ast.Name, ast.Attribute, ast.Subscript)):
        a_s = _up(nd)
        if ap == "$0 is not None":
            return f"({a_s} is not None)"
        if ap == "$0 is None":
            return f"({a_s} is None)"
    elif kind == "negate_expr" and isinstance(nd, (ast.Compare, ast.Name, ast.Call, ast.Attribute)):
        return f"(not ({_up(nd)}))"
    elif kind == "unnegate_expr" and isinstance(nd, ast.UnaryOp) and isinstance(nd.op, ast.Not):
        return _up(nd.operand)
    elif kind == "dict_sub_to_get" and isinstance(nd, ast.Subscript) and isinstance(nd.ctx, ast.Load):
        dv = _up(nd.value)
        ds = _up(nd.slice)
        if ap == "$0.get($1)":
            return f"{dv}.get({ds})"
        if ap.startswith("$0.get($1, ") and ap.endswith(")"):
            dflt = ap[len("$0.get($1, "):-1]
            return f"{dv}.get({ds}, {dflt})"
    elif kind == "swap_method" and isinstance(nd, ast.Call) and isinstance(nd.func, ast.Attribute):
        old_m = bp.lstrip(".")
        new_m = ap.lstrip(".")
        if nd.func.attr == old_m and new_m.isidentifier():
            orig = nd.func.attr
            try:
                nd.func.attr = new_m
                return ast.unparse(nd)
            finally:
                nd.func.attr = orig
    elif kind == "swap_call_name" and isinstance(nd, ast.Call) and isinstance(nd.func, ast.Name):
        if nd.func.id == bp and ap.isidentifier():
            orig = nd.func.id
            try:
                nd.func.id = ap
                return ast.unparse(nd)
            finally:
                nd.func.id = orig
    elif kind == "wrap_method" and isinstance(nd, (ast.Name, ast.Attribute, ast.Subscript)) and isinstance(nd.ctx, ast.Load):
        if ap.startswith("$0.") and ap.endswith("()"):
            meth = ap[3:-2]
            if meth.isidentifier():
                return f"{_up(nd)}.{meth}()"
    elif kind == "wrap_call" and isinstance(nd, (ast.Name, ast.Attribute, ast.Subscript)) and isinstance(nd.ctx, ast.Load):
        if ap.endswith("($0)"):
            fn = ap[:-4]
            if fn.isidentifier() and fn in ("int", "float", "str", "bool", "list", "tuple", "set", "len", "abs", "sorted", "reversed", "repr"):
                return f"{fn}({_up(nd)})"
    return None


_MICRO_OP_AST_CACHE: dict[tuple[int, int], ast.Module] = {}


def _cached_ast_parse(source: str) -> ast.Module:
    key = (len(source), hash(source))
    hit = _MICRO_OP_AST_CACHE.get(key)
    if hit is not None:
        return hit
    tree = ast.parse(source)
    if len(_MICRO_OP_AST_CACHE) >= 16:
        _MICRO_OP_AST_CACHE.clear()
    _MICRO_OP_AST_CACHE[key] = tree
    return tree


def propose_from_delta_micro_ops(
    store: dict[str, Any],
    source: str,
    *,
    fault_lines: Sequence[int] = (),
    exception_type: str = "",
    top_k_ops: int = 16,
    max_candidates: int = 40,
) -> list[dict[str, Any]]:
    """Two-phase `MemRL` retrieval (structural similarity × Q-value) -> executable AST patches."""
    bank = store.get("micro_ops")
    if not isinstance(bank, dict) or not bank:
        return []
    try:
        tree = _cached_ast_parse(source)
    except SyntaxError:
        return []

    target_lns = {int(x) for x in fault_lines if int(x) > 0}
    s_lines = source.splitlines(keepends=True)

    # Collect parent-statement context, candidate nodes by class, exceptions, and functions in ONE pass
    node_ctx: dict[int, str] = {}
    skip_ids: set[int] = set()
    test_ids: set[int] = set()
    range_arg_ids: set[int] = set()
    stmt_ctxs_present: set[str] = set()
    nodes_by_cls: dict[type, list[ast.AST]] = {}
    file_excs: list[str] = []
    fn_defs: list[ast.FunctionDef] = []

    def _tag_walk(nd: ast.AST, cur_stmt: str) -> None:
        lno = int(getattr(nd, "lineno", 0) or 0)
        elno = int(getattr(nd, "end_lineno", lno) or lno)
        if target_lns and lno > 0 and isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not any(lno <= fl <= elno for fl in target_lns):
                if isinstance(nd, ast.FunctionDef) and len(fn_defs) < 8:
                    fn_defs.append(nd)
                return
        nxt_stmt = type(nd).__name__ if isinstance(nd, ast.stmt) else cur_stmt
        node_ctx[id(nd)] = nxt_stmt
        in_target = not target_lns or any(lno <= fl <= elno for fl in target_lns)
        if in_target and isinstance(nd, ast.stmt):
            stmt_ctxs_present.add(type(nd).__name__)
        if isinstance(nd, ast.FunctionDef):
            fn_defs.append(nd)
        elif isinstance(nd, ast.Raise):
            if isinstance(nd.exc, ast.Call) and isinstance(nd.exc.func, ast.Name):
                if nd.exc.func.id not in file_excs:
                    file_excs.append(nd.exc.func.id)
            elif isinstance(nd.exc, ast.Name) and nd.exc.id not in file_excs:
                file_excs.append(nd.exc.id)
        if isinstance(nd, ast.Call):
            skip_ids.add(id(nd.func))
            if isinstance(nd.func, ast.Name) and nd.func.id == "range":
                for ag in nd.args:
                    range_arg_ids.add(id(ag))
        elif isinstance(nd, ast.Subscript):
            skip_ids.add(id(nd.value))
        elif isinstance(nd, (ast.If, ast.While, ast.IfExp)):
            test_ids.add(id(nd.test))
        if in_target and isinstance(nd, (ast.expr, ast.AugAssign)):
            if not (isinstance(nd, (ast.Name, ast.Attribute, ast.Subscript)) and not isinstance(getattr(nd, "ctx", None), ast.Load)):
                nodes_by_cls.setdefault(type(nd), []).append(nd)
        for ch in ast.iter_child_nodes(nd):
            _tag_walk(ch, nxt_stmt)

    _tag_walk(tree, "Module")
    for cls_list in nodes_by_cls.values():
        cls_list.sort(key=lambda n: (int(getattr(n, "lineno", 0) or 0), int(getattr(n, "col_offset", 0) or 0)))

    # Phase 1 + Phase 2 `MemRL` scoring of ops
    exc_k = str(exception_type or "").strip()
    scored_ops: list[tuple[float, dict[str, Any]]] = []
    guard_ops: list[tuple[float, dict[str, Any]]] = []
    for rec in bank.values():
        if not isinstance(rec, dict) or rec.get("kind") in ("extend_boolop", "add_kwarg_const"):
            continue
        q_val = float(rec.get("q_value", 0.5))
        cnt = max(1, int(rec.get("count", 1)))
        xrepo = len(rec.get("repos") or ())
        ctxs = rec.get("ctxs") or {}
        ctx_hit = 1.35 if (stmt_ctxs_present and any(c in stmt_ctxs_present for c in ctxs)) else 1.0
        exc_hit = 1.45 if (exc_k and int((rec.get("exc_counts") or {}).get(exc_k, 0)) > 0) else 1.0
        freq_bonus = 1.0 + 0.12 * min(cnt, 10) + 0.20 * min(xrepo, 5)
        sim = ctx_hit * exc_hit * freq_bonus
        util = 0.35 + 0.65 * q_val
        if rec.get("kind") == "insert_guard_if":
            guard_ops.append((sim * util, rec))
        else:
            scored_ops.append((sim * util, rec))

    scored_ops.sort(key=lambda x: (-x[0], str(x[1].get("sig", ""))))
    guard_ops.sort(key=lambda x: (-x[0], str(x[1].get("sig", ""))))
    top_ops = scored_ops[:max(1, int(top_k_ops))]

    proposals: list[dict[str, Any]] = []
    seen_src: set[str] = {source}
    seen_equiv: set[tuple[int, int, int, int, str]] = set()
    unparse_cache: dict[int, str] = {}
    for op_score, op in top_ops:
        if len(proposals) >= max_candidates:
            break
        kind = str(op.get("kind") or "")
        target_clss = _OP_TARGET_AST_TYPES.get(kind)
        if target_clss is not None:
            cand_nodes: list[ast.AST] = []
            for tcls in target_clss:
                cand_nodes.extend(nodes_by_cls.get(tcls, ()))
            if len(target_clss) > 1:
                cand_nodes.sort(key=lambda n: (int(getattr(n, "lineno", 0) or 0), int(getattr(n, "col_offset", 0) or 0)))
        else:
            cand_nodes = []
            for cls_list in nodes_by_cls.values():
                cand_nodes.extend(cls_list)
            cand_nodes.sort(key=lambda n: (int(getattr(n, "lineno", 0) or 0), int(getattr(n, "col_offset", 0) or 0)))
        for nd in cand_nodes:
            if len(proposals) >= max_candidates:
                break
            if id(nd) in skip_ids:
                continue
            # Tight guard against noisy wrapper spam on non-test / non-range bare expressions
            if kind in ("negate_expr", "wrap_none_check") and id(nd) not in test_ids:
                continue
            if kind == "shift_expr_one" and id(nd) not in range_arg_ids and node_ctx.get(id(nd)) not in ("For", "Return", "Assign", "Subscript"):
                continue
            if kind in ("wrap_method", "wrap_call") and len(proposals) >= max_candidates // 2 and not target_lns:
                continue
            new_code = _apply_one_micro_op_to_node(op, nd, _unparse_cache=unparse_cache)
            if not new_code:
                continue
            lno = int(getattr(nd, "lineno", 0) or 0)
            col = int(getattr(nd, "col_offset", 0) or 0)
            elno = int(getattr(nd, "end_lineno", lno) or lno)
            ecol = int(getattr(nd, "end_col_offset", col) or col)
            eq_key = (lno, col, elno, ecol, " ".join(new_code.split()))
            if eq_key in seen_equiv:
                continue
            # Fast local syntax check before whole-file splicing
            try:
                if isinstance(nd, ast.expr):
                    compile(new_code, "<expr>", "eval")
                else:
                    compile(new_code, "<stmt>", "exec")
            except SyntaxError:
                continue
            cand = _splice_ast_node(source, s_lines, nd, new_code)
            if not cand or cand in seen_src:
                continue
            # Verify full splice validity on multi-line spans or non-trivial splices using fast C-level compile()
            if elno != lno or not isinstance(nd, ast.expr):
                try:
                    compile(cand, "<cand>", "exec")
                except SyntaxError:
                    continue
            seen_equiv.add(eq_key)
            seen_src.add(cand)
            proposals.append({
                "patched_source": cand,
                "op_sig": op["sig"],
                "kind": kind,
                "line": lno,
                "q_value": float(op.get("q_value", 0.5)),
                "score": round(op_score, 4),
            })

    # Phase BF-2: Instantiate cross-repo `insert_guard_if` micro-ops strictly in the TARGET file's own vocabulary!
    if guard_ops and len(proposals) < max_candidates:
        if not file_excs:
            file_excs = ["ValueError"]
        if target_lns:
            fn_defs.sort(key=lambda f: (0 if any(f.lineno <= fl <= (getattr(f, "end_lineno", f.lineno) or f.lineno) for fl in target_lns) else 1, f.lineno))
        for g_score, gop in guard_ops[:4]:
            if len(proposals) >= max_candidates:
                break
            gsig = str(gop.get("sig", ""))
            is_raise = "raise" in gsig.lower() or str(gop.get("body_kind", "")).lower() == "raise"
            for fn in fn_defs[:6]:
                if len(proposals) >= max_candidates or not fn.body:
                    break
                pnames = [a.arg for a in fn.args.args if a.arg not in ("self", "cls")][:3]
                if not pnames:
                    continue
                bidx = 1 if (len(fn.body) > 1 and isinstance(fn.body[0], ast.Expr) and isinstance(fn.body[0].value, ast.Constant) and isinstance(fn.body[0].value.value, str)) else 0
                anchors: list[int] = [fn.body[bidx].lineno - 1]
                # Also anchor at localized fault line inside this function body (statement boundary only)
                if target_lns:
                    stmt_starts = {
                        st.lineno - 1
                        for st in ast.walk(fn)
                        if isinstance(st, ast.stmt) and getattr(st, "lineno", 0) > fn.lineno
                    }
                    for fl in sorted(target_lns):
                        if (fl - 1) in stmt_starts and (fl - 1) not in anchors:
                            anchors.append(fl - 1)
                            break
                ret_vals: list[str] = ["None", "False", '""', "[]", "{}"]
                has_bare_ret = False
                for rnd in ast.walk(fn):
                    if isinstance(rnd, ast.Return):
                        if rnd.value is None:
                            has_bare_ret = True
                        elif isinstance(rnd.value, ast.Constant) and rnd.value.value in (None, False, True, "", 0):
                            rv = repr(rnd.value.value)
                            if rv in ret_vals:
                                ret_vals.remove(rv)
                            ret_vals.insert(0, rv)
                if is_raise:
                    bodies = [f"raise {ex}()" for ex in file_excs[:2]]
                else:
                    bodies = (["return"] if has_bare_ret else []) + [f"return {rv}" for rv in ret_vals[:3]]
                # Local variables assigned inside function (for in-body guards)
                local_vars: list[str] = []
                for lnd in ast.walk(fn):
                    if isinstance(lnd, ast.Assign):
                        for tg in lnd.targets:
                            if isinstance(tg, ast.Name) and tg.id not in pnames and tg.id not in local_vars and not tg.id.startswith("_"):
                                local_vars.append(tg.id)
                for anchor in anchors[:2]:
                    if len(proposals) >= max_candidates or anchor < 0 or anchor >= len(s_lines):
                        break
                    ind = s_lines[anchor][: len(s_lines[anchor]) - len(s_lines[anchor].lstrip(" \t"))]
                    # Check target var names: prioritize identifier appearing on the anchor line itself
                    a_txt = s_lines[anchor]
                    cand_vars = list(pnames[:2])
                    for lv in local_vars[:4]:
                        if lv in a_txt and lv not in cand_vars:
                            cand_vars.insert(0, lv)
                    for pn in cand_vars[:2]:
                        for cond in (f"{pn} is None", f"not {pn}"):
                            for bstmt in bodies[:3]:
                                if len(proposals) >= max_candidates:
                                    break
                                if not (pn.isidentifier()):
                                    continue
                                cand = "".join(s_lines[:anchor] + [f"{ind}if {cond}:\n{ind}    {bstmt}\n"] + s_lines[anchor:])
                                if cand in seen_src:
                                    continue
                                seen_src.add(cand)
                                proposals.append({
                                    "patched_source": cand,
                                    "op_sig": gsig,
                                    "kind": "insert_guard_if",
                                    "line": anchor + 1,
                                    "q_value": float(gop.get("q_value", 0.5)),
                                    "score": round(g_score * (0.95 if anchor != anchors[0] else 0.90), 4),
                                })
    return proposals


def _wrap_stmt_for_ast(code_lines: list[str]) -> str:
    """Wrap dedented 1-3 line Python diff snippet in a dummy function so `ast.parse` succeeds."""
    stripped = [ln.strip() for ln in code_lines if ln.strip() and not ln.strip().startswith("#")]
    if not stripped:
        return ""
    first = stripped[0]
    if first.startswith("elif ") and first.endswith(":"):
        stripped[0] = "if " + first[5:]
    if stripped[-1].endswith(":"):
        stripped.append("    pass")
    indented = "\n".join("    " + ln for ln in stripped)
    return "def _m():\n" + indented + "\n"


def mine_git_log_delta_micro_ops(
    store: dict[str, Any],
    repo_dir: str,
    *,
    max_commits: int = 120,
    timeout_s: float = 2.5,
) -> dict[str, Any]:
    """Fast single-subprocess JIT miner extracting ΔAST micro-ops from local git history.

    Sets `GIT_NO_LAZY_FETCH=1` so partial/blobless clones never hang on network fetches.
    """
    import os as _os
    import subprocess
    import time as _time

    t0 = _time.perf_counter()
    rp = Path(repo_dir)
    if not rp.is_dir():
        return {"mined": False, "commits_scanned": 0, "ops_recorded": 0, "weights": 0}
    repo_label = rp.name
    env = dict(_os.environ)
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        cp = subprocess.run(
            [
                "git", "log", f"-n{int(max(1, max_commits))}",
                "--no-merges", "-p", "-U0", "--no-color",
                "--format=COMMIT:%H", "--", "*.py",
            ],
            cwd=str(rp),
            env=env,
            capture_output=True,
            text=True,
            timeout=max(0.2, float(timeout_s)),
        )
        raw_out = cp.stdout or ""
    except subprocess.TimeoutExpired as te:
        raw_out = (te.stdout.decode("utf-8", errors="ignore") if isinstance(te.stdout, bytes) else (te.stdout or ""))
    except Exception:
        return {"mined": False, "commits_scanned": 0, "ops_recorded": 0, "weights": 0}

    commits_seen: set[str] = set()
    hunks_parsed = 0
    ops_recorded = 0
    unique_sigs: set[str] = set()
    skip_file = False
    minus_buf: list[str] = []
    plus_buf: list[str] = []

    def _flush_hunk() -> None:
        nonlocal hunks_parsed, ops_recorded
        if not minus_buf and not plus_buf:
            return
        if not skip_file and 1 <= len(minus_buf) <= 3 and 1 <= len(plus_buf) <= 3:
            b_src = _wrap_stmt_for_ast(minus_buf)
            a_src = _wrap_stmt_for_ast(plus_buf)
            if b_src and a_src and b_src != a_src:
                hunks_parsed += 1
                sigs = record_delta_micro_ops(
                    store, b_src, a_src, repo=repo_label, reward=0.65, alpha=0.25,
                )
                ops_recorded += len(sigs)
                unique_sigs.update(sigs)
        minus_buf.clear()
        plus_buf.clear()

    for ln in raw_out.splitlines():
        if ln.startswith("COMMIT:"):
            _flush_hunk()
            commits_seen.add(ln[7:].strip())
            skip_file = False
        elif ln.startswith("+++ b/"):
            _flush_hunk()
            rel = ln[6:].strip()
            skip_file = rel.startswith("tests/") or "/tests/" in rel or rel.endswith("_test.py")
        elif ln.startswith("@@ "):
            _flush_hunk()
        elif ln.startswith("-") and not ln.startswith("---"):
            if len(minus_buf) <= 4:
                minus_buf.append(ln[1:])
        elif ln.startswith("+") and not ln.startswith("+++"):
            if len(plus_buf) <= 4:
                plus_buf.append(ln[1:])
        else:
            _flush_hunk()
    _flush_hunk()

    return {
        "mined": bool(commits_seen or ops_recorded),
        "repo": repo_label,
        "commits_scanned": len(commits_seen),
        "hunks_parsed": hunks_parsed,
        "ops_recorded": ops_recorded,
        "unique_ops": len(unique_sigs),
        "bank_size": len(store.get("micro_ops") or {}),
        "elapsed_ms": round((_time.perf_counter() - t0) * 1000.0, 2),
        "weights": 0,
    }


def distill_micro_op_bank(
    store: dict[str, Any],
    *,
    max_ops: int = 64,
    min_q: float = 0.15,
) -> dict[str, Any]:
    """`EngramBench`-style consolidation: prune low-Q noisy ops and freeze SHA-256 digest."""
    bank = store.get("micro_ops")
    if not isinstance(bank, dict):
        return {"kept": 0, "pruned": 0, "digest": hashlib.sha256(b"{}").hexdigest()[:16], "weights": 0}
    before_n = len(bank)
    ranked = sorted(
        (
            (sig, rec)
            for sig, rec in bank.items()
            if isinstance(rec, dict) and float(rec.get("q_value", 0.0)) >= float(min_q)
        ),
        key=lambda it: (
            -(float(it[1].get("q_value", 0.0)) * (1.0 + 0.25 * len(it[1].get("repos") or ()) + 0.1 * min(int(it[1].get("count", 1)), 10))),
            it[0],
        ),
    )
    kept_dict = dict(ranked[:max(1, int(max_ops))])
    store["micro_ops"] = kept_dict
    canon = json.dumps(sorted(kept_dict.keys())).encode("utf-8")
    digest = hashlib.sha256(canon).hexdigest()[:16]
    return {
        "kept": len(kept_dict),
        "pruned": before_n - len(kept_dict),
        "cross_repo_ops": sum(1 for r in kept_dict.values() if len(r.get("repos") or ()) >= 2),
        "digest": digest,
        "weights": 0,
    }


def mine_and_admit_commit_skills(
    fix_pairs: Sequence[Mapping[str, Any]],
    *,
    store: dict[str, Any] | None = None,
    store_path: pathlib.Path | str | None = None,
    save: bool = True,
) -> dict[str, Any]:
    """HSE / Socratic-SWE trace-to-skill continual learning pipeline (0 weights).

    Takes verified `(before_source, after_source, exception_type, repair_mode, repo)` records,
    distills alpha-canonical skills via `induce_skill_from_verified_fix` (which enforces
    round-trip AST unification + instantiation), records cross-repo delta micro-ops,
    and optionally persists the updated skill store.
    """
    st = store if store is not None else load_store(store_path)
    admitted = 0
    reinforced = 0
    rejected = 0
    for idx, rec in enumerate(fix_pairs):
        before_src = str(rec.get("before_source") or rec.get("buggy_code") or rec.get("before") or "")
        after_src = str(rec.get("after_source") or rec.get("fixed_code") or rec.get("after") or "")
        if not before_src or not after_src or before_src == after_src:
            rejected += 1
            continue
        prev_n = len(st.get("skills") or {})
        sk = induce_skill_from_verified_fix(
            st,
            before_source=before_src,
            after_source=after_src,
            failure_context={
                "exception_type": str(rec.get("exception_type") or ""),
                "repair_mode": str(rec.get("repair_mode") or "verified_trace"),
                "ast_position": str(rec.get("ast_position") or ""),
            },
            provenance={"repo": str(rec.get("repo") or ""), "idx": idx},
        )
        if sk is None:
            rejected += 1
        else:
            if len(st.get("skills") or {}) > prev_n:
                admitted += 1
            else:
                reinforced += 1
            record_delta_micro_ops(
                st,
                before_src,
                after_src,
                repo=str(rec.get("repo") or "trace"),
                reward=0.85,
            )
    if save and (admitted or reinforced):
        try:
            save_store(st, store_path)
        except Exception:
            pass
    return {
        "admitted": admitted,
        "reinforced": reinforced,
        "rejected": rejected,
        "total_skills": len(st.get("skills") or {}),
        "micro_ops": len(st.get("micro_ops") or {}),
        "weights": 0,
    }





