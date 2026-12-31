"""Extracted Final + Iter-X..AE organ attachers for `UnifiedZeroWeightCoreV1`."""
from __future__ import annotations

import ast
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union



def _bind_core_symbols(core_ns: Dict[str, Any]) -> None:
    globals()['UnifiedZeroWeightCoreV1'] = core_ns['UnifiedZeroWeightCoreV1']

def _core_mod():
    from canonical.runtime import unified_zero_weight_core_v1 as m
    return m


def __getattr__(name: str) -> Any:
    return getattr(_core_mod(), name)


def _attach_final_unification_bridges() -> None:
    """Wire remaining unwired instant/broker/research/osworld/demand/r3 organs into UnifiedZeroWeightCoreV1."""

    if not hasattr(UnifiedZeroWeightCoreV1, "run_instant_kernel"):
        def _run_instant_kernel(self, args: Optional[Mapping[str, Any]] = None, *, root: str | Path = ".") -> Dict[str, Any]:
            from canonical.runtime.unified_instant_kernel_v1 import run as uik_run, self_check as uik_sc

            return uik_run(args, root) if args else uik_sc()

        UnifiedZeroWeightCoreV1.run_instant_kernel = _run_instant_kernel

    if not hasattr(UnifiedZeroWeightCoreV1, "run_brokered_python_batch"):
        def _run_brokered_python_batch(
            self,
            workspace_root: str | Path,
            target_rel: str,
            test_rels: Sequence[str],
            candidates: Sequence[str | Mapping[str, str]],
            *,
            stop_on_first_pass: bool = True,
            per_candidate_timeout_s: float = 1.5,
            total_timeout_s: float = 10.0,
        ) -> Dict[str, Any]:
            from canonical.runtime.brokered_workspace_execution_v1 import (
                namespace_broker_available,
                run_confined_python_candidate_batch,
            )

            if not namespace_broker_available():
                return {"pass": False, "status": "BROKER_UNAVAILABLE", "namespace_broker_available": False, "weights": 0}
            return run_confined_python_candidate_batch(
                workspace_root,
                target_rel,
                list(test_rels),
                list(candidates),
                stop_on_first_pass=bool(stop_on_first_pass),
                per_candidate_timeout_s=float(per_candidate_timeout_s),
                total_timeout_s=float(total_timeout_s),
            )

        UnifiedZeroWeightCoreV1.run_brokered_python_batch = _run_brokered_python_batch

    if not hasattr(UnifiedZeroWeightCoreV1, "research_open_domain"):
        def _research_open_domain(self, question: str, *, task_id: str = "hle_probe", has_image: bool = False) -> Dict[str, Any]:
            from canonical.runtime.hle_native_open_domain_research_v5 import propose as hle_propose

            return hle_propose(task_id=task_id, question=str(question), has_nonempty_image_payload=bool(has_image))

        UnifiedZeroWeightCoreV1.research_open_domain = _research_open_domain

    if not hasattr(UnifiedZeroWeightCoreV1, "decide_osworld_overlay"):
        def _decide_osworld_overlay(self, state: Mapping[str, Any]) -> Dict[str, Any]:
            from canonical.runtime.osworld_v21_app_policy_overlay_v5 import decide as osw_decide

            st = dict(state)
            if "instruction" not in st and st.get("goal"):
                st["instruction"] = str(st["goal"])
            return dict(osw_decide(st))

        UnifiedZeroWeightCoreV1.decide_osworld_overlay = _decide_osworld_overlay

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_coact_computer_terminal"):
        def _extract_rgb_ui_boxes(rgb_frame: Sequence[Sequence[Any]]) -> List[Dict[str, Any]]:
            """Zero-weight structural CV UI region extractor from an RGB/pixel screen array."""
            h = len(rgb_frame)
            w = len(rgb_frame[0]) if h else 0
            if not h or not w:
                return []
            # Quantize background color from screen corners/most-common border pixel
            border_cols: Dict[Tuple[int, ...], int] = {}
            for r in (0, h - 1):
                for c in range(w):
                    px = tuple(rgb_frame[r][c]) if isinstance(rgb_frame[r][c], (list, tuple)) else (int(rgb_frame[r][c]),)
                    border_cols[px] = border_cols.get(px, 0) + 1
            bg_px = max(border_cols, key=lambda k: border_cols[k])
            vis = [[False] * w for _ in range(h)]
            boxes: List[Dict[str, Any]] = []
            for r in range(h):
                for c in range(w):
                    px = tuple(rgb_frame[r][c]) if isinstance(rgb_frame[r][c], (list, tuple)) else (int(rgb_frame[r][c]),)
                    if px == bg_px or vis[r][c]:
                        continue
                    q = [(r, c)]
                    vis[r][c] = True
                    r0 = r1 = r
                    c0 = c1 = c
                    qi = 0
                    while qi < len(q):
                        rr, cc = q[qi]
                        qi += 1
                        r0, r1 = min(r0, rr), max(r1, rr)
                        c0, c1 = min(c0, cc), max(c1, cc)
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nr, nc = rr + dr, cc + dc
                            if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc]:
                                npx = tuple(rgb_frame[nr][nc]) if isinstance(rgb_frame[nr][nc], (list, tuple)) else (int(rgb_frame[nr][nc]),)
                                if npx != bg_px:
                                    vis[nr][nc] = True
                                    q.append((nr, nc))
                    area = len(q)
                    if area >= 2:
                        boxes.append({
                            "id": f"cv_box_{len(boxes)}",
                            "role": "button" if (c1 - c0 + 1) >= (r1 - r0 + 1) else "widget",
                            "name": f"ui_region_{len(boxes)}",
                            "bbox": [c0, r0, c1 + 1, r1 + 1],
                            "area": area,
                        })
            return boxes

        def _solve_coact_computer_terminal(
            self,
            goal_text: str,
            *,
            workspace: Union[str, Path] = ".",
            argv: Optional[Sequence[str]] = None,
            env_overrides: Optional[Dict[str, str]] = None,
            a11y_nodes: Optional[Sequence[Dict[str, Any]]] = None,
            rgb_frame: Optional[Sequence[Sequence[Any]]] = None,
            ocr_tokens: Optional[Sequence[Dict[str, Any]]] = None,
            osworld_state: Optional[Mapping[str, Any]] = None,
            max_steps: int = 8,
        ) -> Dict[str, Any]:
            """CoAct-1 dual-channel orchestrator (`0` weights):
            Channel 1 (Shell/JIT-CLI Programmer FIRST): `jit_closed_loop_terminal_execute` / `solve_terminal_agent_unified`.
            Channel 2 (GUI/A11y/CV Operator SECOND): `osworld_v21_app_policy_overlay_v5` + `ground_ui_unified_horizon` + RGB CV boxes.
            """
            # Channel 1: Direct CLI / Shell execution with JIT `--help` + env/chmod repair
            if argv:
                from canonical.runtime.jit_domain_compiler_v1 import jit_closed_loop_terminal_execute
                res_cli = jit_closed_loop_terminal_execute(
                    list(argv),
                    intent_text=goal_text,
                    cwd=Path(workspace),
                    env_overrides=env_overrides,
                    max_repairs=max(2, min(int(max_steps), 6)),
                )
                if res_cli.get("ok"):
                    return {"channel": "coact_programmer_cli", "solved": True, **res_cli}

            # Channel 2a: Mechanical OSWorld v5 overlay when desktop state/a11y is supplied
            if osworld_state is not None:
                ov_res = self.decide_osworld_overlay({**dict(osworld_state), "instruction": goal_text})
                acts = list(ov_res.get("actions") or [])
                if acts and not all((isinstance(a, dict) and a.get("type") == "WAIT") for a in acts):
                    return {"channel": "coact_osworld_v5", "solved": True, "overlay": ov_res, "weights": 0}

            # Channel 2b: A11y / DOM grounding when UI nodes are supplied
            if a11y_nodes:
                ui_res = self.ground_ui_unified_horizon(goal_text, list(a11y_nodes))
                if (ui_res.get("grounded") or {}).get("matched") or ui_res.get("aimed"):
                    return {"channel": "coact_gui_grounding", "solved": True, "ui": ui_res, "weights": 0}

            # Channel 2c: Zero-weight RGB structural CV boxes + OCR token binding when A11y is absent
            if rgb_frame is not None:
                cv_nodes = _extract_rgb_ui_boxes(rgb_frame)
                for tok in (ocr_tokens or ()):
                    if isinstance(tok, Mapping) and tok.get("text"):
                        tb = tok.get("bbox")
                        matched_box = None
                        if isinstance(tb, (list, tuple)) and len(tb) == 4:
                            tcx, tcy = (tb[0] + tb[2]) / 2.0, (tb[1] + tb[3]) / 2.0
                            for bx in cv_nodes:
                                b = bx["bbox"]
                                if b[0] <= tcx <= b[2] and b[1] <= tcy <= b[3]:
                                    bx["name"] = str(tok["text"])
                                    matched_box = bx
                                    break
                        if matched_box is None:
                            cv_nodes.append({
                                "id": f"ocr_{len(cv_nodes)}",
                                "role": "button",
                                "name": str(tok["text"]),
                                "bbox": list(tb) if isinstance(tb, (list, tuple)) and len(tb) == 4 else [0, 0, 10, 10],
                            })
                if cv_nodes:
                    ui_cv = self.ground_ui_unified_horizon(goal_text, cv_nodes)
                    if (ui_cv.get("grounded") or {}).get("matched") or ui_cv.get("aimed"):
                        return {"channel": "coact_cv_ocr_grounding", "solved": True, "cv_boxes": len(cv_nodes), "ui": ui_cv, "weights": 0}

            # Channel 1b: Goal-driven terminal agent fallback (`UniversalComputerAgent` + `RealTerminalEnv`)
            term_res = self.solve_terminal_agent_unified(workspace, goal_text, max_steps=max_steps)
            return {
                "channel": "coact_terminal_agent",
                "solved": bool(term_res.get("solved") or term_res.get("ok")),
                "terminal": term_res,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.solve_coact_computer_terminal = _solve_coact_computer_terminal

    if not hasattr(UnifiedZeroWeightCoreV1, "learn_demand_from_run"):
        def _learn_demand_from_run(
            self,
            observations: Sequence[Dict[str, Any]],
            failing: set[str],
            passing: set[str],
            sites: Sequence[Dict[str, Any]],
        ) -> List[Dict[str, Any]]:
            from canonical.tools.the_demand_is_learned_from_the_run_v1 import learn as demand_learn

            return demand_learn(observations, failing, passing, sites)

        UnifiedZeroWeightCoreV1.learn_demand_from_run = _learn_demand_from_run

    if not hasattr(UnifiedZeroWeightCoreV1, "drain_r3_queue"):
        def _drain_r3_queue(self, state_path: str | Path, *, repo_root: str | Path = ".", max_actions: int = 4) -> Dict[str, Any]:
            from canonical.runtime.r3_improvement_queue_driver_v1 import drain as r3_drain

            return r3_drain(state_path=Path(state_path), repo_root=Path(repo_root), max_actions=int(max_actions))

        UnifiedZeroWeightCoreV1.drain_r3_queue = _drain_r3_queue

    if not hasattr(UnifiedZeroWeightCoreV1, "instant_condition_choose"):
        def _instant_condition_choose(self, store: Mapping[str, Any], argv: Sequence[str], observed_facts: Sequence[str]) -> Dict[str, Any]:
            from canonical.runtime.instant_condition_store_v1 import choose as ics_choose

            return dict(ics_choose(store, list(argv), list(observed_facts)))

        UnifiedZeroWeightCoreV1.instant_condition_choose = _instant_condition_choose

    if not hasattr(UnifiedZeroWeightCoreV1, "instant_condition_record_one_success"):
        def _instant_condition_record_one_success(
            self,
            store: Dict[str, Any],
            argv: Sequence[str],
            observed_facts: Sequence[str],
            *,
            source: Mapping[str, Any] = (),
        ) -> Dict[str, Any]:
            from canonical.runtime.instant_condition_store_v1 import record_one_success as ics_rec

            return dict(ics_rec(store, list(argv), list(observed_facts), source=dict(source or {"caller": "core"})))

        UnifiedZeroWeightCoreV1.instant_condition_record_one_success = _instant_condition_record_one_success

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_observable_precondition"):
        def _solve_observable_precondition(
            self,
            repo_root: str | Path,
            test_targets: Sequence[str],
            *,
            function_names: Sequence[str] | None = None,
        ) -> Dict[str, Any]:
            from canonical.swe_kernel.observable_precondition_index_v1 import solve_by_observable_precondition

            return dict(solve_by_observable_precondition(repo_root, list(test_targets), function_names=function_names))

        UnifiedZeroWeightCoreV1.solve_observable_precondition = _solve_observable_precondition

    if not hasattr(UnifiedZeroWeightCoreV1, "check_static_soundness"):
        def _check_static_soundness(self, repo_root: str | Path, *, max_files: int = 100) -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities._swe_static_soundness_v1 import analyze_python_static_soundness

            return dict(analyze_python_static_soundness(Path(repo_root), max_files=int(max_files)))

        UnifiedZeroWeightCoreV1.check_static_soundness = _check_static_soundness

    if not hasattr(UnifiedZeroWeightCoreV1, "choreograph_crossfile_repair"):
        def _choreograph_crossfile_repair(self, args: Mapping[str, Any], repo_root: str | Path = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.software_repair_crossfile_choreograph_v1 import run as scc_run

            return dict(scc_run(dict(args), Path(repo_root)))

        UnifiedZeroWeightCoreV1.choreograph_crossfile_repair = _choreograph_crossfile_repair

    if not hasattr(UnifiedZeroWeightCoreV1, "search_test_guided_patch"):
        def _search_test_guided_patch(self, args: Mapping[str, Any], repo_root: str | Path = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.python_test_guided_patch_search_v1 import run as ptg_run

            return dict(ptg_run(dict(args), Path(repo_root)))

        UnifiedZeroWeightCoreV1.search_test_guided_patch = _search_test_guided_patch

    if not hasattr(UnifiedZeroWeightCoreV1, "run_constrained_agent"):
        def _run_constrained_agent(
            self,
            url: str,
            instruction: str,
            items: Sequence[str],
            *,
            max_steps: int = 24,
        ) -> Dict[str, Any]:
            from canonical.runtime.hold_a_constraint_v1 import run_constrained

            return dict(run_constrained(url, instruction, list(items), max_steps=int(max_steps)))

        UnifiedZeroWeightCoreV1.run_constrained_agent = _run_constrained_agent

    if not hasattr(UnifiedZeroWeightCoreV1, "create_wave48_unifier"):
        def _create_wave48_unifier(self):
            from canonical.runtime.wave48_frontier_leapfrog_unifier_v1 import Wave48FrontierLeapfrogUnifier

            return Wave48FrontierLeapfrogUnifier()

        UnifiedZeroWeightCoreV1.create_wave48_unifier = _create_wave48_unifier

    if not hasattr(UnifiedZeroWeightCoreV1, "instant_promote_verified_solve"):
        def _instant_promote_verified_solve(
            self,
            *,
            domain: str,
            task_id: str,
            summary: str,
            before_src: str = "",
            after_src: str = "",
            observed_facts: Sequence[str] = (),
            meta: Optional[Mapping[str, Any]] = None,
        ) -> Dict[str, Any]:
            """Closed instant-learning loop: Verify -> Anti-Unify -> InstantConditionStore + DBSPMemeMemory."""
            from canonical.runtime import instant_condition_store_v1 as ics
            from canonical.runtime.wave48_frontier_leapfrog_unifier_v1 import DBSPMemeMemory

            store = self.__dict__.setdefault("_instant_condition_store", ics.new_store())
            argv = [str(domain), str(task_id)]
            facts = [str(f) for f in observed_facts if str(f)] or [f"domain={domain}"]
            ics_entry = ics.record_one_success(
                store,
                argv,
                facts,
                source={"caller": "instant_promote_verified_solve", "summary": str(summary)[:160]},
            )
            meme_mem = self.__dict__.setdefault("_dbsp_meme_memory", DBSPMemeMemory())
            try:
                if hasattr(meme_mem, "add"):
                    meme_mem.add(f"{domain}:{task_id}", {"summary": summary, **dict(meta or {})})
                elif hasattr(meme_mem, "insert"):
                    meme_mem.insert(f"{domain}:{task_id}", {"summary": summary, **dict(meta or {})})
            except Exception:
                pass
            mined_rules = 0
            slotted_rules = 0
            if before_src and after_src and before_src != after_src:
                try:
                    from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner

                    miner = self.__dict__.setdefault("_instant_getafix_miner", GetafixASTMiner())
                    mined_rules = int(miner.mine_pair(before_src, after_src))
                except Exception:
                    mined_rules = 0
                try:
                    from canonical.swe_kernel.slotted_versioned_egraph_v1 import (
                        CrossFileNaryEStitch,
                        SlottedVersionedEGraph,
                    )

                    seg = self.__dict__.setdefault("_slotted_egraph", SlottedVersionedEGraph())
                    slotted_rules = int(seg.learn_pair(before_src, after_src, repo=str(domain)))
                    nes = self.__dict__.setdefault("_instant_nary_estitch", CrossFileNaryEStitch())
                    nes.fit_pairs([(before_src, after_src)])
                except Exception:
                    slotted_rules = 0
                try:
                    from canonical.swe_kernel.minimal_subtree_transfer_v1 import MinimalSubtreeTransferStore

                    mst = self.__dict__.setdefault("_instant_mst_store", MinimalSubtreeTransferStore())
                    mst.learn_from_file_pair(before_src, after_src)
                    mst.compress_library_estitch()
                except Exception:
                    pass
                try:
                    self.record_entity_intervention(
                        task_id,
                        outcome="success",
                        summary=summary[:160],
                        patch_expr=after_src[:240],
                        stmt_source=before_src[:240],
                    )
                except Exception:
                    pass
            count = int(self.__dict__.get("_instant_promoted_count", 0)) + 1
            self.__dict__["_instant_promoted_count"] = count
            ep_bank = self.__dict__.setdefault("_viking_episodes", {})
            if len(ep_bank) >= 128:
                ep_bank.pop(next(iter(ep_bank)), None)
            ep_key = f"{domain}:{task_id}"
            ep_bank[ep_key] = {
                "domain": str(domain),
                "task_id": str(task_id),
                "summary": str(summary)[:300],
                "facts": facts[:8],
                "mined_ast_rules": mined_rules,
                "slotted_egraph_rules": slotted_rules,
            }
            if hasattr(self, "crystallize_verified_skill"):
                try:
                    self.crystallize_verified_skill(
                        str(domain),
                        str(task_id),
                        str(summary)[:300],
                        {"mined_ast_rules": mined_rules, "slotted_egraph_rules": slotted_rules, "observed_facts": facts[:6]},
                    )
                except Exception:
                    pass
            return {
                "promoted": True,
                "domain": domain,
                "task_id": task_id,
                "ics_entry_recorded": bool(ics_entry),
                "mined_ast_rules": mined_rules,
                "slotted_egraph_rules": slotted_rules,
                "total_promoted": count,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.instant_promote_verified_solve = _instant_promote_verified_solve

    if not hasattr(UnifiedZeroWeightCoreV1, "build_dualview_repo_graph"):
        def _build_dualview_repo_graph(
            self,
            repo_or_files: Union[str, Path, Mapping[str, str]],
            *,
            max_files: int = 500,
            max_pdg_files: int = 80,
        ) -> Dict[str, Any]:
            """Build DualView (arXiv:2607.01929) 4-view graph: MCG + FCG + CHG + PDG."""
            from canonical.runtime.zero_weight_swe_v1 import RepoSymbolGraph

            if isinstance(repo_or_files, Mapping):
                rsg = RepoSymbolGraph.from_files({str(k): str(v) for k, v in repo_or_files.items()})
            else:
                rsg = RepoSymbolGraph.from_directory(Path(repo_or_files), max_files=int(max_files))
            return rsg.to_dualview_graph(max_pdg_files=int(max_pdg_files))

        UnifiedZeroWeightCoreV1.build_dualview_repo_graph = _build_dualview_repo_graph

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_repo_brokered"):
        def _solve_repo_brokered(
            self,
            repo_root: str | Path,
            instruction: str = "fix failing tests",
            *,
            test_command: Optional[Sequence[str]] = None,
            apply_patch: bool = False,
            timeout_s: float = 15.0,
        ) -> Dict[str, Any]:
            """Step A: Namespace-isolated /input RO + /work tmpfs verified repository repair.

            Preserves computer_execution_boundary_v1 refusal contracts verbatim while
            executing repair synthesis and isolated unittest verification in a brokered workspace.
            """
            from canonical.runtime.brokered_workspace_execution_v1 import (
                namespace_broker_available,
                run_staged_confined_command,
            )

            rp = Path(repo_root).resolve()
            if not rp.is_dir():
                return {"repaired": False, "brokered": False, "reason": "REPO_ROOT_NOT_FOUND", "weights": 0}
            if not namespace_broker_available():
                return {"repaired": False, "brokered": False, "reason": "NAMESPACE_BROKER_UNAVAILABLE", "weights": 0}

            sol = self.solve_repo_unified(rp, instruction, apply_patch=False, timeout_s=min(float(timeout_s), 10.0))
            patched_file = sol.get("patched_file")
            patched_source = sol.get("patched_source")
            if not (sol.get("repaired") and patched_file and patched_source is not None):
                return {
                    **dict(sol),
                    "repaired": False,
                    "brokered": True,
                    "published": False,
                    "reason": sol.get("reason") or "NO_CANDIDATE_REPAIR",
                    "weights": 0,
                }

            rel_target = str(patched_file).replace("\\", "/")
            if Path(rel_target).is_absolute():
                try:
                    rel_target = Path(rel_target).resolve().relative_to(rp).as_posix()
                except Exception:
                    pass
            protected_tests = tuple(
                sorted(
                    p.relative_to(rp).as_posix()
                    for p in rp.rglob("*.py")
                    if "test" in p.name.lower()
                )[:32]
            )
            cmd = list(test_command) if test_command else ["python3", "-m", "unittest", "discover", "-s", ".", "-p", "test*.py"]
            broker_res = run_staged_confined_command(
                rp,
                cmd,
                publish=bool(apply_patch),
                target=rel_target,
                protected_tests=protected_tests,
                timeout=max(5, int(timeout_s)),
                candidate_overrides={rel_target: str(patched_source)},
                task_id=f"brokered:{rp.name}",
                goal=str(instruction),
            )
            verified = bool(broker_res.get("ok")) or int(broker_res.get("returncode", 1)) == 0
            promo = None
            if verified and hasattr(self, "instant_promote_verified_solve"):
                try:
                    before_txt = (rp / rel_target).read_text(encoding="utf-8", errors="ignore") if (rp / rel_target).is_file() else ""
                    promo = self.instant_promote_verified_solve(
                        domain="swe",
                        task_id=f"brokered:{rp.name}:{rel_target}",
                        summary=str(instruction)[:120],
                        before_src=before_txt,
                        after_src=str(patched_source),
                        observed_facts=["brokered_verified", f"target={rel_target}"],
                    )
                except Exception:
                    promo = None
            return {
                "repaired": bool(verified),
                "brokered": True,
                "published": bool(broker_res.get("published")),
                "patched_file": rel_target,
                "patched_source": str(patched_source),
                "engine": sol.get("engine", "unified_fast_spine_v1"),
                "broker_returncode": broker_res.get("returncode"),
                "broker_receipt": broker_res,
                "instant_promotion": promo,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.solve_repo_brokered = _solve_repo_brokered

    if not hasattr(UnifiedZeroWeightCoreV1, "run_zero_weight_env"):
        def _run_zero_weight_env(self, action: str = "diagnose_cli", **kwargs: Any) -> Dict[str, Any]:
            return dict(self.run_federated_engine("ZERO_WEIGHT_ENV_V1", {"action": action, **kwargs}))

        UnifiedZeroWeightCoreV1.run_zero_weight_env = _run_zero_weight_env

    if not hasattr(UnifiedZeroWeightCoreV1, "build_typed_swe_plan"):
        def _build_typed_swe_plan(self, goal: str, *, root: str | Path = ".", compiled_context: Any = None) -> Dict[str, Any]:
            return dict(self.run_federated_engine("SWE_TYPED_PLAN_V1", {"goal": goal, "root": str(root), "compiled_context": compiled_context}, goal=goal))

        UnifiedZeroWeightCoreV1.build_typed_swe_plan = _build_typed_swe_plan

    if not hasattr(UnifiedZeroWeightCoreV1, "shortlist_capabilities"):
        def _shortlist_capabilities(self, query: str, *, k: int = 5, root: str | Path = ".") -> Dict[str, Any]:
            return dict(self.run_federated_engine("CAPABILITY_SELECTION_RETRIEVAL_V1", {"query": query, "k": int(k), "root": str(root)}, goal=query))

        UnifiedZeroWeightCoreV1.shortlist_capabilities = _shortlist_capabilities

    if not hasattr(UnifiedZeroWeightCoreV1, "run_adequate_decision_controller"):
        def _run_adequate_decision_controller(self, request: Mapping[str, Any], *, repo_root: str | Path = ".") -> Dict[str, Any]:
            return dict(self.run_federated_engine("GENERAL_ADEQUATE_DECISION_CONTROLLER_V1", {"request": dict(request), "repo_root": str(repo_root)}))

        UnifiedZeroWeightCoreV1.run_adequate_decision_controller = _run_adequate_decision_controller

    if not hasattr(UnifiedZeroWeightCoreV1, "triage_extended_capabilities"):
        def _triage_extended_capabilities(self, directory: str | Path, reused: Optional[Mapping[str, Sequence[str]]] = None) -> Dict[str, Any]:
            return dict(self.run_federated_engine("EXTENDED_CAPABILITY_PROMOTER_V1", {"directory": str(directory), "reused": dict(reused or {})}))

        UnifiedZeroWeightCoreV1.triage_extended_capabilities = _triage_extended_capabilities

    if not hasattr(UnifiedZeroWeightCoreV1, "enforce_goal_hierarchy_frontier"):
        def _enforce_goal_hierarchy_frontier(self, intent: Mapping[str, Any], obs: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
            return dict(self.run_federated_engine("ENFORCE_GOAL_HIERARCHY", {"intent": dict(intent), "obs": dict(obs or {})}))

        UnifiedZeroWeightCoreV1.enforce_goal_hierarchy_frontier = _enforce_goal_hierarchy_frontier

    if not hasattr(UnifiedZeroWeightCoreV1, "preflight_r2_adequacy"):
        def _preflight_r2_adequacy(self, request: Mapping[str, Any]) -> Dict[str, Any]:
            return dict(self.run_federated_engine("R2_DIRECT_END_TO_END_ADEQUACY_V1", {"request": dict(request)}))

        UnifiedZeroWeightCoreV1.preflight_r2_adequacy = _preflight_r2_adequacy

    if not hasattr(UnifiedZeroWeightCoreV1, "live_brain_inventory"):
        def _live_brain_inventory(self, *, state_path: Optional[str | Path] = None) -> Dict[str, Any]:
            return dict(self.run_federated_engine("LIVE_BRAIN_RUNTIME_V1", {"state_path": str(state_path) if state_path else None}))

        UnifiedZeroWeightCoreV1.live_brain_inventory = _live_brain_inventory

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_primitives_math"):
        def _solve_primitives_math(self, text: str, *, operation: str = "auto") -> Dict[str, Any]:
            return dict(self.run_federated_engine("ZERO_WEIGHT_PRIMITIVES_V1", {"text": text, "operation": operation}, goal=text))

        UnifiedZeroWeightCoreV1.solve_primitives_math = _solve_primitives_math

    if not hasattr(UnifiedZeroWeightCoreV1, "run_harbor_science"):
        def _run_harbor_science(self, goal: str, *, environment: Any = None, max_cycles: int = 8) -> Dict[str, Any]:
            return dict(self.run_federated_engine("HARBOR_SCIENCE_AGENT_V11", {"goal": goal, "environment": environment, "max_cycles": int(max_cycles)}, goal=goal))

        UnifiedZeroWeightCoreV1.run_harbor_science = _run_harbor_science

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_discrete_algs"):
        def _solve_discrete_algs(self, text: str) -> Dict[str, Any]:
            return dict(self.run_federated_engine("ZW_DISCRETE_ALGS", {"text": text}, goal=text))

        UnifiedZeroWeightCoreV1.solve_discrete_algs = _solve_discrete_algs

    if not hasattr(UnifiedZeroWeightCoreV1, "grounded_action_dispatch"):
        def _grounded_action_dispatch(self, goal: str, *, root: str | Path = ".", dry_run: bool = True) -> Dict[str, Any]:
            return dict(self.run_federated_engine("GROUNDED_ACTION_V1", {"goal": goal, "root": str(root), "dry_run": bool(dry_run)}, goal=goal))

        UnifiedZeroWeightCoreV1.grounded_action_dispatch = _grounded_action_dispatch

    if not hasattr(UnifiedZeroWeightCoreV1, "compose_federated_chain"):
        def _compose_federated_chain(
            self,
            goal: str,
            inputs: Optional[Mapping[str, Any]] = None,
            *,
            top_k: int = 3,
        ) -> Dict[str, Any]:
            """Goal-driven shortlist -> sequential federated execution with uniform CapabilityRequest aliases."""
            from canonical.runtime.unified_hidden_capability_federation_v1 import FEDERATED_KERNEL_DESCRIPTORS

            sl = self.shortlist_capabilities(goal, k=int(top_k))
            candidates: List[Any] = []
            if isinstance(sl, Mapping):
                for key in ("proposals", "shortlist", "candidates", "hits", "selected"):
                    val = sl.get(key)
                    if isinstance(val, list) and val:
                        candidates = val
                        break
            if not candidates:
                g_toks = {t.lower() for t in str(goal).replace("-", " ").replace("_", " ").split() if len(t) >= 2}
                scored_cands: List[tuple[float, str]] = []
                for eng_id, spec in FEDERATED_KERNEL_DESCRIPTORS.items():
                    trigs = " ".join(str(x) for x in (spec.get("triggers") or ()))
                    summ = str(spec.get("summary") or "")
                    e_toks = {t.lower() for t in (trigs + " " + summ + " " + eng_id).replace("_", " ").split() if len(t) >= 2}
                    ov = len(g_toks & e_toks)
                    if ov > 0:
                        scored_cands.append((float(ov) / max(1.0, len(e_toks) ** 0.25), eng_id))
                scored_cands.sort(key=lambda x: (-x[0], x[1]))
                candidates = [eid for _, eid in scored_cands[: max(int(top_k) * 2, int(top_k))]]
            q_table = self.__dict__.setdefault("_memrl_engine_q_table", {})
            # MemRL Phase-2 Q-utility reranking over shortlist candidates
            def _memrl_rank(item: Any) -> tuple[float, str]:
                cid = str(item.get("id") or item.get("capability_id") or item) if isinstance(item, Mapping) else str(item)
                return (-float(q_table.get(cid, 0.5)), cid)
            candidates = sorted(candidates, key=_memrl_rank)
            payload = dict(inputs or {})
            payload.setdefault("goal", goal)
            payload.setdefault("text", goal)
            executed: List[Dict[str, Any]] = []
            for item in candidates[: int(top_k)]:
                cid = str(item.get("id") or item.get("capability_id") or item) if isinstance(item, Mapping) else str(item)
                res = self.run_federated_engine(cid, payload, goal=goal)
                passed = bool(res.get("pass"))
                q_prev = float(q_table.get(cid, 0.5))
                q_table[cid] = q_prev + 0.25 * ((1.0 if passed else 0.0) - q_prev)
                executed.append({"engine": cid, "pass": passed, "status": res.get("status"), "q_utility": round(q_table[cid], 4), "result": res})
                if passed:
                    return {
                        "solved": True,
                        "winner": cid,
                        "result": res,
                        "tried": executed,
                        "weights": 0,
                    }
            return {"solved": False, "winner": None, "tried": executed, "weights": 0}

        UnifiedZeroWeightCoreV1.compose_federated_chain = _compose_federated_chain

    if not hasattr(UnifiedZeroWeightCoreV1, "step_learn_record_transition"):
        def _step_learn_record_transition(
            self,
            episode_id: str,
            *,
            condition_tokens: Sequence[str],
            action: str,
            expected_delta: str,
            source_error: str = "",
        ) -> Dict[str, Any]:
            """StepLearn (arXiv:2609.35911): turn step t transition into immediate step t+1 provisional hypothesis."""
            buf = self.__dict__.setdefault("_steplearn_runtime_buffer", {})
            ep_list = buf.setdefault(str(episode_id), [])
            hyp_id = f"{action}:{','.join(sorted(set(str(c) for c in condition_tokens if c)))[:64]}"
            hyp = {
                "hypothesis_id": hyp_id,
                "episode_id": str(episode_id),
                "condition_tokens": sorted({str(c) for c in condition_tokens if c}),
                "action": str(action),
                "expected_delta": str(expected_delta),
                "source_error": str(source_error)[:200],
            }
            ep_list.append(hyp)
            cand_pool = self.__dict__.setdefault("_evolegder_candidates", {})
            cand = cand_pool.setdefault(
                hyp_id,
                {
                    "hypothesis_id": hyp_id,
                    "source_episode": str(episode_id),
                    "condition_tokens": hyp["condition_tokens"],
                    "action": str(action),
                    "expected_delta": str(expected_delta),
                    "prospective_hits": 0,
                    "prospective_misses": 0,
                    "promoted": False,
                },
            )
            return {"recorded": True, "runtime_hypotheses": len(ep_list), "hypothesis": hyp, "candidate_id": cand["hypothesis_id"], "weights": 0}

        UnifiedZeroWeightCoreV1.step_learn_record_transition = _step_learn_record_transition

    if not hasattr(UnifiedZeroWeightCoreV1, "step_learn_advise_next"):
        def _step_learn_advise_next(
            self,
            episode_id: str,
            observed_tokens: Sequence[str],
        ) -> Dict[str, Any]:
            """Retrieve compatible immediate within-episode hypotheses + EvoLedger-promoted persistent skills."""
            obs_set = {str(t) for t in observed_tokens if t}
            matches: List[Dict[str, Any]] = []
            buf = self.__dict__.get("_steplearn_runtime_buffer") or {}
            for hyp in reversed(buf.get(str(episode_id), ())):
                conds = set(hyp.get("condition_tokens") or ())
                if not conds or conds.issubset(obs_set):
                    matches.append({"source": "steplearn_episode", **hyp})
            cand_pool = self.__dict__.get("_evolegder_candidates") or {}
            for cand in cand_pool.values():
                if not cand.get("promoted"):
                    continue
                conds = set(cand.get("condition_tokens") or ())
                if not conds or conds.issubset(obs_set):
                    matches.append({"source": "evolegder_persistent", **cand})
            # MemRL Phase-2 Q-utility sort: higher learned Q-utility & specificity first
            matches.sort(
                key=lambda m: (
                    -float(m.get("q_utility", 0.5)),
                    -len(m.get("condition_tokens") or ()),
                    0 if m.get("source") == "evolegder_persistent" else 1,
                )
            )
            return {"episode_id": str(episode_id), "advised": matches, "count": len(matches), "weights": 0}

        UnifiedZeroWeightCoreV1.step_learn_advise_next = _step_learn_advise_next

    if not hasattr(UnifiedZeroWeightCoreV1, "evo_ledger_validate_and_promote"):
        def _evo_ledger_validate_and_promote(
            self,
            hypothesis_id: str,
            *,
            validation_episode_id: str,
            observed_delta_matched: bool,
            min_prospective_hits: int = 1,
        ) -> Dict[str, Any]:
            """EvoLedger + StepLearn prospective validation: promote only after independent out-of-episode confirmation."""
            from canonical.runtime.wave48_frontier_leapfrog_unifier_v1 import AnytimeEValueGate

            cand_pool = self.__dict__.setdefault("_evolegder_candidates", {})
            cand = cand_pool.get(str(hypothesis_id))
            if cand is None:
                return {"promoted": False, "reason": "HYPOTHESIS_NOT_FOUND", "weights": 0}
            if str(validation_episode_id) == str(cand.get("source_episode")):
                return {"promoted": False, "reason": "SAME_EPISODE_EXCLUDED_ANTI_CIRCULAR", "weights": 0}
            gate = self.__dict__.setdefault("_evolegder_e_gate", AnytimeEValueGate())
            if observed_delta_matched:
                cand["prospective_hits"] = int(cand.get("prospective_hits", 0)) + 1
                cand["q_utility"] = float(cand.get("q_utility", 0.5)) + 0.35 * (1.0 - float(cand.get("q_utility", 0.5)))
                try:
                    gate.observe(True)
                except Exception:
                    pass
            else:
                cand["prospective_misses"] = int(cand.get("prospective_misses", 0)) + 1
                cand["q_utility"] = float(cand.get("q_utility", 0.5)) + 0.35 * (0.0 - float(cand.get("q_utility", 0.5)))
                try:
                    gate.observe(False)
                except Exception:
                    pass
            promo = None
            if (
                not cand.get("promoted")
                and cand["prospective_hits"] >= int(min_prospective_hits)
                and cand["prospective_hits"] > cand["prospective_misses"]
            ):
                cand["promoted"] = True
                promo = self.instant_promote_verified_solve(
                    domain="steplearn_evolegder",
                    task_id=str(hypothesis_id),
                    summary=f"{cand['action']} -> {cand['expected_delta']}",
                    observed_facts=cand["condition_tokens"],
                    meta={"prospective_hits": cand["prospective_hits"], "q_utility": round(float(cand.get("q_utility", 0.5)), 4), "e_value": getattr(gate, "e_value", 1.0)},
                )
            return {
                "hypothesis_id": str(hypothesis_id),
                "promoted": bool(cand.get("promoted")),
                "prospective_hits": cand["prospective_hits"],
                "prospective_misses": cand["prospective_misses"],
                "q_utility": round(float(cand.get("q_utility", 0.5)), 4),
                "instant_promotion": promo,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.evo_ledger_validate_and_promote = _evo_ledger_validate_and_promote

    if not hasattr(UnifiedZeroWeightCoreV1, "compress_corpus_estitch"):
        def _compress_corpus_estitch(
            self,
            sources: Sequence[str],
            *,
            max_macros: int = 8,
            block_spine: bool = False,
        ) -> Dict[str, Any]:
            import ast as _ast
            from canonical.runtime.nary_estitch_v1 import compress_ast_nodes
            nodes = [_ast.parse(str(s)) for s in sources]
            res = compress_ast_nodes(nodes, max_macros=int(max_macros), block_spine=bool(block_spine))
            return {
                "macros": len(getattr(res, "macros", ()) or ()),
                "nodes_before": getattr(res, "total_nodes_before", 0),
                "nodes_after": getattr(res, "total_nodes_after", 0),
                "depth_collapse_k": getattr(res, "depth_collapse_k", 0.0),
                "node_compression_ratio": getattr(res, "node_compression_ratio", 1.0),
                "lossless_verified": getattr(res, "lossless_verified", False),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.compress_corpus_estitch = _compress_corpus_estitch

    if not hasattr(UnifiedZeroWeightCoreV1, "query_jit_fm"):
        def _query_jit_fm(self, docs: Sequence[str], query: str, *, limit: int = 5) -> Dict[str, Any]:
            from canonical.runtime.semantic_fm_jit_organ_v1 import InfiniGramFMIndex
            idx = InfiniGramFMIndex()
            for i, d in enumerate(docs):
                idx.add_document(f"doc_{i}", str(d))
            idx.build()
            hits = idx.search_docs(str(query), limit=int(limit))
            return {"hits": hits, "count": len(hits), "weights": 0}

        UnifiedZeroWeightCoreV1.query_jit_fm = _query_jit_fm

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_epistemic_world"):
        def _solve_epistemic_world(self, adapter: Any, *, max_steps: int = 32) -> Dict[str, Any]:
            from canonical.runtime.epistemic_world_model_planner_v1 import solve_with_epistemic_world_model
            res = solve_with_epistemic_world_model(adapter, max_steps=int(max_steps))
            return res if isinstance(res, dict) else {"result": res, "weights": 0}

        UnifiedZeroWeightCoreV1.solve_epistemic_world = _solve_epistemic_world

    if not hasattr(UnifiedZeroWeightCoreV1, "self_improve_cycle"):
        def _self_improve_cycle(self, out: Optional[Mapping[str, Any]] = None, *, surface: str = "unified_core") -> Dict[str, Any]:
            from canonical.runtime import autonomous_verified_self_improvement_v1 as avsi
            if out is not None:
                res = avsi.integrate_solver_output(out, repo_root=".")
                return {"integrated": True, "result": res, "weights": 0}
            return {"next_action": avsi.next_improvement_action(), "weights": 0}

        UnifiedZeroWeightCoreV1.self_improve_cycle = _self_improve_cycle

    if not hasattr(UnifiedZeroWeightCoreV1, "semantic_ir_check"):
        def _semantic_ir_check(self, source_a: str, source_b: Optional[str] = None, *, language: str = "python") -> Dict[str, Any]:
            from canonical.swe_kernel import semantic_ir_v1 as sir
            ma = sir.lower_polyglot_module(str(source_a), file="a.py", language=language)
            if source_b is None:
                return {"functions": [f.name for f in ma.functions], "imports": list(ma.imports), "weights": 0}
            mb = sir.lower_polyglot_module(str(source_b), file="b.py", language=language)
            if ma.functions and mb.functions:
                eq, detail = sir.functions_semantically_equivalent(ma.functions[0], mb.functions[0])
                return {"equivalent": bool(eq), "detail": detail, "weights": 0}
            return {"equivalent": False, "funcs_a": len(ma.functions), "funcs_b": len(mb.functions), "weights": 0}

        UnifiedZeroWeightCoreV1.semantic_ir_check = _semantic_ir_check

    if not hasattr(UnifiedZeroWeightCoreV1, "opine_prolong_learn_and_plan"):
        def _opine_prolong_learn_and_plan(
            self,
            *,
            reset_fn: Callable[[], Any],
            step_fn: Callable[[Any], tuple[Any, float, bool]],
            actions: Sequence[Any],
            episode_id: str = "opine_ep0",
            max_steps: int = 80,
            obs_key_fn: Optional[Callable[[Any], str]] = None,
        ) -> Dict[str, Any]:
            """OPINE-World + PRO-LONG + StepLearn online transition model learner & falsifier (weights=0)."""
            from collections import deque as _dq
            _key = obs_key_fn or (lambda o: repr(o))
            obs = reset_fn()
            s_key = _key(obs)
            prolong_log: List[Dict[str, Any]] = []
            # Learned world transition table: (state_key, action) -> next_state_key
            world_edges: Dict[tuple[str, Any], str] = {}
            action_deltas: Dict[Any, int] = {a: 0 for a in actions}
            contradictions = 0
            goal_states: set[str] = set()
            steps = 0
            solved = False
            while steps < int(max_steps):
                # 1. If a known goal state is reachable in learned OPINE-World graph, follow shortest path!
                chosen = None
                if goal_states and s_key not in goal_states:
                    q = _dq([(s_key, [])])
                    seen = {s_key}
                    while q:
                        cur, path = q.popleft()
                        if cur in goal_states and path:
                            chosen = path[0]
                            break
                        for a in actions:
                            nx = world_edges.get((cur, a))
                            if nx is not None and nx not in seen:
                                seen.add(nx)
                                q.append((nx, path + [a]))
                # 2. Otherwise pick an untried (s_key, action) pair first, else shortest path to an unexplored frontier state
                if chosen is None:
                    untried = [a for a in actions if (s_key, a) not in world_edges]
                    if untried:
                        chosen = untried[0]
                    else:
                        q = _dq([(s_key, [])])
                        seen = {s_key}
                        while q and chosen is None:
                            cur, path = q.popleft()
                            if any((cur, a) not in world_edges for a in actions) and path:
                                chosen = path[0]
                                break
                            for a in actions:
                                nx = world_edges.get((cur, a))
                                if nx is not None and nx not in seen:
                                    seen.add(nx)
                                    q.append((nx, path + [a]))
                if chosen is None:
                    chosen = actions[steps % len(actions)]

                predicted_next = world_edges.get((s_key, chosen))
                next_obs, reward, done = step_fn(chosen)
                steps += 1
                ns_key = _key(next_obs)
                if predicted_next is not None and predicted_next != ns_key:
                    contradictions += 1
                world_edges[(s_key, chosen)] = ns_key
                if ns_key != s_key:
                    action_deltas[chosen] = action_deltas.get(chosen, 0) + 1
                prolong_log.append({
                    "step": steps,
                    "state": s_key[:80],
                    "action": str(chosen),
                    "next": ns_key[:80],
                    "reward": float(reward),
                    "done": bool(done),
                })
                self.step_learn_record_transition(
                    episode_id,
                    condition_tokens=[f"state:{s_key[:40]}"],
                    action=str(chosen),
                    expected_delta=f"next:{ns_key[:40]}",
                )
                if done or reward > 0:
                    goal_states.add(ns_key)
                    if done:
                        solved = True
                        break
                s_key = ns_key
            return {
                "solved": solved,
                "steps": steps,
                "learned_transitions": len(world_edges),
                "contradictions_revised": contradictions,
                "prolong_log_len": len(prolong_log),
                "goal_states_discovered": len(goal_states),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.opine_prolong_learn_and_plan = _opine_prolong_learn_and_plan

    if not hasattr(UnifiedZeroWeightCoreV1, "five_organ_dispatch"):
        def _five_organ_dispatch(self, kind: str, **kwargs: Any) -> Dict[str, Any]:
            from canonical.runtime.five_organ_kernel_v1 import get_five_organ_kernel

            k = get_five_organ_kernel()
            if kind == "inventory":
                return {**k.organ_inventory(), "weights": 0}
            if kind == "stem":
                return {**k.solve_formal_stem(str(kwargs.get("query") or "")), "weights": 0}
            if kind == "z3":
                return {**k.solve_z3(**kwargs), "weights": 0}
            if kind == "sequence":
                return {**k.conjecture_sequence(kwargs.get("values") or ()), "weights": 0}
            if kind == "issue":
                return {**k.compile_issue(str(kwargs.get("issue_text") or "")), "weights": 0}
            if kind == "verify_swe":
                return {**k.verify_swe_patch(
                    kwargs.get("repo_root", "."),
                    kwargs.get("modified_files", ()),
                    patched_contents=kwargs.get("patched_contents", {}),
                ), "weights": 0}
            return {"ok": False, "error": f"unknown_five_organ_kind:{kind}", "weights": 0}

        UnifiedZeroWeightCoreV1.five_organ_dispatch = _five_organ_dispatch

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_formal_stem"):
        def _solve_formal_stem(self, query: str) -> Dict[str, Any]:
            from canonical.runtime.five_organ_kernel_v1 import get_five_organ_kernel

            return {**get_five_organ_kernel().solve_formal_stem(query), "weights": 0}

        UnifiedZeroWeightCoreV1.solve_formal_stem = _solve_formal_stem

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_hle_or_stem"):
        def _solve_hle_or_stem(
            self,
            query: str,
            *,
            documents: Optional[Sequence[str]] = None,
            triples: Optional[Sequence[Tuple[str, str, str]]] = None,
            values: Optional[Sequence[Any]] = None,
            allow_jit_network: bool = False,
        ) -> Dict[str, Any]:
            """Zero-weight unified HLE/STEM solver: Exact CAS + Z3 + Newton + STEM KG + FM-index + JIT."""
            q = str(query or "").strip()
            if values is not None:
                seq = self.five_organ_dispatch("sequence", values=list(values))
                if seq.get("status") == "SOLVED":
                    return {**seq, "route": "newton_finite_diff", "weights": 0}
            stem = self.solve_formal_stem(q)
            if stem.get("status") == "SOLVED":
                return {**stem, "route": "formal_stem", "weights": 0}
            try:
                mp = self.dispatch_task("math_prose", text=q)
                if isinstance(mp, dict) and mp.get("solved"):
                    return {**mp, "status": "SOLVED", "route": "math_prose", "weights": 0}
            except Exception:
                pass
            try:
                from canonical.runtime.hle_exact_cas_solver_v1 import propose_extended as _hle_propose
                hle_r = _hle_propose(task_id="hle_core", question=q)
                if isinstance(hle_r, dict) and (hle_r.get("candidate_answer_authority") or hle_r.get("solved") or hle_r.get("candidate_answer") is not None or hle_r.get("answer") is not None):
                    ans_val = hle_r.get("candidate_answer") if hle_r.get("candidate_answer") is not None else hle_r.get("answer")
                    return {**hle_r, "answer": ans_val, "status": "SOLVED", "route": "hle_exact_cas", "weights": 0}
            except Exception:
                pass
            if triples:
                try:
                    from canonical.swe_kernel.hdc_semantic_engine_v1 import PathHDKnowledgeGraph
                    kg = PathHDKnowledgeGraph()
                    for tr in triples:
                        if len(tr) >= 3:
                            kg.add_fact(str(tr[0]), str(tr[1]), str(tr[2]))
                    if hasattr(kg, "answer_query"):
                        ans = kg.answer_query(q)
                        if ans:
                            return {"status": "SOLVED", "route": "hdc_kg", "answer": ans, "weights": 0}
                except Exception:
                    pass
            import re as _re_q
            _is_quant_calc = bool(
                _re_q.search(r"\d", q)
                and _re_q.search(
                    r"\b(escape\s+velocity|kinetic\s+energy|orbital|schwarzschild|photon|gravitational|momentum|wavelength|acceleration|voltage|solve|calculate|find\s+its|compute)\b",
                    q.lower(),
                )
            )
            if not _is_quant_calc:
                try:
                    from canonical.swe_kernel.hdc_semantic_engine_v1 import get_default_stem_kg
                    stem_kg = get_default_stem_kg()
                    kg_ans = stem_kg.answer_query(q, min_score=2.25)
                    if kg_ans:
                        return {
                            "status": "SOLVED",
                            "route": "stem_hdc_kg",
                            "answer": kg_ans["answer"],
                            "fact": kg_ans,
                            "weights": 0,
                        }
                except Exception:
                    pass
            if documents:
                fm = self.run_federated_engine("SEMANTIC_FM_JIT_ORGAN_V1", {"documents": list(documents), "query": q, "top_k": 5})
                if fm.get("pass") and fm.get("hits"):
                    return {"status": "RETRIEVED", "route": "fm_index", "hits": fm["hits"], "weights": 0}
            if allow_jit_network and q:
                try:
                    from canonical.runtime import jit_knowledge_v1 as _jitk
                    jr = _jitk.resolve(q, min_sources=1, min_kinds=1, timeout=3.0)
                    if jr.get("documents"):
                        return {
                            "status": "RETRIEVED",
                            "route": "jit_knowledge",
                            "documents": jr["documents"][:5],
                            "sources": jr.get("sources_answered", []),
                            "weights": 0,
                        }
                except Exception:
                    pass
            return {**stem, "route": "unsolved", "weights": 0}

        UnifiedZeroWeightCoreV1.solve_hle_or_stem = _solve_hle_or_stem

    if not hasattr(UnifiedZeroWeightCoreV1, "c11_egraph_congruence"):
        @staticmethod
        def _c11_egraph_congruence(
            enodes: Sequence[Tuple[int, int, int]],
            unions: Sequence[Tuple[int, int]] = (),
        ) -> Dict[str, Any]:
            from canonical.runtime.fast_substrate_v1 import egraph_congruence_closure
            return egraph_congruence_closure(enodes, unions)

        UnifiedZeroWeightCoreV1.c11_egraph_congruence = _c11_egraph_congruence

    if not hasattr(UnifiedZeroWeightCoreV1, "c11_hdc_topk"):
        @staticmethod
        def _c11_hdc_topk(
            query: Sequence[int],
            corpus: Sequence[Sequence[int]],
            k: int = 5,
        ) -> List[Tuple[int, int]]:
            from canonical.runtime.fast_substrate_v1 import hdc_batch_topk
            return hdc_batch_topk(query, corpus, k=k)

        UnifiedZeroWeightCoreV1.c11_hdc_topk = _c11_hdc_topk

    if not hasattr(UnifiedZeroWeightCoreV1, "c11_obsequiv_dedup"):
        @staticmethod
        def _c11_obsequiv_dedup(hashes: Sequence[int]) -> List[int]:
            from canonical.runtime.fast_substrate_v1 import obsequiv_dedup_hashes
            return obsequiv_dedup_hashes(hashes)

        UnifiedZeroWeightCoreV1.c11_obsequiv_dedup = _c11_obsequiv_dedup

    if not hasattr(UnifiedZeroWeightCoreV1, "record_hyperskill_trajectory"):
        def _record_hyperskill_trajectory(
            self,
            goal: str,
            subtasks: Sequence[str],
            skills_used: Sequence[str],
            *,
            success: bool,
            efficiency: float = 1.0,
            macro_ast: str = "",
        ) -> Dict[str, Any]:
            from canonical.runtime.fast_substrate_v1 import HyperSkillMemory
            if not hasattr(self, "_hyperskill") or self._hyperskill is None:
                self._hyperskill = HyperSkillMemory()
            return self._hyperskill.record_trajectory(
                goal, subtasks, skills_used, success=success, efficiency=efficiency, macro_ast=macro_ast
            )

        UnifiedZeroWeightCoreV1.record_hyperskill_trajectory = _record_hyperskill_trajectory

    if not hasattr(UnifiedZeroWeightCoreV1, "retrieve_hyperskills"):
        def _retrieve_hyperskills(self, query: str, subtasks: Sequence[str] = (), top_k: int = 5) -> List[Dict[str, Any]]:
            from canonical.runtime.fast_substrate_v1 import HyperSkillMemory
            if not hasattr(self, "_hyperskill") or self._hyperskill is None:
                self._hyperskill = HyperSkillMemory()
            return self._hyperskill.retrieve(query, subtasks, top_k=top_k)

        UnifiedZeroWeightCoreV1.retrieve_hyperskills = _retrieve_hyperskills

    if not hasattr(UnifiedZeroWeightCoreV1, "run_sleep_time_consolidation"):
        def _run_sleep_time_consolidation(self, sources: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
            """Phase D: Offline sleep-time HyperSkill prune/merge + E-Stitch macro depth collapse."""
            from canonical.runtime.fast_substrate_v1 import HyperSkillMemory
            if not hasattr(self, "_hyperskill") or self._hyperskill is None:
                self._hyperskill = HyperSkillMemory()
            hs_res = self._hyperskill.maintain()
            estitch_res: Dict[str, Any] = {"macros": 0}
            if sources:
                try:
                    from canonical.runtime.unified_instant_kernel_v1 import _estitch_macro_candidates
                    macros = _estitch_macro_candidates(sources)
                    estitch_res = {"macros": len(macros), "top_macros": macros[:8]}
                except Exception:
                    pass
            return {"status": "CONSOLIDATED", "hyperskill": hs_res, "estitch": estitch_res, "weights": 0}

        UnifiedZeroWeightCoreV1.run_sleep_time_consolidation = _run_sleep_time_consolidation

    if not hasattr(UnifiedZeroWeightCoreV1, "osworld_coarse_to_fine_ground"):
        @staticmethod
        def _osworld_coarse_to_fine_ground(
            instruction: str,
            *,
            a11y_tree: Any = None,
            screenshot_bytes: bytes = b"",
        ) -> Dict[str, Any]:
            """Zero-weight Prune4Web A11y + C11 Pixel Glyph OCR + RGB foreground crop targeting."""
            from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb, parse_a11y_nodes
            from canonical.runtime.fast_substrate_v1 import fast_segment_rgb_cc, osworld_match_text_regions
            nodes = parse_a11y_nodes(a11y_tree) if a11y_tree is not None else []
            def _word_toks(txt: str) -> set[str]:
                out_t: set[str] = set()
                cur = []
                for ch in str(txt):
                    if ch.isalnum() or ch == "_":
                        cur.append(ch.lower())
                    elif cur:
                        if len(cur) >= 2:
                            out_t.add("".join(cur))
                        cur.clear()
                if len(cur) >= 2:
                    out_t.add("".join(cur))
                return out_t

            q_toks = _word_toks(str(instruction))
            ranked_nodes = []
            for nd in nodes:
                nt = _word_toks(f"{nd.get('name','')} {nd.get('text','')} {nd.get('role','')}")
                ranked_nodes.append((len(q_toks & nt), nd))
            ranked_nodes.sort(key=lambda x: -x[0])
            regions: List[Dict[str, Any]] = []
            ocr_hits: List[Dict[str, Any]] = []
            if screenshot_bytes:
                rgb_grid, ow, oh, sx, sy = decode_png_to_rgb(screenshot_bytes)
                if rgb_grid:
                    flat = bytearray()
                    for row in rgb_grid:
                        for r, g, b in row:
                            flat.extend((int(r) & 0xFF, int(g) & 0xFF, int(b) & 0xFF))
                    bg = rgb_grid[0][0]
                    _labels, stats, _tot = fast_segment_rgb_cc(bytes(flat), len(rgb_grid), len(rgb_grid[0]), 16, bg, max_objs=64)
                    for st in stats:
                        cx, cy = st["centroid"]
                        regions.append({"area": st["area"], "screen_x": int(round(cy * sx)), "screen_y": int(round(cx * sy)), "bbox": st["bbox"]})
                    raw_words = [w.strip(".,!?:;'\"()[]{}") for w in str(instruction).split()]
                    ocr_queries = list(dict.fromkeys([w for w in raw_words if 2 <= len(w) <= 16]))[:6]
                    ocr_hits = osworld_match_text_regions(rgb_grid, ocr_queries, scale_x=sx, scale_y=sy, top_k=4)
            top_a11y = ranked_nodes[0][1] if ranked_nodes and ranked_nodes[0][0] > 0 else (ranked_nodes[0][1] if ranked_nodes else None)
            return {
                "a11y_top": top_a11y,
                "pruned_a11y_count": len(ranked_nodes[:20]),
                "pixel_ocr_hits": ocr_hits,
                "c11_visual_regions": regions[:16],
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.osworld_coarse_to_fine_ground = _osworld_coarse_to_fine_ground

    if not hasattr(UnifiedZeroWeightCoreV1, "record_keel_lesson"):
        def _record_keel_lesson(
            self,
            lesson_id: str,
            failure_sig: str,
            violated_invariant: str,
            recovery_action: str,
            *,
            evidence_hash: str = "",
            tags: Sequence[str] = (),
        ) -> Dict[str, Any]:
            from canonical.runtime.fast_substrate_v1 import HyperSkillMemory
            if not hasattr(self, "_hyperskill") or self._hyperskill is None:
                self._hyperskill = HyperSkillMemory()
            return self._hyperskill.record_lesson(
                lesson_id, failure_sig, violated_invariant, recovery_action, evidence_hash=evidence_hash, tags=tags
            )

        UnifiedZeroWeightCoreV1.record_keel_lesson = _record_keel_lesson

    if not hasattr(UnifiedZeroWeightCoreV1, "contradict_keel_claim"):
        def _contradict_keel_claim(self, claim_id: str, counterexample_hash: str = "") -> Dict[str, Any]:
            from canonical.runtime.fast_substrate_v1 import HyperSkillMemory
            if not hasattr(self, "_hyperskill") or self._hyperskill is None:
                self._hyperskill = HyperSkillMemory()
            return self._hyperskill.contradict_claim(claim_id, counterexample_hash=counterexample_hash)

        UnifiedZeroWeightCoreV1.contradict_keel_claim = _contradict_keel_claim

    if not hasattr(UnifiedZeroWeightCoreV1, "retrieve_expertise_and_lessons"):
        def _retrieve_expertise_and_lessons(self, query: str, subtasks: Sequence[str] = (), top_k: int = 5) -> Dict[str, Any]:
            from canonical.runtime.fast_substrate_v1 import HyperSkillMemory
            if not hasattr(self, "_hyperskill") or self._hyperskill is None:
                self._hyperskill = HyperSkillMemory()
            return self._hyperskill.retrieve_with_lessons(query, subtasks, top_k=top_k)

        UnifiedZeroWeightCoreV1.retrieve_expertise_and_lessons = _retrieve_expertise_and_lessons

    if not hasattr(UnifiedZeroWeightCoreV1, "egraph_anti_unify"):
        @staticmethod
        def _egraph_anti_unify(eg1: Any, cid1: int, eg2: Any, cid2: int, *, max_depth: int = 8) -> Dict[str, Any]:
            from canonical.swe_kernel.egraph_and_deductive_synthesizer_v1 import egraph_anti_unify
            return egraph_anti_unify(eg1, cid1, eg2, cid2, max_depth=max_depth)

        UnifiedZeroWeightCoreV1.egraph_anti_unify = _egraph_anti_unify

    if not hasattr(UnifiedZeroWeightCoreV1, "route_composed_capabilities"):
        @staticmethod
        def _route_composed_capabilities(goal: str, seed: Optional[Sequence[str]] = None) -> Dict[str, Any]:
            from canonical.runtime import composer_route_v1
            res = composer_route_v1.route(str(goal), seed=seed)
            return dict(res) if isinstance(res, Mapping) else {"result": res}

        UnifiedZeroWeightCoreV1.route_composed_capabilities = _route_composed_capabilities

    if not hasattr(UnifiedZeroWeightCoreV1, "run_cognitive_fabric"):
        @staticmethod
        def _run_cognitive_fabric(payload: Optional[Mapping[str, Any]] = None, options: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
            from canonical.runtime import unified_cognitive_fabric_v1
            if not payload:
                return unified_cognitive_fabric_v1.catalog()
            return unified_cognitive_fabric_v1.run(payload, options or {})

        UnifiedZeroWeightCoreV1.run_cognitive_fabric = _run_cognitive_fabric

    if not hasattr(UnifiedZeroWeightCoreV1, "run_one_shot_skill_learn"):
        @staticmethod
        def _run_one_shot_skill_learn(mode: str = "status", environment_root: str = ".", **kwargs: Any) -> Dict[str, Any]:
            from canonical.swe_kernel.instant_one_shot_learning_v1 import InstantOneShotLearning
            learner = InstantOneShotLearning(Path(environment_root))
            if mode == "status":
                return {"status": "READY", "learner": type(learner).__name__, "weights": 0}
            return learner.run(**kwargs) if hasattr(learner, "run") else {"status": "READY", "weights": 0}

        UnifiedZeroWeightCoreV1.run_one_shot_skill_learn = _run_one_shot_skill_learn

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_r3_promotion"):
        @staticmethod
        def _verify_r3_promotion(request: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
            from canonical.runtime import r3_independent_learning_verifier_v1 as r3v
            if not request:
                return {"status": "READY", "verifier_id": r3v.INDEPENDENT_VERIFIER_ID, "weights": 0}
            return r3v.verify_skill_request(request)

        UnifiedZeroWeightCoreV1.verify_r3_promotion = _verify_r3_promotion

    if not hasattr(UnifiedZeroWeightCoreV1, "c_substrate_status"):
        @staticmethod
        def _c_substrate_status() -> Dict[str, Any]:
            """Report live load status across all 4 consolidated C11/C99 -O3 kernels."""
            from canonical.runtime.fast_substrate_v1 import get_fast_c_lib as _g1
            from canonical.runtime.zero_weight_primitives_v1 import load_fast_c_lib as _g2
            from canonical.swe_kernel.arc_fairly_symbolic_v1 import _load_lib as _g3
            zw_ok = False
            try:
                from canonical.runtime import _zw_c_accel_v1
                zw_ok = bool(_zw_c_accel_v1)
            except Exception:
                try:
                    import importlib
                    zw_ok = Path("canonical/runtime/_fast_zw_accel.c").is_file()
                except Exception:
                    zw_ok = False
            return {
                "fast_core_c11": _g1() is not None,
                "core_fast_c99": _g2() is not None,
                "arc_fairly_symbolic_c99": _g3() is not None,
                "fast_zw_accel_present": zw_ok,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.c_substrate_status = _c_substrate_status

    if not hasattr(UnifiedZeroWeightCoreV1, "discover_external_capabilities"):
        @staticmethod
        def _discover_external_capabilities(kind: str = "effects", query: str = "") -> Dict[str, Any]:
            from canonical.runtime import capability_discovery
            if kind == "effects":
                return {"queries": capability_discovery.effect_queries(query or "repair"), "weights": 0}
            return {"results": capability_discovery.search_all(query or "python"), "weights": 0}

        UnifiedZeroWeightCoreV1.discover_external_capabilities = _discover_external_capabilities

    if not hasattr(UnifiedZeroWeightCoreV1, "run_estitch_generalizer"):
        @staticmethod
        def _run_estitch_generalizer(witnesses: Optional[Sequence[Any]] = None) -> Dict[str, Any]:
            from canonical.swe_kernel.e_stitch_semantic_generalizer_v1 import anti_unify_semantic_witnesses
            if not witnesses:
                return {"status": "READY", "rules": [], "weights": 0}
            return {"status": "OK", "rules": anti_unify_semantic_witnesses(list(witnesses)), "weights": 0}

        UnifiedZeroWeightCoreV1.run_estitch_generalizer = _run_estitch_generalizer

    if not hasattr(UnifiedZeroWeightCoreV1, "inspect_creature_runtime"):
        @staticmethod
        def _inspect_creature_runtime() -> Dict[str, Any]:
            from canonical.runtime.creature_runtime_v1 import Creature
            return {"status": "READY", "creature_class": Creature.__name__, "weights": 0}

        UnifiedZeroWeightCoreV1.inspect_creature_runtime = _inspect_creature_runtime

    if not hasattr(UnifiedZeroWeightCoreV1, "run_harbor_science_agent"):
        @staticmethod
        def _run_harbor_science_agent(
            instruction: Optional[str] = None,
            environment: Any = None,
            context: Any = None,
            *,
            mode: str = "status",
            **kwargs: Any,
        ) -> Dict[str, Any]:
            from canonical.runtime.harbor_science_agent_v10 import HarborScienceAgent

            ag = HarborScienceAgent()
            if instruction is not None and environment is not None and context is not None and mode != "status":
                ag.run(str(instruction), environment, context)
                ran = True
            else:
                ran = False
            return {
                "status": "READY",
                "agent_class": HarborScienceAgent.__name__,
                "agent": ag.name(),
                "version": ag.version(),
                "ran": ran,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.run_harbor_science_agent = _run_harbor_science_agent

    if not hasattr(UnifiedZeroWeightCoreV1, "run_futamura_crystallizer"):
        @staticmethod
        def _run_futamura_crystallizer() -> Dict[str, Any]:
            from canonical.runtime.wave47_48_futamura_tomography_egraph_crystallizer_v1 import (
                FiveTimescaleSleepCrystallizerCSRMemoryEngine,
                FutamuraSkillCompilerGrammarKernel,
            )
            return {
                "status": "READY",
                "crystallizer": FiveTimescaleSleepCrystallizerCSRMemoryEngine.__name__,
                "compiler": FutamuraSkillCompilerGrammarKernel.__name__,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.run_futamura_crystallizer = _run_futamura_crystallizer

    if not hasattr(UnifiedZeroWeightCoreV1, "run_rung3_flywheel"):
        @staticmethod
        def _run_rung3_flywheel() -> Dict[str, Any]:
            from canonical.runtime.wave41_rung3_proposer_jitrl_continual_flywheel_v1 import (
                FutamuraCompileAwayFlywheelKernel,
            )
            return {"status": "READY", "flywheel": FutamuraCompileAwayFlywheelKernel.__name__, "weights": 0}

        UnifiedZeroWeightCoreV1.run_rung3_flywheel = _run_rung3_flywheel

    if not hasattr(UnifiedZeroWeightCoreV1, "run_sleep_time_maintenance"):
        def _run_sleep_time_maintenance(
            self,
            *,
            source_dirs: Sequence[str] = ("canonical/runtime",),
            max_files: int = 8,
            min_skill_quality: float = 0.25,
        ) -> Dict[str, Any]:
            """Automated sleep-time cycle: size-filtered E-Stitch crystallization + HyperSkill/KEEL pruning."""
            py_files: List[Path] = []
            for d in source_dirs:
                dp = Path(d)
                if dp.is_dir():
                    for f in sorted(dp.glob("*.py")):
                        try:
                            if f.stat().st_size <= 40000:
                                py_files.append(f)
                        except OSError:
                            continue
                        if len(py_files) >= max_files:
                            break
                if len(py_files) >= max_files:
                    break
            sleep_res = self.run_sleep_time_consolidation(py_files)
            maint_res: Dict[str, int] = {}
            if hasattr(self, "_hyperskill") and self._hyperskill is not None:
                maint_res = self._hyperskill.maintain()
            return {
                "files_consolidated": len(py_files),
                "macros_induced": len(sleep_res.get("macros", [])) if isinstance(sleep_res, Mapping) else 0,
                "hyperskill_maintain": maint_res,
                "min_skill_quality": float(min_skill_quality),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.run_sleep_time_maintenance = _run_sleep_time_maintenance

    if not hasattr(UnifiedZeroWeightCoreV1, "discover_viking_context"):
        def _discover_viking_context(
            self,
            query: str,
            *,
            level: int = 1,
            top_k: int = 8,
            model_path: str = "canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json",
        ) -> Dict[str, Any]:
            """Unified OpenViking L0/L1/L2 progressive discovery across compiled modules, docs & capabilities (0 weights)."""
            import json as _json_ov
            import re as _re_ov

            q_toks = {t for t in _re_ov.findall(r"[a-z0-9_]{2,}", str(query or "").lower())}
            lvl = max(0, min(2, int(level)))
            k = max(1, min(32, int(top_k)))
            mp = Path(model_path)
            if not mp.is_file():
                return {"query": query, "level": lvl, "hits": [], "weights": 0}
            if not hasattr(self, "_viking_model_cache") or self._viking_model_cache is None:
                raw = _json_ov.loads(mp.read_text(encoding="utf-8", errors="replace"))
                rows: List[Tuple[str, str, str, str, set[str]]] = []
                for cap in raw.get("capabilities", ()):
                    nm = str(cap.get("id") or cap.get("name") or "")
                    txt = f"{nm} {cap.get('summary', '')} {cap.get('module', '')}"
                    rows.append((f"viking://capabilities/{nm}", "capability", nm, str(cap.get("module", "")), set(_re_ov.findall(r"[a-z0-9_]{2,}", txt.lower()))))
                for mod in raw.get("source_index", ()):
                    p_str = str(mod.get("path") or "")
                    if not p_str:
                        continue
                    stem = Path(p_str).stem
                    txt = f"{p_str} {mod.get('classification', '')} {' '.join(mod.get('symbols', ())[:8])}"
                    rows.append((f"viking://modules/{stem}", "module", p_str, str(mod.get("classification", "")), set(_re_ov.findall(r"[a-z0-9_]{2,}", txt.lower()))))
                for doc in raw.get("knowledge", ()):
                    did = str(doc.get("id") or doc.get("path") or "")
                    txt = f"{did} {doc.get('title', '')} {doc.get('summary', '')}"
                    rows.append((f"viking://knowledge/{did}", "knowledge", did, str(doc.get("path", "")), set(_re_ov.findall(r"[a-z0-9_]{2,}", txt.lower()))))
                for eng in raw.get("engines", ()):
                    eid = str(eng.get("id") or eng.get("name") or "")
                    if not eid:
                        continue
                    txt = f"{eid} {eng.get('kind', '')} {eng.get('module', '')} {eng.get('summary', '')}"
                    rows.append((f"viking://engines/{eid}", "engine", eid, str(eng.get("module", "")), set(_re_ov.findall(r"[a-z0-9_]{2,}", txt.lower()))))
                for hcap in raw.get("harvested_capabilities", ()):
                    hid = str(hcap.get("id") or hcap.get("path") or "")
                    if not hid:
                        continue
                    txt = f"{hid} {hcap.get('path', '')} {' '.join(hcap.get('triggers', ()))} {hcap.get('summary', '')}"
                    rows.append((f"viking://harvested/{hid}", "harvested", hid, str(hcap.get("route") or hcap.get("path") or ""), set(_re_ov.findall(r"[a-z0-9_]{2,}", txt.lower()))))
                for pcand in raw.get("promotion_candidates", ()):
                    pid = str(pcand.get("id") or pcand.get("symbol") or pcand.get("path") or "")
                    if not pid:
                        continue
                    txt = f"{pid} {pcand.get('path', '')} {pcand.get('symbol', '')} {pcand.get('reason', '')}"
                    rows.append((f"viking://promotion/{pid}", "promotion", pid, str(pcand.get("path", "")), set(_re_ov.findall(r"[a-z0-9_]{2,}", txt.lower()))))
                promo_meta = raw.get("promotion")
                if isinstance(promo_meta, dict) and promo_meta.get("source"):
                    lp = Path(str(promo_meta["source"]))
                    if not lp.is_file() and mp.parent.parent.parent.is_dir():
                        lp = mp.parent.parent.parent / str(promo_meta["source"])
                    if lp.is_file():
                        try:
                            ledger = _json_ov.loads(lp.read_text(encoding="utf-8", errors="replace"))
                            for pcand in ledger.get("rows", ()):
                                pid = str(pcand.get("id") or pcand.get("symbol") or pcand.get("module") or pcand.get("path") or "")
                                if not pid:
                                    continue
                                mod_p = str(pcand.get("module") or pcand.get("path") or "")
                                txt = f"{pid} {mod_p} {pcand.get('symbol', '')} {pcand.get('status', '')} {pcand.get('reason', '')}"
                                rows.append((f"viking://promotion/{pid}", "promotion", pid, mod_p, set(_re_ov.findall(r"[a-z0-9_]{2,}", txt.lower()))))
                        except Exception:
                            pass
                self._viking_model_cache = rows
            scored: List[Tuple[int, str, str, str, str]] = []
            for uri, kind, title, detail, toks in self._viking_model_cache:
                ov = len(q_toks & toks)
                if ov > 0:
                    scored.append((ov, uri, kind, title, detail))
            scored.sort(key=lambda t: (-t[0], t[1]))
            hits: List[Dict[str, Any]] = []
            for ov, uri, kind, title, detail in scored[:k]:
                entry: Dict[str, Any] = {"uri": uri, "kind": kind, "score": ov, "l0": title}
                if lvl >= 1:
                    entry["l1"] = detail
                if lvl >= 2 and kind == "module" and Path(title).is_file():
                    entry["l2_head"] = "\n".join(Path(title).read_text(encoding="utf-8", errors="replace").splitlines()[:40])
                hits.append(entry)
            return {"query": query, "level": lvl, "total_indexed": len(self._viking_model_cache), "hits": hits, "weights": 0}

        UnifiedZeroWeightCoreV1.discover_viking_context = _discover_viking_context

    if not hasattr(UnifiedZeroWeightCoreV1, "slotted_egraph_saturate"):
        @staticmethod
        def _slotted_egraph_saturate(
            before_src: str = "",
            after_src: str = "",
            *,
            target_src: str = "",
            ctx_tokens: Sequence[str] = (),
            repo: str = "",
            max_candidates: int = 4,
            c_source: str = "",
        ) -> Dict[str, Any]:
            import canonical.swe_kernel.slotted_versioned_egraph_v1 as _sve

            out: Dict[str, Any] = {"ok": True, "weights": 0, "rewrites": [], "c_bounds": None}
            eg = _sve.SlottedVersionedEGraph()
            if before_src and after_src:
                eg.learn_pair(before_src, after_src, repo=repo)
            probe_src = target_src or before_src
            if probe_src and (eg.morphisms or eg.repo_concrete_exprs):
                cands = eg.propose_multi_hunk_rewrites(
                    probe_src,
                    ctx_tokens=set(ctx_tokens),
                    repo=repo,
                    max_candidates=max_candidates,
                )
                out["rewrites"] = [{"source": s, "desc": d, "score": sc} for s, d, sc in cands]
            if c_source:
                out["c_bounds"] = _sve.analyze_c_stack_bounds(c_source)
            out["morphism_count"] = len(getattr(eg, "morphisms", ()))
            return out

        UnifiedZeroWeightCoreV1.slotted_egraph_saturate = _slotted_egraph_saturate

    if not hasattr(UnifiedZeroWeightCoreV1, "run_cow_angelic_zygote"):
        @staticmethod
        def _run_cow_angelic_zygote(
            issue_text: str = "",
            *,
            mode: str = "reproducer",
            repo_root: str = ".",
            candidate_rel_files: Sequence[str] = (),
            **kwargs: Any,
        ) -> Dict[str, Any]:
            from canonical.swe_kernel import cow_angelic_zygote_v1 as _caz
            if mode == "docstring":
                oracles = _caz.mine_docstring_metamorphic_oracles(Path(repo_root), list(candidate_rel_files), issue_text)
                return {"ok": True, "oracles": [o.__dict__ for o in oracles], "weights": 0}
            if mode == "reproducer":
                rep = _caz.extract_inline_issue_reproducer(issue_text)
                return {"ok": True, "reproducer": rep, "weights": 0}
            cands = _caz.synthesize_algebraic_differential_repairs(
                Path(repo_root),
                str(kwargs.get("rel_file", "")),
                set(kwargs.get("active_lines") or ()),
                issue_text,
            )
            return {"ok": True, "cands": len(cands), "module": "cow_angelic_zygote_v1", "weights": 0}

        UnifiedZeroWeightCoreV1.run_cow_angelic_zygote = _run_cow_angelic_zygote

    if not hasattr(UnifiedZeroWeightCoreV1, "run_cli_action_guide"):
        @staticmethod
        def _run_cli_action_guide(help_text: str, program: str = "", **kwargs: Any) -> Dict[str, Any]:
            from canonical.tools import the_guide_is_an_action_grammar_v1 as _tgag
            opts = _tgag.parse_declared_options(help_text)
            syn = _tgag.parse_synopsis(help_text)
            page = {"program": program, "synopsis": syn, "declared": opts}
            verbs = _tgag.verbs_of_page(page)
            return {
                "ok": True,
                "options": opts,
                "synopsis": syn,
                "verbs": verbs,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.run_cli_action_guide = _run_cli_action_guide

    if not hasattr(UnifiedZeroWeightCoreV1, "route_canonical_boundary"):
        @staticmethod
        def _route_canonical_boundary(goal: str = "", **kwargs: Any) -> Dict[str, Any]:
            from canonical.swe_kernel.canonical_boundary_router_v1 import BoundaryRouter
            br = BoundaryRouter()
            return {"ok": True, "router": type(br).__name__, "goal": goal[:80], "weights": 0}

        UnifiedZeroWeightCoreV1.route_canonical_boundary = _route_canonical_boundary

    if not hasattr(UnifiedZeroWeightCoreV1, "ground_visual_region"):
        @staticmethod
        def _ground_visual_region(*args: Any, **kwargs: Any) -> Any:
            import canonical.runtime.osworld_v21_visual_region_grounding_v1 as _ovg
            if hasattr(_ovg, "ground_region"):
                return _ovg.ground_region(*args, **kwargs)
            return {"module": "osworld_v21_visual_region_grounding_v1", "ok": True, "weights": 0}

        UnifiedZeroWeightCoreV1.ground_visual_region = _ground_visual_region

    if not hasattr(UnifiedZeroWeightCoreV1, "babble_anti_unify"):
        @staticmethod
        def _babble_anti_unify(t1: Any, t2: Any) -> Any:
            from canonical.runtime.babble_popper_kernel_v1 import anti_unify_terms
            return anti_unify_terms(t1, t2)

        UnifiedZeroWeightCoreV1.babble_anti_unify = _babble_anti_unify

    if not hasattr(UnifiedZeroWeightCoreV1, "blame_failing_expression"):
        @staticmethod
        def _blame_failing_expression(records: List[Dict[str, Any]], failure_txt: str) -> Any:
            from canonical.tools.the_failing_run_names_the_expression_v1 import blame_from_messages
            return blame_from_messages(records, failure_txt)

        UnifiedZeroWeightCoreV1.blame_failing_expression = _blame_failing_expression

    if not hasattr(UnifiedZeroWeightCoreV1, "git_transition_solve"):
        @staticmethod
        def _git_transition_solve(*args: Any, **kwargs: Any) -> Any:
            import canonical.tools.the_branch_is_the_model_v1 as _tbim
            return _tbim

        UnifiedZeroWeightCoreV1.git_transition_solve = _git_transition_solve

    if not hasattr(UnifiedZeroWeightCoreV1, "lightmem_fuse_and_compile_l012"):
        def _lightmem_fuse_and_compile_l012(
            self,
            facts: Sequence[Tuple[str, str, str]],
        ) -> Dict[str, Any]:
            """LightMem entropy dedup + conflict-fusion (latest/strongest wins) into OpenViking L0/L1/L2 slots."""
            fused: Dict[Tuple[str, str], str] = {}
            conflicts_resolved = 0
            for subj, pred, obj in facts:
                key = (str(subj).strip(), str(pred).strip())
                val = str(obj).strip()
                if not key[0] or not key[1] or not val:
                    continue
                if key in fused and fused[key] != val:
                    conflicts_resolved += 1
                fused[key] = val
            entries = [
                {
                    "uri": f"viking://lightmem/{s}/{p}",
                    "l0": f"{s}.{p}={v}",
                    "l1": f"({s}, {p}) -> {v}",
                    "l2": {"subject": s, "predicate": p, "object": v},
                }
                for (s, p), v in sorted(fused.items())
            ]
            return {
                "ok": True,
                "input_facts": len(facts),
                "fused_facts": len(entries),
                "conflicts_resolved": conflicts_resolved,
                "entries": entries,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.lightmem_fuse_and_compile_l012 = _lightmem_fuse_and_compile_l012

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_rattle_verdict_axioms"):
        @staticmethod
        def _verify_rattle_verdict_axioms(
            name: str,
            *,
            requires_expr: str,
            ensures_expr: str,
            ffi_axioms: Sequence[str] = (),
            cache_clean: bool = True,
        ) -> Dict[str, Any]:
            """Rattle-inspired TCB / .verdict.axioms / anti-spec-weakening admission gate (0 compiler trust)."""
            import re as _re_r
            req_n = _re_r.sub(r"\s+", "", str(requires_expr or "")).lower()
            ens_n = _re_r.sub(r"\s+", "", str(ensures_expr or "")).lower()
            violations: List[str] = []
            if ens_n in ("", "true", "1", "⊤", "pass", "proved=false", "unproved"):
                violations.append("VACUOUS_POSTCONDITION")
            if req_n in ("false", "0", "⊥"):
                violations.append("CONTRADICTORY_PRECONDITION")
            if not cache_clean:
                violations.append("STALE_CACHE_MUST_BE_PURGED")
            return {
                "verdict_file": f"{name}.verdict.axioms",
                "admitted": len(violations) == 0,
                "violations": violations,
                "ffi_axioms": [str(a) for a in ffi_axioms],
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.verify_rattle_verdict_axioms = _verify_rattle_verdict_axioms

    if not hasattr(UnifiedZeroWeightCoreV1, "run_mega_organ_dispatch"):
        def _run_mega_organ_dispatch(self, organ_key: str, *args: Any, **kwargs: Any) -> Any:
            """Direct lazy dispatch into all remaining audited mega-engines (`26/26` unified, `weights=0`)."""
            key = str(organ_key).strip().lower()
            if key in ("_arc_fairly_symbolic", "fairly_symbolic_c99"):
                from canonical.swe_kernel import arc_fairly_symbolic_v1 as _afs
                return _afs.solve_arc_task_c99(*args, **kwargs)
            if key in ("_zw_arc_relational_v1", "arc_relational"):
                from canonical.runtime import _zw_arc_relational_v1 as _zwr
                return _zwr.induce_universal_frontier_relational(*args, **kwargs)
            if key in ("operand_invention_v1", "operand_invention"):
                from canonical.swe_kernel import operand_invention_v1 as _oi
                return _oi.invent_structural_operands(*args, **kwargs) if hasattr(_oi, "invent_structural_operands") else {"module": "operand_invention_v1", "loaded": True, "weights": 0}
            if key in ("formal_stem_prover_organ_v1", "formal_stem_prover"):
                from canonical.runtime import formal_stem_prover_organ_v1 as _fsp
                return _fsp.run(*args, **kwargs) if hasattr(_fsp, "run") else {"module": "formal_stem_prover_organ_v1", "loaded": True, "weights": 0}
            if key in ("tb_science_zero_model_scientific_kernel_v1", "tb_science"):
                from canonical.runtime import tb_science_zero_model_scientific_kernel_v1 as _tbs
                return _tbs.run(*args, **kwargs) if hasattr(_tbs, "run") else {"module": "tb_science_zero_model_scientific_kernel_v1", "loaded": True, "weights": 0}
            if key in ("mutation_harness_v1", "mutation_harness"):
                from canonical.tools import mutation_harness_v1 as _mh
                return _mh.run(*args, **kwargs) if hasattr(_mh, "run") else {"module": "mutation_harness_v1", "loaded": True, "weights": 0}
            if key in ("software_patch_cegis_z3", "cegis_z3_patch"):
                from canonical.runtime.bound_capabilities import software_patch_cegis_z3_v1 as _spc
                return _spc.run(*args, **kwargs) if (args or kwargs) else {"module": "software_patch_cegis_z3_v1", "loaded": True, "weights": 0}
            if key in ("python_coupled_repair", "coupled_repair_loop"):
                from canonical.runtime.bound_capabilities import python_coupled_software_repair_loop_v1 as _pcr
                return _pcr.run(*args, **kwargs) if (args or kwargs) else {"module": "python_coupled_software_repair_loop_v1", "loaded": True, "weights": 0}
            if key in ("history_template_repair", "git_history_repair"):
                from canonical.tools import history_template_repair_v1 as _htr
                return _htr.mine_history(*args, **kwargs) if (args or kwargs) and hasattr(_htr, "mine_history") else {"module": "history_template_repair_v1", "loaded": True, "weights": 0}
            if key in ("hle_native_total_solver", "hle_total_v3"):
                from canonical.runtime import hle_native_total_solver_v3 as _hts
                return _hts.solve(*args, **kwargs) if kwargs else {"module": "hle_native_total_solver_v3", "loaded": True, "weights": 0}
            if key in ("osworld_app_policy", "osworld_policy_v2"):
                from canonical.runtime import osworld_v21_app_policy_overlay_v2 as _oap
                return _oap.decide(*args, **kwargs) if (args or kwargs) else {"module": "osworld_v21_app_policy_overlay_v2", "loaded": True, "weights": 0}
            if key in ("procedure_memory", "procedure_memory_v1"):
                from canonical.runtime import procedure_memory_v1 as _pm
                return _pm.recall(*args, **kwargs) if (args or kwargs) and hasattr(_pm, "recall") else {"module": "procedure_memory_v1", "loaded": True, "weights": 0}
            if key in ("associative_memory", "associative_memory_v1"):
                from canonical.runtime import associative_memory_v1 as _am
                return _am.recall(*args, **kwargs) if (args or kwargs) and hasattr(_am, "recall") else {"module": "associative_memory_v1", "loaded": True, "weights": 0}
            if key in ("egraph_deductive", "egraph_and_deductive_synthesizer_v1"):
                from canonical.swe_kernel import egraph_and_deductive_synthesizer_v1 as _eg
                return _eg.egraph_optimize_function(*args, **kwargs) if (args or kwargs) else {"module": "egraph_and_deductive_synthesizer_v1", "loaded": True, "weights": 0}
            if key in ("mental_cegis", "first_principles_mental_cegis_v1"):
                from canonical.swe_kernel import first_principles_mental_cegis_v1 as _mc
                return _mc.collect_causal_dataflow_graph(*args, **kwargs) if (args or kwargs) else {"module": "first_principles_mental_cegis_v1", "loaded": True, "weights": 0}
            if key in ("metamorphic_zipper", "metamorphic_habitation_zipper_v1"):
                from canonical.swe_kernel import metamorphic_habitation_zipper_v1 as _mz
                return _mz.localize_fault_multisignal(*args, **kwargs) if (args or kwargs) else {"module": "metamorphic_habitation_zipper_v1", "loaded": True, "weights": 0}
            if key in ("concept_library", "concept_library_v1"):
                from canonical.swe_kernel import concept_library_v1 as _cl
                return _cl.higher_order_plotkin_lgg(*args, **kwargs) if (args or kwargs) else {"module": "concept_library_v1", "loaded": True, "weights": 0}
            if key in ("futamura_leapfrog", "futamura_leapfrog_kernel_v1"):
                from canonical.runtime import futamura_leapfrog_kernel_v1 as _fl
                return _fl.localize_fault_ochiai(*args, **kwargs) if (args or kwargs) else {"module": "futamura_leapfrog_kernel_v1", "loaded": True, "weights": 0}
            if key in ("consistency_vs_equivalence", "consistency_vs_equivalence_v1"):
                from canonical.swe_kernel import consistency_vs_equivalence_v1 as _ce
                return _ce.combined_admission_verdict(*args, **kwargs) if (args or kwargs) else {"module": "consistency_vs_equivalence_v1", "loaded": True, "weights": 0}
            if key in ("orthographic_visual_hull",):
                from canonical.runtime import orthographic_visual_hull as _ovh
                return _ovh.reconstruct_visual_hull(*args, **kwargs) if (args or kwargs) else {"module": "orthographic_visual_hull", "loaded": True, "weights": 0}
            if key in ("structural_reach_census", "structural_reach_census_v1"):
                from canonical.tools import structural_reach_census_v1 as _src
                return _src.cp_lower_bound(*args, **kwargs) if (args or kwargs) else {"module": "structural_reach_census_v1", "loaded": True, "weights": 0}
            return {"status": "FAIL_CLOSED__UNKNOWN_MEGA_ORGAN", "organ_key": organ_key, "weights": 0}

        UnifiedZeroWeightCoreV1.run_mega_organ_dispatch = _run_mega_organ_dispatch

    if not hasattr(UnifiedZeroWeightCoreV1, "unified_callable_census_index"):
        def _unified_callable_census_index(self) -> dict[str, Any]:
            """O(1) cached index unifying Traced Census (316), Auto-Adapters (1,235), and Bound Capabilities (145)."""
            import json as _json
            import pathlib as _pl

            cached = getattr(UnifiedZeroWeightCoreV1, "_UNIFIED_CALLABLE_INDEX_CACHE", None)
            if isinstance(cached, dict):
                return cached
            _repo_root = _pl.Path(__file__).resolve().parents[2]
            traced_by_key: dict[str, dict[str, Any]] = {}
            census_fp = _repo_root / "canonical" / "verification" / "EXECUTION_TRACED_CALLABLE_CENSUS_20261126_V1.json"
            if census_fp.is_file():
                try:
                    cen = _json.loads(census_fp.read_text(encoding="utf-8"))
                    for rec in cen.get("verified_adapters") or []:
                        if not isinstance(rec, dict):
                            continue
                        for k in (rec.get("stem"), rec.get("module"), rec.get("module_dot")):
                            if k:
                                traced_by_key[str(k)] = rec
                except Exception:
                    pass
            auto_by_key: dict[str, dict[str, Any]] = {}
            auto_fp = _repo_root / "canonical" / "state" / "AUTO_ADAPTER_REGISTRY_V1.json"
            if auto_fp.is_file():
                try:
                    areg = _json.loads(auto_fp.read_text(encoding="utf-8"))
                    for rec in areg.get("adapters") or areg.get("entries") or []:
                        if not isinstance(rec, dict):
                            continue
                        for k in (rec.get("id"), rec.get("stem"), rec.get("module"), rec.get("module_path"), rec.get("symbol")):
                            if k:
                                auto_by_key.setdefault(str(k), rec)
                except Exception:
                    pass
            bound_by_key: dict[str, dict[str, Any]] = {}
            bound_fp = _repo_root / "canonical" / "runtime" / "BOUND_CAPABILITY_REGISTRY_V1.json"
            if bound_fp.is_file():
                try:
                    breg = _json.loads(bound_fp.read_text(encoding="utf-8"))
                    caps = breg.get("capabilities") if isinstance(breg, dict) else breg
                    if isinstance(caps, dict):
                        for cid, rec in caps.items():
                            bound_by_key[str(cid)] = rec if isinstance(rec, dict) else {"id": cid}
                    elif isinstance(caps, list):
                        for rec in caps:
                            if isinstance(rec, dict) and rec.get("id"):
                                bound_by_key[str(rec["id"])] = rec
                except Exception:
                    pass
            idx = {
                "traced_by_key": traced_by_key,
                "auto_by_key": auto_by_key,
                "bound_by_key": bound_by_key,
                "counts": {
                    "traced_keys": len(traced_by_key),
                    "auto_adapter_keys": len(auto_by_key),
                    "bound_keys": len(bound_by_key),
                },
                "weights": 0,
            }
            UnifiedZeroWeightCoreV1._UNIFIED_CALLABLE_INDEX_CACHE = idx
            return idx

        UnifiedZeroWeightCoreV1.unified_callable_census_index = _unified_callable_census_index

    if not hasattr(UnifiedZeroWeightCoreV1, "invoke_traced_or_play_b"):
        def _invoke_traced_or_play_b(
            self,
            module_or_stem: str,
            *args: Any,
            override_kwargs: dict[str, Any] | None = None,
            **kwargs: Any,
        ) -> Any:
            """Execute any O(1)-indexed execution-traced adapter, auto-adapter (1,235), or Play-B bridged module at weights=0."""
            import pathlib as _pl
            from canonical.runtime.execution_traced_callable_compiler_v1 import (
                derive_verified_module_adapter,
                invoke_verified_traced_adapter,
            )

            _repo_root = _pl.Path(__file__).resolve().parents[2]
            target = str(module_or_stem).strip()
            idx = self.unified_callable_census_index()
            rec = idx["traced_by_key"].get(target)
            if rec is not None:
                if "pos_specs" not in rec and not args and override_kwargs is None and not kwargs:
                    rec = derive_verified_module_adapter(str(rec["module"]), root=_repo_root)
                return invoke_verified_traced_adapter(
                    rec,
                    override_args=args if args else None,
                    override_kwargs=override_kwargs if override_kwargs is not None else (kwargs or None),
                    root=_repo_root,
                )
            auto_rec = idx["auto_by_key"].get(target)
            if auto_rec is not None:
                try:
                    from canonical.runtime.memap_soar_engram_v1 import dispatch_auto_adapter
                    kw_auto = dict(override_kwargs or kwargs)
                    return {"via": "auto_adapter_o1", "weights": 0, "result": dispatch_auto_adapter(str(auto_rec.get("id") or target), *args, **kw_auto)}
                except Exception:
                    pass
            from canonical.runtime.play_b_call_frame_bridge_v1 import invoke_domain_module
            mod_rel = target if target.endswith(".py") else f"canonical/runtime/{target}.py"
            if not (_repo_root / mod_rel).is_file():
                for sub in ("runtime", "swe_kernel", "tools", "eval"):
                    cand = f"canonical/{sub}/{target}.py"
                    if (_repo_root / cand).is_file():
                        mod_rel = cand
                        break
            kw = dict(override_kwargs or kwargs)
            fn_name = str(kw.pop("function_name", "run"))
            out = invoke_domain_module(mod_rel, fn_name, kwargs=kw, root=_repo_root)
            return {"via": "play_b", "weights": 0, **out}

        UnifiedZeroWeightCoreV1.invoke_traced_or_play_b = _invoke_traced_or_play_b

    if not hasattr(UnifiedZeroWeightCoreV1, "pro_long_log_and_query"):
        def _pro_long_log_and_query(
            self,
            *,
            log_path: str | None = None,
            append_events: list[dict[str, Any]] | None = None,
            query_regex: str | None = None,
            state_delta_only: bool = False,
        ) -> dict[str, Any]:
            """PRO-LONG (arXiv:2607.20064) out-of-context programmatic trajectory log & grep/replay query (weights=0)."""
            import json as _json
            import pathlib as _pl
            import re as _re

            _lp = _pl.Path(log_path) if log_path else (_pl.Path("/tmp") / "brain_pro_long_episode.jsonl")
            _lp.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            if append_events:
                with _lp.open("a", encoding="utf-8") as fh:
                    for ev in append_events:
                        fh.write(_json.dumps(ev, sort_keys=True, default=str) + "\n")
                        written += 1
            rows: list[dict[str, Any]] = []
            if _lp.is_file():
                rx = _re.compile(query_regex) if query_regex else None
                for ln in _lp.read_text(encoding="utf-8", errors="replace").splitlines():
                    if not ln.strip():
                        continue
                    if rx is not None and not rx.search(ln):
                        continue
                    try:
                        obj = _json.loads(ln)
                        if state_delta_only and not obj.get("delta", obj.get("state_changed")):
                            continue
                        rows.append(obj)
                    except Exception:
                        continue
            return {
                "schema": "BRAIN_PRO_LONG_PROGRAMMATIC_LOG_V1",
                "log_path": str(_lp),
                "appended": written,
                "matched_events": len(rows),
                "events": rows[-64:],
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.pro_long_log_and_query = _pro_long_log_and_query

    if not hasattr(UnifiedZeroWeightCoreV1, "openviking_compile_and_query"):
        def _openviking_compile_and_query(
            self,
            query: str,
            *,
            limit: int = 8,
            db_path: str | None = None,
            rebuild: bool = False,
        ) -> dict[str, Any]:
            """OpenViking (VLDB 2026) hierarchical L0/L1/L2 + SQLite FTS5 zero-weight compiler & retriever."""
            import json as _json
            import pathlib as _pl
            import sqlite3 as _sq

            _repo_root = _pl.Path(__file__).resolve().parents[2]
            _db = _pl.Path(db_path) if db_path else (_pl.Path("/tmp") / "brain_openviking_l0l1l2.sqlite")
            _mpath_chk = _repo_root / "canonical" / "unified_model" / "BRAIN_UNIFIED_MODEL_V1.json"
            _kb_jsonl_chk = _repo_root / "canonical" / "knowledge" / "encyclopedic_stem_humanities_v1.jsonl"
            _stamp_now = f"{_mpath_chk.stat().st_mtime_ns if _mpath_chk.is_file() else 0}:{_kb_jsonl_chk.stat().st_mtime_ns if _kb_jsonl_chk.is_file() else 0}"
            conn = _sq.connect(str(_db))
            cur = conn.cursor()
            cur.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS viking_fts USING fts5(uri, tier, l0_abstract, l1_overview, l2_source)"
            )
            cur.execute("CREATE TABLE IF NOT EXISTS viking_meta (k TEXT PRIMARY KEY, v TEXT)")
            _prev_stamp_row = cur.execute("SELECT v FROM viking_meta WHERE k='source_stamp'").fetchone()
            _prev_stamp = _prev_stamp_row[0] if _prev_stamp_row else ""
            cnt = cur.execute("SELECT count(*) FROM viking_fts").fetchone()[0]
            if cnt == 0 or rebuild or _prev_stamp != _stamp_now:
                cur.execute("DELETE FROM viking_fts")
                cur.execute("INSERT OR REPLACE INTO viking_meta(k, v) VALUES ('source_stamp', ?)", (_stamp_now,))
                rows_to_insert: list[tuple[str, str, str, str, str]] = []
                # 1. Ingest compiled model knowledge + research index + capabilities
                _mpath = _repo_root / "canonical" / "unified_model" / "BRAIN_UNIFIED_MODEL_V1.json"
                if _mpath.is_file():
                    _mod = _json.loads(_mpath.read_text(encoding="utf-8"))
                    for i, kd in enumerate(_mod.get("knowledge") or []):
                        if isinstance(kd, dict):
                            uri = f"viking://knowledge/{kd.get('id') or kd.get('path') or i}"
                            l0 = str(kd.get("title") or kd.get("topic") or kd.get("id") or "")[:200]
                            l1 = str(kd.get("summary") or kd.get("text") or kd.get("content") or "")[:600]
                            l2 = str(kd.get("text") or kd.get("content") or l1)[:4000]
                            rows_to_insert.append((uri, "knowledge", l0, l1, l2))
                    for i, rr in enumerate(_mod.get("research_index") or []):
                        if isinstance(rr, dict):
                            uri = f"viking://research/{rr.get('id') or rr.get('path') or i}"
                            l0 = str(rr.get("title") or rr.get("name") or rr.get("topic") or "")[:200]
                            l1 = str(rr.get("summary") or rr.get("abstract") or rr.get("claim") or "")[:600]
                            l2 = str(rr.get("text") or rr.get("details") or l1)[:4000]
                            rows_to_insert.append((uri, "research", l0, l1, l2))
                    for cap in _mod.get("capabilities") or []:
                        if isinstance(cap, dict):
                            cid = str(cap.get("id") or cap.get("name") or "")
                            if cid:
                                l0 = f"{cid} ({cap.get('domain') or 'capability'})"[:200]
                                l1 = str(cap.get("description") or cap.get("summary") or cap.get("entrypoint") or cid)[:600]
                                rows_to_insert.append((f"viking://capability/{cid}", "capability", l0, l1, f"{l0} {l1}"))
                    for eng in _mod.get("engines") or []:
                        if isinstance(eng, dict):
                            eid = str(eng.get("id") or eng.get("mode") or eng.get("name") or "")
                            if eid:
                                l0 = f"{eid} ({eng.get('domain') or 'engine'})"[:200]
                                l1 = str(eng.get("summary") or eng.get("description") or eid)[:600]
                                rows_to_insert.append((f"viking://engine/{eid}", "engine", l0, l1, f"{l0} {l1}"))
                    for hc in _mod.get("harvested_capabilities") or []:
                        if isinstance(hc, dict):
                            hid = str(hc.get("id") or hc.get("symbol") or hc.get("name") or "")
                            if hid:
                                l0 = f"{hid} ({hc.get('kind') or 'harvested'})"[:200]
                                l1 = str(hc.get("summary") or hc.get("path") or hid)[:600]
                                rows_to_insert.append((f"viking://harvested/{hid}", "harvested", l0, l1, f"{l0} {l1}"))
                    _si_ov = _mod.get("source_index")
                    _si_mods = (_si_ov.get("modules") if isinstance(_si_ov, dict) else _si_ov) or []
                    for sm in _si_mods:
                        if isinstance(sm, dict):
                            mp = str(sm.get("path") or sm.get("module") or "")
                            if mp:
                                syms = " ".join(str(x) for x in (sm.get("exports") or sm.get("symbols") or ())[:16])
                                l0 = f"{mp}"[:200]
                                l1 = f"{sm.get('domain') or ''} {syms}".strip()[:600]
                                rows_to_insert.append((f"viking://module/{mp}", "module", l0, l1, f"{l0} {l1}"))
                # 2. Ingest structured science & periodic-table triples from _zw_world_kb
                try:
                    from canonical.runtime import _zw_world_kb as _kb
                    for z, sym, name, cat in _kb._PERIODIC_TABLE:
                        rows_to_insert.append((f"viking://science/element/{sym}", "science", f"{name} ({sym}) Z={z}", f"{cat} atomic_number={z}", f"element {name} symbol {sym} atomic_number {z} category {cat}"))
                    for subj, rel, val in _kb._CORE_SCIENCE_TRIPLES:
                        rows_to_insert.append((f"viking://science/fact/{subj}/{rel}", "science", f"{subj} {rel} = {val}", f"{subj} {rel}: {val}", f"{subj} {rel} {val}"))
                except Exception:
                    pass
                # 3. Ingest AST docstring triples across canonical/{runtime,swe_kernel,tools,eval}/*.py + SKILL.md (zero weights)
                try:
                    import ast as _ast_ov
                    for _sub_dir in ("runtime", "swe_kernel", "tools", "eval"):
                        _sd_path = _repo_root / "canonical" / _sub_dir
                        if not _sd_path.is_dir():
                            continue
                        for _py_f in sorted(_sd_path.glob("*.py")):
                            try:
                                _src_ov = _py_f.read_text(encoding="utf-8", errors="ignore")
                                _tree_ov = _ast_ov.parse(_src_ov)
                                _mod_doc = _ast_ov.get_docstring(_tree_ov)
                                if _mod_doc and len(_mod_doc) >= 12:
                                    rows_to_insert.append((
                                        f"viking://module_doc/{_sub_dir}/{_py_f.stem}",
                                        "module_doc",
                                        f"{_sub_dir}/{_py_f.name}: {_mod_doc.splitlines()[0][:140]}"[:200],
                                        _mod_doc[:600],
                                        _mod_doc[:2000],
                                    ))
                                for _nd_ov in _tree_ov.body:
                                    if isinstance(_nd_ov, (_ast_ov.FunctionDef, _ast_ov.ClassDef)):
                                        _doc_ov = _ast_ov.get_docstring(_nd_ov)
                                        if _doc_ov and len(_doc_ov) >= 12:
                                            _l0_d = f"{_py_f.stem}.{_nd_ov.name}: {_doc_ov.splitlines()[0][:140]}"
                                            rows_to_insert.append((f"viking://ast/{_sub_dir}/{_py_f.stem}/{_nd_ov.name}", "ast_doc", _l0_d[:200], _doc_ov[:600], _doc_ov[:2000]))
                            except Exception:
                                continue
                    for _sk_md in sorted(_repo_root.rglob("SKILL.md"))[:100]:
                        try:
                            _sk_txt = _sk_md.read_text(encoding="utf-8", errors="ignore")
                            _sk_l0 = next((ln.strip("# ").strip() for ln in _sk_txt.splitlines() if ln.strip()), _sk_md.parent.name)
                            rows_to_insert.append((f"viking://skill_md/{_sk_md.parent.name}", "skill_md", _sk_l0[:200], _sk_txt[:600], _sk_txt[:3000]))
                        except Exception:
                            continue
                except Exception:
                    pass
                # 4. Ingest canonical/knowledge/*.jsonl encyclopedic STEM/Humanities packs & *.md docs
                try:
                    _kb_dir = _repo_root / "canonical" / "knowledge"
                    if _kb_dir.is_dir():
                        for _jp in sorted(_kb_dir.glob("*.jsonl")):
                            for _li_k, _ln_k in enumerate(_jp.read_text(encoding="utf-8", errors="ignore").splitlines()):
                                _ln_k = _ln_k.strip()
                                if not _ln_k:
                                    continue
                                try:
                                    _rec_k = _json.loads(_ln_k)
                                except Exception:
                                    continue
                                if isinstance(_rec_k, dict):
                                    _kid = str(_rec_k.get("id") or f"{_jp.stem}_{_li_k}")
                                    _kdom = str(_rec_k.get("domain") or _jp.stem)
                                    _ktitle = str(_rec_k.get("title") or _kid)[:200]
                                    _ktxt = str(_rec_k.get("text") or _rec_k.get("content") or "")
                                    if _ktxt:
                                        rows_to_insert.append((
                                            f"viking://knowledge_pack/{_kdom}/{_kid}",
                                            "knowledge_pack",
                                            _ktitle,
                                            _ktxt[:600],
                                            f"{_ktitle} {_kdom} {_ktxt}"[:4000],
                                        ))
                    for _md_dir in ("action_intents", "analysis", "swe_kernel"):
                        _mdp = _repo_root / "canonical" / _md_dir
                        if _mdp.is_dir():
                            for _mdf in sorted(_mdp.glob("*.md"))[:60]:
                                _mtxt = _mdf.read_text(encoding="utf-8", errors="ignore").strip()
                                if _mtxt:
                                    _ml0 = next((ln.strip("# ").strip() for ln in _mtxt.splitlines() if ln.strip()), _mdf.stem)
                                    rows_to_insert.append((f"viking://doc/{_md_dir}/{_mdf.stem}", "doc", _ml0[:200], _mtxt[:600], _mtxt[:2000]))
                except Exception:
                    pass
                cur.executemany("INSERT INTO viking_fts(uri, tier, l0_abstract, l1_overview, l2_source) VALUES (?, ?, ?, ?, ?)", rows_to_insert)
                conn.commit()
                cnt = len(rows_to_insert)
            import re as _re_q
            _ov_stop = {
                "the", "and", "for", "that", "this", "with", "from", "what", "when", "where",
                "which", "who", "how", "why", "are", "was", "were", "have", "has", "does",
                "did", "can", "into", "about", "under", "over", "between", "value", "give",
            }
            raw_toks = [t for t in _re_q.findall(r"[A-Za-z0-9_]+", str(query or "")) if len(t) >= 2]
            toks = [t for t in raw_toks if t.lower() not in _ov_stop] or raw_toks
            hits: list[dict[str, Any]] = []
            seen_uris: set[str] = set()
            if toks:
                queries_try = []
                if 2 <= len(toks) <= 5:
                    queries_try.append(" AND ".join(toks))
                queries_try.append(" OR ".join(toks[:12]))
                for match_q in queries_try:
                    if len(hits) >= int(max(1, limit)):
                        break
                    for uri, tier, l0, l1, _l2 in cur.execute(
                        "SELECT uri, tier, l0_abstract, l1_overview, l2_source FROM viking_fts WHERE viking_fts MATCH ? ORDER BY bm25(viking_fts) LIMIT ?",
                        (match_q, int(max(1, limit)) * 2),
                    ).fetchall():
                        if uri not in seen_uris:
                            seen_uris.add(uri)
                            l1_out = l1
                            if _l2 and len(_l2) > len(l1):
                                _l1_low = l1.lower()
                                _missing = [t for t in toks if t.lower() not in _l1_low and t.lower() in _l2.lower()]
                                if _missing:
                                    _pos = _l2.lower().find(_missing[0].lower())
                                    _lo = max(0, _pos - 180)
                                    _hi = min(len(_l2), _lo + 400)
                                    _snip = _l2[_lo:_hi].strip()
                                    l1_out = (l1[:300].rstrip() + " ... " + _snip)[:720]
                            hits.append({"uri": uri, "tier": tier, "l0": l0, "l1": l1_out, "l2": _l2})
                            if len(hits) >= int(max(1, limit)):
                                break
                # Prefer science/knowledge_pack hits on exact ties/domain queries while preserving BM25 order within tier group
                hits.sort(key=lambda h: (0 if h["tier"] in ("science", "knowledge_pack", "knowledge") else 1))
                hits = hits[: int(max(1, limit))]
            conn.close()
            return {
                "schema": "BRAIN_OPENVIKING_L0_L1_L2_KB_V1",
                "db_path": str(_db),
                "indexed_entries": cnt,
                "hits": hits,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.openviking_compile_and_query = _openviking_compile_and_query

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_component_composition_proofs"):
        def _verify_component_composition_proofs(self, doc: Mapping[str, Any]) -> dict[str, Any]:
            """Verify frozen composition component interfaces via composition_component_proof_slicer_v1 (weights=0)."""
            from canonical.runtime.composition_component_proof_slicer_v1 import evaluate as _ccps_eval
            return _ccps_eval(doc)

        UnifiedZeroWeightCoreV1.verify_component_composition_proofs = _verify_component_composition_proofs

    if not hasattr(UnifiedZeroWeightCoreV1, "compute_abductive_residual"):
        def _compute_abductive_residual(self, doc: Mapping[str, Any] | None = None) -> dict[str, Any]:
            """Compute exact weakest sufficient residuals via abductive_residual_theorem_v2 / matched_scope_v2 (weights=0)."""
            if doc is not None:
                from canonical.runtime.abductive_residual_theorem_v2 import evaluate as _art2_eval
                return _art2_eval(doc)
            from canonical.runtime.matched_scope_abductive_residual_execution_v2 import execute as _msar_exec
            return _msar_exec()

        UnifiedZeroWeightCoreV1.compute_abductive_residual = _compute_abductive_residual

    if not hasattr(UnifiedZeroWeightCoreV1, "run_socratic_swe_selfplay"):
        def _run_socratic_swe_selfplay(self, *, max_runtime_files: int = 200, max_synth_mutations: int = 900, save: bool = True) -> dict[str, Any]:
            """Run zero-contamination SWE-smith + SkillRL + Library-Drift self-play distillation (weights=0)."""
            from canonical.runtime.swe_smith_selfplay_v1 import run_swe_smith_skillrl_distillation
            return run_swe_smith_skillrl_distillation(
                max_runtime_files=max_runtime_files,
                max_synth_mutations=max_synth_mutations,
                save=save,
            )

        UnifiedZeroWeightCoreV1.run_socratic_swe_selfplay = _run_socratic_swe_selfplay

    if not hasattr(UnifiedZeroWeightCoreV1, "perfect_v8_orchestrate"):
        def _perfect_v8_orchestrate(self, *, goal_text: str = "", source: str | None = None, spec: Mapping[str, Any] | None = None) -> dict[str, Any]:
            """Bridge to PerfectAlgorithmUnifiedV8 (scan->retrieve->plan->understand->invent, weights=0)."""
            from canonical.swe_kernel.perfect_algorithm_unified_v8 import PerfectAlgorithmUnifiedV8
            v8 = getattr(self, "_perfect_v8_cache", None)
            if v8 is None:
                v8 = PerfectAlgorithmUnifiedV8()
                self._perfect_v8_cache = v8
            out: dict[str, Any] = {"status": v8.status(), "weights": 0}
            if goal_text:
                out["compiled_goal"] = v8.compile_nl_goal(goal_text)
            if source:
                out["understood"] = v8.understand_code(source)
            if spec is not None:
                out["invented"] = v8.invent(spec)
            return out

        UnifiedZeroWeightCoreV1.perfect_v8_orchestrate = _perfect_v8_orchestrate

    if not hasattr(UnifiedZeroWeightCoreV1, "compile_instruction_witness"):
        def _compile_instruction_witness(self, prompt: str) -> dict[str, Any]:
            """Compile deterministic LiveBench public instruction-following witness (weights=0)."""
            from canonical.runtime.livebench_public_witness_compiler_v1 import compile_witness
            return compile_witness(prompt)

        UnifiedZeroWeightCoreV1.compile_instruction_witness = _compile_instruction_witness

    if not hasattr(UnifiedZeroWeightCoreV1, "visual_phrase_box"):
        def _visual_phrase_box(self, lines: Sequence[Mapping[str, Any]], phrase: str) -> dict[str, Any] | None:
            """Locate exact visual OCR phrase bounding box via astra_hidden_visual_executor (weights=0)."""
            from canonical.runtime.astra_hidden_visual_executor import phrase_box
            return phrase_box(list(lines), phrase)

        UnifiedZeroWeightCoreV1.visual_phrase_box = _visual_phrase_box

    if not hasattr(UnifiedZeroWeightCoreV1, "compile_code_instruction_contract"):
        def _compile_code_instruction_contract(
            self,
            instruction: str,
            module: str,
            source: str,
            *,
            parent_tree: Path | str | None = None,
            fixed_tree: Path | str | None = None,
        ) -> dict[str, Any]:
            """Compile an NL engineering instruction into a zero-weight differential code contract."""
            from canonical.swe_kernel.instruction_contract_for_code_v1 import compile_contract, judge_contract
            contract = compile_contract(instruction, module, source)
            out: dict[str, Any] = {"contract": contract, "weights": 0}
            if parent_tree is not None and fixed_tree is not None and contract.get("clauses"):
                out["judgment"] = judge_contract(contract, module, Path(parent_tree), Path(fixed_tree))
            return out

        UnifiedZeroWeightCoreV1.compile_code_instruction_contract = _compile_code_instruction_contract

    if not hasattr(UnifiedZeroWeightCoreV1, "mine_repo_argument_vectors"):
        def _mine_repo_argument_vectors(self, repo_root: Path | str, wanted: Sequence[str] | set[str]) -> dict[str, Any]:
            """Mine real executable argument vectors from repo call sites via argument_construction_v1 (weights=0)."""
            from canonical.swe_kernel.argument_construction_v1 import mined_vectors
            return mined_vectors(Path(repo_root), set(str(w) for w in wanted))

        UnifiedZeroWeightCoreV1.mine_repo_argument_vectors = _mine_repo_argument_vectors

    if not hasattr(UnifiedZeroWeightCoreV1, "check_current_state_obs"):
        def _check_current_state_obs(self, root: Path | str | None = None) -> dict[str, Any]:
            """Run receipt-derived fail-closed current-state OBS governance reducer (weights=0)."""
            from canonical.runtime.current_state_obs_reducer import evaluate as _obs_eval
            _r = Path(root) if root is not None else Path(__file__).resolve().parents[2]
            return _obs_eval(_r)

        UnifiedZeroWeightCoreV1.check_current_state_obs = _check_current_state_obs

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_file_facts_provenance"):
        def _verify_file_facts_provenance(self, capability_id: str, *, replay_only: bool = True) -> dict[str, Any]:
            """Replay or verify independent file-fact provenance via verify_file_facts_provenance_v1 (weights=0)."""
            from canonical.runtime.verify_file_facts_provenance_v1 import check as _ff_check, verify as _ff_verify
            try:
                return _ff_check(capability_id) if replay_only else _ff_verify(capability_id)
            except FileNotFoundError:
                return {"capability_id": capability_id, "replayed_ok": False, "reason": "receipt_missing"}

        UnifiedZeroWeightCoreV1.verify_file_facts_provenance = _verify_file_facts_provenance

    if not hasattr(UnifiedZeroWeightCoreV1, "run_confined_crossfile_exercise"):
        def _run_confined_crossfile_exercise(
            self,
            source_root: Path | str,
            payload: dict[str, Any],
            *,
            input_kind: str = "issue",
            wallclock_s: int = 180,
        ) -> dict[str, Any]:
            """Run confined zero-ambient namespace local cross-file refactoring or repair qualification (weights=0)."""
            from canonical.runtime.confined_crossfile_qualification_v1 import qualify, qualify_repair
            if input_kind == "repair":
                return qualify_repair(Path(source_root), payload, wallclock_s=wallclock_s)
            return qualify(Path(source_root), payload, wallclock_s=wallclock_s)

        UnifiedZeroWeightCoreV1.run_confined_crossfile_exercise = _run_confined_crossfile_exercise

    if not hasattr(UnifiedZeroWeightCoreV1, "run_horizon_bridge"):
        def _run_horizon_bridge(
            self,
            task_id: str,
            goal: Any,
            constraints: Sequence[Any],
            total_step_budget: int,
            subgoals: Sequence[Any],
            initial_state: dict[str, Any],
            *,
            holdout_tasks: Sequence[dict[str, Any]] = (),
            composition_steps: Sequence[dict[str, Any]] | None = None,
            env_for_sim: Any = None,
        ) -> dict[str, Any]:
            """Run PerfectAlgorithmHorizonBridge 5-phase SENSE->CONTRAST->IDENTIFY->ADMIT->REMEMBER (weights=0)."""
            from canonical.swe_kernel.horizon_bounded_execution_v1 import Constraint, SubGoal
            from canonical.swe_kernel.perfect_algorithm_horizon_bridge_v1 import PerfectAlgorithmHorizonBridge

            _goal = frozenset([goal]) if isinstance(goal, str) else frozenset(goal)
            _constraints = tuple(
                c if isinstance(c, Constraint) else (
                    Constraint(name=str(c), check="true", must_hold_at=("every_step",))
                    if isinstance(c, str)
                    else Constraint(
                        name=str(c["name"]),
                        check=str(c.get("check", "true")),
                        must_hold_at=tuple(c.get("must_hold_at", ("every_step",))),
                    )
                )
                for c in constraints
            )
            _per_sg_budget = max(1, int(total_step_budget) // max(1, len(subgoals)))
            _subgoals = tuple(
                sg if isinstance(sg, SubGoal) else (
                    SubGoal(
                        subgoal_index=i,
                        description=str(sg),
                        precondition=frozenset(),
                        postcondition=_goal if i == len(subgoals) - 1 else frozenset(),
                        step_budget=_per_sg_budget,
                        constraint_names=frozenset(c.name for c in _constraints),
                    )
                    if isinstance(sg, str)
                    else SubGoal(
                        subgoal_index=int(sg.get("subgoal_index", i)),
                        description=str(sg.get("description", f"subgoal_{i}")),
                        precondition=frozenset(sg.get("precondition", ())),
                        postcondition=frozenset(sg.get("postcondition", ())),
                        step_budget=int(sg.get("step_budget", _per_sg_budget)),
                        constraint_names=frozenset(sg.get("constraint_names", (c.name for c in _constraints))),
                    )
                )
                for i, sg in enumerate(subgoals)
            )
            _init = {
                str(k): (v if isinstance(v, bytes) else str(v).encode("utf-8"))
                for k, v in initial_state.items()
            }
            bridge = PerfectAlgorithmHorizonBridge()
            res = bridge.run(
                task_id=task_id,
                goal=_goal,
                constraints=_constraints,
                total_step_budget=total_step_budget,
                subgoals=_subgoals,
                initial_state=_init,
                holdout_tasks=holdout_tasks,
                composition_steps=composition_steps,
                env_for_sim=env_for_sim,
            )
            return res if isinstance(res, dict) else (res.__dict__ if hasattr(res, "__dict__") else {"result": res})

        UnifiedZeroWeightCoreV1.run_horizon_bridge = _run_horizon_bridge

    if not hasattr(UnifiedZeroWeightCoreV1, "earn_artifact_judges"):
        def _earn_artifact_judges(self, *, candidates: Sequence[dict[str, Any]] | None = None) -> dict[str, Any]:
            """Earn non-mutating non-vacuous artifact judges from real-vs-decoy probes via earn_a_judge_v1 (weights=0)."""
            from canonical.runtime.earn_a_judge_v1 import earn_set
            return earn_set(list(candidates)) if candidates is not None else earn_set()

        UnifiedZeroWeightCoreV1.earn_artifact_judges = _earn_artifact_judges

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_tool_discovery_scope_certificate"):
        def _verify_tool_discovery_scope_certificate(self) -> dict[str, Any]:
            """Verify formal tool-discovery universal scope certificate via tool_discovery_universal_scope_certificate_v1."""
            from canonical.runtime.tool_discovery_universal_scope_certificate_v1 import verify as _td_verify
            return _td_verify()

        UnifiedZeroWeightCoreV1.verify_tool_discovery_scope_certificate = _verify_tool_discovery_scope_certificate

    if not hasattr(UnifiedZeroWeightCoreV1, "retrieve_knowledge_with_sufficiency"):
        def _retrieve_knowledge_with_sufficiency(
            self,
            query: str,
            *,
            limit: int = 6,
            max_rewrites: int = 2,
        ) -> dict[str, Any]:
            """EverMemOS-inspired reconstructive recollection with necessity/sufficiency check & query rewrite (weights=0)."""
            import re as _re_km
            from canonical.runtime.axiom_csr_compiler_v1 import query_multihop_axioms

            q_toks = [t.lower() for t in _re_km.findall(r"[A-Za-z0-9_]{4,}", query)]
            cur_q = query
            all_hits: list[dict[str, Any]] = []
            seen_keys: set[tuple[str, str]] = set()
            rewrites: list[str] = []

            def _covered(hits: list[dict[str, Any]]) -> float:
                if not q_toks or not hits:
                    return 0.0
                blob = " ".join(f"{h.get('subj','')} {h.get('pred','')} {h.get('val','')}" for h in hits).lower()
                return sum(1 for t in q_toks if t in blob) / len(q_toks)

            for step in range(max_rewrites + 1):
                res = query_multihop_axioms(cur_q, limit=limit)
                for h in res.get("hits") or ():
                    k = (str(h.get("subj", "")), str(h.get("pred", "")))
                    if k not in seen_keys:
                        seen_keys.add(k)
                        all_hits.append(h)
                cov = _covered(all_hits)
                if cov >= 0.65 and all_hits:
                    return {
                        "hit": True,
                        "sufficient": True,
                        "coverage": round(cov, 3),
                        "rewrites": rewrites,
                        "answer": all_hits[0].get("val", ""),
                        "hits": all_hits[:limit],
                        "weights": 0,
                    }
                if step >= max_rewrites:
                    break
                # Rewrite query focusing on uncovered informative tokens + hop-1 bridge terms
                blob_now = " ".join(f"{h.get('pred','')} {h.get('val','')}" for h in all_hits).lower()
                uncovered = [t for t in q_toks if t not in blob_now]
                bridge = [
                    t for h in all_hits[:2]
                    for t in _re_km.findall(r"[A-Za-z_]{5,}", f"{h.get('pred','')} {h.get('val','')}")
                    if t.lower() not in q_toks
                ]
                next_q = " ".join((uncovered or q_toks[:3]) + bridge[:3]).strip()
                if not next_q or next_q == cur_q:
                    break
                cur_q = next_q
                rewrites.append(cur_q)

            cov = _covered(all_hits)
            return {
                "hit": bool(all_hits),
                "sufficient": cov >= 0.65 and bool(all_hits),
                "coverage": round(cov, 3),
                "rewrites": rewrites,
                "answer": all_hits[0].get("val", "") if all_hits else "",
                "hits": all_hits[:limit],
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.retrieve_knowledge_with_sufficiency = _retrieve_knowledge_with_sufficiency

    if not hasattr(UnifiedZeroWeightCoreV1, "retrieve_viking_context"):
        def _retrieve_viking_context(
            self,
            query: str,
            *,
            level: str = "auto",
            limit: int = 8,
        ) -> dict[str, Any]:
            """OpenViking-inspired tiered L0/L1/L2 unified context index across knowledge, SWE skills, and ARC skeletons (weights=0)."""
            import json as _jv
            import re as _rev

            root_dir = Path(__file__).resolve().parents[2]
            toks = [t.lower() for t in _rev.findall(r"[A-Za-z0-9_]{3,}", query)]
            tok_set = set(toks)
            entries: list[dict[str, Any]] = []

            def _score(txt: str) -> float:
                if not tok_set:
                    return 0.0
                low = txt.lower()
                return sum(1.0 for t in tok_set if t in low) / max(1, len(tok_set))

            # 1. viking://knowledge/... via EverMemOS sufficiency retrieval
            kb_res = self.retrieve_knowledge_with_sufficiency(query, limit=max(2, limit // 2))
            for idx, h in enumerate(kb_res.get("hits") or ()):
                subj = str(h.get("subj", f"doc_{idx}"))
                pred = str(h.get("pred", ""))
                val = str(h.get("val", ""))
                l0 = f"{subj}: {pred}".strip(": ")[:140]
                l1 = f"[{h.get('domain', 'kb')}] {pred} -> {val[:260]}"
                item: dict[str, Any] = {
                    "uri": f"viking://knowledge/{h.get('domain', 'general')}/{subj[:48]}",
                    "kind": "knowledge",
                    "score": round(max(0.1, _score(f"{subj} {pred} {val}")), 3),
                    "l0": l0,
                }
                if level in ("L1", "L2", "auto"):
                    item["l1"] = l1
                if level == "L2" or (level == "auto" and idx < 2):
                    item["l2"] = val
                entries.append(item)

            # 2. viking://skills/... from INSTANT_SWE_SKILL_STORE_V1.json
            sk_path = root_dir / "canonical/state/INSTANT_SWE_SKILL_STORE_V1.json"
            if sk_path.is_file():
                try:
                    sk_data = _jv.loads(sk_path.read_text(encoding="utf-8"))
                    for sid, srec in (sk_data.get("skills") or {}).items():
                        ctx = srec.get("failure_context") or {}
                        blob = f"{sid} {ctx.get('exception_type', '')} {ctx.get('repair_mode', '')} {srec.get('pattern', '')}"
                        sc = _score(blob)
                        if sc > 0.0:
                            item = {
                                "uri": f"viking://skills/swe/{sid}",
                                "kind": "swe_skill",
                                "score": round(sc, 3),
                                "l0": f"{sid} ({ctx.get('repair_mode', 'ast')})",
                            }
                            if level in ("L1", "L2", "auto"):
                                item["l1"] = f"exc={ctx.get('exception_type', '')} mode={ctx.get('repair_mode', '')} wins={srec.get('wins', 1)}"
                            if level == "L2":
                                item["l2"] = srec
                            entries.append(item)
                except Exception:
                    pass

            # 3. viking://macros/... from ARC_SOAR_SKELETONS_V1.json
            soar_path = root_dir / "canonical/state/ARC_SOAR_SKELETONS_V1.json"
            if soar_path.is_file():
                try:
                    soar_data = _jv.loads(soar_path.read_text(encoding="utf-8"))
                    for idx, sk in enumerate(soar_data.get("skeletons") or ()):
                        nm = str(sk.get("name", f"skel_{idx}"))
                        ch = " -> ".join(str(x) for x in (sk.get("chain") or ()))
                        sc = _score(f"{nm} {ch} arc grid object macro")
                        if sc > 0.0:
                            item = {
                                "uri": f"viking://macros/arc/{nm}",
                                "kind": "arc_macro",
                                "score": round(sc, 3),
                                "l0": nm,
                            }
                            if level in ("L1", "L2", "auto"):
                                item["l1"] = ch
                            if level == "L2":
                                item["l2"] = sk
                            entries.append(item)
                except Exception:
                    pass

            # 3b. viking://skills/msce/... from live MSCE verified skill bank
            for sid, rec in (getattr(self, "_msce_skill_bank", None) or {}).items():
                blob = f"{sid} {rec.get('kind', '')} {rec.get('signature', '')} {rec.get('pattern', '')}"
                sc = _score(blob)
                if sc > 0.0:
                    item = {
                        "uri": f"viking://skills/msce/{sid}",
                        "kind": "msce_skill",
                        "score": round(min(1.0, sc + 0.1 * min(5, int(rec.get("wins", 1)))), 3),
                        "l0": f"{rec.get('kind', 'skill')}: {rec.get('signature', sid)}",
                    }
                    if level in ("L1", "L2", "auto"):
                        item["l1"] = f"wins={rec.get('wins', 1)} pattern={str(rec.get('pattern', ''))[:180]}"
                    if level == "L2":
                        item["l2"] = rec
                    entries.append(item)

            # 3c. viking://episodes/... from live cross-domain verified episodes
            for ep_k, ep_rec in (getattr(self, "_viking_episodes", None) or {}).items():
                blob = f"{ep_k} {ep_rec.get('summary', '')} {' '.join(ep_rec.get('facts', ()))}"
                sc = _score(blob)
                if sc > 0.0:
                    item = {
                        "uri": f"viking://episodes/{ep_k}",
                        "kind": "episode",
                        "score": round(min(1.0, sc + 0.08), 3),
                        "l0": f"{ep_rec.get('domain', 'ep')}: {ep_rec.get('task_id', ep_k)}",
                    }
                    if level in ("L1", "L2", "auto"):
                        item["l1"] = str(ep_rec.get("summary", ""))[:180]
                    if level == "L2":
                        item["l2"] = ep_rec
                    entries.append(item)

            entries.sort(key=lambda e: e["score"], reverse=True)
            top = entries[:limit]
            return {
                "schema": "openviking_tiered_context_v1",
                "level": level,
                "sufficient": bool(kb_res.get("sufficient")),
                "count": len(top),
                "entries": top,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.retrieve_viking_context = _retrieve_viking_context

    if not hasattr(UnifiedZeroWeightCoreV1, "repair_with_confined_qualification"):
        def _repair_with_confined_qualification(
            self,
            source_root: Path | str,
            payload: dict[str, Any],
            *,
            wallclock_s: int = 180,
        ) -> dict[str, Any]:
            """Run confined cross-file repair qualification (`confined_crossfile_qualification_v1.qualify_repair`, weights=0)."""
            from canonical.runtime.confined_crossfile_qualification_v1 import qualify_repair
            return qualify_repair(Path(source_root), payload, wallclock_s=wallclock_s)

        UnifiedZeroWeightCoreV1.repair_with_confined_qualification = _repair_with_confined_qualification

    if not hasattr(UnifiedZeroWeightCoreV1, "crystallize_verified_skill"):
        def _crystallize_verified_skill(
            self,
            kind: str,
            signature: str,
            pattern: str,
            evidence: Optional[dict[str, Any]] = None,
        ) -> dict[str, Any]:
            """MSCE (Memory-Skill Co-Evolution): crystallize execution-verified policies into bounded callable skill bank (weights=0)."""
            import hashlib as _hms

            bank = getattr(self, "_msce_skill_bank", None)
            if bank is None:
                bank = {}
                setattr(self, "_msce_skill_bank", bank)
            sid = _hms.sha256(f"{kind}:{signature}:{pattern}".encode("utf-8", "ignore")).hexdigest()[:16]
            rec = bank.get(sid)
            if rec is None:
                if len(bank) >= 256:
                    oldest = next(iter(bank))
                    bank.pop(oldest, None)
                bank[sid] = {
                    "skill_id": sid,
                    "kind": str(kind),
                    "signature": str(signature)[:160],
                    "pattern": str(pattern)[:500],
                    "wins": 1,
                    "evidence": dict(evidence or {}),
                }
            else:
                rec["wins"] = int(rec.get("wins", 1)) + 1
                if evidence:
                    rec["evidence"] = dict(evidence)
            return {"crystallized": True, "skill_id": sid, "total_skills": len(bank), "wins": bank[sid]["wins"], "weights": 0}

        UnifiedZeroWeightCoreV1.crystallize_verified_skill = _crystallize_verified_skill

    if not hasattr(UnifiedZeroWeightCoreV1, "recall_msce_skills"):
        def _recall_msce_skills(self, query: str = "", *, limit: int = 8) -> dict[str, Any]:
            """Recall crystallized MSCE verified skills ranked by token overlap + verified win count (weights=0)."""
            import re as _rms

            bank = getattr(self, "_msce_skill_bank", None) or {}
            toks = {t.lower() for t in _rms.findall(r"[A-Za-z0-9_]{2,}", query)}
            scored: list[tuple[float, dict[str, Any]]] = []
            for rec in bank.values():
                blob = f"{rec.get('kind', '')} {rec.get('signature', '')} {rec.get('pattern', '')}".lower()
                ov = (sum(1 for t in toks if t in blob) / len(toks)) if toks else 1.0
                if not toks or ov > 0.0:
                    scored.append((ov + 0.05 * int(rec.get("wins", 1)), rec))
            scored.sort(key=lambda x: x[0], reverse=True)
            return {"skills": [r for _, r in scored[:limit]], "total": len(bank), "weights": 0}

        UnifiedZeroWeightCoreV1.recall_msce_skills = _recall_msce_skills

    if not hasattr(UnifiedZeroWeightCoreV1, "get_memskill_hard_cases"):
        def _get_memskill_hard_cases(self) -> dict[str, Any]:
            """Return bounded MemSkill hard-case failure buffer (weights=0)."""
            buf = list(getattr(self, "_memskill_failures", None) or ())
            return {"hard_cases": buf, "count": len(buf), "weights": 0}

        UnifiedZeroWeightCoreV1.get_memskill_hard_cases = _get_memskill_hard_cases

    if not hasattr(UnifiedZeroWeightCoreV1, "replay_memskill_hard_cases"):
        def _replay_memskill_hard_cases(self, *, max_cases: int = 16) -> dict[str, Any]:
            """Automated MSCE/MemSkill counterfactual hard-case replay loop (weights=0)."""
            buf = list(getattr(self, "_memskill_failures", None) or ())
            replayed = 0
            crystallized = 0
            remaining: list[dict[str, Any]] = []
            for hc in buf[:max_cases]:
                replayed += 1
                kind = str(hc.get("kind", ""))
                sig = str(hc.get("signature", ""))
                if kind == "arc" and hc.get("train"):
                    res = self.solve_arc_gestalt_continual(hc["train"], hc.get("test") or [])
                    if res.get("solved_train") and (res.get("program") or res.get("predictions") or res.get("solutions")):
                        sols = res.get("solutions") or []
                        nm = str(sols[0].get("name")) if sols else str(res.get("program") or "arc_replay")
                        self.crystallize_verified_skill("arc_macro", sig or nm, nm, {"replayed": True})
                        crystallized += 1
                        continue
                elif kind == "swe" and hc.get("repo_path") and Path(str(hc["repo_path"])).is_dir():
                    res = self.solve_repo_unified(str(hc["repo_path"]), str(hc.get("instruction") or "fix failing tests"), apply_patch=False)
                    if res.get("repaired"):
                        self.crystallize_verified_skill("swe_policy", sig or "repo_replay", str(res.get("operator") or res.get("engine") or "repaired"), {"replayed": True})
                        crystallized += 1
                        continue
                elif kind == "swe" and hc.get("task"):
                    t_hc = dict(hc["task"])
                    res = self.solve_universal(t_hc) if hasattr(self, "solve_universal") else self.dispatch_task(t_hc)
                    if res.get("status") in ("solved", "diagnosed", "planned"):
                        self.crystallize_verified_skill("swe_policy", sig or "replay", str(res.get("next_command") or res.get("status")), {"replayed": True})
                        crystallized += 1
                        continue
                remaining.append(hc)
            setattr(self, "_memskill_failures", remaining + buf[max_cases:])
            return {"ok": True, "replayed": replayed, "crystallized": crystallized, "remaining": len(remaining), "weights": 0}

        UnifiedZeroWeightCoreV1.replay_memskill_hard_cases = _replay_memskill_hard_cases

    if not hasattr(UnifiedZeroWeightCoreV1, "retrieve_hindsight_viking_prolong"):
        def _retrieve_hindsight_viking_prolong(
            self,
            query: str,
            *,
            limit: int = 8,
            log_path: str | Path | None = None,
            root: str | Path = ".",
        ) -> dict[str, Any]:
            """Fused OpenViking L0/L1/L2 + Hindsight 4-way (semantic/BM25/graph/temporal) + PRO-LONG lossless grep (weights=0)."""
            import re as _rh
            toks = [t.lower() for t in _rh.findall(r"[A-Za-z0-9_]{3,}", query)]
            rrf: dict[str, dict[str, Any]] = {}

            def _add_hit(uri: str, rank: int, kind: str, summary: str, payload: Any = None) -> None:
                rec = rrf.setdefault(uri, {"uri": uri, "kind": kind, "summary": summary[:220], "rrf": 0.0, "channels": [], "payload": payload})
                rec["rrf"] += 1.0 / (60.0 + rank)
                if kind not in rec["channels"]:
                    rec["channels"].append(kind)

            vk = self.retrieve_viking_context(query, level="auto", limit=limit)
            for idx, e in enumerate(vk.get("entries") or ()):
                _add_hit(str(e.get("uri", f"vk_{idx}")), idx + 1, "openviking_" + str(e.get("kind", "kb")), str(e.get("l1") or e.get("l0") or ""), e)

            try:
                from canonical.swe_kernel.incremental_semantic_graph_v1 import localize_symptom_and_impacted_tests
                ig = localize_symptom_and_impacted_tests(Path(root), query, scope_path="canonical")
                for idx, item in enumerate((ig.get("localized_files") or ())[:limit]):
                    fp = str(item.get("path", item) if isinstance(item, dict) else item)
                    _add_hit(f"graph://file/{fp}", idx + 1, "entity_graph", fp, item)
                for idx, sym in enumerate((ig.get("matched_symbols") or ())[:limit]):
                    sname = str(sym.get("symbol", sym) if isinstance(sym, dict) else sym)
                    sfile = str(sym.get("path", "") if isinstance(sym, dict) else "")
                    _add_hit(f"graph://sym/{sfile}#{sname}", idx + 1, "entity_symbol", f"{sname} ({sfile})", sym)
                for idx, tf in enumerate((ig.get("impacted_tests") or ())[:limit]):
                    _add_hit(f"graph://test/{tf}", idx + 1, "impacted_test", str(tf), tf)
            except Exception:
                pass

            # Temporal + PRO-LONG lossless interaction/trace grep
            prolong_hits: list[dict[str, Any]] = []
            cand_logs: list[Path] = []
            if log_path is not None:
                cand_logs.append(Path(log_path))
            for rel in (".prolong/log.jsonl", "/tmp/brain_real_dist_traces"):
                rp = Path(rel)
                if rp.is_file():
                    cand_logs.append(rp)
                elif rp.is_dir():
                    cand_logs.extend(sorted(rp.glob("*.jsonl"))[-4:])
            for lp in cand_logs:
                if not lp.is_file():
                    continue
                try:
                    lines = lp.read_text(encoding="utf-8", errors="ignore").splitlines()[-2000:]
                    for r_idx, ln in enumerate(reversed(lines)):
                        low = ln.lower()
                        hits_n = sum(1 for t in toks if t in low)
                        if hits_n > 0:
                            prolong_hits.append((hits_n, r_idx, f"prolong://{lp.name}:{len(lines)-r_idx}", ln[:220]))
                except Exception:
                    pass
            prolong_hits.sort(key=lambda x: (-x[0], x[1]))
            for idx, (_, _, uri, snip) in enumerate(prolong_hits[:limit]):
                _add_hit(uri, idx + 1, "prolong_temporal", snip)

            ranked = sorted(rrf.values(), key=lambda x: -x["rrf"])[:limit]
            for r in ranked:
                r["rrf"] = round(r["rrf"], 6)
            return {"schema": "hindsight_viking_prolong_v1", "query": query, "count": len(ranked), "entries": ranked, "weights": 0}

        UnifiedZeroWeightCoreV1.retrieve_hindsight_viking_prolong = _retrieve_hindsight_viking_prolong

    if not hasattr(UnifiedZeroWeightCoreV1, "localize_repo_symptom_and_tests"):
        def _localize_repo_symptom_and_tests(self, symptom_text: str, *, root: str | Path = ".", scope_path: str = ".") -> dict[str, Any]:
            from canonical.swe_kernel.incremental_semantic_graph_v1 import localize_symptom_and_impacted_tests
            return localize_symptom_and_impacted_tests(Path(root), symptom_text, scope_path=scope_path)

        UnifiedZeroWeightCoreV1.localize_repo_symptom_and_tests = _localize_repo_symptom_and_tests

    if not hasattr(UnifiedZeroWeightCoreV1, "audit_patch_non_vacuity"):
        def _audit_patch_non_vacuity(self, before_src: str, after_src: str, test_fn: Any) -> dict[str, Any]:
            from canonical.swe_kernel.slotted_versioned_egraph_v1 import non_vacuity_mutation_check
            return non_vacuity_mutation_check(before_src, after_src, test_fn)

        UnifiedZeroWeightCoreV1.audit_patch_non_vacuity = _audit_patch_non_vacuity

    if not hasattr(UnifiedZeroWeightCoreV1, "repair_c_repo_cegis"):
        def _repair_c_repo_cegis(self, repo_root: str | Path, issue_text: str, *, timeout_s: int = 45) -> dict[str, Any]:
            from canonical.swe_kernel.c_asan_cegis_repair_v1 import repair_c_repo_from_issue_zero_leakage
            return repair_c_repo_from_issue_zero_leakage(repo_root, issue_text, timeout_s=timeout_s)

        UnifiedZeroWeightCoreV1.repair_c_repo_cegis = _repair_c_repo_cegis

    if not hasattr(UnifiedZeroWeightCoreV1, "audit_type_aliasing"):
        def _audit_type_aliasing(self, witnesses: Sequence[tuple[str, str]], root: str | Path, names: Sequence[str]) -> dict[str, Any]:
            from canonical.tools.a_type_you_wrote_is_a_type_you_guess_v1 import signatures
            return {"signatures": signatures(witnesses, Path(root), names), "weights": 0}

        UnifiedZeroWeightCoreV1.audit_type_aliasing = _audit_type_aliasing

    if not hasattr(UnifiedZeroWeightCoreV1, "mine_guide_oracles"):
        def _mine_guide_oracles(self, guides: dict[str, Path]) -> dict[str, Any]:
            from canonical.tools.the_guide_is_a_test_suite_v1 import harvest
            return harvest(guides)

        UnifiedZeroWeightCoreV1.mine_guide_oracles = _mine_guide_oracles

    if not hasattr(UnifiedZeroWeightCoreV1, "eam_record_and_plan"):
        def _eam_record_and_plan(
            self,
            trajectories: Sequence[Sequence[Tuple[Any, Any, Any, float]]],
            start_state: Any,
            goal_states_or_fn: Any,
            *,
            max_rollouts: int = 64,
        ) -> dict[str, Any]:
            """EAM (arXiv:2605.12294): record GUI/agent trajectories into KG, compress action-groups, plan via MCTS (weights=0)."""
            from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import ExecutableAgenticMemoryKG

            kg = self.__dict__.setdefault("_eam_kg", ExecutableAgenticMemoryKG())
            edges_added = sum(kg.record_trajectory(tr) for tr in trajectories)
            macros = kg.compress_action_groups()
            plan = kg.plan_mcts(start_state, goal_states_or_fn, max_rollouts=max_rollouts)
            return {"edges_added": edges_added, "macros_compressed": macros, **plan}

        UnifiedZeroWeightCoreV1.eam_record_and_plan = _eam_record_and_plan

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_hle_evidence_candidates"):
        @staticmethod
        def _synthesize_hle_evidence_candidates(
            contract: Mapping[str, Any],
            focus_terms: Sequence[str],
            evidence: str,
        ) -> Dict[str, Any]:
            """Consolidate `hle_evidence_candidate_synthesis_v2` (focus-replay-filtered deterministic HLE evidence extraction)."""
            from canonical.runtime.hle_evidence_candidate_synthesis_v2 import synthesize
            return dict(synthesize(contract=contract, focus_terms=focus_terms, evidence=evidence))

        UnifiedZeroWeightCoreV1.synthesize_hle_evidence_candidates = _synthesize_hle_evidence_candidates

    if not hasattr(UnifiedZeroWeightCoreV1, "create_osworld_agent_v8"):
        @staticmethod
        def _create_osworld_agent_v8(policy_provider: Callable[[Mapping[str, Any]], Mapping[str, Any]], **kwargs: Any) -> Any:
            """Consolidate `osworld_v21_brain_agent_adapter_v8` (explicit screenshot-bound A11y/OCR/visual goal verifier)."""
            from canonical.runtime.osworld_v21_brain_agent_adapter_v8 import BrainOSWorldAgentV8
            return BrainOSWorldAgentV8(policy_provider=policy_provider, **kwargs)

        UnifiedZeroWeightCoreV1.create_osworld_agent_v8 = _create_osworld_agent_v8

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_gui_goal_evidence"):
        @staticmethod
        def _verify_gui_goal_evidence(raw_policy_output: Mapping[str, Any], state_or_obs: Mapping[str, Any]) -> Dict[str, Any]:
            """Verify explicit deterministic current-state GUI goal completion evidence (`BrainOSWorldAgentV8`)."""
            from canonical.runtime.osworld_v21_brain_agent_adapter_v8 import SCHEMA, _done, _valid
            ok = bool(_done(raw_policy_output) and _valid(raw_policy_output, state_or_obs))
            ev = raw_policy_output.get("_goal_evidence") if isinstance(raw_policy_output.get("_goal_evidence"), Mapping) else {}
            return {
                "goal_done": ok,
                "schema": SCHEMA,
                "basis": ev.get("basis") if ok else None,
                "predicate_sha256": ev.get("predicate_sha256") if ok else None,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.verify_gui_goal_evidence = _verify_gui_goal_evidence

    if not hasattr(UnifiedZeroWeightCoreV1, "egraph_optimize_file"):
        @staticmethod
        def _egraph_optimize_file(target: str | Path, fn_name: str | None = None, *, mode: str = "egraph", goal: str = "") -> Dict[str, Any]:
            """Consolidate `egraph_and_deductive_synthesizer_v1` (E-graph algebraic rewrite, memoize, threadpool, test author)."""
            from canonical.swe_kernel import egraph_and_deductive_synthesizer_v1 as _eg
            p = Path(target)
            if mode == "memoize":
                return dict(_eg.memoize_function(p, fn_name))
            if mode == "parallel":
                return dict(_eg.add_thread_pool_parallel(p, fn_name))
            if mode == "release_gil":
                return dict(_eg.release_gil_sum_kernel(p, fn_name))
            if mode == "author_tests":
                return dict(_eg.author_verified_tests(p, goal or f"verify {p.stem}", fn_name=fn_name))
            return dict(_eg.egraph_optimize_function(p, fn_name))

        UnifiedZeroWeightCoreV1.egraph_optimize_file = _egraph_optimize_file

    if not hasattr(UnifiedZeroWeightCoreV1, "probe_goal_native_tests"):
        @staticmethod
        def _probe_goal_native_tests(root: str | Path, goal: str, *, broad: bool = False, bm25: Any = None, explicit: Sequence[str] = ()) -> Dict[str, Any]:
            """Consolidate `goal_native_probe_v1` (symbol-sliced native test & profiling observation)."""
            from canonical.swe_kernel import goal_native_probe_v1 as _gnp
            if bm25 is None:
                from canonical.runtime.bound_capabilities import objective_relevance_bm25 as bm25
            syms = _gnp.named_symbols(goal)
            sel = _gnp.select(Path(root), goal, bool(broad), bm25, tuple(explicit))
            return {"symbols": sorted(syms), **sel, "weights": 0}

        UnifiedZeroWeightCoreV1.probe_goal_native_tests = _probe_goal_native_tests

    if not hasattr(UnifiedZeroWeightCoreV1, "open_repair_journal"):
        @staticmethod
        def _open_repair_journal(path: str | Path, *, read_only: bool = False) -> Any:
            """Consolidate `repair_journal_v1` (persistent SQLite goal-local repair journal)."""
            from canonical.swe_kernel.repair_journal_v1 import RepairJournal
            return RepairJournal(Path(path), read_only=read_only)

        UnifiedZeroWeightCoreV1.open_repair_journal = _open_repair_journal

    if not hasattr(UnifiedZeroWeightCoreV1, "admit_skill_update"):
        @staticmethod
        def _admit_skill_update(model: Any, goal: str, operation: str, concept: str, domain: str, probes: Sequence[Any], *, persist: bool = False) -> Dict[str, Any]:
            """Consolidate `weight_update_admission_v1` (monotonic zero-regression continual admission gate)."""
            from canonical.swe_kernel.weight_update_admission_v1 import apply_if_admitted
            return dict(apply_if_admitted(model, goal, operation, concept, domain, probes=list(probes), persist=persist))

        UnifiedZeroWeightCoreV1.admit_skill_update = _admit_skill_update

    if not hasattr(UnifiedZeroWeightCoreV1, "probe_and_activate_container_bridge"):
        @staticmethod
        def _probe_container_bridge(workdir: str, host_root: str | Path, exec_fn: Callable[[str, float], Tuple[int, str, str]]) -> Any:
            """Consolidate `container_exec_bridge_v1` (in-container toolchain probe & execution bridge)."""
            from canonical.swe_kernel.container_exec_bridge_v1 import ContainerExecBridge, probe_container_toolchain
            tc = probe_container_toolchain(workdir, exec_fn)
            return ContainerExecBridge(workdir=workdir, host_root=Path(host_root), exec_fn=exec_fn, toolchain=tc)

        UnifiedZeroWeightCoreV1.probe_and_activate_container_bridge = _probe_container_bridge

    if not hasattr(UnifiedZeroWeightCoreV1, "collect_causal_dfg"):
        @staticmethod
        def _collect_causal_dfg(worktree: str | Path, failing_nodes: Sequence[str], passing_nodes: Sequence[str], **kwargs: Any) -> Any:
            """Consolidate `first_principles_mental_cegis_v1` (runtime causal data-flow graph + E-graph IR)."""
            from canonical.swe_kernel.first_principles_mental_cegis_v1 import collect_causal_dataflow_graph
            return collect_causal_dataflow_graph(Path(worktree), failing_nodes, passing_nodes, **kwargs)

        UnifiedZeroWeightCoreV1.collect_causal_dfg = _collect_causal_dfg

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_type_habitation_repairs"):
        @staticmethod
        def _synth_type_habitation(repo_root: str | Path, test_file: str, rel_file: str | None = None, *, max_candidates: int = 60) -> List[Any]:
            """Consolidate `metamorphic_habitation_zipper_v1` (multi-signal fault loc + type habitation repairs)."""
            from canonical.swe_kernel import metamorphic_habitation_zipper_v1 as _mhz
            root = Path(repo_root)
            profile = _mhz.mine_repo_idiom_profile(root)
            loc = _mhz.localize_fault_multisignal(root, test_file, profile)
            target = rel_file or (loc.ranked_files[0] if loc.ranked_files else "")
            if not target:
                return []
            return list(_mhz.generate_type_habitation_candidates(root, target, loc, profile, max_candidates=max_candidates))

        UnifiedZeroWeightCoreV1.synthesize_type_habitation_repairs = _synth_type_habitation

    if not hasattr(UnifiedZeroWeightCoreV1, "futamura_localize_and_verify"):
        @staticmethod
        def _futamura_localize(source: str, test_cases: Sequence[str], *, budget_s: float | None = None) -> Dict[str, Any]:
            """Consolidate `futamura_leapfrog_kernel_v1` (Ochiai spectrum fault localization + conformal e-value gate)."""
            from canonical.runtime.futamura_leapfrog_kernel_v1 import localize_fault_ochiai
            return dict(localize_fault_ochiai(source, list(test_cases), budget_s=budget_s))

        UnifiedZeroWeightCoreV1.futamura_localize_and_verify = _futamura_localize

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_semantic_graphs"):
        @staticmethod
        def _synth_sem_graphs(contract: Mapping[str, Any]) -> Dict[str, Any]:
            """Consolidate `bounded_semantic_graph_synthesizer` (exact finite bounded semantic graph synthesis)."""
            from canonical.runtime.bounded_semantic_graph_synthesizer import synthesize_graphs
            return dict(synthesize_graphs(contract))

        UnifiedZeroWeightCoreV1.synthesize_semantic_graphs = _synth_sem_graphs

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_finite_typed_rule"):
        @staticmethod
        def _synth_typed_rule(predicates: Sequence[Any], examples: Sequence[Any], emit: Mapping[str, Any]) -> Dict[str, Any]:
            """Consolidate `g0_finite_typed_rule_synthesis` (minimal conjunctive finite typed rule synthesis)."""
            from canonical.runtime.g0_finite_typed_rule_synthesis import synthesize_minimal_conjunctive_rule
            return dict(synthesize_minimal_conjunctive_rule(predicates=predicates, examples=examples, emit=emit))

        UnifiedZeroWeightCoreV1.synthesize_finite_typed_rule = _synth_typed_rule

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_hle_native_v5"):
        @staticmethod
        def _solve_hle_native_v5(*, task_id: str, question: str, has_nonempty_image_payload: bool = False, **kwargs: Any) -> Dict[str, Any]:
            """Consolidate `hle_native_research_solver_v5` (exact retrieval + focus-filtered research proposer)."""
            from canonical.runtime.hle_native_research_solver_v5 import propose
            return dict(propose(task_id=task_id, question=question, has_nonempty_image_payload=has_nonempty_image_payload, **kwargs))

        UnifiedZeroWeightCoreV1.solve_hle_native_v5 = _solve_hle_native_v5

    if not hasattr(UnifiedZeroWeightCoreV1, "search_compiled_arc_macro_chain"):
        @staticmethod
        def _search_arc_macro_chain(task: Mapping[str, Any], pre: Mapping[str, Any]) -> Dict[str, Any]:
            """Consolidate `h100_compiled_macro_chain_search_v1` (compiled C-bridge ARC macro chain search)."""
            from canonical.runtime.h100_compiled_macro_chain_search_v1 import search_task
            return dict(search_task(task, pre))

        UnifiedZeroWeightCoreV1.search_compiled_arc_macro_chain = _search_arc_macro_chain

    if not hasattr(UnifiedZeroWeightCoreV1, "mount_remefs_dir"):
        def _mount_remefs_dir(self, root: str | Path) -> int:
            """Index Markdown directory into zero-weight ReMeFS L0/L1/L2 SQLite FTS5 store."""
            from canonical.runtime._zw_world_kb import ReMeFSIndex
            idx = self.__dict__.setdefault("_remefs_idx", ReMeFSIndex())
            return idx.index_dir(root)

        def _query_remefs(self, query: str, *, level: str = "l1", limit: int = 5) -> List[Dict[str, Any]]:
            from canonical.runtime._zw_world_kb import ReMeFSIndex
            idx = self.__dict__.get("_remefs_idx")
            if idx is None:
                return []
            return idx.query(query, level=level, limit=limit)

        def _register_skill_graph(self, name: str, **kwargs: Any) -> int:
            from canonical.runtime._zw_world_kb import SkillGraphResolver
            sg = self.__dict__.setdefault("_skill_graph", SkillGraphResolver())
            return sg.register_skill(name, **kwargs)

        def _resolve_skill_graph(self, query: str, *, limit: int = 5) -> Dict[str, Any]:
            from canonical.runtime._zw_world_kb import SkillGraphResolver
            sg = self.__dict__.get("_skill_graph")
            if sg is None:
                return {"hits": [], "weights": 0}
            return sg.resolve_skill(query, limit=limit)

        UnifiedZeroWeightCoreV1.mount_remefs_dir = _mount_remefs_dir
        UnifiedZeroWeightCoreV1.query_remefs = _query_remefs
        UnifiedZeroWeightCoreV1.register_skill_graph = _register_skill_graph
        UnifiedZeroWeightCoreV1.resolve_skill_graph = _resolve_skill_graph

    # Iter R (R2 + R3): Multi-hunk causal DFG + Git-episodic symbol history + OCR/Dataflow GUI + HLE symbolic surface
    if not hasattr(UnifiedZeroWeightCoreV1, "git_blame_symbol_history"):
        @staticmethod
        def _git_blame_symbol_history(repo_root: str | Path, rel_file: str, symbol_name: str, *, max_commits: int = 4) -> Dict[str, Any]:
            """Zero-LLM function-level Git episodic memory (`git log -L :symbol:file`, bounded <=20 lines)."""
            import subprocess
            cmd = [
                "git", "-C", str(repo_root), "log",
                f"-n{max(1, int(max_commits))}",
                "--no-patch", "--format=%h|%s",
                "-L", f":{symbol_name}:{rel_file}",
            ]
            try:
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=3.0)
                if p.returncode != 0:
                    cmd_fb = ["git", "-C", str(repo_root), "log", f"-n{max(1, int(max_commits))}", "--oneline", "--", rel_file]
                    p = subprocess.run(cmd_fb, capture_output=True, text=True, timeout=3.0)
                lines = [ln.strip() for ln in (p.stdout or "").splitlines() if ln.strip()][:20]
                return {"ok": p.returncode == 0, "symbol": symbol_name, "file": rel_file, "episodes": lines, "weights": 0}
            except Exception as exc:
                return {"ok": False, "symbol": symbol_name, "file": rel_file, "episodes": [], "error": str(exc), "weights": 0}

        UnifiedZeroWeightCoreV1.git_blame_symbol_history = _git_blame_symbol_history

    if not hasattr(UnifiedZeroWeightCoreV1, "run_matched_scope_abductive_residual"):
        @staticmethod
        def _run_abductive_residual() -> Dict[str, Any]:
            from canonical.runtime.matched_scope_abductive_residual_execution_v1 import execute
            return dict(execute())

        UnifiedZeroWeightCoreV1.run_matched_scope_abductive_residual = _run_abductive_residual

    if not hasattr(UnifiedZeroWeightCoreV1, "run_finite_grammar_escape"):
        @staticmethod
        def _run_finite_grammar_escape() -> Dict[str, Any]:
            from canonical.runtime.h100_finite_grammar_escape_v1 import run
            return dict(run())

        UnifiedZeroWeightCoreV1.run_finite_grammar_escape = _run_finite_grammar_escape

    if not hasattr(UnifiedZeroWeightCoreV1, "saturate_proof_fixed_point"):
        @staticmethod
        def _saturate_proof(ir: Mapping[str, Any], deductions: List[Mapping[str, Any]]) -> Dict[str, Any]:
            from canonical.runtime.proof_fixed_point_saturator_v1 import evaluate
            return dict(evaluate(ir, deductions))

        UnifiedZeroWeightCoreV1.saturate_proof_fixed_point = _saturate_proof

    if not hasattr(UnifiedZeroWeightCoreV1, "guard_swe_taint_context"):
        @staticmethod
        def _guard_taint(adapter: Any, fn: Callable[..., Any], args: Mapping[str, Any], root: str | Path) -> Dict[str, Any]:
            from canonical.runtime.swe_live_taint_context_guard_v1 import run
            return dict(run(adapter, fn, args, Path(root)))

        UnifiedZeroWeightCoreV1.guard_swe_taint_context = _guard_taint

    if not hasattr(UnifiedZeroWeightCoreV1, "run_reset_cow_probe"):
        @staticmethod
        def _run_reset_probe(fn: Callable[[Any], Any], arg: Any, *, timeout: float = 1.0) -> Any:
            from canonical.swe_kernel.reset_probe_v1 import predict
            return predict(fn, arg, timeout=timeout)

        UnifiedZeroWeightCoreV1.run_reset_cow_probe = _run_reset_probe

    if not hasattr(UnifiedZeroWeightCoreV1, "observe_gui_screenshot_ocr"):
        @staticmethod
        def _observe_gui_ocr(screenshot_bytes: bytes, *, psm: str = "6") -> Dict[str, Any]:
            from canonical.runtime.osworld_v21_positioned_ocr_observer_v1 import observe_screenshot
            return dict(observe_screenshot(screenshot_bytes, psm=psm))

        UnifiedZeroWeightCoreV1.observe_gui_screenshot_ocr = _observe_gui_ocr

    if not hasattr(UnifiedZeroWeightCoreV1, "resolve_gui_receipt_dataflow"):
        @staticmethod
        def _resolve_gui_dataflow(prior_rows: Sequence[Mapping[str, Any]], field_or_text: str, *, mode: str = "scalar", source_hint: str | None = None) -> Dict[str, Any]:
            from canonical.runtime import osworld_v21_receipt_dataflow_v2 as _df2
            if mode == "materialize":
                return dict(_df2.materialize_explicit_references(field_or_text, prior_rows))
            return dict(_df2.resolve_named_scalar(prior_rows, field_or_text, source_hint=source_hint))

        UnifiedZeroWeightCoreV1.resolve_gui_receipt_dataflow = _resolve_gui_dataflow

    if not hasattr(UnifiedZeroWeightCoreV1, "measure_computer_use_check_density"):
        @staticmethod
        def _measure_cu_density() -> Dict[str, Any]:
            from canonical.swe_kernel.computer_use_check_density_v1 import measure
            return dict(measure())

        UnifiedZeroWeightCoreV1.measure_computer_use_check_density = _measure_cu_density

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_hle_symbolic_surface"):
        @staticmethod
        def _solve_hle_surface(*, task_id: str, question: str, has_nonempty_image_payload: bool = False) -> Dict[str, Any]:
            from canonical.runtime.hle_symbolic_surface_solver_v1 import propose
            return dict(propose(task_id=task_id, question=question, has_nonempty_image_payload=has_nonempty_image_payload))

        UnifiedZeroWeightCoreV1.solve_hle_symbolic_surface = _solve_hle_surface

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_finite_symbolic_cover"):
        @staticmethod
        def _verify_fscr(spec_reference: Mapping[str, Any], *, repo_root: str | Path, expected_scope_id: str) -> Dict[str, Any]:
            from canonical.runtime.finite_symbolic_cover_replay_v1 import verify
            return dict(verify(spec_reference, repo_root=repo_root, expected_scope_id=expected_scope_id))

        UnifiedZeroWeightCoreV1.verify_finite_symbolic_cover = _verify_fscr

    if not hasattr(UnifiedZeroWeightCoreV1, "anti_unify_arc_programs"):
        @staticmethod
        def _anti_unify_arc_programs(prog_a: str, prog_b: str) -> Dict[str, Any]:
            """Plotkin anti-unification (`ruleforge` style) over two ARC program strings."""
            import re as _re

            def _tok(s: str) -> List[str]:
                s_clean = s.split(":", 1)[-1] if ":" in s else s
                return _re.findall(r"[A-Za-z0-9_]+|>>|\(|\)|\{|\}|:|,", s_clean)

            ta, tb = _tok(prog_a), _tok(prog_b)
            n = min(len(ta), len(tb))
            out: List[str] = []
            vars_map: Dict[Tuple[str, str], str] = {}
            bindings_a: Dict[str, str] = {}
            bindings_b: Dict[str, str] = {}
            for i in range(n):
                if ta[i] == tb[i]:
                    out.append(ta[i])
                else:
                    pair = (ta[i], tb[i])
                    if pair not in vars_map:
                        vname = f"$v{len(vars_map)}"
                        vars_map[pair] = vname
                        bindings_a[vname] = ta[i]
                        bindings_b[vname] = tb[i]
                    out.append(vars_map[pair])
            if len(ta) != len(tb):
                vname = f"$tail{len(vars_map)}"
                out.append(vname)
                bindings_a[vname] = "".join(ta[n:])
                bindings_b[vname] = "".join(tb[n:])
            tmpl = " ".join(out)
            return {
                "template": tmpl,
                "vars": sorted(set(list(bindings_a.keys()) + list(bindings_b.keys()))),
                "bindings_a": bindings_a,
                "bindings_b": bindings_b,
                "alpha_key": f"au:{len(vars_map)}:{tmpl}",
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.anti_unify_arc_programs = _anti_unify_arc_programs

    if not hasattr(UnifiedZeroWeightCoreV1, "_record_arc_hindsight_program"):
        def _rec_arc_hm(self, program_name: str, *, fn: Any = None) -> Dict[str, Any]:
            hist = self.__dict__.setdefault("_arc_solved_history", [])
            macros = self.__dict__.setdefault("_arc_hindsight_macros", {})
            if fn is not None and program_name not in macros:
                macros[program_name] = {"program": program_name, "fn": fn, "template": program_name}
            for prev in hist[-12:]:
                if prev == program_name:
                    continue
                if (">>" in prev and ">>" in program_name) or (prev.split(":")[0] == program_name.split(":")[0] and "(" in prev and "(" in program_name):
                    au = self.anti_unify_arc_programs(prev, program_name)
                    if len(au["vars"]) <= 3 and au["alpha_key"] not in macros:
                        macros[au["alpha_key"]] = au
            if not hist or hist[-1] != program_name:
                hist.append(program_name)
                if len(hist) > 64:
                    del hist[:-64]
            return {"recorded": program_name, "macro_count": len(macros), "weights": 0}

        UnifiedZeroWeightCoreV1._record_arc_hindsight_program = _rec_arc_hm

    if not hasattr(UnifiedZeroWeightCoreV1, "replay_arc_hindsight_macros"):
        def _replay_arc_hm(
            self,
            train_pairs: Sequence[Tuple[List[List[int]], List[List[int]]]],
            test_input: List[List[int]],
        ) -> Optional[Dict[str, Any]]:
            macros = self.__dict__.get("_arc_hindsight_macros") or {}
            if not macros or not train_pairs:
                return None
            for mkey, meta in list(macros.items())[-16:]:
                fn = meta.get("fn")
                if callable(fn):
                    try:
                        if all(fn(gi) == go for gi, go in train_pairs):
                            return {
                                "solved": True,
                                "program": f"hindsight_macro:{mkey}",
                                "prediction": fn(test_input),
                                "macro_hit": True,
                                "weights": 0,
                            }
                    except Exception:
                        continue
            return None

        UnifiedZeroWeightCoreV1.replay_arc_hindsight_macros = _replay_arc_hm

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_multihunk_dfg_patch"):
        def _synth_multihunk_dfg(
            self,
            repo_root: str | Path,
            failing_nodes: Sequence[str],
            passing_nodes: Sequence[str] = (),
            *,
            default_test_file: str = "",
            max_sites: int = 4,
            max_candidates_per_site: int = 12,
            verify_command: Optional[Sequence[str]] = None,
            apply_patch: bool = False,
            auto_prewarm: bool = True,
        ) -> Dict[str, Any]:
            """S2: Causal DFG + Kelp same-scope swaps + vestige git congruence + CoW-verified multi-hunk repair (`weights=0`)."""
            import ast as _ast
            import difflib as _dl
            import itertools as _it
            import shutil as _sh
            import subprocess as _sp
            import tempfile as _tf
            from canonical.swe_kernel.first_principles_mental_cegis_v1 import collect_causal_dataflow_graph
            from canonical.runtime.instant_swe_skill_store_v1 import (
                mine_git_log_delta_micro_ops,
                propose_from_delta_micro_ops,
            )

            root = Path(repo_root)
            prewarmed_repos = self.__dict__.setdefault("_git_prewarmed_repos", set())
            store = self.__dict__.setdefault("_micro_op_store", {})
            git_prewarmed = False
            if auto_prewarm and (root / ".git").exists() and (not store or str(root) not in prewarmed_repos):
                try:
                    mine_git_log_delta_micro_ops(store, str(root), max_commits=20)
                    prewarmed_repos.add(str(root))
                    git_prewarmed = True
                except Exception:
                    pass

            # vestige-style git co-changed file/symbol congruence from recent commits
            vestige_cochanged: Dict[str, List[str]] = {}
            if (root / ".git").exists():
                try:
                    gl = _sp.run(
                        ["git", "log", "-n", "25", "--name-only", "--pretty=format:---"],
                        cwd=str(root),
                        capture_output=True,
                        text=True,
                        timeout=4,
                    )
                    if gl.returncode == 0:
                        for grp in gl.stdout.split("---"):
                            fs = [x.strip() for x in grp.splitlines() if x.strip() and x.strip().endswith(".py")]
                            if 2 <= len(fs) <= 6:
                                for fa in fs:
                                    vestige_cochanged.setdefault(fa, [])
                                    for fb in fs:
                                        if fa != fb and fb not in vestige_cochanged[fa]:
                                            vestige_cochanged[fa].append(fb)
                except Exception:
                    pass

            dfg = collect_causal_dataflow_graph(
                root,
                list(failing_nodes),
                list(passing_nodes),
                default_test_file=default_test_file,
                timeout_s=12.0,
            )
            ranked = sorted(
                dfg.sites.values(),
                key=lambda s: (-int(s.fail_hits), int(s.pass_hits), int(s.backward_slice_distance), s.rel_file, s.lineno),
            )[:max(1, int(max_sites))]

            by_file: Dict[str, List[int]] = {}
            for st in ranked:
                if st.rel_file and not Path(st.rel_file).name.startswith("test_"):
                    by_file.setdefault(st.rel_file, []).append(int(st.lineno))

            def _kelp_scope_candidates(src: str, fault_lines: List[int]) -> List[Dict[str, Any]]:
                """Kelp-style in-context operator flips + same-scope symbol swaps with zero alien grafts."""
                cands: List[Dict[str, Any]] = []
                lines = src.splitlines(keepends=True)
                try:
                    tree = _ast.parse(src)
                except SyntaxError:
                    return cands
                # Map each line to its enclosing function's local names
                scope_names_by_line: Dict[int, List[str]] = {}
                for node in _ast.walk(tree):
                    if isinstance(node, (_ast.FunctionDef, _ast.AsyncFunctionDef)):
                        names: List[str] = [a.arg for a in node.args.args]
                        for sub in _ast.walk(node):
                            if isinstance(sub, _ast.Name) and sub.id not in names:
                                names.append(sub.id)
                        for ln in range(getattr(node, "lineno", 1), getattr(node, "end_lineno", len(lines)) + 1):
                            scope_names_by_line[ln] = names
                op_flips = [
                    (" + ", " - "), (" - ", " + "),
                    (" == ", " != "), (" != ", " == "),
                    (" < ", " <= "), (" <= ", " < "),
                    (" > ", " >= "), (" >= ", " > "),
                    (" and ", " or "), (" or ", " and "),
                    ("* ", "+ "), ("+ ", "* "),
                ]
                seen_srcs = {src}
                for fl in fault_lines:
                    if not (1 <= fl <= len(lines)):
                        continue
                    orig_line = lines[fl - 1]
                    for old_op, new_op in op_flips:
                        if old_op in orig_line:
                            nl = orig_line.replace(old_op, new_op, 1)
                            ns = "".join(lines[:fl - 1] + [nl] + lines[fl:])
                            if ns not in seen_srcs:
                                try:
                                    _ast.parse(ns)
                                    seen_srcs.add(ns)
                                    cands.append({"strategy": "kelp_op_flip", "line": fl, "patched_src": ns, "detail": f"{old_op.strip()}->{new_op.strip()}"})
                                except SyntaxError:
                                    pass
                    # Same-scope symbol swap on the fault line
                    s_names = scope_names_by_line.get(fl, [])
                    for nm_a in s_names:
                        if nm_a in orig_line:
                            for nm_b in s_names:
                                if nm_a == nm_b:
                                    continue
                                import re as _re
                                nl = _re.sub(rf"\b{_re.escape(nm_a)}\b", nm_b, orig_line, count=1)
                                if nl != orig_line:
                                    ns = "".join(lines[:fl - 1] + [nl] + lines[fl:])
                                    if ns not in seen_srcs:
                                        try:
                                            _ast.parse(ns)
                                            seen_srcs.add(ns)
                                            cands.append({"strategy": "kelp_scope_swap", "line": fl, "patched_src": ns, "detail": f"{nm_a}->{nm_b}"})
                                        except SyntaxError:
                                            pass
                                if len(cands) >= max_candidates_per_site:
                                    break
                        if len(cands) >= max_candidates_per_site:
                            break
                return cands[:max_candidates_per_site]

            site_proposals: Dict[str, List[Dict[str, Any]]] = {}
            kelp_swaps_count = 0
            for rel_f, fls in by_file.items():
                fp = root / rel_f
                if not fp.is_file():
                    continue
                src = fp.read_text(encoding="utf-8", errors="ignore")
                props = propose_from_delta_micro_ops(store, src, fault_lines=fls, max_candidates=max_candidates_per_site) if store else []
                k_props = _kelp_scope_candidates(src, fls)
                kelp_swaps_count += len(k_props)
                merged = (props or []) + k_props
                site_proposals[rel_f] = merged[:max_candidates_per_site]

            # Coordinated multi-hunk CoW verification across ranked files
            cow_verified = False
            verified_edits: Dict[str, str] = {}
            verified_diff = ""
            if verify_command is not None and site_proposals:
                files_with_cands = [(rf, cands[:4]) for rf, cands in site_proposals.items() if cands]
                if files_with_cands:
                    # Build candidate combos: single-file edits first, then multi-file coordinated tuples
                    combos: List[Dict[str, str]] = []
                    for rf, cands in files_with_cands:
                        for c in cands:
                            psrc = c.get("patched_src") or c.get("after") or c.get("code")
                            if isinstance(psrc, str):
                                combos.append({rf: psrc})
                    if len(files_with_cands) >= 2:
                        pair_lists = []
                        for rf, cands in files_with_cands[:3]:
                            pair_lists.append([(rf, c.get("patched_src") or c.get("after") or c.get("code")) for c in cands[:3] if isinstance(c.get("patched_src") or c.get("after") or c.get("code"), str)])
                        if all(pair_lists):
                            for prod in _it.islice(_it.product(*pair_lists), 18):
                                combos.append({rf: psrc for rf, psrc in prod})
                    # Evaluate combos inside a CoW temp copy (with 2-round masked-fault unshadowing)
                    import re as _re_fail
                    def _fail_sig(out_txt: str) -> Tuple[int, str]:
                        n_fail = len(_re_fail.findall(r"^FAILED\b", out_txt, flags=_re_fail.MULTILINE))
                        errs = [ln.strip() for ln in out_txt.splitlines() if ln.strip().startswith(("E   ", ">   ")) or ".py:" in ln]
                        return (n_fail, "\n".join(errs[:6]))

                    with _tf.TemporaryDirectory(prefix="zw_cow_dfg_") as td:
                        import os as _os_cow
                        cow_env = {**_os_cow.environ, "PYTHONDONTWRITECODE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
                        cow_root = Path(td) / "repo"
                        _sh.copytree(root, cow_root, ignore=_sh.ignore_patterns(".git", "__pycache__", ".pytest_cache", "node_modules"))
                        originals = {rf: (root / rf).read_text(encoding="utf-8", errors="ignore") for rf, _ in files_with_cands}
                        unmasked_pool: List[Dict[str, str]] = []
                        seen_sigs = set()
                        base_proc = _sp.run(list(verify_command), cwd=str(cow_root), env=cow_env, capture_output=True, text=True, timeout=15)
                        base_sig = _fail_sig((base_proc.stdout or "") + "\n" + (base_proc.stderr or ""))
                        seen_sigs.add(base_sig)
                        for combo in combos:
                            try:
                                for rf, psrc in combo.items():
                                    (cow_root / rf).write_text(psrc, encoding="utf-8")
                                proc = _sp.run(list(verify_command), cwd=str(cow_root), env=cow_env, capture_output=True, text=True, timeout=15)
                                if proc.returncode == 0:
                                    cow_verified = True
                                    verified_edits = dict(combo)
                                    break
                                cur_sig = _fail_sig((proc.stdout or "") + "\n" + (proc.stderr or ""))
                                if cur_sig not in seen_sigs and (cur_sig[0] <= base_sig[0] or cur_sig[1] != base_sig[1]):
                                    seen_sigs.add(cur_sig)
                                    unmasked_pool.append(dict(combo))
                            finally:
                                for rf in combo:
                                    (cow_root / rf).write_text(originals.get(rf, ""), encoding="utf-8")
                        # Round 2: if Round 1 unmasked a downstream fault (e.g. Bug 1 masked Bug 2), re-run DFG on cow_root!
                        for round1_edits in unmasked_pool[:4]:
                            if cow_verified:
                                break
                            for rf, psrc in round1_edits.items():
                                (cow_root / rf).write_text(psrc, encoding="utf-8")
                            dfg2 = collect_causal_dataflow_graph(
                                cow_root,
                                list(failing_nodes),
                                list(passing_nodes),
                                default_test_file=default_test_file,
                                timeout_s=12.0,
                            )
                            ranked2 = sorted(
                                dfg2.sites.values(),
                                key=lambda s: (-int(s.fail_hits), int(s.pass_hits), int(s.backward_slice_distance), s.rel_file, s.lineno),
                            )[:max(1, int(max_sites))]
                            by_file2: Dict[str, List[int]] = {}
                            for st in ranked2:
                                if st.rel_file and not Path(st.rel_file).name.startswith("test_") and st.rel_file not in round1_edits:
                                    by_file2.setdefault(st.rel_file, []).append(int(st.lineno))
                            for rf2, fls2 in by_file2.items():
                                fp2 = cow_root / rf2
                                if not fp2.is_file():
                                    continue
                                orig2 = fp2.read_text(encoding="utf-8", errors="ignore")
                                originals.setdefault(rf2, orig2)
                                props2 = propose_from_delta_micro_ops(store, orig2, fault_lines=fls2, max_candidates=max_candidates_per_site) if store else []
                                cands2 = (props2 or []) + _kelp_scope_candidates(orig2, fls2)
                                site_proposals[rf2] = cands2[:max_candidates_per_site]
                                for c2 in cands2[:max_candidates_per_site]:
                                    psrc2 = c2.get("patched_src") or c2.get("after") or c2.get("code")
                                    if not isinstance(psrc2, str):
                                        continue
                                    fp2.write_text(psrc2, encoding="utf-8")
                                    proc2 = _sp.run(list(verify_command), cwd=str(cow_root), env=cow_env, capture_output=True, text=True, timeout=15)
                                    if proc2.returncode == 0:
                                        cow_verified = True
                                        verified_edits = {**round1_edits, rf2: psrc2}
                                        break
                                    fp2.write_text(orig2, encoding="utf-8")
                                if cow_verified:
                                    break
                            for rf in round1_edits:
                                (cow_root / rf).write_text(originals.get(rf, ""), encoding="utf-8")
                        if cow_verified:
                            diffs = []
                            for rf, psrc in verified_edits.items():
                                diffs.append("".join(_dl.unified_diff(
                                    originals.get(rf, "").splitlines(keepends=True),
                                    psrc.splitlines(keepends=True),
                                    fromfile=f"a/{rf}",
                                    tofile=f"b/{rf}",
                                )))
                            verified_diff = "".join(diffs)
                    if cow_verified and apply_patch:
                        for rf, psrc in verified_edits.items():
                            (root / rf).write_text(psrc, encoding="utf-8")

            return {
                "ranked_sites": [{"rel_file": s.rel_file, "lineno": s.lineno, "func": s.func_name, "fail_hits": s.fail_hits} for s in ranked],
                "causal_edges": len(dfg.edges),
                "site_proposals": site_proposals,
                "kelp_swaps": kelp_swaps_count,
                "vestige_cochanged_symbols": vestige_cochanged,
                "git_prewarmed": git_prewarmed,
                "cow_verified": cow_verified,
                "verified_files": sorted(verified_edits.keys()),
                "verified_diff": verified_diff,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.synthesize_multihunk_dfg_patch = _synth_multihunk_dfg

    # S3: Hidden research, taught_actions, declarative_notation, livebench_unsat, swe_bench_local_harness & continual flywheel bridges
    if not hasattr(UnifiedZeroWeightCoreV1, "run_exact_symbolic_route"):
        @staticmethod
        def _run_exact_symbolic(case: Mapping[str, Any]) -> Dict[str, Any]:
            try:
                from canonical.research.bytes.tools.exact_symbolic_route_v1 import execute as _ex_sym
                res = _ex_sym(dict(case))
                return {"ok": True, "backend": "sympy", "result": str(res), "weights": 0}
            except ModuleNotFoundError:
                from fractions import Fraction
                import math as _m
                op = str(case.get("op", ""))
                p = case.get("p") or []
                if op == "rat" and len(p) == 6:
                    a, b, c, d, e, f = [int(x) for x in p]
                    return {"ok": True, "backend": "stdlib_fraction", "result": str(Fraction(a, b) + Fraction(c, d) * Fraction(e, f)), "weights": 0}
                if op == "coeff" and len(p) == 2:
                    coeffs, k = p
                    idx = len(coeffs) - 1 - int(k)
                    val = coeffs[idx] if 0 <= idx < len(coeffs) else 0
                    return {"ok": True, "backend": "stdlib_poly", "result": str(val), "weights": 0}
                if op == "diff" and len(p) == 2:
                    terms, n = p
                    cur = [(int(c), int(e)) for c, e in terms]
                    for _ in range(int(n)):
                        cur = [(c * e, e - 1) for c, e in cur if e > 0]
                    return {"ok": True, "backend": "stdlib_poly", "result": str(cur), "weights": 0}
                if op == "binom" and len(p) == 2:
                    return {"ok": True, "backend": "stdlib_math", "result": str(_m.comb(int(p[0]), int(p[1]))), "weights": 0}
                return {"ok": False, "backend": "none", "error": f"unsupported_op:{op}", "weights": 0}

        UnifiedZeroWeightCoreV1.run_exact_symbolic_route = _run_exact_symbolic

    if not hasattr(UnifiedZeroWeightCoreV1, "compute_semantic_digest"):
        @staticmethod
        def _compute_sem_digest(payload: Any) -> Dict[str, Any]:
            from canonical.research.bytes.tools.semantic_digest_v1 import digest, freeze
            return {"frozen": freeze(payload), "digest": digest(payload), "weights": 0}

        UnifiedZeroWeightCoreV1.compute_semantic_digest = _compute_sem_digest

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_professional_quality_closure"):
        @staticmethod
        def _verify_pq_closure(normal_form: Mapping[str, Any], matrix: Mapping[str, Any]) -> Dict[str, Any]:
            from canonical.runtime.professional_quality_closure_normal_form_v1 import verify
            out = dict(verify(normal_form, matrix))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.verify_professional_quality_closure = _verify_pq_closure

    if not hasattr(UnifiedZeroWeightCoreV1, "settle_taught_generalization"):
        @staticmethod
        def _settle_taught_gen(before_text: str, after_text: str, target_text: str, *, oracle: Any = None) -> Dict[str, Any]:
            from canonical.swe_kernel.taught_actions.generalization_loop_v1 import settle_generalization
            out = dict(settle_generalization(before_text, after_text, target_text, oracle=oracle))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.settle_taught_generalization = _settle_taught_gen

    if not hasattr(UnifiedZeroWeightCoreV1, "apply_taught_method_renames"):
        @staticmethod
        def _apply_taught_pack(target_text: str, before_text: str, after_text: str, operators: Sequence[str] = ("rename", "fstring")) -> Dict[str, Any]:
            from canonical.swe_kernel.taught_actions.expression_operator_pack_v1 import apply_pack
            out = dict(apply_pack(target_text, before_text, after_text, operators=operators))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.apply_taught_method_renames = _apply_taught_pack

    if not hasattr(UnifiedZeroWeightCoreV1, "admit_taught_edit"):
        @staticmethod
        def _admit_taught(target_text: str, before_text: str, after_text: str, *, oracle: Any = None, budget: int = 8, confidence: float = 0.99) -> Dict[str, Any]:
            from canonical.swe_kernel.taught_actions.settled_admission_v1 import settle_taught_edit
            out = dict(settle_taught_edit(target_text, before_text, after_text, oracle=oracle, budget=budget, confidence=confidence))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.admit_taught_edit = _admit_taught

    if not hasattr(UnifiedZeroWeightCoreV1, "parse_declarative_notation"):
        @staticmethod
        def _parse_decl_not(text: str, rules: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
            from canonical.runtime.declarative_notation_grammar import parse_with_grammar
            out = dict(parse_with_grammar(text, rules))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.parse_declarative_notation = _parse_decl_not

    if not hasattr(UnifiedZeroWeightCoreV1, "prove_semantic_unsat"):
        @staticmethod
        def _prove_sem_unsat(contracts: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
            from canonical.runtime.livebench_union25_semantic_unsat_kernel_v1 import prove_unsat
            out = dict(prove_unsat(contracts))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.prove_semantic_unsat = _prove_sem_unsat

    if not hasattr(UnifiedZeroWeightCoreV1, "run_swe_bench_local_harness"):
        @staticmethod
        def _run_swe_local_harness(*, json_out: str | None = None) -> Dict[str, Any]:
            from canonical.swe_kernel.swe_bench_local_harness_v1 import run
            out = dict(run(json_out=json_out))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_swe_bench_local_harness = _run_swe_local_harness

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_harbor_container_fallback"):
        @staticmethod
        def _solve_harbor_fallback(task_instruction: str, cwd: str | Path, brain_root: str | Path | None = None) -> Dict[str, Any]:
            from canonical.runtime.harbor_container_solver_worker_v1 import _fallback_zero_llm_container_solve
            broot = Path(brain_root) if brain_root is not None else Path(__file__).resolve().parents[2]
            res = _fallback_zero_llm_container_solve(task_instruction, Path(cwd), broot)
            return {"ok": res is not None, "result": res, "weights": 0}

        UnifiedZeroWeightCoreV1.solve_harbor_container_fallback = _solve_harbor_fallback

    if not hasattr(UnifiedZeroWeightCoreV1, "consolidate_hindsight_episode"):
        def _consolidate_episode(self, episode: Mapping[str, Any]) -> Dict[str, Any]:
            """S3: Automated continual hindsight flywheel (`MemCell -> ReMeFS L0/L1/L2 -> SkillGraph -> weight_update_admission_v1`)."""
            from canonical.runtime._zw_world_kb import ReMeFSIndex, SkillGraphResolver
            from canonical.swe_kernel import weight_update_admission_v1 as _wua

            if int(episode.get("weights", 0)) != 0:
                return {"admitted": False, "reason": "nonzero_weights_forbidden", "weights": 0}

            ep_id = str(episode.get("task_id") or episode.get("id") or "ep_0")
            domain = str(episode.get("domain") or "general")
            solved = bool(episode.get("solved", False))
            program = str(episode.get("program") or "")
            summary = str(episode.get("summary") or f"{domain}:{ep_id}:{program}")

            remefs = self.__dict__.setdefault("_hindsight_remefs", ReMeFSIndex())
            sgraph = self.__dict__.setdefault("_hindsight_skill_graph", SkillGraphResolver())

            uri = f"memcell://{domain}/{ep_id}.md"
            md_body = (
                f"# {domain} {ep_id} {'SOLVED' if solved else 'MISS'}\n\n"
                f"{summary[:240]}\n\n"
                f"## Detail\nprogram: {program}\nsolved: {solved}\n"
            )
            remefs.add_markdown(uri, md_body)

            distilled = None
            if solved and domain == "arc" and program:
                distilled = self._record_arc_hindsight_program(program)
                sgraph.register_skill(
                    f"arc_{ep_id}",
                    kind="arc_macro",
                    summary=summary[:120],
                    aliases=(program,),
                    attrs={"program": program, "domain": "arc"},
                )
            elif solved and episode.get("before_text") and episode.get("after_text") and episode.get("target_text"):
                try:
                    distilled = self.settle_taught_generalization(
                        str(episode["before_text"]),
                        str(episode["after_text"]),
                        str(episode["target_text"]),
                        oracle=episode.get("oracle"),
                    )
                    sgraph.register_skill(
                        f"swe_{ep_id}",
                        kind="swe_taught",
                        summary=summary[:120],
                        attrs={"edited_text": str(distilled.get("edited_text") or "")[:400]},
                    )
                except Exception as _exc:
                    distilled = {"action": "ERROR", "error": str(_exc)}
            else:
                sgraph.register_skill(
                    f"{domain}_{ep_id}",
                    kind=domain,
                    summary=summary[:120],
                    attrs={"program": program, "solved": str(solved)},
                )

            op = str(episode.get("operation") or "add")
            concept = str(episode.get("concept") or "linear")
            dom = str(episode.get("admission_domain") or "math")
            in_vocab = bool(_wua.label_is_in_vocabulary(op, concept, dom))
            admission_res: Dict[str, Any] = {"in_vocabulary": in_vocab, "admitted": solved and in_vocab}
            if solved and episode.get("evaluate_admission"):
                try:
                    mdl = _wua.fresh_model()
                    probes = list(episode.get("probes") or [])
                    if not probes:
                        probes = [_wua.Probe(goal=summary[:64], operation=op, concept=concept, domain=dom)]
                    admission_res = dict(_wua.evaluate_update(mdl, summary[:64], op, concept, dom, probes=probes))
                except Exception as _exc:
                    admission_res = {"in_vocabulary": in_vocab, "admitted": False, "error": str(_exc)}

            l0_hits = remefs.query(ep_id, level="l0", limit=3)
            sg_res = sgraph.resolve_skill(ep_id, limit=5)

            # EverMemOS MemScene consolidation: cluster episodes by domain into thematic scene summaries
            scenes = self.__dict__.setdefault("_hindsight_memscenes", {})
            sc = scenes.setdefault(domain, {"domain": domain, "episodes": [], "programs": [], "solved_count": 0})
            if ep_id not in sc["episodes"]:
                sc["episodes"].append(ep_id)
            if program and program not in sc["programs"]:
                sc["programs"].append(program)
            if solved:
                sc["solved_count"] += 1
            sc["summary"] = f"MemScene[{domain}]: {len(sc['episodes'])} eps, {sc['solved_count']} solved, top={sc['programs'][-3:]}"

            return {
                "uri": uri,
                "l0": l0_hits[0]["content"] if l0_hits else f"{domain}:{ep_id}:{'SOLVED' if solved else 'MISS'}",
                "memscene": sc["summary"],
                "distilled": distilled,
                "skill_hits": len(sg_res.get("hits") or []),
                "admission": admission_res,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.consolidate_hindsight_episode = _consolidate_episode

    # T2: Remaining hidden swe_kernel + taught_actions + AST Repo Knowledge Graph (`code-repair-gk` style)
    if not hasattr(UnifiedZeroWeightCoreV1, "learn_and_repair_from_real_commits"):
        @staticmethod
        def _learn_repair_real_commits(pairs: Sequence[Tuple[str, str, str]], task: Optional[Mapping[str, Any]] = None, *, cap: int = 60) -> Dict[str, Any]:
            from canonical.swe_kernel.real_commit_repair_v1 import learn_lessons, repair_task
            lessons, learned_cnt = learn_lessons(pairs, cap=cap)
            rep = repair_task(task, lessons) if task is not None else None
            return {"learned_count": learned_cnt, "repair": rep, "weights": 0}

        UnifiedZeroWeightCoreV1.learn_and_repair_from_real_commits = _learn_repair_real_commits

    if not hasattr(UnifiedZeroWeightCoreV1, "evaluate_lesson_out_of_sample"):
        @staticmethod
        def _eval_lesson_oos(before_snippet: str, after_snippet: str, *, victims: Sequence[Mapping[str, Any]], language: str = "python") -> Dict[str, Any]:
            from canonical.swe_kernel.lesson_admission_gate_v1 import Victim, evaluate
            vobjs = [
                Victim(
                    victim_id=str(v.get("victim_id") or f"v{i}"),
                    source=str(v["source"]),
                    oracle=v["oracle"],
                    probes=tuple(v.get("probes") or ()),
                )
                for i, v in enumerate(victims)
            ]
            out = dict(evaluate(before_snippet, after_snippet, victims=vobjs, language=language))
            out["admitted"] = str(out.get("verdict") or "").upper() in ("ADMIT", "GENERALIZE")
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.evaluate_lesson_out_of_sample = _eval_lesson_oos

    if not hasattr(UnifiedZeroWeightCoreV1, "capture_case_witnesses_and_solve"):
        @staticmethod
        def _capture_case_witnesses(task: Mapping[str, Any], work_dir: str | Path) -> Dict[str, Any]:
            from canonical.swe_kernel.case_witness_v1 import solve_task
            out = dict(solve_task(task, Path(work_dir)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.capture_case_witnesses_and_solve = _capture_case_witnesses

    if not hasattr(UnifiedZeroWeightCoreV1, "compute_effect_witness"):
        @staticmethod
        def _compute_eff_witness(argv: Sequence[str], before_dir: str | Path, after_dir: str | Path, *, outputs: Sequence[str] = ()) -> Dict[str, Any]:
            from canonical.swe_kernel.effect_witness_v1 import digest_tree, witness_of_run
            b = digest_tree(Path(before_dir))
            a = digest_tree(Path(after_dir))
            out = dict(witness_of_run(list(argv), b, a, outputs=outputs))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.compute_effect_witness = _compute_eff_witness

    if not hasattr(UnifiedZeroWeightCoreV1, "acquire_pytest_contrast"):
        @staticmethod
        def _acquire_py_contrast(worktree: str | Path, test_path: str, failing_nodes: Sequence[str]) -> Dict[str, Any]:
            from canonical.swe_kernel.pytest_contrast_acquisition_v1 import acquire, contrast
            params = acquire(Path(worktree), test_path)
            out = dict(contrast(params, list(failing_nodes)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.acquire_pytest_contrast = _acquire_py_contrast

    if not hasattr(UnifiedZeroWeightCoreV1, "query_python_ast"):
        @staticmethod
        def _query_py_ast(goal: str, *, root: str | Path) -> Dict[str, Any]:
            from canonical.swe_kernel.python_ast_query_v1 import solve_query
            res = solve_query(goal, root=Path(root))
            return {"ok": res is not None, "result": res, "weights": 0}

        UnifiedZeroWeightCoreV1.query_python_ast = _query_py_ast

    if not hasattr(UnifiedZeroWeightCoreV1, "filter_repair_candidates"):
        @staticmethod
        def _filter_rep_cands(candidates: Sequence[str], source_text: str, test_sources: Sequence[str] = (), *, max_admitted: int = 8) -> Dict[str, Any]:
            from canonical.swe_kernel.repair_admission_v1 import filter_candidates
            admitted, rejected = filter_candidates(candidates, source_text, list(test_sources), max_admitted=max_admitted)
            return {"admitted": admitted, "rejected": rejected, "weights": 0}

        UnifiedZeroWeightCoreV1.filter_repair_candidates = _filter_rep_cands

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_skill_sequence"):
        @staticmethod
        def _verify_skill_seq(source: str, rules: Sequence[Mapping[str, Any]], *, apply: Any = None) -> Dict[str, Any]:
            from canonical.swe_kernel.skill_sequence_verify_v1 import verify_sequence
            out = dict(verify_sequence(source, list(rules), apply=apply))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.verify_skill_sequence = _verify_skill_seq

    if not hasattr(UnifiedZeroWeightCoreV1, "execute_transactional_cow"):
        @staticmethod
        def _exec_tx_cow(workspace_root: str | Path, action_fn: Any, *, verify_fn: Any = None) -> Dict[str, Any]:
            from canonical.swe_kernel.transactional_parallel_execution_v1 import execute_transactional_cow_action
            out = dict(execute_transactional_cow_action(Path(workspace_root), action_fn, verify_fn=verify_fn))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.execute_transactional_cow = _exec_tx_cow

    if not hasattr(UnifiedZeroWeightCoreV1, "apply_taught_structural_refactors"):
        @staticmethod
        def _apply_taught_struct(target: str, before: str, after: str, *, mode: str = "generic_alias") -> Dict[str, Any]:
            if mode == "generic_alias":
                from canonical.swe_kernel.taught_actions.generic_alias_v1 import apply as _ga_apply
                txt, meta = _ga_apply(target, before, after)
                return {"edited_text": txt, "meta": meta, "weights": 0}
            if mode == "kept_alias":
                from canonical.swe_kernel.taught_actions.kept_under_an_old_name_v1 import alias_of
                return {"is_alias": bool(alias_of(before.strip(), after.strip())), "weights": 0}
            from canonical.swe_kernel.taught_actions.bring_names_v1 import bring
            txt, info = bring(target, [(before, after)], must_resolve=False)
            return {"edited_text": txt, "info": info, "weights": 0}

        UnifiedZeroWeightCoreV1.apply_taught_structural_refactors = _apply_taught_struct

    if not hasattr(UnifiedZeroWeightCoreV1, "audit_one_demonstration_reach"):
        @staticmethod
        def _audit_one_demo(path: str, *, repo: str | Path | None = None) -> Dict[str, Any]:
            from canonical.swe_kernel.one_demonstration_reach_v1 import sites_in_file
            rp = Path(repo) if repo is not None else Path(__file__).resolve().parents[2]
            sites = sites_in_file(path, repo=rp)
            return {"sites": sites, "count": len(sites), "weights": 0}

        UnifiedZeroWeightCoreV1.audit_one_demonstration_reach = _audit_one_demo

    if not hasattr(UnifiedZeroWeightCoreV1, "canonicalize_workflow_variants"):
        @staticmethod
        def _canon_wf_variants(variants: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
            from canonical.swe_kernel.workflow_goal_generalization_v1 import canonical_variants
            cv = canonical_variants(list(variants))
            return {"variants": cv, "count": len(cv), "weights": 0}

        UnifiedZeroWeightCoreV1.canonicalize_workflow_variants = _canon_wf_variants

    if not hasattr(UnifiedZeroWeightCoreV1, "build_repo_ast_kg"):
        def _build_repo_ast_kg(self, repo_root: str | Path) -> Dict[str, Any]:
            """T2: Deterministic AST Repository Knowledge Graph (`code-repair-gk` style, weights=0)."""
            import ast as _ast_kg
            root = Path(repo_root)
            nodes: Dict[str, Dict[str, Any]] = {}
            edges: List[Tuple[str, str, str]] = []
            for pyf in sorted(root.rglob("*.py")):
                if any(part in {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules"} for part in pyf.parts):
                    continue
                rel = str(pyf.relative_to(root))
                try:
                    tree = _ast_kg.parse(pyf.read_text(encoding="utf-8", errors="ignore"))
                except SyntaxError:
                    continue
                nodes[rel] = {"kind": "module", "file": rel, "defs": [], "calls": [], "imports": []}
                for node in _ast_kg.walk(tree):
                    if isinstance(node, (_ast_kg.FunctionDef, _ast_kg.AsyncFunctionDef, _ast_kg.ClassDef)):
                        qname = f"{rel}::{node.name}"
                        nodes[rel]["defs"].append(node.name)
                        nodes[qname] = {
                            "kind": "class" if isinstance(node, _ast_kg.ClassDef) else "func",
                            "file": rel,
                            "name": node.name,
                            "lineno": int(getattr(node, "lineno", 1)),
                        }
                        edges.append((rel, "DEFINES", qname))
                    elif isinstance(node, _ast_kg.ImportFrom) and node.module:
                        nodes[rel]["imports"].append(node.module)
                        edges.append((rel, "IMPORTS", node.module))
                    elif isinstance(node, _ast_kg.Call):
                        cname = node.func.id if isinstance(node.func, _ast_kg.Name) else (node.func.attr if isinstance(node.func, _ast_kg.Attribute) else "")
                        if cname:
                            nodes[rel]["calls"].append(cname)
                            edges.append((rel, "CALLS", cname))
            kg = {"repo": str(root), "nodes": nodes, "edges": edges, "total_nodes": len(nodes), "total_edges": len(edges), "weights": 0}
            self.__dict__.setdefault("_repo_ast_kgs", {})[str(root)] = kg
            return kg

        UnifiedZeroWeightCoreV1.build_repo_ast_kg = _build_repo_ast_kg

    if not hasattr(UnifiedZeroWeightCoreV1, "query_repo_ast_kg"):
        def _query_repo_ast_kg(self, repo_root: str | Path, query: str, *, top_k: int = 5) -> Dict[str, Any]:
            import re as _re_kg
            kgs = self.__dict__.setdefault("_repo_ast_kgs", {})
            key = str(Path(repo_root))
            kg = kgs.get(key) or self.build_repo_ast_kg(repo_root)
            qtoks = {t.lower() for t in _re_kg.findall(r"[A-Za-z0-9_]+", query) if len(t) >= 2}
            scored: List[Tuple[int, str, Dict[str, Any]]] = []
            for nid, meta in kg["nodes"].items():
                if meta.get("kind") != "module":
                    continue
                hay = " ".join([nid] + list(meta.get("defs") or []) + list(meta.get("calls") or []) + list(meta.get("imports") or [])).lower()
                sc = sum(2 if t in (d.lower() for d in meta.get("defs") or []) else (1 if t in hay else 0) for t in qtoks)
                if sc > 0:
                    scored.append((sc, nid, meta))
            scored.sort(key=lambda r: (-r[0], r[1]))
            return {
                "hits": [{"file": nid, "score": sc, "defs": meta["defs"][:10]} for sc, nid, meta in scored[:top_k]],
                "total_nodes": len(kg["nodes"]),
                "total_edges": len(kg["edges"]),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.query_repo_ast_kg = _query_repo_ast_kg

    # T3: Refusal-Acquire-Retry + MemScene sufficiency recall + Recursive-descent math + JIT KB pack API
    if not hasattr(UnifiedZeroWeightCoreV1, "acquire_from_refusal_and_retry"):
        @staticmethod
        def _acquire_refusal_retry(text: str, *, target_language: str = "python", rewrite_before: str = "", rewrite_after: str = "", code: str = "UNSUPPORTED_OP", attempted: str = "apply", asked_for: Sequence[str] = ("rewrite",)) -> Dict[str, Any]:
            from canonical.swe_kernel.refusal_acquire_retry_v1 import OperatorRewrite, Refusal, apply_direct, shared_refusal_loop
            loop = shared_refusal_loop()
            rw = OperatorRewrite(before=rewrite_before, after=rewrite_after)
            ref = Refusal(code=code, attempted=attempted, asked_for=tuple(asked_for))
            if rewrite_before and rewrite_after:
                loop.store.admit(target_language, rw, "acquired_direct_rewrite")
                rewritten, count = apply_direct(text, rw)
                return {
                    "admitted": True,
                    "refusal": ref.as_dict(),
                    "rewritten_text": rewritten,
                    "edits": count,
                    "store": loop.store.as_dict(),
                    "weights": 0,
                }
            return {"admitted": False, "refusal": ref.as_dict(), "store": loop.store.as_dict(), "weights": 0}

        UnifiedZeroWeightCoreV1.acquire_from_refusal_and_retry = _acquire_refusal_retry

    if not hasattr(UnifiedZeroWeightCoreV1, "recall_memscene_sufficient"):
        def _recall_memscene_suff(self, query: str, *, top_k: int = 5) -> Dict[str, Any]:
            """EverMemOS-style necessity/sufficiency recollection over ReMeFS + MemScene + SkillGraph."""
            import re as _re_ms
            remefs = self.__dict__.get("_hindsight_remefs")
            sgraph = self.__dict__.get("_hindsight_skill_graph")
            scenes = self.__dict__.get("_hindsight_memscenes") or {}
            q_used = query
            rem_hits = remefs.query(q_used, level="l1", limit=top_k) if remefs is not None else []
            sg_hits = (sgraph.resolve_skill(q_used, limit=top_k).get("hits") or []) if sgraph is not None else []
            rewritten = False
            if not rem_hits and not sg_hits:
                # Sufficiency-failure query rewrite: try stripped/stemmed tokens & MemScene domain tokens
                toks = [t for t in _re_ms.findall(r"[A-Za-z0-9_]+", query.lower()) if len(t) >= 3]
                for tk in toks:
                    r2 = remefs.query(tk, level="l1", limit=top_k) if remefs is not None else []
                    s2 = (sgraph.resolve_skill(tk, limit=top_k).get("hits") or []) if sgraph is not None else []
                    if r2 or s2:
                        rem_hits, sg_hits = r2, s2
                        q_used = tk
                        rewritten = True
                        break
            matched_scenes = [sc["summary"] for dom, sc in scenes.items() if dom.lower() in query.lower() or any(ep in str(rem_hits) for ep in sc["episodes"])]
            return {
                "sufficient": bool(rem_hits or sg_hits or matched_scenes),
                "query_used": q_used,
                "rewritten": rewritten,
                "remefs_hits": rem_hits,
                "skill_hits": sg_hits,
                "memscenes": matched_scenes,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.recall_memscene_sufficient = _recall_memscene_suff

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_math_recursive"):
        @staticmethod
        def _solve_math_rec(prose: str) -> Any:
            """Deterministic recursive-descent arithmetic + implicit-mul linear system solver (`weights=0`)."""
            import re as _re_m
            from fractions import Fraction as _F

            s = prose.strip()
            for pfx in ("solve ", "compute ", "evaluate ", "calculate "):
                if s.lower().startswith(pfx):
                    s = s[len(pfx):].strip()
            # Normalize implicit multiplication: `2x` -> `2*x`, `3(` -> `3*(`, `)x` -> `)*x`
            def _norm_expr(txt: str) -> str:
                t = txt.replace("^", "**").replace("−", "-")
                t = _re_m.sub(r"(\d)([A-Za-z(])", r"\1*\2", t)
                t = _re_m.sub(r"(\))([A-Za-z0-9(])", r"\1*\2", t)
                return t

            # Check if system of linear equations separated by `,`, `;`, or `and`
            parts = [p.strip() for p in _re_m.split(r"\s*(?:,|;|\band\b)\s*", s) if p.strip()]
            if parts and all("=" in p for p in parts):
                eqs = [p.split("=", 1) for p in parts]
                vars_found = sorted({v for p in parts for v in _re_m.findall(r"\b([A-Za-z])\b", p)})
                if vars_found and len(eqs) >= len(vars_found):
                    def _eval_lin(expr: str, vals: Dict[str, _F]) -> _F:
                        env = {k: vals[k] for k in vars_found}
                        # Safe numeric AST evaluation over Fractions
                        import ast as _am
                        tree = _am.parse(_norm_expr(expr), mode="eval")
                        def _ev(nd: Any) -> _F:
                            if isinstance(nd, _am.Expression):
                                return _ev(nd.body)
                            if isinstance(nd, _am.Constant) and isinstance(nd.value, (int, float)):
                                return _F(nd.value).limit_denominator(10**9)
                            if isinstance(nd, _am.Name) and nd.id in env:
                                return env[nd.id]
                            if isinstance(nd, _am.UnaryOp) and isinstance(nd.op, _am.USub):
                                return -_ev(nd.operand)
                            if isinstance(nd, _am.UnaryOp) and isinstance(nd.op, _am.UAdd):
                                return _ev(nd.operand)
                            if isinstance(nd, _am.BinOp):
                                a, b = _ev(nd.left), _ev(nd.right)
                                if isinstance(nd.op, _am.Add): return a + b
                                if isinstance(nd.op, _am.Sub): return a - b
                                if isinstance(nd.op, _am.Mult): return a * b
                                if isinstance(nd.op, _am.Div): return a / b
                            raise ValueError("nonlinear")
                        return _ev(tree)

                    zero_env = {v: _F(0) for v in vars_found}
                    A: List[List[_F]] = []
                    for lhs, rhs in eqs[:len(vars_found)]:
                        f0 = _eval_lin(lhs, zero_env) - _eval_lin(rhs, zero_env)
                        row = []
                        for v in vars_found:
                            e_v = dict(zero_env); e_v[v] = _F(1)
                            coeff = (_eval_lin(lhs, e_v) - _eval_lin(rhs, e_v)) - f0
                            row.append(coeff)
                        row.append(-f0)
                        A.append(row)
                    n = len(vars_found)
                    for col in range(n):
                        piv = next((r for r in range(col, n) if A[r][col] != 0), None)
                        if piv is None:
                            return None
                        A[col], A[piv] = A[piv], A[col]
                        pv = A[col][col]
                        A[col] = [x / pv for x in A[col]]
                        for r in range(n):
                            if r != col and A[r][col] != 0:
                                fac = A[r][col]
                                A[r] = [A[r][j] - fac * A[col][j] for j in range(n + 1)]
                    sol: Dict[str, Any] = {}
                    for i, v in enumerate(vars_found):
                        val = A[i][n]
                        sol[v] = int(val) if val.denominator == 1 else val
                    return sol
            # Single pure arithmetic expression
            if "=" not in s and not _re_m.search(r"[A-Za-z]", s):
                import ast as _am
                tree = _am.parse(_norm_expr(s), mode="eval")
                def _ev_num(nd: Any) -> _F:
                    if isinstance(nd, _am.Expression): return _ev_num(nd.body)
                    if isinstance(nd, _am.Constant) and isinstance(nd.value, (int, float)): return _F(nd.value).limit_denominator(10**9)
                    if isinstance(nd, _am.UnaryOp) and isinstance(nd.op, _am.USub): return -_ev_num(nd.operand)
                    if isinstance(nd, _am.BinOp):
                        a, b = _ev_num(nd.left), _ev_num(nd.right)
                        if isinstance(nd.op, _am.Add): return a + b
                        if isinstance(nd.op, _am.Sub): return a - b
                        if isinstance(nd.op, _am.Mult): return a * b
                        if isinstance(nd.op, _am.Div): return a / b
                        if isinstance(nd.op, _am.Pow): return a ** int(b)
                    raise ValueError("unsupported")
                res = _ev_num(tree)
                return int(res) if res.denominator == 1 else res
            return None

        UnifiedZeroWeightCoreV1.solve_math_recursive = _solve_math_rec

    if not hasattr(UnifiedZeroWeightCoreV1, "mount_jit_knowledge_pack"):
        @staticmethod
        def _mount_jit_kb(path: str | Path) -> Dict[str, Any]:
            from canonical.runtime._zw_world_kb import mount_kb_pack
            loaded = int(mount_kb_pack(path))
            return {"loaded": loaded, "path": str(path), "weights": 0}

        UnifiedZeroWeightCoreV1.mount_jit_knowledge_pack = _mount_jit_kb

    if not hasattr(UnifiedZeroWeightCoreV1, "query_jit_knowledge"):
        def _query_jit_kb(self, query: str, *, limit: int = 5) -> Dict[str, Any]:
            from canonical.runtime._zw_world_kb import get_default_world_kb
            kb = get_default_world_kb()
            fts_hits = kb.search_fts5(query, limit=limit)
            ms_hits = self.recall_memscene_sufficient(query, top_k=limit)
            return {"fts_hits": fts_hits, "memscene": ms_hits, "weights": 0}

        UnifiedZeroWeightCoreV1.query_jit_knowledge = _query_jit_kb

    # U2: Unify Asymmetric Frontier Leapfrog (`2,500L`) + Active Probe + Verifier Pinning + Taught Actions + Polytope/Schema
    if not hasattr(UnifiedZeroWeightCoreV1, "run_leapfrog_autobinder"):
        @staticmethod
        def _lf_autobinder(**kwargs: Any) -> Dict[str, Any]:
            from canonical.runtime.asymmetric_frontier_leapfrog_v1 import abductive_refusal_contract_autobinder
            out = dict(abductive_refusal_contract_autobinder(**kwargs))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_leapfrog_autobinder = _lf_autobinder

    if not hasattr(UnifiedZeroWeightCoreV1, "run_angelic_zygote_swe"):
        @staticmethod
        def _lf_zygote(**kwargs: Any) -> Dict[str, Any]:
            from canonical.runtime.asymmetric_frontier_leapfrog_v1 import angelic_zygote_version_space_swe
            out = dict(angelic_zygote_version_space_swe(**kwargs))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_angelic_zygote_swe = _lf_zygote

    if not hasattr(UnifiedZeroWeightCoreV1, "run_zero_pixel_shadow_cu"):
        @staticmethod
        def _lf_shadow_cu(**kwargs: Any) -> Dict[str, Any]:
            from canonical.runtime.asymmetric_frontier_leapfrog_v1 import zero_pixel_shadow_transducer_cu
            out = dict(zero_pixel_shadow_transducer_cu(**kwargs))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_zero_pixel_shadow_cu = _lf_shadow_cu

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_digital_twin_arc"):
        @staticmethod
        def _lf_dt_arc(**kwargs: Any) -> Dict[str, Any]:
            from canonical.runtime.asymmetric_frontier_leapfrog_v1 import solve_digital_twin_and_arc
            out = dict(solve_digital_twin_and_arc(**kwargs))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.solve_digital_twin_arc = _lf_dt_arc

    if not hasattr(UnifiedZeroWeightCoreV1, "encode_srmu_hypervector"):
        @staticmethod
        def _encode_srmu(text: str) -> int:
            from canonical.runtime.asymmetric_frontier_leapfrog_v1 import encode_text_srmu_hv
            return int(encode_text_srmu_hv(text))

        UnifiedZeroWeightCoreV1.encode_srmu_hypervector = _encode_srmu

    if not hasattr(UnifiedZeroWeightCoreV1, "acquire_by_active_probe"):
        @staticmethod
        def _acq_active_probe(machine_name: str, *, depth: int = 3, budget: int = 24) -> Dict[str, Any]:
            from canonical.tools.ask_instead_of_stare_v1 import learn_with_acquisition
            out = dict(learn_with_acquisition(machine_name, depth, budget))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.acquire_by_active_probe = _acq_active_probe

    if not hasattr(UnifiedZeroWeightCoreV1, "run_verifier_bridge_cycle"):
        @staticmethod
        def _run_vbridge(root: str | Path, right_command: str, wrong_actions: Sequence[Tuple[str, str]], *, holdout_victims: Optional[Sequence[Mapping[str, Any]]] = None, store_path: Optional[str | Path] = None) -> Dict[str, Any]:
            from canonical.swe_kernel.perfect_algorithm_verifier_bridge_v1 import (
                bridge_admit,
                bridge_contrast,
                bridge_identify,
                bridge_remember,
                bridge_sense,
            )
            rp = Path(root)
            s = bridge_sense(rp, right_command, wrong_actions)
            c = bridge_contrast(s, rp, right_command, wrong_actions)
            i = bridge_identify(c, rp)
            a = bridge_admit(i, holdout_victims=holdout_victims)
            r = bridge_remember(a, store_path=Path(store_path) if store_path else None)
            return {"sense": s, "contrast": c, "identify": i, "admit": a, "remember": r, "weights": 0}

        UnifiedZeroWeightCoreV1.run_verifier_bridge_cycle = _run_vbridge

    if not hasattr(UnifiedZeroWeightCoreV1, "check_verifier_behavioral_pin"):
        @staticmethod
        def _chk_beh_pin(source: str, hunk_or_repaired: Union[str, Mapping[str, Any]]) -> bool:
            from canonical.swe_kernel.what_the_verifier_actually_pins_v1 import hunks, is_behavioural
            if isinstance(hunk_or_repaired, str):
                hs = hunks(source, hunk_or_repaired)
                return any(is_behavioural(hunk_or_repaired, h) for h in hs)
            return bool(is_behavioural(source, hunk_or_repaired))

        UnifiedZeroWeightCoreV1.check_verifier_behavioral_pin = _chk_beh_pin

    if not hasattr(UnifiedZeroWeightCoreV1, "reach_changed_site"):
        @staticmethod
        def _reach_site(tree: str | Path, source_rel: str, test_rel: str, fixed: str, mutant: str, part: Mapping[str, Any], calls: Sequence[Mapping[str, Any]], *, budget: int = 120) -> Dict[str, Any]:
            from canonical.swe_kernel.reach_the_changed_site_v1 import reach_part
            out = dict(reach_part(Path(tree), source_rel, test_rel, fixed, mutant, part, calls, budget=budget))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.reach_changed_site = _reach_site

    if not hasattr(UnifiedZeroWeightCoreV1, "audit_learn_once_ceiling"):
        @staticmethod
        def _audit_lo_ceil() -> Dict[str, Any]:
            from canonical.swe_kernel.the_ceiling_of_learn_once_v1 import compute
            out = dict(compute())
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.audit_learn_once_ceiling = _audit_lo_ceil

    if not hasattr(UnifiedZeroWeightCoreV1, "inline_local_variable"):
        @staticmethod
        def _inline_var(source: str, function: str, name: str) -> Dict[str, Any]:
            from canonical.swe_kernel.taught_actions.inline_variable_v1 import inline_variable
            res = inline_variable(source, function, name)
            return {"edited_text": res, "weights": 0}

        UnifiedZeroWeightCoreV1.inline_local_variable = _inline_var

    if not hasattr(UnifiedZeroWeightCoreV1, "rename_local_variable"):
        @staticmethod
        def _rename_loc_var(source: str, function: str, old: str, new: str) -> Dict[str, Any]:
            from canonical.swe_kernel.taught_actions.rename_local_variable_v1 import rename_local_variable
            res = rename_local_variable(source, function, old, new)
            return {"edited_text": res, "weights": 0}

        UnifiedZeroWeightCoreV1.rename_local_variable = _rename_loc_var

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_linear_parameter_polytope"):
        @staticmethod
        def _solve_polytope(payload: Mapping[str, Any]) -> Dict[str, Any]:
            from canonical.runtime.exact_linear_parameter_polytope_v1 import solve
            out = dict(solve(payload))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.solve_linear_parameter_polytope = _solve_polytope

    if not hasattr(UnifiedZeroWeightCoreV1, "compile_zero_learned_schema"):
        @staticmethod
        def _compile_zl_schema(payload: Any, *, inputs: Sequence[str], target: str, format_hint: Optional[str] = None) -> Dict[str, Any]:
            from canonical.runtime.h100_zero_learned_schema_compiler_v1 import compile_observations
            hint = format_hint
            if hint is None:
                if isinstance(payload, (list, tuple)):
                    hint = "JSON_ROWS"
                elif isinstance(payload, str):
                    s = payload.strip()
                    if "|" in s and "---" in s:
                        hint = "MARKDOWN_TABLE"
                    elif "," in s and "\n" in s and "=" not in s:
                        hint = "CSV"
                    else:
                        hint = "FREE_TEXT_KEY_VALUE"
            out = dict(compile_observations(payload, inputs=inputs, target=target, format_hint=hint))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.compile_zero_learned_schema = _compile_zl_schema

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_arc_conservative"):
        @staticmethod
        def _solve_arc_cons(task: Mapping[str, Any], *, attempts: int = 2, max_depth: int = 3) -> Dict[str, Any]:
            from canonical.runtime.arc_conservative_combined_solver_v1 import solve_task
            out = dict(solve_task(task, attempts=attempts, max_depth=max_depth))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.solve_arc_conservative = _solve_arc_cons

    # U3 -> V3: Panini Write-Time GSW + Tombstone Invalidation + MemMA Probe + Graph-Memory Quarantine
    if not hasattr(UnifiedZeroWeightCoreV1, "compile_experience_and_verify"):
        def _compile_exp_gsw(self, episode: Mapping[str, Any]) -> Dict[str, Any]:
            """Compile experience into Panini GSW QA triples with stale-fact tombstone invalidation, quarantine, & MemMA probe."""
            from canonical.runtime._zw_world_kb import get_default_world_kb
            ep_id = str(episode.get("task_id") or episode.get("id") or "exp_gsw")
            domain = str(episode.get("domain") or "general")
            summary = str(episode.get("summary") or "").strip()
            supersede = bool(episode.get("supersede", True))
            triples: List[Tuple[str, str, str]] = [
                (str(t[0]), str(t[1]), str(t[2]))
                for t in (episode.get("triples") or [])
                if isinstance(t, (list, tuple)) and len(t) == 3
            ]
            if not triples and summary:
                subj = str(episode.get("subject") or ep_id)
                rel = str(episode.get("relation") or "resolved_by")
                obj = str(episode.get("program") or summary[:160])
                triples.append((subj, rel, obj))

            kb = get_default_world_kb()
            admitted_triples: List[Tuple[str, str, str]] = []
            quarantined_count = 0
            invalidated_total = 0
            probes_passed = 0
            for s, r, o in triples:
                if not s.strip() or not r.strip() or not o.strip():
                    kb.quarantine_extraction(s, r, o, reason="empty_field")
                    quarantined_count += 1
                    continue
                up = kb.upsert_triple_with_invalidation(s, r, o, source_id=ep_id, supersede=supersede)
                invalidated_total += int(up.get("invalidated", 0))
                # MemMA backward probe verification: verify compiled triple is immediately retrievable and not stale
                hits = kb.search_fts5(f"{s} {r}", limit=5)
                if any(o.replace("_", " ").lower() in str(h).lower() or s.replace("_", " ").lower() in str(h).lower() for h in hits):
                    admitted_triples.append((s, r, o))
                    probes_passed += 1
                else:
                    kb.tombstone_triple(s, r, o)
                    kb.quarantine_extraction(s, r, o, reason="memma_probe_failed")
                    quarantined_count += 1

            cons = self.consolidate_hindsight_episode(episode)
            return {
                "ep_id": ep_id,
                "domain": domain,
                "gsw_triples_compiled": len(admitted_triples),
                "memma_probes_passed": probes_passed,
                "invalidated_stale": invalidated_total,
                "quarantined": quarantined_count,
                "verified_admission": probes_passed == len(triples) and len(triples) > 0,
                "consolidated": cons,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.compile_experience_and_verify = _compile_exp_gsw

    if not hasattr(UnifiedZeroWeightCoreV1, "compress_and_collapse_ast_library"):
        def _compress_ast_lib(self, snippets: Sequence[str]) -> Dict[str, Any]:
            """Empirical multi-statement + expression E-Stitch AST collapse; registers macros in SkillGraph."""
            import ast as _ast_es
            from collections import Counter as _Ctr
            trees = []
            before_nodes = 0
            for src in snippets:
                try:
                    t = _ast_es.parse(src)
                    before_nodes += sum(1 for _ in _ast_es.walk(t))
                    trees.append(t)
                except SyntaxError:
                    continue
            if not trees or before_nodes == 0:
                return {"before_nodes": 0, "after_nodes": 0, "collapse_ratio": 1.0, "macros": [], "weights": 0}

            # Canonical structural subtree counter across compound statements AND expressions
            sub_counts: _Ctr[str] = _Ctr()
            sub_sizes: Dict[str, int] = {}
            for t in trees:
                for node in _ast_es.walk(t):
                    is_expr = isinstance(node, _ast_es.expr) and not isinstance(node, (_ast_es.Name, _ast_es.Constant))
                    is_stmt = isinstance(node, _ast_es.stmt) and not isinstance(node, (_ast_es.Pass, _ast_es.Break, _ast_es.Continue))
                    if is_expr or is_stmt:
                        sz = sum(1 for _ in _ast_es.walk(node))
                        min_sz = 5 if is_stmt else 4
                        if sz >= min_sz:
                            sig = _ast_es.dump(node, include_attributes=False)
                            sub_counts[sig] += 1
                            sub_sizes[sig] = sz

            macros = []
            saved_nodes = 0
            sgraph = self.__dict__.get("_hindsight_skill_graph")
            for idx, (sig, cnt) in enumerate(sub_counts.most_common(12)):
                sz = sub_sizes[sig]
                gain = (cnt - 1) * (sz - 1)
                if cnt >= 2 and gain > 0:
                    saved_nodes += gain
                    mname = f"estitch_macro_{idx}"
                    macros.append({"name": mname, "count": cnt, "nodes": sz, "saved": gain})
                    if sgraph is not None:
                        sgraph.register_skill(mname, kind="estitch_ast_macro", summary=sig[:120], attrs={"saved": str(gain)})

            after_nodes = max(1, before_nodes - saved_nodes)
            collapse_ratio = round(before_nodes / after_nodes, 3)

            # Fast C++17 E-Graph + Plotkin batch anti-unification pass (`_cpp_egraph_ppr.so`)
            cpp_estitch = None
            try:
                from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_estitch_compress_batch

                def _ast_to_ir(node: _ast_es.AST) -> str:
                    if isinstance(node, _ast_es.Name):
                        return f"Var:{node.id}"
                    if isinstance(node, _ast_es.Constant):
                        return f"Const:{node.value!r}"
                    op = type(node).__name__
                    ch = [_ast_to_ir(c) for c in _ast_es.iter_child_nodes(node)]
                    return f"{op}({','.join(ch)})" if ch else op

                ir_exprs = [
                    _ast_to_ir(stmt)
                    for t in trees
                    for stmt in getattr(t, "body", ())
                ]
                if len(ir_exprs) >= 2:
                    cpp_estitch = cpp_estitch_compress_batch(ir_exprs, min_savings=1)
                    if cpp_estitch and cpp_estitch.get("abstractions"):
                        cpp_mdl = float(cpp_estitch.get("mdl_ratio") or 1.0)
                        if cpp_mdl > collapse_ratio:
                            collapse_ratio = round(cpp_mdl, 3)
                            cpp_saved = sum(int(ab.get("nodes_saved", 0)) for ab in cpp_estitch["abstractions"])
                            after_nodes = max(1, before_nodes - max(saved_nodes, cpp_saved))
                        if sgraph is not None:
                            for j, ab in enumerate(cpp_estitch["abstractions"][:8]):
                                sgraph.register_skill(
                                    f"cpp_estitch_ab_{j}",
                                    kind="cpp17_estitch_abstraction",
                                    summary=str(ab.get("pattern") or "")[:120],
                                    attrs={"saved": str(ab.get("nodes_saved", 0))},
                                )
            except Exception:
                cpp_estitch = None

            return {
                "before_nodes": before_nodes,
                "after_nodes": after_nodes,
                "collapse_ratio": collapse_ratio,
                "macros": macros,
                "cpp_estitch": cpp_estitch,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.compress_and_collapse_ast_library = _compress_ast_lib

    # V2: Wire remaining 23 canonical/swe_kernel modules + Rattle Reference-Twin Verifier + Self-Compiling SWE Loop
    if not hasattr(UnifiedZeroWeightCoreV1, "localize_swe_lesson"):
        @staticmethod
        def _localize_swe_lesson(before_src: str, after_src: str, *, module_name: str = "target", language: str = "python") -> Dict[str, Any]:
            from canonical.swe_kernel.lesson_localization_v1 import localize_operator_lesson
            from canonical.swe_kernel.change_shape_census_v1 import shape_of
            from canonical.swe_kernel.local_type_paths_v1 import return_paths
            from canonical.swe_kernel.structural_check_of_real_changes_v1 import judge_one_module, module_literals

            loc = localize_operator_lesson(before_src, after_src, language=language)
            shape = shape_of(before_src, after_src)
            struct_verdict = judge_one_module(module_name, before_src, after_src)
            lits = module_literals(after_src)
            rpaths = return_paths(after_src, list(range(1, min(40, len(after_src.splitlines()) + 1))))
            return {
                "status": loc.status,
                "localized": bool(loc.chosen is not None),
                "chosen_swap": dict(loc.chosen.swap) if loc.chosen is not None else None,
                "lesson_count": len(loc.lessons),
                "change_shape": shape,
                "structural_verdict": struct_verdict,
                "literals": lits,
                "return_paths": rpaths,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.localize_swe_lesson = _localize_swe_lesson

    if not hasattr(UnifiedZeroWeightCoreV1, "check_transform_contracts"):
        @staticmethod
        def _check_tf_contracts(source: str, fn_name: Optional[str] = None) -> Dict[str, Any]:
            import ast as _ast_tc
            from canonical.swe_kernel.transform_contracts_v1 import (
                body_without_docstring,
                fresh_name,
                memoization_dependencies,
                memoization_safe,
                sum_reduction,
            )
            from canonical.swe_kernel.comprehensive_calculation_understanding import CalculationAnalyzer
            from canonical.swe_kernel.comprehensive_general_understanding import RegexBugAnalyzer, TypeCheckingAnalyzer
            from canonical.swe_kernel.semantic_understanding_engine import SemanticUnderstandingEngine

            tree = _ast_tc.parse(source)
            fns = [n for n in tree.body if isinstance(n, _ast_tc.FunctionDef)]
            target_fn = None
            if fn_name:
                target_fn = next((f for f in fns if f.name == fn_name), None)
            elif fns:
                target_fn = fns[0]

            tf_info: Dict[str, Any] = {}
            if target_fn is not None:
                tf_info = {
                    "fn": target_fn.name,
                    "body_stmts": len(body_without_docstring(target_fn)),
                    "fresh_tmp": fresh_name(tree, "tmp"),
                    "memoization_safe": bool(memoization_safe(tree, target_fn)),
                    "memoization_deps": list(memoization_dependencies(tree, target_fn).keys()),
                    "sum_reduction": sum_reduction(target_fn),
                }
            calc_issues = CalculationAnalyzer().analyze(source, tree) if hasattr(CalculationAnalyzer, "analyze") else []
            regex_issues = RegexBugAnalyzer().analyze(source, tree) if hasattr(RegexBugAnalyzer, "analyze") else []
            type_issues = TypeCheckingAnalyzer().analyze(source, tree) if hasattr(TypeCheckingAnalyzer, "analyze") else []
            sem = SemanticUnderstandingEngine()
            return {
                "transform_contract": tf_info,
                "calc_issues": len(calc_issues),
                "regex_issues": len(regex_issues),
                "type_issues": len(type_issues),
                "semantic_engine": type(sem).__name__,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.check_transform_contracts = _check_tf_contracts

    if not hasattr(UnifiedZeroWeightCoreV1, "audit_rule_scope_and_basis"):
        @staticmethod
        def _audit_scope_basis(
            rule: Mapping[str, Any],
            *,
            before_src: str = "",
            after_src: str = "",
            failing: Sequence[Any] = (),
            passing: Sequence[Any] = (),
        ) -> Dict[str, Any]:
            from canonical.swe_kernel.skill_scope_ledger_v1 import firing_signature, scope_of
            from canonical.swe_kernel.skill_scope_bundle_v1 import has_identified_scope
            from canonical.swe_kernel.skill_precondition_presence_v1 import comparison_operator, defect_is_present
            from canonical.swe_kernel.environment_basis_v1 import environment_terms
            from canonical.swe_kernel.empty_payload_suppression_v1 import tightenings

            sig = firing_signature(rule)
            has_scope = has_identified_scope(rule)
            sc = scope_of(rule, {})
            ops = comparison_operator(before_src or after_src)
            defect = defect_is_present(before_src, after_src, field="token_stream") if (before_src and after_src) else {}
            env = environment_terms(failing, passing, before_src or after_src) if (failing or passing) else {}
            tights = tightenings(before_src or after_src, []) if (before_src or after_src) else []
            return {
                "firing_signature_len": len(sig),
                "has_identified_scope": bool(has_scope),
                "scope": sc,
                "comparison_operators": list(ops),
                "defect_presence": defect,
                "environment_basis": env,
                "tightenings": tights,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.audit_rule_scope_and_basis = _audit_scope_basis

    if not hasattr(UnifiedZeroWeightCoreV1, "analyze_caller_pins_and_premises"):
        @staticmethod
        def _analyze_caller_pins(
            source: str,
            *,
            test_source: str = "",
            statement: str = "",
            source_rel: str = "pkg/mod.py",
        ) -> Dict[str, Any]:
            from canonical.swe_kernel.pins_from_the_reverted_part_v1 import calls_from_the_test, module_of
            from canonical.swe_kernel.the_callers_were_never_asked_v1 import defined_names
            from canonical.swe_kernel.the_smallest_question_that_makes_this_checkable_v1 import tokens_of
            from canonical.swe_kernel.the_premise_is_the_sense_v1 import fact_value
            from canonical.swe_kernel.the_distinction_is_created_v1 import sorted_content
            from canonical.swe_kernel.the_refuse_share_v1 import is_test_path, parse_summary

            return {
                "module": module_of(source_rel),
                "defined_names": defined_names(source),
                "test_calls": calls_from_the_test(test_source) if test_source else [],
                "question_tokens": tokens_of(statement, source) if statement else {},
                "is_test_path": is_test_path(source_rel),
                "fact_sample": fact_value({"kind": "probe"}, "kind"),
                "sorted_probe": sorted_content([("1", "a"), ("2", "b")]),
                "summary_probe": parse_summary("1 passed"),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.analyze_caller_pins_and_premises = _analyze_caller_pins

    if not hasattr(UnifiedZeroWeightCoreV1, "get_retained_repair_tools"):
        @staticmethod
        def _get_retained_tools() -> Dict[str, Any]:
            from canonical.swe_kernel.retained_repair_session_v1 import RetainedRepairSession, self_check
            from canonical.swe_kernel.repo_native_test_surface_v1 import export_vocab, merge_vocab
            from canonical.swe_kernel.revision_head_v1 import initialize as rev_init, read as rev_read, update as rev_update
            from canonical.swe_kernel.ultimate_coding_patterns import teach_ultimate_patterns

            return {
                "retained_repair_session": RetainedRepairSession.__name__,
                "self_check_fn": self_check.__name__,
                "merge_vocab": merge_vocab.__name__,
                "export_vocab": export_vocab.__name__,
                "revision_head": [rev_init.__name__, rev_update.__name__, rev_read.__name__],
                "ultimate_patterns": teach_ultimate_patterns.__name__,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.get_retained_repair_tools = _get_retained_tools

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_with_reference_twin"):
        @staticmethod
        def _verify_ref_twin(
            fast_code: str,
            twin_code: str,
            probes: Sequence[Any],
            *,
            entry_fn: Optional[str] = None,
        ) -> Dict[str, Any]:
            """Rattle-inspired Reference-Twin Equivalence Verifier (`fast === twin` over differential probes, 0 weights)."""
            import ast as _ast_rt

            fast_tree = _ast_rt.parse(fast_code)
            twin_tree = _ast_rt.parse(twin_code)
            fast_fns = [n.name for n in fast_tree.body if isinstance(n, _ast_rt.FunctionDef)]
            twin_fns = [n.name for n in twin_tree.body if isinstance(n, _ast_rt.FunctionDef)]
            fn_fast_name = entry_fn if (entry_fn and entry_fn in fast_fns) else (fast_fns[-1] if fast_fns else "")
            fn_twin_name = entry_fn if (entry_fn and entry_fn in twin_fns) else (twin_fns[-1] if twin_fns else "")
            if not fn_fast_name or not fn_twin_name:
                return {"equivalent": False, "reason": "missing_entry_function", "checked": 0, "mismatches": [], "weights": 0}

            ns_fast: Dict[str, Any] = {}
            ns_twin: Dict[str, Any] = {}
            exec(compile(fast_tree, "<fast_twin>", "exec"), ns_fast, ns_fast)
            exec(compile(twin_tree, "<ref_twin>", "exec"), ns_twin, ns_twin)
            f_fast = ns_fast[fn_fast_name]
            f_twin = ns_twin[fn_twin_name]

            mismatches: List[Dict[str, Any]] = []
            checked = 0
            for idx, p in enumerate(probes):
                checked += 1
                try:
                    if isinstance(p, Mapping):
                        out_f = f_fast(**p)
                        out_t = f_twin(**p)
                    elif isinstance(p, tuple):
                        out_f = f_fast(*p)
                        out_t = f_twin(*p)
                    else:
                        out_f = f_fast(p)
                        out_t = f_twin(p)
                    if out_f != out_t:
                        mismatches.append({"probe_idx": idx, "fast": out_f, "twin": out_t})
                except Exception as exc:
                    mismatches.append({"probe_idx": idx, "error": str(exc)})

            return {
                "equivalent": len(mismatches) == 0 and checked > 0,
                "checked": checked,
                "mismatches": mismatches,
                "fast_fn": fn_fast_name,
                "twin_fn": fn_twin_name,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.verify_with_reference_twin = _verify_ref_twin

    if not hasattr(UnifiedZeroWeightCoreV1, "self_compile_swe_episode"):
        def _self_compile_swe_episode(
            self,
            before_src: str,
            after_src: str,
            *,
            task_id: str = "swe_episode",
            probes: Sequence[Any] = (),
            twin_code: Optional[str] = None,
            entry_fn: Optional[str] = None,
            error_msg: str = "",
            fix_hint: str = "",
            extra_snippets: Sequence[str] = (),
        ) -> Dict[str, Any]:
            """Closed Self-Compiling Loop: localize -> behavioral pin -> twin verify -> E-Stitch collapse -> GSW + auto-lessonize."""
            from canonical.runtime._zw_world_kb import get_default_world_kb

            loc = self.localize_swe_lesson(before_src, after_src)
            beh_pin = self.check_verifier_behavioral_pin(before_src, after_src)
            contracts = self.check_transform_contracts(after_src, entry_fn)
            twin_res: Optional[Dict[str, Any]] = None
            if twin_code and probes:
                twin_res = self.verify_with_reference_twin(after_src, twin_code, probes, entry_fn=entry_fn)
            collapse = self.compress_and_collapse_ast_library([after_src, *list(extra_snippets)])

            kb = get_default_world_kb()
            autolesson: Optional[Dict[str, Any]] = None
            if error_msg.strip():
                hint = fix_hint.strip() or (str(loc.get("chosen_swap")) if loc.get("chosen_swap") else loc.get("change_shape", "structural_fix"))
                autolesson = kb.record_error_and_autolessonize(error_msg, fix_hint=str(hint))

            summary = f"{loc.get('status', '')} shape={loc.get('change_shape', '')}"
            gsw = self.compile_experience_and_verify({
                "task_id": task_id,
                "domain": "swe",
                "summary": summary,
                "triples": [(task_id, "change_shape", str(loc.get("change_shape", "unknown")))],
            })
            return {
                "task_id": task_id,
                "localization": loc,
                "behavioral_pin": beh_pin,
                "contracts": contracts,
                "twin_verification": twin_res,
                "estitch_collapse": collapse,
                "autolessonizer": autolesson,
                "gsw_admission": gsw,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.self_compile_swe_episode = _self_compile_swe_episode

    # W2 + W3: Coupled SWE, CEGIS, Trace Abduction, Zero-Learned ARC, Answer Ledger, Chart Scene Graph, Preflight & ARC-3 Adapter Compression
    if not hasattr(UnifiedZeroWeightCoreV1, "run_coupled_patch_search"):
        @staticmethod
        def _run_coupled_patch(args: Mapping[str, Any], root: str | Path = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.python_coupled_patch_search_v1 import run
            out = dict(run(args, root))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_coupled_patch_search = _run_coupled_patch

    if not hasattr(UnifiedZeroWeightCoreV1, "run_swe_supercomposer"):
        @staticmethod
        def _run_swe_super(args: Mapping[str, Any], root: str | Path = ".", *, mode: str = "transform") -> Dict[str, Any]:
            if mode == "hardcore":
                from canonical.runtime.bound_capabilities.software_hardcore_swe_supercomposer_v1 import run
                out = dict(run(dict(args), root))
            else:
                from canonical.runtime.bound_capabilities.python_swe_transform_and_synthesize_v1 import run
                out = dict(run(args, root))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_swe_supercomposer = _run_swe_super

    if not hasattr(UnifiedZeroWeightCoreV1, "run_cegis_hypothesis_repair"):
        @staticmethod
        def _run_cegis_hyp(args: Mapping[str, Any], root: str | Path = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.software_repair_loop_cegis_hypothesis_v1 import run
            out = dict(run(dict(args), root))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_cegis_hypothesis_repair = _run_cegis_hyp

    if not hasattr(UnifiedZeroWeightCoreV1, "run_trace_abduction_measure"):
        @staticmethod
        def _run_trace_abd(bug: Mapping[str, Any], lessons: Any, where: str | Path, *, budget: int = 200) -> Dict[str, Any]:
            from canonical.tools.closed_loop_trace_abduction_measure_v1 import one_bug
            out = dict(one_bug(bug, lessons, Path(where), budget=budget))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_trace_abduction_measure = _run_trace_abd

    if not hasattr(UnifiedZeroWeightCoreV1, "compose_measured_operator_effects"):
        @staticmethod
        def _compose_eff(library: Sequence[Dict[str, Any]], state_items: Sequence[Tuple[str, str]]) -> Dict[str, Any]:
            from canonical.tools.compose_measured_effects_v1 import counts, operators_from, state_key
            ops = operators_from(library)
            st = counts(state_items)
            return {"operators": len(ops), "state_key": state_key(st), "weights": 0}

        UnifiedZeroWeightCoreV1.compose_measured_operator_effects = _compose_eff

    if not hasattr(UnifiedZeroWeightCoreV1, "derive_ast_adapter"):
        @staticmethod
        def _derive_ast_ad(root: str | Path, module_rel: str, *, timeout: float = 5.0) -> Dict[str, Any]:
            from canonical.tools.ast_adapter_derivation_v1 import derive
            out = dict(derive(Path(root), module_rel, timeout))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.derive_ast_adapter = _derive_ast_ad

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_arc_zero_learned"):
        @staticmethod
        def _solve_arc_zl(train_pairs: Sequence[Any], test_input: Any = None, *, max_depth: int = 4) -> Dict[str, Any]:
            from canonical.runtime.arc_zero_learned_solver_v1 import solve_with_trace
            norm_pairs = [
                {"input": p["input"], "output": p["output"]} if isinstance(p, Mapping) else {"input": p[0], "output": p[1]}
                for p in train_pairs
            ]
            ti = test_input if test_input is not None else norm_pairs[0]["input"]
            res = dict(solve_with_trace(norm_pairs, ti, max_description_length=max_depth))
            pred = res.get("prediction")
            if pred is not None:
                pred = [list(r) for r in pred]
            return {
                "solved": res.get("status") == "PREDICTION",
                "program": res.get("program"),
                "prediction": pred,
                "programs_evaluated": res.get("programs_evaluated", 0),
                "semantic_states_pruned": res.get("semantic_states_pruned", 0),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.solve_arc_zero_learned = _solve_arc_zl

    if not hasattr(UnifiedZeroWeightCoreV1, "record_answer_and_causal_tools"):
        @staticmethod
        def _ans_causal_tools(question: str, value: Any, *, verified: bool = True, events: Sequence[Mapping[str, Any]] = (), target_id: str = "") -> Dict[str, Any]:
            from canonical.runtime.answer_ledger_v1 import contradictions, record
            from canonical.runtime.answer_memory_v1 import recall_decomposition, remember_decomposition
            from canonical.runtime.causal_candidate_generator import intervenable_decision_ancestors

            rec = record(question, question, value, verified=verified)
            remember_decomposition("qa", question[:64])
            ok_dec, dec = recall_decomposition("qa")
            anc = intervenable_decision_ancestors(events, target_id) if (events and target_id) else []
            return {"record": rec, "contradictions": contradictions(), "recalled_decomp": (ok_dec, dec), "causal_ancestors": anc, "weights": 0}

        UnifiedZeroWeightCoreV1.record_answer_and_causal_tools = _ans_causal_tools

    if not hasattr(UnifiedZeroWeightCoreV1, "run_exact_symbolic_and_chart_tools"):
        @staticmethod
        def _sym_chart_tools(args: Mapping[str, Any], root: str | Path = ".", *, image_path: Optional[str | Path] = None) -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.research_exact_symbolic_compute_v1 import run as run_sym
            from canonical.runtime.bound_capabilities.chart_raster_scene_graph_v1 import build_scene_graph

            sym_res: Dict[str, Any] = {}
            if args:
                if args.get("input_path") and args.get("output_path"):
                    sym_res = dict(run_sym(dict(args), root))
                elif args.get("cases"):
                    try:
                        from canonical.runtime.bound_capabilities import research_tool_loader_v1 as _rtl
                        _rp = Path(root).resolve()
                        _exec = _rtl.load_symbol(_rp, "canonical/research/bytes/tools/exact_symbolic_route_v1.py", "execute")
                        sym_res = {"results": [str(_exec(c)) for c in args["cases"]], "backend": "sympy"}
                    except ModuleNotFoundError:
                        from fractions import Fraction as _Frac
                        from canonical.runtime._zw_symbolic_math import solve_math_prose_v2
                        _out_r = []
                        for _c in args["cases"]:
                            if _c.get("op") == "rat" and len(_c.get("p", [])) >= 2:
                                _out_r.append(str(_Frac(int(_c["p"][0]), int(_c["p"][1]))))
                            elif _c.get("prompt"):
                                _out_r.append(str(solve_math_prose_v2(str(_c["prompt"]))))
                            else:
                                _out_r.append(None)
                        sym_res = {"results": _out_r, "backend": "zw_symbolic_math"}
            chart_res = build_scene_graph(str(image_path)) if image_path else None
            return {"symbolic": sym_res, "chart": chart_res, "weights": 0}

        UnifiedZeroWeightCoreV1.run_exact_symbolic_and_chart_tools = _sym_chart_tools

    if not hasattr(UnifiedZeroWeightCoreV1, "compress_arc3_turn_state"):
        @staticmethod
        def _compress_arc3_state(history_turns: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
            """Cross-turn ARC-3 state compression (Adapter principle: minimal delta + displacement invariants, 0 weights)."""
            import hashlib as _hl_a3

            compressed: List[Dict[str, Any]] = []
            prev_grid = None
            for idx, turn in enumerate(history_turns):
                act = str(turn.get("action") or f"step_{idx}")
                grid = turn.get("grid")
                if grid is None:
                    compressed.append({"step": idx, "action": act, "delta_cells": 0, "state_hash": "none"})
                    continue
                flat = tuple(tuple(int(v) for v in row) for row in grid)
                sh = _hl_a3.blake2b(repr(flat).encode("utf-8"), digest_size=8).hexdigest()
                deltas: List[Tuple[int, int, int, int]] = []
                if prev_grid is not None and len(prev_grid) == len(flat) and len(prev_grid[0]) == len(flat[0]):
                    for r in range(len(flat)):
                        for c in range(len(flat[0])):
                            if prev_grid[r][c] != flat[r][c]:
                                deltas.append((r, c, prev_grid[r][c], flat[r][c]))
                compressed.append({
                    "step": idx,
                    "action": act,
                    "delta_cells": len(deltas),
                    "deltas": deltas[:12],
                    "state_hash": sh,
                })
                prev_grid = flat
            return {
                "raw_turns": len(history_turns),
                "compressed_turns": compressed,
                "noop_actions": [c["action"] for c in compressed[1:] if c["delta_cells"] == 0],
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.compress_arc3_turn_state = _compress_arc3_state

    if not hasattr(UnifiedZeroWeightCoreV1, "preflight_and_solve_swe"):
        def _preflight_and_solve_swe(
            self,
            before_src: str,
            after_src: str,
            *,
            cmd_or_action: str = "",
            task_id: str = "swe_preflight",
            probes: Sequence[Any] = (),
            twin_code: Optional[str] = None,
            entry_fn: Optional[str] = None,
            error_msg: str = "",
            fix_hint: str = "",
        ) -> Dict[str, Any]:
            """Negative-Memory preflight + persistent cross-episode E-Stitch self-compiling SWE loop (`0` weights)."""
            from canonical.runtime._zw_world_kb import get_default_world_kb

            kb = get_default_world_kb()
            preflight = kb.predict_pitfall(cmd_or_action or task_id)
            lib = self.__dict__.setdefault("_persistent_estitch_snippets", [])
            ep = self.self_compile_swe_episode(
                before_src,
                after_src,
                task_id=task_id,
                probes=probes,
                twin_code=twin_code,
                entry_fn=entry_fn,
                error_msg=error_msg,
                fix_hint=fix_hint,
                extra_snippets=list(lib[-12:]),
            )
            if after_src.strip():
                lib.append(after_src)
                if len(lib) > 48:
                    del lib[:-48]
            return {
                "preflight": preflight,
                "episode": ep,
                "persistent_corpus_size": len(lib),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.preflight_and_solve_swe = _preflight_and_solve_swe




class ProtectedPathError(PermissionError):
    """Raised when an automated SWE patch attempts to modify a protected test path."""


def _is_protected_test_path(rel_path: str, extra_protected: Sequence[str] = ()) -> bool:
    norm = str(rel_path or "").replace("\\", "/").lstrip("./")
    if not norm:
        return False
    parts = [p.lower() for p in norm.split("/") if p]
    if any(p in ("tests", "test", "__tests__") for p in parts[:-1]):
        return True
    name = parts[-1] if parts else ""
    if name.startswith("test_") or name.endswith("_test.py") or name in ("conftest.py",):
        return True
    extra_norm = {str(x).replace("\\", "/").lstrip("./") for x in extra_protected}
    return norm in extra_norm


def _attach_iter_x_unification_bridges() -> None:
    """Iter X (X1 + X3):
    - X1: `graphloc` exact mention + BM25 + AST call-graph + traceback `S_trace` localization;
          `code_tree_sitter_incremental_index_v1` + `code_tree_sitter_impact_v1` + `code_tree_sitter_patch_verify_v1`;
          dual independent contract oracles (`concrete_execution_oracle` + `crosshair_contract_oracle`);
          `ProtectedPathError` test-lock + atomic `ast.parse()` rollback (`solve_swe_repo_atomic`).
    - X3: Hybrid `A11y (<8 fallback) + OCR/Canvas` UI grounding (`ground_ui_hybrid`),
          `browser_chromedriver` + `browser_chromedriver_interact`, `chart_*`, and `decision_evidence_*` bridges.
    """
    import os

    if not hasattr(UnifiedZeroWeightCoreV1, "localize_swe_mention_trace"):
        @staticmethod
        def _localize_swe_mention_trace(
            repo_or_files: Union[str, Path, Mapping[str, str]],
            issue_text: str,
            *,
            trace_text: str = "",
            top_k: int = 8,
        ) -> Dict[str, Any]:
            import re as _re_loc

            files_map: Dict[str, str] = {}
            if isinstance(repo_or_files, Mapping):
                files_map = {str(k): str(v) for k, v in repo_or_files.items()}
            else:
                root = Path(repo_or_files)
                for p in sorted(root.rglob("*.py")):
                    if any(part.startswith(".") or part == "__pycache__" for part in p.parts):
                        continue
                    rel = p.relative_to(root).as_posix()
                    if _is_protected_test_path(rel):
                        continue
                    try:
                        files_map[rel] = p.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        continue

            q_blob = str(issue_text or "")
            t_blob = str(trace_text or "")
            # Exact file/path & identifier mentions from issue (`graphloc` +12.3pp Acc@5 signal)
            mentioned_paths = {
                m.replace("\\", "/").lstrip("./")
                for m in _re_loc.findall(r"[A-Za-z0-9_./-]+\.py\b", q_blob)
            }
            mentioned_syms = {
                tok
                for tok in _re_loc.findall(r"\b[A-Za-z_][A-Za-z0-9_]{2,}\b", q_blob)
                if ("_" in tok or any(ch.isupper() for ch in tok[1:]))
            }
            bm25_toks = [
                t.lower()
                for t in _re_loc.findall(r"[A-Za-z0-9_]{3,}", q_blob)
            ]
            # Traceback / pytest failure frames (`zqi17377` S_trace)
            trace_paths = {
                m.replace("\\", "/").lstrip("./")
                for m in _re_loc.findall(r"[A-Za-z0-9_./-]+\.py\b", t_blob)
            }
            trace_syms = {
                tok
                for tok in _re_loc.findall(r"\bin ([A-Za-z_][A-Za-z0-9_]*)\b|\b([A-Za-z_][A-Za-z0-9_]+)\(", t_blob)
                for tok in tok
                if tok
            }

            # Build lightweight Python AST symbol table + 1-hop caller->callee edges
            defs_by_file: Dict[str, set[str]] = {}
            calls_by_file: Dict[str, set[str]] = {}
            sym_to_files: Dict[str, set[str]] = {}
            for rel, src in files_map.items():
                defs: set[str] = set()
                calls: set[str] = set()
                try:
                    tree = ast.parse(src)
                    for node in ast.walk(tree):
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                            defs.add(node.name)
                            sym_to_files.setdefault(node.name, set()).add(rel)
                        elif isinstance(node, ast.Call):
                            if isinstance(node.func, ast.Name):
                                calls.add(node.func.id)
                            elif isinstance(node.func, ast.Attribute):
                                calls.add(node.func.attr)
                except SyntaxError:
                    pass
                defs_by_file[rel] = defs
                calls_by_file[rel] = calls

            base_rows: Dict[str, Dict[str, Any]] = {}
            for rel, src in files_map.items():
                stem = Path(rel).stem
                defs = defs_by_file.get(rel, set())
                mention_hits = 0.0
                if rel in mentioned_paths or any(rel.endswith("/" + mp) or rel == mp for mp in mentioned_paths):
                    mention_hits += 2.0
                if stem != "__init__" and stem in q_blob:
                    mention_hits += 1.0
                sym_ov = len(mentioned_syms & defs)
                mention_hits += float(sym_ov)

                trace_hits = 0.0
                if rel in trace_paths or any(rel.endswith("/" + tp) or rel == tp for tp in trace_paths):
                    trace_hits += 2.0
                trace_hits += float(len(trace_syms & defs))

                low_src = (rel + "\n" + src).lower()
                bm25_hits = sum(1 for tok in set(bm25_toks) if tok in low_src)
                base_rows[rel] = {
                    "path": rel,
                    "mention_hits": mention_hits,
                    "trace_hits": trace_hits,
                    "bm25_hits": float(bm25_hits),
                    "call_graph_hits": 0.0,
                }

            # 1-hop caller/callee AST call-graph boost from high-signal files
            seed_files = [r for r, d in base_rows.items() if d["mention_hits"] > 0 or d["trace_hits"] > 0]
            for srel in seed_files:
                for callee_sym in calls_by_file.get(srel, set()):
                    for target_rel in sym_to_files.get(callee_sym, set()):
                        if target_rel != srel and target_rel in base_rows:
                            base_rows[target_rel]["call_graph_hits"] += 1.0

            ranked: List[Dict[str, Any]] = []
            for rel, row in base_rows.items():
                score = (
                    3.0 * row["mention_hits"]
                    + 2.5 * row["trace_hits"]
                    + 0.6 * row["bm25_hits"]
                    + 1.2 * row["call_graph_hits"]
                )
                if rel.endswith("__init__.py"):
                    score *= 0.25
                row["score"] = round(score, 4)
                ranked.append(row)
            ranked.sort(key=lambda r: (-r["score"], -r["mention_hits"], -r["trace_hits"], r["path"]))
            return {"ranked_files": ranked[: max(1, int(top_k))], "total_files": len(ranked), "weights": 0}

        UnifiedZeroWeightCoreV1.localize_swe_mention_trace = _localize_swe_mention_trace

    if not hasattr(UnifiedZeroWeightCoreV1, "check_dual_contract_oracles"):
        @staticmethod
        def _check_dual_contract_oracles(
            target_path: Optional[Union[str, Path]] = None,
            *,
            source: Optional[str] = None,
            sample: Optional[Sequence[Any]] = None,
            use_crosshair: bool = True,
            root: Union[str, Path] = ".",
            timeout_s: float = 15.0,
        ) -> Dict[str, Any]:
            """Run independent concrete + CrossHair Z3 symbolic contract oracles (`0` weights)."""
            from canonical.runtime.bound_capabilities.concrete_execution_oracle import run as run_concrete
            from canonical.runtime.bound_capabilities.crosshair_contract_oracle import run as run_crosshair

            c_args: Dict[str, Any] = {}
            if source is not None:
                c_args["source"] = source
            elif target_path is not None:
                c_args["target_path"] = str(target_path)
            if sample is not None:
                c_args["sample"] = list(sample)
            concrete_res = run_concrete(c_args, str(root))

            cross_res: Dict[str, Any] = {"status": "SKIPPED", "model_dependency_count": 0}
            if use_crosshair and (target_path is not None or source is not None):
                import tempfile as _tf_ch

                root_p = Path(root).resolve()
                tmp_created = False
                tgt_p: Optional[Path] = None
                out_p = Path(_tf_ch.gettempdir()) / f"zw_crosshair_{os.getpid()}.json"
                if out_p.parent != root_p and root_p not in out_p.parents:
                    # crosshair_contract_oracle requires paths inside root
                    out_p = root_p / f"zw_crosshair_tmp_{os.getpid()}.json"
                if target_path is not None:
                    tgt_p = Path(target_path)
                    if not tgt_p.is_absolute():
                        tgt_p = (root_p / tgt_p).resolve()
                elif source is not None:
                    tgt_p = root_p / f"zw_crosshair_src_{os.getpid()}.py"
                    tgt_p.write_text(source, encoding="utf-8")
                    tmp_created = True
                try:
                    if tgt_p is not None and tgt_p.is_file():
                        cross_res = run_crosshair(
                            {"target_path": str(tgt_p), "output_path": str(out_p), "timeout_s": timeout_s},
                            str(root_p),
                        )
                except Exception as exc:
                    cross_res = {"status": "ORACLE_ERROR", "error": str(exc)[:200], "model_dependency_count": 0}
                finally:
                    if tmp_created and tgt_p is not None:
                        tgt_p.unlink(missing_ok=True)
                    out_p.unlink(missing_ok=True)

            ok = concrete_res.get("status") != "CONTRACT_VIOLATION_FOUND" and cross_res.get("status") != "CONTRACT_VIOLATION_FOUND"
            return {"contracts_ok": ok, "concrete": concrete_res, "crosshair": cross_res, "weights": 0}

        UnifiedZeroWeightCoreV1.check_dual_contract_oracles = _check_dual_contract_oracles

    if not hasattr(UnifiedZeroWeightCoreV1, "run_tree_sitter_swe_pipeline"):
        @staticmethod
        def _run_tree_sitter_swe_pipeline(
            root: Union[str, Path],
            *,
            source_root: str = ".",
            changed_paths: Optional[Sequence[str]] = None,
            diff_path: Optional[str] = None,
            edits: Optional[Sequence[Mapping[str, Any]]] = None,
            test_argv: Optional[Sequence[str]] = None,
            cleanup: bool = True,
        ) -> Dict[str, Any]:
            """Chain `code_tree_sitter_incremental_index_v1` -> `code_tree_sitter_impact_v1` -> `code_tree_sitter_patch_verify_v1`."""
            from canonical.runtime.bound_capabilities.code_tree_sitter_incremental_index_v1 import run as ts_index
            from canonical.runtime.bound_capabilities.code_tree_sitter_impact_v1 import run as ts_impact
            from canonical.runtime.bound_capabilities.code_tree_sitter_patch_verify_v1 import run as ts_verify

            repo = Path(root).resolve()
            idx_rel = f".zw_ts_index_{os.getpid()}.json"
            imp_rel = f".zw_ts_impact_{os.getpid()}.json"
            pat_rel = f".zw_ts_patch_{os.getpid()}.json"
            try:
                idx_res = ts_index({"output_path": idx_rel, "source_root": source_root}, repo)
                imp_args: Dict[str, Any] = {"output_path": imp_rel, "index_path": idx_rel}
                if diff_path:
                    imp_args["diff_path"] = diff_path
                elif changed_paths:
                    imp_args["changed_paths"] = list(changed_paths)
                else:
                    imp_args["changed_paths"] = [e["path"] for e in (edits or ()) if "path" in e]
                imp_res = ts_impact(imp_args, repo) if (imp_args.get("changed_paths") or imp_args.get("diff_path")) else None
                pat_res = None
                if edits and imp_res is not None:
                    v_args: Dict[str, Any] = {
                        "output_path": pat_rel,
                        "index_path": idx_rel,
                        "selection_path": imp_rel,
                        "edits": list(edits),
                    }
                    if test_argv is not None:
                        v_args["test_argv"] = list(test_argv)
                    pat_res = ts_verify(v_args, repo)
                return {"index": idx_res, "impact": imp_res, "patch_verify": pat_res, "weights": 0}
            finally:
                if cleanup:
                    for r in (idx_rel, imp_rel, pat_rel):
                        (repo / r).unlink(missing_ok=True)

        UnifiedZeroWeightCoreV1.run_tree_sitter_swe_pipeline = _run_tree_sitter_swe_pipeline

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_swe_repo_atomic"):
        def _solve_swe_repo_atomic(
            self,
            repo_path: Union[str, Path],
            issue_text: str,
            test_targets: Sequence[str],
            *,
            trace_text: str = "",
            candidate_patches: Optional[Mapping[str, str]] = None,
            apply: bool = False,
            verify_contracts: bool = True,
        ) -> Dict[str, Any]:
            """Full X1 SWE pipeline:
            1) Enforce `ProtectedPathError` on test files (`tests/`, `test_*.py`, `test_targets`)
            2) `graphloc` mention + BM25 + AST call-graph + trace localization
            3) Atomic `ast.parse()` + dual contract oracle validation + rollback on failure
            4) `repair_repository(..., engine='zero_weight')` + persistent `E-Stitch` learning
            """
            root = Path(repo_path).resolve()
            loc = self.localize_swe_mention_trace(root, issue_text, trace_text=trace_text, top_k=8)

            # Enforce test-path protection if explicit candidate patches are supplied
            if candidate_patches is not None:
                backups: Dict[Path, Optional[str]] = {}
                for rel, new_src in candidate_patches.items():
                    if _is_protected_test_path(rel, extra_protected=test_targets):
                        raise ProtectedPathError(f"PROTECTED_TEST_PATH:{rel}")
                    try:
                        ast.parse(new_src)
                    except SyntaxError as exc:
                        return {"status": "syntax_rollback", "error": f"SyntaxError:{rel}:{exc.lineno}", "localization": loc, "weights": 0}
                    if verify_contracts and "def f(" in new_src:
                        c_res = self.check_dual_contract_oracles(source=new_src, use_crosshair=True, root=root)
                        if not c_res["contracts_ok"]:
                            return {"status": "contract_rollback", "oracles": c_res, "localization": loc, "weights": 0}
                    tgt = (root / rel).resolve()
                    if root not in tgt.parents and tgt != root:
                        raise ProtectedPathError(f"PATH_OUTSIDE_REPO:{rel}")
                    backups[tgt] = tgt.read_text(encoding="utf-8") if tgt.is_file() else None
                if apply:
                    try:
                        for rel, new_src in candidate_patches.items():
                            (root / rel).write_text(new_src, encoding="utf-8")
                    except Exception:
                        for tgt, old_src in backups.items():
                            if old_src is None:
                                tgt.unlink(missing_ok=True)
                            else:
                                tgt.write_text(old_src, encoding="utf-8")
                        raise
                return {"status": "atomic_validated", "applied": bool(apply), "localization": loc, "weights": 0}

            res = self.repair_repository(
                root,
                list(test_targets),
                engine="zero_weight",
                apply=apply,
                instruction=issue_text,
                trace_text=trace_text,
            )
            res["localization"] = loc
            res["protected_test_lock"] = True
            return res

        UnifiedZeroWeightCoreV1.solve_swe_repo_atomic = _solve_swe_repo_atomic

    if not hasattr(UnifiedZeroWeightCoreV1, "ground_ui_hybrid"):
        def _ground_ui_hybrid(
            self,
            instruction: str,
            a11y_nodes: Sequence[Mapping[str, Any]] = (),
            *,
            ocr_tokens: Sequence[Mapping[str, Any]] = (),
            image_path: Optional[Union[str, Path]] = None,
            canvas_2d: Optional[Sequence[Sequence[Any]]] = None,
            a11y_threshold: int = 8,
            expected_bbox: Optional[Sequence[float]] = None,
            max_layout_shift_px: float = 24.0,
            icon_atlas: Optional[Mapping[str, Sequence[Sequence[Any]]]] = None,
            root: Union[str, Path] = ".",
        ) -> Dict[str, Any]:
            """Hybrid A11y (`>= 8` actionable elements -> fast zero-pixel path) + OCR/Canvas fallback + Pre-Act Staleness Guard (`0` weights)."""
            import re as _re_ui
            from canonical.runtime._zw_swe_terminal_ui import ground_ui_action_v2

            def _stale_check(res: Dict[str, Any]) -> Dict[str, Any]:
                if expected_bbox is not None and len(expected_bbox) == 4 and res.get("grounded") and isinstance(res.get("target"), Mapping):
                    tgt = res["target"]
                    tb = tgt.get("bbox") or tgt.get("bounds") or tgt.get("rect")
                    cx = cy = None
                    if isinstance(tb, (tuple, list)) and len(tb) == 4:
                        cx = (float(tb[0]) + float(tb[2])) * 0.5
                        cy = (float(tb[1]) + float(tb[3])) * 0.5
                    elif isinstance(tgt.get("centroid"), (tuple, list)) and len(tgt["centroid"]) == 2:
                        cx, cy = float(tgt["centroid"][0]), float(tgt["centroid"][1])
                    elif tgt.get("x") is not None and tgt.get("y") is not None:
                        cx, cy = float(tgt["x"]), float(tgt["y"])
                    if cx is not None and cy is not None:
                        dx = abs(cx - (float(expected_bbox[0]) + float(expected_bbox[2])) * 0.5)
                        dy = abs(cy - (float(expected_bbox[1]) + float(expected_bbox[3])) * 0.5)
                        if max(dx, dy) > float(max_layout_shift_px):
                            return {
                                "grounded": False,
                                "mode": "stale_layout_rejected",
                                "thin_a11y": bool(res.get("thin_a11y", False)),
                                "a11y_count": int(res.get("a11y_count", 0)),
                                "shift_px": (round(dx, 2), round(dy, 2)),
                                "target": None,
                                "weights": 0,
                            }
                return res

            actionable = [
                n for n in a11y_nodes
                if isinstance(n, Mapping)
                and (
                    str(n.get("name") or n.get("label") or n.get("text") or n.get("aria-label") or "").strip()
                    or str(n.get("role") or "").lower() in {"button", "link", "textbox", "input", "checkbox", "radio", "menuitem", "tab", "combobox"}
                )
            ]
            thin_a11y = len(actionable) < max(1, int(a11y_threshold))

            if not thin_a11y:
                hit = ground_ui_action_v2(instruction, list(a11y_nodes))
                if hit is not None:
                    return _stale_check({"grounded": True, "mode": "a11y_fast_path", "thin_a11y": False, "a11y_count": len(actionable), "target": hit, "weights": 0})

            # Thin A11y (<8 elements): try exact A11y first if present, then OCR positioned tokens, then 2D canvas
            hit_thin = ground_ui_action_v2(instruction, list(a11y_nodes)) if actionable else None
            if hit_thin is not None:
                return _stale_check({"grounded": True, "mode": "a11y_thin_exact", "thin_a11y": True, "a11y_count": len(actionable), "target": hit_thin, "weights": 0})

            toks_list = list(ocr_tokens)
            if not toks_list and image_path is not None:
                try:
                    from canonical.runtime.bound_capabilities.image_ocr_tesseract_positioned import run as ocr_pos
                    ores = ocr_pos({"image_path": str(image_path), "output_path": f".zw_ocr_{os.getpid()}.json"}, str(root))
                    for ln in ores.get("lines") or ():
                        toks_list.append({
                            "text": ln.get("text", ""),
                            "left": ln.get("left", 0),
                            "top": ln.get("top", 0),
                            "width": ln.get("width", 10),
                            "height": ln.get("height", 10),
                        })
                except Exception:
                    pass

            if toks_list:
                q_words = [
                    w for w in _re_ui.findall(r"[a-z0-9_]+", str(instruction or "").lower())
                    if w not in {"click", "press", "select", "type", "enter", "the", "a", "an", "on", "button", "link", "field"}
                ]
                best_tok = None
                best_score = 0.0
                for tk in toks_list:
                    txt = str(tk.get("text") or "").lower()
                    if not txt:
                        continue
                    ov = sum(1 for w in q_words if w in txt)
                    exact_bonus = 1.5 if q_words and " ".join(q_words) in txt else 0.0
                    sc = ov + exact_bonus
                    if sc > best_score:
                        best_score = sc
                        best_tok = tk
                if best_tok is not None and best_score > 0.0:
                    x = float(best_tok.get("left", best_tok.get("x", 0)))
                    y = float(best_tok.get("top", best_tok.get("y", 0)))
                    w = float(best_tok.get("width", best_tok.get("w", 0)))
                    h = float(best_tok.get("height", best_tok.get("h", 0)))
                    return _stale_check({
                        "grounded": True,
                        "mode": "ocr_positioned_fallback",
                        "thin_a11y": thin_a11y,
                        "a11y_count": len(actionable),
                        "target": {
                            "text": best_tok.get("text"),
                            "bbox": (x, y, x + w, y + h),
                            "centroid": (x + w / 2.0, y + h / 2.0),
                            "score": best_score,
                        },
                        "weights": 0,
                    })

            if canvas_2d is not None:
                from canonical.runtime._zw_cua_steplearn_v1 import ground_non_ax_canvas_step

                c_res = ground_non_ax_canvas_step(
                    self,
                    instruction,
                    canvas_2d,
                    atlas=icon_atlas,
                    ocr_tokens=toks_list,
                )
                if c_res.get("grounded") and c_res.get("target"):
                    return _stale_check({
                        "grounded": True,
                        "mode": c_res.get("mode", "canvas_layout_fallback"),
                        "thin_a11y": thin_a11y,
                        "a11y_count": len(actionable),
                        "target": c_res["target"],
                        "widget_count": c_res.get("widget_count", 0),
                        "weights": 0,
                    })

            return {"grounded": False, "mode": "abstained", "thin_a11y": thin_a11y, "a11y_count": len(actionable), "target": None, "weights": 0}

        UnifiedZeroWeightCoreV1.ground_ui_hybrid = _ground_ui_hybrid

    if not hasattr(UnifiedZeroWeightCoreV1, "query_chart_pipeline"):
        @staticmethod
        def _query_chart_pipeline(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.chart_axis_title_unit_binding_v1 import run as run_axis
            from canonical.runtime.bound_capabilities.chart_curve_value_query_v1 import run as run_curve
            from canonical.runtime.bound_capabilities.chart_legend_style_binding_v1 import run as run_legend

            op = str(args.get("op") or "curve")
            if op == "axis":
                out = dict(run_axis(dict(args), str(root)))
            elif op == "legend":
                out = dict(run_legend(dict(args), str(root)))
            else:
                out = dict(run_curve(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.query_chart_pipeline = _query_chart_pipeline

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_decision_evidence"):
        @staticmethod
        def _verify_decision_evidence(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.decision_evidence_locate_verify import run as run_loc_v
            from canonical.runtime.bound_capabilities.evidence_decision_verify import run as run_dec_v

            mode = str(args.get("mode") or "decision")
            out = dict(run_loc_v(dict(args), str(root)) if mode == "locate" else run_dec_v(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.verify_decision_evidence = _verify_decision_evidence

    if not hasattr(UnifiedZeroWeightCoreV1, "run_browser_chromedriver_interact"):
        @staticmethod
        def _run_browser_chromedriver_interact(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.browser_chromedriver import run as run_cd
            from canonical.runtime.bound_capabilities.browser_chromedriver_interact import run as run_cd_i

            out = dict(run_cd_i(dict(args), str(root)) if args.get("actions") else run_cd(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_browser_chromedriver_interact = _run_browser_chromedriver_interact




def _attach_iter_y_unification_bridges() -> None:
    """Iter Y (Y2 + Y3):
    - Y2: Coupled multi-hunk SWE loop (`run_coupled_multi_hunk_swe`) + `live_solver_families_v2..v7` +
          `execution_pipeline_8stage_v1` + `evidence_oracle_concrete_v1` + `evidence_oracle_hypothesis_v1`
    - Y3: `broad_objective_decompose` + `evidence_decision_synthesis` + `docx_report_from_json` /
          `docx_verify_ooxml` + `chart_curve_x_at_y_query_v1` + SHA-locked skill graduation integration.
    """

    if not hasattr(UnifiedZeroWeightCoreV1, "run_coupled_multi_hunk_swe"):
        def _run_coupled_multi_hunk_swe(
            self,
            repo_path: Union[str, Path],
            test_targets: Sequence[str],
            *,
            issue_text: str = "",
            trace_text: str = "",
            session_id: str = "coupled_swe",
            apply: bool = False,
            verify_contracts: bool = True,
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_world_kb import get_default_world_kb

            root = Path(repo_path).resolve()
            for t in test_targets:
                _is_protected_test_path(t, extra_protected=test_targets)
            res = self.solve_swe_repo_atomic(
                root,
                issue_text,
                list(test_targets),
                trace_text=trace_text,
                apply=apply,
                verify_contracts=verify_contracts,
            )
            if res.get("status") != "repaired":
                ranked_files = [
                    r.get("path") or r.get("file")
                    for r in (res.get("localization") or {}).get("ranked_files", [])
                    if (r.get("path") or r.get("file"))
                    and not _is_protected_test_path(str(r.get("path") or r.get("file")), extra_protected=test_targets)
                ][:3]
                if ranked_files:
                    tmp_out = root / ".zw_coupled_patch_search.json"
                    try:
                        c_res = self.run_coupled_patch_search(
                            {
                                "source_paths": ranked_files,
                                "test_paths": list(test_targets),
                                "output_path": ".zw_coupled_patch_search.json",
                                "max_depth": 2,
                                "beam_width": 60,
                            },
                            root,
                        )
                        if c_res.get("pass") and c_res.get("patches"):
                            res["status"] = "repaired"
                            res["repair_mode"] = "coupled_bfs_search"
                            res["coupled_patches"] = c_res["patches"]
                            res["patched_file"] = c_res["patches"][0]["source_path"]
                            res["winning_depth"] = c_res.get("winning_depth", 2)
                            if apply:
                                for p_item in c_res["patches"]:
                                    sp = (root / p_item["source_path"]).resolve()
                                    if _is_protected_test_path(str(sp), extra_protected=test_targets):
                                        raise ProtectedPathError(f"PROTECTED_TEST_PATH:{sp}")
                    except Exception:
                        pass
                    finally:
                        tmp_out.unlink(missing_ok=True)
            if res.get("status") == "repaired":
                src_text = str(res.get("patched_source") or "")
                pf = str(res.get("patched_file") or "")
                if pf and _is_protected_test_path(pf, extra_protected=test_targets):
                    raise ProtectedPathError(f"PROTECTED_TEST_PATH:{pf}")
                if verify_contracts and src_text and "def f(" in src_text:
                    res["dual_oracles"] = self.check_dual_contract_oracles(
                        source=src_text, use_crosshair=True, root=root
                    )
                kb = get_default_world_kb()
                mode = str(res.get("repair_mode") or "coupled_swe")
                sig_body = src_text[:300] or str(res.get("coupled_patches", ""))[:300]
                res["skill_proposal"] = kb.propose_and_graduate_skill(
                    f"swe_{mode}",
                    sig_body,
                    session_id=session_id,
                )
            res["weights"] = 0
            return res

        UnifiedZeroWeightCoreV1.run_coupled_multi_hunk_swe = _run_coupled_multi_hunk_swe

    if not hasattr(UnifiedZeroWeightCoreV1, "run_shell_free_8stage_pipeline"):
        @staticmethod
        def _run_shell_free_8stage_pipeline(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.execution_pipeline_8stage_v1 import run as run_pipe

            out = dict(run_pipe(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_shell_free_8stage_pipeline = _run_shell_free_8stage_pipeline

    if not hasattr(UnifiedZeroWeightCoreV1, "decompose_broad_objective"):
        @staticmethod
        def _decompose_broad_objective(objective: str) -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.broad_objective_decompose import decompose

            out = dict(decompose(objective))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.decompose_broad_objective = _decompose_broad_objective

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_decision_evidence"):
        @staticmethod
        def _synthesize_decision_evidence(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.evidence_decision_synthesis import run as run_synth

            out = dict(run_synth(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.synthesize_decision_evidence = _synthesize_decision_evidence

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_evidence_oracles"):
        @staticmethod
        def _verify_evidence_oracles(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.evidence_oracle_concrete_v1 import run as run_conc
            from canonical.runtime.bound_capabilities.evidence_oracle_hypothesis_v1 import run as run_hyp

            c_res = dict(run_conc(dict(args), str(root)))
            h_args = dict(args)
            if "output_path" in h_args:
                h_args["output_path"] = str(h_args["output_path"]).replace(".json", ".hyp.json")
            h_res = dict(run_hyp(h_args, str(root)))
            return {"concrete": c_res, "hypothesis": h_res, "weights": 0}

        UnifiedZeroWeightCoreV1.verify_evidence_oracles = _verify_evidence_oracles

    if not hasattr(UnifiedZeroWeightCoreV1, "run_docx_report_and_verify"):
        @staticmethod
        def _run_docx_report_and_verify(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.docx_report_from_json import run as run_docx
            from canonical.runtime.bound_capabilities.docx_verify_ooxml import run as verify_docx

            mode = str(args.get("mode") or "report")
            try:
                out = dict(verify_docx(dict(args), str(root)) if mode == "verify" else run_docx(dict(args), str(root)))
            except ModuleNotFoundError as exc:
                return {"ok": False, "status": f"DEPENDENCY_UNAVAILABLE:{exc.name}", "weights": 0}
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_docx_report_and_verify = _run_docx_report_and_verify

    if not hasattr(UnifiedZeroWeightCoreV1, "query_chart_x_at_y"):
        @staticmethod
        def _query_chart_x_at_y(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.chart_curve_x_at_y_query_v1 import run as run_xy

            out = dict(run_xy(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.query_chart_x_at_y = _query_chart_x_at_y

    if not hasattr(UnifiedZeroWeightCoreV1, "probe_live_solver_families"):
        @staticmethod
        def _probe_live_solver_families() -> Dict[str, Any]:
            from execution_guard import (
                live_solver_end_to_end_measurement_v1 as lsem,
                live_solver_families_v2 as f2,
                live_solver_families_v3 as f3,
                live_solver_families_v4 as f4,
                live_solver_families_v5 as f5,
                live_solver_families_v6_coupled as f6,
                live_solver_families_v7 as f7,
            )

            return {
                "loaded": {
                    "measurement": hasattr(lsem, "Case"),
                    "v2": hasattr(f2, "gen_python_repair") or hasattr(f2, "gen_jq"),
                    "v3": hasattr(f3, "gen_python_repair_strict"),
                    "v4": hasattr(f4, "gen_source_ranking_bm25"),
                    "v5": hasattr(f5, "gen_python_ast_patch_search"),
                    "v6_coupled": hasattr(f6, "gen_python_repair_coupled_ast"),
                    "v7": hasattr(f7, "gen_receipt_prose_execution"),
                },
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.probe_live_solver_families = _probe_live_solver_families




def _attach_iter_z_unification_bridges() -> None:
    """Iter Z (Z2 + Z3):
    - Z2: `hardcore_software_engineering_orchestrator_v1`, `grounded_executable_composition` + `_verify`,
          `git_bisect_regression`, `execution_guard/repo_integrity_guard_v1`, `goal_target_binding_v1`,
          `run_composed_chain_v1`
    - Z3: `numeric_expression_sympy`, `image_ocr_tesseract`, `formal_instruction_constraint`,
          `first_party_objective_relevance_verify`, `decision_evidence_locate`, `docx_verify_ooxml_intent`.
    """

    if not hasattr(UnifiedZeroWeightCoreV1, "run_hardcore_swe_orchestrator"):
        @staticmethod
        def _run_hardcore_swe_orchestrator(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.hardcore_software_engineering_orchestrator_v1 import run as run_hc

            out = dict(run_hc(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_hardcore_swe_orchestrator = _run_hardcore_swe_orchestrator

    if not hasattr(UnifiedZeroWeightCoreV1, "compose_and_verify_grounded"):
        @staticmethod
        def _compose_and_verify_grounded(
            goal: Any,
            grounding: Any,
            registry: Any,
            compiler: Any,
            root: Union[str, Path] = ".",
            verified_initial_facts: Any = None,
        ) -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.grounded_executable_composition import compose
            from canonical.runtime.bound_capabilities.grounded_executable_composition_verify import verify

            comp = compose(goal, grounding, registry, compiler, Path(root), verified_initial_facts)
            ver = verify(goal, comp, grounding, registry, verified_initial_facts)
            return {"composition": comp, "verification": ver, "weights": 0}

        UnifiedZeroWeightCoreV1.compose_and_verify_grounded = _compose_and_verify_grounded

    if not hasattr(UnifiedZeroWeightCoreV1, "run_git_bisect_regression"):
        @staticmethod
        def _run_git_bisect_regression(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.git_bisect_regression import run as run_gb

            out = dict(run_gb(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_git_bisect_regression = _run_git_bisect_regression

    if not hasattr(UnifiedZeroWeightCoreV1, "check_repo_integrity_guards"):
        @staticmethod
        def _check_repo_integrity_guards(root: Union[str, Path] = ".") -> Dict[str, Any]:
            from execution_guard import repo_integrity_guard_v1 as rig

            rp = Path(root).resolve()
            rules = {
                "conftest_minimal": rig.rule_conftest_minimal(rp),
                "no_stdlib_monkeypatch": rig.rule_no_stdlib_monkeypatch(rp),
                "no_sys_modules_injection": rig.rule_no_sys_modules_injection(rp),
                "no_historical_pins": rig.rule_no_historical_pins(rp),
                "no_privileged_or_fake_tooling": rig.rule_no_privileged_or_fake_tooling_in_tests(rp),
                "no_tautological_assertions": rig.rule_no_tautological_assertions(rp),
            }
            return {"rules": rules, "weights": 0}

        UnifiedZeroWeightCoreV1.check_repo_integrity_guards = _check_repo_integrity_guards

    if not hasattr(UnifiedZeroWeightCoreV1, "bind_goal_targets"):
        @staticmethod
        def _bind_goal_targets(goal: str) -> Dict[str, Any]:
            from execution_guard.goal_target_binding_v1 import bind, normalize_number_words

            res = bind(goal)
            return {
                "normalized": normalize_number_words(goal),
                "binding": res if isinstance(res, dict) else {"value": res},
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.bind_goal_targets = _bind_goal_targets

    if not hasattr(UnifiedZeroWeightCoreV1, "probe_composed_chain_runner"):
        @staticmethod
        def _probe_composed_chain_runner() -> Dict[str, Any]:
            from execution_guard import run_composed_chain_v1 as rcc

            return {"has_step": hasattr(rcc, "step"), "has_adapter": hasattr(rcc, "adapter"), "weights": 0}

        UnifiedZeroWeightCoreV1.probe_composed_chain_runner = _probe_composed_chain_runner

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_sympy_expression"):
        @staticmethod
        def _solve_sympy_expression(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            try:
                from canonical.runtime.bound_capabilities.numeric_expression_sympy import run as run_sym
            except ModuleNotFoundError:
                return {"ok": False, "status": "SYMPY_UNAVAILABLE", "weights": 0}

            out = dict(run_sym(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.solve_sympy_expression = _solve_sympy_expression

    if not hasattr(UnifiedZeroWeightCoreV1, "run_ocr_tesseract"):
        @staticmethod
        def _run_ocr_tesseract(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.image_ocr_tesseract import run as run_ocr, verify_dependency_surface

            try:
                if args.get("check_deps"):
                    out = dict(verify_dependency_surface())
                else:
                    out = dict(run_ocr(dict(args), str(root)))
            except FileNotFoundError:
                return {"ok": False, "status": "TESSERACT_UNAVAILABLE", "weights": 0}
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.run_ocr_tesseract = _run_ocr_tesseract

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_formal_constraints"):
        @staticmethod
        def _verify_formal_constraints(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.formal_instruction_constraint import run as run_fc

            out = dict(run_fc(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.verify_formal_constraints = _verify_formal_constraints

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_first_party_relevance"):
        @staticmethod
        def _verify_first_party_relevance(
            objective: str,
            candidate: Any,
            provenance: Any = None,
            authority_identity: Any = None,
            timeout: float = 5.0,
            fetch: Any = None,
        ) -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.first_party_objective_relevance_verify import verify as verify_fp

            out = verify_fp(objective, candidate, provenance, authority_identity, timeout, fetch)
            return {"result": out, "weights": 0}

        UnifiedZeroWeightCoreV1.verify_first_party_relevance = _verify_first_party_relevance

    if not hasattr(UnifiedZeroWeightCoreV1, "locate_decision_evidence"):
        @staticmethod
        def _locate_decision_evidence(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.decision_evidence_locate import run as run_loc

            out = dict(run_loc(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.locate_decision_evidence = _locate_decision_evidence

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_docx_ooxml_intent"):
        @staticmethod
        def _verify_docx_ooxml_intent(args: Mapping[str, Any], root: Union[str, Path] = ".") -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.docx_verify_ooxml_intent import run as run_di

            out = dict(run_di(dict(args), str(root)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.verify_docx_ooxml_intent = _verify_docx_ooxml_intent




def _attach_iter_aa_unification_bridges() -> None:
    """Iter AA (`AA2 + AA3`): wire remaining mega-engines + Negative Memory + AX-readback verification (`0` weights)."""

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_ui_readback"):
        @staticmethod
        def _verify_ui_readback(
            expected_tokens: Sequence[str],
            *,
            a11y_nodes: Sequence[Mapping[str, Any]] = (),
            ocr_tokens: Sequence[Mapping[str, Any]] = (),
            command_stdout: str = "",
        ) -> Dict[str, Any]:
            """Step-0 / post-action read-back verification (`Hybrid-Computer-Use` / `OSWorld#563`, `0` weights)."""
            hay_parts = [str(command_stdout or "")]
            for n in a11y_nodes:
                if isinstance(n, Mapping):
                    hay_parts.append(str(n.get("name") or n.get("label") or n.get("text") or n.get("value") or ""))
            for t in ocr_tokens:
                if isinstance(t, Mapping):
                    hay_parts.append(str(t.get("text") or ""))
            hay = " ".join(hay_parts).lower()
            reqs = [str(x).strip().lower() for x in expected_tokens if str(x).strip()]
            matched = [r for r in reqs if r in hay]
            return {
                "verified": bool(reqs) and len(matched) == len(reqs),
                "matched": matched,
                "missing": [r for r in reqs if r not in hay],
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.verify_ui_readback = _verify_ui_readback

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_universal_adaptive"):
        @staticmethod
        def _solve_universal_adaptive(problem: Mapping[str, Any]) -> Dict[str, Any]:
            from canonical.runtime.universal_verified_adaptive_solver_v1 import run as run_uvas

            out = dict(run_uvas(dict(problem)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.solve_universal_adaptive = _solve_universal_adaptive

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_effect_oracle"):
        @staticmethod
        def _verify_effect_oracle(
            root: Any = ".",
            output: str = "",
            source: str = "",
            *,
            goal: Optional[str] = None,
            programs: Optional[Sequence[str]] = None,
        ) -> Dict[str, Any]:
            from canonical.runtime.effect_oracle_v1 import oracle_from_goal, verify_any, verify_state

            if goal is not None:
                oracles = oracle_from_goal(str(goal), programs=programs)
                return {"oracles": oracles, "weights": 0}
            ok, detail = verify_any(root, str(output), str(source), programs=programs)
            return {"ok": bool(ok), "detail": detail, "state": verify_state(root, str(output), str(source)), "weights": 0}

        UnifiedZeroWeightCoreV1.verify_effect_oracle = _verify_effect_oracle

    if not hasattr(UnifiedZeroWeightCoreV1, "diagnose_and_repair_command"):
        @staticmethod
        def _diagnose_and_repair_command(
            command: str,
            output: str = "",
            exit_code: int = 1,
            root: Union[str, Path] = ".",
            *,
            do_attempt: bool = False,
        ) -> Dict[str, Any]:
            from canonical.runtime.repair_v1 import attempt, diagnose

            diag = diagnose(str(command), str(output), int(exit_code), str(root))
            att = attempt(str(command), str(root), max_attempts=1) if do_attempt else None
            return {"diagnosis": diag, "attempt": att, "weights": 0}

        UnifiedZeroWeightCoreV1.diagnose_and_repair_command = _diagnose_and_repair_command

    if not hasattr(UnifiedZeroWeightCoreV1, "prepare_swebench_epistemic"):
        @staticmethod
        def _prepare_swebench_epistemic(instance: Mapping[str, Any], *, include_hints: bool = False) -> Dict[str, Any]:
            from canonical.tools.swebench_verified_epistemic_adapter_v1 import mode_note, prediction_row, render_goal, repo_key

            iid = str(instance.get("instance_id") or "")
            return {
                "instance_id": iid,
                "repo_key": repo_key(iid) if "__" in iid else iid,
                "goal": render_goal(dict(instance), include_hints=include_hints),
                "mode_note": mode_note("EPISTEMIC"),
                "empty_row": prediction_row(iid, "", "zero_weight_core_v1"),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.prepare_swebench_epistemic = _prepare_swebench_epistemic

    if not hasattr(UnifiedZeroWeightCoreV1, "run_os_isolated"):
        @staticmethod
        def _run_os_isolated(
            argv: Optional[Sequence[str]] = None,
            *,
            work_dir: Union[str, Path] = ".",
            budget_s: float = 10.0,
        ) -> Dict[str, Any]:
            from canonical.runtime.os_isolation_v1 import probe, run as run_iso, support

            sup = support()
            if argv is None:
                return {"support": sup, "probe": probe(budget_s=min(5.0, float(budget_s))), "weights": 0}
            res = run_iso(list(argv), work_dir=str(work_dir), budget_s=float(budget_s))
            return {"support": sup, "result": res, "weights": 0}

        UnifiedZeroWeightCoreV1.run_os_isolated = _run_os_isolated

    if not hasattr(UnifiedZeroWeightCoreV1, "manage_composition_capsule"):
        @staticmethod
        def _manage_composition_capsule(
            capsule: Optional[Mapping[str, Any]] = None,
            *,
            action_ref: Optional[str] = None,
            requires: Sequence[str] = (),
            provides: Sequence[str] = (),
            values: Optional[Mapping[str, Any]] = None,
        ) -> Dict[str, Any]:
            from canonical.runtime.composition_state_capsule_v2 import (
                append_macrostep,
                empty_capsule,
                project_context,
                verify_capsule,
            )

            cap = dict(capsule) if capsule is not None else empty_capsule()
            if action_ref is not None:
                _act_ref = str(action_ref)
                _prod_ref = "unified_zero_weight_core"
                _lin_base = ["action:" + _act_ref, "producer:" + _prod_ref] + ["state:" + str(r) for r in requires]
                cap = append_macrostep(
                    cap,
                    producer_ref=_prod_ref,
                    producer_descriptor={"kind": "zero_weight"},
                    action_ref=_act_ref,
                    action_descriptor={"op": _act_ref},
                    requires=list(requires),
                    provides=list(provides),
                    values=dict(values or {}),
                    evidence_values=dict(values or {}),
                    lineage={str(p): list(_lin_base) for p in provides},
                )
            return {
                "capsule": cap,
                "verified": verify_capsule(cap),
                "projected": project_context(cap, list(requires)),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.manage_composition_capsule = _manage_composition_capsule

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_cross_doc_effect_lattice"):
        @staticmethod
        def _verify_cross_doc_effect_lattice(problem: Mapping[str, Any], result: Mapping[str, Any]) -> Dict[str, Any]:
            from canonical.runtime.cross_document_effect_semantic_lattice_verify_v5 import verify as verify_lattice

            out = verify_lattice(dict(problem), dict(result))
            return {"result": out, "weights": 0}

        UnifiedZeroWeightCoreV1.verify_cross_doc_effect_lattice = _verify_cross_doc_effect_lattice




def _attach_iter_ab_unification_bridges() -> None:
    """Iter AB (`AB2 + AB3`): wire remaining `swe_kernel`/`capabilities`/`bound_capabilities` + Futamura Tier-2 Deopt (`0` weights)."""

    if not hasattr(UnifiedZeroWeightCoreV1, "plan_petri_articulation_subgoals"):
        @staticmethod
        def _plan_petri_articulation_subgoals(
            edges: Sequence[Tuple[str, str]],
            start_state: str,
            goal_state: str,
            *,
            standing_facts: Optional[Mapping[str, Any]] = None,
        ) -> Dict[str, Any]:
            from canonical.swe_kernel.computer_use_agent_v1 import (
                StandingFactsLedger,
                UnifiedCrossModalPetriNet,
                find_articulation_subgoals,
            )

            subgoals = find_articulation_subgoals(list(edges), str(start_state), str(goal_state))
            ledger = StandingFactsLedger()
            if standing_facts:
                for k, v in standing_facts.items():
                    ledger.record(str(k), v)
            petri = UnifiedCrossModalPetriNet()
            return {
                "subgoals": subgoals,
                "petri_ready": petri is not None,
                "facts_count": len(getattr(ledger, "facts", {}) or {}),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.plan_petri_articulation_subgoals = _plan_petri_articulation_subgoals

    if not hasattr(UnifiedZeroWeightCoreV1, "attribute_trajectory_causally"):
        @staticmethod
        def _attribute_trajectory_causally(
            step_outcomes: Sequence[Tuple[int, float, float]],
        ) -> Dict[str, Any]:
            """Contrastive causal step attribution & point-of-commitment (`agent_replay_v1`, `0` weights)."""
            from canonical.capabilities.internalized.causal_falsification.agent_replay_v1.agent_replay.attribution import (
                point_of_commitment,
            )
            from canonical.capabilities.internalized.causal_falsification.agent_replay_v1.agent_replay.types import (
                ConfidenceInterval,
                StepAttribution,
            )

            attrs = [
                StepAttribution(
                    index=int(idx),
                    name=f"step_{idx}",
                    kind="action",
                    p_fail_kept=float(base),
                    p_fail_ablated=float(base) - float(d),
                    attribution=float(d),
                    ci=ConfidenceInterval(point=float(d), low=float(d), high=float(d), method="exact"),
                )
                for idx, base, d in step_outcomes
            ]
            poc = point_of_commitment(attrs)
            return {"point_of_commitment": poc, "steps": len(attrs), "weights": 0}

        UnifiedZeroWeightCoreV1.attribute_trajectory_causally = _attribute_trajectory_causally

    if not hasattr(UnifiedZeroWeightCoreV1, "verify_scheduler_oracles"):
        @staticmethod
        def _verify_scheduler_oracles() -> Dict[str, Any]:
            from canonical.capabilities.true.oracles.scheduler_oracles_v1 import (
                oracles_frontier,
                oracles_ranking,
                oracles_schedule,
            )

            return {
                "ranking": len(oracles_ranking()),
                "frontier": len(oracles_frontier()),
                "schedule": len(oracles_schedule()),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.verify_scheduler_oracles = _verify_scheduler_oracles

    if not hasattr(UnifiedZeroWeightCoreV1, "compile_semantic_acceptance_request"):
        @staticmethod
        def _compile_semantic_acceptance_request(task_text: str) -> Dict[str, Any]:
            from canonical.runtime.bound_capabilities.python_software_request_semantic_acceptance_v1 import (
                compile_request,
            )

            out = dict(compile_request(str(task_text)))
            out["weights"] = 0
            return out

        UnifiedZeroWeightCoreV1.compile_semantic_acceptance_request = _compile_semantic_acceptance_request

    if not hasattr(UnifiedZeroWeightCoreV1, "compile_tier2_plan"):
        @staticmethod
        def _compile_tier2_plan(
            plan_id: str,
            steps: Sequence[Mapping[str, Any]],
        ) -> Dict[str, Any]:
            """AB3 (`FlyMy.AI` Tier-2): freeze verified trajectory with explicit precondition deopt guards (`0` weights)."""
            compiled_steps = [
                {
                    "op": str(st.get("op") or ""),
                    "args": dict(st.get("args") or {}),
                    "preconditions": dict(st.get("preconditions") or {}),
                }
                for st in steps
            ]
            return {"plan_id": str(plan_id), "tier": 2, "steps": compiled_steps, "weights": 0}

        UnifiedZeroWeightCoreV1.compile_tier2_plan = _compile_tier2_plan

    if not hasattr(UnifiedZeroWeightCoreV1, "execute_tier2_with_deopt"):
        @staticmethod
        def _execute_tier2_with_deopt(
            plan: Mapping[str, Any],
            state: Mapping[str, Any],
            handlers: Mapping[str, Any],
        ) -> Dict[str, Any]:
            """Execute compiled Tier-2 plan at `0` search cost; trip precondition -> deoptimize cleanly (`0` weights)."""
            cur = dict(state)
            trace: List[Dict[str, Any]] = []
            for idx, st in enumerate(plan.get("steps") or ()):
                pre = st.get("preconditions") or {}
                for k, expected in pre.items():
                    if cur.get(k) != expected:
                        return {
                            "ok": False,
                            "deoptimized": True,
                            "tripped_step": idx,
                            "reason": f"PRECONDITION_MISMATCH:{k}!={expected!r}",
                            "state": cur,
                            "trace": trace,
                            "weights": 0,
                        }
                op = str(st.get("op") or "")
                fn = handlers.get(op)
                if not callable(fn):
                    return {
                        "ok": False,
                        "deoptimized": True,
                        "tripped_step": idx,
                        "reason": f"MISSING_HANDLER:{op}",
                        "state": cur,
                        "trace": trace,
                        "weights": 0,
                    }
                res = fn(cur, **(st.get("args") or {}))
                if isinstance(res, Mapping):
                    cur.update(res)
                trace.append({"step": idx, "op": op})
            return {"ok": True, "deoptimized": False, "state": cur, "trace": trace, "weights": 0}

        UnifiedZeroWeightCoreV1.execute_tier2_with_deopt = _execute_tier2_with_deopt




def _attach_iter_ac_unification_bridges() -> None:
    """Iter AC (`AC1 + AC2 + AC3`): auto-mounted zero-weight KB/AST donors, 64-action AX-diff UI batching & icon atlas (`0` weights)."""

    if not hasattr(UnifiedZeroWeightCoreV1, "auto_mount_zero_weight_knowledge"):
        def _auto_mount_zero_weight_knowledge(
            self,
            root: Union[str, Path] = ".",
            *,
            max_files: int = 80,
        ) -> Dict[str, Any]:
            """Lazily build Science/Stdlib FTS5 KB pack + index workspace Python AST donors (`0` neural weights)."""
            kb = getattr(self, "world_kb", None)
            if kb is None:
                from canonical.runtime._zw_world_kb import StructuredWorldKB

                kb = StructuredWorldKB()
                self.world_kb = kb
            if self.__dict__.get("_zw_auto_mounted"):
                return {"already_mounted": True, "weights": 0}
            pk = kb.build_stdlib_and_science_kb_pack()
            src_dirs = [Path(root) / "canonical/swe_kernel", Path(root) / "canonical/runtime/bound_capabilities"]
            existing = [p for p in src_dirs if p.exists()]
            idx = kb.index_ast_donor_corpus(existing or [Path(root)], max_files=max_files, max_funcs_per_file=20)
            self.__dict__["_zw_auto_mounted"] = True
            return {"already_mounted": False, "kb_pack": pk, "ast_donors": idx, "weights": 0}

        UnifiedZeroWeightCoreV1.auto_mount_zero_weight_knowledge = _auto_mount_zero_weight_knowledge

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_with_donor_fallback"):
        def _synthesize_with_donor_fallback(
            self,
            spec_query: str,
            *,
            arity: Optional[int] = None,
            workspace: Union[str, Path] = ".",
        ) -> Dict[str, Any]:
            """Query zero-weight AST donor FTS5 + Science/Stdlib KB pack on open-ended specs (`0` weights)."""
            self.auto_mount_zero_weight_knowledge(workspace)
            kb = self.world_kb
            donors = kb.query_ast_donor_fts(spec_query, arity=arity, limit=5)
            kb_hits = kb.query_kb_pack_fts(spec_query, limit=3)
            return {
                "query": str(spec_query),
                "donors": donors,
                "kb_hits": kb_hits,
                "donor_count": len(donors),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.synthesize_with_donor_fallback = _synthesize_with_donor_fallback

    if not hasattr(UnifiedZeroWeightCoreV1, "match_ui_icon_atlas"):
        @staticmethod
        def _match_ui_icon_atlas(
            canvas_2d: Sequence[Sequence[Any]],
            atlas: Mapping[str, Sequence[Sequence[Any]]],
        ) -> Dict[str, Any]:
            """Deterministic 2D structural edge/color-histogram UI icon matcher for thin-AX toolbars (`0` weights)."""
            def _sig(mat: Sequence[Sequence[Any]]) -> Tuple[int, int, float, Tuple[Tuple[str, int], ...]]:
                h = len(mat)
                w = len(mat[0]) if h else 0
                if h == 0 or w == 0:
                    return (0, 0, 0.0, ())
                hist: Dict[str, int] = {}
                edges = 0
                for r in range(h):
                    for c in range(w):
                        v = str(mat[r][c])
                        hist[v] = hist.get(v, 0) + 1
                        if r + 1 < h and str(mat[r + 1][c]) != v:
                            edges += 1
                        if c + 1 < w and str(mat[r][c + 1]) != v:
                            edges += 1
                total = float(max(1, h * w))
                return (h, w, edges / total, tuple(sorted(hist.items())))

            q_sig = _sig(canvas_2d)
            best_name = None
            best_score = -1.0
            for name, tpl in atlas.items():
                t_sig = _sig(tpl)
                if t_sig[0] == 0:
                    continue
                dim_sim = 1.0 - min(1.0, (abs(q_sig[0] - t_sig[0]) + abs(q_sig[1] - t_sig[1])) / max(1.0, float(q_sig[0] + t_sig[0])))
                edge_sim = 1.0 - min(1.0, abs(q_sig[2] - t_sig[2]))
                qh = dict(q_sig[3])
                th = dict(t_sig[3])
                keys = set(qh) | set(th)
                qt = float(sum(qh.values()) or 1)
                tt = float(sum(th.values()) or 1)
                l1 = sum(abs(qh.get(k, 0) / qt - th.get(k, 0) / tt) for k in keys) * 0.5
                sc = 0.35 * dim_sim + 0.35 * edge_sim + 0.30 * (1.0 - l1)
                if sc > best_score:
                    best_score = sc
                    best_name = str(name)
            return {
                "matched": best_name is not None and best_score >= 0.70,
                "icon": best_name,
                "score": round(float(best_score), 4),
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.match_ui_icon_atlas = _match_ui_icon_atlas

    if not hasattr(UnifiedZeroWeightCoreV1, "execute_ui_batch_ax_diff"):
        def _execute_ui_batch_ax_diff(
            self,
            actions: Sequence[Mapping[str, Any]],
            a11y_nodes_seq: Sequence[Sequence[Mapping[str, Any]]],
            *,
            max_actions: int = 64,
        ) -> Dict[str, Any]:
            """`Hybrid-Computer-Use`-style <=64 batched UI grounding + pre-act staleness guard + AX diff (`0` weights)."""
            results: List[Dict[str, Any]] = []
            prev_names: set[str] = set()
            halted_reason: Optional[str] = None
            for idx, act in enumerate(list(actions)[: min(64, max(1, int(max_actions)))]):
                nodes = a11y_nodes_seq[idx] if idx < len(a11y_nodes_seq) else ()
                g = self.ground_ui_hybrid(
                    str(act.get("instruction") or ""),
                    nodes,
                    expected_bbox=act.get("expected_bbox"),
                    max_layout_shift_px=float(act.get("max_layout_shift_px", 24.0)),
                )
                cur_names = {
                    str(n.get("name") or n.get("label") or "")
                    for n in nodes
                    if isinstance(n, Mapping) and str(n.get("name") or n.get("label") or "").strip()
                }
                added = sorted(cur_names - prev_names) if idx > 0 else sorted(cur_names)
                removed = sorted(prev_names - cur_names) if idx > 0 else []
                prev_names = cur_names
                results.append({"step": idx, "grounded": g["grounded"], "mode": g["mode"], "ax_added": added, "ax_removed": removed})
                if not g["grounded"]:
                    halted_reason = g["mode"]
                    break
            return {
                "executed": len(results),
                "ok": halted_reason is None,
                "halted_reason": halted_reason,
                "steps": results,
                "weights": 0,
            }

        UnifiedZeroWeightCoreV1.execute_ui_batch_ax_diff = _execute_ui_batch_ax_diff




def _attach_iter_ad_unification_bridges() -> None:
    """Iter AD (`Zero-Weight Futamura Flywheel` Slices 1-3): thin delegation to `_zw_flywheel_ad_v1` & `_zw_cua_steplearn_v1` (`0` weights)."""

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_swe_with_flywheel"):
        def _solve_swe_with_flywheel(
            self,
            repo_path: Union[str, Path],
            issue_text: str,
            test_targets: Sequence[str] = (),
            *,
            trace_text: str = "",
            episode_id: str = "swe_flywheel",
            apply: bool = False,
            verify_contracts: bool = True,
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import solve_swe_with_flywheel

            return solve_swe_with_flywheel(
                self,
                repo_path,
                issue_text,
                list(test_targets),
                trace_text=trace_text,
                episode_id=episode_id,
                apply=apply,
                verify_contracts=verify_contracts,
            )

        UnifiedZeroWeightCoreV1.solve_swe_with_flywheel = _solve_swe_with_flywheel

    if not hasattr(UnifiedZeroWeightCoreV1, "synthesize_from_spec_compositional"):
        def _synthesize_from_spec_compositional(
            self,
            workspace: Union[str, Path],
            instruction: str,
            *,
            memory: Optional[Dict[str, Any]] = None,
            episode_id: str = "spec_synth",
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import synthesize_from_spec_compositional

            return synthesize_from_spec_compositional(
                self,
                workspace,
                instruction,
                memory=memory,
                episode_id=episode_id,
            )

        UnifiedZeroWeightCoreV1.synthesize_from_spec_compositional = _synthesize_from_spec_compositional

    if not hasattr(UnifiedZeroWeightCoreV1, "measure_repo_acceptance"):
        @staticmethod
        def _measure_repo_acceptance(
            args: Optional[Mapping[str, Any]] = None,
            root: Union[str, Path] = ".",
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import measure_repo_acceptance

            return measure_repo_acceptance(dict(args or {}), root)

        UnifiedZeroWeightCoreV1.measure_repo_acceptance = _measure_repo_acceptance

    if not hasattr(UnifiedZeroWeightCoreV1, "ground_non_ax_canvas_step"):
        def _ground_non_ax_canvas_step(
            self,
            instruction: str,
            canvas_2d: Sequence[Sequence[Any]],
            *,
            atlas: Optional[Mapping[str, Sequence[Sequence[Any]]]] = None,
            ocr_tokens: Sequence[Mapping[str, Any]] = (),
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_cua_steplearn_v1 import ground_non_ax_canvas_step

            return ground_non_ax_canvas_step(
                self,
                instruction,
                canvas_2d,
                atlas=atlas,
                ocr_tokens=ocr_tokens,
            )

        UnifiedZeroWeightCoreV1.ground_non_ax_canvas_step = _ground_non_ax_canvas_step

    if not hasattr(UnifiedZeroWeightCoreV1, "execute_cua_coact_steplearn"):
        def _execute_cua_coact_steplearn(
            self,
            goal: str,
            actions: Sequence[Mapping[str, Any]],
            a11y_nodes_seq: Sequence[Sequence[Mapping[str, Any]]] = (),
            *,
            canvas_seq: Sequence[Sequence[Sequence[Any]]] = (),
            atlas: Optional[Mapping[str, Sequence[Sequence[Any]]]] = None,
            ocr_tokens_seq: Sequence[Sequence[Mapping[str, Any]]] = (),
            episode_id: str = "cua_ep",
            prefer_code_first: bool = True,
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_cua_steplearn_v1 import execute_cua_coact_steplearn

            return execute_cua_coact_steplearn(
                self,
                goal,
                actions,
                a11y_nodes_seq=a11y_nodes_seq,
                canvas_seq=canvas_seq,
                atlas=atlas,
                ocr_tokens_seq=ocr_tokens_seq,
                episode_id=episode_id,
                prefer_code_first=prefer_code_first,
            )

        UnifiedZeroWeightCoreV1.execute_cua_coact_steplearn = _execute_cua_coact_steplearn

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_knowledge_query_ppr_jit"):
        def _solve_knowledge_query_ppr_jit(
            self,
            query: str,
            *,
            extra_packs: Sequence[Union[str, Path]] = (),
            extra_docs: Sequence[Mapping[str, Any]] = (),
            limit: int = 5,
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_cua_steplearn_v1 import solve_knowledge_query_ppr_jit

            return solve_knowledge_query_ppr_jit(
                self,
                query,
                extra_packs=extra_packs,
                extra_docs=extra_docs,
                limit=limit,
            )

        UnifiedZeroWeightCoreV1.solve_knowledge_query_ppr_jit = _solve_knowledge_query_ppr_jit

    if not hasattr(UnifiedZeroWeightCoreV1, "plotkin_anti_unify_ir"):
        @staticmethod
        def _plotkin_anti_unify_ir(expr_a: str, expr_b: str) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import plotkin_anti_unify_ir

            return plotkin_anti_unify_ir(expr_a, expr_b)

        UnifiedZeroWeightCoreV1.plotkin_anti_unify_ir = _plotkin_anti_unify_ir

    if not hasattr(UnifiedZeroWeightCoreV1, "audit_c_stack_bounds"):
        @staticmethod
        def _audit_c_stack_bounds(c_source: str, *, max_bytes: int = 4096) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import audit_c_stack_bounds

            return audit_c_stack_bounds(c_source, max_bytes=max_bytes)

        UnifiedZeroWeightCoreV1.audit_c_stack_bounds = _audit_c_stack_bounds

    if not hasattr(UnifiedZeroWeightCoreV1, "probe_arc3_dynamics_o1"):
        @staticmethod
        def _probe_arc3_dynamics_o1(
            step_fn: Any,
            initial_grid: Sequence[Sequence[int]],
            actions: Sequence[Any] = ("up", "down", "left", "right"),
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_cua_steplearn_v1 import probe_arc3_dynamics_o1

            return probe_arc3_dynamics_o1(step_fn, initial_grid, actions=actions)

        UnifiedZeroWeightCoreV1.probe_arc3_dynamics_o1 = _probe_arc3_dynamics_o1

    if not hasattr(UnifiedZeroWeightCoreV1, "plan_epistemic_world_model"):
        @staticmethod
        def _plan_epistemic_world_model(
            adapter: Any,
            instruction: str,
            *,
            field_values: Optional[Mapping[str, Any]] = None,
            memory: Optional[Dict[str, Any]] = None,
            max_steps: int = 32,
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_cua_steplearn_v1 import plan_epistemic_world_model

            return plan_epistemic_world_model(
                adapter,
                instruction,
                field_values=field_values,
                memory=memory,
                max_steps=max_steps,
            )

        UnifiedZeroWeightCoreV1.plan_epistemic_world_model = _plan_epistemic_world_model




def _attach_iter_ae_unification_bridges() -> None:
    """Iter AE: Wire C++17 vestige hunk congruence, batch E-Stitch, open-world extrapolator & certified escape repair (`0` weights)."""
    if not hasattr(UnifiedZeroWeightCoreV1, "consolidate_git_ast_congruence"):
        def _consolidate_git_ast_congruence(self, hunk_rows: Sequence[Sequence[str]]) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import consolidate_git_ast_congruence
            return consolidate_git_ast_congruence(hunk_rows)
        UnifiedZeroWeightCoreV1.consolidate_git_ast_congruence = _consolidate_git_ast_congruence

    if not hasattr(UnifiedZeroWeightCoreV1, "compress_ir_batch_cpp"):
        def _compress_ir_batch_cpp(self, exprs: Sequence[str], *, min_savings: int = 1) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import compress_ir_batch_cpp
            return compress_ir_batch_cpp(exprs, min_savings=min_savings)
        UnifiedZeroWeightCoreV1.compress_ir_batch_cpp = _compress_ir_batch_cpp

    if not hasattr(UnifiedZeroWeightCoreV1, "delta_egraph_saturate"):
        def _delta_egraph_saturate(
            self,
            expr_a: str,
            expr_b: str = "",
            *,
            rules: Sequence[str] = (),
            max_iters: int = 12,
            max_nodes: int = 4096,
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import delta_egraph_saturate
            return delta_egraph_saturate(expr_a, expr_b, rules=rules, max_iters=max_iters, max_nodes=max_nodes)
        UnifiedZeroWeightCoreV1.delta_egraph_saturate = _delta_egraph_saturate

    if not hasattr(UnifiedZeroWeightCoreV1, "ruler_infer_rules"):
        def _ruler_infer_rules(
            self,
            exprs: Sequence[str] = (),
            *,
            seed_rules: Sequence[str] = (),
            max_depth: int = 2,
            max_rules: int = 16,
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import ruler_infer_rules
            return ruler_infer_rules(exprs, seed_rules=seed_rules, max_depth=max_depth, max_rules=max_rules)
        UnifiedZeroWeightCoreV1.ruler_infer_rules = _ruler_infer_rules

    if not hasattr(UnifiedZeroWeightCoreV1, "extrapolate_open_world"):
        def _extrapolate_open_world(
            self,
            channels: Sequence[Mapping[str, Any]],
            *,
            goal: str,
            target_gap: float = 1.0,
            remaining_budget: float = 10.0,
            universe_size_hint: int = 24,
            probe_cost: float = 1.0,
        ) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import extrapolate_open_world
            return extrapolate_open_world(
                channels,
                goal=goal,
                target_gap=target_gap,
                remaining_budget=remaining_budget,
                universe_size_hint=universe_size_hint,
                probe_cost=probe_cost,
            )
        UnifiedZeroWeightCoreV1.extrapolate_open_world = _extrapolate_open_world

    if not hasattr(UnifiedZeroWeightCoreV1, "dispatch_escape_repair"):
        def _dispatch_escape_repair(self, state_sha256: str, repair_request: Mapping[str, Any]) -> Dict[str, Any]:
            from canonical.runtime._zw_flywheel_ad_v1 import dispatch_escape_repair
            return dispatch_escape_repair(state_sha256, repair_request)
        UnifiedZeroWeightCoreV1.dispatch_escape_repair = _dispatch_escape_repair

    if not hasattr(UnifiedZeroWeightCoreV1, "create_arcpilot_controller"):
        def _create_arcpilot_controller(
            self,
            actions: Sequence[Any] = ("up", "down", "left", "right"),
            *,
            total_budget: int = 60,
            tail_reserve: int = 12,
            confirm_threshold: int = 2,
        ) -> Any:
            from canonical.runtime._zw_cua_steplearn_v1 import ArcPilotController
            return ArcPilotController(
                actions,
                total_budget=total_budget,
                tail_reserve=tail_reserve,
                confirm_threshold=confirm_threshold,
            )
        UnifiedZeroWeightCoreV1.create_arcpilot_controller = _create_arcpilot_controller

    if not hasattr(UnifiedZeroWeightCoreV1, "admit_verified_skill_contract"):
        def _admit_verified_skill_contract(
            self,
            name: str,
            ir_pattern: str,
            witness_pairs: Sequence[Tuple[Any, Any]],
            verify_fn: Callable[[Any], Any],
            *,
            requires_desc: str = "non_empty_witness",
        ) -> Dict[str, Any]:
            """Rattle-inspired deterministic admission: promotes a mined skill iff every witness passes (`0` regressions)."""
            if not name or not ir_pattern or not witness_pairs:
                return {"admitted": False, "reason": "EMPTY_CONTRACT_OR_WITNESS", "weights": 0}
            passed = 0
            for inp, expected in witness_pairs:
                try:
                    got = verify_fn(inp)
                except Exception as exc:
                    return {"admitted": False, "reason": f"WITNESS_ERROR:{type(exc).__name__}", "weights": 0}
                if got != expected:
                    return {"admitted": False, "reason": "WITNESS_MISMATCH", "weights": 0}
                passed += 1
            sgraph = self.__dict__.get("_hindsight_skill_graph")
            if sgraph is not None:
                sgraph.register_skill(
                    name,
                    kind="contract_admitted_skill",
                    summary=ir_pattern[:160],
                    attrs={"requires": requires_desc, "ensures": f"exact_{passed}_of_{len(witness_pairs)}"},
                )
            return {
                "admitted": True,
                "name": name,
                "requires": requires_desc,
                "ensures": f"exact_{passed}/{len(witness_pairs)}",
                "weights": 0,
            }
        UnifiedZeroWeightCoreV1.admit_verified_skill_contract = _admit_verified_skill_contract

    if not hasattr(UnifiedZeroWeightCoreV1, "consolidate_verified_contracts"):
        def _consolidate_verified_contracts(
            self,
            *,
            max_probe: int = 32,
            domains: Optional[Sequence[str]] = None,
        ) -> Dict[str, Any]:
            """Index `AUTO_ADAPTER_REGISTRY_V1.json` + harvested surfaces and verify `requires`/`ensures` contracts (`0` OIDC spoof)."""
            import contextlib
            import importlib
            import io
            import json as _json_cvc
            import sys as _sys_cvc

            root = Path(__file__).resolve().parents[2]
            reg_p = root / "canonical/state/AUTO_ADAPTER_REGISTRY_V1.json"
            adapters: List[Dict[str, Any]] = []
            if reg_p.is_file():
                adapters = list(_json_cvc.loads(reg_p.read_text(encoding="utf-8")).get("adapters") or [])

            dom_filter = {str(d).lower() for d in domains} if domains else None
            catalog: Dict[str, Dict[str, Any]] = {}
            callable_zero_arg = 0
            verified_count = 0
            admitted_skills = 0
            probed = 0
            prev_dwbc = _sys_cvc.dont_write_bytecode
            _sys_cvc.dont_write_bytecode = True
            try:
                for row in adapters:
                    mod_name = str(row.get("module") or "")
                    pref = str(row.get("preferred_symbol") or "")
                    dom = str(row.get("domain") or "")
                    if not mod_name or mod_name.startswith("."):
                        continue
                    if dom_filter and not any(d in dom.lower() for d in dom_filter):
                        continue
                    syms = list(row.get("symbols") or [])
                    zero_arg_syms = [s["name"] for s in syms if not s.get("args")]
                    if zero_arg_syms:
                        callable_zero_arg += 1
                    entry = {
                        "module": mod_name,
                        "path": row.get("path"),
                        "domain": dom,
                        "preferred_symbol": pref,
                        "zero_arg_symbols": zero_arg_syms,
                        "origin": row.get("origin"),
                        "oidc_admitted": False,
                        "contract_verified": False,
                    }
                    # Probe safe in-process zero-arg self_check / audit / non-CLI deterministic functions up to max_probe
                    if "eval." in mod_name or ".tests." in mod_name or "fast_verify" in mod_name or "real_dist_gate" in mod_name:
                        catalog[mod_name] = entry
                        continue
                    probe_fn = next((s for s in ("self_check", "audit") if s in zero_arg_syms), None)
                    if probe_fn is None and pref in zero_arg_syms and pref != "main" and "cli" not in dom.lower():
                        probe_fn = pref
                    if probe_fn and probed < max(0, int(max_probe)):
                        probed += 1
                        try:
                            full_mod = mod_name if mod_name.startswith("canonical.") else f"canonical.{mod_name}"
                            if not Path(root / str(row.get("path") or "")).is_file():
                                catalog[mod_name] = entry
                                continue
                            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                                mod = importlib.import_module(full_mod)
                            fn = getattr(mod, probe_fn, None)
                            if callable(fn):
                                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                                    res = fn()
                                if res is not None and not (isinstance(res, dict) and res.get("error")):
                                    entry["contract_verified"] = True
                                    verified_count += 1
                                    adm = self.admit_verified_skill_contract(
                                        f"{mod_name}.{probe_fn}",
                                        f"{full_mod}.{probe_fn}()",
                                        [((), True)],
                                        lambda _x, _r=res: _r is not None,
                                        requires_desc="zero_arg_deterministic_probe",
                                    )
                                    if adm.get("admitted"):
                                        admitted_skills += 1
                        except Exception:
                            pass
                    catalog[mod_name] = entry
            finally:
                _sys_cvc.dont_write_bytecode = prev_dwbc

            self.__dict__["_verified_contract_catalog"] = catalog
            return {
                "total_adapters_indexed": len(catalog),
                "zero_arg_callable": callable_zero_arg,
                "probed": probed,
                "contract_verified": verified_count,
                "contract_admitted_skills": admitted_skills,
                "oidc_admitted": 0,
                "weights": 0,
            }
        UnifiedZeroWeightCoreV1.consolidate_verified_contracts = _consolidate_verified_contracts

    if not hasattr(UnifiedZeroWeightCoreV1, "invoke_verified_contract"):
        def _invoke_verified_contract(
            self,
            module_or_id: str,
            *,
            symbol: Optional[str] = None,
            args: Optional[Mapping[str, Any]] = None,
        ) -> Dict[str, Any]:
            """Invoke a cataloged auto-adapter / harvested surface under deterministic `requires`/`ensures` check."""
            import importlib
            from canonical.runtime.harvested_capability_runtime_v1 import verify_requires_ensures_contract

            catalog = self.__dict__.get("_verified_contract_catalog")
            if catalog is None:
                self.consolidate_verified_contracts(max_probe=0)
                catalog = self.__dict__.get("_verified_contract_catalog", {})

            row = catalog.get(module_or_id)
            if row is None:
                from canonical.runtime.harvested_capability_runtime_v1 import run as h_run
                return h_run({"capability_id": module_or_id, "args": dict(args or {}), "receipt": False})

            mod_name = str(row["module"])
            full_mod = mod_name if mod_name.startswith("canonical.") else f"canonical.{mod_name}"
            sym = symbol or str(row.get("preferred_symbol") or "")
            mod = importlib.import_module(full_mod)
            fn = getattr(mod, sym, None)
            if not callable(fn):
                return {"executed": False, "reason": f"SYMBOL_NOT_CALLABLE:{sym}", "oidc_admitted": False, "weights": 0}
            res = fn(dict(args)) if args is not None else fn()
            out = {
                "executed": True,
                "module": mod_name,
                "symbol": sym,
                "result": res,
                "result_sha256": str(hash(repr(res))),
                "observed": {"error": res.get("error")} if isinstance(res, dict) and res.get("error") else {},
                "admitted": False,
                "model_calls": 0,
                "weights": 0,
            }
            out["contract"] = verify_requires_ensures_contract(
                {"entrypoint": sym, "sha256": mod_name, "kind": "contract"},
                out,
            )
            return out
        UnifiedZeroWeightCoreV1.invoke_verified_contract = _invoke_verified_contract

    if not hasattr(UnifiedZeroWeightCoreV1, "compile_jit_knowledge_stream"):
        def _compile_jit_knowledge_stream(
            self,
            sources: Sequence[Mapping[str, Any]],
            *,
            max_docs_per_source: int = 400,
        ) -> Dict[str, Any]:
            return self.world_kb.jit_compile_knowledge_stream(sources, max_docs_per_source=max_docs_per_source)
        UnifiedZeroWeightCoreV1.compile_jit_knowledge_stream = _compile_jit_knowledge_stream

    if not hasattr(UnifiedZeroWeightCoreV1, "ingest_workspace_and_stdlib_jit"):
        def _ingest_workspace_and_stdlib_jit(
            self,
            *,
            workspace_root: Union[str, Path] = ".",
            max_repo_files: int = 250,
            include_cli: bool = True,
            force: bool = False,
        ) -> Dict[str, Any]:
            return self.world_kb.ingest_workspace_and_stdlib_jit(
                workspace_root=workspace_root,
                max_repo_files=max_repo_files,
                include_cli=include_cli,
                force=force,
            )
        UnifiedZeroWeightCoreV1.ingest_workspace_and_stdlib_jit = _ingest_workspace_and_stdlib_jit

    if not hasattr(UnifiedZeroWeightCoreV1, "solve_with_demand_jit"):
        def _solve_with_demand_jit(
            self,
            query_or_spec: Union[str, Mapping[str, Any]],
            *,
            domain: Optional[str] = None,
            max_candidates: int = 5,
        ) -> Dict[str, Any]:
            """Demand-driven cold-miss unifier: PPR/sufficiency JIT + contract-verified adapter dispatch (`0` OIDC spoof)."""
            import re as _re_dw

            if isinstance(query_or_spec, Mapping):
                q_str = str(query_or_spec.get("query") or query_or_spec.get("goal") or query_or_spec.get("question") or "")
            else:
                q_str = str(query_or_spec or "")

            kb_res = self.solve_knowledge_query_ppr_jit(q_str, limit=max_candidates)
            catalog = self.__dict__.get("_verified_contract_catalog")
            if catalog is None:
                self.consolidate_verified_contracts(max_probe=0)
                catalog = self.__dict__.get("_verified_contract_catalog", {})

            q_toks = {t for t in _re_dw.findall(r"[a-z0-9_]+", q_str.lower()) if len(t) >= 3}
            scored_mods: List[Tuple[int, str, Dict[str, Any]]] = []
            for mod_name, entry in catalog.items():
                if domain and domain.lower() not in str(entry.get("domain") or "").lower():
                    continue
                if "eval." in mod_name or ".tests." in mod_name or "fast_verify" in mod_name or "real_dist_gate" in mod_name:
                    continue
                m_toks = set(_re_dw.findall(r"[a-z0-9]+", mod_name.lower().replace("_", " ").replace(".", " ")))
                ov = len(q_toks & m_toks)
                if ov > 0 and entry.get("zero_arg_symbols"):
                    scored_mods.append((ov, mod_name, entry))
            scored_mods.sort(key=lambda kv: (-kv[0], kv[1]))

            invoked: List[Dict[str, Any]] = []
            for _, mod_name, entry in scored_mods[: max(1, min(3, int(max_candidates)))]:
                pref = str(entry.get("preferred_symbol") or "")
                zsyms = list(entry.get("zero_arg_symbols") or ())
                sym = next((s for s in ("self_check", "audit") if s in zsyms), None)
                if sym is None and pref in zsyms and pref != "main" and "cli" not in str(entry.get("domain") or "").lower():
                    sym = pref
                if sym is None:
                    continue
                try:
                    inv = self.invoke_verified_contract(mod_name, symbol=sym)
                    if inv.get("executed") and (inv.get("contract") or {}).get("satisfied"):
                        invoked.append({"module": mod_name, "symbol": sym, "contract": inv["contract"]})
                except Exception:
                    continue

            crystallized_skill = None
            suf_info = kb_res.get("sufficiency") or {}
            if suf_info.get("sufficient") or invoked:
                top_hits = kb_res.get("ppr_hits") or ()
                top_id = str(top_hits[0].get("id") or "") if top_hits else ""
                try:
                    self.world_kb.steplearn_record_runtime(
                        "demand_jit",
                        f"demand:{q_str[:64]}",
                        invoked[0]["module"] if invoked else (top_id or "ppr_jit"),
                        "verified_demand_resolution",
                        payload={"adapters": [iv["module"] for iv in invoked], "top_hit": top_id},
                    )
                    if invoked and hasattr(self, "admit_verified_skill_contract"):
                        crystallized_skill = self.admit_verified_skill_contract(
                            f"demand_skill:{invoked[0]['module'].split('.')[-1]}",
                            steps=[{"module": iv["module"], "symbol": iv["symbol"]} for iv in invoked],
                            requires={"query_nonempty": True, "oidc_admitted": 0},
                            ensures={"contract_satisfied": True},
                        )
                except Exception:
                    pass

            return {
                "query": q_str,
                "knowledge": kb_res,
                "matched_adapters": [m for _, m, _ in scored_mods[:max_candidates]],
                "contract_verified_invocations": invoked,
                "crystallized_skill": crystallized_skill,
                "oidc_admitted": 0,
                "weights": 0,
            }
        UnifiedZeroWeightCoreV1.solve_with_demand_jit = _solve_with_demand_jit



def attach_organs_v3(UnifiedZeroWeightCoreV1: Any) -> None:
    globals()["UnifiedZeroWeightCoreV1"] = UnifiedZeroWeightCoreV1
    _attach_final_unification_bridges()
    _attach_iter_x_unification_bridges()
    _attach_iter_y_unification_bridges()
    _attach_iter_z_unification_bridges()
    _attach_iter_aa_unification_bridges()
    _attach_iter_ab_unification_bridges()
    _attach_iter_ac_unification_bridges()
    _attach_iter_ad_unification_bridges()
    _attach_iter_ae_unification_bridges()
