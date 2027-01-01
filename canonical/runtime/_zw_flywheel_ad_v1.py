#!/usr/bin/env python3
"""Iter AD Slice 1: Zero-Weight Continual Flywheel (`0` weights).

Unifies previously disconnected repo capabilities directly into the live SWE and
spec-synthesis hot path:
1) `RepoGraph` 1-hop slicing + `mine_repo_local_ast_idioms` (`_zw_repograph_and_jit_kb_v1`)
2) `harvest_raw_episodic_laws` (`gradient_free_law_consolidation_v1`)
3) `StepLearn` prequential hypothesis lifecycle (`K_t = (R_t, C_t, V_t)`)
4) Negative-attempt memory (`record_negative_attempt` / `is_negative_attempt`)
5) `Zero-Mem` PPR + AST donor anti-unification & hole binding (`synthesize_from_spec_compositional`)
6) `python_repository_acceptance_measurement_v1` (`measure_repo_acceptance`)
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union


def _safe_eval_literal(raw: str) -> Tuple[bool, Any]:
    try:
        return True, ast.literal_eval(raw.strip())
    except Exception:
        return False, None


def extract_inline_spec_assertions(instruction: str) -> Dict[str, Any]:
    """Extract function signature, target path, and I/O examples from NL spec text (`0` weights)."""
    txt = str(instruction or "")
    target_path: Optional[str] = None
    m_path = re.search(r"\b([A-Za-z0-9_./-]+\.py)\b", txt)
    if m_path:
        target_path = m_path.group(1)

    fn_name: Optional[str] = None
    param_names: List[str] = []
    m_def = re.search(r"def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)", txt)
    if m_def:
        fn_name = m_def.group(1)
        raw_params = [p.strip().split(":")[0].split("=")[0].strip() for p in m_def.group(2).split(",")]
        param_names = [p for p in raw_params if p and p != "self"]

    examples: List[Tuple[Tuple[Any, ...], Any]] = []
    # Match `fn(arg1, arg2) == expected` or `fn(arg1) -> expected`
    pat_call = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(([^()\n]{0,160})\)\s*(?:==|->|=>)\s*([^\n;]+)")
    for m in pat_call.finditer(txt):
        cname, args_raw, out_raw = m.group(1), m.group(2), m.group(3).strip().rstrip(".,")
        if fn_name is None:
            fn_name = cname
        elif cname != fn_name:
            continue
        ok_out, out_val = _safe_eval_literal(out_raw)
        if not ok_out:
            continue
        if not args_raw.strip():
            args_tuple: Tuple[Any, ...] = ()
        else:
            ok_args, parsed = _safe_eval_literal(f"({args_raw},)" if "," not in args_raw else f"({args_raw})")
            if not ok_args or not isinstance(parsed, tuple):
                continue
            args_tuple = parsed
        examples.append((args_tuple, out_val))

    if not param_names and examples:
        arity = len(examples[0][0])
        param_names = [f"arg{i}" if arity > 1 else "x" for i in range(arity)]
    if fn_name is None:
        m_fn = re.search(r"\b(?:function|implement|write|create)\s+`?([a-zA-Z_][a-zA-Z0-9_]*)`?", txt, re.IGNORECASE)
        if m_fn:
            fn_name = m_fn.group(1)
    return {
        "fn_name": fn_name or "solve",
        "param_names": param_names,
        "arity": len(param_names) if param_names else (len(examples[0][0]) if examples else None),
        "target_path": target_path,
        "examples": examples,
    }


def _verify_python_candidate_sandbox(
    code: str,
    fn_name: str,
    examples: Sequence[Tuple[Tuple[Any, ...], Any]],
    *,
    timeout_s: float = 2.5,
) -> Tuple[bool, str]:
    """Verify synthesized Python source in an isolated subprocess with `ast.parse` precheck."""
    try:
        ast.parse(code)
    except SyntaxError as exc:
        return False, f"SYNTAX_ERROR:{exc.lineno}"
    if not examples:
        return True, "AST_ONLY_NO_EXAMPLES"
    payload = json.dumps({"code": code, "fn_name": fn_name, "examples": list(examples)}, default=str)
    runner = (
        "import json, sys\n"
        "p = json.loads(sys.stdin.read())\n"
        "ns = {}\n"
        "exec(compile(p['code'], '<zw_synth>', 'exec'), ns, ns)\n"
        "fn = ns.get(p['fn_name'])\n"
        "if not callable(fn):\n"
        "    raise RuntimeError('MISSING_FN')\n"
        "for args, want in p['examples']:\n"
        "    got = fn(*args)\n"
        "    if got != want:\n"
        "        raise AssertionError(f'{args!r} -> {got!r} != {want!r}')\n"
        "print('OK')\n"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", runner],
            input=payload,
            text=True,
            capture_output=True,
            timeout=timeout_s,
        )
        if proc.returncode == 0 and "OK" in proc.stdout:
            return True, f"VERIFIED_{len(examples)}_EXAMPLES"
        return False, (proc.stderr or proc.stdout or f"RC_{proc.returncode}").strip()[:200]
    except Exception as exc:
        return False, f"SANDBOX_ERR:{exc}"


def anti_unify_and_bind_donor(
    donor_body: str,
    fn_name: str,
    param_names: Sequence[str],
    examples: Sequence[Tuple[Tuple[Any, ...], Any]],
    *,
    extra_constants: Sequence[Any] = (),
) -> Optional[Dict[str, Any]]:
    """Anti-unify / rebind a retrieved workspace AST donor (`0` neural weights)."""
    try:
        mod = ast.parse(donor_body)
    except SyntaxError:
        return None
    fdefs = [n for n in mod.body if isinstance(n, ast.FunctionDef)]
    if not fdefs:
        return None
    fdef = fdefs[0]
    old_args = [a.arg for a in fdef.args.args]
    if param_names and len(old_args) != len(param_names):
        return None

    class _Rebinder(ast.NodeTransformer):
        def __init__(self, target_fn: str, rename_map: Mapping[str, str]) -> None:
            self.target_fn = target_fn
            self.rename_map = dict(rename_map)

        def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
            if node is fdef:
                node.name = self.target_fn
                for a in node.args.args:
                    if a.arg in self.rename_map:
                        a.arg = self.rename_map[a.arg]
            return self.generic_visit(node)

        def visit_Name(self, node: ast.Name) -> ast.AST:
            if node.id in self.rename_map:
                return ast.copy_location(ast.Name(id=self.rename_map[node.id], ctx=node.ctx), node)
            return node

    rename = {old: new for old, new in zip(old_args, param_names)} if param_names else {}
    rebound = ast.fix_missing_locations(_Rebinder(fn_name, rename).visit(ast.parse(donor_body)))
    cand_code = ast.unparse(rebound)
    ok, detail = _verify_python_candidate_sandbox(cand_code, fn_name, examples)
    if ok:
        return {"code": cand_code, "mode": "donor_ast_rebind", "detail": detail}

    # Try small constant anti-unification substitutions from spec constants
    if extra_constants:
        consts_in_donor = sorted({
            n.value for n in ast.walk(rebound)
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, str)) and not isinstance(n.value, bool)
        }, key=lambda x: str(x))[:4]
        for old_c in consts_in_donor:
            for new_c in list(extra_constants)[:4]:
                if old_c == new_c or type(old_c) is not type(new_c):
                    continue
                class _ConstSwap(ast.NodeTransformer):
                    def visit_Constant(self, node: ast.Constant) -> ast.AST:
                        if node.value == old_c and type(node.value) is type(old_c):
                            return ast.copy_location(ast.Constant(value=new_c), node)
                        return node
                swapped = ast.fix_missing_locations(_ConstSwap().visit(ast.parse(cand_code)))
                sw_code = ast.unparse(swapped)
                ok2, detail2 = _verify_python_candidate_sandbox(sw_code, fn_name, examples)
                if ok2:
                    return {"code": sw_code, "mode": "donor_ast_const_anti_unify", "detail": detail2}
    return None


def synthesize_from_spec_compositional(
    core: Any,
    workspace: Union[str, Path],
    instruction: str,
    *,
    memory: Optional[Dict[str, Any]] = None,
    episode_id: str = "spec_synth",
) -> Dict[str, Any]:
    """Full compositional spec synthesizer (`0` weights):
    1) Try `synthesize_from_spec_unified` (`epistemic_spec_synthesizer_v1`)
    2) On `NOT_APPLICABLE`, consult `StepLearn` (`R_t`/`V_t`), `Zero-Mem` PPR + FTS5 AST donors,
       and `synthesize_structural_python_body` (Observational Equivalence), filtering out
       `is_negative_attempt` families and verifying in isolated sandbox before committing.
    """
    t0 = time.perf_counter()
    ws = Path(workspace)
    from canonical.runtime.epistemic_spec_synthesizer_v1 import synthesize_and_verify_spec
    base = synthesize_and_verify_spec(ws, instruction, memory=memory)
    if isinstance(base, dict) and base.get("status") not in (None, "NOT_APPLICABLE", "FAILED"):
        base.setdefault("weights", 0)
        return base

    kb = getattr(core, "world_kb", None)
    if kb is None:
        from canonical.runtime._zw_world_kb import get_default_world_kb
        kb = get_default_world_kb()
        core.world_kb = kb

    parsed = extract_inline_spec_assertions(instruction)
    fn_name = parsed["fn_name"]
    param_names = parsed["param_names"]
    arity = parsed["arity"]
    examples = parsed["examples"]
    spec_sig = "spec:" + hashlib.sha256(f"{fn_name}|{arity}|{instruction[:160]}".encode("utf-8")).hexdigest()[:16]

    # Auto-mount workspace AST donors + science/stdlib KB pack & index into Zero-Mem PPR
    mount_info = core.auto_mount_zero_weight_knowledge(ws)
    donor_res = core.synthesize_with_donor_fallback(instruction, arity=arity, workspace=ws)
    if donor_res.get("donors") or donor_res.get("kb_hits"):
        zm_docs = [
            {
                "id": f"donor:{d.get('func_name')}:{i}",
                "title": str(d.get("func_name") or ""),
                "text": str(d.get("body") or ""),
                "meta": {"kind": "ast_donor", "path": d.get("path", "")},
            }
            for i, d in enumerate(donor_res.get("donors") or ())
        ] + [
            {
                "id": f"kb:{h.get('title')}:{i}",
                "title": str(h.get("title") or ""),
                "text": str(h.get("body") or ""),
                "meta": {"kind": "kb_pack", "domain": h.get("domain", "")},
            }
            for i, h in enumerate(donor_res.get("kb_hits") or ())
        ]
        kb.zero_mem_index_docs(zm_docs)
    ppr_res = kb.zero_mem_ppr_retrieve(instruction, limit=5)

    # Check StepLearn R_t / V_t hypotheses first
    sl_hits = kb.steplearn_query(episode_id, instruction, limit=3)

    # Candidate family 1: Typed Observational Equivalence (`synthesize_structural_python_body`)
    candidates_tried: List[Dict[str, Any]] = []
    if examples and param_names and not kb.is_negative_attempt(spec_sig, "oe_structural"):
        extra_consts = tuple({
            c for args, out in examples for c in (*args, out)
            if isinstance(c, (int, str)) and not isinstance(c, bool)
        })[:6]
        body = core.synthesize_structural_python_body(param_names, examples, extra_constants=extra_consts)
        if body:
            code = f"def {fn_name}({', '.join(param_names)}):\n" + "\n".join(f"    {ln}" for ln in body.splitlines()) + "\n"
            ok, detail = _verify_python_candidate_sandbox(code, fn_name, examples)
            candidates_tried.append({"family": "oe_structural", "ok": ok, "detail": detail})
            if ok:
                target_rel = parsed["target_path"]
                if target_rel:
                    dst = (ws / target_rel)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_text(code, encoding="utf-8")
                hyp = kb.steplearn_record_runtime(episode_id, fn_name, "oe_structural", detail, payload={"code": code})
                return {
                    "status": "VERIFIED",
                    "mode": "COMPOSITIONAL_OE_SYNTH",
                    "fn_name": fn_name,
                    "target_path": target_rel,
                    "code": code,
                    "verification_detail": detail,
                    "steplearn_hypothesis": hyp,
                    "ppr_hits": len(ppr_res.get("hits", [])),
                    "donor_count": donor_res.get("donor_count", 0),
                    "mounted": mount_info,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "weights": 0,
                }
            kb.record_negative_attempt(spec_sig, "oe_structural", reason=detail)

    # Candidate family 2: AST Donor Anti-Unification & Rebinding (only when inline examples validate soundness)
    if examples and not kb.is_negative_attempt(spec_sig, "ast_donor_anti_unify"):
        extra_consts = tuple({
            c for args, out in examples for c in (*args, out)
            if isinstance(c, (int, str)) and not isinstance(c, bool)
        })[:6]
        for donor in donor_res.get("donors") or ():
            dbody = str(donor.get("body") or "")
            if not dbody:
                continue
            rebound = anti_unify_and_bind_donor(dbody, fn_name, param_names, examples, extra_constants=extra_consts)
            if rebound is not None:
                code = rebound["code"] + "\n"
                target_rel = parsed["target_path"]
                if target_rel:
                    dst = (ws / target_rel)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_text(code, encoding="utf-8")
                hyp = kb.steplearn_record_runtime(episode_id, fn_name, rebound["mode"], rebound["detail"], payload={"code": code})
                return {
                    "status": "VERIFIED",
                    "mode": f"COMPOSITIONAL_{rebound['mode'].upper()}",
                    "fn_name": fn_name,
                    "target_path": target_rel,
                    "code": code,
                    "verification_detail": rebound["detail"],
                    "donor_func": donor.get("func_name"),
                    "steplearn_hypothesis": hyp,
                    "ppr_hits": len(ppr_res.get("hits", [])),
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    "weights": 0,
                }
        kb.record_negative_attempt(spec_sig, "ast_donor_anti_unify", reason="NO_DONOR_PASSED_EXAMPLES")

    return {
        "status": "NOT_APPLICABLE" if not examples else "UNVERIFIED",
        "mode": "DONOR_PPR_FALLBACK_ADVISED",
        "fn_name": fn_name,
        "arity": arity,
        "examples_found": len(examples),
        "candidates_tried": candidates_tried,
        "donors": donor_res.get("donors", []),
        "kb_hits": donor_res.get("kb_hits", []),
        "ppr_hits": ppr_res.get("hits", []),
        "steplearn_suggestions": sl_hits,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "weights": 0,
    }


def solve_swe_with_flywheel(
    core: Any,
    repo_path: Union[str, Path],
    issue_text: str,
    test_targets: Sequence[str],
    *,
    trace_text: str = "",
    episode_id: str = "swe_flywheel",
    apply: bool = False,
    verify_contracts: bool = True,
) -> Dict[str, Any]:
    """Live SWE Continual Flywheel (`0` weights):
    Combines `RepoGraph` + `mine_repo_local_ast_idioms` + `harvest_raw_episodic_laws` +
    `StepLearn` (`R_t->C_t->V_t`) + `NegativeMemory` + `solve_swe_repo_atomic` / `coupled_swe`.
    """
    t0 = time.perf_counter()
    from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph, mine_repo_local_ast_idioms
    from canonical.runtime.gradient_free_law_consolidation_v1 import harvest_raw_episodic_laws

    root = Path(repo_path).resolve()
    kb = getattr(core, "world_kb", None)
    if kb is None:
        from canonical.runtime._zw_world_kb import get_default_world_kb
        kb = get_default_world_kb()
        core.world_kb = kb

    # 1. Build RepoGraph + mine repo-local AST idioms (`0` weights)
    files_map: Dict[str, str] = {}
    for p in sorted(root.rglob("*.py"))[:120]:
        rel = p.relative_to(root).as_posix()
        if "/__pycache__/" in rel or rel.startswith("."):
            continue
        try:
            files_map[rel] = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            pass
    rg = build_repograph(files_map) if files_map else None
    local_idioms = mine_repo_local_ast_idioms(files_map, max_templates=64) if files_map else {"templates": []}

    # Index repo functions into Zero-Mem PPR for fast contextual donor lookup
    if files_map:
        kb.zero_mem_index_docs([
            {"id": f"repo:{rel}", "title": rel, "text": src[:4000], "meta": {"rel": rel}}
            for rel, src in list(files_map.items())[:40]
        ])
    ppr_ctx = kb.zero_mem_ppr_retrieve(f"{issue_text} {trace_text}", limit=5)

    repo_sig = "swe:" + hashlib.sha256(f"{root.name}|{issue_text[:160]}|{','.join(test_targets)}".encode("utf-8")).hexdigest()[:16]
    sl_suggestions = kb.steplearn_query(episode_id, f"{issue_text} {trace_text}", limit=3)

    # 2. Try standard atomic SWE solver unless blocked in negative memory
    res: Dict[str, Any] = {"status": "skipped_negative_memory"}
    if not kb.is_negative_attempt(repo_sig, "solve_swe_repo_atomic"):
        res = core.solve_swe_repo_atomic(
            root,
            issue_text,
            list(test_targets),
            trace_text=trace_text,
            apply=apply,
            verify_contracts=verify_contracts,
        )
        if res.get("status") not in ("repaired", "atomic_validated"):
            kb.record_negative_attempt(repo_sig, "solve_swe_repo_atomic", reason=str(res.get("status") or "UNREPAIRED"))

    # 3. Fallback to coupled multi-hunk search when atomic single-pass fails
    if res.get("status") not in ("repaired", "atomic_validated") and not kb.is_negative_attempt(repo_sig, "run_coupled_multi_hunk_swe"):
        coupled = core.run_coupled_multi_hunk_swe(
            root,
            list(test_targets),
            issue_text=issue_text,
            trace_text=trace_text,
            session_id=episode_id,
            apply=apply,
            verify_contracts=verify_contracts,
        )
        if coupled.get("status") == "repaired":
            res = coupled
        else:
            kb.record_negative_attempt(repo_sig, "run_coupled_multi_hunk_swe", reason=str(coupled.get("status") or "COUPLED_FAILED"))

    # 4. Harvest episodic laws, E-Stitch semantic witnesses, C++17 Plotkin anti-unification & StepLearn
    harvested_laws = []
    semantic_witnesses_added = 0
    learned_rules_added = 0
    if res.get("status") in ("repaired", "atomic_validated"):
        pf = str(res.get("patched_file") or "")
        psrc = str(res.get("patched_source") or "")
        before_src = files_map.get(pf, "")
        if before_src and psrc:
            import difflib
            from canonical.swe_kernel.e_stitch_semantic_generalizer_v1 import (
                extract_semantic_edit_witnesses,
                anti_unify_semantic_witnesses,
            )
            old_lines = before_src.splitlines()
            new_lines = psrc.splitlines()
            sm = difflib.SequenceMatcher(None, old_lines, new_lines)
            line_pairs = []
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag == "replace":
                    for k in range(min(i2 - i1, j2 - j1)):
                        ol = old_lines[i1 + k].strip()
                        nl = new_lines[j1 + k].strip()
                        if ol and nl and ol != nl:
                            line_pairs.append({"repo": root.name, "old_line": ol, "new_line": nl})
            if line_pairs:
                harvested_laws = [
                    {"law_id": lw.law_id, "granularity": lw.granularity, "match_key": lw.match_key}
                    for lw in harvest_raw_episodic_laws(line_pairs)[:6]
                ]
            try:
                wits = extract_semantic_edit_witnesses(before_src, psrc, source_repo=root.name, source_file=pf)
                if wits:
                    w_bank = kb.__dict__.setdefault("_semantic_edit_witnesses", [])
                    r_bank = kb.__dict__.setdefault("_semantic_edit_rules", [])
                    for nw in wits:
                        for pw in w_bank[-16:]:
                            rule = anti_unify_semantic_witnesses(pw, nw, min_concrete_anchors=1)
                            if rule is not None:
                                r_bank.append(rule)
                                learned_rules_added += 1
                    w_bank.extend(wits)
                    semantic_witnesses_added = len(wits)
            except Exception:
                pass
        hyp = kb.steplearn_record_runtime(
            episode_id,
            f"swe:{root.name}:{pf}",
            str(res.get("repair_mode") or res.get("engine") or "swe_atomic"),
            "tests_pass",
            payload={"patched_file": pf},
        )
        res["steplearn_hypothesis"] = hyp

    # 5. Optional C stack-bound static safety audit via SlottedVersionedEGraph prover
    c_stack_audits = []
    try:
        from canonical.swe_kernel.slotted_versioned_egraph_v1 import analyze_c_stack_bounds
        for cp in sorted(root.rglob("*.c"))[:8]:
            c_src = cp.read_text(encoding="utf-8", errors="ignore")
            c_stack_audits.append({"file": cp.relative_to(root).as_posix(), **analyze_c_stack_bounds(c_src)})
    except Exception:
        pass

    res["flywheel"] = {
        "repograph_nodes": len(getattr(rg, "nodes", {})) if rg is not None else 0,
        "local_idiom_count": len(local_idioms.get("templates") or ()),
        "ppr_hits": [h["title"] for h in ppr_ctx.get("hits", [])],
        "steplearn_prior_hits": len(sl_suggestions),
        "harvested_laws": harvested_laws,
        "semantic_witnesses_added": semantic_witnesses_added,
        "learned_estitch_rules": learned_rules_added,
        "c_stack_audits": c_stack_audits,
        "negative_memory_entries": len(kb.__dict__.get("_negative_memory", {}).get(repo_sig, {})),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }
    res["weights"] = 0
    return res


def plotkin_anti_unify_ir(expr_a: str, expr_b: str) -> Dict[str, Any]:
    """C++17 E-Graph canonicalization + Plotkin anti-unification (`0` weights)."""
    from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_plotkin_lgg

    out = cpp_plotkin_lgg(str(expr_a), str(expr_b))
    if out is not None:
        return out
    return {"pattern": "?h0", "backend": "unavailable", "weights": 0}


def consolidate_git_ast_congruence(hunk_rows: Sequence[Sequence[str]]) -> Dict[str, Any]:
    """Vestige-style alpha-normalized E-Graph hunk congruence via `_cpp_egraph_ppr.so` (`0` weights)."""
    from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_git_ast_congruence

    out = cpp_git_ast_congruence(hunk_rows)
    if out is not None:
        return out
    return {"hunk_count": 0, "congruence_class_count": 0, "classes": [], "backend": "unavailable", "weights": 0}


def compress_ir_batch_cpp(exprs: Sequence[str], *, min_savings: int = 1) -> Dict[str, Any]:
    """Batch C++17 E-Stitch depth-collapse compression via `_cpp_egraph_ppr.so` (`0` weights)."""
    from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_estitch_compress_batch

    out = cpp_estitch_compress_batch(exprs, min_savings=min_savings)
    if out is not None:
        return out
    return {"expr_count": 0, "nodes_before": 0, "nodes_after": 0, "mdl_ratio": 1.0, "abstractions": [], "backend": "unavailable", "weights": 0}


def delta_egraph_saturate(
    expr_a: str,
    expr_b: str = "",
    *,
    rules: Sequence[str] = (),
    max_iters: int = 12,
    max_nodes: int = 4096,
) -> Dict[str, Any]:
    """Incremental semi-naive C++17 DeltaNodeTracker E-Graph saturation (`0` weights)."""
    from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_delta_egraph_saturate

    out = cpp_delta_egraph_saturate(
        str(expr_a),
        str(expr_b or ""),
        rules=rules,
        max_iters=max_iters,
        max_nodes=max_nodes,
    )
    if out is not None:
        return out
    return {"canonical": str(expr_a), "equivalent": False, "epochs": 0, "nodes": 0, "eclasses": 0, "backend": "unavailable", "weights": 0}


def ruler_infer_rules(
    exprs: Sequence[str] = (),
    *,
    seed_rules: Sequence[str] = (),
    max_depth: int = 2,
    max_rules: int = 16,
) -> Dict[str, Any]:
    """Synthesize minimal orthogonal rewrite laws via C++17 `DeltaEGraph` + `cvec` (`0` weights)."""
    from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_ruler_infer_rules

    out = cpp_ruler_infer_rules(exprs, seed_rules=seed_rules, max_depth=max_depth, max_rules=max_rules)
    if out is not None:
        return out
    return {"terms_enumerated": 0, "eclasses": 0, "rules_inferred": 0, "rules": [], "backend": "unavailable", "weights": 0}


def extrapolate_open_world(
    channels: Sequence[Mapping[str, Any]],
    *,
    goal: str,
    target_gap: float = 1.0,
    remaining_budget: float = 10.0,
    universe_size_hint: int = 24,
    probe_cost: float = 1.0,
) -> Dict[str, Any]:
    """Global non-local extrapolation via `global_open_world_extrapolator_v1` (`0` weights)."""
    from canonical.runtime.global_open_world_extrapolator_v1 import (
        ChannelObservation,
        estimate_unseen_opportunity_space,
    )

    obs = [
        ChannelObservation(
            channel_id=str(c.get("channel_id") or f"ch_{i}"),
            samples=int(c.get("samples", 1)),
            mean_payoff=float(c.get("mean_payoff", 0.0)),
            max_payoff=float(c["max_payoff"]) if c.get("max_payoff") is not None else None,
            payoff_std=float(c.get("payoff_std", 0.0)),
            unit_cost=float(c.get("unit_cost", 1.0)),
            metadata=dict(c.get("metadata") or {}),
        )
        for i, c in enumerate(channels)
    ]
    out = dict(
        estimate_unseen_opportunity_space(
            obs,
            goal=str(goal),
            target_gap=float(target_gap),
            remaining_budget=float(remaining_budget),
            universe_size_hint=int(universe_size_hint),
            probe_cost=float(probe_cost),
        )
    )
    out["weights"] = 0
    return out


def dispatch_escape_repair(
    state_sha256: str,
    repair_request: Mapping[str, Any],
) -> Dict[str, Any]:
    """Compile certified reached-state repair obligations via `certified_reached_escape_repair_dispatch_v1` (`0` weights)."""
    from canonical.runtime.certified_reached_escape_repair_dispatch_v1 import run as run_dispatch

    out = dict(run_dispatch({"state_sha256": str(state_sha256), "repair_request": dict(repair_request)}))
    out["weights"] = 0
    return out


def audit_c_stack_bounds(c_source: str, *, max_bytes: int = 4096) -> Dict[str, Any]:
    """Static C stack-frame bound prover via `slotted_versioned_egraph_v1` (`0` weights)."""
    from canonical.swe_kernel.slotted_versioned_egraph_v1 import analyze_c_stack_bounds

    out = dict(analyze_c_stack_bounds(c_source, max_bytes=max_bytes))
    out["weights"] = 0
    return out


def measure_repo_acceptance(args: Optional[Mapping[str, Any]] = None, root: Union[str, Path] = ".") -> Dict[str, Any]:
    """Cleanly wire `python_repository_acceptance_measurement_v1.run` (`0` weights)."""
    from canonical.runtime.bound_capabilities.python_repository_acceptance_measurement_v1 import run as run_meas

    cfg = dict(args or {})
    auto_out = "output_path" not in cfg or not cfg.get("output_path")
    if auto_out:
        cfg["output_path"] = ".zw_repo_acceptance.json"
    out_file = (Path(root).resolve() / str(cfg["output_path"]))
    try:
        out = dict(run_meas(cfg, str(root)))
        out["weights"] = 0
        return out
    finally:
        if auto_out and out_file.is_file():
            out_file.unlink(missing_ok=True)
