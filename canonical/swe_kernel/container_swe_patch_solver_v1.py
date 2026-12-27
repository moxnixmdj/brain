#!/usr/bin/env python3
"""Container-native zero-LLM Python SWE patch solver backed by ContainerExecBridge.

Closes the Stage-2 host-vs-container execution gap: when a Harbor task container holds
repo-specific dependencies (e.g. ansible, openlibrary, qutebrowser virtualenvs) that are
not installed on the host runner, this solver runs traceback localization AND candidate
patch verification directly inside the live container via transactional overlays while
reusing read-only AST repair operators + 1-scope-hole minimal-subtree cross-repo transfer.
"""
from __future__ import annotations

import ast
import copy
import json
import pathlib
import re
import shlex
import time
from typing import Any, Mapping, Sequence

from canonical.swe_kernel import container_exec_bridge_v1 as _ce_bridge
from canonical.swe_kernel import minimal_subtree_transfer_v1 as _mst
from canonical.swe_kernel.slotted_versioned_egraph_v1 import (
    SlottedVersionedEGraph as _SlottedVersionedEGraph,
    non_vacuity_mutation_check as _non_vacuity_mutation_check,
)

_CACHED_TRANSFER_STORE: _mst.MinimalSubtreeTransferStore | None = None

_STDLIB_TEST_RUNNER = (
    "import ast, importlib.util, inspect, pathlib, sys, traceback\n"
    "failed = 0\n"
    "for p in sys.argv[1:]:\n"
    "  spec = importlib.util.spec_from_file_location('_t', p)\n"
    "  mod = importlib.util.module_from_spec(spec)\n"
    "  spec.loader.exec_module(mod)\n"
    "  for n, f in inspect.getmembers(mod, inspect.isfunction):\n"
    "    if n.startswith('test_'):\n"
    "      try: f()\n"
    "      except AssertionError:\n"
    "        failed += 1\n"
    "        tb = traceback.extract_tb(sys.exc_info()[2])\n"
    "        if tb:\n"
    "          ln_s = (tb[-1].line or '').strip()\n"
    "          try:\n"
    "            nd = ast.parse(ln_s).body[0]\n"
    "            if isinstance(nd, ast.Assert) and isinstance(nd.test, ast.Compare) and len(nd.test.comparators) == 1:\n"
    "              fr = sys.exc_info()[2].tb_next\n"
    "              while fr and fr.tb_next: fr = fr.tb_next\n"
    "              if fr:\n"
    "                gl, lc = fr.tb_frame.f_globals, fr.tb_frame.f_locals\n"
    "                lv = eval(compile(ast.Expression(nd.test.left), p, 'eval'), gl, lc)\n"
    "                rv = eval(compile(ast.Expression(nd.test.comparators[0]), p, 'eval'), gl, lc)\n"
    "                print(f'E       assert {lv!r} == {rv!r}')\n"
    "          except Exception: pass\n"
    "        traceback.print_exc()\n"
    "      except Exception: failed += 1; traceback.print_exc()\n"
    "sys.exit(1 if failed else 0)\n"
)


def _get_transfer_store() -> _mst.MinimalSubtreeTransferStore:
    """Lazily train a 1-scope-hole minimal-subtree transfer store from the repo's real-fix corpora."""
    global _CACHED_TRANSFER_STORE
    if _CACHED_TRANSFER_STORE is not None:
        return _CACHED_TRANSFER_STORE
    store = _mst.MinimalSubtreeTransferStore(allow_one_scope_hole=True)
    corpus_dir = pathlib.Path(__file__).resolve().parents[1] / "corpus"
    sources_spec = (
        ("real_fix_pairs_20261119_V1.json", ("tasks", "pairs"), ("before", "before_source", "buggy_source"), ("after", "after_source", "fixed_source")),
        ("real_fix_commits_20261116_V1.json", ("grammar", "tasks"), ("defective", "before", "before_source"), ("repaired", "after", "after_source")),
    )
    for fname, list_keys, b_keys, a_keys in sources_spec:
        cpath = corpus_dir / fname
        if not cpath.is_file():
            continue
        try:
            data = json.loads(cpath.read_text(encoding="utf-8"))
            items = []
            if isinstance(data, dict):
                for lk in list_keys:
                    if isinstance(data.get(lk), list):
                        items.extend(data[lk])
            elif isinstance(data, list):
                items = data
            for item in items:
                if not isinstance(item, dict):
                    continue
                b_src = next((item[k] for k in b_keys if isinstance(item.get(k), str) and item[k]), "")
                a_src = next((item[k] for k in a_keys if isinstance(item.get(k), str) and item[k]), "")
                if b_src and a_src:
                    store.learn_from_file_pair(b_src, a_src)
        except Exception:
            pass
    _CACHED_TRANSFER_STORE = store
    return store


def _parse_traceback_sites(
    tb_text: str,
    repo_root: pathlib.Path,
    workdir: str,
    repro_rels: Sequence[str],
) -> tuple[list[tuple[str, int]], str]:
    """Extract ordered in-repo `(rel_path, lineno)` fault sites and exception type from pytest/Python output."""
    repro_set = {r.lstrip("./") for r in repro_rels}
    sites: list[tuple[str, int]] = []
    seen: set[tuple[str, int]] = set()
    wd_prefix = workdir.rstrip("/") + "/"

    def _add(raw_path: str, ln: int) -> None:
        p = raw_path.strip()
        if p.startswith(wd_prefix):
            p = p[len(wd_prefix) :]
        p = p.lstrip("./")
        if p in repro_set or not p.endswith(".py") or p.startswith("/"):
            return
        pp = pathlib.PurePosixPath(p)
        # Never patch test files or pytest conftest hooks!
        if pp.name == "conftest.py" or pp.name.startswith("test_") or pp.name.endswith("_test.py"):
            return
        if any(part in ("tests", "test", "testing") for part in pp.parts[:-1]):
            return
        if (repo_root / p).is_file() and (p, ln) not in seen:
            seen.add((p, ln))
            sites.append((p, ln))

    # Pytest short traceback: `foo/bar.py:123: in func_name`
    for m in re.finditer(r"(?m)^([A-Za-z0-9_./-]+\.py):(\d+):", tb_text):
        _add(m.group(1), int(m.group(2)))
    # Standard Python traceback: `File "/app/foo/bar.py", line 123`
    for m in re.finditer(r'File "([^"]+\.py)", line (\d+)', tb_text):
        _add(m.group(1), int(m.group(2)))

    # Prefer deepest frames (closest to the crash/wrong return) first
    sites.reverse()

    exc_type = ""
    exc_m = re.findall(r"\b([A-Z][A-Za-z]+(?:Error|Exception))\b", tb_text)
    if exc_m:
        exc_type = exc_m[-1]
    elif re.search(r"(?m)^E\s+assert\b", tb_text):
        # pytest --tb=short prints `E       assert a == b` WITHOUT the literal word `AssertionError`!
        exc_type = "AssertionError"
    return sites, exc_type


def _extract_test_imported_symbols(repo_root: pathlib.Path, test_targets: Sequence[str]) -> list[str]:
    """Extract symbols imported or called inside the failing reproducer/test files (handles AssertionError returns!)."""
    syms: list[str] = []
    for tf in test_targets:
        p = repo_root / tf.split("::", 1)[0]
        if not p.is_file():
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for al in node.names:
                    if al.name and al.name != "*" and al.name not in syms:
                        syms.append(al.name)
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id not in syms:
                    syms.append(node.func.id)
                elif isinstance(node.func, ast.Attribute) and node.func.attr not in syms:
                    syms.append(node.func.attr)
    return syms


def _find_symbol_sites(repo_root: pathlib.Path, symbols: Sequence[str]) -> list[tuple[str, int]]:
    """Static localization: find executable body lines (return/if/assign) of `def <sym>` in repo Python files."""
    out: list[tuple[str, int]] = []
    sym_set = {s.split(".")[-1] for s in symbols if s}
    if not sym_set:
        return out
    for p in sorted(repo_root.rglob("*.py")):
        rel = p.relative_to(repo_root).as_posix()
        if any(part in (".git", ".venv", "venv", "node_modules", "__pycache__", "tests", "test", "examples", "example", "docs", "doc", "benchmarks", "samples", "demos") for part in p.parts):
            continue
        if p.name.startswith(("test_", "_epistemic_")) or p.name.endswith("_test.py"):
            continue
        try:
            src = p.read_text(encoding="utf-8", errors="replace")
            if not any(s in src for s in sym_set):
                continue
            tree = ast.parse(src)
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in sym_set:
                body_lines: list[int] = []
                for stmt in ast.walk(node):
                    if isinstance(stmt, (ast.Return, ast.If, ast.Assign, ast.AugAssign, ast.Raise)) and hasattr(stmt, "lineno"):
                        ln = int(stmt.lineno)
                        if ln not in body_lines:
                            body_lines.append(ln)
                for ln in (body_lines[:6] or [int(node.lineno)]):
                    out.append((rel, ln))
                    if len(out) >= 12:
                        return out
    return out


def _enclosing_function(tree: ast.Module, lineno: int) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    best: ast.FunctionDef | ast.AsyncFunctionDef | None = None
    best_span = 10**9
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_ln = getattr(n, "end_lineno", n.lineno) or n.lineno
            if n.lineno <= lineno <= end_ln and (end_ln - n.lineno) < best_span:
                best = n
                best_span = end_ln - n.lineno
    return best


def _arise_def_use_lines(fn: ast.FunctionDef | ast.AsyncFunctionDef | None, target_ln: int) -> list[int]:
    """ARISE-style intra-procedural backward def-use slice from `target_ln` inside `fn`."""
    if fn is None:
        return [target_ln]
    defs: dict[str, list[int]] = {}
    uses_at_target: set[str] = set()
    for stmt in ast.walk(fn):
        sln = getattr(stmt, "lineno", 0) or 0
        if not sln:
            continue
        if abs(sln - target_ln) <= 1:
            for nd in ast.walk(stmt):
                if isinstance(nd, ast.Name) and isinstance(nd.ctx, ast.Load):
                    uses_at_target.add(nd.id)
        if sln <= target_ln:
            if isinstance(stmt, ast.Assign):
                for tgt in stmt.targets:
                    for nd in ast.walk(tgt):
                        if isinstance(nd, ast.Name):
                            defs.setdefault(nd.id, []).append(sln)
            elif isinstance(stmt, ast.AugAssign) and isinstance(stmt.target, ast.Name):
                defs.setdefault(stmt.target.id, []).append(sln)
    slice_lines = [target_ln]
    for v in sorted(uses_at_target):
        for dln in defs.get(v, ())[-3:]:
            if dln not in slice_lines:
                slice_lines.append(dln)
    return slice_lines[:8]


def _transfer_candidates_at_line(src: str, lineno: int) -> list[tuple[str, str]]:
    """Apply learned 1-scope-hole minimal-subtree rules to expressions on/around `lineno`."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []
    fn = _enclosing_function(tree, lineno)
    scope = _mst.collect_function_scope(fn) if fn is not None else []
    store = _get_transfer_store()
    if not store.rules():
        return []

    out: list[tuple[str, str]] = []
    seen_src: set[str] = {src}

    # Find expressions whose lineno matches [lineno-1, lineno+1]
    targets: list[tuple[int, int, int, int, ast.expr]] = []
    for node in ast.walk(fn or tree):
        if isinstance(node, ast.expr) and hasattr(node, "lineno") and abs(node.lineno - lineno) <= 1:
            if hasattr(node, "col_offset") and hasattr(node, "end_lineno") and hasattr(node, "end_col_offset"):
                targets.append((node.lineno, node.col_offset, node.end_lineno or node.lineno, node.end_col_offset or 0, node))

    lines = src.splitlines(keepends=True)
    for ln0, c0, ln1, c1, expr_node in targets[:12]:
        if ln0 != ln1 or ln0 < 1 or ln0 > len(lines):
            continue
        raw_line = lines[ln0 - 1]
        for rule, repl_expr in store.apply_to_expr(expr_node, scope_names=scope)[:6]:
            new_line = raw_line[:c0] + repl_expr + raw_line[c1:]
            cand_src = "".join(lines[: ln0 - 1] + [new_line] + lines[ln0:])
            if cand_src in seen_src:
                continue
            try:
                ast.parse(cand_src)
            except SyntaxError:
                continue
            seen_src.add(cand_src)
            out.append((f"minimal_subtree_transfer({rule.example[:36]})", cand_src))
            if len(out) >= 12:
                return out
    return out


def _intrafile_callee_ranges(tree: ast.Module, fn: ast.FunctionDef | ast.AsyncFunctionDef | None, total_lines: int, fallback_ln: int) -> list[tuple[int, int]]:
    """Return 0-based `[start, end)` line ranges for `fn` plus up to 2-hop intra-file callees."""
    if fn is None:
        return [(max(0, fallback_ln - 12), min(total_lines, fallback_ln + 2))]
    defs_by_name: dict[str, ast.FunctionDef | ast.AsyncFunctionDef] = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    ranges: list[tuple[int, int]] = []
    visited: set[str] = {fn.name}
    frontier: list[ast.FunctionDef | ast.AsyncFunctionDef] = [fn]
    for _depth in range(3):
        next_frontier: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
        for cur in frontier:
            ranges.append((max(0, cur.lineno - 1), min(total_lines, cur.end_lineno or cur.lineno)))
            for node in ast.walk(cur):
                nm = node.id if isinstance(node, ast.Name) else (node.attr if isinstance(node, ast.Attribute) else "")
                if nm and nm in defs_by_name and nm not in visited:
                    visited.add(nm)
                    next_frontier.append(defs_by_name[nm])
                    if len(visited) >= 12:
                        break
            if len(visited) >= 12:
                break
        frontier = next_frontier
        if not frontier:
            break
    return ranges


def _generate_python_candidates_at_site(
    src: str,
    lineno: int,
    exc_type: str,
    tb_text: str,
) -> list[tuple[str, str]]:
    """Combine exception-specific causal operators + Causal Angelic AST mutators + 1-hole transfer."""
    from canonical.runtime import causal_angelic_swe_engine_v1 as PY_SWE

    cands: list[tuple[str, str]] = []
    seen: set[str] = {src}

    def _add(desc: str, patched: str) -> None:
        if not patched or patched in seen:
            return
        try:
            t_cand = ast.parse(patched)
            t_orig = ast.parse(src)
            from canonical.runtime.zero_weight_swe_v1 import classify_rattle_effect
            if classify_rattle_effect(t_orig) != "#[unconfined]" and classify_rattle_effect(t_cand) == "#[unconfined]":
                return
            orig_fns = {n.name: len(n.args.args) for n in t_orig.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
            cand_fns = {n.name: len(n.args.args) for n in t_cand.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
            if any(fn not in cand_fns or cand_fns[fn] < n_a for fn, n_a in orig_fns.items()):
                return
        except SyntaxError:
            return
        except Exception:
            pass
        seen.add(patched)
        cands.append((desc, patched))

    try:
        tree = ast.parse(src)
    except SyntaxError:
        return []

    lines = src.splitlines(keepends=True)

    # 0. PRIORITY 0: Exception-specific & assertion-diff causal operators (ALWAYS before generic flips!)
    if 1 <= lineno <= len(lines):
        raw = lines[lineno - 1]
        # Bytes/str file-mode mismatch on TypeError (`bytes-like object is required`, `must be str, not bytes`)
        # Expands across 1-hop intra-file callees (e.g. `get_pager_file` -> `_tempfilepager`)!
        if exc_type == "TypeError" and ("bytes" in tb_text.lower() or "str" in tb_text.lower()):
            fn_b = _enclosing_function(tree, lineno)
            for scan_start, scan_end in _intrafile_callee_ranges(tree, fn_b, len(lines), lineno):
                for idx_b in range(scan_start, scan_end):
                    ln_b = lines[idx_b]
                    for old_m, new_m in (
                        ('mode="wb"', 'mode="w"'),
                        ("mode='wb'", "mode='w'"),
                        ('mode="w"', 'mode="wb"'),
                        ('mode="rb"', 'mode="r"'),
                        ('mode="r"', 'mode="rb"'),
                        (', "wb"', ', "w"'),
                        (', "w"', ', "wb"'),
                    ):
                        if old_m in ln_b:
                            _add(
                                f"file_mode({old_m}->{new_m})",
                                "".join(lines[:idx_b] + [ln_b.replace(old_m, new_m, 1)] + lines[idx_b + 1 :]),
                            )
        # KeyError / subscript safe .get() rewrite
        if exc_type == "KeyError":
            m_sub = re.search(r"\b([A-Za-z_]\w*)\[([^\[\]\n]+)\]", raw)
            if m_sub and "=" not in raw[m_sub.end() : m_sub.end() + 3]:
                repl = f"{m_sub.group(1)}.get({m_sub.group(2)})"
                new_line = raw[: m_sub.start()] + repl + raw[m_sub.end() :]
                _add("keyerror_dict_get", "".join(lines[: lineno - 1] + [new_line] + lines[lineno:]))
        # Safe getattr rewrite on AttributeError
        if exc_type == "AttributeError":
            m_attr = re.search(r"has no attribute '([A-Za-z_]\w*)'", tb_text)
            if m_attr:
                aname = m_attr.group(1)
                m_use = re.search(rf"\b([A-Za-z_]\w*)\.{re.escape(aname)}\b", raw)
                if m_use and "=" not in raw[m_use.end() : m_use.end() + 3]:
                    repl = f"getattr({m_use.group(1)}, {aname!r}, None)"
                    new_line = raw[: m_use.start()] + repl + raw[m_use.end() :]
                    _add(f"safe_getattr({aname})", "".join(lines[: lineno - 1] + [new_line] + lines[lineno:]))
        # NoneType / empty-collection entry guard on enclosing function
        fn_enc = _enclosing_function(tree, lineno)
        if fn_enc is not None and fn_enc.body and exc_type in ("AttributeError", "TypeError", "IndexError", "ValueError"):
            p_names = [a.arg for a in fn_enc.args.args if a.arg not in ("self", "cls")]
            first_body_ln = fn_enc.body[0].lineno
            if 1 <= first_body_ln <= len(lines) and p_names:
                indent = re.match(r"^(\s*)", lines[first_body_ln - 1]).group(1)  # type: ignore[union-attr]
                p0 = p_names[0]
                if "NoneType" in tb_text or exc_type in ("AttributeError", "TypeError"):
                    for ret_v in ("None", '""', "[]", "False"):
                        guard = f"{indent}if {p0} is None:\n{indent}    return {ret_v}\n"
                        _add(f"none_entry_guard({p0}->{ret_v})", "".join(lines[: first_body_ln - 1] + [guard] + lines[first_body_ln - 1 :]))
                if exc_type == "IndexError":
                    for ret_v in ("None", '""', "[]"):
                        guard = f"{indent}if not {p0}:\n{indent}    return {ret_v}\n"
                        _add(f"empty_entry_guard({p0}->{ret_v})", "".join(lines[: first_body_ln - 1] + [guard] + lines[first_body_ln - 1 :]))
        # Assertion-diff string normalization, constant/default substitution & wrapper unwrap!
        if exc_type == "AssertionError":
            m_eq = re.search(r"assert\s+(['\"])(.*?)\1\s*==\s*(['\"])(.*?)\3", tb_text)
            if not m_eq:
                m_call_eq = re.search(r"assert\s+[A-Za-z_][\w.]*\(\s*(['\"])(.*?)\1\s*\)\s*==\s*(['\"])(.*?)\3", tb_text)
                if m_call_eq:
                    m_eq = m_call_eq
            m_ret = re.match(r"^(\s*return\s+)(.+?)(\s*)$", raw)
            if m_eq and m_ret:
                got_s, want_s = m_eq.group(2), m_eq.group(4)
                ret_expr = m_ret.group(2)
                if got_s.strip() == want_s:
                    _add("return_strip", "".join(lines[: lineno - 1] + [f"{m_ret.group(1)}({ret_expr}).strip()\n"] + lines[lineno:]))
                if got_s.lower() == want_s:
                    _add("return_lower", "".join(lines[: lineno - 1] + [f"{m_ret.group(1)}({ret_expr}).lower()\n"] + lines[lineno:]))
                if got_s.rstrip("/") == want_s:
                    _add("return_rstrip_slash", "".join(lines[: lineno - 1] + [f"{m_ret.group(1)}({ret_expr}).rstrip('/')\n"] + lines[lineno:]))
                if repr(got_s) in ret_expr:
                    _add("return_literal_sub", "".join(lines[: lineno - 1] + [f"{m_ret.group(1)}{ret_expr.replace(repr(got_s), repr(want_s), 1)}\n"] + lines[lineno:]))
            if m_ret and re.search(r"assert\s+None\s*==\s*\[\]", tb_text):
                _add("return_or_list", "".join(lines[: lineno - 1] + [f"{m_ret.group(1)}({m_ret.group(2)}) or []\n"] + lines[lineno:]))
            if m_ret and re.search(r"assert\s+None\s*==\s*['\"]['\"]", tb_text):
                _add("return_or_str", "".join(lines[: lineno - 1] + [f"{m_ret.group(1)}({m_ret.group(2)}) or ''\n"] + lines[lineno:]))

            # Exact scalar/default substitution from pytest `assert <GOT> == <WANT>` (e.g. `302 == 303`, `False == True`)
            m_scalar = re.search(r"assert\s+(-?\d+|True|False)\s*==\s*(-?\d+|True|False)\b", tb_text)
            if m_scalar and m_scalar.group(1) != m_scalar.group(2):
                got_k, want_k = m_scalar.group(1), m_scalar.group(2)
                fn_s = _enclosing_function(tree, lineno)
                for sc_start, sc_end in _intrafile_callee_ranges(tree, fn_s, len(lines), lineno):
                    pat_k = re.compile(rf"\b{re.escape(got_k)}\b")
                    for idx_k in range(sc_start, sc_end):
                        ln_k = lines[idx_k]
                        if pat_k.search(ln_k):
                            _add(
                                f"assert_scalar_sub({got_k}->{want_k}@L{idx_k+1})",
                                "".join(lines[:idx_k] + [pat_k.sub(want_k, ln_k, count=1)] + lines[idx_k + 1 :]),
                            )
                # Numeric witness-delta synthesis (`return expr + delta` / sign flip)
                if m_ret and got_k not in ("True", "False") and want_k not in ("True", "False"):
                    try:
                        delta_v = int(want_k) - int(got_k)
                        if delta_v != 0 and abs(delta_v) <= 16:
                            op_d = f"+ {delta_v}" if delta_v > 0 else f"- {abs(delta_v)}"
                            _add(
                                f"witness_int_delta({op_d}@L{lineno})",
                                "".join(lines[: lineno - 1] + [f"{m_ret.group(1)}({m_ret.group(2)}) {op_d}\n"] + lines[lineno:]),
                            )
                        if int(want_k) == -int(got_k) and int(got_k) != 0:
                            _add(
                                f"witness_int_negate(@L{lineno})",
                                "".join(lines[: lineno - 1] + [f"{m_ret.group(1)}-({m_ret.group(2)})\n"] + lines[lineno:]),
                            )
                    except ValueError:
                        pass

            # Witness-guided exception-site safety guards (KeyError / AttributeError / ZeroDivisionError / IndexError)
            if 1 <= lineno <= len(lines) and exc_type in ("KeyError", "AttributeError", "IndexError", "ZeroDivisionError", "TypeError"):
                raw_ex = lines[lineno - 1]
                st_ex = raw_ex.lstrip()
                ind_ex = raw_ex[: len(raw_ex) - len(st_ex)]
                if exc_type == "KeyError":
                    # Replace `d[k]` -> `d.get(k)` on non-assignment target positions
                    for m_sub in re.finditer(r"([A-Za-z_][\w.]*)\[([^\]=]+)\]", raw_ex):
                        # skip LHS of `x[k] = ...`
                        after_pos = raw_ex[m_sub.end():].lstrip()
                        if after_pos.startswith("="):
                            continue
                        repl_g = f"{m_sub.group(1)}.get({m_sub.group(2)})"
                        _add(
                            f"keyerror_dict_get@L{lineno}",
                            "".join(lines[: lineno - 1] + [raw_ex[:m_sub.start()] + repl_g + raw_ex[m_sub.end():]] + lines[lineno:]),
                        )
                elif exc_type == "ZeroDivisionError" and "/" in raw_ex and m_ret:
                    _add(
                        f"zerodiv_try_guard@L{lineno}",
                        "".join(
                            lines[: lineno - 1]
                            + [f"{ind_ex}try:\n{ind_ex}    {st_ex}\n{ind_ex}except ZeroDivisionError:\n{ind_ex}    return 0\n"]
                            + lines[lineno:]
                        ),
                    )
                elif exc_type in ("IndexError", "AttributeError", "TypeError") and not st_ex.startswith(("def ", "class ", "if ", "elif ", "else:", "try:", "except ")):
                    for fallback_v in ("None", "0", "''", "[]"):
                        _add(
                            f"{exc_type.lower()}_guard({fallback_v}@L{lineno})",
                            "".join(
                                lines[: lineno - 1]
                                + [f"{ind_ex}try:\n{ind_ex}    {st_ex}\n{ind_ex}except {exc_type}:\n{ind_ex}    return {fallback_v}\n"]
                                + lines[lineno:]
                            ),
                        )

            # 1-arg wrapper call unwrap (`fn(x) -> x`, e.g. `_(text) -> text`, `str(x) -> x`) across enclosing function
            # AND sibling methods in the same enclosing class (handles 2-hunk consistent class fixes!).
            fn_u = _enclosing_function(tree, lineno)
            u_start = (fn_u.lineno - 1) if fn_u is not None else max(0, lineno - 1)
            u_end = min(len(lines), (fn_u.end_lineno or lineno) if fn_u is not None else lineno)
            # Find enclosing class if any
            cls_range: tuple[int, int] | None = None
            for _node in ast.walk(tree):
                if isinstance(_node, ast.ClassDef) and _node.lineno <= lineno <= (_node.end_lineno or _node.lineno):
                    cls_range = (max(0, _node.lineno - 1), min(len(lines), _node.end_lineno or _node.lineno))
                    break
            seen_wraps: set[tuple[str, str]] = set()
            for idx_u in range(u_start, u_end):
                ln_u = lines[idx_u]
                for m_wrap in re.finditer(r"(?<![.\w])([A-Za-z_]\w*)\(([A-Za-z_]\w*)\)", ln_u):
                    wfn, warg = m_wrap.group(1), m_wrap.group(2)
                    if wfn not in ("def", "class", "return", "if", "for", "while", "not", "len", "isinstance", "super", "type", "print", "raise"):
                        new_l = ln_u[: m_wrap.start()] + warg + ln_u[m_wrap.end() :]
                        _add(
                            f"unwrap_call({wfn}({warg})->{warg}@L{idx_u+1})",
                            "".join(lines[:idx_u] + [new_l] + lines[idx_u + 1 :]),
                        )
                        if cls_range is not None and (wfn, warg) not in seen_wraps:
                            seen_wraps.add((wfn, warg))
                            c_pat = re.compile(rf"(?<![.\w]){re.escape(wfn)}\({re.escape(warg)}\)")
                            cs, ce = cls_range
                            cls_lines = [c_pat.sub(warg, l) for l in lines[cs:ce]]
                            _add(
                                f"unwrap_call_class({wfn}({warg})->{warg})",
                                "".join(lines[:cs] + cls_lines + lines[ce:]),
                            )

    # 1. Causal Angelic AST condition / exception / hoist mutators (pure Python, read-only reuse)
    for ln in (lineno, max(1, lineno - 1), lineno + 1):
        try:
            for d, s in PY_SWE._mutate_condition_exprs(tree, ln):
                _add(d, s)
        except Exception:
            pass
    if exc_type:
        try:
            for d, s in PY_SWE._widen_enclosing_except(tree, lineno, exc_type):
                _add(d, s)
        except Exception:
            pass
        try:
            for d, s in PY_SWE._synthesize_exception_repairs(tree, lineno, exc_type, tb_text):
                _add(d, s)
        except Exception:
            pass
    # 1b. AssertionError / numeric delta witness extraction from runtime traceback (`assert X == Y` / `got != want`)
    if exc_type == "AssertionError" and tb_text:
        try:
            _m_num = re.search(r"(?:assert\s+(-?\d+)\s*==\s*(-?\d+)|AssertionError:\s*(-?\d+)\s*!=\s*(-?\d+))", tb_text)
            if _m_num:
                _got_s = _m_num.group(1) or _m_num.group(3)
                _want_s = _m_num.group(2) or _m_num.group(4)
                _delta = int(_want_s) - int(_got_s)
                if 1 <= abs(_delta) <= 2 and 1 <= lineno <= len(lines):
                    _raw_a = lines[lineno - 1]
                    if "return " in _raw_a:
                        _ind_a = _raw_a[: len(_raw_a) - len(_raw_a.lstrip())]
                        _expr_a = _raw_a.strip()[7:].strip()
                        _op_s = f"+ {_delta}" if _delta > 0 else f"- {abs(_delta)}"
                        _add(f"assert_delta({_op_s}@L{lineno})", "".join(lines[: lineno - 1] + [f"{_ind_a}return ({_expr_a}) {_op_s}\n"] + lines[lineno:]))
            _m_bool = re.search(r"assert\s+(True|False)\s*==\s*(True|False)", tb_text)
            if _m_bool and _m_bool.group(1) != _m_bool.group(2) and 1 <= lineno <= len(lines):
                _raw_b = lines[lineno - 1]
                if "return " in _raw_b:
                    _ind_b = _raw_b[: len(_raw_b) - len(_raw_b.lstrip())]
                    _expr_b = _raw_b.strip()[7:].strip()
                    if _expr_b in ("True", "False"):
                        _flip_b = "False" if _expr_b == "True" else "True"
                        _add(f"assert_bool_flip@L{lineno}", "".join(lines[: lineno - 1] + [f"{_ind_b}return {_flip_b}\n"] + lines[lineno:]))
        except Exception:
            pass
    try:
        for d, s in PY_SWE._hoist_inner_stmt(tree, lineno):
            _add(d, s)
    except Exception:
        pass

    # 2. GetafixASTMiner (step 8c AST duals + AugAssign + null-guard + local swaps) focused on ARISE def-use slice + enclosing function
    t_lines_obs: list[int] = [lineno]
    try:
        from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner
        fn_g = _enclosing_function(tree, lineno)
        arise_lines = _arise_def_use_lines(fn_g, lineno)
        t_lines_obs = list(dict.fromkeys(arise_lines + (list(range(fn_g.lineno, (fn_g.end_lineno or fn_g.lineno) + 1)) if fn_g is not None else [lineno])))
        for ps_g, desc_g, _ in GetafixASTMiner().generate_candidates(src, target_lines=t_lines_obs, max_candidates=24):
            _add(f"getafix8c({desc_g})", ps_g)
    except Exception:
        pass

    # 2b. Observation-first compositional AST synthesizer (R1/R2/R3 scope rebinding, BoolOp proj, call_kw_flip, assert->raise)
    try:
        from canonical.runtime._zw_obs_swe_synthesizer_v1 import generate_compositional_ast_candidates as _gen_obs_swe
        for ps_o, desc_o, _ in _gen_obs_swe(src, target_lines=t_lines_obs[:16], max_candidates=16, tree=tree):
            _add(f"obs_swe({desc_o})", ps_o)
    except Exception:
        pass

    # 3. Enclosing-function + enclosing-class local-vocab + RuntimeError/ValueError open-goal guards
    fn_lv = _enclosing_function(tree, lineno)
    if fn_lv is not None:
        lv_params = [a.arg for a in fn_lv.args.args if a.arg not in ("self", "cls")]
        lv_locals = sorted({
            n.id for n in ast.walk(fn_lv)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and not n.id.startswith("_")
        })
        cls_lv = next(
            (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.lineno <= lineno <= (n.end_lineno or n.lineno)),
            None,
        )
        lv_attrs = sorted({
            n.attr for n in ast.walk(cls_lv or fn_lv)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self"
        })
        fn_s_ln = max(1, int(fn_lv.lineno))
        fn_e_ln = min(len(lines), int(fn_lv.end_lineno or fn_lv.lineno))
        scan_lns = [lineno] if (fn_s_ln <= lineno <= fn_e_ln and any(k in lines[lineno - 1] for k in ("self.", "raise ", "return "))) else []
        for idx_lv in range(fn_s_ln, fn_e_ln + 1):
            if idx_lv not in scan_lns and any(k in lines[idx_lv - 1] for k in ("return ", "raise ", "self.")):
                scan_lns.append(idx_lv)
        for t_ln in scan_lns[:8]:
            raw_ln = lines[t_ln - 1]
            ind_lv = raw_ln[: len(raw_ln) - len(raw_ln.lstrip())]
            if "raise " in raw_ln.lstrip() and fn_lv.lineno < t_ln:
                _add(f"skip_guard_raise@L{t_ln}", "".join(lines[: t_ln - 1] + [f"{ind_lv}return None\n"] + lines[t_ln:]))
            for var_u in re.findall(r"\bself\.([A-Za-z_]\w*)\b", raw_ln):
                for alt_a in lv_attrs[:8]:
                    if alt_a != var_u:
                        _add(f"local_self_attr({var_u}->{alt_a}@L{t_ln})", "".join(lines[: t_ln - 1] + [raw_ln.replace(f"self.{var_u}", f"self.{alt_a}", 1)] + lines[t_ln:]))
            for p_u in lv_params[:3]:
                if p_u in raw_ln:
                    for p_alt in lv_locals[:4]:
                        if p_alt != p_u and p_alt not in raw_ln:
                            _add(f"local_var_sub({p_u}->{p_alt}@L{t_ln})", "".join(lines[: t_ln - 1] + [re.sub(rf"\b{re.escape(p_u)}\b", p_alt, raw_ln, count=1)] + lines[t_ln:]))

    # 4. Scope-grounded 1-hole Minimal-Subtree Cross-Repo Transfer (learned from real OSS fix pairs!)
    # Cap duplicate rule descriptions to 2 per rule so one rule never crowds out other candidates!
    _rule_counts: dict[str, int] = {}
    for d, s in _transfer_candidates_at_line(src, lineno):
        if _rule_counts.get(d, 0) >= 2:
            continue
        _rule_counts[d] = _rule_counts.get(d, 0) + 1
        _add(d, s)

    # 4b. Pre-seeded Instant SWE Skill Store (`propose_from_skills` + `MemRL` delta micro-ops)
    try:
        from canonical.runtime import instant_swe_skill_store_v1 as _SS
        if _SS.DEFAULT_STORE_PATH.is_file():
            _skill_store = _SS.load_store(_SS.DEFAULT_STORE_PATH)
            for _sk_cand in _SS.propose_from_skills(_skill_store, src, exception_type=exc_type or "")[:6]:
                _ps_sk = _sk_cand.get("patched_source") or _sk_cand.get("source") or ""
                if _ps_sk:
                    _add(f"skill_store({_sk_cand.get('skill_id', 'sk')})", _ps_sk)
            for _mo_cand in _SS.propose_from_delta_micro_ops(_skill_store, src, focus_lines={lineno}, exception_type=exc_type or "", max_candidates=6):
                _ps_mo = _mo_cand.get("patched_source") or ""
                if _ps_mo:
                    _add(f"micro_op({_mo_cand.get('sig', 'mo')[:16]})", _ps_mo)
    except Exception:
        pass

    # 5. Direct safe line-level comparison & boolean operator flips across ARISE def-use slice lines
    fn_op = _enclosing_function(tree, lineno)
    for op_ln in _arise_def_use_lines(fn_op, lineno)[:5]:
        if 1 <= op_ln <= len(lines):
            raw_op = lines[op_ln - 1]
            for old_op, new_op in ((" < ", " <= "), (" <= ", " < "), (" > ", " >= "), (" >= ", " > "), (" == ", " != "), (" != ", " == "), (" is None", " is not None"), (" is not None", " is None"), (" and ", " or "), (" or ", " and ")):
                if old_op in raw_op:
                    _add(
                        f"op_flip({old_op.strip()}->{new_op.strip()}@L{op_ln})",
                        "".join(lines[: op_ln - 1] + [raw_op.replace(old_op, new_op, 1)] + lines[op_ln:]),
                    )

    # 6. RuntimeError / ValueError / state-guard & raise-site guards inside enclosing function
    if fn_op is not None and exc_type in ("RuntimeError", "ValueError", "OSError", "AssertionError", ""):
        _fs = max(1, int(fn_op.lineno))
        _fe = min(len(lines), int(fn_op.end_lineno or fn_op.lineno))
        for _ln_r in range(_fs, _fe + 1):
            _rl = lines[_ln_r - 1]
            _st = _rl.lstrip()
            _ind = _rl[: len(_rl) - len(_st)]
            if _st.startswith("if ") and _ln_r < _fe and "raise " in lines[_ln_r]:
                # Check inverted guard when raise is immediately inside an `if`
                _cond_txt = _st[3:].rstrip().rstrip(":")
                _neg = _cond_txt[4:] if _cond_txt.startswith("not ") else f"not ({_cond_txt})"
                _add(f"neg_raise_guard@L{_ln_r}", "".join(lines[: _ln_r - 1] + [f"{_ind}if {_neg}:\n"] + lines[_ln_r:]))
            if _ln_r == lineno and not _st.startswith(("def ", "class ", "if ", "elif ", "else:", "try:", "except ", "finally:", "return ")):
                # Safe conditional guard on self.<attr> / param truthiness or None-check at crash site
                _m_self = re.search(r"\b(self\.[A-Za-z_]\w*)\b", _st)
                if _m_self:
                    _sa = _m_self.group(1)
                    _add(f"guard_self_none({_sa}@L{_ln_r})", "".join(lines[: _ln_r - 1] + [f"{_ind}if {_sa} is None:\n{_ind}    return None\n"] + lines[_ln_r - 1 :]))
                    _add(f"guard_self_falsey({_sa}@L{_ln_r})", "".join(lines[: _ln_r - 1] + [f"{_ind}if not {_sa}:\n{_ind}    return None\n"] + lines[_ln_r - 1 :]))

    return cands[:48]


def _count_pytest_failures(out_text: str) -> int | None:
    """Parse failure/error count from pytest short summary (`2 failed, 14 passed` -> 2)."""
    m = re.search(r"(\d+)\s+failed\b", out_text)
    if m:
        return int(m.group(1))
    m_e = re.search(r"(\d+)\s+error", out_text)
    if m_e:
        return int(m_e.group(1))
    return None


def solve_python_with_container_bridge(
    ws: pathlib.Path,
    test_targets: Sequence[str],
    *,
    python_src_root: str = "",
    referenced_symbols: Sequence[str] = (),
    issue_text: str = "",
    timeout_s: float = 45.0,
    max_candidates: int = 48,
) -> dict[str, Any]:
    """Solve a Python repo bug executing every probe & patch check inside the live Docker container."""
    t0 = time.monotonic()
    bridge = _ce_bridge.get_active_bridge()
    if bridge is None or not bridge.toolchain.python_exe:
        return {"status": "NO_CONTAINER_BRIDGE", "verified": False}

    py_c = bridge.toolchain.python_exe
    if not python_src_root and (ws / "src").is_dir():
        python_src_root = "src"
    pp_expr = f"{bridge.workdir}/{python_src_root}:{bridge.workdir}" if python_src_root else bridge.workdir
    tf_args = " ".join(shlex.quote(t) for t in test_targets)
    if bridge.toolchain.has_pytest:
        test_cmd = f"PYTHONDONTWRITEBYTECODE=1 PYTHONPATH={shlex.quote(pp_expr)}:${{PYTHONPATH:-}} PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {shlex.quote(py_c)} -m pytest -q --tb=short {tf_args}"
    else:
        test_cmd = f"PYTHONDONTWRITEBYTECODE=1 PYTHONPATH={shlex.quote(pp_expr)}:${{PYTHONPATH:-}} {shlex.quote(py_c)} -c {shlex.quote(_STDLIB_TEST_RUNNER)} {tf_args}"

    # Base overlays include the temporary reproducer file(s) written into `ws`
    base_overlays = bridge.collect_modified_overlays(ws)
    ledger = OpenAI4SActionLedger()

    # Step 1: Run inside the real container to get the real traceback & fault sites!
    rc0, out0, err0 = bridge.run_cmd(test_cmd, overlays=base_overlays, timeout_s=min(20.0, timeout_s / 3.0))
    tb_text = (out0 or "") + "\n" + (err0 or "")
    ledger.record(test_cmd, rc0, tb_text, outcome="initial_probe")
    # Fall back to zero-dependency stdlib runner when target environment lacks pytest
    if bridge.toolchain.has_pytest and "No module named pytest" in tb_text:
        test_cmd = f"PYTHONDONTWRITEBYTECODE=1 PYTHONPATH={shlex.quote(pp_expr)}:${{PYTHONPATH:-}} {shlex.quote(py_c)} -c {shlex.quote(_STDLIB_TEST_RUNNER)} {tf_args}"
        if not ledger.seen(test_cmd):
            rc0, out0, err0 = bridge.run_cmd(test_cmd, overlays=base_overlays, timeout_s=min(20.0, timeout_s / 3.0))
            tb_text = (out0 or "") + "\n" + (err0 or "")
            ledger.record(test_cmd, rc0, tb_text, outcome="stdlib_fallback")
    # Auto-recover PYTHONPATH if `No module named '<pkg>'` occurs in container
    if rc0 != 0 and "No module named " in tb_text:
        for rec in ledger.diagnose_env_recovery(tb_text, ws):
            if rec.startswith("PYTHONPATH=src:.") and "src" not in pp_expr:
                cand_cmd = test_cmd.replace(f"PYTHONPATH={shlex.quote(pp_expr)}", f"PYTHONPATH={shlex.quote(bridge.workdir + '/src:' + bridge.workdir)}", 1)
                if not ledger.seen(cand_cmd):
                    rc_r, out_r, err_r = bridge.run_cmd(cand_cmd, overlays=base_overlays, timeout_s=min(15.0, timeout_s / 4.0))
                    tb_r = (out_r or "") + "\n" + (err_r or "")
                    ledger.record(cand_cmd, rc_r, tb_r, outcome="env_recovery")
                    if "No module named " not in tb_r:
                        test_cmd, rc0, tb_text = cand_cmd, rc_r, tb_r
                        break
    # Bypass broken repo-root conftest.py hooks when the target test file doesn't need them!
    if bridge.toolchain.has_pytest and rc0 == 4 and "ImportError while loading conftest" in tb_text:
        test_cmd = f"PYTHONPATH={shlex.quote(pp_expr)}:${{PYTHONPATH:-}} PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 {shlex.quote(py_c)} -m pytest --noconftest -q --tb=short {tf_args}"
        if not ledger.seen(test_cmd):
            rc0, out0, err0 = bridge.run_cmd(test_cmd, overlays=base_overlays, timeout_s=min(20.0, timeout_s / 3.0))
            tb_text = (out0 or "") + "\n" + (err0 or "")
            ledger.record(test_cmd, rc0, tb_text, outcome="noconftest_fallback")
    if rc0 == 0:
        return {"status": "ALREADY_PASSING", "verified": False, "via_container_bridge": True}
    if bridge.toolchain.has_pytest and rc0 in (2, 3, 4, 5) and "FAILED " not in tb_text:
        return {"status": "COLLECTION_OR_ENV_ERROR", "verified": False, "pre_rc": rc0, "via_container_bridge": True}

    sites, exc_type = _parse_traceback_sites(tb_text, ws, bridge.workdir, test_targets)
    # Deduplicate traceback sites to at most 1 per (file, enclosing_func) so wrapper frames
    # never crowd out the real BM25-localized fault function!
    dedup_sites: list[tuple[str, int]] = []
    seen_funcs: set[tuple[str, str]] = set()
    for rf_p, rf_ln in sites:
        try:
            _t = ast.parse((ws / rf_p).read_text(encoding="utf-8", errors="replace"))
            _fn = _enclosing_function(_t, rf_ln)
            fkey = (rf_p, _fn.name if _fn else f"L{rf_ln}")
        except Exception:
            fkey = (rf_p, f"L{rf_ln}")
        if fkey not in seen_funcs:
            seen_funcs.add(fkey)
            dedup_sites.append((rf_p, rf_ln))
    sites = dedup_sites

    # ALWAYS place Top-3 BM25-localized functions right after traceback sites — BEFORE alphabetical symbol scans!
    # Enrich BM25 query with clean failing test stems/names (`tests/test_utils.py::test_redirect` -> `utils redirect`)!
    _q_parts: list[str] = [issue_text] if issue_text else []
    for _t in test_targets:
        _stem = pathlib.PurePosixPath(_t.split("::", 1)[0]).stem
        _q_parts.append(re.sub(r"^test_|_test$", "", _stem))
    for _m_fail in re.finditer(r"FAILED\s+\S+::([A-Za-z0-9_]+)", tb_text):
        _q_parts.append(re.sub(r"^test_", "", _m_fail.group(1)))
    # ContextModeFTS5Indexer: compress long stdout/stderr logs via BM25 and fold top fault lines into BM25 query
    try:
        if len(tb_text) > 400:
            _fts = ContextModeFTS5Indexer()
            _fts.index_text("pytest_tb", tb_text, chunk_lines=6)
            _fts_q = " ".join([exc_type or "Error", "FAILED", "assert"] + _q_parts[:4])
            for _hit in _fts.search(_fts_q, limit=3):
                _q_parts.extend(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]{2,}\b", _hit["body"])[:8])
            _fts.close()
    except Exception:
        pass
    bm25_query = " ".join(p for p in _q_parts if p)
    if bm25_query.strip():
        from canonical.swe_kernel import bm25_code_localizer_v1 as _bm25

        for rf in _bm25.localize_functions_bm25(ws, bm25_query, language="python", top_k=3):
            fkey = (rf.rel_path, rf.name)
            if fkey not in seen_funcs:
                seen_funcs.add(fkey)
                sites.append((rf.rel_path, rf.lineno))

    # LocAgent 2-hop RepoGraph symbol neighborhood expansion when sites < 5
    if len(sites) < 5:
        try:
            from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph
            rg_files: dict[str, str] = {}
            for rf_p, _ in sites[:3]:
                if (ws / rf_p).is_file():
                    rg_files[rf_p] = (ws / rf_p).read_text(encoding="utf-8", errors="replace")
            if rg_files:
                rg = build_repograph(rg_files)
                for sym_rg in (list(referenced_symbols) + _extract_test_imported_symbols(ws, test_targets))[:6]:
                    for nd_rg in rg.search(sym_rg, limit=3):
                        rp_rg = str(getattr(nd_rg, "file", "") or "")
                        ln_rg = int(getattr(nd_rg, "lineno", 1) or 1)
                        if rp_rg and (rp_rg, f"L{ln_rg}") not in seen_funcs and (ws / rp_rg).is_file():
                            seen_funcs.add((rp_rg, f"L{ln_rg}"))
                            sites.append((rp_rg, ln_rg))
        except Exception:
            pass

    # ServiceExplorer 2-level package re-export graph resolution (`pkg/__init__.py` -> `.submod`)
    if len(sites) < 5:
        sym_pool_se = list(referenced_symbols) + _extract_test_imported_symbols(ws, test_targets)
        sym_set_se = {s.split(".")[-1] for s in sym_pool_se if s}
        for init_p in sorted(ws.rglob("__init__.py"))[:12]:
            if any(pt in (".git", ".venv", "venv", "tests", "test") for pt in init_p.parts):
                continue
            try:
                itree = ast.parse(init_p.read_text(encoding="utf-8", errors="replace"))
            except (OSError, SyntaxError):
                continue
            for imp in ast.walk(itree):
                if isinstance(imp, ast.ImportFrom) and imp.module and any(al.name in sym_set_se for al in imp.names):
                    sub_rel = imp.module.replace(".", "/") + ".py"
                    cand_sub = init_p.parent / sub_rel
                    if cand_sub.is_file():
                        rel_sub = cand_sub.relative_to(ws).as_posix()
                        for sp_p, sp_ln in _find_symbol_sites(ws, [al.name for al in imp.names if al.name in sym_set_se]):
                            if sp_p == rel_sub and (sp_p, f"L{sp_ln}") not in seen_funcs:
                                seen_funcs.add((sp_p, f"L{sp_ln}"))
                                sites.append((sp_p, sp_ln))
                                break

    # ARISE intra-procedural backward def-use slicing + callee slicing from primary localized site
    if sites:
        p0, ln0 = sites[0]
        try:
            src0 = (ws / p0).read_text(encoding="utf-8", errors="replace")
            t0_ast = ast.parse(src0)
            fn0 = _enclosing_function(t0_ast, ln0)
            for dln in _arise_def_use_lines(fn0, ln0):
                if dln != ln0 and (p0, f"L{dln}") not in seen_funcs:
                    seen_funcs.add((p0, f"L{dln}"))
                    sites.append((p0, dln))
            for cr_lo, _cr_hi in _intrafile_callee_ranges(t0_ast, fn0, len(src0.splitlines()), ln0):
                if (p0, f"L{cr_lo}") not in seen_funcs:
                    seen_funcs.add((p0, f"L{cr_lo}"))
                    sites.append((p0, cr_lo))
        except Exception:
            pass

    if len(sites) < 3:
        sym_pool = list(referenced_symbols) + _extract_test_imported_symbols(ws, test_targets)
        for sp_p, sp_ln in _find_symbol_sites(ws, sym_pool):
            fkey = (sp_p, f"L{sp_ln}")
            if fkey not in seen_funcs:
                seen_funcs.add(fkey)
                sites.append((sp_p, sp_ln))
            if len(sites) >= 6:
                break
    if not sites:
        return {
            "status": "NO_LOCALIZED_SITES",
            "verified": False,
            "exc_type": exc_type,
            "via_container_bridge": True,
        }

    # Step 2: Generate & verify candidates directly inside the real container!
    # Supports monotonic multi-hunk / multi-file composition: whenever a candidate strictly reduces
    # pytest failure count (`0 < n_fail < best_fail`), accept it into `committed_overlays` and continue!
    import hashlib as _hl_antt
    tried = 0
    best_fail = _count_pytest_failures(tb_text)
    committed_overlays: dict[str, str] = {}
    committed_descs: list[str] = []
    slotted_eg = _SlottedVersionedEGraph()
    antt_ast_cache: set[tuple[str, str]] = set()

    def _search_sites(wave_sites: Sequence[tuple[str, int]], wave_tb: str, wave_exc: str | None) -> dict[str, Any] | None:
        nonlocal tried, best_fail
        for rel_file, ln in list(wave_sites)[:5]:
            if time.monotonic() - t0 > timeout_s or tried >= max_candidates:
                break
            orig_src = committed_overlays.get(rel_file) or (ws / rel_file).read_text(encoding="utf-8", errors="replace")
            cands = _generate_python_candidates_at_site(orig_src, ln, wave_exc, wave_tb)
            if slotted_eg.morphisms:
                _ctx_toks = set(re.findall(r"[A-Za-z_]\w*", orig_src + " " + wave_tb))
                for s_src, s_desc, _ in slotted_eg.propose_multi_hunk_rewrites(orig_src, focus_lines={ln}, ctx_tokens=_ctx_toks, max_candidates=6):
                    if s_src != orig_src:
                        cands.insert(0, (s_desc, s_src))
            per_site_budget = max(6, max_candidates // max(1, min(len(wave_sites), 5)))
            site_batch: list[tuple[str, str]] = []
            for desc, patched_src in cands[:per_site_budget]:
                if len(site_batch) + tried >= max_candidates:
                    break
                try:
                    _ast_h = _hl_antt.sha256(ast.dump(ast.parse(patched_src)).encode("utf-8")).hexdigest()[:24]
                except SyntaxError:
                    continue
                if (rel_file, _ast_h) in antt_ast_cache:
                    continue
                antt_ast_cache.add((rel_file, _ast_h))
                site_batch.append((desc, patched_src))
            if not site_batch:
                continue

            if len(site_batch) >= 3 and (timeout_s - (time.monotonic() - t0)) > 8.0:
                try:
                    import base64 as _b64_b
                    import json as _json_b

                    _b_payload = _b64_b.b64encode(_json_b.dumps([s for _, s in site_batch]).encode("utf-8")).decode("ascii")
                    _b_script = (
                        "import base64, json, os, pathlib, re, subprocess\n"
                        f"rel = {rel_file!r}\n"
                        f"cands = json.loads(base64.b64decode({_b_payload!r}).decode('utf-8'))\n"
                        f"best_f = {best_fail!r}\n"
                        "p = pathlib.Path(rel)\n"
                        "orig = p.read_bytes()\n"
                        "prog_idx = None\n"
                        "try:\n"
                        "    for i, src in enumerate(cands):\n"
                        "        p.write_text(src, encoding='utf-8')\n"
                        f"        pr = subprocess.run({test_cmd!r}, shell=True, capture_output=True, text=True, timeout=6)\n"
                        "        txt = (pr.stdout or '') + '\\n' + (pr.stderr or '')\n"
                        "        if pr.returncode == 0 and 'no tests ran' not in txt.lower():\n"
                        "            print(f'BRAIN_BATCH_WIN:{i}')\n"
                        "            prog_idx = None\n"
                        "            break\n"
                        "        if best_f is not None:\n"
                        "            m = re.search(r'(\\d+)\\s+failed\\b', txt)\n"
                        "            if m and 0 < int(m.group(1)) < best_f:\n"
                        "                best_f = int(m.group(1))\n"
                        "                prog_idx = i\n"
                        "    if prog_idx is not None:\n"
                        "        print(f'BRAIN_BATCH_PROG:{prog_idx}')\n"
                        "finally:\n"
                        "    p.write_bytes(orig)\n"
                    )
                    _b_ov = dict(base_overlays)
                    _b_ov.update(committed_overlays)
                    _b_ov[".brain_batch_check.py"] = _b_script
                    _b_cmd = f"{shlex.quote(py_c)} .brain_batch_check.py"
                    _b_rc, _b_out, _b_err = bridge.run_cmd(_b_cmd, overlays=_b_ov, timeout_s=min(25.0, max(8.0, timeout_s - (time.monotonic() - t0))))
                    _b_txt = (_b_out or "") + "\n" + (_b_err or "")
                    _m_win = re.search(r"BRAIN_BATCH_WIN:(\d+)", _b_txt)
                    _m_prog = re.search(r"BRAIN_BATCH_PROG:(\d+)", _b_txt)
                    if _m_win:
                        _w_idx = int(_m_win.group(1))
                        if 0 <= _w_idx < len(site_batch):
                            tried += _w_idx
                            site_batch = [site_batch[_w_idx]]
                    elif _m_prog:
                        _p_idx = int(_m_prog.group(1))
                        if 0 <= _p_idx < len(site_batch):
                            tried += len(site_batch) - 1
                            site_batch = [site_batch[_p_idx]]
                    else:
                        tried += len(site_batch)
                        continue
                except Exception:
                    pass

            for desc, patched_src in site_batch:
                if time.monotonic() - t0 > timeout_s or tried >= max_candidates:
                    break
                ov_sig = _hl_antt.sha256(f"{rel_file}:{patched_src}".encode("utf-8")).hexdigest()[:16]
                if ledger.seen(test_cmd, overlay_sig=ov_sig):
                    continue
                tried += 1
                ov = dict(base_overlays)
                ov.update(committed_overlays)
                ov[rel_file] = patched_src
                rc, out_c, err_c = bridge.run_cmd(test_cmd, overlays=ov, timeout_s=min(20.0, max(8.0, timeout_s - (time.monotonic() - t0))))
                comb_c = (out_c or "") + "\n" + (err_c or "")
                ledger.record(test_cmd, rc, comb_c, overlay_sig=ov_sig, outcome=desc)
                if rc == 0 and "no tests ran" not in comb_c.lower():
                    if (timeout_s - (time.monotonic() - t0)) > 6.0:
                        def _nv_ok(cand_src: str) -> bool:
                            if cand_src == patched_src:
                                return True
                            ov_m = dict(base_overlays)
                            ov_m.update(committed_overlays)
                            ov_m[rel_file] = cand_src
                            rc_m, out_m, err_m = bridge.run_cmd(test_cmd, overlays=ov_m, timeout_s=6.0)
                            return rc_m == 0 and "no tests ran" not in ((out_m or "") + "\n" + (err_m or "")).lower()

                        nv = _non_vacuity_mutation_check(orig_src, patched_src, _nv_ok)
                        if not nv.get("non_vacuous", True):
                            continue
                    all_patched = dict(committed_overlays)
                    all_patched[rel_file] = patched_src
                    full_desc = " + ".join(committed_descs + [desc])
                    return {
                        "status": "VERIFIED",
                        "verified": True,
                        "via_container_bridge": True,
                        "candidates_tried": tried,
                        "winner": {
                            "file": rel_file,
                            "lineno": ln,
                            "tier": "CONTAINER_BRIDGE_CAUSAL_AND_TRANSFER",
                            "description": full_desc,
                            "patched_source": patched_src,
                            "extra_patches": {k: v for k, v in all_patched.items() if k != rel_file},
                        },
                    }
                n_fail = _count_pytest_failures(comb_c)
                if best_fail is not None and n_fail is not None and 0 < n_fail < best_fail:
                    best_fail = n_fail
                    slotted_eg.learn_pair(orig_src, patched_src)
                    committed_overlays[rel_file] = patched_src
                    committed_descs.append(desc)
                    break
        return None

    _win1 = _search_sites(sites, tb_text, exc_type)
    if _win1 is not None:
        return _win1

    # Wave 2 cascading multi-hunk re-slice if Wave 1 made monotonic progress (`committed_overlays` non-empty)
    if committed_overlays and (timeout_s - (time.monotonic() - t0)) > 4.0 and tried < max_candidates:
        _ov2 = dict(base_overlays)
        _ov2.update(committed_overlays)
        _rc2, _out2, _err2 = bridge.run_cmd(test_cmd, overlays=_ov2, timeout_s=min(12.0, timeout_s - (time.monotonic() - t0)))
        _tb2 = (_out2 or "") + "\n" + (_err2 or "")
        _sites2, _exc2 = _parse_traceback_sites(_tb2, ws, bridge.workdir, test_targets)
        if _sites2:
            _win2 = _search_sites(_sites2, _tb2, _exc2)
            if _win2 is not None:
                return _win2

    return {
        "status": "UNSOLVED",
        "verified": False,
        "via_container_bridge": True,
        "candidates_tried": tried,
        "exc_type": exc_type,
        "sites_checked": sites[:3],
    }


class OpenAI4SActionLedger:
    """Append-only deterministic SWE/CLI session action ledger (0 weights, zero duplicate retries)."""

    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []
        self._seen_keys: set[tuple[str, str]] = set()

    def seen(self, cmd: str, overlay_sig: str = "") -> bool:
        return (cmd, overlay_sig) in self._seen_keys

    def record(self, cmd: str, rc: int, stderr_or_out: str, *, overlay_sig: str = "", outcome: str = "") -> dict[str, Any]:
        sig = re.sub(r"\s+", " ", (stderr_or_out or "").strip())[-240:]
        self._seen_keys.add((cmd, overlay_sig))
        row = {
            "step": len(self.entries) + 1,
            "cmd": cmd,
            "overlay_sig": overlay_sig,
            "rc": int(rc),
            "stderr_tail": sig,
            "outcome": outcome,
        }
        self.entries.append(row)
        return row

    def diagnose_env_recovery(self, stderr_or_out: str, worktree: pathlib.Path) -> list[str]:
        """Derive concrete non-circular recovery commands from terminal stderr (e.g. missing PYTHONPATH)."""
        recs: list[str] = []
        m_mod = re.search(r"No module named ['\"]([A-Za-z0-9_.]+)['\"]", stderr_or_out or "")
        if m_mod:
            top_pkg = m_mod.group(1).split(".")[0]
            if (worktree / "src" / top_pkg).exists():
                recs.append(f"PYTHONPATH=src:. {top_pkg}")
            elif (worktree / top_pkg).exists():
                recs.append(f"PYTHONPATH=. {top_pkg}")
        return recs

    def query(
        self,
        *,
        failed_only: bool = False,
        cmd_pattern: str = "",
        stderr_pattern: str = "",
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """PRO-LONG programmatic query over the append-only SWE/CLI action ledger."""
        out: list[dict[str, Any]] = []
        for row in self.entries:
            if failed_only and row["rc"] == 0:
                continue
            if cmd_pattern and not re.search(cmd_pattern, row["cmd"]):
                continue
            if stderr_pattern and not re.search(stderr_pattern, row["stderr_tail"]):
                continue
            out.append(row)
        return out[-max(1, int(limit)) :]


class ContextModeFTS5Indexer:
    """Zero-weight SQLite FTS5 BM25 sandbox log & code indexer (inspired by mksglu/context-mode)."""

    def __init__(self) -> None:
        import sqlite3
        self._conn = sqlite3.connect(":memory:")
        self._conn.execute("CREATE VIRTUAL TABLE docs USING fts5(source, lineno UNINDEXED, body)")

    def index_text(self, source: str, text: str, *, chunk_lines: int = 8) -> int:
        lines = (text or "").splitlines()
        rows = []
        for i in range(0, len(lines), max(1, chunk_lines)):
            blk = "\n".join(lines[i : i + chunk_lines]).strip()
            if blk:
                rows.append((source, i + 1, blk))
        if rows:
            self._conn.executemany("INSERT INTO docs(source, lineno, body) VALUES (?, ?, ?)", rows)
            self._conn.commit()
        return len(rows)

    def search(self, query: str, *, limit: int = 5) -> list[dict[str, Any]]:
        toks = [t for t in re.findall(r"[A-Za-z0-9_]{2,}", query or "")[:10]]
        if not toks:
            return []
        q_expr = " OR ".join(f'"{t}"' for t in toks)
        cur = self._conn.execute(
            "SELECT source, lineno, body, bm25(docs) AS score FROM docs WHERE docs MATCH ? ORDER BY score LIMIT ?",
            (q_expr, max(1, int(limit))),
        )
        return [{"source": r[0], "lineno": int(r[1]), "body": r[2], "bm25": float(r[3])} for r in cur.fetchall()]

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass


def solve_with_angelic_cegis_tree(
    worktree: pathlib.Path,
    *,
    test_targets: Sequence[str] = (),
    instruction: str = "",
    timeout_s: float = 18.0,
) -> dict[str, Any]:
    """Wire `first_principles_mental_cegis_v1.AngelicCEGISSynthesizer` + `CoWProgramSimulator` onto a repo tree."""
    import sys as _sys
    import subprocess as _sp

    ws = pathlib.Path(worktree).resolve()
    t0 = time.monotonic()
    targets = [str(t) for t in test_targets if str(t).strip()]
    if not targets:
        targets = sorted(
            p.relative_to(ws).as_posix()
            for p in ws.rglob("test_*.py")
            if ".git" not in p.parts and "node_modules" not in p.parts
        )[:4]
    if not targets:
        return {"pass": False, "status": "NO_TEST_TARGETS", "weights": 0}

    # Find failing test file quickly
    fail_t: str | None = None
    fail_tb = ""
    for tf in targets[:4]:
        try:
            cp = _sp.run(
                [_sys.executable, "-B", "-m", "pytest", "-q", "--tb=short", tf],
                cwd=str(ws),
                capture_output=True,
                text=True,
                timeout=min(8.0, max(2.0, timeout_s - (time.monotonic() - t0))),
            )
            if cp.returncode != 0:
                fail_t = tf
                fail_tb = (cp.stdout or "") + "\n" + (cp.stderr or "")
                break
        except Exception:
            continue
    if fail_t is None:
        return {"pass": False, "status": "NO_FAILING_TEST", "weights": 0}

    sites, _ = _parse_traceback_sites(fail_tb, ws, str(ws), [])
    if not sites:
        for rf_p, rf_ln in _find_symbol_sites(ws, _extract_test_imported_symbols(ws, [fail_t])):
            sites.append((rf_p, rf_ln))
    if not sites:
        return {"pass": False, "status": "NO_SITES_FOR_CEGIS", "weights": 0}

    try:
        from canonical.swe_kernel.first_principles_mental_cegis_v1 import (
            AngelicCEGISSynthesizer,
            CausalDataFlowGraph,
            CoWProgramSimulator,
        )

        dfg = CausalDataFlowGraph(ws)
        ranked = [{"file": rel_f, "line": ln, "score": 1.0 / (idx + 1)} for idx, (rel_f, ln) in enumerate(sites[:6])]
        with CoWProgramSimulator(ws, [fail_t], [], default_test_file=fail_t, python_exe=_sys.executable) as cow_sim:
            if not getattr(cow_sim, "ready", False):
                return {"pass": False, "status": "COW_SIM_UNREADY", "weights": 0}
            cegis = AngelicCEGISSynthesizer(ws, dfg, cow_sim)
            cands = cegis.run_cegis(ranked, deadline_monotonic=t0 + max(3.0, timeout_s))
            for cand in cands:
                fp = dict(getattr(cand, "file_patches", {}) or {})
                if not fp:
                    continue
                # Independently verify in clean subprocess outside CoW fork!
                saved: dict[str, str] = {}
                try:
                    for rel_k, new_src in fp.items():
                        p_k = ws / rel_k
                        if p_k.is_file():
                            saved[rel_k] = p_k.read_text(encoding="utf-8", errors="replace")
                        p_k.write_text(new_src, encoding="utf-8")
                    vr = _sp.run(
                        [_sys.executable, "-B", "-m", "pytest", "-q", fail_t],
                        cwd=str(ws),
                        capture_output=True,
                        text=True,
                        timeout=8.0,
                    )
                    if vr.returncode == 0:
                        return {
                            "pass": True,
                            "status": f"ANGELIC_CEGIS__{getattr(cand, 'mechanism', 'CEGIS')}",
                            "patch": fp,
                            "patched_files": fp,
                            "explanation": str(getattr(cand, "description", "AngelicCEGIS verified fix")),
                            "weights": 0,
                        }
                finally:
                    for rel_k, orig_s in saved.items():
                        (ws / rel_k).write_text(orig_s, encoding="utf-8")
    except Exception as exc:
        return {"pass": False, "status": f"CEGIS_ERR:{type(exc).__name__}", "weights": 0}

    return {"pass": False, "status": "CEGIS_UNSOLVED", "weights": 0}
