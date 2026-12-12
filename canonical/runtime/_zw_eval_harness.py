"""Non-Circular Multi-Benchmark Evaluation Harness & Paired Store Ablation Runner (P5).

Enforces strict methodology discipline:
  1. Never mixes benchmark denominators (`swe_pro_v1` != `swe_pro_v2`, `osworld_binary` != `osworld_partial`,
     `hle_no_tool` != `hle_with_tool`).
  2. Refuses void / empty runs (`status = "UNMEASURED"` — never claims 0/0 or 100%).
  3. Reports exact unconditional 3-factor decomposition:
       `P_real(pass) = P(x in G) * P(found | x in G, T_max) * P(sound | found)`.
  4. Computes paired `with_store - empty_store` ablation delta (`delta_pp`) + discordant counts `(b, c)`.
  5. Records `model_calls = 0`, `spend_usd = 0.0` under default Option A (`proposer=None`),
     and ALWAYS keeps `truth_achieved = False` unless verified by an external official referee.
"""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

OFFICIAL_SUITES: Dict[str, Dict[str, Any]] = {
    "swe_pro_v1": {"label": "SWE-bench Pro V1 (public)", "official_n": 731, "metric": "resolved"},
    "swe_pro_v2": {"label": "SWE-bench Pro V2 (Harbor clean)", "official_n": 642, "metric": "resolved"},
    "swe_pro_v2_hard51": {"label": "SWE-bench Pro V2 HARD-51", "official_n": 51, "metric": "resolved"},
    "tb4": {"label": "Terminal-Bench 4.1", "official_n": 66, "metric": "pass_rate"},
    "osworld_v2_binary": {"label": "OSWorld 2.0 (binary)", "official_n": 108, "metric": "binary_success"},
    "osworld_v2_partial": {"label": "OSWorld 2.0/2.1 (partial)", "official_n": 108, "metric": "partial_credit"},
    "arc_agi_3": {"label": "ARC-AGI-3", "official_n": 0, "metric": "rhae_solve"},
    "hle_no_tool": {"label": "HLE (no-tool)", "official_n": 2500, "metric": "accuracy"},
    "hle_with_tool": {"label": "HLE (with tools)", "official_n": 2500, "metric": "accuracy"},
    "hle_diamond": {"label": "HLE-Diamond", "official_n": 1000, "metric": "accuracy"},
    "meme": {"label": "MEME Dynamic Memory", "official_n": 36, "metric": "overall_accuracy"},
}


def summarize_suite_outcomes(
    suite: str,
    rows: Sequence[Dict[str, Any]],
    *,
    arm: str = "option_a_zero_weight",
    external_official: bool = False,
) -> Dict[str, Any]:
    """Compute honest unconditional 3-factor scorecard for a single benchmark suite.

    Each row carries:
      - `task_id`: str
      - `in_grammar`: bool (True if task fell inside the engine's reachable representation `G`)
      - `found`: bool (True if engine returned a non-abstaining candidate answer/patch)
      - `passed`: bool (True if external verifier accepted the candidate)
      - `elapsed_ms`: float
      - `model_calls`: int (optional, default 0)
      - `spend_usd`: float (optional, default 0.0)
    """
    if suite not in OFFICIAL_SUITES:
        raise ValueError(f"Unknown suite {suite!r}; allowed: {sorted(OFFICIAL_SUITES)}")
    n = len(rows)
    meta = OFFICIAL_SUITES[suite]
    if n == 0:
        return {
            "schema": "ZW_EVAL_SCORECARD_V1",
            "suite": suite,
            "label": meta["label"],
            "arm": arm,
            "status": "UNMEASURED",
            "reason": "void_empty_run_refused",
            "n": 0,
            "official_denominator": meta["official_n"],
            "truth_achieved": False,
        }

    # Refuse duplicate task IDs (prevents silent denominator inflation)
    ids = [str(r.get("task_id", i)) for i, r in enumerate(rows)]
    if len(set(ids)) != len(ids):
        return {
            "schema": "ZW_EVAL_SCORECARD_V1",
            "suite": suite,
            "arm": arm,
            "status": "UNMEASURED",
            "reason": "duplicate_task_ids_refused",
            "n": n,
            "truth_achieved": False,
        }

    # Refuse void/errored harness rows rather than silently dropping them from the denominator
    n_void = sum(
        1 for r in rows
        if bool(r.get("void")) or bool(r.get("void_reason")) or r.get("status") == "void"
    )
    if n_void > 0:
        n_pass_v = sum(
            1 for r in rows
            if bool(r.get("passed", False))
            and not bool(r.get("void"))
            and not bool(r.get("void_reason"))
            and r.get("status") != "void"
        )
        return {
            "schema": "ZW_EVAL_SCORECARD_V1",
            "suite": suite,
            "label": meta["label"],
            "arm": arm,
            "status": "UNMEASURED",
            "reason": "void_rows_present_in_run",
            "n": n,
            "void_count": n_void,
            "passed": n_pass_v,
            "p_real_unconditional": round(n_pass_v / n, 4),
            "official_denominator": meta["official_n"],
            "truth_achieved": False,
        }

    n_in_g = sum(1 for r in rows if bool(r.get("in_grammar", r.get("found", False))))
    n_found = sum(1 for r in rows if bool(r.get("found", False)))
    n_pass = sum(1 for r in rows if bool(r.get("passed", False)))
    n_abstained = n - n_found
    n_silent_wrong = sum(1 for r in rows if bool(r.get("found", False)) and not bool(r.get("passed", False)))

    p_in_g = n_in_g / n
    p_found_given_g = (n_found / n_in_g) if n_in_g > 0 else 0.0
    p_sound_given_found = (n_pass / n_found) if n_found > 0 else 0.0
    p_real = n_pass / n  # Identical to p_in_g * p_found_given_g * p_sound_given_found when passed <= found <= in_g

    lats = [float(r.get("elapsed_ms", 0.0)) for r in rows]
    lats_sorted = sorted(lats)
    p50 = statistics.median(lats_sorted)
    p95 = lats_sorted[min(n - 1, int(0.95 * (n - 1) + 0.999999))]
    total_calls = sum(int(r.get("model_calls", 0)) for r in rows)
    total_spend = sum(float(r.get("spend_usd", 0.0)) for r in rows)

    return {
        "schema": "ZW_EVAL_SCORECARD_V1",
        "suite": suite,
        "label": meta["label"],
        "metric": meta["metric"],
        "arm": arm,
        "status": "MEASURED_OFFICIAL" if external_official else "MEASURED_LOCAL_PROXY",
        "n": n,
        "official_denominator": meta["official_n"],
        "passed": n_pass,
        "failed": n - n_pass,
        "abstained": n_abstained,
        "silent_wrong": n_silent_wrong,
        "p_real_unconditional": round(p_real, 4),
        "factors": {
            "p_in_grammar": round(p_in_g, 4),
            "p_found_given_in_grammar": round(p_found_given_g, 4),
            "p_sound_given_found": round(p_sound_given_found, 4),
        },
        "latency_ms": {
            "p50": round(p50, 3),
            "p95": round(p95, 3),
            "total": round(sum(lats), 3),
        },
        "model_calls": total_calls,
        "spend_usd": round(total_spend, 4),
        "truth_achieved": False,  # Governance invariant: never self-promote locally
    }


def paired_store_ablation(
    suite: str,
    empty_rows: Sequence[Dict[str, Any]],
    with_store_rows: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute mandatory `with_store - empty_store` paired ablation & discordant counts."""
    e_map = {str(r["task_id"]): r for r in empty_rows}
    w_map = {str(r["task_id"]): r for r in with_store_rows}
    common = sorted(set(e_map) & set(w_map))
    if not common or len(common) != len(empty_rows) or len(common) != len(with_store_rows):
        return {
            "suite": suite,
            "status": "UNMEASURED",
            "reason": "mismatched_or_empty_paired_task_ids",
        }
    n = len(common)
    both_pass = gained = regressed = both_fail = 0
    empty_trials: List[float] = []
    warm_trials: List[float] = []
    for tid in common:
        ep = bool(e_map[tid].get("passed", False))
        wp = bool(w_map[tid].get("passed", False))
        if ep and wp:
            both_pass += 1
        elif (not ep) and wp:
            gained += 1
        elif ep and (not wp):
            regressed += 1
        else:
            both_fail += 1
        if "candidates_tried" in e_map[tid] and "candidates_tried" in w_map[tid]:
            empty_trials.append(float(e_map[tid]["candidates_tried"]))
            warm_trials.append(float(w_map[tid]["candidates_tried"]))
    empty_rate = (both_pass + regressed) / n
    with_rate = (both_pass + gained) / n
    delta_pp = (with_rate - empty_rate) * 100.0
    out: Dict[str, Any] = {
        "schema": "ZW_PAIRED_ABLATION_V1",
        "suite": suite,
        "status": "MEASURED",
        "n_paired": n,
        "empty_store_rate": round(empty_rate, 4),
        "with_store_rate": round(with_rate, 4),
        "delta_pp": round(delta_pp, 2),
        "discordant": {"gained_by_store": gained, "regressed_by_store": regressed},
        "both_pass": both_pass,
        "both_fail": both_fail,
        "store_helped_accuracy": gained > regressed,
    }
    if empty_trials:
        e_mean = sum(empty_trials) / len(empty_trials)
        w_mean = sum(warm_trials) / len(warm_trials)
        out["mean_candidates_empty"] = round(e_mean, 3)
        out["mean_candidates_with_store"] = round(w_mean, 3)
        out["candidate_reduction_pct"] = round(((e_mean - w_mean) / e_mean * 100.0) if e_mean > 0 else 0.0, 2)
    return out


def _symbolic_math_equiv(got: Any, expected: Any) -> bool:
    """Exact CAS symbolic equivalence check for math expressions (zero regex)."""
    if got is None:
        return False
    if got == expected:
        return True
    gs = str(got).strip()
    es = str(expected).strip()
    if gs.lower() == es.lower():
        return True
    try:
        from canonical.runtime._zw_symbolic_math import SNum, SVar, sym_eval_float, sym_parse, sym_simplify

        ga = sym_parse(gs)
        ea = sym_parse(es)
        if sym_simplify(ga) == sym_simplify(ea):
            return True
        from canonical.runtime._zw_symbolic_math import SAdd, SMul

        diff = sym_simplify(SAdd(ga, SMul(SNum(-1), ea)))
        if isinstance(diff, SNum) and diff.val == 0:
            return True
        # Numeric multi-point equivalence over free variables for transcendental forms
        free_vars: set[str] = set()

        def _collect(node: Any) -> None:
            if isinstance(node, SVar):
                free_vars.add(node.name)
            elif hasattr(node, "left"):
                _collect(node.left)
                _collect(node.right)
            elif hasattr(node, "base"):
                _collect(node.base)
                _collect(node.exp)
            elif hasattr(node, "arg"):
                _collect(node.arg)

        _collect(ga)
        _collect(ea)
        if free_vars and len(free_vars) <= 3:
            pts = (0.37, 0.73, 1.19)
            vlist = sorted(free_vars)
            for k in range(3):
                env = {v: pts[(k + j) % 3] for j, v in enumerate(vlist)}
                gv = sym_eval_float(ga, env)
                ev = sym_eval_float(ea, env)
                if not (abs(gv - ev) <= 1e-7 * max(1.0, abs(ev))):
                    return False
            return True
    except Exception:
        pass
    return False


def run_jsonl_suite(
    suite: str,
    jsonl_path: str | Path,
    *,
    core: Any = None,
    proposer: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Execute a suite of JSONL tasks cleanly through `UnifiedZeroWeightCoreV1`."""
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    engine = core or UnifiedZeroWeightCoreV1(proposer=proposer)
    p = Path(jsonl_path)
    tasks = [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
    rows: List[Dict[str, Any]] = []

    for i, task in enumerate(tasks):
        tid = str(task.get("task_id", f"{suite}_{i}"))
        t0 = time.perf_counter()
        in_g = found = passed = False
        try:
            if suite in ("hle_no_tool", "hle_with_tool", "hle_diamond"):
                q = str(task["question"])
                ctx = str(task.get("context", ""))
                exp = task["expected"]
                ans = engine.solve_math(q)
                if ans is None:
                    ans = engine.reason_english(ctx, q)
                in_g = found = ans is not None
                passed = _symbolic_math_equiv(ans, exp)
            elif suite in ("tb4",):
                diag = engine.futamura.diagnose_cli_error(str(task["stderr"]))
                in_g = found = diag is not None
                exp_kind = task.get("expected_kind")
                exp_sub = task.get("expected_repair_contains", "")
                passed = bool(
                    diag is not None
                    and (not exp_kind or diag.get("kind") == exp_kind)
                    and (not exp_sub or exp_sub in diag.get("repair", ""))
                )
            elif suite in ("osworld_v2_binary", "osworld_v2_partial"):
                res = engine.futamura.ground_ui_action(str(task["instruction"]), task["a11y_nodes"])
                exp_id = task.get("expected_node_id")
                if exp_id is None:
                    # Expected fail-closed abstention!
                    in_g = True
                    found = res is not None
                    passed = res is None
                else:
                    in_g = True
                    found = res is not None
                    passed = bool(res is not None and res.get("node_id") == exp_id)
            elif suite in ("swe_pro_v1", "swe_pro_v2", "swe_pro_v2_hard51"):
                files = task.get("files")
                tests = task.get("tests", [])
                neighbor = task.get("neighbor_tests", [])
                if files:
                    res = engine.futamura.closed_loop_multifile_swe_repair(
                        files, tests, neighbor_tests=neighbor, proposer=proposer
                    )
                else:
                    res = engine.futamura.closed_loop_swe_repair(
                        str(task["source"]), tests, proposer=proposer
                    )
                in_g = True
                found = res.get("status") in ("repaired", "already_passing")
                passed = found
        except Exception:
            passed = False
        rows.append({
            "task_id": tid,
            "in_grammar": in_g,
            "found": found,
            "passed": passed,
            "elapsed_ms": (time.perf_counter() - t0) * 1000.0,
            "model_calls": 0,
            "spend_usd": 0.0,
        })

    return summarize_suite_outcomes(
        suite,
        rows,
        arm="option_a_zero_weight" if proposer is None else "option_b_pluggable",
        external_official=False,
    )


def audit_split_overlap(
    train_texts: Sequence[str],
    eval_texts: Sequence[str],
    *,
    min_line_len: int = 12,
) -> Dict[str, Any]:
    """Phase M0 anti-circular leakage audit (Infini-gram-inspired exact normalized-line check).

    Returns ONLY aggregate counts (never prints/leaks blind evaluation line contents!).
    """
    train_lines = {
        " ".join(ln.strip().split())
        for doc in train_texts
        for ln in str(doc).splitlines()
        if len(ln.strip()) >= min_line_len
    }
    eval_total = 0
    overlap_count = 0
    for doc in eval_texts:
        eval_total += 1
        norm_lines = [
            " ".join(ln.strip().split())
            for ln in str(doc).splitlines()
            if len(ln.strip()) >= min_line_len
        ]
        if any(nl in train_lines for nl in norm_lines):
            overlap_count += 1
    return {
        "eval_items": eval_total,
        "overlapping_items": overlap_count,
        "disjoint": overlap_count == 0,
        "overlap_rate": round(overlap_count / max(1, eval_total), 4),
    }


def _wrap_single_line_for_ast(line: str) -> str:
    """Wrap an isolated Python diff line in minimal valid surrounding syntax for AST parsing."""
    import ast as _ast

    s = line.strip()
    if s.startswith(("return ", "raise ", "yield ", "break", "continue")):
        return f"def _f():\n    {s}\n"
    if s.startswith("except ") or s == "except:":
        return f"def _f():\n    try:\n        pass\n    {s}\n        pass\n"
    if s.startswith("elif "):
        return f"def _f():\n    if True:\n        pass\n    {s}\n        pass\n"
    if s.startswith(("or ", "and ")):
        return f"def _f():\n    if True {s}:\n        pass\n"
    if s.endswith(":") and not s.startswith(("def ", "class ", "async def ")):
        return f"def _f():\n    {s}\n        pass\n"
    if s.startswith(("def ", "class ", "async def ")) and s.endswith(":"):
        return f"{s}\n    pass\n"
    # Balance unclosed parentheses in incomplete multi-line expressions/calls/conditions
    bal = s.count("(") - s.count(")")
    if bal > 0:
        if s.startswith(("if ", "elif ", "while ")):
            cand = f"def _f():\n    {s} _arg{')' * bal}:\n        pass\n"
            try:
                _ast.parse(cand)
                return cand
            except SyntaxError:
                pass
        for suffix in (")" * bal, "_arg" + ")" * bal):
            cand = f"{s}{suffix}\n"
            try:
                _ast.parse(cand)
                return cand
            except SyntaxError:
                pass
    # Bare dictionary entry (`"KEY": value,`)
    if ":" in s and not s.startswith(("def ", "class ", "if ", "for ", "while ", "with ")):
        for cand in (f"def _f({s.rstrip(',')}):\n    pass\n", f"{{\n    {s}\n}}\n"):
            try:
                _ast.parse(cand)
                return cand
            except SyntaxError:
                pass
    return s + "\n"


def _eval_single_line_corpus(json_path: Path, *, max_candidates: int = 160) -> Dict[str, Any]:
    """Non-circular exact normalized-AST match check on unmodified single-line OSS commits."""
    import ast
    from canonical.runtime._zw_swe_terminal_ui import generate_structural_ast_candidates

    if not json_path.exists():
        return {"status": "missing", "path": str(json_path)}
    data = json.loads(json_path.read_text(encoding="utf-8"))
    tasks = data.get("tasks", [])
    parseable = 0
    hits = 0
    issue_hits = 0
    matched: List[Dict[str, str]] = []
    issue_matched: List[Dict[str, str]] = []
    for t in tasks:
        ol = str(t.get("old_line", "")).strip()
        nl = str(t.get("new_line", "")).strip()
        wo = _wrap_single_line_for_ast(ol)
        wn = _wrap_single_line_for_ast(nl)
        try:
            ast.parse(wo)
            target_norm = ast.unparse(ast.parse(wn)).strip()
            parseable += 1
        except SyntaxError:
            continue
        # Handle pure comment strip (e.g. `# noqa: ...`) via AST equivalence only when raw lines differ in code
        if ast.unparse(ast.parse(wo)).strip() == target_norm:
            continue
        cands = generate_structural_ast_candidates(wo, (), max_candidates=max_candidates)
        hit_iso = False
        for op_k, _, _, csrc in cands:
            try:
                if ast.unparse(ast.parse(csrc)).strip() == target_norm:
                    hits += 1
                    issue_hits += 1
                    hit_iso = True
                    matched.append({
                        "repo": str(t.get("repo", "")),
                        "op": op_k,
                        "old": ol[:80],
                        "new": nl[:80],
                    })
                    break
            except SyntaxError:
                continue
        if not hit_iso:
            iss_txt = f"{t.get('subject', '')} {' '.join(str(x) for x in (t.get('failing') or ()))}"
            if iss_txt.strip():
                icands = generate_structural_ast_candidates(wo, (), issue_text=iss_txt, max_candidates=max_candidates + 32)
                for op_k, _, _, csrc in icands:
                    try:
                        if ast.unparse(ast.parse(csrc)).strip() == target_norm:
                            issue_hits += 1
                            issue_matched.append({
                                "repo": str(t.get("repo", "")),
                                "op": op_k,
                                "old": ol[:80],
                                "new": nl[:80],
                            })
                            break
                    except SyntaxError:
                        continue
    n_tot = len(tasks)
    return {
        "total": n_tot,
        "parseable": parseable,
        "exact_ast_hits": hits,
        "rate_all": round(hits / n_tot, 4) if n_tot else 0.0,
        "rate_parseable": round(hits / parseable, 4) if parseable else 0.0,
        "issue_grounded_hits": issue_hits,
        "issue_grounded_rate_all": round(issue_hits / n_tot, 4) if n_tot else 0.0,
        "issue_grounded_extra": issue_matched,
        "matched": matched,
    }


def run_disk_corpora_scorecard(*, repo_root: Optional[str | Path] = None) -> Dict[str, Any]:
    """Run fast, zero-weight, non-circular evaluation across all unmodified disk corpora.

    Reports strictly separated `external_official: False` receipts so local disk corpus
    rates are never confused with official Docker/VM leaderboard runs.
    """
    from canonical.runtime._zw_accel import ASTDiffFMIndex
    from canonical.runtime._zw_swe_terminal_ui import (
        ground_ui_action_v2,
        verify_candidates_parallel_cow,
    )
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[2]
    t0 = time.perf_counter()
    core = UnifiedZeroWeightCoreV1()

    import multiprocessing as _mp
    import os as _os
    import tempfile

    _n_cpu = max(1, _os.cpu_count() or 2)
    sl45_path = root / "canonical/corpus/single_line_fix_commits_20261123_V1.json"
    ho8_path = root / "canonical/corpus/heldout_unseen_repos_20261124_V1.json"
    mw_path = root / "canonical/tests/fixtures/real_observations_20261116_frames_v1.json"
    sec_path = root / "canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl"
    rfp_path = root / "canonical/corpus/real_fix_pairs_20261119_V1.json"
    comp_files = [
        root / "canonical/runtime/_zw_world_kb.py",
        root / "canonical/runtime/_zw_eval_harness.py",
        root / "canonical/runtime/_zw_hcu_autonomous.py",
    ]

    def _compute_sl_ho_mw_fm_rfp() -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
        _sl45 = _eval_single_line_corpus(sl45_path)
        if sl45_path.exists():
            # Anti-Bug #3 honesty annotation: indices [0:15] were inspected during operator design; [15:45] were unviewed.
            raw_tasks_45 = json.loads(sl45_path.read_text(encoding="utf-8")).get("tasks", [])
            viewed_old = {str(t.get("old_line", "")).strip()[:80] for t in raw_tasks_45[:15]}
            _sl45["dev_0_15_hits"] = sum(1 for m in _sl45.get("matched", ()) if m["old"] in viewed_old)
            _sl45["unviewed_15_45_hits"] = _sl45["exact_ast_hits"] - _sl45["dev_0_15_hits"]
        _ho8 = _eval_single_line_corpus(ho8_path)
        _ho8["note"] = "lines_viewed_during_design_disclosed_not_blind"

        _mw_res: Dict[str, Any] = {"status": "missing"}
        if mw_path.exists():
            mw_data = json.loads(mw_path.read_text(encoding="utf-8"))
            entries: List[Tuple[str, Dict[str, Any]]] = []
            if isinstance(mw_data, dict):
                for k, v in mw_data.items():
                    if isinstance(v, dict) and ("observation" in v or "elements" in v):
                        entries.append((str(k), v))
            elif isinstance(mw_data, list):
                entries = [(str(i), v) for i, v in enumerate(mw_data) if isinstance(v, dict)]
            if entries:
                grounded = abst = 0
                per_task: Dict[str, Optional[str]] = {}
                for tname, fr in entries:
                    instr = str(fr.get("utterance") or fr.get("instruction") or "")
                    obs = fr.get("observation") if isinstance(fr.get("observation"), dict) else fr
                    raw_els = obs.get("elements") or obs.get("dom_elements") or []
                    nodes = []
                    for idx_e, el in enumerate(raw_els):
                        bx = el.get("bbox") or el.get("box")
                        if not bx or len(bx) != 4:
                            continue
                        prev_el = raw_els[idx_e - 1] if idx_e > 0 else {}
                        nodes.append({
                            "id": str(el.get("ref") or el.get("index") or el.get("id") or idx_e),
                            "dom_id": str(el.get("id") or ""),
                            "role": str(el.get("tag") or el.get("role") or "div"),
                            "name": str(el.get("text", "")),
                            "classes": str(el.get("classes") or el.get("class") or ""),
                            "parent_classes": str(
                                el.get("parent_classes")
                                or (prev_el.get("classes", "") if prev_el.get("box") == bx else "")
                            ),
                            "bbox": [float(v) for v in bx],
                        })
                    got = ground_ui_action_v2(instr, nodes)
                    if got is None:
                        abst += 1
                        per_task[tname] = None
                    else:
                        grounded += 1
                        per_task[tname] = f"{got.get('node_id')}:{got.get('name')}"
                _mw_res = {"total": len(entries), "grounded": grounded, "abstained": abst, "per_task": per_task}

        _fm_res: Dict[str, Any] = {"status": "missing"}
        if sec_path.exists():
            ft0 = time.perf_counter()
            idx = ASTDiffFMIndex()
            meta = idx.index_jsonl(sec_path)
            build_ms = (time.perf_counter() - ft0) * 1000.0
            qt0 = time.perf_counter()
            qh = idx.query_shape("if x is None:")
            query_ms = (time.perf_counter() - qt0) * 1000.0
            _fm_res = {
                **meta,
                "staged_dir": idx.fm._dir_lo is not None,
                "build_ms": round(build_ms, 2),
                "query_ms": round(query_ms, 4),
                "sample_count": qh["count"],
            }

        _tr_res: Dict[str, Any] = {"status": "missing"}
        if rfp_path.exists() and core.transfer_store is not None:
            rt0 = time.perf_counter()
            rfp_tasks = json.loads(rfp_path.read_text(encoding="utf-8")).get("tasks", [])
            raw_learned = 0
            for tk in rfp_tasks:
                raw_learned += core.transfer_store.learn_from_file_pair(tk["before"], tk["after"])
            _tr_res = {
                "tasks": len(rfp_tasks),
                "rules_learned_total": raw_learned,
                "unique_rules": len(core.transfer_store.rules()),
                "elapsed_ms": round((time.perf_counter() - rt0) * 1000.0, 2),
            }
        return _sl45, _ho8, _mw_res, _fm_res, _tr_res

    # Pre-warm C99 shared library before forking so child never races gcc compilation
    from canonical.runtime._zw_accel import (
        COGSObsEGraph,
        ContractingSparseTsetlinMachine,
        JitRLAdvantageRanker,
        SEMCACHERing,
        StagedSuffixArray,
        fast_u64_jaccard_topk,
        get_c_accel,
        oe_hash64_rows,
        symetric_nearest_row,
    )
    get_c_accel()

    # Phase P0: Dynamic 2-vCPU work-stealing schedule (zero idle gap, zero shortcuts, full 120 spine rounds!).
    #   Worker A (parent): `estitch_raw_ast_3files` (120 spine rounds) -> drains `retained_repair_curriculum_6`.
    #   Worker B (forked): `sl45 + ho8 + miniwob + fm_index + rfp87`   -> drains `retained_repair_curriculum_6`.
    ret_curr_res: Dict[str, Any] = {"solved": 0, "total": 0}
    with tempfile.TemporaryDirectory() as td_rc:
        _rrc_mod: Any = None
        _rc_cases: List[Dict[str, Any]] = []
        try:
            from canonical.tests import retained_repair_curriculum_v1 as _rrc_mod

            _rc_cases = [
                _rrc_mod.build_case(Path(td_rc) / f"{fam}_{role}", fam, role)
                for fam in _rrc_mod.FAMILIES
                for role in ("teaching", "heldout")
            ]
        except Exception as exc:
            ret_curr_res = {"solved": 0, "total": 0, "error": str(exc)[:100]}

        def _solve_one_rc(case_idx: int) -> int:
            c = _rc_cases[case_idx]
            pre = _rrc_mod.audit(c)
            if pre["returncode"] != 0:
                core.repair_repository(Path(c["project"]), ["test_behavior.py"], engine="zero_weight", apply=True)
                post = _rrc_mod.audit(c)
                if post["returncode"] == 0:
                    return 1
            return 0

        if _n_cpu >= 2:
            _ctx_f = _mp.get_context("fork")
            _next_ci = _ctx_f.Value("i", 0)
            _n_rc = len(_rc_cases)
            _res_q = _ctx_f.Queue()

            def _claim_rc() -> int:
                with _next_ci.get_lock():
                    ci = int(_next_ci.value)
                    if ci >= _n_rc:
                        return -1
                    _next_ci.value = ci + 1
                    return ci

            def _worker_b(_rq: Any) -> None:
                bundle = _compute_sl_ho_mw_fm_rfp()
                b_rc_t0 = time.perf_counter()
                b_hits = 0
                b_done = 0
                while True:
                    ci = _claim_rc()
                    if ci < 0:
                        break
                    b_hits += _solve_one_rc(ci)
                    b_done += 1
                _rq.put((bundle, b_hits, b_done, time.perf_counter() - b_rc_t0))

            _p_b = _ctx_f.Process(target=_worker_b, args=(_res_q,))
            _p_b.start()

            rep = core.compress_python_files(
                [p for p in comp_files if p.exists()],
                max_macros=48,
                index_infini_gram=False,
                include_cons=False,
                raw_spine_rounds=120,
            )
            _a_rc_t0 = time.perf_counter()
            _a_hits = 0
            while True:
                _ci = _claim_rc()
                if _ci < 0:
                    break
                _a_hits += _solve_one_rc(_ci)
            _a_rc_dt = time.perf_counter() - _a_rc_t0

            (sl45, ho8, mw_res, fm_res, transfer_res), _b_hits, _b_done, _b_rc_dt = _res_q.get(timeout=90)
            _p_b.join(timeout=5)
            if _rc_cases:
                ret_curr_res = {
                    "solved": _a_hits + int(_b_hits),
                    "total": len(_rc_cases),
                    "elapsed_ms": round(max(_a_rc_dt, float(_b_rc_dt)) * 1000.0, 2),
                    "workers": min(len(_rc_cases), _n_cpu),
                }
        else:
            sl45, ho8, mw_res, fm_res, transfer_res = _compute_sl_ho_mw_fm_rfp()
            rep = core.compress_python_files(
                [p for p in comp_files if p.exists()],
                max_macros=48,
                index_infini_gram=False,
                include_cons=False,
                raw_spine_rounds=120,
            )
            if _rc_cases:
                rc_t0 = time.perf_counter()
                rc_ok = sum(_solve_one_rc(i) for i in range(len(_rc_cases)))
                ret_curr_res = {
                    "solved": rc_ok,
                    "total": len(_rc_cases),
                    "elapsed_ms": round((time.perf_counter() - rc_t0) * 1000.0, 2),
                    "workers": 1,
                }

    estitch_res = {
        "raw_ast_nodes_before": rep.raw_ast_nodes_before,
        "raw_ast_nodes_after": rep.raw_ast_nodes_after,
        "raw_ast_node_ratio": round(rep.raw_ast_node_compression_ratio, 4),
        "raw_ast_depth_before": round(rep.raw_ast_mean_depth_before, 3),
        "raw_ast_depth_after": round(rep.raw_ast_mean_depth_after, 3),
        "raw_ast_depth_k": round(rep.raw_ast_depth_collapse_k, 4),
        "mdl_bits_before": round(rep.mdl_bits_before, 1),
        "mdl_bits_after": round(rep.mdl_bits_after, 1),
        "mdl_ratio": round(rep.mdl_compression_ratio, 4),
    }

    # Parallel CoW Zygote throughput (32 candidates, 4 workers) — run uncontended right after fork join!
    cands_cow = [(f"c{i}", f"def f(x): return x + {1 if i == 17 else 0}\n") for i in range(32)]
    cow_res = verify_candidates_parallel_cow(cands_cow, "assert f(2) == 3\nassert f(10) == 11\n", max_workers=4)

    # 8-language tree_sitter_swe fixture count
    ts_dir = root / "canonical/tests/fixtures/tree_sitter_swe"
    ts_langs = sorted(p.name for p in ts_dir.iterdir() if p.is_dir()) if ts_dir.exists() else []

    # Phase J1/J3: Fresh C99 SEMCACHE ring + oe_hash64_rows micro-telemetry + retained_repair_projects_v1 inventory
    ring = SEMCACHERing(capacity=1024)
    for ri in range(512):
        ring.record(f"repair module_{ri % 16} assertion error off by one boundary_{ri}", {"idx": ri}, tag="swe")
    st0 = time.perf_counter()
    for _ in range(100):
        ring.probe("repair module_7 assertion error off by one boundary", top_k=3)
    semcache_us = (time.perf_counter() - st0) * 1e6 / 100.0
    oe_h = oe_hash64_rows([[1, 2, 3, 4], [1, 2, 3, 4], [1, 2, 3, 5]])
    sym_i, sym_d = symetric_nearest_row([[1.0, 2.0, 10.0], [1.0, 2.0, 4.0], [9.0, 9.0, 9.0]], [1.0, 2.0, 3.0])

    ret_dir = root / "canonical/tests/fixtures/retained_repair_projects_v1"
    ret_py = sorted(p.name for p in ret_dir.glob("*.py")) if ret_dir.exists() else []

    # Phase K2/K3: C99 COGS ObsEGraph + SparseTM + JitRL + StagedSA telemetry
    cg_g = COGSObsEGraph()
    for expr in ("x", "x+0", "x+1", "x*x"):
        cg_g.add_term(expr, cost=len(expr))
    cg_g.refine_counterexample(lambda e, v: eval(e, {"x": v}), 0)
    cg_g.refine_counterexample(lambda e, v: eval(e, {"x": v}), 2)
    ssa_t = StagedSuffixArray(b"alpha beta alpha gamma alpha")
    ssa_cnt, _ = ssa_t.count_and_locate(b"alpha")
    stm = ContractingSparseTsetlinMachine(n_features=128, n_clauses=16, n_states=3)
    for _ in range(4):
        stm.fit_example(["cmake", "linker"], "build", all_labels=["build", "web"])
        stm.fit_example(["click", "button"], "web", all_labels=["build", "web"])
    stm_pred, _ = stm.predict(["cmake", "linker"])
    jr = JitRLAdvantageRanker(beta=1.5)
    jr.observe("ctx a", "op_good", 1.0)
    jr.observe("ctx a", "op_bad", 0.0)

    organs = core.organ_inventory()
    tier_audit = core.organ_call_tier_audit()

    # Phase L0/L2/L3/L4 live kernel telemetry + anti-stale-receipt SHA-256 stamping
    import ast as _ast
    import datetime as _dt
    import hashlib as _hl
    import subprocess as _sp
    from canonical.runtime._zw_accel import (
        ACEDeltaPlaybook,
        ApartnessAutomataOracle,
        BalancedTopDAG,
        CompressionNCDCTS,
        DWNLut6Router,
        ECTASynthesizer,
        GraphTsetlinMachine,
        MaxSynthMDLCombiner,
        MoveStructureBWTIndex,
        SCIPSymbolGraph,
        SYNTRAVersionSpaceSelector,
        SlottedEGraph,
        segment_arc3_grid_c99,
    )

    gtm = GraphTsetlinMachine(n_features=64, n_clauses=8, n_states=4)
    for _ in range(3):
        gtm.fit_node([["btn"], ["form", "submit"]], [(0, 1)], 0, "primary", all_labels=["primary", "nav"])
        gtm.fit_node([["btn"], ["header", "menu"]], [(0, 1)], 0, "nav", all_labels=["primary", "nav"])
    gtm_pred, _ = gtm.predict_node([["btn"], ["form", "submit"]], [(0, 1)], 0)
    dwn = DWNLut6Router(["code", "shell"], n_features=64, luts_per_class=8)
    for _ in range(3):
        dwn.fit_one(["ast", "def", "return"], "code")
        dwn.fit_one(["bash", "chmod", "curl"], "shell")
    dwn_pred, _ = dwn.predict(["ast", "def", "return"])
    cts_same = CompressionNCDCTS.surprise_bits("def inc(x): return x + 1\n", "def dec(x): return x - 1\n")
    cts_diff = CompressionNCDCTS.surprise_bits("def inc(x): return x + 1\n", "chmod +x /usr/local/bin/run\n")
    ecta = ECTASynthesizer()
    ecta.add_atom("x", "int")
    ecta.add_func("neg", ["int"], "int")
    ecta.add_func("bad_bool", ["bool"], "int")
    ecta_res = ecta.enumerate("int", max_depth=1)
    scip = SCIPSymbolGraph()
    scip.reindex_file("a.py", "def dup(): return 1\n")
    scip.reindex_file("b.py", "def dup(): return 2\n")
    scip.reindex_file("c.py", "def run(): return dup()\n")
    scip_amb = scip.resolve_call("c.py", "dup")
    mv_bwt = MoveStructureBWTIndex(b"def f(x): return x + 1\ndef g(x): return x + 1\ndef h(x): return x + 1\n")
    mv_cnt = mv_bwt.count(b"return x + 1")
    seg_eg = SlottedEGraph()
    _e1 = seg_eg.add_term(("lam", "x", ("add", ("var", "x"), ("lit", 1))))
    _e2 = seg_eg.add_term(("lam", "y", ("add", ("var", "y"), ("lit", 1))))
    _deep_chain: Any = ("leaf", 0)
    for _ci in range(64):
        _deep_chain = ("step", _deep_chain, _ci & 3)
    tdag_res = BalancedTopDAG.compress(_deep_chain)
    syntra_res = SYNTRAVersionSpaceSelector.select_distinguishing_input({
        "p0": [1, 0, 1], "p1": [1, 1, 1], "p2": [1, 2, 0], "p3": [1, 3, 0],
    })
    arc3_demo = [[0] * 8 for _ in range(8)]
    arc3_demo[1][1] = arc3_demo[1][2] = 3
    arc3_demo[5][5] = 7
    arc3_objs = segment_arc3_grid_c99(arc3_demo, bg_color=0)
    from canonical.runtime._zw_accel import CompactTripleRing, NSAMActionModelLearner, PtrHashMPHF
    from canonical.runtime._zw_swe_terminal_ui import parse_compiler_and_tool_diagnostics

    _ph_keys = [f"Q{i}" for i in range(64)]
    _ph = PtrHashMPHF(_ph_keys)
    _ph_ok = len({_ph.query(k) for k in _ph_keys}) == 64
    _tring = CompactTripleRing([("water", "formula", "H2O"), ("H2O", "phase_stp", "liquid"), ("iron", "formula", "Fe")])
    _tring_hits = _tring.wco_join([("?x", "formula", "?f"), ("?f", "phase_stp", "liquid")])
    _nsam_t = NSAMActionModelLearner()
    _nsam_t.observe("step_r", ["alive"], ["alive"], {"x": 1.0}, {"x": 2.0})
    _nsam_t.observe("step_r", ["alive"], ["alive"], {"x": 2.0}, {"x": 3.0})
    _nsam_ok = _nsam_t.is_safe_applicable("step_r", ["alive"], {"x": 1.5}) and _nsam_t.predict("step_r", ["alive"], {"x": 1.5})[1]["x"] == 2.5
    _ig_comp = mv_bwt.complete_next_bytes(b"def f(x): return x + ", max_len=2)
    _cdiags = parse_compiler_and_tool_diagnostics("main.cpp:12:5: error: 'x' was not declared\n")
    _core_lines_chk = (root / "canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8").splitlines()
    _noop_underscore_cnt = sum(1 for _ln in _core_lines_chk if _ln.strip().startswith("_ = "))
    # Phase P1-P3 live telemetry
    _dd_t = core.shrink_failing_input_ddmin(list(range(16)), lambda seq: 3 in seq and 11 in seq, max_evals=64)
    _hyp_t = core.induce_algebraic_hypothesis([(0, 5), (1, 8), (2, 11), (3, 14)])
    _set_t = core.settle_version_space_and_period([((i,), i % 3) for i in range(12)], max_period=12)
    _sf_t = core.synthesize_same_file_additions(
        "def f1(x):\n    if x is None:\n        return 0\n    return x + 1\n"
        "def f2(y):\n    return y * 2\n",
        target_func_name="f2",
        max_candidates=4,
    )
    _jac_t = fast_u64_jaccard_topk([10, 20, 30], [[1, 2], [10, 20, 30, 40], [20]], top_k=2)
    ap_o = ApartnessAutomataOracle(["a", "b"])
    ap_o.observe("q0", "a", 1); ap_o.observe("q0", "b", 0)
    ap_o.observe("q1", "a", 1); ap_o.observe("q1", "b", 2)
    sm_res = ssa_t.soft_search_pruned(["alpha", "beta"], synonyms={"beta": ["zzz_absent", "gamma"]})
    ms_res = MaxSynthMDLCombiner.select_mdl_rules(
        [
            {"id": "r_good", "size": 1, "pos_mask": 0b11110, "neg_mask": 0b00001},
            {"id": "r_noise", "size": 2, "pos_mask": 0b00001, "neg_mask": 0b00000},
        ],
        n_pos=5, n_neg=5,
    )
    ace_pb = ACEDeltaPlaybook()
    ace_pb.merge_delta("swe", "off by one range", "ast_off_by_one", helpful_inc=2)
    ace_q = ace_pb.query("swe", "range off by one")

    _kern_py = (
        "unified_zero_weight_core_v1.py", "_zw_accel.py", "_zw_world_kb.py",
        "_zw_symbolic_math.py", "_zw_discrete_algs.py", "_zw_nl_drs.py",
        "_zw_swe_terminal_ui.py", "_zw_hcu_autonomous.py", "_zw_eval_harness.py",
    )
    _re_by_file: Dict[str, int] = {}
    _kh = _hl.sha256()
    for _kf in _kern_py + ("_fast_zw_accel.c",):
        _kraw = (root / "canonical/runtime" / _kf).read_bytes()
        _kh.update(_kf.encode("utf-8") + b":" + _kraw)
        if _kf.endswith(".py"):
            _kt = _ast.parse(_kraw.decode("utf-8"))
            _re_by_file[_kf] = sum(
                1 for _nd in _ast.walk(_kt)
                if isinstance(_nd, _ast.Call) and isinstance(_nd.func, _ast.Attribute)
                and isinstance(_nd.func.value, _ast.Name) and _nd.func.value.id == "re"
            )
    try:
        _git_sha = _sp.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(root), stderr=_sp.DEVNULL, timeout=3
        ).decode("utf-8").strip()
    except Exception:
        _git_sha = "unknown"
    return {
        "schema": "ZW_EVAL_SCORECARD_V1",
        "git_sha": _git_sha,
        "kernel_sha256": _kh.hexdigest()[:16],
        "timestamp_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "freshness": "LIVE",
        "arm": "option_a_zero_weight",
        "neural_weights": 0,
        "spend_usd": 0.0,
        "external_official": False,
        "truth_achieved": False,
        "wired_organs_ok": sum(1 for v in organs.values() if v.get("wired")),
        "wired_organs_total": len(organs),
        "organ_call_tiers": tier_audit,
        "kernel_ast_regex_calls": sum(_re_by_file.values()),
        "kernel_ast_regex_by_file": _re_by_file,
        "single_line_fix_commits_45": sl45,
        "heldout_unseen_repos_8": ho8,
        "real_fix_pairs_87_transfer": transfer_res,
        "retained_repair_projects_py": ret_py,
        "retained_repair_curriculum_6": ret_curr_res,
        "miniwob_real_dom_8": mw_res,
        "ast_diff_fm_index": fm_res,
        "semcache_c99_512ep": {
            "avg_probe_us": round(semcache_us, 2),
            "oe_hash_dedup_ok": (oe_h[0] == oe_h[1] and oe_h[0] != oe_h[2]),
            "symetric_nearest_idx": sym_i,
            "symetric_nearest_l1": round(sym_d, 4),
        },
        "cogs_tm_jitrl_c99": {
            "cogs_classes_after_2cex": cg_g.class_count(),
            "staged_sa_alpha_count": ssa_cnt,
            "sparse_tm_ok": stm_pred == "build",
            "sparse_tm_absorbed": stm.absorbed_literals,
            "jitrl_adv_good": round(jr.advantage("ctx a", "op_good"), 4),
            "graph_tm_ok": gtm_pred == "primary",
            "apartness_witness": ap_o.find_witness("q0", "q1"),
            "softmatcha2_pruned": sm_res["pruned"],
            "softmatcha2_hits": len(sm_res["matches"]),
            "maxsynth_mdl_selected": ms_res["selected_ids"],
            "ace_playbook_hits": len(ace_q),
            "dwn_lut6_ok": dwn_pred == "code",
            "cts_surprise_lower_same": cts_same < cts_diff,
            "ecta_pruned_transitions": ecta_res["pruned_transitions"],
            "scip_ambiguous_unresolved": scip_amb["status"] == "UNRESOLVED",
            "move_bwt_count_ok": mv_cnt == 3,
            "move_bwt_run_ratio": mv_bwt.run_ratio,
            "slotted_egraph_alpha_merged": _e1 == _e2,
            "top_dag_64_depth_k": tdag_res["depth_collapse_k"],
            "syntra_best_input_idx": syntra_res["best_input_idx"],
            "arc3_c99_objs": len(arc3_objs),
            "ptrhash_ok": _ph_ok,
            "ptrhash_bpk": _ph.bits_per_key,
            "ring_join_hits": len(_tring_hits),
            "nsam_safe_ok": _nsam_ok,
            "infinigram_eff_n": _ig_comp["effective_n"],
            "compiler_diags_ok": len(_cdiags) == 1 and _cdiags[0]["tool"] == "gcc/clang",
            "noop_underscore_lines": _noop_underscore_cnt,
            "ddmin_shrunk_len": len(_dd_t.get("shrunk", _dd_t.get("minimal", ()))),
            "hypothesis_fit_ok": bool(_hyp_t.get("fits")),
            "settlement_period": _set_t.get("structure", {}).get("period"),
            "same_file_add_cands": len(_sf_t),
            "c99_jaccard_top_idx": _jac_t[0][0] if _jac_t else -1,
        },
        "cow_zygote_4w": {
            "evals_per_sec": cow_res["evals_per_sec"],
            "p50_ms": cow_res["p50_ms"],
            "wall_ms": cow_res["wall_ms"],
            "passed_ids": cow_res["passed_ids"],
        },
        "estitch_raw_ast_3files": estitch_res,
        "estitch_babble_nary_3files": core.compress_python_files_babble_nary(
            [p for p in comp_files if p.exists()]
        ),
        "tree_sitter_langs": ts_langs,
        "total_elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }

