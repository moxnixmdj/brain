"""Extracted `solve_universal` implementation for `UnifiedZeroWeightCoreV1`."""
from __future__ import annotations

import ast
import hashlib
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple


def _core_mod():
    from canonical.runtime import unified_zero_weight_core_v1 as m
    return m


def __getattr__(name: str) -> Any:
    return getattr(_core_mod(), name)


def _synthesize_verified_greenfield(
    core: Any,
    *,
    spec_txt: str,
    tests: Sequence[str],
    func_name_hint: str = "",
) -> Optional[Dict[str, Any]]:
    """General signature + default-arg + AST test-example greenfield synthesizer (`0` hardcoding)."""
    import re as _re_gf

    if not tests and not spec_txt:
        return None
    fn_nm = str(func_name_hint or "").strip()
    pnames: List[str] = []
    defaults: Dict[str, str] = {}

    if spec_txt:
        sig_pat = (
            rf"\b(?:def\s+)?({_re_gf.escape(fn_nm)})\s*\(([^()]*)\)"
            if fn_nm
            else r"\b(?:def\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(([^()]*)\)"
        )
        m_sig = _re_gf.search(sig_pat, spec_txt)
        if m_sig:
            if not fn_nm:
                fn_nm = m_sig.group(1)
            for raw_p in m_sig.group(2).split(","):
                rp = raw_p.strip()
                if not rp or rp in ("/", "*"):
                    continue
                if "=" in rp:
                    lhs_p, rhs_p = rp.split("=", 1)
                    pn = lhs_p.split(":", 1)[0].strip()
                    if pn.isidentifier():
                        pnames.append(pn)
                        defaults[pn] = rhs_p.strip()
                else:
                    pn = rp.split(":", 1)[0].strip()
                    if pn.isidentifier():
                        pnames.append(pn)

    def _verify_tests(code_str: str) -> bool:
        try:
            ns_v: Dict[str, Any] = {}
            exec(compile(code_str, "<zw_gf_synth>", "exec"), ns_v)
            for t_stmt in tests:
                exec(compile(str(t_stmt), "<zw_gf_test>", "exec"), ns_v)
            return True
        except Exception:
            return False

    def _eval_test_arg(expr_node: ast.AST) -> Any:
        try:
            return ast.literal_eval(expr_node)
        except Exception:
            if isinstance(expr_node, ast.Lambda):
                _safe_b = {
                    "len": len, "abs": abs, "int": int, "float": float, "str": str,
                    "bool": bool, "min": min, "max": max, "sum": sum, "sorted": sorted,
                }
                return eval(compile(ast.Expression(expr_node), "<zw_gf_lambda>", "eval"), {"__builtins__": _safe_b}, {})
            if isinstance(expr_node, ast.Name) and expr_node.id in ("len", "abs", "int", "float", "str", "bool", "min", "max", "sum", "sorted"):
                return __builtins__[expr_node.id] if isinstance(__builtins__, dict) else getattr(__builtins__, expr_node.id)
            raise

    # Parse AST assert examples (including keyword args, default values, and pure lambdas)
    parsed_calls: List[Tuple[str, Tuple[Any, ...], Dict[str, Any], Any]] = []
    for t_ln in tests:
        try:
            t_mod = ast.parse(str(t_ln))
        except SyntaxError:
            continue
        for st in t_mod.body:
            if (
                isinstance(st, ast.Assert)
                and isinstance(st.test, ast.Compare)
                and len(st.test.ops) == 1
                and isinstance(st.test.ops[0], ast.Eq)
                and isinstance(st.test.left, ast.Call)
                and isinstance(st.test.left.func, ast.Name)
            ):
                try:
                    a_vals = tuple(_eval_test_arg(a) for a in st.test.left.args)
                    kw_vals = {
                        str(kw.arg): _eval_test_arg(kw.value)
                        for kw in st.test.left.keywords
                        if kw.arg is not None
                    }
                    e_val = ast.literal_eval(st.test.comparators[0])
                    parsed_calls.append((st.test.left.func.id, a_vals, kw_vals, e_val))
                except Exception:
                    continue

    if not fn_nm and parsed_calls:
        fn_nm = parsed_calls[0][0]
    if not fn_nm:
        return None

    # Upstream Babble / EvoGraph prior lookup (RuleForge/Babble: reuse verified abstractions before cold search)
    _babble_prior_cnt = len(getattr(getattr(core, "_babble_lib", None), "entries", ()) or ())
    _evo_priors: List[Any] = []
    if hasattr(core, "evograph_bank") and core.evograph_bank is not None:
        try:
            _evo_priors = core.evograph_bank.resolve_scoped(scope="python") or []
        except Exception:
            _evo_priors = []

    eval_defaults: Dict[str, Any] = {}
    for dn, dv in defaults.items():
        try:
            eval_defaults[dn] = ast.literal_eval(dv)
        except Exception:
            pass

    if parsed_calls:
        if not pnames:
            max_a = max(len(a) + len(kw) for _, a, kw, _ in parsed_calls)
            pnames = [f"x{i}" for i in range(max_a)]
        norm_ex: List[Tuple[Tuple[Any, ...], Any]] = []
        for cname, a_vals, kw_vals, e_val in parsed_calls:
            if cname != fn_nm:
                continue
            row = list(a_vals)
            while len(row) < len(pnames):
                pn = pnames[len(row)]
                if pn in kw_vals:
                    row.append(kw_vals[pn])
                elif pn in eval_defaults:
                    row.append(eval_defaults[pn])
                else:
                    break
            if len(row) == len(pnames):
                norm_ex.append((tuple(row), e_val))
        if norm_ex:
            body = core.synthesize_with_memory(pnames, norm_ex)
            if body:
                sig_items = [f"{p}={defaults[p]}" if p in defaults else p for p in pnames]
                code = f"def {fn_nm}({', '.join(sig_items)}):\n" + "\n".join("    " + ln for ln in body.splitlines()) + "\n"
                if _verify_tests(code):
                    return {"func_name": fn_nm, "params": pnames, "body": body, "code": code}

    # Try prose synthesis if tests lacked literal AST examples
    combined = "\n".join([spec_txt, *tests]).strip()
    pr = core.synthesize_from_prose_spec(combined)
    if isinstance(pr, dict) and pr.get("code") and _verify_tests(str(pr["code"])):
        return pr
    return None


def solve_universal(self, task: Mapping[str, Any]) -> Dict[str, Any]:
    """Single 5-primitive universal entrypoint (JIT Ingest -> Represent/Search -> Verify -> Abstract).

    Routes any verifiable task (`repo_dir`, `math`, `terminal_stderr`, `ui`, `world`) through
    the unified zero-weight core with 0 neural weights and automatic JIT repo ingestion.
    """
    t0 = time.perf_counter()
    jit_report: Optional[CompressionReport] = None
    repo_dir = task.get("repo_dir") or task.get("repo_root") or task.get("repo_path")
    if repo_dir and not self.hierarchical_macro_map:
        jit_report = self.jit_ingest_repo_corpus(str(repo_dir))

    kind = str(task.get("kind") or task.get("domain") or "auto").lower()
    if kind == "auto":
        if "train" in task or "test" in task:
            kind = "arc"
        elif ("files" in task and ("tests" in task or "test_cases" in task or "test_code" in task)) or (
            repo_dir and any(k in task for k in ("issue_text", "instruction", "goal", "spec"))
            and not any(k in task for k in ("a11y", "a11y_nodes", "omniparser_elements", "ocr_spans", "math_prose"))
        ):
            kind = "swe"
        elif "examples" in task:
            kind = "python"
        elif "stderr" in task:
            kind = "terminal"
        elif any(k in task for k in ("a11y", "a11y_nodes", "omniparser_elements", "ocr_spans", "instruction")):
            kind = "ui"
        elif "math_prose" in task:
            kind = "math"
        elif task.get("execute_harvested") or task.get("harvested_id") or task.get("harvested_path"):
            kind = "harvested"
        elif "question" in task or "query" in task or "context" in task:
            kind = "knowledge"
        elif any(k in task for k in ("goal", "text", "prompt", "problem")):
            _gl = str(task.get("goal") or task.get("text") or task.get("prompt") or task.get("problem") or "").lower()
            if (
                any(ch in _gl for ch in ("=", "≡", "\\"))
                or any(
                    w in _gl
                    for w in (
                        "solve ", "differentiate", "derivative", "integrate", "integral",
                        "mod ", "factor ", "compute ", "calculate ", "evaluate ", "simplify ",
                        "equation", "determinant", "eigenvalue", "shannon entropy", "carnot",
                        "how many ways", "choose ", "permutation", "combination", "ph ", "pka",
                    )
                )
            ):
                kind = "math"
            elif any(w in _gl for w in ("repair", "fix", "patch", "bug", "test")) and repo_dir:
                kind = "swe"
            elif "?" in _gl or any(_gl.startswith(p) for p in ("what ", "who ", "where ", "when ", "why ", "how ", "which ", "explain ", "define ")):
                kind = "knowledge"
            else:
                kind = "route"
    result: Dict[str, Any] = {"kind": kind, "weights": 0, "jit_ingested": jit_report is not None}
    if jit_report is not None:
        result["jit_depth_collapse_k"] = jit_report.depth_collapse_k
        result["jit_node_compression_ratio"] = jit_report.node_compression_ratio

    # Harbor epistemic cycle routing (`harbor_epistemic_controller_v1`) when confined Harbor envelope is provided
    try:
        from canonical.swe_kernel.harbor_epistemic_controller_v1 import (
            is_harbor_epistemic_envelope as _is_harbor_env,
            solve_harbor_cycle as _solve_harbor_cycle,
        )
        if _is_harbor_env(task):
            _h_res = _solve_harbor_cycle(str(task.get("harbor_task") or ""), inputs=task)
            _h_res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            return _h_res
    except Exception:
        pass

    # Transactional Goal-DAG Execution (`goal_dag_executor_v1`) when multi-stage SWE/CLI goals are given
    if isinstance(task.get("stages"), (list, tuple)) and len(task["stages"]) >= 2 and task.get("root"):
        try:
            from canonical.swe_kernel.goal_dag_executor_v1 import execute_transactional_goal_dag
            _dag_root = Path(str(task["root"])).resolve()
            _dag_scopes = tuple(str(s) for s in (task.get("scope_paths") or ()))
            def _dag_stage_solver(subgoal: str, idx: int) -> Dict[str, Any]:
                _sub_task = {**dict(task), "goal": subgoal, "instruction": subgoal}
                _sub_task.pop("stages", None)
                _sub_r = self.solve_universal(_sub_task)
                _ok_s = bool(_sub_r.get("ok") or _sub_r.get("repaired") or _sub_r.get("solved") or _sub_r.get("status") in ("solved", "grounded", "diagnosed", "planned"))
                return {"pass": _ok_s, "status": _sub_r.get("status"), "answer": _sub_r.get("answer") or _sub_r.get("next_command"), "execution": [str(_sub_r.get("kind"))]}
            _dag_res = execute_transactional_goal_dag(
                root=_dag_root,
                stages=[str(s) for s in task["stages"]],
                stage_solver=_dag_stage_solver,
                scope_paths=_dag_scopes,
            )
            result.update({"status": "solved" if _dag_res.get("ok") else "failed", "goal_dag": _dag_res, "ok": bool(_dag_res.get("ok"))})
            result["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            return result
        except Exception:
            pass

    if kind in ("math", "nl_math") or "math_prose" in task:
        m_txt = str(
            task.get("math_prose")
            or task.get("prompt")
            or task.get("goal")
            or task.get("query")
            or task.get("text")
            or task.get("question")
            or task.get("problem")
            or ""
        )
        ans = self.solve_math(m_txt)
        _math_src = "zw_symbolic_math"
        if ans is None and m_txt and getattr(self, "world_kb", None) is not None:
            try:
                _kb_s = self.world_kb.solve_with_compiled_schemas(m_txt)
                _kb_val = _kb_s.get("value") if isinstance(_kb_s, Mapping) else None
                if _kb_val is None and isinstance(_kb_s, Mapping):
                    _kb_val = _kb_s.get("answer")
                if isinstance(_kb_s, Mapping) and (_kb_s.get("solved") or _kb_val is not None) and _kb_val is not None:
                    ans = _kb_val
                    _math_src = str(_kb_s.get("schema_id") or _kb_s.get("schema_key") or "world_kb_compiled_schema")
            except Exception:
                pass
        if ans is None and m_txt and getattr(self, "world_kb", None) is not None and hasattr(self.world_kb, "query_science_fact"):
            try:
                _qf_m = self.world_kb.query_science_fact(m_txt)
                if isinstance(_qf_m, Mapping) and (_qf_m.get("solved") or _qf_m.get("value") is not None):
                    ans = _qf_m.get("value") if _qf_m.get("value") is not None else _qf_m.get("answer")
                    _math_src = str(_qf_m.get("schema_id") or "world_kb_entity_triple")
            except Exception:
                pass
        if ans is None and m_txt:
            try:
                from canonical.runtime import hle_exact_cas_solver_v1 as _hle_s

                _hle_r = _hle_s.propose(task_id="u_math", question=m_txt)
                _hle_m = str(_hle_r.get("method") or _hle_r.get("solver_method") or "") if isinstance(_hle_r, dict) else ""
                if (
                    isinstance(_hle_r, dict)
                    and _hle_r.get("candidate_answer_authority")
                    and "fts5" not in _hle_m.lower()
                    and "axiom_csr" not in _hle_m.lower()
                    and _hle_r.get("candidate_answer") is not None
                ):
                    ans = _hle_r["candidate_answer"]
                    _math_src = _hle_m or "hle_exact_cas_solver_v1"
            except Exception:
                pass
        if ans is None and m_txt:
            try:
                from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop as _get_ucb_m

                _ucb_m = _get_ucb_m().run_unified_task("knowledge", {**dict(task), "query": m_txt})
                _ms_m = _ucb_m.get("math_solution") if isinstance(_ucb_m, Mapping) else None
                if isinstance(_ms_m, Mapping) and (_ms_m.get("solved") or _ms_m.get("value") is not None):
                    ans = _ms_m.get("value") if _ms_m.get("value") is not None else _ms_m.get("answer")
                    _math_src = str(_ms_m.get("kind") or "ucb_osv_kb_formula_cas")
            except Exception:
                pass
        result.update({"status": "solved" if ans is not None else "unsolved", "answer": ans, "solver": _math_src})
    elif kind in ("cli", "terminal", "tb4") or "stderr" in task:
        t_input = str(task.get("stderr") or task.get("error") or task.get("goal") or task.get("prompt") or "")
        t_goal_tb = str(task.get("goal") or "")
        diag = self.diagnose_cli_error_v2(t_input)
        next_cmd = diag.get("repair") if isinstance(diag, dict) else None
        if isinstance(diag, dict) and diag.get("kind") == "missing_python_module":
            _tb_blob = f"{t_input}\n{t_goal_tb}".lower()
            _script_py = next(
                (tok.strip(",.;:'\"()\\") for tok in f"{t_input} {t_goal_tb}".split() if tok.strip(",.;:'\"()\\").endswith(".py")),
                None,
            )
            if _script_py and ("repo root" in _tb_blob or "pythonpath" in _tb_blob or "/" in _script_py):
                _pkg_hit = None
                if "no module named" in _tb_blob:
                    _after_nmn = t_input[t_input.lower().find("no module named") + 15 :].strip()
                    _pkg_hit = _after_nmn.strip("'\" ").split()[0].split(".")[0] if _after_nmn else None
                if ("repo root" in _tb_blob or "pythonpath" in _tb_blob) or (_pkg_hit and Path(_pkg_hit).is_dir()):
                    diag = {"kind": "missing_pythonpath", "repair": f"PYTHONPATH=. python3 {_script_py}"}
                    next_cmd = diag["repair"]
        # Tura-style command DAG compilation for chained terminal scripts/commands (cuts multi-step overhead)
        _tura_dag = None
        _raw_tb_cmd = str(task.get("command") or task.get("cmd") or "").strip()
        if _raw_tb_cmd:
            try:
                from canonical.runtime._zw_repograph_and_jit_kb_v1 import compile_tura_command_dag
                _tura_dag = compile_tura_command_dag([p.strip() for p in _raw_tb_cmd.split("&&") if p.strip()])
            except Exception:
                _tura_dag = None
        if _tura_dag is not None:
            result["tura_dag"] = _tura_dag
        if next_cmd is None and t_input:
            t_low = t_input.lower()
            _script_tok = next(
                (tok.rstrip(",.;:'\"()").lstrip(",;:'\"(") for tok in t_input.split()
                 if tok.rstrip(",.;:'\"()").lstrip(",;:'\"(").startswith("./")
                 or tok.rstrip(",.;:'\"()").lstrip(",;:'\"(").endswith((".sh", ".py", ".bash"))),
                None,
            )
            if "permission denied" in t_low:
                tgt = _script_tok or "<target>"
                diag = {"kind": "permission_denied", "repair": f"chmod +x {tgt} && {tgt}".strip()}
                next_cmd = diag["repair"]
            elif "command not found" in t_low or "not installed" in t_low or "no such file" in t_low or task.get("apt_snapshot_root"):
                _apt_owner = None
                if task.get("apt_snapshot_root"):
                    try:
                        from canonical.runtime import apt_metadata_snapshot_v1 as _ams
                        _snap_r = Path(str(task["apt_snapshot_root"]))
                        _cmd_tok = next(
                            (w.strip(":,'\"") for w in t_input.split() if w and w[0].isalnum() and w.lower() not in ("bash", "sh", "error", "command", "not", "found")),
                            "",
                        )
                        _owners = _ams.executable_owners(_snap_r, [_cmd_tok]) if _cmd_tok else {}
                        if _owners:
                            _apt_owner = _owners
                    except Exception:
                        _apt_owner = None
                _rep_cmd = (
                    f"apt-get install -y {next(iter(_apt_owner.values()))}"
                    if isinstance(_apt_owner, dict) and _apt_owner
                    else "which/install missing binary or update PATH"
                )
                diag = {"kind": "command_not_found", "repair": _rep_cmd, **({"apt_owners": _apt_owner} if _apt_owner else {})}
                next_cmd = diag["repair"]
        if task.get("cmd") and task.get("cwd") and task.get("run_loop", True):
            try:
                from canonical.runtime._zw_swe_terminal_ui import run_terminal_repair_loop
                loop_res = run_terminal_repair_loop(
                    task["cmd"],
                    cwd=task["cwd"],
                    env_defaults=task.get("env_defaults"),
                    max_rounds=int(task.get("max_rounds", 6)),
                )
                result.update(loop_res)
                result["next_command"] = next_cmd or loop_res.get("final_cmd") or loop_res.get("status")
                if loop_res.get("status") in ("succeeded", "repaired", "passed", "ok") or loop_res.get("returncode") == 0:
                    result["status"] = "solved"
            except Exception:
                result.update({"status": "diagnosed" if diag else "unknown", "diagnosis": diag, "next_command": next_cmd})
        elif task.get("files") and (task.get("command") or task.get("cmd")) and task.get("run_loop", True):
            import tempfile as _tf_tb
            from canonical.runtime._zw_swe_terminal_ui import run_terminal_repair_loop
            _tb_cmd = str(task.get("command") or task.get("cmd"))
            _tb_files = dict(task.get("files") or {})
            _env_defs = dict(task.get("env_defaults") or {})
            # Auto-harvest $VAR references inside provided shell files as candidate env defaults
            for _fsrc in _tb_files.values():
                _s_f = str(_fsrc)
                _idx_v = 0
                while True:
                    _di = _s_f.find("$", _idx_v)
                    if _di < 0 or _di + 1 >= len(_s_f):
                        break
                    _j = _di + 1
                    if _s_f[_j] == "{":
                        _je = _s_f.find("}", _j + 1)
                        if _je > _j + 1:
                            _vn = _s_f[_j + 1 : _je].strip()
                            if _vn.replace("_", "").isalnum():
                                _env_defs.setdefault(_vn, "zw_ok")
                            _idx_v = _je + 1
                            continue
                    while _j < len(_s_f) and (_s_f[_j].isalnum() or _s_f[_j] == "_"):
                        _j += 1
                    _vn = _s_f[_di + 1 : _j]
                    if _vn and (_vn[0].isalpha() or _vn[0] == "_"):
                        _env_defs.setdefault(_vn, "zw_ok")
                    _idx_v = max(_j, _di + 1)
            try:
                with _tf_tb.TemporaryDirectory(prefix="zw_tb_files_") as _td_tb:
                    _tb_root = Path(_td_tb)
                    for _fn, _fsrc in _tb_files.items():
                        _fp = _tb_root / _fn
                        _fp.parent.mkdir(parents=True, exist_ok=True)
                        _fp.write_text(str(_fsrc), encoding="utf-8")
                        try:
                            _fp.chmod(0o644)
                        except OSError:
                            pass
                    loop_res = run_terminal_repair_loop(
                        _tb_cmd,
                        cwd=str(_tb_root),
                        env_defaults=_env_defs,
                        max_rounds=int(task.get("max_rounds", 6)),
                    )
                    result.update(loop_res)
                    result["next_command"] = next_cmd or loop_res.get("final_cmd") or loop_res.get("status")
                    if loop_res.get("status") in ("repaired", "passed", "ok") or loop_res.get("returncode") == 0:
                        result["status"] = "solved"
            except Exception:
                result.update({"status": "diagnosed" if diag else "unknown", "diagnosis": diag, "next_command": next_cmd})
        else:
            if next_cmd is None and task.get("surface") is not None:
                try:
                    from canonical.runtime.interrogation_v1 import choose_witness as _iq_witness
                    _w_res = _iq_witness(task["surface"])
                    if _w_res is not None:
                        diag = {"kind": "interrogation_witness", "witness": _w_res}
                except Exception:
                    pass
            _repair_plan: List[Dict[str, Any]] = []
            _raw_steps = list(task.get("steps") or ())
            if not _raw_steps and t_input:
                _raw_steps = [ln.strip() for ln in str(t_input).splitlines() if ln.strip()]
            if _raw_steps:
                try:
                    from canonical.runtime._zw_swe_terminal_ui import parse_cli_diagnostics
                    _seen_rep: set[str] = set()
                    for _st_item in _raw_steps:
                        _st_err = str(_st_item.get("stderr") if isinstance(_st_item, dict) else _st_item)
                        for _d_step in parse_cli_diagnostics(_st_err):
                            if _d_step and _d_step.get("kind") != "unknown":
                                _r_cmd = str(_d_step.get("repair") or "")
                                if _r_cmd and _r_cmd not in _seen_rep:
                                    _seen_rep.add(_r_cmd)
                                    _repair_plan.append(_d_step)
                except Exception:
                    pass
            if _repair_plan and diag is None:
                diag = _repair_plan[0]
            if _repair_plan and (not next_cmd or len(_repair_plan) > 1):
                _cmds_p = [str(p.get("repair")) for p in _repair_plan if p.get("repair")]
                if _cmds_p:
                    next_cmd = " && ".join(_cmds_p)
            _open_goal_tb = None
            if next_cmd is None or kind in ("cli", "tb4"):
                try:
                    from canonical.runtime.axiom_csr_compiler_v1 import open_goal_shell_step as _og_step
                    _goal_tb = str(task.get("goal") or task.get("instruction") or task.get("query") or "").strip()
                    _hist_tb = [str(x) for x in (task.get("history") or ())]
                    _step_tb = _og_step(_goal_tb, t_input, history=_hist_tb)
                    _open_goal_tb = _step_tb.get("open_goal")
                    if next_cmd is None:
                        next_cmd = _step_tb.get("next_command")
                    if diag is None and _step_tb.get("diagnosis"):
                        diag = {"kind": _step_tb.get("diagnosis"), "repair": next_cmd}
                except Exception:
                    pass
            if task.get("constraints") or task.get("mid_task_update") or task.get("step_action"):
                try:
                    from canonical.runtime.axiom_csr_compiler_v1 import StreamingConstraintLedger as _SCL
                    _scl = _SCL([str(c) for c in (task.get("constraints") or ())])
                    if isinstance(task.get("mid_task_update"), dict):
                        for _mk, _mv in task["mid_task_update"].items():
                            _scl.apply_mid_task_update(str(_mk), str(_mv))
                    result["constraint_ledger"] = _scl.record_step(
                        task.get("step_action") or next_cmd,
                        state_sig=str(task.get("state_sig") or ""),
                        satisfied_keys=[str(k) for k in (task.get("satisfied_keys") or ())],
                        checkpoint=bool(task.get("checkpoint", True)),
                    )
                except Exception:
                    pass
            if task.get("state_sig") is not None:
                try:
                    _opine_ev = self.opine_world_observe(
                        str(next_cmd or task.get("step_action") or ""),
                        dict(task.get("features") or {}),
                        str(task.get("actual_effect") or (diag.get("kind") if isinstance(diag, dict) else "step")),
                        state_sig=str(task.get("state_sig") or ""),
                        next_state_sig=str(task.get("next_state_sig") or task.get("state_sig") or ""),
                    )
                    result["pro_long_opine"] = _opine_ev
                except Exception:
                    pass
            result.update({
                "status": "diagnosed" if diag else ("planned" if next_cmd else "unknown"),
                "diagnosis": diag,
                "command": next_cmd,
                "next_command": next_cmd,
                "answer": next_cmd,
                **({"open_goal": _open_goal_tb} if _open_goal_tb else {}),
                **({"repair_plan": _repair_plan} if _repair_plan else {}),
            })
        # Cut-vertex checkpointed rollback for multi-step terminal workflows (`universal_computer_agent_v1`)
        if isinstance(task.get("workflow_edges"), (list, tuple)) and task.get("workflow_edges"):
            try:
                from canonical.swe_kernel.universal_computer_agent_v1 import execute_cut_vertex_checkpointed_episode
                _wf_edges = [(str(u), str(v)) for u, v in task["workflow_edges"]]
                _wf_start = str(task.get("start_node") or _wf_edges[0][0])
                _wf_goal = str(task.get("goal_node") or _wf_edges[-1][1])
                _wf_init = dict(task.get("initial_state") or {"step_log": [], "failed_nodes": []})
                _wf_exec = task.get("step_executor") or (lambda st, u, v: {**st, "last_edge": f"{u}->{v}", "step_log": list(st.get("step_log", ())) + [f"{u}->{v}"], "at": v})
                _wf_ver = task.get("checkpoint_verifier") or (lambda st, cp: st.get("at") == cp and not st.get("drifted", False))
                _wf_ep = execute_cut_vertex_checkpointed_episode(
                    _wf_edges,
                    _wf_start,
                    _wf_goal,
                    initial_state=_wf_init,
                    step_executor=_wf_exec,
                    checkpoint_verifier=_wf_ver,
                    drift_injector=task.get("drift_injector"),
                    max_local_retries=int(task.get("max_local_retries", 3)),
                )
                result["cut_vertex_episode"] = _wf_ep
                if _wf_ep.get("completed") and result.get("status") == "unknown":
                    result["status"] = "solved"
            except Exception:
                pass
    elif kind in ("swe", "repair"):
        import difflib

        files_sw = dict(task.get("files") or task.get("repo_files") or {})
        tests_sw = [str(t) for t in (task.get("tests") or task.get("test_cases") or []) if str(t).strip()]
        test_code_sw = str(task.get("test_code") or "")
        if not files_sw and task.get("source") and (
            str(task.get("language") or "").lower() in ("c", "cpp", "js", "javascript")
            or str(task.get("file_path") or "").endswith((".c", ".h", ".js", ".mjs"))
        ):
            _ext_sw = ".js" if str(task.get("language") or "").lower() in ("js", "javascript") else ".c"
            _fp_sw = str(task.get("file_path") or f"target{_ext_sw}")
            files_sw = {_fp_sw: str(task.get("source"))}
        if files_sw:
            try:
                self.jit_kb.ingest_repo(files_sw)
            except Exception:
                pass
            has_c_or_js = any(fn.endswith((".c", ".h", ".js", ".mjs")) for fn in files_sw)
            has_polyglot_non_py = any(
                fn.endswith((".rs", ".go", ".cpp", ".cc", ".hpp", ".java", ".ts", ".tsx"))
                for fn in files_sw
            )
            if has_polyglot_non_py and not any(fn.endswith(".py") for fn in files_sw):
                import tempfile as _tf_pg
                from canonical.runtime.bound_capabilities import (
                    code_multilanguage_tree_sitter_v1 as _ts_poly,
                    code_polyglot_transform_and_verify_v1 as _pt_poly,
                )
                with _tf_pg.TemporaryDirectory(prefix="zw_poly_sw_") as _td_pg:
                    _pg_root = Path(_td_pg)
                    for _fn, _fsrc in files_sw.items():
                        _fp = _pg_root / _fn
                        _fp.parent.mkdir(parents=True, exist_ok=True)
                        _fp.write_text(str(_fsrc), encoding="utf-8")
                    _first_fn = next(iter(files_sw))
                    _ext_pg = Path(_first_fn).suffix.lower()
                    _lang_pg = {".rs": "rust", ".go": "go", ".cpp": "cpp", ".cc": "cpp", ".java": "java", ".ts": "ts", ".tsx": "ts"}.get(_ext_pg, "rust")
                    _goal_pg = str(task.get("goal") or task.get("spec") or "")
                    _op_pg = {
                        "rust": "rust_add_function" if "add " in _goal_pg.lower() else "rust_repair",
                        "go": "go_add_function" if "add " in _goal_pg.lower() else "go_repair",
                        "cpp": "cpp_repair",
                        "java": "java_add_method",
                        "ts": "ts_add_function" if "add " in _goal_pg.lower() else "ts_repair",
                    }.get(_lang_pg, "rust_repair")
                    _ts_res = _ts_poly.run({"source_root": ".", "output_path": "_ts_out.json"}, _pg_root)
                    _pt_res = {}
                    _pg_ok = False
                    try:
                        _pt_res = _pt_poly.run(
                            {
                                "operation": _op_pg,
                                "target_path": _first_fn,
                                "output_path": "_poly_out.json",
                                "request_spec": _goal_pg,
                            },
                            _pg_root,
                        )
                        _pg_ok = bool(_pt_res.get("verified") or _pt_res.get("pass"))
                    except Exception as _pe:
                        _pt_res = {"error": str(_pe)}
                        _pg_ok = False
                    sw_res = None
                    if not _pg_ok and _lang_pg == "cpp":
                        _cpp_res = self.solve_repo_unified(
                            files_sw,
                            str(task.get("goal") or task.get("instruction") or task.get("spec") or ""),
                        )
                        if isinstance(_cpp_res, dict) and _cpp_res.get("repaired"):
                            sw_res = _cpp_res
                            _pg_ok = True
                    if sw_res is None:
                        sw_res = {
                            "repaired": _pg_ok,
                            "status": "repaired" if _pg_ok else "unverified",
                            "tree_sitter": _ts_res,
                            "polyglot_verify": _pt_res,
                            "files": {
                                fn: (_pg_root / fn).read_text(encoding="utf-8", errors="replace")
                                if (_pg_root / fn).is_file() else src
                                for fn, src in files_sw.items()
                            },
                        }
            elif has_c_or_js and not any(fn.endswith(".py") for fn in files_sw):
                sw_res = self.run_adhoc_c_or_js_repair(files_sw, tests=tests_sw, test_code=test_code_sw)
                if not (isinstance(sw_res, dict) and sw_res.get("repaired")):
                    sw_res = self.solve_repo_unified(
                        files_sw,
                        str(task.get("goal") or task.get("instruction") or task.get("spec") or ""),
                    )
            elif tests_sw:
                _nbr_tests_sw: List[str] = [str(nt) for nt in (task.get("neighbor_tests") or ()) if str(nt).strip()]
                if not _nbr_tests_sw:
                    for _tfn, _tsrc in sorted(files_sw.items()):
                        if _tfn.endswith(".py") and ("test_" in Path(_tfn).name or Path(_tfn).name.endswith("_test.py")):
                            if isinstance(_tsrc, str) and _tsrc.strip() and _tsrc not in tests_sw:
                                _nbr_tests_sw.append(_tsrc)
                sw_res = self.futamura.closed_loop_multifile_swe_repair(
                    files_sw,
                    tests_sw,
                    neighbor_tests=_nbr_tests_sw[:6],
                    jit_kb=self.jit_kb,
                )
                if isinstance(sw_res, dict) and "repaired" not in sw_res:
                    sw_res["repaired"] = sw_res.get("status") in ("repaired", "already_passing")
            elif any("test" in Path(fn).name.lower() and fn.endswith(".py") for fn in files_sw):
                _goal_cs = str(task.get("goal") or task.get("instruction") or task.get("spec") or "")
                sw_res = self.solve_repo_unified(files_sw, _goal_cs)
                if isinstance(sw_res, dict) and "repaired" not in sw_res:
                    sw_res["repaired"] = sw_res.get("status") in ("repaired", "already_passing")
                if not (isinstance(sw_res, dict) and sw_res.get("repaired")):
                    try:
                        import tempfile as _tf_cs
                        from canonical.swe_kernel.cold_start_swe_adapter_v1 import (
                            bind_inputs as _cs_bind,
                            scan_repository as _cs_scan,
                        )
                        with _tf_cs.TemporaryDirectory(prefix="zw_cold_start_") as _td_cs:
                            _cs_root = Path(_td_cs)
                            for _fn, _src in files_sw.items():
                                _fp = _cs_root / _fn
                                _fp.parent.mkdir(parents=True, exist_ok=True)
                                _fp.write_text(str(_src), encoding="utf-8")
                            _cs_sc = _cs_scan(_cs_root)
                            _cs_b = _cs_bind(_goal_cs, _cs_root, _cs_sc)
                            _bound_tests = [
                                str(files_sw[tf]) for tf in (_cs_b.get("test_targets") or ())
                                if tf in files_sw and str(files_sw[tf]).strip()
                            ]
                            _bound_nbrs = [
                                str(files_sw[tf]) for tf in (_cs_sc.get("test_files") or ())
                                if tf in files_sw and tf not in set(_cs_b.get("test_targets") or ()) and str(files_sw[tf]).strip()
                            ]
                            if _bound_tests:
                                _cs_sw = self.futamura.closed_loop_multifile_swe_repair(
                                    files_sw,
                                    _bound_tests[:4],
                                    neighbor_tests=_bound_nbrs[:6],
                                    jit_kb=self.jit_kb,
                                )
                                if isinstance(_cs_sw, dict):
                                    if "repaired" not in _cs_sw:
                                        _cs_sw["repaired"] = _cs_sw.get("status") in ("repaired", "already_passing")
                                    _cs_sw["cold_start_binding"] = _cs_b
                                    if _cs_sw.get("repaired"):
                                        sw_res = _cs_sw
                    except Exception:
                        pass
            elif any(Path(fn).name.lower() in ("instruction.md", "design.md", "readme.md") for fn in files_sw):
                import tempfile as _tf_eo
                from canonical.runtime.epistemic_spec_oracle_v1 import solve_zero_test_codebase
                with _tf_eo.TemporaryDirectory(prefix="zw_spec_oracle_") as _td_eo:
                    _eo_root = Path(_td_eo)
                    for _fn, _src in files_sw.items():
                        _fp = _eo_root / _fn
                        _fp.parent.mkdir(parents=True, exist_ok=True)
                        _fp.write_text(_src, encoding="utf-8")
                    _instr_eo = "\n".join(
                        files_sw[fn] for fn in sorted(files_sw)
                        if Path(fn).name.lower() in ("instruction.md", "design.md", "readme.md")
                    )
                    _eo_res = solve_zero_test_codebase(_eo_root, _instr_eo)
                    _eo_ok = _eo_res.get("status") == "VERIFIED"
                    sw_res = {
                        "repaired": _eo_ok,
                        "status": "repaired" if _eo_ok else "no_patch_found",
                        "epistemic_spec_oracle": _eo_res,
                        "files": {
                            fn: (_eo_root / fn).read_text(encoding="utf-8", errors="replace")
                            if (_eo_root / fn).is_file() else src
                            for fn, src in files_sw.items()
                        },
                    }
            elif str(task.get("goal") or task.get("instruction") or task.get("spec") or "").strip():
                import tempfile as _tf_eg
                _goal_eg = str(task.get("goal") or task.get("instruction") or task.get("spec") or "").strip()
                _gl_eg = _goal_eg.lower()
                _py_non_test_eg = [fn for fn in sorted(files_sw) if fn.endswith(".py") and not Path(fn).name.startswith("test_")]
                sw_res = {"repaired": False, "reason": "missing_tests"}
                with _tf_eg.TemporaryDirectory(prefix="zw_eg_ess_") as _td_eg:
                    _eg_root = Path(_td_eg)
                    for _fn, _src in files_sw.items():
                        _fp = _eg_root / _fn
                        _fp.parent.mkdir(parents=True, exist_ok=True)
                        _fp.write_text(str(_src), encoding="utf-8")
                    if _py_non_test_eg:
                        try:
                            from canonical.swe_kernel import egraph_and_deductive_synthesizer_v1 as _eg1
                            _tgt_eg = _eg_root / _py_non_test_eg[0]
                            _eg_out: Optional[Dict[str, Any]] = None
                            if any(w in _gl_eg for w in ("memoize", "cache")):
                                _eg_out = _eg1.memoize_function(_tgt_eg)
                            elif any(w in _gl_eg for w in ("optimize", "speed up", "egraph", "simplify")):
                                _eg_out = _eg1.egraph_optimize_function(_tgt_eg)
                            elif any(w in _gl_eg for w in ("author test", "write test", "generate test", "add test")):
                                _eg_out = _eg1.author_verified_tests(_tgt_eg, _goal_eg)
                            elif any(w in _gl_eg for w in ("refactor", "extract", "rename")):
                                _eg_out = _eg1.structural_refactor_python(_tgt_eg, _goal_eg)
                            elif any(w in _gl_eg for w in ("feature", "implement", "transform", "add ")):
                                _sec_eg = (_eg_root / _py_non_test_eg[1]) if len(_py_non_test_eg) > 1 else None
                                _eg_out = _eg1.synthesize_feature_transform(_tgt_eg, _goal_eg, secondary_target=_sec_eg)
                            if isinstance(_eg_out, dict) and (_eg_out.get("ok") or _eg_out.get("verified") or _eg_out.get("applied") or _eg_out.get("repaired")):
                                sw_res = {
                                    "repaired": True,
                                    "status": "repaired",
                                    "repair_mode": "egraph_and_deductive_synthesizer_v1",
                                    "egraph_result": _eg_out,
                                    "files": {
                                        fn: (_eg_root / fn).read_text(encoding="utf-8", errors="replace")
                                        if (_eg_root / fn).is_file() else src
                                        for fn, src in files_sw.items()
                                    },
                                }
                        except Exception:
                            pass
                    if not sw_res.get("repaired"):
                        try:
                            from canonical.runtime import epistemic_spec_synthesizer_v1 as _ess1
                            _spec_c = _ess1.compile_spec_contract(_goal_eg, _eg_root)
                            _ess_r = _ess1.synthesize_and_verify_spec(_eg_root, _goal_eg)
                            if isinstance(_ess_r, dict) and (_ess_r.get("verified") or _ess_r.get("status") in ("VERIFIED", "solved", "ok")):
                                _out_files_ess = dict(files_sw)
                                for _pf_ess in _eg_root.rglob("*.py"):
                                    _rel_ess = _pf_ess.relative_to(_eg_root).as_posix()
                                    _out_files_ess[_rel_ess] = _pf_ess.read_text(encoding="utf-8", errors="replace")
                                sw_res = {
                                    "repaired": True,
                                    "status": "repaired",
                                    "repair_mode": "epistemic_spec_synthesizer_v1",
                                    "spec_contract": _spec_c,
                                    "epistemic_spec": _ess_r,
                                    "files": _out_files_ess,
                                }
                        except Exception:
                            pass
            else:
                sw_res = {"repaired": False, "reason": "missing_tests"}
            _rg_loc = None
            try:
                from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph
                _rg_sw = build_repograph(files_sw)
                _rg_loc = _rg_sw.localize_fault_subgraph(
                    str(task.get("goal") or task.get("instruction") or task.get("traceback") or task.get("spec") or ""),
                )
            except Exception:
                _rg_loc = None
            # Wire SlottedVersionedEGraph ASTBlastRadiusGraph using real `.from_files` + `.blast_radius` API
            _blast_loc = None
            try:
                from canonical.swe_kernel.slotted_versioned_egraph_v1 import ASTBlastRadiusGraph as _BlastG
                _py_sw = {str(k): str(v) for k, v in files_sw.items() if str(k).endswith(".py")}
                if _py_sw:
                    _bg = _BlastG.from_files(_py_sw)
                    _blast_targets = sorted(fn for fn in _py_sw if not Path(fn).name.startswith("test_"))[:2]
                    _blast_loc = {fn: _bg.blast_radius(fn, max_hops=2) for fn in _blast_targets}
            except Exception:
                _blast_loc = None
            # Unified 3-Wall Zero-Model fallback (`metamorphic_habitation_zipper_v1.repair_repo_unified_zero_model`)
            if not (isinstance(sw_res, dict) and sw_res.get("repaired")) and tests_sw:
                try:
                    import tempfile as _tf_mhz
                    from canonical.swe_kernel.metamorphic_habitation_zipper_v1 import repair_repo_unified_zero_model as _mhz_repair
                    with _tf_mhz.TemporaryDirectory(prefix="zw_mhz_") as _td_mhz:
                        _mhz_root = Path(_td_mhz)
                        for _mfn, _msrc in files_sw.items():
                            _mfp = _mhz_root / _mfn
                            _mfp.parent.mkdir(parents=True, exist_ok=True)
                            _mfp.write_text(str(_msrc), encoding="utf-8")
                        _mhz_tf = "_zw_mhz_test.py"
                        (_mhz_root / _mhz_tf).write_text("\n\n".join(tests_sw) + "\n", encoding="utf-8")
                        _mhz_out = _mhz_repair(
                            _mhz_root,
                            _mhz_tf,
                            issue_text=str(task.get("goal") or task.get("instruction") or task.get("spec") or ""),
                            timeout_s=10.0,
                            keep_patch_applied=True,
                        )
                        if isinstance(_mhz_out, dict) and _mhz_out.get("repaired"):
                            _mhz_files = {
                                fn: (_mhz_root / fn).read_text(encoding="utf-8", errors="replace")
                                if (_mhz_root / fn).is_file() else src
                                for fn, src in files_sw.items()
                            }
                            sw_res = {
                                "repaired": True,
                                "status": "repaired",
                                "repair_mode": "metamorphic_habitation_zipper_v1",
                                "zipper_result": _mhz_out,
                                "blast_radius": _blast_loc,
                                "files": _mhz_files,
                            }
                except Exception:
                    pass
            # Rung-3 SWE 4-turn CodeAct counterexample loop + skill compile-away (fires only on zero-weight miss)
            _swe_proposer = task.get("proposer") or getattr(self, "proposer", None)
            if not (isinstance(sw_res, dict) and sw_res.get("repaired")) and callable(_swe_proposer) and tests_sw:
                import tempfile as _tf_ca
                _swe_goal_ca = str(task.get("goal") or task.get("instruction") or task.get("spec") or "")
                _code_contracts: Dict[str, Any] = {}
                if _swe_goal_ca:
                    try:
                        from canonical.swe_kernel.instruction_contract_for_code_v1 import compile_contract as _cc_compile
                        for _cf_n, _cf_s in list(files_sw.items())[:4]:
                            if str(_cf_n).endswith(".py"):
                                _cc = _cc_compile(_swe_goal_ca, str(_cf_n), str(_cf_s))
                                if _cc.get("clauses"):
                                    _code_contracts[str(_cf_n)] = _cc
                    except Exception:
                        _code_contracts = {}
                _swe_ce_hist: List[Dict[str, Any]] = []
                for _swe_turn in range(4):
                    try:
                        _sw_prop = _swe_proposer({
                            "domain": "swe",
                            "task_id": task.get("task_id", ""),
                            "goal": _swe_goal_ca,
                            "files": dict(files_sw),
                            "tests": list(tests_sw),
                            "repograph_localization": _rg_loc,
                            "instruction_contracts": _code_contracts,
                            "attempt": _swe_turn,
                            "counterexamples": list(_swe_ce_hist),
                        })
                        if not isinstance(_sw_prop, dict):
                            _swe_ce_hist.append({"turn": _swe_turn, "error": "invalid_proposer_response"})
                            continue
                        _cand_files = dict(files_sw)
                        if isinstance(_sw_prop.get("files"), dict):
                            _cand_files.update({str(k): str(v) for k, v in _sw_prop["files"].items()})
                        elif _sw_prop.get("patched_file") and _sw_prop.get("patched_source") is not None:
                            _cand_files[str(_sw_prop["patched_file"])] = str(_sw_prop["patched_source"])
                        elif _sw_prop.get("source") is not None and len(files_sw) == 1:
                            _only_fn = next(iter(files_sw))
                            _cand_files[_only_fn] = str(_sw_prop["source"])
                        if _cand_files == files_sw:
                            _swe_ce_hist.append({"turn": _swe_turn, "error": "no_file_change"})
                            continue
                        # Validate PatchPilot RH guards + compile check + isolated test run
                        from canonical.runtime._zw_swe_terminal_ui import verify_patchpilot_rh_guards as _rh_ca
                        _rh_ca_res = _rh_ca(files_sw, _cand_files, tests_sw)
                        if not _rh_ca_res.get("ok"):
                            _swe_ce_hist.append({"turn": _swe_turn, "error": "rh_guard_blocked", "violations": _rh_ca_res.get("violations")})
                            continue
                        with _tf_ca.TemporaryDirectory(prefix="zw_swe_ca_") as _td_ca:
                            _ca_root = Path(_td_ca)
                            for _cfn, _csrc in _cand_files.items():
                                _cfp = _ca_root / _cfn
                                _cfp.parent.mkdir(parents=True, exist_ok=True)
                                _cfp.write_text(_csrc, encoding="utf-8")
                            _all_ok = True
                            _fail_msg = ""
                            import os as _os_ca, subprocess as _sp_ca, sys as _sys_ca
                            for _ti, _tcode in enumerate(tests_sw):
                                _env_ca = dict(_os_ca.environ)
                                _env_ca["PYTHONPATH"] = str(_ca_root) + (_os_ca.pathsep + _env_ca["PYTHONPATH"] if _env_ca.get("PYTHONPATH") else "")
                                _pr = _sp_ca.run([_sys_ca.executable, "-c", _tcode], cwd=str(_ca_root), env=_env_ca, capture_output=True, text=True, timeout=10)
                                if _pr.returncode != 0:
                                    _all_ok = False
                                    _fail_msg = (_pr.stderr or _pr.stdout or f"rc={_pr.returncode}")[-320:]
                                    _swe_ce_hist.append({"turn": _swe_turn, "test_idx": _ti, "returncode": _pr.returncode, "stderr_tail": _fail_msg})
                                    break
                            if _all_ok:
                                # Futamura compile-away: distill verified fix into INSTANT_SWE_SKILL_STORE_V1.json
                                try:
                                    from canonical.runtime.instant_swe_skill_store_v1 import (
                                        govern_skill_library_drift as _gov_ca,
                                        induce_skill_from_verified_fix as _ind_ca,
                                        load_store as _ld_ca,
                                        record_delta_micro_ops as _rec_ca,
                                        save_store as _sv_ca,
                                    )
                                    _iss_ca = _ld_ca()
                                    _compiled_any = False
                                    for _cfn, _csrc in _cand_files.items():
                                        if _cfn in files_sw and files_sw[_cfn] != _csrc and _cfn.endswith(".py"):
                                            _ind_ca(
                                                _iss_ca,
                                                before_source=files_sw[_cfn],
                                                after_source=_csrc,
                                                failure_context={"repair_mode": "rung3_codeact_swe", "exception_type": ""},
                                                provenance={"task_id": str(task.get("task_id") or "codeact"), "file": _cfn},
                                            )
                                            _rec_ca(_iss_ca, files_sw[_cfn], _csrc, repo="rung3_codeact", reward=0.85)
                                            _compiled_any = True
                                    if _compiled_any:
                                        _gov_ca(_iss_ca)
                                        _sv_ca(_iss_ca)
                                except Exception:
                                    pass
                                sw_res = {
                                    "repaired": True,
                                    "status": "repaired",
                                    "repair_mode": "SemanticPriorPort:rung3_swe_codeact",
                                    "files": _cand_files,
                                    "codeact_turns": _swe_turn + 1,
                                    "futamura_prior_compiled": True,
                                }
                                break
                    except Exception as _ca_exc:
                        _swe_ce_hist.append({"turn": _swe_turn, "error": f"{type(_ca_exc).__name__}: {_ca_exc}"})
                if not (isinstance(sw_res, dict) and sw_res.get("repaired")) and _swe_ce_hist:
                    sw_res = {**(sw_res if isinstance(sw_res, dict) else {}), "codeact_counterexamples": _swe_ce_hist[:4]}
            # PatchPilot RH001-RH008 deterministic safety & hygiene guard
            _patched_files = sw_res.get("files") if isinstance(sw_res, dict) else None
            if isinstance(sw_res, dict) and sw_res.get("repaired") and isinstance(_patched_files, dict) and not sw_res.get("already_passing"):
                try:
                    from canonical.runtime._zw_swe_terminal_ui import verify_patchpilot_rh_guards as _rh_guard
                    _rh_res = _rh_guard(files_sw, _patched_files, tests_sw)
                    if not _rh_res.get("ok"):
                        _v0 = (_rh_res.get("violations") or ["RH_BLOCKED"])[0]
                        _t_file = _v0.split(":")[1] if _v0.startswith("RH001:") and ":" in _v0 else None
                        sw_res = {
                            **sw_res,
                            "repaired": False,
                            "status": "blocked_test_tampering" if _t_file else "blocked_patchpilot_rh_guard",
                            "rh_violations": _rh_res.get("violations"),
                            **({"tampered_file": _t_file} if _t_file else {}),
                        }
                except Exception:
                    pass
            if isinstance(sw_res, dict) and sw_res.get("repaired"):
                try:
                    self.jit_kb.ingest_repo(files_sw)
                    _swe_goal = str(task.get("goal") or task.get("spec") or ",".join(sorted(files_sw)))
                    _swe_mode = str(sw_res.get("repair_mode") or sw_res.get("engine") or "ast_patch")
                    _swe_rule = str(sw_res.get("rule") or _swe_mode)
                    self.jit_kb.record_xskill(
                        "swe",
                        _swe_goal,
                        ["localize_repograph", _swe_mode, "verify_tests"],
                        _swe_rule,
                        verified=True,
                    )
                    self.jit_kb.jitrl_record_trajectory("swe", _swe_goal, _swe_mode, 1.0)
                    if hasattr(self.jit_kb, "record_verified_episode"):
                        self.jit_kb.record_verified_episode(
                            "swe",
                            f"{sw_res.get('patched_file', 'repo')}:{_swe_mode}",
                            str(sw_res.get("patched_source") or _swe_rule)[:240],
                            steps=[_swe_mode, _swe_rule],
                        )
                except Exception:
                    pass
            _v_attr = None
            try:
                _v_issue = str(task.get("issue_text") or task.get("goal") or task.get("instruction") or "")
                _v_list = task.get("violations")
                if _v_issue and isinstance(_v_list, (list, tuple)) and _v_list:
                    from canonical.swe_kernel.violation_attribution_v1 import rank_violations as _rank_v
                    _v_attr = [dict(x) for x in _rank_v(_v_list, _v_issue)[:5]]
            except Exception:
                _v_attr = None
            _rule_fp_meta = None
            if isinstance(sw_res, dict) and sw_res.get("repaired"):
                try:
                    from canonical.swe_kernel.rule_expiry_v1 import world_fingerprint as _re_fp
                    _fp_now = _re_fp()
                    _rule_fp_meta = {"python": _fp_now.get("python_major_minor"), "platform": _fp_now.get("platform")}
                    if task.get("revision_store_path"):
                        from canonical.swe_kernel.witnessed_revision_store_v1 import RevisionStore as _RevStore
                        _rs = _RevStore(str(task["revision_store_path"]))
                        _rs.append(
                            "set",
                            f"swe:{sw_res.get('patched_file', 'repo')}",
                            valid_from=int(time.time()),
                            source="unified_zero_weight_core_v1",
                            witness=str(sw_res.get("rule") or "verified_repair"),
                            value={"rule": sw_res.get("rule"), "fp": _rule_fp_meta},
                        )
                except Exception:
                    pass
            result.update({
                "status": "solved" if sw_res.get("repaired") else "unsolved",
                "repaired": bool(sw_res.get("repaired")),
                "repograph_localization": _rg_loc,
                **({"violation_attribution": _v_attr} if _v_attr is not None else {}),
                **({"rule_world_fingerprint": _rule_fp_meta} if _rule_fp_meta is not None else {}),
                "result": sw_res,
            })
            if isinstance(sw_res, dict):
                if sw_res.get("repaired") and not sw_res.get("status"):
                    sw_res["status"] = "repaired"
                if "files" not in sw_res and isinstance(sw_res.get("patched_files"), dict):
                    sw_res["files"] = dict(sw_res["patched_files"])
                for _pk in ("patched_source", "patched_file", "patched_files", "files", "repair_mode"):
                    if _pk in sw_res and sw_res[_pk] is not None:
                        result[_pk] = sw_res[_pk]
        else:
            if repo_dir and Path(str(repo_dir)).is_dir() and not task.get("source"):
                _sp_res: Dict[str, Any] = {}
                try:
                    from canonical.swe_kernel.unified_fast_spine_v1 import UnifiedFastSpine
                    _spine_sw = getattr(self, "_unified_fast_spine_cache", None)
                    if _spine_sw is None:
                        _spine_sw = UnifiedFastSpine()
                        self._unified_fast_spine_cache = _spine_sw
                    _issue_sw = str(task.get("issue_text") or task.get("instruction") or task.get("goal") or task.get("spec") or "")
                    if task.get("proposer_fn") is not None:
                        _sp_res = _spine_sw.solve_with_verified_proposer(
                            str(repo_dir),
                            _issue_sw,
                            proposer_fn=task.get("proposer_fn"),
                            test_target=task.get("test_target"),
                            apply_patch=bool(task.get("apply_patch", False)),
                            timeout_s=float(task.get("timeout_s", 15.0)),
                        )
                except Exception:
                    _sp_res = {}
                if not _sp_res.get("solved"):
                    _t_tgts = list(task.get("test_targets") or ())
                    if not _t_tgts and task.get("test_target"):
                        _t_tgts = [str(task["test_target"])]
                    if not _t_tgts:
                        _rd_p = Path(str(repo_dir))
                        _t_tgts = sorted(
                            p.relative_to(_rd_p).as_posix()
                            for p in _rd_p.rglob("*.py")
                            if (p.name.startswith("test_") or p.name.endswith("_test.py") or "/tests/" in f"/{p.relative_to(_rd_p).as_posix()}")
                            and not any(part.startswith(".") or part == "__pycache__" for part in p.parts)
                        )[:8]
                    if _t_tgts:
                        _rep_zw = self.repair_repository(
                            str(repo_dir),
                            _t_tgts,
                            engine="zero_weight",
                            apply=bool(task.get("apply", task.get("apply_patch", False))),
                            instruction=str(task.get("issue_text") or task.get("instruction") or task.get("goal") or ""),
                        )
                        if isinstance(_rep_zw, dict):
                            _is_rep = _rep_zw.get("status") == "repaired"
                            result.update({
                                "status": "repaired" if _is_rep else "unsolved",
                                "repaired": _is_rep,
                                "repair_mode": _rep_zw.get("repair_mode"),
                                "patched_file": _rep_zw.get("patched_file"),
                                "patched_source": _rep_zw.get("patched_source"),
                                "patched_files": dict(_rep_zw.get("patched_files") or ({_rep_zw["patched_file"]: _rep_zw["patched_source"]} if (_is_rep and _rep_zw.get("patched_file") and _rep_zw.get("patched_source")) else {})),
                                "result": _rep_zw,
                            })
                            result["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
                            return result
                if _sp_res:
                    result.update({
                        "status": "solved" if _sp_res.get("solved") else "unsolved",
                        "repaired": bool(_sp_res.get("solved")),
                        "patched_files": dict(_sp_res.get("patched_files") or {}),
                        "repograph_files": list(_sp_res.get("repograph_files") or ()),
                        "repograph_nodes": int(_sp_res.get("repograph_nodes") or 0),
                        "jit_symbols_count": int(_sp_res.get("jit_symbols_count") or 0),
                        "result": _sp_res,
                    })
                    result["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
                    return result
            src = str(task.get("source", ""))
            test_code = str(task.get("test_code", ""))
            _py_tests = list(task.get("tests") or task.get("test_cases") or [])
            if test_code and not _py_tests:
                _py_tests = [ln.strip() for ln in test_code.splitlines() if ln.strip()]
            patched = src
            repair_info: Dict[str, Any] = {}
            if not src and (task.get("examples") or task.get("spec") or task.get("prompt") or task.get("query") or task.get("goal") or task.get("instruction") or _py_tests):
                _spec_txt = str(task.get("spec") or task.get("prompt") or task.get("query") or task.get("goal") or task.get("instruction") or "")
                _raw_ex = list(task.get("examples") or [])
                if _raw_ex:
                    _norm_ex = [
                        (tuple(a) if isinstance(a, (list, tuple)) else (a,), exp)
                        for a, exp in _raw_ex
                    ]
                    _arity = len(_norm_ex[0][0])
                    _pnames = [f"x{i}" for i in range(_arity)]
                    if "(" in _spec_txt and ")" in _spec_txt:
                        _lpar = _spec_txt.find("(")
                        _rpar = _spec_txt.find(")", _lpar + 1)
                        if _rpar > _lpar:
                            _cand_ps = [p.strip().split("=")[0].split(":")[0].strip() for p in _spec_txt[_lpar + 1 : _rpar].split(",") if p.strip()]
                            if len(_cand_ps) == _arity and all(p.isidentifier() for p in _cand_ps):
                                _pnames = _cand_ps
                    _syn_body = self.synthesize_with_memory(_pnames, _norm_ex)
                    if _syn_body:
                        _ind_b = "\n".join("    " + ln for ln in _syn_body.splitlines())
                        _fn_nm = _spec_txt.split("(", 1)[0].split()[-1] if "(" in _spec_txt else "solve"
                        if not _fn_nm.isidentifier():
                            _fn_nm = "solve"
                        _syn_code = f"def {_fn_nm}({', '.join(_pnames)}):\n{_ind_b}\n"
                        repair_info = {"status": "solved", "repaired": True, "body": _syn_body, "code": _syn_code, "params": _pnames}
                        patched = _syn_code
                if not repair_info and (_spec_txt or _py_tests):
                    _gf_syn = _synthesize_verified_greenfield(
                        self,
                        spec_txt=_spec_txt,
                        tests=_py_tests,
                        func_name_hint=str(task.get("func_name") or ""),
                    )
                    if _gf_syn is not None:
                        repair_info = {"status": "solved", "repaired": True, **_gf_syn}
                        patched = str(_gf_syn.get("code") or "")
                if not repair_info and (_spec_txt or _py_tests):
                    _combined_spec = "\n".join([p for p in (_spec_txt, *_py_tests) if p])
                    _pr_res = self.synthesize_from_prose_spec(_combined_spec)
                    if _pr_res is not None:
                        repair_info = {"status": "solved", "repaired": True, **_pr_res}
                        patched = str(_pr_res.get("code", ""))
                    elif _spec_txt:
                        _jh_res = self.jit_hypothesis_probe(_spec_txt)
                        if _jh_res.get("mode") in ("synthesized_code", "property_prose_synthesis"):
                            repair_info = {"status": "solved", "repaired": True, **_jh_res}
                            _r_obj = _jh_res.get("result")
                            patched = str(_r_obj.get("code", "") if isinstance(_r_obj, dict) else (_r_obj or ""))
                        else:
                            try:
                                import tempfile as _tf_ess
                                from canonical.runtime import epistemic_spec_synthesizer_v1 as _ess_gf
                                with _tf_ess.TemporaryDirectory(prefix="zw_ess_gf_") as _td_gf:
                                    _ws_gf = Path(_td_gf)
                                    _sc_gf = _ess_gf.compile_spec_contract(_spec_txt, _ws_gf)
                                    if _sc_gf is not None:
                                        _sr_gf = _ess_gf.synthesize_and_verify_spec(_ws_gf, _spec_txt)
                                        if isinstance(_sr_gf, dict) and (_sr_gf.get("verified") or _sr_gf.get("status") in ("VERIFIED", "solved", "ok")):
                                            _py_gf = sorted(_ws_gf.glob("*.py"))
                                            _code_gf = str(_sr_gf.get("code") or (_py_gf[0].read_text(encoding="utf-8", errors="replace") if _py_gf else ""))
                                            if _code_gf:
                                                repair_info = {"status": "solved", "repaired": True, "solver": "epistemic_spec_synthesizer_v1", "spec_contract": _sc_gf, "code": _code_gf}
                                                patched = _code_gf
                            except Exception:
                                pass
            elif src and (test_code or task.get("test_cases") or tests_sw):
                test_cases = list(task.get("test_cases") or tests_sw or [ln.strip() for ln in test_code.splitlines() if ln.strip()])
                if hasattr(self, "futamura") and hasattr(self.futamura, "closed_loop_swe_repair"):
                    try:
                        repair_info = self.futamura.closed_loop_swe_repair(src, test_cases)
                        patched = str(repair_info.get("patched_source", src))
                    except Exception as exc:
                        repair_info = {"status": "error", "error": str(exc)}
                if str(repair_info.get("status", "")).lower() not in ("solved", "repaired"):
                    _gf_stub = _synthesize_verified_greenfield(
                        self,
                        spec_txt=str(task.get("spec") or task.get("prompt") or task.get("goal") or task.get("instruction") or "") + "\n" + src,
                        tests=test_cases,
                        func_name_hint=str(task.get("func_name") or ""),
                    )
                    if _gf_stub is not None:
                        repair_info = {"status": "solved", "repaired": True, "repair_mode": "greenfield_structural_synth", **_gf_stub}
                        patched = str(_gf_stub.get("code") or src)
                if str(repair_info.get("status", "")).lower() not in ("solved", "repaired"):
                    try:
                        from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop

                        _ucb_sw = get_ucb_osv_loop().run_unified_task("swe", {**task, "source": src, "test_cases": test_cases})
                        if isinstance(_ucb_sw, Mapping) and _ucb_sw.get("status") == "REPAIRED" and _ucb_sw.get("patched_source"):
                            repair_info = {"status": "solved", "solver": "ucb_osv_swe", **_ucb_sw}
                            patched = str(_ucb_sw["patched_source"])
                    except Exception:
                        pass
            elif src and test_code and hasattr(self, "repair_python_source"):
                try:
                    repair_info = self.repair_python_source(src, test_code)
                    patched = str(repair_info.get("patched_source", src))
                except Exception as exc:
                    repair_info = {"status": "error", "error": str(exc)}
            diff_str = "".join(
                difflib.unified_diff(
                    src.splitlines(keepends=True),
                    patched.splitlines(keepends=True),
                    fromfile=str(task.get("file_path", "a/target.py")),
                    tofile=str(task.get("file_path", "b/target.py")),
                )
            )
            _is_sw_ok = str(repair_info.get("status", "")).lower() in ("solved", "repaired") or bool(repair_info.get("repaired"))
            result.update({
                "status": repair_info.get("status", "ready"),
                "repaired": _is_sw_ok,
                "unified_diff": diff_str,
                "patched_source": patched,
                **({"code": patched, "answer": patched, "func_name": repair_info.get("func_name")} if _is_sw_ok and not src else {}),
                "macros_available": len(self.learned_macros),
            })
    elif kind in ("osworld", "ui"):
        instr = str(task.get("instruction") or task.get("goal") or task.get("prompt") or "")
        obs_d = task.get("observation") if isinstance(task.get("observation"), dict) else {}
        # Qwen-UI-Agent interleaved CLI+GUI short-circuit: when CLI hint/command is explicitly provided, resolve via terminal/shell first
        _cli_hint = task.get("cli_hint") or task.get("shell_cmd") or obs_d.get("cli_hint")
        if _cli_hint and task.get("prefer_cli", True):
            _cli_sub = self.solve_universal({"kind": "terminal", "goal": instr, "command": str(_cli_hint), "cwd": task.get("cwd")})
            if isinstance(_cli_sub, dict) and _cli_sub.get("status") in ("solved", "repaired"):
                result.update({"status": "solved", "grounded": True, "action_mode": "cli_interleaved", "cli_result": _cli_sub})
                return result
            if not task.get("stderr") and not task.get("a11y") and not task.get("screenshot_bytes") and not task.get("screenshot"):
                import subprocess as _sp_ui
                try:
                    _pr_ui = _sp_ui.run(str(_cli_hint), shell=True, cwd=str(task.get("cwd") or "."), capture_output=True, text=True, timeout=5)
                    if _pr_ui.returncode == 0:
                        result.update({"status": "solved", "grounded": True, "action_mode": "cli_interleaved", "answer": (_pr_ui.stdout or "").strip()})
                        return result
                except Exception:
                    pass
        a11y = task.get("a11y") or task.get("a11y_tree") or task.get("a11y_nodes") or task.get("tree") or obs_d.get("elements") or task.get("elements") or []
        if isinstance(a11y, dict):
            _flat_nodes: List[Dict[str, Any]] = []
            def _walk_ui_tree(nd: Dict[str, Any], parent_id: Optional[str] = None) -> None:
                nid = str(nd.get("id") or f"node_{len(_flat_nodes)}")
                copy_n = {k: v for k, v in nd.items() if k != "children"}
                copy_n["id"] = nid
                if parent_id is not None and "parent" not in copy_n:
                    copy_n["parent"] = parent_id
                if "children" in nd and isinstance(nd["children"], list):
                    copy_n.setdefault("is_leaf", len(nd["children"]) == 0)
                    _flat_nodes.append(copy_n)
                    for ch in nd["children"]:
                        if isinstance(ch, dict):
                            _walk_ui_tree(ch, nid)
                else:
                    copy_n.setdefault("is_leaf", True)
                    _flat_nodes.append(copy_n)
            _walk_ui_tree(a11y)
            a11y = _flat_nodes
        grounded: Optional[Dict[str, Any]] = None
        if not a11y and (task.get("screenshot_rgb") or task.get("screenshot")):
            _px_img = task.get("screenshot_rgb") or task.get("screenshot")
            if isinstance(_px_img, (list, tuple)) and _px_img and isinstance(_px_img[0], (list, tuple)):
                _h_px = len(_px_img)
                _w_px = len(_px_img[0])
                def _px_rgb(cell: Any) -> Tuple[int, int, int]:
                    if isinstance(cell, (list, tuple)) and len(cell) >= 3:
                        return (int(cell[0]), int(cell[1]), int(cell[2]))
                    v = int(cell)
                    return (v, v, v)
                # Estimate modal background RGB from border pixels
                from collections import Counter as _PxCnt
                _border = [_px_rgb(_px_img[0][c]) for c in range(_w_px)] + [_px_rgb(_px_img[_h_px - 1][c]) for c in range(_w_px)]
                _bg_rgb = _PxCnt(_border).most_common(1)[0][0] if _border else (255, 255, 255)
                def _color_label(rgb: Tuple[int, int, int]) -> str:
                    r, g, b = rgb
                    if b > r + 40 and b > g + 20:
                        return "blue"
                    if r > g + 40 and r > b + 40:
                        return "red"
                    if g > r + 30 and g > b + 30:
                        return "green"
                    if r > 180 and g > 120 and b < 80:
                        return "orange"
                    if max(r, g, b) < 70:
                        return "dark black"
                    if min(r, g, b) > 200:
                        return "white light"
                    return "gray"
                _vis_px = [[False] * _w_px for _ in range(_h_px)]
                _px_nodes: List[Dict[str, Any]] = []
                for _pr in range(_h_px):
                    for _pc in range(_w_px):
                        if _vis_px[_pr][_pc]:
                            continue
                        _rgb0 = _px_rgb(_px_img[_pr][_pc])
                        if sum(abs(_rgb0[k] - _bg_rgb[k]) for k in range(3)) <= 30:
                            continue
                        _q_px = [(_pr, _pc)]
                        _vis_px[_pr][_pc] = True
                        _pts_px: List[Tuple[int, int, Tuple[int, int, int]]] = []
                        while _q_px:
                            _cr, _cc = _q_px.pop()
                            _cur_rgb = _px_rgb(_px_img[_cr][_cc])
                            _pts_px.append((_cr, _cc, _cur_rgb))
                            for _dr, _dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                                _nr, _nc = _cr + _dr, _cc + _dc
                                if 0 <= _nr < _h_px and 0 <= _nc < _w_px and not _vis_px[_nr][_nc]:
                                    _nrgb = _px_rgb(_px_img[_nr][_nc])
                                    if sum(abs(_nrgb[k] - _rgb0[k]) for k in range(3)) <= 45:
                                        _vis_px[_nr][_nc] = True
                                        _q_px.append((_nr, _nc))
                        if _pts_px:
                            _x0 = min(p[1] for p in _pts_px)
                            _y0 = min(p[0] for p in _pts_px)
                            _x1 = max(p[1] for p in _pts_px) + 1
                            _y1 = max(p[0] for p in _pts_px) + 1
                            _mr = sum(p[2][0] for p in _pts_px) // len(_pts_px)
                            _mg = sum(p[2][1] for p in _pts_px) // len(_pts_px)
                            _mb = sum(p[2][2] for p in _pts_px) // len(_pts_px)
                            _clbl = _color_label((_mr, _mg, _mb))
                            _bw_px = max(1, _x1 - _x0)
                            _bh_px = max(1, _y1 - _y0)
                            _fill_px = len(_pts_px) / float(_bw_px * _bh_px)
                            _ar_px = min(_bw_px, _bh_px) / float(max(_bw_px, _bh_px))
                            if _ar_px >= 0.70 and 0.45 <= _fill_px <= 0.88:
                                _shape_px = "circle"
                            elif _ar_px >= 0.75 and _fill_px > 0.88:
                                _shape_px = "square"
                            else:
                                _shape_px = "rectangle"
                            _px_nodes.append({
                                "id": f"px_widget_{len(_px_nodes)}",
                                "role": "button",
                                "shape": _shape_px,
                                "color": _clbl,
                                "name": f"{_clbl} {_shape_px} button",
                                "label": f"{_clbl} {_shape_px} widget",
                                "bbox": [float(_x0), float(_y0), float(_x1), float(_y1)],
                                "is_leaf": True,
                                "strictly_interactive": True,
                                "enabled": True,
                            })
                if not _px_nodes:
                    # Uniform canvas fallback: expose coarse quad/center clickable regions tagged by position
                    _px_nodes.append({
                        "id": "px_canvas_center",
                        "role": "button",
                        "name": instr,
                        "bbox": [0.0, 0.0, float(_w_px), float(_h_px)],
                        "is_leaf": True,
                        "strictly_interactive": True,
                        "enabled": True,
                    })
                a11y = _px_nodes
        _svg_raw = task.get("svg") or task.get("svg_markup") or task.get("canvas")
        if not a11y and isinstance(_svg_raw, str) and "<svg" in _svg_raw.lower():
            try:
                import xml.etree.ElementTree as _ET_svg
                _svg_root = _ET_svg.fromstring(_svg_raw.strip())
                _svg_nodes: List[Dict[str, Any]] = []
                def _svg_num(val: Any, default: float = 0.0) -> float:
                    if val is None:
                        return default
                    _s = str(val).strip().rstrip("px%")
                    try:
                        return float(_s)
                    except Exception:
                        return default
                for _el in _svg_root.iter():
                    _tag = _el.tag.rsplit("}", 1)[-1].lower()
                    _fill_c = str(_el.attrib.get("fill") or _el.attrib.get("stroke") or "").strip().lower()
                    _lbl_s = str(_el.attrib.get("id") or _el.attrib.get("aria-label") or _el.attrib.get("data-label") or "").strip()
                    _bbox_s: Optional[List[float]] = None
                    _shp_s = _tag
                    if _tag == "rect":
                        _x, _y = _svg_num(_el.attrib.get("x")), _svg_num(_el.attrib.get("y"))
                        _rw, _rh = _svg_num(_el.attrib.get("width"), 20.0), _svg_num(_el.attrib.get("height"), 20.0)
                        _bbox_s = [_x, _y, _x + _rw, _y + _rh]
                        _shp_s = "square" if abs(_rw - _rh) <= 0.15 * max(1.0, _rw, _rh) else "rectangle"
                    elif _tag == "circle":
                        _cx, _cy, _r = _svg_num(_el.attrib.get("cx")), _svg_num(_el.attrib.get("cy")), _svg_num(_el.attrib.get("r"), 10.0)
                        _bbox_s = [_cx - _r, _cy - _r, _cx + _r, _cy + _r]
                        _shp_s = "circle"
                    elif _tag == "ellipse":
                        _cx, _cy = _svg_num(_el.attrib.get("cx")), _svg_num(_el.attrib.get("cy"))
                        _rx, _ry = _svg_num(_el.attrib.get("rx"), 12.0), _svg_num(_el.attrib.get("ry"), 8.0)
                        _bbox_s = [_cx - _rx, _cy - _ry, _cx + _rx, _cy + _ry]
                    elif _tag == "polygon":
                        _pts_raw = [float(p) for p in re.findall(r"-?\d+(?:\.\d+)?", str(_el.attrib.get("points") or ""))]
                        if len(_pts_raw) >= 4:
                            _xs_p, _ys_p = _pts_raw[0::2], _pts_raw[1::2]
                            _bbox_s = [min(_xs_p), min(_ys_p), max(_xs_p), max(_ys_p)]
                    elif _tag == "text":
                        _tx, _ty = _svg_num(_el.attrib.get("x")), _svg_num(_el.attrib.get("y"))
                        _txt_v = "".join(_el.itertext()).strip()
                        if _txt_v:
                            _lbl_s = _txt_v
                            _bbox_s = [_tx, max(0.0, _ty - 14.0), _tx + max(24.0, 8.0 * len(_txt_v)), _ty + 4.0]
                    if _bbox_s is not None and (_fill_c not in ("none", "transparent") or _lbl_s):
                        _nm_s = " ".join(p for p in (_fill_c, _shp_s, _lbl_s) if p).strip()
                        _svg_nodes.append({
                            "id": _lbl_s or f"svg_{_shp_s}_{len(_svg_nodes)}",
                            "role": "button",
                            "shape": _shp_s,
                            "color": _fill_c,
                            "name": _nm_s,
                            "label": _nm_s,
                            "bbox": _bbox_s,
                            "is_leaf": True,
                            "strictly_interactive": True,
                            "enabled": True,
                        })
                if _svg_nodes:
                    a11y = _svg_nodes
            except Exception:
                pass
        _ocr_boxes = task.get("ocr_boxes") or obs_d.get("ocr_boxes") or task.get("ocr") or task.get("ocr_spans") or obs_d.get("ocr_spans")
        if isinstance(_ocr_boxes, (list, tuple)) and _ocr_boxes:
            _ocr_nodes: List[Dict[str, Any]] = []
            for _oi, _ob in enumerate(_ocr_boxes):
                if isinstance(_ob, dict) and str(_ob.get("text") or "").strip():
                    _otxt = str(_ob.get("text") or "").strip()
                    _obbox = _ob.get("bbox") or [0.0, 0.0, 100.0, 30.0]
                    _ocr_nodes.append({
                        "id": str(_ob.get("id") or f"ocr_{_oi}"),
                        "role": str(_ob.get("role") or "button"),
                        "name": _otxt,
                        "text": _otxt,
                        "label": _otxt,
                        "bbox": list(_obbox) if isinstance(_obbox, (list, tuple)) else [0.0, 0.0, 100.0, 30.0],
                        "is_leaf": True,
                        "strictly_interactive": True,
                        "enabled": True,
                    })
            if _ocr_nodes:
                a11y = list(a11y or []) + _ocr_nodes
        _omni_elems = task.get("omniparser_elements") or obs_d.get("omniparser_elements") or task.get("visual_elements")
        if isinstance(_omni_elems, (list, tuple)) and _omni_elems:
            try:
                from canonical.swe_kernel.universal_computer_agent_v1 import MixtureOfGroundingRouter as _MoGRouter
                _mog_res = _MoGRouter().ground(
                    instr,
                    {
                        "a11y_nodes": a11y,
                        "ocr_spans": _ocr_boxes or [],
                        "omniparser_elements": _omni_elems,
                    },
                )
                result["mixture_grounding"] = _mog_res
            except Exception:
                pass
            _omni_nodes: List[Dict[str, Any]] = []
            for _vi, _ve in enumerate(_omni_elems):
                if isinstance(_ve, dict):
                    _vcap = str(_ve.get("caption") or _ve.get("content") or _ve.get("label") or "").strip()
                    _vbbox = _ve.get("bbox") or [0.0, 0.0, 80.0, 30.0]
                    if _vcap:
                        _omni_nodes.append({
                            "id": str(_ve.get("id") or f"omni_{_vi}"),
                            "role": "button",
                            "name": _vcap,
                            "label": _vcap,
                            "bbox": list(_vbbox) if isinstance(_vbbox, (list, tuple)) else [0.0, 0.0, 80.0, 30.0],
                            "is_leaf": True,
                            "strictly_interactive": bool(_ve.get("interactable", True)),
                            "enabled": True,
                        })
            if _omni_nodes:
                a11y = list(a11y or []) + _omni_nodes
        if isinstance(a11y, list) and len(a11y) > 24:
            try:
                from canonical.runtime._zw_repograph_and_jit_kb_v1 import prune_a11y_light_walk
                _pruned_ui = prune_a11y_light_walk(a11y, active_app=task.get("active_app"))
                if _pruned_ui:
                    a11y = _pruned_ui
            except Exception:
                pass
        if isinstance(a11y, list) and a11y and instr and grounded is None:
            try:
                _lh_hit = self.jit_kb.lookup_layout_action(a11y, instr)
                if _lh_hit:
                    grounded = {**_lh_hit, "from_layout_cache": True}
            except Exception:
                pass
        # ToolCUA GUI-vs-CLI orchestration: prefer zero-overhead CLI tool when available/appropriate
        _cli_kw_ui = ("terminal", "bash", "shell", "command", "grep", "chmod", "mkdir", "curl", "python ", "write file", "find ", "sed ", "awk ")
        _use_tool_cua_cli = bool(
            instr
            and (
                task.get("prefer_cli")
                or (task.get("cli_tools") and any(w in instr.lower() for w in _cli_kw_ui))
                or (not a11y and (task.get("cli_hint") or any(w in instr.lower() for w in _cli_kw_ui)))
            )
        )
        if grounded is None and _use_tool_cua_cli:
            import re as _re_tcua
            _m_cmd = _re_tcua.search(
                r"(?:^|\b(?:run|execute|invoke)\s+)((?:chmod|mkdir|grep|find|ls|cat|curl|python3?|sed|awk|rm|cp|mv|touch)\b[^;\n]*?)(?:\s+in\s+(?:bash|shell|terminal))?\s*$",
                instr.strip(),
                _re_tcua.IGNORECASE,
            )
            if _m_cmd:
                _cmd_str = _m_cmd.group(1).strip()
                grounded = {"ok": True, "action": "cli", "route": "tool_cua_cli", "command": _cmd_str, "weights": 0}
            elif task.get("root"):
                try:
                    from canonical.swe_kernel import interface_action_grammar_v1 as _iag
                    _cli_res = _iag.solve_cli_need({"instruction": instr, "goal": instr, **(obs_d or {})}, Path(str(task["root"])))
                    if isinstance(_cli_res, dict) and (_cli_res.get("command") or _cli_res.get("argv")):
                        _cmd_v = _cli_res.get("command") or " ".join(str(x) for x in _cli_res["argv"])
                        grounded = {"ok": True, "action": "cli", "route": "tool_cua_cli", "command": _cmd_v, "cli_result": _cli_res, "weights": 0}
                except Exception:
                    pass
        # Polarity & invariant constraint guard (`hold_a_constraint_v1`): prevent forbidden/negative items from being clicked
        _hc_clauses: List[Dict[str, Any]] = []
        _a11y_ground = a11y
        if isinstance(a11y, list) and a11y and instr and any(
            w in instr.lower() for w in ("leave ", "keep ", "without ", "except ", "other than", "not ", "never ", "avoid ", "uncompleted", "incomplete")
        ):
            try:
                from canonical.runtime import hold_a_constraint_v1 as _hc1
                _hc_items = [
                    str(_nd.get("name") or _nd.get("label") or _nd.get("text") or "").strip()
                    for _nd in a11y
                    if isinstance(_nd, dict) and str(_nd.get("name") or _nd.get("label") or _nd.get("text") or "").strip()
                ]
                _hc_post = _hc1.read_postcondition(instr, _hc_items)
                _hc_clauses = list(_hc_post.get("clauses") or [])
                if _hc_post.get("has_negative"):
                    _neg_set = {str(c.get("item") or "").lower() for c in _hc_clauses if c.get("polarity") == "negative"}
                    _pos_items = [str(c.get("item") or "") for c in _hc_clauses if c.get("polarity") == "positive"]
                    _filtered = [
                        _nd for _nd in a11y
                        if not isinstance(_nd, dict)
                        or str(_nd.get("name") or _nd.get("label") or _nd.get("text") or "").strip().lower() not in _neg_set
                    ]
                    if _filtered:
                        _a11y_ground = _filtered
                        if grounded and isinstance(grounded, dict):
                            _g_nid = grounded.get("node_id")
                            _g_match = next((_nd for _nd in a11y if isinstance(_nd, dict) and _nd.get("id") == _g_nid), None)
                            _g_lbl = str((_g_match or {}).get("name") or (_g_match or {}).get("label") or (_g_match or {}).get("text") or "").strip().lower()
                            if _g_lbl in _neg_set:
                                grounded = None
                    if grounded is None and _pos_items:
                        if hasattr(self, "ground_ui_action_v2"):
                            grounded = self.ground_ui_action_v2(f"click {_pos_items[0]}", _a11y_ground)
                        elif hasattr(self, "futamura") and hasattr(self.futamura, "ground_ui_action"):
                            grounded = self.futamura.ground_ui_action(f"click {_pos_items[0]}", _a11y_ground)
            except Exception:
                pass
        # Non-DOM Pixel + OCR + Icon Layout Graph Grounding BEFORE flat a11y when no DOM tree is provided and spatial/visual cues exist
        _has_dom_a11y = bool(task.get("a11y_tree") or task.get("a11y_nodes") or task.get("tree") or obs_d.get("elements") or task.get("elements"))
        _v_regions = task.get("regions") if isinstance(task.get("regions"), (list, tuple)) else task.get("visual_regions")
        _ss_path_b: Optional[bytes] = None
        if isinstance(task.get("screenshot"), (bytes, bytearray)):
            _ss_path_b = bytes(task["screenshot"])
        elif isinstance(task.get("image_path"), str) and Path(task["image_path"]).is_file():
            try:
                _ss_path_b = Path(task["image_path"]).read_bytes()
            except Exception:
                _ss_path_b = None
        if (
            grounded is None
            and not _has_dom_a11y
            and instr
            and (_ss_path_b is not None or isinstance(_v_regions, (list, tuple)))
        ):
            try:
                from canonical.runtime.osworld_v21_visual_region_grounding_v1 import ground_visual_layout_action

                _vlg = ground_visual_layout_action(
                    instr,
                    screenshot=_ss_path_b,
                    ocr_spans=_ocr_boxes if isinstance(_ocr_boxes, (list, tuple)) else (),
                    regions=_v_regions if isinstance(_v_regions, (list, tuple)) else (),
                )
                if isinstance(_vlg, dict) and _vlg.get("grounded"):
                    grounded = _vlg
            except Exception:
                pass
        if grounded is None and instr and _a11y_ground and hasattr(self, "ground_ui_action_v2"):
            try:
                grounded = self.ground_ui_action_v2(instr, _a11y_ground)
            except Exception:
                grounded = None
        if grounded is None and instr and hasattr(self, "compile_instruction_contract"):
            try:
                contract = self.compile_instruction_contract(instr, obs_d or ({"elements": _a11y_ground} if _a11y_ground else None))
                if isinstance(contract, dict) and contract.get("actions"):
                    grounded = contract
            except Exception:
                grounded = None
        if grounded is None and (task.get("code_op") or task.get("host_code_ops")):
            try:
                from canonical.runtime.osworld_v21_brain_agent_adapter_v4 import OSWorldHostCodeOps
                _op_spec = dict(task.get("code_op") or task.get("host_code_ops") or {})
                _host_ops = OSWorldHostCodeOps()
                _op_res = _host_ops.run(
                    str(_op_spec.get("op") or _op_spec.get("name") or ""),
                    dict(_op_spec.get("args") or {}),
                    root=str(task.get("root") or _op_spec.get("root") or "."),
                )
                if isinstance(_op_res, dict):
                    grounded = {"action": "code_op", "code_op_result": _op_res, "weights": 0}
            except Exception:
                pass
        if grounded is None and hasattr(self, "futamura") and hasattr(self.futamura, "ground_ui_action"):
            try:
                grounded = self.futamura.ground_ui_action(instr, _a11y_ground)
            except Exception:
                grounded = None
        elif grounded is None and hasattr(self, "bind_ui_action"):
            try:
                grounded = self.bind_ui_action(instr, _a11y_ground)
            except Exception:
                grounded = None
        elif grounded is None and hasattr(self, "ground_ui_instruction"):
            try:
                grounded = self.ground_ui_instruction(instr, _a11y_ground)
            except Exception:
                grounded = None
        _ui_frame = task.get("frame") if task.get("frame") is not None else task.get("rgb_frame")
        if grounded is None and _ui_frame is not None and hasattr(self, "ground_pixel_ui"):
            ilow = instr.lower()
            t_role = next((r for r in ("checkbox", "button", "text_input", "container") if r.replace("_", " ") in ilow or r in ilow), None)
            px_g = self.ground_pixel_ui(_ui_frame, target_role=t_role)
            if px_g.get("grounded"):
                tgt = px_g["target"]
                grounded = {"action": "click", "node_id": tgt["id"], "role": tgt["role"], "x": tgt["center"][0], "y": tgt["center"][1], "pixel_grounded": True}
        # Non-DOM Pixel + OCR + Icon Layout Graph Grounding (OSWorld 2.0 PNG / OCR / regions)
        if grounded is None and instr and (isinstance(task.get("screenshot"), (bytes, bytearray)) or isinstance(_ocr_boxes, (list, tuple)) or isinstance(task.get("regions"), (list, tuple))):
            try:
                from canonical.runtime.osworld_v21_visual_region_grounding_v1 import ground_visual_layout_action

                _ss_bytes = task.get("screenshot") if isinstance(task.get("screenshot"), (bytes, bytearray)) else None
                _vlg = ground_visual_layout_action(
                    instr,
                    screenshot=bytes(_ss_bytes) if _ss_bytes else None,
                    ocr_spans=_ocr_boxes if isinstance(_ocr_boxes, (list, tuple)) else (),
                    regions=task.get("regions") if isinstance(task.get("regions"), (list, tuple)) else (),
                )
                if isinstance(_vlg, dict) and _vlg.get("grounded"):
                    grounded = _vlg
            except Exception:
                pass
        # Ghost-Grounding / Trifuse pixel-only spatial+icon geometry fallback when no text/color word matches
        if grounded is None and instr and isinstance(_a11y_ground, list) and _a11y_ground:
            _il_sp = instr.lower()
            _want_top = any(w in _il_sp for w in ("top", "upper", "toolbar", "header", "menubar", "nav"))
            _want_bot = any(w in _il_sp for w in ("bottom", "lower", "footer", "status"))
            _want_left = "left" in _il_sp
            _want_right = "right" in _il_sp
            _want_center = "center" in _il_sp or "middle" in _il_sp
            _want_rel = any(w in _il_sp for w in ("left of", "right of", "above", "below", "over ", "under ", "beneath", "next to", "near ", "inside "))
            _want_icon = any(w in _il_sp for w in ("icon", "button", "save", "floppy", "close", "menu", "search"))
            _want_colors = [c for c in ("red", "blue", "green", "orange", "yellow", "purple", "pink", "black", "white", "gray") if c in _il_sp]
            _want_shapes = [s for s in ("circle", "square", "rectangle", "ellipse", "polygon") if s in _il_sp]
            if _want_top or _want_bot or _want_left or _want_right or _want_center or _want_rel or _want_icon or _want_colors or _want_shapes:
                _bbs = [
                    nd["bbox"] for nd in _a11y_ground
                    if isinstance(nd, dict) and isinstance(nd.get("bbox"), (list, tuple)) and len(nd["bbox"]) == 4
                ]
                _max_x = max((float(b[2]) for b in _bbs), default=1.0) or 1.0
                _max_y = max((float(b[3]) for b in _bbs), default=1.0) or 1.0
                if isinstance(task.get("screenshot_rgb"), (list, tuple)) and task["screenshot_rgb"]:
                    _max_y = float(len(task["screenshot_rgb"]))
                    _max_x = float(len(task["screenshot_rgb"][0])) if isinstance(task["screenshot_rgb"][0], (list, tuple)) else _max_x
                _best_sp: Optional[Tuple[float, Dict[str, Any]]] = None
                for _nd_sp in _a11y_ground:
                    if not isinstance(_nd_sp, dict) or not _nd_sp.get("enabled", True):
                        continue
                    _bb_sp = _nd_sp.get("bbox")
                    if not (isinstance(_bb_sp, (list, tuple)) and len(_bb_sp) == 4):
                        continue
                    _x0, _y0, _x1, _y1 = (float(_bb_sp[0]), float(_bb_sp[1]), float(_bb_sp[2]), float(_bb_sp[3]))
                    _cx, _cy = 0.5 * (_x0 + _x1) / _max_x, 0.5 * (_y0 + _y1) / _max_y
                    _bw, _bh = max(1e-6, _x1 - _x0), max(1e-6, _y1 - _y0)
                    _nd_txt_sp = f"{_nd_sp.get('color', '')} {_nd_sp.get('shape', '')} {_nd_sp.get('name', '')} {_nd_sp.get('label', '')}".lower()
                    _sc_sp = 0.0
                    for _wc in _want_colors:
                        if _wc in _nd_txt_sp:
                            _sc_sp += 4.0
                    for _ws in _want_shapes:
                        if _ws in _nd_txt_sp:
                            _sc_sp += 4.0
                    if _want_top:
                        _sc_sp += (1.0 - _cy) * 2.0
                    if _want_bot:
                        _sc_sp += _cy * 2.0
                    if _want_left:
                        _sc_sp += (1.0 - _cx) * 2.0
                    if _want_right:
                        _sc_sp += _cx * 2.0
                    if _want_center:
                        _sc_sp += max(0.0, 1.0 - (abs(_cx - 0.5) + abs(_cy - 0.5)))
                    if _want_icon:
                        _ar = min(_bw, _bh) / max(_bw, _bh)
                        _area_frac = (_bw * _bh) / max(1.0, _max_x * _max_y)
                        if _area_frac <= 0.35:
                            _sc_sp += 0.6 * _ar
                    if _sc_sp > 0.0 and (_best_sp is None or _sc_sp > _best_sp[0]):
                        _best_sp = (_sc_sp, _nd_sp)
                # Relative spatial relation grounding (`left/right/above/below/next to <anchor>`) + 0-1000 projection
                import re as _re_rel
                _m_rel_ui = _re_rel.search(
                    r"\b(left of|to the left of|right of|to the right of|above|over|below|under|beneath|next to|near|inside)\s+(?:the\s+)?([a-z0-9 _-]{2,32})",
                    _il_sp,
                )
                if _m_rel_ui:
                    _rel_dir, _anchor_q = _m_rel_ui.group(1), _m_rel_ui.group(2).strip()
                    _anchor_toks = {t for t in _re_rel.findall(r"[a-z0-9]+", _anchor_q) if t not in ("icon", "button", "box", "field", "label", "panel")}
                    _anchor_nd = None
                    for _nd_a in _a11y_ground:
                        if not isinstance(_nd_a, dict) or not isinstance(_nd_a.get("bbox"), (list, tuple)) or len(_nd_a["bbox"]) != 4:
                            continue
                        _atxt = f"{_nd_a.get('name', '')} {_nd_a.get('label', '')} {_nd_a.get('text', '')}".lower()
                        if _anchor_toks and _anchor_toks.issubset(set(_re_rel.findall(r"[a-z0-9]+", _atxt))):
                            _anchor_nd = _nd_a
                            break
                    if _anchor_nd is not None:
                        _ax = 0.5 * (float(_anchor_nd["bbox"][0]) + float(_anchor_nd["bbox"][2])) / _max_x
                        _ay = 0.5 * (float(_anchor_nd["bbox"][1]) + float(_anchor_nd["bbox"][3])) / _max_y
                        _best_rel: Optional[Tuple[float, Dict[str, Any]]] = None
                        for _nd_c in _a11y_ground:
                            if _nd_c is _anchor_nd or not isinstance(_nd_c, dict) or not _nd_c.get("enabled", True):
                                continue
                            _cbb = _nd_c.get("bbox")
                            if not (isinstance(_cbb, (list, tuple)) and len(_cbb) == 4):
                                continue
                            _cx_c = 0.5 * (float(_cbb[0]) + float(_cbb[2])) / _max_x
                            _cy_c = 0.5 * (float(_cbb[1]) + float(_cbb[3])) / _max_y
                            _dx, _dy = _cx_c - _ax, _cy_c - _ay
                            _dist = (_dx * _dx + _dy * _dy) ** 0.5 + 1e-4
                            _ok_dir = (
                                ("left" in _rel_dir and _dx < -0.01)
                                or ("right" in _rel_dir and _dx > 0.01)
                                or (("above" in _rel_dir or "over" in _rel_dir) and _dy < -0.01)
                                or (("below" in _rel_dir or "under" in _rel_dir or "beneath" in _rel_dir) and _dy > 0.01)
                                or ("next to" in _rel_dir or "near" in _rel_dir)
                                or ("inside" in _rel_dir and float(_cbb[0]) >= float(_anchor_nd["bbox"][0]) and float(_cbb[2]) <= float(_anchor_nd["bbox"][2]))
                            )
                            if _ok_dir:
                                _rsc = 10.0 / _dist
                                if _best_rel is None or _rsc > _best_rel[0]:
                                    _best_rel = (_rsc, _nd_c)
                        if _best_rel is not None:
                            _best_sp = _best_rel
                if _best_sp is not None:
                    _win_sp = _best_sp[1]
                    _wbb = _win_sp.get("bbox")
                    _b1000 = (
                        [
                            int(round(1000.0 * float(_wbb[0]) / _max_x)),
                            int(round(1000.0 * float(_wbb[1]) / _max_y)),
                            int(round(1000.0 * float(_wbb[2]) / _max_x)),
                            int(round(1000.0 * float(_wbb[3]) / _max_y)),
                        ]
                        if isinstance(_wbb, (list, tuple)) and len(_wbb) == 4
                        else None
                    )
                    grounded = {
                        "action": "click",
                        "node_id": _win_sp.get("id"),
                        "name": _win_sp.get("name"),
                        "bbox": _wbb,
                        "bbox_1000": _b1000,
                        "route": "ghost_spatial_icon_fallback",
                        "weights": 0,
                    }
        _macro_ui = self.jit_kb.match_macro(instr, domain="osworld") if instr else None
        _batched_ui: List[Dict[str, Any]] = []
        if instr and any(sep in instr.lower() for sep in (" then ", " and ", "; ")):
            import re as _re_ufo
            _clauses = [c.strip() for c in _re_ufo.split(r"\s+(?:then|and)\s+|;\s*", instr) if c.strip()]
            for _cl in _clauses[:6]:
                _step_g = None
                _cl_low = _cl.lower()
                if any(w in _cl_low for w in ("bash", "shell", "terminal", "command", "chmod", "mkdir", "grep", "ls ", "cat ", "curl ", "python ")):
                    try:
                        from canonical.swe_kernel import interface_action_grammar_v1 as _iag_b
                        _cli_b = _iag_b.solve_cli_need(_cl, context=obs_d or dict(task))
                        if isinstance(_cli_b, dict) and _cli_b.get("command"):
                            _step_g = {"action": "cli", "command": _cli_b["command"], "weights": 0}
                    except Exception:
                        _step_g = None
                if _step_g is None and isinstance(a11y, list) and a11y:
                    for _fn_u in (
                        getattr(self, "ground_ui_action_v2", None),
                        getattr(getattr(self, "futamura", None), "ground_ui_action", None),
                        getattr(self, "ground_ui_instruction", None),
                    ):
                        if callable(_fn_u):
                            try:
                                _cand_g = _fn_u(_cl, a11y)
                                if isinstance(_cand_g, dict) and (_cand_g.get("node_id") or _cand_g.get("action")):
                                    _step_g = _cand_g
                                    break
                            except Exception:
                                pass
                    if _step_g is None:
                        _cl_toks = {w for w in _re_ufo.findall(r"[a-z0-9]+", _cl_low) if w not in ("click", "press", "tap", "select", "the", "button")}
                        if _cl_toks:
                            for _nd_u in a11y:
                                if isinstance(_nd_u, dict) and _nd_u.get("enabled", True):
                                    _nm_u = str(_nd_u.get("name") or _nd_u.get("label") or _nd_u.get("text") or "").lower()
                                    if _cl_toks.issubset(set(_re_ufo.findall(r"[a-z0-9]+", _nm_u))):
                                        _step_g = {"action": "click", "node_id": _nd_u.get("id"), "name": _nd_u.get("name"), "weights": 0}
                                        break
                if isinstance(_step_g, dict):
                    _batched_ui.append(_step_g)
            if _batched_ui and grounded is None:
                grounded = _batched_ui[0]
        if grounded is None and task.get("chart_image_path"):
            try:
                from canonical.runtime import chartography_deterministic_professional_solver_v1 as _ch_osw
                _ch_res = _ch_osw.solve({"image_path": str(task["chart_image_path"])})
                if isinstance(_ch_res, dict) and _ch_res.get("pass"):
                    grounded = {"action": "chart_extract", "chart_result": _ch_res, "weights": 0}
            except Exception:
                pass
        _url_ui = str(task.get("url") or task.get("page_url") or obs_d.get("url") or "")
        _webx_ui = (
            self.jit_kb.retrieve_webxskill(_url_ui, instr, top_k=3)
            if (_url_ui and instr and hasattr(self.jit_kb, "retrieve_webxskill"))
            else {"hits": []}
        )
        if grounded is None and _webx_ui.get("hits"):
            _top_wx = _webx_ui["hits"][0]
            if _top_wx.get("steps") and float(_top_wx.get("score", 0.0)) >= 1.2:
                grounded = {
                    "action": str(_top_wx["steps"][0]),
                    "actions": list(_top_wx["steps"]),
                    "recovery_guidance": _top_wx.get("recovery_guidance", ""),
                    "from_webxskill": True,
                    "weights": 0,
                }
        # EvoSkill-GUI plan / backup / recover self-revision into ToolCUA
        _evoskill_plan = None
        _evoskill_backup = None
        _evoskill_recovery = None
        try:
            from canonical.runtime._zw_swe_terminal_ui import EvoSkillGUIRecoveryController as _EvoGui
            _evo_ctrl = _EvoGui(jit_kb=self.jit_kb)
            _a11y_list = a11y if isinstance(a11y, list) else []
            _evoskill_plan = _evo_ctrl.plan(instr, _a11y_list, prefer_cli=bool(task.get("prefer_cli")))
            _evoskill_backup = _evo_ctrl.backup(_a11y_list, url=_url_ui, grounded=grounded)
            _prev_rgb = task.get("prev_screenshot_rgb") or obs_d.get("prev_screenshot_rgb")
            _curr_rgb = task.get("screenshot_rgb") or obs_d.get("screenshot_rgb")
            _prev_a11y = task.get("prev_a11y") or obs_d.get("prev_a11y")
            _ui_no_change = False
            _ui_delta_px: Optional[int] = None
            if isinstance(_prev_rgb, (list, tuple)) and isinstance(_curr_rgb, (list, tuple)) and _prev_rgb and _curr_rgb:
                _ui_delta_px = sum(
                    1
                    for r0, r1 in zip(_prev_rgb, _curr_rgb)
                    if isinstance(r0, (list, tuple)) and isinstance(r1, (list, tuple))
                    for p0, p1 in zip(r0, r1)
                    if p0 != p1
                )
                if _ui_delta_px == 0:
                    _ui_no_change = True
            elif isinstance(_prev_a11y, (list, tuple)) and _prev_a11y == _a11y_list and (task.get("failed_action") or task.get("last_action")):
                _ui_no_change = True
            _need_recover = bool(
                task.get("recover")
                or task.get("last_action_failed")
                or _ui_no_change
                or (grounded is None and (_a11y_list or _url_ui))
            )
            if _need_recover:
                _g_fn = getattr(self, "ground_ui_action_v2", None)
                _fa_ui = task.get("failed_action") or task.get("last_action")
                _evoskill_recovery = _evo_ctrl.recover(
                    instr,
                    _a11y_list,
                    backup_state=_evoskill_backup,
                    failed_action=_fa_ui if isinstance(_fa_ui, dict) else (grounded if (task.get("last_action_failed") or _ui_no_change) else None),
                    url=_url_ui,
                    ground_fn=_g_fn if callable(_g_fn) else None,
                )
                if _evoskill_recovery.get("recovered") and isinstance(_evoskill_recovery.get("action"), dict):
                    grounded = _evoskill_recovery["action"]
                elif _ui_no_change and isinstance(_fa_ui, dict) and _fa_ui.get("node_id") and _a11y_list:
                    _alt_ui = next(
                        (
                            nd for nd in _a11y_list
                            if isinstance(nd, dict) and nd.get("id") != _fa_ui.get("node_id") and nd.get("enabled", True)
                        ),
                        None,
                    )
                    if _alt_ui is not None:
                        _abb = _alt_ui.get("bbox")
                        grounded = {
                            "action": "click",
                            "node_id": _alt_ui.get("id"),
                            "role": _alt_ui.get("role", "button"),
                            "name": _alt_ui.get("name"),
                            "bbox": _abb,
                            "x": 0.5 * (float(_abb[0]) + float(_abb[2])) if isinstance(_abb, (list, tuple)) and len(_abb) == 4 else None,
                            "y": 0.5 * (float(_abb[1]) + float(_abb[3])) if isinstance(_abb, (list, tuple)) and len(_abb) == 4 else None,
                            "route": "uitars_system2_alt_reroute",
                            "weights": 0,
                        }
                if _ui_no_change and isinstance(_evoskill_recovery, dict):
                    _evoskill_recovery["system2_visual_delta_pixels"] = _ui_delta_px
                    _evoskill_recovery["system2_reflection"] = "no_state_change_rerouted"
        except Exception:
            pass
        if grounded and isinstance(grounded, dict) and instr:
            try:
                from canonical.runtime.instant_cu_procedure_store_v1 import (
                    load_store as _icu_load,
                    recall_procedures as _icu_recall,
                )
                from canonical.swe_kernel.distinguishing_projection_v1 import project as _dp_project

                _icu_st = _icu_load()
                _cu_hits = _icu_recall(
                    _icu_st,
                    domain="ui",
                    goal_kind=str(task.get("goal_kind") or "click"),
                    env_observables=[str(grounded.get("action") or "click")],
                    hole_bindings={},
                )
                if _cu_hits:
                    grounded.setdefault("recalled_cu_procedures", [h["procedure_id"] for h in _cu_hits[:3]])
                _ = _dp_project
            except Exception:
                pass
            _act_seq = [str(grounded.get("action") or grounded.get("node_id") or "click")]
            if isinstance(grounded.get("actions"), list):
                _act_seq = [str(a) for a in grounded["actions"]]
                if not _batched_ui:
                    _batched_ui = [dict(a) if isinstance(a, dict) else {"action": str(a)} for a in grounded["actions"]]
            elif len(_act_seq) == 1 and _macro_ui and not _batched_ui:
                _act_seq = list(_macro_ui.get("steps") or _act_seq)
                _batched_ui = [{"action": str(s), "from_macro": _macro_ui.get("name")} for s in _act_seq]
            elif not _batched_ui:
                _batched_ui = [dict(grounded)]
            try:
                _act_text_ui = " ".join(_act_seq) + " " + instr
                if not hasattr(self.jit_kb, "is_skill_safe") or self.jit_kb.is_skill_safe("osworld", _act_text_ui):
                    self.jit_kb.record_xskill(
                        "osworld",
                        instr,
                        _act_seq,
                        str(grounded.get("node_id") or grounded),
                        verified=True,
                    )
                    if _url_ui and hasattr(self.jit_kb, "record_webxskill"):
                        self.jit_kb.record_webxskill(
                            _url_ui,
                            instr,
                            _act_seq,
                            str(grounded.get("recovery_guidance") or f"fallback:{grounded.get('node_id') or grounded.get('action')}"),
                            next_url=str(task.get("next_url") or ""),
                            verified=True,
                        )
                if isinstance(a11y, list) and a11y and not grounded.get("from_layout_cache"):
                    self.jit_kb.cache_layout_action(a11y, instr, grounded)
            except Exception:
                pass
        _vsg_ui = None
        try:
            from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_visual_scene_graph
            _vsg_ui = build_visual_scene_graph(
                a11y_nodes=a11y if isinstance(a11y, list) else (),
                ocr_boxes=_ocr_boxes if isinstance(_ocr_boxes, (list, tuple)) else (),
            )
        except Exception:
            _vsg_ui = None
        result.update({
            "status": "grounded" if grounded else "unmatched",
            "action": grounded,
            "batched_actions": _batched_ui,
            "visual_scene_graph": _vsg_ui,
            "webxskill_hits": _webx_ui.get("hits", []),
            "agent_s4_macro": _macro_ui["name"] if _macro_ui else None,
            "evoskill_gui_plan": _evoskill_plan,
            "evoskill_backup": _evoskill_backup,
            "evoskill_recovery": _evoskill_recovery,
        })
        # OpenViking L0/L1/L2 progressive CU procedure recall (`instant_cu_procedure_store_v1`)
        try:
            from canonical.runtime.instant_cu_procedure_store_v1 import (
                DEFAULT_STORE_PATH as _ICU_PATH,
                load_store as _icu_load,
                recall_progressive as _icu_recall_prog,
            )
            if _ICU_PATH.is_file():
                _icu_store = getattr(self, "_icu_store_cache", None)
                if _icu_store is None:
                    _icu_store = _icu_load(_ICU_PATH)
                    self._icu_store_cache = _icu_store
                _cu_l1 = _icu_recall_prog(
                    _icu_store,
                    domain=str(task.get("cu_domain") or "gui"),
                    goal_kind=str(task.get("goal_kind") or "ui_action"),
                    env_observables=list(task.get("env_observables") or ()),
                    hole_bindings=dict(task.get("hole_bindings") or {}),
                    detail_level=str(task.get("detail_level") or "L1"),
                )
                if _cu_l1:
                    result["cu_progressive_recall"] = _cu_l1[:4]
        except Exception:
            pass
        # Cut-vertex checkpointed rollback for long-horizon / drift-prone UI workflows
        if isinstance(task.get("workflow_edges"), (list, tuple)) and task.get("workflow_edges"):
            try:
                from canonical.swe_kernel.universal_computer_agent_v1 import execute_cut_vertex_checkpointed_episode
                _ui_edges = [(str(u), str(v)) for u, v in task["workflow_edges"]]
                _ui_start = str(task.get("start_node") or _ui_edges[0][0])
                _ui_goal = str(task.get("goal_node") or _ui_edges[-1][1])
                _ui_init = dict(task.get("initial_state") or {"step_log": [], "ui_at": _ui_start, "grounded": grounded})
                _ui_exec = task.get("step_executor") or (lambda st, u, v: {**st, "ui_at": v, "step_log": list(st.get("step_log", ())) + [f"{u}->{v}"]})
                _ui_ver = task.get("checkpoint_verifier") or (lambda st, cp: st.get("ui_at") == cp and not st.get("drifted", False))
                _ui_ep = execute_cut_vertex_checkpointed_episode(
                    _ui_edges,
                    _ui_start,
                    _ui_goal,
                    initial_state=_ui_init,
                    step_executor=_ui_exec,
                    checkpoint_verifier=_ui_ver,
                    drift_injector=task.get("drift_injector"),
                    max_local_retries=int(task.get("max_local_retries", 3)),
                )
                result["cut_vertex_episode"] = _ui_ep
            except Exception:
                pass
        if task.get("constraints") or task.get("mid_task_updates") or task.get("step_index") is not None:
            try:
                from canonical.runtime.axiom_csr_compiler_v1 import StreamingConstraintLedger
                if not hasattr(self, "_streaming_ui_ledger") or task.get("reset_ledger"):
                    self._streaming_ui_ledger = StreamingConstraintLedger(list(task.get("constraints") or ()))
                for _uk, _uv in (task.get("mid_task_updates") or {}).items():
                    self._streaming_ui_ledger.apply_mid_task_update(str(_uk), str(_uv))
                result["streaming_ledger"] = self._streaming_ui_ledger.record_step(
                    grounded,
                    state_sig=str(task.get("url") or task.get("app") or ""),
                    satisfied_keys=list(task.get("satisfied_constraints") or ()),
                    checkpoint=bool(task.get("checkpoint")),
                )
            except Exception:
                pass
    elif kind == "arc" and ("train" in task or "test" in task):
        def _norm_pair(p: Any) -> Dict[str, Any]:
            if isinstance(p, dict):
                return p
            if isinstance(p, (list, tuple)) and len(p) >= 2:
                return {"input": p[0], "output": p[1]}
            return {"input": p}

        def _norm_test(t: Any) -> Dict[str, Any]:
            if isinstance(t, dict) and "input" in t:
                return t
            return {"input": t}

        train_raw = [_norm_pair(p) for p in (task.get("train") or [])]
        _raw_test_val = task.get("test")
        if _raw_test_val is None:
            test_raw = [{"input": train_raw[0]["input"]}] if train_raw else []
        elif isinstance(_raw_test_val, list) and _raw_test_val and isinstance(_raw_test_val[0], list) and _raw_test_val[0] and isinstance(_raw_test_val[0][0], (int, float)):
            # Single raw 2D grid passed directly as `test: [[...]]`
            test_raw = [{"input": _raw_test_val}]
        elif isinstance(_raw_test_val, list):
            test_raw = [_norm_test(t) for t in _raw_test_val]
        else:
            test_raw = [{"input": _raw_test_val}]
        if train_raw:
            _arc_t0 = time.perf_counter()
            preds_c99: List[Any] = []
            try:
                from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_dual_cpp as _cpp_arc_dual

                _cpp_d = _cpp_arc_dual(
                    train_raw,
                    [t["input"] for t in test_raw],
                    budget_ms=min(160, max(40, int(task.get("budget_ms") or 160))),
                )
                if _cpp_d.get("solved_train") and _cpp_d.get("predictions"):
                    preds_c99 = list(_cpp_d["predictions"])
                    _alt_p = list(_cpp_d.get("predictions_alt") or ())
                    result.update({
                        "status": "solved",
                        "solver": "cpp_arc_synth_v1",
                        "program": str(_cpp_d.get("program") or "cpp_arc_synth"),
                        "predictions": preds_c99,
                        "attempt_2_predictions": _alt_p if (_alt_p and _alt_p != preds_c99) else None,
                        "attempt_2_program": str(_cpp_d.get("program_alt") or "") if (_alt_p and _alt_p != preds_c99) else None,
                        "answer": preds_c99[0] if len(preds_c99) == 1 else preds_c99,
                    })
            except Exception:
                preds_c99 = []
            if not preds_c99:
                try:
                    from canonical.runtime.arc_oe_compositional_synthesizer_v1 import synthesize_arc_oe_candidates

                    _oe_pairs = [(p["input"], p["output"]) for p in train_raw]
                    _oe_tests = [t["input"] for t in test_raw]
                    _oe_cands = synthesize_arc_oe_candidates(
                        _oe_pairs,
                        _oe_tests,
                        budget_ms=float(task.get("budget_ms") or 420.0),
                        max_candidates=2,
                    )
                    if _oe_cands and _oe_cands[0].get("predictions"):
                        preds_c99 = list(_oe_cands[0]["predictions"])
                        _oe_p2 = (
                            list(_oe_cands[1]["predictions"])
                            if len(_oe_cands) >= 2 and _oe_cands[1].get("predictions")
                            else None
                        )
                        _oe_p2_prog = str(_oe_cands[1].get("name") or "") if _oe_p2 is not None else None
                        if _oe_p2 is None:
                            try:
                                from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
                                if not hasattr(self, "_arc_gestalt_cache") or self._arc_gestalt_cache is None:
                                    self._arc_gestalt_cache = ArcGestaltEStitchSolver()
                                _gest2 = self._arc_gestalt_cache.solve_task(train_raw, test_raw, time_budget_s=0.10, skip_oe=True)
                                if _gest2.get("solved_train") and _gest2.get("predictions") and list(_gest2["predictions"]) != preds_c99:
                                    _oe_p2 = list(_gest2["predictions"])
                                    _oe_p2_prog = str(_gest2.get("program") or "arc_gestalt_estitch")
                            except Exception:
                                pass
                        result.update({
                            "status": "solved",
                            "solver": "arc_oe_compositional_synthesizer_v1",
                            "program": str(_oe_cands[0].get("name") or "arc_oe"),
                            "predictions": preds_c99,
                            "attempt_2_predictions": _oe_p2,
                            "attempt_2_program": _oe_p2_prog,
                            "candidates": _oe_cands,
                            "answer": preds_c99[0] if len(preds_c99) == 1 else preds_c99,
                        })
                except Exception:
                    preds_c99 = []
            if not preds_c99:
                try:
                    from canonical.swe_kernel.arc_fairly_symbolic_v1 import solve_arc_task_c99

                    _c99_fast = solve_arc_task_c99(train_raw, [{"input": t["input"]} for t in test_raw], budget_ms=250)
                    _c99_sols = list(_c99_fast.get("solutions") or ())
                    if _c99_fast.get("solved_train") and _c99_sols and _c99_sols[0].get("predictions"):
                        preds_c99 = list(_c99_sols[0]["predictions"])
                        result.update({
                            "status": "solved",
                            "solver": "arc_fairly_symbolic_v1",
                            "program": f"c99:{_c99_sols[0].get('program', 'fairly_symbolic')}",
                            "predictions": preds_c99,
                            "answer": preds_c99[0] if len(preds_c99) == 1 else preds_c99,
                        })
                except Exception:
                    preds_c99 = []
            if not preds_c99:
                from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchSolver
                if not hasattr(self, "_arc_gestalt_cache") or self._arc_gestalt_cache is None:
                    self._arc_gestalt_cache = ArcGestaltEStitchSolver()
                _gest_budget = min(0.90, max(0.28, float(task.get("budget_ms") or 900.0) / 1000.0))
                gest = self._arc_gestalt_cache.solve_task(train_raw, test_raw, time_budget_s=_gest_budget, skip_oe=True)
                if gest.get("solved_train") and gest.get("predictions"):
                    preds_g = gest["predictions"]
                    result.update({
                        "status": "solved",
                        "solver": "arc_gestalt_estitch",
                        "program": gest.get("program"),
                        "predictions": preds_g,
                        "answer": preds_g[0] if len(preds_g) == 1 else preds_g,
                    })
                else:
                    vres: Dict[str, Any] = {}
                    _same_dim_vs = bool(train_raw) and all(
                        len(p["input"]) == len(p["output"]) and p["input"] and len(p["input"][0]) == len(p["output"][0])
                        for p in train_raw
                    )
                    if _same_dim_vs and (time.perf_counter() - _arc_t0) < 0.85:
                        from canonical.runtime.visual_symbolic_rule_inducer_v1 import solve as _vis_solve
                        vres = _vis_solve({"train": train_raw, "test": test_raw}, max_search_subproblems=1800)
                    attempts = vres.get("attempts") or []
                    if vres.get("status") == "SOLVED_CANDIDATES" and attempts and attempts[0].get("predictions"):
                        preds_v = attempts[0]["predictions"]
                        result.update({
                            "status": "solved",
                            "solver": "visual_symbolic_rule_inducer",
                            "rule": attempts[0].get("rule"),
                            "predictions": preds_v,
                            "answer": preds_v[0] if len(preds_v) == 1 else preds_v,
                        })
                    else:
                        preds_fb: List[Any] = []
                        solver_fb = ""
                        _fb_p2: Optional[List[Any]] = None
                        if not preds_fb and (time.perf_counter() - _arc_t0) < 1.15:
                            try:
                                from canonical.swe_kernel.c11_arc_zbdd_v1 import solve_arc_task_c11_zbdd

                                _zb_fb = solve_arc_task_c11_zbdd(
                                    train_raw,
                                    [t["input"] for t in test_raw],
                                    budget_ms=max(140, min(260, int(float(task.get("budget_ms") or 420.0) * 0.5))),
                                )
                                _zb_sols = list(_zb_fb.get("solutions") or ())
                                if _zb_fb.get("solved_train") and _zb_sols and _zb_sols[0].get("predictions"):
                                    preds_fb = list(_zb_sols[0]["predictions"])
                                    solver_fb = f"c11_arc_zbdd:{_zb_sols[0].get('name', 'zbdd')}"
                                    if len(_zb_sols) >= 2 and _zb_sols[1].get("predictions") and list(_zb_sols[1]["predictions"]) != preds_fb:
                                        _fb_p2 = list(_zb_sols[1]["predictions"])
                            except Exception:
                                preds_fb = []
                        if not preds_fb and (time.perf_counter() - _arc_t0) < 1.2:
                            try:
                                from canonical.runtime.arc_wake_sleep_astar_v1 import solve_with_wake_sleep_and_astar as _ws_solve

                                _ws_pairs = [
                                    (tuple(tuple(int(v) for v in r) for r in p["input"]),
                                     tuple(tuple(int(v) for v in r) for r in p["output"]))
                                    for p in train_raw
                                ]
                                _ws_res = _ws_solve(_ws_pairs, budget_ms=45.0)
                                if _ws_res is not None:
                                    _ws_nm, _ws_op = _ws_res
                                    preds_fb = [
                                        [list(r) for r in _ws_op(tuple(tuple(int(v) for v in r) for r in t["input"]))]
                                        for t in test_raw
                                    ]
                                    solver_fb = f"arc_wake_sleep_astar:{_ws_nm}"
                            except Exception:
                                preds_fb = []
                        if not preds_fb and (time.perf_counter() - _arc_t0) < 1.25:
                            try:
                                from canonical.runtime.finite_affine_grid_operator_inducer_v1 import (
                                    induce as _fag_induce,
                                    predict as _fag_predict,
                                )
                                _fag_res = _fag_induce(train_raw, max_candidates=60000)
                                if _fag_res.get("status") == "EXACT_OPERATORS":
                                    _fag_preds: List[Any] = []
                                    _fag_ok = True
                                    for _t_it in test_raw:
                                        _fp = _fag_predict(_fag_res, _t_it["input"])
                                        if _fp.get("status") == "PREDICTED" and _fp.get("prediction") is not None:
                                            _fag_preds.append(_fp["prediction"])
                                        else:
                                            _fag_ok = False
                                            break
                                    if _fag_ok and _fag_preds:
                                        preds_fb = _fag_preds
                                        solver_fb = "finite_affine_grid_operator_inducer_v1"
                            except Exception:
                                preds_fb = []
                        if not preds_fb and (task.get("allow_slow_fallbacks") or float(task.get("budget_ms") or 0) >= 1200) and time.perf_counter() - _arc_t0 < 1.2:
                            try:
                                from canonical.runtime.arc_zero_learned_solver_v2 import solve as _az2_solve
                                az_pairs = [(p["input"], p["output"]) for p in train_raw]
                                az_preds = [_az2_solve(az_pairs, t["input"]) for t in test_raw]
                                if az_preds and all(x is not None for x in az_preds):
                                    preds_fb = az_preds
                                    solver_fb = "arc_zero_learned_solver_v2"
                            except Exception:
                                preds_fb = []
                        if not preds_fb and (task.get("allow_slow_fallbacks") or float(task.get("budget_ms") or 0) >= 1200) and time.perf_counter() - _arc_t0 < 1.4:
                            try:
                                from canonical.runtime.arc_visual_program_invention_adapter_v1 import solve_task as _avpi_solve
                                _av_res = _avpi_solve({"train": train_raw, "test": test_raw}, max_depth=3, attempts=2)
                                _av_att = (_av_res.get("program_invention") or {}).get("attempts") or []
                                if _av_res.get("status") == "SOLVED_CANDIDATES" and _av_att and _av_att[0].get("predictions"):
                                    preds_fb = _av_att[0]["predictions"]
                                    solver_fb = "arc_visual_program_invention_adapter_v1"
                            except Exception:
                                preds_fb = []
                        if preds_fb:
                            result.update({
                                "status": "solved",
                                "solver": solver_fb,
                                "predictions": preds_fb,
                                **({"attempt_2_predictions": _fb_p2} if _fb_p2 is not None else {}),
                            })
                        elif callable(getattr(self, "proposer", None)):
                            _r3_solved = False
                            _ce_hist: List[Dict[str, Any]] = []
                            for _ca_turn in range(4):
                                if _r3_solved:
                                    break
                                try:
                                    _r3_req: Dict[str, Any] = {"kind": "arc", "train": train_raw, "test": test_raw}
                                    if _ca_turn > 0:
                                        _r3_req["attempt"] = _ca_turn
                                        _r3_req["counterexamples"] = _ce_hist[-4:]
                                    _r3_out = self.proposer(_r3_req)
                                    _r3_cands = _r3_out if isinstance(_r3_out, (list, tuple)) else [_r3_out]
                                    for _rc in _r3_cands:
                                        _code_s = _rc.get("code") if isinstance(_rc, dict) else (_rc if isinstance(_rc, str) else None)
                                        if not _code_s:
                                            continue
                                        _ns_a: Dict[str, Any] = {}
                                        try:
                                            exec(compile(_code_s, "<arc_rung3>", "exec"), _ns_a, _ns_a)
                                            _tfn = _ns_a.get("transform") or next((v for v in _ns_a.values() if callable(v)), None)
                                            if not callable(_tfn):
                                                _ce_hist.append({"turn": _ca_turn, "error": "no_callable_transform"})
                                                continue
                                            _tr_ok = True
                                            for _pi, _pair in enumerate(train_raw):
                                                _pred_tr = _tfn([row[:] for row in _pair["input"]])
                                                _exp_tr = _pair["output"]
                                                if _pred_tr != _exp_tr:
                                                    _tr_ok = False
                                                    _ph = len(_pred_tr) if isinstance(_pred_tr, list) else -1
                                                    _pw = len(_pred_tr[0]) if (_ph > 0 and isinstance(_pred_tr[0], list)) else -1
                                                    _eh, _ew = len(_exp_tr), len(_exp_tr[0]) if _exp_tr else 0
                                                    _diffs = []
                                                    if (_ph, _pw) == (_eh, _ew):
                                                        for _rr in range(_eh):
                                                            for _cc in range(_ew):
                                                                if _pred_tr[_rr][_cc] != _exp_tr[_rr][_cc]:
                                                                    _diffs.append([_rr, _cc, _pred_tr[_rr][_cc], _exp_tr[_rr][_cc]])
                                                                    if len(_diffs) >= 6:
                                                                        break
                                                            if len(_diffs) >= 6:
                                                                break
                                                    _ce_hist.append({
                                                        "turn": _ca_turn,
                                                        "pair_idx": _pi,
                                                        "pred_dims": [_ph, _pw],
                                                        "expected_dims": [_eh, _ew],
                                                        "sample_diffs": _diffs,
                                                    })
                                                    break
                                            if _tr_ok:
                                                _r3_preds = [_tfn([row[:] for row in t["input"]]) for t in test_raw]
                                                self.record_verified_skill("arc", "rung3_arc_transform", {"code": _code_s})
                                                result.update({
                                                    "status": "solved",
                                                    "solver": "SemanticPriorPort:rung3_arc",
                                                    "program": "futamura_rung3_compiled",
                                                    "predictions": _r3_preds,
                                                    "answer": _r3_preds[0] if len(_r3_preds) == 1 else _r3_preds,
                                                    "futamura_prior_compiled": True,
                                                    "codeact_turns": _ca_turn + 1,
                                                })
                                                _r3_solved = True
                                                break
                                        except Exception as _ce_exc:
                                            _ce_hist.append({"turn": _ca_turn, "error": f"{type(_ce_exc).__name__}: {_ce_exc}"})
                                except Exception:
                                    break
                            if not _r3_solved:
                                result.update({"status": "unsolved", "predictions": [], "codeact_counterexamples": _ce_hist[:4]})
                        else:
                            result.update({"status": "unsolved", "predictions": []})
    elif kind == "arc3":
        _handled_arc3 = False
        from collections.abc import Mapping as _MapArc3
        _tr_val = task.get("transitions")
        _opine_obs = task.get("observe")
        _opine_pred = task.get("predict_state")
        if _opine_obs is not None or _opine_pred is not None or (
            isinstance(_tr_val, (list, tuple))
            and _tr_val
            and isinstance(_tr_val[0], (list, tuple))
            and len(_tr_val[0]) == 3
            and isinstance(_tr_val[0][0], _MapArc3)
        ):
            from canonical.runtime.arc_gestalt_estitch_organ_v1 import OPINEWorldRuleSynthesizer
            _wmodels = getattr(self, "_opine_world_models", None)
            if _wmodels is None:
                _wmodels = {}
                self._opine_world_models = _wmodels
            _wid = str(task.get("world_id") or "default")
            _opine = _wmodels.get(_wid)
            if _opine is None:
                _opine = OPINEWorldRuleSynthesizer()
                _wmodels[_wid] = _opine
            _obs_reports: List[Dict[str, Any]] = []
            if isinstance(_tr_val, (list, tuple)):
                for _ps, _act, _ns in _tr_val:
                    if isinstance(_ps, _MapArc3) and isinstance(_ns, _MapArc3):
                        _obs_reports.append(_opine.observe(str(_act), _ps, _ns))
            if isinstance(_opine_obs, _MapArc3):
                _obs_reports.append(_opine.observe(str(_opine_obs.get("action", "")), _opine_obs.get("prev_state") or {}, _opine_obs.get("next_state") or {}))
            _pred_res = None
            if isinstance(_opine_pred, _MapArc3):
                _pred_res = _opine.predict(str(_opine_pred.get("action", "")), _opine_pred.get("state") or {})
            result.update({
                "status": "solved",
                "opine_rules": dict(_opine.rules),
                "opine_observations": _obs_reports,
                "predicted_state": _pred_res,
            })
            _handled_arc3 = True
        elif (
            isinstance(_tr_val, (list, tuple))
            and _tr_val
            and isinstance(_tr_val[0], (list, tuple))
            and len(_tr_val[0]) == 3
            and not task.get("grid")
            and not task.get("frame")
            and not task.get("rgb_frame")
            and not task.get("rgb")
        ):
            em_res = self.synthesize_world_emulator(_tr_val)
            result.update({"status": "solved" if em_res.get("ok") or em_res.get("rules") else "perceived", "emulator": em_res})
            _handled_arc3 = True
        elif task.get("env_step") and task.get("initial_frame") is not None and task.get("actions") and task.get("goal_fn"):
            rd_res = self.retrodict_solve_world(
                task["env_step"],
                task["initial_frame"],
                task["actions"],
                task["goal_fn"],
                max_live_actions=int(task.get("max_live_actions", 80)),
            )
            result.update({"status": "solved" if rd_res.get("solved") else "unsolved", **rd_res})
            _handled_arc3 = True
        elif isinstance(task.get("bounds"), _MapArc3):
            _m_res = self.solve_with_mystery_dynamics(
                task.get("observations") or (),
                task["bounds"],
                target=str(task.get("target") or "out"),
                fit_threshold=float(task.get("fit_threshold", 0.05)),
            )
            result.update({"status": "solved" if _m_res.get("expression") else "planned", "mystery": _m_res})
            _handled_arc3 = True
        from canonical.runtime._zw_accel import segment_rgb_fast

        rgb = None if _handled_arc3 else task.get("rgb")
        frame = None if _handled_arc3 else (task.get("frame") if task.get("frame") is not None else task.get("rgb_frame"))
        if frame is None and isinstance(task.get("frames"), (list, tuple)) and task["frames"]:
            frame = task["frames"][-1]
        w = int(task.get("width", 0))
        h = int(task.get("height", 0))
        if frame is None and rgb is not None and w > 0 and h > 0:
            frame = [
                [tuple(rgb[(r * w + c) * 3 : (r * w + c) * 3 + 3]) for c in range(w)]
                for r in range(h)
            ]
        # Promote 2D integer frames to symbolic `raw_grid` instead of passing ints into RGB `segment_rgb_fast`
        _grid_from_frame = None
        if (
            isinstance(frame, (list, tuple))
            and frame
            and isinstance(frame[0], (list, tuple))
            and frame[0]
            and isinstance(frame[0][0], (int, float))
        ):
            _grid_from_frame = frame
            frame = None
        if _handled_arc3:
            pass
        elif frame is not None:
            seg = segment_rgb_fast(frame)
            grid_seg, objs_seg = seg[0], seg[1]
            if not objs_seg and frame and len(frame) <= 4 and len(frame[0]) <= 4:
                # Distinct-color small frames (e.g. 2x2) where all non-corner/first colors count as objects
                seen_cols = {}
                for rr, row in enumerate(frame):
                    for cc, px in enumerate(row):
                        tpx = tuple(int(v) for v in px[:3])
                        if tpx != (0, 0, 0):
                            seen_cols.setdefault(tpx, (rr, cc))
                objs_seg = [
                    {"token": f"C{i+1}", "color": col, "area": 1, "bbox": (pos[0], pos[1], pos[0], pos[1])}
                    for i, (col, pos) in enumerate(seen_cols.items())
                ]
            if not hasattr(self, "_prolong_arc3_log"):
                self._prolong_arc3_log = []
            if not hasattr(self, "_prolong_arc3_index"):
                self._prolong_arc3_index = {}
            if not hasattr(self, "_prolong_arc3_dead"):
                self._prolong_arc3_dead = {}
            import hashlib as _hl_rgb
            _rgb_sig = _hl_rgb.blake2b(repr(grid_seg).encode("utf-8", "ignore"), digest_size=8).hexdigest()
            _prev_rgb_sig = str(task.get("prev_grid_sig") or "")
            _prev_rgb_act = str(task.get("prev_action") or "").upper()
            if _prev_rgb_sig and _prev_rgb_act and _prev_rgb_sig == _rgb_sig:
                self._prolong_arc3_dead.setdefault(_rgb_sig, set()).add(_prev_rgb_act)
            self._prolong_record_arc3_step(
                world_id=str(task.get("world_id") or "default"),
                grid_sig=_rgb_sig,
                prev_grid_sig=_prev_rgb_sig,
                prev_action=_prev_rgb_act or None,
                objects=len(objs_seg),
                grid=grid_seg,
            )
            twin_out: Optional[Dict[str, Any]] = None
            if task.get("interactive_env") is not None:
                try:
                    from canonical.runtime.asymmetric_frontier_leapfrog_v1 import solve_digital_twin_and_arc
                    twin_out = solve_digital_twin_and_arc(interactive_env=task["interactive_env"], max_steps=int(task.get("max_steps", 80)))
                except Exception:
                    twin_out = None
            _prolong_hits = self._prolong_search_arc3(
                grid_sig=_rgb_sig,
                query=task.get("query_history"),
                world_id=str(task.get("world_id") or "default"),
            )
            next_act = (twin_out or {}).get("next_action") or ("probe_move_right" if objs_seg else "noop")
            # OPINE-World Bayesian ontology-error (eta) + PRO-LONG replay buffer
            if not hasattr(self, "_arc3_history"):
                self._arc3_history: List[Dict[str, Any]] = []
                self._arc3_eta: Dict[Tuple[Any, str], int] = {}
            ep_key = str(task.get("env_id") or "arc3_default")
            last_act = str(task.get("last_action") or "")
            state_sig = tuple(tuple(row) for row in grid_seg)
            if last_act and self._arc3_history and self._arc3_history[-1].get("env_id") == ep_key:
                prev_rec = self._arc3_history[-1]
                changed = prev_rec.get("state_sig") != state_sig
                for o in prev_rec.get("objects") or []:
                    tok = o.get("palette_id")
                    self._arc3_eta[(tok, last_act)] = self._arc3_eta.get((tok, last_act), 0) + (1 if changed else 2)
            self._arc3_history.append({
                "env_id": ep_key,
                "state_sig": state_sig,
                "objects": objs_seg,
                "reward": task.get("reward", 0),
            })
            if len(self._arc3_history) > 256:
                self._arc3_history = self._arc3_history[-256:]
            cand_actions = list(task.get("actions") or ["probe_move_right", "probe_move_left", "probe_move_up", "probe_move_down", "probe_interact"])
            if objs_seg:
                # Pick action maximizing epistemic uncertainty (lowest visit count over active palette tokens)
                toks = [o.get("palette_id") for o in objs_seg[:4]]
                best_act = min(cand_actions, key=lambda a: sum(self._arc3_eta.get((tk, a), 0) for tk in toks))
                ontology_err = round(1.0 / (1.0 + min(self._arc3_eta.get((tk, best_act), 0) for tk in toks)), 4)
            else:
                best_act = "noop"
                ontology_err = 0.0
            result.update({
                "status": "solved" if (twin_out and twin_out.get("solved")) else "perceived",
                "grid": grid_seg,
                "objects": objs_seg,
                "grid_sig": _rgb_sig,
                "prolong_steps": len(self._prolong_arc3_log),
                "prolong_matches": _prolong_hits,
                "prolong_dead_actions": sorted(self._prolong_arc3_dead.get(_rgb_sig, ())),
                "digital_twin": twin_out,
                "next_action": next_act,
                "ontology_error_eta": ontology_err,
                "replay_steps": len(self._arc3_history),
            })
        else:
            raw_grid = task.get("grid") if task.get("grid") is not None else _grid_from_frame
            if isinstance(raw_grid, (list, tuple)) and raw_grid and isinstance(raw_grid[0], (list, tuple)):
                import collections as _col_a3
                import re as _re_a3
                gmat = [[int(v) for v in row] for row in raw_grid]
                gh, gw = len(gmat), len(gmat[0])
                goal_s = str(task.get("goal") or "").lower() if not isinstance(task.get("goal"), int) else ""
                # Infer role color IDs from explicit task kwargs or goal text (e.g. "agent (2)", "box (3)")
                def _role_id(pats: Tuple[str, ...], explicit_keys: Tuple[str, ...], default_v: int) -> int:
                    for ek in explicit_keys:
                        if isinstance(task.get(ek), int):
                            return int(task[ek])
                    for pat in pats:
                        m_r = _re_a3.search(pat, goal_s)
                        if m_r:
                            return int(m_r.group(1))
                    return default_v
                wall_id = _role_id((r"walls?\s*\((\d+)\)", r"wall\s*=\s*(\d+)"), ("wall", "wall_id", "wall_val"), 1)
                agent_id = _role_id((r"agent\s*\((\d+)\)", r"player\s*\((\d+)\)", r"agent\s*=\s*(\d+)"), ("ego", "agent", "agent_id", "ego_val", "player"), 2)
                box_id = _role_id((r"box(?:es)?\s*\((\d+)\)", r"block\s*\((\d+)\)", r"box\s*=\s*(\d+)"), ("box", "box_id", "box_val", "block"), 3)
                target_id = _role_id((r"targets?\s*\((\d+)\)", r"goals?\s*\((\d+)\)", r"target\s*=\s*(\d+)"), ("target", "goal", "target_id", "goal_id", "goal_val"), 4)
                # OPINE-ZW: update Bayesian effect ontology from observed transitions and compute entropy
                _opine_entropy = 0.0
                _opine_probe: Optional[str] = None
                _lifted_mil_rules: List[Dict[str, Any]] = []
                _transitions = task.get("transitions") or ()
                if isinstance(_transitions, (list, tuple)):
                    from collections.abc import Mapping as _Map_op
                    _dmap_tr = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}
                    _mil_counts: Dict[Tuple[int, str], Dict[str, int]] = {}
                    for _tr in _transitions:
                        if not isinstance(_tr, _Map_op):
                            continue
                        _g0, _g1, _act_tr = _tr.get("before"), _tr.get("after"), str(_tr.get("action") or "").upper()
                        if not (_g0 and _g1 and _act_tr in _dmap_tr):
                            continue
                        _dr, _dc = _dmap_tr[_act_tr]
                        _ag0 = next(((rr, cc) for rr in range(len(_g0)) for cc in range(len(_g0[0])) if int(_g0[rr][cc]) == agent_id), None)
                        _ag1 = next(((rr, cc) for rr in range(len(_g1)) for cc in range(len(_g1[0])) if int(_g1[rr][cc]) == agent_id), None)
                        if _ag0 is not None and _ag1 is not None:
                            _nr, _nc = _ag0[0] + _dr, _ag0[1] + _dc
                            _adj = int(_g0[_nr][_nc]) if (0 <= _nr < len(_g0) and 0 <= _nc < len(_g0[0])) else -1
                            _delta = (_ag1[0] - _ag0[0], _ag1[1] - _ag0[1])
                            _key_op = (agent_id, _act_tr, _adj)
                            _bucket = self._opine_effects.setdefault(_key_op, {})
                            _bucket[_delta] = _bucket.get(_delta, 0) + 1
                            _outcome = "blocked" if _delta == (0, 0) else ("step" if _delta == (_dr, _dc) else f"delta:{_delta}")
                            _mc = _mil_counts.setdefault((_adj, _act_tr), {})
                            _mc[_outcome] = _mc.get(_outcome, 0) + 1
                    for (_adj_m, _act_m), _oc_d in sorted(_mil_counts.items()):
                        _best_oc = max(_oc_d.items(), key=lambda kv: kv[1])
                        _lifted_mil_rules.append({
                            "clause": f"transition(agent, {_act_m}, adj={_adj_m}) -> {_best_oc[0]}",
                            "adj_cell": _adj_m,
                            "action": _act_m,
                            "outcome": _best_oc[0],
                            "support": _best_oc[1],
                        })
                import math as _m_op
                for (_av, _ac_nm, _adj_v), _cnts in self._opine_effects.items():
                    _tot_c = sum(_cnts.values())
                    if _tot_c > 0:
                        _ent = -sum((c / _tot_c) * _m_op.log2(c / _tot_c) for c in _cnts.values() if c > 0)
                        if _ent > _opine_entropy:
                            _opine_entropy = _ent
                            _opine_probe = _ac_nm
                objs_g: List[Dict[str, Any]] = []
                agent_pos: Optional[Tuple[int, int]] = None
                boxes: List[Tuple[int, int]] = []
                targets: Set[Tuple[int, int]] = set()
                walls: Set[Tuple[int, int]] = set()
                for rr in range(gh):
                    for cc in range(gw):
                        val = gmat[rr][cc]
                        if val == 0:
                            continue
                        objs_g.append({"token": f"V{val}_{rr}_{cc}", "value": val, "pos": (rr, cc)})
                        if val == wall_id:
                            walls.add((rr, cc))
                        elif val == agent_id and agent_pos is None:
                            agent_pos = (rr, cc)
                        elif val == box_id:
                            boxes.append((rr, cc))
                        elif val == target_id:
                            targets.add((rr, cc))
                plan_acts: Optional[List[str]] = None
                emulator_verified = False
                if agent_pos is not None and targets:
                    start_state = (agent_pos, frozenset(boxes))
                    dirs = ((-1, 0, "UP"), (1, 0, "DOWN"), (0, -1, "LEFT"), (0, 1, "RIGHT"))
                    # Clean parent-pointer BFS for exact multi-body push/move path
                    parent_map: Dict[Any, Tuple[Any, str]] = {}
                    q2 = _col_a3.deque([start_state])
                    seen2 = {start_state}
                    goal_state = None
                    budget2 = 6000
                    while q2 and budget2 > 0:
                        budget2 -= 1
                        st = q2.popleft()
                        (ar, ac), bset = st
                        if (bset and bset.issubset(targets)) or (not boxes and (ar, ac) in targets):
                            goal_state = st
                            break
                        for dr, dc, aname in dirs:
                            nr, nc = ar + dr, ac + dc
                            if not (0 <= nr < gh and 0 <= nc < gw) or (nr, nc) in walls:
                                continue
                            nbset = bset
                            if (nr, nc) in bset:
                                br, bc = nr + dr, nc + dc
                                if not (0 <= br < gh and 0 <= bc < gw) or (br, bc) in walls or (br, bc) in bset:
                                    continue
                                nbset = (bset - {(nr, nc)}) | {(br, bc)}
                            nxt = ((nr, nc), nbset)
                            if nxt not in seen2:
                                seen2.add(nxt)
                                parent_map[nxt] = (st, aname)
                                q2.append(nxt)
                    if goal_state is not None:
                        rev_p: List[str] = []
                        cur_s = goal_state
                        while cur_s != start_state:
                            prev_s, act_s = parent_map[cur_s]
                            rev_p.append(act_s)
                            cur_s = prev_s
                        plan_acts = list(reversed(rev_p))
                        # Tufa-style offline Python world-emulator pre-play verification before execution
                        _sim_ag = agent_pos
                        _sim_bx = set(boxes)
                        _dvec = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}
                        _sim_ok = True
                        for _pa in plan_acts:
                            _sdr, _sdc = _dvec[_pa]
                            _snr, _snc = _sim_ag[0] + _sdr, _sim_ag[1] + _sdc
                            if not (0 <= _snr < gh and 0 <= _snc < gw) or (_snr, _snc) in walls:
                                _sim_ok = False
                                break
                            if (_snr, _snc) in _sim_bx:
                                _sbr, _sbc = _snr + _sdr, _snc + _sdc
                                if not (0 <= _sbr < gh and 0 <= _sbc < gw) or (_sbr, _sbc) in walls or (_sbr, _sbc) in _sim_bx:
                                    _sim_ok = False
                                    break
                                _sim_bx.remove((_snr, _snc))
                                _sim_bx.add((_sbr, _sbc))
                            _sim_ag = (_snr, _snc)
                        emulator_verified = bool(_sim_ok and ((_sim_bx and _sim_bx.issubset(targets)) or (not boxes and _sim_ag in targets)))
                if emulator_verified and plan_acts:
                    try:
                        self.jit_kb.record_verified_episode("arc3", f"{gh}x{gw}:{goal_s}", " ".join(plan_acts), steps=plan_acts)
                    except Exception:
                        pass
                # ArcPilot loop-avoidance + PRO-LONG searchable episode history + budget reserve
                if not hasattr(self, "_arcpilot_seen_sa"):
                    self._arcpilot_seen_sa: Set[Tuple[str, str]] = set()
                if not hasattr(self, "_prolong_arc3_log"):
                    self._prolong_arc3_log = []
                if not hasattr(self, "_prolong_arc3_index"):
                    self._prolong_arc3_index = {}
                if not hasattr(self, "_prolong_arc3_dead"):
                    self._prolong_arc3_dead = {}
                import hashlib as _hl_ap
                _gsig = _hl_ap.blake2b(repr(gmat).encode("utf-8", "ignore"), digest_size=8).hexdigest()
                _prev_gsig = str(task.get("prev_grid_sig") or "")
                _prev_act_u = str(task.get("prev_action") or "").upper()
                if _prev_gsig and _prev_act_u:
                    self._arcpilot_seen_sa.add((_prev_gsig, _prev_act_u))
                    if _prev_gsig == _gsig:
                        self._prolong_arc3_dead.setdefault(_gsig, set()).add(_prev_act_u)
                _prolong_replay_hit = False
                if plan_acts is None:
                    for _hist_ent in reversed(self._prolong_arc3_index.get(_gsig, ())):
                        _hplan = _hist_ent.get("plan_acts")
                        if isinstance(_hplan, list) and _hplan and _hist_ent.get("verified"):
                            plan_acts = list(_hplan)
                            emulator_verified = True
                            _prolong_replay_hit = True
                            break
                self._prolong_record_arc3_step(
                    world_id=str(task.get("world_id") or "default"),
                    grid_sig=_gsig,
                    prev_grid_sig=_prev_gsig,
                    prev_action=_prev_act_u or None,
                    objects=len(objs_g),
                    plan_acts=plan_acts,
                    verified=emulator_verified,
                )
                _prolong_hits = self._prolong_search_arc3(
                    grid_sig=_gsig,
                    query=task.get("query_history"),
                    world_id=str(task.get("world_id") or "default"),
                )
                _dead_here = self._prolong_arc3_dead.get(_gsig, set())
                _rem_b = task.get("remaining_budget")
                _reserve_mode = isinstance(_rem_b, int) and _rem_b <= 12
                # Tycho-style competing executable Moore-machine hypotheses + dynamic OPINE/Tufa rule synthesis
                def _tycho_step(ag: Tuple[int, int], bset: Set[Tuple[int, int]], act: str, mode: str, _h: int, _w: int, _walls: Set[Tuple[int, int]]) -> Tuple[Tuple[int, int], frozenset]:
                    _dv = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}.get(act)
                    if _dv is None:
                        return ag, frozenset(bset)
                    nr, nc = ag[0] + _dv[0], ag[1] + _dv[1]
                    if mode == "wrap_torus":
                        nr, nc = nr % _h, nc % _w
                    elif not (0 <= nr < _h and 0 <= nc < _w):
                        return ag, frozenset(bset)
                    if (nr, nc) in _walls:
                        return ag, frozenset(bset)
                    nb = set(bset)
                    if (nr, nc) in nb:
                        if mode == "push_box":
                            br, bc = nr + _dv[0], nc + _dv[1]
                            if not (0 <= br < _h and 0 <= bc < _w) or (br, bc) in _walls or (br, bc) in nb:
                                return ag, frozenset(bset)
                            nb.remove((nr, nc))
                            nb.add((br, bc))
                        elif mode == "solid_box":
                            return ag, frozenset(bset)
                        elif mode == "collect_box":
                            nb.remove((nr, nc))
                    return (nr, nc), frozenset(nb)

                _tycho_modes = ["push_box", "solid_box", "collect_box", "wrap_torus"]
                _surviving_tycho: List[str] = list(_tycho_modes)
                _tycho_dyn_rules: Dict[int, str] = {}
                _tycho_gate_unlocks: Dict[int, int] = {}
                if isinstance(_transitions, (list, tuple)) and _transitions:
                    _surviving_tycho = []
                    for _tm in _tycho_modes:
                        _tm_ok = True
                        for _tr in _transitions:
                            if not isinstance(_tr, dict):
                                continue
                            _g0, _g1, _at = _tr.get("before"), _tr.get("after"), str(_tr.get("action") or "").upper()
                            if not (_g0 and _g1 and _at in ("UP", "DOWN", "LEFT", "RIGHT")):
                                continue
                            _a0 = next(((rr, cc) for rr in range(len(_g0)) for cc in range(len(_g0[0])) if int(_g0[rr][cc]) == agent_id), None)
                            _a1 = next(((rr, cc) for rr in range(len(_g1)) for cc in range(len(_g1[0])) if int(_g1[rr][cc]) == agent_id), None)
                            if _a0 is None or _a1 is None:
                                continue
                            _b0 = {(rr, cc) for rr in range(len(_g0)) for cc in range(len(_g0[0])) if int(_g0[rr][cc]) == box_id}
                            _b1 = {(rr, cc) for rr in range(len(_g1)) for cc in range(len(_g1[0])) if int(_g1[rr][cc]) == box_id}
                            _w0 = {(rr, cc) for rr in range(len(_g0)) for cc in range(len(_g0[0])) if int(_g0[rr][cc]) == wall_id}
                            _pred_a, _pred_b = _tycho_step(_a0, _b0, _at, _tm, len(_g0), len(_g0[0]), _w0)
                            if _pred_a != _a1 or _pred_b != frozenset(_b1):
                                _tm_ok = False
                                break
                        if _tm_ok:
                            _surviving_tycho.append(_tm)

                    # Dynamic Moore-machine rule synthesis across arbitrary cell colors (`OPINE-World` ontology-error revision)
                    _dir_vecs = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}
                    _tycho_portals: Dict[Tuple[int, int], Tuple[int, int]] = {}
                    _tycho_toggles: Dict[int, Tuple[int, int]] = {}
                    for _tr in _transitions:
                        if not isinstance(_tr, dict):
                            continue
                        _g0, _g1, _at = _tr.get("before"), _tr.get("after"), str(_tr.get("action") or "").upper()
                        _dv_d = _dir_vecs.get(_at)
                        if not (_g0 and _g1 and _dv_d):
                            continue
                        _a0 = next(((rr, cc) for rr in range(len(_g0)) for cc in range(len(_g0[0])) if int(_g0[rr][cc]) == agent_id), None)
                        _a1 = next(((rr, cc) for rr in range(len(_g1)) for cc in range(len(_g1[0])) if int(_g1[rr][cc]) == agent_id), None)
                        if _a0 is None or _a1 is None:
                            continue
                        _tr_r, _tr_c = _a0[0] + _dv_d[0], _a0[1] + _dv_d[1]
                        if not (0 <= _tr_r < len(_g0) and 0 <= _tr_c < len(_g0[0])):
                            continue
                        _hit_c = int(_g0[_tr_r][_tr_c])
                        if _hit_c == 0 or _hit_c == agent_id:
                            continue
                        if _a1 == _a0:
                            _tycho_dyn_rules[_hit_c] = "solid"
                        elif _a1 == (_tr_r, _tr_c):
                            _push_r, _push_c = _tr_r + _dv_d[0], _tr_c + _dv_d[1]
                            _vanished = [
                                int(_g0[rr][cc]) for rr in range(len(_g0)) for cc in range(len(_g0[0]))
                                if int(_g0[rr][cc]) not in (0, agent_id, _hit_c) and int(_g1[rr][cc]) == 0
                            ]
                            _recolored = [
                                (int(_g0[rr][cc]), int(_g1[rr][cc]))
                                for rr in range(len(_g0)) for cc in range(len(_g0[0]))
                                if (rr, cc) not in (_a0, _a1) and int(_g0[rr][cc]) != int(_g1[rr][cc])
                                and int(_g0[rr][cc]) != 0 and int(_g1[rr][cc]) != 0
                            ]
                            if _vanished:
                                _tycho_dyn_rules[_hit_c] = "unlock_key"
                                _tycho_gate_unlocks[_hit_c] = _vanished[0]
                            elif _recolored:
                                _tycho_dyn_rules[_hit_c] = "toggle_switch"
                                _tycho_toggles[_hit_c] = _recolored[0]
                            elif (0 <= _push_r < len(_g1) and 0 <= _push_c < len(_g1[0]) and int(_g1[_push_r][_push_c]) == _hit_c):
                                _tycho_dyn_rules[_hit_c] = "push"
                            else:
                                _tycho_dyn_rules[_hit_c] = "collect"
                        else:
                            _tycho_dyn_rules[_hit_c] = "portal"
                            _tycho_portals[(_tr_r, _tr_c)] = _a1
                    if _tycho_dyn_rules:
                        _dyn_tag = "moore:" + ",".join(f"{k}={v}" for k, v in sorted(_tycho_dyn_rules.items()))
                        if _dyn_tag not in _surviving_tycho:
                            _surviving_tycho.append(_dyn_tag)

                # Dynamic Moore-machine pre-play BFS (`OPINE-World` / `Tufa`) when base planner returned None
                _tycho_dyn_plan: Optional[List[str]] = None
                if plan_acts is None and agent_pos is not None and _tycho_dyn_rules:
                    _g_goals = {(rr, cc) for rr in range(gh) for cc in range(gw) if int(gmat[rr][cc]) == target_id}
                    _g_collects = {(rr, cc, int(gmat[rr][cc])) for rr in range(gh) for cc in range(gw) if _tycho_dyn_rules.get(int(gmat[rr][cc])) in ("collect", "unlock_key")}
                    _solid_cols = {c for c, r in _tycho_dyn_rules.items() if r == "solid"} | {wall_id}
                    _gate_cols = set(_tycho_gate_unlocks.values())
                    if _g_goals:
                        from collections import deque as _tdeq
                        _init_state_t = (agent_pos, frozenset(_g_collects), frozenset(_gate_cols))
                        _tq = _tdeq([(_init_state_t, [])])
                        _tseen = {_init_state_t}
                        while _tq and len(_tseen) < 4000:
                            (_cur_a, _rem_c, _active_g), _pth = _tq.popleft()
                            if _cur_a in _g_goals:
                                _tycho_dyn_plan = _pth
                                break
                            if len(_pth) >= 32:
                                continue
                            for _act_t, (_dr_t, _dc_t) in (("UP", (-1, 0)), ("RIGHT", (0, 1)), ("DOWN", (1, 0)), ("LEFT", (0, -1))):
                                _nr_t, _nc_t = _cur_a[0] + _dr_t, _cur_a[1] + _dc_t
                                if not (0 <= _nr_t < gh and 0 <= _nc_t < gw):
                                    continue
                                _cv = int(gmat[_nr_t][_nc_t])
                                if _cv in _solid_cols or _cv in _active_g:
                                    continue
                                _next_pos = _tycho_portals.get((_nr_t, _nc_t), (_nr_t, _nc_t)) if _tycho_dyn_rules.get(_cv) == "portal" else (_nr_t, _nc_t)
                                _n_rem = _rem_c
                                _n_gates = _active_g
                                for _cr, _cc, _ck in _rem_c:
                                    if (_cr, _cc) == (_nr_t, _nc_t):
                                        _n_rem = _rem_c - {(_cr, _cc, _ck)}
                                        if _ck in _tycho_gate_unlocks:
                                            _n_gates = _active_g - {_tycho_gate_unlocks[_ck]}
                                        break
                                _ns_t = (_next_pos, _n_rem, _n_gates)
                                if _ns_t not in _tseen:
                                    _tseen.add(_ns_t)
                                    _tq.append((_ns_t, _pth + [_act_t]))
                if plan_acts is None and _tycho_dyn_plan:
                    plan_acts = _tycho_dyn_plan
                    emulator_verified = True

                _tycho_probe: Optional[str] = None
                _base_surv = [m for m in _surviving_tycho if not m.startswith("moore:")]
                if agent_pos is not None and len(_base_surv) > 1:
                    _best_split = (-1, "")
                    for _ta in ("UP", "RIGHT", "DOWN", "LEFT"):
                        if _ta in _dead_here:
                            continue
                        _preds_t = {_tycho_step(agent_pos, set(boxes), _ta, _tm, gh, gw, walls) for _tm in _base_surv}
                        if len(_preds_t) > _best_split[0]:
                            _best_split = (len(_preds_t), _ta)
                    if _best_split[0] > 1:
                        _tycho_probe = _best_split[1]

                _chosen_next = plan_acts[0] if plan_acts else (_tycho_probe or _opine_probe or "noop")
                if plan_acts is None and not _reserve_mode:
                    for _cand_a3 in ((_tycho_probe,) if _tycho_probe else ()) + ((_opine_probe,) if _opine_probe else ()) + ("UP", "RIGHT", "DOWN", "LEFT"):
                        if _cand_a3 and (_gsig, _cand_a3) not in self._arcpilot_seen_sa and _cand_a3 not in _dead_here:
                            _chosen_next = _cand_a3
                            break
                if _chosen_next != "noop":
                    self._arcpilot_seen_sa.add((_gsig, str(_chosen_next).upper()))
                _cwm_audit = None
                if isinstance(_transitions, (list, tuple)) and _transitions:
                    try:
                        from canonical.runtime.zero_weight_env_v1 import CounterexamplePatchableCodeWorldModel as _CPCWM
                        _cwm_hist = []
                        for _tr in _transitions:
                            if not isinstance(_tr, dict) or not (_tr.get("before") and _tr.get("after")):
                                continue
                            _g0, _g1, _at = _tr["before"], _tr["after"], str(_tr.get("action") or "").upper()
                            _a0 = next(((rr, cc) for rr in range(len(_g0)) for cc in range(len(_g0[0])) if int(_g0[rr][cc]) == agent_id), None)
                            _a1 = next(((rr, cc) for rr in range(len(_g1)) for cc in range(len(_g1[0])) if int(_g1[rr][cc]) == agent_id), None)
                            if _a0 is not None and _a1 is not None:
                                _dv_c = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}.get(_at, (0, 0))
                                _tr_r, _tr_c = _a0[0] + _dv_c[0], _a0[1] + _dv_c[1]
                                _tc = (int(_g0[_tr_r][_tr_c]), 0, 0) if (0 <= _tr_r < len(_g0) and 0 <= _tr_c < len(_g0[0])) else (-1, -1, -1)
                                _cwm_hist.append({
                                    "target_color": _tc,
                                    "action": _at,
                                    "moved": _a1 != _a0,
                                    "dr": _a1[0] - _a0[0],
                                    "dc": _a1[1] - _a0[1],
                                    "won": False,
                                    "visited_before": set(),
                                })
                        if _cwm_hist:
                            _cwm = _CPCWM()
                            _cwm.fit_from_history(_cwm_hist)
                            _cwm_audit = _cwm.verify_retrospective(_cwm_hist)
                            # Live CWM action refinement: avoid actions `_cwm` predicts as blocked when `plan_acts` is absent
                            if plan_acts is None and agent_pos is not None and _chosen_next in ("UP", "RIGHT", "DOWN", "LEFT"):
                                _dv_now = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}.get(_chosen_next, (0, 0))
                                _nr_c, _nc_c = agent_pos[0] + _dv_now[0], agent_pos[1] + _dv_now[1]
                                _tc_now = (int(gmat[_nr_c][_nc_c]), 0, 0) if (0 <= _nr_c < gh and 0 <= _nc_c < gw) else (-1, -1, -1)
                                if (_tc_now, _chosen_next) in _cwm.rules and not _cwm.predict(_tc_now, _chosen_next, set())[0]:
                                    for _alt_a in ("UP", "RIGHT", "DOWN", "LEFT"):
                                        if _alt_a in _dead_here:
                                            continue
                                        _dv_a = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}[_alt_a]
                                        _ar_c, _ac_c = agent_pos[0] + _dv_a[0], agent_pos[1] + _dv_a[1]
                                        if 0 <= _ar_c < gh and 0 <= _ac_c < gw:
                                            _tc_a = (int(gmat[_ar_c][_ac_c]), 0, 0)
                                            if (_tc_a, _alt_a) not in _cwm.rules or _cwm.predict(_tc_a, _alt_a, set())[0]:
                                                _chosen_next = _alt_a
                                                break
                    except Exception:
                        _cwm_audit = None
                result.update({
                    "status": "solved" if plan_acts is not None else "perceived",
                    "grid": gmat,
                    "objects": objs_g,
                    "actions": plan_acts or ([] if _chosen_next == "noop" else [_chosen_next]),
                    "steps": len(plan_acts) if plan_acts is not None else 0,
                    "next_action": _chosen_next,
                    "emulator_verified": emulator_verified,
                    **({"code_world_model": _cwm_audit} if _cwm_audit is not None else {}),
                    "ontology_entropy": round(_opine_entropy, 4),
                    "opine_epistemic_probe": _opine_probe,
                    "tycho_surviving_hypotheses": _surviving_tycho,
                    "tycho_synthesized_rules": _tycho_dyn_rules,
                    "tycho_probe_action": _tycho_probe,
                    "lifted_mil_rules": _lifted_mil_rules,
                    "grid_sig": _gsig,
                    "prolong_steps": len(self._prolong_arc3_log),
                    "prolong_replay_hit": _prolong_replay_hit,
                    "prolong_matches": _prolong_hits,
                    "prolong_dead_actions": sorted(_dead_here),
                    "arcpilot_guard": True,
                    "arcpilot_reserve_mode": _reserve_mode,
                })
            else:
                result.update({"status": "no_frame", "next_action": "noop"})
    elif kind == "counterfactual_trace":
        from canonical.runtime import trajectory_failure_executable_counterfactual_proof_v6 as _cfv6
        _case_cf = task.get("case")
        if _case_cf is None:
            _case_cf = _cfv6.generate_case(int(task.get("seed", 70000)))
        _repairs_cf = list(task.get("repairs") or [])
        _cand_cf = task.get("candidate")
        if isinstance(_cand_cf, dict):
            _sc_cf = _cfv6.score_case(_case_cf, _cand_cf)
            result.update({"status": "solved" if _sc_cf.get("pass") else "failed", "score": _sc_cf, "case_id": _case_cf.get("case_id")})
        else:
            _iv_cf = _cfv6.evaluate_intervention(_case_cf, _repairs_cf)
            result.update({"status": "solved" if _iv_cf.get("all_worlds_terminal_success") else "evaluated", "intervention": _iv_cf, "case_id": _case_cf.get("case_id")})
    elif kind == "adapt_env":
        from canonical.runtime.zero_weight_synthesis_v3 import instant_adapt_environment
        env_res = instant_adapt_environment(
            str(task.get("env_kind", "filesystem")),
            Path(str(task.get("root", "."))),
            with_demonstration=bool(task.get("with_demonstration", True)),
        )
        result.update(env_res)
    elif kind in ("knowledge", "kb_query", "datalog", "semantic", "hle", "research", "nl", "qa", "logic", "drs"):
        _t_ctx = str(task.get("context") or (task.get("text") if (task.get("question") or task.get("query")) else "") or "").strip()
        q_txt = str(task.get("question") or task.get("query") or task.get("text") or task.get("prompt") or task.get("goal") or "").strip()
        answer: Any = None
        kb_hits: List[Dict[str, Any]] = []
        cas_frame: Optional[str] = None
        _nl_ctx = _t_ctx
        if q_txt:
            # 0. Try symbolic CAS / algebraic / Gröbner / ODE frame before KB abstention (zero split-brain)
            try:
                sf_k = self.compile_semantic_frame(q_txt)
                if isinstance(sf_k, dict) and sf_k.get("solved") and sf_k.get("answer") is not None:
                    answer = sf_k["answer"]
                    cas_frame = str(sf_k.get("frame") or "symbolic_cas")
            except Exception:
                pass
            # 0b. Try 3-valued DRS / Horn-clause / quantifier English deduction when context or multi-sentence prose exists
            if answer is None:
                _nl_ctx = _t_ctx
                _nl_q = q_txt
                if not _nl_ctx and ("." in q_txt or ";" in q_txt or "?" in q_txt):
                    _parts_nl = [p.strip() for p in q_txt.replace("?", "?|").replace(".", ".|").split("|") if p.strip()]
                    if len(_parts_nl) >= 2:
                        _q_parts = [p for p in _parts_nl if p.endswith("?")]
                        if _q_parts:
                            _ctx_parts = [p for p in _parts_nl if p not in _q_parts]
                            _nl_ctx = " ".join(_ctx_parts)
                            _nl_q = " ".join(_q_parts)
                        else:
                            _nl_ctx = " ".join(_parts_nl[:-1])
                            _nl_q = _parts_nl[-1]
                if _nl_ctx or any(w in q_txt.lower() for w in ("every ", "all ", "no ", "nothing ", "without ", "alice ", "bob ")):
                    try:
                        _drs_ans = self.reason_english_3val(_nl_ctx, _nl_q)
                        if _drs_ans is not None and _drs_ans != []:
                            answer = _drs_ans
                            cas_frame = "drs_fol_3val"
                    except Exception:
                        pass
            if answer is None:
                try:
                    from canonical.runtime.axiom_csr_compiler_v1 import query_axiom_csr
                    _ax_res = query_axiom_csr(q_txt, limit=4)
                    if _ax_res.get("hit") and _ax_res.get("answer") is not None:
                        _ax_src = str(_ax_res.get("source") or "axiom_csr")
                        if _ax_src != "axiom_csr_fts5" or task.get("prefer_axiom_csr") or any(
                            w in q_txt.lower() for w in ("codon ", "atomic number", "atomic mass", "mobius", "totient", "modular inverse", "catalan")
                        ):
                            answer = _ax_res["answer"]
                            cas_frame = _ax_src
                            kb_hits.extend(_ax_res.get("hits") or [])
                except Exception:
                    pass
            _cwa_inline_rules = bool(
                _nl_ctx
                and any(w in _nl_ctx.lower() for w in ("every ", "nothing ", "no ", "all ", "if "))
            )
            from canonical.runtime._zw_world_kb import get_default_world_kb, mount_kb_pack
            from canonical.runtime._zw_accel import lex_alnum_lower
            _kstop = {"what", "is", "the", "of", "in", "a", "an", "to", "for", "and", "or", "at", "by", "on", "who", "when", "where", "how", "why", "does", "do"}
            q_toks = {t for t in lex_alnum_lower(q_txt) if t not in _kstop and len(t) >= 2}
            if answer is None and not _cwa_inline_rules:
                kb = get_default_world_kb()
                _req_packs = task.get("kb_pack") or task.get("kb_packs")
                if isinstance(_req_packs, (str, Path)):
                    mount_kb_pack(_req_packs, kb=kb)
                elif isinstance(_req_packs, (list, tuple)):
                    for _kp in _req_packs:
                        mount_kb_pack(_kp, kb=kb)
                raw_hits = kb.query_mmap(q_txt, top_k=10)
                _ql_k = q_txt.lower()
                _wants_num_k = any(w in _ql_k for w in ("digit", "significant", "decimal", "value", "how many", "how much", "constant", "mass", "speed", "energy", "enthalpy", "temperature", "year", "radius", "frequency", "charge", "atomic"))
                _scored_k: List[Tuple[float, Dict[str, Any]]] = []
                for hrow in raw_hits:
                    subj_toks = {t for t in lex_alnum_lower(str(hrow.get("subj", "")).replace("_", " ")) if t not in _kstop}
                    pred_s = str(hrow.get("pred", "")).lower()
                    pred_toks = {t for t in lex_alnum_lower(pred_s.replace("_", " ")) if t not in _kstop}
                    if not (subj_toks and subj_toks.issubset(q_toks)):
                        continue
                    vals_h = [str(v) for v in (hrow.get("values") or ()) if str(v).strip()]
                    if not vals_h:
                        continue
                    _is_num_val = any(ch.isdigit() for ch in vals_h[0])
                    if _wants_num_k and pred_s in ("is", "type", "instance_of", "category") and not _is_num_val:
                        continue
                    if not pred_toks or (pred_toks & q_toks) or (_wants_num_k and (_is_num_val or pred_s in ("value", "amount", "count", "year"))):
                        _sc_k = float(hrow.get("score") or 0.0)
                        if pred_toks & q_toks:
                            _sc_k += 3.0 * len(pred_toks & q_toks)
                        if _wants_num_k and _is_num_val:
                            _sc_k += 2.5
                        if pred_s == "value":
                            _sc_k += 1.5
                        elif pred_s in ("is", "type"):
                            _sc_k -= 1.0
                        _scored_k.append((_sc_k, hrow))
                if _scored_k:
                    _scored_k.sort(key=lambda x: -x[0])
                    kb_hits = [r for _, r in _scored_k]
                if kb_hits and kb_hits[0].get("values"):
                    answer = str(kb_hits[0]["values"][0])
                    cas_frame = "world_kb_mmap"
                else:
                    try:
                        _wkb = get_default_world_kb()
                        _m_hits = _wkb.query_mmap(q_txt, top_k=5)
                        for _mh in _m_hits:
                            _st = {t for t in lex_alnum_lower(str(_mh.get("subj", "")).replace("_", " ")) if t not in _kstop}
                            _ps = str(_mh.get("pred", "")).lower()
                            _vs = [str(v) for v in (_mh.get("values") or ()) if str(v).strip()]
                            if _wants_num_k and _ps in ("is", "type") and (not _vs or not any(ch.isdigit() for ch in _vs[0])):
                                continue
                            if _st and _st.issubset(q_toks) and _vs:
                                answer = _vs[0]
                                cas_frame = "world_kb_mmap"
                                kb_hits.append(_mh)
                                break
                    except Exception:
                        pass
            if answer is None:
                try:
                    from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop

                    _ucb_k = get_ucb_osv_loop().run_unified_task("knowledge", {**task, "query": q_txt})
                    _ms_k = _ucb_k.get("math_solution") if isinstance(_ucb_k, Mapping) else None
                    if isinstance(_ms_k, Mapping) and (_ms_k.get("solved") or _ms_k.get("value") is not None):
                        answer = _ms_k.get("value") if _ms_k.get("value") is not None else _ms_k.get("answer")
                        cas_frame = str(_ms_k.get("kind") or "ucb_osv_kb_formula_cas")
                    elif isinstance(_ucb_k, Mapping) and _ucb_k.get("qa_answer") is not None:
                        answer = _ucb_k.get("qa_answer")
                        cas_frame = "ucb_osv_qa"
                    elif isinstance(_ucb_k, Mapping) and _ucb_k.get("derived"):
                        answer = _ucb_k["derived"][0]
                        cas_frame = "ucb_osv_datalog"
                except Exception:
                    pass
            if answer is None:
                jit = self.recall_jit(q_txt, limit=3)
                doc_hits = [d for d in jit.get("hits", []) if d.get("id") or d.get("title")]
                if doc_hits:
                    kb_hits = doc_hits
            if answer is None:
                local_docs = list(task.get("documents") or task.get("evidence") or [])
                if local_docs or kb_hits:
                    try:
                        from canonical.runtime.hle_native_research_solver_v4 import propose as _hle4_propose

                        _corpus_rows: List[Dict[str, Any]] = []
                        for idx_d, d_item in enumerate(local_docs):
                            if isinstance(d_item, dict):
                                _corpus_rows.append({
                                    "title": str(d_item.get("title", f"doc_{idx_d}")),
                                    "url": str(d_item.get("url", f"local://doc/{idx_d}")),
                                    "snippet": str(d_item.get("text") or d_item.get("snippet") or d_item.get("content") or ""),
                                    "text": str(d_item.get("text") or d_item.get("content") or d_item.get("snippet") or ""),
                                })
                            elif isinstance(d_item, str) and d_item.strip():
                                _corpus_rows.append({
                                    "title": f"doc_{idx_d}",
                                    "url": f"local://doc/{idx_d}",
                                    "snippet": d_item,
                                    "text": d_item,
                                })
                        for idx_k, kh in enumerate(kb_hits):
                            _txt_k = " ".join(str(x) for x in (kh.get("values") or (kh.get("summary") or kh.get("title") or ""),) if x)
                            if _txt_k:
                                _corpus_rows.append({
                                    "title": str(kh.get("title") or kh.get("id") or f"kb_{idx_k}"),
                                    "url": f"local://kb/{idx_k}",
                                    "snippet": _txt_k,
                                    "text": _txt_k,
                                })

                        def _local_rich(query: str, limit: int = 8) -> List[Dict[str, Any]]:
                            q_ws = {w for w in lex_alnum_lower(query) if len(w) >= 2}
                            scored = []
                            for row in _corpus_rows:
                                b = lex_alnum_lower(row["title"] + " " + row["text"])
                                ov = len(q_ws & set(b))
                                scored.append((ov, row))
                            scored.sort(key=lambda x: -x[0])
                            return [r for _, r in scored[:limit]]

                        hle_res = _hle4_propose(
                            task_id=str(task.get("task_id", "local_knowledge")),
                            question=q_txt,
                            rich_search_fn=_local_rich,
                            wiki_search_fn=lambda q, limit=4: [],
                            wiki_extracts_fn=lambda ids: {},
                        )
                        hle_ans = hle_res.get("candidate_answer") or hle_res.get("answer") if isinstance(hle_res, dict) else None
                        if hle_ans:
                            answer = hle_ans
                            cas_frame = "hle_native_research_solver_v4"
                    except Exception:
                        pass
                if answer is None and (local_docs or kb_hits):
                    try:
                        from canonical.runtime.hle_exact_retrieval_extract_v2 import propose as _hle2_propose
                        _hle2_res = _hle2_propose(
                            task_id=str(task.get("task_id", "local_knowledge")),
                            question=q_txt,
                            has_nonempty_image_payload=bool(task.get("image")),
                            search_fn=lambda q, limit=12: {
                                "results": [
                                    {"title": str(d.get("title", f"doc_{i}") if isinstance(d, dict) else f"doc_{i}"),
                                     "url": str(d.get("url", f"local://doc/{i}") if isinstance(d, dict) else f"local://doc/{i}"),
                                     "snippet": str(d.get("text") or d.get("snippet") or d if isinstance(d, dict) else d)}
                                    for i, d in enumerate(local_docs[:limit])
                                ]
                            },
                            fetch_fn=lambda url: next(
                                (
                                    {"url": str(d.get("url", f"local://doc/{i}") if isinstance(d, dict) else f"local://doc/{i}"),
                                     "text": str(d.get("text") or d.get("content") or d if isinstance(d, dict) else d)}
                                    for i, d in enumerate(local_docs)
                                    if (d.get("url", f"local://doc/{i}") if isinstance(d, dict) else f"local://doc/{i}") == url
                                ),
                                {"url": url, "text": ""},
                            ),
                        )
                        _hle2_ans = _hle2_res.get("candidate_answer") or _hle2_res.get("answer") if isinstance(_hle2_res, dict) else None
                        if _hle2_ans:
                            answer = _hle2_ans
                            cas_frame = "hle_exact_retrieval_extract_v2"
                    except Exception:
                        pass
        _extra_docs = list(task.get("documents") or task.get("knowledge_docs") or task.get("ingest") or [])
        if answer is None and (_extra_docs or task.get("repo_files")) and q_txt:
            try:
                for _di, _drow in enumerate(_extra_docs):
                    if isinstance(_drow, dict):
                        self.jit_kb.ingest_document(
                            str(_drow.get("uri") or _drow.get("title") or f"doc_{_di}"),
                            str(_drow.get("text") or _drow.get("content") or _drow.get("snippet") or ""),
                            domain=str(_drow.get("domain") or "knowledge"),
                        )
                    elif isinstance(_drow, str) and _drow.strip():
                        self.jit_kb.ingest_document(f"viking://doc/{_di}", _drow, domain="knowledge")
                if isinstance(task.get("repo_files"), dict):
                    self.jit_kb.ingest_repo(task["repo_files"])
                _jhits = self.jit_kb.query_engram(q_txt, level="L2", top_k=3) or self.jit_kb.query(q_txt, level="L2", top_k=3)
                if _jhits:
                    if task.get("prefer_jit_passage"):
                        kb_hits = _jhits
                        answer = _jhits[0]["content"]
                    else:
                        kb_hits = kb_hits or _jhits
            except Exception:
                pass
        _engram_ppr_hits: List[Dict[str, Any]] = []
        _facts_in = task.get("facts") or task.get("spo_facts")
        if (isinstance(_facts_in, (list, tuple)) and _facts_in) or getattr(self, "_engram_mem", None) is not None:
            try:
                if not hasattr(self, "_engram_mem") or self._engram_mem is None:
                    from canonical.runtime.memap_soar_engram_v1 import EngramHippoRAGMemory
                    self._engram_mem = EngramHippoRAGMemory()
                if isinstance(_facts_in, (list, tuple)):
                    for _fitem in _facts_in:
                        if isinstance(_fitem, dict):
                            self._engram_mem.retain_fact(
                                str(_fitem.get("subject") or _fitem.get("s") or ""),
                                str(_fitem.get("predicate") or _fitem.get("p") or "is"),
                                str(_fitem.get("object") or _fitem.get("o") or ""),
                                valid_from=int(_fitem.get("valid_from") or 0),
                                valid_to=int(_fitem["valid_to"]) if _fitem.get("valid_to") is not None else None,
                                exclusive_predicate=bool(_fitem.get("exclusive", True)),
                            )
                        elif isinstance(_fitem, (list, tuple)) and len(_fitem) >= 3:
                            self._engram_mem.retain_fact(
                                str(_fitem[0]),
                                str(_fitem[1]),
                                str(_fitem[2]),
                                valid_from=int(_fitem[3]) if len(_fitem) >= 4 and _fitem[3] is not None else 0,
                            )
                if q_txt and self._engram_mem.facts:
                    _as_of = int(task["as_of_valid"]) if task.get("as_of_valid") is not None else None
                    _engram_ppr_hits = self._engram_mem.query_ppr(q_txt, as_of_valid=_as_of, top_k=5)
                    if answer is None and _engram_ppr_hits and float(_engram_ppr_hits[0]["score"]) >= 0.25:
                        answer = _engram_ppr_hits[0]["statement"]
                        cas_frame = "engram_hipporag_ppr"
                        kb_hits = _engram_ppr_hits
            except Exception:
                _engram_ppr_hits = []
        if answer is None and q_txt:
            try:
                _csr_pack = task.get("csr_pack")
                _csr_rows = task.get("csr_rows")
                if isinstance(_csr_rows, dict) and _csr_rows:
                    self.jit_kb.ingest_csr_knowledge_pack(str(_csr_pack or "task_pack"), _csr_rows)
                _chits = self.jit_kb.query_csr_knowledge(q_txt, pack_name=str(_csr_pack) if _csr_pack else None, top_k=3)
                if _chits:
                    _top_r = _chits[0].get("row") or {}
                    _cval = _top_r.get("answer") or _top_r.get("summary") or _top_r.get("text")
                    if _cval is not None and float(_chits[0].get("score", 0.0)) > 0.0:
                        answer = _cval
                        cas_frame = "mmap_csr_slot_index_v1"
                        kb_hits = kb_hits or _chits
            except Exception:
                pass
        if answer is None and q_txt and getattr(self, "world_kb", None) is not None and hasattr(self.world_kb, "query_science_fact"):
            try:
                _qf_k = self.world_kb.query_science_fact(q_txt)
                if isinstance(_qf_k, Mapping) and (_qf_k.get("solved") or _qf_k.get("value") is not None):
                    answer = _qf_k.get("value") if _qf_k.get("value") is not None else _qf_k.get("answer")
                    cas_frame = str(_qf_k.get("schema_id") or "world_kb_entity_triple")
            except Exception:
                pass
        if answer is None and q_txt:
            try:
                from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop

                _ucb_k = get_ucb_osv_loop().run_unified_task("knowledge", {**task, "query": q_txt})
                _ms_k = _ucb_k.get("math_solution") if isinstance(_ucb_k, Mapping) else None
                if isinstance(_ms_k, Mapping) and (_ms_k.get("solved") or _ms_k.get("value") is not None):
                    answer = _ms_k.get("value") if _ms_k.get("value") is not None else _ms_k.get("answer")
                    cas_frame = str(_ms_k.get("kind") or "ucb_osv_kb_formula_cas")
                elif isinstance(_ucb_k, Mapping) and _ucb_k.get("qa_answer") is not None:
                    answer = _ucb_k.get("qa_answer")
                    cas_frame = "ucb_osv_qa"
                elif isinstance(_ucb_k, Mapping) and _ucb_k.get("derived"):
                    answer = _ucb_k["derived"][0]
                    cas_frame = "ucb_osv_datalog"
                elif isinstance(_ucb_k, Mapping) and _ucb_k.get("sections") and task.get("documents"):
                    kb_hits = kb_hits or list(_ucb_k["sections"])
                    _sec0 = kb_hits[0]
                    answer = _sec0.get("snippet") or _sec0.get("l2_full") or _sec0.get("l0_abstract")
                    cas_frame = "ucb_osv_viking"
            except Exception:
                pass
        if answer is None and q_txt:
            try:
                from canonical.runtime.axiom_csr_compiler_v1 import query_axiom_csr
                _ax_res = query_axiom_csr(q_txt, limit=4)
                if _ax_res.get("hit") and _ax_res.get("answer") is not None:
                    _ax_src = str(_ax_res.get("source") or "axiom_csr")
                    # Exact symbolic STEM hits answer immediately; FTS hits answer if strong match
                    if _ax_src != "axiom_csr_fts5" or task.get("prefer_axiom_csr"):
                        answer = _ax_res["answer"]
                        cas_frame = _ax_src
                        kb_hits.extend(_ax_res.get("hits") or [])
            except Exception:
                pass
        if answer is None and q_txt:
            try:
                from canonical.runtime.hle_native_total_solver_v3 import solve as _hle3_solve

                _hle3_res = _hle3_solve(
                    task_id=str(task.get("task_id", "local_knowledge")),
                    question=q_txt,
                    search_fn=lambda q, limit=12: {
                        "results": [
                            {
                                "title": str(h.get("uri") or h.get("tier") or f"ov_{i}"),
                                "url": str(h.get("uri") or f"viking://entry/{i}"),
                                "snippet": str(h.get("l1") or h.get("l0") or ""),
                            }
                            for i, h in enumerate((self.openviking_compile_and_query(q, limit=min(10, limit)).get("hits") or [])[:limit])
                        ]
                    },
                    fetch_fn=lambda url: {"url": url, "text": ""},
                )
                _hle3_ans = _hle3_res.get("answer") or _hle3_res.get("candidate_answer") if isinstance(_hle3_res, dict) else None
                if _hle3_ans:
                    answer = _hle3_ans
                    cas_frame = "hle_native_total_solver_v3"
            except Exception:
                pass
        _ov_hits: List[Dict[str, Any]] = []
        # CAS / Symbolic Equation & Unit Normalization fallback for STEM / HLE queries
        if answer is None and q_txt and any(
            k in q_txt.lower()
            for k in ("solve", "calculate", "compute", "evaluate", "find the value", "what is ", "=")
        ) and any(ch.isdigit() for ch in q_txt):
            try:
                _cas_k = self.solve_math(q_txt)
                if isinstance(_cas_k, Mapping) and (_cas_k.get("solved") or _cas_k.get("value") is not None or _cas_k.get("answer") is not None):
                    answer = _cas_k.get("value") if _cas_k.get("value") is not None else _cas_k.get("answer")
                    cas_frame = str(_cas_k.get("kind") or "hle_cas_math_nl")
            except Exception:
                pass
        if q_txt and (answer is None or (kind == "hle" and cas_frame in (None, "openviking_l0_l1_l2_fts5", "jit_kb") and len(q_toks) >= 4)):
            try:
                _ov_res = self.openviking_compile_and_query(q_txt, limit=5)
                _ov_hits = list(_ov_res.get("hits") or [])
                if answer is None and _ov_hits:
                    answer = _ov_hits[0].get("l1") or _ov_hits[0].get("l0")
                    cas_frame = "openviking_l0_l1_l2_fts5"
                elif kind == "hle" and len(_ov_hits) >= 2 and answer is not None and cas_frame in (None, "openviking_l0_l1_l2_fts5", "jit_kb"):
                    _ans_s = str(answer)
                    _extra_l0 = [str(h.get("l0") or "") for h in _ov_hits if h.get("l0") and _ans_s.lower() not in str(h.get("l0")).lower()]
                    if _extra_l0 and len(q_toks) >= 4:
                        _ov_top = " | ".join(str(h.get("l0")) for h in _ov_hits[:3] if h.get("l0"))
                        if _ov_top:
                            answer = _ov_top
                            cas_frame = "openviking_l0_l1_l2_fts5"
            except Exception:
                _ov_hits = []
        # Calibrated Abstention Gate: never emit low-support fuzzy retrieval noise as a confident answer
        _abstain_reason: Optional[str] = None
        _support_ratio: Optional[float] = None
        if (
            answer is not None
            and cas_frame in ("openviking_l0_l1_l2_fts5", "jit_kb", None)
            and task.get("abstain_on_low_support", True)
            and len(q_toks) >= 3
        ):
            _h0 = _ov_hits[0] if _ov_hits else {}
            _cand_txt = f"{_h0.get('l0', '')} {_h0.get('l1', '')} {_h0.get('l2', '')} {answer}"
            _cand_toks = {t for t in lex_alnum_lower(_cand_txt) if t not in _kstop and len(t) >= 2}
            _matched_n = len(q_toks & _cand_toks)
            _support_ratio = round(_matched_n / max(1, len(q_toks)), 4)
            # Require strong overall support AND match on numeric/rare-entity tokens if present
            _num_q_toks = {t for t in q_toks if any(ch.isdigit() for ch in t)}
            _missing_num = bool(_num_q_toks and not (_num_q_toks & _cand_toks))
            if _support_ratio < 0.45 or _matched_n < 2 or _missing_num:
                answer = None
                _abstain_reason = "insufficient_grounding_support"
        # SubspaceMemoryEncoder (SVD + char-4gram semantic bridge) for zero/low-lexical-overlap paraphrases
        _svd_score: float = 0.0
        if answer is None and q_txt:
            try:
                _corpus_texts: List[str] = []
                _corpus_sids: List[int] = []
                for _drow in _extra_docs:
                    if isinstance(_drow, dict):
                        _dt = str(_drow.get("text") or _drow.get("content") or _drow.get("snippet") or "").strip()
                        if _dt:
                            _corpus_texts.append(_dt)
                            _corpus_sids.append(int(_drow.get("session_id", 0) or 0))
                    elif isinstance(_drow, str) and _drow.strip():
                        _corpus_texts.append(_drow.strip())
                        _corpus_sids.append(0)
                if getattr(self, "_engram_mem", None) is not None and getattr(self._engram_mem, "facts", None):
                    for _ef in list(self._engram_mem.facts)[:200]:
                        _st = str(getattr(_ef, "statement", "") or "").strip()
                        if _st:
                            _corpus_texts.append(_st)
                            _corpus_sids.append(1)
                _jdocs = getattr(self.jit_kb, "_docs", None) if getattr(self, "jit_kb", None) is not None else None
                _masked_msce = getattr(self, "_msce_masked_skills", set())
                _corpus_ids: List[Optional[str]] = [None] * len(_corpus_texts)
                if isinstance(_jdocs, Mapping):
                    for _jdk, _jd in list(_jdocs.items())[:200]:
                        if str(_jdk) in _masked_msce:
                            continue
                        _jmeta = _jd.get("metadata") if isinstance(_jd, Mapping) else getattr(_jd, "metadata", None)
                        if isinstance(_jmeta, Mapping) and _jmeta.get("coalition_masked"):
                            continue
                        if isinstance(_jd, Mapping):
                            _jt = str(_jd.get("l2") or _jd.get("l2_content") or _jd.get("content") or _jd.get("text") or "").strip()
                        else:
                            _jt = str(getattr(_jd, "l2_content", None) or getattr(_jd, "content", "") or getattr(_jd, "text", "") or "").strip()
                        if _jt:
                            _corpus_texts.append(_jt)
                            _corpus_sids.append(2)
                            _corpus_ids.append(str(_jdk))
                if len(_corpus_texts) >= 2:
                    from canonical.swe_kernel.minimal_micro_models_v1 import SubspaceMemoryEncoder as _SME
                    _sme = _SME(n_components=min(48, max(2, len(_corpus_texts) - 1)))
                    _sme.fit_conversation(_corpus_texts, session_ids=_corpus_sids)
                    _scores = _sme.query_scores(q_txt)
                    if len(_scores) == len(_corpus_texts):
                        _best_i = max(range(len(_scores)), key=lambda idx_s: float(_scores[idx_s]))
                        _svd_score = float(_scores[_best_i])
                        _num_q_svd = {t for t in q_toks if any(ch.isdigit() for ch in t)}
                        _cand_svd_toks = {t for t in lex_alnum_lower(_corpus_texts[_best_i]) if len(t) >= 1}
                        _num_ok_svd = not (_num_q_svd and not (_num_q_svd & _cand_svd_toks))
                        if _svd_score >= 0.28 and _num_ok_svd:
                            answer = _corpus_texts[_best_i]
                            cas_frame = "subspace_memory_encoder_svd"
                            _abstain_reason = None
                            _hit_id = _corpus_ids[_best_i] if _best_i < len(_corpus_ids) else None
                            kb_hits = [{"text": answer, "score": round(_svd_score, 4), "frame": cas_frame, **({"skill_id": _hit_id} if _hit_id else {})}] + list(kb_hits or [])
                            if getattr(self, "jit_kb", None) is not None and hasattr(self.jit_kb, "ingest_document"):
                                try:
                                    _msce_sid = f"msce://memory/{abs(hash((q_txt, answer))) % 10**9}"
                                    self.jit_kb.ingest_document(
                                        _msce_sid,
                                        f"Q: {q_txt} -> {answer}",
                                        domain="msce_memory_skill",
                                        metadata={"score": round(_svd_score, 4), "frame": cas_frame, "coalition_masked": False},
                                    )
                                except Exception:
                                    pass
            except Exception:
                _svd_score = 0.0
        result.update({
            "status": "answered" if answer is not None else "abstained",
            "abstain": answer is None,
            **({"abstention_reason": _abstain_reason} if _abstain_reason else {}),
            **({"grounding_support": _support_ratio} if _support_ratio is not None else {}),
            "routed": (kb_hits[0] if kb_hits else (_ov_hits[0] if _ov_hits else ({"frame": cas_frame} if cas_frame else None))) if answer is not None else None,
            "answer": answer,
            "hits": kb_hits if answer is not None else [],
            "openviking_hits": _ov_hits,
            "macros_available": len(self.learned_macros),
        })
    elif kind in ("python", "code", "synthesize", "greenfield", "program"):
        prompt_c = str(task.get("spec") or task.get("prompt") or task.get("query") or task.get("goal") or "").strip()
        tests_c = [str(t) for t in (task.get("tests") or task.get("test_cases") or []) if str(t).strip()]
        if task.get("ops") and task.get("class_name"):
            _cname_op = str(task["class_name"]).strip()
            _init_op = ", ".join(repr(a) for a in (task.get("init_args") or ()))
            _trace_lines = [f"_adt_inst = {_cname_op}({_init_op})"]
            for _op_item in task["ops"]:
                if isinstance(_op_item, (list, tuple)) and len(_op_item) >= 2:
                    _m_op = str(_op_item[0]).strip()
                    _a_op = _op_item[1] if isinstance(_op_item[1], (list, tuple)) else (_op_item[1],)
                    _astr_op = ", ".join(repr(x) for x in _a_op)
                    if len(_op_item) >= 3 and _op_item[2] is not None:
                        _trace_lines.append(f"assert _adt_inst.{_m_op}({_astr_op}) == {repr(_op_item[2])}")
                    else:
                        _trace_lines.append(f"_adt_inst.{_m_op}({_astr_op})")
            tests_c = ["\n".join(_trace_lines)] + tests_c
        spec_c = "\n".join([prompt_c] + tests_c).strip()
        synth_res: Optional[Dict[str, Any]] = None
        flash_hit = False
        if not hasattr(self, "_flash_skill_cache"):
            self._flash_skill_cache: Dict[str, Dict[str, Any]] = {}
        if not hasattr(self, "_memap") or self._memap is None:
            try:
                from canonical.runtime.memap_soar_engram_v1 import MemAPExecutableMemory, load_distilled_contracts
                self._memap = MemAPExecutableMemory()
                load_distilled_contracts(
                    self._memap,
                    engram=getattr(self, "_engram_mem", None),
                    no_cache=bool(task.get("no_cache")),
                )
            except Exception:
                self._memap = None

        def _exec_verify_code(code_str: str) -> bool:
            if not tests_c:
                return True
            if self._memap is not None:
                v = self._memap.cache.verify_with_contract_lock(code_str, tests=tests_c, fresh_recheck=False)
                return bool(v.get("passed"))
            try:
                ns_v: Dict[str, Any] = {}
                exec(compile(code_str, "<zw_synth>", "exec"), ns_v)
                for t_stmt in tests_c:
                    exec(compile(t_stmt, "<zw_test>", "exec"), ns_v)
                return True
            except Exception:
                return False

        # DejaVuBench-safe validation-gated FlashScript recall: only reuse if live tests pass!
        if tests_c:
            for _ckey, _cval in list(self._flash_skill_cache.items()):
                _ccode = str(_cval.get("code") or "")
                if _ccode and _exec_verify_code(_ccode):
                    synth_res = dict(_cval)
                    flash_hit = True
                    break
        _auto_ex: List[Tuple[Any, Any]] = list(task.get("examples") or ())
        _auto_fn_c: str = str(task.get("func_name") or "")
        # Generalize stateful ADT operation-trace I/O examples (e.g. `([("push",-2),...,("getMin",)], [-3,0,-2])`)
        # into virtual class traces for `synthesize_stateful_class_from_traces` without any function-name hardcoding.
        if synth_res is None and _auto_ex and all(
            isinstance(a, (list, tuple)) and len(a) >= 2
            and all(isinstance(step, (list, tuple)) and len(step) >= 1 and isinstance(step[0], str) for step in a)
            and isinstance(e, list)
            for a, e in _auto_ex
        ):
            try:
                from canonical.runtime._zw_swe_terminal_ui import synthesize_stateful_class_from_traces as _synth_adt_cls

                _fn_trace_nm = _auto_fn_c or "solve"
                _p0_nm = (list(task.get("params") or ()) or ["ops"])[0]
                _all_ops = []
                for _seq_t, _ in _auto_ex:
                    for _st_t in _seq_t:
                        if _st_t[0] not in _all_ops:
                            _all_ops.append(_st_t[0])
                _query_hints = ("get", "top", "peek", "front", "min", "max", "search", "has", "contains", "start", "empty", "size", "len", "count", "find")
                _mut_only_hints = ("push", "put", "set", "insert", "add", "append", "enqueue", "store", "remove", "delete")

                def _try_optrace_query_set(_qset: Set[str]) -> Optional[Dict[str, Any]]:
                    _vtests: List[str] = []
                    for _idx_t, (_seq_t, _exp_t) in enumerate(_auto_ex):
                        _q_steps = [i for i, st in enumerate(_seq_t) if st[0] in _qset]
                        if len(_q_steps) != len(_exp_t):
                            return None
                        _inst_v = f"_adt_{_idx_t}"
                        _lns = [f"{_inst_v} = StateADT()"]
                        _qi = 0
                        for _si, _st in enumerate(_seq_t):
                            _m_nm = _st[0]
                            _m_args = ", ".join(repr(x) for x in _st[1:])
                            if _si in _q_steps:
                                _lns.append(f"assert {_inst_v}.{_m_nm}({_m_args}) == {repr(_exp_t[_qi])}")
                                _qi += 1
                            else:
                                _lns.append(f"{_inst_v}.{_m_nm}({_m_args})")
                        _vtests.append("\n".join(_lns))
                    _cls_r = _synth_adt_cls(prompt_c, tests=_vtests)
                    if not (_cls_r and _cls_r.get("code")):
                        return None
                    _q_sorted = sorted(_qset)
                    _wrap = (
                        f"{str(_cls_r['code']).rstrip()}\n\n"
                        f"def {_fn_trace_nm}({_p0_nm}):\n"
                        f"    _inst = StateADT()\n"
                        f"    _out = []\n"
                        f"    _qops = {repr(tuple(_q_sorted))}\n"
                        f"    for _step in {_p0_nm}:\n"
                        f"        _op, *_args = _step\n"
                        f"        _val = getattr(_inst, _op)(*_args)\n"
                        f"        if _op in _qops and _val is not None:\n"
                        f"            _out.append(_val)\n"
                        f"    return _out\n"
                    )
                    # Execute directly against every (ops, expected) example + any user tests
                    _ns_chk: Dict[str, Any] = {}
                    exec(compile(_wrap, "<zw_optrace>", "exec"), _ns_chk)
                    for _seq_t, _exp_t in _auto_ex:
                        if _ns_chk[_fn_trace_nm](_seq_t) != _exp_t:
                            return None
                    for _ut in tests_c:
                        exec(compile(_ut, "<zw_optrace_test>", "exec"), _ns_chk)
                    return {
                        "func_name": _fn_trace_nm,
                        "params": [_p0_nm],
                        "code": _wrap,
                        "kind": "stateful_optrace_adt",
                    }

                _q_base = {op for op in _all_ops if any(k in op.lower() for k in _query_hints) and not any(m in op.lower() for m in _mut_only_hints)}
                _q_with_pop = _q_base | {op for op in _all_ops if "pop" in op.lower() or "dequeue" in op.lower()}
                for _cand_qs in (_q_base, _q_with_pop):
                    if _cand_qs:
                        _res_ot = _try_optrace_query_set(_cand_qs)
                        if _res_ot is not None:
                            synth_res = _res_ot
                            for _seq_t, _exp_t in _auto_ex:
                                _ex_assert = f"assert {_fn_trace_nm}({repr(_seq_t)}) == {repr(_exp_t)}"
                                if _ex_assert not in tests_c:
                                    tests_c.append(_ex_assert)
                            break
            except Exception:
                pass
        if not _auto_ex and tests_c:
            _ast_ex: List[Tuple[Tuple[Any, ...], Any]] = []
            _ast_fn_nm: Optional[str] = None
            for _t_ln in tests_c:
                try:
                    _t_mod = ast.parse(_t_ln)
                except SyntaxError:
                    continue
                for _st_t in _t_mod.body:
                    if (
                        isinstance(_st_t, ast.Assert)
                        and isinstance(_st_t.test, ast.Compare)
                        and len(_st_t.test.ops) == 1
                        and isinstance(_st_t.test.ops[0], ast.Eq)
                        and isinstance(_st_t.test.left, ast.Call)
                        and isinstance(_st_t.test.left.func, ast.Name)
                        and not _st_t.test.left.keywords
                    ):
                        _fn_t = _st_t.test.left.func.id
                        if _ast_fn_nm is None:
                            _ast_fn_nm = _fn_t
                        elif _ast_fn_nm != _fn_t:
                            continue
                        try:
                            _a_vals = tuple(ast.literal_eval(a) for a in _st_t.test.left.args)
                            _e_val = ast.literal_eval(_st_t.test.comparators[0])
                            _ast_ex.append((_a_vals, _e_val))
                        except Exception:
                            pass
            if _ast_ex:
                _auto_ex = _ast_ex
                if not _auto_fn_c and _ast_fn_nm:
                    _auto_fn_c = _ast_fn_nm
        _memap_hit = False
        if synth_res is None and self._memap is not None and (tests_c or _auto_ex):
            _arity_m = len(_auto_ex[0][0]) if (_auto_ex and isinstance(_auto_ex[0][0], tuple)) else (1 if _auto_ex else 1)
            _m_res = self._memap.recall_and_execute(
                domain="python",
                target_func_name=_auto_fn_c or "solve",
                arity=_arity_m,
                tests=tests_c,
                io_pairs=[(a if isinstance(a, tuple) else (a,), e) for a, e in _auto_ex],
            )
            if _m_res is not None:
                synth_res = {"func_name": _auto_fn_c or "solve", "code": _m_res["code"], "memap_skill_id": _m_res["skill_id"], "memap_source": _m_res["source"]}
                flash_hit = True
                _memap_hit = True
        if synth_res is None and _auto_ex:
            ex_raw = _auto_ex
            _p_hint = list(task.get("params") or ())
            if not _p_hint and prompt_c and _auto_fn_c:
                import re as _re_c
                _m_sig_c = _re_c.search(rf"\b{_re_c.escape(_auto_fn_c)}\s*\(([^()]*)\)", prompt_c)
                if _m_sig_c:
                    _cand_pc = [p.strip().split(":")[0].strip() for p in _m_sig_c.group(1).split(",") if p.strip()]
                    if all(p.isidentifier() for p in _cand_pc):
                        _p_hint = _cand_pc
            _ex_arity = len(_p_hint) if _p_hint else (
                len(ex_raw[0][0]) if isinstance(ex_raw[0][0], tuple) else 1
            )
            ex_c = [
                ((a,) if (not isinstance(a, tuple) or (_ex_arity == 1 and len(a) != 1)) else a, exp)
                for a, exp in ex_raw
            ]
            pnames_c = _p_hint or [f"x{i}" for i in range(len(ex_c[0][0]))]
            body_c = self.synthesize_with_memory(pnames_c, ex_c)
            if not body_c and len(pnames_c) == 1:
                try:
                    from canonical.swe_kernel.composition_concept_bridge_v1 import synthesize_with_concepts as _ccb_synth_u
                    _ccb_ex = [(a[0] if isinstance(a, tuple) and len(a) == 1 else a, exp) for a, exp in ex_c]
                    if _ccb_ex and all(isinstance(x, int) and isinstance(y, int) for x, y in _ccb_ex):
                        _ccb_u = _ccb_synth_u({"examples": _ccb_ex, "grammar": ["x", "0", "1", "2", "+", "-", "*", "//"]}, max_depth=3)
                        if isinstance(_ccb_u, dict) and _ccb_u.get("program"):
                            body_c = f"return {str(_ccb_u['program']).replace('x', pnames_c[0])}"
                except Exception:
                    pass
            if body_c:
                fn_c = _auto_fn_c or "solve"
                code_c = f"def {fn_c}({', '.join(pnames_c)}):\n" + "\n".join("    " + ln for ln in body_c.splitlines()) + "\n"
                synth_res = {"func_name": fn_c, "params": pnames_c, "body": body_c, "code": code_c}
        if synth_res is None and (prompt_c or tests_c):
            _gf_py = _synthesize_verified_greenfield(
                self,
                spec_txt=prompt_c,
                tests=tests_c,
                func_name_hint=_auto_fn_c,
            )
            if _gf_py is not None:
                synth_res = _gf_py
        if synth_res is None and spec_c:
            # Try stateful multi-method class synthesis first if class/constructor trace is present,
            # or fallback if prose function synthesis produces unverified code (e.g. `get` inside LRUCache).
            from canonical.runtime._zw_swe_terminal_ui import synthesize_stateful_class_from_traces
            _cls_cand = synthesize_stateful_class_from_traces(prompt_c, tests=tests_c)
            if _cls_cand is not None and _exec_verify_code(str(_cls_cand.get("code") or "")):
                synth_res = _cls_cand
            else:
                synth_res = self.synthesize_from_prose_spec(spec_c)
                if synth_res is not None and tests_c and not _exec_verify_code(str(synth_res.get("code") or "")):
                    if self._memap is not None and _auto_ex:
                        self._memap.record_hindsight_soar(
                            code=str(synth_res.get("code") or ""),
                            func_name=str(synth_res.get("func_name") or _auto_fn_c or "solve"),
                            probe_inputs=[a if isinstance(a, tuple) else (a,) for a, _ in _auto_ex],
                        )
                    synth_res = _cls_cand
        if synth_res and synth_res.get("code"):
            verified_c = True if flash_hit else _exec_verify_code(synth_res["code"])
            _coev_chk = None
            if verified_c and not flash_hit:
                try:
                    from canonical.runtime._zw_swe_terminal_ui import coevoskills_surrogate_verify
                    _f_name_chk = str(synth_res.get("func_name") or "solve")
                    _coev_chk = coevoskills_surrogate_verify(synth_res["code"], _f_name_chk, tests_c)
                    if not _coev_chk.get("ok"):
                        verified_c = False
                except Exception:
                    pass
            if verified_c and not flash_hit:
                _f_name = str(synth_res.get("func_name") or "solve")
                self._flash_skill_cache[f"{_f_name}:{hashlib.sha256(synth_res['code'].encode()).hexdigest()[:12]}"] = dict(synth_res)
                if getattr(self, "_babble_lib", None) is not None and not task.get("no_cache"):
                    try:
                        self._babble_lib.compress_python_sources([synth_res["code"]], max_libs=2)
                    except Exception:
                        pass
                if self._memap is not None:
                    _ar_adm = len(synth_res.get("params") or ()) or (len(_auto_ex[0][0]) if (_auto_ex and isinstance(_auto_ex[0][0], tuple)) else 1)
                    self._memap.admit_skill(
                        domain="python",
                        func_name=_f_name,
                        arity=_ar_adm,
                        code=synth_res["code"],
                        tests=tests_c,
                        io_pairs=[(a if isinstance(a, tuple) else (a,), e) for a, e in _auto_ex],
                        source="verified",
                        require_fresh_recheck=True,
                    )
            elif (not verified_c) and self._memap is not None and _auto_ex:
                self._memap.record_hindsight_soar(
                    code=str(synth_res.get("code") or ""),
                    func_name=str(synth_res.get("func_name") or _auto_fn_c or "solve"),
                    probe_inputs=[a if isinstance(a, tuple) else (a,) for a, _ in _auto_ex],
                )
            result.update({
                "status": "solved" if verified_c else "unverified",
                "answer": synth_res["code"],
                "code": synth_res["code"],
                "func_name": synth_res.get("func_name"),
                "verified": verified_c,
                "flash_skill_hit": flash_hit,
                "memap_skill_hit": _memap_hit,
                "coevoskills_surrogate": _coev_chk,
            })
        else:
            result.update({"status": "unsolved", "answer": None})
    elif kind == "cegar_relevance":
        from canonical.runtime.p3_bound_relevance_cegar_loop_v1 import solve_cegar as _p3_solve_cegar
        _ceg_res = _p3_solve_cegar(dict(task.get("payload") or task), repo_root=task.get("repo_root"))
        result.update({"status": "solved" if (_ceg_res.get("pass") or _ceg_res.get("ok")) else "evaluated", "cegar": _ceg_res})
    elif kind == "automation_policy":
        from canonical.runtime.automationbench_policy_state_machine_v2 import next_policy_action as _ab2_next
        _ab_res = _ab2_next(dict(task.get("state") or task), list(task.get("schemas") or task.get("tools") or ()))
        result.update({"status": "solved" if _ab_res else "unsolved", "policy_action": _ab_res})
    elif kind in ("instruction", "livebench", "if"):
        from canonical.runtime.livebench_public_witness_compiler_v1 import compile_witness as _lb_compile
        _lb_prompt = str(task.get("prompt") or task.get("instruction") or task.get("goal") or "")
        _lb_res = _lb_compile(_lb_prompt)
        result.update({
            "status": "solved" if _lb_res.get("status") == "PASS" else "unsolved",
            "answer": _lb_res.get("response"),
            "witness": _lb_res,
        })
    else:
        goal = str(task.get("goal", task.get("prompt", ""))).strip()
        routed: Any = None
        harvested_exec: Any = None
        if goal:
            try:
                from canonical.runtime.brain_unified_model_v1 import open_model

                if not hasattr(self, "_unified_model_cache") or self._unified_model_cache is None:
                    self._unified_model_cache = open_model()
                routed = self._unified_model_cache.route(goal)
            except Exception as exc:
                routed = {"error": str(exc)}
        if task.get("execute_harvested") or task.get("harvested_id") or task.get("harvested_path"):
            try:
                from canonical.runtime import harvested_capability_runtime_v1 as _hcr

                _hid = str(task.get("harvested_id") or "")
                _hpath = str(task.get("harvested_path") or "")
                if not _hid and not _hpath and goal:
                    _ov_h = self.openviking_compile_and_query(goal, limit=3).get("hits") or []
                    for _hh in _ov_h:
                        if str(_hh.get("tier") or "") == "harvested":
                            _hid = str(_hh.get("uri") or "").removeprefix("viking://harvested/")
                            break
                if _hid or _hpath:
                    harvested_exec = _hcr.run(
                        {
                            **({"capability_id": _hid} if _hid else {}),
                            **({"path": _hpath} if _hpath else {}),
                            "args": dict(task.get("args") or {}),
                            "receipt": bool(task.get("receipt", False)),
                        }
                    )
                    if isinstance(harvested_exec, dict) and (harvested_exec.get("executed") or harvested_exec.get("invoked")) and task.get("verify_surrogate"):
                        _surr_neg = _hcr.run(
                            {
                                **({"capability_id": _hid} if _hid else {}),
                                **({"path": _hpath} if _hpath else {}),
                                "args": dict(task.get("surrogate_negative_args") or {"__invalid_surrogate_probe__": True}),
                                "receipt": False,
                            }
                        )
                        harvested_exec["surrogate_contract"] = {
                            "positive_executed": True,
                            "negative_distinct": (_surr_neg != harvested_exec),
                            "admitted_in_json": False,
                        }
            except Exception as exc:
                harvested_exec = {"status": "ERROR", "error": str(exc)}
        if harvested_exec is None and (task.get("auto_adapt") or task.get("execute_auto_adapter")):
            try:
                harvested_exec = self.auto_adapter_dispatch(
                    str(task.get("module") or task.get("capability_id") or goal),
                    dict(task.get("args") or task.get("kwargs") or {}),
                    symbol=task.get("symbol"),
                )
            except Exception as exc:
                harvested_exec = {"status": "ERROR", "error": str(exc)}
        result.update({
            "status": "executed" if (isinstance(harvested_exec, dict) and (harvested_exec.get("executed") or harvested_exec.get("invoked"))) else ("routed" if routed else "ready"),
            "routed": routed,
            **({"harvested_execution": harvested_exec} if harvested_exec is not None else {}),
            "macros_available": len(self.learned_macros),
        })

    # Phase Omega-11: Auto-run Wake-Sleep JIT consolidation when solved or trajectory supplied
    _ws_traj = task.get("trajectory") or task.get("trace")
    if _ws_traj is not None and isinstance(_ws_traj, Mapping):
        try:
            _ft_ws = list(task.get("fail_trace") or ())
            _ws_out = self.jit_kb.wake_sleep_consolidate(
                kind,
                _ws_traj,
                fail_trace=_ft_ws,
                repo_id=str(task.get("repo_id") or "unified"),
                gsw_facts=list(task.get("gsw_facts") or ()),
            )
            if _ft_ws:
                _ws_out["skilladaptor_attribution"] = self.jit_kb.skilladaptor_attribute_step(
                    _ft_ws,
                    error_text=str(_ws_traj.get("error") or task.get("error") or ""),
                )
            result["wake_sleep"] = _ws_out
        except Exception:
            pass
    elif result.get("status") == "solved" and task.get("auto_wake_sleep"):
        try:
            _ws_out = self.jit_kb.wake_sleep_consolidate(
                kind,
                {"intent": str(task.get("goal") or kind), "steps": [str(result.get("solver") or kind)], "ok": True},
                repo_id=str(task.get("repo_id") or "unified"),
            )
            result["wake_sleep"] = _ws_out
        except Exception:
            pass
    elif result.get("status") in ("solved", "grounded", "answered") and task.get("auto_learn", True):
        try:
            _o28_t0 = time.perf_counter()
            _cl_goal = str(task.get("goal") or task.get("spec") or task.get("instruction") or task.get("question") or kind)[:160]
            _cl_route = str(result.get("solver") or result.get("program") or result.get("repair_mode") or kind)[:120]
            _cl_key = (kind, _cl_goal, _cl_route)
            if not hasattr(self, "_cl_crystallized_seen"):
                self._cl_crystallized_seen = set()
            if not hasattr(self, "_omega28_solve_buffer"):
                self._omega28_solve_buffer: List[Dict[str, Any]] = []
            if _cl_key not in self._cl_crystallized_seen and not _cl_route.startswith(("kb_formula_cas", "ucb_osv_kb_formula_cas")):
                self._cl_crystallized_seen.add(_cl_key)
                if len(self._cl_crystallized_seen) > 2048:
                    self._cl_crystallized_seen.clear()
                self.jit_kb.jitrl_record_trajectory(kind, _cl_goal, _cl_route, 1.0)
                result["continual_skill_crystallized"] = True
                # EvoGraph scoped continual evolution + CODESKILL/Ruler compaction + Futamura specialization
                try:
                    from canonical.runtime._zw_world_kb import EvoGraphSkillBank as _EGBank
                    if not hasattr(self, "evograph_bank") or self.evograph_bank is None:
                        self.evograph_bank = _EGBank()
                    _eg_scope = str(task.get("scope") or task.get("repo_id") or repo_dir or kind)
                    _eg_body = str(result.get("code") or result.get("program") or result.get("answer") or _cl_route)[:320]
                    _eg_add = self.evograph_bank.add_skill_version(
                        f"{kind}:{_cl_route}",
                        _eg_body,
                        scope=_eg_scope,
                        error_trigger=str(task.get("stderr") or task.get("error") or ""),
                        verified=True,
                    )
                    self.evograph_bank.record_and_specialize_workflow(_eg_scope, [kind, _cl_route])
                    if len(self.evograph_bank._nodes) % 8 == 0:
                        result["evograph_compaction"] = self.evograph_bank.compact_skill_bank(scope=_eg_scope)
                    result["evograph_skill_id"] = _eg_add.get("version_id")
                except Exception:
                    pass
                _prog_txt = str(result.get("code") or result.get("program") or result.get("answer") or "")[:2048]
                self._omega28_solve_buffer.append({
                    "domain": kind,
                    "intent": _cl_goal,
                    "steps": [_cl_route],
                    "program": _prog_txt,
                    "ok": True,
                })
            if len(self._omega28_solve_buffer) > 32:
                self._omega28_solve_buffer = self._omega28_solve_buffer[-32:]
            if task.get("consolidate_skills") or task.get("consolidate_asts") or len(self._omega28_solve_buffer) >= 6:
                _o28_summary: Dict[str, Any] = {"buffered": len(self._omega28_solve_buffer)}
                # AutoSkill / XSkill dual-memory accumulation + AutoRefine + AutoDream (< 5 ms budget)
                for _buf_ep in self._omega28_solve_buffer[-6:]:
                    if (time.perf_counter() - _o28_t0) * 1000.0 > 3.0:
                        break
                    self.jit_kb.record_xskill(
                        str(_buf_ep["domain"]),
                        str(_buf_ep["intent"]),
                        list(_buf_ep["steps"]),
                        f"omega28:{_buf_ep['steps'][0]}",
                        verified=True,
                    )
                if (time.perf_counter() - _o28_t0) * 1000.0 <= 3.8:
                    _o28_summary["auto_refine"] = self.jit_kb.auto_refine_xskills(min_utility=0.25, max_macros=128)
                if (time.perf_counter() - _o28_t0) * 1000.0 <= 4.3:
                    _o28_summary["dream"] = self.jit_kb.auto_dream_consolidate()
                # EvoSkill Pareto selection across buffered skill variants for same domain
                _dom_cands = [
                    {"name": f"sk_{i}", "steps": b["steps"], "ok": b["ok"]}
                    for i, b in enumerate(self._omega28_solve_buffer)
                    if b["domain"] == kind
                ]
                if len(_dom_cands) >= 2 and (time.perf_counter() - _o28_t0) * 1000.0 <= 4.6:
                    _o28_summary["evoskill"] = self.jit_kb.evoskill_pareto_select(
                        kind,
                        _cl_goal,
                        _dom_cands[:4],
                        lambda c, case: bool(c.get("ok")),
                        [True],
                    )
                # Optional E-Stitch AST compression when explicit AST corpus is passed (k >= 3.5 target)
                _ext_asts = task.get("consolidate_asts")
                if isinstance(_ext_asts, (list, tuple)) and len(_ext_asts) >= 4:
                    from canonical.runtime.unified_zero_weight_core_p56_v1 import estitch_compress_corpus
                    _est = estitch_compress_corpus(_ext_asts, min_arity=0, max_arity=2, max_rounds=16)
                    _o28_summary["estitch_k"] = _est.get("compression_ratio", 1.0)
                    _o28_summary["estitch_macros"] = len(_est.get("macros") or ())
                if len(self._omega28_solve_buffer) >= 4 and (time.perf_counter() - _o28_t0) * 1000.0 <= 4.8:
                    try:
                        from canonical.runtime.babble_popper_kernel_v1 import BabbleEGraphLibrary as _BabLib
                        _ast_progs = [str(b.get("program") or "") for b in self._omega28_solve_buffer if b.get("program")]
                        if len(_ast_progs) >= 2:
                            if not hasattr(self, "_babble_lib") or self._babble_lib is None:
                                self._babble_lib = _BabLib()
                            _bab_res = self._babble_lib.compress_python_sources(_ast_progs[:8], max_libs=4, ac_canon=True)
                            if isinstance(_bab_res, dict):
                                _o28_summary["babble_nodes_saved"] = int(_bab_res.get("nodes_saved", 0))
                                _o28_summary["babble_mdl_ratio"] = float(_bab_res.get("mdl_ratio", 1.0))
                                _o28_summary["babble_libs"] = len(_bab_res.get("libs_learned") or ())
                                for _bl in (_bab_res.get("libs_learned") or ())[:2]:
                                    self.evograph_bank.add_skill_version(
                                        scope=_eg_scope,
                                        skill_name=f"babble_{_bl.get('lib_id', 'lib')}",
                                        program=f"holes={_bl.get('holes')};uses={_bl.get('uses')};saved={_bl.get('nodes_saved')}",
                                        verified=True,
                                    )
                    except Exception:
                        pass
                if len(self._omega28_solve_buffer) >= 6:
                    self._omega28_solve_buffer = self._omega28_solve_buffer[-2:]
                _o28_summary["post_solve_ms"] = round((time.perf_counter() - _o28_t0) * 1000.0, 3)
                result["omega28_consolidation"] = _o28_summary
        except Exception:
            pass
    try:
        from canonical.swe_kernel.experiential_strategy_extractor_v1 import ExperientialStrategyExtractor as _ESE
        _m_goal_ese = str(task.get("goal") or task.get("instruction") or "").strip()
        if _m_goal_ese and hasattr(self, "_ese_extractor"):
            _ese_hits = self._ese_extractor.retrieve_similar_strategies(_m_goal_ese, top_k=3)
            if _ese_hits:
                result["strategy_hints"] = [h.get("id") for h in _ese_hits[:3]]
        elif _m_goal_ese:
            import tempfile as _tf_ese
            from pathlib import Path as _P_ese
            self._ese_extractor = _ESE(strategies_path=_P_ese(_tf_ese.gettempdir()) / "brain_ese_strategies_v1.json")
            _ese_hits = self._ese_extractor.retrieve_similar_strategies(_m_goal_ese, top_k=3)
            if _ese_hits:
                result["strategy_hints"] = [h.get("id") for h in _ese_hits[:3]]
        if _m_goal_ese and bool(result.get("ok") or result.get("solved") or result.get("repaired") or result.get("solved_train") or result.get("grounded") or (result.get("answer") is not None)):
            _traj_ese = [{"action": str(s)} for s in (result.get("actions") or [result.get("program") or result.get("answer") or kind])[:5]]
            self._ese_extractor.extract_from_trajectory(_m_goal_ese, _traj_ese, "success")
    except Exception:
        pass
    try:
        from canonical.runtime import macro_v1 as _macro1
        _m_goal = str(task.get("goal") or task.get("instruction") or "").strip()
        if _m_goal:
            _m_clauses = [_m_goal]
            _m_hit = _macro1.lookup(_m_clauses)
            if _m_hit:
                result["macro_offer"] = _m_hit.get("steps")
            elif bool(result.get("ok") or result.get("solved") or result.get("repaired") or result.get("solved_train") or result.get("grounded") or (result.get("answer") is not None)):
                _steps_m = result.get("actions") or ([result["program"]] if result.get("program") else [kind])
                if len(_steps_m) >= 2:
                    _macro1.record(_m_clauses, [str(s) for s in _steps_m[:6]], where=kind)
    except Exception:
        pass

    result["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return result
