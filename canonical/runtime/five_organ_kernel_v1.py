"""THE ONE 5-ORGAN MINIMAL UNIVERSAL KERNEL (`five_organ_kernel_v1`).

Elon's Law unification: ONE thin, zero-LLM, zero-neural-parameter dispatch core
that brings together our 4 newly engineered 2026 organs AND resurrects our 13
previously dormant zero-hardcode algorithmic gems behind one clean front door:

  ORGAN 1 — PERCEIVE & PARSE:
    - Compositional DRT + GraphTM (`semantic_fm_jit_organ_v1`)
    - 5-Language Native Tree-Sitter CST + Cross-File Semantic Graph (`polyglot_graph_sting_gate_v1`,
      `tree_sitter_cst_skill_skeleton_v1`, `incremental_semantic_graph_v1`, `guarded_meaning_ir_v1`)
    - Multi-Scale Gestalt Visual Perceptor (`arc_gestalt_estitch_organ_v1`)
    - 5-Layer CoW Differential State Tomography (`speculative_cow_petri_agent_v1`)

  ORGAN 2 — KNOW & REMEMBER:
    - Non-Parametric Infini-gram FM-Index + Tree-gram + QuCo-RAG JIT (`semantic_fm_jit_organ_v1`, `jit_knowledge_v1`)
    - Bi-Temporal DBSP Belief Revision & Hybrid Memory (`inverted_flywheel_core_v1`, `hdc_semantic_engine_v1`)

  ORGAN 3 — INDUCE & SYNTHESIZE:
    - Instant World & Protocol Learning: L#_box + SL^lambda Register Automata +
      Tycho/OPINE/Schema Programmatic World Model (`instant_world_skill_organ_v1`)
    - Multi-File Polyglot SWE + Counterfactual Interior Repair + Trace Abduction +
      Contrastive Oracle Bootstrap + Structural Rewrite Induction
      (`unified_fast_spine_v1`, `js_causal_cegis_repair_v1`, `python_counterfactual_spec_repair_v1`,
       `closed_loop_trace_abduction_repair_v1`, `contrastive_oracle_bootstrap_v1`, `structural_rewrite_induction_v1`)
    - Exact Formal STEM Prover: SymPy + Z3 5.4.1 + PSLQ (`formal_stem_prover_organ_v1`, `hle_exact_cas_solver_v1`)
    - Algebraic Gestalt ARC-AGI Solver (`arc_gestalt_estitch_organ_v1`)

  ORGAN 4 — VERIFY & ACT:
    - Cross-File Consumer Impact + STING Boundary-Mutation Soundness Gate (`polyglot_graph_sting_gate_v1`,
      `cow_lens_fuzz_and_negative_space_v1`)
    - Fast CoW / V8 vm.Script / Conformal E-Value fail-closed gates

  ORGAN 5 — COMPILE & CRYSTALLIZE:
    - Skill-DisCo PFSM Distillation + SCAFFOLD MDL Compaction & <60% Drift Quarantine (`instant_world_skill_organ_v1`)
    - E-Stitch Macro Learning + MDL Compression Gain + Futamura Partial Evaluation +
      Awake Agency Loop (`arc_gestalt_estitch_organ_v1`, `compression_gain_v1`,
      `wave47_48_futamura_tomography_egraph_crystallizer_v1`, `e_stitch_semantic_generalizer_v1`)
"""

from __future__ import annotations

import importlib
import pathlib
import time
from typing import Any, Callable, Mapping, Sequence

from canonical.runtime import arc_gestalt_estitch_organ_v1 as arc_organ
from canonical.runtime import formal_stem_prover_organ_v1 as stem_organ
from canonical.runtime import instant_world_skill_organ_v1 as world_organ
from canonical.runtime import semantic_fm_jit_organ_v1 as sem_organ
from canonical.swe_kernel import polyglot_graph_sting_gate_v1 as swe_gate

SCHEMA = "brain.five_organ_universal_kernel.v1"

RESURRECTED_DORMANT_GEMS: dict[str, tuple[str, str]] = {
    "guarded_meaning_ir": ("ORGAN_1_PERCEIVE", "canonical.swe_kernel.guarded_meaning_ir_v1"),
    "tree_sitter_cst_skeleton": ("ORGAN_1_PERCEIVE", "canonical.swe_kernel.tree_sitter_cst_skill_skeleton_v1"),
    "incremental_semantic_graph": ("ORGAN_1_PERCEIVE", "canonical.swe_kernel.incremental_semantic_graph_v1"),
    "speculative_cow_petri": ("ORGAN_1_PERCEIVE", "canonical.swe_kernel.speculative_cow_petri_agent_v1"),
    "jit_knowledge": ("ORGAN_2_KNOW", "canonical.runtime.jit_knowledge_v1"),
    "python_counterfactual_spec_repair": ("ORGAN_3_INDUCE", "canonical.runtime.bound_capabilities.python_counterfactual_spec_repair_v1"),
    "closed_loop_trace_abduction": ("ORGAN_3_INDUCE", "canonical.swe_kernel.closed_loop_trace_abduction_repair_v1"),
    "contrastive_oracle_bootstrap": ("ORGAN_3_INDUCE", "canonical.swe_kernel.contrastive_oracle_bootstrap_v1"),
    "structural_rewrite_induction": ("ORGAN_3_INDUCE", "canonical.swe_kernel.structural_rewrite_induction_v1"),
    "cow_lens_fuzz_negative_space": ("ORGAN_4_VERIFY", "canonical.swe_kernel.cow_lens_fuzz_and_negative_space_v1"),
    "compression_gain_mdl": ("ORGAN_5_COMPILE", "canonical.swe_kernel.compression_gain_v1"),
    "futamura_tomography_egraph_crystallizer": ("ORGAN_5_COMPILE", "canonical.runtime.wave47_48_futamura_tomography_egraph_crystallizer_v1"),
    "autonomous_awake_loop": ("ORGAN_5_COMPILE", "canonical.swe_kernel.autonomous_awake_loop_v1"),
}


class FiveOrganUniversalKernel:
    """Single minimal 5-Organ runtime surface (0 LLM, 0 neural weights)."""

    def __init__(self) -> None:
        self.drt_compiler = sem_organ.CompositionalDRTCompiler()
        self.fm_index = sem_organ.InfiniGramFMIndex()
        self.partial_apartness = world_organ.PartialApartnessLearner()
        self.register_learner = world_organ.RegisterAutomatonLearner()
        self.world_model_agent = world_organ.ActiveProgrammaticWorldModel()
        self.skill_library = world_organ.PFSMCompactingSkillLibrary()
        self.arc_solver = arc_organ.ArcGestaltEStitchSolver()
        self._gem_cache: dict[str, Any] = {}

    def load_gem(self, name: str) -> Any:
        """Lazy-load any of the 13 resurrected zero-hardcode algorithmic gems on demand."""
        if name in self._gem_cache:
            return self._gem_cache[name]
        if name not in RESURRECTED_DORMANT_GEMS:
            raise KeyError(f"Unknown gem: {name}")
        _organ, mod_path = RESURRECTED_DORMANT_GEMS[name]
        mod = importlib.import_module(mod_path)
        self._gem_cache[name] = mod
        return mod

    def organ_inventory(self) -> dict[str, Any]:
        """Live import-verified status of all 5 organs + all 13 resurrected gems."""
        gem_status: dict[str, dict[str, Any]] = {}
        ok_n = 0
        for gname, (organ, mod_path) in RESURRECTED_DORMANT_GEMS.items():
            try:
                self.load_gem(gname)
                gem_status[gname] = {"organ": organ, "module": mod_path, "live": True}
                ok_n += 1
            except Exception as exc:
                gem_status[gname] = {"organ": organ, "module": mod_path, "live": False, "error": str(exc)[:80]}
        return {
            "schema": SCHEMA,
            "organs": [
                "ORGAN_1_PERCEIVE_AND_PARSE",
                "ORGAN_2_KNOW_AND_REMEMBER",
                "ORGAN_3_INDUCE_AND_SYNTHESIZE",
                "ORGAN_4_VERIFY_AND_ACT",
                "ORGAN_5_COMPILE_AND_CRYSTALLIZE",
            ],
            "resurrected_gems_live": ok_n,
            "resurrected_gems_total": len(RESURRECTED_DORMANT_GEMS),
            "gems": gem_status,
            "tree_sitter_langs": [
                lang for lang in ("python", "javascript", "typescript", "go", "rust")
                if swe_gate.get_tree_sitter_parser(lang) is not None
            ],
            "model_calls": 0,
        }

    # --- ORGAN 1 + 2: Semantic Parsing, FM-Index & JIT Knowledge ---

    def compile_issue(self, issue_text: str) -> dict[str, Any]:
        return self.drt_compiler.compile_issue_to_contract(issue_text)

    def refine_memory_answer(
        self,
        question: str,
        retrieved_dia_ids: Sequence[str],
        *,
        all_turns: Sequence[Mapping[str, Any]],
        speakers: Sequence[str],
        base_qa: Mapping[str, Any],
        cache_key: int | None = None,
    ) -> dict[str, Any]:
        return sem_organ.refine_qa_with_compositional_drt(
            question,
            retrieved_dia_ids,
            all_turns=all_turns,
            speakers=speakers,
            base_qa=base_qa,
            cache_key=cache_key,
        )

    def index_and_query_fm(
        self,
        docs: Mapping[str, str],
        query: str,
        *,
        allow_network_jit: bool = False,
        jit_fn: Callable[[str], Mapping[str, Any]] | None = None,
    ) -> dict[str, Any]:
        fm = sem_organ.InfiniGramFMIndex()
        for did, txt in docs.items():
            fm.add_document(str(did), str(txt))
        fm.build()
        return fm.resolve_with_jit_fallback(query, allow_network_jit=allow_network_jit, jit_fn=jit_fn)

    # --- ORGAN 3: Instant Learning, Formal STEM & ARC ---

    def learn_partial_apartness(
        self,
        *,
        alphabet: Sequence[str],
        execute_trace: Callable[[tuple[str, ...]], Sequence[str | None]],
    ) -> dict[str, Any]:
        return self.partial_apartness.learn(alphabet=alphabet, execute_trace=execute_trace)

    def learn_register_automaton(
        self,
        *,
        ops: Sequence[str],
        execute_trace: Callable[[Sequence[tuple[str, int]]], Sequence[str]],
    ) -> dict[str, Any]:
        return self.register_learner.learn(ops=ops, execute_trace=execute_trace)

    def solve_interactive_world(
        self,
        *,
        reset_fn: Callable[[], Sequence[Sequence[int]]],
        step_fn: Callable[[str], tuple[Sequence[Sequence[int]], float, bool]],
        actions: Sequence[str],
        prior_model: world_organ.InducedGridWorldModel | None = None,
    ) -> dict[str, Any]:
        return self.world_model_agent.solve_environment(
            reset_fn=reset_fn, step_fn=step_fn, actions=actions, prior_model=prior_model,
        )

    def solve_formal_stem(self, query: str) -> dict[str, Any]:
        res = stem_organ.solve_sympy_query(query)
        if res.get("status") == "SOLVED":
            return res
        # Fallback to zero-dep exact CAS solver
        try:
            from canonical.runtime import hle_exact_cas_solver_v1 as cas
            c_res = cas.propose(query)
            if isinstance(c_res, Mapping) and (c_res.get("status") == "SOLVED" or c_res.get("answer") is not None):
                return {"schema": SCHEMA, "status": "SOLVED", "lane": "EXACT_CAS_V1", **dict(c_res), "model_calls": 0}
        except Exception:
            pass
        return res

    def solve_z3(self, **kwargs: Any) -> dict[str, Any]:
        return stem_organ.solve_z3_constraints(**kwargs)

    def conjecture_sequence(self, values: Sequence[float | int]) -> dict[str, Any]:
        return stem_organ.numeric_to_symbolic_conjecture(values)

    def solve_arc_task(
        self,
        train_raw: Sequence[Mapping[str, Any]],
        test_raw: Sequence[Mapping[str, Any]],
        *,
        learn_macros: bool = True,
    ) -> dict[str, Any]:
        return self.arc_solver.solve_task(train_raw, test_raw, learn_macros=learn_macros)

    # --- ORGAN 4: Cross-File SWE Impact & STING Soundness Gate ---

    def verify_swe_patch(
        self,
        repo_root: str | pathlib.Path,
        modified_files: Sequence[str],
        *,
        patched_contents: Mapping[str, str],
        boundary_probes: Mapping[str, Callable[[str], bool]] | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        root = pathlib.Path(repo_root)
        impact = swe_gate.analyze_cross_file_impact(root, modified_files, patched_contents=patched_contents)
        sting_results: dict[str, Any] = {}
        all_sound = bool(impact["safe"])
        for rel in modified_files:
            fp = root / rel
            orig = fp.read_text(encoding="utf-8", errors="ignore") if fp.is_file() else ""
            patched = patched_contents.get(rel, orig)
            probe = (boundary_probes or {}).get(rel)
            sr = swe_gate.sting_patch_soundness_gate(
                original_source=orig,
                patched_source=patched,
                lang=swe_gate.detect_lang_from_path(rel),
                boundary_probe_fn=probe,
            )
            sting_results[rel] = sr
            if not sr["sound"]:
                all_sound = False
        return {
            "schema": SCHEMA,
            "verified": all_sound,
            "cross_file_impact": impact,
            "sting_gates": sting_results,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
            "model_calls": 0,
        }

    # --- ORGAN 5: Skill-DisCo PFSM Distillation & SCAFFOLD Quarantine ---

    def distill_pfsm_skill(
        self,
        *,
        domain: str,
        trace: Sequence[tuple[str, str]],
        bindings: Mapping[str, str],
    ) -> world_organ.PFSMSkill:
        return self.skill_library.distill_from_trace(domain=domain, trace=trace, bindings=bindings)

    def execute_pfsm_skill(
        self,
        skill_id: str,
        *,
        bindings: Mapping[str, str],
        exec_step_fn: Callable[[str], str],
    ) -> dict[str, Any]:
        return self.skill_library.execute_and_monitor(skill_id, bindings=bindings, exec_step_fn=exec_step_fn)


_SINGLETON_KERNEL: FiveOrganUniversalKernel | None = None


def get_five_organ_kernel() -> FiveOrganUniversalKernel:
    global _SINGLETON_KERNEL
    if _SINGLETON_KERNEL is None:
        _SINGLETON_KERNEL = FiveOrganUniversalKernel()
    return _SINGLETON_KERNEL


__all__ = [
    "SCHEMA",
    "RESURRECTED_DORMANT_GEMS",
    "FiveOrganUniversalKernel",
    "get_five_organ_kernel",
]
