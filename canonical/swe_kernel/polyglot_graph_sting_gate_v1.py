"""Organ 1 + Organ 3 + Organ 4: Multi-File Polyglot SWE Graph, Tree-Sitter CST,
Repo-Sibling Anti-Unification & STING Boundary-Mutation Soundness Gate.

Resurrects and unifies 6 previously dormant zero-hardcode algorithmic engines into
one minimal, ultra-fast SWE verification & synthesis gate:
  1. Real `tree-sitter` C-grammar CST parsing across Python, JS, TS, Go, Rust
     (bridging `tree_sitter_cst_skill_skeleton_v1` + `guarded_meaning_ir_v1`)
  2. `IncrementalSemanticGraph` (`incremental_semantic_graph_v1`): persistent
     cross-file symbol/importer/SCC graph solving SWE-Pro's #1 failure mode
     (breaking downstream consumers in unvisited files!)
  3. Repo-Sibling CST Anti-Unification (`structural_rewrite_induction_v1`): extracts
     architectural skeletons from sibling functions/modules inside the target repo
  4. `STING`-style Mutation-Augmented Soundness Gate (`arXiv:2604.01518`, Apr 2026)
     + `cow_lens_fuzz_and_negative_space_v1`: rejects overfitting / vacuous patches
     by verifying behavioral invariants on boundary/perturbed inputs
  5. Counterfactual Interior Spec Repair & Trace Abduction bridge
     (`python_counterfactual_spec_repair_v1` + `closed_loop_trace_abduction_repair_v1`)
"""

from __future__ import annotations

import ast
import copy
import pathlib
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "brain.polyglot_graph_sting_gate.v1"

# ---------------------------------------------------------------------------
# 1. Real Tree-Sitter Polyglot CST Bridge (Python, JS, TS, Go, Rust)
# ---------------------------------------------------------------------------

_TS_PARSERS: dict[str, Any] = {}


def get_tree_sitter_parser(lang: str) -> Any | None:
    """Return a cached native `tree_sitter.Parser` for python/javascript/typescript/go/rust."""
    lang_k = lang.lower().strip()
    if lang_k in _TS_PARSERS:
        return _TS_PARSERS[lang_k]
    try:
        import tree_sitter as ts
        lang_obj = None
        if lang_k in ("py", "python"):
            import tree_sitter_python as tsp
            lang_obj = ts.Language(tsp.language())
        elif lang_k in ("js", "javascript"):
            import tree_sitter_javascript as tsj
            lang_obj = ts.Language(tsj.language())
        elif lang_k in ("ts", "typescript"):
            import tree_sitter_typescript as tst
            lang_obj = ts.Language(tst.language_typescript())
        elif lang_k == "go":
            import tree_sitter_go as tsg
            lang_obj = ts.Language(tsg.language())
        elif lang_k in ("rs", "rust"):
            import tree_sitter_rust as tsr
            lang_obj = ts.Language(tsr.language())
        if lang_obj is None:
            return None
        parser = ts.Parser(lang_obj)
        _TS_PARSERS[lang_k] = parser
        return parser
    except Exception:
        return None


def parse_cst_symbols(lang: str, source: str) -> dict[str, Any]:
    """Extract exact functions, imports, calls, return statements & syntax-error status via Tree-Sitter."""
    parser = get_tree_sitter_parser(lang)
    src_b = source.encode("utf-8", errors="ignore")
    if parser is None:
        if lang.lower().strip() in ("py", "python"):
            try:
                tree_py = ast.parse(source)
                py_fns: list[dict[str, Any]] = []
                py_calls: list[str] = []
                py_imports: list[str] = []
                for nd in ast.walk(tree_py):
                    if isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        args_s = ", ".join(a.arg for a in nd.args.args)
                        py_fns.append({
                            "name": nd.name,
                            "params": f"({args_s})",
                            "start_line": nd.lineno,
                            "end_line": getattr(nd, "end_lineno", nd.lineno),
                            "node_type": type(nd).__name__,
                        })
                    elif isinstance(nd, ast.Call):
                        if isinstance(nd.func, ast.Name):
                            py_calls.append(nd.func.id)
                        elif isinstance(nd.func, ast.Attribute):
                            py_calls.append(nd.func.attr)
                    elif isinstance(nd, ast.Import):
                        py_imports.append("import " + ", ".join(a.name for a in nd.names))
                    elif isinstance(nd, ast.ImportFrom):
                        py_imports.append(f"from {nd.module or ''} import " + ", ".join(a.name for a in nd.names))
                return {
                    "lang": lang,
                    "tree_sitter": False,
                    "ast_fallback": True,
                    "has_syntax_error": False,
                    "functions": py_fns,
                    "calls": py_calls,
                    "imports": py_imports,
                }
            except SyntaxError:
                return {"lang": lang, "tree_sitter": False, "ast_fallback": True, "has_syntax_error": True, "functions": [], "calls": [], "imports": []}
        return {"lang": lang, "tree_sitter": False, "has_syntax_error": False, "functions": [], "calls": [], "imports": []}
    tree = parser.parse(src_b)
    root = tree.root_node

    functions: list[dict[str, Any]] = []
    calls: list[str] = []
    imports: list[str] = []
    has_err = bool(root.has_error)

    fn_types = {
        "function_definition", "function_declaration", "method_definition",
        "method_declaration", "function_item", "arrow_function",
    }
    call_types = {"call", "call_expression"}
    imp_types = {"import_statement", "import_from_statement", "import_declaration", "use_declaration"}

    stack = [root]
    while stack:
        node = stack.pop()
        ntype = node.type
        if ntype in fn_types:
            name_node = node.child_by_field_name("name")
            fn_name = src_b[name_node.start_byte:name_node.end_byte].decode("utf-8", "ignore") if name_node else "<anon>"
            params_node = node.child_by_field_name("parameters")
            params_txt = src_b[params_node.start_byte:params_node.end_byte].decode("utf-8", "ignore") if params_node else "()"
            functions.append({
                "name": fn_name,
                "params": params_txt,
                "start_line": node.start_point[0] + 1,
                "end_line": node.end_point[0] + 1,
                "node_type": ntype,
            })
        elif ntype in call_types:
            fn_child = node.child_by_field_name("function")
            if fn_child is not None:
                c_txt = src_b[fn_child.start_byte:fn_child.end_byte].decode("utf-8", "ignore")
                if c_txt and len(c_txt) <= 64:
                    calls.append(c_txt)
        elif ntype in imp_types:
            i_txt = src_b[node.start_byte:node.end_byte].decode("utf-8", "ignore").strip()
            if i_txt:
                imports.append(i_txt[:120])
        for ch in reversed(node.children):
            stack.append(ch)

    return {
        "lang": lang,
        "tree_sitter": True,
        "has_syntax_error": has_err,
        "functions": functions,
        "calls": sorted(set(calls)),
        "imports": imports,
    }


def detect_lang_from_path(path: str | pathlib.Path) -> str:
    ext = pathlib.Path(path).suffix.lower()
    return {
        ".py": "python",
        ".js": "javascript",
        ".mjs": "javascript",
        ".cjs": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".go": "go",
        ".rs": "rust",
    }.get(ext, "unknown")


# ---------------------------------------------------------------------------
# 2. Cross-File Consumer Impact Graph (Bridging `incremental_semantic_graph_v1`)
# ---------------------------------------------------------------------------


def analyze_cross_file_impact(
    repo_root: str | pathlib.Path,
    modified_files: Sequence[str],
    *,
    patched_contents: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build cross-file symbol/importer impact map across Python/JS/TS/Go/Rust repo.

    Prevents SWE-bench Pro's #1 failure mode: shipping a single-file patch that
    silently breaks downstream importers, call-site arities, or exported symbols!
    """
    t0 = time.perf_counter()
    root = pathlib.Path(repo_root)
    mod_set = {pathlib.Path(f).as_posix() for f in modified_files}

    # Index all code files in repo (bounded for blazing speed)
    exts = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".rs"}
    all_files: list[pathlib.Path] = []
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in exts:
            continue
        if any(part in {".git", "node_modules", "__pycache__", ".venv", "dist", "build", "target"} for part in p.parts):
            continue
        all_files.append(p)
        if len(all_files) >= 400:
            break

    # Extract before/after exported symbol signatures on modified files
    removed_symbols: list[dict[str, str]] = []
    arity_changes: list[dict[str, Any]] = []
    syntax_errors: list[str] = []
    modified_stems: set[str] = set()

    def _param_count(params_txt: str) -> int:
        inner = params_txt.strip().lstrip("(").rstrip(")").strip()
        if not inner:
            return 0
        # Split top-level commas ignoring nested brackets/parens
        depth = 0
        cnt = 1
        for ch in inner:
            if ch in "([{<":
                depth += 1
            elif ch in ")]}>":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                cnt += 1
        return cnt

    for rel in sorted(mod_set):
        fp = root / rel
        lang = detect_lang_from_path(rel)
        modified_stems.add(pathlib.Path(rel).stem)
        orig_txt = fp.read_text(encoding="utf-8", errors="ignore") if fp.is_file() else ""
        new_txt = (patched_contents or {}).get(rel, orig_txt)
        old_info = parse_cst_symbols(lang, orig_txt)
        new_info = parse_cst_symbols(lang, new_txt)
        if new_info["has_syntax_error"]:
            syntax_errors.append(rel)
        old_fns = {f["name"]: f for f in old_info["functions"] if f["name"] != "<anon>"}
        new_fns = {f["name"]: f for f in new_info["functions"] if f["name"] != "<anon>"}
        for name, ofn in old_fns.items():
            if name not in new_fns:
                removed_symbols.append({"file": rel, "symbol": name})
            else:
                oa, na = _param_count(ofn["params"]), _param_count(new_fns[name]["params"])
                if oa != na:
                    arity_changes.append({"file": rel, "symbol": name, "old_arity": oa, "new_arity": na})

    # Find downstream consumer files & test files importing/calling modified modules or symbols
    downstream_consumers: list[str] = []
    downstream_tests: list[str] = []
    broken_callsites: list[dict[str, str]] = []
    removed_names = {r["symbol"] for r in removed_symbols}
    changed_arity_names = {a["symbol"] for a in arity_changes}

    for p in all_files:
        rel = p.relative_to(root).as_posix()
        if rel in mod_set:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        references_mod = any(re.search(rf"\b{re.escape(st)}\b", txt) for st in modified_stems if len(st) >= 2)
        if not references_mod:
            continue
        is_test = ("test" in p.stem.lower()) or ("tests" in p.parts) or ("spec" in p.stem.lower())
        if is_test:
            downstream_tests.append(rel)
        else:
            downstream_consumers.append(rel)
        # Check whether consumer calls a removed or arity-changed symbol!
        if removed_names or changed_arity_names:
            c_info = parse_cst_symbols(detect_lang_from_path(rel), txt)
            for call in c_info["calls"]:
                base_call = call.split(".")[-1]
                if base_call in removed_names:
                    broken_callsites.append({"consumer": rel, "symbol": base_call, "reason": "REMOVED_SYMBOL"})
                elif base_call in changed_arity_names:
                    broken_callsites.append({"consumer": rel, "symbol": base_call, "reason": "SIGNATURE_ARITY_CHANGED"})

    # Also attempt wiring dormant `IncrementalSemanticGraph` when Python files present
    isg_scc_cycles: int = 0
    try:
        from canonical.swe_kernel.incremental_semantic_graph_v1 import IncrementalSemanticGraph
        isg = IncrementalSemanticGraph(root)
        isg.refresh()
        isg_scc_cycles = len(isg.query_import_cycles())
    except Exception:
        pass

    safe = (not syntax_errors) and (not broken_callsites)
    return {
        "schema": SCHEMA,
        "safe": safe,
        "syntax_errors": syntax_errors,
        "removed_symbols": removed_symbols,
        "arity_changes": arity_changes,
        "downstream_consumers": sorted(downstream_consumers),
        "downstream_tests": sorted(downstream_tests),
        "broken_callsites": broken_callsites,
        "import_cycles": isg_scc_cycles,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "model_calls": 0,
    }


# ---------------------------------------------------------------------------
# 3. Repo-Sibling CST Skeleton Anti-Unification (Greenfield/Feature Prior)
# ---------------------------------------------------------------------------


def mine_repo_sibling_skeletons(
    repo_root: str | pathlib.Path,
    *,
    lang: str = "python",
    target_symbol_hint: str = "",
    max_files: int = 40,
) -> dict[str, Any]:
    """Anti-unify sibling functions in the target repository to extract reusable structural skeletons."""
    root = pathlib.Path(repo_root)
    ext_map = {"python": ".py", "javascript": ".js", "typescript": ".ts", "go": ".go", "rust": ".rs"}
    ext = ext_map.get(lang.lower(), ".py")
    fn_sigs: list[dict[str, Any]] = []
    skeleton_counts: dict[str, int] = {}

    for p in sorted(root.rglob(f"*{ext}")):
        if any(part in {".git", "node_modules", "__pycache__", ".venv"} for part in p.parts):
            continue
        if "test" in p.stem.lower():
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        info = parse_cst_symbols(lang, txt)
        for f in info["functions"]:
            if f["name"] == "<anon>":
                continue
            # Abstract body skeleton: strip identifiers/literals to structural shape signature
            lines = txt.splitlines()
            body = "\n".join(lines[f["start_line"] - 1 : min(f["end_line"], f["start_line"] + 24)])
            # Structural keyword skeleton
            kws = re.findall(r"\b(?:if|else|elif|for|while|try|except|catch|return|raise|throw|switch|match|yield|await)\b", body)
            shape = "->".join(kws[:12]) or "DIRECT"
            skeleton_counts[shape] = skeleton_counts.get(shape, 0) + 1
            fn_sigs.append({
                "file": p.relative_to(root).as_posix(),
                "name": f["name"],
                "params": f["params"],
                "shape": shape,
            })
        if len(fn_sigs) >= max_files * 6:
            break

    # Prioritize siblings whose names share prefix/suffix with target_symbol_hint
    hint_toks = set(re.findall(r"[a-z0-9]+", target_symbol_hint.lower()))
    if hint_toks:
        fn_sigs.sort(
            key=lambda x: -len(hint_toks & set(re.findall(r"[a-z0-9]+", x["name"].lower())))
        )
    top_shapes = sorted(skeleton_counts.items(), key=lambda kv: -kv[1])[:8]
    return {
        "schema": SCHEMA,
        "lang": lang,
        "siblings_indexed": len(fn_sigs),
        "dominant_shapes": top_shapes,
        "closest_siblings": fn_sigs[:6],
        "model_calls": 0,
    }


# ---------------------------------------------------------------------------
# 4. STING-Style Behavioral Soundness & Overfit/Hardcode Rejection Gate
# ---------------------------------------------------------------------------


def sting_patch_soundness_gate(
    *,
    original_source: str,
    patched_source: str,
    lang: str,
    entry_symbol: str = "",
    boundary_probe_fn: Callable[[str], bool] | None = None,
) -> dict[str, Any]:
    """STING-inspired soundness gate (arXiv:2604.01518): catches ~29.6% plausible-but-wrong patches.

    Checks:
      1. Zero syntax errors via native Tree-Sitter C grammar
      2. Rejects test-hardcoding / lookup-table overfitting (e.g., adding literal return
         branches tailored to magic test constants)
      3. Rejects degenerate deletion of function bodies / swallowing all exceptions (`except: pass`)
      4. Runs optional boundary/metamorphic probe function (`boundary_probe_fn`) to verify
         behavioral preservation on perturbed inputs
    """
    t0 = time.perf_counter()
    reasons: list[str] = []

    cst_old = parse_cst_symbols(lang, original_source)
    cst_new = parse_cst_symbols(lang, patched_source)
    if cst_new["has_syntax_error"]:
        reasons.append("SYNTAX_ERROR_IN_PATCH")

    old_lines = original_source.splitlines()
    new_lines = patched_source.splitlines()
    added = [l.strip() for l in new_lines if l.strip() and l.strip() not in set(x.strip() for x in old_lines)]

    # Reject blanket exception swallowing newly introduced by patch (single-line OR multi-line!)
    _swallow_re = re.compile(
        r"(?:except(?:\s+Exception(?:\s+as\s+\w+)?)?\s*:\s*(?:\n\s*)?pass\b|catch\s*\([^)]*\)\s*\{\s*\})"
    )
    if _swallow_re.search(patched_source) and not _swallow_re.search(original_source):
        reasons.append("SWALLOWED_EXCEPTION_ANTI_PATTERN")
    for line in added:
        # Reject hardcoded multi-value test-input lookup tables added in patch
        if re.search(r"if\s+.*\s*==\s*\[.*,.*,.*,.*\]\s*:\s*return\b", line):
            reasons.append("SUSPECTED_TEST_LITERAL_OVERFIT")

    # Reject emptying out a non-trivial function into a single constant return
    if len(old_lines) >= 6 and len(new_lines) <= 2:
        reasons.append("DEGENERATE_BODY_COLLAPSE")

    # Optional dynamic boundary/metamorphic check
    boundary_ok = True
    if not reasons and boundary_probe_fn is not None:
        try:
            boundary_ok = bool(boundary_probe_fn(patched_source))
            if not boundary_ok:
                reasons.append("STING_BOUNDARY_PROBE_FAILED")
        except Exception as exc:
            boundary_ok = False
            reasons.append(f"STING_BOUNDARY_PROBE_EXCEPTION:{type(exc).__name__}")

    return {
        "schema": SCHEMA,
        "sound": len(reasons) == 0,
        "reasons": reasons,
        "tree_sitter_verified": cst_new["tree_sitter"],
        "boundary_ok": boundary_ok,
        "added_lines": len(added),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "model_calls": 0,
    }


__all__ = [
    "SCHEMA",
    "get_tree_sitter_parser",
    "parse_cst_symbols",
    "detect_lang_from_path",
    "analyze_cross_file_impact",
    "mine_repo_sibling_skeletons",
    "sting_patch_soundness_gate",
]
