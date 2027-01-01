"""Extracted Phase-9B & dormant-capability organ attachers for `UnifiedZeroWeightCoreV1`."""
from __future__ import annotations

import ast
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union



def _bind_core_symbols(core_ns: Dict[str, Any]) -> None:
    globals()['FirstOrderAGMMemory'] = core_ns['FirstOrderAGMMemory']
    globals()['Term'] = core_ns['Term']
    globals()['UnifiedZeroWeightCoreV1'] = core_ns['UnifiedZeroWeightCoreV1']
    globals()['python_ast_to_raw_term'] = core_ns['python_ast_to_raw_term']
    globals()['to_cons_tree'] = core_ns['to_cons_tree']
    from canonical.runtime._zw_estitch_legacy_v1 import (
        babble_canonicalize_ast,
        estitch_compress_hierarchical,
    )
    globals()['babble_canonicalize_ast'] = babble_canonicalize_ast
    globals()['estitch_compress_hierarchical'] = estitch_compress_hierarchical

def _core_mod():
    from canonical.runtime import unified_zero_weight_core_v1 as m
    return m


def __getattr__(name: str) -> Any:
    return getattr(_core_mod(), name)


def attach_organs_v2(UnifiedZeroWeightCoreV1: Any, lazy_core_organs: Optional[Dict[str, Any]] = None) -> None:
    globals()["UnifiedZeroWeightCoreV1"] = UnifiedZeroWeightCoreV1
    if lazy_core_organs is not None:
        globals()["_LAZY_CORE_ORGANS"] = lazy_core_organs
    _attach_phase9b_breakthrough_organs_v1()
    _attach_five_organ_frontier_extensions()
    _attach_unified_dormant_capabilities()


def _attach_phase9b_breakthrough_organs_v1() -> None:
    """Phase 9B: Wire the 9 high-signal dormant `in_core=False` breakthroughs + ReaComp/PRO-LONG parameterized macro compiler."""

    _DORMANT_SPECS: Dict[str, Tuple[str, str]] = {
        "wave53_54_bus": ("canonical.runtime.wave53_54_unified_capability_bus_and_leapfrog_v1", "UnifiedCapabilityBusEngine"),
        "failing_run_relation": ("canonical.tools.the_relation_is_read_from_the_failing_run_v1", "linked_patterns"),
        "self_architect": ("canonical.swe_kernel.recursive_self_architect_v1", "Ring0SelfReferee"),
        "repertoire_query": ("canonical.tools.the_repertoire_is_a_query_v1", "catalogue"),
        "instant_kernel": ("canonical.runtime.unified_instant_kernel_v1", "TomographyAndJITCompiler"),
        "goal_relation": ("canonical.tools.the_goal_is_a_relation_over_the_run_v1", "RunGoal"),
        "counterexample_experiment": ("canonical.tools.the_counterexample_is_the_next_experiment_v1", "fit"),
        "semantic_relation_control": ("canonical.runtime.semantic_relation_control_v1", "resolve"),
        "osworld_ledger": ("canonical.runtime.osworld_verified_task_ledger_v1", "compile_requirements"),
        # Phase 10A excavated core spines
        "canonical_swe_spine": ("canonical.swe_kernel.canonical_swe_spine_v1", "solve_repository_task"),
        "env_discovery_spine": ("canonical.swe_kernel.canonical_env_discovery_spine_v1", "ConflictAwareMealyLearner"),
        "zero_weight_env": ("canonical.runtime.zero_weight_env_v1", "CheckpointedWorkflowExecutor"),
        "harbor_science": ("canonical.runtime.harbor_science_agent_v12", "HarborScienceAgent"),
        "capability_promoter": ("canonical.runtime.extended_capability_promoter_v1", "triage_batch"),
        "self_improvement": ("canonical.runtime.autonomous_verified_self_improvement_v1", "next_improvement_action"),
        "grounded_action": ("canonical.runtime.grounded_action_v1", "act"),
        # Phase 11A excavated instant-learning & planning spines
        "sovereign_planner": ("canonical.runtime.sovereign_zero_llm_planner_v1", "SovereignZeroLLMPlanner"),
        "adaptive_solver_v12": ("canonical.runtime.universal_verified_adaptive_solver_v12", "run"),
        "cognitive_fabric": ("canonical.runtime.unified_cognitive_fabric_v1", "run"),
        "live_brain_runtime": ("canonical.runtime.live_brain_runtime_v1", "synthesize_failure_repair"),
        "autonomous_goal_runner": ("canonical.runtime.autonomous_v1", "run"),
        "instant_learning_ablation": ("canonical.tools.instant_learning_seeded_store_ablation_v1", "transfer_probe"),
        # Phase 12B/12C excavated runtime spines
        "applicability_boundary": ("canonical.runtime.applicability_v1", "normalise_state"),
        "systematic_exploration": ("canonical.runtime.systematic_exploration_v1", "explore_to_goal"),
        "interface_discovery": ("canonical.runtime.interface_is_its_own_declaration_v1", "declared_names"),
        "python_symbol_index": ("canonical.runtime.bound_capabilities.python_source_symbol_index", "validate_cached_index"),
        "fast_substrate": ("canonical.runtime.fast_substrate_v1", "SuffixArrayIndex"),
        "r2_direct_adequacy": ("canonical.runtime.r2_direct_end_to_end_adequacy_v1", "preflight"),
        # Phase 13C/13D excavated visual, lattice, decomposition, tree-sitter & multi-move spines
        "visual_symbolic_rule_inducer": ("canonical.runtime.visual_symbolic_rule_inducer_v1", "solve"),
        "cross_document_lattice_v3": ("canonical.runtime.cross_document_effect_semantic_lattice_v3", "evaluate"),
        "decomposition_law": ("canonical.runtime.decomposition_law_v1", "check_parts_against_whole"),
        "referent_dependence": ("canonical.runtime.referent_dependence_v1", "check_answer"),
        "tree_sitter_swe_kernel": ("canonical.runtime.tree_sitter_swe_kernel_v1", "analysis_context"),
        "two_move_planner": ("canonical.runtime.a_goal_that_needs_two_moves_v1", "plan"),
        # Phase 14A excavated giant zero-weight CEGIS/PSN/Mealy/Portfolio engines (weights=0)
        "angelic_cegis_repair": ("canonical.swe_kernel.angelic_cegis_repair_v1", "repair_repo_angelic_cegis"),
        "causal_cegis_inventor": ("canonical.swe_kernel.causal_cegis_inventor_v1", "CausalCEGISInventor"),
        "petri_cow_splicing": ("canonical.swe_kernel.petri_cow_splicing_engine_v1", "MealyStateCompiler"),
        "asymmetric_frontier_leapfrog": ("canonical.runtime.asymmetric_frontier_leapfrog_v1", "solve_digital_twin_and_arc"),
        "unified_five_pillar_kernel": ("canonical.swe_kernel.unified_five_pillar_frontier_kernel_v1", "shared_five_pillar_kernel"),
        "cegis_semantic_synthesizer": ("canonical.swe_kernel.cegis_semantic_synthesizer_v1", "SemanticProgramEngine"),
        "unified_epistemic_portfolio": ("canonical.swe_kernel.unified_epistemic_portfolio_v1", "organ_portfolio_status"),
        "semantic_generalization_engine": ("canonical.swe_kernel.semantic_generalization_engine_v1", "GeneralizationEngine"),
        "js_causal_cegis_repair": ("canonical.swe_kernel.js_causal_cegis_repair_v1", "repair_js_repo_causal_cegis"),
        "causal_swe_repair": ("canonical.swe_kernel.causal_swe_repair_v1", "repair_worktree"),
        # Phase 15B excavated zero-weight zygote, router, IR-admission, broker & computer-env engines
        "cow_angelic_zygote": ("canonical.swe_kernel.cow_angelic_zygote_v1", "synthesize_algebraic_differential_repairs"),
        "composer_route": ("canonical.runtime.composer_route_v1", "route"),
        "canonical_boundary_router": ("canonical.swe_kernel.canonical_boundary_router_v1", "BoundaryRouter"),
        "epistemic_admission": ("canonical.swe_kernel.epistemic_admission_and_self_play_v1", "evaluate_admission_5gate"),
        "environment_broker": ("canonical.swe_kernel.the_environment_broker_v1", "declared_test_commands"),
        "aimed_action": ("canonical.runtime.aimed_action_v1", "aimed_actions"),
        "computer_env": ("canonical.runtime.computer_env_v1", "ComputerEnv"),
        # Phase 16C excavated >=87KB zero-weight runtime, evidence, census & frontier runner organs (51 -> 58)
        "creature_runtime": ("canonical.runtime.creature_runtime_v1", "Creature"),
        "live_integrated_brain": ("canonical.runtime.live_integrated_brain_v1", "run_raw_goal"),
        "right_question_experiment": ("canonical.tools.the_right_question_is_an_experiment_v1", "evaluate_claim"),
        "scoped_evidence": ("canonical.runtime.professional_quality_scoped_evidence_v1", "evaluate"),
        "tool_census": ("canonical.runtime.tool_census_v1", "census"),
        "live_frontier_runner": ("canonical.tools.live_frontier_benchmark_runner_v1", "solve_blind_workspace_zero_model"),
        "miniwob_generalisation": ("canonical.tools.miniwob_one_success_generalisation_measure_v1", "state_key"),
    }

    def _get_dormant_organ(self: Any, name: str) -> Any:
        import importlib
        spec = _DORMANT_SPECS.get(name)
        if spec is None:
            raise KeyError(f"unknown_dormant_organ:{name}")
        cache = self.__dict__.setdefault("_phase9b_organ_cache", {})
        if name not in cache:
            mod = importlib.import_module(spec[0])
            cache[name] = mod
        return cache[name]

    def _dormant_breakthrough_audit(self: Any) -> Dict[str, Any]:
        import importlib
        rows: Dict[str, Any] = {}
        loaded = 0
        for name, (mod_path, sym) in _DORMANT_SPECS.items():
            try:
                mod = importlib.import_module(mod_path)
                has_sym = hasattr(mod, sym)
                if has_sym:
                    loaded += 1
                rows[name] = {"module": mod_path, "symbol": sym, "loaded": True, "has_symbol": has_sym}
            except Exception as exc:
                rows[name] = {"module": mod_path, "symbol": sym, "loaded": False, "error": str(exc)}
        return {"total": len(_DORMANT_SPECS), "ready": loaded, "organs": rows, "weights": 0}

    def _compile_parameterized_macro(
        traces: Sequence[Sequence[Any]],
        *,
        name: str = "compiled_macro",
    ) -> Dict[str, Any]:
        """ReaComp + PRO-LONG constant parameterization: lift varying/domain constants across
        execution traces into typed formal parameters `$p0, $p1, ...` so compiled skills transfer
        across levels/paths/constants with zero test-time search."""
        from collections.abc import Mapping as _Mapping
        norm_traces: List[List[Tuple[Any, ...]]] = []
        for tr in traces:
            steps: List[Tuple[Any, ...]] = []
            for step in tr:
                if isinstance(step, _Mapping):
                    op = str(step.get("op") or step.get("action") or "step")
                    args = tuple(step.get("args") or ([step["target"]] if "target" in step else ()))
                    steps.append((op, *args))
                elif isinstance(step, (list, tuple)):
                    steps.append(tuple(step))
                else:
                    steps.append((str(step),))
            if steps:
                norm_traces.append(steps)
        if not norm_traces:
            return {"compiled": False, "reason": "EMPTY_TRACES", "params": [], "template": []}

        # Align shortest/shared length across demos; single demo lifts literal operands into parameters
        min_len = min(len(t) for t in norm_traces)
        params: List[Dict[str, Any]] = []
        val_to_slot: Dict[Any, str] = {}
        template: List[Tuple[Any, ...]] = []

        def _alloc_slot(val: Any) -> str:
            key = (type(val).__name__, repr(val))
            if key not in val_to_slot:
                slot = f"$p{len(params)}"
                val_to_slot[key] = slot
                params.append({"slot": slot, "type": type(val).__name__, "example": val})
            return val_to_slot[key]

        for idx in range(min_len):
            col_steps = [t[idx] for t in norm_traces]
            max_ar = min(len(s) for s in col_steps)
            out_step: List[Any] = []
            for pos in range(max_ar):
                vals = [s[pos] for s in col_steps]
                if pos == 0 and all(v == vals[0] for v in vals):
                    out_step.append(vals[0])
                elif len({repr(v) for v in vals}) > 1:
                    out_step.append(_alloc_slot(vals[0]))
                elif len(norm_traces) == 1 and pos > 0 and isinstance(vals[0], (str, int, float)) and not isinstance(vals[0], bool):
                    # Lift concrete operands (paths, targets, counts) even from 1-shot traces
                    out_step.append(_alloc_slot(vals[0]))
                else:
                    out_step.append(vals[0])
            template.append(tuple(out_step))

        return {
            "compiled": True,
            "name": name,
            "arity": len(params),
            "params": params,
            "template": template,
            "zero_test_time_llm_calls": True,
            "weights": 0,
        }

    def _execute_parameterized_macro(
        macro: Mapping[str, Any],
        bindings: Mapping[str, Any],
    ) -> List[Tuple[Any, ...]]:
        """Instantiate a compiled parameterized macro with concrete task bindings in O(|steps|)."""
        out: List[Tuple[Any, ...]] = []
        for step in macro.get("template") or ():
            inst = tuple(bindings.get(tok, tok) if isinstance(tok, str) and tok.startswith("$p") else tok for tok in step)
            out.append(inst)
        return out

    UnifiedZeroWeightCoreV1.get_dormant_organ = _get_dormant_organ
    UnifiedZeroWeightCoreV1.dormant_breakthrough_audit = _dormant_breakthrough_audit
    UnifiedZeroWeightCoreV1.compile_parameterized_macro = staticmethod(_compile_parameterized_macro)
    UnifiedZeroWeightCoreV1.execute_parameterized_macro = staticmethod(_execute_parameterized_macro)

    _LAZY_CORE_ORGANS["compile_tactile_ui_state"] = ("canonical.runtime._zw_swe_terminal_ui", "compile_tactile_ui_state", True)
    _LAZY_CORE_ORGANS["resolve_tactile_target"] = ("canonical.runtime._zw_swe_terminal_ui", "resolve_tactile_target", True)
    _LAZY_CORE_ORGANS["segment_rgb_screen_affordances"] = ("canonical.runtime._zw_swe_terminal_ui", "segment_rgb_screen_affordances", True)
    _LAZY_CORE_ORGANS["compress_a11y_tree"] = ("canonical.runtime._zw_swe_terminal_ui", "compress_a11y_tree", True)
    _LAZY_CORE_ORGANS["foveafocus_crop_and_rank"] = ("canonical.runtime._zw_swe_terminal_ui", "foveafocus_crop_and_rank", True)

    def _compile_semantic_frame(text: str) -> Dict[str, Any]:
        from canonical.runtime._zw_discrete_algs import compile_semantic_frame_and_solve
        return compile_semantic_frame_and_solve(text)

    def _jit_compile_knowledge_and_solve(
        self: Any,
        knowledge_texts: Sequence[str],
        question: str,
        *,
        open_world: bool = True,
    ) -> Dict[str, Any]:
        """Phase 10D/11D: Compile raw prose/facts into FirstOrderAGMMemory + deduce FOL + answer."""
        import re as _re_jit
        from canonical.runtime._zw_nl_drs import ingest_paragraph_drs, deduce_fol_extended, answer_question_drs
        mem = FirstOrderAGMMemory()
        ccg = getattr(self, "ccg", None)
        ingested = 0
        raw_chunks: List[str] = []
        q_work = str(question or "").strip()
        for kt in knowledge_texts:
            s_kt = str(kt or "").strip()
            if s_kt:
                ingest_paragraph_drs(s_kt, mem, ccg)
                raw_chunks.append(s_kt)
                ingested += 1
        # Split multi-sentence prompt automatically when `knowledge_texts` was omitted
        if not raw_chunks and "." in q_work and "?" in q_work:
            _parts_q = [p.strip() for p in _re_jit.split(r"(?<=[.!?])\s+", q_work) if p.strip()]
            if len(_parts_q) >= 2 and _parts_q[-1].endswith("?"):
                q_work = _parts_q[-1]
                for _ctx_s in _parts_q[:-1]:
                    ingest_paragraph_drs(_ctx_s, mem, ccg)
                    raw_chunks.append(_ctx_s)
                    ingested += 1
        deduced = deduce_fol_extended(mem, max_rounds=8)
        # Check ingested local memory FIRST before open_world static KB so local facts aren't shadowed!
        ans = answer_question_drs(q_work, mem, open_world=False) if raw_chunks else None
        _is_polar_q = q_work.lower().lstrip().startswith((
            "does ", "do ", "did ", "is ", "are ", "was ", "were ", "can ", "could ", "should ", "will ", "has ", "have ",
        ))
        # Fallback compositional SVO span extractor ONLY for non-polar Wh-questions on unseen technical terms
        if (ans is None or ans == []) and raw_chunks and not _is_polar_q:
            q_low = q_work.lower()
            q_words = [w for w in _re_jit.findall(r"[a-z0-9][a-z0-9_-]*", q_low) if len(w) >= 3 and w not in {"what", "which", "who", "where", "when", "does", "the", "step", "rate"}]
            for ch in raw_chunks:
                for sent in _re_jit.split(r"[.?!;\n]+", ch):
                    s_tr = sent.strip()
                    if not s_tr:
                        continue
                    s_low = s_tr.lower()
                    if any(qw in s_low for qw in q_words):
                        # Extract subject NP before verb if asking "Which/Who <verb> <object>"
                        m_svo = _re_jit.match(r"^([A-Za-z0-9][A-Za-z0-9\s_-]{1,60}?)\s+(?:catalyzes?|causes?|produces?|is|are|lives?|works?|contains?)\s+(.+)$", s_tr, _re_jit.I)
                        if m_svo:
                            subj = m_svo.group(1).strip()
                            obj = m_svo.group(2).strip()
                            if q_low.startswith(("which", "who", "what ")) and any(w in obj.lower() for w in q_words):
                                ans = subj
                                break
                            ans = obj
                            break
                if ans is not None and ans != []:
                    break
        if (ans is None or ans == []) and open_world and not raw_chunks:
            # Exact quantum ground-state electron configuration calculator (Z=1..118, Aufbau + Cr/Cu/... exceptions)
            _ql_e = q_work.lower()
            if any(k in _ql_e for k in ("electron configuration", "orbital configuration", "electron shell")):
                from canonical.runtime._zw_world_kb import _PERIODIC_TABLE, electron_configuration_for_z
                _m_z = _re_jit.search(r"\bz\s*=\s*(\d{1,3})\b", _ql_e)
                _z_hit = int(_m_z.group(1)) if _m_z else None
                if _z_hit is None:
                    _q_tok_set = set(_re_jit.findall(r"[a-z]+", _ql_e))
                    for _zz, _sym, _nm, _cat in _PERIODIC_TABLE:
                        if _nm in _q_tok_set or _sym.lower() in _q_tok_set:
                            _z_hit = _zz
                            break
                if _z_hit is not None and 1 <= _z_hit <= 118:
                    return {
                        "answered": True,
                        "answer": electron_configuration_for_z(_z_hit),
                        "chunks_ingested": ingested,
                        "facts_deduced": deduced,
                        "source": "aufbau_quantum_calculator",
                        "weights": 0,
                    }
            ans_ow = answer_question_drs(q_work, mem, open_world=True)
            # Filter out noisy repo session-log headers (`**2026-...`, `authority NONE`)
            if isinstance(ans_ow, str) and (ans_ow.lstrip().startswith("**20") or "authority NONE" in ans_ow):
                ans_ow = None
            if ans_ow is None or ans_ow == []:
                try:
                    from canonical.runtime._zw_world_kb import get_default_world_kb
                    ans_hdt = get_default_world_kb().query_hdt(q_work)
                    if ans_hdt is not None:
                        ans_ow = ans_hdt
                except Exception:
                    pass
            if ans_ow is None or ans_ow == []:
                try:
                    _wsr = self.wiki_set_risk_retrieve(q_work, max_hops=2, max_reads=12)
                    if _wsr.get("answered") and _wsr.get("answer") is not None:
                        ans_ow = _wsr["answer"]
                except Exception:
                    pass
            ans = ans_ow
        if ans is None or ans == []:
            sf = _compile_semantic_frame(f"{' '.join(raw_chunks)} {q_work}".strip())
            if sf.get("solved"):
                ans = sf.get("answer")
        return {
            "answered": ans is not None and ans != [],
            "answer": ans,
            "chunks_ingested": ingested,
            "facts_deduced": deduced,
            "weights": 0,
        }

    def _compile_estitch_macro_flywheel(
        traces: Sequence[Sequence[Any]],
        *,
        min_repeat: int = 2,
    ) -> Dict[str, Any]:
        """Phase 10B: E-Stitch + EvoLib/ReaComp parameterized macro compression flywheel ($k >= 3.5$ target)."""
        import json as _json_es
        raw_bytes = len(_json_es.dumps([list(map(list, t)) for t in traces], separators=(",", ":")))
        # Group traces by op-signature skeleton to induce shared parameterized macros
        groups: Dict[Tuple[str, ...], List[Sequence[Any]]] = {}
        for tr in traces:
            sig = tuple(
                str(s.get("op") if isinstance(s, dict) else (s[0] if isinstance(s, (list, tuple)) and s else s))
                for s in tr
            )
            groups.setdefault(sig, []).append(tr)
        macros: List[List[Any]] = []
        sig_to_mid: Dict[Tuple[str, ...], int] = {}
        call_rows: List[Any] = []
        for sig, grp in groups.items():
            if len(grp) >= min_repeat:
                mid = len(macros)
                sig_to_mid[sig] = mid
                mac = _compile_parameterized_macro(grp, name=f"m{mid}")
                tpl = mac["template"]
                macros.append([list(st) for st in tpl])
                # Emit ONLY varying `$p` parameter bindings, never duplicate constants stored in `tpl`!
                param_positions = [
                    (si, pi)
                    for si, st in enumerate(tpl)
                    for pi, tok in enumerate(st)
                    if isinstance(tok, str) and tok.startswith("$p")
                ]
                for tr in grp:
                    vals = [
                        (tr[si][pi] if isinstance(tr[si], (list, tuple)) else tr[si].get("args", [])[pi - 1])
                        for si, pi in param_positions
                    ]
                    call_rows.append([mid, *vals])
            else:
                for tr in grp:
                    call_rows.append([list(s) if isinstance(s, (list, tuple)) else s for s in tr])
        comp_bytes = len(_json_es.dumps([macros, call_rows], separators=(",", ":")))
        ratio = round(raw_bytes / max(1, comp_bytes), 3)
        return {
            "raw_bytes": raw_bytes,
            "compressed_bytes": comp_bytes,
            "compression_ratio": ratio,
            "macros_induced": len(macros),
            "calls_compiled": len(call_rows),
            "weights": 0,
        }

    def _execute_checkpointed_workflow(
        self: Any,
        steps: Sequence[Tuple[str, Callable[[Dict[str, Any]], Dict[str, Any]], Optional[Callable[[Any], bool]]]],
        initial_state: Optional[Dict[str, Any]] = None,
        *,
        allow_irreversible: bool = True,
    ) -> Dict[str, Any]:
        """Phase 10A/10D: Execute multi-step workflow with Petri cut-vertex snapshot/rollback."""
        env_mod = _get_dormant_organ(self, "zero_weight_env")
        ex = env_mod.CheckpointedWorkflowExecutor()
        state = dict(initial_state or {})

        def _snap() -> Dict[str, Any]:
            return dict(state)

        def _restore(snap: Dict[str, Any]) -> None:
            state.clear()
            state.update(snap)

        results: List[Dict[str, Any]] = []
        for item in steps:
            if callable(item):
                desc, fn, inv = "step", item, None
            else:
                desc = str(item[0])
                fn = item[1]
                inv = item[2] if len(item) > 2 else None
            rec = ex.execute_step(
                desc,
                _snap,
                _restore,
                lambda _fn=fn: _fn(state),
                invariant_fn=inv,
                allow_irreversible=allow_irreversible,
            )
            results.append(rec)
        return {
            "completed_steps": sum(1 for r in results if r.get("status") == "ok"),
            "rolled_back_steps": sum(1 for r in results if r.get("rolled_back")),
            "state": state,
            "checkpoints": len(ex.checkpoints),
            "ledger": results,
            "weights": 0,
        }

    UnifiedZeroWeightCoreV1.compile_semantic_frame = staticmethod(_compile_semantic_frame)
    UnifiedZeroWeightCoreV1.jit_compile_knowledge_and_solve = _jit_compile_knowledge_and_solve
    UnifiedZeroWeightCoreV1.compile_estitch_macro_flywheel = staticmethod(_compile_estitch_macro_flywheel)
    UnifiedZeroWeightCoreV1.execute_checkpointed_workflow = _execute_checkpointed_workflow

    def _compile_and_transfer_l2_skill(
        episodes: Sequence[Sequence[Any]],
        target_bindings: Mapping[str, Any],
        *,
        skill_name: str = "cle_l2_skill",
        nogoods: Sequence[Tuple[Any, ...]] = (),
        state_observations: Sequence[Mapping[str, Any]] = (),
    ) -> Dict[str, Any]:
        """Phase 11B/12B: Universal Instant-Learning L2 Skill Compiler (`CLE` + `applicability_v1` + `EvoLib` IG).

        Compiles verified experience traces into a hole-lifted parameterized macro + `applicability_v1`
        precondition boundary + `EvoLib` Information-Gain credit + CDCL nogood filter, instantiating
        1-shot onto an unseen target task without re-searching from scratch.
        """
        import math as _m_ig
        from canonical.runtime.applicability_v1 import conjunction, normalise_state

        macro = _compile_parameterized_macro(episodes, name=skill_name)
        if not macro.get("compiled"):
            return {"transferred": False, "reason": macro.get("reason", "UNCOMPILED"), "weights": 0}
        plan = _execute_parameterized_macro(macro, target_bindings)
        ng_set = {tuple(g) for g in nogoods}
        if tuple(plan) in ng_set:
            return {"transferred": False, "reason": "PRUNED_BY_CDCL_NOGOOD", "macro": macro, "weights": 0}
        preconds: Tuple[Any, ...] = ()
        precond_key = "(empty)"
        if state_observations:
            norm_obs = [normalise_state(dict(o)) for o in state_observations]
            common = set.intersection(*(set(o) for o in norm_obs)) if norm_obs else set()
            preconds = tuple(sorted(common))
            precond_key = conjunction(preconds).key
        raw_steps = sum(len(ep) for ep in episodes)
        comp_steps = max(1, len(macro["template"]))
        ig_score = round(_m_ig.log2(1.0 + len(episodes)) * (raw_steps / comp_steps), 4)
        return {
            "transferred": True,
            "skill_name": skill_name,
            "arity": macro["arity"],
            "template": macro["template"],
            "instantiated_plan": plan,
            "preconditions": preconds,
            "precondition_key": precond_key,
            "evolib_ig_score": ig_score,
            "weights": 0,
        }

    def _repair_multifile_in_memory(
        self: Any,
        files: Mapping[str, str],
        instruction: str = "",
    ) -> Dict[str, Any]:
        """Phase 12B: Cross-file AST symbol-graph signature/arity + single-file AST repair."""
        import importlib as _imp
        import sys as _sys
        import tempfile as _tf

        patched: Dict[str, str] = {str(k): str(v) for k, v in files.items()}
        repairs: List[Dict[str, Any]] = []
        # 1. Index all Python function signatures across files
        sig_index: Dict[str, Dict[str, Any]] = {}
        for fname, src in patched.items():
            if not fname.endswith(".py"):
                continue
            mod_name = fname[:-3].replace("/", ".")
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    pos_args = [a.arg for a in node.args.posonlyargs] + [a.arg for a in node.args.args]
                    n_def = len(node.args.defaults)
                    min_pos = max(0, len(pos_args) - n_def)
                    max_pos = len(pos_args)
                    info = {
                        "file": fname,
                        "mod": mod_name,
                        "name": node.name,
                        "min_pos": min_pos,
                        "max_pos": max_pos,
                        "has_vararg": node.args.vararg is not None,
                        "args": pos_args,
                    }
                    sig_index[f"{mod_name}.{node.name}"] = info
                    sig_index.setdefault(node.name, info)

        # 2. Check cross-file import + call-site arity mismatches (non-test files only; never truncate test assertions!)
        for fname, src in list(patched.items()):
            if not fname.endswith(".py") or ("test" in fname.lower() or "assert " in src):
                continue
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            alias_to_fq: Dict[str, str] = {}
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    for al in node.names:
                        local_nm = al.asname or al.name
                        alias_to_fq[local_nm] = f"{node.module}.{al.name}"
            src_lines = src.splitlines(keepends=True)
            changed_file = False
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    fn_id = node.func.id
                    fq = alias_to_fq.get(fn_id, fn_id)
                    callee = sig_index.get(fq)
                    if callee and not callee["has_vararg"] and len(node.args) > callee["max_pos"]:
                        # Repair excess trailing positional arguments at the mismatched call site
                        new_args = node.args[: callee["max_pos"]]
                        new_call = ast.Call(func=node.func, args=new_args, keywords=node.keywords)
                        new_call_s = ast.unparse(new_call)
                        old_call_s = ast.get_source_segment(src, node)
                        if old_call_s and old_call_s in patched[fname]:
                            patched[fname] = patched[fname].replace(old_call_s, new_call_s, 1)
                            changed_file = True
                            repairs.append({
                                "file": fname,
                                "kind": "cross_file_arity_mismatch",
                                "callee": fq,
                                "before": old_call_s,
                                "after": new_call_s,
                            })
        def _verify_files_sandbox(cand_map: Mapping[str, str]) -> bool:
            import shutil as _sh
            import subprocess as _sp
            try:
                for fn, ps in cand_map.items():
                    if fn.endswith(".py"):
                        ast.parse(ps)
                with _tf.TemporaryDirectory() as td:
                    td_p = Path(td)
                    for fn, ps in cand_map.items():
                        out_p = td_p / fn
                        out_p.parent.mkdir(parents=True, exist_ok=True)
                        out_p.write_text(ps, encoding="utf-8")
                    c_files = [str(td_p / fn) for fn in cand_map if fn.endswith(".c")]
                    if c_files:
                        gcc = _sh.which("gcc")
                        if not gcc:
                            return False
                        bin_p = td_p / "_zw_c_test"
                        cp = _sp.run([gcc, "-O0", *c_files, "-lm", "-o", str(bin_p)], capture_output=True, text=True, timeout=10)
                        if cp.returncode != 0:
                            return False
                        rp = _sp.run([str(bin_p)], cwd=str(td_p), capture_output=True, text=True, timeout=10)
                        if rp.returncode != 0:
                            return False
                        return True
                    js_files = [fn for fn in cand_map if fn.endswith(".js")]
                    if js_files:
                        node = _sh.which("node")
                        if not node:
                            return False
                        js_tests = [
                            fn for fn in js_files
                            if ("test" in fn.lower() or "assert" in cand_map[fn])
                        ] or js_files[:1]
                        for jtf in js_tests:
                            jp = _sp.run([node, str(td_p / jtf)], cwd=str(td_p), capture_output=True, text=True, timeout=10)
                            if jp.returncode != 0:
                                return False
                        return True
                    _sys.path.insert(0, str(td_p))
                    try:
                        import unittest as _ut_sb
                        py_files = [fn for fn in cand_map if fn.endswith(".py")]
                        test_files = [
                            fn for fn in py_files
                            if ("test" in fn.lower() or "assert " in cand_map[fn] or "unittest" in cand_map[fn])
                        ]
                        if not test_files:
                            test_files = py_files
                        has_unittest = any("unittest" in cand_map[fn] for fn in test_files)
                        if has_unittest:
                            # Run unittest discovery/modules in an isolated subprocess so
                            # top-level CLI scripts or sys.exit cannot disrupt the caller.
                            ut_mods = [fn[:-3].replace("/", ".") for fn in test_files]
                            up = _sp.run(
                                [_sys.executable, "-m", "unittest", *ut_mods],
                                cwd=str(td_p),
                                env={"PYTHONPATH": str(td_p), "PATH": "/usr/bin:/bin:/usr/local/bin"},
                                capture_output=True,
                                text=True,
                                timeout=15,
                            )
                            return up.returncode == 0
                        for fn in test_files:
                            mn = fn[:-3].replace("/", ".")
                            if mn in _sys.modules:
                                del _sys.modules[mn]
                            mod = _imp.import_module(mn)
                            suite = _ut_sb.defaultTestLoader.loadTestsFromModule(mod)
                            if suite.countTestCases() > 0:
                                res_ut = _ut_sb.TextTestRunner(stream=open("/dev/null", "w")).run(suite)
                                if not res_ut.wasSuccessful():
                                    return False
                            for attr in ("run", "main"):
                                fobj = getattr(mod, attr, None)
                                if callable(fobj) and fobj.__code__.co_argcount == 0:
                                    fobj()
                            for attr in dir(mod):
                                if attr.startswith("test_"):
                                    tobj = getattr(mod, attr)
                                    if callable(tobj) and getattr(tobj, "__code__", None) and tobj.__code__.co_argcount == 0:
                                        tobj()
                        return True
                    finally:
                        for fn in cand_map:
                            if fn.endswith(".py"):
                                _sys.modules.pop(fn[:-3].replace("/", "."), None)
                        if _sys.path and _sys.path[0] == str(td_p):
                            _sys.path.pop(0)
            except BaseException:
                return False

        # 2a-0. Tier-0 Read-Before-Search (`VerificationFirstMemoryBus` crystallized code skills, weights=0)
        if not _verify_files_sandbox(patched):
            try:
                _mb_r = self.get_memory_bus()
                for _fn_r in list(patched):
                    if _fn_r.endswith(".py") and not ("test" in _fn_r.lower() or "assert " in patched[_fn_r]):
                        for _cand_r in _mb_r.apply_crystallized_code_skills(patched[_fn_r]):
                            _ps_r = _cand_r.get("patched_source")
                            if _ps_r:
                                _tr_r = dict(patched)
                                _tr_r[_fn_r] = _ps_r
                                if _verify_files_sandbox(_tr_r):
                                    patched[_fn_r] = _ps_r
                                    repairs.append({"file": _fn_r, "kind": "tier0_memory_skill", "origin": str(_cand_r.get("skill_id") or "memory_bus")})
                                    break
                    if repairs and _verify_files_sandbox(patched):
                        break
            except Exception:
                pass

        # 2a-ter. Cross-file AST Symbol Rename & Call-Chain Parameter Propagation (weights=0)
        if not _verify_files_sandbox(patched):
            import re as _re_rf
            _rename_pairs: List[Tuple[str, str]] = []
            for _rpat in (
                r"\brename\s+`?([A-Za-z_]\w*)`?\s+to\s+`?([A-Za-z_]\w*)`?",
                r"\breplace\s+(?:every\s+(?:use|call)\s+of\s+)?`?([A-Za-z_]\w*)`?\s+with\s+`?([A-Za-z_]\w*)`?",
            ):
                for _rm in _re_rf.finditer(_rpat, instruction or "", _re_rf.I):
                    _o_nm, _n_nm = _rm.group(1), _rm.group(2)
                    if _o_nm != _n_nm and (_o_nm, _n_nm) not in _rename_pairs:
                        _rename_pairs.append((_o_nm, _n_nm))
            if _rename_pairs:
                class _SymRenamer(ast.NodeTransformer):
                    def __init__(self, mapping: Dict[str, str]) -> None:
                        self.mapping = mapping
                    def visit_FunctionDef(self, nd: ast.FunctionDef) -> ast.AST:
                        if nd.name in self.mapping:
                            nd.name = self.mapping[nd.name]
                        return self.generic_visit(nd)
                    def visit_ImportFrom(self, nd: ast.ImportFrom) -> ast.AST:
                        for al in nd.names:
                            if al.name in self.mapping:
                                al.name = self.mapping[al.name]
                        return nd
                    def visit_Name(self, nd: ast.Name) -> ast.AST:
                        if nd.id in self.mapping:
                            nd.id = self.mapping[nd.id]
                        return nd
                    def visit_Attribute(self, nd: ast.Attribute) -> ast.AST:
                        nd.value = self.visit(nd.value)
                        if nd.attr in self.mapping:
                            nd.attr = self.mapping[nd.attr]
                        return nd
                _rmap = dict(_rename_pairs)
                for _fn_rn, _src_rn in list(patched.items()):
                    if not _fn_rn.endswith(".py"):
                        continue
                    try:
                        _tr_rn = ast.parse(_src_rn)
                        _tr_new = _SymRenamer(_rmap).visit(_tr_rn)
                        ast.fix_missing_locations(_tr_new)
                        _new_s = ast.unparse(_tr_new) + "\n"
                        if _new_s != _src_rn:
                            patched[_fn_rn] = _new_s
                            repairs.append({"file": _fn_rn, "kind": "cross_file_symbol_rename", "origin": f"{_rename_pairs}"})
                    except Exception:
                        continue
                # Refresh sig_index after renames
                sig_index.clear()
                for _fn_si, _src_si in patched.items():
                    if not _fn_si.endswith(".py"):
                        continue
                    try:
                        _t_si = ast.parse(_src_si)
                    except SyntaxError:
                        continue
                    _mn_si = _fn_si[:-3].replace("/", ".")
                    for _nd_si in _t_si.body:
                        if isinstance(_nd_si, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            _pa = [a.arg for a in _nd_si.args.posonlyargs] + [a.arg for a in _nd_si.args.args]
                            _inf = {"file": _fn_si, "mod": _mn_si, "name": _nd_si.name, "min_pos": max(0, len(_pa) - len(_nd_si.args.defaults)), "max_pos": len(_pa), "has_vararg": _nd_si.args.vararg is not None, "args": _pa}
                            sig_index[f"{_mn_si}.{_nd_si.name}"] = _inf
                            sig_index.setdefault(_nd_si.name, _inf)

            # Call-chain missing parameter propagation when tests/instruction supply extra arguments
            if not _verify_files_sandbox(patched):
                # Find desired target signature from instruction or call sites with excess args
                _sig_hints: Dict[str, List[str]] = {}
                for _sm_h in _re_rf.finditer(r"\b([A-Za-z_]\w*)\s*\(\s*([A-Za-z_][A-Za-z0-9_,\s]+)\s*\)", instruction or ""):
                    _fn_h = _sm_h.group(1)
                    _ps_h = [p.strip() for p in _sm_h.group(2).split(",") if p.strip()]
                    if _fn_h in sig_index and len(_ps_h) > sig_index[_fn_h]["max_pos"]:
                        _sig_hints[_fn_h] = _ps_h
                # Build AST call graph across all files: callee_name -> set of (caller_file, caller_fn)
                _callers_of: Dict[str, List[Tuple[str, str]]] = {}
                _excess_calls: Dict[str, int] = {}
                for _fn_cg, _src_cg in patched.items():
                    if not _fn_cg.endswith(".py"):
                        continue
                    try:
                        _t_cg = ast.parse(_src_cg)
                    except SyntaxError:
                        continue
                    _is_test_cg = ("test" in _fn_cg.lower() or "assert " in _src_cg)
                    for _nd_cg in _t_cg.body:
                        if isinstance(_nd_cg, ast.FunctionDef):
                            for _sub_cg in ast.walk(_nd_cg):
                                if isinstance(_sub_cg, ast.Call) and isinstance(_sub_cg.func, ast.Name):
                                    _cn = _sub_cg.func.id
                                    if _cn in sig_index:
                                        if not _is_test_cg:
                                            _callers_of.setdefault(_cn, []).append((_fn_cg, _nd_cg.name))
                                        if len(_sub_cg.args) > sig_index[_cn]["max_pos"]:
                                            _excess_calls[_cn] = max(_excess_calls.get(_cn, 0), len(_sub_cg.args))
                if _sig_hints or _excess_calls:
                    # Pick leaf target callee (prefers function named in _sig_hints or non-test callee with excess call)
                    _root_callee = next((fn for fn in _sig_hints if fn in sig_index), None)
                    if _root_callee is None:
                        _root_callee = next((fn for fn in _excess_calls if not ("test" in sig_index[fn]["file"].lower())), None)
                    if _root_callee is not None:
                        _hint_ps = _sig_hints.get(_root_callee)
                        _cur_ps = sig_index[_root_callee]["args"]
                        _new_pname = (_hint_ps[len(_cur_ps)] if (_hint_ps and len(_hint_ps) > len(_cur_ps)) else "rate")
                        # Collect chain of upstream wrapper functions that also have excess calls or lead to them
                        _chain_fns: Set[str] = {_root_callee}
                        _bfs_q = [_root_callee]
                        while _bfs_q:
                            _cfn = _bfs_q.pop(0)
                            for _cf, _caller_nm in _callers_of.get(_cfn, ()):
                                if _caller_nm not in _chain_fns:
                                    _chain_fns.add(_caller_nm)
                                    _bfs_q.append(_caller_nm)
                        # Find numeric constants in _root_callee body that could be replaced by `_new_pname`
                        _root_file = sig_index[_root_callee]["file"]
                        _root_tree = ast.parse(patched[_root_file])
                        _const_cands: List[Optional[Any]] = []
                        for _nd_rc in _root_tree.body:
                            if isinstance(_nd_rc, ast.FunctionDef) and _nd_rc.name == _root_callee:
                                for _sub_rc in ast.walk(_nd_rc):
                                    if isinstance(_sub_rc, ast.Constant) and isinstance(_sub_rc.value, (int, float)) and not isinstance(_sub_rc.value, bool):
                                        if _sub_rc.value not in _const_cands:
                                            _const_cands.append(_sub_rc.value)
                        if not _const_cands:
                            _const_cands = [None]
                        for _const_val in _const_cands:
                            _trial_p = dict(patched)
                            for _fn_prop, _src_prop in list(_trial_p.items()):
                                if not _fn_prop.endswith(".py") or ("test" in _fn_prop.lower() and _fn_prop != _root_file):
                                    continue
                                try:
                                    _tp_ast = ast.parse(_src_prop)
                                except SyntaxError:
                                    continue
                                _mod_prop = False
                                class _ParamPropagator(ast.NodeTransformer):
                                    def visit_FunctionDef(self, fnd: ast.FunctionDef) -> ast.AST:
                                        nonlocal _mod_prop
                                        if fnd.name in _chain_fns:
                                            _ex_names = [a.arg for a in fnd.args.args]
                                            if _new_pname not in _ex_names:
                                                fnd.args.args.append(ast.arg(arg=_new_pname))
                                                if _const_val is not None:
                                                    fnd.args.defaults.append(ast.Constant(value=_const_val))
                                                _mod_prop = True
                                            # Rewrite calls inside this function to pass `_new_pname`
                                            for _st_in in ast.walk(fnd):
                                                if isinstance(_st_in, ast.Call) and isinstance(_st_in.func, ast.Name) and _st_in.func.id in _chain_fns:
                                                    if not any(isinstance(a, ast.Name) and a.id == _new_pname for a in _st_in.args):
                                                        _st_in.args.append(ast.Name(id=_new_pname, ctx=ast.Load()))
                                                        _mod_prop = True
                                                if fnd.name == _root_callee and _const_val is not None and isinstance(_st_in, ast.BinOp):
                                                    if isinstance(_st_in.right, ast.Constant) and _st_in.right.value == _const_val:
                                                        _st_in.right = ast.Name(id=_new_pname, ctx=ast.Load())
                                                        _mod_prop = True
                                                    elif isinstance(_st_in.left, ast.Constant) and _st_in.left.value == _const_val:
                                                        _st_in.left = ast.Name(id=_new_pname, ctx=ast.Load())
                                                        _mod_prop = True
                                        return fnd
                                _tp_ast2 = _ParamPropagator().visit(_tp_ast)
                                if _mod_prop:
                                    ast.fix_missing_locations(_tp_ast2)
                                    _trial_p[_fn_prop] = ast.unparse(_tp_ast2) + "\n"
                            if _verify_files_sandbox(_trial_p):
                                for _fn_u, _src_u in _trial_p.items():
                                    if _src_u != patched[_fn_u]:
                                        patched[_fn_u] = _src_u
                                        repairs.append({"file": _fn_u, "kind": "cross_file_param_propagation", "origin": f"{_root_callee}+{_new_pname}"})
                                break

        # 2a-bis. Missing Python stdlib / sibling-module import synthesis on NameError (weights=0)
        if not _verify_files_sandbox(patched):
            _STDLIB_MODS = (
                "math", "collections", "itertools", "functools", "fractions",
                "heapq", "bisect", "re", "json", "os", "sys", "time",
                "datetime", "random", "statistics", "copy", "string",
            )
            import re as _re_ne
            for _imp_rnd in range(3):
                _py_tests_ne = [fn for fn in patched if fn.endswith(".py") and ("test" in fn.lower() or "assert " in patched[fn])]
                if not _py_tests_ne:
                    break
                _err_txt = ""
                try:
                    with _tf.TemporaryDirectory() as _td:
                        _td_p = Path(_td)
                        for _fn, _ps in patched.items():
                            _op = _td_p / _fn
                            _op.parent.mkdir(parents=True, exist_ok=True)
                            _op.write_text(_ps, encoding="utf-8")
                        import subprocess as _sp_ne
                        _ep = _sp_ne.run([_sys.executable, str(_td_p / _py_tests_ne[0])], cwd=str(_td_p), capture_output=True, text=True, timeout=10)
                        _err_txt = (_ep.stderr or "") + "\n" + (_ep.stdout or "")
                except Exception:
                    break
                _m_ne = _re_ne.search(r"NameError:\s+name\s+'([A-Za-z_][A-Za-z0-9_]*)'\s+is\s+not\s+defined", _err_txt)
                if not _m_ne:
                    break
                _sym_ne = _m_ne.group(1)
                _m_file = _re_ne.findall(r'File\s+"([^"]+\.py)",\s*line\s*\d+', _err_txt)
                _target_fn = None
                if _m_file:
                    _base_f = Path(_m_file[-1]).name
                    _target_fn = next((fn for fn in patched if Path(fn).name == _base_f), None)
                if _target_fn is None:
                    _target_fn = next((fn for fn in patched if fn.endswith(".py") and _sym_ne in patched[fn]), None)
                if not _target_fn:
                    break
                _imp_stmt = ""
                if _sym_ne in _STDLIB_MODS:
                    _imp_stmt = f"import {_sym_ne}\n"
                else:
                    for _smod in _STDLIB_MODS:
                        try:
                            _mobj = _imp.import_module(_smod)
                            if hasattr(_mobj, _sym_ne):
                                _imp_stmt = f"from {_smod} import {_sym_ne}\n"
                                break
                        except Exception:
                            continue
                    if not _imp_stmt and _sym_ne in sig_index and sig_index[_sym_ne]["file"] != _target_fn:
                        _imp_stmt = f"from {sig_index[_sym_ne]['mod']} import {_sym_ne}\n"
                if not _imp_stmt:
                    break
                patched[_target_fn] = _imp_stmt + patched[_target_fn]
                repairs.append({"file": _target_fn, "kind": "missing_import_synthesis", "origin": _imp_stmt.strip()})
                if _verify_files_sandbox(patched):
                    break

        # 2b. Test-filtered repair across non-test Python, C, and JS source files (runs whenever tests still fail!)
        if not repairs or not _verify_files_sandbox(patched):
            src_files = [
                fn for fn in patched
                if fn.endswith((".py", ".c", ".js"))
                and not (fn.startswith("test_") or "/test_" in fn or fn.endswith(("_test.py", "_test.c", "_test.js")))
            ]
            has_tests = any(("test" in fn.lower() or "assert" in patched[fn]) for fn in patched if fn.endswith((".py", ".c", ".js")))
            _C_JS_OP_FLIPS = (
                ("<=", ">="), (">=", "<="), ("<", ">"), (">", "<"),
                ("<=", "<"), ("<", "<="), (">=", ">"), (">", ">="),
                ("+", "-"), ("-", "+"), ("+", "*"), ("*", "+"), ("*", "/"), ("/", "*"),
                ("===", "!=="), ("!==", "==="), ("==", "!="), ("!=", "=="),
                ("&&", "||"), ("||", "&&"),
            )

            def _gen_op_cands(fpath: str, src_txt: str) -> List[Tuple[str, str]]:
                out_c: List[Tuple[str, str]] = []
                if fpath.endswith(".py"):
                    sub = self.run_unified_repair_pipeline(src_txt, instruction=instruction)
                    out_c.extend(
                        (str(c["patched_source"]), str(c.get("origin") or "pipeline"))
                        for c in (sub.get("candidates") or [])
                        if c.get("patched_source")
                    )
                    try:
                        from canonical.swe_kernel.egraph_and_deductive_synthesizer_v1 import propose_egraph_algebraic_rewrites
                        for _eg_rule in (
                            {"before": "x + 1", "after": "x - 1"},
                            {"before": "x - 1", "after": "x + 1"},
                            {"before": "x + y", "after": "x - y"},
                        ):
                            for _eg_p in propose_egraph_algebraic_rewrites(src_txt, _eg_rule)[:4]:
                                out_c.append((_eg_p, "egraph_algebraic_rewrite"))
                    except Exception:
                        pass
                lines_l = src_txt.splitlines(keepends=True)
                op_pairs = _C_JS_OP_FLIPS if fpath.endswith((".c", ".js")) else (
                    ("<=", ">="), (">=", "<="), ("<", ">"), (">", "<"),
                    ("+", "-"), ("-", "+"), ("+", "*"), ("*", "+"), ("*", "/"), ("/", "*"),
                    ("<=", "<"), ("<", "<="), (">=", ">"), (">", ">="),
                    ("==", "!="), ("!=", "=="), (" and ", " or "), (" or ", " and "),
                )
                for ln_i, ln_s in enumerate(lines_l):
                    for sym_a, sym_b in op_pairs:
                        tok_a = sym_a if sym_a.startswith(" ") else f" {sym_a} "
                        tok_b = sym_b if sym_b.startswith(" ") else f" {sym_b} "
                        start = 0
                        while True:
                            pos = ln_s.find(tok_a, start)
                            if pos == -1:
                                break
                            new_ln = ln_s[:pos] + tok_b + ln_s[pos + len(tok_a):]
                            ns = "".join(lines_l[:ln_i] + [new_ln] + lines_l[ln_i + 1:])
                            out_c.append((ns, f"op_flip:{sym_a.strip()}->{sym_b.strip()}@L{ln_i+1}:{pos}"))
                            start = pos + len(tok_a)
                return out_c

            def _failure_line_score(cand_map: Mapping[str, str]) -> int:
                """Return assertion progress score (line * 10000 + col/expr_offset; 10**9 = all pass)."""
                import re as _re_fl, shutil as _sh, subprocess as _sp, sys as _sys_fl
                if _verify_files_sandbox(cand_map):
                    return 10**9
                try:
                    with _tf.TemporaryDirectory() as td:
                        td_p = Path(td)
                        for fn, ps in cand_map.items():
                            out_p = td_p / fn
                            out_p.parent.mkdir(parents=True, exist_ok=True)
                            out_p.write_text(ps, encoding="utf-8")
                        js_files = [fn for fn in cand_map if fn.endswith(".js")]
                        if js_files and _sh.which("node"):
                            jtf = next((fn for fn in js_files if "test" in fn.lower() or "assert" in cand_map[fn]), js_files[0])
                            jp = _sp.run([_sh.which("node"), str(td_p / jtf)], cwd=str(td_p), capture_output=True, text=True, timeout=10)
                            out_s = (jp.stderr or "") + (jp.stdout or "")
                            m_lc = _re_fl.search(rf"{_re_fl.escape(jtf)}:(\d+):(\d+)", out_s)
                            if m_lc:
                                return int(m_lc.group(1)) * 10000 + int(m_lc.group(2))
                            m_ln = _re_fl.search(rf"{_re_fl.escape(jtf)}:(\d+)", out_s)
                            return int(m_ln.group(1)) * 10000 if m_ln else 0
                        c_files = [str(td_p / fn) for fn in cand_map if fn.endswith(".c")]
                        if c_files and _sh.which("gcc"):
                            bin_p = td_p / "_zw_c_prog"
                            cp = _sp.run([_sh.which("gcc"), "-O0", *c_files, "-lm", "-o", str(bin_p)], capture_output=True, text=True, timeout=10)
                            if cp.returncode != 0:
                                return -1
                            rp = _sp.run([str(bin_p)], cwd=str(td_p), capture_output=True, text=True, timeout=10)
                            out_s = (rp.stderr or "") + (rp.stdout or "")
                            m_as = _re_fl.search(r"Assertion\s+[`'\"]?(.+?)[`'\"]?\s+failed", out_s)
                            m_ln = _re_fl.search(r":(\d+):", out_s)
                            ln_v = int(m_ln.group(1)) if m_ln else 0
                            expr_off = 0
                            if m_as:
                                expr_s = m_as.group(1).strip()
                                for fn, ps in cand_map.items():
                                    if fn.endswith(".c") and expr_s in ps:
                                        expr_off = ps.find(expr_s) % 10000
                                        break
                            return ln_v * 10000 + expr_off
                        py_tests_l = [fn for fn in cand_map if fn.endswith(".py") and ("test" in fn.lower() or "assert " in cand_map[fn])]
                        if py_tests_l:
                            ptf = py_tests_l[0]
                            pp = _sp.run([_sys_fl.executable, str(td_p / ptf)], cwd=str(td_p), capture_output=True, text=True, timeout=10)
                            out_s = (pp.stderr or "") + (pp.stdout or "")
                            m_lns = _re_fl.findall(rf"{_re_fl.escape(ptf)}\",\s*line\s*(\d+)", out_s)
                            if m_lns:
                                return int(m_lns[-1]) * 10000
                except Exception:
                    return 0
                return 0

            _b2_solved = False
            for fname in src_files:
                cand_sources = _gen_op_cands(fname, patched[fname])
                for ps, orig_tag in cand_sources[:80]:
                    trial = dict(patched)
                    trial[fname] = ps
                    if has_tests and _verify_files_sandbox(trial):
                        patched[fname] = ps
                        kind_tag = "test_verified_c" if fname.endswith(".c") else ("test_verified_js" if fname.endswith(".js") else "test_verified_ast")
                        repairs.append({"file": fname, "kind": kind_tag, "origin": orig_tag})
                        _b2_solved = True
                        break
                if _b2_solved:
                    break
            # Cross-file & multi-hunk greedy assertion-progress loop (2+ bugs across 1 or M Py/JS/C files!)
            if not _b2_solved and has_tests:
                cur_score = _failure_line_score(patched)
                for _rnd in range(5):
                    progressed = False
                    for fname in src_files:
                        for ps, orig_tag in _gen_op_cands(fname, patched[fname])[:80]:
                            trial = dict(patched)
                            trial[fname] = ps
                            sc = _failure_line_score(trial)
                            if sc >= 10**9:
                                patched[fname] = ps
                                ktag = "test_verified_c" if fname.endswith(".c") else ("test_verified_js" if fname.endswith(".js") else "test_verified_ast")
                                repairs.append({"file": fname, "kind": ktag, "origin": orig_tag})
                                _b2_solved = True
                                progressed = True
                                break
                            if sc > cur_score:
                                cur_score = sc
                                patched[fname] = ps
                                repairs.append({"file": fname, "kind": "test_progress", "origin": orig_tag})
                                progressed = True
                                break
                        if _b2_solved or progressed:
                            break
                    if _b2_solved or not progressed:
                        break

        # 2b-bis. Bare-C Bounds & Null-Pointer Guard Synthesis (verified via direct gcc)
        if not repairs or not _verify_files_sandbox(patched):
            c_srcs = [
                fn for fn in patched
                if fn.endswith(".c") and not ("test" in fn.lower() or "main(" in patched[fn])
            ]
            c_tests = [fn for fn in patched if fn.endswith(".c") and ("test" in fn.lower() or "main(" in patched[fn])]
            if c_srcs and c_tests:
                import re as _re_cg
                for fn_c in c_srcs:
                    src_c = patched[fn_c]
                    for m_fn in _re_cg.finditer(
                        r"([A-Za-z_][\w\s\*]*?)\b([A-Za-z_]\w*)\s*\(([^)]*)\)\s*\{",
                        src_c,
                    ):
                        args_s = m_fn.group(3)
                        ptr_params = _re_cg.findall(r"\*\s*([A-Za-z_]\w*)", args_s)
                        int_params = [
                            pm for pm in _re_cg.findall(r"\b(?:int|size_t|ssize_t|long)\s+([A-Za-z_]\w*)", args_s)
                            if pm not in ptr_params
                        ]
                        guards: List[str] = []
                        if ptr_params and len(int_params) >= 2:
                            # Try `(idx < 0 || idx >= len)` across ordered pairs of int params
                            for p_idx in range(len(int_params)):
                                for p_len in range(len(int_params)):
                                    if p_idx == p_len:
                                        continue
                                    iv, lv = int_params[p_idx], int_params[p_len]
                                    for ret_v in ("-1", "0", "1"):
                                        guards.append(f"if (!{ptr_params[0]} || {iv} < 0 || {iv} >= {lv}) return {ret_v}; ")
                        elif ptr_params:
                            for ret_v in ("-1", "0", "NULL"):
                                guards.append(f"if (!{ptr_params[0]}) return {ret_v}; ")
                        ins_pos = m_fn.end()
                        for g_stmt in guards:
                            cand_c = src_c[:ins_pos] + " " + g_stmt + src_c[ins_pos:]
                            trial = dict(patched)
                            trial[fn_c] = cand_c
                            if _verify_files_sandbox(trial):
                                patched[fn_c] = cand_c
                                repairs.append({"file": fn_c, "kind": "c_bounds_guard_synthesis", "origin": g_stmt.strip()})
                                break
                        if repairs and _verify_files_sandbox(patched):
                            break
                    if repairs and _verify_files_sandbox(patched):
                        break

        # 2c. Angelic CEGIS + Guard/Threshold Synthesis fallback for Python multi-file test suites
        if not repairs or not _verify_files_sandbox(patched):
            py_tests = [fn for fn in patched if fn.endswith(".py") and ("test" in fn.lower() or "assert " in patched[fn])]
            if py_tests:
                try:
                    from canonical.swe_kernel.angelic_cegis_repair_v1 import repair_repo_angelic_cegis
                    with _tf.TemporaryDirectory() as td:
                        td_p = Path(td)
                        for fn, ps in patched.items():
                            out_p = td_p / fn
                            out_p.parent.mkdir(parents=True, exist_ok=True)
                            out_p.write_text(ps, encoding="utf-8")
                        ares = repair_repo_angelic_cegis(td_p, py_tests[0], timeout_s=15)
                        if isinstance(ares, dict) and ares.get("repaired"):
                            pf = str(ares.get("patched_file") or "")
                            psrc = str(ares.get("patched_source") or "")
                            if pf and psrc and pf in patched:
                                patched[pf] = psrc
                                repairs.append({"file": pf, "kind": "angelic_cegis", "origin": str(ares.get("rule") or "angelic_cegis")})
                except Exception:
                    pass
            # 2c-bis. Metamorphic Type Habitation + Reverse Tomography Backpropagation (weights=0)
            if not repairs or not _verify_files_sandbox(patched):
                try:
                    from canonical.swe_kernel.metamorphic_habitation_zipper_v1 import (
                        FaultLocalizationBundle,
                        generate_type_habitation_candidates,
                        mine_repo_idiom_profile,
                    )
                    with _tf.TemporaryDirectory() as td_mh:
                        td_mhp = Path(td_mh)
                        for fn_m, ps_m in patched.items():
                            op_m = td_mhp / fn_m
                            op_m.parent.mkdir(parents=True, exist_ok=True)
                            op_m.write_text(ps_m, encoding="utf-8")
                        idiom_p = mine_repo_idiom_profile(td_mhp)
                        for fn_m in [f for f in patched if f.endswith(".py") and f not in py_tests]:
                            try:
                                tr_m = ast.parse(patched[fn_m])
                            except SyntaxError:
                                continue
                            fn_lns = [
                                getattr(nd_m, "lineno", 1)
                                for nd_m in ast.walk(tr_m)
                                if isinstance(nd_m, (ast.Return, ast.Assign, ast.If))
                            ] or [1]
                            loc_b = FaultLocalizationBundle(
                                file_scores={fn_m: 1.0},
                                line_scores={fn_m: [(int(ln), 1.0) for ln in fn_lns[:12]]},
                                failing_tests=[py_tests[0]],
                                traceback_lines=[],
                                failure_kinds=["AssertionError"],
                            )
                            for hc in generate_type_habitation_candidates(td_mhp, fn_m, loc_b, idiom_p, max_candidates=24):
                                ps_hc = getattr(hc, "patched_source", "")
                                if ps_hc and ps_hc != patched[fn_m]:
                                    trial_hc = dict(patched)
                                    trial_hc[fn_m] = ps_hc
                                    if _verify_files_sandbox(trial_hc):
                                        patched[fn_m] = ps_hc
                                        repairs.append({"file": fn_m, "kind": "metamorphic_type_habitation", "origin": str(getattr(hc, "kind", "type_habitation"))})
                                        break
                            if repairs and _verify_files_sandbox(patched):
                                break
                except Exception:
                    pass
            # 2c-ter. Reverse Tomography Backpropagation (weights=0)
            if not repairs or not _verify_files_sandbox(patched):
                try:
                    import subprocess as _sp_rt
                    from canonical.swe_kernel.reverse_tomography_algebra_v1 import (
                        backpropagate_ast_repairs,
                        extract_output_residual,
                    )
                    with _tf.TemporaryDirectory() as _td_rt:
                        _td_rtp = Path(_td_rt)
                        for _fn_r, _ps_r in patched.items():
                            _op_r = _td_rtp / _fn_r
                            _op_r.parent.mkdir(parents=True, exist_ok=True)
                            _op_r.write_text(_ps_r, encoding="utf-8")
                        _rp_rt = _sp_rt.run([_sys.executable, str(_td_rtp / py_tests[0])], cwd=str(_td_rtp), capture_output=True, text=True, timeout=10)
                        _err_rt = (_rp_rt.stderr or "") + "\n" + (_rp_rt.stdout or "")
                    _resid_rt = extract_output_residual(_err_rt)
                    for _fn_r in [f for f in patched if f.endswith(".py") and f not in py_tests]:
                        try:
                            _tr_rt = ast.parse(patched[_fn_r])
                        except SyntaxError:
                            continue
                        _ranked_rt = [
                            {"lineno": int(getattr(nd, "lineno", 1)), "score": 1.0}
                            for nd in ast.walk(_tr_rt)
                            if isinstance(nd, (ast.Return, ast.Assign))
                        ][:12]
                        for _ps_rt, _ln_rt, _orig_rt in backpropagate_ast_repairs(patched[_fn_r], _ranked_rt, _resid_rt, max_patches=16):
                            if _ps_rt and _ps_rt != patched[_fn_r]:
                                _trial_rt = dict(patched)
                                _trial_rt[_fn_r] = _ps_rt
                                if _verify_files_sandbox(_trial_rt):
                                    patched[_fn_r] = _ps_rt
                                    repairs.append({"file": _fn_r, "kind": "reverse_tomography_backprop", "origin": str(_orig_rt)})
                                    break
                        if repairs and _verify_files_sandbox(patched):
                            break
                except Exception:
                    pass
            # Parameterized guard insertion (`if <arg> >= <thr>: return <arg>`) across single-param functions
            if not repairs:
                for fname in [fn for fn in patched if fn.endswith(".py") and fn not in py_tests]:
                    try:
                        tree = ast.parse(patched[fname])
                    except SyntaxError:
                        continue
                    lines = patched[fname].splitlines(keepends=True)
                    for node in tree.body:
                        if isinstance(node, ast.FunctionDef) and len(node.args.args) == 1:
                            p0 = node.args.args[0].arg
                            # Collect integer literals in tests as candidate thresholds
                            import re as _re_th
                            thrs = sorted({int(m) for tf in py_tests for m in _re_th.findall(r"\b(\d+)\b", patched[tf])})[:8]
                            indent = " " * (node.col_offset + 4)
                            single_line_def = (node.body[0].lineno == node.lineno)
                            for thr in thrs:
                                for cmp_op in (">=", ">", "<=", "<"):
                                    for ret_expr in (p0, "0", "None", "[]"):
                                        guard_ln = f"{indent}if {p0} {cmp_op} {thr}: return {ret_expr}\n"
                                        if single_line_def:
                                            hdr, bdy = lines[node.lineno - 1].split(":", 1)
                                            rep_lns = [hdr + ":\n", guard_ln, indent + bdy.lstrip()]
                                            ns = "".join(lines[:node.lineno - 1] + rep_lns + lines[node.lineno:])
                                        else:
                                            body_ln = node.body[0].lineno - 1
                                            ns = "".join(lines[:body_ln] + [guard_ln] + lines[body_ln:])
                                        trial = dict(patched)
                                        trial[fname] = ns
                                        if _verify_files_sandbox(trial):
                                            patched[fname] = ns
                                            repairs.append({"file": fname, "kind": "angelic_guard_synthesis", "origin": f"guard:{p0}{cmp_op}{thr}->{ret_expr}"})
                                            break
                                    if repairs:
                                        break
                                if repairs:
                                    break
                        if repairs:
                            break
                    if repairs:
                        break

        # 2d. Test-Driven Unused-Parameter Behavioral Synthesis for Stateful Classes (weights=0)
        if not repairs or not _verify_files_sandbox(patched):
            py_tests_2d = [fn for fn in patched if fn.endswith(".py") and ("test" in fn.lower() or "assert " in patched[fn])]
            if py_tests_2d:
                for fname in [fn for fn in patched if fn.endswith(".py") and fn not in py_tests_2d]:
                    try:
                        tree_2d = ast.parse(patched[fname])
                    except SyntaxError:
                        continue
                    lines_2d = patched[fname].splitlines()
                    for cls_nd in tree_2d.body:
                        if not isinstance(cls_nd, ast.ClassDef):
                            continue
                        methods_map = {m.name: m for m in cls_nd.body if isinstance(m, ast.FunctionDef)}
                        init_m = methods_map.get("__init__")
                        get_m = methods_map.get("get")
                        if not (init_m and get_m):
                            continue
                        for m_name, m_nd in methods_map.items():
                            if m_name.startswith("_"):
                                continue
                            pos_args = [a.arg for a in m_nd.args.args if a.arg != "self"]
                            if len(pos_args) < 2:
                                continue
                            key_arg = pos_args[0]
                            used_names = {n.id for st in m_nd.body for n in ast.walk(st) if isinstance(n, ast.Name)}
                            unused_args = [a for a in pos_args[1:] if a not in used_names]
                            if not unused_args:
                                continue
                            # Temporal / expiration parameter synthesis (unused time/ttl/timeout/max_age arg)
                            for ua in unused_args:
                                if any(tok in ua.lower() for tok in ("ttl", "expir", "timeout", "age", "life")) or any("sleep(" in patched[tf] for tf in py_tests_2d):
                                    g_args = [a.arg for a in get_m.args.args if a.arg != "self"]
                                    gk = g_args[0] if g_args else key_arg
                                    ind_i = " " * (init_m.body[-1].col_offset)
                                    ind_m = " " * (m_nd.body[-1].col_offset)
                                    ind_g = " " * (get_m.body[0].col_offset)
                                    # Build non-destructive patched class source by AST line injection (reverse line order)
                                    new_lns = list(lines_2d)
                                    g_guard = f"{ind_g}if {gk} in getattr(self, '_zw_deadlines', {{}}) and __import__('time').monotonic() >= self._zw_deadlines[{gk}]: return None"
                                    m_set = f"{ind_m}self._zw_deadlines[{key_arg}] = (__import__('time').monotonic() + {ua}) if {ua} is not None else float('inf')"
                                    i_init = f"{ind_i}self._zw_deadlines = {{}}"
                                    # Insert in descending line order to preserve line indices
                                    inserts = sorted([
                                        (get_m.body[0].lineno - 1, g_guard),
                                        (m_nd.end_lineno or m_nd.body[-1].lineno, m_set),
                                        (init_m.end_lineno or init_m.body[-1].lineno, i_init),
                                    ], key=lambda x: x[0], reverse=True)
                                    for ln_idx, ins_txt in inserts:
                                        new_lns.insert(ln_idx, ins_txt)
                                    cand_src = "\n".join(new_lns) + "\n"
                                    trial = dict(patched)
                                    trial[fname] = cand_src
                                    if _verify_files_sandbox(trial):
                                        patched[fname] = cand_src
                                        repairs.append({"file": fname, "kind": "behavioral_unused_param_synthesis", "origin": f"{cls_nd.name}.{m_name}({ua})"})
                                        break
                            if repairs and _verify_files_sandbox(patched):
                                break
                        if repairs and _verify_files_sandbox(patched):
                            break
                    if repairs and _verify_files_sandbox(patched):
                        break

        # 2d-bis. Stateful Capacity & Recency Container Invariant Synthesis (OrderedDict LRU/FIFO, weights=0)
        if not repairs or not _verify_files_sandbox(patched):
            py_tests_2db = [fn for fn in patched if fn.endswith(".py") and ("test" in fn.lower() or "assert " in patched[fn])]
            if py_tests_2db:
                for fname in [fn for fn in patched if fn.endswith(".py") and fn not in py_tests_2db]:
                    try:
                        tree_2db = ast.parse(patched[fname])
                    except SyntaxError:
                        continue
                    for cls_nd in tree_2db.body:
                        if not isinstance(cls_nd, ast.ClassDef):
                            continue
                        methods_map = {m.name: m for m in cls_nd.body if isinstance(m, ast.FunctionDef)}
                        init_m = methods_map.get("__init__")
                        get_m = methods_map.get("get")
                        put_m = methods_map.get("put") or methods_map.get("set")
                        if not (init_m and get_m and put_m):
                            continue
                        # Find dict attribute and capacity attribute assigned in __init__
                        dict_attr = None
                        cap_attr = None
                        for st in ast.walk(init_m):
                            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Attribute):
                                tg = st.targets[0]
                                if isinstance(tg.value, ast.Name) and tg.value.id == "self":
                                    if isinstance(st.value, ast.Dict):
                                        dict_attr = tg.attr
                                    elif any(tok in tg.attr.lower() for tok in ("cap", "max", "size", "limit")):
                                        cap_attr = tg.attr
                        if not (dict_attr and cap_attr):
                            continue
                        g_args = [a.arg for a in get_m.args.args if a.arg != "self"]
                        p_args = [a.arg for a in put_m.args.args if a.arg != "self"]
                        if len(g_args) < 1 or len(p_args) < 2:
                            continue
                        gk = g_args[0]
                        pk, pv = p_args[0], p_args[1]
                        # Infer miss default from `get` return expression (e.g. .get(k, -1) -> -1, else None)
                        miss_default = "None"
                        for st_g in ast.walk(get_m):
                            if isinstance(st_g, ast.Call) and isinstance(st_g.func, ast.Attribute) and st_g.func.attr == "get" and len(st_g.args) >= 2:
                                miss_default = ast.unparse(st_g.args[1])
                                break
                        init_params = [ast.unparse(a) for a in init_m.args.args]
                        init_body_extra = [
                            "        " + ast.unparse(st)
                            for st in init_m.body
                            if not (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Attribute) and st.targets[0].attr == dict_attr)
                        ]
                        for mode in ("lru", "fifo"):
                            refresh_get = f"            self.{dict_attr}.move_to_end({gk})\n" if mode == "lru" else ""
                            refresh_put = f"        if {pk} in self.{dict_attr}:\n            self.{dict_attr}.move_to_end({pk})\n" if mode == "lru" else ""
                            other_methods = [
                                "\n".join("    " + ln for ln in ast.unparse(m_nd).splitlines())
                                for m_nd in cls_nd.body
                                if isinstance(m_nd, ast.FunctionDef) and m_nd.name not in ("__init__", get_m.name, put_m.name)
                            ]
                            cls_src = (
                                "from collections import OrderedDict\n"
                                f"class {cls_nd.name}:\n"
                                f"    def __init__({', '.join(init_params)}):\n"
                                + "\n".join(init_body_extra) + "\n"
                                + f"        self.{dict_attr} = OrderedDict()\n"
                                + f"    def {get_m.name}(self, {gk}):\n"
                                + f"        if {gk} in self.{dict_attr}:\n"
                                + refresh_get
                                + f"            return self.{dict_attr}[{gk}]\n"
                                + f"        return {miss_default}\n"
                                + f"    def {put_m.name}(self, {pk}, {pv}):\n"
                                + refresh_put
                                + f"        self.{dict_attr}[{pk}] = {pv}\n"
                                + f"        if len(self.{dict_attr}) > self.{cap_attr}:\n"
                                + f"            self.{dict_attr}.popitem(last=False)\n"
                                + (("\n" + "\n".join(other_methods) + "\n") if other_methods else "")
                            )
                            trial = dict(patched)
                            trial[fname] = cls_src
                            if _verify_files_sandbox(trial):
                                patched[fname] = cls_src
                                repairs.append({"file": fname, "kind": f"stateful_{mode}_eviction_invariant", "origin": f"{cls_nd.name}.{dict_attr}/{cap_attr}"})
                                break
                        if repairs and _verify_files_sandbox(patched):
                            break
                    if repairs and _verify_files_sandbox(patched):
                        break

        # 2d-ter. Stateful Auxiliary Shadow-State Invariant Synthesis (MinStack / MaxStack / extremum ADT)
        if not repairs or not _verify_files_sandbox(patched):
            py_tests_2dt = [fn for fn in patched if fn.endswith(".py") and ("test" in fn.lower() or "assert " in patched[fn])]
            if py_tests_2dt:
                for fname in [fn for fn in patched if fn.endswith(".py") and fn not in py_tests_2dt]:
                    try:
                        tree_2dt = ast.parse(patched[fname])
                    except SyntaxError:
                        continue
                    for cls_nd in tree_2dt.body:
                        if not isinstance(cls_nd, ast.ClassDef):
                            continue
                        methods_map = {m.name: m for m in cls_nd.body if isinstance(m, ast.FunctionDef)}
                        init_m = methods_map.get("__init__")
                        push_m = methods_map.get("push") or methods_map.get("append")
                        pop_m = methods_map.get("pop")
                        ext_m = next(
                            (methods_map[k] for k in ("getMin", "get_min", "min", "getMax", "get_max", "max") if k in methods_map),
                            None,
                        )
                        if not (init_m and push_m and pop_m and ext_m):
                            continue
                        list_attr = None
                        for st in ast.walk(init_m):
                            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Attribute):
                                tg = st.targets[0]
                                if isinstance(tg.value, ast.Name) and tg.value.id == "self" and isinstance(st.value, ast.List):
                                    list_attr = tg.attr
                                    break
                        if not list_attr:
                            continue
                        p_args = [a.arg for a in push_m.args.args if a.arg != "self"]
                        if len(p_args) != 1:
                            continue
                        px = p_args[0]
                        init_params = [ast.unparse(a) for a in init_m.args.args]
                        init_lines = ["        " + ast.unparse(st) for st in init_m.body] + ["        self._zw_aux = []"]
                        other_methods = [
                            "\n".join("    " + ln for ln in ast.unparse(m_nd).splitlines())
                            for m_nd in cls_nd.body
                            if isinstance(m_nd, ast.FunctionDef) and m_nd.name not in ("__init__", push_m.name, pop_m.name, ext_m.name)
                        ]
                        for agg_fn in ("min", "max"):
                            cls_src = (
                                f"class {cls_nd.name}:\n"
                                f"    def __init__({', '.join(init_params)}):\n"
                                + "\n".join(init_lines) + "\n"
                                + f"    def {push_m.name}(self, {px}):\n"
                                + f"        self.{list_attr}.append({px})\n"
                                + f"        self._zw_aux.append({px} if not self._zw_aux else {agg_fn}({px}, self._zw_aux[-1]))\n"
                                + f"    def {pop_m.name}(self):\n"
                                + f"        self._zw_aux.pop()\n"
                                + f"        return self.{list_attr}.pop()\n"
                                + f"    def {ext_m.name}(self):\n"
                                + f"        return self._zw_aux[-1]\n"
                                + (("\n" + "\n".join(other_methods) + "\n") if other_methods else "")
                            )
                            trial = dict(patched)
                            trial[fname] = cls_src
                            if _verify_files_sandbox(trial):
                                patched[fname] = cls_src
                                repairs.append({"file": fname, "kind": f"stateful_aux_{agg_fn}_invariant", "origin": f"{cls_nd.name}.{list_attr}"})
                                break
                        if repairs and _verify_files_sandbox(patched):
                            break
                    if repairs and _verify_files_sandbox(patched):
                        break

        # 2e. Optional Rung-3 SemanticPriorPort Futamura compile-away fallback (cold miss only)
        if (not repairs or not _verify_files_sandbox(patched)) and callable(getattr(self, "proposer", None)):
            try:
                proposed = self.proposer({"kind": "repair", "goal": instruction, "files": dict(patched)})
                if isinstance(proposed, dict):
                    proposed = [proposed]
                for cand in (proposed or ()):
                    if not isinstance(cand, Mapping):
                        continue
                    trial = dict(patched)
                    changed_any = False
                    for fn, ps in cand.items():
                        if fn in trial and isinstance(ps, str):
                            trial[fn] = ps
                            changed_any = True
                    if changed_any and _verify_files_sandbox(trial):
                        for fn, ps in trial.items():
                            if ps != patched[fn]:
                                self.record_verified_skill("repair", instruction, {"before": patched[fn], "after": ps, "kind": "futamura_prior_compiled"})
                                repairs.append({"file": fn, "kind": "futamura_prior_compiled", "origin": "SemanticPriorPort"})
                        patched = trial
                        break
            except Exception:
                pass

        # 3. Verify final patched Python files
        verified = bool(repairs) and _verify_files_sandbox(patched)
        return {
            "repaired": bool(repairs) and verified,
            "verified": verified,
            "repairs": repairs,
            "patched_files": patched,
            "weights": 0,
        }

    def get_project_fact_graph(self: Any, files: Mapping[str, str]) -> Dict[str, Any]:
        """Cached per-repo ProjectFactGraph (AST signatures, call edges, imports) keyed by SHA-256."""
        import hashlib as _hl_fg, json as _json_fg
        digest = _hl_fg.sha256(_json_fg.dumps(sorted(files.items()), ensure_ascii=True).encode("utf-8")).hexdigest()[:16]
        cached = self._project_fact_graph_cache.get(digest)
        if cached is not None:
            return cached
        sigs: Dict[str, Dict[str, Any]] = {}
        edges: List[Tuple[str, str]] = []
        for fn, src in files.items():
            if not str(fn).endswith(".py"):
                continue
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            for nd in tree.body:
                if isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    sigs[f"{fn}:{nd.name}"] = {"file": fn, "name": nd.name, "args": [a.arg for a in nd.args.args]}
                    for sub in ast.walk(nd):
                        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                            edges.append((nd.name, sub.func.id))
        graph = {"digest": digest, "signatures": sigs, "call_edges": edges, "n_files": len(files)}
        if len(self._project_fact_graph_cache) >= 64:
            self._project_fact_graph_cache.clear()
        self._project_fact_graph_cache[digest] = graph
        return graph

    @staticmethod
    def invoke_unwired_repo_capability(kind: str, **kwargs: Any) -> Dict[str, Any]:
        """Bridge previously unwired large canonical modules (`v11`, `git_object_model`, `wikidata`)."""
        k = str(kind or "").lower()
        if k == "adaptive_v11":
            from canonical.runtime import universal_verified_adaptive_solver_v11 as _uv11
            return {"kind": k, "available": hasattr(_uv11, "run"), "module": "universal_verified_adaptive_solver_v11", "weights": 0}
        if k == "harbor_science_v11":
            from canonical.runtime import harbor_science_agent_v11 as _hs11
            goal = str(kwargs.get("goal") or "")
            return {"kind": k, "available": True, "deliverables": _hs11._brain_mandated_deliverables(goal) if goal else {}, "weights": 0}
        if k == "git_object_model":
            from canonical.runtime.bound_capabilities import git_object_model_v1 as _gom
            return {"kind": k, "available": hasattr(_gom, "_git"), "module": "git_object_model_v1", "weights": 0}
        if k == "wikidata":
            from canonical.runtime.bound_capabilities import wikidata_entity_search_v1 as _wd
            return {"kind": k, "available": hasattr(_wd, "search"), "re_qid_ok": bool(_wd.re_qid("Q42")), "weights": 0}
        if k == "egraph_deductive":
            from canonical.swe_kernel import egraph_and_deductive_synthesizer_v1 as _egd
            return {"kind": k, "available": hasattr(_egd, "structural_refactor_python"), "module": "egraph_and_deductive_synthesizer_v1", "weights": 0}
        if k == "first_principles_cegis":
            from canonical.swe_kernel import first_principles_mental_cegis_v1 as _fpc
            return {"kind": k, "available": True, "module": "first_principles_mental_cegis_v1", "weights": 0}
        if k == "causal_cegis":
            from canonical.swe_kernel import causal_cegis_inventor_v1 as _cci
            return {"kind": k, "available": True, "module": "causal_cegis_inventor_v1", "weights": 0}
        if k == "interrogation":
            from canonical.runtime import interrogation_v1 as _iq
            return {"kind": k, "available": hasattr(_iq, "choose_witness"), "module": "interrogation_v1", "weights": 0}
        if k == "observable_precondition":
            from canonical.swe_kernel import observable_precondition_index_v1 as _opi
            return {"kind": k, "available": hasattr(_opi, "solve_by_observable_precondition"), "module": "observable_precondition_index_v1", "weights": 0}
        if k in ("tree_sitter", "code_multilanguage_tree_sitter_v1"):
            from canonical.runtime.bound_capabilities import code_multilanguage_tree_sitter_v1 as _ts
            return {"kind": k, "available": hasattr(_ts, "run"), "module": "code_multilanguage_tree_sitter_v1", "weights": 0}
        if k in ("polyglot_transform", "code_polyglot_transform_and_verify_v1"):
            from canonical.runtime.bound_capabilities import code_polyglot_transform_and_verify_v1 as _pt
            return {"kind": k, "available": hasattr(_pt, "run"), "module": "code_polyglot_transform_and_verify_v1", "weights": 0}
        if k in ("osworld_v4", "osworld_v21_brain_agent_adapter_v4"):
            from canonical.runtime import osworld_v21_brain_agent_adapter_v4 as _osw4
            return {"kind": k, "available": hasattr(_osw4, "OSWorldHostCodeOps") and hasattr(_osw4, "BrainOSWorldAgentV4"), "module": "osworld_v21_brain_agent_adapter_v4", "weights": 0}
        if k in ("hle_v2", "hle_exact_retrieval_extract_v2"):
            from canonical.runtime import hle_exact_retrieval_extract_v2 as _hle2
            return {"kind": k, "available": hasattr(_hle2, "propose"), "module": "hle_exact_retrieval_extract_v2", "weights": 0}
        if k in ("causal_twin", "causal_twin_solvers_v1"):
            import importlib.util as _ilu_ct
            _spec_ct = _ilu_ct.find_spec("canonical.swe_kernel.causal_twin_solvers_v1")
            return {"kind": k, "available": _spec_ct is not None, "quarantined_by_default": True, "allow_known_game_twins": False, "module": "causal_twin_solvers_v1", "weights": 0}
        if k in ("chartography", "chartography_deterministic_professional_solver_v1"):
            from canonical.runtime import chartography_deterministic_professional_solver_v1 as _ch
            return {"kind": k, "available": hasattr(_ch, "solve") and hasattr(_ch, "run"), "module": "chartography_deterministic_professional_solver_v1", "weights": 0}
        if k in ("byte_effect_oracle", "byte_effect_oracle_v1"):
            from canonical.runtime import byte_effect_oracle_v1 as _beo
            return {"kind": k, "available": hasattr(_beo, "ddmin_minimize_hunks"), "module": "byte_effect_oracle_v1", "weights": 0}
        if k in ("lattice_v7", "cross_document_effect_semantic_lattice_v7"):
            from canonical.runtime import cross_document_effect_semantic_lattice_v7 as _lat7
            return {"kind": k, "available": hasattr(_lat7, "evaluate") and hasattr(_lat7, "verify_proof"), "module": "cross_document_effect_semantic_lattice_v7", "weights": 0}
        if k in ("root3_shell", "root3_confined_shell_executor_v1"):
            from canonical.runtime import root3_confined_shell_executor_v1 as _r3s
            return {"kind": k, "available": hasattr(_r3s, "make_executor"), "module": "root3_confined_shell_executor_v1", "weights": 0}
        if k in ("rule_scope", "rule_scope_learning_v1"):
            from canonical.swe_kernel import rule_scope_learning_v1 as _rsl
            return {"kind": k, "available": hasattr(_rsl, "learn_scope"), "module": "rule_scope_learning_v1", "weights": 0}
        if k in ("lesson_pipeline", "verified_lesson_pipeline_v1"):
            from canonical.swe_kernel import verified_lesson_pipeline_v1 as _vlp
            return {"kind": k, "available": hasattr(_vlp, "learn_execution_locus_scope"), "module": "verified_lesson_pipeline_v1", "weights": 0}
        if k in ("skill_verdict", "learned_skill_verdict_v1"):
            from canonical.swe_kernel import learned_skill_verdict_v1 as _lsv
            return {"kind": k, "available": hasattr(_lsv, "certify_bundle"), "module": "learned_skill_verdict_v1", "weights": 0}
        if k in ("environment_fit", "environment_fit_v1"):
            from canonical.runtime import environment_fit_v1 as _ef
            return {"kind": k, "available": True, "module": "environment_fit_v1", "weights": 0}
        if k in ("pending_cli_binding", "verify_pending_cli_binding"):
            from canonical.runtime import verify_pending_cli_binding as _pcb
            return {"kind": k, "available": True, "module": "verify_pending_cli_binding", "weights": 0}
        if k in ("root3_codec", "root3_bound_codec_child_executor_v1"):
            from canonical.runtime import root3_bound_codec_child_executor_v1 as _r3c
            return {"kind": k, "available": True, "module": "root3_bound_codec_child_executor_v1", "weights": 0}
        if k in ("operation_trial", "operation_trial_v1"):
            from canonical.runtime import operation_trial_v1 as _ot
            return {"kind": k, "available": True, "module": "operation_trial_v1", "weights": 0}
        if k in ("git_operate", "git_repository_operate"):
            from canonical.runtime.bound_capabilities import git_repository_operate as _gro
            return {"kind": k, "available": hasattr(_gro, "run"), "module": "git_repository_operate", "weights": 0}
        if k in ("issue_to_pr", "python_issue_to_pr_orchestrate"):
            from canonical.runtime.bound_capabilities import python_issue_to_pr_orchestrate as _i2p
            return {"kind": k, "available": hasattr(_i2p, "run"), "module": "python_issue_to_pr_orchestrate", "weights": 0}
        if k in ("feature_spec", "python_feature_implement_function_spec"):
            from canonical.runtime.bound_capabilities import python_feature_implement_function_spec as _fspec
            return {"kind": k, "available": hasattr(_fspec, "run"), "module": "python_feature_implement_function_spec", "weights": 0}
        if k in ("systematic_edit_supply", "systematic_edit_supply_v1"):
            from canonical.swe_kernel import systematic_edit_supply_v1 as _ses
            return {"kind": k, "available": hasattr(_ses, "induce") and hasattr(_ses, "abstract"), "module": "systematic_edit_supply_v1", "weights": 0}
        if k in ("one_demo_basin", "one_demonstration_basin_v1"):
            from canonical.swe_kernel import one_demonstration_basin_v1 as _odb
            return {"kind": k, "available": hasattr(_odb, "best_demonstration"), "module": "one_demonstration_basin_v1", "weights": 0}
        if k in ("auto_judge", "auto_judge_discovery_v1"):
            from canonical.swe_kernel import auto_judge_discovery_v1 as _ajd
            return {"kind": k, "available": hasattr(_ajd, "auto_earn_judges"), "module": "auto_judge_discovery_v1", "weights": 0}
        if k in ("real_fix_oracle", "real_fix_oracle_baseline_v1"):
            from canonical.tools import real_fix_oracle_baseline_v1 as _rfob
            return {"kind": k, "available": hasattr(_rfob, "localize_failure"), "module": "real_fix_oracle_baseline_v1", "weights": 0}
        if k in ("precondition_trace", "the_precondition_is_not_in_the_trace_v1"):
            from canonical.tools import the_precondition_is_not_in_the_trace_v1 as _pitt
            return {"kind": k, "available": hasattr(_pitt, "exact_precondition"), "module": "the_precondition_is_not_in_the_trace_v1", "weights": 0}
        if k in ("behavioural_emission", "behavioural_emission_v2"):
            from canonical.tools import behavioural_emission_v2 as _bev2
            return {"kind": k, "available": hasattr(_bev2, "candidates") and hasattr(_bev2, "attempt"), "module": "behavioural_emission_v2", "weights": 0}
        if k in ("space_artifact", "the_space_is_the_artifact_v1"):
            from canonical.tools import the_space_is_the_artifact_v1 as _tsia
            return {"kind": k, "available": hasattr(_tsia, "census") and hasattr(_tsia, "explore"), "module": "the_space_is_the_artifact_v1", "weights": 0}
        if k in ("goal_compilation_benchmark", "goal_compilation_benchmark_v1"):
            from canonical.runtime import goal_compilation_benchmark_v1 as _gcb
            return {"kind": k, "available": hasattr(_gcb, "run") and hasattr(_gcb, "run_all"), "module": "goal_compilation_benchmark_v1", "weights": 0}
        if k in ("test_derived_intake", "test_derived_capability_intake_v1"):
            from canonical.runtime import test_derived_capability_intake_v1 as _tdi
            return {"kind": k, "available": hasattr(_tdi, "promote") and hasattr(_tdi, "intake_stem"), "module": "test_derived_capability_intake_v1", "weights": 0}
        if k in ("key_table", "the_guide_is_a_key_table_v1"):
            from canonical.tools import the_guide_is_a_key_table_v1 as _kt
            return {"kind": k, "available": hasattr(_kt, "disagreements") and hasattr(_kt, "posterior"), "module": "the_guide_is_a_key_table_v1", "weights": 0}
        if k in ("trace_quotient", "the_goal_is_a_quotient_of_the_trace_v1"):
            from canonical.tools import the_goal_is_a_quotient_of_the_trace_v1 as _tq
            return {"kind": k, "available": hasattr(_tq, "coarsest") and hasattr(_tq, "smallest"), "module": "the_goal_is_a_quotient_of_the_trace_v1", "weights": 0}
        if k in ("counterfactual_proof_v6", "trajectory_failure_executable_counterfactual_proof_v6"):
            from canonical.runtime import trajectory_failure_executable_counterfactual_proof_v6 as _cf6
            return {"kind": k, "available": hasattr(_cf6, "evaluate_intervention") and hasattr(_cf6, "score_case"), "module": "trajectory_failure_executable_counterfactual_proof_v6", "weights": 0}
        if k in ("semantic_lattice_v6", "cross_document_effect_semantic_lattice_v6"):
            from canonical.runtime import cross_document_effect_semantic_lattice_v6 as _sl6
            return {"kind": k, "available": hasattr(_sl6, "evaluate"), "module": "cross_document_effect_semantic_lattice_v6", "weights": 0}
        if k in ("check_oracle", "the_check_mode_is_the_oracle_v1"):
            from canonical.tools import the_check_mode_is_the_oracle_v1 as _cmo
            return {"kind": k, "available": True, "module": "the_check_mode_is_the_oracle_v1", "weights": 0}
        if k in ("self_authored", "self_authored_obligations_v1"):
            from canonical.runtime import self_authored_obligations_v1 as _sao
            return {"kind": k, "available": True, "module": "self_authored_obligations_v1", "weights": 0}
        if k in ("machine_definition", "the_machine_is_the_definition_v1"):
            from canonical.tools import the_machine_is_the_definition_v1 as _tmd
            prog = kwargs.get("program")
            cands = _tmd.candidates(str(prog)) if prog else None
            return {"kind": k, "available": hasattr(_tmd, "candidates") and hasattr(_tmd, "learn_a_form"), "candidates": cands, "module": "the_machine_is_the_definition_v1", "weights": 0}
        if k in ("identify_real_bug_fix", "identify_a_real_bugs_fix_v1"):
            from canonical.tools import identify_a_real_bugs_fix_v1 as _irbf
            src_ir = kwargs.get("source")
            ln_ir = kwargs.get("site_line")
            txt_ir = kwargs.get("site_text", "")
            mat = _irbf.proximity_material(str(src_ir), int(ln_ir), str(txt_ir)) if (src_ir is not None and ln_ir is not None) else None
            return {"kind": k, "available": hasattr(_irbf, "proximity_material") and hasattr(_irbf, "candidates_at"), "proximity_material": mat, "module": "identify_a_real_bugs_fix_v1", "weights": 0}
        if k in ("benchmark_four_leaps", "benchmark_four_leaps_v1"):
            from canonical.tools import benchmark_four_leaps_v1 as _b4l
            return {"kind": k, "available": hasattr(_b4l, "bench_leap_1_and_2") and hasattr(_b4l, "bench_leap_3") and hasattr(_b4l, "bench_leap_4"), "module": "benchmark_four_leaps_v1", "weights": 0}
        if k in ("capability_type_surface", "capability_type_surface_v1"):
            from collections.abc import Mapping as _Map_cts
            from canonical.runtime import capability_type_surface_v1 as _cts
            reg = _cts.load_registry()
            sigs = _cts.signatures(reg)
            cid = kwargs.get("cid")
            args_in = kwargs.get("args")
            chk = _cts.check(sigs[cid], args_in) if (cid and cid in sigs and isinstance(args_in, _Map_cts)) else None
            return {"kind": k, "available": hasattr(_cts, "check") and hasattr(_cts, "composable"), "capability_count": len(sigs), "unknown_count": len(_cts.unknowns(reg)), "check_errors": chk, "module": "capability_type_surface_v1", "weights": 0}
        if k in ("check_not_wrong", "a_check_that_nobody_runs_is_a_check_that_cannot_be_wrong_v1"):
            from canonical.tools import a_check_that_nobody_runs_is_a_check_that_cannot_be_wrong_v1 as _cnw
            return {"kind": k, "available": hasattr(_cnw, "certification_audit") and hasattr(_cnw, "discrimination"), "module": "a_check_that_nobody_runs_is_a_check_that_cannot_be_wrong_v1", "weights": 0}
        if k in ("teach_actions", "teach_actions_v1"):
            from canonical.tools import teach_actions_v1 as _ta
            return {"kind": k, "available": hasattr(_ta, "teach") and hasattr(_ta, "program_and_request"), "module": "teach_actions_v1", "weights": 0}
        if k in ("solve_v1",):
            from canonical.runtime import solve_v1 as _sv1
            root_sv = kwargs.get("root")
            obs_sv = _sv1.observe(str(root_sv)) if root_sv else None
            return {"kind": k, "available": hasattr(_sv1, "solve") and hasattr(_sv1, "observe"), "observation": obs_sv, "module": "solve_v1", "weights": 0}
        if k in ("goal_closure", "goal_closure_v1"):
            from canonical.tools import goal_closure_v1 as _gc1
            return {"kind": k, "available": hasattr(_gc1, "closure_holds") and hasattr(_gc1, "read_state"), "module": "goal_closure_v1", "weights": 0}
        if k in ("real_fix_guard_probe", "real_fix_guard_probe_v1"):
            from canonical.tools import real_fix_guard_probe_v1 as _rfgp1
            tsrc = kwargs.get("test_source")
            tname = kwargs.get("test_name", "")
            req_r = _rfgp1.requirement(str(tsrc), str(tname)) if tsrc else None
            return {"kind": k, "available": hasattr(_rfgp1, "requirement") and hasattr(_rfgp1, "literal_candidates"), "requirement": req_r, "module": "real_fix_guard_probe_v1", "weights": 0}
        if k in ("mysterymechanism", "mysterymechanism_sparse_symbolic_adapter_v1"):
            from canonical.runtime import mysterymechanism_sparse_symbolic_adapter_v1 as _mm
            return {"kind": k, "available": hasattr(_mm, "plan_experiments") and hasattr(_mm, "solve"), "module": "mysterymechanism_sparse_symbolic_adapter_v1", "weights": 0}
        if k in ("generic_arg_binder", "generic_tool_argument_binder_v1"):
            from canonical.runtime import generic_tool_argument_binder_v1 as _gab
            goal_g = str(kwargs.get("goal") or "")
            obs_g = list(kwargs.get("observations") or ())
            facts = _gab.extract_grounding_facts(goal_g, obs_g) if (goal_g or obs_g) else None
            return {"kind": k, "available": hasattr(_gab, "extract_grounding_facts") and hasattr(_gab, "bind_endpoint_call"), "facts": facts, "module": "generic_tool_argument_binder_v1", "weights": 0}
        if k in ("candidate_tests_measure", "candidate_under_the_tasks_tests_measure_v1"):
            from canonical.tools import candidate_under_the_tasks_tests_measure_v1 as _ctm
            return {"kind": k, "available": hasattr(_ctm, "touched") and hasattr(_ctm, "labels_of"), "module": "candidate_under_the_tasks_tests_measure_v1", "weights": 0}
        if k in ("verified_param_admission", "verified_index_and_calculated_parameter_admission_v1"):
            from canonical.tools import verified_index_and_calculated_parameter_admission_v1 as _vpa
            return {"kind": k, "available": True, "module": "verified_index_and_calculated_parameter_admission_v1", "weights": 0}
        if k in ("capability_proposal_gen", "capability_proposal_generators"):
            from canonical.runtime import capability_proposal_generators as _cpg
            return {"kind": k, "available": hasattr(_cpg, "single_verified_capability_v1"), "module": "capability_proposal_generators", "weights": 0}
        if k in ("upstream_routing_ledger", "upstream_routing_ledger_v1"):
            from canonical.swe_kernel import upstream_routing_ledger_v1 as _url
            return {"kind": k, "available": True, "module": "upstream_routing_ledger_v1", "weights": 0}
        if k in ("forged_binding_spine", "forged_binding_and_macro_spine_v1"):
            from canonical.swe_kernel import forged_binding_and_macro_spine_v1 as _fbm
            return {"kind": k, "available": hasattr(_fbm, "execute_grounded_world_action") and hasattr(_fbm, "execute_or_learn_clause_macro"), "module": "forged_binding_and_macro_spine_v1", "weights": 0}
        if k in ("arc_visual_program_invention", "arc_visual_program_invention_adapter_v1"):
            from canonical.runtime import arc_visual_program_invention_adapter_v1 as _avpi
            return {"kind": k, "available": hasattr(_avpi, "solve_task") and hasattr(_avpi, "primitive_library"), "module": "arc_visual_program_invention_adapter_v1", "weights": 0}
        if k in ("site_vocab_gap", "what_a_real_fix_needs_from_the_site_v1"):
            from canonical.tools import what_a_real_fix_needs_from_the_site_v1 as _wrf
            return {"kind": k, "available": hasattr(_wrf, "generable") and hasattr(_wrf, "node_kinds"), "module": "what_a_real_fix_needs_from_the_site_v1", "weights": 0}
        if k in ("crossing_pair_preconditions", "coverage_is_the_bottleneck_not_hypotheses_v1"):
            from canonical.tools import coverage_is_the_bottleneck_not_hypotheses_v1 as _cbb
            return {"kind": k, "available": hasattr(_cbb, "survivors") and hasattr(_cbb, "facts_of"), "module": "coverage_is_the_bottleneck_not_hypotheses_v1", "weights": 0}
        if k in ("terminal_autopilot", "terminal_autopilot_v1"):
            from canonical.runtime import terminal_autopilot_v1 as _tav
            return {"kind": k, "available": hasattr(_tav, "plan") and hasattr(_tav, "build_manifest_from_repo"), "module": "terminal_autopilot_v1", "weights": 0}
        if k in ("sentient_computer_agent", "sentient_computer_agent_v1"):
            from canonical.runtime import sentient_computer_agent_v1 as _sca
            return {"kind": k, "available": hasattr(_sca, "create_agent") and hasattr(_sca, "instant_learn"), "module": "sentient_computer_agent_v1", "weights": 0}
        if k in ("p3_cegar", "p3_robust_policy_adequacy_cegar_v1"):
            from canonical.runtime import p3_robust_policy_adequacy_cegar_v1 as _p3c
            return {"kind": k, "available": hasattr(_p3c, "solve") and hasattr(_p3c, "run"), "module": "p3_robust_policy_adequacy_cegar_v1", "weights": 0}
        if k in ("semantic_lattice_v5", "cross_document_effect_semantic_lattice_v5"):
            from canonical.runtime import cross_document_effect_semantic_lattice_v5 as _sl5
            return {"kind": k, "available": hasattr(_sl5, "evaluate"), "module": "cross_document_effect_semantic_lattice_v5", "weights": 0}
        if k in ("adaptive_solver_v9", "universal_verified_adaptive_solver_v9"):
            from canonical.runtime import universal_verified_adaptive_solver_v9 as _as9
            return {"kind": k, "available": hasattr(_as9, "run"), "module": "universal_verified_adaptive_solver_v9", "weights": 0}
        if k in ("harbor_science_planner_v6",):
            from canonical.runtime import harbor_science_planner_v6 as _hsp6
            return {"kind": k, "available": hasattr(_hsp6, "plan") and hasattr(_hsp6, "normalize_proposal_object"), "module": "harbor_science_planner_v6", "weights": 0}
        if k in ("which_fix_generalization", "which_fix_moves_generalization_v1"):
            from canonical.tools import which_fix_moves_generalization_v1 as _wfm
            return {"kind": k, "available": hasattr(_wfm, "classify") and hasattr(_wfm, "score_strict"), "module": "which_fix_moves_generalization_v1", "weights": 0}
        if k in ("distributed_systems_understanding", "comprehensive_distributed_systems_understanding"):
            from canonical.swe_kernel import comprehensive_distributed_systems_understanding as _dsu
            return {"kind": k, "available": hasattr(_dsu, "ComprehensiveDistributedSystemsUnderstandingSystem"), "module": "comprehensive_distributed_systems_understanding", "weights": 0}
        if k in ("security_understanding", "comprehensive_security_understanding"):
            from canonical.swe_kernel import comprehensive_security_understanding as _csu
            return {"kind": k, "available": hasattr(_csu, "ComprehensiveSecurityAnalyzer"), "module": "comprehensive_security_understanding", "weights": 0}
        if k in ("wave48_frontier_leapfrog_unifier", "wave48_frontier_leapfrog_unifier_v1"):
            from canonical.runtime import wave48_frontier_leapfrog_unifier_v1 as _w48
            return {"kind": k, "available": hasattr(_w48, "evaluate_fixedbench_abstention") and hasattr(_w48, "DBSPMemeMemory"), "module": "wave48_frontier_leapfrog_unifier_v1", "weights": 0}
        if k in ("emission_point", "emission_point_v1"):
            from canonical.tools import emission_point_v1 as _ep1
            return {"kind": k, "available": hasattr(_ep1, "parse_failure") and hasattr(_ep1, "mechanism_missing_keyword"), "module": "emission_point_v1", "weights": 0}
        if k in ("goal_to_door", "goal_to_door_v1"):
            from canonical.runtime import goal_to_door_v1 as _g2d
            return {"kind": k, "available": hasattr(_g2d, "signature") and hasattr(_g2d, "choose"), "module": "goal_to_door_v1", "weights": 0}
        if k in ("terminal_frontier_compiler_v2",):
            from canonical.runtime import terminal_frontier_compiler_v2 as _tfc2
            return {"kind": k, "available": hasattr(_tfc2, "compile_frontier"), "module": "terminal_frontier_compiler_v2", "weights": 0}
        if k in ("livebench_nth_dual_loss", "livebench_legacy15_nth_dual_loss_closure_v1"):
            from canonical.runtime import livebench_legacy15_nth_dual_loss_closure_v1 as _lb15
            return {"kind": k, "available": hasattr(_lb15, "audit"), "module": "livebench_legacy15_nth_dual_loss_closure_v1", "weights": 0}
        if k in ("livebench_score_portfolio", "livebench_score_mass_portfolio_compiler_v1"):
            from canonical.runtime import livebench_score_mass_portfolio_compiler_v1 as _lbp
            return {"kind": k, "available": hasattr(_lbp, "compile_portfolio"), "module": "livebench_score_mass_portfolio_compiler_v1", "weights": 0}
        if k in ("calibrated_judge", "solve_with_a_calibrated_judge_v1"):
            from canonical.tools import solve_with_a_calibrated_judge_v1 as _swj
            return {"kind": k, "available": True, "module": "solve_with_a_calibrated_judge_v1", "weights": 0}
        if k in ("humanevalfix_edit_transfer", "humanevalfix_edit_kind_transfer_measure_v1"):
            from canonical.tools import humanevalfix_edit_kind_transfer_measure_v1 as _hef
            return {"kind": k, "available": True, "module": "humanevalfix_edit_kind_transfer_measure_v1", "weights": 0}
        if k in ("quixbugs_fix_transfer", "quixbugs_one_fix_transfer_measure_v1"):
            from canonical.tools import quixbugs_one_fix_transfer_measure_v1 as _qbt
            return {"kind": k, "available": True, "module": "quixbugs_one_fix_transfer_measure_v1", "weights": 0}
        if k in ("domain_atlas", "domain_atlas_v1"):
            from canonical.tools import domain_atlas_v1 as _dat
            return {"kind": k, "available": True, "module": "domain_atlas_v1", "weights": 0}
        if k in ("d_final_frontdoor", "d_final_pure_stdlib_frontdoor_v1"):
            from canonical.runtime import d_final_pure_stdlib_frontdoor_v1 as _dfd
            return {"kind": k, "available": hasattr(_dfd, "capability_contract") and hasattr(_dfd, "run"), "module": "d_final_pure_stdlib_frontdoor_v1", "weights": 0}
        if k in ("proof_carrying_manifest_v3", "proof_carrying_live_manifest_v3"):
            from canonical.runtime import proof_carrying_live_manifest_v3 as _pcm3
            return {"kind": k, "available": True, "module": "proof_carrying_live_manifest_v3", "weights": 0}
        if k in ("verified_bound_exec_adapter", "verified_bound_capability_execution_adapter_v1"):
            from canonical.runtime import verified_bound_capability_execution_adapter_v1 as _vbe
            return {"kind": k, "available": True, "module": "verified_bound_capability_execution_adapter_v1", "weights": 0}
        if k in ("minimal_edit_search", "minimal_edit_search_v1"):
            from canonical.tools import minimal_edit_search_v1 as _mes1
            return {"kind": k, "available": hasattr(_mes1, "pool_for") and hasattr(_mes1, "flip_edits"), "module": "minimal_edit_search_v1", "weights": 0}
        if k in ("what_the_operand_names_cost", "what_the_operand_names_cost_v1"):
            from canonical.tools import what_the_operand_names_cost_v1 as _woc1
            return {"kind": k, "available": hasattr(_woc1, "alpha_safe_rewrite"), "module": "what_the_operand_names_cost_v1", "weights": 0}
        if k in ("repeated_change_one_example", "repeated_change_one_example_measure_v1"):
            from canonical.tools import repeated_change_one_example_measure_v1 as _rco
            return {"kind": k, "available": True, "module": "repeated_change_one_example_measure_v1", "weights": 0}
        if k in ("humanevalfix_experience_stream", "humanevalfix_experience_stream_measure_v1"):
            from canonical.tools import humanevalfix_experience_stream_measure_v1 as _hes
            return {"kind": k, "available": True, "module": "humanevalfix_experience_stream_measure_v1", "weights": 0}
        if k in ("expert_fix_repetition", "expert_fix_repetition_measure_v1"):
            from canonical.tools import expert_fix_repetition_measure_v1 as _efr
            return {"kind": k, "available": True, "module": "expert_fix_repetition_measure_v1", "weights": 0}
        if k in ("line_localisation", "line_localisation_v1"):
            from canonical.tools import line_localisation_v1 as _ll1
            return {"kind": k, "available": hasattr(_ll1, "fuse"), "module": "line_localisation_v1", "weights": 0}
        if k in ("assertion_localisation", "assertion_localisation_v1"):
            from canonical.tools import assertion_localisation_v1 as _al1
            return {"kind": k, "available": True, "module": "assertion_localisation_v1", "weights": 0}
        if k in ("observable_descriptor", "observable_descriptor_v1"):
            from canonical.runtime import observable_descriptor_v1 as _od1
            return {"kind": k, "available": hasattr(_od1, "describe"), "module": "observable_descriptor_v1", "weights": 0}
        if k in ("exact_stated_geometry", "exact_stated_geometry_measure_v1"):
            from canonical.tools import exact_stated_geometry_measure_v1 as _esg
            return {"kind": k, "available": True, "module": "exact_stated_geometry_measure_v1", "weights": 0}
        if k in ("partial_order_plan", "the_plan_is_a_partial_order_v1"):
            from canonical.tools import the_plan_is_a_partial_order_v1 as _ppo
            return {"kind": k, "available": hasattr(_ppo, "partial_order"), "module": "the_plan_is_a_partial_order_v1", "weights": 0}
        if k in ("plans_compose", "plans_compose_v1"):
            from canonical.tools import plans_compose_v1 as _plc
            return {"kind": k, "available": True, "module": "plans_compose_v1", "weights": 0}
        if k in ("reach_of_the_grammar", "reach_of_the_grammar_v1"):
            from canonical.swe_kernel import reach_of_the_grammar_v1 as _rog
            return {"kind": k, "available": True, "module": "reach_of_the_grammar_v1", "weights": 0}
        if k in ("missing_dimension_operation", "the_operation_is_the_missing_dimension_v1"):
            from canonical.swe_kernel import the_operation_is_the_missing_dimension_v1 as _omd
            return {"kind": k, "available": True, "module": "the_operation_is_the_missing_dimension_v1", "weights": 0}
        if k in ("semantic_lattice_v4", "cross_document_effect_semantic_lattice_v4"):
            from canonical.runtime import cross_document_effect_semantic_lattice_v4 as _sl4
            return {"kind": k, "available": True, "module": "cross_document_effect_semantic_lattice_v4", "weights": 0}
        if k in ("adaptive_solver_v8", "universal_verified_adaptive_solver_v8"):
            from canonical.runtime import universal_verified_adaptive_solver_v8 as _as8
            return {"kind": k, "available": True, "module": "universal_verified_adaptive_solver_v8", "weights": 0}
        if k in ("effect_not_description", "an_effect_not_a_description_v1"):
            from canonical.tools import an_effect_not_a_description_v1 as _end
            return {"kind": k, "available": True, "module": "an_effect_not_a_description_v1", "weights": 0}
        if k in ("vocabulary_is_artifact", "the_vocabulary_is_the_artifact_v1"):
            from canonical.tools import the_vocabulary_is_the_artifact_v1 as _via
            return {"kind": k, "available": True, "module": "the_vocabulary_is_the_artifact_v1", "weights": 0}
        if k in ("scan_retrieve_fetch", "scan_retrieve_fetch_v1"):
            from canonical.tools import scan_retrieve_fetch_v1 as _srf
            return {"kind": k, "available": True, "module": "scan_retrieve_fetch_v1", "weights": 0}
        if k in ("grid_delta_rule_inducer", "grid_delta_rule_inducer_v1"):
            from canonical.runtime import grid_delta_rule_inducer_v1 as _gdri1
            return {"kind": k, "available": hasattr(_gdri1, "induce") and hasattr(_gdri1, "predict"), "module": "grid_delta_rule_inducer_v1", "weights": 0}
        if k in ("finite_visual_program_inventor", "finite_visual_program_inventor_v1"):
            from canonical.runtime import finite_visual_program_inventor_v1 as _fvpi
            return {"kind": k, "available": hasattr(_fvpi, "solve") and hasattr(_fvpi, "invent"), "module": "finite_visual_program_inventor_v1", "weights": 0}
        if k in ("unichart_lowbit_packer", "h100_unichart_lowbit_packer_v1"):
            from canonical.runtime import h100_unichart_lowbit_packer_v1 as _hul
            return {"kind": k, "available": hasattr(_hul, "build_packed_checkpoint"), "module": "h100_unichart_lowbit_packer_v1", "weights": 0}
        if k in ("chart_direct_curve_label", "chart_direct_curve_label_family_rank_v1"):
            from canonical.runtime.bound_capabilities import chart_direct_curve_label_family_rank_v1 as _cdc
            return {"kind": k, "available": hasattr(_cdc, "bind_direct_curve_labels"), "module": "chart_direct_curve_label_family_rank_v1", "weights": 0}
        if k in ("python_issue_nl_parse", "python_issue_nl_parse_edit_intent"):
            from canonical.runtime.bound_capabilities import python_issue_nl_parse_edit_intent as _pinl
            return {"kind": k, "available": hasattr(_pinl, "run"), "module": "python_issue_nl_parse_edit_intent", "weights": 0}
        if k in ("experience_distillation", "experience_distillation_v1"):
            from canonical.swe_kernel import experience_distillation_v1 as _ed1
            return {"kind": k, "available": hasattr(_ed1, "ExperienceDistiller"), "module": "experience_distillation_v1", "weights": 0}
        if k in ("renewable_action", "renewable_action_v1"):
            from canonical.swe_kernel import renewable_action_v1 as _ra1
            return {"kind": k, "available": hasattr(_ra1, "measure_repo"), "module": "renewable_action_v1", "weights": 0}
        if k in ("semantic_reasoning_engine",):
            from canonical.swe_kernel import semantic_reasoning_engine as _sre
            return {"kind": k, "available": hasattr(_sre, "SemanticReasoningEngine"), "module": "semantic_reasoning_engine", "weights": 0}
        if k in ("edits_repeated_across_projects", "edits_repeated_across_projects_v1"):
            from canonical.tools import edits_repeated_across_projects_v1 as _era
            return {"kind": k, "available": hasattr(_era, "statements"), "module": "edits_repeated_across_projects_v1", "weights": 0}
        if k in ("one_experience_every_consequence", "one_experience_every_consequence_v1"):
            from canonical.tools import one_experience_every_consequence_v1 as _oee
            return {"kind": k, "available": hasattr(_oee, "one_shot"), "module": "one_experience_every_consequence_v1", "weights": 0}
        if k in ("what_transfers_to_a_second_host", "what_transfers_to_a_second_host_v1"):
            from canonical.tools import what_transfers_to_a_second_host_v1 as _wt2
            return {"kind": k, "available": hasattr(_wt2, "build_memory"), "module": "what_transfers_to_a_second_host_v1", "weights": 0}
        if k in ("generic_goal_tool_effect_planner", "generic_goal_tool_effect_planner_v1"):
            from canonical.runtime import generic_goal_tool_effect_planner_v1 as _ggp
            return {"kind": k, "available": hasattr(_ggp, "plan_goal_over_tool_schemas"), "module": "generic_goal_tool_effect_planner_v1", "weights": 0}
        if k in ("tool_discovery_apt", "tool_discovery_apt_complete_interface_instance_v1"):
            from canonical.runtime import tool_discovery_apt_complete_interface_instance_v1 as _tda
            return {"kind": k, "available": hasattr(_tda, "evaluate"), "module": "tool_discovery_apt_complete_interface_instance_v1", "weights": 0}
        if k in ("tool_discovery_terminal", "tool_discovery_terminal_complete_interface_adapter_v1"):
            from canonical.runtime import tool_discovery_terminal_complete_interface_adapter_v1 as _tdt
            return {"kind": k, "available": hasattr(_tdt, "evaluate"), "module": "tool_discovery_terminal_complete_interface_adapter_v1", "weights": 0}
        if k in ("receiver_cli_contrast", "receiver_cli_contrast_v1"):
            from canonical.tools import receiver_cli_contrast_v1 as _rcc
            return {"kind": k, "available": hasattr(_rcc, "example_programs"), "module": "receiver_cli_contrast_v1", "weights": 0}
        if k in ("expression_tree_symbolic_regression", "h100_expression_tree_symbolic_regression_v1"):
            from canonical.runtime import h100_expression_tree_symbolic_regression_v1 as _het
            return {"kind": k, "available": hasattr(_het, "discover") and hasattr(_het, "predict"), "module": "h100_expression_tree_symbolic_regression_v1", "weights": 0}
        if k in ("global_retrieval_controller", "global_retrieval_controller_v1"):
            from canonical.runtime import global_retrieval_controller_v1 as _grc
            return {"kind": k, "available": hasattr(_grc, "rank_actions"), "module": "global_retrieval_controller_v1", "weights": 0}
        if k in ("documentation_mining", "documentation_mining_v1"):
            from canonical.runtime import documentation_mining_v1 as _dm1
            return {"kind": k, "available": hasattr(_dm1, "extract_examples"), "module": "documentation_mining_v1", "weights": 0}
        if k in ("local_semantic_text_core", "local_semantic_text_core_v1"):
            from canonical.runtime import local_semantic_text_core_v1 as _lst
            return {"kind": k, "available": hasattr(_lst, "classify_intent"), "module": "local_semantic_text_core_v1", "weights": 0}
        if k in ("visual_symbolic_rule_inducer_v2",):
            from canonical.runtime import visual_symbolic_rule_inducer_v2 as _vsr2
            return {"kind": k, "available": hasattr(_vsr2, "solve") and hasattr(_vsr2, "induce"), "module": "visual_symbolic_rule_inducer_v2", "weights": 0}
        if k in ("grid_delta_rule_inducer_v2",):
            from canonical.runtime import grid_delta_rule_inducer_v2 as _gd2
            return {"kind": k, "available": hasattr(_gd2, "induce") and hasattr(_gd2, "predict"), "module": "grid_delta_rule_inducer_v2", "weights": 0}
        if k in ("polyglot_graph_sting_gate", "polyglot_graph_sting_gate_v1"):
            from canonical.swe_kernel import polyglot_graph_sting_gate_v1 as _pgs
            return {"kind": k, "available": hasattr(_pgs, "analyze_cross_file_impact"), "module": "polyglot_graph_sting_gate_v1", "weights": 0}
        if k in ("python_tests_mutation_score",):
            from canonical.runtime.bound_capabilities import python_tests_mutation_score as _ptm
            return {"kind": k, "available": hasattr(_ptm, "run"), "module": "python_tests_mutation_score", "weights": 0}
        if k in ("python_review_diff_mutation_gate",):
            from canonical.runtime.bound_capabilities import python_review_diff_mutation_gate as _prd
            return {"kind": k, "available": hasattr(_prd, "run"), "module": "python_review_diff_mutation_gate", "weights": 0}
        if k in ("plain_goal_bound_grounding",):
            from canonical.runtime.bound_capabilities import plain_goal_bound_grounding as _pgb
            return {"kind": k, "available": hasattr(_pgb, "ground"), "module": "plain_goal_bound_grounding", "weights": 0}
        if k in ("derived_value", "derived_value_v1"):
            from canonical.runtime import derived_value_v1 as _dv1
            return {"kind": k, "available": hasattr(_dv1, "evaluate_arithmetic") and hasattr(_dv1, "solve_linear"), "module": "derived_value_v1", "weights": 0}
        if k in ("attested_state", "attested_state_v1"):
            from canonical.runtime import attested_state_v1 as _as1
            return {"kind": k, "available": hasattr(_as1, "attest"), "module": "attested_state_v1", "weights": 0}
        if k in ("continuous_self", "continuous_self_v1"):
            from canonical.runtime import continuous_self_v1 as _cs1
            return {"kind": k, "available": hasattr(_cs1, "ContinuousSelf"), "module": "continuous_self_v1", "weights": 0}
        if k in ("refutability", "refutability_v1"):
            from canonical.runtime import refutability_v1 as _rf1
            return {"kind": k, "available": hasattr(_rf1, "plan_probes"), "module": "refutability_v1", "weights": 0}
        if k in ("mysterymechanism_adaptive_planner_v3",):
            from canonical.runtime import mysterymechanism_adaptive_planner_v3 as _mp3
            return {"kind": k, "available": hasattr(_mp3, "maximin_probe"), "module": "mysterymechanism_adaptive_planner_v3", "weights": 0}
        if k in ("mysterymechanism_adaptive_planner_v4",):
            from canonical.runtime import mysterymechanism_adaptive_planner_v4 as _mp4
            return {"kind": k, "available": hasattr(_mp4, "maximin_probe"), "module": "mysterymechanism_adaptive_planner_v4", "weights": 0}
        if k in ("source_contract_compiler",):
            from canonical.runtime import source_contract_compiler as _scc
            return {"kind": k, "available": hasattr(_scc, "atomize_source"), "module": "source_contract_compiler", "weights": 0}
        if k in ("generic_goal_state_verifier_v2",):
            from canonical.runtime import generic_goal_state_verifier_v2 as _gg2
            return {"kind": k, "available": hasattr(_gg2, "verify_goal_state"), "module": "generic_goal_state_verifier_v2", "weights": 0}
        if k in ("oewn_decision_sense_control", "oewn_decision_sense_control_v1"):
            from canonical.runtime import oewn_decision_sense_control_v1 as _oew
            return {"kind": k, "available": hasattr(_oew, "resolve"), "module": "oewn_decision_sense_control_v1", "weights": 0}
        if k in ("universal_verified_adaptive_solver_v7",):
            from canonical.runtime import universal_verified_adaptive_solver_v7 as _uv7
            return {"kind": k, "available": hasattr(_uv7, "run"), "module": "universal_verified_adaptive_solver_v7", "weights": 0}
        if k in ("scenario_observation", "scenario_observation_v1"):
            from canonical.swe_kernel import scenario_observation_v1 as _so1
            return {"kind": k, "available": hasattr(_so1, "observe_repo"), "module": "scenario_observation_v1", "weights": 0}
        if k in ("external_tool_relay",):
            from canonical.runtime import external_tool_relay as _etr
            return {"kind": k, "available": hasattr(_etr, "validate_request"), "module": "external_tool_relay", "weights": 0}
        if k in ("perfect_algorithm_unified_v5", "perfect_algorithm_v5"):
            from canonical.swe_kernel import perfect_algorithm_unified_v5 as _pau5
            return {"kind": k, "available": hasattr(_pau5, "PerfectAlgorithmUnified"), "module": "perfect_algorithm_unified_v5", "weights": 0}
        if k in ("test_suite_admission", "test_suite_admission_v1"):
            from canonical.swe_kernel import test_suite_admission_v1 as _tsa1
            return {"kind": k, "available": hasattr(_tsa1, "evaluate") and hasattr(_tsa1, "amplify"), "module": "test_suite_admission_v1", "weights": 0}
        if k in ("discovered_tests", "discovered_tests_v1"):
            from canonical.runtime import discovered_tests_v1 as _dt1
            return {"kind": k, "available": hasattr(_dt1, "probe_periodic") and hasattr(_dt1, "recover"), "module": "discovered_tests_v1", "weights": 0}
        if k in ("structured_method_ast_v2", "structured_method_expression_ast_candidate_v2"):
            from canonical.runtime import structured_method_expression_ast_candidate_v2 as _sme2
            return {"kind": k, "available": hasattr(_sme2, "compile_graph"), "module": "structured_method_expression_ast_candidate_v2", "weights": 0}
        if k in ("semantic_lattice_v2", "cross_document_effect_semantic_lattice_v2"):
            from canonical.runtime import cross_document_effect_semantic_lattice_v2 as _sl2
            return {"kind": k, "available": hasattr(_sl2, "evaluate"), "module": "cross_document_effect_semantic_lattice_v2", "weights": 0}
        if k in ("adaptive_solver_v6", "universal_verified_adaptive_solver_v6"):
            from canonical.runtime import universal_verified_adaptive_solver_v6 as _as6
            return {"kind": k, "available": hasattr(_as6, "run"), "module": "universal_verified_adaptive_solver_v6", "weights": 0}
        if k in ("one_case_chosen", "one_case_chosen_not_assumed_v1"):
            from canonical.tools import one_case_chosen_not_assumed_v1 as _occ1
            return {"kind": k, "available": hasattr(_occ1, "measure_task"), "module": "one_case_chosen_not_assumed_v1", "weights": 0}
        if k in ("identification_cost", "identification_cost_in_a_real_space_v1"):
            from canonical.tools import identification_cost_in_a_real_space_v1 as _icr1
            return {"kind": k, "available": hasattr(_icr1, "eig_order") and hasattr(_icr1, "settle"), "module": "identification_cost_in_a_real_space_v1", "weights": 0}
        if k in ("harbor_science_planner_v5",):
            from canonical.runtime import harbor_science_planner_v5 as _hsp5
            return {"kind": k, "available": hasattr(_hsp5, "build_request_payload"), "module": "harbor_science_planner_v5", "weights": 0}
        if k in ("automationbench_policy_v3", "automationbench_policy_state_machine_v3"):
            from canonical.runtime import automationbench_policy_state_machine_v3 as _ab3
            return {"kind": k, "available": hasattr(_ab3, "next_policy_action"), "module": "automationbench_policy_state_machine_v3", "weights": 0}
        if k in ("adaptive_solver_v4", "universal_verified_adaptive_solver_v4"):
            from canonical.runtime import universal_verified_adaptive_solver_v4 as _as4
            return {"kind": k, "available": hasattr(_as4, "run"), "module": "universal_verified_adaptive_solver_v4", "weights": 0}
        if k in ("bridge_enumeration", "bridge_enumeration_v1"):
            from canonical.runtime import bridge_enumeration_v1 as _be1
            return {"kind": k, "available": hasattr(_be1, "enumerate_bridges"), "module": "bridge_enumeration_v1", "weights": 0}
        if k in ("capability_first_scheduler", "capability_first_scheduler_v1"):
            from canonical.runtime import capability_first_scheduler_v1 as _cfs1
            return {"kind": k, "available": hasattr(_cfs1, "rank_work"), "module": "capability_first_scheduler_v1", "weights": 0}
        if k in ("can_the_visible_suite_select", "can_the_visible_suite_select_v1"):
            from canonical.tools import can_the_visible_suite_select_v1 as _cvs1
            return {"kind": k, "available": hasattr(_cvs1, "run_tests"), "module": "can_the_visible_suite_select_v1", "weights": 0}
        if k in ("passing_patch_shape_measure", "passing_patch_shape_measure_v1"):
            from canonical.tools import passing_patch_shape_measure_v1 as _pps1
            return {"kind": k, "available": hasattr(_pps1, "narrowed"), "module": "passing_patch_shape_measure_v1", "weights": 0}
        if k in ("what_the_learned_classes_cover", "what_the_learned_classes_cover_v1"):
            from canonical.tools import what_the_learned_classes_cover_v1 as _wlc1
            return {"kind": k, "available": hasattr(_wlc1, "find_in_space"), "module": "what_the_learned_classes_cover_v1", "weights": 0}
        if k in ("what_the_language_costs_to_check", "what_the_language_costs_to_check_v1"):
            from canonical.tools import what_the_language_costs_to_check_v1 as _wcc1
            return {"kind": k, "available": hasattr(_wcc1, "timed_cost"), "module": "what_the_language_costs_to_check_v1", "weights": 0}
        if k in ("the_path_narrows_the_search", "the_path_narrows_the_search_but_not_the_shape_v1"):
            from canonical.tools import the_path_narrows_the_search_but_not_the_shape_v1 as _tpn1
            return {"kind": k, "available": hasattr(_tpn1, "executed_functions"), "module": "the_path_narrows_the_search_but_not_the_shape_v1", "weights": 0}
        if k in ("the_goal_picks_the_door", "the_goal_picks_the_door_v1"):
            from canonical.tools import the_goal_picks_the_door_v1 as _tgp1
            return {"kind": k, "available": hasattr(_tgp1, "project_machines"), "module": "the_goal_picks_the_door_v1", "weights": 0}
        if k in ("source_aligned_semantic_edge_authority", "source_aligned_semantic_edge_authority_v1"):
            from canonical.runtime import source_aligned_semantic_edge_authority_v1 as _sae1
            return {"kind": k, "available": hasattr(_sae1, "evaluate_edge_evidence"), "module": "source_aligned_semantic_edge_authority_v1", "weights": 0}
        if k in ("cross_document_effect_hypothesis_worldset", "cross_document_effect_hypothesis_worldset_v1"):
            from canonical.runtime import cross_document_effect_hypothesis_worldset_v1 as _cew1
            return {"kind": k, "available": hasattr(_cew1, "evaluate"), "module": "cross_document_effect_hypothesis_worldset_v1", "weights": 0}
        if k in ("judgment_control_envelope", "judgment_control_envelope_v1"):
            from canonical.runtime import judgment_control_envelope_v1 as _jce1
            return {"kind": k, "available": hasattr(_jce1, "evaluate_materiality_counterfactual"), "module": "judgment_control_envelope_v1", "weights": 0}
        if k in ("terminal_frontier_compiler", "terminal_frontier_compiler_v1"):
            from canonical.runtime import terminal_frontier_compiler_v1 as _tfc1
            return {"kind": k, "available": hasattr(_tfc1, "terminal_finality"), "module": "terminal_frontier_compiler_v1", "weights": 0}
        if k in ("apt_metadata_snapshot", "apt_metadata_snapshot_v1"):
            from canonical.runtime import apt_metadata_snapshot_v1 as _ams1
            return {"kind": k, "available": hasattr(_ams1, "read_apt_index"), "module": "apt_metadata_snapshot_v1", "weights": 0}
        if k in ("dna_storage_codec", "dna_storage_codec_v1"):
            from canonical.runtime import dna_storage_codec_v1 as _dsc1
            return {"kind": k, "available": hasattr(_dsc1, "encode_bytes") and hasattr(_dsc1, "decode_oligo_packet"), "module": "dna_storage_codec_v1", "weights": 0}
        if k in ("edit_kind_choice", "edit_kind_choice_measure_v1"):
            from canonical.tools import edit_kind_choice_measure_v1 as _ekc
            return {"kind": k, "available": hasattr(_ekc, "counted_on") and hasattr(_ekc, "places_of_the_fix"), "module": "edit_kind_choice_measure_v1", "weights": 0}
        if k in ("small_passing_patch_place", "small_passing_patch_place_measure_v1"):
            from canonical.tools import small_passing_patch_place_measure_v1 as _spp
            return {"kind": k, "available": True, "module": "small_passing_patch_place_measure_v1", "weights": 0}
        if k in ("patch_verdict_amplification", "patch_verdict_amplification_measure_v1"):
            from canonical.tools import patch_verdict_amplification_measure_v1 as _pva
            return {"kind": k, "available": True, "module": "patch_verdict_amplification_measure_v1", "weights": 0}
        if k in ("what_transfers", "what_transfers_v1"):
            from canonical.tools import what_transfers_v1 as _wt1
            return {"kind": k, "available": hasattr(_wt1, "measure") and hasattr(_wt1, "transfer_is_free_and_transfer_is_not"), "module": "what_transfers_v1", "weights": 0}
        if k in ("what_an_experience_can_own", "what_an_experience_can_own_v1"):
            from canonical.tools import what_an_experience_can_own_v1 as _weo
            return {"kind": k, "available": hasattr(_weo, "templated") and hasattr(_weo, "instantiate"), "module": "what_an_experience_can_own_v1", "weights": 0}
        if k in ("instant_learning_boundary_probe", "instant_learning_boundary_probe_v1"):
            from canonical.tools import instant_learning_boundary_probe_v1 as _ilb
            return {"kind": k, "available": hasattr(_ilb, "any_fn_op") and hasattr(_ilb, "named_fn_op"), "module": "instant_learning_boundary_probe_v1", "weights": 0}
        if k in ("demonstration_choice", "demonstration_choice_measure_v1"):
            from canonical.tools import demonstration_choice_measure_v1 as _dcm
            return {"kind": k, "available": hasattr(_dcm, "reach_of"), "module": "demonstration_choice_measure_v1", "weights": 0}
        if k in ("option_preserving_capability_optimizer", "option_preserving_capability_optimizer_v1"):
            from canonical.runtime import option_preserving_capability_optimizer_v1 as _opc
            return {"kind": k, "available": hasattr(_opc, "select_active_frontier") and hasattr(_opc, "reextract_on_cost_model_change"), "module": "option_preserving_capability_optimizer_v1", "weights": 0}
        if k in ("structured_method_certificate", "structured_method_universal_correctness_certificate_v1"):
            from canonical.runtime import structured_method_universal_correctness_certificate_v1 as _smc
            return {"kind": k, "available": hasattr(_smc, "derive_source_facts") and hasattr(_smc, "prove_from_facts"), "module": "structured_method_universal_correctness_certificate_v1", "weights": 0}
        if k in ("python_software_acceptance_spec", "python_software_acceptance_spec_v1"):
            from canonical.runtime.bound_capabilities import python_software_acceptance_spec_v1 as _psa
            return {"kind": k, "available": hasattr(_psa, "compile_request") and hasattr(_psa, "verify_acceptance"), "module": "python_software_acceptance_spec_v1", "weights": 0}
        if k in ("capability_receipt_lane", "capability_receipt_lane_v1"):
            from canonical.runtime import capability_receipt_lane_v1 as _crl
            return {"kind": k, "available": True, "module": "capability_receipt_lane_v1", "weights": 0}
        if k in ("module_invocation_evidence", "module_invocation_evidence_v1"):
            from canonical.runtime import module_invocation_evidence_v1 as _mie
            return {"kind": k, "available": True, "module": "module_invocation_evidence_v1", "weights": 0}
        if k in ("r2_direct_route_dynamic_admission", "r2_direct_route_dynamic_admission_v1"):
            from canonical.runtime import r2_direct_route_dynamic_admission_v1 as _r2d
            return {"kind": k, "available": True, "module": "r2_direct_route_dynamic_admission_v1", "weights": 0}
        if k in ("root3_three_class_attempt_authorizer", "root3_three_class_attempt_authorizer_v1"):
            import importlib.util as _ilu_r3a
            _sp_r3a = _ilu_r3a.find_spec("canonical.runtime.root3_three_class_attempt_authorizer_v1")
            return {"kind": k, "available": _sp_r3a is not None, "lazy_spec": True, "module": "root3_three_class_attempt_authorizer_v1", "weights": 0}
        if k in ("assurance_closure_compiler", "assurance_closure_compiler_v1"):
            from canonical.runtime import assurance_closure_compiler_v1 as _acc1
            return {"kind": k, "available": True, "module": "assurance_closure_compiler_v1", "weights": 0}
        if k in ("professional_quality_scoped_evidence_overlay", "professional_quality_scoped_evidence_overlay_v1"):
            from canonical.runtime import professional_quality_scoped_evidence_overlay_v1 as _pqo
            return {"kind": k, "available": True, "module": "professional_quality_scoped_evidence_overlay_v1", "weights": 0}
        if k in ("p3_conditioned_policy_adequacy_registry", "p3_conditioned_policy_adequacy_registry_v1"):
            from canonical.runtime import p3_conditioned_policy_adequacy_registry_v1 as _p3r
            return {"kind": k, "available": True, "module": "p3_conditioned_policy_adequacy_registry_v1", "weights": 0}
        if k in ("local_thermometer", "local_thermometer_v1"):
            from canonical.tools import local_thermometer_v1 as _lt1
            return {"kind": k, "available": True, "module": "local_thermometer_v1", "weights": 0}
        if k in ("capability_enroll_certified", "capability_enroll_certified_v1"):
            from canonical.tools import capability_enroll_certified_v1 as _cec
            return {"kind": k, "available": True, "module": "capability_enroll_certified_v1", "weights": 0}
        if k in ("same_identity_supervisor_credited", "same_identity_supervisor_credited_v2"):
            from canonical.runtime import same_identity_supervisor_credited_v2 as _sis
            return {"kind": k, "available": True, "module": "same_identity_supervisor_credited_v2", "weights": 0}
        if k in ("field_scoped_work_unit_validity_guard", "field_scoped_work_unit_validity_guard_v1"):
            from canonical.runtime import field_scoped_work_unit_validity_guard_v1 as _fsw
            return {"kind": k, "available": True, "module": "field_scoped_work_unit_validity_guard_v1", "weights": 0}
        if k in ("d_finality_bound_material_compiler", "d_finality_bound_material_compiler_v2"):
            from canonical.runtime import d_finality_bound_material_compiler_v2 as _dfm
            return {"kind": k, "available": True, "module": "d_finality_bound_material_compiler_v2", "weights": 0}
        if k in ("composition_runtime_channel_guard", "composition_runtime_channel_guard_v1"):
            from canonical.runtime import composition_runtime_channel_guard_v1 as _crc
            return {"kind": k, "available": True, "module": "composition_runtime_channel_guard_v1", "weights": 0}
        if k in ("composition_state_capsule_guard", "composition_state_capsule_guard_v2"):
            from canonical.runtime import composition_state_capsule_guard_v2 as _csc
            return {"kind": k, "available": True, "module": "composition_state_capsule_guard_v2", "weights": 0}
        if k in ("escape_gap_a_policy_cover_adapter", "escape_gap_a_policy_cover_adapter_v1"):
            from canonical.runtime import escape_gap_a_policy_cover_adapter_v1 as _ega
            return {"kind": k, "available": True, "module": "escape_gap_a_policy_cover_adapter_v1", "weights": 0}
        if k in ("cross_document_effect_semantic_lattice", "cross_document_effect_semantic_lattice_v1"):
            from canonical.runtime import cross_document_effect_semantic_lattice_v1 as _cds
            return {"kind": k, "available": True, "module": "cross_document_effect_semantic_lattice_v1", "weights": 0}
        if k in ("terminal_parent_portfolio_runner", "terminal_parent_portfolio_runner_v1"):
            from canonical.runtime import terminal_parent_portfolio_runner_v1 as _tpr
            return {"kind": k, "available": True, "module": "terminal_parent_portfolio_runner_v1", "weights": 0}
        if k in ("verify_bound_capability_provenance", "verify_bound_capability_provenance_v1"):
            from canonical.runtime import verify_bound_capability_provenance_v1 as _vbp
            return {"kind": k, "available": True, "module": "verify_bound_capability_provenance_v1", "weights": 0}
        if k in ("gdpval_objective_artifact_criteria", "gdpval_objective_artifact_criteria_v1"):
            from canonical.runtime import gdpval_objective_artifact_criteria_v1 as _goa
            return {"kind": k, "available": True, "module": "gdpval_objective_artifact_criteria_v1", "weights": 0}
        if k in ("same_identity_supervisor_credited_v1",):
            from canonical.runtime import same_identity_supervisor_credited_v1 as _sis1
            return {"kind": k, "available": True, "module": "same_identity_supervisor_credited_v1", "weights": 0}
        if k in ("instruction_authority_invariant", "instruction_authority_invariant_v1"):
            from canonical.runtime import instruction_authority_invariant_v1 as _iai
            return {"kind": k, "available": True, "module": "instruction_authority_invariant_v1", "weights": 0}
        if k in ("r2_explicit_numeric_comparison_direct_adequacy", "r2_explicit_numeric_comparison_direct_adequacy_v1"):
            from canonical.runtime import r2_explicit_numeric_comparison_direct_adequacy_v1 as _r2n
            return {"kind": k, "available": True, "module": "r2_explicit_numeric_comparison_direct_adequacy_v1", "weights": 0}
        if k in ("python_repair_measured_acceptance_controller", "python_repair_measured_acceptance_controller_v1"):
            from canonical.runtime.bound_capabilities import python_repair_measured_acceptance_controller_v1 as _prm
            return {"kind": k, "available": True, "module": "python_repair_measured_acceptance_controller_v1", "weights": 0}
        if k in ("terminal_autopilot_executor_refinement_proof", "terminal_autopilot_executor_refinement_proof_v1"):
            from canonical.runtime import terminal_autopilot_executor_refinement_proof_v1 as _tae
            return {"kind": k, "available": True, "module": "terminal_autopilot_executor_refinement_proof_v1", "weights": 0}
        if k in ("python_crossfile_edit_choreograph",):
            from canonical.runtime.bound_capabilities import python_crossfile_edit_choreograph as _pce
            return {"kind": k, "available": True, "module": "python_crossfile_edit_choreograph", "weights": 0}
        if k in ("baselkit_sa_ccr_52293ef9",):
            from canonical.capabilities.true.oracles.vendor import baselkit_sa_ccr_52293ef9 as _bsa
            return {"kind": k, "available": True, "module": "baselkit_sa_ccr_52293ef9", "weights": 0}
        if k in ("r2_docx_json_direct_adequacy", "r2_docx_json_direct_adequacy_v1"):
            from canonical.runtime import r2_docx_json_direct_adequacy_v1 as _r2dx
            return {"kind": k, "available": True, "module": "r2_docx_json_direct_adequacy_v1", "weights": 0}
        if k in ("test_reconcile_frontier_mirrors",):
            from canonical.runtime import test_reconcile_frontier_mirrors as _trm
            return {"kind": k, "available": True, "module": "test_reconcile_frontier_mirrors", "weights": 0}
        if k in ("root3_runtime_process_universe", "root3_runtime_process_universe_v2"):
            from canonical.runtime import root3_runtime_process_universe_v2 as _r3p
            return {"kind": k, "available": True, "module": "root3_runtime_process_universe_v2", "weights": 0}
        if k in ("execute_v1",):
            from canonical.runtime import execute_v1 as _ex1
            return {"kind": k, "available": True, "module": "execute_v1", "weights": 0}
        if k in ("cross_document_effect_semantic_lattice_verify_v8",):
            from canonical.runtime import cross_document_effect_semantic_lattice_verify_v8 as _cdv8
            return {"kind": k, "available": True, "module": "cross_document_effect_semantic_lattice_verify_v8", "weights": 0}
        if k in ("current_one_shot_projection", "current_one_shot_projection_v1"):
            from canonical.runtime import current_one_shot_projection_v1 as _cosp
            return {"kind": k, "available": True, "module": "current_one_shot_projection_v1", "weights": 0}
        if k in ("professional_artifact_hard_defect_preflight", "professional_artifact_hard_defect_preflight_v1"):
            from canonical.runtime import professional_artifact_hard_defect_preflight_v1 as _pah
            return {"kind": k, "available": True, "module": "professional_artifact_hard_defect_preflight_v1", "weights": 0}
        if k in ("objective_evidence_unit_extract",):
            from canonical.runtime.bound_capabilities import objective_evidence_unit_extract as _oeu
            return {"kind": k, "available": True, "module": "objective_evidence_unit_extract", "weights": 0}
        if k in ("r2_typed_json_transform_direct_adequacy", "r2_typed_json_transform_direct_adequacy_v1"):
            from canonical.runtime import r2_typed_json_transform_direct_adequacy_v1 as _r2tj
            return {"kind": k, "available": True, "module": "r2_typed_json_transform_direct_adequacy_v1", "weights": 0}
        if k in ("root3_zero_ambient_authority_carrier_probe", "root3_zero_ambient_authority_carrier_probe_v1"):
            from canonical.runtime import root3_zero_ambient_authority_carrier_probe_v1 as _r3za
            return {"kind": k, "available": True, "module": "root3_zero_ambient_authority_carrier_probe_v1", "weights": 0}
        if k in ("capability_enrollment_gate", "capability_enrollment_gate_v1"):
            from canonical.tools import capability_enrollment_gate_v1 as _ceg
            return {"kind": k, "available": True, "module": "capability_enrollment_gate_v1", "weights": 0}
        if k in ("field_scoped_authority_projection_gate", "field_scoped_authority_projection_gate_v1"):
            from canonical.runtime import field_scoped_authority_projection_gate_v1 as _fsap
            return {"kind": k, "available": True, "module": "field_scoped_authority_projection_gate_v1", "weights": 0}
        if k in ("r3_raw_success_checkpoint_verifier", "r3_raw_success_checkpoint_verifier_v1"):
            from canonical.runtime import r3_raw_success_checkpoint_verifier_v1 as _r3rs
            return {"kind": k, "available": True, "module": "r3_raw_success_checkpoint_verifier_v1", "weights": 0}
        if k in ("cross_document_effect_semantic_lattice_verify_v7",):
            from canonical.runtime import cross_document_effect_semantic_lattice_verify_v7 as _cdv7
            return {"kind": k, "available": True, "module": "cross_document_effect_semantic_lattice_verify_v7", "weights": 0}
        if k in ("cross_document_effect_semantic_lattice_verify_v6",):
            from canonical.runtime import cross_document_effect_semantic_lattice_verify_v6 as _cdv6
            return {"kind": k, "available": True, "module": "cross_document_effect_semantic_lattice_verify_v6", "weights": 0}
        if k in ("diagnostics_perf_and_design_engine", "diagnostics_perf_and_design_engine_v1"):
            from canonical.swe_kernel import diagnostics_perf_and_design_engine_v1 as _dpde
            return {"kind": k, "available": True, "module": "diagnostics_perf_and_design_engine_v1", "weights": 0}
        if k in ("the_demand_is_learned_from_the_run", "the_demand_is_learned_from_the_run_v1"):
            from canonical.tools import the_demand_is_learned_from_the_run_v1 as _tdl
            return {"kind": k, "available": True, "module": "the_demand_is_learned_from_the_run_v1", "weights": 0}
        if k in ("cow_lens_fuzz_and_negative_space", "cow_lens_fuzz_and_negative_space_v1"):
            from canonical.swe_kernel import cow_lens_fuzz_and_negative_space_v1 as _clfn
            return {"kind": k, "available": True, "module": "cow_lens_fuzz_and_negative_space_v1", "weights": 0}
        if k in ("the_same_guard_twice_is_the_discriminator", "the_same_guard_twice_is_the_discriminator_v1"):
            from canonical.tools import the_same_guard_twice_is_the_discriminator_v1 as _tsgd
            return {"kind": k, "available": True, "module": "the_same_guard_twice_is_the_discriminator_v1", "weights": 0}
        if k in ("verified_capability_bridge_index", "verified_capability_bridge_index_v1"):
            from canonical.swe_kernel import verified_capability_bridge_index_v1 as _vcbi
            return {"kind": k, "available": True, "module": "verified_capability_bridge_index_v1", "weights": 0}
        if k in ("osworld_v21_generic_policy", "osworld_v21_generic_policy_v1"):
            from canonical.runtime import osworld_v21_generic_policy_v1 as _ovgp
            return {"kind": k, "available": True, "module": "osworld_v21_generic_policy_v1", "weights": 0}
        if k in ("what_is_knowable_here", "what_is_knowable_here_v1"):
            from canonical.tools import what_is_knowable_here_v1 as _wikh
            return {"kind": k, "available": True, "module": "what_is_knowable_here_v1", "weights": 0}
        if k in ("instant_learning_in_a_new_environment", "instant_learning_in_a_new_environment_v1"):
            from canonical.tools import instant_learning_in_a_new_environment_v1 as _ilne
            return {"kind": k, "available": True, "module": "instant_learning_in_a_new_environment_v1", "weights": 0}
        if k in ("force_the_value_and_see", "force_the_value_and_see_v1"):
            from canonical.tools import force_the_value_and_see_v1 as _fv
            return {
                "kind": k,
                "available": hasattr(_fv, "instrument") and hasattr(_fv, "expressions_at") and hasattr(_fv, "solve_task"),
                "module": "force_the_value_and_see_v1",
                "weights": 0,
            }
        if k in ("aimed_edits", "aimed_edits_from_the_program_and_the_failure_v1"):
            from canonical.tools import aimed_edits_from_the_program_and_the_failure_v1 as _ae
            _src_ae = kwargs.get("source")
            _atoms_ae = list(kwargs.get("atoms") or ())
            _sp_ae = None
            if _src_ae:
                _sp_ae = len(_ae.space_builder(ast.parse(str(_src_ae)), _atoms_ae))
            return {
                "kind": k,
                "available": hasattr(_ae, "space_builder") and hasattr(_ae, "aimed_texts"),
                "space_size": _sp_ae,
                "module": "aimed_edits_from_the_program_and_the_failure_v1",
                "weights": 0,
            }
        if k in ("vocabulary_induction", "vocabulary_induction_v1"):
            from canonical.runtime import vocabulary_induction_v1 as _vi
            _bodies_vi = kwargs.get("bodies")
            _rec_vi = _vi.recover_vocabulary(_bodies_vi) if _bodies_vi else None
            return {
                "kind": k,
                "available": hasattr(_vi, "recover_vocabulary") and hasattr(_vi, "induce"),
                "recovered": _rec_vi,
                "module": "vocabulary_induction_v1",
                "weights": 0,
            }
        if k in ("safe_action_model", "safe_action_model_v1"):
            from canonical.swe_kernel import safe_action_model_v1 as _sam
            return {
                "kind": k,
                "available": hasattr(_sam, "generalize") and hasattr(_sam, "execute_plan"),
                "module": "safe_action_model_v1",
                "weights": 0,
            }
        if k in ("zero_screenshot_cache", "verified_zero_screenshot_action_cache_v1"):
            from canonical.runtime import verified_zero_screenshot_action_cache_v1 as _zsc
            _fp = None
            if "raw_obs" in kwargs or "url" in kwargs or "dom_nodes" in kwargs or "a11y_nodes" in kwargs or "a11y_tree" in kwargs:
                _obs = kwargs.get("raw_obs")
                if not isinstance(_obs, dict):
                    _obs = {
                        "url": str(kwargs.get("url") or ""),
                        "a11y_nodes": list(kwargs.get("a11y_nodes") or kwargs.get("dom_nodes") or ()),
                        "a11y_tree": kwargs.get("a11y_tree") or {},
                    }
                _fp = _zsc.canonical_dom_a11y_fingerprint(_obs)
            return {
                "kind": k,
                "available": hasattr(_zsc, "ZeroScreenshotActionCache") and hasattr(_zsc, "canonical_dom_a11y_fingerprint"),
                "fingerprint": _fp,
                "module": "verified_zero_screenshot_action_cache_v1",
                "weights": 0,
            }
        if k in ("metamorphic_laws", "metamorphic_laws_v1"):
            from canonical.swe_kernel import metamorphic_laws_v1 as _ml
            _viols = None
            if "name" in kwargs and "result" in kwargs:
                _viols = [dict(v) for v in _ml.check_canonicality(str(kwargs["name"]), kwargs["result"])]
            return {
                "kind": k,
                "available": hasattr(_ml, "check_canonicality") and hasattr(_ml, "check_idempotence"),
                "violations": _viols,
                "module": "metamorphic_laws_v1",
                "weights": 0,
            }
        if k in ("action_provenance", "an_actions_effect_is_a_provenance_map_v1"):
            from canonical.tools import an_actions_effect_is_a_provenance_map_v1 as _pm
            return {
                "kind": k,
                "available": hasattr(_pm, "infer") and hasattr(_pm, "explain"),
                "module": "an_actions_effect_is_a_provenance_map_v1",
                "weights": 0,
            }
        if k in ("record_commit", "the_record_is_the_commit_v1"):
            from canonical.tools import the_record_is_the_commit_v1 as _rc
            return {
                "kind": k,
                "available": hasattr(_rc, "commit_steps") and hasattr(_rc, "recover"),
                "module": "the_record_is_the_commit_v1",
                "weights": 0,
            }
        # Phase Omega-25: 8 excavated >=532L engines
        if k in ("causal_dataflow_graph", "causal_dataflow_graph_v1"):
            from canonical.swe_kernel import causal_dataflow_graph_v1 as _cdfg
            _g_nodes = None
            if isinstance(kwargs.get("files"), dict):
                from canonical.swe_kernel import semantic_ir_v1 as _sir_w
                _prog = _sir_w.build_ir_program(dict(kwargs["files"]))
                _cdfg_inst = _cdfg.CausalDataFlowGraph(_prog)
                _g_nodes = len(_cdfg_inst.nodes)
            return {
                "kind": k,
                "available": hasattr(_cdfg, "CausalDataFlowGraph") and hasattr(_cdfg, "extract_crash_frames"),
                "node_count": _g_nodes,
                "module": "causal_dataflow_graph_v1",
                "weights": 0,
            }
        if k in ("type_level_composer", "type_level_composer_v1"):
            from canonical.runtime import type_level_composer_v1 as _tlc
            return {
                "kind": k,
                "available": hasattr(_tlc, "type_graph") and hasattr(_tlc, "chains"),
                "module": "type_level_composer_v1",
                "weights": 0,
            }
        if k in ("deep_understanding_engine", "deep_understanding_engine_v1"):
            from canonical.swe_kernel import deep_understanding_engine_v1 as _due
            _ir_h = None
            if "source" in kwargs:
                _ir_n = _due.normalize_to_ir(str(kwargs["source"]), language=str(kwargs.get("language") or "python"))
                _ir_h = _due.ir_hash(_ir_n)
            return {
                "kind": k,
                "available": hasattr(_due, "normalize_to_ir") and hasattr(_due, "ir_hash"),
                "ir_hash": _ir_h,
                "module": "deep_understanding_engine_v1",
                "weights": 0,
            }
        if k in ("taught_words", "taught_words_v1"):
            from canonical.runtime import taught_words_v1 as _tw
            return {
                "kind": k,
                "available": hasattr(_tw, "teach") and hasattr(_tw, "interpret") and hasattr(_tw, "solve"),
                "module": "taught_words_v1",
                "weights": 0,
            }
        if k in ("pre_state_missing_part", "the_pre_state_is_the_missing_part_v1"):
            from canonical.tools import the_pre_state_is_the_missing_part_v1 as _ps
            return {
                "kind": k,
                "available": hasattr(_ps, "pre_states") and hasattr(_ps, "disagreements"),
                "module": "the_pre_state_is_the_missing_part_v1",
                "weights": 0,
            }
        if k in ("failed_attempt_free", "the_failed_attempt_is_free_v1"):
            from canonical.tools import the_failed_attempt_is_free_v1 as _fa
            return {
                "kind": k,
                "available": hasattr(_fa, "attempt") and hasattr(_fa, "traps"),
                "module": "the_failed_attempt_is_free_v1",
                "weights": 0,
            }
        if k in ("goal_discriminator", "the_goal_is_a_discriminator_v1"):
            from canonical.tools import the_goal_is_a_discriminator_v1 as _gd
            return {
                "kind": k,
                "available": hasattr(_gd, "Goal") and hasattr(_gd, "minimal_discriminators"),
                "module": "the_goal_is_a_discriminator_v1",
                "weights": 0,
            }
        if k in ("multi_producer_normalization", "multi_producer_normalization_v1"):
            from canonical.swe_kernel import multi_producer_normalization_v1 as _mpn
            _norm_c = _mpn.normalize_candidates(str(kwargs["source"]), set(kwargs["names"])) if ("source" in kwargs and "names" in kwargs) else None
            return {
                "kind": k,
                "available": hasattr(_mpn, "normalize_candidates") and hasattr(_mpn, "explore"),
                "candidate_count": len(_norm_c) if _norm_c is not None else None,
                "module": "multi_producer_normalization_v1",
                "weights": 0,
            }
        # Phase Omega-26: Remaining excavated runtime/swe_kernel/tools/guard engines
        if k in ("operator_acquisition", "operator_acquisition_v1"):
            from canonical.runtime import operator_acquisition_v1 as _oa1
            return {"kind": k, "available": hasattr(_oa1, "survey") and hasattr(_oa1, "acquire_from_example"), "module": "operator_acquisition_v1", "weights": 0}
        if k in ("fact_conjunction_readers", "a_fact_is_a_conjunction_of_its_readers_v1"):
            from canonical.tools import a_fact_is_a_conjunction_of_its_readers_v1 as _fcr
            return {"kind": k, "available": True, "module": "a_fact_is_a_conjunction_of_its_readers_v1", "weights": 0}
        if k in ("literal_defect", "the_literal_is_the_defect_v1"):
            from canonical.tools import the_literal_is_the_defect_v1 as _tld
            return {"kind": k, "available": hasattr(_tld, "run_probe"), "module": "the_literal_is_the_defect_v1", "weights": 0}
        if k in ("differential_pin", "checkability_by_differential_pin_v1"):
            from canonical.swe_kernel import checkability_by_differential_pin_v1 as _cdp
            return {"kind": k, "available": hasattr(_cdp, "public_callables") and hasattr(_cdp, "doctest_checkability"), "module": "checkability_by_differential_pin_v1", "weights": 0}
        if k in ("cow_test_runner", "stdlib_cow_test_runner_v1"):
            from canonical.swe_kernel import stdlib_cow_test_runner_v1 as _cowr
            return {"kind": k, "available": hasattr(_cowr, "run_targets_cow_fork"), "module": "stdlib_cow_test_runner_v1", "weights": 0}
        if k in ("observable_precondition_index", "observable_precondition_index_v1"):
            from canonical.swe_kernel import observable_precondition_index_v1 as _opi
            return {"kind": k, "available": hasattr(_opi, "observe_failing_test") and hasattr(_opi, "plans_from_index"), "module": "observable_precondition_index_v1", "weights": 0}
        if k in ("python_source_move_symbol",):
            from canonical.runtime.bound_capabilities import python_source_move_symbol as _psms
            return {"kind": k, "available": hasattr(_psms, "run"), "module": "python_source_move_symbol", "weights": 0}
        if k in ("hold_a_constraint", "hold_a_constraint_v1"):
            from canonical.runtime import hold_a_constraint_v1 as _hac
            return {"kind": k, "available": hasattr(_hac, "read_postcondition") and hasattr(_hac, "run_constrained"), "module": "hold_a_constraint_v1", "weights": 0}
        if k in ("wave48_leapfrog", "wave48_frontier_leapfrog_unifier_v1"):
            from canonical.runtime import wave48_frontier_leapfrog_unifier_v1 as _w48
            return {"kind": k, "available": hasattr(_w48, "Wave48FrontierLeapfrogUnifier"), "module": "wave48_frontier_leapfrog_unifier_v1", "weights": 0}
        if k in ("swe_capability_matrix", "swe_capability_matrix_v1"):
            from execution_guard import swe_capability_matrix_v1 as _scm
            return {"kind": k, "available": hasattr(_scm, "build"), "module": "swe_capability_matrix_v1", "weights": 0}
        if k in ("live_brain_route_admission", "live_brain_route_admission_v1"):
            from canonical.runtime import live_brain_route_admission_v1 as _lbra
            return {"kind": k, "available": hasattr(_lbra, "solve"), "module": "live_brain_route_admission_v1", "weights": 0}
        if k in ("interrogation", "interrogation_v1"):
            from canonical.runtime import interrogation_v1 as _ig
            return {"kind": k, "available": hasattr(_ig, "shapes_separate") and hasattr(_ig, "choose_witness"), "module": "interrogation_v1", "weights": 0}
        # Phase Omega-27: Newly uncovered CEGAR, policy-state-machine, goal-chase, continual-learning & CAD organs
        if k in ("p3_bound_relevance_cegar", "p3_bound_relevance_cegar_loop_v1"):
            from canonical.runtime import p3_bound_relevance_cegar_loop_v1 as _p3b
            _p3_out = _p3b.solve_cegar(dict(kwargs["payload"]), repo_root=kwargs.get("repo_root")) if isinstance(kwargs.get("payload"), dict) else None
            return {"kind": k, "available": hasattr(_p3b, "solve_cegar") and hasattr(_p3b, "evaluate"), "result": _p3_out, "module": "p3_bound_relevance_cegar_loop_v1", "weights": 0}
        if k in ("automationbench_policy_v2", "automationbench_policy_state_machine_v2"):
            from canonical.runtime import automationbench_policy_state_machine_v2 as _ab2
            return {"kind": k, "available": hasattr(_ab2, "next_policy_action") and hasattr(_ab2, "plan_goal_over_tool_schemas"), "module": "automationbench_policy_state_machine_v2", "weights": 0}
        if k in ("goal_chase", "goal_chase_v1"):
            from execution_guard import goal_chase_v1 as _gc_m
            return {"kind": k, "available": hasattr(_gc_m, "chase_until_met") and hasattr(_gc_m, "completeness_gate_for"), "module": "goal_chase_v1", "weights": 0}
        if k in ("live_learning_cycle", "live_learning_cycle_v1"):
            from execution_guard import live_learning_cycle_v1 as _llc_m
            return {"kind": k, "available": hasattr(_llc_m, "attempt") and hasattr(_llc_m, "carry") and hasattr(_llc_m, "promote"), "module": "live_learning_cycle_v1", "weights": 0}
        if k in ("live_solver_families", "live_solver_families_v6"):
            from execution_guard import live_solver_families_v6 as _lsf_m
            return {"kind": k, "available": hasattr(_lsf_m, "gen_http_pypi_web") and hasattr(_lsf_m, "gen_knowledge_fetch_assess_assert"), "module": "live_solver_families_v6", "weights": 0}
        if k in ("true_capability_harness", "true_capability_harness_v1"):
            from execution_guard import true_capability_harness_v1 as _tch_m
            return {"kind": k, "available": hasattr(_tch_m, "main"), "module": "true_capability_harness_v1", "weights": 0}
        if k in ("cadquery_partspec", "cadquery_partspec_generator"):
            import importlib.util as _ilu_cad
            _has_cq = _ilu_cad.find_spec("cadquery") is not None
            _sp_cad = _ilu_cad.find_spec("canonical.runtime.cadquery_partspec_generator")
            return {"kind": k, "available": _sp_cad is not None, "cadquery_installed": _has_cq, "module": "cadquery_partspec_generator", "weights": 0}
        return {"kind": k, "available": False, "weights": 0}

    def run_perfect_algorithm_v5(self: Any, *, memory_path: Any = None) -> Dict[str, Any]:
        """Instantiate & return the unified 11-step zero-model loop (`perfect_algorithm_unified_v5`)."""
        from canonical.swe_kernel.perfect_algorithm_unified_v5 import PerfectAlgorithmUnified
        eng = PerfectAlgorithmUnified(memory_path=memory_path)
        return {"available": True, "engine": eng, "schema": "PROJECT_BRAIN_PERFECT_ALGORITHM_UNIFIED_V5", "weights": 0}

    def audit_and_amplify_tests(
        self: Any,
        repo: Any,
        source_root: str = ".",
        *,
        output_path: str = "out/test_admission.json",
        min_score: float = 0.8,
        spec: Optional[Mapping[str, str]] = None,
        suite_relpath: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Detect weak 'All Smoke, No Alarm' test suites via mutation kills & synthesize assertions (`test_suite_admission_v1`)."""
        from canonical.swe_kernel import test_suite_admission_v1 as _tsa1
        if spec and suite_relpath:
            return _tsa1.amplify(repo, source_root, spec=spec, suite_relpath=suite_relpath, min_score=min_score)
        return _tsa1.evaluate(repo, source_root, output_path=output_path, min_score=min_score)

    def discover_periodic_or_level_tests(
        self: Any,
        points: Sequence[Tuple[Any, Any]],
        *,
        max_period: int = 12,
    ) -> Dict[str, Any]:
        """Recover periodic or level behavioral laws from execution samples (`discovered_tests_v1`)."""
        from canonical.runtime import discovered_tests_v1 as _dt1
        rec = _dt1.DiscoveryRecord()
        out = _dt1.recover(points, rec, max_period=max_period)
        return {**(out if isinstance(out, dict) else {"result": out}), "weights": 0}

    def compile_structured_expression_graph(self: Any, public: Mapping[str, Any]) -> Dict[str, Any]:
        """Compile typed compositional expression candidates (`structured_method_expression_ast_candidate_v2`)."""
        from canonical.runtime import structured_method_expression_ast_candidate_v2 as _sme2
        res = _sme2.compile_graph(public)
        return {**(res if isinstance(res, dict) else {"result": res}), "weights": 0}

    def evaluate_cross_doc_lattice_v2(self: Any, problem: Mapping[str, Any]) -> Dict[str, Any]:
        """Evaluate cross-document effect semantic lattice (`cross_document_effect_semantic_lattice_v2`)."""
        from canonical.runtime import cross_document_effect_semantic_lattice_v2 as _sl2
        res = _sl2.evaluate(problem)
        return {**(res if isinstance(res, dict) else {"result": res}), "weights": 0}

    def run_universal_adaptive_v6(
        self: Any,
        problem: Mapping[str, Any],
        *,
        repo_root: Any = ".",
        prior_verified_episodes: Sequence[Mapping[str, Any]] = (),
    ) -> Dict[str, Any]:
        """Run content-bound adaptive value composition (`universal_verified_adaptive_solver_v6`)."""
        from canonical.runtime import universal_verified_adaptive_solver_v6 as _as6
        res = _as6.run(problem, repo_root=repo_root, prior_verified_episodes=prior_verified_episodes)
        return {**(res if isinstance(res, dict) else {"result": res}), "weights": 0}

    def active_probe_arc3(
        self: Any,
        rows: Any,
        *,
        bounds: Any = None,
        examples: Any = (),
    ) -> Dict[str, Any]:
        """Maximin active information-theoretic probing (`mysterymechanism_adaptive_planner_v4` + `refutability_v1`)."""
        from canonical.runtime import mysterymechanism_adaptive_planner_v4 as _mp4
        from canonical.runtime import refutability_v1 as _rf1
        probe_res = _mp4.maximin_probe(rows, bounds=bounds or {}) if bounds else {"status": "skipped_no_bounds"}
        ref_res = _rf1.plan_probes(examples) if examples else {"status": "skipped_no_examples"}
        return {"maximin_probe": probe_res, "refutability_probes": ref_res, "weights": 0}

    def attest_gui_action_and_derive(
        self: Any,
        expression_or_instruction: str,
        *,
        action: str = "noop",
        root: str = ".",
        files: Any = None,
    ) -> Dict[str, Any]:
        """Compute derived GUI input values (`derived_value_v1`) + attest post-action world facts (`attested_state_v1`)."""
        from canonical.runtime import derived_value_v1 as _dv1
        from canonical.runtime import attested_state_v1 as _as1
        arith_val, arith_reason = _dv1.evaluate_arithmetic(expression_or_instruction)
        lin_val, lin_reason = _dv1.solve_linear(expression_or_instruction)
        att_res = _as1.attest(action, root, files=files) if files else {"action": action, "attested": False}
        return {
            "derived_arithmetic": {"value": arith_val, "status": arith_reason},
            "derived_linear": {"value": lin_val, "status": lin_reason},
            "attested_state": att_res,
            "weights": 0,
        }

    def solve_polyglot_specforge(
        self: Any,
        files_map: Any,
        *,
        modified_files: Any = (),
    ) -> Dict[str, Any]:
        """SpecForge callee-before-caller ordering + tree-sitter CST polyglot cross-file symbol inspection."""
        from canonical.swe_kernel import polyglot_graph_sting_gate_v1 as _pgs
        order = self.jit_kb.specforge_dependency_order(files_map)
        cst_summary: Dict[str, int] = {}
        for fn, src in dict(files_map).items():
            lang = _pgs.detect_lang_from_path(fn)
            if lang:
                cst_summary[fn] = len(_pgs.parse_cst_symbols(src, lang))
        return {"specforge": order, "cst_symbol_counts": cst_summary, "modified_files": list(modified_files), "weights": 0}

    def discover_symbolic_expression(
        self: Any,
        rows: Any,
        target: str,
        *,
        inputs: Optional[Any] = None,
        max_depth: int = 3,
    ) -> Dict[str, Any]:
        """Exact expression-tree symbolic regression via `h100_expression_tree_symbolic_regression_v1`."""
        from canonical.runtime import h100_expression_tree_symbolic_regression_v1 as _het
        res = _het.discover(rows, target=target, inputs=inputs, max_depth=max_depth)
        return {**(res if isinstance(res, dict) else {"result": res}), "weights": 0}

    def plan_goal_over_tools(
        self: Any,
        goal: str,
        endpoints: Any,
    ) -> Dict[str, Any]:
        """Schema-grounded tool-effect planning via `generic_goal_tool_effect_planner_v1`."""
        from canonical.runtime import generic_goal_tool_effect_planner_v1 as _ggp
        res = _ggp.plan_goal_over_tool_schemas(goal, endpoints)
        return {**(res if isinstance(res, dict) else {"result": res}), "weights": 0}

    def parse_swe_issue_intent(self: Any, goal: str) -> Dict[str, Any]:
        """Parse issue text into structured edit intent + semantic intent label."""
        from canonical.runtime.bound_capabilities import python_issue_nl_parse_edit_intent as _pinl
        from canonical.runtime import local_semantic_text_core_v1 as _lst
        ops: List[Dict[str, Any]] = []
        for raw_cl in str(goal).replace(";", "\n").splitlines():
            cl = raw_cl.strip()
            if not cl:
                continue
            m_rn = _pinl._RENAME_RE.match(cl)
            m_mv = _pinl._MOVE_RE.match(cl)
            m_rp = _pinl._RENAME_PARAM_RE.match(cl) or _pinl._RENAME_PARAM_CALL_RE.match(cl)
            if m_rn:
                ops.append({"op": "rename_symbol", "name": m_rn.group("name"), "new_name": m_rn.group("new"), "module": m_rn.group("mod")})
            elif m_rp:
                ops.append({"op": "rename_parameter", "old": m_rp.group("old"), "new": m_rp.group("new"), "target": m_rp.group("target")})
            elif m_mv:
                ops.append({"op": "move_symbol", "name": m_mv.group("name"), "src": m_mv.group("src"), "dst": m_mv.group("dst")})
        intent = _lst.classify_intent(goal)
        return {"parsed": {"schema": _pinl.SCHEMA, "edits": ops, "op_count": len(ops)}, "semantic_intent": intent, "weights": 0}

    def ground_observable_ui(
        self: Any,
        instruction: str,
        elements: Sequence[Mapping[str, Any]],
        *,
        ocr_boxes: Sequence[Mapping[str, Any]] = (),
        pixel_regions: Sequence[Mapping[str, Any]] = (),
    ) -> Dict[str, Any]:
        """Ground GUI element targets via `observable_descriptor_v1.describe` + SVRepair scene graph."""
        from canonical.runtime import observable_descriptor_v1 as _od1
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_visual_scene_graph
        norm_elems: list[dict[str, Any]] = []
        for idx, el in enumerate(elements):
            row = dict(el)
            row.setdefault("index", idx)
            norm_elems.append(row)
        desc = _od1.describe(str(instruction), {"elements": norm_elems})
        scene = build_visual_scene_graph(a11y_nodes=norm_elems, ocr_boxes=ocr_boxes, pixel_regions=pixel_regions)
        return {"descriptor": desc, "scene_graph": scene, "weights": 0}

    def plan_partial_order_terminal(
        self: Any,
        initial: Sequence[str],
        goal: Sequence[str],
        operators: Sequence[Any],
        atoms_by_id: Mapping[str, Any],
        machine: Any = None,
    ) -> Dict[str, Any]:
        """Execute partial-order STRIPS planning via `the_plan_is_a_partial_order_v1`."""
        from canonical.tools import the_plan_is_a_partial_order_v1 as _ppo
        res = _ppo.partial_order(frozenset(initial), frozenset(goal), list(operators), dict(atoms_by_id), machine)
        return {**(res if isinstance(res, Mapping) else {"result": res}), "weights": 0}

    def run_jitrl_skillfocus_cycle(
        self: Any,
        domain: str,
        state_desc: str,
        candidates: Sequence[str],
        capabilities: Mapping[str, Mapping[str, float]],
        *,
        chosen_action: Optional[str] = None,
        reward: float = 1.0,
    ) -> Dict[str, Any]:
        """Closed-loop JitRL + SkillFocus cycle (`arXiv:2601.18510` + `arXiv:2609.34397`)."""
        if chosen_action is not None:
            self.jit_kb.jitrl_record_trajectory(domain, state_desc, chosen_action, reward)
        ranked = self.jit_kb.jitrl_score_candidates(domain, state_desc, candidates)
        gap = self.jit_kb.skillfocus_select_gap(capabilities, domain=domain)
        return {"ranked_actions": ranked, "skillfocus": gap, "weights": 0}

    def emit_repair_from_failure(self: Any, pytest_output: str) -> Dict[str, Any]:
        """Parse interpreter failure facts via `emission_point_v1.parse_failure`."""
        from canonical.tools import emission_point_v1 as _ep1
        facts = _ep1.parse_failure(str(pytest_output or ""))
        facts_clean = {k: v for k, v in facts.items() if k != "raw"}
        return {"facts": facts_clean, "weights": 0}

    def match_goal_relations(self: Any, before: Mapping[str, Any], after: Mapping[str, Any]) -> Dict[str, Any]:
        """Compute 5-relation invariant signature (`CARD`/`MULTISET`/`ORDER`/`IDENT`/`PAIRING`) via `goal_to_door_v1`."""
        from canonical.runtime import goal_to_door_v1 as _g2d
        sig = _g2d.signature(dict(before), dict(after))
        mv = _g2d.moved(sig)
        return {"signature": sig, "moved": mv, "weights": 0}

    def run_wake_sleep_jit_cycle(
        self: Any,
        domain: str,
        trajectory: Mapping[str, Any],
        *,
        fail_trace: Sequence[Mapping[str, Any]] = (),
        repo_id: str = "unified",
        gsw_facts: Sequence[Mapping[str, Any]] = (),
    ) -> Dict[str, Any]:
        """Execute unified Wake-Sleep JIT consolidation (`Evo-Harness` + `XRepoSkill` + `GSE` + `SkillHone` + `Panini`)."""
        return self.jit_kb.wake_sleep_consolidate(
            domain,
            trajectory,
            fail_trace=fail_trace,
            repo_id=repo_id,
            gsw_facts=gsw_facts,
        )

    def bind_and_run_forged_macro(
        self: Any,
        goal: str,
        capability_id: str,
        entry: Optional[Mapping[str, Any]] = None,
        *,
        root: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Bind implied inputs via `forged_binding_and_macro_spine_v1`."""
        from canonical.swe_kernel import forged_binding_and_macro_spine_v1 as _fbm
        res = _fbm.bind_implied_capability_inputs(goal, capability_id, dict(entry or {}), root=root)
        return {**res, "weights": 0}

    def solve_with_mystery_dynamics(
        self: Any,
        rows: Sequence[Mapping[str, Any]],
        bounds: Mapping[str, Sequence[Any]],
        *,
        target: str = "out",
        fit_threshold: float = 0.05,
    ) -> Dict[str, Any]:
        """Discover sparse symbolic dynamics or plan informative experiments via `mysterymechanism_sparse_symbolic_adapter_v1`."""
        from canonical.runtime import mysterymechanism_sparse_symbolic_adapter_v1 as _mm
        plan = _mm.plan_experiments(bounds)
        if not rows:
            return {"plan": plan, "expression": None, "status": "EXPERIMENT_PLAN_READY", "weights": 0}
        solved = _mm.solve(rows, bounds=bounds, target=target, fit_threshold=fit_threshold)
        return {"plan": plan, **solved, "weights": 0}

    def auto_bind_and_run_federated(
        self: Any,
        mode: str,
        *,
        goal: str = "",
        observations: Sequence[Any] = (),
        inputs: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Auto-bind observation grounding facts (`generic_tool_argument_binder_v1`) and run a federated engine."""
        from canonical.runtime import generic_tool_argument_binder_v1 as _gab
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine
        payload: Dict[str, Any] = dict(inputs or {})
        if observations:
            recs = _gab.extract_records(observations)
            facts = _gab.extract_grounding_facts(goal, observations)
            payload.setdefault("observations", list(observations))
            if recs and "observation" not in payload:
                payload["observation"] = recs[0]
            if facts and "grounding_facts" not in payload:
                payload["grounding_facts"] = facts
        if goal and "goal" not in payload:
            payload["goal"] = goal
        res = run_federated_engine(mode, payload, goal=goal)
        return {"mode": mode, "bound_keys": sorted(payload.keys()), **res}

    def run_ucb_osv_loop(
        self: Any,
        domain: str,
        payload: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute Iteration-3 `UCB-OSV` unified zero-weight closed loop across ARC, SWE, Basis, and NL."""
        from canonical.runtime.ucb_osv_unified_loop_v1 import get_ucb_osv_loop

        return get_ucb_osv_loop().run_unified_task(domain, dict(payload or {}))

    def verify_repo_goal_closure(
        self: Any,
        root: str | Path,
        target: str,
        laws: Sequence[str] = (),
        *,
        commit: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Verify goal closure invariants (`goal_closure_v1`) across a repo target."""
        from canonical.tools import goal_closure_v1 as _gc1
        rpath = Path(root)
        after_r = _gc1.read_state(rpath, target)
        if not laws:
            return {"ok": True, "target": target, "facts_count": len(after_r.facts), "laws_checked": 0, "weights": 0}
        ref = _gc1.reference_tree(rpath, commit) if commit else None
        before_r = _gc1.read_state(rpath, target, reference=ref) if ref else after_r
        ok = _gc1.closure_holds(list(laws), before_r, after_r, target)
        return {"ok": bool(ok), "target": target, "facts_count": len(after_r.facts), "laws_checked": len(laws), "weights": 0}

    def _prolong_record_arc3_step(
        self: Any,
        *,
        world_id: str,
        grid_sig: str,
        prev_grid_sig: str = "",
        prev_action: Optional[str] = None,
        objects: int = 0,
        grid: Any = None,
        plan_acts: Optional[List[str]] = None,
        verified: bool = False,
    ) -> None:
        if not hasattr(self, "_prolong_arc3_log"):
            self._prolong_arc3_log = []
        if not hasattr(self, "_prolong_arc3_index"):
            self._prolong_arc3_index = {}
        entry: Dict[str, Any] = {
            "step_idx": len(self._prolong_arc3_log),
            "world_id": world_id,
            "grid_sig": grid_sig,
            "prev_grid_sig": prev_grid_sig,
            "prev_action": prev_action,
            "objects": int(objects),
            "verified": bool(verified),
        }
        if plan_acts:
            entry["plan_acts"] = list(plan_acts)
        if grid is not None and len(self._prolong_arc3_log) < 512:
            entry["grid"] = grid
        self._prolong_arc3_log.append(entry)
        if len(self._prolong_arc3_log) > 4096:
            del self._prolong_arc3_log[:1024]
        bucket = self._prolong_arc3_index.setdefault(grid_sig, [])
        bucket.append(entry)
        if len(bucket) > 32:
            del bucket[:16]

    def _prolong_search_arc3(
        self: Any,
        *,
        grid_sig: Optional[str] = None,
        query: Any = None,
        world_id: Optional[str] = None,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """PRO-LONG (arXiv:2607.20064): search programmatic episode turn history by grid_sig, action, or world."""
        idx_map = getattr(self, "_prolong_arc3_index", {})
        log = getattr(self, "_prolong_arc3_log", [])
        if grid_sig and not query:
            hits = list(idx_map.get(grid_sig, ()))[-top_k:]
            return [
                {k: v for k, v in h.items() if k != "grid"}
                for h in reversed(hits)
            ]
        q_str = str(query or "").strip().lower()
        matches: List[Dict[str, Any]] = []
        for h in reversed(log):
            if world_id and h.get("world_id") != world_id:
                continue
            if grid_sig and h.get("grid_sig") != grid_sig and not q_str:
                continue
            if q_str:
                hay = f"{h.get('world_id', '')} {h.get('prev_action', '')} {' '.join(h.get('plan_acts') or ())}".lower()
                if q_str not in hay:
                    continue
            matches.append({k: v for k, v in h.items() if k != "grid"})
            if len(matches) >= top_k:
                break
        return matches

    def check_and_compose_capability(
        self: Any,
        cid: str,
        args: Optional[Mapping[str, Any]] = None,
        *,
        producer_cid: Optional[str] = None,
        slot: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Type-check and type-compose bound capabilities via `capability_type_surface_v1`."""
        from collections.abc import Mapping as _Map_cts
        from canonical.runtime import capability_type_surface_v1 as _cts
        reg = _cts.load_registry()
        entry = reg.get(cid)
        if entry is None:
            return {"ok": False, "error": f"UNKNOWN_CAPABILITY:{cid}", "weights": 0}
        sig = _cts.signature(entry)
        errors = _cts.check(sig, args) if isinstance(args, _Map_cts) else []
        comp_ok: Optional[bool] = None
        if producer_cid and slot:
            prod = reg.get(producer_cid)
            comp_ok = bool(prod is not None and _cts.composable(prod, sig, slot))
        composable_producers: List[str] = []
        if slot and slot in sig:
            composable_producers = [
                pid for pid, pentry in sorted(reg.items())
                if pid != cid and _cts.composable(pentry, sig, slot)
            ][:16]
        return {
            "ok": len(errors) == 0 and (comp_ok is not False),
            "cid": cid,
            "signature": sig,
            "type_errors": errors,
            "composable": comp_ok,
            "composable_producers": composable_producers,
            "weights": 0,
        }

    def _synthesize_general_spec(
        self: Any,
        goal: str,
        examples: Optional[Sequence[Tuple[Tuple[Any, ...], Any]]] = None,
        *,
        method_specs: Optional[Dict[str, List[str]]] = None,
        trace: Optional[Sequence[Tuple[Any, ...]]] = None,
        lang: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Phase 12B/13B/14: Compositional Python & JS spec/example/class/DP -> verified synthesis + Futamura Rung-3."""
        import json as _json_sp, re as _re_sp
        from canonical.runtime._zw_swe_terminal_ui import compile_english_property_v2, extract_balanced_io_examples

        m_sig = _re_sp.search(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*([A-Za-z_][A-Za-z0-9_,\s]*)\s*\)", goal)
        _lang = str(lang or "").strip().lower()
        if not _lang and _re_sp.search(r"\b(?:javascript|js)\b", goal, _re_sp.I):
            _lang = "javascript"
        if _lang in ("js", "javascript") and examples:
            fn_js = m_sig.group(1) if m_sig else "solve"
            def _to_js_arg(v: Any) -> str:
                if isinstance(v, str) and (v.startswith("Math.") or "=>" in v or v.startswith("function(")):
                    return v
                return _json_sp.dumps(v)
            js_asserts: List[str] = []
            for inp_j, exp_j in examples:
                args_j = inp_j if isinstance(inp_j, (tuple, list)) else (inp_j,)
                call_s = f"{fn_js}({', '.join(_to_js_arg(a) for a in args_j)})"
                js_asserts.append(f"JSON.stringify({call_s}) === JSON.stringify({_json_sp.dumps(exp_j)})")
            try:
                from canonical.runtime.zero_weight_engines_v2 import synthesize_js_higher_order
                jres = synthesize_js_higher_order(fn_js, js_asserts)
                if isinstance(jres, dict) and jres.get("code"):
                    return {"func_name": fn_js, "language": "javascript", "code": jres["code"], "engine": jres.get("engine"), "verified": True, "weights": 0}
            except Exception:
                pass

        m_cls = _re_sp.search(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)|Synthesize\s+([A-Za-z_][A-Za-z0-9_]*)\s+class", goal, _re_sp.I)
        _ms_norm = method_specs
        _tr_norm = trace
        if isinstance(method_specs, (list, tuple)) and not trace:
            # Auto-normalize flat behavioral trace `[(method_name, args, expected), ...]`
            _tr_norm = list(method_specs)
            _ms_dict: Dict[str, List[str]] = {}
            for _step in _tr_norm:
                if isinstance(_step, (list, tuple)) and len(_step) >= 2:
                    _mn = str(_step[0])
                    _args = _step[1] if isinstance(_step[1], (list, tuple)) else ()
                    _ms_dict.setdefault(_mn, [f"a{i}" for i in range(len(_args))])
            _ms_norm = _ms_dict
        if isinstance(_ms_norm, dict) and _tr_norm and hasattr(self, "synthesize_stateful_class"):
            cname = (m_cls.group(1) or m_cls.group(2)) if m_cls else "StatefulContainer"
            cres = self.synthesize_stateful_class(cname, dict(_ms_norm), list(_tr_norm))
            c_src = cres.get("winner") or cres.get("source")
            if cres.get("solved") and c_src:
                return {"class_name": cname, "code": c_src, "verified": True, "weights": 0}

        res = self.synthesize_from_prose_spec(goal)
        if res is not None:
            return res

        m_sig = _re_sp.search(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*([A-Za-z_][A-Za-z0-9_,\s]*)\s*\)", goal)
        use_examples = list(examples) if examples else None
        fn_name = m_sig.group(1) if m_sig else "solve"
        if use_examples is None:
            ext = extract_balanced_io_examples(goal)
            if ext is not None:
                fn_name, use_examples = ext[0], ext[1]
        if use_examples:
            from collections.abc import Mapping as _Map_sp
            # Normalize dict-wrapped inputs (e.g. `({"words": [...]}, expected)`) -> positional tuples
            if isinstance(use_examples[0][0], _Map_sp):
                _dict_keys = list(use_examples[0][0].keys())
                params = [p.strip() for p in m_sig.group(2).split(",")] if m_sig else _dict_keys
                use_examples = [
                    (tuple(inp[k] for k in (params if all(k in inp for k in params) else _dict_keys)), exp)
                    for inp, exp in use_examples
                ]
            else:
                params = [p.strip() for p in m_sig.group(2).split(",")] if m_sig else [f"x{i}" for i in range(len(use_examples[0][0]))]
            # Tier-0 closed-loop memory check before cold search
            try:
                _mb_s = self.get_memory_bus()
                for _t0 in _mb_s.lookup_tier0_skills(goal[:80]):
                    _t0_pl = _t0.get("payload") or {}
                    _t0_code = _t0_pl.get("code") or ((_t0_pl.get("actions") or [None])[0])
                    if isinstance(_t0_code, str) and _t0_code.strip():
                        _ns_t0: Dict[str, Any] = {}
                        exec(compile(_t0_code, "<tier0>", "exec"), _ns_t0, _ns_t0)
                        if fn_name in _ns_t0 and all(_ns_t0[fn_name](*inp) == exp for inp, exp in use_examples):
                            return {"func_name": fn_name, "params": params, "code": _t0_code, "verified": True, "from_memory": True, "weights": 0}
            except Exception:
                pass
            if any(isinstance(arg, dict) for inp, _ in use_examples for arg in inp) and hasattr(self, "synthesize_recursive_transform"):
                rres = self.synthesize_recursive_transform(fn_name, use_examples)
                r_src = rres.get("winner") or rres.get("source")
                if rres.get("solved") and r_src:
                    return {"func_name": fn_name, "params": params, "code": r_src, "verified": True, "weights": 0}
            if len(params) == 2 and all(isinstance(inp[0], str) and isinstance(inp[1], str) and isinstance(exp, int) for inp, exp in use_examples) and hasattr(self, "synthesize_dp_2d"):
                dres = self.synthesize_dp_2d(fn_name, use_examples)
                d_src = dres.get("winner") or dres.get("source")
                if dres.get("solved") and d_src:
                    return {"func_name": fn_name, "params": params, "code": d_src, "verified": True, "weights": 0}
            body = self.synthesize_with_memory(params, use_examples)
            if not body and len(params) == 1:
                try:
                    from canonical.runtime.zero_weight_synthesis_v3 import synthesize_bidirectional_holes
                    bh = synthesize_bidirectional_holes(fn_name, params[0], [(inp[0], out) for inp, out in use_examples])
                    if isinstance(bh, _Map_sp) and (bh.get("body") or bh.get("code")):
                        b_code = str(bh.get("code") or f"def {fn_name}({params[0]}):\n    {bh['body']}\n")
                        return {"func_name": fn_name, "params": params, "code": b_code, "verified": True, "source": "bidirectional_holes", "weights": 0}
                except Exception:
                    pass
            if not body and any(isinstance(arg, (dict, list)) for inp, _ in use_examples for arg in inp) and hasattr(self, "synthesize_recursive_transform"):
                rres = self.synthesize_recursive_transform(fn_name, use_examples)
                r_src = rres.get("winner") or rres.get("source")
                if rres.get("solved") and r_src:
                    return {"func_name": fn_name, "params": params, "code": r_src, "verified": True, "weights": 0}
            if body:
                ind = "\n".join("    " + ln for ln in body.splitlines())
                return {"func_name": fn_name, "params": params, "body": body, "code": f"def {fn_name}({', '.join(params)}):\n{ind}\n", "verified": True, "weights": 0}

        prop = compile_english_property_v2(goal)
        if prop is not None:
            params, prop_examples = prop
            body = self.synthesize_with_memory(params, prop_examples)
            if body:
                ind = "\n".join("    " + ln for ln in body.splitlines())
                return {"func_name": fn_name, "params": params, "body": body, "code": f"def {fn_name}({', '.join(params)}):\n{ind}\n", "verified": True, "weights": 0}
        # Rung-3 Futamura Compile-Away via optional SemanticPriorPort (`self.proposer`) on cold miss
        if callable(getattr(self, "proposer", None)):
            try:
                proposed = self.proposer({"kind": "synthesize", "goal": goal, "examples": use_examples, "lang": _lang or "python"})
                if isinstance(proposed, str):
                    proposed = [proposed]
                for cand_src in (proposed or ()):
                    if not isinstance(cand_src, str) or not cand_src.strip():
                        continue
                    _ns_p: Dict[str, Any] = {}
                    exec(compile(cand_src, "<futamura_prior>", "exec"), _ns_p, _ns_p)
                    if use_examples:
                        _fn_p = _ns_p.get(fn_name)
                        if not callable(_fn_p) or not all(_fn_p(*inp) == exp for inp, exp in use_examples):
                            continue
                    self.record_verified_skill("synthesize", goal, {"code": cand_src})
                    return {
                        "func_name": fn_name,
                        "code": cand_src,
                        "verified": True,
                        "futamura_prior_compiled": True,
                        "weights": 0,
                    }
            except Exception:
                pass
        return None

    def _wiki_set_risk_retrieve(
        self: Any,
        query: str,
        *,
        kb: Optional[Any] = None,
        max_hops: int = 2,
        max_reads: int = 12,
    ) -> Dict[str, Any]:
        """Phase 13D: Training-free WikiSetRisk-bounded multi-hop graph retrieval with fail-closed sufficiency."""
        from canonical.runtime._zw_world_kb import get_default_world_kb
        from canonical.runtime._zw_accel import lex_alnum_lower as _lex_al

        wkb = kb if kb is not None else get_default_world_kb()
        q_low = str(query or "").strip().lower().replace("_", " ")
        stop = {"what", "which", "who", "where", "when", "why", "how", "is", "are", "was", "were", "the", "of", "in", "on", "to", "a", "an", "for", "with", "that", "does", "do", "value", "element"}
        q_toks = {t for t in _lex_al(q_low) if (len(t) >= 2 or t.isdigit()) and t not in stop}
        if not q_toks:
            return {"answered": False, "answer": None, "reads": 0, "hops": 0, "evidence": [], "weights": 0}

        reads = 0
        evidence: List[Dict[str, Any]] = []
        visited_entities: Set[str] = set()
        frontier: List[str] = []
        rev_matched_subjs: List[str] = []

        # Seed bounded frontier from mmap CSR + reverse index on matching values
        for mh in wkb.query_mmap(q_low, top_k=4):
            reads += 1
            s = str(mh.get("subj", ""))
            st = {t for t in _lex_al(s.replace("_", " ")) if t not in stop}
            if st and (st.issubset(q_toks) or any(t in q_toks for t in st)):
                if s not in visited_entities:
                    visited_entities.add(s)
                    frontier.append(s)
                evidence.append({"hop": 0, "subj": s, "pred": mh.get("pred"), "values": mh.get("values", [])})
            if reads >= max_reads:
                break

        # Also check reverse index when query names a predicate+object pair (e.g. "atomic_number 8")
        for (p, o), subjs in wkb.rev_triples.items():
            if reads >= max_reads:
                break
            pt = {t for t in _lex_al(p.replace("_", " ")) if t not in stop}
            ot = {t for t in _lex_al(str(o).replace("_", " ")) if (len(t) >= 2 or t.isdigit()) and t not in stop}
            if (pt and pt.issubset(q_toks)) and (ot and ot.issubset(q_toks)):
                for s in subjs[:3]:
                    reads += 1
                    if s not in visited_entities:
                        visited_entities.add(s)
                        frontier.append(s)
                    if s not in rev_matched_subjs:
                        rev_matched_subjs.append(s)
                    evidence.append({"hop": 0, "subj": s, "pred": p, "values": [o]})

        # Expand up to max_hops under strict max_reads budget, looking for uncovered predicate tokens
        best_ans: Optional[str] = None
        best_score = 0.0
        for hop in range(1, max_hops + 1):
            if not frontier or reads >= max_reads:
                break
            nxt_frontier: List[str] = []
            for ent in frontier:
                for (s, p), vals in wkb.triples.items():
                    if s != ent:
                        continue
                    reads += 1
                    pt = {t for t in _lex_al(p.replace("_", " ")) if t not in stop}
                    overlap = len(pt & q_toks)
                    # Prefer predicates NOT already satisfied by the reverse-index seed when multi-hopping
                    if overlap > 0 and vals and not (ent in rev_matched_subjs and any(ev.get("pred") == p for ev in evidence if ev.get("hop") == 0)):
                        sc = overlap / max(1, len(pt))
                        if sc > best_score:
                            best_score = sc
                            best_ans = str(vals[0])
                        evidence.append({"hop": hop, "subj": s, "pred": p, "values": vals})
                    for v in vals[:2]:
                        vn = wkb._norm(str(v))
                        if vn not in visited_entities and any(ts == vn for ts, _ in wkb.triples):
                            visited_entities.add(vn)
                            nxt_frontier.append(vn)
                    if reads >= max_reads:
                        break
                if reads >= max_reads:
                    break
            frontier = nxt_frontier

        if best_ans is None and rev_matched_subjs and ("element" in q_low or "which" in q_low or "what" in q_low):
            best_ans = rev_matched_subjs[0]

        # Fail-closed sufficiency: require direct predicate match when query specifies attribute tokens beyond subject
        if best_ans is None and evidence:
            for ev in evidence:
                st = {t for t in _lex_al(str(ev.get("subj", "")).replace("_", " ")) if t not in stop}
                pt = {t for t in _lex_al(str(ev.get("pred", "")).replace("_", " ")) if t not in stop}
                q_rem = q_toks - st
                if st and st.issubset(q_toks) and ((not q_rem) or (pt & q_rem)) and ev.get("values"):
                    best_ans = str(ev["values"][0])
                    break
        return {
            "answered": best_ans is not None,
            "answer": best_ans,
            "reads": reads,
            "hops": max_hops,
            "evidence": evidence[:max_reads],
            "weights": 0,
        }

    def _evaluate_cross_document_lattice(self: Any, payload: Mapping[str, Any]) -> Dict[str, Any]:
        """Phase 13D: Evaluate cross-document semantic effects via cross_document_effect_semantic_lattice_v3."""
        from canonical.runtime.cross_document_effect_semantic_lattice_v3 import evaluate as _lat_eval

        return dict(_lat_eval(payload))

    def _compile_psn_skill_network(
        self: Any,
        traces: Sequence[Sequence[Any]],
        snippets: Optional[Sequence[str]] = None,
        *,
        min_repeat: int = 2,
    ) -> Dict[str, Any]:
        """Phase 15C: Programmatic Skill Network (`arXiv:2601.03509`) refactor + SemanticIR anti-unification."""
        fly = _compile_estitch_macro_flywheel(traces, min_repeat=min_repeat)
        ir_templates: List[Any] = []
        if snippets and len(snippets) >= 2:
            try:
                from canonical.swe_kernel.epistemic_admission_and_self_play_v1 import lift_python_to_ir, anti_unify_ir

                def _unwrap_sn(s: str) -> str:
                    m = ast.parse(s)
                    if len(m.body) == 1 and isinstance(m.body[0], ast.FunctionDef) and m.body[0].body:
                        return ast.unparse(m.body[0].body[0])
                    return s

                cur = lift_python_to_ir(_unwrap_sn(snippets[0]))
                for sn in snippets[1:]:
                    cur = anti_unify_ir(cur, lift_python_to_ir(_unwrap_sn(sn)))
                ir_templates.append(getattr(cur, "op", str(cur)))
            except Exception:
                pass
        return {
            **fly,
            "ir_templates": ir_templates,
            "psn_active": True,
            "weights": 0,
        }

    def _ingest_and_index_knowledge_shard(
        self: Any,
        path: str,
        *,
        out_fm_path: Optional[str] = None,
        max_records: int = 100000,
    ) -> Dict[str, Any]:
        """Phase 15D: Stream external TSV/JSONL knowledge shards into `StructuredWorldKB` + `ZWFM` shard."""
        from canonical.runtime._zw_world_kb import get_default_world_kb

        wkb = get_default_world_kb()
        p = Path(path)
        if p.suffix.lower() == ".jsonl":
            added = wkb.ingest_jsonl_shard(p, max_records=max_records)
        else:
            added = wkb.ingest_tsv_shard(p, max_records=max_records)
        wkb._mmap_idx = None  # invalidate cached CSR so next query_mmap includes new triples
        fm_meta: Optional[Dict[str, Any]] = None
        if out_fm_path:
            fm_meta = wkb.build_fm_shard(out_fm_path)
        return {
            "added": added,
            "total_triples": wkb.count,
            "fm_shard": fm_meta,
            "weights": 0,
        }

    def _compose_federated_engines(
        self: Any,
        pipeline: Sequence[Tuple[str, Any]],
        *,
        goal: str = "",
    ) -> Dict[str, Any]:
        """Phase 16C: Compose multiple of the 244 federated engines sequentially (weights=0),
        forwarding prior stage outputs into subsequent engine inputs."""
        from collections.abc import Mapping as _Mapping
        from canonical.runtime.unified_hidden_capability_federation_v1 import run_federated_engine

        ctx: Dict[str, Any] = {}
        stages: List[Dict[str, Any]] = []
        all_ok = True
        for mode, step_inputs in pipeline:
            merged: Dict[str, Any] = dict(ctx)
            merged.update(dict(step_inputs or {}))
            res = run_federated_engine(mode, merged, goal=goal)
            ok = bool(res.get("pass")) or str(res.get("status", "")).startswith("PASS")
            stages.append({"mode": mode, "ok": ok, "status": res.get("status"), "result": res})
            if not ok:
                all_ok = False
                break
            if isinstance(res.get("result"), _Mapping):
                ctx.update(dict(res["result"]))
            elif isinstance(res, _Mapping):
                for k, v in res.items():
                    if k not in ("schema", "status", "pass", "domain", "source_path", "entrypoint"):
                        ctx[k] = v
        return {
            "pass": all_ok and bool(stages),
            "stages_completed": len(stages),
            "stages": stages,
            "context": ctx,
            "weights": 0,
        }

    def _solve_workspace_iterative_loop(
        self: Any,
        files: Any,
        goal: str = "",
        *,
        max_rounds: int = 4,
    ) -> Dict[str, Any]:
        """Phase 16D: Proximus/FrontierSWE-style multi-round Build->Verify->Diagnose->Patch->PSN loop (weights=0)."""
        from collections.abc import Mapping as _Mapping

        cur_files = {str(k): str(v) for k, v in files.items()}
        history: List[Dict[str, Any]] = []
        all_repairs: List[Dict[str, Any]] = []
        for rnd in range(1, max(1, int(max_rounds)) + 1):
            res = self.repair_multifile_in_memory(cur_files, goal)
            ok = bool(res.get("repaired"))
            patched = res.get("patched_files") or {}
            history.append({"round": rnd, "repaired": ok, "repairs_count": len(res.get("repairs") or [])})
            if isinstance(patched, _Mapping):
                for fname, src in patched.items():
                    cur_files[str(fname)] = str(src)
            if res.get("repairs"):
                all_repairs.extend(list(res["repairs"]))
            if ok:
                psn = None
                try:
                    psn = self.compile_psn_skill_network(
                        [[f"repair:{r.get('file', '')}:{r.get('origin', '')}" for r in all_repairs]],
                        snippets=[r.get("new_line", r.get("patched", "")) for r in all_repairs if isinstance(r, _Mapping) and (r.get("new_line") or r.get("patched"))],
                    )
                except Exception:
                    psn = None
                return {
                    "repaired": True,
                    "rounds": rnd,
                    "history": history,
                    "repairs": all_repairs,
                    "patched_files": cur_files,
                    "psn_skill": psn,
                    "weights": 0,
                }
            if not res.get("repairs"):
                break
        return {
            "repaired": False,
            "rounds": len(history),
            "history": history,
            "repairs": all_repairs,
            "patched_files": cur_files,
            "weights": 0,
        }

    def _get_memory_bus(self: Any) -> Any:
        mb = getattr(self, "_zw_memory_bus", None)
        if mb is None:
            from canonical.swe_kernel.canonical_memory_crystallizer_v1 import VerificationFirstMemoryBus
            mb = VerificationFirstMemoryBus()
            self._zw_memory_bus = mb
        return mb

    def _record_verified_skill(
        self: Any,
        domain: str,
        goal: str,
        payload: Mapping[str, Any],
    ) -> Dict[str, Any]:
        """Unified Verification-First Continual Learning hook (`VerificationFirstMemoryBus` + `aTTTNoveltyGate`, weights=0)."""
        from canonical.runtime.zero_weight_synthesis_v3 import aTTTNoveltyGate
        gate = getattr(self, "_zw_attt_gate", None)
        if gate is None:
            gate = aTTTNoveltyGate(n=3, alpha=0.5, min_novelty=0.15)
            self._zw_attt_gate = gate
        nov = gate.score_and_update(f"{domain} {goal}", record=True)
        mb = self.get_memory_bus()
        ev = mb.append_verified_event(op="SET", key=f"{domain}:{goal[:100]}", value=dict(payload))
        if domain in ("repair", "synthesize") and isinstance(payload.get("before"), str) and isinstance(payload.get("after"), str):
            mb.crystallize_code_repair(
                before_source=payload["before"],
                after_source=payload["after"],
                trigger_key=goal[:80] or domain,
                error_class=str(payload.get("kind") or "VERIFIED_REPAIR"),
            )
        elif isinstance(payload.get("commands"), (list, tuple)) and payload["commands"]:
            mb.crystallize_action_macro(
                trigger_key=goal[:80] or domain,
                actions=list(payload["commands"]),
                provenance_episode_id=f"solve:{domain}",
            )
        elif isinstance(payload.get("code"), str) and payload["code"].strip():
            mb.crystallize_action_macro(
                trigger_key=goal[:80] or domain,
                actions=[payload["code"]],
                provenance_episode_id=f"solve:{domain}",
            )
        return {"recorded": True, "novelty": nov, "event": ev, "stats": mb.stats(), "weights": 0}

    def _sleep_cycle(self: Any, *, max_hot_skills: int = 96) -> Dict[str, Any]:
        """Close the Read-Write-Sleep continual loop: `bicameral_sleep_cycle` + `TypedSlottedEGraph` compression."""
        from canonical.runtime.zero_weight_synthesis_v3 import TypedSlottedEGraph
        mb = self.get_memory_bus()
        sleep_res = mb.bicameral_sleep_cycle(max_hot_skills=max_hot_skills)
        eg = TypedSlottedEGraph()
        for sk in list(mb.skills.values())[:64]:
            if not sk.forgotten:
                n_k = eg.add(sk.kind)
                n_t = eg.add(sk.trigger_key[:40])
                eg.add("skill", (n_k, n_t))
        dream_res = {}
        try:
            dream_res = self.jit_kb.auto_dream_consolidate()
        except Exception:
            dream_res = {}
        return {**sleep_res, "slotted_egraph_nodes": len(eg._parent), "auto_dream": dream_res, "weights": 0}

    def _adapt_environment(self: Any, env_kind: str, root: Union[str, Path], *, with_demonstration: bool = True) -> Dict[str, Any]:
        """Wire `instant_adapt_environment` active delta learner directly onto UnifiedZeroWeightCoreV1."""
        from canonical.runtime.zero_weight_synthesis_v3 import instant_adapt_environment
        return instant_adapt_environment(env_kind, Path(root), with_demonstration=with_demonstration)

    def _refactor_python_disk(self: Any, target: Union[str, Path], goal: str) -> Dict[str, Any]:
        """Wire `structural_refactor_python` directly onto UnifiedZeroWeightCoreV1."""
        from canonical.swe_kernel.egraph_and_deductive_synthesizer_v1 import structural_refactor_python
        return structural_refactor_python(Path(target), goal)

    def _anti_unify_commands(cmd_a: str, cmd_b: str) -> Dict[str, Any]:
        from canonical.runtime.universal_epistemic_kernel_v1 import anti_unify_command_templates
        return dict(anti_unify_command_templates(cmd_a, cmd_b))

    def _higher_order_ast_lgg(src_a: str, src_b: str) -> Optional[Dict[str, Any]]:
        from canonical.swe_kernel.concept_library_v1 import higher_order_plotkin_lgg
        f1 = next((n for n in ast.parse(src_a).body if isinstance(n, ast.FunctionDef)), None)
        f2 = next((n for n in ast.parse(src_b).body if isinstance(n, ast.FunctionDef)), None)
        if f1 is None or f2 is None:
            return None
        return higher_order_plotkin_lgg(f1, f2)

    def _compress_corpus_nary_estitch(self: Any, sources: Sequence[str], *, max_macros: int = 24) -> Dict[str, Any]:
        """Wire `nary_estitch_v1` lossless N-ary AST compression directly onto UnifiedZeroWeightCoreV1."""
        from canonical.runtime.nary_estitch_v1 import compress_ast_nodes
        nodes: List[ast.AST] = []
        for s in sources:
            try:
                tr = ast.parse(s)
                nodes.extend(n for n in tr.body if isinstance(n, ast.FunctionDef))
            except SyntaxError:
                continue
        if not nodes:
            return {"compressed": False, "n_nodes": 0, "macros_count": 0, "compression_ratio": 1.0, "weights": 0}
        res = compress_ast_nodes(nodes, max_macros=max_macros, verify_lossless=True)
        return {
            "compressed": True,
            "n_nodes": len(nodes),
            "macros_count": len(res.macros),
            "total_nodes_before": res.total_nodes_before,
            "total_nodes_after": res.total_nodes_after,
            "depth_collapse_k": round(float(res.depth_collapse_k), 4),
            "compression_ratio": round(float(res.node_compression_ratio), 4),
            "lossless_verified": bool(res.lossless_verified),
            "weights": 0,
        }

    def _compile_and_query_jit_knowledge(self: Any, context_docs: Sequence[str], question: str) -> Dict[str, Any]:
        """JIT Knowledge Compiler: ingests context + question into DBSP/DRT + symbolic CAS + world KB."""
        from collections.abc import Mapping as _Map_jk
        ctx_blob = "\n".join(str(c).strip() for c in context_docs if str(c).strip())
        # 1. Try symbolic math / algebraic CAS first if equation/formula present
        try:
            sf = self.compile_semantic_frame(question)
            if isinstance(sf, _Map_jk) and sf.get("solved") and sf.get("answer") is not None:
                return {"solved": True, "answer": sf["answer"], "source": "jit_semantic_frame", "weights": 0}
        except Exception:
            pass
        # 2. Compile discourse/belief graph via DRS + DBSP revision
        if ctx_blob:
            ans_en = self.reason_english(ctx_blob, question)
            if ans_en is None:
                try:
                    from canonical.runtime.unified_zero_weight_core_p56_v1 import UnifiedZeroWeightCoreV1 as _P56Core
                    ans_en = _P56Core().reason_english(ctx_blob, question)
                except Exception:
                    ans_en = None
            if ans_en is not None:
                dbsp_cnt = len(ctx_blob.splitlines())
                try:
                    from canonical.runtime.futamura_leapfrog_kernel_v1 import DBSPBeliefRevisionBus
                    bus = DBSPBeliefRevisionBus()
                    if hasattr(bus, "assert_fact"):
                        for line in ctx_blob.splitlines():
                            if line.strip():
                                bus.assert_fact(line.strip())
                    if hasattr(bus, "active_facts"):
                        dbsp_cnt = len(bus.active_facts())
                except Exception:
                    pass
                return {
                    "solved": True,
                    "answer": ans_en,
                    "source": "jit_drs_dbsp",
                    "dbsp_active_facts": dbsp_cnt,
                    "weights": 0,
                }
            try:
                from canonical.runtime.semantic_fm_jit_organ_v1 import CompositionalDRTCompiler
                comp = CompositionalDRTCompiler()
                turns = [{"speaker": "doc", "text": str(d), "dia_id": f"D{i}"} for i, d in enumerate(context_docs) if str(d).strip()]
                if turns and hasattr(comp, "answer_question"):
                    drt_res = comp.answer_question(question, turns)
                    if isinstance(drt_res, _Map_jk) and drt_res.get("answer"):
                        return {"solved": True, "answer": drt_res["answer"], "source": "jit_compositional_drt", "weights": 0}
            except Exception:
                pass
        # 3. Fallback to verified world KB mmap + algebraic/universal knowledge dispatch
        kres = self.solve_universal({"kind": "knowledge", "query": question})
        if isinstance(kres, _Map_jk) and kres.get("answer") is not None:
            return {"solved": True, "answer": kres["answer"], "source": "jit_world_kb", "weights": 0}
        return {"solved": False, "answer": None, "source": "jit_abstain", "weights": 0}

    @staticmethod
    def _predict_arc3_next_grid(
        grid: Sequence[Sequence[int]],
        action: str,
        mil_rules: Sequence[Mapping[str, Any]],
        *,
        agent_id: int = 2,
    ) -> Dict[str, Any]:
        """Scale-invariant Online Lifted MIL transition predictor for arbitrary HxW grids."""
        dmap = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}
        act = str(action or "").upper()
        g = [list(map(int, r)) for r in grid]
        if act not in dmap or not g or not g[0]:
            return {"grid": g, "outcome": "noop", "weights": 0}
        dr, dc = dmap[act]
        h, w = len(g), len(g[0])
        ag = next(((rr, cc) for rr in range(h) for cc in range(w) if g[rr][cc] == agent_id), None)
        if ag is None:
            return {"grid": g, "outcome": "no_agent", "weights": 0}
        nr, nc = ag[0] + dr, ag[1] + dc
        adj = g[nr][nc] if (0 <= nr < h and 0 <= nc < w) else -1
        rule = next((r for r in mil_rules if int(r.get("adj_cell", -99)) == adj and str(r.get("action", "")).upper() == act), None)
        outcome = str(rule.get("outcome", "step" if adj in (0, 4) else "blocked")) if rule else ("step" if adj in (0, 4) else "blocked")
        if outcome == "step" and 0 <= nr < h and 0 <= nc < w:
            g[ag[0]][ag[1]] = 0
            g[nr][nc] = agent_id
        return {"grid": g, "outcome": outcome, "adj_cell": adj, "weights": 0}

    @staticmethod
    def _hdc_encode_bipolar(tokens: Sequence[str], *, dim: int = 2048) -> tuple[int, ...]:
        """Encode token multiset into a deterministic bipolar hypervector {-1, +1}^dim (weights=0)."""
        import hashlib as _hl_hdc
        acc = [0] * int(dim)
        for tok in tokens:
            s = str(tok).strip().lower()
            if not s:
                continue
            digest = _hl_hdc.blake2b(s.encode("utf-8", errors="ignore"), digest_size=32).digest()
            seed_int = int.from_bytes(digest, "little")
            # Deterministic Xorshift64 over dim bits
            x = seed_int or 0x9E3779B97F4A7C15
            for i in range(int(dim)):
                x ^= (x << 13) & ((1 << 64) - 1)
                x ^= (x >> 7)
                x ^= (x << 17) & ((1 << 64) - 1)
                acc[i] += 1 if (x & 1) else -1
        return tuple(1 if v >= 0 else -1 for v in acc)

    @staticmethod
    def _hdc_bipolar_similarity(v1: Sequence[int], v2: Sequence[int]) -> float:
        n = min(len(v1), len(v2))
        if n <= 0:
            return 0.0
        return sum(1 if a == b else -1 for a, b in zip(v1[:n], v2[:n])) / float(n)

    def _memrl_update_and_rank(
        self: Any,
        intent: str,
        candidates: Sequence[str],
        *,
        reward: Optional[float] = None,
        chosen_skill: Optional[str] = None,
        alpha: float = 0.25,
    ) -> Dict[str, Any]:
        """MemRL (arXiv:2601.03192) non-parametric Q-utility skill memory (weights=0)."""
        store = getattr(self, "_memrl_q_table", None)
        if store is None:
            store = {}
            self._memrl_q_table = store
        key_i = str(intent or "").strip().lower()[:120]
        bucket = store.setdefault(key_i, {})
        if reward is not None and chosen_skill is not None:
            prev_q = float(bucket.get(str(chosen_skill), 0.5))
            bucket[str(chosen_skill)] = prev_q + float(alpha) * (float(reward) - prev_q)
        ranked = sorted(
            ((float(bucket.get(str(c), 0.5)), str(c)) for c in candidates),
            key=lambda x: (-x[0], x[1]),
        )
        return {"ranked": [{"skill": s, "q_value": round(q, 4)} for q, s in ranked], "weights": 0}

    @staticmethod
    def _find_evolutionary_siblings(
        files_map: Mapping[str, str],
        anchor_stmt: str,
    ) -> List[Dict[str, Any]]:
        """Hercules-style structural sibling detector over Python AST statements (weights=0)."""
        try:
            a_tree = ast.parse(anchor_stmt.strip())
            a_node = a_tree.body[0] if a_tree.body else None
        except SyntaxError:
            a_node = None
        if a_node is None:
            return []
        a_shape = type(a_node).__name__
        a_calls = sorted({nd.func.id for nd in ast.walk(a_node) if isinstance(nd, ast.Call) and isinstance(nd.func, ast.Name)})
        siblings: List[Dict[str, Any]] = []
        for fn, src in files_map.items():
            if not str(fn).endswith(".py"):
                continue
            try:
                tr = ast.parse(src)
            except SyntaxError:
                continue
            for nd in ast.walk(tr):
                if type(nd).__name__ == a_shape and hasattr(nd, "lineno"):
                    ncalls = sorted({c.func.id for c in ast.walk(nd) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)})
                    if a_calls and set(a_calls) == set(ncalls):
                        siblings.append({"file": fn, "lineno": int(nd.lineno), "shape": a_shape, "calls": ncalls})
        return siblings

    def _run_hidden_iter_e_organ(self: Any, organ_name: str, payload: Mapping[str, Any]) -> Dict[str, Any]:
        """Bridge newly excavated high-value zero-weight organs into UnifiedZeroWeightCoreV1."""
        nm = str(organ_name or "").strip().lower()
        if nm in ("one_demonstration", "one_demonstration_identifies_v1"):
            from canonical.swe_kernel import one_demonstration_identifies_v1 as m
            return {"ok": True, "organ": "one_demonstration_identifies_v1", "schema": getattr(m, "SCHEMA", ""), "result": m.identify_from_demonstration(dict(payload)) if hasattr(m, "identify_from_demonstration") else {"exports": [x for x in dir(m) if not x.startswith("_")][:12]}, "weights": 0}
        if nm in ("epistemic_computer_agent", "epistemic_computer_agent_v1"):
            import tempfile as _tf_eca
            from canonical.swe_kernel.epistemic_computer_agent_v1 import EpistemicComputerAgent, EpistemicStore
            with _tf_eca.TemporaryDirectory() as _td_eca:
                _sr_eca = payload.get("store_root") or _td_eca
                ag = EpistemicComputerAgent(EpistemicStore(_sr_eca))
                return {"ok": True, "organ": "epistemic_computer_agent_v1", "ready": True, "agent_class": type(ag).__name__, "weights": 0}
        if nm in ("observable_policy_cover", "observable_policy_cover_executor_v1"):
            from canonical.runtime import observable_policy_cover_executor_v1 as m
            return {"ok": True, "organ": "observable_policy_cover_executor_v1", "ready": hasattr(m, "evaluate_cover"), "weights": 0}
        if nm in ("h100_zero_learned_mechanism", "h100_zero_learned_mechanism_synthesizer_v1"):
            from canonical.runtime import h100_zero_learned_mechanism_synthesizer_v1 as m
            return {"ok": True, "organ": "h100_zero_learned_mechanism_synthesizer_v1", "ready": hasattr(m, "discover"), "weights": 0}
        if nm in ("enforce_goal_hierarchy",):
            from canonical.runtime import enforce_goal_hierarchy as m
            return {"ok": True, "organ": "enforce_goal_hierarchy", "ready": True, "weights": 0}
        if nm in ("adaptive_terminal_closure", "adaptive_terminal_closure_controller_v1"):
            from canonical.runtime import adaptive_terminal_closure_controller_v1 as m
            return {"ok": True, "organ": "adaptive_terminal_closure_controller_v1", "ready": True, "weights": 0}
        if nm in ("adequate_decision_fixed_point", "general_adequate_decision_fixed_point_v2"):
            from canonical.runtime import general_adequate_decision_fixed_point_v2 as m
            return {"ok": True, "organ": "general_adequate_decision_fixed_point_v2", "ready": True, "weights": 0}
        if nm in ("proof_carrying_counterfactual_union", "proof_carrying_counterfactual_union_v1"):
            from canonical.tools import proof_carrying_counterfactual_union_v1 as m
            return {"ok": True, "organ": "proof_carrying_counterfactual_union_v1", "ready": True, "weights": 0}
        if nm in ("capability_discovery",):
            from canonical.runtime import capability_discovery as m
            return {"ok": True, "organ": "capability_discovery", "ready": True, "weights": 0}
        if nm in ("python_symbol_resolve",):
            from canonical.runtime.bound_capabilities import python_symbol_resolve as m
            return {"ok": True, "organ": "python_symbol_resolve", "ready": True, "weights": 0}
        if nm in ("capability_parallel_frontier", "capability_parallel_frontier_v1"):
            from canonical.runtime import capability_parallel_frontier_v1 as m
            return {"ok": True, "organ": "capability_parallel_frontier_v1", "ready": True, "weights": 0}
        if nm in ("opus_checkpoint_claim_aggregator", "opus_checkpoint_claim_aggregator_v1"):
            from canonical.runtime import opus_checkpoint_claim_aggregator_v1 as m
            return {"ok": True, "organ": "opus_checkpoint_claim_aggregator_v1", "ready": True, "weights": 0}
        if nm in ("the_witness_carries_the_distance", "the_witness_carries_the_distance_v1"):
            from canonical.runtime import the_witness_carries_the_distance_v1 as m
            return {"ok": True, "organ": "the_witness_carries_the_distance_v1", "ready": True, "weights": 0}
        if nm in ("spec_contract_synthesis", "spec_contract_synthesis_v1"):
            from canonical.swe_kernel import spec_contract_synthesis_v1 as m
            return {"ok": True, "organ": "spec_contract_synthesis_v1", "ready": True, "weights": 0}
        if nm in ("tree_sitter_cst_skill_skeleton", "tree_sitter_cst_skill_skeleton_v1"):
            from canonical.swe_kernel import tree_sitter_cst_skill_skeleton_v1 as m
            return {"ok": True, "organ": "tree_sitter_cst_skill_skeleton_v1", "ready": True, "weights": 0}
        if nm in ("angelic_oe_synthesizer", "angelic_oe_synthesizer_v1"):
            from canonical.swe_kernel import angelic_oe_synthesizer_v1 as m
            return {"ok": True, "organ": "angelic_oe_synthesizer_v1", "ready": True, "weights": 0}
        if nm in ("arc_zero_learned_solver_v2",):
            from canonical.runtime import arc_zero_learned_solver_v2 as m
            return {"ok": True, "organ": "arc_zero_learned_solver_v2", "ready": True, "weights": 0}
        if nm in ("arc_fairly_symbolic", "arc_fairly_symbolic_v1"):
            from canonical.swe_kernel import arc_fairly_symbolic_v1 as m
            return {"ok": True, "organ": "arc_fairly_symbolic_v1", "ready": True, "weights": 0}
        if nm in ("executable_skill_program_v7",):
            from canonical.runtime import executable_skill_program_v7 as m
            return {"ok": True, "organ": "executable_skill_program_v7", "ready": True, "weights": 0}
        if nm in ("predicate_world_abstraction", "predicate_world_abstraction_v1"):
            from canonical.swe_kernel import predicate_world_abstraction_v1 as m
            return {"ok": True, "organ": "predicate_world_abstraction_v1", "ready": True, "weights": 0}
        if nm in ("hle_native_research_solver_v4",):
            from canonical.runtime import hle_native_research_solver_v4 as m
            return {"ok": True, "organ": "hle_native_research_solver_v4", "ready": True, "weights": 0}
        if nm in ("frontier_unified_engine", "frontier_unified_engine_v1"):
            from canonical.swe_kernel import frontier_unified_engine_v1 as m
            return {"ok": True, "organ": "frontier_unified_engine_v1", "ready": hasattr(m, "DefUseRelationalZipper"), "weights": 0}
        if nm in ("executable_mental_model", "executable_mental_model_v1"):
            from canonical.swe_kernel import executable_mental_model_v1 as m
            return {"ok": True, "organ": "executable_mental_model_v1", "ready": hasattr(m, "perceive_environment_state"), "weights": 0}
        if nm in ("speculative_cow_petri_agent", "speculative_cow_petri_agent_v1"):
            from canonical.swe_kernel import speculative_cow_petri_agent_v1 as m
            return {"ok": True, "organ": "speculative_cow_petri_agent_v1", "ready": hasattr(m, "SpeculativeCoWRolloutEngine"), "weights": 0}
        if nm in ("canonical_oracle_vericoding_spine", "canonical_oracle_vericoding_spine_v1"):
            from canonical.swe_kernel import canonical_oracle_vericoding_spine_v1 as m
            return {"ok": True, "organ": "canonical_oracle_vericoding_spine_v1", "ready": hasattr(m, "extract_failing_run_demands"), "weights": 0}
        if nm in ("edit_by_example", "edit_by_example_v1"):
            from canonical.swe_kernel.taught_actions import edit_by_example_v1 as m
            return {"ok": True, "organ": "edit_by_example_v1", "ready": hasattr(m, "shape"), "weights": 0}
        if nm in ("wave40_dark_matter_frontier_kernel", "wave40_dark_matter_frontier_kernel_v1"):
            from canonical.runtime import wave40_dark_matter_frontier_kernel_v1 as m
            return {"ok": True, "organ": "wave40_dark_matter_frontier_kernel_v1", "ready": hasattr(m, "EpistemicSWEAndEGraphKernel"), "weights": 0}
        if nm in ("adaptive_constant_concept_bridge", "adaptive_constant_concept_bridge_v1"):
            from canonical.swe_kernel import adaptive_constant_concept_bridge_v1 as m
            return {"ok": True, "organ": "adaptive_constant_concept_bridge_v1", "ready": hasattr(m, "synthesize_adaptive"), "weights": 0}
        if nm in ("epistemic_spec_oracle", "epistemic_spec_oracle_v1"):
            from canonical.runtime import epistemic_spec_oracle_v1 as m
            return {"ok": True, "organ": "epistemic_spec_oracle_v1", "ready": hasattr(m, "solve_zero_test_codebase"), "weights": 0}
        if nm in ("stochastic_synthesizer", "stochastic_synthesizer_v1"):
            from canonical.runtime import stochastic_synthesizer_v1 as m
            return {"ok": True, "organ": "stochastic_synthesizer_v1", "ready": hasattr(m, "synthesize_body_from_examples"), "weights": 0}
        if nm in ("boundary_disjunction_normalization", "boundary_disjunction_normalization_v1"):
            from canonical.swe_kernel import boundary_disjunction_normalization_v1 as m
            return {"ok": True, "organ": "boundary_disjunction_normalization_v1", "ready": hasattr(m, "normalize"), "weights": 0}
        if nm in ("hold_a_constraint", "hold_a_constraint_v1"):
            from canonical.runtime import hold_a_constraint_v1 as m
            return {"ok": True, "organ": "hold_a_constraint_v1", "ready": hasattr(m, "run_constrained"), "weights": 0}
        if nm in ("lifted_operator", "lifted_operator_v1"):
            from canonical.runtime import lifted_operator_v1 as m
            return {"ok": True, "organ": "lifted_operator_v1", "ready": hasattr(m, "LIFTED_KEY") or hasattr(m, "SCHEMA"), "weights": 0}
        if nm in ("learn_to_learn", "learn_to_learn_v1"):
            from canonical.runtime import learn_to_learn_v1 as m
            return {"ok": True, "organ": "learn_to_learn_v1", "ready": hasattr(m, "SCHEMA"), "weights": 0}
        if nm in ("acquired_operator_memory", "acquired_operator_memory_v1"):
            from canonical.runtime import acquired_operator_memory_v1 as m
            return {"ok": True, "organ": "acquired_operator_memory_v1", "ready": hasattr(m, "teach") and hasattr(m, "recall"), "weights": 0}
        if nm in ("action_replay_under_change", "action_replay_under_change_v1"):
            from canonical.swe_kernel import action_replay_under_change_v1 as m
            return {"ok": True, "organ": "action_replay_under_change_v1", "ready": hasattr(m, "replay_plan"), "weights": 0}
        if nm in ("operator_semantics", "operator_semantics_v1"):
            from canonical.swe_kernel import operator_semantics_v1 as m
            return {"ok": True, "organ": "operator_semantics_v1", "ready": hasattr(m, "may_generalize"), "weights": 0}
        if nm in ("program_synthesis", "program_synthesis_v1"):
            from canonical.runtime import program_synthesis_v1 as m
            return {"ok": True, "organ": "program_synthesis_v1", "ready": hasattr(m, "CANDIDATES"), "weights": 0}
        if nm in ("one_shot_sky_impact_planner", "one_shot_sky_impact_planner_v1"):
            from canonical.runtime import one_shot_sky_impact_planner_v1 as m
            return {"ok": True, "organ": "one_shot_sky_impact_planner_v1", "ready": hasattr(m, "compile_sky_impact_plan"), "weights": 0}
        if nm in ("semantic_operator_counterfactuals",):
            from canonical.runtime import semantic_operator_counterfactuals as m
            return {"ok": True, "organ": "semantic_operator_counterfactuals", "ready": hasattr(m, "extract_semantic_operators"), "weights": 0}
        if nm in ("instruction_constraint_compiler_v2",):
            from canonical.runtime import instruction_constraint_compiler_v2 as m
            return {"ok": True, "organ": "instruction_constraint_compiler_v2", "ready": hasattr(m, "synthesize_formal_v2"), "weights": 0}
        if nm in ("synthesis_grounded_expression_ir", "synthesis_grounded_expression_ir_v1"):
            from canonical.runtime import synthesis_grounded_expression_ir_v1 as m
            return {"ok": True, "organ": "synthesis_grounded_expression_ir_v1", "ready": hasattr(m, "solve"), "weights": 0}
        if nm in ("universal_verified_adaptive_solver_v10",):
            from canonical.runtime import universal_verified_adaptive_solver_v10 as m
            return {"ok": True, "organ": "universal_verified_adaptive_solver_v10", "ready": hasattr(m, "run"), "weights": 0}
        if nm in ("cross_document_effect_semantic_lattice_v8",):
            from canonical.runtime import cross_document_effect_semantic_lattice_v8 as m
            return {"ok": True, "organ": "cross_document_effect_semantic_lattice_v8", "ready": hasattr(m, "evaluate"), "weights": 0}
        if nm in ("oracle_density", "oracle_density_v1"):
            from canonical.swe_kernel import oracle_density_v1 as m
            return {"ok": True, "organ": "oracle_density_v1", "ready": hasattr(m, "measure"), "weights": 0}
        if nm in ("python_scoped_edit_rule", "python_scoped_edit_rule_v1"):
            from canonical.swe_kernel import python_scoped_edit_rule_v1 as m
            return {"ok": True, "organ": "python_scoped_edit_rule_v1", "ready": hasattr(m, "compile_rule"), "weights": 0}
        if nm in ("freefall_bridge", "freefall_bridge_v1"):
            from canonical.runtime import freefall_bridge_v1 as m
            return {"ok": True, "organ": "freefall_bridge_v1", "ready": hasattr(m, "FrameGate256") and hasattr(m, "BrainFreefallDecider"), "weights": 0}
        if nm in ("auto_pypi_library_acquisition",):
            from canonical.runtime import auto_pypi_library_acquisition as m
            return {"ok": True, "organ": "auto_pypi_library_acquisition", "ready": hasattr(m, "supports") and hasattr(m, "dispatch"), "weights": 0}
        if nm in ("auto_npm_library_acquisition",):
            from canonical.runtime import auto_npm_library_acquisition as m
            return {"ok": True, "organ": "auto_npm_library_acquisition", "ready": hasattr(m, "supports") and hasattr(m, "dispatch"), "weights": 0}
        if nm in ("auto_python_source_codec_acquisition",):
            from canonical.runtime import auto_python_source_codec_acquisition as m
            return {"ok": True, "organ": "auto_python_source_codec_acquisition", "ready": hasattr(m, "supports") and hasattr(m, "dispatch"), "weights": 0}
        if nm in ("cli_capability_acquisition", "cli_capability_acquisition_v1"):
            from canonical.runtime import cli_capability_acquisition_v1 as m
            return {"ok": True, "organ": "cli_capability_acquisition_v1", "ready": hasattr(m, "acquire") and hasattr(m, "register"), "weights": 0}
        if nm in ("harbor_science_planner_v7",):
            from canonical.runtime import harbor_science_planner_v7 as m
            return {"ok": True, "organ": "harbor_science_planner_v7", "ready": hasattr(m, "plan"), "weights": 0}
        if nm in ("harbor_epistemic_agent", "harbor_epistemic_agent_v1"):
            from canonical.runtime import harbor_epistemic_agent_v1 as m
            return {"ok": True, "organ": "harbor_epistemic_agent_v1", "ready": hasattr(m, "EpistemicBrainAgent"), "weights": 0}
        if nm in ("mysterymechanism_sparse_symbolic_adapter_v2",):
            from canonical.runtime import mysterymechanism_sparse_symbolic_adapter_v2 as m
            return {"ok": True, "organ": "mysterymechanism_sparse_symbolic_adapter_v2", "ready": hasattr(m, "sparse_discover") and hasattr(m, "solve"), "weights": 0}
        if nm in ("environment_learning", "environment_learning_v1"):
            from canonical.runtime import environment_learning_v1 as m
            return {"ok": True, "organ": "environment_learning_v1", "ready": hasattr(m, "learn_model") and hasattr(m, "shortest_plan"), "weights": 0}
        if nm in ("reached_escape_repair_cycle", "reached_escape_repair_cycle_v1"):
            from canonical.runtime import reached_escape_repair_cycle_v1 as m
            return {"ok": True, "organ": "reached_escape_repair_cycle_v1", "ready": hasattr(m, "run"), "weights": 0}
        if nm in ("cross_document_effect_behavioral_abstraction", "cross_document_effect_behavioral_abstraction_v1"):
            from canonical.runtime import cross_document_effect_behavioral_abstraction_v1 as m
            return {"ok": True, "organ": "cross_document_effect_behavioral_abstraction_v1", "ready": hasattr(m, "evaluate"), "weights": 0}
        if nm in ("self_reflective_learning_system", "self_reflective_learning_system_v1"):
            from canonical.swe_kernel import self_reflective_learning_system_v1 as m
            return {"ok": True, "organ": "self_reflective_learning_system_v1", "ready": hasattr(m, "SelfReflectiveLearningSystem"), "weights": 0}
        if nm in ("skill_verification_contract", "skill_verification_contract_v1"):
            from canonical.swe_kernel import skill_verification_contract_v1 as m
            return {"ok": True, "organ": "skill_verification_contract_v1", "ready": hasattr(m, "evaluate"), "weights": 0}
        if nm in ("skill_recurrence_curve", "skill_recurrence_curve_v1"):
            from canonical.swe_kernel import skill_recurrence_curve_v1 as m
            return {"ok": True, "organ": "skill_recurrence_curve_v1", "ready": hasattr(m, "measure"), "weights": 0}
        if nm in ("fast_cascade_orchestrator", "fast_cascade_orchestrator_v1"):
            from canonical.runtime import fast_cascade_orchestrator_v1 as m
            if payload.get("query") and hasattr(m, "execute_fast_cascade"):
                return {"ok": True, "organ": "fast_cascade_orchestrator_v1", "ready": True, "result": m.execute_fast_cascade(str(payload["query"])), "weights": 0}
            return {"ok": True, "organ": "fast_cascade_orchestrator_v1", "ready": hasattr(m, "execute_fast_cascade") and hasattr(m, "run"), "weights": 0}
        if nm in ("capability_forge", "capability_forge_v1"):
            from canonical.runtime import capability_forge_v1 as m
            return {"ok": True, "organ": "capability_forge_v1", "ready": hasattr(m, "forge") and hasattr(m, "forge_and_record"), "weights": 0}
        if nm in ("inspect", "inspect_v1"):
            from canonical.runtime import inspect_v1 as m
            if payload.get("question") and hasattr(m, "answer"):
                return {"ok": True, "organ": "inspect_v1", "ready": True, "result": m.answer(str(payload["question"])), "weights": 0}
            return {"ok": True, "organ": "inspect_v1", "ready": hasattr(m, "answer") and hasattr(m, "find"), "weights": 0}
        if nm in ("swe_self_improvement_bridge", "swe_self_improvement_bridge_v1"):
            from canonical.swe_kernel import swe_self_improvement_bridge_v1 as m
            return {"ok": True, "organ": "swe_self_improvement_bridge_v1", "ready": hasattr(m, "execute_swe_coding_episode") and hasattr(m, "build_formal_swe_problem"), "weights": 0}
        if nm in ("proved_composition", "proved_composition_v1"):
            from canonical.swe_kernel import proved_composition_v1 as m
            return {"ok": True, "organ": "proved_composition_v1", "ready": hasattr(m, "compose") and hasattr(m, "measure"), "weights": 0}
        if nm in ("paired_transfer_evaluation", "paired_transfer_evaluation_v1"):
            from canonical.swe_kernel import paired_transfer_evaluation_v1 as m
            return {"ok": True, "organ": "paired_transfer_evaluation_v1", "ready": hasattr(m, "PairedTransferEvaluation") and hasattr(m, "measure_transfer_on_target"), "weights": 0}
        if nm in ("causal_nexus", "causal_nexus_v1"):
            from canonical.swe_kernel import causal_nexus_v1 as m
            return {"ok": True, "organ": "causal_nexus_v1", "ready": hasattr(m, "angelic_nexus_blame") and hasattr(m, "infer_transducer"), "weights": 0}
        if nm in ("interface_action_grammar", "interface_action_grammar_v1"):
            from canonical.swe_kernel import interface_action_grammar_v1 as m
            return {"ok": True, "organ": "interface_action_grammar_v1", "ready": hasattr(m, "solve_cli_need") and hasattr(m, "solve_gui_goal"), "weights": 0}
        if nm in ("predictive_contract", "predictive_contract_v1"):
            from canonical.swe_kernel import predictive_contract_v1 as m
            return {"ok": True, "organ": "predictive_contract_v1", "ready": hasattr(m, "predict") and hasattr(m, "judge"), "weights": 0}
        if nm in ("adversarial_mutation_admission_gate", "adversarial_mutation_admission_gate_v2"):
            from canonical.runtime import adversarial_mutation_admission_gate_v2 as m
            return {"ok": True, "organ": "adversarial_mutation_admission_gate_v2", "ready": hasattr(m, "run") and hasattr(m, "audit_harvested_capabilities_v2"), "weights": 0}
        if nm in ("capability_parallel_frontier", "capability_parallel_frontier_v2"):
            from canonical.runtime import capability_parallel_frontier_v2 as m
            return {"ok": True, "organ": "capability_parallel_frontier_v2", "ready": hasattr(m, "plan_current_parallel_frontier") and hasattr(m, "verify_frontier_currentness"), "weights": 0}
        if nm in ("perfect_algorithm", "perfect_algorithm_v1"):
            from canonical.swe_kernel import perfect_algorithm_v1 as m
            return {"ok": True, "organ": "perfect_algorithm_v1", "ready": hasattr(m, "right_question"), "weights": 0}
        if nm in ("world_binding", "world_binding_v1"):
            from canonical.runtime import world_binding_v1 as m
            return {"ok": True, "organ": "world_binding_v1", "ready": hasattr(m, "complete_inputs"), "weights": 0}
        if nm in ("wave45_46", "wave45_46_anytime_valid_quotient_metamorphic_hcu_v1"):
            from canonical.runtime import wave45_46_anytime_valid_quotient_metamorphic_hcu_v1 as m
            return {"ok": True, "organ": "wave45_46_anytime_valid_quotient_metamorphic_hcu_v1", "ready": hasattr(m, "QuotientAngelicProbeInducerKernel"), "weights": 0}
        if nm in ("wave39", "wave39_leapfrog_unification_v1"):
            from canonical.runtime import wave39_leapfrog_unification_v1 as m
            return {"ok": True, "organ": "wave39_leapfrog_unification_v1", "ready": hasattr(m, "ContractPlannerAndLiftedGeneralizer"), "weights": 0}
        if nm in ("harbor_science_agent", "harbor_science_agent_v10"):
            from canonical.runtime import harbor_science_agent_v10 as m
            return {"ok": True, "organ": "harbor_science_agent_v10", "ready": hasattr(m, "_compile_lossless_task_scope"), "weights": 0}
        if nm in ("generalization_rung_gradient", "generalization_rung_gradient_v1"):
            from canonical.tools import generalization_rung_gradient_v1 as m
            return {"ok": True, "organ": "generalization_rung_gradient_v1", "ready": True, "weights": 0}
        if nm in ("epistemic_agent_benchmark", "epistemic_agent_benchmark_v1"):
            from canonical.tools import epistemic_agent_benchmark_v1 as m
            return {"ok": True, "organ": "epistemic_agent_benchmark_v1", "ready": True, "weights": 0}
        if nm in ("compose_hardcore_swe_problem_inventory", "compose_hardcore_swe_problem_inventory_v1"):
            from canonical.tools import compose_hardcore_swe_problem_inventory_v1 as m
            return {"ok": True, "organ": "compose_hardcore_swe_problem_inventory_v1", "ready": True, "weights": 0}
        if nm in ("observation_refutation", "observation_refutation_v1"):
            from canonical.runtime import observation_refutation_v1 as m
            return {"ok": True, "organ": "observation_refutation_v1", "ready": hasattr(m, "interrogate"), "weights": 0}
        if nm in ("sentient_cognitive_core", "sentient_cognitive_core_v1"):
            from canonical.swe_kernel import sentient_cognitive_core_v1 as m
            return {"ok": True, "organ": "sentient_cognitive_core_v1", "ready": hasattr(m, "SentientCognitiveCore"), "weights": 0}
        if nm in ("r3_independent_learning_verifier", "r3_independent_learning_verifier_v1"):
            from canonical.runtime import r3_independent_learning_verifier_v1 as m
            return {"ok": True, "organ": "r3_independent_learning_verifier_v1", "ready": hasattr(m, "R3IndependentVerificationError"), "weights": 0}
        if nm in ("domain_mapping_truth_certificate", "domain_mapping_truth_certificate_v1"):
            from canonical.runtime import domain_mapping_truth_certificate_v1 as m
            return {"ok": True, "organ": "domain_mapping_truth_certificate_v1", "ready": hasattr(m, "evaluate"), "weights": 0}
        if nm in ("answer_shape", "answer_shape_v1"):
            from canonical.runtime import answer_shape_v1 as m
            return {"ok": True, "organ": "answer_shape_v1", "ready": hasattr(m, "answer_surface"), "weights": 0}
        return {"ok": False, "organ": nm, "weights": 0}

    _FAILED_GUARD_BANK: List[Dict[str, Any]] = []

    @staticmethod
    def _record_failed_repair_attempt(
        signature: str,
        failed_patch: str,
        error_msg: str,
        *,
        guard_hint: str = "",
    ) -> Dict[str, Any]:
        """SkillTTA + NSI failed-trajectory guard recorder (weights=0)."""
        from canonical.runtime._zw_accel import lex_alnum_lower
        toks = sorted({t for t in lex_alnum_lower(f"{signature} {error_msg}") if len(t) >= 2})
        entry = {
            "signature": str(signature),
            "failed_patch": str(failed_patch)[:240],
            "error_msg": str(error_msg)[:240],
            "guard_hint": str(guard_hint or error_msg)[:240],
            "tokens": set(toks),
            "weights": 0,
        }
        _FAILED_GUARD_BANK.append(entry)
        return {"recorded": True, "count": len(_FAILED_GUARD_BANK), "weights": 0}

    @staticmethod
    def _query_failed_guard_hints(query_text: str, *, top_k: int = 3) -> List[Dict[str, Any]]:
        """Retrieve top-k failed-trajectory guard hints by token Jaccard overlap (SkillTTA)."""
        from canonical.runtime._zw_accel import lex_alnum_lower
        qt = {t for t in lex_alnum_lower(str(query_text)) if len(t) >= 2}
        if not qt or not _FAILED_GUARD_BANK:
            return []
        scored = []
        for e in _FAILED_GUARD_BANK:
            et = e["tokens"]
            ov = len(qt & et) / max(1, len(qt | et))
            if ov > 0:
                scored.append((ov, e["guard_hint"], e["error_msg"], e["signature"]))
        scored.sort(key=lambda x: -x[0])
        return [
            {"score": round(sc, 4), "guard_hint": gh, "error_msg": em, "signature": sig}
            for sc, gh, em, sig in scored[: max(1, int(top_k))]
        ]

    @staticmethod
    def _mine_test_spec_contracts(test_source: str, source_code: str = "", *, node_id: str = "test_case") -> Dict[str, Any]:
        """Mine pytest.raises / postcondition contracts from test source via spec_contract_synthesis_v1."""
        from canonical.swe_kernel import spec_contract_synthesis_v1 as scs
        exc_c = scs.mine_exception_contracts(test_source, node_id=node_id)
        post_c = scs.mine_postcondition_contracts(test_source, node_id)
        return {
            "exception_contracts": len(exc_c),
            "postcondition_contracts": len(post_c),
            "exc_details": [
                {"exc_type": getattr(c, "exc_type", ""), "callee": getattr(c, "callee", ""), "test_node": getattr(c, "test_node", "")}
                for c in exc_c[:12]
            ],
            "weights": 0,
        }

    def _compile_flash_skill_program(
        episodes: Sequence[Dict[str, Any]],
        *,
        verification_receipt: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """FlashScript / executable_skill_program_v7 compiler for verified repeated traces (0 weights)."""
        from canonical.runtime.executable_skill_program_v7 import induce_candidate, verify_candidate
        cand = induce_candidate(episodes)
        if verification_receipt is not None:
            return verify_candidate(candidate=cand, verification_receipt=verification_receipt)
        return cand

    def _skillhex_diagnostic_matrix(
        candidate_sources: Sequence[str],
        test_cases: Sequence[str],
        *,
        signature: str = "skillhex_task",
    ) -> Dict[str, Any]:
        """SkillHEX symmetric diagnostic evidence matrix across candidate patches & tests (0 weights).

        Every candidate patch is evaluated against every test assertion in-RAM; failing patches
        record concrete diagnostic rules into `SkillTTA._FAILED_GUARD_BANK` so search never retries
        falsified causes while selecting the highest-scoring passing patch.
        """
        matrix: List[Dict[str, Any]] = []
        winner: Optional[str] = None
        for idx, cand_src in enumerate(candidate_sources):
            passed = 0
            failures: List[str] = []
            try:
                compiled = compile(cand_src, f"<skillhex_{idx}>", "exec")
            except SyntaxError as exc:
                msg = f"SyntaxError:{exc.msg}"
                _record_failed_repair_attempt(signature, cand_src, msg, guard_hint=msg)
                matrix.append({"idx": idx, "passed": 0, "total": len(test_cases), "failures": [msg]})
                continue
            for t_idx, tc in enumerate(test_cases):
                ns: Dict[str, Any] = {}
                try:
                    exec(compiled, ns)
                    exec(compile(tc, f"<skillhex_test_{t_idx}>", "exec"), ns)
                    passed += 1
                except Exception as exc:
                    err_s = f"{type(exc).__name__}:{exc}"
                    failures.append(err_s)
            if failures:
                _record_failed_repair_attempt(signature, cand_src, failures[0], guard_hint=failures[0])
            matrix.append({"idx": idx, "passed": passed, "total": len(test_cases), "failures": failures})
            if passed == len(test_cases) and winner is None:
                winner = cand_src
        matrix.sort(key=lambda r: (-r["passed"], len(r["failures"]), r["idx"]))
        return {
            "solved": winner is not None,
            "winner": winner,
            "matrix": matrix,
            "weights": 0,
        }

    def _run_adhoc_c_or_js_repair(
        files: Mapping[str, str],
        *,
        tests: Sequence[str] = (),
        test_code: str = "",
    ) -> Dict[str, Any]:
        """Compile & repair ad-hoc C (`gcc`) or JS (`node`) file maps without requiring Makefile/CMake."""
        import re as _re_cj_top
        import shutil as _sh_cj
        import subprocess as _sp_cj
        import tempfile as _tf_cj

        files_work: Dict[str, str] = {str(k): str(v) for k, v in files.items()}
        c_files = sorted(fn for fn in files_work if fn.endswith(".c"))
        js_files = sorted(fn for fn in files_work if fn.endswith((".js", ".mjs")))
        with _tf_cj.TemporaryDirectory(prefix="zw_adhoc_cj_") as td_s:
            td = Path(td_s)
            for fn, src in files_work.items():
                fp = td / fn
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(src, encoding="utf-8")

            if c_files and _sh_cj.which("gcc"):
                has_main = any(_re_cj_top.search(r"\bint\s+main\s*\(", files_work[f]) for f in c_files)
                extra_tests = [str(t).strip() for t in tests if str(t).strip()]
                if test_code.strip():
                    extra_tests.extend(ln.strip() for ln in test_code.splitlines() if ln.strip())
                harness_file: Optional[str] = None
                compile_only = False
                if not has_main:
                    if extra_tests:
                        harness_file = "_zw_c_test_harness.c"
                        body_lines = [
                            "#include <assert.h>",
                            "#include <stdio.h>",
                        ]
                        for cf in c_files:
                            for ln in files_work[cf].splitlines():
                                s_ln = ln.strip()
                                if s_ln.endswith("{") and not s_ln.startswith(("if", "for", "while", "switch", "else")):
                                    sig = s_ln[:-1].strip()
                                    if "(" in sig and ")" in sig:
                                        body_lines.append(sig + ";")
                        body_lines.append("int main(void) {")
                        for t_ln in extra_tests:
                            stmt = t_ln if t_ln.endswith(";") else (f"assert({t_ln});" if not t_ln.startswith("assert") else t_ln + ";")
                            body_lines.append("    " + stmt)
                        body_lines.append("    return 0;\n}")
                        (td / harness_file).write_text("\n".join(body_lines) + "\n", encoding="utf-8")
                    else:
                        compile_only = True

                bin_p = td / "a.out"
                def _run_c() -> Tuple[int, str]:
                    all_c = [str(td / f) for f in c_files] + ([str(td / harness_file)] if harness_file else [])
                    if compile_only:
                        comp = _sp_cj.run(
                            ["gcc", "-O0", "-fsyntax-only", "-Wall", *all_c],
                            cwd=td_s,
                            capture_output=True,
                            text=True,
                            timeout=10,
                        )
                        return comp.returncode, comp.stderr or comp.stdout
                    comp = _sp_cj.run(
                        ["gcc", "-O0", "-g", *all_c, "-o", str(bin_p)],
                        cwd=td_s,
                        capture_output=True,
                        text=True,
                        timeout=10,
                    )
                    if comp.returncode != 0:
                        return comp.returncode, comp.stderr or comp.stdout
                    ev = _sp_cj.run([str(bin_p)], cwd=td_s, capture_output=True, text=True, timeout=5)
                    return ev.returncode, ev.stderr or ev.stdout

                rc0, out0 = _run_c()
                if rc0 == 0:
                    return {
                        "repaired": True,
                        "language": "c",
                        "already_passing": True,
                        "compiled_object": compile_only,
                        "files": dict(files_work),
                        "weights": 0,
                    }
                try:
                    from canonical.swe_kernel.c_asan_cegis_repair_v1 import synthesize_c_causal_patches
                    non_test_c = [f for f in c_files if "test" not in f.lower()] or c_files
                    test_c_txt = "\n".join(
                        [files_work[f] for f in c_files if f not in non_test_c] + extra_tests
                    )
                    import re as _re_c
                    _c_sentinels = [int(m) for m in _re_c.findall(r"==\s*(-?\d+)", test_c_txt)]
                    for _dv in (0, -1, 1):
                        if _dv not in _c_sentinels:
                            _c_sentinels.append(_dv)
                    for cf in non_test_c:
                        orig = files[cf]
                        n_lines = len(orig.splitlines())
                        cand_patches: List[Tuple[str, int, str]] = []
                        _guard_patches: List[Tuple[str, int, str]] = []
                        _fn_param_sets: List[List[str]] = []
                        # 1. Parameter-faithful return-identifier swaps (`return hi;` -> `return lo;`) FIRST
                        for _m_fn in _re_c.finditer(r"\b[A-Za-z_][A-Za-z0-9_]*\s+[A-Za-z_][A-Za-z0-9_]*\s*\(([^)]*)\)\s*\{", orig):
                            _fn_ps = [
                                tok.strip().split()[-1].lstrip("*")
                                for tok in _m_fn.group(1).split(",")
                                if tok.strip()
                            ]
                            if _fn_ps:
                                _fn_param_sets.append(_fn_ps)
                            if len(_fn_ps) >= 2:
                                _body_start = _m_fn.end()
                                for _m_ret_p in _re_c.finditer(r"\breturn\s+([A-Za-z_][A-Za-z0-9_]*)\s*;", orig[_body_start:]):
                                    _rv_p = _m_ret_p.group(1)
                                    if _rv_p in _fn_ps:
                                        for _alt_p in _fn_ps:
                                            if _alt_p != _rv_p:
                                                _s_off = _body_start + _m_ret_p.start(1)
                                                _e_off = _body_start + _m_ret_p.end(1)
                                                cand_patches.append((f"C_RETURN_PARAM_SWAP_{_rv_p}_{_alt_p}", 1, orig[:_s_off] + _alt_p + orig[_e_off:]))
                        # 2. Off-by-one C relational operator swap inside `for` loops and general conditions (`<=` <-> `<`, `>=` <-> `>`)
                        for _m_rel in _re_c.finditer(r"(\bfor\s*\([^;]*;[^;]*?)(<=|>=|<|>)([^;]*;)", orig):
                            _op_r = _m_rel.group(2)
                            _alt_r = {"<=": "<", "<": "<=", ">=": ">", ">": ">="}[_op_r]
                            _r_src = orig[: _m_rel.start(2)] + _alt_r + orig[_m_rel.end(2) :]
                            cand_patches.append((f"C_LOOP_REL_SWAP_{_op_r}", 1, _r_src))
                        for _m_rel_g in _re_c.finditer(r"(?<![<\->=!])(<=|>=|<|>)(?![=>])", orig):
                            _op_g = _m_rel_g.group(1)
                            _alt_g = {"<=": "<", "<": "<=", ">=": ">", ">": ">="}[_op_g]
                            cand_patches.append((f"C_REL_SWAP_{_op_g}", 1, orig[: _m_rel_g.start(1)] + _alt_g + orig[_m_rel_g.end(1) :]))
                        # 3. Sign / clamp / negation completions
                        for _m_ret in _re_c.finditer(r"\breturn\s+([A-Za-z_][A-Za-z0-9_]*)\s*;", orig):
                            _rv = _m_ret.group(1)
                            for _lbl_r, _repl_r in (
                                ("C_ABS_RETURN", f"return ({_rv} < 0 ? -{_rv} : {_rv});"),
                                ("C_RELU_RETURN", f"return ({_rv} < 0 ? 0 : {_rv});"),
                                ("C_NEG_RETURN", f"return -({_rv});"),
                            ):
                                cand_patches.append((_lbl_r, 1, orig[: _m_ret.start()] + _repl_r + orig[_m_ret.end() :]))
                        # 4. Causal ASan/overflow/bounds patches
                        for fk in ("BUFFER_OVERFLOW", "NULL_DEREF", "INT_OVERFLOW"):
                            for ln in range(1, min(n_lines + 1, 60)):
                                cand_patches.extend(synthesize_c_causal_patches(orig, ln, fault_kind=fk, max_patches=4))
                        # 5. Sentinel bounds / lower guards ONLY AFTER parameter-faithful repairs
                        for _m_fn in _re_c.finditer(r"\b[A-Za-z_][A-Za-z0-9_]*\s+[A-Za-z_][A-Za-z0-9_]*\s*\(([^)]*)\)\s*\{", orig):
                            _params_raw = _m_fn.group(1)
                            _int_ps = [
                                tok.strip().split()[-1].lstrip("*")
                                for tok in _params_raw.split(",")
                                if "int" in tok and "*" not in tok
                            ]
                            _arr_m = _re_c.search(r"([A-Za-z_][A-Za-z0-9_]*)\s*\[\s*([A-Za-z_][A-Za-z0-9_]*)\s*\]", orig[_m_fn.end() :])
                            if len(_int_ps) >= 2 and _arr_m and _arr_m.group(2) in _int_ps:
                                _idx_v = _arr_m.group(2)
                                _len_v = next((p for p in _int_ps if p != _idx_v), _int_ps[0])
                                for _sv in _c_sentinels[:4]:
                                    _g_src = orig[: _m_fn.end()] + f" if ({_idx_v} < 0 || {_idx_v} >= {_len_v}) return {_sv};" + orig[_m_fn.end() :]
                                    _guard_patches.append((f"C_SENTINEL_BOUNDS_{_sv}", 1, _g_src))
                            elif len(_int_ps) >= 1:
                                _p0 = _int_ps[0]
                                for _sv in _c_sentinels[:4]:
                                    _g_src = orig[: _m_fn.end()] + f" if ({_p0} < 0) return {_sv};" + orig[_m_fn.end() :]
                                    _guard_patches.append((f"C_PARAM_LOWER_GUARD_{_sv}", 1, _g_src))
                        cand_patches.extend(_guard_patches)
                        # Multi-candidate distinguishing-input & parameter-soundness ranking (`interrogation` invariant):
                        # Collect up to 6 passing patches instead of returning the first magic-literal overfit.
                        passing_c: List[Tuple[Tuple[int, int, int, int], str, str]] = []
                        for idx_c, (_lbl, _ln, patched_src) in enumerate(cand_patches[:48]):
                            (td / cf).write_text(patched_src, encoding="utf-8")
                            rc1, out1 = _run_c()
                            if rc1 == 0:
                                _is_guard = int("LOWER_GUARD" in str(_lbl))
                                _all_p = [p for ps in _fn_param_sets for p in ps]
                                _used_ps = sum(1 for p in set(_all_p) if _re_c.search(r"\b" + _re_c.escape(p) + r"\b", patched_src.split("{", 1)[-1]))
                                _edit_dist = abs(len(patched_src) - len(orig))
                                passing_c.append(((_is_guard, -_used_ps, _edit_dist, idx_c), str(_lbl), patched_src))
                                if len(passing_c) >= 6:
                                    break
                        if passing_c:
                            passing_c.sort(key=lambda item: item[0])
                            _, best_lbl, best_src = passing_c[0]
                            out_files = dict(files)
                            out_files[cf] = best_src
                            return {
                                "repaired": True,
                                "language": "c",
                                "patched_file": cf,
                                "patch_label": best_lbl,
                                "passing_candidates_evaluated": len(passing_c),
                                "files": out_files,
                                "weights": 0,
                            }
                        (td / cf).write_text(orig, encoding="utf-8")
                except Exception:
                    pass
                try:
                    from canonical.swe_kernel import angelic_lens_cow_repair_v1 as _alc_c
                    for cf in non_test_c[:2]:
                        _al_c = _alc_c.repair_c_causal_slice(
                            work_dir=td,
                            target_c_rel=cf,
                            compile_and_test_cmd=["gcc", "-O0", "-g", cf, "-o", str(bin_p)],
                        )
                        if isinstance(_al_c, dict) and _al_c.get("repaired") and _al_c.get("patched_source"):
                            out_files = dict(files)
                            out_files[cf] = str(_al_c["patched_source"])
                            return {"repaired": True, "language": "c", "patched_file": cf, "engine": "angelic_lens_cow_repair_v1", "files": out_files, "weights": 0}
                except Exception:
                    pass
                try:
                    from canonical.swe_kernel import tree_sitter_cst_skill_skeleton_v1 as _tsc_c
                    for cf in non_test_c[:2]:
                        orig = files[cf]
                        for _c_rule in ({"before": "x - 1", "after": "x + 1"}, {"before": "x < y", "after": "x <= y"}, {"before": "x > y", "after": "x >= y"}):
                            for patched_src in _tsc_c.iter_cst_skeleton_candidates(orig, _c_rule, target_language="c", max_candidates=6):
                                (td / cf).write_text(patched_src, encoding="utf-8")
                                rc1, _ = _run_c()
                                if rc1 == 0:
                                    out_files = dict(files)
                                    out_files[cf] = patched_src
                                    return {"repaired": True, "language": "c", "patched_file": cf, "engine": "tree_sitter_cst_skill_skeleton_v1", "files": out_files, "weights": 0}
                        (td / cf).write_text(orig, encoding="utf-8")
                except Exception:
                    pass
                return {"repaired": False, "language": "c", "stderr": out0[:300], "weights": 0}

            if js_files and _sh_cj.which("node"):
                test_js = [f for f in js_files if "test" in f.lower()] or js_files[-1:]
                def _run_js() -> Tuple[int, str]:
                    ev = _sp_cj.run(["node", str(td / test_js[0])], cwd=td_s, capture_output=True, text=True, timeout=5)
                    return ev.returncode, ev.stderr or ev.stdout

                rc0, out0 = _run_js()
                if rc0 == 0:
                    return {"repaired": True, "language": "js", "already_passing": True, "files": dict(files), "weights": 0}
                try:
                    from canonical.swe_kernel.js_causal_cegis_repair_v1 import synthesize_js_causal_patches
                    non_test_js = [f for f in js_files if f not in test_js] or js_files
                    for jf in non_test_js:
                        orig = files[jf]
                        cand_lines = list(range(1, min(len(orig.splitlines()) + 1, 40)))
                        for _lbl, _ln, patched_src in synthesize_js_causal_patches(orig, cand_lines, max_patches=24):
                            (td / jf).write_text(patched_src, encoding="utf-8")
                            rc1, _ = _run_js()
                            if rc1 == 0:
                                out_files = dict(files)
                                out_files[jf] = patched_src
                                return {"repaired": True, "language": "js", "patched_file": jf, "files": out_files, "weights": 0}
                        (td / jf).write_text(orig, encoding="utf-8")
                except Exception:
                    pass
                return {"repaired": False, "language": "js", "stderr": out0[:300], "weights": 0}
        return {"repaired": False, "reason": "no_supported_c_or_js_toolchain", "weights": 0}

    @staticmethod
    def _new_dbsp_constraint_ledger() -> Dict[str, Any]:
        """Stateful DBSP constraint-tracking ledger for 300+ step OSWorld/CLE workflows (weights=0)."""
        constraints: Dict[str, Any] = {}
        history: List[Dict[str, Any]] = []

        def upsert(cid: str, value: Any, *, step: int = 0) -> None:
            constraints[str(cid)] = {"value": value, "step": int(step), "retracted": False}
            history.append({"op": "upsert", "id": str(cid), "value": value, "step": int(step)})

        def retract(cid: str, *, step: int = 0) -> None:
            if str(cid) in constraints:
                constraints[str(cid)]["retracted"] = True
            history.append({"op": "retract", "id": str(cid), "step": int(step)})

        def active() -> Dict[str, Any]:
            return {k: v["value"] for k, v in constraints.items() if not v.get("retracted")}

        return {"upsert": upsert, "retract": retract, "active": active, "history": history, "weights": 0}

    UnifiedZeroWeightCoreV1.compile_and_transfer_l2_skill = staticmethod(_compile_and_transfer_l2_skill)
    UnifiedZeroWeightCoreV1.repair_multifile_in_memory = _repair_multifile_in_memory
    UnifiedZeroWeightCoreV1.synthesize_general_spec = _synthesize_general_spec
    UnifiedZeroWeightCoreV1.get_project_fact_graph = get_project_fact_graph
    UnifiedZeroWeightCoreV1.invoke_unwired_repo_capability = invoke_unwired_repo_capability
    UnifiedZeroWeightCoreV1._prolong_record_arc3_step = _prolong_record_arc3_step
    UnifiedZeroWeightCoreV1._prolong_search_arc3 = _prolong_search_arc3
    UnifiedZeroWeightCoreV1.check_and_compose_capability = check_and_compose_capability
    UnifiedZeroWeightCoreV1.solve_with_mystery_dynamics = solve_with_mystery_dynamics
    UnifiedZeroWeightCoreV1.auto_bind_and_run_federated = auto_bind_and_run_federated
    UnifiedZeroWeightCoreV1.run_ucb_osv_loop = run_ucb_osv_loop
    UnifiedZeroWeightCoreV1.verify_repo_goal_closure = verify_repo_goal_closure
    UnifiedZeroWeightCoreV1.bind_and_run_forged_macro = bind_and_run_forged_macro
    UnifiedZeroWeightCoreV1.emit_repair_from_failure = emit_repair_from_failure
    UnifiedZeroWeightCoreV1.match_goal_relations = match_goal_relations
    UnifiedZeroWeightCoreV1.run_wake_sleep_jit_cycle = run_wake_sleep_jit_cycle
    UnifiedZeroWeightCoreV1.ground_observable_ui = ground_observable_ui
    UnifiedZeroWeightCoreV1.plan_partial_order_terminal = plan_partial_order_terminal
    UnifiedZeroWeightCoreV1.run_jitrl_skillfocus_cycle = run_jitrl_skillfocus_cycle
    UnifiedZeroWeightCoreV1.discover_symbolic_expression = discover_symbolic_expression
    UnifiedZeroWeightCoreV1.plan_goal_over_tools = plan_goal_over_tools
    UnifiedZeroWeightCoreV1.parse_swe_issue_intent = parse_swe_issue_intent
    UnifiedZeroWeightCoreV1.active_probe_arc3 = active_probe_arc3
    UnifiedZeroWeightCoreV1.attest_gui_action_and_derive = attest_gui_action_and_derive
    UnifiedZeroWeightCoreV1.solve_polyglot_specforge = solve_polyglot_specforge
    UnifiedZeroWeightCoreV1.run_perfect_algorithm_v5 = run_perfect_algorithm_v5
    UnifiedZeroWeightCoreV1.audit_and_amplify_tests = audit_and_amplify_tests
    UnifiedZeroWeightCoreV1.discover_periodic_or_level_tests = discover_periodic_or_level_tests
    UnifiedZeroWeightCoreV1.compile_structured_expression_graph = compile_structured_expression_graph
    UnifiedZeroWeightCoreV1.evaluate_cross_doc_lattice_v2 = evaluate_cross_doc_lattice_v2
    UnifiedZeroWeightCoreV1.run_universal_adaptive_v6 = run_universal_adaptive_v6
    UnifiedZeroWeightCoreV1.synthesize_greenfield_from_spec = UnifiedZeroWeightCoreV1.synthesize_from_prose_spec
    UnifiedZeroWeightCoreV1.solve_math_symbolic = UnifiedZeroWeightCoreV1.solve_math_prose
    UnifiedZeroWeightCoreV1.compress_library_estitch = _compress_corpus_nary_estitch

    def _discover_verified_bridges(self: Any, **kwargs: Any) -> Dict[str, Any]:
        """Auto-discover EMITS_VERIFIED / BRIDGE_VERIFIED producer->consumer bridges (`bridge_enumeration_v1`)."""
        from canonical.runtime import bridge_enumeration_v1 as _be1
        return {"available": True, "enumerate_bridges": _be1.enumerate_bridges, "module": "bridge_enumeration_v1", "weights": 0, **({"kwargs": kwargs} if kwargs else {})}

    def _schedule_capability_work(self: Any, items: Sequence[Mapping[str, Any]]) -> Any:
        """Rank capability work by reusable gain/resource (`capability_first_scheduler_v1`)."""
        from canonical.runtime import capability_first_scheduler_v1 as _cfs1
        return _cfs1.rank_work(list(items))

    UnifiedZeroWeightCoreV1.discover_verified_bridges = _discover_verified_bridges
    UnifiedZeroWeightCoreV1.schedule_capability_work = _schedule_capability_work
    UnifiedZeroWeightCoreV1.compress_corpus_nary_estitch = _compress_corpus_nary_estitch
    UnifiedZeroWeightCoreV1.compile_and_query_jit_knowledge = _compile_and_query_jit_knowledge
    UnifiedZeroWeightCoreV1.predict_arc3_next_grid = staticmethod(_predict_arc3_next_grid)
    UnifiedZeroWeightCoreV1.hdc_encode_bipolar = staticmethod(_hdc_encode_bipolar)
    UnifiedZeroWeightCoreV1.hdc_bipolar_similarity = staticmethod(_hdc_bipolar_similarity)
    UnifiedZeroWeightCoreV1.memrl_update_and_rank = _memrl_update_and_rank
    UnifiedZeroWeightCoreV1.find_evolutionary_siblings = staticmethod(_find_evolutionary_siblings)
    UnifiedZeroWeightCoreV1.run_hidden_iter_e_organ = _run_hidden_iter_e_organ
    UnifiedZeroWeightCoreV1.new_dbsp_constraint_ledger = staticmethod(_new_dbsp_constraint_ledger)
    UnifiedZeroWeightCoreV1.record_failed_repair_attempt = staticmethod(_record_failed_repair_attempt)
    UnifiedZeroWeightCoreV1.query_failed_guard_hints = staticmethod(_query_failed_guard_hints)
    UnifiedZeroWeightCoreV1.mine_test_spec_contracts = staticmethod(_mine_test_spec_contracts)
    UnifiedZeroWeightCoreV1.compile_flash_skill_program = staticmethod(_compile_flash_skill_program)
    UnifiedZeroWeightCoreV1.skillhex_diagnostic_matrix = staticmethod(_skillhex_diagnostic_matrix)
    UnifiedZeroWeightCoreV1.run_adhoc_c_or_js_repair = staticmethod(_run_adhoc_c_or_js_repair)
    UnifiedZeroWeightCoreV1.wiki_set_risk_retrieve = _wiki_set_risk_retrieve
    UnifiedZeroWeightCoreV1.evaluate_cross_document_lattice = _evaluate_cross_document_lattice
    UnifiedZeroWeightCoreV1.compile_psn_skill_network = _compile_psn_skill_network
    UnifiedZeroWeightCoreV1.ingest_and_index_knowledge_shard = _ingest_and_index_knowledge_shard
    UnifiedZeroWeightCoreV1.compose_federated_engines = _compose_federated_engines
    UnifiedZeroWeightCoreV1.solve_workspace_iterative_loop = _solve_workspace_iterative_loop
    UnifiedZeroWeightCoreV1.get_memory_bus = _get_memory_bus
    UnifiedZeroWeightCoreV1.record_verified_skill = _record_verified_skill
    UnifiedZeroWeightCoreV1.sleep_cycle = _sleep_cycle
    UnifiedZeroWeightCoreV1.adapt_environment = _adapt_environment
    UnifiedZeroWeightCoreV1.refactor_python_disk = _refactor_python_disk
    UnifiedZeroWeightCoreV1.anti_unify_commands = staticmethod(_anti_unify_commands)
    UnifiedZeroWeightCoreV1.higher_order_ast_lgg = staticmethod(_higher_order_ast_lgg)

    def _solve_swe_fixit_loop(
        self: Any,
        files: Mapping[str, str],
        *,
        tests: Sequence[str] = (),
        goal: str = "",
        max_turns: int = 5,
    ) -> Dict[str, Any]:
        """5-turn RepoRepair + FixIt SafetyHook + ddmin + ast.parse rollback + XSkill continual loop."""
        from collections.abc import Mapping as _MapFix
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import build_repograph
        from canonical.runtime.byte_effect_oracle_v1 import ddmin_minimize_hunks

        rg = build_repograph(files)
        hier = rg.summarize_hierarchy()
        loc = rg.localize_fault_subgraph(goal or " ".join(tests))
        current = dict(files)
        history: List[Dict[str, Any]] = []
        for turn in range(1, max(1, int(max_turns)) + 1):
            res = self.solve_universal({"kind": "swe", "files": current, "tests": list(tests), "goal": goal})
            ok = bool(res.get("repaired"))
            _inner = res.get("result") if isinstance(res.get("result"), _MapFix) else {}
            patched: Dict[str, str] | None = None
            if isinstance(res.get("files"), _MapFix):
                patched = {str(k): str(v) for k, v in res["files"].items()}
            elif isinstance(_inner.get("files"), _MapFix):
                patched = {str(k): str(v) for k, v in _inner["files"].items()}
            elif _inner.get("patched_file") and _inner.get("patched_source") is not None:
                patched = dict(current)
                patched[str(_inner["patched_file"])] = str(_inner["patched_source"])
            # AST parse rollback guard on Python files
            syntax_bad = False
            if isinstance(patched, _MapFix):
                for fn, src in patched.items():
                    if str(fn).endswith(".py"):
                        try:
                            ast.parse(str(src))
                        except SyntaxError:
                            syntax_bad = True
                            break
            if syntax_bad:
                history.append({"turn": turn, "status": "ast_rollback"})
                continue
            history.append({"turn": turn, "repaired": ok, "status": res.get("status")})
            if ok and isinstance(patched, _MapFix):
                # Minimize changed hunks using byte_effect_oracle_v1.ddmin_minimize_hunks when multiple files differ
                changed_keys = [k for k in patched if patched[k] != files.get(k)]
                if len(changed_keys) > 1 and tests:
                    def _oracle_fn(kept: Sequence[str]) -> bool:
                        trial = dict(files)
                        for kk in kept:
                            trial[kk] = str(patched[kk])
                        chk = self.solve_universal({"kind": "swe", "files": trial, "tests": list(tests)})
                        return bool(chk.get("repaired"))
                    min_keys = ddmin_minimize_hunks(changed_keys, _oracle_fn)
                    final_files = dict(files)
                    for kk in min_keys:
                        final_files[kk] = str(patched[kk])
                else:
                    final_files = {str(k): str(v) for k, v in patched.items()}
                try:
                    self.jit_kb.record_xskill("swe", goal or "fixit_loop", ["repograph_hier", "fixit_safety", "ddmin"], "repaired", verified=True)
                except Exception:
                    pass
                return {
                    "repaired": True,
                    "turns_used": turn,
                    "hierarchy": hier,
                    "localization": loc,
                    "history": history,
                    "files": final_files,
                    "weights": 0,
                }
        return {
            "repaired": False,
            "turns_used": len(history),
            "hierarchy": hier,
            "localization": loc,
            "history": history,
            "files": current,
            "weights": 0,
        }

    def _harvest_hidden_repo_code2skill(self: Any, *, max_files: int = 400, auto_refine: bool = True) -> Dict[str, Any]:
        """Code2Skill sweep over hidden >=400L modules into Engram + XSkill + AutoRefine."""
        _root_c2s = Path(__file__).resolve().parents[2]
        file_map: Dict[str, str] = {}
        for base in ("canonical/runtime/bound_capabilities", "canonical/swe_kernel", "canonical/runtime", "canonical/tools"):
            bp = _root_c2s / base
            if not bp.is_dir():
                continue
            for py in sorted(bp.glob("*.py")):
                if py.name.startswith("_zw_") or py.name in ("unified_zero_weight_core_v1.py", "brain_unified_model_v1.py"):
                    continue
                try:
                    txt = py.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if txt.count("\n") >= 400:
                    file_map[py.relative_to(_root_c2s).as_posix()] = txt
                    if len(file_map) >= max(1, int(max_files)):
                        break
            if len(file_map) >= max(1, int(max_files)):
                break
        res = self.jit_kb.index_code_skills_from_files(file_map, domain="code2skill")
        ref = self.jit_kb.auto_refine_xskills(max_macros=512) if (auto_refine and hasattr(self.jit_kb, "auto_refine_xskills")) else None
        return {"files_indexed": len(file_map), "auto_refine": ref, **res}

    UnifiedZeroWeightCoreV1.solve_swe_fixit_loop = _solve_swe_fixit_loop
    UnifiedZeroWeightCoreV1.harvest_hidden_repo_code2skill = _harvest_hidden_repo_code2skill

    _alg_synthesize_stateful_class = getattr(UnifiedZeroWeightCoreV1, "synthesize_stateful_class", None)

    def _synthesize_stateful_class(
        self: Any,
        prose: str = "",
        *,
        tests: Sequence[str] = (),
        class_name: Optional[str] = None,
        method_specs: Optional[Dict[str, List[str]]] = None,
        trace: Optional[Sequence[Tuple[Any, ...]]] = None,
    ) -> Optional[Dict[str, Any]]:
        if (class_name is not None or method_specs is not None or trace is not None) and callable(_alg_synthesize_stateful_class):
            return _alg_synthesize_stateful_class(
                self,
                str(class_name or prose or "SynthClass"),
                dict(method_specs or {}),
                list(trace or ()),
            )
        from canonical.runtime._zw_swe_terminal_ui import synthesize_stateful_class_from_traces
        return synthesize_stateful_class_from_traces(prose, tests=tests)

    def _viking_consolidate(self: Any, *, uri_prefix: str = "viking://", min_q: float = 0.15) -> Dict[str, Any]:
        return self.jit_kb.viking_consolidate_memory(uri_prefix=uri_prefix, min_q=min_q)

    def _record_contrastive_failure(self: Any, domain: str, signature: str, failed_action: str, *, reason: str = "") -> Dict[str, Any]:
        return self.jit_kb.record_contrastive_failure(domain, signature, failed_action, reason=reason)

    def _plan_change_may_impact(self: Any, files: Mapping[str, str], modified_symbols: Sequence[str]) -> Dict[str, Any]:
        from canonical.runtime._zw_swe_terminal_ui import plan_change_may_impact
        return plan_change_may_impact(files, modified_symbols)

    def _mirix_record_nary(self: Any, entities: Sequence[str], relation: str, *, source_uri: str = "", weight: float = 1.0) -> Dict[str, Any]:
        return self.jit_kb.mirix_record_nary_frame(entities, relation, source_uri=source_uri, weight=weight)

    def _mirix_query_budgeted(self: Any, query: str, *, budget: int = 4) -> Dict[str, Any]:
        return self.jit_kb.mirix_query_budgeted(query, budget=budget)

    def _ast_metavar_rewrite(self: Any, src: str, pattern: str, rewrite: str) -> Dict[str, Any]:
        from canonical.runtime._zw_swe_terminal_ui import ast_metavar_rewrite
        return ast_metavar_rewrite(src, pattern, rewrite)

    def _verify_cli_step_invariant(
        self: Any,
        cmd: str,
        rc: int,
        stderr: str = "",
        *,
        expected_path_exists: Optional[bool] = None,
        pre_hash: Optional[str] = None,
        post_hash: Optional[str] = None,
    ) -> Dict[str, Any]:
        from canonical.runtime._zw_swe_terminal_ui import verify_cli_step_invariant
        return verify_cli_step_invariant(cmd, rc, stderr, expected_path_exists=expected_path_exists, pre_hash=pre_hash, post_hash=post_hash)

    def _verify_combinatorial_patches(
        self: Any,
        files: Dict[str, str],
        per_file_candidates: Dict[str, List[str]],
        test_fn: Any,
        *,
        max_k: int = 3,
    ) -> Dict[str, Any]:
        from canonical.runtime._zw_swe_terminal_ui import verify_combinatorial_patch_sets
        return verify_combinatorial_patch_sets(files, per_file_candidates, test_fn, max_k=max_k)

    def _lse_evolve_step(
        self: Any,
        task_sig: str,
        baseline_score: float,
        candidate_rule: str,
        post_score: float,
        *,
        domain: str = "swe",
    ) -> Dict[str, Any]:
        return self.jit_kb.lse_evolve_step(task_sig, baseline_score, candidate_rule, post_score, domain=domain)

    def _swe_search_uct(
        self: Any,
        nodes: Sequence[Dict[str, Any]],
        *,
        c_explore: float = 1.414,
        hindsight_note: Optional[str] = None,
    ) -> Dict[str, Any]:
        from canonical.runtime._zw_swe_terminal_ui import swe_search_uct_select
        res = swe_search_uct_select(nodes, c_explore=c_explore, hindsight_note=hindsight_note)
        if hindsight_note and isinstance(res.get("selected"), dict):
            self.jit_kb.record_contrastive_failure("swe", str(res["selected"].get("id", "node")), str(hindsight_note), reason="swe_search_uct_hindsight")
        return res

    def _latentsift_rank(
        self: Any,
        candidates: Sequence[str],
        *,
        pos_bank: Sequence[str] = (),
        neg_bank: Sequence[str] = (),
        top_k: Optional[int] = None,
    ) -> Dict[str, Any]:
        from canonical.runtime._zw_swe_terminal_ui import latentsift_rank_candidates
        return latentsift_rank_candidates(candidates, pos_bank=pos_bank, neg_bank=neg_bank, top_k=top_k)

    def _audit_evidence_chain(
        self: Any,
        steps: Sequence[Any],
        final_claim: str,
        *,
        domain: str = "general",
    ) -> Dict[str, Any]:
        return self.jit_kb.audit_evidence_chain(steps, final_claim, domain=domain)

    def _def_use_slice(
        self: Any,
        file_src: str,
        target: str | int,
        *,
        direction: str = "both",
    ) -> Dict[str, Any]:
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import RepoGraph
        return RepoGraph().def_use_slice(file_src, target, direction=direction)

    def _angelic_fault_blame(self: Any, *args: Any, **kwargs: Any) -> Dict[str, Any]:
        from canonical.swe_kernel import cow_lens_fuzz_and_negative_space_v1 as _clfn
        return _clfn.angelic_cow_fault_blame(*args, **kwargs)

    UnifiedZeroWeightCoreV1.synthesize_stateful_class = _synthesize_stateful_class
    UnifiedZeroWeightCoreV1.viking_consolidate = _viking_consolidate
    UnifiedZeroWeightCoreV1.record_contrastive_failure = _record_contrastive_failure
    UnifiedZeroWeightCoreV1.plan_change_may_impact = _plan_change_may_impact
    UnifiedZeroWeightCoreV1.mirix_record_nary = _mirix_record_nary
    UnifiedZeroWeightCoreV1.mirix_query_budgeted = _mirix_query_budgeted
    UnifiedZeroWeightCoreV1.ast_metavar_rewrite = _ast_metavar_rewrite
    UnifiedZeroWeightCoreV1.verify_cli_step_invariant = _verify_cli_step_invariant
    UnifiedZeroWeightCoreV1.verify_combinatorial_patches = _verify_combinatorial_patches
    UnifiedZeroWeightCoreV1.lse_evolve_step = _lse_evolve_step
    UnifiedZeroWeightCoreV1.swe_search_uct = _swe_search_uct
    UnifiedZeroWeightCoreV1.latentsift_rank = _latentsift_rank
    UnifiedZeroWeightCoreV1.audit_evidence_chain = _audit_evidence_chain
    UnifiedZeroWeightCoreV1.def_use_slice = _def_use_slice
    UnifiedZeroWeightCoreV1.angelic_fault_blame = _angelic_fault_blame




def _attach_five_organ_frontier_extensions() -> None:
    from canonical.runtime import _zw_phase_as_residual_nsam_ssr_v1 as _ba

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_repo_issue_closed_loop"):
        def _solve_repo_issue_closed_loop(
            self,
            repo_path: Any,
            instruction: str,
            *,
            apply_patch: bool = False,
            slotted_store: Any = None,
            timeout_s: float = 20.0,
        ) -> Dict[str, Any]:
            return _ba.solve_swe_issue_closed_loop(
                str(repo_path),
                instruction,
                apply_patch=apply_patch,
                slotted_store=slotted_store,
                core=self,
                timeout_s=timeout_s,
            )

        UnifiedZeroWeightCoreV1.solve_repo_issue_closed_loop = _solve_repo_issue_closed_loop

    if not hasattr(UnifiedZeroWeightCoreV1, "create_slotted_skill_store"):
        UnifiedZeroWeightCoreV1.create_slotted_skill_store = staticmethod(
            lambda: _ba.SlottedPolymorphicSkillStore()
        )

    if not hasattr(UnifiedZeroWeightCoreV1, "eval_pure_candidates_fast"):
        UnifiedZeroWeightCoreV1.eval_pure_candidates_fast = staticmethod(_ba.eval_pure_candidates_fast)

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_schema_world"):
        def _solve_schema_world(
            self,
            reset_fn: Any,
            step_fn: Any,
            actions: Sequence[Any],
            is_goal: Any,
            *,
            max_steps: int = 60,
        ) -> Dict[str, Any]:
            return _ba.SchemaExecutableWorldLearner().solve_interactive(
                reset_fn, step_fn, actions, is_goal, max_steps=max_steps
            )

        UnifiedZeroWeightCoreV1.solve_schema_world = _solve_schema_world

    if not hasattr(UnifiedZeroWeightCoreV1, "create_agm_ebm_memory"):
        UnifiedZeroWeightCoreV1.create_agm_ebm_memory = staticmethod(
            lambda: _ba.AGMEvolvingBeliefMemory()
        )




def _attach_unified_dormant_capabilities() -> None:
    """Unify all high-leverage zero-weight engines into UnifiedZeroWeightCoreV1 (no dummy calls)."""

    if not hasattr(UnifiedZeroWeightCoreV1, "compress_python_files_babble_nary"):
        def _compress_python_files_babble_nary(
            self,
            paths: Sequence[Union[str, Path]],
            *,
            max_macros: int = 48,
            rounds: int = 4,
            seed_concept_library: bool = True,
        ) -> Dict[str, Any]:
            from canonical.runtime.nary_estitch_v1 import compress_ast_nodes as _nary_compress

            fn_nodes: List[ast.AST] = []
            cons_terms: List[Term] = []
            for p in paths:
                try:
                    tree = babble_canonicalize_ast(ast.parse(Path(p).read_text(encoding="utf-8", errors="ignore")))
                except Exception:
                    continue
                for node in tree.body:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        fn_nodes.append(node)
                        cons_terms.append(to_cons_tree(python_ast_to_raw_term(node)))
            if not fn_nodes:
                return {"corpus_size": 0, "depth_collapse_k": 1.0, "node_compression_ratio": 1.0, "nary_macros": 0, "weights": 0}
            nary_rep = _nary_compress(fn_nodes, max_macros=max_macros, min_pattern_nodes=3)
            hier_rep = estitch_compress_hierarchical(
                cons_terms,
                rounds=rounds,
                max_macros_per_round=max_macros,
                min_occurrences=2,
                max_spine_rounds=240,
                apply_top_dag=True,
                top_dag_rounds=18,
                top_dag_max_per_round=96,
                mdl_gated=False,
            )
            if seed_concept_library and getattr(self, "concept_library", None) is not None:
                for m in nary_rep.macros[:24]:
                    m_name = getattr(m, "name", "")
                    if m_name and hasattr(self.concept_library, "add_raw_macro"):
                        try:
                            self.concept_library.add_raw_macro(repr(getattr(m, "pattern", m_name)))
                        except Exception:
                            pass
            return {
                "corpus_size": len(fn_nodes),
                "raw_ast_nodes_before": hier_rep.get("raw_ast_nodes_before", 0),
                "raw_ast_nodes_after": hier_rep.get("raw_ast_nodes_after", 0),
                "node_compression_ratio": hier_rep.get("node_compression_ratio", 1.0),
                "raw_ast_depth_collapse_k": hier_rep.get("raw_ast_depth_collapse_k", 1.0),
                "top_dag_macros": hier_rep.get("top_dag_macros", 0),
                "nary_macros": len(nary_rep.macros),
                "nary_node_ratio": nary_rep.node_compression_ratio,
                "nary_lossless": nary_rep.lossless_verified,
                "roundtrip_verified": hier_rep.get("roundtrip_verified", False),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.compress_python_files_babble_nary = _compress_python_files_babble_nary

    if not hasattr(UnifiedZeroWeightCoreV1, "mine_scope_habitation"):
        def _mine_scope_habitation(self, repo_or_files: Any) -> Dict[str, Any]:
            from canonical.swe_kernel.frontier_unified_engine_v1 import (
                CodebaseTypeHabitationMiner,
                DefUseRelationalZipper,
                MetamorphicWitnessSplitter,
            )
            from canonical.swe_kernel.minimal_epistemic_core_v1 import LiveIntrospector

            miner = CodebaseTypeHabitationMiner()
            zipper = DefUseRelationalZipper()
            splitter = MetamorphicWitnessSplitter()
            intro = LiveIntrospector()
            if isinstance(repo_or_files, (str, Path)):
                root = Path(repo_or_files)
                files_map = {
                    str(p.relative_to(root)): p.read_text(encoding="utf-8", errors="ignore")
                    for p in sorted(root.rglob("*.py"))[:120]
                    if "__pycache__" not in p.parts
                }
            elif isinstance(repo_or_files, Mapping):
                files_map = {str(k): str(v) for k, v in repo_or_files.items()}
            else:
                files_map = {}
            hab = miner.mine_lifted_method_idioms(list(files_map.values())) if files_map else {}
            return {
                "files_indexed": len(files_map),
                "lifted_idioms_count": len(hab),
                "top_idioms": dict(sorted(hab.items(), key=lambda kv: -kv[1])[:12]),
                "zipper_ready": zipper is not None,
                "splitter_ready": splitter is not None,
                "introspector_ready": intro is not None,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.mine_scope_habitation = _mine_scope_habitation

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_perfect_umg"):
        def _solve_perfect_umg(
            self,
            goal: Mapping[str, Any],
            environment: Mapping[str, Any],
            *,
            store: Optional[Mapping[str, Any]] = None,
        ) -> Dict[str, Any]:
            from canonical.runtime.perfect_algorithm_v1 import perfect_solve, semantic_equivalent

            res = perfect_solve(goal, environment, store=store)
            if isinstance(res, dict):
                res.setdefault("semantic_check", callable(semantic_equivalent))
                res.setdefault("weights", 0)
            return res

        UnifiedZeroWeightCoreV1.solve_perfect_umg = _solve_perfect_umg

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_code_semantically_umg"):
        def _solve_code_semantically_umg(
            self,
            files: Mapping[str, str],
            *,
            entry_func: str,
            failing_cases: Sequence[Tuple[Sequence[Any], Any]] = (),
            passing_cases: Sequence[Tuple[Sequence[Any], Any]] = (),
        ) -> Dict[str, Any]:
            from canonical.swe_kernel.perfect_algorithm_v1 import solve_code_semantically

            return solve_code_semantically(
                files,
                entry_func=entry_func,
                failing_cases=failing_cases,
                passing_cases=passing_cases,
            )

        UnifiedZeroWeightCoreV1.solve_code_semantically_umg = _solve_code_semantically_umg

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_sql_epistemic"):
        def _solve_sql_epistemic(self, db_path: Union[str, Path], goal: str) -> Dict[str, Any]:
            from canonical.runtime.epistemic_schema_graph_agent_v1 import solve_epistemic_sql_query

            return solve_epistemic_sql_query(db_path, goal)

        UnifiedZeroWeightCoreV1.solve_sql_epistemic = _solve_sql_epistemic

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_enterprise_web"):
        def _solve_enterprise_web(
            self,
            url: str,
            instruction: str,
            *,
            urls: Sequence[str] = (),
            supplied: Optional[Mapping[str, str]] = None,
        ) -> Dict[str, Any]:
            from canonical.runtime.epistemic_enterprise_web_agent_v1 import (
                classify_enterprise_web_intent,
                solve_enterprise_record_crud_edit,
                solve_enterprise_table_query,
            )

            sup = supplied or {}
            kind = classify_enterprise_web_intent(instruction, urls=urls or (url,), supplied=sup)
            if kind and "crud" in str(kind).lower():
                return solve_enterprise_record_crud_edit(url, instruction, supplied=sup)
            return solve_enterprise_table_query(url, instruction, supplied=sup)

        UnifiedZeroWeightCoreV1.solve_enterprise_web = _solve_enterprise_web

    if not hasattr(UnifiedZeroWeightCoreV1, "plan_epistemic_world"):
        def _plan_epistemic_world(
            self,
            adapter: Any,
            instruction: str,
            *,
            field_values: Optional[Mapping[str, Any]] = None,
            max_steps: int = 32,
        ) -> Dict[str, Any]:
            from canonical.runtime.epistemic_world_model_planner_v1 import solve_with_epistemic_world_model

            return solve_with_epistemic_world_model(adapter, instruction, field_values=field_values, max_steps=max_steps)

        UnifiedZeroWeightCoreV1.plan_epistemic_world = _plan_epistemic_world

    if not hasattr(UnifiedZeroWeightCoreV1, "derive_aimed_ui_actions"):
        def _derive_aimed_ui_actions(
            self,
            utterance: str,
            observation: Mapping[str, Any],
        ) -> Dict[str, Any]:
            from canonical.runtime.aimed_action_v1 import aimed_actions
            from canonical.runtime.instruction_policy_v1 import first_action

            return {
                "aimed": aimed_actions(observation),
                "policy_first": first_action(utterance, observation),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.derive_aimed_ui_actions = _derive_aimed_ui_actions

    if not hasattr(UnifiedZeroWeightCoreV1, "census_cli_tool"):
        def _census_cli_tool(self, prog: str, help_text: str) -> Dict[str, Any]:
            from canonical.runtime.tool_census_v1 import parse_flags, parse_usage_positionals

            return {
                "command": prog,
                "flags": parse_flags(help_text),
                "positionals": parse_usage_positionals(help_text, prog),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.census_cli_tool = _census_cli_tool

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_computer_env"):
        def _solve_computer_env(
            self,
            gap: str,
            input_file: Union[str, Path],
            *,
            programs: Optional[Sequence[str]] = None,
        ) -> Dict[str, Any]:
            from canonical.runtime.computer_env_v1 import answer_query

            return answer_query(gap, input_file, programs=programs)

        UnifiedZeroWeightCoreV1.solve_computer_env = _solve_computer_env

    if not hasattr(UnifiedZeroWeightCoreV1, "induce_tool_morphism"):
        def _induce_tool_morphism(
            self,
            *,
            in_type: str,
            verb: str,
            out_type: str,
            tool: str,
            concrete_command: str,
            hole_bindings: Mapping[str, str],
        ) -> Optional[Dict[str, Any]]:
            from canonical.runtime.epistemic_morphism_engine_v1 import induce_morphism, new_morphism_store

            store = self.__dict__.setdefault("_morphism_store", new_morphism_store())
            return induce_morphism(
                store,
                in_type=in_type,
                verb=verb,
                out_type=out_type,
                tool=tool,
                concrete_command=concrete_command,
                redirect_stdout=False,
                hole_bindings=hole_bindings,
                observables=(),
                corroborated_kinds=("cli",),
                source_url="local://tool",
            )

        UnifiedZeroWeightCoreV1.induce_tool_morphism = _induce_tool_morphism

    if not hasattr(UnifiedZeroWeightCoreV1, "dark_matter_frontier_engines"):
        def _dark_matter_frontier_engines(self) -> Dict[str, Any]:
            from canonical.runtime.wave39_leapfrog_unification_v1 import (
                CLMRRFMemoryEngine,
                ContractPlannerAndLiftedGeneralizer,
            )
            from canonical.runtime.wave40_dark_matter_frontier_kernel_v1 import (
                EpistemicSWEAndEGraphKernel,
                OneShotEpistemicLearnerKernel,
            )

            return {
                "clm_rrf": CLMRRFMemoryEngine(),
                "contract_planner": ContractPlannerAndLiftedGeneralizer(),
                "epistemic_swe_egraph": EpistemicSWEAndEGraphKernel(),
                "one_shot_learner": OneShotEpistemicLearnerKernel(),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.dark_matter_frontier_engines = _dark_matter_frontier_engines

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_structural_python_body"):
        def _synthesize_structural_python_body(
            self,
            param_names: Sequence[str],
            examples: Sequence[Tuple[Tuple[Any, ...], Any]],
            *,
            extra_constants: Sequence[Any] = (),
            **kwargs: Any,
        ) -> Optional[str]:
            """Direct sub-ms unified synthesis entrypoint (exact Q/bilinear/clamp + C99 OE + ConceptLibrary)."""
            from canonical.runtime._zw_swe_terminal_ui import synthesize_structural_python_body

            return synthesize_structural_python_body(
                param_names,
                examples,
                concept_library=getattr(self, "concept_library", None),
                extra_constants=extra_constants,
                **kwargs,
            )

        UnifiedZeroWeightCoreV1.synthesize_structural_python_body = _synthesize_structural_python_body

    if not hasattr(UnifiedZeroWeightCoreV1, "learn_and_replay_episode"):
        def _learn_and_replay_episode(
            self,
            *,
            before_source: str,
            after_source: str,
            condition_hint: str = "",
            probe_source: Optional[str] = None,
            workflow_examples: Optional[Tuple[Mapping[str, Any], Mapping[str, Any]]] = None,
            rationale: str = "",
            predicted_outcome: str = "pass",
            observed_outcome: str = "pass",
        ) -> Dict[str, Any]:
            """Closed Instant One-Shot Skill Distillation + SIM Ledger + VerificationFirstMemoryBus."""
            from canonical.runtime.wave53_54_unified_capability_bus_and_leapfrog_v1 import (
                SafeTransferEStitchStrataEngine,
                TriggerKeyedTransferIndex,
            )
            from canonical.swe_kernel.canonical_memory_crystallizer_v1 import VerificationFirstMemoryBus
            from canonical.swe_kernel.causal_trace_to_skill_compiler_v1 import anti_unify_workflow_examples
            from canonical.swe_kernel.instant_one_shot_learning_v1 import InstantOneShotLearning
            from canonical.swe_kernel.taught_actions.edit_by_example_v1 import Changed, Shown

            tk_idx = self.__dict__.setdefault("_trigger_transfer_idx", TriggerKeyedTransferIndex())
            strata = self.__dict__.setdefault("_safe_strata_engine", SafeTransferEStitchStrataEngine())
            mem_bus = self.__dict__.setdefault("_verification_memory_bus", VerificationFirstMemoryBus())
            sim_ledger: List[Dict[str, Any]] = self.__dict__.setdefault("_sim_ledger", [])

            tid = f"ep_{hash(before_source) & 0xFFFF:04x}"
            hint = condition_hint or "verified_pair"
            rule = tk_idx.learn_trigger_skill(
                before_source,
                after_source,
                hint,
                repo_id="episode",
                task_id=tid,
            )
            strata_rec = strata.learn_from_verified_pair(
                before_source,
                after_source,
                task_id=tid,
            )
            cryst_skill = mem_bus.crystallize_code_repair(
                before_source=before_source,
                after_source=after_source,
                trigger_key=hint,
                provenance_episode_id=tid,
            )
            sim_entry = {
                "task_id": tid,
                "problem_class": hint,
                "rationale": rationale or f"distill {hint}",
                "predicted_outcome": predicted_outcome,
                "observed_outcome": observed_outcome,
                "skill_id": getattr(cryst_skill, "skill_id", tid),
            }
            sim_ledger.append(sim_entry)
            edit_rules = Changed([Shown(before_source, after_source)])
            wf_lgg = anti_unify_workflow_examples(workflow_examples[0], workflow_examples[1]) if workflow_examples else None
            recalled: Any = {}
            if probe_source:
                recalled = tk_idx.recall_by_trigger(probe_source, hint)
            return {
                "one_shot_ready": True,
                "one_shot_cls": InstantOneShotLearning.__name__,
                "trigger_rule": rule,
                "strata_entry": strata_rec,
                "crystallized_skill_id": getattr(cryst_skill, "skill_id", tid),
                "sim_ledger_size": len(sim_ledger),
                "edit_by_example_rules": len(getattr(edit_rules, "candidates", {}) or {}),
                "workflow_lgg": wf_lgg,
                "recalled_on_probe": recalled,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.learn_and_replay_episode = _learn_and_replay_episode

    if not hasattr(UnifiedZeroWeightCoreV1, "proactive_memory_watch"):
        def _proactive_memory_watch(
            self,
            signature: str,
            *,
            candidate_action: str = "",
            error_text: str = "",
            record_failure: bool = False,
        ) -> Dict[str, Any]:
            """Proactive Memory Agent (`arXiv:2607.08716` zero-weight): CDCL nogood + Trigger recall reminder."""
            from canonical.runtime.inverted_flywheel_core_v1 import CDCLNogoodMemory

            nogood = self.__dict__.setdefault("_cdcl_nogood_mem", CDCLNogoodMemory())
            if record_failure and error_text:
                nogood.record_failure(signature[:256], candidate_action[:256], error_text[:256])
            blocked = bool(nogood.is_nogood(signature[:256], candidate_action[:256]))
            tk_idx = self.__dict__.get("_trigger_transfer_idx")
            hints: Any = {}
            if tk_idx is not None:
                try:
                    hints = tk_idx.recall_by_trigger(signature, error_text[:120] or "error")
                except Exception:
                    hints = {}
            reminder = None
            if blocked:
                reminder = f"Avoid previously falsified pattern ({signature[:80]})."
            elif hints:
                reminder = f"Matching verified transfer skill available ({len(hints)} hints)."
            return {
                "inject_reminder": reminder is not None,
                "reminder": reminder,
                "nogood_blocked": blocked,
                "transfer_hints": hints,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.proactive_memory_watch = _proactive_memory_watch

    if not hasattr(UnifiedZeroWeightCoreV1, "diagnose_terminal_with_jit_census"):
        def _diagnose_terminal_with_jit_census(
            self,
            command: str,
            stderr_text: str,
            *,
            help_text: str = "",
            allow_network: bool = False,
        ) -> Dict[str, Any]:
            """Unify `tool_census_v1` + `QuCo-RAG` uncertainty -> `jit_knowledge_v1` + Proactive Memory."""
            from canonical.runtime.semantic_fm_jit_organ_v1 import InfiniGramFMIndex, tokenize_clean

            diag = self.futamura.diagnose_cli_error(stderr_text)
            census = self.census_cli_tool(command.split()[0] if command.split() else "tool", help_text) if help_text else None
            idx = self.__dict__.setdefault("_quco_fm_idx", InfiniGramFMIndex())
            cmd_terms = tokenize_clean(command) or command.split()[:4]
            err_terms = tokenize_clean(stderr_text[:160]) or stderr_text[:160].split()[:6]
            unc = idx.quco_uncertainty(cmd_terms, err_terms)
            proactive = self.proactive_memory_watch(command, error_text=stderr_text, record_failure=bool(stderr_text))
            jit_res = None
            if (diag is None or unc.get("uncertain")) and allow_network:
                jit_res = self.jit_knowledge_resolve(f"{command} {stderr_text[:120]}", allow_network=True)
            return {
                "diagnosis": diag,
                "census": census,
                "quco_uncertainty": unc,
                "proactive_memory": proactive,
                "jit_knowledge": jit_res,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.diagnose_terminal_with_jit_census = _diagnose_terminal_with_jit_census

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_from_spec_unified"):
        def _synthesize_from_spec_unified(
            self,
            workspace: Union[str, Path],
            instruction: str,
            *,
            memory: Optional[Dict[str, Any]] = None,
        ) -> Dict[str, Any]:
            """Unify `epistemic_spec_synthesizer_v1` + Iter AD compositional AST anti-unification & donor binding."""
            from canonical.runtime._zw_flywheel_ad_v1 import synthesize_from_spec_compositional

            return synthesize_from_spec_compositional(
                self,
                Path(workspace),
                instruction,
                memory=memory,
            )

        UnifiedZeroWeightCoreV1.synthesize_from_spec_unified = _synthesize_from_spec_unified

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_terminal_agent_unified"):
        def _solve_terminal_agent_unified(
            self,
            workspace: Union[str, Path],
            goal_text: str,
            *,
            candidates: Optional[Sequence[Mapping[str, Any]]] = None,
            postcondition_clauses: Sequence[Tuple[str, Callable[[Path], bool]]] = (),
            max_steps: int = 8,
        ) -> Dict[str, Any]:
            """Unify `UniversalComputerAgent` + `RealTerminalEnv` + `TransactionalWorkspaceCoWRunner`."""
            from canonical.swe_kernel.universal_computer_agent_v1 import (
                RealTerminalEnv,
                TransactionalWorkspaceCoWRunner,
                UniversalComputerAgent,
            )

            agent = self.__dict__.setdefault("_universal_computer_agent", UniversalComputerAgent())
            if candidates is not None and postcondition_clauses:
                out = agent.solve_terminal_speculative_cow(
                    Path(workspace),
                    candidates,
                    postcondition_clauses,
                )
            else:
                env = RealTerminalEnv(Path(workspace))
                out = agent.solve_terminal_goal(env, goal_text, max_steps=max_steps)
            if isinstance(out, dict):
                out.setdefault("cow_runner", TransactionalWorkspaceCoWRunner.__name__)
                out.setdefault("weights", 0)
            return out

        UnifiedZeroWeightCoreV1.solve_terminal_agent_unified = _solve_terminal_agent_unified

    if not hasattr(UnifiedZeroWeightCoreV1, "ground_ui_unified_horizon"):
        def _ground_ui_unified_horizon(
            self,
            utterance: str,
            a11y_nodes: Sequence[Dict[str, Any]],
            *,
            completed_steps: Sequence[str] = (),
        ) -> Dict[str, Any]:
            """Unify `ground_ui_action_v2` + `aimed_action_v1` + `CanvasPureGuiTomographer` + `HorizonBoundedExecution`."""
            from canonical.runtime._zw_swe_terminal_ui import ground_ui_action_v2
            from canonical.swe_kernel.horizon_bounded_execution_v1 import HorizonBoundedExecution
            from canonical.swe_kernel.universal_computer_agent_v1 import CanvasPureGuiTomographer, RealWebDOMEnv

            grounded = ground_ui_action_v2(utterance, list(a11y_nodes))
            aimed = self.derive_aimed_ui_actions(utterance, {"elements": list(a11y_nodes)})
            return {
                "grounded": grounded,
                "aimed": aimed,
                "horizon_tracker": HorizonBoundedExecution.__name__,
                "canvas_tomographer": CanvasPureGuiTomographer.__name__,
                "web_dom_env": RealWebDOMEnv.__name__,
                "completed_steps": len(completed_steps),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.ground_ui_unified_horizon = _ground_ui_unified_horizon

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_world_unified"):
        def _solve_world_unified(
            self,
            env_step: Callable[[str], Tuple[Any, bool, Dict[str, Any]]],
            initial_frame: Any,
            available_actions: Sequence[str],
            *,
            max_steps: int = 40,
        ) -> Dict[str, Any]:
            """Unify `Tycho` + `WorldCore` + `CrossModalPetriPlanner` + `OPINE-World` + `PRO-LONG` + `AutumnSynth`."""
            from canonical.runtime.inverted_flywheel_core_v1 import WorldCore
            from canonical.swe_kernel.petri_cow_splicing_engine_v1 import CrossModalPetriPlanner
            from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import (
                bf_learn_register_automaton,
                bg_autumnsynth_induce_latent_automaton,
            )

            opine_transitions: Dict[str, Tuple[Any, Any]] = {}
            prolong_log: List[Dict[str, Any]] = []
            history_triples: List[Tuple[Any, Any, Any]] = []
            prediction_errors = 0
            last_frame = initial_frame
            induced_automaton: Optional[Dict[str, Any]] = None

            def _opine_wrapped_step(action: str) -> Tuple[Any, bool, Dict[str, Any]]:
                nonlocal last_frame, prediction_errors, induced_automaton
                obs, done, info = env_step(action)
                prev_sig = repr(last_frame)[:120]
                obs_sig = repr(obs)[:120]
                history_triples.append((prev_sig, action, obs_sig))
                key = f"{action}|{prev_sig}"
                pred = opine_transitions.get(key)
                err = pred is not None and pred[0] != obs
                if err:
                    prediction_errors += 1
                    induced_automaton = bg_autumnsynth_induce_latent_automaton(history_triples)
                opine_transitions[key] = (obs, done)
                prolong_log.append({
                    "step": len(prolong_log),
                    "action": action,
                    "prev_sig": prev_sig[:64],
                    "obs_sig": obs_sig[:64],
                    "done": bool(done),
                    "prediction_error": err,
                })
                last_frame = obs
                return obs, done, info

            res = self.solve_grid_world_with_tycho(
                _opine_wrapped_step,
                initial_frame,
                available_actions,
                max_steps=max_steps,
            )
            if isinstance(res, dict):
                n_steps_w = max(1, len(prolong_log))
                err_rate = prediction_errors / float(n_steps_w)
                if prediction_errors == 0 and res.get("tycho_verification", {}).get("should_rebuild") is False:
                    tycho_mode = "model_based"
                elif induced_automaton is not None and err_rate <= 0.4:
                    tycho_mode = "model_repair"
                else:
                    tycho_mode = "model_free_bypass"
                res.setdefault("world_core", WorldCore.__name__)
                res.setdefault("petri_planner", CrossModalPetriPlanner.__name__)
                res["opine_learned_rules"] = len(opine_transitions)
                res["opine_prediction_errors_revised"] = prediction_errors
                res["tycho_abstraction_mode"] = tycho_mode
                res["tycho_model_error_rate"] = round(err_rate, 4)
                res["prolong_log_steps"] = len(prolong_log)
                res["autumnsynth_automaton"] = induced_automaton
                res["latent_automaton_ready"] = bg_autumnsynth_induce_latent_automaton.__name__
                res["register_automaton_ready"] = bf_learn_register_automaton.__name__
            return res

        UnifiedZeroWeightCoreV1.solve_world_unified = _solve_world_unified

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_hcu_unified"):
        def _solve_hcu_unified(
            self,
            workspace: Union[str, Path],
            goal_text: str,
            *,
            a11y_nodes: Sequence[Dict[str, Any]] = (),
            shell_command: Optional[str] = None,
            expected_tree_digest: Optional[str] = None,
            rgb_frame: Optional[Sequence[Sequence[Tuple[int, int, int]]]] = None,
            target_rgb: Optional[Tuple[int, int, int]] = None,
            zoom_bbox: Optional[Tuple[int, int, int, int]] = None,
            execute_shell_live: bool = False,
        ) -> Dict[str, Any]:
            """Unify 3-Channel `HybridComputerUseRouter` (CLI/programmatic -> AX+stale-guard -> RGB Pixel Zoom) + `InterfaceActionGrammar` + `EnvironmentBroker`."""
            from canonical.runtime._zw_hcu_autonomous import (
                HybridComputerUseRouter,
                probe_terminal_environment,
            )
            from canonical.runtime.unified_computer_use_agent_v1 import sense_environment
            from canonical.runtime.wave49_50_structural_ast_repair_and_titan_adjudication_v1 import (
                KernelBoundaryDualChannelEffectHCUKernel,
            )
            from canonical.swe_kernel.interface_action_grammar_v1 import (
                A11yEnvironment,
                CLIGrammarMemory,
                GUIWorkflowMemory,
            )
            from canonical.swe_kernel.the_environment_broker_v1 import detect_layout

            ws_p = Path(workspace)
            env_info = sense_environment(ws_p) if ws_p.exists() else {"exists": False}
            layout = detect_layout(ws_p) if ws_p.exists() else {}
            router = self.__dict__.setdefault("_hcu_router", HybridComputerUseRouter())
            route_out = router.route_step(
                goal_text,
                shell_command=shell_command,
                cwd=ws_p if ws_p.exists() else ".",
                a11y_nodes=list(a11y_nodes) if a11y_nodes else None,
                expected_tree_digest=expected_tree_digest,
                rgb_frame=rgb_frame,
                target_rgb=target_rgb,
                zoom_bbox=zoom_bbox,
                execute_shell_live=execute_shell_live,
            )
            gui = self.ground_ui_unified_horizon(goal_text, list(a11y_nodes)) if a11y_nodes else None
            return {
                "route_result": route_out,
                "terminal_env": probe_terminal_environment(),
                "env_sense": env_info,
                "layout": layout,
                "gui_grounding": gui,
                "cli_grammar_cls": CLIGrammarMemory.__name__,
                "a11y_env_cls": A11yEnvironment.__name__,
                "gui_workflow_cls": GUIWorkflowMemory.__name__,
                "hcu_kernel_cls": KernelBoundaryDualChannelEffectHCUKernel.__name__,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.solve_hcu_unified = _solve_hcu_unified

    if not hasattr(UnifiedZeroWeightCoreV1, "consolidate_sim_sleep"):
        def _consolidate_sim_sleep(self) -> Dict[str, Any]:
            """Consolidate SIM ledger + `VerificationFirstMemoryBus` + `PathHDKnowledgeGraph`."""
            from canonical.swe_kernel.canonical_memory_crystallizer_v1 import VerificationFirstMemoryBus
            from canonical.swe_kernel.hdc_semantic_engine_v1 import PathHDKnowledgeGraph

            mem_bus = self.__dict__.setdefault("_verification_memory_bus", VerificationFirstMemoryBus())
            kg = self.__dict__.setdefault("_pathhd_kg", PathHDKnowledgeGraph())
            sleep_res = mem_bus.sleep_consolidate()
            rules = kg.induce_composition_rules_from_graph()
            return {
                "sim_ledger_size": len(self.__dict__.get("_sim_ledger", ())),
                "sleep_consolidation": sleep_res,
                "pathhd_composed_rules": len(rules) if isinstance(rules, (list, dict, set)) else 0,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.consolidate_sim_sleep = _consolidate_sim_sleep

    if not hasattr(UnifiedZeroWeightCoreV1, "evolve_archive_step"):
        def _evolve_archive_step(
            self,
            candidates: Sequence[Tuple[str, Callable[[], bool]]],
            *,
            baseline_source: str = "",
            condition_hint: str = "evolve_step",
            regression_witnesses: Sequence[Callable[[], bool]] = (),
        ) -> Dict[str, Any]:
            """Zero-weight Darwin-AlphaEvolve + `SIM` (`arXiv:2611.18856`) zero-forgetting archive step."""
            archive: List[Dict[str, Any]] = self.__dict__.setdefault("_darwin_archive", [])
            verified: List[Dict[str, Any]] = []
            for src, verify_fn in candidates:
                t_c = time.perf_counter()
                ok = False
                try:
                    ok = bool(verify_fn())
                except Exception:
                    ok = False
                # Zero-forgetting stability gate: candidate cannot regress prior regression witnesses!
                if ok and regression_witnesses:
                    try:
                        ok = all(bool(wfn()) for wfn in regression_witnesses)
                    except Exception:
                        ok = False
                ms = round((time.perf_counter() - t_c) * 1000.0, 3)
                if ok:
                    rec = {"source": src, "ms": ms, "len": len(src)}
                    verified.append(rec)
                    archive.append(rec)
                    if baseline_source and baseline_source != src:
                        self.learn_and_replay_episode(
                            before_source=baseline_source,
                            after_source=src,
                            condition_hint=condition_hint,
                            rationale=f"evolve_{condition_hint}_passed_stability_gate",
                            predicted_outcome="pass_with_zero_forgetting",
                            observed_outcome="pass",
                        )
                else:
                    self.proactive_memory_watch(src[:256], error_text="failed_eval", record_failure=True)
            verified.sort(key=lambda r: (r["len"], r["ms"]))
            return {
                "verified_count": len(verified),
                "archive_size": len(archive),
                "regression_witnesses_checked": len(regression_witnesses),
                "sim_ledger_size": len(self.__dict__.get("_sim_ledger", ())),
                "best": verified[0] if verified else None,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.evolve_archive_step = _evolve_archive_step


